# Xây dựng CI cùng kiểm thử lỗi, tái chạy và phục hồi

## 1. Mục tiêu của bài thực hành tổng hợp

Một pipeline chạy thành công một lần chưa đủ để được coi là sẵn sàng vận hành. Trong thực tế, tác vụ có thể dừng sau khi đã ghi một phần dữ liệu, hệ thống điều phối có thể mất tín hiệu xác nhận, hoặc người vận hành cần phục hồi từ một bản sao lưu cũ. Nếu chỉ bấm chạy lại mà không biết dữ liệu đã được ghi đến đâu, kết quả có thể bị nhân đôi hoặc bỏ sót.

Trong bài này, bạn xây dựng một bộ bằng chứng cho pipeline thuộc phạm vi **DATA_ENGINEERING**: thu thập dữ liệu, biến đổi thành bảng phục vụ phân tích, kiểm tra chất lượng và xác minh khả năng vận hành. Ví dụ dùng SQLite để làm rõ tính nguyên tử của giao dịch mà không cần dịch vụ đám mây. Sau đó, bạn ánh xạ các nguyên tắc sang dbt, Spark, kho dữ liệu và kiến trúc lakehouse.

Sau bài học, bạn cần làm được:

- Thiết kế CI kiểm tra hợp đồng dữ liệu, kết quả nghiệp vụ và các tình huống gián đoạn.
- Phân biệt retry của một lần thực thi với replay dữ liệu và backfill một khoảng lịch sử.
- Chứng minh việc tái chạy không tạo dữ liệu trùng hoặc làm lùi trạng thái mới hơn.
- Phân biệt sự cố trước commit và sự cố sau commit nhưng trước khi xác nhận thành công.
- Phục hồi dữ liệu cùng sổ ghi nhận các batch đã commit, rồi đối soát kết quả.
- Xác định điều kiện dừng, cảnh báo và chuyển sang xử lý thủ công.

**Phạm vi:** đây là bài thực hành kỹ thuật, không triển khai lên môi trường thật, không dùng khóa truy cập hay dữ liệu cá nhân.

## 2. Đặt tiêu chí chấp nhận trước khi viết CI

### 2.1. Bối cảnh và dữ liệu

Một hệ thống bán hàng gửi các batch bất biến chứa trạng thái đơn hàng. Mỗi batch có một `batch_id` ổn định. Một lần thử thực thi có thể có `attempt_id` mới, nhưng không được đổi `batch_id` chỉ để tránh phát hiện tái chạy.

Đơn vị tiền là **đồng Việt Nam**, lưu bằng số nguyên trong `amount_vnd`. Thời gian sử dụng UTC, định dạng duy nhất `YYYY-MM-DDTHH:MM:SSZ`.

| Batch | order_id | updated_at | amount_vnd | status |
|---|---|---|---:|---|
| batch-001 | O1001 | 2026-06-01T09:00:00Z | 125000 | paid |
| batch-001 | O1002 | 2026-06-01T09:01:00Z | 70000 | paid |
| batch-002 | O1002 | 2026-06-01T09:05:00Z | 75000 | paid |
| batch-002 | O1003 | 2026-06-01T09:06:00Z | 50000 | paid |

Các giả định cần giữ trong toàn bộ bài:

1. Một batch chứa tối đa một phiên bản của mỗi `order_id`.
2. Mỗi `batch_id` gắn với đúng một nội dung. Gửi lại cùng ID nhưng nội dung khác là lỗi.
3. Phiên bản có `updated_at` mới hơn thay thế phiên bản cũ.
4. Cùng đơn hàng, cùng thời điểm nhưng khác giá trị là xung đột, không tự chọn một bản.
5. Phiên bản cũ đến muộn không được ghi đè phiên bản mới.
6. Chỉ có một writer tại một thời điểm trong phòng thực hành.
7. Doanh thu hiện tại là tổng `amount_vnd` của các đơn có `status = 'paid'`. Đây không phải mô hình sổ cái kế toán hay doanh thu ghi nhận theo thời kỳ.

Kết quả cần đạt:

| Điểm kiểm tra | Số đơn hiện tại | Doanh thu hiện tại | Batch đã commit |
|---|---:|---:|---:|
| Sau batch-001 | 2 | 195000 VND | 1 |
| Sau batch-002 | 3 | 250000 VND | 2 |
| Sau khi chạy lại batch-002 | 3 | 250000 VND | 2 |

Không cộng 195000 với 250000. Hai con số là hai ảnh chụp trạng thái hiện tại; đơn O1002 được cập nhật, không phải phát sinh thêm một đơn.

### 2.2. Các bất biến cần chứng minh

Một bất biến là điều phải luôn đúng ở mọi trạng thái được phép công bố:

- `order_id` là duy nhất trong bảng trạng thái hiện tại.
- Dữ liệu đơn hàng và bản ghi hoàn tất batch được commit cùng nhau.
- Nếu batch thất bại trước commit, không có thay đổi nào của batch đó được công bố.
- Nếu batch đã commit nhưng caller không nhận được xác nhận, chạy lại phải nhận diện batch đã hoàn tất.
- Dữ liệu sai hợp đồng không được âm thầm bỏ qua rồi báo thành công.
- Phục hồi phải đưa cả dữ liệu lẫn sổ batch về cùng một thời điểm nhất quán.

Những phát biểu này quan trọng hơn câu “có cấu hình retry ba lần”.

## 3. Thiết kế ranh giới commit

### 3.1. Kiến trúc tối thiểu

