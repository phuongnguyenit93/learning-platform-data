# Xác định đối tượng cần duy nhất và phạm vi áp dụng

**Chương:** Tính duy nhất  
**Module:** `DATA_QUALITY`

Một giao dịch thanh toán được gửi qua message broker ba lần vì consumer xác nhận chậm. Ba **lần tiếp nhận** là có thật, nhưng nghiệp vụ chỉ có **một giao dịch logic**; việc coi mọi dòng raw trùng `event_id` là ba giao dịch sai có thể khiến hệ thống xóa mất dấu vết retry. Ngược lại, nếu cùng `event_id` xuất hiện với **hai số tiền khác nhau**, chọn bừa dòng cuối cùng có thể làm thất lạc một lỗi nghiêm trọng.

Để đánh giá **tính duy nhất (uniqueness)**, câu hỏi đầu tiên không phải “có bao nhiêu dòng trùng?” mà là: **đối tượng nào phải xuất hiện duy nhất, trong phạm vi nào, tại thời điểm nào và theo khóa xác định danh tính nào?** Một mã đơn có thể duy nhất trong một tenant nhưng không duy nhất trên toàn nền tảng. Một đơn hàng có thể có nhiều phiên bản lịch sử nhưng chỉ được có một bản ghi hiện hành. Một sự kiện có thể được truyền lại nhiều lần nhưng không được gây xử lý thanh toán lặp.

Trong module `DATA_QUALITY`, đánh giá tính duy nhất được đặt cạnh **đầy đủ, hợp lệ, chính xác, nhất quán và kịp thời**. Bài này đi từ xác định grain và khóa nghiệp vụ, chọn phạm vi quy tắc, data profiling, SQL/Java đến xử lý bản ghi lỗi và giám sát pipeline.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bản ghi vật lý, đối tượng nghiệp vụ logic, phiên bản dữ liệu và bản ghi hiện hành**.
2. Xác định **khóa định danh** phù hợp và phạm vi duy nhất: toàn hệ thống, tenant, nguồn, đơn hàng, thời gian, trạng thái hoặc phiên bản.
3. Phân biệt **retry giống nhau**, **xung đột nội dung cùng khóa**, **hai đối tượng thật có thuộc tính giống nhau** và **trùng gần đúng cần xác minh**.
4. Thiết kế tử số, mẫu số và chỉ số uniqueness mà không giấu lỗi khóa thiếu hoặc tính lặp theo sai grain.
5. Viết SQL PostgreSQL kiểm tra khóa trùng, bảo toàn thông tin phiên bản và áp dụng ràng buộc `UNIQUE`/partial unique phù hợp.
6. Viết Java cho bộ phân loại sự kiện mới, replay an toàn và xung đột định danh; hiểu giới hạn của bộ nhớ trong tiến trình.
7. Lựa chọn hành động cách ly, đối soát, nạp lại idempotent và giám sát theo nguồn/ngữ cảnh.

## 1. “Một cái” ở cấp nào? Bắt đầu từ grain

**Grain** là cấp chi tiết mà **một dòng** của dataset đại diện. Muốn kiểm tra duy nhất phải định nghĩa rõ một dòng tương ứng với thứ gì.

| Dataset | Một dòng đại diện | Kỳ vọng duy nhất | Dòng trông trùng có luôn sai? |
| --- | --- | --- | --- |
| `raw_event_ingest` | Một **lần nhận thông điệp vật lý**. | `ingest_id` duy nhất; `event_id` **có thể lặp vì retry**. | Không: cùng sự kiện gửi lại có thể hợp lệ về vận chuyển. |
| `canonical_payment_events` | Một **sự kiện thanh toán logic**. | Một dòng cho mỗi khóa sự kiện nghiệp vụ. | Có thể là lỗi nếu khóa trùng, nhất là khi payload mâu thuẫn. |
| `orders_current` | Một **đơn hàng hiện hành**. | Một dòng cho mỗi `(tenant_id, order_id)`. | Hai dòng cùng khóa hiện hành là vi phạm. |
| `orders_history` | Một **phiên bản của đơn hàng**. | Một dòng cho mỗi `(tenant_id, order_id, version)`. | Nhiều version cùng order là **đúng thiết kế**. |
| `order_lines` | Một **dòng hàng của đơn**. | `(tenant_id, order_id, line_no)`. | Một đơn có nhiều dòng hàng là bình thường. |
| `customer_contacts` | Một **phương thức liên hệ gắn với khách**. | Phụ thuộc hợp đồng, ví dụ `(customer_id, contact_type, normalized_value)`. | Hai khách có thể dùng chung email/điện thoại; không tự gộp khách. |

### Ví dụ: cùng khóa đơn nhưng nhiều ý nghĩa

~~~text
orders_history
tenant_id | order_id | version | status
A         | O-1001   | 1       | CREATED
A         | O-1001   | 2       | CONFIRMED
A         | O-1001   | 3       | PAID

orders_current
tenant_id | order_id | status
A         | O-1001   | PAID
~~~

Ba dòng trong `orders_history` **không vi phạm uniqueness** nếu khóa là `(tenant_id, order_id, version)`; chúng mô tả ba thời điểm của một đơn. Ngược lại, nếu `orders_current` có **hai** dòng cho A/O-1001, cần điều tra vì kỳ vọng ở bảng current là **một trạng thái hiện hành**.

**Không được dùng `SELECT DISTINCT *` để “sửa” một dataset chưa hiểu grain.** Hai hàng giống mọi trường có thể là hai lần tiếp nhận cần lưu để truy vết; hai hàng chỉ khác dấu thời gian có thể cùng một sự kiện retry; hai hàng có cùng tên khách có thể là hai người khác nhau.

## 2. Phạm vi duy nhất: toàn cục, theo nhóm và theo thời điểm

Một khóa không tự có ý nghĩa duy nhất ngoài **không gian định danh** mà nguồn cấp khóa đảm bảo.

### 2.1. Toàn cục hay theo tenant/nguồn?

| Quy tắc | Ví dụ khóa | Khi nào phù hợp |
| --- | --- | --- |
| **Duy nhất toàn hệ thống** | `global_transaction_uuid` | Chỉ khi dịch vụ phát ID **cam kết không lặp trên mọi tenant/nguồn**. |
| **Duy nhất theo tenant** | `(tenant_id, order_id)` | Mỗi tenant có bộ đếm đơn riêng, ID có thể lặp giữa tenant A/B. |
| **Duy nhất theo tenant và nguồn** | `(tenant_id, source_system, event_id)` | Mỗi connector/producer cấp event ID riêng, một event ID có thể xuất hiện ở nguồn khác. |
| **Duy nhất trong đơn** | `(tenant_id, order_id, line_no)` | `line_no=1` được dùng lại ở mọi đơn. |
| **Duy nhất theo phiên bản** | `(tenant_id, order_id, version)` | Cùng đơn có nhiều trạng thái lịch sử hợp lệ. |
| **Chỉ một bản ghi đang hoạt động** | `(tenant_id, order_id)` khi `is_current=true` | Lịch sử nhiều dòng nhưng chỉ được có một dòng current. |

**Đừng tự thêm `source_system` vào mọi khóa.** Nếu cùng một **đơn hàng logic** được đồng bộ qua OMS và ERP, thêm `source_system` có thể khiến cùng một đơn được coi là hai thực thể hợp lệ ở bảng canonical. Nguồn là thành phần khóa chỉ khi **hợp đồng định danh** xác nhận khóa được cấp độc lập theo nguồn.

