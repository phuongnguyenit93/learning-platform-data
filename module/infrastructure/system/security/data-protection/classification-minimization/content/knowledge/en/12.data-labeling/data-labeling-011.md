# Label visibility

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **label visibility** (khả năng hiển thị nhãn) trong phân loại dữ liệu, bao gồm **ai nhìn thấy nhãn, nhãn xuất hiện ở đâu, dưới hình thức nào và có được truyền theo dữ liệu hay không**.
- Phân biệt **khả năng nhìn thấy nhãn** với **quyền xem nội dung**, **độ chính xác của nhãn**, **tính bền vững của metadata** và **việc thực thi chính sách**.
- Thiết kế vị trí hiển thị phù hợp cho nhãn ở giao diện nghiệp vụ, data catalog, file/document, dashboard, API, object storage, data pipeline và bản xuất.
- Quyết định mức thông tin nhãn cần tiết lộ cho từng vai trò, tránh nhãn hoặc metadata vô tình làm lộ dữ liệu cá nhân, tên dự án hoặc cấu trúc bảo mật nội bộ.
- Xác định quy tắc kế thừa, lan truyền, kiểm tra và thay đổi nhãn khi dữ liệu được sao chép, trích xuất, tổng hợp, masking hoặc chia sẻ cho bên thứ ba.
- Kiểm chứng rằng nhãn đến được những **điểm ra quyết định** cần thiết và rằng các biện pháp như hạn chế thu thập, phân quyền, masking, retention, xóa và bảo vệ bản sao được áp dụng độc lập với việc có nhìn thấy nhãn trên màn hình hay không.

## 1. Label visibility là gì?

Trong quản trị phân loại dữ liệu, **label** là nhãn hoặc dấu hiệu mô tả loại dữ liệu, mức độ nhạy cảm hoặc yêu cầu xử lý theo chính sách. Ví dụ một tổ chức có thể dùng `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` và `RESTRICTED`. Đây chỉ là **hệ nhãn nội bộ minh họa**, không phải bộ mức bắt buộc cho mọi doanh nghiệp hay yêu cầu pháp luật.

**Label visibility** mô tả cách nhãn được **trình bày, truy xuất hoặc truyền tới những người và thành phần hệ thống cần biết** để nhận diện và xử lý dữ liệu đúng quy tắc. Nhãn có thể xuất hiện dưới dạng chữ ở đầu tài liệu, biểu tượng trong giao diện, một cột catalog, metadata của object, thuộc tính trong API hoặc tham số trong pipeline phân tích.

Ví dụ, một nhân viên hỗ trợ mở đơn hàng có số điện thoại người nhận. Hệ thống có thể:

- Hiển thị ký hiệu `CONFIDENTIAL` cạnh mục thông tin liên hệ để nhân viên biết dữ liệu cần hạn chế.
- Che số điện thoại theo vai trò, chỉ hiển thị khi có yêu cầu nghiệp vụ được phép.
- Cung cấp nhãn và mã chính sách trong catalog cho người quản trị để kiểm tra dòng dữ liệu.
- Truyền metadata phân loại tới job xuất dữ liệu để job áp quy tắc hạn chế xuất.

Tuy nhiên, **nhìn thấy dòng chữ `CONFIDENTIAL` không chứng minh hệ thống đã chặn truy cập sai**, và **ẩn nhãn khỏi giao diện không có nghĩa dữ liệu không được phân loại**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, label visibility là điểm giao giữa chính sách phân loại, data inventory, data map và những điểm con người/hệ thống ra quyết định: xem, sửa, xuất, chia sẻ, lưu giữ, xóa hay đưa dữ liệu vào log, backup và môi trường kiểm thử.

> **Nguyên tắc:** Nhãn cần hiện **đúng nơi, với đúng người, đủ thông tin để hành động**, nhưng bản thân nhãn và metadata đi kèm cũng phải được kiểm soát.

### 1.1. Một nhãn có nhiều dạng biểu diễn

Cùng một dữ liệu có thể có:

| Dạng | Ví dụ minh họa | Đối tượng sử dụng |
|---|---|---|
| **Nhãn hiển thị cho người** | Dòng “Nội bộ – Hạn chế chia sẻ” trên màn hình | Nhân viên nghiệp vụ |
| **Nhãn dạng mã** | `classification: CONFIDENTIAL` | Dịch vụ, data catalog, automation |
| **Mã chính sách tham chiếu** | `classification_policy: data-policy-v1` | Governance, Security, Compliance |
| **Thuộc tính cấp trường** | `recipient_phone → RESTRICTED` | API, database, data engineering |
| **Nhãn cấp tập dữ liệu** | `orders-export.csv → RESTRICTED` | Công cụ xuất file, object storage |
| **Dấu hiệu người đọc thấy trên bản in** | Header/footer “Confidential” | Người nhận tài liệu trong phạm vi thích hợp |

Cần xác định **dạng nào là nguồn metadata đáng tin, dạng nào chỉ để nhắc nhở**. Một watermark có ích cho nhận thức người dùng, nhưng không thay cho ACL, mã hóa hoặc cơ chế đánh dấu metadata ở nơi xử lý.

### 1.2. Hiển thị nhãn phục vụ ai?

Một thiết kế tốt phân biệt ít nhất ba nhóm:

1. **Người sử dụng dữ liệu** cần hướng dẫn dễ hiểu: dữ liệu có thể được xem, tải, in, gửi hoặc sao chép trong phạm vi nào?
2. **Người quản trị dữ liệu** cần metadata đầy đủ hơn: owner, phạm vi nhãn, thời điểm đánh giá, nguồn phân loại, trạng thái xác minh và điểm lưu.
3. **Hệ thống thực thi kiểm soát** cần nhãn dạng máy đọc được, ID ổn định, nguồn đáng tin và quy tắc ánh xạ sang hành vi được phép.

Một người dùng cuối không nhất thiết cần thấy tên nội bộ của chính sách hoặc topology; hệ thống tự động lại không thể chỉ dựa vào một dòng chú thích trong UI.

