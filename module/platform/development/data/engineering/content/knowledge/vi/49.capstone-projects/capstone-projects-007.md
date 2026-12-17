# Thiết kế luồng sự kiện có watermark, checkpoint và sink idempotent

## 1. Mục tiêu của bài thực hành tổng hợp

Một luồng dữ liệu chạy được trong vài phút chưa chứng minh rằng nó vận hành đúng. Câu hỏi khó hơn là: sau khi dữ liệu đến muộn, bản tin bị gửi lại và tiến trình chết giữa lúc ghi kết quả, báo cáo có còn đúng không?

Trong bài này, bạn thiết kế luồng ghi nhận thanh toán và tính tổng theo cửa hàng trong cửa sổ 5 phút. Ba cơ chế cần phối hợp với nhau:

- **Watermark** xác định ranh giới xử lý dữ liệu theo thời gian sự kiện và thời điểm có thể chốt cửa sổ.
- **Checkpoint** giúp khôi phục vị trí đọc và trạng thái xử lý sau sự cố.
- **Sink idempotent** bảo đảm ghi lại cùng một sự kiện không làm tăng tổng tiền thêm lần nữa.

Đây là bài capstone của DATA_ENGINEERING: nối thiết kế dữ liệu, thu thập thời gian thực, biến đổi, kiểm tra chất lượng, theo dõi nguồn gốc và vận hành DataOps thành một giao thức có thể kiểm thử.

Sau bài học, bạn cần tạo được:

1. Hợp đồng sự kiện và chính sách dữ liệu trễ.
2. Thiết kế checkpoint, phục hồi và khả năng phát lại dữ liệu.
3. Sink có sổ quyết định và cập nhật tổng trong cùng giao dịch.
4. Bộ kiểm thử lỗi có kết quả mong đợi cụ thể.
5. Runbook và các chỉ số vận hành để biết khi nào có thể tin kết quả.

Các câu lệnh dưới đây là mẫu thiết kế cho môi trường thực hành riêng. Bài học không yêu cầu kết nối hay thay đổi hệ thống thật.

## 2. Bài toán và các bất biến

### 2.1. Phạm vi nghiệp vụ

Nguồn phát các sự kiện `order_paid`. Mỗi sự kiện đại diện cho một khoản thanh toán đã được xác nhận, không phải trạng thái hiện tại của đơn hàng. Yêu cầu đầu ra:

- Tổng tiền và số khoản thanh toán của mỗi cửa hàng.
- Cửa sổ cố định 5 phút, theo UTC.
- Cho phép dữ liệu lệch thứ tự trong giới hạn được quy định.
- Sự kiện đến sau ranh giới cho phép được giữ lại để đối soát, không âm thầm bỏ mất.
- Gửi lại cùng sự kiện không làm thay đổi kết quả nghiệp vụ.
- Khôi phục sau lỗi không cần sửa số liệu thủ công.

Bài này chỉ có tiền VND, số tiền nguyên dương, không gồm hoàn tiền hay cập nhật thanh toán. Nếu bổ sung hoàn tiền, phải thiết kế loại sự kiện và quy tắc kế toán riêng; không sửa ngược một sự kiện bất biến đã được nhận.

### 2.2. Những điều phải luôn đúng

Gọi các điều sau là **bất biến**, không phải chỉ tiêu “cố gắng đạt”:

| Bất biến | Cách kiểm chứng |
|---|---|
| Một định danh sự kiện hợp lệ chỉ có một quyết định nghiệp vụ | Khóa duy nhất của sổ quyết định |
| Một sự kiện được chấp nhận chỉ đóng góp một lần | Tổng được cập nhật chỉ khi chèn quyết định mới thành công |
| Quyết định và đóng góp tiền không tách rời | Cùng giao dịch cơ sở dữ liệu |
| Watermark không lùi | Kiểm tra tiến độ mỗi lần commit |
| Cửa sổ đã chốt không nhận thêm tiền qua luồng trực tiếp | Kiểm tra trạng thái cửa sổ và ranh giới thời gian |
| Sự kiện trễ hoặc sai không biến mất | Kho lưu bản gốc và bản ghi lý do |
| Tái xử lý cùng dữ liệu không đổi kết quả đã commit | Kiểm thử phát lại và so sánh kết quả |

Một pipeline nhanh nhưng vi phạm các bất biến trên chưa hoàn thành bài.

## 3. Hợp đồng dữ liệu và kiến trúc

### 3.1. Envelope của sự kiện

```json
{
  "schema_version": 1,
  "source": "payments",
  "event_id": "e01",
  "event_type": "order_paid",
  "order_id": "o01",
  "shop_id": "A",
  "event_time": "2026-04-10T12:01:00Z",
  "amount_minor": 100000,
  "currency": "VND"
}
```

