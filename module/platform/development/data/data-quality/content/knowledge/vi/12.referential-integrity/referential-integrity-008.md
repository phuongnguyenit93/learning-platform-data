# Xử lý tham chiếu đến đối tượng chưa được nạp

Một sự kiện đơn hàng đã đến pipeline lúc **10:00** và chứa mã khách hàng `C-200`. Bảng khách hàng tại thời điểm đó chưa có `C-200`, nên một phép `LEFT JOIN` trả về `NULL`. Nhưng đến **10:12**, bản ghi khách hàng mới được nạp, với thời điểm hiệu lực từ trước lúc đơn hàng phát sinh. Vậy sự kiện lúc 10:00 là **sai khóa ngoại**, hay chỉ đang **đến trước dữ liệu tham chiếu**?

Nếu đánh dấu ngay là dữ liệu sai và xóa đơn hàng, ta có thể mất giao dịch thật. Nếu tự gắn khách hàng `UNKNOWN` rồi phát hành không kiểm soát, báo cáo theo khách hàng có thể sai. Nếu chờ vô hạn, pipeline có thể không bao giờ hoàn tất. Bài toán cốt lõi là **xử lý tham chiếu chưa được nạp bằng trạng thái, bằng chứng và hạn chờ rõ ràng**.

Bài học thuộc chương **Toàn vẹn liên kết** của mô-đun **DATA_QUALITY**. Người học thực hành đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, sử dụng data profiling, SQL/Java, thiết lập quy tắc và metric, phát hiện bất thường, cách ly bản ghi lỗi và kiểm soát chất lượng pipeline. Trọng tâm ở đây là **referential integrity trong hệ thống dữ liệu bất đồng bộ**, nơi sự kiện nghiệp vụ và đối tượng được tham chiếu không nhất thiết đến theo cùng thứ tự.

> **Nguyên tắc:** `NOT_FOUND_NOW` chưa chắc là `INVALID_REFERENCE`. Phải phân biệt **không có đối tượng trong snapshot tham chiếu hiện tại**, **đối tượng có nhưng chưa được nạp**, **đối tượng không hợp lệ thật sự** và **không đủ bằng chứng để kết luận**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một khóa tham chiếu chưa tìm thấy trong bảng đích **chưa đủ** để kết luận bản ghi nguồn sai.
2. Phân biệt **khóa tham chiếu bị thiếu**, **tham chiếu tới đối tượng chưa được nạp**, **tham chiếu đã quá hạn chờ**, **tham chiếu xác nhận không hợp lệ** và **tham chiếu mơ hồ**.
3. Thiết kế hợp đồng khóa ghép, namespace, thời điểm hiệu lực, phiên bản reference, lịch nạp và ngưỡng chờ.
4. Chọn chiến lược phù hợp: **giữ ở staging/pending**, retry, quarantine, **inferred member**, hoặc **unknown member có kiểm soát**.
5. Viết SQL PostgreSQL kiểm tra tham chiếu theo **tenant, business key, event time và thời điểm dữ liệu tham chiếu đã được nạp**.
6. Dùng Java 17+ phân loại trạng thái tham chiếu, tách logic nghiệp vụ khỏi cơ chế retry và công bố.
7. Định nghĩa metric, quality gate và quy trình khôi phục bảo đảm không mất đơn hàng, không nhân bản giao dịch và không phát hành liên kết sai.

## 2. Tại sao dữ liệu có thể đến trước đối tượng được tham chiếu?

Xét hai nguồn nạp độc lập:

```text
Nguồn ORDER                             Nguồn CUSTOMER
09:58  Tạo đơn O-101 -> C-200            09:40  Khách C-200 được tạo
10:00  Đơn O-101 được nhận               10:12  Customer CDC tới warehouse
          │                                          │
          ▼                                          ▼
     stg_order_event                           dim_customer_history
          │                                          │
10:00  JOIN: chưa thấy C-200          10:12  JOIN lại: thấy C-200
          │                                          │
          └──────── pending / retry ─────────────────┘
```

Tại **10:00**, `O-101` không tìm thấy khách hàng, nhưng `C-200` đã tồn tại trong hệ thống nguồn từ **09:40**. Sự khác biệt do **thời gian nạp** chứ chưa phải lỗi nghiệp vụ. Đây là trường hợp **late-arriving dimension/reference**: đối tượng tham chiếu được nạp **sau** sự kiện đang cần liên kết.

Những nguyên nhân thường gặp:

- Hai topic Kafka hoặc hai CDC connector có lịch/độ trễ khác nhau.
- Pipeline đơn hàng chạy trước pipeline khách hàng.
- Bản ghi tham chiếu bị retry hoặc nằm trong queue chậm.
- CDC snapshot ban đầu chưa hoàn thành, nhưng dữ liệu giao dịch đã được cho vào xử lý.
- Bảng dimension cần chuẩn hóa, hợp nhất thực thể hoặc phê duyệt trước khi nạp.
- Dữ liệu lịch sử được backfill, còn reference snapshot phù hợp chưa sẵn sàng.
- Khách hàng có các phiên bản hiệu lực theo thời gian (SCD Type 2), trong đó phiên bản đúng chưa được nạp hoặc bị chồng lấn.

**Cảnh báo:** Không phải mọi trường hợp thiếu kết quả JOIN đều là “late-arriving”. Mã sai, khác tenant, khác hệ thống namespace, thiếu khóa, reference bị xóa, sai thời điểm hiệu lực hoặc lỗi mapping cũng có thể làm JOIN không khớp.

## 3. Phân biệt các trạng thái thay vì chỉ đúng/sai

Một state machine có thể dùng các nhãn sau:

| Trạng thái | Tiêu chí | Cách xử lý |
|---|---|---|
| `RESOLVED` | Tìm thấy **đúng một** đối tượng tham chiếu hợp lệ theo khóa, phiên bản và thời điểm hiệu lực | Được xem xét phát hành, nếu các rule khác cũng đạt. |
| `INVALID_KEY` | Khóa bắt buộc là `NULL`, trắng hoặc sai định dạng/namespace | Quarantine, yêu cầu sửa nguồn; không retry JOIN vô hạn. |
| `PENDING_REFERENCE` | Chưa có đối tượng phù hợp, nhưng vẫn trong thời gian chờ được duyệt | Giữ lại, retry khi reference cập nhật, theo dõi tuổi pending. |
| `EXPIRED_UNRESOLVED` | Hết thời hạn chờ mà vẫn chưa có đối tượng đủ điều kiện | Cảnh báo/chặn/quarantine hoặc ngoại lệ có phê duyệt. |
| `CONFIRMED_INVALID` | Nguồn có thẩm quyền xác nhận khóa không tồn tại hoặc không hợp lệ trong phạm vi | Xử lý lỗi nguồn; không coi là trễ thông thường. |
| `AMBIGUOUS_REFERENCE` | Có **hơn một** version/đối tượng cùng đủ điều kiện | Chặn và sửa mô hình reference/SCD, không chọn tùy tiện. |
| `UNKNOWN_CHECK` | Không thể kiểm tra vì thiếu reference snapshot, thiếu watermark, lỗi truy cập hoặc timestamp | Không đánh dấu PASS; ghi nguyên nhân và retry/điều tra. |

