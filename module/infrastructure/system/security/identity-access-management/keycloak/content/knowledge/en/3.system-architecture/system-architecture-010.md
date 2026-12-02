# Nguồn cấu hình và thứ tự ưu tiên cần kiểm tra

Một máy chủ Keycloak có thể khởi động thành công nhưng vẫn dùng sai cơ sở dữ liệu, công bố sai địa chỉ đăng nhập hoặc áp dụng khác nhau giữa các node. Khi đó, câu hỏi cần trả lời không chỉ là “đã đặt cấu hình ở đâu”, mà là “tiến trình đang chạy đã nhận giá trị nào, từ nguồn nào, ở giai đoạn nào”.

Trong kiến trúc quản lý danh tính tập trung, cấu hình tác động trực tiếp đến biên tin cậy: nơi lưu người dùng, địa chỉ issuer OIDC, đường đi qua proxy, kết nối nhà cung cấp danh tính và chính sách của từng realm. Bài này xây dựng cách truy vết những quyết định đó ở cấp hệ thống, áp dụng cho ứng dụng dùng OIDC hoặc SAML ở bất kỳ nền tảng nào.

Sau bài học, người học có thể phân biệt cấu hình máy chủ với dữ liệu realm, xác định nguồn thắng khi cùng một tùy chọn xuất hiện nhiều nơi và lập bằng chứng kiểm tra cấu hình cho một cụm Keycloak.

## 1. Xác định lớp cấu hình trước khi tìm thứ tự ưu tiên

Không phải mọi thiết lập nhìn thấy trong Keycloak đều tham gia một chuỗi ghi đè duy nhất.

| Lớp cần điều tra | Ví dụ | Nơi cần kiểm tra trước |
|---|---|---|
| Máy chủ | Kết nối database, listener, hostname, proxy, cache | Lệnh khởi động, môi trường tiến trình, file cấu hình và image |
| Realm và client | Authentication flow, MFA, thời hạn phiên, redirect URI, mapper, role, group | Admin Console hoặc Admin REST API của đúng realm |
| Liên kết danh tính | Cấu hình identity provider, kết nối thư mục người dùng | Cấu hình realm, hệ thống bên ngoài và kết quả kết nối |
| Hạ tầng bao quanh | TLS ở ingress, DNS, route, firewall, cân bằng tải | Cấu hình và trạng thái thực tế của thành phần tương ứng |
| Quy trình triển khai | Image, tham chiếu secret, tham số khởi động, số replica | Manifest đã render, workload và container thực tế |

Bảng này là cách phân loại phục vụ điều tra. Chẳng hạn, `KC_HOSTNAME` là đầu vào máy chủ; redirect URI của client là dữ liệu quản trị. Hai giá trị không “đè nhau” theo quy tắc môi trường thắng file, dù phối hợp sai giữa chúng có thể làm cùng một lần đăng nhập thất bại.

