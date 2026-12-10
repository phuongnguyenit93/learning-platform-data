# Kiểm tra khoảng hiệu lực và tham chiếu đúng phiên bản

**Chương:** Toàn vẹn liên kết  
**Module:** `DATA_QUALITY`

Một đơn hàng phát sinh ngày **14/11/2026** thuộc khách hàng `C-007`. Bảng khách hàng hiện tại ghi `C-007` ở phiên bản **V103**; nhưng tại ngày đơn hàng phát sinh, phiên bản có hiệu lực là **V101**. Nếu kiểm tra bằng `JOIN orders.customer_id = customers_current.customer_id`, ta tìm được khách hàng nên dễ kết luận liên kết hợp lệ. Kết luận này có thể **sai về lịch sử**: đơn hàng đang được ghép với trạng thái và thuộc tính khách hàng **ở một thời điểm khác**.

Ngược lại, hai phiên bản khách hàng có thể cùng tồn tại **hoàn toàn hợp lệ** trong bảng lịch sử nếu khoảng hiệu lực của chúng không giao nhau. Nếu đánh dấu mọi `customer_id` lặp là “trùng”, hệ thống có thể xóa mất lịch sử cần thiết để tái hiện một đơn hàng.

Trong chương **Toàn vẹn liên kết**, bài học tập trung vào **tham chiếu đúng đối tượng, đúng phiên bản, đúng khoảng hiệu lực và đúng snapshot đánh giá** (*temporal referential integrity*). Người học thực hành với dữ liệu kiểu **Slowly Changing Dimension Type 2 (SCD2)**, các quy tắc SQL/Java, chỉ số và quy trình cách ly/nạp bù. Các kết quả phải được xem cùng các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** của module `DATA_QUALITY`.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **khóa ngoại tồn tại** chưa đủ chứng minh **tham chiếu đúng phiên bản ở thời điểm nghiệp vụ**.
2. Phân biệt **business key, version ID/surrogate key, valid time, recorded/system time, event time và as-of**.
3. Chọn quy ước khoảng thời gian **[valid_from, valid_to)**, xử lý chính xác ranh giới, khoảng mở và mốc thời gian có múi giờ.
4. Phát hiện **khoảng hiệu lực trùng nhau, bị hở, sai cấu trúc**, thiếu parent và nhiều phiên bản cùng có hiệu lực.
5. Xây dựng SQL PostgreSQL để phân loại **NO_PARENT, NO_EFFECTIVE_VERSION, AMBIGUOUS_VERSION, WRONG_VERSION_POINTER** và kết quả đạt.
6. Dùng Java 17+ kiểm tra phép tham chiếu theo **Instant** và snapshot hệ thống, không chọn phiên bản mới nhất một cách tùy ý.
7. Thiết kế chỉ số, ngưỡng, hành động phục hồi và giám sát late-arriving data/correction mà không làm đẹp tỷ lệ bằng cách bỏ nhóm khó đối chiếu.

## 1. Toàn vẹn liên kết theo thời gian là gì?

**Toàn vẹn tham chiếu thông thường** kiểm tra rằng một khóa ở bảng con có **bản ghi đích** ở bảng cha. **Toàn vẹn liên kết theo thời gian** kiểm tra thêm rằng bản ghi đích **có hiệu lực tại thời điểm mà quan hệ nghiệp vụ cần được diễn giải**.

Gọi \(f\) là một fact đơn hàng, \(p\) là một phiên bản bản ghi cha:

\[
\begin{aligned}
\operatorname{TemporalMatch}(f,p)
\iff {}&
\operatorname{SameBusinessIdentity}(f,p)\\
&\land p.valid\_from \le f.event\_at\\
&\land (p.valid\_to=\mathrm{NULL}\ \lor\ f.event\_at < p.valid\_to).
\end{aligned}
\]

Trong đó, *SameBusinessIdentity* thường phải so **toàn bộ namespace** như `tenant_id`, `source_system` (nếu thuộc hệ cấp khóa) và `customer_id`; không chỉ so `customer_id` độc lập.

Với một fact bắt buộc tham chiếu đúng một phiên bản, tập phiên bản hợp lệ tại thời điểm nghiệp vụ phải có **đúng một** phần tử:

\[
M_f=\{p:\operatorname{TemporalMatch}(f,p)\},
\qquad |M_f|=1.
\]

Nếu fact đã lưu `customer_version_id`, cần thêm điều kiện:

\[
f.customer\_version\_id
=\operatorname{version\_id}(\text{phần tử duy nhất của }M_f).
\]

Điều kiện cuối giúp phát hiện trường hợp **khóa khách hàng đúng nhưng con trỏ phiên bản sai**.

### 1.1. Phân biệt những kiểm tra gần nhau

| Kiểm tra | Câu hỏi | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Khóa ngoại vật lý** | `customer_version_id` có tồn tại ở một bảng phiên bản không? | Phiên bản có đúng **thời điểm nghiệp vụ** không. |
| **Khóa nghiệp vụ** | `(tenant_id, customer_id)` có bản ghi cha không? | Bản ghi cha có hiệu lực tại `event_at` không. |
| **Temporal match** | Có phiên bản cha có hiệu lực tại `event_at` không? | Có thể có **hai** phiên bản cùng hiệu lực, gây mơ hồ. |
| **Unique temporal match** | Có **đúng một** phiên bản có hiệu lực không? | Fact có thể đang lưu **version ID khác**. |
| **Version-pointer match** | ID phiên bản fact trỏ đến bằng ID phiên bản hiệu lực? | Các thuộc tính ở bản cha có phản ánh sự thật không; đó còn là accuracy. |
| **Snapshot reproducibility** | Đã dùng đúng lịch sử bản cha được biết ở `as_of` chưa? | Nếu source thiếu bản ghi chưa từng đến, vẫn cần completeness/đối soát manifest. |

Một kết quả `PASS` trong bài chỉ khẳng định **ràng buộc liên kết đã định** được thỏa, không bảo đảm đơn hàng hoặc khách hàng đúng ở mọi chiều chất lượng.

## 2. Các trục thời gian và phiên bản phải được chốt

### 2.1. Valid time khác system/recorded time

Trong dữ liệu lịch sử có ít nhất hai trục thời gian thường bị nhầm:

| Trục | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Valid time** (`valid_from`, `valid_to`) | Khoảng bản ghi được coi là **đúng/hiệu lực trong nghiệp vụ**. | Khách C-007 thuộc hạng GOLD trong `[15/11,01/12)`. |
| **Recorded/system time** (`recorded_from`, `recorded_to`) | Khoảng hệ thống **ghi nhận phiên bản thông tin đó** trong kho lịch sử. | Kho biết về thông tin GOLD từ 16/11 đến khi một correction được ghi ngày 25/11. |
| **Fact event time** (`event_at`) | Thời điểm nghiệp vụ của fact cần tham chiếu. | Đơn O-1001 được tạo 14/11. |
| **Ingest time** (`ingested_at`) | Lúc fact vào nền tảng. | Đơn 14/11 được nạp bù ngày 20/11. |
| **Evaluation as-of** (`as_of`) | Mốc mà bài kiểm tra được phép dùng làm **thông tin đã biết**. | Đánh giá theo bản dữ liệu đã ghi nhận đến 25/11. |

**Valid time trả lời:** “Đối tượng có trạng thái nào tại lúc sự kiện xảy ra?”  
**Recorded time trả lời:** “Tại thời điểm chạy báo cáo, hệ thống đã biết những phiên bản lịch sử nào?”

Nếu dữ liệu nguồn cho phép **sửa hồi tố** (*retroactive correction*), kết quả đối chiếu có thể khác khi thay đổi `as_of`. Để tái hiện, phải lưu **snapshot hoặc lịch sử recorded time**, không chỉ giữ bảng `customers_current`.

### 2.2. Hai điều kiện khác nhau trong một phép so

Tại một `as_of` xác định, cần trước hết chọn những dòng phiên bản **đang được hệ thống ghi nhận ở mốc đó**:

\[
p.recorded\_from\le asOf<
p.recorded\_to
\]

(với `recorded_to = NULL` nghĩa là mở đến tương lai theo hợp đồng).

Sau đó, trong snapshot này, xét hiệu lực nghiệp vụ:

\[
p.valid\_from\le eventAt<p.valid\_to.
\]

**Không được thay** `eventAt` bằng `ingested_at`. Đơn hàng phát sinh 14/11 nhưng vào kho 20/11 vẫn phải tham chiếu **phiên bản hiệu lực ngày 14/11**, trừ khi hợp đồng trường đang đánh giá nói rõ đây là dữ liệu về **ngày nhập** chứ không phải ngày giao dịch.

### 2.3. Khi nào chỉ có valid time là đủ?

Một bảng SCD2 thông thường có `valid_from/valid_to` và một cờ `is_current`, nhưng **không lưu lịch sử mọi lần sửa**. Nó cho phép xác định phiên bản hiệu lực theo thông tin **hiện đang có**; lại không nhất thiết tái hiện được trạng thái “hệ thống đã biết gì vào ngày trước” sau khi có correction.

Nếu mục tiêu chỉ là liên kết theo **valid time hiện hành**, một trục valid time có thể đủ theo hợp đồng. Nếu cần **báo cáo kiểm toán, tái chạy as-of và correction hồi tố**, nên lưu trục system time hoặc snapshot bất biến riêng. Không tuyên bố truy vấn SCD2 hiện hành là một phép đối chiếu bitemporal đầy đủ nếu bảng không lưu lịch sử recorded time.

## 3. Quy ước khoảng hiệu lực: [bắt đầu, kết thúc)

Sử dụng khoảng **nửa mở**:

\[
[valid\_from,valid\_to).
\]

Tức là:

- Thời điểm bằng `valid_from` **được tính**.
- Thời điểm bằng `valid_to` **không được tính**.
- Hai khoảng `[01/11,15/11)` và `[15/11,01/12)` **liền nhau nhưng không chồng**.
- `valid_to = NULL` thường được quy ước là **không có mốc kết thúc đã biết**, cần xác nhận trong data contract. Đừng mặc định mọi NULL có nghĩa như vậy.

