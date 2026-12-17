# Tích hợp lệnh migration Alembic hoặc Django vào quy trình khởi tạo và phát hành ứng dụng

> **Trọng tâm bài học:** Tách việc tạo migration trong phát triển khỏi việc áp dụng migration đã duyệt trong khởi tạo và phát hành. **Nguyên tắc cốt lõi:** Chỉ một tiến trình được điều phối áp dụng đúng artifact vào đúng database, và rollout chỉ tiếp tục khi migration thành công cùng các điều kiện tương thích đã được kiểm chứng.

## Mục tiêu học tập

- Phân loại lệnh khởi tạo công cụ, tạo migration, kiểm tra trong CI và áp dụng khi phát hành.
- Cấu hình Alembic hoặc Django để đọc đúng database đích và dừng khi thiếu cấu hình bắt buộc.
- Thiết kế release gate giữ mã thoát lỗi, không để từng replica tự thay đổi lược đồ.
- Kiểm chứng cả đường tạo database trống và đường nâng cấp có dữ liệu giả bằng cùng artifact.
- Lập điều kiện chuyển bước expand–migrate–contract và phương án xử lý migration thất bại.

Migration không chỉ là một lệnh chạy sau khi sửa model. Đó là một phần của hợp đồng giữa mã ứng dụng, cấu trúc cơ sở dữ liệu và quy trình phát hành. Một bản phát hành chỉ sẵn sàng phục vụ khi cấu trúc dữ liệu đáp ứng những gì mã của nó cần, và những phiên bản ứng dụng còn đang chạy vẫn hoạt động được trong lúc chuyển tiếp.

Bài này trình bày cách đưa Alembic hoặc migration của Django vào vòng đời ứng dụng Python: tạo môi trường mới, kiểm tra trong CI, áp dụng trước khi triển khai, xử lý lỗi và phát hành thay đổi nhiều bước. Các lệnh minh họa dùng dự án và cơ sở dữ liệu cục bộ dùng một lần. Không chạy các lệnh thay đổi dữ liệu trên cơ sở dữ liệu thật chỉ để thử bài học.

## Bắt đầu bằng việc tách ba loại công việc

| Công việc | Người hoặc hệ thống thực hiện | Nơi thực hiện | Kết quả |
| --- | --- | --- | --- |
| Khởi tạo công cụ migration | Lập trình viên, một lần cho dự án | Môi trường phát triển | Thư mục migration và cấu hình được đưa vào Git |
| Tạo và duyệt migration | Lập trình viên, trong thay đổi mã nguồn | Môi trường phát triển và code review | Tệp migration có thứ tự, được kiểm tra cùng thay đổi model |
| Áp dụng migration đã duyệt | Lệnh bootstrap hoặc release job được kiểm soát | Cơ sở dữ liệu đích xác định rõ | Lược đồ tiến đến phiên bản đã chọn |

`alembic init` và `makemigrations` không phải là lệnh phát hành. Release job chỉ chạy những migration đã nằm trong gói phát hành. Nếu tự sinh migration khi container khởi động, mỗi container có thể tạo lịch sử khác nhau, tệp không qua duyệt và không được lưu lại trong mã nguồn.

Một quy trình cơ bản là:

```mermaid
flowchart TD
    A["Sửa model trong phát triển"] --> B["Tạo và duyệt migration, dữ liệu, tác động khóa"]
    B --> C["Commit model cùng migration"]
    C --> D["CI kiểm thử tạo mới và nâng cấp"]
    D --> E["Đóng gói artifact bất biến"]
    E --> F["Giữ khóa phát hành theo database đích"]
    F --> G["Release job áp dụng migration từ artifact"]
    G --> H{"Migration thành công?"}
    H -->|Không| I["Dừng rollout, lưu bằng chứng và xử lý trạng thái DB"]
    H -->|Có| J["Rollout web và worker tương thích"]
    J --> K["Smoke test, quan sát và kết thúc release"]
```

Có thể dùng Alembic cho ứng dụng SQLAlchemy hoặc công cụ migration tích hợp của Django cho ứng dụng Django. Hai nhánh dưới đây là lựa chọn thay thế. Không để cả hai cùng sở hữu và thay đổi một tập bảng nếu chưa có thiết kế phân quyền sở hữu rõ ràng.

## Nhánh Alembic: khởi tạo dự án và chuẩn bị lệnh áp dụng

Giả sử ứng dụng `inventory` dùng SQLAlchemy. Các phụ thuộc SQLAlchemy, Alembic và driver cơ sở dữ liệu được khai báo, khóa phiên bản theo quy ước của dự án và cài từ cùng nguồn phụ thuộc trong phát triển, CI và release.

Cấu trúc tối thiểu:

```text
project/
├── pyproject.toml
├── alembic.ini
├── inventory/
│   ├── __init__.py
│   ├── db.py
│   └── models.py
└── migrations/
    ├── env.py
    ├── script.py.mako
    └── versions/
```

Một model minh họa, không chứa kết nối hoặc thao tác ghi lúc import:

```python
# inventory/db.py
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

```python
# inventory/models.py
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from inventory.db import Base


class Item(Base):
    __tablename__ = "item"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
```

Lập trình viên khởi tạo bộ khung một lần từ thư mục dự án:

```sh
alembic init migrations
```

Đưa cấu hình và toàn bộ bộ khung cần thiết vào Git, kể cả `env.py`, `script.py.mako` và các revision. Không chạy lại lệnh này cho mỗi môi trường triển khai.

Đặt vị trí script trong phần `[alembic]` của `alembic.ini` theo vị trí tệp cấu hình:

```ini
[alembic]
script_location = %(here)s/migrations
```

Dự án phải được cài thành package trong môi trường chạy để `inventory` import được. Không dựa vào việc tình cờ có đúng thư mục làm việc. Khi đóng gói container hoặc bản phân phối, kiểm tra rằng `alembic.ini` và thư mục `migrations` thực sự có trong artifact; cài package ứng dụng không mặc nhiên bảo đảm mang theo mọi tệp ngoài package.

### Nối metadata và cấu hình cơ sở dữ liệu

Alembic cần thấy cùng metadata mà ứng dụng sử dụng. Với ví dụ này, `env.py` có thể có dạng tối giản sau. Tệp này thay thế nội dung mẫu tương ứng; các dự án nhiều metadata, nhiều engine hoặc chạy async cần cấu hình riêng, không ghép nguyên xi.

```python
# migrations/env.py
import os

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from inventory.db import Base
from inventory import models  # Đăng ký các bảng vào Base.metadata.


target_metadata = Base.metadata


def database_url() -> str:
    # Không có giá trị mặc định: thiếu cấu hình thì dừng, không tạo nhầm DB.
    return os.environ["DATABASE_URL"]


def run_migrations_offline() -> None:
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(database_url(), poolclass=NullPool)
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

