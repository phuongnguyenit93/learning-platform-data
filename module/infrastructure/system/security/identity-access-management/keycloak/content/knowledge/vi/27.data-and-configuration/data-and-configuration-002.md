# Tài khoản cơ sở dữ liệu và quyền vận hành

Tài khoản cơ sở dữ liệu của Keycloak là một danh tính hạ tầng có thể đọc và thay đổi dữ liệu cốt lõi của hệ thống danh tính. Nếu tài khoản này có quyền quá rộng hoặc bị lộ, phạm vi ảnh hưởng có thể bao gồm người dùng, client, role, group, credential và cấu hình quan hệ tin cậy của nhiều realm.

Thiết kế đúng cần cân bằng hai yêu cầu: Keycloak có đủ quyền để hoạt động và thực hiện quy trình nâng cấp được hỗ trợ, còn các tài khoản vận hành không có đặc quyền ngoài nhiệm vụ của chúng. Không thể đạt mục tiêu này chỉ bằng cách đổi tên tài khoản `admin` thành một tên khác.

Bài học thuộc chương **Dữ liệu và cấu hình**, tập trung vào phân tách tài khoản runtime, migration, backup, restore và monitoring, cùng cách kiểm chứng quyền trong hệ thống Keycloak production. Nội dung không phụ thuộc ngôn ngữ hay framework của các ứng dụng tích hợp.

## 1. Phân biệt ba loại danh tính

| Danh tính | Được quản lý ở đâu? | Ví dụ nhiệm vụ |
|---|---|---|
| Người dùng hoặc service account của realm | Keycloak | Đăng nhập, lấy token, gọi API theo role/scope |
| Tài khoản quản trị Keycloak | Keycloak và chính sách truy cập quản trị | Quản lý realm, client, người dùng hoặc cấu hình |
| Tài khoản database | Hệ quản trị cơ sở dữ liệu | Mở kết nối và truy cập bảng/schema phục vụ Keycloak |

Tài khoản database không phải một realm user. Cấp role trong Keycloak không trực tiếp cấp quyền SQL, và thu hồi một role quản trị Keycloak không tự thu hồi credential kết nối database.

Chiều ngược lại cũng quan trọng: người đọc được dữ liệu database có thể tiếp cận nhiều thông tin nhạy cảm dù họ không đăng nhập được vào Admin Console. Vì vậy, quyền database phải được xem là một phần của miền tin cậy danh tính.

## 2. Phạm vi của tài khoản runtime

Keycloak dùng database cho các trạng thái và cấu hình được lưu bền theo phiên bản và chế độ vận hành. Tài khoản ứng dụng thường cần đọc, ghi và xóa dữ liệu của chính nó; không thể coi đây là một ứng dụng chỉ đọc.

Những hoạt động có thể phát sinh ghi dữ liệu gồm:

- Tạo/sửa người dùng, group, role và client.
- Cập nhật credential và thông tin liên quan đến xác thực.
- Lưu cấu hình realm, identity provider hoặc provider khác.
- Lưu những loại phiên, sự kiện và trạng thái được cấu hình để lưu bền.
- Dọn dữ liệu hết hạn hoặc cập nhật trạng thái của hệ thống.

Chi tiết bảng, sequence và thao tác phụ thuộc phiên bản, hệ database và tính năng sử dụng. Không cắt quyền theo một danh sách bảng quan sát ở một lần đăng nhập rồi giả định đủ cho mọi flow.

### Quyền runtime không nên có một cách mặc định

- Superuser hoặc tài khoản quản trị toàn hệ database.
- Tạo database mới, tạo tài khoản hoặc cấp quyền cho tài khoản khác.
- Đọc/ghi schema của ứng dụng không liên quan.
- Quản lý replication hoặc cấu hình máy chủ nếu không có nhu cầu đã được xác định.
- Quyền truy cập hệ điều hành hoặc thực thi chức năng đặc quyền ngoài phạm vi ứng dụng.

