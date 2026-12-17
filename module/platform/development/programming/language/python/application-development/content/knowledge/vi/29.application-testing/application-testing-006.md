# Kiểm thử giao dịch, ràng buộc và migration trên cơ sở dữ liệu được cô lập với dữ liệu kiểm thử xác định

> **Trọng tâm bài học:** Kiểm chứng giao dịch, ràng buộc và migration bằng trạng thái schema cùng dữ liệu thực trong fixture ngoại tuyến được tạo riêng cho từng ca. **Nguyên tắc cốt lõi:** Một ngoại lệ hay tổng số dư đúng chưa đủ chứng minh tính đúng đắn; phải đối chiếu từng hàng, ranh giới commit hoặc rollback và khả năng tiếp tục dùng kết nối.

## Mục tiêu học tập

- Phân biệt bằng chứng của kiểm thử giao dịch, ràng buộc và migration.
- Thiết kế fixture độc lập với dữ liệu xác định, bật và xác nhận khóa ngoại trên từng kết nối.
- Kiểm chứng commit và rollback bằng snapshot số dư, biên nhận và trạng thái transaction.
- Xây dựng ca ghi trực tiếp để chứng minh database thực thi từng ràng buộc, gồm cả giá trị hợp lệ sát biên.
- Kiểm tra chuỗi migration trên database mới, dữ liệu lịch sử, lỗi nâng cấp và tệp fixture được mở lại.

Một lệnh chuyển số dư có thể trả kết quả thành công trong khi chỉ một ví được cập nhật. Một migration có thể thêm được cột nhưng làm mất dữ liệu cũ. Một bài kiểm thử có thể luôn xanh vì khóa ngoại chưa được bật. Cả ba vấn đề đều đòi hỏi kiểm tra trạng thái cơ sở dữ liệu thật, thay vì chỉ kiểm tra lời gọi đến một đối tượng giả lập.

Trong phát triển ứng dụng Python, các kiểm thử này bảo vệ lớp lưu trữ dùng chung cho công cụ dòng lệnh, API, dịch vụ web và tác vụ nền. Bài học dùng thư viện chuẩn `sqlite3` và `unittest` để trình bày nguyên lý, không phụ thuộc framework web hay ORM.

## 1. Phạm vi, phiên bản và hàng rào an toàn

Toàn bộ tình huống là mô phỏng ngoại tuyến. Hai ví và các giao dịch bên dưới chỉ là dữ liệu tổng hợp, không kết nối dịch vụ thanh toán hay hệ thống đang vận hành.

- Mỗi kiểm thử thông thường tạo một database `:memory:` riêng.
- Kiểm thử cần đóng rồi mở lại kết nối tạo một tệp bên trong `TemporaryDirectory` riêng của chính ca đó.
- Không lấy đường dẫn từ biến môi trường, không dùng `DATABASE_URL`, tài khoản, bản sao hay bản xuất dữ liệu thật.
- Không xóa bảng trong một database có sẵn để “làm sạch”. Hủy toàn bộ fixture do kiểm thử tạo sau khi đóng kết nối.
- Không có mạng, email, hàng đợi hay tiến trình máy chủ trong ví dụ.

