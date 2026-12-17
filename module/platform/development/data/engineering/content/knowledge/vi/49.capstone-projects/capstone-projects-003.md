# Thu thập dữ liệu API theo lô với watermark và kiểm tra đầy đủ

## 1. Mục tiêu của dự án

Trong chương **Thực hành tổng hợp** của DATA_ENGINEERING, bạn sẽ thiết kế một luồng lấy dữ liệu đơn hàng từ API, lưu vào vùng dữ liệu đích và chứng minh rằng mỗi lần chạy đã lấy đủ dữ liệu trong phạm vi được cam kết.

Một pipeline chạy thành công về mặt kỹ thuật chưa chắc đã đúng. HTTP trả về 200, không có ngoại lệ và số dòng tăng lên vẫn chưa chứng minh rằng không có trang bị bỏ sót. Dự án này nối các kỹ năng về thu thập theo lô, kiểm tra chất lượng, điều phối, theo dõi nguồn gốc và vận hành DataOps với một nguyên tắc quan trọng:

> Chỉ xác nhận tiến độ sau khi dữ liệu của cửa sổ đã được thu thập, kiểm tra và ghi nhận an toàn.

Sau bài học, bạn cần làm được:

- Phân biệt watermark của nguồn với thời điểm máy chạy tác vụ.
- Chọn ranh giới cửa sổ không làm mất các bản ghi cùng timestamp.
- Xử lý phân trang, đọc lại và dữ liệu đến muộn trong một hợp đồng nguồn cụ thể.
- Kiểm tra số lượng, nội dung và tính hợp lệ trước khi công bố dữ liệu.
- Ghi dữ liệu và cập nhật checkpoint theo một cơ chế commit rõ ràng.
- Đưa ra bằng chứng kiểm thử, bản ghi vận hành và giới hạn của kết luận “đã đầy đủ”.

Bài thực hành dùng API mô phỏng và SQLite cục bộ. Không cần tài khoản cloud, token thật hay dữ liệu khách hàng. Trong kiến trúc kho dữ liệu hoặc lakehouse, phần SQLite có thể được thay bằng bảng staging, bảng đích và bảng điều khiển tương ứng.

## 2. Bài toán và hợp đồng dữ liệu

### 2.1. Bối cảnh nghiệp vụ

Một ứng dụng bán hàng cung cấp API để lấy trạng thái hiện tại của các đơn hàng. Mỗi 5 phút, hệ thống phân tích cần cập nhật bảng đơn hàng để xây dựng báo cáo doanh thu.

Mỗi bản ghi có các trường:

| Trường | Kiểu trong bài | Ý nghĩa |
|---|---|---|
| `order_id` | Số nguyên dương | Khóa đơn hàng, không thay đổi |
| `updated_at` | Chuỗi UTC đến giây | Thời điểm phiên bản nguồn được cập nhật |
| `revision` | Số nguyên dương | Phiên bản tăng dần của từng đơn |
| `amount_vnd` | Số nguyên không âm | Giá trị đơn tính bằng đồng Việt Nam |
| `status` | Chuỗi | `new`, `paid` hoặc `cancelled` |

Dùng số nguyên đồng Việt Nam thay vì số thực để tránh sai khác do biểu diễn thập phân. Chuỗi thời gian trong toàn bộ ví dụ có định dạng cố định `YYYY-MM-DDTHH:MM:SSZ`. Chính giả định chuẩn hóa này cho phép so sánh chuỗi thời gian theo thứ tự thời gian trong mã minh họa.

### 2.2. Hợp đồng API bắt buộc phải nêu rõ

Bài này giả định nguồn hỗ trợ:

1. **Snapshot bất biến:** một `snapshot_id` xác định tập dữ liệu không thay đổi trong suốt lần đọc.
2. **Bộ lọc nhất quán:** lấy các dòng có `lower < updated_at <= upper`; manifest và mọi trang dùng cùng snapshot, cùng bộ lọc.
3. **Thứ tự ổn định:** sắp xếp theo `(updated_at, order_id)`. Snapshot trạng thái hiện tại chỉ có một dòng cho mỗi `order_id`.
4. **Cursor gắn với snapshot:** cursor không được mang sang snapshot khác.
5. **Manifest của nguồn:** có tổng số dòng và SHA-256 của tập bản ghi đã chuẩn hóa theo đúng quy ước chung.
6. **Phiên bản có thứ tự:** `revision` tăng khi nội dung thay đổi; `updated_at` không giảm. Nếu nhiều phiên bản chung một giây, revision phân biệt phiên bản mới hơn.
7. **Khả năng đọc lại:** nguồn cho phép đọc lại một khoảng thời gian cũ, với lịch sử khả dụng đủ dài cho retry và backfill.

Manifest phải do phía nguồn cung cấp trên snapshot, không phải số đếm mà phía thu thập tự tính từ các trang nó vừa nhận. Tự đếm lại chính dữ liệu đã nhận không tạo ra một bằng chứng độc lập về các trang còn thiếu.