### 3.1. Ví dụ ba phiên bản khách hàng

Giả sử mọi thời gian trong bảng theo **UTC+07** và ba dòng đều đang được hệ thống ghi nhận trong cùng snapshot:

| Tenant | Customer | Version | `valid_from` | `valid_to` | Hạng khách |
| --- | --- | --- | --- | --- | --- |
| A | C-007 | **V101** | 01/11/2026 00:00 | 15/11/2026 00:00 | SILVER |
| A | C-007 | **V102** | 15/11/2026 00:00 | 01/12/2026 00:00 | GOLD |
| A | C-007 | **V103** | 01/12/2026 00:00 | NULL (mở) | PLATINUM |

Các fact theo đúng grain **một đơn logic**:

| Đơn | `event_at` | `customer_version_id` đang lưu | Phiên bản hiệu lực | Kết luận |
| --- | --- | --- | --- | --- |
| O1 | 14/11 23:59 | V101 | V101 | **MATCH** |
| O2 | 15/11 00:00 | V102 | V102 | **MATCH** ở ranh giới |
| O3 | 02/12 09:00 | V102 | V103 | **WRONG_VERSION_POINTER** |
| O4 | 31/10 23:59 | V101 | Không có | **NO_EFFECTIVE_VERSION** |
| O5 | 02/12 09:00 | NULL | V103 | **MISSING_VERSION_POINTER** nếu đích bắt buộc lưu version |
| O6 | 20/11 08:00, C-404 | Bất kỳ | Không có customer C-404 | **NO_PARENT_BUSINESS_KEY** |
| O7 | Không có `event_at` | V102 | Chưa xác định | **INVALID_FACT_CONTEXT** |

**Vì sao O3 không PASS?** `V102` có tồn tại trong bảng lịch sử và C-007 là khóa nghiệp vụ thật. Nhưng tại 02/12, V102 đã **hết hiệu lực**; dùng V102 để lấy hạng khách PLATINUM hoặc thuộc tính khác sẽ dẫn đến bản chụp lịch sử sai.

### 3.2. Khoảng chồng lấn và khoảng hở

| Dữ liệu cha | Điều xảy ra | Phân loại |
| --- | --- | --- |
| V201 `[01/11,20/11)`, V202 `[18/11,01/12)` cùng khách | Ngày **19/11** khớp **hai phiên bản**. | **AMBIGUOUS_EFFECTIVE_VERSION**; không chọn một dòng. |
| V301 `[01/11,15/11)`, V302 `[17/11,01/12)` | **15–16/11** không có phiên bản. | **GAP** trên timeline; fact trong khoảng đó là **NO_EFFECTIVE_VERSION**. |
| V401 `[01/11,01/11)` | Khoảng rỗng; `valid_from = valid_to`. | **INVALID_VALID_WINDOW**. |
| V402 `[01/12,01/11)` | Mốc cuối trước mốc đầu. | **INVALID_VALID_WINDOW**. |
| V403 `valid_from = NULL` | Chưa biết khi nào bắt đầu. | **INVALID_VALID_WINDOW/UNKNOWN_CONTEXT** theo hợp đồng. |
| Hai phiên bản `is_current=true` cho cùng customer | Nhiều bản hiện hành ở cùng thời điểm, có thể không khớp timeline. | **CURRENT_VERSION_CONFLICT** và kiểm tra overlap riêng. |

**Không được xử lý overlap bằng `ORDER BY valid_from DESC LIMIT 1`** rồi coi bản được chọn là đúng. Nếu có hai bản có hiệu lực, dữ liệu nguồn đã mất tính xác định; việc chọn “mới nhất” che lỗi và có thể thay đổi hạng khách, giá, thuế hoặc điều khoản áp dụng.

### 3.3. Múi giờ và đơn vị thời gian

Một khoảng `[2026-11-15 00:00+07, 2026-12-01 00:00+07)` không trùng về biểu diễn với chuỗi local-time không có zone. Cần:

1. Lưu và so **instant** (`TIMESTAMPTZ` trong PostgreSQL, `Instant` trong Java) khi quy tắc hiệu lực dựa trên thời điểm.
2. Lưu zone ID nếu nghiệp vụ định nghĩa **ngày hiệu lực theo giờ địa phương**; xác định quy tắc chuyển ngày local thành instant.
3. Không áp mặc định zone của máy chủ lên trường thiếu offset.
4. Phân biệt timestamp chính xác đến giây với **ngày có hiệu lực**; khi dùng DATE, khoảng **[valid_from_date, valid_to_date)** phải được định nghĩa riêng.
5. Không tự trừ **1 millisecond** từ `valid_to` để “lấy ngày cuối” vì sai khi precision khác hoặc gặp DST.

## 4. Business key, version ID và khóa ngoại đúng ngữ cảnh

### 4.1. Business key và version ID phục vụ mục đích khác nhau

| Trường | Công dụng | Lỗi phổ biến |
| --- | --- | --- |
| `tenant_id` | Namespace phân biệt các khách ở những tenant khác nhau. | JOIN chỉ bằng customer ID làm nối nhầm tenant. |
| `customer_id` | Danh tính khách **xuyên các phiên bản** theo hợp đồng nguồn. | Cho rằng một ID chỉ có đúng một dòng lịch sử. |
| `version_id` | Định danh một **phiên bản/hiệu lực** của khách tại snapshot nhất định. | Tồn tại version ID nhưng không kiểm tra event time thuộc khoảng hiệu lực. |
| `customer_version_id` trong fact | Con trỏ đến phiên bản đã gắn với giao dịch. | Dùng con trỏ “latest” để ghi lại lịch sử. |
| `dimension_version_sk` bất biến | Có thể làm khóa ngoại vật lý tới một dòng phiên bản bất biến. | Nhầm với bản ghi bitemporal có thể có nhiều revision của cùng version ID. |

Trong nhiều kho dữ liệu, `version_id` chỉ duy nhất trong tenant hoặc trong một business key; phải xác nhận namespace của version ID. Nếu version ID có thể lặp giữa hai tenant, FK phải bảo vệ **cặp tenant/version**, không chỉ version ID trần.

### 4.2. FK thông thường không tự kiểm tra khoảng thời gian

Ví dụ một FK `order_facts.customer_version_id → customer_versions.version_id` có thể được **thỏa** khi version V102 tồn tại nhưng fact ngày 02/12 phải dùng V103. Ràng buộc FK dạng bằng khóa kiểm tra **sự tồn tại**, không tự hiểu điều kiện:

~~~text
customer_versions.valid_from <= order_facts.event_at
AND (
    customer_versions.valid_to IS NULL
    OR order_facts.event_at < customer_versions.valid_to
)
~~~

Đó là lý do cần **temporal validation** bên cạnh FK, hoặc một thiết kế ràng buộc theo thời gian được hệ quản trị DB hỗ trợ một cách tường minh. Không giả định mọi hệ DB/phiên bản SQL có sẵn **temporal foreign key** theo cú pháp thông thường.

### 4.3. Không nhầm SCD2 với event sourcing hoặc CDC

Một bản ghi `customer_id=C-007` có thể xuất hiện nhiều lần vì:

- **SCD2:** các đoạn khoảng hiệu lực mô tả thuộc tính thay đổi theo thời gian.
- **CDC:** mỗi lần cập nhật được ghi như một change event, có thể bao gồm retry.
- **Event sourcing:** mỗi event biểu thị một hành động nghiệp vụ khác nhau.
- **System-versioned history:** mỗi lần sửa bản ghi đã được lưu thành một phiên bản hệ thống.

Muốn kiểm tra tham chiếu **đúng phiên bản nghiệp vụ**, trước tiên phải xác định bảng parent đang biểu diễn **đoạn hiệu lực** hay chỉ là **nhật ký thay đổi**. Một source revision CDC tăng đơn điệu chưa tự thay thế `valid_from/valid_to` nếu nguồn cho phép correction hồi tố.

## 5. Hợp đồng dữ liệu và các trạng thái đo

Giả sử mô hình học tập có:

~~~text
customer_versions (
    tenant_id TEXT,
    customer_id TEXT,            -- business key
    version_id BIGINT,           -- ID phiên bản ở snapshot
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,        -- NULL = mở đến tương lai
    recorded_from TIMESTAMPTZ,
    recorded_to TIMESTAMPTZ,     -- NULL = còn được ghi nhận
    customer_tier TEXT
)

order_facts (
    fact_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    order_id TEXT,
    customer_id TEXT,
    customer_version_id BIGINT,
    event_at TIMESTAMPTZ,
    event_time_trust TEXT,       -- VERIFIED / UNVERIFIED / ...
    ingested_at TIMESTAMPTZ NOT NULL
)
~~~

**Hợp đồng giả định:** mỗi `fact_id` là một lần ghi fact đã chuẩn hóa; không còn retry vật lý trong tập cần đo. Mỗi đơn logic có một `order_id` duy nhất trong tenant — nếu không, phải kiểm tra uniqueness trước. `customer_id` là khóa bắt buộc, `customer_version_id` là **bắt buộc sau bước enrichment**. `event_at` mô tả thời điểm đơn được tạo **và đã được xác minh về timezone/clock** khi `event_time_trust='VERIFIED'`.

Bảng `customer_versions` giữ **hai trục valid/recorded**, với các hàng `recorded_from/recorded_to` mô tả lịch sử kiến thức của hệ thống. Một version ID có thể có bản ghi correction thuộc nhiều khoảng system-time; **chỉ xét phiên bản ghi nhận ở `as_of`**. Trong cùng snapshot, điều kiện chất lượng yêu cầu **không trùng `(tenant_id, customer_id, version_id)`** và không có hai khoảng valid-time hiệu lực cùng thời điểm.

### 5.1. Kết quả cần phân biệt

