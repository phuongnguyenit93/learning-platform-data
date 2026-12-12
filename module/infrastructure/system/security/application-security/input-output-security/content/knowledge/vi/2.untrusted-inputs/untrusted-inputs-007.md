# Dữ liệu nội bộ vẫn cần kiểm tra khi trust boundary thay đổi

Trong module `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, kiểm soát dữ liệu không tin cậy phải theo suốt vòng đời dữ liệu, từ lúc nhận vào ứng dụng đến khi dữ liệu được lưu, chuyển tiếp, xử lý và xuất ra ngoài. Một dữ liệu nằm trong database, cache, message queue hoặc được gửi bởi một service nội bộ không mặc nhiên trở thành dữ liệu đáng tin cậy. Khi dữ liệu đi qua một trust boundary mới, ứng dụng phải đánh giá lại nguồn gốc, tính toàn vẹn, cấu trúc, quyền sử dụng và ngữ cảnh tiêu thụ của nó.

Chủ đề này tập trung vào một lỗi thiết kế phổ biến: hệ thống tin dữ liệu chỉ vì nó đã ở bên trong hạ tầng. Ví dụ, một worker đọc message từ queue rồi thực hiện thao tác có đặc quyền; một service lấy `tenantId` từ bản ghi cũ; một API tin vào trường `isAdmin` do service khác gửi; hoặc một tệp đã lưu trên storage được xử lý như thể đã an toàn. Những luồng này có thể dẫn đến privilege escalation, truy cập chéo tenant, injection, xử lý tệp độc hại và rò rỉ dữ liệu.

## 1. Trust boundary là ranh giới của niềm tin và quyền hạn

Trust boundary là điểm mà dữ liệu, danh tính hoặc quyền thực thi đi từ một miền kiểm soát sang miền khác. Ranh giới này có thể nằm giữa Internet và gateway, giữa hai service, giữa request và worker, giữa ứng dụng và database, hoặc giữa một tiến trình ít quyền và một tiến trình có quyền cao hơn.

Không nên định nghĩa boundary chỉ theo vị trí mạng. Hai service cùng VPC vẫn có thể có chủ sở hữu, quyền truy cập, vòng đời triển khai và mức độ tin cậy khác nhau. Một worker nội bộ có thể xử lý tệp do người dùng tải lên; một service báo cáo có thể nhận bản ghi do tenant tạo; một tác vụ quản trị có thể chạy trên message do hệ thống công khai kích hoạt.

Một boundary có thể thay đổi theo nhiều chiều:

| Chiều thay đổi | Ví dụ | Câu hỏi bảo mật |
|---|---|---|
| Nguồn và chủ thể tạo dữ liệu | User → API → service khác | Ai thực sự kiểm soát giá trị ban đầu? |
| Quyền thực thi | Web request → worker có quyền ghi dữ liệu | Dữ liệu đầu vào có thể khiến tiến trình đặc quyền làm gì? |
| Tenant hoặc phạm vi tài nguyên | Request của tenant A → queue dùng chung → worker | Tenant được xác định từ danh tính nào và có được kiểm tra lại không? |
| Bộ phân tích cú pháp | JSON → object → SQL, HTML, shell hoặc file parser | Dữ liệu có bị diễn giải thành cú pháp hoặc lệnh không? |
| Thời gian và phiên bản | Bản ghi cũ → service mới sau migration | Schema, quy tắc nghiệp vụ và quyền có còn đúng không? |
| Hạ tầng lưu trữ | Upload → object storage → pipeline xử lý | Tệp có còn là nội dung không tin cậy sau khi lưu không? |
| Ranh giới tổ chức | Service nội bộ → nhà cung cấp hoặc đối tác | Hệ thống nhận có cùng chính sách và mức độ tin cậy không? |

Vì vậy, câu hỏi quan trọng không chỉ là “Dữ liệu đến từ đâu?” mà còn là “Ai có thể thay đổi nó, ai đang sử dụng nó, với quyền gì, và điều gì sẽ diễn ra nếu giá trị đó bị kiểm soát?”.

## 2. Vì sao dữ liệu nội bộ vẫn có thể không đáng tin cậy

Có nhiều lý do khiến dữ liệu bên trong hệ thống vẫn cần được kiểm tra ở nơi tiêu thụ.

**Dữ liệu giữ nguồn gốc không tin cậy.** Một chuỗi do người dùng gửi không mất nguồn gốc đó khi được lưu vào database hoặc cache. Nếu service A ghi nội dung bình luận và service B render nội dung đó thành HTML, service B vẫn phải xử lý bình luận theo ngữ cảnh HTML. Việc ghi thành công vào database chỉ chứng minh thao tác lưu đã xảy ra, không chứng minh nội dung an toàn để hiển thị.

**Service nguồn có thể bị lỗi hoặc bị xâm nhập.** Một service nội bộ có thể có bug, cấu hình sai, thư viện dễ bị khai thác hoặc thông tin xác thực bị lộ. Xác thực service-to-service giúp biết caller nào đang kết nối, nhưng không chứng minh mọi trường dữ liệu caller gửi đều hợp lệ hoặc caller có quyền trên mọi tài nguyên.

**Dữ liệu có thể cũ hoặc không còn đúng chính sách.** Bản ghi được tạo theo schema cũ có thể thiếu trường, chứa enum đã ngừng hỗ trợ hoặc không đáp ứng quy tắc nghiệp vụ hiện tại. Một quyền từng hợp lệ có thể đã bị thu hồi. Một message có thể nằm trong queue lâu hơn thời hạn của phiên hoặc yêu cầu ban đầu.

**Lưu trữ và truyền tải tạo ra các dạng rủi ro riêng.** Cache có thể bị ghi sai key hoặc bị nhiễm dữ liệu; queue có thể nhận message lặp; file storage có thể chứa upload chưa quét; dữ liệu export/import có thể bị sửa; log có thể chứa chuỗi giả mạo. Những hệ thống này là nơi lưu/chuyển dữ liệu, không phải bộ chứng nhận dữ liệu an toàn.

**Ngữ cảnh tiêu thụ có thể nguy hiểm hơn ngữ cảnh ban đầu.** Một giá trị chỉ được dùng để hiển thị như văn bản ở service A có thể được service B đưa vào truy vấn SQL, đường dẫn tệp hoặc template HTML. Mức độ kiểm soát cần dựa trên sink hiện tại, không dựa trên cách dữ liệu từng được sử dụng trước đó.

## 3. Theo dõi nguồn gốc và luồng dữ liệu

Để bảo vệ boundary, hãy lập bản đồ dữ liệu theo nguồn, đường đi, chủ thể có quyền thay đổi và nơi tiêu thụ. Có thể dùng data-flow inventory hoặc sơ đồ luồng dữ liệu cho các trường quan trọng.

```mermaid
flowchart LR
    U[Người dùng hoặc đối tác] --> A[API tiếp nhận]
    A --> V[Kiểm tra schema và quyền]
    V --> DB[(Database)]
    V --> Q[Message queue]
    Q --> W[Worker có quyền xử lý]
    DB --> R[Service đọc dữ liệu]
    W --> S[Storage hoặc dịch vụ khác]
    R --> H[HTML hoặc API response]
    S --> P[Pipeline xử lý tệp]
