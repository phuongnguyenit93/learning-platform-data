# Giảm export file: Tối thiểu hóa dữ liệu khi xuất, tải xuống và chia sẻ tệp

> **Chương:** Minimization lưu trữ  
> **Chủ đề:** Giảm nhu cầu, tần suất, kích thước và thời gian tồn tại của các tệp xuất từ hệ thống; bảo đảm mỗi bản xuất chỉ chứa dữ liệu cần thiết cho mục đích, người nhận và thời điểm được phép, đồng thời kiểm soát vòng đời mọi bản sao.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **export file** là một hoạt động xử lý và tạo bản sao dữ liệu mới, có rủi ro khác với thao tác xem thông tin trực tiếp trong ứng dụng.
2. Phân biệt **giảm số lần export**, **giảm phạm vi bản ghi**, **giảm số trường**, **giảm độ chi tiết**, **giới hạn người nhận** và **giảm thời gian tồn tại** của tệp.
3. Đánh giá tính cần thiết của yêu cầu xuất dữ liệu theo **purpose, actor, action, resource, recipient, retention** thay vì coi nút Download như quyền mặc định.
4. Thiết kế các lựa chọn thay thế ít dữ liệu hơn: dashboard, truy vấn được phân quyền, báo cáo tổng hợp, API projection, dữ liệu đã masking hoặc đường chia sẻ tạm thời.
5. Xây dựng cơ chế kiểm soát **row/field-level authorization**, lọc theo tenant, thời gian, hạn mức dữ liệu và review yêu cầu export lớn.
6. Nhận diện rủi ro đặc thù của **CSV, bảng tính, PDF, ảnh, ZIP, file đính kèm và metadata**; biết khi nào việc che trên màn hình không bảo vệ file đã tải.
7. Quản lý export job, file tạm, object storage, signed URL, cache, log, queue, backup, môi trường thử nghiệm và bản sao tại bên nhận.
8. Áp dụng pseudo policy-as-code, mẫu audit, bộ kiểm thử và chỉ số vận hành để chứng minh **giảm export thực tế**, không chỉ đổi tên nhãn phân loại.

## 1. Giảm export file là gì?

**Giảm export file** là tập hợp các biện pháp nhằm giới hạn việc tạo ra, tải về, gửi đi và giữ lại những bản sao dữ liệu dưới dạng tệp. Đích đến không chỉ là làm file có kích thước nhỏ hơn, mà là **không tạo file nếu không cần**, hoặc chỉ tạo đúng phần dữ liệu phục vụ một mục đích đã được xác định và chỉ giữ trong khoảng thời gian cần thiết.

Một file export có thể là CSV, XLSX, PDF, JSON, XML, ảnh, tập tin ZIP chứa nhiều báo cáo, bản sao database, dữ liệu từ BI hoặc tài liệu được đính kèm vào ticket. Mỗi file xuất có thể được nhân bản thêm qua:

- thư mục Download trên máy người dùng;
- email, công cụ cộng tác và ứng dụng nhắn tin;
- object storage, file server, CDN và URL tải tạm;
- job queue, cache, thư mục xử lý, file trung gian và backup;
- hệ thống đối tác nhận báo cáo;
- môi trường dev/test hoặc kho dữ liệu dùng lại cho phân tích.

**Một file tồn tại ngoài luồng kiểm soát trực tiếp của ứng dụng** có thể khó cập nhật quyền, thu hồi, xóa hoặc truy vết hơn một bản ghi tại hệ thống nguồn.

### 1.1. Ví dụ: báo cáo đơn hàng

Nhân viên vận hành cần biết **số lượng đơn giao trễ theo khu vực trong tuần**. Nếu hệ thống xuất CSV chứa toàn bộ người mua, số điện thoại, địa chỉ giao, ghi chú và lịch sử trạng thái, thì bản export chứa nhiều dữ liệu ngoài nhu cầu. Bản báo cáo phù hợp hơn có thể chỉ gồm:

- mã khu vực;
- tuần hoặc ngày báo cáo;
- số đơn chậm;
- tỷ lệ giao trễ;
- một số trạng thái tổng hợp cần thiết.

Nếu cần kiểm tra một nhóm đơn cụ thể, có thể cung cấp **drill-down có phân quyền trong ứng dụng** thay vì xuất toàn bộ dữ liệu ra máy cá nhân.

### 1.2. Không đồng nghĩa với cấm xuất dữ liệu

Một số nhiệm vụ thật sự cần bản chứng từ có thể tải về, hồ sơ trao đổi theo nghĩa vụ, báo cáo gửi cơ quan có thẩm quyền hoặc file phục vụ người dùng trong phạm vi được phép. Mục tiêu là **chứng minh nhu cầu, thu hẹp nội dung, giới hạn phân phối và vòng đời**, không phải loại bỏ mọi chức năng export bằng mọi giá.

## 2. Vì sao export thường tạo rủi ro lưu trữ?

So với truy vấn hiển thị trong ứng dụng, export có thể tạo một **bản sao tĩnh có thể tái phân phối**:

| Khía cạnh | Xem trong ứng dụng | Xuất file ra ngoài |
| --- | --- | --- |
| Kiểm tra quyền | Có thể đánh giá ở mỗi request | Quyền trước khi tải không điều khiển mọi cách sử dụng sau tải |
| Mức dữ liệu | Có thể lọc theo màn hình, trang, tác vụ | Một lần export dễ chứa nhiều bản ghi và trường hơn |
| Thu hồi | Ngừng phục vụ request mới | Không tự thu hồi các file đã tải về |
| Retention | Dữ liệu nguồn có lifecycle quản lý | File trên máy hoặc bên nhận có lifecycle khác |
| Audit | Có thể ghi nhận truy cập có kiểm soát | Không quan sát được mọi lượt mở/copy file sau tải |
| Nội dung ẩn | API có thể trả DTO tối thiểu | PDF/XLSX có thể có sheet, layer, metadata, công thức, dữ liệu ẩn |
| Bản sao phụ | Có cache/trace cần bảo vệ | Có thêm temp file, download URL, mail attachment, cloud object |
| Cập nhật/xóa | Nguồn có thể được chỉnh sửa hoặc xóa | File cũ có thể tồn tại sau thay đổi quyền hay dữ liệu nguồn |

Vì thế, **export là một action riêng trong mô hình phân quyền**, không nên tự cho phép chỉ vì actor có quyền xem dữ liệu trên một màn hình.

### 2.1. Mã hóa không thay thế tối thiểu hóa

TLS, mã hóa file hoặc mật khẩu mở tệp có thể làm giảm nguy cơ truy cập trái phép trong một số tình huống. Nhưng người nhận hợp lệ vẫn có thể xem nội dung sau giải mã và lưu thêm bản sao. Một file chứa dữ liệu thừa **vẫn là dữ liệu thừa dù đã mã hóa**.

## 3. Sáu chiều giảm export

Có thể đánh giá một yêu cầu export theo sáu chiều độc lập:

| Chiều | Câu hỏi | Biện pháp ví dụ |
| --- | --- | --- |
| **Necessity** | Có cần tệp hay chỉ cần xem/kết quả trong ứng dụng? | Thay bằng dashboard hoặc API theo nhiệm vụ |
| **Rows** | Cần bao nhiêu bản ghi, của ai, trong thời gian nào? | Lọc tenant, đơn được giao, ngày, trạng thái |
| **Fields** | Những cột nào thực sự cần? | Field allowlist, DTO cho báo cáo |
| **Precision** | Có cần giá trị gốc, độ chi tiết cá nhân không? | Tổng hợp, phân nhóm, masking có đánh giá |
| **Recipients** | Ai nhận, có được tiếp tục chia sẻ không? | Người nhận được duyệt, hợp đồng, giới hạn download |
| **Lifetime** | File phải tồn tại bao lâu, cả ở các bản sao nào? | TTL, cleanup, lifecycle, thu hồi URL |

Cần tránh hiểu **“giảm export” = cắt bớt số cột**. Một file chỉ chứa một cột mã định danh nhưng hàng triệu bản ghi vẫn có thể mang rủi ro đáng kể. Ngược lại, một file rất nhỏ chứa vị trí nhạy cảm của một cá nhân có thể gây tác hại lớn.

### 3.1. Ma trận quyết định trước khi tạo file

~~~text
Mục đích cụ thể?
  |
  +-- Không có / chưa được duyệt --> Không tạo export mới; chuyển review
  |
  +-- Có
       |
       +-- Dashboard/API đáp ứng đủ? --> Không tạo file
       |
       +-- Cần file?
            |
            +-- Chỉ cần tổng hợp? --> Aggregate, kiểm tra nhóm nhỏ
            |
            +-- Cần dòng chi tiết? --> Row + field + time scope
            |
            +-- Cần giá trị nhạy cảm gốc? --> Kiểm tra quyền tăng cường
            |
            +-- Người nhận được duyệt? --> Tạo file với lifecycle riêng
