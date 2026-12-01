# Xác định dữ liệu có thẩm quyền và các bản chiếu phục vụ giao diện

Internal Developer Platform (IDP) thường tổng hợp thông tin từ nhiều hệ thống: service catalog, hệ thống quản lý mã nguồn, nhà cung cấp hạ tầng, pipeline triển khai, nền tảng quan sát, hệ thống danh tính và công cụ quản lý chi phí. Lập trình viên cần xem những thông tin này cùng nhau để hiểu một dịch vụ thuộc về ai, đang chạy ở đâu, dùng tài nguyên nào, có tuân thủ chính sách hay không và cần làm gì tiếp theo.

Thách thức kiến trúc là mỗi hệ thống chỉ có thẩm quyền đối với một phần dữ liệu. Nếu IDP sao chép mọi dữ liệu vào một cơ sở dữ liệu rồi cho các màn hình tự sửa, thông tin dễ lệch khỏi hệ thống tạo ra nó. Nếu giao diện phải gọi đồng thời quá nhiều hệ thống, trải nghiệm sẽ chậm và dễ hỏng khi một nguồn tạm thời không khả dụng. Một cách tiếp cận cân bằng là xác định nguồn có thẩm quyền cho từng nhóm dữ liệu, sau đó xây dựng các bản chiếu (projection) được tối ưu cho nhu cầu đọc của giao diện.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, mô hình này giúp service catalog trình bày một bức tranh thống nhất về dịch vụ trong khi vẫn giữ trách nhiệm cập nhật tại đúng hệ thống sở hữu dữ liệu. Người dùng có thể đọc thông tin đã được tổng hợp, hiểu nguồn và độ mới của thông tin, còn các thao tác thay đổi được gửi tới API hoặc quy trình có thẩm quyền.

## 1. Vấn đề dữ liệu trong một IDP

Một dịch vụ phần mềm có nhiều loại thông tin và chúng thường được tạo ra ở những thời điểm khác nhau. Nhóm phát triển khai báo tên và mô tả dịch vụ trong repository. Hệ thống danh tính quản lý nhóm và thành viên. Công cụ provisioning biết tài nguyên nào đã được cấp. Nền tảng triển khai biết phiên bản đang chạy. Hệ thống quan sát thu thập metric, log và trạng thái cảnh báo. Công cụ quản lý chi phí ghi nhận mức sử dụng và khoản phân bổ.

Ví dụ, trang chi tiết của `invoice-api` có thể cần hiển thị:

- Tên dịch vụ, mô tả, nhóm sở hữu và kênh liên hệ.
- Repository, template ban đầu và phiên bản runtime.
- Môi trường, phiên bản đang triển khai và trạng thái phát hành.
- Database, queue và các tài nguyên phụ thuộc.
- Trạng thái kiểm tra chính sách và các ngoại lệ còn hiệu lực.
- Dashboard, cảnh báo, runbook và chi phí vận hành.

Không có lý do để giả định tất cả dữ liệu này phải do cùng một hệ thống tạo và quản lý. Mỗi hệ thống có mô hình nghiệp vụ, quyền ghi và nhịp cập nhật riêng. Kiến trúc cần trả lời hai câu hỏi trước khi quyết định lưu dữ liệu ở đâu:

1. Hệ thống nào có thẩm quyền tạo hoặc thay đổi giá trị này?
2. Giao diện cần dữ liệu ở dạng nào để phục vụ tác vụ của người dùng?

Câu hỏi thứ nhất xác định nguồn có thẩm quyền. Câu hỏi thứ hai xác định bản chiếu hoặc mô hình đọc. Tách hai trách nhiệm này giúp IDP vừa tổng hợp được thông tin, vừa tránh tạo ra nhiều nơi cùng tuyên bố sở hữu một giá trị.

## 2. Dữ liệu có thẩm quyền và nguồn có thẩm quyền

### 2.1. Định nghĩa

**Dữ liệu có thẩm quyền (authoritative data)** là dữ liệu mà một hệ thống hoặc chủ thể được chỉ định chịu trách nhiệm duy trì tính đúng đắn theo quy tắc nghiệp vụ. Hệ thống có thẩm quyền là nơi các thay đổi chính thức được xác thực và ghi nhận. Tùy lĩnh vực, hệ thống đó có thể được gọi là system of record, source of truth hoặc authoritative source.

Ví dụ:

- Hệ thống danh tính của tổ chức có thẩm quyền về nhóm, thành viên và trạng thái tài khoản.
- Hệ thống quản lý mã nguồn có thẩm quyền về repository, nhánh và lịch sử commit.
- Hệ thống provisioning có thẩm quyền về trạng thái cấp phát tài nguyên.
- Nền tảng triển khai có thẩm quyền về lần triển khai và phiên bản thực tế đang chạy.
- Service catalog có thể có thẩm quyền về mô tả dịch vụ, phân loại, tài liệu và thông tin liên hệ do chủ sở hữu khai báo.

**Nguồn có thẩm quyền (authoritative source)** là hệ thống hoặc quy trình mà IDP tin cậy để lấy giá trị chính thức của một thuộc tính. Nguồn này không nhất thiết là một cơ sở dữ liệu duy nhất. Có thể có nhiều nguồn có thẩm quyền trong cùng một bản ghi dịch vụ, mỗi nguồn sở hữu một nhóm thuộc tính khác nhau.

### 2.2. Thẩm quyền thuộc về thuộc tính hoặc miền dữ liệu

