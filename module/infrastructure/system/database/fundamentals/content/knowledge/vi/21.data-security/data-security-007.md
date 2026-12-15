# Mã hóa khi truyền, mã hóa khi lưu và giới hạn bảo vệ

Một ứng dụng quản lý hồ sơ khách hàng kết nối tới cơ sở dữ liệu qua mạng. Nếu kẻ tấn công nghe lén được đường truyền, họ có thể đọc thông tin trao đổi nếu kết nối không được mã hóa. Nếu máy chủ hoặc ổ đĩa bị thất lạc, dữ liệu lưu trên thiết bị có thể bị truy cập nếu không được bảo vệ. Vì vậy, hệ thống cần **mã hóa khi truyền (encryption in transit)** và **mã hóa khi lưu (encryption at rest)**.

Hai cơ chế này bảo vệ dữ liệu ở những trạng thái khác nhau. Mã hóa khi truyền bảo vệ dữ liệu trong quá trình di chuyển giữa ứng dụng, DBMS, replica và dịch vụ khác. Mã hóa khi lưu bảo vệ bản dữ liệu nằm trên thiết bị, volume, snapshot hoặc bản sao lưu. Cả hai đều cần **quản lý khóa**, cấu hình đúng và phối hợp với xác thực, phân quyền, giám sát và quy trình khôi phục.

Bài học thuộc chương **Bảo mật dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối kiến thức DBMS, lưu trữ, giao dịch, tài khoản, truy cập đồng thời và vận hành dữ liệu. Ví dụ kỹ thuật sử dụng PostgreSQL; cơ chế cụ thể của TDE, mã hóa volume và quản lý khóa phụ thuộc hệ điều hành, nhà cung cấp dịch vụ và phiên bản.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt mã hóa khi truyền và mã hóa khi lưu, xác định điểm dữ liệu được mã hóa và giải mã.
2. Giải thích TLS bảo vệ kết nối ứng dụng–DBMS và cách xác thực danh tính máy chủ.
3. Cấu hình PostgreSQL để yêu cầu kết nối TCP qua TLS và kiểm tra kết nối bằng `sslmode=verify-full`.
4. So sánh mã hóa ở tầng volume/disk, database/TDE, cột và ứng dụng.
5. Xác định các bản sao dữ liệu cần bảo vệ: data files, WAL, temporary files, backup, snapshot, replica, export và log.
6. Mô tả vai trò của KMS, KEK, DEK, envelope encryption và quy trình xoay vòng khóa.
7. Phân biệt mã hóa có thể giải mã với hàm băm mật khẩu một chiều.
8. Nêu rõ giới hạn của mã hóa và xây dựng checklist kiểm tra theo threat model.

## 2. Hai trạng thái dữ liệu cần bảo vệ

Một hệ thống cơ sở dữ liệu xử lý dữ liệu ở nhiều trạng thái:

- **Data in transit:** dữ liệu đang đi qua mạng giữa client, DBMS, replica, backup service hoặc ứng dụng khác.
- **Data at rest:** dữ liệu đã được ghi xuống thiết bị lưu trữ, ví dụ data file, WAL, snapshot, backup hoặc bản dump.
- **Data in use:** dữ liệu đang được DBMS hoặc ứng dụng xử lý trong bộ nhớ, ví dụ sau khi giải mã để lọc, tính toán hoặc hiển thị.

```mermaid
flowchart LR
    A["Ứng dụng"] -->|"TLS: mã hóa khi truyền"| B["DBMS"]
    B -->|"Giải mã để xử lý"| C["Bộ nhớ / buffer"]
    C -->|"Ghi xuống storage"| D["Data files / WAL"]
    D -->|"Mã hóa volume hoặc storage"| E["Disk / snapshot / backup"]
    B -->|"TLS replication"| F["Standby / replica"]
```

TLS bảo vệ đường truyền tới điểm kết thúc TLS. Mã hóa at rest bảo vệ bản dữ liệu trên thiết bị hoặc dịch vụ lưu trữ theo phạm vi cấu hình. Khi DBMS cần xử lý truy vấn, dữ liệu phải được giải mã ở một thời điểm nào đó; do vậy, hai cơ chế này **không tự mã hóa dữ liệu trong mọi lúc và mọi nơi**.

### 2.1. Ví dụ theo vòng đời một bản ghi

Một khách hàng gửi địa chỉ giao hàng:

1. Ứng dụng gửi địa chỉ qua kết nối TLS tới DBMS.
2. DBMS nhận và giải mã dữ liệu trong tiến trình xử lý.
3. DBMS ghi dữ liệu vào heap page và tạo WAL theo cơ chế của hệ quản trị.
4. Storage encryption bảo vệ các page khi chúng nằm trên volume hoặc thiết bị đã mã hóa.
5. Backup job đọc dữ liệu và ghi bản sao sang kho lưu trữ; bản backup cần được mã hóa riêng hoặc được bảo vệ bởi storage encryption của nơi nhận.
6. Khi khôi phục, hệ thống cần có quyền truy cập khóa để giải mã storage/backup trước khi DBMS sử dụng dữ liệu.

