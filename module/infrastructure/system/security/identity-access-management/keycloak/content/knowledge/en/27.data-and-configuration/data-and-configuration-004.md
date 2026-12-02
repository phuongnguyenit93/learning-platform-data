# TLS cùng bảo vệ mật khẩu kết nối

## Mục tiêu và phạm vi

Một mật khẩu database đủ mạnh vẫn có thể bị lộ qua cấu hình, image hoặc log. Một kết nối có mã hóa vẫn có thể tới máy chủ giả nếu client bỏ xác minh chứng thư và hostname. Vì vậy, bảo vệ kết nối của Keycloak cần đồng thời kiểm soát **đường truyền**, **danh tính máy chủ** và **vòng đời credential**.

Bài học thuộc chương **Dữ liệu và cấu hình**, dùng kết nối database làm tình huống chính. Những nguyên tắc cũng được đối chiếu với LDAP, SMTP và IdP ngoài, vì mỗi loại có đường cấu hình và cơ chế tiêu thụ bí mật riêng.

Sau bài học, bạn có thể:

- Phân biệt mã hóa TLS, xác minh máy chủ và xác thực bằng credential.
- Cấu hình kết nối database có nguồn tin cậy phù hợp theo phiên bản Keycloak.
- Cấp mật khẩu mà không nhúng vào image, Git hoặc tham số lệnh dễ lộ.
- Bảo toàn giá trị bí mật qua các lớp shell, template và xử lý cấu hình.
- Xoay mật khẩu/chứng thư có kiểm chứng trên kết nối mới và mọi node.
- Xử lý lỗi, sự cố lộ lọt và phục hồi mà không làm sống lại credential đã thu hồi.

Nội dung tập trung hạ tầng bảo mật chung, độc lập ngôn ngữ và framework của ứng dụng. Domain, đường dẫn, tài khoản và tên phiên bản bí mật trong bài chỉ là minh họa.

## 1. Ba câu hỏi khác nhau của một kết nối an toàn

| Câu hỏi | Lớp kiểm soát | Ví dụ |
|---|---|---|
| Dữ liệu truyền có bị đọc hoặc thay đổi trên chặng mạng không? | Bảo vệ đường truyền | TLS được thiết lập trước dữ liệu nhạy cảm |
| Đối tác có đúng máy chủ đã được phép không? | Xác minh danh tính máy chủ | Chuỗi CA và hostname hợp lệ |
| Keycloak có được phép dùng dịch vụ không? | Xác thực và phân quyền kết nối | Database account có quyền đúng phạm vi |

Ba lớp không thay thế nhau:

- TLS không ngăn một người được quyền đọc log lấy mật khẩu từ log.
- Secret manager không bảo vệ truy vấn gửi qua một kết nối không an toàn.
- Mật khẩu đúng không ngăn Keycloak kết nối nhầm endpoint nếu cấu hình đã bị thay đổi.
- Chứng thư hợp lệ không tự cấp quyền đọc/ghi schema cho mọi client.

```mermaid
flowchart LR
    V[Kho bí mật] -->|Cấp đúng phiên bản| K[Keycloak]
    C[Kho tin cậy và cấu hình endpoint] --> K
    K -->|TLS + xác minh máy chủ + credential| D[Database]
    D -->|Quyền trên database/schema| R[Dữ liệu danh tính]
```

Với proxy database hoặc TLS inspection ở giữa, phải bổ sung nó vào sơ đồ. Hai phiên TLS ở hai phía proxy có hai điểm kết thúc và hai quan hệ tin cậy.

## 2. TLS phải xác minh đúng máy chủ

### 2.1. Mã hóa chưa phải xác minh

Một chế độ có tên gợi ý “SSL enabled” có thể chỉ bật mã hóa mà chưa kiểm tra đầy đủ danh tính đối tác. Cần đọc ngữ nghĩa của tùy chọn trong tổ hợp Keycloak/database đang dùng, không suy từ tên gọi chung.

Bên kết nối cần kiểm tra:

1. Chuỗi chứng thư xây dựng được tới nguồn tin cậy được chấp nhận.
2. Chứng thư còn hạn, đúng mục đích và đáp ứng chính sách.
3. Hostname/IP đích phù hợp danh tính trong chứng thư theo quy tắc xác minh.
4. Đối tác có khả năng sử dụng private key tương ứng trong bắt tay TLS.

Nếu chỉ tin CA nhưng không kiểm tra hostname, một chứng thư khác do cùng CA cấp có thể bị dùng sai ngữ cảnh. Nếu chỉ khớp tên nhưng bỏ kiểm tra nguồn tin cậy, client có thể chấp nhận một chứng thư không được phép.

### 2.2. Endpoint, DNS, SNI và SAN

Giả sử Keycloak kết nối tới `db.internal.example.org`. Chứng thư máy chủ phải phù hợp danh tính đó, kể cả khi DNS hiện trả về một IP khác sau failover.

Không thay URL sang IP rồi tắt kiểm tra tên để vượt lỗi. Với kết nối bằng IP, chứng thư và cơ chế xác minh phải hỗ trợ đúng danh tính IP. SNI giúp máy chủ chọn chứng thư, nhưng không thay thế việc client xác minh tên.

Khi có endpoint writer và nhiều replica, kiểm tra cả đường failover. Một chứng thư đúng ở node hiện tại không chứng minh node sẽ lên thay có chuỗi và danh tính đúng.

### 2.3. Tin CA nào và tin ở đâu?

Nguồn tin cậy cần được cấp bằng quy trình bảo vệ tính toàn vẹn. CA công khai không có tính bí mật như password, nhưng người có thể thêm CA tùy ý có thể làm thay đổi đối tác mà hệ thống chấp nhận.

Đừng đưa cả thư mục chứng thư không rõ nguồn vào truststore chỉ để một kết nối hết lỗi. Xác định CA cần thiết, chủ sở hữu, phạm vi sử dụng và kế hoạch thay thế. Tài liệu [Keycloak: Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore) mô tả kho tin cậy hệ thống và những giới hạn của chính sách hostname.

Không mặc định một tùy chọn xác minh HTTPS/SMTP cũng điều khiển mọi chế độ TLS của database hoặc LDAP. Mỗi client giao thức phải được xác minh riêng.

## 3. Cấu hình database minh họa

### 3.1. Tổ hợp phải được hỗ trợ

Chọn engine/version và tùy chọn theo đúng release Keycloak. Ví dụ dưới đây dùng PostgreSQL và các tùy chọn TLS thống nhất **khi phiên bản đang chạy hỗ trợ chúng**:

```ini
# Các biến môi trường minh họa, không phải cấu hình production hoàn chỉnh.
KC_DB=postgres
KC_DB_URL_HOST=db.internal.example.org
KC_DB_URL_PORT=5432
KC_DB_URL_DATABASE=keycloak
KC_DB_USERNAME=keycloak_app

KC_DB_TLS_MODE=verify-server
KC_DB_TLS_TRUST_STORE_FILE=/run/keycloak-trust/database-ca.pem
```