| Kết quả | Nghĩa | Xem là PASS? |
| --- | --- | --- |
| `MATCH` | Đúng một phiên bản hiệu lực tại event time, con trỏ phiên bản bằng phiên bản đó. | **Có**. |
| `INVALID_FACT_CONTEXT` | Khóa tenant/customer/order thiếu, `event_at` thiếu hoặc timestamp không tin cậy. | **Không**; chưa đủ điều kiện đo. |
| `NO_PARENT_BUSINESS_KEY` | Không tìm thấy customer business key trong snapshot parent tại `as_of`. | Không; kiểm tra completeness/đến muộn/source. |
| `NO_EFFECTIVE_VERSION` | Customer tồn tại nhưng **không có phiên bản** bao phủ event time. | Không; nghi timeline gap/sai event time. |
| `AMBIGUOUS_EFFECTIVE_VERSION` | Có **ít nhất hai** phiên bản hiệu lực cùng thời điểm. | Không; parent overlap/mâu thuẫn. |
| `INVALID_PARENT_WINDOW` | Parent thuộc customer có khoảng valid-time sai hoặc thiếu version ID bắt buộc (nhóm lỗi cấu trúc parent trong quy tắc minh họa). | Không; cần sửa parent trước khi tin matching. |
| `MISSING_VERSION_POINTER` | Đúng một phiên bản hiệu lực nhưng fact chưa lưu version ID bắt buộc. | Không; có thể enrichment lại sau kiểm chứng. |
| `WRONG_VERSION_POINTER` | Có một phiên bản hiệu lực nhưng ID fact đang trỏ **khác ID đó**. | Không; sai liên kết lịch sử. |
| `CHECK_ERROR` | Không có snapshot/lookup hoặc kiểm tra thất bại. | **Chưa kiểm tra được**, không gán PASS. |

Một hệ thống có thể thêm `PENDING_REFERENCE` khi reference **đang được chờ trong thời hạn nạp** theo hợp đồng. Tuy nhiên đó là **trạng thái chờ**, không phải PASS, và phải chuyển thành lỗi quá hạn hoặc được giải quyết khi deadline đi qua.

**Thứ tự ưu tiên kết quả cần công bố.** Trong ví dụ: fact thiếu ngữ cảnh trước, parent không có trước, parent window sai trước, số phiên bản hiệu lực bằng 0 hoặc lớn hơn 1 trước, sau đó mới đối chiếu con trỏ. Không gọi `WRONG_VERSION_POINTER` khi không thể xác định **đúng một** phiên bản chuẩn để so.

## 6. SQL PostgreSQL: kiểm soát chất lượng chính bảng phiên bản

Trước khi dùng parent làm chuẩn, phải đo **tính đầy đủ, hợp lệ và duy nhất của timeline**. Ví dụ các truy vấn sử dụng snapshot parent **được ghi nhận tại**:

~~~text
as_of = 2026-12-05 12:00:00+07
~~~

Mọi mốc thời gian và ID trong bài là **dữ liệu minh họa**, không phải cấu hình production.

### 6.1. Phát hiện khoảng hiệu lực không hợp lệ và trùng version ID

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
parent_asof AS (
    SELECT v.*
    FROM customer_versions AS v
    CROSS JOIN params AS p
    WHERE v.recorded_from <= p.as_of
      AND (v.recorded_to IS NULL OR p.as_of < v.recorded_to)
)
SELECT
    tenant_id, customer_id, version_id,
    COUNT(*) AS rows_in_snapshot,
    COUNT(*) FILTER (
        WHERE version_id IS NULL
           OR valid_from IS NULL
           OR (valid_to IS NOT NULL AND valid_to <= valid_from)
    ) AS invalid_valid_windows,
    COUNT(*) FILTER (
        WHERE recorded_from IS NULL
           OR (recorded_to IS NOT NULL
               AND recorded_to <= recorded_from)
    ) AS invalid_recorded_windows
FROM parent_asof
GROUP BY tenant_id, customer_id, version_id
HAVING COUNT(*) > 1
    OR COUNT(*) FILTER (
        WHERE version_id IS NULL
           OR valid_from IS NULL
           OR (valid_to IS NOT NULL AND valid_to <= valid_from)
    ) > 0
    OR COUNT(*) FILTER (
        WHERE recorded_from IS NULL
           OR (recorded_to IS NOT NULL
               AND recorded_to <= recorded_from)
    ) > 0
ORDER BY tenant_id, customer_id, version_id;
~~~

**Giới hạn quan trọng:** vì `parent_asof` chỉ lấy hàng có `recorded_from <= as_of`, một dòng có `recorded_from=NULL` **không vào tập này**. Do đó cần **rule profiling riêng trên toàn bảng raw/history** để phát hiện timestamp recorded thiếu hoặc sai — không xem truy vấn as-of này là kiểm tra đầy đủ mọi bản ghi hỏng. Nhóm snapshot bị thiếu vì snapshot load lỗi cũng phải được giám sát bằng manifest/metadata nguồn.

Để phát hiện khóa parent thiếu/không hợp lệ trong raw history, cần kiểm tra `tenant_id`, `customer_id`, `version_id` và thời gian riêng, không để `GROUP BY` gom các `NULL` thành một danh tính nghiệp vụ.

### 6.2. Phát hiện các khoảng hiệu lực chồng lấn

Truy vấn này kiểm tra **mọi cặp phiên bản khác nhau** của cùng customer ở snapshot đã chốt, thay vì chỉ nhìn phiên bản kế cận:

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
valid_parent_asof AS (
    SELECT v.*
    FROM customer_versions AS v
    CROSS JOIN params AS p
    WHERE v.recorded_from <= p.as_of
      AND (v.recorded_to IS NULL OR p.as_of < v.recorded_to)
      AND v.valid_from IS NOT NULL
      AND (v.valid_to IS NULL OR v.valid_from < v.valid_to)
)
SELECT
    a.tenant_id, a.customer_id,
    a.version_id AS version_a,
    b.version_id AS version_b,
    a.valid_from AS a_from, a.valid_to AS a_to,
    b.valid_from AS b_from, b.valid_to AS b_to
FROM valid_parent_asof AS a
JOIN valid_parent_asof AS b
  ON b.tenant_id = a.tenant_id
 AND b.customer_id = a.customer_id
 AND b.version_id > a.version_id
WHERE tstzrange(a.valid_from, a.valid_to, '[)')
      && tstzrange(b.valid_from, b.valid_to, '[)')
ORDER BY a.tenant_id, a.customer_id, a.valid_from;
~~~

`tstzrange(...,'[)')` giữ đúng quy ước **bao gồm đầu, loại trừ cuối**; `valid_to=NULL` tạo cận trên mở. Toán tử `&&` kiểm tra hai khoảng có phần giao.

**Giả định** `version_id` khác nhau cho các phiên bản cùng customer trong snapshot. Nếu có **hai hàng cùng version ID** đang hiệu lực (sai uniqueness), truy vấn `b.version_id > a.version_id` có thể không phát hiện cặp đó; cần sửa lỗi `rows_in_snapshot > 1` của bước 6.1 **trước** khi dựa vào kết quả overlap.

### 6.3. Tìm khoảng hở sau khi đã xác nhận không overlap

Với một customer có các phiên bản hợp lệ, không giao nhau, có thể dùng `LEAD` để kiểm tra **khoảng trống giữa hai phiên bản liên tiếp**:

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
valid_parent_asof AS (
    SELECT v.*
    FROM customer_versions AS v
    CROSS JOIN params AS p
    WHERE v.recorded_from <= p.as_of
      AND (v.recorded_to IS NULL OR p.as_of < v.recorded_to)
      AND v.valid_from IS NOT NULL
      AND (v.valid_to IS NULL OR v.valid_from < v.valid_to)
),
ordered AS (
    SELECT
        tenant_id, customer_id, version_id, valid_to,
        LEAD(valid_from) OVER (
            PARTITION BY tenant_id, customer_id
            ORDER BY valid_from, version_id
        ) AS next_from
    FROM valid_parent_asof
)
SELECT
    tenant_id, customer_id, version_id,
    valid_to AS gap_start,
    next_from AS gap_end
FROM ordered
WHERE valid_to IS NOT NULL
  AND next_from IS NOT NULL
  AND valid_to < next_from
ORDER BY tenant_id, customer_id, gap_start;
~~~

Nếu hai đoạn nối nhau tại cùng mốc, điều kiện `valid_to < next_from` là **sai**, nên không báo gap. Nếu một đoạn mở `valid_to=NULL`, không có gap về phía sau trong mô hình đó.

**Lưu ý về hợp đồng:** không phải khoảng hở nào cũng là **lỗi**. Khách hàng có thể chưa tồn tại trước ngày đăng ký hoặc đã ngừng hiệu lực sau một thời điểm. Phải chốt **khoảng timeline được yêu cầu phải được phủ kín**; bản thân `LEAD` chỉ cung cấp **khoảng nghi vấn**, không quyết định mọi gap là vi phạm. Nếu parent có overlap, các kết luận từ `LEAD` có thể sai; chạy bước 6.2 trước.

## 7. SQL: kiểm tra fact tham chiếu đúng phiên bản theo as-of

### 7.1. Cửa sổ đo và nguồn thông tin

Ví dụ xét **các fact được nạp trong ngày 01/12/2026 (UTC+07)**, tại `as_of = 05/12/2026 12:00+07`. `event_at` của fact có thể là ngày cũ hơn vì có dữ liệu được nạp bù.

Một bản ghi parent được dùng khi **recorded time bao phủ as-of**; trong các parent đó, phiên bản đúng cho fact là phiên bản có **valid time bao phủ event_at**. Không chọn `customer_versions` ở trạng thái hiện hành của “bây giờ” nếu muốn tái hiện kết quả tại as-of cũ.