Trong bài này, `amount_minor` là số nguyên đơn vị đồng vì chỉ dùng VND. Không dùng số thực nhị phân để cộng tiền. Ở hệ thống đa tiền tệ, phải định nghĩa đơn vị nhỏ nhất theo từng loại tiền và đưa tiền tệ vào khóa tổng hợp.

Các thời điểm có ý nghĩa khác nhau:

- `event_time`: thời điểm thanh toán xảy ra ở nguồn.
- `received_at`: thời điểm hệ thống thu thập nhận bản tin, do tầng thu thập gắn thêm.
- `processing_time`: đồng hồ của tiến trình lúc thực hiện phép tính.

Cửa sổ nghiệp vụ dựa trên `event_time`, không dựa trên hai thời điểm còn lại. Metadata nguồn còn cần topic, partition và offset, hoặc một vị trí đọc tương đương để truy vết và phát lại.

Khóa chống trùng là `(source, event_id)`. Nguồn phải giữ khóa này ổn định khi gửi lại. Không sinh UUID mới ở consumer cho mỗi lần nhận. `order_id` cũng không thay thế được `event_id` nếu một đơn có thể có nhiều giao dịch thanh toán.

### 3.2. Kiến trúc tham chiếu

```mermaid
flowchart LR
    A[Nguồn sự kiện] --> B[Broker có khả năng replay]
    B --> C[Thu thập và kiểm tra envelope]
    C --> D[Kho bản gốc bất biến]
    C --> E[Micro-batch processor]
    E --> F[Sink giao dịch]
    F --> G[Sổ quyết định sự kiện]
    F --> H[Tổng theo cửa sổ]
    F --> I[Tiến độ watermark và commit]
    E --> J[Checkpoint bền vững]
    C --> K[Quarantine]
    G --> L[Đối soát dữ liệu trễ]
    H --> M[Kiểm thử dbt và lớp phục vụ]
```

Kho bản gốc phục vụ đối soát và tái xử lý; checkpoint không thay thế nó. Quarantine lưu bản tin không đủ điều kiện xử lý. Sổ quyết định lưu những sự kiện nhận diện được và quyết định `ACCEPTED` hoặc `LATE`.

Thiết kế tham chiếu đặt **watermark đã commit, sổ quyết định và tổng tiền trong cùng cơ sở dữ liệu giao dịch**. Checkpoint của engine chịu trách nhiệm khôi phục việc đọc và thông tin thực thi. Cách phân chia này làm rõ điểm commit nghiệp vụ, tránh giả định rằng checkpoint và cơ sở dữ liệu tự nhiên có một giao dịch chung.

## 4. Quy định watermark trước khi viết code

### 4.1. Công thức và quy ước biên

Độ trễ cho phép của bài là 10 phút. Với batch thứ `k`:

```text
M_after = max(M_before, event_time lớn nhất hợp lệ trong batch)
W_after = max(W_before, M_after - 10 phút)
```

Khi chưa có sự kiện hợp lệ, watermark chưa được thiết lập. Không tùy tiện dùng thời gian hiện tại làm giá trị khởi đầu.

Một cửa sổ là khoảng nửa mở:

```text
[window_start, window_start + 5 phút)
```

Ví dụ, sự kiện đúng `12:05:00Z` thuộc cửa sổ `[12:05, 12:10)`, không thuộc cửa sổ `[12:00, 12:05)`.

Bài này dùng giao thức tham chiếu sau:

1. Nạp `W_before` đã commit trước batch.
2. Kiểm tra sự kiện và chống trùng.
3. Với sự kiện mới hợp lệ: nếu `event_time <= W_before`, quyết định là `LATE`; ngược lại là `ACCEPTED`.
4. Chỉ sự kiện `ACCEPTED` mới đóng góp vào tổng.
5. Sau khi xét cả batch, tính `W_after`.
6. Chốt các cửa sổ có `window_end <= W_after`.
7. Commit quyết định, tổng và tiến độ cùng nhau.

Như vậy, một sự kiện không bị loại chỉ vì trong cùng batch có một bản tin mới hơn đẩy watermark tiến lên. Không cập nhật watermark sau từng dòng rồi làm kết quả phụ thuộc vào thứ tự duyệt dòng.

Đây là quy tắc được chọn cho bài thực hành, **không phải khẳng định rằng mọi streaming engine áp dụng đúng cùng quy tắc**. Khi dùng watermark gốc của một engine, bạn phải đối chiếu ngữ nghĩa toán tử, chế độ output và thời điểm watermark có hiệu lực. Không gắn bộ kết quả của giao thức này vào một triển khai khác mà chưa kiểm thử.

### 4.2. Watermark không phải lời hứa của nguồn

Watermark là chính sách về mức chờ, không chứng minh mọi sự kiện cũ đã đến. Nó cũng không phải:

- Giờ hiện tại trừ 10 phút.
- Độ trễ đọc broker.
- Offset đã commit.
- TTL của tất cả khóa chống trùng.
- Chứng nhận đầu ra không thể sai vì dữ liệu nguồn.

Nếu nguồn ngừng gửi, `M` có thể đứng yên và cửa sổ chưa được chốt. Không thêm một sự kiện thanh toán giả để kéo watermark. Nếu sản phẩm cần báo cáo khi nguồn im lặng, hãy tách quy tắc đóng theo đồng hồ, heartbeat hoặc chế độ hữu hạn thành một thiết kế được kiểm thử riêng.

### 4.3. Ngăn timestamp tương lai phá trạng thái

Một sự kiện sai giờ ở năm sau có thể đẩy watermark lên quá xa, khiến dữ liệu đúng sau đó bị xem là trễ. Trước khi dùng timestamp để cập nhật `M`, cần:

- Parse được múi giờ và chuẩn hóa về UTC.
- Kiểm tra schema, loại sự kiện, tiền tệ, số tiền và định danh.
- Kiểm tra timestamp không vượt `received_at + 2 phút` trong bài này.
- Đưa bản tin vi phạm vào quarantine; nó không được góp vào `M`.

Ngưỡng 2 phút là giả định của bài, không phải chuẩn chung. So với `received_at` bất biến đã lưu, không so với đồng hồ tại thời điểm replay; nếu không, cùng bản tin có thể đổi từ sai thành đúng sau vài ngày.

## 5. Dữ liệu thực hành và kết quả tự đối chiếu

### 5.1. Đề bài

Tất cả bản tin dưới đây thuộc nguồn `payments`, cửa hàng `A`, VND và ngày `2026-04-10`, UTC. Những trường còn lại tuân theo schema ở phần 3. Mỗi mã mới có một `order_id` tương ứng. Hai lần xuất hiện của `e02` là cùng một payload nghiệp vụ.

| Batch | received_at | event_id | event_time | amount_minor |
|---|---|---|---|---:|
| B1 | 12:03:30 | e01 | 12:01:00 | 100000 |
| B1 | 12:03:30 | e02 | 12:03:00 | 50000 |
| B2 | 12:13:00 | e03 | 12:12:00 | 20000 |
| B2 | 12:13:00 | e02 | 12:03:00 | 50000 |
| B2 | 12:13:00 | e04 | 12:04:00 | 30000 |
| B3 | 12:19:00 | e05 | 12:18:00 | 40000 |
| B3 | 12:19:00 | e06 | 12:01:30 | 25000 |
| B3 | 12:19:00 | e07 | 12:07:00 | 60000 |
| B4 | 12:26:00 | e08 | 12:25:00 | 70000 |

Khởi đầu không có watermark, sổ quyết định hay kết quả. Xử lý đúng các ranh giới batch đã cho, không tự chia lại batch.

Hãy tính:

1. `M_after` và `W_after` của từng batch.
2. Sự kiện nào là bản trùng, sự kiện nào trễ.
3. Tổng tiền, số sự kiện và trạng thái chốt của từng cửa sổ sau B4.
4. Điều gì xảy ra nếu B2 được phát lại sau khi sink đã commit nhưng checkpoint chưa ghi xong?

### 5.2. Tự đối chiếu

| Batch | W_before | M_after | W_after | Quyết định đáng chú ý |
|---|---|---|---|---|
| B1 | Chưa có | 12:03 | 11:53 | e01, e02 được nhận |
| B2 | 11:53 | 12:12 | 12:02 | e02 trùng; e04 được nhận |
| B3 | 12:02 | 12:18 | 12:08 | e06 trễ; e07 được nhận |
| B4 | 12:08 | 12:25 | 12:15 | e08 được nhận |

`e04` xảy ra lúc 12:04, cũ hơn sự kiện 12:12 trong cùng B2, nhưng vẫn lớn hơn `W_before = 11:53`. Nó được nhận đúng theo giao thức đã chọn.

`e06` đến trong B3 với thời gian 12:01:30, không lớn hơn `W_before = 12:02`, nên được lưu với quyết định `LATE`, không cộng vào báo cáo trực tiếp.

Kết quả sau B4:

| Cửa sổ UTC | Tổng VND | Số sự kiện | Trạng thái |
|---|---:|---:|---|
| [12:00, 12:05) | 180000 | 3 | Đã chốt |
| [12:05, 12:10) | 60000 | 1 | Đã chốt |
| [12:10, 12:15) | 20000 | 1 | Đã chốt |
| [12:15, 12:20) | 40000 | 1 | Chưa chốt |
| [12:25, 12:30) | 70000 | 1 | Chưa chốt |

Không bắt buộc tạo một dòng tổng bằng 0 cho cửa sổ không có sự kiện. Nếu cần chuỗi thời gian liên tục, hãy bổ sung calendar spine ở lớp phục vụ, không giả tạo sự kiện nguồn.