`EXPIRED_UNRESOLVED` **không đồng nghĩa** với `CONFIRMED_INVALID`. Nó chỉ khẳng định rằng **mốc chờ theo SLA đã hết**. Để tuyên bố khóa sai thực sự, cần bằng chứng đủ mạnh: danh mục tham chiếu có thẩm quyền đã chốt, phản hồi xác minh từ hệ thống nguồn, hoặc hợp đồng chứng minh miền khóa hoàn chỉnh trong kỳ.

### 3.1. Khóa thiếu khác khóa không tìm thấy

- `customer_id IS NULL`: **completeness/validity của khóa** không đạt.
- `customer_id = 'C-200'` nhưng chưa thấy trong dimension: **referential check chưa phân giải**.
- `customer_id = 'C-200'` và có đúng một reference hợp lệ: **referential check đạt**.
- Có reference đúng khóa nhưng thuộc tenant khác: **không được ghép**.
- Có reference nhưng chưa hiệu lực tại `order_event_at`: **không được dùng** chỉ vì cùng mã.

Phân biệt các trường hợp này giúp thiết kế hành động phù hợp. Retry không chữa được `NULL` hoặc khóa thật sự sai, còn xóa vội một tham chiếu pending có thể làm mất giao dịch hợp lệ.

## 4. Xác định mức hạt, khóa và thời điểm tham chiếu

Giả sử:

- Một sự kiện đơn hàng được định danh bởi `(tenant_id, source_system, event_id)`.
- Một khách hàng trong dimension được định danh nghiệp vụ bởi `(tenant_id, customer_business_id)`.
- Khách hàng có thể có nhiều phiên bản theo SCD Type 2. Mỗi phiên bản có `valid_from` và `valid_to` tạo khoảng hiệu lực nửa mở **`[valid_from, valid_to)`**.
- Đơn hàng tham chiếu phiên bản khách hàng có hiệu lực tại **`order_event_at`**, không mặc định tại lúc ETL chạy.
- Cột `loaded_at` chỉ thời điểm phiên bản dimension **có thể được truy vấn**, không phải thời điểm khách hàng thực sự được tạo.

**Hợp đồng liên kết:**

```text
Reference key:
  order.tenant_id              = customer.tenant_id
  order.customer_business_id   = customer.customer_business_id

Temporal condition:
  customer.valid_from <= order.order_event_at
  AND (
    customer.valid_to IS NULL
    OR order.order_event_at < customer.valid_to
  )

Visibility at evaluation time:
  customer.loaded_at <= as_of

Expected match:
  exactly one valid customer version
```

Nếu thiếu điều kiện `tenant_id`, hai khách hàng cùng mã `C-200` thuộc hai tổ chức có thể bị ghép nhầm. Nếu bỏ thời điểm hiệu lực, một giao dịch lịch sử có thể bị ghép với **phiên bản khách hàng hiện tại** thay vì bản hợp lệ khi giao dịch phát sinh.

### 4.1. Mức hạt và tính duy nhất của dimension

Trước khi kiểm tra sự kiện, phải bảo đảm:

1. Khóa tham chiếu bắt buộc không thiếu/trắng.
2. Hai phiên bản dimension cùng `(tenant_id, customer_business_id)` **không có khoảng hiệu lực chồng lấn** nếu hợp đồng yêu cầu đúng một phiên bản tại một thời điểm.
3. Các bản nạp lại không nhân bản cùng phiên bản.
4. `customer_sk` (surrogate key trong warehouse) duy nhất và ổn định theo phiên bản.
5. Các phiên bản có `valid_from`, `valid_to` đáng tin; thời gian hiệu lực **khác** thời gian nạp.

Nếu có hai bản reference khớp một sự kiện, không dùng `LIMIT 1` hay `MAX(customer_sk)` làm “sửa lỗi”. Đó là `AMBIGUOUS_REFERENCE`; một số truy vấn thiếu kiểm soát có thể nhân đôi doanh thu khi JOIN.

## 5. Đặt thời hạn chờ và yêu cầu bằng chứng

Bài học dùng chính sách minh họa: **khách hàng được phép đến muộn tối đa 2 giờ kể từ khi đơn hàng được nhận vào staging**.

```text
first_seen_at = 10:00
reference_wait_sla = 2 giờ (wall-clock)
deadline_at = 12:00

10:00 - 11:59:59...  không thấy dimension -> PENDING_REFERENCE
12:00 trở đi:       không thấy dimension -> EXPIRED_UNRESOLVED
Bất kỳ lúc nào:     có đúng 1 phiên bản hợp lệ -> RESOLVED
```

**Vì sao dùng `first_seen_at`/`ingested_at`?** Đây là mốc pipeline có thể biết và kiểm soát, phù hợp đo thời gian chờ trong chính hệ thống. Nếu SLA tính từ `source_published_at` hoặc từ sự kiện nghiệp vụ thì cần đổi công thức **có chủ đích**, không trộn các mốc trong cùng metric.

Hợp đồng thực tế nên ghi:

| Thành phần | Ví dụ |
|---|---|
| `rule_id` | `ORDER_CUSTOMER_REFERENCE` |
| `rule_version` | `1.0.0` |
| `source_event_grain` | `(tenant_id, source_system, event_id)` |
| `reference_key` | `(tenant_id, customer_business_id)` |
| `reference_snapshot_version` | `customer-cdc-snapshot-017` |
| `temporal_match` | Version dimension có hiệu lực tại `order_event_at` |
| `wait_timeout` | `PT2H`, wall-clock |
| `clock_start` | `first_seen_at` |
| `calendar_policy` | 24/7; nếu chỉ đếm giờ làm việc phải có calendar version |
| `as_of` | Một `Instant` cố định khi đánh giá |
| `publication_policy` | Không phát hành fact tài chính chưa liên kết khách nếu rule bắt buộc |
| `owner` | Chủ dữ liệu khách hàng và chủ dữ liệu đơn hàng |
| `evidence` | Manifest/CDC checkpoint, trạng thái reference feed, hash/ID snapshot |

