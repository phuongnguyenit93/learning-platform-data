# Export, import realm và giới hạn của dữ liệu xuất

Export realm giúp lấy cấu hình và một tập dữ liệu danh tính ra dạng JSON; import đưa dữ liệu được hỗ trợ vào một môi trường Keycloak. Hai thao tác này hữu ích cho việc tạo lab, chuyển cấu hình hoặc di chuyển dữ liệu có kế hoạch. Tuy nhiên, một file JSON tải từ Admin Console không phải bản sao đầy đủ của toàn bộ hệ thống đang vận hành.

Bài học thuộc chương **Quản lý realm**, phân biệt các đường export/import, lựa chọn dữ liệu người dùng và những phần phải xử lý ngoài file xuất. Nội dung áp dụng cho nền tảng danh tính tập trung, không phụ thuộc ngôn ngữ hoặc framework của ứng dụng tích hợp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Chọn đúng Console, CLI hoặc startup import theo mục tiêu.
- Xuất đúng một realm thay vì vô tình lấy toàn bộ server.
- Hiểu lựa chọn có/không có user và cách chia file dữ liệu.
- Giữ đúng quy ước file khi import từ thư mục.
- Phân biệt skip, fail và overwrite trong từng cơ chế.
- Xử lý secret, credential, dữ liệu nguồn ngoài và phụ thuộc hạ tầng.
- Giải thích giới hạn của export so với kế hoạch backup/restore.
- Kiểm chứng sau import bằng cả dữ liệu và hành trình đăng nhập.

Ví dụ dùng realm `acme-export-lab`, một server nguồn và một server đích lab độc lập. Không import đè vào realm đang được ứng dụng thật sử dụng để làm thử nghiệm.

## 2. Bắt đầu từ mục tiêu thay vì bắt đầu từ nút Export

| Mục tiêu | Hướng cần xem xét | Điều phải làm rõ |
|---|---|---|
| Lưu mẫu cấu hình để học lại | Export phù hợp rồi làm sạch | Có cần user hoặc secret thật không? |
| Xem một phần cấu hình trên server đang chạy | Partial export | Những tài nguyên nào được chọn và giá trị nào bị che? |
| Chuyển realm cùng user có kế hoạch | CLI export/import theo điều kiện phiên bản | Tính nhất quán, dữ liệu user và nguồn ngoài |
| Khởi tạo realm chưa có khi triển khai lab | Startup import | Tên file và hành vi khi realm đã tồn tại |
| Bổ sung tài nguyên vào realm có sẵn | Partial import/API phù hợp | Quy tắc xử lý trùng và phạm vi thay đổi |
| Phục hồi toàn hệ thống sau sự cố | Kế hoạch backup/restore đã kiểm thử | DB, secret, vật liệu khóa, image và trạng thái ngoài export |

Một artifact có thể phù hợp mục tiêu thứ nhất nhưng không đáp ứng mục tiêu cuối cùng. Không gọi mọi loại file “backup” mà bỏ qua tập dữ liệu thực sự chứa trong đó.

### 2.1. Ba mức dữ liệu

```text
Mẫu cấu hình tái tạo
    ↓ có thể bổ sung dữ liệu đã chọn
Artifact chuyển cấu hình/dữ liệu realm
    ↓ cần thêm trạng thái và tài nguyên của hệ thống
Kế hoạch phục hồi dịch vụ danh tính
```

Đây là cách phân loại theo mục đích. Nó không có nghĩa export tự động nâng cấp thành backup đầy đủ khi chỉ đổi một tùy chọn.

## 3. Phân biệt các cơ chế

### 3.1. Partial export trên Admin Console

Console cung cấp xuất một phần cấu hình của realm đang hoạt động, với những tài nguyên như client, role hoặc group được chọn. Theo hướng dẫn Keycloak, cách này không xuất user và các giá trị nhạy cảm như password/client secret bị che.

