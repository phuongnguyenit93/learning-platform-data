# Phân biệt cấu hình lúc xây dựng với cấu hình lúc chạy

## 1. Vì sao phải phân biệt thời điểm áp dụng cấu hình?

Khi triển khai Keycloak, việc một giá trị được cung cấp bằng biến môi trường không có nghĩa giá trị đó luôn được quyết định tại thời điểm container khởi động. Một số lựa chọn được dùng để chuẩn bị bản phân phối tối ưu trong bước xây dựng; những lựa chọn khác được đọc khi tiến trình chạy; cấu hình realm, client và người dùng lại chủ yếu nằm trong cơ sở dữ liệu.

Không phân biệt các lớp này dễ dẫn đến những lỗi khó hiểu:

- Đã đổi một biến môi trường nhưng chức năng mong muốn không thay đổi.
- Mỗi lần khởi động đều chuẩn bị lại bản phân phối, làm thời gian phục hồi khó dự đoán.
- Bí mật của môi trường vận hành bị ghi vào image hoặc log build.
- Nhóm triển khai dựng lại image chỉ để sửa redirect URI của một client.
- Một image được dùng ở nhiều môi trường nhưng lại mang sẵn hostname hoặc tài khoản cơ sở dữ liệu của một môi trường cụ thể.

Mục tiêu của bài học là xác định **giá trị nào được quyết định ở giai đoạn nào, nằm ở đâu và cần thao tác gì để thay đổi có hiệu lực**. Cách nhìn này áp dụng cho vận hành Keycloak nói chung, không phụ thuộc ngôn ngữ của ứng dụng sử dụng nó.

## 2. Bốn lớp cần tách biệt

Có thể tổ chức cấu hình thành bốn lớp thực tế:

| Lớp | Thời điểm quyết định | Ví dụ | Thay đổi thường yêu cầu |
|---|---|---|---|
| Artifact/image | Khi đóng gói phần mềm | Phiên bản Keycloak, tập thành phần được đưa vào image | Tạo và triển khai artifact mới |
| Cấu hình build của Keycloak | Khi chạy bước chuẩn bị bản phân phối tối ưu | Loại cơ sở dữ liệu, một số khả năng được bật khi build | Build lại với bộ giá trị phù hợp |
| Cấu hình runtime của máy chủ | Khi tiến trình khởi động, trừ các trường hợp có cơ chế nạp lại riêng | Địa chỉ DB, thông tin kết nối, hostname, chứng chỉ TLS | Cập nhật cấu hình và thường khởi động lại |
| Cấu hình nghiệp vụ danh tính | Qua quản trị/API/import theo quy trình | Realm, client, redirect URI, role, group, authentication flow | Thay đổi trạng thái quản trị trong cơ sở dữ liệu |

Hai lớp đầu có thể diễn ra trong cùng một Docker build, nhưng không phải cùng một khái niệm. Docker tạo image; lệnh build của Keycloak chuẩn bị nội dung Keycloak trong image đó. Có thể chạy build Keycloak ngoài container, và cũng có thể tạo một container image mà chưa thực hiện bước build tối ưu của Keycloak.

Hai lớp cuối cũng khác nhau. Đổi địa chỉ database là cấu hình tiến trình; thêm client OIDC là thay đổi dữ liệu quản trị. Chúng có đường triển khai, quyền hạn và cách quay lại khác nhau.

```mermaid
flowchart LR
    V[Phiên bản và nội dung đóng gói] --> B[Bước build Keycloak]
    BC[Cấu hình build] --> B
    B --> I[Artifact hoặc image đã chuẩn bị]
    I --> S[Khởi động tiến trình]
    RC[Cấu hình runtime và bí mật] --> S
    S --> K[Keycloak đang chạy]
    DB[(Cơ sở dữ liệu: realm, client, user)] <--> K
    AD[Quản trị hoặc API] --> K
```

## 3. Cấu hình lúc xây dựng là gì?

### 3.1. Build chuẩn bị một bản phân phối để chạy

