# Lập kế hoạch backfill và thay đổi schema tương thích với các phiên bản ứng dụng đang chạy

> **Trọng tâm bài học:** Lập kế hoạch backfill và chuyển schema qua các trạng thái trung gian tương thích với mọi phiên bản ứng dụng còn được phép chạy. **Nguyên tắc cốt lõi:** Giữ một nguồn sự thật rõ ràng, kiểm chứng dữ liệu và cơ chế ghi trước khi chuyển đọc, rồi chỉ thu gọn khi đã loại hết bên sử dụng hợp đồng cũ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thay đổi cấu trúc, backfill dữ liệu và chuyển hành vi ứng dụng.
- Vẽ ma trận tương thích giữa phiên bản ứng dụng và trạng thái schema.
- Chia một thay đổi thành các đợt mở rộng, di chuyển và thu gọn mà không làm hỏng các phiên bản đang chạy.
- Thiết kế backfill theo lô, có giao dịch ngắn, checkpoint và khả năng chạy lại.
- Xác định điều kiện chuyển bước, điều kiện dừng và giới hạn rollback.

Bạn nên biết giao dịch, mức cô lập cơ bản, khóa hàng, ràng buộc cơ sở dữ liệu và cách ứng dụng Python truy cập dữ liệu qua driver hoặc ORM. Ví dụ Python dùng kiểu giao dịch của SQLAlchemy 2.x; ví dụ SQL dùng PostgreSQL, không phải cú pháp di động cho mọi hệ quản trị.

Một migration thành công không chỉ là câu lệnh `ALTER TABLE` chạy xong. Trong thời gian triển khai cuốn chiếu, tiến trình WSGI hoặc ASGI, worker tác vụ nền, công cụ dòng lệnh và tác vụ định kỳ có thể đang dùng nhiều phiên bản mã khác nhau. Schema mới phải phục vụ được những phiên bản còn được phép hoạt động; dữ liệu mới cũng phải giữ đúng ý nghĩa mà chúng mong đợi.

Bài này thuộc phần **Giao dịch và migration** của phát triển ứng dụng Python. Trọng tâm là lập một kế hoạch có thể triển khai, theo dõi, tạm dừng và khôi phục khi thêm hoặc thay thế cột, thay đổi đường đọc/ghi và điền dữ liệu lịch sử. Các ví dụ chỉ là fixture học tập trong cơ sở dữ liệu PostgreSQL cục bộ, dùng một lần. Không chạy chúng trên hệ thống thật hoặc trên dữ liệu không được phép sử dụng.

## 1. Ba thay đổi khác nhau, ba loại rủi ro

| Thành phần | Ví dụ | Rủi ro chính |
|---|---|---|
| Thay đổi schema | Thêm cột, index, ràng buộc | Khóa, viết lại bảng, mã cũ không hiểu cấu trúc mới |
| Backfill | Điền cột mới cho các hàng có sẵn | Tải ghi, dữ liệu cũ, xung đột với ghi trực tiếp |
| Chuyển ứng dụng | Đổi cột được đọc hoặc được ghi | Phiên bản cùng tồn tại có giả định mâu thuẫn |

Không nên buộc cả ba vào một migration lớn chạy lúc khởi động máy chủ. Nếu nó mất hàng giờ, việc mở thêm máy chủ có thể kích hoạt nhiều bản chạy đồng thời, giữ khóa lâu hoặc làm một đợt phát hành bị treo.

Một cách tách trách nhiệm thường dùng:

- Migration schema có phiên bản, được một quy trình triển khai duy nhất thực hiện.
- Mã ứng dụng hỗ trợ giai đoạn chuyển tiếp, được đóng gói và phát hành riêng.
- Backfill là một lệnh CLI hoặc job quản trị có checkpoint, không nằm trong vòng xử lý HTTP.
- Việc bật đường đọc mới có cổng kiểm tra riêng; không mặc định rằng deploy xong nghĩa là dữ liệu đã sẵn sàng.

**Tương thích cấu trúc chưa đủ.** Thêm một cột thường không làm câu SQL cũ lỗi, nhưng nếu ứng dụng mới chỉ cập nhật cột mới thì ứng dụng cũ có thể đọc một giá trị hợp lệ về kiểu nhưng sai về nội dung. Cũng cần kiểm tra các đoạn `INSERT` không nêu danh sách cột, ánh xạ theo vị trí và truy vấn `SELECT *`: chúng có thể khiến cả một thay đổi tưởng như chỉ bổ sung cũng không tương thích.

## 2. Bắt đầu bằng hợp đồng dữ liệu và danh sách bên tham gia

Trước khi viết SQL, ghi ra một hợp đồng ngắn:

1. Nguồn sự thật là cột nào ở từng giai đoạn?
2. Đơn vị, múi giờ, cách làm tròn và ý nghĩa `NULL` là gì?
3. Những phiên bản nào đang đọc và ghi dữ liệu?
4. Mã nào còn tham chiếu tên cũ, kể cả gián tiếp qua ORM?
5. Có thể chạy lại phép chuyển đổi mà không làm thay đổi kết quả không?
6. Trước và sau mỗi bước, cần kiểm chứng bất biến nào?

Danh sách bên tham gia không chỉ có máy chủ web:

- Worker hàng đợi, kể cả worker cũ chưa kết thúc job dài.
- Tác vụ định kỳ, CLI nhập dữ liệu, script vận hành và đường ghi hàng loạt.
- API nội bộ, bản sao đọc, báo cáo, CDC và tích hợp bên ngoài nếu có.
- Job đang retry hoặc thông điệp đã xếp hàng từ trước khi đổi phiên bản.

Một container mới thay thế container cũ chưa chứng minh rằng toàn bộ bên ghi đã nâng cấp. Một job bị hoãn có thể mang dữ liệu theo định dạng cũ và chỉ thực thi vài giờ sau.

## 3. Tình huống xuyên suốt: đổi tên trường tiền mà không đổi đơn vị

Fixture có bảng đơn hàng chỉ chứa tiền USD. `amount_cents` là số nguyên không âm, đơn vị cent; cần chuyển dần sang tên `amount_minor`. Trong phạm vi bài này, hai cột có **cùng kiểu, cùng đơn vị và cùng ý nghĩa**, nên phép chuyển là sao chép nguyên giá trị, không chia hay nhân 100.

```sql
-- Chỉ là fixture cho một cơ sở dữ liệu cục bộ trống.
CREATE TABLE demo_orders (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount_cents bigint NOT NULL CHECK (amount_cents >= 0),
    state text NOT NULL DEFAULT 'pending'
);

INSERT INTO demo_orders (amount_cents)
VALUES (1250), (0), (4999);
```

Nếu dự án thực sự bổ sung nhiều loại tiền, phải thiết kế thêm tiền tệ và quy tắc số chữ số thập phân. Không suy ra đơn vị từ tên cột, không dùng số thực để đổi tiền và không biến một bài đổi tên thành một phép chuyển đổi nghiệp vụ ngầm.

Ta đặt tên các phiên bản ứng dụng:

| Phiên bản | Đường đọc | Đường ghi |
|---|---|---|
| V0 | `amount_cents` | Chỉ `amount_cents` |
| V1 | `amount_cents` | Cả hai cột trong cùng giao dịch |
| V2 | `amount_minor` | Cả hai cột trong cùng giao dịch |
| V3 | `amount_minor` | Chỉ `amount_minor` |

V1 và V2 là các phiên bản cầu nối. Chúng không chỉ phục vụ một đợt deploy: chúng tạo điểm rollback an toàn trong những giai đoạn khác nhau.

### Bất biến cần giữ

Trong giai đoạn cột cũ còn là nguồn sự thật:

- Mọi hàng được tạo hoặc cập nhật sau khi cơ chế đồng bộ có hiệu lực phải có `amount_minor = amount_cents`.
- Hàng lịch sử chưa được chạm tới có thể còn `amount_minor IS NULL` trước khi backfill hoàn tất.
- Không cho phép một bên ghi chỉ thay đổi `amount_minor` rồi kỳ vọng giá trị đó trở thành nguồn sự thật.

Trước khi chuyển sang đọc mới:

- Không còn hàng có `amount_minor IS NULL`.
- Không có hàng lệch giữa hai cột.
- Giá trị mới thỏa ràng buộc miền dữ liệu.

Sau khi cho phép V3 ghi mới-only, hai cột không còn phải bằng nhau: cột cũ đã rời khỏi hợp đồng đọc. Đây là một thay đổi hợp đồng có chủ ý, không phải bỏ qua một lỗi kiểm tra.