Nếu API thực tế không đáp ứng hợp đồng này, hãy ghi rõ phần bảo đảm bị mất. Không tự giả định có snapshot hoặc manifest chỉ vì API có trường `total`.

### 2.3. Phạm vi và giới hạn

Đây là đồng bộ **trạng thái hiện tại**, không phải lưu mọi sự kiện thay đổi. Nếu một đơn đổi trạng thái ba lần giữa hai lần chạy, API có thể chỉ trả về phiên bản cuối. Muốn giữ đầy đủ lịch sử thay đổi, cần change feed, CDC hoặc endpoint lịch sử với khóa sự kiện riêng.

Bài này chưa xử lý xóa vật lý. Nếu một đơn biến mất khỏi API thì không thể suy ra ngay rằng cần xóa nó ở đích. Một triển khai có xóa cần hợp đồng tombstone, sự kiện xóa hoặc đối soát toàn bộ theo lịch.

## 3. Watermark và cách chọn cửa sổ

Gọi:

- `W`: mốc trên cuối cùng đã commit thành công.
- `H`: mốc trên cố định của lần chạy mới.
- `Δ`: khoảng đọc chồng để bắt lại dữ liệu đến muộn.
- `L = W - Δ`: mốc dưới thực tế dùng để truy vấn.

Cửa sổ mỗi lần đọc là:

```text
L < updated_at <= H
```

Trong bài, `Δ = 5 phút`. Nếu không cần đọc chồng, cửa sổ kế tiếp là `(W, H]`: dấu mở phía dưới và dấu đóng phía trên giúp nối các cửa sổ mà không có lỗ hổng tại ranh giới.

### 3.1. Vì sao không dùng thời điểm chạy xong?

Giả sử tác vụ bắt đầu lúc 00:10 nhưng kết thúc lúc 00:12. Nếu đặt watermark thành 00:12 dù API chỉ được đọc đến 00:10, khoảng 00:10–00:12 sẽ bị đánh dấu đã xử lý dù chưa hề được đọc.

Phải chốt `H` trước khi lấy trang đầu tiên và giữ nguyên đến hết lần chạy. Trong sản xuất, có thể chọn `H = thời_gian_nguồn - độ_trễ_an_toàn` nếu nguồn có độ trễ hiển thị. Nguồn thời gian, múi giờ và độ trễ an toàn phải thuộc hợp đồng vận hành.

Không lấy timestamp lớn nhất trong trang cuối để thay thế `H`. Khi cửa sổ không có dòng nào, một manifest hợp lệ vẫn có thể chứng minh cửa sổ đó rỗng và cho phép commit `H`.

### 3.2. Nhiều dòng cùng timestamp

Giả sử hai đơn 101 và 102 đều có `updated_at = 00:01:00`. Nếu trang đầu kết thúc ở đơn 101, truy vấn trang tiếp bằng `updated_at > 00:01:00` sẽ bỏ đơn 102.

Có hai lựa chọn phù hợp:

- Dùng cursor opaque do API cung cấp, được giữ ổn định trong snapshot.
- Nếu API quy định keyset pagination, dùng cặp khóa `(updated_at, order_id)`, không chỉ timestamp.

Thứ tự sắp xếp ổn định không tự tạo ra snapshot. Nếu nội dung nguồn vẫn thay đổi giữa các trang, kể cả keyset pagination cũng có thể không đại diện cho một thời điểm nhất quán.

### 3.3. Watermark không phải lời hứa về dữ liệu tương lai

Một đơn được cập nhật lúc 00:08:30 nhưng chỉ hiển thị trên API lúc 00:11 sẽ không nằm trong snapshot lấy lúc 00:10. Khi chạy đến 00:15, đọc lại từ 00:05 sẽ thu được đơn đó.

Tuy nhiên, nếu dòng chỉ xuất hiện khi timestamp của nó đã nằm ngoài khoảng đọc chồng, pipeline vẫn có thể bỏ sót. Vì vậy:

- Chọn `Δ` theo giới hạn trễ hiển thị đã thỏa thuận hoặc đã đo, cộng biên an toàn.
- Theo dõi phân bố độ trễ; cảnh báo khi vượt giới hạn.
- Có tác vụ đối soát hoặc backfill cho dữ liệu nằm ngoài cửa sổ.
- Nếu nguồn có change sequence tăng theo thứ tự commit, cân nhắc dùng sequence làm checkpoint thay cho timestamp.

“Đầy đủ” trong bài có nghĩa là đầy đủ **so với snapshot và bộ lọc được manifest mô tả**, không có nghĩa đã biết mọi thay đổi sẽ xuất hiện trong tương lai.

## 4. Bộ dữ liệu thực hành

Các thời điểm dưới đây đều thuộc ngày 01/01/2026, múi giờ UTC.

### Snapshot A: mốc trên 00:10:00

| order_id | updated_at | revision | amount_vnd | status |
|---|---|---:|---:|---|
| 101 | 00:01:00 | 1 | 100000 | paid |
| 102 | 00:01:00 | 1 | 200000 | paid |
| 103 | 00:04:00 | 1 | 150000 | paid |
| 104 | 00:09:30 | 1 | 50000 | paid |