Trong các bản phân phối Keycloak hiện đại sử dụng lệnh `kc.sh` hoặc `kc.bat`, bước `build` chuẩn bị máy chủ dựa trên các lựa chọn cần biết trước khi chạy tối ưu. Kết quả không chỉ là một file văn bản cấu hình; bản phân phối đã có trạng thái được chuẩn bị theo các lựa chọn đó.

Ví dụ minh họa trên môi trường dùng shell tương ứng:

```sh
bin/kc.sh build --db=postgres --health-enabled=true --metrics-enabled=true
```

Ý nghĩa của ví dụ:

- Chuẩn bị Keycloak cho loại cơ sở dữ liệu PostgreSQL.
- Bật các khả năng health và metrics thuộc nhóm lựa chọn build của các bản phân phối có hỗ trợ các tùy chọn này.
- Không cung cấp địa chỉ database, mật khẩu database hay hostname của một môi trường cụ thể.

Tên tùy chọn, giá trị được hỗ trợ và cách phân loại có thể thay đổi theo phiên bản. Khi triển khai thật, phải đối chiếu tài liệu và trợ giúp cấu hình đúng phiên bản đang dùng. Các ví dụ trong bài minh họa quy trình, không phải một danh sách đầy đủ cho mọi bản phát hành Keycloak.

### 3.2. Loại database khác với nơi đặt database

Hai thông tin dưới đây có vai trò khác nhau:

```text
Loại database: PostgreSQL
Database của môi trường vận hành: db-prod.internal.example.vn
```

Loại database ảnh hưởng cách Keycloak được chuẩn bị để làm việc với hệ quản trị dữ liệu tương ứng. Hostname, tên database và tài khoản là thông tin kết nối của môi trường chạy.

Nhờ tách chúng, cùng một image đã build cho PostgreSQL có thể được dùng ở kiểm thử và vận hành với các máy chủ PostgreSQL khác nhau, miễn là phiên bản và cấu hình còn lại tương thích. Điều này không có nghĩa có thể dùng image đã chuẩn bị cho một loại database rồi tùy ý đổi sang loại khác bằng một biến runtime.

### 3.3. Giá trị build được ghi nhớ

Sau bước build, các lựa chọn build liên quan được lưu vào trạng thái của bản phân phối đã chuẩn bị. Khi khởi động theo đường tối ưu, Keycloak dựa vào trạng thái này thay vì mặc định chuẩn bị lại mọi thứ từ đầu.

Do đó, việc đặt một biến môi trường mang tên một build option vào lúc chạy không phải cách đáng tin cậy để thay đổi artifact. Hành vi cảnh báo hoặc từ chối khi giá trị không khớp phụ thuộc phiên bản và tùy chọn; điều cần giữ là không xem runtime override như một lần build thay thế.

Các lựa chọn build không phải nơi giữ bí mật. Không truyền mật khẩu hay token nhạy cảm vào một quy trình có thể ghi giá trị vào artifact, cache build hoặc log. Việc tên tham số trông giống cấu hình không làm dữ liệu đó an toàn để đóng gói.

## 4. Cấu hình lúc chạy là gì?

Cấu hình runtime cung cấp thông tin mà một instance cần để phục vụ trong môi trường cụ thể. Những ví dụ thường gặp gồm:

- Địa chỉ, cổng và tên database cần kết nối.
- Tài khoản và bí mật kết nối database.
- Hostname công khai của nền tảng danh tính.
- Vị trí chứng chỉ và khóa TLS nếu Keycloak trực tiếp xử lý TLS.
- Cách phối hợp với reverse proxy theo mô hình triển khai.
- Một số thiết lập log và các tham số vận hành được phiên bản đó cho phép cấu hình lúc chạy.

Một bộ giá trị khái niệm có thể như sau:

```text
KC_DB_URL_HOST=db-prod.internal.example.vn
KC_DB_URL_DATABASE=keycloak
KC_DB_USERNAME=keycloak_app
KC_DB_PASSWORD=<giá trị được cấp từ cơ chế quản lý bí mật>
KC_HOSTNAME=https://sso.example.vn
KC_HTTPS_CERTIFICATE_FILE=/run/tls/tls.crt
KC_HTTPS_CERTIFICATE_KEY_FILE=/run/tls/tls.key
```

Đây là mô tả cấu hình, không phải file chứa bí mật để đưa vào kho mã nguồn. Các đường dẫn TLS phải tồn tại trong môi trường thực, có quyền đọc phù hợp và khớp mô hình kết thúc TLS đã chọn. Nếu TLS kết thúc tại proxy, cấu hình runtime cần phản ánh mô hình proxy đó thay vì sao chép nguyên bộ ví dụ.

### Runtime không có nghĩa tự thay đổi trong tiến trình

Một cấu hình là runtime vì nó được cung cấp cho lần chạy, nhưng thường vẫn được đọc khi khởi động. Đổi một giá trị trong secret store hay thay một file không đảm bảo tiến trình đang hoạt động sẽ tự đọc lại.

Cần hỏi riêng:

1. Giá trị có thể được cung cấp lúc khởi động không?
2. Thành phần có hỗ trợ nạp lại giá trị này khi đang chạy không?
3. Nếu có, điều kiện và cơ chế nạp lại là gì?

Nếu không có xác nhận hỗ trợ reload cho đúng cấu hình và phiên bản, hãy thiết kế thay đổi thông qua triển khai hoặc khởi động lại có kiểm soát. Không suy luận rằng mọi biến môi trường hoặc chứng chỉ đều được tự động làm mới.

### Khởi động vẫn có thể làm nhiều việc

Khởi động bằng đường tối ưu không loại bỏ việc kết nối database, kiểm tra cấu hình, thiết lập kết nối mạng hoặc thực hiện các bước khởi tạo mà phiên bản đang dùng cần đến. Khi nâng cấp, vẫn phải đánh giá khả năng thay đổi schema và tương thích dữ liệu.

Từ “optimized” mô tả việc tận dụng bản phân phối đã chuẩn bị; nó không phải lời hứa rằng tiến trình sẽ bỏ qua mọi hoạt động khởi động hoặc không thể thất bại.

## 5. Nguồn cấu hình không quyết định vòng đời cấu hình

Một giá trị có thể được đưa vào bằng dòng lệnh, biến môi trường hoặc file cấu hình. Đó là **nguồn cung cấp**, khác với việc giá trị thuộc build hay runtime.

Ví dụ:

```text
KC_DB=postgres
```

Nếu được cung cấp trước khi chạy `build`, giá trị tham gia bước chuẩn bị. Nếu chỉ được đặt khi chạy một artifact đã build tối ưu, nó không tự làm artifact đó được chuẩn bị lại cho một lựa chọn khác.

Tương tự:

```text
KC_HOSTNAME=https://sso.example.vn
```

Giá trị này thường thuộc cấu hình runtime của máy chủ, dù được khai báo qua manifest triển khai thay vì viết trực tiếp trong lệnh chạy.

Một bảng phân tích hữu ích:

| Câu hỏi | Ví dụ câu trả lời |
|---|---|
| Tùy chọn thuộc giai đoạn nào? | Build hoặc runtime theo phiên bản Keycloak |
| Giá trị đến từ đâu? | Tham số CLI, biến môi trường, file cấu hình hoặc nguồn được hỗ trợ |
| Giá trị nào có hiệu lực khi trùng nguồn? | Theo thứ tự ưu tiên của cơ chế cấu hình |
| Có trạng thái đã build cần đối chiếu không? | Có, với build option của bản phân phối tối ưu |
| Có cần restart hoặc rebuild không? | Theo vòng đời của tùy chọn, không theo định dạng file |

Đối với cấu hình máy chủ thông thường, dòng lệnh, biến môi trường và file có thứ tự ưu tiên do Keycloak quy định; cần tra đúng phiên bản nếu có nhiều nguồn cùng khai báo. Trạng thái build đã lưu lại là một khía cạnh bổ sung, không thể bỏ qua chỉ bằng cách nói “biến môi trường có ưu tiên cao hơn”.