Ví dụ yêu cầu **Python 3.12 trở lên** và **SQLite 3.37.0 trở lên**. Tham số `autocommit` của `sqlite3` có từ Python 3.12. Bài chủ động dùng `autocommit=True` rồi điều khiển giao dịch bằng SQL `BEGIN`, `COMMIT`, `ROLLBACK`; ở chế độ này, phương thức `Connection.commit()` và `Connection.rollback()` không thực hiện việc đó. Đây là lựa chọn minh họa ranh giới giao dịch tường minh, không phải yêu cầu đổi mọi ứng dụng sang chế độ này. [Tài liệu Python 3.12 về quản lý giao dịch](https://docs.python.org/3.12/library/sqlite3.html#transaction-control-via-the-autocommit-attribute).

SQLite 3.37.0 bổ sung việc kiểm tra dữ liệu đã tồn tại khi thêm một số loại ràng buộc bằng `ADD COLUMN`. Mốc phiên bản được khóa để tránh dựa vào hành vi của bản SQLite cũ. [SQLite: ALTER TABLE, ADD COLUMN](https://www.sqlite.org/lang_altertable.html#alter_table_add_column).

Các đoạn Python trong mục 4 đến mục 7 nối tiếp nhau thành một tệp ví dụ, chẳng hạn `test_wallet_db.py`. Đây là mã dành cho môi trường kiểm thử riêng, không phải tập lệnh bảo trì database thực tế. Các kết quả được mô tả là kỳ vọng cần kiểm chứng, không phải báo cáo đã chạy.

## 2. Ba loại bằng chứng khác nhau

| Loại kiểm thử | Câu hỏi chính | Bằng chứng cần quan sát |
|---|---|---|
| Giao dịch | Nhiều thao tác có cùng thành công hoặc cùng bị hủy không? | Từng số dư, biên nhận, trạng thái kết nối sau commit hoặc rollback |
| Ràng buộc | Dữ liệu vi phạm có thực sự bị database từ chối không? | Ngoại lệ phù hợp và dữ liệu trước/sau không đổi |
| Migration | Schema và dữ liệu có được chuyển đúng giữa các phiên bản không? | Phiên bản, cột, chỉ mục, dữ liệu cũ, hành vi ghi mới, khả năng phục hồi khi lỗi |

Kiểm thử ràng buộc không thay thế kiểm thử giao dịch. Chẳng hạn, database có thể chặn số dư âm nhưng vẫn giữ một lần trừ tiền trước đó nếu ứng dụng chia nghiệp vụ thành nhiều commit. Kiểm thử migration cũng không chỉ là gọi hàm tạo bảng cuối cùng: cách đó bỏ qua đường nâng cấp dữ liệu lịch sử.

**Cô lập fixture** là việc ca kiểm thử không làm thay đổi dữ liệu của ca khác. Nó khác với **mức cô lập giao dịch** của hệ quản trị khi nhiều kết nối truy cập đồng thời. Bộ ví dụ sau chứng minh tính nguyên tử và tính độc lập của fixture; không tuyên bố đã kiểm chứng toàn bộ hành vi đồng thời hay khả năng phục hồi sau mất điện.

Luồng kiểm chứng cho mỗi ca đi qua cả nhánh thành công và nhánh lỗi, rồi luôn giải phóng fixture:

```mermaid
flowchart TD
    A["Tạo database fixture riêng"] --> B["Bật và xác nhận khóa ngoại"]
    B --> C["Tạo schema và dữ liệu xác định"]
    C --> D["Chụp trạng thái trước thao tác"]
    D --> E["Thực hiện nghiệp vụ hoặc migration"]
    E --> F{"Thành công?"}
    F -->|Có| G["Xác nhận commit và trạng thái đích"]
    F -->|Không| H["Xác nhận rollback và trạng thái ban đầu"]
    G --> I["Kiểm tra kết nối không còn transaction mở"]
    H --> I
    I --> J["Đóng kết nối và hủy fixture"]
```

Với ca từ chối đầu vào trước khi bắt đầu giao dịch, nhánh lỗi chỉ cần chứng minh không có ghi nào xảy ra. Với migration v2, snapshot phải bao gồm cả schema và revision, không chỉ hai bảng nghiệp vụ.

## 3. Hợp đồng dữ liệu và kết quả xác định

Hai ví ban đầu có dữ liệu như sau; đơn vị số dư và số tiền chuyển đều là **đồng VND nguyên**, không dùng số thực:

| `id` | `code` | `balance_vnd` |
|---:|---|---:|
| 1 | `WALLET-A` | 1.000 |
| 2 | `WALLET-B` | 200 |

Một lần chuyển hợp lệ với mã yêu cầu `REQ-001` chuyển 250 đồng từ ví 1 sang ví 2. Sau commit, số dư phải là 750 và 450; tổng vẫn là 1.200; có đúng một biên nhận chứa đúng nguồn, đích và số tiền.

Hợp đồng của mô hình:

1. Số dư là số nguyên không âm; số tiền chuyển là số nguyên dương.
2. Mã ví không được rỗng theo nghĩa `NULL` và không trùng. Chuỗi rỗng không bị cấm trong phiên bản mô hình này.
3. Nguồn và đích phải là hai ví khác nhau, có tồn tại.
4. Mã yêu cầu không được `NULL`, không trùng. Lặp mã yêu cầu bị từ chối và không làm thay đổi số dư lần nữa.
5. Ba thao tác trừ nguồn, cộng đích, ghi biên nhận nằm trong một giao dịch.

Quy tắc thứ tư mới là **ngăn ghi trùng**, chưa phải giao thức idempotency đầy đủ của API. Trả lại kết quả cũ cho yêu cầu giống hệt và từ chối cùng mã nhưng khác nội dung cần thêm hợp đồng ở lớp ứng dụng.

Không dùng thời gian hiện tại, UUID ngẫu nhiên, dữ liệu người dùng hay thứ tự hàng không được chỉ định để tạo kỳ vọng. Mọi truy vấn so sánh danh sách đều có `ORDER BY`. Đường dẫn thư mục tạm có thể khác giữa các lượt nhưng không phải dữ liệu nghiệp vụ và không nằm trong phép so sánh kết quả.

## 4. Sản phẩm mẫu: bộ kiểm thử database ví ngoại tuyến

**Kịch bản đầu-cuối:** Xây một tệp `test_wallet_db.py` bằng cách ghép nguyên các khối Python trong mục 4–7 theo đúng thứ tự. Tệp bao gồm fixture, schema v1, hàm chuyển ví, migration v2 và các lớp `unittest`; không cần tệp cấu hình hay dịch vụ ngoài. Đầu vào cố định là hai ví 1.000/200 đồng ở mục 3 và mã `REQ-001` chuyển 250 đồng.

**Đầu ra cần nghiệm thu:** Ca hợp lệ có số dư 750/450 và đúng một biên nhận; ca trùng mã hoặc thiếu ví đích giữ nguyên snapshot trước lời gọi lỗi. Chuỗi migration đưa database mới và database v1 hợp lệ đến revision 2, giữ dữ liệu cũ, điền tên hiển thị và tạo đúng chỉ mục. Ca tệp tạm đóng/mở lại phải còn cùng kết quả đã commit. Đây là các kỳ vọng của sản phẩm mẫu, không phải thông báo bộ kiểm thử đã được thực thi.

Bốn quyết định thiết kế cần đối chiếu khi đọc mã:

1. **Một fixture cho mỗi ca:** `setUp` tạo mới và `addCleanup` đóng kết nối, nên ca lỗi không thể làm bẩn dữ liệu của ca khác.
2. **Một chủ sở hữu giao dịch:** `transaction` bao cả các ghi lẫn commit; lỗi ở bước ghi biên nhận phải hoàn tác được cả hai cập nhật trước đó.
3. **Bằng chứng ở nhiều lớp:** Snapshot từng hàng phát hiện sai nghiệp vụ; SQL trực tiếp kiểm tra constraint; schema, revision và backfill cùng chứng minh đường nâng cấp thực sự.
4. **Tệp tạm chỉ khi cần mở lại:** Phần lớn ca dùng `:memory:` để cô lập đơn giản, còn ca đóng/mở dùng một đường dẫn do `TemporaryDirectory` tạo, không nhận đường dẫn hệ thống thật.

**Nhánh ngoại lệ:** Mã ví lịch sử dài 41 ký tự vẫn hợp lệ ở v1 nhưng làm backfill v2 vi phạm độ dài tên hiển thị. Ca tương ứng phải giữ nguyên dữ liệu, schema và revision 1; chỉ sửa dữ liệu tổng hợp trong fixture rồi mới thử lại. Không tăng revision để che lỗi.

### 4.1. Kết nối, transaction và schema phiên bản 1

SQLite cần bật kiểm tra khóa ngoại trên **mỗi kết nối**, trước khi bắt đầu giao dịch; bật nó khi giao dịch đang mở không có tác dụng. Vì vậy fixture vừa đặt vừa đọc lại cấu hình, thay vì cho rằng câu lệnh đã thành công. [SQLite: bật hỗ trợ khóa ngoại](https://www.sqlite.org/foreignkeys.html#fk_enable).

```python
import sqlite3
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


def open_test_db(path=":memory:"):
    if sys.version_info < (3, 12):
        raise RuntimeError("Ví dụ yêu cầu Python >= 3.12")
    if sqlite3.sqlite_version_info < (3, 37, 0):
        raise RuntimeError("Ví dụ yêu cầu SQLite >= 3.37.0")
    db = sqlite3.connect(path, autocommit=True)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        if db.execute("PRAGMA foreign_keys").fetchone() != (1,):
            raise RuntimeError("Fixture chưa bật được khóa ngoại")
        return db
    except BaseException:
        db.close()
        raise


@contextmanager
def transaction(db):
    if db.in_transaction:
        raise RuntimeError("Helper không hỗ trợ transaction lồng nhau")
    db.execute("BEGIN")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def revision(db):
    return db.execute("PRAGMA user_version").fetchone()[0]


def apply_v1(db):
    if revision(db) != 0:
        raise ValueError("v1 chỉ áp dụng cho fixture mới ở revision 0")
    with transaction(db):
        db.execute("""
            CREATE TABLE wallet (
                id INTEGER PRIMARY KEY,
                code TEXT NOT NULL UNIQUE,
                balance_vnd INTEGER NOT NULL
                    CHECK (
                        typeof(balance_vnd) = 'integer'
                        AND balance_vnd >= 0
                    )
            )
        """)
        db.execute("""
            CREATE TABLE transfer_receipt (
                request_id TEXT NOT NULL PRIMARY KEY,
                source_id INTEGER NOT NULL
                    REFERENCES wallet(id) ON DELETE RESTRICT,
                destination_id INTEGER NOT NULL
                    REFERENCES wallet(id) ON DELETE RESTRICT,
                amount_vnd INTEGER NOT NULL
                    CHECK (
                        typeof(amount_vnd) = 'integer'
                        AND amount_vnd > 0
                    ),
                CHECK (source_id <> destination_id)
            )
        """)
        db.execute("PRAGMA user_version = 1")


def seed_v1(db):
    with transaction(db):
        db.executemany(
            "INSERT INTO wallet(id, code, balance_vnd) VALUES (?, ?, ?)",
            [(1, "WALLET-A", 1000), (2, "WALLET-B", 200)],
        )


def data_snapshot(db):
    wallets = db.execute(
        "SELECT id, code, balance_vnd FROM wallet ORDER BY id"
    ).fetchall()
    receipts = db.execute("""
        SELECT request_id, source_id, destination_id, amount_vnd
        FROM transfer_receipt ORDER BY request_id
    """).fetchall()
    return wallets, receipts


def schema_snapshot(db):
    return db.execute("""
        SELECT type, name, tbl_name, sql
        FROM sqlite_schema
        WHERE name NOT LIKE ?
        ORDER BY type, name
    """, ("sqlite_%",)).fetchall()


class DatabaseCase(unittest.TestCase):
    def setUp(self):
        self.db = open_test_db()
        self.addCleanup(self.db.close)
        apply_v1(self.db)
        seed_v1(self.db)
```

`addCleanup` đăng ký đóng kết nối ngay khi mở được, kể cả nếu việc tạo schema hoặc dữ liệu sau đó thất bại. Không dùng một kết nối toàn cục cho cả lớp. Mỗi phương thức kiểm thử nhận lại đúng hai ví ban đầu.

Các giá trị dữ liệu được truyền bằng `?` và tuple hoặc danh sách tuple. Không ghép mã yêu cầu, mã ví hay số tiền vào SQL. Tên bảng, DDL, biểu thức ràng buộc và các số revision trong `PRAGMA` là hằng cấu trúc do bài học định nghĩa, không nhận đầu vào bên ngoài.

`typeof(...)` kiểm tra kiểu được lưu sau cơ chế affinity của SQLite, không phải kiểu gốc của đối tượng Python. Ví dụ chuỗi biểu diễn số nguyên có thể được chuyển thành integer khi ghi. Lớp ứng dụng vẫn phải xác thực kiểu đầu vào của chính mình; kiểm thử bên dưới dùng `1.5` để tạo giá trị không nguyên thực sự.

`CHECK` không thay thế `NOT NULL`: biểu thức `CHECK` cho kết quả `NULL` không được xem là vi phạm. Vì vậy hai loại ràng buộc được viết riêng. [SQLite: CHECK và NOT NULL](https://www.sqlite.org/lang_createtable.html#check_constraints).

### 4.2. Ai sở hữu transaction?

Helper `transaction` sở hữu toàn bộ `BEGIN` tới `COMMIT` hoặc `ROLLBACK`. Hàm nghiệp vụ không được tự commit giữa chừng. Khối `try` bao gồm cả `COMMIT`, vì một số ràng buộc trì hoãn có thể chỉ báo lỗi khi commit; schema mẫu hiện dùng khóa ngoại kiểm tra ngay.

Không bọc toàn bộ test trong một transaction ngoài rồi gọi helper này bên trong. SQLite không hỗ trợ lồng `BEGIN`; nếu cần ranh giới lồng nhau phải thiết kế với `SAVEPOINT`, nhưng savepoint không chứng minh giao dịch ngoài đã commit. [SQLite: quản lý giao dịch](https://www.sqlite.org/lang_transaction.html).

Bài dùng từng câu lệnh `execute`, không dùng một chuỗi script che khuất ranh giới giao dịch. Không đổi `autocommit` giữa chừng để “sửa” lỗi kiểm thử.

## 5. Kiểm thử giao dịch bằng trạng thái trước và sau

### 5.1. Hàm nghiệp vụ mẫu

```python
def transfer(db, request_id, source_id, destination_id, amount_vnd):
    if type(amount_vnd) is not int or amount_vnd <= 0:
        raise ValueError("amount_must_be_positive_integer")
    if source_id == destination_id:
        raise ValueError("wallets_must_differ")

    with transaction(db):
        debit = db.execute("""
            UPDATE wallet
            SET balance_vnd = balance_vnd - ?
            WHERE id = ? AND balance_vnd >= ?
        """, (amount_vnd, source_id, amount_vnd))
        if debit.rowcount != 1:
            raise ValueError("source_missing_or_insufficient")

        credit = db.execute("""
            UPDATE wallet SET balance_vnd = balance_vnd + ? WHERE id = ?
        """, (amount_vnd, destination_id))
        if credit.rowcount != 1:
            raise ValueError("destination_missing")

        db.execute("""
            INSERT INTO transfer_receipt(
                request_id, source_id, destination_id, amount_vnd
            ) VALUES (?, ?, ?, ?)
        """, (request_id, source_id, destination_id, amount_vnd))


class TransactionTests(DatabaseCase):
    def test_success_commits_exact_result(self):
        transfer(self.db, "REQ-001", 1, 2, 250)
        self.assertEqual(
            data_snapshot(self.db),
            (
                [(1, "WALLET-A", 750), (2, "WALLET-B", 450)],
                [("REQ-001", 1, 2, 250)],
            ),
        )
        self.assertFalse(self.db.in_transaction)

    def test_missing_destination_rolls_back_debit(self):
        before = data_snapshot(self.db)
        with self.assertRaisesRegex(ValueError, "destination_missing"):
            transfer(self.db, "REQ-NO-DEST", 1, 999, 250)
        self.assertEqual(data_snapshot(self.db), before)
        self.assertFalse(self.db.in_transaction)

    def test_duplicate_receipt_rolls_back_both_updates(self):
        transfer(self.db, "REQ-001", 1, 2, 250)
        after_first_commit = data_snapshot(self.db)
        with self.assertRaises(sqlite3.IntegrityError):
            transfer(self.db, "REQ-001", 1, 2, 100)
        self.assertEqual(data_snapshot(self.db), after_first_commit)
        self.assertFalse(self.db.in_transaction)

        # Kết nối phải còn dùng được sau rollback.
        transfer(self.db, "REQ-002", 2, 1, 50)
        wallets, receipts = data_snapshot(self.db)
        self.assertEqual(
            wallets, [(1, "WALLET-A", 800), (2, "WALLET-B", 400)]
        )
        self.assertEqual(
            receipts,
            [("REQ-001", 1, 2, 250), ("REQ-002", 2, 1, 50)],
        )

    def test_insufficient_funds_preserves_state(self):
        before = data_snapshot(self.db)
        with self.assertRaisesRegex(ValueError, "source_missing_or_insufficient"):
            transfer(self.db, "REQ-TOO-MUCH", 1, 2, 1001)
        self.assertEqual(data_snapshot(self.db), before)
        self.assertFalse(self.db.in_transaction)

    def test_invalid_amount_never_changes_data(self):
        before = data_snapshot(self.db)
        for amount in (0, -1, 1.5, True):
            with self.subTest(amount=amount):
                with self.assertRaisesRegex(ValueError, "positive_integer"):
                    transfer(self.db, "REQ-BAD-AMOUNT", 1, 2, amount)
                self.assertEqual(data_snapshot(self.db), before)
                self.assertFalse(self.db.in_transaction)
```

Điểm quan trọng của ca trùng biên nhận là lỗi xuất hiện **sau hai lệnh cập nhật**. Chỉ gây lỗi trước thao tác ghi đầu tiên sẽ không chứng minh khả năng hoàn tác các ghi đã xảy ra. Sau lần chuyển đầu, trạng thái đúng là 750/450; lần chuyển trùng không được làm thành 650/550. Lần chuyển tiếp theo có mã khác phải hoạt động bình thường.

Phép so sánh toàn bộ số dư mạnh hơn việc chỉ kiểm tra tổng. Hai ví cùng không thay đổi cũng có tổng 1.200, nhưng không phải kết quả đúng của lần chuyển 250. Biên nhận đúng giúp phát hiện trường hợp cập nhật số dư nhưng quên ghi thông tin giao dịch.

Không dùng mock của `execute()` để thay thế các ca này. Mock hữu ích cho một số tương tác lớp ngoài, nhưng không thể chứng minh database thực thi rollback và constraint.

## 6. Kiểm thử ràng buộc trực tiếp, không đi vòng qua validation

Để kiểm tra database, cố ý ghi trực tiếp bằng SQL trong fixture. Nếu mọi trường hợp sai đều bị hàm `transfer` chặn trước, bài kiểm thử có thể xanh dù schema thiếu ràng buộc.

Mỗi hàng sai cần chỉ ra một nguyên nhân chính. Chẳng hạn, ca khóa ngoại dùng số tiền dương, mã yêu cầu mới và hai ID khác nhau; như vậy lỗi không bị che bởi `CHECK` khác.

```python
class ConstraintTests(DatabaseCase):
    def test_invalid_rows_are_rejected_without_changes(self):
        wallet_sql = (
            "INSERT INTO wallet(id, code, balance_vnd) VALUES (?, ?, ?)"
        )
        receipt_sql = """
            INSERT INTO transfer_receipt(
                request_id, source_id, destination_id, amount_vnd
            ) VALUES (?, ?, ?, ?)
        """
        cases = [
            ("unique_code", wallet_sql, (3, "WALLET-A", 0)),
            ("not_null_code", wallet_sql, (3, None, 0)),
            ("not_null_balance", wallet_sql, (3, "WALLET-C", None)),
            ("nonnegative_balance", wallet_sql, (3, "WALLET-C", -1)),
            ("integer_balance", wallet_sql, (3, "WALLET-C", 1.5)),
            ("source_fk", receipt_sql, ("BAD-SRC", 999, 2, 10)),
            ("destination_fk", receipt_sql, ("BAD-DST", 1, 999, 10)),
            ("different_wallets", receipt_sql, ("BAD-SAME", 1, 1, 10)),
            ("positive_amount", receipt_sql, ("BAD-ZERO", 1, 2, 0)),
            ("integer_amount", receipt_sql, ("BAD-FRACTION", 1, 2, 1.5)),
            ("not_null_request", receipt_sql, (None, 1, 2, 10)),
            (
                "update_check",
                "UPDATE wallet SET balance_vnd = ? WHERE id = ?",
                (-1, 1),
            ),
        ]
        before = data_snapshot(self.db)
        for label, sql, parameters in cases:
            with self.subTest(constraint=label):
                with self.assertRaises(sqlite3.IntegrityError):
                    with transaction(self.db):
                        self.db.execute(sql, parameters)
                self.assertEqual(data_snapshot(self.db), before)
                self.assertFalse(self.db.in_transaction)

    def test_zero_balance_is_valid(self):
        with transaction(self.db):
            self.db.execute(
                "INSERT INTO wallet(id, code, balance_vnd) VALUES (?, ?, ?)",
                (3, "WALLET-C", 0),
            )
        self.assertEqual(
            self.db.execute(
                "SELECT balance_vnd FROM wallet WHERE id = ?", (3,)
            ).fetchone(),
            (0,),
        )

    def test_referenced_wallet_cannot_be_deleted(self):
        transfer(self.db, "REQ-001", 1, 2, 250)
        before = data_snapshot(self.db)
        with self.assertRaises(sqlite3.IntegrityError):
            with transaction(self.db):
                self.db.execute("DELETE FROM wallet WHERE id = ?", (1,))
        self.assertEqual(data_snapshot(self.db), before)
```

Mẫu “hành động hợp lệ sát biên” như số dư bằng 0 giúp phát hiện ràng buộc bị viết quá chặt thành `> 0`. Ca xóa kiểm tra đúng chính sách `ON DELETE RESTRICT`, không mặc định rằng mọi khóa ngoại đều cascade.

Không bắt `Exception` rồi cho kiểm thử qua. Một lỗi sai tên bảng cũng là ngoại lệ nhưng không phải bằng chứng constraint. Bài dùng `sqlite3.IntegrityError` và thiết kế đầu vào không mâu thuẫn nhiều ràng buộc cùng lúc. Khi cần phân biệt chi tiết hơn, có thể kiểm tra mã lỗi SQLite phù hợp với phiên bản đã khóa, thay vì phụ thuộc nguyên văn thông báo lỗi.

## 7. Kiểm thử migration với schema mới và dữ liệu lịch sử

### 7.1. Migration phiên bản 2

Phiên bản 2 thêm tên hiển thị dài tối đa 40 ký tự và một chỉ mục tra cứu biên nhận theo ví nguồn. Dữ liệu cũ được điền `display_name` bằng `code`; mặc định của dòng mới là chuỗi rỗng.

Có một tiền điều kiện cần kiểm chứng: mã ví lịch sử phải không dài quá 40 ký tự. Schema v1 chưa cấm mã dài, nên cần kiểm thử cả trường hợp nâng cấp thất bại có chủ đích, không chỉ dữ liệu đẹp.

`PRAGMA user_version` là số dành cho ứng dụng sử dụng; SQLite không tự vận hành chuỗi migration dựa trên nó. Trong ví dụ, mỗi revision được tăng **ở cuối cùng trong cùng transaction** với thay đổi schema và dữ liệu. [SQLite: user_version](https://www.sqlite.org/pragma.html#pragma_user_version).

```python
def apply_v2(db):
    if revision(db) != 1:
        raise ValueError("v2 yêu cầu revision 1")
    with transaction(db):
        db.execute("""
            ALTER TABLE wallet ADD COLUMN display_name TEXT NOT NULL
            DEFAULT '' CHECK (length(display_name) <= 40)
        """)
        db.execute("""
            CREATE INDEX idx_receipt_source
            ON transfer_receipt(source_id)
        """)
        db.execute(
            "UPDATE wallet SET display_name = code WHERE display_name = ?",
            ("",),
        )
        db.execute("PRAGMA user_version = 2")


def apply_all(db):
    current = revision(db)
    if current == 0:
        apply_v1(db)
        current = 1
    if current == 1:
        apply_v2(db)
        current = 2
    if current != 2:
        raise ValueError("unsupported_revision")


class MigratedConstraintTests(ConstraintTests):
    def setUp(self):
        super().setUp()
        apply_v2(self.db)


class MigrationTests(unittest.TestCase):
    def make_db(self):
        db = open_test_db()
        self.addCleanup(db.close)
        return db

    def test_empty_database_reaches_latest_contract(self):
        db = self.make_db()
        apply_all(db)
        self.assertEqual(revision(db), 2)
        self.assertEqual(data_snapshot(db), ([], []))
        columns = db.execute("PRAGMA table_info(wallet)").fetchall()
        display = next(row for row in columns if row[1] == "display_name")
        self.assertEqual(display[2:5], ("TEXT", 1, "''"))
        indexes = db.execute("PRAGMA index_list(transfer_receipt)").fetchall()
        self.assertIn("idx_receipt_source", [row[1] for row in indexes])
        index_columns = db.execute(
            "PRAGMA index_info(idx_receipt_source)"
        ).fetchall()
        self.assertEqual([row[2] for row in index_columns], ["source_id"])

        with transaction(db):
            db.execute(
                "INSERT INTO wallet(id, code, balance_vnd) VALUES (?, ?, ?)",
                (1, "NEW-WALLET", 0),
            )
        self.assertEqual(
            db.execute(
                "SELECT display_name FROM wallet WHERE id = ?", (1,)
            ).fetchone(),
            ("",),
        )
        for invalid_name in (None, "X" * 41):
            with self.subTest(display_name=invalid_name):
                with self.assertRaises(sqlite3.IntegrityError):
                    with transaction(db):
                        db.execute(
                            "UPDATE wallet SET display_name = ? WHERE id = ?",
                            (invalid_name, 1),
                        )
                self.assertEqual(
                    db.execute(
                        "SELECT display_name FROM wallet WHERE id = ?", (1,)
                    ).fetchone(),
                    ("",),
                )
        with transaction(db):
            db.execute(
                "UPDATE wallet SET display_name = ? WHERE id = ?",
                ("X" * 40, 1),
            )
        self.assertEqual(
            db.execute(
                "SELECT display_name FROM wallet WHERE id = ?", (1,)
            ).fetchone(),
            ("X" * 40,),
        )

    def test_upgrade_preserves_data_and_repeated_runner_is_noop(self):
        db = self.make_db()
        apply_v1(db)
        seed_v1(db)
        transfer(db, "REQ-001", 1, 2, 250)
        before = data_snapshot(db)
        apply_all(db)
        self.assertEqual(revision(db), 2)
        self.assertEqual(data_snapshot(db), before)
        self.assertEqual(
            db.execute(
                "SELECT id, display_name FROM wallet ORDER BY id"
            ).fetchall(),
            [(1, "WALLET-A"), (2, "WALLET-B")],
        )
        schema_after = schema_snapshot(db)
        names_after = db.execute(
            "SELECT id, display_name FROM wallet ORDER BY id"
        ).fetchall()
        apply_all(db)
        self.assertEqual(revision(db), 2)
        self.assertEqual(data_snapshot(db), before)
        self.assertEqual(schema_snapshot(db), schema_after)
        self.assertEqual(
            db.execute(
                "SELECT id, display_name FROM wallet ORDER BY id"
            ).fetchall(),
            names_after,
        )
        self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        self.assertFalse(db.in_transaction)

    def test_bad_historical_data_rolls_back_whole_revision(self):
        db = self.make_db()
        apply_v1(db)
        seed_v1(db)
        with transaction(db):
            db.execute(
                "INSERT INTO wallet(id, code, balance_vnd) VALUES (?, ?, ?)",
                (3, "L" * 41, 0),
            )
        before_data = data_snapshot(db)
        before_schema = schema_snapshot(db)
        with self.assertRaises(sqlite3.IntegrityError):
            apply_v2(db)
        self.assertEqual(revision(db), 1)
        self.assertEqual(data_snapshot(db), before_data)
        self.assertEqual(schema_snapshot(db), before_schema)
        self.assertFalse(db.in_transaction)

        # Chỉ sửa dữ liệu tổng hợp trong fixture này rồi thử lại.
        with transaction(db):
            db.execute("UPDATE wallet SET code = ? WHERE id = ?", ("WALLET-C", 3))
        apply_v2(db)
        self.assertEqual(revision(db), 2)
        self.assertEqual(
            db.execute(
                "SELECT display_name FROM wallet WHERE id = ?", (3,)
            ).fetchone(),
            ("WALLET-C",),
        )

    def test_unknown_future_revision_is_rejected(self):
        db = self.make_db()
        db.execute("PRAGMA user_version = 99")
        before_schema = schema_snapshot(db)
        with self.assertRaisesRegex(ValueError, "unsupported_revision"):
            apply_all(db)
        self.assertEqual(revision(db), 99)
        self.assertEqual(schema_snapshot(db), before_schema)

    def test_commit_and_migration_survive_reopen_in_temp_file(self):
        with TemporaryDirectory(prefix="wallet-db-test-") as directory:
            path = Path(directory) / "fixture.sqlite3"
            db = open_test_db(path)
            try:
                apply_v1(db)
                seed_v1(db)
                apply_all(db)
                transfer(db, "REQ-001", 1, 2, 250)
            finally:
                db.close()

            reopened = open_test_db(path)
            try:
                self.assertEqual(revision(reopened), 2)
                self.assertEqual(
                    data_snapshot(reopened),
                    (
                        [(1, "WALLET-A", 750), (2, "WALLET-B", 450)],
                        [("REQ-001", 1, 2, 250)],
                    ),
                )
                self.assertEqual(
                    reopened.execute(
                        "SELECT id, display_name FROM wallet ORDER BY id"
                    ).fetchall(),
                    [(1, "WALLET-A"), (2, "WALLET-B")],
                )
            finally:
                reopened.close()


if __name__ == "__main__":
    unittest.main()
```

### 7.2. Đọc đúng ý nghĩa các kiểm thử migration

- **Database mới:** đi qua chuỗi 0 → 1 → 2, kiểm tra cột, mặc định, chỉ mục và khả năng ghi dữ liệu mới. Ca biên 40 ký tự hợp lệ, 41 ký tự bị từ chối.
- **Database lịch sử:** tạo đúng schema v1 và cả biên nhận trước khi nâng cấp. Kiểm tra không mất, nhân đôi hay sửa số dư và biên nhận; tên hiển thị được điền đúng.
- **Ràng buộc sau nâng cấp:** `MigratedConstraintTests` kế thừa toàn bộ các ca ràng buộc để kiểm tra chúng vẫn được thực thi sau migration, không chỉ tồn tại tên bảng.
- **Lặp runner:** gọi `apply_all` ở revision 2 không làm lại DDL hoặc backfill. Điều đó không có nghĩa từng hàm `apply_v2` phải chạy trực tiếp hai lần; nó yêu cầu đầu vào là revision 1.
- **Lỗi dữ liệu lịch sử:** mã dài làm bước backfill thất bại sau khi đã thêm cột và chỉ mục. Schema, dữ liệu và revision phải cùng trở lại v1. Không nâng revision bằng tay để bỏ qua lỗi.
- **Đóng/mở lại:** chứng minh dữ liệu được commit và metadata migration còn trong tệp fixture, thay vì chỉ nhìn thấy ghi chưa commit trên cùng kết nối. Đây không phải thử nghiệm chịu lỗi phần cứng.

`integrity_check` không phát hiện vi phạm khóa ngoại, nên ví dụ chạy cả `foreign_key_check`. Hai kiểm tra này bổ sung cho các assertion nghiệp vụ, không thay thế chúng. [SQLite: integrity_check và foreign_key_check](https://www.sqlite.org/pragma.html#pragma_integrity_check).

Mỗi revision trong ví dụ là một đơn vị nguyên tử riêng. Nếu chuỗi 0 → 1 → 2 lỗi ở v2, v1 đã commit vẫn còn; không được kỳ vọng toàn bộ chuỗi quay về 0. Với migration SQLite đang minh họa, DDL và backfill nằm trong explicit transaction. Không suy rộng bảo đảm đó cho mọi lệnh quản trị hay mọi hệ quản trị.

Đây là runner tuyến tính tối giản cho bài học. Với ứng dụng dùng công cụ migration, kiểm thử phải gọi chính revision và runner của dự án, dùng fixture lịch sử được quản lý trong kho mã. Không viết bản sao migration “tương đương” chỉ cho test, vì bản sao có thể đúng trong khi bản được phát hành sai. Downgrade chỉ cần được kiểm thử khi sản phẩm có cam kết hỗ trợ; không tự cho rằng mọi chuyển đổi dữ liệu đều đảo ngược được.

## 8. Những giới hạn cần đưa vào chiến lược kiểm thử ứng dụng

### 8.1. Không dùng SQLite để đại diện cho mọi database

Nếu ứng dụng phát hành trên PostgreSQL hoặc hệ quản trị khác, bộ SQLite này giúp học và kiểm tra riêng phần SQLite, nhưng không chứng minh hành vi của engine đích. Cần một bộ tích hợp riêng trên **instance tạm, ngoại tuyến hoặc mạng kiểm thử cô lập**, đúng engine, phiên bản và cấu hình phát hành. Đặc biệt chú ý kiểu dữ liệu, collation, xử lý `NULL`, khóa, mức cô lập, ràng buộc trì hoãn và DDL.

Không thay engine trong test rồi kết luận tính đúng đắn chỉ vì API repository giống nhau. Với SQLAlchemy hay ORM khác, kiểm thử migration cũng phải mở kết nối tới database cô lập và đi qua cơ chế migration thực của ứng dụng.

### 8.2. Đồng thời là một hợp đồng khác

Ví dụ dùng một kết nối cho mỗi ca nghiệp vụ. Nó không phát hiện đầy đủ lost update, deadlock, tranh chấp mã yêu cầu giữa hai tiến trình hoặc chính sách retry. Kiểm thử các tình huống đó cần ít nhất hai kết nối tới cùng database fixture, phối hợp bằng hàng rào đồng bộ có kiểm soát và kiểm tra kết quả cuối; không dùng `sleep` như bằng chứng thứ tự chắc chắn.

Hai kết nối tới `:memory:` thông thường là hai database khác nhau, nên không thể dùng chúng để chứng minh chia sẻ commit. Bài chọn tệp tạm cho ca mở lại kết nối. Khi cần mở rộng, mọi kết nối vẫn phải bật và xác nhận khóa ngoại riêng.

### 8.3. Transaction database không bao phủ tác dụng ngoài

Rollback các bảng không tự thu hồi một email, lời gọi HTTP hay thông điệp đã gửi. Không thêm các tác dụng đó vào fixture này. Trong ứng dụng có tác vụ nền, cần thiết kế và kiểm thử riêng hợp đồng giữa commit và phát thông điệp, chẳng hạn lưu bản ghi outbox cùng giao dịch rồi kiểm tra tiến trình phát ở lớp khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể và kiểm chứng |
|---|---|---|
| Ví nguồn vẫn giảm sau lỗi ví đích | Có commit giữa chừng hoặc thiếu transaction, làm mất tính nguyên tử | Bỏ commit riêng lẻ; đặt trừ, cộng và ghi biên nhận trong cùng `transaction`. Gây lỗi sau lần trừ và so sánh toàn bộ snapshot trước/sau. |
| Khóa ngoại sai vẫn được chấp nhận | Chưa bật trên kết nối hiện tại hoặc bật sau `BEGIN`, nên test xanh giả | Đặt `PRAGMA foreign_keys = ON` ngay khi mở từng kết nối; đọc lại phải được `(1,)` trước `BEGIN`, rồi thử một hàng chỉ sai khóa ngoại. |
| Gặp lỗi transaction lồng nhau | Fixture mở transaction ngoài hàm nghiệp vụ; `BEGIN` bên trong bị từ chối | Bỏ transaction bọc ngoài trong các ca kiểm tra helper này; để một chủ sở hữu ranh giới và xác nhận `in_transaction` là false trước/sau lời gọi. |
| Chỉ kiểm thử riêng lẻ mới qua | Dùng chung dữ liệu hoặc phụ thuộc thứ tự, khiến ca sau nhận số dư đã đổi | Tạo database mới trong từng `setUp`, bỏ kết nối toàn cục và đăng ký cleanup ngay sau mở; kiểm tra mỗi ca bắt đầu ở 1.000/200. |
| Migration chỉ qua trên database trống | Không tạo schema v1 và giá trị lịch sử sát biên nên bỏ sót lỗi backfill | Dựng v1 thật; thêm ca mã 40 ký tự được nâng cấp và 41 ký tự bị từ chối. Xác nhận lỗi giữ nguyên cả dữ liệu, schema và revision. |
| Sau lỗi còn cột mới nhưng revision cũ | DDL, backfill và revision không nằm trong cùng transaction; nâng cấp bị dở dang | Đưa cả ba vào `transaction`, đặt revision cuối cùng. Giữ ca backfill lỗi để so sánh schema, revision và dữ liệu trước/sau. |
| Đóng/mở lại không thấy dữ liệu | Chỉ quan sát ghi chưa commit, mở nhầm tệp hoặc mở `:memory:` mới | Dùng cùng đường dẫn trong `TemporaryDirectory`, commit SQL tường minh trước khi đóng, rồi mở lại bằng `open_test_db(path)` và đối chiếu snapshot. |

Khi có lỗi, giữ thông tin phiên bản Python, phiên bản thư viện SQLite, tên ca và dữ liệu tổng hợp gây lỗi. Không ghi connection string thật hoặc dữ liệu nhạy cảm vào báo cáo. Không “chữa” bài kiểm thử bằng cách tắt ràng buộc hay nuốt ngoại lệ.

## Bài thực hành

Mỗi bài bắt đầu từ một fixture v1 mới, ví 1 có 1.000 đồng và ví 2 có 200 đồng, chưa có biên nhận. Các bài độc lập, không cộng dồn dữ liệu. Viết mỗi lời giải thành phương thức kiểm thử trong một lớp kế thừa `DatabaseCase`, đặt trước `unittest.main()`; các hàm sản phẩm mẫu đã có sẵn.

1. **Chuyển hết số dư:** Chuyển 1.000 đồng từ ví 1 sang ví 2 với mã `REQ-ALL`. Yêu cầu đầu ra là snapshot đầy đủ hai ví và một biên nhận đúng, đồng thời kết nối không còn transaction mở.
2. **Ví nguồn không tồn tại:** Gọi chuyển 250 đồng từ ví 999 sang ví 2, mã `REQ-NO-SRC`. Kiểm tra đúng lỗi miền dữ liệu, snapshot không đổi và không còn transaction mở; không chỉ kiểm tra có ngoại lệ.
3. **UNIQUE khi cập nhật:** Ghi SQL trực tiếp đổi mã ví 2 thành `WALLET-A`; chỉ dữ kiện này vi phạm ràng buộc. Yêu cầu `sqlite3.IntegrityError`, snapshot không đổi, rồi cập nhật cùng ví thành `WALLET-C` và kiểm tra thành công với số dư không đổi, không có biên nhận.
4. **Nâng cấp sát biên:** Ở v1, đổi mã ví 2 thành chuỗi gồm đúng 40 ký tự `Z`, sau đó nâng cấp bằng `apply_all`. Kiểm tra revision 2, hai tên hiển thị được backfill đúng, số dư và biên nhận không đổi. Gọi lại runner và chứng minh cả schema lẫn dữ liệu không đổi.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải 4 bài thực hành</summary>

**Bài 1.** Ví nguồn về 0, ví đích thành 1.200; biên nhận phải ghi đúng 1.000. So sánh từng hàng tránh việc chỉ kiểm tra tổng mà bỏ sót nghiệp vụ chưa thực hiện.

```python
def test_exercise_transfer_all(self):
    transfer(self.db, "REQ-ALL", 1, 2, 1000)
    self.assertEqual(
        data_snapshot(self.db),
        (
            [(1, "WALLET-A", 0), (2, "WALLET-B", 1200)],
            [("REQ-ALL", 1, 2, 1000)],
        ),
    )
    self.assertFalse(self.db.in_transaction)
```

**Bài 2.** Nguồn không tồn tại làm `rowcount` của lệnh trừ bằng 0, cùng nhánh lỗi với thiếu số dư theo hợp đồng hiện tại. Không được tạo biên nhận hay đổi ví đích.

```python
def test_exercise_missing_source(self):
    before = data_snapshot(self.db)
    with self.assertRaisesRegex(ValueError, "source_missing_or_insufficient"):
        transfer(self.db, "REQ-NO-SRC", 999, 2, 250)
    self.assertEqual(data_snapshot(self.db), before)
    self.assertFalse(self.db.in_transaction)
```

**Bài 3.** UPDATE phải chịu UNIQUE giống INSERT. Lần cập nhật hợp lệ sau rollback còn chứng minh kết nối chưa bị bỏ trong giao dịch lỗi.

```python
def test_exercise_unique_update(self):
    before = data_snapshot(self.db)
    with self.assertRaises(sqlite3.IntegrityError):
        with transaction(self.db):
            self.db.execute(
                "UPDATE wallet SET code = ? WHERE id = ?", ("WALLET-A", 2)
            )
    self.assertEqual(data_snapshot(self.db), before)
    self.assertFalse(self.db.in_transaction)

    with transaction(self.db):
        self.db.execute(
            "UPDATE wallet SET code = ? WHERE id = ?", ("WALLET-C", 2)
        )
    self.assertEqual(
        data_snapshot(self.db),
        ([(1, "WALLET-A", 1000), (2, "WALLET-C", 200)], []),
    )
    self.assertFalse(self.db.in_transaction)
```

**Bài 4.** Độ dài 40 phải hợp lệ; đây là đối chứng cho nhánh 41 ký tự bị từ chối. Snapshot nghiệp vụ không chứa cột mới nên cần kiểm tra riêng `display_name`.

```python
def test_exercise_migration_boundary(self):
    code_40 = "Z" * 40
    with transaction(self.db):
        self.db.execute(
            "UPDATE wallet SET code = ? WHERE id = ?", (code_40, 2)
        )
    before = data_snapshot(self.db)
    apply_all(self.db)
    self.assertEqual(revision(self.db), 2)
    self.assertEqual(data_snapshot(self.db), before)
    expected_names = [(1, "WALLET-A"), (2, code_40)]
    names_sql = "SELECT id, display_name FROM wallet ORDER BY id"
    self.assertEqual(self.db.execute(names_sql).fetchall(), expected_names)

    schema_after = schema_snapshot(self.db)
    apply_all(self.db)
    self.assertEqual(revision(self.db), 2)
    self.assertEqual(schema_snapshot(self.db), schema_after)
    self.assertEqual(data_snapshot(self.db), before)
    self.assertEqual(self.db.execute(names_sql).fetchall(), expected_names)
    self.assertFalse(self.db.in_transaction)
```

</details>

## Câu hỏi tự kiểm tra

1. Tại sao chỉ có `assertRaises(IntegrityError)` cho mã yêu cầu trùng chưa đủ chứng minh rollback toàn bộ nghiệp vụ?
2. Nếu hai yêu cầu đồng thời cùng mã chỉ được làm đổi số dư một lần, cần bằng chứng nào ngoài bộ kiểm thử một kết nối?
3. Với `autocommit=True` của Python 3.12, vì sao mẫu dùng SQL `COMMIT` và `ROLLBACK` thay cho hai phương thức cùng tên trên connection?
4. Tại sao cột có `CHECK(balance_vnd >= 0)` vẫn cần `NOT NULL`?
5. Hai kết nối `:memory:` riêng có chứng minh dữ liệu đã commit được kết nối khác nhìn thấy không? Nếu không, dùng fixture nào?
6. Vì sao `UNIQUE(request_id)` chỉ ngăn ghi trùng, chưa đủ làm API idempotent?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Ngoại lệ chỉ nói thao tác vi phạm bị từ chối, không nói hai cập nhật trước đó đã được hoàn tác. Phải gây lỗi sau các cập nhật, so sánh số dư cùng biên nhận trước/sau và kiểm tra kết nối tiếp tục dùng được.
2. Cần hai kết nối tới cùng database fixture tạm, phối hợp thời điểm bằng cơ chế đồng bộ có kiểm soát; kiểm tra đúng một biên nhận, số dư đổi đúng một lần và phản hồi mỗi lời gọi theo hợp đồng retry/idempotency. Bộ một kết nối không chứng minh cạnh tranh giữa các yêu cầu, còn `sleep` không đảm bảo thứ tự.
3. Trong chế độ `autocommit=True`, hai phương thức `commit()` và `rollback()` không có tác dụng. Mẫu chủ động mở transaction bằng SQL `BEGIN`, nên kết thúc bằng SQL để thật sự commit hoặc hoàn tác.
4. Khi giá trị là `NULL`, biểu thức CHECK có thể cho kết quả `NULL`, không bị coi là vi phạm. `NOT NULL` là điều kiện riêng để cấm giá trị thiếu, còn CHECK kiểm tra miền giá trị.
5. Không: chúng thường là hai database khác nhau. Dùng một tệp trong `TemporaryDirectory`, commit rồi đóng/mở lại cùng đường dẫn; mỗi kết nối vẫn cần bật và xác nhận khóa ngoại riêng.
6. UNIQUE từ chối lần ghi lặp nhưng không định nghĩa phản hồi API. Hợp đồng đầy đủ còn phải phân biệt cùng mã/cùng nội dung để trả kết quả cũ với cùng mã/khác nội dung để báo xung đột, kể cả khi có yêu cầu đồng thời.

</details>

## Checklist trước khi xuất bản

- [ ] Fixture chỉ do kiểm thử tạo bằng `:memory:` hoặc tệp trong `TemporaryDirectory`, không nhận đường dẫn hay dữ liệu thật.
- [ ] Mỗi ca có kết nối và dữ liệu v1 riêng; kết nối được đăng ký cleanup ngay sau khi mở.
- [ ] Phiên bản Python/SQLite đáp ứng điều kiện và khóa ngoại được đọc lại bằng `PRAGMA foreign_keys` trên từng kết nối trước `BEGIN`.
- [ ] Giá trị dữ liệu trong SQL dùng bound parameters; DDL và revision là các hằng cấu trúc do mã kiểm thử sở hữu.
- [ ] Ca thành công đối chiếu đúng từng ví, từng biên nhận và không còn transaction mở.
- [ ] Ít nhất một ca gây lỗi sau thao tác ghi đầu tiên, xác nhận snapshot không đổi và kết nối vẫn dùng được.
- [ ] Constraint được kiểm tra bằng SQL trực tiếp, đầu vào chỉ sai một điều kiện chính và ngoại lệ là `sqlite3.IntegrityError`.
- [ ] Có giá trị hợp lệ sát biên: số dư 0 và tên hiển thị 40 ký tự, bên cạnh ca vi phạm tương ứng.
- [ ] Migration được kiểm tra từ cả database mới và schema v1 có dữ liệu; revision, schema, backfill và hành vi ghi mới đều có assertion.
- [ ] Backfill lỗi giữ nguyên schema, dữ liệu, revision; lặp runner ở revision mới không thay đổi trạng thái.
- [ ] Ca tệp tạm đóng/mở lại vẫn thấy dữ liệu và revision đã commit; mọi danh sách so sánh có thứ tự xác định.
- [ ] Kết luận nêu đúng giới hạn: kiểm thử SQLite một kết nối không thay cho engine đích, đồng thời hoặc tác dụng ngoài database.

## Tổng kết

Điểm cốt lõi là kiểm tra **hợp đồng dữ liệu quan sát được**. Fixture cô lập và dữ liệu xác định làm cho sai lệch tái hiện được; constraint bảo vệ từng hàng và quan hệ; transaction bảo vệ nhiều thao tác cùng lúc; migration phải giữ đúng cả schema lẫn dữ liệu qua quá trình nâng cấp.

## Tài liệu tham khảo

- [Python 3.12: sqlite3](https://docs.python.org/3.12/library/sqlite3.html): Tra cứu chế độ `autocommit`, `in_transaction`, ngoại lệ và cách truyền tham số khi thực thi SQL.
- [SQLite: Transaction](https://www.sqlite.org/lang_transaction.html): Tra cứu `BEGIN`, `COMMIT`, `ROLLBACK` và giới hạn lồng giao dịch.
- [SQLite: Foreign Key Support](https://www.sqlite.org/foreignkeys.html): Tra cứu cách bật khóa ngoại trên từng kết nối, thời điểm cấu hình và hành vi `ON DELETE RESTRICT`.
- [SQLite: CREATE TABLE](https://www.sqlite.org/lang_createtable.html): Tra cứu `CHECK`, `NOT NULL`, `UNIQUE` và cách thực thi ràng buộc.
- [SQLite: ALTER TABLE](https://www.sqlite.org/lang_altertable.html): Tra cứu `ADD COLUMN`, mặc định, ràng buộc và các giới hạn khi thay đổi schema.
- [SQLite: PRAGMA Statements](https://www.sqlite.org/pragma.html): Tra cứu `user_version`, thông tin cột/chỉ mục, `integrity_check` và `foreign_key_check`.
