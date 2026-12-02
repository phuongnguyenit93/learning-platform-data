# Health data: Phân loại và tối thiểu hóa dữ liệu sức khỏe

> **Chương:** Nhóm dữ liệu  
> **Phạm vi:** Nhận diện dữ liệu sức khỏe, đánh giá mức nhạy cảm và xác định mục đích xử lý; triển khai giới hạn thu thập, phân quyền, masking, lưu giữ và xóa, đồng thời bảo vệ API, log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **health data** (dữ liệu sức khỏe) ở góc độ thiết kế bảo vệ dữ liệu, bao gồm thông tin trực tiếp, thông tin suy luận và dữ liệu liên kết.
2. Phân biệt **loại dữ liệu sức khỏe** với **mức phân loại nhạy cảm**, **khả năng định danh**, **căn cứ xử lý** và **mục đích xử lý**; tránh gắn nhãn theo tên trường một cách máy móc.
3. Lập inventory các nguồn dữ liệu sức khỏe như hồ sơ chăm sóc, kết quả đo, nhật ký thiết bị, lịch hẹn, API, log, event, analytics, backup và môi trường thử nghiệm.
4. Ánh xạ từng mục đích sang tập trường, độ chi tiết, người nhận và thời gian sống **đủ nhưng không thừa**.
5. Đánh giá nguy cơ từ lộ thông tin, dữ liệu sai, thiếu tính sẵn sàng và khả năng tái định danh; đề xuất kiểm soát phù hợp theo từng chặng.
6. Thiết kế sơ bộ hợp đồng API, field-level/record-level authorization, masking, chính sách retention và cơ chế kiểm thử cho dữ liệu sức khỏe.
7. Giải thích giới hạn của pseudonymization, tokenization, tổng hợp và dữ liệu giả; biết khi nào cần owner hoặc bộ phận chuyên trách xem xét.

## 1. Health data là gì?

**Health data** là dữ liệu có liên quan đến tình trạng sức khỏe thể chất hoặc tinh thần, việc chăm sóc, khám, điều trị, theo dõi hoặc kết quả liên quan tới sức khỏe của một người, tùy cách dữ liệu được tạo, kết hợp và sử dụng. Trong phân loại và tối thiểu hóa dữ liệu, điều quan trọng không phải chỉ là một trường có tên `diagnosis` hay `medical_record`, mà còn là **dữ liệu đó tiết lộ hoặc cho phép suy luận điều gì về một cá nhân**.

Ví dụ:

- Kết quả xét nghiệm gắn với người bệnh rõ ràng là thông tin liên quan đến sức khỏe.
- Một bản ghi `appointment_date` tại cơ sở chuyên khoa có thể tiết lộ ngữ cảnh sức khỏe khi kết hợp với danh tính, loại dịch vụ hoặc nơi khám.
- Nhịp tim, giấc ngủ và mức vận động từ thiết bị đeo có thể là dữ liệu sức khỏe trong một hoạt động theo dõi sức khỏe; một số phép đo tương tự trong mục đích khác cần được đánh giá theo nội dung và ngữ cảnh.
- Một điểm rủi ro hoặc kết quả suy luận từ mô hình có thể tiết lộ tình trạng sức khỏe dù hệ thống không lưu chẩn đoán gốc.

**Không đồng nhất mọi dữ liệu trong một bệnh viện với dữ liệu sức khỏe**: mã lỗi dịch vụ, thông số tải CPU hoặc một hóa đơn mua thiết bị thông thường có thể không trực tiếp mô tả tình trạng sức khỏe. Tuy nhiên, metadata như thời gian, địa điểm, mã dịch vụ, tên khoa hoặc mã hồ sơ có thể trở nên nhạy cảm khi liên kết với một cá nhân.

### 1.1. Vì sao đây là nhóm dữ liệu cần quan tâm đặc biệt?

Nếu dữ liệu sức khỏe bị dùng sai hoặc tiết lộ ngoài mục đích, người có dữ liệu có thể gặp tác động về quyền riêng tư, sự kỳ thị, phân biệt đối xử, tổn hại tâm lý hoặc an toàn. Nếu dữ liệu bị sửa sai hoặc không sẵn sàng khi cần, hệ thống có thể đưa ra quyết định chăm sóc hoặc hỗ trợ không phù hợp. Do đó, cùng với **confidentiality (bí mật)**, cần xem xét cả **integrity (toàn vẹn)** và **availability (sẵn sàng)**.

Một nhãn `health_data` chỉ giúp nhận diện nội dung; **nhãn không tự ngăn truy cập, không tự bảo đảm dữ liệu đúng và không tự xác định thời hạn lưu**. Muốn kiểm soát hiệu quả phải liên kết nhãn với mục đích, quyền, ranh giới chia sẻ, hệ thống thực thi và quy trình kiểm chứng.

## 2. Các nhóm health data điển hình

Bảng sau dùng taxonomy minh họa. Tổ chức phải điều chỉnh theo loại hình dịch vụ, quy định áp dụng và dữ liệu thực tế.

| Nhóm | Ví dụ | Điểm cần chú ý khi phân loại |
| --- | --- | --- |
| **Tình trạng và bệnh sử** | Bệnh sử, tình trạng được ghi nhận, triệu chứng, dị ứng | Độ nhạy cảm cao khi gắn danh tính; cần kiểm soát toàn vẹn |
| **Chẩn đoán và nhận định chuyên môn** | Kết luận chuyên môn, ghi chú khám, đánh giá sức khỏe | Có thể chứa văn bản tự do và thông tin bên thứ ba |
| **Xét nghiệm và kết quả đo** | Kết quả xét nghiệm, huyết áp, nhịp tim, dấu hiệu sinh tồn | Phải giữ ngữ cảnh đo, đơn vị, thời điểm, nguồn |
| **Điều trị và can thiệp** | Kế hoạch điều trị, đơn thuốc, lần thực hiện thủ thuật | Rủi ro nếu sửa sai hoặc thiếu thông tin ở tác vụ phù hợp |
| **Sức khỏe tinh thần** | Hồ sơ tham vấn, ghi chú tâm lý, trạng thái hỗ trợ | Mức tác động riêng tư cao; giới hạn người nhận cụ thể |
| **Dữ liệu di truyền/sinh học** | Kết quả phân tích di truyền, mẫu/chỉ số có liên quan | Có thể tiết lộ thông tin về người thân, khó khắc phục khi lộ |
| **Dữ liệu sinh trắc học** | Đặc trưng sinh học được xử lý để nhận dạng hoặc liên quan sức khỏe | Phân biệt việc dùng để nhận dạng và suy luận tình trạng sức khỏe |
| **Dữ liệu thiết bị/ứng dụng** | Nhật ký thiết bị đo, nhịp tim, hoạt động, giấc ngủ | Có thể tăng độ nhạy cảm qua chuỗi thời gian và suy luận |
| **Sử dụng dịch vụ chăm sóc** | Lịch hẹn, tên chuyên khoa, lần khám, lượt tư vấn | Metadata có thể tiết lộ loại chăm sóc nhận được |
| **Tài chính liên quan chăm sóc** | Chi tiết yêu cầu bồi hoàn, mã dịch vụ, khoản thanh toán | Kết hợp tài chính và loại dịch vụ có thể tiết lộ sức khỏe |
| **Kết quả suy luận/dự báo** | Cờ nguy cơ, điểm mô hình, nhóm chăm sóc | Không tự giảm nhạy cảm chỉ vì dữ liệu do thuật toán tạo |
| **Giao tiếp và tài liệu tải lên** | Chat hỗ trợ sức khỏe, thư giới thiệu, hình ảnh/chứng từ | Dữ liệu phi cấu trúc có thể chứa nhiều trường nhạy cảm ngoài dự kiến |