Checkpoint ban đầu là 00:00:00. Cửa sổ có đọc chồng bắt đầu từ 23:55:00 của ngày trước. Với kích thước trang 1, hai đơn chung timestamp buộc phải được đọc qua hai trang khác nhau.

### Snapshot B: mốc trên 00:15:00

Snapshot B vẫn có các đơn 102, 103 và 104 như trước; đơn 101 được cập nhật và xuất hiện thêm hai đơn:

| order_id | updated_at | revision | amount_vnd | status | Ý nghĩa |
|---|---|---:|---:|---|---|
| 101 | 00:12:00 | 2 | 120000 | paid | Bản cập nhật của đơn cũ |
| 105 | 00:08:30 | 1 | 300000 | paid | Đến muộn, chỉ hiển thị sau snapshot A |
| 106 | 00:14:00 | 1 | 80000 | new | Đơn mới |

Với checkpoint 00:10:00 và `Δ = 5 phút`, lần chạy B đọc bốn dòng: 105, 104, 101 và 106 theo thứ tự thời gian. Dòng 104 được đọc lại có chủ đích. Bảng đích phải cập nhật đơn 101, không chèn thêm một đơn 101 thứ hai.

### Yêu cầu trước khi xem phần tự đối chiếu

1. Vẽ các cửa sổ của hai lần chạy.
2. Dự đoán dữ liệu sẽ thiếu nếu đặt `Δ = 0`.
3. Nêu vì sao `COUNT(*) = 4` không đủ để kết luận trang nào cũng đúng.
4. Thiết kế hành vi khi nhận đủ trang nhưng checksum không khớp.
5. Mô tả trạng thái đích và checkpoint nếu tiến trình dừng trước hoặc trong commit.
6. Tính số đơn và tổng giá trị sau A, sau B và sau khi chạy lại B.
7. Phân biệt tổng giá trị các dòng được đọc trong B với tổng giá trị trạng thái hiện tại của bảng đích.

## 5. Thiết kế luồng xử lý và điểm commit

```mermaid
flowchart TD
    A[Đọc checkpoint W] --> B[Chốt H và snapshot]
    B --> C[Lấy manifest cho cửa sổ]
    C --> D[Đọc đủ các trang vào staging]
    D --> E[Kiểm tra schema, khóa, biên, count và digest]
    E -->|Không đạt| F[Ghi lỗi, giữ nguyên W]
    E -->|Đạt| G[Merge theo khóa và phiên bản]
    G --> H[Ghi audit và checkpoint trong cùng giao dịch]
    H --> I[Commit, công bố kết quả]
```

### 5.1. Thu thập không đồng nghĩa công bố

Không nên đẩy từng trang trực tiếp vào bảng báo cáo rồi đánh dấu “thành công” dù trang tiếp theo có thể lỗi.

Thiết kế tách hai phần:

- **Thu thập:** ghi raw hoặc staging theo `run_id`, bảo toàn các trang đã lấy và nguồn gốc snapshot.
- **Công bố:** sau khi kiểm tra, merge vào bảng phục vụ phân tích và commit checkpoint.

Ví dụ cục bộ giữ staging trong bộ nhớ để dễ theo dõi. Triển khai lớn cần staging bền vững, danh sách file/trang, checksum và chính sách dọn dẹp. Đừng tải toàn bộ tập lớn vào RAM.

### 5.2. Hai trạng thái không được tách rời

Trong ví dụ, dữ liệu đích, audit và checkpoint cùng nằm trong SQLite nên có thể commit chung một giao dịch.

Nếu dữ liệu ở object storage còn checkpoint ở một hệ thống khác, một giao dịch SQLite không giải quyết được tính nguyên tử giữa hai nơi. Khi đó có thể dùng:

- Các file bất biến theo `run_id`.
- Một manifest công bố hoặc cơ chế commit của table format.
- Trạng thái run có thể phục hồi và thao tác merge lặp lại an toàn.
- Quy tắc reader chỉ nhìn thấy phiên bản đã công bố.

Đừng quảng cáo “exactly-once” chỉ vì có retry. Việc đọc có thể xảy ra nhiều lần; điều cần chứng minh ở đây là kết quả trạng thái đích không bị nhân đôi và checkpoint không vượt dữ liệu đã được chấp nhận.

### 5.3. Kiểm tra đồng thời

Hai worker cùng đọc một checkpoint có thể tranh nhau công bố hai kết quả khác nhau. Dùng một trong các cơ chế khóa theo nguồn, lease có thời hạn, hoặc compare-and-swap checkpoint.

Mã bên dưới dùng khóa ghi SQLite trong giai đoạn commit và kiểm tra checkpoint chưa thay đổi. Tác vụ thua cuộc phải bỏ kết quả chưa công bố và lập lại cửa sổ từ checkpoint mới, không ghi đè tiến độ của tác vụ thắng.

