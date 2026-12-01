# Mục tiêu của persistent label

Trong bảo vệ dữ liệu, việc phân loại chỉ có giá trị khi các hệ thống tiếp tục **nhận biết được mức độ nhạy cảm và nghĩa vụ xử lý của dữ liệu** sau khi dữ liệu được lưu, truyền, sao chép hoặc biến đổi. Đây là lý do cần *persistent label* (nhãn phân loại có tính duy trì).

Bài học thuộc chương **Khái niệm phân loại** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu của module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu: từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể giải thích mục tiêu của persistent label; phân biệt nhãn duy trì với nhãn chỉ tồn tại tạm thời; xác định điểm cần kế thừa, cập nhật và thực thi nhãn trong luồng dữ liệu; đồng thời kiểm tra liệu dữ liệu nhạy cảm có bị mất nhãn khi đi qua nhiều hệ thống hay không.

## 1. Persistent label là gì?

**Persistent label** là thông tin phân loại được **gắn một cách bền vững và có thể truy vết** với đối tượng dữ liệu, để hệ thống vẫn biết dữ liệu thuộc loại nào và phải tuân theo chính sách nào trong các giai đoạn xử lý tiếp theo.

Đối tượng mang nhãn có thể là một tập dữ liệu, bảng, cột, bản ghi, tệp hoặc đối tượng lưu trữ. Với một trường dữ liệu có mức độ nhạy cảm cao, nhãn ở cấp cột/trường thường hữu ích hơn chỉ gắn một nhãn chung cho cả hệ thống. Tùy công nghệ, nhãn có thể được lưu trong metadata của đối tượng, data catalog, bảng quản lý nhãn, schema registry hoặc một bản ghi metadata đi kèm (*sidecar*). Điều quan trọng là liên kết giữa nhãn và dữ liệu vẫn xác định được khi hệ thống hoạt động trở lại hoặc dữ liệu chuyển sang chặng tiếp theo.

Ví dụ, một trường `customer.email` được gắn `RESTRICTED` ở bước nhập dữ liệu. Nếu bản ghi sau đó được đưa từ API vào cơ sở dữ liệu, hàng đợi sự kiện và kho phân tích, các thành phần downstream cần giữ hoặc tái lập được nhãn tương ứng để quyết định ai được đọc, có cần che giá trị hay không và mục đích xử lý nào được chấp nhận.

Cần phân biệt ba ý:

- **Persistent** nói về khả năng duy trì và truy xuất liên kết nhãn–dữ liệu qua thời gian và các thao tác, không có nghĩa là nhãn phải bất biến vĩnh viễn.
- **Classification label** mô tả độ nhạy cảm, loại dữ liệu hoặc các ràng buộc xử lý. Bản thân chuỗi `RESTRICTED` chưa tự động mã hóa, che hay chặn việc đọc dữ liệu.
- **Policy enforcement** là cơ chế riêng sử dụng nhãn cùng danh tính, vai trò, mục đích, ngữ cảnh và quy định để cho phép, từ chối hoặc biến đổi dữ liệu.

Một ô màu đỏ trên giao diện hoặc một biến `isSensitive = true` chỉ tồn tại trong bộ nhớ không đủ được xem là persistent label nếu thông tin đó mất khi dữ liệu được lưu, xuất hoặc chuyển tiếp.

## 2. Những mục tiêu chính của persistent label

| Mục tiêu | Vấn đề cần giải quyết | Kết quả mong đợi |
|---|---|---|
| Giữ ngữ cảnh nhạy cảm | Dữ liệu rời khỏi hệ thống ban đầu và mất thông tin phân loại | Bên nhận vẫn nhận diện được độ nhạy cảm và nghĩa vụ xử lý |
| Thực thi chính sách nhất quán | Cùng dữ liệu được xử lý khác nhau giữa API, database, analytics và export | Các điểm kiểm soát cùng dựa trên nhãn và phiên bản chính sách phù hợp |
| Hỗ trợ tối thiểu hóa dữ liệu | Thu thập, chia sẻ hoặc lưu quá nhiều dữ liệu so với mục đích | Mục đích và phạm vi sử dụng được đối chiếu trước thao tác; dữ liệu thừa bị hạn chế |
| Ngăn rò rỉ qua bản sao | Dữ liệu nhạy cảm đi vào log, backup, file CSV hay môi trường test | Những luồng phụ cũng có quy tắc giữ nhãn, loại bỏ hoặc masking |
| Quản lý vòng đời | Không biết dữ liệu cần rà soát, lưu giữ hoặc xóa theo quy tắc nào | Có thông tin để xác định retention, thực hiện xóa và kiểm tra các bản sao |
| Kiểm toán và xử lý sự cố | Khó truy ra dữ liệu xuất phát từ đâu, ai đổi phân loại, đã đi đâu | Có dấu vết nguồn gốc, thay đổi nhãn và quyết định xử lý |