Mật khẩu được cấp riêng qua cơ chế bí mật, không nằm trong khối cấu hình để đưa vào Git. `verify-server` được hướng dẫn để bật bảo vệ đường truyền và xác minh máy chủ; định dạng trust material còn phụ thuộc nhà cung cấp database. Xem [Keycloak: Configuring the database](https://www.keycloak.org/server/db).

Nếu release cũ chưa có cùng tùy chọn, dùng cơ chế chính thức của tổ hợp đó. Không ép một biến mới vào image cũ rồi coi kết nối đã được bảo vệ chỉ vì container khởi động.

### 3.2. Một URL đầy đủ có thể làm bạn cấu hình nhầm đích

Nếu deployment còn một `KC_DB_URL` hoặc tham số kết nối đầy đủ ở lớp có ưu tiên cao, việc sửa riêng `KC_DB_URL_HOST` có thể không thay đổi nơi thực sự kết nối. Các tham số TLS trong URL cũng có thể mâu thuẫn với cấu hình khác.

Cần biết nguồn cấu hình có hiệu lực: CLI, biến môi trường, file và những nguồn được phiên bản hỗ trợ. Tài liệu [Configuring Keycloak](https://www.keycloak.org/server/configuration) mô tả thứ tự ưu tiên và cú pháp.

Không chẩn đoán bằng cách in toàn bộ URL nếu nó chứa credential. Chỉ ghi metadata cần thiết như host, database, username, chế độ TLS và tên nguồn cấu hình sau khi đã che dữ liệu nhạy cảm.

### 3.3. Cấu hình ở phía máy chủ database

Client yêu cầu TLS là một nửa của bài toán. Phía database cần:

- Trình bày chứng thư và chuỗi phù hợp.
- Bảo vệ private key và quyền thay cấu hình.
- Chỉ cho nguồn mạng cần thiết kết nối.
- Áp dụng chính sách xác thực và quyền database/schema đúng phạm vi.
- Bắt buộc phương thức bảo vệ đường truyền theo thiết kế, tránh đường thay thế yếu hơn.

Không để một listener plaintext mở rộng ra mạng ngoài chỉ vì client chính hiện dùng TLS. Cần quản lý cả những đường truy cập khác tới cùng dịch vụ.

## 4. Mật khẩu kết nối khác mật khẩu người dùng

Mật khẩu database xác thực danh tính kỹ thuật của Keycloak với database. Nó khác mật khẩu của học viên được quản lý trong hệ thống danh tính.

Không sao chép cơ chế băm mật khẩu người dùng rồi dùng giá trị băm tùy ý làm mật khẩu kết nối. Credential phải được sử dụng theo giao thức và cơ chế mà máy chủ đích hỗ trợ. Một giá trị được đặt tên `hashed_password` trong file cấu hình không tự tạo an toàn nếu chính giá trị đó có thể được dùng như credential.

Dùng tài khoản riêng cho Keycloak, môi trường và phạm vi được thiết kế. Tránh dùng tài khoản quản trị toàn database server. Nếu tách migration với runtime, phải có quy trình và quyền phù hợp; không tùy tiện cắt quyền khiến nâng cấp schema thất bại.

Phạm vi lộ lọt được giới hạn bởi cả credential lẫn ACL. Một password ngẫu nhiên mạnh nhưng gắn tài khoản toàn quyền vẫn có tác động lớn khi bị lộ.

## 5. Cấp bí mật mà không để nó đi theo artifact

### 5.1. Tách ba loại dữ liệu

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| Cấu hình không chứa secret | Host, database, username, TLS mode, đường CA | Phiên bản hóa trong kho cấu hình nội bộ phù hợp |
| Tham chiếu bí mật | `learning/prod/database/password`, version `v17` | Ghi trong inventory/pipeline, cấp quyền theo môi trường |
| Giá trị thật | Password được nguồn sở hữu chấp nhận | Chỉ qua kênh bí mật và chỉ tới nơi cần tiêu thụ |

Đường tham chiếu trên là minh họa cho kho ngoài, không phải tên tùy chọn chuẩn của Keycloak. Pipeline hoặc provider được hỗ trợ cần ánh xạ nó sang nguồn cấu hình mà server thực sự đọc.

### 5.2. Tránh tham số dòng lệnh chứa giá trị

Truyền password trực tiếp ở tham số lệnh có thể làm nó xuất hiện trong lịch sử, thông tin tiến trình, log khởi chạy hoặc hệ thống CI. Việc viết tham số bằng một biến shell không bảo đảm an toàn: shell có thể mở rộng biến thành giá trị thật trước khi tạo tiến trình.

Ưu tiên cấp từ cơ chế secret injection/configuration source được quản lý. Không đưa giá trị vào Dockerfile, image layer, manifest có thể đọc rộng hoặc artifact triển khai lưu lâu.

Biến môi trường thường thuận tiện nhưng không phải kho mã hóa. Người có quyền đủ cao với workload, cấu hình runtime hoặc bộ nhớ chẩn đoán có thể đọc được. Cần hạn chế quyền xem deployment, exec, dump, log và khả năng điều khiển tiến trình.

### 5.3. Secret dạng file cần đường tiêu thụ được hỗ trợ

Một nền tảng có thể cấp secret bằng volume/file. Cần hiểu Keycloak đọc nó bằng cơ chế nào. Không tự suy mọi biến đều có biến thể `_FILE`, hoặc điền một đường dẫn vào `KC_DB_PASSWORD` rồi mong server tự đọc nội dung file.

Nếu dùng wrapper/agent được tổ chức quản lý, nó cũng phải:

- Không in giá trị hoặc bật shell tracing cho thao tác bí mật.
- Không ghi file tạm quyền rộng.
- Xử lý lỗi nguồn secret có chủ đích.
- Bảo toàn chính xác giá trị.
- Chỉ chuyển giá trị tới tiến trình cần thiết.

Một file secret chỉ nên được cấp cho workload và bộ phân phối được phép. Cấp quyền đọc tối thiểu và hạn chế quyền ghi; không sửa lỗi permission bằng cách cho mọi tài khoản đọc.

### 5.4. Kho bí mật không tự cấp lại quyền ở máy chủ đích

Cập nhật giá trị trong kho phải khớp credential được database chấp nhận. Một secret version mới không có tác dụng nếu tài khoản ở database vẫn dùng password khác.

Ngược lại, xóa entry trong kho không thu hồi giá trị cũ tại database. Thu hồi phải thực hiện ở hệ thống sở hữu credential và kiểm tra các kết nối/phiên liên quan.

## 6. Bảo toàn ký tự qua các lớp cấu hình

### 6.1. Một giá trị có thể bị xử lý nhiều lần

Đường phân phối thường có nhiều lớp:

```text
Kho bí mật
    -> API/agent cấp giá trị
    -> template/orchestrator
    -> biến môi trường hoặc file
    -> cơ chế đọc cấu hình Keycloak
    -> client giao thức
```

Ký tự `$`, `${...}`, dấu nháy, gạch chéo ngược, dấu chấm phẩy hoặc xuống dòng có thể được một lớp diễn giải. Khi password sai sau triển khai, nguyên nhân có thể là giá trị đã bị biến đổi, không phải nguồn credential cấp sai.

Không giảm độ mạnh password hoặc chỉ dùng một tập ký tự quá đơn giản để né lỗi phân phối. Cần sửa cách xử lý giá trị.

### 6.2. Cơ chế giữ nguyên giá trị theo phiên bản

Hướng dẫn Keycloak hiện hành mô tả tiền tố `KCRAW_` để bảo toàn ký tự `$` trong giá trị biến môi trường, bao gồm `KCRAW_DB_PASSWORD`. Chỉ dùng khi release đang chạy hỗ trợ; với release khác, áp dụng quy tắc escaping/configuration source được tài liệu chỉ định. Xem [Configuring Keycloak: preserving literal values](https://www.keycloak.org/server/configuration).

Không đặt đồng thời nhiều nguồn password với giá trị khác nhau rồi đoán nguồn nào thắng. Mọi lớp trước Keycloak, như công cụ template hoặc shell, vẫn phải giữ nguyên giá trị; cơ chế raw của server không sửa được một secret đã bị biến đổi trước khi tới tiến trình.

### 6.3. Những lỗi file thường gặp

- Công cụ tạo file thêm newline không thuộc password thực.
- Một lớp trim bỏ khoảng trắng vốn có trong giá trị.
- Encoding làm thay byte của credential có ký tự ngoài ASCII.
- Cập nhật file không nguyên tử khiến tiến trình đọc bản đang ghi dở.
- Node mới mount sai path hoặc nhận một bản version cũ.

Quy ước nên xác định rõ secret là chuỗi nào và cách biểu diễn nó. Không tự động cắt khoảng trắng cho mọi secret. Kiểm tra bằng dữ liệu tổng hợp có ký tự đại diện trong môi trường thử, sau đó xác minh kết nối bằng giá trị được cấp thật mà không in nó ra.

### 6.4. Không dùng log plaintext làm phép so sánh

Để đối chiếu việc phân phối, dùng version ID của kho, revision của workload và metadata an toàn. Tránh ghi password thật hoặc hash thô của password vào báo cáo; hash của credential yếu có thể hỗ trợ dò đoán ngoại tuyến.

Một chuỗi bị che trong giao diện không chứng minh các lớp khác cũng che. Kiểm tra request/response, log pipeline, crash dump và artifact theo đường dữ liệu thực tế.

## 7. Phân biệt cấu hình server với Vault của realm

Keycloak có cơ chế Vault cho những trường được hỗ trợ trong cấu hình realm, như SMTP password, LDAP Bind Credential và Client Secret của IdP OIDC. Biểu thức `${vault.<key>}` không phải cơ chế chung để mọi tùy chọn server tự tải secret. Xem [Keycloak: Using a vault](https://www.keycloak.org/server/vault).

| Tình huống | Điều cần xác minh |
|---|---|
| Database password của server | Nguồn cấu hình server hỗ trợ và cách giữ nguyên giá trị |
| LDAP Bind Credential | Field có hỗ trợ Vault, resolver và mapping đúng realm |
| SMTP password | Field/mode xác thực thực sự dùng credential đó |
| OIDC IdP Client Secret | Đúng client ngoài và phương thức client authentication |
| TLS private key có password | Nguồn password giải mã và quyền đọc key theo cấu hình listener/client |

Không đặt `${vault.dbPassword}` vào một tùy chọn database rồi coi là đã tách secret nếu chưa có cơ chế được hỗ trợ xử lý biểu thức đó. Tương tự, không coi một file CA công khai là nơi lưu password.

Với mỗi loại, phải thử node mới và kết nối mới. Một pool còn nóng hoặc token được cache có thể khiến cấu hình sai không lộ ngay.

## 8. Xoay mật khẩu kết nối có kiểm chứng

### 8.1. Xác định khả năng chồng lấn

Có ba mô hình thường gặp:

| Mô hình nguồn credential | Cách phối hợp |
|---|---|
| Cho phép hai credential đồng thời | Cấp mới, chuyển mọi nơi tiêu thụ, thử rồi thu hồi cũ |
| Một password hiện hành cho một tài khoản | Cửa sổ thay đổi phối hợp; có thể có gián đoạn khi node chưa cập nhật |
| Có thể dùng tài khoản kỹ thuật thứ hai | Cấp quyền tương đương đúng phạm vi, chuyển cả username/password, rồi thu hồi tài khoản cũ |

Không giả định database hoặc dịch vụ nào cũng hỗ trợ hai password hoạt động cùng lúc. Tài khoản thứ hai cũng không nên được cấp quyền rộng hơn chỉ để chuyển đổi dễ hơn.

### 8.2. Runbook đề xuất

1. **Kiểm kê:** database endpoint, tài khoản, mọi node/job/CLI dùng credential, nguồn secret, thời điểm hết hạn và cách áp dụng cấu hình.
2. **Chuẩn bị:** tạo credential mới tại nguồn sở hữu, chuẩn bị version trong kho và phương án quay lại phù hợp.
3. **Phân phối:** cập nhật đúng workload, tránh cặp username mới/password cũ hoặc ngược lại.
4. **Áp dụng:** reload/restart theo khả năng được hỗ trợ; không tự suy từ việc volume đã đổi rằng cấu hình trong tiến trình đã đổi.
5. **Kiểm chứng:** tạo kết nối mới từ từng nhóm node và thử đường nghiệp vụ đại diện.
6. **Thu hồi:** vô hiệu hóa giá trị/tài khoản cũ tại nguồn khi đủ điều kiện.
7. **Xác minh lại:** thử kết nối mới và node mới sau thu hồi; lưu bằng chứng không chứa secret.

Nhớ các tác vụ ít chạy như export, backup, migration hoặc diễn tập phục hồi. Một lần xoay có thể thành công với cụm đang chạy nhưng làm tác vụ tháng sau lỗi vì vẫn dùng bản cũ.

### 8.3. Kết nối cũ có thể che trạng thái mới

Đổi password không mặc nhiên kết thúc mọi kết nối database đã xác thực. Một node vẫn dùng pool cũ có thể tiếp tục hoạt động, rồi thất bại khi pool cần mở kết nối mới.

Do đó, cần kiểm tra:

- Node đã nhận đúng version secret chưa.
- Cấu hình runtime có thực sự dùng version đó chưa.
- Có kết nối mới được xác thực bằng credential mới không.
- Sau khi cũ bị thu hồi, workload khởi động mới còn hoạt động không.

Nếu password bị lộ, còn phải đánh giá các phiên database được tạo trước thu hồi và cơ chế kết thúc chúng theo nhà cung cấp. Không coi đổi password là bằng chứng mọi truy cập đang tồn tại đã bị cắt.

### 8.4. Credential ngắn hạn hoặc danh tính workload

Một số hệ thống có cơ chế credential động, token ngắn hạn hoặc xác thực dựa trên workload. Chỉ chọn khi tổ hợp Keycloak/database và phương thức kết nối được hỗ trợ rõ ràng.

Cần giải quyết việc hết hạn, làm mới, mở kết nối mới, pool và khởi động lại. Không thay password tĩnh bằng một token ngắn hạn trong biến môi trường rồi mặc định server tự làm mới mãi. Một cơ chế giảm thời gian tồn tại credential nhưng không có đường gia hạn đúng có thể gây gián đoạn định kỳ.

## 9. Thay chứng thư và CA cùng với credential

### 9.1. Không gộp mọi thay đổi nếu không cần

Đổi password, đổi CA, đổi hostname và nâng database cùng lúc làm khó xác định nguyên nhân lỗi. Với thay đổi định kỳ, có thể tách giai đoạn để mỗi bước có bằng chứng. Nếu sự cố buộc phải thay đồng thời, runbook cần nêu rõ điểm kiểm tra ở từng lớp.

### 9.2. Chuyển CA theo thứ tự tin cậy

```text
Cấp tin cậy CA mới tới các client liên quan
    -> xác nhận mọi node đã nhận
    -> thay chứng thư server sang chuỗi mới
    -> tạo bắt tay/kết nối mới và thử failover
    -> loại CA cũ khi không còn phụ thuộc
```

Truststore mới có thể cần restart hoặc cách tải lại riêng theo phiên bản. Không suy rằng cơ chế reload chứng thư HTTPS đầu vào cũng tải lại toàn bộ trust material của database client.

Khi CA hoặc private key bị nghi lộ, quy trình khẩn cấp cần rút tin cậy có kiểm chứng; không giữ cửa sổ dài chỉ để tránh phải phối hợp. Xem xét mọi nguồn tin cậy và bản sao, không chỉ một file ở một node.

## 10. Kiểm thử đúng thuộc tính an ninh

### 10.1. Phép thử không mang mật khẩu trong lệnh

Với client PostgreSQL tiêu chuẩn trong môi trường có công cụ phù hợp, có thể dùng lời nhắc password để tránh ghi nó vào câu lệnh:

```bash
psql \
  'host=db.internal.example.org port=5432 dbname=keycloak user=keycloak_app sslmode=verify-full sslrootcert=/path/to/database-ca.pem' \
  --password
```

Đây là ví dụ cho công cụ PostgreSQL, không phải cú pháp cấu hình Keycloak. Thực hiện một thao tác chỉ đọc phù hợp để kiểm tra, không thay schema hoặc dữ liệu ngoài ý định.

Kết quả công cụ chỉ chứng minh đường và nguồn tin cậy của công cụ đó. Keycloak có thể ở network namespace khác, đọc file CA khác hoặc bị một nguồn cấu hình khác ghi đè. Cần tiếp tục xác minh từ workload thực.

### 10.2. Ma trận thử nghiệm

Các trường hợp lỗi cần diễn tập trong môi trường kiểm soát bằng credential/tài nguyên thử, tránh khóa tài khoản production hoặc làm hỏng endpoint thật.

| Tình huống | Kết quả mong đợi |
|---|---|
| CA, hostname và credential đúng | Kết nối mới và thao tác cho phép thành công |
| CA không được tin | Kết nối thất bại trước khi luồng tiếp tục không an toàn |
| Chứng thư sai hostname | Bị từ chối |
| Chứng thư hết hạn | Bị từ chối theo chính sách xác minh |
| Máy chủ chỉ có đường không được bảo vệ | Client không hạ xuống cơ chế yếu ngoài thiết kế |
| Password sai | Xác thực thất bại, không thử giá trị mặc định hoặc ghi secret vào log |
| Password có ký tự đặc biệt | Giá trị tới đích được bảo toàn, kết nối đúng |
| Node nhận version cũ | Phát hiện được qua metadata và phép thử kết nối mới |
| Credential cũ đã thu hồi | Không mở được kết nối mới bằng giá trị cũ |
| Tạo node mới sau xoay | Cấu hình và quyền kho đúng, hoạt động bằng version hiện hành |
| Failover database | Máy chủ thay thế có danh tính đúng và client kết nối theo chính sách |
| Mất kho bí mật | Hành vi đúng thiết kế, không fallback password yếu hoặc môi trường khác |

Không chỉ kiểm tra process “running”. Readiness, kết nối mới, truy vấn nghiệp vụ và phép thử âm tính trả lời các câu hỏi khác nhau.

### 10.3. Nguồn bằng chứng an toàn

Bằng chứng có thể gồm:

- Workload revision, secret version ID và thời điểm nhận.
- Database account/endpoint đã được che thông tin không cần thiết.
- TLS mode, CA fingerprint công khai và danh tính máy chủ.
- Mã tương quan, loại lỗi và kết quả phép thử.
- Thời điểm thu hồi cũ và kết quả sau thu hồi.

Không cần ghi password hoặc xuất private key. Nếu phải tăng debug, giới hạn người đọc và thời gian, kiểm tra dữ liệu thật được ghi trước khi gửi vào hệ thống log tập trung.

## 11. Chẩn đoán mà không bỏ lớp bảo vệ

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| TLS handshake lỗi | CA, chuỗi, giao thức, hạn hoặc private key server | Đọc loại lỗi, kiểm tra chứng thư và nguồn tin cậy |
| Hostname mismatch | URL, SAN hoặc đường failover không khớp | Sửa endpoint/chứng thư; giữ xác minh tên |
| Authentication failed sau triển khai | Sai credential, bị biến đổi ký tự, nguồn ghi đè | Đối chiếu version và đường cấp, thử dữ liệu tổng hợp |
| Chỉ node mới lỗi | Mount/path/quyền/version khác node cũ | Kiểm tra cấu hình và mở kết nối mới trên từng nhóm |
| Lỗi xuất hiện muộn sau xoay | Pool cũ che credential chưa cập nhật | Làm mới kết nối theo kế hoạch và kiểm tra phân phối |
| Kết nối được nhưng permission denied | Quyền database/schema không đủ hoặc sai đích | Kiểm tra account và quyền hiệu lực, không cấp toàn quyền tùy tiện |
| Công cụ local được, Keycloak lỗi | Khác network, truststore, nguồn cấu hình hoặc tài khoản | Thử đúng đường workload và metadata có hiệu lực |
| Restore xong nhưng không kết nối | Backup chứa tham chiếu hoặc giá trị đã bị thu hồi | Cấp secret hiện hành và xác nhận nguồn sở hữu |

Không dùng “tắt kiểm tra chứng thư rồi xem có được không” làm cấu hình sửa lỗi cuối cùng. Không gửi ảnh chụp màn hình có password vào ticket. Không xoay qua lại nhiều giá trị mà không ghi version vì có thể mất khả năng biết node nào dùng bản nào.

## 12. Xử lý rò rỉ và phục hồi

### 12.1. Secret đã xuất hiện trong Git hoặc log

Cần thu hồi/thay tại hệ thống đích, phân phối mới và kiểm chứng. Xóa dòng ở commit hiện tại hoặc xóa một log không làm credential cũ mất hiệu lực.

Điều tra phạm vi truy cập, quyền của account và các kết nối đã có. Nếu account có quyền rộng, mức tác động không dừng ở việc người dùng đăng nhập bị lỗi. Phối hợp quản trị database và đội ứng cứu để đánh giá đọc/ghi dữ liệu trái phép.

Các nguyên tắc vòng đời và ứng phó bí mật được trình bày trong [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

### 12.2. Rollback phải khớp hai phía

Quay lại một file cấu hình cũ chỉ hiệu quả nếu nguồn vẫn chấp nhận credential đó và nó còn an toàn. Không rollback về password đã lộ để nhanh chóng khôi phục.

Với một credential hiện hành, phương án phục hồi có thể là cấp giá trị mới khác và đồng bộ lại. Với hai credential chuyển tiếp, có thể quay về bản cũ trong cửa sổ nếu chính sách cho phép. Ghi rõ hành động ở nguồn sở hữu, kho phân phối và workload, không chỉ “restore config”.

### 12.3. Backup cũng có vòng đời secret

Một backup database/config có thể chứa giá trị nhạy cảm hoặc tham chiếu tới nguồn ngoài. Bản khôi phục cần nguồn secret đúng và quyền đọc phù hợp. Không mặc định secret từ thời điểm backup còn hiệu lực.

Ngược lại, khôi phục một hệ thống phụ trợ có thể đưa credential hoặc quyền cũ trở lại. Quy trình phục hồi cần đối chiếu các giá trị đã thu hồi và trạng thái an ninh hiện hành, không chỉ làm dịch vụ khởi động được.

## 13. Bài tập áp dụng

Một cụm có ba node Keycloak. Database password được cấp từ kho quản lý bí mật. Nhóm đã:

- Bật mã hóa nhưng bỏ xác minh hostname.
- Nhúng password vào tham số khởi chạy trong pipeline.
- Cập nhật secret trên hai node, node thứ ba còn version cũ.
- Đổi password tại database rồi thấy mọi node vẫn trả health thành công.
- Tạo một node mới thì kết nối thất bại.

**Yêu cầu:** giải thích vì sao kết luận “đã xoay thành công” chưa đúng và đề xuất cách kiểm tra.

**Hướng phân tích:**

1. Bảo vệ đường truyền còn thiếu xác minh danh tính máy chủ. Cần hostname/chứng thư đúng và thử sai tên bị từ chối, không chỉ thấy một phiên TLS.
2. Password trong tham số lệnh có thể lộ qua các hệ thống quản lý tiến trình/CI. Chuyển sang cơ chế cấp secret phù hợp và đánh giá có cần thu hồi giá trị đã bị lộ hay không.
3. Version mới chưa tới mọi nơi tiêu thụ. Health của node có thể không buộc tạo kết nối mới; pool cũ che lỗi.
4. Kiểm tra nguồn cấu hình, bảo toàn ký tự, mount/quyền và secret version của node mới. Thử kết nối mới từ các node hiện tại.
5. Sau khi mọi workload dùng đúng, xác nhận cũ không mở được kết nối mới. Nếu có nghi ngờ lộ, đánh giá cả phiên database đã xác thực trước thu hồi.
6. Lưu bằng chứng bằng revision, version ID, TLS metadata và kết quả, không in password.

Mẫu ghi nhận hoàn thành:

```text
Môi trường và hệ thống đích:
Tài khoản/credential identity:
TLS mode, hostname và nguồn tin cậy:
Nguồn cấu hình có hiệu lực:
Kho/alias và secret version hiện hành:
Các node/job tiêu thụ đã cập nhật:
Kết quả kết nối mới và node mới:
Kết quả sai CA / sai hostname / sai credential:
Thu hồi credential cũ và xử lý phiên nếu cần:
Quy trình rollback/restore đã kiểm chứng:
Chủ sở hữu, hạn tiếp theo và tham chiếu thay đổi:
```

Bảo vệ kết nối hoàn chỉnh cần chứng minh cả hai điều: Keycloak đang nói chuyện với **đúng máy chủ qua đường được bảo vệ**, và credential chỉ được cấp, lưu, sử dụng, thay thế bởi **đúng chủ thể trong đúng phạm vi**. Một lớp hoạt động tốt không bù cho một lớp còn bỏ ngỏ.