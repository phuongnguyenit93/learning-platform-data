# Xác định phạm vi chủ thể bị ảnh hưởng khi xảy ra sự cố dữ liệu

> **Chương:** Sự cố và vi phạm dữ liệu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập và thông báo minh bạch đến thực hiện quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **chủ thể dữ liệu bị ảnh hưởng** là ai và vì sao số bản ghi, số tài khoản, số tệp hoặc số lượt truy cập không đồng nghĩa số người bị ảnh hưởng.
2. Tổ chức điều tra có thể kiểm chứng để xác định **dữ liệu nào, thuộc ai, ở hệ thống nào và bị tác động trong khoảng thời gian nào**.
3. Phân biệt **đã xác nhận bị ảnh hưởng, có khả năng bị ảnh hưởng, chưa đủ căn cứ kết luận và đã được loại trừ bằng bằng chứng**.
4. Kết hợp bằng chứng truy cập, phiên bản dữ liệu, quan hệ giữa các bảng, bản sao, bên xử lý dữ liệu và log để lập danh sách chủ thể có kiểm soát.
5. Đếm người không trùng, giải quyết trường hợp thiếu ánh xạ, ước lượng phạm vi với giả định rõ ràng, cập nhật kết luận khi xuất hiện chứng cứ mới.
6. Bảo vệ dữ liệu trong quá trình điều tra và chuyển kết quả đủ tin cậy cho đánh giá rủi ro, quyết định thông báo, khắc phục và hậu kiểm.

## 2. “Phạm vi chủ thể bị ảnh hưởng” thực sự là gì?

Một sự cố dữ liệu có thể liên quan tới **tính bí mật**, **tính toàn vẹn** hoặc **tính sẵn sàng** của dữ liệu cá nhân:

- **Bí mật:** Người không được phép có khả năng truy cập, xem, sao chép hoặc nhận dữ liệu cá nhân.
- **Toàn vẹn:** Dữ liệu cá nhân bị sửa, xóa, ghi sai hoặc không còn đáng tin cậy.
- **Sẵn sàng:** Dữ liệu không thể truy cập hoặc sử dụng đúng lúc, có thể làm gián đoạn quyền lợi hay dịch vụ thiết yếu của cá nhân.

Theo GDPR, định nghĩa *personal data breach* tại Điều 4(12) bao gồm vi phạm an toàn dẫn đến phá hủy, mất, thay đổi, tiết lộ hoặc truy cập trái phép hay bất hợp pháp đối với dữ liệu cá nhân được truyền, lưu trữ hoặc xử lý. **Không cần chứng minh đã có tệp bị tải xuống mới bắt đầu đánh giá nguy cơ ảnh hưởng.** Luật và nghĩa vụ thông báo tại từng nơi có thể dùng tiêu chí riêng; cần kiểm tra phạm vi pháp lý áp dụng.

**Phạm vi chủ thể bị ảnh hưởng** là tập hợp những người mà dữ liệu cá nhân liên quan đến họ đã, hoặc theo bằng chứng hiện có có thể đã, bị tác động bởi một kịch bản sự cố cụ thể. Kết luận này luôn có **mốc thời gian, phạm vi hệ thống, loại dữ liệu, giả định và mức độ tin cậy**.

Ví dụ hư cấu: một kho lưu trữ có 50.000 tệp. Điều đó **không** có nghĩa 50.000 người bị ảnh hưởng, vì một người có thể có nhiều tệp, một tệp có thể chứa thông tin của nhiều người, một số tệp là bản sao, và một số tệp có thể nằm ngoài phần tài nguyên mà sự cố tác động.

### 2.1. Đơn vị đếm phải được xác định trước

| Đơn vị | Ví dụ | Vì sao không được nhầm với “người bị ảnh hưởng” |
|---|---|---|
| **Bản ghi** | Dòng giao dịch, dòng sự kiện | Một người có nhiều dòng; một dòng có thể chứa thông tin nhiều người |
| **Tài khoản** | Tài khoản khách hàng hoặc ứng dụng | Một người có nhiều tài khoản; tài khoản chung có thể gắn nhiều người |
| **Tệp** | Hóa đơn, hồ sơ, ảnh, bản sao lưu | Một tệp chứa nhiều người hoặc nhiều bản sao cho một người |
| **Thiết bị/phiên** | Điện thoại, session, cookie | Có thể dùng chung hoặc thay đổi; chưa đủ xác định cá nhân |
| **Chủ thể dữ liệu** | Cá nhân có dữ liệu liên quan bị tác động | Đơn vị cần xác định, có thể gồm khách hàng, nhân viên và bên thứ ba |
| **Lượt truy cập** | Request đọc API, truy vấn database | Không cho biết ngay số bản ghi hoặc số người duy nhất |

**Câu hỏi gốc:** *Những cá nhân nào có dữ liệu nằm trong phạm vi tác động?* Hãy phân biệt câu hỏi này với *bao nhiêu bản ghi đã truy xuất* và *đã chứng minh bên tấn công xem chính xác bản ghi nào*.

## 3. Bắt đầu từ định nghĩa sự cố và cửa sổ ảnh hưởng

Trước khi truy vấn dữ liệu, nhóm ứng cứu cần mô tả **ranh giới đã biết** của sự cố.

Ví dụ: một khóa truy cập tới bucket lưu trữ bị lộ từ 09:10 đến 11:40 UTC, nhưng log chỉ đủ tin cậy từ 09:30. Không nên tự động coi toàn bộ thời gian trước 09:30 là an toàn; khoảng thiếu log phải được ghi là **chưa rõ**.

Bảng điều tra ban đầu:

| Thuộc tính | Câu hỏi cần làm rõ | Bằng chứng gợi ý |
|---|---|---|
| **Thời điểm** | Lỗ hổng hoặc quyền truy cập bất thường bắt đầu/kết thúc lúc nào? | Audit log, thay đổi IAM, deployment, rotation key, ảnh chụp cấu hình |
| **Ranh giới tài nguyên** | Bucket, database, API, tenant, bảng, collection, vùng nào? | Danh mục tài nguyên, ACL, chính sách mạng, inventory, snapshot |
| **Cơ chế sự cố** | Đọc trái phép, chia sẻ nhầm, mã độc, sửa dữ liệu, mất khóa hay mất khả năng truy cập? | Sự kiện truy cập, báo cáo bảo mật, kết quả forensic, cảnh báo |
| **Quyền có thể sử dụng** | Chủ thể truy cập có thể liệt kê, đọc, tải xuống, sửa hoặc xóa gì? | Policy ở thời điểm xảy ra sự cố, quyền vai trò, khóa và scope |
| **Dữ liệu chứa trong vùng tác động** | Có loại PII nào, của ai, tính đến phiên bản nào? | Data catalog, phân loại dữ liệu, schema, manifest, sao lưu |
| **Tính đầy đủ bằng chứng** | Có log bị thiếu, xóa, lấy mẫu, lệch đồng hồ hoặc bị thay đổi không? | Chính sách ghi log, tính toàn vẹn, thời gian lưu, đối chiếu nguồn khác |