Lấy URL trực tiếp từ biến môi trường tránh lưu mật khẩu trong Git. Secret thật được cấp từ hệ thống quản lý bí mật khi chạy. Không in URL chứa thông tin xác thực ra log. Ví dụ trên dùng engine đồng bộ; nếu ứng dụng chính dùng driver chỉ hỗ trợ async, cần chọn mẫu Alembic async thích hợp hoặc cấp URL migration với driver đồng bộ tương thích.

### Tạo revision ở môi trường phát triển

Với SQLite cục bộ dùng một lần:

```sh
export DATABASE_URL='sqlite:///./inventory-dev.sqlite3'
alembic -c alembic.ini revision --autogenerate -m "create item table"
# Mở và duyệt tệp revision vừa tạo trước khi áp dụng.
alembic -c alembic.ini upgrade head
alembic -c alembic.ini current
alembic -c alembic.ini heads
```

`revision --autogenerate` tạo bản đề xuất bằng cách so metadata với cơ sở dữ liệu được cấu hình. Nó không hiểu đầy đủ ý định nghiệp vụ, đặc biệt khi đổi tên cột hoặc bảng, thay đổi dữ liệu hay chuyển đổi kiểu có rủi ro. Trước khi sinh revision mới, cơ sở dữ liệu phát triển cần ở revision gốc mà bạn định xây tiếp, thường là head hiện có của nhánh.

Đọc cả `upgrade()` và `downgrade()`. Xem revision có vô tình xóa bảng không, có giả định dữ liệu đang sạch không và có giữ khóa lâu không. Nếu định thêm ràng buộc bắt buộc cho bảng đã có dữ liệu, phải có bước xử lý dữ liệu cũ phù hợp, không chỉ một thao tác thêm ràng buộc.

Một vài lệnh cần phân biệt:

| Lệnh Alembic | Ý nghĩa |
| --- | --- |
| `history` | Xem quan hệ các revision trong mã nguồn |
| `heads` | Xem các đầu nhánh của đồ thị migration |
| `current` | Đọc revision cơ sở dữ liệu đang ghi nhận |
| `upgrade head` | Áp dụng các revision còn thiếu đến head, khi đích này không mơ hồ |
| `upgrade <revision_id>` | Nâng cấp đến revision đích đã chọn |
| `stamp <revision_id>` | Chỉ thay thông tin phiên bản, không thực thi thay đổi lược đồ |

`stamp head` không sửa được cơ sở dữ liệu thiếu bảng. Chỉ dùng stamp khi đã xác minh lược đồ thật tương ứng với revision được ghi nhận, chẳng hạn một thủ tục tiếp nhận cơ sở dữ liệu sẵn có đã được duyệt. Không dùng nó để làm pipeline xanh sau khi migration thất bại.

Nếu dự án quy định một dòng migration, CI phải phát hiện nhiều head ngoài ý muốn. Việc hợp nhất revision cần được giải quyết trong nhánh phát triển, kiểm tra xung đột thao tác và commit revision hợp nhất. Không tự tạo merge revision trên máy phát hành.

## Nhánh Django: đưa migration vào mã nguồn và phát hành

Giả sử dự án Django có `manage.py`, settings đã nạp đúng ứng dụng `inventory`, và model tương ứng:

```python
# inventory/models.py
from django.db import models


class Item(models.Model):
    name = models.CharField(max_length=120)
```

Ở môi trường phát triển, sau khi thay đổi model:

```sh
python manage.py makemigrations inventory
# Duyệt tệp inventory/migrations/0001_initial.py hoặc tệp mới được sinh.
python manage.py migrate --plan
python manage.py migrate --noinput
python manage.py showmigrations inventory
```

Commit cả model và tệp migration. Giữ cả `inventory/migrations/__init__.py`. Thư mục migration là mã nguồn, không phải cache để đưa vào `.gitignore`.

Ở môi trường phát hành, settings phải lấy cấu hình cơ sở dữ liệu đích từ nguồn cấu hình của môi trường đó và dừng khi thiếu dữ kiện bắt buộc. Tránh cấu hình production âm thầm quay về một tệp SQLite mới vì thiếu biến môi trường. Không chạy migration chỉ vì tên host trông quen; xác định môi trường, database và quyền truy cập trước khi ghi.

Các lệnh có vai trò khác nhau:

| Lệnh Django | Vai trò trong quy trình |
| --- | --- |
| `makemigrations` | Tạo migration từ thay đổi model, dùng trong phát triển |
| `makemigrations --check --dry-run` | Phát hiện thay đổi model chưa có migration trong CI mà không ghi tệp mới |
| `migrate --plan` | Xem những migration sẽ được áp dụng hoặc gỡ bỏ theo đích đã chọn |
| `migrate --noinput` | Áp dụng migration đã có, không chờ trả lời tương tác |
| `migrate --check` | Trả lỗi nếu cơ sở dữ liệu còn migration chưa áp dụng |
| `showmigrations` | Xem migration và trạng thái đã áp dụng |
| `sqlmigrate inventory 0001` | Xem SQL của migration chỉ định để hỗ trợ rà soát |

`--noinput` chỉ tắt câu hỏi tương tác, không biến migration thành thao tác an toàn hoặc tự giải quyết mọi dữ liệu thiếu. `sqlmigrate` cũng không thay thế việc đọc mã migration: thao tác Python và logic phụ thuộc dữ liệu không được đánh giá đầy đủ chỉ bằng danh sách SQL.

Với migration dữ liệu dùng `RunPython`, lấy model lịch sử từ `apps.get_model()` thay vì import model hiện tại của ứng dụng. Migration cũ phải tiếp tục chạy được khi model hiện tại đã thay đổi. Nếu có nhiều database, cân nhắc database alias của `schema_editor.connection.alias` và router; không mặc định mọi truy vấn đều thuộc `default`.

## Khởi tạo môi trường mới: có một đường đi có thể lặp lại

Khởi tạo ứng dụng và khởi tạo lược đồ là hai việc liên quan nhưng không đồng nhất. Với một môi trường mới, thực hiện theo thứ tự:

1. Cài đúng artifact và bộ phụ thuộc đã khóa.
2. Chuẩn bị cơ sở dữ liệu đích, tài khoản và kết nối theo quy trình hạ tầng.
3. Cấp cấu hình môi trường, kiểm tra kết nối và định danh đích mà không để lộ secret.
4. Chạy chuỗi migration từ cơ sở dữ liệu trống đến revision đích.
5. Nếu cần, chạy lệnh tạo dữ liệu tham chiếu đã thiết kế riêng.
6. Khởi động ứng dụng và kiểm tra chức năng tối thiểu.

