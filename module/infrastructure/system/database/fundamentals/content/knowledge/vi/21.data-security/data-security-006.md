# Bảo vệ mật khẩu, chuỗi kết nối và thông tin bí mật

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt mật khẩu người dùng cuối, mật khẩu tài khoản dịch vụ cơ sở dữ liệu, API key và các loại **secret** khác.
2. Giải thích vì sao mật khẩu người dùng phải được băm bằng thuật toán chuyên dụng, còn thông tin xác thực của dịch vụ phải được lưu và phân phối qua cơ chế quản lý bí mật.
3. Nhận diện các vị trí dễ làm lộ mật khẩu và chuỗi kết nối: mã nguồn, tệp cấu hình, biến môi trường, log, lịch sử dòng lệnh, CI/CD và bản sao lưu.
4. Thiết kế kết nối cơ sở dữ liệu theo nguyên tắc quyền tối thiểu, xác thực an toàn và mã hóa đường truyền.
5. Thực hiện quy trình cấp phát, luân chuyển, thu hồi và ứng phó khi secret bị lộ.
6. Viết cấu hình và ví dụ PostgreSQL an toàn hơn mà không đưa thông tin bí mật thật vào mã nguồn.

Bài thuộc chương **Bảo mật dữ liệu** của module `DATABASE_FUNDAMENTALS`. Một hệ quản trị cơ sở dữ liệu có thể áp dụng khóa, ràng buộc, giao dịch và phân quyền rất tốt, nhưng dữ liệu vẫn có nguy cơ bị truy cập trái phép nếu mật khẩu hoặc chuỗi kết nối bị lộ. Vì vậy, bảo vệ thông tin xác thực là một phần thiết yếu của thiết kế, phát triển và vận hành hệ thống dữ liệu.

Các ví dụ SQL trong bài dùng **PostgreSQL** làm minh họa. Nguyên tắc bảo vệ secret áp dụng rộng rãi, nhưng cú pháp quản lý role, xác thực và cấu hình TLS có thể khác giữa các DBMS.

## 1. Mật khẩu và secret bảo vệ điều gì?

Một ứng dụng thường sử dụng nhiều loại thông tin xác thực:

| Loại thông tin | Dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| Mật khẩu người dùng cuối | Xác thực người đăng nhập vào ứng dụng. | Mật khẩu của khách hàng hoặc nhân viên. |
| Mật khẩu tài khoản DB | Xác thực ứng dụng hoặc quản trị viên với DBMS. | Mật khẩu của role PostgreSQL mà backend sử dụng. |
| Chuỗi kết nối | Mô tả địa chỉ máy chủ, database, tài khoản và tùy chọn kết nối; đôi khi chứa luôn mật khẩu. | URI PostgreSQL hoặc cấu hình host/port/user/password. |
| API key / access token | Cho phép ứng dụng gọi dịch vụ khác. | Token gửi thông báo hoặc truy cập dịch vụ lưu trữ. |
| Khóa mã hóa | Mã hóa hoặc giải mã dữ liệu. | Khóa dùng để bảo vệ bản sao lưu hoặc dữ liệu nhạy cảm. |
| Chứng thư và khóa riêng | Xác thực máy chủ, máy khách hoặc thiết lập TLS. | Private key của chứng thư máy chủ database. |

Những giá trị có khả năng cấp quyền hoặc giải mã dữ liệu cần được coi là **secret**. Người có được secret có thể hành động dưới danh tính mà secret đại diện.

### 1.1. Vì sao lộ một chuỗi kết nối có thể nghiêm trọng?

Một chuỗi kết nối có thể chứa:

- Tên máy chủ và cổng database.
- Tên database và schema.
- Tên người dùng.
- Mật khẩu hoặc thông tin xác thực.
- Tùy chọn TLS và các tham số kết nối.

Nếu chuỗi kết nối bị đưa lên kho mã nguồn công khai, người khác có thể dùng thông tin đó để thử truy cập database. Ngay cả khi database không mở trực tiếp ra Internet, secret bị lộ vẫn có thể bị lạm dụng từ mạng nội bộ, máy phát triển, máy CI hoặc một máy chủ ứng dụng đã bị xâm nhập.

**Nguyên tắc:** coi mọi thông tin có thể cấp quyền truy cập là bí mật, giới hạn người và dịch vụ được phép đọc, đồng thời có khả năng thu hồi và thay thế khi cần.

## 2. Không lưu mật khẩu người dùng ở dạng văn bản thuần

Giả sử bảng người dùng lưu:

| id | email | password |
| ---: | --- | --- |
| 101 | an@example.com | `An@123456` |
| 102 | binh@example.com | `Binh@123456` |

Nếu kẻ tấn công lấy được bản sao database, họ đọc ngay được mật khẩu. Người dùng có thể đã dùng cùng mật khẩu ở nhiều dịch vụ, khiến thiệt hại lan rộng.

