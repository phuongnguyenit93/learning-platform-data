# Thử migration trên dữ liệu mẫu, kiểm tra schema và chặn phát hành khi không áp dụng được

> **Trọng tâm bài học:** Biến việc thử migration trên dữ liệu mẫu thành cổng phát hành có bằng chứng về revision, schema, dữ liệu và hành vi ứng dụng. **Nguyên tắc cốt lõi:** Chỉ cho phép phát hành khi mọi kiểm tra bắt buộc đều đạt trên database dùng một lần; migration chạy xong hoặc bảng version đúng chưa đủ chứng minh an toàn.

## Mục tiêu học tập

- Phân biệt migration thực thi thành công, hợp đồng schema/dữ liệu đúng và điều kiện sẵn sàng phát hành.
- Thiết kế fixture PostgreSQL cô lập, bao phủ dữ liệu hợp lệ, rỗng, thiếu và va chạm sau chuẩn hóa.
- Kiểm chứng revision đích, ràng buộc thực tế, giá trị sau chuyển đổi và rollback bằng SQLAlchemy, Alembic và pytest.
- Thiết lập cổng CI giữ đúng mã thoát và chặn deploy khi lỗi migration, lỗi hạ tầng hoặc thiếu test.
- Lập kế hoạch rollout tương thích và phục hồi cho thay đổi dữ liệu không đảo ngược.

Một migration chạy được trên cơ sở dữ liệu rỗng chưa chắc chạy được trên dữ liệu đang tồn tại. Thêm `NOT NULL` sẽ thất bại nếu còn giá trị `NULL`; tạo ràng buộc duy nhất có thể thất bại sau khi chuẩn hóa dữ liệu; thay đổi kiểu có thể làm mất thông tin hoặc giữ khóa quá lâu. Ngay cả khi lệnh migration kết thúc thành công, schema thực tế vẫn có thể thiếu ràng buộc mà ứng dụng mới trông đợi.

Trong một ứng dụng Python, migration vì thế phải là một điều kiện phát hành, không phải thao tác làm tay sau khi đã đưa dịch vụ web hoặc worker mới vào hoạt động. Bài này xây dựng một cổng kiểm tra bằng SQLAlchemy, Alembic, pytest và PostgreSQL: dựng trạng thái cũ, nạp dữ liệu mẫu, áp dụng migration, kiểm tra schema và dữ liệu, rồi trả mã lỗi để chặn bước phát hành nếu có vấn đề.

## Xác định điều kiện đạt trước khi viết bài kiểm tra

Một cổng migration hữu ích cần trả lời riêng những câu hỏi sau:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Đang nâng cấp từ trạng thái nào? | Revision ban đầu và đường nâng cấp được hỗ trợ |
| Đã áp dụng đúng bản migration chưa? | Revision đích cụ thể, thuộc cùng bản dựng sẽ phát hành |
| Schema có đúng hợp đồng không? | Cột, kiểu, tính nullable, khóa, ràng buộc và chỉ mục cần thiết |
| Dữ liệu có được giữ đúng không? | Số dòng, khóa, giá trị sau chuyển đổi và các bất biến nghiệp vụ |
| Dữ liệu không hợp lệ được xử lý thế nào? | Bị từ chối có chủ ý hoặc được sửa theo quy tắc đã duyệt, không âm thầm bỏ qua |
| Ứng dụng còn dùng được không? | Truy vấn hoặc smoke test của phiên bản ứng dụng phù hợp với giai đoạn rollout |
| Không áp dụng được thì điều gì xảy ra? | Job kiểm tra thất bại, job phát hành không được chạy |

Không đồng nhất ba trạng thái sau:

- **Migration hoàn tất:** công cụ không báo lỗi khi thực thi các bước đã viết.
- **Hợp đồng sau migration đúng:** kiểm tra schema và dữ liệu đều đạt.
- **Sẵn sàng phát hành:** còn phải đạt kiểm thử ứng dụng, tương thích rollout và các giới hạn vận hành.

Một bảng `alembic_version` ghi đúng revision không chứng minh schema không bị chỉnh tay. Ngược lại, thấy các cột đúng tên cũng chưa chứng minh dữ liệu đã được chuyển đổi đúng.

## Chọn dữ liệu mẫu để lỗi xuất hiện trước khi phát hành

Dùng fixture tổng hợp hoặc bản sao đã khử dữ liệu nhạy cảm. Không dùng kết nối production cho bài kiểm tra có tạo, sửa hay xóa schema. Cũng không đưa bản sao chứa email, token hoặc thông tin khách hàng thật vào kho mã, log và artifact CI.

Một bộ mẫu nhỏ nên chứa cả dữ liệu hợp lệ lẫn trường hợp buộc migration phải từ chối:

| Nhóm mẫu | Ví dụ | Điều cần quan sát |
|---|---|---|
| Bình thường | Các giá trị khác nhau, có quan hệ hợp lệ | Nâng cấp thành công, giữ nguyên số dòng và khóa |
| Rỗng | Không có bản ghi | Cài mới và nâng cấp bảng rỗng không lỗi |
| Thiếu dữ liệu | `NULL`, chuỗi rỗng, chỉ có khoảng trắng | Không lọt qua ràng buộc mới |
| Va chạm sau chuyển đổi | Hai chuỗi khác nhau nhưng cùng kết quả chuẩn hóa | Không tự ý xóa hoặc gộp bản ghi |
| Biên | Chuỗi dài, Unicode, ngày ở ranh giới nếu cột liên quan | Không cắt ngắn hoặc diễn giải sai dữ liệu |
| Quy mô đại diện | Phân bố và lượng dữ liệu gần thực tế | Đo thời gian, khóa, tải và dung lượng tạm |

Mẫu nhỏ giúp kiểm tra tính đúng. Nó không thay thế thử nghiệm quy mô lớn. Một câu `UPDATE` chạy nhanh trên ba dòng có thể gây khóa kéo dài trên hàng triệu dòng. Với khóa ngoại, cần giữ tính nhất quán giữa các bảng khi lấy mẫu; với dữ liệu lệch mạnh, cần có nhóm giá trị xuất hiện nhiều chứ không chỉ lấy vài dòng ngẫu nhiên.

## Ví dụ hoàn chỉnh: chuẩn hóa email và siết ràng buộc