Một database account chỉ truy cập schema Keycloak vẫn là tài khoản nhạy cảm cao. Quyền tối thiểu thu hẹp phạm vi hạ tầng, không làm dữ liệu bên trong schema trở nên ít nhạy cảm.

## 3. Không nhầm realm với ranh giới quyền database

Nhiều realm trong cùng một triển khai có thể dùng chung database/schema và cùng tài khoản kết nối. Tài khoản đó không tự bị giới hạn theo quyền quản trị của từng realm.

Ví dụ, realm `students` và `employees` có đội quản trị ứng dụng khác nhau nhưng cùng nằm trong một database của một cụm Keycloak. Nếu runtime credential cho phép truy cập dữ liệu của cả hai, lộ credential đó có thể ảnh hưởng cả hai realm.

Nếu tổ chức cần mức phân tách dữ liệu/hạ tầng mạnh hơn giữa tenant hoặc môi trường, phải đánh giá kiến trúc instance, database, schema, credential và mạng tương ứng. Không giả định tạo thêm realm là đã tạo thêm một database security boundary.

Đặc biệt, không dùng chung tài khoản và dữ liệu database giữa production với môi trường thử chỉ để đơn giản hóa cấu hình.

## 4. Phân tách các nhiệm vụ vận hành

Một mô hình tham chiếu:

| Nhiệm vụ | Danh tính riêng | Phạm vi quyền dự kiến |
|---|---|---|
| Runtime Keycloak | `kc_runtime` | Quyền dữ liệu cần cho vận hành; không quản trị toàn database |
| Schema migration/nâng cấp | `kc_migration` hoặc cơ chế được kiểm soát tương đương | Quyền DDL/ownership cần thiết trong phạm vi schema theo quy trình được hỗ trợ |
| Backup | `kc_backup` | Quyền cần cho phương pháp backup đã chọn |
| Restore | `kc_restore` hoặc vai trò điều phối phục hồi | Quyền tạo/khôi phục ở môi trường đích phù hợp |
| Monitoring | `kc_monitor` | Metadata/thống kê được chọn, hạn chế dữ liệu ứng dụng |
| Quản trị database khẩn cấp | Danh tính đặc quyền được bảo vệ | Tác vụ khẩn cấp có thời hạn, audit và phạm vi rõ |

Tên ở đây là minh họa. Điều quan trọng là credential, quyền hiệu lực và vòng đời truy cập được phân tách, không chỉ có nhiều tên role nhưng cùng một mật khẩu hoặc cùng quyền toàn phần.

### Không đưa credential migration vào mọi replica nếu không cần

Nếu quy trình đã hỗ trợ tách migration, quyền nâng cấp nên chỉ xuất hiện trong giai đoạn và thành phần cần dùng. Sau đó, workload runtime không tiếp tục giữ credential có thể thay schema ngoài nhu cầu.

Tuy nhiên, không được giả định Keycloak trong mọi phiên bản có thể khởi động với một tài khoản DML-only bằng một thay đổi đơn giản. Phải kiểm tra cách kiểm tra/cập nhật schema thực tế trước khi tách quyền.

## 5. Quyền DML, DDL và ownership

### DML

Các quyền như đọc, thêm, cập nhật và xóa dữ liệu cho phép thực hiện hoạt động ứng dụng trên những đối tượng đã tồn tại. Một số hệ database có quyền riêng cho sequence hoặc đối tượng hỗ trợ.

### DDL

Tạo, thay đổi hoặc xóa bảng, index, constraint và các đối tượng khác thường cần trong migration. Chúng có thể không cần trong trạng thái runtime ổn định nếu quy trình/version hỗ trợ và đã được kiểm chứng.

### Ownership

Owner của database/schema/table có thể có khả năng vượt ra ngoài tập `GRANT` nhìn thấy trong một đoạn cấu hình. Thu hồi một quyền tường minh không chắc loại được khả năng của owner.

Tương tự, role membership, quyền kế thừa hoặc khả năng chuyển sang role khác có thể khiến một tài khoản đạt đặc quyền mà người rà soát bỏ sót.

Một bài kiểm tra quyền cần xem:

- Thuộc tính tài khoản, như superuser hoặc quyền tạo role/database.
- Các role được cấp trực tiếp và gián tiếp.
- Quyền kế thừa và khả năng dùng vai trò khác.
- Chủ sở hữu database, schema và đối tượng.
- Quyền thông qua nhóm/public role hoặc cơ chế tương đương.
- Default privileges hoặc chính sách cấp quyền cho đối tượng mới.

Không chỉ xem một file SQL cấp quyền hiện tại rồi kết luận tài khoản đã tối thiểu.

## 6. Đặc thù schema migration khi Keycloak khởi động

Keycloak có cơ chế kiểm tra và xử lý schema phù hợp với phiên bản. Trong các quy trình, cập nhật schema có thể diễn ra khi khởi động, tùy cấu hình và phương thức nâng cấp được hỗ trợ.

Nếu tài khoản runtime bị thu hồi DDL nhưng quy trình vẫn mong nó tự cập nhật schema, một lần restart hoặc upgrade có thể thất bại dù trước đó dịch vụ đang chạy tốt.

### Hai mô hình cần đánh giá

**Mô hình kết hợp:** một tài khoản ứng dụng có quyền cần thiết cho cả khởi động/nâng cấp và runtime trong phạm vi database/schema Keycloak. Mô hình này có thể đơn giản hơn nhưng workload giữ quyền rộng hơn trong thời gian dài.

**Mô hình tách nhiệm vụ:** migration được thực hiện bằng danh tính/quy trình riêng; runtime dùng tập quyền nhỏ hơn. Mô hình này chỉ được áp dụng khi phiên bản, cấu hình và quy trình triển khai hỗ trợ đầy đủ, bao gồm các thao tác startup cần thiết.

Không nên tuyên bố mô hình tách đã hoạt động chỉ vì migration thủ công tạo được bảng. Cần kiểm tra:

1. Khởi động bình thường với schema đúng phiên bản.
2. Những bảng/metadata hoặc khóa migration mà startup cần truy cập.
3. Nâng cấp theo đường hỗ trợ, với thứ tự dừng/khởi động và khả năng tương thích đúng.
4. Quyền của các đối tượng mới sau migration.
5. Các replica/vùng và quy trình phục hồi có cùng hành vi.

Không tự sửa bảng Keycloak hoặc metadata migration để bỏ qua lỗi quyền. Điều đó có thể làm mất tính nhất quán và tạo trạng thái không được quy trình nâng cấp hỗ trợ.

### Điều phối migration

Nhiều node khởi động cùng lúc có thể cần phối hợp thông qua cơ chế của sản phẩm/database. Thiết kế triển khai phải tuân thủ cách nâng cấp được hỗ trợ, không suy rằng mọi phiên bản có thể trộn trong một rolling upgrade tùy ý.

Nếu gặp lock hoặc migration chưa hoàn tất, điều tra tiến trình thực sự đang chạy và trạng thái database. Không xóa lock theo thói quen khi chưa xác định không còn thao tác đang thực hiện.

## 7. Ví dụ phân quyền PostgreSQL ở mức khái niệm

Ví dụ sau minh họa ý tưởng cấp quyền dữ liệu cho một runtime role trong một schema đã tồn tại và đã được migration bằng quy trình phù hợp. Nó không phải bộ quyền được chứng nhận cho mọi phiên bản Keycloak hoặc mọi cách quản lý schema.

```sql
-- Database iam_db và schema keycloak đã được chuẩn bị.
-- Credential/cơ chế xác thực được cấp qua kênh riêng, không ghi vào script.
CREATE ROLE kc_runtime
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION;

GRANT CONNECT ON DATABASE iam_db TO kc_runtime;
GRANT USAGE ON SCHEMA keycloak TO kc_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
    ON ALL TABLES IN SCHEMA keycloak
    TO kc_runtime;

-- Chỉ cần khi các đối tượng/phiên bản triển khai thực sự sử dụng sequence.
GRANT USAGE
    ON ALL SEQUENCES IN SCHEMA keycloak
    TO kc_runtime;
```