Lệnh tạo dữ liệu tham chiếu phải có thể chạy lại mà không tạo bản ghi trùng, ví dụ dựa trên khóa duy nhất ổn định. Không đưa việc tạo tài khoản quản trị có mật khẩu cố định hoặc dữ liệu người dùng giả vào đường khởi tạo production. Dữ liệu phát triển cần một lệnh riêng, chỉ bật rõ ràng cho môi trường phát triển.

Không gọi `Base.metadata.create_all()` song song với Alembic để “chắc chắn có bảng”. `create_all()` không thực hiện lịch sử nâng cấp và có thể khiến lược đồ thật khác với thông tin revision. Tương tự, ứng dụng Django không nên tự tạo bảng bằng SQL ở thời điểm import model hoặc trong `AppConfig.ready()`.

Chạy lại lệnh apply khi đã ở revision đích thường không thực thi lại các migration đã được ghi nhận là hoàn thành. Điều đó không có nghĩa một migration bị ngắt giữa chừng luôn có thể chạy lại an toàn. Trạng thái sau lỗi phải được kiểm tra riêng.

## Tích hợp vào CI: kiểm tra cả đường mới và đường nâng cấp

CI không chỉ hỏi “model có import được không?”. Nó cần kiểm chứng ba điều:

- Lịch sử migration có trong artifact và có thể tạo lược đồ từ đầu.
- Thay đổi model đã có migration tương ứng.
- Dữ liệu và lược đồ của bản đang sử dụng có thể đi đến bản mới mà vẫn giữ các bất biến cần thiết.

### Kiểm tra với Alembic

Ví dụ trên cơ sở dữ liệu SQLite tạm thời mới của một CI job:

```sh
set -eu
export DATABASE_URL='sqlite:///./inventory-ci.sqlite3'
alembic -c alembic.ini upgrade head
alembic -c alembic.ini current
pytest
```

Trong ví dụ này cần cấu hình fixture của `pytest` dùng đúng cơ sở dữ liệu thử nghiệm mong muốn. Nếu fixture tự gọi `create_all()` thay vì dùng migration, test có thể xanh ngay cả khi artifact thiếu revision. Tách rõ kiểm thử đơn vị không cần database và kiểm thử tích hợp dùng lược đồ tạo bởi migration.

Nếu phiên bản Alembic dự án đã khóa hỗ trợ `alembic check`, có thể thêm lệnh đó sau khi database thử nghiệm đã được nâng lên head. Nó dùng cơ chế so sánh autogenerate để phát hiện các thao tác còn thiếu; những giới hạn của autogenerate vẫn tồn tại. Lệnh `current` chủ yếu cho thông tin quan sát, không nên coi việc nó trả mã thoát thành công là bằng chứng duy nhất rằng database đã ở head mong đợi.

### Kiểm tra với Django

Ví dụ với settings CI dùng cơ sở dữ liệu thử nghiệm riêng, không trỏ đến môi trường dùng chung:

```sh
set -eu
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py migrate --check
python manage.py test
```

Test runner tiêu chuẩn của Django tạo cơ sở dữ liệu test riêng và áp dụng migration cho nó. Vì vậy, bước `migrate` trước `test` còn có giá trị kiểm tra đường lệnh triển khai trên database CI được cấu hình, nhưng không có nghĩa test runner sử dụng chính database đó. Không vô hiệu hóa migration ở mọi bài kiểm thử rồi kết luận rằng đường nâng cấp đã được kiểm chứng.

### Đường nâng cấp cần dữ liệu có ý nghĩa

Ngoài đường “database trống → mới nhất”, tạo một bài kiểm tra riêng:

```text
Tạo database dùng một lần tại revision của bản phát hành trước
    → Nạp dữ liệu giả có trường hợp biên
    → Áp dụng migration của artifact mới
    → Kiểm tra hàng dữ liệu, ràng buộc và hành vi đọc/ghi quan trọng
```

Ví dụ, dữ liệu giả nên có tên dài nhất hợp lệ, giá trị cũ cần chuyển đổi, bản ghi chưa có trường mới và khóa ngoại đang được tham chiếu. Định nghĩa kỳ vọng cụ thể như số bản ghi không đổi, tổng giá trị không đổi hoặc mọi bản ghi có trường mới sau backfill. Không cần sao chép dữ liệu cá nhân thật để có một fixture tốt.

SQLite thuận tiện cho minh họa nhưng không đại diện đầy đủ cho PostgreSQL, MySQL hoặc engine production khác. Các thao tác về kiểu dữ liệu, khóa, transaction DDL và thời gian tạo chỉ mục cần được thử trên cùng loại và phiên bản tương thích với database đích trước phát hành.

## Đặt migration vào một release job duy nhất

Không để mỗi replica web hoặc mỗi worker nền tự chạy migration ở startup. Cơ sở dữ liệu có bảng ghi phiên bản không đồng nghĩa nhiều tiến trình có thể thay đổi lược đồ đồng thời một cách an toàn.

Chọn một cơ chế điều phối có tính độc quyền cho mỗi database đích: ví dụ hàng đợi phát hành tuần tự, release job có khóa triển khai theo môi trường hoặc cơ chế khóa được thiết kế và kiểm chứng riêng. Chỉ một job được quyền apply tại một thời điểm. `initContainer` trong từng pod không tự giải quyết vấn đề này, vì nhiều pod vẫn có thể cùng chạy init container.

Một script release cho Alembic, khi artifact được đặt tại `/app`:

```sh
#!/bin/sh
set -eu

: "${DATABASE_URL:?DATABASE_URL must be set for the release job}"

# Cơ chế điều phối bên ngoài đã giữ khóa triển khai cho database đích.
exec alembic -c /app/alembic.ini upgrade head
```

Với Django, script tương ứng là:

```sh
#!/bin/sh
set -eu

# Settings của môi trường release đã được cấp và phải kiểm tra cấu hình DB.
# Cơ chế điều phối bên ngoài đã giữ khóa triển khai cho database đích.
exec python /app/manage.py migrate --noinput
```

Các script này không tự cấp quyền độc quyền, không tự xác minh đúng database và không thay thế bước duyệt migration. `exec` giúp tiến trình migration nhận tín hiệu trực tiếp và trả mã thoát của nó cho hệ thống điều phối. Không thêm `|| true`, không bắt lỗi rồi vẫn cho phép rollout đi tiếp, và không chạy migration bằng background process.

Pipeline triển khai có thể biểu diễn độc lập với nhà cung cấp như sau:

```text
build_and_test
    ↓ artifact có mã định danh bất biến
acquire_environment_release_lock
    ↓
run_migration_job(artifact, database_target)
    ├─ thất bại → dừng rollout, giữ log, xử lý sự cố
    └─ thành công
           ↓
       deploy_web_and_workers(artifact)
           ↓
       smoke_test_and_observe
           ↓
       release_environment_lock
```

