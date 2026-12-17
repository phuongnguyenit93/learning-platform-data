# Nghiệm thu bằng kiểm thử tích hợp CLI với SQLite thật qua giao dịch, nhập xuất, nâng cấp cấu trúc dữ liệu, sao lưu và phục hồi

> **Trọng tâm bài học:** thiết kế ca tích hợp nối hợp đồng CLI với dữ liệu SQLite được đọc lại bằng kết nối mới, bao phủ giao dịch, nhập xuất, migration và sao lưu/phục hồi. **Nguyên tắc cốt lõi:** đối chiếu đầy đủ mã thoát, hai luồng đầu ra và trạng thái nghiệp vụ độc lập; kỳ vọng trên giấy không được ghi thành kết quả đã chạy.

## Mục tiêu học tập

- Phân biệt kiểm thử đơn vị, kiểm thử tiến trình CLI và đối chiếu trạng thái bền trên đĩa.
- Thiết kế fixture SQLite tạm độc lập với dữ liệu R0/RPLUS và phiên bản schema cố định.
- Đặc tả kết quả thành công, xung đột import và từ chối migration/restore mà không thay đổi dữ liệu ngoài hợp đồng.
- Xây dựng bộ đối chiếu CSV, schema, version và bản sao bằng nguồn kỳ vọng độc lập.
- Lập hồ sơ nghiệm thu `NOT_RUN`, nêu rõ giới hạn bao phủ trước khi dùng kết quả cho cổng phát hành.

Một công cụ dòng lệnh có thể in “thành công” nhưng chưa lưu dữ liệu, xuất đủ số dòng nhưng sai nội dung, hoặc tạo được tệp sao lưu mà không phục hồi được. Nghiệm thu cần nối kết hành vi người dùng nhìn thấy với trạng thái SQLite được lưu bền sau khi tiến trình kết thúc.

Bài này thiết kế kiểm thử tích hợp cho một CLI quản lý công việc do nhóm phát triển sở hữu. Phạm vi thuộc xây dựng và phát hành ứng dụng Python: tiến trình dòng lệnh, phụ thuộc môi trường, SQLite trên đĩa, định dạng trao đổi và bằng chứng phát hành. Không thay SQLite bằng mock trong các ca nghiệm thu này.

**Trạng thái của toàn bộ ví dụ:** đây là thiết kế chưa thực thi. Các lệnh, SQL, mã minh họa và bản ghi kết quả bên dưới không phải nhật ký chạy thật. Mọi dữ liệu đều giả lập; mọi đường dẫn thao tác dự kiến phải nằm trong thư mục tạm riêng của từng ca. Bài không yêu cầu dùng dữ liệu thật, cập nhật cơ sở dữ liệu đang sử dụng, tái hiện lỗ hổng hay dò quét hệ thống.

## 1. Kiểm thử tích hợp phải chứng minh điều gì?

Đường đi cần kiểm tra là:

```text
argv → bộ phân tích CLI → nghiệp vụ → sqlite3 → tệp SQLite tạm
  └──────── mã thoát, stdout, stderr ────────┘
                         ↓
       tiến trình kết thúc → kết nối kiểm tra mới đọc lại tệp
```

Sơ đồ sau diễn tả luồng thiết kế và thu bằng chứng dự kiến, không phải nhật ký thực thi:

```mermaid
flowchart TD
    A["Chốt hợp đồng và kỳ vọng độc lập"] --> B["Chuẩn bị fixture tạm riêng cho ca"]
    B --> C["Tiến trình CLI nhận argv và đường dẫn tuyệt đối"]
    C --> D{"Đầu vào đáp ứng hợp đồng?"}
    D -->|Có| E["Hoàn tất thao tác và đóng tài nguyên"]
    D -->|Không| F["Trả lỗi đã quy định và giữ trạng thái trước"]
    E --> G["Thu mã thoát, stdout và stderr"]
    F --> G
    G --> H["Kết nối mới đọc dữ liệu, schema và version"]
    H --> I["Đối chiếu tệp xuất, backup và tác dụng phụ"]
    I --> J["Ghi quan sát thực tế hoặc giữ NOT_RUN"]
```

Kiểm thử đơn vị thích hợp với hàm chuyển đổi một dòng CSV hoặc quyết định tên migration. Kiểm thử tích hợp ở đây phải khởi động CLI thành một tiến trình khác và quan sát dữ liệu được lưu thật. Gọi trực tiếp hàm `main()` có thể hữu ích ở tầng khác, nhưng không đủ kiểm tra entry point, mã thoát hay việc dữ liệu sống qua ranh giới tiến trình.

Một ca nghiệm thu có bốn nhóm bằng chứng:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Giao diện CLI | Mã thoát đúng không? Dữ liệu có ở stdout, lỗi có ở stderr không? |
| Trạng thái bền | Mở kết nối mới có thấy đúng toàn bộ bản ghi không? |
| Tác dụng phụ | Tệp xuất hoặc sao lưu đúng không? Nguồn có bị thay đổi ngoài yêu cầu không? |
| Khả năng tiếp tục sử dụng | Một lệnh CLI tiếp theo có đọc được kết quả không? |

Chỉ kiểm tra `returncode == 0` bỏ sót phần lớn yêu cầu. Chỉ đọc SQLite cũng bỏ sót lỗi giao diện khiến shell script hiểu nhầm kết quả.

## 2. Chốt hợp đồng của CLI trước khi viết ca

Tên `taskcli` và toàn bộ lệnh sau là **giao diện đề xuất của dự án học tập**, không phải lệnh tích hợp sẵn của Python hay chương trình shell `sqlite3`. Nếu dự án đã có tên khác, ánh xạ lệnh sang cùng ý nghĩa rồi cố định hợp đồng trước khi nghiệm thu.

Trong các bảng, `CLI` viết tắt cho danh sách đối số:

```text
[PYTHON_TRONG_MOI_TRUONG_DA_CAI_GOI, "-m", "taskcli", "--db", DB_TAM]
```

`DB_TAM` là đường dẫn tuyệt đối tới SQLite trong ca hiện tại. `GOOD_CSV`, `OUT_CSV`, `BACKUP_DB` cũng là các đường dẫn tuyệt đối dưới cùng gốc tạm, không phải biến để người học thay bằng dữ liệu cá nhân.

### 2.1. Các lệnh và kết quả đã thỏa thuận

| Phần đối số nối sau `CLI` | Hợp đồng dự án |
|---|---|
| `init` | Tạo database rỗng ở schema hiện hành v2 khi đích chưa tồn tại; không dùng để chuẩn bị schema v1 |
| `list --format json` | Trả mảng bản ghi, thứ tự tăng theo `id`, đầy đủ năm trường của v2 |
| `import-csv GOOD_CSV` | Chèn cả tệp trong một đơn vị nguyên tử; không cập nhật hoặc bỏ qua ID trùng |
| `export-csv OUT_CSV` | Xuất toàn bộ công việc theo `id`; không thay đổi database; từ chối đích đã tồn tại |
| `migrate --to 2` | Nâng v1 lên v2; đã ở v2 thì không làm lại; phiên bản nguồn lớn hơn 2 thì từ chối |
| `backup --to BACKUP_DB` | Tạo bản sao SQLite độc lập, không thay đổi dữ liệu nguồn; từ chối đích đã tồn tại |
| `restore --from BACKUP_DB --confirm-replace` | Thay database đích tạm đã chỉ định bằng bản sao v2 hợp lệ; bắt buộc cờ xác nhận nếu đích tồn tại |

Các lệnh ngoài `migrate` yêu cầu v2 nếu database đã có. Không âm thầm migration khi chạy `list`, import, export hay restore. Trong bài, restore chỉ nhận bản sao v2 của chính ứng dụng học tập; hỗ trợ backup cũ và nâng cấp sau restore là một hợp đồng mở rộng khác.

Các mã thoát sau là quy ước riêng, không phải mã lỗi SQLite:

| Mã | Ý nghĩa | stdout | stderr |
|---|---|---|---|
| `0` | Thành công hoặc migration không cần thay đổi | JSON kết quả | Rỗng |
| `2` | Sai dữ liệu đầu vào, thiếu xác nhận hoặc phiên bản không được hỗ trợ | Rỗng | Một đối tượng JSON lỗi |
| `3` | Xung đột ID trong import | Rỗng | Một đối tượng JSON lỗi |

Không gán mọi lỗi hệ thống cho mã 2 hoặc 3. Lỗi nội bộ phải có đường báo riêng theo quy ước dự án; các ca trong bài chỉ dùng những tình huống nghiệp vụ xác định trước. So sánh JSON sau khi phân tích, không phụ thuộc khoảng trắng hay thứ tự khóa. Thông báo diễn giải cho con người có thể đổi, còn trường máy đọc như `error`, `imported`, `from`, `to` phải ổn định.

### 2.2. Hợp đồng dữ liệu CSV v2

- UTF-8 không BOM; dấu phân cách là dấu phẩy, dấu bao trường là dấu nháy kép.
- Header chính xác theo thứ tự: `id,title,done,created_at,due_date`.
- `id` là số nguyên dương do tệp cung cấp; `done` chỉ nhận văn bản `0` hoặc `1`.
- `title` là chuỗi không rỗng, được giữ nguyên dấu tiếng Việt, dấu phẩy và nháy kép.
- `created_at` là thời gian UTC ở dạng cố định như `2025-02-01T09:00:00Z`, không tự thay bằng thời điểm import.
- `due_date` là ngày hợp lệ dạng `YYYY-MM-DD` hoặc trường rỗng. Trường rỗng ánh xạ sang SQL `NULL`; export chuyển `NULL` trở lại trường rỗng.
- Import là thêm mới toàn bộ hoặc không thêm gì. Không dùng chính sách upsert, `IGNORE` hay ghi đè ngầm.
- Tệp chỉ có header là hợp lệ và nhập 0 bản ghi. Header sai là lỗi đầu vào.

