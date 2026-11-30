# Xoay vòng database credential và cập nhật ứng dụng trên Alibaba Cloud

## 1. Mục tiêu học tập

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ hạ tầng VPC, ECS, RDS đến container, serverless, giám sát và bảo mật. Bài này thuộc chương **Bảo vệ dữ liệu và bí mật**, tập trung vào một thao tác bảo mật có ảnh hưởng trực tiếp đến tính sẵn sàng: **xoay vòng thông tin đăng nhập cơ sở dữ liệu và làm cho ứng dụng sử dụng credential mới mà không gián đoạn dịch vụ**.

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa lưu credential trong kho bí mật, thay giá trị secret và thay mật khẩu thực sự trên database.
2. Thiết kế tích hợp **Key Management Service (KMS) Secrets Manager** với **ApsaraDB RDS**, ứng dụng chạy trên ECS hoặc Container Service for Kubernetes (ACK).
3. So sánh **single-account rotation** và **dual-account rotation**; chọn chiến lược dựa trên yêu cầu tính sẵn sàng.
4. Xử lý secret version, cache, vòng đời connection pool và cập nhật cấu hình ứng dụng khi tài khoản hoặc mật khẩu thay đổi.
5. Lập kế hoạch kiểm thử, giám sát, phục hồi và ứng phó khi rotation không hoàn thành hoặc gây lỗi kết nối.

## 2. Bài toán: mật khẩu đã thay nhưng ứng dụng vẫn dùng bản cũ

Một ứng dụng đặt hàng dùng MySQL trên ApsaraDB RDS. Lúc đầu nhóm triển khai đưa thông tin đăng nhập vào tệp cấu hình:

~~~yaml
# Ví dụ KHÔNG NÊN dùng trong môi trường thật
spring:
  datasource:
    url: jdbc:mysql://rds.example.internal:3306/orders
    username: orders_app
    password: DO_NOT_USE_HARDCODED_PASSWORD
~~~

Rủi ro không chỉ đến từ việc mật khẩu có thể xuất hiện trong mã nguồn, bản build, log hoặc bản sao lưu cấu hình. Khi đội bảo mật đặt lại mật khẩu trong RDS, các tiến trình đang chạy có thể vẫn giữ mật khẩu cũ. Kết nối đã mở có thể còn hoạt động một thời gian, nhưng lúc connection pool mở kết nối mới, ứng dụng gặp lỗi xác thực.

Ví dụ theo mốc thời gian:

| Thời điểm | Database | Ứng dụng | Kết quả |
| --- | --- | --- | --- |
| T0 | Chấp nhận mật khẩu P1 | Đang dùng P1 | Bình thường |
| T1 | Đổi từ P1 sang P2 | Vẫn giữ P1 trong bộ nhớ | Một số kết nối đang mở có thể còn chạy |
| T2 | Cần mở kết nối mới | Gửi P1 | Lỗi xác thực, request thất bại |
| T3 | Ứng dụng lấy P2 và thay kết nối | Dùng P2 | Khôi phục sau khi pool/tiến trình cập nhật |

**Rotation hoàn chỉnh** gồm ít nhất ba điều kiện: credential thực trên database đổi đúng, secret được cập nhật đúng, và ứng dụng dùng secret mới để thiết lập các kết nối tiếp theo. Chỉ hoàn thành một trong ba điều kiện thì chưa thể coi là rotation thành công.

### Thuật ngữ thiết yếu

- **Database credential:** tên tài khoản và mật khẩu hoặc phương thức xác thực được DB chấp nhận.
- **Secret:** đối tượng chứa dữ liệu nhạy cảm được KMS bảo vệ, có tên, phiên bản và quyền truy cập.
- **Secret value:** nội dung như cặp `AccountName` / `AccountPassword`.
- **Version / staging label:** phiên bản secret và nhãn chỉ phiên bản đang có hiệu lực, ví dụ `ACSCurrent`, `ACSPrevious` và `ACSPending`.
- **Rotation:** quy trình đổi credential, cập nhật trạng thái secret và xác minh sự đồng bộ.
- **Credential consumer:** ứng dụng, worker, job migration hoặc công cụ vận hành đang lấy credential để kết nối DB.
- **Credential refresh:** ứng dụng lấy giá trị mới và áp dụng lên cơ chế tạo kết nối mới.
- **Connection pool:** tập các kết nối được tái sử dụng; dữ liệu xác thực lúc tạo connection có thể tồn tại lâu hơn thời điểm secret thay đổi.

## 3. Các thành phần của Alibaba Cloud

### 3.1. KMS Secrets Manager và ApsaraDB RDS

**Alibaba Cloud Key Management Service (KMS)** có chức năng **Secrets Manager**, cho phép mã hóa, lưu, phân quyền, cấp phiên bản và xoay vòng bí mật. Với **database secrets** được quản lý, KMS có thể phối hợp với ApsaraDB RDS để thay mật khẩu tài khoản DB và cập nhật secret. Ứng dụng truy xuất secret thông qua giao diện được hỗ trợ như **GetSecretValue**, **Secrets Manager Client** hoặc **Secrets Manager JDBC Client**.

Phân biệt hai nhóm phổ biến:

| Loại secret | Cách xoay vòng | Khi nào dùng |
| --- | --- | --- |
| **Database secret được KMS quản lý** cho RDS (và dịch vụ DB được hỗ trợ) | KMS phối hợp với dịch vụ DB để thay credential; hỗ trợ lịch hoặc xoay vòng ngay theo khả năng của loại secret | RDS dùng bởi ứng dụng trên ECS/ACK, cần quản lý tập trung |
| **Generic secret** | Lưu phiên bản mới; muốn đổi mật khẩu DB thực phải viết quy trình riêng (ví dụ Function Compute + CloudFlow) | DB tự quản, DB không được tích hợp sẵn hoặc quy trình đặc biệt |

**Cảnh báo:** Ghi một password mới vào generic secret **không** làm thay đổi mật khẩu trong MySQL/PostgreSQL. Nếu DB chưa được cập nhật tương ứng, secret mới sẽ khiến ứng dụng mất khả năng đăng nhập.