### 2.2. Phạm vi thời gian

Một mã khuyến mại `PROMO10` có thể được **tái sử dụng ở chiến dịch khác** nếu hợp đồng cho phép. Một đơn hàng hiện hành lại không được “quên” tính duy nhất chỉ vì bước kiểm tra chia dữ liệu theo tháng nhận.

Ba lựa chọn khác nhau:

1. **Duy nhất trọn vòng đời:** một khóa logic không được cấp lại sau khi đối tượng kết thúc; kiểm tra trên toàn bộ thời gian phù hợp.
2. **Duy nhất trong một tập/phiên bản xác định:** ví dụ một SKU duy nhất trong một kho tại **snapshot ngày chốt**.
3. **Không có khoảng hiệu lực chồng lấn:** một đối tượng có thể có nhiều phiên bản theo thời gian, nhưng **không được có hai phiên bản cùng hiệu lực tại một thời điểm**.

Chọn phạm vi “theo ngày” chỉ vì dữ liệu được partition theo ngày **không** có nghĩa hợp đồng nghiệp vụ cho phép trùng khóa giữa hai ngày. Nếu bảng được chia theo `ingested_at`, một sự kiện gửi lại vào ngày sau có thể trốn khỏi truy vấn kiểm tra trùng chỉ trong ngày.

### 2.3. Điều kiện áp dụng của quy tắc

Ví dụ bảng liên hệ khách hàng quy định **chỉ một liên hệ mặc định đang hoạt động** cho mỗi `(tenant_id, customer_id, contact_type)`. Các liên hệ không mặc định hoặc đã hết hiệu lực không chịu **chính quy tắc đó**, nhưng vẫn chịu kiểm tra ID/dữ liệu khác.

| Dòng dữ liệu | Có thuộc quy tắc “một contact mặc định đang hoạt động” không? |
| --- | --- |
| `is_active=true, is_primary=true` | **Có**: cần duy nhất theo bộ khóa khách + loại liên hệ. |
| `is_active=true, is_primary=false` | **Không áp dụng** cho quy tắc này; có thể có nhiều dòng. |
| `is_active=false` | **Không áp dụng** cho quy tắc hiện hành; lịch sử giữ được. |
| `is_active=NULL` hoặc thiếu `contact_type` | **UNKNOWN_CONTEXT**; không tự loại khỏi mẫu số và tuyên bố đạt. |

**Không áp dụng** khác với **được miễn trừ**. Nếu hai contact chính cùng hoạt động là lỗi nhưng được người có quyền cho phép tạm thời, đó là một vi phạm có **waiver**, không phải một PASS thật về uniqueness.

## 3. Khóa kỹ thuật, khóa nghiệp vụ và dữ liệu nhận diện

### 3.1. Khóa kỹ thuật không thay khóa nghiệp vụ

Giả sử:

~~~text
ingest_id | tenant_id | payment_id | amount_vnd
10001     | A         | PAY-07     | 500000
10002     | A         | PAY-07     | 500000
10003     | A         | PAY-07     | 750000
~~~

`ingest_id` luôn khác nhau, nên ràng buộc duy nhất trên `ingest_id` **đạt**. Nhưng theo `(tenant_id, payment_id)` có **ba lần xuất hiện**. Hai dòng đầu có thể là retry, còn dòng thứ ba có cùng ID nhưng số tiền khác: **xung đột định danh/payload** cần điều tra.

**Surrogate key** như `id BIGSERIAL` hữu ích cho lưu trữ và truy vết, nhưng không tự bảo đảm **một thực thể nghiệp vụ chỉ tồn tại một lần**. Nên ghi rõ cả **physical key** và **business/event key** trong hợp đồng kiểm tra.

### 3.2. Thuộc tính giống nhau không chứng minh cùng một đối tượng

- Hai người có cùng tên và ngày sinh **chưa chắc là một người**.
- Hai tài khoản dùng chung email có thể đúng nghiệp vụ (tài khoản gia đình, địa chỉ chung) hoặc vi phạm hợp đồng — phải xác minh.
- Hai đơn có cùng `amount`, `customer_id`, `created_at` gần nhau vẫn có thể là hai giao dịch thật.
- Hai dòng có payload hệt nhau nhưng **event ID khác** có thể là hai sự kiện có ý nghĩa khác nhau hoặc do producer tạo ID mới khi retry. Cần xác minh nguồn và cơ chế idempotency.

Đừng biến điều kiện “email bằng nhau” hoặc “cùng số tiền trong 5 phút” thành lệnh **xóa/gộp khách hàng tự động** nếu chưa có chính sách identity resolution và bằng chứng nghiệp vụ.

### 3.3. Chuẩn hóa khóa và xử lý NULL

| Vấn đề | Nguy cơ | Hướng xử lý |
| --- | --- | --- |
| `NULL` hoặc chuỗi rỗng trong một thành phần khóa | Không biết danh tính, khó kết luận các dòng có trùng không. | Gắn **INVALID_KEY / UNKNOWN_IDENTITY** trước khi tính uniqueness của khóa hợp lệ. |
| Khoảng trắng đầu/cuối | `'O-1001'` và `' O-1001'` khác về chuỗi raw. | Chỉ trim khi hợp đồng cho phép, lưu raw + normalized. |
| Hoa/thường | `abc` và `ABC` có thể là cùng mã hoặc hai mã khác nhau. | Xác định case-sensitive/case-insensitive theo nguồn; không tự `LOWER` mã thanh toán. |
| Unicode | Ký tự ghép và tách có thể nhìn giống nhau. | Chốt Unicode normalization nếu cần, kiểm tra xung đột sau chuẩn hóa. |
| Mã tự tạo theo nguồn | `event_id=7` lặp ở nhiều nguồn. | Thêm namespace/producer vào khóa khi nguồn cam kết như vậy. |
| Khóa bị tái sử dụng | ID cũ được cấp lại cho sự kiện mới. | Xác minh vòng đời và namespace; không “đếm DISTINCT” để che vi phạm. |

Trong SQL, `COUNT(DISTINCT event_id)` **bỏ qua NULL**. Ngoài ra, ràng buộc `UNIQUE` của PostgreSQL mặc định cho phép nhiều giá trị `NULL` theo ngữ nghĩa **NULL là khác nhau**. Do đó, để định danh đáng tin cậy phải có **kiểm tra đầy đủ của khóa** và ràng buộc `NOT NULL` khi hợp đồng yêu cầu. PostgreSQL 15+ còn có `UNIQUE NULLS NOT DISTINCT` nhưng đây là một lựa chọn ràng buộc riêng, **không thay thế** quy định trường định danh bắt buộc hiện diện.

## 4. Phân biệt bản sao truyền lại với bản ghi trùng sai nghiệp vụ

Trong hệ thống CDC, Kafka, queue hoặc webhook, các lần nhận lặp có thể xuất hiện trong cơ chế giao **at-least-once**. Vì thế phải có hai lớp đánh giá:

1. **Lớp raw/transport:** ghi mọi lần nhận với `ingest_id` và metadata; đo `replay_rate`, số lần nhận lại, lỗi không có event ID.
2. **Lớp canonical/điểm sử dụng:** mỗi sự kiện nghiệp vụ chỉ có một **bản đại diện đã xác định**, không phát sinh hiệu ứng phụ hai lần.

### 4.1. Bốn trường hợp khi gặp cùng business key

