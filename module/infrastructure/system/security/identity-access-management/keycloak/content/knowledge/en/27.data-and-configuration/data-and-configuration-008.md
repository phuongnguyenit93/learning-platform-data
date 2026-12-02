# Import, export cấu hình khác với sao lưu cơ sở dữ liệu

Một file export realm có thể đủ để dựng lại một phần cấu hình, nhưng không được mặc định là bản sao đầy đủ của hệ thống Keycloak tại một thời điểm. Ngược lại, một database backup có thể phục hồi dữ liệu lưu bền rất rộng nhưng không tự chuẩn bị image, provider, secret bên ngoài hoặc đường mạng để dịch vụ hoạt động.

Hai nhóm công cụ phục vụ những mục tiêu khác nhau: **import/export** làm việc với một biểu diễn logic của dữ liệu được chọn; **backup/restore database** phục vụ khôi phục trạng thái lưu trong hệ cơ sở dữ liệu theo phạm vi và tính nhất quán của phương pháp backup.

Bài học thuộc chương **Dữ liệu và cấu hình**, giúp lựa chọn đúng công cụ khi chuyển môi trường, quản lý cấu hình, nâng cấp hoặc khôi phục sự cố. Nội dung áp dụng cho Keycloak như nền tảng danh tính chung, không phụ thuộc ngôn ngữ hay framework của các ứng dụng tích hợp.

## 1. Bắt đầu từ mục tiêu cần đạt

Trước khi chọn một lệnh export, hãy xác định câu hỏi thực tế:

| Mục tiêu | Nhóm công cụ thường phù hợp | Điều cần kiểm chứng |
|---|---|---|
| Dựng một realm thử với cấu hình đã chọn | Export/import đã làm sạch hoặc cấu hình được quản lý có chủ đích | Không đưa credential/dữ liệu production ngoài ý muốn |
| Chuyển một realm sang triển khai khác | Export/import theo quy trình phiên bản hỗ trợ | Người dùng, credential, provider, khóa và địa chỉ phụ thuộc |
| Phục hồi sau hỏng hoặc mất database | Backup/restore và kế hoạch phụ thuộc | RPO, RTO, tính nhất quán, phiên bản và secret ngoài database |
| Khôi phục trạng thái tới một mốc thời gian | Cơ chế backup/PITR của database nếu được thiết kế | Base backup, transaction log, mốc và phạm vi phục hồi |
| Đưa cấu hình vào quản lý thay đổi | Biểu diễn đã khử nhạy cảm và cơ chế áp dụng phù hợp | Không coi export thô là cấu hình an toàn để commit |
| Hoàn tác một thay đổi client cụ thể | Admin API/công cụ quản lý cấu hình hoặc thao tác được kiểm soát | Không phục hồi lùi toàn database chỉ để sửa một thuộc tính |

Không có một file hay một lệnh phù hợp cho tất cả các mục tiêu này.

## 2. Import/export là biểu diễn logic có phạm vi

Export chuyển dữ liệu được chọn thành cấu trúc mà công cụ import có thể hiểu, thường ở dạng JSON. Phạm vi phụ thuộc giao diện/công cụ, tùy chọn, phiên bản và loại dữ liệu.

Các cách export khác nhau không nên được coi là tương đương:

- Export bằng công cụ dòng lệnh.
- Partial export qua giao diện/API quản trị.
- Một script tự đọc một số tài nguyên qua Admin REST API.

Chúng có thể khác nhau về người dùng, credential, trường bị che, loại đối tượng và tham chiếu phụ thuộc. Một bản lấy được qua API không tự là bản sao đầy đủ chỉ vì có tên `realm-export.json`.

### Cấu hình cũng có thể là bí mật

Một realm chứa không chỉ tên client và role. Tùy dạng export, artifact có thể chứa hoặc tham chiếu:

- Client secret và các cấu hình xác thực client.
- Password hash hoặc credential người dùng.
- Cấu hình key provider và vật liệu khóa trong phạm vi được xuất.
- Secret của SMTP, identity provider hoặc user federation.
- Dữ liệu cá nhân, group, role và thuộc tính tổ chức.

Một dạng export có thể che/bỏ một số secret, trong khi dạng khác giữ dữ liệu cần cho import. Phải xác định bằng nội dung và cơ chế thực tế, không suy từ giao diện đã hiển thị dấu sao.

