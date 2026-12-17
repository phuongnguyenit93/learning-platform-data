# Lan truyền yêu cầu chỉnh sửa hoặc xóa qua các lớp phụ thuộc

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao yêu cầu **chỉnh sửa** hoặc **xóa dữ liệu cá nhân** không hoàn tất chỉ bằng việc cập nhật một hàng ở hệ thống nguồn.
2. Xây dựng bản đồ phụ thuộc từ hệ thống nghiệp vụ qua CDC, Bronze, Silver, Gold, semantic layer, BI, cache, data export và các bản sao lưu; sử dụng lineage để khoanh vùng ảnh hưởng.
3. Chuyển một yêu cầu đã được phê duyệt thành **kế hoạch thực thi** có định danh chủ thể, phiên bản, mục tiêu, hành động, người phụ trách và cách kiểm chứng.
4. Phân biệt sửa thuộc tính sai, xóa dữ liệu đủ điều kiện, hạn chế xử lý, giữ dữ liệu theo nghĩa vụ và xóa phiên bản vật lý trong lakehouse.
5. Thiết kế pipeline batch/stream có tính **idempotent**, xử lý sự kiện đến trễ và ngăn dữ liệu đã xóa tái xuất hiện qua replay/backfill.
6. Theo dõi trạng thái, kiểm thử kết quả trên từng lớp, lưu bằng chứng tuân thủ tối thiểu và xử lý phụ thuộc ngoài quyền kiểm soát trực tiếp.

Trong module **DATA_ENGINEERING**, hệ thống kho dữ liệu và lakehouse thường thu thập dữ liệu theo lô hoặc streaming, biến đổi với **Spark/dbt**, điều phối bằng công cụ DataOps, kiểm thử chất lượng và theo dõi lineage. Một yêu cầu chỉnh sửa hoặc xóa đi vào hệ thống khi dữ liệu đã được sao chép, biến đổi, tổng hợp hoặc chia sẻ qua nhiều lớp. Nhiệm vụ kỹ thuật là **duy trì tính nhất quán của yêu cầu trên toàn bộ phạm vi áp dụng**, có bằng chứng để kiểm tra, mà vẫn tôn trọng chính sách lưu giữ dữ liệu và tính toàn vẹn của hệ thống.

> **Phạm vi pháp lý:** Các quyền, ngoại lệ, thời hạn xử lý và phạm vi giữ/xóa cụ thể khác nhau theo khu vực pháp lý, hợp đồng và mục đích xử lý. Các tình huống trong bài là giả định để luyện thiết kế pipeline; mọi thao tác production phải dựa trên quyết định hợp lệ của nhóm phụ trách privacy/legal và chủ sở hữu dữ liệu. Không suy ra rằng mọi yêu cầu xóa đều cho phép xóa toàn bộ chứng từ, lịch sử giao dịch hoặc bản sao lưu ngay lập tức.

## 1. Cần hiểu chính xác loại yêu cầu

Trong một hệ thống có dữ liệu cá nhân, không phải mọi yêu cầu đều có cùng phép biến đổi.

| Yêu cầu | Ý nghĩa nghiệp vụ | Hành động kỹ thuật có thể cần | Điểm dễ sai |
| --- | --- | --- | --- |
| **Rectification – chỉnh sửa** | Sửa giá trị không chính xác | Thay giá trị hiện tại, sửa bảng phụ thuộc và tính lại kết quả bị ảnh hưởng | Sửa bảng profile nhưng dashboard vẫn dùng materialized view cũ |
| **Erasure – xóa** | Loại bỏ dữ liệu nằm trong phạm vi xóa đã được duyệt | Xóa/ẩn bản ghi, gỡ khỏi bản phục vụ, xử lý các phiên bản và bản sao đủ điều kiện | Xóa Silver nhưng Bronze/backfill khôi phục dữ liệu |
| **Restriction – hạn chế xử lý** | Tạm ngưng một số cách sử dụng dữ liệu | Chặn truy vấn, dừng pipeline mục đích không được phép, hạn chế chia sẻ | Chỉ gắn nhãn ở catalog nhưng workload vẫn đọc |
| **Retention/hold – giữ hợp lệ** | Dữ liệu vẫn phải được bảo quản cho mục đích/nghĩa vụ cụ thể | Phân vùng giữ có kiểm soát, quyền rất hẹp, ghi ngày đánh giá lại | Xóa chứng từ bắt buộc giữ, hoặc cho phép sử dụng rộng vì dữ liệu còn tồn tại |
| **Withdrawal/consent change – đổi trạng thái đồng ý** | Thay phạm vi sử dụng từ một thời điểm theo chính sách | Thay chính sách truy cập/xử lý, cập nhật các sản phẩm dữ liệu liên quan | Nhầm “không tiếp tục dùng” với “xóa mọi hồ sơ lịch sử” |

**Quy tắc đầu tiên:** hệ thống tiếp nhận yêu cầu phải quyết định và ghi lại phạm vi được phép hành động, không để từng pipeline tự diễn giải một câu như “xóa dữ liệu của tôi”. Có thể tồn tại cùng lúc dữ liệu **phải xóa khỏi mục đích phân tích**, dữ liệu **được giữ theo nghĩa vụ** và metadata kiểm toán **được phép giữ tối thiểu**.

### 1.1. Các danh tính liên quan

Một cá nhân có thể xuất hiện dưới nhiều khóa:

- Customer ID trong ứng dụng.
- Email hoặc số điện thoại đã thay đổi theo thời gian.
- Mã thiết bị, cookie, session ID hoặc anonymous user ID đã được liên kết sau này.
- Booking ID, payment reference hoặc support ticket có quan hệ với cá nhân.
- Khóa surrogate customer_key trong mô hình dimension và fact.
- Mã pseudonym hoặc ID đã băm trong tập dữ liệu phân tích.

Không thể dùng phép **tìm mọi dòng có email hiện tại** để xác định đủ dữ liệu cần xử lý. Email có thể thay đổi, chia sẻ hoặc xuất hiện trong trường tự do; một số bảng chỉ chứa surrogate key. Cần một bước **identity resolution** đáng tin cậy, có kiểm soát truy cập, tạo tập định danh/khóa liên quan theo chính sách.

Việc băm một định danh không tự biến dữ liệu thành vô danh: hash ổn định vẫn có thể cho phép liên kết hoạt động của một cá nhân. Phải đánh giá khả năng tái định danh và mức nhạy cảm của dữ liệu kết hợp.

## 2. Mô hình phụ thuộc: yêu cầu đi qua những đâu?

