# Bàn giao artifact cài sạch, dữ liệu mẫu, kịch bản nâng cấp và hướng dẫn phục hồi dữ liệu cá nhân

> **Trọng tâm bài học:** thiết kế bộ bàn giao cho CLI SQLite gồm wheel cài độc lập, fixture có đầu ra đối chiếu, đường nâng schema và đường phục hồi rõ ràng. **Nguyên tắc cốt lõi:** tách mã ứng dụng khỏi dữ liệu, giữ nguồn và snapshot riêng, chỉ chuyển sang candidate sau khi đối chiếu cả cấu trúc lẫn nội dung; không coi lệnh thành công là đủ bằng chứng nghiệm thu.

## Mục tiêu học tập

- Phân loại artifact phát hành, fixture và dữ liệu vận hành để loại đúng những tệp không được phân phối.
- Soạn kịch bản cài wheel vào virtual environment mới, ngoài checkout, kèm tiêu chí nhận diện đúng phiên bản.
- Đối chiếu ID, tiêu đề, trạng thái và thời điểm tạo của ba hàng fixture trước và sau migration schema 1 lên 2.
- Thiết kế điểm dừng cho migration lỗi, đích phục hồi đã tồn tại và schema không được hỗ trợ.
- Lập phiếu bàn giao phân biệt kết quả mong đợi với bằng chứng thực thi và phân biệt quay lại trước với sau khi có ghi mới.

Một dự án CLI SQLite chỉ thật sự có thể bàn giao khi người nhận không cần thư mục làm việc của tác giả vẫn cài được, nhận biết đúng phiên bản, thử được dữ liệu mẫu và biết đường quay lại khi nâng cấp không thành công. Với ứng dụng Python lưu công việc cá nhân, “chạy được lệnh `list`” chưa chứng minh dữ liệu sẽ được giữ nguyên sau lần phát hành tiếp theo.

Bài học dùng **TaskBox Demo**, một CLI quản lý việc cần làm hoàn toàn giả định. Đây là tình huống thuộc phạm vi phát triển và phát hành ứng dụng Python: gói phân phối, môi trường phụ thuộc, lưu trữ SQLite và tài liệu vận hành cho người nhận. Không cần bổ sung máy chủ web, API hay dịch vụ nền vào một công cụ cục bộ chỉ để làm gói bàn giao phức tạp hơn.

> **Phạm vi minh họa:** tên phần mềm, phiên bản, đường dẫn, lịch sử phát hành và bản ghi trong bài đều là giả lập. Các lệnh, SQL, kết quả và biên bản là ví dụ tĩnh hoặc tiêu chí mong đợi, không phải bằng chứng đã thực thi. Bài không cung cấp wheel thật, không cài đặt, build, chạy kiểm thử, mở cơ sở dữ liệu hoặc thao tác trên dữ liệu thật. Chỉ áp dụng quy trình phục hồi cho dữ liệu thuộc quyền quản lý của chủ ứng dụng. Không dùng dữ liệu cá nhân thật làm fixture hoặc gửi chúng kèm gói phát hành.

## 1. Xác lập hợp đồng bàn giao trước khi đóng gói

Sau bài học, người học cần giải thích được sự khác nhau giữa bốn việc:

- **Cài ứng dụng:** đưa mã chương trình và phụ thuộc vào một môi trường Python.
- **Khởi tạo dữ liệu:** tạo một cơ sở dữ liệu mới, không thay thế cơ sở dữ liệu đã có.
- **Nâng cấp schema:** biến đổi cấu trúc dữ liệu đã tồn tại theo một đường chuyển phiên bản có kiểm soát.
- **Phục hồi:** tạo lại một bản sử dụng được từ bản sao lưu đã xác minh, rồi quyết định có chuyển ứng dụng sang bản đó hay không.

Gỡ hoặc đổi phiên bản package không đồng nghĩa với phục hồi dữ liệu. Tương tự, bản sao mã nguồn không phải bản sao lưu công việc người dùng.

### Hợp đồng giả định của TaskBox Demo

| Thuộc tính | Quy ước trong bài |
|---|---|
| Distribution / import package | `taskbox-demo` / `taskbox_demo` |
| Lệnh được cài | `taskbox-demo` |
| Bản cũ / bản mới | `0.3.0` / `0.4.0` |
| Python của ca nghiệm thu mẫu | CPython 3.12.x có `venv`, `pip` và module `sqlite3` |
| Phụ thuộc chạy | Chỉ thư viện chuẩn; không có dependency PyPI lúc chạy |
| Phạm vi dữ liệu | Một tệp SQLite chính cho mỗi hồ sơ, không dùng `ATTACH` |
| Thư mục thực hành giả lập | `/demo-ban-giao/taskbox/`, tương đương `C:\DemoBanGiao\TaskBox\` |
| Chọn cơ sở dữ liệu | Chỉ rõ `--db`, hoặc `--from`/`--output` cho lệnh tạo bản sao; không suy đường dẫn mặc định |
| Khởi tạo / phục hồi | Từ chối nếu đích đã tồn tại; không có cờ ghi đè ngầm |

Bản phát hành thật phải ghi phiên bản Python, hệ điều hành, kiến trúc và phiên bản SQLite đã được xác minh. Nhãn wheel `py3-none-any` không tự chứng minh mọi phiên bản Python hoặc mọi hệ điều hành đều được hỗ trợ. Phiên bản SQLite do Python liên kết có thể khác phiên bản của chương trình dòng lệnh `sqlite3` cài riêng.

Các tên lệnh mở rộng như `db check`, `sample create` hay `db migrate` dưới đây là **giao diện yêu cầu của dự án giả định**, không phải lệnh có sẵn trong SQLite hoặc mọi package Python. Nếu triển khai thật chưa có một lệnh, phải viết rõ thiếu chức năng đó, không để người nhận tưởng nó đã hoạt động.

## 2. Thiết kế bộ artifact không mang theo trạng thái máy tác giả

Artifact là sản phẩm phân phối có phiên bản, không phải một bản nén tùy tiện toàn bộ thư mục dự án. Một cấu trúc bàn giao đề xuất:

```text
ban-giao-taskbox-demo-0.4.0/           # cây giả lập, chưa được tạo
├── wheelhouse/
│   └── taskbox_demo-0.4.0-py3-none-any.whl
├── previous/
│   └── taskbox_demo-0.3.0-py3-none-any.whl
├── source/
│   └── taskbox_demo-0.4.0.tar.gz
├── fixtures/
│   ├── tasks-v1.sql
│   ├── expected-v1.tsv
│   └── expected-v2.tsv
├── docs/
│   ├── INSTALL.md
│   ├── UPGRADE-1-TO-2.md
│   ├── RESTORE.md
│   └── ACCEPTANCE.md
├── RELEASE-NOTES.md
├── MANIFEST.txt
├── SHA256SUMS
└── LICENSE
```

| Thành phần | Điều người nhận phải biết |
|---|---|
| Wheel | Tên file, phiên bản, Python yêu cầu, lệnh được cài; cài mà không cần checkout nguồn |
| Source distribution | Phục vụ xem xét hoặc tái tạo build; không thay wheel trong ca cài sạch |
| Wheel bản cũ | Dùng cho nhánh quay về ứng dụng cũ, đi cùng dữ liệu schema cũ |
| Fixture | Được tạo từ đầu, có schema version và đầu ra đối chiếu; không phải dữ liệu đã “ẩn tên” |
| Migration | Có trong wheel, có định danh `001_to_002`, tài liệu giải thích tác động và điều kiện dừng |
| Manifest | Danh sách file, kích thước, phiên bản, phạm vi hỗ trợ và nguồn tạo artifact |
| Tổng kiểm SHA-256 | Nhận ra file khác với danh sách đã xác nhận; phải là giá trị thật của bản phát hành |
| Biên bản nghiệm thu | Phân biệt kịch bản dự kiến với kết quả thực sự quan sát được |

Không đưa `.venv`, cache, token, tệp `.env` có bí mật, đường dẫn home, nhật ký chứa tiêu đề công việc thật, DB đang dùng, bản backup cá nhân, tệp `-wal` hoặc `-shm` của người dùng vào gói. Nếu cấu hình cần thiết, cung cấp mẫu chỉ có giá trị giả và giải thích từng trường. Người nhận tự giữ dữ liệu và bản sao lưu của họ ngoài thư mục cài package.

`SHA256SUMS` không nên có chuỗi minh họa trông như checksum đã tính. Trong bản nháp chỉ ghi “chưa tạo checksum”; không đánh dấu hoàn tất. Hash giúp đối chiếu tính toàn vẹn với một giá trị tin cậy, không tự chứng minh người phát hành là ai nếu cả file và danh sách hash cùng bị thay đổi.

### Metadata và dữ liệu chạy phải tách nhau

Trích đoạn thiết kế `pyproject.toml` sau **không phải toàn bộ cấu hình build**:

```toml
[project]
name = "taskbox-demo"
version = "0.4.0"
requires-python = ">=3.12,<3.13"
dependencies = []