~~~

Đây là mô hình nghiệp vụ; các trường hợp khẩn cấp, quyền của người có dữ liệu hoặc nghĩa vụ cung cấp hồ sơ cần được xét theo quy trình và quy định áp dụng, không tự động từ chối.

## 4. Phân biệt export với các hình thức đưa dữ liệu ra ngoài

Nhiều hệ thống có thể làm “export” mà không gọi tên như vậy.

| Đường dữ liệu | Ví dụ | Vì sao phải quản trị |
| --- | --- | --- |
| Nút Export CSV/XLSX | Báo cáo đơn hàng | Bản sao có thể lưu và gửi tiếp |
| Print/Save as PDF | In trang hồ sơ, xuất chứng từ | File PDF có thể giữ cả nội dung ẩn |
| Bulk API | Lấy 50.000 records qua endpoint | Tương đương xuất dữ liệu khối lượng lớn |
| Scheduled report | Email Excel hàng sáng | Bản sao định kỳ tự tăng theo thời gian |
| BI download | Tải dữ liệu chi tiết từ dashboard | Có thể vượt dữ liệu cần để xem biểu đồ |
| Database dump | Trích bảng/database để hỗ trợ | Thường bao gồm thông tin ngoài vụ việc |
| Object/file share | Tạo signed URL cho ảnh hoặc tài liệu | Có khả năng chuyển tiếp đường dẫn |
| Copy-to-sheet | Dán dữ liệu vào công cụ ngoài | Không còn được kiểm soát như nguồn |
| Ticket attachment | Gửi file debug cho nhóm hỗ trợ | Nơi nhận và thời hạn mới |
| Data transfer to partner | File định kỳ cho đối tác | Yêu cầu purpose/recipient/retention riêng |

Chính sách phải xem xét **mọi đường egress có tạo bản sao**, không chỉ nút download của UI.

## 5. Bắt đầu từ mục đích và người nhận

Một câu yêu cầu **“Xuất tất cả khách hàng để kiểm tra”** chưa đủ rõ. Trước khi phê duyệt, cần hỏi:

1. **Mục đích** cụ thể là đối soát, báo cáo, xử lý khiếu nại hay nhiệm vụ khác?
2. **Ai** thực hiện, có quyền với tập bản ghi nào và trong thời điểm nào?
3. **Ai nhận** file cuối cùng, là nhân viên, nhóm nội bộ, đối tác hay chủ thể có thẩm quyền?
4. **Vì sao phải có file** thay vì truy vấn đã phân quyền hoặc báo cáo tổng hợp?
5. **Trường và khoảng thời gian** nào là tối thiểu; có cần giá trị nguyên bản không?
6. File được **lưu ở đâu**, ai được tải và giữ bao lâu?
7. Có **nguồn nghĩa vụ, điều kiện chia sẻ hoặc ngoại lệ** cần xác minh không?
8. Cần lưu **bằng chứng export** nào mà không sao chép raw content vào audit?

Một nhân viên có thể được xem lịch trạng thái đơn, nhưng không vì thế được xuất nguyên hồ sơ tất cả đơn. **Read**, **bulk_read**, **export**, **share_external** và **re_export** nên là các action có điều kiện riêng.

### 5.1. Ma trận use case và dạng xuất tối thiểu

| Tác vụ | Dạng đầu ra phù hợp hơn | Dữ liệu không nên mặc định có |
| --- | --- | --- |
| Tổng hợp giao trễ theo vùng | Số lượng theo ngày/khu vực | Tên, điện thoại, địa chỉ chi tiết |
| Đối soát giao dịch được giao | Danh sách ID, trạng thái, số tiền cần đối soát | Toàn bộ thông tin hồ sơ |
| Kiểm tra lỗi API | Correlation ID, mã lỗi, thời điểm | Raw request/response chứa PII |
| Gửi chứng từ cho người có quyền | Đúng chứng từ, đúng phiên bản, phạm vi hợp lệ | Hồ sơ của người khác hoặc mọi file đính kèm |
| Báo cáo hiệu suất nhân viên | Tổng hợp theo tác vụ và kỳ được duyệt | Dữ liệu khách hàng chi tiết |
| Chia sẻ cho đối tác giao hàng | Bản ghi/field cho chuyến được giao | Hồ sơ thanh toán, lịch sử ngoài nhiệm vụ |
| Kiểm thử import/export | Bộ dữ liệu giả đầy đủ ca biên | Snapshot production nguyên bản |
| Hồ sơ theo nghĩa vụ đã xác nhận | Phần hồ sơ được yêu cầu, dạng phù hợp | Những trường không thuộc yêu cầu |

Những lựa chọn trên là ví dụ, không thay cho đánh giá nhu cầu và điều kiện áp dụng trong từng hệ thống.

## 6. Kỹ thuật thay thế file bằng tương tác ít dữ liệu hơn

Trước khi xây job export, nên xem liệu một cách thức **không tạo bản sao lâu dài** có đáp ứng mục đích không.

### 6.1. Dashboard thay cho file chi tiết

Nếu mục đích là theo dõi tiến độ, dashboard có thể hiển thị biểu đồ, số đếm, xu hướng và bộ lọc theo vai trò. Cần lưu ý dashboard cũng có thể tạo lộ dữ liệu khi truy vấn nhóm nhỏ hoặc cho phép drill-down hàng loạt; vẫn phải kiểm soát aggregation và authorization.

### 6.2. Truy vấn có phân quyền thay cho tải hàng loạt

Một trang xem các bản ghi **được giao**, có pagination và khả năng tra cứu theo mã, thường đủ cho công việc hỗ trợ. Nhưng pagination không tự ngăn người dùng lặp request để thu thập tất cả. Cần rate limit, theo dõi bulk access và ràng buộc purpose/row scope.

### 6.3. Báo cáo tổng hợp thay cho dữ liệu cá nhân

Một người quản lý cần **số đơn giao muộn theo khu vực**, không nhất thiết cần danh sách địa chỉ. Aggregate có thể giảm độ nhạy cảm, nhưng phải xem xét **nhóm nhỏ, phân vùng hiếm và khả năng suy luận bằng nhiều truy vấn**.

### 6.4. Chia sẻ trạng thái có thời hạn thay cho gửi file

Đối tác có thể chỉ cần **đã xác minh/chưa xác minh**, trạng thái và thời điểm. API có phân quyền, chỉ cung cấp những trường đó, có thể thay một file chứa giấy tờ hoặc thông tin liên lạc. Đường API vẫn phải có kiểm soát truy cập, hạn mức và logging tối thiểu.

### 6.5. Export theo yêu cầu thay cho export lịch cố định

Báo cáo được phát hàng ngày có thể tạo hàng trăm file ít người dùng. Nếu nghiệp vụ phù hợp, dùng báo cáo **on-demand**, có cache kết quả tổng hợp ngắn hạn và cleanup, thay vì gửi email tự động tới danh sách rộng.

## 7. Thu hẹp rows: Xuất đúng tập bản ghi

Một file có ít cột nhưng chứa toàn bộ bản ghi vẫn có thể vượt nhu cầu. Bộ lọc dữ liệu phải được xác định **phía server** và gắn với quyền actor.

| Bộ lọc | Ý nghĩa | Điều kiện an toàn |
| --- | --- | --- |
| Tenant | Chỉ dữ liệu của tenant hợp lệ | Tenant ID từ session/nguồn tin cậy |
| Owner/assignment | Chỉ bản ghi actor được giao | Xác minh quan hệ đang còn hiệu lực |
| Date range | Chỉ khoảng thời gian cần đối soát | Giới hạn kỳ, không mặc định “từ trước tới nay” |
| Status | Chỉ đơn lỗi hoặc chờ xử lý | Không để client tùy chọn bỏ mọi giới hạn |
| Category | Chỉ loại bản ghi phục vụ nhiệm vụ | Category là loại dữ liệu, không tự tạo quyền |
| Row count | Giới hạn lượng thông tin mỗi lần xuất | Không xem row cap là quyền xuất không giới hạn theo nhiều lần |
| Partition | Chỉ phân vùng vùng/đơn vị được phép | Không làm lộ nhóm nhỏ ngoài quyền |
| Snapshot/version | Dữ liệu tại mốc xử lý hợp lệ | Kiểm tra quyền và trạng thái khi tạo/lấy file |

### 7.1. Ví dụ SQL projection và row scope

~~~sql
-- Minh họa: mọi biến trusted_* lấy từ server, không tin client.
-- Quyền export còn phải được kiểm tra ngoài truy vấn này.
SELECT
    o.order_ref,
    o.status,
    o.delivery_region,
    o.updated_at