Một trường có thể thuộc nhiều nhóm, ví dụ bản ghi xét nghiệm có **thời điểm**, **kết quả**, **danh tính**, **cơ sở thực hiện** và **người đọc**. Nhãn ở cấp bảng giúp định hướng nhưng thường chưa đủ cho kiểm soát theo field hoặc theo người nhận.

## 3. Dữ liệu sức khỏe trực tiếp, dẫn xuất và suy luận

Phân loại chỉ dựa vào trường được nhập trực tiếp sẽ bỏ sót dữ liệu tạo ra trong quá trình phân tích.

### 3.1. Trực tiếp

Là thông tin được người dùng, nhân viên được phép hoặc thiết bị cung cấp và có nội dung liên quan đến sức khỏe: kết quả đo, ghi chú triệu chứng, dữ liệu toa thuốc, hồ sơ chăm sóc.

### 3.2. Dẫn xuất

Là dữ liệu được biến đổi từ nguồn ban đầu, chẳng hạn tổng số lần theo dõi một chỉ số, mức thay đổi giữa hai kết quả đo hoặc trạng thái “cần đánh giá thêm”. **Dẫn xuất không tự đồng nghĩa với vô danh**: mã tham chiếu, liên kết bản ghi hoặc dữ liệu kết hợp vẫn có thể chỉ tới một người.

### 3.3. Suy luận

Là thông tin có thể được dự đoán hoặc suy ra từ hành vi, sử dụng dịch vụ, vị trí, truy vấn tìm kiếm, chuỗi vận động hoặc các biến đầu vào khác. Việc hệ thống không lưu `diagnosis` không bảo đảm đầu ra không tiết lộ điều gì liên quan đến sức khỏe.

```mermaid
flowchart LR
    A[Dữ liệu đầu vào: đo lường / lần khám / lịch hoạt động] --> B[Biến đổi, tổng hợp hoặc mô hình]
    B --> C[Kết quả dẫn xuất hoặc dự báo]
    A --> D[Danh tính / mã tham chiếu / liên kết khác]
    C --> E{Có thể liên kết tới cá nhân và tiết lộ sức khỏe?}
    D --> E
    E -->|Có hoặc chưa rõ| F[Đánh giá nhãn, mục đích, quyền và rủi ro]
    E -->|Rủi ro đã được đánh giá thấp| G[Áp dụng kiểm soát tương xứng]
```

Không nên tự động hạ nhãn sau khi hash, tokenize hoặc chuyển chẩn đoán thành một cờ `true/false`. Cờ vẫn có thể tiết lộ thông tin nhạy cảm nếu xuất hiện cạnh định danh, hoặc là một dấu hiệu sức khỏe quan trọng khi được dùng ra quyết định.

## 4. Phân biệt nhóm dữ liệu sức khỏe với các khái niệm pháp lý và bảo mật

| Thuật ngữ | Câu hỏi mà nó giải quyết | Lưu ý |
| --- | --- | --- |
| **Health data** | Dữ liệu nói gì về sức khỏe hoặc việc chăm sóc? | Phân loại theo nội dung và ngữ cảnh |
| **Personal data / dữ liệu cá nhân** | Có liên quan tới người được nhận diện hoặc có thể nhận diện không? | Mã giả hoặc khả năng liên kết gián tiếp vẫn phải được xem xét |
| **Special-category / sensitive data** | Khuôn khổ pháp lý áp dụng có đặt yêu cầu tăng cường không? | Tiêu chí và điều kiện phụ thuộc từng nơi và từng hệ thống |
| **Protected health information (PHI)** | Một khuôn khổ cụ thể có xem đây là thông tin y tế được bảo vệ không? | Không áp đặt thuật ngữ của một nước lên mọi hệ thống |
| **Classification level** | Tác động khi lộ, sửa hoặc dùng sai cao đến mức nào? | Có thể là Confidential/Restricted theo taxonomy nội bộ |
| **Processing purpose** | Dữ liệu được dùng để hoàn thành việc gì? | Cần xác định rõ, không suy ra từ loại dữ liệu |
| **Legal/policy basis** | Điều kiện nào cho phép hoặc yêu cầu xử lý? | Không tự có chỉ vì tổ chức là đơn vị chăm sóc |
| **Authorization** | Actor nào được đọc/sửa/chia sẻ bản ghi trong tình huống nào? | Role chung không thay thế quyền theo hồ sơ và mục đích |

Một số khuôn khổ pháp lý, ví dụ GDPR, coi dữ liệu sức khỏe của một cá nhân là loại dữ liệu được điều chỉnh đặc biệt và có các điều kiện xử lý riêng; trong bối cảnh Hoa Kỳ, khái niệm PHI thuộc phạm vi áp dụng của HIPAA. Các ví dụ chỉ giúp phân biệt **khái niệm**, không xác định tổ chức cụ thể đang chịu luật nào hoặc có đủ điều kiện xử lý nào.

Trong triển khai thực tế, phải xác minh **phạm vi lãnh thổ, vai trò pháp lý, loại hoạt động, quy định đang có hiệu lực và các ngoại lệ** với bộ phận chuyên trách. Không gắn nhãn `health` rồi suy ra mọi việc xử lý đều hợp pháp, cũng không giả định chỉ cần người dùng đồng ý là có thể dùng dữ liệu không giới hạn.

## 5. Đánh giá tác động của health data theo CIA

Một cách thiết kế tốt là đánh giá **bí mật, toàn vẹn và sẵn sàng** cùng lúc.

| Thuộc tính | Sự cố điển hình | Hệ quả cần cân nhắc | Biện pháp định hướng |
| --- | --- | --- | --- |
| **Confidentiality** | API trả kết quả khám cho tài khoản khác | Lộ tình trạng sức khỏe, xâm phạm riêng tư | Authorization theo bản ghi, output tối thiểu, chống xuất hàng loạt |
| **Integrity** | Kết quả đo bị sửa hoặc ghép nhầm người | Ra quyết định dựa trên thông tin sai | Xác minh nguồn, version, kiểm soát ghi, audit và kiểm tra tính nhất quán |
| **Availability** | Hệ thống không cho truy cập dữ liệu cần trong tác vụ phù hợp | Chậm xử lý hoặc thiếu ngữ cảnh quan trọng | Dự phòng, khôi phục, theo dõi lỗi và quy trình an toàn khi dữ liệu không có |
| **Purpose misuse** | Dữ liệu chăm sóc được chuyển sang quảng cáo không qua đánh giá | Dùng ngoài kỳ vọng và phạm vi được duyệt | Tách mục đích, hạn chế consumer, kiểm tra egress |
| **Linkage/re-identification** | Tập dữ liệu “đã bỏ tên” còn mã, ngày hiếm và đặc trưng đặc biệt | Có thể nối lại thông tin tới một cá nhân | Đánh giá rủi ro liên kết, giảm chi tiết, hạn chế phát hành |
| **Lifecycle drift** | CSV, log, backup, DLQ và test giữ dữ liệu quá nhu cầu | Tăng phạm vi phơi lộ và khó thực hiện xóa | Inventory bản sao, retention theo nơi lưu, kiểm chứng |