Nếu chỉ bật TLS, bản backup không tự động được mã hóa. Nếu chỉ bật mã hóa ổ đĩa, dữ liệu truyền qua mạng có thể vẫn bị nghe lén nếu kết nối không dùng TLS.

## 3. Mã hóa khi truyền (Encryption in Transit)

### 3.1. TLS bảo vệ điều gì?

**TLS (Transport Layer Security)** tạo một kênh truyền được mã hóa giữa hai đầu kết nối. Trong kết nối ứng dụng–PostgreSQL, TLS có thể cung cấp:

- **Bí mật (confidentiality):** người nghe lén trên đường truyền không đọc trực tiếp nội dung SQL, kết quả truy vấn và thông tin xác thực được truyền trong phiên TLS.
- **Toàn vẹn (integrity):** dữ liệu bị sửa trên đường truyền sẽ bị phát hiện bởi cơ chế bảo vệ của TLS.
- **Xác thực máy chủ (server authentication):** client kiểm tra chứng thư số để biết đang kết nối tới máy chủ có danh tính phù hợp, nếu cấu hình xác minh chứng thư và hostname đúng.
- **Xác thực client bằng chứng thư (tùy chọn):** có thể yêu cầu client có certificate phù hợp, bên cạnh hoặc thay cho các phương thức xác thực DB khác tùy chính sách.

TLS không thay thế xác thực PostgreSQL. Người dùng vẫn cần thông tin xác thực hoặc phương thức xác thực client được cho phép trong `pg_hba.conf`.

### 3.2. Handshake ở mức khái quát

```mermaid
sequenceDiagram
    participant C as Client
    participant S as PostgreSQL
    C->>S: Yêu cầu kết nối TLS
    S-->>C: Chứng thư máy chủ và tham số TLS
    C->>C: Kiểm tra CA, thời hạn, hostname/SAN
    C->>S: Hoàn tất handshake và tạo khóa phiên
    C->>S: SQL và dữ liệu trong kênh mã hóa
    S-->>C: Kết quả truy vấn trong kênh mã hóa
```

Sơ đồ chỉ mô tả luồng tổng quát. TLS hiện đại thương lượng thuật toán và khóa phiên trong handshake; dữ liệu ứng dụng sau đó được bảo vệ bằng thuật toán mã hóa đối xứng có xác thực. Không nên tự thiết kế giao thức mã hóa hoặc tự chọn thuật toán mật mã trong ứng dụng khi thư viện TLS và cấu hình máy chủ đã cung cấp cơ chế chuẩn.

### 3.3. Chứng thư số và hostname

Chứng thư máy chủ cần:

- Được ký bởi CA mà client tin cậy, hoặc CA nội bộ được phân phối an toàn.
- Còn hiệu lực, chưa hết hạn và chưa bị thu hồi theo chính sách kiểm tra.
- Có Subject Alternative Name (SAN) phù hợp với hostname mà client sử dụng.
- Có khóa riêng tương ứng được bảo vệ trên máy chủ.

Nếu ứng dụng kết nối bằng `db.example.internal`, chứng thư cần có tên DNS đó trong SAN. Chỉ mã hóa kết nối mà không xác minh danh tính máy chủ có thể khiến client bị đánh lừa kết nối tới một máy chủ giả mạo.

## 4. PostgreSQL: bật TLS trên máy chủ

PostgreSQL hỗ trợ TLS cho kết nối TCP khi máy chủ được cấu hình với chứng thư và khóa riêng hợp lệ.

### 4.1. Cấu hình máy chủ minh họa

Trong `postgresql.conf`, cấu hình tương ứng có thể gồm:

```conf
ssl = on
ssl_cert_file = 'server.crt'
ssl_key_file = 'server.key'
ssl_min_protocol_version = 'TLSv1.2'
```

Các đường dẫn trên là ví dụ tương đối với thư mục cấu hình PostgreSQL. Cần đặt chứng thư và private key đúng vị trí, đúng quyền truy cập và theo quy trình quản lý certificate của tổ chức.

Trên hệ Unix, khóa riêng thường phải được sở hữu bởi tài khoản chạy PostgreSQL và không cho nhóm/người dùng khác đọc (thường dùng quyền tương đương `0600`). Trên Windows, cần ACL giới hạn quyền đọc khóa riêng cho tài khoản dịch vụ và quản trị viên được ủy quyền.

Không đưa private key vào Git, image dùng chung, thư mục công khai hoặc log. Chứng thư công khai có thể được phân phối cho client; private key phải được bảo vệ riêng.

### 4.2. Giới hạn kết nối không mã hóa trong pg_hba.conf

Ví dụ chính sách cho một mạng ứng dụng:

```conf
# Kết nối TCP có TLS được phép bằng SCRAM
hostssl  appdb  app_user  10.20.0.0/16  scram-sha-256

# Cùng nguồn và database nhưng không có TLS thì từ chối
hostnossl appdb app_user 10.20.0.0/16 reject
```

PostgreSQL xét các dòng trong `pg_hba.conf` theo thứ tự và dùng dòng đầu tiên khớp. Vì vậy, cần đặt quy tắc từ chối không TLS trước các quy tắc `host` rộng hơn có thể cho phép kết nối. Phải rà soát toàn bộ chính sách thực tế, gồm IPv4, IPv6, replication và các role/database khác.