### 7.2. Phân loại không chọn nhầm một trong nhiều phiên bản

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
facts AS (
    SELECT f.*
    FROM order_facts AS f
    WHERE f.ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND f.ingested_at <  TIMESTAMPTZ '2026-12-02 00:00:00+07'
),
parent_asof AS (
    SELECT v.*
    FROM customer_versions AS v
    CROSS JOIN params AS p
    WHERE v.recorded_from <= p.as_of
      AND (v.recorded_to IS NULL OR p.as_of < v.recorded_to)
),
measured AS (
    SELECT
        f.fact_id, f.tenant_id, f.order_id,
        f.customer_id, f.customer_version_id,
        f.event_at, f.event_time_trust,
        p.parent_rows, p.invalid_parent_rows,
        p.effective_rows, p.effective_version_id
    FROM facts AS f
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS parent_rows,
            COUNT(*) FILTER (
                WHERE v.version_id IS NULL
                   OR v.valid_from IS NULL
                   OR (v.valid_to IS NOT NULL
                       AND v.valid_to <= v.valid_from)
            ) AS invalid_parent_rows,
            COUNT(*) FILTER (
                WHERE v.valid_from IS NOT NULL
                  AND (v.valid_to IS NULL
                       OR v.valid_from < v.valid_to)
                  AND f.event_at >= v.valid_from
                  AND (v.valid_to IS NULL
                       OR f.event_at < v.valid_to)
            ) AS effective_rows,
            MIN(v.version_id) FILTER (
                WHERE v.valid_from IS NOT NULL
                  AND (v.valid_to IS NULL
                       OR v.valid_from < v.valid_to)
                  AND f.event_at >= v.valid_from
                  AND (v.valid_to IS NULL
                       OR f.event_at < v.valid_to)
            ) AS effective_version_id
        FROM parent_asof AS v
        WHERE v.tenant_id = f.tenant_id
          AND v.customer_id = f.customer_id
    ) AS p ON TRUE
),
classified AS (
    SELECT *,
        CASE
            WHEN tenant_id IS NULL OR BTRIM(tenant_id) = ''
              OR order_id IS NULL OR BTRIM(order_id) = ''
              OR customer_id IS NULL OR BTRIM(customer_id) = ''
              OR event_at IS NULL
              OR event_time_trust IS DISTINCT FROM 'VERIFIED'
                THEN 'INVALID_FACT_CONTEXT'
            WHEN parent_rows = 0
                THEN 'NO_PARENT_BUSINESS_KEY'
            WHEN invalid_parent_rows > 0
                THEN 'INVALID_PARENT_WINDOW'
            WHEN effective_rows = 0
                THEN 'NO_EFFECTIVE_VERSION'
            WHEN effective_rows > 1
                THEN 'AMBIGUOUS_EFFECTIVE_VERSION'
            WHEN customer_version_id IS NULL
                THEN 'MISSING_VERSION_POINTER'
            WHEN customer_version_id <> effective_version_id
                THEN 'WRONG_VERSION_POINTER'
            ELSE 'MATCH'
        END AS reference_state
    FROM measured
)
SELECT
    fact_id, tenant_id, order_id, customer_id,
    customer_version_id AS stored_version_id,
    effective_version_id AS expected_version_id,
    parent_rows, effective_rows,
    reference_state
FROM classified
ORDER BY reference_state, tenant_id, order_id, fact_id;
~~~

**Tại sao dùng `LEFT JOIN LATERAL` với phép đếm thay vì `ORDER BY valid_from DESC LIMIT 1`?**

- `COUNT(*)` cho biết **0, 1 hay nhiều phiên bản** có hiệu lực ở `event_at`. Nếu nhiều hơn 1, bắt buộc ra `AMBIGUOUS_EFFECTIVE_VERSION` thay vì tự chọn một bản.
- `MIN(version_id)` chỉ được xem là phiên bản **kỳ vọng** khi `effective_rows=1`; ở nhóm ambiguous, con số này **không phải phiên bản chuẩn để tự sửa**.
- Đếm `parent_rows` giúp phân biệt **chưa có customer business key** với **có customer nhưng không có phiên bản hiệu lực**.
- `invalid_parent_rows > 0` chặn việc đánh giá PASS trên khách hàng có **khoảng hiệu lực sai hoặc version ID bị thiếu** trong snapshot. Đây là chính sách **thận trọng**; một triển khai khác có thể cách ly lỗi parent theo đúng đoạn ảnh hưởng, nhưng phải nêu rõ phạm vi.
- `customer_version_id` được kiểm tra **sau** khi đã xác minh có đúng một phiên bản hiệu lực. Không gọi con trỏ “sai” khi bản chuẩn còn mơ hồ.
- `event_time_trust` phải do kiểm soát timestamp có thẩm quyền gán; **parse thành công** nhưng đồng hồ nguồn sai không đủ để quyết định khoảng valid time.
- Các phép so dùng `TIMESTAMPTZ` ở cùng trục instant; không so chuỗi ngày/giờ với offset khác nhau.

**Giới hạn thực thi:**

1. Truy vấn giả định `fact_id` duy nhất và mỗi hàng fact là đối tượng phải đánh giá. Nếu một đơn có nhiều lần tiếp nhận vật lý, phải xử lý **uniqueness/idempotency** theo grain trước khi coi số dòng là số đơn.
2. `parent_asof` chỉ thấy parent đã được ghi nhận ở `as_of`. Nếu lịch sử recorded time đã bị overwrite, kết quả **không thể tái lập** đúng quá khứ dù điều kiện SQL chính xác.
3. Dòng parent có `recorded_from` thiếu hoặc sai có thể không xuất hiện trong snapshot; phải kiểm tra raw parent riêng (phần 6.1).
4. Nếu cùng customer tồn tại **hai hàng snapshot có cùng version ID**, `effective_rows>1` vẫn phát hiện khi cả hai cùng bao phủ event time; các trường hợp duplicate không bao phủ phải do **quy tắc uniqueness parent** xử lý riêng.
5. Một event timestamp ở tương lai hoặc thiếu độ tin cậy cần được quy tắc timeliness/validity đánh giá riêng; không thay bằng `ingested_at` để ép match.
6. Đếm nhiều dòng parent bằng `LATERAL` phù hợp cho ví dụ, nhưng với dữ liệu lớn cần thiết kế chỉ mục, partition, point-in-time lookup hoặc cơ chế kiểm tra theo batch phù hợp.

### 7.3. Chỉ số theo trạng thái, mẫu số rõ ràng

**Giữ nguyên các CTE `params`, `facts`, `parent_asof`, `measured` và `classified` ở trên**, rồi thay `SELECT` cuối bằng:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(tenant_id), ''),
             '__MISSING_TENANT__') AS tenant_group,
    COUNT(*) AS observed_facts,
    COUNT(*) FILTER (
        WHERE reference_state = 'MATCH'
    ) AS matched_facts,
    COUNT(*) FILTER (
        WHERE reference_state = 'NO_PARENT_BUSINESS_KEY'
    ) AS no_parent,
    COUNT(*) FILTER (
        WHERE reference_state = 'NO_EFFECTIVE_VERSION'
    ) AS no_effective_version,
    COUNT(*) FILTER (
        WHERE reference_state = 'AMBIGUOUS_EFFECTIVE_VERSION'
    ) AS ambiguous_version,
    COUNT(*) FILTER (
        WHERE reference_state = 'WRONG_VERSION_POINTER'
    ) AS wrong_version_pointer,
    COUNT(*) FILTER (
        WHERE reference_state = 'MISSING_VERSION_POINTER'
    ) AS missing_version_pointer,
    COUNT(*) FILTER (
        WHERE reference_state = 'INVALID_PARENT_WINDOW'
    ) AS invalid_parent_window,
    COUNT(*) FILTER (
        WHERE reference_state = 'INVALID_FACT_CONTEXT'
    ) AS invalid_fact_context,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE reference_state = 'MATCH'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE reference_state <> 'INVALID_FACT_CONTEXT'
            ), 0
        ), 2
    ) AS temporal_reference_pass_pct_on_evaluable,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE reference_state IN (
                'MATCH', 'WRONG_VERSION_POINTER',
                'MISSING_VERSION_POINTER'
            )
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE reference_state <> 'INVALID_FACT_CONTEXT'
            ), 0
        ), 2
    ) AS uniquely_resolvable_version_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE reference_state <> 'INVALID_FACT_CONTEXT'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS fact_context_coverage_pct
FROM classified
GROUP BY COALESCE(NULLIF(BTRIM(tenant_id), ''),
                  '__MISSING_TENANT__')
ORDER BY observed_facts DESC;
~~~

**Diễn giải:**

- `temporal_reference_pass_pct_on_evaluable` chỉ đếm **MATCH** trong tập fact đã có đủ ngữ cảnh để kết luận theo quy tắc. Nhóm parent lỗi, thiếu con trỏ và liên kết sai đều **không PASS**.
- `uniquely_resolvable_version_pct` đếm cả nhóm đã xác định duy nhất phiên bản đúng nhưng **fact chưa trỏ đúng**. Chỉ số này giúp đánh giá **khả năng sửa/enrich**, **không phải tỷ lệ liên kết đã đạt**.
- `fact_context_coverage_pct` cho biết bao nhiêu fact đủ ngữ cảnh thời gian/định danh để kiểm tra; các dòng thiếu ngữ cảnh **không biến mất** khỏi báo cáo.
- Mẫu số bằng 0 trả **NULL**, không tự coi 0 quan sát nghĩa là 100% tốt.
- Với nhiều tenant/nguồn, thêm các chiều quan trọng như **source_system, schema_version, loại fact, ngày event và ngày ingest**, kèm số tuyệt đối để phát hiện lỗi chỉ ở một nhóm nhỏ.

### 7.4. Ví dụ số liệu có thể làm tỷ lệ đẹp giả

Trong 1.000 fact được quan sát, giả sử:

| `reference_state` | Số fact |
| --- | ---: |
| `MATCH` | 920 |
| `NO_PARENT_BUSINESS_KEY` | 15 |
| `NO_EFFECTIVE_VERSION` | 20 |
| `AMBIGUOUS_EFFECTIVE_VERSION` | 10 |
| `WRONG_VERSION_POINTER` | 12 |
| `MISSING_VERSION_POINTER` | 13 |
| `INVALID_FACT_CONTEXT` | 10 |
| **Tổng** | **1.000** |

Với **990** fact có ngữ cảnh đủ để đánh giá:

\[
\operatorname{TemporalPassRate}=\frac{920}{990}\times100\%
\approx92{,}93\%.
\]