## 2. Phân biệt các khái niệm dễ nhầm

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Label assignment** | Dữ liệu được gán nhãn gì, dựa trên quy tắc nào? | Số điện thoại của đơn đặt hàng được đánh giá theo chính sách |
| **Label visibility** | Ai hoặc hệ thống nào nhìn thấy/đọc được nhãn ở đâu? | Nhãn hiện cạnh field ở Support UI và trong catalog |
| **Data visibility** | Ai được xem chính dữ liệu? | Nhân viên xem số đã masking, người có quyền mới xem đầy đủ |
| **Label propagation** | Nhãn có theo dữ liệu qua sao chép, biến đổi, export không? | Nhãn được đính vào metadata của bản CSV sau export |
| **Label persistence** | Nhãn còn tồn tại khi đóng/mở, tải, chuyển định dạng không? | File được tải vẫn có metadata hoặc dấu hiệu phù hợp |
| **Policy enforcement** | Hệ thống có áp hành động dựa trên nhãn và điều kiện khác không? | Chặn export cho vai trò không có quyền |
| **Classification accuracy** | Nhãn có đúng với nội dung và ngữ cảnh thực tế không? | Tập kết hợp có làm mức rủi ro tăng lên không? |
| **Label governance** | Ai có thể tạo, xem chi tiết, sửa, hạ, gỡ hoặc phê duyệt nhãn? | Data owner phê duyệt reclassification theo quy trình |

**Một bộ dữ liệu có thể được phân loại đúng nhưng hiển thị sai.** Ví dụ catalog có nhãn `RESTRICTED`, song màn hình xuất file không hiển thị bất kỳ cảnh báo nào. Ngược lại, một UI có biểu tượng “nhạy cảm” vẫn có thể để API trả về toàn bộ dữ liệu cho người không có quyền.

**Không đánh đồng label visibility với privacy notice.** Một nhãn nội bộ chủ yếu hỗ trợ người được giao trách nhiệm xử lý; nghĩa vụ thông tin cho chủ thể dữ liệu và điều kiện xử lý theo luật áp dụng phải được đánh giá riêng.

## 3. Những câu hỏi quyết định mức độ hiển thị nhãn

Trước khi thiết kế, trả lời:

1. **Nhãn thuộc đối tượng nào?** Field, bản ghi, file, bảng, dataset, luồng hay workspace?
2. **Ai là người cần thấy?** Data owner, analyst, nhân viên hỗ trợ, SRE, quản trị viên, bên nhận ngoài tổ chức hay người dùng cuối?
3. **Họ cần làm gì khi thấy nhãn?** Không xuất, yêu cầu phê duyệt, chỉ xem bản masking, chọn nơi lưu, đánh giá retention hay kiểm tra quyền?
4. **Hiển thị chi tiết nào là đủ?** Tên mức, hướng dẫn xử lý, mã chính sách, danh mục dữ liệu, owner hay lịch sử quyết định?
5. **Nhãn có thể tiết lộ thông tin ngoài ý muốn không?** Tên dự án bí mật, dữ liệu về sức khỏe, nguồn điều tra, người sở hữu hoặc hạ tầng nhạy cảm?
6. **Điều gì xảy ra khi nhãn mất, chưa có hoặc không đọc được?** Người dùng/hệ thống có vô tình cho phép thao tác không?
7. **Nhãn có đi theo dữ liệu khi sao chép hoặc chuyển định dạng không?** Nếu không, điểm nhận biết và kiểm soát thay thế nằm ở đâu?
8. **Ai phê duyệt thay đổi?** Đặc biệt việc giảm mức nhãn có tác động tới quyền và khả năng chia sẻ.

Điểm cốt lõi là **tính hữu dụng và giới hạn tiết lộ**: cho đúng chủ thể thông tin đủ để hành động, không cần tiết lộ toàn bộ phân tích rủi ro hoặc chi tiết metadata cho tất cả người xem.

## 4. Ma trận ai được nhìn thấy thông tin nhãn

Một mô hình phân quyền theo vai trò có thể tách **mức nhãn** khỏi **lý do, nguồn chứng cứ và chi tiết metadata**.

| Vai trò minh họa | Mức hiển thị thường cần | Không nên mặc định tiết lộ |
|---|---|---|
| **Nhân viên xử lý nghiệp vụ** | Nhãn dễ đọc, hướng dẫn sử dụng/chia sẻ tương ứng | Lý do nhạy cảm chi tiết hoặc cấu trúc bảo mật nội bộ không cần |
| **Data Owner / Steward** | Nhãn, đơn vị áp dụng, owner, căn cứ phân loại, trạng thái xác minh | Nội dung bản ghi thô nếu chỉ cần kiểm kê metadata |
| **Security / Governance** | Nhãn, chính sách, lịch sử thay đổi, luồng, bằng chứng kiểm soát theo quyền | Quyền mặc định đọc mọi nội dung dữ liệu cá nhân |
| **Developer / SRE** | Mã nhãn, contract, nơi lưu, yêu cầu logging và access | Mọi giá trị nhạy cảm trong production để debug |
| **Analyst** | Nhãn dataset và lời nhắc về xuất/tổng hợp | Bảng ánh xạ định danh hay nhãn nội bộ không phục vụ công việc |
| **Bên thứ ba được phê duyệt** | Chỉ nhãn hoặc yêu cầu xử lý cần thiết theo thỏa thuận | Toàn bộ taxonomy nội bộ, tên hệ thống nhạy cảm, owner cá nhân |
| **Người dùng bên ngoài** | Thông tin và hành vi giao diện phù hợp quyền/nghĩa vụ áp dụng | Mã chính sách và chi tiết phân loại nội bộ không cần thiết |

**Nhãn nhìn thấy không có nghĩa dữ liệu được phép xem.** Ví dụ người quản trị metadata có thể xem `asset_id`, `classification` và `owner` mà không có quyền đọc bảng khách hàng. Thiết kế nên tách quyền `read_label`, `read_data`, `change_label` và `export_data` theo khả năng hệ thống.

### 4.1. Tiết lộ tối thiểu ngay cả với metadata

Giả sử nhãn có giải thích: “RESTRICTED – điều tra gian lận của khách hàng VIP”. Nếu thông tin ấy hiển thị cho người không cần biết, metadata tự tiết lộ một sự kiện kinh doanh nhạy cảm. Có thể hiển thị thông điệp trung tính như “Dữ liệu hạn chế – liên hệ người có thẩm quyền” và giữ phần lý do chi tiết ở hồ sơ quản trị được phân quyền.

Một ví dụ khác: giá trị `classification=RESTRICTED` trên API công khai có thể làm kẻ quan sát suy ra tài nguyên nào đặc biệt quan trọng. Vì vậy, **khả năng truy xuất nhãn phải được thiết kế với cùng tư duy kiểm soát truy cập như metadata nội bộ khác**.

### 4.2. Khi không có quyền hoặc nhãn chưa xác minh

Người dùng không có quyền xem dữ liệu nên nhận phản hồi phù hợp chính sách, ví dụ thông báo chung về quyền, không phải toàn bộ chi tiết nhãn và dữ liệu. Tránh thông báo giúp liệt kê tài sản không được phép truy cập.