Giả sử một ứng dụng đặt thuê có thông tin tài khoản, sự kiện đặt thuê và dữ liệu đối tác. Dữ liệu đi từ ứng dụng qua CDC và landing vào lakehouse, được Spark chuẩn hóa, dbt xây model Gold rồi cung cấp cho BI.

~~~mermaid
flowchart LR
    Q["Yêu cầu đã xác minh<br/>và được phê duyệt"] --> C["Bộ điều phối yêu cầu<br/>scope + subject keys"]
    S["Ứng dụng / source of truth"] --> CDC["CDC / event bus"]
    CDC --> B[("Bronze / raw")]
    B --> V[("Silver / chuẩn hóa")]
    V --> G[("Gold / data mart")]
    G --> D["dbt metric / BI"]
    G --> E["Export / đối tác"]
    G --> F["Feature store / ML"]
    B -. "lineage" .-> L["Catalog + dependency graph"]
    V -. "lineage" .-> L
    G -. "lineage" .-> L
    D -. "lineage" .-> L
    E -. "lineage" .-> L
    F -. "lineage" .-> L
    C -->|"plan + control"| S
    C -->|"plan + control"| B
    C -->|"plan + control"| V
    C -->|"plan + control"| G
    C -->|"invalidate / thông báo"| D
    C -->|"thu hồi / thông báo"| E
    C -->|"xử lý đặc thù"| F
    C --> A[("Audit + verification")]
~~~

Sơ đồ thể hiện **quan hệ logic**, chưa biểu diễn đầy đủ database snapshot, checkpoint, cache, backup, log và materialized view. Khi làm thật phải bổ sung các thành phần này trong **inventory**; chúng là những nơi dữ liệu vẫn có thể tồn tại dù đường truy vấn chính đã được sửa.

### 2.1. Data lineage giúp gì, và thiếu gì?

Lineage thông thường trả lời:

> silver.customer_profile được tạo từ bronze.customer_cdc, gold.customer_360 được tạo từ silver.customer_profile và silver.booking_fact; dashboard Customer Overview đọc gold.customer_360.

Đây là điểm khởi đầu rất tốt để tìm downstream. Nhưng yêu cầu riêng tư còn cần **subject impact discovery**:

1. Bảng nào **có dữ liệu thuộc chủ thể** dù không nằm trên nhánh transform chính, chẳng hạn support tickets hoặc log?
2. Dòng nào chứa chủ thể **trực tiếp** (customer_id) hoặc **gián tiếp** (booking_id → customer_id)?
3. Cột nào chứa dữ liệu **có thể nhận diện hoặc suy ra danh tính**?
4. Kết quả nào bị ảnh hưởng khi xóa một dòng đầu vào: hàng chi tiết, dim, fact, aggregate, mô hình ML?
5. Ai đang giữ **bản copy/export** và có cách thu hồi hay thông báo không?
6. Những version/snapshot/backup nào vẫn có khả năng đọc được?

**Lineage cấp bảng chỉ nêu một phần đường đi; để xử lý đúng cần kết hợp lineage với mapping chủ thể, hợp đồng dữ liệu, classification, ownership và metadata phiên bản.** Với các phép tổng hợp, không phải lúc nào cũng cần hay được phép xóa toàn bộ kết quả: phải xác định dữ liệu đã thực sự vô danh, còn khả năng tái định danh và chính sách áp dụng.

### 2.2. Ma trận hành động theo lớp

| Lớp / tài sản | Khi chỉnh sửa dữ liệu | Khi xóa dữ liệu đủ điều kiện | Kiểm chứng |
| --- | --- | --- | --- |
| **Source of truth** | Sửa trường chuẩn theo quy tắc nghiệp vụ | Xóa hoặc hạn chế dữ liệu thuộc scope; giữ phần có nghĩa vụ riêng | Trạng thái nguồn/transaction và quyết định |
| **CDC/event stream** | Phát change event với revision mới | Phát tombstone/control event thích hợp; bảo vệ replay | Event ID, offset, schema, ordering |
| **Landing/Bronze** | Ghi nhận sửa và ngăn bản cũ tái sử dụng sai mục đích | Xử lý bản thô theo policy, phiên bản, retention và giới hạn truy cập | Danh sách object/snapshot còn tồn tại |
| **Silver** | MERGE/update dimension, fact hoặc bản ánh xạ | Delete/ẩn/kiểm soát truy cập theo khóa liên quan | Không còn hàng ngoài phạm vi giữ |
| **Gold/semantic layer** | Rebuild/incremental update phần phụ thuộc | Xóa chi tiết và tính lại aggregate nếu yêu cầu | Expected row count, kiểm thử bất biến |
| **BI/materialized view/cache** | Invalidate cache và làm mới view | Thu hồi phiên bản cũ, refresh, áp policy truy cập | Truy vấn bằng role thực tế |
| **Exports/data sharing** | Phát bản thay thế hoặc correction notice | Dừng chia sẻ, thu hồi/notify downstream theo thỏa thuận | Delivery/acknowledgment của bên nhận |
| **ML/feature store** | Làm mới feature; xét retrain nếu cần | Xóa feature liên quan, đánh giá ảnh hưởng model và hành động theo chính sách | Feature lookup/retrain record |
| **Logs/monitoring** | Hạn chế PII mới bị log; sửa nếu policy yêu cầu | Giảm/loại bỏ dữ liệu cá nhân đủ điều kiện; giữ audit tối thiểu có kiểm soát | Kiểm tra logs/index và retention |
| **Snapshots/backups** | Xử lý phiên bản có thể đọc theo policy | Hết hạn/khử khả năng truy cập/xử lý qua cơ chế phục hồi an toàn | Retention proof, restore drill |

Không mặc định rằng xóa một hàng **bằng SQL** đồng nghĩa xóa ngay bytes khỏi mọi file trong lakehouse. Cũng không khẳng định dữ liệu đã bị xóa hoàn toàn nếu bản sao lưu vẫn có thể khôi phục và đưa nó trở lại dịch vụ mà không có chốt chặn.

## 3. Kiến trúc điều phối yêu cầu

Một hệ thống có thể dùng một service hoặc workflow điều phối riêng cho vòng đời dữ liệu:

~~~mermaid
sequenceDiagram
    participant P as Privacy operations
    participant R as Request registry
    participant I as Identity resolver
    participant C as Catalog + lineage
    participant W as Workflow engine
    participant D as Data layers
    participant X as External consumers
    P->>R: Yêu cầu đã xác minh và scope hợp lệ
    R->>I: Tìm subject/related keys
    I-->>R: Khóa trong phạm vi xử lý
    R->>C: Tìm downstream assets và owner
    C-->>R: Impact plan + phụ thuộc
    R->>W: Tạo task theo asset, version
    W->>D: Apply correction/delete/restriction
    D-->>W: Commit/version và kết quả kiểm chứng
    W->>X: Thông báo/thu hồi bản đã chia sẻ
    X-->>W: Ack/receipt hoặc ngoại lệ
    W->>R: Trạng thái từng asset + evidence
    R-->>P: Báo cáo phạm vi hoàn tất / pending
~~~

### 3.1. Hợp đồng yêu cầu mẫu

Thông tin cần tối thiểu hóa và tránh sao chép PII thuần vào audit. Ví dụ sau là **schema minh họa**, không phải API pháp lý hay chuẩn bắt buộc của nhà cung cấp:

~~~yaml
request_id: PR-2026-0142
request_type: ERASURE
verified_subject_ref: subject-token-7b2f
policy_decision_id: PD-2026-0142
approved_scope:
  purposes:
    - analytics
    - marketing
  subject_keys_ref: restricted://identity-map/PR-2026-0142
  exclusions:
    - data_subject_to_valid_retention_obligation
submitted_at: 2026-12-10T09:00:00Z
decision_at: 2026-12-10T10:00:00Z
effective_revision: 4
status: IN_PROGRESS
workflow:
  correlation_id: WF-2026-0142
  manifest_ref: restricted://privacy/manifests/PR-2026-0142
~~~

**verified_subject_ref** là định danh nội bộ được token hóa; hệ thống nhận yêu cầu phải kiểm tra danh tính và thẩm quyền theo quy trình của tổ chức. **subject_keys_ref** trỏ tới vùng hạn chế truy cập, để worker xử lý trên khóa đã được giải quyết thay vì đưa email/số điện thoại vào event bus chung.

Một request có thể chứa nhiều **task theo asset**:

| Trường task | Mục đích |
| --- | --- |
| request_id + asset_id + action + target_revision | Khóa idempotency, nhận diện việc cần làm |
| affected_keyset_ref | Tập khóa/partition nằm trong scope |
| dependency_version | Phiên bản sơ đồ phụ thuộc/impact plan được duyệt |
| owner / processor | Đội hoặc workload xử lý và trách nhiệm |
| status | PENDING, RUNNING, VERIFIED, BLOCKED, EXEMPT_WITH_REASON |
| input_version / output_commit | Bằng chứng xử lý tại dataset |
| verification_ref / completion_at | Kết quả kiểm thử và thời gian hoàn tất |
| exception_reason | Vì sao bị chặn/giữ hợp lệ, thời điểm đánh giá lại |

Nên ghi **mã quyết định** và thông tin về cơ sở áp dụng thay vì ghi toàn bộ nội dung nhạy cảm vào từng log của Spark/dbt. Một hệ thống privacy cần biết *có yêu cầu nào đã áp dụng*; không có nghĩa mọi thành phần đều được biết danh tính đầy đủ và lý do riêng tư của người yêu cầu.

### 3.2. Trạng thái hữu ích

~~~text
RECEIVED -> VERIFIED -> SCOPED -> PLANNED -> EXECUTING
                                          |           |
                                          |           +-> PARTIAL / BLOCKED
                                          |                     |
                                          +<--------------------+
                                                      |
                                                    VERIFYING
                                                      |
                                         COMPLETED / EXCEPTION_RECORDED
~~~

Không đánh dấu **COMPLETED** khi chỉ mới xếp hàng công việc hoặc mới gửi thông báo. Nếu bên nhận export chưa xác nhận, cần trạng thái phản ánh đúng **pending external acknowledgment**. Đối với dữ liệu được giữ theo ngoại lệ hợp lệ, có thể ghi **EXEMPT_WITH_REASON** theo scope, người phê duyệt và kỳ rà soát; đây không phải lỗi hệ thống nhưng phải xuất hiện trong báo cáo.

## 4. Lan truyền chỉnh sửa qua CDC, mô hình và báo cáo

Giả sử khách hàng thay đổi email do thông tin lưu ở source không đúng, và quyết định phê duyệt yêu cầu cập nhật **thông tin liên hệ hiện tại**. Hành vi mong muốn:

1. Source of truth lưu địa chỉ email chuẩn hóa mới và **revision/timestamp** của thay đổi.
2. CDC phát sự kiện update có source position và event ID; ingestion cập nhật Silver theo khóa customer_id.
3. Nếu Gold chứa email để phục vụ tìm kiếm hoặc liên hệ, áp dụng sửa hoặc rebuild đúng phạm vi. Nếu Gold chỉ có các phép đo không phụ thuộc email, không cần tính lại chỉ để thay một trường không tham gia phép tính.
4. Làm mới materialized view/cache, chặn truy cập giá trị cũ ở đường phục vụ không được phép, cập nhật bản sao được chia sẻ khi chính sách yêu cầu.
5. Kiểm thử các truy vấn đọc dữ liệu hiện tại và cập nhật trạng thái task với output version.

### 4.1. Ví dụ MERGE có kiểm soát phiên bản

Giả sử nguồn đã xử lý xác minh tạo bảng staging **privacy.customer_corrections** với customer_id, new_email, source_revision; bảng **silver.customer_current** có revision hiện tại. Đoạn SQL dưới đây minh họa logic của engine hỗ trợ MERGE; cần điều chỉnh cú pháp theo phiên bản Spark SQL/lakehouse dùng thực tế.

~~~sql
MERGE INTO silver.customer_current AS t
USING (
    SELECT customer_id, new_email, source_revision
    FROM privacy.customer_corrections
    WHERE approved_request_id = :request_id
) AS s
ON t.customer_id = s.customer_id
WHEN MATCHED AND s.source_revision > t.source_revision THEN
  UPDATE SET
    t.email = s.new_email,
    t.source_revision = s.source_revision,
    t.updated_at_utc = current_timestamp();
~~~

**Vì sao cần source_revision?** Event CDC có thể đến trễ hoặc được replay. Nếu đã áp revision 12, một event revision 11 không được phép ghi email cũ trở lại. Trong production, còn cần cách xử lý khi một thay đổi được phê duyệt nhưng bảng Silver chưa có hàng nguồn; có thể dùng insert hoặc chuyển vào hàng chờ tùy hợp đồng dữ liệu.

### 4.2. Slowly Changing Dimension và lịch sử