Có **945** fact xác định được đúng một phiên bản hiệu lực (`920+12+13`), nên:

\[
\operatorname{UniquelyResolvableRate}
=\frac{945}{990}\times100\%
\approx95{,}45\%.
\]

**Hai tỷ lệ không giống nhau**: 25 fact trong nhóm “có thể xác định duy nhất” **chưa đạt** do con trỏ sai hoặc thiếu. Nếu chỉ dùng `INNER JOIN` vào bản parent có hiệu lực rồi bỏ mất 15 + 20 + 10 fact, kết quả PASS có thể trông cao hơn thực tế. Mỗi phép đo cần giữ **tử số, mẫu số và nhóm loại trừ**.

## 8. Point-in-time join, sửa hồi tố và con trỏ phiên bản

### 8.1. Vì sao lấy bản ghi mới nhất dễ sai?

Truy vấn sau **không phù hợp** để tái hiện hạng khách hàng tại thời điểm phát sinh đơn:

~~~sql
-- Phản ví dụ: áp trạng thái hiện tại lên mọi fact lịch sử.
SELECT f.order_id, c.customer_tier
FROM order_facts AS f
JOIN customers_current AS c
  ON c.tenant_id = f.tenant_id
 AND c.customer_id = f.customer_id;
~~~

Với đơn O1 ngày 14/11, `customers_current` có thể trả PLATINUM của V103 thay vì SILVER của V101. Đó có thể làm sai **phân khúc khách hàng lịch sử**, giá ưu đãi hoặc quy tắc nghiệp vụ áp dụng.

### 8.2. Point-in-time join có kiểm soát

Một phép ghép chính xác cần:

1. Chốt **as-of** của dữ liệu biết được trong kho hệ thống.
2. Chọn snapshot parent tại as-of bằng **recorded time**.
3. Ghép theo **tenant + business key** và **event time thuộc valid-time**.
4. **Đếm số parent match** trước khi sử dụng thuộc tính; yêu cầu đúng một.
5. Nếu fact có pointer, đối chiếu con trỏ đó với **version_id** đã suy ra.
6. Lưu `rule_version`, `as_of`, tham chiếu snapshot, nguồn, phiên bản suy ra và lỗi/đối chiếu.

Một phép `JOIN` có điều kiện thời gian nhưng bỏ bước kiểm tra **COUNT=1** có thể nhân đôi fact nếu parent có khoảng chồng nhau. Trong thống kê doanh thu, lỗi này làm **phóng đại tổng số tiền** — không chỉ sai tỷ lệ chất lượng.

### 8.3. Correction hồi tố: thay đổi valid time, không xóa lịch sử biết được

Ví dụ hệ thống ban đầu ghi nhận:

~~~text
As-of 20/11:
V101 valid [01/11, 15/11)
V102 valid [15/11, 01/12)

Ngày 25/11 nhận correction hợp lệ:
V101 valid [01/11, 14/11)
V102 valid [14/11, 01/12)
~~~

Một đơn phát sinh **14/11 12:00** từng được hệ thống liên kết đến V101 nếu đánh giá theo `as_of=20/11`; nhưng sẽ cần V102 khi đánh giá theo `as_of=26/11`.

Hai kết quả phải được diễn giải:

- **Theo thông tin hệ thống biết ngày 20/11**, phép nối có thể đã hợp lệ với V101.
- **Theo correction đã được duyệt ngày 25/11**, phải **đánh giá lại** các fact ở đoạn thời gian bị ảnh hưởng, đặc biệt đơn vào ngày 14/11.

Không được âm thầm ghi đè bản lịch sử và xóa dấu vết kết quả cũ. Cần lưu hai phiên bản recorded-time hoặc snapshot bất biến, tạo sự kiện **reconciliation/restate**, đánh dấu báo cáo nào bị ảnh hưởng và kiểm tra con trỏ fact sau correction.

### 8.4. Late-arriving dimension và late-arriving fact

| Tình huống | Ví dụ | Cách hiểu |
| --- | --- | --- |
| **Late-arriving dimension** | Đơn đã tới nhưng bản khách hàng đúng phiên bản chưa được nạp. | Tạm `PENDING_REFERENCE` theo thời hạn/manifest đã duyệt; sau deadline ghi `NO_PARENT/NO_EFFECTIVE`. |
| **Late-arriving fact** | Đơn 14/11 được nạp ngày 20/11. | Ghép parent theo **event_at 14/11**, không theo ingest 20/11. |
| **Retroactive correction** | Ngày 25/11 nguồn sửa khoảng hiệu lực đã ghi cho ngày 14/11. | Đánh giá lại vùng lịch sử bị tác động với as-of/version mới; giữ audit. |
| **Delete/soft delete** | Khách hàng ngừng hoạt động 30/11, vẫn có đơn từ tháng 11. | Liên kết lịch sử vẫn phải có thể tái hiện nếu hợp đồng/retention cho phép. |
| **Đến muộn quá thời hạn** | Parent đến sau khi báo cáo tài chính đã chốt. | Không tự đổi kết luận “đã đầy đủ đúng hạn” của kỳ cũ; cần một bản restatement có kiểm soát. |

**PENDING_REFERENCE không phải PASS.** Nó chỉ có nghĩa hệ thống chưa có đủ dữ liệu trong một **cửa sổ đồng bộ có thời hạn**. Nếu nguồn tham chiếu chưa bao giờ đến, đây là vấn đề **completeness và timeliness** mà kiểm tra temporal integrity cần phơi bày.

## 9. Ràng buộc phòng ngừa và giới hạn của cơ sở dữ liệu

### 9.1. Chặn khoảng valid time sai ngay tại nơi ghi

Với bảng parent đã có các cột đúng kiểu:

~~~sql
-- Ví dụ thiết kế; chỉ triển khai sau khi đã profiling dữ liệu.
ALTER TABLE customer_versions
ADD CONSTRAINT chk_customer_valid_window
CHECK (
    valid_from IS NOT NULL
    AND (valid_to IS NULL OR valid_from < valid_to)
);
~~~

Điều kiện `valid_from IS NOT NULL` giúp loại giá trị không rõ mốc bắt đầu. Để bảo đảm dữ liệu lịch sử đầy đủ, cần xét thêm recorded-time và namespace; một CHECK đơn lẻ không loại mọi rủi ro.

### 9.2. Ngăn overlap ở snapshot đang được ghi nhận

Trong PostgreSQL, có thể cân nhắc **exclusion constraint** với khoảng thời gian, khi kiến trúc cho phép:

~~~sql
-- Chỉ là thiết kế minh họa, không chạy trên DB production.
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE customer_versions
ADD CONSTRAINT ex_customer_current_valid_overlap
EXCLUDE USING gist (
    tenant_id WITH =,
    customer_id WITH =,
    tstzrange(valid_from, valid_to, '[)') WITH &&
)
WHERE (recorded_to IS NULL);
~~~

Ý nghĩa: hai dòng **đang được ghi nhận hiện tại** (theo `recorded_to IS NULL`) của cùng `tenant_id/customer_id` không được có khoảng valid time giao nhau. Constraint này dùng **GiST** kết hợp phép so bằng trên key và phép giao trên range.

**Điều kiện tiên quyết và giới hạn:**

- `tenant_id`, `customer_id` và `valid_from` cần ràng buộc **NOT NULL**; với giá trị NULL, semantics constraint có thể không bảo vệ danh tính như hợp đồng mong đợi.
- Phải có kiểm tra recorded-time: ví dụ `recorded_to > recorded_from` nếu `recorded_to` có mặt, và chỉ cho phép một bản ghi hiện hành theo hợp đồng.
- Constraint trên **chỉ chặn overlap giữa các dòng `recorded_to=NULL`**. Nó **không tự bảo đảm mọi snapshot recorded-time quá khứ** đều hợp lệ, cũng không chống hai correction chồng recorded-time nếu thiết kế ghi phiên bản sai.
- Dữ liệu đang có overlap sẽ làm thêm constraint thất bại; phải điều tra và sửa có bằng chứng trước khi migration.
- Nếu parent nhiều phiên bản được nạp và đóng khoảng trong cùng transaction, thứ tự thao tác/việc defer constraint cần được thiết kế phù hợp.
- Với bảng **partitioned**, cần kiểm tra khả năng ràng buộc toàn cục và giới hạn của PostgreSQL/kiến trúc cụ thể; index cục bộ không tự bảo đảm uniqueness xuyên partition.

### 9.3. Bản ghi bitemporal và khóa ngoại vật lý

Nếu một `version_id` được lưu **nhiều lần** ở các khoảng recorded-time khác nhau do correction, cặp `(tenant_id, customer_id, version_id)` **không còn duy nhất trên toàn bảng lịch sử**. Khi đó không thể đơn giản dùng nó làm **mục tiêu của FK vật lý** nếu DB yêu cầu khóa được tham chiếu là duy nhất.

Một số thiết kế khả thi:

- Bảng **phiên bản bất biến** có `dimension_version_sk` duy nhất cho mỗi bản được phát hành; fact giữ FK tới surrogate đó, và bảng lịch sử recorded-time mô tả revision của thông tin.
- Bảng **snapshot parent bất biến** kèm `snapshot_id`; fact/evaluation lưu snapshot ID và version được đối chiếu.
- Một **bảng lineage/enrichment** riêng chứa fact ID, event time, parent version được resolve, `as_of` và rule version, cho phép đánh giá lại mà không thay dữ liệu gốc.

Chọn cách nào phụ thuộc nhu cầu audit, correction, quyền sửa và khối lượng dữ liệu. Dù có FK vật lý, vẫn phải kiểm tra **event time nằm trong khoảng hiệu lực của version**; FK bằng khóa không tự làm thay nhiệm vụ đó.

### 9.4. Không chọn version bằng race-prone lookup

Nếu hai tiến trình đồng thời sửa timeline parent và enrich fact:

1. Consumer A đọc parent V102.
2. Consumer B ghi correction và đóng V102/mở V103 có hiệu lực hồi tố.
3. Consumer A ghi con trỏ V102 vào fact theo snapshot không còn hợp lệ.

