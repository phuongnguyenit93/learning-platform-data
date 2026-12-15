# Dữ liệu nhị phân và lựa chọn lưu tệp ngoài cơ sở dữ liệu

## 1. Vì sao dữ liệu nhị phân là một quyết định thiết kế?

Một nền tảng học tập có thể lưu tên khóa học, thông tin giảng viên và điểm số bằng các trường văn bản, số hoặc thời gian. Nhưng khi người học tải lên bài tập PDF, ảnh minh họa, bản ghi âm hoặc video, dữ liệu cần lưu không còn là một chuỗi ký tự thông thường: đó là một **dãy byte**.

Người thiết kế phải trả lời hai câu hỏi khác nhau:

1. **Tệp được biểu diễn bằng kiểu dữ liệu nào?** Dùng kiểu dữ liệu nhị phân (binary/BLOB), hay chỉ lưu mã định danh và đường dẫn đến tệp?
2. **Byte của tệp thực sự nằm ở đâu?** Trong cơ sở dữ liệu, trong hệ thống tệp của máy chủ, hay trong dịch vụ lưu trữ đối tượng (*object storage*)?

Trong chương **Kiểu dữ liệu** của học phần **DATABASE_FUNDAMENTALS**, bài này làm rõ các lựa chọn đó trong bối cảnh rộng hơn của mô hình quan hệ/phi quan hệ, giao dịch, ràng buộc toàn vẹn, chỉ mục và vận hành hệ cơ sở dữ liệu.

**Sau bài học, người học có thể:**

- Phân biệt byte, chuỗi văn bản, mã hóa ký tự, Base64 và kiểu BLOB/`BYTEA`.
- Thiết kế bảng lưu tệp trực tiếp trong DBMS hoặc chỉ lưu metadata và khóa đến storage ngoài.
- Giải thích các đánh đổi về giao dịch, chi phí, tốc độ đọc/ghi, mở rộng, sao lưu và phục hồi.
- Xây dựng luồng upload/download có kiểm tra quyền và tính toàn vẹn.
- Nhận diện các lỗi như lưu URL ký tạm vĩnh viễn, mất tệp nhưng còn bản ghi, hoặc lộ tệp qua bucket công khai.

Ví dụ chính: một ứng dụng giáo dục quản lý **ảnh đại diện bài học**, **tệp PDF bài tập**, **video bài giảng**. Các câu lệnh SQL dùng **PostgreSQL** để minh họa; các DBMS khác có kiểu dữ liệu và giới hạn riêng.

## 2. Hiểu đúng dữ liệu nhị phân

### 2.1. Byte và ký tự khác nhau thế nào?

Máy tính lưu nội dung dưới dạng bit, nhóm thành **byte** (8 bit). Một tệp PNG, PDF, ZIP hoặc MP4 là một dãy byte; cách giải thích dãy byte ấy phụ thuộc vào **định dạng tệp**. Còn một cột `TEXT` trong DBMS biểu diễn dữ liệu ký tự theo quy tắc mã hóa và đối chiếu ký tự (*collation*).

Ví dụ:

| Giá trị | Cách hiểu | Lưu ý |
| --- | --- | --- |
| `"Xin chào"` | Chuỗi ký tự Unicode | Có thể chiếm nhiều byte khi mã hóa UTF-8. |
| `0x00 0x01 0x02 0xFF` | Bốn byte thô | Không thể tùy ý coi là văn bản UTF-8 hợp lệ. |
| `"AAEC/w=="` | Chuỗi Base64 của bốn byte trên | Là cách **biểu diễn** byte thành ký tự, không phải định dạng tệp khác. |
| `"report.pdf"` | Tên tệp | Không chứa nội dung PDF. |
| `"files/2026/abc123"` | Khóa vị trí đối tượng trong storage | Là tham chiếu đến nội dung, không phải nội dung. |

**Không nên dùng cột văn bản để lưu byte tùy ý như thể đó là chuỗi UTF-8.** Dữ liệu nhị phân có thể chứa byte 0, byte không hợp lệ theo bảng mã hoặc các tổ hợp không có nghĩa văn bản. Khi cần byte thô, hãy dùng kiểu nhị phân của DBMS hoặc lưu tệp ngoài cơ sở dữ liệu.

### 2.2. BLOB là gì?

**BLOB** là viết tắt của *Binary Large Object*: một khối dữ liệu nhị phân có thể có kích thước lớn. Tùy hệ quản trị:

- PostgreSQL hỗ trợ kiểu **`BYTEA`**; đồng thời có cơ chế **Large Object** riêng, truy cập bằng API và định danh đối tượng. Hai cơ chế này có cách quản lý khác nhau.
- MySQL có các kiểu **`BLOB`**, **`MEDIUMBLOB`**, **`LONGBLOB`** với giới hạn dung lượng khác nhau.
- SQL Server có **`VARBINARY(MAX)`**.
- Các hệ tài liệu có thể lưu dữ liệu nhị phân trực tiếp hoặc dùng cơ chế chia khối/lưu tệp chuyên dụng tùy sản phẩm.

**Không có một giới hạn dung lượng BLOB áp dụng cho mọi DBMS.** Hãy kiểm tra tài liệu theo phiên bản, storage engine và cấu hình. “Kiểu dữ liệu cho phép chứa tệp lớn” cũng chưa chứng minh đây là cách lưu **hiệu quả** cho mọi tệp lớn.

### 2.3. Base64 không phải giải pháp lưu trữ

Khi cần đưa dữ liệu nhị phân qua một giao thức chỉ tiện truyền văn bản (chẳng hạn một trường JSON), ứng dụng có thể mã hóa bằng **Base64**.

Với bốn byte `00 01 02 FF`:

```text
Byte gốc (hex): 00 01 02 FF
Base64:          AAEC/w==
```

Base64 là phép **mã hóa biểu diễn có thể đảo ngược**, không phải mã hóa bảo mật, nén dữ liệu hay thay thế cho storage. Nó làm tăng độ dài dữ liệu lên khoảng **33%** đối với đầu vào đủ lớn (chưa tính bao bọc JSON, HTTP và bộ nhớ tạm). Ví dụ, 3 MiB dữ liệu gốc trở thành khoảng 4 MiB ký tự Base64.

Nếu API thường xuyên truyền video dưới dạng Base64 trong JSON, hệ thống có thể phải cấp thêm bộ nhớ, giải mã và chịu chi phí truyền mạng lớn hơn. Nên cân nhắc **truyền nhị phân trực tiếp** bằng HTTP body/stream, hoặc upload trực tiếp đến storage bằng một đường truyền được cấp quyền.