FROM orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.updated_at >= :approved_from
  AND o.updated_at < :approved_to
  AND EXISTS (
      SELECT 1
      FROM export_assignments AS a
      WHERE a.order_ref = o.order_ref
        AND a.actor_id = :trusted_actor_id
        AND a.active = TRUE
  )
ORDER BY o.order_ref;
~~~

Truy vấn minh họa không đọc **recipient_phone**, **delivery_address** hay ghi chú. Nhưng nó **không tự chứng minh** actor có quyền xuất; bước authorization đối với thao tác export, purpose, recipient và đối tượng phải được kiểm tra riêng.

### 7.2. Tránh lỗi kiểm tra quyền ở UI

Nếu UI khóa nút Export khi người dùng chưa được cấp quyền nhưng endpoint vẫn cho tải qua URL, hệ thống chưa an toàn. Quyền phải thực thi tại **API, export worker, database/object access** và điểm nhận file. Tránh **IDOR** khi thay documentRef/jobId hoặc orderId.

## 8. Thu hẹp fields: Không serialize nguyên entity

Một export thường được tạo từ câu lệnh **SELECT *** hoặc serialize nguyên object. Cách đó làm lộ cột được thêm sau này, kể cả khi form hoặc dashboard không hiển thị.

### 8.1. Field allowlist theo use case

| Báo cáo | Trường được duyệt | Trường loại |
| --- | --- | --- |
| Giao trễ theo vùng | region, week, late_count, total_count | Tên, điện thoại, địa chỉ, ghi chú |
| Đối soát đơn được giao | orderRef, status, amount, updatedAt | Hồ sơ nhận dạng đầy đủ |
| Điều tra truy cập bị từ chối | event code, actor role, correlation ID | Dữ liệu hồ sơ nguồn |
| Báo cáo thanh toán tổng hợp | Kỳ, loại giao dịch, số lượng/tổng hợp | Chứng từ cá nhân, tài khoản không cần |
| Tình trạng xuất file | exportJobRef, status, expiry | Payload dữ liệu bên trong file |

**Schema dùng cho export nên là contract riêng**, không dùng trực tiếp entity giao dịch hay DTO chi tiết của màn hình khác.

### 8.2. Field dẫn xuất thay dữ liệu gốc

Đối tác có thể chỉ cần **verificationStatus** thay vì ảnh tài liệu; kế toán có thể cần **mã chứng từ và tổng tiền** thay vì ghi chú hoặc mọi trường cá nhân. Một số field dẫn xuất vẫn có khả năng liên kết với người, cần phân loại và quyền phù hợp.

### 8.3. Đánh giá field khi schema thay đổi

Nếu bảng nguồn thêm cột **medical_note**, job dùng SELECT * có thể đưa cột này vào CSV không cần thay code export. Thiết kế đúng phải **không tự thêm field ngoài allowlist**, đồng thời kích hoạt review nếu một use case thật sự muốn bổ sung.

## 9. Masking, redaction và aggregation trước khi export

Ba hướng giảm dữ liệu có thể phục vụ các nhu cầu khác nhau:

| Biện pháp | Đầu ra | Nguy cơ còn lại |
| --- | --- | --- |
| **Masking một phần** | Số liên hệ chỉ còn vài ký tự | Có thể vẫn liên kết hoặc nhận diện khi kết hợp |
| **Field suppression** | Loại hoàn toàn field không cần | Dữ liệu còn ở nguồn hoặc những file cũ |
| **Redaction thật sự** | Xóa giá trị/vùng nhạy cảm khỏi bản phát hành | Phải kiểm tra metadata, layer, tệp gốc |
| **Aggregation** | Tổng số/nhóm/kỳ | Nhóm nhỏ hoặc truy vấn lặp có thể suy luận cá nhân |
| **Pseudonymization** | Thay định danh bằng token | Token và mapping vẫn phải được bảo vệ |
| **Coarsening** | Vùng thay địa chỉ, tháng thay ngày | Có thể chưa đủ khi kết hợp dữ liệu khác |
| **Bản chỉ có kết quả** | Cờ đã xác minh hoặc thống kê | Cờ vẫn có thể tiết lộ trạng thái nhạy cảm |

**Display masking ở browser không làm file an toàn** nếu export worker đọc lại giá trị gốc từ database và ghi vào CSV. Quy tắc giảm dữ liệu phải thực thi **trong pipeline tạo file**, sau khi xác định chính xác quyền và mục đích.

### 9.1. Aggregate không tự có nghĩa là vô danh

Một báo cáo số lượt khám ở một cơ sở nhỏ theo ngày, khi chỉ có một trường hợp, có thể tiết lộ thông tin dù không chứa tên. Cần đánh giá kích thước nhóm, tính hiếm, khả năng kết hợp dữ liệu, quyền người nhận và mức chi tiết thời gian/địa điểm trước khi công bố.

## 10. Định dạng file và rủi ro đặc thù

Giảm dữ liệu cần xét **nội dung thật trong định dạng**, không chỉ các cột/đoạn người dùng nhìn thấy.

| Định dạng | Nội dung/rủi ro | Kiểm soát cần lưu ý |
| --- | --- | --- |
| **CSV/TSV** | Giá trị cột, dấu phân cách, công thức khi mở bằng bảng tính | Field allowlist, escaping phù hợp, ngăn formula injection |
| **XLSX/ODS** | Hidden sheets, formulas, named ranges, comments, metadata, cell history | Chỉ tạo workbook mới với sheet cần; kiểm tra cấu trúc phát hành |
| **PDF** | Text layer, annotations, embedded files, metadata, ảnh/thumbnails | Redaction thật sự, không chỉ vẽ lớp phủ |
| **JSON/XML** | Nested objects, metadata ngoài contract | Schema projection, kiểm soát field lồng nhau |
| **ZIP** | Nhiều file, đường dẫn nội bộ và manifest | Kiểm kê thành phần, số file, metadata, không gói cả thư mục nguồn |
| **Ảnh** | Pixel, chữ ký, người, nền ảnh, EXIF GPS | Crop/redact, xử lý metadata, quyền bản gốc |
| **Database dump** | Schema, bảng, dữ liệu hệ thống và lịch sử | Tránh làm công cụ báo cáo thông thường; đánh giá đặc biệt |
| **Parquet/columnar** | Schema, cột và các nhóm bản ghi phân tích | Không tự cấp data lake quyền với toàn dataset |

### 10.1. CSV và spreadsheet formula injection

Khi một ô CSV chứa chuỗi do người dùng nhập bắt đầu bằng ký tự đặc biệt như **=**, **+**, **-** hoặc **@**, một số chương trình bảng tính có thể hiểu thành công thức khi mở. Vì vậy, ngoài lọc field còn cần xử lý **CSV/spreadsheet injection** theo cách tương thích phần mềm đích.

- Dùng thư viện sinh CSV/Excel có kiểm soát, escape ký tự phân cách và dấu trích dẫn.
- Đánh giá cách escape/encode giá trị có thể bị diễn giải là công thức, kể cả ký tự trắng/điều khiển ở đầu.
- Không dựa một mẹo chèn ký tự áp dụng cho mọi phần mềm; kiểm thử với ứng dụng người nhận thực tế.
- Nếu tạo XLSX, ưu tiên khai báo ô **kiểu text** cho dữ liệu người dùng và không tự sinh công thức từ đầu vào.
- Không đưa dữ liệu cá nhân vào tên worksheet, tên file hoặc comment để “dễ tìm”.

**Tối thiểu hóa và an toàn nội dung file là hai yêu cầu bổ sung nhau.** Một CSV ít cột vẫn cần chống nội dung nguy hiểm ở những cột còn lại.

### 10.2. PDF và nội dung bị che giả

Vẽ hình chữ nhật đen lên tên hoặc số định danh **không bảo đảm dữ liệu đã bị xóa** khỏi text layer, annotation, thumbnail hoặc object nhúng. Bản PDF đã redact phải được **xuất lại và kiểm chứng** để dữ liệu không còn khôi phục được theo mô hình đe dọa áp dụng. Tệp gốc vẫn cần quyền và retention riêng.

### 10.3. Metadata của file

Tên file, đường dẫn thư mục, author, thời gian tạo, tiêu đề, comment, URL và EXIF có thể tiết lộ thông tin ngoài nội dung chính. Tránh tên như **customer-fullname-medical-history.csv** hoặc nhúng số định danh vào đường dẫn download. Dùng mã tham chiếu ngẫu nhiên/khó đoán và metadata tối thiểu.

## 11. Export theo người nhận: Quyền và phạm vi chia sẻ