Ngưỡng **2 giờ** là ví dụ dạy học, không phải chuẩn chung. Với thanh toán hoặc kiểm soát truy cập, tham chiếu chưa phân giải có thể bắt buộc **BLOCK ngay**. Với phân tích thử nghiệm, chính sách có thể cho phép ghi nhận `UNKNOWN` có cờ để bổ sung sau, nhưng phải bảo đảm không làm phát sinh quyết định sai.

## 6. Những chiến lược xử lý và đánh đổi

| Chiến lược | Phù hợp khi | Rủi ro cần kiểm soát |
|---|---|---|
| **Giữ tại staging/pending** | Liên kết bắt buộc và reference dự kiến sắp tới | Pending tích tụ, mất SLA, bộ nhớ/chi phí lưu trữ tăng. |
| **Retry có lịch và trigger từ reference CDC** | Độ trễ theo nhịp nguồn, có ID idempotent | Retry dồn dập, xử lý hai lần, starvation hoặc bỏ sót sau sự cố. |
| **Quarantine sau timeout** | Đã vượt cửa sổ chờ hoặc thiếu bằng chứng quan trọng | Không phát hành fact; phải báo ảnh hưởng completeness và SLA. |
| **Inferred member (thành viên suy ra/tạm)** | Data warehouse cho phép lập placeholder đúng một business key | Dữ liệu mô tả chưa đầy đủ, placeholder có thể bị dùng như bản ghi xác minh. |
| **Unknown member (khóa đại diện chưa biết)** | Một số báo cáo tổng hợp cần giữ dòng fact nhưng chưa thể gán dimension | Nhóm “không xác định” che lỗi nếu không có chỉ số và cơ chế restatement; không phù hợp mọi consumer. |
| **Từ chối ngay** | Khóa bắt buộc thiếu/sai rõ ràng, quyền truy cập hoặc giao dịch rủi ro cao | Cần bảo đảm không đánh nhầm reference chưa kịp nạp thành khóa sai. |

### 6.1. Giữ pending và retry có giới hạn

Một hệ thống pending nên lưu **bền vững**, không chỉ giữ trong RAM:

```text
order_id / event_id
tenant_id, source_system, customer_business_id
first_seen_at, deadline_at
last_checked_at, attempt_count, next_retry_at
reference_snapshot_checked, reason_code, state
source_payload_ref / payload_hash
```

Hành động:

1. Ghi sự kiện vào staging/raw, giữ nguyên khóa và payload.
2. Kiểm tra khóa bắt buộc. Nếu không hợp lệ, phân loại riêng, không đưa vào retry reference vô hạn.
3. Nếu thiếu dimension và còn trong timeout, đưa vào `PENDING_REFERENCE`.
4. Retry bằng **backoff có giới hạn**, hoặc kích hoạt khi bản tham chiếu liên quan được nạp.
5. Khi tìm được đúng một reference hợp lệ, đưa sự kiện qua cổng chất lượng và phát hành bằng thao tác **idempotent**.
6. Nếu hết hạn, đánh dấu `EXPIRED_UNRESOLVED`, báo sự cố/quarantine. Dữ liệu tham chiếu tới sau vẫn có thể phục hồi qua **replay được kiểm toán**, nhưng không xóa lịch sử vi phạm SLA.

**Không dùng busy loop** kiểm tra từng giây cho hàng triệu khóa thiếu. Tổ chức index theo `tenant_id/customer_business_id` và `next_retry_at`, giới hạn lượt retry, quản lý dead-letter queue và cảnh báo backlog.

### 6.2. Inferred member có khác unknown member?

**Inferred member:** tạo một dimension record tạm theo **business key đã biết**, ví dụ `(T1,C-200)`, gán surrogate key ổn định, `is_inferred = TRUE`. Khi dữ liệu khách hàng thật tới, bổ sung thông tin theo chính sách đã duyệt. Không tự coi các trường mô tả như vùng, hạng khách hàng hoặc trạng thái pháp lý là đúng chỉ vì khóa đã tồn tại.

**Unknown member:** mọi reference chưa xác định có thể tạm trỏ tới một surrogate key chung, ví dụ `customer_sk = 0`. Dòng fact lúc này không có liên kết cụ thể tới `C-200` trong dimension, cần lưu **business key gốc và trạng thái unresolved** ở nơi truy vết để có thể sửa liên kết sau. Unknown member không giúp phân biệt hai khách hàng đang chờ nếu thiếu khóa vết.

Với **SCD Type 2**, việc cập nhật inferred member phải xác định thời điểm hiệu lực và lịch sử. Không sửa đè một bản dimension làm thay đổi sai kết quả của fact lịch sử. Mọi phương án phát hành tạm cần rule có phiên bản, quyết định consumer và audit.

**Không tạo inferred member cho khóa không đáng tin hoặc sai miền**, vì có thể tạo “khách hàng ma” khó xóa. Đối với fact tài chính hoặc kiểm soát truy cập, thường nên giữ pending/quarantine cho tới khi có bằng chứng đủ mạnh.

## 7. Lược đồ thực hành PostgreSQL

Ví dụ sử dụng **PostgreSQL 15+**. Các bảng sau là mô hình để học; trong môi trường thật cần thêm partition, index, kiểm soát truy cập, transaction và lịch sử chỉnh sửa theo quy định tổ chức.

### 7.1. Sự kiện đơn hàng và dimension có lịch sử