### 3.1. Đừng nhầm mốc phát hiện với mốc bắt đầu

**Thời điểm phát hiện** là lúc tổ chức nhận biết sự cố. **Thời điểm bắt đầu** có thể trước đó. **Thời điểm ngăn chặn/khắc phục** có thể muộn hơn và không đồng nghĩa mọi bản sao hoặc token đã hết hiệu lực. Cần tách các mốc trên trong hồ sơ.

### 3.2. Bắt đầu bằng phạm vi nghi ngờ, rồi thu hẹp theo chứng cứ

Nếu không thể chứng minh mọi request đã được ghi nhận, đừng kết luận “chỉ có 15 người” vì chỉ tìm thấy 15 dòng truy cập. Nhóm có thể lập **tập ứng viên bị tác động** dựa trên quyền và tài nguyên thực sự có thể bị tiếp cận, rồi đánh giá phần nào có bằng chứng xác nhận hoặc loại trừ.

Ngược lại, cũng không nên tuyên bố toàn bộ khách hàng bị ảnh hưởng khi cấu hình, phạm vi tenant và manifest chứng minh đáng tin cậy rằng một hệ thống tách biệt không hề nằm trong vùng tác động.

## 4. Năm lớp phạm vi cần xác định

Có thể chia bài toán điều tra thành năm lớp liên kết:

1. **Phạm vi kỹ thuật:** Hệ thống, dịch vụ, tài nguyên, quyền và thời gian chịu tác động.
2. **Phạm vi đối tượng dữ liệu:** Bảng, tệp, record, object version, snapshot, hàng đợi hoặc bản sao liên quan.
3. **Phạm vi chủ thể:** Cá nhân có dữ liệu trong những đối tượng đó, kể cả cá nhân không có tài khoản.
4. **Phạm vi nội dung:** Loại dữ liệu đã hoặc có thể bị ảnh hưởng; mức nhạy cảm, khả năng lạm dụng, độ chính xác và độ mới.
5. **Phạm vi kết quả:** Danh sách đã xác nhận, danh sách có khả năng, phần chưa rõ, phần loại trừ và lý do.

~~~mermaid
flowchart TD
    A["Sự cố được phát hiện"] --> B["Xác lập cửa sổ thời gian và quyền bị tác động"]
    B --> C["Xác định hệ thống, tenant, tài nguyên và phiên bản dữ liệu"]
    C --> D["Lập tập record/file ứng viên theo bằng chứng"]
    D --> E["Đối chiếu quan hệ record với các cá nhân"]
    E --> F{"Ánh xạ có đầy đủ và tin cậy?"}
    F -->|Có| G["Khử trùng lặp chủ thể theo khóa chuẩn"]
    F -->|Không| H["Giữ nhóm chưa xác định; làm rõ ánh xạ và ước lượng"]
    G --> I["Phân nhóm xác nhận / có khả năng / loại trừ"]
    H --> I
    I --> J["Đánh giá dữ liệu, tác động và quyết định thông báo"]
    J --> K["Cập nhật theo chứng cứ mới, lưu vết phiên bản kết luận"]
~~~

**Mọi mũi tên cần gắn với bằng chứng hoặc giả định được tài liệu hóa.** Không suy phạm vi chủ thể từ một bảng đếm duy nhất khi dữ liệu có nhiều quan hệ hoặc đã qua các bước biến đổi.

## 5. Xây dựng bản đồ dữ liệu trước khi đếm

Một luồng nghiệp vụ tưởng chỉ có khách hàng trực tiếp thường chứa thông tin của nhiều nhóm người:

- **Người đăng ký/tài khoản:** chủ tài khoản, người sử dụng dịch vụ.
- **Người nhận hoặc bên liên quan:** người giao nhận, người nhận quà, người liên hệ khẩn cấp.
- **Người có mặt trong nội dung:** người xuất hiện trong ảnh, tài liệu hoặc bản ghi âm.
- **Nhân viên/đối tác:** người hỗ trợ, nhà cung cấp, nhân sự nội bộ có tên/email trong ticket.
- **Trẻ em hoặc người dễ bị tổn thương:** xuất hiện trong hồ sơ học tập, sức khỏe hoặc liên hệ gia đình.

Một file hóa đơn có thể chứa người mua, người nhận hàng, người xuất hóa đơn và người liên hệ của đối tác. Nếu chỉ lấy chủ tài khoản, phạm vi có thể **thiếu các chủ thể khác**.

Bảng kiểm kê luồng dữ liệu nên có:

| Thành phần | Dữ liệu có thể chứa | Ai liên quan | Dấu vết cần tìm |
|---|---|---|---|
| Database nghiệp vụ | Hồ sơ tài khoản, đơn hàng, đối tượng tham chiếu | Khách, người nhận, nhân viên | Schema, quan hệ lịch sử, audit, snapshot |
| Object storage | Tệp đính kèm, hồ sơ, ảnh, PDF | Người tải lên và người xuất hiện trong tài liệu | Manifest, object version, phân loại nội dung |
| Search index | Bản sao phục vụ tìm kiếm | Nhiều cá nhân trong bản ghi đã index | Cấu hình index, thời gian đồng bộ, lịch sử reindex |
| Cache | Bản sao hoặc phiên truy cập | Người có hồ sơ được cache | Phạm vi cache, TTL, bản sao phân tán |
| Log/trace | ID tài khoản, URL, error context, IP, request | Người dùng, nhân viên, bên thứ ba | Retention, fields, sampling, quyền truy cập |
| Backup/export | Bản lưu lịch sử, CSV, kết quả ETL | Chủ thể trong từng phiên bản dữ liệu | Thời điểm snapshot, điểm đến, người nhận |
| Nhà cung cấp xử lý | Analytics, chăm sóc khách hàng, gửi email, lưu trữ | Người có dữ liệu được chuyển | Hợp đồng, dữ liệu gửi, kiểm toán, xác nhận bên nhận |

### 5.1. Dữ liệu hiện tại khác dữ liệu tại thời điểm sự cố

