# Ghi nhận giả định, giới hạn sử dụng và trường hợp chưa hỗ trợ

Hồ sơ dịch vụ (service profile) mô tả dịch vụ được thiết kế để làm gì, hoạt động trong những điều kiện nào, phụ thuộc vào những thành phần nào và hiện chưa đáp ứng được những nhu cầu nào. Trong Operational Readiness, hồ sơ này giúp người đánh giá hiểu chính xác phạm vi mà nhóm đang cam kết vận hành. Nó cũng giúp đội ngũ phát triển, SRE/operations, support và chủ sở hữu dịch vụ đưa ra quyết định dựa trên cùng một tập thông tin.

Một hồ sơ tốt không chỉ liệt kê tính năng. Nó phải ghi rõ các giả định chưa được chứng minh, giới hạn đã biết, điều kiện sử dụng an toàn và trường hợp chưa hỗ trợ. Nếu một dịch vụ chỉ được kiểm thử ở một mức tải nhất định, phụ thuộc vào một nhà cung cấp bên ngoài hoặc chưa có quy trình khôi phục cho một loại dữ liệu, những điều đó phải xuất hiện trong hồ sơ. Khi giả định thay đổi hoặc giới hạn được gỡ bỏ, hồ sơ cần được cập nhật cùng bằng chứng mới.

Hồ sơ dịch vụ không thay thế tài liệu kiến trúc, runbook, chính sách bảo mật hay thỏa thuận SLO. Nó tập hợp những thông tin nền cần thiết để người đọc biết các tài liệu đó áp dụng trong phạm vi nào và cần thận trọng ở đâu. Với module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, hồ sơ là một đầu vào cho đánh giá sẵn sàng, quyết định phát hành và bàn giao vận hành.

## Phân biệt giả định, giới hạn và trường hợp chưa hỗ trợ

Các khái niệm này thường xuất hiện cùng nhau nhưng có ý nghĩa khác nhau. Gọi đúng tên giúp nhóm chọn cách xử lý phù hợp.

| Khái niệm | Ý nghĩa | Cách ghi nhận | Ví dụ minh họa |
|---|---|---|---|
| Giả định (assumption) | Điều nhóm đang coi là đúng để thiết kế, ước lượng hoặc vận hành, nhưng chưa được xác nhận đầy đủ | Ghi cơ sở, mức tin cậy, cách kiểm chứng, người phụ trách và hậu quả nếu sai | Nhóm giả định hệ thống định danh bên ngoài đáp ứng thời gian phản hồi trong một khoảng nhất định |
| Giới hạn (limit/constraint) | Ranh giới đã biết của thiết kế, cấu hình, năng lực hoặc quy trình | Ghi giá trị hoặc điều kiện áp dụng, cách đo, biện pháp kiểm soát và ngưỡng cần đánh giá lại | Một worker chỉ xử lý được một số lượng tác vụ đồng thời đã được xác minh trong kiểm thử |
| Trường hợp chưa hỗ trợ (unsupported use case) | Nhu cầu hoặc cách sử dụng nằm ngoài phạm vi dịch vụ hiện đáp ứng hoặc đã được xác minh | Mô tả rõ hành vi không được bảo đảm, lý do, phương án thay thế nếu có và điều kiện xem xét hỗ trợ | Dịch vụ chưa hỗ trợ xử lý đồng bộ các tệp vượt kích thước đã công bố |
| Vấn đề đã biết (known issue) | Hành vi sai hoặc khiếm khuyết đã được xác nhận trong một điều kiện cụ thể | Ghi tác động, điều kiện tái hiện, cách giảm thiểu, người xử lý và trạng thái sửa | Một truy vấn báo cáo có thể trả kết quả chậm khi dữ liệu vượt một ngưỡng nhất định |
| Phụ thuộc (dependency) | Thành phần, nhóm hoặc nhà cung cấp mà dịch vụ cần để thực hiện chức năng hay duy trì vận hành | Ghi chủ sở hữu, hợp đồng hoặc cam kết liên quan, chế độ lỗi và cách ứng phó | API cần dịch vụ định danh, cơ sở dữ liệu và cổng thanh toán của bên thứ ba |