Các điểm phải kiểm tra trước khi áp dụng:

- Runtime không sở hữu các đối tượng hoặc có role membership cho phép đạt quyền rộng hơn ngoài ý định.
- Những quyền từ `PUBLIC` hoặc role khác không làm mở schema/database không liên quan.
- Startup và migration có quy trình thích hợp với quyền đang cấp.
- Các bảng metadata cần thiết và hành vi sequence đã được kiểm thử.
- Cơ chế xác thực database không được cấu hình thành cho phép kết nối tùy ý chỉ vì role có `LOGIN`.

Quyền `ON ALL TABLES` áp dụng cho những bảng hiện có trong phạm vi schema ở thời điểm thực thi. Nó không mặc nhiên bảo đảm mọi bảng mới sau một lần nâng cấp đều có cùng quyền.

### Quyền mặc định cho đối tượng mới

Có thể quản lý default privileges theo role thực sự tạo đối tượng, ví dụ:

```sql
-- Chỉ đúng nếu đối tượng mới được tạo dưới role kc_owner tương ứng.
ALTER DEFAULT PRIVILEGES FOR ROLE kc_owner IN SCHEMA keycloak
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO kc_runtime;

ALTER DEFAULT PRIVILEGES FOR ROLE kc_owner IN SCHEMA keycloak
    GRANT USAGE ON SEQUENCES TO kc_runtime;
```

Nếu migration tạo đối tượng dưới một role khác, các default privileges này không tự áp dụng cho nó. Owner role, login role và role dùng khi tạo đối tượng phải được hiểu chính xác.

Không sao chép bộ quyền này sang hệ database khác rồi đổi tên câu lệnh. Mỗi hệ có mô hình ownership, schema, sequence và quyền vận hành riêng.

## 8. Backup, restore và monitoring không dùng chung quyền runtime

### Backup

Một tài khoản có thể đọc database phục vụ backup vẫn có thể đọc password hash, client secret hoặc vật liệu khóa lưu trong phạm vi đó. “Read-only” không có nghĩa ít nhạy cảm đối với hệ thống danh tính.

Phương pháp logical dump, snapshot hoặc physical backup có yêu cầu quyền khác nhau. Một cơ chế replication/physical backup có thể cho khả năng rộng hơn nhiều so với một số quyền đọc bảng. Chọn phương pháp và quyền theo tài liệu của hệ database, đồng thời bảo vệ artifact backup như dữ liệu nhạy cảm.

Không tái sử dụng runtime credential cho mọi job backup chỉ vì nó đã có sẵn trong secret store.

### Restore

Restore thường cần tạo hoặc thay dữ liệu/đối tượng tại môi trường đích. Quyền này khác với chỉ đọc bản sao.

Thực hiện restore test trong môi trường cách ly; xác minh chuỗi kết nối không trỏ production trước khi ghi dữ liệu. Quyền restore production phải thuộc quy trình được kiểm soát, không nằm thường trực trong một job kiểm tra backup.

### Monitoring

Monitoring cần thống kê kết nối, dung lượng, lock, độ trễ hoặc replication theo phạm vi. Nó không nên mặc nhiên có quyền đọc toàn bộ bảng người dùng/credential.

Một số view thống kê hoặc query log có thể lộ SQL text, định danh hoặc dữ liệu. Đánh giá quyền và output của công cụ monitoring, không chỉ quyền truy vấn bảng nghiệp vụ.

### Truy cập con người

Tránh một tài khoản dùng chung cho mọi người trực vận hành. Danh tính riêng hoặc cơ chế truy cập có thể truy vết giúp biết ai thực hiện thay đổi, thay vì chỉ biết một tên `dbadmin` chung.

## 9. Credential database và đường mạng

### Lưu và phân phối credential

Lưu credential trong hệ thống quản lý secret phù hợp và cấp quyền đọc theo workload/môi trường. Không ghi mật khẩu vào image, Git, command history, ticket hoặc output chẩn đoán.

Ví dụ ý định cấu hình:

```text
Database vendor:     hệ được hỗ trợ trong triển khai
Database/schema:     dành cho môi trường Keycloak tương ứng
Runtime username:    danh tính runtime đã được giới hạn
Runtime credential:  được cấp qua secret manager
Database endpoint:   địa chỉ được xác thực qua TLS theo cấu hình
```

URL kết nối có thể chứa credential hoặc tham số nhạy cảm. Công cụ log cấu hình cần che chúng phù hợp, không chỉ che trường có tên `password`.

### TLS và xác thực server

Kết nối được mã hóa nhưng không kiểm tra đúng server vẫn có thể bị dẫn tới một endpoint không mong muốn. Cấu hình TLS cần phù hợp với chứng thư, hostname và trust store của hệ database.

Nếu nền tảng hỗ trợ xác thực bằng danh tính máy hoặc credential ngắn hạn, đánh giá cách tích hợp với pool và vòng đời credential. Không mặc định đổi cơ chế xác thực là không cần xử lý refresh/reconnect.

### Giới hạn nguồn kết nối

Database chỉ nên nhận các nguồn cần thiết: workload Keycloak, migration, backup và monitoring theo thiết kế. Hạn chế mạng giúp giảm phạm vi dùng credential bị lộ, nhưng không thay thế quyền SQL.

Một workload cùng mạng bị chiếm quyền có thể thử kết nối nếu firewall cho phép quá rộng. Cần định nghĩa nguồn theo mức chi tiết mà nền tảng hỗ trợ và rà soát các đường truy cập dự phòng.

## 10. Connection pool cũng là quyền sử dụng tài nguyên

Mỗi node Keycloak có thể duy trì pool kết nối. Số kết nối tối đa của database phải bao phủ trạng thái triển khai nhiều node, kể cả replica tăng tạm trong rolling deployment và các tác vụ vận hành.

Mô hình tính sơ bộ:

```text
N_node_tối_đa × P_pool_mỗi_node
+ C_migration_backup_monitoring
+ C_ứng_dụng_khác
+ C_dự_phòng
<= Giới_hạn_kết_nối_có_thể_sử_dụng
```

Ví dụ, bốn node tại thời điểm rollout, mỗi node tối đa 30 kết nối, dùng tối đa 120 kết nối. Nếu nhóm tác vụ vận hành và ứng dụng khác cần 50, phải còn đủ phần dự phòng trong giới hạn khả dụng đã tính, không chỉ giới hạn danh nghĩa của máy chủ.

Cần chú ý:

- Mở rộng số node có thể làm vượt giới hạn dù mỗi node không đổi.
- Một rollout tạo node mới trước khi node cũ dừng có thể tăng đột biến kết nối.
- Retry dồn dập khi database lỗi có thể làm chậm phục hồi.
- Timeout rất dài có thể khiến request tích tụ và che giấu vấn đề.
- Connection limit theo role có thể hữu ích nhưng phải khớp tổng pool hợp lệ.

Không tăng pool vô hạn để xử lý mọi lỗi latency. Kiểm tra query, lock, dung lượng, tài nguyên database và hành vi ứng dụng theo bằng chứng.

## 11. Rotation credential và kết nối đang mở

Thay mật khẩu database không nhất thiết làm các kết nối đã xác thực bị đóng ngay. Pool có thể tiếp tục sử dụng kết nối cũ, rồi mới thất bại khi mở kết nối mới.

Một quy trình rotation cần kiểm chứng:

1. Khả năng chuyển tiếp credential theo cơ chế database/nền tảng được chọn.
2. Cách phân phối credential mới đến mọi replica và job.
3. Workload có cần reload/restart pool hay không.
4. Một kết nối mới thực sự xác thực bằng credential mới thành công.
5. Credential cũ không còn mở được kết nối mới sau khi kết thúc chuyển đổi.
6. Các kết nối cũ đã được xử lý theo mục tiêu, đặc biệt khi có sự cố lộ credential.

Tùy hệ database, có thể dùng danh tính mới hoặc cơ chế chuyển tiếp được hỗ trợ. Nếu đổi login role, phải kiểm tra ownership, default privileges và các quyền liên quan; không chỉ sao chép mật khẩu.

