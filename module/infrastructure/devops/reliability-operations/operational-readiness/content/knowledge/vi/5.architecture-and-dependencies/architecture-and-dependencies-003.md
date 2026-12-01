# Phân loại phụ thuộc bắt buộc và chức năng có thể suy giảm

Một dịch vụ thường không hoạt động độc lập. API đặt hàng có thể cần dịch vụ định danh để xác thực người dùng, database để ghi đơn, hệ thống định giá để tính tổng tiền, dịch vụ khuyến mãi để áp dụng ưu đãi và nhà cung cấp email để gửi xác nhận. Khi một phụ thuộc gặp sự cố, câu hỏi quan trọng là chức năng nào phải dừng, chức năng nào vẫn có thể tiếp tục và dữ liệu nào cần được bảo vệ.

**Phụ thuộc bắt buộc (mandatory dependency)** là thành phần mà một chức năng không thể hoàn thành an toàn hoặc đúng nghiệp vụ nếu thiếu nó. **Phụ thuộc tùy chọn (optional dependency)** là thành phần mà chức năng cốt lõi có thể tiếp tục khi nó không sẵn sàng, thường bằng cách bỏ qua, trì hoãn hoặc dùng kết quả thay thế đã được chấp thuận. **Chức năng có thể suy giảm (degradable function)** là chức năng có thể chuyển sang một chế độ hạn chế nhưng vẫn giữ được các kết quả thiết yếu khi một phần phụ thuộc hoặc năng lực không hoạt động.

Phân loại này luôn gắn với một chức năng, một luồng nghiệp vụ và một điều kiện cụ thể. Cùng một dịch vụ có thể là bắt buộc đối với luồng thanh toán nhưng chỉ là tùy chọn đối với luồng xem lịch sử. Trong module DevOps Reliability Operations, việc phân loại phụ thuộc giúp đội kiến trúc và vận hành dự báo blast radius, thiết kế graceful degradation, đặt mục tiêu SLI/SLO và chuẩn bị runbook trước khi đưa dịch vụ vào production. Kết quả cần được ghi thành bằng chứng trong Operational Readiness Review (ORR).

## 1. Phụ thuộc có ý nghĩa gì đối với chức năng?

Phụ thuộc là một thành phần, dịch vụ, dữ liệu, nền tảng hoặc năng lực tổ chức mà chức năng đang xét cần đến để hoạt động. Phụ thuộc có thể nằm trong cùng ứng dụng, trong hạ tầng dùng chung hoặc do nhà cung cấp bên ngoài quản lý.

Ví dụ, khi khách hàng đặt hàng, hệ thống có thể cần:

- Identity provider để xác thực người dùng và kiểm tra quyền.
- Catalog để xác định sản phẩm và trạng thái bán.
- Pricing service để tính giá chính xác.
- Promotion service để áp dụng mã giảm giá.
- Inventory service để kiểm tra hoặc giữ hàng.
- Payment provider để xác nhận thanh toán.
- Database để lưu đơn và trạng thái giao dịch.
- Message broker để phát sự kiện cho kho, giao hàng và thông báo.
- Email hoặc SMS provider để gửi xác nhận.

Không phải tất cả phụ thuộc đều có cùng vai trò. Nếu email provider lỗi, đơn hàng đã được ghi nhận vẫn có thể hợp lệ và thông báo có thể gửi lại sau. Nếu pricing service không có sẵn giá hợp lệ, hệ thống có thể không được phép tự đoán giá để tiếp tục giao dịch. Nếu payment provider timeout, trạng thái thanh toán có thể chưa xác định; việc thử lại tùy tiện có thể gây trừ tiền hai lần.

Vì vậy, câu hỏi “dịch vụ X có bắt buộc không?” chưa đủ cụ thể. Cần hỏi: “Dịch vụ X có bắt buộc cho chức năng Y, ở bước Z, trong điều kiện lỗi nào và theo quy tắc nghiệp vụ nào?”

### Phân biệt phụ thuộc và chức năng

Một thành phần không tự mang nhãn bắt buộc hoặc tùy chọn cho mọi tình huống. Phân loại phụ thuộc theo chức năng giúp tránh quyết định quá rộng.

| Phụ thuộc | Chức năng | Vai trò có thể có | Lý do |
|---|---|---|---|
| Identity provider | Đăng nhập | Bắt buộc | Không thể cấp quyền truy cập mới nếu không xác thực hợp lệ |
| Identity provider | Xem nội dung công khai | Có thể không cần | Luồng công khai không yêu cầu danh tính |
| Promotion service | Tính giá cơ bản | Tùy chọn | Có thể tính giá không khuyến mãi nếu chính sách cho phép |
| Promotion service | Áp dụng mã giảm giá đã cam kết | Bắt buộc đối với bước xác nhận ưu đãi | Không thể xác nhận quyền lợi nếu không kiểm tra được điều kiện |
| Email provider | Tạo đơn hàng | Thường tùy chọn | Đơn có thể được lưu và thông báo gửi sau |
| Payment provider | Xác nhận thanh toán trực tuyến | Bắt buộc | Không thể coi giao dịch đã thanh toán khi chưa có kết quả hợp lệ |
| Message broker | Ghi đơn vào database | Có thể không bắt buộc đồng bộ | Sự kiện có thể phát sau qua outbox nếu thiết kế hỗ trợ |
| Inventory service | Hiển thị danh sách sản phẩm | Có thể suy giảm | Có thể hiển thị thông tin catalog nhưng không xác nhận tồn kho hiện tại |
| Inventory service | Cam kết giao hàng ngay | Bắt buộc | Không thể hứa thời gian giao nếu không có dữ liệu giữ hàng đáng tin cậy |

Phân loại phải phản ánh hợp đồng nghiệp vụ. Một lựa chọn kỹ thuật như cache hoặc queue chỉ tạo ra khả năng thay thế; nó không tự chứng minh kết quả thay thế là hợp lệ.