Một giả định có thể trở thành giới hạn khi được đo và xác nhận. Một trường hợp chưa hỗ trợ có thể được đưa vào lộ trình phát triển, nhưng chỉ được coi là đã hỗ trợ sau khi có triển khai và bằng chứng kiểm chứng. Một lỗi đã biết không nên bị ghi chung chung thành “giới hạn” nếu nó làm dịch vụ hoạt động sai so với cam kết.

## Vì sao phải ghi nhận rõ phạm vi dịch vụ

**Giúp quyết định phát hành đúng phạm vi.** Người duyệt cần biết release candidate được đánh giá cho loại lưu lượng, dữ liệu, khu vực, tích hợp và cách sử dụng nào. Nếu một trường hợp quan trọng nằm ngoài phạm vi đã kiểm thử, quyết định Ready không tự động bao phủ trường hợp đó.

**Làm rõ điều kiện của SLI/SLO.** SLI và SLO chỉ có ý nghĩa khi biết chúng đo hành trình nào, trong khoảng thời gian nào và dưới điều kiện tải nào. Nếu một endpoint, nhóm khách hàng hoặc phụ thuộc bị loại khỏi phép đo, ngoại lệ đó cần được công bố và có lý do.

**Tránh cam kết năng lực không có căn cứ.** Một con số tải tối đa chỉ có ý nghĩa khi gắn với cấu hình, dữ liệu, thời lượng kiểm thử, mức lỗi và cách tạo tải. Không biến kết quả của một môi trường thử nghiệm thành bảo đảm tuyệt đối cho mọi cấu hình production.

**Hỗ trợ xử lý sự cố và chuyển giao.** Khi người trực biết điều gì nằm ngoài phạm vi hỗ trợ, họ có thể phân loại yêu cầu đúng hơn, nhận diện việc sử dụng sai điều kiện và chuyển vấn đề đến nhóm phù hợp. Hồ sơ cũng giúp support giải thích giới hạn cho người dùng bằng thông tin thống nhất.

**Quản lý rủi ro thay đổi.** Khi một giả định không còn đúng, nhóm có thể xác định những quyết định kiến trúc, cảnh báo, năng lực hoặc kế hoạch khôi phục nào bị ảnh hưởng và cần đánh giá lại.

## Cấu trúc tối thiểu của một service profile

Hồ sơ nên được đặt ở nơi các nhóm liên quan có thể tìm thấy, có người sở hữu và có lịch sử thay đổi. Cấu trúc có thể thay đổi theo tổ chức, nhưng cần trả lời được các nhóm câu hỏi sau.

### 1. Nhận diện và mục đích dịch vụ

Ghi tên dịch vụ, mã định danh nếu có, mô tả ngắn, service owner, nhóm phát triển, nhóm vận hành, kênh hỗ trợ và các hệ thống liên quan. Mô tả mục đích bằng hành trình hoặc kết quả mà người dùng cần đạt được, không chỉ bằng tên công nghệ.

Phần này nên chỉ ra:

- Đối tượng sử dụng và nhóm người dùng chính.
- Chức năng hoặc hành trình nghiệp vụ quan trọng.
- Môi trường và khu vực triển khai được hỗ trợ.
- Mức độ quan trọng và tác động dự kiến khi dịch vụ gián đoạn.
- Giờ hỗ trợ, mô hình trực và đầu mối escalation.
- Các dịch vụ, nhà cung cấp và nhóm nội bộ mà dịch vụ phụ thuộc.

Nếu dịch vụ có nhiều thành phần hoặc nhiều mức hỗ trợ, cần nêu rõ thành phần nào thuộc phạm vi của service owner và thành phần nào do đội khác quản lý. Tránh để người đọc suy đoán trách nhiệm chỉ từ sơ đồ kiến trúc.