### Thu hồi tài khoản khi có sự cố

Vô hiệu login hoặc thu hồi quyền mở kết nối không tự bảo đảm đã chấm dứt mọi session database đang tồn tại. Cần xác minh hành vi của hệ database và xử lý các kết nối liên quan theo quy trình.

Không đóng hàng loạt mọi kết nối của một database dùng chung mà không đánh giá tác động. Phải xác định principal, nguồn và phiên cần xử lý, đồng thời bảo đảm workload hợp lệ có đường khôi phục bằng credential an toàn.

## 12. Không sửa dữ liệu Keycloak trực tiếp như công cụ quản trị thường ngày

Một tài khoản SQL có quyền cập nhật có thể bỏ qua validation, audit, cache invalidation và logic của Keycloak. Sửa trực tiếp bảng để đổi role, reset credential hoặc xử lý lỗi có thể tạo trạng thái không nhất quán.

Ưu tiên Admin Console, Admin REST API hoặc cơ chế được hỗ trợ cho thao tác quản trị. Nếu phải có can thiệp database đặc biệt, cần quy trình cụ thể phù hợp với phiên bản và sự cố, không biến một câu SQL tìm thấy trên mạng thành thao tác vận hành tiêu chuẩn.

Cũng không dùng truy vấn đọc toàn bộ bảng credential để chẩn đoán một lỗi đăng nhập đơn lẻ. Chọn bằng chứng ít nhạy cảm hơn nếu đủ để xác định vấn đề.

## 13. Ma trận kiểm chứng quyền

| Tình huống | Kết quả mong đợi |
|---|---|
| Runtime khởi động với schema đúng phiên bản | Thành công theo mô hình quyền đã chọn |
| Login, MFA, cập nhật hồ sơ và refresh theo cấu hình | Các hoạt động hợp lệ không gặp lỗi quyền |
| Tạo/sửa client, role, group bằng công cụ quản trị được phép | Database hỗ trợ đúng thao tác ứng dụng |
| Runtime truy cập schema ứng dụng không liên quan | Bị từ chối |
| Runtime tạo database/role hoặc dùng đặc quyền ngoài thiết kế | Bị từ chối |
| Migration trên bản sao kiểm thử | Hoàn thành theo đường nâng cấp được hỗ trợ |
| Bảng/sequence mới sau migration | Có đúng quyền runtime, không dựa vào may mắn |
| Backup/restore thử | Hoạt động với danh tính và môi trường đúng phạm vi |
| Monitoring | Đọc đủ thống kê cần thiết, không được mở rộng dữ liệu ngoài mục tiêu |
| Rotation credential | Kết nối mới dùng credential mới thành công; credential cũ bị xử lý theo kế hoạch |
| Rollout/failover | Không vượt pool và không quay về credential/quyền cũ |

Kiểm thử “không có lỗi” cần bao phủ các hành vi ghi dữ liệu và job nền quan trọng. Một health check trả thành công không chứng minh mọi quyền vận hành cần thiết đều đủ.

Ngược lại, nếu một phép thử DDL bị từ chối nhưng runtime là owner hoặc có thể chuyển sang role đặc quyền khác, chưa thể kết luận đặc quyền đã được loại bỏ. Phải kiểm tra quyền hiệu lực đầy đủ.

## 14. Chẩn đoán các lỗi phổ biến

### Đăng nhập database thất bại

Kiểm tra endpoint, username, phương thức xác thực, credential được nạp, TLS và giới hạn nguồn. Không cấp thêm quyền SQL để sửa lỗi chưa qua được bước xác thực kết nối.

### `permission denied` trên schema hoặc bảng

Xác định câu lệnh/thao tác đang thất bại, schema thực tế, owner, role hiệu lực và thời điểm đối tượng được tạo. Sau migration, đối tượng mới có thể chưa nhận đúng quyền do default privileges đặt cho sai role tạo.

Không sửa bằng superuser nếu chưa xác định quyền thiếu chính xác. Một lỗi do trỏ nhầm database/schema cần sửa cấu hình, không mở rộng tài khoản sang dữ liệu khác.

