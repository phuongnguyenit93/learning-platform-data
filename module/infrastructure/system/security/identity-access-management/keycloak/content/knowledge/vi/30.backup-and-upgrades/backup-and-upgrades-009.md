# Giới hạn rollback sau thay đổi cơ sở dữ liệu

## Mục tiêu và phạm vi

“Có image cũ nên có thể rollback” là một giả định nguy hiểm khi nâng cấp Keycloak. Image có thể đổi lại trong vài phút, nhưng database mà image cũ sẽ đọc có thể đã có schema, dữ liệu hoặc metadata migration mới. Sau khi hệ thống nhận traffic, còn có người dùng, credential, quyền và phiên phát sinh mà một bản backup trước nâng cấp không chứa.

Rollback vì thế phải được hiểu là quyết định đưa **một bộ phần mềm, cấu hình, dữ liệu và quan hệ tin cậy tương thích** trở lại hoạt động. Khả năng khởi động binary cũ không chứng minh bộ đó còn tồn tại hoặc còn chấp nhận được về nghiệp vụ và an ninh.

Sau bài này, bạn có thể:

- Phân biệt quay lại artifact, rollback transaction và phục hồi database.
- Nhận diện ranh giới rủi ro khi migration đã bắt đầu hoặc hệ thống đã nhận ghi mới.
- Giải thích vì sao SQL nâng cấp và metadata migration không tạo ra đường downgrade chung.
- Đánh giá mất dữ liệu, quyền bị hồi sinh, credential lệch và token ngoài database.
- Chọn giữa sửa tiếp ở đích và phục hồi bộ cũ bằng tiêu chí đã chuẩn bị.
- Xây dựng điều kiện kiểm chứng trước khi mở lại nền tảng danh tính.

Nội dung thuộc chương **Sao lưu và nâng cấp**, áp dụng cho Keycloak làm nền tảng danh tính tập trung với realm, client, người dùng, role, group, OIDC/SAML, MFA, federation và nhiều tenant. Bài độc lập ngôn ngữ/framework ứng dụng; cách backup/restore cụ thể phải theo database, release và topology được sử dụng.

## 1. Bốn thao tác thường bị gọi chung là rollback

| Thao tác | Thực sự làm gì? | Điều chưa được giải quyết |
|---|---|---|
| Quay lại artifact/cấu hình | Chạy lại image hoặc bộ cài trước đó | Database có còn tương thích không? |
| Rollback transaction | Hủy thay đổi thuộc transaction theo khả năng của engine | Toàn bộ migration và tác động ngoài transaction có được bao phủ không? |
| Restore database | Khôi phục một trạng thái từ backup/PITR | Dữ liệu mới mất gì, phần mềm và phụ thuộc nào phải đi cùng? |
| Sửa tiếp ở đích | Sửa cấu hình, tích hợp hoặc áp dụng bản sửa phù hợp trên trạng thái mới | Có sửa được trong giới hạn thời gian và rủi ro đã chấp nhận không? |

Không có thao tác nào tự động thay thế mọi thao tác còn lại. Khi họp xử lý sự cố, cần nói rõ định làm gì: “đổi lại image nguồn” khác với “restore điểm dữ liệu trước migration và dựng lại bộ nguồn”.

Nếu chỉ ghi một nút “Rollback” trong runbook, người trực có thể hiểu khác với người thiết kế. Tên thao tác, điều kiện bắt đầu, dữ liệu đích và cách xác nhận phải được diễn đạt cụ thể.

## 2. Giới hạn do Keycloak công bố