| Tình huống | Diễn giải | Hành động |
| --- | --- | --- |
| Khóa chưa từng xuất hiện, payload hợp lệ | **Sự kiện logic mới**. | Chèn vào kho canonical trong transaction có ràng buộc duy nhất. |
| Khóa đã xuất hiện, payload canonical **giống nhau** | **Idempotent replay** có thể chấp nhận ở raw. | Ghi số lần retry, không nhân bản nghiệp vụ/ghi tiền lần nữa. |
| Khóa đã xuất hiện, payload canonical **khác nhau** | **PAYLOAD_CONFLICT** hoặc hợp đồng cho phép cập nhật bằng revision (phải được xác nhận). | Cách ly, điều tra nguồn, không tùy ý dùng `last arrival wins`. |
| Khóa thiếu hoặc không xác định được namespace | **INVALID_KEY/UNKNOWN_CONTEXT**. | Kiểm tra completeness/validity của khóa, không gộp tất cả NULL thành một đối tượng. |

Một `event_id` có thể đại diện **một thông điệp bất biến** hoặc **một đối tượng thay đổi qua các phiên bản**. Nếu sự kiện là bất biến, cùng ID với payload khác là lỗi. Nếu là record upsert, cần khóa bao gồm **version/revision** và quy tắc thứ tự; không được dùng cùng một chính sách duy nhất cho cả hai loại.

### 4.2. Vì sao “trùng hoàn toàn” vẫn phải có căn cứ?

Một chuỗi JSON raw có thể khác thứ tự khóa nhưng cùng ý nghĩa. Ngược lại, hai payload có cùng một fingerprint được tạo bởi hàm băm vẫn có khả năng va chạm về lý thuyết. Khi dùng `payload_digest`:

- Chốt cách tạo **canonical payload** (loại bỏ metadata vận chuyển nào, thứ tự trường, kiểu số, timestamp, Unicode, trường mặc định).
- Ghi `canonicalization_version` và thuật toán digest có mức rủi ro phù hợp.
- Nếu digest trùng, có thể dùng đó làm tín hiệu replay theo chính sách; với quy trình quan trọng có thể đối chiếu payload canonical thực sự hoặc lưu tham chiếu để điều tra.
- Nếu digest **khác** cùng khóa, không im lặng chọn một dòng.

Trong ví dụ SQL dưới đây, dùng **JSONB canonical đã được xác thực** để nhóm các giá trị payload, nhằm tránh nhầm một hash bằng nhau với bằng chứng tuyệt đối. Dữ liệu nhạy cảm nên được lưu với kiểm soát truy cập và **không** xuất nguyên payload trong dashboard.

## 5. Ví dụ xuyên suốt: số lần tiếp nhận và sự kiện logic

Giả sử một cửa sổ gồm **10.000 lần tiếp nhận vật lý**:

- **300 lần** không có đủ bộ khóa `(tenant_id, source_system, event_id)`.
- **9.700 lần** có khóa hợp lệ.
- Các lần có khóa hợp lệ đại diện cho **9.400 khóa sự kiện logic phân biệt**.
- Trong **9.400 nhóm khóa**, có **9.150 nhóm chỉ nhận một lần** và **250 nhóm nhận nhiều lần**.
- Tổng số dòng của 250 nhóm nhận nhiều lần là **550**, nên số dòng nhận dư so với một bản đại diện cho mỗi nhóm là **550 − 250 = 300**.
- Trong 250 nhóm nhiều lần, sau đối chiếu nội dung canonical đáng tin cậy, **220 nhóm chỉ là gửi lại giống nhau** và **30 nhóm có ít nhất hai payload khác nhau**.

| Chỉ số | Giá trị | Diễn giải |
| --- | ---: | --- |
| Tổng lần tiếp nhận vật lý | 10.000 | Không phải số sự kiện nghiệp vụ. |
| Lần tiếp nhận thiếu khóa | 300 | Chưa thể xác định danh tính logic. |
| Lần tiếp nhận có khóa | 9.700 | Có thể phân nhóm theo đúng khóa. |
| Khóa logic phân biệt | 9.400 | Tập nhóm khóa đã xác định. |
| Nhóm chỉ có một lần nhận | 9.150 | Không có replay trong cửa sổ quan sát. |
| Nhóm có nhiều lần nhận | 250 | Cần kiểm tra payload để phân loại. |
| Dòng raw dư so với số khóa phân biệt | 300 | Phản ánh số lần nhận lại, không đồng nghĩa 300 lỗi nghiệp vụ. |
| Nhóm replay cùng nội dung | 220 | Có thể xử lý idempotent, không sinh giao dịch mới. |
| Nhóm payload mâu thuẫn | 30 | Cần cách ly/đối soát nguồn. |

**Tỷ lệ nhóm có payload xung đột trên nhóm khóa hợp lệ**:

\[
\operatorname{ConflictGroupRate}
=\frac{30}{9\,400}\times100\%
\approx0{,}319\%.
\]

**Tỷ lệ nhóm có danh tính và nội dung không xung đột trong tập đã định danh** (giả định mọi payload đều đọc được):

\[
\frac{9\,150+220}{9\,400}\times100\%
=\frac{9\,370}{9\,400}\times100\%
\approx99{,}68\%.
\]

**Tỷ lệ lần nhận thiếu khóa**:

\[
\frac{300}{10\,000}\times100\%=3{,}00\%.
\]

Đừng lấy `9.400/10.000 = 94%` rồi gọi là “tỷ lệ duy nhất của nghiệp vụ”: mẫu số chứa **300 dòng thiếu khóa** và **retry hợp lệ**. Cũng đừng gọi 99,68% là **“đã nhận đủ sự kiện nguồn”**: để biết completeness phải có danh sách/manifest sự kiện **dự kiến**, kể cả những sự kiện chưa bao giờ đến.

### Vấn đề cửa sổ và phạm vi nhóm

Nếu các event ID có thể được gửi lại sau 24 giờ, một cửa sổ nhận 15 phút **không đủ** để tuyên bố sự kiện chưa từng xuất hiện trước đó. Muốn kiểm soát idempotency trọn vòng đời, cần tra **kho khóa đã xử lý bền vững** trên toàn phạm vi định danh, không chỉ nhóm trên batch hiện tại.

Trong `DATA_QUALITY`, đo uniqueness **ở batch** hữu ích để profiling và cảnh báo; bảo đảm uniqueness **trong production** còn cần cơ chế lưu trữ, transaction và chính sách retention phù hợp.

## 6. SQL PostgreSQL: profiling các khóa sự kiện logic

Giả sử bảng raw đã được tạo với cấu trúc sau:

~~~text
raw_event_ingest(
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    source_system TEXT,
    event_id TEXT,
    event_type TEXT,
    canonical_payload JSONB,
    canonicalization_version TEXT,
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL
)
~~~

**Giả định dùng trong bài:** mỗi `ingest_id` là một lần tiếp nhận. Cột `canonical_payload` được tạo bởi quy trình chuẩn hóa có hợp đồng rõ; để chứng minh replay **giống nhau**, phiên bản chuẩn hóa của các lần nhận cùng khóa phải tương thích. Các truy vấn kiểm tra cửa sổ `ingested_at` **[01/11/2026 00:00, 02/11/2026 00:00), UTC+07**. Kết quả chỉ nói về cửa sổ đó, không chứng minh tính duy nhất xuyên thời gian.

### 6.1. Tìm nhóm khóa trùng và phân loại theo payload