### 2.4. MIME type không chứng minh nội dung an toàn

Một tệp có thể mang:

- Tên hiển thị: `bai-tap.pdf`.
- MIME type: `application/pdf`.
- Kích thước byte: `184320`.
- Hash nội dung: SHA-256.
- Nội dung byte thực tế.

Tên tệp và MIME do trình duyệt hoặc người dùng gửi lên **có thể bị giả mạo**. Không được kết luận tệp an toàn chỉ vì tên kết thúc bằng `.pdf` hoặc header `Content-Type` nói đó là PDF. Một quy trình nhận tệp cần kiểm tra định dạng theo nội dung, giới hạn kích thước và có thể quét mã độc theo chính sách hệ thống.

## 3. Hai kiểu kiến trúc lưu tệp cơ bản

Có hai phương án chính:

1. **Lưu trong DBMS:** nội dung byte nằm trong bảng hoặc cơ chế large-object do DBMS quản lý; metadata cùng nằm trong CSDL.
2. **Lưu ngoài DBMS:** CSDL giữ metadata và một **khóa tham chiếu**, còn nội dung byte nằm ở file storage hoặc object storage.

```mermaid
flowchart TB
    U["Ứng dụng học tập"] --> A{"Nội dung tệp lưu ở đâu?"}
    A --> B["Phương án A: DBMS"]
    B --> C["Bảng metadata + bytea/BLOB"]
    A --> D["Phương án B: Storage ngoài"]
    D --> E["DBMS: metadata, object_key, status"]
    D --> F["Object storage / file storage: byte tệp"]
    E -. "tham chiếu bằng object_key" .-> F
```

Ở cả hai phương án, cơ sở dữ liệu vẫn có vai trò thiết yếu: xác định **tệp thuộc bài học nào**, ai được truy cập, phiên bản hiện tại, thời điểm upload và các thuộc tính phục vụ tìm kiếm.

**Điều cần nhớ:** lưu nội dung ngoài DBMS **không có nghĩa bỏ cơ sở dữ liệu**; phần quan hệ nghiệp vụ và metadata vẫn cần được lưu nhất quán.

## 4. Phương án A: lưu byte trực tiếp trong cơ sở dữ liệu

### 4.1. Lược đồ ví dụ với `BYTEA`

Để bài viết tự chứa, ta tạo bảng bài học `lessons`, sau đó tạo bảng đính kèm lưu trực tiếp nội dung tệp:

```sql
CREATE TABLE lessons (
    lesson_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title     TEXT NOT NULL
);

CREATE TABLE lesson_files_db (
    file_id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lesson_id          BIGINT NOT NULL
                       REFERENCES lessons(lesson_id),
    original_filename  TEXT NOT NULL,
    content_type       TEXT NOT NULL,
    size_bytes         BIGINT NOT NULL CHECK (size_bytes >= 0),
    sha256_hex         CHAR(64),
    file_data          BYTEA NOT NULL,
    uploaded_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT matching_byte_count
        CHECK (octet_length(file_data) = size_bytes),
    CONSTRAINT valid_sha256_hex
        CHECK (
            sha256_hex IS NULL
            OR sha256_hex ~ '^[0-9a-f]{64}$'
        )
);
```

Giải thích:

| Trường | Ý nghĩa |
| --- | --- |
| `file_id` | ID riêng của tệp, tránh phụ thuộc tên tệp. |
| `lesson_id` | FK nối tệp với bài học. |
| `original_filename` | Tên để hiển thị hoặc tải về; không được tin cậy như đường dẫn máy chủ. |
| `content_type` | Loại nội dung đã được hệ thống xác định/kiểm tra. |
| `size_bytes` | Kích thước byte; có thể kiểm tra bằng `octet_length` trong DBMS. |
| `sha256_hex` | Giá trị băm SHA-256 dạng hex nếu ứng dụng có tính và xác minh. |
| `file_data` | Nội dung nhị phân thực sự. |
| `uploaded_at` | Thời gian lưu bản ghi. |

**Lưu ý về ràng buộc:** `valid_sha256_hex` chỉ kiểm tra **định dạng 64 ký tự hex**; nó **không** chứng minh hash đúng với `file_data`. Muốn bảo đảm nội dung khớp, hệ thống phải tự tính hash đáng tin cậy và so sánh, hoặc sử dụng hàm và cơ chế kiểm tra cụ thể của DBMS.

### 4.2. Ghi và đọc dữ liệu nhị phân

Ví dụ ghi một nội dung byte nhỏ để quan sát cú pháp; đây là **dữ liệu thử nghiệm**, không phải một tệp PDF/ảnh hoàn chỉnh:

```sql
INSERT INTO lessons (title)
VALUES ('Giới thiệu cơ sở dữ liệu')
RETURNING lesson_id;

-- Giả sử lesson_id vừa nhận là 1.
INSERT INTO lesson_files_db (
    lesson_id, original_filename, content_type,
    size_bytes, file_data
)
VALUES (
    1, 'sample.bin', 'application/octet-stream',
    4, decode('000102ff', 'hex')
);
```

Hàm `decode(..., 'hex')` của PostgreSQL chuyển chuỗi hex thành `BYTEA`. Khi đọc, có thể xem kích thước và biểu diễn hex:

```sql
SELECT
    file_id,
    original_filename,
    size_bytes,
    encode(file_data, 'hex') AS content_hex
FROM lesson_files_db
WHERE lesson_id = 1;
```

Giá trị `content_hex` sẽ là `000102ff`. Trong ứng dụng thật, hãy dùng **truy vấn tham số hóa** để truyền byte, có thể streaming hoặc cơ chế API thích hợp; tránh tự ghép hàng triệu byte vào chuỗi SQL bằng tay.

**Không phải mọi truy vấn đều cần lấy BLOB.** Khi hiển thị danh sách file, chỉ truy vấn metadata:

```sql
SELECT
    file_id, lesson_id, original_filename,
    content_type, size_bytes, uploaded_at
FROM lesson_files_db
WHERE lesson_id = 1
ORDER BY uploaded_at DESC;
```

Chọn riêng các cột metadata giúp tránh việc ứng dụng phải nhận và giữ nội dung byte khi không cần thiết. Tuy nhiên, cách DBMS truy cập dữ liệu nền vẫn tùy storage engine và kế hoạch truy vấn.

### 4.3. Lợi ích của việc lưu tệp trong DBMS