Các dịch vụ liên quan:

- **RAM:** cấp quyền cho ECS instance role, pod/workload identity hoặc role dịch vụ gọi KMS; hạn chế quyền đọc secret theo phạm vi.
- **ECS:** nơi ứng dụng Spring Boot hoặc service khác chạy; có thể dùng instance RAM role để truy cập KMS mà không nhúng AccessKey.
- **ACK:** nơi các pod ứng dụng chạy; cần chọn cơ chế gắn danh tính workload và phân phối bí mật phù hợp môi trường.
- **Function Compute + CloudFlow:** có thể lập lịch/chạy hàm rotation cho generic secrets và DB tự quản.
- **CloudMonitor + ActionTrail:** hỗ trợ sự kiện vận hành, giám sát lỗi, truy vết hành động trên tài nguyên; cần đối chiếu với log ứng dụng và DB.
- **Simple Log Service (SLS):** nơi tập trung log ứng dụng/luồng xử lý để phát hiện tăng lỗi xác thực, không phải nơi ghi plaintext password.

### 3.2. Bí mật phải có cả cơ chế lưu trữ lẫn cơ chế tiêu thụ

~~~mermaid
flowchart LR
    S["Security/Platform team"] -->|"Tạo policy, lịch rotation"| K["KMS Secrets Manager<br/>Phiên bản ACSCurrent"]
    K <-->|"Xoay vòng credential<br/>qua RDS API"| R["ApsaraDB RDS"]
    W["Ứng dụng ECS / ACK"] -->|"RAM role + GetSecretValue<br/>hoặc Secrets Manager Client"| K
    W -->|"Kết nối DB bằng<br/>credential hiện hành"| R
    K -->|"Sự kiện/nhật ký quản trị"| O["CloudMonitor / ActionTrail"]
    W -->|"Tỷ lệ lỗi DB, pool metrics"| M["SLS / metrics ứng dụng"]
    R -->|"DB connection/auth metrics"| M
~~~

Đường truy cập cần đi qua VPC và chính sách mạng phù hợp. Ứng dụng cần được **cấp quyền đọc đúng secret**, còn cơ chế rotation cần quyền thay đổi đúng tài khoản DB. Hai quyền này nên được tách biệt.

## 4. Single-account và dual-account rotation

### 4.1. Single-account: đổi mật khẩu cho cùng một username

Với một tài khoản `orders_app`:

1. Trước rotation, RDS chấp nhận `orders_app/P1`.
2. KMS hoặc cơ chế rotation thay mật khẩu account thành `P2`.
3. Secret chuyển phiên bản hiện hành sang giá trị `orders_app/P2`.
4. Những consumer chưa refresh còn thử `orders_app/P1` và có thể nhận lỗi đăng nhập.

Có thể xảy ra khoảng ngắn mà mật khẩu cũ đã mất hiệu lực trong khi ứng dụng chưa cập nhật mật khẩu mới. Đây là lý do cần **retry giới hạn**, cập nhật credential nhanh và quản lý vòng đời connection pool.

Ưu điểm: đơn giản, chỉ cần một tài khoản DB. Hạn chế: nếu yêu cầu *không gián đoạn* nghiêm ngặt, việc thay mật khẩu trực tiếp có thể làm một số kết nối mới thất bại.

### 4.2. Dual-account: hai tài khoản có quyền tương đương luân phiên

Trong chế độ **dual-account managed** của RDS secret, KMS quản lý hai tài khoản DB có cùng tập quyền, chẳng hạn `orders_app_a` và `orders_app_b` (tên thực tế do cấu hình/cơ chế dịch vụ quyết định). Khi tài khoản A đang phục vụ:

1. B được duy trì để sẵn sàng nhận mật khẩu mới.
2. KMS xoay vòng credential của B và đưa phiên bản tương ứng thành **ACSCurrent**.
3. A vẫn dùng được trong giai đoạn chuyển tiếp thích hợp, ứng dụng có thể làm mới và tạo kết nối mới bằng B.
4. Ở kỳ sau, hệ thống thay mật khẩu tài khoản A và hoán đổi vai trò.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng và pool
    participant K as KMS Secrets Manager
    participant DB as ApsaraDB RDS
    Note over App,DB: Trước rotation: A/P1 đang hiện hành
    K->>DB: Chuẩn bị / cập nhật credential B/P2
    DB-->>K: Xác nhận tài khoản B hợp lệ
    K->>K: Chuyển nhãn ACSCurrent sang B/P2
    App->>K: Refresh secret mới
    K-->>App: B/P2
    App->>DB: Mở kết nối mới bằng B/P2
    DB-->>App: Kết nối thành công
    Note over App,DB: Kỳ tiếp theo có thể luân phiên về A
~~~

Khả năng không gián đoạn của dual-account phụ thuộc **ứng dụng thật sự sử dụng cả username và password mới**, thời gian cache, pool và việc duy trì tài khoản cũ trong các giai đoạn chuyển tiếp. Dù cơ chế KMS có mục tiêu duy trì tính sẵn sàng, cần kiểm thử với ứng dụng và quy trình triển khai cụ thể; không bảo đảm mọi request đều không lỗi nếu ứng dụng khóa cứng username.

### 4.3. Bảng lựa chọn

| Tiêu chí | Single-account | Dual-account |
| --- | --- | --- |
| Tài khoản DB | Một username | Hai username có quyền tương đương |
| Khi rotation | Thay mật khẩu username đang dùng | Chuẩn bị credential trên tài khoản luân phiên |
| Nguy cơ lỗi xác thực tại thời điểm đổi | Cao hơn nếu consumer làm mới chậm | Thường thấp hơn nếu consumer dùng đúng account mới |
| Yêu cầu với ứng dụng | Cập nhật password và pool | Cập nhật **cả username, password** và pool |
| Phù hợp | Lab, nghiệp vụ chấp nhận gián đoạn ngắn | Ứng dụng production cần tính sẵn sàng cao |
| Độ phức tạp | Thấp hơn | Cần quản lý quyền đồng nhất và kiểm thử chuyển đổi |