### 2. Phạm vi sử dụng được hỗ trợ

Mô tả những điều kiện mà dịch vụ được thiết kế và đã được xác minh để đáp ứng. Phạm vi có thể bao gồm loại yêu cầu, giao thức, phiên bản client, kích thước dữ liệu, khu vực, hình thức xác thực, kiểu tích hợp, mức đồng thời hoặc thời gian lưu giữ.

Với mỗi điều kiện quan trọng, hãy phân biệt:

- **Được hỗ trợ và đã xác minh:** có kiểm thử hoặc bằng chứng vận hành phù hợp.
- **Được hỗ trợ có điều kiện:** chỉ áp dụng khi thỏa điều kiện cụ thể, chẳng hạn giới hạn kích thước, cấu hình hoặc cách gọi.
- **Đang thử nghiệm:** có thể sử dụng trong môi trường hoặc nhóm người dùng giới hạn, nhưng chưa phải cam kết production.
- **Chưa hỗ trợ:** nằm ngoài phạm vi cam kết hiện tại.

Không nên dùng từ “hỗ trợ” nếu nhóm chưa xác định cách kiểm tra và tiêu chí đạt. Với dịch vụ quan trọng, phạm vi hỗ trợ cần được phản ánh trong kiểm thử chấp nhận, tài liệu người dùng và tiêu chí phát hành.

### 3. Giả định và cách xác minh

Giả định cần được ghi thành từng mục có thể theo dõi. Một câu như “lưu lượng sẽ ổn định” không đủ để quản lý. Hãy mô tả giả định thành điều kiện có thể quan sát hoặc kiểm chứng, ví dụ “tỷ lệ yêu cầu trong giờ cao điểm không vượt mô hình tải đã dùng trong kiểm thử” và nêu nguồn dữ liệu sẽ xác nhận.

Mỗi giả định nên có các trường sau:

| Trường | Câu hỏi cần trả lời |
|---|---|
| ID và mô tả | Chính xác nhóm đang giả định điều gì? |
| Cơ sở | Giả định đến từ yêu cầu, dữ liệu lịch sử, hợp đồng, thiết kế hay nhận định của nhóm? |
| Phạm vi | Thành phần, môi trường, người dùng hoặc hành trình nào bị ảnh hưởng? |
| Mức tin cậy | Đã được xác minh, có bằng chứng một phần hay mới là nhận định? |
| Cách xác minh | Cần thử nghiệm, đo telemetry, xác nhận từ nhà cung cấp hay rà soát hợp đồng nào? |
| Người phụ trách và hạn | Ai chịu trách nhiệm xác minh và khi nào phải hoàn tất? |
| Hậu quả nếu sai | Ảnh hưởng đến SLO, bảo mật, dữ liệu, năng lực, khôi phục hoặc phát hành ra sao? |
| Trạng thái | Mở, đang xác minh, đã xác nhận, không còn đúng hoặc được chấp nhận có điều kiện? |

Ưu tiên xác minh các giả định có thể làm thay đổi quyết định phát hành hoặc gây ảnh hưởng lớn đến người dùng. Một giả định ít rủi ro có thể được chấp nhận tạm thời nếu có người chịu trách nhiệm và thời điểm xem xét lại. Giả định liên quan đến bảo vệ dữ liệu, quyền truy cập, khôi phục hoặc khả năng phát hiện sự cố cần bằng chứng chặt chẽ hơn.

### 4. Giới hạn kỹ thuật và vận hành

Giới hạn có thể đến từ kiến trúc, cấu hình, nền tảng, hợp đồng dịch vụ, quy trình hoặc năng lực của đội ngũ. Hãy ghi giá trị đo được và điều kiện tạo ra giá trị đó. Nếu chưa có phép đo, ghi rõ giới hạn đang là ước lượng và kế hoạch kiểm chứng.

Những nhóm giới hạn thường cần xem xét:

- **Năng lực và hiệu năng:** thông lượng, số kết nối, mức đồng thời, độ trễ, kích thước payload, thời gian xử lý, dung lượng lưu trữ, tốc độ tăng dữ liệu và giới hạn tài nguyên.
- **Khả năng sẵn sàng:** phụ thuộc đơn điểm, vùng triển khai, cửa sổ bảo trì, thời gian phát hiện lỗi, khả năng failover và các điều kiện ảnh hưởng SLO.
- **Dữ liệu:** loại dữ liệu được phép xử lý, kích thước, định dạng, tính nhất quán, thời gian lưu, thời gian khôi phục và yêu cầu xóa.
- **Bảo mật:** cơ chế xác thực được hỗ trợ, quyền tối đa, giới hạn mạng, cách quản lý bí mật, yêu cầu mã hóa và những thao tác bị cấm.
- **Tích hợp:** phiên bản giao thức, quota của nhà cung cấp, timeout, giới hạn retry, tốc độ gọi API và chế độ hoạt động khi phụ thuộc không khả dụng.
- **Vận hành:** khung giờ hỗ trợ, thời gian phản hồi mục tiêu, khả năng trực, thời gian bảo trì, quy trình thay đổi và những thao tác cần người phê duyệt.

Không ghi một con số tách rời khỏi điều kiện đo. Ví dụ, kết quả “đạt 500 yêu cầu/giây” cần đi kèm cấu hình máy, số instance, loại yêu cầu, kích thước dữ liệu, thời lượng, độ trễ phân vị, tỷ lệ lỗi và tình trạng các phụ thuộc. Người đọc phải biết kết quả đó có thể áp dụng cho cấu hình production nào.

### 5. Trường hợp chưa hỗ trợ và cách xử lý

Liệt kê cụ thể những tình huống dịch vụ chưa đáp ứng hoặc chưa được xác minh. Tránh các câu mơ hồ như “không hỗ trợ tải lớn” hay “không hỗ trợ tích hợp phức tạp”. Hãy nêu điều kiện nhận diện được, ví dụ loại giao thức, phiên bản, kích thước, vùng, kiểu dữ liệu hoặc hành vi.

Mỗi trường hợp nên có:

- Mô tả cách sử dụng hoặc nhu cầu nằm ngoài phạm vi.
- Lý do chưa hỗ trợ: thiếu năng lực kỹ thuật, chưa có kiểm thử, phụ thuộc bên ngoài, rủi ro bảo mật hay chưa nằm trong cam kết sản phẩm.
- Hành vi dự kiến nếu người dùng vẫn thử sử dụng; chỉ mô tả điều đã biết, không phỏng đoán.
- Tác động đến dữ liệu, bảo mật, độ tin cậy và hỗ trợ vận hành.
- Cách xử lý hoặc phương án thay thế đã được chấp thuận, nếu có.
- Chủ sở hữu quyết định, điều kiện xem xét lại và trạng thái.

Nếu trường hợp chưa hỗ trợ có thể làm phát sinh sự cố nghiêm trọng, cần đưa nó vào kiểm soát kỹ thuật hoặc quy trình tiếp nhận, chẳng hạn từ chối yêu cầu không hợp lệ, giới hạn quyền, cảnh báo hoặc hướng dẫn người dùng. Chỉ ghi trong tài liệu mà không có cách phát hiện hay ngăn chặn có thể không đủ để kiểm soát rủi ro.

### 6. Phụ thuộc, giả định bên ngoài và chế độ lỗi

Với mỗi phụ thuộc quan trọng, ghi tên thành phần hoặc nhà cung cấp, chức năng phụ thuộc, chủ sở hữu, cách kết nối, cam kết dịch vụ có liên quan và điều gì xảy ra khi phụ thuộc chậm, lỗi hoặc không khả dụng.

