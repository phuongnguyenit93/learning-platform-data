# Hiểu at most once, at least once và phạm vi bảo đảm exactly once

Một consumer nhận sự kiện, cập nhật bảng tồn kho rồi bị dừng trước khi lưu tiến độ. Khi khởi động lại, nó có thể nhận cùng sự kiện thêm lần nữa. Nếu đổi thứ tự để lưu tiến độ trước, tiến trình lại có thể bị dừng khi chưa cập nhật bảng và bỏ qua sự kiện đó mãi mãi.

Ba thuật ngữ at most once, at least once và exactly once mô tả cách hệ thống ứng xử với những khoảng lỗi như vậy. Muốn dùng đúng, phải xác định bảo đảm áp dụng từ đâu đến đâu và đối với tác dụng nào. Một broker, một bộ xử lý và một hệ đích có thể có những bảo đảm khác nhau trong cùng pipeline.

Sau bài học, bạn có thể:

- Phân biệt khả năng mất, phát lại và lặp tác dụng.
- Phân tích crash giữa ghi kết quả, commit và lưu tiến độ.
- Giải thích exactly once theo kết quả quan sát được trong một phạm vi xác định.
- Chọn transaction, idempotency key hoặc commit protocol phù hợp.
- Nhận diện giới hạn của producer idempotence, Kafka transaction và checkpoint Spark.
- Kiểm thử bảo đảm bằng sự cố có chủ đích và đối soát.

## 1. Phải nói rõ “một lần” của đối tượng nào

Một sự kiện có thể trải qua:

```text
Ứng dụng tạo sự kiện
    → broker nhận và lưu
    → consumer đọc
    → handler tính toán
    → sink commit kết quả
    → người đọc nhìn thấy kết quả
```

Mỗi mũi tên là một ranh giới có thể lỗi. Một khẳng định về publish vào broker chưa nói gì về việc ghi ra kho dữ liệu hoặc gọi API.

Cần phân biệt bốn đối tượng:

| Đối tượng | Ví dụ |
|---|---|
| Sự kiện nghiệp vụ | Một thay đổi tồn kho có event_id=e1 |
| Bản ghi vận chuyển | Một record ở topic/partition/offset cụ thể |
| Lần thực thi | Một lần handler hoặc task chạy |
| Tác dụng đã công nhận | Một phép trừ tồn kho, một hàng công bố, một request được hệ ngoài thực hiện |

Cùng sự kiện nghiệp vụ có thể được publisher gửi thành hai record khác nhau. Cùng record có thể được consumer đọc và xử lý nhiều lần khi phục hồi. Những hiện tượng đó cần cơ chế khác nhau.

Trước khi dùng một nhãn bảo đảm, hãy hoàn thành câu:

> Với các đầu vào đã được chấp nhận tại ..., pipeline bảo đảm ... ở ..., trong các loại lỗi ... và những điều kiện lưu giữ/phục hồi ...

Câu này buộc kiến trúc nêu rõ nơi bắt đầu, nơi kết thúc và giới hạn. “Hệ thống có exactly once” mà không có phạm vi chưa đủ để đánh giá.

## 2. Ba mức bảo đảm

Bảng sau xét mỗi đầu vào logic đã được chấp nhận trong phạm vi đang mô tả:

| Mức | Ý nghĩa chính | Khả năng mất do khoảng lỗi xử lý | Khả năng lặp |
|---|---|---|---|
| At most once | Được giao/áp dụng không quá một lần theo ranh giới đã chọn | Có thể | Không phát lại trong cơ chế đó |
| At least once | Có cơ chế tiếp tục để đầu vào được giao/áp dụng ít nhất một lần khi điều kiện phục hồi còn đáp ứng | Không chủ động bỏ đầu vào chưa hoàn tất | Có thể giao hoặc thực thi lại |
| Exactly once | Tác dụng được công nhận tương đương mỗi đầu vào hợp lệ tham gia đúng một lần | Phải ngăn mất trong mô hình lỗi hỗ trợ | Có thể chạy lại vật lý, nhưng không nhân tác dụng được công nhận |

Bảo đảm phải nêu đang nói về delivery hay processing/effect. Không dùng bảng này để suy rằng một cơ chế ở tầng vận chuyển tự bảo đảm tác dụng ở hệ đích.

### At most once

Ưu tiên không phát lại trong phạm vi đang xét, chấp nhận khả năng có đầu vào không tạo được kết quả. Ví dụ consumer lưu tiến độ rồi mới xử lý, không có một nguồn replay khác bù lại.

At most once không sửa những sự kiện nghiệp vụ đã bị producer tạo hai lần với hai danh tính khác nhau. Đó là vấn đề ở ngoài cơ chế đang xét.

### At least once

Hệ thống có thể thử lại khi chưa chắc kết quả đã hoàn tất. Điều này giảm nguy cơ bỏ mất đầu vào nhưng tạo khả năng lặp thực thi.

“At least” không có nghĩa bất kể điều gì cũng sẽ đến được. Cần dữ liệu còn trong retention, checkpoint còn dùng được, lỗi cuối cùng được xử lý và hệ thống có thể hoạt động trở lại. Dừng retry vĩnh viễn, bỏ lỗi hoặc để log hết hạn có thể phá các giả định đó.

### Exactly once

Không cần mọi instruction hoặc handler chỉ chạy vật lý một lần. Hệ thống có thể tính lại sau lỗi nhưng chỉ công bố một kết quả hợp lệ cho cùng đầu vào trong phạm vi bảo đảm.

Một phép lọc có chủ đích có thể tạo 0 hàng; một phép tách có thể tạo nhiều hàng. Exactly once không đồng nghĩa mỗi message phải tạo đúng một hàng. Nó yêu cầu đầu vào không bị bỏ mất hoặc tính tác dụng hai lần ngoài hợp đồng của phép biến đổi.