```text
Batch bất biến
    │
    ▼
Kiểm tra hợp đồng và tính hash nội dung
    │
    ▼
BEGIN TRANSACTION
    ├── kiểm tra batch_commits
    ├── upsert trạng thái đơn hàng
    └── ghi batch_commits
    │
    ▼
COMMIT
    │
    ▼
Trả xác nhận cho orchestrator
```

Điểm nguy hiểm nằm giữa **COMMIT** và **trả xác nhận**. Một worker có thể đã ghi dữ liệu thành công nhưng bị mất kết nối ngay trước khi báo xong. Vì vậy, trạng thái “task failed” của orchestrator không đủ để kết luận “chưa ghi dữ liệu”.

Bài thực hành dùng:

- Khóa chính của bảng `orders` để ngăn trùng thực thể.
- `batch_commits` như sổ xác nhận batch đã hoàn tất.
- Hash nội dung để ngăn tái sử dụng batch ID cho dữ liệu khác.
- Một giao dịch bao trùm cả hai bảng.

Hash chỉ giúp kiểm tra nội dung có thay đổi hay không, không chứng minh nguồn dữ liệu đáng tin cậy. Trong ví dụ, hash tính trên JSON chuẩn hóa khóa và giữ nguyên thứ tự các dòng. Đảo thứ tự dòng sẽ được coi là thay đổi nội dung batch; đây là hợp đồng đã chọn, không phải quy luật chung.

### 3.2. Retry, replay và backfill

| Khái niệm | Ý nghĩa | Điều phải giữ |
|---|---|---|
| Retry | Thử lại cùng đơn vị công việc vì một lần thực thi lỗi | Giữ batch ID và đầu vào bất biến |
| Replay | Đọc lại dữ liệu nguồn đã lưu | Xác định rõ đích, phiên bản mã và chính sách khử trùng |
| Backfill | Tính lại một khoảng lịch sử xác định | Giới hạn khoảng thời gian, phụ thuộc và quyền công bố |
| Restore | Khôi phục một trạng thái từ bản sao lưu hoặc snapshot | Dữ liệu và metadata phải nhất quán |

Không đổi `batch-002` thành `batch-002-retry` mỗi lần thử. Cách đó phá cơ chế phát hiện batch đã commit.

## 4. Cài đặt pipeline tham chiếu

Các đoạn mã sau là **tệp mẫu để người học tạo trong workspace thực hành**, không phải yêu cầu chạy trên hệ thống thật. Mã dùng thư viện chuẩn Python và SQLite có hỗ trợ UPSERT. Dùng cùng phiên bản Python/SQLite đã xác nhận trong máy phát triển và runner CI.

Tạo `pipeline.py`:

```python
import hashlib
import json
import sqlite3
from datetime import datetime


class InjectedFailure(RuntimeError):
    pass


REQUIRED_FIELDS = {"order_id", "updated_at", "amount_vnd", "status"}
FAIL_POINTS = {None, "after_first_write", "before_commit", "after_commit"}


def validate_rows(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("batch must contain a non-empty list")

    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != REQUIRED_FIELDS:
            raise ValueError("invalid fields")
        if not isinstance(row["order_id"], str) or not row["order_id"]:
            raise ValueError("order_id must be a non-empty string")
        if row["order_id"] in seen:
            raise ValueError("duplicate order_id within batch")
        seen.add(row["order_id"])

        ts = row["updated_at"]
        if not isinstance(ts, str):
            raise ValueError("updated_at must be a string")
        try:
            parsed = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError as exc:
            raise ValueError("invalid UTC timestamp") from exc
        if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != ts:
            raise ValueError("timestamp must use canonical UTC format")

        if type(row["amount_vnd"]) is not int or row["amount_vnd"] < 0:
            raise ValueError("amount_vnd must be a non-negative integer")
        if row["status"] not in {"paid", "cancelled"}:
            raise ValueError("invalid status")


def payload_hash(rows):
    serialized = json.dumps(
        rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def apply_batch(db_path, batch_id, rows, fail_at=None):
    if not isinstance(batch_id, str) or not batch_id:
        raise ValueError("batch_id must be a non-empty string")
    if fail_at not in FAIL_POINTS:
        raise ValueError("unknown failure point")
    validate_rows(rows)
    digest = payload_hash(rows)

    db = sqlite3.connect(db_path, isolation_level=None, timeout=5)
    try:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            updated_at TEXT NOT NULL,
            amount_vnd INTEGER NOT NULL CHECK (amount_vnd >= 0),
            status TEXT NOT NULL CHECK (status IN ('paid', 'cancelled'))
        );
        CREATE TABLE IF NOT EXISTS batch_commits (
            batch_id TEXT PRIMARY KEY,
            payload_hash TEXT NOT NULL,
            row_count INTEGER NOT NULL
        );
        """)

        db.execute("BEGIN IMMEDIATE")
        committed = db.execute(
            "SELECT payload_hash FROM batch_commits WHERE batch_id = ?",
            (batch_id,),
        ).fetchone()
        if committed is not None:
            if committed[0] != digest:
                raise ValueError("batch_id reused with different content")
            db.commit()
            return "skipped"

        for index, row in enumerate(rows):
            current = db.execute(
                "SELECT updated_at, amount_vnd, status "
                "FROM orders WHERE order_id = ?",
                (row["order_id"],),
            ).fetchone()
            if (
                current is not None
                and current[0] == row["updated_at"]
                and (current[1], current[2])
                    != (row["amount_vnd"], row["status"])
            ):
                raise ValueError("conflicting version for order_id")

            db.execute("""
                INSERT INTO orders
                    (order_id, updated_at, amount_vnd, status)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(order_id) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    amount_vnd = excluded.amount_vnd,
                    status = excluded.status
                WHERE excluded.updated_at > orders.updated_at
            """, (
                row["order_id"],
                row["updated_at"],
                row["amount_vnd"],
                row["status"],
            ))
            if index == 0 and fail_at == "after_first_write":
                raise InjectedFailure("failure after first write")

        db.execute(
            "INSERT INTO batch_commits "
            "(batch_id, payload_hash, row_count) VALUES (?, ?, ?)",
            (batch_id, digest, len(rows)),
        )
        if fail_at == "before_commit":
            raise InjectedFailure("failure before commit")

        db.commit()
        if fail_at == "after_commit":
            raise InjectedFailure("commit done, acknowledgement lost")
        return "applied"
    except Exception:
        if db.in_transaction:
            db.rollback()
        raise
    finally:
        db.close()
```