Không nên gán thẩm quyền chung chung cho toàn bộ một đối tượng như “service”. Một đối tượng dịch vụ thường tổng hợp nhiều miền dữ liệu. Service catalog có thể sở hữu tên hiển thị và mô tả; identity provider sở hữu thông tin nhóm; hệ thống triển khai sở hữu trạng thái runtime. Do đó, cần xác định thẩm quyền ở mức thuộc tính hoặc nhóm thuộc tính.

| Thuộc tính | Nguồn có thẩm quyền có thể dùng | Vì sao nguồn đó có thẩm quyền |
|---|---|---|
| Định danh dịch vụ | Registry hoặc service catalog | Cấp ID ổn định và kiểm soát tính duy nhất |
| Mô tả và tài liệu | Service catalog hoặc tệp metadata trong repository theo quy ước | Chủ sở hữu dịch vụ cập nhật nội dung mô tả |
| Nhóm sở hữu | Hệ thống danh tính hoặc directory nhóm | Quản lý nhóm và trạng thái thành viên |
| Repository URL | Hệ thống quản lý mã nguồn | Biết repository tồn tại, quyền và trạng thái của nó |
| Trạng thái triển khai | Nền tảng triển khai hoặc orchestrator | Ghi nhận trạng thái release và workload thực tế |
| Tài nguyên được cấp | Hệ thống provisioning hoặc inventory | Theo dõi tài nguyên được tạo và vòng đời của chúng |
| Trạng thái tuân thủ | Bộ máy đánh giá chính sách hoặc hệ thống governance | Tạo kết quả đánh giá theo phiên bản chính sách |
| Metric và cảnh báo | Nền tảng observability | Thu thập dữ liệu vận hành và trạng thái cảnh báo |
| Chi phí | Hệ thống billing hoặc cost management | Tập hợp mức sử dụng, giá và quy tắc phân bổ |

Đây là cách phân công minh họa. Trong một tổ chức cụ thể, service catalog có thể là nơi có thẩm quyền cho một số trường nhưng chỉ là nơi tổng hợp cho trường khác. Điều quan trọng là quyết định được ghi lại rõ ràng và mọi luồng ghi đều tuân theo quyết định đó.

### 2.3. Một thuộc tính chỉ nên có một nơi quyết định chính thức

Nếu hai hệ thống đều cho phép cập nhật cùng một thuộc tính mà không có quy tắc phân xử, dữ liệu sẽ có nguy cơ xung đột. Chẳng hạn, nhóm sở hữu dịch vụ được sửa trong catalog nhưng cũng được đồng bộ từ directory nhóm hoặc repository metadata. Khi hai giá trị khác nhau, giao diện không thể tự biết giá trị nào đúng.

Hãy chỉ định một nơi nhận lệnh thay đổi chính thức. Các hệ thống khác có thể lưu bản sao để đọc, tìm kiếm hoặc phân tích, nhưng cần thể hiện rõ bản sao đó được tạo từ nguồn nào và cập nhật theo cơ chế nào. Nếu cần nhiều kênh chỉnh sửa, chúng phải gọi chung API hoặc quy trình của miền dữ liệu có thẩm quyền.

## 3. Bản chiếu phục vụ giao diện là gì?

**Bản chiếu (projection)** là một biểu diễn dữ liệu được tạo từ một hoặc nhiều nguồn có thẩm quyền để phục vụ một mục đích đọc cụ thể. Bản chiếu có thể được lưu dưới dạng bảng đã tổng hợp, tài liệu JSON, chỉ mục tìm kiếm, cache hoặc mô hình đọc chuyên biệt.

Một bản chiếu có thể:

- Chọn những trường cần thiết từ nhiều nguồn.
- Đổi tên hoặc chuẩn hóa trường theo mô hình chung của IDP.
- Kết hợp dữ liệu theo service ID hoặc định danh liên kết.
- Tính giá trị tổng hợp như số lượng tài nguyên hoặc số cảnh báo đang mở.
- Tổ chức dữ liệu theo cách phù hợp với màn hình, bộ lọc và tìm kiếm.
- Lưu dấu thời gian, nguồn và trạng thái đồng bộ để giao diện giải thích độ mới.

Bản chiếu thường được tối ưu cho truy vấn đọc. Nó không tự trở thành nguồn có thẩm quyền chỉ vì giao diện sử dụng nó thường xuyên hoặc vì nó chứa bản ghi đầy đủ hơn. Nếu người dùng muốn thay đổi một trường, thao tác cần được gửi tới nguồn có thẩm quyền hoặc workflow được chỉ định. Sau khi thay đổi thành công, bản chiếu sẽ được cập nhật qua sự kiện, đồng bộ định kỳ hoặc cơ chế phù hợp khác.

### 3.1. Phân biệt các dạng lưu trữ

| Khái niệm | Mục đích | Có phải nguồn có thẩm quyền không? |
|---|---|---|
| System of record | Ghi nhận thay đổi chính thức cho một miền dữ liệu | Có, trong phạm vi miền được giao |
| Projection / read model | Tổ chức dữ liệu để đọc và truy vấn | Thông thường không |
| Cache | Giảm thời gian truy cập và tải cho nguồn | Không; có thể hết hạn hoặc bị làm mới |
| Search index | Hỗ trợ tìm kiếm, lọc và xếp hạng | Không; được tái tạo từ nguồn khác |
| Data warehouse | Phân tích lịch sử và tổng hợp trên nhiều miền | Không thay thế quyền ghi của hệ thống nghiệp vụ |
| Backup hoặc archive | Khôi phục hoặc lưu giữ dữ liệu | Không phải nơi chỉnh sửa dữ liệu đang hoạt động |

