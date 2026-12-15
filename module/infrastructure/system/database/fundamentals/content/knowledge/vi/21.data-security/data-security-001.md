# Xác thực danh tính và phân quyền truy cập

Một ứng dụng quản lý đơn hàng có nhiều loại người dùng: khách hàng xem đơn của chính họ, nhân viên hỗ trợ tra cứu đơn được giao xử lý, nhân viên kho cập nhật trạng thái giao hàng và quản trị viên quản lý cấu hình. Nếu tất cả kết nối tới cơ sở dữ liệu bằng một tài khoản có toàn quyền, một lỗi trong ứng dụng hoặc một thông tin đăng nhập bị lộ có thể làm ảnh hưởng đến toàn bộ dữ liệu.

Để bảo vệ dữ liệu, hệ thống cần trả lời hai câu hỏi khác nhau:

- **Ai đang kết nối?** Đây là bài toán **xác thực (authentication)**: xác minh danh tính của người dùng, ứng dụng hoặc dịch vụ.
- **Danh tính đó được phép làm gì?** Đây là bài toán **phân quyền (authorization)**: xác định tài nguyên nào được đọc, thêm, sửa, xóa hoặc quản trị.

Xác thực thành công không có nghĩa người dùng được phép truy cập mọi bảng. Phân quyền phải gắn với danh tính đã xác thực, vai trò, phạm vi dữ liệu và quy tắc nghiệp vụ. Bài học này thuộc chương **Bảo mật dữ liệu** của học phần **DATABASE_FUNDAMENTALS**, kết nối hệ quản trị cơ sở dữ liệu, mô hình dữ liệu, SQL, khóa và ràng buộc toàn vẹn với cách kiểm soát truy cập và vận hành an toàn.

Các câu lệnh thực hành tập trung vào **PostgreSQL**. Khái niệm và nguyên tắc có thể áp dụng cho DBMS khác, nhưng cú pháp, cơ chế xác thực, quyền và cách xử lý vai trò cần đối chiếu tài liệu của sản phẩm đang dùng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **authentication** với **authorization**, xác thực người dùng với xác thực dịch vụ.
2. Nhận diện principal, account, role, group role, credential, privilege và policy.
3. Giải thích nguyên tắc **least privilege**, phân tách nhiệm vụ và vòng đời quyền truy cập.
4. Mô tả các phương thức xác thực phổ biến: mật khẩu, SCRAM, chứng thư số, Kerberos/LDAP và xác thực qua nền tảng quản lý danh tính.
5. Sử dụng vai trò nhóm và `GRANT`/`REVOKE` để cấp quyền theo nhiệm vụ trong PostgreSQL.
6. Phân biệt quyền kết nối database, quyền dùng schema, quyền trên bảng/cột/sequence và quyền sở hữu đối tượng.
7. Thiết lập quyền mặc định cho đối tượng mới và hiểu giới hạn của `ALTER DEFAULT PRIVILEGES`.
8. Giải thích kiểm soát truy cập theo hàng (Row-Level Security – RLS) và rủi ro khi truyền ngữ cảnh tenant.
9. Nhận diện các rủi ro như tài khoản dùng chung, quyền quá rộng, SQL injection, secret bị lộ và tài khoản không được thu hồi.
10. Thiết kế quy trình kiểm thử, ghi nhận và rà soát quyền truy cập.

## 2. Authentication và Authorization khác nhau thế nào?

### 2.1. Xác thực: chứng minh danh tính

**Authentication (AuthN)** là quá trình kiểm tra một principal có thực sự sở hữu danh tính mà họ khai báo hay không.

Principal có thể là:

- Người dùng cá nhân: nhân viên, khách hàng, quản trị viên.
- Tài khoản ứng dụng: backend của dịch vụ bán hàng.
- Tài khoản dịch vụ: worker xử lý hàng đợi, tác vụ sao lưu hoặc báo cáo.
- Máy chủ hoặc workload: một workload trong môi trường cloud hoặc cụm container.

Credential là bằng chứng dùng để xác thực, chẳng hạn mật khẩu, khóa riêng, chứng thư số, token hoặc vé Kerberos. Credential cần được bảo vệ và có vòng đời riêng.

Ví dụ: người dùng kết nối PostgreSQL bằng tài khoản `report_reader`; máy chủ kiểm tra phương thức xác thực đã cấu hình và xác minh credential. Nếu thành công, kết nối được gắn với role tương ứng.

### 2.2. Phân quyền: xác định hành động được phép

**Authorization (AuthZ)** quyết định principal đã xác thực được phép thực hiện hành động nào trên tài nguyên nào.

Ví dụ:

- `report_reader` được đọc bảng báo cáo.
- `order_writer` được thêm và cập nhật đơn hàng.
- `support_agent` chỉ được xem những đơn thuộc phạm vi hỗ trợ.
- `db_migrator` được tạo hoặc thay đổi cấu trúc bảng trong đợt triển khai.

Một tài khoản có thể xác thực thành công nhưng vẫn nhận lỗi khi truy cập bảng chưa được cấp quyền. Đây là kết quả đúng của cơ chế bảo mật.

### 2.3. Ví dụ luồng truy cập

~~~text
Người dùng / Ứng dụng
        |
        v
Khai báo danh tính + credential
        |
        v
AUTHENTICATION
DBMS / Identity Provider xác minh danh tính
        |
        v
Principal đã xác thực
        |
        v
AUTHORIZATION
Kiểm tra role, privilege, policy, phạm vi dữ liệu
        |
        +---- Không được phép ---> Từ chối
        |
        v
Thực hiện thao tác được cấp quyền
        |
        v
Ghi log / audit theo chính sách
~~~

### 2.4. Những câu hỏi không nên đánh đồng

| Câu hỏi | Cơ chế |
|---|---|
| Ai đang kết nối? | Authentication |
| Credential có hợp lệ không? | Authentication |
| Có được kết nối database không? | Authorization/privilege kết nối |
| Có được đọc bảng `orders` không? | Authorization |
| Có được đọc mọi hàng hay chỉ hàng thuộc tenant của mình? | Authorization theo đối tượng hoặc hàng |
| Có được thay đổi cấu trúc bảng không? | Authorization/ownership và quyền quản trị |

**Ghi nhớ:** AuthN xác định danh tính; AuthZ quyết định quyền của danh tính đó. Một hệ thống an toàn cần cả hai.

## 3. Principal, role, account và credential

### 3.1. Principal và account

**Principal** là thực thể được hệ thống nhận diện trong quyết định bảo mật. Account là một cách biểu diễn principal trong một hệ thống cụ thể. Một người có thể có tài khoản ở hệ điều hành, identity provider, ứng dụng và DBMS; các tài khoản đó không tự động là cùng một danh tính.

Ví dụ, nhân viên `linh.nguyen` đăng nhập ứng dụng bằng SSO. Backend kết nối PostgreSQL bằng tài khoản dịch vụ `orders_api`. DBMS nhìn thấy `orders_api`, không mặc nhiên biết người đang thao tác là `linh.nguyen`.

Nếu cần truy vết tới người dùng cuối, ứng dụng phải truyền danh tính người dùng qua một kênh đáng tin cậy và ghi nhận ở tầng phù hợp. Không nên giả định tên tài khoản DBMS dùng chung có thể thay thế danh tính cá nhân.

### 3.2. Role trong PostgreSQL

PostgreSQL dùng **role** làm đơn vị quản lý danh tính và quyền. Role có thể:

- Có thuộc tính `LOGIN` để đăng nhập.
- Không có `LOGIN` và dùng làm vai trò nhóm để gom quyền.
- Là chủ sở hữu database, schema hoặc đối tượng.
- Có thuộc tính quản trị như `CREATEDB`, `CREATEROLE`, `REPLICATION`, `BYPASSRLS` hoặc `SUPERUSER`.

Ví dụ:

~~~sql
-- Vai trò nhóm: gom quyền đọc.
CREATE ROLE app_reader NOLOGIN;

-- Vai trò nhóm: gom quyền ghi.
CREATE ROLE app_writer NOLOGIN;

-- Tài khoản dùng để kết nối từ backend.
CREATE ROLE orders_api LOGIN;

-- Cho tài khoản kế thừa quyền của các role nhóm.
GRANT app_reader TO orders_api;
GRANT app_writer TO orders_api;
~~~

Trong PostgreSQL, role membership và thuộc tính `INHERIT` ảnh hưởng cách quyền thành viên được sử dụng. Mặc định role mới có `INHERIT`; nếu thay đổi membership option, cần kiểm tra hành vi kế thừa và `SET ROLE` theo phiên bản đang dùng.

### 3.3. Không dùng tài khoản quản trị cho ứng dụng

Ứng dụng chạy thường xuyên không nên kết nối bằng:

- PostgreSQL `SUPERUSER`.
- Tài khoản quản trị hệ thống như `postgres`.
- Tài khoản có `CREATEDB`, `CREATEROLE`, `BYPASSRLS` hoặc quyền thay đổi cấu hình nếu không cần.
- Chủ sở hữu schema/bảng nếu chỉ cần đọc và ghi dữ liệu.

Tài khoản runtime chỉ nên có quyền cần cho các truy vấn nghiệp vụ. Tác vụ migration nên dùng một danh tính riêng, chỉ hoạt động trong quy trình triển khai.

### 3.4. Credential và secret

Credential là dữ liệu nhạy cảm: mật khẩu, private key, client secret, token hoặc chứng thư. Không ghi chúng trực tiếp vào:

- Mã nguồn hoặc repository.
- File cấu hình được commit.
- Log, thông báo lỗi hoặc ticket.
- Ảnh chụp màn hình và tài liệu chia sẻ rộng.
- Câu lệnh shell có thể lưu vào history hoặc xuất hiện trong process list.

Ứng dụng nên lấy secret từ secret manager hoặc kho lưu trữ được bảo vệ, giới hạn người/ứng dụng đọc, có quy trình xoay vòng và thu hồi. Không tái sử dụng mật khẩu cá nhân cho tài khoản dịch vụ.

## 4. Nguyên tắc thiết kế quyền truy cập

### 4.1. Least privilege – quyền tối thiểu

Principal chỉ được cấp quyền cần thiết để hoàn thành nhiệm vụ, trong phạm vi và thời gian cần thiết.

Ví dụ:

- Dịch vụ gửi email chỉ cần đọc địa chỉ và trạng thái thông báo.
- Worker thanh toán chỉ cần cập nhật trạng thái thanh toán qua các thao tác được thiết kế.
- Nhân viên báo cáo chỉ cần SELECT trên các view báo cáo đã được duyệt.
- Tài khoản migration có quyền DDL khi triển khai; tài khoản runtime không cần quyền đó.

Không cấp `ALL PRIVILEGES`, `SUPERUSER` hoặc quyền sở hữu chỉ để “tránh lỗi permission denied”. Khi thiếu quyền, hãy xác định thao tác và tài nguyên cụ thể rồi cấp đúng privilege.

### 4.2. Phân tách nhiệm vụ (separation of duties)

Không nên để một tài khoản vừa tạo người dùng, tự cấp quyền cao nhất, sửa dữ liệu nhạy cảm và xóa audit log. Phân tách các vai trò giúp giảm rủi ro do sai sót hoặc lạm dụng:

| Vai trò | Nhiệm vụ | Quyền điển hình |
|---|---|---|
| `app_reader` | Đọc dữ liệu nghiệp vụ. | SELECT trên bảng/view cần thiết. |
| `app_writer` | Thêm/sửa dữ liệu nghiệp vụ. | INSERT/UPDATE/DELETE giới hạn. |
| `db_migrator` | Triển khai schema. | DDL trong schema được quản lý. |
| `backup_operator` | Sao lưu/khôi phục theo quy trình. | Quyền chuyên biệt, không dùng cho ứng dụng thường. |
| `security_admin` | Quản trị role và chính sách. | CREATEROLE/GRANT OPTION theo phạm vi. |
| `auditor` | Kiểm tra log và quyền. | Đọc nguồn audit được bảo vệ. |

Tên role là ví dụ minh họa; cần ánh xạ theo trách nhiệm thật của tổ chức.

### 4.3. Default deny và cấp quyền có chủ đích

Khi principal chưa được cấp quyền, thao tác nên bị từ chối. Quyền rộng thông qua `PUBLIC`, role chung hoặc schema mặc định cần được rà soát. Đặc biệt, không cấp quyền ghi cho mọi người chỉ để ứng dụng chạy được.

Trong PostgreSQL, quyền mặc định trên database/schema có thể khác theo phiên bản và cách khởi tạo. Hãy kiểm tra quyền hiện tại thay vì giả định mọi cài đặt giống nhau.

Đặc biệt, PostgreSQL thường cấp một số quyền mặc định cho role `PUBLIC`, bao gồm `CONNECT` và `TEMPORARY` trên database mới theo cấu hình mặc định. Quyền trên schema `public` cũng có khác biệt giữa các phiên bản và database được nâng cấp. Nếu cần chính sách default-deny nghiêm ngặt, hãy rà soát và thu hồi quyền `PUBLIC` theo kế hoạch; không chạy REVOKE diện rộng khi chưa xác định tài khoản quản trị và các ứng dụng đang phụ thuộc quyền đó.

### 4.4. Quyền có phạm vi và thời hạn

Một quyền có thể chỉ áp dụng cho:

- Một database hoặc schema.
- Một bảng, view, sequence hoặc function.
- Một số cột.
- Một nhóm hàng theo tenant hoặc người sở hữu.
- Một thời gian triển khai hoặc phiên xử lý có kiểm soát.

Quyền tạm thời nên có thời điểm hết hạn hoặc bước thu hồi rõ ràng. Quyền cấp cho dự án đã kết thúc phải được loại bỏ sau khi hoàn tất công việc.

## 5. Các phương thức xác thực phổ biến

### 5.1. Mật khẩu

Mật khẩu là bí mật mà người dùng chứng minh mình biết. Khi dùng mật khẩu:

- Mỗi principal cần một mật khẩu riêng, đủ mạnh và không tái sử dụng.
- Máy chủ nên lưu **password verifier** bằng cơ chế băm mật khẩu phù hợp, không lưu mật khẩu dạng rõ.
- Mật khẩu phải được gửi qua kênh được bảo vệ bằng TLS.
- Cần có quy trình đặt lại, xoay vòng khi có sự cố và thu hồi credential.

Mật khẩu băm không thay thế mã hóa đường truyền. TLS bảo vệ dữ liệu khi truyền; password hashing bảo vệ verifier khi dữ liệu xác thực bị lộ. Hai lớp giải quyết hai rủi ro khác nhau.

### 5.2. SCRAM trong PostgreSQL

PostgreSQL hỗ trợ phương thức xác thực mật khẩu **SCRAM-SHA-256**. SCRAM là cơ chế challenge-response giúp xác minh người biết mật khẩu mà không gửi mật khẩu nguyên văn như một chuỗi trong giao thức xác thực.

Kiểm tra cấu hình mã hóa mật khẩu:

~~~sql
SHOW password_encryption;
~~~

Khi tạo hoặc đặt lại mật khẩu, nên dùng `scram-sha-256` theo hướng dẫn của phiên bản PostgreSQL. Trong `psql`, có thể dùng lệnh tương tác:

~~~text
\password orders_api
~~~

Lệnh `\password` không phải SQL; nó yêu cầu nhập mật khẩu qua lời nhắc của `psql` và tránh đặt bí mật trực tiếp trong câu lệnh dễ bị lưu ở history. Cần xác nhận client và hệ thống tích hợp hỗ trợ SCRAM trước khi chuyển đổi từ phương thức cũ.

