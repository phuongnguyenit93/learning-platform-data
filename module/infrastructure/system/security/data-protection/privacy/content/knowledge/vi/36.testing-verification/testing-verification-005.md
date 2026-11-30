# Kiểm thử export, correction và deletion

> **Chương:** Kiểm thử và xác minh  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền chủ thể dữ liệu; triển khai Privacy by Design trong chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **export** (trích xuất/cung cấp dữ liệu), **correction** (đính chính) và **deletion** (xóa) với những quyền hoặc quy trình pháp lý có liên quan.
2. Xây dựng **ma trận kiểm thử từ yêu cầu của cá nhân đến mọi nơi dữ liệu tồn tại**, gồm service nghiệp vụ, cache, chỉ mục tìm kiếm, log, data warehouse, bản sao và nhà cung cấp.
3. Viết các ca kiểm thử về **xác minh người yêu cầu, phân quyền theo chủ thể, phạm vi dữ liệu, tính toàn vẹn và bảo mật kênh cung cấp**.
4. Kiểm tra việc đính chính **không bị dữ liệu cũ ghi đè** qua event, batch, đồng bộ và replay.
5. Kiểm tra việc xóa hoặc hạn chế xử lý trong các trường hợp **thành công, lỗi một phần, mất mạng, retry, backup/restore và ngoại lệ lưu giữ có căn cứ**.
6. Xác minh kết quả bằng **bằng chứng có cấu trúc và số liệu kiểm tra**, thay vì chỉ dựa vào HTTP `200` hoặc thông báo “thành công” trên giao diện.
7. Liên hệ kiểm thử với Privacy by Design, giới hạn mục đích, thời hạn lưu, quyền cá nhân, quản lý bên xử lý và đánh giá tác động quyền riêng tư.

## 2. Từ yêu cầu quyền riêng tư tới tiêu chí kỹ thuật

Một chủ thể dữ liệu có thể yêu cầu biết dữ liệu nào đang được xử lý, nhận bản sao, sửa thông tin sai hoặc xóa dữ liệu thuộc phạm vi được phép. Trong kỹ thuật sản phẩm, thường có ba nhóm luồng cần kiểm thử:

| Luồng | Câu hỏi chính | Kết quả cần xác minh |
|---|---|---|
| **Export** | “Có thể nhận đúng dữ liệu thuộc phạm vi yêu cầu theo cách an toàn không?” | File/API phản ánh phạm vi và phiên bản dữ liệu đúng, không lộ người khác; tải về có bảo vệ và thời hạn |
| **Correction** | “Thông tin sai đã được cập nhật ở những nơi cần cập nhật chưa?” | Nguồn chuẩn đúng; bản sao phù hợp được sửa/ghi đè có kiểm soát; không phục hồi giá trị cũ |
| **Deletion** | “Những dữ liệu phải xóa đã được xóa hoặc không còn sử dụng đúng quy định chưa?” | Bản gốc, bản sao và bên nhận được xử lý trong phạm vi nghĩa vụ; ngoại lệ và dữ liệu chưa xử lý được ghi nhận |

Cần phân biệt các thuật ngữ pháp lý:

- **Quyền truy cập và nhận bản sao dữ liệu** không nhất thiết giống **quyền chuyển dữ liệu (*data portability*)**. Loại dữ liệu phải cung cấp, định dạng, điều kiện và người nhận có thể khác tùy quy định.
- **Đính chính dữ liệu** không phải luôn được phép “ghi đè mọi sự kiện lịch sử”. Một số bản ghi bắt buộc giữ nguyên lịch sử và ghi nhận thông tin sửa đổi.
- **Xóa dữ liệu** không nhất thiết là quyền vô điều kiện đối với mọi hồ sơ. Có thể tồn tại nghĩa vụ lưu giữ hoặc các ngoại lệ hợp lệ; phải phân loại, giới hạn mục đích và bảo vệ phần tiếp tục lưu.
- **Đăng xuất, gỡ ứng dụng hoặc xóa local cache** không tương đương yêu cầu xóa dữ liệu khỏi backend và bên xử lý.

**Không sử dụng một danh sách thời hạn, định dạng hay ngoại lệ duy nhất cho mọi quốc gia.** Khi thiết kế kiểm thử, hãy lấy điều kiện, thời hạn phản hồi, chủ thể áp dụng và phạm vi nghĩa vụ từ pháp luật, chính sách và hợp đồng có hiệu lực đối với từng hoạt động.

## 3. Nguyên tắc: kiểm thử kết quả toàn vòng đời

Một API có thể trả `200 OK` dù công việc thực tế vẫn đang chạy hoặc một service không xóa được dữ liệu. Một màn hình có thể hiển thị số điện thoại mới trong khi email thông báo vẫn lấy số cũ từ cache. Một bản export có thể chứa dữ liệu người khác do phân quyền theo đối tượng sai.

Vì vậy, không nên viết chỉ một test như sau:

```python
# Anti-pattern: kiểm tra trạng thái HTTP không đủ.
response = client.delete("/privacy/subjects/test-user-1")
assert response.status_code == 200
```

Test này chưa chứng minh:

- Ai gửi yêu cầu và có quyền với chủ thể đó không?
- Yêu cầu đã được phân loại, phê duyệt và xử lý đúng phạm vi chưa?
- DB gốc, bản sao, event, file, search index và đối tác đã nhận thay đổi chưa?
- Có lỗi một phần, retry hoặc dữ liệu bị tạo lại từ sự kiện cũ không?
- Phần nào bị giữ theo căn cứ, và phần nào phải bị chặn sử dụng tiếp?
- Những bằng chứng nào cho biết kết quả thật, vào thời điểm nào?

**Mục tiêu kiểm thử:** từ một hành động có thẩm quyền, xác minh trạng thái mong đợi **tại mọi điểm có dữ liệu**, kể cả giới hạn hợp lệ và việc không tái xuất hiện.

## 4. Điều kiện đầu vào: bản đồ dữ liệu và quyền sở hữu

Trước khi viết test, cần kiểm kê nơi dữ liệu có thể đi qua.

| Vị trí | Ví dụ | Export | Correction | Deletion |
|---|---|---|---|---|
| **Nguồn chuẩn** (*system of record*) | Account, CRM, Order, Support | Trích xuất theo phạm vi được phép | Sửa hoặc ghi chú sửa có kiểm soát | Xóa/hạn chế/giữ có căn cứ |
| **Service tiêu thụ / read model** | Shipping profile, cache hỗ trợ | Thường qua nguồn tổng hợp hoặc phạm vi được duyệt | Nhận sự kiện cập nhật | Xóa/ẩn/hạn chế theo chính sách |
| **Data lake / warehouse / BI** | Events, phân khúc khách hàng, báo cáo | Chỉ nguồn được xác định thuộc phạm vi | Cập nhật dữ liệu nhận dạng khi cần | Xóa, giảm chi tiết hoặc đánh giá ẩn danh thực chất |
| **Search index / cache** | Search customer, profile cache, CDN | Không nhất thiết là nguồn export độc lập | Invalidate/reindex | Xóa key/doc, ngăn sinh lại |
| **File / object storage** | Ảnh, bản hợp đồng, tài liệu đính kèm | Phát hành bản sao an toàn | Thay phiên bản/cập nhật metadata | Xóa object và phiên bản trong phạm vi có thể/được yêu cầu |
| **Log / audit trail** | Audit truy cập, log an ninh | Phải đánh giá loại log có thuộc phạm vi cung cấp không | Không sửa bằng cách hủy tính toàn vẹn chứng cứ | Retention/ngoại lệ phù hợp, giảm định danh khi có thể |
| **Message broker / DLQ** | Event hồ sơ, retry queue | Không phát cả payload nội bộ mặc định | Chặn replay bản cũ ghi đè | Chặn replay “hồi sinh” dữ liệu |
| **Đối tác xử lý** | Hệ thống email, analytics, hỗ trợ, fulfillment | Theo vai trò và nghĩa vụ | Phối hợp thông báo/cập nhật khi cần | Phối hợp xóa/hạn chế và thu kết quả |
| **Backup / snapshot** | Backup DB, bản lưu định kỳ | Không dùng làm đường export thông thường | Kế hoạch restore không ghi đè trạng thái mới | Lịch hủy, cô lập và chống phục hồi dữ liệu không phù hợp |