Đừng tự tạo quy tắc “tất cả health data là Restricted” trừ khi taxonomy tổ chức thực sự quy định như vậy. Mức nhãn phải dựa trên tác động, khả năng định danh, quy mô, đối tượng, ngữ cảnh, quy định và kết quả đánh giá được ghi nhận. Một trường có độ nhạy cảm cao có thể cần kiểm soát toàn vẹn và sẵn sàng mạnh **ngoài** biện pháp giữ bí mật.

## 6. Kiểm kê health data ở đâu?

Health data thường phân tán hơn một bảng `patients`. Inventory cần tìm cả **nguồn gốc, đường biến đổi và bản sao**.

| Nơi phát sinh/lưu | Ví dụ | Câu hỏi kiểm kê |
| --- | --- | --- |
| Hồ sơ chính | Bảng hồ sơ, kết quả khám, bản ghi đo | Trường nào là sức khỏe, ai sở hữu, quyền và retention? |
| API/portal | Endpoint tra cứu hồ sơ, tải kết quả | Trường nào trả về cho từng vai trò và trạng thái? |
| Hệ thống tích hợp | Message, API đối tác, trao đổi hồ sơ | Người nhận được phép lấy gì, có lưu bản sao không? |
| Thiết bị và ứng dụng | Telemetry, dữ liệu wearables, tệp thiết bị | Độ chính xác, tần suất, nguồn và thời gian sống? |
| Kênh giao tiếp | Chat, email, ticket, file đính kèm | Có nội dung sức khỏe chưa được gắn nhãn không? |
| Analytics/warehouse | Bảng phân tích, cohort, báo cáo | Có dòng cá nhân, chỉ số suy luận, nhóm nhỏ hoặc liên kết không? |
| Log/traces | Request body, exception, correlation ID | Có thu lại dữ liệu thô hay các mã liên kết nhạy cảm không? |
| Cache/event/DLQ | Kết quả truy vấn, payload retry | TTL, consumer, replay và bản sao phát sinh? |
| Backup/archive | Snapshot, object version, file export | Quyền, lịch giữ, phục hồi và quy trình xóa? |
| Dev/test/staging | Fixture, snapshot, crash dump, CI artifact | Có dữ liệu thật không, ai có quyền, khi nào dọn dẹp? |

### 6.1. Mẫu metadata inventory

```yaml
# Dữ liệu minh họa; không phải cấu hình bắt buộc.
asset_id: prod/health/observations/measurement_value
environment: production
data_category: health.measurement
potential_identifiability: linkable_to_person
classification:
  level: restricted
  state: requires_owner_confirmation
processing:
  purpose_id: APPROVED_HEALTH_MONITORING
  owner: health_service_data_owner
  allowed_recipients:
    - assigned_care_team
  required_field_contract: approved_measurement_projection
lifecycle:
  retention_rule_ref: reviewed_health_record_schedule
  copies_review_required: true
evidence:
  source: catalog_and_schema_review
  last_verified: pending
```

Đây là một bản ghi **chưa xác nhận đầy đủ**, nên `state` và `last_verified` phản ánh điều đó. Không điền số ngày lưu hoặc căn cứ pháp lý suy đoán. Inventory nên dùng định danh tài sản và metadata; không cần đính kèm tên, kết quả hoặc giấy tờ của người thật để mô tả loại dữ liệu.

### 6.2. Quét phát hiện cũng là xử lý dữ liệu

Một scanner có thể gợi ý nhãn nhờ schema, tên cột, mẫu định dạng và nội dung. Tuy nhiên, nội dung văn bản tự do, ảnh hoặc kết quả suy luận có thể gây bỏ sót. Công cụ quét phải được giới hạn quyền và lượng dữ liệu đọc, ưu tiên metadata, tránh gửi toàn bộ dữ liệu thật sang một dịch vụ quét bên ngoài nếu không cần. Dương tính giả và âm tính giả cần cơ chế owner rà soát thay vì tự coi kết quả máy là kết luận chắc chắn.

## 7. Xác định mục đích rõ trước khi chọn trường

Nhóm dữ liệu sức khỏe không cho biết **lý do sử dụng**. Hãy tách các mục đích ví dụ:

1. Hiển thị đúng lịch hẹn đã được đặt cho người có quyền.
2. Cung cấp thông tin đo/quan sát cần thiết cho nhân sự được giao nhiệm vụ chăm sóc.
3. Gửi thông báo về một lịch hẹn đã chọn.
4. Tổng hợp số lượt sử dụng dịch vụ theo thời gian để hoạch định năng lực.
5. Điều tra lỗi kỹ thuật hoặc kiểm tra truy cập trái phép.

Mỗi mục đích có bộ trường và người nhận khác nhau:

| Mục đích | Trường có thể đủ | Trường không nên mặc định có |
| --- | --- | --- |
| Nhắc lịch hẹn | Mã lịch, thời gian, kênh liên lạc đã chọn, thông tin cần cho thông báo | Kết quả xét nghiệm, chẩn đoán, toàn bộ bệnh sử |
| Xem lịch của chính mình | Thông tin lịch hẹn liên quan và trạng thái | Hồ sơ của người khác, dữ liệu chuyên môn ngoài chức năng |
| Xem quan sát được giao | Chỉ quan sát liên quan, đơn vị, thời điểm, nguồn và ngữ cảnh cần thiết | Toàn bộ hồ sơ từ mọi chuyên khoa nếu không phục vụ nhiệm vụ |
| Thống kê tải hệ thống | Số lượt theo kỳ, nhóm và mức tổng hợp an toàn | Dòng dữ liệu chi tiết có định danh |
| Chẩn đoán lỗi API | Request reference, mã lỗi, thời điểm, loại thao tác | Raw body, kết quả sức khỏe, token hoặc ghi chú chuyên môn |
| Kiểm thử phần mềm | Dữ liệu giả đủ kịch bản bình thường/ngoại lệ | Bản sao production gốc hoặc ảnh hồ sơ thật |

Phạm vi thực tế phải được người có chuyên môn nghiệp vụ xác nhận; một người dùng có thể cần thông tin chi tiết hơn trong một tác vụ hợp lệ, nhưng **điều đó không cấp quyền cho mọi hệ thống và mọi nhân viên**.

### 7.1. Tập dữ liệu đủ nhưng không thừa

Tối thiểu hóa không chỉ là cắt hết các trường nhạy cảm. Nếu một tác vụ cần giá trị đo cùng đơn vị, thời điểm và nguồn, chỉ truyền con số mà bỏ ngữ cảnh có thể dẫn tới hiểu sai. Tương tự, nếu một thông tin cảnh báo thực sự cần cho nhiệm vụ đang diễn ra, xóa ngay có thể gây hậu quả không mong muốn.

Nên kiểm tra: *Nếu bỏ trường này, chức năng còn thực hiện đúng, an toàn và trong phạm vi được duyệt không? Nếu thay bằng trạng thái, mã vùng, số đếm hoặc một phần thông tin thì có đủ không?*

## 8. Hạn chế thu thập tại ingress và lưu trữ

### 8.1. Lược đồ đầu vào riêng cho từng nghiệp vụ

API đặt lịch có thể không cần nhận toàn bộ hồ sơ sức khỏe:

```json
{
  "serviceRef": "SERVICE-DEMO-01",
  "preferredSlot": "2026-01-15T09:00:00Z",
  "notificationChannel": "IN_APP"
}
```

Dữ liệu trên là giả. Trong hệ thống thật, server phải xác định người dùng từ danh tính đã xác thực, kiểm tra quyền đặt lịch và trạng thái dịch vụ. Client tự gửi một trường `purpose=care` không chứng minh rằng mọi trường bổ sung đều cần thiết.

Điều kiện kiểm soát:

- Có schema/DTO allowlist theo chức năng và kiểm tra field thừa.
- Tránh yêu cầu bệnh sử, file chẩn đoán hoặc tài liệu định danh “để sau này có thể dùng”.
- Chỉ thu thông tin bổ sung tại bước và tình huống có nhu cầu được xác nhận.
- Giới hạn dung lượng upload, nội dung chấp nhận, thời gian lưu file tạm và thông tin trả về trong lỗi.
- Không đưa dữ liệu sức khỏe vào URL/query string, log validation hoặc thông báo lỗi công khai khi không cần.
- Tách dữ liệu nhập tự do khỏi metadata vận hành; không `log(request)` hoặc `toString()` nguyên entity.

### 8.2. Truy vấn và projection theo nhiệm vụ

Thay vì lấy mọi cột của hồ sơ, một truy vấn cho giao diện danh sách lịch có thể chỉ chọn trường cần:

```sql
-- Minh họa nguyên tắc projection; điều kiện quyền phải được
-- tích hợp từ nguồn đáng tin trong ứng dụng/cơ sở dữ liệu.
SELECT appointment_ref, scheduled_at, service_display_name, status
FROM appointments
WHERE patient_account_id = :authorized_patient_account_id
  AND scheduled_at >= :from_time
ORDER BY scheduled_at;
```

Biến `:authorized_patient_account_id` phải được lấy và kiểm tra từ phiên đã xác thực, **không** được tin nếu client tự đưa ID người khác. Với đội chăm sóc, còn cần kiểm tra nhân sự được giao, quan hệ với hồ sơ, trạng thái nhiệm vụ và chính sách của tổ chức. Projection giúp giảm dữ liệu đọc và truyền nhưng **không thay thế authorization**.

## 9. Phân quyền cho health data: role, bản ghi, mục đích

Một quyền như `DOCTOR`, `NURSE` hoặc `SUPPORT` không nên tự cấp khả năng xem toàn bộ kho thông tin sức khỏe. Đánh giá quyền cần kết hợp:

| Điều kiện | Câu hỏi |
| --- | --- |
| **Identity / authentication** | Người hoặc service gọi là ai? |
| **Role / duty** | Vai trò có được thực hiện loại hành động này không? |
| **Relationship** | Có quan hệ nhiệm vụ được phê duyệt với hồ sơ cụ thể không? |
| **Purpose** | Hành động thuộc mục đích đã được xem xét nào? |
| **Resource/field** | Được xem bản ghi, trường hoặc dạng dẫn xuất nào? |
| **Time and workflow state** | Quyền còn có hiệu lực trong ca/tác vụ này không? |
| **Recipient and egress** | Đang chuyển tới bên nào, có cần đúng trường đó không? |
| **Audit and review** | Có thể kiểm tra ai truy cập, tại sao và theo chính sách gì không? |

Ví dụ một nhân viên hỗ trợ kỹ thuật có thể cần mã lịch và trạng thái để xử lý lỗi hiển thị; không nhất thiết cần xem kết quả xét nghiệm. Một người thuộc đội chăm sóc được giao trường hợp hợp lệ có thể cần quan sát, nhưng không vì thế được xuất hàng loạt hồ sơ của mọi người.

### 9.1. Truy cập khẩn cấp (*break-glass*)

Trong một số hệ thống, có thể có nhu cầu truy cập đặc biệt để ứng phó tình huống khẩn cấp. Cơ chế này cần được thiết kế **trước sự kiện**, với xác thực mạnh, actor/thẩm quyền, lý do, phạm vi hồ sơ, thời gian hiệu lực, cảnh báo, nhật ký và rà soát sau truy cập.

**Không cho phép client tự gắn `emergency=true` để bỏ qua mọi kiểm tra quyền.** Điều kiện xử lý khẩn cấp phải dựa trên quy trình nghiệp vụ và khuôn khổ pháp lý áp dụng, không phải một nút kỹ thuật tự định nghĩa.

### 9.2. Masking và field-level output

Với trang quản lý lịch, có thể chỉ cần trạng thái `HAS_REPORT` hoặc `REVIEW_REQUIRED`; việc xem báo cáo gốc cần endpoint và điều kiện quyền khác. Masking trên giao diện không đủ nếu API vẫn trả nguyên bản kết quả trong response và browser có thể đọc chúng qua developer tools.

## 10. Trao đổi dữ liệu giữa API, service và hệ thống chăm sóc

Một hệ thống có thể dùng API riêng, chuẩn trao đổi như HL7 FHIR hoặc các hợp đồng khác. Chuẩn định dạng **giúp biểu diễn và trao đổi**, nhưng không tự xác nhận quyền, mục đích hay mức tối thiểu của payload. Trong FHIR, tài nguyên có thể biểu diễn người bệnh, lần hẹn, quan sát, tình trạng bệnh và nhiều thông tin khác; **việc có thể trả một resource đầy đủ không có nghĩa là người nhận cần mọi field của resource đó**.

Ví dụ API trả trạng thái có thể dùng một projection rất nhỏ:

```json
{
  "appointmentRef": "APT-DEMO-024",
  "status": "CONFIRMED",
  "scheduledAt": "2026-01-15T09:00:00Z"
}
```

Một API cho nhân viên được phép xem quan sát có thể cần mã quan sát, giá trị, đơn vị, thời điểm và thông tin nguồn phù hợp. Nếu hệ thống tạo FHIR `Observation`, phải kiểm soát **search parameters, scopes, compartment/resource ownership, bundle, include/revinclude, paging và audit** theo kiến trúc thực tế. Chỉ giới hạn mỗi URL endpoint mà không kiểm tra trường và resource liên quan có thể để lộ hồ sơ ngoài phạm vi.

### 10.1. Ranh giới và nơi nhận

```mermaid
flowchart TD
    U[Người dùng hoặc đội được giao] --> A[API xác thực + quyền theo hồ sơ]
    A --> S[Service theo mục đích]
    S --> DB[(Kho health data có phân loại)]
    S --> P[Projection đủ trường]
    P --> C[Consumer được phê duyệt]
    S --> L[Audit / log tối thiểu]
    DB --> B[Backup có vòng đời và quyền]
    S --> E[Event chỉ chứa dữ liệu cần]
    DB --> T[Test: dữ liệu tổng hợp]
```

Trước khi chia sẻ, kiểm tra bên nhận có cần dữ liệu gốc hay chỉ cần **trạng thái, mã tham chiếu hoặc kết quả tổng hợp**. Không mặc nhiên serialize nguyên hồ sơ vào event hoặc message chỉ vì producer sẵn có object đó.

### 10.2. Event và xử lý bất đồng bộ

Sự kiện hoàn tất cập nhật lịch có thể chỉ cần:

```json
{
  "eventType": "AppointmentStatusChanged",
  "appointmentRef": "APT-DEMO-024",
  "status": "CONFIRMED",
  "occurredAt": "2026-01-15T08:00:00Z"
}
```

Ngay cả `appointmentRef` vẫn có thể liên kết tới cá nhân. Cần bảo vệ broker, consumer, retry, DLQ, message headers, tracing baggage, thời hạn giữ và replay. Không thêm kết quả xét nghiệm hoặc ghi chú riêng tư vào event thông báo lịch nếu không có nhu cầu cụ thể.

## 11. Lưu trữ an toàn và tính toàn vẹn của hồ sơ

Health data có thể cần đồng thời **mã hóa phù hợp**, quản lý khóa, phân quyền chi tiết, kiểm soát ghi và khả năng phục hồi.