### 5.3. Xác thực bằng chứng thư số

Một dịch vụ có thể xác thực bằng client certificate:

- Máy khách sở hữu private key và chứng thư.
- Máy chủ kiểm tra chứng thư theo CA được tin cậy và quy tắc ánh xạ danh tính.
- Private key phải được bảo vệ; chứng thư có hạn dùng, quy trình gia hạn và thu hồi.

Chứng thư máy khách giúp xác thực workload mà không phải phân phối một mật khẩu dùng chung. Tuy nhiên, chỉ cài TLS server certificate chưa có nghĩa máy khách đã được xác thực bằng client certificate; hai vai trò chứng thư cần phân biệt.

### 5.4. Identity provider và xác thực tập trung

Tổ chức có thể tích hợp DBMS với LDAP, Kerberos/GSSAPI, PAM, chứng thư hoặc nền tảng quản lý danh tính. Lợi ích:

- Tập trung vòng đời tài khoản và chính sách xác thực.
- Hỗ trợ SSO hoặc xác thực theo danh tính tổ chức.
- Thu hồi quyền truy cập từ hệ thống danh tính khi nhân sự rời tổ chức.
- Giảm số lượng mật khẩu riêng cần quản lý.

Tích hợp bên ngoài không tự cấp quyền trên bảng. Sau khi xác thực, DBMS vẫn cần ánh xạ danh tính vào role và kiểm tra privilege/policy.

### 5.5. Một số phương thức không nên dùng tùy tiện

| Phương thức | Đặc điểm | Lưu ý |
|---|---|---|
| `trust` | Không yêu cầu credential đối với kết nối khớp quy tắc. | Chỉ cân nhắc trong môi trường cục bộ cô lập có kiểm soát; không dùng cho mạng ứng dụng. |
| `peer` | Xác minh danh tính hệ điều hành cho kết nối local trên nền tảng hỗ trợ. | Hữu ích cho quản trị cục bộ; cần ánh xạ user đúng. |
| `md5` | Phương thức mật khẩu cũ. | Ưu tiên SCRAM khi client và server hỗ trợ. |
| `password` | Gửi mật khẩu trong cơ chế xác thực của giao thức. | Chỉ sử dụng qua TLS; không nhầm với việc mật khẩu được băm trong kho lưu. |
| `cert` | Xác thực bằng chứng thư client. | Cần quản lý CA, private key, hạn dùng và thu hồi. |

### 5.6. MFA và xác thực nhiều lớp

**Multi-Factor Authentication (MFA)** yêu cầu kết hợp từ hai loại yếu tố trở lên, chẳng hạn thứ người dùng biết (mật khẩu), thứ họ sở hữu (security key) hoặc đặc điểm sinh trắc học. MFA đặc biệt hữu ích cho tài khoản quản trị, truy cập từ xa và cổng quản trị.

MFA thường được thực thi tại identity provider, VPN, bastion hoặc lớp truy cập trung gian. Không nên giả định mọi giao thức đăng nhập database đều có thể tự bật MFA như một tùy chọn đơn giản. Cần xác định MFA bảo vệ chặng nào trong luồng kết nối và có cách nào truy cập vòng qua lớp đó hay không.

## 6. PostgreSQL: kiểm soát kết nối và xác thực

### 6.1. Vai trò của pg_hba.conf

Trong PostgreSQL, `pg_hba.conf` định nghĩa quy tắc xác thực theo loại kết nối, database, role, địa chỉ client và phương thức xác thực. Mỗi dòng có cấu trúc khái quát:

~~~text
# TYPE  DATABASE  USER  ADDRESS          METHOD
hostssl appdb     orders_api 10.20.0.0/16 scram-sha-256
~~~

Đây là ví dụ minh họa cho kết nối TCP dùng TLS (`hostssl`) từ dải mạng được chỉ định và xác thực SCRAM. Cần thay database, role, mạng và phương thức theo môi trường thực tế; không sao chép dải mạng mẫu vào production.

Các điểm quan trọng:

- PostgreSQL xét các dòng theo thứ tự; **dòng khớp đầu tiên** được sử dụng.
- Nếu xác thực theo dòng đầu thất bại, PostgreSQL không tiếp tục thử dòng sau như một danh sách fallback.
- `hostssl` chỉ khớp kết nối TCP có SSL/TLS; cần cấu hình TLS phía máy chủ.
- Quy tắc `local` dành cho kết nối socket local; quy tắc `host` có thể khớp kết nối TCP không mã hóa hoặc mã hóa.
- Thay đổi `pg_hba.conf` cần được reload theo quy trình vận hành; phải giữ đường truy cập quản trị dự phòng để tránh tự khóa mình khỏi máy chủ.

### 6.2. TLS bảo vệ đường truyền

Khi ứng dụng kết nối database qua mạng, TLS bảo vệ tính bí mật và toàn vẹn của dữ liệu truyền. Cấu hình client cần xác minh chứng thư máy chủ và tên máy chủ theo chính sách; chỉ mã hóa mà không xác minh danh tính server có thể chưa đủ để chống kết nối nhầm hoặc máy chủ giả mạo.

Ví dụ chuỗi kết nối PostgreSQL ở phía client:

~~~text
host=db.example.internal
dbname=appdb
user=orders_api
sslmode=verify-full
~~~

Đây là cấu hình minh họa; client cần có CA tin cậy và hostname phải khớp chứng thư. Không đặt mật khẩu trực tiếp vào ví dụ hoặc file cấu hình được commit.

### 6.3. Xác minh cấu hình trước khi triển khai

Quy trình tối thiểu:

1. Kiểm tra phương thức xác thực đang áp dụng cho database và role.
2. Kiểm tra thứ tự quy tắc `pg_hba.conf`.
3. Xác nhận client driver hỗ trợ phương thức mới.
4. Xác nhận TLS server certificate và client trust store.
5. Thử kết nối bằng tài khoản ứng dụng quyền tối thiểu.
6. Thử kết nối thất bại từ một danh tính hoặc mạng không được phép.
7. Giữ một session quản trị đang hoạt động cho tới khi xác nhận quy tắc mới.

Không sửa cấu hình xác thực trên hệ thống đang vận hành chỉ dựa vào một ví dụ; cần có kế hoạch triển khai, kiểm thử và rollback.

## 7. PostgreSQL: cấp quyền theo role và đối tượng

### 7.1. Tạo role nhóm và role ứng dụng

Ví dụ mô hình đơn giản:

~~~sql
CREATE ROLE app_owner NOLOGIN;
CREATE ROLE app_reader NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE orders_api LOGIN INHERIT;

GRANT app_reader TO orders_api;
GRANT app_writer TO orders_api;
~~~

Ý nghĩa:

- `app_owner` sở hữu schema và các đối tượng do quy trình migration tạo.
- `app_reader` gom các quyền đọc cần thiết.
- `app_writer` gom các quyền ghi cần thiết.
- `orders_api` là role đăng nhập của backend; nó kế thừa quyền của các role nhóm theo cấu hình membership.

Trong môi trường thật, có thể tách reader và writer thành hai login role riêng nếu dịch vụ chỉ cần một loại thao tác. Càng ít quyền runtime, phạm vi thiệt hại khi credential bị lộ càng nhỏ.

### 7.2. Tạo schema và cấp quyền kết nối

Giả sử database đã tồn tại và người quản trị có quyền phù hợp:

~~~sql
CREATE SCHEMA app AUTHORIZATION app_owner;

GRANT CONNECT ON DATABASE appdb TO orders_api;

GRANT USAGE ON SCHEMA app TO app_reader, app_writer;
~~~

Các quyền có phạm vi khác nhau:

- `CONNECT` cho phép role mở kết nối tới database.
- `USAGE` trên schema cho phép tham chiếu đối tượng trong schema nếu role có quyền trên chính đối tượng đó.
- `CREATE` trên schema cho phép tạo đối tượng mới trong schema; không cấp quyền này cho tài khoản runtime nếu không cần.

Có quyền `USAGE` trên schema **không tự động** có quyền SELECT trên bảng. Cần cấp riêng privilege cho từng loại đối tượng.

### 7.3. Cấp quyền đọc bảng

~~~sql
GRANT SELECT
ON TABLE app.orders, app.products
TO app_reader;
~~~

Chỉ role thành viên của `app_reader` mới nhận quyền đọc hai bảng này theo đường cấp quyền trên. Không cấp SELECT trên toàn schema nếu ứng dụng chỉ cần một số bảng.

### 7.4. Cấp quyền ghi và sequence

~~~sql
GRANT INSERT, UPDATE
ON TABLE app.orders
TO app_writer;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
~~~

Sequence thường được dùng để sinh giá trị khóa. Quyền ghi bảng không tự động đồng nghĩa với quyền dùng sequence. Nếu ứng dụng chèn hàng dựa trên `nextval()` của sequence, cần cấp privilege phù hợp.

Phân biệt kiểu SERIAL/sequence được gọi trực tiếp với cột GENERATED ... AS IDENTITY: với identity, DBMS sinh giá trị qua cơ chế gắn với cột và quyền INSERT trên bảng là quyền chính mà ứng dụng cần; không cấp thêm quyền sequence chỉ vì nhìn thấy sequence nội bộ. Chỉ cấp quyền sequence riêng khi ứng dụng thực sự gọi sequence hoặc dùng cấu trúc cần privilege đó.

Với PostgreSQL, UPDATE hoặc DELETE dùng cột trong điều kiện lọc/biểu thức cũng có thể cần quyền SELECT trên các cột được đọc. Hãy cấp SELECT cột cần thiết thay vì mở quyền đọc mọi cột nếu dữ liệu nhạy cảm.

### 7.5. Cấp quyền ở cấp cột

Ví dụ một role được đọc mã đơn và trạng thái, không được đọc ghi chú nội bộ:

~~~sql
GRANT SELECT (order_id, status)
ON app.orders
TO support_agent;

GRANT UPDATE (status)
ON app.orders
TO support_agent;
~~~

Quyền cột cho phép thu hẹp dữ liệu mà principal có thể đọc hoặc thay đổi. Nhưng cần kiểm tra các view, function và quyền khác được kế thừa; một quyền SELECT cấp bảng đã tồn tại có thể mở rộng hơn quyền cột dự kiến.

### 7.6. Quyền sở hữu khác với quyền được cấp

Owner của một đối tượng có quyền quản trị đặc biệt đối với đối tượng đó, bao gồm khả năng thay đổi hoặc xóa đối tượng và quản lý quyền. `GRANT SELECT` không biến người nhận thành owner.

Mẫu thiết kế thường dùng:

- Role owner `NOLOGIN` sở hữu schema/bảng.
- Role migration được phép thực hiện thay đổi DDL theo quy trình và có thể `SET ROLE` sang owner khi cần.
- Role runtime chỉ nhận quyền DML cụ thể.

Không dùng tài khoản runtime làm owner chỉ để ứng dụng có thể tự tạo bảng hoặc sửa cấu trúc khi chạy.

## 8. Quyền mặc định, thu hồi và kiểm tra quyền

### 8.1. Quyền cấp cho bảng hiện có không tự áp dụng cho bảng tương lai

Câu lệnh:

~~~sql
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO app_reader;
~~~

chỉ cấp quyền trên các bảng/view phù hợp **đã tồn tại tại thời điểm chạy**. Bảng được tạo sau đó không tự nhận quyền này.

Để cấp quyền mặc định cho đối tượng tương lai do một owner cụ thể tạo:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO app_reader;
~~~

Lệnh trên chỉ ảnh hưởng các đối tượng tương lai được tạo bởi role `app_owner` trong schema `app`. Nó không tự sửa quyền của bảng hiện có, không áp dụng cho mọi owner khác và không tự cấp quyền `USAGE` trên schema.

Người thực hiện `ALTER DEFAULT PRIVILEGES FOR ROLE app_owner` phải có quyền phù hợp, thường là `app_owner` hoặc thành viên được phép quản lý cấu hình của role đó. Nếu migration tạo object bằng một owner khác, default privileges của `app_owner` sẽ không tự áp dụng.

### 8.2. Quyền mặc định cho sequence

Nếu bảng mới dùng sequence và reader/writer cần quyền tương ứng, phải đặt default privilege riêng:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO app_writer;
~~~

Quyền mặc định phụ thuộc **role tạo đối tượng**. Nếu migration chạy dưới một role khác, hãy cấu hình default privileges cho đúng role hoặc bảo đảm migration chuyển sang owner trước khi tạo đối tượng.

### 8.3. Thu hồi quyền

~~~sql
REVOKE UPDATE
ON TABLE app.orders
FROM app_writer;
~~~

Lệnh này thu hồi quyền UPDATE được cấp cho `app_writer` trên bảng. Nếu `orders_api` vẫn nhận quyền UPDATE từ role khác, từ grant khác hoặc qua membership khác, thao tác vẫn có thể được phép.

Do đó, khi thu hồi:

1. Xác định tất cả đường cấp quyền: trực tiếp, role membership, `PUBLIC`, ownership và quyền quản trị.
2. Thu hồi ở đúng role đã nhận grant.
3. Kiểm tra `GRANT OPTION` hoặc quyền cấp lại nếu có.
4. Kiểm tra session và connection pool đang hoạt động.
5. Thử lại bằng chính tài khoản runtime.

### 8.4. GRANT OPTION và quyền cấp lại

`WITH GRANT OPTION` cho phép người nhận quyền cấp tiếp privilege đó cho principal khác. Đây là quyền quản trị có rủi ro cao hơn quyền sử dụng thông thường.

Chỉ cấp `GRANT OPTION` khi có nhu cầu ủy quyền rõ ràng. Khi thu hồi, cần xem xét các grant phụ thuộc đã được cấp thông qua quyền này và quy tắc cascade/restrict của DBMS.

### 8.5. Kiểm tra quyền trong PostgreSQL

PostgreSQL cung cấp các hàm kiểm tra privilege:

~~~sql
SELECT
    has_database_privilege('orders_api', 'appdb', 'CONNECT')
        AS can_connect,
    has_schema_privilege('orders_api', 'app', 'USAGE')
        AS can_use_schema,
    has_table_privilege('orders_api', 'app.orders', 'SELECT')
        AS can_read_orders,
    has_table_privilege('orders_api', 'app.orders', 'UPDATE')
        AS can_update_orders;
~~~

Có thể xem membership:

~~~sql
SELECT
    member_role.rolname AS member,
    granted_role.rolname AS granted_role
FROM pg_auth_members AS m
JOIN pg_roles AS member_role
  ON member_role.oid = m.member
JOIN pg_roles AS granted_role
  ON granted_role.oid = m.roleid
ORDER BY member, granted_role;
~~~

Các truy vấn kiểm tra giúp rà soát cấu hình; kiểm thử cuối cùng vẫn nên chạy bằng login role thực tế trong session mới để xác nhận cả membership, RLS, ownership và cấu hình kết nối.

## 9. Row-Level Security: giới hạn dữ liệu theo hàng

### 9.1. Vì sao quyền SELECT trên bảng đôi khi chưa đủ?

Giả sử một bảng `orders` lưu đơn hàng của nhiều khách hàng hoặc tenant. Cấp SELECT trên bảng cho role ứng dụng cho phép đọc mọi hàng mà privilege đó bao phủ. Nhưng nghiệp vụ có thể yêu cầu:

- Khách hàng chỉ xem đơn của chính họ.
- Nhân viên chỉ xem đơn thuộc khu vực được giao.
- Dịch vụ tenant A không được đọc dữ liệu tenant B.