~~~sql
WITH scoped AS (
    SELECT
        ingest_id, tenant_id, source_system, event_id,
        canonical_payload, canonicalization_version,
        ingested_at
    FROM raw_event_ingest
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
valid_keys AS (
    SELECT *
    FROM scoped
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND source_system IS NOT NULL AND BTRIM(source_system) <> ''
      AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
),
per_key AS (
    SELECT
        tenant_id, source_system, event_id,
        COUNT(*) AS physical_receipts,
        COUNT(DISTINCT canonical_payload) AS payload_variants,
        COUNT(DISTINCT canonicalization_version)
            AS canonicalization_versions,
        COUNT(*) FILTER (
            WHERE canonical_payload IS NULL
               OR canonicalization_version IS NULL
        ) AS incomplete_payload_rows,
        MIN(ingested_at) AS first_ingested_at,
        MAX(ingested_at) AS last_ingested_at
    FROM valid_keys
    GROUP BY tenant_id, source_system, event_id
),
classified AS (
    SELECT *,
        CASE
            WHEN incomplete_payload_rows > 0
              OR canonicalization_versions <> 1
                THEN 'UNVERIFIABLE_PAYLOAD'
            WHEN physical_receipts = 1
                THEN 'SINGLE_RECEIPT'
            WHEN payload_variants = 1
                THEN 'IDENTICAL_REPLAY'
            ELSE 'PAYLOAD_CONFLICT'
        END AS duplication_state
    FROM per_key
)
SELECT
    tenant_id, source_system, event_id,
    physical_receipts,
    physical_receipts - 1 AS extra_receipts_in_window,
    payload_variants,
    duplication_state,
    first_ingested_at,
    last_ingested_at
FROM classified
WHERE physical_receipts > 1
   OR duplication_state = 'UNVERIFIABLE_PAYLOAD'
ORDER BY physical_receipts DESC, tenant_id, source_system, event_id;
~~~

**Vì sao không gộp mọi nhóm `COUNT(*) > 1` thành lỗi nghiệp vụ?**

- `IDENTICAL_REPLAY` biểu thị **nhiều lần nhận cùng một sự kiện logic theo dữ liệu canonical đã đối chiếu**. Nó cần đo lưu lượng retry và kiểm tra **idempotent processing**, nhưng không đương nhiên tạo nhiều giao dịch.
- `PAYLOAD_CONFLICT` cho biết **cùng khóa nhưng nội dung khác**, cần xác minh event ID có phải bất biến và các biến thể thuộc phạm vi nào.
- `UNVERIFIABLE_PAYLOAD` nghĩa là **thiếu payload hoặc version chuẩn hóa không thống nhất**, không đủ căn cứ gọi là replay an toàn.
- `COUNT(DISTINCT canonical_payload)` trong PostgreSQL không tính `NULL`; vì vậy truy vấn **đếm thiếu payload riêng**, tránh kết luận tất cả bản ghi giống nhau chỉ vì có một payload duy nhất không NULL.
- `canonicalization_versions <> 1` giúp phát hiện các lần nhận cùng khóa được so bằng quy tắc chuẩn hóa khác nhau. Một version khác chưa chắc là payload sai; cần chuẩn hóa/đánh giá lại có kiểm soát.

**Giới hạn:** JSONB có cách chuẩn hóa/so sánh của PostgreSQL. Nếu payload đã bị bỏ trường quan trọng hoặc làm tròn sai trước khi lưu JSONB, phép so không thể khôi phục sự thật. Nên giữ **raw payload có phân quyền** và `canonicalization_version` để điều tra nguồn dữ liệu.

### 6.2. Tổng hợp chỉ số theo nguồn, không tính một dòng hai lần

Sử dụng lại các CTE `scoped`, `valid_keys`, `per_key` và `classified` ở phần trước, thay `SELECT` cuối bằng:

~~~sql
SELECT
    tenant_id,
    source_system,
    COUNT(*) AS distinct_logical_keys,
    SUM(physical_receipts) AS physical_receipts_with_valid_key,
    SUM(physical_receipts - 1) AS extra_physical_receipts,
    COUNT(*) FILTER (
        WHERE duplication_state = 'SINGLE_RECEIPT'
    ) AS single_receipt_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'IDENTICAL_REPLAY'
    ) AS identical_replay_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'PAYLOAD_CONFLICT'
    ) AS conflict_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'UNVERIFIABLE_PAYLOAD'
    ) AS unverified_keys,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE duplication_state = 'PAYLOAD_CONFLICT'
        ) / NULLIF(COUNT(*), 0), 4
    ) AS conflict_group_pct
FROM classified
GROUP BY tenant_id, source_system
ORDER BY conflict_keys DESC, distinct_logical_keys DESC;
~~~

Những đại lượng này có **grain là nhóm khóa logic**, ngoại trừ `physical_receipts_with_valid_key` và `extra_physical_receipts`. **Không** lấy tổng `conflict_keys` rồi khẳng định đó là số dòng raw xung đột: một nhóm có thể chứa 2, 5 hoặc 50 lần tiếp nhận.

Để báo đầy đủ, bổ sung số **lần nhận thiếu khóa**, được đo trực tiếp từ `scoped`:

~~~sql
SELECT
    COUNT(*) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR source_system IS NULL OR BTRIM(source_system) = ''
           OR event_id IS NULL OR BTRIM(event_id) = ''
    ) AS invalid_key_receipts
FROM raw_event_ingest
WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07';
~~~

Nếu `invalid_key_receipts` lớn, không nên báo `conflict_group_pct` của những dòng có khóa rồi kết luận toàn bộ đầu vào đạt uniqueness. Một nguồn thiếu ID có thể làm dữ liệu trông **không có trùng** chỉ vì không đủ khóa để phân loại.

### 6.3. Tìm khóa trùng ở bảng bản ghi hiện hành

Giả sử `orders_current` phải có **một dòng mỗi `(tenant_id, order_id)`**. Tìm vi phạm:

~~~sql
SELECT
    tenant_id, order_id,
    COUNT(*) AS active_rows
FROM orders_current
WHERE is_current = TRUE
GROUP BY tenant_id, order_id
HAVING COUNT(*) > 1
ORDER BY active_rows DESC, tenant_id, order_id;
~~~

**Đây là truy vấn profiling**. Nó không chứng minh các khóa hợp lệ nếu `tenant_id` hoặc `order_id` NULL; cần kiểm tra các trường bắt buộc và giá trị rỗng riêng. Bảng `orders_current` đã thực sự chỉ chứa bản ghi hiện hành thì không cần cờ `is_current`; dùng đúng schema thực tế để tránh mâu thuẫn grain.

### 6.4. Trường hợp nhiều phiên bản lịch sử nhưng không được chồng hiệu lực

Giả sử `orders_history` có `valid_from TIMESTAMPTZ`, `valid_to TIMESTAMPTZ` (NULL nghĩa là chưa có ngày kết thúc) và `version`. Quy tắc là **không có hai khoảng hiệu lực chồng nhau** trên cùng đơn, với khoảng dạng **[valid_from, valid_to)**:

~~~sql
SELECT
    a.tenant_id, a.order_id,
    a.version AS version_a,
    b.version AS version_b,
    a.valid_from AS a_from, a.valid_to AS a_to,
    b.valid_from AS b_from, b.valid_to AS b_to
FROM orders_history AS a
JOIN orders_history AS b
  ON b.tenant_id = a.tenant_id
 AND b.order_id = a.order_id
 AND b.version > a.version