**Quy tắc:** với ứng dụng đọc credential động và cần giảm gián đoạn, ưu tiên dual-account managed nếu phiên bản RDS/KMS và loại database hỗ trợ. Với DB tự quản, có thể tự triển khai chiến lược tương đương, nhưng cần làm rõ trình tự cập nhật tài khoản và rollback.

## 5. Secret version và nguyên tắc cập nhật

KMS sử dụng nhãn phiên bản chuẩn:

- `ACSCurrent`: phiên bản hiện hành; lời gọi lấy secret mặc định thường trả về phiên bản này.
- `ACSPrevious`: phiên bản trước khi cập nhật.
- `ACSPending`: phiên bản đang chuẩn bị trong một số luồng rotation.

Ví dụ tiến trình:

| Mốc | Secret version | Nhãn |
| --- | --- | --- |
| Ban đầu | v10: A/P1 | ACSCurrent |
| Chuẩn bị | v11: B/P2 | ACSPending (nếu workflow dùng) |
| Sau xác minh | v11: B/P2 | ACSCurrent |
| Sau chuyển đổi | v10: A/P1 | ACSPrevious |

**Điểm cần phân biệt:** `ACSPrevious` không đồng nghĩa với *credential vẫn hợp lệ trên DB*. Với single-account, password cũ thường đã bị vô hiệu hóa sau khi reset. Với dual-account, account cũ có thể còn hợp lệ trong khoảng chuyển tiếp tùy cơ chế. Không cố dùng giá trị cũ làm phương án rollback mặc định mà chưa xác minh DB vẫn chấp nhận.

Cũng không nên cố lưu một mật khẩu cố định ngoài KMS để đề phòng sự cố. Phương án dự phòng cần có quyền truy cập khẩn được kiểm soát, có audit và luân chuyển credential sau khi dùng.

## 6. Chuẩn bị hệ thống trước khi bật xoay vòng

Giả định hệ thống ví dụ:

- RDS MySQL trong region và VPC phù hợp.
- Ứng dụng **orders-api** chạy trên ECS bằng Spring Boot, có kết nối tới DB `orders`.
- KMS instance và database secret tên logic `prod/orders/rds-app`.
- Tài khoản ứng dụng chỉ có quyền DML cần thiết trên schema `orders`; schema migration dùng tài khoản và pipeline riêng.

Các điều kiện chuẩn bị:

1. **Kiểm kê consumer:** ứng dụng web, background worker, batch job, scheduled task, migration pipeline, dashboard, công cụ vận hành. Consumer nào còn chứa credential tĩnh phải được chuyển trước khi bật rotation.
2. **Rà soát quyền DB:** không dùng tài khoản root/administrator; tách quyền read/write, read-only và schema migration.
3. **Kiểm tra instance & account:** RDS đang bình thường, tài khoản thuộc đúng instance; không tự xóa hoặc thay mật khẩu tài khoản đã giao KMS quản lý ngoài luồng KMS.
4. **Chuẩn bị KMS:** mua/kích hoạt KMS instance phù hợp, secret quota, encryption key thích hợp và tuyến truy cập gateway của KMS.
5. **Thiết kế mạng:** ECS/ACK tới RDS theo private endpoint và security group; workload tới KMS gateway theo loại shared/dedicated và cách truy cập đã chọn.
6. **Thiết kế quyền RAM:** role của ứng dụng chỉ đọc secret cần thiết; role của đội quản trị/automation được phép tạo hoặc xoay vòng theo phạm vi. Hạn chế quyền đọc plaintext secret của người dùng vận hành.
7. **Đặt chỉ số SLO:** tỷ lệ connection failure, 5xx, thời gian khôi phục, tuổi phiên bản secret đang dùng, thời gian tạo connection và độ trễ endpoint.
8. **Diễn tập rollback:** chuẩn bị thao tác an toàn khi ứng dụng không thể lấy secret hoặc rotation dở dang, trước khi thay credential thật trong production.

### Quyền truy cập theo trách nhiệm

| Chủ thể | Quyền tối thiểu cần xem xét | Không nên cấp mặc định |
| --- | --- | --- |
| Ứng dụng `orders-api` | Đọc secret `prod/orders/rds-app`; giải mã khi API/chính sách yêu cầu | Tạo, xóa, sửa hoặc rotate mọi secret |
| Automation rotation | Thực hiện rotation đúng secret và thao tác DB tối thiểu theo cơ chế tích hợp | Quyền quản trị mọi RDS không liên quan |
| Nhóm bảo mật | Xem metadata, đặt lịch, kiểm toán và xử lý ngoại lệ theo vai trò | Đọc plaintext mọi mật khẩu nếu không cần |
| Nhóm phát triển | Xem trạng thái và log đã ẩn dữ liệu nhạy cảm | Truy cập trực tiếp DB production bằng account ứng dụng |

Các action RAM và resource ARN cụ thể phải đối chiếu tài liệu KMS và loại gateway đang sử dụng; không nên dùng wildcard `Resource: "*"` khi có thể giới hạn cho từng secret.

## 7. Tạo RDS secret và cấu hình rotation trong KMS

Giao diện có thể đổi theo phiên bản. Luồng chung trên **KMS console**:

### Bước 1 — Chọn KMS instance và cơ chế mạng

Xác định region của KMS instance, encryption key thuộc cùng KMS instance và đường truy cập gateway. Với workload trong VPC và yêu cầu cao về bảo mật, có thể cân nhắc dedicated gateway qua mạng riêng; shared gateway phù hợp các trường hợp khác theo chính sách dịch vụ.

### Bước 2 — Tạo database secret

Vào **Resources → Secrets → Database Secrets** (đường dẫn theo giao diện mới), chọn loại **ApsaraDB RDS** và instance đích. Khai báo tên secret duy nhất trong region, ví dụ `prod/orders/rds-app`, rồi chọn chế độ tài khoản:

- **Manage Single Account:** liên kết một account RDS; yêu cầu ứng dụng chịu được sự thay đổi mật khẩu.
- **Manage Dual Accounts:** cấu hình hai account do KMS quản lý; phù hợp workload truy xuất động cần tính sẵn sàng cao.

Khi nhập account hiện có, xác minh username/password khớp với DB. Xác nhận DBName và quyền truy cập theo engine. Với RDS PostgreSQL, một số luồng tạo secret có thể cần nhập trường `DBName` thủ công.

KMS có thể tạo **service-linked role** cho việc quản lý và xoay vòng RDS secret. Không gán quyền rộng tương đương cho role ứng dụng.

### Bước 3 — Thiết lập chính sách secret

Chọn key dùng mã hóa secret, gắn tag môi trường và chủ sở hữu, đặt policy giới hạn role nào được đọc secret. Kiểm tra cả quyền đọc secret và quyền sử dụng key nếu cơ chế truy xuất đòi hỏi. Không xuất dữ liệu bí mật ra tệp cấu hình hoặc log.

### Bước 4 — Bật rotation theo lịch

Trong cấu hình secret hoặc trang **Details → Versions → Configure Rotation**, bật **Automatic Rotation** và chọn chu kỳ. Theo tài liệu RDS secret của Alibaba Cloud năm 2026, khoảng thời gian cấu hình là từ **6 giờ đến 365 ngày**; chu kỳ thực tế nên xuất phát từ phân loại rủi ro và khả năng consumer cập nhật. Có thể dùng **Rotate Now** để xoay vòng ngay khi cần.

Không nên kích hoạt chu kỳ ngắn ngay từ lần triển khai đầu. Bắt đầu ở lab/staging, đo thời gian thực hiện, độ trễ refresh và số lỗi kết nối, sau đó mới quyết định chu kỳ cho production.

### Bước 5 — Xác minh trạng thái và tài khoản

- Xác nhận secret ở trạng thái hoạt động và liên kết đúng RDS instance.
- Dùng **Check Account** nếu có, nhằm xác minh account thuộc đúng instance và đủ điều kiện rotation.
- Kiểm tra **LastRotationDate**, **NextRotationDate**, trạng thái rotation và nhãn phiên bản.
- Đọc **ACSCurrent** bằng danh tính ứng dụng thử nghiệm; xác nhận kết nối đến DB bằng account hiện hành. Không ghi secret value vào stdout, issue tracker hay pipeline log.

> **Giới hạn quan trọng:** không giao cùng một RDS account cho nhiều RDS secret độc lập. Rotation của secret A có thể làm password trong secret B trở nên lỗi thời. Nếu nhiều service dùng cùng account, cân nhắc một secret chung và RAM policy, hoặc tách account theo từng service.

## 8. Ứng dụng phải lấy secret mới như thế nào?

Lưu credential trong KMS là bước đầu. Điểm quyết định nằm ở cách ứng dụng **nạp, cache, refresh và áp dụng** nó.

### 8.1. Phương án A: Secrets Manager Client + lớp cấp connection

Với ứng dụng được quyền gọi KMS:

1. Ứng dụng khởi tạo **Secrets Manager Client** bằng danh tính workload (ví dụ ECS instance RAM role).
2. Đọc secret theo tên và phiên bản hiện hành, nhận về account/password (không log giá trị).
3. Dùng thông tin để tạo các connection DB hoặc một DataSource có cơ chế refresh.
4. Client/SDK cache secret với TTL được cấu hình; phát hiện và nạp lại khi thay đổi.
5. Khi secret đổi, code cập nhật cách tạo **kết nối mới**; pool cũ được drain và đóng theo chính sách, tránh đóng ngang các transaction đang chạy.
6. Nếu lỗi xác thực với credential vừa dùng, thử refresh có giới hạn sau khi phân biệt lỗi với lỗi mạng hoặc lỗi SQL.

Ví dụ **pseudocode** thể hiện hợp đồng thay đổi credential, không ràng buộc vào một phiên bản SDK:

~~~java
record DbCredentials(String username, String password, String version) {}

interface SecretProvider {
    // Lấy phiên bản hiện hành từ KMS hoặc cache đã có chính sách refresh.
    DbCredentials current(String secretName);

    // Làm mới theo cơ chế SDK; tuyệt đối không ghi password vào log.
    DbCredentials refresh(String secretName);
}

final class RefreshingDataSourceManager {
    // Trong hệ thống thật, quản lý HikariDataSource hoặc pool tương ứng.
    // Mã dưới minh họa thứ tự, không phải class có thể biên dịch ngay.

    void onCredentialChanged(DbCredentials next) {
        // 1) Tạo pool MỚI bằng cả username và password của phiên bản next.
        // 2) Kiểm tra connection + SELECT 1 trên pool mới, với timeout.
        // 3) Chuyển request mới sang pool mới bằng cơ chế thread-safe.
        // 4) Cho request/transaction đang chạy hoàn tất trên pool cũ.
        // 5) Đóng pool cũ trong giới hạn drain timeout.
        // 6) Ghi version ID và kết quả triển khai, không ghi password.
    }
}
~~~

Với ứng dụng Spring Boot dùng HikariCP, thay `spring.datasource.password` trong bộ nhớ **không bảo đảm** các connection đã tạo hoặc connection mới của pool tự động đổi credential. Cần cơ chế rotation đã được hỗ trợ và kiểm thử, hoặc tạo pool mới và chuyển đổi có kiểm soát. Không gọi lại toàn bộ xử lý nghiệp vụ ngay sau lỗi xác thực nếu transaction có thể đã thực thi một phần.

### 8.2. Phương án B: Secrets Manager JDBC Client cho ứng dụng Java

Alibaba Cloud cung cấp **Secrets Manager JDBC Client** để lấy credential qua JDBC và hỗ trợ cơ chế cập nhật credential theo SDK tương ứng. Theo tài liệu, SDK này hoạt động với **RDS credentials** và **generic credentials** có định dạng JSON chứa `AccountName` và `AccountPassword`; với Java 8 trở lên, có thể tích hợp cùng một số JDBC connection pool/framework được hỗ trợ.