**Row-Level Security (RLS)** cho phép DBMS áp dụng policy để giới hạn hàng mà một role có thể đọc hoặc thay đổi. RLS bổ sung cho quyền bảng/cột; principal vẫn cần privilege SQL thông thường để thực hiện thao tác.

### 9.2. Bật RLS và tạo policy trong PostgreSQL

Ví dụ bảng đa tenant:

~~~sql
CREATE TABLE app.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;
~~~

Tạo policy minh họa dựa trên ngữ cảnh tenant:

~~~sql
CREATE POLICY orders_tenant_policy
ON app.orders
TO orders_api
USING (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
)
WITH CHECK (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
);
~~~

Ý nghĩa:

- `USING` giới hạn những hàng role được phép nhìn thấy hoặc tác động tới theo thao tác áp dụng.
- `WITH CHECK` kiểm tra hàng mới hoặc trạng thái hàng sau UPDATE có thỏa policy không.
- Nếu ngữ cảnh `app.tenant_id` chưa được thiết lập, biểu thức so sánh cho kết quả không đúng; truy vấn không được mở rộng thành đọc mọi tenant.

PostgreSQL policy mặc định là **PERMISSIVE**. Nhiều policy permissive áp dụng cho cùng role/command được kết hợp theo OR; chỉ cần một policy permissive cho phép là hàng có thể qua lớp đó. Policy **RESTRICTIVE** được kết hợp theo AND với các policy áp dụng. Vì vậy, thêm một policy permissive rộng có thể vô tình mở rộng quyền dù policy tenant cũ vẫn còn. Khi thiết kế nhiều policy, hãy lập bảng role/command và kiểm thử kết quả kết hợp, không đọc từng policy một cách cô lập.

Role còn cần quyền SQL tương ứng, ví dụ:

~~~sql
GRANT USAGE ON SCHEMA app TO orders_api;
GRANT SELECT, INSERT, UPDATE ON app.orders TO orders_api;
GRANT USAGE, SELECT ON SEQUENCE app.orders_order_id_seq TO orders_api;
~~~

Tên sequence trong ví dụ phụ thuộc cách tạo bảng và cấu hình; hãy kiểm tra tên thực tế trước khi cấp quyền.

### 9.3. Thiết lập ngữ cảnh trong transaction

Backend đã xác thực người dùng và xác định tenant theo dữ liệu tin cậy có thể đặt ngữ cảnh cục bộ trong transaction:

~~~sql
BEGIN;

SET LOCAL app.tenant_id = '42';

SELECT order_id, status, total_amount
FROM app.orders
ORDER BY order_id;

COMMIT;
~~~

`SET LOCAL` chỉ giữ giá trị đến hết transaction, giúp giảm nguy cơ ngữ cảnh rò rỉ qua connection pool. Mỗi request phải bắt đầu transaction và thiết lập tenant đã xác minh trước khi truy vấn dữ liệu; nếu transaction rollback hoặc kết thúc, thiết lập cục bộ được hoàn nguyên.

### 9.4. Giới hạn bảo mật của custom session setting

**Không xem `app.tenant_id` là bằng chứng danh tính nếu principal không đáng tin cậy có thể tự chạy SQL.** Một role PostgreSQL có quyền thực thi SQL tùy ý có thể tự đặt custom setting sang tenant khác rồi truy vấn lại. Vì vậy, mẫu trên chỉ an toàn khi:

- Người dùng cuối không kết nối trực tiếp bằng role backend.
- Backend xác thực danh tính và xác định tenant từ nguồn tin cậy.
- Backend chỉ cho chạy truy vấn đã kiểm soát, dùng parameter binding và không cho phép SQL tùy ý.
- Mọi đường truy cập dữ liệu đều đi qua transaction thiết lập context đúng.
- Role ứng dụng không sở hữu bảng, không có `BYPASSRLS` và không có quyền quản trị vượt qua policy.

Nếu người dùng hoặc tenant có kết nối SQL trực tiếp, cần thiết kế danh tính DBMS riêng, ánh xạ role không thể tự giả mạo hoặc cơ chế bảo vệ mạnh hơn. RLS không thể sửa một mô hình xác thực đã cho phép principal giả danh tenant.

### 9.5. Chủ sở hữu bảng và RLS

Trong PostgreSQL:

- Superuser và role có thuộc tính `BYPASSRLS` bỏ qua RLS.
- Chủ sở hữu bảng thường bỏ qua policy, trừ khi bật `FORCE ROW LEVEL SECURITY`.
- Khi bật FORCE, owner cũng chịu policy trong các thao tác thông thường; superuser và `BYPASSRLS` vẫn có quyền vượt qua.

Có thể yêu cầu owner chịu RLS:

~~~sql
ALTER TABLE app.orders FORCE ROW LEVEL SECURITY;
~~~

Đây là lớp bảo vệ bổ sung, không phải lý do để dùng owner hoặc superuser cho ứng dụng. Những thao tác cấp bảng như `TRUNCATE` không được RLS lọc theo hàng; phải kiểm soát privilege đó riêng.

### 9.6. RLS không thay thế quyền bảng

Nếu role không có SELECT trên bảng, policy cho phép một số hàng cũng không tự cấp SELECT. Ngược lại, nếu role có SELECT nhưng RLS bật và không có policy áp dụng, PostgreSQL áp dụng **default deny** cho hàng.

Kiểm thử cần bao gồm cả:

- Role không có privilege bảng.
- Role có privilege bảng nhưng không có policy.
- Role có policy và context hợp lệ.
- Context không có hoặc không hợp lệ.
- Hàng mới mang tenant khác.
- Owner, superuser và role `BYPASSRLS`.

Có thể thử bằng role ứng dụng trong một transaction kiểm thử:

~~~sql
BEGIN;
SET ROLE orders_api;
SET LOCAL app.tenant_id = '42';
SELECT order_id, tenant_id FROM app.orders ORDER BY order_id;
ROLLBACK;
~~~

Việc `SET ROLE` trong ví dụ yêu cầu session kiểm thử có quyền chuyển sang role đó. Đây là cách kiểm tra privilege/RLS trong môi trường thử nghiệm; không dùng tài khoản quản trị để thay thế kiểm thử bằng login runtime thật.

## 10. View, function và ranh giới quyền

### 10.1. Dùng view để cung cấp giao diện dữ liệu hẹp

View có thể chỉ đưa ra những cột ứng dụng hoặc người dùng cần:

~~~sql
CREATE VIEW app.order_summary AS
SELECT order_id, customer_id, status, total_amount
FROM app.orders;

GRANT SELECT
ON app.order_summary
TO report_reader;
~~~

View giúp tách cấu trúc lưu trữ khỏi giao diện truy vấn và có thể ẩn các cột nhạy cảm. Tuy nhiên, view không tự động bảo đảm mọi quy tắc hàng/cột: cần hiểu quyền thực thi view theo owner/invoker, tùy chọn bảo mật của DBMS và cách RLS tương tác với view.

Trong PostgreSQL 15 trở lên có tùy chọn `security_invoker` cho view. Hãy chọn semantics phù hợp, kiểm thử bằng role thực tế và không suy luận rằng cấp quyền SELECT trên view luôn tương đương với cấp quyền trên bảng gốc.

### 10.2. Function có quyền SECURITY DEFINER

PostgreSQL cho phép function chạy với quyền của owner bằng `SECURITY DEFINER`. Cơ chế này hữu ích khi muốn cung cấp một thao tác hẹp mà không cấp trực tiếp mọi quyền trên bảng cho ứng dụng.

Nhưng function như vậy có rủi ro nếu:

- `search_path` cho phép principal tạo object giả mạo tên object được function tham chiếu.
- SQL động ghép chuỗi từ dữ liệu người dùng.
- Function có quyền quá rộng so với thao tác cần cung cấp.
- EXECUTE được cấp cho `PUBLIC` hoặc role không phù hợp.