## 6. Mã tham khảo cục bộ

Mã sau chỉ dùng thư viện chuẩn Python và dữ liệu giả lập. Lưu thành một script trong thư mục thực hành riêng, rồi tự chạy nếu muốn. Script tạo cơ sở dữ liệu trong bộ nhớ, không gọi API mạng và không sửa dữ liệu thật.

Hàm `digest` là quy ước canonical hóa **riêng của bài**: sắp xếp theo `(updated_at, order_id)`, giữ đầy đủ năm trường, JSON có thứ tự khóa cố định và không có khoảng trắng thừa. Trong một API thật, hai bên phải thống nhất quy ước này; không băm nguyên văn response JSON nếu thứ tự khóa hoặc khoảng trắng có thể thay đổi.

```python
import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone

FMT = "%Y-%m-%dT%H:%M:%SZ"
INITIAL = "2026-01-01T00:00:00Z"
FIELDS = {"order_id", "updated_at", "revision", "amount_vnd", "status"}


def parse_ts(value):
    dt = datetime.strptime(value, FMT).replace(tzinfo=timezone.utc)
    if dt.strftime(FMT) != value:
        raise ValueError("Timestamp không đúng định dạng chuẩn")
    return dt


def digest(rows):
    ordered = sorted(rows, key=lambda r: (r["updated_at"], r["order_id"]))
    payload = json.dumps(
        ordered, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def row(order_id, clock, revision, amount_vnd, status="paid"):
    return dict(
        order_id=order_id,
        updated_at="2026-01-01T" + clock + "Z",
        revision=revision,
        amount_vnd=amount_vnd,
        status=status,
    )


A = [
    row(101, "00:01:00", 1, 100000),
    row(102, "00:01:00", 1, 200000),
    row(103, "00:04:00", 1, 150000),
    row(104, "00:09:30", 1, 50000),
]
B = [
    row(101, "00:12:00", 2, 120000),
    A[1], A[2], A[3],
    row(105, "00:08:30", 1, 300000),
    row(106, "00:14:00", 1, 80000, "new"),
]


class MockAPI:
    def __init__(self):
        self.snapshots = {"A": A, "B": B}
        self.upper = {
            "A": "2026-01-01T00:10:00Z",
            "B": "2026-01-01T00:15:00Z",
        }

    def window(self, snapshot, lower, upper):
        if upper != self.upper[snapshot]:
            raise ValueError("Mốc trên không thuộc snapshot")
        return sorted(
            [dict(r) for r in self.snapshots[snapshot]
             if lower < r["updated_at"] <= upper],
            key=lambda r: (r["updated_at"], r["order_id"]),
        )

    def manifest(self, snapshot, lower, upper):
        rows = self.window(snapshot, lower, upper)
        return {"count": len(rows), "sha256": digest(rows)}

    def page(self, snapshot, lower, upper, cursor=None, page_size=1):
        # Cursor chỉ có nghĩa bên trong snapshot hiện tại.
        # Offset an toàn ở đây vì tập snapshot không thay đổi.
        rows = self.window(snapshot, lower, upper)
        offset = 0
        if cursor is not None:
            prefix, raw_offset = cursor.split(":", 1)
            if prefix != snapshot:
                raise ValueError("Cursor thuộc snapshot khác")
            offset = int(raw_offset)
        if page_size < 1 or not 0 <= offset <= len(rows):
            raise ValueError("Tham số phân trang không hợp lệ")
        end = min(offset + page_size, len(rows))
        next_cursor = snapshot + ":" + str(end) if end < len(rows) else None
        return rows[offset:end], next_cursor


def prepare_db():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            updated_at TEXT NOT NULL,
            revision INTEGER NOT NULL,
            amount_vnd INTEGER NOT NULL,
            status TEXT NOT NULL
        );
        CREATE TABLE checkpoint (
            stream TEXT PRIMARY KEY,
            watermark TEXT NOT NULL
        );
        CREATE TABLE audit (
            run_id TEXT PRIMARY KEY,
            snapshot_id TEXT NOT NULL,
            lower_bound TEXT NOT NULL,
            upper_bound TEXT NOT NULL,
            row_count INTEGER NOT NULL,
            payload_sha256 TEXT NOT NULL
        );
    """)
    db.execute(
        "INSERT INTO checkpoint VALUES (?, ?)", ("orders", INITIAL)
    )
    db.commit()
    return db


def validate(rows, lower, upper, manifest):
    ids = set()
    for r in rows:
        if set(r) != FIELDS:
            raise ValueError("Sai tập trường")
        if type(r["order_id"]) is not int or r["order_id"] <= 0:
            raise ValueError("Khóa không hợp lệ")
        if r["order_id"] in ids:
            raise ValueError("Lặp khóa trong snapshot trạng thái hiện tại")
        ids.add(r["order_id"])
        if type(r["revision"]) is not int or r["revision"] < 1:
            raise ValueError("Revision không hợp lệ")
        if type(r["amount_vnd"]) is not int or r["amount_vnd"] < 0:
            raise ValueError("Số tiền không hợp lệ")
        if r["status"] not in {"new", "paid", "cancelled"}:
            raise ValueError("Trạng thái không hợp lệ")
        parse_ts(r["updated_at"])
        if not lower < r["updated_at"] <= upper:
            raise ValueError("Dòng nằm ngoài cửa sổ")
    if len(rows) != manifest["count"]:
        raise ValueError("Không đủ số dòng theo manifest")
    if digest(rows) != manifest["sha256"]:
        raise ValueError("Nội dung không khớp manifest")


def run_batch(db, api, snapshot, overlap_minutes=5, fail_before_commit=False):
    if overlap_minutes < 0:
        raise ValueError("Khoảng đọc chồng không được âm")
    old_w = db.execute(
        "SELECT watermark FROM checkpoint WHERE stream = 'orders'"
    ).fetchone()[0]
    upper = api.upper[snapshot]
    if parse_ts(upper) < parse_ts(old_w):
        raise ValueError("Không được làm lùi checkpoint")
    lower = (
        parse_ts(old_w) - timedelta(minutes=overlap_minutes)
    ).strftime(FMT)

    manifest = api.manifest(snapshot, lower, upper)
    staged, cursor, visited = [], None, set()
    while True:
        if cursor in visited:
            raise ValueError("API lặp cursor")
        visited.add(cursor)
        page, next_cursor = api.page(snapshot, lower, upper, cursor)
        if not page and next_cursor is not None:
            raise ValueError("Trang rỗng nhưng vẫn báo còn trang")
        staged.extend(page)
        if next_cursor is None:
            break
        cursor = next_cursor

    validate(staged, lower, upper, manifest)
    run_id = uuid.uuid4().hex
    db.execute("BEGIN IMMEDIATE")
    try:
        current = db.execute(
            "SELECT watermark FROM checkpoint WHERE stream = 'orders'"
        ).fetchone()[0]
        if current != old_w:
            raise RuntimeError("Checkpoint đã đổi bởi worker khác")

        for r in staged:
            prior = db.execute(
                "SELECT updated_at, revision, amount_vnd, status "
                "FROM orders WHERE order_id = ?", (r["order_id"],)
            ).fetchone()
            incoming = (
                r["updated_at"], r["revision"], r["amount_vnd"], r["status"]
            )
            if prior is not None:
                if incoming[:2] == prior[:2] and incoming != prior:
                    raise ValueError("Cùng phiên bản nhưng khác nội dung")
                # Không cho bản đọc lại cũ ghi đè bản mới.
                if incoming[:2] <= prior[:2]:
                    continue
                # Theo hợp đồng, revision phải tăng ở bản mới.
                if r["revision"] <= prior[1]:
                    raise ValueError("Nguồn vi phạm thứ tự phiên bản")
            db.execute(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(order_id) DO UPDATE SET "
                "updated_at=excluded.updated_at, revision=excluded.revision, "
                "amount_vnd=excluded.amount_vnd, status=excluded.status",
                (r["order_id"],) + incoming,
            )

        db.execute(
            "INSERT INTO audit VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, snapshot, lower, upper, len(staged), manifest["sha256"]),
        )
        db.execute(
            "UPDATE checkpoint SET watermark = ? WHERE stream = 'orders'",
            (upper,),
        )
        if fail_before_commit:
            raise RuntimeError("Lỗi giả lập ngay trước commit")
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"read_rows": len(staged), "watermark": upper}


def summary(db):
    return db.execute(
        "SELECT COUNT(*), COALESCE(SUM(amount_vnd), 0) FROM orders"
    ).fetchone()


if __name__ == "__main__":
    db, api = prepare_db(), MockAPI()
    print("A:", run_batch(db, api, "A"), summary(db))

    try:
        run_batch(db, api, "B", fail_before_commit=True)
    except RuntimeError as exc:
        print("Lỗi có chủ đích:", exc)
    assert summary(db) == (4, 500000)
    assert db.execute(
        "SELECT watermark FROM checkpoint WHERE stream = 'orders'"
    ).fetchone()[0] == "2026-01-01T00:10:00Z"
    assert db.execute("SELECT COUNT(*) FROM audit").fetchone()[0] == 1

    print("B:", run_batch(db, api, "B"), summary(db))
    assert summary(db) == (6, 900000)
    print("Đọc lại B:", run_batch(db, api, "B"), summary(db))
    assert summary(db) == (6, 900000)
    db.close()
```