```sql
CREATE TABLE stg_order_event (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    customer_business_id TEXT,
    order_event_at TIMESTAMPTZ,
    first_seen_at TIMESTAMPTZ NOT NULL,
    amount_vnd NUMERIC(18,2),
    PRIMARY KEY (tenant_id, source_system, event_id)
);

CREATE TABLE dim_customer_history (
    customer_sk BIGINT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    customer_business_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    loaded_at TIMESTAMPTZ NOT NULL,
    is_inferred BOOLEAN NOT NULL DEFAULT FALSE,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

Hợp đồng mẫu giả định `(tenant_id, source_system, event_id)` là mã sự kiện duy nhất **toàn thời gian**. Nếu nguồn chỉ đảm bảo ID duy nhất trong mỗi batch, phải điều chỉnh khóa theo namespace thật; không thêm `batch_id` chỉ để hợp thức hóa retry trùng lặp.

Các trường `tenant_id`, `source_system`, `event_id` khai báo `NOT NULL` nhưng vẫn có thể chứa chuỗi trắng: cần kiểm tra `BTRIM(...) = ''` trước khi chấp nhận. Một bản ghi sự kiện có `customer_business_id = NULL` không được biến thành `C-UNKNOWN` rồi tham chiếu sai sang dimension.

**Điều kiện lịch sử:** trong cùng `(tenant_id,customer_business_id)`, các khoảng `[valid_from,valid_to)` phải không chồng lấn nếu hệ thống yêu cầu đúng một phiên bản mỗi thời điểm. `CHECK` chỉ kiểm tra từng dòng, **chưa ngăn được chồng lấn giữa hai dòng**; cần ràng buộc/kiểm thử bổ sung và phát hiện `AMBIGUOUS_REFERENCE` khi chạy.

### 7.2. Tại sao không đặt FK trực tiếp lên dữ liệu đến trước?

Nếu thêm ràng buộc ngoại `stg_order_event.customer_business_id → dim_customer_history.customer_business_id` ngay khi sự kiện đến, bản ghi hợp lệ về nghiệp vụ có thể bị từ chối **chỉ vì thứ tự nạp**.

Một số cách dùng FK cần hiểu đúng:

- `FOREIGN KEY` phù hợp khi bảng referenced đã đủ và khóa của bảng cha được quản lý đúng; có thể kiểm tra tại transaction commit nếu constraint `DEFERRABLE`, **không trì hoãn được tới 10 phút hay 2 giờ sau khi transaction đã commit**.
- Trong mô hình SCD2, `customer_business_id` thường **không duy nhất** vì nhiều phiên bản; FK tới business key trực tiếp không thể thay thế điều kiện thời gian hiệu lực.
- `fact_orders.customer_sk` có thể dùng FK tới `dim_customer_history.customer_sk` **sau khi đã resolve**; staging/pending giữ business key khi chưa có surrogate key.
- Tắt FK toàn bộ để “cho dữ liệu vào” mà không có kiểm tra/quality gate tương đương sẽ làm lỗi toàn vẹn liên kết trở nên vô hình.

Giải pháp thường là **tách vùng nhận dữ liệu bất đồng bộ** khỏi **vùng fact đã được cam kết chất lượng**.

## 8. SQL: phân loại tham chiếu theo thời điểm đánh giá

Giả sử tham số `$1` là `batch_id`, `$2` là thời điểm `as_of` **được chốt chung cho một lần đánh giá**. Chỉ xét những sự kiện đã nhận tại hoặc trước mốc đó. Hạn chờ minh họa là **2 giờ từ `first_seen_at`**.

```sql
WITH checked AS (
    SELECT
        o.batch_id,
        o.tenant_id,
        o.source_system,
        o.event_id,
        o.customer_business_id,
        o.order_event_at,
        o.first_seen_at,
        o.first_seen_at + INTERVAL '2 hours' AS deadline_at,
        m.match_count,
        m.only_customer_sk
    FROM stg_order_event AS o
    CROSS JOIN LATERAL (
        SELECT
            COUNT(*) AS match_count,
            MIN(d.customer_sk) AS only_customer_sk
        FROM dim_customer_history AS d
        WHERE d.tenant_id = o.tenant_id
          AND d.customer_business_id = o.customer_business_id
          AND o.order_event_at >= d.valid_from
          AND (
              d.valid_to IS NULL
              OR o.order_event_at < d.valid_to
          )
          AND d.loaded_at <= $2::TIMESTAMPTZ
          AND d.is_inferred IS FALSE
    ) AS m
    WHERE o.batch_id = $1
      AND o.first_seen_at <= $2::TIMESTAMPTZ
),
classified AS (
    SELECT
        *,
        CASE
            WHEN tenant_id IS NULL
              OR BTRIM(tenant_id) = ''
              OR source_system IS NULL
              OR BTRIM(source_system) = ''
              OR event_id IS NULL
              OR BTRIM(event_id) = ''
              OR customer_business_id IS NULL
              OR BTRIM(customer_business_id) = ''
                THEN 'INVALID_KEY'
            WHEN order_event_at IS NULL
                THEN 'INVALID_EVENT_TIME'
            WHEN match_count > 1
                THEN 'AMBIGUOUS_REFERENCE'
            WHEN match_count = 1
                THEN 'RESOLVED'
            WHEN $2::TIMESTAMPTZ < deadline_at
                THEN 'PENDING_REFERENCE'
            ELSE 'EXPIRED_UNRESOLVED'
        END AS reference_status
    FROM checked
)
SELECT
    tenant_id,
    source_system,
    event_id,
    customer_business_id,
    reference_status,
    match_count,
    CASE
        WHEN reference_status = 'RESOLVED'
        THEN only_customer_sk
        ELSE NULL
    END AS resolved_customer_sk,
    first_seen_at,
    deadline_at
FROM classified
ORDER BY tenant_id, source_system, event_id;
```

### 8.1. Vì sao query này không chỉ là một LEFT JOIN?

- `CROSS JOIN LATERAL` với `COUNT(*)` trả về **một kết quả tổng hợp cho mỗi sự kiện**, ngay cả khi không có dimension match; nhờ vậy không làm nhân bản đơn hàng trong kết quả phân loại.
- `match_count > 1` bắt lỗi **chồng lấn phiên bản SCD2**, không chọn một customer SK tùy ý.
- `MIN(customer_sk)` chỉ là cách lấy ID khi **`match_count = 1`**. Với nhiều match, kết quả `MIN` bị bỏ qua; không được dùng nó để giải quyết sự mơ hồ.
- Điều kiện `loaded_at <= as_of` bảo đảm ta không sử dụng dimension **mãi sau mới nạp** khi dựng lại đánh giá ở thời điểm quá khứ. Tuy nhiên, còn phải bảo đảm các bản dimension là **bất biến/có lịch sử**: nếu cập nhật đè, chỉ lọc `loaded_at` không đủ để tái lập snapshot cũ.
- `d.is_inferred IS FALSE`: bài học này chỉ coi tham chiếu được **xác minh thực** là `RESOLVED`. Nếu policy cho phép inferred member, phải báo trạng thái **`PROVISIONAL`** riêng, không gộp vào resolved.
- Nếu dữ liệu đầu vào có timestamp không đáng tin hoặc đơn hàng bị cập nhật ngược thời gian, cần rule xử lý trước. `NULL` ở `order_event_at` không được hiểu là không tồn tại khách hàng.
- Query **không tự chứng minh** `EXPIRED_UNRESOLVED` là khóa sai: nó chỉ cho biết quá hạn chờ. Để có `CONFIRMED_INVALID`, cần một nguồn xác nhận có thẩm quyền.

Trong hệ thống sản xuất, nên lập index phù hợp trên `dim_customer_history(tenant_id, customer_business_id, valid_from)` và các cột lập lịch pending; chọn phạm vi batch/snapshot đã chốt để giới hạn chi phí.

### 8.2. Dữ liệu tham chiếu mới tới có thể thay đổi kết quả

Với `O-101 → C-200`:

```text
order.first_seen_at        10:00
order.order_event_at       09:58
customer.valid_from        09:40
customer.loaded_at         10:12