`hostssl` áp dụng cho kết nối TCP có TLS. Kết nối local qua Unix-domain socket (hoặc named pipe trên Windows) không phải TLS TCP; cần bảo vệ bằng quyền hệ điều hành và quy tắc `local` riêng.

### 4.3. Xác thực client và TLS là hai lớp khác nhau

Trong ví dụ, `scram-sha-256` là phương thức xác thực người dùng PostgreSQL. TLS bảo vệ đường truyền và xác thực danh tính máy chủ khi client kiểm tra certificate. Có thể bổ sung client certificate nếu hệ thống cần xác thực ở tầng TLS.

Không nên hiểu `hostssl` là “ai có TLS cũng được truy cập”. Client vẫn phải vượt qua quy tắc xác thực và phân quyền SQL.

## 5. PostgreSQL client: xác minh máy chủ bằng verify-full

Với libpq và các công cụ sử dụng libpq, `sslmode` điều khiển cách client dùng TLS.

| sslmode | Hành vi khái quát | Khuyến nghị |
|---|---|---|
| `disable` | Không dùng TLS | Không phù hợp cho kết nối mạng cần bảo mật |
| `allow` / `prefer` | Có thể kết nối không TLS tùy thương lượng | Không nên dùng làm chính sách bắt buộc TLS |
| `require` | Yêu cầu TLS nhưng không xác minh hostname như `verify-full` | Mã hóa đường truyền nhưng chưa xác minh đầy đủ danh tính máy chủ |
| `verify-ca` | Yêu cầu TLS và kiểm tra certificate chain theo CA tin cậy | Xác minh CA, nhưng không kiểm tra hostname đầy đủ |
| `verify-full` | Yêu cầu TLS, kiểm tra CA và hostname | Lựa chọn phù hợp cho client cần xác thực máy chủ |

### 5.1. Chuỗi kết nối minh họa

```text
postgresql://app_user@db.example.internal:5432/appdb
  ?sslmode=verify-full
  &sslrootcert=/etc/myapp/certs/root-ca.crt
```

Đây là chuỗi kết nối mẫu không chứa mật khẩu. Ứng dụng nên lấy credential từ secret manager hoặc cơ chế quản lý bí mật phù hợp, không nhúng mật khẩu vào mã nguồn hoặc URL được ghi log.

Đường dẫn CA phải trỏ tới CA tin cậy đã được phân phối an toàn. Hostname trong URL cần khớp SAN trên chứng thư máy chủ. Nếu kiểm tra thất bại, client nên từ chối kết nối thay vì hạ xuống chế độ không xác minh.

### 5.2. Vì sao không chỉ dùng require?

`sslmode=require` buộc sử dụng kết nối mã hóa, nhưng không cung cấp cùng mức kiểm tra danh tính máy chủ như `verify-full`. Nếu DNS, định tuyến hoặc môi trường mạng bị thao túng, client cần có khả năng phát hiện chứng thư không đại diện cho hostname dự kiến.

Vì thế, khi vận hành cần xác thực endpoint DB, cấu hình CA và hostname đúng rồi dùng `verify-full`.

## 6. Kiểm tra kết nối TLS trong PostgreSQL

### 6.1. Kiểm tra cấu hình máy chủ

```sql
SHOW ssl;
SHOW ssl_min_protocol_version;
```

Kết quả `ssl = on` cho biết máy chủ được cấu hình hỗ trợ TLS; nó không chứng minh mọi client đang kết nối bằng TLS. Cần xem trạng thái từng phiên.

### 6.2. Xem trạng thái TLS của các phiên

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.client_addr,
    s.ssl,
    s.version,
    s.cipher