Không nên lưu mật khẩu ở dạng văn bản thuần, kể cả khi ứng dụng cho rằng database chỉ có quản trị viên đáng tin cậy truy cập.

### 2.1. Băm mật khẩu khác với mã hóa mật khẩu

- **Mã hóa (encryption)** là quá trình có thể đảo ngược khi có khóa giải mã phù hợp.
- **Băm mật khẩu (password hashing)** là quá trình một chiều được thiết kế để kiểm tra mật khẩu mà không cần khôi phục mật khẩu gốc.

Ứng dụng không cần biết lại mật khẩu người dùng sau khi đăng ký. Khi đăng nhập, ứng dụng lấy mật khẩu người dùng vừa nhập và dùng thư viện chuyên dụng để kiểm tra nó có khớp với password hash đã lưu hay không.

Vì vậy, **không mã hóa rồi lưu mật khẩu để sau này giải mã**. Hãy dùng thuật toán băm mật khẩu thích hợp.

### 2.2. Dùng Argon2id, bcrypt hoặc scrypt

Các thuật toán thường dùng cho lưu trữ mật khẩu:

- **Argon2id:** lựa chọn ưu tiên phổ biến cho ứng dụng mới; có khả năng chống tấn công dò mật khẩu bằng cách yêu cầu tài nguyên bộ nhớ và thời gian.
- **bcrypt:** lựa chọn lâu đời, được hỗ trợ rộng rãi; cần chọn cost phù hợp với năng lực hệ thống và thư viện.
- **scrypt:** cũng được thiết kế để tăng chi phí bộ nhớ cho việc thử mật khẩu hàng loạt.

Không dùng SHA-256, MD5 hoặc SHA-1 đơn lẻ làm password hashing. Các hàm băm tổng quát này quá nhanh, khiến kẻ tấn công có thể thử rất nhiều mật khẩu mỗi giây khi lấy được cơ sở dữ liệu.

Ví dụ quy trình khái niệm:

```text
Đăng ký:
  Mật khẩu người dùng
        |
        v
  Thư viện password hashing
  (Argon2id + salt ngẫu nhiên)
        |
        v
  Chuỗi password hash
        |
        v
  Lưu password hash vào database

Đăng nhập:
  Mật khẩu vừa nhập + password hash đã lưu
        |
        v
  Thư viện verify
        |
        v
  Đúng / Sai
```

Thư viện tốt sẽ tự tạo **salt ngẫu nhiên riêng cho từng mật khẩu**, lưu thông tin thuật toán và tham số cần thiết cùng chuỗi hash. Không tự viết thuật toán, không tự tạo salt bằng cách ghép email vào mật khẩu và không dùng một salt chung cho mọi người dùng.

### 2.3. Ví dụ mã giả

```python
# Mã giả: dùng thư viện password-hashing đã được duyệt.

password_hash = password_hasher.hash(password)

# Lưu password_hash, không lưu password gốc.
save_user(email=email, password_hash=password_hash)

# Khi đăng nhập:
if password_hasher.verify(stored_hash, submitted_password):
    allow_login()
else:
    reject_login()
```

Đây là mã giả mô tả luồng xử lý, không phải lời gọi của một thư viện cụ thể. Khi triển khai, chọn thư viện còn được duy trì, dùng cấu hình an toàn hiện hành và đo chi phí xác thực trên hạ tầng thực tế.

### 2.4. Thiết kế cột lưu password hash

Ví dụ PostgreSQL:

```sql
CREATE TABLE nguoi_dung_bao_mat (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    doi_mat_khau_luc TIMESTAMPTZ
);
```

`password_hash` lưu chuỗi kết quả do thư viện tạo, thường bao gồm thuật toán, salt và tham số. Không cần một cột `password_plaintext`; cũng không cần tự quản lý salt riêng nếu thư viện đã mã hóa thông tin đó vào chuỗi hash.

### 2.5. Pepper và giới hạn của nó

Một số hệ thống sử dụng thêm **pepper**: một secret chung được giữ ngoài database và kết hợp vào quy trình băm. Nếu dùng, pepper phải được lưu trong secret manager hoặc hệ thống bảo vệ khóa, không lưu cùng bảng người dùng.

Pepper là lớp bảo vệ bổ sung, không thay thế salt riêng từng mật khẩu và thuật toán băm chuyên dụng. Nếu pepper bị lộ, cần có kế hoạch đổi pepper và xử lý các hash hiện hữu; việc này có thể phức tạp vì không thể khôi phục mật khẩu gốc để băm lại hàng loạt.

## 3. Chính sách mật khẩu và khôi phục tài khoản

Thuật toán băm tốt không thay thế chính sách xác thực hợp lý.