**Data lineage** cần cho biết dữ liệu đi từ nguồn nào, biến đổi ở đâu, sao chép tới đâu, ai phụ trách và thời hạn nào áp dụng. Nếu không có bản đồ, test thường chỉ xác minh nơi đội lập trình biết, bỏ sót nơi thực tế có dữ liệu.

### 4.1. Ma trận phạm vi xử lý

Với mỗi trường hoặc loại dữ liệu, ghi:

- **Data category:** email, số điện thoại, địa chỉ, ảnh, ghi chú, thông tin thanh toán, dữ liệu nhạy cảm.
- **Source owner:** service giữ nguồn chuẩn và cách xác minh chủ thể.
- **Derived copies:** cache, event, chỉ mục, mô hình phân tích và bên xử lý.
- **Purpose / legal basis:** mục đích và điều kiện được xử lý; ngoại lệ khi quyền được thực hiện.
- **Action contract:** export/correction/deletion áp dụng ra sao cho từng nơi.
- **Consistency model:** đồng bộ tức thời hay bất đồng bộ, có mốc hoàn tất và retry không.
- **Evidence:** lệnh truy vấn, xác nhận đối tác, sự kiện audit đã tối thiểu hóa hoặc trạng thái job.
- **Owner và SLA:** ai xử lý thất bại, thời hạn nội bộ và mốc cần đánh giá lại.

Để tránh ghi chi tiết dữ liệu cá nhân vào tài liệu kiểm thử, nên dùng tên trường, schema, tham chiếu không chứa bí mật và fixture giả.

## 5. Bắt đầu bằng mô hình trạng thái yêu cầu

Luồng xuất, sửa và xóa có thể yêu cầu xác minh danh tính, xét ngoại lệ, phê duyệt hoặc xử lý bất đồng bộ. Test cần biết trạng thái **có ý nghĩa** chứ không chỉ các mã HTTP.

Một mô hình tham khảo:

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> IdentityVerification
    IdentityVerification --> Rejected: Không xác minh được / không đủ thẩm quyền
    IdentityVerification --> Scoped: Đủ điều kiện tiếp nhận
    Scoped --> InProgress: Xác định phạm vi & căn cứ
    InProgress --> PartiallyCompleted: Có service hoặc đối tác chưa phản hồi
    PartiallyCompleted --> InProgress: Retry / xử lý ngoại lệ
    InProgress --> Completed: Mọi tác vụ trong phạm vi đã xác minh
    InProgress --> ExceptionRecorded: Có phần được giữ theo căn cứ
    ExceptionRecorded --> Completed: Đã ghi nhận và phản hồi kết quả phù hợp
    Received --> Cancelled: Hủy yêu cầu khi được phép
    Rejected --> [*]
    Cancelled --> [*]
    Completed --> [*]
```

**Lưu ý:** đây là ví dụ nội bộ, không phải danh mục trạng thái pháp lý bắt buộc. Một yêu cầu có thể cần báo người dùng về phần đã xử lý, phần còn được giữ và lý do ở mức phù hợp; không nên gộp mọi trường hợp vào “success”.

### 5.1. Invariant xuyên suốt

Bất kể yêu cầu thuộc loại nào:

1. Người gửi được **xác minh theo mức rủi ro** và có thẩm quyền với đúng chủ thể.
2. Không cho truy cập/sửa/xóa dữ liệu người khác bằng cách đổi ID trong URL hoặc body.
3. Mục đích, phạm vi và các ngoại lệ xử lý được xác định và ghi lại có kiểm soát.
4. Có `requestId` và idempotency key phù hợp để xử lý retry, tránh nhân đôi export hoặc làm mất dấu vết.
5. Audit ghi được diễn tiến, quyết định và kết quả mà **không sao chép payload cá nhân**.
6. Dữ liệu xuất hoặc bằng chứng chỉ được cung cấp cho người được phép, không lộ qua link công khai, log hoặc thông báo.
7. Hệ thống không công bố “hoàn thành” khi còn công việc bắt buộc chưa xác minh.

## 6. Kiểm thử export: đúng người, đúng dữ liệu, đúng phạm vi

Export thường kết hợp các thao tác: xác minh chủ thể → tập hợp dữ liệu từ các service → chuẩn hóa → lọc/chỉnh sửa nội dung → đóng gói → cấp quyền tải → hết hạn và dọn file.

### 6.1. Phân biệt ba lớp kiểm tra

**Lớp 1 — Quyền yêu cầu và phạm vi:** người yêu cầu có thẩm quyền? Những dữ liệu nào thuộc phạm vi, bao gồm thông tin gắn với tài khoản, dữ liệu phát sinh và các giới hạn áp dụng?

**Lớp 2 — Tính đúng và khả năng sử dụng:** dữ liệu đủ/chính xác trong phạm vi, đúng phiên bản, không trùng bản ghi, không mất trường cần thiết, có đơn vị thời gian/định dạng rõ ràng?

**Lớp 3 — An toàn phân phối:** file được lưu, truyền, tải và hết hạn an toàn? Link có phạm vi riêng, cần xác thực hoặc được ký ngắn hạn theo thiết kế? Có thể tải chéo chủ thể hoặc suy đoán URL không?

### 6.2. Hợp đồng export mẫu

```http
POST /v1/privacy/requests
Authorization: Bearer <authorized-user-token>
Content-Type: application/json
Idempotency-Key: demo-export-req-0001