Hãy làm rõ dịch vụ có thể tiếp tục hoạt động ở chế độ suy giảm hay không, yêu cầu nào phải từ chối, dữ liệu có được xếp hàng hay không và cách khôi phục sau khi phụ thuộc trở lại. Nếu dịch vụ dựa vào quota hoặc giới hạn của nhà cung cấp, ghi nguồn thông tin, cơ chế theo dõi và cách ứng phó khi quota thay đổi.

Một phụ thuộc không có chủ sở hữu rõ ràng hoặc không có phương án ứng phó khi lỗi là một rủi ro vận hành cần được đưa vào ORR. Hồ sơ không cần sao chép toàn bộ sơ đồ kiến trúc, nhưng phải cung cấp đủ liên kết hoặc định danh để người đánh giá tìm được thông tin chi tiết.

### 7. Quan hệ với SLI/SLO, cảnh báo và phục hồi

Hồ sơ cần chỉ rõ SLI/SLO nào áp dụng cho phạm vi dịch vụ được mô tả. Nêu hành trình người dùng được đo, nguồn dữ liệu, cửa sổ đo, ngoại lệ và cách xử lý khi dịch vụ hoạt động ngoài phạm vi hỗ trợ. Không loại trừ lưu lượng lỗi hoặc người dùng có vấn đề chỉ để làm đẹp chỉ số.

Với cảnh báo, ghi những điều kiện quan trọng có thể phát hiện được, nhóm nhận cảnh báo và runbook tương ứng. Nếu một giới hạn có thể bị vượt, cần biết telemetry nào cho thấy xu hướng tiến gần giới hạn, ngưỡng nào yêu cầu hành động và ai chịu trách nhiệm.

Với dữ liệu và phục hồi, ghi phạm vi backup, các giả định về tính toàn vẹn, điều kiện restore và những trường hợp chưa có quy trình khôi phục. Nếu RTO hoặc RPO chỉ đạt được trong một cấu hình hay vùng cụ thể, cần nêu rõ điều kiện đó. Một kế hoạch chưa từng được diễn tập phải được đánh dấu là chưa xác minh.

## Mẫu ghi nhận có thể dùng trong hồ sơ

Các bảng sau là mẫu cấu trúc. Giá trị ví dụ chỉ minh họa cách ghi, không phải cam kết hay số liệu thực của một dịch vụ cụ thể.

### Bảng giả định

| ID | Giả định | Cơ sở và phạm vi | Cách xác minh | Chủ sở hữu / hạn | Hậu quả nếu sai | Trạng thái |
|---|---|---|---|---|---|---|
| A-01 | Lưu lượng giờ cao điểm nằm trong mô hình tải đã kiểm thử | Dữ liệu dự báo của hành trình API chính | Đối chiếu telemetry sau rollout và chạy lại kiểm thử tải khi lưu lượng thay đổi | Service owner / trước khi mở rộng rollout | Độ trễ tăng, lỗi tăng, SLO có thể bị vi phạm | Cần xác minh |
| A-02 | Nhà cung cấp định danh duy trì quota đủ cho lưu lượng dự kiến | Thông tin quota và hợp đồng hiện hành | Xác nhận quota, thiết lập cảnh báo mức sử dụng và kiểm tra giới hạn trong thử nghiệm | Owner tích hợp / trước phát hành | Người dùng không thể xác thực hoặc bị giới hạn truy cập | Đang xác minh |

### Bảng giới hạn và trường hợp chưa hỗ trợ

| ID | Loại | Điều kiện hoặc ranh giới | Bằng chứng / mức xác minh | Tác động | Cách xử lý và điều kiện xem xét lại |
|---|---|---|---|---|---|
| L-01 | Giới hạn | Một cấu hình triển khai chỉ được xác minh ở mức tải đã ghi trong báo cáo kiểm thử | Báo cáo kiểm thử tải gắn với phiên bản và cấu hình cụ thể | Không thể suy rộng kết quả sang cấu hình khác | Kiểm thử lại khi thay đổi cấu hình hoặc dự báo tải vượt phạm vi |
| U-01 | Chưa hỗ trợ | Một loại tích hợp chưa được kiểm thử hoặc chưa có hợp đồng hỗ trợ | Chưa có bằng chứng tương thích | Có thể không hoạt động hoặc không được hỗ trợ khi xảy ra lỗi | Dùng phương án tích hợp đã được duyệt; mở đánh giá khi có yêu cầu và kế hoạch kiểm thử |