- **Giao dịch cùng dữ liệu nghiệp vụ:** Khi cập nhật metadata và byte trong cùng một cơ sở dữ liệu có giao dịch, có thể áp dụng chúng như một đơn vị nguyên tử.
- **Quan hệ và ràng buộc rõ ràng:** FK đảm bảo tệp gắn với bài học hiện có; khóa chính, `CHECK` và phân quyền do DBMS cung cấp.
- **Một nơi quản lý phiên bản backup/restore:** Nếu backup toàn bộ CSDL bao gồm BLOB, nội dung byte và metadata có thể được khôi phục theo cùng kế hoạch, miễn là quy trình backup nhất quán và được kiểm thử.
- **Ứng dụng đơn giản hơn trong phạm vi nhỏ:** Không phải tự phối hợp hai dịch vụ lưu trữ để tạo một file mới.

Cách này thường phù hợp với **tệp nhỏ, số lượng vừa phải, nhu cầu giao dịch chặt** và khi tổ chức đã có hạ tầng DBMS đáp ứng tốt.

### 4.4. Chi phí và hạn chế

- **Dung lượng CSDL tăng:** backup, restore, replication, migration và một số thao tác bảo trì có thể cần nhiều thời gian hoặc không gian hơn.
- **Áp lực I/O và truyền mạng:** tải video lớn từ DBMS có thể chiếm băng thông, kết nối và tài nguyên vốn dành cho truy vấn nghiệp vụ.
- **Không tự động phân phối tốt cho người dùng ở xa:** cần thiết kế endpoint phục vụ file, cache hoặc CDN nếu truy cập đa vùng.
- **Giới hạn và đặc tính storage engine:** tệp rất lớn có thể đụng giới hạn cột/hàng/giao thức hoặc gây chi phí bộ nhớ và xử lý.
- **Tách truy cập khó hơn:** quyền đọc metadata và quyền tải byte cần được thiết kế cẩn thận, nhất là dữ liệu cá nhân.

PostgreSQL có cơ chế **TOAST** để quản lý các giá trị cột lớn theo cách riêng của engine; đây không phải lời hứa rằng lưu mọi video trong `BYTEA` đều tối ưu. Với tệp rất lớn, cần đánh giá kiến trúc thay vì mặc định rằng một cột nhị phân giải quyết được toàn bộ yêu cầu.

## 5. Phương án B: lưu tệp bên ngoài, giữ metadata trong DBMS

### 5.1. Metadata và nội dung nằm ở hai nơi

Ví dụ lưu video bài học trong object storage:

```text
Bản ghi trong DB:
  file_id           = "7f8c..."
  lesson_id         = 42
  original_filename = "gioi-thieu.mp4"
  object_key        = "lessons/42/7f8c.../original"
  size_bytes        = 235929600
  content_type      = "video/mp4"
  status            = "READY"

Đối tượng trong storage:
  key               = "lessons/42/7f8c.../original"
  content           = <dãy byte thực của video>
```

**`object_key` là định danh vị trí ổn định bên trong vùng lưu trữ đã cấu hình**, không phải URL cấp quyền truy cập tạm thời. Một URL tải xuống có chữ ký (*presigned/signed URL*) thường **hết hạn** và không nên lưu như đường dẫn bền vững trong bản ghi metadata.

File storage thông thường có thể dùng đường dẫn trên hệ thống tệp, ví dụ một thư mục mạng; object storage thường thao tác theo **bucket/container + object key** qua API. Hai cách có đặc tính chia sẻ, quyền và vận hành khác nhau, nhưng cùng chung nguyên tắc: DBMS giữ quan hệ nghiệp vụ, hệ lưu trữ ngoài giữ byte.

### 5.2. Thiết kế bảng metadata mẫu

Sử dụng bảng `lessons` đã tạo ở phần trước, ta có thể lưu metadata cho tệp ở storage ngoài:

```sql
CREATE TABLE lesson_files_external (
    file_id            UUID PRIMARY KEY,
    lesson_id          BIGINT NOT NULL
                       REFERENCES lessons(lesson_id),
    original_filename  TEXT NOT NULL,
    content_type       TEXT,
    size_bytes         BIGINT CHECK (size_bytes >= 0),
    sha256_hex         CHAR(64),
    object_key         TEXT NOT NULL UNIQUE,
    object_version     TEXT,
    status             TEXT NOT NULL DEFAULT 'PENDING'
                       CHECK (status IN (
                           'PENDING', 'VERIFYING', 'READY',
                           'FAILED', 'DELETING'
                       )),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ready_at           TIMESTAMPTZ,
    CONSTRAINT external_file_hash_format
        CHECK (
            sha256_hex IS NULL
            OR sha256_hex ~ '^[0-9a-f]{64}$'
        ),
    CONSTRAINT ready_file_has_metadata
        CHECK (
            status <> 'READY'
            OR (
                size_bytes IS NOT NULL
                AND content_type IS NOT NULL
                AND sha256_hex IS NOT NULL
                AND ready_at IS NOT NULL
            )
        )
);

CREATE INDEX idx_lesson_files_external_lesson_status
    ON lesson_files_external (lesson_id, status);
```

Định danh `file_id` kiểu UUID được ứng dụng tạo trước khi ghi; không phụ thuộc một extension tạo UUID cụ thể. `object_key` nên được hệ thống sinh ra với khả năng chống đoán/trùng phù hợp, thay vì dùng trực tiếp `original_filename` do người dùng nhập.

Trường `status` cho phép phân biệt tệp **đang chờ tải** với tệp **đã sẵn sàng**. Nếu chỉ ghi một hàng metadata rồi lập tức hiển thị cho mọi người, người dùng có thể gặp tình trạng DBMS chỉ đến tệp chưa được upload hoặc chưa qua kiểm tra.

**Giới hạn của lược đồ này:** Các ràng buộc kiểm tra tính hợp lệ của metadata, **không kiểm tra được object thật sự có tồn tại hoặc có hash đúng trong storage hay không**. Việc xác minh giữa hai hệ thống phải do luồng ứng dụng và cơ chế kiểm tra riêng đảm nhiệm.

### 5.3. Sơ đồ luồng upload có kiểm tra

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as API ứng dụng
    participant DB as DBMS metadata
    participant OS as Object storage
    U->>API: Yêu cầu upload (tên, loại, kích thước dự kiến)
    API->>API: Xác thực, kiểm tra quyền và hạn mức
    API->>DB: Tạo file_id, object_key, status=PENDING
    DB-->>API: Lưu metadata
    API-->>U: Trả thông tin upload có thời hạn
    U->>OS: Upload byte theo quyền được cấp
    OS-->>U: Kết quả tải dữ liệu
    U->>API: Báo upload hoàn tất
    API->>OS: Kiểm tra object, kích thước, checksum / nội dung
    API->>API: Kiểm tra định dạng, quét theo chính sách
    API->>DB: Chuyển status=READY và ghi metadata đã xác minh
    DB-->>API: Ghi thành công
    API-->>U: File sẵn sàng