[project.scripts]
taskbox-demo = "taskbox_demo.cli:main"
```

Giới hạn Python 3.12 trong ví dụ là quyết định phạm vi hỗ trợ của dự án giả định, không phải giới hạn của SQLite. Trước khi mở rộng phạm vi, cần thêm bằng chứng tương ứng. Theo quy ước đóng gói Python, `[project.scripts]` khai báo console entry point; phụ thuộc lúc build nằm trong `[build-system]`, tách với phụ thuộc chạy của `[project]`. [Tài liệu PyPA về `pyproject.toml`](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/).

Migration và fixture mà lệnh cần đọc phải được đóng gói như tài nguyên package, không tra theo thư mục làm việc hiện tại hoặc đường dẫn tuyệt đối trên máy tác giả. Bản bàn giao thất bại nếu lệnh chỉ chạy khi còn đứng trong checkout nguồn.

## 3. Viết kịch bản cài sạch có thể đối chiếu

**Cài sạch** trong bài là cài wheel vào một môi trường mới, không dùng môi trường phát triển, không cài kiểu editable, không dựa vào `PYTHONPATH`, không có package dự án cũ. Ca này chỉ sử dụng thư mục lab giả định, không chạm đến hồ sơ thật.

Các bước cho người nghiệm thu ở lần thực hành sau:

1. Đối chiếu manifest và checksum qua nguồn bàn giao tin cậy. Thiếu wheel, sai hash hoặc thiếu bản cũ đã cam kết thì dừng.
2. Kiểm tra điều kiện tiên quyết đã nêu. Nếu Python thiếu `sqlite3`, đây là lỗi môi trường, không giải quyết bằng cách đoán một package PyPI cùng tên.
3. Chọn thư mục lab mới, tách khỏi mã nguồn và dữ liệu sử dụng. Thư mục cha của DB mẫu phải được chuẩn bị trước.
4. Tạo virtual environment rồi cài đúng wheel. Không dùng quyền quản trị, không cài vào Python hệ thống.
5. Gọi executable bằng đường dẫn trong virtual environment, từ thư mục không phải source checkout.
6. Đối chiếu phiên bản, trợ giúp và ca đọc/ghi dữ liệu mẫu. Không chỉ dựa vào thông báo `Successfully installed`.

Ví dụ tĩnh POSIX, giả định người nghiệm thu đang ở `/demo-ban-giao/taskbox/` và `lab/` là thư mục lab mới:

```sh
python3.12 -m venv lab/venv-new
lab/venv-new/bin/python -m pip install --no-index --no-deps --only-binary=:all: wheelhouse/taskbox_demo-0.4.0-py3-none-any.whl
lab/venv-new/bin/taskbox-demo --version
lab/venv-new/bin/taskbox-demo --help
```

Tương đương Windows PowerShell, với Python 3.12 đã có sẵn:

```powershell
py -3.12 -m venv lab\venv-new
& .\lab\venv-new\Scripts\python.exe -m pip install --no-index --no-deps --only-binary=:all: .\wheelhouse\taskbox_demo-0.4.0-py3-none-any.whl
& .\lab\venv-new\Scripts\taskbox-demo.exe --version
& .\lab\venv-new\Scripts\taskbox-demo.exe --help
```

Đầu ra thiết kế cần thấy, không phải log đã chạy:

```text
taskbox-demo 0.4.0
Usage: taskbox-demo [--db PATH] COMMAND ...
Commands: doctor, sample, db, list, add, done
```

Lệnh pip ở đây cài **một wheel cục bộ**, không tìm trên package index; `--no-deps` phù hợp duy nhất với giả định không có phụ thuộc chạy. Nếu dự án thêm dependency, bộ bàn giao phải có đầy đủ wheel tương thích và danh sách phiên bản/hash, rồi sửa kịch bản cài đặt. Không giữ `--no-deps` để che phần phụ thuộc bị thiếu. [Tham chiếu `pip install`](https://pip.pypa.io/en/stable/cli/pip_install/).

Nên có lệnh `doctor` không mở DB để in Python, executable đang dùng, phiên bản ứng dụng và `sqlite3.sqlite_version`. Không in biến môi trường, bí mật hoặc tự quét thư mục cá nhân. Cài thành công không được tự tạo DB mặc định trong home hay nạp dữ liệu mẫu vào một tệp đã tồn tại.

## 4. Chuẩn bị dữ liệu mẫu có tính quyết định

Fixture cần đủ nhỏ để đọc hết bằng mắt nhưng phân biệt được mất hàng, đổi ID, sai dấu tiếng Việt và thay đổi trạng thái. Không dùng thời gian hiện tại, ID ngẫu nhiên hoặc thông tin suy ra từ hồ sơ thật.

Giả định schema 1 có một bảng `tasks`. Đây là nội dung mẫu dự kiến của `fixtures/tasks-v1.sql`, **chỉ dành cho DB lab mới, rỗng**:

```sql
BEGIN IMMEDIATE;
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    created_at TEXT NOT NULL
);
INSERT INTO tasks (id, title, done, created_at) VALUES
    (101, 'Sắp xếp kệ sách mô hình', 0, '2030-04-01T08:00:00Z'),
    (102, 'Tưới cây giấy màu',       1, '2030-04-01T08:05:00Z'),
    (103, 'Gấp hộp sao giấy',        0, '2030-04-01T08:10:00Z');
PRAGMA user_version = 1;
COMMIT;
```

Các mốc 2030 chỉ là hằng số fixture, không phải hạn công việc hay thời điểm phát hành. Trường `created_at` theo quy ước UTC của ứng dụng; SQLite không tự xác nhận mọi chuỗi ở cột TEXT đều là thời gian hợp lệ.

Đối chiếu logic của fixture bằng câu truy vấn tĩnh:

```sql
SELECT id, title, done, created_at FROM tasks ORDER BY id;
SELECT COUNT(*) AS total, SUM(done) AS completed FROM tasks;
PRAGMA user_version;
```

Kết quả mong đợi:

```text
id   title                     done  created_at
101  Sắp xếp kệ sách mô hình    0     2030-04-01T08:00:00Z
102  Tưới cây giấy màu          1     2030-04-01T08:05:00Z
103  Gấp hộp sao giấy           0     2030-04-01T08:10:00Z