### 3.1. Khuyến nghị thực hành

- Khuyến khích mật khẩu dài, khó đoán và không dùng lại giữa các dịch vụ.
- Chặn mật khẩu phổ biến, đã bị lộ hoặc nằm trong danh sách mật khẩu bị cấm.
- Không ép người dùng đổi mật khẩu định kỳ vô điều kiện nếu không có dấu hiệu rủi ro; ưu tiên đổi khi nghi ngờ bị lộ hoặc có sự cố.
- Hỗ trợ trình quản lý mật khẩu và dán mật khẩu; tránh các giới hạn độ dài tùy tiện quá thấp.
- Dùng MFA (xác thực đa yếu tố) cho tài khoản nhạy cảm và tài khoản quản trị.
- Giới hạn tốc độ thử đăng nhập, theo dõi hành vi bất thường và dùng thông báo lỗi không tiết lộ tài khoản có tồn tại hay không.

### 3.2. Token đặt lại mật khẩu

Khi người dùng quên mật khẩu, ứng dụng có thể tạo một token ngẫu nhiên có entropy cao, gửi token qua kênh xác minh đã đăng ký và lưu **bản băm của token** trong database.

Ví dụ cấu trúc:

```sql
CREATE TABLE password_reset_token (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL
        REFERENCES nguoi_dung_bao_mat(id),
    token_hash BYTEA NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Luồng khái quát:

1. Tạo token ngẫu nhiên khó đoán bằng bộ sinh số ngẫu nhiên mật mã.
2. Chỉ gửi token gốc cho người dùng qua kênh xác minh.
3. Băm token và lưu `token_hash`, thời hạn và trạng thái sử dụng.
4. Khi nhận yêu cầu đặt lại, băm token được gửi lên và so khớp với bản ghi còn hạn, chưa sử dụng.
5. Cập nhật password hash và đánh dấu token đã sử dụng trong một transaction.
6. Thu hồi các phiên đăng nhập hoặc refresh token cũ theo chính sách ứng dụng.

Token cần dùng một lần, có thời hạn ngắn và không ghi vào log. Nếu luồng khôi phục gửi token trong một liên kết URL (cách triển khai phổ biến), chỉ dùng HTTPS, tránh tải tài nguyên bên thứ ba trên trang đặt lại, đặt chính sách `Referrer-Policy: no-referrer`, loại token khỏi access log/analytics và xóa token khỏi URL hiển thị sau khi ứng dụng đã nhận nó nếu luồng cho phép. Với token ngẫu nhiên có entropy cao, băm SHA-256 để lưu bản kiểm tra thường phù hợp; quy tắc này khác với lưu mật khẩu do con người tự chọn.

## 4. Chuỗi kết nối database cũng là secret

Một chuỗi kết nối PostgreSQL có thể có dạng:

```text
postgresql://app_runtime:<PASSWORD>@db.example.internal:5432/appdb?sslmode=verify-full
```

Đây là **mẫu minh họa**, không phải thông tin đăng nhập thật. Chuỗi này cho biết:

- `app_runtime`: tài khoản dịch vụ.
- `<PASSWORD>`: vị trí của secret.
- `db.example.internal`: hostname máy chủ.
- `5432`: cổng PostgreSQL mặc định.
- `appdb`: database cần kết nối.
- `sslmode=verify-full`: yêu cầu TLS và xác minh chứng thư/hostname phía máy chủ.

Nếu URI chứa mật khẩu, toàn bộ URI phải được bảo vệ như mật khẩu. Việc che phần password nhưng để lộ token, username hoặc host nội bộ trong log cũng có thể cung cấp thông tin hữu ích cho kẻ tấn công.

### 4.1. Không hardcode chuỗi kết nối

Không viết thông tin xác thực trực tiếp trong mã nguồn:

```python
# KHÔNG LÀM:
DATABASE_URL = "postgresql://admin:RealPassword123@db.example.com/appdb"
```

Rủi ro:

- Secret bị lưu trong Git history và các bản fork.
- Mọi người có quyền đọc repository có thể thấy thông tin đăng nhập.
- Secret có thể xuất hiện trong log build, trace lỗi hoặc ảnh chụp màn hình.
- Khó luân chuyển mật khẩu vì giá trị đã được sao chép vào nhiều nơi.

Hãy để ứng dụng nhận cấu hình từ một cơ chế cấp phát secret an toàn.

### 4.2. Biến môi trường: hữu ích nhưng không phải kho bí mật hoàn hảo

Trong môi trường đơn giản, ứng dụng có thể đọc cấu hình từ biến môi trường:

```python
import os