### 6.1. Những điều ví dụ chủ động đơn giản hóa

- API giả lập tạo manifest từ bộ dữ liệu nguồn có sẵn. Trong thực tế, phía thu thập không được truy cập toàn bộ nguồn để tự giả làm manifest độc lập.
- Cursor của ví dụ chứa offset vì snapshot là bất biến. Offset trên dữ liệu sống có thể bị lệch khi có thêm hoặc xóa dòng.
- Chưa có timeout, retry HTTP, giới hạn trang, hết hạn snapshot hoặc lưu raw bền vững.
- Checkpoint có cùng giá trị khi đọc lại B. Audit vẫn thêm một run mới để lưu dấu lần kiểm tra; bảng đơn không tăng số dòng.
- Giao dịch chỉ bảo vệ các bảng trong cùng cơ sở dữ liệu, không bao gồm một object store hoặc dịch vụ bên ngoài.

Không xem mã ngắn này là một client API tổng quát có thể đưa thẳng vào production.

## 7. Chứng minh tính đầy đủ theo từng lớp

Một kiểm tra đơn lẻ thường không đủ. Hãy phân biệt các lớp sau:

| Lớp kiểm tra | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Phạm vi | Có đọc đúng nguồn và đúng cửa sổ không? | snapshot, lower, upper, phiên bản hợp đồng |
| Phân trang | Có đi tới trạng thái kết thúc hợp lệ không? | Chuỗi cursor, số trang, không lặp cursor |
| Cấu trúc | Có diễn giải được dữ liệu không? | Schema, kiểu dữ liệu, miền giá trị |
| Định danh | Có bản ghi trùng không mong muốn không? | Kiểm tra khóa trong snapshot |
| Đủ dòng | Số dòng có đúng với nguồn không? | Count độc lập của manifest |
| Đúng nội dung | Có bị thiếu một dòng nhưng lặp hoặc thay một dòng khác không? | Digest với canonical hóa thống nhất |
| Công bố | Dữ liệu và checkpoint có cùng trạng thái commit không? | Giao dịch hoặc manifest commit |
| Lịch sử | Có thay đổi đến muộn ngoài cửa sổ không? | Đối soát rộng hơn, change feed hoặc backfill |