Exactly once cũng không có nghĩa dữ liệu luôn đúng nghiệp vụ. Một công thức sai có thể được áp dụng đúng một lần.

## 3. Tình huống tồn kho để phân tích khoảng lỗi

Giả sử tồn kho SKU A ban đầu bằng 100. Nguồn đã chấp nhận ba sự kiện hợp lệ, mỗi sự kiện có danh tính ổn định:

| Event ID | SKU | delta |
|---|---|---:|
| e1 | A | -3 |
| e2 | A | +2 |
| e3 | A | -4 |

Mỗi delta cần tác động một lần vào một bảng projection hiện tại:

```text
100 - 3 + 2 - 4 = 95
```

Tình huống chỉ minh họa phép cộng delta. Nó không đưa ra quy tắc đặt hàng hoặc kiểm soát tồn kho âm cho một hệ nghiệp vụ thực.

Nếu e1 bị bỏ, kết quả là:

```text
100 + 2 - 4 = 98
```

Nếu e1 bị cộng tác dụng hai lần:

```text
100 - 3 - 3 + 2 - 4 = 92
```

Cả ba số 95, 98 và 92 đều có thể nằm trong miền hợp lệ của cột integer. Kiểm tra kiểu hoặc không null sẽ không phát hiện mất/lặp tác dụng.

Ví dụ dùng ba event trong một phạm vi nguồn có thể replay. Để bắt đầu tính lại từ đầu, cần trạng thái nền 100 cùng tập event tương ứng; không lấy state hiện tại rồi cộng lại mọi delta như một lần dựng độc lập.

## 4. Commit tiến độ trước hay sau kết quả?

Gọi:

- `O`: kết quả/tác dụng ở sink đã commit.
- `P`: tiến độ đã commit để lần phục hồi bỏ qua đầu vào đó.

### Lưu tiến độ trước kết quả

```text
Đọc e1
    → commit P
    → CRASH
    → chưa có O
```

Khi phục hồi, consumer bắt đầu sau e1. Không có tác dụng trừ 3 ở sink. Với e2/e3 vẫn xử lý bình thường, tồn kho thành 98.

Đây là khoảng mất thường gặp trong cách xử lý at most once. Việc broker còn lưu record không tự giúp nếu logic phục hồi chỉ dựa vào tiến độ đã lưu và không có quy trình bù.

### Ghi kết quả trước tiến độ

```text
Đọc e1
    → commit O: tồn kho còn 97
    → CRASH
    → P chưa tiến
```

Consumer đọc lại e1. Nếu sink chỉ chạy `quantity = quantity - 3` thêm lần nữa, tác dụng bị lặp. Sau e2/e3, tồn kho thành 92.

Đây là khoảng replay của at least once khi output và progress chưa được phối hợp để ngăn nhân tác dụng.

### Bảng phân tích

| Thiết kế | Điểm lỗi | Phục hồi thông thường | Rủi ro |
|---|---|---|---|
| P rồi O | Sau P, trước O | Bỏ qua đầu vào đã đánh dấu | Mất tác dụng |
| O rồi P | Sau O, trước P | Đọc/xử lý lại | Lặp tác dụng |
| O và P cùng giao dịch phù hợp | Trước commit | Không công nhận cả hai | Replay từ state cũ |
| O và P cùng giao dịch phù hợp | Sau commit | Công nhận cả hai | Không có khoảng tách O/P ở phạm vi đó |
| O lũy đẳng, P sau O | Sau O, trước P | Đọc lại, sink nhận ra đã áp dụng | Tác dụng không tăng thêm nếu cơ chế lũy đẳng đúng |

Nếu O nằm ở một database còn P ở broker, hai lệnh commit liên tiếp không tự thành một transaction. Đổi thứ tự chỉ chuyển loại khoảng lỗi, không xóa nó.

### Timeout có thể là kết quả chưa rõ

Client gửi commit rồi mất kết nối trước khi nhận phản hồi. Nó có thể không biết server đã commit hay chưa. Không suy rằng timeout đồng nghĩa rollback.

Thiết kế cần khả năng hỏi lại bằng danh tính ổn định hoặc retry an toàn. Nếu mỗi lần retry lại sinh event ID mới, hệ đích không còn căn cứ để biết đó là cùng một yêu cầu.

## 5. Hai cách thường dùng để ngăn mất và lặp tác dụng

### Gắn output với tiến độ bằng giao dịch

Khi output và progress nằm trong cùng hệ thống có transaction thích hợp, có thể commit chúng cùng nhau. Phục hồi sẽ dựa vào cặp state–progress đã công nhận.

Với stream có state, phần cần gắn có thể gồm input position, state nội bộ và output. Chỉ checkpoint offset mà không có state phù hợp có thể làm tổng hợp sai khi restart.

### Dùng delivery có replay và sink lũy đẳng

At least once delivery có thể đi cùng một sink nhận lại cùng đầu vào mà không nhân tác dụng. Một cách là lưu biên nhận event và thay đổi trạng thái trong cùng transaction ở sink.

Đối với ví dụ:

```text
BEGIN
    ghi biên nhận (projection_id, event_id)
    nếu event mới:
        cộng delta vào tồn kho
    nếu event đã có:
        kiểm tra payload trùng khớp, không cộng lại
COMMIT
sau đó mới xác nhận tiến độ nguồn
```

Nếu sink commit nhưng ack nguồn chưa xong, e1 được gửi lại. Biên nhận ngăn delta bị cộng thêm. Nếu transaction sink chưa commit, cả biên nhận lẫn thay đổi đều không được công nhận, nên retry vẫn có thể áp dụng.

Đây là bảo đảm về tác dụng ở sink trong phạm vi danh tính và giao dịch đã thiết kế. Không cần gọi transport là exactly once để mô tả chính xác kết quả này.