Hướng dẫn nâng cấp nêu schema sau nâng cấp không còn tương thích với server cũ và Keycloak không hỗ trợ rollback thay đổi database chung; khi cần quay lại, phải khôi phục installation cũ và database từ backup. Hướng dẫn cũng cho biết migration mặc định có thể bắt đầu khi bản cài mới khởi động lần đầu. Xem [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

Hệ quả vận hành là không dùng database đã migration làm đầu vào mặc định cho server cũ. Trước lần khởi động bản mới trên dữ liệu thật, phải có phương án cho trường hợp database đã bị thay đổi.

### 2.1. Không suy từ một thử nghiệm khởi động thành công

Server cũ có thể chưa truy cập phần dữ liệu bị thay đổi trong một phép thử ngắn. Lỗi có thể chỉ xuất hiện khi:

- Một client hiếm làm refresh hoặc logout.
- Người dùng đổi mật khẩu, khôi phục MFA hoặc liên kết IdP lần đầu.
- Một tác vụ đồng bộ đọc/ghi đối tượng đã đổi biểu diễn.
- Một tenant dùng flow, mapper hoặc permission khác các tenant đã thử.
- Một node đọc trạng thái được node phiên bản mới tạo ra.

Do đó, “đã chạy được năm phút” không phải cam kết tương thích được hỗ trợ. Cần căn cứ đường phiên bản và phạm vi cấu hình từ tài liệu, cùng kiểm chứng đã thiết kế.

### 2.2. Rolling update có phạm vi riêng

Một số đường cập nhật có thể được hỗ trợ chạy node cũ/mới trong giai đoạn chuyển đổi. Tài liệu [Checking if rolling updates are possible](https://www.keycloak.org/server/update-compatibility) mô tả việc kiểm tra tương thích và phân biệt rolling với recreate.

Khả năng đi theo một đường rolling cụ thể không tạo ra quyền downgrade tùy ý sau đó. Cần phân biệt:

```text
Hai phía được phép cùng tồn tại trong giai đoạn nào?
Chiều cập nhật và cặp phiên bản nào được hỗ trợ?
Thay cấu hình/feature/provider có làm thay đổi kết luận không?
Sau khi hoàn tất, tài liệu cho phép quay lại theo cách nào?
```

Không suy “patch luôn rollback được” hoặc “cùng major nên schema tương thích”. Nếu không có căn cứ rõ cho một đường quay lại, kế hoạch phục hồi dữ liệu vẫn là phần bắt buộc phải giải quyết.

## 3. Database thay đổi nhiều hơn cấu trúc bảng

### 3.1. Ba nhóm trạng thái cần xét

Một lần nâng cấp có thể tác động tới:

| Nhóm | Ví dụ cần đánh giá | Rủi ro khi dùng server cũ |
|---|---|---|
| Schema | Bảng, cột, index, constraint | Không đọc/ghi được hoặc hiểu sai quan hệ |
| Dữ liệu và biểu diễn | Giá trị cấu hình, định dạng đối tượng, trạng thái được chuyển đổi | Cấu trúc còn đó nhưng ý nghĩa đã khác |
| Metadata quản lý migration | Những bước đã được ghi nhận là áp dụng | Trạng thái metadata lệch với schema/dữ liệu thực |

Các ví dụ là nhóm rủi ro, không khẳng định mọi release đều thay cả ba nhóm.

Một thay đổi nhìn như “chỉ thêm cột” vẫn chưa chứng minh server cũ được hỗ trợ. Có thể tồn tại điều kiện ở dữ liệu, cache, feature hoặc các bước khác trong cùng khoảng nâng cấp.

### 3.2. Không phải mọi phép biến đổi đều có nghịch đảo

Giả sử một migration giả định hợp nhất hai biểu diễn quyền thành một biểu diễn mới. Từ dữ liệu mới, có thể không còn đủ thông tin để biết từng giá trị trước đó thuộc nhánh nào. Một script làm theo chiều ngược không thể tự tái tạo thông tin đã mất.

Tương tự, việc bỏ cột, đổi chuẩn hóa dữ liệu hoặc tạo credential theo cơ chế mới có thể khiến “đổi lại tên trường” không phục hồi được trạng thái ban đầu.

Vì vậy, một quy trình downgrade cần được thiết kế và hỗ trợ riêng. Không thể tạo nó bằng cách đảo thứ tự tất cả câu SQL nâng cấp hoặc sửa vài tên bảng cho server cũ chấp nhận.

### 3.3. Không sửa migration history để bỏ qua lỗi

Metadata migration mô tả lịch sử đã áp dụng, không phải toàn bộ nội dung database. Xóa một dòng lịch sử không tự xóa schema mới hoặc trả lại giá trị cũ. Ghi giả một bước “đã xong” cũng không tạo ra dữ liệu mà bước đó đáng lẽ phải tạo.

Các can thiệp tùy tiện có thể làm server hoặc công cụ migration đưa ra kết luận sai trong lần chạy sau. Nếu một bước thất bại, cần giữ bằng chứng, xác định trạng thái thực và dùng hướng dẫn xử lý phù hợp với release/engine hoặc nguồn hỗ trợ đang áp dụng.

## 4. Những mốc làm thay đổi quyết định quay lại

### 4.1. Mốc cần theo dõi

```mermaid
flowchart LR
    A[Chốt điểm phục hồi trước nâng cấp] --> B[Chuẩn bị artifact và cấu hình đích]
    B --> C[Bắt đầu tác động database]
    C --> D[Kiểm chứng trên trạng thái mới]
    D --> E[Mở traffic và nhận ghi mới]
    E --> F[Phát hiện lỗi và chọn hướng xử lý]
```

Các bước chỉ mô tả quan hệ logic. Trong kế hoạch thực tế, việc tạo backup nhất quán, dừng ghi và bắt đầu migration phải được sắp xếp theo phương pháp database và chiến lược cập nhật được hỗ trợ.

### 4.2. Trước khi database bị tác động

Nếu có bằng chứng database chưa bị thay đổi và hệ thống nguồn vẫn còn bộ trạng thái phù hợp, việc dừng triển khai đích rồi tiếp tục nguồn có thể đơn giản hơn.

Nhưng không được tự suy database còn nguyên chỉ vì chưa mở traffic. Lần start mới, một job migration hoặc thao tác chuẩn bị khác có thể đã ghi vào database.

Điều kiện phải được chứng minh bằng trạng thái tiến trình, log, lịch chạy và bằng chứng database phù hợp. Nếu chưa xác định được đã thay đổi hay chưa, không cho server cũ ghi thử để tìm câu trả lời.

### 4.3. Sau migration nhưng chưa nhận thay đổi nghiệp vụ mới

Đây thường là khoảng có ít dữ liệu người dùng mới phải đối chiếu hơn. Tuy nhiên, database đã đổi; quay lại vẫn phải theo phương án tương thích, thường liên quan restore điểm trước nâng cấp.

Phép thử cũng có thể tạo dữ liệu: user thử, session, credential, event hoặc cấu hình. Nếu dữ liệu thử có thể bỏ, cần nêu rõ. Nếu phép thử đã gọi hệ thống ngoài, vẫn phải xử lý tác động ở đó.

### 4.4. Sau khi mở traffic

Giới hạn quan trọng chuyển từ “có restore được không” sang “restore sẽ làm mất hoặc hồi sinh trạng thái gì”. Có thể xuất hiện:

- Người dùng mới hoặc liên kết danh tính mới.
- Password/MFA vừa đổi, recovery code vừa sử dụng.
- Role/group, quyền quản trị hoặc consent vừa thay đổi.
- Client, secret và trust relationship vừa tạo hoặc xoay.
- Phiên, refresh/offline access và các trạng thái thu hồi theo kiến trúc.
- Hành động đồng bộ hoặc thông báo đã được gửi ra ngoài.

Khả năng restore về kỹ thuật có thể vẫn tồn tại, nhưng tổ chức không còn chấp nhận kết quả đó về dữ liệu hoặc an ninh. Không có một “điểm không thể quay lại” chung chỉ dựa trên số phút; phải đặt điều kiện theo trạng thái và tác động thực.

## 5. Startup thất bại không chứng minh migration chưa xảy ra

### 5.1. Migration có thể đi được một phần

Một server có thể thất bại sau khi database đã thay đổi: ví dụ schema đã cập nhật nhưng provider, cấu hình hoặc một bước kiểm chứng sau đó lỗi.

Không mặc định toàn bộ quá trình nằm trong một transaction có thể hủy trọn vẹn. Khả năng transaction, hành vi DDL, thao tác dữ liệu và quy trình của từng engine phải được đối chiếu. Một thông báo lỗi ở cuối không tự chứng minh mọi bước trước đó đã được hoàn tác.

Khi chưa biết trạng thái, giữ các node không phù hợp ngừng ghi và thu thập bằng chứng trước khi chọn phục hồi hay sửa tiếp.

### 5.2. SQL migration thủ công không phải script downgrade

Hướng dẫn Keycloak cho phép chế độ migration thủ công để xuất SQL cần áp dụng; sau phần schema, lần startup còn có thể thực hiện migration dữ liệu bổ sung. SQL đó không phải một gói có thể đảo chiều tự động. Xem [Upgrading Guide: Migrating the database](https://www.keycloak.org/docs/latest/upgrading/index.html#_migrating_the_database).

Cần lưu đúng script, release, tham số và báo cáo thực thi cho mục đích kiểm soát thay đổi. Nhưng việc có script nâng cấp không thay một backup trước nâng cấp.

Không gọi quy trình xuất script là hoàn toàn không ghi nếu chưa xác minh phạm vi hoạt động của release/công cụ đang dùng. Ngay cả bước chuẩn bị hoặc quản lý metadata cũng cần được thực hiện trong môi trường và quyền phù hợp.

### 5.3. Cách xử lý một lần thất bại

1. Dừng các tiến trình có thể tiếp tục migration hoặc ghi sai trạng thái.
2. Ghi nhận release, artifact, cấu hình, log và bước cuối đã quan sát.
3. Xác định database/schema đích và những node/job còn kết nối.
4. Bảo tồn dữ liệu/bằng chứng lỗi theo quy trình, tránh ghi đè bản phục hồi duy nhất.
5. Đánh giá việc retry/sửa tiếp có được hỗ trợ và còn trong thời hạn không.
6. Nếu phục hồi, thực hiện đúng runbook đã diễn tập với bộ nguồn phù hợp.

Không dùng một chuỗi retry không giới hạn để thay cho quyết định. Mỗi lần chạy lại có thể làm thay đổi trạng thái và kéo ngắn thời gian còn lại để restore.

## 6. Backup, snapshot và PITR: điểm dữ liệu quyết định tương thích

### 6.1. Chọn điểm trước thay đổi cần tránh

Muốn đưa server nguồn trở lại, cần một điểm dữ liệu phù hợp với nó. Một backup hoàn tất sau migration không tự phù hợp chỉ vì tên có chữ “pre-upgrade”. Thời điểm hoàn thành job và điểm phục hồi hiệu lực có thể khác nhau.

Với PITR, chọn điểm theo transaction/log position và cơ chế engine. Nếu phục hồi/replay vượt qua migration cần tránh, database đích lại có thể chứa schema hoặc dữ liệu mới.

Không suy log chain mới nhất luôn là lựa chọn đúng. Điểm phục hồi phải gắn với bộ phần mềm sẽ sử dụng nó.

### 6.2. Restore database không thay thế các phụ thuộc ngoài

Trước khi dùng lại bộ nguồn, đối chiếu ít nhất:

| Thành phần | Câu hỏi khi phục hồi |
|---|---|
| Artifact Keycloak | Có đúng release/digest, build options và feature set không? |
| Provider/theme | Có bản tương thích và lấy lại được trong RTO không? |
| Cấu hình | Hostname, proxy, database/cache và policy có hiệu lực là gì? |
| Secret/key | Giá trị hiện hành có khớp hệ thống ngoài, có giá trị nào đã bị lộ không? |
| Hạ tầng | Endpoint và đường kết nối có thật sự trỏ tới database phục hồi không? |
| Federation/IdP | Nguồn danh tính và registration bên ngoài đang ở trạng thái nào? |
| Ứng dụng | Session, user mapping và trust phía ứng dụng có bị lệch không? |

Một credential đã bị IdP ngoài thu hồi không có hiệu lực lại chỉ vì giá trị cũ được restore vào database Keycloak.

### 6.3. Replica và realm export có giới hạn khác

Replica có thể sao chép cả thay đổi schema hoặc lỗi logic; nó không tự là bản lưu nguyên vẹn của trạng thái trước migration. Khả năng giữ một điểm độc lập phụ thuộc cơ chế backup/replication và quy trình đã thiết kế.

Realm export cũng không phải đường đảo schema chung. Tài liệu [Importing and exporting realms](https://www.keycloak.org/server/importExport) nêu giới hạn nhất quán và những loại trạng thái không được export bao phủ. Import vào server cũ còn phải xét định dạng và khả năng tương thích của đúng cặp phiên bản.

Không dùng export mới sau migration rồi import ngược vào nguồn như một phương án rollback mặc định chưa được kiểm chứng.

## 7. Giới hạn mất dữ liệu cần tính bằng thay đổi thực

### 7.1. Một dòng thời gian minh họa

Giả sử một đợt nâng cấp có các mốc sau:

| Thời gian | Sự kiện |
|---|---|
| 21:00 | Đã chặn các nguồn ghi theo kế hoạch, chốt điểm phục hồi P0 |
| 21:05 | Bắt đầu migration lên đích |
| 21:15 | Migration xong, tiếp tục kiểm chứng |
| 21:20 | Mở traffic, hệ thống đích bắt đầu nhận thay đổi mới |
| 21:35 | Phát hiện lỗi nghiêm trọng ở một nhóm client |
| 21:40 | Quyết định restore P0 |

Restore P0 đưa database về 21:00. Các thay đổi được ghi sau P0 không tự được giữ lại, kể cả dữ liệu thử và dữ liệu production từ 21:20. Nếu một thao tác đã gửi ra ngoài, nó có thể vẫn còn ở hệ thống đích dù database Keycloak quay lại.

Trong ví dụ này, số phút traffic mới chạy chỉ là một phần của phạm vi cần xem xét. Cần thống kê loại thay đổi và nơi sở hữu, không chỉ lấy chênh lệch thời gian để kết luận thiệt hại.

### 7.2. Mục tiêu RPO không làm dữ liệu tự đồng bộ

RPO là mục tiêu về mức mất dữ liệu chấp nhận được. Để đạt nó, thiết kế phải có cơ chế và bằng chứng phù hợp. Không thể ghi RPO bằng không trong tài liệu rồi restore backup cũ sau khi chấp nhận ghi mới mà bỏ qua phần dữ liệu chênh lệch.

Nếu cần tránh mất ghi trong giai đoạn chuyển đổi, phải xây dựng và thử chiến lược đáp ứng điều đó. Chỉ khóa Admin Console không phải chặn toàn bộ ghi: đăng nhập, refresh, tác vụ đồng bộ và các hoạt động khác có thể tạo hoặc cập nhật trạng thái tùy release/tính năng.

Cần xác định đúng mọi writer và giới hạn của biện pháp giảm ghi đang dùng.

### 7.3. Không nhập lại mọi dữ liệu chênh lệch một cách máy móc

Việc lấy thay đổi từ database đích rồi chép sang nguồn là một migration khác. Nó cần schema mapping, thứ tự, tính nhất quán và quy tắc xử lý xung đột; không có bảo đảm chung cho mọi phiên bản Keycloak.

Đặc biệt, không tự sao chép credential, session hoặc metadata giữa các bảng để “giữ người dùng không phải đăng nhập lại”. Những đối tượng này có quan hệ và ý nghĩa an ninh mà một phép copy cột không thể hiện đủ.

Nếu cần khôi phục một số thay đổi sau restore, chỉ thực hiện qua cơ chế được hỗ trợ, có nguồn đáng tin và kiểm chứng từng loại tác động. Một số trường hợp có thể cần người dùng đăng nhập hoặc thiết lập lại theo quy trình phù hợp.

## 8. Những thay đổi an ninh không được phép quên

### 8.1. Quyền bị thu hồi có thể trở lại

Backup P0 có thể chứa quyền quản trị mà đến P1 đã bị thu hồi. Restore P0 có thể đưa quyền đó trở lại nếu không đối chiếu trước khi mở truy cập.

Lập danh sách các quyết định nhạy cảm sau điểm phục hồi:

```text
Tài khoản vô hiệu hóa hoặc bị xóa theo quy trình
Role/group và quyền quản trị bị thu hồi
Credential hoặc khóa bị lộ/đã xoay
Liên kết IdP và client trust đã thay đổi
Consent/grant/session cần thu hồi
Yêu cầu dữ liệu cá nhân đã được xử lý
```

Nguồn đối chiếu phải phù hợp và được bảo vệ. Audit nằm ngay trong database bị restore có thể cũng quay về quá khứ; cần biết hệ thống lưu sự kiện/bằng chứng độc lập nào còn giữ thay đổi sau P0.

### 8.2. Restore không xóa token đã được gửi ra ngoài

Một access token có thể đang nằm ở client hoặc API. Với JWT được API kiểm tra cục bộ, việc thay database Keycloak không trực tiếp sửa nội dung token hay chính sách chấp nhận tại API đó.

Đây là hệ quả của cách kiểm chứng phân tán: cần xét chữ ký, issuer, audience, thời hạn và cơ chế thu hồi/kiểm tra trạng thái mà bên nhận thực sự dùng. RFC về revocation cũng phân biệt việc quản lý token với cách truyền đạt trạng thái thu hồi cho resource server; xem [RFC 7009: Implementation Note](https://www.rfc-editor.org/rfc/rfc7009#section-3).

Không hứa “restore xong mọi token sau nâng cấp đều vô hiệu”. Nếu cần rút quyền khẩn cấp, phải phối hợp tại các bên nhận theo thiết kế đã thử. Chỉ thay khóa cũng không phải công tắc thu hồi tức thời chung khi bên nhận có cache và quy tắc trust riêng.

### 8.3. Credential cũ không tự an toàn trở lại

Nếu password, client secret hoặc private key đã bị lộ, backup chứa nó không làm nó sạch. Cần kế hoạch rotate/revoke và cập nhật các bên liên quan.

Nếu credential bên ngoài đã đổi sau P0, bộ nguồn restore có thể không kết nối được. Việc khôi phục dịch vụ có thể cần cấp credential hiện hành hoặc mới, đồng thời ngăn hồi sinh giá trị đã thu hồi.

Các quyết định này làm rõ vì sao rollback danh tính cần cả chức năng và an ninh, không chỉ database start thành công.

## 9. Blue/green và hai database không loại bỏ bài toán trạng thái

### 9.1. Hai bộ server dùng chung database

Nếu blue và green cùng kết nối một database, migration bởi green có thể ảnh hưởng dữ liệu mà blue dùng. Đổi route về blue không đưa database trở lại trước đó.

Mô hình này chỉ được dùng trong phạm vi tương thích được hỗ trợ của cặp phiên bản/cấu hình. Màu của deployment và khả năng đổi load balancer không tạo ra một lớp cô lập dữ liệu.

### 9.2. Hai database độc lập

Một database clone có thể giúp diễn tập hoặc giữ trạng thái nguồn. Nhưng nếu cả hai phía chấp nhận ghi, dữ liệu có thể phân kỳ: cùng người dùng đổi password ở một bên, role bị thu hồi ở bên khác, hoặc client secret khác nhau.

Khi đổi route lại, cần giải thích bên nào là nguồn thẩm quyền và xử lý thay đổi ở bên kia thế nào. Không có phép merge tự động chung chỉ vì hai database đều xuất phát từ cùng một backup Keycloak.

Để dùng thiết kế này, cần kế hoạch ownership ghi, đồng bộ nếu có, cắt chuyển và kiểm chứng được hỗ trợ. Không coi một clone đã cũ là môi trường nguồn còn “đang cập nhật” nếu không có cơ chế tương ứng.

### 9.3. Cô lập nguồn ghi trong lúc phục hồi

Khi restore, phải ngăn node/job ngoài ý định nối vào và làm thay đổi database đang phục hồi. Xét cả autoscaling, Operator/GitOps reconciliation, scheduled job và automation, không chỉ những pod đang nhìn thấy.

Sau restore, xác nhận endpoint thực tế của từng thành phần trước khi mở. Một node đích vô tình khởi động lại và trỏ vào database nguồn vừa restore có thể khởi phát lại thay đổi mà nhóm vừa mất công loại bỏ.

## 10. Chọn sửa tiếp hay phục hồi

### 10.1. Dùng điều kiện đã đặt trước

| Tình trạng | Hướng cần đánh giá | Bằng chứng cần có |
|---|---|---|
| Chưa tác động dữ liệu, lỗi artifact/cấu hình | Dừng đích, tiếp tục bộ nguồn phù hợp | Xác nhận database còn nguyên và writers được kiểm soát |
| Đã migration, chưa mở traffic | Sửa tiếp hoặc restore P0 | Trạng thái migration, thời gian còn lại, mức tin cậy cách sửa |
| Đã nhận ghi mới, lỗi có thể sửa rõ ràng | Sửa tiếp có thể giảm mất dữ liệu | Cách sửa được hỗ trợ, phép thử và giới hạn thời gian |
| Dữ liệu mới có vấn đề nghiêm trọng hoặc cách sửa chưa rõ | Restore bộ sạch có thể phù hợp | Điểm phục hồi, tác động mất/hồi sinh trạng thái và khả năng restore |
| Có dấu hiệu xâm nhập | Phối hợp ứng cứu và phục hồi | Điểm sạch, bảo toàn bằng chứng, khóa/quyền cần thay |

Bảng giúp tổ chức cuộc đánh giá, không thay quyết định theo hoàn cảnh. Không có quy tắc “luôn roll forward” hay “luôn restore ngay” phù hợp mọi sự cố.

### 10.2. Đặt thời hạn quyết định từ thời gian phục hồi đã đo

Giả sử dịch vụ phải trở lại trước 22:00. Diễn tập cho thấy cần 25 phút restore, 15 phút kiểm chứng và 5 phút dự phòng. Khi đó thời điểm quyết định phục hồi muộn nhất theo các giả định này là 21:15.

```text
Mốc quyết định muộn nhất
= Mốc cần phục hồi dịch vụ
  - Thời gian restore và dựng bộ tương thích
  - Thời gian kiểm chứng/mở traffic
  - Dự phòng đã chọn
```

Nếu tiếp tục thử sửa đến 21:40 rồi mới bắt đầu restore, việc có backup không đủ giúp đạt mốc ban đầu. Các số đo phải bao gồm lấy quyền/khóa, dựng hạ tầng, đổi endpoint và đối chiếu an ninh cần thiết.

Thời hạn cần được cập nhật từ diễn tập đại diện cho dữ liệu production, thay vì chỉ đo restore một database nhỏ.

### 10.3. Chỉ định người quyết định và nguồn thông tin

Runbook cần biết ai có quyền chọn hướng xử lý, ai thực hiện database, ai kiểm tra Keycloak và ai xác nhận tích hợp/tenant quan trọng.

Người quyết định cần thấy trạng thái dữ liệu, thay đổi mới, thời gian còn lại và mức tin cậy từng phương án. Một báo cáo chỉ có CPU, log startup và trạng thái pod không đủ cho quyết định này.

## 11. Khung phục hồi có kiểm chứng

### 11.1. Trước khi bắt đầu

- Xác nhận lý do phục hồi và điểm dữ liệu được chọn.
- Kiểm soát mọi nguồn ghi, giữ bằng chứng của trạng thái lỗi phù hợp.
- Xác nhận backup/log chain, tính toàn vẹn và khả năng giải mã.
- Chốt bộ artifact/cấu hình/feature/provider tương thích.
- Xác định các thay đổi quyền, secret và trust phải đối chiếu.

Không ghi đè bản backup duy nhất bằng một snapshot mới chưa xác định được trạng thái. Chính sách giữ bằng chứng và backup cần được chuẩn bị trước sự cố.

### 11.2. Thực hiện theo runbook của engine và topology

Trình tự khái quát:

1. Cô lập đường ghi vào môi trường cần phục hồi.
2. Restore database tới đúng điểm đã chọn bằng cơ chế được hỗ trợ.
3. Dựng bộ nguồn và các phụ thuộc tương thích.
4. Kiểm tra kết nối thật sự tới database/endpoint đã chọn.
5. Đối chiếu thay đổi an ninh và trạng thái ngoài database.
6. Chạy phép thử bắt buộc trước khi mở lại traffic.
7. Theo dõi sau mở và ghi nhận tác động dữ liệu cần xử lý tiếp.

Đây không phải lệnh restore dùng chung. Runbook thực tế phải cụ thể hóa tên tài nguyên, quyền và điều kiện theo môi trường, đồng thời bảo vệ các giá trị nhạy cảm.

### 11.3. Tiêu chí mở lại nền tảng danh tính

| Khu vực | Điều phải chứng minh |
|---|---|
| Bộ phần mềm/dữ liệu | Đúng release, artifact, cấu hình và điểm restore |
| Truy cập | Hostname, proxy, TLS và endpoint đúng |
| Xác thực | Login, MFA và recovery đại diện hoạt động theo policy |
| Token/giao thức | OIDC/SAML, refresh/logout và trust phù hợp |
| Phân quyền | Role/group, quản trị ủy quyền và tenant isolation đúng |
| Thay đổi nhạy cảm | Quyền/credential đã thu hồi không bị hồi sinh ngoài ý định |
| Tích hợp | Federation, IdP, SMTP và automation khớp trạng thái hiện hành |
| Vận hành | Node mới/failover, quan sát và cảnh báo hoạt động |
| Dữ liệu chênh lệch | Phạm vi mất/đối chiếu được xác định và có người xử lý |

Không lấy “database restore completed” hoặc “health xanh” làm toàn bộ tiêu chí. Phục hồi cần kết luận về chức năng và quyền của các luồng đã cam kết.

## 12. Bài tập áp dụng

Một nhóm nâng Keycloak từ S lên T. Sau khi migration xong và mở traffic 20 phút, họ phát hiện một nhóm client SAML không đăng nhập được. Trong 20 phút đó đã có password được đổi, một tài khoản quản trị bị vô hiệu hóa và IdP ngoài xoay secret. Kế hoạch rollback chỉ ghi “đổi lại image S”; backup gần nhất nằm trước migration.

**Yêu cầu:** giải thích vì sao kế hoạch chưa đủ và cần thêm thông tin nào để chọn hướng xử lý.

**Hướng phân tích:**

1. Xác định schema/dữ liệu đã thay đổi và có đường tương thích nào được hỗ trợ; không đưa S vào database đã migration theo giả định.
2. Tìm nguyên nhân SAML và khả năng sửa tiếp trong thời hạn đã đặt.
3. Xác minh điểm backup, bộ nguồn, thời gian restore/kiểm chứng và tác động mất dữ liệu.
4. Kiểm kê password, quyền quản trị và các thay đổi khác sau điểm backup bằng nguồn đáng tin.
5. Nếu restore, bảo đảm tài khoản đã vô hiệu hóa không tự có quyền trở lại trước mở dịch vụ.
6. Đối chiếu secret IdP hiện hành; không kỳ vọng giá trị cũ trong backup còn được chấp nhận.
7. Đánh giá token/session tại Keycloak và các bên nhận, tránh lời hứa thu hồi tự động mọi trạng thái ngoài database.
8. Kiểm chứng cả SAML, OIDC, MFA, phân quyền và tenant có liên quan sau phương án đã chọn.

Một kế hoạch quay lại đáng tin cậy phải chỉ ra **bộ trạng thái sẽ phục hồi**, **những gì sẽ mất hoặc phải đối chiếu**, **thời gian thực hiện được** và **cách chứng minh an ninh sau phục hồi**. Giới hạn rollback sau thay đổi database không làm backup vô ích; nó buộc quyết định nâng cấp phải tính đến dữ liệu và quan hệ tin cậy ngay từ trước lần migration đầu tiên.