## 2. Các loại phụ thuộc cần nhận diện

Có thể phân loại phụ thuộc theo cách chúng tham gia vào quá trình xử lý, sau đó đánh giá vai trò bắt buộc hay tùy chọn cho từng chức năng.

### Phụ thuộc đồng bộ và bất đồng bộ

**Phụ thuộc đồng bộ** nằm trực tiếp trong đường xử lý request. Caller thường chờ phản hồi để tiếp tục. Nếu phụ thuộc chậm hoặc lỗi, thời gian xử lý, connection và thread của caller có thể bị giữ lại.

Ví dụ: API checkout gọi pricing service để lấy giá cuối cùng trước khi xác nhận đơn.

**Phụ thuộc bất đồng bộ** trao đổi qua queue, event stream hoặc cơ chế lưu sự kiện. Producer có thể tiếp tục sau khi sự kiện được ghi nhận bền vững, còn consumer xử lý sau.

Ví dụ: sau khi ghi đơn thành công, hệ thống phát sự kiện để gửi email và cập nhật phân tích. Nếu email consumer tạm dừng, đơn hàng vẫn tồn tại, miễn là sự kiện được lưu an toàn và có thể phát lại.

Bất đồng bộ không đồng nghĩa với tùy chọn. Nếu một sự kiện là căn cứ để cập nhật sổ cái hoặc giữ hàng, việc không xử lý sự kiện có thể ảnh hưởng đến tính đúng đắn của nghiệp vụ dù API ban đầu đã trả thành công.

### Phụ thuộc thời gian chạy và phụ thuộc khởi động

- **Runtime dependency:** cần trong khi xử lý request hoặc tác vụ, ví dụ database, authorization service hoặc payment provider.
- **Startup dependency:** cần để ứng dụng khởi động, ví dụ tải cấu hình, lấy secret hoặc giải mã key. Một thành phần có thể không nằm trên đường request nhưng vẫn ngăn toàn bộ instance khởi động khi lỗi.
- **Periodic dependency:** cần theo chu kỳ, ví dụ đồng bộ dữ liệu, gia hạn chứng thư hoặc chạy batch. Lỗi có thể chưa ảnh hưởng ngay nhưng tạo dữ liệu cũ hoặc tồn đọng.
- **Recovery dependency:** cần khi failover, restore hoặc xử lý sự cố, ví dụ backup catalog, KMS, DNS quản trị hoặc công cụ triển khai.
- **Control-plane dependency:** điều khiển cấu hình, scheduler, rollout hoặc cấp phát tài nguyên. Lỗi control plane có thể không dừng data plane ngay nhưng có thể làm mất khả năng scale, sửa lỗi hoặc chuyển vùng.

Cần ghi rõ thời điểm phụ thuộc được sử dụng. Một dịch vụ có thể chạy tiếp khi secrets manager tạm thời lỗi vì credential đã được nạp và còn hiệu lực, nhưng không thể khởi động instance mới hoặc luân chuyển credential. Đây là rủi ro khác với việc secrets manager nằm trên mọi request.

### Phụ thuộc dữ liệu và phụ thuộc năng lực tổ chức

Phụ thuộc dữ liệu bao gồm nguồn dữ liệu, schema, pipeline đồng bộ, nơi lưu trữ và hệ thống xác nhận tính nhất quán. Dữ liệu cũ, thiếu hoặc sai có thể gây hậu quả tương đương với một dịch vụ không sẵn sàng.

Phụ thuộc tổ chức gồm người trực, đội quản lý nhà cung cấp, quyền phê duyệt, tài khoản break-glass và năng lực hỗ trợ. Một dịch vụ có thể tự phục hồi kỹ thuật nhưng vẫn không thể xử lý an toàn nếu không có người được ủy quyền xác nhận bước tiếp theo.

### Phân biệt mức độ quan trọng của phụ thuộc

Có thể dùng bốn mức mô tả sau làm điểm khởi đầu:

| Mức | Diễn giải | Hành vi khi phụ thuộc lỗi |
|---|---|---|
| **Critical / mandatory** | Thiếu phụ thuộc khiến chức năng không thể tiếp tục an toàn hoặc đúng nghiệp vụ | Dừng hoặc từ chối chức năng liên quan; thông báo và phục hồi theo quy trình |
| **Important / conditionally required** | Có thể tiếp tục trong điều kiện giới hạn hoặc một khoảng thời gian được quy định | Dùng chế độ dự phòng đã được phê duyệt, giới hạn phạm vi hoặc yêu cầu xác nhận |
| **Optional / best-effort** | Chức năng cốt lõi không phụ thuộc vào kết quả tức thời của thành phần này | Bỏ qua, trì hoãn hoặc xử lý lại sau |
| **Informational / advisory** | Cung cấp thông tin bổ sung, không quyết định tính hợp lệ của kết quả cốt lõi | Có thể hiển thị dữ liệu cũ hoặc ẩn phần thông tin bổ sung theo chính sách |

Tên và số mức có thể khác giữa các tổ chức. Điều cần chuẩn hóa là định nghĩa, hành vi khi lỗi, thời gian cho phép, người phê duyệt và bằng chứng xác minh.

## 3. Xác định phụ thuộc bắt buộc bằng quy tắc nghiệp vụ

Phụ thuộc được coi là bắt buộc khi thiếu nó có thể khiến hệ thống đưa ra kết quả sai, vi phạm cam kết hoặc tạo rủi ro không thể chấp nhận. Việc đánh giá cần dựa trên hành trình người dùng và kết quả kinh doanh.

Với từng chức năng, hãy trả lời:

1. Kết quả nào phải đúng để chức năng được coi là thành công?
2. Phụ thuộc nào cung cấp dữ liệu hoặc quyết định cần thiết cho kết quả đó?
3. Nếu phụ thuộc không sẵn sàng, có nguồn dữ liệu thay thế được chấp thuận không?
4. Dữ liệu thay thế có đủ mới, đủ chính xác và đủ phạm vi không?
5. Có thể trì hoãn thao tác mà không làm sai trạng thái hoặc mất quyền lợi người dùng không?
6. Có thể chuyển sang quy trình thủ công an toàn không?
7. Hậu quả nếu tiếp tục khi thiếu phụ thuộc là gì?
8. Ai có quyền phê duyệt chế độ suy giảm hoặc ngoại lệ?

### Ví dụ: phụ thuộc trong checkout

Một luồng checkout có thể được chia thành các bước:

~~~mermaid
flowchart TD
    A["Khách hàng bắt đầu checkout"] --> B["Xác thực và kiểm tra quyền"]
    B --> C["Tính giá và thuế"]
    C --> D["Kiểm tra / giữ hàng"]
    D --> E["Xác nhận thanh toán"]
    E --> F["Ghi đơn và trạng thái giao dịch"]
    F --> G["Phát sự kiện đơn hàng"]
    G --> H["Gửi email xác nhận"]
~~~

Các bước này có thể có yêu cầu phụ thuộc khác nhau:

| Bước | Phụ thuộc | Phân loại | Hành vi khi lỗi |
|---|---|---|---|
| Xác thực | Identity provider | Bắt buộc với tài khoản cần xác thực | Từ chối thao tác yêu cầu danh tính; không bỏ qua kiểm tra quyền |
| Tính giá | Pricing và tax rules | Bắt buộc | Không xác nhận đơn với giá chưa được xác minh |
| Khuyến mãi | Promotion service | Có điều kiện | Có thể bỏ ưu đãi nếu điều khoản cho phép; nếu đã cam kết mức giá thì cần xử lý theo chính sách |
| Giữ hàng | Inventory | Bắt buộc cho đơn cam kết có hàng | Không xác nhận thời gian giao nếu chưa giữ được hàng |
| Thanh toán | Payment provider | Bắt buộc để đánh dấu đã thanh toán | Giữ trạng thái pending/unknown và đối soát; không suy diễn thành success hoặc failure |
| Ghi đơn | Transaction database | Bắt buộc | Không trả thành công nếu trạng thái đơn không được lưu bền vững |
| Phát sự kiện | Durable outbox / broker | Có thể bất đồng bộ | Lưu sự kiện bền vững và phát lại; theo dõi backlog |
| Gửi email | Email provider | Thường tùy chọn | Đưa vào queue và retry có giới hạn; đơn không bị hủy chỉ vì email lỗi |

Cùng một phụ thuộc có thể đổi vai trò theo loại đơn. Với sản phẩm kỹ thuật số không giới hạn số lượng, inventory có thể chỉ mang tính thông tin. Với vé có số chỗ cố định, inventory hoặc reservation service là bắt buộc để tránh bán trùng.

### Không suy luận từ việc request đã trả thành công

Một API có thể trả HTTP 202 sau khi nhận sự kiện, nhưng điều đó chỉ xác nhận request đã được chấp nhận theo hợp đồng API. Nó không nhất thiết có nghĩa payment, inventory hoặc mọi consumer đã hoàn tất. Trạng thái phản hồi phải mô tả đúng mức độ hoàn tất và có cơ chế truy vấn trạng thái hoặc thông báo kết quả sau đó.

Tương tự, một timeout từ payment provider không chứng minh giao dịch thất bại. Provider có thể đã xử lý giao dịch nhưng phản hồi bị mất. Caller cần trạng thái pending hoặc unknown, idempotency key và quy trình truy vấn/đối soát để tránh thực hiện giao dịch lặp.

## 4. Thiết kế chức năng có thể suy giảm

**Graceful degradation** là khả năng duy trì một phần dịch vụ hoặc kết quả thiết yếu khi một thành phần phụ trợ bị lỗi. Hệ thống chuyển từ chế độ đầy đủ sang chế độ hạn chế đã được thiết kế, thay vì để lỗi của một phụ thuộc làm sụp đổ toàn bộ luồng.

Một chế độ suy giảm tốt cần trả lời:

- Chức năng nào vẫn được cung cấp?
- Chức năng nào bị tắt, trì hoãn hoặc trả dữ liệu cũ?
- Người dùng được thông báo ra sao?
- Dữ liệu nào được lưu và đồng bộ lại khi phụ thuộc phục hồi?
- Có nguy cơ tạo kết quả sai, trùng hoặc mất dữ liệu không?
- Điều kiện nào cho phép quay lại chế độ bình thường?

### Các kiểu suy giảm phổ biến

| Kiểu suy giảm | Cách hoạt động | Ví dụ |
|---|---|---|
| Bỏ chức năng phụ trợ | Tắt một chức năng không quyết định kết quả cốt lõi | Ẩn đề xuất sản phẩm khi recommendation service lỗi |
| Dữ liệu cũ có giới hạn | Dùng cache hoặc snapshot còn trong thời hạn cho phép | Hiển thị danh mục sản phẩm từ cache |
| Xử lý trì hoãn | Lưu công việc và thực hiện khi phụ thuộc hoạt động lại | Gửi email xác nhận qua queue |
| Chế độ read-only | Cho phép đọc nhưng chặn ghi khi không bảo đảm tính nhất quán | Xem lịch sử đơn khi database read replica còn khả dụng |
| Giới hạn chức năng | Chỉ cho phép một phần thao tác hoặc nhóm người dùng | Tạm dừng checkout nhưng vẫn cho phép xem catalog |
| Fallback đã phê duyệt | Dùng nguồn hoặc phương thức thay thế có quy tắc rõ | Chuyển sang nhà cung cấp dự phòng |
| Quy trình thủ công | Chuyển công việc sang quy trình con người được kiểm soát | Đối soát giao dịch pending theo runbook |