{
  "type": "export",
  "scope": ["account", "orders", "support"]
}
```

Phản hồi minh họa:

```json
{
  "requestId": "prq_demo_001",
  "type": "export",
  "status": "received",
  "createdAt": "2026-11-30T04:00:00Z"
}
```

Sau khi xử lý, người có quyền có thể nhận một **tham chiếu tải** được bảo vệ:

```json
{
  "requestId": "prq_demo_001",
  "status": "completed",
  "artifact": {
    "format": "json",
    "downloadReference": "dl_demo_009",
    "expiresAt": "2026-12-01T04:00:00Z"
  }
}
```

`downloadReference` là tham chiếu minh họa, không phải URL công khai thực tế. Endpoint lấy file phải **kiểm tra lại danh tính và thẩm quyền** hoặc dùng cơ chế download token có hạn, phạm vi rõ và bảo vệ khi rò rỉ theo thiết kế.

### 6.3. Ma trận ca kiểm thử export

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Chủ thể A yêu cầu dữ liệu của chính A | Export chứa đúng các mục thuộc phạm vi được quyết định |
| A thay `subjectId` thành B | Bị từ chối; không tạo job, file hoặc lộ sự tồn tại của B trái chính sách |
| Nhân viên hỗ trợ không có quyền export | Bị từ chối ngay cả khi có quyền đọc hồ sơ trong UI |
| Dữ liệu phân tán ở Account, Order, Support | Bản xuất có các nhóm dữ liệu thuộc phạm vi, không bỏ sót service |
| Một service tạm lỗi | Job ở trạng thái chưa hoàn tất/partial; không phát file thiếu mà ghi “đầy đủ” |
| Bản ghi thay đổi trong lúc export | Áp dụng chính sách snapshot hoặc “as-of” nhất quán; ghi rõ mốc dữ liệu |
| Có dữ liệu của người thứ ba trong hội thoại/ticket | Xử lý đúng quy tắc cung cấp và bảo vệ quyền bên khác |
| Dữ liệu chứa Unicode, ký tự xuống dòng, số 0 đầu, múi giờ | Định dạng bảo toàn ngữ nghĩa; không sửa sai, cắt mất dữ liệu |
| Export ra JSON/CSV/ZIP | Kiểm tra encoding, schema, file name, ký tự đặc biệt và khả năng đọc |
| Tên file hoặc dữ liệu có `../`, ký tự điều khiển | Không tạo path traversal hoặc trích xuất ngoài thư mục dự kiến |
| Nội dung CSV bắt đầu bằng `=`, `+`, `-` hoặc `@` | Chống CSV formula injection nếu file có thể mở bằng bảng tính |
| URL tải đã hết hạn hoặc người dùng đổi mật khẩu/thu hồi quyền | Hành vi theo chính sách bảo mật; không có link dùng lại ngoài phạm vi |
| Nhiều yêu cầu xuất đồng thời | Không bị trộn file hoặc metadata giữa hai người |
| Export bị xóa sau hạn lưu | Không còn truy cập file qua endpoint/object store trong phạm vi kiểm soát |
| Audit và thông báo | Không chứa raw payload, token tải hoặc dữ liệu nhạy cảm trong kênh không được bảo vệ |

**Đủ dữ liệu không đồng nghĩa “xuất mọi bản ghi nội bộ”.** Phạm vi quyền truy cập/bản sao và quyền chuyển dữ liệu có thể khác nhau. Test phải dùng **quy tắc phạm vi được phê duyệt**, không tự suy rằng mọi audit log, khóa bí mật, thông tin bên thứ ba hoặc suy luận nội bộ đều phải xuất.

### 6.4. Đối chiếu file với nguồn dữ liệu

Tạo fixture có ba nhóm bản ghi:

- A có 2 đơn hàng và 1 yêu cầu hỗ trợ.
- B có 1 đơn hàng với ID khác.
- Một yêu cầu hỗ trợ của A có nội dung đề cập B, cần xử lý theo quy tắc dữ liệu người thứ ba.

Sau khi export A:

1. Kiểm tra có đúng **2 đơn + 1 ticket** được phép và đủ các trường theo contract.
2. Kiểm tra **không có dữ liệu riêng của B** ở phần liên kết sai.
3. Kiểm tra thứ tự, ngày giờ, đơn vị tiền tệ, ký tự tiếng Việt và trường tùy chọn.
4. Kiểm tra file thật được tải với quyền A, không chỉ JSON trạng thái job.
5. Xóa file xuất theo retention và xác minh không thể tải lại.

Khi quyền yêu cầu cho phép xuất một phần dữ liệu, kiểm tra rằng việc loại bỏ phần không được phép **không làm méo ý nghĩa** của phần còn lại.

## 7. Kiểm thử bảo mật khi tạo và tải file export

Export có thể biến một kho dữ liệu được phân quyền chặt thành một file dễ chia sẻ. Vì vậy, cần kiểm thử:

- **Authentication:** endpoint tạo/tải phải từ chối người chưa đăng nhập hoặc phiên đã bị thu hồi.
- **Authorization theo đối tượng:** không thể thay `requestId` hoặc `artifactId` để lấy file người khác (**BOLA/IDOR**).
- **Least privilege:** worker tổng hợp dữ liệu chỉ được đọc các nguồn cần thiết và ghi vào kho file đã chỉ định.
- **Transport và storage:** truyền qua TLS; lưu tạm và file xuất được mã hóa khi thích hợp; quyền object store không public.
- **Link lifetime:** download token hoặc presigned URL có TTL ngắn, phạm vi object rõ, xử lý download sau thu hồi phù hợp với kiến trúc.
- **Filename và content disposition:** không đưa email, số giấy tờ vào tên file hoặc URL; chống injection/đường dẫn nguy hiểm.
- **CSV/Excel injection:** phòng trường hợp giá trị người dùng bị diễn giải như công thức khi mở bảng tính; không thay đổi nội dung gốc trong bản JSON được kiểm soát nếu không cần.
- **Archive safety:** file ZIP không có entry vượt thư mục, symlink nguy hiểm hoặc tên trùng bất thường; áp dụng kiểm soát kích thước.
- **Retention:** dọn file export, phần upload tạm, cache, thumbnail và version không còn cần.
- **Logging:** không log toàn bộ file hoặc đường link có quyền tải; hạn chế thông tin trong email thông báo.

Nếu file được gửi qua email, cần đánh giá rủi ro **gửi nhầm người nhận và lưu lâu trong hệ thống thư**, thay vì mặc định email là kênh an toàn cho mọi loại dữ liệu.

## 8. Kiểm thử correction: sửa đúng nhưng không phá lịch sử hợp lệ

**Correction (đính chính)** nhằm bảo đảm dữ liệu đang dùng được cập nhật hoặc bổ sung khi không chính xác theo phạm vi và điều kiện áp dụng. Một hệ thống phân tán thường có **nguồn chuẩn**, bản sao đọc, cache, công cụ tìm kiếm, hệ thống phân tích và đối tác.

### 8.1. Ví dụ yêu cầu đính chính

Người dùng A muốn sửa số điện thoại liên hệ từ giá trị thử cũ sang giá trị thử mới:

```http
PATCH /v1/account/contact
Authorization: Bearer <authorized-user-token>
Content-Type: application/json
If-Match: "profile-v7"

{
  "phone": "+84-000-111-222"
}
```

Các giá trị ở đây là dữ liệu giả cho môi trường kiểm thử. Phản hồi đúng có thể cung cấp phiên bản mới:

```json
{
  "accountReference": "account_demo_A",
  "profileVersion": 8,
  "phone": "+84-000-111-222",
  "status": "updated"
}
```

`If-Match` được minh họa cho **kiểm soát cạnh tranh**. Nếu profile đã được người khác chỉnh từ version 7 lên 8, server có thể từ chối cập nhật cũ với `412 Precondition Failed` hoặc mã lỗi phù hợp, thay vì ghi đè dữ liệu mới.

### 8.2. Những lớp cần xác minh

| Nơi hoặc hành vi | Điều cần kiểm tra |
|---|---|
| Validation đầu vào | Kiểu, định dạng, độ dài, giá trị hợp lệ, không chấp nhận script hoặc field không được phép |
| Thẩm quyền | Người A không đổi số điện thoại của B; nhân viên cần quyền nghiệp vụ tương ứng |
| Source of truth | Trạng thái và version mới được lưu đúng; không mất trường khác |
| API/read model | API hiển thị giá trị mới, không trả cache cũ vô hạn |
| Search / cache / UI | Invalidate hoặc cập nhật đúng account và đúng thời hạn |
| Event / message | Event chứa version hoặc dữ kiện để consumer chống cập nhật out-of-order |
| Downstream processors | Những bên nhận đang dùng dữ liệu được cập nhật/thông báo khi quy định và nhiệm vụ yêu cầu |
| Log / audit | Ghi thời điểm, ai/luồng nào sửa, field nào và kết quả; không log giá trị nhạy cảm toàn văn nếu không cần |
| Hệ thống lịch sử | Không tự xóa hoặc viết lại chứng từ bắt buộc giữ nguyên; áp dụng bổ sung/đính chính theo quy trình |
| Dữ liệu phái sinh | Xem liệu quyết định, báo cáo hoặc suy luận dựa trên dữ liệu sai có cần xem xét lại không |

### 8.3. Tránh hồi sinh giá trị cũ

Kịch bản lỗi thường gặp:

1. Profile A được sửa từ version 7 thành version 8.
2. Event `ContactChanged(v8)` được xử lý.
3. Worker retry một event cũ `ContactChanged(v7)`.
4. Search index hoặc CRM ghi lại số cũ, dẫn đến correction thất bại một phần.

Cần test consumer từ chối event cũ:

```python
# Pseudocode: tài liệu minh họa, không phải triển khai đầy đủ.
def apply_contact_update(current, incoming):
    if incoming.version <= current.version:
        return current  # Bỏ bản trùng hoặc out-of-order

    return current.with_updates(
        phone=incoming.phone,
        version=incoming.version
    )