## 6. Idempotency key phải nhận diện đúng yêu cầu

Một khóa ổn định có thể là:

- Event ID do nguồn sinh và giữ nguyên qua retry.
- Định danh transaction nguồn cùng thứ tự event trong transaction.
- Vị trí record cùng identity của stream/epoch nếu hợp đồng dùng record vận chuyển làm đơn vị.
- Batch ID ổn định cùng tập input đã chốt trong một commit protocol.

Một số lựa chọn sai:

| Cách tạo khóa | Vấn đề |
|---|---|
| UUID mới trong mỗi lần handler chạy | Retry bị coi là yêu cầu mới |
| Chỉ dùng SKU hoặc order ID | Gộp nhiều sự kiện hợp lệ của cùng thực thể |
| Chỉ dùng timestamp làm tròn | Hai event khác nhau có thể trùng |
| Chỉ dùng payload hash | Hai event hợp lệ cùng nội dung có thể bị gộp |
| Chỉ dùng offset, bỏ topic/partition/epoch | Có thể va chạm phạm vi |
| Đổi namespace tùy mỗi lần restart | Biên nhận cũ không được dùng khi retry |

Trong tình huống, e1 và e3 đều tác động SKU A nhưng là hai sự kiện khác nhau. Không dùng `sku=A` làm khóa khử lặp.

Cùng event ID nhưng payload khác không phải bản sao an toàn. Phải báo xung đột để đối soát thay vì âm thầm lấy bản đầu hoặc bản cuối.

Một ID nghiệp vụ cũng khác Kafka record position. Nếu producer gửi cùng nghiệp vụ thành hai record khác offset, khử lặp theo offset vẫn giữ cả hai. Muốn ngăn lặp nghiệp vụ cần event ID/hợp đồng ở cấp đó.

## 7. Ví dụ sink có biên nhận trong PostgreSQL

Ví dụ dùng một projection tồn kho riêng, không có tác dụng ngoài database. Mỗi event hợp lệ cần cộng delta một lần. Ledger biên nhận và bảng trạng thái phải nằm trong cùng transaction.

```sql
CREATE TABLE inventory_balance (
    projection_id text NOT NULL,
    sku           text NOT NULL,
    quantity      bigint NOT NULL,
    PRIMARY KEY (projection_id, sku)
);

CREATE TABLE inventory_event_receipt (
    projection_id text NOT NULL,
    event_id      text NOT NULL,
    sku           text NOT NULL,
    delta         bigint NOT NULL,
    PRIMARY KEY (projection_id, event_id)
);

INSERT INTO inventory_balance (projection_id, sku, quantity)
VALUES ('inventory-v1', 'A', 100);
```

Hàm áp dụng:

```sql
CREATE FUNCTION apply_inventory_event(
    p_projection_id text,
    p_event_id text,
    p_sku text,
    p_delta bigint
) RETURNS text
LANGUAGE plpgsql
AS $$
DECLARE
    v_inserted_event text;
    v_recorded_sku text;
    v_recorded_delta bigint;
BEGIN
    IF p_projection_id IS NULL OR p_projection_id = ''
       OR p_event_id IS NULL OR p_event_id = ''
       OR p_sku IS NULL OR p_sku = ''
       OR p_delta IS NULL
    THEN
        RAISE EXCEPTION 'INVALID_EVENT';
    END IF;

    INSERT INTO inventory_event_receipt (
        projection_id, event_id, sku, delta
    )
    VALUES (
        p_projection_id, p_event_id, p_sku, p_delta
    )
    ON CONFLICT (projection_id, event_id) DO NOTHING
    RETURNING event_id INTO v_inserted_event;

    IF v_inserted_event IS NULL THEN
        SELECT sku, delta
        INTO v_recorded_sku, v_recorded_delta
        FROM inventory_event_receipt
        WHERE projection_id = p_projection_id
          AND event_id = p_event_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'RECEIPT_NOT_VISIBLE_RETRY_TRANSACTION';
        END IF;

        IF v_recorded_sku IS DISTINCT FROM p_sku
           OR v_recorded_delta IS DISTINCT FROM p_delta
        THEN
            RAISE EXCEPTION 'EVENT_ID_PAYLOAD_CONFLICT';
        END IF;

        RETURN 'ALREADY_APPLIED';
    END IF;

    UPDATE inventory_balance
    SET quantity = quantity + p_delta
    WHERE projection_id = p_projection_id
      AND sku = p_sku;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'UNKNOWN_PROJECTION_OR_SKU';
    END IF;

    RETURN 'APPLIED';
END;
$$;
```

Ví dụ gọi từng event trong transaction riêng:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT apply_inventory_event('inventory-v1', 'e1', 'A', -3);
COMMIT;

-- Mô phỏng mất ack sau commit e1: nguồn gửi lại e1.
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT apply_inventory_event('inventory-v1', 'e1', 'A', -3);
COMMIT;

BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT apply_inventory_event('inventory-v1', 'e2', 'A', 2);
COMMIT;

BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT apply_inventory_event('inventory-v1', 'e3', 'A', -4);
COMMIT;

SELECT quantity
FROM inventory_balance
WHERE projection_id = 'inventory-v1' AND sku = 'A';