Một đơn hàng hôm nay có thể đã đổi người nhận, địa chỉ hoặc trạng thái kể từ khi bị lộ. Truy vấn **bảng hiện tại** để xác định ai trong **bản snapshot tuần trước** có thể cho kết quả sai. Cần dựa vào phiên bản dữ liệu, lịch sử quan hệ, CDC, event log hoặc snapshot tại mốc liên quan khi có thể.

### 5.2. Dữ liệu phái sinh vẫn cần đánh giá

Bản trích OCR, báo cáo phân tích, chỉ mục tìm kiếm, embedding, file xuất và dữ liệu tổng hợp có thể chứa hoặc cho phép suy luận thông tin cá nhân. Không loại trừ chúng chỉ vì đã được “xử lý” hoặc không còn có cột tên.

## 6. Chia phạm vi thành bốn nhóm bằng chứng

Hãy dùng từ ngữ có ý nghĩa rõ để tránh hứa chắc vượt chứng cứ.

| Nhóm | Định nghĩa làm việc | Ví dụ |
|---|---|---|
| **Đã xác nhận bị ảnh hưởng** | Có bằng chứng đủ tin cậy rằng dữ liệu của chủ thể bị tác động theo loại sự cố đang đánh giá. | Audit tin cậy ghi nhận đọc trái phép đối tượng chứa dữ liệu của người đó; hoặc có bằng chứng dữ liệu của họ bị sửa trái phép. |
| **Có khả năng bị ảnh hưởng** | Dữ liệu thuộc vùng có thể bị tiếp cận/tác động, nhưng chưa đủ bằng chứng xác nhận theo từng người. | Bucket công khai trong thời gian xác định, không có log đủ đầy cho từng tệp. |
| **Chưa xác định được** | Có phần record, ánh xạ hoặc khoảng thời gian thiếu dữ liệu khiến chưa thể đưa người cụ thể vào hoặc ra khỏi tập ảnh hưởng. | File cũ chỉ lưu số điện thoại không còn ánh xạ về danh tính hoặc thiếu manifest bản sao. |
| **Đã loại trừ bằng bằng chứng** | Có căn cứ phù hợp chứng minh dữ liệu nằm ngoài vùng tác động. | Tenant được tách vật lý/logic với quyền độc lập đã kiểm chứng; snapshot được tạo sau khi quyền truy cập bị chặn. |

**Điểm tinh tế:** “Chưa thấy bằng chứng truy cập” **không tương đương** “đã loại trừ”. Nhóm loại trừ cần căn cứ chủ động như ranh giới quyền, thời điểm hình thành dữ liệu hoặc tài nguyên không thể tiếp cận theo cơ chế sự cố đã xác minh.

Kết luận phải ghi **phiên bản**: phạm vi lúc 11:00 có thể khác phạm vi lúc 16:00 khi nhận được audit log từ nhà cung cấp. Các nhóm trên là trạng thái điều tra, **không mặc nhiên thay thế định nghĩa pháp lý** về “bị ảnh hưởng” hoặc ngưỡng thông báo.

## 7. Thu thập và bảo vệ bằng chứng

Việc xác định phạm vi thường đòi hỏi kiểm tra dữ liệu nhạy cảm. Điều tra thiếu kiểm soát có thể vô tình tạo một kho PII mới.

### 7.1. Nguồn bằng chứng thường gặp

- Audit của IAM, gateway, API, database, storage, CDN và hệ thống quản lý khóa.
- Quyền truy cập, vai trò, policy và cấu hình network tại **thời điểm sự cố**.
- Nhật ký thực thi job, lịch sử ETL, hàng đợi, manifest export và phiên bản object.
- Snapshots, bản sao lưu, dữ liệu CDC hoặc bản đồ quan hệ theo lịch sử.
- Hệ thống cảnh báo, EDR/SIEM, sự kiện bảo mật, dữ liệu từ nhà cung cấp.
- Báo cáo người dùng, đối tác hoặc bằng chứng hệ thống nhận dữ liệu.

### 7.2. Chất lượng và giới hạn bằng chứng

Kiểm tra: log có đầy đủ không; đồng hồ các hệ thống có đồng bộ không; có sampling không; đã hết TTL chưa; có bị xóa/thay đổi bởi chính bên gây sự cố không; request thành công là truy cập nội dung hay chỉ liệt kê metadata; lệnh truy vấn trả bao nhiêu record; dữ liệu đã bị sửa từ thời điểm đó chưa.

Đối với truy cập vào object storage, **liệt kê bucket**, **đọc metadata** và **tải object** là những hành vi khác nhau. Log cần được diễn giải theo tính năng hệ thống thực tế. Một request hoàn tất cũng có thể không chứng minh đã xem tất cả nội dung; ngược lại, việc thiếu log do cấu hình không có chức năng audit không chứng minh không có truy cập.

### 7.3. Giữ tính toàn vẹn chứng cứ

Chỉ thu phần cần thiết, sao lưu bản gốc khi có yêu cầu điều tra và lưu **thời điểm, nguồn, người thu thập, phương pháp, giá trị kiểm tra toàn vẹn** nếu quy trình forensic yêu cầu. Dùng vùng phân tích cô lập, giới hạn truy cập theo vai trò và ghi dấu hoạt động tra cứu/xuất dữ liệu. Không chỉnh sửa bản gốc để thuận tiện lọc.

Khi cần chuyển danh sách chủ thể cho bộ phận thông báo, hãy sử dụng kênh được phê duyệt, mã hóa và cơ chế kiểm soát truy cập; tránh gửi CSV chứa PII vào nhóm chat rộng hoặc đính kèm ticket công khai.

## 8. Khớp record với người: một record có thể liên quan nhiều chủ thể

Cách làm sai phổ biến là `COUNT(*)` trên một bảng, coi kết quả là số người. Phải tìm **quan hệ dữ liệu đúng tại thời điểm xảy ra sự cố**.

Ví dụ đơn hàng có thể gắn:

- Người đặt hàng.
- Người nhận hàng (có thể không có tài khoản).
- Người liên hệ hoặc đại diện thanh toán.
- Người có dữ liệu trong ghi chú hoặc ảnh đính kèm.

Giả sử các tập người này lần lượt là `B`, `R` và `C`. Số cá nhân duy nhất cần tính là:

\[
N_{\text{distinct}} = |B \cup R \cup C|
\]

Không được tính \(|B| + |R| + |C|\) nếu có người xuất hiện ở nhiều vai trò, cũng không được chỉ tính \(|B|\) nếu đơn hàng chứa dữ liệu người nhận.