Cùng một tập dữ liệu nguồn có thể có **nhiều bản export** cho các nhiệm vụ khác nhau. Bên nhận không phải lúc nào cũng cần file giống nhau.

~~~mermaid
flowchart TD
    A[(Nguồn có nhãn dữ liệu)] --> B[Authorization + purpose check]
    B --> C[Field/row projection theo use case]
    C --> D{Người nhận và hình thức}
    D -->|Vận hành nội bộ| E[Báo cáo status/region giới hạn]
    D -->|Đối tác được giao| F[Trường cho nhiệm vụ cụ thể]
    D -->|Tài liệu có quyền riêng| G[Chứng từ đã đánh giá]
    E --> H[Export job có TTL]
    F --> H
    G --> H
    H --> I[Phân phối có kiểm soát]
    I --> J[Audit metadata + lifecycle + cleanup]
~~~

### 11.1. Authorization theo action

| Action | Mô tả | Tình huống kiểm tra |
| --- | --- | --- |
| read_summary | Xem số liệu tổng hợp | Vai trò và bộ lọc phù hợp |
| read_record | Xem một bản ghi được giao | Tenant/relationship hợp lệ |
| read_raw_sensitive | Xem trường nhạy cảm nguyên bản | Purpose và need-to-know |
| export_aggregate | Xuất báo cáo tổng hợp | Độ chi tiết và nơi nhận |
| export_record_subset | Xuất danh sách được duyệt | Field/row cap, thời gian và người nhận |
| export_raw_sensitive | Xuất nhiều giá trị gốc nhạy cảm | Quyền tăng cường, phê duyệt và audit |
| share_external | Chuyển file ra tổ chức khác | Điều kiện chia sẻ, bên nhận, vòng đời |
| revoke_export | Thu hồi quyền tải file còn nằm trong hệ thống | Trạng thái job, URL, object permissions |
| delete_export | Kết thúc lifecycle bản export được quản lý | Ngoại lệ giữ và bản sao liên quan |

**Quyền xem không tự tạo quyền export**. Một actor được xem số điện thoại một đơn khi giao hàng không mặc nhiên được xuất danh sách toàn bộ điện thoại khách hàng.

### 11.2. Chống truy cập chéo tenant và IDOR

Khi actor gọi **GET /exports/{jobRef}** hoặc một URL object, phải kiểm tra owner/tenant, phạm vi tài nguyên và quyền hiện thời theo policy. ID khó đoán và signed URL giúp giảm một số nguy cơ, nhưng **không thay thế quản trị người nhận**.

## 12. Contract của yêu cầu export

Thiết kế yêu cầu export nên tách **tham số người dùng được phép lựa chọn** khỏi **điều kiện server có thẩm quyền**.

~~~json
{
  "reportType": "DELIVERY_DELAY_BY_REGION",
  "period": {
    "from": "2026-01-01",
    "toExclusive": "2026-02-01"
  },
  "format": "CSV",
  "recipientRef": "TEAM-DEMO-OPS"
}
~~~

Ví dụ chỉ có tham số mô tả tác vụ. Không nên tin các trường do client tự gửi như **role=ADMIN**, **classification=PUBLIC**, **purposeApproved=true** hoặc **allowAllTenants=true**.

Trên server cần xác định:

1. Actor và session đã xác thực.
2. Quyền thực hiện **export** đối với reportType.
3. Tenant, đơn vị, bản ghi được phép và kỳ báo cáo tối đa.
4. Field allowlist và độ chính xác theo reportType.
5. Purpose và recipient đã được duyệt.
6. Hạn mức bản ghi, file size, thời hạn download và thời hạn object.
7. Audit, trạng thái review và các nghĩa vụ bảo vệ.
8. Quy tắc khi thiếu label hoặc dữ liệu có classification conflict.

### 12.1. Phân biệt yêu cầu và quyết định

Client có thể **đề nghị CSV**, nhưng server có thể chỉ cho PDF tổng hợp, hoặc yêu cầu phê duyệt trước khi xuất chi tiết. Nếu reportType chưa được duyệt, không nên chấp thuận chỉ vì định dạng đã có code tạo file.

### 12.2. Kết quả tạo job tối thiểu

~~~json
{
  "exportJobRef": "EXP-DEMO-019",
  "status": "PENDING",
  "reportType": "DELIVERY_DELAY_BY_REGION",
  "policyRef": "export-policy-v4"
}
~~~

Không trả dữ liệu thô trong response tạo job hoặc thông báo lỗi. Trường **exportJobRef** là tham chiếu có thể liên kết đến một yêu cầu, vẫn cần bảo vệ.

## 13. Kiến trúc export job có kiểm soát

Một job export thường chạy bất đồng bộ. Nó tạo tệp tạm và kết quả ở object storage, vì vậy cần theo dõi từ lúc nhận yêu cầu đến khi tệp được dọn.

~~~mermaid
flowchart TD
    A[Actor gửi yêu cầu report] --> B[API xác thực, quyền, purpose, recipient]
    B --> C{Có cần file và được duyệt?}
    C -->|Không| D[Trả báo cáo trong app hoặc DENY]
    C -->|Có| E[Tạo job metadata tối thiểu]
    E --> F[Worker kiểm tra lại policy, scope, version]
    F --> G[Projection + aggregation + masking]
    G --> H[File tạm được bảo vệ]
    H --> I[Kiểm tra schema, số dòng, metadata và nội dung]
    I --> J{Quality + policy gate đạt?}
    J -->|Không| K[Cleanup và chuyển review/lỗi an toàn]
    J -->|Có| L[(Object storage có quyền và TTL)]
    L --> M[Download có xác minh hoặc URL ngắn hạn]
    M --> N[Audit metadata]
    L --> O[Lifecycle cleanup, ngoại lệ và chứng cứ]
~~~

### 13.1. Vòng đời trạng thái

Một job có thể dùng:

~~~text
REQUESTED -> POLICY_CHECKED -> QUEUED -> GENERATING
          -> VALIDATING -> READY -> EXPIRED -> DELETED

Nhánh khác:
REQUESTED -> DENIED
GENERATING -> FAILED -> CLEANUP_PENDING -> CLEANED
READY -> REVOKED -> CLEANUP_PENDING -> CLEANED
~~~

**Không gắn READY** khi file chưa qua bước kiểm tra schema/field/row và nơi lưu. Nếu job thất bại, không để tệp dang dở hoặc nội dung raw nằm trong thư mục temp với quyền quá rộng.

### 13.2. Không tin kết quả policy quá cũ

Giữa lúc tạo job và lúc worker ghi file, actor có thể bị thu hồi assignment, nhãn dữ liệu có thể tăng mức hoặc purpose hết hiệu lực. Worker cần chính sách về **revalidation** ở thời điểm tạo file/phát hành, tránh cấp quyền dựa hoàn toàn vào snapshot cũ.

### 13.3. Idempotency và retry

Retry có thể tạo nhiều file cho một yêu cầu. Dùng jobRef/idempotency trong phạm vi hợp lệ để tránh bản sao vô hạn; định nghĩa file nào là kết quả hiệu lực, file nào phải dọn. Queue/DLQ không nên mang raw rows hoặc toàn bộ nội dung file nếu chỉ cần tham chiếu job.

## 14. Hạn mức: rows, bytes, tần suất và chống chia nhỏ để vượt giới hạn

Hạn mức có thể áp dụng:

- số rows/columns mỗi export;
- dung lượng file;
- khoảng thời gian báo cáo;
- số job đồng thời;
- tần suất job và lịch xuất định kỳ;
- số lần download và thời hạn URL;
- tổng lượng dữ liệu actor hoặc đơn vị xuất trong một khoảng;
- số consumer/recipient;
- độ chi tiết cho từng loại report.

**Giới hạn 10.000 rows mỗi file không có ý nghĩa bảo vệ nếu actor có thể xuất 100 file liên tiếp**. Cần xem xét tổng mức truy cập theo actor/purpose/time window và cơ chế cảnh báo.

Không có ngưỡng cố định phù hợp mọi tổ chức. Các ngưỡng phải được xác định theo tác vụ, đặc tính dữ liệu, quy mô và rủi ro. Đừng coi row cap là bằng chứng dữ liệu đã được ẩn danh.

## 15. Phân phối tệp: object storage, signed URL và email

### 15.1. File object không nên công khai mặc định

Một object chứa dữ liệu cá nhân nên có chính sách truy cập riêng, tách vùng lưu file tạm và file kết quả. Kiểm soát:

- bucket/container và object permissions;
- mã hóa khi truyền/lưu theo kiến trúc được duyệt;
- khóa và quyền service account;
- hạn sử dụng object;
- phân quyền tải theo tenant, job owner, purpose;
- logging metadata vừa đủ;
- chống bucket/public ACL cấu hình sai;
- quy tắc backup, replication, versioning và cleanup.