FROM pg_stat_activity AS a
JOIN pg_stat_ssl AS s USING (pid)
WHERE a.backend_type = 'client backend'
ORDER BY a.pid;
```

Các cột thường cho biết phiên có dùng SSL/TLS hay không, phiên bản giao thức và cipher được thương lượng. Quyền xem một số thông tin có thể phụ thuộc quyền người dùng và phiên bản PostgreSQL.

### 6.3. Kiểm tra từ psql

Sau khi kết nối bằng client được cấu hình `sslmode=verify-full`, lệnh sau có thể hiển thị thông tin kết nối:

```text
\conninfo
```

Hãy kiểm tra rằng kết nối sử dụng SSL và certificate/hostname validation đã thành công. Chỉ thấy server có `ssl = on` là chưa đủ.

## 7. Mã hóa khi lưu (Encryption at Rest)

Mã hóa at rest bảo vệ dữ liệu khi dữ liệu nằm trên phương tiện lưu trữ. Có nhiều tầng triển khai, mỗi tầng có phạm vi và đánh đổi riêng.

### 7.1. Mã hóa disk hoặc volume

Hệ điều hành, thiết bị lưu trữ hoặc nhà cung cấp cloud có thể mã hóa toàn bộ volume/disk. Ví dụ triển khai có thể dùng công nghệ mã hóa ổ đĩa của hệ điều hành hoặc mã hóa volume do cloud provider quản lý.

Ưu điểm:

- Có thể bảo vệ nhiều loại file cùng lúc mà không phải thay đổi từng truy vấn SQL.
- Thường ít ảnh hưởng tới ứng dụng và mô hình dữ liệu.
- Có thể bao phủ data file, WAL và temporary file nếu tất cả nằm trên volume được mã hóa.

Giới hạn:

- Khi volume đã được mount và hệ thống đang chạy, DBMS có thể đọc dữ liệu dạng rõ thông qua hệ điều hành.
- Nếu máy chủ đang hoạt động bị chiếm quyền, mã hóa volume không ngăn người có quyền truy cập đọc dữ liệu qua DBMS.
- Phải xác nhận WAL, tablespace, temp, backup, snapshot và replica đều nằm trong phạm vi bảo vệ hoặc được mã hóa riêng.
- Khóa mở volume cần được quản lý; nếu mất khóa hoặc mất quyền KMS, việc khởi động và phục hồi có thể bị chặn.

### 7.2. Mã hóa ở tầng database (TDE)

**Transparent Data Encryption (TDE)** là cách mã hóa dữ liệu ở tầng lưu trữ của DBMS, thường trong suốt với câu SQL và ứng dụng. Khi DBMS đọc page, nó giải mã để xử lý; khi ghi page, nó mã hóa trước khi lưu.

Phạm vi TDE phụ thuộc sản phẩm và triển khai:

- Có thể bao phủ data files và có thể cả log/backup theo thiết kế sản phẩm.
- Có thể tích hợp KMS hoặc cơ chế quản lý khóa riêng.
- Không phải mọi DBMS hoặc mọi bản phân phối đều có cùng tính năng.

Không nên giả định PostgreSQL community có một công tắc TDE chung bao phủ mọi tệp của cluster. Với PostgreSQL, cần kiểm tra tài liệu đúng phiên bản, bản phân phối, extension hoặc dịch vụ managed đang sử dụng. Nếu không có TDE phù hợp, mã hóa volume và backup là các lựa chọn phổ biến.

### 7.3. Mã hóa ở mức cột hoặc ứng dụng

Một số dữ liệu nhạy cảm có thể cần mã hóa riêng, ví dụ mã định danh, thông tin tài chính hoặc dữ liệu cá nhân đặc biệt.

Hai hướng thường gặp:

- **Application-level encryption:** ứng dụng mã hóa trước khi gửi dữ liệu tới DBMS và giải mã sau khi đọc.
- **Column-level encryption:** chỉ mã hóa một số cột hoặc trường bằng tính năng/extension phù hợp; khóa phải được quản lý an toàn.

Ưu điểm:

- Giảm phạm vi dữ liệu rõ mà một số vai trò trong DBMS có thể truy cập.
- Có thể áp dụng chính sách khóa khác nhau cho từng loại dữ liệu.
- Có thể bảo vệ bản dump hoặc bản sao chứa ciphertext nếu khóa không đi kèm.

Đánh đổi:

- Ứng dụng phải xử lý mã hóa, giải mã, lỗi khóa và xoay vòng khóa.
- Truy vấn tìm kiếm, sắp xếp, JOIN hoặc index trên ciphertext bị hạn chế.
- Mã hóa xác định có thể làm lộ việc hai giá trị giống nhau; mã hóa ngẫu nhiên thường không hỗ trợ so sánh bằng trực tiếp.
- Nếu khóa được gửi vào DBMS để extension giải mã, người có quyền đủ cao trên máy chủ có thể có khả năng truy cập dữ liệu rõ hoặc khóa trong lúc xử lý.

Không tự thiết kế thuật toán mã hóa. Dùng thư viện mật mã đã được kiểm chứng và chế độ mã hóa có xác thực (AEAD) theo hướng dẫn bảo mật của nền tảng.

## 8. Những gì cần được tính là “dữ liệu đang lưu”?

Chỉ mã hóa thư mục data chính có thể chưa đủ. Một hệ thống DBMS có nhiều bản sao hoặc tệp phụ chứa dữ liệu nhạy cảm.

| Thành phần | Vì sao cần bảo vệ |
|---|---|
| Heap/table files | Chứa bản ghi nghiệp vụ |
| Index files | Có thể lộ khóa, định danh hoặc giá trị được index |
| WAL / transaction log | Có thông tin cần để phục hồi thay đổi; có thể chứa dữ liệu nhạy cảm |
| Temporary files | Sort/hash/query có thể spill dữ liệu xuống đĩa |
| Tablespaces khác | Có thể nằm trên volume riêng |
| Backup vật lý | Có thể chứa toàn bộ dữ liệu và log cần thiết |
| Logical dump/export | Có thể chứa dữ liệu rõ theo định dạng xuất |
| Snapshot của volume/VM | Có thể sao chép toàn bộ trạng thái lưu trữ |
| Replica/standby | Lưu một bản dữ liệu khác của hệ thống |
| Log ứng dụng/audit | Có thể vô tình ghi SQL, tham số hoặc dữ liệu cá nhân |
| File tạm và file trao đổi | Có thể lưu nội dung đã được xử lý trong bộ nhớ |

### 8.1. WAL và backup

WAL cần được bảo vệ vì nó có thể chứa thông tin đủ để phục hồi thay đổi dữ liệu. Nếu WAL archive được gửi sang object storage, cần mã hóa đường truyền và mã hóa đối tượng lưu trữ, cùng kiểm soát quyền đọc/xóa.

Backup cần có chính sách mã hóa riêng hoặc được lưu trong dịch vụ/volume có mã hóa at rest đã xác minh. Không nên giả định backup kế thừa cấu hình mã hóa của ổ đĩa primary nếu backup được xuất sang một hệ thống khác.

### 8.2. Replica và failover

Replication qua mạng cần TLS nếu dữ liệu di chuyển qua mạng không được tin cậy. Storage của standby cũng cần mã hóa at rest; mã hóa volume trên primary không tự bảo vệ volume replica.

Nếu dùng synchronous hoặc asynchronous replication, dữ liệu được chuyển theo cơ chế tương ứng nhưng việc bảo vệ bí mật vẫn phải được cấu hình riêng cho kênh truyền và nơi lưu.

## 9. Quản lý khóa mã hóa

Mã hóa chỉ có ý nghĩa khi khóa được bảo vệ và có thể sử dụng đúng lúc. **Mất khóa có thể khiến dữ liệu không thể khôi phục**, kể cả khi mọi file backup vẫn còn nguyên.

### 9.1. DEK và KEK

- **DEK (Data Encryption Key):** khóa dùng để mã hóa dữ liệu thực tế.
- **KEK (Key Encryption Key):** khóa dùng để mã hóa hoặc bảo vệ DEK.
- **KMS (Key Management Service):** dịch vụ quản lý vòng đời, quyền truy cập, audit và xoay vòng khóa.

Một mô hình thường gặp là **envelope encryption**:

```mermaid
flowchart TD
    A["Ứng dụng / dịch vụ"] --> B["Tạo hoặc lấy DEK"]
    B --> C["Mã hóa dữ liệu bằng DEK"]
    B --> D["KMS dùng KEK bảo vệ DEK"]
    C --> E["Ciphertext lưu trong DB / object storage"]
    D --> F["Wrapped DEK lưu cùng metadata"]
    E --> G["Khi đọc: lấy quyền giải mã DEK"]
    F --> G
    G --> H["KMS unwrap DEK"]
    H --> I["Giải mã dữ liệu theo quyền"]