### 4.1. Giải thích những lựa chọn quan trọng

**So sánh thời gian:** so sánh chuỗi ở đây chỉ đúng vì đầu vào đã bị giới hạn vào cùng một định dạng UTC cố định. Nếu nhận nhiều múi giờ hoặc độ chính xác khác nhau, cần chuẩn hóa thành kiểu thời gian thích hợp trước khi so sánh.

**`row_count`:** là số dòng đầu vào của batch, không phải số dòng thay đổi thực tế. Một sự kiện cũ có thể được xử lý hợp lệ nhưng không thay đổi bảng đích.

**DDL và giao dịch dữ liệu:** tạo bảng diễn ra trước giao dịch xử lý batch. Trong sản phẩm thật, migration schema là bước riêng được kiểm soát, không đặt DDL tùy tiện vào mỗi lần chạy.

**Lỗi sau commit:** khối xử lý lỗi chỉ rollback nếu còn giao dịch đang mở. Không có thao tác rollback nào có thể “thu hồi” một commit đã hoàn tất chỉ vì caller chưa nhận được kết quả.

**Giới hạn:** ví dụ này không cung cấp giao dịch phân tán, không kiểm tra phân quyền, không tối ưu lượng dữ liệu lớn và không thay thế triển khai thực tế của warehouse/lakehouse. Nó giúp chứng minh một giao thức commit rõ ràng.

## 5. Viết kiểm thử hành vi, không chỉ kiểm thử số lần gọi

Tạo `test_pipeline.py` cạnh `pipeline.py`:

```python
import os
import sqlite3
import tempfile
import unittest

from pipeline import InjectedFailure, apply_batch


B1 = [
    {
        "order_id": "O1001",
        "updated_at": "2026-06-01T09:00:00Z",
        "amount_vnd": 125000,
        "status": "paid",
    },
    {
        "order_id": "O1002",
        "updated_at": "2026-06-01T09:01:00Z",
        "amount_vnd": 70000,
        "status": "paid",
    },
]

B2 = [
    {
        "order_id": "O1002",
        "updated_at": "2026-06-01T09:05:00Z",
        "amount_vnd": 75000,
        "status": "paid",
    },
    {
        "order_id": "O1003",
        "updated_at": "2026-06-01T09:06:00Z",
        "amount_vnd": 50000,
        "status": "paid",
    },
]


def copy_database(source_path, target_path):
    source = sqlite3.connect(source_path)
    target = sqlite3.connect(target_path)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp.name, "target.db")

    def tearDown(self):
        self.temp.cleanup()

    def state(self, path=None):
        db = sqlite3.connect(path or self.path)
        try:
            count, revenue = db.execute("""
                SELECT COUNT(*),
                       COALESCE(SUM(
                           CASE WHEN status = 'paid'
                                THEN amount_vnd ELSE 0 END
                       ), 0)
                FROM orders
            """).fetchone()
            batches = db.execute(
                "SELECT COUNT(*) FROM batch_commits"
            ).fetchone()[0]
            return count, revenue, batches
        finally:
            db.close()

    def test_normal_path(self):
        self.assertEqual(apply_batch(self.path, "batch-001", B1), "applied")
        self.assertEqual(self.state(), (2, 195000, 1))
        self.assertEqual(apply_batch(self.path, "batch-002", B2), "applied")
        self.assertEqual(self.state(), (3, 250000, 2))

    def test_same_batch_is_not_applied_twice(self):
        apply_batch(self.path, "batch-001", B1)
        self.assertEqual(apply_batch(self.path, "batch-001", B1), "skipped")
        self.assertEqual(self.state(), (2, 195000, 1))

    def test_failure_after_first_write_rolls_back(self):
        with self.assertRaises(InjectedFailure):
            apply_batch(
                self.path, "batch-001", B1, fail_at="after_first_write"
            )
        self.assertEqual(self.state(), (0, 0, 0))
        apply_batch(self.path, "batch-001", B1)
        self.assertEqual(self.state(), (2, 195000, 1))

    def test_failure_before_commit_preserves_previous_state(self):
        apply_batch(self.path, "batch-001", B1)
        with self.assertRaises(InjectedFailure):
            apply_batch(self.path, "batch-002", B2, fail_at="before_commit")
        self.assertEqual(self.state(), (2, 195000, 1))
        apply_batch(self.path, "batch-002", B2)
        self.assertEqual(self.state(), (3, 250000, 2))

    def test_acknowledgement_loss_does_not_duplicate_data(self):
        apply_batch(self.path, "batch-001", B1)
        with self.assertRaises(InjectedFailure):
            apply_batch(self.path, "batch-002", B2, fail_at="after_commit")
        self.assertEqual(self.state(), (3, 250000, 2))
        self.assertEqual(apply_batch(self.path, "batch-002", B2), "skipped")
        self.assertEqual(self.state(), (3, 250000, 2))

    def test_batch_id_cannot_be_reused_for_changed_content(self):
        apply_batch(self.path, "batch-001", B1)
        changed = [dict(row) for row in B1]
        changed[0]["amount_vnd"] = 126000
        with self.assertRaises(ValueError):
            apply_batch(self.path, "batch-001", changed)
        self.assertEqual(self.state(), (2, 195000, 1))

    def test_invalid_input_does_not_change_target(self):
        apply_batch(self.path, "batch-001", B1)
        invalid = [dict(row) for row in B2]
        invalid[1]["amount_vnd"] = -1
        with self.assertRaises(ValueError):
            apply_batch(self.path, "batch-002", invalid)
        self.assertEqual(self.state(), (2, 195000, 1))

    def test_equal_timestamp_with_different_value_is_rejected(self):
        apply_batch(self.path, "batch-001", B1)
        conflicting = [dict(B1[0], amount_vnd=126000)]
        with self.assertRaises(ValueError):
            apply_batch(self.path, "batch-conflict", conflicting)
        self.assertEqual(self.state(), (2, 195000, 1))

    def test_stale_event_does_not_replace_newer_version(self):
        apply_batch(self.path, "batch-001", B1)
        apply_batch(self.path, "batch-002", B2)
        stale = [{
            "order_id": "O1002",
            "updated_at": "2026-06-01T09:02:00Z",
            "amount_vnd": 71000,
            "status": "paid",
        }]
        apply_batch(self.path, "batch-stale", stale)
        self.assertEqual(self.state(), (3, 250000, 3))

    def test_restore_then_replay_reaches_expected_state(self):
        apply_batch(self.path, "batch-001", B1)
        snapshot = os.path.join(self.temp.name, "snapshot.db")
        restored = os.path.join(self.temp.name, "restored.db")
        copy_database(self.path, snapshot)

        apply_batch(self.path, "batch-002", B2)
        self.assertEqual(self.state(), (3, 250000, 2))

        copy_database(snapshot, restored)
        self.assertEqual(self.state(restored), (2, 195000, 1))
        apply_batch(restored, "batch-002", B2)
        self.assertEqual(self.state(restored), (3, 250000, 2))


if __name__ == "__main__":
    unittest.main()
```