### 15.2. Signed URL có giới hạn

URL ký có thể cho phép tải trong một thời gian xác định, nhưng **người nhận có thể chuyển tiếp URL khi nó còn hiệu lực**. Không đặt token hoặc thông tin cá nhân vào query/log không cần thiết; không mặc định rằng URL ký có thể thu hồi mọi bản sao đã tải.

Nếu workflow cần quyền bị thu hồi ngay, có thể dùng **download proxy xác thực tại mỗi request** hoặc cơ chế phát hành/thu hồi có kiểm soát khác, thay vì chỉ URL ký dài hạn. Với file lớn, cần cân bằng hiệu năng nhưng không bỏ qua mô hình đe dọa.

### 15.3. Email và file đính kèm

Gửi báo cáo đầy đủ qua email định kỳ có thể nhân bản file tại hộp thư của tất cả người nhận, backup email và thiết bị. Cân nhắc **thông báo có file sẵn** kèm đường tải cần xác thực, có hạn và scope cụ thể. Nếu bắt buộc gửi attachment theo quy trình được duyệt, phải kiểm tra người nhận, giới hạn trường và cách người nhận lưu/xóa.

### 15.4. Bản sao tại phía người nhận

Sau khi file đã tải, hệ thống nguồn có thể **không kiểm soát được** mọi thao tác copy/print/forward. Cần minh bạch giới hạn: hết hạn link chỉ ngăn tải mới, không xóa file trên máy người nhận. Đối với đối tác, cần điều kiện và quy trình xử lý dữ liệu được xác định trước.

## 16. Retention và xóa bản export

Mỗi export tạo thêm tài sản có **lịch sử, người nhận và thời gian sống**. Không mặc định copy toàn bộ retention của database nguồn sang file export.

| Bản sao | Mục đích có thể có | Câu hỏi lifecycle |
| --- | --- | --- |
| File tạm của worker | Chuyển đổi và tạo file | Xóa ngay sau publish/failure, bao gồm temp dir và retry |
| File kết quả trong object storage | Cho người nhận tải trong một kỳ | TTL, trạng thái revoke, bản tải thành công |
| File cache/CDN | Tăng tốc tải | Cache-control và giới hạn lưu, không phục vụ bản đã thu hồi |
| File trên máy người dùng | Sử dụng ngoài ứng dụng | Cảnh báo và chính sách tổ chức, giới hạn kiểm soát kỹ thuật |
| Email attachment | Gửi cho người nhận | Có cần attachment không, bên nhận xử lý thế nào? |
| Export lịch sử | Giải trình hoặc đối soát | Có cần file nguyên bản hay chỉ metadata quyết định? |
| Queue/DLQ | Retry và điều tra | Không giữ payload raw thừa, TTL riêng |
| Backup/object version | Khôi phục hệ thống | Vòng đời backup, xử lý file quá hạn khi restore |
| Report của đối tác | Hoàn thành nhiệm vụ đã duyệt | Thỏa thuận retention và chia sẻ tiếp |
| Test artifact | Kiểm thử format | Dữ liệu giả và lịch dọn kết quả CI |

### 16.1. Mốc bắt đầu và sự kiện kết thúc

Cần xác định retention theo sự kiện: lúc tạo, lúc công việc hoàn tất, lúc file sẵn sàng, lúc kết thúc kỳ báo cáo hay một mốc khác. **Không có số ngày chung đúng cho mọi export**. Nếu có nghĩa vụ hoặc yêu cầu giữ được xác nhận, cần ghi loại hồ sơ, phạm vi, owner, mốc và thời điểm review ngoại lệ.

### 16.2. Export có thể hết quyền trước khi hết retention

Việc cần lưu một chứng từ không đồng nghĩa mọi nhân viên tiếp tục được tải. **Retention** và **authorization** là hai chính sách khác nhau. Có thể phải giữ bản nguồn trong kho bảo vệ nhưng thu hồi quyền truy cập cho nhiệm vụ giao hàng đã kết thúc.

### 16.3. Dữ liệu cũ sau restore

Backup có thể phục hồi một object export đã hết hạn hoặc bị revoke. Khi restore, hệ thống nên **đối soát manifest, trạng thái hết hạn, mục đích và quyền** trước khi phát hành lại file. Không coi dữ liệu trong backup tự được phép tái sử dụng.

## 17. Data lineage và manifest cho bản export

Để biết những gì đã rời hệ thống, có thể lưu **metadata của export** mà không lưu lại dữ liệu cá nhân nguyên bản trong audit.

~~~yaml
# Manifest minh họa, không phải policy bắt buộc.
export_id: EXP-DEMO-019
purpose_id: DELIVERY_DELAY_REPORT
owner_role: operations_analyst
recipient_ref: TEAM-DEMO-OPS
dataset_ref: commerce/orders
source_snapshot_ref: SNAPSHOT-DEMO-202601
classification_review: confirmed
format: csv
schema_ref: delivery_delay_region_v3
allowed_fields:
  - delivery_region
  - report_week
  - total_count
  - late_count
row_scope:
  tenant_scope: verified_from_server
  period_ref: REPORT-PERIOD-DEMO
lifecycle:
  rule_ref: approved_short_lived_export
  state: active
  deletion_required: true
evidence:
  policy_ref: export-policy-v4
  runtime_check_state: pending_verification
~~~

**Không cần ghi họ tên, số điện thoại hoặc từng dòng CSV** vào manifest. Mã tham chiếu của file vẫn có thể liên kết đến một tập dữ liệu nhạy cảm, nên manifest có quyền và retention riêng.

### 17.1. Truy vết file và bản dẫn xuất

Một tập dữ liệu có thể tạo CSV, PDF, bảng tổng hợp, file ZIP và thumbnail. Mỗi dẫn xuất cần asset ID, quan hệ nguồn, người nhận và trạng thái riêng. **Xóa file đầu ra trong bucket chính không chứng minh đã xử lý mọi bản sao** tại cache, job temp, đối tác hoặc backup.

## 18. Pseudo policy-as-code: Giảm export theo nhãn và mục đích

Cấu hình sau minh họa ý tưởng; không phải cú pháp thực thi sẵn có của một engine.

~~~yaml
policy_id: export_minimization
version: 4
taxonomy_ref: company-classification-v2
defaults:
  new_export_requires_approved_purpose: true
  unknown_field_or_label: review_required
  unknown_recipient: deny_new_export
  raw_personal_data_in_operational_log: forbidden
report_types:
  - id: DELIVERY_DELAY_BY_REGION
    purpose: delivery_operations_reporting
    permitted_roles:
      - assigned_operations_analyst
    permitted_formats:
      - csv
      - pdf
    fields:
      - delivery_region
      - report_week
      - total_count
      - late_count
    require:
      - authenticated_actor
      - trusted_tenant_scope
      - approved_period
      - approved_recipient
    forbid_fields:
      - recipient_phone
      - delivery_address
      - free_text_note
    require_aggregation_review: true
    lifecycle_ref: short_lived_report
  - id: ORDER_RECONCILIATION_DETAIL
    purpose: approved_order_reconciliation
    permitted_roles:
      - assigned_reconciliation_operator
    fields:
      - order_ref
      - status
      - approved_amount
      - updated_at
    require:
      - actor_relationship_to_records
      - field_level_authorization
      - approved_recipient
      - export_volume_limit
    raw_sensitive_fields:
      default: deny
    lifecycle_ref: short_lived_case_export
governance:
  export_raw_sensitive:
    require_separate_approval: true
  recipient_expansion:
    require_review: true
  retain_decision_metadata: true
  scan_generated_schema_before_publish: true
  reconcile_temporary_and_secondary_copies: true
~~~

**Label là đầu vào của policy**, không thay thế purpose hoặc actor relationship. Nếu nguồn gắn Confidential, không tự chuyển thành Public vì worker export tạo file CSV mới. Nếu có xung đột nhãn, cần áp kiểm soát tạm theo rủi ro và review trước khi mở phạm vi.

### 18.1. Phân biệt classification và cấp quyền

Một bản tổng hợp có thể sau đánh giá được phân loại thấp hơn bảng nguồn, nhưng vẫn cần kiểm tra người nhận, mục đích và rủi ro nhóm nhỏ. Ngược lại, một actor có clearance cao không tự được xuất toàn bộ dữ liệu thuộc mức đó.

## 19. Giả mã export workflow an toàn

