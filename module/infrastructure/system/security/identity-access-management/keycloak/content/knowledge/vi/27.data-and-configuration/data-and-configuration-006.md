# Cấu hình bằng tệp, tham số hoặc biến môi trường

## Mục tiêu và phạm vi

Keycloak có thể nhận cấu hình từ tệp, tham số dòng lệnh và biến môi trường. Sự linh hoạt này hữu ích cho máy chủ truyền thống, container và pipeline triển khai, nhưng cũng tạo lỗi khó thấy: một giá trị cũ ở nguồn ưu tiên cao có thể ghi đè file vừa sửa, hoặc một tùy chọn build được cấp nhầm lúc chạy.

Bài học thuộc chương **Dữ liệu và cấu hình**, giúp bạn:

- Chuyển đúng tên tùy chọn giữa file, CLI và biến môi trường.
- Xác định nguồn nào thắng khi cùng một tùy chọn xuất hiện nhiều nơi.
- Tách cấu hình build, runtime và cấu hình tài nguyên realm.
- Xử lý nội suy, quoting và secret mà không làm biến đổi hoặc lộ giá trị.
- Thiết kế bộ cấu hình có thể tái tạo, kiểm tra và rollback.

Ví dụ tập trung vận hành Keycloak như nền tảng danh tính tập trung cho nhiều ứng dụng. Nội dung áp dụng cho bảo mật chung, không đi vào framework của ứng dụng. Domain, đường dẫn và giá trị trong ví dụ là minh họa; lựa chọn tùy chọn phải đối chiếu release đang triển khai.

## 1. Trước hết xác định bạn đang cấu hình lớp nào

| Lớp | Ví dụ | Nơi quản lý điển hình |
|---|---|---|
| Hạ tầng/workload | CPU, bộ nhớ, volume, mạng, quyền truy cập secret | Nền tảng triển khai hoặc service manager |
| Keycloak server | Database, hostname, listener, proxy headers, logging | File cấu hình server, CLI, biến môi trường hoặc nguồn được hỗ trợ |
| Realm và tài nguyên danh tính | Client, user, role, group, flow, mapper, IdP | Admin Console/API, dữ liệu realm và quy trình quản lý tương ứng |
| Ứng dụng sử dụng Keycloak | Issuer tin cậy, client ID, redirect URI, audience | Cấu hình của chính ứng dụng |

Một biến môi trường tự đặt tên `KC_CLIENT_ID` không tự tạo client trong realm. Tương tự, đặt một trường của realm vào `keycloak.conf` không biến nó thành tùy chọn server.

Hệ thống triển khai có thể dùng biến để dựng JSON realm hoặc gọi Admin API, nhưng đó là một bước xử lý khác, phải được quản lý và kiểm chứng riêng.

## 2. Ba cách biểu diễn cùng một tùy chọn

### 2.1. Quy tắc thông thường

| Tùy chọn | File cấu hình | CLI | Biến môi trường |
|---|---|---|---|
| Host database | `db-url-host=db.internal.example.org` | `--db-url-host=db.internal.example.org` | `KC_DB_URL_HOST=db.internal.example.org` |
| Hostname công khai | `hostname=https://sso.example.org` | `--hostname=https://sso.example.org` | `KC_HOSTNAME=https://sso.example.org` |
| Bật listener HTTP | `http-enabled=false` | `--http-enabled=false` | `KC_HTTP_ENABLED=false` |
| Giới hạn pool database | `db-pool-max-size=25` | `--db-pool-max-size=25` | `KC_DB_POOL_MAX_SIZE=25` |

Với các tùy chọn chuẩn trong bảng, file dùng tên có gạch nối, CLI thêm `--`, còn biến môi trường dùng tiền tố `KC_`, chữ hoa và gạch dưới. Tùy chọn có cấu trúc đặc biệt cần xem cách ánh xạ được tài liệu chỉ định, không suy quy tắc nối tên cho mọi trường hợp.