Nếu nhãn `UNKNOWN` hoặc `PENDING_REVIEW`, hệ thống không nên mặc định coi dữ liệu là `PUBLIC`. Cần định nghĩa chính sách fallback: chặn hành động rủi ro cao, dùng mức bảo vệ thận trọng hoặc chuyển owner xử lý, tùy độ trọng yếu và khả năng vận hành.

## 5. Nhãn hiển thị ở những điểm nào của giao diện?

### 5.1. Data catalog và công cụ quản trị

Catalog thường là nơi hợp lý để xem nhãn ở nhiều cấp: asset, field, tập dữ liệu và flow. Một trang catalog có thể gồm:

- Tên asset và `asset_id`.
- Label hiện tại và phiên bản chính sách.
- Owner, trạng thái `verified` hoặc `needs_review`.
- Nhóm dữ liệu liên quan, chẳng hạn personal data hoặc financial data.
- Mục đích sử dụng và người nhận được phê duyệt.
- Liên kết tới retention, deletion path và những điểm có bản sao.

Catalog nên hiển thị **metadata vừa đủ**, không cần copy tên, địa chỉ hoặc raw dữ liệu thật vào trang mô tả.

### 5.2. Ứng dụng nghiệp vụ và biểu mẫu

Ở UI xử lý đơn, nhãn có thể được hiển thị cạnh nhóm trường hoặc tại vị trí thao tác có rủi ro: `Xem đầy đủ`, `Tải CSV`, `Chia sẻ`, `In`. Thông điệp nên chỉ ra **hành động**: “Thông tin người nhận – không chia sẻ ngoài quy trình giao hàng được phê duyệt”.

Chỉ màu sắc không đủ: người dùng có thể không nhận biết màu, màn hình có thể ở chế độ tương phản kém hoặc bị in đen trắng. Dùng **chữ hoặc ký hiệu kèm diễn giải**, nhất quán giữa các ứng dụng và hỗ trợ khả năng truy cập.

### 5.3. Màn hình xem, tải và chia sẻ file

Với tài liệu hoặc bản xuất, có thể dùng:

- Banner ở đầu trang khi xem tài liệu trong ứng dụng.
- Tên nhãn ở thuộc tính file và thông báo trước khi tải.
- Header/footer hoặc watermark nếu phù hợp ngữ cảnh.
- Metadata máy đọc được hoặc sidecar record nếu định dạng file hỗ trợ.
- Cơ chế chặn, giới hạn hoặc yêu cầu phê duyệt chia sẻ.

**Watermark không phải lớp bảo vệ độc lập**: ảnh chụp màn hình, copy/paste hoặc chuyển định dạng có thể làm mất nó. Tùy định dạng, metadata nhãn cũng có thể bị xóa bởi công cụ bên ngoài.

### 5.4. Dashboard và kết quả truy vấn

Một dashboard tổng hợp có thể có nhãn khác với raw dataset. Nếu dashboard hiển thị dữ liệu tổng hợp phù hợp, người dùng có thể chỉ cần thấy “Báo cáo nội bộ” cùng hướng dẫn export. Nếu dashboard cho phép drill-down tới hồ sơ cá nhân, phải kiểm tra quyền và hiển thị nhãn/ký hiệu của dữ liệu chi tiết tại thời điểm drill-down.

Không được dùng nhãn của dashboard làm bằng chứng rằng **mọi truy vấn bên dưới đều chỉ lấy dữ liệu tổng hợp**. API truy vấn, export và cache có thể vẫn chứa dữ liệu định danh.

## 6. Nhãn ở cấp trường, bản ghi, bảng và tập dữ liệu

Một vấn đề khó là **độ chi tiết (granularity)** của nhãn.

| Đơn vị phân loại | Ví dụ | Vấn đề hiển thị |
|---|---|---|
| **Field/column** | `recipient_phone: RESTRICTED` | UI hỗ trợ có thể cần nhãn/che riêng trường này |
| **Record/row** | Hồ sơ có một trạng thái xử lý đặc biệt | Không nên tiết lộ nhãn riêng của từng người cho người không có quyền |
| **Table/dataset** | `shipping_details: RESTRICTED` | Catalog nên cho thấy nhãn chung và những field đóng góp |
| **Document/file** | `shipping_export.csv: RESTRICTED` | Khi tải hoặc chuyển file, nhãn cần có cơ chế đi kèm |
| **Container/bucket/index** | Kho chứa nhiều bản sao có mức khác nhau | Quyền và thông báo ở cấp chứa phải đáp ứng dữ liệu nhạy cảm có thể hiện diện |
| **Data flow** | `Shipping API → Carrier: RESTRICTED` | Consumer cần biết giới hạn truyền và bên nhận; không chỉ nhìn nhãn ở nguồn |

Ví dụ bảng `orders` có `order_id`, `status`, `recipient_name`, `recipient_phone`, `delivery_address`. Nhãn ở cấp bảng có thể là `RESTRICTED` do chứa thông tin giao hàng. Nhưng một màn hình chỉ hiển thị số lượng đơn theo tuần **không nhất thiết cần hiện cùng nhãn với toàn bộ dữ liệu nguồn**, nếu bản tổng hợp đã được đánh giá độc lập.

### 6.1. Quy tắc kế thừa thận trọng

Khi một file hoặc tập dữ liệu có nhiều trường với nhãn khác nhau, một quy tắc thường dùng trong chính sách minh họa là **nhãn container phải bảo vệ được dữ liệu nhạy cảm nhất bên trong**, trừ khi có cơ chế phân tách và kiểm soát được xác minh.

Tuy nhiên, quy tắc “lấy mức cao nhất” **không thể thay thế đánh giá ngữ cảnh**. Tập kết hợp có thể tạo rủi ro mới ngay cả khi từng trường vốn được gắn nhãn thấp; dữ liệu đã tổng hợp hoặc biến đổi có thể cần được phân loại lại dựa trên khả năng nhận diện và tác động.

Nếu bản export chưa được đánh giá, không được tự gắn `PUBLIC` chỉ vì file được tạo từ một truy vấn có tên “report”.

### 6.2. Nhãn hiển thị là snapshot hay tham chiếu?

Một file đã tải về hôm qua có thể chứa dấu “CONFIDENTIAL”. Hôm nay policy cập nhật hoặc dữ liệu được phân loại lại. Dấu trong file cũ không tự đổi, còn catalog có thể hiển thị nhãn mới. Do đó cần phân biệt:

- **Label tại thời điểm tạo bản sao**: giúp kiểm tra lịch sử của file.
- **Nhãn hiện hành trong hệ thống quản trị**: phục vụ quyết định truy cập và luồng xử lý mới.
- **Phiên bản/chính sách áp dụng**: giúp người kiểm tra biết thay đổi nào dẫn tới khác biệt.