total=3  completed=1  pending=2
user_version=1
```

### Hợp đồng của lệnh sinh mẫu

```sh
# Ví dụ tĩnh: đích phải chưa tồn tại, thư mục cha là lab đã chuẩn bị.
lab/venv-new/bin/taskbox-demo sample create --schema 1 --output lab/demo-v1.sqlite3
lab/venv-new/bin/taskbox-demo sample create --schema 2 --output lab/demo-v2.sqlite3
```

- `--schema 1` tạo đúng dữ kiện trên để thực hành nâng cấp.
- `--schema 2` tạo cùng ba công việc, thêm `priority='normal'` cho mỗi hàng; dùng để nghiệm thu cài mới.
- Nếu đích tồn tại, lệnh trả lỗi, không `DELETE`, không `INSERT OR REPLACE`, không trộn fixture với dữ liệu sẵn có.
- Khởi tạo DB trống bằng `db init` khác với tạo mẫu: DB trống schema 2 phải có **0** công việc.
- Ca tạo mẫu thất bại không được để lại một tệp đích có tên như thể đã hoàn tất. Nếu còn tệp tạm, phải báo rõ và không coi đó là DB hợp lệ.

Các file TSV đối chiếu cần ghi rõ UTF-8, tab làm dấu phân cách và sắp xếp theo `id`. Bản schema 2 có thêm cột `priority` cuối cùng. So sánh kết quả logic, không đòi hai DB được tạo riêng có hash nhị phân giống nhau.

## 5. Tách phiên bản ứng dụng khỏi phiên bản schema

Phiên bản package `0.4.0` trả lời “mã nào đang chạy?”, còn `user_version=2` trả lời “dữ liệu có cấu trúc nào?”. Không suy schema từ tên file hoặc mtime. `user_version` là số nguyên do ứng dụng quản lý; SQLite không tự nâng cấp nó. [Tài liệu `PRAGMA user_version`](https://www.sqlite.org/pragma.html#pragma_user_version).

Ma trận tương thích của **dự án giả định**:

| Ứng dụng | Schema 1 | Schema 2 | Schema khác / không nhận diện |
|---|---|---|---|
| `0.3.0` | CRUD bình thường | Từ chối | Từ chối |
| `0.4.0` | Chỉ kiểm tra, backup và migration; CRUD yêu cầu nâng cấp | CRUD bình thường | Từ chối |

Bản `0.4.0` không tự sửa dữ liệu khi chạy `--help`, `--version`, `doctor`, `list` hoặc `db check`. Với schema 1, `list` trả thông báo yêu cầu nâng cấp thay vì âm thầm thay đổi DB. Không giả định bản cũ có thể đọc schema mới chỉ vì SQLite vẫn mở được tệp.

Ngoài số phiên bản, cần xác minh cấu trúc nhận diện của ứng dụng, chẳng hạn bảng `tasks`, kiểu/cột và ràng buộc dự kiến. Một DB SQLite tùy ý có `user_version=1` không tự trở thành DB TaskBox Demo. DB có version 0 nhưng có bảng lạ phải bị từ chối, không coi là tệp rỗng để khởi tạo.

Schema 2 thêm ưu tiên nhưng giữ nguyên ý nghĩa dữ liệu cũ:

```sql
-- Chỉ là phép biến đổi trong migration 001_to_002, không phải script tự chạy.
ALTER TABLE tasks
ADD COLUMN priority TEXT NOT NULL DEFAULT 'normal'
CHECK (priority IN ('low', 'normal', 'high'));
```

Giá trị mặc định hợp lệ làm cho ba hàng cũ có ưu tiên `normal`; không thay đổi ID, tiêu đề, `done` hoặc thời điểm tạo. `ALTER TABLE ADD COLUMN` có giới hạn về ràng buộc và giá trị mặc định; không áp dụng máy móc mẫu này cho việc đổi kiểu hoặc xóa cột. [Tài liệu SQLite về `ALTER TABLE`](https://www.sqlite.org/lang_altertable.html).

## 6. Kịch bản nâng cấp có điểm dừng và đường quay lại

Mô hình được chọn cho bài là **nâng cấp trên bản làm việc mới**, không sửa bản nguồn được bảo toàn. Đổi phiên bản ứng dụng trong một virtual environment mới cũng tránh phá môi trường cũ trước khi nghiệm thu.

```text
nguồn schema 1 được bảo toàn
        │ snapshot bằng cơ chế backup SQLite
        ▼
backup trước nâng cấp, giữ riêng
        │ tạo bản làm việc mới
        ▼
candidate schema 1 ── migration ──► candidate schema 2
        │                              │
        └─ lỗi: không chọn dùng         └─ đạt: chủ dữ liệu quyết định chuyển sang
```

Sơ đồ quyết định dưới đây bổ sung điều kiện chuyển đổi cho mô hình trên. Mọi nút là bước dự kiến trong lab, không biểu thị thao tác đã thực hiện:

```mermaid
flowchart TD
    A["Nguồn schema 1 và writer đã dừng"] --> B["Tạo snapshot bằng cơ chế SQLite"]
    B --> C{"Snapshot đã xác minh?"}
    C -->|Không| D["Dừng; giữ nguyên nguồn và bằng chứng"]
    C -->|Có| E["Tạo candidate ở đích mới"]
    E --> F["Dry-run rồi migration trong transaction"]
    F --> G{"Commit và hậu kiểm đều đạt?"}
    G -->|Không| H["Không chuyển đổi; giữ candidate lỗi riêng"]
    H --> I["Phục hồi snapshot ra đích mới nếu cần"]
    I --> J["Kiểm tra schema 1 và dữ liệu với app phù hợp"]
    G -->|Có| K["Chủ dữ liệu chấp nhận rồi chọn candidate"]
    J --> L["Chủ dữ liệu quyết định đường dùng lại"]
```

### Trình tự vận hành đề xuất

1. Xác nhận chủ dữ liệu, đường dẫn nguồn, phiên bản app/schema và dung lượng trống. Chỉ kiểm tra đúng tệp được chỉ định, không tìm kiếm hồ sơ khác.
2. Dừng các tiến trình có thể ghi. Trong toàn bộ cửa sổ nâng cấp, không để bản ứng dụng cũ tiếp tục nhận thay đổi.
3. Tạo snapshot trước nâng cấp bằng chức năng backup của ứng dụng. Giữ bản nguồn và bản backup tách khỏi candidate. Nếu không tạo và kiểm tra được backup thì dừng.
4. Ghi thông tin snapshot: app/schema, thời điểm UTC, tên tệp, hash, tổng hàng và phạm vi thay đổi được phép. Nhật ký không cần chép tiêu đề công việc.
5. Tạo candidate từ snapshot, dùng tên đích mới. Kiểm tra candidate vẫn có schema 1 và đúng nội dung logic.
6. Xem kế hoạch migration, đối chiếu `1 -> 2`. Dry-run không được ghi schema hay thay đổi nguồn; bản thân dry-run không chứng minh migration sẽ thành công.
7. Áp dụng migration trên candidate với transaction; lỗi thì rollback, trả exit code khác 0, không báo thành công.
8. Kiểm tra cấu trúc, dữ liệu và hành vi CLI trên candidate. Chỉ sau khi đạt mới chọn candidate làm DB hoạt động bằng cấu hình hoặc `--db` rõ ràng.
9. Ghi thời điểm chuyển và giữ backup theo chính sách đã thống nhất. Không xóa bản cũ ngay sau khi lệnh migration trả về 0.

Ví dụ tĩnh cho **fixture lab**, không phải dữ liệu cá nhân:

```sh
lab/venv-new/bin/taskbox-demo --db lab/demo-v1.sqlite3 db check
lab/venv-new/bin/taskbox-demo --db lab/demo-v1.sqlite3 db backup --output lab/pre-v2.sqlite3
lab/venv-new/bin/taskbox-demo db restore --from lab/pre-v2.sqlite3 --output lab/candidate-v2.sqlite3
lab/venv-new/bin/taskbox-demo --db lab/candidate-v2.sqlite3 db migrate --to 2 --dry-run
lab/venv-new/bin/taskbox-demo --db lab/candidate-v2.sqlite3 db migrate --to 2
lab/venv-new/bin/taskbox-demo --db lab/candidate-v2.sqlite3 db check
lab/venv-new/bin/taskbox-demo --db lab/candidate-v2.sqlite3 list --all
```

Kết quả thiết kế cần đối chiếu:

```text
plan: schema 1 -> 2; migration 001_to_002; dry_run=true; changed=false
migration: schema 1 -> 2; committed=true
check: integrity=ok; foreign_key_violations=0; schema=2; tasks=3
101 | Sắp xếp kệ sách mô hình | pending | normal
102 | Tưới cây giấy màu       | done    | normal
103 | Gấp hộp sao giấy        | pending | normal
```

Tên `candidate-v2.sqlite3` diễn tả mục tiêu; trước khi migration hoàn tất, nội dung của nó vẫn là schema 1. Không lấy tên này làm bằng chứng đã nâng cấp.

### Ranh giới transaction của migration

Bộ điều phối migration cần thực hiện logic sau, không chỉ nối các câu SQL thành một script rồi bỏ qua kết quả:

```text
mở candidate đã tồn tại, không tự tạo nếu sai đường dẫn
bật chính sách ràng buộc cho connection trước transaction
BEGIN IMMEDIATE
    đọc lại user_version và kiểm tra cấu trúc nhận diện
    nếu version = 2 và cấu trúc đúng: kết thúc không đổi dữ liệu
    nếu version != 1 hoặc cấu trúc sai: báo lỗi và rollback
    chụp các cột cũ theo id để đối chiếu trên fixture
    thực hiện ALTER TABLE thêm priority
    kiểm tra các cột cũ không đổi, priority hợp lệ
    kiểm tra toàn vẹn và quan hệ; bất kỳ lỗi nào cũng không được bỏ qua
    đặt user_version = 2
