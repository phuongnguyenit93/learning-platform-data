# Quản lý client secret và thay thế an toàn

Client secret là thông tin xác thực của một confidential client với Keycloak. Nếu secret bị lộ, người giữ nó có thể thử xác thực như client đó tại các endpoint liên quan, trong giới hạn luồng và quyền đã cấu hình. Nếu thay secret mà không phối hợp với các ứng dụng sử dụng, hệ thống có thể ngừng đăng nhập, ngừng refresh token hoặc ngừng cấp token cho dịch vụ.

Vì vậy, quản lý secret cần bao gồm cả bảo vệ giá trị, cấp phát cho workload, xoay vòng, kiểm tra sau thay đổi và xử lý sự cố. Một lần bấm tạo secret mới chưa phải là một quy trình thay thế hoàn chỉnh.

Bài học thuộc chương **Đăng ký client**, áp dụng cho Keycloak như nền tảng danh tính tập trung. Các hướng dẫn dành cho nhiều loại backend và dịch vụ, không phụ thuộc ngôn ngữ lập trình hay framework bảo mật.

## 1. Client secret xác thực điều gì?

Client secret chứng minh bên gọi nắm thông tin xác thực được cấp cho client theo phương thức đã cấu hình. Nó không phải:

- Mật khẩu của một người dùng cuối.
- Khóa ký access token của realm.
- Bằng chứng người dùng đã thực hiện MFA.
- Quyền quản trị Keycloak tự động.
- Cơ chế mã hóa mọi token được phát.

Một client có thể dùng secret khi đổi authorization code, yêu cầu token bằng client credentials hoặc gọi endpoint cần xác thực client theo cấu hình. Quyền nghiệp vụ tiếp tục phụ thuộc role, scope, audience và chính sách của tài nguyên.

### 1.1. Chỉ dùng ở nơi giữ được bí mật

Secret của confidential client phải ở backend hoặc workload do tổ chức kiểm soát. Không đưa secret vào JavaScript, ứng dụng mobile hoặc bản cài desktop dưới dạng một giá trị dùng chung rồi dựa vào nó để xác thực client đáng tin cậy.

Nếu frontend trực tiếp thực hiện OIDC, public client với code flow và PKCE là mô hình phù hợp hơn việc nhúng secret. Nếu backend thực hiện giao thức, secret phải tiếp tục nằm ở backend.

### 1.2. Phương thức xác thực phải khớp cấu hình

Ví dụ với `client_secret_basic`, client gửi thông tin xác thực qua HTTP Basic tại endpoint phù hợp. Base64 không mã hóa bí mật; HTTPS vẫn cần thiết.

Với `client_secret_post`, secret nằm trong body theo phương thức được cấu hình và hỗ trợ. Không gửi secret qua query string. Dù dùng phương thức nào, log request, proxy và công cụ quan sát phải tránh ghi giá trị thật.

Nếu client dùng JWT được ký bằng private key, đó là vòng đời quản lý khóa khác. Thao tác regenerate shared secret không thay thế việc xoay private key.

## 2. Phạm vi ảnh hưởng khi secret bị lộ

Tác động phụ thuộc cấu hình của client:

| Cấu hình sử dụng | Khả năng cần đánh giá khi secret bị lộ |
|---|---|
| Client credentials và service account | Kẻ giữ secret có thể xin token theo danh tính máy với quyền được cấp |
| Authorization Code | Secret là một thành phần của việc đổi code; không đồng nghĩa tự biết code hoặc mật khẩu mọi người dùng |
| Refresh token khi luồng có sử dụng | Đánh giá việc có refresh token bị lộ cùng hay không và các điều kiện xác thực endpoint |
| Introspection/revocation nếu được sử dụng | Đánh giá quyền gọi và tác động trong phạm vi endpoint cho phép |
| Secret dùng chung cho nhiều workload | Khó xác định nguồn gọi và phạm vi hệ thống cần cập nhật |

Không kết luận lộ secret đồng nghĩa chiếm được mọi tài khoản. Cũng không coi secret là ít quan trọng chỉ vì client chủ yếu dùng code flow. Phải kiểm kê toàn bộ luồng, service account và quyền thực tế của client.

## 3. Quản lý vòng đời từ khi tạo client

### 3.1. Tạo và cấp phát

Dùng cơ chế sinh thông tin xác thực phù hợp của Keycloak hoặc quy trình đã được xác nhận. Không đặt secret ngắn, dễ đoán hoặc tái sử dụng mật khẩu con người.