Count có thể khớp dù tập dữ liệu sai. Ví dụ thay dòng 105 bằng một bản sao khác của dòng 104 vẫn có bốn dòng. Kiểm tra khóa có thể bắt một số kiểu trùng; digest giúp nhận ra các sai khác nội dung còn lại.

Digest không làm mạnh hơn hợp đồng của nguồn. Nếu manifest và endpoint cùng bỏ sót một nhóm đơn do chung một bộ lọc sai, hai bên vẫn có thể khớp. Khi nghiệp vụ đòi hỏi bảo đảm cao hơn, cần tổng kiểm soát từ hệ thống gốc hoặc đối soát độc lập, không chỉ một endpoint khác dùng chung lỗi.

Một cửa sổ rỗng cũng cần manifest có count bằng 0 và digest của danh sách rỗng. Không coi “không nhận được trang” do timeout là tương đương “nguồn không có dữ liệu”.

## 8. Retry, giới hạn API và phục hồi

### 8.1. Lỗi tạm thời

Với timeout, một số lỗi 5xx hoặc HTTP 429, client có thể retry theo hợp đồng của API:

- Đặt timeout hữu hạn cho từng request.
- Tôn trọng `Retry-After` khi có và hợp lệ.
- Dùng backoff có jitter, giới hạn số lần thử và tổng thời gian.
- Retry cùng snapshot, cùng bộ lọc và cùng cursor.
- Nếu chưa biết response có đầy đủ hay không, không nối một phần body vào staging như một trang hoàn chỉnh.

Không retry vô hạn mọi lỗi 4xx. Token hết hạn, thiếu quyền và bộ lọc không hợp lệ cần được xử lý theo loại lỗi, không che bằng vòng lặp.

### 8.2. Snapshot hoặc cursor hết hạn

Nếu snapshot hết hạn giữa chừng, không tiếp tục bằng một snapshot mới rồi ghép nửa dữ liệu cũ với nửa dữ liệu mới.

Đánh dấu run cũ thất bại, giữ nguyên checkpoint và bắt đầu lại với snapshot mới theo hợp đồng nguồn. Nếu staging bền vững, giữ nó để điều tra hoặc dọn theo chính sách, nhưng không công bố một tập dữ liệu trộn snapshot.

### 8.3. Ma trận điểm dừng

| Điểm dừng | Trạng thái được chấp nhận | Cách tiếp tục |
|---|---|---|
| Trước khi lấy manifest | Checkpoint cũ, đích cũ | Tạo lần chạy mới |
| Giữa các trang | Staging chưa đủ, checkpoint cũ | Resume đúng snapshot nếu còn hiệu lực, hoặc đọc lại |
| Sau kiểm tra, trước commit | Chưa công bố dữ liệu mới | Chạy lại an toàn |
| Trong giao dịch, chưa commit | Dữ liệu, audit và checkpoint cùng rollback | Đọc lại từ checkpoint cũ |
| Commit thành công nhưng mất phản hồi | Kết quả có thể đã tồn tại | Đọc checkpoint/audit, không đoán là thất bại |
| Sau commit, trước gửi thông báo | Kết quả đã công bố | Chỉ gửi lại thông báo, không lùi checkpoint |