database_url = os.environ["DATABASE_URL"]
```

Đoạn mã chỉ đọc cấu hình, không ghi giá trị ra log.

Biến môi trường giúp tách cấu hình khỏi mã nguồn và cho phép môi trường triển khai cung cấp giá trị khác nhau. Tuy nhiên, chúng vẫn có thể bị lộ qua:

- Quyền truy cập tiến trình hoặc môi trường chạy.
- Log chẩn đoán, crash dump hoặc công cụ giám sát.
- Cấu hình container/orchestrator cấp quyền quá rộng.
- Script debug vô tình in toàn bộ environment.

Vì vậy, biến môi trường là **một phương thức truyền secret**, không tự động biến máy chủ thành secret manager.

### 4.3. Tệp .env chỉ dành cho môi trường phát triển có kiểm soát

Một số dự án dùng tệp `.env` ở máy phát triển:

```text
# .env.example — chỉ chứa tên biến và giá trị giả.
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=appdb
DATABASE_USER=app_runtime
DATABASE_PASSWORD=replace_with_local_secret
```

Tệp `.env` thực tế chứa mật khẩu phải được thêm vào `.gitignore`:

```gitignore
.env
.env.*
!.env.example
```

Lưu ý:

- `.env.example` chỉ chứa giá trị giả, không dùng mật khẩu đang hoạt động.
- Kiểm tra `.gitignore` trước khi tạo tệp có secret.
- Không gửi `.env` qua email, chat hoặc ticket không được phép.
- Phân quyền đọc tệp ở mức tối thiểu.
- Nếu `.env` từng được commit, xóa file khỏi commit mới **không làm secret cũ mất hiệu lực**; phải thu hồi và thay secret.

### 4.4. Secret manager cho môi trường vận hành

Ở môi trường production, ưu tiên hệ thống quản lý bí mật như:

- HashiCorp Vault.
- AWS Secrets Manager.
- Azure Key Vault.
- Google Cloud Secret Manager.
- Secret store tích hợp của nền tảng triển khai đã được tổ chức phê duyệt.

Một secret manager có thể hỗ trợ phân quyền truy cập, mã hóa khi lưu, audit log, phiên bản secret và luân chuyển. Cần cấu hình đúng quyền truy cập và danh tính workload; chỉ đưa secret vào một secret manager nhưng cho mọi người đọc vẫn không tạo ra bảo vệ hữu ích.

Khi nền tảng hỗ trợ, ưu tiên **workload identity / managed identity** hoặc thông tin xác thực ngắn hạn thay cho mật khẩu dài hạn được sao chép giữa nhiều máy.

## 5. Tách thông tin kết nối khỏi thông tin xác thực

Không phải mọi thành phần của cấu hình kết nối đều bí mật như mật khẩu, nhưng cần phân loại:

| Thành phần | Mức nhạy cảm thường gặp | Cách xử lý |
| --- | --- | --- |
| Hostname, port, database name | Thông tin hạ tầng nội bộ. | Chỉ chia sẻ cho người cần biết; tránh công khai sơ đồ mạng. |
| Username/role | Thông tin định danh và quyền truy cập. | Hạn chế log và tài liệu công khai; không dùng tên tài khoản quản trị mặc định. |
| Password, token, private key | Secret có khả năng cấp quyền. | Secret manager, phân quyền chặt, rotation và thu hồi. |
| TLS CA certificate công khai | Thường không phải secret. | Phân phối tin cậy và bảo vệ tính toàn vẹn. |
| TLS private key | Secret mật mã. | Lưu trong kho khóa hoặc secret manager, hạn chế đọc và luân chuyển. |

Nếu thư viện cho phép, tách các trường `host`, `port`, `database`, `username`, `password` và tùy chọn TLS giúp tránh việc phải truyền cả chuỗi URI chứa secret qua nhiều tầng. Dù vậy, giá trị password vẫn cần bảo vệ như secret.

### 5.1. Ký tự đặc biệt trong URI

Nếu mật khẩu chứa các ký tự như `@`, `:`, `/`, `?`, `#` hoặc `%`, khi nhúng vào URI cần percent-encode đúng thành phần user-info. Nếu không, parser có thể hiểu sai ranh giới hostname, port hoặc query parameter.

Tốt hơn, dùng API cấu hình kết nối nhận từng trường riêng nếu thư viện hỗ trợ. Không tự nối chuỗi và không in URI sau khi đã ghép password.

## 6. Bảo vệ đường truyền tới database

Mật khẩu được giữ kín ở máy chủ nhưng gửi qua mạng không mã hóa vẫn có nguy cơ bị nghe lén hoặc sửa đổi trên đường truyền.

### 6.1. Dùng TLS và xác minh máy chủ

Với PostgreSQL, ứng dụng có thể cấu hình:

```text
sslmode=verify-full
```

`verify-full` yêu cầu kết nối TLS, xác minh chứng thư được tin cậy và hostname khớp với chứng thư. Chỉ bật mã hóa mà bỏ qua xác minh máy chủ có thể không bảo vệ đầy đủ trước máy chủ giả mạo.