Kiểm tra tổng quát:

- Có 9 lần nhận, 8 định danh sự kiện khác nhau.
- Có 1 lần nhận trùng, 7 sự kiện được chấp nhận và 1 sự kiện trễ.
- Tổng được chấp nhận là **370000 VND**.
- Tổng đã chốt là **260000 VND**.
- Tổng còn mở là **110000 VND**.
- Khoản trễ cần đối soát là **25000 VND**, chưa nằm trong 370000 VND.

Nếu replay B2, `e02`, `e03` và `e04` đã có quyết định. Sink không cộng lại và không phân loại lại chúng bằng watermark mới hơn.

## 6. Thiết kế sink idempotent

### 6.1. Vì sao “upsert” chưa đủ?

Lệnh dạng sau không idempotent:

```sql
UPDATE window_totals
SET total_minor = total_minor + :amount_minor
WHERE shop_id = :shop_id AND window_start = :window_start;
```

Chạy lại hai lần thì tiền tăng hai lần. Ngay cả `INSERT ... ON CONFLICT DO UPDATE` cũng có lỗi tương tự nếu nhánh update cứ cộng thêm.

Có hai cách phổ biến:

- Ghi **sự kiện mới duy nhất**, rồi chỉ cộng phần vừa được ghi lần đầu.
- Ghi **snapshot có phiên bản** và chỉ thay thế khi phiên bản mới hơn.

Bài này chọn cách thứ nhất cho sink nghiệp vụ. Nếu xuất snapshot từ sink sang nơi khác, dùng cách thứ hai để tránh snapshot cũ ghi đè snapshot mới.

### 6.2. Các bảng tối thiểu

DDL minh họa theo PostgreSQL; có thể thích nghi với cơ sở dữ liệu giao dịch khác, nhưng phải giữ nguyên bảo đảm về khóa và transaction.

```sql
CREATE TABLE pipeline_progress (
    pipeline_id text PRIMARY KEY,
    max_event_time timestamptz,
    watermark timestamptz,
    config_version text NOT NULL
);

CREATE TABLE event_decisions (
    pipeline_id text NOT NULL,
    source text NOT NULL,
    event_id text NOT NULL,
    payload_hash text NOT NULL,
    shop_id text NOT NULL,
    event_time timestamptz NOT NULL,
    window_start timestamptz NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    decision text NOT NULL CHECK (decision IN ('ACCEPTED', 'LATE')),
    first_received_at timestamptz NOT NULL,
    PRIMARY KEY (pipeline_id, source, event_id)
);

CREATE TABLE window_totals (
    pipeline_id text NOT NULL,
    shop_id text NOT NULL,
    window_start timestamptz NOT NULL,
    total_minor bigint NOT NULL,
    event_count bigint NOT NULL,
    revision bigint NOT NULL,
    is_final boolean NOT NULL DEFAULT false,
    PRIMARY KEY (pipeline_id, shop_id, window_start)
);

CREATE TABLE committed_batches (
    pipeline_id text NOT NULL,
    run_epoch text NOT NULL,
    batch_id bigint NOT NULL,
    input_fingerprint text NOT NULL,
    watermark_after timestamptz,
    committed_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (pipeline_id, run_epoch, batch_id)
);
```

Bảng quarantine và kho bản gốc cần lưu vị trí nguồn, nội dung gốc, lý do và thời điểm thu thập. Bản tin thiếu `event_id` không thể dùng khóa nghiệp vụ, nên dùng vị trí nguồn như `(topic, partition, offset)` làm định danh kỹ thuật để lưu lỗi.

`payload_hash` được tính từ payload nghiệp vụ đã chuẩn hóa, không gồm offset hay `received_at`. Cần quy định cách chuẩn hóa số, thời gian và thứ tự trường trước khi băm.

Nếu cùng `(source, event_id)` nhưng hash khác nhau, đó là **xung đột định danh**, không phải bản trùng bình thường. Không âm thầm giữ bản đầu rồi tuyên bố dữ liệu sạch. Thiết kế baseline dừng batch, ghi cảnh báo kỹ thuật và yêu cầu xử lý nguồn; log lỗi phải sống được dù transaction nghiệp vụ rollback.

### 6.3. Giao thức commit tham chiếu

Mã giả sau mô tả thứ tự xử lý, không phải API của một engine cụ thể:

```text
process_batch(batch, identity):
    validate_envelopes_and_archive_raw(batch)
    require_quarantine_is_durable_for_invalid_records()

    BEGIN TRANSACTION

    progress = lock_pipeline_progress(pipeline_id)
    # Khóa được giữ đến COMMIT hoặc ROLLBACK.

    if committed_batches contains identity:
        assert stored_fingerprint == fingerprint(batch)
        COMMIT
        return

    W_before = progress.watermark
    M_after = progress.max_event_time

    for event in valid_events(batch):
        existing = find_decision(pipeline_id, event.source, event.event_id)

        if existing exists:
            assert existing.payload_hash == business_hash(event)
            continue

        decision = LATE if W_before exists and event.event_time <= W_before
                   else ACCEPTED

        insert_event_decision(event, decision)

        if decision == ACCEPTED:
            assert target_window_is_not_final(event)
            atomically_add_amount_and_count(event)

        M_after = max_defined(M_after, event.event_time)

    W_after = max_defined(W_before, M_after - 10 minutes)
    finalize_windows_with_end_at_or_before(W_after)
    save_progress(M_after, W_after)
    insert_committed_batch(identity, fingerprint(batch), W_after)

    COMMIT
    acknowledge_success_to_engine()
```

Các điểm không được lược bỏ:

- `pipeline_progress` phải được tạo có kiểm soát trước, rồi khóa trong transaction, chẳng hạn bằng `SELECT ... FOR UPDATE`.
- Baseline chỉ cho một batch commit tại một thời điểm trong cùng pipeline. Khóa tiến độ giúp các consumer không cùng đọc watermark cũ rồi ghi chồng.
- Chèn quyết định và cập nhật tổng ở **cùng transaction, cùng ranh giới commit**.
- Chỉ trả thành công cho engine sau khi commit được xác nhận.
- Nếu lỗi hoặc không rõ commit đã thành công chưa, retry với cùng định danh; không tự giả định rollback.
- Lỗi phải được ném lại cho engine, không bắt lỗi rồi trả thành công.
- Việc lưu bản gốc hoặc quarantine ở hệ thống khác cũng cần khóa ổn định và cơ chế retry. Không đánh dấu batch hoàn thành khi bản tin lỗi chưa được lưu bền vững.

Khóa toàn pipeline là lựa chọn đơn giản để chứng minh đúng, không phải thiết kế throughput cao nhất. Khi chia shard, cần giữ nguyên chống trùng theo khóa, thứ tự commit liên quan và cơ chế phối hợp watermark; không chỉ bỏ khóa để tăng tốc.

### 6.4. Cập nhật tổng nguyên tử

Một mẫu upsert cho **một sự kiện vừa chèn mới với quyết định ACCEPTED**:

```sql
INSERT INTO window_totals AS w
    (pipeline_id, shop_id, window_start,
     total_minor, event_count, revision, is_final)
VALUES
    (:pipeline_id, :shop_id, :window_start,
     :amount_minor, 1, 1, false)
ON CONFLICT (pipeline_id, shop_id, window_start)
DO UPDATE SET
    total_minor = w.total_minor + EXCLUDED.total_minor,
    event_count = w.event_count + 1,
    revision = w.revision + 1
WHERE NOT w.is_final
RETURNING total_minor, event_count, revision;
```

Phải kiểm tra có đúng một dòng trả về. Nếu không có vì cửa sổ đã chốt, rollback và báo vi phạm bất biến, không coi đó là sự kiện đã được xử lý thành công.

Khi chuyển `is_final` từ false sang true, tăng `revision` trong cùng transaction. Nếu xuất snapshot, khóa đầu ra là `(pipeline_id, shop_id, window_start)`; đích chỉ nhận bản có revision lớn hơn. Hai payload khác nhau với cùng revision là lỗi, không được tùy ý chọn một.

Không dùng `batch_id` đơn lẻ làm khóa chống trùng sự kiện. Batch có thể thay đổi khi phát lại, đổi checkpoint hoặc thay nguồn đọc.

## 7. Checkpoint, vị trí nguồn và phục hồi

### 7.1. Checkpoint lưu gì?

Tùy engine và truy vấn, checkpoint có thể lưu:

- Vị trí đọc nguồn và tiến độ micro-batch.
- Metadata truy vấn và các commit của engine.
- Trạng thái toán tử stateful, chẳng hạn watermark, dedup hoặc aggregate nếu engine quản lý chúng.

Trong giao thức tham chiếu này, cơ sở dữ liệu giữ trạng thái nghiệp vụ có thẩm quyền. Một bản sao `W` trong bộ nhớ hoặc checkpoint không được ghi đè watermark đã commit trong sink bằng giá trị cũ hơn.

Checkpoint cần được đặt ở nơi bền vững với quyền truy cập phù hợp. Không để checkpoint quan trọng trên đĩa tạm của container. Mỗi truy vấn độc lập có đường dẫn checkpoint riêng. Không khởi chạy hai truy vấn đồng thời cùng sở hữu một checkpoint.

### 7.2. Tình huống chết giữa sink và checkpoint