### 2.1. Tránh mất ngữ cảnh khi dữ liệu di chuyển

Một hệ thống đăng ký tài khoản biết email là dữ liệu cá nhân. Tuy nhiên, tiến trình xuất dữ liệu có thể chỉ tạo file CSV gồm cột `email`, không có metadata. Khi file này đến dịch vụ phân tích hoặc nhà cung cấp khác, ngữ cảnh bảo vệ dễ bị mất.

Persistent label nhằm giữ được mối liên hệ: **đây là dữ liệu gì, nhạy cảm đến mức nào, do đâu mà có và bị ràng buộc bởi chính sách nào**. Hệ thống có thể nhúng nhãn vào định dạng xuất, gửi metadata kèm theo hoặc duy trì liên kết trong data catalog. Nếu đích nhận không hỗ trợ nhãn, cổng xuất dữ liệu phải áp dụng biện pháp tương đương như chặn, masking hoặc cung cấp metadata trong định dạng mà đích có thể sử dụng; không nên giả định việc sao chép tự động giữ nhãn.

### 2.2. Cung cấp đầu vào tin cậy cho kiểm soát truy cập và chia sẻ

Quy tắc minh họa có thể là: chỉ nhóm phụ trách vận hành tài khoản được đọc email gốc để gửi thông báo; nhóm phân tích chỉ nhận giá trị đã giảm định danh trong phạm vi mục đích đã duyệt; không được ghi email gốc vào log ứng dụng.

Nhãn giúp hệ thống xác định dữ liệu cần xử lý đặc biệt. Nhưng quyết định cuối cùng vẫn phụ thuộc vào **chính sách, chủ thể, mục đích và ngữ cảnh**. Không thể kết luận “có nhãn `INTERNAL` thì mọi nhân viên đều được truy cập”. Việc gắn nhãn không thay thế phân quyền, mã hóa, xác thực, cơ sở xử lý hợp lệ hay kiểm tra quyền chia sẻ.

### 2.3. Hỗ trợ giới hạn thu thập và retention

Nhãn có thể liên kết dữ liệu với mục đích sử dụng và quy tắc retention. Nhờ đó, khi mục đích kết thúc hoặc điều kiện xóa được kích hoạt, hệ thống có thể tìm dữ liệu và các bản sao liên quan để xử lý.

Ví dụ: nếu tính năng chỉ cần địa chỉ email để gửi thông báo tài khoản, nhãn và chính sách giúp hạn chế tái sử dụng email cho mục đích tiếp thị khi chưa đủ điều kiện. Tuy vậy, **gắn nhãn không hợp thức hóa việc thu thập**: trước hết phải xác định có thật sự cần trường đó hay không. Thời hạn lưu giữ cần suy ra từ quy định và ngữ cảnh thực tế, không thể chỉ suy từ cấp `RESTRICTED`.

## 3. Một nhãn nên mang những thông tin nào?

Tùy yêu cầu, nên tách những chiều thông tin thường bị gộp nhầm:

| Chiều metadata | Câu hỏi cần trả lời | Ví dụ minh họa |
|---|---|---|
| Độ nhạy cảm | Nếu lộ hoặc bị dùng sai, mức độ ảnh hưởng là gì? | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| Loại dữ liệu | Dữ liệu thuộc nhóm nào? | `PERSONAL_DATA`, `CONTACT_DATA` |
| Mục đích được phép | Dữ liệu được xử lý cho công việc nào? | `account_notification` |
| Chủ sở hữu/đơn vị quản lý | Ai chịu trách nhiệm phân loại và phê duyệt thay đổi? | `customer-platform` |
| Nguồn và lineage | Dữ liệu có nguồn gốc hoặc được tạo từ tài sản nào? | `signup-api`, `customer.email` |
| Quy tắc vòng đời | Dùng quy tắc giữ/xóa nào, điều kiện nào kích hoạt? | `ACCOUNT_CONTACT_RETENTION_V2` |
| Phiên bản và thời điểm | Nhãn được tạo, sửa, rà soát theo chính sách nào? | `label_version: 3` |