Ví dụ cấu hình khi dùng **ECS instance RAM role**:

~~~properties
# secretsmanager.properties — chỉ lưu cấu hình truy cập; KHÔNG chứa password DB
credentials_type=ecs_ram_role
credentials_role_name=orders-api-ecs-role
cache_client_region_id=[{"regionId":"cn-hangzhou"}]
# Milli giây: 6 giờ. Xác nhận chính sách cache phù hợp với chu kỳ rotation.
refresh_secret_ttl=21600000
~~~

Ví dụ dùng driver chuyên dụng của Alibaba Cloud; cần thêm dependency đúng theo tài liệu SDK và driver JDBC cho MySQL:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public class DbHealthCheck {
    public static void main(String[] args) throws Exception {
        Class.forName("com.aliyun.kms.secretsmanager.MysqlSecretsManagerSimpleDriver");

        String url = "secrets-manager:mysql://YOUR_RDS_PRIVATE_ENDPOINT:3306/orders";
        String secretName = "prod/orders/rds-app";

        // Tham số thứ hai là tên KMS secret, KHÔNG phải username của DB.
        try (Connection connection =
                     DriverManager.getConnection(url, secretName, "");
             PreparedStatement statement =
                     connection.prepareStatement("SELECT 1");
             ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                System.out.println("DB health check OK");
            }
        }
    }
}
~~~

Đây là ví dụ truy xuất kết nối theo mẫu tài liệu Alibaba Cloud, **không** phải hướng dẫn copy nguyên lớp kết nối vào production. Trước khi áp dụng Spring Boot, kiểm tra SDK version, driver, URL, phương thức cấp danh tính, cơ chế làm mới và connection pool được hỗ trợ. Không giả định mọi JDBC pool sẽ tự nhận credential mới nếu không cấu hình tích hợp.

### 8.3. Phương án C: cập nhật cấu hình và rolling restart

Khi chưa thể dùng runtime refresh, có thể chọn pipeline thay đổi cấu hình có kiểm soát:

1. Ứng dụng chỉ cấu hình **secret reference**; một controller/sidecar/CI integration có quyền đọc KMS để phân phối credential mới tới nơi ứng dụng có thể dùng.
2. Khi secret thay đổi, cập nhật cấu hình runtime bằng đường dẫn bảo mật; không đưa plaintext vào artifact hay pipeline log.
3. Triển khai lại từng instance/pod theo chiến lược rolling update có health check và năng lực dự phòng.
4. Sau mỗi đợt, chạy phép thử connection và request nghiệp vụ; chỉ tiếp tục nếu đạt tiêu chí.

Trên Kubernetes/ACK:

- Secret lấy qua **environment variables** thường không tự đổi trong process đang chạy khi Kubernetes Secret được cập nhật; cần tạo pod mới hoặc có cơ chế nạp lại riêng.
- Secret được mount thành volume có thể cập nhật dữ liệu trên filesystem sau một khoảng trễ tùy cách mount; ứng dụng cũng phải hỗ trợ reload. Mount qua `subPath` thường không tự nhận cập nhật.
- Nếu dùng external secrets/CSI hoặc controller đồng bộ từ KMS, cần xác nhận controller, phiên bản, refresh interval và quyền cụ thể. Bật đồng bộ secret ở Kubernetes không tự khiến pool DB của Java làm mới.
- Khi rolling update, cấu hình `readinessProbe`, `maxUnavailable`, `maxSurge` và ngân sách gián đoạn phù hợp. Với một replica duy nhất, không thể kỳ vọng rollout không gián đoạn.

## 9. Connection pool, cache và thời gian chuyển tiếp

Đây là phần dễ tạo lỗi production nhất.

### 9.1. Hai loại cache khác nhau

| Lớp | Nó lưu gì? | Cần làm gì khi rotation? |
| --- | --- | --- |
| **Secrets Manager Client** | Secret value/metadata trong bộ nhớ | Làm mới theo TTL, sự kiện hoặc lỗi xác thực; giới hạn tần suất gọi KMS |
| **Application/DataSource** | Username/password dùng lúc tạo connection | Áp dụng credential mới vào factory/pool |
| **DB connection pool** | Các connection đang mở bằng credential trước đó | Không tái sử dụng connection đã hỏng; drain/refresh pool phù hợp |
| **Kubernetes env/volume** | Bản snapshot hoặc file từ Secret | Xác minh cách cập nhật và reload/restart ứng dụng |
| **Sidecar/controller** | Bản secret được đồng bộ sang workload | Theo dõi lỗi đồng bộ và độ trễ giữa KMS và workload |

**TTL càng dài** thì giảm số lần gọi KMS nhưng có thể kéo dài độ trễ khi cần dùng secret mới. **TTL quá ngắn** có thể tạo tải và phụ thuộc gateway KMS không cần thiết. Cân bằng TTL, tần suất rotation, yêu cầu phục hồi, hạn mức SDK và độ sẵn sàng của gateway.

### 9.2. Kế hoạch chuyển đổi không gián đoạn có kiểm thử

~~~mermaid
flowchart TD
    A["Rotation được lên lịch"] --> B["Xác minh DB/secret và health trước thay đổi"]
    B --> C{"Single hay dual account?"}
    C -->|"Dual"| D["Tạo/cập nhật account dự phòng<br/>và chuyển ACSCurrent"]
    C -->|"Single"| E["Thay password cùng account<br/>có thể có khoảng lỗi"]
    D --> F["Ứng dụng refresh username + password"]
    E --> F
    F --> G["Tạo/kiểm tra connection mới"]
    G --> H{"Connection + request mẫu đạt?"}
    H -->|"Có"| I["Cập nhật pool / rollout<br/>drain connection cũ"]
    H -->|"Không"| J["Cảnh báo, dừng rollout<br/>phục hồi theo runbook"]
    I --> K["Xác minh SLO, phiên bản và audit"]