## 4. Lộ trình expand → migrate → contract

**Expand** mở rộng schema mà mã hiện tại vẫn chạy được. **Migrate** di chuyển dữ liệu và hành vi qua các phiên bản cầu nối. **Contract** loại bỏ cấu trúc cũ khi không còn bên nào cần đến nó.

```mermaid
flowchart TD
    A["S0: chỉ cột cũ"] --> B["S1: thêm cột mới và trigger cũ sang mới"]
    B --> C["Backfill theo lô có checkpoint"]
    C --> D{"Dữ liệu và cơ chế ghi đã đạt?"}
    D -- "Chưa" --> C
    D -- "Đạt" --> E["S2: dữ liệu đầy đủ và ràng buộc hợp lệ"]
    E --> F["Chuyển mọi bên đọc sang V2"]
    F --> G{"Đã loại V0 và V1?"}
    G -- "Chưa" --> F
    G -- "Đạt" --> H["S3: bỏ trigger và cho cột cũ nullable"]
    H --> I["Mọi bên lên V3 và hết cửa sổ rollback"]
    I --> J["S4: bỏ cột cũ"]
```

Ma trận này là hợp đồng triển khai của fixture, không phải ma trận chung cho mọi lần đổi tên:

| Schema | V0 | V1 | V2 | V3 |
|---|---|---|---|---|
| S0: chỉ có cột cũ | Có | Không | Không | Không |
| S1: cột mới còn thiếu, trigger cũ → mới | Có | Có | Chưa được bật đọc mới | Không |
| S2: dữ liệu mới đầy đủ, giữ trigger và cột cũ bắt buộc | Có | Có | Có | Không |
| S3: bỏ trigger, cột cũ nullable | Không được chạy | Không được chạy | Có | Có |
| S4: bỏ cột cũ | Không | Không | Không | Có |

“Không được chạy” có thể nghĩa là lỗi SQL hoặc sai nghĩa dữ liệu. Ví dụ, ở S3, V1 vẫn có thể đọc được một số hàng nhưng sẽ gặp cột cũ rỗng hoặc lỗi thời sau khi V3 ghi. Việc một truy vấn không ném exception không làm phiên bản đó trở nên an toàn.

Không gộp S0 → S4 vào cùng một bản phát hành. Hệ thống tự động rollback phải biết schema hiện tại chấp nhận phiên bản tối thiểu nào; giữ sẵn artifact cũ không có nghĩa là được phép dùng lại nó.

## 5. Chọn cách xử lý các bên ghi cũ

Đây thường là quyết định khó nhất của backfill.

### Phương án A: chờ mọi bên ghi đều ghi kép

Có thể thêm cột mới, triển khai V1 cho tất cả bên ghi, xác nhận không còn V0 rồi mới backfill. Trong suốt thời gian còn V0, chỉ đọc cột cũ. Khi backfill, phải sửa cả giá trị mới bị lệch, không chỉ hàng có `NULL`, vì một lần ghi V0 có thể làm giá trị mới trở nên lỗi thời.

Phương án này giảm logic trong cơ sở dữ liệu, nhưng yêu cầu kiểm soát đầy đủ mọi bên ghi. Cần có bằng chứng đã nâng cấp, không chỉ đợi một khoảng thời gian tùy ý.

### Phương án B: đồng bộ tạm thời ở cơ sở dữ liệu

Fixture chọn một trigger một chiều từ cột cũ sang cột mới. Nhờ vậy V0 có thể tiếp tục ghi trong lúc backfill, và rollback về V0 vẫn giữ đồng bộ khi schema còn ở S1 hoặc S2.

```sql
-- Migration mở rộng, chạy một lần trong fixture cục bộ.
BEGIN;
SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '5s';

ALTER TABLE demo_orders ADD COLUMN amount_minor bigint;

CREATE FUNCTION demo_sync_order_amount()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    -- Ở S1/S2, cột cũ luôn là nguồn sự thật.
    NEW.amount_minor := NEW.amount_cents;
    RETURN NEW;
END;
$$;

CREATE TRIGGER demo_order_amount_sync
BEFORE INSERT OR UPDATE ON demo_orders
FOR EACH ROW EXECUTE FUNCTION demo_sync_order_amount();

COMMIT;
```

Thêm cột và tạo trigger trong cùng giao dịch giúp không xuất hiện một khoảng trống đã có cột nhưng chưa có cơ chế bảo vệ. Nếu câu lệnh hết thời gian chờ khóa, rollback toàn bộ bước và thử lại vào thời điểm phù hợp; không bỏ qua lỗi rồi tiếp tục deploy.

Trigger này cố ý đơn giản và **không phải cơ chế hòa giải hai nguồn sự thật**. Nếu V3 chỉ ghi `amount_minor` khi trigger còn tồn tại, trigger sẽ chép `amount_cents` trở lại, thậm chí ghi đè ý định mới. Vì thế V3 bị cấm ở S1/S2. Trong một hệ thống có trigger khác, phải kiểm tra thứ tự và tương tác của chúng, đặc biệt nếu chúng cũng sửa các cột tiền.

Trigger cũng có chi phí ghi và làm hành vi ít hiển nhiên hơn với mã ứng dụng. Cần có chủ sở hữu, kiểm thử, chỉ số giám sát và bước gỡ bỏ rõ ràng. Nó chỉ bảo vệ các đường ghi mà trigger thực sự áp dụng; không mặc định rằng các đường nhập dữ liệu đặc biệt hoặc cấu hình vô hiệu hóa trigger cũng được bảo vệ.

### Vì sao fallback không thay thế đồng bộ?

Giả sử hàng ban đầu là `(amount_cents=100, amount_minor=100)`. V0 cập nhật cột cũ thành `200`. Nếu không có trigger hoặc bảo đảm ghi kép, hàng trở thành `(200, 100)`.

Đường đọc `COALESCE(amount_minor, amount_cents)` trả về `100`, không phải `200`. Fallback chỉ xử lý giá trị thiếu, không phát hiện giá trị mới đã lỗi thời. Vì vậy chỉ được bật đọc mới khi đã có cả cơ chế ngăn phát sinh sai lệch và kiểm chứng dữ liệu hiện có.

## 6. Ghi kép trong ứng dụng Python phải là một thao tác nguyên tử

V1 và V2 ghi cả hai cột bằng cùng một câu lệnh hoặc cùng một giao dịch. Ví dụ minh họa với SQLAlchemy:

```python
from sqlalchemy import text


def update_amount(engine, order_id: int, amount: int) -> None:
    if amount < 0:
        raise ValueError("amount phải không âm")

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE demo_orders
                SET amount_cents = :amount,
                    amount_minor = :amount
                WHERE id = :order_id
            """),
            {"order_id": order_id, "amount": amount},
        )
        if result.rowcount != 1:
            raise LookupError("Không tìm thấy đơn hàng")
```

Không commit cột cũ trước rồi cập nhật cột mới sau. Giữa hai lần commit, một bên đọc khác có thể thấy dữ liệu không nhất quán; lỗi ở lần thứ hai còn để lại sai lệch lâu dài.

Nếu hai đích nằm ở hai hệ thống khác nhau, một giao dịch SQL cục bộ không tự tạo ra tính nguyên tử liên hệ thống. Khi đó phải có thiết kế như outbox, xử lý lặp an toàn và đối soát riêng. Không gọi hai lần gửi độc lập là “ghi kép an toàn”.

Các đường `INSERT`, cập nhật từng phần, ORM bulk update, CLI và tác vụ nền đều cần hợp đồng giống nhau. V2 cũng phải chắc chắn mọi đường đọc liên quan đã chuyển: không chỉ trang chi tiết đơn hàng, mà cả tổng hợp, xuất dữ liệu và job định kỳ.

## 7. Backfill theo lô: đọc giá trị hiện tại ngay tại cơ sở dữ liệu

Một backfill cần có những thuộc tính sau:

- **Chạy lại an toàn:** chép từ cột nguồn, không cộng thêm hay chuyển đổi lặp trên kết quả đã chuyển.
- **Giao dịch ngắn:** commit từng lô, không giữ khóa toàn bộ thời gian xử lý bảng.
- **Phân trang bằng khóa:** dùng `id > last_id`, không dùng `OFFSET` tăng dần.
- **Có giới hạn và checkpoint:** biết phần đã đi qua, biết cách tiếp tục sau sự cố.
- **Không ghi giá trị đã đọc quá lâu:** lấy giá trị nguồn tại thời điểm `UPDATE`, không tải hàng ra Python rồi nhiều phút sau ghi trả lại.