Đối với dimension loại **SCD Type 2**, một thay đổi có thể tạo phiên bản lịch sử mới. Tuy nhiên:

- Nếu đó là **thay đổi thực sự theo thời gian** (khách hàng chuyển nơi cư trú), có thể giữ lịch sử as-of theo chính sách.
- Nếu đó là **dữ liệu sai cần rectification**, chỉ thêm bản ghi SCD2 mới có thể không đáp ứng yêu cầu vì giá trị sai vẫn ở lịch sử và các snapshot có thể đọc được.
- Cần quy tắc cho **historical correction**: sửa các bản ghi sai thuộc phạm vi, rebuild dimension/fact phụ thuộc và xử lý các phiên bản vật lý có thể truy cập.

Không lấy việc “append record đã sửa” làm bằng chứng mặc định rằng mọi nơi đọc dữ liệu sai đã được xử lý.

## 5. Lan truyền xóa: từ quyền truy cập logic tới phiên bản vật lý

Một quyết định xóa đã được duyệt thường cần nhiều tầng:

### 5.1. Chặn sử dụng ngay theo scope

Trước hoặc song song với tác vụ xóa lâu dài, có thể cần **hạn chế quyền truy vấn/xử lý** trên dữ liệu đang chờ xóa, tùy quyết định và hệ thống:

- Loại khỏi dataset phục vụ các mục đích không còn được phép.
- Áp row-level filter/deny qua lớp đọc đáng tin cậy.
- Khóa export hoặc job marketing liên quan.
- Gắn dấu hiệu suppression ở control plane để ingestion/backfill không đưa bản ghi trở lại.

**Ẩn khỏi dashboard không phải xóa vật lý**. Đây thường là lớp bảo vệ tạm thời, vẫn cần kế hoạch xóa/giữ theo policy.

### 5.2. Xóa các bản ghi phụ thuộc trực tiếp và gián tiếp

Giả sử customer_id là khóa chủ thể ở Silver, nhưng bảng fact chỉ có booking_id. Cần giải các khóa liên quan **trước khi xóa bảng ánh xạ**:

~~~text
customer_id
    |
    +-- customer_current.customer_id
    |
    +-- booking_request.customer_id -- booking_id
    |                                  |
    |                                  +-- booking_event.booking_id
    |                                  +-- booking_fact.booking_id
    |
    +-- support_ticket.customer_id -- ticket_id
                                       |
                                       +-- ticket_attachment.ticket_id
~~~

Để tránh mất đường nối khi xóa customer_current trước, workflow nên:

1. Lấy **keyset ổn định** đã duyệt: customer_id, các booking_id/ticket_id, version của tập mapping tại thời điểm xác định.
2. Lập danh sách asset và hành động dựa vào dependency graph và data inventory.
3. Ghi task theo asset với idempotency key, kiểm soát quyền thao tác.
4. Áp các tác vụ theo thứ tự phù hợp với mô hình dữ liệu, invalidate downstream.
5. Đối chiếu hậu kiểm và giữ bằng chứng không chứa PII thừa.

Không suy ra rằng mọi bản ghi có foreign key đến một khách hàng đều bắt buộc được phép xóa: có thể có dữ liệu giao dịch phải lưu hợp lệ. Mỗi asset cần gán **action theo mục đích và chính sách**; nơi cần giữ có thể hạn chế truy cập hoặc tách dữ liệu định danh khỏi nghiệp vụ.

### 5.3. Ví dụ DELETE trong lakehouse

Giả sử tập **privacy.approved_erasures** chỉ chứa customer_key đã xác minh và quyết định đủ điều kiện xóa khỏi **silver.customer_profile_analytics**:

~~~sql
DELETE FROM silver.customer_profile_analytics
WHERE customer_key IN (
    SELECT DISTINCT customer_key
    FROM privacy.approved_erasures
    WHERE request_id = :request_id
      AND action = 'DELETE_ANALYTICS_PROFILE'
);
~~~

Đoạn SQL là **minh họa logic**, không phải quy trình xóa hoàn chỉnh. Trước khi thực thi phải kiểm tra phạm vi và quyền; sau khi commit phải kiểm tra kết quả, nguồn có thể replay, snapshot cũ, view, cache, external copies và dữ liệu gắn qua khóa gián tiếp. Với các bảng fact lớn, có thể dùng MERGE/DELETE theo tập khóa và partition được lập kế hoạch để tránh quét toàn bộ khi không cần thiết.

### 5.4. Điều quan trọng về Delta Lake, Iceberg và snapshot

Ở nhiều định dạng lakehouse có tính năng time travel và snapshot, lệnh DELETE hoặc MERGE tạo một **phiên bản logic mới** mà các bản ghi đã xóa không còn xuất hiện khi đọc snapshot hiện tại. Điều này **không đảm bảo ngay lập tức** mọi file cũ đã biến mất khỏi object storage.

| Vấn đề | Cách đánh giá |
| --- | --- |
| **Time travel** | Snapshot cũ còn có thể được truy cập trong bao lâu, bởi role nào? |
| **File vật lý** | File cũ có còn được tham chiếu hoặc lưu trong storage không? |
| **Retention và cleanup** | Có cơ chế an toàn để hết hạn snapshot, dọn file không còn tham chiếu theo định dạng/engine? |
| **Change feed / log** | Bản ghi thay đổi có còn nội dung nhạy cảm và retention riêng không? |
| **Clone/replica** | Có bản clone, mirror hoặc hệ thống ngoài còn giữ dữ liệu không? |
| **Backup/restore** | Khôi phục snapshot cũ có làm dữ liệu đủ điều kiện xóa xuất hiện trở lại không? |

**Delta Lake** thường cần đánh giá transaction log, các file không còn được tham chiếu và chính sách VACUUM/retention. **Apache Iceberg** cần đánh giá snapshot expiration, orphan-file removal và cách quản lý bản sao. **Hudi** có timeline/cleaner và cơ chế lưu lịch sử riêng. Không dùng một câu lệnh dọn dẹp chung cho mọi định dạng; tham số retention phải được phối hợp với yêu cầu phục hồi, reader đang chạy và chính sách dữ liệu.

Đặc biệt với storage có **object versioning**, bản object cũ có thể tồn tại ngay cả sau khi xóa theo đường dẫn hiện tại. Lịch dọn, backup và quyền đọc version cũ phải được kiểm tra ở tầng storage.

### 5.5. Backup không phải luồng ETL thông thường