Sau khi tạo, đưa giá trị tới hệ thống quản lý bí mật được tổ chức sử dụng. Workload cần được cấp quyền đọc theo danh tính và phạm vi môi trường. Không lấy repository, file tài liệu hoặc lịch sử chat làm nơi cấp phát chính thức.

### 3.2. Tách danh tính và môi trường

Ví dụ:

```text
catalog-sync-dev
catalog-sync-staging
catalog-sync-prod
```

Mỗi môi trường có thông tin xác thực riêng. Các workload khác quyền hoặc khác chủ sở hữu cũng nên cân nhắc client riêng.

Một secret dùng cho nhiều dịch vụ có thể giảm số cấu hình ban đầu nhưng làm tăng phạm vi ảnh hưởng và khó thay thế. Nếu không biết còn ai dùng secret, chưa có đủ thông tin để lên lịch thu hồi an toàn.

### 3.3. Theo dõi bằng metadata

Nên quản lý:

- Client ID, realm và môi trường.
- Chủ sở hữu ứng dụng và người chịu trách nhiệm vận hành.
- Phương thức xác thực.
- Các workload đang sử dụng.
- Phiên bản bí mật trong secret manager.
- Thời điểm tạo, thay thế và hạn áp dụng nếu chính sách có quy định.
- Trạng thái rollout và kết quả kiểm tra.

Không cần ghi giá trị secret vào bảng kiểm kê. Mã phiên bản và tham chiếu kho bí mật thường đủ cho điều phối.

## 4. Lưu trữ và sử dụng trên workload

Secret manager hoặc cơ chế bí mật của hạ tầng giúp kiểm soát cấp phát, nhưng ứng dụng vẫn cần sử dụng đúng.

Cần kiểm tra:

- Secret được nạp khi khởi động hay có cơ chế tải lại?
- Giá trị đang ghim vào một phiên bản cố định hay tham chiếu phiên bản hiện hành?
- Worker, cron job và tiến trình chạy lâu có cùng cơ chế cập nhật không?
- Có cache thông tin xác thực trong bộ nhớ không?
- Log lỗi, debug endpoint hoặc crash dump có thể chứa giá trị không?

Thay một giá trị trong secret manager không bảo đảm mọi process đang chạy đã đổi theo. Biến môi trường của tiến trình thường không tự thay đổi chỉ vì nguồn cấu hình bên ngoài đã được cập nhật. Có thể cần tải lại cấu hình hoặc rollout instance.

Một kiểm tra API thành công bằng access token cũ cũng không chứng minh workload đang dùng secret mới: ứng dụng có thể chưa cần xin token lại.

## 5. Thay secret, thu hồi secret và thu hồi token là ba việc khác nhau

| Thao tác | Tác động chính | Điều không được suy ra tự động |
|---|---|---|
| Tạo secret mới | Tạo thông tin xác thực thay thế theo cơ chế của phiên bản/chính sách | Secret cũ chắc chắn vẫn hợp lệ hoặc chắc chắn đã mất hiệu lực |
| Hết hạn/thu hồi secret cũ | Ngăn tiếp tục xác thực bằng secret đó theo phạm vi áp dụng | Mọi access token đã cấp đều bị xóa hoặc mất chữ ký |
| Kết thúc phiên hoặc xử lý refresh token | Giới hạn khả năng tiếp tục phiên/cấp token theo cơ chế tương ứng | Mọi API xác minh JWT cục bộ biết ngay thay đổi |
| Thu hồi khả năng truy cập tại tài nguyên | Chặn truy cập theo thiết kế của API hoặc điểm thực thi | Thay thế nhu cầu bảo vệ thông tin xác thực client |

Access token đã ký không tự thay đổi khi secret được xoay vòng. Nếu API chỉ xác minh JWT cục bộ, token cũ có thể còn được chấp nhận tới khi hết hạn hoặc cơ chế thu hồi bổ sung có hiệu lực.

Khi có refresh token, tác động sau rotation còn phụ thuộc luồng, phương thức xác thực và kiểm tra của endpoint. Cần thử hành vi thực tế; không giả định thay secret luôn hủy mọi refresh token hoặc không ảnh hưởng tới chúng.

## 6. Hai mô hình thay thế chính

### 6.1. Có giai đoạn chồng lấn

Trong một cấu hình hỗ trợ secret rotation với thời gian chuyển tiếp, secret mới được chấp nhận trong khi secret trước đó còn hợp lệ trong phạm vi và thời gian đã định.

