# Audit các thay đổi quản trị cùng người khởi tạo

Khi một quyền bị cấp nhầm, một client đổi redirect URI hoặc một IdP bị thay cấu hình, đội vận hành cần biết ai đã thực hiện, tác động đến tài nguyên nào, lúc nào và kết quả ra sao. Chỉ biết trạng thái cấu hình hiện tại không đủ giải thích lịch sử dẫn đến trạng thái đó.

Keycloak có **admin events** để ghi nhận hoạt động quản trị qua những giao diện được hỗ trợ. Muốn biến các sự kiện này thành dấu vết điều tra hữu ích, cần phân biệt actor với target, hiểu quyền hạn của bằng chứng và nối được danh tính máy với người khởi tạo ở những hệ thống gọi thay.

Bài học tham chiếu Keycloak 26.8.2, áp dụng cho quản trị thủ công, CLI, pipeline và portal đa nền tảng, không phụ thuộc Java hoặc Spring.

## 1. Một bản ghi audit cần trả lời những câu hỏi nào?

| Câu hỏi | Dữ liệu cần có |
|---|---|
| Thay đổi ở đâu? | Môi trường, deployment/cụm, realm và tenant liên quan nếu có |
| Danh tính nào gọi thao tác? | User/service account, auth realm, client và nguồn kết nối |
| Con người hoặc tiến trình nào khởi tạo? | Actor từ portal, pipeline run hoặc tác vụ tự động đã được xác thực |
| Tài nguyên nào bị tác động? | Loại tài nguyên, ID/đường dẫn và mapping tên tại thời điểm đó |
| Thao tác gì? | Loại thao tác, request hoặc diff đã được giới hạn |
| Khi nào? | Thời điểm sự kiện và thời điểm hệ thống audit nhận được |
| Kết quả gì? | Thành công, lỗi, trạng thái chưa xác định và bằng chứng đối chiếu |
| Vì sao? | Mã thay đổi hoặc lý do theo quy trình, nếu hệ thống có quản lý |

Không phải mọi trường này đều do Keycloak tự sinh. Lý do nghiệp vụ, ticket, người bấm nút ở portal hoặc phiên bản cấu hình triển khai thường thuộc hệ thống điều phối bên ngoài.

Cần ghi nguồn của từng dữ liệu thay vì ghép mọi thứ thành một bản ghi trông như đều là thông tin gốc của Keycloak.

## 2. Phân biệt admin events với các nguồn quan sát khác

| Nguồn | Điều nó giúp chứng minh | Giới hạn |
|---|---|---|
| Admin events | Thao tác quản trị được endpoint ghi nhận | Không tự là lịch sử mọi thay đổi ngoài API được hỗ trợ |
| User/authentication events | Đăng nhập, cấp token hoặc hoạt động xác thực tương ứng | Không thay admin event cho thay đổi cấu hình |
| HTTP access log | Request, nguồn và mã HTTP theo cấu hình log | Có thể không có actor hoặc nội dung thay đổi đủ chi tiết |
| Audit portal/pipeline | Người khởi tạo, run, ý định và kết quả điều phối | Cần liên kết đúng với thao tác thật tại Keycloak |
| Snapshot/diff cấu hình | Trạng thái được ghi nhận trước hoặc sau | Không tự xác định ai đã sửa và có thể không nhất quán nguyên tử |
| Log/audit ứng dụng | Tác động nghiệp vụ sau thay đổi quyền | Không thay lịch sử quản trị danh tính |

Không mặc định mọi lần đọc GET, mọi thao tác ở endpoint khác hoặc mọi sửa đổi trực tiếp database đều có admin event tương ứng. Cần kiểm chứng độ bao phủ của những đường quản trị đang dùng.

Nếu một thay đổi không xuất hiện, các khả năng gồm chưa bật lưu, đã bị xóa/hết thời gian giữ theo cơ chế áp dụng, pipeline thu thập lỗi hoặc thao tác đi qua đường không được thu thập. “Không thấy event” chưa đủ kết luận không có thay đổi.

## 3. Bật audit trước khi có sự cố

Trong cấu hình Events của realm, mở phần Admin events settings và bật **Save events**. Đánh giá riêng tùy chọn **Include representation** tùy yêu cầu và dữ liệu có thể xuất hiện.

Keycloak mô tả Admin Console thực hiện các thao tác bằng REST interface và admin events ghi nhận những lời gọi quản trị tương ứng. Quy trình cấu hình được trình bày trong [Auditing admin events](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_admin_events).

### 3.1. Lưu trong Keycloak và chuyển ra kho tập trung là hai lớp