SELECT COUNT(*) AS receipts
FROM inventory_event_receipt
WHERE projection_id = 'inventory-v1';
```

Kỳ vọng là quantity 95 và ba biên nhận. Lần gọi e1 thứ hai trả `ALREADY_APPLIED`. Không cộng lại delta.

Khóa duy nhất chặn việc hai worker cùng công nhận một event mới. `ON CONFLICT DO NOTHING` cần được kết hợp với việc kiểm tra payload đã ghi và transaction, không chỉ dùng để nuốt mọi lỗi. [PostgreSQL: INSERT và ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)

Nếu cập nhật tồn kho lỗi, exception làm transaction thất bại; không được commit riêng biên nhận rồi retry phần cập nhật sau. Tính nguyên tử của transaction là điều nối hai bước này. [PostgreSQL: Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html)

### Giới hạn của ví dụ

- Cùng event ID khác SKU/delta bị chặn, không coi là bản sao.
- Projection mới phải có state nền riêng. Không đổi projection ID mỗi lần retry trên cùng state để vượt biên nhận.
- Khởi tạo số dư 100 chỉ làm một lần cho dataset thử; không reset bảng đang xử lý để mô phỏng retry.
- Ledger biên nhận phải được giữ đủ lâu so với mọi cửa sổ replay được hỗ trợ.
- Lỗi serialization, deadlock hoặc kết quả commit chưa rõ cần được driver xử lý theo quy trình retry cả transaction với cùng identity.
- Không có email, HTTP request hoặc ghi sang database khác trong transaction này.
- Phép cộng delta của ví dụ không chứng minh thứ tự áp dụng đúng cho một bài toán update/delete phụ thuộc thứ tự.

Với hệ thật, cân nhắc dung lượng ledger, partitioning, quyền ghi và backup/khôi phục đồng bộ với state. Nếu khôi phục state ở ngày hôm qua nhưng ledger ở hôm nay, replay có thể bị chặn dù tác dụng tương ứng chưa có trong state vừa khôi phục.

## 8. Lũy đẳng không đồng nghĩa mọi replay đều an toàn

Một phép đặt `quantity=97` có thể lũy đẳng khi chạy lặp cùng giá trị. Nhưng nếu event cũ đặt 97 tới sau event mới đặt 99, nó vẫn làm state lùi.

Do đó cần tách:

```text
Chống lặp cùng event
    ≠
Ngăn event cũ ghi đè event mới
    ≠
Bảo toàn transaction hoặc thứ tự nghiệp vụ
```

Một sink hiện trạng có thể cần version nguồn theo khóa và tombstone cho delete. Không dùng thời gian nhận làm version mới nhất chỉ vì nó dễ lấy.

Cũng có những thao tác lũy đẳng ở một phần nhưng không ở phần khác. Upsert một hàng không tạo bản sao, nhưng trigger, bộ đếm audit, cột thời gian hoặc một API gọi kèm có thể tạo tác dụng mới mỗi lần.

Không kết luận toàn handler lũy đẳng chỉ từ việc câu lệnh chính là `UPSERT`.

### Dedup có thời hạn

Nếu hệ thống giữ event ID trong 24 giờ, event cũ hơn 24 giờ được replay có thể bị áp dụng lại. Bảo đảm khi đó có cửa sổ, không phải vô hạn.

Cần phối hợp retention của nguồn, ledger, checkpoint, snapshot và chính sách backfill. Khi muốn dựng lại lịch sử nhiều tháng, dùng một projection/generation độc lập và state nền thích hợp thay vì xóa bừa ledger rồi replay vào state hiện tại.

### Cùng identity, cùng nội dung

Nếu e1 từng là delta -3 nhưng lần nhận sau là -5, không nên trả thành công như một bản sao. Đó có thể là lỗi producer, đổi logic mapping hoặc một correction chưa có hợp đồng.

Correction cần identity/phiên bản và quy tắc nghiệp vụ riêng. Không tái sử dụng idempotency key để biểu diễn một yêu cầu đã thay đổi mà vẫn mong hệ thống tự đoán.

## 9. Kafka: producer idempotence bảo vệ đoạn nào?

Producer idempotence giúp broker nhận diện retry của producer theo giao thức, tránh thêm bản sao do những lần gửi lại đó. Nó không tự khử mọi lần ứng dụng chủ động gọi send cho cùng nghiệp vụ, không bao trùm một database ngoài Kafka.

Các cấu hình liên quan phải phù hợp; không coi một cờ đơn lẻ là toàn bộ giao thức. Tài liệu producer mô tả điều kiện của `enable.idempotence` và phân biệt nó với `transactional.id`. [Apache Kafka: Producer configs](https://kafka.apache.org/44/configuration/producer-configs/)

Một chuỗi bảo đảm có thể là:

```text
Ứng dụng gọi send hai lần cho cùng nghiệp vụ, hai record mới
    → idempotent producer không tự suy ra đó là một event

Producer retry một lần gửi chưa nhận rõ ack theo giao thức
    → cơ chế idempotence có thể ngăn bản sao ở log trong phạm vi hỗ trợ
```

Ngoài chống lặp, cấu hình durability và replication vẫn quan trọng. Không suy rằng dedup đồng nghĩa dữ liệu tồn tại vĩnh viễn trước mọi dạng hỏng cụm hoặc mất toàn bộ storage.

## 10. Kafka transaction và phạm vi Kafka → Kafka

Một pipeline đọc Kafka, biến đổi rồi ghi Kafka có thể gắn output và offsets consumer vào cùng transaction Kafka. Consumer downstream cần chế độ đọc phù hợp để không sử dụng output của transaction chưa được công nhận.

Mã giả:

```text
records = consumer.poll()
producer.beginTransaction()

try:
    outputs = transform(records)
    producer.send(outputs)
    producer.sendOffsetsToTransaction(next_offsets, group_metadata)
    producer.commitTransaction()
catch abortable_error:
    producer.abortTransaction()
    reset_consumer_position_for_reprocessing()