Chạy trong workspace thực hành:

```bash
python -m unittest discover -s . -p "test_*.py" -v
```

Kết quả kỳ vọng là **10 kiểm thử thành công**. Đây là kỳ vọng của bài, không phải báo cáo rằng mã đã được thực thi trong môi trường của bạn.

### 5.1. Vì sao cần từng nhóm kiểm thử?

| Nhóm | Lỗi có thể phát hiện |
|---|---|
| Đường đi bình thường | Sai công thức tổng hợp hoặc sai logic upsert |
| Chạy lại cùng batch | INSERT không khử trùng, ledger bị bỏ qua |
| Lỗi giữa các lần ghi | Giao dịch bị chia nhỏ, công bố dữ liệu từng phần |
| Lỗi trước commit | Ghi ledger quá sớm hoặc commit ngoài ý muốn |
| Mất xác nhận sau commit | Retry làm nhân đôi dữ liệu đã thành công |
| Nội dung thay đổi dưới cùng ID | Nguồn đầu vào không thực sự bất biến |
| Dữ liệu sai | Pipeline báo xanh dù nhận tiền âm hoặc sai schema |
| Xung đột cùng phiên bản | Ghi đè không xác định theo thứ tự thực thi |
| Sự kiện cũ đến muộn | Trạng thái hiện tại bị lùi phiên bản |
| Restore rồi replay | Bản sao lưu hoặc thủ tục tái xử lý không nhất quán |

Không thay các kiểm thử này bằng một kiểm tra “hàm được gọi hai lần”. Điều người dùng phân tích quan tâm là dữ liệu cuối cùng, không phải số lần một đối tượng mock được gọi.

### 5.2. Giới hạn của kiểm thử gây lỗi bằng exception

Một exception được chèn có chủ đích tạo ra tình huống lặp lại được. Tuy nhiên, nó vẫn cho phép chương trình đi qua `except` và `finally`. Nó không chứng minh đầy đủ khả năng chịu đựng tiến trình bị buộc dừng, hết dung lượng đĩa hay mất máy.

Ở cấp tích hợp với hạ tầng thật, bổ sung các bài kiểm thử riêng trong môi trường cô lập:

- Dừng worker trước và sau ranh giới commit rồi khởi động lại.
- Tạo timeout giữa client và sink để tạo trạng thái chưa biết đã commit hay chưa.
- Giới hạn tài nguyên hoặc mô phỏng dịch vụ phụ thuộc không sẵn sàng.
- Kiểm chứng hành vi recovery của engine lưu trữ sau sự cố.

Không thử nghiệm các tình huống này trực tiếp trên dữ liệu sản xuất. Chỉ tạo lỗi có phạm vi, thời lượng và điều kiện dừng được phê duyệt.

## 6. Biến bộ kiểm thử thành CI có cổng chất lượng

### 6.1. Phân tầng để vừa nhanh vừa có giá trị

```text
Thay đổi mã
    │
    ▼
Kiểm tra tĩnh và cấu hình
    │
    ▼
Unit test + hợp đồng dữ liệu
    │
    ▼
Integration test trong đích tạm
    │
    ▼
Fault injection + replay/restore
    │
    ▼
Lưu bằng chứng → quyết định cho phép merge
```