### 8.1. Chuẩn định danh cần được quản trị

Ưu tiên một **khóa chủ thể nội bộ đáng tin cậy** từ hệ thống quản lý danh tính/dữ liệu, sau khi xác minh quan hệ và phạm vi tenant. Nếu có nhiều hệ thống, cần quy tắc hợp nhất nhân thân được phê duyệt, kiểm soát trường hợp nhiều tài khoản cùng người hoặc nhiều người chung một tài khoản.

Không lấy email hoặc số điện thoại làm khóa hợp nhất duy nhất nếu dữ liệu có thể được dùng chung, thay đổi hoặc nhập sai. Cũng không coi `SHA256(email)` là ẩn danh hoặc là bằng chứng hai bản ghi chắc chắn thuộc một cá nhân.

### 8.2. Xử lý chủ thể không có tài khoản

Người nhận hàng, phụ huynh, người liên hệ khẩn cấp hoặc người xuất hiện trong hồ sơ có thể không có account ID. Hãy ghi nhận **nhóm chưa có định danh chuẩn** cùng số lượng record và khả năng có nhiều người trong một record. Chỉ hợp nhất khi có chứng cứ phù hợp; không tự gán một người cho mỗi số điện thoại hoặc địa chỉ.

### 8.3. Bảo toàn quan hệ tại thời điểm sự cố

Nếu một hồ sơ đổi chủ hoặc đơn hàng đổi người nhận, phép nối hiện tại có thể dẫn tới người không liên quan. Khi có lịch sử thay đổi, dùng `valid_from`, `valid_to` hoặc version của bản ghi để xác định chủ thể đã gắn với dữ liệu **trong snapshot thực tế bị tác động**.

## 9. Ví dụ SQL: lập tập chủ thể từ các đối tượng đã xác định

Mẫu sau minh họa tư duy *chỉ đọc*, không phải truy vấn có thể chạy nguyên vẹn trên mọi cơ sở dữ liệu. Giả định đã có:

- `incident_candidate_objects(incident_id, object_id, observed_at)`: đối tượng nằm trong phạm vi cần kiểm tra.
- `object_subject_links(object_id, subject_id, role, valid_from, valid_to)`: quan hệ lịch sử giữa đối tượng và chủ thể.
- `subject_id` là định danh chuẩn đã được kiểm tra trong phạm vi tenant/phân vùng liên quan.

~~~sql
-- Mẫu đọc phục vụ phân tích, chạy trên snapshot được cấp quyền.
WITH links_at_incident AS (
    SELECT
        c.incident_id,
        c.object_id,
        c.observed_at,
        l.subject_id,
        l.role
    FROM incident_candidate_objects AS c
    LEFT JOIN object_subject_links AS l
      ON l.object_id = c.object_id
     AND l.valid_from <= c.observed_at
     AND (l.valid_to > c.observed_at OR l.valid_to IS NULL)
    WHERE c.incident_id = :incident_id
),
resolved AS (
    SELECT DISTINCT subject_id
    FROM links_at_incident
    WHERE subject_id IS NOT NULL
),
unresolved AS (
    SELECT DISTINCT object_id
    FROM links_at_incident
    WHERE subject_id IS NULL
)
SELECT
    (SELECT COUNT(*) FROM resolved) AS distinct_resolved_subjects,
    (SELECT COUNT(*) FROM unresolved) AS objects_needing_resolution;
~~~

**Cách đọc kết quả:**

- `distinct_resolved_subjects` chỉ đếm những người đã có khóa chủ thể được ánh xạ thành công trong dữ liệu và thời điểm đang xét.
- `objects_needing_resolution` là số đối tượng có ít nhất một hàng chưa xác định, **không phải số người chưa xác định**. Một object có thể chứa nhiều người hoặc bản ghi liên quan nhiều vai trò.
- Một object có thể có **cả một số chủ thể xác định được lẫn thông tin cá nhân chưa có ánh xạ** (chẳng hạn tên người trong file đính kèm). Vì vậy việc không có `NULL` trong bảng quan hệ **chưa chứng minh đã nhận diện hết người trong nội dung**.
- `observed_at` phải phù hợp phiên bản thực sự bị ảnh hưởng. Nếu có nhiều object version hoặc snapshot, cần bổ sung khóa version/manifest và thời điểm hiệu lực.
- Mẫu này chưa gồm quyền theo tenant, nội dung phi cấu trúc, ảnh, file và tính nhất quán snapshot; không đưa nguyên danh sách `subject_id` ra log, terminal hoặc báo cáo chia sẻ rộng.

Với lượng dữ liệu lớn, có thể thực thi trên bản sao phân tích cô lập, dùng bảng staging giới hạn quyền và lập kiểm tra chất lượng dữ liệu; không được sửa dữ liệu sản xuất hay mở truy cập không cần thiết.

## 10. Tính số người duy nhất và giới hạn ước lượng

Một báo cáo định lượng nên tách:

- **Số người đã xác định:** chủ thể duy nhất được ánh xạ đáng tin cậy trong tập nghi ngờ hoặc bị ảnh hưởng.
- **Số người xác nhận bị ảnh hưởng:** phần có bằng chứng đáp ứng tiêu chí xác nhận, tùy loại sự cố.
- **Số người có khả năng bị ảnh hưởng:** phần được bao phủ bởi tài nguyên/quyền bị tác động nhưng chưa xác nhận truy cập riêng lẻ.
- **Số đối tượng chưa ánh xạ:** tập cần điều tra tiếp, không tự chuyển thành số người.
- **Cận dưới/cận trên có điều kiện:** chỉ đưa ra nếu có giả định rõ và dữ liệu hỗ trợ; đôi khi không thể xác định cận trên đáng tin cậy.

### 10.1. Ví dụ số học với dữ liệu hư cấu

Một tập đơn hàng thuộc vùng nghi ngờ có:

- 1.200 bản ghi đơn hàng.
- 730 người mua duy nhất đã ánh xạ.
- 180 người nhận duy nhất đã ánh xạ.
- 45 người vừa là người mua vừa là người nhận.
- 20 bản ghi chưa xác định được **một** người nhận cụ thể; giả định được xác minh là mỗi bản ghi đó chỉ chứa **tối đa một người nhận bổ sung** ngoài những người đã tính.

Với tập ánh xạ đã giải quyết:

\[
N_{\text{resolved}} = 730 + 180 - 45 = 865
\]