- **Mã hóa khi truyền và khi lưu:** bảo vệ đường truyền liên dịch vụ, dữ liệu trên đĩa, backup và nơi đẩy file; mã hóa không làm dữ liệu trở thành không cần kiểm soát sau khi giải mã.
- **Quản lý khóa và bí mật:** dùng giải pháp quản lý khóa/secret theo quyền, vòng đời và phân tách nhiệm vụ; tránh hard-code hoặc đưa secret vào log.
- **Kiểm soát ghi:** xác minh actor có quyền thêm/sửa từng loại bản ghi; sử dụng version hoặc cơ chế chống ghi đè để bảo vệ toàn vẹn.
- **Dấu vết thay đổi:** lưu ai thay đổi, khi nào, nguồn và phiên bản phù hợp. Chọn mức chi tiết audit đủ để truy vết nhưng không sao chép vô hạn nội dung nhạy cảm.
- **Ngữ cảnh chuyên môn:** các giá trị đo có thể cần đơn vị, mốc thời gian, độ tin cậy, nguồn, trạng thái và quy trình chỉnh sửa; xóa metadata quan trọng có thể làm hiểu sai giá trị.
- **Tính sẵn sàng:** backup và diễn tập khôi phục phù hợp mục tiêu vận hành, có phương án khi dữ liệu bị thiếu hoặc cũ.

Cần phân biệt **được phép đọc dữ liệu** với **được phép thay đổi dữ liệu**. Tình huống dữ liệu sức khỏe bị sửa hoặc ghép nhầm người có thể nghiêm trọng dù không có ai bên ngoài nhìn thấy dữ liệu.

## 12. Masking, tokenization và giảm khả năng nhận diện

| Biện pháp | Khi có ích | Điều không được suy ra |
| --- | --- | --- |
| **Redaction / bỏ trường** | Consumer không cần thông tin chi tiết | Không chứng minh dữ liệu đã biến mất khỏi DB hoặc log |
| **Display masking** | Người dùng chỉ cần nhận diện một phần mã/liên hệ | API có thể vẫn mang giá trị gốc nếu không lọc ở server |
| **Pseudonymization** | Tách định danh trực tiếp khỏi tập dùng cho một nhiệm vụ | Vẫn có thể liên kết ngược bằng khóa hoặc dữ liệu ngoài |
| **Tokenization** | Thay định danh bằng token và giới hạn quyền vào bảng ánh xạ | Token không mặc nhiên vô danh, mapping cũng phải được bảo vệ |
| **Hashing** | Đối sánh phù hợp với miền dữ liệu và thiết kế đã đánh giá | Hash giá trị có miền nhỏ có thể bị dò hoặc liên kết |
| **Aggregation** | Số lượt, phân bố, xu hướng không cần mức cá nhân | Nhóm nhỏ/đặc điểm hiếm có thể tiết lộ thông tin |
| **Synthetic data** | Test, demo và kiểm thử ca bệnh giả | Không bảo đảm không rò rỉ nếu mô hình sinh từ dữ liệu thật và sao chép mẫu hiếm |
| **Giảm độ chính xác** | Báo cáo chỉ cần tháng/nhóm tuổi/khu vực | Vẫn phải kiểm tra khả năng tái nhận diện từ tập kết hợp |

### 12.1. Ví dụ giảm chi tiết cho báo cáo

Báo cáo số lượt hẹn theo tháng có thể dùng:

```sql
SELECT service_category,
       DATE_TRUNC('month', scheduled_at) AS month_bucket,
       COUNT(*) AS appointment_count
FROM appointments
WHERE scheduled_at >= :from_time
  AND scheduled_at < :to_time
GROUP BY service_category, DATE_TRUNC('month', scheduled_at);
```

Cú pháp `DATE_TRUNC` thay đổi theo hệ cơ sở dữ liệu. Kết quả có thể vẫn mang rủi ro nếu nhóm quá nhỏ hoặc chuyên khoa hiếm, đặc biệt khi kết hợp với dữ liệu công khai. Đánh giá **ngưỡng nhóm, khả năng liên kết, cách phân quyền và mục đích phát hành** trước khi hạ nhãn hoặc công bố.

### 12.2. Một trường suy luận vẫn có thể nhạy cảm

Kết quả `requires_follow_up=true` có thể không chứa tên bệnh, nhưng nếu gắn `patientRef` thì vẫn tiết lộ trạng thái liên quan đến sức khỏe. Mức bảo vệ phải được đánh giá theo nội dung suy ra và ngữ cảnh sử dụng.

## 13. Log, trace, metrics và xử lý lỗi

Đây là một trong những nơi dễ tạo **bản sao health data ngoài mục đích**. Middleware hoặc APM có thể ghi request/response body, exception, header, URL hoặc thuộc tính trace.

Ví dụ một log ít dữ liệu hơn:

```json
{
  "event": "observation.lookup.denied",
  "resourceRef": "OBS-DEMO-024",
  "actorRole": "unassigned_support",
  "reasonCode": "NOT_AUTHORIZED",
  "correlationId": "CORR-DEMO-009"
}
```

Mã tham chiếu vẫn có thể liên kết tới người bệnh qua hệ thống nội bộ, nên audit log phải có quyền và retention phù hợp. Không đưa họ tên thật, ghi chú khám, kết quả xét nghiệm, token hay toàn bộ payload vào log chỉ để tìm sự cố.

| Đường rò rỉ | Rủi ro | Kiểm soát |
| --- | --- | --- |
| HTTP URL/query | Chứa mã hồ sơ nhạy cảm, từ khóa triệu chứng | Tránh thông tin sức khỏe trong URL khi có lựa chọn tốt hơn, giới hạn access log |
| Raw request logging | Chép nguyên form, file upload, kết quả | Logger có schema allowlist; không thu body mặc định |
| Exception/error tracking | Message phản chiếu giá trị đo hoặc ghi chú | Dùng mã lỗi, tham chiếu và metadata đủ chẩn đoán |
| Distributed tracing | Span/baggage chứa patient ID hoặc kết quả | Không đưa dữ liệu sức khỏe làm trace attribute |
| Metrics | Nhãn hiếm theo người/loại bệnh | Nhóm chỉ số phù hợp, không dùng định danh cá nhân làm label |
| DLQ/retry | Lưu nhiều lần payload chi tiết | Event tối giản, quyền và TTL, kiểm soát replay |
| Heap dump/crash report | Chứa dữ liệu trong bộ nhớ đã giải mã | Kiểm soát tạo, quyền truy cập, thời hạn và xóa |
| Ticket/screenshot | Nhân viên đính kèm hồ sơ thật | Dùng dữ liệu giả hoặc bằng chứng được giảm chi tiết |

**Masking ở dashboard xem log là quá muộn nếu collector đã nhận dữ liệu gốc.** Hãy lọc ở điểm tạo log hoặc trước khi dữ liệu rời vùng xử lý có thẩm quyền; kiểm tra cả đường thành công lẫn lỗi.

## 14. Cache, session, backup và dữ liệu dẫn xuất

Một bản ghi được bảo vệ trong kho chính vẫn có thể xuất hiện ở những nơi khác:

- **Cache/session:** DTO hoặc kết quả trả về có thể được lưu với key có khả năng định danh; kiểm tra TTL, invalidation, quyền theo tenant/người dùng, replication và persistence.
- **Search index:** chỉ mục nội dung ghi chú khám hoặc tài liệu scan có thể lưu bản sao, cần quyền tìm kiếm và lifecycle riêng.
- **Analytics:** ETL và warehouse có thể biến dữ liệu gốc thành bảng dẫn xuất; mỗi sink cần mục đích, nhãn và quyền.
- **File export:** CSV, PDF hoặc object lưu tạm có thể nằm ngoài đường xóa database; phải có owner, thời hạn và kiểm soát chia sẻ.
- **Backup/archive:** có thể cần để khôi phục, nhưng phải có mã hóa, quyền, lịch giữ và quy trình ứng xử với dữ liệu đã hết hạn khi restore.
- **Thiết bị/edge:** dữ liệu lưu cục bộ trên thiết bị di động, kiosk hoặc thiết bị đo cũng có thể chứa thông tin sức khỏe cần chính sách.
- **Message broker và DLQ:** cả bản gốc, retry và replay đều là các bản sao có thời gian sống riêng.

Khi thực hiện xóa dữ liệu chính, không tuyên bố mọi bit đã biến mất ngay khỏi backup bất biến nếu cơ chế thực tế chưa hỗ trợ. Cần chính sách vòng đời bản sao, hạn chế sử dụng và bước kiểm tra sau restore để tránh hồi sinh dữ liệu đã quá hạn hoặc bị hạn chế.

## 15. Retention và xóa dữ liệu sức khỏe

Không có một **số ngày lưu duy nhất** phù hợp mọi loại hồ sơ, quốc gia, loại hình chăm sóc và mục đích. Lịch retention phải dựa trên kết quả đánh giá nguồn nghĩa vụ, quy trình nghiệp vụ và loại dữ liệu.

Đối với từng nhóm, nên có:

| Thuộc tính vòng đời | Câu hỏi |
| --- | --- |
| `purpose_id` | Vì sao dữ liệu cần được giữ ở hệ thống này? |
| `record_category` | Hồ sơ chuyên môn, lịch hẹn, log, kết quả đo, export hay bản sao test? |
| `start_event` | Bắt đầu tính thời hạn từ lúc tạo, kết thúc sự kiện hay một mốc khác? |
| `retention_rule_ref` | Chính sách nào đã được chủ trách nhiệm phê duyệt? |
| `exceptions` | Có nghĩa vụ giữ, vụ việc đang mở hoặc yêu cầu hợp lệ khác không? |
| `allowed_uses_while_retained` | Giữ có đồng nghĩa được dùng tiếp cho phân tích/tiếp thị không? |
| `end_action` | Xóa, giảm chi tiết, hạn chế quyền hoặc chuyển dạng theo chính sách nào? |
| `copies` | Kho nào còn bản sao và có thể kiểm chứng ra sao? |

### 15.1. Giữ đúng phần cần, xử lý phần còn lại

Giả sử một hoạt động chăm sóc đã kết thúc. Một số hồ sơ có thể cần tiếp tục lưu theo nghĩa vụ hợp lệ, nhưng:

- cache phục vụ phiên xem trực tiếp có thể không còn cần;
- file export tạm và snapshot debug không nên mặc định giữ cùng thời hạn;
- một bộ dữ liệu staging chứa giá trị thật có thể phải được dọn theo chính sách môi trường test;
- việc dùng bản ghi để huấn luyện mô hình hoặc quảng cáo cần được đánh giá như mục đích khác, không tự động dựa trên sự tồn tại của hồ sơ gốc.

Khi có yêu cầu xóa, đánh giá **đúng loại dữ liệu, điều kiện pháp lý, nghĩa vụ và ngoại lệ áp dụng**. Không từ chối toàn bộ chỉ vì có một số hồ sơ phải giữ, cũng không xóa dữ liệu chuyên môn bắt buộc mà chưa đánh giá ảnh hưởng và nguồn yêu cầu.

## 16. Health data trong môi trường kiểm thử và phát triển

Mục đích kiểm thử không mặc nhiên cần dùng hồ sơ thật. Hãy ưu tiên **synthetic fixtures** có kiểu trường, ràng buộc, trường hợp biên và quan hệ dữ liệu đúng để kiểm thử.

Ví dụ dataset giả:

```json
{
  "patientRef": "PATIENT-DEMO-001",
  "appointmentRef": "APT-DEMO-024",
  "observation": {
    "code": "MEASUREMENT-DEMO",
    "value": 42,
    "unit": "UNIT-DEMO",
    "recordedAt": "2026-01-15T08:00:00Z"
  },
  "scenario": "SYNTHETIC_TEST_ONLY"
}
```

Đây không phải kết quả y tế có ý nghĩa chuyên môn; chỉ dùng để minh họa cấu trúc và kiểm thử dữ liệu.

Các điều kiện vận hành:

1. Không lấy toàn bộ database production làm fixture mặc định.
2. Không dùng văn bản tự do/ảnh thật của người bệnh cho demo, ticket hoặc screenshot nếu dữ liệu giả đủ.
3. Kiểm tra tính nhất quán của dữ liệu giả giữa người, lịch, quan sát, trạng thái và các ca lỗi.
4. Nếu dùng phương pháp tạo synthetic từ dữ liệu thật, đánh giá nguy cơ sao chép mẫu cá biệt và rò rỉ đặc trưng nhận dạng.
5. Nếu trường hợp rất đặc biệt thực sự cần dữ liệu thật, phải có mục đích, thẩm quyền, quy trình giảm thông tin, giới hạn quyền và thời hạn; không chỉ đổi tên rồi gọi là ẩn danh.
6. Dọn dẹp file tạm, crash dump, test logs, CI artifact và bản sao backup của môi trường thử nghiệm.

## 17. Sử dụng thứ cấp: nghiên cứu, phân tích và AI

Dữ liệu được thu thập cho một hoạt động chăm sóc hoặc theo dõi không tự động được phép dùng cho **nghiên cứu, mô hình dự đoán, tiếp thị hoặc tính năng AI**. Mỗi mục đích mới phải được đánh giá về cơ sở xử lý, phạm vi người nhận, độ chi tiết, rủi ro và điều kiện áp dụng.

### 17.1. Những câu hỏi bắt buộc

- Mục tiêu phân tích cụ thể là gì; có thể thực hiện trên thống kê tổng hợp hoặc dữ liệu đã giảm khả năng nhận diện không?
- Cần bao nhiêu bản ghi và trường, khoảng thời gian nào, có cần dữ liệu tự do hay ảnh không?
- Có xuất dữ liệu đến dịch vụ AI/nhà cung cấp ngoài tổ chức không? Họ lưu input, output, log hoặc dùng lại dữ liệu như thế nào?
- Có dữ liệu của nhóm dễ bị tổn thương hoặc thông tin đặc biệt nhạy cảm không?
- Kết quả suy luận mới có tự tạo thêm health data không?
- Ai có quyền truy cập model output, các embedding, vector store hoặc kết quả phân tích có khả năng liên kết?
- Khi kết thúc mục đích, xóa hoặc giới hạn sử dụng cả dữ liệu nguồn, bản sao, feature và artifact dẫn xuất thế nào?

**Mã hóa, pseudonymization hay gọi một tập là “de-identified” không thay thế việc đánh giá khả năng tái định danh, mục đích và điều kiện xử lý.** Với dữ liệu hiếm, nhóm nhỏ hoặc văn bản tự do, nguy cơ nhận diện có thể còn đáng kể dù đã bỏ tên.

### 17.2. Dữ liệu suy luận mới cũng phải có owner

Nếu một pipeline tạo ra `health_risk_segment` từ hồ sơ đã có, đó không chỉ là output kỹ thuật. Cần ghi loại dữ liệu, ý nghĩa suy luận, người nhận, độ tin cậy, mục đích, retention, nguồn gốc và khả năng bị lạm dụng. Không dùng kết quả dự đoán như sự thật lâm sàng mà không có quy trình chuyên môn và kiểm chứng phù hợp.