Cách vận hành dễ kiểm soát là hạn chế khai báo một giá trị ở nhiều nơi. Nếu hostname có trong image, file mount, manifest và cả tham số CLI, việc xác định nguồn thực sự có hiệu lực sẽ khó hơn đáng kể.

## 6. `build`, `start` và `start --optimized`

### 6.1. Build tường minh

Quy trình chuẩn bị trước:

```sh
bin/kc.sh build --db=postgres --health-enabled=true --metrics-enabled=true
```

Sau đó cung cấp cấu hình runtime và chạy:

```sh
bin/kc.sh start --optimized
```

Các lệnh minh họa giả định người vận hành đã cung cấp đủ cấu hình production cần thiết, bao gồm database và TLS hoặc proxy phù hợp. Chúng không phải công thức triển khai hoàn chỉnh chỉ gồm hai dòng lệnh.

Điểm có ích của quy trình này là xác định sớm bộ build option và tạo artifact có thể kiểm tra trước khi đưa vào môi trường chạy.

### 6.2. Khởi động có khả năng chuẩn bị tự động

Với đường khởi động thông thường, Keycloak có thể thực hiện bước chuẩn bị khi cần dựa trên cấu hình và trạng thái hiện có. Cách này thuận tiện trong một số môi trường nhưng có các hệ quả:

- Thời gian từ lúc tiến trình bắt đầu đến lúc sẵn sàng có thể dài hơn.
- Kết quả chạy có thể phụ thuộc những build option được cung cấp ở môi trường khởi động.
- Nội dung phân phối có thể cần vị trí ghi phù hợp cho quá trình chuẩn bị.
- Các instance cùng image nhưng khác bộ biến môi trường có thể không còn tương đương như dự kiến.

Không nên mô tả đây là “Keycloak luôn build lại toàn bộ mỗi lần start”. Hành vi phụ thuộc trạng thái và thay đổi cấu hình. Điều quan trọng là đường khởi động này có thể gắn thêm công việc chuẩn bị vào thời điểm phục hồi dịch vụ.

### 6.3. Khởi động tối ưu cần artifact phù hợp

`start --optimized` phù hợp khi bước build cần thiết đã được thực hiện và nội dung đóng gói không bị thay đổi theo cách làm mất tính nhất quán.

Nó không có nghĩa:

- Một image bất kỳ tự trở thành image đã được chuẩn bị đúng.
- Có thể đổi tùy ý build option tại runtime.
- Không cần cấu hình database hoặc URL công khai.
- Có thể dùng cấu hình development cho môi trường vận hành.
- Không cần kiểm tra tương thích khi nâng cấp Keycloak.

Nếu nội dung hoặc bộ lựa chọn build thay đổi, hãy tạo artifact mới qua cùng quy trình kiểm soát thay vì sửa tại chỗ trên một container đang phục vụ.

## 7. Ví dụ tổ chức image và cấu hình môi trường

### 7.1. Image giữ những quyết định ổn định

Ví dụ Dockerfile khái niệm:

```dockerfile
ARG KEYCLOAK_IMAGE

FROM ${KEYCLOAK_IMAGE} AS builder

ENV KC_DB=postgres \
    KC_HEALTH_ENABLED=true \
    KC_METRICS_ENABLED=true

WORKDIR /opt/keycloak
RUN /opt/keycloak/bin/kc.sh build

FROM ${KEYCLOAK_IMAGE}
COPY --from=builder /opt/keycloak/ /opt/keycloak/

ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized"]
```

`KEYCLOAK_IMAGE` cần được hệ thống build cung cấp bằng phiên bản đã chọn hoặc digest đã xác định. Hai stage phải dùng nguồn tương thích; dùng cùng một digest giúp tránh việc tên tag thay đổi giữa các lần lấy image.

Ví dụ cố ý không đóng gói:

- Hostname của môi trường vận hành.
- Mật khẩu database.
- Khóa TLS riêng.
- Tài khoản SMTP hoặc client secret.
- Dữ liệu realm thực tế của người dùng.

Không có giá trị mặc định cho image đầu vào để quy trình build phải đưa ra lựa chọn rõ ràng. Trong triển khai thực tế, cần thêm các kiểm soát tổ chức yêu cầu như nguồn registry tin cậy, quét artifact và thông tin truy vết phiên bản.

### 7.2. Runtime cung cấp khác biệt giữa các môi trường

Cùng artifact có thể được triển khai với hai bộ cấu hình:

| Giá trị | Kiểm thử | Vận hành |
|---|---|---|
| Hostname | `https://sso-test.example.vn` | `https://sso.example.vn` |
| DB host | `db-test.internal.example.vn` | `db-prod.internal.example.vn` |
| DB account | Tài khoản riêng cho kiểm thử | Tài khoản riêng cho vận hành |
| DB secret | Secret của kiểm thử | Secret của vận hành |
| TLS material | Chứng chỉ kiểm thử phù hợp | Chứng chỉ công bố vận hành |
| Build profile | PostgreSQL, health và metrics đã chuẩn bị | Cùng profile nếu nhu cầu tương đương |

Cùng image không có nghĩa dùng chung dữ liệu, tài khoản hoặc khóa giữa môi trường. Mỗi môi trường vẫn cần quyền truy cập riêng và chính sách bảo vệ riêng.

Nếu một môi trường cần tập khả năng build khác, có thể cần một biến thể artifact riêng. Không cố đạt “một image cho mọi trường hợp” bằng cách để từng instance tự thay đổi các lựa chọn build lúc khởi động.

### 7.3. Cấu hình realm đi theo một luồng khác

Sau khi Keycloak kết nối database, các realm và client của môi trường được đọc từ dữ liệu quản trị tương ứng. Các ví dụ sau không đòi hỏi build lại máy chủ chỉ vì nội dung của chúng thay đổi:

```text
Thêm client learning-web
Sửa redirect URI của client
Thêm role course-editor
Đổi nhóm người dùng
Điều chỉnh authentication flow của realm
Cập nhật thông tin SMTP của realm
```

Những thay đổi này vẫn có thể rất nhạy cảm. Chúng cần phân quyền quản trị, ghi nhận thay đổi và kiểm tra tác động. Việc không cần rebuild không làm chúng trở thành thay đổi ít rủi ro.

Cũng không nên hứa rằng mọi thay đổi quản trị sẽ ngay lập tức sửa mọi phiên hoặc token đã phát hành. Chẳng hạn, role được thay đổi trong database không tự viết lại payload của một JWT đang nằm ở API. Hành vi cần được đánh giá với chính sách phiên, token và cách ứng dụng sử dụng dữ liệu danh tính.

## 8. Bí mật cần đi theo vòng đời riêng

Một nguyên tắc hữu ích là tách ba nhóm:

| Nhóm | Ví dụ | Cách quản lý |
|---|---|---|
| Quyết định build không nhạy cảm | Loại database, khả năng health/metrics | Định nghĩa trong mã triển khai và hồ sơ build |
| Cấu hình runtime không bí mật | Hostname, DB host, mức log đã duyệt | Cấu hình theo môi trường, có kiểm soát thay đổi |
| Bí mật | Mật khẩu DB, khóa TLS, thông tin gửi thư | Nguồn bí mật chuyên dụng và quyền truy cập tối thiểu |

### Vì sao không để bí mật trong image?

Image được sao chép vào registry, cache build, máy quét và nhiều node chạy. Xóa một file ở layer sau không đảm bảo nội dung nhạy cảm trong layer trước không thể truy xuất. Lệnh build và đầu ra chẩn đoán cũng có thể làm lộ giá trị.