WHERE a.valid_from IS NOT NULL
  AND b.valid_from IS NOT NULL
  AND (a.valid_to IS NULL OR a.valid_from < a.valid_to)
  AND (b.valid_to IS NULL OR b.valid_from < b.valid_to)
  AND tstzrange(a.valid_from, a.valid_to, '[)')
      && tstzrange(b.valid_from, b.valid_to, '[)');
~~~

**Giải thích:** `&&` kiểm tra hai khoảng thời gian **có phần giao**. Hai phiên bản có ranh giới `valid_to = valid_from` **không chồng nhau** theo quy ước [). `b.version > a.version` chỉ liệt kê một lần cho mỗi cặp và giả định `version` là duy nhất theo đơn; nếu version trùng, phải phát hiện vi phạm khóa phiên bản **trước**. Dòng có khoảng thời gian không hợp lệ phải có **rule riêng**; truy vấn hiện bỏ qua nó chứ không công nhận PASS.

Không dùng `ROW_NUMBER() = 1` để tự giải quyết hai bản ghi hiện hành mâu thuẫn nếu chưa biết phiên bản nào thực sự có hiệu lực.

## 7. Từ kiểm tra batch đến ràng buộc dữ liệu khi ghi

SQL profiling có thể tìm được dòng trùng **sau khi đã ghi**, nhưng không ngăn hai tiến trình cùng chèn một khóa. Cần phân biệt:

- **Phát hiện** (dùng `GROUP BY / HAVING COUNT(*) > 1`, so payload và chỉ số).
- **Ngăn vi phạm** (dùng ràng buộc duy nhất đúng grain, transaction và idempotency).
- **Giải quyết xung đột** (cần hợp đồng nguồn và chính sách xử lý, không phải `DISTINCT` đơn thuần).

### 7.1. Ví dụ ràng buộc trên các bảng canonical

Trong PostgreSQL, nếu bảng canonical chứa **một sự kiện logic mỗi namespace** và các thành phần khóa đã được xác nhận **NOT NULL**:

~~~sql
CREATE TABLE canonical_events (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    canonical_payload JSONB NOT NULL,
    first_ingested_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);
~~~

Khóa chính nhiều cột ngăn **hai dòng cùng khóa trong bảng canonical**. Raw ingest vẫn có thể lưu nhiều lần tiếp nhận với `ingest_id` riêng phục vụ kiểm toán.

Một bảng lịch sử cho phép nhiều version nhưng chỉ một dòng đang hiệu lực có thể dùng **partial unique index**:

~~~sql
-- Giả sử tenant_id và order_id đã có ràng buộc NOT NULL.
CREATE UNIQUE INDEX uq_order_one_current
ON orders_history (tenant_id, order_id)
WHERE is_current = TRUE;
~~~

Index này **chỉ ngăn hai dòng `is_current=TRUE` cho cùng đơn**, không ngăn trùng `version` hoặc khoảng `valid_from/valid_to` chồng nhau ở hai dòng đều không current. Các quy tắc đó cần kiểm tra hoặc ràng buộc riêng.

**Lưu ý triển khai:** DDL trên chỉ là ví dụ thiết kế, không chạy trên database sản xuất trong bài. Nếu đang có trùng, tạo unique index có thể thất bại; cần profiling, xác minh dữ liệu và kế hoạch migration. Với **bảng partition**, các ràng buộc uniqueness trong PostgreSQL có giới hạn liên quan đến khóa partition; index chỉ duy nhất trong từng partition không bảo đảm **duy nhất toàn thời gian** nếu hợp đồng cấp ID toàn cục.

### 7.2. Chống hiệu ứng phụ lặp bằng idempotency

Đối với sự kiện thanh toán, thứ cần bảo đảm không chỉ là “một row canonical” mà còn là **không thu tiền/ghi sổ hai lần**. Có thể áp dụng:

1. Một **idempotency key** ổn định được nguồn xác nhận theo phạm vi tenant và nghiệp vụ.
2. Một **bảng khóa đã xử lý bền vững** có unique constraint.
3. Ghi nhận khóa và **kết quả nghiệp vụ** trong một transaction hoặc một giao thức đảm bảo không tạo hiệu ứng phụ hai lần.
4. Khi nhận lại cùng khóa và **cùng payload hợp lệ**, trả kết quả xử lý cũ hoặc bỏ qua hiệu ứng phụ mới, đồng thời ghi số replay.
5. Khi cùng khóa nhưng **payload khác**, ghi `PAYLOAD_CONFLICT` và xử lý sự cố; **không** dùng `ON CONFLICT DO UPDATE` một cách mù quáng để sửa đè số tiền.

Hai tiến trình cùng chạy `SELECT COUNT(*)` để xem khóa có tồn tại, rồi đều thấy 0 và cùng `INSERT` là tình huống **race condition**. Ràng buộc duy nhất phải được kiểm tra **ngay tại storage/transaction boundary**; truy vấn profiling định kỳ không thể thay thế nó.

### 7.3. `INSERT ... ON CONFLICT` không tự giải quyết ý nghĩa nghiệp vụ

Một lệnh `ON CONFLICT DO NOTHING` chỉ ngăn thêm một dòng trùng khóa ở bảng đích. Nó **không chứng minh payload mới giống bản ghi cũ**. Quy trình ingest vẫn phải lưu nhận dạng input, đối chiếu nội dung và ghi cảnh báo nếu cùng ID nhưng dữ liệu khác.

Nếu hệ thống cho phép chỉnh sửa một đối tượng qua các phiên bản, sử dụng **revision/version và điều kiện chuyển trạng thái**; không tự áp dụng “last arrival wins” cho event bất biến.

## 8. Java 17+: phân loại sự kiện mới, replay và xung đột

Mã Java minh họa kiểm tra **một sự kiện logic theo `(tenant_id, source_system, event_id)`** và phân loại ba tình huống: mới, replay cùng nội dung và xung đột cùng ID. Dữ liệu `payloadDigest` đã được tạo bởi bộ chuẩn hóa được tin cậy; đây là **tín hiệu so khớp minh họa**, không phải bằng chứng tuyệt đối để xử lý tiền.

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

enum UniquenessState {
    NEW_LOGICAL_EVENT,
    IDEMPOTENT_REPLAY,
    PAYLOAD_CONFLICT,
    INVALID_KEY,
    MISSING_FINGERPRINT
}

record EventKey(
        String tenantId,
        String sourceSystem,
        String eventId) {}

record EventReceipt(
        String tenantId,
        String sourceSystem,
        String eventId,
        String payloadDigest) {}

record UniquenessDecision(
        UniquenessState state,
        EventKey businessKey,
        String reasonCode) {}

final class InMemoryDedupeExample {
    // Chỉ dùng minh họa trong một tiến trình, KHÔNG phải
    // kho idempotency bền vững cho production.
    private final Map<EventKey, String> firstDigest =
            new ConcurrentHashMap<>();

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    UniquenessDecision evaluate(EventReceipt input) {
        if (input == null
                || blank(input.tenantId())
                || blank(input.sourceSystem())
                || blank(input.eventId())) {
            return new UniquenessDecision(
                    UniquenessState.INVALID_KEY,
                    null, "BUSINESS_IDENTITY_UNKNOWN");
        }

        EventKey key = new EventKey(
                input.tenantId(),
                input.sourceSystem(),
                input.eventId());

        if (blank(input.payloadDigest())) {
            return new UniquenessDecision(
                    UniquenessState.MISSING_FINGERPRINT,
                    key, "PAYLOAD_NOT_COMPARABLE");
        }

        String previous = firstDigest.putIfAbsent(
                key, input.payloadDigest());

        if (previous == null) {
            return new UniquenessDecision(
                    UniquenessState.NEW_LOGICAL_EVENT,
                    key, "FIRST_SEEN");
        }
        if (previous.equals(input.payloadDigest())) {
            return new UniquenessDecision(
                    UniquenessState.IDEMPOTENT_REPLAY,
                    key, "SAME_FINGERPRINT");
        }
        return new UniquenessDecision(
                UniquenessState.PAYLOAD_CONFLICT,
                key, "SAME_KEY_DIFFERENT_PAYLOAD");
    }
}
~~~