Việc event xuất hiện trong Admin Console không tự chứng minh hệ thống log tập trung đã nhận và lập chỉ mục nó. Nếu dùng listener/logging hoặc tiến trình đọc API, cần kiểm chứng đường thu thập riêng.

Ngược lại, có log máy chủ không bảo đảm admin event đã được lưu để truy vấn lại qua API. Cần biết rõ những đường đang được bật và chúng phục vụ mục đích nào.

Trong triển khai nhiều realm, cấu hình audit phải được quản lý theo phạm vi realm. Không kiểm tra một realm thử rồi kết luận production hoặc những realm mới tạo đều đã có cùng thiết lập.

### 3.2. Kiểm chứng bằng thao tác ít ảnh hưởng

Trên môi trường phù hợp, dùng một danh tính thử có quyền giới hạn để sửa một thuộc tính không nhạy cảm của đối tượng thử, rồi đọc lại event và dữ liệu đích.

Kiểm tra actor, realm, resource path, operation, thời gian và representation nếu được bật. Thử thêm một thao tác bị từ chối để xem nguồn nào ghi nhận nó. Không giả định mọi failure ở lớp proxy, xác thực hoặc phân quyền đều tạo cùng một admin event.

## 4. Đọc đúng actor và tài nguyên đích

Trong AdminEventRepresentation, những trường quan trọng gồm `time`, `realmId`, `authDetails`, `operationType`, `resourceType`, `resourcePath`, `representation` và `error` theo phiên bản. `authDetails` có thể chứa realm, client, user và IP của ngữ cảnh xác thực. Schema được mô tả trong [Admin REST API representations](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_admineventrepresentation).

| Dữ liệu | Cách hiểu |
|---|---|
| `realmId` của event | Realm có thao tác/tài nguyên đang được ghi nhận |
| `authDetails.realmId` | Ngữ cảnh realm của danh tính quản trị |
| `authDetails.userId` | Danh tính quản trị đã xác thực thực hiện lời gọi |
| `authDetails.clientId` | Client liên quan ngữ cảnh xác thực; cần hiểu kiểu định danh theo output thực tế |
| `resourcePath` | Tài nguyên hoặc thao tác đích, thường chứa ID nội bộ |
| `operationType` | Loại thao tác quản trị được ghi nhận |
| `error` | Thông tin lỗi khi nguồn event có ghi nhận |

### 4.1. User trong authDetails không nhất thiết là user bị sửa

Nếu quản trị viên Lan sửa role của Bình, actor là Lan; target là Bình hoặc quan hệ role mapping của Bình. Tìm event với `authUser=Binh` không phải cách tìm mọi lần người khác thay đổi tài khoản Bình.

Trong quản trị từ master realm sang realm khác, auth realm và realm bị tác động cũng có thể khác nhau. Giữ cả hai để tránh ghép sai danh tính có cùng tên hoặc ID trong những ngữ cảnh khác.

### 4.2. Tên hiển thị không thay ID lịch sử

Client, user, group hoặc organization có thể đổi tên, bị xóa rồi tạo lại. Cần lưu định danh và mapping tên tại thời điểm quan sát khi điều tra yêu cầu điều đó.

Không lấy tên hiện tại rồi ghi ngược vào mọi event cũ như thể tên đó đã luôn tồn tại. Dữ liệu enrichment phải phân biệt “tên tại thời điểm event” với “tên tra cứu hiện tại”.

## 5. Người gọi API và người khởi tạo có thể khác nhau

### 5.1. Thao tác trực tiếp của quản trị viên

Khi người quản trị dùng danh tính riêng trên Admin Console hoặc CLI, actor trong ngữ cảnh xác thực có thể liên kết trực tiếp với người đó. Tuy nhiên vẫn phải phân biệt danh tính sử dụng credential với con người thực tế: tài khoản dùng chung hoặc credential bị lộ làm giảm khả năng quy trách nhiệm.

Vì vậy tài khoản quản trị cá nhân, MFA phù hợp và quản lý phiên là một phần của chất lượng audit, không chỉ là biện pháp ngăn truy cập.

### 5.2. Portal dùng service account gọi thay

Giả sử Lan đăng nhập portal nội bộ để mời thành viên. Portal dùng `tenant-admin-automation` gọi Admin REST API. Keycloak thấy danh tính máy đã xác thực, không tự biết người bấm nút là Lan.

Cần giữ hai lớp:

```text
Actor nghiệp vụ đã xác thực: Lan tại portal
Actor gọi Keycloak: service account tenant-admin-automation
```