Không lấy mã migration từ nhánh Git đang tiếp tục thay đổi trong khi web dùng một image cũ. Cả web, worker và release job phải có mối liên hệ xác định với cùng bản phát hành. Trong dự án một head, `head` được xác định bởi artifact đã kiểm thử; với lịch sử nhiều nhánh có chủ đích, phải quy định rõ tập revision đích thay vì thay `head` bằng `heads` một cách tùy tiện.

Dùng tài khoản release với quyền thay đổi lược đồ cần thiết, tách khỏi tài khoản runtime chỉ cần quyền đọc/ghi nghiệp vụ nếu hạ tầng cho phép. Không để tiến trình web giữ quyền DDL lâu dài chỉ vì release job cần quyền đó.

## Khi phiên bản cũ và mới cùng chạy: dùng expand–migrate–contract

“Migration xong rồi mới rollout” chưa đủ nếu migration làm hỏng phiên bản cũ đang phục vụ. Trong một rolling deployment, tiến trình web cũ, worker cũ và job đã xếp hàng có thể tồn tại cùng mã mới.

Ví dụ muốn chuyển cột `name` của `item` sang `display_name`:

| Giai đoạn | Thay đổi lược đồ và dữ liệu | Yêu cầu với ứng dụng |
| --- | --- | --- |
| Expand | Thêm `display_name` cho phép rỗng, giữ `name` | Mã cũ tiếp tục chạy; mã chuyển tiếp đọc theo quy tắc dự phòng |
| Migrate | Backfill dữ liệu cũ theo lô, kiểm chứng kết quả | Mọi đường ghi còn hoạt động phải được tính đến để hai cột không lệch |
| Switch | Hoàn thành dữ liệu, chuyển đọc sang trường mới | Loại bỏ mã và worker cũ, xử lý job cũ hoặc bảo đảm tương thích |
| Contract | Áp dụng ràng buộc mới và xóa `name` khi đủ điều kiện | Không còn phiên bản hay công việc nào phụ thuộc cột cũ |

Không nhất thiết thực hiện tất cả trong cùng một lần phát hành. Nếu ứng dụng cũ vẫn ghi `name` trong khi backfill đang chạy, chỉ chạy một lần `UPDATE` rồi chuyển đọc ngay có thể bỏ sót những ghi mới. Cần xác định cách đồng bộ trong giai đoạn chuyển tiếp và thời điểm kiểm tra hội tụ.

Một backfill lớn thường phù hợp với lệnh tác vụ riêng có checkpoint, giới hạn kích thước lô, số liệu tiến độ và khả năng chạy lại an toàn. Migration lược đồ vẫn là phần có thứ tự của lịch sử; release gate của bước contract phải kiểm tra backfill đã hoàn tất. Không giấu một tác vụ hàng giờ trong bước khởi động của mỗi web process.

Readiness của ứng dụng có thể kiểm tra kết nối và những điều kiện lược đồ tối thiểu mà phiên bản đó cần, nhưng không tự sửa database. Đừng mặc định yêu cầu mọi phiên bản cũ phải thấy đúng head mới nhất: trong giai đoạn expand, một database mới hơn vẫn có thể tương thích với mã cũ. Quy tắc kiểm tra phải khớp chiến lược tương thích đã chọn.

## Transaction không xóa hết rủi ro của migration

`context.begin_transaction()` của Alembic hoặc tính atomic của migration Django không phải lời hứa rằng mọi DDL trên mọi engine đều có thể rollback. Khả năng giao dịch của DDL phụ thuộc database và từng thao tác. Một số thao tác cần chế độ transaction đặc biệt hoặc không được chạy bên trong transaction thông thường.

Phân biệt ít nhất ba rủi ro:

- **Lỗi chức năng:** thao tác không thực hiện được vì dữ liệu vi phạm ràng buộc hoặc thiếu quyền.
- **Lỗi vận hành:** thao tác hợp lệ nhưng đợi khóa, chặn truy vấn hoặc làm cạn tài nguyên.
- **Lỗi tương thích:** migration chạy thành công nhưng ứng dụng đang chạy không còn đọc/ghi được.

Duyệt kế hoạch khóa, kích thước bảng, khoảng bảo trì cần thiết và giới hạn chờ theo engine đích. Đặt thời gian chờ của release job dựa trên đo đạc, không chỉ tăng vô hạn khi job bị treo. Nếu job bị hủy hoặc mất kết nối, không suy ra database chắc chắn chưa thay đổi.

Các thao tác không thể gói an toàn trong transaction mặc định cần một thiết kế riêng và kiểm thử lỗi giữa chừng. Không tắt atomic cho cả lịch sử migration chỉ để vượt một lỗi của một thao tác cụ thể.

## Khi release job thất bại

Trước hết chặn bước triển khai phụ thuộc vào migration. Thu thập mã bản phát hành, định danh revision, thời điểm, mã thoát và lỗi đã loại bỏ thông tin nhạy cảm. Kiểm tra có tiến trình migration khác đang chạy không trước khi thử lại.

Sau đó phân loại trạng thái thực:

1. **Chưa thay đổi gì:** ví dụ cấu hình kết nối sai và chưa mở được database. Sửa cấu hình, xác minh đích rồi chạy lại artifact đúng.
2. **Đã rollback toàn bộ thao tác được bảo vệ:** kiểm tra thực tế với engine và migration liên quan, không chỉ dựa vào thông báo từ client.
3. **Đã thay đổi một phần:** đối chiếu lược đồ thật, dữ liệu và bảng phiên bản; lập phương án phục hồi hoặc sửa tiến theo quy trình được duyệt.

Không xóa dòng trong `alembic_version` hoặc `django_migrations` chỉ để buộc chạy lại. Không dùng Alembic `stamp` hoặc Django `--fake` để che việc lược đồ thật chưa đúng. Những công cụ này chỉ phù hợp với thủ tục hiệu chỉnh đã xác minh trạng thái tương ứng.

Phân biệt rollback ứng dụng và rollback dữ liệu:

- Quay lại image cũ chỉ an toàn nếu lược đồ mới còn tương thích với image đó.
- `alembic downgrade` hoặc `manage.py migrate <app> <migration>` có thể xóa dữ liệu hoặc kéo theo thay đổi migration phụ thuộc. Có hàm đảo chiều không có nghĩa dữ liệu đã mất sẽ tự quay lại.
- Sửa tiến bằng migration mới thường dễ kiểm soát hơn với hệ thống đang có người dùng, nhưng vẫn cần kế hoạch và kiểm chứng.
- Khôi phục từ bản sao lưu là một thủ tục riêng, có thời gian gián đoạn và nguy cơ mất những ghi phát sinh sau thời điểm sao lưu. Cần thử khôi phục trước, không chỉ xác nhận “đã có backup”.

Với thay đổi phá hủy dữ liệu, quyết định điểm khôi phục và điều kiện dừng trước khi chạy. Không biến một lỗi deploy thành chuỗi lệnh thử trực tiếp trên production.