### Runtime chạy ổn nhưng upgrade thất bại

Kiểm tra mô hình migration, quyền DDL, ownership và metadata cần thiết. Đây có thể là khoảng trống trong quy trình tách nhiệm vụ, không phải lý do tự chỉnh schema để bỏ qua migration.

### Lỗi kết nối chỉ xảy ra khi rollout

Đối chiếu tổng pool ở trạng thái nhiều node nhất, giới hạn theo role/server và các job vận hành cùng thời điểm. Một pool cho từng node hợp lý vẫn có thể làm tổng vượt ngưỡng.

### Đổi mật khẩu rồi một số node vẫn hoạt động, số khác lỗi

Node còn kết nối trong pool có thể chưa xác thực lại; node mới phải mở kết nối bằng credential đang được cấp. Kiểm tra phiên bản secret và thực hiện phép thử kết nối mới, tránh kết luận rotation đã thành công chỉ từ node cũ.

### Tài khoản backup không cần quyền ghi nhưng vẫn nhạy cảm

Rủi ro đọc bí mật vẫn tồn tại. Giới hạn nơi dùng, thời gian truy cập, khả năng xuất dữ liệu và bảo vệ artifact, thay vì coi read-only là đã đủ.

## 15. Ví dụ vận hành cho nền tảng học tập

Một cụm Keycloak có ba replica, một database riêng và quy trình triển khai có thể tạo thêm một replica tạm. Đội nền tảng muốn tránh mọi replica giữ quyền nâng cấp thường trực.

Kế hoạch được kiểm chứng trên bản sao môi trường:

- Xác định cách phiên bản Keycloak kiểm tra/cập nhật schema và những quyền startup thực sự cần.
- Chuẩn bị danh tính migration theo quy trình nâng cấp được hỗ trợ.
- Cấp runtime quyền dữ liệu đã kiểm thử, không sở hữu đối tượng ngoài ý định.
- Cấu hình quyền đối tượng mới đúng role thực sự tạo chúng.
- Dùng tài khoản backup và monitoring riêng, với output không chứa secret.
- Tính pool theo bốn replica ở thời điểm rollout, không chỉ ba replica ổn định.
- Diễn tập nâng cấp, rotation và restore trước khi áp dụng production.

Trong diễn tập đầu, login thành công nhưng một thao tác quản trị ghi vào bảng mới thất bại. Nguyên nhân là bảng được tạo dưới role khác với role được đặt default privileges. Đội sửa quy trình tạo/cấp quyền và kiểm thử lại, thay vì cấp superuser cho runtime.

Một bài học khác là sau rotation, các replica cũ còn kết nối nên vẫn khỏe, còn replica mới lỗi xác thực. Phép thử mở kết nối mới giúp phát hiện việc một secret reference chưa được cập nhật trước khi rollout rộng.

## 16. Tiêu chí hoàn thành thiết kế quyền

Một thiết kế tài khoản database phù hợp cần có bằng chứng rằng:

- Runtime không có đặc quyền hạ tầng ngoài nhu cầu đã xác định.
- Quyền hiệu lực được kiểm tra cả membership, ownership và default privileges.
- Migration/startup/nâng cấp được hỗ trợ với mô hình quyền đã chọn.
- Backup, restore, monitoring và truy cập con người có danh tính/phạm vi rõ ràng.
- Credential, TLS và nguồn kết nối được bảo vệ.
- Pool được tính cho mở rộng, rollout và tác vụ vận hành.
- Rotation/thu hồi xử lý cả kết nối mới và session đã tồn tại theo mục tiêu.
- Khôi phục và failover không phục hồi credential hoặc quyền đã bị loại bỏ.

Quyền database là quyền đối với nền tảng danh tính ở tầng lưu trữ. Giới hạn đúng phải đi cùng khả năng vận hành đã kiểm chứng, để mỗi tài khoản chỉ có quyền cần thiết và mỗi giai đoạn thay đổi đều có đường thực hiện rõ ràng.