Nếu xử lý tự động phụ thuộc nhãn, cần dùng **nguồn nhãn đáng tin đã xác thực** và chính sách versioning, không tin tuyệt đối vào một chuỗi tự ghi trong file do bên ngoài đưa tới.

## 7. Label visibility trong API, metadata và hệ thống tự động

Hệ thống tự động cần biết nhãn để chọn đường xử lý, nhưng **không nên lấy một trường client tự khai làm quyết định tin cậy**.

### 7.1. Ví dụ API nội bộ minh họa

```json
{
  "asset_id": "orders.shipping_details",
  "classification": "RESTRICTED",
  "policy_version": "data-classification-v1",
  "label_state": "verified",
  "purpose_ids": ["P-SHIPMENT-FULFILLMENT"]
}
```

Đây là **phản hồi metadata giả định** cho một service đã được phép truy cập catalog. Nó không chứa số điện thoại hay địa chỉ thật, và cũng **không phải API công khai mặc định**. Trong thực tế cần kiểm tra danh tính service, quyền truy cập metadata, quyền thay đổi nhãn và tính toàn vẹn của nguồn.

### 7.2. Kiến trúc phân tách metadata và payload

```mermaid
flowchart LR
    O[Data Owner / Steward] -->|Phê duyệt nhãn| C[(Classification Registry)]
    C -->|Metadata được xác thực| P[Policy Decision]
    U[Người dùng / Service] -->|Yêu cầu dữ liệu| A[API]
    A -->|Thông tin vai trò, mục đích, asset| P
    P -->|Quyết định và điều kiện| A
    A -->|Đọc theo quyền| D[(Kho dữ liệu)]
    A -->|Dữ liệu được phép / masking| U
    A -->|Audit metadata tối thiểu| L[(Security Log)]
```

Sơ đồ minh họa một thiết kế **có điều kiện**: việc triển khai thực tế còn tùy kiến trúc. Quan trọng là hệ thống quyết định truy cập dựa trên **nhãn đáng tin + danh tính + vai trò + đối tượng dữ liệu + mục đích + chính sách**, không chỉ dựa vào nhãn.

Một client thêm trường `classification: PUBLIC` vào request **không thể** làm dữ liệu nguồn bị hạ nhãn hoặc làm hệ thống cho phép xuất. Hành động đổi nhãn phải nằm trong workflow có thẩm quyền và được kiểm tra.

### 7.3. Những cách mang nhãn qua hệ thống

| Cơ chế | Khả năng hỗ trợ | Rủi ro/giới hạn |
|---|---|---|
| **Catalog/registry** | Nguồn quản trị tập trung, tra cứu bằng `asset_id` | Cần cập nhật mapping khi phát sinh asset hoặc bản sao |
| **Column/table metadata** | Gắn nhãn với schema hoặc cột trong hệ quản trị | Không tự đi theo mọi câu truy vấn, export hay hệ khác |
| **Object tag/metadata** | Gắn nhãn với object trong storage | Khả năng giữ tag khi copy/download phụ thuộc công cụ và cấu hình |
| **Event envelope/header** | Consumer có thể đọc metadata kèm thông điệp | Header do producer gửi có thể giả mạo nếu không xác thực; DLQ/replay có thể mất metadata |
| **File metadata/sidecar** | Hỗ trợ tài liệu/bản xuất | Chuyển định dạng, email hoặc tải file có thể loại bỏ metadata |
| **UI banner/watermark** | Người dùng trực tiếp thấy cảnh báo | Dễ mất khi copy, chụp màn hình hoặc dùng API |
| **Access policy reference** | Hệ thống quyết định quyền theo mã chính sách | Nhãn hiển thị đơn thuần không thực thi policy |

Không có cơ chế nào mặc nhiên đủ cho mọi định dạng và mọi nền tảng. Nên xác định **điểm quyết định bắt buộc phải có nhãn**, cơ chế kiểm tra khi metadata thiếu và cách đối chiếu sau chuyển đổi.

## 8. Label visibility khi export, chia sẻ và gửi bên thứ ba

Export là nơi nhãn dễ **mất tính hiển thị và tính gắn kết với dữ liệu**. Ví dụ một bảng đã được đánh dấu `RESTRICTED` trong warehouse, nhưng sau khi xuất CSV, người mở file bằng một ứng dụng thông thường có thể không thấy metadata nào.

### 8.1. Quy trình xuất có kiểm soát

Trước khi cho phép export:

1. Xác định dataset, field và đối tượng xuất; kiểm tra nhãn hiện hành.
2. Kiểm tra mục đích xuất, danh tính, vai trò, điều kiện và bên nhận.
3. Xem có thể **giảm field, số bản ghi, độ chi tiết hoặc dùng số liệu tổng hợp** hay không.
4. Áp dụng masking hoặc pseudonymization nếu được phê duyệt và còn phù hợp mục đích.
5. Đặt quy tắc nơi lưu, thời gian tồn tại, quyền tải/chia sẻ và mã tham chiếu bản xuất.
6. Chọn cách mang theo nhãn: metadata, banner, sidecar hoặc quản trị tại hệ lưu tương ứng.
7. Lưu bằng chứng tối thiểu về quyết định, luồng và kết quả, không log raw payload.
8. Kiểm tra vòng đời bản xuất, bản tải về, archive và bản sao ngoài tổ chức theo quy trình.

Một nhãn hiện rõ ở dialog export giúp nhắc người dùng, nhưng **phải có kiểm tra ở server** trước khi trả file. UI không phải rào chắn bảo mật khi API export còn cho gọi trực tiếp.

### 8.2. Bên nhận có taxonomy khác

Đối tác vận chuyển có thể không dùng cùng nhãn `RESTRICTED`. Không nhất thiết cần tiết lộ toàn bộ hệ phân loại nội bộ. Có thể thỏa thuận **yêu cầu xử lý tương ứng**: chỉ sử dụng cho giao hàng, giới hạn quyền, bảo mật truyền/lưu, thời hạn và xóa theo nghĩa vụ được xác định.

| Bên gửi | Cách cung cấp thông tin | Bên nhận cần biết |
|---|---|---|
| Warehouse nội bộ | `RESTRICTED` + policy reference | Job chỉ xuất field đã phê duyệt |
| Export service | Nhãn/metadata và điều kiện tải | Người nhận nào có quyền; thời hạn file |
| Đối tác bên ngoài | Hướng dẫn xử lý/điều kiện chia sẻ đã thống nhất | Mục đích, phạm vi, người có quyền, nghĩa vụ tương ứng |
| Data catalog nội bộ | Lưu mapping source → export → recipient | Owner, việc chia sẻ được phê duyệt và trạng thái kiểm chứng |