Suy giảm không phải lúc nào cũng tốt hơn từ chối. Nếu dữ liệu thay thế không đáng tin cậy hoặc việc tiếp tục có thể gây mất tiền, sai quyền truy cập hoặc bán vượt số lượng, từ chối chức năng liên quan là hành vi an toàn hơn.

### Xác định chức năng cốt lõi và chức năng có thể bỏ qua

Một cách thực tế là chia chức năng thành ba nhóm:

- **Core function:** kết quả người dùng cần nhận và các điều kiện bắt buộc để bảo đảm kết quả đúng. Không được bỏ qua kiểm tra quan trọng chỉ để tăng tỷ lệ phản hồi thành công.
- **Supporting function:** cải thiện trải nghiệm hoặc hiệu quả nhưng có thể tạm dừng, trì hoãn hoặc thay thế.
- **Optional enhancement:** tính năng bổ sung có thể tắt khi hệ thống gặp áp lực mà không làm sai trạng thái nghiệp vụ.

Ví dụ, trong checkout, xác thực, xác nhận giá, giữ hàng theo chính sách và trạng thái thanh toán là các điều kiện cốt lõi. Gợi ý sản phẩm, email thông báo và phân tích hành vi thường là chức năng hỗ trợ hoặc tùy chọn, nhưng việc phân loại cuối cùng phải dựa trên cam kết với khách hàng và quy định cụ thể.

## 5. Các mẫu fallback và giới hạn của chúng

Fallback là hành vi thay thế khi phụ thuộc chính không sẵn sàng. Fallback phải có điều kiện kích hoạt, giới hạn thời gian, nguồn dữ liệu, hành vi khi lỗi và cách quay lại bình thường.

### Cache và dữ liệu cũ

Cache có thể giữ khả năng đọc khi nguồn dữ liệu tạm thời lỗi. Cần quy định:

- TTL tối đa theo loại dữ liệu.
- Thời điểm dữ liệu được làm mới lần cuối.
- Có cho phép dùng dữ liệu stale trong chức năng này không?
- Dữ liệu nào không được phép cache vì yêu cầu bảo mật hoặc tính đúng đắn?
- Hành vi khi cache miss hoặc cache cũng lỗi.
- Cách tránh cache stampede khi nguồn dữ liệu phục hồi.

Dữ liệu catalog có thể chấp nhận cũ vài phút. Trạng thái tồn kho hoặc giá có thể cần thời hạn ngắn hơn. Số dư tài khoản, quyền truy cập và trạng thái thanh toán thường không thể dùng dữ liệu cũ tùy ý để xác nhận thao tác.

### Queue và xử lý trì hoãn

Queue giúp tách producer khỏi consumer. Để dùng làm fallback an toàn, cần:

- Ghi sự kiện bền vững trước khi trả kết quả đã chấp nhận.
- Có event ID hoặc idempotency để tránh xử lý lặp.
- Có retry policy, exponential backoff và giới hạn số lần thử.
- Có dead-letter queue và quy trình xử lý message lỗi.
- Theo dõi queue depth, tuổi message lâu nhất và tốc độ tiêu thụ.
- Có khả năng replay an toàn sau khi sửa lỗi.
- Xác định thời hạn tối đa một sự kiện có thể bị trì hoãn.

Nếu queue đầy hoặc không thể ghi bền vững, producer không nên giả vờ rằng công việc đã được nhận. Cần trả trạng thái phù hợp, giới hạn lưu lượng hoặc từ chối request để bảo vệ dữ liệu.

### Nhà cung cấp dự phòng

Chuyển sang provider thứ hai có thể tăng khả năng phục vụ, nhưng cần đánh giá:

- Provider thay thế có hỗ trợ cùng chức năng và hợp đồng dữ liệu không?
- Có khác biệt về giá, phí, thời gian xử lý hoặc khu vực không?
- Trạng thái giao dịch có thể truy vấn nhất quán giữa hai provider không?
- Có thể tránh xử lý cùng một giao dịch ở cả hai provider không?
- Dữ liệu cá nhân và yêu cầu bảo mật có được đáp ứng không?
- Chuyển đổi tự động hay cần quyết định của người trực?

Không nên tự động chuyển provider khi trạng thái giao dịch ở provider đầu tiên chưa rõ. Trước tiên cần truy vấn hoặc đối soát để biết giao dịch đã được xử lý chưa.

### Chế độ read-only

Read-only hữu ích khi đọc vẫn an toàn nhưng ghi không thể bảo đảm tính nhất quán. Tuy nhiên, phải làm rõ nguồn đọc, độ trễ replica, cách thông báo dữ liệu có thể cũ và các chức năng ghi bị vô hiệu hóa. Một nút “lưu” bị ẩn trên giao diện nhưng API vẫn cho phép ghi không phải là chế độ read-only an toàn.

### Quy trình thủ công

Quy trình thủ công có thể là fallback cho một số tác vụ có tần suất thấp hoặc giá trị cao. Nó cần:

- Người nhận và người phê duyệt rõ ràng.
- Hướng dẫn thực hiện và xác minh kết quả.
- Kiểm soát phân quyền và lưu vết.
- Giới hạn khối lượng có thể xử lý.
- Cách đồng bộ kết quả trở lại hệ thống khi phục hồi.
- Quy trình đối soát để tránh nhập trùng hoặc bỏ sót.

Không nên giả định “đội sẽ xử lý thủ công” nếu chưa có người, công cụ, thời gian và quy trình đã được xác nhận.

## 6. Kiểm soát timeout, retry và lan truyền lỗi

Một phụ thuộc tùy chọn có thể biến thành nguyên nhân làm sập cả dịch vụ nếu caller chờ vô hạn, giữ quá nhiều connection hoặc retry không giới hạn.

### Timeout