Một tiến trình bị dừng không phải lúc nào cũng nhận được ngoại lệ để tự rollback. Khi khởi động lại, dựa vào trạng thái bền vững của cơ sở dữ liệu và audit, không dựa vào biến trong bộ nhớ.

## 9. Kế hoạch kiểm thử phải nộp

Hãy bổ sung kiểm thử trên API giả lập, mỗi ca dùng cơ sở dữ liệu mới trừ khi cố ý kiểm tra chuỗi chạy.

| Ca kiểm thử | Thao tác | Kết quả bắt buộc |
|---|---|---|
| Cùng timestamp | Kích thước trang bằng 1 ở A | Có cả 101 và 102 |
| Đọc chồng | Chạy A rồi B với Δ = 5 phút | Thu được 105, không nhân đôi 104 |
| Không đọc chồng | Chạy A rồi B với Δ = 0 | Thiếu 105; phải giải thích giới hạn này |
| Thiếu trang | Bỏ một dòng khỏi response nhưng giữ manifest gốc | Kiểm tra thất bại; checkpoint không đổi |
| Sai nội dung | Đổi số tiền một dòng sau khi tạo manifest | Digest không khớp dù count đúng |
| Cursor lặp | Trả lại cursor đã thấy | Dừng, không treo vô hạn |
| Dữ liệu sai | Đưa amount âm hoặc timestamp sai định dạng | Không công bố |
| Thất bại trước commit | Dùng cờ lỗi giả lập ở B | Đích, audit và checkpoint giữ như sau A |
| Retry sau thất bại | Chạy lại B bình thường | Kết quả đúng, không nhân đôi |
| Đọc lại sau thành công | Chạy B thêm một lần | Số đơn và số tiền không đổi |
| Cửa sổ rỗng | Snapshot riêng có manifest rỗng hợp lệ | Có thể tiến checkpoint đến H |
| Hai worker | Thay checkpoint trước giai đoạn commit | Worker dùng checkpoint cũ bị từ chối |
| Phiên bản mâu thuẫn | Cùng id, timestamp, revision nhưng khác payload | Báo lỗi, không âm thầm ghi đè |
| Trễ ngoài Δ | Thêm dòng với timestamp nhỏ hơn hoặc bằng L | Nêu rõ không được bảo đảm; dùng đối soát/backfill |

Để kiểm thử “thiếu trang” và “sai nội dung”, hãy tạo manifest trước, sau đó chỉ làm hỏng các response trang. Nếu sửa cả dữ liệu nguồn lẫn manifest để chúng vẫn khớp nhau, bạn chưa kiểm tra được cơ chế phát hiện mất dữ liệu khi truyền.

Ngoài ra, kiểm tra hai biên: dòng có timestamp đúng bằng `L` phải bị loại; dòng bằng `H` phải được lấy. Với đọc chồng, phải xem việc loại biên dưới trong quan hệ với cam kết trễ của nguồn, không coi số phút overlap là một phép bảo đảm tuyệt đối.

## 10. Vận hành, quan sát và nguồn gốc dữ liệu

### 10.1. Audit mỗi lần chạy

Bản audit thực tế nên lưu:

- `run_id`, nguồn, phiên bản client và phiên bản hợp đồng dữ liệu.
- `snapshot_id`, checkpoint trước chạy, lower, upper và khoảng đọc chồng.
- Thời điểm bắt đầu/kết thúc, trạng thái và loại lỗi.
- Số trang, số request, số retry, số dòng nhận và count theo manifest.
- Digest nguồn, digest đã tính và đường dẫn raw/staging.
- Số dòng thêm mới, cập nhật, giữ nguyên, bị từ chối.
- Checkpoint sau commit và tham chiếu bản công bố.

Mã mẫu chỉ lưu audit thành công. Khi mở rộng, hãy có nhật ký run thất bại riêng, vì audit thành công nằm trong giao dịch sẽ rollback khi lần chạy lỗi.

Không log token hoặc response chứa dữ liệu cá nhân chưa được che. Dùng secret manager hoặc biến môi trường cho thông tin xác thực khi thay API mô phỏng bằng API thật.

### 10.2. Chỉ số và cảnh báo

Các chỉ số hữu ích gồm:

- Độ trễ watermark so với đồng hồ nguồn, sau khi tính độ trễ an toàn.
- Thời lượng run so với chu kỳ 5 phút.
- Số lần 429, timeout, retry và hết hạn snapshot.
- Chênh lệch count, checksum mismatch và tỷ lệ dòng không hợp lệ.
- Số dòng đọc lại so với số dòng thực sự thay đổi.
- Số run thất bại liên tiếp và thời gian từ lần commit gần nhất.

“Không có dữ liệu” là một trạng thái có thể bình thường. “Không có run thành công trong 30 phút” lại là vấn đề khác. Cảnh báo nên dựa trên SLA của nguồn và nhu cầu báo cáo, không chỉ dựa trên count bằng 0.

### 10.3. Tích hợp với hệ sinh thái dữ liệu

Trong kho dữ liệu hoặc lakehouse:

- Tầng raw lưu response bất biến, ranh giới cửa sổ và manifest theo run.
- Tầng chuẩn hóa merge theo khóa và phiên bản, kiểm tra schema và chất lượng.
- Tầng mô hình phân tích phục vụ truy vấn nghiệp vụ; dbt có thể kiểm tra unique, not null và quy tắc nghiệp vụ.
- Công cụ điều phối chỉ kích hoạt bước sau khi batch đã được chấp nhận và công bố.
- Spark phù hợp khi cần xử lý dữ liệu lớn, nhưng không tự giải quyết được hợp đồng phân trang hoặc commit checkpoint.
- Lineage nối từ snapshot và raw file đến bảng chuẩn hóa, mô hình dbt và báo cáo.

Kiểm tra chất lượng sau biến đổi không thay thế kiểm tra đủ dữ liệu ở đầu vào. Một bảng sạch và không trùng vẫn có thể thiếu hàng nghìn đơn vì mất trang API.

## 11. Tự đối chiếu kết quả

Chỉ đọc phần này sau khi đã làm yêu cầu ở mục 4.

### 11.1. Kết quả số liệu

| Thời điểm | Dòng đọc ở run đó | Số đơn trong đích | Tổng amount_vnd trong đích | Watermark |
|---|---:|---:|---:|---|
| Sau A | 4 | 4 | 500000 | 00:10:00 |
| B lỗi trước commit | 4 đã staging, chưa commit | 4 | 500000 | 00:10:00 |
| Sau B thành công | 4 | 6 | 900000 | 00:15:00 |
| Đọc lại B sau thành công | 2 | 6 | 900000 | 00:15:00 |

Sau A: `100000 + 200000 + 150000 + 50000 = 500000`.

Sau B: thay 100000 bằng 120000, thêm 300000 và 80000:

```text
500000 - 100000 + 120000 + 300000 + 80000 = 900000
```

Bốn dòng của run B có tổng giá trị `300000 + 50000 + 120000 + 80000 = 550000`. Không cộng 550000 vào 500000: trong đó có một dòng đọc lại và một bản cập nhật thay thế bản cũ.

Khi đọc lại B sau thành công, checkpoint đã là 00:15:00 nên lower mới bằng 00:10:00. Vì vậy chỉ đọc 101 và 106. Đây là một run mới kiểm tra cửa sổ khác, không phải resume cùng cửa sổ của run B thất bại.

Tổng 900000 là tổng giá trị đơn của mọi trạng thái trong bài. Nếu báo cáo chỉ tính đơn `paid`, cần loại đơn 106 ở trạng thái `new`, khi đó tổng bằng 820000. Đừng đổi định nghĩa chỉ số giữa các lần đối chiếu.

### 11.2. Trường hợp không có overlap

Nếu chạy A rồi B với `Δ = 0`, run B chỉ lấy đơn 101 và 106. Đơn 105 bị bỏ sót. Đích có 5 đơn, tổng 600000.

Điều này không chứng minh cơ chế phân trang sai; nó chứng minh giả định về độ trễ hiển thị của nguồn chưa được xử lý. Manifest của snapshot A không thể báo trước một dòng chưa hiển thị tại snapshot A.

### 11.3. Các bất biến cần bảo vệ

Một lời giải đạt yêu cầu phải giữ được:

1. Checkpoint không lớn hơn mốc trên của dữ liệu đã được kiểm tra và công bố.
2. Thất bại kiểm tra không làm tiến checkpoint.
3. Retry không tạo thêm khóa đơn hàng trùng trong bảng trạng thái hiện tại.
4. Bản cũ không ghi đè bản mới.
5. Mỗi run thành công có dấu vết snapshot, cửa sổ và kết quả đối chiếu.
6. Kết luận đầy đủ luôn đi kèm phạm vi và giả định về nguồn.

## 12. Tiêu chí hoàn thành dự án

Bộ nộp nên gồm:

- Bản mô tả hợp đồng nguồn và ý nghĩa chính xác của watermark.
- Sơ đồ luồng, điểm commit và cách phục hồi.
- Mã thu thập cục bộ, fixture và kiểm thử.
- Bằng chứng về hai dòng cùng timestamp, dòng đến muộn và rollback.
- Bảng audit mẫu, chỉ số giám sát và hướng xử lý khi count hoặc digest lệch.
- Tài liệu nêu rõ giới hạn: xóa vật lý, lịch sử trung gian, trễ vượt overlap và nguồn không hỗ trợ snapshot.

Có thể mở rộng bằng staging bền vững, phân vùng raw theo ngày/run, kiểm tra dbt, điều phối theo lịch hoặc đối soát toàn phần. Chỉ mở rộng sau khi đã bảo vệ đúng các bất biến cốt lõi.

**Điểm mấu chốt:** watermark là một cam kết tiến độ có điều kiện, không phải một timestamp tiện tay lưu lại. Độ tin cậy của pipeline đến từ hợp đồng nguồn rõ ràng, kiểm tra độc lập trong đúng phạm vi và một điểm công bố có thể phục hồi.