~~~

Nếu cần khả năng cập nhật tức thì, ứng dụng nên nhận biết sự kiện rotation hoặc có thao tác trigger refresh an toàn. Nhưng cũng phải dự phòng trường hợp event bị trễ/mất bằng cơ chế refresh định kỳ và kiểm tra trạng thái thực tế.

### 9.3. Ví dụ tính thời gian lệch

Giả sử policy thay credential lúc 02:00, còn ứng dụng refresh cache mỗi 30 phút. Trong trường hợp xấu, một process vừa làm mới trước 02:00 có thể tiếp tục dùng credential cũ cho đến gần 02:30; thời gian chậm khác còn đến từ controller đồng bộ, lịch rollout và việc mở pool mới.

Phép tính chỉ là minh họa, không phải SLA của KMS. Nếu single-account đổi password ngay, khoảng lệch có thể gây lỗi connection mới. Do đó cấu hình refresh interval phải được lựa chọn cùng chiến lược rotation, không chọn độc lập.

## 10. Quy trình vận hành rotation trong môi trường thật

### Pha A — Chuẩn bị

1. Tạo change ticket nêu DB/secret, owner, consumer, chiến lược, thời điểm, tiêu chí nghiệm thu, phương án phục hồi.
2. Xác nhận các workload trên ECS/ACK, job migration và batch đã chuyển sang đọc secret động hoặc có đường rolling restart an toàn.
3. Kiểm tra đủ tài nguyên để có replica phụ, rolling update và drain connection.
4. Rà quyền RAM, quyền tài khoản DB, mạng tới KMS/RDS, khả năng truy cập secret qua role và tình trạng billing KMS.
5. Chốt ngưỡng dừng triển khai nếu lỗi DB tăng, request thất bại hoặc latency vượt mục tiêu.

### Pha B — Thử nghiệm

1. Dùng staging với RDS tương tự production và người dùng DB có quyền tương ứng.
2. Chạy traffic mô phỏng liên tục gồm đọc, ghi và query ngắn qua connection pool.
3. Gọi **Rotate Now** cho secret thử nghiệm.
4. Xác nhận phiên bản `ACSCurrent` mới, ứng dụng lấy credential mới, tạo connection mới và tiếp tục phục vụ.
5. Quan sát số connection mở mới/thất bại và tỷ lệ request lỗi trong ít nhất một chu kỳ cache/rollout cần kiểm chứng.

### Pha C — Production rollout

1. Đặt cửa sổ thay đổi và người chịu trách nhiệm phê duyệt theo quy trình.
2. Ghi baseline 5xx, thời gian chờ connection, số active/idle connections, CPU RDS, hiệu năng KMS.
3. Kích hoạt rotation hoặc đợi lịch; theo dõi tiến trình KMS và trạng thái secret.
4. Trigger ứng dụng refresh hoặc rolling update nếu kiến trúc yêu cầu. Cập nhật dần thay vì đồng loạt.
5. Kiểm tra query và nghiệp vụ đọc/ghi qua các replica; quan sát lỗi mới, retry và pool exhaustion.
6. Khi ổn định, xác nhận tất cả consumer đã cập nhật và đóng change ticket kèm bằng chứng đã che thông tin nhạy cảm.

### Pha D — Sau rotation

- Xem lại ai gọi API thay/đọc secret và thời điểm trong ActionTrail theo khả năng hỗ trợ.
- Kiểm tra không có ứng dụng, pod cũ hay worker tiếp tục dùng credential lỗi thời.
- Đối chiếu quyền hai account trong dual-account để tránh lệch privilege.
- Đảm bảo không còn plaintext credential trong file cấu hình, image container, ticket hoặc log.

## 11. Generic secret và database tự quản

Khi dùng MySQL tự cài trên ECS hoặc hệ cơ sở dữ liệu không hỗ trợ rotation quản lý sẵn, nhóm vận hành có thể dùng **generic secret**. Cần tự triển khai quy trình thay mật khẩu thật trong DB và quản lý label/version.

Một giải pháp Alibaba Cloud điển hình dùng **CloudFlow** đặt lịch và **Function Compute** thực hiện các bước idempotent:

| Bước | Thao tác | Mục tiêu |
| --- | --- | --- |
| `new` | Sinh mật khẩu ngẫu nhiên, ghi phiên bản pending | Chuẩn bị credential mới nhưng chưa công bố |
| `set` | Tạo/cập nhật account DB dự phòng hoặc thay mật khẩu account được chọn | Đồng bộ DB với pending |
| `test` | Mở kết nối DB bằng pending và thử query chỉ đọc | Xác minh giá trị có thể dùng |
| `end` | Chuyển nhãn phiên bản pending thành current | Công bố credential mới cho ứng dụng |

~~~mermaid
sequenceDiagram
    participant F as CloudFlow Scheduler
    participant C as Function Compute
    participant K as KMS Generic Secret
    participant D as MySQL tự quản
    F->>C: Step = new
    C->>K: Ghi ACSPending
    F->>C: Step = set
    C->>D: Cập nhật account tương ứng
    F->>C: Step = test
    C->>D: Xác minh kết nối
    D-->>C: Thành công
    F->>C: Step = end
    C->>K: Chuyển ACSPending -> ACSCurrent
~~~

Workflow cần có **idempotency** để retry từng bước mà không đổi mật khẩu nhiều lần ngoài dự kiến. Cần xác minh cả tài khoản, endpoint và phiên bản trước khi sửa DB. Tách quyền account rotation (quyền cao) khỏi account phục vụ ứng dụng (quyền thấp). Khi `test` không thành công, không được đẩy `ACSCurrent` sang credential chưa sử dụng được.

Hệ thống chạy Function Compute cần truy cập được cả KMS và database qua mạng, bảo vệ secret của tài khoản quản trị DB, ghi log không lộ mật khẩu và quan sát các bước thất bại. Không sử dụng nguyên vẹn một function mẫu cho production nếu chưa kiểm tra engine/version và chiến lược rollback.