Một biểu diễn JSON mang tính minh họa:

```json
{
  "resource_id": "customer.email",
  "classification": "RESTRICTED",
  "data_categories": ["PERSONAL_DATA", "CONTACT_DATA"],
  "allowed_purposes": ["account_notification"],
  "owner": "customer-platform",
  "source": "signup-api",
  "retention_rule_id": "ACCOUNT_CONTACT_RETENTION_V2",
  "label_version": 3,
  "policy_version": "2026-11",
  "review_state": "approved"
}
```

Ở ví dụ này, `resource_id` là tên tài sản/trường dữ liệu, không phải email thực tế của khách hàng. Hệ thống lưu thêm mã định danh hoặc khóa liên kết ở cấp bản ghi nếu cần áp dụng khác nhau cho từng bản ghi. Không nên đưa giá trị dữ liệu cá nhân, bí mật hoặc thông tin không cần thiết vào nội dung nhãn vì **metadata cũng có thể trở thành nguồn rò rỉ**.

Bốn cấp `PUBLIC` đến `RESTRICTED` chỉ là một thang phân loại minh họa; tổ chức cần định nghĩa ý nghĩa, người phê duyệt và hành động tương ứng. Các chiều “độ nhạy cảm”, “mục đích” và “thời hạn lưu giữ” có liên quan nhưng không thể thay thế cho nhau.

## 4. “Duy trì” nhãn trong một vòng đời dữ liệu

```mermaid
flowchart LR
    A["Thu thập dữ liệu"] --> B["Phân loại và gắn nhãn"]
    B --> C["Lưu dữ liệu + liên kết nhãn"]
    C --> D["Sao chép / truyền / biến đổi"]
    D --> E{"Bên nhận có nhãn hợp lệ?"}
    E -- "Có" --> F["Kiểm tra chính sách theo nhãn"]
    E -- "Không" --> G["Chặn hoặc chuyển kiểm tra"]
    F --> H["Dùng / chia sẻ có kiểm soát"]
    H --> I["Retention, rà soát và xóa"]
    D -. "Kế thừa / tính lại nhãn" .-> C
```

Sơ đồ nhấn mạnh rằng dữ liệu có thể đi qua nhiều chặng. Chặng nào làm mất khả năng tra cứu hoặc diễn giải nhãn là một **điểm đứt gãy kiểm soát**.

| Chặng | Việc cần làm để nhãn tiếp tục có hiệu lực |
|---|---|
| Thu thập | Phân loại theo nguồn, nội dung và mục đích đã xác định; gắn nhãn trước khi phân phối |
| Lưu vào cơ sở dữ liệu | Ghi nhãn hoặc liên kết metadata bền vững; thiết kế sao cho có thể truy ngược tới bản ghi/cột/tài sản |
| Truyền qua API hoặc message broker | Đưa metadata vào hợp đồng dữ liệu, envelope hoặc hệ thống tra cứu chung; xác minh bên nhận hiểu nhãn |
| ETL, join, tổng hợp | Kế thừa hoặc tính lại nhãn dựa trên đầu vào và nguy cơ tái nhận diện; ghi lineage |
| Xuất báo cáo/tệp | Áp dụng policy trước khi xuất, giữ metadata nếu định dạng hỗ trợ; tránh xuất dữ liệu gốc trái mục đích |
| Log, backup, môi trường test | Giảm dữ liệu nhạy cảm ngay từ nguồn; nhãn hoặc kiểm soát bản sao phải đủ để áp dụng masking, quyền truy cập và retention |
| Rà soát, lưu giữ, xóa | Theo dõi phiên bản nhãn, kiểm tra mục đích, thực hiện quy tắc retention và xử lý bản sao liên quan |

## 5. Quy tắc kế thừa và thay đổi nhãn