Cú pháp và danh sách tùy chọn chính thức nằm trong [Configuring Keycloak](https://www.keycloak.org/server/configuration) và [All configuration](https://www.keycloak.org/server/all-config). Khi cần xác nhận trên artifact thực tế, xem trợ giúp của đúng bản đã cài.

### 2.2. Không trộn định dạng

Những ví dụ lỗi phổ biến:

```text
Trong keycloak.conf: KC_HTTP_ENABLED=false
Trong environment:  http-enabled=false
Trên CLI:           KC_HOSTNAME=https://sso.example.org
```

Tên biến môi trường không phải tên khóa của file. Một file mount vào container cũng không tự trở thành nguồn cấu hình chỉ vì tên nó chứa chữ `config`.

Các giá trị boolean, số hoặc danh sách cũng cần đúng cú pháp của nguồn ngoài. Trong một manifest YAML, biến môi trường thường được biểu diễn bằng chuỗi; điều đó khác file `.conf` của Keycloak. Tách cú pháp của nền tảng bao ngoài khỏi cú pháp mà tiến trình cuối cùng nhận.

## 3. Tệp cấu hình: phù hợp cho bộ giá trị có phiên bản

### 3.1. File mặc định và file riêng

Keycloak mặc định đọc `conf/keycloak.conf`. Có thể chỉ định file khác bằng tùy chọn toàn cục `--config-file`, ví dụ Bash:

```bash
bin/kc.sh --config-file=/etc/keycloak/keycloak-prod.conf start
```

Hoặc trên Windows, với bản phân phối có script tương ứng:

```powershell
.\bin\kc.bat --config-file='C:/Keycloak/conf/keycloak-prod.conf' start
```

File được chỉ định thay cho file cấu hình mặc định, không tự tạo một chuỗi merge nhiều file theo ý định của người vận hành. Nếu muốn overlay nhiều lớp, bộ dựng cấu hình của tổ chức phải thực hiện và kiểm tra bước đó rõ ràng. Hành vi `--config-file` được mô tả trong [hướng dẫn cấu hình Keycloak](https://www.keycloak.org/server/configuration).

Dùng đường dẫn tuyệt đối giúp giảm phụ thuộc vào thư mục làm việc của service hoặc container. Kiểm tra quyền đọc và bản mount thực tế; sửa một file trên máy host không chứng minh workload đang đọc đúng file đó.

### 3.2. Ví dụ file không chứa mật khẩu

```properties
# keycloak-prod.conf - phần cấu hình minh họa.
hostname=https://sso.example.org
http-enabled=false
https-certificate-file=/run/keycloak-tls/server-fullchain.pem
https-certificate-key-file=/run/keycloak-tls/server-key.pem

db=postgres
db-url-host=db.internal.example.org
db-url-port=5432
db-url-database=keycloak
db-username=keycloak_app

db-pool-min-size=5
db-pool-max-size=25
log-level=INFO
```

Đây chỉ là một phần cấu hình. Phải bổ sung TLS database, secret, proxy/network và các yêu cầu tương ứng nếu thiết kế cần. Mục đích ví dụ là cấu trúc file, không phải một cấu hình production hoàn chỉnh.

File nên chứa những giá trị được phép phiên bản hóa và các tham chiếu an toàn. Password, private key hoặc token thật cần được cấp qua cơ chế bí mật phù hợp. Bản thân file cũng cần bảo vệ tính toàn vẹn vì sửa endpoint, proxy hoặc nguồn tin cậy có thể ảnh hưởng an ninh.

### 3.3. Lợi ích và giới hạn

File dễ review, so sánh, gắn revision và tái tạo. Tuy nhiên, quá nhiều bản sao hoặc file tạm có thể gây sai lệch. Cần biết file nguồn được quản lý, file dựng ra và file workload đang đọc là gì.

Không đặt cùng một khóa nhiều lần trong file rồi dựa vào phỏng đoán về thứ tự đọc. Loại bỏ trùng lặp trong bước dựng/kiểm tra cấu hình và giữ mỗi tùy chọn một giá trị rõ ràng tại từng nguồn.

## 4. Tham số dòng lệnh: rõ ràng nhưng ưu tiên cao

### 4.1. Dùng cho thao tác có chủ đích

Ví dụ ghi đè một tùy chọn không nhạy cảm trong một lần thử có kiểm soát:

```bash
bin/kc.sh --config-file=/etc/keycloak/keycloak-test.conf start \
  --https-port=9443
```

Lệnh này không ghi lại giá trị vào file. Lần chạy sau chỉ dùng file sẽ có thể quay về giá trị khác. Với service manager hoặc container, cần kiểm tra cả phần arguments/command được lưu trong deployment.

CLI hữu ích cho công cụ vận hành, kiểm tra và những lựa chọn cần xuất hiện rõ trong lệnh. Nhưng nó cũng dễ trở thành nguồn ghi đè bị quên sau xử lý sự cố.

### 4.2. Không đặt secret thật vào tham số

Tham số lệnh có thể đi vào lịch sử shell, thông tin tiến trình, manifest, log CI hoặc công cụ giám sát. Dùng một biến shell trong tham số không bảo đảm bí mật: shell có thể mở rộng thành giá trị thật trước khi tạo tiến trình.

Không truyền trực tiếp password production trong ví dụ lệnh vận hành lưu vào ticket hoặc tài liệu. Nên dùng nguồn bí mật được hỗ trợ và chỉ ghi tên tham chiếu/version vào bằng chứng triển khai.

### 4.3. Tránh chuỗi lệnh dựng từ dữ liệu tùy ý

Nếu script ghép một chuỗi rồi đưa lại cho shell thực thi, ký tự trong dữ liệu có thể đổi ý nghĩa lệnh. Ưu tiên truyền danh sách đối số rõ ràng và dùng cơ chế quoting đúng shell.

Không dùng `eval` hoặc một shell thứ hai như cách chung để làm biến cấu hình “hoạt động”. Khi phải có wrapper, kiểm tra cả việc truyền tín hiệu kết thúc tiến trình và quyền truy cập các giá trị nó xử lý.

## 5. Biến môi trường: thuận tiện cho deployment và container

### 5.1. Ví dụ không nhạy cảm

Bash:

```bash
export KC_HOSTNAME='https://sso.staging.example.org'
export KC_DB_URL_HOST='db.staging.internal.example.org'
bin/kc.sh start
```

PowerShell:

```powershell
$env:KC_HOSTNAME = 'https://sso.staging.example.org'
$env:KC_DB_URL_HOST = 'db.staging.internal.example.org'
.\bin\kc.bat start
```

Những lệnh đặt biến trong phiên shell hiện tại và môi trường tiến trình con theo hành vi của shell; chúng không tự tạo cấu hình bền cho một service đang chạy ở nơi khác.

Trong container hoặc hệ thống điều phối, environment được cấp trong cấu hình workload. Sửa một file `.env` ở thư mục làm việc không đồng nghĩa tiến trình Keycloak tự đọc file đó. Công cụ bên ngoài phải thực sự nạp và truyền biến.

### 5.2. Biến môi trường cũng là dữ liệu nhạy cảm khi chứa secret

Environment không phải cơ chế mã hóa. Người có quyền điều khiển workload, xem runtime metadata hoặc dump có thể đọc dữ liệu. Cần hạn chế quyền đọc cấu hình, exec, debug và log.

Không in toàn bộ environment để chẩn đoán. Không đặt secret ở biến build rồi để nó đi vào image hoặc artifact. Cấp giá trị production lúc triển khai qua cơ chế được quản lý và đúng namespace môi trường.

### 5.3. Việc cập nhật không tự động là hot reload

Biến của tiến trình đã khởi chạy thường không thay chỉ vì nguồn deployment được sửa. File hoặc volume có thể được cập nhật bởi nền tảng, nhưng Keycloak có đọc lại giá trị đó hay không phụ thuộc tùy chọn và cơ chế được hỗ trợ.

Phần lớn thay đổi cấu hình server cần được áp dụng theo quy trình restart/rollout thích hợp; một số nhóm có cơ chế tải lại riêng. Không suy từ việc chứng thư có reload rằng mọi database option, password hoặc hostname đều được reload cùng cách.

## 6. Thứ tự ưu tiên và cách tìm giá trị có hiệu lực

### 6.1. Quy tắc cho cùng một tùy chọn

Trong ba nguồn của bài học, thứ tự thông thường là:

```text
CLI > biến môi trường > file cấu hình
```

Keycloak còn có nguồn cho cấu hình nhạy cảm được sản phẩm hỗ trợ; bài này không đi sâu cơ chế riêng đó. Khi dùng thêm nguồn, đối chiếu đầy đủ thứ tự trong [tài liệu cấu hình](https://www.keycloak.org/server/configuration), không tự suy nguồn bí mật luôn thắng mọi nguồn khác.

### 6.2. Ví dụ có ba giá trị

Giả sử file chứa:

```properties
db-url-host=db-from-file.internal.example.org
```

Environment có:

```text
KC_DB_URL_HOST=db-from-env.internal.example.org
```

Lệnh khởi chạy có:

```bash
bin/kc.sh start --db-url-host=db-from-cli.internal.example.org
```

Với cùng tùy chọn `db-url-host`, CLI là giá trị được chọn. Bỏ tham số CLI thì environment thắng file. Bỏ cả hai thì mới tới file, nếu không còn nguồn ghi đè khác.

| Nguồn đang có | Host theo ví dụ |
|---|---|
| File + environment + CLI | `db-from-cli.internal.example.org` |
| File + environment | `db-from-env.internal.example.org` |
| File | `db-from-file.internal.example.org` |

Sửa file mà không kiểm tra environment/arguments có thể không đổi hành vi gì. Một deployment có cùng image và cùng file vẫn khác môi trường khác nếu environment hoặc lệnh khởi chạy khác.

### 6.3. Ưu tiên không giải thích mọi xung đột

`db-url` và `db-url-host` là các tùy chọn khác nhau. URL đầy đủ có thể quyết định đích thay cho các thành phần host/port theo ngữ nghĩa tùy chọn; đây không đơn giản là cuộc so sánh nguồn của cùng một khóa.

Tương tự, một giá trị build đã được lưu trong artifact tối ưu không thể được thay tùy ý bằng CLI runtime chỉ dựa vào bảng ưu tiên trên. Phải xem cả vòng đời tùy chọn.

Không dùng giá trị rỗng như một cách chung để “gỡ override”. Empty, absent và một giá trị mặc định có thể được xử lý khác nhau theo tùy chọn/nguồn. Khi cần bỏ ghi đè, loại nó khỏi nguồn triển khai theo quy trình và kiểm tra lại kết quả.

## 7. Build-time và runtime là hai thời điểm khác nhau

### 7.1. Build chuẩn bị artifact, start mở server

Một số tùy chọn quyết định cách Keycloak được chuẩn bị. Những giá trị khác như endpoint/credential được cấp khi chạy. Tài liệu [All configuration](https://www.keycloak.org/server/all-config) đánh dấu nhóm build options; kiểm tra đúng phiên bản vì phân loại có thể thay đổi.

Ví dụ giai đoạn build cho artifact dùng PostgreSQL và bật khả năng health/metrics theo release hỗ trợ:

```bash
bin/kc.sh build --db=postgres --health-enabled=true --metrics-enabled=true
```

Giai đoạn chạy artifact đã được chuẩn bị:

```bash
bin/kc.sh --config-file=/etc/keycloak/keycloak-prod.conf start --optimized
```

Đây là minh họa hai giai đoạn, chưa bao gồm mọi điều kiện triển khai. Nếu tùy chọn build khác với artifact, cần build lại theo quy trình; không coi `--optimized` là lệnh tự áp dụng mọi thay đổi build.

### 7.2. Không đưa secret runtime vào build

Image có thể chứa lựa chọn engine và các thành phần cần thiết, nhưng không nên chứa password database production, khóa riêng môi trường hoặc credential IdP thật.

Một artifact có thể được quảng bá qua staging và production khi thiết kế cho phép, còn endpoint và secret được cấp riêng tại mỗi môi trường. Nếu tùy chọn build khác giữa hai nơi, phải có artifact tương ứng hoặc chuẩn hóa lại có chủ đích.

Hướng dẫn [Running Keycloak in a container](https://www.keycloak.org/server/containers) mô tả quy trình tạo image tối ưu. Khi triển khai thật, pin phiên bản/digest được quản lý thay vì để tag trôi.

### 7.3. Không thay đổi môi trường chạy bằng thao tác ngẫu nhiên trong container

Sửa file trong một container đang chạy có thể mất khi tái tạo và chỉ ảnh hưởng một node. Build lại tại runtime ngoài kế hoạch có thể kéo dài startup hoặc làm artifact giữa node khác nhau.

Đưa thay đổi vào nguồn được quản lý, dựng đúng artifact/cấu hình, rồi rollout có kiểm chứng. Một shell đã sửa thành công không phải bằng chứng cụm đã có cấu hình nhất quán.

## 8. Nội suy biến và bảo toàn giá trị

### 8.1. Nội suy trong file cấu hình

Ví dụ:

```properties
db-url-host=${APP_DB_HOST}
db-pool-max-size=${APP_DB_POOL_MAX:25}
```

Biểu thức thứ hai có fallback minh họa. `APP_DB_HOST` là biến do quy trình triển khai cấp; nó khác tên biến cấu hình chuẩn `KC_DB_URL_HOST` ở chỗ đang được file tham chiếu.

Fallback tiện cho giá trị có mặc định an toàn. Không dùng fallback password yếu, endpoint dev hoặc tắt TLS trong production khi một biến bắt buộc bị thiếu. Nên khiến bước kiểm tra triển khai thất bại rõ ràng nếu thiếu giá trị quan trọng.

### 8.2. Nhiều lớp có thể cùng nội suy

Một `${...}` có thể được Helm/template engine, shell, công cụ dựng file hoặc Keycloak xử lý ở những thời điểm khác nhau. Cần xác định lớp nào sở hữu từng biểu thức.

```text
Mẫu nguồn
    -> dựng cấu hình theo môi trường
    -> truyền qua shell/orchestrator
    -> Keycloak đọc nguồn
    -> tùy chọn được phân giải
```

Nếu muốn Keycloak nhận một biểu thức nguyên văn, các lớp trước phải giữ nguyên nó. Nếu muốn công cụ ngoài dựng giá trị, đừng để biểu thức chưa xử lý lọt vào một trường không hỗ trợ.

### 8.3. Ký tự đặc biệt trong secret

Password có `$`, `${...}`, nháy, gạch chéo hoặc xuống dòng có thể bị biến đổi nếu xử lý sai. Tài liệu Keycloak hiện hành mô tả tiền tố `KCRAW_` để giữ nguyên ký tự `$` trong biến môi trường, ví dụ `KCRAW_DB_PASSWORD`; chỉ dùng khi release đang chạy hỗ trợ cơ chế đó. Xem [Configuring Keycloak](https://www.keycloak.org/server/configuration).

Cơ chế giữ nguyên ở Keycloak không sửa một secret đã bị shell hoặc template biến đổi trước đó. Không giảm độ mạnh password chỉ để né lỗi quoting; hãy sửa đường truyền giá trị.

Với file secret, thống nhất encoding, quy tắc newline và cách cập nhật nguyên tử. Không tự trim khoảng trắng cho mọi bí mật. Kiểm thử bằng dữ liệu tổng hợp có ký tự đại diện, không in secret production để so từng ký tự.

### 8.4. Đường dẫn và danh sách

Dùng đường dẫn phù hợp môi trường chạy, không lấy đường host làm đường bên trong container nếu chưa mount đúng. Trên Windows có thể dùng slash xuôi ở những nguồn được hỗ trợ để giảm lỗi escaping, nhưng vẫn phải kiểm tra quy tắc của tùy chọn.

Tùy chọn danh sách có thể dùng dấu phẩy, khoảng trắng hoặc định dạng riêng. Không tự đưa một danh sách YAML vào một biến mà không biết chuỗi cuối cùng tiến trình nhận là gì. Tra mục `Type or Values` và ví dụ của đúng tùy chọn.

## 9. Cấu hình server khác dữ liệu realm

### 9.1. Không coi environment là nguồn duy nhất của toàn hệ thống

Client, role, flow, mapper, người dùng và nhiều cấu hình realm được lưu trong dữ liệu Keycloak. Thay `keycloak.conf` không tự xóa những thay đổi quản trị đã lưu ở database.

Nếu cần quản lý realm bằng quy trình khai báo, phải có cách tạo/cập nhật tài nguyên phù hợp, kiểm soát quyền, so sánh trạng thái và xử lý drift. Đó là lớp quản lý riêng với nguồn cấu hình server.

### 9.2. Startup import không phải đồng bộ liên tục

Keycloak có khả năng import realm lúc startup. Theo hướng dẫn hiện hành, realm đã tồn tại được bỏ qua trong cơ chế startup import tương ứng. Không coi sửa JSON rồi restart là cách mặc định để cập nhật mọi realm đang tồn tại. Xem [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Các lệnh import/export độc lập có yêu cầu nhất quán và ảnh hưởng riêng. Không dùng chúng tùy tiện để ghi đè một realm đang hoạt động chỉ để đồng bộ một field.

### 9.3. Phân biệt ba kiểu tham chiếu

| Biểu thức/cơ chế | Ý nghĩa cần xác định |
|---|---|
| `${ENV_VAR}` trong cấu hình server | Tham chiếu biến môi trường theo cơ chế cấu hình server |
| `${vault.<key>}` tại field realm hỗ trợ | Yêu cầu Vault resolver của Keycloak lấy secret |
| Placeholder của công cụ triển khai | Được xử lý bởi công cụ đó trước khi Keycloak đọc |

Không thay thế ba cơ chế cho nhau. Một trường không hỗ trợ Vault không tự tải secret chỉ vì chuỗi trông giống `${vault...}`. Một file JSON realm cũng không tự trở thành file server config.

## 10. Chọn nguồn nào trong thực tế?

| Nhu cầu | Cách tổ chức thường phù hợp | Điểm cần kiểm soát |
|---|---|---|
| Bộ cấu hình chuẩn cần review | File được phiên bản hóa | Tránh secret thật và trùng khóa |
| Giá trị phụ thuộc deployment | Environment hoặc file được dựng riêng | Đúng namespace, revision và đường mount |
| Thao tác tạm thời có chủ đích | CLI không chứa secret | Ghi lại override và gỡ khi hết mục đích |
| Secret runtime | Nguồn bí mật được nền tảng/phiên bản hỗ trợ | Quyền đọc, bảo toàn giá trị và cơ chế áp dụng |
| Lựa chọn build | Pipeline tạo artifact | Pin phiên bản và tách secret runtime |
| Tài nguyên realm | Quy trình Admin API/Console hoặc công cụ khai báo phù hợp | Không nhầm với tham số server |

Có thể kết hợp file và environment, nhưng nên có quy tắc rõ cho mỗi loại giá trị. Nếu hostname được quyết định bởi file, đừng đồng thời để một biến cũ và một tham số emergency cùng sở hữu nó mà không ai biết nguồn nào là chuẩn.

Một bảng quyền sở hữu cấu hình có thể ghi:

```text
Tùy chọn: hostname
Nguồn chuẩn: cấu hình môi trường đã được review
Nguồn cấp vào tiến trình: KC_HOSTNAME
CLI override: chỉ trong thay đổi có thời hạn
Build hay runtime: theo release đang dùng
Chủ sở hữu: nhóm nền tảng danh tính
Cách kiểm chứng: metadata issuer và URL giao thức
```

## 11. Kiểm chứng cấu hình có hiệu lực

### 11.1. Kiểm tra trước khi start

Các lệnh trợ giúp không chứa secret:

```bash
bin/kc.sh start --help
bin/kc.sh build --help
```

Chúng giúp xác nhận tên tùy chọn và phạm vi của artifact đang dùng. Một tài liệu của release khác không thay thế kiểm tra tương thích trên bản được triển khai.

Bước kiểm tra cấu hình nên phát hiện:

- Tùy chọn không có trong phiên bản hoặc không áp dụng ở giai đoạn đó.
- Nguồn trùng và ghi đè ngoài ý định.
- Biến bắt buộc thiếu hoặc có giá trị rỗng không hợp lệ.
- Endpoint sai môi trường, TLS bị tắt hoặc trust material không tồn tại.
- Secret nằm trong artifact, tham số hoặc dữ liệu log được lưu.

Không giả định một biến lạ luôn làm startup thất bại rõ ràng. Phải kiểm tra hành vi thật của phiên bản và công cụ bên ngoài.

### 11.2. Đọc giá trị an toàn và thử hành vi

Nếu dùng lệnh hiển thị cấu hình hoặc công cụ chẩn đoán, xem trước khả năng che dữ liệu; không xuất toàn bộ đầu ra vào ticket công khai. Có thể ghi tập giá trị không nhạy cảm đã cho phép cùng nguồn, artifact revision và secret version ID.

Sau start/rollout, thử điều được cấu hình:

| Cấu hình | Bằng chứng hành vi |
|---|---|
| Hostname | Issuer/endpoint công bố và redirect đúng |
| TLS listener | Chứng thư, hostname, giao thức và đường truy cập đúng |
| Proxy headers | Scheme/IP/host từ nguồn được tin, header giả không vượt chính sách |
| Database | Kết nối mới tới đúng endpoint, TLS và quyền đúng |
| Pool/queue | Quan sát giới hạn và hành vi dưới tải có kiểm soát |
| Logging | Mức log đúng, không lộ secret |
| Secret | Node mới/kết nối mới dùng version hiện hành |

Process đang chạy không chứng minh một tùy chọn đã có hiệu lực. Một kết nối pool cũ hoặc một phiên SSO có thể che cấu hình mới đang sai.

### 11.3. Kiểm tra nhiều node và thời điểm cập nhật

Đối chiếu artifact, file revision, environment và arguments trên các nhóm node. Rolling update có thể tạm tạo hai bộ cấu hình; phải biết thay đổi nào cho phép trạng thái đó và khi nào kết thúc chuyển tiếp.

Nếu có yêu cầu restart, cập nhật file mà chưa rollout không được đánh dấu hoàn thành. Nếu có reload riêng, phải quan sát giá trị/hành vi mới bằng một kết nối hoặc thao tác thích hợp.

## 12. Rollback và kiểm soát drift

Một rollback đầy đủ có thể cần:

```text
Artifact tương thích
+ file cấu hình đúng revision
+ environment và arguments đúng
+ secret version còn hợp lệ
+ dữ liệu/schema tương thích
```

Quay lại file cũ không có tác dụng nếu CLI vẫn ghi đè. Quay lại image cũ có thể không an toàn nếu schema đã được nâng. Quay lại tham chiếu secret cũ có thể làm kết nối lỗi vì giá trị đã bị nguồn thu hồi.

Theo dõi những override tạm thời, ai đặt, mục đích và hạn gỡ. Sau sự cố, chuyển thay đổi hợp lệ về nguồn được quản lý và loại bỏ phần tạm. Không để một lệnh sửa nhanh trở thành cấu hình production không có lịch sử.

Bảo vệ quyền sửa file, deployment arguments và environment như quyền sửa cấu hình an ninh. Người đổi được endpoint hoặc nguồn tin cậy có thể gây tác động lớn dù không đọc trực tiếp password.

## 13. Bài tập áp dụng

Một nhóm có file cấu hình ghi `db-url-host=db-new.internal.example.org`. Họ mount file vào container và restart một node, nhưng Keycloak vẫn kết nối database cũ. Deployment còn:

- Environment `KC_DB_URL_HOST=db-old.internal.example.org`.
- Một tham số CLI `--db-url-host=db-emergency.internal.example.org` từ lần xử lý sự cố.
- Image tối ưu được build với engine khác engine nhóm dự định sử dụng.
- File JSON realm vừa sửa, nhưng realm đã tồn tại từ trước.

**Yêu cầu:** giải thích từng lớp gây nhầm và cách sửa có kiểm chứng.

**Hướng phân tích:**

1. Với cùng `db-url-host`, CLI emergency thắng environment và file. Cần xác định nguồn chuẩn, gỡ override hết hạn và sửa deployment được quản lý.
2. Sau khi bỏ CLI, environment cũ vẫn thắng file. Chỉ sửa file không đủ; cần loại hoặc cập nhật environment theo quy tắc đã chọn.
3. Engine là lựa chọn có liên quan build của artifact. Cần image đúng cấu hình và kiểm tra tùy chọn theo phiên bản, không chỉ thêm một tham số runtime.
4. Mount phải trỏ đúng file mà server đọc; kiểm tra custom `--config-file` và đường bên trong container.
5. Startup import của realm hiện hữu không phải cơ chế cập nhật liên tục. Cần một quy trình quản lý tài nguyên phù hợp, không dùng restart như lệnh đồng bộ tùy ý.
6. Kiểm tra nhiều node, kết nối database mới, issuer/luồng đăng nhập và revision trước khi đóng thay đổi.

Mẫu bản ghi triển khai có thể gồm:

```text
Keycloak version và artifact digest:
Danh sách build options:
File cấu hình và revision:
Environment theo allowlist không chứa secret:
CLI arguments không chứa secret:
Secret references/version IDs:
Nguồn chuẩn và override được phép:
Thay đổi cần restart/reload:
Tài nguyên realm do quy trình nào quản lý:
Bằng chứng cấu hình có hiệu lực trên các node:
Phương án rollback và các phụ thuộc dữ liệu:
```

Cấu hình dễ vận hành là cấu hình mà người khác có thể xác định **giá trị đến từ đâu**, **áp dụng lúc nào**, **đang có hiệu lực ở node nào** và **làm sao tái tạo nó**. Tệp, CLI và biến môi trường đều hữu ích khi có quyền sở hữu rõ, bí mật được tách đúng và hành vi sau triển khai được kiểm chứng.