Một bản chiếu có thể được lưu bền vững và tồn tại lâu dài. Tính bền vững không làm thay đổi vai trò của nó: nguồn có thẩm quyền vẫn là nơi quyết định giá trị chính thức.

## 4. Kiến trúc đọc và ghi

Một thiết kế phổ biến là tách đường ghi (write path) khỏi đường đọc (read path). Khi người dùng cập nhật dữ liệu, lệnh được gửi tới hệ thống có thẩm quyền. Khi người dùng mở trang, giao diện đọc từ một hoặc nhiều mô hình đọc đã được tổng hợp.

```mermaid
flowchart LR
    U[Người dùng] --> UI[Portal / CLI]
    UI --> CMD[Command API]
    CMD --> OWN[Hệ thống có thẩm quyền]
    OWN --> EVT[Domain event]
    EVT --> SYNC[Projection consumer]
    SYNC --> READ[Read model / Search index]
    READ --> UI
    SRC1[Identity provider] --> EVT
    SRC2[Provisioning] --> EVT
    SRC3[Deployment platform] --> EVT
    SRC4[Policy engine] --> EVT
```

Luồng này có thể diễn ra như sau:

1. Người dùng gửi yêu cầu thay đổi qua portal hoặc CLI.
2. Command API xác thực danh tính, quyền và dữ liệu đầu vào.
3. Hệ thống có thẩm quyền kiểm tra quy tắc nghiệp vụ và ghi thay đổi.
4. Hệ thống phát sự kiện mô tả thay đổi đã được chấp nhận.
5. Projection consumer nhận sự kiện, cập nhật mô hình đọc.
6. Giao diện truy vấn mô hình đọc và hiển thị trạng thái mới cùng thông tin độ mới.

Đường đọc không cần gọi tất cả nguồn nghiệp vụ mỗi khi mở trang. Nó có thể lấy dữ liệu đã tổng hợp, giúp truy vấn nhanh và giảm phụ thuộc đồng thời. Đường ghi vẫn đi qua hệ thống có thẩm quyền để bảo đảm quy tắc nghiệp vụ được áp dụng tại nơi sở hữu dữ liệu.

Mô hình này gần với CQRS (Command Query Responsibility Segregation): tách trách nhiệm xử lý lệnh thay đổi khỏi trách nhiệm phục vụ truy vấn. Không bắt buộc mọi IDP phải triển khai CQRS đầy đủ hoặc dùng event streaming. Có thể bắt đầu với API và đồng bộ định kỳ; chỉ cần chọn mức độ phức tạp phù hợp với yêu cầu về độ mới, quy mô và độ sẵn sàng.

## 5. Xác định chủ sở hữu và hợp đồng dữ liệu

Trước khi tạo projection, hãy lập danh mục dữ liệu. Mỗi trường quan trọng cần có chủ sở hữu, nguồn, quy tắc cập nhật và kỳ vọng về độ mới.

Một data contract tối thiểu nên mô tả:

- Tên thuộc tính, định nghĩa và kiểu dữ liệu.
- Định danh liên kết ổn định, chẳng hạn `service_id`.
- Nguồn có thẩm quyền và nhóm chịu trách nhiệm.
- Quyền ghi và cách yêu cầu thay đổi.
- Quy tắc xác thực, giá trị hợp lệ và ý nghĩa của giá trị rỗng.
- Sự kiện hoặc cơ chế đồng bộ được dùng.
- Tần suất cập nhật hoặc mục tiêu độ mới.
- Quy tắc xử lý xóa, lưu giữ và quyền truy cập.
- Phiên bản schema và chính sách tương thích.

Ví dụ một bản mô tả nguồn dữ liệu:

```yaml
field: owner_team
description: Nhom chiu trach nhiem ve dich vu
type: string
authoritative_source: identity-directory
write_path: identity-directory-api
projection_target: service-catalog-read-model
freshness_target: 5m
nullable: false
```

Đây là cấu trúc minh họa, không phải schema bắt buộc của một sản phẩm cụ thể. Điểm quan trọng là metadata giúp kỹ sư biết nơi cần đọc, nơi cần ghi và mức độ cập nhật được mong đợi.

### 5.1. Dùng định danh ổn định để liên kết dữ liệu

Không nên ghép dữ liệu chỉ dựa trên tên hiển thị. Tên dịch vụ, tên nhóm hoặc URL repository có thể thay đổi, viết hoa khác nhau hoặc được tái sử dụng. IDP nên dùng định danh ổn định cho dịch vụ và các thực thể liên quan, ví dụ `service_id`, `team_id`, `resource_id`.

Nếu nguồn chưa có định danh chung, cần xây dựng quy tắc ánh xạ có chủ sở hữu. Tránh tạo liên kết bằng cách đoán từ chuỗi tên vì một lần đổi tên có thể làm đứt quan hệ hoặc gắn nhầm tài nguyên.

### 5.2. Phân biệt dữ liệu khai báo và dữ liệu quan sát

Dữ liệu khai báo (desired state) mô tả điều chủ sở hữu muốn hệ thống duy trì, ví dụ cấu hình tài nguyên mong muốn hoặc phiên bản runtime được chọn. Dữ liệu quan sát (observed state) mô tả điều hệ thống thực tế đang thấy, ví dụ số replica đang chạy hoặc trạng thái triển khai hiện tại.