```

**Các bước thực tế nên có:**

1. **Khởi tạo:** API xác thực người dùng, kiểm tra quyền thêm tài liệu cho bài học, hạn mức tệp và loại nội dung cho phép; tự tạo `file_id` cùng `object_key`.
2. **Đăng ký metadata:** DBMS ghi trạng thái `PENDING` để theo dõi tiến độ. Yêu cầu lặp có thể được gắn một **idempotency key** để không tạo nhiều bản ghi ngoài ý muốn.
3. **Tải byte:** API cấp quyền upload ngắn hạn và giới hạn đúng vị trí, thao tác, điều kiện cho phép; client upload trực tiếp đến storage hoặc đi qua API tùy kiến trúc.
4. **Xác minh:** Hệ thống kiểm tra object tồn tại, kích thước, hash/định dạng thực tế và quét mã độc khi cần. **Chỉ đọc metadata do chính người dùng cung cấp không đủ để xác minh toàn vẹn.** Với tải nhiều phần, không mặc định ETag là MD5 của cả tệp.
5. **Công bố:** Sau khi kiểm tra đạt, đổi trạng thái sang `READY` và mới cho phép luồng đọc bình thường. Nếu thất bại, ghi `FAILED` hoặc giữ trạng thái chờ xử lý lại theo chính sách.
6. **Dọn dẹp:** Dùng công việc định kỳ để xóa các upload bỏ dở và object không còn tham chiếu, với độ trễ an toàn, quyền và nhật ký thích hợp.

Tùy dịch vụ storage, việc xác minh checksum có thể do hệ thống lưu trữ tự tính và đối chiếu theo cơ chế hỗ trợ, hoặc ứng dụng phải đọc/stream nội dung để tính lại. Chính sách này cần được xác định rõ trước khi coi tệp là hợp lệ.

### 5.4. Download cần kiểm tra quyền trước khi trao URL

Một luồng đọc điển hình:

1. Người dùng yêu cầu tải tệp theo `file_id`, không trực tiếp truyền đường dẫn filesystem tùy ý.
2. API tra metadata, kiểm tra `status = 'READY'` và **quyền truy cập** vào bài học/tệp.
3. API tạo URL tải có chữ ký và thời hạn ngắn hoặc tự streaming tệp đến client.
4. Client tải nội dung; hệ thống ghi nhận hoạt động khi cần cho vận hành và kiểm toán.

**Signed URL thường có tính chất như một vé truy cập tạm thời:** người sở hữu URL có thể sử dụng nó trong phạm vi và thời hạn còn hiệu lực. Vì vậy không gửi vào log công khai, không đưa vào các nơi dễ bị chia sẻ ngoài ý muốn, và chỉ cấp sau khi xác thực, phân quyền. Không nên coi việc object có tên khó đoán là đủ để bảo vệ nội dung.

## 6. Khác biệt lớn: giao dịch không tự trải qua hai hệ thống

Trong cách lưu BLOB trực tiếp, một giao dịch DBMS có thể thay đổi cả metadata và byte như một đơn vị. Khi byte nằm ở object storage, một lệnh `COMMIT` trên DBMS **không thể tự bảo đảm** việc ghi/xóa object ở dịch vụ khác cùng được hoàn tất.

Ví dụ:

- **Trường hợp A:** upload object thành công nhưng ghi metadata `READY` thất bại → object tồn tại nhưng chưa có bản ghi công bố.
- **Trường hợp B:** metadata đã `READY` trước khi upload hoàn tất → người dùng thấy link tới tệp chưa có.
- **Trường hợp C:** xóa metadata trước nhưng thao tác xóa object thất bại → object bị bỏ quên, tiếp tục tính phí lưu trữ.
- **Trường hợp D:** xóa object trước nhưng cập nhật DBMS thất bại → bản ghi vẫn trỏ đến dữ liệu đã mất.

Đây là vấn đề **nhất quán liên hệ thống**. Cách khắc phục thường là một **quy trình nhiều bước có trạng thái**, cho phép thử lại an toàn và đối soát, thay vì giả định giao dịch SQL bao trùm luôn dịch vụ storage.

### 6.1. Máy trạng thái upload và xóa

```mermaid
stateDiagram-v2
    [*] --> PENDING: Tạo metadata
    PENDING --> VERIFYING: Tải xong / bắt đầu xác minh
    VERIFYING --> READY: Kiểm tra đạt
    PENDING --> FAILED: Quá hạn / lỗi
    VERIFYING --> FAILED: Kiểm tra không đạt
    FAILED --> PENDING: Thử lại có kiểm soát
    READY --> DELETING: Yêu cầu xóa hợp lệ
    DELETING --> [*]: Object và metadata được dọn