Giả sử một ứng dụng Python có bảng `public.customers` ở revision `m001`:

```text
id      INTEGER PRIMARY KEY
email   TEXT, cho phép NULL, chưa có ràng buộc duy nhất
```

Revision `m002` sẽ:

1. Chuẩn hóa dữ liệu cũ bằng `lower(btrim(email))` trong PostgreSQL.
2. Bắt buộc `email` khác `NULL`.
3. Bắt buộc email không rỗng và đã ở dạng chuẩn hóa nói trên.
4. Bắt buộc email duy nhất.

Quy tắc chuẩn hóa này là **giả định nghiệp vụ của bài thực hành**, không phải quy tắc phổ quát cho mọi địa chỉ email. Nó không xác thực đầy đủ địa chỉ, không xử lý mọi dạng khoảng trắng Unicode và phụ thuộc ngữ cảnh collation của cơ sở dữ liệu. Chỉ dùng trong hệ thống thật khi quy tắc đã được chấp thuận và ứng dụng ghi dữ liệu theo cùng hợp đồng.

Nếu hai khách hàng trở thành cùng một email sau chuẩn hóa, migration phải dừng. Không chọn tùy tiện một khách hàng để giữ, không thêm hậu tố giả và không xóa dòng để làm bài kiểm tra xanh.

Đây là ví dụ kiểm tra một thay đổi siết ràng buộc. Nó **chưa phải kế hoạch triển khai không gián đoạn**: ứng dụng cũ còn gửi chữ hoa hoặc khoảng trắng sẽ bị ràng buộc mới từ chối. Phần rollout ở cuối bài giải thích cách tách thay đổi này.

### Đầu vào, đầu ra và các quyết định thiết kế

Đầu vào thành công là revision `m001` cùng ba dòng `(1, " Alice@Example.test ")`, `(2, "bob@example.test")`, `(3, "linh+đội@example.test")` trong container PostgreSQL cục bộ. Đầu ra phải là revision `m002`, ba dòng cùng ID với email lần lượt `alice@example.test`, `bob@example.test`, `linh+đội@example.test`, cùng `NOT NULL`, check chuẩn hóa và unique constraint thực sự có hiệu lực. Bộ sản phẩm thực hành gồm cấu hình `env.py`, hai revision, file test và lệnh CI bên dưới; chạy các phần theo thứ tự trong một dự án thử nghiệm riêng.

Bốn lựa chọn thiết kế gắn với bằng chứng nghiệm thu:

1. **Đường nâng cấp được ghim rõ:** `BASE=m001`, `TARGET=m002` và kiểm tra đồ thị revision giúp tránh thử một đường nhưng phát hành đường khác. Ca cài mới và ca nâng cấp được giữ riêng vì trạng thái xuất phát khác nhau.
2. **Một database cho mỗi test:** tránh dữ liệu sai hoặc DDL của ca trước làm sai kết quả ca sau. `NullPool` và khối `finally` giúp đóng connection trước khi xóa database dùng một lần.
3. **Kiểm tra cấu trúc lẫn hành vi:** reflection tìm cột và ràng buộc, còn ghi thử xác nhận `NULL`, chuỗi không chuẩn và email trùng thực sự bị từ chối. Chỉ đối chiếu tên constraint sẽ bỏ sót biểu thức sai.
4. **Một transaction cho thay đổi của ví dụ:** backfill và DDL phải cùng rollback nếu siết ràng buộc thất bại. Điều này không mặc nhiên đúng cho migration có bước ngoài transaction.

Nhánh ngoại lệ dùng ba bộ dữ liệu độc lập: `[None]`, `["   "]` và `["Same@Example.test", " same@example.test "]`. Chúng phải bị từ chối lần lượt bởi `NOT NULL`, check và unique constraint; sau lỗi, revision vẫn là `m001`, dữ liệu vẫn như trước và chưa có ràng buộc mới. Đây là kết quả mong đợi của test âm tính, không phải lý do để bỏ qua lỗi bất ngờ ở pipeline.

### Môi trường chỉ dành cho thử nghiệm

Các ví dụ dùng API SQLAlchemy 2.x, Alembic 1.x, psycopg 3 và pytest 8.x trên PostgreSQL 16. Dùng cùng loại cơ sở dữ liệu với hệ thống thật; không thay bằng SQLite rồi suy ra các hành vi DDL, khóa và transaction của PostgreSQL.

Trong một thư mục thực hành riêng, có thể khởi tạo như sau trên shell POSIX:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install 'SQLAlchemy>=2.0,<2.1' 'alembic>=1.13,<2' \
  'psycopg[binary]>=3.1,<4' 'pytest>=8,<9'
alembic init migrations
```

Các khoảng phiên bản trên chỉ giúp dựng bài thực hành. Khi đưa vào CI thật, khóa chính xác phiên bản phụ thuộc đã kiểm tra trong lockfile của dự án; khóa cả ảnh cơ sở dữ liệu bằng phiên bản hoặc digest đã duyệt. Cần tái tạo được môi trường của một lần phát hành, không cài lại tùy ý các phiên bản mới nhất.

Tạo một PostgreSQL dùng một lần, chỉ lắng nghe trên loopback:

```bash
docker run --name migration-lab \
  -e POSTGRES_USER=lab \
  -e POSTGRES_PASSWORD=lab \
  -e POSTGRES_DB=postgres \
  -p 127.0.0.1:55432:5432 \
  -d postgres:16

docker exec migration-lab pg_isready -U lab -d postgres

export TEST_ADMIN_URL='postgresql+psycopg://lab:lab@127.0.0.1:55432/postgres'
```

Chỉ chạy kiểm thử khi `pg_isready` trả thành công. Trong CI, dùng cơ chế health check có thời hạn thay vì ngủ một số giây cố định. Tên, mật khẩu và cổng ở đây chỉ dành cho container thực hành; không dùng chúng làm cấu hình production.

Tài khoản khởi tạo trên có thể tạo và xóa database, phù hợp cho container dùng một lần. Không cấp quyền đó cho tài khoản phục vụ HTTP hoặc worker trong môi trường thật. Nếu CI không cho phép `CREATE DATABASE`, hãy cấp sẵn một database riêng dùng một lần cho mỗi job và điều chỉnh fixture tương ứng; không chia sẻ một database đang bị nhiều job thay đổi.

### Cấu hình Alembic dùng được cả trong test lẫn dòng lệnh

Giữ `script_location = migrations` trong `alembic.ini` được tạo bởi `alembic init`. Với bài thực hành không có model ORM để autogenerate, thay phần nội dung `migrations/env.py` bằng cấu hình tối thiểu sau:

```python
import os

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