Một nhãn được giữ nguyên trong file **không thay thế** hợp đồng, phân quyền, điều kiện xử lý hoặc nghĩa vụ theo luật áp dụng. Ngược lại, nếu vì tương thích kỹ thuật mà nhãn không thể đi cùng, phải có cơ chế kiểm soát thay thế và bằng chứng.

### 8.3. Nhãn tự thân có thể là thông tin nhạy cảm

Không đặt tên file như `fraud-investigation-VIP-customer-RESTRICTED.csv` nếu tên ấy có nguy cơ tiết lộ thông tin trong email, folder chung hoặc log truy cập. Có thể dùng mã tài sản trung tính và giữ chi tiết phân loại trong registry được kiểm soát.

Đặc biệt, **lý do nhãn** có thể tiết lộ nhóm dữ liệu riêng tư; hiển thị mô tả xử lý ngắn gọn cho bên cần biết, tránh cung cấp chi tiết nội bộ vượt nhu cầu.

## 9. Nhãn ở log, backup, dữ liệu test và các bản sao

Những nơi này thường không có giao diện hiển thị nhãn như ứng dụng nghiệp vụ, nhưng **vẫn phải được phân loại và bảo vệ**.

### 9.1. Log và trace

Một bản log có thể mang `request_id`, user ID, IP, đường dẫn hay payload. Nhãn của bảng nguồn không tự bảo đảm log sẽ nhận nhãn giống nguồn. Nên:

- Thiết kế schema log **không chứa dữ liệu thừa**, tránh raw request và secret.
- Gắn mức bảo vệ cho **stream/index** theo dữ liệu có thể xuất hiện; bảo vệ tính toàn vẹn của audit log khi cần.
- Hiển thị nhãn hoặc dấu hiệu bảo vệ ở console truy vấn cho người cần biết.
- Kiểm soát export, redaction, retention và quyền trên log đã được lưu.
- Khi log đã chứa dữ liệu nhạy cảm bất ngờ, **khắc phục nơi phát sinh** và rà soát bản sao lịch sử.

Nhãn `INFO`/`ERROR` là **mức kỹ thuật của sự kiện**, không phải nhãn phân loại dữ liệu.

### 9.2. Cache, queue và data pipeline

Nếu một event chứa thông tin liên hệ nhưng header phân loại bị bỏ khi gửi vào DLQ, consumer có thể xử lý sai. Cần kiểm tra mapping và chính sách ở từng hop. Khi nhãn thiếu, không mặc định xử lý như dữ liệu công khai.

Những metadata như `classification`, `purpose_id` hay `source_asset_id` trong header có thể hỗ trợ kiểm soát, nhưng vẫn cần **bảo vệ tính xác thực**, tránh tin dữ liệu tự khai từ bên không đáng tin.

### 9.3. Backup và snapshot

Backup có thể sao chép cả dữ liệu lẫn một phần metadata, hoặc mất nhãn theo công cụ/định dạng. Dù không có “badge” trong backup console, bộ dữ liệu khôi phục vẫn cần bảo vệ theo nội dung và quyền.

Một quy trình restore nên xác minh nhãn và policy trước khi dữ liệu được mở truy cập; đồng thời xử lý nguy cơ **khôi phục dữ liệu đã hết hạn hoặc đã xóa hợp lệ ở nguồn**. Không coi việc backup giữ nhãn là bằng chứng tự động thực thi xóa.

### 9.4. Staging và dữ liệu kiểm thử

Một bản copy database production sang staging có thể giữ nguyên nhãn trong schema nhưng quyền truy cập lại rộng hơn. Bản thân nhãn hiển thị **không loại bỏ rủi ro bản sao**. Nên ưu tiên synthetic data và chỉ dùng bản biến đổi/production theo ngoại lệ được phê duyệt, có kiểm tra khả năng nhận diện, quyền và thời hạn tồn tại.

Tương tự, một fixture đã bỏ tên nhưng vẫn giữ email hash hay mã tài khoản dài hạn có thể còn liên kết được với cá nhân. Không tự hạ nhãn chỉ dựa vào việc hiển thị đã che.

## 10. Quy tắc đối với nhãn bị mất, không nhất quán hoặc hết hiệu lực

Nhãn có thể bị mất hoặc sai trong nhiều bước: copy/paste, CSV export, ETL, API serialization, chuyển PDF, nén, tổng hợp, clone database và restore.

### 10.1. Trạng thái nên phân biệt rõ

| Trạng thái minh họa | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| `UNLABELED` | Chưa được gắn nhãn | Chuyển đánh giá; không tự coi là public |
| `DISCOVERED` | Công cụ phát hiện khả năng nhạy cảm | Đánh dấu cần xác minh, áp bảo vệ thận trọng ở luồng rủi ro cao |
| `OWNER_REVIEWED` | Owner đã rà soát metadata | Có thể còn thiếu kiểm chứng cấu hình thực tế |
| `VERIFIED` | Nhãn đã được xác minh trong phạm vi được mô tả | Sử dụng theo chính sách, theo dõi trigger đánh giá lại |
| `STALE` | Nhãn có thể không còn phản ánh dữ liệu/phiên bản | Hạn chế thao tác rủi ro cao và yêu cầu cập nhật |
| `CONFLICT` | Hai nguồn hoặc hai policy đưa ra nhãn không tương thích | Không lấy nhãn thấp hơn mặc định; chuyển đầu mối quản trị xử lý |

Các trạng thái là ví dụ cho metadata workflow, không phải chuẩn bắt buộc. Việc có trạng thái `VERIFIED` cần kèm **ngày, phiên bản, phạm vi và bằng chứng** để biết xác minh đã bao phủ những gì.

### 10.2. Một chuỗi chuyển đổi cần có điểm kiểm tra

```mermaid
flowchart LR
    A[(Nguồn dữ liệu có nhãn)] --> T[ETL / Transform]
    T --> V{Nhãn còn hợp lệ?}
    V -->|Có| O[(Dataset đích + metadata)]
    V -->|Thiếu hoặc xung đột| R[Giới hạn thao tác và đánh giá lại]
    R --> C[Owner / Steward xác minh]
    C --> O
    O --> E{Export được phép?}
    E -->|Đúng quyền, mục đích| X[Export có kiểm soát]
    E -->|Không| B[Từ chối / yêu cầu phê duyệt]
```