```

Quy trình trên là **mẫu thiết kế**, không tự xuất hiện khi chỉ tạo cột `status`. Ứng dụng cần kiểm tra các chuyển trạng thái hợp lệ và bảo đảm không có hai worker cùng thực hiện cùng một công việc gây kết quả trái ngược.

### 6.2. Xóa an toàn và xử lý object mồ côi

Một quy trình xóa có thể gồm:

1. Ghi `DELETING` trong DBMS và ngăn cấp URL tải mới.
2. Đưa yêu cầu xóa object vào cơ chế công việc bền vững (ví dụ **transactional outbox** được ghi trong cùng giao dịch với trạng thái).
3. Worker thử xóa object. Nếu thất bại, thử lại với cùng `file_id`/`object_key`.
4. Sau khi object được xác nhận đã bị xóa hoặc không còn tồn tại, xóa metadata hoặc giữ bản ghi trạng thái đã xóa theo chính sách kiểm toán.
5. Chạy đối soát định kỳ để phát hiện metadata thiếu object và object không còn metadata.

Không nên dọn object chỉ vì vừa không tìm thấy nó trong một truy vấn tạm thời nếu còn upload đang chạy, phiên bản cũ được giữ để khôi phục hoặc chính sách retention. Ngoài ra, **versioning** của object storage có thể khiến lệnh xóa không đồng nghĩa giải phóng ngay mọi phiên bản và chi phí.

## 7. Khi nào nên lưu trong DBMS, khi nào nên lưu ngoài?

| Tiêu chí | Lưu nội dung **trong DBMS** | Lưu nội dung **ngoài DBMS** |
| --- | --- | --- |
| Khả năng cập nhật metadata và byte | Có thể cùng một giao dịch DBMS | Phải phối hợp DBMS + storage bằng workflow |
| Độ đơn giản khi bắt đầu | Có thể đơn giản với file nhỏ, ít lưu lượng | Phải quản lý object key, quyền, trạng thái, dọn dẹp |
| Backup/restore | Nội dung có thể đi cùng backup CSDL | Cần phối hợp backup/versioning cho cả DBMS và object |
| Dung lượng CSDL | Tăng theo số byte file | Chủ yếu giữ metadata |
| Phân phối tệp lớn | DBMS/API có thể bị tăng tải | Storage/CDN thường thuận lợi hơn cho byte lớn và lượt tải cao |
| Mở rộng dung lượng | Phụ thuộc khả năng và chi phí mở rộng DBMS | Object storage thường thuận lợi hơn khi số byte tăng lớn |
| Chi phí | Cần tính DB storage, log, replication và backup | Cần tính storage, request, egress/CDN và quản lý vòng đời |
| Bảo mật | Tích hợp quyền DBMS/API; vẫn cần kiểm tra quyền tải | Cần phối hợp DBMS, storage policy, signed URL, audit |
| Khả năng truy vấn | Dễ truy vấn metadata; tìm trong nội dung cần xử lý riêng | DBMS vẫn truy vấn metadata; nội dung cần đọc từ storage |
| Phù hợp phổ biến | File nhỏ, mật độ thấp, yêu cầu giao dịch chặt | PDF lớn, ảnh nhiều, video, tài nguyên phân phối rộng |

**Không có ngưỡng kích thước cố định** (ví dụ “cứ lớn hơn 1 MB phải lưu ngoài”) đúng cho mọi hệ thống. Nên quyết định bằng workload, khả năng vận hành và giới hạn DBMS/storage thực tế.

### 7.1. Chọn theo từng loại tệp trong ứng dụng học tập

| Trường hợp | Lựa chọn khởi đầu gợi ý | Lý do |
| --- | --- | --- |
| Biểu tượng nhỏ, số lượng ít, chỉ dùng nội bộ | Có thể dùng BLOB trong DBMS | Đơn giản, giao dịch cùng metadata nếu có lợi |
| Ảnh đại diện và ảnh minh họa có nhiều lượt xem | Thường dùng object storage + CDN khi quy mô tăng | Phân phối và cache hiệu quả, tách tải khỏi DBMS |
| PDF bài tập thường vài đến hàng chục MB | Thường dùng object storage + metadata DBMS | Dễ streaming/download, quản lý quyền và phiên bản |
| Video bài giảng dài | Object storage và giải pháp phân phối/phát video phù hợp | Kích thước lớn, yêu cầu truyền theo dải byte, nhiều người xem |
| File cấu hình nhị phân nhỏ cần thay đổi cùng một bản ghi | Có thể dùng BLOB trong DBMS | Cần tính nguyên tử và mức đồng bộ cao |
| File do người dùng upload cần quét trước khi công bố | Storage riêng cho vùng chờ + trạng thái xác minh | Tách dữ liệu chưa tin cậy khỏi nội dung công khai |

Đây là gợi ý kiến trúc, cần kiểm chứng bằng các phép đo và yêu cầu bảo mật cụ thể.

## 8. Dung lượng, băng thông và chi phí: tính thử

Giả sử nền tảng có **100.000 bài học**, mỗi bài có 1 tệp PDF trung bình **5 MiB**. Dung lượng nội dung thô ước tính:

\[
100{,}000 \times 5\ \text{MiB} = 500{,}000\ \text{MiB} \approx 488.3\ \text{GiB}.
\]

Chưa tính overhead của hệ thống tệp/DBMS, bản sao, log, backup, phiên bản và những tệp khác. Nếu cùng nội dung được lưu qua API dưới dạng Base64, kích thước biểu diễn của chúng trước khi truyền có thể tăng khoảng một phần ba.

Giả sử sau đó có **200.000 lượt tải**, mỗi lượt đọc 5 MiB, tổng dữ liệu trả về khoảng **976.6 GiB** trước các overhead và cơ chế cache.

Bảng dự toán phải tính đủ:

| Nguồn chi phí | Khi lưu trong DBMS | Khi lưu ngoài DBMS |
| --- | --- | --- |
| Nội dung gốc | Dung lượng bảng/large objects | Dung lượng object/file storage |
| Bản sao và độ bền | DB replication, WAL/log, backup | Storage redundancy/versioning, backup tùy chính sách |
| Ghi | I/O và log của DBMS | Request upload, metadata trong DBMS, kiểm tra/scan |
| Đọc/tải | Băng thông DBMS → API/client, cache ngoài nếu có | Request download, egress, CDN, streaming |
| Vận hành | Backup/restore CSDL lớn, bảo trì bảng | Quản lý bucket, quyền, vòng đời, đối soát 2 hệ thống |

Không thể kết luận phương án nào **rẻ hơn** chỉ từ tổng dung lượng. Giá phụ thuộc nhà cung cấp, loại storage, số lần truy cập, truyền dữ liệu ra ngoài, mức sao chép, chính sách backup và hiệu năng mục tiêu.

### 8.1. Streaming và range request

Khi người dùng tải video hoặc tệp lớn, phương thức trả toàn bộ byte vào RAM rồi mới gửi có thể làm ứng dụng tốn bộ nhớ. Kỹ thuật **streaming** gửi dữ liệu theo từng phần, giữ mức sử dụng bộ nhớ ổn định hơn.

HTTP **Range request** cho phép client yêu cầu một đoạn byte để tiếp tục tải hoặc tua video, nếu server/storage hỗ trợ đúng. Điều đó không tự giúp một tệp trở nên an toàn; vẫn cần xác thực quyền tải, giới hạn lưu lượng và chống lạm dụng.

### 8.2. Metadata và chỉ mục

Tệp được quản lý qua các trường như `lesson_id`, `created_at`, `status`, `content_type`. Hãy tạo chỉ mục trên **điều kiện truy vấn thực tế**, ví dụ:

```sql
-- Danh sách các tệp đã sẵn sàng thuộc một bài học.
CREATE INDEX idx_external_files_ready_by_lesson
    ON lesson_files_external (lesson_id, created_at DESC)
    WHERE status = 'READY';
```

Truy vấn sau có thể tận dụng chỉ mục tùy kế hoạch thực thi:

```sql
SELECT file_id, original_filename, content_type,
       size_bytes, created_at