config = context.config
target_metadata = None


def migrate(connection):
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    supplied = config.attributes.get("connection")
    if supplied is not None:
        migrate(supplied)
        return

    engine = create_engine(os.environ["DATABASE_URL"], poolclass=NullPool)
    try:
        with engine.connect() as connection:
            migrate(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Bài thực hành yêu cầu kiểm tra trên database thật")
else:
    run_migrations_online()
```

Bài test truyền một connection đã mở cho Alembic. Vì vậy migration và giới hạn thời gian chạy nằm trong transaction do bài test quản lý. Khi dùng dòng lệnh riêng, cấu hình này lấy URL từ `DATABASE_URL`; biến `TEST_ADMIN_URL` không tự trở thành URL đích của lệnh Alembic.

Không in URL chứa mật khẩu ra log. Trong ứng dụng thật có metadata và cấu hình Alembic sẵn, tích hợp cơ chế truyền connection thay vì bỏ các thiết lập schema, so sánh kiểu hoặc import model mà dự án cần.

### Revision nền: `m001`

Ví dụ nội dung `migrations/versions/m001_customers.py`:

```python
from alembic import op
import sqlalchemy as sa

revision = "m001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.Text(), nullable=True),
        schema="public",
    )


def downgrade():
    op.drop_table("customers", schema="public")
```

Revision nền mô phỏng phiên bản đã tồn tại trước thay đổi. Với một dự án đang vận hành, phải dùng lịch sử migration thực của dự án, không viết lại revision đã phát hành cho giống ví dụ.

### Revision cần xét phát hành: `m002`

Ví dụ nội dung `migrations/versions/m002_customer_email_contract.py`:

```python
from alembic import op
import sqlalchemy as sa

revision = "m002"
down_revision = "m001"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        sa.text(
            "UPDATE public.customers "
            "SET email = lower(btrim(email))"
        )
    )
    op.alter_column(
        "customers",
        "email",
        existing_type=sa.Text(),
        nullable=False,
        schema="public",
    )
    op.create_check_constraint(
        "ck_customers_email_canonical",
        "customers",
        "email <> '' AND email = lower(btrim(email))",
        schema="public",
    )
    op.create_unique_constraint(
        "uq_customers_email",
        "customers",
        ["email"],
        schema="public",
    )


def downgrade():
    raise NotImplementedError(
        "Chuẩn hóa đã mất dạng email gốc; cần kế hoạch phục hồi riêng"
    )
```

Chủ ý của ví dụ là để PostgreSQL từ chối những dữ liệu không thỏa hợp đồng. Không bọc lỗi trong `except: pass`, không dùng `alembic stamp` để giả lập đã nâng cấp và không xóa ràng buộc nhằm vượt cổng phát hành.

Migration làm mất dạng viết ban đầu của email. Việc bỏ các ràng buộc không khôi phục được khoảng trắng hoặc chữ hoa cũ; vì vậy ví dụ khai báo rõ không hỗ trợ downgrade tự động. Trong một transaction thất bại ở PostgreSQL, thay đổi của transaction có thể được rollback. Điều đó khác với việc phục hồi dữ liệu sau một migration đã commit thành công.

## Bộ kiểm thử chạy trên database dùng một lần

Lưu đoạn dưới trong `tests/test_migration_gate.py` của dự án thực hành. Chạy từ thư mục chứa `alembic.ini`. Mỗi test có một database riêng; dữ liệu xấu của test này không ảnh hưởng test khác.

```python
import os
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

BASE = "m001"
TARGET = "m002"


def config():
    return Config("alembic.ini")


def upgrade(engine, target):
    with engine.begin() as connection:
        connection.execute(sa.text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(sa.text("SET LOCAL statement_timeout = '60s'"))
        cfg = config()
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, target)


def current_revision(engine):
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def seed(engine, emails):
    rows = [
        {"id": number, "email": email}
        for number, email in enumerate(emails, start=1)
    ]
    if rows:
        with engine.begin() as connection:
            connection.execute(
                sa.text(
                    "INSERT INTO public.customers (id, email) "
                    "VALUES (:id, :email)"
                ),
                rows,
            )


def read_rows(engine):
    with engine.connect() as connection:
        return list(
            connection.execute(
                sa.text("SELECT id, email FROM public.customers ORDER BY id")
            ).tuples()
        )


@pytest.fixture
def database():
    # Chỉ được trỏ tới PostgreSQL thử nghiệm, không phải production.
    admin_url = make_url(os.environ["TEST_ADMIN_URL"])
    # Allowlist cố định cho container loopback của bài học; sai đích thì dừng.
    if (
        admin_url.drivername != "postgresql+psycopg"
        or admin_url.host != "127.0.0.1"
        or admin_url.port != 55432
        or admin_url.database != "postgres"
        or admin_url.username != "lab"
        or admin_url.query
    ):
        raise RuntimeError("Chỉ được dùng container PostgreSQL cục bộ của bài học")
    admin = sa.create_engine(
        admin_url,
        isolation_level="AUTOCOMMIT",
        poolclass=NullPool,
    )
    # Tên tự sinh, chỉ có tiền tố cố định và ký tự hex, không lấy từ người dùng.
    name = "migration_test_" + uuid4().hex
    engine = None
    created = False
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(f'CREATE DATABASE "{name}"')
        created = True
        engine = sa.create_engine(
            admin_url.set(database=name), poolclass=NullPool
        )
        yield engine
    finally:
        if engine is not None:
            engine.dispose()
        try:
            if created:
                with admin.connect() as connection:
                    connection.exec_driver_sql(f'DROP DATABASE "{name}"')
        finally:
            admin.dispose()


@pytest.fixture
def baseline(database):
    upgrade(database, BASE)
    assert current_revision(database) == BASE
    return database