Portal phải ghi actor từ session/token đã xác minh, target, tenant, request/run ID và kết quả. Không nhận header `X-Requested-By` do caller tự đặt rồi xem nó là bằng chứng người khởi tạo.

Cũng không thêm một query parameter tên người dùng vào request Keycloak rồi giả định admin event sẽ tự ghi nó như actor chuẩn. Bổ sung metadata và liên kết audit phải dựa trên cơ chế thật đã được kiểm chứng.

### 5.3. Pipeline và công việc tự động

Một service account có thể chạy theo lịch hoặc theo một pipeline do người kích hoạt. Lưu run ID, phiên bản kế hoạch/cấu hình và nguồn kích hoạt đáng tin khi có.

Không gán tên người sở hữu service account thành người thực hiện mọi thay đổi. Nếu không xác định được con người cho một lần chạy tự động, ghi rõ đây là tác vụ theo lịch hoặc actor chưa xác định ở lớp đó.

## 6. Representation không tự là diff trước và sau

`Include representation` giúp lưu JSON gửi qua Admin REST API theo cơ chế endpoint. Nó không mặc định tạo một bản chụp đầy đủ trước thay đổi và một bản chụp đầy đủ sau thay đổi.

Ví dụ một request chỉ gửi một field không mô tả toàn bộ trạng thái tài nguyên. Một operation thay role mapping cũng có thể có cấu trúc khác với representation của user. Không suy ra mọi field thiếu trong event đều đã bị xóa.

### 6.1. Khi cần before/after

Một controller hoặc quy trình triển khai có thể ghi:

1. Những field liên quan đã đọc trước thao tác.
2. Desired change đã được giới hạn và che dữ liệu nhạy cảm.
3. Kết quả request.
4. Trạng thái đọc lại sau thao tác.

Cần ghi rõ đây là bằng chứng bổ sung của controller. Một cặp GET trước/GET sau không tự là snapshot nguyên tử nếu có người khác sửa xen giữa. Chỉ sử dụng cơ chế version/conditional update khi endpoint thật sự hỗ trợ; nếu không, nêu giới hạn cạnh tranh của kết luận.

### 6.2. Giới hạn dữ liệu nhạy cảm và kích thước

Representation có thể chứa dữ liệu cá nhân, thuộc tính cấu hình và giá trị nhạy cảm tùy thao tác. Không mặc định mọi secret đã được che hoàn hảo trong mọi nguồn và mọi phiên bản.

Loại bearer token, credential và dữ liệu không cần thiết trước khi đưa sang kho quan sát khi thiết kế cho phép. Việc che ở log agent không xóa bản gốc nếu bản đó đã được lưu trong database Keycloak; cần đánh giá từng điểm lưu.

Nếu representation bị giới hạn độ dài hoặc không được thu, báo cáo phải thể hiện thiếu nội dung. Không coi một field trống hoặc bị cắt như bằng chứng request không có thay đổi đáng kể.

## 7. Chuẩn hóa bản ghi và giữ nguồn dữ liệu rõ ràng

Ví dụ sau là schema do hệ thống audit thiết kế, không phải JSON nguyên gốc của Keycloak:

```json
{
  "event_time": "2026-11-30T03:00:00.120Z",
  "ingested_at": "2026-11-30T03:00:00.850Z",
  "source": "keycloak-admin-event",
  "environment": "production",
  "target_realm": "learning-prod",
  "source_operation_type": "UPDATE",
  "target_resource_path": "clients/client-internal-id-41",
  "authenticated_actor": {
    "kind": "service-account",
    "realm": "learning-prod",
    "user_id": "service-account-user-id-82",
    "client_reference": "deployment-client-reference"
  },
  "initiator": {
    "source": "deployment-pipeline",
    "subject": "operator-id-7c12",
    "run_id": "deployment-481"
  },
  "correlation": {
    "confidence": "linked-by-trusted-controller-record",
    "request_reference": "request-481-client-update"
  },
  "result": "recorded-success",
  "representation_handling": "selected-fields-only"
}
```

Nếu pipeline chưa có bằng chứng liên kết tin cậy, không điền một initiator giả chỉ vì hai sự kiện gần nhau về thời gian. Có thể để trống và ghi giới hạn đối chiếu.

Giữ bản gốc ở phạm vi được bảo vệ khi chính sách yêu cầu; bản chuẩn hóa phục vụ tìm kiếm không được âm thầm thay đổi nghĩa của trường gốc.

### 7.1. Event time và ingestion time khác nhau

Collector có thể gửi muộn sau gián đoạn, khiến event cũ xuất hiện mới trên dashboard. Cần dùng đúng trường thời gian khi điều tra.