Với capstone này, bộ 10 kiểm thử nhỏ có thể chạy trong mỗi pull request. Khi tích hợp Spark hoặc một warehouse thật, cần tách:

- **Mỗi pull request:** test nhanh, dữ liệu nhỏ, schema riêng, không truy cập sản xuất.
- **Nhánh tích hợp hoặc lịch chuyên biệt:** test adapter, migration, tương thích engine.
- **Đợt diễn tập phục hồi:** khối lượng lớn hơn, snapshot thật của môi trường thử nghiệm, đo RPO/RTO.

Không đẩy toàn bộ bài kiểm thử quan trọng sang lịch đêm rồi vẫn cho merge thay đổi chưa được kiểm tra ranh giới commit.

### 6.2. Hợp đồng cho runner CI

Cấu hình sau là **mã giả độc lập nhà cung cấp**, không phải tệp có thể nộp trực tiếp cho một dịch vụ CI cụ thể:

```yaml
pipeline:
  trigger: pull_request
  environment:
    python: "<phiên bản nhóm đã pin>"
    target: temporary_workspace
    production_access: false
  stages:
    - name: validate
      commands:
        - python -m compileall -q pipeline.py test_pipeline.py
    - name: test
      commands:
        - python -m unittest discover -s . -p "test_*.py" -v
    - name: evidence
      when: always
      collect:
        - test_exit_code
        - sanitized_logs
        - source_revision
        - runtime_versions
  merge_gate:
    required:
      - validate
      - test
```

Khi chuyển sang CI thực tế:

1. Pin runtime và dependency; lưu lockfile nếu có thư viện ngoài.
2. Giữ exit code khác 0 khi kiểm thử lỗi. Không dùng thao tác bỏ qua lỗi chỉ để làm giao diện xanh.
3. Cho mỗi job một thư mục và database/schema tạm riêng.
4. Thu thập log kể cả khi test thất bại.
5. Dọn tài nguyên trong bước luôn chạy, nhưng chỉ sau khi đã lưu bằng chứng cần thiết.
6. Giới hạn thời gian, dung lượng và số job đồng thời.
7. Không cấp secret sản xuất cho mã từ pull request chưa tin cậy.
8. Không cache database đích hoặc checkpoint có thể làm các lần kiểm thử phụ thuộc nhau.

Bộ test mẫu dùng `unittest` và trả exit code khi có lỗi. Nếu cần báo cáo JUnit XML để tích hợp giao diện CI, chọn và pin một runner/report adapter phù hợp. Không giả định `unittest` mặc định đã tạo tệp JUnit.

### 6.3. Xác minh cổng chất lượng thực sự chặn lỗi

Một pipeline CI xanh chưa chứng minh cổng hoạt động. Thử thay đổi có chủ đích trong một nhánh tạm, từng thay đổi một:

- Bỏ điều kiện `WHERE excluded.updated_at > orders.updated_at`: test sự kiện cũ phải thất bại.
- Chuyển ghi ledger ra trước xử lý dữ liệu trong một giao dịch riêng: test lỗi giữa chừng phải lộ bất nhất.
- Bỏ kiểm tra hash: test tái sử dụng batch ID với nội dung khác phải thất bại.

Sau khi quan sát cổng chặn, hoàn nguyên các thay đổi gây lỗi. Không merge chúng. Nếu thay đổi có chủ đích mà CI vẫn xanh, hãy sửa bộ kiểm thử hoặc quy tắc bắt buộc của nhánh.

Đây là kiểm tra hiệu quả của kiểm thử, không phải đòi hỏi chạy một công cụ mutation testing cụ thể.

## 7. Chính sách tái chạy có giới hạn

### 7.1. Phân loại lỗi trước khi retry

| Tình huống | Quyết định mặc định |
|---|---|
| Mất kết nối tạm thời, không biết kết quả commit | Đối soát bằng batch ID rồi retry theo giao thức idempotent |
| Dịch vụ phụ thuộc báo quá tải | Retry có backoff, jitter và giới hạn tổng thời gian |
| Lỗi schema, tiền âm, thiếu khóa | Không retry tự động; sửa dữ liệu hoặc hợp đồng |
| Cùng ID nhưng hash khác | Dừng và điều tra; không tạo ID mới để né lỗi |
| Thiếu quyền hoặc secret sai | Dừng, sửa cấu hình; không retry liên tục |
| Hết dung lượng hoặc lỗi hạ tầng kéo dài | Cảnh báo, giới hạn retry, giải quyết nguyên nhân |
| Lỗi logic biến đổi | Sửa mã, kiểm thử, chọn kế hoạch tái xử lý có kiểm soát |

Backoff làm giảm áp lực lên dịch vụ, không làm thao tác ghi trở nên an toàn. Nếu sink không có idempotency, retry càng nhiều có thể làm dữ liệu sai nhiều hơn.

Một chính sách minh họa: tối đa ba lần thử, chờ tăng dần khoảng 1, 2, 4 giây kèm nhiễu ngẫu nhiên, và dừng theo deadline của job. Đây là cấu hình phòng thực hành; sản phẩm thật cần dựa trên SLA, giới hạn dịch vụ và chi phí.

Không retry lồng nhau không kiểm soát. Nếu orchestrator retry ba lần và mỗi task lại retry năm lần, một sự cố có thể gây tới 15 lần gọi sink.

### 7.2. Trình tự tái chạy an toàn