FROM lesson_files_external
WHERE lesson_id = 42
  AND status = 'READY'
ORDER BY created_at DESC;
```

Không nên tạo chỉ mục B-tree trên toàn bộ nội dung BLOB chỉ với hy vọng tìm kiếm được “tất cả nội dung của PDF”. Muốn tìm kiếm văn bản trong PDF, thường cần **trích xuất nội dung** rồi xây dựng chỉ mục tìm kiếm phù hợp trong một hệ thống phục vụ truy vấn.

## 9. Tính toàn vẹn của nội dung, hash và phiên bản

### 9.1. Hash SHA-256 để làm gì?

Hash nội dung tạo một giá trị đại diện cho dãy byte. Với SHA-256, hệ thống có thể:

- Kiểm tra tệp tải lên và tệp đã lưu có trùng byte dự kiến không.
- Phát hiện thay đổi ngoài ý muốn bằng cách tính lại và so sánh.
- Hỗ trợ phát hiện nội dung trùng lặp khi kết hợp kích thước và kiểm tra theo chính sách.

Nhưng **hash không tự xác nhận ai tạo tệp, không xác định tệp sạch mã độc và không thay thế chữ ký số**. Nếu nguồn cung cấp hash cũng không đáng tin, việc hai giá trị khớp chưa đủ chứng minh tệp đúng với nguồn gốc đã tuyên bố.

Ví dụ mã giả:

```text
// Hàm upload này vừa truyền từng chunk vừa tính SHA-256 trên cùng luồng.
upload_ok, expected_hash = upload_stream_and_compute_sha256(
    storage, object_key, client_stream
)

stored_hash = verify_hash_from_trusted_storage_or_readback(object_key)

if upload_ok and stored_hash == expected_hash and content_checks_passed:
    database.mark_ready(file_id, size_bytes, stored_hash)
else:
    database.mark_failed(file_id)