```

Đây là mô tả cơ chế, chưa phải implementation đầy đủ. Cần xử lý ownership/rebalance, fencing, lỗi producer và vị trí consumer sau abort. Một lệnh abort không tự làm mọi biến ứng dụng quay về trạng thái cũ. [Apache Kafka: Message delivery semantics and transactions](https://kafka.apache.org/44/design/design/)

Cấu hình `isolation.level=read_committed` giúp consumer không đọc transactional record đã abort; non-transactional record vẫn được trả theo semantics của cấu hình. Nó không tự khử bản sao nghiệp vụ hoặc transaction ở database ngoài Kafka. [Apache Kafka: Consumer isolation level](https://kafka.apache.org/44/configuration/consumer-configs/)

Phạm vi cần ghi rõ:

| Thành phần | Nằm trong transaction Kafka này? |
|---|---|
| Các record output gửi bằng transactional producer | Có, theo transaction đã thiết lập |
| Consumer offsets gửi qua API giao dịch phù hợp | Có |
| Một biến dict/cache chỉ ở RAM của ứng dụng | Không tự được checkpoint |
| UPDATE tới PostgreSQL qua kết nối độc lập | Không |
| HTTP request, email hoặc thao tác trên dịch vụ khác | Không |
| Mọi record do producer khác gửi độc lập | Không tự tham gia |

Nếu transform gọi một API rồi transaction Kafka abort, API có thể đã thực hiện tác dụng. Khi replay, API bị gọi lại. Không mở rộng bảo đảm Kafka → Kafka thành một cam kết cho API đó.

Reader `read_committed` cũng không tạo một snapshot nguyên tử tùy ý cho mọi truy vấn nhiều hệ thống. Nó là quy tắc nhìn thấy record theo transaction Kafka, với phạm vi và ordering của broker.

## 11. Spark checkpoint và sink thực tế

Checkpoint giúp engine phục hồi tiến độ và state được hỗ trợ. Để output có bảo đảm phù hợp, nguồn cần replay được và sink phải phối hợp với cơ chế commit/retry.

Tài liệu Structured Streaming nêu `foreachBatch` mặc định cung cấp at-least-once write; batch ID có thể được dùng để khử lặp output khi xây sink phù hợp. Checkpoint không tự biến mọi đoạn mã tùy ý trong callback thành exactly once. [Spark Structured Streaming: ForeachBatch](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html#using-foreach-and-foreachbatch)

Ví dụ sai về khoảng lỗi:

```text
foreachBatch:
    ghi database A thành công
    CRASH
    chưa ghi database B / chưa hoàn tất batch

retry batch:
    database A bị ghi lần nữa
```

Nếu A chỉ tăng một bộ đếm, kết quả có thể sai. Nếu A có ledger theo query-generation/batch ID và transaction đúng, có thể nhận ra phần đã commit.

Khóa batch cần có namespace của query/generation. Không giả định batch ID là duy nhất toàn hệ thống hoặc giữ nguyên ý nghĩa khi xóa checkpoint, tạo query mới hay đổi tập đầu vào.

Ghi nhiều sink trong cùng callback cũng không tự tạo transaction chung. Có thể mỗi sink lũy đẳng riêng nhưng người đọc vẫn thấy A đã mới trong khi B chưa cập nhật. Exactly-once effect ở từng sink và tính nguyên tử giữa nhiều sink là hai thuộc tính khác nhau.

Các sink file/table có commit protocol riêng. File tạm có thể tồn tại sau lỗi nhưng chưa thuộc snapshot/manifest công bố. Đối soát cần đọc tập đã công nhận theo protocol thay vì mọi file nhìn thấy trong thư mục.

## 12. Tác dụng ngoài hệ thống cần một hợp đồng riêng

Giả sử handler gọi một API để tạo phiếu vận chuyển. API thực hiện thành công nhưng phản hồi bị mất. Handler gặp timeout.

Nếu gọi lại mà API tạo phiếu mới mỗi lần, có thể tạo hai phiếu. Nếu bỏ qua retry, có thể mất yêu cầu trong trường hợp API chưa thực hiện. Chỉ từ timeout, caller không xác định được kết quả thực tế.

Một API có thể hỗ trợ:

- Idempotency key ổn định.
- Lưu kết quả theo key và trả lại cùng kết quả khi retry.
- Từ chối cùng key nhưng payload khác.
- Endpoint tra cứu trạng thái yêu cầu.
- Cửa sổ giữ key được công bố.
- Quy tắc xử lý khi hai request cùng key đến đồng thời.

Gửi một header tên “Idempotency-Key” không tự tạo tính lũy đẳng nếu phía server không triển khai semantics đó. Caller cũng không được sinh key mới sau mỗi timeout.

Nếu API không có dedup, transaction hoặc cách tra cứu đủ tin cậy, cần mô tả kết quả chưa rõ và quy trình đối soát/bù. Không tuyên bố Kafka transaction đã bao trùm thao tác ấy.

### Transactional outbox giải quyết khoảng nào?

Ứng dụng có thể commit thay đổi nghiệp vụ và một bản ghi outbox trong cùng database transaction. Publisher/CDC sau đó đưa outbox ra broker.

```text
Database transaction:
    thay đổi nghiệp vụ + ghi ý định phát sự kiện
        ↓
Publisher có thể thử lại
        ↓