Hai giá trị có thể khác nhau trong một khoảng thời gian mà không phải dữ liệu bị sai. Ví dụ, cấu hình mong muốn đã tăng replica lên bốn nhưng orchestrator mới chạy được ba. Giao diện nên hiển thị cả desired và observed state khi sự khác biệt có ý nghĩa, thay vì ghi đè một giá trị lên giá trị còn lại.

## 6. Chọn cách cập nhật projection

Có ba cách phổ biến để cập nhật mô hình đọc. Chúng có thể được kết hợp theo từng miền dữ liệu.

### 6.1. Đồng bộ theo yêu cầu (synchronous read)

Giao diện gọi trực tiếp API của nguồn có thẩm quyền khi cần đọc. Cách này phù hợp với dữ liệu ít được truy cập, cần giá trị mới nhất hoặc khi chưa cần xây dựng projection riêng.

Ưu điểm là dữ liệu đến trực tiếp từ nguồn và ít có logic đồng bộ. Hạn chế là giao diện phụ thuộc độ trễ, giới hạn truy vấn và khả năng sẵn sàng của nguồn. Nếu một trang phải gọi nhiều nguồn nối tiếp, thời gian tải có thể tăng đáng kể.

Có thể dùng API aggregation hoặc backend-for-frontend để gọi song song và chuẩn hóa kết quả. Tuy nhiên, lớp tổng hợp vẫn cần timeout, giới hạn tải, xử lý nguồn không khả dụng và không nên biến thành nơi sở hữu dữ liệu mới.

### 6.2. Đồng bộ theo sự kiện (event-driven projection)

Nguồn có thẩm quyền phát sự kiện khi một thay đổi đã được ghi nhận. Consumer nhận sự kiện và cập nhật projection gần thời gian thực.

Ví dụ, khi nhóm sở hữu dịch vụ thay đổi, directory phát sự kiện `TeamMembershipChanged` hoặc sự kiện cập nhật nhóm phù hợp. Consumer cập nhật trường liên quan trong read model. Khi có triển khai mới, nền tảng triển khai phát sự kiện trạng thái và projection cập nhật phần thông tin vận hành.

Cách này phù hợp khi cần nhiều mô hình đọc, số lượng thay đổi lớn hoặc độ mới thấp. Nó đòi hỏi xử lý sự kiện lặp, thứ tự, schema, retry, quan sát consumer và khả năng phát lại dữ liệu.

### 6.3. Đồng bộ định kỳ (polling / batch sync)

Một tiến trình định kỳ đọc API hoặc export từ nguồn, so sánh với projection rồi cập nhật các thay đổi. Cách này đơn giản để triển khai với nguồn không phát sự kiện hoặc dữ liệu không cần cập nhật tức thời.

Nhược điểm là dữ liệu có thể cũ trong khoảng giữa hai lần chạy, tải truy vấn tăng và việc phân biệt bản ghi đã xóa với bản ghi tạm thời không xuất hiện trong kết quả có thể khó khăn. Cần có watermark, checkpoint hoặc cơ chế đối soát để biết lần đồng bộ nào đã hoàn thành.

### 6.4. So sánh lựa chọn

| Cách cập nhật | Độ mới thường đạt được | Độ phức tạp | Phù hợp khi |
|---|---|---|---|
| Gọi trực tiếp nguồn | Theo thời điểm truy vấn | Thấp đến trung bình | Ít nguồn, ít lượt đọc hoặc cần dữ liệu trực tiếp |
| Event-driven | Gần thời gian thực, tùy độ trễ xử lý | Trung bình đến cao | Nhiều người đọc, nhiều thay đổi hoặc cần cập nhật nhanh |
| Polling định kỳ | Theo chu kỳ đồng bộ | Thấp đến trung bình | Nguồn không có event hoặc chấp nhận dữ liệu trễ |

Không có phương án duy nhất cho mọi trường. Ví dụ, trang catalog có thể lấy mô tả từ read model, truy vấn trạng thái triển khai trực tiếp khi người dùng mở trang vận hành chuyên sâu và đồng bộ chi phí theo giờ. Hãy chọn dựa trên mục tiêu độ mới và tác động khi nguồn không khả dụng.

## 7. Nhất quán dữ liệu và độ mới của bản chiếu

Khi nguồn có thẩm quyền và projection được cập nhật riêng biệt, hệ thống thường có **nhất quán cuối cùng (eventual consistency)**. Sau khi nguồn ghi thành công, projection có thể mất vài giây hoặc vài phút mới phản ánh thay đổi.

Điều này không nhất thiết là lỗi. Nó là đặc tính của kiến trúc cần được thiết kế và giải thích. Vấn đề xuất hiện khi người dùng tin rằng giao diện đã hiển thị trạng thái mới nhất nhưng thực tế đang đọc dữ liệu cũ.

### 7.1. Đặt mục tiêu độ mới theo loại dữ liệu

Không phải mọi thuộc tính đều cần cùng một độ trễ. Một mô tả dịch vụ có thể chấp nhận cập nhật trong vài phút; trạng thái triển khai có thể cần cập nhật trong vài giây; trạng thái thu hồi quyền hoặc cảnh báo bảo mật có thể cần luồng xử lý nhanh hơn và cơ chế xác minh bổ sung.