Một số backup không thể sửa từng hàng mà không phá tính toàn vẹn hoặc cơ chế phục hồi. Khi không thể xóa ngay theo từng record, tổ chức có thể cần phương án được policy chấp thuận: khóa truy cập, giới hạn thời gian lưu, đánh dấu đối tượng cần xóa và **áp dụng lại yêu cầu trước khi dữ liệu phục hồi được đưa vào phục vụ**.

Ví dụ quy trình restore an toàn:

1. Khôi phục bản sao vào **môi trường cô lập**, chưa mở đường truy cập BI/API.
2. Tải ledger yêu cầu còn hiệu lực và danh sách revision cần áp dụng.
3. Replay các correction, erasure, restriction theo thứ tự quyết định, rồi rebuild các bảng phụ thuộc.
4. Kiểm tra các trường hợp đã xóa không còn bị truy vấn ở vùng phục vụ, đối chiếu lineage và completeness.
5. Chỉ mở dịch vụ sau khi kiểm chứng và có chấp thuận theo quy trình vận hành.

Không tuyên bố “đã xóa vĩnh viễn khỏi backup” nếu thực tế chỉ đang chờ backup hết hạn. Báo cáo cần mô tả đúng trạng thái và cách kiểm soát trong giai đoạn chờ.

## 6. Chống dữ liệu đã sửa/xóa tái xuất hiện

Đây là vấn đề phổ biến trong kiến trúc có **CDC, streaming, backfill và replay**. Một pipeline có thể xóa đúng một dòng ở Silver hôm nay nhưng ngày mai nạp lại snapshot nguồn cũ, khiến dòng đó xuất hiện lần nữa.

### 6.1. Ledger và phiên bản quyết định

Giữ một **request/suppression ledger** với khóa chủ thể được kiểm soát, phạm vi áp dụng, loại hành động, hiệu lực và revision của quyết định. Ledger là dữ liệu nhạy cảm về quản trị, cần ACL và retention riêng; không nên chứa raw email hoặc token truy cập.

Ví dụ giả mã:

~~~text
decision = lookup_effective_policy(subject_key, purpose, event_time)

if decision.action == "ERASE":
    drop_from_target_or_keep_only_approved_exception()
elif decision.action == "RESTRICT":
    prevent_disallowed_processing()
elif decision.action == "CORRECT":
    use_canonical_value_at_approved_revision()
else:
    process_under_normal_data_contract()
~~~

Việc lấy policy theo **event_time** hay **processing_time** phải theo quyết định đã duyệt; không tự suy ra. Một số thay đổi có hiệu lực về tương lai, còn rectification có thể yêu cầu sửa lịch sử sai. Ledger cần đủ thông tin để áp quy tắc chính xác khi replay.

### 6.2. Thứ tự và idempotency

Giả sử các sự kiện đến theo thứ tự mạng:

~~~text
source revision 20: profile.email = old@example.test
source revision 22: profile.email = corrected@example.test
source revision 21: bản ghi cũ bị gửi lại do retry
~~~

Nếu xử lý theo thứ tự nhận mà không so revision, lần cuối có thể ghi đè giá trị đã sửa. Một thiết kế bền vững cần:

- **Event ID** để nhận diện sự kiện lặp.
- **Source revision/sequence** để so sánh phiên bản; trong CDC có thể dùng LSN/offset với điều kiện biết phạm vi thứ tự có hiệu lực.
- **Request revision** để xử lý quyết định mới nhất.
- **Idempotency key** theo (request_id, asset_id, action, target_revision) để chạy lại không tạo kết quả bất ngờ.
- **Tombstone/suppression rule** để backfill không phục hồi dữ liệu đã đủ điều kiện xóa.
- **Watermark/late-event policy** để xác định khi nào dữ liệu có thể đến muộn và cách mở lại một partition.

**Lưu ý:** Kafka offset có thứ tự trong một partition, không tự cho biết thứ tự toàn cục giữa nhiều partition; nếu một subject có sự kiện trên nhiều partition hoặc nguồn khác nhau, phải thiết kế quy tắc hợp nhất và versioning riêng.

### 6.3. Ví dụ logic Spark khi nạp lại dữ liệu

Giả sử ingestion muốn xuất bảng analytics chỉ gồm customer_key nằm ngoài tập cấm xử lý cho mục đích đó. Đây là minh họa dùng Spark DataFrame API, không bao gồm đầy đủ cơ chế snapshot isolation và CDC:

~~~python
# DataFrames đã được đọc từ các snapshot xác định.
# suppression là tập subject_key có quyết định ERASE/RESTRICT
# áp dụng cho mục đích analytics ở thời điểm xử lý.
suppressed_keys = (
    suppression
    .filter("purpose = 'analytics' AND action = 'ERASE'")
    .select("customer_key")
    .distinct()
)

allowed_rows = incoming_rows.join(
    suppressed_keys,
    on="customer_key",
    how="left_anti"
)

# Chỉ publish allowed_rows sau kiểm thử và commit có lineage.
~~~

**Không dùng anti-join này như một thay thế tổng quát cho yêu cầu riêng tư.** Nó không tự xóa các hàng đã tồn tại ở Gold, không xử lý dữ liệu không có customer_key, không giải quyết retention exception và cũng không loại dữ liệu khỏi snapshot/backup cũ. Để có tính nhất quán, job phải đọc một phiên bản ledger đáng tin, ghi lại ledger revision đã áp và chạy bước sửa/xóa cả những bản đã công bố trước đó.

### 6.4. Chặn “zombie data” trong backfill

Với mỗi backfill, workflow nên có một **pre-publish gate**:

1. Ghi input snapshot, code revision và phạm vi partition.
2. Đọc quyết định privacy còn hiệu lực theo mục đích xử lý và phạm vi thời gian.
3. Áp correction/suppression trên dữ liệu đầu vào và các phép biến đổi phụ thuộc.
4. Kiểm thử các khóa cần xóa/hạn chế không bị đưa vào output trái chính sách.
5. Chỉ commit/publish khi kiểm tra đạt, hoặc gắn trạng thái cách ly nếu thất bại.
6. Ghi **output version + ledger revision + run ID** để hậu kiểm.

Nếu một job dùng ledger cũ và đã công bố output, cần cơ chế phát hiện lệch revision, đưa dataset trở lại trạng thái hạn chế và chạy bù. Không nên coi cơ chế ngăn dữ liệu tái xuất hiện là một bài toán chỉ xử lý một lần tại thời điểm nhận yêu cầu.

## 7. Recompute downstream: hàng chi tiết, aggregate và model

Mỗi loại phép biến đổi có cách lan truyền khác nhau.

### 7.1. Bảng chi tiết và dimension