Realm import là một thao tác đưa dữ liệu vào database. Với import lúc startup, Keycloak bỏ qua realm đã tồn tại; sửa JSON rồi khởi động lại không mặc nhiên cập nhật realm đó. Vì vậy, cần đọc trạng thái realm hiện có thay vì xem JSON là bằng chứng cuối cùng. Xem [hướng dẫn import/export chính thức](https://www.keycloak.org/server/importExport).

Trong hệ thống nhiều tenant, luôn ghi rõ tên realm và client khi thu thập bằng chứng. Quan sát client ở realm `tenant-a` không chứng minh được cấu hình của client cùng tên ở `tenant-b`.

## 2. Thứ tự ưu tiên của nguồn cấu hình máy chủ

Với cùng một tùy chọn máy chủ, Keycloak công bố thứ tự từ cao xuống thấp:

| Ưu tiên | Nguồn | Biểu diễn cùng tùy chọn `db-url-host` |
|---:|---|---|
| 1 | Tham số dòng lệnh | `--db-url-host=db-cli.internal` |
| 2 | Biến môi trường | `KC_DB_URL_HOST=db-env.internal` |
| 3 | File cấu hình được chọn | `db-url-host=db-file.internal` |
| 4 | KeyStore làm nguồn cấu hình nhạy cảm | Khóa có dạng `kc.<tên-tùy-chọn>` |

Nguồn xuất hiện trước thắng. Nếu không có giá trị từ các nguồn trên, xem giá trị mặc định của tùy chọn. Mặc định có thể phụ thuộc chế độ và tính năng đang dùng. Đây là quy tắc cho **cùng một khóa**, không phải quy tắc giải thích mọi quan hệ giữa các tùy chọn. Tham khảo [các nguồn cấu hình Keycloak](https://www.keycloak.org/server/configuration).

Có thể mô hình hóa việc điều tra thành hai câu hỏi liên tiếp:

```mermaid
flowchart TD
    A[Hành vi quan sát được] --> B{Đã xác định đúng lớp cấu hình?}
    B -->|Máy chủ| C[Liệt kê mọi nơi khai báo cùng khóa]
    B -->|Realm hoặc client| D[Đọc trạng thái của đúng realm và client]
    B -->|Proxy hoặc hạ tầng| E[Đọc trạng thái thành phần bên ngoài]
    C --> F[Xác định nguồn thắng]
    F --> G[Kiểm tra giai đoạn build hoặc runtime]
    G --> H[Kiểm tra quan hệ với tùy chọn khác]
    D --> I[Đối chiếu với hành vi đăng nhập]
    E --> I
    H --> I
```

Một lỗi suy luận thường gặp là thấy giá trị đúng trong Git rồi kết luận môi trường đã đúng. Git thể hiện ý định. Tiến trình thực tế có thể nhận thêm tham số từ pipeline, wrapper hoặc một lần sửa khẩn cấp chưa được hoàn nguyên.

## 3. File nào thực sự được đọc?

File mặc định là `conf/keycloak.conf`. Tham số toàn cục `--config-file` chọn một file khác **thay cho** file mặc định. Ví dụ:

```bash
bin/kc.sh --config-file=/etc/keycloak/production.conf start
```

Trên Windows, dùng `bin\kc.bat` tương ứng. File cấu hình cũng hỗ trợ tham chiếu môi trường, chẳng hạn `db-url-host=${IAM_DB_HOST}` hoặc fallback `${IAM_DB_HOST:db-default.internal}`. Cú pháp và hành vi chọn file được mô tả trong [hướng dẫn cấu hình](https://www.keycloak.org/server/configuration).

Từ đó cần phân biệt hai dạng phụ thuộc:

```properties
# Trong file cấu hình được chọn
hostname=https://sso.example.com
db-url-host=${IAM_DB_HOST}
```

- `IAM_DB_HOST` cung cấp dữ liệu cho biểu thức trong file; đây là tên biến do đội vận hành tự chọn.
- `KC_DB_URL_HOST` là tên biến cấu hình Keycloak trực tiếp. Nếu tồn tại, nó cạnh tranh với khóa `db-url-host` trong file theo thứ tự ưu tiên.

Ví dụ, một đội giữ `IAM_DB_HOST=db-new.internal` nhưng quên xóa `KC_DB_URL_HOST=db-old.internal`. Việc kiểm tra mỗi `IAM_DB_HOST` sẽ tạo cảm giác đã sửa đúng. Bảng truy vết cần liệt kê cả tên biến tham chiếu và tên biến cấu hình trực tiếp để tránh bỏ sót đường đi này.

Không mặc định dùng fallback cho thông tin có thể đưa hệ thống sang môi trường khác. Nếu thiếu cấu hình database sản xuất, một lỗi triển khai rõ ràng thường dễ phát hiện hơn việc âm thầm kết nối một database thử nghiệm hợp lệ.

Với container, kiểm tra đường dẫn **bên trong container**. Một file được mount vào `/etc/keycloak/production.conf` không trở thành file mặc định chỉ vì tên chứa chữ `keycloak`; lệnh khởi động phải chọn đúng file đó hoặc mount đúng vị trí được sử dụng.

## 4. Thứ tự ưu tiên không thay thế việc phân biệt build và runtime

Image được tối ưu có hai thời điểm cần ghi nhận: khi build và khi start. Ví dụ `db` chọn loại database, còn địa chỉ, tài khoản và mật khẩu kết nối là các đầu vào cần quản lý khi triển khai. Quy trình container chính thức khuyến nghị build trước rồi chạy với `start --optimized` để tránh thực hiện công việc build trong startup. Xem [chạy Keycloak trong container](https://www.keycloak.org/server/containers).

Ví dụ sau minh họa hai giai đoạn, không phải cấu hình production đầy đủ:

```bash
# Giai đoạn tạo bản phân phối được tối ưu
bin/kc.sh build --db=postgres

# Giai đoạn chạy: file và môi trường cung cấp các thiết lập triển khai
bin/kc.sh --config-file=/etc/keycloak/production.conf start --optimized
```

Trong hồ sơ cấu hình, không gộp “đã build với PostgreSQL” và “đang kết nối database X” thành một thông tin. Một image có thể hỗ trợ đúng loại database nhưng kết nối nhầm database do địa chỉ runtime.

Nếu thay đổi tùy chọn thuộc build, cần tạo lại image theo quy trình tương ứng; đẩy một biến mới vào container không đủ để chứng minh bản tối ưu đã thay đổi. Tài liệu cấu hình nêu rằng khi chạy `--optimized`, giá trị build khác với giá trị đã lưu gây lỗi; giá trị trùng được bỏ qua. Các giá trị build được lưu dạng văn bản, vì vậy không dùng chúng để chứa bí mật. Xem [phần tối ưu startup](https://www.keycloak.org/server/configuration).

Một bộ bằng chứng nên có:

| Bằng chứng | Câu hỏi được giải đáp |
|---|---|
| Phiên bản Keycloak và image digest | Chính xác mã và bản phân phối nào đang chạy? |
| Các tùy chọn dùng khi build | Image được tối ưu cho điều kiện nào? |
| File cấu hình cùng checksum hoặc mã phiên bản | Node nhận bản cấu hình nào? |
| Tham số khởi động cuối cùng | Có override ngoài ý muốn không? |
| Tên và phiên bản secret được tham chiếu | Node có nhận đợt xoay secret mong muốn không? |

Chỉ lưu mã phiên bản hoặc dấu nhận diện phù hợp cho secret; không đưa giá trị secret vào hồ sơ chẩn đoán.

## 5. Hai kiểu xung đột cần xử lý khác nhau

### 5.1. Cùng khóa xuất hiện ở nhiều nguồn

Giả sử môi trường thử nghiệm có:

```properties
# /etc/keycloak/lab.conf
db-url-host=db-file.internal
```

```bash
export KC_DB_URL_HOST=db-env.internal
bin/kc.sh --config-file=/etc/keycloak/lab.conf start \
  --db-url-host=db-cli.internal
```

Đây là tình huống có chủ ý để luyện truy vết. Giả sử không có `db-url` đầy đủ và những điều kiện khác đã cấu hình hợp lệ, kết quả mong đợi của bài tập là:

| Điều kiện | Host được chọn theo quy tắc nguồn |
|---|---|
| Có cả ba khai báo | `db-cli.internal` |
| Bỏ tham số `--db-url-host` | `db-env.internal` |
| Bỏ cả tham số và biến môi trường | `db-file.internal` |

Khi vận hành, không nên cố tình duy trì ba nguồn cho cùng khóa. Chọn một nơi làm nguồn quản lý chính; nếu cần override ngắn hạn, ghi người phụ trách và điều kiện gỡ bỏ. Điều này giúp lần triển khai tiếp theo có thể dự đoán được.

### 5.2. Các khóa khác nhau có quan hệ ngữ nghĩa

Giả sử file có:

```properties
db-url=jdbc:postgresql://db-old.internal:5432/identity
```

Trong khi môi trường có:

```bash
export KC_DB_URL_HOST=db-new.internal
```

Ở đây không có cuộc cạnh tranh giữa hai nguồn của cùng một khóa: `db-url` và `db-url-host` là hai khóa khác nhau. Theo mô tả tùy chọn, khi `db-url` được đặt thì `db-url-host` bị bỏ qua. Vì vậy host mới không làm thay đổi host đã nằm trong URL đầy đủ. Các tùy chọn thành phần URL liên quan cũng cần được kiểm tra theo mô tả từng khóa trong [danh mục cấu hình](https://www.keycloak.org/server/all-config).

Cách sửa hợp lý là chọn một cách biểu diễn địa chỉ kết nối và dọn cách còn lại theo thiết kế triển khai. Sau thay đổi, xác minh đích kết nối thực tế; không chỉ kiểm tra tên biến đã có trong container.

## 6. Không nhầm lớp triển khai với nguồn cấu hình Keycloak

Một pipeline, Docker Compose, Helm hoặc Kubernetes có thể xử lý giá trị trước khi Keycloak nhận chúng. Đây là hai chuỗi cần điều tra riêng:

```text
Git / pipeline / template / Secret / ConfigMap
                 ↓ render và triển khai
args + environment + mounted files của container
                 ↓ Keycloak đọc và phân giải
cấu hình máy chủ được sử dụng
```

Ví dụ, một giá trị trong Helm values chỉ có tác dụng nếu template thật sự đưa nó vào args, environment hoặc file được đọc. Quy tắc “CLI cao hơn môi trường” không giải thích được vì sao template đã bỏ mất một giá trị trước khi container hình thành.

Với Keycloak Operator, ưu tiên các trường chuyên biệt của Custom Resource; `additionalOptions` cung cấp các tùy chọn không có trường riêng. Tài liệu Operator cũng yêu cầu không dùng `spec.env` cho tùy chọn đã có trường chuyên biệt hoặc có thể khai báo qua `additionalOptions`, vì logic của Operator không tra cứu cấu hình qua `spec.env`. Xem [cấu hình nâng cao của Operator](https://www.keycloak.org/operator/advanced-configuration).

Nếu Operator quản lý workload, hãy sửa nguồn khai báo mà Operator quản lý. Việc sửa trực tiếp container do nó tạo ra có thể bị lần reconcile tiếp theo thay thế. Khi cần tìm nguồn của giá trị, lần ngược từ container đến workload rồi đến Custom Resource và bản cấu hình triển khai tương ứng.

## 7. Đọc cấu hình đã phân giải mà không kết luận quá mức

Lệnh `show-config` giúp xem cấu hình và nguồn nạp giá trị. Đây là công cụ hỗ trợ kiểm tra được nêu trong [hướng dẫn xử lý cấu hình của Red Hat build of Keycloak](https://docs.redhat.com/en/documentation/red_hat_build_of_keycloak/26.2/pdf/migration_guide/Red_Hat_build_of_Keycloak-26.2-Migration_Guide-en-US.pdf).

```bash
bin/kc.sh --version
bin/kc.sh start --help
bin/kc.sh build --help
bin/kc.sh --config-file=/etc/keycloak/production.conf show-config
```

Các lệnh trên là ví dụ kiểm tra bản phân phối; chúng không tự chứng minh tiến trình production đã khởi động với cùng đầu vào. `show-config` là một lần gọi lệnh riêng. Khi chạy trong một shell mới, nó có thể không có môi trường của service, không có cùng file mount hoặc không nhận các tham số đã truyền cho lệnh `start` của tiến trình đang chạy.

Vì vậy, ghép ba loại bằng chứng:

1. **Đầu vào thực tế:** image, args, môi trường và file nhìn thấy bởi đúng container hoặc service.
2. **Kết quả phân giải:** giá trị và nguồn mà công cụ cấu hình cho biết trong bối cảnh kiểm tra tương đương.
3. **Hành vi thực tế:** kết nối database, URL công bố và một luồng đăng nhập đại diện.

Giới hạn hiển thị ở các khóa cần điều tra. Không xuất toàn bộ môi trường, command line hoặc file cấu hình vào ticket công khai; những nơi đó có thể chứa mật khẩu và token. Không dựa hoàn toàn vào việc một công cụ có che mật khẩu hay không, vì tên khóa tự đặt hoặc dữ liệu nhạy cảm nằm trong URL có thể không được nhận diện.

## 8. Kiểm tra hostname và proxy bằng kết quả từ bên ngoài

Hostname xác định các URL Keycloak công bố, bao gồm dữ liệu discovery và liên kết gửi cho người dùng. Đặt URL đầy đủ giúp cố định scheme, host và port công khai. Tùy chọn hostname không tự cấu hình listener hoặc TLS của proxy. Xem [cấu hình hostname](https://www.keycloak.org/server/hostname).

Ví dụ mô hình mong muốn:

```text
Trình duyệt → https://sso.example.com → reverse proxy → Keycloak nội bộ
```

Một bài kiểm tra đọc có thể dùng endpoint discovery của realm đã chọn:

```bash
curl --fail --silent --show-error \
  https://sso.example.com/realms/learning/.well-known/openid-configuration
```

Đối chiếu `issuer`, `authorization_endpoint` và `token_endpoint` với thiết kế truy cập thực tế. Nếu `issuer` sai, tìm từ kết quả công bố ngược về hostname, nguồn override và đường đi qua proxy. Nếu issuer đúng mà redirect URI của ứng dụng bị từ chối, kiểm tra client của đúng realm thay vì tiếp tục sửa hostname theo phỏng đoán.

Khi dùng `proxy-headers`, proxy phải đặt hoặc ghi đè đúng các header được tin cậy; không để client tự cung cấp giá trị tùy ý rồi chuyển nguyên đến Keycloak. Cấu hình network và giới hạn nguồn proxy phải đi cùng mô hình triển khai. Xem [hướng dẫn reverse proxy](https://www.keycloak.org/server/reverseproxy).

Kiểm tra discovery chỉ xác nhận một phần bề mặt OIDC. Nó không chứng minh mọi chính sách MFA, mapper, role hay cấu hình SAML đều đúng. Chọn thêm luồng kiểm tra phù hợp với phạm vi thay đổi.

## 9. Cụm nhiều node: cùng ý định, cùng kết quả

Một lỗi cấu hình có thể chỉ xuất hiện ở một phần số lần đăng nhập nếu các node không đồng nhất. Khi đó, kiểm tra một pod khỏe không đủ để kết luận cả cụm khỏe.

Lập bảng so sánh theo từng node:

| Thuộc tính | Node A | Node B | Điều cần xác nhận |
|---|---|---|---|
| Image digest | Giá trị quan sát | Giá trị quan sát | Cùng đợt phát hành hoặc có lý do chuyển tiếp rõ ràng |
| File cấu hình | Mã phiên bản | Mã phiên bản | Cùng thiết kế máy chủ |
| Database đích | Định danh không chứa secret | Định danh không chứa secret | Không vô tình tách dữ liệu danh tính |
| Hostname công bố | URL quan sát | URL quan sát | Phù hợp URL công khai dự kiến |
| Secret tham chiếu | Tên/phiên bản | Tên/phiên bản | Đã nhận thay đổi theo kế hoạch |
| Thời điểm khởi động | Thời điểm | Thời điểm | Biết node nào chưa được thay thế |

Không yêu cầu mọi khóa đều giống hệt nhau: tên node hoặc địa chỉ bind có thể khác theo thiết kế. Điều cần đồng nhất là các quyết định dùng chung của hệ thống, đồng thời mô tả rõ những khác biệt được phép.

Việc thay đổi dữ liệu secret hoặc file ở nguồn triển khai cũng chưa đủ để chứng minh mọi tiến trình đã dùng giá trị mới. Cần biết cơ chế nhận thay đổi của từng thành phần và xác nhận sau rollout. Không mặc định mọi tùy chọn máy chủ đều hỗ trợ nạp lại động.

## 10. Quy trình điều tra có thể lặp lại

Khi “sửa cấu hình nhưng không có tác dụng”, thực hiện theo thứ tự sau:

1. **Mô tả điều sai bằng bằng chứng.** Ví dụ issuer đang là URL cũ, kết nối database bị từ chối hoặc chỉ một node sinh lỗi; tránh mô tả chung là “Keycloak không nhận cấu hình”.
2. **Chọn đúng đối tượng.** Xác định môi trường, phiên bản, image, node, realm và client liên quan.
3. **Phân loại lớp cấu hình.** Phân biệt tùy chọn máy chủ, dữ liệu realm và hạ tầng bên ngoài.
4. **Thu thập nguồn đầu vào.** Kiểm tra args trước, rồi môi trường, file được chọn và nguồn secret thích hợp; với image tối ưu, ghi thêm thông tin build.
5. **Giải quyết cùng khóa rồi đến khác khóa.** Áp dụng thứ tự ưu tiên, sau đó xem quan hệ như `db-url` với `db-url-host`.
6. **Thay đổi nguồn quản lý chính.** Render lại và triển khai theo quy trình, tránh giữ nhiều override khó nhận biết.
7. **Xác minh trên mọi node bị ảnh hưởng.** Ghép kiểm tra cấu hình với hành vi đại diện; ghi lại kết quả và phương án quay về cấu hình trước.

Một biên bản ngắn có thể dùng mẫu:

```text
Hiện tượng: issuer công bố URL cũ
Đối tượng: production / realm learning / node B
Mong đợi: https://sso.example.com/realms/learning
Khóa cần điều tra: hostname
Nguồn thắng: args khởi động do template triển khai tạo
Nguồn đã sửa nhưng chưa thắng: file cấu hình mount vào container
Thay đổi: sửa template, bỏ override cũ, triển khai lại
Xác minh: nguồn phân giải và discovery khớp trên các node
Bí mật: không đưa giá trị vào biên bản
```

Giá trị của biên bản là nối được triệu chứng, nguyên nhân và bằng chứng sau sửa. Chỉ ghi “đã restart thành công” chưa trả lời được vì sao lần triển khai tiếp theo sẽ giữ hành vi mong muốn.

## 11. Bài tập tự kiểm tra

### Tình huống

Một cụm có hai node. Đội vận hành muốn chuyển địa chỉ đăng nhập sang `https://login.example.com` và cập nhật chính sách MFA cho realm `employees`.

- Cả hai node mount file có `hostname=https://login.example.com`.
- Node A không có tham số hostname; node B vẫn chạy với `--hostname=https://old-login.example.com`.
- JSON realm đã được sửa để yêu cầu MFA, nhưng realm `employees` đã tồn tại trước khi bật import lúc startup.
- Kiểm tra file trên cả hai node đều thấy nội dung mới.

Hãy xác định hai lý do việc chỉ kiểm tra file chưa đủ và nêu bằng chứng cần thu thập.

### Gợi ý giải thích

Thứ nhất, node B vẫn có tham số hostname với ưu tiên cao hơn file. Cần ghi args thực tế của từng node và kiểm tra URL công bố qua đường truy cập đã thiết kế. Nếu chỉ gọi load balancer một lần, kết quả có thể chưa đại diện cho cả cụm.

Thứ hai, JSON mới không chứng minh realm đang tồn tại đã được cập nhật. Cần đọc authentication flow và cấu hình áp dụng của realm `employees`, rồi thực hiện một luồng đăng nhập với tài khoản kiểm thử phù hợp. Thay đổi dữ liệu realm nên đi qua công cụ quản trị được kiểm soát, có kế hoạch kiểm tra và quay lui.

Hai lỗi này thuộc hai lớp khác nhau. Sửa override hostname giải quyết URL công bố; cập nhật realm giải quyết chính sách MFA. Giữ tách bạch nguyên nhân giúp tránh sửa một cấu hình đúng để che một lỗi ở lớp khác.