```

**Điều kiện triển khai thật:** version cần được tạo từ nguồn tin cậy, có thứ tự phù hợp phạm vi thực thể. Thao tác kiểm tra và ghi phải **nguyên tử**, chẳng hạn transaction hoặc compare-and-swap; nếu tách hai bước, race vẫn có thể ghi đè giá trị mới. Cần kiểm tra thêm duplicate delivery, retry, consumer restart và backfill.

### 8.4. Không nhầm correction với overwrite tùy tiện

Ví dụ địa chỉ giao hàng đã sử dụng trong một hóa đơn hoặc giao dịch hoàn tất có thể phải được giữ đúng **giá trị tại thời điểm phát sinh** vì ý nghĩa chứng từ. Đính chính địa chỉ hiện tại của tài khoản không nhất thiết sửa hồi tố mọi hóa đơn.

Test cần phân loại:

- **Current state:** thông tin đúng để sử dụng trong các tác vụ mới.
- **Historical fact:** trạng thái từng được ghi tại thời điểm giao dịch, có thể cần giữ nguyên và gắn giải thích/sửa bổ sung.
- **Derived copy:** thông tin được nhân bản để tra cứu và phải được cập nhật nếu tiếp tục dùng như dữ liệu hiện hành.
- **Incorrect inference:** giá trị suy luận/đánh giá sai có thể cần xem xét ảnh hưởng và cách điều chỉnh, không chỉ sửa trường gốc.

Quyết định thực tế phải theo mục đích, quy định, quyền và trách nhiệm của bên xử lý, chứ không phụ thuộc tên bảng.

## 9. Kiểm thử deletion: không chỉ xóa một hàng trong database

Deletion là luồng khó vì dữ liệu dễ tồn tại tại nhiều nơi. Kết quả yêu cầu có thể gồm: **xóa**, **vô danh hóa có kiểm chứng**, **giới hạn xử lý**, hoặc **giữ phần có căn cứ** theo quy định và phạm vi yêu cầu.

### 9.1. Quy trình điều phối xóa

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu xóa"] --> B["Xác minh người yêu cầu & phạm vi"]
    B --> C{"Có căn cứ giữ một phần?"}
    C -- "Có" --> D["Tách dữ liệu cần giữ, giới hạn mục đích và quyền"]
    C -- "Không" --> E["Xác định bản ghi và các bản sao phải xử lý"]
    D --> E
    E --> F["Ra lệnh có request ID cho nguồn, cache, index, analytics, đối tác"]
    F --> G["Thu kết quả, retry idempotent và xử lý lỗi một phần"]
    G --> H{"Đã xác minh mọi tác vụ trong phạm vi?"}
    H -- "Chưa" --> I["Pending/Partial/Exception, tiếp tục xử lý"]
    I --> G
    H -- "Rồi" --> J["Ghi chứng cứ tối thiểu và thông báo kết quả phù hợp"]
    J --> K["Kiểm tra restore/replay không hồi sinh dữ liệu"]
```

**Không nên coi “đã bắn event DeleteRequested” là hoàn tất.** Một consumer có thể offline, gửi vào DLQ, hoặc có bản sao nằm ngoài event bus.

### 9.2. Các trường hợp phải kiểm thử

| Tình huống | Kết quả đúng cần xác minh |
|---|---|
| Xóa tài khoản có dữ liệu ở nhiều service | Mỗi nơi giữ dữ liệu có nhiệm vụ, trạng thái và kết quả phù hợp |
| Request bị gửi lặp lại | Idempotent; không tạo trạng thái không nhất quán hoặc xóa nhầm |
| Service tạm mất mạng | Trạng thái partial/pending rõ; retry có giới hạn và owner |
| Consumer xử lý chậm | Không báo completed sớm; có đối soát sau thời hạn dự kiến |
| Search index còn tài liệu | Index được xóa hoặc vô hiệu khi hoàn thành; không còn hiển thị kết quả cũ |
| Cache/CDN còn dữ liệu | Invalidate/xóa cache trong phạm vi được kiểm soát |
| Event cũ được replay sau xóa | Không tái tạo thông tin đã xóa mà không có căn cứ |
| Backup được restore | Có quy trình áp lại tombstone/trạng thái hiện hành trước khi phục vụ |
| Dữ liệu giữ theo nghĩa vụ | Không xóa trái nghĩa vụ; phần giữ bị giới hạn sử dụng/đọc và ghi lý do đúng |
| Dữ liệu dùng trong phân tích | Xem khả năng liên kết, xóa hoặc biến đổi theo phạm vi áp dụng; không giả định “đã ẩn danh” chỉ vì đã hash ID |
| Đối tác chưa phản hồi | Không tuyên bố kết quả hoàn tất ở bên nhận; theo dõi xác nhận/ngoại lệ |
| Xóa nhầm đối tượng | Cơ chế định danh bảo đảm không nhầm người/tài khoản/tenant; test sự cố collision |
| Người dùng yêu cầu tiếp tục sử dụng dịch vụ | Quy trình xác định dữ liệu bắt buộc cho dịch vụ và nghĩa vụ; thông báo hệ quả phù hợp |
| Log hoặc backup không thể xóa ngay | Retention, quyền truy cập, kế hoạch xử lý và ngoại lệ được ghi; không cam kết quá mức |

### 9.3. Idempotency, tombstone và ordering

Một bản ghi có thể quay lại sau xóa do event đến trễ, snapshot cũ hoặc job đồng bộ chạy lại. Có thể dùng **tombstone** hay registry trạng thái xóa có version để chặn tạo lại.

Ví dụ sự kiện minh họa:

```json
{
  "eventType": "SubjectDeletionRequested",
  "eventId": "evt_demo_delete_3",
  "requestId": "prq_demo_delete_15",
  "subjectReference": "subject_demo_A",
  "deletionGeneration": 12,
  "requestedAt": "2026-11-30T04:00:00Z"
}
```

Đây là **định danh nội bộ giả**; trong hệ thống thật, reference và yêu cầu xóa vẫn có thể là dữ liệu cá nhân. Giới hạn người đọc event và retention. Nếu không thể giữ tombstone dưới dạng nhận dạng lâu dài vì mục đích kết thúc, cần chọn cơ chế đối chiếu hạn chế, thời hạn phù hợp và thiết kế restore an toàn.

Các invariant:

- Handler xóa **idempotent** với cùng `requestId`.
- Sau khi đã xác nhận thế hệ xóa mới hơn, event tạo/cập nhật cũ không được làm sống lại dữ liệu.
- Mỗi consumer ghi kết quả có thể kiểm chứng, không chỉ xác nhận đã nhận thông điệp.
- Nếu có ngoại lệ, dữ liệu được giữ chỉ phục vụ **mục đích còn được phép**, không tiếp tục qua marketing/analytics tùy tiện.
- Trạng thái toàn hệ thống chỉ “completed” khi đáp ứng tiêu chí đã phê duyệt; nếu chưa đạt phải hiện partial hoặc exception.

### 9.4. Xóa logic, xóa vật lý và crypto-erasure

- **Soft delete** đặt cờ ẩn khỏi giao diện. Đây **không tự động là xóa dữ liệu**: database vẫn chứa bản ghi và người có quyền khác có thể đọc.
- **Hard delete** loại bản ghi khỏi hệ thống lưu chính, nhưng có thể còn index, cache, WAL, bản sao, backup, log và export.
- **Crypto-erasure** hủy khóa giải mã để dữ liệu được mã hóa không còn truy cập được bằng khóa đó. Hiệu quả phụ thuộc việc **mọi bản còn lại đều được mã hóa** và không còn bản khóa hoặc plaintext khác.
- **Anonymization** cần đánh giá khả năng nhận dạng lại trong bối cảnh nguồn dữ liệu và người nhận; đổi email sang hash hoặc giữ ID ổn định thường vẫn có thể liên kết với cá nhân.

Test phải diễn đạt **chính xác điều được chứng minh**. Không tuyên bố “đã xóa vĩnh viễn từng byte trên mọi thiết bị lưu trữ” chỉ vì truy vấn SQL trả 0 hàng.

## 10. Backup, restore và bản sao không truy cập trực tiếp

Backup phục vụ tính sẵn sàng và khôi phục; nó cũng là nguồn rủi ro vì có thể chứa trạng thái dữ liệu **trước** khi correction/deletion.

### 10.1. Bốn bài test tối thiểu

1. **Export sau restore:** hệ thống không xuất lại hồ sơ đã được xử lý xóa nếu restore dữ liệu cũ.
2. **Correction sau restore:** nguồn chuẩn và read model không quay về phiên bản dữ liệu sai, hoặc phải được tái đồng bộ trước khi mở truy cập.
3. **Deletion sau restore:** áp dụng lại trạng thái xóa/tombstone hay cơ chế tương đương trước khi phục vụ; không để người dùng thấy bản ghi hồi sinh.
4. **Hết thời hạn backup:** backup và bản snapshot bị loại theo lịch chính sách; quyền truy cập và khả năng giải mã được kiểm soát.