## Quan sát kết quả và phân định trách nhiệm

Một release job thành công cần có bằng chứng rõ hơn dòng log “done”:

- Mã định danh artifact và môi trường/database đích dưới dạng không lộ thông tin xác thực.
- Revision hoặc tập migration trước và sau khi áp dụng.
- Thời lượng, mã thoát, trạng thái job và lỗi nếu có.
- Kết quả smoke test của luồng đọc/ghi quan trọng sau rollout.
- Tiến độ và kết quả kiểm tra bất biến nếu có backfill riêng.

Kiểm tra revision giúp phát hiện lệch lịch sử nhưng không chứng minh toàn bộ lược đồ chưa từng bị sửa tay. Quyền hạn chế, review migration và kiểm tra schema drift bổ sung cho nhau. Với nhiều database hoặc nhiều tenant, ghi nhận tiến độ theo từng đích; một đích thành công không đại diện cho tất cả, và không có transaction chung mặc định bao phủ toàn bộ quá trình.

Thống nhất trách nhiệm trước phát hành: người viết migration giải thích tác động dữ liệu, CI kiểm chứng đường chạy, bộ điều phối bảo đảm độc quyền, và người vận hành có điều kiện dừng cùng phương án phục hồi. Không giao toàn bộ trách nhiệm này cho entrypoint của container.

## Sản phẩm mẫu: release gate Alembic trên hai database cục bộ

### Bối cảnh, đầu vào và cách chạy

Một bản phát hành của `inventory` thêm cột `description` cho phép rỗng. Database A đang ở revision `001`, có ba mặt hàng giả `(1, 'But')`, `(2, 'Vo')`, `(3, 'Thuoc')`; database B chưa tồn tại. Đầu ra cần có là cả hai database ở revision `002`, A giữ đủ dữ liệu cũ, B đọc/ghi được trường mới, và một lượt thiếu cấu hình không tạo dấu hiệu rollout.

Ví dụ sau là **bộ mô phỏng release cục bộ**, không triển khai máy chủ thật. Dùng một virtual environment thực hành đã cài SQLAlchemy và Alembic theo bộ phiên bản khóa của dự án. Lưu toàn bộ khối dưới thành `demo_release.sh`, chạy `sh demo_release.sh` từ shell POSIX có lệnh `mktemp`. Script tự tạo thư mục mới dưới thư mục tạm, chỉ dùng SQLite và dữ liệu giả; không nhận URL database bên ngoài. Phần tạo bộ khung và viết revision mô phỏng công việc phát triển, còn hàm `release_local` chỉ áp dụng revision đã có.

```sh
#!/bin/sh
set -eu

DEMO_DIR=$(mktemp -d "${TMPDIR:-/tmp}/inventory-migration.XXXXXX")
export DEMO_DIR
cd "$DEMO_DIR"

# Chuẩn bị artifact thực hành một lần, không phải bước release.
alembic init migrations >/dev/null
cat > migrations/env.py <<'PY'
import os

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

engine = create_engine(os.environ["DATABASE_URL"], poolclass=NullPool)
try:
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()
finally:
    engine.dispose()
PY

cat > migrations/versions/001_create_item.py <<'PY'
from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "item",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
    )


def downgrade():
    op.drop_table("item")
PY

cat > migrations/versions/002_add_description.py <<'PY'
from alembic import op
import sqlalchemy as sa

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("item", sa.Column("description", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("item", "description")
PY

# Dựng trạng thái bản cũ chỉ cho database A.
export DATABASE_URL="sqlite:///$DEMO_DIR/a.sqlite3"
alembic -c alembic.ini upgrade 001
python - <<'PY'
import os
import sqlite3
from pathlib import Path

with sqlite3.connect(Path(os.environ["DEMO_DIR"]) / "a.sqlite3") as db:
    db.executemany(
        "INSERT INTO item (id, name) VALUES (?, ?)",
        [(1, "But"), (2, "Vo"), (3, "Thuoc")],
    )
PY

release_local() {
    if [ -z "${DATABASE_URL:-}" ]; then
        printf '%s\n' 'BLOCKED: DATABASE_URL is required' >&2
        return 2
    fi
    # Một shell tuần tự sở hữu demo; không chạy nhiều bản đồng thời.
    # Hệ thống thật phải có khóa bên ngoài theo database đích.
    if alembic -c alembic.ini upgrade head; then
        printf '%s\n' 'rollout-local' >> "$DEMO_DIR/rollout.log"
    else
        result=$?
        printf 'BLOCKED: migration exit=%s\n' "$result" >&2
        return "$result"
    fi
}

# Hai đường đi dùng chính cùng bộ revision vừa chuẩn bị.
release_local
export DATABASE_URL="sqlite:///$DEMO_DIR/b.sqlite3"
release_local
# Apply lại không chạy lại revision đã hoàn tất.
release_local

# Nhánh ngoại lệ: thiếu cấu hình phải thất bại trước rollout.
before=$(wc -l < "$DEMO_DIR/rollout.log")
if (unset DATABASE_URL; release_local); then
    printf '%s\n' 'ERROR: missing configuration was accepted' >&2
    exit 1
fi
after=$(wc -l < "$DEMO_DIR/rollout.log")
test "$before" -eq "$after"

python - <<'PY'
import os
import sqlite3
from pathlib import Path

root = Path(os.environ["DEMO_DIR"])
for filename in ("a.sqlite3", "b.sqlite3"):
    with sqlite3.connect(root / filename) as db:
        revision = db.execute("SELECT version_num FROM alembic_version").fetchone()
        assert revision == ("002",), (filename, revision)
        columns = {row[1]: row for row in db.execute("PRAGMA table_info(item)")}
        assert columns["description"][3] == 0  # Cột cho phép NULL.
        if filename == "a.sqlite3":
            rows = db.execute(
                "SELECT id, name, description FROM item ORDER BY id"
            ).fetchall()
            assert rows == [(1, "But", None), (2, "Vo", None), (3, "Thuoc", None)]
        else:
            db.execute(
                "INSERT INTO item (id, name, description) VALUES (?, ?, ?)",
                (10, "Hop", "du lieu gia"),
            )
            assert db.execute(
                "SELECT description FROM item WHERE id = 10"
            ).fetchone() == ("du lieu gia",)
            db.rollback()  # Smoke test không để lại mặt hàng mới.
        print(f"{filename}: revision=002, checks=PASS")
print("missing-config: rollout-blocked=PASS")
PY

printf 'Inspect local files at: %s\n' "$DEMO_DIR"
```

Log Alembic và tên thư mục tạm có thể khác, nhưng các dòng kiểm chứng cuối phải có:

```text
a.sqlite3: revision=002, checks=PASS
b.sqlite3: revision=002, checks=PASS
missing-config: rollout-blocked=PASS
```

### Phân tích thiết kế và giới hạn