Mỗi lời gọi phụ thuộc cần timeout phù hợp với ngân sách thời gian của request tổng thể. Nếu tổng request có deadline 2 giây, không thể đặt ba lời gọi tuần tự mỗi lời gọi timeout 2 giây rồi kỳ vọng toàn bộ luồng hoàn thành trong 2 giây.

Timeout cần tính đến:

- Deadline từ người dùng hoặc gateway.
- Thời gian xử lý nội bộ còn lại.
- Số lượng lời gọi phụ thuộc và thứ tự thực hiện.
- Thời gian cần cho ghi dữ liệu hoặc rollback.
- Ngân sách retry còn lại.

Timeout quá ngắn gây lỗi giả khi hệ thống chỉ chậm tạm thời; timeout quá dài giữ tài nguyên và làm tăng độ trễ dây chuyền.

### Retry có giới hạn

Retry chỉ phù hợp khi lỗi có khả năng tạm thời và thao tác có thể lặp an toàn. Cần dùng backoff theo cấp số nhân, jitter và giới hạn số lần thử hoặc tổng thời gian retry. Retry không làm cho một phụ thuộc không sẵn sàng trở nên sẵn sàng; nó có thể làm tăng tải đúng lúc hệ thống đang yếu.

Đặc biệt, thao tác ghi hoặc thanh toán phải có idempotency hoặc cơ chế xác định trạng thái trước khi retry. Không retry một thao tác không idempotent chỉ vì caller không nhận được phản hồi.

### Circuit breaker

Circuit breaker ngừng gửi request đến phụ thuộc đang lỗi sau khi vượt ngưỡng, giúp caller tránh tiêu tốn tài nguyên chờ đợi. Sau một khoảng thời gian, breaker cho phép một số request thăm dò để xác định phụ thuộc đã phục hồi chưa.

Circuit breaker cần:

- Ngưỡng mở mạch dựa trên tỷ lệ lỗi, timeout hoặc độ trễ.
- Thời gian mở và số request thăm dò.
- Hành vi fallback hoặc lỗi trả về khi mạch mở.
- Metric và log để người vận hành biết trạng thái.
- Kiểm thử tình huống phụ thuộc phục hồi chập chờn.

Circuit breaker không thay thế timeout, retry budget hay giới hạn concurrency. Nếu fallback không an toàn, circuit breaker nên giúp từ chối nhanh chức năng liên quan thay vì tạo kết quả giả.

### Bulkhead và giới hạn tài nguyên

Bulkhead chia thread pool, connection pool, queue hoặc quota để lỗi ở một phụ thuộc không làm cạn toàn bộ tài nguyên. Ví dụ, lời gọi recommendation service có thể dùng pool riêng để khi nó chậm, request checkout vẫn còn tài nguyên xử lý.

Cần xác định giới hạn cho từng phụ thuộc và theo dõi mức sử dụng. Pool riêng quá nhỏ có thể gây lỗi sớm; pool quá lớn có thể làm tăng tải lên provider. Kiểm thử cần mô phỏng độ trễ và lỗi kéo dài, không chỉ tình huống provider ngừng hoàn toàn.

## 7. Bảo vệ tính đúng đắn và nhất quán dữ liệu

Graceful degradation phải bảo vệ kết quả nghiệp vụ. Một hệ thống trả HTTP 200 nhưng lưu trạng thái sai có thể gây hậu quả lớn hơn một hệ thống trả lỗi rõ ràng.

Các nguyên tắc cần xem xét:

- **Không suy diễn thành công:** timeout hoặc thiếu phản hồi không đồng nghĩa giao dịch thất bại hay thành công.
- **Idempotency:** cùng một yêu cầu được gửi lại không tạo tác dụng phụ lặp ngoài ý muốn.
- **Durable write:** chỉ xác nhận đã nhận công việc khi dữ liệu hoặc sự kiện đã được ghi bền vững theo hợp đồng.
- **Consistency boundary:** xác định khi nào dữ liệu có thể eventual consistent và khi nào cần strong consistency.
- **Reconciliation:** có quy trình đối soát khi các hệ thống giữ trạng thái khác nhau.
- **Ordering:** nếu thứ tự sự kiện quan trọng, cần cơ chế bảo đảm hoặc phát hiện sự kiện đến sai thứ tự.
- **Data freshness:** công bố và kiểm tra giới hạn tuổi dữ liệu được dùng trong chế độ suy giảm.

Ví dụ, khi inventory service lỗi, hệ thống có thể tiếp tục cho khách xem catalog nhưng không nên xác nhận một đơn hàng có hàng nếu không thể kiểm tra hoặc giữ hàng theo quy tắc. Khi email service lỗi, đơn hàng vẫn có thể được tạo nếu sự kiện gửi email đã được lưu bền vững. Hai trường hợp đều là “phụ thuộc lỗi” nhưng yêu cầu dữ liệu khác nhau.

### Phân biệt degraded success và partial failure

Một request có thể hoàn thành chức năng chính nhưng một số chức năng hỗ trợ chưa hoàn tất. API cần biểu diễn trạng thái rõ:

- **completed:** kết quả chính đã được xác nhận.
- **accepted** hoặc **pending:** công việc đã được nhận bền vững nhưng xử lý bất đồng bộ chưa hoàn tất.
- **partial:** một số phần đã hoàn thành, phần khác đang chờ hoặc bị suy giảm.
- **rejected:** không thể thực hiện an toàn hoặc không đáp ứng điều kiện nghiệp vụ.
- **unknown:** kết quả phụ thuộc chưa xác định và cần truy vấn hoặc đối soát.

Các tên trạng thái chỉ là ví dụ; hợp đồng API cần định nghĩa chính xác ý nghĩa, mã lỗi, khả năng retry và cách client truy vấn trạng thái.

## 8. Xây dựng ma trận phụ thuộc và chế độ suy giảm