def assert_target_schema(engine):
    inspector = sa.inspect(engine)
    assert set(inspector.get_table_names(schema="public")) == {
        "customers", "alembic_version"
    }
    columns = {
        column["name"]: column
        for column in inspector.get_columns("customers", schema="public")
    }
    assert set(columns) == {"id", "email"}
    assert isinstance(columns["email"]["type"], sa.Text)
    assert columns["email"]["nullable"] is False
    assert inspector.get_pk_constraint(
        "customers", schema="public"
    )["constrained_columns"] == ["id"]

    unique = {
        item["name"]: item
        for item in inspector.get_unique_constraints(
            "customers", schema="public"
        )
    }
    assert unique["uq_customers_email"]["column_names"] == ["email"]
    checks = {
        item["name"]
        for item in inspector.get_check_constraints(
            "customers", schema="public"
        )
    }
    assert "ck_customers_email_canonical" in checks


def test_revision_graph_has_one_expected_head():
    assert ScriptDirectory.from_config(config()).get_heads() == [TARGET]


def test_fresh_database_can_reach_target(database):
    upgrade(database, TARGET)
    assert current_revision(database) == TARGET
    assert_target_schema(database)
    assert read_rows(database) == []


def test_empty_old_table_can_be_upgraded(baseline):
    upgrade(baseline, TARGET)
    assert current_revision(baseline) == TARGET
    assert_target_schema(baseline)
    assert read_rows(baseline) == []


def test_valid_data_and_new_writes(baseline):
    seed(baseline, [
        " Alice@Example.test ",
        "bob@example.test",
        "linh+đội@example.test",
    ])
    upgrade(baseline, TARGET)

    assert current_revision(baseline) == TARGET
    assert_target_schema(baseline)
    assert read_rows(baseline) == [
        (1, "alice@example.test"),
        (2, "bob@example.test"),
        (3, "linh+đội@example.test"),
    ]

    with baseline.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO public.customers (id, email) "
                "VALUES (:id, :email)"
            ),
            {"id": 99, "email": "mai@example.test"},
        )
        # Mỗi lỗi có savepoint riêng để transaction ngoài vẫn dùng được.
        for invalid in [None, "", "Upper@example.test", "alice@example.test"]:
            with pytest.raises(sa.exc.IntegrityError):
                with connection.begin_nested():
                    connection.execute(
                        sa.text(
                            "INSERT INTO public.customers (id, email) "
                            "VALUES (:id, :email)"
                        ),
                        {"id": 100, "email": invalid},
                    )
    assert read_rows(baseline)[-1] == (99, "mai@example.test")


@pytest.mark.parametrize("emails, expected_sqlstate", [
    ([None], "23502"),
    (["   "], "23514"),
    (["Same@Example.test", " same@example.test "], "23505"),
])
def test_invalid_existing_data_blocks_upgrade(
    baseline, emails, expected_sqlstate
):
    seed(baseline, emails)
    before = read_rows(baseline)

    with pytest.raises(sa.exc.IntegrityError) as caught:
        upgrade(baseline, TARGET)
    assert caught.value.orig.sqlstate == expected_sqlstate

    # DDL và backfill trong transaction PostgreSQL đều phải được rollback.
    assert current_revision(baseline) == BASE
    assert read_rows(baseline) == before
    inspector = sa.inspect(baseline)
    columns = {
        item["name"]: item
        for item in inspector.get_columns("customers", schema="public")
    }
    assert columns["email"]["nullable"] is True
    assert inspector.get_unique_constraints("customers", schema="public") == []
    assert inspector.get_check_constraints("customers", schema="public") == []
```


Fixture cố ý từ chối mọi URL ngoài container loopback đã mô tả trước khi mở connection. Nếu chuyển bài test sang một service database trong CI, phải điều chỉnh allowlist theo đúng endpoint thử nghiệm dùng một lần và cấu hình mạng cô lập đã duyệt; không bỏ guard để chấp nhận URL bất kỳ. Guard này là kiểm tra chống nhầm đích, không thay thế việc quản lý quyền và bí mật.

Các mã SQLSTATE `23502`, `23514`, `23505` lần lượt xác nhận lỗi `NOT NULL`, check và unique constraint trong ba ca âm tính. Bắt riêng `IntegrityError` rồi đối chiếu mã lỗi tránh biến lỗi kết nối hoặc thiếu quyền thành một test “từ chối dữ liệu” đạt giả.

### Các khẳng định trong bộ kiểm thử chứng minh điều gì?

- Test đồ thị revision phát hiện nhiều head ngoài dự kiến hoặc target không còn là head của ví dụ tuyến tính này. Dự án có nhiều nhánh migration hợp lệ phải định nghĩa tập head mong muốn riêng, không xóa nhánh chỉ để làm test đạt.
- Test database mới kiểm tra đường cài đặt từ đầu tới revision đích.
- Test bảng cũ rỗng kiểm tra một trạng thái nâng cấp khác với cài mới.
- Test dữ liệu hợp lệ kiểm tra chính xác giá trị, số dòng và khóa sau backfill, không chỉ đếm dòng.
- Kiểm tra schema đối chiếu tên cột, kiểu, nullable, khóa chính và ràng buộc quan trọng. Test ghi thử bổ sung bằng chứng rằng các ràng buộc thực sự có tác dụng, thay vì chỉ có đúng tên.
- Test dữ liệu xấu yêu cầu migration thất bại và kiểm tra việc rollback. Các test này **đạt khi lỗi được từ chối đúng dự kiến**. Điều đó không có nghĩa CI được phép bỏ qua lỗi nâng cấp của một bộ dữ liệu dự kiến hợp lệ.

Savepoint trong test ghi dữ liệu xấu là có chủ ý. Trên PostgreSQL, một lỗi SQL làm transaction hiện tại rơi vào trạng thái lỗi; không thể cứ bắt exception rồi tiếp tục truy vấn trong cùng transaction nếu chưa rollback hoặc rollback về savepoint.

Giới hạn `5s` và `60s` chỉ là ngân sách ngắn cho fixture nhỏ của bài học. Không coi đó là cam kết thời gian production. `statement_timeout` giới hạn từng câu lệnh, không phải tổng thời gian toàn bộ migration; CI cần thêm timeout cho cả job.

Bài test rollback dựa trên DDL giao dịch của PostgreSQL và migration này không rời transaction. Không suy rộng sang mọi hệ quản trị hoặc lệnh như tạo chỉ mục đồng thời, vốn có yêu cầu transaction khác. Khi migration có bước commit riêng hoặc thao tác ngoài cơ sở dữ liệu, phải kiểm tra và phục hồi từng trạng thái trung gian đó.

## Đưa kết quả thành cổng phát hành bắt buộc

Chạy bộ kiểm thử bằng mã thoát thật của pytest:

```bash
set -euo pipefail
mkdir -p artifacts
python -m pytest -q tests/test_migration_gate.py \
  --junitxml=artifacts/migration-gate.xml