```text
Trước thay thế:
  S_old hợp lệ

Giai đoạn chuyển tiếp:
  S_new hợp lệ
  S_old còn hợp lệ có giới hạn

Sau hoàn tất:
  S_new hợp lệ
  S_old bị thu hồi hoặc hết hạn
```

Một số phiên bản/cấu hình Keycloak có cơ chế secret rotation thông qua client policy và các thiết lập liên quan. Khả năng giữ rotated secret, thời hạn và cách thực thi phải được xác nhận trên phiên bản đang vận hành.

Không mặc định nút regenerate luôn tạo ra giai đoạn hai secret. Cũng không mặc định có thể giữ số lượng secret cũ tùy ý; một lần rotation tiếp theo có thể tác động đến cửa sổ chuyển tiếp đang tồn tại.

### 6.2. Không có giai đoạn chồng lấn

Nếu tạo secret mới làm secret cũ mất hiệu lực ngay, cần phối hợp việc đổi ở Keycloak và tất cả consumer. Có thể cần cửa sổ bảo trì hoặc thiết kế thay thế khác.

Không thể bảo đảm không gián đoạn chỉ bằng việc đổi giá trị nhanh trên hai hệ thống. Vẫn có khoảng thời gian một bên dùng thông tin cũ còn bên kia chỉ chấp nhận thông tin mới.

Các lựa chọn cần cân nhắc theo kiến trúc:

- Cửa sổ bảo trì ngắn, có kiểm soát và tiêu chí phục hồi rõ ràng.
- Bổ sung cơ chế rotation có chồng lấn nếu phiên bản và chính sách hỗ trợ.
- Chuyển có kế hoạch sang một client mới với danh tính, quyền và audience được kiểm tra riêng.

Client mới không phải bản thay secret trong suốt: Client ID, service account, giá trị liên quan trong token và các policy có thể thay đổi. Không sao chép toàn bộ quyền cũ sang client mới mà không rà soát.

## 7. Chuẩn bị một lần rotation định kỳ

Trước thay đổi, lập danh sách consumer đầy đủ:

```text
Client: catalog-sync-prod
Consumer:
- worker thường trực: 6 instance
- tác vụ định kỳ: chạy mỗi đêm
- công cụ khôi phục do đội vận hành quản lý
Phương thức xác thực: client_secret_basic
API đích: course-api
```

Kiểm tra thêm:

1. Có cơ chế chồng lấn thật sự không?
2. Secret hiện tại và rotated secret có thời hạn nào?
3. Workload nạp lại giá trị bằng cách nào?
4. Tác vụ ít chạy sẽ được kiểm tra ra sao trước khi thu hồi secret cũ?
5. Ai có quyền tạo, đọc và thu hồi secret?
6. Nếu phản hồi tạo secret bị mất, khôi phục trạng thái bằng cách nào?
7. Tiêu chí nào cho phép kết thúc chuyển tiếp?

Chỉ một bộ điều phối hoặc người chịu trách nhiệm thực hiện thao tác sinh secret trong cùng đợt. Hai tiến trình cùng regenerate có thể khiến rollout dùng các thế hệ khác nhau.

## 8. Runbook thay thế có chồng lấn

### Bước 1: Xác nhận trạng thái và chính sách

Đối chiếu đúng realm, Client ID và mã nội bộ của client. Xác nhận cơ chế chồng lấn trên môi trường thử nghiệm tương đương trước khi áp dụng production.

Ghi nhận phiên bản bí mật hiện tại bằng metadata, không chép giá trị vào biên bản.

### Bước 2: Tạo secret mới và lưu ngay vào kho bí mật

Thực hiện bằng giao diện hoặc API được hỗ trợ. Xử lý phản hồi qua đường bảo mật để lưu secret mới, tránh in response ra log CI hoặc terminal được thu thập lịch sử tập trung.

Không tạo secret mới rồi gửi qua nhiều kênh thủ công cho từng đội. Dùng cùng một phiên bản được quản lý để mọi consumer có thể đối chiếu.

### Bước 3: Xác nhận secret mới hoạt động

Dùng một consumer kiểm thử hoặc canary để thực hiện xác thực client thật và xin token mới theo luồng thích hợp. Kiểm tra token đúng issuer, audience và quyền.