**Đọc đúng giới hạn của mã:**

- `ConcurrentHashMap.putIfAbsent` chặn race đơn giản khi cùng tiến trình nhận đồng thời một khóa, nhưng map này **mất khi tiến trình khởi động lại** và **không chia sẻ giữa nhiều instance**. Nó không bảo vệ transaction/hiệu ứng phụ downstream.
- `payloadDigest` bằng nhau là **điều kiện được chính sách dùng để suy replay**, với giả định cùng canonicalization và digest tin cậy. Trong hệ thống trọng yếu, phải có thiết kế xác minh payload, xử lý xung đột và bằng chứng gốc tương ứng.
- Mã không trim hoặc viết thường ID một cách ngầm định: `"O-1"` và `" O-1"` khác nhau. Nếu hợp đồng cho phép chuẩn hóa khóa, triển khai ở tầng có **version** và kiểm tra xung đột sau chuẩn hóa.
- Trả `INVALID_KEY` hoặc `MISSING_FINGERPRINT` giúp tách thiếu dữ liệu với lỗi uniqueness; không ép chúng thành replay hay PASS.
- Java hiện minh họa luồng **event bất biến**. Với trạng thái order có nhiều revision hợp lệ, hãy dùng khóa `(tenant, order, revision)` và rule xử lý thứ tự/cập nhật riêng.

### 8.1. Ma trận kiểm thử

| Ca | Đầu vào và trạng thái trước đó | Kết quả mong đợi |
| --- | --- | --- |
| T1 | Chưa có `(A,WEB,E-1)`, digest `H1` | `NEW_LOGICAL_EVENT` |
| T2 | Nhận lại `(A,WEB,E-1)` với digest `H1` | `IDEMPOTENT_REPLAY` |
| T3 | Nhận lại `(A,WEB,E-1)` với digest `H2` | `PAYLOAD_CONFLICT` |
| T4 | `(B,WEB,E-1)` với `H2` | `NEW_LOGICAL_EVENT` vì tenant khác |
| T5 | `(A,POS,E-1)` với `H2` | `NEW_LOGICAL_EVENT` nếu event ID được cấp riêng theo source |
| T6 | Thiếu tenant hoặc event ID | `INVALID_KEY` |
| T7 | Có khóa nhưng thiếu digest | `MISSING_FINGERPRINT` |
| T8 | Hai thread cùng chèn một khóa, cùng digest | Tối đa một kết quả NEW trong **một instance**; kết quả còn lại REPLAY |
| T9 | Hai instance khác nhau cùng nhận một khóa | Cần **storage/transaction** bền vững; map in-memory không bảo đảm |
| T10 | Cùng ID, payload khác vì schema version chuẩn hóa thay đổi | Chưa thể tự kết luận replay hay lỗi; phải xem contract/version |

Trong test thật, phải thử thêm **restart**, replay sau nhiều ngày, dữ liệu ngoài thứ tự, khóa có Unicode, hàng bị cách ly rồi phát lại và transaction thất bại giữa lúc ghi khóa với lúc thực hiện tác vụ nghiệp vụ.

## 9. Duy nhất chính xác tuyệt đối và phát hiện trùng gần đúng

**Exact duplicate** và **near duplicate/entity resolution** là hai vấn đề khác nhau:

| Dạng | Ví dụ | Kết luận có thể rút ra |
| --- | --- | --- |
| Trùng **khóa nghiệp vụ** | `(tenant=A, order_id=O-7)` xuất hiện hai dòng current | Có bằng chứng vi phạm rule “một dòng current”, cần điều tra. |
| Trùng **payload, cùng ID bất biến** | Cùng `event_id` và nội dung canonical | Ứng viên replay idempotent, phải kiểm tra xử lý downstream. |
| Trùng **payload, khác ID** | Hai order có mọi trường nội dung giống nhau | Có thể là hai đơn thật hoặc producer cấp lại ID; không xóa tự động. |
| Trùng **email/điện thoại** | Hai khách khai cùng email | Không đủ chứng cứ hai khách là một; cần hợp đồng và kiểm tra quyền sử dụng. |
| Trùng **gần đúng** | `Nguyễn Văn A` và `Nguyen Van A` | Chỉ là **ứng viên** trùng, không phải xác nhận danh tính. |

Nếu tổ chức áp dụng entity matching bằng `normalized_name + date_of_birth`, phải phân tích false positive/false negative, bảo vệ dữ liệu cá nhân và yêu cầu **xác minh trước khi gộp**. Một fuzzy score cao không thay thế khóa nghiệp vụ có thẩm quyền; không dùng ngưỡng similarity tùy ý làm quy tắc xóa người dùng.

Với dữ liệu nhạy cảm, hạn chế đưa tên, email, số điện thoại, payload đầy đủ vào log chất lượng. Ưu tiên tham chiếu an toàn, mã vi phạm và kho bằng chứng có phân quyền.

## 10. Chỉ số, ngưỡng và hành động vận hành

### 10.1. Định nghĩa chỉ số theo đúng đơn vị

| Chỉ số | Tử số / mẫu số | Điều cần ghi kèm |
| --- | --- | --- |
| **Invalid-key receipt rate** | Lần nhận thiếu bộ khóa / tổng lần nhận. | Đo **completeness/validity của khóa** trước uniqueness. |
| **Repeated-key group rate** | Nhóm khóa có hơn một lần nhận / tổng nhóm khóa hợp lệ. | Chỉ đo sự lặp trong **cửa sổ quan sát**, chưa chứng minh nghiệp vụ bị nhân đôi. |
| **Extra physical receipt rate** | Dòng raw dư so với một lần/khóa / số lần nhận có khóa. | Nhận diện lưu lượng retry, không phải số giao dịch lặp. |
| **Conflicting-key group rate** | Nhóm khóa có nhiều payload xung đột / tổng nhóm khóa hợp lệ, so được. | Báo riêng nhóm `UNVERIFIABLE_PAYLOAD`. |
| **Canonical unique-key violation count** | Số khóa trong bảng canonical có hơn một dòng đang có hiệu lực. | Mẫu số theo số khóa canonical hợp lệ và phạm vi current. |
| **Duplicate business-effect count** | Số nghiệp vụ bị xử lý hiệu ứng phụ hơn một lần trên cùng idempotency key. | Cần bằng chứng downstream, không suy chỉ từ raw retry. |
| **Identity resolution review backlog** | Số cặp trùng gần đúng chờ xác minh. | Không coi là số khách trùng đã được xác nhận. |

### 10.2. Severity và hành động theo mục đích sử dụng