1. **Cùng artifact, hai điểm xuất phát:** A chạy `001 → 002`, B chạy từ trống đến `002`; không sinh revision trong `release_local`. Trong CI thật, đóng gói các tệp này trước rồi kiểm thử chính artifact đóng gói, thay vì viết tệp trực tiếp như demo.
2. **Thêm cột nullable là bước expand:** Ba hàng cũ có `description = NULL`, vẫn giữ `name`; phiên bản cũ có thể tiếp tục dùng các câu lệnh đọc/ghi cũ phù hợp. Chưa được đặt `NOT NULL` hoặc xóa `name` khi chưa có backfill và kiểm tra tương thích.
3. **Giữ mã thoát và chặn rollout:** Thiếu URL trả mã `2`; Alembic lỗi thì trả đúng mã của Alembic. Chỉ nhánh thành công ghi `rollout.log`; marker này không phải bằng chứng ứng dụng thật đã khỏe.
4. **Kiểm tra trạng thái thay vì chỉ đọc log:** Truy vấn revision, cột nullable và dữ liệu cụ thể giúp phát hiện mất hàng hoặc thiếu lược đồ. Kiểm tra này không thay cho thử khóa, DDL và hiệu năng trên engine đích.

Nhánh thiếu cấu hình là ngoại lệ có chủ đích và không được làm tăng số dòng marker. Nếu một migration thật lỗi sau khi đã thay đổi một phần, không coi đó là cùng trường hợp: dừng rollout và đối chiếu trạng thái thực như phần xử lý sự cố ở trên. `env.py` tối giản trong demo chỉ phục vụ apply online, không hỗ trợ autogenerate hay xuất SQL offline; dùng cấu hình có metadata ở nhánh Alembic đầu bài cho các chức năng đó. Không chạy `downgrade()` trong demo: việc xóa bảng hoặc cột ở hàm đảo chiều vẫn có thể làm mất dữ liệu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chạy `makemigrations` hoặc `revision --autogenerate` trong release job | Sinh mã không qua duyệt, có thể tạo lịch sử khác nhau giữa các lần phát hành | Tạo và commit revision trong phát triển; release chỉ chạy `migrate --noinput` hoặc `upgrade` đến đích đã duyệt từ artifact cố định |
| Mỗi replica tự apply khi startup | Bảng ghi revision không phải cơ chế độc quyền; nhiều tiến trình có thể tranh chấp DDL | Chuyển apply ra một release job, khóa theo database đích và chỉ rollout sau job thành công |
| Dùng `upgrade head \|\| true` rồi triển khai | Mã thoát lỗi bị nuốt, mã mới có thể truy cập cột chưa tồn tại | Dùng nhánh `if` giữ nguyên mã lỗi và kết thúc pipeline; không tạo marker rollout khi apply thất bại |
| Thiếu cấu hình lại tạo SQLite ở thư mục làm việc | Giá trị mặc định hoặc đường dẫn tương đối che việc đang trỏ sai đích | Bắt buộc cấu hình đích, dùng đường dẫn tuyệt đối cho fixture, kiểm tra định danh database trước apply mà không log secret |
| Dùng `stamp head` hoặc `--fake` để làm hết báo lỗi | Chỉ đổi lịch sử ghi nhận, không bảo đảm bảng và dữ liệu đã thay đổi | Đối chiếu lược đồ, dữ liệu và revision; chỉ hiệu chỉnh lịch sử theo thủ tục đã duyệt khi chúng thật sự tương ứng |
| CI chỉ chạy trên DB trống hoặc fixture gọi `create_all()` | Bỏ qua đường nâng cấp dữ liệu cũ, test có thể xanh dù thiếu migration | Thêm fixture ở revision trước với dữ liệu biên rồi nâng cấp bằng artifact mới; giữ cả test tạo mới |
| Đổi tên hoặc xóa cột ngay trước rolling deployment | Migration chạy được nhưng mã cũ và job cũ còn phụ thuộc cột đó | Tách expand, đồng bộ/backfill, switch và contract; chỉ contract sau khi xác nhận mọi bên đã hết phụ thuộc |
| Chạy lại ngay sau timeout vì cho rằng transaction đã rollback | Engine hoặc thao tác có thể đã thay đổi một phần, chạy lại có thể xung đột hoặc mất dữ liệu | Kiểm tra tiến trình còn chạy, trạng thái lược đồ, dữ liệu và lịch sử; chọn sửa tiến hoặc khôi phục có kiểm chứng trước khi thử lại |

## Bài thực hành

### Bài 1. Phân loại lệnh trong pipeline

Đầu vào là dự án chọn đúng một công cụ migration, đã có artifact được CI kiểm thử. Một bản nháp pipeline định chạy lần lượt `alembic init migrations`, `alembic revision --autogenerate`, `alembic upgrade head` khi phát hành; nhánh Django tương tự có `makemigrations`, `migrate --plan`, `migrate --noinput`. Đầu ra: bảng phân loại cả sáu lệnh vào khởi tạo công cụ, phát triển hoặc phát hành; chỉ rõ lệnh nào tạo tệp mã nguồn và viết lại chuỗi release cho từng nhánh. Nêu thêm một kiểm tra CI phát hiện model chưa có migration.

### Bài 2. Chặn rollout khi migration lỗi

Đầu vào là hàm mô phỏng `migration_step() { return 7; }`, hàm `deploy_web() { printf 'ROLLOUT\n'; }` và script sai `migration_step || true; deploy_web`. Không nối database. Đầu ra: sửa script để khi migration trả `7`, script cũng trả `7` và không in `ROLLOUT`; khi thay migration bằng hàm trả `0`, chỉ in đúng một lần. Giải thích vì sao `--noinput` không thay thế việc kiểm soát mã thoát.

### Bài 3. Thiết kế gate cho đổi tên cột

Đầu vào là fixture giả 500 mặt hàng chỉ có `name`. Bản V1 vẫn ghi `name`; bản V2 muốn đọc `display_name`; worker V1 có thể xử lý job cũ sau khi web V2 đã rollout. Đầu ra: bảng expand, migrate, switch, contract, nêu cột tồn tại, hành vi đọc/ghi, điều kiện qua gate cho từng bước. Phải giải quyết trường hợp V1 ghi sau khi một lô backfill đã hoàn thành; không giả định một lệnh `UPDATE` duy nhất đủ chứng minh hội tụ. Chỉ lập thiết kế, không tác động dịch vụ thật.

### Bài 4. Tạo mới và nâng cấp cùng một artifact

Chọn **một** nhánh Alembic hoặc Django. Dùng ứng dụng quản lý `Item` với dữ liệu hoàn toàn giả và database cục bộ có thể xóa bỏ. Mục tiêu là chứng minh quy trình, không phải nối vào cơ sở dữ liệu thật.

#### Yêu cầu