as_of = 10:05 -> match_count = 0 -> PENDING_REFERENCE
as_of = 10:15 -> match_count = 1 -> RESOLVED
```

Khác biệt giữa hai lần đánh giá là **reference đã được nạp**, không phải có hai khách hàng hoặc dữ liệu order đột nhiên đổi. Nếu `loaded_at=12:30` và deadline 12:00 thì tại 12:05 là `EXPIRED_UNRESOLVED`; lúc 12:35 có thể giải quyết qua replay, **nhưng vi phạm deadline vẫn phải được giữ trong lịch sử**.

## 9. SQL: kiểm tra dimension chồng lấn thời gian

Trước khi resolve một reference lịch sử, kiểm tra có nhiều phiên bản cùng hiệu lực:

```sql
SELECT
    a.tenant_id,
    a.customer_business_id,
    a.customer_sk AS customer_sk_a,
    b.customer_sk AS customer_sk_b,
    a.valid_from AS a_from,
    a.valid_to AS a_to,
    b.valid_from AS b_from,
    b.valid_to AS b_to
FROM dim_customer_history AS a
JOIN dim_customer_history AS b
  ON a.tenant_id = b.tenant_id
 AND a.customer_business_id = b.customer_business_id
 AND a.customer_sk < b.customer_sk
 AND tstzrange(a.valid_from, a.valid_to, '[)')
     && tstzrange(b.valid_from, b.valid_to, '[)')
ORDER BY a.tenant_id, a.customer_business_id;
```

Trong PostgreSQL, `tstzrange(start, NULL, '[)')` biểu diễn khoảng không có cận trên, phù hợp `valid_to IS NULL`. Query tìm cặp phiên bản **chồng lấn khoảng hiệu lực**; không nên tự bỏ cột thời gian rồi chỉ đếm trùng business key, vì một khách hàng có nhiều version SCD2 không nhất thiết sai.

Nếu có hai khoảng chồng lấn cho cùng khách, **không phát hành đơn bị ảnh hưởng** đến một customer version tùy ý. Cần sửa SCD2 hoặc phân giải theo quy tắc có thẩm quyền rồi chạy lại.

## 10. Lưu kết quả đánh giá và hàng đợi pending

Để truy vết, không chỉ lưu dòng đã resolve. Hệ thống nên giữ **audit append-only theo run** và **trạng thái tác nghiệp hiện tại**.

### 10.1. Bảng audit theo từng lần kiểm tra

```sql
CREATE TABLE dq_reference_evaluation (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    checked_at TIMESTAMPTZ NOT NULL,
    rule_version TEXT NOT NULL,
    reference_snapshot_id TEXT NOT NULL,
    reference_status TEXT NOT NULL,
    match_count BIGINT,
    resolved_customer_sk BIGINT,
    deadline_at TIMESTAMPTZ,
    reason_code TEXT,
    PRIMARY KEY (run_id, tenant_id, source_system, event_id),
    CHECK (reference_status IN (
        'RESOLVED', 'INVALID_KEY', 'INVALID_EVENT_TIME',
        'PENDING_REFERENCE', 'EXPIRED_UNRESOLVED',
        'CONFIRMED_INVALID', 'AMBIGUOUS_REFERENCE', 'UNKNOWN_CHECK'
    )),
    CHECK (
        resolved_customer_sk IS NULL
        OR reference_status = 'RESOLVED'
    )
);
```

Mỗi `run_id` phải gắn với một `as_of`, snapshot nguồn, phiên bản dimension, build SQL/Java và policy. **Không cập nhật đè bản ghi audit của run cũ** khi reference đến sau; tạo run mới và lưu quan hệ `supersedes` hoặc `resolved_from_run_id` khi cần.

### 10.2. Hàng đợi pending theo khóa nghiệp vụ bất biến

```sql
CREATE TABLE dq_reference_pending (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    customer_business_id TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    deadline_at TIMESTAMPTZ NOT NULL,
    next_retry_at TIMESTAMPTZ NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    current_state TEXT NOT NULL,
    last_checked_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, source_system, event_id),
    CHECK (deadline_at >= first_seen_at),
    CHECK (attempt_count >= 0)
);
```

**Một event chỉ có một trạng thái pending hiện hành**, nhưng có thể có nhiều lần audit. Khi đến hạn retry:

1. Claim một nhóm event bằng transaction/row lock hoặc queue có visibility timeout.
2. Kiểm tra lại dimension snapshot và thời điểm hiệu lực.
3. Nếu đạt, **phát hành idempotent** và chuyển trạng thái sang resolved trong quy trình có giao dịch/bảo đảm nhất quán.
4. Nếu chưa đạt và chưa hết hạn, cập nhật `next_retry_at` theo chính sách backoff.
5. Nếu hết hạn, ghi trạng thái expired, tạo cảnh báo/quarantine.
6. Khi có reference CDC mới, có thể thức dậy các event chờ cùng `(tenant_id, customer_business_id)`.

Trong PostgreSQL, có thể dùng `SELECT ... FOR UPDATE SKIP LOCKED` khi nhiều worker cùng claim hàng đợi. Đây là cơ chế điều phối tác nghiệp, **không tự bảo đảm exactly-once** khi ghi ra hệ thống ngoài transaction. Phải sử dụng idempotency key, unique constraint ở fact và cơ chế outbox/retry có kiểm soát nếu cần.

## 11. Đo chỉ số chất lượng tham chiếu

### 11.1. Đếm theo trạng thái và nguồn

Giả sử `dq_reference_evaluation` đã lưu đầy đủ kết quả **một run duy nhất** theo đúng mẫu số sự kiện trong batch. Dùng `$1` là `run_id`:

```sql
SELECT
    source_system,
    COUNT(*) AS evaluated_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'RESOLVED'
    ) AS resolved_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'PENDING_REFERENCE'
    ) AS pending_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'EXPIRED_UNRESOLVED'
    ) AS expired_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'AMBIGUOUS_REFERENCE'
    ) AS ambiguous_rows,
    COUNT(*) FILTER (
        WHERE reference_status IN (
            'INVALID_KEY', 'CONFIRMED_INVALID'
        )
    ) AS invalid_reference_rows,
    COUNT(*) FILTER (
        WHERE reference_status = 'UNKNOWN_CHECK'
    ) AS unknown_check_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE reference_status = 'RESOLVED'
        ) / NULLIF(COUNT(*), 0), 4
    ) AS resolved_pct_of_evaluated