### Bản ghi giả định dạng YAML

Ví dụ dưới đây minh họa cách lưu một giả định riêng lẻ trong hệ thống quản lý tài liệu. Tổ chức có thể điều chỉnh tên trường theo công cụ đang sử dụng, nhưng cần giữ đủ thông tin để truy vết.

```yaml
id: A-03
description: "Lưu lượng đỉnh nằm trong dải đã dùng để kiểm thử năng lực"
scope:
  service: "example-api"
  environment: "production"
basis: "Dự báo lưu lượng được nhóm sản phẩm cung cấp"
confidence: "partial"
verification:
  method: "Đối chiếu telemetry và chạy kiểm thử tải"
  owner: "service-owner"
  due_date: "YYYY-MM-DD"
impact_if_false:
  - "Độ trễ tăng"
  - "Tỷ lệ lỗi có thể làm vi phạm SLO"
status: "open"
last_reviewed: "YYYY-MM-DD"
```

Ngày tháng và định danh trong ví dụ là giá trị thay thế. Khi áp dụng, phải điền dữ liệu thực và liên kết đến bằng chứng có thể truy cập.

## Cách xác minh và quản lý vòng đời thông tin

Ghi một giả định vào hồ sơ mới chỉ là bước đầu. Nhóm cần lập kế hoạch biến nó thành thông tin đã được xác minh hoặc quyết định chấp nhận có điều kiện.

**Xác định phương pháp phù hợp.** Giả định về năng lực cần dữ liệu tải hoặc kiểm thử; giả định về quota cần xác nhận từ nhà cung cấp và theo dõi mức sử dụng; giả định về khôi phục cần thực hiện restore; giả định về quyền truy cập cần kiểm tra cấu hình và thử truy cập; giả định về trách nhiệm hỗ trợ cần xác nhận từ nhóm nhận bàn giao.

**Gắn bằng chứng với phiên bản và điều kiện.** Lưu liên kết đến kết quả kiểm thử, dashboard, hợp đồng, quyết định kiến trúc hoặc biên bản diễn tập. Ghi phiên bản dịch vụ, cấu hình, môi trường và thời điểm tạo bằng chứng. Bằng chứng từ phiên bản cũ có thể vẫn hữu ích nhưng không mặc nhiên xác nhận phiên bản mới.

**Theo dõi trạng thái và thời hạn.** Một mục có thể ở trạng thái mở, đang xác minh, đã xác nhận, được chấp nhận có điều kiện, không còn đúng hoặc đã đóng. Mỗi mục chưa đóng phải có người phụ trách và ngày xem xét. Nếu thời hạn trôi qua mà chưa có bằng chứng, cần nâng mức rủi ro hoặc đưa ra quyết định mới thay vì để mục đó tồn tại vô thời hạn.

**Rà soát khi có thay đổi.** Cập nhật hồ sơ khi thay đổi kiến trúc, cấu hình, lưu lượng, loại dữ liệu, nhà cung cấp, khu vực triển khai, SLO, RTO/RPO, cách trực hoặc phạm vi hỗ trợ. Sau sự cố nghiêm trọng hay diễn tập thất bại, đối chiếu lại giả định liên quan để tìm điều cần sửa.

**Lưu lịch sử quyết định.** Khi một giới hạn được thay đổi hoặc một trường hợp chưa hỗ trợ được đưa vào phạm vi, ghi ngày hiệu lực, người phê duyệt, phiên bản áp dụng và bằng chứng xác nhận. Không xóa lịch sử theo cách khiến người vận hành không thể biết một release cũ đã được đánh giá với điều kiện nào.

