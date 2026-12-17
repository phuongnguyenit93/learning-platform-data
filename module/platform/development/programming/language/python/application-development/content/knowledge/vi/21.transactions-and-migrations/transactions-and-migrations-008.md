# Thực hành phục hồi sau migration lỗi và xác định trường hợp downgrade không khôi phục được dữ liệu

> **Trọng tâm bài học:** Thực nghiệm ba trạng thái sau migration: rollback đầy đủ, commit một phần và downgrade mất dữ liệu. **Nguyên tắc cốt lõi:** Chỉ xác nhận phục hồi khi cấu trúc, dữ liệu, revision và hành vi ứng dụng cùng đạt yêu cầu; một lệnh chạy thành công không thể tái tạo thông tin đã bị xóa.

## Mục tiêu học tập

- Phân biệt lỗi đã được transaction rollback với lỗi để lại thay đổi đã commit một phần.
- Kiểm chứng cấu trúc, dữ liệu và revision bằng ảnh chụp trạng thái trước/sau trong SQLite cô lập.
- Chọn giữa chạy lại, sửa tiến, downgrade và phục hồi từ bản sao dựa trên bằng chứng, không chỉ dựa vào mã thoát của công cụ migration.
- Chứng minh một thao tác downgrade chỉ khôi phục cấu trúc mà không khôi phục dữ liệu đã bị xóa.
- Thiết kế phương án đối soát ghi mới sau backup và điều kiện nghiệm thu trước khi ứng dụng nhận ghi trở lại.

Một migration thất bại không nhất thiết để lại cơ sở dữ liệu ở trạng thái trước khi chạy. Ngược lại, một lệnh downgrade chạy thành công cũng không chứng minh rằng dữ liệu cũ đã quay lại. Muốn phục hồi đúng, phải đối chiếu đồng thời **cấu trúc, dữ liệu, mốc migration và khả năng hoạt động của ứng dụng**.

Bài thực hành này đặt trong bối cảnh xây dựng và phát hành ứng dụng Python: một API quản lý danh bạ được nâng cấp cơ sở dữ liệu trước khi phát hành phiên bản mới. API, công cụ dòng lệnh quản trị và tác vụ nền đều phụ thuộc vào bảng `contacts`. Toàn bộ thí nghiệm sử dụng dữ liệu giả và SQLite trong bộ nhớ, không kết nối máy chủ, không đọc biến môi trường và không thay đổi hệ thống thật.

## 1. Bối cảnh và ranh giới an toàn

Bạn chỉ cần một môi trường Python có mô-đun chuẩn `sqlite3`. Không cần cài SQLAlchemy, Alembic, trình điều khiển máy chủ hay máy chủ WSGI/ASGI để chạy thí nghiệm. Có thể lưu mã mẫu thành một tệp thực hành riêng trên máy cá nhân và chạy bằng Python; mã không nhận đường dẫn hay thông tin kết nối từ bên ngoài.

**Giới hạn của mô hình:** bảng `schema_revision` dưới đây do bài học tự tạo để quan sát mốc phiên bản. Nó không phải bảng quản lý phiên bản của Alembic và không thay thế quy trình của một công cụ migration. Transaction DDL trong bài chỉ được kiểm chứng theo cách viết SQLite cụ thể này: transaction được mở tường minh và từng lệnh được thực thi bằng `execute()`. Không suy rộng rằng mọi cơ sở dữ liệu, mọi lệnh DDL hoặc mọi công cụ migration đều rollback giống nhau.

Không thử các lệnh xóa bảng, đổi schema hoặc phục hồi này trên địa chỉ cơ sở dữ liệu lấy từ ứng dụng đang chạy. Một bản sao lưu không tự tạo ra quyền can thiệp hệ thống thật.

## 2. Bốn loại trạng thái cần phân biệt

| Khái niệm | Điều xảy ra | Điều không được suy ra |
|---|---|---|
| Rollback transaction | Hủy các thay đổi chưa commit thuộc transaction đó | Không hủy được những commit trước, hoặc thư đã gửi ra ngoài |
| Downgrade migration | Chạy logic chuyển từ revision mới về revision cũ | Không tự tái tạo các giá trị đã bị xóa hoặc biến đổi mất thông tin |
| Sửa tiến, hay roll forward | Viết migration tiếp theo để đưa trạng thái hiện tại đến trạng thái đúng | Không được bỏ qua việc xác minh dữ liệu đã hỏng trước đó |
| Phục hồi từ backup | Dựng lại trạng thái tại thời điểm bản sao lưu được chụp | Không tự giữ các ghi mới phát sinh sau thời điểm đó |

Ba thuộc tính cũng không đồng nghĩa với nhau:

- **Nguyên tử:** hoặc toàn bộ thay đổi thuộc phạm vi transaction thành công, hoặc không thay đổi nào trong phạm vi ấy được giữ lại.
- **Chạy lại an toàn:** lặp lại công việc không tạo thêm sai lệch hay tác dụng phụ ngoài ý muốn. Một migration nguyên tử vẫn có thể không chạy lại được nếu nó đã commit thành công.
- **Có thể đảo ngược:** có đủ thông tin để khôi phục trạng thái cũ. Chạy một câu lệnh ngược về mặt cấu trúc chưa bảo đảm thuộc tính này.

Trong một ứng dụng Python, lỗi migration còn có thể nằm ngoài transaction: tác vụ nền đã đẩy thông báo, tệp đã được tạo hoặc hệ thống khác đã nhận một yêu cầu. Rollback cơ sở dữ liệu không thu hồi các tác dụng phụ ấy. Thí nghiệm này cố ý không có tác dụng phụ bên ngoài để tập trung quan sát trạng thái dữ liệu.

## 3. Kịch bản và bằng chứng cần thu thập

Bảng ban đầu gồm `id`, `full_name`, `email`, `note`. Hai địa chỉ email thuộc miền giả `example.test`. Cả hai bản ghi đều có ghi chú để việc mất dữ liệu nhìn thấy được. Mốc ban đầu là `r001`.

Bạn sẽ xử lý ba ca độc lập, mỗi ca tạo một cơ sở dữ liệu mới:

| Ca | Thao tác | Điểm lỗi hoặc rủi ro | Kết quả cần chứng minh |
|---|---|---|---|
| A | Thêm `phone`, rồi cập nhật email bị trùng, tất cả trong một transaction | Vi phạm ràng buộc `UNIQUE` | Rollback trả cả cấu trúc, dữ liệu và revision về ban đầu |
| B | Thêm `phone` và ghi một số điện thoại ở chế độ tự commit, rồi cập nhật email bị trùng | Hai thao tác đầu đã commit | Revision vẫn là `r001` nhưng cấu trúc và dữ liệu đã khác |
| C | Xóa cột `note` bằng cách dựng lại bảng, rồi downgrade bằng cách thêm lại cột | Upgrade đã xóa giá trị ghi chú | Cột và revision quay lại, các ghi chú cũ không quay lại |

Trước khi xem phần tự đối chiếu, hãy dự đoán cho từng ca:

1. Cột `phone` hoặc `note` còn hay mất?
2. Revision ghi gì?
3. Hai hàng dữ liệu có bằng hoàn toàn bản gốc không?
4. Có thể chạy lại migration ngay không? Nếu không, cần kiểm tra điều gì?
5. Nguồn nào có thể cung cấp những giá trị đã mất?

Trong thí nghiệm, ảnh chụp trạng thái gồm revision, kết quả `PRAGMA table_info` và toàn bộ hàng dữ liệu theo thứ tự khóa chính. Với dữ liệu lớn ngoài thực tế, cần thiết kế kiểm tra số lượng, ràng buộc, giá trị nghiệp vụ và đối chiếu từng phần phù hợp; một tổng số hàng không thể thay thế toàn bộ những kiểm tra đó.

## 4. Sản phẩm mẫu: thí nghiệm phục hồi đầu-cuối

Mã dưới đây chỉ dùng `:memory:`. Hàm `clone()` tạo một cơ sở dữ liệu trong bộ nhớ khác qua API backup của SQLite, khi nguồn không có transaction đang mở. Các bản sao không đi qua tệp hoặc máy chủ nào.

**Đầu vào:** hai liên hệ trong `SEED_ROWS`, revision `r001`, ba ca A/B/C độc lập ở mục 3. **Đầu ra:** một chương trình tự tạo fixture, gây lỗi có chủ đích, xác minh trạng thái, phục hồi sang đích mới ở B/C, rồi đóng toàn bộ kết nối; ba dòng kết quả dự kiến được nêu sau mã.

Chú ý các lựa chọn thiết kế có chủ đích:

- **Ranh giới commit nhìn thấy được:** `isolation_level=None` để không phụ thuộc việc trình điều khiển tự mở transaction. Khi cần nguyên tử, mã tự phát `BEGIN IMMEDIATE`, `COMMIT`, `ROLLBACK`.
- Không dùng `executescript()` để gộp lệnh; bài cần thấy rõ ranh giới transaction của từng `execute()`.
- **Cô lập từng ca và đích phục hồi:** mỗi ca khởi tạo lại dữ liệu, backup ở kết nối khác và phục hồi sang đích mới, nên không che mất trạng thái lỗi cần đối chiếu.
- **Kiểm chứng nhiều lớp:** so sánh `snapshot()` cùng `integrity_check`, vì schema/revision giống nhau hoặc toàn vẹn vật lý đạt vẫn có thể thiếu giá trị nghiệp vụ. Nhánh lỗi `UNIQUE` và nhánh downgrade nhận `NULL` ở ca C minh họa hai kiểu ngoại lệ khác nhau.