FROM dq_reference_evaluation
WHERE run_id = $1
GROUP BY source_system;
```

Nếu run chỉ lưu các dòng **bị lỗi** mà bỏ dòng đã đạt, `resolved_pct` sẽ sai. Trước khi tính tỷ lệ, phải xác minh mọi event được đánh giá **đúng một lần**, đồng nhất phạm vi, trạng thái, run và nguồn; nếu không, đo thêm `evaluation_coverage` so với tập nguồn đầy đủ.

### 11.2. Bộ metric khuyến nghị

| Metric | Mẫu số/ý nghĩa |
|---|---|
| `raw_event_rows` | Tổng sự kiện nguồn trong batch/snapshot đã chốt |
| `invalid_business_key_rows` | Dòng thiếu/sai tenant hoặc mã tham chiếu |
| `eligible_reference_rows` | Dòng có khóa tham chiếu và timestamp đủ điều kiện |
| `resolved_reference_rows` | Số dòng tìm được **đúng một** đối tượng hợp lệ |
| `pending_reference_rows` | Số dòng đang chờ, chưa hết hạn |
| `expired_unresolved_rows` | Số dòng đã vượt hạn chờ |
| `confirmed_invalid_rows` | Số dòng đã được nguồn thẩm quyền xác nhận mã sai |
| `ambiguous_reference_rows` | Số dòng khớp hơn một dimension version |
| `unknown_reference_check_rows` | Thiếu snapshot/checkpoint hoặc lỗi kiểm tra |
| `pending_age_p95_minutes` | p95 thời gian từ `first_seen_at` tới `as_of` đối với pending |
| `reference_resolution_latency_p95` | p95 thời gian chờ cho đến lúc reference được resolve, chỉ trên dòng đã resolve |
| `source_to_fact_key_mismatch` | Khóa nguồn không được xử lý đúng hoặc fact mồ côi/nhân bản |
| `quarantine_rows`, `recovered_after_deadline_rows` | Ảnh hưởng chất lượng và phục hồi SLA |

Tỷ lệ ví dụ:

```text
resolved_pct
    = 100 × resolved_reference_rows / eligible_reference_rows

pending_pct
    = 100 × pending_reference_rows / eligible_reference_rows

expired_unresolved_pct
    = 100 × expired_unresolved_rows / eligible_reference_rows
```

Khi `eligible_reference_rows = 0`, tỷ lệ **NOT_MEASURED/UNKNOWN**. Không coi không có bản ghi là `100% integrity` nếu nguồn đáng lẽ có sự kiện. Mẫu số của các chỉ số có thể khác nhau theo định nghĩa; luôn lưu **tử số, mẫu số, rule version, as_of và nhóm phân tích**, không chỉ phần trăm.

### 11.3. Ví dụ dữ liệu 10.000 dòng

Một batch có **10.000** sự kiện đơn hàng:

| Trạng thái | Số dòng |
|---|---:|
| `INVALID_KEY` | 20 |
| `RESOLVED` | 9.850 |
| `PENDING_REFERENCE` | 100 |
| `EXPIRED_UNRESOLVED` | 25 |
| `AMBIGUOUS_REFERENCE` | 5 |
| **Tổng** | **10.000** |

Số dòng có khóa hợp lệ để đánh giá liên kết là **9.980** (giả định các trường thời gian đều hợp lệ). Do đó:

- `resolved_pct = 9850 / 9980 × 100 ≈ 98,6974%`.
- `pending_pct = 100 / 9980 × 100 ≈ 1,0020%`.
- `expired_unresolved_pct = 25 / 9980 × 100 ≈ 0,2505%`.
- `ambiguous_pct = 5 / 9980 × 100 ≈ 0,0501%`.
- `invalid_key_pct_on_raw = 20 / 10000 × 100 = 0,20%`.

**Không gộp pending vào confirmed invalid** để tăng con số “lỗi”, và không gộp pending vào resolved để làm đẹp số “đạt”. Đây là các trạng thái vận hành khác nhau, có khả năng chuyển đổi theo thời gian.

## 12. Đối soát đầu-cuối sau khi reference đến muộn

Việc giải quyết được customer key chỉ là một bước. Phải bảo đảm sau retry **mỗi sự kiện nguồn được xử lý đúng một lần**, không có doanh thu trùng hay dòng bị mất:

```text
Raw events (khóa unique) ──────► Staging
                                  │
                       ┌──────────┴─────────┐
                       ▼                    ▼
                    RESOLVED          PENDING / QUARANTINE
                       │                    │
                       ▼               tham chiếu đến sau
                     FACT ◄─────────────── replay
                       │
                đối soát khóa + tiền + SLA
```

Nếu `fact_order` dự kiến chứa **một dòng cho mỗi event được chấp nhận**, có thể kiểm tra raw/staging → fact bằng khóa:

```sql
-- fact_order(tenant_id, source_system, event_id,
--            customer_sk, amount_vnd, ...)
SELECT
    o.tenant_id,
    o.source_system,
    o.event_id,
    COUNT(f.event_id) AS fact_occurrences
FROM stg_order_event AS o
LEFT JOIN fact_order AS f
  ON f.tenant_id = o.tenant_id
 AND f.source_system = o.source_system
 AND f.event_id = o.event_id