Một dependency inventory nên gắn phụ thuộc với chức năng, owner và hành vi khi lỗi. Có thể dùng mẫu sau:

| Chức năng | Phụ thuộc | Mức | Hành vi khi lỗi | Dữ liệu / rủi ro | Owner |
|---|---|---|---|---|---|
| Đăng nhập | Identity provider | Bắt buộc | Từ chối xác thực mới; không bỏ qua authorization | Không cấp quyền khi không xác minh được danh tính | Identity team |
| Xem catalog | Catalog cache | Tùy chọn có giới hạn | Dùng dữ liệu stale trong TTL được duyệt | Hiển thị thời điểm cập nhật; không dùng stale cho cam kết tồn kho | Catalog team |
| Tính giá checkout | Pricing service | Bắt buộc | Dừng xác nhận checkout nếu không có giá hợp lệ | Tránh thu sai giá | Commerce team |
| Gợi ý sản phẩm | Recommendation service | Tùy chọn | Ẩn vùng gợi ý hoặc dùng mặc định | Không ảnh hưởng giá và đơn hàng | Personalization team |
| Thanh toán | Payment provider | Bắt buộc | Giữ trạng thái pending/unknown, truy vấn và đối soát | Tránh giao dịch trùng hoặc mất trạng thái | Payments team |
| Gửi xác nhận | Email provider | Tùy chọn / bất đồng bộ | Đưa vào queue và retry | Theo dõi backlog, không làm mất thông báo | Messaging team |
| Cập nhật báo cáo | Analytics consumer | Trì hoãn được | Tiếp tục ghi giao dịch, xử lý lại sự kiện sau | Theo dõi freshness và queue age | Data team |

Một ma trận tốt cũng nên ghi:

- Thời gian timeout và retry budget.
- TTL hoặc freshness limit của dữ liệu thay thế.
- Ngưỡng mở circuit breaker và concurrency limit.
- Điều kiện bật/tắt chế độ suy giảm.
- Cách thông báo cho người dùng và hệ thống gọi.
- Điều kiện phục hồi và xác nhận quay lại chế độ bình thường.
- RTO/RPO hoặc thời hạn xử lý tồn đọng nếu liên quan.
- Người phê duyệt ngoại lệ và người trực.

### Mẫu dependency profile

~~~yaml
function:
  name: checkout
  business_outcome: "Tạo đơn với giá và trạng thái thanh toán hợp lệ"

dependencies:
  - name: pricing-service
    criticality: mandatory
    interaction: synchronous
    failure_behavior: reject-checkout
    timeout_ms: 400
    retry:
      max_attempts: 1
      idempotent: true
    owner: commerce-pricing

  - name: recommendation-service
    criticality: optional
    interaction: synchronous
    failure_behavior: hide-recommendations
    timeout_ms: 100
    retry:
      max_attempts: 0
    owner: personalization

  - name: email-provider
    criticality: optional
    interaction: asynchronous
    failure_behavior: queue-and-retry
    max_queue_age_minutes: 120
    owner: messaging

degradation:
  mode: checkout-without-recommendations
  preserve:
    - price-correctness
    - payment-state
    - order-durability
  disable:
    - product-recommendations
  recovery_check:
    - dependency-health
    - queue-backlog
    - reconciliation-complete
~~~

Đây là ví dụ cấu trúc để trao đổi, không phải schema chuẩn hoặc cấu hình triển khai. Các timeout, retry, TTL và tên trạng thái cần được thiết kế theo latency budget, hợp đồng API và yêu cầu nghiệp vụ thực tế. Không điền một giá trị mẫu thành cam kết production nếu chưa được xác nhận.

## 9. Quy trình phân loại và thiết kế suy giảm

Có thể thực hiện theo các bước sau:

1. **Chọn chức năng và kết quả nghiệp vụ.** Xác định hành trình người dùng, trạng thái đầu ra và điều kiện để coi chức năng thành công.
2. **Liệt kê phụ thuộc.** Bao gồm runtime, startup, periodic, data, control plane, provider bên ngoài và năng lực tổ chức.
3. **Xác định cách phụ thuộc được sử dụng.** Ghi đồng bộ/bất đồng bộ, read/write, tần suất, thời điểm và liệu nó nằm trên đường xử lý bắt buộc hay không.
4. **Đánh giá hậu quả khi thiếu phụ thuộc.** Xem tính đúng đắn, bảo mật, dữ liệu, cam kết khách hàng, doanh thu và khả năng phục hồi.
5. **Phân loại theo chức năng.** Gán mandatory, conditionally required, optional hoặc informational; ghi lý do và người xác nhận.
6. **Thiết kế hành vi khi lỗi.** Chọn fail closed, stale read, queue, fallback, read-only, giới hạn chức năng hoặc quy trình thủ công.
7. **Đặt giới hạn và điều kiện phục hồi.** Xác định timeout, retry, TTL, queue age, circuit breaker, dữ liệu được chấp nhận và cách quay lại.
8. **Kiểm thử và quan sát.** Mô phỏng lỗi phụ thuộc, kiểm tra SLI/SLO, tính toàn vẹn, trải nghiệm người dùng và khả năng khôi phục.
9. **Ghi nhận vào service profile và ORR.** Gán owner, bằng chứng, rủi ro còn lại, runbook và quyết định chấp nhận.

~~~mermaid
flowchart TD
    A["Chọn chức năng và kết quả nghiệp vụ"] --> B["Liệt kê các phụ thuộc"]
    B --> C["Xác định cách và thời điểm sử dụng"]
    C --> D["Đánh giá hậu quả khi phụ thuộc lỗi"]
    D --> E{"Có thể tiếp tục an toàn?"}
    E -->|"Không"| F["Mandatory: từ chối hoặc dừng chức năng"]
    E -->|"Có, với giới hạn"| G["Conditionally required: chế độ suy giảm có kiểm soát"]
    E -->|"Có, không ảnh hưởng kết quả cốt lõi"| H["Optional / informational: bỏ qua hoặc trì hoãn"]
    F --> I["Định nghĩa hành vi và thông báo"]
    G --> I
    H --> I
    I --> J["Đặt timeout, retry và recovery conditions"]
    J --> K["Kiểm thử và ghi bằng chứng ORR"]