COMMIT
nếu có ngoại lệ trước khi commit thành công:
    rollback transaction còn mở, đóng connection, trả lỗi
```

Kiểm tra version **sau khi lấy transaction ghi** giúp tránh hai tiến trình cùng quyết định nâng cấp từ một trạng thái cũ. `BEGIN IMMEDIATE` có thể báo bận khi đã có writer; cần timeout hữu hạn và thông báo dừng, không thử lại vô hạn. Không lồng `BEGIN` vào transaction đang mở. [Tài liệu SQLite về transaction](https://www.sqlite.org/lang_transaction.html).

Nếu triển khai bằng Python 3.12, hãy chọn rõ chế độ transaction. Với `autocommit=True` và SQL transaction tường minh, dùng SQL `COMMIT`/`ROLLBACK` tương ứng; không trông chờ `Connection.commit()` hoặc `rollback()` có hiệu lực ở chế độ đó. Không giả định `executescript()` tự bảo đảm mọi script đều nguyên tử. [Tài liệu Python về điều khiển transaction](https://docs.python.org/3.12/library/sqlite3.html#transaction-control).

Tính lặp lại an toàn ở đây nằm ở **bộ điều phối**: lần gọi thứ hai nhận schema 2 hợp lệ thì không chạy lại `ADD COLUMN`. Không cố biến migration thành “idempotent” bằng cách nuốt lỗi “duplicate column”, vì điều đó có thể che một schema hỏng dở dang.

### Hậu điều kiện của ca nâng cấp mẫu

- Tổng số công việc vẫn là 3, hoàn thành 1 và chưa hoàn thành 2.
- Các ID vẫn là 101, 102, 103; tiêu đề tiếng Việt và `created_at` khớp fixture.
- `priority='normal'` cho cả ba hàng; schema version là 2.
- Bản nguồn và snapshot trước nâng cấp vẫn là schema 1, không được nạp thêm mẫu.
- Chạy migration lần hai trên candidate hợp lệ không đổi dữ liệu.
- Một DB có schema mới hơn phạm vi hỗ trợ bị từ chối trước khi ghi.

Chỉ so sánh số hàng là chưa đủ: ba hàng có thể vẫn còn nhưng ID hoặc tiêu đề đã sai. Hash của candidate sau migration có thể khác bản trước nâng cấp theo thiết kế; đó không phải bằng chứng mất dữ liệu.

## 7. Backup, bảo toàn bản gốc và phục hồi là ba trách nhiệm khác nhau

### Chọn cơ chế backup có hiểu SQLite

Với một DB đang mở, không sao chép riêng tệp chính bằng lệnh copy thông thường để gọi đó là backup nhất quán. SQLite Online Backup API tạo snapshot bằng cơ chế của SQLite; Python cung cấp `Connection.backup()` để sử dụng cơ chế này. Đích backup phải là tệp mới theo hợp đồng ứng dụng, vì API backup có thể thay thế nội dung đích nếu được dùng không cẩn thận. [SQLite Backup API](https://www.sqlite.org/backup.html), [Python `Connection.backup()`](https://docs.python.org/3.12/library/sqlite3.html#sqlite3.Connection.backup).

Đặc biệt, tệp `-wal` có thể chứa dữ liệu đã commit nhưng chưa chuyển vào tệp chính. Không xóa `-wal` hoặc `-shm` để “sửa lỗi khóa”, không ghép tệp chính từ một thời điểm với WAL ở thời điểm khác. Giữ nguyên bộ tệp liên quan khi bảo toàn nguồn có sự cố; việc tạo snapshot nhất quán nên dùng cơ chế SQLite trên một bản làm việc phù hợp. [Tài liệu SQLite về WAL](https://www.sqlite.org/wal.html#the_wal_file).

Phân biệt rõ:

| Loại bản sao | Mục đích | Không được suy diễn |
|---|---|---|
| Bản nguồn được bảo toàn | Giữ trạng thái ban đầu và tệp phụ liên quan để có thể điều tra lại | Không bảo đảm DB đang tốt hoặc mở đọc sẽ không cần recovery |
| Snapshot backup hợp lệ | Điểm khôi phục dữ liệu ở một trạng thái nhất quán | Không giữ các ghi mới xảy ra sau snapshot |
| Candidate / bản phục hồi | Nơi thử nâng cấp, kiểm tra và chuẩn bị dùng lại | Không phải bản gốc; có thể bị thay đổi trong quá trình thử |

Nếu cần giữ nguyên byte của nguồn sự cố, không mở thử trực tiếp bằng SQLite: đóng ứng dụng chưa chắc đã là một thao tác không đổi byte, và kết nối đọc cũng không thay thế quy trình bảo toàn tệp. Trong tình huống đó, chủ dữ liệu cần giữ bộ nguồn không bị thay đổi và chỉ làm việc trên bản sao; không dùng mẹo `immutable=1` cho DB vẫn có thể thay đổi.

### Quy trình phục hồi không ghi đè

Giả định `lab/pre-v2.sqlite3` là snapshot schema 1 của fixture đã được xác minh:

1. Dừng writer và ghi nhận sự cố. Giữ nguồn hiện tại, snapshot và mọi bản candidate hỏng riêng biệt.
2. Đối chiếu snapshot với manifest backup. Hash đúng chỉ xác nhận đúng file đã ghi nhận; còn cần kiểm tra DB và dữ liệu.
3. Chọn đích **chưa tồn tại** ở thư mục lab mới. Lệnh restore phải từ chối đích trùng hoặc trỏ về nguồn, kể cả đường dẫn tương đương hoặc liên kết.
4. Tạo bản phục hồi mới từ snapshot, đóng connection sau khi hoàn tất; không ghi đè DB hoạt động.
5. Kiểm tra schema, toàn vẹn, số hàng và dữ kiện nhận diện trên bản phục hồi. Với snapshot schema 1, dùng ứng dụng `0.3.0` cho CRUD; hoặc tạo thêm candidate để nâng cấp lên schema 2.
6. Chỉ khi chủ dữ liệu chấp nhận trạng thái và khoảng mất dữ liệu có thể có mới chuyển ứng dụng sang đường dẫn phục hồi.
7. Ghi kết quả, thời điểm chuyển, phiên bản và snapshot đã dùng. Giữ nguồn sự cố để có thể đối chiếu tiếp.

Ví dụ tĩnh:

```sh
lab/venv-new/bin/taskbox-demo db restore --from lab/pre-v2.sqlite3 --output lab/recovered-v1.sqlite3
lab/venv-new/bin/taskbox-demo --db lab/recovered-v1.sqlite3 db check
```

Nếu chọn quay về ứng dụng cũ, kịch bản cài bản cũ cũng dùng một môi trường riêng và chỉ trỏ vào bản phục hồi schema 1. Ví dụ tĩnh POSIX:

```sh
python3.12 -m venv lab/venv-old
lab/venv-old/bin/python -m pip install --no-index --no-deps --only-binary=:all: previous/taskbox_demo-0.3.0-py3-none-any.whl
lab/venv-old/bin/taskbox-demo --version
lab/venv-old/bin/taskbox-demo --db lab/recovered-v1.sqlite3 list --all
```

Ca này mong đợi phiên bản `0.3.0` và đúng ba công việc fixture, không có cột ưu tiên trong giao diện cũ. Điều kiện không có phụ thuộc chạy được giả định cho cả hai bản; wheel cũ cũng cần được kiểm tra độc lập. Trên Windows, dùng launcher Python và executable trong `Scripts` như ở phần cài sạch.

Đầu ra mong đợi của hai lệnh phục hồi và `db check` bằng bản mới ở trên:

```text
restore: created lab/recovered-v1.sqlite3; source_unchanged=true
check: integrity=ok; foreign_key_violations=0; schema=1; tasks=3
```

Thông báo `source_unchanged=true` chỉ là trường log được thiết kế; nghiệm thu phải có bằng chứng độc lập, không tin riêng dòng thông báo đó. Trong ca fixture tĩnh đã đóng sạch, có thể đối chiếu hash nguồn trước/sau. Không áp dụng phép so hash này để khẳng định bất biến cho một DB thật vẫn có tiến trình ghi hoặc checkpoint.

### Kiểm tra cả vật lý lẫn ý nghĩa

Các câu sau chỉ minh họa việc kiểm tra trên **bản phục hồi lab**, không phải lệnh được chạy trong bài:

```sql
PRAGMA integrity_check;
PRAGMA foreign_key_check;
PRAGMA user_version;
SELECT COUNT(*), SUM(done) FROM tasks;
SELECT id, title, done, created_at FROM tasks ORDER BY id;
```

`integrity_check` mong đợi một hàng `ok`. `foreign_key_check` mong đợi không có hàng vi phạm; fixture hiện không có khóa ngoại nên không có hàng là kết quả bình thường, không phải bằng chứng đã kiểm tra mọi quy tắc nghiệp vụ. `integrity_check` không thay thế kiểm tra khóa ngoại. [Tài liệu PRAGMA của SQLite](https://www.sqlite.org/pragma.html#pragma_integrity_check).

Với snapshot schema 1, kết quả nghiệp vụ vẫn phải là 3 công việc, 1 hoàn thành và ba ID fixture. Nếu chỉ có 2 hàng dù kiểm tra toàn vẹn báo `ok`, bản phục hồi vẫn không đạt yêu cầu của ca này.

### Khi backup không dùng được

Nếu không có snapshot tốt hoặc nghi hỏng tệp, dừng các thao tác thay đổi nguồn; không `VACUUM`, sửa schema hay xóa tệp phụ trên nguồn để thử vận may. Khả năng cứu vớt từ DB hỏng là công việc riêng trên bản sao, sau khi chủ dữ liệu cho phép. Công cụ recovery có thể chỉ cứu được một phần, mất ràng buộc hoặc lấy lại dữ liệu từng bị xóa; không được hứa phục hồi đầy đủ. [Giới hạn recovery của SQLite](https://www.sqlite.org/recovery.html).

Backup là dữ liệu nhạy cảm như bản chính. Giữ quyền truy cập phù hợp, bảo vệ bản sao ở vị trí khác, quản lý khóa nếu có mã hóa và thống nhất thời hạn lưu. Một bản sao trên cùng ổ đĩa không giúp khi ổ đĩa đó hỏng. Không gửi DB, backup hoặc log có nội dung cá nhân cho người hỗ trợ như một phần mặc định của báo lỗi.

## Lỗi thường gặp và cách sửa

Xử lý nhánh thất bại thay vì chỉ viết đường thành công. Mỗi hàng ghép biểu hiện với nguyên nhân hoặc hệ quả, rồi nêu hành động sửa cụ thể:

| Tình huống giả lập | Nguyên nhân hoặc hệ quả cần xét | Hành vi cần có | Điều tuyệt đối không làm |
|---|---|---|---|
| Sai hash wheel | File khác bản đã ghi nhận; không còn căn cứ nhận đúng artifact | Dừng cài, xác minh lại artifact | Bỏ qua cảnh báo rồi cài tiếp |
| Lệnh không có trong venv | Sai môi trường hoặc thiếu console entry point; cài xong chưa chắc gọi được CLI | Kiểm tra entry point và wheel đã nhận | Sao chép script thủ công từ máy tác giả để che lỗi đóng gói |
| DB không tồn tại | Đường dẫn sai có thể dẫn đến tạo DB rỗng và che mất lỗi chọn hồ sơ | Lỗi có đường dẫn đích đã làm sạch; không tự tạo trong lệnh đọc | Tạo DB rỗng rồi báo “không có công việc” |
| Đích sample/backup/restore đã có | Trùng đích có thể phá bản sao tốt hoặc đưa fixture vào dữ liệu đang dùng | Từ chối, yêu cầu tên đích mới | Ghi đè hoặc trộn dữ liệu |
| DB bị khóa | Writer khác còn giữ quyền ghi; thao tác cưỡng ép có thể làm mất trạng thái cần giữ | Dừng theo timeout, xác định writer trong phạm vi được phép | Xóa WAL hoặc kết thúc mọi tiến trình tùy tiện |
| Thiếu dung lượng | Không đủ chỗ hoàn tất bản sao hoặc transaction; candidate chưa đáng tin | Báo lỗi, giữ nguồn và snapshot, không chuyển sang candidate | Xóa backup tốt duy nhất để lấy chỗ |
| Migration lỗi giữa chừng | Transaction chưa commit thành công; chỉ sửa version sẽ che cấu trúc chưa hoàn tất | Rollback nếu còn transaction; không đổi DB hoạt động | Chỉ sửa `user_version=2` cho hết cảnh báo |
| Không khớp dữ liệu hậu kiểm | Cấu trúc có thể hợp lệ nhưng ID, tiêu đề hoặc trạng thái đã đổi ngoài hợp đồng | Không chọn candidate; quay lại snapshot đã xác minh | Coi exit code 0 là đủ |
| Schema lớn hơn hỗ trợ | Mã cũ không biết các bất biến mới nên không có quyền suy đoán cách ghi | Từ chối ghi; tìm đúng bản ứng dụng hoặc hỗ trợ có thẩm quyền | Hạ số version thủ công |
| Cần quay về `0.3.0` | Đổi mã không đảo ngược schema; app cũ được quy định chỉ hỗ trợ schema 1 | Dùng môi trường cũ và bản dữ liệu schema 1 được phục hồi riêng | Cho ứng dụng cũ ghi vào schema 2 |

**Rollback sau khi đã nhận dữ liệu mới** cần một quyết định khác với rollback trước khi chuyển đổi. Nếu sau nâng cấp người dùng đã thêm công việc, quay về snapshot trước nâng cấp sẽ không giữ những thay đổi đó. Phải bảo toàn DB mới, mô tả rõ khoảng thay đổi bị thiếu và quyết định phương án đối chiếu/chuyển dữ liệu riêng. Không tự hứa gộp hai DB hoặc chạy migration ngược khi dự án chưa thiết kế, xác minh đường đó.

## 8. Lập biên bản nghiệm thu và thực hành bàn giao

Biên bản nên là bảng kết quả trống chờ người nghiệm thu điền, không phải bảng PASS được tạo sẵn. Ví dụ:

| Mã | Ca thực hành chỉ dùng fixture | Tiêu chí đạt | Kết quả thực tế |
|---|---|---|---|
| A1 | Cài wheel vào venv mới, ngoài checkout | Đúng `0.4.0`, có trợ giúp, không dựa vào nguồn | Chưa thực hiện |
| A2 | Tạo sample schema 2 | Ba hàng đúng ID, trạng thái và ưu tiên | Chưa thực hiện |
| A3 | Tạo sample lại vào cùng đích | Từ chối; DB cũ không đổi | Chưa thực hiện |
| A4 | Snapshot schema 1, restore thành candidate, nâng cấp | Version 2; cột cũ nguyên vẹn; ba priority `normal` | Chưa thực hiện |
| A5 | Gọi migration lần hai | Không chạy lại thay đổi, dữ liệu không đổi | Chưa thực hiện |
| A6 | Giả lập lỗi migration trên bản fixture riêng | Không chọn candidate; dữ liệu/schema không ở trạng thái nửa vời | Chưa thực hiện |
| A7 | Restore snapshot schema 1 ra đích mới | Check đạt; app cũ đọc đúng ba hàng; nguồn còn nguyên | Chưa thực hiện |
| A8 | Restore vào đích đã tồn tại | Từ chối, không ghi đè | Chưa thực hiện |
| A9 | DB sai schema hoặc không tồn tại | Báo lỗi rõ, không tự tạo/sửa | Chưa thực hiện |

Ca A6 là yêu cầu thiết kế kiểm thử sau này: dùng một fixture và điểm tiêm lỗi có kiểm soát trong môi trường lab, không làm đầy ổ đĩa thật, gây mất điện hay gây hỏng hồ sơ cá nhân. Bài này không thực thi các ca nghiệm thu.

Mỗi kết quả thật sau này cần ghi: người thực hiện, môi trường, phiên bản Python/SQLite/app, hash artifact, đầu vào fixture, lệnh, exit code, phần đầu ra liên quan và tiêu chí kết luận. Nếu chưa làm một ca thì ghi “chưa thực hiện”, không chuyển thành “đạt theo suy luận”.

## Sản phẩm mẫu: phiếu bàn giao đầu-cuối cho TaskBox Demo

**Kịch bản:** người nhận được yêu cầu đánh giá bản dự kiến `0.4.0`, dùng CPython 3.12.x và chỉ ba hàng fixture ở mục 4. Chưa có wheel, checksum hay log thật. Sản phẩm hoàn chỉnh của ca tài liệu là phiếu dưới đây, không phải một CLI đã triển khai; các lệnh cài và SQL ở trên vẫn chỉ là ví dụ tĩnh. Người nhận có thể đọc phiếu để xác định đúng thứ tự, điều kiện dừng và thông tin còn thiếu mà không mở DB.

```markdown
# PHIẾU BÀN GIAO TASKBOX DEMO 0.4.0 — BẢN THIẾT KẾ