~~~text
function requestExport(actorToken, requestedReport, filters, recipientRef):
    actor = authenticateFromTrustedIdentity(actorToken)
    report = loadApprovedReportContract(requestedReport)

    if actor is invalid or report is missing:
        return safeDenial()

    purpose = resolveApprovedPurpose(actor, report)
    recipient = resolveApprovedRecipient(recipientRef, actor, purpose)
    scope = deriveAllowedRowScope(actor, report, filters)
    labels = loadApprovedLabels(report.sources, report.schemaVersion)

    decision = evaluateExportPolicy(
        actor, report, purpose, recipient, scope, labels
    )

    if decision is not allowed:
        auditMetadataOnly(actor, requestedReport, decision)
        return safeDenialOrReviewRequired()

    job = createJobWithMinimalMetadata(
        actor, report, purpose, recipient, scope, decision.policyVersion
    )
    return job.reference

function generateExport(jobRef):
    job = loadJob(jobRef)
    revalidatePolicyAndAssignment(job)

    fields = intersect(
        job.reportFieldAllowlist,
        job.approvedRecipientFields,
        fieldsNecessaryForPurpose(job.purpose)
    )
    rows = readAuthorizedProjection(job.rowScope, fields)

    enforceVolumeAndAggregationRules(rows, job)
    output = serializeInControlledFormat(rows, job.format)
    validateGeneratedFile(output, job.expectedSchema)

    objectRef = publishPrivateObjectWithLifecycle(output, job)
    clearTemporaryArtifactsAndSensitiveBuffers(job)
    markReadyWithMetadataOnly(job, objectRef)

function downloadExport(actor, jobRef):
    authenticateAndAuthorizeDownload(actor, jobRef)
    confirmObjectNotExpiredOrRevoked(jobRef)
    return controlledDownload(jobRef)

# Minh họa kiến trúc: phải thiết kế exception/finally,
# concurrency, streaming, timeout, idempotency, cleanup,
# object storage permissions và revocation thực tế.
~~~

**Không ghi raw rows vào log khi serialize hoặc khi gặp lỗi**. Nếu hệ thống có middleware capture HTTP body trước khi policy chạy, phải sửa ở ranh giới ingress/egress; giả mã trên không bảo vệ được bản sao đã phát sinh ở tầng đó.

## 20. Ngăn file tạm và lỗi trở thành kho dữ liệu thừa

Worker có thể tạo:

- file tạm khi chuyển CSV sang XLSX/PDF;
- bản preview;
- file lỗi khi job thất bại;
- nhiều phiên bản sau retry;
- output trung gian chưa được giảm dữ liệu;
- object không còn được tham chiếu sau khi job bị hủy.

### 20.1. Quy tắc xử lý

1. **Giảm ở đầu pipeline**: đọc/projection đúng trường trước khi serialize; tránh tạo file raw rồi mới xóa cột.
2. **Chọn vùng temp có kiểm soát**: giới hạn quyền và tránh thư mục dùng chung công khai.
3. **Cleanup cả nhánh lỗi**: finally/đường dọn bù cho timeout, crash và retry.
4. **Không log dữ liệu**: chỉ ghi loại lỗi, jobRef, policyRef, mã tương quan và trạng thái.
5. **Phát hiện orphan object**: đối soát object không có job hợp lệ, file hết hạn và bản cũ.
6. **Giới hạn retention ở DLQ**: không giữ raw payload khi job chỉ cần tham chiếu.
7. **Kiểm chứng trước READY**: schema, field names, format, metadata, nơi nhận, policy version.
8. **Không tự giữ file để debug vô hạn**: nếu có ngoại lệ điều tra, phải có quyền, mục đích và thời hạn.

### 20.2. Streaming có thể giảm bản sao trung gian, nhưng không thay policy

Ghi file theo luồng giúp tránh tải toàn bộ dataset vào RAM và có thể giảm nhu cầu file trung gian. Tuy nhiên, nếu luồng vẫn chứa mọi bản ghi/field thì **không phải minimization về mặt dữ liệu**. Cần kiểm tra quyền, bộ lọc và giới hạn trước khi bắt đầu; xử lý cancel/partial output an toàn.

## 21. Audit và quan sát export mà không log file thô

Audit của export cần trả lời **ai, mục đích nào, trên phạm vi nào, tạo bản nào, gửi cho ai, lúc nào và trạng thái vòng đời**.

Ví dụ:

~~~json
{
  "event": "export.generated",
  "exportJobRef": "EXP-DEMO-019",
  "reportType": "DELIVERY_DELAY_BY_REGION",
  "actorRole": "operations_analyst",
  "recipientRef": "TEAM-DEMO-OPS",
  "fieldContractRef": "delivery_delay_region_v3",
  "policyRef": "export-policy-v4",
  "result": "READY",
  "correlationId": "CORR-DEMO-050"
}
~~~

Đây là log giả, không chứa dữ liệu khách hàng. Nếu cần ghi số dòng hoặc bytes nhằm giám sát, hãy xem xét mức chi tiết và độ nhạy cảm của metadata đó. Đừng để audit trở thành một bản sao đầy đủ của file.

### 21.1. Cần quan sát ở đâu?

| Lớp | Bằng chứng mong đợi | Dữ liệu nên tránh ghi |
| --- | --- | --- |
| API tạo job | Actor, report, policy, quyết định | Raw filter nhạy cảm, toàn request |
| Worker | Job status, schema version, error category | Giá trị từng dòng, raw CSV |
| Object storage | Mã object, trạng thái, lifecycle | Tên file chứa PII |
| Download | Actor, thời điểm, jobRef, trạng thái | Token signed URL đầy đủ |
| Email/notification | Người nhận theo mã, trạng thái gửi | File đính kèm trong log |
| Cleanup | Tài sản đã xử lý, bản lỗi và lý do | Nội dung nhạy cảm |
| Incident | Mã finding, phạm vi, biện pháp | Chụp màn hình/tệp thật trong ticket rộng quyền |

**Metric “download count” không chứng minh file đã được xóa ở máy người nhận**. Cần nêu rõ phạm vi quan sát kỹ thuật.

## 22. Mô hình đe dọa cho export

Một số đường gây sự cố:

| Kịch bản | Sai lệch | Kiểm soát quan trọng |
| --- | --- | --- |
| Actor đổi tenant ID ở request | Xuất dữ liệu tenant khác | Tenant từ identity tin cậy, kiểm tra tại query |
| Export all tự động | Lượng bản ghi lớn ngoài mục đích | Row/field/time scope, volume budget |
| XLSX có sheet ẩn | Lộ thông tin ngoài báo cáo | Tạo workbook mới, kiểm tra sheet/metadata |
| PDF che bằng overlay | Text gốc vẫn trích xuất được | Redaction thật và kiểm chứng bản phát hành |
| Link tải tồn tại dài | URL bị chuyển tiếp và tải trái ý | TTL, scope, xác thực lại hoặc download proxy |
| Job cũ chạy sau khi quyền bị thu hồi | Xuất trái quyền hiện tại | Revalidate trước publish/download |
| Tên file chứa danh tính | PII trong log/CDN/mail | Tên file bằng tham chiếu không nhạy cảm |
| CSV chứa công thức từ input | Mở file gây xử lý công thức không mong muốn | Encode dạng text, kiểm thử định dạng |
| Retry nhiều lần | Nhiều bản sao orphan | Idempotency, cleanup và kiểm kê |
| Scheduled export gửi email hàng ngày | Nhân bản nhiều hộp thư | Review necessity, giảm lịch, đường tải có quyền |
| Staging dùng file production | Rò dữ liệu sang môi trường yếu | Synthetic test files, cấm copy mặc định |
| Restore backup sau xóa | File hết hạn xuất hiện lại | Kiểm tra expiry/revocation khi restore |
| Consumer ngoài tổ chức giữ tiếp | Không kiểm soát lifecycle | Điều kiện chia sẻ, quyền, đối soát bên nhận |

**Không thể loại bỏ hoàn toàn rủi ro sau khi người nhận hợp lệ đã nhận bản sao**, nhưng giảm dữ liệu ban đầu và kiểm soát quyền/retention vẫn giảm đáng kể phạm vi có thể bị lộ.

## 23. Kiểm thử end-to-end cho giảm export

Bộ test cần đi từ request đến file người nhận thật sự tải, không chỉ unit test của policy evaluator.