Đây là lựa chọn của sản phẩm học tập, không phải quy tắc chung cho mọi CSV. Khi đọc/ghi bằng module `csv`, mở tệp với `encoding="utf-8", newline=""`; xử lý dấu phẩy bằng bộ phân tích CSV thay vì `split(",")`. Hướng dẫn về newline và encoding có trong [tài liệu Python csv](https://docs.python.org/3.12/library/csv.html).

## 3. Fixture độc lập và các trạng thái chuẩn để đối chiếu

### 3.1. Dùng SQLite thật trên đĩa, không dùng database thật của người dùng

Mỗi ca cần một thư mục tạm riêng, chẳng hạn có cấu trúc dự kiến:

```text
TEMP_CASE_ROOT/
  work dir/             # cwd rỗng, có khoảng trắng để kiểm tra truyền argv bình thường
  data/tasks.db         # database của riêng ca
  input/good.csv
  output/tasks.csv
  snapshots/tasks.backup.db
```

Không dùng một `tasks.db` dùng chung cho cả bộ kiểm thử, không dựa vào thư mục hiện hành và không đọc cấu hình trỏ đến home. Truyền `--db` tuyệt đối cho mọi lệnh. Nếu CLI có biến môi trường ghi đè cấu hình, môi trường ca phải loại bỏ hoặc đặt lại đúng những biến liên quan đó.

`TemporaryDirectory` là lựa chọn chuẩn của Python để cấp thư mục tạm và thu dọn theo context manager. Khi triển khai sau này, kết nối database, tệp CSV và tiến trình con phải đóng trước khi thu dọn; không bỏ qua lỗi cleanup vì chúng có thể làm lộ tài nguyên còn mở. Xem [tài liệu tempfile](https://docs.python.org/3.12/library/tempfile.html#tempfile.TemporaryDirectory).

Không dùng `:memory:` cho những ca này: từng tiến trình cần mở lại cùng tệp, và backup/restore cần tác động lên tệp SQLite thực. Không cần cài máy chủ database hay gọi dịch vụ bên ngoài.

### 3.2. Schema v1 và v2 của fixture

Định nghĩa v1 sau chỉ mô tả fixture lịch sử tổng hợp, **chưa được thực thi**:

```sql
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL CHECK (length(title) > 0),
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    created_at TEXT NOT NULL
);
PRAGMA user_version = 1;
```

v2 giữ nguyên bốn cột này và thêm `due_date TEXT` cho phép `NULL`. Ý nghĩa chuyển đổi mong đợi:

```sql
-- Đặc tả thay đổi v1 → v2, không phải lịch sử chạy migration.
ALTER TABLE tasks ADD COLUMN due_date TEXT;
PRAGMA user_version = 2;
```

Thay đổi schema và tăng phiên bản phải thuộc cùng giao dịch ứng dụng. `ADD COLUMN` là một thao tác SQLite hỗ trợ; không suy rộng rằng mọi thay đổi schema đều làm được bằng một câu `ALTER TABLE`. Xem [SQLite ALTER TABLE](https://sqlite.org/lang_altertable.html#alter_table_add_column).

`user_version` là trường để ứng dụng tự quản lý phiên bản, SQLite không tự dùng nó để chạy migration. Không dùng `schema_version` làm số phiên bản ứng dụng. Khi nghiệm thu, phải đọc cả số phiên bản lẫn cấu trúc thật, vì một số đúng không chứng minh cột đã được tạo. Xem [SQLite user_version](https://sqlite.org/pragma.html#pragma_user_version).

Fixture v1 phải được tạo từ đặc tả v1 cố định, không gọi migration hiện tại rồi xóa một cột để giả làm phiên bản cũ. Fixture v2 để kiểm tra import/export có thể tạo trực tiếp từ schema v2 cố định. Ca `init` được kiểm tra riêng trên đường dẫn chưa tồn tại. Cách này tránh để lỗi của bước chuẩn bị che lỗi chức năng đang nghiệm thu.

### 3.3. Bộ dữ liệu gốc R0

Trong các ca v2, `R0` là **toàn bộ** hai bản ghi sau, thứ tự theo `id`:

```json
[
  {"id":11,"title":"Chuẩn bị bản phát hành","done":0,"created_at":"2025-02-01T09:00:00Z","due_date":null},
  {"id":12,"title":"Đọc tài liệu SQLite","done":1,"created_at":"2025-02-01T10:00:00Z","due_date":null}
]
```

Fixture v1 dùng hai bản ghi đó nhưng chỉ có bốn cột đầu. Toàn bộ ID và thời gian trong bài là dữ kiện giả lập cố định, không lấy từ đồng hồ máy hoặc dữ liệu đang có.

Tệp `GOOD_CSV` được đề xuất:

```csv
id,title,done,created_at,due_date
21,"Kiểm tra, đóng gói",0,2025-02-02T09:00:00Z,
22,"Soạn mục ""Cài đặt""",1,2025-02-02T10:00:00Z,2025-03-10
```

Sau khi nhập thành công vào R0, trạng thái `RPLUS` phải là toàn bộ bốn bản ghi:

```json
[
  {"id":11,"title":"Chuẩn bị bản phát hành","done":0,"created_at":"2025-02-01T09:00:00Z","due_date":null},
  {"id":12,"title":"Đọc tài liệu SQLite","done":1,"created_at":"2025-02-01T10:00:00Z","due_date":null},
  {"id":21,"title":"Kiểm tra, đóng gói","done":0,"created_at":"2025-02-02T09:00:00Z","due_date":null},
  {"id":22,"title":"Soạn mục \"Cài đặt\"","done":1,"created_at":"2025-02-02T10:00:00Z","due_date":"2025-03-10"}
]
```

Tệp xung đột `DUPLICATE_CSV` dùng cho một ca **độc lập**, bắt đầu lại từ R0:

```csv
id,title,done,created_at,due_date
31,Chuẩn bị hướng dẫn,0,2025-02-03T09:00:00Z,
11,Bản ghi bị trùng ID,1,2025-02-03T10:00:00Z,
```

Dòng dữ liệu thứ nhất hợp lệ, dòng thứ hai trùng ID 11 đã có. Sau thất bại, ID 31 cũng không được lưu, ID 11 không được đổi tiêu đề. Quy ước `data_record: 2` đếm bản ghi dữ liệu, không tính header; ở ví dụ không có trường nhiều dòng này nó nằm trên dòng vật lý thứ 3.

## 4. Thiết kế bộ điều khiển kiểm thử và bộ đọc độc lập

### 4.1. Quan sát tiến trình CLI

Khi hiện thực bộ kiểm thử sau này, dùng đúng Python của môi trường đã cài gói, truyền đối số dạng danh sách, không ghép một chuỗi lệnh shell. Đặt `cwd` là thư mục tạm rỗng giúp phát hiện việc entry point vô tình phụ thuộc checkout hoặc đường dẫn tương đối.

Mẫu dưới đây **chỉ là phác thảo chưa chạy**, không phải một test suite hoàn chỉnh:

```python
def invoke_cli(python_executable, db, cwd, env, *args):
    return subprocess.run(
        [str(python_executable), "-m", "taskcli", "--db", str(db), *map(str, args)],
        cwd=str(cwd),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=10,
        check=False,
        shell=False,
    )
```

Môi trường con phải cấu hình đầu ra Python UTF-8 phù hợp với hợp đồng, chẳng hạn `PYTHONIOENCODING=utf-8`. Mốc 10 giây là ngân sách ví dụ cho fixture nhỏ, không phải yêu cầu hiệu năng sản phẩm. Timeout là thất bại của ca, không chuyển thành “đã đạt vì không treo lâu”. `check=False` cho phép đối chiếu các mã lỗi dự kiến, không có nghĩa bỏ qua mã thoát. Cách thu hai luồng, timeout và kết quả tiến trình được mô tả tại [Python subprocess.run](https://docs.python.org/3/library/subprocess.html#subprocess.run).

Không dùng `sleep` để chờ tệp được ghi khi CLI đã báo thành công. Hợp đồng yêu cầu lệnh hoàn tất việc ghi và đóng tài nguyên trước khi thoát.

### 4.2. Không để CLI tự làm trọng tài cho chính nó

Mỗi ca thay đổi database cần hai đối chiếu:

1. Gọi một lệnh CLI đọc ở tiến trình mới, ví dụ `list --format json`.
2. Dùng kết nối kiểm tra `sqlite3` riêng đọc thẳng tệp đã tồn tại.

Kết nối kiểm tra dự kiến mở URI ở `mode=ro` sau khi tiến trình CLI kết thúc, để không vô tình tạo một database rỗng nếu sai đường dẫn. Đóng nó sau khi lấy dữ liệu. Cú pháp URI chỉ áp dụng khi bật `uri=True`; đường dẫn cần được chuyển thành URI đúng cách, không tự nối chuỗi với tên tùy ý. [Tài liệu Python sqlite3 về URI](https://docs.python.org/3.12/library/sqlite3.html#how-to-work-with-sqlite-uris) giải thích chế độ mở này.

Các truy vấn đối chiếu v2 dự kiến là đọc, không sửa dữ liệu:

```sql
SELECT id, title, done, created_at, due_date
FROM tasks
ORDER BY id;

PRAGMA user_version;
PRAGMA table_info(tasks);
PRAGMA integrity_check;
```

Với v1, truy vấn dữ liệu chỉ chọn bốn cột đang tồn tại. Từ `table_info`, trích tên cột, kiểu khai báo, khả năng null và khóa chính cần thiết; không so nguyên văn câu `CREATE TABLE` vì định dạng SQL có thể khác mà ý nghĩa giống nhau.

`integrity_check` không có lỗi trả một hàng `ok`, nhưng không chứng minh đủ bản ghi nghiệp vụ. Nó cũng không kiểm tra vi phạm khóa ngoại; nếu dự án mở rộng quan hệ, phải thêm `foreign_key_check`. Xem [SQLite integrity_check](https://sqlite.org/pragma.html#pragma_integrity_check). Trong schema một bảng của bài này, so toàn bộ bản ghi và phiên bản vẫn là bắt buộc.

## 5. Ma trận nghiệm thu tối thiểu

Tất cả hàng trong ma trận đều có trạng thái **CHƯA CHẠY**. “Kỳ vọng” là điều kiện để một lần thực thi sau này được ghi đạt, không phải kết quả đã quan sát.

| Mã ca | Fixture độc lập | Hành động dự kiến | Kỳ vọng chính |
|---|---|---|---|
| C01 | Đường dẫn DB chưa tồn tại | `init`, rồi tiến trình `list` mới | Schema v2, danh sách rỗng, mã 0 |
| T01 | v2 + R0 | Import GOOD_CSV | Mã 0, nhập 2, dữ liệu đúng RPLUS |
| T02 | v2 + R0 | Import DUPLICATE_CSV | Mã 3, dữ liệu còn đúng R0, không có ID 31 |
| I01 | v2 + R0 | Import CSV có `done=2` | Mã 2, dữ liệu còn R0 |
| I02 | v2 + R0 | Import tệp chỉ có header chuẩn | Mã 0, nhập 0, dữ liệu còn R0 |
| I03 | v2 + R0 | Import thiếu header `created_at` | Mã 2, dữ liệu còn R0 |
| I04 | v2 + RPLUS | Import lại GOOD_CSV | Mã 3, dữ liệu còn RPLUS, không tăng số dòng |
| E01 | v2 + RPLUS | Export ra đích mới | CSV đúng bốn bản ghi, DB nguồn không đổi |
| E02 | Hai DB v2 riêng | Export RPLUS rồi import vào DB rỗng | DB nhận đúng RPLUS; hai nguồn đối chiếu độc lập |
| M01 | v1 + hai bản ghi gốc | `migrate --to 2` | Cột mới có mặt, version 2, dữ liệu đúng R0 |
| M02 | v2 + R0 | `migrate --to 2` hai lần | Không đổi dữ liệu hay tạo cột trùng |
| M03 | Fixture lịch sử lỗi đã biết, version 1 | `migrate --to 2` | Từ chối, không đổi cấu trúc, version hoặc dữ liệu |
| M04 | Fixture v2 có nhãn version 3 tổng hợp | `migrate --to 2` | Từ chối không hỗ trợ, không hạ version |
| B01 | v2 + R0 | Backup sang tệp mới | Bản sao đọc độc lập được, chứa đúng R0 và v2 |
| B02 | v2 + R0; backup xong rồi thêm GOOD_CSV | Đọc lại backup | Nguồn là RPLUS, bản sao vẫn R0 |
| R01 | Đích v2 + RPLUS; backup v2 + R0 | Restore có xác nhận | Đích trở về đúng R0, bản sao không đổi |
| R02 | Đích v2 + RPLUS; backup v2 + R0 | Restore không có cờ xác nhận | Mã 2, đích vẫn RPLUS |
| R03 | Đích v2 + RPLUS; nguồn văn bản giả lập | Restore có xác nhận | Mã 2, đích vẫn RPLUS, không bị thay thế |
| F01 | v2 + R0; tệp xuất đã có nội dung đánh dấu | Export vào đích đó | Mã 2, giữ nguyên tệp và database |
| F02 | v2 + R0; tệp backup đã có nội dung đánh dấu | Backup vào đích đó | Mã 2, giữ nguyên tệp và database |

M03 không phải thử lỗi ngẫu nhiên hay chỉnh hỏng SQLite. Đó là fixture do nhóm tạo có schema v1 nhưng chứa một `due_date TEXT` có sẵn, trái đặc tả lịch sử. CLI phải kiểm tra cấu trúc lịch sử và trả `schema_mismatch` trước khi thay đổi. Ca này kiểm tra việc từ chối đầu vào không nhất quán, **không chứng minh rollback sau một bước migration đã ghi**.

## 6. Giao dịch: kiểm tra tính nguyên tử và lưu bền

### 6.1. Ca thành công T01

**Given:** database v2 với R0, GOOD_CSV đúng hai bản ghi mới.

**When:** một tiến trình CLI nhập tệp rồi thoát.

**Then:** mã thoát 0, stderr rỗng, stdout phân tích thành `{"imported":2}`. Mở kết nối mới phải thu đúng RPLUS, không chỉ kiểm tra `COUNT(*) = 4`. Một tiến trình `list` mới phải trả cùng dữ liệu.

Kiểm tra sau khi tiến trình đã thoát giúp phát hiện thay đổi chỉ tồn tại trong connection cũ hoặc quên commit. Không dùng connection đã tạo fixture để kết luận việc lưu bền, vì nó có thể đang giữ snapshot cũ hoặc trạng thái chưa commit của chính fixture.

### 6.2. Ca thất bại T02

**Given:** một database mới với R0, không dùng kết quả T01.

**When:** nhập DUPLICATE_CSV chứa ID 31 hợp lệ rồi ID 11 trùng.

**Then:** mã thoát 3, stdout rỗng, stderr phân tích thành:

```json
{"error":"duplicate_id","data_record":2,"id":11}
```

Đọc lại dữ liệu phải đúng R0 ở mọi trường. Đếm số hàng vẫn bằng 2 là chưa đủ: ứng dụng có thể đã thay nội dung ID 11 rồi xóa nhầm hàng khác. Kiểm tra riêng không có ID 31 và ID 11 vẫn mang tiêu đề gốc làm thông điệp thất bại rõ hơn, nhưng không thay thế phép so toàn bộ trạng thái.

SQLite mặc định có cách xử lý xung đột `ABORT` làm hủy câu lệnh lỗi mà không tự xóa tất cả thay đổi trước đó trong giao dịch. Do đó CLI phải tổ chức rollback đúng phạm vi import, không được bắt lỗi rồi commit phần đầu. Xem [SQLite ON CONFLICT](https://sqlite.org/lang_conflict.html). Phạm vi `BEGIN`, `COMMIT`, `ROLLBACK` cần được lựa chọn rõ trong lớp lưu trữ; không trộn lẫn nhiều cơ chế điều khiển giao dịch mà không hiểu chế độ kết nối. Xem [SQLite transaction control](https://sqlite.org/lang_transaction.html).

**Giới hạn của bằng chứng:** T02 chứng minh tính “tất cả hoặc không gì cả” nhìn từ bên ngoài. Nếu CLI xác thực toàn bộ CSV trước khi ghi, cùng kết quả đó có thể đạt mà không đi qua nhánh rollback. Muốn chứng minh một nhánh nội bộ đã rollback cần ca tích hợp lớp lưu trữ riêng với điểm thất bại xác định, không được báo rằng T02 đã đo được nhánh ấy.

Các ca trên cũng không chứng minh khả năng chịu mất điện hoặc độ bền trên mọi hệ thống tệp. Không tắt journal hoặc giảm bảo đảm lưu bền chỉ để ca chạy nhanh.

## 7. Nhập và xuất: chống lỗi mất nội dung thông thường

### 7.1. Import cần kiểm tra dữ liệu, không chỉ số lượng

Với I01, tệp tổng hợp có header chuẩn và một hàng `id=41`, tiêu đề `Rà soát tài liệu`, thời gian cố định, nhưng `done=2`. Kỳ vọng stderr là `{"error":"invalid_done","data_record":1}`, mã 2 và R0 không đổi.

Với I03, cố định lỗi header thay vì dựa vào thư viện tự đoán. Kỳ vọng `{"error":"invalid_header"}`, mã 2 và R0 không đổi. Không sinh đầu vào khai thác; các giá trị này chỉ là dữ liệu nghiệp vụ không hợp lệ thường gặp.

I04 chốt chính sách chạy lại: cùng CSV không được thêm bản sao và không âm thầm cập nhật bản ghi. Theo thứ tự GOOD_CSV, kỳ vọng lỗi trùng ID 21 ở bản ghi dữ liệu thứ nhất. Nếu sản phẩm cần import lặp có tính idempotent, phải đổi hợp đồng và ca nghiệm thu rõ ràng, không sửa riêng assertion để bỏ qua lỗi.

### 7.2. Export cần một mẫu chuẩn độc lập

E01 bắt đầu từ fixture RPLUS đã biết. Nội dung CSV kỳ vọng, **chưa quan sát từ một lần xuất thật**, là:

```csv
id,title,done,created_at,due_date
11,Chuẩn bị bản phát hành,0,2025-02-01T09:00:00Z,
12,Đọc tài liệu SQLite,1,2025-02-01T10:00:00Z,
21,"Kiểm tra, đóng gói",0,2025-02-02T09:00:00Z,
22,"Soạn mục ""Cài đặt""",1,2025-02-02T10:00:00Z,2025-03-10
```

Kỳ vọng mã 0, stderr rỗng và stdout `{"exported":4}`. Phân tích tệp bằng `csv.reader` độc lập rồi so header và từng ô với mẫu chuẩn. Đọc UTF-8, không dùng chính hàm export/import của ứng dụng để diễn giải kết quả. Hợp đồng ở đây cho phép kết thúc dòng LF hoặc CRLF, vì vậy không đòi byte-for-byte trùng mẫu văn bản. Thứ tự bản ghi theo ID vẫn bắt buộc.

Đối chiếu database nguồn sau export với RPLUS và version 2 để phát hiện tác dụng phụ ngoài mong muốn. Tệp tồn tại hoặc kích thước lớn hơn 0 không chứng minh xuất đúng.

### 7.3. Round-trip bổ sung cho mẫu chuẩn, không thay thế mẫu chuẩn

E02 dùng database A chứa RPLUS và B là v2 rỗng, ở hai đường dẫn tạm khác nhau. Xuất A sang CSV, nhập vào B rồi đọc B bằng kết nối kiểm tra mới. Kỳ vọng B bằng RPLUS ở cả ID, dấu tiếng Việt, dấu nháy, cờ `done`, thời gian và `NULL`.

Nếu chỉ so B với dữ liệu CLI vừa đọc từ A, một lỗi chuẩn hóa chung có thể đi qua cả hai đầu. Nếu chỉ kiểm tra vòng export/import, hai lỗi tương thích nhau cũng có thể che nhau. Vì vậy cần giữ cả E01 với mẫu CSV chuẩn và E02 với bộ bản ghi gốc độc lập.

## 8. Migration: dữ liệu, cấu trúc và phiên bản phải đi cùng nhau

### 8.1. Đường nâng cấp hợp lệ M01

Trình tự thiết kế:

1. Chuẩn bị fixture v1 đúng đặc tả và hai bản ghi gốc; commit fixture rồi đóng connection.
2. Chụp trạng thái mong đợi trước nâng cấp: version 1, danh sách bốn cột, hai hàng dữ liệu bốn trường.
3. Gọi `migrate --to 2` qua tiến trình CLI.
4. Đọc lại bằng connection mới, không tái sử dụng connection cũ.

Kỳ vọng stdout `{"from":1,"to":2,"changed":true}`, mã 0, stderr rỗng. Schema có đúng năm cột theo hợp đồng; `due_date` là `TEXT` có thể null. ID và bốn giá trị cũ giữ nguyên, hai giá trị mới là `NULL`, kết quả đầy đủ bằng R0. Version bằng 2 và kiểm tra tính nhất quán trả `ok`.

Không kiểm tra migration chỉ bằng việc `list` không ném lỗi. CLI có thể bỏ qua cột mới hoặc gắn giá trị giả để che cấu trúc chưa nâng cấp.

### 8.2. Chạy lại và từ chối đầu vào không tương thích

- **M02:** mỗi lần chạy trên v2 đều kỳ vọng `{"from":2,"to":2,"changed":false}`. So schema, dữ liệu, version trước và sau. Việc báo “đã tồn tại cột” rồi thoát lỗi không phải hợp đồng chạy lại đã thống nhất.
- **M03:** fixture sai cấu trúc lịch sử kỳ vọng mã 2 và `{"error":"schema_mismatch"}`; chụp tên/cấu trúc bảng và dữ liệu trước sau phải bằng nhau, version vẫn 1.
- **M04:** fixture version 3 chỉ là nhãn tổng hợp để kiểm tra ứng dụng không hiểu phiên bản mới hơn. Kỳ vọng mã 2 và `{"error":"unsupported_schema","found":3,"supported":2}`; không sửa version, không coi nó là một fixture tương thích v3 thật.

### 8.3. Nghiệm thu giới hạn nguyên tử của migration

M01, M02, M03 không tự chứng minh mọi điểm dừng giữa các câu migration đều an toàn. Một thiết kế lớp lưu trữ tốt đặt thay đổi schema, chuyển đổi dữ liệu và cập nhật version vào cùng giao dịch. Khi cần kiểm tra rollback sau một bước ghi, bổ sung ca ở tầng migration với điểm thất bại được nhóm sở hữu cung cấp có chủ đích trong bộ kiểm thử, fixture tạm và kết quả trước/sau cố định.

Không thêm một tùy chọn gây lỗi vào giao diện CLI phát hành chỉ để phục vụ bài nghiệm thu, không sửa database người dùng hoặc SQLite engine để tạo lỗi. Trong báo cáo của bộ ca hiện tại, ghi rõ “chưa bao phủ lỗi giữa chừng sau khi migration đã ghi”; không biến khoảng trống đó thành một kết quả đạt.

## 9. Sao lưu: tệp tồn tại chưa đủ để khẳng định an toàn

B01 dùng v2 + R0; không có tiến trình ghi đồng thời trong ca cơ bản. CLI được thiết kế dùng SQLite backup API qua `Connection.backup`, không sao chép mù tệp database đang mở. API của Python nhận connection đích để tạo bản sao; xem [Python Connection.backup](https://docs.python.org/3.12/library/sqlite3.html#sqlite3.Connection.backup) và [SQLite Online Backup API](https://sqlite.org/backup.html).

Kỳ vọng khi sao lưu hoàn tất:

- Mã 0, stderr rỗng, stdout `{"backed_up":true}`.
- Backup là một tệp SQLite mở độc lập được, có schema v2, version 2, toàn bộ R0 và kết quả kiểm tra tính nhất quán `ok`.
- Database nguồn vẫn có R0, version 2. Đường dẫn nguồn và đích khác nhau.

B02 kiểm tra bản sao không phải liên kết dữ liệu sống: sau backup, chỉ ở nguồn của ca đó nhập GOOD_CSV để nguồn thành RPLUS, rồi mở lại backup. Backup phải vẫn R0. Không tạo quan hệ thứ tự giữa hai test B01 và B02; B02 tự chuẩn bị, tự sao lưu và tự thay đổi nguồn của mình.

Không so hash hai tệp SQLite làm tiêu chí nghiệp vụ chính. Trạng thái logic, phiên bản và khả năng mở lại mới là điều người dùng cần khôi phục. Bài cũng không cam kết snapshot ở một mốc thời gian chính xác khi có writer đồng thời, vì ca cơ bản không có writer như vậy.

Nếu cấu hình phát hành dùng WAL, dữ liệu đã commit có thể còn ở tệp `-wal`. Không chỉ lấy riêng tệp `.db`, cũng không tự xóa các tệp đi kèm để “dọn cho sạch”. [Tài liệu SQLite về WAL](https://sqlite.org/wal.html#the_wal_file) giải thích WAL là một phần trạng thái bền. Khi lập ma trận môi trường cho cấu hình WAL, giữ nguyên mục tiêu nghiệp vụ B01/B02 và đọc trạng thái qua API, không biến bài này thành bài tái hiện lỗi đồng thời của engine.

## 10. Phục hồi: phải chứng minh đích quay về đúng bản sao

### 10.1. Thiết kế R01 với hai trạng thái phân biệt

Nếu đích và backup cùng R0, restore có thể không làm gì mà vẫn qua kiểm tra. Vì vậy dùng:

- Backup v2 chứa R0, được tạo từ database nguồn tạm riêng.
- Database đích v2 chứa RPLUS.
- Không có connection đọc hay ghi còn mở tới database đích khi bắt đầu thay thế.

Gọi restore có cờ xác nhận. Kỳ vọng mã 0, stderr rỗng, stdout `{"restored":true}`. Kết nối kiểm tra mới tới đích phải thấy đúng R0, version 2, schema đúng và `integrity_check` trả `ok`. Các ID 21, 22 phải biến mất; đây là phục hồi thay thế, không phải trộn thêm bản ghi.

Một tiến trình CLI `list` mới phải trả R0. Backup nguồn vẫn R0. Sau đó, trong cùng kịch bản độc lập, có thể dự kiến import GOOD_CSV vào đích phục hồi để xác nhận nó tiếp tục ghi được và trở thành RPLUS, còn backup vẫn R0.

### 10.2. Không thay đích trước khi xác thực nguồn

Restore nên được thiết kế theo hai giai đoạn: đọc và xác thực bản sao vào vùng trung gian thuộc thư mục tạm, rồi chỉ thay đích khi mọi điều kiện đã đạt. Khi triển khai, cơ chế thay tệp cần xét hệ điều hành, tài nguyên đang mở và journal; không suy ra rằng một lần đổi tên tệp đơn lẻ bảo đảm phục hồi an toàn dưới mọi dạng sự cố.

- **R02:** bỏ `--confirm-replace` khi đích đã tồn tại. Kỳ vọng mã 2, lỗi `{"error":"confirmation_required"}`, đích vẫn đúng RPLUS và backup vẫn R0.
- **R03:** nguồn là tệp văn bản tổng hợp chỉ chứa `day la fixture van ban`, không phải backup SQLite. Kỳ vọng mã 2, lỗi `{"error":"invalid_backup"}`; đích vẫn RPLUS, version và schema không đổi. Không cần tạo tệp SQLite hỏng hay mô phỏng lỗi engine.

Hai ca thất bại này kiểm tra điều kiện từ chối có thể xác định bằng đầu vào thông thường. Chúng không chứng minh ứng dụng chịu được việc dừng tiến trình ở mọi thời điểm thay thế. Giới hạn này phải đi cùng kết quả nghiệm thu thay vì bị lược khỏi báo cáo.

## 11. Bằng chứng nghiệm thu và liên hệ phát hành gói Python

### 11.1. Mẫu hồ sơ, không phải kết quả thực thi

Mỗi ca nên có mã, fixture, đối số, điều kiện mong đợi, mã thoát thực tế, stdout/stderr thực tế và trạng thái SQLite thực tế. Tách hoàn toàn cột “mong đợi” khỏi “quan sát”.

Ví dụ bản ghi dự kiến cho T02:

```yaml
case_id: T02
execution_status: NOT_RUN
fixture: synthetic_v2_R0_and_duplicate_csv
expected:
  returncode: 3
  stdout: ""
  stderr_json:
    error: duplicate_id
    data_record: 2
    id: 11
  database:
    user_version: 2
    records: R0  # R0 là toàn bộ hai bản ghi đã định nghĩa ở mục 3.3
    absent_ids: [31]
observed:
  returncode: null
  stdout: null
  stderr: null
  database: null
verdict: NOT_ASSESSED
```

`null` ở phần quan sát nghĩa là chưa đo, không phải database trả `NULL`. Không chép stdout kỳ vọng vào phần quan sát; không ghi `PASS` cho ca chưa chạy. Với E01 lưu bảng ô CSV quan sát; với migration lưu schema và version; với backup/restore lưu đối chiếu cả nguồn lẫn đích.

Khi có thực thi ở một quy trình được phép sau này, hồ sơ môi trường cần ghi phiên bản Python, phiên bản thư viện SQLite runtime, phiên bản gói, hệ điều hành và journal mode của fixture. Phiên bản chương trình shell `sqlite3` trên PATH không thay thế thông tin SQLite mà module Python đang dùng.

### 11.2. Ranh giới phát hành cần kiểm tra riêng

Bộ nghiệm thu nên nhắm vào gói đã cài trong môi trường sạch, không chỉ module chạy được khi đứng ở gốc repository. Nếu sản phẩm có console script `taskcli`, cần một ca đối chiếu entry point đó với `python -m taskcli` về mã thoát, JSON và trạng thái database. Không giả định có console script nếu gói chưa khai báo.

Với dự án không khai báo entry point module, thay điểm gọi trong hợp đồng ngay từ đầu bằng console script thật. Đừng sửa đường dẫn import hoặc thêm checkout vào `PYTHONPATH` chỉ để một gói thiếu thành phần vượt qua nghiệm thu.

Tiêu chí chấp nhận sau một lần chạy thật phải gồm: mọi ca bắt buộc có quan sát; dữ liệu thực tế bằng kỳ vọng; không có test bị bỏ qua mà không giải thích; không phụ thuộc thứ tự; không còn connection hoặc tiến trình con; và không thao tác ngoài gốc fixture tạm. Một ca thất bại làm cổng phát hành chưa đạt, dù các ca còn lại trả mã 0.

### 11.3. Những kết luận thường bị viết quá mức

| Bằng chứng hiện có | Không được kết luận thành |
|---|---|
| T02 giữ đúng R0 | Đã chứng minh mọi nhánh rollback nội bộ đều chạy |
| M01 nâng v1 lên v2 thành công | Mọi phiên bản lịch sử đều nâng được |
| Tệp backup tồn tại | Backup đọc được và phục hồi được |
| Restore trả mã 0 | Dữ liệu đích đã trở về đúng snapshot |
| `integrity_check` trả `ok` | Dữ liệu nghiệp vụ đầy đủ, đúng ý nghĩa |
| Tất cả ca thiết kế đã được viết | Tất cả ca đã chạy và đã đạt |

## 12. Sản phẩm mẫu: đặc tả nghiệm thu đầu-cuối chưa thực thi

**Bối cảnh:** nhóm chuẩn bị phát hành gói `taskcli` có giao diện đã chốt ở mục 2. Sản phẩm mẫu ở đây là bộ tiêu chí nghiệm thu đầu-cuối, không phải chương trình triển khai hay báo cáo chạy. Dữ kiện đầu vào là fixture v1 tổng hợp với hai hàng bốn trường của mục 3.3, `GOOD_CSV` đúng hai hàng đã cho và các đường dẫn tuyệt đối riêng dưới một gốc tạm. Tệp export và backup ban đầu chưa tồn tại; không có writer đồng thời. Tất cả kỳ vọng sau đây chỉ được dùng trong quy trình thực thi được cho phép riêng sau này.

### Đặc tả bàn giao hoàn chỉnh

Trong bảng, các đối số nối sau `CLI`; mọi stderr thành công phải rỗng. `R0`, `RPLUS` và mẫu CSV là các hằng dữ liệu đầy đủ đã định nghĩa ở mục 3.3 và 7.2, không lấy từ đầu ra ứng dụng. Sau mỗi bước thay đổi database, điều kiện gồm kết nối kiểm tra mới đọc schema, version và toàn bộ hàng; không giữ connection qua bước restore.

| Bước | Given: trạng thái trước | When: hành động dự kiến | Then: mã thoát và stdout kỳ vọng | Then: trạng thái bền và tệp kỳ vọng |
|---|---|---|---|---|
| S1 | DB v1 với hai hàng gốc | `migrate --to 2` | `0`; `{"from":1,"to":2,"changed":true}` | DB v2 đúng R0; có cột `due_date TEXT` cho phép null; version 2 |
| S2 | DB v2 đúng R0; đích backup chưa có | `backup --to BACKUP_DB` | `0`; `{"backed_up":true}` | Nguồn R0 không đổi; backup mở độc lập được, schema v2, version 2, toàn bộ R0 |
| S3 | DB v2 đúng R0; GOOD_CSV chuẩn | `import-csv GOOD_CSV` | `0`; `{"imported":2}` | Nguồn thành RPLUS, version 2; backup vẫn R0 |
| S4 | Nguồn RPLUS; OUT_CSV chưa có | `export-csv OUT_CSV` | `0`; `{"exported":4}` | Tệp có đúng header và bốn hàng ở mục 7.2 sau khi phân tích CSV; nguồn vẫn RPLUS |
| S5 | Đích RPLUS; backup R0; các connection đã đóng | `restore --from BACKUP_DB --confirm-replace` | `0`; `{"restored":true}` | Đích v2 đúng R0; không còn ID 21, 22; backup vẫn R0; CSV ở S4 không đổi |
| S6 | Đích đã phục hồi về R0 | `list --format json` ở tiến trình mới | `0`; mảng JSON R0 gồm đúng hai đối tượng ở mục 3.3 | Đích và backup vẫn R0; version 2; không sinh dữ liệu mới |

Tại S1, S2 và S5, kiểm tra tính nhất quán dự kiến trả một hàng `ok`; điều kiện này bổ sung cho phép so dữ liệu, không thay thế nó. Ở các bước còn lại, schema và version nguồn phải giữ nguyên v2/2. Không xóa, ghi đè hoặc sửa tệp ngoài các đích đã nêu. Kết thúc kịch bản, mọi tệp và connection dự kiến được đóng rồi thu dọn gốc tạm.

Hồ sơ trạng thái tĩnh của sản phẩm mẫu:

```yaml
scenario_id: ACCEPTANCE_SYNTHETIC_01
execution_status: NOT_RUN
input_contract:
  database: synthetic_v1_two_original_records
  csv: GOOD_CSV_from_section_3_3
  paths: separate_absolute_paths_under_one_temporary_root
  concurrent_writers: false
expected_steps: [S1, S2, S3, S4, S5, S6]
observed_steps:
  S1: null
  S2: null
  S3: null
  S4: null
  S5: null
  S6: null
verdict: NOT_ASSESSED
limitations:
  migration_failure_after_partial_write: not_covered
  restore_interruption_during_replacement: not_covered
  power_loss_durability: not_covered
```

Các tên fixture trong YAML là nhãn đặc tả, không phải đường dẫn đã tạo. Khi bàn giao để triển khai, mỗi bước phải có quan sát riêng về mã thoát, stdout, stderr và trạng thái; không điền các ô `null` bằng kỳ vọng trên bảng.

**Nhánh ngoại lệ độc lập:** khởi tạo lại một fixture v2 + R0 ở gốc tạm khác, dùng `DUPLICATE_CSV` thay GOOD_CSV. Tiêu chí T02 là mã 3, stdout rỗng, stderr `{"error":"duplicate_id","data_record":2,"id":11}`, DB vẫn R0 và không có ID 31. Không tiếp tục sang các bước phụ thuộc kết quả import thành công. Đây là đặc tả tính nguyên tử nhìn từ bên ngoài, không phải bằng chứng nhánh rollback nội bộ đã chạy.

### Vì sao chọn thiết kế này?

1. **Chuỗi có chủ đích trong một kịch bản:** S1–S6 dùng kết quả bước trước để mô tả hành trình người dùng, nhưng không làm T01, E01 hay B01 phụ thuộc thứ tự giữa các test. Mỗi ca trong ma trận vẫn tự chuẩn bị fixture riêng.
2. **Trạng thái trước/sau khác nhau rõ ràng:** backup R0 và đích RPLUS khiến restore không làm gì không thể đạt tiêu chí S5; giữ nguyên CSV S4 còn kiểm tra tác dụng phụ ngoài ý muốn.
3. **Trọng tài độc lập:** kỳ vọng R0/RPLUS và mẫu CSV cố định không xuất phát từ chính CLI, tránh hai chức năng cùng sai nhưng tự xác nhận cho nhau.
4. **Giới hạn bằng chứng rõ ràng:** `NOT_RUN` ngăn nhầm lẫn giữa thiết kế và kết quả; các khoảng trống về gián đoạn giữa chừng không được biến thành cam kết chịu mọi sự cố.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tra mã 0 rồi ghi đạt T01 | Lệnh có thể chưa commit hoặc ghi sai trường | Đọc bằng connection mới sau khi CLI thoát, so đúng RPLUS từng trường và kiểm tra JSON kết quả |
| Chuẩn bị v1 bằng migration hiện tại rồi sửa ngược schema | Fixture mang giả định của chính mã đang nghiệm thu nên che lỗi nâng cấp | Dùng đặc tả v1 cố định bốn cột; commit và đóng fixture trước M01 |
| Dùng `COUNT(*) = 2` để kết luận T02 không đổi dữ liệu | Hai hàng vẫn có thể bị sửa nội dung dù số lượng không đổi | So toàn bộ R0; kiểm tra ID 11 giữ tiêu đề gốc và ID 31 không xuất hiện |
| Cho export và import tự đối chiếu bằng cùng một hàm chuyển đổi | Lỗi chung ở hai chiều có thể triệt tiêu trong round-trip | Giữ E01 với mẫu ô CSV độc lập và E02 với RPLUS chuẩn, đọc DB nhận riêng |
| Cho backup và đích restore cùng R0 | Restore bị bỏ qua vẫn trông như thành công | Đặt đích RPLUS, backup R0; sau restore yêu cầu ID 21, 22 biến mất và backup không đổi |
| Sao chép riêng `.db` đang dùng WAL rồi chỉ kiểm tra tệp tồn tại | Dữ liệu đã commit có thể còn trong WAL; tệp tồn tại không bảo đảm snapshot đủ | Thiết kế dùng backup API, mở lại bản sao bằng connection mới và so schema/version/toàn bộ R0 |
| Điền stdout dự kiến vào mục quan sát rồi gắn `PASS` | Hồ sơ không còn phân biệt điều cần đúng với điều đã đo | Giữ `execution_status: NOT_RUN`, quan sát `null`, `verdict: NOT_ASSESSED` tới khi có thực thi được cho phép |

## Bài thực hành

Không chạy lệnh hay sửa database. Năm bài độc lập sau chỉ yêu cầu sản phẩm thiết kế bằng văn bản, đi từ đối chiếu cơ bản đến hồ sơ phát hành tổng hợp. Dùng đúng các hằng giả lập đã định nghĩa, không dùng trạng thái của bài trước làm đầu vào.

1. **Đối chiếu nguyên tử của T02.** Đầu vào là fixture v2 + R0 và DUPLICATE_CSV. Một kết quả *giả định để phân tích* vẫn có hai hàng, không có ID 31 nhưng tiêu đề ID 11 thành `Bản ghi bị trùng ID`. Giải thích vì sao T02 cần kiểm tra tiêu đề của ID 11 chứ không chỉ số lượng hàng. Đầu ra: bảng ba điều kiện kiểm tra gồm số hàng, ID và toàn bộ nội dung; kết luận từng điều kiện đối với kết quả giả định và nêu trạng thái đúng phải giữ.
2. **Tách nguồn kỳ vọng của E02.** Đầu vào là A v2 + RPLUS, B v2 rỗng và giả định cả import/export cùng bỏ dấu nháy trong tiêu đề ID 22. Với E02, chỉ ra hai nguồn kỳ vọng độc lập giúp tránh việc import và export cùng che một lỗi. Đầu ra: bảng E01/E02 ghi nguồn chuẩn, đối tượng cần so và ví dụ sai lệch phải bị phát hiện; giữ nguyên dữ liệu tiếng Việt, dấu nháy, ngày và null.
3. **Xác định ranh giới bao phủ.** Đầu vào là M03 với schema v1 có sẵn `due_date`, R03 với tệp văn bản giả lập và hai tình huống chưa thiết kế: migration đã ghi một bước rồi lỗi; restore bị dừng trong lúc thay đích. Nêu khoảng trống của ma trận hiện tại về lỗi giữa chừng của migration và restore; phân biệt nó với các ca từ chối đầu vào M03/R03. Đầu ra: bảng bốn hàng ghi điều đã đặc tả, trạng thái phải giữ hoặc khoảng trống, cùng câu kết luận không vượt bằng chứng.
4. **Hoàn thiện ba hồ sơ riêng.** Viết hồ sơ `NOT_RUN` cho E01, M01 và R01, ghi đủ dữ liệu trước/sau, mã thoát, hai luồng đầu ra và tác dụng phụ bị cấm. Đầu vào lần lượt là v2 + RPLUS với OUT_CSV mới; v1 + hai hàng gốc; đích v2 + RPLUS và backup v2 + R0. Đầu ra: ba hồ sơ độc lập có `expected`, `observed: null`, `execution_status: NOT_RUN`, `verdict: NOT_ASSESSED`; tham chiếu chính xác hằng dữ liệu và mẫu CSV của bài, không điền kết quả giả vào quan sát.
5. **Thiết kế cổng phát hành.** Đầu vào là ma trận 20 ca ở mục 5, tất cả chưa chạy; nhóm dự kiến dùng gói đã cài sạch với entry point module, chưa thu phiên bản runtime hay journal mode. Lập danh sách thông tin môi trường cần có trước khi kết quả được dùng làm bằng chứng phát hành. Đầu ra: mẫu manifest ghi các trường chưa biết là `null`, danh sách điều kiện nghiệm thu và quyết định cổng hiện tại; không bịa phiên bản, thời gian chạy hay kết luận đã đạt.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **T02:** điều kiện số hàng bằng 2 đạt đối với kết quả giả định, tập ID `{11,12}` và không có 31 cũng đạt, nhưng so toàn bộ nội dung với R0 không đạt vì tiêu đề ID 11 sai. Số hàng có thể giữ nguyên dù một hàng bị sửa sai. So đầy đủ bản ghi phát hiện sự thay đổi này. Trạng thái đúng phải là nguyên R0, gồm tiêu đề `Chuẩn bị bản phát hành`, các cờ, thời gian và `due_date: null` ban đầu; không chỉ “còn hai hàng”.
2. **E01/E02:** E01 dựa vào mẫu CSV chuẩn độc lập; E02 dựa vào RPLUS đã định nghĩa và đọc SQLite trực tiếp ở database nhận. Hai phép đối chiếu phục vụ hai loại lỗi khác nhau. Bảng E01 phải so header và từng ô CSV với mục 7.2; ô ID 22 khi phân tích phải là `Soạn mục "Cài đặt"`. Bảng E02 phải so toàn bộ B với RPLUS, gồm chính tiêu đề đó và ngày `2025-03-10`. Nếu hai hàm cùng bỏ dấu nháy, cả so ô chuẩn ở E01 lẫn so B với RPLUS đều phải phát hiện; so A/B qua cùng hàm lỗi thì có thể bỏ sót.
3. **Bốn hàng bao phủ:** M03 đặc tả từ chối schema không nhất quán, giữ nguyên cấu trúc/dữ liệu và version 1; R03 đặc tả từ chối nguồn văn bản, giữ đích RPLUS và v2/2. Hai hàng lỗi sau khi migration đã ghi và gián đoạn thay đích đều ghi chưa bao phủ, không có quan sát hay phán quyết đạt. M03 và R03 từ chối trước khi thay đổi; chúng không đo được trạng thái tại mọi điểm sau khi đã ghi một phần. Khoảng trống cần được ghi là chưa bao phủ, không tự suy thành đạt.
4. **Ba hồ sơ:** cả ba giữ quan sát `null`, `NOT_RUN` và `NOT_ASSESSED` vì chỉ thiết kế, chưa đo. Phần `expected` cần có:
   - **E01:** trước và sau nguồn đều RPLUS; tệp xuất có header chuẩn và bốn hàng ở mục 7.2; mã 0; stdout `{"exported":4}`; stderr rỗng. Không chỉ khẳng định “có tệp”. Schema/version nguồn vẫn v2/2, không sửa nguồn hoặc tệp không liên quan.
   - **M01:** trước là v1 bốn cột và hai hàng; sau là v2 năm cột với R0, không đổi ID hay thời gian; stdout có `from: 1`, `to: 2`, `changed: true`. Phải đọc version và cấu trúc thật. Mã 0, stderr rỗng, `integrity_check` dự kiến `ok`; không tự gán ngày đến hạn hay thay giá trị cũ.
   - **R01:** đích trước RPLUS, backup R0; đích sau R0 và backup không đổi. Nếu đích vẫn có 21 hoặc 22 thì chưa phục hồi thay thế đúng hợp đồng. Mã 0, stdout `{"restored":true}`, stderr rỗng; đích v2/2, tính nhất quán dự kiến `ok`; không sửa backup hay trộn RPLUS vào đích.
5. **Manifest và cổng:** dùng các trường `package_version`, `python_version`, `sqlite_runtime_version`, `os`, `journal_mode`, `installed_entry_point`, `execution_time`, `case_results`, trong đó phiên bản, cấu hình và thời gian chưa đo phải là `null`, danh sách ca mang `NOT_RUN`. Hồ sơ phát hành cần danh tính gói và môi trường runtime, fixture, đối số, dữ liệu quan sát, kết quả từng assertion và những ca chưa chạy hoặc chưa bao phủ. Cổng hiện tại là chưa đủ bằng chứng phát hành, không phải lỗi chức năng đã quan sát. Chỉ xét đạt sau khi các ca bắt buộc có quan sát đúng kỳ vọng, entry point của gói sạch hoạt động, không bỏ ca vô cớ, tài nguyên đã đóng và không ghi ngoài gốc tạm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `:memory:` không thay thế tệp SQLite trong những ca tiến trình con của bài?
2. `check=False` trong phác thảo gọi CLI có nghĩa là bỏ qua mã thoát không? Tại sao cần nó cho các ca lỗi dự kiến?
3. `PRAGMA integrity_check` trả `ok` có đủ xác nhận toàn bộ nhiệm vụ đã phục hồi đúng không?
4. `user_version = 2` khác gì với việc đã kiểm tra schema v2? Điều gì xảy ra nếu số đúng mà thiếu cột mới?
5. Tại sao kiểm tra E01 cho phép LF hoặc CRLF nhưng vẫn bắt buộc thứ tự hàng theo ID?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Database `:memory:` thông thường gắn với connection tạo nó; CLI ở tiến trình khác không đọc lại cùng tệp bền. Những ca backup/restore và lưu qua ranh giới tiến trình cần các đường dẫn tệp tạm riêng để kiểm tra đúng hành vi.
2. Không. `check=False` cho phép nhận kết quả của tiến trình trả mã khác 0 thay vì phát sinh ngoại lệ do chính mã thoát; ca vẫn phải so `returncode` với 2 hoặc 3 và kiểm tra stderr/trạng thái. Bỏ assertion mã thoát có thể khiến một lỗi bất ngờ bị coi như lỗi nghiệp vụ đúng.
3. Không. `ok` xác nhận những điều kiện nhất quán nội bộ được kiểm tra, không khẳng định đủ hàng hay đúng tiêu đề; một DB rỗng hợp lệ cũng có thể qua. Restore còn cần toàn bộ R0, schema/version đúng, backup không đổi và khả năng đọc tiếp.
4. `user_version` là nhãn phiên bản ứng dụng tự quản lý, không tự thực hiện migration. Thiếu `due_date` dù nhãn là 2 vẫn vi phạm hợp đồng; phải đối chiếu `table_info`, các hàng dữ liệu và version cùng nhau, không tự sửa nhãn để che lỗi.
5. Hợp đồng CSV cho phép hai cách kết thúc dòng nên so từng ô sau phân tích, không đòi trùng byte. Thứ tự ID là cam kết nghiệp vụ của export, vì vậy các ô đúng nhưng hàng bị đảo vẫn không đạt E01.

</details>

## Checklist trước khi xuất bản

Checklist này dùng để rà soát **thiết kế nghiệm thu**. Đủ thiết kế không đồng nghĩa các ca đã chạy hay gói đã qua cổng phát hành.

- [ ] Hợp đồng từng lệnh cố định mã thoát, stdout/stderr và chính sách khi đích đã tồn tại.
- [ ] Mỗi ca có gốc tạm riêng, đường dẫn tuyệt đối và dữ liệu giả lập; không có đường dẫn database người dùng.
- [ ] Fixture v1/v2 được đặc tả độc lập; đóng và commit fixture trước thao tác CLI dự kiến.
- [ ] Mọi ca ghi database đều yêu cầu kết nối kiểm tra mới và so đầy đủ hàng/schema/version.
- [ ] T02 kiểm tra không có ID 31 và ID 11 giữ nguyên, không chỉ kiểm tra số hàng.
- [ ] E01 có mẫu ô CSV chuẩn, E02 có RPLUS độc lập; Unicode, dấu nháy và null đều có điều kiện so.
- [ ] M01/M02 kiểm tra cấu trúc và version; M03/M04 giữ nguyên trạng thái khi từ chối.
- [ ] B01/B02 yêu cầu bản sao đọc độc lập, nguồn và backup chỉ thay đổi đúng bước đã định nghĩa.
- [ ] R01 có đích khác snapshot; R02/R03 nêu rõ đích không đổi khi thiếu xác nhận hoặc sai loại nguồn.
- [ ] Hồ sơ giữ `NOT_RUN`/quan sát `null` khi chưa thực thi và ghi riêng các khoảng trống lỗi giữa chừng.
- [ ] Kế hoạch thu bằng chứng có phiên bản gói/runtime, entry point cài sạch, timeout và kiểm tra đóng tài nguyên.
- [ ] Quyết định phát hành đòi quan sát thực tế cho ca bắt buộc; không dùng checklist thiết kế thay báo cáo kết quả.

## Tổng kết

Nghiệm thu đáng tin cậy kết hợp giao diện tiến trình, dữ liệu bền và khả năng sử dụng lại kết quả. Với SQLite, điểm mấu chốt là một kết nối mới đọc được đúng trạng thái đã thỏa thuận, trong khi nguồn, tệp xuất và bản sao đều chỉ thay đổi theo đúng yêu cầu của từng ca.

## Tài liệu tham khảo

- [Python sqlite3](https://docs.python.org/3.12/library/sqlite3.html): tra cứu điều khiển giao dịch, mở URI chỉ đọc và `Connection.backup` khi hiện thực bộ đọc và sao lưu.
- [SQLite Transaction](https://sqlite.org/lang_transaction.html): tra cứu phạm vi `BEGIN`, `COMMIT`, `ROLLBACK`, phân biệt lỗi câu lệnh với nguyên tử của toàn bộ import.
- [SQLite PRAGMA](https://sqlite.org/pragma.html): tra cứu `user_version`, `table_info`, `integrity_check` và giới hạn từng phép kiểm tra cấu trúc/trạng thái.
- [SQLite Online Backup API](https://sqlite.org/backup.html): tra cứu nguyên tắc tạo bản sao database đang mở bằng API thay vì chỉ sao chép tệp.
- [Python csv](https://docs.python.org/3.12/library/csv.html): tra cứu quoting, encoding và `newline` để đối chiếu nội dung CSV theo ô.
- [Python subprocess](https://docs.python.org/3/library/subprocess.html): tra cứu tiến trình con, danh sách đối số, thu stdout/stderr, mã thoát và timeout cho harness dự kiến.