Trên Python có tham số `autocommit` (từ 3.12), mã dưới đây dựa vào chế độ `LEGACY_TRANSACTION_CONTROL` mặc định để `isolation_level` có hiệu lực. Nếu môi trường đổi chính sách kết nối, cần đặt rõ chế độ đó tại cả hai lời gọi `sqlite3.connect`; không đổi sang `autocommit=False` rồi giữ nguyên giả định về `BEGIN` của bài. Tra cứu [điều khiển transaction trong `sqlite3`](https://docs.python.org/3/library/sqlite3.html#transaction-control) khi đối chiếu phiên bản môi trường.

```python
import sqlite3


SEED_ROWS = [
    (1, "Nguyễn Thị Lan", "lan.nguyen@example.test", "Ưu tiên liên hệ buổi sáng"),
    (2, "Trần Minh An", "an.tran@example.test", "Chỉ dùng dữ liệu giả để học"),
]


def fresh_database():
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.execute("""
        CREATE TABLE contacts (
            id INTEGER PRIMARY KEY,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            note TEXT
        )
    """)
    db.execute("""
        CREATE TABLE schema_revision (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            revision TEXT NOT NULL
        )
    """)
    db.executemany(
        "INSERT INTO contacts (id, full_name, email, note) VALUES (?, ?, ?, ?)",
        SEED_ROWS,
    )
    db.execute(
        "INSERT INTO schema_revision (id, revision) VALUES (1, ?)",
        ("r001",),
    )
    return db


def revision(db):
    return db.execute(
        "SELECT revision FROM schema_revision WHERE id = 1"
    ).fetchone()[0]


def set_revision(db, value):
    db.execute(
        "UPDATE schema_revision SET revision = ? WHERE id = 1", (value,)
    )


def columns(db):
    return tuple(db.execute("PRAGMA table_info(contacts)").fetchall())


def column_names(db):
    return tuple(info[1] for info in columns(db))


def rows(db):
    return tuple(db.execute("SELECT * FROM contacts ORDER BY id").fetchall())


def snapshot(db):
    return revision(db), columns(db), rows(db)


def clone(source):
    if source.in_transaction:
        raise RuntimeError("Chỉ chụp bản sao khi nguồn đã kết thúc transaction")
    target = sqlite3.connect(":memory:", isolation_level=None)
    source.backup(target)
    return target


def atomic(db, operation):
    db.execute("BEGIN IMMEDIATE")
    try:
        operation(db)
        db.execute("COMMIT")
    except Exception:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def assert_integrity(db):
    result = db.execute("PRAGMA integrity_check").fetchall()
    assert result == [("ok",)], result


def force_duplicate_email(db):
    # Hàng 2 đã sở hữu email này. UPDATE hàng 1 phải bị từ chối.
    db.execute(
        "UPDATE contacts SET email = ? WHERE id = ?",
        ("an.tran@example.test", 1),
    )


def fail_inside_transaction(db):
    db.execute("ALTER TABLE contacts ADD COLUMN phone TEXT")
    force_duplicate_email(db)
    # Không được tới dòng này trong ca A.
    set_revision(db, "r002_phone")


def case_a():
    db = fresh_database()
    try:
        before = snapshot(db)
        try:
            atomic(db, fail_inside_transaction)
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("Ca A phải gặp lỗi UNIQUE")

        assert not db.in_transaction
        assert "phone" not in column_names(db)
        assert snapshot(db) == before
        assert_integrity(db)
        print("A: rollback hoàn toàn; revision r001; dữ liệu giữ nguyên")
    finally:
        db.close()


def case_b():
    db = fresh_database()
    backup = clone(db)
    recovered = None
    try:
        before = snapshot(backup)
        try:
            # Không có BEGIN: từng lệnh thành công được tự commit.
            db.execute("ALTER TABLE contacts ADD COLUMN phone TEXT")
            db.execute(
                "UPDATE contacts SET phone = ? WHERE id = ?",
                ("PHONE-DEMO-001", 1),
            )
            force_duplicate_email(db)
            set_revision(db, "r002_phone")
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("Ca B phải gặp lỗi UNIQUE")

        assert not db.in_transaction
        assert revision(db) == "r001"
        assert "phone" in column_names(db)
        assert db.execute(
            "SELECT phone FROM contacts WHERE id = 1"
        ).fetchone()[0] == "PHONE-DEMO-001"
        assert snapshot(db) != before
        assert_integrity(db)

        # Phục hồi sang đích mới, không ghi đè kết nối đang lỗi.
        recovered = clone(backup)
        assert snapshot(recovered) == before
        assert_integrity(recovered)
        print("B: phát hiện commit một phần; bản phục hồi mới khớp bản gốc")
    finally:
        if recovered is not None:
            recovered.close()
        backup.close()
        db.close()


def remove_note(db):
    # Fixture chỉ có các ràng buộc được khai báo ở đây.
    db.execute("""
        CREATE TABLE contacts_new (
            id INTEGER PRIMARY KEY,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE
        )
    """)
    db.execute("""
        INSERT INTO contacts_new (id, full_name, email)
        SELECT id, full_name, email FROM contacts
    """)
    db.execute("DROP TABLE contacts")
    db.execute("ALTER TABLE contacts_new RENAME TO contacts")
    set_revision(db, "r002_without_note")


def add_note_back_without_data(db):
    db.execute("ALTER TABLE contacts ADD COLUMN note TEXT")
    set_revision(db, "r001")


def case_c():
    db = fresh_database()
    backup = clone(db)
    recovered = None
    try:
        before = snapshot(backup)
        atomic(db, remove_note)
        assert revision(db) == "r002_without_note"
        assert "note" not in column_names(db)

        atomic(db, add_note_back_without_data)
        assert revision(db) == "r001"
        assert columns(db) == columns(backup)
        assert rows(db) != rows(backup)
        assert all(row[3] is None for row in rows(db))
        assert_integrity(db)

        recovered = clone(backup)
        assert snapshot(recovered) == before
        assert_integrity(recovered)
        print("C: downgrade có cột nhưng mất ghi chú; backup khôi phục được")
    finally:
        if recovered is not None:
            recovered.close()
        backup.close()
        db.close()


if __name__ == "__main__":
    case_a()
    case_b()
    case_c()
```

Các `assert` đóng vai trò chốt kiểm tra trong bài học. Chạy theo chế độ Python thông thường, không dùng `-O`, vì chế độ tối ưu có thể bỏ qua các `assert`. Trong bộ kiểm thử của ứng dụng, chuyển các điều kiện này thành kiểm thử tự động và bổ sung kiểm tra hành vi ứng dụng, không chỉ in thông báo.

`PHONE-DEMO-001` là giá trị giả có chủ đích, không phải số điện thoại hợp lệ. Bài không thực hiện xác minh định dạng hay liên hệ người nào.

### Kết quả mong đợi

Nếu các điều kiện kiểm tra đều đạt, chương trình in ba dòng:

```text
A: rollback hoàn toàn; revision r001; dữ liệu giữ nguyên
B: phát hiện commit một phần; bản phục hồi mới khớp bản gốc
C: downgrade có cột nhưng mất ghi chú; backup khôi phục được
```

Nếu có `AssertionError` hoặc lỗi khác, không coi thông báo in trước đó là bằng chứng hoàn tất cả bài. Ghi lại ca lỗi, phiên bản môi trường Python/SQLite, câu lệnh đang chạy và trạng thái quan sát được. Không sửa bằng cách bỏ các chốt kiểm tra.

## 5. Tự đối chiếu: vì sao từng ca có kết quả đó?

### Ca A: rollback có thể là đủ, nhưng vẫn phải xác minh

`ALTER TABLE` và câu `UPDATE` lỗi nằm trong cùng transaction tường minh. Khi ràng buộc `UNIQUE` từ chối câu cập nhật, hàm `atomic()` rollback phần việc đang mở. Với các lệnh SQLite được dùng trong bài, cột `phone` chưa commit cũng bị hủy. Revision không đổi, dữ liệu ban đầu không đổi.

Điểm quan trọng không phải chỉ là bắt được `IntegrityError`. Các điều kiện `snapshot(db) == before` và `not db.in_transaction` mới chứng minh trạng thái của fixture sau xử lý. Trong một ứng dụng dùng ORM, còn phải đưa session/kết nối lỗi về trạng thái sử dụng được theo giao diện của thư viện trước khi tái sử dụng; không nuốt exception rồi tiếp tục làm việc như thể transaction vẫn hợp lệ.

Sau khi xác minh rollback hoàn toàn, có thể sửa nguyên nhân lỗi và chạy lại trong môi trường thử nghiệm. Không chạy lại nguyên migration lỗi: nó vẫn cố gán email đã thuộc về hàng khác. Việc rollback thành công không sửa lỗi nghiệp vụ của migration.

### Ca B: revision không phải bản mô tả đầy đủ của cơ sở dữ liệu

Hai câu đầu đã thành công khi không có transaction bao ngoài nên thay đổi được giữ lại. Câu cập nhật email bị từ chối chỉ làm thao tác đó thất bại; nó không xóa cột đã thêm hay giá trị `phone` đã ghi trước đó. Câu cập nhật revision chưa được chạy.

Kết quả là một trạng thái lai:

- Công cụ nhìn revision có thể tưởng schema vẫn hoàn toàn ở `r001`.
- Schema thực tế có thêm `phone`.
- Dữ liệu đã có thay đổi một phần.
- `integrity_check` vẫn có thể báo `ok`, vì đây không phải phép kiểm tra hoàn tất migration hay đúng nghiệp vụ.

Chạy lại từ đầu có thể lỗi vì cột đã tồn tại. Thêm điều kiện bỏ qua cột đã tồn tại cũng chưa đủ: điều đó không chứng minh dữ liệu đã backfill đủ, đúng hay không bị ghi đè. Trước khi sửa tiến cần xác định tập hàng đã xử lý, khóa nhận diện ổn định và điều kiện hoàn thành có thể kiểm tra được.

Trong ca B, không có ghi mới ngoài fixture sau lúc chụp backup và bản sao đã được đối chiếu. Vì vậy, phục hồi sang một đích mới từ backup là lựa chọn dễ chứng minh nhất. Trong hệ thống có người dùng ghi thêm dữ liệu, lựa chọn này có thể làm mất các thay đổi sau backup; không được tự áp dụng mà thiếu phương án giữ và đối soát chúng.

### Ca C: đảo chiều DDL không đảo chiều được việc mất thông tin

Upgrade sao chép ba cột sang bảng mới rồi xóa bảng cũ. Khi transaction này commit, giá trị `note` không còn trong trạng thái logic đang được ứng dụng sử dụng. Downgrade thêm lại cột `note TEXT`, nhưng các hàng hiện có nhận `NULL`; không có câu lệnh nào biết nội dung ghi chú cũ.

Trong fixture, hình dạng cột và revision có thể giống trước upgrade, số lượng hàng vẫn là hai và kiểm tra toàn vẹn vẫn đạt. Tuy nhiên, so sánh dữ liệu cho thấy hai ghi chú đã mất. Không được gọi đó là phục hồi đầy đủ.

Bản sao còn giữ nguyên các ghi chú nên có thể khôi phục chúng. Nếu không có nguồn thông tin độc lập còn giữ giá trị gốc, downgrade không thể suy ra chính xác các ghi chú. Không trông chờ việc dữ liệu có thể còn sót trong tệp lưu trữ: đó không phải cam kết phục hồi của migration và cũng không phải chiến lược sao lưu.

Mã dựng lại bảng trong bài chỉ phục vụ fixture đã biết. Không dùng như mẫu tổng quát cho cơ sở dữ liệu có khóa ngoại, trigger, chỉ mục bổ sung, view hoặc đối tượng phụ thuộc. Một migration thật phải bảo toàn và kiểm tra các đối tượng liên quan, chứ không chỉ tên cột.

## 6. Khi nào downgrade không thể khôi phục dữ liệu?

Câu hỏi cần đặt trước mỗi migration là: **Có hai trạng thái dữ liệu cũ khác nhau nhưng sau biến đổi lại cho cùng một trạng thái mới không?** Nếu có, chỉ nhìn trạng thái mới sẽ không biết phải quay về trạng thái cũ nào, trừ khi đã lưu thêm thông tin.

| Biến đổi | Thông tin bị mất hoặc có nguy cơ mất | Điều kiện để khôi phục chính xác |
|---|---|---|
| Xóa cột hoặc xóa hàng | Giá trị cũ hoặc toàn bộ bản ghi | Có bản sao hoặc lịch sử lưu đủ giá trị và khóa liên hệ |
| Làm tròn số tiền | Phần độ chính xác bị loại bỏ | Có giá trị gốc; không thể đoán lại bằng cách thêm số 0 |
| Gộp các bản ghi trùng | Danh tính từng hàng và các liên kết trước khi gộp | Có ánh xạ gộp, dữ liệu gốc và cách xử lý liên kết phát sinh sau đó |
| Chuẩn hóa chữ hoa/thường hoặc bỏ dấu | Cách viết ban đầu | Có bản gốc bên cạnh trường chuẩn hóa hoặc trong lịch sử đáng tin cậy |
| Đổi dữ liệu chi tiết thành tổng hợp | Các phần tử tạo nên tổng | Có dữ liệu chi tiết, không chỉ giá trị tổng |
| Ghi đè một trường bằng giá trị mặc định | Giá trị riêng của từng hàng | Có lịch sử trước khi ghi đè, không chỉ định nghĩa mặc định |
| Băm một giá trị rồi bỏ bản rõ | Giá trị gốc không còn ở dạng đọc được | Có nguồn hợp lệ khác lưu bản gốc; không coi việc đảo hàm băm là phương án |
| Mã hóa rồi xóa khóa cần thiết | Khả năng giải mã | Còn khóa và thông tin giải mã phù hợp, được quản lý và cho phép sử dụng |

Không phải mọi thay đổi schema đều làm mất dữ liệu. Đổi tên cột có thể bảo toàn giá trị. Nhưng ngay cả khi đổi tên có thể đảo lại về cấu trúc, ứng dụng mới có thể đã ghi dữ liệu mà phiên bản cũ không hiểu. **Khả năng hạ phiên bản ứng dụng** phải được kiểm tra riêng với **khả năng chạy hàm downgrade**.

Nếu hợp đồng công cụ yêu cầu một hàm downgrade nhưng không thể phục hồi dữ liệu, đừng viết một hàm giả vờ thành công. Có thể chủ động dừng trước thay đổi và nêu rõ nguyên nhân, theo quy ước của dự án:

```python
def downgrade():
    raise RuntimeError(
        "Không thể tái tạo note đã xóa. "
        "Cần quy trình phục hồi dữ liệu đã được kiểm chứng."
    )
```

Đây là minh họa cách báo giới hạn, không phải triển khai hoàn chỉnh cho một framework cụ thể. Một hướng dẫn vận hành tốt phải mô tả lựa chọn thay thế, bản sao cần dùng và điều kiện để đưa dịch vụ trở lại, thay vì chỉ ném lỗi.

## 7. Quy trình quyết định phục hồi cho ứng dụng Python

Sơ đồ sau là cây quyết định cho bản sao cô lập, không phải lệnh tự động can thiệp dịch vụ thật. Nhánh chưa đủ bằng chứng phải quay về điều tra, không đoán trạng thái từ revision.

```mermaid
flowchart TD
    A["Phát hiện migration lỗi"] --> B["Dừng runner thử nghiệm và giữ bằng chứng"]
    B --> C["Đối chiếu schema, dữ liệu và revision trên bản sao"]
    C --> D{"Đã xác minh rollback đầy đủ?"}
    D -->|Có| E["Sửa nguyên nhân và thử chạy lại"]
    D -->|Không| F{"Còn đủ dữ liệu để sửa tiến hoặc downgrade?"}
    F -->|Có| G["Thử phương án đã kiểm chứng trên bản sao"]
    F -->|Không| H{"Có backup hoặc lịch sử đủ và dùng được?"}
    H -->|Có| I["Phục hồi đích mới và đối soát ghi sau backup"]
    H -->|Chưa rõ| J["Giữ cô lập và tiếp tục điều tra"]
    J --> C
    E --> K["Nghiệm thu dữ liệu và hành vi ứng dụng"]
    G --> K
    I --> K
    K --> L["Chỉ mở ghi khi đạt điều kiện được phê duyệt"]
```

### Bước 1: ngăn trạng thái tiếp tục thay đổi ngoài kiểm soát

Trong môi trường mô phỏng, tạm dừng runner migration và không cho ca lỗi chạy lặp. Với một sự cố thực tế, việc hạn chế ghi phải bao phủ những thành phần có quyền ghi: API, CLI quản trị, tác vụ nền và các job định kỳ. Chỉ thực hiện các thay đổi vận hành khi đã được cho phép, theo quy trình của hệ thống.

Không chỉ dừng máy chủ web rồi cho rằng dữ liệu đã đứng yên. Một worker xử lý hàng đợi có thể vẫn ghi trong lúc bạn đối chiếu hoặc phục hồi. Đồng thời cần tránh hai runner migration cùng sửa một cơ sở dữ liệu.

### Bước 2: giữ bằng chứng và dựng lại dòng thời gian

Ghi lại revision trước/sau, lệnh đã chạy, lệnh đầu tiên lỗi, ranh giới commit, thời điểm backup, phiên bản ứng dụng và các thành phần đang hoạt động. Giữ log đã loại thông tin nhạy cảm. Nếu có thể và được cho phép, tạo bản sao trạng thái lỗi trước khi thử sửa để việc điều tra không bị mất dấu.

Không ghi mật khẩu, chuỗi kết nối chứa bí mật hay toàn bộ dữ liệu khách hàng vào báo cáo sự cố. Đối chiếu bằng khóa và số liệu cần thiết với phạm vi truy cập phù hợp.

### Bước 3: xác minh trên một bản sao cô lập

Kiểm tra schema thực tế, revision, dữ liệu, ràng buộc và những đối tượng phụ thuộc. Phục hồi backup sang đích riêng rồi kiểm thử ở đó. Việc có một tệp backup hoặc một job báo sao lưu thành công chưa chứng minh khả năng phục hồi.

Nếu dùng Alembic hay công cụ tương tự trong dự án, phân biệt lịch sử migration mà công cụ dự kiến với trạng thái thực tế đang có. Không sửa tay mốc phiên bản để che lỗi. Đánh dấu một revision là đã áp dụng không tự chạy DDL hay chuyển dữ liệu còn thiếu.

### Bước 4: chọn một đường phục hồi có điều kiện rõ ràng

| Bằng chứng | Hướng cân nhắc | Chốt chặn trước khi làm |
|---|---|---|
| Toàn bộ thay đổi lỗi đã rollback, không có tác dụng phụ bên ngoài | Sửa lỗi, kiểm thử rồi chạy lại | Xác minh đầy đủ trạng thái gốc, không chỉ revision |
| Có commit một phần, dữ liệu gốc vẫn còn và xác định được phần thiếu | Migration sửa tiến hoặc công việc bù được thiết kế riêng | Thử trên bản sao; kiểm tra chạy lại và toàn vẹn dữ liệu |
| Chỉ cần bỏ một thay đổi cấu trúc bảo toàn thông tin | Downgrade đã kiểm thử | Không có dữ liệu hoặc ứng dụng mới phụ thuộc phần sẽ bỏ |
| Có mất thông tin, nguồn gốc chỉ còn trong backup/lịch sử | Phục hồi hoặc tái dựng từ nguồn đã xác minh | Xác định khoảng ghi mới bị ảnh hưởng và cách đối soát |
| Không biết commit nào đã xảy ra hoặc backup có dùng được không | Tiếp tục cô lập, điều tra và xác minh | Không đoán, không chạy hạ phiên bản hàng loạt |

Trong thực tế, phục hồi toàn bộ cơ sở dữ liệu không phải lúc nào cũng là phương án ít mất dữ liệu nhất. Có thể cần lấy riêng dữ liệu gốc từ một bản phục hồi cô lập rồi ghép lại theo khóa, nhưng phải xử lý xung đột với những cập nhật mới. Không chép đè toàn bộ hàng cũ chỉ vì một cột bị mất.

Hai giới hạn cần được nói bằng con số khi lập kế hoạch:

- **RPO:** khoảng dữ liệu mới có thể mất, tính theo điểm phục hồi thực sự khả dụng. Backup cũ hơn không tự bao gồm các commit mới.
- **RTO:** thời gian cho phép để khôi phục dịch vụ, gồm dựng dữ liệu, đối chiếu, kiểm thử và chuyển kết nối, không chỉ thời gian tải backup.

Không tuyên bố đạt RPO bằng 0 chỉ vì “đã backup trước khi migration”. Nếu vẫn nhận ghi sau backup mà không có cách khôi phục các ghi ấy, vẫn có khoảng mất dữ liệu tiềm tàng.

### Bước 5: kiểm chứng ứng dụng trước khi mở lại ghi

Sau khi có cơ sở dữ liệu phục hồi hoặc đã sửa tiến, xác minh ít nhất:

- Revision khớp trạng thái cấu trúc và phiên bản ứng dụng sẽ triển khai.
- Ràng buộc khóa chính, duy nhất, bắt buộc có giá trị và khóa ngoại phù hợp với schema thực tế.
- Các bản ghi và trường nghiệp vụ trọng yếu đúng, không chỉ đủ số lượng hàng.
- API đọc được dữ liệu, lệnh CLI cần thiết chạy được và tác vụ nền tương thích với schema.
- Tạo, cập nhật, đọc lại một bản ghi giả trong môi trường kiểm thử hoạt động đúng.
- Kết nối hoặc pool cũ không tiếp tục trỏ vào cơ sở dữ liệu cần loại bỏ sau khi chuyển đích.

Chỉ mở lại các nguồn ghi theo kế hoạch đã được phê duyệt. Tiếp tục theo dõi lỗi nghiệp vụ và các job đang chờ, vì kiểm tra toàn vẹn cơ sở dữ liệu không phát hiện mọi lỗi ứng dụng.

## 8. Thiết kế để lần phục hồi sau ít nguy hiểm hơn

Với thay đổi có nguy cơ mất thông tin, ưu tiên tiến trình **mở rộng, chuyển đổi, thu gọn** thay vì xóa ngay:

1. Thêm trường mới nhưng giữ trường gốc và giữ khả năng chạy phiên bản ứng dụng còn trong thời gian hỗ trợ.
2. Chuyển đổi dữ liệu theo từng phần có khóa nhận diện và dấu hoàn thành rõ ràng; lưu ánh xạ cần thiết nếu phải gộp hoặc tách dữ liệu.
3. Đối chiếu dữ liệu mới với dữ liệu gốc, kiểm tra ứng dụng và tác vụ nền đã chuyển sang định dạng mới.
4. Chỉ xóa dữ liệu cũ sau khi đã kết thúc cửa sổ quay lui, có quyết định lưu giữ phù hợp và đã thử phục hồi.

Nếu cần ghi cả định dạng cũ và mới trong giai đoạn chuyển tiếp, phải thiết kế cách giữ nhất quán và xử lý lỗi một phía. “Ghi hai nơi” không tự bảo đảm an toàn. Cũng không giữ bản sao dữ liệu nhạy cảm vô thời hạn chỉ để thuận tiện rollback; thời hạn lưu và quyền truy cập vẫn cần được kiểm soát.

Trong pipeline phát hành ứng dụng Python, nên có bộ kiểm thử migration từ một phiên bản được hỗ trợ, kèm dữ liệu đại diện cho trường hợp biên. Với migration được cam kết có thể hạ phiên bản, kiểm thử cả upgrade rồi downgrade và **so sánh dữ liệu**, không chỉ kiểm tra công cụ trả mã thành công. Với migration không thể đảo ngược, kiểm thử quy trình phục hồi thay thế và công bố rõ giới hạn trước phát hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy `r001` ở ca B rồi chạy lại từ đầu | Revision chưa cập nhật nhưng `phone` đã được commit; lệnh thêm cột có thể lỗi, dữ liệu backfill vẫn thiếu | Đọc schema và hàng theo khóa trước; thử sửa tiến trên bản sao với điều kiện hoàn thành cho từng hàng, không chỉ kiểm tra cột tồn tại |
| Bắt `IntegrityError` rồi tiếp tục dùng transaction như thành công | Lỗi một statement không đồng nghĩa tất cả statement trước đã rollback; kết nối/session có thể còn trạng thái lỗi | Xác định ranh giới commit, rollback phần còn mở theo API thư viện rồi kiểm tra `in_transaction` và snapshot |
| Gọi downgrade thành công là “khôi phục dữ liệu” | `ADD COLUMN note TEXT` không chứa ghi chú cũ; hai hàng còn đủ nhưng các giá trị là `NULL` | So sánh giá trị theo `id` với nguồn gốc đã xác minh; nếu mất thông tin thì phục hồi từ nguồn ấy hoặc báo không thể tái tạo |
| Phục hồi đè backup cũ lên trạng thái có ghi mới | Backup không chứa commit sau lúc chụp; bản ghi mới/cập nhật hợp lệ bị mất | Dựng backup ở đích riêng, giữ trạng thái lỗi, đối soát ghi mới và dừng khi có xung đột chưa giải thích được |
| Dùng `executescript()` thay mọi `execute()` mà giữ nguyên giả định transaction | Trong chế độ legacy, phương thức này có thể commit transaction đang chờ trước script, phá ranh giới mong muốn | Giữ các `execute()` trong transaction tường minh như thí nghiệm; nếu đổi cách chạy phải kiểm thử lại ranh giới commit theo tài liệu trình điều khiển |
| Chỉ dựa vào `integrity_check` hoặc số hàng để nghiệm thu | Các phép kiểm tra ấy không chứng minh dữ liệu nghiệp vụ và ứng dụng tương thích | Đối chiếu trường quan trọng, revision/schema và hành vi đọc/ghi của API, CLI, worker trên dữ liệu giả; không bỏ assert khi ca C thất bại |

## Bài thực hành

Mỗi bài là một ca độc lập: bắt đầu từ `fresh_database()`, chỉ dùng `:memory:` và đóng kết nối khi xong. Có thể dùng lại các hàm trợ giúp ở sản phẩm mẫu, nhưng phải thực hiện yêu cầu mới của từng bài; không thay dữ liệu giả bằng dữ liệu thật.

1. **Transaction thành công và giới hạn chạy lại.** Dùng hai hàng `SEED_ROWS`. Trong một transaction, thêm `phone TEXT`, đổi email hàng `id=1` thành `lan.moi@example.test`, đặt revision `r002_phone`. Đầu ra: các assert cho schema, hai email, `phone` và revision sau commit; dự đoán lỗi khi chạy lại nguyên thao tác thêm cột trên cùng kết nối. Giải thích tại sao nguyên tử không bảo đảm chạy lại an toàn.
2. **Phát hiện và sửa backfill dở dang.** Tạo trạng thái B: thêm `phone`, chỉ gán hàng 1 là `PHONE-DEMO-001`, gặp lỗi email trùng, revision vẫn `r001`. Quy tắc mới của fixture yêu cầu hàng 1 có `PHONE-DEMO-001`, hàng 2 có `PHONE-DEMO-002`. Đầu ra: danh sách khóa chưa đạt trước sửa, một kế hoạch sửa tiến trên bản sao không ghi đè giá trị đúng, và chốt kiểm tra trước khi ghi `r002_phone`. Nêu cách thay kiểm tra nếu nghiệp vụ cho phép `phone=NULL`.
3. **Downgrade có bảng lưu trữ và hàng phát sinh.** Với fixture mới, trước upgrade lưu `id, note` vào bảng `contact_note_archive` có khóa chính `id`, rồi áp dụng `remove_note` trong transaction. Sau đó thêm hàng `(3, 'Lê Hà', 'ha.le@example.test')` vào ba cột còn lại và xóa hàng 2. Đầu ra: mô tả hoặc mã downgrade thêm lại `note`, ghép theo khóa, và kiểm chứng rằng hàng 1 lấy đúng ghi chú gốc, hàng 3 có `NULL`, hàng 2 không bị tái tạo. Giải thích giới hạn nếu bảng lưu trữ bị xóa.
4. **Phục hồi không mất ghi mới.** Backup chứa hai hàng gốc. Sau backup, thêm hàng `(3, 'Lê Hà', 'ha.le@example.test', 'Ghi chú mới giả định')`, rồi migration xóa `note`. Bản trạng thái lỗi còn hàng 1–3 nhưng không có `note`; nhật ký fixture tin cậy chứa đầy đủ sự kiện tạo hàng 3, không có cập nhật hay xóa khác. Đầu ra: kế hoạch dựng đích mới, ghép hàng 3, xử lý xung đột khóa/email và bảng kết quả mong đợi của `id, note`. Nêu rõ phải dừng ở đâu nếu thiếu nhật ký, không tự đoán ghi chú.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Sau commit, cột cuối là `phone`, revision là `r002_phone`, hàng 1 có email `lan.moi@example.test`, hàng 2 vẫn là `an.tran@example.test`; cả hai `phone` là `None`. Các chốt kiểm tra gồm `column_names(db) == ('id', 'full_name', 'email', 'note', 'phone')`, `revision(db) == 'r002_phone'` và truy vấn hai email/phone theo `ORDER BY id` bằng hai bộ giá trị dự kiến. Chạy lại nguyên `ADD COLUMN phone` gây `sqlite3.OperationalError` do cột đã tồn tại; rollback lần thử đó không hủy commit thành công trước. Nguyên tử giới hạn tác dụng của một lần chạy, không tự làm migration lặp được.
2. **Bài 2:** So sánh ánh xạ truy vấn `id → phone` với `{1: 'PHONE-DEMO-001', 2: 'PHONE-DEMO-002'}` cho ra khóa chưa đạt `[2]`. Trên bản sao, mở transaction và cập nhật hàng 2 với điều kiện `id=2 AND phone IS NULL`; giữ nguyên hàng 1. Nếu hàng 2 đã mang giá trị khác dự kiến, dừng để đối chiếu thay vì ghi đè. Kiểm tra tập khóa vẫn là `{1, 2}`, cả hai giá trị khớp ánh xạ, email/ghi chú không đổi và toàn vẹn đạt rồi mới đặt revision trong cùng transaction. Với nghiệp vụ cho phép `NULL`, dùng dấu hoàn thành hoặc bảng tiến độ theo khóa cùng kết quả mong đợi; `NULL` tự nó không phân biệt chưa xử lý với số điện thoại chưa biết.
3. **Bài 3:** Tạo bảng lưu trữ trước khi mất dữ liệu, sao chép hai cặp khóa/ghi chú và giữ nó qua upgrade. Trong transaction downgrade, thêm `note`, cập nhật chỉ các hàng có khóa khớp rồi kiểm tra kết quả trước khi đặt `r001`. Phần ghép dùng SQL sau, không chèn lại toàn bộ bảng lưu trữ:

   ```sql
   UPDATE contacts
   SET note = (
       SELECT a.note FROM contact_note_archive AS a
       WHERE a.id = contacts.id
   )
   WHERE EXISTS (
       SELECT 1 FROM contact_note_archive AS a
       WHERE a.id = contacts.id
   );
   ```

   Tập khóa còn lại là `{1, 3}`. Hàng 1 có `Ưu tiên liên hệ buổi sáng`, hàng 3 có `NULL`, hàng 2 vẫn bị xóa vì không có bước `INSERT` tái tạo nó. Bảng lưu trữ chỉ có ích khi còn nguyên và khóa không bị tái sử dụng; nếu ghi chú đã được cập nhật sau upgrade thì còn cần quy tắc xung đột. Nếu mất bảng này và không còn nguồn độc lập giữ giá trị gốc, không bảo đảm khôi phục ghi chú.
4. **Bài 4:** Giữ bản trạng thái lỗi, dựng backup sang một đích `:memory:` mới, rồi đối chiếu nhật ký với ba khóa hiện có. Bản sao cung cấp ghi chú cũ của hàng 1–2; sự kiện tạo hàng 3 cung cấp đủ bốn trường để chèn nó một lần. Trước chèn, kiểm tra cả `id=3` và email `ha.le@example.test`: nếu đã có cùng nội dung thì đối chiếu và bỏ qua sự kiện đã áp dụng; nếu cùng khóa/email nhưng khác nội dung thì dừng, không dùng ghi đè hay `INSERT OR REPLACE`. Kết quả mong đợi:

   | id | note |
   |---|---|
   | 1 | Ưu tiên liên hệ buổi sáng |
   | 2 | Chỉ dùng dữ liệu giả để học |
   | 3 | Ghi chú mới giả định |

   Đích giữ schema/revision `r001` và phải qua kiểm tra ràng buộc, dữ liệu, hành vi ứng dụng tương thích trước khi cân nhắc sử dụng. Không còn nhật ký thì chỉ phục hồi được ghi chú hàng 1–2 từ backup; phải dừng trước khi tuyên bố đầy đủ hoặc tự bịa `note` hàng 3. Giữ mọi ghi mới cần bằng chứng chứa chính những ghi ấy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `ROLLBACK` sau một lỗi không hủy được mọi thay đổi của cả đợt phát hành?
2. Một migration không mất dữ liệu khi đổi tên cột có bảo đảm hạ được phiên bản ứng dụng không? Vì sao?
3. Nếu schema, revision và số hàng đều khớp trước upgrade nhưng ghi chú trở thành `NULL`, đã phục hồi đầy đủ chưa?
4. Đặt lại revision bằng thao tác tương tự `stamp` của Alembic khác chạy downgrade ở điểm nào?
5. Vì sao cần nói riêng RPO và RTO, và vì sao backup ngay trước migration chưa đủ để cam kết RPO bằng 0?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Rollback chỉ hủy thay đổi chưa commit trong transaction liên quan. Commit trước đó, tác vụ bên ngoài và dữ liệu ở hệ thống khác không nằm trong phạm vi ấy, nên phải dựng lại ranh giới giao dịch trước khi chọn cách bù hoặc phục hồi.
2. Không. Dù giá trị còn nguyên, ứng dụng mới có thể đã ghi định dạng hoặc giá trị mà mã cũ không xử lý được; cần kiểm thử tương thích ứng dụng và các nguồn ghi, không chỉ phép đổi tên ngược.
3. Chưa. Những kiểm tra này bỏ sót giá trị nghiệp vụ; phải so sánh ghi chú theo khóa với nguồn gốc đã xác minh. Ca C là phản ví dụ trực tiếp cho việc coi “đủ hàng” là “đúng dữ liệu”.
4. Thao tác `stamp` chỉ đánh dấu mốc phiên bản, không thực thi migration. Downgrade chạy logic hạ phiên bản đã viết, nhưng logic đó cũng không tự biết dữ liệu đã mất; sửa nhãn revision không sửa schema hay dữ liệu. Xem [Alembic Commands: stamp](https://alembic.sqlalchemy.org/en/latest/api/commands.html#alembic.command.stamp).
5. RPO giới hạn khoảng dữ liệu mới có thể mất, còn RTO giới hạn thời gian đưa dịch vụ trở lại sau các bước phục hồi và kiểm chứng. Nếu còn ghi sau backup mà không có nguồn tái dựng, các ghi ấy không nằm trong backup dù việc chụp bản sao diễn ra sát migration.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận mọi kết nối thí nghiệm và đích phục hồi đều là `:memory:`, không nhận chuỗi kết nối bên ngoài.
- [ ] Ghi rõ phiên bản Python/SQLite và chế độ transaction để giải thích được từng ranh giới commit.
- [ ] Ca A bắt đúng lỗi `UNIQUE`, không còn transaction mở và snapshot khớp hoàn toàn trước chạy.
- [ ] Ca B chứng minh `phone` đã tồn tại/được ghi dù revision còn `r001`; không tự chạy lại `ADD COLUMN`.
- [ ] Ca C chứng minh cả cột/revision quay lại nhưng hai ghi chú là `NULL`, không gọi đó là phục hồi đầy đủ.
- [ ] Bản backup đã được dựng sang đích mới và so sánh dữ liệu, không chỉ kiểm tra “backup thành công”.
- [ ] Với ghi phát sinh sau backup, xác định được nguồn, tập khóa, quy tắc xung đột và trường hợp phải dừng vì thiếu dữ kiện.
- [ ] Kiểm tra toàn vẹn đi cùng kiểm tra giá trị nghiệp vụ và tương thích của API, CLI, tác vụ nền trên fixture.
- [ ] Không dùng việc sửa revision hay bỏ assert để che lỗi; chạy bài không có cờ `-O`.
- [ ] Ghi rõ giới hạn mất dữ liệu và thời gian phục hồi được chấp nhận trước khi đề xuất mở lại nguồn ghi theo phê duyệt.

## Kết luận

Phục hồi thành công nghĩa là ứng dụng trở lại trạng thái sử dụng được với dữ liệu đúng trong giới hạn đã chấp nhận. Rollback chỉ bao phủ transaction chưa commit; downgrade chỉ làm những gì mã của nó mô tả; backup chỉ phục hồi được điểm dữ liệu mà nó thực sự chứa. Trước một migration lỗi, hãy xác minh trạng thái thật và lượng thông tin còn giữ được rồi mới chọn đường quay lại hoặc sửa tiến.

## Tài liệu tham khảo

- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html): tra cứu `isolation_level`, `autocommit`, `in_transaction`, `execute`, `executescript` và `Connection.backup` khi đối chiếu hành vi trình điều khiển.
- [SQLite: Transaction](https://www.sqlite.org/lang_transaction.html): tra cứu transaction tường minh/ngầm định, `BEGIN IMMEDIATE`, `COMMIT`, `ROLLBACK` và giới hạn của lỗi trong giao dịch.
- [SQLite: Online Backup API](https://www.sqlite.org/backup.html): tra cứu mô hình sao chép giữa cơ sở dữ liệu, ví dụ với bộ nhớ và trách nhiệm xử lý lỗi khi tạo bản sao.
- [Alembic: Commands](https://alembic.sqlalchemy.org/en/latest/api/commands.html): đối chiếu ý nghĩa `current`, `downgrade` và `stamp`, đặc biệt việc đánh dấu revision không chạy migration.