| Test case | Kết quả mong đợi |
| --- | --- |
| User có quyền xem nhưng không có quyền export | Export bị từ chối tại server/worker |
| Actor đổi tenant trong filter | Không bao gồm bản ghi tenant khác |
| Báo cáo tổng hợp được duyệt | File chỉ có field trong allowlist |
| Thêm cột mới vào database | Không tự xuất cột mới |
| Chọn khoảng thời gian vượt phạm vi | Từ chối hoặc giới hạn theo policy |
| Consumer analytics yêu cầu raw phone | Không nhận số liên hệ gốc |
| Nhóm báo cáo chỉ có một người | Phải đánh giá nguy cơ suy luận, không tự gọi là anonymous |
| CSV có chuỗi giống công thức | Không bị thực thi như công thức ở ứng dụng đích đã kiểm thử |
| XLSX có sheet/comment/metadata không cần | File phát hành không mang nội dung ẩn |
| PDF đã che | Không còn nội dung cần loại trong text layer/metadata theo kiểm chứng |
| Job đang chạy thì actor hết assignment | Revalidate theo policy trước phát hành |
| URL tải của user A được user B dùng | Không mở rộng quyền ngoài mô hình đã duyệt |
| File bị revoke | Không tạo lần tải mới qua hệ thống quản lý |
| Worker timeout và retry | Không để lại file tạm/raw artifacts không được duyệt |
| Export job thất bại | Error/log không chứa raw rows |
| Export quá hạn | Object và cache được xử lý theo lifecycle |
| Restore backup | File cũ quá hạn không được phát hành lại |
| Staging/CI thực thi export | Chỉ dùng dữ liệu giả hoặc dataset được phép |
| Scheduled job không có người nhận hợp lệ | Không tự phát file theo cấu hình cũ |
| Hệ thống sinh manifest | Chỉ chứa metadata cần, không raw PII |

### 23.1. Given–When–Then

~~~text
Given:
  - user là operations_analyst trong tenant A
  - mục đích được duyệt là DELIVERY_DELAY_BY_REGION
  - trường nguồn có tên, điện thoại, địa chỉ và ghi chú
When:
  - user yêu cầu export CSV cho tháng đã được duyệt
Then:
  - server chỉ đọc rows tenant A trong kỳ được phép
  - file chỉ có region, week, total_count, late_count
  - không có raw phone/address/note ở file, temp, log, queue
  - object được bảo vệ và có lifecycle theo policy
  - chỉ recipient đã duyệt được download

Given:
  - user có quyền read_summary nhưng không có export
When:
  - user gửi trực tiếp POST /exports
Then:
  - API từ chối và không tạo job/file tạm
  - log chỉ ghi metadata từ chối phù hợp

Given:
  - job đang tạo file thì assignment bị thu hồi
When:
  - worker chuẩn bị publish file
Then:
  - worker đánh giá lại quyền theo policy
  - file không được phát hành nếu điều kiện không còn hợp lệ
  - artifacts tạm được cleanup theo quy trình
~~~

Test còn phải kiểm tra **nested fields, lỗi serialize, concurrency, pagination, repeated exports, retry, signed link, replay event và restoring backup**. Nên dùng dữ liệu tổng hợp/giả với giá trị đặc trưng dễ phát hiện nếu lộ ngoài contract.

## 24. Chỉ số đánh giá mức giảm export

Một chương trình tối thiểu hóa export không nên chỉ đếm số lần người dùng bấm Download; cần xem **dung lượng dữ liệu rời hệ thống và số bản sao tồn tại**.

| Chỉ số | Câu hỏi quản trị |
| --- | --- |
| Số job export theo reportType | Loại báo cáo nào thật sự cần file? |
| Tỷ lệ export có purpose/owner/recipient xác nhận | Bao nhiêu file có căn cứ và người nhận rõ? |
| Số trường nhạy cảm bị loại khỏi schema export | Có giảm mức dữ liệu thật không? |
| Tỷ lệ report dùng aggregate thay dòng cá nhân | Có giảm nhu cầu đưa dữ liệu cá nhân ra file? |
| Số rows/bytes theo actor/purpose | Có hành vi xuất khối lượng lớn bất thường? |
| Số file định kỳ không có người tải | Có thể thay bằng on-demand không? |
| Số job denied/reviewed | Policy có được thực thi và review đúng không? |
| Thời gian tồn tại file READY/EXPIRED | File quá hạn có được dọn không? |
| Số temp/orphan/export files còn tồn tại | Có đường tạo bản sao không quản lý? |
| Số event/log/ticket chứa raw export payload | Có drift ở observability không? |
| Số lỗi cross-tenant hoặc field leakage | Kiểm thử và bảo vệ hoạt động thế nào? |
| Tỷ lệ export đã kiểm tra schema cuối | Có bằng chứng kiểm chứng file phát hành? |
| Số ngoại lệ giữ file còn hiệu lực | Có owner và mốc kết thúc không? |

Một chương trình có **số export giảm nhưng một export mới chứa toàn bộ database** có thể vẫn rủi ro hơn trước. Chỉ số nên phân tầng theo loại dữ liệu và tác động. Đừng thu lại raw nội dung file vào telemetry chỉ để đo hiệu quả.

## 25. Governance và review thay đổi

Một export contract có thể bị mở rộng khi thêm field, đổi consumer hoặc thêm định dạng.

### 25.1. Những thay đổi cần review

- Thêm nút Export ở màn hình mới.
- Bổ sung cột vào CSV/XLSX hoặc cho tải dữ liệu ở dạng raw.
- Thêm người nhận, đối tác hoặc email distribution list.
- Đổi từ report aggregate sang row-level.
- Tăng số rows, kỳ báo cáo hoặc số lần export mỗi ngày.
- Chuyển từ tải thủ công sang scheduled report.
- Thêm PDF/ZIP/ảnh hoặc file đính kèm.
- Thay đường lưu sang object/CDN/provider khác.
- Đổi signed URL TTL hoặc download authorization.
- Thêm dataset từ nguồn có nhãn nhạy cảm cao hơn.
- Tái sử dụng file export cho nghiên cứu, AI hoặc kiểm thử.
- Đổi retention, backup lifecycle hoặc cách xử lý file sau revoke.

### 25.2. Quy trình phê duyệt

~~~mermaid
flowchart TD
    A[Đề xuất export mới hoặc thay đổi] --> B[Mô tả purpose, actor, recipient]
    B --> C{Có lựa chọn không tạo file?}
    C -->|Có| D[Đánh giá dashboard/API/aggregate]
    C -->|Không| E[Định nghĩa row, field, precision và format]
    D --> E
    E --> F[Classification, legal/policy và risk review]
    F --> G[Owner phê duyệt contract + lifecycle]
    G --> H[Triển khai PEP, worker, storage và cleanup]
    H --> I[Test file thực tế + các đường lỗi]
    I --> J{Đạt tiêu chí?}
    J -->|Không| H
    J -->|Có| K[Phát hành có giám sát]
    K --> L[Theo dõi volume, drift, orphan files]
    L --> M[Review lại khi điều kiện thay đổi]
~~~

Chủ dữ liệu xác định tính cần và bên nhận; đội bảo mật/quyền riêng tư đánh giá tác động; chủ hệ thống chịu trách nhiệm thực thi. Các nghĩa vụ lưu hoặc chia sẻ theo quy định áp dụng phải được bộ phận có thẩm quyền xác minh; **không tự suy ra thời hạn pháp lý từ loại file hoặc nhãn**.

## 26. Tình huống thực hành: Cắt giảm CSV xuất từ hệ thống bán hàng

Một nền tảng có bảng đơn hàng:

~~~text
orders(
  order_ref,
  tenant_id,
  status,
  delivery_region,
  delivery_address,
  recipient_name,
  recipient_phone,
  customer_email,
  order_amount,
  free_text_note,
  created_at,
  updated_at
)
~~~

Hệ thống cung cấp nút **Export all orders** cho role Operations. Mỗi sáng, job tự tạo CSV chứa tất cả trường của mọi đơn trong năm, gửi tới 15 email nội bộ. File được lưu trong bucket không có lifecycle rõ và đường tải dùng signed URL hiệu lực dài. Mỗi khi lỗi, worker ghi 20 dòng dữ liệu đầu tiên vào log; QA lấy file CSV production để kiểm thử import. Các bản backup giữ những file đã hết hạn của bucket.

Trong khi đó, nhu cầu thực tế được chủ nghiệp vụ xác nhận là:

- Theo dõi **tỷ lệ giao trễ theo vùng mỗi tuần**.
- Đối soát **một số đơn bị khiếu nại** với actor được giao.
- Cung cấp **một bản chứng từ cụ thể** khi có yêu cầu hợp lệ.
- Không cần gửi danh sách khách hàng đầy đủ cho toàn bộ Operations.

### 26.1. Phân tích sai lệch