| Loại dữ liệu | Độ mới mong muốn có thể đặt | Cách xử lý khi dữ liệu cũ |
|---|---|---|
| Mô tả, tài liệu, tag | Vài phút | Hiển thị lần cập nhật gần nhất |
| Nhóm sở hữu và liên hệ | Vài phút hoặc theo sự kiện | Hiển thị nguồn và thời điểm đồng bộ; cung cấp liên kết cập nhật |
| Trạng thái triển khai | Vài giây đến một phút tùy hệ thống | Hiển thị trạng thái đang đồng bộ hoặc thời điểm quan sát |
| Cảnh báo đang mở | Theo yêu cầu vận hành | Dùng liên kết tới hệ thống cảnh báo có thẩm quyền khi cần xác minh |
| Quyền truy cập và thu hồi | Theo cơ chế kiểm soát của hệ thống danh tính | Không dựa vào projection cũ để cấp quyền; xác thực lại tại điểm thực thi |
| Chi phí | Theo chu kỳ ingest và báo cáo | Ghi rõ kỳ dữ liệu và thời điểm cập nhật |

Các mốc thời gian trên chỉ là ví dụ để thiết kế SLO, không phải cam kết mặc định. Chủ sở hữu từng miền cần xác định độ mới phù hợp với rủi ro và khả năng kỹ thuật.

### 7.2. Hiển thị thời điểm và trạng thái đồng bộ

Một bản ghi tổng hợp nên giữ thông tin như `source_updated_at`, `projected_at`, `sync_status` hoặc `source_version`. Giao diện có thể hiển thị “Cập nhật từ nguồn lúc 10:32” hoặc “Dữ liệu đang đồng bộ; trạng thái có thể chưa phản ánh thay đổi mới nhất”.

Phải phân biệt các trạng thái:

- **Chưa có dữ liệu:** nguồn chưa cung cấp hoặc bản ghi chưa được tạo.
- **Không áp dụng:** trường không có ý nghĩa với loại dịch vụ đó.
- **Không xác định:** nguồn chưa phản hồi hoặc không đủ thông tin để kết luận.
- **Đã biết giá trị rỗng:** nguồn có thẩm quyền xác nhận không có giá trị.
- **Dữ liệu cũ:** giá trị đã tồn tại nhưng vượt mục tiêu độ mới.

Không nên biến tất cả trạng thái này thành chuỗi rỗng hoặc số 0. Ví dụ, “không có cảnh báo” khác với “không thể lấy dữ liệu cảnh báo”.

### 7.3. Read-after-write

Sau khi người dùng cập nhật một trường qua nguồn có thẩm quyền, projection có thể chưa kịp thay đổi. Giao diện nên tránh báo “đã cập nhật” dựa trên việc lệnh đã được gửi đi nếu nguồn chưa xác nhận.

Một số cách xử lý:

1. Chờ sự kiện hoặc trạng thái projection xác nhận, trong giới hạn thời gian hợp lý.
2. Trả về trạng thái “đã nhận yêu cầu, đang đồng bộ” cùng mã yêu cầu để người dùng theo dõi.
3. Hiển thị giá trị đã được nguồn xác nhận trong một vùng trạng thái tạm thời cho tới khi projection bắt kịp.
4. Cung cấp liên kết tới nguồn có thẩm quyền để xác minh nếu thao tác có ảnh hưởng quan trọng.

Không nên ghi trực tiếp vào projection để tạo cảm giác cập nhật tức thì. Làm vậy có thể khiến bản chiếu hiển thị giá trị mà nguồn chính thức chưa chấp nhận.

## 8. Thiết kế sự kiện và xử lý đồng bộ đáng tin cậy

Với mô hình event-driven, sự kiện cần mang đủ thông tin để consumer biết điều gì đã thay đổi và cách cập nhật bản chiếu. Một envelope sự kiện thường có:

- `event_id`: định danh duy nhất để phát hiện xử lý lặp.
- `event_type`: loại thay đổi, ví dụ `ServiceOwnerChanged`.
- `schema_version`: phiên bản cấu trúc dữ liệu.
- `aggregate_id`: định danh thực thể, ví dụ `service_id`.
- `occurred_at`: thời điểm thay đổi xảy ra tại nguồn.
- `sequence` hoặc version: thứ tự hoặc phiên bản trong phạm vi thực thể nếu nguồn cung cấp.
- `correlation_id`: liên kết sự kiện với yêu cầu hoặc workflow ban đầu.
- `data`: các trường cần thiết cho consumer, tuân theo nguyên tắc tối thiểu dữ liệu.

Ví dụ một sự kiện minh họa:

```json
{
  "event_id": "evt-8f31",
  "event_type": "ServiceOwnerChanged",
  "schema_version": 1,
  "aggregate_id": "svc-invoice-api",
  "occurred_at": "2026-12-01T09:30:00Z",
  "sequence": 42,
  "correlation_id": "req-6c20",
  "data": {
    "owner_team_id": "team-finance"
  }
}
```

Sự kiện chỉ nên mang dữ liệu cần thiết để cập nhật projection. Không đưa token, mật khẩu, private key hoặc dữ liệu nhạy cảm không cần thiết vào message bus. Consumer nên tra cứu thêm từ nguồn có thẩm quyền nếu cần dữ liệu được bảo vệ.

### 8.1. Xử lý lặp an toàn

Hệ thống message thường có thể giao một sự kiện nhiều lần. Consumer cần idempotent: xử lý lại cùng một sự kiện không tạo ra thay đổi sai hoặc bản ghi trùng. Có thể lưu `event_id` đã xử lý, dùng upsert theo khóa ổn định hoặc so sánh version trước khi cập nhật.

### 8.2. Thứ tự sự kiện