Broker / consumer
```

Outbox tránh việc nghiệp vụ đã commit nhưng ý định phát sự kiện chưa được lưu. Publisher vẫn có thể gửi lại; downstream vẫn cần identity và xử lý phù hợp.

Nếu consumer phải cập nhật database rồi phát tiếp một yêu cầu, có thể dùng inbox/receipt cho đầu vào và outbox cho ý định đầu ra trong cùng transaction. Tác dụng trên API ngoài vẫn phụ thuộc hợp đồng của API và cách publisher retry.

Outbox không phải bằng chứng một email chỉ được người dùng nhận một lần. Nó là một thành phần nối các ranh giới bền vững trong kiến trúc.

## 13. Xử lý song song: không để checkpoint vượt khoảng trống

Trong một partition, giả sử đã đọc các record tại offset 100, 101, 102:

```text
100: còn đang xử lý
101: đã xong
102: đã xong
```

Nếu commit vị trí đọc tiếp là 103, crash có thể làm record 100 bị bỏ dù chưa hoàn tất.

Tiến độ an toàn phải phản ánh phần đầu liên tục đã hoàn tất trong phạm vi nguồn, không chỉ offset lớn nhất của một task đã xong. Khi dùng Kafka, committed offset biểu diễn vị trí tiếp tục đọc; quy tắc phối hợp completion phải được xử lý khi chạy bất đồng bộ.

Đối với nhiều partition, mỗi partition có tiến độ riêng. Không dùng một số max toàn cục để biểu diễn rằng mọi partition đã hoàn tất tương ứng.

### Consumer cũ vẫn chạy sau khi mất quyền sở hữu

Một worker có thể xử lý chậm, mất lease hoặc bị rebalance, nhưng tác vụ cũ chưa dừng ngay. Worker mới bắt đầu xử lý lại cùng dữ liệu.

Cần cơ chế ownership/fencing hoặc sink transaction/dedup phù hợp để worker cũ không công bố kết quả lỗi thời. Việc thread vẫn còn chạy không có nghĩa nó còn được quyền ghi.

Ledger duy nhất giúp ngăn cộng cùng delta hai lần trong ví dụ. Nhưng nếu hai event khác nhau mang after-image cũ/mới và worker cũ ghi sau, vẫn cần version/order guard để tránh state lùi.

### Micro-batch không xóa khoảng lỗi

Một batch có 1.000 hàng có thể được ghi một phần trước crash. Nếu batch ID chỉ được đánh dấu trước khi ghi đủ, có thể mất phần còn lại. Nếu đánh dấu sau nhưng sink không chống lặp phần đã ghi, retry có thể nhân bản phần đầu.

Một commit protocol cần xác định đơn vị công bố và trạng thái hoàn tất. Có thể dùng transaction toàn batch, staging rồi publish hoặc ledger chi tiết theo event; lựa chọn phụ thuộc khả năng sink và yêu cầu.

## 14. Các bảo đảm khác không nên gộp vào exactly once

### Ordering

Mỗi event chỉ có tác dụng một lần không tự bảo đảm event cũ/mới được áp dụng theo đúng thứ tự nghiệp vụ. Các phép cộng delta có thể giao hoán trong ví dụ, nhưng update trạng thái, delete và thay đổi khóa thường cần quy tắc thứ tự.

### Durability

Chống lặp không thay thế bản sao bền vững, retention và kế hoạch khôi phục khi mất storage. Giới hạn lỗi được hỗ trợ phải được mô tả, không coi mọi bảo đảm tồn tại ngoài mô hình vận hành của nền tảng.

### Tính nguyên tử giữa nhiều output

Hai sink đều chống lặp không có nghĩa người đọc luôn nhìn thấy chúng cập nhật cùng lúc. Muốn có publication chung, cần cơ chế phối hợp/transaction hoặc sản phẩm dữ liệu chấp nhận nhất quán theo thời gian.

### Tính đầy đủ và dữ liệu đến muộn

Engine có thể xử lý nhất quán những đầu vào được nhận theo hợp đồng nhưng loại sự kiện quá muộn theo watermark hoặc không đọc dữ liệu đã hết retention.

Exactly once không tự chứng minh mọi sự kiện nghiệp vụ từng tồn tại đã được đưa vào báo cáo. Cần quy định accepted input, xử lý late event, lỗi schema và replay/backfill.

### Tính đúng và tính tái hiện

Nếu transform gọi thời gian hiện tại, random hoặc một API trả dữ liệu thay đổi, replay có thể tạo output khác. Transaction có thể chỉ công nhận một kết quả, nhưng việc dựng lại độc lập chưa chắc tái hiện cùng kết quả.

Nếu cần tái hiện, lưu/version hóa input phụ và logic cần thiết, hoặc dùng phép biến đổi xác định trong phạm vi yêu cầu. Không suy từ exactly-once effect sang tính xác định của mọi tính toán.

### Nhiều lỗi logic có thể che nhau

Một event bị bỏ và một event khác bị lặp có thể bù số tổng. Do đó, tổng cuối đúng chưa đủ chứng minh bảo đảm. Cần đối chiếu danh tính, payload và tác dụng của từng event hoặc đơn vị commit.

## 15. Lựa chọn mức bảo đảm từ nhu cầu thực tế

| Nhu cầu | Hướng thiết kế có thể phù hợp | Điều cần chấp nhận/kiểm tra |
|---|---|---|
| Telemetry cho phép thiếu một số mẫu, ưu tiên đơn giản/độ trễ | At most once ở phạm vi đã chọn | Mất mẫu nằm trong hợp đồng, không dùng cho nhiệm vụ cần đầy đủ |
| Thu thập dữ liệu có thể replay | At least once + kiểm soát khóa/commit sink | Retention, identity, xung đột và phục hồi |
| Biến đổi Kafka → Kafka với phạm vi giao dịch phù hợp | Transaction cùng offsets và output | Isolation, ownership, lỗi/abort và phần ngoài Kafka |
| Cộng delta vào database | Receipt + thay đổi trong cùng transaction, ack sau commit | Ledger bền, payload đúng, concurrency và replay window |
| Ghi bảng/file phân tích | Sink commit protocol, snapshot/manifest và checkpoint phù hợp | Không đọc artifact dở; batch identity và phục hồi |
| Gọi API tạo tác dụng | Idempotency/tra cứu trạng thái của API, outbox và đối soát khi cần | Cửa sổ dedup, timeout chưa rõ và phạm vi dịch vụ ngoài |

Đây là các hướng kiến trúc, không phải nhãn gắn cố định cho một sản phẩm. Cùng Kafka hoặc Spark có thể nằm trong nhiều cấu hình bảo đảm khác nhau.

At least once với tác dụng lũy đẳng có thể đáp ứng yêu cầu “không mất, không cộng lặp ở bảng này” rất tốt. Cần mô tả đúng phạm vi đã đạt, không phải đổi tên transport để tạo cảm giác bảo đảm mạnh hơn.

Một cơ chế mạnh thường cần metadata, transaction, lưu state và thời gian phục hồi phù hợp. Chọn theo yêu cầu cụ thể và đo chi phí, thay vì loại bỏ bảo đảm đúng dữ liệu chỉ để giảm độ trễ một cách chưa được chấp nhận.

## 16. Viết một hợp đồng bảo đảm có thể kiểm thử

Ví dụ hợp đồng cho projection tồn kho:

```text
Đầu vào:
    Các event hợp lệ đã được lưu bền trong nguồn replay.
    event_id ổn định và duy nhất trong namespace đã khai báo.