| Hành vi hiện tại | Vấn đề | Biện pháp |
| --- | --- | --- |
| Export all mọi đơn | Quá rộng cả rows, fields và thời gian | Tách reportTypes và scope theo nhiệm vụ |
| File đầy đủ gửi 15 email | Bản sao và nơi nhận vượt nhu cầu | Dashboard/on-demand + recipient được duyệt |
| SELECT * trên bảng orders | Dữ liệu mới có thể tự đi vào file | Projection theo allowlist có version |
| Gửi địa chỉ, email, phone cho báo cáo vùng | Thừa thông tin liên lạc cá nhân | Aggregate theo vùng/kỳ |
| Bucket giữ vô hạn | Không có lifecycle/owner | TTL và cleanup, ngoại lệ riêng |
| Signed URL dài | Có thể chuyển tiếp, khó kiểm soát tải | URL có hạn hoặc download proxy xác thực |
| Log 20 dòng raw CSV | Nhân bản dữ liệu vào log collector | Error category + jobRef, không raw rows |
| QA dùng production CSV | Rủi ro ở môi trường thử nghiệm | Synthetic fixtures với dữ liệu giả |
| Backup hồi sinh file đã hết hạn | Tăng số bản sao sau restore | Reconcile expiry/revocation khi phục hồi |
| Role Operations có quyền export tổng thể | Không ràng buộc record/purpose | Export action, row/tenant/assignment và approval |

### 26.2. Thiết kế hai contract thay thế

**Contract A — Báo cáo vùng/tổng hợp**

~~~json
{
  "reportType": "DELIVERY_DELAY_BY_REGION",
  "periodRef": "WEEK-DEMO-03",
  "fields": [
    "delivery_region",
    "report_week",
    "total_count",
    "late_count"
  ],
  "recipientRef": "TEAM-DEMO-OPS"
}
~~~

Người nhận xem dashboard hoặc nhận file tổng hợp ngắn hạn. Cần kiểm tra rủi ro nhóm nhỏ trước khi cho tải/công bố. Không có tên, số điện thoại hay địa chỉ chi tiết.

**Contract B — Đối soát đơn được giao**

~~~json
{
  "reportType": "ORDER_RECONCILIATION_DETAIL",
  "caseRef": "CASE-DEMO-014",
  "periodRef": "PERIOD-DEMO-01",
  "recipientRef": "ASSIGNED_RECONCILIATION_TEAM"
}
~~~

Trường và bản ghi được quyết định ở server theo vụ việc, role và policy. Không để client tự gửi một danh sách trường tùy ý gồm mọi dữ liệu cá nhân rồi coi đó là hợp đồng được duyệt.

### 26.3. Kế hoạch migration từ export cũ

1. Lập inventory các job, file, bucket, đường gửi email, nơi người nhận lưu và các bản sao liên quan.
2. Thống nhất ba mục đích khác nhau: báo cáo vùng, đối soát khiếu nại, cung cấp chứng từ.
3. Loại scheduled export toàn bộ; cân nhắc dashboard cho mục đích tổng hợp.
4. Định nghĩa reportType/field allowlist và row scope riêng, tạo file khi thực sự cần.
5. Phân quyền export ở API và worker; revalidate khi quyền/policy đổi.
6. Thay SELECT * bằng projection có schema version và kiểm tra file cuối.
7. Thay email attachment đại trà bằng đường phân phối có kiểm soát, có owner và thời hạn.
8. Sửa logger, dọn temp/orphan files, kiểm tra bucket, URL, CDN, queue/DLQ.
9. Dùng synthetic CSV/XLSX/PDF để thử format và các ca lỗi.
10. Xác minh file/bản sao lịch sử xử lý theo retention và nghĩa vụ áp dụng; backup restore không làm file quá hạn được phục vụ lại.
11. Kiểm thử cross-tenant, export lớn, lỗi, dữ liệu ẩn trong file và quyền bị thu hồi giữa job.
12. Đo số bản sao, lượng dữ liệu xuất và finding còn mở sau thay đổi.

### 26.4. Tiêu chí nghiệm thu

- Báo cáo vùng không xuất dữ liệu liên hệ cá nhân hoặc ghi chú đơn.
- Đối soát chỉ gồm hồ sơ được giao và các trường thật sự cần.
- Export không được kế thừa tự động từ quyền read.
- File có đúng schema, trường, số bản ghi và độ chi tiết được phê duyệt.
- Không có raw values ngoài hợp đồng trong PDF/CSV/XLSX, temp, log, event, DLQ.
- Người không được duyệt không thể tải qua jobRef, object path hoặc URL còn hiệu lực.
- Signed URL, file object và cache tuân theo lifecycle đã xác định.
- Retention/xóa xử lý các bản sao thực tế, có ngoại lệ được duyệt nếu cần.
- Test với dữ liệu giả, bao gồm công thức CSV, text layer PDF, sheet ẩn và restore.
- Chủ dữ liệu có evidence về scope và hiệu quả giảm export, không chỉ dashboard số job.

### 26.5. Câu hỏi tự kiểm tra

1. Vì sao export là một **bản sao mới** thay vì chỉ một thao tác xem?
2. Khi nào dashboard hoặc API có phân quyền phù hợp hơn CSV chi tiết?
3. Vì sao giảm số cột nhưng vẫn xuất toàn bộ rows có thể chưa đủ?
4. Quyền read_raw một record có tự tạo quyền export hàng loạt không?
5. Những điều gì cần kiểm tra ở PDF, XLSX và CSV ngoài cột hiển thị?
6. Vì sao signed URL hết hạn không xóa file người nhận đã tải?
7. Có thể đánh giá lại quyền trong job dài như thế nào?
8. Nếu worker tạo file tạm rồi crash, cần cơ chế cleanup nào?
9. Vì sao tên file và error log cũng là nơi có thể lộ dữ liệu?
10. Export đã xóa ở bucket chính nhưng backup còn bản cũ thì có thể tuyên bố xóa sạch ngay không?
11. Vì sao aggregation theo nhóm nhỏ chưa chắc vô danh?
12. Metric nào chứng minh dữ liệu xuất thực sự giảm thay vì chỉ giảm số nút Download?

## 27. Checklist thực hành trước khi duyệt một export

- **Necessity:** Có cần tạo file hay đủ với dashboard, API hoặc tổng hợp?
- **Purpose:** Mục đích cụ thể, actor và người nhận đã xác định và phê duyệt.
- **Data inventory:** Biết nguồn, classification, category, lineage và mọi bản sao.
- **Rows:** Giới hạn tenant, quan hệ với bản ghi, kỳ và trạng thái.
- **Fields:** Có allowlist độc lập với entity/source schema.
- **Precision:** Đã cân nhắc aggregate, suppression, masking và thay giá trị gốc.
- **Recipient:** Có quyền nhận và giới hạn chia sẻ tiếp.
- **Action:** Export/download/share được kiểm tra riêng với read.
- **Format:** CSV chống formula injection; XLSX không sheet ẩn; PDF xử lý layer/metadata; ZIP kiểm soát thành phần.
- **File metadata:** Tên file, path, URL, author, comments không chứa thông tin ngoài nhu cầu.
- **Storage:** Vùng tạm và kết quả có quyền, mã hóa và lifecycle phù hợp.
- **Distribution:** URL/download/email có quyền, thời hạn và cơ chế thu hồi thích hợp.
- **Job safety:** Idempotency, retry, cancellation, revalidation và cleanup đường lỗi.
- **Observability:** Audit chỉ chứa metadata đủ, không log raw file/rows.
- **Retention:** File nguồn, temp, cache, DLQ, backup và đối tác có quy tắc riêng.
- **Nonproduction:** Dùng dữ liệu giả, không tự copy file production vào staging/CI.
- **Verification:** Kiểm tra file thực tế, cả nội dung nhìn thấy và nội dung ẩn.
- **Governance:** Owner, policy version, người duyệt, exception và tiêu chí review lại rõ ràng.

## 28. Tổng kết

**Giảm export file** là thực hiện tối thiểu hóa dữ liệu tại điểm dữ liệu **rời khỏi luồng xử lý trực tiếp để trở thành bản sao dễ lưu, tải và chia sẻ tiếp**. Cần bắt đầu bằng câu hỏi **có thật sự phải tạo tệp không**; nếu có, tiếp tục giảm **rows, fields, precision, recipients, frequency và lifetime**.

Chuỗi thiết kế đáng tin cậy là **xác định mục đích → chọn dashboard/API hoặc file cần thiết → phân quyền riêng cho export → áp dụng row/field projection và aggregate/masking phù hợp → kiểm tra định dạng/metadata → phân phối có quyền và thời hạn → audit metadata tối thiểu → dọn bản sao và kiểm chứng retention/xóa**.

Một hệ thống chỉ thực sự giảm export khi **dữ liệu thừa không còn được đưa vào file mới**, **đường tải và nơi nhận được kiểm soát**, và **những file tạm, file cũ hoặc bản sao ngoài mục đích không tiếp tục tồn tại không cần thiết**. Việc đổi nhãn, ẩn nút download hoặc đặt mật khẩu cho file **không thay thế** những kiểm soát này.