~~~

### Đặt owner cho từng quyết định

Đội sở hữu chức năng cần xác nhận kết quả nghiệp vụ và giới hạn chấp nhận. Owner của phụ thuộc cần cung cấp hợp đồng, SLI/SLO, giới hạn và quy trình hỗ trợ. Operations/SRE cần xác minh khả năng giám sát, cảnh báo, timeout, retry và runbook. Security hoặc compliance cần tham gia khi fallback có thể ảnh hưởng đến quyền truy cập, dữ liệu hoặc nghĩa vụ bắt buộc.

Một kỹ sư không nên tự quyết định rằng kiểm tra bảo mật có thể bỏ qua chỉ vì provider đang lỗi. Tương tự, business owner không nên yêu cầu hệ thống xác nhận thanh toán nếu chưa có bằng chứng về trạng thái giao dịch.

## 10. Kiểm thử chế độ suy giảm trước production

Chế độ suy giảm cần được kiểm tra như một hành vi sản phẩm có chủ đích. Chỉ kiểm thử rằng ứng dụng không crash là chưa đủ.

### Kịch bản kiểm thử

| Kịch bản | Điều cần xác minh |
|---|---|
| Optional provider timeout | Request chính hoàn thành trong latency budget; chức năng phụ trợ được bỏ qua đúng cách |
| Mandatory provider unavailable | Chức năng bị từ chối rõ ràng; không tạo trạng thái nghiệp vụ sai |
| Cache stale | Dữ liệu không vượt TTL hoặc freshness limit; giao diện cho biết dữ liệu có thể cũ |
| Queue unavailable / full | Producer không xác nhận công việc chưa được lưu bền vững |
| Consumer chậm | Backlog được phát hiện; có giới hạn tuổi message và replay |
| Provider timeout sau khi xử lý | Không tạo giao dịch trùng; trạng thái được truy vấn hoặc đối soát |
| Circuit breaker open | Caller trả kết quả fallback hoặc lỗi đúng hợp đồng, không giữ tài nguyên vô hạn |
| Recovery | Hệ thống quay lại bình thường không gây burst traffic, duplicate hoặc mất thứ tự |
| Feature flag / manual fallback | Quyền bật tắt, audit và quy trình quay lại đã được xác minh |

### Tiêu chí đạt

Một thử nghiệm có thể được coi là đạt khi:

- Chức năng cốt lõi giữ đúng quy tắc nghiệp vụ.
- Phụ thuộc bắt buộc được xử lý fail-safe khi không sẵn sàng.
- Phụ thuộc tùy chọn không làm cạn tài nguyên hoặc kéo sập caller.
- Dữ liệu được ghi bền vững, không bị trùng hoặc mất ngoài giới hạn.
- Người dùng nhận được trạng thái rõ ràng và không bị hứa hẹn sai.
- Cảnh báo được gửi đến đúng owner và runbook có thể thực hiện.
- Thời gian suy giảm và phục hồi phù hợp với SLO, RTO/RPO và giới hạn đã phê duyệt.
- Hệ thống quay lại chế độ bình thường một cách có kiểm soát.

Kết quả cần lưu cùng phiên bản ứng dụng, cấu hình, dữ liệu thử, thời gian, telemetry, người thực hiện và các giới hạn của thử nghiệm. Một lần kiểm thử thành công trong staging không tự động chứng minh hành vi tương tự ở production nếu cấu hình, tải hoặc phụ thuộc khác nhau.

## 11. Đưa kết quả vào Operational Readiness Review

ORR cần xác nhận rằng các phụ thuộc quan trọng đã được nhận diện, hành vi khi lỗi đã rõ và chức năng suy giảm có bằng chứng hoạt động.

Những câu hỏi cần xem xét:

- Dependency inventory có bao phủ các luồng nghiệp vụ thiết yếu không?
- Mỗi phụ thuộc có owner, mức criticality và hợp đồng vận hành không?
- Phân loại mandatory/optional có lý do nghiệp vụ và người xác nhận không?
- Chế độ suy giảm có giữ tính đúng đắn, bảo mật và toàn vẹn dữ liệu không?
- Timeout, retry, circuit breaker và giới hạn tài nguyên có được cấu hình theo latency budget không?
- Cache, queue và fallback có freshness limit, capacity limit và cách phục hồi không?
- Có cảnh báo cho provider lỗi, queue backlog, circuit breaker và trạng thái pending không?
- Runbook mô tả cách chuyển chế độ, xử lý dữ liệu tồn đọng và xác nhận phục hồi không?
- Các rủi ro còn lại có owner, người phê duyệt và thời hạn không?

Kết quả ORR có thể được diễn giải như sau:

| Trạng thái | Điều kiện liên quan đến phụ thuộc |
|---|---|
| **Ready** | Phụ thuộc bắt buộc được kiểm soát; chế độ suy giảm và phục hồi đã được xác minh bằng bằng chứng phù hợp |
| **Ready with actions** | Còn khoảng trống có thể chấp nhận theo thẩm quyền; có biện pháp bù, owner, hạn và điều kiện xem xét lại |
| **Not ready** | Phụ thuộc bắt buộc chưa được kiểm soát, fallback có thể tạo dữ liệu sai hoặc chưa có cách ứng phó trong giới hạn rủi ro |

Một phụ thuộc optional không tự động làm rủi ro thấp. Nếu nó có thể gây cạn tài nguyên, tạo retry storm hoặc làm chậm toàn bộ caller, nó vẫn có thể là nguồn gây outage. Ngược lại, một phụ thuộc mandatory không nhất thiết làm dịch vụ không thể phát hành nếu đã có dự phòng độc lập, failover được kiểm chứng và runbook đầy đủ.