Đầu ra:
    Bảng inventory_balance của projection inventory-v1.

Bảo đảm:
    Trong cửa sổ replay được hỗ trợ, mỗi event hợp lệ
    chỉ cộng delta một lần vào projection.
    Cùng ID khác payload bị chặn và báo đối soát.

Cơ chế:
    Receipt và thay đổi state commit cùng transaction.
    Chỉ xác nhận nguồn sau khi sink commit hoặc xác nhận đã có receipt đúng.

Điều kiện:
    Receipt và state được phục hồi nhất quán.
    Nguồn còn dữ liệu cần đọc lại.
    Mọi writer dùng cùng giao thức.
    Không có tác dụng ngoài database trong phạm vi cam kết.

Không thể suy ra:
    Thứ tự toàn cục giữa nhiều nguồn,
    tính nguyên tử với API ngoài,
    hoặc tính đúng của công thức nghiệp vụ khác.
```

Phần giới hạn là thông tin để người dùng hệ thống biết có thể dựa vào điều gì. Không cần gắn một tên mạnh hơn phạm vi thực sự được kiểm soát.

Đối với Kafka → Spark → lakehouse → dbt, mô tả từng ranh giới và liên kết checkpoint/commit với dataset đã công bố. Một model dbt không null không chứng minh pipeline upstream không mất event; một checkpoint Spark cũng không chứng minh API được gọi trong UDF không chạy lại.

## 17. Kiểm thử bằng sự cố có chủ đích

Đặt điểm dừng trước và sau các thao tác bền vững:

| Ca thử | Điều phải quan sát |
|---|---|
| Crash trước sink transaction | Replay vẫn áp dụng event |
| Crash giữa ghi receipt và sửa state, trước commit | Không công nhận riêng một nửa |
| Crash sau sink commit, trước ack nguồn | Replay không tăng tác dụng |
| Mất phản hồi commit | Tra cứu/retry cùng identity cho kết quả đúng |
| Hai worker xử lý cùng event | Chỉ một tác dụng, không lost update |
| Cùng event ID khác payload | Chặn, không âm thầm bỏ |
| Consumer rebalance khi task còn chạy | Worker hết quyền không ghi kết quả sai |
| Batch ghi một phần | Không đánh dấu toàn bộ hoàn tất |
| Hai sink, lỗi sau sink thứ nhất | Khôi phục không nhân tác dụng; nêu rõ nhất quán giữa sink |
| Ledger/checkpoint bị khôi phục khác mốc | Phát hiện và phục hồi đúng cặp state–metadata |
| Replay ngoài cửa sổ dedup | Hành vi được định nghĩa, không giả bảo đảm vô hạn |
| Event lỗi schema | Không nâng tiến độ giả như đã áp dụng đúng |

Với fixture e1/e2/e3, kết quả đúng luôn là quantity 95 và đúng ba identity đã áp dụng trong projection. Số lần handler chạy có thể lớn hơn ba.

Kiểm tra thêm nội dung receipt theo event ID. Không chỉ đếm receipt vì có thể sai event hoặc sai payload. Đối chiếu nguồn và đích hai chiều để phát hiện cả thiếu lẫn thừa.

Để thử at most once, dừng sau P trước O và kiểm tra mất e1 dẫn đến 98 trong kịch bản đã mô tả. Để thử at least once không có sink guard, dừng sau O trước P và cho e1 chạy lại, dẫn đến 92. Thử từng nhánh độc lập với trạng thái nền mới; không cộng dồn các diễn tập.

### Quan sát trong vận hành

Theo dõi:

- Event nhận, retry và số lần handler chạy.
- Event mới được áp dụng, bản sao đã nhận diện, xung đột payload.
- Captured/processed/committed/published progress theo đúng phạm vi.
- Tuổi backlog và phần dữ liệu gần hết retention.
- Ledger/dedup state, checkpoint và lỗi commit.
- Kết quả đối soát khóa/giá trị, không chỉ throughput.

Số lần delivery lớn hơn số event logic không tự là lỗi trong at least once. Ngược lại, retry bằng 0 không chứng minh exactly once; có thể hệ thống đang bỏ mất dữ liệu thay vì thử lại.

## 18. Bài tập thực hành

### Bài 1 — Phân tích thứ tự commit

Consumer xử lý e1 delta -3 trên tồn kho 100.

1. Lưu tiến độ rồi crash trước ghi sink.
2. Ghi sink rồi crash trước lưu tiến độ, sau đó replay e1 mà không có receipt.

Với e2 và e3 tiếp tục bình thường, tính kết quả từng nhánh. Xác định mức bảo đảm và khoảng lỗi tương ứng.

### Bài 2 — Handler chạy lại nhưng tác dụng không lặp

Dùng thiết kế receipt và transaction ở phần 7. Mô phỏng mất ack sau khi e1 đã commit, rồi phát lại e1 trước e2/e3.

Nêu số tác dụng đúng, số receipt và quantity cuối. Vì sao không thể kết luận handler chỉ chạy đúng ba lần?

### Bài 3 — Chọn identity

Hai lượt thay đổi tồn kho cùng SKU A, cùng delta -3 nhưng là hai sự kiện nghiệp vụ khác nhau. Một publisher khác lại gửi hai record khác offset cho cùng một event_id.

Hãy chọn khóa chống lặp cho từng cấp và chỉ ra lỗi của việc chỉ dùng SKU, chỉ dùng payload hash hoặc chỉ dùng offset.

### Bài 4 — Kafka transaction và API ngoài

Một ứng dụng đọc Kafka, gọi API tạo phiếu vận chuyển rồi ghi output Kafka cùng offsets trong transaction. API thành công nhưng transaction Kafka abort.

Xác định việc gì được rollback/ẩn ở Kafka và việc gì có thể đã xảy ra ngoài Kafka. Đề xuất hợp đồng cần thêm để replay không tạo phiếu thứ hai.

### Bài 5 — Spark ghi hai sink

Một callback `foreachBatch` ghi tăng bộ đếm ở database A rồi ghi hàng vào lakehouse B. Nó lỗi sau khi A commit, trước khi callback hoàn tất.

Nêu điều checkpoint bảo vệ và điều chưa được bảo vệ. Thiết kế khóa khử lặp và chỉ ra vì sao hai sink lũy đẳng riêng vẫn chưa đồng nghĩa publication nguyên tử giữa A/B.

### Bài 6 — Khoảng trống xử lý song song

Offset 100 chưa hoàn tất, 101 và 102 đã hoàn tất. Consumer đề nghị commit vị trí 103.

Giải thích rủi ro sau crash, cách theo dõi tiến độ an toàn và những điều cần xét nếu partition được chuyển cho worker khác trong lúc task cũ còn chạy.

### Bài 7 — Giới hạn bảo đảm

Một pipeline giữ receipt 24 giờ, nguồn cho phép replay 7 ngày. Đội vận hành muốn replay sự kiện từ 3 ngày trước vào cùng projection hiện tại.

Hãy đánh giá khả năng cộng lặp, thông tin cần kiểm tra và cách dựng lại độc lập nếu cần. Vì sao ghi “exactly once” không kèm cửa sổ là chưa đủ?

## 19. Gợi ý tự đối chiếu

### Bài 1

Nhánh 1 bỏ tác dụng e1: `100 + 2 - 4 = 98`, thể hiện khoảng mất của thiết kế at most once trong phạm vi consumer–sink.

Nhánh 2 cộng e1 hai lần: `100 - 3 - 3 + 2 - 4 = 92`, là replay của at least once nhưng sink chưa ngăn tác dụng lặp.

Hai nhánh có trạng thái nền riêng. Đổi thứ tự commit chỉ chuyển loại khoảng lỗi khi O và P chưa được phối hợp.

### Bài 2

Có ba tác dụng được công nhận, ba receipt và quantity 95. Lần e1 gửi lại được xác nhận đã áp dụng, không cộng delta thêm.

Handler, câu truy vấn hoặc task có thể đã chạy lại vì ack/commit response không rõ. Bảo đảm của ví dụ nằm ở state đã commit, không ở số lần gọi hàm vật lý.

### Bài 3

Hai nghiệp vụ khác nhau cần hai event ID khác nhau, dù cùng SKU và delta. Chỉ dùng SKU sẽ gộp quá nhiều event; chỉ dùng payload hash cũng có thể gộp hai tác dụng hợp lệ.

Nếu một nghiệp vụ được gửi thành hai record khác offset, chống lặp theo transport position không phát hiện chúng là cùng nghiệp vụ. Event ID ổn định theo namespace mới nhận diện được quan hệ ấy. Cùng event ID nhưng payload khác phải được báo xung đột.

### Bài 4

Output và offsets tham gia transaction Kafka không được công nhận nếu transaction abort; consumer đọc với isolation phù hợp không dùng output abort đó. API ngoài không tự rollback theo Kafka.

Cần idempotency key ổn định được API thực thi, khả năng tra cứu trạng thái và quy tắc cùng key/cùng payload, hoặc một thiết kế phối hợp/đối soát phù hợp. Outbox có thể lưu bền ý định, nhưng không tự làm API lũy đẳng nếu phía API không hỗ trợ.

### Bài 5

Checkpoint hỗ trợ engine phục hồi input/state trong phạm vi được hỗ trợ, không tự rollback transaction đã commit ở A. Callback có thể chạy lại.

A cần receipt/transaction theo batch hoặc event identity; B cần commit/dedup tương ứng. Namespace batch phải gắn với query/generation, không chỉ một số batch trần. Nếu A mới còn B cũ trong khoảng phục hồi, người đọc chưa có publication chung; muốn nguyên tử giữa hai hệ cần cơ chế khác hoặc hợp đồng chấp nhận độ lệch.

### Bài 6

Commit 103 có thể làm phục hồi bỏ qua 100 dù chưa có output đúng. Theo dõi phần đầu đã hoàn tất liên tục theo từng partition và không tiến qua khoảng trống.

Khi ownership đổi, cần dừng hoặc fence tác vụ cũ theo protocol và bảo vệ sink khỏi ghi lặp/ghi lỗi thời. Nhìn offset lớn nhất của task đã xong không đủ mô tả tiến độ an toàn.

### Bài 7

Event 3 ngày trước có thể không còn receipt trong cửa sổ 24 giờ. Replay vào state hiện tại có thể cộng lại tác dụng đã tồn tại.

Kiểm tra ledger/archive, trạng thái projection, mốc nguồn và chính sách replay. Nếu muốn dựng lại, dùng state nền và projection/generation mới với identity tách biệt, đối soát rồi công bố theo kế hoạch. Không xóa ledger và replay tùy ý vào state hiện tại.

Một cam kết cần nêu cả cửa sổ dedup, retention và cách phục hồi nhất quán. Nhãn exactly once không thay thế các điều kiện đó.