Cần xác định những chuyển đổi **có thể thực sự làm thay đổi mức nhạy cảm**, chẳng hạn giảm độ chi tiết, tổng hợp, tách nhận dạng, kết hợp nhiều bảng hoặc đưa dữ liệu tới người nhận khác. Không tự suy rằng nhãn luôn giữ nguyên hoặc luôn giảm sau biến đổi.

### 10.3. Hạ nhãn và gỡ nhãn cần người chịu trách nhiệm

Một tác vụ tự động không nên được phép đổi `RESTRICTED` thành `PUBLIC` chỉ vì trường đầu vào biến mất khỏi payload. Dataset kết hợp vẫn có thể tiết lộ thông tin hoặc cho phép suy luận.

Để hạ/gỡ nhãn, nên ghi:

- Dữ liệu và phiên bản nào được xem xét.
- Sự thay đổi nội dung hoặc mục đích dẫn tới đề xuất.
- Kết quả đánh giá khả năng nhận diện, kết hợp và hậu quả.
- Người có thẩm quyền phê duyệt và ngày hiệu lực.
- Các bản sao/đích cần cập nhật, yêu cầu truy cập và bằng chứng xác minh.

Một UI cho phép người dùng tự chỉnh badge mà không có kiểm soát phía server có thể tạo sai lệch về trách nhiệm và cơ chế chia sẻ.

## 11. Thiết kế metadata cho label visibility

Label visibility có thể được quản trị bằng cách tách metadata của **nhãn**, **phạm vi áp dụng** và **quy tắc hiển thị theo vai trò**.

### 11.1. YAML minh họa

```yaml
asset_id: orders.shipping_details
asset_type: dataset
classification:
  label: RESTRICTED
  policy_version: data-classification-v1
  scope: dataset
  source: owner_review
  state: VERIFIED
  verified_at: "2026-11-30"
business_owner: logistics-operations
technical_owner: order-platform
purpose_ids:
  - P-SHIPMENT-FULFILLMENT

visibility:
  business_users:
    show_level: true
    show_handling_guidance: true
    show_internal_rationale: false
  governance:
    show_level: true
    show_policy_reference: true
    show_review_history: true
  external_recipients:
    show_internal_level: false
    show_approved_handling_rules: true

propagation:
  on_export: require_label_mapping
  on_transform: review_sensitive_combination
  on_missing_label: block_high_risk_export

access_policy_reference: orders-field-access-policy
retention_reference: shipping-retention-policy
deletion_reference: shipping-data-lifecycle
verification_state: design_example
```

Đây là **metadata minh họa**, không phải chính sách đang được hệ thống tự động thực thi. Các trường `visibility` và `propagation` chỉ có hiệu lực khi được kết nối với code, công cụ catalog và control thực tế. `RESTRICTED` là nhãn của chính sách mẫu, không hàm ý một quy tắc pháp lý phổ quát.

### 11.2. Không tạo bản sao nhạy cảm trong metadata

Registry có thể ghi `data_category: contact_information`, `field: recipient_phone` mà **không lưu số điện thoại thật**. Phần `rationale` nên đủ để giải thích quyết định, không nên đưa nguyên thông tin của người dùng vào mô tả.

Nếu metadata nêu tên khách hàng, tình trạng cá nhân hoặc điều tra nội bộ, bản thân registry có thể trở thành một kho nhạy cảm, cần phân quyền và retention riêng. **Mục tiêu của label visibility là giải thích cách xử lý, không phải tiết lộ thêm dữ liệu.**

## 12. Kiểm chứng label visibility bằng các trường hợp thực tế

Một bộ test nên trả lời **nhãn có tới đúng người/điểm, có đúng nội dung và có gây rò thông tin không**.

| Kiểm tra | Tình huống | Kết quả mong đợi |
|---|---|---|
| **UI hiển thị đúng vai trò** | Nhân viên hỗ trợ xem trường liên hệ | Thấy cảnh báo xử lý phù hợp, dữ liệu được masking theo quyền |
| **Metadata permission** | Người không có quyền hỏi nhãn của asset ngoài phạm vi | Không nhận chi tiết metadata nhạy cảm hoặc bị lộ tồn tại asset |
| **Catalog và UI nhất quán** | Nhãn của bảng vừa được phê duyệt thay đổi | UI và luồng liên quan dùng phiên bản/chính sách đúng, tránh cache cũ |
| **Field-to-file export** | Xuất một bảng có trường `RESTRICTED` sang CSV | Kiểm tra quyền, field, nơi nhận và có cơ chế mang/ghi nhận nhãn |
| **API bypass** | Gọi export endpoint trực tiếp, bỏ qua dialog | Server vẫn áp policy; UI banner không phải điều kiện duy nhất |
| **ETL transform** | Join bảng chứa dữ liệu cá nhân với lịch sử mua | Dataset đích được đánh giá lại, không nhận nhãn thấp hơn mặc định |
| **Missing metadata** | Header nhãn bị thiếu ở event/DLQ | Không tự cho phép chia sẻ ngoài quy trình; có alert/fallback |
| **Third-party transfer** | File gửi cho đối tác có taxonomy khác | Mapping yêu cầu xử lý đã phê duyệt; không tự gửi taxonomy nội bộ |
| **Log/backup** | Truy vấn một bản sao hoặc khôi phục snapshot | Mức bảo vệ vẫn phù hợp nội dung và quyền, kể cả khi badge không còn |
| **Accessibility** | Giao diện chỉ dùng màu để báo nhãn | Có chữ hoặc dấu hiệu phi màu để hiểu được mức và hướng xử lý |
| **Label change audit** | Người không có quyền cố hạ nhãn | Bị từ chối và ghi audit metadata tối thiểu |
| **Privacy metadata** | Tooltip có lý do phân loại nhạy cảm | Chỉ người có quyền thấy chi tiết; nhóm khác thấy hướng dẫn trung tính |

Cần kiểm thử theo **phiên bản, môi trường, vai trò và nhánh thao tác**. Test thành công ở trang web không chứng minh API, ứng dụng di động, công cụ BI và bản xuất đã áp dụng đúng.

### 12.1. Quy trình rà soát sau thay đổi

Nên kích hoạt review khi có một trong các thay đổi:

- Thêm trường dữ liệu cá nhân/nhạy cảm.
- Thay đổi taxonomy hoặc quy tắc gán nhãn.
- Tạo dashboard/export mới, API, consumer event hoặc kho lưu mới.
- Kết hợp tập dữ liệu hoặc chuyển từ raw sang aggregate.
- Thay đổi quyền đọc/sửa nhãn, nơi lưu hoặc bên thứ ba.
- Thêm cơ chế log, sao lưu, restore hoặc chuyển production data sang test.
- Điều chỉnh mục đích xử lý, retention hoặc đường xóa.