```

DEK có thể được dùng cho một đối tượng, một bản ghi hoặc một nhóm dữ liệu tùy thiết kế. KEK thường được giữ trong KMS/HSM hoặc hệ thống quản lý khóa có kiểm soát; không lưu KEK dạng rõ cạnh ciphertext.

### 9.2. Tách quyền dữ liệu và quyền khóa

Nên tách vai trò:

- DBA quản lý schema, backup và vận hành DBMS.
- Ứng dụng có quyền đọc/ghi các bảng cần thiết.
- Nhóm bảo mật hoặc dịch vụ chuyên trách quản lý khóa.
- Quyền giải mã dữ liệu nhạy cảm được cấp riêng theo nghiệp vụ.

Nếu một tài khoản có thể vừa đọc mọi ciphertext vừa lấy mọi khóa giải mã, việc mã hóa cột có thể không đem lại ranh giới bảo vệ như mong đợi.

### 9.3. Xoay vòng khóa (key rotation)

Xoay vòng khóa có thể gồm:

1. Tạo KEK mới trong KMS.
2. Dùng KEK mới để bọc lại DEK cũ (rewrap) nếu thiết kế hỗ trợ.
3. Cập nhật metadata và quyền truy cập.
4. Kiểm tra khả năng giải mã dữ liệu mới và dữ liệu lịch sử.
5. Chỉ vô hiệu hóa KEK cũ sau khi đã xác minh mọi bản backup, replica và bản lưu trữ cần thiết không còn phụ thuộc vào nó.

Nếu thay DEK, dữ liệu đã mã hóa bằng DEK cũ có thể cần được giải mã rồi mã hóa lại. Kế hoạch xoay vòng phải tính tới thời gian, tải, tính nhất quán và khả năng rollback.

### 9.4. Backup khóa và khả năng khôi phục

Khóa cần có quy trình backup/recovery riêng, quyền truy cập có kiểm soát và audit. Cần thử khôi phục một bản backup mã hóa trong môi trường tách biệt để xác minh:

- Bản backup còn nguyên vẹn.
- Có thể truy cập đúng phiên bản khóa.
- KMS hoặc cơ chế khôi phục khóa hoạt động.
- Quyền giải mã được cấp đúng vai trò.
- Hệ thống phục hồi được dữ liệu trong RTO yêu cầu.

Không chỉ kiểm tra rằng “KMS đang hoạt động”; cần kiểm tra đường khôi phục thực tế với dữ liệu đã mã hóa từ các thời kỳ khóa khác nhau.

## 10. Mã hóa không giống băm mật khẩu

Mật khẩu đăng nhập thường **không nên lưu bằng mã hóa có thể giải mã**. Hệ thống cần xác minh người dùng nhập mật khẩu đúng, không cần lấy lại mật khẩu gốc.

| Kỹ thuật | Có khôi phục dữ liệu gốc không? | Mục đích |
|---|---|---|
| Mã hóa đối xứng | Có, nếu có khóa | Bảo vệ dữ liệu cần đọc lại |
| Mã hóa bất đối xứng | Có thể giải mã bằng khóa phù hợp | Trao đổi dữ liệu, chữ ký và các quy trình khóa công khai |
| Hash mật khẩu chuyên dụng | Không | Lưu giá trị xác minh mật khẩu |
| Hash thông thường như SHA-256 đơn lẻ | Không, nhưng quá nhanh cho lưu mật khẩu | Không nên dùng đơn độc để lưu mật khẩu người dùng |

Đối với mật khẩu, dùng thuật toán chuyên dụng có salt và chi phí tính toán có thể điều chỉnh, ví dụ Argon2id, scrypt, bcrypt hoặc PBKDF2 theo yêu cầu nền tảng và chính sách hiện hành. Không tự tạo thuật toán hash.

Hash không bảo vệ các dữ liệu cần đọc lại như địa chỉ hoặc thông tin giao dịch. Những dữ liệu đó cần mã hóa nếu threat model yêu cầu.

## 11. Mã hóa bảo vệ được gì và không bảo vệ được gì?

### 11.1. Mã hóa khi truyền bảo vệ

- Người nghe lén trên mạng khó đọc nội dung phiên kết nối.
- Dữ liệu bị sửa trên đường truyền có thể được phát hiện.
- Client có thể xác minh server nếu kiểm tra certificate chain và hostname đúng.

**Không tự bảo vệ:**

- Client hoặc server endpoint đã bị chiếm quyền.
- Dữ liệu đã giải mã trong bộ nhớ hoặc hiển thị trên màn hình.
- Người dùng hợp lệ nhưng có quyền truy vấn quá rộng.
- Kết nối từ ứng dụng tới proxy nếu đoạn đó không dùng TLS.
- Metadata như thời điểm, kích thước và tần suất lưu lượng ở mức mạng.

### 11.2. Mã hóa khi lưu bảo vệ

- Ổ đĩa, volume, thiết bị hoặc snapshot bị thất lạc khi khóa chưa được mở.
- Bản sao lưu hoặc object storage bị truy cập trái phép nếu ciphertext và khóa được quản lý tách biệt.
- Một số kịch bản thu hồi thiết bị hoặc decommission storage.

**Không tự bảo vệ:**

- Máy chủ đang chạy và đã mount volume.
- DBA hoặc tiến trình có quyền đọc dữ liệu rõ qua DBMS.
- Ứng dụng bị xâm nhập và có quyền đọc dữ liệu.
- SQL injection chạy dưới role có quyền truy cập.
- Người dùng nội bộ được cấp quyền quá rộng.
- Thao tác xóa hoặc sửa dữ liệu hợp lệ nhưng sai nghiệp vụ.

### 11.3. TLS kết thúc tại proxy

Nếu TLS kết thúc ở load balancer, service mesh hoặc connection proxy, dữ liệu có thể được giải mã tại proxy trước khi đi tới DBMS. Nếu đoạn proxy–DBMS đi qua mạng cần bảo vệ mà không có TLS riêng, dữ liệu có thể bị lộ trên đoạn đó.

Hãy vẽ đầy đủ các hop của kết nối và xác định nơi TLS kết thúc, nơi dữ liệu được giải mã và nơi cần mã hóa lại.

### 11.4. Mã hóa không thay thế kiểm soát truy cập

Một người dùng được cấp quyền SELECT toàn bộ bảng vẫn có thể đọc dữ liệu thông qua DBMS. TLS chỉ bảo vệ đường truyền; mã hóa volume chỉ bảo vệ thiết bị khi dữ liệu chưa được mở khóa. Cần kết hợp:

- Role và quyền tối thiểu.
- Row-level security hoặc column-level privilege khi phù hợp.
- Xác thực mạnh và quản lý secret.
- Audit truy cập dữ liệu nhạy cảm.
- Phân vùng mạng và bảo vệ endpoint.
- Patch, backup, giám sát và ứng phó sự cố.

## 12. Ví dụ kiến trúc bảo vệ dữ liệu PostgreSQL

Một kiến trúc tham khảo cho ứng dụng nội bộ:

```mermaid
flowchart TB
    U["Người dùng"] --> A["Ứng dụng"]
    A -->|"TLS verify-full"| P["PostgreSQL Primary"]
    P -->|"TLS replication"| R["Standby"]
    P --> W["WAL archive"]
    P --> D["Encrypted volume: data + WAL + temp"]
    R --> RD["Encrypted volume: replica"]
    W --> B["Encrypted backup/object storage"]
    K["KMS / key policy / audit"] --> D
    K --> RD
    K --> B