**Persistent không đồng nghĩa với cố định.** Giá trị dữ liệu, ngữ cảnh sử dụng, chính sách và mức rủi ro đều có thể thay đổi. Thiết kế tốt phải vừa giữ được nhãn, vừa cho phép **thay đổi có kiểm soát và có lịch sử**.

Một số quy tắc thiết kế hữu ích:

1. **Sao chép nguyên bản:** bản sao thường cần giữ cùng cấp độ nhạy cảm và các ràng buộc của nguồn, kể cả khi đổi định dạng hoặc nơi lưu.
2. **Kết hợp nhiều nguồn:** kết quả phải được đánh giá ít nhất theo ràng buộc nghiêm ngặt nhất có liên quan. Nếu các mục đích được phép không tương thích, thao tác phải bị chặn hoặc qua phê duyệt phù hợp. Không lấy trung bình mức nhạy cảm.
3. **Masking/pseudonymization:** che bớt ký tự hoặc thay định danh bằng token chưa chắc làm dữ liệu hết nhạy cảm, vì vẫn có thể nối lại, suy luận hoặc tái nhận diện.
4. **Tổng hợp/anonymization:** chỉ hạ cấp nhãn sau khi có phương pháp, kiểm chứng và quyền phê duyệt phù hợp. Một thống kê có nhóm quá nhỏ vẫn có thể làm lộ cá nhân.
5. **Đổi chính sách hoặc sai phân loại:** cho phép người có thẩm quyền sửa nhãn, ghi lý do, thời điểm, phiên bản và cập nhật các bản sao/cổng thực thi có liên quan.
6. **Thiếu nhãn, nhãn sai schema hoặc không xác minh được:** với luồng nhạy cảm, ưu tiên từ chối hoặc cách ly để phân loại lại; không tự mặc định là `PUBLIC`.

Ví dụ trường `customer.email` được sao chép vào `order_notification.email` để gửi trạng thái đơn hàng. Việc đổi tên cột không làm dữ liệu bớt nhạy cảm. Nếu một báo cáo chỉ xuất tổng số khách hàng theo tháng, nhóm dữ liệu mới có thể được đánh giá lại dựa trên nguy cơ suy luận và quy trình phê duyệt, chứ không tự động hạ cấp chỉ vì đã dùng hàm `COUNT`.

## 6. Tình huống thực tế: từ API đăng ký đến báo cáo

Giả sử dịch vụ đăng ký thu thập email để quản lý tài khoản. Dữ liệu được lưu trong PostgreSQL, sự kiện được phát qua message broker, một pipeline đưa một phần thông tin sang kho phân tích và hệ thống tạo backup định kỳ.

**Nếu không duy trì nhãn:** nhóm phát triển có thể đã đánh dấu email là nhạy cảm trong tài liệu API, nhưng bảng phân tích hoặc bản CSV xuất ra chỉ còn giá trị email gốc. Một nhân viên phân tích không biết đây là dữ liệu hạn chế và đưa file vào nơi chia sẻ rộng.

**Khi có persistent label:** hệ thống đăng ký ghi metadata phân loại ở đúng mức chi tiết; sự kiện truyền kèm định danh nhãn hoặc metadata được kiểm chứng; pipeline xác định mục đích nhận dữ liệu, loại bỏ email nếu chỉ cần tổng hợp và chỉ xuất các trường được phép. Bản sao lưu được bảo vệ theo mức nhạy cảm của dữ liệu bên trong. Quy tắc xóa tài khoản có cách nhận diện nơi cần xóa hoặc lập lịch xóa, kể cả dữ liệu được nhân bản.

Một cổng xuất dữ liệu có thể áp dụng luồng quyết định sau; đây là **pseudocode minh họa**, không phải thư viện hoặc hệ thống phân quyền hoàn chỉnh:

```text
export(dataset, actor, requestedPurpose, destination):
    label = lookupVerifiedLabel(dataset.id)

    if label is missing or invalid:
        deny("Cannot determine data policy")

    if not policyAllows(actor, requestedPurpose, destination, label):
        deny("Not authorized for this purpose or destination")

    output = minimizeAndMask(dataset, label, requestedPurpose)
    outputLabel = deriveLabel(label, output, requestedPurpose)

    if not destinationCanPreserveOrEnforce(outputLabel):
        deny("Label obligations would be lost")

    saveOutputAndLabelTogether(output, outputLabel)
    audit(resourceId=dataset.id, labelVersion=label.version,
          action="export", decision="allow")
```