WHERE o.batch_id = $1
GROUP BY o.tenant_id, o.source_system, o.event_id
HAVING COUNT(f.event_id) <> 1;
```

**Không dùng query này để yêu cầu mọi dòng pending đã có fact:** phải lọc riêng theo tập đã được phép phát hành và so với sổ phân loại accepted/quarantined. Khi có pending, `fact_occurrences=0` có thể là **đúng theo chính sách**. Cần thêm anti-join **fact → nguồn** để bắt fact mồ côi, kiểm tra khóa trùng trong từng bảng và so tổng `amount_vnd` trên cùng tập accepted.

Khi dimension tới sau và chạy lại:

1. Kiểm tra version dimension có đúng thời điểm hiệu lực; không chỉ là bản mới nhất.
2. Upsert fact bằng idempotency key `(tenant_id, source_system, event_id)`.
3. Không cộng doanh thu lần hai chỉ vì retry xử lý lại cùng event.
4. Nếu fact trước đó trỏ inferred/unknown member, cập nhật liên kết theo chính sách restatement, giữ dấu vết trước/sau.
5. Đánh dấu thời điểm resolve và có/không vượt deadline, không sửa ngược lịch sử SLA.

## 13. Java 17+: phân loại tham chiếu theo lịch sử dimension

Ví dụ Java dưới đây không truy cập database; nó nhận các dimension versions **đã được nạp và có thể nhìn thấy tại `asOf`**, rồi áp cùng logic với truy vấn SQL. `Duration.ofHours(2)` là ngưỡng chờ minh họa.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class LateReferenceClassifier {
    public enum State {
        RESOLVED, PENDING_REFERENCE, EXPIRED_UNRESOLVED,
        INVALID_KEY, INVALID_EVENT_TIME, AMBIGUOUS_REFERENCE
    }

    public record OrderRef(
        String tenantId,
        String sourceSystem,
        String eventId,
        String customerBusinessId,
        Instant eventAt,
        Instant firstSeenAt
    ) {}

    public record CustomerVersion(
        long customerSk,
        String tenantId,
        String customerBusinessId,
        Instant validFrom,
        Instant validTo,
        Instant loadedAt,
        boolean inferred
    ) {}

    public record Result(
        State state,
        Long customerSk,
        long matchCount,
        Instant deadlineAt
    ) {}

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    private static boolean validAt(
            CustomerVersion dim, Instant eventAt, Instant asOf) {
        return dim != null
            && !dim.inferred()
            && dim.validFrom() != null
            && dim.loadedAt() != null
            && !dim.validFrom().isAfter(eventAt)
            && (dim.validTo() == null
                || eventAt.isBefore(dim.validTo()))
            && !dim.loadedAt().isAfter(asOf);
    }

    public static Result classify(
            OrderRef order,
            List<CustomerVersion> dimensions,
            Instant asOf,
            Duration waitLimit) {

        Objects.requireNonNull(order);
        Objects.requireNonNull(dimensions);
        Objects.requireNonNull(asOf);
        if (waitLimit == null || waitLimit.isNegative())
            throw new IllegalArgumentException("Invalid waitLimit");

        if (blank(order.tenantId())
                || blank(order.sourceSystem())
                || blank(order.eventId())
                || blank(order.customerBusinessId())) {
            return new Result(State.INVALID_KEY, null, 0, null);
        }
        if (order.eventAt() == null
                || order.firstSeenAt() == null
                || order.firstSeenAt().isAfter(asOf)) {
            return new Result(State.INVALID_EVENT_TIME, null, 0, null);
        }

        Instant deadline = order.firstSeenAt().plus(waitLimit);
        long matches = 0;
        Long sk = null;

        for (CustomerVersion dim : dimensions) {
            if (dim != null
                    && order.tenantId().equals(dim.tenantId())
                    && order.customerBusinessId()
                        .equals(dim.customerBusinessId())
                    && validAt(dim, order.eventAt(), asOf)) {
                matches++;
                sk = dim.customerSk();
            }
        }

        if (matches > 1)
            return new Result(
                State.AMBIGUOUS_REFERENCE, null, matches, deadline
            );
        if (matches == 1)
            return new Result(State.RESOLVED, sk, 1, deadline);

        return new Result(
            asOf.isBefore(deadline)
                ? State.PENDING_REFERENCE
                : State.EXPIRED_UNRESOLVED,
            null, 0, deadline
        );
    }

    public static void main(String[] args) {
        OrderRef order = new OrderRef(
            "T1", "WEB", "E-101", "C-200",
            Instant.parse("2026-12-10T02:58:00Z"),
            Instant.parse("2026-12-10T03:00:00Z")
        );

        CustomerVersion customer = new CustomerVersion(
            2001, "T1", "C-200",
            Instant.parse("2026-12-10T02:40:00Z"),
            null,
            Instant.parse("2026-12-10T03:12:00Z"),
            false
        );

        System.out.println(classify(
            order, List.of(customer),
            Instant.parse("2026-12-10T03:05:00Z"),
            Duration.ofHours(2)
        ).state()); // PENDING_REFERENCE

        System.out.println(classify(
            order, List.of(customer),
            Instant.parse("2026-12-10T03:15:00Z"),
            Duration.ofHours(2)
        ).state()); // RESOLVED
    }
}
```

**Giới hạn:**

- Mã minh họa không tự bảo đảm **snapshot dimension bất biến**, unique customer SK, khoảng SCD2 không chồng lấn và đồng bộ thời gian; những điều kiện đó phải kiểm soát ở lớp dữ liệu.
- Java dùng `String.isBlank()`, trong khi SQL dùng `BTRIM()`; với Unicode/cấu hình khác nhau, cần chuẩn hóa theo **cùng một hợp đồng**, kiểm thử chéo SQL/Java trước khi sử dụng.
- `Result.RESOLVED` chỉ khẳng định **có đúng một reference phù hợp**, chưa chứng minh dữ liệu khách hàng hoặc số tiền đơn hàng **chính xác về mặt nghiệp vụ**.
- Ví dụ không thực hiện transaction, retry queue hoặc công bố fact. Trong production cần các lớp thao tác đó cùng idempotency và audit.
- Nếu reference feed bị lỗi hoặc snapshot chưa sẵn sàng, đừng tự dùng danh sách dimensions rỗng rồi coi mọi order là `PENDING_REFERENCE`. Phải trả trạng thái `UNKNOWN_CHECK` ở lớp điều phối, vì bản kiểm tra chưa đủ chứng cứ.

## 14. Quy trình xử lý sự cố và quality gate

### 14.1. Gate theo mục đích sử dụng

| Consumer | Chính sách minh họa | Quyết định |
|---|---|---|
| Fact phục vụ thanh toán, quyền lợi khách hàng | Mỗi đơn phải có khách hàng xác định, đúng tenant, đúng thời điểm hiệu lực | **BLOCK/quarantine** khi chưa resolve; không dùng unknown member để ra quyết định nhạy cảm. |
| Dashboard phân tích tổng hợp có chấp thuận dữ liệu chưa hoàn chỉnh | Có thể phân loại nhóm `UNKNOWN` và restate sau | **WARN**, công bố số dòng pending, tác động tổng tiền và giới hạn sử dụng. |
| Kho sự kiện raw | Phải bảo toàn payload, khóa vết và timestamp | Cho **lưu raw** nhưng không tuyên bố referential integrity đạt. |
| Backfill lịch sử | Phải dùng dimension snapshot/version phù hợp thời điểm lịch sử | Đánh giá bằng run mode `BACKFILL`, theo dõi SLA riêng. |

Không dùng một “quality score” cao để bù cho lỗi liên kết khách hàng trên giao dịch tài chính. Các ngưỡng và ngoại lệ phải có người phê duyệt và phiên bản.

### 14.2. Runbook khi pending tăng đột ngột

1. **Xác minh phân loại:** lỗi `INVALID_KEY`, `PENDING`, `EXPIRED` hay `AMBIGUOUS`? Chỉ số đang tính trên batch đã đóng và cùng snapshot chưa?
2. **Khoanh nhóm:** phân tích theo tenant, nguồn, mã reference, phiên bản CDC, thời gian nhận, age và lần cập nhật reference gần nhất.
3. **Kiểm tra pipeline tham chiếu:** connector dừng, lag CDC, schema thay đổi, lỗi JOIN mapping, lỗi đồng hồ hoặc chuỗi nạp dữ liệu bị đảo thứ tự.
4. **Đối chiếu nguồn có thẩm quyền:** khóa có tồn tại tại thời điểm nghiệp vụ không; reference feed có đủ manifest/watermark chưa; một nguồn hoàn chỉnh không?
5. **Quyết định theo policy:** chờ có giới hạn, kích hoạt retry, cách ly, hoặc yêu cầu sửa nguồn. Không tự gán surrogate key khác để qua gate.
6. **Sửa/khôi phục:** nạp lại dimension đúng phiên bản, xử lý khoảng hiệu lực, đánh thức pending theo khóa, replay idempotent.
7. **Đối soát:** bảo toàn tập event, kiểm tra fact 1:1 trên tập accepted, không tăng tổng tiền hoặc trùng khóa, xác định tỷ lệ tham chiếu đã được giải quyết.
8. **Theo dõi tái diễn:** alert pending p95, expired count, lag tham chiếu, feed heartbeat, thời gian hồi phục và hiệu quả xử lý nguồn.