Nguyên tắc giảm rủi ro:

1. Dùng schema tin cậy và cố định `search_path` an toàn trong function.
2. Định danh object bằng schema rõ ràng khi phù hợp.
3. Dùng parameter binding; kiểm soát chặt identifier trong SQL động.
4. Thu hồi EXECUTE khỏi `PUBLIC` nếu function không dành cho mọi role.
5. Chỉ cấp EXECUTE cho role nghiệp vụ cần dùng.
6. Kiểm tra function owner và quyền mà owner đang có.

### 10.3. Quyền thực thi function

Ví dụ cấp quyền:

~~~sql
REVOKE EXECUTE
ON FUNCTION app.close_order(BIGINT)
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION app.close_order(BIGINT)
TO order_operator;
~~~

Kiểu tham số trong chữ ký phải khớp function thật. Khi thu hồi quyền, hãy kiểm tra cả grant trực tiếp, membership và các function khác mà role có thể gọi.

## 11. Ngăn SQL injection và bảo vệ danh tính ứng dụng

### 11.1. Không ghép dữ liệu người dùng vào SQL

Mẫu không an toàn:

~~~text
sql = "SELECT * FROM app.orders WHERE customer_id = " + input
~~~

Nếu dữ liệu đầu vào có thể thay đổi cấu trúc câu SQL, người dùng có thể làm ứng dụng chạy câu lệnh ngoài ý định. Với một connection có quyền rộng, hậu quả có thể bao gồm đọc, sửa hoặc xóa dữ liệu ngoài phạm vi.

Dùng parameterized query:

~~~sql
SELECT order_id, status
FROM app.orders
WHERE customer_id = $1;
~~~

`$1` là placeholder kiểu PostgreSQL trong prepared statement/driver; cú pháp placeholder cụ thể có thể khác theo thư viện. Giá trị được truyền riêng, không nối trực tiếp vào chuỗi SQL.

### 11.2. Identifier động cần allowlist

Parameter binding thường áp dụng cho **giá trị**, không thay thế tên bảng, tên cột hoặc từ khóa SQL. Nếu ứng dụng cần chọn cột sắp xếp, hãy ánh xạ lựa chọn vào danh sách cho phép:

~~~text
allowed_sort_columns = {
    "date": "created_at",
    "amount": "total_amount"
}
~~~

Chỉ dùng identifier đã được kiểm tra/quote đúng theo driver hoặc thư viện. Không đưa tên cột do người dùng gửi thẳng vào câu SQL.

### 11.3. Quyền tối thiểu giảm tác động của SQL injection

Parameterized query là lớp phòng vệ quan trọng. Nếu lỗi injection vẫn xảy ra, role runtime chỉ có SELECT trên một số view hoặc DML giới hạn sẽ làm giảm phạm vi tác động. Tài khoản runtime không nên có quyền:

- Tạo/xóa database hoặc role.
- Thay đổi schema không liên quan.
- Đọc bảng bí mật không cần thiết.
- Tắt RLS hoặc dùng `BYPASSRLS`.
- Đọc file hệ thống, mở extension hoặc thực hiện thao tác quản trị ngoài nghiệp vụ.

Không có một biện pháp đơn lẻ thay thế cho xác thực, phân quyền, parameter binding, kiểm tra đầu vào và giám sát.

### 11.4. Danh tính kết nối dùng chung và người dùng cuối

Trong kiến trúc phổ biến, nhiều request của người dùng cuối đi qua cùng một backend và cùng DB login role. DBMS chỉ nhìn thấy tài khoản backend; nếu cần audit theo người dùng, ứng dụng phải ghi lại actor đã xác thực trong log/audit có kiểm soát.

Không tin giá trị `user_id` hoặc `tenant_id` do client gửi trực tiếp. Backend phải xác minh quyền truy cập đối tượng từ identity/session đáng tin cậy trước khi thực hiện truy vấn. Nếu dùng RLS theo session context, việc đặt context cũng phải do backend đáng tin cậy kiểm soát như đã nêu ở mục trước.

## 12. Vòng đời tài khoản và quản lý quyền

### 12.1. Cấp quyền (provisioning)

Một yêu cầu truy cập nên xác định:

- Người hoặc workload cần truy cập.
- Mục đích nghiệp vụ và chủ sở hữu dữ liệu phê duyệt.
- Database, schema, bảng, cột hoặc policy cần dùng.
- Hành động cần thiết: đọc, ghi, thực thi function hay quản trị.
- Thời điểm bắt đầu và thời điểm kết thúc nếu quyền có thời hạn.

Sau phê duyệt, cấp role theo nhóm nhiệm vụ đã định nghĩa. Không tạo quyền riêng tùy tiện cho từng request nếu một role nhóm đã mô tả đúng nhiệm vụ.

### 12.2. Thay đổi vai trò (mover)

Khi nhân viên chuyển nhóm hoặc dịch vụ đổi nhiệm vụ:

1. Xác định quyền cũ không còn cần thiết.
2. Thu hồi quyền cũ.
3. Cấp role mới theo nhiệm vụ mới.
4. Kiểm tra các role membership và quyền gián tiếp.
5. Xác minh bằng session của principal sau thay đổi.

Chỉ thêm role mới mà không loại bỏ role cũ có thể làm quyền tích lũy theo thời gian.

### 12.3. Thu hồi khi rời tổ chức hoặc kết thúc dịch vụ (deprovisioning)

Khi một nhân viên rời tổ chức, workload bị ngừng hoặc vendor hết hợp đồng:

- Vô hiệu hóa danh tính tại identity provider.
- Ngăn kết nối mới tới DBMS.
- Thu hồi membership và privilege không còn cần.
- Xoay vòng secret có thể đã được principal đó biết.
- Xử lý session đang mở theo quy trình vận hành.
- Giữ lại log và bằng chứng audit theo chính sách lưu trữ.

Trong PostgreSQL, có thể ngăn role đăng nhập mới:

~~~sql
ALTER ROLE orders_api NOLOGIN;
~~~

NOLOGIN không tự kết thúc các session đang tồn tại. Khi cần ngắt session, quản trị viên phải đánh giá tác động rồi mới dùng cơ chế chấm dứt backend phù hợp. Không chạy lệnh ngắt kết nối trên hệ thống sản xuất nếu chưa xác định đúng role và phạm vi ảnh hưởng.

### 12.4. Xoay vòng credential

Credential nên được xoay vòng:

- Theo chính sách rủi ro và khả năng của hệ thống.
- Khi nhân sự hoặc nhà cung cấp có quyền truy cập rời đi.
- Khi nghi ngờ secret bị lộ hoặc xuất hiện trong log/repository.
- Khi thay đổi workload, môi trường hoặc trust boundary.

Quy trình xoay vòng cần phối hợp secret manager, ứng dụng, connection pool và DBMS. Thay mật khẩu ở DBMS mà không cập nhật secret được ứng dụng sử dụng sẽ gây lỗi kết nối; cập nhật secret trước khi DBMS chấp nhận credential mới cũng có thể làm gián đoạn dịch vụ.

Với dịch vụ quan trọng, cân nhắc tạo danh tính thay thế, chuyển workload sang danh tính mới, xác minh hoạt động rồi thu hồi danh tính cũ để giảm thời gian gián đoạn.

### 12.5. Tài khoản khẩn cấp (break-glass)

Một số sự cố cần quyền quản trị tạm thời. Tài khoản break-glass phải:

- Được lưu và bảo vệ tách biệt với tài khoản thường.
- Chỉ sử dụng khi có lý do và phê duyệt theo quy trình.
- Có xác thực mạnh, giám sát và ghi nhận người sử dụng.
- Được giới hạn thời gian và phạm vi.
- Được đổi credential và rà soát sau khi dùng.