```

Ở mỗi mũi tên, xác định ít nhất:

- **Provenance (nguồn gốc):** dữ liệu do người dùng, đối tác, service, worker hay hệ thống cũ tạo ra; có thể truy ngược request hoặc sự kiện gốc không.
- **Integrity (tính toàn vẹn):** ai có quyền ghi hoặc sửa; dữ liệu có được bảo vệ khi truyền/lưu; có thể phát hiện thay đổi trái phép không.
- **Identity (danh tính):** caller được xác thực bằng cơ chế nào; danh tính đó đại diện cho service, người dùng hay tenant nào.
- **Authority (thẩm quyền):** caller có quyền thực hiện hành động cụ thể trên tài nguyên cụ thể không; quyền có cần kiểm tra lại ở nơi thực thi không.
- **Schema và version:** định dạng, phiên bản, giới hạn kích thước và cách xử lý trường không còn hỗ trợ.
- **Sink (nơi tiêu thụ):** dữ liệu đi vào HTML, URL, SQL, file path, command, log, parser hay một API khác.

Metadata về nguồn gốc có ích cho audit và quyết định chính sách, nhưng không được dùng như bằng chứng duy nhất để bỏ qua validation. Một trường `trusted: true` do message tự khai báo không làm cho message trở nên đáng tin. Nếu cần phân biệt dữ liệu đã qua một quy trình kiểm tra, trạng thái đó phải được tạo và bảo vệ bởi thành phần có thẩm quyền, gắn với phiên bản chính sách và vẫn được xác minh ở boundary phù hợp.

## 4. Kiểm tra tại nơi tiêu thụ, theo schema và nghiệp vụ hiện hành

Producer nên kiểm tra dữ liệu càng gần nguồn càng tốt để phản hồi sớm và giảm tải cho hệ thống. Consumer cũng phải kiểm tra những điều kiện cần thiết trước khi sử dụng dữ liệu, vì consumer có thể được gọi từ nhiều nguồn, nhận dữ liệu cũ hoặc chạy với quyền cao hơn producer.

Kiểm tra tại consumer thường gồm các nhóm sau:

1. **Cấu trúc:** parse bằng parser phù hợp; xác minh kiểu, trường bắt buộc, enum, độ sâu, số phần tử và giới hạn kích thước. Từ chối payload sai định dạng hoặc mơ hồ.
2. **Ngữ nghĩa:** kiểm tra quan hệ giữa các trường, đơn vị, miền giá trị và bất biến nghiệp vụ. Ví dụ, số tiền không âm, trạng thái chuyển đổi hợp lệ, thời hạn chưa hết.
3. **Danh tính và quyền:** xác định người dùng hoặc service khởi tạo hành động; kiểm tra quyền trên đúng đối tượng, tenant và thao tác tại thời điểm thực thi.
4. **Tính mới và trạng thái:** kiểm tra phiên bản schema, trạng thái bản ghi, thời hạn, nonce/idempotency key hoặc phiên bản tài nguyên khi quy trình cần.
5. **An toàn theo sink:** dùng prepared statement, API file an toàn, serializer, template auto-escaping hoặc output encoding phù hợp với nơi tiêu thụ.

Validation không có nghĩa là phải từ chối mọi trường bổ sung trong mọi giao thức. Với message versioned, hãy định nghĩa chính sách rõ: từ chối trường không biết nếu trường đó có thể thay đổi ý nghĩa bảo mật; hoặc bỏ qua trường mở rộng không liên quan nếu schema và consumer được thiết kế tương thích. Tránh tự động bind toàn bộ JSON vào object đặc quyền vì trường ngoài dự kiến có thể ghi đè thuộc tính nội bộ (mass assignment).

Ví dụ: một API tạo yêu cầu hoàn tiền gửi message cho worker. API có thể kiểm tra request ban đầu, nhưng worker vẫn cần xác minh message schema, mã yêu cầu, trạng thái đơn hàng hiện tại, quyền của chủ thể và giới hạn số tiền trước khi gọi hệ thống thanh toán. Nếu message chứa `approved: true`, worker không nên xem trường đó là quyết định cấp quyền trừ khi nó được tạo bởi một workflow có thẩm quyền, được bảo vệ và được kiểm tra theo thiết kế.

## 5. Danh tính service không thay thế authorization

Trong hệ thống phân tán, mTLS, service token hoặc chữ ký message có thể xác thực nguồn gửi và bảo vệ tính toàn vẹn của thông điệp. Những cơ chế này trả lời “Ai gửi?” hoặc “Thông điệp có bị sửa trên đường truyền không?”. Chúng không tự trả lời “Người gửi có được phép làm việc này trên tài nguyên này không?” hay “Các giá trị trong payload có đúng không?”.

Phân biệt ba lớp:

| Lớp | Mục tiêu | Ví dụ kiểm soát |
|---|---|---|
| Authentication | Xác định caller hoặc chủ thể | mTLS, token service, xác minh chữ ký |
| Authorization | Quyết định caller được làm gì trên đối tượng nào | RBAC/ABAC, kiểm tra tenant và quyền đối tượng ở service thực thi |
| Data validation | Xác định payload có đúng cấu trúc và ý nghĩa được chấp nhận không | Schema, allowlist, giới hạn, quy tắc nghiệp vụ, kiểm tra trạng thái |

Không lấy `userId`, `tenantId`, `role`, `isAdmin` hoặc `ownerId` trong payload làm bằng chứng về danh tính và quyền. Những trường này có thể cần để định tuyến hoặc tham chiếu, nhưng phải được đối chiếu với danh tính đã xác thực và dữ liệu quyền có thẩm quyền. Nếu một service gọi thay mặt người dùng, cần truyền danh tính người dùng theo cơ chế được thiết kế rõ ràng và giữ được quan hệ giữa người dùng, service gọi và hành động.

### Ví dụ: ngăn truy cập chéo tenant qua queue

Giả sử message có dạng:

```json
{
  "eventId": "evt-82",
  "tenantId": "tenant-a",
  "actorId": "user-19",
  "documentId": "doc-552",
  "action": "export"
}
```

Worker không nên chỉ truy vấn document theo `documentId` rồi xuất dữ liệu. Nó cần xác minh message đến từ producer được phép, schema và action hợp lệ, actor/tenant gắn với sự kiện gốc, document thuộc tenant đó, actor còn quyền export và trạng thái tài liệu cho phép xuất. Nếu thiết kế dùng service account để thực hiện, quyền của service account phải được giới hạn theo chức năng và dữ liệu vẫn phải được ràng buộc với tenant/actor gốc.

## 6. Những boundary nội bộ cần kiểm soát

### Message queue, event bus và worker

Queue tạo ra khoảng cách thời gian giữa lúc tạo sự kiện và lúc thực thi. Trong khoảng đó, quyền có thể thay đổi, bản ghi có thể bị xóa, schema có thể được nâng cấp và message có thể được gửi lại.

- Xác thực producer theo topic/queue và giới hạn producer được phép gửi loại event nào.
- Dùng schema có phiên bản; giới hạn kích thước, độ sâu và số lượng trường; parse bằng thư viện an toàn.
- Kiểm tra lại trạng thái và quyền ở consumer ngay trước hành động có tác động.
- Thiết kế idempotency để message lặp không gây chuyển tiền, gửi email, tạo tài nguyên hoặc thay đổi trạng thái nhiều lần.
- Có chính sách retry, dead-letter queue và giám sát poison message; không retry vô hạn hoặc ghi toàn bộ payload nhạy cảm vào log lỗi.
- Nếu dùng timestamp, nonce hoặc chữ ký, kiểm tra thời hạn và replay theo giao thức; chữ ký xác thực nguồn/tính toàn vẹn chứ không thay validation và authorization.

Không đưa secret hoặc dữ liệu cá nhân không cần thiết vào message. Queue thường lưu message trong một khoảng thời gian và nhiều thành phần có thể đọc được; hãy giới hạn quyền truy cập, thời gian lưu và phạm vi payload.

### Database và dữ liệu lịch sử

Database bảo đảm một số thuộc tính lưu trữ và giao dịch, nhưng không đảm bảo dữ liệu phù hợp với mọi lần sử dụng sau này. Dữ liệu có thể được ghi bởi phiên bản ứng dụng cũ, import từ bên ngoài, chỉnh sửa thủ công hoặc bị thay đổi qua một luồng ghi có bug.

- Ràng buộc kiểu, `NOT NULL`, `CHECK`, khóa ngoại và unique constraint để bảo vệ bất biến ở tầng lưu trữ khi phù hợp.
- Kiểm tra lại dữ liệu cũ khi migration; không mặc định mọi bản ghi đều tuân theo schema mới.
- Dùng truy vấn tham số hóa; không ghép nội dung database vào SQL động, HTML, shell hoặc đường dẫn.
- Khi dữ liệu ảnh hưởng quyền, kiểm tra trạng thái quyền hiện tại từ nguồn có thẩm quyền; không dựa vào bản sao cũ nếu độ trễ có thể tạo ra quyền đã bị thu hồi.
- Với cập nhật đồng thời, dùng transaction, optimistic locking hoặc kiểm tra version để tránh quyết định dựa trên trạng thái đã thay đổi.

### Cache và search index

Cache có thể lưu dữ liệu lỗi thời, sai phạm vi tenant hoặc sai quyền do key được thiết kế thiếu thành phần. Một cache hit không chứng minh caller hiện tại được quyền xem dữ liệu.

- Đưa tenant, danh tính hoặc phạm vi quyền vào cache key khi nội dung phụ thuộc các yếu tố đó.
- Không dùng cache kết quả authorization lâu hơn thời gian chấp nhận được; xác định cơ chế invalidation khi quyền bị thu hồi.
- Kiểm tra quyền ở service trước khi trả dữ liệu nhạy cảm, kể cả khi dữ liệu lấy từ cache hoặc search index.
- Chỉ cho phép thành phần có thẩm quyền ghi cache; xác thực và giới hạn dữ liệu được ghi.
- Không lưu response đã cá nhân hóa vào cache dùng chung nếu không có chính sách phân vùng phù hợp.

### Service-to-service và webhook

Service nội bộ có thể gọi một API với payload được tạo từ dữ liệu nhiều nguồn. Consumer cần kiểm tra token/audience/scope, schema, giới hạn và quyền đối với tài nguyên. Không tin các header do client ban đầu cung cấp nếu chúng chỉ được proxy chuyển tiếp mà không có quy tắc tin cậy rõ ràng.

Với webhook, xác minh chữ ký trên đúng raw body theo đặc tả nhà cung cấp, kiểm tra timestamp/replay khi được hỗ trợ, giới hạn kích thước và parse payload sau khi xác thực. Sau đó vẫn kiểm tra schema, trạng thái nghiệp vụ và quyền. Không dùng URL, tên sự kiện hay trường trạng thái trong body làm bằng chứng duy nhất rằng một thao tác đã được chấp thuận.

### Tệp trong object storage và pipeline xử lý

Một tệp đã tải lên và được lưu thành công vẫn là tệp không tin cậy. Khi worker nội bộ tạo thumbnail, giải nén archive, trích xuất nội dung hoặc chuyển đổi định dạng, tệp có thể khai thác parser hoặc tiêu tốn tài nguyên.

- Lưu tệp ở vùng cách ly; ghi nhận chủ sở hữu, tenant, loại nghiệp vụ, trạng thái quét và phiên bản xử lý bằng metadata do server quản lý.
- Không tin object key, tên file, MIME type hoặc trạng thái `scanned` do client gửi. Liên kết metadata với object và xác minh nguồn cập nhật trạng thái.
- Kiểm tra định dạng thực tế bằng parser phù hợp; giới hạn kích thước, thời gian, số trang, số frame, tỷ lệ giải nén và độ sâu archive.
- Chạy parser trong môi trường cách ly, quyền tối thiểu và giới hạn tài nguyên; cập nhật thư viện xử lý file.
- Kiểm tra đường dẫn archive sau khi giải nén; ngăn path traversal và liên kết tượng trưng thoát khỏi thư mục đích.
- Trước khi phát hành file, kiểm tra quyền truy cập và dùng header/Content-Type phù hợp; không coi việc file nằm trong bucket nội bộ là lý do để công khai.

### Log, báo cáo và dữ liệu export/import

Log, dashboard, báo cáo và tệp export thường được chuyển qua nhiều hệ thống và người dùng. Dữ liệu log không nên trở thành nguồn sự thật cho quyết định quyền. Nội dung do người dùng kiểm soát có thể tạo log injection hoặc công thức nguy hiểm khi mở CSV trong spreadsheet.

- Escape ký tự điều khiển theo định dạng log; dùng log có cấu trúc và loại bỏ secret.
- Giới hạn trường được export, áp dụng quyền trên từng bản ghi và che dữ liệu nhạy cảm.
- Khi tạo CSV cho spreadsheet, xử lý công thức bắt đầu bằng các ký tự có thể bị ứng dụng bảng tính diễn giải; chọn cách xuất phù hợp với người tiêu thụ.
- Khi import lại dữ liệu đã export, parse và validate như dữ liệu mới; không tin vì file được tạo từ chính hệ thống.
- Kiểm soát quyền truy cập, thời gian lưu và chia sẻ báo cáo.

## 7. Dữ liệu hợp lệ ở một boundary có thể không an toàn ở boundary kế tiếp

Validation phụ thuộc mục đích. Một giá trị có thể hợp lệ như văn bản nhưng không hợp lệ như tên bảng SQL; một URL hợp lệ về cú pháp có thể trỏ tới host nội bộ không được phép; một tệp hợp lệ về phần mở rộng có thể chứa nội dung độc hại; một HTML fragment đã sanitize theo chính sách hiển thị có thể không an toàn khi nhúng vào thuộc tính hoặc JavaScript.

Do đó, tránh tạo một nhãn chung kiểu “safe” rồi cho phép mọi consumer bỏ qua kiểm soát. Thay vào đó, ghi rõ điều kiện đã được xác minh và ngữ cảnh mà điều kiện đó có hiệu lực. Ví dụ:

- `schemaValidated` chỉ có nghĩa payload tuân theo schema/version cụ thể.
- `ownerAuthorized` chỉ có nghĩa một chủ thể được phép thực hiện một thao tác trên một tài nguyên tại thời điểm kiểm tra.
- `htmlSanitized` chỉ có nghĩa nội dung được xử lý theo allowlist HTML đã xác định.
- `malwareScanned` chỉ có nghĩa tệp đã qua một công cụ/chính sách quét tại thời điểm cụ thể; không chứng minh mọi parser hoặc mọi cách sử dụng đều an toàn.

Ngay cả các trạng thái này cũng cần nguồn tạo đáng tin cậy, liên kết với đúng object/version và có chính sách hết hạn hoặc kiểm tra lại. Khi dữ liệu được đưa vào sink mới, vẫn phải dùng biện pháp phù hợp với sink đó: output encoding, prepared statement, API đường dẫn an toàn hoặc đối số tiến trình tách biệt.

## 8. Tránh lỗi kiểm tra rồi mới sử dụng (TOCTOU)

Một lỗi khác xuất hiện khi ứng dụng kiểm tra dữ liệu ở một thời điểm nhưng sử dụng nó sau đó, trong khi dữ liệu hoặc quyền có thể thay đổi. Đây là nhóm lỗi time-of-check to time-of-use (TOCTOU).

Ví dụ: service kiểm tra người dùng có quyền tải tài liệu, sau đó xếp message vào queue; đến khi worker chạy, quyền đã bị thu hồi. Nếu chính sách yêu cầu quyền còn hiệu lực tại thời điểm tải xuống, worker phải kiểm tra lại. Tương tự, ứng dụng kiểm tra một đường dẫn rồi mở file sau đó; một liên kết tượng trưng có thể bị thay đổi giữa hai thao tác.

Biện pháp giảm thiểu:

- Đặt kiểm tra và thao tác thay đổi trạng thái trong cùng transaction khi có thể.
- Dùng version, lock hoặc điều kiện cập nhật nguyên tử để xác nhận bản ghi vẫn ở trạng thái đã kiểm tra.
- Với thao tác bất đồng bộ, xác định rõ quyền được chốt tại thời điểm tạo yêu cầu hay phải còn hiệu lực tại thời điểm thực thi; thực hiện đúng chính sách đó.
- Mở file theo handle an toàn, giới hạn thư mục gốc và tránh kiểm tra chuỗi đường dẫn rồi mở lại qua một đường dẫn có thể bị thay đổi.
- Với hành động không thể hoàn tác, dùng idempotency key và lưu trạng thái thực thi để tránh thực hiện lặp.

## 9. Ví dụ xuyên suốt: xử lý sự kiện tạo báo cáo

Giả sử ứng dụng nhận yêu cầu tạo báo cáo, lưu metadata vào database và gửi event cho worker xử lý.

**Tại API:** xác thực người dùng, parse request, kiểm tra schema, giới hạn loại báo cáo và tham số lọc; xác định tenant từ danh tính đã xác thực. Kiểm tra người dùng có quyền yêu cầu loại báo cáo đó.

**Khi tạo event:** tạo event ID duy nhất, schema version, actor/tenant reference theo hợp đồng nội bộ và chỉ đưa vào các trường worker cần. Producer xác thực với queue bằng danh tính service được cấp quyền gửi đúng topic.

**Tại worker:** xác thực message đến từ kênh dự kiến, parse schema/version, từ chối event sai hoặc không hỗ trợ. Đọc lại trạng thái yêu cầu và dữ liệu có thẩm quyền; kiểm tra quyền theo chính sách đã chọn, tenant ownership và trạng thái báo cáo. Không tin `tenantId`, `actorId` hoặc `approved` chỉ vì chúng có trong payload.

**Khi truy vấn dữ liệu:** dùng prepared statement hoặc query builder an toàn; giới hạn số dòng, thời gian chạy và tài nguyên. Mọi bộ lọc động phải được ánh xạ từ allowlist. Kiểm tra quyền trên các bản ghi thuộc phạm vi tenant.

**Khi tạo file:** ghi vào vùng riêng tư với tên do server tạo; không dùng đường dẫn do message cung cấp. Áp dụng quyền tối thiểu và giới hạn tài nguyên. Nếu báo cáo chứa nội dung người dùng, encode dữ liệu theo định dạng file đích.

**Khi tải báo cáo:** API kiểm tra lại danh tính, quyền truy cập, tenant, trạng thái file và thời hạn chia sẻ. Chỉ trả file sau khi xác minh quyền; dùng header phù hợp và không để object storage tự công khai file riêng tư.

Luồng này cho thấy mỗi service có thể kiểm tra một phần, nhưng quyết định cuối cùng phải được đưa ra tại nơi có đủ thông tin và quyền thực hiện hành động. Kiểm tra ở API không thể thay thế kiểm tra ở worker hoặc download endpoint.

## 10. Checklist rà soát trust boundary

Khi thiết kế hoặc review một luồng dữ liệu nội bộ, hãy lần lượt trả lời:

- **Nguồn gốc:** Dữ liệu ban đầu do ai kiểm soát? Có input người dùng hoặc đối tác ẩn trong bản ghi/message không?
- **Đường đi:** Dữ liệu đi qua service, queue, cache, database, file storage hoặc nhà cung cấp nào?
- **Thay đổi niềm tin:** Ở điểm nào dữ liệu đi sang miền quyền khác, tenant khác, parser khác hoặc tiến trình đặc quyền hơn?
- **Danh tính:** Caller được xác thực bằng gì? Danh tính người dùng gốc có được giữ đúng cách khi gọi thay mặt không?
- **Quyền:** Consumer có kiểm tra lại quyền trên tài nguyên và hành động cụ thể không? Quyền được đánh giá tại thời điểm nào?
- **Schema:** Có phiên bản, giới hạn kích thước/độ sâu, quy tắc trường lạ và xử lý dữ liệu cũ không?
- **Tính toàn vẹn và replay:** Có cần xác minh chữ ký, timestamp, nonce, idempotency hoặc version không?
- **Nơi tiêu thụ:** Dữ liệu được dùng trong HTML, URL, SQL, shell, file path, log, serializer hoặc parser nào?
- **Lỗi và vận hành:** Message lỗi được retry hay đưa vào dead-letter? Log có làm lộ payload/secret không? Có audit hành động nhạy cảm không?
- **Kiểm thử:** Đã thử message giả mạo, message cũ, message lặp, sai tenant, quyền bị thu hồi, schema cũ, cache sai phạm vi và file độc hại chưa?

Hãy kiểm tra cả đường đi thành công và đường đi lỗi: retry, timeout, failover, migration, import, replay và thao tác quản trị. Nhiều lỗi trust boundary chỉ xuất hiện khi hệ thống chạy bất đồng bộ hoặc khi dữ liệu cũ đi qua code mới.

## 11. Nguyên tắc thiết kế cần giữ

Mỗi consumer chịu trách nhiệm xác minh dữ liệu đủ điều kiện cho hành động mà consumer sắp thực hiện. Producer kiểm tra sớm để giảm lỗi và chuẩn hóa hợp đồng; consumer kiểm tra lại vì nó là nơi biết sink, quyền và trạng thái hiện tại. Danh tính service giúp xác thực nguồn gửi, authorization xác định quyền trên tài nguyên, còn validation xác định payload có đúng cấu trúc và nghiệp vụ. Ba lớp này bổ sung cho nhau.

Không nâng mức tin cậy của dữ liệu chỉ vì dữ liệu đã đi qua mạng nội bộ, được lưu vào database, nằm trong cache hoặc có chữ ký hợp lệ. Theo dõi provenance, phân vùng tenant, kiểm tra schema/version, giới hạn quyền, xử lý replay và dùng API an toàn tại từng sink. Khi trust boundary thay đổi, hãy đánh giá lại dữ liệu theo ngữ cảnh mới trước khi sử dụng. Đây là cách giữ kiểm soát input/output nhất quán xuyên suốt các service và tiến trình của ứng dụng.