Nếu thiết kế yêu cầu chồng lấn, xác nhận secret cũ vẫn được chấp nhận trong cửa sổ đã định, bằng phương pháp kiểm thử được kiểm soát. Không suy ra điều đó chỉ từ một nhãn giao diện.

### Bước 4: Rollout các consumer

Cập nhật tham chiếu secret hoặc triển khai lại workload theo cơ chế nạp cấu hình. Theo dõi từng nhóm instance và tác vụ định kỳ.

```mermaid
sequenceDiagram
    participant O as Điều phối rotation
    participant K as Keycloak
    participant S as Kho bí mật
    participant W as Các workload
    O->>K: Tạo secret mới theo chính sách chồng lấn
    K-->>O: Kết quả có thông tin xác thực mới
    O->>S: Lưu phiên bản mới qua kênh bảo mật
    O->>W: Rollout hoặc tải lại cấu hình
    W->>S: Đọc phiên bản được chỉ định
    W->>K: Xác thực và cấp token mới
    W-->>O: Trạng thái và metadata kiểm tra
    O->>K: Thu hồi rotated secret khi đủ điều kiện
    O->>K: Kiểm tra secret cũ bị từ chối
```

Sơ đồ mô tả điều phối, không hàm ý Keycloak và secret manager có chung một giao dịch cơ sở dữ liệu.

### Bước 5: Kiểm tra tất cả consumer đã chuyển

Không chỉ kiểm tra dịch vụ đang có lưu lượng. Một cron job chưa chạy trong đợt thay thế có thể vẫn mang secret cũ.

Bằng chứng nên bao gồm phiên bản secret mà workload đã nạp, thời điểm xác thực/cấp token mới và kết quả hành động cần quyền. Nếu telemetry không phân biệt được thế hệ secret ở phía Keycloak, dùng metadata từ workload và kiểm thử có kiểm soát thay vì suy đoán.

### Bước 6: Thu hồi hoặc kết thúc hiệu lực secret cũ

Khi mọi consumer đã chuyển và tiêu chí đạt, thu hồi rotated secret theo cơ chế được hỗ trợ hoặc xác nhận nó hết hạn đúng chính sách.

Giai đoạn chồng lấn nên hữu hạn. Nếu để secret cũ hợp lệ vô thời hạn, quá trình mới chỉ thêm một thông tin xác thực chứ chưa hoàn tất thay thế.

### Bước 7: Kiểm tra sau thu hồi

Xác nhận:

- Secret mới vẫn xác thực được.
- Secret cũ bị từ chối ở endpoint và ngữ cảnh cần kiểm tra.
- Các instance và tác vụ nền không tăng lỗi xác thực.
- API vẫn thực thi đúng quyền.
- Không có consumer được phát hiện muộn đang dùng phiên bản cũ.

## 9. Runbook khi không có chồng lấn

Nếu môi trường không hỗ trợ hoặc không được cấu hình giữ secret trước đó:

1. Chọn thời điểm và phạm vi gián đoạn đã được chấp thuận theo quy trình vận hành.
2. Chuẩn bị sẵn cơ chế rollout và nơi lưu phiên bản mới.
3. Tạm dừng hoặc kiểm soát các tác vụ có thể lỗi giữa chừng nếu cần.
4. Regenerate secret tại đúng client.
5. Lưu và triển khai phiên bản mới tới consumer.
6. Buộc thực hiện cấp token mới theo cách kiểm soát, không chỉ dùng token cache.
7. Khôi phục lưu lượng hoặc tác vụ, theo dõi lỗi và đối chiếu các lần retry.

Kế hoạch phục hồi không nên mặc định có thể đặt lại đúng secret cũ hoặc secret cũ vẫn được chấp nhận. Khả năng đó phụ thuộc phiên bản, quyền và phương thức quản lý thông tin xác thực. Trong nhiều trường hợp, hướng xử lý là hoàn tất rollout secret mới.

Nếu tổ chức yêu cầu không gián đoạn, cần giải quyết khả năng chuyển tiếp trong thiết kế trước đợt thay thế, thay vì hứa một thứ tự thao tác thủ công sẽ loại bỏ mọi khoảng lỗi.

## 10. Thao tác qua Admin Console và Admin REST API

### 10.1. Admin Console

Chọn đúng realm và client, xác nhận client authentication và phương thức credential đang dùng. Với shared secret, khu vực credential thường cung cấp thao tác xem hoặc tạo lại theo quyền và phiên bản.