Vì vậy, không đưa bí mật vào `ARG`, `ENV`, file được `COPY` hoặc dòng lệnh build rồi xem việc xóa sau đó là đủ. Nếu một quy trình thực sự cần một bí mật tạm thời khi build, phải dùng cơ chế secret của hệ thống build và xác minh artifact đầu ra không giữ lại nó. Tuy nhiên, các thông tin kết nối database của Keycloak thường không phải thứ cần thiết để chuẩn bị artifact.

Runtime injection cũng không tự bảo vệ khỏi mọi hình thức lộ lọt. Quyền xem manifest, mô tả tiến trình, đọc file mount hoặc log cấu hình đều cần được kiểm soát. Không in toàn bộ môi trường hoặc toàn bộ cấu hình đã giải quyết khi chúng có thể chứa bí mật.

### Luân chuyển bí mật khác với build lại

Khi đổi mật khẩu database, mục tiêu là thay thông tin mà tiến trình dùng để kết nối và kiểm chứng kết nối mới. Thường không có lý do phải tạo image Keycloak mới chỉ vì mật khẩu đổi.

Một kế hoạch luân chuyển cần xét:

1. Cách database cho phép chuyển từ thông tin cũ sang mới.
2. Nơi phát hành secret và quyền nhận của instance.
3. Việc tiến trình cần restart hay có cơ chế reload được hỗ trợ.
4. Kết nối cũ đang tồn tại và hành vi khi phải tạo kết nối mới.
5. Khả năng thu hồi thông tin cũ sau khi kiểm chứng.

Nếu chỉ đổi secret trong nơi lưu mà không đảm bảo tiến trình dùng giá trị mới, sự cố có thể chỉ xuất hiện khi connection pool mở kết nối mới hoặc khi node khởi động lại sau đó.

## 9. Đưa sự phân biệt vào quy trình phát hành

### 9.1. Đầu vào của một bản build

Một hồ sơ build nên cho biết:

```text
Phiên bản hoặc digest Keycloak gốc
Phiên bản nội dung được đóng gói thêm nếu có
Bộ build option và giá trị
Mã nguồn cấu hình build
Định danh artifact đầu ra
Kết quả kiểm tra artifact
```

Danh sách này không chứa bí mật runtime. Nó giúp trả lời hai instance có thực sự chạy cùng artifact và cùng lựa chọn build hay không.

### 9.2. Đầu vào của một lần triển khai

Hồ sơ triển khai bổ sung:

```text
Artifact được chọn
Môi trường và cụm đích
Bộ cấu hình runtime đã kiểm soát
Tham chiếu đến secret, không phải bản sao giá trị
Cách cung cấp chứng chỉ và dữ liệu cần mount
Phiên bản thay đổi cấu hình realm nếu có
Kế hoạch tương thích database khi nâng cấp
```

Tách hai hồ sơ cho phép phân biệt “cùng phần mềm, khác môi trường” với “khác phần mềm”. Điều này rất hữu ích khi điều tra sự cố giữa kiểm thử và vận hành.

### 9.3. Kiểm tra ở đúng giai đoạn

| Giai đoạn | Điều nên kiểm tra |
|---|---|
| Sau build | Artifact dùng đúng phiên bản, bộ build option và nội dung dự kiến |
| Trước triển khai | Runtime config đầy đủ, secret được cấp quyền, đường TLS/proxy phù hợp |
| Khi khởi động | Không phát sinh chuẩn bị ngoài dự kiến, kết nối DB và trạng thái sẵn sàng hợp lệ |
| Sau triển khai | Metadata/issuer, đăng nhập, callback và trao đổi token hoạt động |
| Sau thay đổi realm | Đúng client, flow, quyền và hành trình bị ảnh hưởng |

Không dùng việc `build` thành công để kết luận database vận hành truy cập được. Bước build không có cùng trách nhiệm với bước chạy. Ngược lại, một instance khởi động được không chứng minh mọi client có redirect URI hay quyền phù hợp.

## 10. Các tình huống dễ nhầm

### Tình huống 1: đặt `KC_METRICS_ENABLED=true` nhưng không có kết quả mong đợi