## 12. Ví dụ tổng hợp: dịch vụ đặt hàng khi một số phụ thuộc lỗi

Một nền tảng thương mại điện tử muốn duy trì khả năng đặt hàng khi recommendation service hoặc email provider gặp sự cố. Đội thiết kế các chế độ:

- Recommendation lỗi: ẩn khu vực gợi ý; checkout và giá vẫn hoạt động.
- Email lỗi: lưu sự kiện gửi thông báo vào outbox; worker gửi lại khi provider phục hồi.
- Pricing lỗi: không xác nhận checkout nếu không có giá hợp lệ; không dùng giá cache quá freshness limit.
- Inventory lỗi: có thể tiếp tục xem catalog nhưng không cam kết giữ hàng hoặc thời gian giao nếu chưa có xác nhận.
- Payment provider timeout: giữ giao dịch ở trạng thái chưa xác định, truy vấn hoặc đối soát trước khi retry.
- Database lỗi: không xác nhận đơn nếu chưa ghi bền vững; kích hoạt runbook database và phục hồi.

Bảng vận hành:

| Phụ thuộc lỗi | Trải nghiệm người dùng | Hành động hệ thống | Tín hiệu vận hành |
|---|---|---|---|
| Recommendation | Không có gợi ý cá nhân hóa | Tắt module gợi ý | Fallback count, dependency latency |
| Email | Đơn vẫn được tạo, email đến chậm | Outbox và retry có giới hạn | Queue depth, oldest event age, delivery failures |
| Pricing | Không thể hoàn tất checkout | Từ chối có giải thích, giữ giỏ hàng | Pricing error rate, checkout rejection |
| Inventory | Có thể xem sản phẩm nhưng không xác nhận giữ hàng | Giới hạn bước đặt hàng theo chính sách | Inventory timeout, reservation failure |
| Payment | Trạng thái giao dịch đang xác minh | Pending/unknown, idempotency và reconciliation | Pending age, provider timeout, duplicate detection |
| Database | Không thể xác nhận đơn | Fail-safe, kích hoạt quy trình phục hồi | DB health, connection errors, recovery duration |

Sau khi provider phục hồi, hệ thống không nên đồng loạt phát lại mọi request mà không giới hạn. Cần điều tiết tốc độ, ưu tiên message theo nghiệp vụ, theo dõi backlog và bảo đảm xử lý idempotent. Đội vận hành cần xác nhận queue đã giảm, giao dịch pending đã được đối soát và các SLI/SLO trở lại mức bình thường trước khi đóng incident hoặc tắt chế độ suy giảm.

## 13. Những sai lầm thường gặp

**Gắn nhãn optional vì chức năng không nằm trên đường request chính.** Một consumer bất đồng bộ có thể xử lý sổ cái, giữ hàng hoặc đồng bộ dữ liệu bắt buộc. Cần đánh giá hậu quả nếu công việc không được thực hiện đúng hạn.

**Dùng cache cho mọi phụ thuộc.** Dữ liệu stale có thể phù hợp với catalog nhưng không phù hợp với giá, số dư, quyền truy cập hoặc trạng thái thanh toán. Mỗi loại dữ liệu cần freshness policy.

**Retry vô hạn để tăng tỷ lệ thành công.** Retry không giới hạn có thể làm provider quá tải và kéo sập caller. Cần timeout, backoff, jitter, retry budget và circuit breaker.

**Coi timeout là thất bại chắc chắn.** Với thao tác ghi hoặc thanh toán, kết quả có thể chưa xác định. Cần idempotency, query status và reconciliation.

**Bỏ qua kiểm tra bảo mật trong chế độ suy giảm.** Fallback không được bỏ qua authorization, validation hoặc chính sách dữ liệu bắt buộc.

**Có queue nhưng không có giới hạn.** Backlog có thể tăng vô hạn, làm cạn storage và kéo dài thời gian phục hồi. Cần capacity, retention, alert và dead-letter handling.

**Không kiểm thử quá trình quay lại bình thường.** Provider phục hồi có thể tạo burst traffic hoặc xử lý trùng khi backlog được phát lại. Recovery là một phần của kịch bản kiểm thử.

**Không thông báo trạng thái suy giảm.** Người dùng hoặc client có thể hiểu nhầm một kết quả pending là hoàn tất. API và giao diện cần biểu đạt đúng trạng thái.

**Không cập nhật phân loại khi nghiệp vụ thay đổi.** Một chức năng từng tùy chọn có thể trở thành bắt buộc sau khi cam kết mới được đưa ra. Dependency profile cần được rà soát theo thay đổi.

## Kết luận

Phân loại phụ thuộc bắt buộc và tùy chọn phải bắt đầu từ kết quả nghiệp vụ của từng chức năng. Phụ thuộc bắt buộc cần được kiểm soát để hệ thống không tạo kết quả sai khi thiếu nó; phụ thuộc tùy chọn có thể được bỏ qua, trì hoãn hoặc thay thế nếu quy tắc nghiệp vụ cho phép. Chức năng có thể suy giảm cần có chế độ rõ ràng, giới hạn dữ liệu và thời gian, cách thông báo, owner cùng điều kiện phục hồi.

Một dependency inventory có giá trị khi liên kết từng phụ thuộc với chức năng, mức criticality, hành vi lỗi, dữ liệu, SLI/SLO và người chịu trách nhiệm. Kiểm thử cả lúc phụ thuộc lỗi và lúc phục hồi giúp xác nhận graceful degradation thực sự bảo vệ dịch vụ. Những bằng chứng này cho phép ORR đánh giá rủi ro thực tế và quyết định triển khai, bàn giao một cách có kiểm soát.