## 18. Chính sách mẫu: kết nối health data với automation

Đây là **pseudo policy-as-code** nhằm giải thích cách biến metadata thành kiểm soát; không phải cú pháp chạy trực tiếp của một engine hoặc quy định bắt buộc.

```yaml
policy_id: health_observation_access
policy_version: 1
match:
  data_category: health.measurement
  classification: restricted
purposes:
  - id: APPROVED_HEALTH_MONITORING
    allowed_roles:
      - assigned_care_team
    conditions:
      - actor_authenticated
      - record_relationship_verified
      - active_authorized_workflow
    data_contract_ref: minimal_observation_projection
rules:
  - operation: read
    require_authorization_by_record: true
    audit_metadata_only: true
  - operation: notify_status
    field_allowlist:
      - observation_ref
      - status
  - operation: export
    require_recipient_and_purpose_review: true
  - operation: operational_log
    disallow:
      - raw_observation
      - free_text_notes
      - health_document
  - operation: nonproduction_use
    default: synthetic
lifecycle:
  approved_retention_rule_ref: health_record_schedule
  copies_inventory_required: true
  deletion_exceptions_require_review: true
```

Một quyết định `allow` chỉ hợp lệ khi **actor/role, quan hệ với hồ sơ, mục đích, trạng thái và nơi nhận** được lấy từ nguồn đáng tin, không tin hoàn toàn vào header do client tự gửi. Phải có enforcement tại API/query/egress; nếu policy engine ra quyết định nhưng job export không sử dụng quyết định đó, dữ liệu vẫn có thể rời hệ thống.

### 18.1. Khi metadata thiếu hoặc engine lỗi

Cần quy định rõ hành vi theo mức rủi ro: ví dụ hạn chế xuất dữ liệu sức khỏe hàng loạt khi không thể xác minh quyền, chuyển trường hợp mơ hồ sang review và có đường xử lý phù hợp cho tác vụ quan trọng. Không có một lựa chọn `fail-open` hay `fail-closed` đúng trong mọi tình huống; thiết kế phải cân bằng bảo vệ dữ liệu và nhu cầu vận hành hợp lệ, có kiểm thử.

## 19. Kiểm thử và phát hiện sai lệch

Kiểm thử nên xác nhận **dòng dữ liệu thực tế**, không chỉ sự tồn tại của nhãn trong catalog.

| Tình huống | Kỳ vọng |
| --- | --- |
| Người dùng xem lịch của chính mình | Chỉ thấy lịch có quyền, không thấy hồ sơ người khác |
| Nhân viên hỗ trợ xem lỗi đặt lịch | Chỉ nhận metadata xử lý, không xem quan sát/chẩn đoán |
| Nhân sự được giao xem một quan sát | Có quyền đúng bản ghi, đúng mục đích; đủ đơn vị, thời điểm và nguồn cần thiết |
| Actor không có quan hệ với hồ sơ | Truy cập bị từ chối ở server và không rò rỉ trong thông báo lỗi |
| API trả trạng thái lịch | Không trả toàn bộ bệnh sử vì tiện reuse serializer |
| Event trạng thái mới | Không chép kết quả khám, ghi chú hoặc file đính kèm |
| Logger/APM được bật debug | Không có raw health body trong log, trace hoặc lỗi |
| File export cho analytics | Chỉ có tập trường/độ chi tiết được duyệt; kiểm tra nhóm nhỏ |
| Dữ liệu từ production sang test | Không tự copy; dùng synthetic hoặc quy trình đánh giá riêng |
| Quy tắc retention đến hạn | Kiểm tra nghĩa vụ/ngoại lệ, thực thi ở các nơi có bản sao |
| Backup được restore | Dữ liệu bị hạn chế/quá hạn không bị tái sử dụng ngoài mục đích |
| Thêm cột hoặc consumer mới | Kích hoạt rà soát nhãn, mục đích, quyền, nơi nhận và vòng đời |

Một test hành vi:

```text
Given:
  - hồ sơ sức khỏe có ghi chú riêng tư và kết quả theo dõi
  - actor là nhân viên hỗ trợ chỉ xử lý lịch hẹn
When:
  - actor gọi endpoint danh sách lịch
Then:
  - response có mã lịch, giờ, dịch vụ và trạng thái cần thiết
  - không chứa raw observation, diagnosis hoặc free_text_note
  - quyền được kiểm tra theo hồ sơ/người dùng ở server
  - log/trace/event không chép health payload
  - lỗi validation và exception không phản chiếu trường nhạy cảm
```

### 19.1. Chỉ số vận hành hữu ích

- Tỷ lệ tài sản/field health data đã có owner, mục đích và nhãn được xác nhận.
- Tỷ lệ API/event/export có field allowlist và kiểm thử authorization theo hồ sơ.
- Số đường dữ liệu sức khỏe chưa có lineage hoặc nơi nhận chưa được kiểm kê.
- Số lần policy bị bypass, truy cập trái phạm vi hoặc quyền quá rộng được phát hiện.
- Số log/traces/CI artifact/bản sao test chứa health data không được phép.
- Số job xóa/giảm dữ liệu thất bại, bản sao quá hạn và ngoại lệ retention chưa được rà soát.
- Chất lượng phát hiện nhãn: dương tính giả, âm tính giả trên mẫu được đánh giá an toàn.

Chỉ số “100% trường đã có nhãn” không chứng minh hệ thống tối thiểu hóa. Phải đối soát **mục đích được duyệt với trường thực tế đọc, lưu và chia sẻ**.

## 20. Phản ứng khi phát hiện lộ hoặc sử dụng sai health data

Khi phát hiện dữ liệu sức khỏe ở nơi không phù hợp (log collector, file export, dashboard sai quyền, môi trường thử nghiệm), cần:

1. **Xác minh:** loại dữ liệu, cách liên kết tới cá nhân, đường xuất, phạm vi có thể bị ảnh hưởng, thời gian và người có thể truy cập; giảm việc sao chép dữ liệu khi điều tra.
2. **Khoanh vùng:** ngăn phát sinh bản sao mới, thu hồi/hạn chế quyền, dừng export hoặc consumer sai khi phù hợp.
3. **Đánh giá tác động:** xem hậu quả quyền riêng tư, toàn vẹn, an toàn, khả năng dữ liệu bị xem/sửa và quy mô người bị ảnh hưởng.
4. **Xử lý bản sao:** đánh giá log, APM, cache, event, DLQ, export, backup và test; thu hồi, xóa hoặc hạn chế theo quyền và khả năng kỹ thuật.
5. **Khắc phục nguyên nhân:** sửa DTO, authorization, query, serializer, log policy, event schema hoặc pipeline.
6. **Kiểm chứng:** chạy test với dữ liệu giả, kiểm tra đường thành công và lỗi, xác minh không tiếp tục rò rỉ.
7. **Giải trình:** lưu bằng chứng metadata, owner, quyết định, kết quả và thực hiện các nghĩa vụ thông báo/xử lý theo quy định áp dụng nếu có.

Không tự khẳng định thời hạn báo cáo sự cố hay chế độ pháp lý chỉ từ nhãn `health_data`. Không đưa hồ sơ sức khỏe thật vào ticket điều tra nhiều người xem nếu có thể sử dụng tham chiếu, mô tả được rút gọn hoặc bằng chứng bảo vệ riêng.