### 7.1. Chốt phạm vi ban đầu

Sau khi S1 có hiệu lực, lấy mốc:

```sql
SELECT COALESCE(MAX(id), 0) AS high_water
FROM demo_orders;
```

Trong fixture, ID tăng và không sửa đổi. Mốc này giúp một lần chạy có phạm vi hữu hạn. Các hàng mới đã được trigger đồng bộ nên không cần kéo dài công việc theo các đơn hàng liên tục xuất hiện.

Mốc ID không phải dấu thời gian commit và không tự chứng minh đủ dữ liệu. Luôn có lượt đối soát cuối. Nếu hệ thống dùng khóa ngẫu nhiên, cho sửa khóa hoặc có dữ liệu đến muộn mà không được cơ chế đồng bộ bảo vệ, phải chọn cách phân vùng và kiểm tra lại khác.

### 7.2. SQL cho một lô

Tham số `:last_id`, `:high_water`, `:batch_size` dưới đây là bind parameter của SQLAlchemy, không phải cú pháp nhập trực tiếp nguyên xi vào `psql`.

```sql
WITH batch AS (
    SELECT id
    FROM demo_orders
    WHERE id > :last_id
      AND id <= :high_water
      AND amount_minor IS DISTINCT FROM amount_cents
    ORDER BY id
    LIMIT :batch_size
    FOR UPDATE
), updated AS (
    UPDATE demo_orders AS o
    SET amount_minor = o.amount_cents
    FROM batch AS b
    WHERE o.id = b.id
      AND o.amount_minor IS DISTINCT FROM o.amount_cents
    RETURNING o.id
)
SELECT
    (SELECT COUNT(*) FROM batch) AS selected_rows,
    (SELECT MAX(id) FROM batch) AS batch_last_id,
    (SELECT COUNT(*) FROM updated) AS changed_rows;
```

Các điểm đáng chú ý:

- `IS DISTINCT FROM` so sánh có xét `NULL`; `NULL <> 1250` không cho kết quả `TRUE` như nhiều người mong đợi.
- Giá trị được gán là `o.amount_cents` của hàng đang cập nhật, không phải một bản sao cũ giữ trong bộ nhớ Python.
- Khóa hàng phối hợp backfill với các giao dịch ghi khác. Trong fixture, trigger tiếp tục duy trì bất biến nếu một lần ghi ứng dụng diễn ra trước hoặc sau lô.
- Cursor lấy từ các hàng được chọn, không chỉ từ hàng thực sự thay đổi. Một lô có thể chọn được hàng nhưng không còn gì cần sửa sau khi giải quyết cạnh tranh.
- Nếu không chọn được hàng nào trong phạm vi, lượt quét đó đã hết việc. Điều này vẫn chưa thay thế kiểm tra toàn bảng và xác nhận các bên ghi.

Ví dụ không dùng `SKIP LOCKED`. Nếu thêm nó để nhiều worker không chờ nhau, các hàng đang khóa có thể bị bỏ qua. Không được chỉ lưu `MAX(id)` rồi tuyên bố hoàn thành: bạn cần sổ công việc có trạng thái, phân vùng có thể quét lại hoặc lượt quét vét các hàng còn thiếu. Với bài toán chưa đo đạc, một worker giới hạn tải thường dễ kiểm chứng hơn nhiều worker chạy hết công suất.

### 7.3. Biên giao dịch và checkpoint trong Python

Đoạn dưới minh họa một lô. Biến `BATCH_SQL` là nguyên câu SQL ở mục trên; ứng dụng CLI cung cấp `engine` trỏ vào fixture cục bộ. Đây chưa phải một chương trình vận hành đầy đủ với cấu hình, log và lưu checkpoint.

```python
from sqlalchemy import text


def backfill_one_batch(
    engine,
    batch_sql: str,
    last_id: int,
    high_water: int,
    batch_size: int = 500,
) -> dict:
    if batch_size <= 0:
        raise ValueError("batch_size phải dương")

    with engine.begin() as conn:
        conn.execute(text("SET LOCAL lock_timeout = '500ms'"))
        conn.execute(text("SET LOCAL statement_timeout = '3s'"))
        stats = dict(
            conn.execute(
                text(batch_sql),
                {
                    "last_id": last_id,
                    "high_water": high_water,
                    "batch_size": batch_size,
                },
            ).mappings().one()
        )

    # Chỉ trả kết quả sau khi context manager commit thành công.
    return stats
```

Vòng điều phối theo ý tưởng:

```text
đọc checkpoint đã lưu và high_water của lần chạy
lặp:
    chạy một lô
    nếu giao dịch thất bại:
        không tiến checkpoint
        phân loại lỗi; retry có giới hạn hoặc dừng
    nếu batch_last_id không có:
        kết thúc lượt quét
    lưu checkpoint = batch_last_id sau commit thành công
    ghi chỉ số của lô
    nghỉ ngắn hoặc giảm tốc nếu tải tăng
chạy đối soát cuối, chưa tự bật đường đọc mới
```

Với checkpoint nằm ngoài giao dịch dữ liệu, có thể xảy ra “commit xong nhưng chưa lưu checkpoint”. Lần chạy sau sẽ đọc lại một vùng đã xử lý; phép gán idempotent giúp việc này an toàn. Ngược lại, lưu checkpoint trước commit có thể làm bỏ mất dữ liệu nếu giao dịch rollback.

Nếu có một bảng checkpoint trong cùng cơ sở dữ liệu, có thể cập nhật nó trong cùng giao dịch với lô để hai thay đổi commit cùng nhau. Khi dùng nhiều worker, cần thêm cơ chế sở hữu phân vùng; việc cùng ghi một cursor chung không tạo ra sự phối hợp đúng.

Checkpoint nên gắn với mã lần chạy, phiên bản phép chuyển đổi, phạm vi `high_water` và cursor. Không dùng lại checkpoint của một phép chuyển có ý nghĩa khác chỉ vì tên cột giống nhau. Không lưu bí mật kết nối hoặc nội dung dữ liệu khách hàng trong log checkpoint.

### 7.4. Retry và các tác động phụ

Chỉ retry những lỗi tạm thời đã phân loại, chẳng hạn deadlock, lỗi serialization hoặc hết thời gian chờ khóa theo chính sách đã chọn. Sau lỗi làm giao dịch hỏng, rollback rồi mở giao dịch mới. Giới hạn số lần thử và có khoảng nghỉ tăng dần kèm nhiễu ngẫu nhiên; không retry vô hạn lỗi ràng buộc hay lỗi cú pháp.

Nếu mất kết nối lúc commit, kết quả commit có thể chưa biết chắc. Không tự giả định rollback. Quét lại an toàn nhờ điều kiện và phép gán idempotent, rồi kiểm tra dữ liệu.

Cũng phải xem các tác động phụ của `UPDATE`: trigger kiểm toán, cột `updated_at`, CDC, sự kiện miền hoặc đồng bộ tìm kiếm có thể chạy theo. Backfill hàng triệu dòng có thể tạo hàng triệu thông báo dù giá trị nghiệp vụ không đổi. Không vô hiệu hóa các cơ chế đó một cách tùy tiện; phải thiết kế đường bảo trì đã được cho phép và kiểm tra ảnh hưởng. Không gửi email hay tạo giao dịch thanh toán từ job backfill học tập.

## 8. Kiểm chứng trước khi chuyển đường đọc

Một lần chạy trả exit code thành công chỉ cho biết vòng lặp đã kết thúc, không chứng minh dữ liệu đúng.

Trong fixture nhỏ có thể kiểm tra trực tiếp:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE amount_minor IS NULL
    ) AS missing_rows,
    COUNT(*) FILTER (
        WHERE amount_minor IS DISTINCT FROM amount_cents
    ) AS mismatched_rows,
    COUNT(*) FILTER (
        WHERE amount_minor < 0
    ) AS invalid_rows