Một sự kiện cũ đến sau sự kiện mới có thể ghi đè giá trị hiện hành nếu consumer không kiểm tra thứ tự. Nếu nguồn cung cấp sequence hoặc version theo thực thể, consumer nên chỉ áp dụng cập nhật mới hơn. Nếu không có thứ tự toàn cục, tránh giả định thời gian đến broker chính là thứ tự nghiệp vụ.

### 8.3. Ghi dữ liệu và phát sự kiện

Một rủi ro thường gặp là nguồn ghi dữ liệu thành công nhưng không phát được sự kiện, hoặc phát sự kiện khi giao dịch ghi dữ liệu chưa commit. Mẫu transactional outbox giúp ghi thay đổi nghiệp vụ và bản ghi outbox trong cùng giao dịch; một tiến trình riêng phát sự kiện từ outbox sau đó. Consumer vẫn phải xử lý lặp an toàn vì việc gửi có thể được thử lại.

### 8.4. Phiên bản schema

Schema sự kiện cần có quy tắc tương thích. Khi thêm trường tùy chọn, consumer cũ thường có thể tiếp tục hoạt động nếu được thiết kế linh hoạt. Khi đổi kiểu, xóa trường hoặc thay đổi ý nghĩa, cần kế hoạch versioning, migration và thời gian chuyển tiếp. Không nên để thay đổi schema ở một nguồn làm hỏng toàn bộ projection mà không có cảnh báo.

## 9. Xử lý lỗi, đối soát và tái tạo projection

Projection là dữ liệu dẫn xuất nên cần có khả năng khôi phục khi consumer lỗi, sự kiện bị bỏ lỡ hoặc logic kết xuất thay đổi.

Một thiết kế vận hành nên có:

- **Retry có giới hạn:** thử lại lỗi tạm thời với backoff và jitter; tránh vòng lặp gọi liên tục làm quá tải nguồn.
- **Dead-letter queue:** lưu sự kiện không thể xử lý sau số lần thử quy định, kèm nguyên nhân và thông tin truy vết.
- **Checkpoint hoặc offset:** ghi nhận tiến độ consumer để tiếp tục từ vị trí đã xử lý.
- **Reconciliation:** định kỳ so sánh projection với nguồn có thẩm quyền để phát hiện sai lệch.
- **Replay:** phát lại sự kiện hoặc tải lại snapshot để tái tạo mô hình đọc.
- **Quan sát:** theo dõi độ trễ consumer, số sự kiện lỗi, số bản ghi chưa đồng bộ và tuổi của dữ liệu cũ nhất.

### 9.1. Đối soát

Đối soát là quá trình kiểm tra xem projection có phản ánh đúng dữ liệu nguồn hay không. Có thể so sánh số lượng bản ghi, version, checksum hoặc một tập thuộc tính quan trọng. Khi phát hiện sai lệch, hệ thống cần xác định nguồn có thẩm quyền và cập nhật projection theo nguồn đó.

Không nên tự động sửa nguồn chỉ vì projection khác với nguồn. Projection là bản sao dẫn xuất; hướng khắc phục thông thường là cập nhật lại projection hoặc điều tra vì sao sự kiện không được xử lý.

### 9.2. Tái tạo projection

Khi thay đổi mô hình đọc, có thể cần tạo projection phiên bản mới từ snapshot hoặc sự kiện lịch sử. Một quy trình an toàn thường là:

1. Tạo cấu trúc read model mới với phiên bản schema rõ ràng.
2. Tải snapshot từ nguồn hoặc phát lại sự kiện từ mốc đã xác định.
3. Tiếp tục nhận sự kiện mới và xử lý theo version để tránh bỏ sót thay đổi.
4. Đối soát số lượng và các thuộc tính quan trọng.
5. Chuyển truy vấn giao diện sang projection mới sau khi xác minh.
6. Giữ khả năng quay lại trong thời gian chuyển đổi nếu phát hiện lỗi.

### 9.3. Xóa và dữ liệu đã ngừng hoạt động

Xóa bản ghi cần được xử lý như một thay đổi nghiệp vụ rõ ràng. Nếu nguồn chỉ ngừng trả về một bản ghi, projection không thể luôn phân biệt bản ghi đã bị xóa với lỗi truy vấn hoặc dữ liệu bị lọc. Có thể dùng sự kiện tombstone, trạng thái archived hoặc cờ deleted cùng thời điểm và lý do.

Việc xóa cũng cần tuân theo chính sách lưu giữ. Một dịch vụ đã ngừng có thể cần giữ lịch sử triển khai hoặc audit trong thời hạn quy định, trong khi thông tin truy cập hoặc secret cần được thu hồi. Không nên xóa toàn bộ dấu vết chỉ vì thực thể không còn hoạt động.

## 10. Thiết kế mô hình đọc cho service catalog

Service catalog thường là nơi người dùng tìm thông tin dịch vụ, nhưng không phải mọi trường trên trang chi tiết đều do catalog sở hữu. Một read model có thể tổng hợp dữ liệu từ nhiều miền theo định danh dịch vụ.

Ví dụ mô hình đọc cho `invoice-api`:

```json
{
  "service_id": "svc-invoice-api",
  "name": "invoice-api",
  "description": "API xử lý hóa đơn",
  "owner": {
    "team_id": "team-finance",
    "display_name": "Finance Engineering"
  },
  "repository": {
    "url": "https://git.example.internal/finance/invoice-api",
    "source_updated_at": "2026-12-01T09:28:00Z"
  },
  "runtime": {
    "declared": "node-22",
    "observed": "node-22"
  },
  "deployment": {
    "environment": "staging",
    "version": "2.4.1",
    "status": "healthy",
    "observed_at": "2026-12-01T09:29:30Z"
  },
  "projection": {
    "projected_at": "2026-12-01T09:29:42Z",
    "schema_version": 3
  }
}
```