Trạng thái: CHƯA NGHIỆM THU; chưa có artifact hay bằng chứng thực thi.
Phạm vi: CLI giả định; fixture tổng hợp, không có dữ liệu người dùng.
Nền tảng dự kiến: CPython 3.12.x, venv/pip/sqlite3 có sẵn.
Ứng dụng: 0.4.0; schema CRUD: 2; dependency chạy ngoài stdlib: không.

## Đầu vào phải có trước khi nghiệm thu thật
- Wheel mới: wheelhouse/taskbox_demo-0.4.0-py3-none-any.whl.
- Wheel quay lại: previous/taskbox_demo-0.3.0-py3-none-any.whl.
- Source, license, release notes, manifest, fixture và bốn runbook theo mục 2.
- SHA-256 và kích thước: chưa tạo; không được ký nhận khi còn thiếu.
- Phiên bản Python/SQLite/OS/kiến trúc thực tế và người nghiệm thu: chưa ghi nhận.

## Cài mới và fixture
1. Xác minh manifest/hash; sai hoặc thiếu thì dừng trước khi cài.
2. Cài wheel mới vào lab/venv-new từ ngoài checkout theo mục 3.
3. Mong đợi --version là 0.4.0 và --help có giao diện đã công bố.
4. Tạo mẫu schema 2 ở lab/demo-v2.sqlite3 chưa tồn tại; không dùng DB thật.
5. Mong đợi ID 101/102/103; done 0/1/0; priority normal cho cả ba.
6. Tiêu đề và created_at phải khớp toàn bộ fixture mục 4, không chỉ số hàng.