Nếu hạ tầng không cho phép xóa riêng từng bản ghi khỏi bản backup bất biến, cần **quy trình bảo vệ bản sao** và chính sách vòng đời/restore đáp ứng nghĩa vụ áp dụng; không được thay thế bằng lời hứa không có khả năng chứng minh.

### 10.2. Kịch bản phục hồi mô phỏng

```text
Given:
  backup B chứa profile A version 7 và một account C chưa xóa
  hệ thống đang có profile A version 8 (đã correction)
  request xóa account C đã hoàn tất theo phạm vi

When:
  khôi phục B vào môi trường kiểm thử cô lập

Then:
  trước khi mở phục vụ, đồng bộ trạng thái hiện hành
  A phải đạt version 8 (không quay về version 7)
  C không được sống lại trái chính sách
  test xác minh cả API, search index, cache và worker
  audit ghi được bước phục hồi nhưng không ghi raw profile
```

Không chạy thử khôi phục bằng dữ liệu khách hàng thật trong môi trường không được phê duyệt; ưu tiên fixture và snapshot tổng hợp.

## 11. Kiểm thử phân quyền và xác minh danh tính

Ba thao tác có độ nhạy cao: export có thể làm lộ dữ liệu hàng loạt, correction có thể làm sai hồ sơ và deletion có thể làm gián đoạn dịch vụ hoặc mất chứng cứ.

### 11.1. Identity assurance theo rủi ro

Các test nên xem xét:

- Người đang đăng nhập có thực sự đại diện cho chủ thể yêu cầu không?
- Có cần **xác minh bổ sung** khi dữ liệu nhạy cảm hoặc truy xuất toàn bộ hồ sơ không?
- Người đại diện hợp pháp, người giám hộ hoặc tổ chức được ủy quyền được chứng minh thẩm quyền như thế nào?
- Kênh tiếp nhận có tiết lộ sự tồn tại tài khoản của người khác qua lỗi hoặc thời gian phản hồi không?
- Quy trình xác minh có **thu thêm giấy tờ nhạy cảm không cần thiết** không? Bản mới thu sẽ được bảo vệ, giới hạn lưu và xóa thế nào?
- Nếu credential bị chiếm hoặc phiên vừa thay đổi thông tin xác thực, có chính sách chống lạm dụng export không?

**Không nên biến xác minh thành rào cản quá mức với việc thực hiện quyền.** Chọn phương pháp tương xứng rủi ro và quy định, tận dụng trạng thái xác thực đáng tin khi phù hợp; lưu tối thiểu chứng cứ đã xác minh.

### 11.2. Cross-tenant và BOLA/IDOR

Thử A truy cập resource của B thông qua:

- Thay `subjectId` trong body.
- Thay `requestId` và `artifactId` trên đường tải.
- Đổi token ở giữa quá trình export.
- Gửi request có `tenantId` khác trong URL/header.
- Dùng tài khoản nhân viên quyền thấp để sửa/xóa hồ sơ ngoài phạm vi.
- Đoán object key hoặc đường dẫn file export đã tạo.

Kỳ vọng: API và worker đều kiểm tra quyền **trong ngữ cảnh tin cậy**, không chỉ kiểm tra ở giao diện. Nhận `202 Accepted` không được làm job có quyền cao tiếp tục xử lý cho đối tượng khác.

## 12. Kiểm thử hệ thống bất đồng bộ và lỗi một phần

Các luồng dữ liệu thực tế hiếm khi nằm trong một transaction duy nhất. Để test có ý nghĩa, cần chủ động gây lỗi trong môi trường thử.

### 12.1. Kịch bản lỗi có kiểm soát

| Điểm lỗi | Phương pháp thử | Bất biến phải giữ |
|---|---|---|
| Worker export ngừng giữa chừng | Kill worker trước khi đóng gói | Không phát file thiếu được coi là hoàn tất |
| Đối tác correction trả lỗi | Stub timeout hoặc 5xx | Có trạng thái pending và đường retry/escalation |
| Event deletion gửi trùng | Phát lại cùng `eventId` | Idempotent, không xóa nhầm bản ghi khác |
| Event update đến sai thứ tự | Gửi version 8 trước version 7 | Không ghi đè dữ liệu mới bằng bản cũ |
| Cache invalidation thất bại | Tắt cache adapter tạm thời | Không xác nhận completed khi điều kiện kiểm chứng bắt buộc chưa đạt |
| Search index chậm | Delay index consumer | Đối soát hậu điều kiện, không đánh đồng dữ liệu trễ với dữ liệu không tồn tại |
| Đối tác không phản hồi deletion | Stub pending quá hạn nội bộ | Theo dõi owner và trạng thái rõ, không “success giả” |
| Job xử lý đã xóa bị replay | Phát lại log cũ | Không tái tạo dữ liệu của chủ thể đã xóa |
| Người dùng đổi quyền giữa job | Thu hồi phiên/ủy quyền | Luồng cấp file và xử lý theo chính sách đã định; không lộ dữ liệu |
| Hai request correction đồng thời | Race trên cùng field | Version/precondition hoặc quy tắc giải quyết xung đột đúng |

### 12.2. Eventual consistency: kiểm tra “cuối cùng sẽ đúng” nhưng có hạn

Một service có thể cập nhật dữ liệu sau vài giây hoặc phút. Test không nên `sleep(30)` rồi tin rằng đã xong, vì có thể vừa chậm không ổn định vừa không giải thích lỗi.

Thay vào đó:

1. Xác định **mốc hoàn tất kỹ thuật** cho từng service và thời gian tối đa theo thỏa thuận nội bộ.
2. Poll hậu điều kiện theo khoảng hợp lý, có timeout hữu hạn.
3. Nếu timeout, trả test failure kèm **service, request ID, trạng thái và thời điểm**, không in dữ liệu cá nhân.
4. Kiểm tra job orchestration không đánh dấu completed trước các hậu điều kiện bắt buộc.
5. Theo dõi SLA pháp lý/đối tác riêng, không nhầm với độ trễ vài giây của pipeline.

Ví dụ helper test dạng Python:

```python
import time

def assert_eventually(predicate, *, timeout_s=10, interval_s=0.2):
    deadline = time.monotonic() + timeout_s

    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(interval_s)

    raise AssertionError("Expected postcondition was not reached")
```

Đây là helper test minh họa. Trong test thật, predicate phải kiểm tra trạng thái bằng API đáng tin, có quyền thử nghiệm và dữ liệu giả; tránh poll hệ thống sản xuất hay lộ payload trong lỗi.

## 13. Viết integration test với fixture tổng hợp

### 13.1. Bộ fixture tối thiểu

Xây dữ liệu thử **hoàn toàn giả**, có ranh giới tenant và nhiều bản sao:

| Subject | Tenant | Account | Orders | Support | Cache/index | Bên nhận |
|---|---|---|---|---|---|---|
| A | T1 | Email/số liên hệ giả A | Hai đơn giả | Một ticket có thông tin của A | Bản đọc A | Đối tác thử số 1 |
| B | T1 | Email/số liên hệ giả B | Một đơn giả | Một ticket của B | Bản đọc B | Không |
| C | T2 | Hồ sơ giả C | Một đơn giả | Không | Bản đọc C | Đối tác thử số 2 |

Những tính chất cần cố ý đưa vào fixture:

- Trùng họ tên nhưng khác `subjectId` để phát hiện **xóa nhầm do khớp tên/email**.
- Field null, chuỗi Unicode, email có dấu `+`, chuỗi chứa dấu phẩy/dấu nháy, thời gian khác múi giờ.
- Dữ liệu phải giữ theo ngoại lệ và dữ liệu phải xóa trong cùng một tài khoản.
- Một bản sao ở cache/index, một event trong DLQ và một file trong object storage.
- Một phiên bản correction mới và một event cũ đến muộn.
- Một đối tác phản hồi thành công, một đối tác trả lỗi.
- Một tài khoản thuộc tenant khác để kiểm tra **không thao tác chéo người**.

**Tuyệt đối không dùng dữ liệu khách hàng thật làm fixture chia sẻ hoặc snapshot test công khai.** Nếu cần thử trên dữ liệu có nguồn gốc sản xuất, phải qua quy trình phê duyệt riêng, xử lý giảm nhận dạng và kiểm soát môi trường, không giả định xóa tên là đủ.