File JSON dễ đọc không có nghĩa an toàn để đưa vào Git hoặc gửi qua chat.

## 3. Database backup lưu trạng thái ở tầng khác

Một backup database nhất quán phục hồi những dữ liệu thực sự được lưu trong phạm vi database đó tại mốc phục hồi đã chọn. Nó có thể bao gồm trạng thái mà realm export không nhằm bảo toàn.

Tuy nhiên, phạm vi database vẫn có giới hạn:

- Provider/theme tùy chỉnh nằm trong image hoặc artifact ngoài database.
- Runtime configuration và credential truy cập database có thể nằm trong secret manager.
- Private key có thể được quản lý ngoài database.
- LDAP hoặc identity provider bên ngoài có dữ liệu và vòng đời riêng.
- DNS, TLS, reverse proxy và chính sách mạng không tự được phục hồi bằng database.

Do đó, “đã có database backup” chưa đủ để bảo đảm khôi phục dịch vụ. Kế hoạch cần ghép đúng dữ liệu với phiên bản server, cấu hình và phụ thuộc.

```mermaid
flowchart LR
    DB[(Dữ liệu database)] --> DBB[Database backup / PITR]
    REALM[Cấu hình và dữ liệu realm được chọn] --> EXP[Logical export]
    IMAGE[Image, provider, theme] --> ART[Kho artifact]
    SECRET[Secret và khóa bên ngoài] --> SEC[Quy trình quản lý/khôi phục riêng]
    DBB --> REC[Khả năng khôi phục đã kiểm thử]
    ART --> REC
    SEC --> REC
    EXP --> MIG[Di chuyển hoặc dựng cấu hình có chủ đích]
```

## 4. Bảng so sánh phạm vi

| Thuộc tính | Realm import/export | Database backup/restore |
|---|---|---|
| Đơn vị thao tác | Realm và các đối tượng được biểu diễn theo công cụ/tùy chọn | Database, schema hoặc đơn vị do công nghệ backup hỗ trợ |
| Dạng dữ liệu | Logic ở mức Keycloak | Dạng backup logic/physical của database theo phương pháp |
| Tính đầy đủ | Phải xác định theo loại export | Bao phủ dữ liệu trong phạm vi backup, không tự bao phủ phụ thuộc ngoài |
| Tính nhất quán khi hệ thống đang đổi | Không mặc định là snapshot giao dịch thống nhất của toàn hệ thống | Có thể đạt theo cơ chế backup nhất quán được database hỗ trợ |
| Người dùng/credential | Phụ thuộc công cụ, tùy chọn và provider | Bao gồm phần thực sự lưu trong phạm vi database |
| Phiên/sự kiện/trạng thái runtime | Không nên coi export là cơ chế bảo toàn toàn bộ các trạng thái này | Phụ thuộc loại trạng thái được lưu bền và phạm vi/mốc backup |
| Khả năng chọn một realm | Có thể phục vụ mục tiêu này | Không mặc định khôi phục một realm độc lập từ schema dùng chung |
| Khả năng PITR | Không phải chức năng của realm export | Có thể có nếu database và chiến lược backup hỗ trợ |
| Chuyển phiên bản | Chỉ theo đường import được kiểm chứng/hỗ trợ | Cần tương thích database/schema và kế hoạch nâng cấp |
| Mức nhạy cảm | Có thể rất cao | Có thể rất cao |

Không dùng bảng này để suy rằng mọi database backup đều nhất quán. Copy tùy ý các file của database đang chạy không tương đương một phương pháp backup được hỗ trợ.

## 5. Các dạng import có hành vi khác nhau

### 5.1. Import bằng công cụ dòng lệnh

Công cụ import độc lập có thể hỗ trợ lựa chọn ghi đè hoặc bỏ qua realm đã tồn tại theo phiên bản/tùy chọn. Đây có thể là thao tác thay đổi lớn, không chỉ thêm những thuộc tính thiếu.

Không dựa vào mặc định. Phải chọn rõ hành vi đối với realm đích và kiểm chứng trong môi trường thử.

Ví dụ minh họa cho phiên bản có các tùy chọn tương ứng:

```bash
# Ví dụ offline: xuất một realm vào thư mục được bảo vệ.
# Cấu hình database được cấp qua kênh phù hợp, không đưa secret lên lệnh.
/opt/keycloak/bin/kc.sh export \
  --realm learning \
  --dir /work/realm-export

# Ví dụ import: thể hiện rõ ý định không ghi đè realm đã tồn tại.
/opt/keycloak/bin/kc.sh import \
  --dir /work/realm-export \
  --override=false
```

Các đường dẫn trên chỉ là ví dụ. Tùy chọn và quy ước tên file cần được xác nhận trên phiên bản đang dùng. Một lần import báo đã bỏ qua realm có sẵn không chứng minh cấu hình trong realm đã được cập nhật.

### 5.2. Import tại startup

Cơ chế startup import, chẳng hạn khởi động với tùy chọn `--import-realm` và đặt file tại thư mục import được hỗ trợ, thường phục vụ việc khởi tạo realm chưa tồn tại.

Không coi nó là công cụ liên tục đồng bộ mọi thay đổi cấu hình vào một realm đã có. Việc sửa JSON trong image rồi restart không bảo đảm realm hiện hữu được cập nhật theo file mới.

Startup import cũng không thay thế database restore. Nó không biến một container không có dữ liệu thành bản phục hồi đầy đủ chỉ vì trang đăng nhập xuất hiện.

### 5.3. Partial import qua quản trị

Partial import có thể làm việc với một tập đối tượng và có cách xử lý xung đột riêng. Cần hiểu rõ tùy chọn bỏ qua, ghi đè hoặc báo lỗi mà giao diện/API cung cấp.

Một hành vi “overwrite” ở partial import không nhất thiết giống với thay toàn realm bằng CLI. Phải xác định đơn vị xung đột và hiệu ứng đối với từng nhóm tài nguyên.

## 6. Tính nhất quán khi export/import

Một realm có thể thay đổi trong lúc export: người dùng được tạo, credential được cập nhật, role/group thay đổi hoặc client được chỉnh sửa. Không mặc định rằng một tập file được tạo lần lượt là ảnh chụp giao dịch của toàn realm tại đúng một thời điểm.

Với quy trình CLI offline, chuẩn bị theo hướng dẫn phiên bản và dừng những node có thể ghi vào cùng dữ liệu theo phạm vi cần thiết. Dừng riêng process đang chạy export không ngăn node khác trong cụm tiếp tục thay đổi database.

Tương tự, import ghi đè khi các node vẫn phục vụ từ cache có thể tạo trạng thái không nhất quán hoặc tác động ngoài kỳ vọng. Chọn thời điểm và cách dừng/khởi động theo quy trình được hỗ trợ.

### Đóng giao diện quản trị chưa phải đóng mọi nguồn ghi

Ngay cả khi tạm ngừng thao tác của quản trị viên, login, cập nhật phiên, job và ứng dụng vẫn có thể tạo thay đổi. Một cam kết “không ai sửa cấu hình trong giờ export” không tự tạo nhất quán cho toàn bộ dữ liệu.

Nếu mục tiêu là backup khi hệ thống vẫn hoạt động, dùng cơ chế backup database được thiết kế cho mục tiêu đó, thay vì tự gán tính chất snapshot cho realm export.

## 7. Export người dùng và credential cần đánh giá riêng

Các công cụ export có thể cho lựa chọn phạm vi người dùng hoặc chia người dùng ra nhiều file. Khi chọn một chế độ, phải kiểm tra cả khả năng import lại và dữ liệu thực tế cần cho mục tiêu.

Những câu hỏi quan trọng:

- Người dùng nào được lưu local và người dùng nào được quản lý ngoài?
- Credential nào thực sự nằm trong dữ liệu được xuất?
- Password hash có cần provider/thuật toán tương ứng khi xác thực lại không?
- OTP hoặc WebAuthn có ràng buộc với cấu hình, domain hoặc ngữ cảnh nào khác không?
- Những thuộc tính, group, role và liên kết danh tính đã được bao phủ chưa?
- Tham chiếu ID được giữ như thế nào, và ứng dụng có phụ thuộc `sub` hoặc định danh cũ không?

Không hứa mọi tài khoản sẽ đăng nhập được chỉ vì số người dùng sau import bằng số trước export. Số lượng đúng là một kiểm tra hữu ích nhưng chưa đủ về credential, quyền và liên kết.