## 12. Chẩn đoán sự cố và phương án phục hồi

| Triệu chứng | Khả năng nguyên nhân | Bước xác minh/khôi phục |
| --- | --- | --- |
| `AccessDenied` khi ứng dụng gọi KMS | RAM role/policy/KMS key policy hoặc gateway sai | Kiểm tra identity thực, secret ARN, action, region, endpoint, kết nối mạng |
| KMS trả secret mới nhưng kết nối DB lỗi | DB rotation chưa hoàn tất, sai DBName, sai account hoặc quyền | Kiểm tra rotation status, RDS account, test kết nối mới bằng giá trị hiện hành trong môi trường kiểm soát |
| Ứng dụng hoạt động rồi lỗi ngẫu nhiên sau rotation | Pool còn tạo connection bằng password cũ | Kiểm tra credential factory, pool refresh, tuổi pool, cơ chế retry |
| Chỉ một số pod ACK lỗi | Pod có env cũ; đồng bộ Secret trễ; rollout chưa hoàn tất | So sánh phiên bản secret không nhạy cảm trên pod, trạng thái rollout, reload logic |
| Dual-account nhưng ứng dụng vẫn lỗi | Username bị hardcode, account còn thiếu privilege, consumer refresh không đồng bộ | Xác nhận account/password đều cập nhật, GRANT hai account, kết nối ở từng replica |
| Rotation KMS thất bại | RDS instance/account đã xóa, sai resource binding hoặc KMS trạng thái bất thường | Check Account, DescribeSecret/rotation logs, resource health, khắc phục nguyên nhân rồi retry có kiểm soát |
| Ứng dụng không lấy được secret khi KMS gateway chập chờn | Endpoint, route, DNS, role, hạn mức hoặc service availability | Kiểm tra network và KMS; dùng cache theo chính sách với giới hạn thời gian và theo dõi stale secret |
| Nghi ngờ credential bị lộ | Secret có thể bị sao chép; access chưa thu hồi | Kích hoạt incident response, cô lập nguồn lộ, rotate khẩn, thu hồi quyền và rà lại log |

### 12.1. Rollback không đơn thuần là chọn lại phiên bản cũ

Khi rotation thất bại, **không** được tự động gắn `ACSPrevious` làm current rồi cho ứng dụng đọc password cũ nếu DB đã đổi password. Cần phân biệt:

- **Lỗi ở ứng dụng:** secret hiện hành và DB đúng; khôi phục bằng việc sửa quyền/connection pool, refresh hoặc rollback build mà vẫn tiếp tục đọc `ACSCurrent`.
- **Lỗi lúc đổi credential:** secret và DB đang lệch. Khôi phục theo quy trình quản trị: kiểm tra credential nào DB thật sự chấp nhận, chỉnh KMS và DB đồng bộ, kiểm tra quyền, chỉ sau đó mới mở lại traffic.
- **Tình huống bị lộ mật khẩu:** không rollback về mật khẩu đã nghi lộ. Ưu tiên vô hiệu credential bị lộ theo quy trình có phê duyệt và thay bằng giá trị mới.

Với dual-account, có thể sử dụng account còn hợp lệ để phục hồi tạm thời nếu đã xác minh quyền, chính sách và thời hạn; không giả định account cũ luôn hợp lệ.

### 12.2. Retry nên được giới hạn và đặt đúng chỗ

- Chỉ retry ở bước lấy secret hoặc **tạo connection mới**, với timeout, số lần tối đa và exponential backoff có jitter.
- Khi DB trả lỗi xác thực, có thể kích hoạt **một lần** refresh có kiểm soát; tránh hàng nghìn pod cùng gọi KMS lập tức.
- Không tự retry một giao dịch ghi nghiệp vụ nếu không biết transaction đã commit hay chưa.
- Không in request/response chứa password trong log debug, trace hoặc exception; chỉ ghi secret name (nếu chính sách cho phép), version ID, mã lỗi và correlation ID.

## 13. Bài thực hành: chuyển đổi RDS credential an toàn

### Mục đích và điều kiện

Xây dựng lab trên tài nguyên thử nghiệm của Alibaba Cloud, có **RDS MySQL**, **KMS Secrets Manager**, một ứng dụng dùng connection pool và một workload chạy trên **ECS hoặc ACK**. Không dùng database production, dữ liệu thật hoặc account dùng chung với dịch vụ khác.

### Yêu cầu

- Ứng dụng không có mật khẩu DB cố định trong git, config artifact hoặc Docker image.
- Ứng dụng sử dụng account/password đọc từ KMS; người vận hành được quyền xem metadata chứ không cần đọc password.
- Rotation xong, ứng dụng mở được kết nối mới bằng `ACSCurrent`.
- Phát hiện và ghi lại một lỗi refresh/rotation giả lập mà không lộ secret.
- Có số liệu chứng minh số request lỗi trước/trong/sau rotation.

### Quy trình lab

1. Tạo RDS MySQL thử nghiệm, schema `orders_lab`, user chỉ có quyền đủ để chạy `SELECT 1` và query lab.
2. Tạo RDS secret ở KMS; cấu hình dual-account nếu khả năng của engine và KMS hỗ trợ.
3. Gắn RAM role cho ECS hoặc định danh workload phù hợp trên ACK; chỉ cấp quyền đọc secret lab.
4. Cấu hình ứng dụng dùng Secrets Manager Client/JDBC; thêm endpoint kiểm tra kết nối và metrics pool.
5. Chạy tải nền vừa đủ tạo kết nối mới liên tục. Ghi baseline error rate và số connection.
6. Chạy `Rotate Now`, quan sát status và thời điểm đổi nhãn phiên bản.
7. Xác nhận pool tạo connection mới bằng cả username/password hiện hành; nếu dùng rollout, kiểm tra pod mới đạt readiness.
8. Kiểm tra không có log nào chứa password. Thu thập bằng chứng chỉ gồm secret version, giờ thay đổi và chỉ số health.
9. Giả lập một consumer giữ mật khẩu cũ trong bộ nhớ; quan sát lỗi connection mới. Bật lại refresh và xác minh hồi phục.
10. Nếu thử ở single-account, đối chiếu tỷ lệ lỗi ngắn hạn với dual-account trong cùng điều kiện lab.
11. Kết thúc: thu hồi quyền truy cập lab, xóa các tài nguyên thử nghiệm theo quy trình và xác nhận không còn plaintext credential.