### 13.2. Ví dụ pytest minh họa về export

Giả sử môi trường thử cung cấp các fixture `privacy_api`, `tokens` và `fixture_state`; đây là interface minh họa, không phải thư viện tự có.

```python
def test_export_cannot_be_downloaded_by_another_subject(
    privacy_api, tokens, fixture_state
):
    # Chỉ sử dụng subject giả trong môi trường thử.
    request_id = privacy_api.request_export(
        token=tokens["A"],
        scope=["account", "orders"],
    )

    privacy_api.wait_for_terminal_state(request_id, timeout_s=30)

    response_a = privacy_api.download_export(
        token=tokens["A"],
        request_id=request_id,
    )
    assert response_a.status_code == 200

    response_b = privacy_api.download_export(
        token=tokens["B"],
        request_id=request_id,
    )
    assert response_b.status_code in (403, 404)

    payload = response_a.json()
    assert payload["account"]["id"] == fixture_state["A"]["id"]
    assert all(
        order["ownerId"] == fixture_state["A"]["id"]
        for order in payload["orders"]
    )
```

Test cần được bổ sung trường hợp tenant khác, JWT hết hạn, job còn pending, file đã hết hạn, không có scope export, file export chứa nội dung bên thứ ba và artefact lưu quá retention.

### 13.3. Ví dụ pytest về correction, cache và event cũ

```python
def test_correction_is_not_overwritten_by_old_event(
    privacy_api, accounts, events, search
):
    account_id = accounts.fake_account_a_id
    old_version = accounts.get_version(account_id)

    privacy_api.correct_contact(
        account_id=account_id,
        phone="+84-000-111-222",
        expected_version=old_version,
    )

    assert_eventually(
        lambda: search.get_phone(account_id) == "+84-000-111-222",
        timeout_s=15,
    )

    # Tái phát sự kiện giả lập cũ để thử chống replay/out-of-order.
    events.publish_old_contact_event(
        account_id=account_id,
        version=old_version,
        phone="+84-000-999-999",
    )

    assert_eventually(
        lambda: search.get_version(account_id) > old_version,
        timeout_s=15,
    )
    assert search.get_phone(account_id) == "+84-000-111-222"
```

Trong triển khai thật, cần kiểm tra **version và dữ liệu đúng sau khi consumer đã xử lý sự kiện cũ**, không chỉ kiểm tra tức thời trước khi event đến. Có thể chờ consumer offset hoặc xác nhận đã tiêu thụ event để tránh false pass.

### 13.4. Ví dụ pytest về deletion và idempotency

```python
def test_deletion_is_idempotent_across_retries(
    privacy_api, stores, tokens, fixture_state
):
    subject_id = fixture_state["A"]["id"]
    key = "demo-delete-idempotency-A"

    first = privacy_api.request_deletion(
        token=tokens["A"], idempotency_key=key
    )
    second = privacy_api.request_deletion(
        token=tokens["A"], idempotency_key=key
    )

    assert first.request_id == second.request_id

    privacy_api.wait_for_terminal_state(
        first.request_id, timeout_s=30
    )

    # Các truy vấn sau phải có quyền kiểm thử phù hợp
    # và chỉ kiểm tra dữ liệu thuộc phạm vi phải xóa.
    assert not stores.account.has_active_personal_data(subject_id)
    assert not stores.search.has_personal_document(subject_id)
    assert not stores.cache.has_subject_profile(subject_id)

    # B vẫn phải còn nguyên.
    assert stores.account.has_active_personal_data(
        fixture_state["B"]["id"]
    )
```

**Điểm giới hạn của ví dụ:** test cần biết rõ phạm vi đã xác định, kể cả ngoại lệ lưu giữ hợp lệ. Không nên khẳng định “không còn mọi loại dữ liệu cá nhân” nếu có chứng từ hoặc audit được giữ có căn cứ. Test thực tế phải đối soát tất cả service/đối tác và kiểm thử khôi phục/replay riêng.

## 14. Kiểm tra bằng chứng và tránh tạo bản sao dữ liệu mới

Một bài test “đủ bằng chứng” có thể trả lời:

- Yêu cầu nào, ai đã xác minh và ai chịu trách nhiệm?
- Đã quyết định phạm vi dữ liệu và ngoại lệ nào?
- Service nào được yêu cầu, kết quả gì và lúc nào?
- Phần export nào đã được tạo, ai được tải, link đã hết hạn và file đã được dọn chưa?
- Correction đã cập nhật phiên bản nào và có bị ghi đè ngược không?
- Deletion đã được đối soát ở những kho nào và đối tác nào còn chờ?
- Có test nào được chạy lại sau lỗi, cập nhật schema hoặc restore không?

Một bản audit trạng thái minh họa:

```json
{
  "privacyRequestId": "prq_demo_015",
  "requestType": "deletion",
  "status": "partially_completed",
  "subjectReference": "subject_demo_A",
  "verified": true,
  "processingResults": [
    {"system": "account", "status": "completed"},
    {"system": "search", "status": "completed"},
    {"system": "partner_demo", "status": "pending"}
  ],
  "exceptions": [
    {"category": "billing_records", "decision": "retain_restricted"}
  ],
  "lastReviewedAt": "2026-11-30T05:00:00Z"
}
```

Đây là dữ liệu giả. Trong ứng dụng thật, `subjectReference` và lịch sử yêu cầu có thể là dữ liệu cá nhân và phải có giới hạn truy cập, thời hạn lưu và mục đích thích hợp.

### 14.1. Không ghi bằng chứng bằng screenshot chứa dữ liệu thật

Tránh:

- Chụp màn hình đầy đủ thông tin sức khỏe, tài chính hoặc chứng từ thật để đính kèm ticket QA.
- Gắn file export chứa dữ liệu cá nhân vào hệ thống lỗi có nhiều người truy cập.
- Ghi access token, URL tải hoặc chuỗi JSON nhạy cảm vào CI log.
- Lưu database dump production trong pipeline kiểm thử.
- Dùng hash email không có bảo vệ và kết luận “đã ẩn danh”.

Thay vào đó, dùng ID giả, kết quả `PASS/FAIL`, thống kê số bản ghi, checksum/hàm băm có đánh giá phù hợp, log truy xuất có quyền và đường dẫn tới kho bằng chứng hạn chế. **Checksum của nội dung có miền nhỏ cũng có thể bị đối chiếu**, nên không công bố tùy tiện.

## 15. Phân định “hoàn tất”, “đang xử lý” và “ngoại lệ”

Một lỗi sản phẩm thường gặp là cứ nhận yêu cầu thành công thì hiển thị:

> “Dữ liệu của bạn đã được xóa hoàn toàn.”

Thông báo này có thể không đúng khi một dịch vụ đang chờ, có chứng từ được giữ hoặc bản sao lưu có thời hạn riêng.

Cần test ngữ nghĩa phản hồi:

| Trạng thái thực tế | Thông điệp phù hợp hơn | Điều nên kiểm thử |
|---|---|---|
| Đã tiếp nhận, chưa chạy | “Đã nhận yêu cầu; đang xác minh/xử lý” | Không hứa kết quả hoàn tất |
| Export đang tổng hợp | “Đang chuẩn bị bản dữ liệu” | Không cấp file thiếu hoặc chưa được bảo vệ |
| Correction nguồn đã sửa, bản sao đang đồng bộ | “Đang cập nhật trên các hệ thống liên quan” nếu cần | Quyết định thời điểm nào được xác nhận hoàn thành |
| Deletion còn service chưa phản hồi | “Một phần đang chờ hoàn tất” | Có owner, retry, theo dõi và thời hạn phù hợp |
| Có dữ liệu giữ theo căn cứ | “Một số dữ liệu được giữ theo điều kiện áp dụng” | Giải thích phù hợp, không tiết lộ bí mật người khác |
| Các tác vụ trong phạm vi đã hoàn tất | “Đã xử lý yêu cầu theo phạm vi được xác nhận” | Có bằng chứng đối soát đầy đủ và kết quả đúng |