1. Xác định đúng batch, revision mã và phiên bản đầu vào.
2. Kiểm tra ledger ở đích có phải nguồn xác nhận đáng tin cậy không.
3. Nếu đã commit và hash khớp: trả thành công hoặc no-op có ghi nhận.
4. Nếu chưa commit: chạy lại nguyên đơn vị giao dịch.
5. Nếu ledger và dữ liệu mâu thuẫn: dừng công bố, không tiếp tục tự động.
6. Kiểm tra hậu điều kiện nghiệp vụ, không chỉ exit code.
7. Ghi lại lần thử và quyết định xử lý.

Không xóa ledger chỉ vì task hiển thị màu đỏ. Trước hết cần phân biệt thất bại thực sự với mất tín hiệu xác nhận.

## 8. Phục hồi: backup chỉ có giá trị khi restore được kiểm chứng

### 8.1. RPO và RTO trong bài này

- **RPO** là mức dữ liệu có thể mất khi phục hồi, thường biểu diễn theo thời gian hoặc vị trí xử lý nguồn.
- **RTO** là thời gian mục tiêu để khôi phục dịch vụ đến trạng thái được chấp nhận.

Giả sử bản sao lưu được chụp sau batch-001. Sau restore, trạng thái ban đầu phải là 2 đơn, 195000 VND và một batch đã commit. Replay batch-002 phải đưa hệ thống về 3 đơn, 250000 VND và hai batch đã commit.

Nếu nguồn bất biến còn giữ batch-002 thì có thể bù lại phần chênh lệch kể từ bản sao lưu. Nếu nguồn đã hết hạn lưu giữ, không thể chỉ dựa vào retry để bảo đảm khôi phục đầy đủ.

Bài kiểm thử restore dùng API backup của SQLite thay vì hướng dẫn sao chép tùy tiện một database đang ghi. Với engine khác, dùng cơ chế snapshot/backup được engine hỗ trợ.

### 8.2. Runbook phục hồi tối thiểu

| Bước | Việc thực hiện | Bằng chứng hoặc điều kiện đi tiếp |
|---|---|---|
| 1 | Ngừng writer và hạn chế công bố kết quả bị ảnh hưởng | Không còn job đang ghi vào đích cần phục hồi |
| 2 | Ghi nhận sự cố và lưu trạng thái trước sửa | Có snapshot/log phục vụ điều tra, không lộ dữ liệu nhạy cảm |
| 3 | Chọn bản sao lưu cùng phiên bản schema | Xác minh tính toàn vẹn và thời điểm khôi phục |
| 4 | Restore vào một đích cô lập | Chưa trỏ người dùng sang dữ liệu chưa kiểm tra |
| 5 | Kiểm tra dữ liệu và ledger cùng thời điểm | Ledger không báo đã xử lý batch mà dữ liệu chưa có |
| 6 | Replay phần nguồn còn thiếu | Dùng đúng thứ tự hoặc quy tắc phiên bản đã thiết kế |
| 7 | Đối soát khóa, số dòng và chỉ số nghiệp vụ | Đạt bộ tiêu chí chấp nhận định trước |
| 8 | Chuyển công bố có kiểm soát | Writer cũ bị chặn, có kế hoạch quay lại nếu kiểm tra lỗi |
| 9 | Theo dõi sau phục hồi và ghi thời gian | Có RPO/RTO quan sát được, không chỉ mục tiêu |

Trong bài thực hành, `restored.db` là đích cô lập. Không ghi đè ngay database đang dùng; cách này giúp so sánh trạng thái trước và sau phục hồi.

### 8.3. Các bất nhất thường gặp

**Khôi phục bảng nhưng giữ ledger mới hơn:** hệ thống cho rằng batch-002 đã xong và bỏ qua replay, trong khi dữ liệu tương ứng đã mất.

**Khôi phục ledger cũ nhưng giữ bảng mới hơn:** batch đã được xử lý có thể chạy lại. Với thao tác tăng cộng dồn hoặc sink append không khử trùng, điều này gây đếm đôi.

**Khôi phục checkpoint streaming nhưng không khôi phục sink phù hợp:** offset nguồn và tác dụng phụ ở đích có thể lệch nhau.

Vì vậy, bộ khôi phục phải xác định một **điểm nhất quán**, không chỉ tập hợp vài tệp có ngày tạo gần nhau.

## 9. Áp dụng vào dbt, Spark và lakehouse

### 9.1. Với dbt

Bộ CI cho dự án dbt nên kết hợp:

- Kiểm tra biên dịch/phân tích dự án và dependencies trong môi trường đã pin.
- Chạy model liên quan cùng kiểm thử chất lượng trong schema CI riêng.
- Kiểm tra khóa duy nhất, không null, quan hệ tham chiếu và quy tắc nghiệp vụ.
- So sánh kết quả incremental với kết quả tái dựng trên cùng một tập nguồn cố định.
- Chạy lại cùng đầu vào để xác minh kết quả không đổi.
- Thử dữ liệu đến muộn và cập nhật cùng khóa.

Một model incremental có `unique_key` không tự động bảo đảm mọi chiến lược ghi của mọi adapter đều idempotent. Phải kiểm tra cấu hình materialization, khóa nguồn, điều kiện lọc incremental và hành vi transaction của warehouse.

Không dùng full refresh trên sản xuất như một cách sửa mặc định. Tái dựng toàn bộ có thể tốn chi phí lớn, làm mất dữ liệu không còn trong nguồn hoặc thay đổi lịch sử. Thử trong đích cô lập, đối chiếu trước khi công bố.