1. Tạo migration ban đầu cho bảng có `id` và `name`. Commit model cùng migration vào lịch sử dự án thực hành.
2. Áp dụng vào database A trống và thêm ba bản ghi giả có tên khác nhau.
3. Tạo một thay đổi expand bổ sung trường `description` cho phép rỗng; sinh và duyệt migration trong phát triển.
4. Dùng artifact mới để tạo database B từ trống và nâng database A từ revision trước. Hai đích phải được cấu hình tách biệt, không dùng lại một đường dẫn SQLite do nhầm thư mục làm việc.
5. Viết hoặc mô tả release job chỉ apply migration đã có, giữ mã thoát lỗi và không tự tạo revision. Nêu nơi cơ chế độc quyền được thực thi.
6. Cố ý cấu hình thiếu thông tin kết nối trong một lượt chạy thử cục bộ. Chứng minh rollout giả lập không được chạy sau lỗi; không dùng database thật để mô phỏng lỗi.
7. Ghi lại phiên bản trước/sau và xác minh ba bản ghi của database A còn nguyên, trường mới đọc/ghi được, tên cũ không đổi.

#### Tự đối chiếu

Một kết quả đạt yêu cầu có các dấu hiệu sau:

- Database A và B đến cùng revision đích bằng hai đường khác nhau; dữ liệu giả có sẵn ở A không bị mất.
- Chạy apply lần nữa khi đã ở đích không tạo revision hoặc dữ liệu tham chiếu trùng.
- Artifact có đủ cấu hình và tệp migration; không cần lấy thêm mã chưa kiểm thử khi phát hành.
- Thiếu cấu hình bắt buộc làm job thất bại rõ ràng, không âm thầm tạo một database mới và không tiếp tục rollout.
- Việc áp dụng migration nằm ngoài startup của từng web process và worker.
- Người thực hiện giải thích được vì sao thêm trường cho phép rỗng phù hợp với giai đoạn expand, và vì sao việc xóa cột cũ cần một điều kiện phát hành riêng.

Điểm quan trọng nhất không phải chọn Alembic hay Django. Đó là giữ migration như một phần mã nguồn có lịch sử, áp dụng đúng artifact vào đúng database bằng một tiến trình được điều phối, và thiết kế thay đổi dữ liệu tương thích với cách ứng dụng thật được triển khai.

## Câu hỏi tự kiểm tra

1. Vì sao `stamp head` không tương đương với `upgrade head`, dù cả hai có thể khiến thông tin revision hiển thị giống nhau?
2. `migrate --noinput` có bảo đảm migration không gây mất dữ liệu hoặc không chờ khóa không? Vì sao?
3. Vì sao CI cần cả đường database trống và đường nâng cấp từ bản trước có dữ liệu, thay vì chỉ một trong hai?
4. Nếu client mất kết nối giữa lúc DDL chạy, có thể kết luận toàn bộ migration đã rollback không? Cần kiểm tra gì trước khi thử lại?
5. Vì sao dùng `initContainer` ở mỗi pod chưa đủ bảo đảm chỉ một tiến trình migration thay đổi database?
6. Readiness của bản ứng dụng cũ có nên luôn đòi database đúng head mới nhất không? Liên hệ với giai đoạn expand.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Lệnh | Giai đoạn đúng | Tạo tệp mã nguồn migration? |
| --- | --- | --- |
| `alembic init migrations` | Khởi tạo công cụ một lần ở môi trường phát triển | Có, tạo bộ khung và cấu hình |
| `alembic revision --autogenerate` | Phát triển, sau đó review và commit | Có, tạo revision đề xuất |
| `alembic upgrade head` | Apply trong bootstrap hoặc release được kiểm soát | Không tạo revision mới |
| `python manage.py makemigrations` | Phát triển, sau đó review và commit | Có |
| `python manage.py migrate --plan` | Xem trước kế hoạch của database đích | Không |
| `python manage.py migrate --noinput` | Apply trong bootstrap hoặc release được kiểm soát | Không tạo migration mới |

Release Alembic: xác minh artifact và đích, giữ khóa, chạy `upgrade head`, kiểm tra kết quả rồi mới rollout. Release Django: xác minh artifact và đích, giữ khóa, xem `migrate --plan`, chạy `migrate --noinput`, kiểm tra rồi rollout. Không đưa lệnh sinh mã vào release vì migration phải được duyệt cùng model trước khi đóng gói. Trong CI, Django dùng `makemigrations --check --dry-run`; Alembic có thể dùng `alembic check` nếu phiên bản khóa hỗ trợ, sau khi database thử nghiệm đã ở head, đồng thời vẫn review giới hạn autogenerate.

### Bài 2

Một script cục bộ đáp ứng trường hợp thất bại:

```sh
#!/bin/sh
set -eu
migration_step() { return 7; }
deploy_web() { printf 'ROLLOUT\n'; }

if migration_step; then
    deploy_web
else
    result=$?
    printf 'Migration failed: %s\n' "$result" >&2
    exit "$result"
fi
```

Với hàm trả `7`, stdout không có marker và mã thoát bằng `7`; thông báo lỗi đi vào stderr. Đổi riêng `return 7` thành `return 0` thì stdout có một dòng `ROLLOUT` và script thoát `0`. Bắt mã lỗi ngay trong nhánh `else` tránh để lệnh ghi log ghi đè `$?`. `--noinput` chỉ tắt tương tác của Django, không quyết định việc shell có tiếp tục sau lỗi hay không.

### Bài 3

| Bước | Lược đồ và hành vi | Gate để đi tiếp |
| --- | --- | --- |
| Expand | Giữ `name`, thêm `display_name` nullable; mã chuyển tiếp đọc trường mới nếu có, nếu không thì đọc `name` | V1 vẫn đọc/ghi được; kiểm thử tương thích với lược đồ mở rộng |
| Migrate | Backfill theo lô có checkpoint; bao quát mọi đường ghi, gồm cả worker | Có chiến lược đồng bộ được kiểm thử; chưa tuyên bố hoàn tất khi còn người ghi không được bao quát |
| Switch | Loại hết web/worker V1, xử lý hoặc chuyển đổi job cũ; thực hiện lượt đối chiếu/bổ sung cuối rồi chuyển đọc sang trường mới | Mọi người ghi đang hoạt động giữ quy tắc đồng bộ, kiểm tra đủ 500 bản ghi gốc cùng các ghi mới phát sinh, không còn lệch theo bất biến đã chọn |
| Contract | Áp ràng buộc phù hợp rồi mới bỏ `name` trong bản phát hành riêng | Không còn mã, job hoặc kế hoạch rollback phụ thuộc cột cũ; đã kiểm thử phục hồi |