## Sử dụng service profile trong Operational Readiness Review

Trước ORR, service owner nên cung cấp hồ sơ ở trạng thái hiện hành và chỉ ra các mục có thể ảnh hưởng đến release candidate. Người đánh giá không cần đọc mọi chi tiết theo thứ tự; họ nên tập trung vào các giả định và giới hạn có liên quan đến thay đổi sắp phát hành, mức độ quan trọng và các rủi ro đã biết.

Trong buổi review, có thể lần lượt đặt các câu hỏi:

1. Phạm vi được đánh giá có khớp với cách dịch vụ sẽ được sử dụng sau phát hành không?
2. Có giả định quan trọng nào chưa được xác minh nhưng có thể làm thay đổi quyết định go/no-go không?
3. Giới hạn năng lực, dữ liệu, bảo mật và phụ thuộc có được đo hoặc kiểm soát trong production không?
4. Trường hợp chưa hỗ trợ có thể bị gọi nhầm hoặc sử dụng ngoài ý muốn không? Có cơ chế từ chối, cảnh báo hay hướng dẫn thay thế phù hợp không?
5. Người trực có biết cách nhận diện khi dịch vụ tiến gần giới hạn và tìm runbook để xử lý không?
6. Các rủi ro còn lại có người chấp nhận đúng thẩm quyền, thời hạn và điều kiện đánh giá lại không?

Hồ sơ có thể dẫn đến ba kết quả khác nhau:

- **Đủ bằng chứng trong phạm vi:** giả định quan trọng đã được xác minh, giới hạn có kiểm soát và trường hợp chưa hỗ trợ được công bố, ngăn chặn hoặc xử lý phù hợp. ORR có thể tiếp tục xem xét các tiêu chí còn lại.
- **Có điều kiện:** còn giả định hoặc giới hạn chưa được giải quyết nhưng rủi ro đã được đánh giá, có người chấp nhận, biện pháp bù đắp, phạm vi phát hành và hạn xử lý rõ ràng. Có thể cần giới hạn rollout hoặc tăng cường giám sát.
- **Chưa sẵn sàng:** thiếu thông tin về chủ sở hữu, có rủi ro nghiêm trọng chưa được kiểm soát, phạm vi thực tế vượt quá bằng chứng, hoặc không có cách phát hiện và ứng phó với một giới hạn quan trọng. Cần bổ sung bằng chứng hay kiểm soát trước khi phát hành.

Không nên cho phép một mục “đang xác minh” tự động chuyển thành đạt khi đến ngày phát hành. Người quyết định cần hiểu mức độ bất định và hậu quả nếu giả định sai. Các rủi ro ảnh hưởng đến an toàn dữ liệu, quyền truy cập, khả năng khôi phục hoặc phát hiện sự cố cần được xử lý theo tiêu chí chặn phát hành của tổ chức.

## Ví dụ: hồ sơ cho một API xử lý yêu cầu

Giả sử một nhóm xây dựng API tiếp nhận yêu cầu từ ứng dụng khách và chuyển một phần công việc đến dịch vụ bên ngoài. Đây là ví dụ giả định để minh họa cách ghi hồ sơ; không đại diện cho cấu hình hay cam kết của một hệ thống thực tế.

**Phạm vi được hỗ trợ:** API nhận các yêu cầu theo schema và cơ chế xác thực đã công bố, triển khai trong những môi trường được tổ chức phê duyệt. Các hành trình chính có metric về tỷ lệ thành công và độ trễ. Các phiên bản client được hỗ trợ phải được liệt kê và kiểm thử tương thích.

**Giả định cần xác minh:** lưu lượng đỉnh dự kiến không vượt dải tải đã kiểm thử; nhà cung cấp bên ngoài có quota đủ; dữ liệu gửi đến có kích thước và định dạng phù hợp; nhóm trực có quyền truy cập dashboard và công cụ xử lý sự cố. Mỗi giả định có một phương pháp kiểm chứng và người chịu trách nhiệm.