Đồng bộ đồng hồ giúp đối chiếu, nhưng hai event có cùng timestamp ở hai node không chứng minh thứ tự tuyệt đối. Với thao tác đồng thời, cần thêm ID, sequence trong đúng phạm vi hoặc bằng chứng từ controller nếu có.

### 7.2. Request ID không tự xuất hiện trong mọi event

Một gateway có trace ID không có nghĩa admin event luôn sao chép trace đó. Cần kiểm chứng cách truyền và ghi ở từng thành phần.

Event ID, HTTP request ID, pipeline run ID và token ID là các định danh khác nhau. Chỉ nối chính xác khi có khóa chung đã xác nhận; nếu chỉ cùng actor, target và thời gian, kết quả là đối chiếu theo bối cảnh với mức tin cậy tương ứng.

## 8. Truy vấn admin events bằng API

Ví dụ đọc các event có actor cụ thể trong realm đích:

```bash
curl --silent --show-error --fail-with-body --get \
  'https://identity.example.org/admin/realms/learning-prod/admin-events' \
  --header "Authorization: Bearer ${AUDIT_READER_TOKEN}" \
  --data-urlencode 'authUser=<AUTHENTICATED_ACTOR_USER_ID>' \
  --data-urlencode 'dateFrom=2026-11-30' \
  --data-urlencode 'direction=asc' \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=100'
```

Thay placeholder bằng ID actor phù hợp. Token reader có quyền đọc cần thiết trong phạm vi, không cần quyền xóa event chỉ để điều tra.

Endpoint còn có bộ lọc theo auth realm/client/IP, loại operation, loại tài nguyên và resource path theo phiên bản. Xem [Admin events API](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_realms_admin).

Nếu đang điều tra ai sửa một user, đừng bắt đầu bằng cách lọc `authUser` là user bị sửa. Tìm theo target/resource path và khoảng thời gian phù hợp trước, rồi xem actor trong kết quả.

### 8.1. Thu thập định kỳ cần tránh mất bản ghi

Offset không phải checkpoint bất biến của một luồng event đang tăng. Khi polling, cần cửa sổ thời gian chồng lấn, chống trùng theo định danh phù hợp và xử lý event đến trễ. Không chỉ lưu `first=1000` rồi coi lần sau có thể tiếp tục đúng từ đó trong mọi điều kiện.

Khi nguồn không cung cấp event ID hoặc khóa duy nhất phù hợp, chiến lược chống trùng phải được thiết kế cẩn thận. Hai thao tác thật có thể có nội dung giống nhau; hash một số field rồi bỏ mọi bản ghi trùng có thể làm mất sự kiện hợp lệ.

Kết quả rỗng chỉ có ý nghĩa sau khi request thành công và schema đúng. `403`, timeout hoặc lỗi parse không được đổi thành `[]` rồi báo không có thay đổi.

## 9. Bảo vệ kho audit khỏi mất hoặc sửa ngoài ý định

Người có quyền sửa Keycloak có thể đồng thời có khả năng đổi cấu hình audit hoặc xóa dữ liệu event nếu được cấp quyền rộng. Vì vậy kho event nội bộ không nên mặc định được coi là bằng chứng độc lập chống sửa xóa.

Cần thiết kế quyền đọc, quyền thay cấu hình và quyền xóa dữ liệu audit phù hợp. Với yêu cầu lưu lâu hoặc bảo toàn mạnh hơn, chuyển bản ghi đến hệ thống tập trung có cơ chế bảo vệ tương ứng.

Các yếu tố vận hành cần xem:

| Yếu tố | Điều cần xác định |
|---|---|
| Thu từ nhiều node | Không bỏ sót một node hoặc đường quản trị |
| Pipeline lỗi | Có buffer, cảnh báo và cơ chế phục hồi theo thiết kế |
| Độ trễ | Theo dõi thời gian từ event đến kho tìm kiếm |
| Retention | Thời hạn của từng kho và cơ chế dọn thực tế |
| Tính toàn vẹn | Quyền ghi/xóa, lịch sử truy cập và cơ chế bảo toàn phù hợp |
| Phạm vi xem | Dữ liệu audit có thể nhạy cảm giữa tenant và đội vận hành |

Không lấy một tùy chọn expiration của user events rồi giả định admin events hoặc kho tập trung có cùng thời hạn. Đối chiếu cấu hình và cơ chế dọn của từng loại dữ liệu trong phiên bản triển khai.

