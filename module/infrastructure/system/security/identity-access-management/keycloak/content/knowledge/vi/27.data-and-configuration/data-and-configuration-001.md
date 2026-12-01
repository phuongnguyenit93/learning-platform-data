# Chọn cơ sở dữ liệu theo cấu hình được hỗ trợ

## Mục tiêu và phạm vi

Cơ sở dữ liệu là một phụ thuộc nền tảng của Keycloak. Nó lưu dữ liệu danh tính và cấu hình quan trọng như người dùng, client, role, realm và vật liệu nhạy cảm theo cấu hình triển khai. Chọn một hệ quản trị chỉ vì kết nối thử thành công chưa đủ để bảo đảm khả năng nâng cấp, phục hồi và vận hành production.

Bài mở đầu chương **Dữ liệu và cấu hình** giúp bạn:

- Đọc ma trận hỗ trợ theo đúng phiên bản Keycloak đang dùng.
- Phân biệt hệ quản trị được hỗ trợ, phiên bản đã kiểm thử và sản phẩm chỉ tuyên bố tương thích.
- Chọn cấu hình kết nối, TLS, quyền, schema và ngân sách connection pool phù hợp.
- Đánh giá HA, sao lưu, phục hồi và migration trước khi đưa database vào production.
- Ghi lại quyết định lựa chọn để đội bảo mật, vận hành và phát triển có thể kiểm tra.

Ví dụ dùng Keycloak làm hệ thống quản lý danh tính tập trung cho nền tảng học tập. Nội dung tập trung bảo mật và vận hành chung, không phụ thuộc ngôn ngữ hay framework của ứng dụng sử dụng Keycloak. Các con số cấu hình trong bài là minh họa và cần được đo, đối chiếu trước khi triển khai.

## 1. Bắt đầu từ một bộ cấu hình, không chỉ tên database

### 1.1. Đơn vị cần được hỗ trợ là cả tổ hợp

Một quyết định đầy đủ có dạng:

```text
Bản phân phối và phiên bản Keycloak
+ loại database
+ phiên bản/edition database
+ thành phần kết nối đi kèm theo tài liệu
+ topology và endpoint
+ TLS, schema, charset/collation
+ cách nâng cấp và phục hồi
```

Ví dụ “dùng PostgreSQL” còn thiếu phiên bản, dịch vụ quản lý hay tự vận hành, endpoint writer, phương thức xác minh máy chủ và phương án nâng cấp. “Dùng database tương thích PostgreSQL” còn cần xác nhận sản phẩm cụ thể có nằm trong phạm vi hỗ trợ của phiên bản Keycloak hay không.