**Độ minh bạch là một thuộc tính có thể kiểm thử.** Người dùng cần hiểu điều đã được làm và phần còn lại trong phạm vi hợp lệ; đây là cơ sở quản lý quyền chủ thể và niềm tin.

## 16. Những chỉ số hữu ích cho kiểm thử và vận hành

| Chỉ số | Điều phản ánh | Rủi ro khi hiểu sai |
|---|---|---|
| Tỷ lệ luồng có kiểm thử E2E | Mức bao phủ export/correction/deletion | Test pass không bảo đảm toàn bộ hệ thống nếu inventory thiếu |
| Tỷ lệ service/processor có contract | Khả năng thực hiện yêu cầu qua nhiều nơi | Có contract nhưng không kiểm tra thực tế vẫn có thể lỗi |
| Thời gian đến trạng thái hoàn tất | Hiệu suất và khả năng đáp ứng | Không thay thời hạn pháp lý áp dụng |
| Số yêu cầu partial/exception | Chỗ còn vướng trong xử lý | Ngoại lệ có căn cứ không nhất thiết là lỗi |
| Tỷ lệ callback/event cũ bị chặn | Hiệu quả chống replay và hồi sinh dữ liệu | Tín hiệu cao có thể do pipeline lỗi cần sửa |
| Số file export còn sau TTL | Rủi ro tồn lưu dữ liệu sau khi cung cấp | Cần kiểm kê bản sao, cache, object version |
| Tỷ lệ correction đồng bộ đúng | Tính chính xác trên các read model | Kiểm tra tại một endpoint không đủ |
| Độ bao phủ backup/restore tests | Khả năng bảo vệ trạng thái sau khôi phục | Không nên dùng production dump thiếu kiểm soát |
| Số lỗi BOLA/IDOR ở quyền export/xóa/sửa | Bảo vệ quyền theo đối tượng | Phải kiểm tra cả worker và đường tải file |
| Độ đầy đủ của audit, owner và phản hồi đối tác | Tính kiểm chứng của quy trình | Audit quá chi tiết có thể tạo rủi ro riêng tư mới |

Chỉ số phải phục vụ **quản lý rủi ro đối với cá nhân**, không chỉ tối ưu tốc độ xử lý ticket. Một export nhanh nhưng lộ người khác là thất bại nghiêm trọng; deletion “nhanh” nhưng chưa kiểm tra bản sao cũng không đáng tin.

## 17. Tích hợp test vào SDLC và quản lý thay đổi

Đưa các bài test vào quy trình xây dựng/phát hành:

1. **Thiết kế:** xác định mục đích, căn cứ, phạm vi quyền, data inventory, luồng và owner; tham gia DPIA/PIA khi cần.
2. **Contract review:** mọi API, event, schema hoặc SDK mới phải trả lời sẽ ảnh hưởng export/correction/deletion thế nào.
3. **Unit tests:** validation, idempotency, kiểm tra version, rule chọn bản ghi, mapping dữ liệu.
4. **Integration tests:** API ↔ source of truth ↔ cache/search/event/đối tác giả lập, kiểm tra quyền theo đối tượng.
5. **End-to-end tests:** từ yêu cầu được xác minh tới kết quả thực và audit; có failure injection.
6. **Restore/replay tests:** bảo đảm dữ liệu đã sửa/xóa không bị ghi ngược từ nguồn cũ.
7. **Release gate:** test quan trọng PASS, điểm mù được đánh giá, tác động tới người dùng được phê duyệt.
8. **Vận hành:** giám sát trạng thái partial, thời hạn, bên xử lý và định kỳ thử lại trên dữ liệu giả.

### 17.1. Điều gì kích hoạt kiểm thử lại?

- Thêm bảng/cột chứa PII, loại dữ liệu hoặc dữ liệu suy luận mới.
- Thêm service, topic, DLQ, read model, index hoặc nhà cung cấp.
- Đổi cách định danh user, tenant, business reference.
- Thay phiên bản API export hoặc format dữ liệu.
- Đổi retention, kiến trúc backup hoặc cơ chế xóa.
- Bổ sung quyền cho nhóm nhân viên hoặc kênh tiếp nhận yêu cầu.
- Bắt đầu một mục đích xử lý mới, thay đổi chính sách, nghĩa vụ hoặc đánh giá DPIA.
- Xảy ra sự cố export sai người, correction hồi sinh dữ liệu cũ hoặc deletion không hoàn tất.

**Không chỉ test “happy path” khi thêm tính năng.** Một thay đổi trong hệ thống phân tích không dùng trực tiếp API quyền chủ thể vẫn có thể tạo một bản sao mới cần xuất/sửa/xóa hoặc có ngoại lệ được quản lý.

## 18. Tình huống tích hợp: ứng dụng thương mại điện tử

**Bối cảnh:** người dùng A có tài khoản, hai đơn hàng, một yêu cầu hỗ trợ và lựa chọn marketing. Dữ liệu tồn tại ở Account, Order, Support, Search và nhà cung cấp email. Một số hóa đơn có nghĩa vụ lưu giữ riêng.

### 18.1. Yêu cầu export

A yêu cầu bản sao dữ liệu thuộc phạm vi được phép. Nhóm kiểm thử:

- Xác minh token của A không dùng để xuất dữ liệu B.
- Tạo file gồm Account/Order/Support được phép; thông tin của người thứ ba được xử lý đúng.
- Kiểm tra JSON/CSV có tiếng Việt và dữ liệu ngày giờ đúng.
- Kiểm tra file chỉ tải với quyền A, link hết hạn, không còn file sau TTL.
- Gây lỗi Support để bảo đảm hệ thống không phát file thiếu với nhãn `completed`.

### 18.2. Yêu cầu correction

A sửa email liên hệ. Nhóm kiểm thử:

- Nguồn chuẩn nhận email mới sau xác minh phù hợp.
- Search, notification và hệ thống email dùng giá trị mới theo mục đích, không gửi tin mới tới địa chỉ cũ khi không còn phù hợp.
- Event `AccountUpdated(v7)` đến sau `AccountUpdated(v8)` không ghi đè dữ liệu.
- Hóa đơn cũ, nếu phải giữ theo nghĩa vụ, được xử lý theo quy trình sửa chứng từ đúng thay vì tự viết lại lịch sử.
- Audit ghi kết quả mà không phơi bày email đầy đủ không cần thiết.

### 18.3. Yêu cầu deletion

A gửi yêu cầu xóa, nhưng vẫn có chứng từ giao dịch phải giữ theo căn cứ áp dụng. Nhóm kiểm thử:

- Account, hồ sơ hỗ trợ và bản sao không còn mục đích được xóa hoặc hạn chế xử lý đúng phạm vi.
- Search, cache, analytics và bên xử lý nhận được tác vụ thích hợp; đối soát kết quả.
- Bản chứng từ còn phải giữ được tách quyền và mục đích, không còn dùng để marketing.
- Thử một consumer offline, sau đó retry, để đảm bảo trạng thái partial không bị che giấu.
- Restore một bản backup cũ trong môi trường cô lập; trạng thái deletion không bị mất.
- Báo kết quả rõ phần đã xử lý và phần còn giữ theo căn cứ, không tuyên bố xóa tuyệt đối sai thực tế.