FROM demo_orders;
```

Điều kiện chấp nhận trước S2 là ba số lỗi đều bằng 0. Kiểm tra riêng mẫu tại ID đầu/cuối lô, giá trị 0 và giá trị lớn; chỉ so sánh tổng tiền có thể bỏ sót hai sai lệch triệt tiêu nhau. Lấy mẫu giúp chẩn đoán nhưng không thay thế bằng chứng đầy đủ cho ràng buộc bắt buộc.

Với bảng lớn, một truy vấn đếm toàn bảng cũng tạo tải. Có thể kiểm tra theo dải khóa, lưu kết quả từng dải và dùng lượt đối soát cuối phù hợp. Đọc từ replica đang trễ có thể làm tưởng rằng dữ liệu chưa được điền hoặc che mất thay đổi mới; cần biết nguồn kiểm chứng và độ trễ của nó. Kiểm tra trên primary hoặc bảo đảm replica đã bắt kịp mốc cần xác minh.

### Đưa bất biến vào ràng buộc

Sau backfill, có thể tách việc thêm và kiểm tra ràng buộc để không gộp mọi công việc vào một câu `ALTER` lớn:

```sql
ALTER TABLE demo_orders
ADD CONSTRAINT demo_orders_minor_nonnegative
CHECK (amount_minor >= 0) NOT VALID;

ALTER TABLE demo_orders
VALIDATE CONSTRAINT demo_orders_minor_nonnegative;

ALTER TABLE demo_orders
ADD CONSTRAINT demo_orders_minor_present
CHECK (amount_minor IS NOT NULL) NOT VALID;

ALTER TABLE demo_orders
VALIDATE CONSTRAINT demo_orders_minor_present;

ALTER TABLE demo_orders
ALTER COLUMN amount_minor SET NOT NULL;

ALTER TABLE demo_orders
DROP CONSTRAINT demo_orders_minor_present;
```

Trong PostgreSQL, `CHECK (amount_minor >= 0) NOT VALID` chưa quét và xác nhận toàn bộ hàng lịch sử, nhưng được thực thi cho hàng mới hoặc hàng được cập nhật. `CHECK (amount_minor >= 0)` không cấm `NULL`, nên cần kiểm tra hiện diện riêng.

Việc `SET NOT NULL` có tận dụng được ràng buộc đã xác thực để tránh quét lại hay không còn phụ thuộc phiên bản và trường hợp cụ thể. Đừng suy ra “không quét bảng” thành “không có khóa”. Đặt giới hạn chờ khóa cho từng bước, thử trên fixture phù hợp và lập lịch từng câu theo đặc tính của hệ quản trị đang dùng.

Nếu chọn kiểm tra hiện diện ngay từ trước backfill, lưu ý những hàng cũ chưa điền có thể bị chặn khi cập nhật. Fixture đặt bước này sau khi đã điền xong để giảm bất ngờ. Sau khi ràng buộc được xác thực, giữ cơ chế đồng bộ cho tới khi mọi bên ghi cũ đã được xử lý.

## 9. Chuyển đọc và thu gọn theo thứ tự an toàn

### Cổng chuyển đọc

Chỉ cho V2 đọc `amount_minor` khi:

- S2 đã được áp dụng và dữ liệu đã đối soát.
- Cơ chế đồng bộ hoặc hợp đồng ghi kép đang giữ bất biến cho dữ liệu mới.
- Các đường truy vấn, bộ nhớ đệm và API liên quan đã được kiểm thử.
- Có chỉ số quan sát lỗi và có cách quay lại đường đọc cũ trong giai đoạn còn được phép.

Có thể đọc đối chiếu trên một tỷ lệ yêu cầu trước khi chuyển hẳn. Không để log đối chiếu chứa dữ liệu nhạy cảm; ghi mã lỗi, tổng số lệch và định danh đã xử lý phù hợp. Nếu thấy lệch, dừng chuyển bước và tìm nguồn ghi không tuân hợp đồng, không chỉ chạy backfill nhanh hơn.

### Chuẩn bị S3

Trước S3, phải xác nhận không còn V0 hoặc V1, kể cả worker, cron, CLI và job có thể được khởi động lại từ artifact cũ. Các bên còn lại phải là V2: đọc mới nhưng vẫn ghi kép.

Trong fixture, cột cũ đang `NOT NULL`. Nếu chỉ bỏ trigger rồi đưa V3 vào, `INSERT` của V3 không cung cấp cột cũ sẽ lỗi. Vì vậy việc rút cột cũ khỏi hợp đồng cũng phải xử lý ràng buộc đó:

```sql
-- Chỉ minh họa bước S2 → S3 trong fixture cục bộ.
BEGIN;
SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '5s';

DROP TRIGGER demo_order_amount_sync ON demo_orders;
DROP FUNCTION demo_sync_order_amount();
ALTER TABLE demo_orders ALTER COLUMN amount_cents DROP NOT NULL;