## Nâng cấp độc lập với ca cài mới
Nguồn: lab/demo-v1.sqlite3, schema 1; dừng writer trong cửa sổ chuyển đổi.
Snapshot: lab/pre-v2.sqlite3; tạo bằng backup SQLite và xác minh trước.
Candidate: lab/candidate-v2.sqlite3; tạo ở đích mới từ snapshot schema 1.
Dry-run: chỉ có kế hoạch 001_to_002, changed=false; không thay schema.
Migration: chạy trên candidate, transaction thành công mới có schema 2.
Hậu kiểm: 3 hàng, 1 done, ID và mọi cột cũ nguyên vẹn, priority=normal.
Chỉ sau hậu kiểm đạt và chủ dữ liệu chấp thuận mới chọn candidate làm DB dùng.

## Dừng và phục hồi
Lỗi migration/hậu kiểm: không chọn candidate; giữ nguồn và snapshot riêng.
Restore: từ lab/pre-v2.sqlite3 ra lab/recovered-v1.sqlite3 chưa tồn tại.
Mong đợi: schema 1, 3 hàng, 1 done; app 0.3.0 ở lab/venv-old đọc đúng fixture.
Đích trùng, sai hash hoặc schema lạ: từ chối, không ghi đè hay hạ version.
Đã có ghi mới sau chuyển đổi: giữ cả DB mới; snapshot không chứa phần ghi mới.
Không quay về snapshot để bỏ các thay đổi đó nếu chưa có quyết định của chủ dữ liệu.