Các điểm quan trọng trong ví dụ:

- Quyết định xuất dựa trên **nhãn đã xác minh**, vai trò/ngữ cảnh và mục đích.
- `minimizeAndMask` thể hiện bước chỉ giữ dữ liệu thực sự cần và che dữ liệu theo policy; đầu ra vẫn cần nhãn được đánh giá.
- `saveOutputAndLabelTogether` nêu yêu cầu tránh tình trạng dữ liệu đã được lưu nhưng metadata chưa được lưu. Cách bảo đảm tính nhất quán phụ thuộc nền tảng thực tế.
- Bản ghi audit chỉ cần định danh tài sản, phiên bản nhãn, thao tác và quyết định; **không ghi giá trị email gốc vào log**.

## 7. Yêu cầu kỹ thuật để đạt mục tiêu

Một triển khai persistent label cần bảo đảm nhiều hơn việc có thêm cột `classification`:

**Liên kết chính xác.** Nhãn phải chỉ tới đúng dữ liệu. Nếu nhãn ở cấp bảng nhưng một cột đặc biệt nhạy cảm, hệ thống phải có cơ chế nhãn cấp cột hoặc chính sách đủ chặt cho toàn bảng. Nếu có nhiều nhãn, phải xác định thứ tự ưu tiên và quy tắc kết hợp.

**Tính bền vững và khả năng khôi phục.** Sau khi khởi động lại, khôi phục backup, chuyển vùng hoặc xuất dữ liệu, hệ thống vẫn tra cứu được nhãn đúng phiên bản. Thiết kế lưu metadata riêng cần xử lý nguy cơ mất liên kết, đồng bộ trễ và metadata mồ côi.

**Tính toàn vẹn.** Người dùng thường không được tự sửa `RESTRICTED` thành `PUBLIC`. Cần phân quyền thay đổi nhãn, kiểm tra dữ liệu đầu vào, ghi audit và cân nhắc chữ ký/xác minh nguồn metadata khi truyền qua miền tin cậy khác.

**Khả năng tương tác.** API, schema sự kiện, ETL và công cụ downstream phải có quy ước chung về tên, phiên bản, cách tra cứu và cách xử lý nhãn không nhận diện được. Đưa nhãn vào HTTP header thôi chưa đủ nếu tiến trình xử lý sau đó bỏ qua header.

**Khả năng thực thi.** Những nơi ra quyết định quan trọng — truy vấn, chia sẻ, xuất file, pipeline, log và test data — cần thực sự đọc nhãn và áp dụng rule. Data catalog chỉ hiển thị nhãn để người xem biết là hữu ích, nhưng chưa bảo đảm ràng buộc được thực thi.

**Quản lý vòng đời.** Nhãn cần có cách cập nhật khi dữ liệu đổi mục đích hoặc được phân loại lại. Khi dữ liệu phải xóa, cần xử lý metadata, cache, bản sao và backup theo lịch/cơ chế được quy định; phần audit được giữ lại chỉ ở mức cần thiết để chứng minh thao tác.

## 8. Kiểm thử và đo lường hiệu quả

Dưới đây là các tình huống kiểm thử có thể áp dụng trong bài thực hành:

| Kiểm thử | Thao tác | Kết quả đạt yêu cầu |
|---|---|---|
| Khôi phục | Ghi một bản ghi có nhãn, khởi động lại dịch vụ và đọc lại | Nhãn được truy xuất đúng, gắn với đúng bản ghi/trường |
| Truyền dữ liệu | Gửi dữ liệu qua API/message broker sang một dịch vụ khác | Bên nhận đọc được nhãn hợp lệ hoặc từ chối có kiểm soát |
| Bản sao | Export dữ liệu sang file và kho phân tích | Nhãn/biện pháp tương đương còn hiệu lực; dữ liệu gốc không lộ trái policy |
| Biến đổi | Join hai nguồn khác mức nhạy cảm | Kết quả được đánh giá theo ràng buộc phù hợp và lưu lineage |
| Hạ cấp nhãn | Người dùng thông thường yêu cầu đổi `RESTRICTED` thành `PUBLIC` | Từ chối; thay đổi hợp lệ phải có thẩm quyền và audit |
| Thiếu metadata | Bỏ nhãn khỏi sự kiện hoặc đưa phiên bản lạ | Không có đường xử lý mặc định như dữ liệu công khai |
| Log và test | Gây lỗi hoặc tạo bộ dữ liệu test từ dữ liệu thật | Log không chứa giá trị nhạy cảm; dữ liệu test được tổng hợp/masking theo quy trình |
| Retention và xóa | Kích hoạt điều kiện hết hạn/xóa dữ liệu | Dữ liệu và bản sao thuộc phạm vi được xử lý; có chứng cứ vận hành phù hợp |