```

Đây là sơ đồ khái quát. Nếu dùng TDE hoặc mã hóa cột, cần bổ sung phạm vi khóa tương ứng. KMS không nhất thiết trực tiếp mã hóa từng page; nó có thể bảo vệ khóa volume hoặc DEK theo kiến trúc triển khai.

### 12.1. Checklist kết nối

- Máy chủ có `ssl = on`.
- Chứng thư máy chủ còn hiệu lực, SAN đúng hostname.
- Private key được bảo vệ quyền đọc.
- `pg_hba.conf` có chính sách `hostssl` phù hợp và không có rule rộng cho phép hạ xuống kết nối không TLS.
- Client dùng CA tin cậy và `sslmode=verify-full`.
- Mọi hop qua mạng cần bảo vệ, gồm replication và backup transfer, đều dùng TLS hoặc kênh an toàn tương đương.
- Kết nối được kiểm tra qua `pg_stat_ssl` hoặc công cụ client.

### 12.2. Checklist dữ liệu lưu

- Data files và tablespace được mã hóa.
- WAL và WAL archive được mã hóa.
- Temporary files và vùng spill được bảo vệ.
- Backup vật lý, logical dump, snapshot và object storage có mã hóa riêng hoặc storage encryption được xác minh.
- Replica/standby và thiết bị dự phòng có mã hóa at rest.
- Log và export không chứa dữ liệu nhạy cảm ngoài nhu cầu; nếu có thì được bảo vệ phù hợp.
- Khóa nằm trong KMS/HSM hoặc kho bí mật được quản lý, có audit và quyền tối thiểu.
- Quy trình xoay vòng khóa và khôi phục khóa đã được thử.

### 12.3. Checklist kiểm thử

1. Thử kết nối TLS hợp lệ với hostname và CA đúng.
2. Thử hostname không khớp hoặc CA không tin cậy; client phải từ chối.
3. Xác nhận phiên ứng dụng đang dùng TLS qua `pg_stat_ssl`.
4. Kiểm tra tất cả volume, backup và WAL archive bằng công cụ quản trị storage.
5. Khôi phục một backup đã mã hóa bằng quy trình khóa thực tế trong môi trường thử nghiệm.
6. Kiểm tra quyền DBA, app role và quyền giải mã cột theo nguyên tắc tối thiểu.
7. Kiểm tra audit, cảnh báo certificate sắp hết hạn và sự kiện truy cập KMS.

Không có một câu SQL duy nhất chứng minh toàn bộ cluster, WAL, backup và snapshot đã được mã hóa at rest. Cần đối chiếu cấu hình DBMS, hệ điều hành, storage provider, KMS và kiểm thử phục hồi.

## 13. Những hiểu lầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Bật TLS là dữ liệu trong database đã được mã hóa.” | TLS chỉ bảo vệ kết nối; dữ liệu lưu trên đĩa cần cơ chế at-rest riêng. |
| “Mã hóa ổ đĩa ngăn DBA đọc dữ liệu.” | Khi volume đã mở khóa, DBMS/OS có thể đọc dữ liệu rõ theo quyền được cấp. |
| “ssl = on nghĩa mọi client đều dùng TLS.” | Phải kiểm tra từng phiên và chính sách pg_hba/client. |
| “sslmode=require xác minh đúng máy chủ.” | Nó yêu cầu mã hóa nhưng không xác minh hostname như verify-full. |
| “Chứng thư hợp lệ không cần kiểm tra hostname.” | Client cần xác minh SAN/hostname để chống kết nối tới endpoint giả. |
| “Backup nằm cùng volume mã hóa nên mọi bản sao đều được bảo vệ.” | Backup xuất sang nơi khác cần kiểm tra mã hóa và quyền riêng. |
| “Replica thay thế backup.” | Replica có thể sao chép cả thao tác xóa hoặc dữ liệu sai đã commit. |
| “Mã hóa cột luôn cho phép tìm kiếm như văn bản rõ.” | Ciphertext thường không hỗ trợ tìm kiếm/range; cách mã hóa xác định còn làm lộ mẫu trùng. |
| “Hash và encryption là một.” | Hash mật khẩu là một chiều; mã hóa cần khóa để giải mã dữ liệu. |
| “KMS hoạt động thì dữ liệu chắc chắn phục hồi được.” | Cần giữ đúng phiên bản khóa, quyền và thử restore thực tế. |
| “Mã hóa ngăn SQL injection.” | SQL injection vẫn có thể đọc dữ liệu rõ qua quyền của ứng dụng. |
| “Mã hóa bảo vệ dữ liệu trong RAM.” | DBMS/ứng dụng thường cần plaintext khi xử lý; data-in-use cần biện pháp riêng. |

## 14. Bài tập vận dụng

### Bài 1. Phân biệt hai lớp mã hóa

Một công ty đã bật TLS cho ứng dụng kết nối PostgreSQL nhưng lưu backup logical dump trên object storage không mã hóa.

1. Dữ liệu nào đã được bảo vệ?
2. Dữ liệu nào vẫn có nguy cơ bị đọc nếu object storage bị truy cập trái phép?
3. Đề xuất cách bảo vệ bản backup.

### Bài 2. Xác minh máy chủ

Client kết nối bằng `sslmode=require`. Vì sao kết nối có mã hóa nhưng vẫn chưa xác minh đầy đủ danh tính máy chủ? Cần cấu hình gì để xác minh CA và hostname?

### Bài 3. Xác định phạm vi at rest

Một PostgreSQL cluster lưu data files trên volume A, WAL trên volume B, temporary files trên volume C và backup trên object storage D. Chỉ volume A được mã hóa.

Hãy liệt kê các thành phần còn cần được bảo vệ và cách kiểm tra.

### Bài 4. Mã hóa cột hay volume?

Một hệ thống có trường số định danh cá nhân cần giới hạn người có thể đọc ngay cả khi có quyền truy cập DB thông thường. So sánh mã hóa volume và mã hóa ở tầng ứng dụng/cột. Nêu đánh đổi tìm kiếm và quản lý khóa.

### Bài 5. Quản lý khóa

Một DEK mã hóa backup được bọc bởi KEK trong KMS. Tổ chức muốn xoay vòng KEK.

Hãy mô tả quy trình rewrap và vì sao không được xóa KEK cũ trước khi xác minh khả năng khôi phục các bản backup lịch sử.

### Bài 6. Giới hạn bảo vệ

Ứng dụng đã dùng TLS và storage encryption. Một tài khoản ứng dụng bị lộ, kẻ tấn công chạy được truy vấn SELECT trên bảng khách hàng.

Vì sao hai lớp mã hóa không ngăn được việc đọc dữ liệu này? Nêu ít nhất ba biện pháp bổ sung.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** TLS bảo vệ dữ liệu trên đường truyền ứng dụng–DBMS. Logical dump là dữ liệu at rest và có thể chứa nội dung rõ; nếu object storage bị truy cập trái phép, dữ liệu có thể bị đọc. Cần mã hóa backup bằng công cụ hoặc storage encryption của object storage, giới hạn IAM, mã hóa đường truyền upload/download, quản lý khóa tách biệt và thử restore.

**Bài 2.** `require` buộc dùng TLS nhưng không xác minh hostname như `verify-full`. Client cần CA tin cậy qua `sslrootcert`, dùng hostname khớp SAN và đặt `sslmode=verify-full`; chứng thư phải còn hiệu lực và chain hợp lệ.

**Bài 3.** WAL trên B, temp trên C và backup trên D chưa được xác minh mã hóa. Cần mã hóa cả volume B/C, cấu hình mã hóa object storage D hoặc mã hóa backup trước khi upload, bảo vệ snapshot/replica liên quan, kiểm tra KMS/IAM và thực hiện restore thử.

**Bài 4.** Volume encryption bảo vệ thiết bị khi chưa mở khóa nhưng DB và DBA có quyền đọc dữ liệu rõ khi hệ thống chạy. Mã hóa cột/ứng dụng có thể giới hạn phạm vi plaintext nếu khóa tách khỏi DB; đổi lại ứng dụng phải quản lý khóa, tìm kiếm/range/JOIN trên ciphertext bị hạn chế, xoay vòng và phục hồi phức tạp hơn.

**Bài 5.** Tạo KEK mới trong KMS, xác thực quyền, dùng KEK mới bọc lại DEK cũ, cập nhật metadata, kiểm tra giải mã dữ liệu và restore từ backup cũ/mới. Chỉ ngừng KEK cũ sau khi tất cả backup, replica và bản lưu cần thiết không còn phụ thuộc nó. Xóa sớm có thể khiến backup còn nguyên file nhưng không thể giải mã.

**Bài 6.** Ứng dụng cần dữ liệu rõ để trả kết quả; TLS và storage encryption không chặn một tài khoản đã xác thực truy vấn qua DBMS. Biện pháp bổ sung: thu hẹp quyền app role, tách role đọc dữ liệu nhạy cảm, row/column-level controls, MFA/secret rotation, audit và cảnh báo truy vấn bất thường, parameterized queries, vá lỗi và giới hạn mạng.

</details>

## 15. Tổng kết

- **Mã hóa khi truyền** bảo vệ dữ liệu trên đường mạng; TLS còn hỗ trợ xác thực máy chủ nếu client kiểm tra CA và hostname đúng.
- **Mã hóa khi lưu** bảo vệ dữ liệu trên volume, disk, snapshot hoặc backup theo phạm vi được cấu hình; không tự bảo vệ dữ liệu đã được giải mã trên máy chủ đang chạy.
- PostgreSQL có thể dùng TLS qua `ssl = on`, chính sách `hostssl` và client `sslmode=verify-full`; cần kiểm tra từng phiên bằng `pg_stat_ssl`.
- At-rest encryption có thể triển khai ở tầng volume, TDE hoặc cột/ứng dụng. Mỗi tầng có phạm vi, khả năng tìm kiếm và chi phí quản lý riêng.
- Phải bảo vệ data files, WAL, temp, tablespace, backup, snapshot, replica, export và log; không giả định tất cả cùng kế thừa một cấu hình.
- Khóa cần được tách quyền, quản lý qua KMS/HSM hoặc hệ thống phù hợp, xoay vòng có kế hoạch và thử khôi phục.
- Hash mật khẩu khác mã hóa dữ liệu cần đọc lại; dùng password hashing chuyên dụng thay vì lưu mật khẩu có thể giải mã.
- Mã hóa không thay thế xác thực, phân quyền, audit, bảo vệ endpoint, kiểm soát SQL injection, backup và ứng phó sự cố.

Khi thiết kế bảo mật dữ liệu, hãy hỏi: **“Dữ liệu được mã hóa ở đâu, giải mã ở đâu, khóa do ai kiểm soát, và cơ chế này bảo vệ trước loại sự cố nào?”**. Trả lời đủ bốn câu hỏi giúp chọn đúng lớp mã hóa và tránh kỳ vọng rằng một thiết lập duy nhất có thể bảo vệ toàn bộ vòng đời dữ liệu.