```

Luồng phát hành nên thể hiện quan hệ phụ thuộc rõ ràng:

```mermaid
flowchart TD
    A["Bản dựng bất biến và phụ thuộc đã khóa"] --> B["Database thử nghiệm sẵn sàng, đúng endpoint"]
    B --> C["Dựng revision nền và nạp fixture"]
    C --> D["Áp dụng revision đích"]
    D --> E["Đối chiếu revision, schema và dữ liệu"]
    E --> F["Smoke test ứng dụng và tương thích rollout"]
    F --> G{"Mọi kiểm tra bắt buộc đều đạt?"}
    G -->|Có| H["Cho phép job phát hành phụ thuộc chạy"]
    G -->|Không| I["Chặn phát hành và lưu bằng chứng đã lọc"]
    B -->|Lỗi hạ tầng| I
    D -->|Lỗi bất ngờ trên dữ liệu hợp lệ| I
    E -->|Sai hợp đồng| I
```


Cấu hình CI và chính sách nhánh phải làm cho kiểm tra migration trở thành điều kiện bắt buộc. Không chỉ thêm một job có tên đẹp rồi để bước deploy chạy độc lập.

Các điều kiện tối thiểu của cổng:

- Job migration phải thành công trước job phát hành; không dùng tùy chọn bỏ qua lỗi cho job này.
- Cổng chạy đúng commit và đúng tập migration trong bản dựng sẽ phát hành. Không kiểm tra một nhánh rồi triển khai một nhánh khác.
- Lỗi kết nối, database chưa sẵn sàng, thiếu quyền, timeout hoặc không tìm thấy test đều không được diễn giải thành thành công.
- Nếu chuyển đầu ra qua `tee`, giữ `pipefail` để mã thoát của pytest không bị mã thoát thành công của `tee` che khuất.
- Lưu báo cáo ngay cả khi kiểm tra thất bại, nhưng việc tải báo cáo thành công không thay thế trạng thái thất bại của job.
- Chạy migration phát hành bằng một tiến trình được điều phối riêng. Không để từng replica WSGI/ASGI hoặc từng worker đồng loạt tự nâng cấp schema lúc khởi động.

Nếu kiểm tra thất bại, bước deploy phải không được khởi chạy. Thử chủ động một thay đổi sai, chẳng hạn bỏ lệnh tạo unique constraint, để xác nhận không chỉ test đỏ mà đường phát hành cũng thực sự bị chặn. Đây là kiểm tra cơ chế bảo vệ, không phải sửa pipeline để bỏ qua test.

## Bổ sung đường nâng cấp và schema thực tế của dự án

Ví dụ chỉ có một revision nền `m001`. Với dự án thật, cần có ma trận đường nâng cấp:

| Trạng thái xuất phát | Mục đích |
|---|---|
| Database hoàn toàn mới | Phát hiện lịch sử migration không còn tạo được hệ thống từ đầu |
| Revision đang chạy tại môi trường đích | Kiểm tra đúng đường nâng cấp sắp thực hiện |
| Phiên bản cũ nhất còn được hỗ trợ nâng cấp | Kiểm tra các bước trung gian còn hợp lệ |
| Snapshot đã khử dữ liệu nhạy cảm, có phân bố đại diện | Phát hiện vấn đề dữ liệu và ước lượng vận hành |

Phải biết revision thực tế trước khi áp dụng. Không gán `m001` cho một schema bất kỳ bằng `stamp` rồi coi như đã tái hiện production. Nếu schema đã bị chỉnh tay, cần ghi nhận và xử lý sai lệch trước khi nâng cấp.

Trong PostgreSQL, những đối tượng sau có thể cần kiểm tra thêm tùy hợp đồng ứng dụng:

- `server_default`, identity/sequence và giá trị sequence sau khi nạp dữ liệu có khóa tường minh.
- Khóa ngoại, hành động khi xóa hoặc cập nhật, tính trì hoãn ràng buộc.
- Chỉ mục riêng, chỉ mục biểu thức hoặc có điều kiện và tình trạng hợp lệ của chỉ mục.
- Constraint được tạo nhưng chưa được validate trên dữ liệu cũ.
- Schema khác `public`, view, enum, extension, trigger và quyền của tài khoản ứng dụng.
- Collation, timezone và phiên bản hệ quản trị có ảnh hưởng tới kết quả chuyển đổi.

Không so sánh chuỗi DDL nguyên văn một cách máy móc: hệ quản trị có thể chuẩn hóa biểu thức, thêm cast hoặc thay cách đặt ngoặc. Nên đối chiếu thuộc tính có ý nghĩa và kiểm tra hành vi. Với bảng quan trọng, có thể dùng thêm truy vấn catalog hoặc bản chụp schema được chuẩn hóa.

Script SQL sinh ra ở chế độ offline chỉ cho thấy câu lệnh dự định chạy. So sánh model ORM với database chỉ bao phủ các khác biệt mà cơ chế so sánh hỗ trợ. Cả hai đều không thay thế việc áp dụng thật trên dữ liệu mẫu và đối chiếu bất biến nghiệp vụ.

## Từ tính đúng sang kế hoạch vận hành an toàn

### Không để dữ liệu mới làm vô hiệu lần thử trước

Một bản sao hợp lệ hôm qua không đảm bảo dữ liệu production hôm nay vẫn hợp lệ. Trong ví dụ email, nếu phiên bản cũ tiếp tục ghi email có khoảng trắng hoặc tạo trùng sau khi lấy snapshot, migration vẫn có thể thất bại khi phát hành.

Với thay đổi không tương thích, nên tách theo hướng mở rộng rồi thu hẹp:

1. Phát hành thay đổi ứng dụng để chặn hoặc chuẩn hóa dữ liệu mới theo quy tắc đã duyệt, vẫn tương thích schema cũ.
2. Xác định và xử lý dữ liệu cũ không hợp lệ bằng quy trình có kiểm đếm và quyết định nghiệp vụ rõ ràng.
3. Backfill theo lô nếu cần, đo tải và khóa, có cơ chế chạy lại an toàn.
4. Thử việc thêm ràng buộc trên snapshot mới; kiểm tra cả ứng dụng và tác vụ nền đang cùng chạy.
5. Siết ràng buộc khi dữ liệu đã thỏa điều kiện và đường ghi cũ không còn tạo dữ liệu vi phạm.
6. Chỉ bỏ cấu trúc hoặc mã tương thích sau khi các phiên bản cũ không còn sử dụng chúng.

Một truy vấn preflight chỉ mang tính quan sát: dữ liệu có thể thay đổi sau truy vấn đó. Ràng buộc trong database mới là lớp bảo vệ cuối cùng cho tính nhất quán; việc điều phối đường ghi quyết định khả năng nâng cấp không gián đoạn.

### Đo đúng thứ có thể làm gián đoạn dịch vụ

Ngoài tổng thời gian, hãy đo thời gian chờ và giữ khóa, dung lượng phát sinh, tải I/O, transaction dài, tác động tới truy vấn đồng thời và độ trễ replica nếu hệ thống có replication. Dùng dữ liệu quy mô đại diện và cùng đặc tính quan trọng của môi trường đích.

Thử với tài khoản migration có quyền dự kiến, rồi smoke test bằng tài khoản ứng dụng thực tế. Một test chạy hoàn toàn bằng superuser không chứng minh tài khoản ứng dụng sẽ đọc hoặc ghi được bảng sau migration.

### Chuẩn bị phục hồi trước khi áp dụng thật

- Phân biệt rollback transaction, downgrade schema, rollback ứng dụng và khôi phục dữ liệu từ bản sao lưu.
- Với thao tác mất dữ liệu hoặc không thể đảo ngược, phải có bản sao lưu phù hợp và đã diễn tập khôi phục theo nhu cầu của hệ thống.
- Nếu migration đã commit nhưng ứng dụng mới lỗi, không tự động chạy downgrade chỉ vì có hàm tên `downgrade`.
- Nếu một bước phi giao dịch đã chạy một phần, ghi nhận trạng thái thực tế rồi dùng kế hoạch tiếp tục hoặc sửa tiến đã được kiểm tra. Không sửa revision đã phát hành một cách âm thầm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thêm `NOT NULL` ngay, migration dừng | Dữ liệu cũ còn `NULL`; lệnh siết hợp đồng không thể áp dụng | Đếm và xác định dữ liệu thiếu trên fixture; quyết định backfill hợp lệ hoặc ngừng thay đổi, không điền giá trị giả tùy tiện |
| Tạo unique constraint thất bại sau `lower(btrim(email))` | Hai giá trị gốc khác nhau trở thành cùng giá trị; tự xóa một dòng sẽ mất khách hàng | Tìm nhóm va chạm bằng đúng phép chuyển đổi, giữ nguyên ID và xin quyết định nghiệp vụ trước khi xử lý |
| Thấy revision đúng nên bỏ qua kiểm tra schema | Schema có thể bị chỉnh tay hoặc migration viết thiếu constraint; ứng dụng mới gặp dữ liệu không hợp lệ | Đối chiếu reflection và ghi thử để chứng minh hành vi; sửa migration chưa phát hành hoặc kỳ vọng sai, không chỉ sửa số revision hay `stamp` |
| Timeout hoặc chờ khóa thì chỉ tăng thời hạn | DDL có thể tranh khóa với truy vấn dài; tăng timeout mù quáng kéo dài gián đoạn | Xác định câu lệnh và tải đồng thời, đo chờ/giữ khóa trên mẫu quy mô đại diện rồi tách backfill hoặc điều chỉnh chiến lược |
| Xuất hiện nhiều Alembic head rồi tự xóa một revision | Hai nhánh cùng thay đổi lịch sử; xóa nhánh có thể bỏ sót thay đổi hoặc phá đường nâng cấp | Kiểm tra đồ thị và quyết định merge phù hợp lịch sử thật; cập nhật tập head mong đợi nếu đa nhánh là thiết kế hợp lệ |
| Chỉ lỗi trên CI nhưng máy cá nhân xanh | Khác engine, version, extension, collation, quyền, dependency hoặc database chưa sẵn sàng làm kết quả không tái tạo được | Dùng đúng engine và phiên bản đã khóa, health check có hạn, so sánh cấu hình và chạy bằng quyền dự kiến |
| CI xanh dù đã cố tình bỏ unique constraint | Test không được thu thập, `tee` che mã thoát hoặc deploy không phụ thuộc gate; ứng dụng có thể được phát hành khi schema sai | Bỏ cơ chế nuốt mã lỗi hoặc cho phép job lỗi, giữ `pipefail`, kiểm tra số test và quan hệ job; chỉ nghiệm thu khi test đỏ làm deploy không chạy |
| Test âm tính bắt mọi exception hoặc bắt lỗi rồi tiếp tục SQL | Lỗi hạ tầng bị nhận nhầm là lỗi dữ liệu; PostgreSQL còn ở transaction lỗi nên truy vấn sau tiếp tục thất bại | Bắt `IntegrityError` và SQLSTATE mong đợi; dùng savepoint cho từng lần ghi thử hoặc rollback transaction trước truy vấn kế tiếp |

Báo cáo lỗi nên gồm revision bắt đầu và đích, commit/bản dựng, loại cơ sở dữ liệu, tên bước thất bại và mã lỗi phù hợp. Chỉ lưu dữ liệu mẫu tối thiểu cần tái hiện; bỏ thông tin xác thực và dữ liệu cá nhân khỏi log.

## Bài thực hành

Mỗi bài dùng database hoặc nhánh thực hành riêng, khởi tạo lại từ dữ kiện đã cho. Không sửa lịch sử migration đã phát hành, không dùng dữ liệu thật và không chạy job deploy có tác động ra môi trường phục vụ.

1. **Nâng cấp có bảo toàn dữ liệu.** Đầu vào: `m001`, hai dòng `(11, " Mai@Example.test ")`, `(27, "nam@example.test")`. Viết test nâng cấp tới `m002`, đối chiếu chính xác các dòng, revision và ba ràng buộc. Đầu ra: đoạn test với kỳ vọng cụ thể và kết quả mong đợi khi chạy; giải thích vì sao ba ca âm tính của suite mẫu có thể cùng đạt mà không cho phép bỏ qua lỗi nâng cấp bất ngờ.
2. **Bộ mẫu biên độc lập.** Mỗi nhóm chạy trên một database `m001` riêng: (a) chuỗi gồm 300 ký tự `a` nối với `@example.test`; (b) `"  Nhóm@Example.test  "`; (c) `None`; (d) `"   "`; (e) cặp `"DUP@Example.test"` và `" dup@example.test "`. Đầu ra: bảng kết quả mong đợi cho từng nhóm, test giữ nguyên ID/số dòng ở ca thành công và test SQLSTATE, revision, dữ liệu trước/sau ở ca thất bại. Dùng PostgreSQL thử nghiệm UTF-8 với collation đã cố định, không thay bằng phép `.strip()`/`.lower()` Python.
3. **Kiểm tra khả năng phát hiện migration sai.** Đầu vào: bản sao revision `m002` chưa phát hành bị bỏ duy nhất lệnh `op.create_unique_constraint`, fixture hợp lệ hai email khác nhau và fixture trùng sau chuẩn hóa ở hai database riêng. Đầu ra: dự đoán các khẳng định bị phá vỡ, ít nhất một test schema và một test hành vi bắt được lỗi; khôi phục lệnh trước khi kết thúc. Không sửa expected để chấp nhận schema thiếu ràng buộc.
4. **Chứng minh gate chặn phát hành.** Đầu vào: một pipeline thử nghiệm với job `migration_gate` chạy file test mẫu và job `deploy_probe` chỉ ghi thông báo, không triển khai thật. Lần lượt thử suite đạt, một assertion sai, database không kết nối được và đường dẫn test không tồn tại. Đầu ra: bảng trạng thái hai job cho bốn lần chạy, cấu hình quan hệ phụ thuộc và bằng chứng rằng tải báo cáo thành công không làm gate thất bại chuyển thành xanh.
5. **Thiết kế rollout tương thích.** Đầu vào: ứng dụng web cũ và worker vẫn ghi email chữ hoa, snapshot có cặp `"A@Example.test"` / `" a@example.test "`, còn `m002` có backfill mất dạng gốc và không có downgrade tự động. Đầu ra: kế hoạch theo giai đoạn nêu thứ tự sửa đường ghi, xử lý va chạm theo quyết định nghiệp vụ, kiểm tra trên snapshot mới, đo khóa và điều kiện dừng; phân biệt phục hồi trước/sau commit. Không tự chọn khách hàng để xóa hay gộp.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Nạp ID tường minh bằng `INSERT` có tham số vì helper `seed` mẫu tự đánh số từ 1. Sau `upgrade(engine, TARGET)`, yêu cầu revision `m002`, `assert_target_schema(engine)` đạt và `read_rows(engine) == [(11, "mai@example.test"), (27, "nam@example.test")]`. Kiểm tra thêm ghi `NULL`, chuỗi không chuẩn và trùng email bị từ chối trong savepoint riêng. Các test âm tính của suite đạt vì đúng loại lỗi và SQLSTATE đã được dự kiến, kèm rollback về `m001`; lỗi khác hoặc lỗi ở dữ liệu hợp lệ phải làm test thất bại.
2. Nhóm (a) thành công và giữ đủ 313 ký tự vì `TEXT` và hợp đồng ví dụ không đặt giới hạn độ dài, không xác thực đầy đủ địa chỉ. Nhóm (b) thành công với `nhóm@example.test` theo phép `lower(btrim(email))` của PostgreSQL trong collation thực hành đã cố định; phải đối chiếu kết quả trên engine này, không giả định mọi collation đều giống nhau. Nhóm (c), (d), (e) thất bại lần lượt với `23502`, `23514`, `23505`. Mỗi ca lỗi giữ revision `m001`, giá trị gốc và không có ràng buộc mới nhờ rollback toàn transaction. Không ghép các nhóm vào một transaction vì lỗi đầu có thể che lỗi sau.
3. Reflection không tìm được `uq_customers_email`, nên kiểm tra schema thất bại. Nếu bỏ qua assertion schema để kiểm tra độc lập hành vi, chèn một ID mới với email đã tồn tại sẽ không phát sinh `IntegrityError`, làm test mong đợi lỗi thất bại. Fixture hai email va chạm cũng nâng cấp thành công trái với yêu cầu phải bị từ chối. Mỗi dấu hiệu chứng minh test bảo vệ hợp đồng thật; không đổi expected để hợp thức hóa lỗi migration.
4. Suite đạt: gate thành công, `deploy_probe` được chạy. Assertion sai, lỗi kết nối, đường dẫn test sai: gate thất bại và `deploy_probe` bị bỏ qua do dependency không đạt. Đặt dependency thành công bắt buộc, không cho phép lỗi, bảo toàn mã thoát pytest với `set -euo pipefail`; nếu tải báo cáo dùng điều kiện luôn chạy, chỉ áp dụng điều kiện đó cho bước tải artifact, không áp dụng cho job deploy. Như vậy báo cáo được lưu mà quyền phát hành vẫn bị chặn.
5. Trước tiên chốt quy tắc chuẩn hóa và quyết định nghiệp vụ cho cặp va chạm; phát hành web lẫn worker đã sửa đường ghi, vẫn chạy được trên schema cũ và có cách ngăn trùng trong giai đoạn chuyển tiếp. Sau khi xác nhận không còn writer cũ, xử lý dữ liệu tồn có kiểm đếm, giữ dấu vết quyết định và thử lại trên snapshot mới đã khử dữ liệu nhạy cảm. Đo khóa/tải, thử quyền thực tế, diễn tập khôi phục rồi mới siết constraint; dừng nếu còn va chạm, writer cũ hoặc vượt ngân sách vận hành. Lỗi trước commit của migration giao dịch này có thể rollback; sau commit không thể tái tạo chữ hoa/khoảng trắng từ dữ liệu chuẩn hóa, phải theo kế hoạch sửa tiến hoặc khôi phục đã thử, không tự gọi downgrade.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `alembic_version` ghi đúng `m002` không đủ chứng minh database có hợp đồng mới?
2. Vì sao test nhiều lần ghi dữ liệu sai cần savepoint thay vì chỉ bắt exception rồi tiếp tục trong cùng transaction?
3. `alembic stamp` khác `upgrade` thế nào, và vì sao không dùng `stamp` để chữa một lần nâng cấp thất bại?
4. Rollback transaction khác downgrade schema như thế nào khi backfill đã chuẩn hóa email?
5. Dùng SQLite cho suite này có chứng minh được hành vi khóa và DDL của PostgreSQL không? Vì sao?
6. Nếu mỗi câu lệnh đều dưới `statement_timeout`, toàn bộ job có chắc kết thúc trong cùng khoảng thời gian đó không?
7. Snapshot đã vượt cổng hôm qua có bảo đảm siết constraint hôm nay thành công khi ứng dụng cũ vẫn ghi dữ liệu không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Revision là dấu vết công cụ, không phải bản chứng nhận mọi đối tượng thực tế. Schema có thể bị chỉnh tay hoặc migration tạo sai ràng buộc; cần reflection, đối chiếu dữ liệu và ghi thử để kiểm tra hợp đồng.
2. Một lỗi SQL làm transaction PostgreSQL ở trạng thái lỗi. Rollback về savepoint cho từng lần ghi sai khôi phục khả năng tiếp tục transaction ngoài; bắt exception đơn thuần không làm điều đó.
3. `stamp` chỉ điều chỉnh dấu revision, không thi hành các thao tác nâng cấp. Dùng nó để che lỗi có thể khiến ứng dụng tin schema đã mới dù cột/ràng buộc còn thiếu; cần sửa nguyên nhân rồi thử lại từ trạng thái đã xác minh.
4. Rollback hủy các thay đổi chưa commit trong transaction thất bại của ví dụ. Downgrade là một migration ngược sau khi nâng cấp, không tự khôi phục giá trị email gốc đã bị mất do chuẩn hóa và commit.
5. Không. Engine khác có hành vi transaction DDL, ràng buộc, kiểu dữ liệu và khóa khác; suite này cần chính PostgreSQL cùng các đặc tính môi trường quan trọng để suy luận có giá trị.
6. Không. `statement_timeout` áp dụng từng câu lệnh, nhiều câu liên tiếp vẫn có thể khiến tổng thời gian vượt ngân sách. Cần thêm timeout cả job, đồng thời đo thời gian chờ/giữ khóa và có điều kiện dừng.
7. Không. Writer có thể tạo vi phạm sau thời điểm lấy snapshot; phải điều phối đường ghi, xử lý dữ liệu tồn và kiểm tra lại gần thời điểm áp dụng. Ràng buộc database là lớp bảo vệ cuối cùng, còn snapshot chỉ chứng minh trạng thái đã thử.

</details>

## Checklist trước khi xuất bản

- [ ] Ghim revision bắt đầu, revision đích và tập head mong đợi cho đúng commit/bản dựng sẽ phát hành.
- [ ] Chạy được cả cài mới và nâng cấp từ các revision còn được hỗ trợ, không dùng `stamp` giả lập trạng thái cũ.
- [ ] Fixture chỉ chứa dữ liệu tổng hợp hoặc đã khử nhạy cảm, có dữ liệu rỗng, hợp lệ, thiếu và va chạm sau chuyển đổi.
- [ ] Xác nhận URL thuộc allowlist database thử nghiệm cô lập trước khi tạo/xóa database; không log URL chứa mật khẩu.
- [ ] Mỗi test có database riêng, đóng connection và dọn tài nguyên kể cả khi test thất bại.
- [ ] Đối chiếu tên/kiểu cột, nullable, khóa và ràng buộc quan trọng; ghi thử chứng minh hành vi, không chỉ đúng tên.
- [ ] So sánh chính xác ID, số dòng và giá trị chuyển đổi; ca âm tính đối chiếu đúng SQLSTATE và trạng thái rollback.
- [ ] Khóa phiên bản dependency/database đã duyệt; health check có thời hạn và dùng quyền migration dự kiến.
- [ ] Chứng minh assertion sai, lỗi kết nối và thiếu test đều chặn job phát hành, kể cả khi bước tải báo cáo thành công.
- [ ] Đo khóa, tải và thời gian trên mẫu quy mô đại diện; đặt timeout câu lệnh và toàn job theo ngân sách được duyệt.
- [ ] Xác nhận web, WSGI/ASGI và worker đang cùng chạy tương thích với schema; chỉ một tiến trình được điều phối áp dụng migration.
- [ ] Có điều kiện dừng, kế hoạch sửa tiến/khôi phục đã thử và báo cáo lỗi đã lọc bí mật cho thao tác không đảo ngược.

## Tổng kết

Điểm cốt lõi là thử đúng đường nâng cấp, trên đúng loại database và dữ liệu đủ sức làm lộ lỗi; sau đó kiểm tra kết quả thay vì chỉ tin thông báo thành công. Một migration không áp dụng được phải dừng việc phát hành, không trở thành việc khắc phục thủ công sau khi ứng dụng mới đã được đưa vào phục vụ.

## Tài liệu tham khảo

- [Alembic Cookbook](https://alembic.sqlalchemy.org/en/latest/cookbook.html): tra cách chia sẻ connection giữa lời gọi chương trình và `env.py` để điều khiển transaction khi chạy migration.
- [SQLAlchemy 2.0 – Reflecting Database Objects](https://docs.sqlalchemy.org/en/20/core/reflection.html): tra `Inspector`, cột, khóa, unique constraint và check constraint để kiểm chứng schema thực tế.
- [PostgreSQL 16 – Constraints](https://www.postgresql.org/docs/16/ddl-constraints.html): tra ý nghĩa `NOT NULL`, check, unique và tác dụng trên dữ liệu hiện có hoặc ghi mới.
- [PostgreSQL 16 – Explicit Locking](https://www.postgresql.org/docs/16/explicit-locking.html): tra mức khóa, xung đột khóa và savepoint để đánh giá rủi ro vận hành của DDL.
- [pytest – Exit codes](https://docs.pytest.org/en/stable/reference/exit-codes.html): tra ý nghĩa mã thoát, phân biệt test thất bại với không thu thập được test để thiết kế cổng CI không bỏ lọt lỗi.