Nếu không có công cụ tự động lan truyền nhãn, cần **ghi rõ kiểm tra thủ công** tại những điểm có rủi ro cao. Không tự nhận rằng nhãn đã đi theo dữ liệu chỉ vì hệ thống nguồn có hỗ trợ labeling.

## 13. Ví dụ xuyên suốt: thông tin giao hàng và bản xuất CSV

Một hệ thống bán hàng có dataset `shipping_details` gồm `shipment_id`, `recipient_name`, `recipient_phone`, `delivery_address` và `shipment_status`. Nhóm hỗ trợ cần xem đơn, nhóm logistics cần gửi thông tin tối thiểu cho đối tác vận chuyển, BI cần thống kê số đơn theo vùng.

### 13.1. Phân loại và hiển thị theo công việc

| Đối tượng | Dữ liệu thực sự cần | Nhãn/hướng dẫn hiển thị |
|---|---|---|
| Nhân viên hỗ trợ | Trạng thái đơn, liên hệ đã masking; xem đầy đủ khi có điều kiện | Badge “Thông tin liên hệ hạn chế” và hướng dẫn yêu cầu quyền |
| Nhân viên logistics | Thông tin giao hàng của đơn được phân công | Nhãn nội bộ cùng hướng dẫn chỉ chia sẻ cho đối tác được phê duyệt |
| Đối tác vận chuyển | Bộ trường cần để giao đơn đang xử lý | Yêu cầu xử lý theo thỏa thuận; không nhất thiết tên mức nhãn nội bộ |
| BI analyst | Tổng số đơn theo tuần/vùng phù hợp | Nhãn của dataset tổng hợp đã được đánh giá, không mặc nhiên nhãn raw |
| Data steward | Metadata, owner, mục đích, phiên bản và trạng thái | Nhãn cùng bằng chứng phân loại; không mặc định xem raw data |
| SRE | Mã tham chiếu, log kỹ thuật và trạng thái job | Yêu cầu bảo vệ log; không có quyền đọc mọi địa chỉ chỉ vì vận hành |

### 13.2. Luồng xuất và nơi dễ mất nhãn

```mermaid
flowchart LR
    D[(Shipping Dataset)] --> C[Catalog & Policy]
    D --> A[Shipping API]
    A --> U[Support UI]
    A --> X[Export Service]
    C -->|Nhãn đáng tin| X
    X -->|CSV được kiểm soát| S[(Object Storage)]
    S --> P[Đối tác giao hàng]
    S --> B[(Backup)]
    X --> L[(Audit metadata)]
    D --> G[Aggregation Job]
    G --> R[(Báo cáo tổng hợp)]
```

Những câu hỏi phải trả lời:

- Nhãn ở `shipping_details` có đi tới export service theo ID đáng tin không?
- Dịch vụ có kiểm tra trường và đơn được phép xuất, hay chỉ thêm watermark?
- File CSV được tải bằng công cụ thông thường có còn metadata không? Nếu không, ở đâu lưu mapping file–nhãn–retention?
- Kho object, link tải, log export và backup có áp quyền tương ứng không?
- Khi đối tác nhận file, ai chịu trách nhiệm điều kiện chia sẻ, thời hạn và xử lý xóa?
- Báo cáo tổng hợp đã được đánh giá lại khả năng nhận diện chưa?

### 13.3. Một lỗi thiết kế cụ thể

**Lỗi:** màn hình export hiện nhãn `RESTRICTED`, nhưng API backend vẫn cho người dùng có quyền xem dashboard gọi `/export/all-orders` và tải cả tên, điện thoại, địa chỉ. Khi mở file CSV trong công cụ ngoài, dấu nhãn biến mất.

**Vấn đề:** Có **nhận biết nhãn ở UI** nhưng không có enforcement đúng tại server và không quản lý nhãn của bản sao.

**Khắc phục đề xuất:** kiểm tra danh tính, role, mục đích và phạm vi đơn ở server; chỉ xuất field cần thiết; gắn `export_id` để quản lý metadata/nơi lưu; cấp link tải có giới hạn phù hợp; áp lifecycle; kiểm tra quyền và mục đích của bên nhận; bổ sung test bypass UI.

### 13.4. Bằng chứng cần thu thập

Một hồ sơ xác minh tốt có thể gồm field mapping, decision record của data owner, contract test API, kiểm tra ACL, log metadata export, retention report và phiên bản chính sách. Không cần đưa file CSV chứa dữ liệu khách thật vào ticket để chứng minh.

## 14. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| “Có badge là đã bảo vệ dữ liệu.” | API/export vẫn có thể mở quá quyền | Tách hiển thị nhãn khỏi authorization và policy enforcement |
| “Ẩn nhãn khỏi người dùng là không cần phân loại.” | Dữ liệu vẫn có mức rủi ro và vòng đời | Gắn nhãn ở registry/asset, hiển thị theo vai trò |
| “Mọi người đều phải thấy toàn bộ lý do nhạy cảm.” | Metadata tiết lộ thông tin riêng tư hoặc nội bộ | Cung cấp hướng dẫn tối thiểu, phân quyền lý do chi tiết |
| “Một file có watermark thì nhãn sẽ theo mọi bản sao.” | Copy/paste, screenshot và chuyển định dạng làm mất dấu | Kết hợp metadata, registry, kiểm soát xuất và quyền |
| “Mọi công cụ hiểu cùng một taxonomy.” | Nhãn không được map hoặc bị bỏ ở đối tác | Quản lý mapping yêu cầu xử lý theo bên nhận |
| “Field đã masking nên có thể hạ nhãn ngay.” | Bản gốc, ID liên kết hoặc bản sao vẫn tồn tại | Đánh giá toàn bộ tập và khả năng tái nhận diện |
| “Header nhãn do client gửi là đáng tin.” | Client có thể tự đổi `RESTRICTED` thành `PUBLIC` | Xác thực nguồn nhãn, phê duyệt thay đổi tại server |
| “Nhãn thiếu tức là PUBLIC.” | Dữ liệu chưa phân loại được chia sẻ rộng | Fallback thận trọng, review khi thiếu/xung đột |
| “Label trên database tự đi theo CSV/backup.” | Tool chuyển đổi có thể loại bỏ metadata | Kiểm tra propagation và thiết kế mapping ở đích |
| “Nhãn của nguồn luôn bằng nhãn của aggregate.” | Bản tổng hợp hoặc tập join có rủi ro khác | Phân loại lại sau biến đổi theo ngữ cảnh |
| “Màu đỏ/xanh là đủ.” | Kém khả năng truy cập, dễ hiểu sai | Dùng chữ, biểu tượng và hướng dẫn thống nhất |
| “Nhãn tự động quyết định retention và xóa.” | Retention còn tùy mục đích, nghĩa vụ và bản sao | Gắn nhãn với policy riêng và thực thi lifecycle có xác minh |