| Kết quả | Hành động minh họa |
| --- | --- |
| `NEW_LOGICAL_EVENT` | Lưu một bản canonical với khóa duy nhất, cho xử lý theo các rule chất lượng khác. |
| `IDEMPOTENT_REPLAY` | Lưu bằng chứng lần nhận, tăng metric replay; **không thực hiện hiệu ứng nghiệp vụ lần hai**. |
| `PAYLOAD_CONFLICT` | **Cách ly** và cảnh báo theo mức rủi ro; kiểm tra nguồn, giao dịch và schema version. |
| `INVALID_KEY` | Giữ dữ liệu gốc; chuyển xử lý lỗi completeness/validity của khóa. |
| `UNVERIFIABLE_PAYLOAD` | Không tự coi replay an toàn; yêu cầu xác minh payload/version. |
| Hai bản ghi `is_current=true` cho cùng đơn | Giữ các dòng và lịch sử, điều tra thứ tự update và ràng buộc hiện hành. |
| Nhóm trùng gần đúng | Đưa vào hàng đợi xác minh, **không gộp/xóa tự động**. |
| `CHECK_ERROR` khi kho idempotency/registry lỗi | Giữ trạng thái chưa xác minh; thử lại có giới hạn hoặc chặn điểm sử dụng rủi ro cao, không gán PASS. |

Severity phải theo **tác động nghiệp vụ**. Trùng một sự kiện audit không tạo hiệu ứng phụ có thể chỉ cần tối ưu vận chuyển; trùng một lệnh ghi sổ/thu tiền là rủi ro trọng yếu. Một số lỗi nhỏ trong tổng thể có thể cần cảnh báo ngay nếu liên quan tài chính hoặc quyền truy cập.

### 10.3. Theo dõi theo nguồn và kiểm soát phạm vi

Dashboard nên phân nhóm theo **tenant, source_system, loại sự kiện, producer version, schema version, thời điểm và partition**:

- Số dòng raw, khóa hợp lệ, nhóm khóa phân biệt, replay giống nhau, payload conflict và dữ liệu thiếu khóa.
- Tỷ lệ conflict theo **nhóm nhỏ** để phát hiện một connector lỗi dù tỷ lệ tổng thấp.
- Số bản ghi canonical từ chối do unique constraint, thời gian chờ idempotency store và lỗi transaction.
- Số side effect trùng được xác minh, trạng thái cách ly, thời gian tồn đọng và kết quả sau sửa.
- Lượng sự kiện nguồn **đáng lẽ phải đến**, vì một nguồn ngừng gửi có thể cho tỷ lệ trùng bằng 0 nhưng thất bại về completeness.
- Việc gửi lại sau nhiều ngày và tỷ lệ trùng **xuyên partition**, tránh “đạt” giả vì chỉ xét mỗi partition riêng.

Không quy định ngưỡng mặc định toàn ngành cho repeated-key group rate. Lưu lượng retry chấp nhận được phụ thuộc kiến trúc phân phối, nhưng **payload conflict** hoặc **duplicate business effect** trong luồng thanh toán có thể cần chính sách nghiêm ngặt hơn nhiều.

## 11. Xử lý lỗi và khôi phục an toàn

Khi phát hiện nhóm có cùng khóa nhưng nội dung mâu thuẫn:

1. **Bảo toàn tất cả lần nhận gốc** (tham chiếu raw, `ingest_id`, producer ID, event time, ingest time, canonicalization version, payload digest).
2. **Kiểm tra hợp đồng danh tính:** ID có bất biến không, có namespace nào bị thiếu, nguồn có được tái sử dụng ID không, đây là update có revision hay một sự kiện khác?
3. **Đối soát nguồn có thẩm quyền:** xác định payload/chứng từ đúng, tình trạng ghi tiền và các side effect downstream đã xảy ra.
4. **Tách nhóm replay an toàn khỏi conflict:** không đưa conflict vào nhánh idempotent chỉ vì cùng `event_id`.
5. **Sửa nguyên nhân:** producer cấp trùng ID, consumer apply lặp, mapping tenant sai, canonicalization thay đổi không version, hoặc mất transaction khi ghi.
6. **Nạp lại có kiểm soát:** dùng khóa đúng, upsert theo revision nếu hợp đồng cho phép, unique constraint và transaction; tránh ghi đè một sự kiện mới bằng event cũ.
7. **Kiểm tra phục hồi:** so số khóa logic, số bản ghi canonical, side effect downstream, các nhóm conflict còn lại; ghi phê duyệt mở chặn và theo dõi tái phát.

~~~mermaid
flowchart TD
    A[Nhận dữ liệu, lưu lần nhận gốc] --> B[Kiểm tra khóa và namespace]
    B --> C{Đủ danh tính?}
    C -->|Không| D[INVALID_KEY: kiểm tra completeness/validity]
    C -->|Có| E[Tra kho idempotency bền vững]
    E --> F{Đã có khóa?}
    F -->|Chưa| G[Atomic insert khóa + dữ liệu canonical]
    F -->|Có| H[So payload và contract/revision]
    H -->|Giống và hợp đồng immutable| I[IDEMPOTENT_REPLAY: không xử lý lại]
    H -->|Khác / không xác minh| J[PAYLOAD_CONFLICT: cách ly và điều tra]
    G --> K[Giám sát số event logic và hiệu ứng nghiệp vụ]
    I --> K
    D --> L[Sửa nguồn hoặc metadata]
    J --> L
    L --> M[Nạp lại idempotent + đối soát]
    M --> K
~~~

Sơ đồ đơn giản hóa. Tại một hệ thống phân tán, **atomic insert** và **side effect nghiệp vụ** có thể trải qua nhiều dịch vụ; cần cơ chế transaction/outbox/inbox hoặc idempotent API phù hợp. Không thể đạt bảo đảm “xử lý đúng một lần” chỉ nhờ một câu `SELECT DISTINCT`.

## 12. Những lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Kiểm tra duy nhất trên `ingest_id` rồi kết luận không trùng nghiệp vụ. | Mỗi lần retry có ingest ID khác nhưng cùng business event. | Định nghĩa riêng physical ID và business key. |
| Dùng `event_id` toàn cục khi mỗi source tự cấp ID. | Báo trùng giả giữa các nguồn hợp lệ. | Xác nhận namespace; dùng khóa hợp thành đúng hợp đồng. |
| Thêm `source_system` vào canonical order key dù cùng đơn có ở nhiều hệ thống. | Không phát hiện cùng đơn logic bị nhân bản. | Xác định nguồn định danh gốc và identity mapping. |
| Kiểm tra riêng mỗi partition theo `ingested_at`. | Retry sang partition khác không bị phát hiện. | Kho khóa bền vững hoặc truy vấn xuyên kỳ theo vòng đời. |
| Coi mọi `COUNT(*)>1` là giao dịch trùng. | Retry vô hại bị xử lý như sự cố tài chính. | So payload, idempotency và side effect. |
| Dùng `DISTINCT *` để xóa các dòng raw giống nhau. | Mất bằng chứng retry, thứ tự, thời gian và nguồn. | Bảo toàn raw; xây canonical có chính sách riêng. |
| Chọn `ROW_NUMBER()=1` tùy ý khi payload cùng khóa khác nhau. | Chọn sai “sự thật”; che xung đột. | Cách ly, kiểm tra revision/nguồn có thẩm quyền. |
| Dùng `COUNT(DISTINCT event_id)` mà không báo NULL. | Thiếu khóa biến mất khỏi mẫu số. | Báo invalid-key count riêng trước khi đo uniqueness. |
| Mặc định email/điện thoại luôn duy nhất mỗi người. | Gộp nhầm người hoặc loại sai dữ liệu hợp lệ. | Xác nhận quy tắc nhận diện và điều kiện áp dụng. |
| Dùng truy vấn `SELECT` trước `INSERT` như hàng rào chống trùng. | Race condition giữa worker đồng thời. | Unique constraint và transaction tại storage. |
| `ON CONFLICT DO NOTHING` rồi bỏ qua payload khác. | Sự kiện cùng ID nhưng tiền khác bị che giấu. | Đối chiếu content/revision và ghi conflict. |
| Unique index trên từng partition được coi là uniqueness toàn đời. | Không ngăn trùng qua partition khi ID được giữ toàn cục. | Thiết kế khóa toàn vòng đời hoặc kho dedupe toàn cục. |
| Sử dụng fingerprint khác version để so replay. | Khác canonicalization bị coi là lỗi hoặc bị gộp sai. | Versioned canonical payload và test hồi quy. |
| Báo 0% duplicate khi nguồn không gửi dữ liệu. | Nguồn mất dữ liệu nhưng dashboard trông đẹp. | Giám sát manifest, NO_DATA và completeness song song. |