Nếu fact giữ bản ghi cá nhân nằm trong scope xóa, có thể cần xóa/hạn chế fact và các bảng liên kết. Nếu dimension hiện tại có trường sai, cần cập nhật và **kiểm tra version lịch sử** theo policy. Sử dụng khóa join đã được giải trước khi xử lý để không bỏ sót bảng con.

### 7.2. Bảng tổng hợp

Giả sử Gold lưu số lượt yêu cầu theo ngày. Xóa các lượt đủ điều kiện có thể làm **tử số/tổng đếm** thay đổi. Có hai cách:

- **Tính lại partition bị ảnh hưởng** từ Silver đã được xử lý đúng theo policy. Đây thường là cách dễ chứng minh khi logic phức tạp.
- **Incremental adjustment** nếu có bảng contribution đủ chi tiết và đảm bảo idempotency/không đếm trùng. Cần kiểm thử với kết quả recompute.

Không tự trừ số lượng bằng một giá trị không có bằng chứng: có thể event trùng, nhiều bảng cùng đóng góp hoặc dữ liệu thay đổi giữa lúc yêu cầu được xác minh và lúc job chạy.

Nếu output là **thống kê đã được đánh giá thực sự vô danh và không còn nhận diện được chủ thể**, chính sách có thể cho phép giữ nguyên. Cần có quyết định phân loại cụ thể; không thể tự coi tổng hợp là vô danh chỉ vì không hiển thị customer_id, nhất là các nhóm ít người hoặc slice nhiều dimension.

### 7.3. Materialized view, cache và export

Với dashboard, cập nhật Gold xong vẫn cần:

- Refresh materialized view/semantic metric.
- Invalidate cache theo dataset version hoặc key bị ảnh hưởng.
- Xóa/thay file extract đã sinh và còn được phục vụ theo scope.
- Liệt kê những bản đã phân phối cho đối tác và yêu cầu họ áp dụng thay đổi theo hợp đồng.
- Theo dõi receipt/acknowledgment, không coi “đã gửi email” là “bên nhận đã xóa”.

### 7.4. Feature store và mô hình học máy

Xóa feature row có liên quan chưa chắc loại được ảnh hưởng của dữ liệu đó lên **mô hình đã huấn luyện**. Cần xác định dữ liệu training, feature snapshot, model artifact và phạm vi xử lý được phê duyệt. Tùy yêu cầu và phương pháp, có thể cần retrain, thay thế model, giới hạn sử dụng hoặc biện pháp khác do owner quyết định. **Không khẳng định việc xóa hàng trong feature store đồng nghĩa đã xóa mọi ảnh hưởng khỏi trọng số model.**

## 8. Kiểm chứng việc lan truyền và lưu bằng chứng

### 8.1. Bốn lớp kiểm chứng

**1. Scope coverage:** tập asset cần xử lý đã được lập từ mapping danh tính, lineage, inventory và export registry. Mỗi asset có trạng thái, người chịu trách nhiệm hoặc ngoại lệ hợp lệ.

**2. Data outcome:** dữ liệu tại lớp phục vụ thực sự phản ánh correction/erasure; kiểm tra bằng principal được phép thực hiện truy vấn kiểm toán, đồng thời có negative test từ principal không được phép.

**3. Physical/lifecycle outcome:** snapshot cũ, raw file, replica, backup và các bản copy được kiểm soát theo policy; phân biệt đã loại khỏi truy vấn hiện tại, đã dọn file vật lý, đang chờ retention, và pending external confirmation.

**4. Replay resistance:** backfill/CDC/restore không tái tạo dữ liệu đã sửa/xóa sai. Kiểm tra với ledger revision và snapshot đủ tin cậy.

### 8.2. Ví dụ kiểm thử sau xóa

Giả sử workflow đã xác minh và phê duyệt các customer_key thuộc phạm vi analytics trong bảng **privacy.approved_erasures**. Một kiểm tra trên Silver có thể là:

~~~sql
-- Phải trả về 0 nếu không còn dữ liệu trong bảng phục vụ
-- theo đúng phạm vi xóa của request đã phê duyệt.
SELECT COUNT(*) AS remaining_rows
FROM silver.customer_profile_analytics AS p
JOIN privacy.approved_erasures AS e
  ON p.customer_key = e.customer_key
WHERE e.request_id = :request_id
  AND e.action = 'DELETE_ANALYTICS_PROFILE';
~~~

Sau đó cần kiểm tra tương tự với các bảng có liên quan gián tiếp như booking_fact qua keyset, các output Gold và API/dashboard thực tế. Một SQL trả **0** ở Silver **không đủ** để chứng minh yêu cầu đã hoàn tất ở toàn hệ thống.

Ví dụ kiểm tra metadata cấp task:

~~~yaml
request_id: PR-2026-0142
asset_id: lake://prod/silver/customer_profile_analytics
action: DELETE_ANALYTICS_PROFILE
status: VERIFIED
source_snapshot: delta:120
output_snapshot: delta:121
run_id: job-privacy-20261210-001
policy_revision: 4
checks:
  remaining_rows_in_scope: 0
  replay_gate_enabled: true
  current_read_denied_for_removed_rows: true
physical_cleanup:
  status: PENDING_RETENTION
  reason_code: snapshot_retention_window
verified_at: 2026-12-10T12:30:00Z
~~~

Tài liệu này minh họa việc lưu **bằng chứng theo asset và action**. Đặt status là VERIFIED ở đây nghĩa là kiểm tra cấp **bảng phục vụ hiện tại** đạt; trường physical_cleanup vẫn cho biết phần dọn vật lý còn chờ. Không sử dụng status cấp asset này để tự động tuyên bố toàn bộ yêu cầu COMPLETED.

### 8.3. Kiểm tra bất biến trong DataOps

| Bất biến | Cách kiểm thử |
| --- | --- |
| **Đủ phạm vi** | Mọi asset được impact plan ghi nhận phải có trạng thái cuối hoặc ngoại lệ được duyệt |
| **Không còn bản ghi trái scope** | Query từ bảng phục vụ hiện tại trả 0 dòng liên quan khóa đã xóa |
| **Không còn giá trị sai thuộc scope** | Truy vấn corrected value, audit revision và các model phụ thuộc khớp hợp đồng |
| **Đúng số tổng hợp** | Metric Gold sau xử lý khớp recompute từ dữ liệu Silver đã áp policy |
| **Không tái xuất hiện** | Replay old event/backfill với ledger hiện hành không khôi phục dữ liệu bị xóa |
| **Quyền truy cập** | Negative test từ analyst/consumer không được phép không truy xuất được dữ liệu |
| **Có thể kiểm toán** | Từ output version truy được run ID, policy decision, ledger revision và check result |
| **Phụ thuộc bên ngoài** | Mỗi export có owner và acknowledgment hoặc ngoại lệ có thời hạn |
| **Đúng thời gian lưu** | Retention proof cho snapshots/backups/logs, kiểm chứng quy trình restore |