Ví dụ URI minh họa:

```text
postgresql://app_runtime:<PASSWORD>@db.example.internal:5432/appdb?sslmode=verify-full
```

Trong production, cần:

- Cấp chứng thư máy chủ hợp lệ từ CA được tin cậy.
- Cấu hình client có CA certificate phù hợp.
- Dùng hostname khớp với chứng thư.
- Không hạ xuống `sslmode=disable` hoặc bỏ xác minh khi gặp lỗi chứng thư.
- Kiểm tra cấu hình TLS và quy tắc mạng sau mỗi thay đổi hạ tầng.

Phía PostgreSQL có thể yêu cầu TLS cho kết nối TCP qua cấu hình `hostssl` trong `pg_hba.conf`. Ví dụ khái niệm:

```text
# Mẫu minh họa; thay CIDR và database/role theo mạng thực tế.
hostssl  appdb  app_runtime  10.20.0.0/16  scram-sha-256
```

Quy tắc `hostssl` chỉ khớp kết nối TCP có TLS. Cần sắp xếp các dòng trong `pg_hba.conf` đúng thứ tự và kiểm tra các quy tắc hiện có; không sao chép nguyên mẫu này vào hệ thống thật nếu CIDR, role hoặc yêu cầu xác thực chưa được xác minh.

## 7. Quyền database theo nguyên tắc tối thiểu

Một mật khẩu mạnh không cứu được hệ thống nếu tài khoản ứng dụng có quyền `SUPERUSER` hoặc toàn quyền trên mọi database.

**Least privilege (quyền tối thiểu)** yêu cầu mỗi tài khoản chỉ có quyền cần thiết để thực hiện nhiệm vụ của nó.

### 7.1. Tách tài khoản ứng dụng và quản trị

Một hệ thống có thể tách:

| Danh tính | Nhiệm vụ | Quyền nên có |
| --- | --- | --- |
| `app_runtime` | Ứng dụng xử lý yêu cầu người dùng. | Chỉ quyền đọc/ghi các bảng và sequence cần thiết. |
| `app_migrator` | Chạy migration schema trong quy trình triển khai. | Quyền DDL cần thiết theo quy trình; không dùng cho request thường ngày. |
| `backup_agent` | Tạo bản sao lưu. | Quyền đọc/backup cần thiết theo công cụ và chính sách. |
| `db_admin` | Quản trị database. | Quyền quản trị có kiểm soát, MFA/đường truy cập riêng và audit. |

Không dùng tài khoản `postgres` hoặc superuser làm tài khoản kết nối mặc định của backend.

### 7.2. Ví dụ PostgreSQL: tạo role runtime có quyền giới hạn

Ví dụ sau cần chạy bởi người có quyền quản trị phù hợp trong database thử nghiệm hoặc theo quy trình DBA:

```sql
-- Role sở hữu schema không cần đăng nhập trực tiếp.
CREATE ROLE app_owner NOLOGIN;

-- Role ứng dụng có thể đăng nhập nhưng không có quyền quản trị.
CREATE ROLE app_runtime
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION;

CREATE SCHEMA app AUTHORIZATION app_owner;

GRANT CONNECT ON DATABASE appdb TO app_runtime;
GRANT USAGE ON SCHEMA app TO app_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_runtime;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO app_runtime;
```

Role runtime trong ví dụ chưa được gán mật khẩu trong câu lệnh SQL. Khi dùng xác thực bằng mật khẩu, có thể đặt mật khẩu tương tác trong `psql` bằng lệnh meta:

```text
\password app_runtime
```

Lệnh này yêu cầu nhập mật khẩu mà không cần viết giá trị rõ trong script SQL hoặc dòng lệnh. Trong production, nếu nền tảng hỗ trợ, ưu tiên danh tính workload hoặc credential ngắn hạn do hệ thống quản lý secret cấp phát.

Ví dụ trên không cấp quyền tạo database, tạo role hoặc superuser cho ứng dụng. Chỉ cấp các quyền DML thường gặp trên schema `app`; nếu ứng dụng chỉ cần đọc, bỏ các quyền ghi. Nếu có bảng nhạy cảm, hãy cấp quyền theo bảng hoặc dùng view phù hợp thay vì cấp hàng loạt.

### 7.3. Quyền mặc định cho bảng tạo trong tương lai