Trước khi chọn regenerate, xác nhận rõ hành vi với secret đang sử dụng: mất hiệu lực ngay hay trở thành rotated secret có thời hạn. Không thử thao tác trên production để khám phá hành vi này.

### 10.2. Tra cứu đúng mã client

Các ví dụ sau chỉ minh họa hình dạng API. Không thực hiện nguyên trạng và không đưa giá trị thật vào tài liệu.

```http
GET /admin/realms/{realm}/clients?clientId=catalog-sync-prod HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Xác nhận kết quả và lấy `id` nội bộ cho `{client-uuid}`. Không dùng Client ID thay cho mã nội bộ ở endpoint yêu cầu mã nội bộ.

### 10.3. Đọc hoặc tạo lại secret

Đọc thông tin secret khi được phân quyền:

```http
GET /admin/realms/{realm}/clients/{client-uuid}/client-secret HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Tạo lại secret:

```http
POST /admin/realms/{realm}/clients/{client-uuid}/client-secret HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Phản hồi có thể chứa thông tin xác thực nhạy cảm. Công cụ phải đưa giá trị tới nơi cần thiết mà không in toàn bộ response vào log.

### 10.4. Rotated secret khi phiên bản/cấu hình hỗ trợ

Một số phiên bản cung cấp endpoint riêng cho secret trước đó:

```http
GET /admin/realms/{realm}/clients/{client-uuid}/client-secret/rotated HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Thu hồi rotated secret theo khả năng endpoint:

```http
DELETE /admin/realms/{realm}/clients/{client-uuid}/client-secret/rotated HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

Sự tồn tại của endpoint không chứng minh realm đã có chính sách chồng lấn như mong muốn. Cần kiểm tra phiên bản, client policy, thời hạn và hành vi xác thực thực tế.

### 10.5. Không retry regenerate một cách mù quáng

POST tạo lại secret là thao tác thay đổi trạng thái. Nếu bị timeout, có thể Keycloak đã tạo secret mới nhưng phản hồi bị mất. Gửi lại có thể tạo thêm một thế hệ và tác động đến secret đang chuyển tiếp.

Cần đọc lại trạng thái bằng quyền phù hợp và đối soát với sổ điều phối trước khi quyết định tiếp tục. Nếu hai bên không có chung giao dịch, thiết kế phải xử lý được trạng thái tạo thành công nhưng chưa lưu được vào secret manager.

## 11. Thay secret khi có nhiều instance và nhiều vùng

Một client có thể được dùng bởi nhiều instance hoặc workload ở nhiều vùng. Đợt rotation phải bao phủ toàn bộ consumer, không chỉ cụm vừa triển khai.

Cần xét:

- Instance lâu không khởi động lại.
- Worker chỉ chạy khi có hàng đợi.
- Job định kỳ ít chạy.
- Môi trường phục hồi thảm họa.
- Cấu hình được ghim vào phiên bản secret cũ.
- Cache token khiến lỗi secret chưa lộ ra ngay.

Trạng thái rollout nên theo dõi theo nhóm consumer:

| Consumer | Phiên bản cần dùng | Đã nạp phiên bản mới? | Đã xin token mới? |
|---|---|---|---|
| Worker vùng A | `credential-v2` | Có/Không | Có/Không |
| Worker vùng B | `credential-v2` | Có/Không | Có/Không |
| Job ban đêm | `credential-v2` | Có/Không | Có/Không |
| Công cụ khôi phục | `credential-v2` | Có/Không | Có/Không |

Các giá trị phiên bản là metadata, không phải secret. Thu hồi secret cũ khi đã có bằng chứng đủ theo quy trình, không chỉ khi deployment mới báo healthy.

## 12. Xử lý sự cố lộ secret

Rotation định kỳ và xử lý lộ secret có mục tiêu thời gian khác nhau. Khi đã xác nhận lộ, cửa sổ cho phép secret cũ tiếp tục hoạt động cần được quyết định theo mức độ tác động, không mặc định giữ dài như lịch bảo trì.

Quy trình tham khảo:

1. Xác định đúng client, realm, môi trường và phạm vi thông tin đã lộ.
2. Kiểm kê luồng, service account và quyền có thể bị sử dụng.
3. Thu hồi hoặc vô hiệu hóa thông tin xác thực bị lộ theo quy trình ứng phó.
4. Cấp phát và rollout thông tin thay thế qua đường được kiểm soát.
5. Đánh giá token đã được cấp, phiên và khả năng truy cập tại API.
6. Kiểm tra log cấp token và hành động nghiệp vụ liên quan.
7. Xóa nguyên nhân lộ khỏi mã nguồn, pipeline, log hoặc endpoint cấu hình.

Nếu secret đã vào bundle công khai hoặc lịch sử repository, chỉ xóa khỏi phiên bản hiện tại chưa làm nó bí mật trở lại. Cần thay thông tin xác thực và xử lý các artifact theo quy trình của hệ thống.

Không đổi khóa ký token của toàn realm chỉ để thay client secret. Đây là hai loại khóa với phạm vi ảnh hưởng khác nhau. Nếu cần chặn token đã cấp, dùng biện pháp thu hồi hoặc thực thi tại tài nguyên phù hợp với sự cố.

## 13. Chẩn đoán lỗi sau rotation

| Hiện tượng | Điểm cần kiểm tra |
|---|---|
| Một số instance báo lỗi xác thực | Consumer chưa tải lại secret, sai phiên bản hoặc rollout chưa đủ |
| API vẫn chạy nhưng cấp token mới thất bại | Token cache còn hạn đang che lỗi thông tin xác thực |
| Job chỉ lỗi vào đêm hôm sau | Tác vụ định kỳ chưa được kiểm thử trong đợt rollout |
| Secret mới dùng được ở một công cụ nhưng không ở ứng dụng | Phương thức xác thực, mã hóa, ký tự xuống dòng hoặc cách nạp giá trị |
| Secret cũ vẫn dùng được sau đợt thay thế | Rotated secret còn hạn hoặc bước thu hồi chưa hoàn tất |
| Cả hai secret đều thất bại | Sai client/realm, phương thức không khớp, trạng thái client hoặc một đợt regenerate khác |
| Có nhiều thế hệ ngoài dự kiến | Điều phối đồng thời hoặc retry thao tác không có kiểm soát |
| Client xác thực được nhưng API trả 403 | Role, scope, audience hoặc điều kiện tài nguyên, không nhất thiết do secret |

Không bật log toàn bộ request body để sửa một lỗi `invalid_client`. Đối chiếu metadata, endpoint và phương thức xác thực; nếu cần kiểm tra sâu, giữ dữ liệu nhạy cảm trong công cụ và phạm vi được bảo vệ.

## 14. Kiểm thử một quy trình thay thế

Trước production, dùng client thử nghiệm với cấu hình tương đương:

1. Xác thực bằng secret hiện tại và phát token mới.
2. Tạo secret mới theo đúng chính sách dự kiến.
3. Xác nhận secret mới hoạt động.
4. Xác nhận hành vi của secret cũ trong giai đoạn chuyển tiếp.
5. Rollout nhiều consumer với cơ chế nạp cấu hình thật.
6. Kiểm tra một consumer chưa cập nhật để thấy lỗi đúng như dự kiến.
7. Thu hồi hoặc chờ hết hạn secret cũ theo chính sách.
8. Xác nhận secret cũ bị từ chối và secret mới vẫn hoạt động.
9. Kiểm tra riêng access token đã phát trước rotation để hiểu giới hạn thu hồi.
10. Thử tình huống timeout hoặc lỗi lưu secret manager bằng môi trường kiểm soát.

Không thử lại thao tác có thể sinh secret mới trên production chỉ để xác minh tài liệu. Cần một runbook đã được kiểm chứng và một đầu mối điều phối rõ ràng.

## 15. Tiêu chí hoàn tất

Một đợt thay thế client secret được coi là hoàn tất khi:

- Đúng client và đúng môi trường đã được xử lý.
- Secret mới được lưu và cấp phát qua cơ chế quản lý bí mật.
- Tất cả consumer trong phạm vi đã nạp và xác thực bằng phiên bản mới.
- Secret cũ đã mất hiệu lực theo chính sách, không chỉ bị bỏ khỏi file cấu hình.
- Các luồng cần thiết và quyền tại API vẫn hoạt động đúng.
- Những token/phiên có liên quan đã được xử lý theo yêu cầu của đợt thay thế.
- Có đủ metadata và bằng chứng kiểm tra, không lưu dư thừa giá trị bí mật.

Quản lý client secret là quản lý một danh tính ứng dụng trong suốt vòng đời vận hành. Sinh secret mạnh chỉ là điểm bắt đầu; thay thế an toàn đòi hỏi hiểu khả năng chuyển tiếp của Keycloak, cách consumer nhận cấu hình và sự khác biệt giữa thông tin xác thực client với token đã được phát hành.