## 15. Bài thực hành: thiết kế Label visibility cho hệ thống báo cáo

**Tình huống:** Nền tảng bán hàng có dữ liệu đặt hàng và giao hàng. Data catalog gắn nhãn `RESTRICTED` cho bảng thông tin người nhận. Một dashboard chỉ cần tổng hợp đơn theo tuần; một màn hình hỗ trợ cần xem số liên hệ đã masking; đội logistics xuất CSV cho đối tác. Một công cụ BI khác, object storage và backup không tự hiểu nhãn của catalog.

### 15.1. Yêu cầu

1. Nêu **đối tượng phải được gắn nhãn**: trường liên hệ, bảng, tập kết hợp, báo cáo tổng hợp, CSV, object storage và bản backup.
2. Lập ma trận **vai trò → nhãn/hướng dẫn được thấy → quyền xem dữ liệu → quyền export/sửa nhãn**.
3. Thiết kế thông điệp hiển thị nhãn ở Support UI và trước khi xuất CSV, có chữ và hướng dẫn cụ thể, không chỉ dùng màu.
4. Xác định metadata cần truyền tới export service và dữ liệu **không nên gửi cho bên ngoài** như lý do phân loại nội bộ chi tiết.
5. Mô tả cách xử lý khi CSV mất nhãn sau khi tải hoặc khi object storage không hỗ trợ metadata kỳ vọng.
6. Viết quy tắc fallback khi catalog không trả nhãn hoặc nhãn chưa được owner xác minh.
7. Phân tích việc dashboard chỉ có aggregate có thể dùng nhãn khác raw data hay không; cần bằng chứng gì?
8. Đưa ra tối thiểu **sáu bài kiểm tra** để xác minh UI, API, export, metadata, quyền, backup và nơi nhận.

### 15.2. Gợi ý lời giải

**Ma trận rút gọn:**

| Vai trò | Nhãn nhìn thấy | Quyền dữ liệu | Hành động đặc biệt |
|---|---|---|---|
| Support | Hướng dẫn “Thông tin liên hệ hạn chế” | Masking mặc định, chi tiết khi có quyền và nhu cầu | Không được export hàng loạt chỉ vì có quyền xem một đơn |
| Logistics | Nhãn/mức xử lý nội bộ của dữ liệu giao hàng | Đơn trong phạm vi phụ trách | Export chỉ bộ trường cần thiết cho đối tác hợp lệ |
| BI Analyst | Nhãn của dataset báo cáo được đánh giá | Aggregate; không mặc định xem raw thông tin người nhận | Drill-down cần quyền riêng |
| Data Steward | Nhãn, owner, policy và trạng thái xác minh | Metadata; raw data theo quyền độc lập | Đề xuất thay đổi nhãn qua review |
| External Partner | Hướng dẫn xử lý theo thỏa thuận | Chỉ payload đã được phê duyệt | Không nhận taxonomy, lý do nội bộ dư |

**Ví dụ thông điệp UI:** “Thông tin giao hàng – Hạn chế chia sẻ. Chỉ xem và chuyển cho bên vận chuyển được phê duyệt khi phục vụ đơn trong phạm vi phụ trách.” Điều kiện được phép phải được thực thi ở server; thông điệp không tạo quyền mới.

**Kiểm tra quan trọng:** request export trực tiếp khi không có quyền phải bị từ chối dù UI có badge; CSV đã xuất phải có metadata hoặc mapping được quản trị; object và bản sao phải có ACL/retention; label bị mất phải xử lý theo fallback thận trọng; lý do phân loại nội bộ không được lộ cho bên nhận không cần biết.

### 15.3. Tiêu chí tự chấm

Bài làm đạt khi phân biệt được **nhãn cần hiển thị** với **quyền đọc dữ liệu**, mô tả rõ **người nhận, vị trí, nội dung, nguồn đáng tin, trường hợp mất nhãn và bản sao**; có kế hoạch kiểm thử cho cả UI, API lẫn hệ thống downstream. Không tự xem badge, watermark hoặc một trường metadata là bằng chứng đã tuân thủ đầy đủ.

## 16. Checklist triển khai Label visibility

- [ ] Có taxonomy và định nghĩa nhãn theo chính sách đã phê duyệt.
- [ ] Xác định nhãn ở cấp field/record/dataset/file/flow theo nhu cầu quản trị.
- [ ] Xác định rõ ai cần thấy tên mức, hướng dẫn xử lý và lý do chi tiết.
- [ ] Phân quyền `read_label`, `read_data`, `edit_label`, `export_data` khi thiết kế hỗ trợ.
- [ ] UI thể hiện nhãn bằng chữ/ký hiệu dễ hiểu, không chỉ màu sắc.
- [ ] Badge, watermark và metadata không bị nhầm với cơ chế authorization.
- [ ] API hoặc policy engine dùng nhãn từ nguồn đáng tin, không tin client tự khai.
- [ ] Có xử lý nhãn thiếu, lỗi thời hoặc xung đột; không tự coi là `PUBLIC`.
- [ ] Export, chuyển định dạng và chia sẻ có kiểm tra field, mục đích, người nhận và nhãn.
- [ ] Tập join, aggregate và bản sao được đánh giá lại mức phù hợp.
- [ ] Data catalog và data map chỉ ra những nơi nhãn cần được truyền hoặc ánh xạ.
- [ ] Log, queue, cache, backup, staging và bên thứ ba có yêu cầu bảo vệ dù không hiển thị badge.
- [ ] Đã kiểm tra việc nhãn/metadata tự làm lộ nội dung nhạy cảm hoặc cấu trúc nội bộ.
- [ ] Có owner, trạng thái xác minh, phiên bản chính sách và lịch sử thay đổi nhãn.
- [ ] Có kiểm thử UI, API bypass, export, metadata, truy cập trái quyền, restore và retention/xóa.

**Ghi nhớ:** **Label visibility là khả năng đưa thông tin phân loại đến đúng người và đúng điểm xử lý**, không phải chỉ thêm một biểu tượng lên giao diện. Nhãn chỉ phát huy giá trị khi nó **chính xác, đáng tin, hiển thị phù hợp quyền, được duy trì qua những bản sao và được kết nối với các biện pháp thực thi** như tối thiểu hóa, giới hạn chia sẻ, masking, kiểm soát truy cập, retention và xóa dữ liệu trong toàn bộ vòng đời.