Nếu không có cơ chế đồng bộ bao quát V1, giữ đọc `name` trong thời gian V1 còn ghi, chờ V1 rút hết và xử lý hết job cũ, rồi mới đối chiếu/backfill hội tụ trước switch. V2 không được tự coi trường mới là nguồn duy nhất khi trường đó còn có thể cũ. Một lô đã xử lý hàng số 12 không ngăn V1 sửa `name` của hàng 12 sau đó, nên checkpoint đơn thuần chưa bảo đảm dữ liệu hai cột bằng nhau.

### Bài 4

Một kết quả hợp lệ cần có bằng chứng theo cả bảy yêu cầu:

1. Model ban đầu và revision tạo `id`, `name` cùng nằm trong mã nguồn; ghi rõ revision gốc. Alembic dùng `revision --autogenerate` rồi review; Django dùng `makemigrations inventory` rồi review, không sinh lại trong release.
2. Database A được cấu hình bằng đường dẫn riêng, apply revision ban đầu rồi nạp đúng ba bản ghi giả. Lưu tập `(id, name)` đã sắp theo `id` để so sau nâng cấp, không chỉ lưu tổng số hàng.
3. Commit model thêm `description` nullable cùng migration expand; review không có thao tác drop/rename ngoài yêu cầu. Nullable cho phép hàng cũ tồn tại hợp lệ mà chưa cần dữ liệu mới.
4. Đóng gói artifact mới chứa đủ revision; apply vào B trống và A cũ. Đối chiếu revision đích và cấu trúc cột ở cả hai, không yêu cầu A và B có cùng dữ liệu nghiệp vụ vì chỉ A được nạp ba bản ghi trước đó.
5. Release job chỉ dùng lệnh apply, trả mã lỗi cho bộ điều phối. Bản ghi thiết kế chỉ rõ khóa ở pipeline/điều phối nào và khóa gắn với database đích; chạy tuần tự trong một shell thực hành không chứng minh hệ thống nhiều replica đã có khóa.
6. Khi thiếu cấu hình bắt buộc, job phải trả lỗi và không sinh marker rollout hoặc tạo database mặc định. Với Django, settings thực hành phải chủ động kiểm tra thiếu cấu hình; bản thân `--noinput` không làm việc này.
7. So sánh lại tập `(id, name)` của A phải khớp hoàn toàn ba hàng cũ; đọc cột mới được `NULL`, ghi và đọc lại giá trị thử của `description` thành công. Apply lại không sinh revision và không nhân đôi dữ liệu tham chiếu. Chưa được bỏ cột cũ cho đến khi điều kiện contract được chứng minh.

Những bằng chứng này giữ nguyên các tiêu chí tự đối chiếu của đề: hai đường đi cùng đích, dữ liệu cũ không đổi, artifact đủ tệp, lỗi chặn rollout, migration không nằm ở startup và người làm giải thích được tương thích expand/contract.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. `stamp` chỉ ghi phiên bản, còn `upgrade` chạy thao tác migration còn thiếu. Cùng revision hiển thị không chứng minh cùng lược đồ; dùng stamp sai có thể che bảng hoặc cột còn thiếu.
2. Không. Tắt câu hỏi tương tác không đổi nội dung DDL, dữ liệu đầu vào, khóa hoặc quyền truy cập. Vẫn phải review, thử nghiệm và theo dõi lỗi/giới hạn chờ.
3. Đường trống kiểm tra lịch sử đủ để dựng lược đồ; đường nâng cấp kiểm tra dữ liệu và giả định của trạng thái cũ. Ví dụ thêm ràng buộc có thể chạy trên DB trống nhưng thất bại khi gặp giá trị cũ không hợp lệ.
4. Không, vì khả năng rollback tùy engine và thao tác, còn mất kết nối không cho biết chắc trạng thái server. Kiểm tra job/tiến trình còn chạy, lược đồ thực, dữ liệu và bảng phiên bản trước khi quyết định chạy lại hay phục hồi.
5. Mỗi pod có init container riêng nên nhiều pod vẫn có thể cùng apply. Cần cơ chế độc quyền theo database đích, không chỉ thứ tự khởi động bên trong từng pod.
6. Không nhất thiết. Trong expand, lược đồ mới hơn vẫn có thể đáp ứng bản cũ; readiness nên kiểm tra những điều kiện tối thiểu mà bản đó cần theo hợp đồng tương thích, không tự sửa schema và không đánh đồng khác head với hỏng ứng dụng.

</details>

## Checklist trước khi xuất bản

- [ ] Artifact chứa đủ cấu hình, revision và phụ thuộc; mã định danh của nó khớp bản đã qua CI.
- [ ] Không có lệnh sinh migration hoặc `create_all()` trong đường release/startup của web và worker.
- [ ] Đã xác minh môi trường và database đích; thiếu cấu hình bắt buộc làm job dừng thay vì dùng DB mặc định.
- [ ] Đã xác định revision/tập migration trước và sau; mọi nhánh lịch sử đều có đích không mơ hồ.
- [ ] CI tạo thành công DB trống và nâng DB ở revision trước với fixture dữ liệu biên, không dùng dữ liệu cá nhân thật.
- [ ] Có bằng chứng hàng dữ liệu và bất biến cần giữ vẫn đúng sau nâng cấp, không chỉ log lệnh thành công.
- [ ] Chỉ một release job có quyền apply trên một database tại một thời điểm; cơ chế khóa được chỉ rõ.
- [ ] Lỗi migration trả mã khác `0` và chặn rollout; đã thử nhánh thiếu cấu hình trên fixture cục bộ.
- [ ] Web, worker và job cũ còn hoạt động đã được kiểm tra tương thích; điều kiện contract được ghi rõ.
- [ ] Đã rà soát tác động khóa, DDL transaction và giới hạn chờ trên loại database đích trước phát hành thật.
- [ ] Có kế hoạch xử lý thay đổi một phần và điểm khôi phục đã kiểm chứng; không dùng stamp/fake để che sai lệch.
- [ ] Log không lộ URL xác thực; có revision, thời lượng, mã thoát và smoke test sau rollout, quyền DDL tách khỏi runtime khi có thể.

## Tài liệu tham khảo

- [Alembic Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html): Tra cách tạo môi trường migration, revision, `upgrade`, lịch sử và phiên bản hiện tại.
- [Alembic Auto Generating Migrations](https://alembic.sqlalchemy.org/en/latest/autogenerate.html): Tra cách nối metadata, giới hạn autogenerate và vai trò của `alembic check` trong CI.
- [Django Migrations](https://docs.djangoproject.com/en/stable/topics/migrations/): Tra quan hệ model–migration, dữ liệu lịch sử, transaction và migration dữ liệu.
- [Django django-admin and manage.py](https://docs.djangoproject.com/en/stable/ref/django-admin/): Tra tùy chọn của `makemigrations`, `migrate`, `showmigrations` và `sqlmigrate`; chọn phiên bản tài liệu khớp phiên bản dự án đã khóa.