Nếu mỗi bản ghi trong 20 bản chưa giải quyết có nhiều nhất một người nhận mới và không còn nhóm chủ thể nào khác chưa ghi nhận, thì số người được liên kết với tập đơn hàng **nằm trong khoảng 865 đến 885** theo các giả định đó. Con số 885 là cận trên **có điều kiện**, không phải kết luận chắc chắn. Nếu mỗi tệp có thể chứa thông tin nhiều người trong phần ghi chú/đính kèm, hoặc danh sách quan hệ không đầy đủ, không được tiếp tục dùng cận trên này.

Đối với việc tính **ai thực sự bị tác động**, còn phải xét tập record trong phạm vi có thể bị truy cập, tính đầy đủ của log và loại sự cố. Một phép đếm đối tượng chưa tự nó chứng minh đã có truy cập trái phép vào mọi record.

### 10.2. Một số lỗi định lượng phổ biến

- Cộng số lượng từng hệ thống mà không khử trùng lặp người.
- Dùng `COUNT(DISTINCT account_id)` trong khi một người có nhiều tài khoản hoặc hồ sơ gia đình.
- Dùng bản dữ liệu hiện tại thay bản tại thời điểm xảy ra sự cố.
- Loại bỏ toàn bộ hàng thiếu subject ID, khiến báo cáo có vẻ chắc chắn nhưng bị thiếu.
- Báo một cận trên thiếu cơ sở về số người trong tệp phi cấu trúc.
- Xem “số request có phản hồi HTTP 200” như “số người dữ liệu đã bị đọc”.
- Coi không có bằng chứng trong log bị lấy mẫu hoặc thiếu thời kỳ lưu giữ là bằng chứng không có sự cố.

## 11. Hệ thống nhiều tenant, bản sao và dữ liệu bên thứ ba

### 11.1. Kiểm tra ranh giới tenant

Nếu hệ thống đa khách hàng (multi-tenant), phải xác minh quyền và tài nguyên theo **cả tenant lẫn object**. Một khóa có quyền ở tenant A không tự động có quyền ở tenant B, nhưng kết luận phải dựa trên policy và cấu hình tại mốc xảy ra sự cố.

Cẩn trọng với:

- Bảng dùng chung chứa dữ liệu nhiều tenant nhưng chỉ tách bằng cột `tenant_id`.
- Search index, cache hoặc data lake dùng chung.
- Job export/sao lưu có quyền rộng hơn quyền trên API thông thường.
- Sai lệch trong row-level security hoặc filter ở tầng ứng dụng.
- Tài khoản dịch vụ có quyền đọc xuyên nhiều tenant.

### 11.2. Bản sao và pipeline dữ liệu

Một record có thể nằm trong database, cache, index, data warehouse, file xuất và backup. Khi tính số người, phải **khử trùng lặp người giữa các bản sao**; khi đánh giá bề mặt sự cố, phải liệt kê **mọi nơi bản sao tồn tại**.

Không tự coi bản backup bị mã hóa là cùng mức rủi ro với bản sao plaintext nếu khóa không bị ảnh hưởng và mã hóa được xác nhận phù hợp; cũng không khẳng định “không có rủi ro” chỉ vì có gắn nhãn encrypted. Cần xem tình trạng khóa, quyền và cơ chế sự cố.

### 11.3. Dữ liệu do bên thứ ba xử lý

Nếu sự cố ở nhà cung cấp, tổ chức có thể chưa có toàn bộ log hoặc danh sách người. Cần yêu cầu bên xử lý cung cấp phạm vi tài nguyên, mốc thời gian, loại dữ liệu, manifest/danh sách đối tượng và **mức độ tin cậy** của kết quả; xác minh bằng dữ liệu đã từng chuyển tới họ và các bản sao được phép lưu.

Phân biệt **nhà cung cấp nhận dữ liệu của người dùng** với **nhà cung cấp nhận báo cáo tổng hợp không còn dữ liệu liên quan cá nhân** theo đánh giá thực tế. Hợp đồng và chính sách không thay thế chứng cứ kỹ thuật về dữ liệu đã truyền.

## 12. Sự cố toàn vẹn và sẵn sàng: phạm vi khác với lộ dữ liệu

Việc “ai bị ảnh hưởng” không chỉ phục vụ điều tra truy cập trái phép.

### 12.1. Dữ liệu bị sửa sai

Nếu một job cập nhật nhầm trường địa chỉ, phạm vi là những người có bản ghi bị thay đổi hoặc có nguy cơ bị thay đổi, kể cả khi chưa có truy cập từ bên ngoài. Cần xác định:

- Job chạy trên phiên bản dữ liệu nào, điều kiện lọc gì?
- Có transaction rollback hoặc audit trước–sau đáng tin cậy không?
- Bản ghi nào đã bị sửa thành công; bản ghi nào còn chưa rõ?
- Quy trình nào dựa trên dữ liệu sai đã tạo ra quyết định hoặc thông báo tiếp theo?

Một trường địa chỉ bị sai có thể ảnh hưởng việc giao thuốc/hàng, nên tác động thực tế có thể lớn dù không hề xảy ra “rò rỉ”.

### 12.2. Dữ liệu không thể truy cập

Nếu hồ sơ y tế, dữ liệu kế toán hoặc tài khoản quan trọng bị mất quyền truy cập, cần xác định cá nhân **không thể sử dụng dịch vụ hoặc thực hiện quyền đúng lúc**, dựa trên phạm vi dữ liệu, thời gian gián đoạn và hậu quả. Không đơn giản lấy số khách đã đăng nhập trong giờ outage làm toàn bộ số bị ảnh hưởng: người chưa đăng nhập cũng có thể phụ thuộc vào dữ liệu đó.

### 12.3. Nhiều loại tác động trong một sự cố

Sự cố ransomware có thể đồng thời gây mất khả năng truy cập, sửa dữ liệu và nghi ngờ rút dữ liệu ra ngoài. Hãy duy trì **phạm vi theo từng loại tác động**, sau đó hợp nhất danh sách chủ thể để tránh đếm người nhiều lần, đồng thời vẫn giữ thông tin người nào chịu tác động gì.

## 13. Ưu tiên rủi ro mà không làm méo phạm vi

Cần xác định loại dữ liệu trong tập ảnh hưởng: tên, thông tin liên hệ, định danh, dữ liệu xác thực, tài chính, sức khỏe, dữ liệu trẻ em, hành trình, dữ liệu quan hệ xã hội hoặc dữ liệu suy luận.