Artifacts như manifest, kết quả chạy và báo cáo test giúp truy nguồn từ revision mã đến đối tượng bị ảnh hưởng. Chúng không thay thế snapshot dữ liệu hay bản sao lưu có thể phục hồi.

### 9.2. Với Spark

Retry của Spark có thể thực thi lại task. Tránh đặt tác dụng phụ không idempotent vào logic xử lý từng dòng, ví dụ gửi yêu cầu tăng số dư trực tiếp đến một API ngoài.

Cần kiểm tra ít nhất:

- Chạy lại partition/batch không tạo thêm bản ghi ngoài dự kiến.
- Đầu ra không phụ thuộc thứ tự partition nếu nghiệp vụ không quy định thứ tự.
- Seed, múi giờ và dữ liệu kiểm thử được cố định khi cần tính tái lập.
- Event cũ hoặc trùng được xử lý bằng khóa và quy tắc phiên bản rõ ràng.
- Các tệp staging chưa commit không bị consumer đọc như dữ liệu chính thức.

Với Structured Streaming, checkpoint lưu tiến độ và trạng thái cần thiết cho việc tiếp tục xử lý. Khả năng đạt ngữ nghĩa exactly-once còn phụ thuộc nguồn, sink và cách commit. `foreachBatch` có thể được gọi lại; thao tác ghi tùy chỉnh cần cơ chế khử trùng hoặc commit idempotent phù hợp.

Không tùy tiện xóa checkpoint để “chạy cho sạch”. Hành động này có thể thay đổi điểm bắt đầu, làm đọc lại hoặc bỏ sót dữ liệu theo cấu hình nguồn. Trong CI, checkpoint mới cho mỗi kịch bản là hợp lý; trong vận hành, thay checkpoint phải nằm trong kế hoạch replay rõ ràng.

### 9.3. Với warehouse và lakehouse

Ở một lakehouse có giao dịch cấp bảng, việc ghi nhiều tệp và công bố phiên bản bảng không đồng nghĩa consumer được phép đọc mọi tệp mới nhìn thấy trên object storage. Consumer phải đi qua cơ chế bảng hoặc manifest đã commit.

Các câu hỏi cần trả lời trước khi mở rộng ví dụ:

1. Giao dịch bảo vệ một bảng hay nhiều bảng?
2. Ledger có cùng ranh giới commit với bảng đích không?
3. Nếu không có giao dịch đa bảng, có thể lưu commit marker trong cùng bảng, dùng phiên bản công bố hoặc thiết kế đối soát nào?
4. Khi hai writer cùng cập nhật một khóa, cơ chế xung đột và retry hoạt động ra sao?
5. Snapshot hết hạn hoặc garbage collection có thể làm mất khả năng phục hồi trong bao lâu?
6. Những thay đổi schema nào được phép khi replay dữ liệu cũ?

Không coi hai lần ghi thành công liên tiếp là một giao dịch nguyên tử. Nếu raw, bảng biến đổi và bảng phục vụ phân tích không cùng giao dịch, cần mô hình công bố theo phiên bản hoặc ranh giới dữ liệu hoàn tất để tránh consumer nhìn thấy trạng thái lai.

## 10. Quan sát, nguồn gốc dữ liệu và bằng chứng CI

Mỗi lần thực thi nên ghi metadata tối thiểu:

| Trường | Mục đích |
|---|---|
| pipeline_name, run_id, attempt_id | Liên kết các lần thử của cùng đơn vị công việc |
| batch_id, input_hash hoặc input_version | Xác định chính xác nguồn đã xử lý |
| source_revision, dependency_version | Tái tạo mã và môi trường |
| target, table_version hoặc commit_id | Xác định dữ liệu được công bố |
| rows_read, rows_rejected, rows_changed | Phát hiện sai lệch, phân biệt đọc với cập nhật |
| started_at, finished_at, result | Đo thời gian và tình trạng |
| recovery_point, replay_range | Giải thích quá trình phục hồi |

Ví dụ log đã lược bỏ nội dung dữ liệu:

```json
{
  "pipeline_name": "orders_current",
  "batch_id": "batch-002",
  "attempt_id": "attempt-02",
  "result": "skipped_already_committed",
  "input_rows": 2,
  "commit_confirmed": true
}
```

Khi mở rộng ví dụ, đừng log toàn bộ đơn hàng, token, chuỗi kết nối hoặc secret. Metadata phục vụ lineage cần đủ để truy vết, không cần sao chép dữ liệu nhạy cảm vào hệ thống log.

Gói bằng chứng của capstone nên có:

- Revision mã và phiên bản runtime.
- Báo cáo kết quả từng kịch bản, không chỉ ảnh một dấu xanh.
- Hash/phiên bản fixture và cấu hình kiểm thử không chứa secret.
- Trạng thái trước lỗi, sau lỗi, sau retry và sau restore.
- Log hoặc thông tin lỗi đã khử nhạy cảm.
- Thời gian phục hồi đo được và giới hạn chưa được kiểm chứng.

Phân biệt **rollback mã** và **rollback dữ liệu**. Đưa ứng dụng về revision cũ không tự đảo ngược một cập nhật dữ liệu sai đã commit.

## 11. Bài thực hành tự thực hiện

### 11.1. Yêu cầu bắt buộc

1. Tạo hai tệp mẫu trong một thư mục thực hành cô lập.
2. Chạy bộ kiểm thử và lưu exit code cùng phiên bản Python/SQLite.
3. Thiết lập CI tương đương trên công cụ nhóm đang dùng.
4. Xác minh test lỗi thực sự làm cổng merge thất bại.
5. Ghi runbook restore và replay không quá một trang.
6. Lập bảng kết quả cho các điểm gây lỗi và giải thích bằng ranh giới commit.