Quan sát/alert có thể phát hiện bất thường như dữ liệu “zombie” xuất hiện trong Gold hoặc cache cũ vẫn được phục vụ. Nhưng alert không thay thế bước **kiểm chứng quyết định cụ thể** trên từng tài sản.

## 9. Những tình huống khó và nguyên tắc xử lý

| Tình huống | Nguy cơ | Cách thiết kế |
| --- | --- | --- |
| **Sự kiện đến trễ** | Bản ghi cũ đè correction hoặc hồi sinh dữ liệu đã xóa | Source revision, ledger kiểm tra ở publish, idempotent merge |
| **Backfill lại một năm dữ liệu** | Đọc bản cũ và tái tạo Gold sai | Pin input, áp ledger revision trước publish, regression tests |
| **Run đang chạy khi nhận yêu cầu** | Output commit sau khi đã xử lý xóa | Barrier theo policy revision, phát hiện commit dùng ledger cũ và bù ngay |
| **SCD2 giữ giá trị sai** | Current view đúng nhưng lịch sử vẫn rò | Phân biệt genuine history với rectification; xử lý historical correction |
| **Chia sẻ CSV với đối tác** | Không còn kiểm soát copy đã gửi | Export registry, thông báo/sửa/thu hồi, acknowledgment và điều khoản chia sẻ |
| **Dataset clone hoặc time travel** | Bản cũ có thể đọc lại | Kiểm soát quyền version, retention, snapshot cleanup, clone inventory |
| **Backup chưa thể xóa từng hàng** | Restore hồi sinh dữ liệu | Môi trường restore cô lập, replay ledger trước publish, expiry theo policy |
| **Aggregation nhóm rất nhỏ** | Bảng không có ID vẫn tái nhận diện được | Đánh giá anonymization theo khả năng liên kết, không dựa vào thiếu tên cột |
| **Dữ liệu phải giữ theo nghĩa vụ** | Xóa sai chứng từ hoặc dùng quá mục đích | Exemption theo asset/purpose, tách vùng giữ và quyền truy cập |
| **Join gián tiếp qua booking_id** | Bỏ sót dữ liệu không có customer_id | Materialize keyset trước khi xóa bảng ánh xạ |
| **Model ML đã huấn luyện** | Xóa features mà model vẫn có ảnh hưởng dữ liệu | Inventory training/model lineage, quyết định xử lý model riêng |
| **Audit chứa PII** | Bằng chứng tuân thủ lại trở thành bản sao nhạy cảm | Audit tối thiểu, token hóa, ACL, retention và review |

### 9.1. Phân định trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Privacy/legal owner** | Xác minh phạm vi hợp lệ, ngoại lệ, thời hạn, tiêu chí hoàn tất và phản hồi người yêu cầu |
| **Domain/data owner** | Xác định ngữ nghĩa, nguồn có thẩm quyền, tài sản/khóa liên quan, chính sách sử dụng |
| **Data engineer** | Xây impact plan thực thi, sửa pipeline, chống replay, cập nhật dữ liệu và kiểm thử |
| **Platform engineer** | Quản lý snapshot/backup, IAM, policy, compute, orchestration và audit |
| **BI/analytics owner** | Refresh view/cache, đối chiếu metric và xử lý export/report downstream |
| **ML owner** | Đánh giá feature/training/model artifacts và hành động cần thiết |
| **External recipient owner** | Theo dõi thông báo, thỏa thuận xử lý dữ liệu và xác nhận từ bên nhận |

Với hệ thống nhiều đội, điều phối tập trung không có nghĩa một service được cấp **toàn quyền xóa mọi bảng**. Nên để từng executor chạy dưới identity có quyền đúng asset, còn registry chỉ có quyền lập kế hoạch, theo dõi và thu bằng chứng.

## 10. Bài thực hành: correction và erasure trong một lakehouse

### 10.1. Bối cảnh và dữ kiện

Một hệ thống phân tích đặt thuê giả định có luồng:

~~~text
app.customer_current ─────> CDC ───> bronze.customer_cdc
                                         |
                                         v
                                  silver.customer_current
                                         |
app.booking_request ───> bronze.booking ──> silver.booking_fact
                                         |
                                         v
                                  gold.booking_count_daily
                                         |
                                         +──> BI cache
                                         +──> nightly CSV export
~~~

**Dữ liệu trước xử lý**: bảng silver.booking_fact chứa đúng một dòng trên mỗi booking_id, không có bản ghi trùng, và gold.booking_count_daily là COUNT(*) theo ngày tạo booking tại Asia/Ho_Chi_Minh.

| booking_id | customer_key | booking_date | Số bản ghi đóng góp |
| --- | --- | --- | ---: |
| R01 | U-A | 2026-11-04 | 1 |
| R02 | U-B | 2026-11-04 | 1 |
| R03 | U-A | 2026-11-04 | 1 |
| R04 | U-C | 2026-11-04 | 1 |
| R05 | U-D | 2026-11-04 | 1 |
| R06 | U-A | 2026-11-05 | 1 |
| R07 | U-B | 2026-11-05 | 1 |

Gold ban đầu:

| Ngày | booking_count |
| --- | ---: |
| 2026-11-04 | 5 |
| 2026-11-05 | 2 |

Vào ngày **2026-12-10**, hai yêu cầu **đã được kiểm tra và phê duyệt**, cùng thuộc mục đích analytics:

- **PR-501 – ERASURE của U-A:** tất cả bản ghi booking của U-A trong dataset phân tích đủ điều kiện xóa; **không có ngoại lệ retention** đối với các bản ghi minh họa. Yêu cầu áp dụng tới Silver, Gold, BI và nightly export đã phân phối; bản thô/snapshot/backup xử lý theo kế hoạch retention được phê duyệt và phải chống replay.
- **PR-502 – RECTIFICATION của U-B:** email hiện tại ở nguồn và silver.customer_current bị ghi sai thành **ub-old@example.test**, cần đổi thành **ub-correct@example.test**. Email không là thuộc tính dùng tính booking_count_daily; BI Customer Directory và CSV Customer Directory đang hiển thị email hiện tại. Quyết định yêu cầu sửa giá trị hiện tại và bản phục vụ tương ứng; không yêu cầu thay đổi lịch sử giao dịch không chứa email.