## 13. Bài tập thực hành

### Tình huống A: xác định khóa và grain

Một nền tảng đa tenant có các dataset:

| Dataset | Khóa gợi ý | Thông tin |
| --- | --- | --- |
| `raw_event_ingest` | `ingest_id` | Một event được retry nhiều lần. |
| `canonical_payment_events` | `(tenant_id, producer_id, event_id)` | Producer cam kết event ID duy nhất trong namespace của mình. |
| `orders_current` | `(tenant_id, order_id)` | Một đơn hiện hành mỗi tenant. |
| `orders_history` | `(tenant_id, order_id, version)` | Lưu đủ phiên bản thay đổi. |
| `order_lines` | `(tenant_id, order_id, line_no)` | Mỗi đơn có nhiều dòng hàng. |

**Câu hỏi:**

1. Dataset nào **cho phép** cùng `order_id` xuất hiện ở nhiều dòng? Dataset nào phải có một bản ghi hiện hành cho mỗi đơn?
2. Vì sao không thể dùng riêng `event_id` làm khóa duy nhất khi producer ID có thể lặp giữa các producer?
3. Nếu cùng `event_id` với cùng nội dung được nhận ba lần, có bao nhiêu **lần tiếp nhận** và bao nhiêu **sự kiện logic** theo hợp đồng bất biến?
4. Nếu lần thứ ba có số tiền khác hai lần đầu, hành động an toàn là gì?
5. Một bản ghi `orders_history` version 2 có khoảng hiệu lực [10:00, 11:00), version 3 [11:00, 12:00). Hai khoảng có chồng nhau không? Còn nếu version 3 bắt đầu lúc 10:59?

### Tình huống B: tính chỉ số

Trong một cửa sổ có **2.000 lần tiếp nhận vật lý**:

- **100 lần** thiếu một thành phần khóa nghiệp vụ.
- **1.900 lần** có khóa hợp lệ, đại diện cho **1.750 khóa logic phân biệt**.
- Có **1.650 nhóm chỉ một lần nhận**.
- Có **100 nhóm nhận nhiều lần**, tổng cộng **250 lần nhận**.
- Trong 100 nhóm nhiều lần, **85 nhóm là replay cùng payload**, **15 nhóm payload khác nhau**. Giả định payload so sánh được và chuẩn hóa nhất quán.

**Câu hỏi:**

1. Tính số dòng raw nhận dư so với một bản đại diện cho mỗi khóa, và **tỷ lệ lần nhận thiếu khóa**.
2. Tính tỷ lệ **nhóm có nhiều lần tiếp nhận**, **nhóm có payload conflict** trên khóa hợp lệ và **nhóm không conflict** theo dữ kiện.
3. Có thể kết luận nền tảng đã nhận đủ sự kiện nguồn chỉ vì có 1.750 khóa phân biệt không? Cần gì thêm?
4. Nếu 15 nhóm payload conflict chỉ tập trung vào một connector có 50 khóa, tỷ lệ conflict của connector đó là bao nhiêu và cần báo cáo thế nào?
5. Nếu một replay của ngày hôm trước xuất hiện trong cửa sổ ngày hôm nay, truy vấn chỉ quét ngày hôm nay có đủ bảo đảm idempotency không?

### Gợi ý đáp án

1. Số dòng dư = \(1.900-1.750=\mathbf{150}\), đúng bằng \(250-100\) của nhóm nhận nhiều lần. Tỷ lệ thiếu khóa = \(100/2.000=\mathbf{5\%}\).
2. Tỷ lệ nhóm nhận nhiều lần = \(100/1.750\approx\mathbf{5{,}71\%}\). Nhóm conflict = \(15/1.750\approx\mathbf{0{,}86\%}\). Nhóm không conflict = \((1.650+85)/1.750=1.735/1.750\approx\mathbf{99{,}14\%}\). Những tỷ lệ này có mẫu số là **khóa logic đã định danh**, không phải toàn bộ lần nhận.
3. **Không.** Cần manifest/sequence hoặc cơ sở đối soát với tập sự kiện **dự kiến** để biết có ID nào chưa bao giờ đến; uniqueness và completeness là hai chiều khác nhau.
4. Connector đó có \(15/50=\mathbf{30\%}\) nhóm conflict, cao hơn nhiều so với mức toàn hệ thống khoảng 0,86%. Dashboard phải báo **số lượng và tỷ lệ theo nguồn**, cùng severity và bản ghi cần điều tra.
5. **Không.** Một sự kiện logic có thể replay xuyên ngày hoặc partition. Cần **durable idempotency store/unique key** trên phạm vi vòng đời đã xác nhận và transaction bảo vệ side effect.

**Đáp án bổ sung tình huống A:** `orders_history` và `order_lines` có nhiều dòng cùng order ID do version/line number khác; `orders_current` chỉ một dòng hiện hành. Producer cấp ID theo namespace nên phải dùng cả `producer_id`. Ba lần tiếp nhận cùng key, cùng payload tương ứng **một event logic**; payload khác cần cách ly và điều tra. Khoảng [10:00,11:00) và [11:00,12:00) **không** chồng; nếu version 3 bắt đầu 10:59 thì hai khoảng **chồng một phút**.

## Ghi nhớ

- **Xác định đối tượng trước khi kiểm tra duy nhất:** một dòng raw, một sự kiện bất biến, một đối tượng hiện hành và một phiên bản lịch sử là các grain khác nhau.
- Một business key chỉ duy nhất trong **phạm vi có căn cứ**: tenant, producer/nguồn, order, trạng thái, phiên bản hoặc thời gian. Phân vùng lưu trữ không tự thay đổi hợp đồng danh tính.
- **Thiếu khóa**, **retry giống nhau**, **cùng khóa khác payload**, **trùng bản ghi current** và **nghi vấn trùng gần đúng** cần trạng thái và hành động khác nhau.
- SQL `GROUP BY` và `COUNT` giúp profiling, nhưng **ràng buộc UNIQUE + transaction + idempotency** mới giúp chặn lặp tại điểm ghi có cạnh tranh; `DISTINCT` không giải quyết xung đột nghiệp vụ.
- Báo tử số, mẫu số theo **grain đúng**, giữ số khóa thiếu, số replay, số nhóm conflict và kết quả theo nguồn; **không coi tỷ lệ trùng 0% là đầy đủ 100%**.
- Trong `DATA_QUALITY`, tính duy nhất cần được phối hợp với **đầy đủ, hợp lệ, chính xác, nhất quán, kịp thời**, giám sát pipeline, xử lý bản ghi lỗi và đối soát nguồn để bảo vệ dữ liệu có thể tin cậy sử dụng.