Một user federation provider được import không tự mang theo cơ sở dữ liệu LDAP. Nếu nó chỉ chứa địa chỉ và credential kết nối, môi trường đích vẫn phụ thuộc hệ thống ngoài tương ứng.

## 8. Khóa, secret và những tham chiếu ngoài file

Cần phân biệt ba trường hợp:

1. **Export chứa vật liệu bí mật thực:** bảo vệ artifact như credential và đánh giá việc di chuyển sang môi trường đích.
2. **Export chứa tham chiếu:** cần khôi phục hoặc cấp quyền tới secret/key provider ngoài.
3. **Export đã che/bỏ giá trị:** phải cấp credential mới hoặc hoàn thiện cấu hình theo quy trình; dữ liệu bị che không tự dùng lại được.

Không thay secret bị che bằng chuỗi dấu sao rồi coi đó là một giá trị hợp lệ. Không tự động tạo một private key mới để “sửa import” mà bỏ qua tác động đến những bên đang tin public key cũ.

Với mục tiêu staging/test, nên cấp secret và khóa riêng. Với mục tiêu disaster recovery của cùng authority, cần kế hoạch giữ hoặc thay lòng tin phù hợp, cùng xác minh những khóa đã bị thu hồi trước đó không được tin lại.

## 9. Di chuyển cấu hình không đồng nghĩa giữ nguyên danh tính phát hành

Một realm được import vào hostname khác thường dẫn tới issuer công khai khác theo cấu hình. Ứng dụng và API có thể đang kiểm tra issuer cũ, cache discovery hoặc tin một tập khóa cụ thể.

Cần rà soát:

- Public hostname, scheme, port, path prefix và tên realm.
- Cấu hình frontend URL riêng nếu có.
- Redirect URI, Web Origins và các URL logout của client.
- Địa chỉ identity provider, SMTP, LDAP và provider tùy chỉnh.
- Khóa ký và nguồn JWKS mà các bên nhận sử dụng.
- Định danh người dùng/service account và các tham chiếu của ứng dụng.

Không tắt issuer validation để làm cho token từ môi trường import mới được chấp nhận. Nếu cần thay issuer, thực hiện một kế hoạch chuyển đổi quan hệ tin cậy rõ ràng.

### Restore clone phải được cách ly

Import hoặc restore vào môi trường thử có thể giữ credential và địa chỉ production. Chặn các đường mạng không cần thiết trước khi khởi động, xác minh database đích và thay những tích hợp ngoài theo kế hoạch.

Không khởi động một bản clone có cùng private key/issuer production trên một đường mà người dùng hoặc ứng dụng có thể vô tình tin.

## 10. Dùng export cho quản lý cấu hình có giới hạn

Export có thể hỗ trợ quan sát hoặc tạo điểm xuất phát, nhưng export thô không phải một specification tối thiểu lý tưởng cho mọi quy trình.

Nó có thể chứa:

- ID và trường do hệ thống sinh.
- Giá trị mặc định của phiên bản cụ thể.
- Secret hoặc dữ liệu cá nhân.
- Cấu hình chỉ phù hợp với môi trường nguồn.
- Thứ tự đối tượng hoặc chi tiết làm diff khó đọc.

Nếu đưa cấu hình vào quản lý thay đổi, cần quá trình chọn lọc và khử nhạy cảm có kiểm chứng. Bản đã làm sạch phải có cơ chế cấp lại những secret/tham chiếu cần thiết khi áp dụng.

### Không dùng startup import như một reconciler mặc định

Một công cụ quản lý cấu hình liên tục cần biết cách đọc trạng thái hiện tại, tính thay đổi, xử lý xung đột, áp dụng và xác minh. Startup import không tự cung cấp toàn bộ hành vi này cho realm đã tồn tại.

Với thay đổi một client, role hoặc policy, chọn công cụ/API phù hợp và có kiểm soát phạm vi. Tránh ghi đè cả realm chỉ để cập nhật một redirect URI.

### Giữ bí mật ngoài bản diff

Reviewer cần thấy ý định thay đổi và phạm vi quyền, không cần nhìn thấy client secret hoặc password hash. Không giải quyết bằng cách đưa bản export có secret vào một kho “private” rồi coi nhiệm vụ đã xong; quyền đọc kho và lịch sử commit vẫn tạo thêm bản sao bí mật.

## 11. Quy trình export/import có thể kiểm chứng