| Điểm chết | Trạng thái sink | Hành vi khi khôi phục |
|---|---|---|
| Trước transaction | Chưa đổi | Đọc lại và xử lý bình thường |
| Sau chèn quyết định, trước commit | Transaction rollback | Xử lý lại; không có tiền cộng dở dang |
| Commit thành công nhưng client mất phản hồi | Có thể đã đổi | Tra manifest hoặc replay idempotent; không đoán |
| Sau sink commit, trước checkpoint | Sink đã đổi, nguồn có thể đọc lại | Manifest và sổ quyết định ngăn cộng lại |
| Sau checkpoint thành công | Cả hai đã tiến | Tiếp tục từ vị trí phục hồi của engine |

Không cần một transaction phân tán giữa engine và sink nếu cho phép nguồn được đọc lại và sink xử lý replay đúng. Tuy nhiên, điều này không tự bảo đảm nguồn chưa từng mất bản tin hay dữ liệu nguồn đúng nghiệp vụ.

### 7.3. Khi mất checkpoint

Không xóa checkpoint để “chạy lại từ đầu cho sạch”. Trước tiên cần xác định:

1. Phạm vi dữ liệu nguồn còn có thể đọc lại, kể cả retention của broker.
2. Trạng thái sink và watermark đã commit.
3. Định danh pipeline, cấu hình và `run_epoch` của lần chạy mới.
4. Vị trí bắt đầu replay đủ để không bỏ qua dữ liệu.
5. Cách đối soát kết quả trước khi mở lại lớp phục vụ.

`run_epoch` tách manifest của các thế hệ chạy. Sổ quyết định sự kiện vẫn cần được giữ giữa các thế hệ nếu dùng cùng sink nghiệp vụ; đổi epoch không cho phép tính lại một sự kiện đã nhận.

Với bản tin chưa từng thấy nhưng xuất hiện trong replay, quyết định phải dựa trên tiến độ có thẩm quyền đã commit. Nó có thể trở thành `LATE`; đây không phải cách tái dựng đầy đủ lịch sử theo event time. Muốn tính lại chính sách mới hoặc sửa lịch sử, hãy dùng luồng backfill riêng ở phần 10.

Thay đổi schema trạng thái, khóa tổng hợp, độ dài cửa sổ hoặc chính sách watermark có thể cần migration hay truy vấn mới. Không mặc định mọi checkpoint cũ đều tương thích với code mới.

## 8. Triển khai bằng Spark và đối soát bằng dbt

### 8.1. Hai lựa chọn, không trộn ngữ nghĩa

**Lựa chọn A: Spark dùng để đọc và chia micro-batch.** Hàm `foreachBatch` gọi writer triển khai giao thức transaction ở phần 6. Writer phải thực sự ghi toàn bộ batch, đợi commit và ném lỗi khi thất bại. Không thu toàn bộ luồng lớn về driver bằng `collect()` chỉ vì dữ liệu mẫu nhỏ.

Nếu writer phân phối ghi song song, transaction toàn batch ở một connection không còn tự nhiên tồn tại. Cần thiết kế staging, commit coordinator và giao thức tổng hợp riêng; bài baseline chưa giả định cơ chế đó đã có.

**Lựa chọn B: engine quản lý watermark và aggregate.** Có thể khai báo `withWatermark`, cửa sổ event time và trạng thái trong Spark. Khi đó:

- Kiểm thử lại quy tắc nhận dữ liệu trễ và đóng cửa sổ theo đúng truy vấn.
- Chọn output mode phù hợp với kết quả cập nhật hoặc đã hoàn tất.
- Không giả định engine tự tạo một luồng phụ chứa toàn bộ bản tin bị loại.
- Giữ bản gốc để có thể đo và đối soát dữ liệu trễ.
- Sink vẫn phải hỗ trợ replay của `foreachBatch` hoặc giao thức ghi tương đương.
- Nếu ghi snapshot aggregate, không cộng lại snapshot như thể nó là delta.

Không vừa để engine loại sự kiện trễ, vừa kỳ vọng writer còn thấy tất cả sự kiện để áp dụng quy tắc tham chiếu. Hãy chọn một nơi sở hữu chính sách và tài liệu hóa nó.

### 8.2. Kiểm tra chất lượng sau sink

dbt phù hợp để kiểm tra các bảng đã ghi bền vững và xây lớp phục vụ. Nó không thay thế transaction hay cơ chế khôi phục của streaming engine.

Các kiểm tra nên gồm:

- Not-null và unique cho khóa của sổ quyết định, tổng và manifest.
- Giá trị hợp lệ cho `decision`, số tiền, tiền tệ và schema.
- Tổng tiền và số sự kiện khớp giữa ledger được chấp nhận và bảng aggregate.
- Không có sự kiện được chấp nhận nhưng thiếu cửa sổ tương ứng.
- Freshness, số bản tin quarantine và tỷ lệ trễ theo nguồn.

Ví dụ truy vấn đối soát, chạy trên một ảnh chụp nhất quán hoặc khi pipeline đã tạm dừng để tránh đọc hai thời điểm commit khác nhau:

```sql
WITH expected AS (
    SELECT pipeline_id, shop_id, window_start,
           SUM(amount_minor) AS expected_total,
           COUNT(*) AS expected_count
    FROM event_decisions
    WHERE decision = 'ACCEPTED'
    GROUP BY pipeline_id, shop_id, window_start
)
SELECT
    COALESCE(e.pipeline_id, a.pipeline_id) AS pipeline_id,
    COALESCE(e.shop_id, a.shop_id) AS shop_id,
    COALESCE(e.window_start, a.window_start) AS window_start
FROM expected e
FULL OUTER JOIN window_totals a
  ON a.pipeline_id = e.pipeline_id
 AND a.shop_id = e.shop_id
 AND a.window_start = e.window_start
WHERE e.expected_total IS DISTINCT FROM a.total_minor
   OR e.expected_count IS DISTINCT FROM a.event_count;
```

Kết quả mong đợi là **0 dòng**. Đây là kiểm tra tính nhất quán nội bộ, chưa phải bằng chứng đối soát với toàn bộ hệ thống thanh toán nguồn. Cần thêm đối chiếu phạm vi nguồn nếu muốn chứng minh tính đầy đủ.

## 9. Bộ thử lỗi bắt buộc

Không chỉ thử “chạy thành công”. Hãy chủ động tạo lỗi trong môi trường cách ly.

| Ca thử | Thao tác | Kết quả phải chứng minh |
|---|---|---|
| Happy path | Nạp B1 đến B4 | Đúng bảng kết quả phần 5 |
| Replay toàn bộ | Nạp lại 9 lần nhận | Tổng vẫn 370000, accepted vẫn 7 |
| Trùng trong cùng batch | Thêm một bản e01 giống hệt | Chỉ một đóng góp của e01 |
| Xung đột định danh | Gửi e01 với số tiền khác | Batch lỗi theo chính sách; không cộng thêm |
| Lệch thứ tự | Giữ e04 sau e03 trong B2 | e04 vẫn được nhận |
| Biên watermark | Event mới có time bằng W_before | Quyết định LATE |
| Biên cửa sổ | Event tại đúng 12:05 | Thuộc [12:05, 12:10) |
| Timestamp tương lai | Event vượt received_at hơn 2 phút | Quarantine, không kéo M hoặc W |
| Lỗi trước commit | Dừng sau insert ledger, trước commit | Ledger và aggregate cùng rollback |
| Lỗi sau commit | Dừng trước khi engine hoàn tất checkpoint | Replay không cộng tiền lại |
| Sink tạm ngừng | Làm writer thất bại | Batch không bị báo thành công |
| Nguồn im lặng | Không gửi thêm sự kiện | Không tự tuyên bố mọi cửa sổ đã chốt |
| Hai writer | Cho hai batch tranh cùng tiến độ | Khóa và commit giữ được bất biến |
| Snapshot cũ | Gửi revision thấp hơn đến đích phụ | Không ghi đè kết quả mới |

Mỗi ca cần lưu: dữ liệu vào, cấu hình, checkpoint/epoch sử dụng, điểm chèn lỗi, log commit, truy vấn kiểm tra và kết luận. “Không thấy exception” không phải bằng chứng tổng tiền đúng.

Để kiểm thử biên, dùng các fixture riêng khởi đầu từ trạng thái đã mô tả, không trộn vào bộ B1–B4 rồi so với tổng cũ. Kiểm thử lại cùng cấu hình nhiều lần và bảo đảm kết quả không phụ thuộc thứ tự đọc partition trong batch.

## 10. Dữ liệu trễ và backfill

Dữ liệu trễ vẫn là dữ liệu nghiệp vụ có thể cần xử lý. Với `e06`, bài baseline giữ nguyên báo cáo trực tiếp và tạo đầu vào đối soát 25000 VND.

Một quy trình sửa lịch sử an toàn:

1. Chọn phạm vi ngày, cửa hàng và tập bản gốc cần tái xử lý.
2. Gắn mã backfill và phiên bản chính sách rõ ràng.
3. Dùng bảng hoặc namespace riêng, không cộng thẳng vào tổng trực tiếp.
4. Tính lại từ các sự kiện nghiệp vụ duy nhất, áp dụng quy tắc chất lượng.
5. So sánh với bản đang phục vụ, giải thích chênh lệch và kiểm tra nguồn.
6. Chuyển phiên bản phục vụ theo cơ chế có thể rollback.

Nếu chỉ bổ sung `e06` vào cửa sổ đầu tiên thì tổng cửa sổ đó có thể thành 205000 VND, nhưng đó là **kết quả đã hiệu chỉnh theo chính sách khác**, không còn là kết quả trực tiếp 180000 VND của bài.

Không xóa ledger để ép nhận lại dữ liệu. Không tăng độ trễ watermark rồi giả định các bản tin đã bị loại trước đây sẽ tự xuất hiện trở lại.