Tài liệu [Supported Configurations](https://www.keycloak.org/server/supported-configurations) và [Configuring the database](https://www.keycloak.org/server/db) là điểm xuất phát chính thức. Khi chốt triển khai, dùng tài liệu gắn với release hoặc bản phân phối đã chọn; trang `latest` có thể thay đổi sau này.

### 1.2. Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa thực tế | Điều không được suy ra |
|---|---|---|
| Supported | Tổ hợp nằm trong phạm vi được dự án/bản phân phối công bố hỗ trợ | Mọi tính năng hoặc topology của nhà cung cấp đều được hỗ trợ |
| Tested | Phiên bản được nêu là đã dùng trong kiểm thử tương ứng | Những phiên bản khác chắc chắn lỗi hoặc chắc chắn được hỗ trợ |
| Compatible | Có khả năng tương thích giao thức/SQL do bên cung cấp mô tả | Được Keycloak xác nhận toàn bộ transaction, schema migration và failover |

Một database có thể dùng giao thức quen thuộc nhưng khác hành vi khóa, transaction, collation hoặc DDL. Những khác biệt đó có thể chỉ xuất hiện khi nâng cấp hoặc khi nhiều node cùng hoạt động, không xuất hiện trong lần tạo realm đầu tiên.

### 1.3. Community và bản phân phối có hợp đồng hỗ trợ

Nếu tổ chức dùng một bản phân phối thương mại, cần xem cả ma trận và chính sách của bản phân phối đó. Không áp dụng máy móc danh sách từ một bản community mới hơn cho một bản sản phẩm đang được hỗ trợ theo vòng đời riêng.

Cũng cần phân biệt “nhà cung cấp database hỗ trợ dịch vụ này” với “đơn vị hỗ trợ Keycloak chấp nhận tổ hợp này”. Hai phạm vi không nhất thiết giống nhau.

## 2. Nhóm lựa chọn và câu hỏi đánh giá

Hướng dẫn database của Keycloak liệt kê các hệ như PostgreSQL, MySQL, MariaDB, Microsoft SQL Server và Oracle, cùng một số sản phẩm/dịch vụ được nêu cụ thể. Phiên bản và phạm vi phải được đọc ở bảng hiện hành của release đã chọn, không cố định theo bảng tên dưới đây.

| Nhóm lựa chọn | Phù hợp để cân nhắc khi | Điều cần xác minh |
|---|---|---|
| PostgreSQL | Đội có năng lực vận hành và hệ sinh thái phù hợp | Phiên bản được hỗ trợ, HA, backup, pool và tài nguyên |
| MySQL/MariaDB | Tổ chức đã có nền tảng và quy trình tương ứng | Hai sản phẩm không được coi là một; đối chiếu phiên bản, charset/collation và yêu cầu riêng |
| Microsoft SQL Server/dịch vụ tương ứng | Có hệ thống quản trị, giám sát và hỗ trợ phù hợp | Edition/dịch vụ cụ thể, collation, TLS và cấu hình được công bố |
| Oracle | Tổ chức có tiêu chuẩn và đội vận hành Oracle | Phiên bản, điều kiện cấp phép và yêu cầu đóng gói thành phần kết nối theo tài liệu |
| Dịch vụ managed được nêu rõ | Muốn chuyển một phần công việc vận hành cho nhà cung cấp | Engine/version thực, endpoint, giới hạn dịch vụ, failover và trách nhiệm phục hồi |
| Sản phẩm chỉ nói “compatible” | Có yêu cầu đặc thù cần đánh giá riêng | Chưa được mặc định là lựa chọn hỗ trợ; cần bằng chứng/phạm vi được chấp nhận |

Bảng này không xếp hạng tốc độ hoặc chi phí. Chất lượng lựa chọn phụ thuộc đội vận hành, dữ liệu tải, thời hạn phục hồi và vòng đời sản phẩm của tổ chức.

### Không dùng database phát triển làm production

`dev-file` phục vụ phát triển và không phù hợp production. Việc một bản cài đặt mẫu chạy được với nó không chứng minh có khả năng HA, backup hoặc nâng cấp cần thiết. Hướng dẫn Keycloak yêu cầu thay bằng database production phù hợp; xem [Configuring the database](https://www.keycloak.org/server/db).

Không dùng demo local làm baseline hiệu năng hoặc độ bền dữ liệu cho cụm thật. Cần thử bằng database và topology đại diện.

## 3. Xác định yêu cầu trước khi chọn nhà cung cấp

### 3.1. Loại dữ liệu và mức ảnh hưởng

Keycloak quản lý tài khoản, credential, client, role, group và cấu hình giao thức. Tùy phiên bản/tính năng, còn có dữ liệu phiên và trạng thái khác được lưu bền. Không giả định mọi trạng thái chỉ nằm trong cache hoặc mọi trạng thái đều được database backup bao phủ giống nhau.

Mất hoặc khôi phục sai dữ liệu có thể gây:

- Người dùng không đăng nhập được.
- Client không còn xác thực được hoặc dùng nhầm credential.
- Khóa ký/quan hệ tin cậy không khớp với hệ thống xung quanh.
- Quyền đã cấp hoặc thu hồi quay về trạng thái cũ.
- Phiên và token có hành vi khác dự kiến sau phục hồi.

Vì vậy, database của hệ thống danh tính cần được xem như tài sản an ninh, không chỉ là nơi lưu bảng ứng dụng.

### 3.2. Mục tiêu cần định lượng

| Tiêu chí | Câu hỏi cần có câu trả lời |
|---|---|
| RPO | Có thể chấp nhận mất tối đa bao nhiêu dữ liệu và loại thay đổi nào? |
| RTO | Cần khôi phục chức năng đăng nhập trong bao lâu? |
| Độ trễ | Độ trễ database cho phép là bao nhiêu trong đường login/refresh? |
| Tải | Số login, refresh, cập nhật hồ sơ, đồng bộ và quản trị ở đỉnh là bao nhiêu? |
| Tăng trưởng | Người dùng, client, group, sự kiện và dữ liệu phiên tăng thế nào? |
| Bảo mật | Ai được kết nối, đọc backup, quản trị schema và cấp credential? |
| Vòng đời | Khi Keycloak hoặc DB hết hỗ trợ, kế hoạch nâng cấp là gì? |
| Năng lực vận hành | Ai trực sự cố, thử restore và xử lý failover? |

Số tài khoản không phải chỉ số tải duy nhất. Một hệ thống ít tài khoản nhưng refresh liên tục hoặc đồng bộ lớn có thể tạo áp lực khác hệ thống nhiều tài khoản ít hoạt động.

## 4. Quy trình chọn có thể kiểm tra lại

### Bước 1: Pin bản Keycloak dự kiến

Ghi phiên bản cụ thể, bản phân phối và image/artifact được phép dùng. Không dựa vào tag `latest` trong hồ sơ quyết định. Nếu dùng extension hoặc image tùy chỉnh, ghi rõ thành phần liên quan.

### Bước 2: Đọc đúng ma trận

Lập danh sách engine/version được hỗ trợ cho bản đó. Đánh dấu phiên bản đã kiểm thử và các ghi chú riêng. Kiểm tra cả vòng đời database ở phía nhà cung cấp: một tổ hợp có thể còn chạy được nhưng đã gần hết thời gian được tổ chức chấp nhận vận hành.

### Bước 3: Lọc theo khả năng vận hành

Chỉ giữ những lựa chọn mà đội có thể bảo vệ, sao lưu, phục hồi và nâng cấp. Một database có tính năng mạnh nhưng không có người xử lý sự cố có thể không đáp ứng RTO của tổ chức.

### Bước 4: Đánh giá topology cụ thể

Xác định primary/writer, replica, endpoint failover, vùng mạng và đường TLS. Nếu dùng dịch vụ managed, tìm hiểu khi failover tên endpoint hoặc IP thay đổi ra sao và kết nối cũ được xử lý thế nào.

### Bước 5: Chứng minh bằng thử nghiệm đại diện

Thử tạo schema, tạo realm/client/người dùng, login, refresh, quản trị, tải, failover, backup/restore và nâng cấp trên tổ hợp dự kiến. Một phép thử `SELECT 1` chỉ chứng minh được một phần rất nhỏ.

### Bước 6: Lưu quyết định và điều kiện xem xét lại

Ghi lý do chọn, các ràng buộc, bằng chứng và chủ sở hữu. Xem lại khi nâng Keycloak, đổi phiên bản DB, đổi topology, chuyển dịch vụ managed hoặc thay cơ chế bảo mật kết nối.

## 5. Tách cấu hình build và runtime

### 5.1. Lựa chọn engine phải khớp artifact

Keycloak có tùy chọn được áp dụng ở thời điểm build và tùy chọn được cấp khi chạy. Với image tối ưu, lựa chọn database phải khớp cách image được chuẩn bị. Không đổi một biến runtime rồi mặc định artifact cũ có thể chuyển tùy ý sang engine khác.

Các cách cấu hình và thứ tự ưu tiên giữa CLI, biến môi trường và file được mô tả trong [Configuring Keycloak](https://www.keycloak.org/server/configuration). Sử dụng tùy chọn chính thức của sản phẩm thay vì tùy tiện ghi đè cấu hình tầng dưới.

Mật khẩu database phải được cấp lúc triển khai/chạy theo cơ chế bí mật phù hợp. Không bake giá trị production vào image trong bước build chỉ vì image đã được tối ưu.

### 5.2. Ví dụ phần cấu hình PostgreSQL

```ini
# Các biến môi trường minh họa cho một tổ hợp đã được xác minh hỗ trợ.
KC_DB=postgres
KC_DB_URL_HOST=postgres.internal.example.org
KC_DB_URL_PORT=5432
KC_DB_URL_DATABASE=keycloak
KC_DB_USERNAME=keycloak_app
KC_DB_SCHEMA=keycloak

KC_DB_POOL_INITIAL_SIZE=5
KC_DB_POOL_MIN_SIZE=5
KC_DB_POOL_MAX_SIZE=25
```

Đây chưa phải cấu hình production hoàn chỉnh. Nó chưa cung cấp password, TLS, hostname công khai, quản trị và các thành phần khác. Tên database/schema/user là ví dụ; database và quyền phải được chuẩn bị đúng theo quy trình.

Mật khẩu được cấp riêng qua nguồn bí mật được hỗ trợ. Không đặt chuỗi minh họa như `<SECRET>` vào môi trường thật, không in giá trị trong log và không mặc định biểu thức Vault dùng cho một trường realm cũng được xử lý tại trường cấu hình server này.

Nếu có một URL kết nối đầy đủ, nó có thể thay thế hoặc làm các tùy chọn thành phần không còn quyết định đích thực tế. Tránh vừa có `KC_DB_URL` cũ vừa sửa riêng host/port rồi cho rằng đã chuyển database. Kiểm tra cấu hình có hiệu lực mà không làm lộ credential.

### 5.3. Không dùng thành phần kết nối tùy ý để né ma trận

Một số lựa chọn có yêu cầu đóng gói riêng được tài liệu nêu rõ. Thực hiện đúng ngoại lệ được hỗ trợ đó. Không tự thay thành phần kết nối đi kèm bằng bản mới nhất để biến một engine/version ngoài ma trận thành lựa chọn “đã hỗ trợ”.

Cần thử nâng cấp cả image tùy chỉnh. Khả năng chạy của một extension hoặc thành phần cài thêm không có nghĩa nó được kiểm thử cùng mọi bản vá Keycloak tương lai.

## 6. Bảo mật kết nối và quyền database

### 6.1. Mạng, TLS và xác minh máy chủ

Database không nên trở thành endpoint công khai cho mọi client của nền tảng. Chỉ cấp đường kết nối từ workload Keycloak và công cụ quản trị được cho phép.

TLS phải bảo vệ cả nội dung và danh tính máy chủ. Bật mã hóa nhưng bỏ xác minh chứng thư/hostname vẫn cho phép kết nối tới đích không được xác nhận nếu đường mạng bị chuyển hướng.

Với phiên bản Keycloak hỗ trợ các tùy chọn TLS thống nhất, phần cấu hình PostgreSQL có thể gồm:

```ini
KC_DB_TLS_MODE=verify-server
KC_DB_TLS_TRUST_STORE_FILE=/run/keycloak-trust/database-ca.pem
```

Định dạng trust material và khả năng tùy chọn phụ thuộc database/phiên bản. Đối chiếu phần TLS trong [hướng dẫn database của Keycloak](https://www.keycloak.org/server/db). Với phiên bản khác, dùng cơ chế tương ứng được tài liệu của tổ hợp đó chỉ định.

Thử sai CA, sai hostname và chứng thư hết hạn ở môi trường kiểm soát. Không giải quyết lỗi bằng cách chấp nhận mọi chứng thư. Nếu database dùng mTLS, quản lý thêm chứng thư/khóa client và quyền của danh tính đó; mTLS không tự cấp quyền trên mọi schema.

### 6.2. Tài khoản riêng, phạm vi rõ

Dùng tài khoản dành cho Keycloak và môi trường. Không dùng tài khoản quản trị toàn máy chủ như một giải pháp mặc định.

Tài khoản phải có quyền phù hợp các thao tác schema/data mà cách vận hành đã chọn yêu cầu. Tạo schema ban đầu và migration có thể cần quyền khác thao tác runtime. Nếu tổ chức tách tài khoản migration và runtime, phải xác nhận quy trình đó được tổ hợp hỗ trợ và thử đầy đủ; không tự bỏ quyền rồi hy vọng startup luôn không cần thay schema.

| Danh tính | Nhiệm vụ | Điều nên tránh |
|---|---|---|
| Workload Keycloak | Đọc/ghi dữ liệu và các thao tác được quy trình cho phép | Quyền quản trị toàn bộ database server |
| Tác vụ migration | Thực hiện thay đổi schema đã được kiểm soát | Credential dùng hằng ngày bởi mọi job |
| Backup/restore | Sao lưu và khôi phục theo phạm vi | Người dùng ứng dụng tải được bản sao |
| Người vận hành chẩn đoán | Xem trạng thái cần thiết | Tùy tiện sửa row để thay người dùng/role |

Không chỉnh trực tiếp bảng nội bộ để cấp quyền, sửa credential hoặc giải quyết trạng thái ứng dụng thông thường. Những thao tác đó có thể vượt kiểm tra, cache, audit và ràng buộc mô hình. Dùng Admin API/Console hoặc quy trình sửa chữa được hỗ trợ.

### 6.3. Bảo vệ dữ liệu lưu trữ

Mã hóa ổ đĩa/database và bảo vệ backup theo yêu cầu tổ chức. TLS không bảo vệ một file backup bị sao chép ra ngoài. Kho chứa bản sao có dữ liệu danh tính, client credential hoặc khóa cũng thuộc ranh giới bảo mật của Keycloak.

Tách production và non-production ở dữ liệu, credential và quyền. Không dùng snapshot production làm dữ liệu thử thông thường rồi chỉ đổi endpoint SMTP sau khi đã khởi động bản sao.

## 7. Schema, encoding và cấu hình đặc thù

### 7.1. Chuẩn bị trước lần chạy đầu

Chốt database, schema và các mặc định cần thiết trước khi Keycloak tạo cấu trúc. Charset/collation không phải chi tiết trang trí; nó ảnh hưởng lưu trữ, so sánh và có thể ảnh hưởng migration.

Nền tảng tiếng Việt cần thử tên, thuộc tính và dữ liệu Unicode đại diện. Không chỉ thử chuỗi ASCII. Đồng thời phải tuân thủ giới hạn của các trường và hệ quản trị; khả năng lưu một tên tiếng Việt không chứng minh mọi trường đều có cùng giới hạn ký tự.

### 7.2. Không tùy tiện thay mặc định transaction

Mỗi engine có yêu cầu và tối ưu riêng. Không tự đổi isolation, chế độ commit, collation, index hoặc tính năng sinh khóa chỉ vì một bài viết chung về hiệu năng.

Một thay đổi có thể làm benchmark nhanh hơn nhưng phá giả định về tính nhất quán hoặc làm schema migration thất bại. Chỉ áp dụng cấu hình được hướng dẫn hoặc có đánh giá kỹ thuật và kiểm chứng tương ứng trong phạm vi hỗ trợ.

### 7.3. Database riêng không phải database cho từng realm theo mặc định

Một triển khai Keycloak có thể quản lý nhiều realm trên datastore của nó. Không mặc định có một tùy chọn đơn giản để mỗi realm dùng một database tùy ý và từ đó tạo cách ly vật lý.

Nếu yêu cầu cách ly mạnh theo môi trường hoặc nhóm tenant, đánh giá ranh giới triển khai, credential, dữ liệu và quyền quản trị tương ứng. Realm là một lớp phân tách logic, không thay thế mọi lớp cách ly hạ tầng.

## 8. Connection pool phải tính trên toàn cụm

### 8.1. Vì sao pool lớn hơn không luôn nhanh hơn?

Connection pool giới hạn và tái sử dụng kết nối. Khi mọi kết nối bận, request có thể phải chờ. Tăng pool có thể giúp ở một số tải, nhưng cũng làm tăng phiên database, tranh chấp, bộ nhớ và I/O.

Nếu database đã bão hòa CPU hoặc lock, thêm kết nối có thể làm độ trễ xấu hơn. Cần đo pool utilization, thời gian chờ lấy kết nối, thời gian transaction và tài nguyên DB.

### 8.2. Tính cả scale-out và rolling update

Công thức ngân sách đơn giản:

```text
Kết nối tối đa dự kiến
= tổng(pool max của từng node Keycloak)
+ công cụ/tác vụ liên quan
+ dự phòng quản trị và phục hồi
```

Ví dụ:

- 4 node hoạt động thường xuyên, mỗi node pool max 25: tối đa 100.
- Rolling update có thể tạm có 1 node bổ sung: thêm tối đa 25.
- Công cụ, tác vụ và kết nối quản trị cần dự trù 20.

Tổng kế hoạch là 145 trước các khoản dự phòng khác. Nếu giới hạn khả dụng chỉ là 120, cấu hình tưởng hợp lý lúc bình thường có thể thất bại đúng lúc cập nhật hoặc failover.

Đây là cận lập kế hoạch, không khẳng định mọi pool luôn mở tới max. Cần tính cả autoscaling, node reconnect đồng loạt và chính sách tối thiểu/khởi tạo pool.

### 8.3. Pooler hoặc proxy database

Một proxy có thể giúp quản lý kết nối hoặc failover, nhưng cũng thêm lớp hành vi. Cần xác minh chế độ pooling tương thích transaction, session state và những thao tác Keycloak cần.

Không suy rằng một pooler dùng tốt cho ứng dụng khác sẽ hỗ trợ mọi migration hoặc kiểu kết nối của Keycloak. Thử cả khởi tạo schema, nâng cấp, tải thật và failover, đồng thời đối chiếu phạm vi hỗ trợ.

## 9. HA của Keycloak cần HA của database phù hợp

```mermaid
flowchart LR
    L[Load balancer] --> K1[Keycloak node 1]
    L --> K2[Keycloak node 2]
    K1 --> W[Endpoint ghi đã thiết kế]
    K2 --> W
    W --> P[Database primary / writer]
    P --> R[Replica / standby]
    P --> B[Backup và phục hồi theo thời điểm]
```

Sơ đồ là mô hình khái niệm. Kiểu đồng bộ, failover và yêu cầu topology phải theo tổ hợp được chọn.

### 9.1. Nhiều node Keycloak không loại bỏ điểm lỗi database

Nếu mọi node phụ thuộc một database không có kế hoạch phục hồi, thêm node Keycloak không giải quyết được mất dữ liệu hoặc gián đoạn database. Cache cũng không phải bản sao thay thế đầy đủ để tiếp tục mọi hoạt động danh tính khi datastore mất.

Cần thống nhất:

- Endpoint nào luôn trỏ writer được phép.
- Khi writer đổi, DNS/proxy/kết nối cũ thay đổi thế nào.
- Transaction đang chạy có thể thất bại ra sao.
- RTO/RPO failover có khớp yêu cầu sản phẩm không.
- Có cơ chế ngăn hai writer ngoài ý muốn và split brain không.

### 9.2. Không tự chuyển ghi sang read replica

Read replica có thể phục vụ mục đích riêng của dịch vụ database, nhưng không được mặc định là endpoint thay thế cho workload Keycloak cần ghi và thay schema.

Tương tự, tự phân chia đọc/ghi hoặc dùng topology multi-writer chỉ vì nhà cung cấp quảng bá khả năng đó chưa chứng minh phù hợp Keycloak. Dùng blueprint và cấu hình HA tương ứng, thử hành vi nhất quán và được hỗ trợ.

### 9.3. Độ trễ liên vùng và failover

Kết nối xa làm tăng thời gian của transaction và những đường xử lý phụ thuộc DB. Một database đặt xa mọi node có thể gây độ trễ đáng kể dù CPU còn rảnh.

Nếu yêu cầu đa vùng/đa site, đánh giá theo hướng dẫn HA của phiên bản. Cần thử partition, failover, thời gian sao chép và dữ liệu sau chuyển đổi. Không chỉ đo ping hoặc thử login khi mọi thành phần đều khỏe.

## 10. Migration và nâng cấp là một phần của lựa chọn ban đầu

### 10.1. Lập kế hoạch trước khi schema thay đổi

Trước nâng cấp:

1. Đọc [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/) cho đường phiên bản cụ thể.
2. Xác minh DB hiện tại vẫn được bản Keycloak đích hỗ trợ.
3. Thử nâng cấp trên bản dữ liệu đại diện trong môi trường được bảo vệ.
4. Đo thời gian thay schema, lock, dung lượng và khả năng truy cập trong kế hoạch.
5. Tạo backup có thể phục hồi, pin artifact/cấu hình và xác định điểm dừng.
6. Chỉ chạy các phiên bản đồng thời khi đường rolling upgrade đó được hỗ trợ rõ ràng.

Không cho nhiều phiên bản tùy ý cùng ghi một schema chỉ vì chúng đều khởi động được. Cũng không dùng restart liên tục để cố vượt một lỗi migration.

### 10.2. Rollback image không đồng nghĩa rollback dữ liệu

Sau khi schema đã được nâng, image cũ có thể không tương thích. Phương án quay lại phải xem xét dữ liệu và version cùng nhau, không chỉ đổi tag container.

Nếu phục hồi backup trước nâng cấp, các thay đổi xảy ra sau điểm backup có thể mất. Với hệ thống danh tính, những thay đổi đó có thể là mật khẩu vừa đổi, quyền vừa thu hồi hoặc client secret vừa xoay. Phân tích tác động an ninh và nghiệp vụ trước khi thực hiện.

### 10.3. Đổi engine là một dự án migration riêng

Đổi `KC_DB` từ engine này sang engine khác không tự chuyển dữ liệu. Cần phương pháp được hỗ trợ, ánh xạ, kiểm tra dữ liệu, cửa sổ chuyển đổi và cách quay lại.

Export/import realm có mục đích và giới hạn riêng. Nó không tương đương backup database đầy đủ hoặc sao chép toàn bộ trạng thái đang chạy. Hướng dẫn chính thức mô tả dữ liệu không được bao phủ và yêu cầu nhất quán khi xuất/nhập; xem [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Không dùng partial export từ Admin Console làm bằng chứng có thể phục hồi toàn bộ hệ thống, credential và phiên như trước sự cố.

## 11. Sao lưu và diễn tập khôi phục

### 11.1. Backup thành công chưa chứng minh restore đạt

Cần thử khôi phục vào môi trường cách ly phù hợp, xác nhận:

- Database có thể mở với phiên bản dự kiến.
- Keycloak khởi động bằng artifact/cấu hình tương thích.
- Realm, client, role, group và dữ liệu người dùng cần thiết còn đúng.
- Khóa và secret bên ngoài được cấp từ nguồn đúng.
- Login, token, refresh và tích hợp ngoài hoạt động theo chính sách.
- Không gửi email thật hoặc ghi LDAP thật ngoài ý muốn trong diễn tập.

Thời gian hoàn thành toàn bộ các bước này mới là dữ liệu hữu ích để đánh giá RTO.

### 11.2. Các phụ thuộc ngoài database

Một bản backup có tham chiếu `${vault...}` vẫn cần kho bí mật và quyền đọc phù hợp. Theme, extension, chứng thư, cấu hình proxy và các dịch vụ ngoài cũng có thể cần để hệ thống vận hành đúng.

Nếu client secret đã được nhà cung cấp ngoài thu hồi, khôi phục một backup chứa giá trị cũ không làm nó có hiệu lực trở lại. Ngược lại, phục hồi một trạng thái quyền cũ có thể làm xuất hiện quyền đã thu hồi; phải có kế hoạch đối chiếu sau phục hồi.

### 11.3. Không dùng replica thay backup

Replica giúp một số mục tiêu sẵn sàng, nhưng một lỗi xóa dữ liệu hoặc cập nhật sai có thể được sao chép sang replica. Backup và khả năng phục hồi theo thời điểm giải quyết bài toán khác.

Chính sách lưu phải bao phủ khả năng phát hiện sự cố muộn, yêu cầu dữ liệu và thời gian xử lý. Bảo vệ credential backup, khóa mã hóa và quyền xóa bản sao cùng mức nghiêm túc với credential production.

## 12. Ma trận nghiệm thu tổ hợp database

| Nhóm kiểm tra | Bằng chứng cần có |
|---|---|
| Phạm vi hỗ trợ | Bản Keycloak/DB/service cụ thể và tài liệu đối chiếu |
| Cài mới | Schema được tạo đúng, quyền đủ, không dùng tài khoản toàn quyền ngoài ý định |
| Danh tính cơ bản | Tạo realm/client/người dùng, login và token thành công |
| Dữ liệu tiếng Việt | Lưu/đọc dữ liệu Unicode đại diện và giới hạn hợp lệ |
| TLS | Đúng CA/hostname thành công; sai CA/tên/hạn bị từ chối |
| Credential | Không có secret trong image/log; xoay và node mới vẫn kết nối được |
| Tải | Hỗn hợp login/refresh/quản trị/đồng bộ ở mức đại diện |
| Pool | Ngân sách trên toàn cụm, autoscaling và rolling update |
| Failover | Endpoint writer, kết nối mới, transaction lỗi và thời gian phục hồi |
| Migration | Đường nâng cấp cụ thể, thời gian và điểm quay lại |
| Backup/restore | Khôi phục thực tế và xác minh luồng nghiệp vụ |
| Quan sát | Kết nối, latency, lock, dung lượng, lỗi, backup age và cảnh báo phù hợp |

Không mở rộng kiểm thử thành thay đổi cấu hình ngẫu nhiên. Mỗi phép thử phải trả lời một câu hỏi về tổ hợp đã chọn và có tiêu chí đạt rõ ràng.

## 13. Bài tập quyết định

Một nhóm chuẩn bị Keycloak production với các lựa chọn:

- A: PostgreSQL trong ma trận của release dự kiến, đội đã có runbook backup/restore.
- B: Dịch vụ quảng bá tương thích PostgreSQL nhưng không thấy sản phẩm cụ thể trong ma trận.
- C: Database phát triển hiện đang dùng trong demo, chưa có HA.

Nhóm muốn 4 node Keycloak, có thể tăng lên 6 node khi cao điểm; database chỉ cho ngân sách 180 kết nối. Mỗi node định đặt pool max 40 và rolling update có thể tạo thêm 1 node.

**Yêu cầu:** chọn hướng đánh giá ban đầu, tính rủi ro pool và nêu bằng chứng cần có trước production.

**Hướng phân tích:**

1. A là ứng viên phù hợp để đi tiếp vì đã có bằng chứng hỗ trợ và năng lực vận hành, nhưng vẫn cần kiểm chứng phiên bản, topology, TLS, tải và migration cụ thể.
2. B không bị kết luận chắc chắn không chạy được, nhưng chưa đủ cơ sở để coi là cấu hình hỗ trợ. Cần làm rõ phạm vi trước khi cam kết production.
3. C không đáp ứng vai trò database production chỉ từ kết quả demo.
4. Khi đạt 6 node và thêm 1 node rolling update, riêng pool max đã là `7 × 40 = 280`, vượt 180 trước cả công cụ và dự phòng. Cần điều chỉnh pool/scale/budget theo tải đo được, không chỉ nhìn 4 node ban đầu.
5. Phải có thử restore, failover và nâng cấp trên tổ hợp đã chốt; tài liệu backup thành công không thay thế restore.

Mẫu quyết định kiến trúc có thể ghi:

```text
Keycloak distribution/version và artifact:
Database engine/edition/version/service:
Bằng chứng trong ma trận hỗ trợ:
Topology writer/replica/failover:
Encoding, collation và schema:
TLS và nguồn tin cậy:
Danh tính runtime/migration/backup:
Pool budget với max nodes và surge:
RPO/RTO và kết quả restore/failover:
Đường nâng cấp và giới hạn rolling update:
Các ngoại lệ hoặc thành phần tùy chỉnh:
Chủ sở hữu, ngày xem lại và điều kiện phải đánh giá lại:
```

Một lựa chọn tốt không chỉ có tên hệ quản trị quen thuộc. Nó là tổ hợp được hỗ trợ, được bảo vệ, có ngân sách tài nguyên rõ và có bằng chứng nâng cấp cũng như khôi phục phù hợp với hệ thống danh tính mà tổ chức đang vận hành.