Không dùng dữ liệu thật hoặc tài khoản sản xuất cho bài này.

### 11.2. Yêu cầu mở rộng

**A. Kiểm thử dữ liệu bị hủy**

Thêm batch-003 chứa O1003 ở thời điểm 2026-06-01T09:10:00Z, `amount_vnd = 50000`, `status = 'cancelled'`. Xác minh số đơn và doanh thu sau khi chạy, rồi chạy lại cùng batch.

**B. Kiểm tra nội dung, không chỉ số tổng**

Bổ sung truy vấn đọc từng đơn theo `order_id`. Vì sao hai bảng có cùng số dòng và cùng tổng tiền vẫn có thể khác dữ liệu?

**C. Chứng minh replay tương đương**

Tạo database mới. Chạy batch-001, batch-002 và batch-003 từ đầu. So sánh bảng `orders` đã sắp xếp với đích đã phục hồi rồi replay cùng các batch. Đừng chỉ so sánh tệp database bằng hash vì bố cục vật lý không nhất thiết giống nhau.

**D. Đo diễn tập phục hồi**

Đặt mục tiêu RTO cho phòng thực hành, ví dụ 60 giây. Đo từ lúc bắt đầu quy trình đến khi đối soát đạt, bao gồm restore, replay và kiểm tra. Nêu rõ thời gian thử nghiệm nhỏ không đại diện cho dữ liệu sản xuất.

**E. Lập kế hoạch nhiều writer**

Không sửa vội ví dụ thành chạy song song. Trước tiên mô tả yêu cầu khóa, tính cô lập, xung đột phiên bản và cách chứng minh không có lost update trên engine đích.

## 12. Tự đối chiếu

Chỉ đọc phần này sau khi hoàn thành bài thực hành.

### 12.1. Đáp án các trạng thái chính

| Kịch bản | Trạng thái ngay sau tình huống | Sau thao tác tiếp theo |
|---|---|---|
| batch-001 lỗi sau lần ghi đầu | 0 đơn, 0 VND, 0 batch | Retry: 2 đơn, 195000 VND, 1 batch |
| batch-002 lỗi trước commit | Giữ 2 đơn, 195000 VND, 1 batch | Retry: 3 đơn, 250000 VND, 2 batch |
| batch-002 lỗi sau commit | Đã có 3 đơn, 250000 VND, 2 batch | Retry trả skipped, dữ liệu không đổi |
| Restore bản sao sau batch-001 | 2 đơn, 195000 VND, 1 batch | Replay batch-002: 3 đơn, 250000 VND, 2 batch |
| Phiên bản cũ O1002 tới sau batch-002 | Giữ 3 đơn và 250000 VND | Ledger ghi nhận batch cũ đã được xử lý |
| batch-003 hủy O1003 | 3 đơn, 200000 VND, 3 batch | Retry không đổi |

Đơn bị hủy vẫn tồn tại trong bảng trạng thái nên số đơn không giảm. Doanh thu giảm 50000 VND vì công thức chỉ cộng các đơn `paid`.

### 12.2. Dấu hiệu thiết kế chưa đạt

- Retry tạo ID mới hoặc không kiểm tra dữ liệu đã commit.
- Ledger báo thành công trước khi dữ liệu được công bố nguyên tử.
- Exception bị bắt rồi trả mã thành công.
- Kiểm thử dùng chung đích, phụ thuộc thứ tự hoặc cần chạy lần hai mới xanh.
- Restore chỉ kiểm tra “tệp tồn tại”, không đối soát nội dung.
- Không còn nguồn để replay nhưng vẫn tuyên bố phục hồi không mất dữ liệu.
- Dùng các từ “exactly-once” mà không chỉ ra phạm vi và ranh giới commit.
- Có backup nhưng chưa từng thử restore.
- Có cảnh báo nhưng không có người nhận, điều kiện dừng hoặc hành động tiếp theo.

## 13. Checklist hoàn thành capstone

- [ ] Hợp đồng đầu vào, khóa nghiệp vụ và quy tắc phiên bản được mô tả.
- [ ] Có kỳ vọng cụ thể cho số đơn, doanh thu và batch đã commit.
- [ ] Test bao phủ lỗi giữa các lần ghi, trước commit và sau commit.
- [ ] Chạy lại cùng batch không đổi kết quả và không nhân đôi ledger.
- [ ] Batch ID có nội dung khác bị từ chối.
- [ ] Dữ liệu sai và phiên bản xung đột không bị bỏ qua âm thầm.
- [ ] CI dùng đích cô lập, có cổng bắt buộc và giữ nguyên exit code.
- [ ] Có kiểm chứng cổng chặn được lỗi có chủ đích.
- [ ] Restore khôi phục cả dữ liệu và metadata rồi replay phần thiếu.
- [ ] Kết quả phục hồi được đối soát bằng dữ liệu nghiệp vụ.
- [ ] Log, lineage và bằng chứng không làm lộ secret.
- [ ] Các giới hạn của bài thử nhỏ được nêu rõ trước khi áp dụng vào dbt, Spark hoặc lakehouse.

**Kết luận:** CI cho data engineering không chỉ kiểm tra mã có chạy được. Nó phải giúp trả lời ba câu hỏi: dữ liệu có đúng không, chạy lại có an toàn không và khi hệ thống hỏng có thể phục hồi đến một trạng thái đã được chứng minh hay không.