Một dashboard không có event không chứng minh hệ thống không có thay đổi nếu pipeline đã ngừng hoạt động. Cần kiểm tra sức khỏe thu thập, lỗi parse, dữ liệu bị loại và tình trạng dung lượng.

## 10. Những thay đổi nên được theo dõi sát

Danh sách phụ thuộc phạm vi hệ thống, nhưng thường gồm:

- Cấp hoặc gỡ role quản trị; sửa composite/group có quyền mạnh.
- Thay authentication flow, MFA hoặc nguồn xác thực.
- Sửa client redirect URI, mapper, scope hoặc credential.
- Liên kết/gỡ IdP, đổi trust và mapping danh tính.
- Impersonation và thao tác với tài khoản nhạy cảm theo các nguồn event tương ứng.
- Xóa realm, organization hoặc nhiều user.
- Thay cấu hình audit, listener hoặc thao tác dọn event.

Không chỉ cảnh báo theo tên role. Quyền mạnh có thể được cấp gián tiếp qua composite hoặc group membership. Một thay đổi mapper cũng có thể làm nhiều user nhận quyền mới mà không có request role mapping trực tiếp cho từng người.

Cảnh báo cần gắn với ngữ cảnh: thay đổi có run/ticket hợp lệ không, actor có thường làm thao tác này không, target có đúng phạm vi không và sau đó có xuất hiện hành vi nhạy cảm hay không.

## 11. Ví dụ điều tra quyền bị cấp ngoài dự kiến

Giả sử một user bất ngờ thực hiện được thao tác quản trị khóa học.

1. **Xác nhận hành vi tại API.** Chủ thể nào, tenant nào, quyền nào đã được dùng và thao tác có thực sự thành công không.
2. **Xác định đường có quyền.** Role trực tiếp, group, composite, mapper hoặc nguồn quyền khác có thể giải thích khả năng đó.
3. **Tìm admin event tác động đến tài nguyên liên quan.** Không chỉ tìm event sửa user; còn xem group, composite, client scope và mapper.
4. **Đọc actor được xác thực.** Nếu là service account, tìm run/controller record tương ứng thay vì gán tên một người theo suy đoán.
5. **Đối chiếu thay đổi và trạng thái.** Representation cho biết request được ghi nhận; snapshot/diff và readback bổ sung để xác định kết quả thực tế.
6. **Xác định cửa sổ ảnh hưởng.** Token, session và cache có thể khiến quyền cũ hoặc mới được sử dụng ở các thời điểm khác nhau.
7. **Ghi kết luận cùng giới hạn.** Phân biệt điều đã được chứng minh, mối liên hệ có khả năng cao và phần chưa xác định.

Một kết luận tốt có thể là: “Service account của pipeline đã cập nhật composite lúc T; pipeline run ghi Lan là người kích hoạt; user nhận quyền qua group và API ghi nhận một thao tác được cho phép sau đó.” Kết luận này có cơ sở hơn việc nhìn một role hiện tại rồi khẳng định chính user đã tự cấp quyền.

## 12. Kiểm chứng audit trước khi cần dùng làm bằng chứng

Các tình huống nên thử trên môi trường phù hợp:

| Tình huống | Điều cần xác nhận |
|---|---|
| User quản trị riêng sửa đối tượng thử | Actor và target được phân biệt đúng |
| Service account gọi API | Ghi đúng danh tính máy; không tự suy ra người khởi tạo |
| Portal/pipeline gọi thay | Có bằng chứng liên kết actor nghiệp vụ với lời gọi thật |
| Quản trị từ realm khác | Auth realm và target realm được giữ đúng |
| Thay đổi gián tiếp qua group/composite | Có thể truy dấu đến quyền hiệu lực |
| Representation tắt hoặc bị giới hạn | Hệ thống nêu rõ giới hạn, không dựng diff giả |
| Collector mất kết nối rồi phục hồi | Event đến trễ/trùng được xử lý đúng |
| Actor thử thao tác ngoài quyền | Biết nguồn nào ghi nhận failure và nguồn nào không |
| Thay cấu hình audit hoặc dọn event | Có kiểm soát và khả năng nhận biết theo thiết kế |
| Xóa/đổi tên tài nguyên | Event cũ vẫn có định danh và enrichment không sai lịch sử |

Audit hữu ích khi nối được thay đổi quản trị với danh tính đã xác thực và nguồn khởi tạo có thể kiểm chứng, đồng thời giữ rõ giới hạn của dữ liệu. Bật Save events là điểm bắt đầu; chất lượng điều tra còn phụ thuộc độ bao phủ, liên kết danh tính, bảo vệ dữ liệu và khả năng chứng minh kết quả thực tế của thao tác.