### Tiêu chí nghiệm thu

| Tiêu chí | Cách kiểm |
| --- | --- |
| Không có credential trong repository/image | Rà cấu hình build và scanning secret |
| Workload đọc đúng secret | Kiểm tra danh tính RAM và version ID, không xuất plaintext |
| Rotation đồng bộ DB/KMS | Kiểm tra status và kết nối DB bằng version hiện hành |
| Ứng dụng cập nhật khi có secret mới | Sau rotation, tạo được connection và thực hiện request mẫu |
| Có khả năng phục hồi | Khi cache/pool stale, cảnh báo và khôi phục theo runbook |
| Có audit | Ghi change ticket, KMS rotation event và chỉ số ứng dụng theo thời gian |
| Không gián đoạn vượt ngưỡng | Đối chiếu SLO/tiêu chí lab đã đặt trước khi chạy |

## 14. Nguyên tắc thiết kế nên ghi nhớ

1. **Tách lưu secret khỏi thay mật khẩu thực:** phải đồng bộ KMS, database và các ứng dụng đang sử dụng credential.
2. **Ưu tiên danh tính workload:** ECS RAM role hoặc cơ chế identity phù hợp trên ACK để truy cập KMS; tránh lưu dài hạn AccessKey trong ứng dụng.
3. **Hạn chế quyền từng lớp:** role đọc secret, role rotation, account DB và quyền quản trị KMS không nên dùng chung một danh tính.
4. **Xem rotation là thay đổi trạng thái hệ thống phân tán:** version, cache, connection pool, pod, batch job đều có độ trễ và vòng đời riêng.
5. **Giảm thời gian lệch:** thiết kế refresh và chuyển đổi pool/rolling deploy trước khi bật lịch rotation thực tế.
6. **Kiểm thử tất cả consumer:** một job chạy hằng tuần với mật khẩu cũ cũng có thể gây sự cố nhiều ngày sau rotation.
7. **Đảm bảo quan sát được:** cảnh báo khi rotation lỗi, khi kết nối DB lỗi tăng, khi secret cũ vẫn còn được sử dụng và khi KMS không truy cập được.
8. **Có kế hoạch khẩn cấp:** cơ chế break-glass chỉ dùng theo phê duyệt; sau sự cố phải đồng bộ và xoay vòng lại credential, không giữ ngoại lệ lâu dài.

## 15. Câu hỏi tự kiểm tra

1. Vì sao chỉ cập nhật một generic secret trong KMS chưa đủ để ứng dụng kết nối DB thành công?
2. Hai chế độ single-account và dual-account khác nhau thế nào về nguy cơ gián đoạn? Ứng dụng phải thay đổi thông tin gì?
3. Vì sao HikariCP hoặc một connection pool khác có thể tiếp tục báo authentication failed dù `GetSecretValue` đã trả credential mới?
4. Một ACK Deployment đọc password bằng biến môi trường. Sau khi Kubernetes Secret thay đổi, phải làm gì để các pod sử dụng giá trị mới?
5. Nếu `ACSPrevious` vẫn có giá trị cũ, vì sao không thể mặc định dùng nó để rollback?
6. Tại sao phải tìm cả batch job, migration job và service chạy ít traffic trước khi bật rotation?
7. Những chỉ số nào phải quan sát trong lúc thực hiện `Rotate Now` ở production?

**Gợi ý:** (1) Cần thay mật khẩu tại DB thực. (2) Single đổi cùng username; dual luân phiên hai account, nên consumer phải cập nhật cả username và password. (3) Pool đã cache credential lúc khởi tạo; cần refresh cách tạo connection và drain pool. (4) Rolling restart hoặc cơ chế reload chủ động đã được kiểm chứng. (5) Password phiên bản cũ có thể đã bị DB vô hiệu hóa. (6) Consumer ít hoạt động vẫn có thể giữ mật khẩu cũ và chỉ phát lỗi khi khởi chạy lại. (7) Tỷ lệ lỗi xác thực, connection failures, pool metrics, request errors, version, rotation status và độ trễ.

## 16. Tài liệu tham khảo

Tài liệu chính thức Alibaba Cloud, tham khảo phiên bản công bố năm 2026. Tên menu, hạn mức, loại DB và khả năng SDK phụ thuộc region, KMS instance và phiên bản sản phẩm; đối chiếu console hiện hành khi triển khai.

1. [KMS — Secret management overview](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview): các loại secret, version labels, rotation và quyền truy cập.
2. [KMS — Manage and use ApsaraDB RDS secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-apsaradb-rds-secrets): single/dual account, Check Account, Configure Rotation, Rotate Now và các lưu ý.
3. [KMS — Create and manage secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/product-overview/getting-started-with-secrets-manager): tạo database secret và cài lịch rotation.
4. [KMS — Credentials SDK](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-sdk/): Secrets Manager Client, Secrets JDBC Client và các cơ chế xác thực.
5. [KMS — Use an instance RAM role to access KMS](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/access-kms-from-an-ecs-instance-in-a-secure-manner): ví dụ `secretsmanager.properties` và JDBC dùng ECS RAM role.
6. [KMS — Rotate generic secrets using Function Compute](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/use-function-compute-to-rotate-generic-secrets): workflow CloudFlow/Function Compute, dual-account và các bước `new/set/test/end`.
7. [KMS — GetSecretValue API](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/api-kms-2016-01-20-getsecretvalue): truy xuất giá trị bí mật và metadata.
8. [KMS — Secrets FAQ](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secrets-faq): trường hợp nhiều secret cùng quản lý một account, lỗi rotation và cách chẩn đoán.