Những chỉ số theo dõi hữu ích gồm: tỷ lệ tài sản dữ liệu có nhãn hợp lệ, tỷ lệ bản ghi/sự kiện thiếu nhãn, số lần export bị chặn vì mất nhãn, thời gian đồng bộ khi nhãn thay đổi, số nhãn mồ côi, số lần downgrade được phê duyệt và tỷ lệ hoàn thành tác vụ xóa ở từng vị trí lưu.

Không chỉ đo “bao nhiêu nhãn đã được gắn”; cần đo liệu **hệ thống có hành xử đúng theo nhãn** khi dữ liệu đi qua các luồng có nguy cơ cao hay không.

## 9. Sai lầm thường gặp

- **Nhầm nhãn hiển thị với nhãn duy trì.** Đánh dấu dữ liệu “confidential” trên giao diện nhưng không lưu hoặc không truyền metadata xuống các lớp xử lý sau.
- **Mặc định công cụ tự giữ nhãn.** Việc export CSV, copy bảng, tải file hoặc chuyển qua một dịch vụ khác có thể làm mất metadata nếu chưa có tích hợp cụ thể.
- **Cho rằng masking luôn hạ cấp độ nhạy cảm.** Dữ liệu còn liên kết hoặc có khả năng tái nhận diện vẫn có thể chịu ràng buộc gần như dữ liệu gốc.
- **Chỉ gắn nhãn nguồn chính.** Log, backup, dữ liệu kiểm thử, cache và các bảng trung gian trở thành đường vòng vượt chính sách.
- **Dùng nhãn thay cho bảo vệ thực tế.** Nhãn không tự cấp/thu hồi quyền, kiểm soát mục đích, mã hóa hay xóa dữ liệu.
- **Giữ nhãn vô thời hạn và không rà soát.** Phân loại sai hoặc chính sách cũ có thể tiếp tục lan truyền; cần quy trình cập nhật có thẩm quyền.
- **Thu thập dữ liệu thừa rồi mới gắn nhãn.** Bảo vệ dữ liệu bắt đầu từ lựa chọn không thu thập những trường không cần cho mục đích đã xác định.

## 10. Câu hỏi tự kiểm tra

1. Một file CSV được xuất từ bảng chứa dữ liệu `RESTRICTED` nhưng không còn bất kỳ thông tin nào về nhãn. Đâu là rủi ro, và có những phương án kỹ thuật nào để xử lý?
2. Tại sao việc thay email thật bằng chuỗi đã che một phần không đủ căn cứ để tự động đổi nhãn từ `RESTRICTED` sang `PUBLIC`?
3. Nhãn liên kết với dữ liệu có thể thay đổi trong những trường hợp nào? Ai có quyền phê duyệt và cần giữ lại dấu vết gì?
4. Nếu dịch vụ nhận một sự kiện chứa dữ liệu nhưng không tra cứu được nhãn, hệ thống nên quyết định thế nào trước khi chia sẻ tiếp?
5. Làm sao kiểm chứng persistent label còn hữu ích ở log, backup, môi trường test và trong tiến trình xóa dữ liệu?

**Ghi nhớ:** Mục tiêu của persistent label là bảo toàn **ngữ cảnh phân loại và nghĩa vụ xử lý** khi dữ liệu đi qua thời gian, hệ thống và các phép biến đổi. Nhãn phải được lưu, gắn đúng đối tượng, kế thừa hoặc đánh giá lại, và được các điểm thực thi chính sách sử dụng. Khi kết hợp với phân quyền, masking, tối thiểu hóa, retention và xóa dữ liệu, persistent label giúp việc bảo vệ dữ liệu nhất quán trong toàn bộ vòng đời.