COMMIT;
```

Ở S3, có thể triển khai V3 cuốn chiếu cùng V2. V2 đọc mới và ghi cả hai; V3 đọc/ghi mới. `CHECK (amount_cents >= 0)` cũ cho phép `NULL`, nên trong fixture nó không chặn insert mới. Trong bài toán thật cần kiểm kê cả default, unique, foreign key, generated column, trigger và ràng buộc liên cột: không giả định chỉ có `NOT NULL`.

Từ khi V3 bắt đầu ghi, cột cũ có thể rỗng hoặc lỗi thời. Tắt cờ đọc mới để trở lại đọc cũ lúc này là **không an toàn**. Điểm rollback tối thiểu là V2, không còn là V0 hoặc V1.

### Đi đến S4

Chờ toàn bộ bên tham gia lên V3, hết cửa sổ rollback đã thỏa thuận và không còn truy vấn hay mapping nào tham chiếu cột cũ. Kiểm tra view, báo cáo, CDC, schema cache và API dữ liệu bên ngoài nếu chúng nằm trong phạm vi quản lý.

```sql
-- Chỉ khi đã đạt cổng S4; không dùng CASCADE để bỏ qua phụ thuộc.
ALTER TABLE demo_orders DROP COLUMN amount_cents;
```

Không dùng `CASCADE` như một cách làm migration “chạy cho qua”. Một phụ thuộc chưa được xử lý là bằng chứng kế hoạch chưa hoàn tất. Sau S4, V2 cũng không chạy được vì đường ghi kép vẫn nhắc tới cột cũ; rollback ứng dụng chỉ được về phiên bản không tham chiếu cột đã xóa.

## 10. Khóa, tải và ngân sách vận hành

“Thay đổi online” không có nghĩa là không có khóa hoặc không có ảnh hưởng. Ngay cả thêm cột không có default cũng cần khóa metadata; một giao dịch dài đang mở có thể khiến DDL chờ. DDL chờ cũng có thể kéo theo hàng đợi các truy vấn khác.

Trước khi chạy, cần biết:

- Dung lượng bảng và index, không gian trống, lượng WAL hoặc transaction log có thể phát sinh.
- Độ trễ replica và khả năng tiêu thụ của CDC.
- Giao dịch dài, khóa đang giữ và cửa sổ tải thấp.
- Ngưỡng độ trễ HTTP, tỷ lệ lỗi, thời gian lô, deadlock và số lần retry chấp nhận được.
- Ai có quyền tạm dừng job và ai quyết định chuyển sang bước tiếp theo.

Một cấu hình thử nghiệm có thể bắt đầu với 500 hàng/lô, nghỉ ngắn giữa các lô và điều chỉnh theo số đo. Đây không phải giá trị tối ưu cố định. Hàng rộng, trigger đắt hoặc nhiều index có thể làm 500 hàng quá nặng; bảng hẹp ít cạnh tranh có thể xử lý nhiều hơn.

| Tín hiệu | Cách phản ứng phù hợp |
|---|---|
| Độ trễ ứng dụng hoặc thời gian chờ khóa tăng | Giảm lô, tăng khoảng nghỉ hoặc tạm dừng |
| Replica lag/WAL tăng liên tục | Hạ tốc độ ghi và kiểm tra năng lực downstream |
| Retry lặp trên cùng phạm vi | Dừng tự động, kiểm tra giao dịch cạnh tranh hoặc lỗi dữ liệu |
| Sai lệch mới vẫn phát sinh | Kiểm tra hợp đồng ghi và trigger, không bật đọc mới |
| Job dừng giữa chừng | Giữ schema mở rộng, khởi động lại từ checkpoint hợp lệ |

Với PostgreSQL, cập nhật diện rộng còn tạo phiên bản hàng chết và có thể làm phình bảng/index. Cần tính tới autovacuum và dung lượng, không chỉ CPU. Một ước lượng `số hàng còn lại / tốc độ thực đo` hữu ích hơn tốc độ lý thuyết, nhưng phải cộng thời gian nghỉ, retry, kiểm chứng và biến động tải. Một batch scan chậm không luôn được sửa bằng cách tạo index tạm: tạo index cũng có chi phí và yêu cầu kế hoạch khóa riêng.

## 11. Khôi phục: phân biệt tạm dừng, rollback và sửa tiến

Một kế hoạch tốt nêu rõ hành động theo từng thời điểm:

| Điểm sự cố | Hành động ưu tiên | Điều không được giả định |
|---|---|---|
| S1, backfill mới được một phần | Dừng job; V0/V1 vẫn đọc cũ; giữ cột mới và trigger | Không cần xóa cột mới để “trở lại sạch” |
| S2, V2 vừa bật đọc mới | Quay về đọc cũ nếu trigger và hợp đồng cũ vẫn nguyên vẹn | Fallback không tự chữa sai lệch dữ liệu |
| S3, đã có V3 ghi mới-only | Rollback mã về V2 hoặc sửa tiến | Không được quay về V0/V1 đọc cũ |
| S4, cột cũ đã xóa | Sửa tiến bằng bản tương thích S4 | Không thể khôi phục dữ liệu bằng một `ADD COLUMN` rỗng |

Trong fixture phép chuyển là sao chép cùng nghĩa, nên trước S4 có thể thiết kế một quy trình tái đồng bộ ngược nếu buộc phải trở lại hợp đồng cũ. Nhưng đó là **một migration mới có kiểm soát ghi**, không phải tùy tiện bật lại trigger cũ giữa khi V3 vẫn hoạt động.

Với chuyển đổi làm mất thông tin như rút gọn chuỗi, gộp bản ghi hoặc làm tròn số, rollback dữ liệu có thể không thực hiện được bằng phép đảo. Phải xác định yêu cầu sao lưu, lưu dữ liệu nguồn và kiểm thử phục hồi từ trước. Khôi phục toàn cơ sở dữ liệu có thể làm mất các ghi hợp lệ xảy ra sau mốc sao lưu; nó không phải nút rollback riêng cho một cột.

## 12. Kiểm thử kế hoạch như một chuỗi triển khai

Kiểm thử một hàm chuyển dữ liệu là cần nhưng chưa đủ. Fixture nên có các ca sau:

### Tương thích theo phiên bản

1. V0 hoạt động ở S0.
2. Áp dụng S1 khi V0 còn chạy; V0 tạo và cập nhật hàng thành công.
3. V0 và V1 cùng hoạt động trong lúc backfill.
4. Sau S2, V0 và V2 cùng ghi, V2 luôn đọc được giá trị đúng.
5. Sau khi loại V0/V1, áp dụng S3; V2 và V3 cùng tạo/cập nhật hàng.
6. Sau khi loại V2, áp dụng S4; V3 không còn truy vấn ngầm cột cũ.

Cần thử cả việc khởi động tiến trình từ đầu, không chỉ request trên một kết nối đã mở. ORM có thể phát sinh câu `SELECT` gồm tất cả cột trong model dù đoạn nghiệp vụ không dùng trực tiếp thuộc tính cũ.

### Dữ liệu và cạnh tranh

- Bảng rỗng, giá trị 0, giá trị lớn hợp lệ và các khoảng trống ID.
- Backfill chạy hai lần, lần thứ hai không còn hàng cần sửa.
- Một giao dịch ứng dụng sửa số tiền trong khi lô đang chờ khóa.
- Job bị dừng sau commit nhưng trước lưu checkpoint.
- Lock timeout, deadlock giả lập trong fixture và mất kết nối ở biên commit.
- Lượt kiểm chứng phát hiện một giá trị mới không khớp nguồn.

Hãy viết kịch bản hai phiên kết nối để kiểm tra thứ tự khóa thực sự. Không dùng giả lập Python đơn thuần để kết luận về hành vi giao dịch của PostgreSQL. Trong ví dụ này, không có yêu cầu chạy các thử nghiệm đó ngoài cơ sở dữ liệu học tập được cho phép.

### Khả năng quan sát và quyền hạn

Job cần có log bắt đầu/kết thúc, mã phiên chạy, cursor, số hàng chọn/sửa, thời gian lô và lý do dừng. Kiểm tra rằng tạm dừng không làm tiến checkpoint, chạy lại không gửi tác động phụ lặp và thông báo lỗi không chứa chuỗi kết nối.

Ứng dụng thường không cần quyền `ALTER TABLE`. Tách tài khoản/quy trình migration có quyền DDL khỏi tài khoản runtime và cấp job backfill đúng quyền cần dùng. Việc giới hạn quyền cũng giảm nguy cơ một lệnh CLI bị gọi nhầm trong quá trình phát hành.

## Mẫu kế hoạch ngắn để áp dụng vào bài toán khác

Trước khi thực hiện một thay đổi tương tự, điền được các ô sau bằng dữ kiện cụ thể:

| Mục | Nội dung phải xác định |
|---|---|
| Hợp đồng | Nguồn sự thật, đơn vị, tính nullable, quy tắc chuyển đổi |
| Bên tham gia | Web, worker, cron, CLI, tích hợp; phiên bản và chủ sở hữu |
| Các schema trung gian | Cột/ràng buộc/trigger ở từng bước và ma trận tương thích |
| Backfill | Phạm vi, thuật toán, lô, checkpoint, retry, tác động phụ |
| Kiểm chứng | Bất biến, truy vấn, nguồn đọc, điều kiện thông qua |
| Giới hạn tải | Chỉ số, ngưỡng dừng, cách giảm tốc, người xử lý |
| Chuyển hành vi | Thứ tự deploy, cờ đọc/ghi, điều kiện loại phiên bản cũ |
| Khôi phục | Điểm rollback tối thiểu từng giai đoạn, giới hạn mất thông tin |
| Thu gọn | Phụ thuộc đã gỡ, cửa sổ rollback kết thúc, kiểm tra không còn tham chiếu |

## Sản phẩm mẫu: diễn tập toàn bộ S0 → S4 trong một phiên PostgreSQL cục bộ

**Đầu vào và phạm vi.** Kịch bản dưới đây là một file SQL hoàn chỉnh dành cho cơ sở dữ liệu học tập PostgreSQL được phép sử dụng. Chỉ đọc hoặc lưu nháp khi lập kế hoạch; bài học không yêu cầu thực thi. Nếu tự diễn tập, dùng một phiên kết nối duy nhất, không dùng connection pool chia các câu sang nhiều phiên. Script chỉ tạo bảng tạm và hàm trong `pg_temp`, không tham chiếu bảng `demo_orders` đã dùng ở phần lý thuyết; `ROLLBACK` cuối cùng hủy toàn bộ fixture. Nếu có lỗi ngoài nhánh ngoại lệ đã bắt, dừng script và rollback phiên đó, không tiếp tục sang bước sau.

Fixture có ba đơn hàng USD lần lượt là 1250, 0 và 4999 cent. Trong S1, V0 thêm đơn 4 trị giá 800 cent và sửa đơn 1 thành 1500 cent. Đích cần đạt là V3 đọc/ghi duy nhất `amount_minor` sau S4, giữ nguyên đơn vị và nhận biết đúng giá trị 0. Các lệnh ghi có chú thích V0/V1/V2/V3 đại diện hợp đồng của từng phiên bản, không phải bốn tiến trình đang chạy đồng thời.

```sql
BEGIN;
SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '5s';

-- S0: fixture tạm, không chạm bảng nghiệp vụ nào.
CREATE TEMP TABLE dot_backfill_orders (
    id bigint PRIMARY KEY,
    amount_cents bigint NOT NULL CHECK (amount_cents >= 0)
) ON COMMIT DROP;
INSERT INTO pg_temp.dot_backfill_orders (id, amount_cents)
VALUES (1, 1250), (2, 0), (3, 4999);

-- S1: cột cũ vẫn là nguồn sự thật.
ALTER TABLE pg_temp.dot_backfill_orders
ADD COLUMN amount_minor bigint;

CREATE FUNCTION pg_temp.dot_backfill_sync()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.amount_minor := NEW.amount_cents;
    RETURN NEW;
END;
$$;
CREATE TRIGGER dot_backfill_sync_trigger
BEFORE INSERT OR UPDATE ON pg_temp.dot_backfill_orders
FOR EACH ROW EXECUTE FUNCTION pg_temp.dot_backfill_sync();