### Bước 1: Chốt mục tiêu và phạm vi

Ghi rõ đây là di chuyển, khởi tạo test hay chuyển một phần cấu hình; xác định realm, người dùng và các nhóm dữ liệu cần giữ. Không gọi một export giới hạn là full backup trong runbook.

### Bước 2: Chọn công cụ và hành vi xung đột

Chọn CLI, startup import hoặc partial import theo mục tiêu. Xác định rõ realm đích đã tồn tại hay chưa, có được ghi đè không và tùy chọn nào thể hiện ý định đó.

### Bước 3: Chuẩn bị nhất quán và bảo vệ artifact

Áp dụng yêu cầu dừng/điều phối node theo phiên bản. Chuẩn bị storage có quyền giới hạn, mã hóa khi cần và tránh dữ liệu tạm không được bảo vệ.

### Bước 4: Ghi nhận nguồn và phiên bản

Lưu metadata không chứa secret: thời điểm, phiên bản Keycloak, loại export, tùy chọn phạm vi, realm, người thực hiện và dấu vết toàn vẹn phù hợp.

Định danh phiên bản rất quan trọng vì khả năng import và cấu trúc dữ liệu có thể thay đổi. Không coi JSON là định dạng bất biến giữa mọi phiên bản.

### Bước 5: Import vào môi trường kiểm thử cách ly

Cấp cấu hình và provider cần thiết; xác nhận đích trước khi ghi. Kiểm tra hành vi skip/override bằng một tình huống có chủ đích thay vì chờ production phát hiện.

### Bước 6: Kiểm chứng chức năng

Đối chiếu cấu hình, quyền và những flow quan trọng. Với di chuyển người dùng, thử các kiểu credential, liên kết và thuộc tính đại diện, không chỉ tài khoản quản trị.

### Bước 7: Thực hiện đích thật theo kế hoạch

Áp dụng tại thời điểm đã chọn, theo dõi lỗi, kiểm chứng lại và giữ phương án khôi phục phù hợp. Quản lý file export và dữ liệu tạm sau khi dùng xong theo retention.

## 12. Quy trình backup/restore cần bộ bằng chứng khác

Đối với backup database, cần kiểm chứng:

- Backup được tạo bằng phương pháp nhất quán được hỗ trợ.
- Nếu dùng PITR, đủ base backup/log và biết mốc phục hồi hợp lệ.
- Artifact được mã hóa, kiểm tra toàn vẹn và bảo vệ khỏi xóa/sửa trái phép.
- Có khóa giải mã và quyền khôi phục vào thời điểm cần dùng.
- Có image/provider/configuration tương thích.
- Restore được thử trong môi trường cách ly, đo RPO/RTO thực tế.
- Những thu hồi credential/quyền mới hơn bản backup được áp dụng lại trước khi mở dịch vụ.

Một lần import realm thành công không thay thế bất kỳ bằng chứng backup/PITR nào ở trên. Một lần restore database thành công cũng không chứng minh flow đăng nhập đúng nếu secret provider hoặc hostname vẫn sai.

## 13. Ma trận kiểm thử sau import hoặc restore

| Nhóm | Sau import cần kiểm tra | Sau database restore cần kiểm tra |
|---|---|---|
| Phiên bản | Công cụ và dữ liệu tương thích theo đường được chọn | Server/schema/database phù hợp kế hoạch phục hồi |
| Realm/client | Đối tượng, flow, scope, mapper, URI và quyền | Trạng thái tại mốc phục hồi và các thay đổi phải áp dụng lại |
| Người dùng | Số lượng, định danh, thuộc tính, group/role | Mức mất dữ liệu phù hợp RPO và tính đúng của quyền |
| Credential | Những kiểu credential được di chuyển hoạt động đúng | Những credential còn được phép tiếp tục tồn tại |
| Federation | Kết nối và liên kết tới nguồn đúng môi trường | Khả năng phục hồi phụ thuộc ngoài database |
| Khóa | Vật liệu/tham chiếu đúng và lòng tin phía bên nhận phù hợp | Không tin lại khóa đã bị thu hồi; chức năng ký hoạt động |
| Issuer/URL | Discovery và token trỏ đúng đích | Đường phục vụ đã khôi phục giữ danh tính dự kiến |
| Phiên | Không giả định giữ nguyên từ export | Kiểm tra trạng thái thực theo cơ chế lưu bền và chính sách |
| Dữ liệu nhạy cảm | Không lộ qua file/log/môi trường thử | Không lộ qua artifact, plaintext tạm hoặc log restore |