`GRANT ... ON ALL TABLES` chỉ áp dụng các đối tượng hiện có tại thời điểm chạy. Để các bảng mới do `app_owner` tạo trong schema `app` nhận quyền mặc định:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES
TO app_runtime;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES
TO app_runtime;
```

Default privileges gắn với **role tạo đối tượng**. Nếu migration chạy dưới một role khác, cần cấu hình cho đúng role thực sự tạo bảng hoặc thiết kế quy trình `SET ROLE`/ownership phù hợp.

### 7.4. Tránh quyền quá rộng

Không nên dùng các mẫu như:

```sql
-- Không nên cấp cho tài khoản ứng dụng thông thường:
GRANT ALL PRIVILEGES ON DATABASE appdb TO app_runtime;
ALTER ROLE app_runtime WITH SUPERUSER;
```

Quyền `CONNECT` trên database không tự cấp quyền đọc/ghi mọi bảng, và quyền `USAGE` trên schema cũng không tự cấp quyền thao tác dữ liệu. Cần phân biệt quyền database, schema, table, sequence và quyền thực thi function.

## 8. Không để secret xuất hiện trong log và công cụ phát triển

Secret có thể bị lộ dù không nằm trong Git:

- Log ứng dụng in toàn bộ chuỗi kết nối khi khởi động.
- Thông báo lỗi chứa URI đầy đủ.
- APM/tracing ghi lại biến môi trường hoặc tham số nhạy cảm.
- Script bật chế độ trace (`set -x`) rồi in lệnh chứa mật khẩu.
- Pipeline CI/CD in secret khi debug.
- Ảnh chụp màn hình, ticket hỗ trợ hoặc đoạn chat có thông tin xác thực.
- Lệnh shell có mật khẩu trong tham số, lịch sử hoặc danh sách tiến trình.

### 8.1. Log an toàn

Thay vì:

```text
Database connection failed:
postgresql://app_runtime:ActualSecret@db.example.internal:5432/appdb
```

hãy log thông tin chẩn đoán đã loại bỏ secret:

```text
Database connection failed:
host=db.example.internal
database=appdb
role=app_runtime
error_code=CONNECTION_REFUSED
correlation_id=...
```

Không log password, token, private key, session cookie hoặc toàn bộ environment. Nếu cần định danh request, dùng correlation ID không chứa secret.

### 8.2. Không truyền mật khẩu trong dòng lệnh

Tránh:

```text
psql "postgresql://admin:RealPassword@db.example.com/appdb"
```

Giá trị có thể xuất hiện trong shell history, danh sách tiến trình hoặc hệ thống giám sát lệnh. Ưu tiên cơ chế xác thực tương tác, password file được phân quyền chặt, service file không chứa password hoặc secret injection từ nền tảng.

Với PostgreSQL, `.pgpass` có thể lưu thông tin xác thực cho một người dùng hệ điều hành; trên Unix cần quyền file `0600`. Trên Windows cần bảo vệ ACL của file theo hướng dẫn PostgreSQL. Đây là phương án cho một số môi trường, không thay thế secret manager trong mọi hệ thống production.

## 9. Bảo vệ secret trong Git, CI/CD và container

### 9.1. Git

Trước khi commit:

- Kiểm tra `.gitignore`.
- Chỉ commit tệp mẫu với giá trị giả.
- Dùng secret scanning trong repository và pipeline.
- Không đưa file `.env`, khóa riêng, backup chứa secret hoặc cấu hình production vào Git.

Nếu secret đã được commit:

1. **Thu hồi hoặc luân chuyển secret ngay**; đây là bước quan trọng nhất.
2. Kiểm tra log truy cập để tìm dấu hiệu sử dụng trái phép.
3. Xóa secret khỏi mã nguồn hiện tại và các cấu hình còn dùng.
4. Nếu cần, làm sạch Git history theo quy trình quản trị repository; việc viết lại history không thay thế thu hồi secret.
5. Kiểm tra fork, artifact, cache và bản sao repository có thể còn giữ giá trị cũ.

### 9.2. CI/CD

Pipeline chỉ nên nhận secret mà job cần:

- Dùng secret store của nền tảng CI/CD.
- Giới hạn secret theo repository, environment, branch và loại job.
- Ưu tiên token ngắn hạn hoặc danh tính workload khi hỗ trợ.
- Che giá trị nhạy cảm khỏi log, nhưng không dựa hoàn toàn vào tính năng masking.
- Không in environment hoặc bật trace khi có secret.
- Thu hồi token sau khi job hoặc môi trường không còn cần.

### 9.3. Container và image

Không đưa mật khẩu production vào:

- `Dockerfile` qua `ENV` hoặc `ARG`.
- Image layer.
- File cấu hình được đóng gói trong image.
- Script khởi động được commit.

Image nên có thể dùng lại ở nhiều môi trường; runtime platform cấp secret riêng khi container khởi chạy. Khi build cần truy cập secret (ví dụ tải dependency riêng tư), dùng cơ chế secret mount của công cụ build thay vì ghi secret vào layer.

## 10. Cấp phát và luân chuyển secret

Secret an toàn không chỉ cần được lưu đúng; nó còn phải có vòng đời rõ ràng.

### 10.1. Cấp phát

Khi tạo credential:

1. Tạo bằng bộ sinh ngẫu nhiên an toàn hoặc để secret manager/DBMS cấp phát.
2. Chỉ cấp cho danh tính và môi trường cần dùng.
3. Ghi nhận chủ sở hữu, mục đích, thời điểm cấp và cách thu hồi.
4. Không gửi secret qua kênh không được phê duyệt.
5. Đặt thời hạn hoặc lịch rà soát phù hợp với loại credential.

Không dùng chung một mật khẩu cho môi trường development, staging và production. Không dùng chung một credential giữa nhiều ứng dụng nếu có thể cấp riêng.

### 10.2. Luân chuyển (rotation)

Luân chuyển là thay credential cũ bằng credential mới để giới hạn thời gian một secret có thể bị lạm dụng.

Một quy trình có thể gồm:

1. Tạo credential mới.
2. Cấp quyền tương đương nhưng tối thiểu cần thiết.
3. Cập nhật secret manager hoặc cấu hình runtime.
4. Khởi tạo lại hoặc làm mới connection pool theo kế hoạch.
5. Xác minh ứng dụng dùng credential mới thành công.
6. Thu hồi credential cũ sau khi các kết nối cũ đã được xử lý.
7. Kiểm tra log và audit để xác nhận không còn sử dụng credential cũ.

Với database, rotation cần tính đến connection pool: kết nối đang mở có thể tiếp tục tồn tại sau khi mật khẩu đổi, trong khi kết nối mới dùng mật khẩu cũ sẽ thất bại. Lập kế hoạch chuyển đổi để tránh gián đoạn dịch vụ.

### 10.3. Thu hồi

Khi một nhân viên rời nhóm, một ứng dụng ngừng hoạt động hoặc một secret bị lộ:

- Thu hồi token/key hoặc khóa role không còn cần thiết.
- Thay password của tài khoản bị ảnh hưởng.
- Hủy session/connection theo quy trình DBMS và nền tảng.
- Kiểm tra quyền được cấp lại qua role membership hoặc token khác.
- Ghi nhận sự kiện và đánh giá phạm vi truy cập đã xảy ra.

Đừng chỉ xóa secret khỏi file cấu hình rồi cho rằng credential cũ đã mất hiệu lực.

## 11. Phát hiện và ứng phó khi secret bị lộ

Hãy xem secret bị lộ là một sự cố bảo mật, kể cả khi chưa thấy dấu hiệu bị lạm dụng.

### 11.1. Các dấu hiệu cần chú ý

- Đăng nhập database từ IP, máy chủ hoặc thời gian bất thường.
- Một role thực hiện truy vấn ngoài phạm vi công việc.
- Nhiều lần xác thực thất bại hoặc thử nhiều username.
- Secret xuất hiện trong Git public, log, artifact hoặc ticket.
- API key được sử dụng từ môi trường không nhận diện.
- Quyền của role hoặc cấu hình xác thực bị thay đổi bất thường.

### 11.2. Quy trình phản ứng

1. **Khoanh vùng:** xác định secret nào bị lộ, danh tính nào sử dụng và hệ thống nào bị ảnh hưởng.
2. **Thu hồi/rotation:** vô hiệu hóa credential cũ và cấp credential mới an toàn.
3. **Giảm quyền:** tạm khóa role hoặc giới hạn nguồn kết nối nếu cần để ngăn truy cập tiếp.
4. **Điều tra:** xem audit log, connection log và hoạt động database trong khoảng thời gian liên quan.
5. **Đánh giá dữ liệu:** xác định có truy vấn, xuất dữ liệu hoặc thay đổi trái phép không.
6. **Khắc phục nguyên nhân:** loại bỏ secret khỏi nguồn rò rỉ, sửa pipeline, phân quyền hoặc quy trình.
7. **Xác minh:** kiểm tra credential mới, quyền tối thiểu và cảnh báo giám sát.
8. **Ghi nhận:** lưu thời gian, phạm vi, hành động, người xử lý và bài học sau sự cố.

Nếu secret đã xuất hiện trong một repository công khai, hãy giả định nó có thể đã bị sao chép; xóa khỏi commit mới không làm credential cũ an toàn trở lại.

## 12. Checklist thiết kế an toàn

Trước khi đưa ứng dụng kết nối database vào vận hành, kiểm tra:

| Câu hỏi | Kỳ vọng |
| --- | --- |
| Mật khẩu người dùng có được lưu dạng plaintext không? | Không; dùng password hashing chuyên dụng. |
| Có dùng MD5/SHA-1/SHA-256 đơn lẻ cho password không? | Không; dùng Argon2id hoặc lựa chọn phù hợp như bcrypt/scrypt. |
| Mật khẩu DB có hardcode trong source code không? | Không. |
| Chuỗi kết nối có thể xuất hiện trong log không? | Đã che hoặc loại bỏ credential. |
| Tài khoản runtime có phải superuser không? | Không; chỉ có quyền cần thiết. |
| Kết nối production có mã hóa và xác minh máy chủ không? | Dùng TLS với kiểm tra chứng thư/hostname. |
| Secret có được cấp từ một kho được kiểm soát không? | Có; quyền đọc được giới hạn theo workload. |
| Secret có được tách theo môi trường và ứng dụng không? | Có. |
| Có quy trình rotation/revocation không? | Có, đã thử nghiệm. |
| CI/CD có quét secret và hạn chế log không? | Có. |
| Có MFA và audit cho tài khoản quản trị không? | Có theo chính sách tổ chức. |
| Có quy trình ứng phó secret bị lộ không? | Có người phụ trách và bước xử lý rõ ràng. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Vì sao không nên lưu mật khẩu người dùng ở dạng văn bản thuần?

*Gợi ý đáp án:* Nếu database hoặc backup bị lộ, kẻ tấn công đọc được mật khẩu ngay; người dùng còn có thể tái sử dụng mật khẩu ở dịch vụ khác.

**Câu 2.** Vì sao SHA-256 đơn lẻ không phù hợp để lưu password?

*Gợi ý đáp án:* Nó rất nhanh, khiến kẻ tấn công có thể thử số lượng lớn mật khẩu khi lấy được hash. Password hashing cần thuật toán chuyên dụng có chi phí thời gian/bộ nhớ như Argon2id, bcrypt hoặc scrypt.

**Câu 3.** Salt có vai trò gì trong password hashing?

*Gợi ý đáp án:* Salt ngẫu nhiên riêng từng mật khẩu làm cho cùng mật khẩu không tạo cùng hash và chống việc dùng bảng băm dựng sẵn hiệu quả.

**Câu 4.** Mật khẩu database trong chuỗi kết nối có được coi là secret không?

*Gợi ý đáp án:* Có. Người có mật khẩu và quyền truy cập mạng phù hợp có thể dùng nó để xác thực với database.

**Câu 5.** Biến môi trường có tự động an toàn hơn secret manager không?

*Gợi ý đáp án:* Không. Biến môi trường giúp tách cấu hình khỏi source nhưng vẫn có thể lộ qua process, dump, log hoặc quyền truy cập runtime.

**Câu 6.** Vì sao cần `sslmode=verify-full` khi kết nối PostgreSQL qua mạng không tin cậy?

*Gợi ý đáp án:* Nó yêu cầu TLS và xác minh CA/chứng thư cùng hostname máy chủ, giúp giảm nguy cơ kết nối tới máy chủ giả mạo.

**Câu 7.** Vì sao backend không nên dùng tài khoản PostgreSQL superuser?

*Gợi ý đáp án:* Nếu ứng dụng bị xâm nhập, kẻ tấn công sẽ nhận quyền quản trị rất rộng; runtime role chỉ nên có quyền đọc/ghi cần thiết.

**Câu 8.** Nếu secret đã bị commit vào Git rồi xóa ở commit sau, secret cũ đã an toàn chưa?

*Gợi ý đáp án:* Chưa. Git history, fork và artifact có thể giữ bản cũ. Phải thu hồi và rotation trước, sau đó xử lý lịch sử và bản sao.

**Câu 9.** Khi rotation mật khẩu DB, vì sao cần tính đến connection pool?

*Gợi ý đáp án:* Kết nối cũ có thể còn mở trong pool; kết nối mới phải dùng credential mới. Cần làm mới pool và thu hồi credential cũ theo trình tự.

**Câu 10.** Khi nghi ngờ một API key bị lộ, bước ưu tiên là gì?

*Gợi ý đáp án:* Khoanh vùng và thu hồi/thay key bị lộ, sau đó điều tra log, phạm vi sử dụng và khắc phục nơi rò rỉ.

## Tổng kết

Bảo vệ mật khẩu và chuỗi kết nối cần nhiều lớp: **băm mật khẩu người dùng bằng thuật toán chuyên dụng; quản lý credential dịch vụ qua secret store; mã hóa và xác minh kết nối; cấp quyền database tối thiểu; tránh ghi secret vào mã nguồn, log và pipeline; luân chuyển và thu hồi đúng quy trình**.

Mật khẩu người dùng không cần được khôi phục nên phải lưu dưới dạng password hash có salt. Mật khẩu database, token và private key cần được giữ bí mật vì chúng cấp quyền truy cập hoặc khả năng giải mã. Một thiết kế an toàn không chỉ giấu secret ở thời điểm hiện tại mà còn giới hạn ai được dùng, phát hiện khi bị lộ và thay thế được mà không gây gián đoạn không cần thiết.