## Bằng chứng phải thu ở lần nghiệm thu sau
Các ca A1–A9: Chưa thực hiện; không tự ghi PASS.
Ghi người thực hiện, môi trường, hash, fixture, lệnh, exit code và quan sát thực tế.
Chỉ báo lỗi bằng phiên bản/mã lỗi/thao tác/đường dẫn giả; không đính DB hoặc backup.
```

**Phân tích thiết kế:**

1. **Hai môi trường app, ba vai trò dữ liệu:** `venv-new`/`venv-old` cho phép chọn mã phù hợp với schema; nguồn/snapshot/candidate riêng giúp không biến một lần thử migration thành sửa bản gốc.
2. **Fixture cố định đi cùng oracle:** bảng ba hàng mục 4 và hậu điều kiện mục 6 là chuẩn đối chiếu ID, Unicode, thời gian và trạng thái. Hash artifact trả lời câu hỏi khác, không thay thế so dữ liệu logic.
3. **Mốc chấp thuận nằm sau hậu kiểm:** ghi thành công hoặc `user_version=2` chưa đủ; chủ dữ liệu cần biết candidate có đúng dữ liệu và có nhận thêm ghi mới hay chưa trước khi chọn đường dùng lại.
4. **Mẫu bàn giao không giả vờ là bằng chứng:** các trường chưa có đều ghi rõ chưa tạo/chưa ghi nhận. Sản phẩm tài liệu đã đủ mô tả quy trình nhưng chưa cho phép kết luận phần mềm đạt nghiệm thu.

**Nhánh biên cụ thể:** nếu `lab/recovered-v1.sqlite3` đã tồn tại, dừng restore và chọn một đích mới được chỉ rõ; không đổi `--output` về snapshot, không xóa tệp có sẵn. Nếu trước đó app mới đã thêm công việc ID 104, bản phục hồi schema 1 vẫn chỉ chứa 101–103; phải giữ DB mới và nêu rõ ID 104 chưa được mang về, không tuyên bố “khôi phục đầy đủ”. ID 104 là dữ kiện giả lập riêng của nhánh này, không thêm vào fixture chuẩn.

## Bài thực hành

Chỉ lập bảng, phiếu và lệnh dưới dạng văn bản. Các bài là ca độc lập, tăng dần từ nhận diện artifact đến xử lý biên và bàn giao tổng hợp; không thực thi lệnh, cài phần mềm hay mở DB.

### Bài 1. Chốt điều kiện cài sạch

Đầu vào: manifest nháp chỉ liệt kê wheel mới `0.4.0`; chưa có checksum, wheel cũ hoặc log. CPython 3.12.x có `venv`, `pip`, `sqlite3`; dự án không có dependency chạy ngoài stdlib. Đích dự kiến là `lab/venv-new`, đứng ngoài checkout.

Đầu ra: ghi quyết định đã được ký nhận hay chưa, ba thiếu hụt cần nêu và bốn dòng lệnh POSIX dự kiến để tạo venv/cài wheel/xem version/xem help sau khi đủ đầu vào. Giải thích vì sao không dùng venv của tác giả.

### Bài 2. Kiểm tra đích phục hồi

Đầu vào: snapshot fixture `lab/pre-v2.sqlite3` đã được xác minh. Đích X là chính snapshot qua một đường dẫn liên kết; đích Y là `lab/recovered-v1.sqlite3` đã tồn tại; đích Z là `lab/recovered-v1-copy.sqlite3` chưa tồn tại trong thư mục lab đã chuẩn bị. Cả ba đề xuất độc lập, chưa có thao tác nào được thực hiện.

Đầu ra: bảng ba hàng chấp nhận/từ chối, lý do và hành động kế tiếp; viết lệnh restore dự kiến chỉ cho đích hợp lệ. Nêu ít nhất ba tiêu chí hậu kiểm trước khi chọn bản phục hồi để dùng.

### Bài 3. Đọc bằng chứng migration không nhất quán

Đầu vào giả lập trên một candidate riêng: migration báo exit code 0, schema 2, `integrity=ok`, không có hàng vi phạm khóa ngoại; ID vẫn 101/102/103, tiêu đề/thời gian đều khớp fixture, priority đều `normal`. Tuy nhiên `done` lần lượt là 0/1/1 thay vì 0/1/0. Nguồn và snapshot vẫn giữ fixture schema 1, chưa có ghi mới sau chuyển đổi.

Đầu ra: kết luận có được chuyển sang candidate không, chỉ rõ hàng/cột và tổng thống kê lệch, rồi viết ba hành động tiếp theo mà không sửa tay candidate để che lỗi. Phân biệt kết quả toàn vẹn cấu trúc với kết quả nghiệp vụ.

### Bài 4. Phiếu bàn giao tổng hợp

Chỉ dựa vào các dữ kiện giả lập trong bài, hãy soạn một phiếu bàn giao ngắn cho TaskBox Demo `0.4.0` gồm:

1. Danh mục artifact bắt buộc và thông tin còn thiếu trước khi có thể ký nhận.
2. Đường cài sạch cho một nền tảng được chọn, chỉ rõ môi trường nào chứa app mới.
3. Kế hoạch nâng schema 1 lên 2, vị trí nguồn, snapshot và candidate không trùng nhau.
4. Các bất biến dữ liệu cần kiểm tra và điều kiện không được chuyển sang candidate.
5. Hai phương án quay lại: trước khi có ghi mới và sau khi đã có ghi mới.
6. Cách báo lỗi mà không gửi dữ liệu cá nhân.

Không cần chạy lệnh hay tạo DB để hoàn thành bài tập tài liệu này. Không thay fixture bằng dữ liệu thật.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Chưa thể ký nhận: còn thiếu checksum thật, wheel cũ đã cam kết cho đường quay về và log nghiệm thu thực tế. Chỉ có tên wheel trong manifest chưa chứng minh file đã có hoặc đúng nội dung. Sau khi xác minh đủ đầu vào, kịch bản tĩnh là:

```sh
python3.12 -m venv lab/venv-new
lab/venv-new/bin/python -m pip install --no-index --no-deps --only-binary=:all: wheelhouse/taskbox_demo-0.4.0-py3-none-any.whl
lab/venv-new/bin/taskbox-demo --version
lab/venv-new/bin/taskbox-demo --help
```

Môi trường của tác giả có thể che dependency thiếu hoặc đường dẫn nguồn; venv mới ngoài checkout giúp xác định đúng điều kiện cần nghiệm thu, chưa tự chứng minh chúng đã đạt.

**Bài 2.** X bị từ chối vì cùng đối tượng nguồn dù chuỗi đường dẫn khác; Y bị từ chối vì đích đã tồn tại; Z đủ điều kiện về đích để đưa vào kế hoạch. X/Y phải giữ nguyên các tệp và yêu cầu đích mới. Lệnh tĩnh cho Z:

```sh
lab/venv-new/bin/taskbox-demo db restore --from lab/pre-v2.sqlite3 --output lab/recovered-v1-copy.sqlite3
```

Sau này cần kiểm tra schema 1 đúng cấu trúc, toàn vẹn/khóa ngoại, ba ID và mọi cột cũ khớp fixture, tổng 3 hàng với 1 done; dùng app `0.3.0` ở venv riêng nếu cần CRUD. Chỉ tên đích chưa tồn tại không bảo đảm restore và hậu kiểm đã thành công.

**Bài 3.** Không chuyển đổi: ID 103 có `done=1` sai với fixture `done=0`; tổng hoàn thành thành 2 và chưa hoàn thành còn 1 thay vì 1/2. `integrity=ok` không kiểm tra ý nghĩa “trạng thái cũ không đổi”. Ba bước: (1) giữ nguồn/snapshot và không chọn candidate; (2) ghi sai lệch cùng phiên bản/migration và giữ candidate lỗi riêng để xem xét; (3) lập kế hoạch phục hồi snapshot ra đích mới, kiểm tra rồi chọn mã/schema tương thích theo quyết định của chủ dữ liệu. Không có ghi mới không có nghĩa được phép xóa nguồn hoặc sửa tay dữ liệu để ghi PASS.

**Bài 4.** Gợi ý tự đối chiếu cho sáu yêu cầu của phiếu:

| Yêu cầu | Nội dung cần có và lý do |
|---|---|
| 1. Artifact và thiếu hụt | Wheel `0.4.0`, wheel `0.3.0`, source, license, release notes, manifest/hash, fixture SQL/TSV, migration trong wheel và tài liệu cài/nâng cấp/phục hồi/nghiệm thu. Chưa có file/hash/log thật nên chưa thể ký nhận chỉ từ cây thư mục thiết kế. |
| 2. Cài sạch | Chọn POSIX, dùng bốn lệnh ở đáp án Bài 1 cho `lab/venv-new`; app mới nằm trong venv này, không phải môi trường tác giả. Cần đối chiếu version/help ngoài checkout để phát hiện phụ thuộc vào mã nguồn. |
| 3. Đường nâng cấp | `lab/demo-v1.sqlite3` → backup `lab/pre-v2.sqlite3` → restore `lab/candidate-v2.sqlite3` → dry-run → migration → hậu kiểm → quyết định chuyển. Ba đích riêng giữ một điểm quay lại không bị lần thử làm thay đổi. |
| 4. Bất biến và điểm dừng | Giữ 101/102/103, tiêu đề/thời gian fixture và done 0/1/0; schema 2 thêm ba priority normal. Sai bất kỳ trường nào, schema lạ, snapshot chưa xác minh hoặc transaction lỗi đều ngăn chuyển candidate, kể cả exit code trước đó là 0. |
| 5. Quay lại | Chưa có ghi mới: phục hồi snapshot schema 1 ra đích mới, hậu kiểm rồi dùng app `0.3.0` ở `lab/venv-old` nếu chủ dữ liệu chọn. Đã có ghi mới: giữ cả DB mới và snapshot, nêu phần chưa mang về và chờ quyết định đối chiếu; snapshot không tự chứa thay đổi về sau. |
| 6. Báo lỗi | Ví dụ tĩnh: “TaskBox Demo 0.4.0; schema 1; thao tác restore; lỗi đích đã tồn tại; đường dẫn LAB/DEST”. Chỉ thêm phiên bản môi trường và mã lỗi thật khi đã quan sát; không gửi tiêu đề công việc, DB hoặc backup vì chúng không cần cho mô tả lỗi này. |

Một câu trả lời đủ căn cứ phải nhận ra rằng **bài chưa có wheel thật, checksum thật hay biên bản thực thi**, nên chưa thể tuyên bố artifact đã được nghiệm thu. Phiếu đúng phân biệt app `0.4.0` với schema 2, giữ ba ID và các trường cũ, nâng cấp trên candidate, từ chối ghi đè khi phục hồi và không dùng app `0.3.0` để ghi schema 2.

Ở nhánh quay về trước khi có ghi mới, bản snapshot schema 1 có thể là điểm phục hồi theo hợp đồng. Ở nhánh đã có ghi mới, cần bảo toàn cả DB mới và snapshot, nói rõ phần thay đổi chưa được mang về, rồi thống nhất xử lý; không tự loại bỏ chúng. Một báo lỗi phù hợp chỉ cần phiên bản, mã lỗi, thao tác đã làm và đường dẫn đã thay bằng ký hiệu giả, không đính kèm nội dung công việc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bàn giao wheel không đồng nghĩa với bàn giao cả thư mục `.venv` của tác giả?
2. Vì sao `user_version=1` chưa đủ để nhận diện một DB là TaskBox Demo?
3. Khi schema 2 có thêm `priority='normal'`, những trường nào của các hàng cũ vẫn phải giữ nguyên và vì sao?
4. Dry-run báo `changed=false` chứng minh điều gì, và không chứng minh điều gì về lần migration thật?
5. Vì sao không được xóa `-wal` để xử lý lỗi khóa dù đã thấy tệp SQLite chính?
6. Hash đúng và `integrity_check=ok` có đủ chứng minh phục hồi đúng toàn bộ công việc không?

<details>
<summary>Đáp án gợi ý cho Câu 1–6</summary>

1. Wheel là artifact để cài vào môi trường đích; `.venv` chứa trạng thái và đường dẫn môi trường tác giả, có thể che dependency hoặc cấu hình thiếu. Cài mới ngoài checkout là ca nghiệm thu riêng về khả năng phân phối.
2. `user_version` do ứng dụng quản lý nên DB khác cũng có thể mang số 1. Phải kiểm tra cấu trúc nhận diện, cột và ràng buộc dự kiến trước khi cho migration hoặc ghi dữ liệu.
3. Giữ `id`, `title`, `done`, `created_at` của cả ba hàng. Hợp đồng chỉ thêm ưu tiên; đổi trường cũ là thay đổi ngoài phạm vi dù số hàng và schema vẫn đúng.
4. Nó mô tả kế hoạch không ghi thay đổi ở lượt dry-run. Nó không chứng minh transaction thật sẽ lấy được khóa, đủ tài nguyên, commit được hoặc bảo toàn dữ liệu; vẫn cần hậu kiểm sau migration.
5. WAL có thể chứa giao dịch đã commit chưa nằm trong tệp chính. Xóa nó có thể bỏ dữ liệu cần bảo toàn và không giải quyết đúng nguyên nhân writer đang hoạt động; cần dừng theo timeout và xác định writer trong phạm vi được phép.
6. Chưa đủ: hash chỉ đối chiếu với file đã ghi nhận đáng tin cậy, còn kiểm tra toàn vẹn không khẳng định đã chọn đúng snapshot hay giữ mọi giá trị nghiệp vụ. Phải kiểm tra schema, khóa ngoại, ID và toàn bộ cột fixture, đồng thời xét khoảng ghi mới không nằm trong snapshot.

</details>

## Checklist nghiệm thu

Các ô dưới đây dành cho người nghiệm thu ở lần thực hành được phép sau này. Chưa có bằng chứng thật thì để trống, không đánh dấu nhờ đọc ví dụ.

- [ ] Đã đối chiếu đủ tên/kích thước/hash thật của artifact với nguồn bàn giao tin cậy, không còn trường checksum chưa tạo.
- [ ] Đã xác nhận gói không chứa DB cá nhân, backup, WAL/SHM, token, `.env` bí mật hoặc `.venv` của tác giả.
- [ ] Đã ghi môi trường Python/SQLite/OS/kiến trúc thực tế và kiểm tra điều kiện tiên quyết có `sqlite3`.
- [ ] Đã cài wheel mới trong venv mới ngoài checkout, không editable/PYTHONPATH; version và help đúng hợp đồng.
- [ ] Đã đối chiếu fixture schema 2 đủ ba ID, Unicode, done, created_at và priority; ca tạo đích trùng không thay dữ liệu cũ.
- [ ] Đã nhận diện schema/DB ứng dụng, ghi rõ nguồn, snapshot và candidate ở ba đích riêng; writer dừng trong cửa sổ nâng cấp.
- [ ] Đã xác minh snapshot trước khi migration, có manifest và kế hoạch lưu bản sao, không chỉ có log “backup thành công”.
- [ ] Đã hậu kiểm candidate sau migration: mọi cột cũ giữ nguyên, ba priority normal, schema 2; lượt migration thứ hai không đổi dữ liệu.
- [ ] Đã ghi kết quả các nhánh lỗi trên fixture riêng: sai schema, lỗi migration và đích trùng đều không ghi đè hoặc chọn candidate lỗi.
- [ ] Đã phục hồi thử ra đích mới, đối chiếu schema 1/cả ba hàng và app `0.3.0` phù hợp; nguồn và snapshot còn được bảo toàn.
- [ ] Đã ghi quyết định của chủ dữ liệu về thời điểm chuyển đổi và khoảng ghi mới có thể mất nếu quay lại snapshot.
- [ ] Biên bản A1–A9 phân biệt rõ quan sát thật với chưa thực hiện; báo lỗi không kèm DB, backup hoặc nội dung công việc cá nhân.

## Kết luận

Bộ bàn giao tốt giúp người nhận trả lời được: đang dùng mã nào, dữ liệu ở schema nào, cài từ artifact nào, đâu là bản nguồn được bảo toàn và bản sao nào đã đủ căn cứ để phục hồi. Wheel, fixture, migration và runbook phải kể cùng một câu chuyện. Tiêu chí cuối cùng là người nhận có thể quyết định an toàn ở cả đường thành công lẫn đường thất bại, chứ không chỉ lặp lại các lệnh từng chạy trên máy tác giả.

## Tài liệu tham khảo

- [PyPA: Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/): tra metadata, dependency và khai báo console script khi thiết kế artifact CLI.
- [pip install](https://pip.pypa.io/en/stable/cli/pip_install/): tra cài wheel cục bộ và ý nghĩa các cờ giới hạn nguồn/phụ thuộc trong ca cài sạch.
- [Python 3.12: sqlite3](https://docs.python.org/3.12/library/sqlite3.html): tra `Connection.backup()`, chế độ autocommit và điều khiển transaction cho bộ điều phối migration.
- [SQLite Online Backup API](https://www.sqlite.org/backup.html): tra cơ chế snapshot nhất quán và cách dùng backup khác với sao chép riêng tệp chính đang mở.
- [SQLite Write-Ahead Logging](https://www.sqlite.org/wal.html): tra vai trò WAL và tệp phụ để lập quy trình bảo toàn nguồn/phục hồi phù hợp.
- [SQLite PRAGMA statements](https://www.sqlite.org/pragma.html): tra `user_version`, `integrity_check` và `foreign_key_check` khi xây dựng tiêu chí hậu kiểm.