Đối với các flow quan trọng, buộc thực hiện thao tác mới như đăng nhập và xin token mới. Một API trả thành công bằng token cache từ trước không chứng minh môi trường mới đã hoạt động đúng.

## 14. Những kết luận sai thường gặp

### “Có file realm JSON nên đã có disaster recovery”

File có thể thiếu người dùng, credential, phiên, phụ thuộc hoặc dữ liệu ngoài phạm vi. Phải có một bài phục hồi thành công theo RPO/RTO, không chỉ kiểm tra file tồn tại.

### “Export qua giao diện và CLI chắc giống nhau”

Chúng có phạm vi và cách che dữ liệu khác nhau. Kiểm tra đúng công cụ/tùy chọn đã dùng.

### “Import chạy xong nghĩa là realm đã được cập nhật”

Realm hiện hữu có thể đã bị bỏ qua hoặc chỉ một phần đối tượng được xử lý. Cần đối chiếu trạng thái đích và log có mục tiêu.

### “Restore database cũ là cách an toàn để hoàn tác một lỗi cấu hình”

Restore có thể làm mất dữ liệu khác và khôi phục lại quyền/credential đã bị thu hồi. Sửa đúng tài nguyên bằng công cụ quản trị phù hợp thường có phạm vi nhỏ hơn.

### “Đổi hostname là đủ để biến production copy thành môi trường test”

Secret, private key, địa chỉ provider và dữ liệu người dùng có thể vẫn là của production. Cần cách ly và thay/khử dữ liệu theo kế hoạch.

### “Chỉ cần backup database, không cần lưu phiên bản image”

Schema, provider và runtime có quan hệ tương thích. Phải có artifact/cấu hình phù hợp để dùng dữ liệu đã phục hồi.

## 15. Ví dụ chọn công cụ trong nền tảng học tập

Một nền tảng có ba nhu cầu:

**Nhu cầu thứ nhất: dựng môi trường đào tạo.** Nhóm chọn biểu diễn realm đã khử nhạy cảm, tạo người dùng tổng hợp và cấp secret/khóa thử riêng. Không sao chép nguyên export production để tiết kiệm thời gian.

**Nhu cầu thứ hai: chuyển một realm sang cụm mới.** Nhóm thử export/import trên bản sao được kiểm soát, xác định phạm vi người dùng/credential, chuẩn bị provider và lập kế hoạch issuer/URL. Kết quả được xác nhận bằng flow đăng nhập và quyền, không chỉ số lượng client.

**Nhu cầu thứ ba: phục hồi sau hỏng database.** Nhóm dùng chiến lược database backup/PITR đã diễn tập, cùng image và secret/key provider cần thiết. Trước khi phục vụ, nhóm áp dụng lại các thu hồi bảo mật xảy ra sau mốc backup nếu chúng chưa có trong dữ liệu phục hồi.

Ba nhu cầu dùng ba quy trình có thể chia sẻ một số artifact, nhưng không được gọi chung là “chạy import là xong”.

## 16. Tiêu chí hoàn thành

Một quyết định import/export hoặc backup/restore phù hợp cần trả lời được:

- Mục tiêu là di chuyển/khởi tạo cấu hình hay phục hồi trạng thái sau sự cố?
- Công cụ bao phủ loại dữ liệu nào và bỏ qua loại nào?
- Tính nhất quán được tạo bằng cơ chế gì?
- Realm hiện hữu được bỏ qua, cập nhật một phần hay ghi đè theo ý định nào?
- Secret, khóa, provider và dữ liệu ngoài database được xử lý ra sao?
- Phiên bản, issuer, quyền và credential đã được kiểm thử thế nào?
- Có bằng chứng phục hồi và tiêu chí kết thúc đúng với mục tiêu không?

Import/export giúp di chuyển hoặc dựng lại một biểu diễn logic đã chọn. Database backup giúp phục hồi trạng thái lưu trữ theo chiến lược backup. Độ tin cậy đến từ việc dùng đúng công cụ cho đúng phạm vi và kiểm chứng kết quả thực tế của toàn hệ thống danh tính.