**Bài học:** cùng một người có thể cần **nhận bản sao, sửa thông tin và xóa** ở những thời điểm khác nhau. Test phải bảo đảm thay đổi được thực thi **theo đúng quyền, mục đích và vòng đời**, không biến một thao tác quyền riêng tư thành sự cố mới.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “API export trả 200 là đủ.” | Phải kiểm tra file thật, phạm vi, phân quyền, tính đúng, link tải và dọn file. |
| “Export toàn bộ database là đầy đủ nhất.” | Có thể lộ người khác, bí mật nội bộ, dữ liệu ngoài phạm vi và bản sao không cần thiết. |
| “Có JSON thì chắc chắn đáp ứng quyền portability.” | Định dạng, loại dữ liệu, điều kiện và quyền khác nhau theo quy định; phải xác định đúng phạm vi. |
| “Sửa profile ở DB chính là xong correction.” | Cache, search, event, read model và đối tác có thể còn giá trị cũ. |
| “Đã gửi event correction thì mọi nơi đã cập nhật.” | Cần xác minh consumer, lỗi, version, replay và đối soát trạng thái. |
| “Soft delete là xóa dữ liệu vĩnh viễn.” | Cờ ẩn không xóa bản ghi ở kho nguồn, backup, index và bản xuất. |
| “Xóa ở Account là xóa toàn hệ thống.” | Có nhiều bản sao và người nhận, phải quản lý data lineage. |
| “Retry event deletion không có vấn đề gì.” | Nếu không idempotent và kiểm tra đối tượng, có thể xóa nhầm hoặc hồi sinh dữ liệu. |
| “Bản backup không thể xóa lẻ nên khỏi kiểm tra.” | Phải kiểm tra retention, quyền, restore và chống hồi sinh dữ liệu. |
| “Xóa dữ liệu đồng nghĩa xóa chứng từ có nghĩa vụ giữ.” | Cần xác định ngoại lệ/căn cứ giữ hợp lệ và hạn chế xử lý phù hợp. |
| “Test bằng dữ liệu khách hàng thật mới chính xác.” | Fixture tổng hợp và mô phỏng đủ nhiều lỗi thường an toàn hơn; dữ liệu thật cần phê duyệt riêng. |
| “Chỉ cần log toàn bộ dữ liệu để làm chứng cứ.” | Việc này tạo thêm kho PII, token và rủi ro tiết lộ. |
| “Một lần test PASS sẽ đúng mãi.” | Thêm service, SDK, schema, mục đích hoặc đổi retention có thể tạo lỗ hổng mới. |

## 20. Checklist triển khai

- [ ] Phân biệt rõ export/copy, portability, correction và deletion theo phạm vi và nghĩa vụ áp dụng.
- [ ] Có data inventory cập nhật: service nguồn, bản sao, đối tác, log, backup, cache, index, data warehouse.
- [ ] Các yêu cầu được xác minh danh tính và thẩm quyền tương xứng rủi ro, không thu thêm dữ liệu nhạy cảm vô ích.
- [ ] Có kiểm thử BOLA/IDOR, cross-tenant và quyền tải file export.
- [ ] Export đủ dữ liệu trong phạm vi, không lộ người thứ ba, có định dạng/encoding hợp lệ, có bảo vệ link và TTL.
- [ ] Không phát file export thiếu hoặc sai phiên bản dưới trạng thái “completed”.
- [ ] Correction áp dụng đúng nguồn chuẩn, kiểm tra version/concurrency và đồng bộ bản sao phù hợp.
- [ ] Có test event out-of-order, duplicate, retry và restore để không hồi sinh dữ liệu cũ.
- [ ] Deletion phân loại bản ghi phải xóa, được giữ có căn cứ và cần hạn chế xử lý.
- [ ] Có điều phối deletion với trạng thái từng service/đối tác, owner, retry và bằng chứng hoàn tất.
- [ ] Search index, cache, file, object versions, analytics, log và bản sao được xử lý theo phạm vi.
- [ ] Backup/restore được thử bằng fixture tổng hợp; không phục vụ lại dữ liệu đã sửa/xóa sai quy trình.
- [ ] Audit không chứa credential, full payload hoặc file export; có phân quyền và thời hạn giữ rõ.
- [ ] Test kiểm tra trạng thái partial/failure/exception và thông báo người dùng đúng thực tế.
- [ ] Có test tự động trong CI, đối soát vận hành, failure injection và điều kiện kiểm thử lại khi thêm luồng dữ liệu.
- [ ] Đã xem xét tác động Privacy by Design, thông báo minh bạch, quyền chủ thể, bên xử lý, lưu giữ và DPIA/PIA nếu rủi ro yêu cầu.

## 21. Tự kiểm tra

**Câu 1.** Một API export trả `200 OK` và file ZIP tải được. Có thể kết luận bài test thành công không?

**Gợi ý:** Chưa. Cần kiểm tra quyền người tải, dữ liệu bên trong, phạm vi người thứ ba, định dạng, an toàn link, TTL, các service bị thiếu và các file tạm.

**Câu 2.** A có thể thay `requestId` để tải file export của B. Đây là lỗi gì và nên thử ở đâu?

**Gợi ý:** Lỗi kiểm tra quyền theo đối tượng (BOLA/IDOR). Phải thử API tải, metadata, object store và worker cấp file, không chỉ giao diện.

**Câu 3.** Profile đã sửa đúng ở database nhưng search index vẫn hiển thị số điện thoại cũ. Correction đã hoàn tất chưa?

**Gợi ý:** Phải đối chiếu contract và thời hạn nhất quán. Nếu index còn được sử dụng như dữ liệu hiện hành và cần đồng bộ, chưa thể xác nhận hoàn tất theo phạm vi đó.

**Câu 4.** Event version 9 đến trước version 8. Điều gì có thể xảy ra và nên bảo vệ thế nào?

**Gợi ý:** Consumer có thể ghi ngược dữ liệu cũ. Kiểm tra version đáng tin, cập nhật nguyên tử, idempotency và kiểm thử out-of-order/replay.

**Câu 5.** User yêu cầu xóa; bản ghi chính đã bị xóa nhưng backup tháng trước vẫn chứa dữ liệu. Có thể tuyên bố “xóa vĩnh viễn khỏi mọi nơi” không?

**Gợi ý:** Không. Cần xác định nghĩa vụ/khả năng xóa backup, lịch lưu, bảo vệ backup và kiểm thử restore không hồi sinh dữ liệu trái chính sách.

**Câu 6.** Một hóa đơn phải giữ theo nghĩa vụ áp dụng, nhưng hồ sơ marketing của người đó phải xóa. Quy trình đúng là gì?

**Gợi ý:** Phân loại theo căn cứ/mục đích: giữ phần có nghĩa vụ trong phạm vi tối thiểu, giới hạn dùng sai mục đích; xử lý xóa dữ liệu marketing và phản hồi minh bạch.

**Câu 7.** Hai yêu cầu deletion gửi cùng `Idempotency-Key` tạo hai job xóa khác nhau. Vì sao đáng lo?

**Gợi ý:** Khó đối soát, tăng khả năng race hoặc xóa nhầm, không chứng minh idempotency. Thiết kế cần xử lý trùng an toàn và đưa về một kết quả có thể kiểm chứng theo phạm vi.

**Câu 8.** Một worker correction trả về thành công nhưng đối tác email chưa xác nhận cập nhật. Hệ thống có nên báo “đã sửa trên mọi hệ thống” không?

**Gợi ý:** Không nếu kết quả của đối tác thuộc phạm vi phải cập nhật. Cần trạng thái pending/partial, retry/escalation và thông báo đúng mức.

**Câu 9.** Test dùng email thật và file export khách hàng trong CI log để dễ kiểm tra. Hậu quả là gì?

**Gợi ý:** Tạo bản sao dữ liệu cá nhân ngoài mục đích, mở rộng người có quyền xem, tăng nguy cơ rò rỉ. Nên dùng fixture giả và bằng chứng tối thiểu.

**Câu 10.** Vì sao phải test lại khi thêm data warehouse mới dù API quyền chủ thể không thay đổi?

**Gợi ý:** Warehouse là một bản sao mới có thể thuộc phạm vi export/correction/deletion hoặc có ngoại lệ cần quản lý; test cũ không bao phủ luồng mới.

### Ghi nhớ cốt lõi

**Kiểm thử export, correction và deletion** không dừng ở việc kiểm tra endpoint trả trạng thái thành công. Cần chứng minh **đúng người, đúng phạm vi, đúng mục đích, đúng dữ liệu và đúng vòng đời** qua mọi service, bản sao và bên xử lý. Export phải đầy đủ trong phạm vi nhưng bảo vệ người khác; correction phải lan truyền chính xác và chống dữ liệu cũ ghi đè; deletion phải quản lý ngoại lệ, retry, backup và nguy cơ hồi sinh dữ liệu. Bằng chứng cần đủ để kiểm chứng, nhưng **không được trở thành kho dữ liệu cá nhân mới**. Đó là cách biến quyền của chủ thể dữ liệu và Privacy by Design thành những điều kiện có thể thử nghiệm, giám sát và cải tiến.