Ví dụ này là dữ liệu tổng hợp minh họa. Các trường `owner`, `repository` và `deployment` có thể đến từ các nguồn khác nhau. `projection.projected_at` cho biết thời điểm bản chiếu được cập nhật; thời điểm `deployment.observed_at` cho biết lúc trạng thái vận hành được quan sát. Hai mốc thời gian có ý nghĩa khác nhau và không nên bị gộp thành một.

Một số nguyên tắc thiết kế read model:

- Dùng `service_id` làm khóa liên kết ổn định.
- Chỉ đưa vào các trường phục vụ tác vụ và màn hình cụ thể.
- Giữ nguồn và thời điểm cập nhật cho những trường quan trọng.
- Phân biệt desired state với observed state.
- Không đưa secret hoặc dữ liệu nhạy cảm vào projection dùng chung nếu giao diện không cần.
- Thiết kế chỉ mục theo các truy vấn thực tế, chẳng hạn tìm theo tên, nhóm sở hữu, môi trường hoặc trạng thái.
- Cho phép xây dựng lại projection từ nguồn hoặc log sự kiện đã lưu theo chính sách.

Không cần tạo một read model khổng lồ cho mọi màn hình. Trang danh sách dịch vụ có thể cần một projection nhẹ với tên, owner và trạng thái; trang chi tiết vận hành có thể dùng projection khác với dữ liệu triển khai, cảnh báo và tài nguyên. Các mô hình đọc có thể chia sẻ định danh và data contract nhưng tối ưu cho từng truy vấn.

## 11. Bảo mật, quyền riêng tư và kiểm soát truy cập

Việc sao chép dữ liệu sang projection làm tăng số nơi dữ liệu tồn tại. Vì vậy, quyền đọc và lưu giữ cần được xem xét ngay từ thiết kế.

- **Tối thiểu hóa dữ liệu:** chỉ sao chép trường cần cho tác vụ. Không đưa credential, token, private key hoặc thông tin nhạy cảm vào read model dùng chung.
- **Kiểm soát truy cập:** áp dụng quyền ở API đọc hoặc lớp truy vấn. Không cho rằng người dùng được xem dữ liệu nguồn thì mặc nhiên được xem mọi trường trong projection tổng hợp.
- **Lọc theo ngữ cảnh:** một người có thể xem metadata cơ bản của dịch vụ nhưng không được xem chi tiết secret, chi phí hoặc dữ liệu vận hành nhạy cảm.
- **Truy vết:** ghi nhận nguồn, thời điểm và hoạt động đọc hoặc thay đổi theo yêu cầu kiểm toán; không ghi dữ liệu bí mật vào log.
- **Xóa và lưu giữ:** đồng bộ yêu cầu xóa, ẩn hoặc lưu trữ theo chính sách của miền dữ liệu và quy định liên quan.
- **Không dùng projection để cấp quyền:** quyết định cho phép hành động nhạy cảm cần được xác thực tại nguồn hoặc điểm thực thi chính sách có thẩm quyền.

Nếu projection chứa dữ liệu từ nhiều miền, quyền truy cập phải tính đến quyền của từng miền. Một cách triển khai là gắn nhãn phân loại cho trường và lọc trường theo quyền của người dùng. Một cách khác là tách read model theo mức nhạy cảm. Chọn phương án dựa trên yêu cầu bảo mật, khả năng vận hành và chi phí duy trì.

## 12. Những lỗi kiến trúc thường gặp

**Cho phép sửa trực tiếp dữ liệu projection.** Người dùng thay đổi một trường trên bản tổng hợp, nhưng nguồn có thẩm quyền không biết về thay đổi đó. Khi đồng bộ tiếp theo chạy, giá trị bị ghi đè hoặc hai hệ thống tiếp tục bất đồng. Hãy gửi lệnh tới API của miền sở hữu dữ liệu.

**Không chỉ định chủ sở hữu thuộc tính.** Nhiều hệ thống cùng ghi một trường khiến không thể phân xử xung đột. Hãy lập data ownership matrix và xác định đường ghi chính thức.

**Dùng tên hiển thị làm khóa liên kết.** Đổi tên dịch vụ hoặc nhóm làm gãy quan hệ. Hãy dùng định danh ổn định và quản lý mapping có chủ sở hữu.

**Giả định projection luôn mới nhất.** Sự kiện có thể trễ hoặc consumer có thể lỗi. Hãy đặt mục tiêu độ mới, hiển thị timestamp và cảnh báo khi vượt ngưỡng.

**Coi không có dữ liệu là trạng thái khỏe mạnh.** Truy vấn thất bại có thể bị hiểu nhầm thành không có cảnh báo hoặc không có tài nguyên. Hãy phân biệt unknown, unavailable, empty và not applicable.

**Không xử lý sự kiện lặp hoặc sai thứ tự.** Một sự kiện cũ có thể ghi đè dữ liệu mới. Hãy dùng event ID, version hoặc sequence và cập nhật idempotent.

**Không có cơ chế đối soát và tái tạo.** Một lỗi consumer kéo dài có thể làm read model sai trong thời gian dài. Hãy chuẩn bị replay, reconciliation và quy trình rebuild.