Do đó, file tải từ Console phù hợp để xem hoặc làm đầu vào cấu hình có kiểm soát, nhưng không được xem là bản chuyển nguyên vẹn tài khoản và credential sang server khác. [Hướng dẫn import/export Keycloak](https://www.keycloak.org/server/importExport).

### 3.2. Export và import bằng CLI

CLI là một lần khởi chạy công cụ có kết nối tới DB để thực hiện công việc rồi thoát, không phải request gọi vào Admin Console đang mở.

Điều đó có hai hệ quả:

- Công cụ phải dùng đúng cấu hình DB và phiên bản/phần mở rộng cần thiết.
- Trạng thái các node đang hoạt động và tính nhất quán của dữ liệu phải được xử lý trong kế hoạch vận hành.

Không chạy một container mới với cấu hình DB mặc định rồi cho rằng nó đang export DB của cụm production chỉ vì image giống nhau.

### 3.3. Startup import

Startup import là cơ chế khởi tạo từ các file ở thư mục import khi server bắt đầu chạy. Nó phù hợp việc chuẩn bị realm chưa có, nhưng không phải công cụ đồng bộ mọi thay đổi vào realm có sẵn.

### 3.4. Partial import

Partial import đưa các tài nguyên được hỗ trợ vào một realm đang tồn tại, với quy tắc xử lý trùng theo lựa chọn. Phạm vi này khác với việc thay thế toàn bộ DB hoặc phục hồi mọi trạng thái lịch sử.

Admin REST API có endpoint `partial-export` và `partialImport` riêng; chúng không đồng nghĩa `GET` hoặc `PUT` biểu diễn cấp cao của realm. [API partial export/import](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

## 4. Chuẩn bị export nhất quán và đúng phạm vi

Lập thông tin trước khi chạy:

```text
Nguồn: hostname/môi trường và DB thực sự được dùng
Realm: acme-export-lab
Phiên bản Keycloak nguồn
Phần mở rộng/theme liên quan
Mục tiêu: cấu hình hay cả user
Đường dẫn artifact và quyền đọc
Trạng thái các node khi export
Người chịu trách nhiệm xử lý artifact
```

Với CLI export, lập cửa sổ bảo trì và dừng các node theo hướng dẫn của bản đang dùng để bảo đảm dữ liệu không thay đổi trong lúc xuất. Với import ghi đè, việc dừng các node là đặc biệt quan trọng vì công cụ không tham gia cụm cache như một node phục vụ bình thường.

Không chỉ dừng một container rồi bỏ qua các replica khác đang tiếp tục sửa user hoặc cấu hình.

### 4.1. Cấu hình công cụ phải trỏ đúng DB

DB host, tên DB/schema, credential và các tùy chọn runtime cần phù hợp môi trường nguồn hoặc đích tương ứng. Các giá trị nhạy cảm nên được cấp qua cơ chế cấu hình được kiểm soát, không ghi literal vào lịch sử lệnh hoặc log CI.

Nếu dùng image tối ưu, áp dụng tùy chọn `--optimized` theo hướng dẫn phiên bản và giữ nhất quán lựa chọn build. Đừng trộn tùy chọn build/runtime tùy ý giữa công cụ và server.

### 4.2. Chọn thư mục artifact riêng

Dùng một thư mục đầu ra mới cho mỗi lần xuất. Điều đó giúp tránh trộn file user cũ với realm mới hoặc nhầm phần còn lại của một lần chạy lỗi.

Không xuất trực tiếp vào repository dùng chung. Trước khi chia sẻ, phải kiểm tra có secret, credential và dữ liệu cá nhân trong tập file hay không.

## 5. Ví dụ CLI export đúng một realm

Các lệnh trong bài là minh họa để thực hiện trên môi trường đã chuẩn bị; không phải lệnh đang được chạy vào một server có sẵn.

Với bản phân phối Windows, từ thư mục Keycloak đã cấu hình đúng DB:

```powershell
.\bin\kc.bat export `
    --dir 'C:\KeycloakLabs\exports\acme-export-lab-run-a' `
    --realm acme-export-lab `
    --users different_files `
    --users-per-file 100
```

Trên hệ điều hành dùng script shell, dùng `bin/kc.sh` cùng các tùy chọn tương ứng.

Các quyết định trong ví dụ:

- `--realm` giới hạn realm cần xuất.
- `--dir` đưa kết quả vào một thư mục riêng.
- Chiến lược user được ghi rõ thay vì phụ thuộc trí nhớ về mặc định.
- Kích thước mỗi file được chọn để phục vụ việc xử lý và kiểm tra.

Không bỏ `--realm` khi chỉ muốn một realm. Công cụ có thể xuất tất cả realm nếu không chỉ định phạm vi; điều này làm tăng cả khối lượng lẫn mức nhạy cảm của artifact.

### 5.1. Các chiến lược user

| Giá trị `--users` | Cách tổ chức dữ liệu |
|---|---|
| `skip` | Không xuất user |
| `different_files` | Chia user vào nhiều file |
| `realm_file` | Đưa user cùng file realm |
| `same_file` | Đưa user vào một file riêng cho tập user của realm |

Lựa chọn phải theo mục tiêu. Một mẫu cấu hình cho lớp học thường không cần mang theo user thật; một bài chuyển tài khoản cần kiểm tra đầy đủ dữ liệu và khả năng tương thích liên quan.

Đối với tập user lớn, chia thư mục/file giúp tránh một JSON đơn quá lớn và áp lực bộ nhớ. Đo tài nguyên và thời gian trên dữ liệu đại diện, không lấy một lab vài user làm số liệu cho môi trường lớn.

### 5.2. Export ra một file

Ví dụ:

```powershell
.\bin\kc.bat export `
    --file 'C:\KeycloakLabs\exports\acme-export-lab-run-b.json' `
    --realm acme-export-lab
```

Chọn file đơn khi phù hợp kích thước và quy trình. Đừng mặc định thêm mọi tùy chọn của chế độ thư mục vào file đơn sẽ có cùng tác dụng; kiểm tra `export --help` và tài liệu của phiên bản đang dùng.

Không kết luận file “đầy đủ” chỉ vì tên có chữ `full` hoặc dung lượng lớn. Nội dung và phương thức xuất mới xác định phạm vi.

## 6. Kiểm tra tập file sau export

Một thư mục xuất theo quy ước có thể gồm:

```text
acme-export-lab-realm.json
acme-export-lab-users-0.json
acme-export-lab-users-1.json
acme-export-lab-federated-users-0.json   nếu phương thức xuất tạo file này
```

Không tự tạo file federated chỉ để giống ví dụ. Tập file phụ thuộc dữ liệu và cấu hình xuất thực tế.

Cần kiểm tra:

1. Tiến trình thoát với kết quả thành công, không chỉ “có một file được tạo”.
2. File có nội dung JSON hợp lệ và không bị cắt cụt.
3. Realm trong nội dung đúng phạm vi dự kiến.
4. Tập file user đầy đủ theo kết quả xuất và lựa chọn đã dùng.
5. Không trộn file của nhiều lần chạy chưa được chủ động thiết kế.
6. Quyền đọc thư mục phù hợp với mức nhạy cảm.

Có thể dùng hash/checksum để kiểm tra file không đổi trong lúc chuyển. Checksum không chứng minh file không chứa secret hoặc dữ liệu đã nhất quán; đó là những kiểm tra khác.

### 6.1. Tên file là hợp đồng của directory import

Khi import thư mục hoặc startup import, quy ước tên file giúp công cụ nhận diện realm và các tập user liên quan. Đổi tên tùy ý có thể làm file bị bỏ sót hoặc không được xử lý như mong đợi.

Nếu đổi tên realm trong artifact, phải xử lý nhất quán nội dung, tên file và những tham chiếu tích hợp liên quan. Không dùng thay thế chuỗi toàn thư mục rồi coi mọi URL và định danh đã đúng.

### 6.2. Không chỉ đếm số dòng JSON

Số dòng thay đổi theo định dạng. Một file nén thành một dòng vẫn có thể chứa nhiều đối tượng; một file đẹp có nhiều dòng không có nghĩa nhiều user hơn.

Kiểm tra đối tượng theo cấu trúc và dùng số liệu nguồn phù hợp. Với một realm lab, có thể đối chiếu danh sách ID/username tổng hợp đã tạo trước đó.

## 7. Import bằng CLI vào server đích lab

### 7.1. Kiểm tra đích trước thao tác

Xác nhận:

- Server đích và DB đích là lab riêng, không phải DB nguồn.
- Các node đích đã được xử lý theo kế hoạch import.
- Tên realm đích có tồn tại hay chưa.
- Phiên bản và phần mở rộng cần thiết có sẵn.
- File đầu vào và secret cần cấp phát đã được kiểm tra.
- Có đường quản trị phù hợp sau import.

Không dùng cùng một biến môi trường DB của nguồn cho cả bước export và import mà không đối chiếu lại. Đây là cách dễ đưa dữ liệu vào nhầm nơi.

### 7.2. Ghi rõ chính sách override

Ví dụ import vào môi trường mới, không cho phép ghi đè realm đã tồn tại:

```powershell
.\bin\kc.bat import `
    --dir 'C:\KeycloakLabs\imports\acme-export-lab-run-a' `
    --override false
```

Một file đơn có thể dùng:

```powershell
.\bin\kc.bat import `
    --file 'C:\KeycloakLabs\imports\acme-export-lab-run-b.json' `
    --override false
```

Đừng bỏ tùy chọn rồi suy rằng mặc định sẽ bảo vệ realm đang có. Hướng dẫn CLI hiện hành mô tả `override` mặc định là `true`; luôn ghi rõ quyết định trong quy trình. [Tùy chọn import và quy tắc ghi đè](https://www.keycloak.org/server/importExport).

`override=false` cũng không có nghĩa công cụ đã đồng bộ cập nhật vào realm trùng tên. Nếu realm đã có và bị bỏ qua, phải đọc log và ghi đúng kết quả đó.

### 7.3. Overwrite là thay đổi vòng đời, không phải một merge nhỏ

Ghi đè một realm có thể thay đổi phạm vi danh tính và cấu hình rộng. Không diễn giải nó như một `PATCH` chỉ cập nhật một field mới thêm trong JSON.

Khi cần điều chỉnh vài client hoặc thuộc tính trên hệ thống đang hoạt động, dùng cơ chế quản trị phù hợp với các tài nguyên đó và có kế hoạch thay đổi. Không chọn CLI overwrite chỉ vì file JSON đã có sẵn.

Do CLI import không đồng bộ cache như một node đang phục vụ trong cụm, không thực hiện ghi đè khi các node vẫn đang sử dụng trạng thái cũ. Kế hoạch cần bao gồm trạng thái DB, cache, khởi động lại và kiểm chứng.

## 8. Startup import: dùng cho khởi tạo, không phải đồng bộ cấu hình

Keycloak hỗ trợ:

```text
bin/kc.sh start --import-realm
```

Hoặc script `.bat` tương ứng. Với lab development, chế độ chạy vẫn phải được chọn có chủ đích theo môi trường, không chỉ sao chép lệnh production.

Trong container Keycloak, thư mục import thường dùng là:

```text
/opt/keycloak/data/import
```

Cần mount đúng thư mục chứa các JSON theo quy ước. Nên dùng mount chỉ đọc khi quy trình cho phép để bảo vệ artifact đầu vào khỏi bị sửa ngoài dự kiến.

### 8.1. Realm có sẵn sẽ được bỏ qua

Một tình huống phổ biến:

1. Lần chạy đầu import `acme-export-lab`.
2. Người học sửa JSON thêm role.
3. Người học restart với `--import-realm`.
4. Role mới không xuất hiện trong realm đã tồn tại.

Điều này phù hợp hành vi bỏ qua realm đang có của startup import. Restart không tự làm nó thành công cụ quản lý drift hoặc áp dụng mọi thay đổi.

Đừng xóa realm chỉ để buộc JSON mới được đọc mà chưa đánh giá user, phiên và tích hợp. Chọn quy trình cập nhật phù hợp hoặc reset một lab riêng có kế hoạch.

### 8.2. Thời gian startup và volume dữ liệu

Import diễn ra trong quá trình khởi động; server chưa hoàn toàn phục vụ cho đến khi bước cần thiết hoàn tất. Với dữ liệu lớn, probe và thời gian chờ phải phù hợp số liệu đo được.

Một volume cũ chứa realm khiến lần khởi động sau có thể đi vào nhánh bỏ qua, dù container vừa được tạo lại. Vòng đời container và vòng đời DB không đồng nhất.

## 9. Partial export/import trên Console và API

### 9.1. Dùng partial export đúng mục đích

Chọn realm, vào phần hành động hỗ trợ partial export và chọn loại tài nguyên. Kiểm tra file thực tế trước khi dùng.

Những điểm cần xác nhận:

- User không được đưa ra bằng đường partial export của Console.
- Secret bị che không phải secret có thể dùng ở đích.
- Tên file mặc định không bảo đảm đã theo quy ước cho một đường import khác.
- Tài nguyên được chọn có thể tham chiếu tới role, scope hoặc thành phần không được chọn.

Một artifact partial vẫn có thể chứa tên, URL, group hoặc thông tin nội bộ. “Đã che secret” không đồng nghĩa “có thể công khai toàn bộ file”.

### 9.2. Partial import xử lý tài nguyên trùng

Khi import vào realm hiện có, các lựa chọn như fail, skip hoặc overwrite cần được hiểu theo tài nguyên và cơ chế được hỗ trợ:

| Lựa chọn | Ý định | Điều cần kiểm chứng |
|---|---|---|
| Fail | Không chấp nhận xung đột theo cơ chế import | Kết quả trả về và trạng thái cuối cùng |
| Skip | Giữ tài nguyên trùng đã có | Khác biệt nào đã không được áp dụng |
| Overwrite | Thay tài nguyên trùng theo dữ liệu nhập | Quan hệ, secret và hành vi sau thay đổi |

Không giả định một lỗi partial import luôn đồng nghĩa không có gì đã thay đổi nếu hợp đồng không bảo đảm điều đó. Đọc kết quả và kiểm tra lại tài nguyên liên quan.

Partial import có thể tiếp nhận dữ liệu từ một số file CLI, kể cả user khi đầu vào phù hợp và được hỗ trợ. Điều này khác với việc Console tự xuất được user. Cần phân biệt khả năng nhập và khả năng xuất của từng đường.

### 9.3. Không thay thế API chuyên biệt bằng import tùy tiện

Admin REST API còn có các thao tác quản lý user, client, role và cấu hình riêng. Nếu mục tiêu là sửa một client, một API cập nhật có phạm vi rõ thường dễ kiểm chứng hơn một lần partial import nhiều tài nguyên.

Đồng thời, `GET /admin/realms/{realm}` chỉ trả biểu diễn cấp cao, không phải một full export gồm mọi user và client. `PUT` tương ứng cũng không phải cơ chế nhập toàn bộ các đối tượng lồng vào một realm. [Hợp đồng Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/).

## 10. Những gì export không chứng minh hoặc không mang theo

### 10.1. Trạng thái vận hành không nằm đầy đủ trong JSON

Hướng dẫn Keycloak nêu các giới hạn như không xuất sự kiện user/admin, persisted session và một số trạng thái vận hành khác. Tập dữ liệu cụ thể cần đối chiếu phiên bản, nhất là khi hệ thống dùng thêm tính năng mới. [Giới hạn dữ liệu import/export](https://www.keycloak.org/server/importExport).

Từ đó có thể suy ra các giới hạn của kế hoạch chuyển đổi:

- Người dùng có thể cần đăng nhập lại; đừng cam kết giữ nguyên mọi phiên đang hoạt động.
- JSON không tự thay thế lịch sử audit ở hệ thống theo dõi.
- Trạng thái thu hồi token hoặc xử lý tác vụ có thể cần cơ chế phục hồi riêng.
- Thành công khi import không chứng minh mọi credential cũ và mọi đường truy cập đều có hành vi như trước.

### 10.2. Nguồn danh tính bên ngoài

Một realm có thể chứa cấu hình LDAP hoặc identity provider ngoài. Artifact không tự sao chép toàn bộ thư mục LDAP, tài khoản mạng xã hội hoặc phiên ở IdP đó.

Cần biết phần dữ liệu nào đang nằm ở Keycloak, phần nào được đọc theo thời gian thực và credential kết nối nào phải cấp ở đích. Có một file tên `federated-users` cũng không chứng minh đã có backup đầy đủ của hệ thống danh tính bên ngoài.

### 10.3. Hạ tầng và tài nguyên trên filesystem

Realm có thể tham chiếu theme, phần mở rộng, chứng thư hoặc nguồn vật liệu khóa bên ngoài. JSON không tự đóng gói mọi file, provider và thiết bị giữ khóa mà server phụ thuộc.

Tương tự, reverse proxy, DNS, TLS công khai, NetworkPolicy, DB và secret của deployment có vòng đời riêng. Import realm không dựng lại những thành phần đó.

### 10.4. Dữ liệu nghiệp vụ và liên kết user

Nền tảng học tập có thể lưu tiến độ, bài nộp và quan hệ user trong DB riêng. Export realm không chứa các dữ liệu nghiệp vụ này.

Khi di chuyển, phải xác định cách giữ hoặc ánh xạ định danh mà ứng dụng dùng, ví dụ cặp `(issuer, subject)` với OIDC. Không chỉ đối chiếu email rồi gán toàn bộ dữ liệu cũ cho một tài khoản mới có email giống nhau.

## 11. Secret, credential và dữ liệu cá nhân

### 11.1. Phân loại artifact trước khi lưu

| Thành phần có thể gặp | Cách xem xét |
|---|---|
| URL và tên client | Có thể lộ cấu trúc nội bộ |
| Hồ sơ/thuộc tính user | Dữ liệu nhận diện cần giới hạn truy cập |
| Password hash và metadata credential nếu được xuất | Vẫn là dữ liệu nhạy cảm, không phải dữ liệu vô hại |
| Client secret hoặc credential tích hợp nếu có | Cần bảo vệ và có kế hoạch cấp lại/xoay |
| Vật liệu mật mã hoặc tham chiếu khóa | Xác định nơi giữ thực tế và quyền sử dụng |
| Giá trị bị che | Không được coi là credential dùng được ở đích |

Không mong đợi khôi phục password dạng rõ từ một password hash. Nếu di chuyển credential được hỗ trợ, khả năng sử dụng phụ thuộc định dạng, thuật toán và khả năng tương thích cần được kiểm chứng.

Không đưa full CLI export vào Git chỉ vì không nhìn thấy password rõ trên vài dòng đầu.

### 11.2. Mẫu sạch và artifact di chuyển có mục đích khác nhau

Một mẫu lab có thể chủ động bỏ user thật, bỏ secret và thay URL theo thiết kế. Artifact di chuyển lại cần giữ chính xác những dữ liệu được phép chuyển và có cơ chế cấp secret ở đích.

Đừng làm sạch trực tiếp bản duy nhất rồi coi nó vẫn đáp ứng mục tiêu khôi phục ban đầu. Tạo bản làm việc riêng theo quy trình và ghi rõ mục đích của mỗi artifact.

### 11.3. Placeholder môi trường

Keycloak hỗ trợ placeholder cho giá trị lấy từ môi trường trong file cấu hình realm ở các đường được hỗ trợ. Ví dụ khái niệm:

```json
{
  "realm": "${LAB_REALM_NAME}",
  "enabled": true
}
```

Chỉ dùng file từ nguồn tin cậy và tập biến được kiểm soát. Một artifact có khả năng tham chiếu biến môi trường không được xem là dữ liệu thụ động tuyệt đối; phải tránh để nó đưa secret sang một trường có thể bị hiển thị hoặc xuất ra ngoài.

Không giả định export sau khi import sẽ giữ nguyên placeholder thay vì giá trị đã được giải quyết. Kiểm tra artifact kết quả trước khi chia sẻ.

## 12. Tương thích phiên bản và kế hoạch chuyển môi trường

Ghi rõ phiên bản nguồn/đích và các phần mở rộng. Không giả định JSON từ mọi phiên bản Keycloak có thể import tùy ý theo cả hai chiều.

Một quy trình hợp lý:

1. Chọn cặp phiên bản được hỗ trợ theo hướng dẫn liên quan.
2. Thử trên bản dữ liệu đại diện trong môi trường cô lập.
3. Đọc log cảnh báo, trường không được nhận và lỗi tham chiếu.
4. Kiểm tra cấu hình cùng hành trình ứng dụng.
5. Xác định cách quay lại phù hợp DB và phiên bản.

Không dùng export/import như một cách bỏ qua toàn bộ quy trình nâng cấp. Migrate schema, thay đổi tính năng và thay đổi hợp đồng tích hợp có thể cần công việc khác.

Đổi image về bản cũ sau khi DB đã thay đổi cũng không tự tạo rollback hoàn chỉnh. Backup/restore phải được thiết kế và kiểm thử theo hệ thống thực tế.

## 13. Kiểm chứng sau import

Một lần import báo thành công cần được nối với bằng chứng ở nhiều lớp:

| Lớp | Kiểm chứng |
|---|---|
| Realm | Tên, trạng thái enabled, cấu hình cấp cao và ngữ cảnh đúng |
| Tài nguyên | Client, role, group, mapper và quan hệ quan trọng |
| User | Đúng phạm vi, số lượng và định danh cần giữ |
| Credential | Cách đăng nhập và MFA hoạt động theo chính sách |
| Giao thức | Issuer, discovery, metadata và callback |
| Tích hợp ngoài | IdP, nguồn user, SMTP và quyền kết nối |
| Ứng dụng | Claim/quyền và liên kết dữ liệu nghiệp vụ |
| Vận hành | Không tự lặp import hoặc tạo lại ngoài kế hoạch |

Không kiểm tra bằng một tài khoản quản trị duy nhất rồi suy ra mọi client/user đều đúng. Chọn các trường hợp đại diện: user cục bộ, user broker, MFA và service account nếu môi trường sử dụng.

Với môi trường đích có hostname mới, issuer và URL hành động có thể cần thay đổi có kiểm soát. Không nới kiểm tra issuer ở API để che một cấu hình đích chưa hoàn chỉnh.

## 14. Bài thực hành so sánh ba artifact

Dùng realm lab có một client, một role, một group và vài user tổng hợp:

1. Ghi danh sách tài nguyên nguồn và mục tiêu kiểm chứng.
2. Partial export từ Console, chọn tài nguyên cần quan sát.
3. Kiểm tra file Console có/không có user và các giá trị bị che; không công khai dữ liệu nhạy cảm.
4. Chuẩn bị cửa sổ CLI export theo hướng dẫn, xuất riêng realm không có user.
5. Xuất thêm một bộ riêng có user được chia file.
6. Đối chiếu cấu trúc ba artifact, không chỉ tên file hoặc dung lượng.
7. Import bộ đã chọn vào server đích lab độc lập với `override=false` ghi rõ.
8. Khởi động đích và thực hiện các kiểm chứng dữ liệu/đăng nhập phù hợp.
9. Thử lại startup import khi realm đã có để quan sát nhánh bỏ qua, không dùng realm thật.
10. Dọn artifact, user và secret theo vòng đời bài thực hành.

Ghi riêng những gì không được chuyển, ví dụ lịch sử sự kiện hoặc phiên đang hoạt động. Nếu bài chỉ kiểm tra mẫu cấu hình, không ghi kết luận đã khôi phục toàn hệ thống.

Mẫu báo cáo:

```text
Nguồn và đích:
Phiên bản cùng phần mở rộng liên quan:
Realm và phạm vi dữ liệu:
Cơ chế export/import:
Lựa chọn user và cách chia file:
Trạng thái node/DB khi thao tác:
Chính sách xử lý trùng/override:
Các secret phải cấp riêng:
Dữ liệu không được mang theo:
Kết quả kiểm chứng:
Nơi giữ artifact và trạng thái dọn:
```

## 15. Lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Export không có user | Đang dùng Console partial export hoặc đã chọn skip? |
| Client ở đích không xác thực được | Secret bị che, không được cấp đúng hoặc có thay đổi ngoài kế hoạch |
| Restart không áp dụng JSON mới | Startup import bỏ qua realm đã tồn tại |
| User file bị bỏ sót | Tên file, thư mục, tập file và quy ước import |
| Import nhầm DB | Cấu hình DB thật của công cụ khác dự kiến |
| Realm bị thay ngoài ý muốn | Override không được ghi rõ hoặc thiếu kiểm tra đích |
| Một số node vẫn dùng cấu hình cũ | Import ghi đè khi cụm đang hoạt động/cache chưa được xử lý |
| Đích thiếu theme/provider | Artifact không chứa phần runtime được tham chiếu |
| Đăng nhập được nhưng ứng dụng nhận người dùng khác | Issuer, subject hoặc quy tắc liên kết đã thay đổi |
| File parse được nhưng hành vi sai | Chỉ kiểm tra cú pháp, chưa kiểm chứng quan hệ và tích hợp |

Không chữa một import thất bại bằng cách xóa toàn bộ DB hoặc realm đang dùng chung. Trước hết giữ bằng chứng, xác định phần đã thay đổi và dùng phương án phục hồi đúng phạm vi.

## 16. Câu hỏi tự kiểm tra

1. Partial export của Console khác CLI export có user ở những điểm nào?
2. Vì sao các giá trị `*` trong file Console không thể dùng như secret ở server đích?
3. Vì sao cần ghi `--realm` khi chỉ muốn xuất một realm?
4. Quy ước tên file có tác động gì tới directory import và startup import?
5. Startup import và CLI import khác nhau thế nào khi realm đã tồn tại?
6. Tại sao phải ghi rõ override thay vì dựa vào mặc định?
7. Những trạng thái và tài nguyên nào không thể mặc định phục hồi chỉ từ JSON realm?
8. Vì sao một file chứa password hash vẫn phải được coi là dữ liệu nhạy cảm?
9. Import thành công còn thiếu những bằng chứng nào trước khi chuyển ứng dụng sang đích?

Giá trị của export/import nằm ở việc biết chính xác dữ liệu nào được chuyển và điều kiện nào cần được tái lập. Một artifact chỉ trở thành công cụ vận hành đáng tin khi phạm vi, bảo vệ secret và phép kiểm chứng của nó đều được xác định rõ.