-- V0 vẫn chỉ ghi cột cũ.
INSERT INTO pg_temp.dot_backfill_orders (id, amount_cents)
VALUES (4, 800);
UPDATE pg_temp.dot_backfill_orders
SET amount_cents = 1500 WHERE id = 1;

-- Một lô tối đa hai hàng: chính xác là hai hàng lịch sử còn thiếu.
WITH batch AS (
    SELECT id FROM pg_temp.dot_backfill_orders
    WHERE id > 0 AND id <= 4
      AND amount_minor IS DISTINCT FROM amount_cents
    ORDER BY id LIMIT 2 FOR UPDATE
)
UPDATE pg_temp.dot_backfill_orders AS o
SET amount_minor = o.amount_cents
FROM batch AS b
WHERE o.id = b.id;

-- Chạy lại cùng phép gán: phải không còn hàng khác biệt để sửa.
UPDATE pg_temp.dot_backfill_orders
SET amount_minor = amount_cents
WHERE amount_minor IS DISTINCT FROM amount_cents;

-- Cổng dữ liệu: dừng bằng exception nếu bất biến chưa đạt.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_temp.dot_backfill_orders
        WHERE amount_minor IS DISTINCT FROM amount_cents
           OR amount_minor IS NULL OR amount_minor < 0
    ) THEN
        RAISE EXCEPTION 'Dữ liệu chưa đủ điều kiện sang S2';
    END IF;
END;
$$;

-- S2: bảng nhỏ nên kiểm tra trực tiếp; các phiên bản cầu nối ghi kép.
ALTER TABLE pg_temp.dot_backfill_orders
ADD CONSTRAINT dot_minor_nonnegative CHECK (amount_minor >= 0);
ALTER TABLE pg_temp.dot_backfill_orders
ALTER COLUMN amount_minor SET NOT NULL;
-- Đại diện một lần ghi của V1 hoặc V2; V2 đọc amount_minor.
UPDATE pg_temp.dot_backfill_orders
SET amount_cents = 75, amount_minor = 75 WHERE id = 2;

-- Cổng phiên bản của fixture: từ đây coi như đã loại hết V0 và V1.
-- S3: V2 và V3 cùng tồn tại; không còn được đọc cột cũ.
DROP TRIGGER dot_backfill_sync_trigger ON pg_temp.dot_backfill_orders;
DROP FUNCTION pg_temp.dot_backfill_sync();
ALTER TABLE pg_temp.dot_backfill_orders
ALTER COLUMN amount_cents DROP NOT NULL;

-- V3 chỉ ghi mới; V2 vẫn ghi kép nhưng đọc mới.
INSERT INTO pg_temp.dot_backfill_orders (id, amount_minor)
VALUES (5, 250);
INSERT INTO pg_temp.dot_backfill_orders (id, amount_cents, amount_minor)
VALUES (6, 400, 400);

-- Nhánh ngoại lệ: giá trị âm phải bị từ chối, hàng 7 không tồn tại.
DO $$
BEGIN
    BEGIN
        INSERT INTO pg_temp.dot_backfill_orders (id, amount_minor)
        VALUES (7, -1);
        RAISE EXCEPTION 'Fixture lỗi: đã chấp nhận số tiền âm';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'Đã từ chối số tiền âm theo dự kiến';
    END;
END;
$$;

-- Cổng S4 của fixture: coi như chỉ còn V3, đã hết cửa sổ rollback.
ALTER TABLE pg_temp.dot_backfill_orders DROP COLUMN amount_cents;
SELECT id, amount_minor
FROM pg_temp.dot_backfill_orders ORDER BY id;