| Đặc điểm | Tại sao quan trọng |
|---|---|
| **Độ nhạy và ngữ cảnh** | Một thông tin có thể rất nhạy cảm dù trường dữ liệu nhìn đơn giản, ví dụ tên người trong chương trình hỗ trợ sức khỏe |
| **Mật khẩu/token/khóa** | Rủi ro chiếm tài khoản hoặc truy cập tiếp có thể cần hành động bảo vệ khẩn |
| **Dữ liệu trẻ em** | Cần xét nguy cơ an toàn, phụ thuộc người chăm sóc và hệ quả dài hạn |
| **Khả năng nhận diện** | Tổ hợp trường tưởng vô danh có thể được liên kết với thông tin phụ trợ |
| **Thời lượng và tính mới** | Vị trí hiện tại, số liên hệ đang hoạt động hoặc thông tin tài chính mới có thể gây tác hại khác dữ liệu cũ |
| **Mức phơi lộ** | Chỉ xem metadata, có khả năng đọc toàn bộ, xác nhận tải ra hay bị sửa có ý nghĩa khác nhau |
| **Biện pháp bảo vệ** | Mã hóa thực sự có hiệu lực, khóa không bị lộ, token vô hiệu hóa hoặc dữ liệu đã được rút gọn có thể thay đổi đánh giá |
| **Bối cảnh cá nhân** | Dữ liệu lộ có thể tạo rủi ro đặc biệt cho người dễ bị tổn thương, nhưng không phải lúc nào nhóm ứng cứu biết được điều này |

**Không loại một người ra khỏi phạm vi chỉ vì dữ liệu của họ được đánh giá rủi ro thấp.** Phạm vi *ai có dữ liệu bị tác động* và đánh giá *mức độ rủi ro đối với người đó* là hai bước liên quan nhưng khác nhau.

## 14. Lập hồ sơ kết luận có thể kiểm toán

Một hồ sơ điều tra nên cho người khác tái lập cách đi từ bằng chứng đến danh sách chủ thể, nhưng **không cần đính kèm dữ liệu cá nhân thô vào bản báo cáo rộng**.

Mẫu gợi ý:

~~~yaml
incident_id: INC-DEMO-2026-014
assessment_version: 3
assessed_at_utc: "2026-11-30T08:00:00Z"
incident_window:
  earliest_plausible_utc: "2026-11-29T09:10:00Z"
  last_exposure_utc: "2026-11-29T11:40:00Z"
  evidence_gap: "Access log unavailable for first 20 minutes"
systems_in_scope:
  - "restricted-object-storage"
data_subject_groups:
  - "account holders"
  - "shipping recipients"
data_types:
  - "contact details"
  - "delivery address"
status:
  confirmed_subjects: null
  potentially_affected_resolved_subjects: 865
  unresolved_objects: 20
  conditional_total_range: "865-885, only if assumptions hold"
assumptions:
  - "Each unresolved object contains at most one additional recipient"
  - "Object-to-subject relation version matches exposed snapshot"
evidence_references:
  - "restricted://evidence/audit-manifest-01"
owner_role: "Incident response lead"
review_needed: true
~~~

**Tất cả tên, ID, thời điểm và số liệu trong YAML là hư cấu để minh họa cấu trúc.** `confirmed_subjects: null` có nghĩa chưa có số đáng tin cậy, không phải `0`. Trường `conditional_total_range` phải xóa hoặc sửa nếu giả định không còn đúng.

### 14.1. Ghi nguồn cho từng kết luận

Đối với từng nhóm hoặc phạm vi, tài liệu hóa:

- **Kết luận:** Ví dụ “dữ liệu của nhóm X có thể đã bị truy cập”.
- **Chứng cứ hỗ trợ:** Audit, quyền IAM, ảnh chụp cấu hình, file manifest hoặc bảng quan hệ lịch sử.
- **Khoảng trống:** Log thiếu, file chưa phân loại, bên thứ ba chưa trả lời, dữ liệu chỉ có snapshot.
- **Giả định:** Mối quan hệ 1:1, mỗi tệp một chủ thể, timezone đã chuẩn hóa.
- **Người kiểm tra và thời điểm:** Ai phê duyệt bản đánh giá, cập nhật khi nào.
- **Kế hoạch xác minh:** Kiểm tra nào sẽ giảm bất định.

Đừng tự thêm danh sách họ tên vào hồ sơ tổng hợp chỉ để báo cáo “dễ đọc hơn”. Danh sách chủ thể cần nằm tại vị trí được quản lý quyền riêng, có thể nối với hồ sơ đánh giá qua ID có kiểm soát.

## 15. Phối hợp giữa các vai trò trong sự cố

| Vai trò | Trách nhiệm chính |
|---|---|
| **Incident commander/điều phối sự cố** | Thống nhất mốc thời gian, phạm vi, yêu cầu bằng chứng và phiên bản kết luận |
| **Nhóm bảo mật/forensic** | Đánh giá cơ chế truy cập/tác động, độ tin cậy log, quyền bị khai thác và chứng cứ kỹ thuật |
| **Chủ hệ thống và kỹ sư dữ liệu** | Xác định schema, lineage, snapshot, ETL, bản sao, ánh xạ record–chủ thể |
| **Chủ sản phẩm/nghiệp vụ** | Giải thích ai có dữ liệu trong hồ sơ, tác động của thay đổi dữ liệu và các quan hệ ngoài tài khoản |
| **Nhóm quyền riêng tư/pháp chế** | Đánh giá nghĩa vụ theo luật, loại dữ liệu, rủi ro, việc thông báo và quyền của chủ thể |
| **Đội liên hệ khách hàng** | Chuẩn bị kênh truyền thông an toàn, xác thực người nhận, tránh lộ thêm dữ liệu |
| **Nhà cung cấp/bên xử lý** | Cung cấp dấu vết, danh mục dữ liệu nhận, phạm vi tác động và hành động khắc phục liên quan |

Không có vai trò nào nên tự khẳng định số người chắc chắn từ một công cụ duy nhất. Phải đối chiếu giữa cơ chế sự cố, tập dữ liệu và ánh xạ cá nhân.

## 16. Liên hệ với quyết định thông báo và quyền của chủ thể dữ liệu

Kết quả xác định phạm vi hỗ trợ các quyết định về **cơ quan quản lý, cá nhân, đối tác và hoạt động khắc phục**, nhưng **không tự quyết định nghĩa vụ pháp lý**. Cần xem luật áp dụng, vai trò controller/processor, mức độ rủi ro, loại dữ liệu và mốc thời gian.

Ví dụ, theo GDPR:

- **Điều 33** quy định nghĩa vụ thông báo cơ quan giám sát khi đáp ứng điều kiện của điều luật; có mốc **72 giờ kể từ khi nhận biết** trong trường hợp áp dụng, với yêu cầu giải trình nếu chậm. Việc thông báo có thể được bổ sung theo giai đoạn nếu chưa có đủ thông tin.
- **Điều 34** liên quan thông báo tới chủ thể dữ liệu khi vi phạm có khả năng gây **rủi ro cao** đối với quyền và tự do của họ, cùng các điều kiện/ngoại lệ trong điều luật.

Đây là ví dụ pháp lý **trong phạm vi GDPR**, không phải thời hạn chung cho mọi quốc gia, mọi sự cố hay mọi tổ chức. Tại Việt Nam và nơi khác, cần đối chiếu quy định hiện hành, thẩm quyền, loại sự cố và hướng dẫn pháp chế có liên quan.

### 16.1. Đừng đợi số người hoàn hảo mới bắt đầu công việc cần thiết

Nếu chưa biết số chính xác, báo cáo nội bộ cần **nêu rõ phần đã biết, phần ước lượng và khoảng trống**. Nhóm phụ trách nghĩa vụ thông báo phải quyết định hành động theo thời hạn pháp lý và bằng chứng có được, đồng thời bổ sung đánh giá khi xuất hiện chứng cứ mới. Không tự kéo dài thời hạn chỉ để có một con số đẹp.

### 16.2. Danh sách người liên hệ khác danh sách người bị ảnh hưởng

Có người bị ảnh hưởng nhưng tổ chức không có địa chỉ liên hệ hiện hành; ngược lại, một tài khoản liên hệ có thể đại diện cho nhiều cá nhân. Khi chuẩn bị thông báo, cần tách:

1. **Ai có dữ liệu bị tác động?**
2. **Ai có thẩm quyền nhận thông tin?** (chẳng hạn đại diện hợp lệ của trẻ, người liên hệ đã xác minh)
3. **Gửi qua kênh nào để tránh rò rỉ thêm?**

Không gửi nội dung chi tiết về dữ liệu của một người sang email chỉ vì nó xuất hiện cạnh hồ sơ mà chưa xác minh quyền nhận.

## 17. Tình huống thực hành: bản xuất đơn hàng chia sẻ sai quyền

**Bối cảnh hư cấu:** Nhân viên chia sẻ nhầm thư mục báo cáo chứa danh sách đơn hàng cho một nhóm có quyền xem rộng hơn dự kiến. Hệ thống ghi nhận một số truy vấn tải tệp nhưng log trong 20 phút đầu không đầy đủ.

### 17.1. Cách điều tra sai

Nhóm vận hành thấy **1.200 dòng đơn hàng** trong tệp rồi ghi ngay “1.200 khách hàng bị ảnh hưởng”; đồng thời tuyên bố chỉ 15 khách bị tác động do có 15 dòng log tải tài liệu.

Hai kết luận đều thiếu căn cứ: số dòng không phải số người, còn 15 dòng log chưa phản ánh vùng thời gian thiếu và có thể chỉ là log request theo tệp.

### 17.2. Cách điều tra phù hợp

1. **Khóa phạm vi quyền truy cập sai** theo quy trình ứng cứu, bảo toàn bằng chứng và xác định mốc hiệu lực cấu hình.
2. **Xác định các tệp/phiên bản** thực tế đã có thể được xem trong thời gian quyền bị sai, gồm bản xuất mới, bản cũ, link chia sẻ hoặc bản sao cùng phạm vi.
3. **Kiểm tra nội dung từng loại tệp**: thông tin người đặt, người nhận, địa chỉ, ghi chú, tệp đính kèm; xác định tập chủ thể có dữ liệu trong phạm vi.
4. **Dùng ánh xạ tại thời điểm xuất** để hợp nhất người mua và người nhận, khử trùng lặp, giữ lại trường hợp thiếu ánh xạ.
5. **Kiểm tra log và bằng chứng bổ trợ** để phân nhóm đã xác nhận truy cập, có khả năng và chưa rõ; không loại trừ khoảng 20 phút thiếu log.
6. **Đánh giá loại dữ liệu và tác động** đến từng nhóm, kể cả người nhận không có tài khoản.
7. **Báo cáo phiên bản** kèm con số rõ phạm vi: số người đã ánh xạ, số đối tượng chưa xử lý, giả định, phần chắc chắn và phần còn phải xác minh.
8. **Chuyển đánh giá cho bộ phận quyền riêng tư/pháp chế** để quyết định thông báo và hành động bảo vệ cá nhân theo quy định.
9. **Kiểm tra lại quy trình xuất và chia sẻ** để ngăn sự cố lặp lại; thiết lập thử nghiệm quyền truy cập và cảnh báo.

### 17.3. Điều cần kết luận

“Chúng tôi xác định được 865 người duy nhất trong nhóm hồ sơ có thể bị tiếp cận, còn 20 đối tượng cần làm rõ quan hệ” là một phát biểu **về phạm vi ứng viên** theo dữ liệu ví dụ. Nó không đồng nghĩa “865 người chắc chắn đã bị người ngoài đọc dữ liệu”. Khi có thêm chứng cứ, số liệu và cách phân loại phải được cập nhật.

## 18. Kiểm thử chất lượng điều tra và kết quả đếm

### 18.1. Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi |
|---|---|
| Một người có 10 giao dịch bị ảnh hưởng | Chỉ đếm **một cá nhân** trong tổng người duy nhất, nhưng giữ số giao dịch riêng |
| Một đơn hàng có người mua và người nhận khác nhau | Cả hai đều được xét nếu dữ liệu của cả hai nằm trong vùng tác động |
| Một người vừa mua vừa nhận hàng | Khử trùng lặp khi quan hệ được xác minh |
| Một tệp có thông tin người thứ ba trong nội dung | Không giới hạn ánh xạ vào owner metadata |
| Bản ghi lịch sử đổi chủ | Dùng quan hệ/phiên bản tại thời điểm bị ảnh hưởng |
| Có bản sao dữ liệu trong nhiều hệ thống | Không cộng trùng người, nhưng ghi nhận đầy đủ các đường tác động |
| Phạm vi nhiều tenant | Chỉ loại trừ tenant khi có bằng chứng kiểm chứng được về ranh giới |
| Có khoảng thời gian log bị thiếu | Giữ trạng thái bất định; không coi “không có log” là “không có truy cập” |
| Có người không có account ID | Giữ phần chưa ánh xạ và điều tra tiếp, không tự loại bỏ |
| Đã ngăn chặn truy cập nhưng tệp vẫn còn ở bên nhận | Phạm vi/tác động tiếp tục được đánh giá theo dữ liệu đã chuyển, không coi ngăn chặn là xóa |
| Lỗ hổng chỉ cho sửa bản ghi | Đánh giá chủ thể bị thay đổi dữ liệu, không chỉ truy xuất |
| Một số hồ sơ đã mã hóa | Xác minh tình trạng khóa và biện pháp thực tế trước khi phân loại rủi ro |