```

Đây là cách diễn đạt logic. Khi triển khai thật, phải xác định rõ khi nào hash được tính, ai chịu trách nhiệm xác minh và cơ chế cụ thể của storage. Không được gán nhãn “đã kiểm tra” chỉ vì ứng dụng đọc lại một trường checksum do client tự khai.

### 9.2. Deduplication có lợi nhưng không miễn phí

Nếu nhiều người tải lên đúng cùng một tệp, hệ thống có thể muốn lưu một bản byte và nhiều bản ghi metadata tham chiếu tới nó. Lúc này cần phân biệt:

- **Logical file:** tệp gắn với một người học/bài học, có quyền và tên riêng.
- **Physical object:** khối byte thực được lưu một lần.

Một physical object có thể được nhiều logical file tham chiếu. Khi xóa một logical file, **không được xóa vật lý** nếu vẫn còn logical file khác dùng chung. Cần chiến lược đếm tham chiếu hoặc cơ chế thu gom an toàn; xử lý đua tranh và các chính sách retention cũng phải rõ.

Không dùng hash làm quyền truy cập: **biết hash không có nghĩa được tải file**. Việc lộ cấu trúc hoặc kết quả kiểm tra trùng có thể làm rò rỉ thông tin nhạy cảm nếu áp dụng dedup không phù hợp giữa các nhóm người dùng.

### 9.3. Phiên bản và tính bất biến

Giả sử giáo viên thay PDF `de-bai.pdf` bằng một bản sửa lỗi. Hai lựa chọn:

1. **Ghi đè cùng `object_key`:** dễ triển khai nhưng có rủi ro CDN/cache hoặc client nhìn thấy nội dung cũ và khó đối chiếu lịch sử.
2. **Mỗi phiên bản có object key riêng:** metadata chỉ phiên bản hiện hành; bản cũ lưu theo chính sách retention. Dễ truy vết, rollback và kiểm tra hash hơn.

Nếu storage có **object versioning**, cần hiểu version ID và hành vi xóa phiên bản theo cơ chế nhà cung cấp. Không phải mọi bucket hay filesystem đều có phiên bản tự động.

Với hệ thống tài liệu học tập yêu cầu biết “học viên đã tải phiên bản nào”, một bảng `file_versions` hoặc thiết kế tương đương giúp giữ lịch sử rõ ràng hơn so với chỉ ghi đè dữ liệu.

## 10. Bảo mật tệp là một phần của thiết kế dữ liệu

Tệp upload là đầu vào **không đáng tin cậy**. Dù nội dung nằm ở BLOB hay object storage, cần bảo vệ những điểm sau:

| Rủi ro | Biện pháp |
| --- | --- |
| Người học xem tệp không được phép | Kiểm tra quyền tại API trước khi đọc BLOB/cấp URL |
| Bucket/file directory công khai ngoài ý muốn | Mặc định private, quyền tối thiểu, kiểm thử chính sách truy cập |
| Tên tệp chứa đường dẫn độc hại như `../secret` | Sinh tên/khóa lưu trữ độc lập; không ghép trực tiếp filename vào đường dẫn |
| Upload giả MIME, mã độc, nội dung hoạt động | Kiểm tra magic bytes/định dạng, giới hạn loại và dung lượng, scan khi cần, phân phối với header phù hợp |
| Script được mở như HTML ngoài ý muốn | Phục vụ qua domain an toàn; dùng `Content-Disposition` và `X-Content-Type-Options: nosniff` theo loại tệp |
| URL tải có chữ ký bị rò rỉ | TTL ngắn, chỉ cấp khi được phép, không log giá trị nhạy cảm |
| Dữ liệu cá nhân nằm trong file | Mã hóa khi truyền/lưu theo chính sách, ghi nhận truy cập, retention/xóa phù hợp |
| File quá lớn, quá nhiều upload | Hạn mức kích thước, số lượng, tốc độ, dung lượng theo người dùng và kiểm soát chi phí |

**Không lấy tên tệp hoặc đường dẫn client làm bằng chứng quyền sở hữu.** Nên dùng `file_id` do hệ thống quản lý, liên kết với `lesson_id` và người dùng/nhóm có quyền trong DBMS. Storage chỉ phục vụ đối tượng theo chính sách truy cập đã được API cấp.

Với nội dung nhạy cảm, cần cân nhắc phân tách môi trường lưu tạm (*quarantine*) và vùng công bố, quyền dịch vụ quét tệp, cách lưu kết quả quét cùng phiên bản nội dung, và việc từ chối phục vụ file đang `PENDING`/`VERIFYING`.

## 11. Backup, phục hồi và vòng đời dữ liệu

### 11.1. Khi tệp ở trong DBMS

Một backup nhất quán của DBMS có thể bao gồm metadata và byte trong cùng mốc phục hồi. Nhưng phải tính:

- Dung lượng backup lớn hơn khi chứa nhiều tệp.
- Thời gian restore có thể dài hơn.
- Log/replica có thể phải chuyển các thay đổi byte lớn.
- Khả năng khôi phục theo thời điểm phụ thuộc cơ chế và cấu hình backup/log.

**Backup tạo được không đồng nghĩa khôi phục được.** Phải thử restore thực tế và kiểm tra nội dung byte.

### 11.2. Khi tệp ở ngoài DBMS

Phải có **kế hoạch phục hồi hai phía**:

- Backup/khôi phục **metadata DBMS** (ID, khóa, quyền, phiên bản, trạng thái).
- Backup hoặc cơ chế độ bền/phiên bản/khôi phục phù hợp cho **object/file storage**.
- Đảm bảo hai phần có thể đối chiếu khi phục hồi cùng mốc.
- Kiểm tra khả năng khôi phục object từ khóa được lưu trong DBMS.

Ví dụ metadata được restore về 09:00 nhưng object storage vẫn ở trạng thái 11:00. Một số object từng có lúc 09:00 có thể đã bị xóa hoặc bị ghi đè. Cần chính sách versioning, giữ bản cũ, snapshot phối hợp hoặc tái đối soát phù hợp.

**Replication không thay backup.** Thao tác xóa nhầm có thể lan sang replica. Với file ngoài DBMS, bản sao theo hạ tầng lưu trữ cũng không tự ngăn việc xóa nhầm đã được xác nhận hợp lệ.

### 11.3. Vòng đời và lưu trữ nhiều lớp

File có thể trải qua các giai đoạn:

- Mới upload, được truy cập thường xuyên.
- Ít truy cập sau một thời gian.
- Được lưu lâu dài theo yêu cầu học thuật, pháp lý hoặc kiểm toán.
- Hết thời hạn và đủ điều kiện xóa.

Object storage thường cung cấp các lớp lưu trữ với giá và thời gian truy cập/khôi phục khác nhau. Chuyển tệp ít truy cập sang lớp lạnh có thể tiết kiệm chi phí, nhưng truy xuất chậm hoặc mất phí khôi phục. Phải đặt chính sách theo loại dữ liệu và yêu cầu sử dụng; không chuyển tệp đang được học thường xuyên vào lớp lưu trữ phải chờ phục hồi.

### 11.4. Giám sát các chỉ số thiết thực

| Chỉ số | Ý nghĩa vận hành |
| --- | --- |
| Tổng byte và số tệp theo loại | Dự báo dung lượng, chi phí, tăng trưởng |
| P95/P99 thời gian upload và download | Đánh giá trải nghiệm người dùng |
| Tỷ lệ upload `PENDING` quá hạn | Phát hiện tệp bị bỏ dở hoặc quy trình kẹt |
| Tỷ lệ `VERIFYING` thất bại | Theo dõi lỗi định dạng, checksum, quét nội dung |
| Metadata tham chiếu object không tồn tại | Phát hiện mất dữ liệu hoặc lỗi quy trình |
| Object không có metadata hợp lệ | Phát hiện lưu trữ mồ côi và chi phí thừa |
| Chi phí request/egress và hiệu quả CDN | Tìm điểm nghẽn tài chính và hiệu năng |
| Kết quả diễn tập restore | Xác nhận backup dùng được theo mục tiêu RPO/RTO |

Đừng chỉ theo dõi dung lượng đĩa. Một hệ thống có hàng triệu object nhỏ có thể gặp chi phí request và quản lý cao, còn hệ thống video cần giám sát lưu lượng, cache và chính sách egress.

## 12. Quy trình ra quyết định: không chỉ nhìn kích thước tệp

Trước khi chọn phương án, hãy xác định:

1. **Kích thước và số lượng:** trung bình, cực đại, tốc độ tăng và phân bố kích thước.
2. **Mẫu truy cập:** đọc nhiều hay ghi nhiều, tải trọn tệp hay xem từng đoạn, có cần CDN không?
3. **Ranh giới giao dịch:** metadata và nội dung phải commit cùng nhau đến mức nào?
4. **Mức độ quan trọng:** mất tệp sẽ gây hậu quả gì, mục tiêu RPO/RTO là bao nhiêu?
5. **Bảo mật và quyền:** ai được tải, có dữ liệu nhạy cảm, có quét file và retention không?
6. **Khả năng vận hành:** nhóm có thể quản lý hai hệ thống và quy trình dọn/đối soát không?
7. **Chi phí toàn phần:** DB storage/log/backup so với object request/egress/CDN và công sức vận hành.

Sơ đồ hỗ trợ quyết định ban đầu:

```mermaid
flowchart TD
    A["Cần lưu nội dung byte của tệp"] --> B{"Tệp nhỏ, số lượng hạn chế, cần commit cùng dữ liệu nghiệp vụ?"}
    B -->|"Có"| C["Cân nhắc BLOB/BYTEA trong DBMS"]
    B -->|"Không / chưa chắc"| D{"Tệp lớn, nhiều lượt tải, cần CDN/streaming/mở rộng?"}
    D -->|"Có"| E["Ưu tiên storage ngoài + metadata DBMS"]
    D -->|"Không"| F["Đo workload, backup/restore và chi phí của cả hai"]
    C --> F
    E --> G["Thiết kế trạng thái upload, xác minh, quyền, đối soát và xóa"]
    F --> H["Chọn dựa trên cam kết nghiệp vụ và phép đo"]
    G --> H