**Để giao diện phụ thuộc đồng bộ vào mọi nguồn.** Một nguồn chậm có thể làm cả trang không tải được. Hãy cân nhắc projection hoặc hiển thị trạng thái từng phần khi phù hợp.

**Không quản lý schema và vòng đời dữ liệu.** Thay đổi trường hoặc xóa dịch vụ làm consumer hỏng hoặc dữ liệu cũ tồn tại mãi. Hãy version data contract và định nghĩa quy tắc tombstone, archive, retention.

## 13. Lộ trình triển khai thực tế

Một IDP không cần bắt đầu bằng kiến trúc event-driven phức tạp. Có thể triển khai từng bước để làm rõ quyền sở hữu và giá trị của mô hình đọc.

1. **Lập danh mục dữ liệu:** liệt kê các trường cần hiển thị trên catalog và xác định nguồn có thẩm quyền của từng trường.
2. **Chỉ định người sở hữu:** mỗi miền dữ liệu có nhóm chịu trách nhiệm, đường ghi và tài liệu liên hệ.
3. **Chuẩn hóa định danh:** xác định `service_id`, `team_id` và mapping tới ID của các hệ thống nguồn.
4. **Định nghĩa data contract:** thống nhất kiểu, ý nghĩa, quyền ghi, nguồn, độ mới, schema và chính sách lưu giữ.
5. **Tạo read model nhỏ:** bắt đầu với các trường cần cho một màn hình có giá trị rõ ràng, ví dụ danh sách dịch vụ và trang chi tiết cơ bản.
6. **Chọn cơ chế đồng bộ:** dùng polling nếu chu kỳ cập nhật đủ đáp ứng; chuyển sang event-driven cho miền cần độ mới thấp hoặc quy mô lớn.
7. **Thêm khả năng vận hành:** theo dõi độ trễ, lỗi consumer, checkpoint, đối soát và khả năng replay.
8. **Kiểm thử tình huống lỗi:** nguồn mất kết nối, sự kiện lặp, sự kiện đến sai thứ tự, schema mới, xóa bản ghi và projection bị làm mới.
9. **Công bố trạng thái cho người dùng:** hiển thị thời điểm cập nhật, nguồn và cách khắc phục khi dữ liệu cũ hoặc không khả dụng.
10. **Rà soát định kỳ:** kiểm tra trường nào không còn được dùng, nguồn nào thay đổi và data contract có còn đúng với trách nhiệm hiện tại không.

## 14. Danh sách kiểm tra thiết kế

- [ ] Mỗi thuộc tính quan trọng có một nguồn có thẩm quyền được xác định.
- [ ] Chủ sở hữu dữ liệu và đường ghi chính thức được công bố.
- [ ] Projection được mô tả là mô hình đọc, không phải nguồn thay thế.
- [ ] Các hệ thống được liên kết bằng định danh ổn định.
- [ ] Data contract nêu kiểu, ý nghĩa, phiên bản và quy tắc null/empty.
- [ ] Đã chọn cơ chế đồng bộ phù hợp với yêu cầu độ mới.
- [ ] Có timestamp hoặc version để đánh giá độ mới của dữ liệu.
- [ ] Giao diện phân biệt dữ liệu rỗng, không áp dụng, không xác định và đã cũ.
- [ ] Thay đổi được gửi đến nguồn có thẩm quyền và trạng thái được xác nhận.
- [ ] Consumer xử lý được sự kiện lặp, sai thứ tự và lỗi tạm thời.
- [ ] Có retry, dead-letter, checkpoint, reconciliation và quy trình replay phù hợp.
- [ ] Có chiến lược schema evolution và xử lý dữ liệu bị xóa.
- [ ] Projection áp dụng quyền truy cập, tối thiểu hóa dữ liệu và chính sách lưu giữ.
- [ ] Có chỉ số về độ trễ đồng bộ, tỷ lệ lỗi và mức độ đầy đủ của dữ liệu.

## 15. Bài tập áp dụng

Chọn một trang chi tiết dịch vụ trong IDP và liệt kê các trường đang hoặc dự kiến hiển thị. Với mỗi trường, ghi nguồn có thẩm quyền, nhóm sở hữu, cách cập nhật và độ mới mong muốn. Sau đó thiết kế một read model nhỏ cho trang đó, chỉ ra trường nào được tổng hợp từ nhiều nguồn và cách giao diện hiển thị thời điểm cập nhật.

Thử ba tình huống: nguồn triển khai không phản hồi, sự kiện thay đổi owner đến hai lần và một dịch vụ bị ngừng. Xác định giao diện sẽ hiển thị trạng thái nào, projection được cập nhật ra sao và người dùng có thể thực hiện hành động gì. Bài tập hoàn thành khi bạn giải thích được dữ liệu nào là chính thức, dữ liệu nào là bản chiếu và cách khôi phục khi hai bên không đồng bộ.

## Kết luận

Kiến trúc dữ liệu của IDP cần xác định rõ hệ thống nào có thẩm quyền đối với từng thuộc tính và tạo các bản chiếu phù hợp cho nhu cầu đọc của giao diện. Đường ghi phải đi qua nguồn hoặc workflow có trách nhiệm xác thực thay đổi; đường đọc có thể dùng mô hình tổng hợp để nhanh, dễ tìm kiếm và giảm phụ thuộc trực tiếp. Khi data contract, định danh, độ mới, provenance, đồng bộ, bảo mật và khả năng đối soát được thiết kế rõ ràng, service catalog có thể trình bày thông tin nhất quán mà vẫn giữ được trách nhiệm của từng hệ thống nguồn.