Nếu artifact đã được build với lựa chọn khác và khởi động tối ưu, chỉ thêm một biến lúc chạy không phải bằng chứng khả năng metrics đã được chuẩn bị đúng.

Cần kiểm tra:

1. Đây có phải build option trong phiên bản đang chạy không?
2. Giá trị thực tế được dùng trong bước build là gì?
3. Artifact đang chạy có đúng bản vừa tạo không?
4. Máy chủ có công bố endpoint ở giao diện/cổng phù hợp không?
5. Proxy, firewall và công cụ thu thập có kết nối đúng nơi không?

Cấu hình build đúng chỉ giải quyết việc chuẩn bị khả năng. Nó không tự bảo đảm endpoint đã được định tuyến hay chỉ cho phép đúng nguồn truy cập.

### Tình huống 2: đổi PostgreSQL host nhưng dựng lại image không giải quyết được lỗi

Địa chỉ host là thông tin runtime. Cần tìm nơi giá trị có hiệu lực được cung cấp: manifest, file mount, biến môi trường hoặc dòng lệnh. Một nguồn ưu tiên cao hơn có thể vẫn giữ địa chỉ cũ.

Kiểm tra cả DNS, quyền truy cập mạng, tài khoản và TLS của database nếu áp dụng. Rebuild cùng artifact với cùng build option không tự sửa thông tin kết nối của môi trường.

### Tình huống 3: sửa redirect URI rồi chờ rolling restart

Redirect URI là cấu hình của client trong realm, không phải một build option của máy chủ. Nếu thay đổi được thực hiện qua quy trình quản trị đúng, việc dựng lại image thường không phải bước cần thiết chỉ để lưu giá trị đó.

Tuy nhiên, cần chắc rằng ứng dụng gửi đúng redirect URI và đang dùng đúng realm/client. Sửa một client ở kiểm thử không làm client tương ứng trong vận hành tự đổi theo.

### Tình huống 4: container khởi động rất chậm sau một thay đổi manifest

Có thể môi trường đang đi qua đường khởi động có chuẩn bị tự động do thay đổi build option. Cũng có thể nguyên nhân nằm ở DNS, database, migration, tài nguyên hoặc kho lưu trữ.

Không kết luận mọi độ trễ startup đều do build. Cần tách các mốc thời gian trong log: chuẩn bị phân phối, khởi tạo máy chủ, kết nối phụ thuộc và đạt trạng thái sẵn sàng. Sau đó mới quyết định đưa bước chuẩn bị về pipeline build hay xử lý phụ thuộc runtime.

### Tình huống 5: image giống nhau nhưng các node hành xử khác nhau

Cần kiểm tra cả image digest và cấu hình hiệu lực. Cùng một tag không chứng minh cùng nội dung nếu tag có thể thay đổi. Cùng một digest cũng chưa đủ nếu node nhận runtime config, secret, file mount hoặc tham số khởi động khác nhau.

Nếu cho phép chuẩn bị lại lúc start, bộ build option khác nhau còn có thể làm trạng thái chuẩn bị khác nhau. Bản ghi triển khai cần phân biệt các lớp này để tránh đánh đồng “cùng tên image” với “cùng hệ thống”.

## 11. Thay đổi, rollback và dữ liệu bền vững

Một thay đổi có thể thuộc nhiều lớp cùng lúc. Ví dụ, nâng Keycloak lên phiên bản mới có thể đi kèm build lại artifact, đổi một runtime option và cập nhật dữ liệu trong database.

Đường rollback vì thế không chỉ là đưa image cũ trở lại:

- Nếu chỉ thay runtime hostname hoặc log level, có thể quay lại cấu hình trước theo quy trình triển khai.
- Nếu đổi build option, cần dùng artifact tương ứng đã được chuẩn bị và kiểm chứng.
- Nếu đổi realm/client, cần cách phục hồi hoặc sửa dữ liệu quản trị tương ứng.
- Nếu nâng cấp đã thay đổi schema hoặc định dạng dữ liệu, image cũ có thể không còn tương thích với database hiện tại.