ROLLBACK;
```

**Đầu ra dự kiến** của `SELECT` cuối, trước khi fixture bị rollback:

| id | amount_minor |
|---|---:|
| 1 | 1500 |
| 2 | 75 |
| 3 | 4999 |
| 4 | 800 |
| 5 | 250 |
| 6 | 400 |

Hàng 7 không được tạo; nhánh `check_violation` chỉ hoàn tác thao tác thử sai trong khối con, nên các hàng hợp lệ vẫn có thể được kiểm tra. Nếu kiểm tra số tiền âm không còn hoạt động, exception chủ động không bị nhánh đó bắt, khiến bài diễn tập thất bại thay vì báo đạt giả.

**Phân tích thiết kế:**

1. **Giữ cùng đơn vị và một nguồn sự thật.** Trong S1/S2, trigger chép từ cũ sang mới nên cả cập nhật V0 cũng được bảo vệ; giá trị 0 là hợp lệ, không phải tín hiệu “chưa backfill”.
2. **Chứng minh dữ liệu rồi mới đổi đọc.** Phép gán có điều kiện chạy lại an toàn; cổng `DO` kiểm tra từng hàng trước khi thêm `NOT NULL`. Việc script tới cuối không thay thế kiểm tra bất biến.
3. **Tách cổng dữ liệu khỏi cổng phiên bản.** Script chỉ mô phỏng việc loại V0/V1 và sau đó V2 bằng chú thích. Trong kế hoạch triển khai phải thay các giả định này bằng bằng chứng kiểm kê web, worker, cron và CLI, nếu không không được sang S3/S4.
4. **Xử lý cả hợp đồng insert.** Bỏ trigger và bỏ `NOT NULL` cột cũ trước insert V3 tránh việc ghi mới-only bị chặn hoặc bị ghi đè. Sau insert V3, hàng 5 chứng minh cột cũ không còn đủ dữ liệu để rollback về V1.
5. **Cô lập bài diễn tập.** Một giao dịch và đối tượng tạm giúp xem được toàn chuỗi mà không để lại schema. Đây là lựa chọn cho fixture nhỏ, **không phải** thiết kế backfill một giao dịch cho bảng lớn. Script không chứng minh hành vi cạnh tranh, checkpoint bền vững hay các chế độ khóa giữa hai phiên; các phần 7, 10 và 12 vẫn phải được lập kế hoạch riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Bật V2 ngay khi câu `ADD COLUMN` thành công | Schema có cột nhưng hàng lịch sử còn `NULL`; truy vấn mới có thể mất dữ liệu hoặc lỗi | Chỉ bật đọc mới sau đối soát `missing_rows = mismatched_rows = invalid_rows = 0` và xác nhận cơ chế ghi đang giữ bất biến |
| Chỉ backfill `WHERE amount_minor IS NULL` trong khi còn V0 không có trigger | V0 có thể thay đổi cột cũ sau khi cột mới đã được điền; giá trị mới khác nguồn nhưng không còn `NULL` | Hoặc loại hết V0 và bảo đảm ghi kép trước backfill, hoặc dùng cơ chế đồng bộ đã kiểm thử; đối soát bằng `IS DISTINCT FROM` |
| Ghi cột cũ rồi commit, sau đó mới ghi cột mới | Lỗi lần ghi thứ hai để lại hai giá trị khác nhau và bên đọc thấy trạng thái dở dang | Ghi hai cột trong một `UPDATE` hoặc một giao dịch; rollback toàn bộ khi một thao tác thất bại |
| Lưu checkpoint trước commit hoặc tăng cursor dù bị timeout | Lần chạy sau bỏ qua một lô chưa ghi thành công | Chỉ công nhận cursor sau commit; nếu dùng bảng checkpoint cùng DB thì cập nhật nó trong cùng giao dịch với lô |
| Thêm `SKIP LOCKED` rồi coi cursor lớn nhất là bằng chứng đủ hàng | Hàng ID nhỏ đang khóa bị bỏ lại trong khi cursor đã đi qua | Thiết kế sổ phân vùng/trạng thái hoặc lượt quét vét; chỉ hoàn tất khi đối soát không còn hàng sai, không chỉ khi vòng lặp hết lô |
| Đưa V3 vào S2 hoặc rollback S3 về V1 | Trigger có thể ghi đè giá trị mới; cột cũ bắt buộc làm insert lỗi; sau S3 dữ liệu cũ có thể rỗng | Chặn V3 tới S3, loại V0/V1 trước S3; từ khi V3 ghi, chọn V2 làm mức rollback tối thiểu |
| Bỏ cột cũ bằng `CASCADE` khi cron hoặc view còn tham chiếu | Mất phụ thuộc hoặc làm tiến trình chạy muộn lỗi dù web đã nâng cấp | Kiểm kê và thay từng phụ thuộc; chỉ bỏ cột khi còn V3 và hết cửa sổ rollback, để lỗi phụ thuộc chặn migration thay vì bỏ qua |
| Retry vô hạn một lô vi phạm ràng buộc | Lỗi dữ liệu không tự hết; vòng retry tạo tải và che nguyên nhân | Rollback, phân loại lỗi; chỉ retry lỗi tạm thời có giới hạn, dừng và báo vị trí lô khi lỗi ràng buộc lặp lại |

## Bài thực hành

Bốn bài độc lập sau dùng dữ kiện giả định, không cộng dồn trạng thái giữa các bài. Đầu ra là bản nháp SQL, bảng quyết định hoặc kế hoạch trên giấy; không yêu cầu chạy lệnh hay thay đổi hệ thống thật.

### Bài 1. Lập cổng tương thích từ số đo cụ thể

Một fixture đang ở S1, trigger cũ → mới còn hoạt động. V0 và V1 cùng chạy. Truy vấn trên primary trả `total_rows=6`, `missing_rows=2`, `mismatched_rows=2` và `invalid_rows=0`; hai hàng bị lệch chính là hai hàng còn `NULL`. Đội đề xuất bật V2 đọc mới, sau đó đưa V3 vào ngay.

**Yêu cầu đầu ra:** Lập bảng quyết định gồm V0, V1, V2 và V3 với cột “được phép chạy hiện tại”, “lý do” và “cổng còn thiếu”. Viết điều kiện dữ liệu cụ thể để đi từ S1 tới S2, rồi nêu vì sao đạt điều kiện đó vẫn chưa cho phép V3.

### Bài 2. Tính đường tiếp tục sau lỗi checkpoint

Một fixture S1 đã có trigger và không có ghi cạnh tranh. Năm hàng có ID `2, 5, 8, 13, 21`, `amount_cents` lần lượt `10, 0, 800, 1250, 600`; toàn bộ `amount_minor` ban đầu là `NULL`. Lệnh lô dùng đúng điều kiện khác biệt và thứ tự ID tại mục 7.2, `batch_size=2`, `high_water=21`, checkpoint lưu riêng ban đầu là `0`.

Lô đầu commit thành công nhưng tiến trình dừng trước khi lưu checkpoint. Các lô sau không gặp lỗi.

**Yêu cầu đầu ra:** Ghi ID đã sửa ở từng lô, cursor đọc lại khi khởi động, chuỗi checkpoint lưu thành công, trạng thái năm giá trị đích cuối cùng và kết quả số hàng thay đổi nếu chạy lại toàn lượt từ cursor `0`. Giải thích tại sao không dùng phép `amount_minor = amount_minor + amount_cents`.

### Bài 3. Phân tích timeout và ghi cũ đồng thời

Fixture độc lập ở S1 có hàng `id=9, amount_cents=100, amount_minor=NULL` và trigger đang hoạt động. Phiên A cập nhật `amount_cents=240` nhưng chưa commit. Phiên B bắt đầu lô backfill với `lock_timeout=500ms`, checkpoint đang lưu là `8`. Chỉ xét hai lịch giả định: A commit sau 100ms; hoặc A giữ khóa 900ms, lâu hơn giới hạn chờ của B. Sau đó không còn giao dịch cạnh tranh.

**Yêu cầu đầu ra:** Lập bảng cho hai lịch, ghi phản ứng của B, điều kiện tiến checkpoint, cách mở giao dịch retry và bất biến cuối cùng của hàng 9. Phân biệt kết luận suy ra từ hợp đồng với bằng chứng cần thử thật bằng hai phiên PostgreSQL trong fixture được phép.

### Bài 4. Hoàn thiện cổng phát hành và rollback

Một nhóm đang ở S2, đã đối soát đủ và trigger còn hiệu lực. Web và worker đều là V2; một cron V1 đang tạm dừng nhưng bộ lập lịch vẫn có thể khởi động lại nó. Công cụ nhập liệu V3 đã đóng gói nhưng chưa chạy. Cửa sổ rollback yêu cầu giữ phiên bản cầu nối cho tới khi kiểm thử insert mới-only và đọc mới đạt. Bảng chỉ chứa tiền USD như bài học.

**Yêu cầu đầu ra:** Viết kế hoạch tối thiểu năm bước từ hiện tại tới S4. Mỗi bước ghi hành động, bằng chứng được đi tiếp, phiên bản rollback tối thiểu và điều kiện phải dừng. Bao gồm cách chặn cron V1, thử insert của V2/V3 ở S3 và kiểm tra phụ thuộc trước khi bỏ cột. Không coi “đang tạm dừng” là “đã loại bỏ”.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Phiên bản | Được phép chạy hiện tại | Lý do | Cổng còn thiếu để chuyển bước |
|---|---|---|---|
| V0 | Có | Đọc cũ, trigger bảo vệ ghi cũ | Duy trì trigger và hợp đồng S1/S2 |
| V1 | Có | Đọc cũ, ghi kép | Không cần bật đọc mới; vẫn giữ nguyên tử đường ghi |
| V2 | Chưa bật đọc mới | Hai hàng chưa có giá trị mới | Backfill, đối soát đủ và hoàn tất S2 |
| V3 | Không | Trigger còn chép từ cũ, cột cũ vẫn bắt buộc | Loại V0/V1, sang S3 rồi mới cho ghi mới-only |

Điều kiện dữ liệu là `missing_rows=0`, `mismatched_rows=0`, `invalid_rows=0` trên nguồn kiểm chứng phù hợp; sau đó thêm/xác thực ràng buộc theo kế hoạch S2. `mismatched_rows=2` đã bao gồm hai hàng thiếu, không cộng thành bốn hàng lỗi. S2 vẫn duy trì hợp đồng cũ và trigger, nên đạt cổng dữ liệu không đồng nghĩa đạt cổng phiên bản cho V3.

**Bài 2.**

- Lô 1 sửa ID `2, 5` rồi commit; checkpoint bền vững vẫn là `0` do lỗi lưu.
- Khởi động lại đọc cursor `0`. Vì hai hàng trên đã bằng nguồn, truy vấn chọn `8, 13`, commit rồi lưu checkpoint `13`.
- Lô tiếp sửa ID `21`, commit rồi lưu checkpoint `21`; lô kế không chọn được hàng và kết thúc lượt quét.
- Chuỗi checkpoint thực sự lưu được là `0 → 13 → 21`; cursor `5` của lô đầu không được lưu. Không cần cố lùi hay ghi bù `5` khi đã biết lô sau commit tới `13`.
- Các giá trị đích theo thứ tự ID là `10, 0, 800, 1250, 600`. Chạy lại toàn lượt từ `0` thay đổi `0` hàng khi không có ghi cạnh tranh và trigger vẫn giữ đồng bộ.

An toàn đến từ phép gán từ nguồn cùng điều kiện phát hiện khác biệt, không chỉ từ checkpoint. Cộng lên giá trị đích vừa không xử lý đúng `NULL` ban đầu, vừa có thể cộng lặp khi retry; đó không phải phép đổi tên cùng đơn vị.

**Bài 3.**

| Lịch | Phản ứng của B | Checkpoint và retry | Kết quả ổn định cần đạt |
|---|---|---|---|
| A commit sau 100ms | Có thể tiếp tục sau khi khóa được nhả trong giới hạn; cần dùng giá trị hàng hiện hành | Chỉ tiến theo ID thực sự được chọn và commit; nếu truy vấn không còn hàng cần sửa thì không tự ghi cursor 9 | `amount_cents=240` và `amount_minor=240` |
| A giữ khóa 900ms | Nếu B đang chờ khóa hàng đó, lô bị lock timeout trước khi A commit | Rollback giao dịch B, giữ checkpoint `8`; chờ theo chính sách rồi mở giao dịch mới và đọc lại hàng | Sau commit A và xử lý lại hợp lệ, hai cột đều là `240` |

Trigger của A đã gán giá trị mới trong cùng giao dịch với cập nhật nguồn; B không được lấy bản sao `100` đã đọc từ trước để ghi trả. Tùy mức cô lập và việc đánh giá lại điều kiện truy vấn, hàng 9 có thể không còn cần sửa khi A commit, nên không suy diễn số hàng chọn từ mô tả khóa. Nếu gặp serialization failure thì cũng rollback và phân loại để retry bằng giao dịch mới. Bảng này là lập luận thiết kế; kiểm chứng chính xác thời điểm chờ, mã lỗi và số hàng trả về cần thử hai phiên PostgreSQL, không thể xác nhận bằng mock Python.

**Bài 4.**

| Bước | Hành động | Bằng chứng được đi tiếp | Rollback tối thiểu / điều kiện dừng |
|---|---|---|---|
| 1 | Nâng cron lên V2; vô hiệu hóa khả năng gọi artifact V1 và xử lý job cũ đang chờ | Danh sách web, worker, cron, CLI chỉ còn hợp đồng V2; không có job có thể khởi động V0/V1 | S2 còn tương thích V0 hoặc V1 nếu hợp đồng cũ nguyên vẹn; dừng nếu chưa kiểm soát được cron |
| 2 | Chuẩn bị rồi áp dụng S3: bỏ trigger và cho cột cũ nullable | Kiểm tra phụ thuộc/ràng buộc và kết quả DDL đúng S3; chưa cho công cụ V3 chạy sớm | Đặt mức mã tối thiểu V2; dừng nếu còn bất kỳ bên đọc cũ nào hoặc DDL thất bại |
| 3 | Thử insert/update của V2 và V3 trên fixture S3, rồi cho V3 tham gia theo kế hoạch | Cả hai đọc mới đúng, insert V3 không cần cột cũ, giá trị không âm và không thiếu | Chỉ về V2 khi V3 đã ghi; dừng khi có dữ liệu sai hoặc phát hiện đường đọc cũ |
| 4 | Đưa tất cả bên tham gia lên V3; giữ cột cũ qua cửa sổ rollback đã yêu cầu | Không còn artifact, job hay mapping chạy V2; kiểm thử đạt và cửa sổ rollback kết thúc | Khi còn S3 có thể về V2; dừng nếu chưa hết cửa sổ hoặc còn truy vấn nhắc cột cũ |
| 5 | Rà view, cron, ORM, báo cáo và tích hợp rồi bỏ cột cũ không dùng `CASCADE` | Phụ thuộc đã xử lý, chỉ V3 hoạt động; truy vấn/khởi động mới trên S4 đều đạt | Ở S4 chỉ về bản tương thích S4, không về V2; dừng và sửa kế hoạch nếu còn phụ thuộc |

Không cần lập tức xóa cột để chữa lỗi ứng dụng. Khi kiểm thử S3 chưa đạt, giữ trạng thái mở rộng hoặc sửa tiến theo hợp đồng còn an toàn; không bật lại đường đọc cũ sau khi đã có ghi V3.

</details>

## Câu hỏi tự kiểm tra

Với đúng fixture và các phiên bản đã định nghĩa, hãy giải quyết các tình huống độc lập sau:

1. Backfill đã quét hết tới `high_water`, nhưng còn một worker V0. Có thể bật V2 đọc mới khi đang ở S2 không? Nếu không có trigger và chỉ dựa vào việc V1 ghi kép thì câu trả lời thay đổi ra sao?
2. Một lô commit thành công nhưng lưu checkpoint thất bại. Lần chạy sau đọc lại cursor cũ. Điều gì bảo đảm dữ liệu không bị cộng tiền hai lần?
3. Đội triển khai muốn đưa V3 vào ngay sau khi thêm cột mới. Hãy chỉ ra hai vấn đề xảy ra khi trigger cũ → mới và ràng buộc `NOT NULL` của cột cũ vẫn còn.
4. S3 đã có hàng do V3 tạo, cột cũ là `NULL`. Một lỗi giao diện khiến đội muốn rollback về V1. Bạn chọn bản nào và vì sao?
5. Job dùng `SKIP LOCKED`, lưu cursor lớn nhất rồi kết thúc. Một hàng ID nhỏ đang bị giao dịch khác khóa suốt lượt quét. Tại sao kết luận “đã hoàn tất” chưa hợp lệ?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Trong fixture có trigger còn hiệu lực và dữ liệu/ràng buộc S2 đã được kiểm chứng, V0 có thể cùng tồn tại với V2. Không có trigger, một V0 ghi cũ-only có thể làm cột mới lỗi thời ngay sau backfill; chưa được bật đọc mới chỉ dựa trên kết quả quét trước đó.
2. Phép chuyển là gán lại từ nguồn và chỉ sửa hàng khác biệt, không phải cộng dồn. Checkpoint chỉ tiến sau commit, nên đọc lặp là chấp nhận được; bỏ qua một giao dịch chưa commit mới nguy hiểm.
3. Trigger có thể chép giá trị cũ đè lên ghi mới-only. Khi insert không cung cấp cột cũ bắt buộc, giao dịch cũng có thể lỗi. V3 cần S3 và phải loại các bên đọc cũ trước đó.
4. V2 là điểm rollback phù hợp của S3 vì nó đọc cột mới. V1 đọc cột cũ đã không còn đầy đủ; lỗi giao diện không làm thay đổi hợp đồng dữ liệu.
5. `SKIP LOCKED` cho phép bỏ qua hàng chưa xử lý. Cursor lớn nhất không chứng minh mọi ID nhỏ hơn đã hoàn tất; cần cơ chế theo dõi hoặc quét vét.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ nguồn sự thật, đơn vị cent, ý nghĩa `NULL` và tính không âm cho từng trạng thái S0–S4.
- [ ] Ma trận phiên bản/schema bao phủ V0–V3, có mức rollback tối thiểu tại S2, S3 và S4.
- [ ] Danh sách bên đọc/ghi gồm web, worker, cron, CLI, job retry và các phụ thuộc dữ liệu trong phạm vi quản lý.
- [ ] Cơ chế bảo vệ ghi cũ đã kiểm thử; không lấy fallback `COALESCE` làm bằng chứng chống dữ liệu lỗi thời.
- [ ] Backfill có phạm vi hữu hạn, điều kiện so sánh xét `NULL`, lô giới hạn và phép gán chạy lại an toàn.
- [ ] Checkpoint không thể tiến trước commit; có cách tiếp tục khi commit thành công nhưng lưu checkpoint thất bại.
- [ ] Timeout, deadlock hoặc commit chưa rõ kết quả có chính sách dừng/retry hữu hạn bằng giao dịch mới, không retry lỗi ràng buộc vô hạn.
- [ ] Cổng S2 kiểm chứng đủ số hàng thiếu, lệch, không hợp lệ bằng 0; ràng buộc hiện diện và miền dữ liệu đã được xử lý riêng.
- [ ] Cổng S3 chứng minh không còn V0/V1 có thể khởi động; insert V3 đã thử với trigger cũ bỏ đi và cột cũ nullable.
- [ ] Giới hạn tải, dấu hiệu tạm dừng, quyền tối thiểu và log không chứa bí mật được nêu thành điều kiện kiểm tra cụ thể trong kế hoạch.
- [ ] Cổng S4 kiểm tra hết cửa sổ rollback và hết tham chiếu cột cũ; không dùng `CASCADE` để né phụ thuộc.
- [ ] Fixture bao phủ bảng rỗng, giá trị 0, khoảng trống ID, chạy lại lô và ghi cạnh tranh; thử nghiệm chỉ dùng môi trường cục bộ được cho phép.

## Tổng kết

Nguyên tắc cốt lõi là **không để schema, dữ liệu và mã ứng dụng cùng nhảy sang trạng thái chỉ tương thích với tương lai**. Tạo các trạng thái trung gian có hợp đồng rõ ràng, giữ nguồn sự thật nhất quán, làm backfill có thể tiếp tục sau sự cố và chỉ thu gọn khi đã chứng minh không còn bên sử dụng cũ.

## Tài liệu tham khảo

- [PostgreSQL Documentation](https://www.postgresql.org/docs/)  
  Tra các chương SQL Commands về `ALTER TABLE`, `CREATE TRIGGER`, bảng tạm, khối `DO` và PL/pgSQL để kiểm tra cú pháp, khóa và xử lý ngoại lệ theo phiên bản PostgreSQL dùng trong fixture.
- [PostgreSQL: Concurrency Control](https://www.postgresql.org/docs/current/mvcc.html)  
  Tra mức cô lập, khóa hàng và cách giao dịch cạnh tranh ảnh hưởng tới truy vấn backfill; dùng khi thiết kế kiểm thử hai phiên và chính sách retry.
- [SQLAlchemy 2.0 Documentation](https://docs.sqlalchemy.org/en/20/)  
  Tra Core Connections and Transactions, `Engine.begin()`, `text()` và bind parameters để đặt biên commit/rollback đúng cho một lô Python.
- [Alembic Documentation](https://alembic.sqlalchemy.org/en/latest/)  
  Tra Cookbook và hướng dẫn migration dữ liệu để phân tách thay đổi schema có phiên bản khỏi backfill dài và phối hợp các bản ứng dụng cầu nối.