```

Kết quả không nhất thiết là một lựa chọn duy nhất cho toàn nền tảng: ảnh nhỏ có thể lưu trong DBMS, trong khi PDF và video dùng object storage. Quan trọng là **quy tắc quản lý tệp nhất quán và được ghi rõ** để ứng dụng biết nơi đọc, cách kiểm tra quyền và cách xử lý lỗi.

## 13. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Ghi byte thô vào cột `TEXT` | Lỗi mã hóa, dữ liệu bị biến đổi | Dùng BLOB/`BYTEA` hoặc tệp ngoài |
| Lưu Base64 vì nghĩ đó là nén hoặc mã hóa bảo mật | Tăng kích thước, không bảo vệ nội dung | Dùng truyền byte phù hợp, bảo mật qua quyền/mã hóa |
| Dùng tên file người dùng làm `object_key` | Trùng tên, path traversal, khó đổi tên | Sinh ID/khóa lưu trữ độc lập |
| Lưu signed URL vào DB như địa chỉ vĩnh viễn | URL hết hạn hoặc rò quyền | Lưu object key ổn định, cấp URL khi cần |
| Ghi `READY` trước khi file được xác minh | Tải phải file thiếu/sai hoặc độc hại | Quy trình `PENDING → VERIFYING → READY` |
| Giả định SQL transaction bao trùm object storage | Metadata và object lệch nhau sau lỗi | Workflow, retry, outbox/đối soát |
| Xóa metadata rồi quên xóa file | Object mồ côi, phát sinh chi phí | Đánh dấu xóa, worker dọn và đối soát |
| Cho bucket công khai vì dễ chia sẻ | Lộ tài liệu học tập hoặc dữ liệu riêng tư | Private, API kiểm tra quyền và signed URL ngắn hạn |
| Backup DBMS nhưng quên object storage | Restore có bản ghi nhưng mất nội dung | Kế hoạch backup/restore phối hợp |
| Lưu video khổng lồ trong DB mà không đo | Tải DBMS, backup và replication lớn | Kiểm thử hoặc dùng object storage/CDN |
| Coi hash đúng định dạng là đã xác minh dữ liệu | Nội dung bị thay mà hệ thống không phát hiện | Tính/đối chiếu hash từ nguồn đáng tin cậy |
| Dùng BLOB/URL trực tiếp trong `SELECT *` danh sách | Tăng dữ liệu đọc và truyền không cần thiết | Truy vấn metadata và tải nội dung theo nhu cầu |

## 14. Bài tập vận dụng

### Bài 1 — Chọn nơi lưu

Một nền tảng học tập có: (a) 50 biểu tượng nhỏ, mỗi biểu tượng 8 KiB; (b) 20.000 tệp PDF trung bình 12 MiB; (c) 800 video bài giảng trung bình 450 MiB.

**Yêu cầu:** Đề xuất cách lưu byte, cách quản lý metadata và những yếu tố cần đo trước khi chốt.

**Gợi ý:** Biểu tượng nhỏ có thể dùng BLOB nếu cần triển khai đơn giản; PDF và đặc biệt video thường thích hợp với object storage + metadata trong DBMS, có kiểm tra quyền, streaming/CDN khi cần. Cần đo lưu lượng tải, chi phí egress, chi phí DBMS, backup/restore và khả năng vận hành.

### Bài 2 — Vì sao Base64 gây tốn kém?

API nhận một file 9 MiB và chuyển nó thành trường Base64 trong JSON trước khi chuyển tiếp. Bỏ qua overhead khác, kích thước biểu diễn Base64 gần bao nhiêu MiB?

**Gợi ý:** Khoảng 12 MiB, tức tăng gần 3 MiB (một phần ba). Vẫn cần thêm tài nguyên để mã hóa/giải mã và xử lý JSON.

### Bài 3 — Metadata đã có nhưng object chưa có

API tạo metadata `status = 'READY'` rồi mới yêu cầu client upload video. Mạng lỗi khiến upload không thành công. Người dùng khác bấm vào video và gặp lỗi.

**Yêu cầu:** Chỉ ra nguyên nhân kiến trúc và đề xuất luồng sửa.

**Gợi ý:** Trạng thái `READY` được công bố quá sớm. Tạo `PENDING`, tải file, xác minh hash/kích thước/định dạng rồi mới chuyển `READY`; thêm retry và dọn upload bỏ dở.

### Bài 4 — Xóa tài liệu có phiên bản

Giáo viên thay tài liệu `de-bai.pdf` ba lần trong tháng. Một học viên khiếu nại rằng đề đã thay sau lúc nộp.

**Yêu cầu:** Làm sao xác định học viên đã xem phiên bản nào?

**Gợi ý:** Dùng ID hoặc version của nội dung, giữ metadata/version lịch sử, ghi liên kết phiên bản mà người học tải/xem theo yêu cầu nghiệp vụ. Một tên file duy nhất không đủ để xác định byte đã cung cấp trước đó.

### Bài 5 — Khôi phục không đồng bộ

Backup DBMS lúc 20:00 ghi object key `lessons/42/fileA`. Trong storage, object này bị ghi đè lúc 21:00. Hôm sau, người quản trị restore DBMS về 20:00 nhưng không restore object.

**Yêu cầu:** Metadata và byte có chắc khớp phiên bản 20:00 không? Cần thêm cơ chế nào?

**Gợi ý:** Không. Cần quản lý phiên bản object, backup storage hoặc chính sách dùng object key bất biến và phục hồi phối hợp. Hash/version trong metadata giúp phát hiện lệch và đối soát, nhưng không tự khôi phục byte đã mất.

### Bài 6 — Quyền truy cập tệp

Ứng dụng lưu các video trong bucket private. Endpoint trả thẳng signed URL chỉ dựa vào `file_id` gửi từ người dùng, không kiểm tra quyền học bài.

**Yêu cầu:** Private bucket đã bảo vệ hoàn toàn chưa?

**Gợi ý:** Chưa. API có thể cấp signed URL cho người không có quyền. Phải kiểm tra xác thực, phân quyền trên `lesson_id` và tệp trước khi cấp URL, giới hạn TTL và phạm vi thao tác.

## 15. Ghi nhớ

**Dữ liệu nhị phân là byte**, cần được lưu hoặc truyền bằng cơ chế hiểu byte, không mặc định như văn bản. Kiểu **BLOB/`BYTEA`** cho phép đưa nội dung vào DBMS và có thể hưởng lợi từ giao dịch, quan hệ và backup tập trung. **Lưu tệp ngoài DBMS** giúp tách tải và quản lý các nội dung lớn hoặc có nhiều lượt phân phối, nhưng đòi hỏi quy trình duy trì nhất quán giữa metadata và object.

Khi thiết kế, phải làm rõ **ba lớp**: (1) dữ liệu nghiệp vụ và quyền truy cập, (2) metadata về tệp, (3) byte nội dung. Sau đó quyết định nơi lưu byte dựa trên kích thước, mẫu truy cập, độ bền, tính nguyên tử, chi phí và khả năng vận hành. Dù chọn phương án nào, hệ thống vẫn phải xử lý **xác minh nội dung, backup/restore, phân quyền, versioning khi cần và xóa dữ liệu có kiểm soát**.

Đây là một ví dụ điển hình cho tư duy nền tảng của **DATABASE_FUNDAMENTALS**: kiểu dữ liệu ảnh hưởng đến lược đồ và truy vấn, nhưng lựa chọn lưu trữ chỉ đúng khi đặt trong toàn bộ hệ thống gồm giao dịch, toàn vẹn, hiệu năng, bảo mật và vận hành.