### 18.2. Kiểm tra phép đếm bằng dữ liệu giả

Tạo bộ kiểm thử hư cấu:

~~~text
Record R1 -> Subject A (buyer), Subject B (recipient)
Record R2 -> Subject A (buyer), Subject A (recipient)
Record R3 -> Subject C (buyer), Subject unknown (recipient)
Record R4 -> Subject B (buyer)
~~~

Kết quả đúng cho phần ánh xạ được là **A, B, C = 3 người duy nhất**; thêm **1 quan hệ người nhận chưa xác định**. Không được tự báo “4 người” hay “5 người” khi chưa biết người nhận thứ hai là A/B/C hay người mới. Nếu hồ sơ R3 có tệp đính kèm chứa nhiều người khác, chỉ số thiếu ánh xạ phải phản ánh thêm phạm vi chưa được phân tích.

Bài test nên đối chiếu kết quả với cách đếm độc lập, kiểm tra biên thời gian, hợp nhất theo tenant, bản snapshot và quyền truy cập nơi chạy truy vấn.

### 18.3. Kiểm thử bảo mật của quy trình điều tra

Xác minh người ngoài nhóm ứng cứu không thể tải bảng ánh xạ đầy đủ; danh sách chủ thể không bị ghi vào log; tệp tạm và bản xuất phân tích được quản lý TTL; thao tác tra cứu được audit; thông báo thử nghiệm gửi đến tài khoản giả; yêu cầu xóa/bảo toàn chứng cứ không phá hủy thông tin cần cho điều tra hợp lệ.

## 19. Checklist trước khi chốt phạm vi

- [ ] Đã ghi rõ **loại sự cố**: bí mật, toàn vẹn, sẵn sàng hoặc kết hợp.
- [ ] Có mốc thời gian bắt đầu khả dĩ, phát hiện, ngăn chặn và các khoảng trống bằng chứng.
- [ ] Đã xác định phạm vi hệ thống, tenant, quyền, tài nguyên và phiên bản dữ liệu.
- [ ] Có bản đồ bảng, object, bản sao, index, log, backup, export và bên xử lý liên quan.
- [ ] Đã nhận diện **tất cả nhóm chủ thể**, kể cả người không có tài khoản và người xuất hiện trong nội dung.
- [ ] Dùng quan hệ dữ liệu tại **thời điểm bị ảnh hưởng**, không chỉ trạng thái hiện tại.
- [ ] Có quy tắc hợp nhất nhân thân đáng tin cậy; đếm người duy nhất, không nhầm bản ghi/tài khoản với người.
- [ ] Không làm mất phần record/tệp thiếu ánh xạ; ghi rõ số đối tượng chưa giải quyết.
- [ ] Đã tách **xác nhận, có khả năng, chưa rõ và loại trừ bằng bằng chứng**.
- [ ] Mọi cận trên/cận dưới đều nêu giả định và giới hạn; không công bố độ chính xác giả.
- [ ] Đã kiểm tra log thiếu, sampling, độ lệch thời gian, quyền tại thời điểm sự cố và chất lượng bằng chứng.
- [ ] Đã phân loại dữ liệu và tác động cho các nhóm, kể cả dữ liệu trẻ em và thông tin nhạy cảm.
- [ ] Bằng chứng và danh sách điều tra được bảo vệ theo nguyên tắc tối thiểu hóa, phân quyền và lưu giữ.
- [ ] Có phiên bản đánh giá, người phê duyệt, nguồn chứng cứ, giả định và hạng mục cần xác minh tiếp.
- [ ] Đã chuyển đủ thông tin cho nhóm quyền riêng tư/pháp chế để đánh giá nghĩa vụ thông báo trong thời hạn áp dụng.
- [ ] Danh sách người nhận thông báo được xác minh quyền nhận, tách khỏi phép đếm người bị ảnh hưởng.
- [ ] Có kế hoạch cập nhật phạm vi khi xuất hiện chứng cứ mới và khắc phục nguyên nhân sự cố.

## 20. Ghi nhớ

**Xác định phạm vi chủ thể bị ảnh hưởng là bài toán liên kết bằng chứng sự cố với dữ liệu cá nhân và con người thật.** Muốn trả lời “bao nhiêu người”, trước hết phải biết dữ liệu nào thuộc vùng tác động, phiên bản nào, quan hệ với những cá nhân nào và mức độ tin cậy của bằng chứng ra sao.

Hãy **đếm người duy nhất thay vì đếm dòng**, giữ các trường hợp chưa rõ, trình bày giả định và kết luận có phiên bản. Đồng thời bảo vệ danh sách điều tra như một tập dữ liệu cá nhân nhạy cảm mới. Kết quả có chất lượng giúp tổ chức ra quyết định ứng cứu, bảo vệ cá nhân, xem xét nghĩa vụ thông báo, xử lý quyền của chủ thể và cải thiện Privacy by Design trong toàn bộ vòng đời dữ liệu.

### Tài liệu tham khảo định hướng

- **GDPR — Quy định (EU) 2016/679**, Điều 4(12) (personal data breach), Điều 33 (thông báo cơ quan giám sát), Điều 34 (thông báo chủ thể dữ liệu), Điều 5 và Điều 25 (nguyên tắc xử lý và bảo vệ dữ liệu theo thiết kế): https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management:** khuôn khổ tổ chức và quản trị hoạt động ứng cứu sự cố: https://csrc.nist.gov/pubs/sp/800/61/r3/final
- **NIST SP 800-122 — Guide to Protecting the Confidentiality of Personally Identifiable Information (PII):** nhận diện và bảo vệ thông tin cá nhân: https://doi.org/10.6028/NIST.SP.800-122
- **NIST Privacy Framework:** xác định và quản trị rủi ro riêng tư trên vòng đời dữ liệu: https://www.nist.gov/privacy-framework

Các nguồn trên dùng cho học tập và tham khảo phương pháp. Cách phân nhóm trong bài là mô hình điều tra thực hành; nghĩa vụ, định nghĩa và mốc thông báo chính thức phải được đối chiếu với quy định pháp luật có hiệu lực tại nơi và thời điểm sự cố xảy ra.