Ghi nhận `run_id`, `rule_version`, `reference_snapshot_id`, `as_of`, owner, evidence link, số dòng/khoản tiền ảnh hưởng và thời điểm phục hồi. Khi reference đến muộn, báo kết quả mới nhưng giữ **bản kiểm tra cũ** và **incident đã vi phạm SLA** để phục vụ kiểm toán.

## 15. Bài thực hành có đáp án

Giả sử pipeline nhận **10.000** sự kiện đơn hàng của một batch đã đóng. Có **20** sự kiện thiếu khóa khách hàng. Trong **9.980** sự kiện còn lại, tại thời điểm đánh giá:

| Trạng thái tham chiếu | Số sự kiện |
|---|---:|
| `RESOLVED` | 9.850 |
| `PENDING_REFERENCE` | 100 |
| `EXPIRED_UNRESOLVED` | 25 |
| `AMBIGUOUS_REFERENCE` | 5 |

Hợp đồng dùng khóa ghép `(tenant_id, customer_business_id)`, điều kiện SCD2 tại `order_event_at` và thời gian chờ **2 giờ từ `first_seen_at`**. Một đơn `O-101` được nhận lúc 10:00, customer version có hiệu lực từ 09:40 và được nạp lúc 10:12. Đơn `O-102` được nhận lúc 10:00 nhưng customer tới lúc 12:30. Một đơn khác mang mã `C-900` nhưng thuộc tenant T2; dimension chỉ có `(T1, C-900)`.

**Câu hỏi:**

1. Tính `resolved_pct`, `pending_pct`, `expired_unresolved_pct` trên 9.980 khóa hợp lệ. Vì sao không dùng cả 10.000 làm mẫu số mà không giải thích?
2. Trạng thái của `O-101` lúc 10:05 và 10:15 là gì? Vì sao thay đổi?
3. Trạng thái của `O-102` lúc 12:05, rồi lúc 12:35 sau khi customer đã được nạp là gì? Có được xóa lịch sử vi phạm không?
4. `(T2, C-900)` có được ghép tới `(T1, C-900)` không?
5. Nếu hai bản SCD2 của cùng customer chồng lấn tại thời điểm đơn, có nên chọn surrogate key lớn hơn không?
6. Vì sao không thể tuyên bố một khóa là `CONFIRMED_INVALID` chỉ vì đã qua timeout?
7. Nêu ít nhất sáu trường metadata và ba kiểm tra cần làm khi replay những đơn pending đã resolve.
8. Nếu nghiệp vụ cho phép dùng inferred member, phải kiểm soát những rủi ro gì?

### Đáp án tham khảo

1. `9850/9980 × 100 ≈ 98,6974%` resolved; `100/9980 × 100 ≈ 1,0020%` pending; `25/9980 × 100 ≈ 0,2505%` expired. Ngoài ra có `5/9980 ≈ 0,0501%` ambiguous và 20 dòng `INVALID_KEY` trên 10.000. Các mẫu số biểu diễn **hai câu hỏi khác nhau**: độ đầy đủ/hợp lệ của khóa và khả năng phân giải tham chiếu trong tập đủ điều kiện.
2. Lúc 10:05 chưa có dimension nhìn thấy → **PENDING_REFERENCE**. Lúc 10:15 có đúng một customer version, hiệu lực từ trước lúc đơn phát sinh → **RESOLVED**.
3. Hạn chờ của `O-102` là **12:00**. Lúc 12:05 chưa thấy customer → **EXPIRED_UNRESOLVED**. Lúc 12:35 có thể resolve và replay theo chính sách, nhưng phải **giữ audit và incident** cho vi phạm 12:00.
4. **Không.** `tenant_id` là thành phần khóa. Ghép chéo tenant là lỗi nghiêm trọng về tính chính xác và có thể liên quan bảo mật.
5. **Không.** Hai match là `AMBIGUOUS_REFERENCE`. Phải sửa dữ liệu dimension/version, không chọn `MAX(customer_sk)` để giấu chồng lấn.
6. Timeout chỉ cho biết **không phân giải đúng hạn**. Cần nguồn có thẩm quyền xác nhận khóa không tồn tại/sai miền hoặc bằng chứng snapshot reference hoàn chỉnh để kết luận không hợp lệ.
7. Lưu `run_id`, `rule_id/version`, `tenant_id`, `source_system`, `event_id`, `customer_business_id`, `order_event_at`, `first_seen_at`, `deadline_at`, `as_of`, `reference_snapshot_id`, `customer_sk`, `reason_code`. Khi replay: **kiểm tra duy nhất khóa event, đối soát số dòng accepted/quarantine/fact, so tổng tiền**; thêm điều kiện SCD2 và idempotency.
8. Cần lưu `is_inferred`, business key gốc, người/phạm vi phê duyệt, không dùng trường mô tả chưa xác minh như dữ liệu thật, hoàn thiện phiên bản theo thời điểm hiệu lực và restate fact đúng quy tắc. Không tạo khách hàng tạm cho mã nguồn đã xác nhận sai.

## 16. Ghi nhớ

**Tham chiếu chưa tìm thấy không tự động là tham chiếu sai.** Trong pipeline bất đồng bộ, hãy xác định **khóa ghép, namespace và thời điểm hiệu lực**, giữ sự kiện nguồn an toàn, phân loại **INVALID / PENDING / EXPIRED / RESOLVED / AMBIGUOUS / UNKNOWN**, đặt **hạn chờ có phiên bản**, rồi xử lý bằng retry, quarantine hoặc inferred/unknown member **khi được nghiệp vụ cho phép**. Khi dữ liệu tham chiếu đến sau, phải resolve đúng phiên bản, replay idempotent và đối soát **khóa, số dòng, tiền, trạng thái và SLA**. Mục tiêu không chỉ là làm `JOIN` trả về một dòng, mà là **liên kết đúng đối tượng, đúng thời điểm, không mất hoặc nhân bản dữ liệu và giữ nguyên dấu vết kiểm toán**.