Để giảm rủi ro, cần **transaction/snapshot isolation** phù hợp, versioned reference snapshot hoặc **optimistic concurrency check** theo revision; khi parent thay đổi, tạo sự kiện tái đối soát fact bị ảnh hưởng. Không dựa vào câu `SELECT ... LIMIT 1` riêng lẻ như hàng rào bảo đảm nhất quán.

## 10. Java 17+: đánh giá theo valid time và recorded time

Ví dụ Java sử dụng `Instant` để so trên cùng trục thời gian. Đây là một **bộ phân loại thuần dữ liệu**, giả định dữ liệu đã được parse/chuẩn hóa đúng timezone và được tải từ snapshot đáng tin cậy. Việc lấy dữ liệu từ DB, phân quyền và commit enrichment do tầng tích hợp đảm nhiệm.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

enum TemporalReferenceState {
    MATCH,
    INVALID_FACT_CONTEXT,
    NO_PARENT_BUSINESS_KEY,
    INVALID_PARENT_WINDOW,
    NO_EFFECTIVE_VERSION,
    AMBIGUOUS_EFFECTIVE_VERSION,
    MISSING_VERSION_POINTER,
    WRONG_VERSION_POINTER
}

record OrderFact(
        String tenantId,
        String orderId,
        String customerId,
        Long customerVersionId,
        Instant eventAt,
        boolean trustedEventTime) {}

record CustomerVersion(
        String tenantId,
        String customerId,
        Long versionId,
        Instant validFrom,
        Instant validTo,
        Instant recordedFrom,
        Instant recordedTo) {}

record TemporalReferenceResult(
        TemporalReferenceState state,
        Long expectedVersionId,
        int effectiveVersionCount,
        String reasonCode) {}

final class TemporalReferenceRule {
    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    private static boolean recordedAt(
            CustomerVersion v, Instant asOf) {
        return v.recordedFrom() != null
                && !asOf.isBefore(v.recordedFrom())
                && (v.recordedTo() == null
                    || asOf.isBefore(v.recordedTo()));
    }

    private static boolean validWindow(CustomerVersion v) {
        return v.validFrom() != null
                && (v.validTo() == null
                    || v.validFrom().isBefore(v.validTo()));
    }

    private static boolean validAt(
            CustomerVersion v, Instant eventAt) {
        return validWindow(v)
                && !eventAt.isBefore(v.validFrom())
                && (v.validTo() == null
                    || eventAt.isBefore(v.validTo()));
    }

    static TemporalReferenceResult evaluate(
            OrderFact fact,
            List<CustomerVersion> allVersions,
            Instant asOf) {
        if (fact == null
                || blank(fact.tenantId())
                || blank(fact.orderId())
                || blank(fact.customerId())
                || fact.eventAt() == null
                || !fact.trustedEventTime()) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.INVALID_FACT_CONTEXT,
                    null, 0, "FACT_ID_OR_TIME_NOT_TRUSTED");
        }
        if (allVersions == null || asOf == null) {
            throw new IllegalArgumentException(
                    "Missing parent snapshot or evaluation time");
        }

        List<CustomerVersion> candidates = allVersions.stream()
                .filter(Objects::nonNull)
                .filter(v -> fact.tenantId().equals(v.tenantId()))
                .filter(v -> fact.customerId().equals(v.customerId()))
                .filter(v -> recordedAt(v, asOf))
                .toList();

        if (candidates.isEmpty()) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.NO_PARENT_BUSINESS_KEY,
                    null, 0, "NO_PARENT_IN_ASOF_SNAPSHOT");
        }
        if (candidates.stream().anyMatch(v ->
                !validWindow(v) || v.versionId() == null)) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.INVALID_PARENT_WINDOW,
                    null, 0, "PARENT_INTERVAL_OR_VERSION_INVALID");
        }

        List<CustomerVersion> effective = candidates.stream()
                .filter(v -> validAt(v, fact.eventAt()))
                .toList();

        if (effective.isEmpty()) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.NO_EFFECTIVE_VERSION,
                    null, 0, "PARENT_NOT_VALID_AT_EVENT");
        }
        if (effective.size() > 1) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.AMBIGUOUS_EFFECTIVE_VERSION,
                    null, effective.size(),
                    "MULTIPLE_PARENT_INTERVALS_MATCH");
        }

        Long expected = effective.get(0).versionId();
        if (fact.customerVersionId() == null) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.MISSING_VERSION_POINTER,
                    expected, 1, "FACT_POINTER_MISSING");
        }
        if (!expected.equals(fact.customerVersionId())) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.WRONG_VERSION_POINTER,
                    expected, 1, "FACT_POINTS_TO_WRONG_VERSION");
        }
        return new TemporalReferenceResult(
                TemporalReferenceState.MATCH,
                expected, 1, "TEMPORAL_REFERENCE_MATCH");
    }
}
~~~

**Lưu ý khi áp dụng:**

- `Instant` đã là thời điểm trên trục UTC, nên không dùng `LocalDateTime.now()` hoặc múi giờ server để chọn phiên bản. Với hợp đồng hiệu lực theo **ngày địa phương**, cần chuyển ngày/zone sang instant **trước** bước so.
- `!eventAt.isBefore(validFrom)` và `eventAt.isBefore(validTo)` thực hiện đúng quy tắc **[valid_from, valid_to)**.
- `recordedAt` chỉ chọn parent hiện diện ở **system as-of**; điều đó không có nghĩa timestamp nguồn của fact đã đáng tin, vì `trustedEventTime` được xác nhận **riêng**.
- `effective.size() > 1` trả ambiguous, không chọn phần tử đầu tiên.
- `expectedVersionId` chỉ được cung cấp khi có **đúng một** candidate effective để tránh viết nhầm một version bất kỳ vào fact.
- Nếu parent snapshot **không tải được**, hàm phát sinh lỗi cấu hình để tầng tích hợp chuyển thành `CHECK_ERROR`; không được truyền danh sách rỗng thay cho lỗi hạ tầng và báo `NO_PARENT_BUSINESS_KEY` giả.
- Dữ liệu bitemporal thật cần thêm rule phát hiện **recorded windows chồng lấn, parent version ID trùng, khóa parent NULL**, và tính hợp lệ của metadata nguồn. Mã nhằm giải thích phép đối chiếu temporal, không thay thế kiểm soát toàn bộ bảng lịch sử.
- Nếu toàn bộ danh sách parent là các dòng **đã bị lọc sai tenant/as-of** trước khi truyền vào Java, hàm không thể phát hiện lỗi upstream; cần kiểm thử SQL và Java cùng trên **snapshot đã chốt**.

### 10.1. Một số kiểm thử trực tiếp cho Java/SQL

| Ca | Fact/parent | Kỳ vọng |
| --- | --- | --- |
| T01 | O1 14/11 trỏ V101, V101 hiệu lực đến trước 15/11 | `MATCH`. |
| T02 | O2 đúng 15/11 00:00 trỏ V102 | `MATCH`; ranh giới thuộc V102. |
| T03 | O3 02/12 trỏ V102, V103 mới có hiệu lực | `WRONG_VERSION_POINTER`, expected V103. |
| T04 | Event 31/10 trước phiên bản đầu tiên | `NO_EFFECTIVE_VERSION`. |
| T05 | Customer C-404 không có tại as-of | `NO_PARENT_BUSINESS_KEY`. |
| T06 | Hai parent interval cùng bao phủ 19/11 | `AMBIGUOUS_EFFECTIVE_VERSION`. |
| T07 | Fact có event time đúng nhưng thiếu `customer_version_id` | `MISSING_VERSION_POINTER`. |
| T08 | Fact thiếu `event_at` hoặc nguồn clock không verified | `INVALID_FACT_CONTEXT`. |
| T09 | Parent `valid_to = valid_from` | `INVALID_PARENT_WINDOW`. |
| T10 | Parent `valid_to=NULL`, event sau `valid_from` | Khớp nếu đúng customer/version và snapshot. |
| T11 | Parent record chỉ được ghi nhận **sau** as-of | Không được dùng nó trong snapshot cũ. |
| T12 | Correction ghi nhận sau as-of làm đổi ngày bắt đầu V102 | Kết quả tại as-of cũ phải tái hiện được; tại as-of mới cần đánh giá lại. |
| T13 | Same customer_id ở tenant B và A | Không ghép chéo tenant. |
| T14 | DB lookup lỗi, không có dữ liệu trả về | `CHECK_ERROR` tầng tích hợp, không phải NO_PARENT. |
| T15 | Snapshot có hai hàng cùng `version_id` tại as-of | Rule uniqueness parent phải báo lỗi; không coi con trỏ khớp là đủ. |

## 11. Các chỉ số chất lượng và giám sát pipeline

### 11.1. Hai chỉ số dễ bị đánh đồng

**Độ bao phủ tham chiếu theo business key** đo mức có đối tượng cha tồn tại. **Tỷ lệ liên kết đúng phiên bản** đo kết quả chặt hơn. Hai chỉ số có thể khác lớn:

\[
\operatorname{ParentExistenceCoverage}
=\frac{\#\text{fact có parent business key ở snapshot}}
{\#\text{fact phải liên kết và có khóa hợp lệ}}.
\]

\[
\operatorname{TemporalVersionIntegrityRate}
=\frac{\#\text{fact MATCH}}
{\#\text{fact đủ ngữ cảnh thuộc tập phải liên kết}}.
\]

**Có parent** nhưng **không có parent hiệu lực** không phải MATCH. **Có đúng phiên bản hiệu lực** nhưng **fact trỏ sai** vẫn không MATCH. Nếu chưa tìm được snapshot hoặc không xác minh được thời gian sự kiện, cần báo **measurement coverage** và trạng thái chưa kiểm tra thay vì xóa những dòng khó.

### 11.2. Dashboard nên hiển thị gì?

| Metric | Đơn vị/phân nhóm | Ý nghĩa |
| --- | --- | --- |
| `temporal_reference_pass_pct` | % và số MATCH/denominator theo tenant/source/kỳ | Tỷ lệ tham chiếu đúng phiên bản. |
| `no_parent_count` | Số fact và khóa cha phân biệt | Lỗi thiếu parent, sai namespace hoặc reference đến muộn. |
| `no_effective_version_count` | Số fact, event date và customer | Timeline gap hoặc event time/reference sai. |
| `ambiguous_effective_version_count` | Fact/parent theo customer và cặp version | Parent interval overlap; có thể làm nhân bản JOIN. |
| `wrong_version_pointer_count` | Số fact theo nguồn ETL/enrichment version | Fact trỏ stale/wrong version dù parent có hiệu lực khác. |
| `missing_version_pointer_count` | Số fact có thể resolve nhưng pointer NULL | Chưa hoàn thành enrichment hoặc field thiếu. |
| `invalid_parent_window_count` | Số version, tenant, source | Lỗi cấu trúc timeline cha. |
| `invalid_fact_context_count` | Số fact thiếu khóa hoặc thời gian không verified | Không được lấy vào tử số PASS. |
| `pending_reference_count` và tuổi tồn đọng | Theo giờ/ngày và SLA | Bản ghi chờ late-arriving dimension có quá hạn không? |
| `reference_snapshot_coverage` | Số parent/source snapshot có đủ manifest | Không đo mù nếu bảng reference chưa nạp hoàn chỉnh. |
| `reconciliation_after_correction` | Số fact đã đo lại/số fact bị ảnh hưởng | Theo dõi kết quả sau correction hồi tố. |

Ngoài độ toàn vẹn liên kết, cần theo dõi **source watermark, CDC lag, bản ghi kỳ vọng chưa đến, uniqueness của parent, số version bị overwrite và lỗi truy vấn snapshot**.

### 11.3. Đừng chỉ theo dõi tỷ lệ toàn hệ thống

Giả sử một nguồn POS có 200 fact, **30 fact trỏ sai version**, còn 9.800 fact từ API đều MATCH. Tỷ lệ lỗi toàn hệ thống là `30/10.000 = 0,3%`, nhưng **15% fact của POS** có tham chiếu lịch sử sai.

Đó là lý do phải tách **tenant, source, version của producer/enrichment, khoảng event_at, loại nghiệp vụ, kỳ nạp** và báo cả số lượng. Một thay đổi ETL đột ngột áp `customers_current` vào đơn lịch sử có thể làm tăng `WRONG_VERSION_POINTER` ngay trong một nguồn nhỏ.

### 11.4. Các lỗi nên có cảnh báo ngay

- **Overlap parent** trong các nhóm dùng để quyết định giá/thuế/điều khoản, vì một fact có thể ghép sang **hai bản**.
- **Wrong version pointer** hàng loạt sau thay đổi SQL/enrichment.
- **No effective version** đột tăng ở một vùng ngày lịch sử do correction hoặc load thiếu.
- **Parent snapshot mất dữ liệu** làm `NO_PARENT` tăng cùng lúc ở nhiều tenant.
- **Pending reference quá hạn** mà số bản ghi vẫn không giảm.
- **CHECK_ERROR** khiến báo cáo không được tạo hoặc bị ghi 100% PASS giả do mẫu số 0.

Ngưỡng cảnh báo phải theo **tác động mục đích sử dụng**: sai phiên bản giá/thuế có thể trọng yếu ngay với ít bản ghi; báo cáo hành vi người dùng có thể có chính sách cách ly khác.

## 12. Quy trình điều tra và sửa sai

### 12.1. Luồng quyết định

~~~mermaid
flowchart TD
    A[Nhận fact, giữ event time và business key gốc] --> B[Kiểm tra ID/namespace và độ tin cậy event time]
    B --> C{Có đủ ngữ cảnh?}
    C -->|Không| D[INVALID_FACT_CONTEXT: xác minh nguồn]
    C -->|Có| E[Đọc parent snapshot đúng as-of]
    E --> F{Snapshot/lookup sẵn sàng?}
    F -->|Không| G[CHECK_ERROR: giữ trạng thái chưa kiểm chứng]
    F -->|Có| H{Có parent business key?}
    H -->|Không| I[NO_PARENT: kiểm tra nguồn, pending/backfill]
    H -->|Có| J[Kiểm tra valid intervals và uniqueness parent]
    J --> K{Có đúng một version hiệu lực?}
    K -->|Không| L[NO_EFFECTIVE / AMBIGUOUS / INVALID_PARENT]
    K -->|Có| M{Fact trỏ đúng version ID?}
    M -->|Không| N[MISSING / WRONG_VERSION_POINTER]
    M -->|Có| O[MATCH: ghi bằng chứng snapshot]
    I --> P[Điều tra nguồn, khôi phục và đánh giá lại]
    L --> P
    N --> P
    D --> P
    P --> Q[Nạp lại idempotent và đối soát as-of/version]
    Q --> R[Giám sát coverage, conflict và độ trễ]
    O --> R
~~~

### 12.2. Hành động theo nguyên nhân

| Phát hiện | Cách xử lý đúng | Điều không nên làm |
| --- | --- | --- |
| `NO_PARENT_BUSINESS_KEY` | Kiểm tra namespace, source manifest và late-arriving parent; chờ có hạn hoặc báo thiếu. | Tự gắn customer “UNKNOWN” rồi coi quan hệ đã đúng. |
| `NO_EFFECTIVE_VERSION` | Xác minh event time, timeline và gap; bổ sung phiên bản từ nguồn có thẩm quyền nếu hợp lệ. | Lấy phiên bản gần nhất không cần kiểm tra khoảng. |
| `AMBIGUOUS_EFFECTIVE_VERSION` | Cách ly/điều tra các khoảng chồng nhau; xác nhận correction, sửa timeline có version. | `ORDER BY valid_from DESC LIMIT 1` rồi ẩn overlap. |
| `WRONG_VERSION_POINTER` | Resolve đúng một version tại event time và snapshot, sửa enrichment theo giao thức có bằng chứng. | Ghi đè version ID trong fact ngay không lưu raw/audit. |
| `MISSING_VERSION_POINTER` | Đo lại và hoàn thiện enrichment, kiểm tra completeness của trường tham chiếu. | Tự đánh dấu PASS chỉ vì customer ID có thật. |
| `INVALID_PARENT_WINDOW` | Sửa parent nguồn và ràng buộc khoảng, tái đánh giá fact liên quan. | Đổi `valid_to=NULL` cho mọi hàng sai để né kiểm tra. |
| `INVALID_FACT_CONTEXT` | Kiểm tra khóa/tenant, timestamp trust và hợp đồng nguồn. | Dùng thời điểm ingest thay cho event time mà không nói rõ. |
| `CHECK_ERROR` | Retry có giới hạn, kiểm tra snapshot/DB và bảo vệ điểm dùng có rủi ro cao. | Thay danh sách parent lỗi bằng danh sách rỗng rồi coi là thiếu thật. |

### 12.3. Bảy bước phục hồi có kiểm soát

1. **Khoanh vùng:** rule ID/version, tenant/source, fact/event time, affected customer IDs, as-of và snapshot lineage.
2. **Bảo toàn bằng chứng:** raw key, version ID fact đang lưu, parent intervals đã ghi nhận, recorded time, run ID, timestamp gốc và trạng thái đo.
3. **Xác minh nguồn có thẩm quyền:** timeline parent, effective date của hợp đồng, revision/correction và lý do thay đổi.
4. **Phân loại nguyên nhân:** thiếu parent do nạp muộn, gap/overlap, FK stale, join sai grain, clock/timezone sai, race condition hoặc mất snapshot.
5. **Sửa ở lớp phát sinh lỗi:** parent timeline, mapping/enrichment, CDC hoặc khóa fact. Không tự điều chỉnh event time để “khớp” một version tiện lợi.
6. **Nạp lại idempotent và đánh giá lại:** dùng business key, snapshot/correction version, transaction và xác minh không nhân bản fact khi rerun.
7. **Đóng bằng chứng:** số fact trước/sau, bản ghi còn lỗi, thay đổi downstream và sự phê duyệt của Data Owner. Giữ trạng thái **ở as-of cũ** để tái lập, ghi riêng kết quả sau sửa.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Kiểm tra `customer_id` tồn tại là đủ. | Không phát hiện fact trỏ phiên bản đã hết hạn. | Kiểm tra **business key + event time + version ID**. |
| JOIN vào bảng `customers_current` cho mọi fact lịch sử. | Ghi hạng khách/giá hiện tại lên giao dịch cũ. | Point-in-time join với valid time. |
| Chọn `MAX(valid_from)` hoặc `LIMIT 1` khi overlap. | Che tình trạng nhiều phiên bản có hiệu lực. | Đếm match; chỉ resolve khi **đúng một**. |
| Dùng `ingested_at` thay `event_at`. | Late-arriving fact được ghép vào version sau. | Giữ event time đáng tin và định nghĩa nghiệp vụ rõ. |
| Dùng `valid_to <= event_at` theo sai chiều. | Chọn phiên bản đã hết hiệu lực. | Áp `valid_from <= event_at < valid_to`. |
| Coi `valid_to` là mốc cuối **bao gồm** ở cả hai version liên tiếp. | Hai version cùng khớp tại ranh giới. | Khoảng **[from,to)** nhất quán. |
| Coi mọi `NULL valid_to` là “không hợp lệ”. | Loại bản đang hiệu lực nếu hợp đồng quy ước mở. | Xác nhận semantics NULL, bảo đảm from có mặt. |
| Áp timezone của máy chủ cho timestamp local thiếu offset. | Chọn sai version vào biên ngày/DST. | Parse theo source zone có căn cứ, dùng instant. |
| Chỉ kiểm tra parent hiện tại, không lưu recorded-time. | Không tái hiện được kết quả trước correction. | Snapshot bất biến hoặc bitemporal history. |
| Gộp hai tenant có customer ID trùng. | Liên kết sai đối tượng dù ID “tồn tại”. | Khóa hợp thành theo namespace. |
| Không phát hiện parent version ID trùng. | JOIN nhân bản fact và các metric. | Rule uniqueness parent trước khi ghép. |
| Tự lấp gap bằng “last known value”. | Bịa hiệu lực mà nguồn chưa xác nhận. | Cần hợp đồng carry-forward và khoảng hiệu lực được phê duyệt. |
| Ghi đè lịch sử khi correction hồi tố. | Không audit/tái lập được kết quả cũ. | Lưu recorded time, as-of và restatement. |
| Loại fact thiếu parent khỏi `INNER JOIN` rồi báo PASS cao. | Mẫu số bị thu nhỏ, giấu thiếu liên kết. | `LEFT JOIN`/anti-join và nhãn trạng thái rõ. |
| Coi `PENDING_REFERENCE` là PASS. | Che late-arriving dimension không bao giờ đến. | Deadline và cảnh báo quá hạn. |
| Chỉ kiểm tra version ID tồn tại bằng FK vật lý. | Không bảo đảm quan hệ đúng khoảng hiệu lực. | Rule temporal integrity hoặc ràng buộc thời gian tương ứng. |
| Xem parent timeline trùng là “uniqueness của customer sai”. | Xóa các phiên bản lịch sử hợp lệ. | Grain là **mỗi phiên bản**, overlap mới là ràng buộc cần kiểm. |

## 14. Bài tập thực hành

Một nền tảng đa tenant có bảng `customer_versions` ở snapshot đã ghi nhận tại **05/12/2026 12:00+07**. Các thời điểm sau đều theo UTC+07; `NULL valid_to` có nghĩa mở đến tương lai.

**Phiên bản cha:**

| Tenant | Customer | Version | `valid_from` | `valid_to` |
| --- | --- | --- | --- | --- |
| A | C-1 | V101 | 01/11 00:00 | 15/11 00:00 |
| A | C-1 | V102 | 15/11 00:00 | 01/12 00:00 |
| A | C-1 | V103 | 01/12 00:00 | NULL |
| A | C-2 | V201 | 01/11 00:00 | 20/11 00:00 |
| A | C-2 | V202 | 18/11 00:00 | 01/12 00:00 |
| B | C-1 | V301 | 01/11 00:00 | NULL |

**Mười fact đơn hàng tại snapshot:**

| Fact | Tenant | Customer | `event_at` | Version fact đã lưu |
| --- | --- | --- | --- | --- |
| O1 | A | C-1 | 14/11 09:00 | V101 |
| O2 | A | C-1 | 15/11 00:00 | V101 |
| O3 | A | C-1 | 15/11 00:00 | V102 |
| O4 | A | C-1 | 02/12 08:00 | V103 |
| O5 | A | C-1 | 30/10 15:00 | V101 |
| O6 | A | C-9 | 10/11 08:00 | V999 |
| O7 | A | C-2 | 18/11 10:00 | V201 |
| O8 | A | C-1 | 18/11 10:00 | NULL |
| O9 | A | C-1 | 20/11 10:00 | V102 |
| O10 | A | C-1 | NULL | V102 |

Giả định `event_at` của O1–O9 đã được **VERIFIED**, mọi khóa fact khác đầy đủ, mỗi fact đúng một dòng logic, parent không có dòng thiếu valid_from hoặc version ID trùng, và con trỏ version bắt buộc trong fact sau enrichment.

**Yêu cầu:**

1. Phân loại từng fact theo `MATCH`, `WRONG_VERSION_POINTER`, `NO_EFFECTIVE_VERSION`, `NO_PARENT_BUSINESS_KEY`, `AMBIGUOUS_EFFECTIVE_VERSION`, `MISSING_VERSION_POINTER`, `INVALID_FACT_CONTEXT`.
2. Tính **tỷ lệ MATCH trên tập đủ ngữ cảnh để kết luận**, và **tỷ lệ có thể xác định duy nhất version hiệu lực**.
3. Giải thích tại sao O2 và O3 có cùng `event_at` nhưng kết quả khác nhau.
4. Nếu có một fact thuộc tenant B, customer C-1, event_at 20/11 và version V301, có được JOIN vào V102 của tenant A không? Tại sao?
5. Hãy chỉ ra khoảng parent nào overlap và hậu quả của `JOIN` trực tiếp trên hai đoạn đó.
6. Giả sử ngày 10/12 nguồn gửi correction được duyệt: V102 có hiệu lực từ **14/11 00:00** thay vì 15/11; V101 kết thúc 14/11. O1 khi đánh giá **tại as-of 05/12** và tại **as-of 11/12** sẽ ra kết quả thế nào nếu con trỏ fact chưa được cập nhật?
7. Một customer mới được nạp muộn sau khi fact đã đến. Có được thay trạng thái `NO_PARENT` trước đó thành “đã đạt đúng hạn” không?
8. Nêu ít nhất **ba ca kiểm thử ranh giới** và **hai chỉ số dashboard** để nhận diện lỗi temporal reference khi nâng cấp pipeline.

### Gợi ý đáp án

| Fact | Kết quả | Vì sao? |
| --- | --- | --- |
| O1 | **MATCH** | 14/11 09:00 thuộc V101. |
| O2 | **WRONG_VERSION_POINTER** | Đúng 15/11 00:00 là lúc V102 bắt đầu; V101 đã hết hạn. |
| O3 | **MATCH** | 15/11 00:00 thuộc V102 và con trỏ đúng. |
| O4 | **MATCH** | 02/12 thuộc V103 mở từ 01/12. |
| O5 | **NO_EFFECTIVE_VERSION** | Trước valid_from đầu tiên của C-1, tenant A. |
| O6 | **NO_PARENT_BUSINESS_KEY** | Không có C-9 trong tenant A ở snapshot. |
| O7 | **AMBIGUOUS_EFFECTIVE_VERSION** | 18/11 10:00 thuộc cả V201 và V202. |
| O8 | **MISSING_VERSION_POINTER** | V102 là phiên bản hiệu lực duy nhất nhưng con trỏ NULL. |
| O9 | **MATCH** | 20/11 thuộc V102, con trỏ đúng. |
| O10 | **INVALID_FACT_CONTEXT** | Thiếu event_at nên chưa thể xác định valid time. |

1. Có **4 MATCH** (O1, O3, O4, O9). Tập fact đủ ngữ cảnh để kết luận là **9** (loại O10); tỷ lệ = \(4/9\approx\mathbf{44{,}44\%}\).
2. Có **6 fact có đúng một version hiệu lực**: 4 MATCH + O2 (pointer sai) + O8 (pointer thiếu); tỷ lệ = \(6/9\approx\mathbf{66{,}67\%}\). Con trỏ có thể sửa không đồng nghĩa fact đã đạt.
3. O2 và O3 cùng thời điểm **15/11 00:00**, nhưng khoảng V101 là **[01/11,15/11)** nên loại thời điểm kết thúc; V102 bắt đầu **bao gồm** mốc đó. O2 giữ V101 sai, O3 giữ V102 đúng.
4. **Không.** Khóa liên kết bao gồm tenant; tenant B/C-1 dùng V301 ở khoảng đã xác định. Trùng `customer_id` giữa tenant không chứng minh là cùng khách.
5. V201 `[01/11,20/11)` và V202 `[18/11,01/12)` của A/C-2 giao nhau trong **[18/11,20/11)**. Nếu JOIN trực tiếp mà không đếm match, O7 có thể sinh **hai dòng**, gây nhân bản tổng tiền hoặc phân đoạn.
6. Tại `as-of 05/12`, O1 14/11 09:00 thuộc **V101**, nên **MATCH**. Nếu correction được lưu với recorded-time từ 10/12, tại `as-of 11/12` O1 thuộc **V102**, trong khi fact còn trỏ V101 → **WRONG_VERSION_POINTER**. Phải lưu và kiểm tra cả hai kết quả theo as-of, không xóa bằng chứng cũ.
7. **Không.** Khi parent đến muộn, có thể cải thiện coverage và liên kết tại mốc kiểm tra mới; nhưng tình trạng **đúng hạn** ở as-of cũ không tự được đổi. Báo riêng trạng thái phục hồi và SLA.
8. Test ví dụ: event bằng `valid_to`/`valid_from`; khoảng overlap; khoảng gap; parent mở `valid_to=NULL`; timestamp sai zone; tenant trùng customer ID; correction sau as-of; parent snapshot lỗi. Metrics: `wrong_version_pointer_count`, `no_effective_version_count`, `ambiguous_effective_version_count`, `temporal_reference_pass_pct` và `pending_reference_overdue_count` theo nguồn/tenant.

## Ghi nhớ

- **Khóa tham chiếu tồn tại chưa đủ**: cần đúng **business key, namespace, event time và version hiệu lực** trong snapshot được chốt.
- Dùng khoảng **[valid_from, valid_to)** và instant đã được xác thực; tại mốc kết thúc một version thì phải chuyển sang version kế tiếp nếu có.
- **Valid time** mô tả hiệu lực nghiệp vụ, **recorded/system time** mô tả kiến thức hệ thống theo as-of; correction hồi tố đòi kết quả có thể tái lập và đánh giá lại.
- **Không chọn version mới nhất tùy ý** khi có overlap; phải yêu cầu **đúng một** phiên bản tại event time trước khi so version pointer.
- **NO_PARENT, NO_EFFECTIVE, AMBIGUOUS, WRONG_VERSION_POINTER, MISSING_POINTER, INVALID_CONTEXT và CHECK_ERROR** cần trạng thái và cách xử lý riêng; không làm đẹp tỷ lệ bằng `INNER JOIN` hoặc bỏ nhóm chờ.
- PostgreSQL có thể dùng `tstzrange`, `&&`, `LATERAL`, `COUNT FILTER` và ràng buộc exclusion; Java dùng `Instant` và so ranh giới. Tuy vậy, **temporal FK là một chính sách vượt trên phép FK bằng khóa thông thường**.
- Trong `DATA_QUALITY`, toàn vẹn liên kết theo thời gian cần đi cùng các kiểm tra **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, đối soát dữ liệu nguồn, giám sát late-arriving records và phục hồi idempotent có bằng chứng.