Không dùng tài khoản break-glass cho công việc hàng ngày hoặc cho ứng dụng.

## 13. Audit và giám sát truy cập

### 13.1. Cần ghi nhận những gì?

Tùy mức nhạy cảm của hệ thống, audit có thể cần ghi nhận:

- Đăng nhập thành công/thất bại, danh tính, nguồn kết nối và thời điểm.
- Tạo, đổi, vô hiệu hóa role và membership.
- Cấp/thu hồi privilege, thay đổi owner và policy.
- Thay đổi schema, bảng, view, function hoặc cấu hình bảo mật.
- Truy cập hoặc thay đổi dữ liệu nhạy cảm theo phạm vi cần giám sát.
- Thao tác quản trị, sử dụng quyền khẩn cấp và lỗi phân quyền.

Không phải mọi SELECT đều cần ghi toàn bộ nội dung và giá trị tham số. Hãy xác định yêu cầu kiểm toán, hiệu năng, quyền riêng tư và dung lượng trước khi bật logging quá rộng.

### 13.2. PostgreSQL logging và audit extension

PostgreSQL có các thiết lập logging kết nối và câu lệnh. Ví dụ các tham số cấu hình có thể được cân nhắc:

~~~text
log_connections = on
log_disconnections = on
log_statement = 'ddl'
~~~

Đây là ví dụ định hướng; tên tham số, phạm vi áp dụng và yêu cầu reload/restart phải kiểm tra theo phiên bản. log_statement = 'ddl' ghi các câu lệnh DDL, không phải nhật ký đầy đủ mọi lần đọc/ghi dữ liệu.

Tổ chức cần audit chi tiết hơn có thể đánh giá extension như **pgAudit** nếu phù hợp với phiên bản, chính sách và khả năng vận hành. Extension không thay thế kiểm soát quyền; cần cấu hình loại sự kiện, lọc dữ liệu nhạy cảm, kiểm tra dung lượng và thử hiệu năng.

### 13.3. Bảo vệ chính log audit

Audit log chỉ có giá trị nếu người bị giám sát không thể tùy ý sửa hoặc xóa bằng chính quyền ứng dụng:

- Gửi log tới nơi lưu trữ riêng hoặc hệ thống log tập trung.
- Hạn chế quyền đọc và quản trị log.
- Đồng bộ thời gian giữa các máy.
- Bảo vệ log khỏi sửa đổi trái phép và đặt thời hạn lưu giữ.
- Không ghi mật khẩu, token, private key hoặc dữ liệu nhạy cảm không cần thiết.
- Rà soát cảnh báo và bảo đảm có người chịu trách nhiệm xử lý.

### 13.4. Phân biệt log ứng dụng và audit DBMS

Log ứng dụng có thể ghi người dùng cuối, request ID, tenant và nghiệp vụ. Log DBMS thường ghi role kết nối, session, câu lệnh hoặc sự kiện database. Hai nguồn bổ sung cho nhau:

| Nguồn | Thông tin hữu ích |
|---|---|
| Identity provider | Danh tính, MFA/SSO, thay đổi trạng thái người dùng. |
| Ứng dụng | Người dùng cuối, request ID, tenant đã xác minh, hành động nghiệp vụ. |
| DBMS | Role kết nối, session, privilege, lỗi truy cập, DDL/DML theo cấu hình audit. |
| Hệ thống mạng | Nguồn kết nối, luồng truy cập, TLS và sự kiện bất thường. |

Muốn ghép các nguồn cần thời gian đồng bộ và correlation ID phù hợp. Không coi một trường application_name do client tự đặt là bằng chứng danh tính đáng tin cậy nếu client không được kiểm soát.

## 14. Ma trận kiểm thử phân quyền

### 14.1. Lập ma trận theo nhiệm vụ

Ví dụ:

| Principal/role | Xem đơn | Sửa trạng thái | Xem ghi chú nội bộ | Quản trị schema |
|---|---:|---:|---:|---:|
| report_reader | Có, qua view báo cáo | Không | Không | Không |
| support_agent | Có, trong phạm vi được giao | Có, cột trạng thái | Không | Không |
| orders_api | Theo policy ứng dụng/RLS | Theo nhiệm vụ backend | Chỉ khi cần | Không |
| db_migrator | Theo quyền migration | Theo quy trình triển khai | Theo phê duyệt | Có, trong schema được quản lý |
| security_admin | Không mặc định | Không mặc định | Không mặc định | Quản trị role/policy theo phạm vi |

Ma trận này là đặc tả cần kiểm chứng. Không phải vì một role có tên support_agent mà DBMS tự hiểu quyền nghiệp vụ; phải ánh xạ ma trận thành GRANT, role membership, view và RLS policy.

### 14.2. Kiểm thử dương và âm

Với mỗi quyền:

- **Positive test:** principal hợp lệ thực hiện thao tác được phép.
- **Negative test:** principal không hợp lệ thử cùng thao tác và phải bị từ chối hoặc không nhìn thấy hàng.
- **Boundary test:** thử dữ liệu tenant khác, cột nhạy cảm, object mới và trường hợp context chưa thiết lập.
- **Privilege path test:** kiểm tra quyền đến từ role trực tiếp, role nhóm, PUBLIC, owner hay quyền quản trị.

Không chỉ kiểm thử tài khoản quản trị. Phải chạy bằng đúng login role mà ứng dụng dùng trong production.

### 14.3. Kiểm thử RLS đa tenant

Với policy tenant, tối thiểu cần xác minh:

1. Tenant A đọc được hàng A.
2. Tenant A không đọc được hàng B.
3. Tenant A không thể UPDATE hàng B.
4. Tenant A không thể INSERT hàng có tenant_id = B.
5. Context bị thiếu không làm lộ mọi hàng.
6. Connection pool không giữ context tenant A khi phục vụ request tenant B.
7. Owner, superuser và BYPASSRLS được kiểm soát riêng.
8. Các đường truy cập qua view/function cũng tuân thủ ý đồ bảo mật.

### 14.4. Rà soát quyền định kỳ

Một đợt review nên tìm:

- Role LOGIN không có owner hoặc mục đích rõ ràng.
- Role không dùng trong thời gian dài.
- Role có SUPERUSER, CREATEROLE, CREATEDB hoặc BYPASSRLS ngoài nhu cầu.
- Quyền cấp trực tiếp thay vì qua role nhóm có kiểm soát.
- Membership cũ không được thu hồi.
- Quyền trên schema/database và PUBLIC quá rộng.
- Bảng mới không nhận default privileges dự kiến.
- Tài khoản ứng dụng đang sở hữu object hoặc có quyền DDL không cần thiết.
- RLS policy thiếu, quá rộng hoặc không bao phủ đường ghi.