## 21. Tình huống thực hành: Cổng đặt lịch và theo dõi sức khỏe

Một nền tảng cung cấp lịch hẹn và theo dõi chỉ số sức khỏe đang dùng bảng `members`, `appointments`, `observations` và `documents`. Đội sản phẩm gắn nhãn `restricted` cho bảng `observations`, nhưng:

- Endpoint lịch hẹn dùng chung serializer với hồ sơ người dùng và trả kèm tóm tắt quan sát.
- Một dịch vụ notification nhận nguyên `MemberProfile` cùng tài liệu tải lên dù chỉ cần gửi giờ hẹn.
- Error handler ghi toàn bộ request/response body vào kho log của bên thứ ba.
- Báo cáo vận hành tạo CSV từng cá nhân gồm thời gian hẹn, khoa khám và ghi chú riêng tư.
- Nhóm QA sao chép production sang staging và chỉ đổi tên người dùng thành `Test User`.
- Cache giữ kết quả đo lâu hơn mức cần cho màn hình; backup được phục hồi nhưng không chạy lại quy trình đối chiếu hạn sử dụng.
- Một đội đề xuất dùng các kết quả đo đó để xây mô hình dự đoán sản phẩm mới mà chưa xác định mục đích riêng.

**Yêu cầu:** Chỉ rõ health data nằm ở đâu, những rủi ro phân loại/tối thiểu hóa, các mục đích cần tách, kiểm soát nào phải thay và làm sao xác minh.

### 21.1. Phân loại và kiểm kê

| Nguồn/luồng | Loại dữ liệu liên quan | Vấn đề cần kiểm tra |
| --- | --- | --- |
| `observations` | Kết quả đo + thời gian + định danh tham chiếu | Nhãn, quyền xem/ghi, nguồn, tính toàn vẹn, retention |
| `documents` | File sức khỏe và metadata tài liệu | Quyền download, file tạm, object storage, backup |
| `appointments` | Lịch và loại dịch vụ có thể tiết lộ ngữ cảnh | Nội dung trả cho đúng người và người nhận |
| Notification payload | Hồ sơ/tài liệu bị chia sẻ quá nhu cầu | Chỉ nên truyền trạng thái/giờ/kênh cần |
| Log collector | Bản sao raw body ngoài mục đích | Kiểm soát nguồn log và nơi nhận |
| Report CSV | Lịch từng cá nhân + ghi chú | Thu hẹp thành số liệu/nhóm an toàn |
| Staging | Dữ liệu thật được đổi tên | Nguy cơ tái định danh; ưu tiên synthetic |
| Cache/backup | Bản sao khác vòng đời | TTL, restore, bản ghi đến hạn |
| Pipeline mô hình mới | Đầu vào và suy luận sức khỏe | Cần đánh giá mục đích, điều kiện và bên nhận mới |

### 21.2. Thiết kế lại theo mục đích

**Mục đích A — Nhắc lịch:** Notification service chỉ cần mã lịch, giờ và kênh thông báo đã chọn; không nhận kết quả đo hay tài liệu. Nếu thông báo qua kênh có thể bị người khác xem, cần xem xét giảm nội dung để tránh tiết lộ loại dịch vụ nhạy cảm.

**Mục đích B — Xem thông tin theo dõi đã được phép:** Chỉ actor có quan hệ phù hợp với đúng hồ sơ mới được truy cập các quan sát cần thiết; giữ giá trị, đơn vị, thời điểm và nguồn đủ để không hiểu sai. Không dùng serializer nguyên entity cho mọi client.

**Mục đích C — Báo cáo tải dịch vụ:** Ưu tiên số lượng theo kỳ/nhóm thay cho CSV theo từng người; đánh giá nhóm nhỏ và khả năng liên kết. Ghi chú riêng tư không phải input mặc định.

**Mục đích D — Khắc phục lỗi:** Log mã thao tác, loại lỗi, correlation ID, thời điểm; tránh raw body/health records. Kiểm tra SDK, gateway và APM, không chỉ ứng dụng chính.

**Mục đích E — Kiểm thử:** Synthetic fixtures mô phỏng quan sát, lịch và file giả; một bản sao production không được hợp thức hóa chỉ bằng đổi tên.

**Mục đích F — Mô hình mới:** Chưa được mặc nhiên dùng. Cần hồ sơ mục đích, đánh giá tính cần thiết, điều kiện xử lý, rủi ro suy luận và cơ chế bảo vệ riêng trước khi triển khai.

### 21.3. Tiêu chí kiểm chứng

1. Endpoint lịch không còn trả bất kỳ quan sát/ghi chú sức khỏe ngoài hợp đồng.
2. Quyền theo hồ sơ/actor được kiểm tra ở server; thử chéo tài khoản thất bại.
3. Notification payload, event và error response không chép dữ liệu sức khỏe thô.
4. Log/traces/APM không nhận raw health body trong đường bình thường hoặc lỗi.
5. Báo cáo vận hành không chứa dữ liệu theo cá nhân ngoài nhu cầu đã duyệt; kiểm tra rủi ro nhóm nhỏ.
6. Môi trường test dùng dữ liệu giả hoặc qua luồng đánh giá đặc biệt, có quyền và lịch kết thúc.
7. Cache, export, backup và dữ liệu dẫn xuất có owner/retention, restore không làm dữ liệu quá hạn tiếp tục hoạt động.
8. Đề xuất mô hình mới chưa được nối vào production khi mục đích và điều kiện xử lý chưa được đánh giá.

### 21.4. Câu hỏi tự kiểm tra

1. Vì sao lịch hẹn với tên một chuyên khoa có thể là health data trong ngữ cảnh này?
2. Cờ `requires_follow_up` có cần bảo vệ nếu đã bỏ chẩn đoán gốc nhưng vẫn gắn mã người bệnh?
3. Việc dùng FHIR/chuẩn API có tự bảo đảm mỗi người nhận chỉ có đúng trường cần thiết không?
4. Khi nào phải giữ đơn vị đo, thời gian và nguồn để tránh làm sai nghĩa của một giá trị?
5. Vì sao pseudonymization chỉ đổi tên và giữ mã liên kết chưa chắc đủ để công bố dữ liệu?
6. Khi xóa dữ liệu khỏi DB chính, cần đối soát nơi nào khác?
7. Vì sao dữ liệu thu thập cho chăm sóc không tự động dùng được cho huấn luyện mô hình mới?
8. Làm sao chứng minh một thay đổi đã ngăn lộ thông tin sức khỏe trong log đường lỗi?

## 22. Tổng kết

**Health data** không chỉ là chẩn đoán hay kết quả xét nghiệm trực tiếp. Nó có thể bao gồm lịch sử chăm sóc, dữ liệu đo, hành vi gắn ngữ cảnh sức khỏe và **kết quả dẫn xuất/suy luận** có thể liên kết tới một cá nhân. Việc phân loại phải xét cả nội dung, khả năng định danh, bối cảnh và tác động khi bị lộ, sửa hoặc không sẵn sàng.

Thiết kế tốt phải đi theo chuỗi **kiểm kê đúng nguồn và bản sao → xác định mục đích → chọn dữ liệu đủ và cần → phân loại/ghi nhãn → cấp quyền theo bản ghi và tác vụ → giới hạn API/event/log/analytics/test → quản lý retention/xóa và backup → kiểm thử và đối soát thực tế**. Bảo vệ health data hiệu quả là giảm mọi dữ liệu và bản sao không cần thiết, **đồng thời giữ tính đúng đắn và tính sẵn sàng của thông tin thật sự cần cho nhiệm vụ được phép**.