**Giới hạn đã biết:** một số yêu cầu phụ thuộc vào tốc độ xử lý và quota của nhà cung cấp; độ trễ đầu cuối có thể tăng khi phụ thuộc chậm. Giới hạn này cần được đo bằng telemetry, kiểm soát timeout và retry, đồng thời cảnh báo khi tỷ lệ lỗi phụ thuộc tăng.

**Trường hợp chưa hỗ trợ:** một giao thức tích hợp chưa được kiểm thử và một kiểu payload chưa nằm trong schema công bố. API cần từ chối hoặc xử lý theo hợp đồng lỗi đã định nghĩa; người dùng được hướng dẫn dùng giao thức và schema được hỗ trợ. Nhóm không nên âm thầm chuyển đổi dữ liệu theo cách chưa được kiểm chứng.

**Tác động đến ORR:** nhóm đánh giá xem kiểm thử tải có đại diện cho lưu lượng dự kiến, quota có được xác nhận, cảnh báo phụ thuộc có định tuyến đến ca trực và runbook có hướng dẫn xử lý timeout hay không. Nếu chưa có cách kiểm soát khi quota cạn, đó có thể là rủi ro chặn phát hành hoặc cần giới hạn rollout với quyết định chấp nhận rõ ràng.

Sau phát hành, nếu telemetry cho thấy lưu lượng thực tế vượt giả định hoặc nhà cung cấp thay đổi quota, service owner cập nhật hồ sơ, đánh giá ảnh hưởng đến SLO và năng lực, rồi quyết định mở rộng, giới hạn lưu lượng hoặc thay đổi phương án tích hợp. Hồ sơ vì thế phản ánh trạng thái hiện tại và hỗ trợ quyết định vận hành tiếp theo.

## Những lỗi thường gặp khi ghi hồ sơ

- **Ghi giả định như sự thật:** người đọc không biết nội dung nào đã được đo và nội dung nào mới là dự báo. Hãy đánh dấu mức tin cậy và cách xác minh.
- **Dùng giới hạn không có điều kiện đo:** một con số năng lực không kèm cấu hình, loại tải và tỷ lệ lỗi dễ bị hiểu thành cam kết chung. Hãy ghi bối cảnh và bằng chứng.
- **Mô tả trường hợp chưa hỗ trợ quá mơ hồ:** support và người dùng không biết trường hợp nào bị loại trừ. Hãy mô tả bằng điều kiện có thể nhận diện và nêu hành vi dự kiến.
- **Không chỉ định chủ sở hữu:** các mục tồn đọng không có người theo dõi và thường bị bỏ quên. Mỗi mục cần một người chịu trách nhiệm và hạn xem xét.
- **Không cập nhật sau thay đổi:** hồ sơ cũ có thể dẫn người đánh giá đến quyết định sai. Hãy kích hoạt rà soát theo thay đổi và lưu lịch sử.
- **Chỉ lưu tài liệu mà không có kiểm soát:** một giới hạn quan trọng cần được phát hiện hoặc ngăn chặn bằng cấu hình, telemetry, kiểm thử hay quy trình. Tài liệu là một phần của kiểm soát, không phải toàn bộ kiểm soát.
- **Đưa mọi ngoại lệ vào trạng thái chấp nhận:** chấp nhận có điều kiện cần người có thẩm quyền, phạm vi, biện pháp giảm thiểu và thời hạn. Không để ngoại lệ trở thành cam kết vô thời hạn.

Service profile có giá trị khi người phát triển, người vận hành và người ra quyết định đều hiểu dịch vụ hoạt động trong phạm vi nào, điều gì vẫn còn là giả định và những trường hợp nào chưa được hỗ trợ. Khi các thông tin đó gắn với bằng chứng, chủ sở hữu và thời điểm xem xét lại, hồ sơ trở thành cơ sở đáng tin cậy cho ORR, phát hành và bàn giao vận hành.