Phải đánh giá rollback theo hướng dẫn nâng cấp của đúng phiên bản và có phương án dữ liệu phù hợp. Một artifact bất biến giúp truy vết phần mềm nhưng không tự hoàn tác cơ sở dữ liệu.

Tương tự, đóng gói một file import realm trong image không làm toàn bộ cấu hình realm trở thành “cấu hình build”. File đó là dữ liệu đầu vào cho một thao tác khởi tạo/import. Cần biết khi nào thao tác chạy, điều kiện áp dụng và có ảnh hưởng realm đã tồn tại hay không. Không giả định rằng thay file rồi restart luôn cập nhật trạng thái quản trị đang có theo mong muốn.

Với nhiều tenant hoặc nhiều realm, quy trình thay đổi cấu hình nghiệp vụ càng cần tách rõ khỏi phát hành máy chủ. Một lỗi redirect URI của một tenant không nên dẫn đến việc tùy tiện thay toàn bộ artifact hoặc ghi đè cấu hình các tenant khác.

## 12. Cách quyết định khi gặp một tùy chọn mới

Thay vì ghi nhớ một danh sách tùy chọn cố định, có thể dùng chuỗi câu hỏi sau:

1. **Đây là cấu hình máy chủ hay dữ liệu realm/client?** Nếu là dữ liệu quản trị, xác định API hoặc quy trình quản trị chịu trách nhiệm.
2. **Nếu là cấu hình máy chủ, tài liệu đúng phiên bản phân loại nó thế nào?** Tìm dấu hiệu build-time và khả năng hỗ trợ giá trị.
3. **Nguồn giá trị nằm ở đâu?** Tránh khai báo trùng hoặc một giá trị cũ đang ghi đè nguồn mới.
4. **Artifact đã được chuẩn bị với giá trị nào?** Đối chiếu hồ sơ build và artifact đang chạy.
5. **Có chứa bí mật hoặc khác biệt theo môi trường không?** Chọn cơ chế runtime thích hợp khi đó là loại cấu hình runtime.
6. **Cần rebuild, restart, reload hay chỉ thay dữ liệu?** Chọn theo vòng đời đã xác nhận, không theo thói quen.
7. **Kiểm chứng hành vi nào sau thay đổi?** Xác định một kết quả quan sát được như endpoint, kết nối DB, issuer hoặc luồng đăng nhập.

Ví dụ áp dụng:

| Thay đổi mong muốn | Phân loại ban đầu | Hướng thực hiện |
|---|---|---|
| Chuyển loại hệ quản trị database | Build và kế hoạch dữ liệu | Chuẩn bị artifact phù hợp, đánh giá di chuyển dữ liệu |
| Đổi DB host trong cùng loại được hỗ trợ | Runtime | Cập nhật cấu hình kết nối và triển khai có kiểm soát |
| Đổi mật khẩu DB | Bí mật runtime | Luân chuyển, bảo đảm tiến trình sử dụng giá trị mới |
| Đổi hostname công khai | Runtime và cấu hình tích hợp liên quan | Kiểm tra issuer, redirect, TLS, email và client |
| Thêm một client OIDC | Dữ liệu quản trị | Thay đổi realm theo quyền và quy trình tương ứng |
| Bật khả năng được đánh dấu build-time | Build | Tạo artifact mới và kiểm tra công bố chức năng khi chạy |
| Thay khóa TLS | Runtime với cơ chế áp dụng tùy triển khai | Cấp khóa/chứng chỉ, reload hoặc restart theo hỗ trợ |

Bất biến cần giữ là mỗi quyết định có đúng nơi sở hữu: artifact mô tả phần mềm và các lựa chọn chuẩn bị, runtime mô tả môi trường chạy, còn cơ sở dữ liệu quản trị mô tả miền danh tính. Khi ba phần này được phân biệt rõ và truy vết được, việc triển khai, phục hồi và mở rộng Keycloak trở nên dễ kiểm soát hơn.