## 15. Những lỗi bảo mật thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng một tài khoản SUPERUSER cho mọi dịch vụ | Một credential bị lộ có thể kiểm soát toàn DBMS. | Tách login role theo workload và cấp quyền tối thiểu. |
| Nhầm xác thực thành phân quyền | Người đăng nhập hợp lệ có thể được cấp quyền quá rộng. | Kiểm tra privilege và policy sau AuthN. |
| Dùng chung tài khoản giữa người và dịch vụ | Khó truy vết actor và thu hồi đúng phạm vi. | Tách danh tính cá nhân, runtime và migration. |
| Chỉ cấp quyền bảng mà quên schema | Truy vấn thất bại hoặc phải mở quyền schema quá rộng để sửa tạm. | Cấp USAGE đúng schema và privilege đối tượng riêng. |
| Chỉ cấp quyền cho bảng hiện có | Bảng mới không có quyền theo ý định. | Cấu hình ALTER DEFAULT PRIVILEGES theo owner tạo object. |
| Nghĩ REVOKE trực tiếp là đủ | Quyền vẫn còn qua membership hoặc grant khác. | Rà soát mọi đường cấp quyền và thử lại bằng role thực tế. |
| Cho ứng dụng sở hữu bảng | Runtime có thể thay đổi cấu trúc hoặc quản lý quyền ngoài nhu cầu. | Dùng owner NOLOGIN và role migration riêng. |
| Bật RLS nhưng dùng owner/SUPERUSER cho runtime | RLS có thể bị bypass. | Tách owner, không cấp BYPASSRLS và kiểm thử bằng login runtime. |
| Tin session setting do client tự gửi | Client có thể giả mạo tenant/user context. | Chỉ backend đáng tin cậy thiết lập context; không cho SQL tùy ý. |
| Dùng SECURITY DEFINER với search_path không an toàn | Có thể thực thi object giả mạo bằng quyền owner. | Cố định search_path, schema-qualify, giới hạn EXECUTE. |
| Ghép input vào SQL | SQL injection có thể vượt phạm vi nghiệp vụ. | Parameterized query và allowlist identifier. |
| Lưu secret trong source hoặc log | Credential có thể bị sao chép và tái sử dụng. | Secret manager, phân quyền đọc và xoay vòng. |
| Không thu hồi tài khoản khi nhân sự rời đi | Quyền tồn tại lâu hơn nhu cầu. | Quy trình joiner-mover-leaver và review định kỳ. |
| Không audit grant và thay đổi role | Khó phát hiện hoặc điều tra mở rộng quyền. | Ghi nhận thay đổi quyền và bảo vệ log riêng. |

## 16. Bài tập tự kiểm tra

### Câu 1. Authentication và authorization

Một nhân viên đăng nhập database thành công nhưng SELECT trên bảng payroll bị từ chối. Cơ chế nào đang hoạt động đúng?

**Đáp án:** authentication đã xác minh danh tính; authorization từ chối vì principal không có quyền đọc bảng. Hai kết quả không mâu thuẫn.

### Câu 2. Role nhóm

Vì sao nên cấp quyền SELECT cho app_reader rồi cho report_api làm thành viên, thay vì cấp từng quyền trực tiếp cho mọi login role?

**Đáp án:** role nhóm gom quyền theo nhiệm vụ, giảm lặp cấu hình, giúp review và thu hồi dễ hơn. Vẫn cần kiểm tra membership và quyền kế thừa.

### Câu 3. Quyền schema

Một role có USAGE trên schema app nhưng không có SELECT trên bảng app.orders. Role có đọc được bảng không?

**Đáp án:** không. USAGE cho phép tham chiếu đối tượng trong schema; quyền SELECT trên bảng phải được cấp riêng.

### Câu 4. Sequence

Ứng dụng INSERT vào bảng có cột sinh mã bằng sequence và nhận lỗi permission denied khi gọi nextval(). Cần kiểm tra điều gì?

**Đáp án:** kiểm tra sequence thực tế được dùng và cấp quyền USAGE phù hợp nếu ứng dụng gọi sequence trực tiếp hoặc dùng kiểu sinh mã cần privilege sequence. Không cấp quyền rộng toàn database để chữa lỗi.

### Câu 5. Default privileges

Đã chạy GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_reader. Bảng tạo ngày mai có tự nhận quyền SELECT không?

**Đáp án:** không. Câu lệnh áp dụng các bảng hiện có. Cần ALTER DEFAULT PRIVILEGES cho đúng role tạo object và schema.

### Câu 6. Thu hồi quyền

Đã REVOKE UPDATE trực tiếp từ orders_api, nhưng tài khoản vẫn cập nhật được. Vì sao?

**Đáp án:** có thể quyền vẫn đến từ role nhóm, grant khác, PUBLIC, ownership hoặc quyền quản trị. Cần rà soát toàn bộ đường cấp quyền.

### Câu 7. RLS

Role có SELECT trên bảng và RLS được bật nhưng không có policy áp dụng. PostgreSQL xử lý thế nào?

**Đáp án:** mặc định từ chối truy cập hàng theo RLS (default deny). RLS không tự cấp privilege bảng.

### Câu 8. Tenant context

Một người dùng cuối có thể chạy SQL tùy ý bằng role backend và tự đặt app.tenant_id = '99'. Policy RLS dựa vào setting đó có đủ bảo vệ tenant không?

**Đáp án:** không. Người dùng có thể tự giả mạo context. Chỉ backend đáng tin cậy được thiết lập context sau khi xác minh danh tính; không cấp SQL tùy ý cho người dùng cuối.

### Câu 9. Chủ sở hữu bảng

Vì sao không nên cho tài khoản runtime sở hữu bảng có RLS?

**Đáp án:** owner thường bypass RLS trừ khi FORCE ROW LEVEL SECURITY được bật; runtime cũng có thể có quyền quản trị object vượt nhu cầu. Tách owner NOLOGIN khỏi login runtime.

### Câu 10. SQL injection

Vì sao parameterized query an toàn hơn nối chuỗi input vào SQL?

**Đáp án:** giá trị được truyền tách khỏi cấu trúc câu lệnh, không thể thay đổi cú pháp SQL theo cách nối chuỗi. Identifier động vẫn phải được allowlist và quote an toàn.

### Câu 11. Thu hồi tài khoản

Một nhân viên rời tổ chức. Chỉ đặt role PostgreSQL thành NOLOGIN đã hoàn tất thu hồi chưa?

**Đáp án:** chưa. NOLOGIN ngăn kết nối mới nhưng session đang mở có thể vẫn hoạt động. Cần vô hiệu hóa identity, thu hồi membership/secret, xử lý session và giữ audit theo quy trình.

### Câu 12. Kiểm thử quyền

Hãy nêu ít nhất bốn kiểm thử cần có cho một role hỗ trợ khách hàng chỉ được xem đơn thuộc tenant được giao.

**Gợi ý đáp án:** đọc được đơn tenant được giao; không đọc được tenant khác; không cập nhật/insert tenant khác; context thiếu phải default deny; context không rò qua connection pool; không bypass qua view/function; thử bằng login role thật.

## 17. Ghi nhớ

1. **Authentication** xác minh danh tính; **authorization** quyết định danh tính đó được làm gì trên tài nguyên nào. Xác thực thành công không tự cấp quyền dữ liệu.
2. Dùng principal và role riêng cho người dùng, ứng dụng, migration và quản trị; ưu tiên **least privilege**, phân tách nhiệm vụ và role nhóm.
3. Credential là secret cần bảo vệ, xoay vòng và thu hồi. SCRAM xác thực mật khẩu; TLS bảo vệ đường truyền và cần xác minh danh tính máy chủ.
4. Trong PostgreSQL, quyền database, schema, bảng, cột, sequence và ownership là các lớp riêng. USAGE trên schema không tự cấp SELECT trên bảng.
5. GRANT cấp quyền; REVOKE phải rà soát mọi đường cấp quyền. ALTER DEFAULT PRIVILEGES chỉ áp dụng đối tượng tương lai do role tạo object tương ứng.
6. RLS giới hạn hàng nhưng không thay thế privilege bảng. Owner, superuser và role BYPASSRLS có thể vượt policy; TRUNCATE không được lọc theo hàng.
7. RLS dựa trên session context chỉ đáng tin khi context do backend đã xác thực thiết lập và người dùng cuối không thể tự chạy SQL để giả mạo tenant.
8. View và SECURITY DEFINER có thể cung cấp giao diện quyền hẹp nhưng cần kiểm soát owner, search_path, EXECUTE và SQL động.
9. Parameterized query ngăn SQL injection qua giá trị; identifier động cần allowlist. Quyền tối thiểu giảm tác động nếu lớp ứng dụng có lỗi.
10. Vòng đời quyền gồm cấp, thay đổi, thu hồi, xoay vòng credential, break-glass, audit và review định kỳ. Kiểm thử phải có cả trường hợp được phép lẫn bị từ chối.