### Giữ khóa chống trùng bao lâu?

TTL ngắn hơn khoảng replay có thể khiến bản tin cũ bị tính lại. Thời gian giữ ledger phải tính đến:

- Retention của nguồn và kho bản gốc.
- Khoảng phát lại sau sự cố dài nhất.
- Cách đổi checkpoint, đổi epoch và backfill.
- Yêu cầu đối soát nghiệp vụ.

Nếu xóa khóa sau 24 giờ nhưng cho phép replay 7 ngày, bạn chưa chứng minh được idempotency trong khoảng đó. Có thể dùng kho khóa dài hạn hoặc phân tách các thế hệ dữ liệu, nhưng cần chứng minh lại tính đúng, không suy luận từ watermark.

## 11. Vận hành và tiêu chí nghiệm thu

### 11.1. Chỉ số cần theo dõi

| Nhóm | Ví dụ chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Nguồn | Lag theo partition, tuổi bản tin chưa đọc | Có đang tụt lại so với nguồn không? |
| Event time | M, W, phân bố received_at trừ event_time | Dữ liệu đến trễ hơn bình thường không? |
| Chất lượng | Quarantine, xung đột ID, tỷ lệ LATE | Nguồn có đổi schema hoặc sai đồng hồ không? |
| Trạng thái | Số cửa sổ mở, kích thước ledger, thời gian giữ khóa | Trạng thái có tăng ngoài dự kiến không? |
| Commit | Thời gian transaction, retry, lỗi checkpoint | Nút thắt ở đọc, xử lý hay ghi? |
| Kết quả | Chênh lệch ledger/aggregate, tuổi cửa sổ chưa chốt | Có thể tin báo cáo đang phục vụ không? |

Tỷ lệ trễ nên tính trên sự kiện mới nhận diện được, không để lượng replay trùng làm méo mẫu số. Với timestamp tương lai, theo dõi riêng thay vì trộn chung vào độ trễ âm.

Không đặt ngưỡng cảnh báo chỉ từ vài dòng mẫu. Dùng SLO nghiệp vụ và phân bố quan sát ở tải đại diện.

### 11.2. Runbook tối thiểu

Khi tổng sai hoặc pipeline không tiến:

1. Ghi lại pipeline ID, phiên bản cấu hình, epoch và phạm vi ảnh hưởng.
2. Kiểm tra nguồn còn dữ liệu replay, checkpoint còn đọc được và sink đang ở commit nào.
3. So sánh watermark có thẩm quyền với trạng thái engine, không tự đặt lại watermark.
4. Kiểm tra xung đột ID, quarantine và transaction rollback trước khi sửa code.
5. Chạy truy vấn đối soát trên phạm vi nhất quán.
6. Khôi phục bằng checkpoint hợp lệ hoặc kế hoạch replay đã được kiểm thử.
7. Chỉ mở lại đầu ra khi bất biến được xác nhận.

Log nên có batch ID, phạm vi vị trí nguồn, fingerprint, watermark trước/sau, số accepted/late/duplicate và kết quả commit. Tránh ghi dữ liệu thanh toán nhạy cảm không cần thiết; dùng định danh kỹ thuật và kiểm soát quyền truy cập.

### 11.3. Điều kiện hoàn thành capstone

- [ ] Hợp đồng sự kiện xác định rõ ID ổn định, tiền tệ và múi giờ.
- [ ] Công thức watermark, quy tắc bằng biên và cửa sổ nửa mở được ghi rõ.
- [ ] Timestamp không hợp lệ không tác động watermark.
- [ ] Kết quả B1–B4 khớp, kể cả tổng đã chốt và còn mở.
- [ ] Replay không đổi số tiền hoặc số sự kiện nghiệp vụ.
- [ ] Quyết định, aggregate và tiến độ commit có ranh giới transaction rõ ràng.
- [ ] Checkpoint lưu bền vững và có hướng dẫn khôi phục khi mất.
- [ ] Ca chết sau sink commit nhưng trước checkpoint đã được thử.
- [ ] Có kho dữ liệu trễ, quarantine và kế hoạch backfill riêng.
- [ ] Có kiểm tra chất lượng, đối soát, chỉ số và runbook.

## 12. Kết luận

Watermark trả lời “chờ dữ liệu cũ đến mức nào”. Checkpoint trả lời “khôi phục việc thực thi từ đâu”. Sink idempotent trả lời “ghi lại có làm thay đổi kết quả thêm lần nữa không”.

Ba cơ chế này không thay thế nhau. Một luồng đáng tin cậy cần chính sách thời gian rõ ràng, định danh sự kiện ổn định, trạng thái được commit nhất quán, dữ liệu có thể phát lại và bằng chứng kiểm thử qua các điểm chết. Đó mới là kết quả cần đạt của bài thực hành, không chỉ là một job chạy màu xanh.