Giả định identity mapping đã xác nhận rằng **U-A** ánh xạ đúng tới booking R01, R03, R06 và **U-B** tới R02, R07. Không có bảng khác ngoài những bảng được mô tả trong tình huống này; ledger replay có thể lọc dữ liệu analytics theo customer_key. Bản snapshot Gold hiện tại, BI cache và CSV export có thể thay thế; backup được kiểm soát qua quy trình restore cách ly.

**Yêu cầu người học:**

1. Tính số booking_count_daily sau khi thực hiện **PR-501**; nêu bản ghi bị loại và partition Gold cần tính lại.
2. Giải thích **PR-502** cần sửa lớp nào và vì sao **không** làm thay đổi booking_count_daily.
3. Lập thứ tự tác vụ để xóa dữ liệu U-A mà không mất mapping từ U-A sang booking_id.
4. Thiết kế một **negative test** chứng minh backfill từ Bronze cũ không làm U-A xuất hiện lại ở Silver/Gold.
5. Nêu ít nhất năm bằng chứng cần lưu cho hai yêu cầu, phân biệt việc **thành công ở lớp phục vụ** với việc **đã xử lý snapshot/backup**.
6. Nếu nightly CSV đã được chuyển cho đối tác ngoài hệ thống, khi nào mới có thể đánh dấu phần việc của bên nhận là hoàn tất?

### 10.2. Đáp án tự đối chiếu

**1. PR-501:** xóa các hàng **R01, R03, R06** khỏi Silver theo phạm vi đã duyệt. Ngày 04/11 giảm từ 5 xuống **3** (còn R02, R04, R05); ngày 05/11 giảm từ 2 xuống **1** (còn R07). Gold phải tính lại partition **2026-11-04 và 2026-11-05**. Không được tính hai lần khi retry; nên đối chiếu Gold với recompute từ Silver.

**2. PR-502:** sửa giá trị email hiện tại cho **U-B** tại source, đồng bộ CDC/revision xuống silver.customer_current, làm mới **BI Customer Directory** và thay bản **CSV Customer Directory** liên quan. booking_count_daily chỉ COUNT booking_id theo ngày, không đọc email, nên kết quả **3 và 1** sau PR-501 giữ nguyên. Nếu một model tương lai group theo email, lineage sẽ xác định thêm output phải cập nhật.

**3. Trình tự tham khảo:** xác minh policy và subject keys → materialize U-A ↔ R01/R03/R06 → ghi ledger/suppression cho analytics → xóa hoặc hạn chế dữ liệu theo scope ở source/Bronze/Silver → rebuild Gold hai partition → invalidate BI cache và thay/thu hồi export → xử lý snapshot/backup và kiểm chứng → cập nhật task receipts. Phần giữ ngoại lệ không có trong tình huống minh họa; production phải kiểm tra riêng.

**4. Negative test:** dựng input snapshot Bronze cũ vẫn chứa R01/R03/R06; chạy job backfill trong môi trường kiểm thử với ledger revision còn hiệu lực; xác nhận output Silver không chứa customer_key U-A và Gold vẫn là **3 và 1**; log liên kết run ID, ledger revision, input snapshot và output version. Nếu bất cứ hàng nào tái xuất hiện thì pre-publish gate phải chặn.

**5. Bằng chứng:** request ID và policy decision; verified subject token và keyset reference hạn chế; phạm vi asset/owner; source revision hoặc CDC event ID; run ID và input/output dataset version; kết quả kiểm thử 0 hàng của U-A ở Silver/Gold; checksum/phiên bản báo cáo đã làm mới; xác nhận đã invalidated cache; trạng thái cleanup snapshot; lịch retention backup và restore gate; acknowledgment của đối tác. Không ghi email thô trong log nếu không cần thiết.

**6. Phụ thuộc ngoài:** chỉ ghi VERIFIED/COMPLETED cho phần việc đối tác khi đã có **acknowledgment hoặc bằng chứng thực hiện phù hợp cơ chế chia sẻ và thỏa thuận**. Nếu mới gửi thông báo, ghi PENDING_EXTERNAL_ACK; không tự khẳng định một file đã được xóa khỏi hệ thống ngoài.

## 11. Checklist trước khi kết thúc một yêu cầu

Một yêu cầu chỉ nên được đánh dấu hoàn tất theo tiêu chí đã phê duyệt khi:

- [ ] **Phạm vi rõ:** request type, xác minh danh tính, mục đích xử lý, tập khóa, ngoại lệ và thời hạn đã được quyết định?
- [ ] **Có bản đồ phụ thuộc:** nguồn, CDC, Bronze, Silver, Gold, metric, BI, cache, export, ML, log, snapshot, replica và backup đã được rà soát?
- [ ] **Có hành động cho từng asset:** sửa, xóa, hạn chế, giữ hợp lệ, tính lại, thông báo hoặc ngoại lệ có lý do?
- [ ] **Chống hồi sinh dữ liệu:** policy/ledger revision áp vào CDC, retry, backfill, streaming và restore trước publish?
- [ ] **Dữ liệu hiện tại đạt kiểm thử:** không còn hàng trái scope; correction đúng revision; chỉ số Gold khớp recompute?
- [ ] **Các bản sao được quản trị:** view/cache/export đã cập nhật; bên nhận ngoài có receipt hoặc trạng thái chờ minh bạch?
- [ ] **Phiên bản vật lý rõ trạng thái:** time travel, snapshot, object versioning và backup được xử lý hoặc quản trị theo lịch retention hợp lệ?
- [ ] **Có bằng chứng vận hành:** request/task ID, run ID, input/output version, kiểm thử và completion timestamp trong audit tối thiểu, bảo mật?
- [ ] **Có owner nhận residual issue:** mọi BLOCKED, EXEMPT hoặc PENDING đều có người phụ trách và thời điểm đánh giá tiếp?

Một quy trình chỉnh sửa hoặc xóa bền vững là **chuỗi thay đổi có thể truy vết và kiểm chứng trên đồ thị phụ thuộc dữ liệu**. Sửa đúng dữ liệu nguồn là bước khởi đầu; chất lượng của hệ thống thể hiện ở việc các lớp lakehouse, pipeline dbt/Spark, mô hình phân tích, sản phẩm downstream và cơ chế phục hồi **cùng tuân thủ quyết định hợp lệ**, kể cả khi dữ liệu đến muộn hoặc cần chạy lại lịch sử.
