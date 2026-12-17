# Phối hợp ghi nhận dữ liệu phía client và server để giảm thiếu hụt

> **Trọng tâm bài học:** Phối hợp sự kiện client và server để phân biệt ý định, kết quả nghiệp vụ đã xác nhận và trải nghiệm được quan sát. **Nguyên tắc cốt lõi:** Chốt ngữ nghĩa, nguồn chuẩn, khóa nối và phạm vi trước khi đối soát; không cộng hai nguồn để đếm thành công và không coi thiếu quan sát là thất bại sản phẩm.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân vai client và server cho từng loại câu hỏi đo lường.
- Thiết kế hợp đồng sự kiện với khóa nối, quy tắc chống đếm trùng và nguồn chuẩn rõ ràng.
- Giải thích các nguyên nhân thiếu dữ liệu từ lúc thao tác đến lúc lên báo cáo.
- Lập phép đối soát có cùng phạm vi, thời gian và đơn vị đếm.
- Chuyển kết quả đối soát thành hành động sản phẩm mà không nhầm lỗi quan sát với lỗi trải nghiệm.

## 1. Trước khi sửa thiếu dữ liệu, hãy xác định đang thiếu điều gì

Một người dùng bấm **Tạo dự án**, ứng dụng gửi yêu cầu và server lưu thành công. Nhưng ngay trước khi giao diện gửi sự kiện phân tích, người dùng đóng ứng dụng. Hệ thống có một dự án mới, còn biểu đồ dựa trên sự kiện client lại không ghi nhận lần thành công đó.

Chiều ngược lại cũng xảy ra: giao diện hiển thị thành công theo cơ chế cập nhật lạc quan, nhưng server từ chối yêu cầu vì người dùng không còn quyền. Biểu đồ client tăng trong khi kết quả nghiệp vụ không tồn tại.

Với người làm Product Management, hai tình huống này ảnh hưởng trực tiếp đến việc đánh giá vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng và quyết định phát hành. Mục tiêu của việc phối hợp hai phía là biết rõ **người dùng đã làm gì, hệ thống đã hoàn tất điều gì và phần nào chưa quan sát được**, thay vì cộng thêm càng nhiều sự kiện càng tốt.

### 1.1. Một hành trình có nhiều sự thật khác nhau

Ví dụ xuyên suốt là sản phẩm quản lý công việc, trong đó người dùng mới cần tạo dự án đầu tiên để bắt đầu cộng tác. Một lượt tạo dự án có các mốc:

| Mốc | Câu hỏi trả lời được | Phía quan sát phù hợp |
|---|---|---|
| Biểu mẫu được hiển thị | Người dùng đã được tiếp xúc với giao diện chưa? | Client |
| Người dùng gửi biểu mẫu | Có ý định thực hiện hành động không? | Client |
| Server nhận yêu cầu | Yêu cầu đã tới hệ thống chưa? | Server |
| Giao dịch lưu dự án được xác nhận | Kết quả nghiệp vụ đã tồn tại chưa? | Server và dữ liệu nghiệp vụ |
| Client nhận phản hồi hợp lệ | Kết quả có quay về thiết bị không? | Client |
| Giao diện xác nhận được hiển thị | Người dùng có cơ hội nhận biết thành công không? | Client |

Sự kiện `project_create_submitted` và `project_created` không phải hai bản ghi thay thế cho nhau. Sự kiện đầu nói về ý định gửi, sự kiện sau nói về kết quả đã được xác nhận. Chênh lệch giữa chúng có thể phản ánh lỗi nghiệp vụ, lỗi kết nối, thử lại, khác biệt phạm vi hoặc thiếu dữ liệu.

Server cũng không thể tự biết một thành phần giao diện đã thực sự hiển thị trên thiết bị. Phản hồi HTTP thành công không chứng minh người dùng đã nhìn thấy thông báo. Ngược lại, một thao tác client không chứng minh dữ liệu đã được lưu bền vững.

### 1.2. Bốn loại vấn đề cần phân biệt

1. **Không phát sinh sự kiện:** mã ghi nhận chưa chạy, bị bỏ sót ở một nhánh hoặc bị chặn theo lựa chọn quyền riêng tư.
2. **Phát sinh nhưng chưa đến nơi:** mất mạng, hàng đợi chưa gửi, tiến trình bị đóng hoặc hệ thống tiếp nhận chưa xử lý xong.
3. **Đã đến nhưng chưa dùng được:** sai schema, thiếu định danh, sai kiểu dữ liệu, dữ liệu bị đưa vào vùng cách ly hoặc chưa nối được bảng.
4. **Đã dùng được nhưng báo cáo loại bỏ:** bộ lọc không đồng nhất, cửa sổ thời gian khác nhau, xử lý trùng sai hoặc định nghĩa chỉ số không khớp.

Trường hợp bị loại đúng theo phạm vi phân tích không phải mất dữ liệu. Ví dụ, báo cáo chỉ xét người dùng đồng ý phân tích hành vi thì sự kiện của người không đồng ý không thuộc tập kỳ vọng. Cần ghi rõ giới hạn đại diện của báo cáo, không tìm cách thu lại từ server để lách giới hạn đó.

### 1.3. Không dùng một tỷ lệ duy nhất cho mọi nghĩa của “đủ”

Có ít nhất ba câu hỏi độc lập:

- **Độ phủ kết quả nghiệp vụ:** bao nhiêu kết quả đã hoàn tất xuất hiện trong dữ liệu phân tích?
- **Độ phủ quan sát trải nghiệm:** bao nhiêu bước giao diện có tín hiệu client có thể sử dụng?
- **Độ phủ liên kết:** bao nhiêu bản ghi đủ điều kiện nối được thành hành trình xuyên hai phía?

Một hệ thống có thể đếm đầy đủ dự án được tạo nhưng vẫn thiếu dữ liệu về biểu mẫu. Nó cũng có thể ghi nhận gần đủ lượt bấm mà thiếu hàng loạt kết quả server. Cần chọn cách kiểm tra theo câu hỏi quyết định sản phẩm, không theo số lượng sự kiện thu được.

## 2. Lập hợp đồng đo lường trước khi triển khai

Product Manager cùng kỹ sư client, kỹ sư backend và người phụ trách dữ liệu nên chốt một hợp đồng đo lường ngắn cho hành trình quan trọng. Hợp đồng mô tả ý nghĩa, không chỉ liệt kê tên sự kiện.

### 2.1. Bảng sự kiện mẫu

| Sự kiện | Điều kiện phát | Ý nghĩa được cam kết | Không được suy ra |
|---|---|---|---|
| `project_form_viewed` | Biểu mẫu đạt điều kiện hiển thị đã thống nhất | Có cơ hội tương tác với biểu mẫu | Người dùng đã đọc hoặc hiểu nội dung |
| `project_create_submitted` | Người dùng gửi một thao tác hợp lệ tại client | Một lần gửi có chủ đích | Server đã nhận hoặc lưu thành công |
| `project_create_received` | Server nhận và nhận diện được yêu cầu | Yêu cầu tới cổng xử lý đã định nghĩa | Giao dịch nghiệp vụ thành công |
| `project_created` | Giao dịch tạo dự án đã commit | Kết quả tạo dự án đã được xác nhận | Giao diện đã phản ánh kết quả |
| `project_create_confirmation_viewed` | Client đã hiển thị trạng thái xác nhận theo tiêu chí đã chốt | Quan sát được bước xác nhận tại client | Mọi lượt server thành công đều có sự kiện này |

Không cần mọi sản phẩm đều phát đủ năm sự kiện. Chọn mức chi tiết phục vụ câu hỏi thật. Nếu không cần đo thời điểm tiếp nhận ở tầng ứng dụng, có thể dùng dữ liệu vận hành tương ứng để chẩn đoán thay vì thêm một sự kiện phân tích mới.

### 2.2. Chọn nguồn chuẩn theo từng chỉ số

Với **số dự án tạo thành công**, nguồn chuẩn nên là bằng chứng nghiệp vụ về lần tạo đã được xác nhận; sự kiện server là đường chuyển thông tin đó tới hệ thống phân tích. Không coi chính đường chuyển đang được kiểm tra là bằng chứng duy nhất rằng nó không thiếu dữ liệu.

Với **tỷ lệ người dùng thấy xác nhận sau khi tạo**, nguồn dữ liệu phải kết hợp kết quả server và quan sát client. Phần không có sự kiện xác nhận cần được gọi là “chưa quan sát được xác nhận”, chưa thể đồng nhất với “không thấy xác nhận”.

Với **tỷ lệ hoàn tất biểu mẫu**, phải định nghĩa mẫu số là người dùng, phiên, lần mở biểu mẫu hay thao tác. Các đơn vị này không thể thay nhau. Một người có thể mở biểu mẫu nhiều lần và gửi lại một thao tác do mạng chập chờn.

Một thẻ chỉ số hữu ích gồm:

- Câu hỏi sản phẩm và quyết định sẽ dùng kết quả này.
- Tử số, mẫu số và đơn vị đếm.
- Điều kiện thành công hoặc thất bại.
- Nguồn chuẩn cho từng thành phần.
- Khóa nối giữa hai phía và quy tắc gộp định danh.
- Mốc thời gian, múi giờ và thời gian chờ dữ liệu đến muộn.
- Kênh, phiên bản, nhóm người dùng và các trường hợp loại trừ.
- Quy tắc xử lý thử lại, sự kiện trùng, dữ liệu đến sai thứ tự và dữ liệu thiếu.
- Chủ sở hữu và tiêu chí cần cảnh báo.

### 2.3. Giữ kết quả nghiệp vụ tách khỏi chỉ số trải nghiệm

Chỉ số kích hoạt có thể được định nghĩa là “người dùng tạo thành công dự án đầu tiên trong bảy ngày sau đăng ký”. Khi đó:

- Việc tạo được xác định từ kết quả nghiệp vụ đã xác nhận.
- Đơn vị là người dùng, không phải số dự án hay số sự kiện.
- Ngày đăng ký và ngày tạo dùng quy tắc thời gian nhất quán.
- Những người chưa đủ bảy ngày quan sát phải được đánh dấu là nhóm chưa trưởng thành, không coi là đã thất bại.
- Sự kiện client giúp giải thích các bước trước và sau lần tạo, không thay thế điều kiện thành công.

Việc thay nguồn tính số dự án từ client sang server có thể làm chỉ số tăng mà sản phẩm không hề cải thiện. Cần đánh dấu thời điểm thay định nghĩa và chạy so sánh song song trước khi dùng chuỗi mới để kết luận xu hướng.

## 3. Thiết kế đường đi của dữ liệu để có thể đối soát

```mermaid
flowchart TD
    V["Hiển thị biểu mẫu"] --> U["Người dùng gửi thao tác và operation_id"]
    U --> Q["Hàng đợi sự kiện client"]
    Q --> I["Điểm tiếp nhận phân tích"]
    U --> R["Server nhận và kiểm tra yêu cầu"]
    R --> T["Giao dịch lưu dự án và outbox"]
    T --> X["Chuyển sự kiện server sau commit"]
    X --> I
    T --> P["Phản hồi thành công về client"]
    P --> W["Client hiển thị xác nhận nếu còn hoạt động"]
    W --> Q
    T --> B["Lịch sử kết quả nghiệp vụ độc lập"]
    I --> RAW["Dữ liệu sự kiện thô"]
    RAW --> SC["Kiểm tra schema"]
    SC --> D["Khử trùng và chuẩn hóa"]
    D --> RE["Đối soát cùng phạm vi và đơn vị đếm"]
    B --> RE
    RE --> REPORT["Báo cáo có độ phủ và trạng thái dữ liệu"]
```

Trong sơ đồ này, outbox là bảng hoặc cơ chế lưu thông điệp cần chuyển đi cùng giao dịch nghiệp vụ. Chi tiết triển khai do đội kỹ thuật chọn. Điểm quan trọng đối với PM là có thể biết dữ liệu dừng ở đâu, bên nào chịu trách nhiệm và chỉ số bị ảnh hưởng ra sao.

Giữ được thông tin nguồn ở từng bản ghi là rất quan trọng. Sau khi chuẩn hóa, vẫn cần phân biệt `source = client` và `source = server`. Nếu gộp hai nguồn mà xóa dấu vết, nhóm sẽ khó phát hiện đường nào đang mất dữ liệu.

Không lấy tổng số dòng client cộng tổng số dòng server để tính số lượt thành công. Một kết quả có thể xuất hiện ở cả hai phía, một phía có thể phát nhiều loại sự kiện, và một sự kiện có thể được gửi lại nhiều lần.

## 4. Khóa nối và cấu trúc sự kiện tối thiểu

### 4.1. Mỗi loại ID có một vai trò

| Trường | Vai trò | Quy tắc cần thống nhất |
|---|---|---|
| `event_id` | Nhận diện một sự kiện logic | Gửi lại cùng sự kiện giữ nguyên ID; sự kiện khác có ID khác |
| `operation_id` | Nhận diện một thao tác nghiệp vụ xuyên client và server | Giữ ổn định khi thử lại cùng ý định; thao tác mới dùng ID mới |
| `request_id` | Nhận diện một lần gửi yêu cầu | Có thể thay đổi giữa các lần thử lại của cùng thao tác |
| `entity_id` | Nhận diện kết quả được tạo, như dự án | Có sau khi server xác nhận; không thay thế khóa của bước trước khi tạo |
| `user_id` | Định danh tài khoản trong phạm vi cho phép | Dùng định danh nội bộ phù hợp, không dùng email làm khóa mặc định |
| `anonymous_id` | Liên kết quan sát trước đăng nhập nếu được phép | Không tự động suy luận rằng nhiều thiết bị thuộc cùng một người |
| `schema_version` | Phân biệt các phiên bản hợp đồng sự kiện | Thay đổi ngữ nghĩa phải được quản lý, không sửa lặng lẽ |

`operation_id` không nhất thiết tự động là khóa chống tạo trùng của API. Nếu muốn dùng cho mục đích đó, backend phải có hợp đồng idempotency rõ ràng: phạm vi khóa, thời hạn lưu, cách trả lại kết quả cũ và cách xử lý khi cùng khóa đi kèm nội dung khác. Chỉ đính kèm một ID trong payload không tạo ra bảo đảm này.

Ví dụ: client gửi yêu cầu tạo dự án, không nhận được phản hồi rồi gửi lại. Hai lần truyền có hai `request_id`, nhưng vẫn dùng một `operation_id`. Nếu giao dịch đầu đã thành công, hệ thống cần nhận ra yêu cầu thử lại theo hợp đồng đã thống nhất để tránh tạo hai dự án ngoài ý muốn.

### 4.2. Ví dụ hai sự kiện liên quan

Dưới đây là dữ liệu minh họa, không phải schema bắt buộc của một công cụ cụ thể.

```json
{
  "event_name": "project_create_submitted",
  "event_id": "evt-client-a7",
  "operation_id": "op-83b",
  "source": "client",
  "platform": "web",
  "schema_version": 1,
  "user_id": "usr-42",
  "occurred_at": "2026-04-10T09:00:00Z",
  "client_build": "web-example-12",
  "properties": {
    "entry_point": "onboarding",
    "template_type": "blank"
  }
}
```

```json
{
  "event_name": "project_created",
  "event_id": "evt-server-f9",
  "operation_id": "op-83b",
  "source": "server",
  "schema_version": 1,
  "user_id": "usr-42",
  "entity_id": "project-204",
  "occurred_at": "2026-04-10T09:00:01Z",
  "properties": {
    "origin": "web",
    "entry_point": "onboarding",
    "template_type": "blank"
  }
}
```

Hai sự kiện có hai `event_id` khác nhau vì diễn tả hai mốc khác nhau. Cùng `operation_id` cho phép nối hành trình. Hệ thống tiếp nhận nên bổ sung `received_at` đáng tin cậy và giữ nguồn gốc timestamp, thay vì trông chờ thiết bị tự cung cấp toàn bộ thông tin thời gian.

Những thuộc tính client chuyển sang server như `entry_point` cần có quy tắc kiểm tra và danh sách giá trị hợp lệ. Backend không được tin các trường này để quyết định quyền hoặc xác nhận thành công. Nếu nguồn chiến dịch hay biến thể thử nghiệm chưa có hoặc chưa xác minh, ghi nhận là chưa biết, không tự gán giá trị mặc định có vẻ hợp lý.

### 4.3. Khử trùng không chỉ là xóa các dòng giống nhau

Có hai lớp khác nhau:

1. **Trùng do truyền lại:** cùng `source` và `event_id` đến nhiều lần. Tầng tiếp nhận hoặc xử lý dữ liệu cần nhận ra đây là một sự kiện logic.
2. **Trùng nghiệp vụ:** nhiều sự kiện có `event_id` khác nhau nhưng cùng nói về một kết quả. Với bài toán này, có thể cần ràng buộc một `project_created` cho một `operation_id` đã hoàn tất, hoặc đối chiếu theo khóa kết quả nghiệp vụ.

Quy tắc phải bám theo ngữ nghĩa. Không áp dụng “giữ một dòng cho mỗi người dùng mỗi ngày” vì người dùng có thể tạo nhiều dự án hợp lệ. Cũng không khử trùng client và server chỉ vì cùng `operation_id`: sự kiện gửi biểu mẫu và sự kiện tạo thành công đều cần được giữ.

Khi nối, hãy đưa mỗi phía về đúng mức chi tiết trước. Nếu một thao tác có ba bản ghi gửi lại ở client và hai dòng server, phép nối thô theo `operation_id` có thể sinh sáu dòng. Đếm trên bảng nối đó sẽ làm phình kết quả dù số thao tác thật chỉ là một.

## 5. Giảm thiếu hụt ở từng phía

### 5.1. Client: giảm nguy cơ mất tín hiệu, không hứa thu đủ tuyệt đối

Các biện pháp thường cần được cân nhắc:

- Ghi sự kiện vào hàng đợi bền vững phù hợp trước khi phụ thuộc vào một lần truyền mạng.
- Gửi theo lô có kiểm soát để cân bằng độ trễ, tài nguyên và chi phí.
- Thử lại khi lỗi tạm thời, có giãn thời gian và giới hạn rõ ràng.
- Giữ nguyên `event_id` khi gửi lại cùng sự kiện.
- Theo dõi tuổi bản ghi chờ gửi, số bản ghi quá hạn và lý do bị loại.
- Thiết kế việc chuyển tài khoản để sự kiện của tài khoản trước không bị gán cho tài khoản sau.
- Kiểm thử trường hợp mất mạng, chuyển nền, đóng ứng dụng và phản hồi API bị mất.

Không lấy thời điểm đóng trang hoặc thoát ứng dụng làm cơ hội gửi duy nhất. Các tín hiệu vòng đời không phải lúc nào cũng được thực thi đầy đủ. Dữ liệu cũng có thể mất khi người dùng xóa dữ liệu ứng dụng, thiết bị hỏng hoặc hàng đợi hết hạn.

Nếu API nghiệp vụ có thể hoạt động ngoại tuyến, cần tách rõ:

- Người dùng tạo bản nháp hoặc yêu cầu cục bộ.
- Hệ thống đang chờ đồng bộ.
- Server đã chấp nhận kết quả cuối cùng.

Hiển thị một dự án cục bộ chưa đồng bộ không được ghi thành kết quả nghiệp vụ server đã xác nhận.

### 5.2. Server: tránh khoảng trống giữa commit và phát sự kiện

Cách làm mong manh là thực hiện hai thao tác độc lập:

```text
1. Ghi dự án vào cơ sở dữ liệu.
2. Gửi sự kiện project_created đến hệ thống phân tích.
```

Nếu server dừng sau bước 1, dự án tồn tại nhưng sự kiện không được gửi. Nếu gửi sự kiện trước bước lưu rồi giao dịch thất bại, hệ thống phân tích có thể ghi nhận một thành công không tồn tại.

Một hướng xử lý là **transactional outbox**:

```text
Trong cùng một giao dịch:
- Ghi kết quả nghiệp vụ.
- Ghi thông điệp cần phát vào outbox.

Sau khi giao dịch commit:
- Tiến trình chuyển tiếp đọc outbox.
- Chuyển thông điệp tới điểm tiếp nhận.
- Đánh dấu hoặc quản lý tiến độ chuyển theo cơ chế đã chọn.
```

Cách này thu hẹp rủi ro mất sự kiện do ghi hai nơi không đồng bộ, với điều kiện dữ liệu nghiệp vụ và outbox thật sự nằm trong ranh giới giao dịch được bảo đảm. Outbox vẫn cần giám sát tồn đọng, xử lý lỗi và cơ chế khử trùng ở đầu nhận. Nếu tiến trình gửi xong rồi dừng trước khi ghi nhận đã gửi, sự kiện có thể được gửi lại. [Tài liệu AWS về transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) mô tả rủi ro ghi hai nơi và lưu ý thông điệp có thể bị lặp.

Vì vậy, “gửi ít nhất một lần rồi xử lý lặp an toàn” thường là cách mô tả thực tế hơn việc hứa rằng mọi tầng đều xử lý đúng một lần. PM nên hỏi đội kỹ thuật về bảo đảm ở từng ranh giới, không chỉ hỏi có dùng hàng đợi hay không.

### 5.3. Hệ thống dữ liệu: lưu lý do dữ liệu chưa vào báo cáo

Một sự kiện đã được điểm tiếp nhận nhận không có nghĩa đã sẵn sàng trong dashboard. Nó có thể bị giữ lại do schema, lỗi chuyển đổi hoặc chưa đến lịch cập nhật.

Cần quan sát được ít nhất:

- Số sự kiện nhận vào theo nguồn và loại.
- Số được chấp nhận, loại trùng, từ chối hoặc đưa vào vùng cách ly.
- Tỷ lệ thiếu các khóa quan trọng.
- Độ trễ từ lúc xảy ra đến lúc được nhận và đến lúc có thể truy vấn.
- Phiên bản sự kiện hoặc phiên bản ứng dụng đang phát dữ liệu lỗi.

Có thể bổ sung lại dữ liệu từ bằng chứng nghiệp vụ khi phù hợp, nhưng phải giữ thời điểm nghiệp vụ ban đầu, đánh dấu nguồn khôi phục, khử trùng và kiểm tra tác động đến các kỳ báo cáo cũ. Không tự dựng sự kiện “đã xem xác nhận” từ một giao dịch server: nguồn nghiệp vụ không chứa bằng chứng về việc hiển thị giao diện.

## 6. Đồng nhất định danh, thời gian, phạm vi và quyền riêng tư

### 6.1. Định danh phải gắn với thời điểm hành động

Một thiết bị có thể được nhiều tài khoản sử dụng. Một tài khoản có thể dùng nhiều thiết bị. Nếu người dùng đăng xuất rồi đăng nhập tài khoản khác, không được lấy trạng thái hiện tại để gán lại toàn bộ hàng đợi sự kiện cũ.

Tương tự, việc nối hành vi trước và sau đăng nhập cần quy tắc đã được chấp thuận. Không nối chỉ vì hai lượt dùng chung địa chỉ mạng hay có thuộc tính gần giống nhau. Sai liên kết có thể khiến người dùng A được tính là kích hoạt nhờ hành động của người dùng B.

Đối với chỉ số theo workspace hoặc tổ chức, cần giữ đúng workspace tại lúc phát sinh. Người dùng chuyển workspace sau đó không làm thay đổi nơi hành động đã xảy ra.

### 6.2. Tách các mốc thời gian

- `occurred_at`: thời điểm sự kiện được xác định là xảy ra theo nguồn tương ứng.
- `received_at`: thời điểm hệ thống tiếp nhận nhận sự kiện.
- `processed_at`: thời điểm dữ liệu hoàn thành bước xử lý đã định nghĩa.
- Thời điểm commit nghiệp vụ: mốc xác nhận kết quả, lấy từ hệ thống nghiệp vụ phù hợp.

Đồng hồ thiết bị có thể sai. Sự kiện có thể đến muộn hoặc đến sai thứ tự. Đừng loại một hành trình chỉ vì bản ghi client nhận vào kho dữ liệu sau sự kiện server. Thứ tự nhận vào không nhất thiết là thứ tự xảy ra.

Với đối soát số dự án tạo thành công, có thể gán nhóm ngày theo thời điểm commit server. Sau đó tìm sự kiện client liên quan bằng `operation_id`, kể cả khi chúng được tiếp nhận vào ngày hôm sau. Nếu lọc độc lập hai bảng theo ngày tiếp nhận rồi so sánh, nhóm sẽ tạo ra chênh lệch giả quanh ranh giới ngày.

Không lấy chênh lệch timestamp client và server làm độ trễ mạng chính xác khi chưa xử lý sai lệch đồng hồ. Nếu cần đo trải nghiệm chờ, đội kỹ thuật nên thống nhất cách đo phù hợp ở thiết bị; nếu cần đo xử lý server, dùng mốc đo phía server.

### 6.3. So sánh đúng tập đủ điều kiện

Trước khi đối soát, cần đồng nhất:

- Môi trường thật hay thử nghiệm.
- Kênh web, ứng dụng hay tích hợp API.
- Tài khoản nội bộ, bot và dữ liệu chạy kiểm thử.
- Loại thao tác, loại kết quả và phiên bản tính năng.
- Quy tắc quyền riêng tư áp dụng cho phân tích này.
- Sampling, tức chỉ thu một phần sự kiện theo quy tắc đã định.
- Cửa sổ thời gian và mức trưởng thành dữ liệu.

Nếu server gồm cả dự án do tích hợp API tạo, còn client chỉ có người dùng web và ứng dụng, chênh lệch không nói lên mức mất dữ liệu client. Nếu một nguồn có sampling, không so trực tiếp số dòng với nguồn thu toàn bộ. Đối soát từng thao tác thường cần tập kiểm tra không sampling, hoặc một phương pháp ước lượng phù hợp và được ghi rõ.

### 6.4. Giảm thiếu hụt không đồng nghĩa thu thêm dữ liệu cá nhân

Chỉ thu các thuộc tính cần cho câu hỏi đo lường. Trong ví dụ này thường không cần tên dự án, nội dung công việc, email hay văn bản tự do người dùng nhập. Dùng định danh nội bộ không làm dữ liệu tự động hết nhạy cảm; vẫn cần giới hạn truy cập, thời gian lưu và cách xử lý phù hợp.

Phân biệt dữ liệu nghiệp vụ cần để cung cấp dịch vụ với dữ liệu phân tích hành vi theo mục đích đã công bố. Server không phải đường vòng để tiếp tục thu sự kiện mà lựa chọn quyền riêng tư đang không cho phép. Khi phạm vi người dùng quan sát được thay đổi, nêu thay đổi đó cạnh chỉ số thay vì che bằng cách chuyển nguồn.

## 7. Đối soát bằng tập hợp và số liệu cụ thể

### 7.1. Chuẩn bị tập tham chiếu

Giả sử trong một ngày đã đủ thời gian chờ dữ liệu, đội sản phẩm xét các lượt tạo dự án:

- Chỉ từ web và ứng dụng của sản phẩm.
- Trong môi trường thật, loại tài khoản kiểm thử.
- Thuộc phạm vi phân tích được phép.
- Một thao tác hợp lệ tạo một dự án.
- Đếm theo `operation_id` đã chuẩn hóa và khử trùng.
- Gán ngày theo thời điểm giao dịch tạo dự án được xác nhận.

Ký hiệu:

- **B**: tập thao tác tạo dự án thành công theo bằng chứng nghiệp vụ độc lập.
- **S**: tập thao tác có sự kiện server `project_created` hợp lệ.
- **C**: tập thao tác có sự kiện client `project_create_confirmation_viewed` hợp lệ.

Tập B phải phản ánh được lịch sử tạo dự án trong kỳ. Nếu chỉ đếm các dự án hiện còn trong bảng trạng thái hiện tại, dự án đã bị xóa có thể biến mất và làm sai đối soát. Cần nguồn lịch sử hoặc cơ chế ghi nhận phù hợp với định nghĩa chỉ số.

### 7.2. Ví dụ đã khớp khóa và kiểm tra phạm vi

Giả sử S và C trong ví dụ đều đã được xác minh là thuộc B; các bản ghi không khớp B được kiểm tra riêng và ở đây không có.

| Quan sát | Số thao tác duy nhất |
|---|---:|
| B: nghiệp vụ xác nhận thành công | 10.000 |
| S: có sự kiện thành công server | 9.950 |
| C: có sự kiện xác nhận client | 9.150 |
| S ∩ C: xuất hiện ở cả hai nguồn sự kiện | 9.120 |

Suy ra:

```text
Có server, chưa có xác nhận client = 9.950 - 9.120 = 830
Có xác nhận client, chưa có server = 9.150 - 9.120 = 30
Có ít nhất một trong hai sự kiện = 9.950 + 9.150 - 9.120 = 9.980
Có trong B nhưng không có cả hai sự kiện = 10.000 - 9.980 = 20
```

Kiểm tra tổng phân nhóm:

```text
9.120 + 830 + 30 + 20 = 10.000
```

Các tỷ lệ có ý nghĩa khác nhau:

| Phép đo | Công thức trong ví dụ | Kết quả | Cách đọc |
|---|---|---:|---|
| Độ phủ sự kiện server so với nghiệp vụ | `count(S ∩ B) / count(B)` | 99,5% | Còn 50 kết quả nghiệp vụ chưa có sự kiện server hợp lệ |
| Độ phủ quan sát xác nhận client so với nghiệp vụ | `count(C ∩ B) / count(B)` | 91,5% | 850 kết quả chưa có quan sát xác nhận client |
| Tỷ lệ có ít nhất một nguồn sự kiện | `count((S ∪ C) ∩ B) / count(B)` | 99,8% | Hai nguồn bổ sung quan sát cho nhau, nhưng không thay thế ý nghĩa của nhau |
| Tỷ lệ nối được client trong tập server | `count(S ∩ C) / count(S)` | Khoảng 91,66% | Đây là tỷ lệ có điều kiện trên tập S, không phải độ phủ của toàn bộ B |

Nếu chỉ dùng C để đếm kết quả nghiệp vụ, báo cáo sẽ thiếu 850 trên 10.000 thao tác trong phạm vi này. Nếu cộng S và C, báo cáo sẽ ghi 19.100, do đếm lặp 9.120 thao tác xuất hiện ở cả hai nguồn.

Tuy nhiên, lấy hợp S ∪ C cũng chưa phải công thức thay thế tự động cho nguồn chuẩn B. Ngoài ví dụ được kiểm soát này, C có thể chứa sự kiện sai nghĩa, còn cả hai nguồn có thể thiếu cùng một nhóm. Phép hợp cần được kiểm tra với bằng chứng nghiệp vụ và không chứng minh rằng người dùng thật sự nhận được kết quả.

### 7.3. Đọc từng nhóm để chọn việc điều tra

**Nhóm 830 có server, chưa có client:** xem phản hồi có về tới thiết bị không, sự kiện client có được phát sau khi hiển thị không, có lỗi ứng dụng hay tồn đọng hàng đợi không. Chưa thể gọi cả nhóm là lỗi giao diện.

**Nhóm 30 có client, chưa có server:** vì các thao tác này đã được xác minh trong B, trọng tâm là đường chuyển hoặc xử lý sự kiện server, cùng khả năng sai khóa hay sai bộ lọc. Nếu không có xác minh B, còn phải điều tra client có phát xác nhận quá sớm hoặc dùng sai ý nghĩa thành công hay không.

**Nhóm 20 không có cả hai sự kiện:** vẫn là kết quả đã tồn tại trong B. Hai hệ thống cùng bỏ sót một nhóm có thể khiến việc chỉ đối chiếu client với server trông rất đẹp mà thực tế vẫn thiếu.

**Bản ghi S hoặc C không nối được B:** giữ thành nhóm riêng. Có thể do thời gian chưa trưởng thành, khóa hỏng, nhầm môi trường, hợp đồng sai hoặc nguồn tham chiếu không đầy đủ. Không xóa im lặng để tỷ lệ khớp tăng lên.

### 7.4. Chờ dữ liệu đến muộn và phân đoạn trước khi kết luận

Đặt thời gian chờ dựa trên phân bố độ trễ quan sát được, có khoảng đệm và ngoại lệ đã thống nhất. Ví dụ, nhóm có thể chốt số liệu sơ bộ sau một khoảng ngắn và chốt số liệu trưởng thành sau 24 giờ nếu dữ liệu thực tế phù hợp. Đây là lựa chọn vận hành minh họa, không phải mức mặc định đúng cho mọi sản phẩm.

Đối soát cả theo ngày xảy ra và ngày được nhận để nhận ra dữ liệu đang đến muộn. Các kỳ vẫn có thể được hiệu chỉnh nếu có dữ liệu rất muộn; báo cáo cần công bố quy tắc đóng kỳ hoặc cập nhật lại.

Sau đó phân đoạn theo nền tảng, phiên bản ứng dụng, kênh khởi tạo và trạng thái mạng nếu có dữ liệu phù hợp. Trung bình toàn sản phẩm có thể che việc một bản phát hành cụ thể gần như mất toàn bộ sự kiện. Tránh chia nhỏ đến mức nhóm có quá ít quan sát rồi diễn giải dao động ngẫu nhiên thành vấn đề lớn.

## 8. Chuyển thiết kế thành phối hợp công việc

### 8.1. Phân vai theo kết quả cần chịu trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| Product Manager | Nêu câu hỏi, định nghĩa thành công, chọn chỉ số cần tin cậy và quyết định khi dữ liệu thiếu |
| Kỹ sư client | Phát đúng mốc giao diện, giữ ngữ cảnh định danh, chuyển khóa nối và quản lý gửi lại |
| Kỹ sư backend | Xác nhận kết quả nghiệp vụ, xử lý thao tác lặp, phát sự kiện server gắn với kết quả |
| Người phụ trách dữ liệu | Kiểm tra schema, khử trùng, mô hình hóa phép nối, đối soát và công bố độ trễ |
| Kiểm thử và người phụ trách quyền riêng tư phù hợp | Xác minh tình huống biên, phạm vi dữ liệu và các giới hạn cần tuân thủ |

PM không cần tự chọn công nghệ hàng đợi, nhưng cần yêu cầu được bằng chứng cho câu hỏi: “Một kết quả đã lưu mà chưa vào báo cáo được phát hiện bằng cách nào, và ai sẽ xử lý?”

### 8.2. Triển khai từng hành trình quan trọng

Một trình tự thực tế:

1. Chọn hành trình ảnh hưởng trực tiếp đến quyết định, chẳng hạn kích hoạt người dùng mới.
2. Vẽ các mốc và đánh dấu nguồn nào thực sự quan sát được từng mốc.
3. Chốt hợp đồng sự kiện, khóa nối, phạm vi và nguồn tham chiếu.
4. Thống nhất việc xử lý thiếu, trùng, đến muộn, thử lại và quyền riêng tư.
5. Triển khai trên một phạm vi có thể kiểm soát, kiểm tra xuyên suốt từ thao tác đến bảng phân tích.
6. Chạy song song với cách đo cũ và đối soát bằng tập tham chiếu độc lập.
7. Ghi nhận khác biệt do sửa đo lường, không gộp vào tác động của tính năng.
8. Chuyển dashboard chính khi dữ liệu đáp ứng tiêu chí đã chốt, tiếp tục giám sát sau phát hành.

Tránh mở rộng ngay hàng trăm sự kiện khi một hành trình cơ bản chưa nối được. Số lượng sự kiện tăng nhanh có thể làm tăng chi phí và số lỗi định nghĩa, trong khi vấn đề ra quyết định vẫn chưa được giải quyết.

### 8.3. Kiểm thử theo kịch bản thay vì chỉ nhìn bảng điều khiển

| Kịch bản | Điều cần xác minh |
|---|---|
| Thao tác bình thường | Khóa nối xuyên suốt, một kết quả và đúng các mốc sự kiện |
| Mất phản hồi sau khi server đã commit | Thử lại không tạo thêm kết quả; có thể chưa có xác nhận client |
| Yêu cầu bị từ chối theo quy tắc nghiệp vụ | Không có `project_created`; có trạng thái từ chối phù hợp cho chẩn đoán |
| Client ngoại tuyến rồi kết nối lại | Phân biệt thời điểm xảy ra với thời điểm nhận; không đổi ID khi gửi lại |
| Client dừng sau khi gửi yêu cầu | Kết quả server vẫn được ghi nhận nếu đã hoàn tất; không tự suy ra giao diện xác nhận |
| Tiến trình phát sự kiện server tạm ngừng | Outbox tồn đọng được phát hiện và có thể phục hồi mà không đếm trùng |
| Gửi lặp cùng một sự kiện | Lớp phân tích giữ một sự kiện logic |
| Đăng xuất rồi đăng nhập tài khoản khác | Sự kiện không bị gán nhầm tài khoản |
| Phiên bản schema cũ và mới cùng tồn tại | Quy tắc xử lý rõ ràng, không làm mất dữ liệu âm thầm |
| Người dùng thay đổi lựa chọn phân tích | Dữ liệu được xử lý theo phạm vi đã định, không gửi bù trái lựa chọn |

Mục tiêu kiểm thử không phải mọi kịch bản đều xuất hiện đủ cả client lẫn server. Mục tiêu là mỗi kịch bản có kết quả đúng, phần thiếu có thể giải thích và chỉ số không bị hiểu sai.

### 8.4. Tiêu chí nghiệm thu nên gắn với rủi ro

Ví dụ tiêu chí minh họa cho hành trình này:

- Mọi loại sự kiện quan trọng có ý nghĩa và chủ sở hữu rõ ràng.
- Có thể nối xuyên nguồn trên tập kiểm thử xác định trước.
- Gửi lặp không làm tăng số thao tác thành công.
- Có báo cáo số bản ghi không nối được và lý do đã biết.
- Độ phủ server được kiểm tra với nguồn nghiệp vụ độc lập sau thời gian chờ.
- Dashboard thể hiện ngày dữ liệu, thời điểm cập nhật và trạng thái sơ bộ hay trưởng thành.
- Có người nhận cảnh báo, cách xác nhận sự cố và đường khôi phục dữ liệu phù hợp.

Ngưỡng như “cảnh báo khi độ phủ server dưới 99,9% trên nhóm đã trưởng thành” chỉ nên được dùng nếu phù hợp với độ quan trọng, quy mô và năng lực vận hành. Ngưỡng tỷ lệ cũng nên đi kèm số lượng tuyệt đối: thiếu một thao tác trên nhóm rất nhỏ khác với thiếu hàng nghìn thao tác trên nhóm lớn.

## 9. Xử lý chênh lệch mà không đưa ra quyết định sai

Khi thấy tỷ lệ chuyển đổi giảm đột ngột, một quy trình điều tra gọn có thể là:

1. **Kiểm tra định nghĩa:** dashboard, schema, bộ lọc hoặc nguồn tính có vừa thay đổi không?
2. **Kiểm tra độ mới:** dữ liệu client, server và nguồn tham chiếu đã đến đủ cửa sổ chưa?
3. **Kiểm tra sức khỏe dữ liệu:** lỗi tiếp nhận, sự kiện bị từ chối, tồn đọng và khóa nối thiếu có tăng không?
4. **Đối soát kết quả thật:** nghiệp vụ hoàn tất có giảm tương ứng không?
5. **Phân đoạn:** mức giảm tập trung ở nền tảng, bản phát hành hoặc kênh nào?
6. **Đối chiếu bằng chứng trải nghiệm:** lỗi ứng dụng, phản hồi hỗ trợ và quan sát hành trình có cùng chỉ về một vấn đề không?
7. **Quyết định và ghi chú:** sửa pipeline, sửa sản phẩm, tạm dừng kết luận thử nghiệm hay thực hiện thêm kiểm chứng.

Các cách diễn giải vội và biện pháp sửa cụ thể được tổng hợp trong mục **Lỗi thường gặp và cách sửa** bên dưới.

Đặc biệt trong thử nghiệm A/B, nếu một biến thể dùng luồng giao diện mới phát sự kiện khác đi, mức thiếu có thể lệch giữa các nhóm. Khi đó chênh lệch quan sát được có thể là lỗi đo lường. Kiểm tra độ phủ theo biến thể bằng quy tắc gán nhóm nhất quán trước khi tuyên bố biến thể thắng; dữ liệu server cũng phải có ngữ cảnh thử nghiệm hợp lệ nếu dùng làm nguồn kết quả.

Khi bằng chứng chưa đủ, cách diễn đạt đúng có thể là: “Kết quả nghiệp vụ chưa giảm, nhưng sự kiện xác nhận client đang thiếu ở một phiên bản. Chưa dùng chỉ số xác nhận để kết luận trải nghiệm cải thiện hay xấu đi cho đến khi xác minh đường ghi nhận.” Điều này giúp nhóm tiếp tục xử lý mà không tạo cảm giác chắc chắn giả.

## 10. Ví dụ hoàn chỉnh: bộ nghiệm thu đo lường tạo dự án

### Bối cảnh và đầu vào

Đội sản phẩm quản lý công việc muốn biết có đủ bằng chứng để chuyển dashboard **số lượt tạo dự án thành công** từ cách đo client cũ sang cách đo mới hay chưa. Đây là tình huống giả định, dùng lại bộ số liệu 10.000 thao tác ở mục 7 để đi trọn từ hợp đồng đến quyết định, không phải kết quả của một doanh nghiệp thật.

Nhóm chọn ngày nghiệp vụ 10/04/2026 theo UTC, chỉ web và ứng dụng, môi trường thật, loại tài khoản kiểm thử và chỉ xét phạm vi được phép phân tích. Nguồn lịch sử nghiệp vụ độc lập cho B = 10.000; sau khử trùng và xác minh thuộc B, S = 9.950, C = 9.150, giao hai tập = 9.120. Trong ca này, chờ đủ 24 giờ sau khi kết thúc ngày mới đánh giá nhóm trưởng thành; đây là giả định vận hành của ca, phải kiểm chứng độ trễ trước khi áp dụng thật.

### Sản phẩm đầu ra 1: hợp đồng và bảng nghiệm thu

| Thành phần | Quy tắc đã chốt trong ca mẫu | Người chịu trách nhiệm |
|---|---|---|
| Kết quả cần đo | Một thao tác tạo dự án đã commit là một thành công; đếm thao tác, không đếm người dùng | PM chốt định nghĩa; backend cung cấp bằng chứng |
| Nguồn chuẩn B | Lịch sử tạo dự án có khóa thao tác và thời điểm commit, kể cả dự án bị xóa về sau | Backend và dữ liệu |
| Sự kiện hai phía | Client phát gửi biểu mẫu và xác nhận hiển thị ở hai mốc riêng; server chỉ phát thành công sau commit | Client và backend |
| Khóa và schema | Dùng các trường ở mục 4; cùng ý định thử lại giữ operation_id, gửi lại cùng sự kiện giữ event_id, phân biệt source và schema_version | Client, backend và dữ liệu |
| Phạm vi và thời gian | Lọc B theo ngày commit UTC; tìm sự kiện liên quan bằng operation_id qua cửa sổ đến muộn; giữ cùng quy tắc đủ điều kiện | Dữ liệu |
| Khử trùng và phép nối | Khử trùng theo nguồn và event_id, kiểm tra trùng nghiệp vụ rồi mới đưa từng loại sự kiện về một dòng mỗi thao tác | Dữ liệu |
| Bản ghi bất thường | Thiếu khóa, sai schema hoặc không nối được B phải có nhóm điều tra; không xóa để làm đẹp tỷ lệ | Dữ liệu phối hợp bên phát |
| Quyền riêng tư | Không thu tên dự án, email hay nội dung tự do cho ca đo này; không phát bù hành vi ngoài phạm vi được phép | Các bên triển khai theo quy tắc đã phê duyệt |
| Điều kiện chuyển dashboard | Ngưỡng minh họa do nhóm chọn: độ phủ S so với B ít nhất 99,7% trên nhóm trưởng thành có ít nhất 1.000 thao tác; các kịch bản dưới đây phải qua | PM nghiệm thu cùng dữ liệu |

Bảng kiểm thử có thể giao trực tiếp cho nhóm kiểm thử:

| Given — Điều kiện ban đầu | When — Hành động hoặc sự cố | Then — Kết quả phải kiểm chứng |
|---|---|---|
| Tài khoản hợp lệ, thao tác mới và được phép phân tích | Server commit, client nhận kết quả và hiển thị xác nhận | B có một kết quả; một sự kiện logic mỗi mốc tương ứng; cùng operation_id, khác event_id giữa các mốc |
| Thao tác đã commit nhưng phản hồi bị mất | Client thử lại cùng ý định theo hợp đồng idempotency | B vẫn một kết quả; server trả kết quả cũ; không tăng lượt thành công; chỉ có C nếu thật sự hiển thị xác nhận |
| Yêu cầu không còn quyền tạo dự án | Server từ chối | Không có kết quả trong B và không phát project_created; sự kiện gửi không được chuyển nghĩa thành thành công |
| Dự án và outbox đã commit | Tiến trình chuyển sự kiện tạm ngừng rồi chạy lại | B vẫn có kết quả; tồn đọng được cảnh báo; gửi lại không tăng số thành công sau khử trùng |
| Kết quả thuộc ngày 10/04 theo commit | Client gửi sự kiện hợp lệ vào ngày 11/04 trong cửa sổ chờ | Nối trở về đúng thao tác và nhóm ngày 10/04; không ghi nhận thành một thành công mới của ngày nhận |
| Lựa chọn phân tích không cho phép phát sự kiện hành vi | Người dùng vẫn thực hiện nghiệp vụ được cung cấp | Không dùng server để phát bù hành vi bị cấm; tập phân tích áp dụng đúng quy tắc đủ điều kiện, không coi phần ngoài phạm vi là lỗi mất sự kiện |

### Sản phẩm đầu ra 2: báo cáo và quyết định

| Nhóm đã khớp B | Số thao tác | Việc tiếp theo |
|---|---:|---|
| Có cả S và C | 9.120 | Giữ làm tập kiểm tra đường đi bình thường |
| Chỉ có S | 830 | Phân đoạn theo phiên bản; kiểm tra phản hồi, hiển thị và hàng đợi client |
| Chỉ có C | 30 | B đã xác nhận thành công, nên truy vết sự kiện server và khóa nối trước |
| Không có cả S lẫn C | 20 | Dùng lịch sử nghiệp vụ truy vết điểm mù chung của hai đường |
| Tổng B | 10.000 | Dùng cho số lượt tạo thành công theo định nghĩa đã chốt |

Báo cáo nghiệm thu ghi: **S phủ 99,5%; C phủ 91,5%; ít nhất một nguồn sự kiện phủ 99,8%**. Còn 50 kết quả thiếu sự kiện server, gồm 30 chỉ có C và 20 không có nguồn nào; còn 850 kết quả chưa có quan sát xác nhận client, gồm 830 chỉ có S và 20 không có nguồn nào.

**Quyết định mẫu:** Chưa chuyển dashboard thành công sang chỉ dùng sự kiện server vì 99,5% thấp hơn ngưỡng minh họa 99,7%. Tạm giữ B làm nguồn tính thành công, giao backend và dữ liệu truy vết 50 thao tác; nhóm client kiểm tra 850 thao tác chưa có C nhưng không gán tất cả thành lỗi hiển thị. Sau sửa hoặc khôi phục hợp lệ, chạy lại cùng hợp đồng và cùng ca kiểm thử. Đây là quyết định về độ tin cậy đo lường, chưa phải kết luận rằng tính năng tốt hay xấu và không tự động yêu cầu dừng phát hành sản phẩm.

### Phân tích lựa chọn thiết kế và ngoại lệ

1. **Tách B khỏi đường phát sự kiện:** Nếu tự dùng S kiểm tra độ phủ của chính S, nhóm 20 thiếu cả hai nguồn sẽ không lộ ra. Lịch sử nghiệp vụ là đối chứng cho kết quả, không phải bằng chứng người dùng đã thấy giao diện.
2. **Giữ hai lớp ID và mốc phát khác nhau:** event_id giúp chống lặp khi truyền; operation_id giúp nối và kiểm tra một kết quả nghiệp vụ. Gộp hai mốc khác nghĩa sẽ mất thông tin về chỗ hành trình bị gián đoạn.
3. **Chốt cửa sổ trước khi đánh giá ngưỡng:** Đợi nhóm trưởng thành và lọc theo commit tránh tạo báo động giả do sự kiện đến ngày hôm sau. Ngưỡng 99,7% chỉ là tiêu chí nhóm chọn trong ca, không phải chuẩn chung của ngành.
4. **Giữ trạng thái chưa quan sát:** Nếu client đóng ngay sau commit, B có thể vẫn thành công trong khi C vắng mặt. Khôi phục sự kiện server từ bằng chứng hợp lệ, đánh dấu nguồn khôi phục và khử trùng; không dựng C vì không có bằng chứng hiển thị. Nếu sau này S hoặc C xuất hiện nhưng không nối được B, chuyển sang nhóm bất thường để kiểm tra khóa, cửa sổ hoặc nguồn B, không ép bản ghi vào nhóm thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thấy C thấp hơn S liền kết luận ứng dụng bị lỗi | Sự kiện có thể mất, chậm hoặc khác phạm vi; sửa giao diện có thể không chữa đúng nguyên nhân | Đồng nhất tập và độ trễ, truy vết mẫu. Sai: “850 lượt lỗi hiển thị” → Đúng: “850 lượt chưa có quan sát xác nhận, cần xác minh” |
| Hai nguồn khớp nên tuyên bố không thiếu | Cả hai có thể cùng bỏ sót một nhóm, khiến dashboard nhìn có vẻ nhất quán nhưng không đủ | Đối chiếu B độc lập; ví dụ S = C = 980, B = 1.000 vẫn có 20 kết quả thiếu cả hai |
| Chuyển sang server làm chỉ số tăng rồi ghi là hiệu quả tính năng | Thay phương pháp đo bị trộn với tác động sản phẩm, dẫn tới ưu tiên sai | Chạy song song hai cách đo, ghi mốc đổi định nghĩa và so sánh trên cùng tập; chỉ đánh giá hiệu quả khi tách được tác động đo lường |
| Lấy server thay cho mọi mốc client | Server biết xử lý xong nhưng không biết giao diện đã hiển thị, làm biến mất điểm nghẽn trải nghiệm | Giữ mốc client ở nơi cần quan sát. Sai: commit → “đã xem” → Đúng: commit → “nghiệp vụ thành công”, chỉ client đủ điều kiện mới phát xác nhận hiển thị |
| Điền mọi quan sát thiếu thành thất bại | Nhầm trạng thái chưa biết với kết quả thật, làm sai tỷ lệ và kết luận A/B nếu thiếu lệch giữa nhóm | Giữ cột trạng thái chưa quan sát, công bố độ phủ theo biến thể và nguồn; không tự thay null bằng thất bại nghiệp vụ |
| Xóa dòng không nối được để tỷ lệ khớp tăng | Có thể đang xóa dấu hiệu sai khóa, sai môi trường hoặc nguồn tham chiếu thiếu | Đưa dòng vào nhóm điều tra có số lượng, lý do và người xử lý; sửa theo bằng chứng rồi chạy đối soát lại |
| Cộng hai nguồn hoặc nối thô trước khi khử trùng | Một thao tác có thể sinh nhiều dòng, tạo phép nối nhiều-nhiều và phóng đại số thành công | Khử trùng từng sự kiện, chuẩn hóa mỗi loại về đúng mức chi tiết rồi nối; ba dòng client và hai dòng server không được biến thành sáu thành công |

## Bài thực hành

### Bài 1 — Đối soát cơ bản và giới hạn kết luận

Đội sản phẩm đang kiểm tra hành trình tạo dự án đầu tiên. Trong một nhóm ngày đã đủ thời gian chờ, dữ liệu sau đã được chuẩn hóa về một `operation_id` cho mỗi thao tác:

- Bằng chứng nghiệp vụ độc lập có **2.000** lượt tạo thành công.
- Có **1.980** thao tác có sự kiện `project_created` từ server.
- Có **1.900** thao tác có sự kiện xác nhận client.
- Có **1.890** thao tác xuất hiện ở cả hai nguồn sự kiện.
- Tất cả thao tác trong hai nguồn đều đã được xác minh thuộc 2.000 kết quả nghiệp vụ; không có bản ghi thừa ngoài tập tham chiếu.
- Các nguồn có cùng phạm vi kênh, quy tắc quyền riêng tư và cửa sổ nghiệp vụ.

Hãy trả lời:

1. Có bao nhiêu thao tác chỉ có sự kiện server, chỉ có sự kiện client và không có cả hai?
2. Độ phủ server và độ phủ quan sát xác nhận client so với nguồn nghiệp vụ là bao nhiêu?
3. Nếu cộng hai nguồn để tính thành công thì sai bao nhiêu? Nếu lấy hợp hai nguồn thì đã đủ thay nguồn chuẩn chưa?
4. Có thể kết luận bao nhiêu người dùng không thấy xác nhận không? Vì sao?
5. Chọn ba bước điều tra tiếp theo và viết một thông báo ngắn cho nhóm sản phẩm.

### Bài 2 — Thử lại và sự kiện trùng

Trong tập kiểm thử được phép phân tích, op-r1 có một kết quả commit trong B. Client gửi cùng sự kiện project_create_submitted với event_id e-c1 hai lần, rồi một sự kiện xác nhận hiển thị e-c2. Server gửi cùng project_created với event_id e-s1 hai lần. Hai yêu cầu HTTP của op-r1 có request_id khác nhau nhưng giữ nguyên operation_id. Một thao tác độc lập op-r2 chỉ có một sự kiện gửi e-c3; server từ chối quyền, không có kết quả trong B và không có sự kiện thành công.

**Đầu ra:** Tính tổng số dòng thô, số sự kiện logic sau khử trùng, số thao tác gửi và số thành công nghiệp vụ. Nêu khóa khử trùng, lý do không gộp e-c1 với e-s1 và một kiểm thử chứng minh thử lại không tạo thêm dự án.

### Bài 3 — Phạm vi và dữ liệu đến muộn

Lịch sử nghiệp vụ có 1.000 thao tác commit trong ngày D theo UTC, gồm bốn nhóm không giao nhau: 200 từ tích hợp API, 50 tài khoản kiểm thử, 150 ngoài phạm vi phân tích được phép và 600 thao tác web/ứng dụng đủ điều kiện. Báo cáo này chỉ xét nhóm 600. Sau cửa sổ chờ 24 giờ tính từ cuối ngày D, S có 594 và C có 580 thao tác duy nhất, tất cả đã khớp nhóm đủ điều kiện. Trong 580 thao tác của C có 15 sự kiện nhận vào ngày D+1, vẫn trong cửa sổ chờ; 565 nhận vào ngày D.

**Đầu ra:** Chọn mẫu số, tính hai độ phủ, giải thích số thiếu giả nếu chỉ lọc C theo ngày nhận D. Viết quy tắc gán ngày báo cáo và giải thích vì sao không được thu bù 150 thao tác ngoài phạm vi để tăng tỷ lệ.

### Bài 4 — Thiết kế gói điều tra cho quyết định sản phẩm

Một nhóm trưởng thành có B = 5.000, S = 4.975, C = 4.600 và giao S với C = 4.580; S và C đều đã xác minh thuộc B, cùng phạm vi và không sampling. Trong 400 thao tác chưa có C, có 300 dùng phiên bản mới, 100 dùng phiên bản cũ; chưa có tổng số thao tác đủ điều kiện ở từng phiên bản. Hàng đợi outbox đang có 80 bản ghi tồn đọng nhưng trộn nhiều ngày và loại sự kiện, chưa lọc về nhóm B này. PM đang cân nhắc có nên quay về phiên bản giao diện cũ hay không.

**Đầu ra:** Lập bốn nhóm đối soát và hai độ phủ; đề xuất ba bước điều tra theo thứ tự, ba tiêu chí Given–When–Then để nghiệm thu sửa đo lường và một thông báo tối đa bốn câu cho PM. Chỉ rõ dữ liệu còn thiếu trước khi so sánh rủi ro hai phiên bản, tại sao không lấy 80 bản ghi outbox trừ trực tiếp vào phần thiếu và điều gì có thể hoặc chưa thể kết luận về việc quay về phiên bản cũ. Không dựng sự kiện hiển thị khi chỉ có bằng chứng server.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

#### Bài 1 — Đối soát cơ bản và giới hạn kết luận

**Phân nhóm:**

```text
Chỉ server = 1.980 - 1.890 = 90
Chỉ client = 1.900 - 1.890 = 10
Có ít nhất một nguồn = 1.980 + 1.900 - 1.890 = 1.990
Không có cả hai = 2.000 - 1.990 = 10
Kiểm tra: 1.890 + 90 + 10 + 10 = 2.000
```

**Độ phủ:** server đạt `1.980 / 2.000 = 99%`; quan sát xác nhận client đạt `1.900 / 2.000 = 95%`. Trong phạm vi này, server thiếu sự kiện cho 20 kết quả, client thiếu quan sát xác nhận cho 100 kết quả.

**Đếm sai:** cộng trực tiếp cho 3.880 lượt, cao hơn 2.000 kết quả thật là 1.880. Trong tổng cộng đó có 1.890 lượt bị đếm hai lần, đồng thời 10 kết quả thật không được đếm lần nào. Hai đại lượng này giải thích chênh lệch ròng. Lấy hợp được 1.990, vẫn thiếu 10 kết quả và không thay được ý nghĩa của nguồn nghiệp vụ.

**Giới hạn kết luận:** chưa biết bao nhiêu người dùng không thấy xác nhận. Dữ liệu đang đếm thao tác, không phải người dùng; thiếu sự kiện xác nhận cũng chưa chứng minh giao diện không hiển thị. Cần phân biệt kết quả trải nghiệm với mức quan sát được kết quả đó.

**Ba bước hợp lý:**

1. Truy vết các thao tác thiếu server bằng nguồn nghiệp vụ, outbox và các bước tiếp nhận, kiểm tra schema.
2. Phân đoạn 100 thao tác thiếu xác nhận client theo phiên bản và nền tảng; kiểm tra hàng đợi, phản hồi API và lỗi hiển thị trên các mẫu phù hợp.
3. Xác minh nhóm 10 không có cả hai nguồn, điều tra điểm mù chung và cân nhắc khôi phục sự kiện nghiệp vụ có bằng chứng, không dựng giả sự kiện giao diện.

Thông báo mẫu:

> Nguồn nghiệp vụ xác nhận 2.000 lượt tạo dự án. Sự kiện server bao phủ 99%, còn quan sát xác nhận client bao phủ 95%. Chưa thể quy phần thiếu client thành lỗi hiển thị. Nhóm đang truy vết đường chuyển server và kiểm tra phần thiếu client theo phiên bản; tạm dùng nguồn nghiệp vụ cho số lượt tạo thành công và đánh dấu chỉ số xác nhận đang cần xác minh.


#### Bài 2 — Thử lại và sự kiện trùng

- Có **6 dòng thô**: e-c1 hai dòng, e-c2 một dòng, e-s1 hai dòng và e-c3 một dòng. Sau khử trùng theo source + event_id còn **4 sự kiện logic**: ba client và một server.
- Có **2 thao tác gửi** (op-r1, op-r2) nhưng chỉ **1 thành công nghiệp vụ** (op-r1). Việc op-r2 bị từ chối là kết quả thật, không phải sự kiện thành công bị thiếu.
- Không gộp e-c1 và e-s1 vì một bên là gửi yêu cầu, một bên là commit, dù cùng operation_id. Hai request_id là hai lần truyền của cùng ý định, không mặc nhiên là hai thao tác mới.
- Given op-r1 đã commit và mất phản hồi; When thử lại cùng khóa theo hợp đồng idempotency; Then B chỉ có một dự án, API trả cùng kết quả, sự kiện server gửi lại vẫn chỉ đóng góp một thành công. Kiểm cả số kết quả nghiệp vụ lẫn số phân tích để tránh “khử trùng dashboard” che lỗi tạo hai dự án thật.

#### Bài 3 — Phạm vi và dữ liệu đến muộn

Mẫu số là **600**, vì ba nhóm còn lại nằm ngoài tập đo đã chốt. Độ phủ S = 594/600 = **99%**, C = 580/600 ≈ **96,67%**. Có 6 kết quả chưa có S và 20 kết quả chưa có C; không cộng hai số thiếu này vì chưa biết giao hai nhóm.

Chỉ lọc C theo ngày nhận D sẽ giữ 565, tạo độ phủ 565/600 ≈ 94,17% và báo thiếu 35 thay vì 20: **15 thao tác thiếu giả** do đến ngày sau. Gán ngày theo commit nghiệp vụ của B, nối theo operation_id với các sự kiện hợp lệ trong cửa sổ đến muộn, đồng thời giữ received_at để giám sát độ trễ. Không dùng 1.000 làm mẫu số và không dùng server thu bù 150 thao tác ngoài phạm vi; đó là thay đổi sai tập đủ điều kiện, không phải khắc phục mất dữ liệu.

#### Bài 4 — Thiết kế gói điều tra cho quyết định sản phẩm

| Nhóm | Số thao tác |
|---|---:|
| Có cả S và C | 4.580 |
| Chỉ S | 395 |
| Chỉ C | 20 |
| Không có cả hai | 5 |

Tổng 4.580 + 395 + 20 + 5 = **5.000**; S phủ 4.975/5.000 = **99,5%**, C phủ 4.600/5.000 = **92%**. Hợp hai nguồn là 4.995, vẫn không thay được B.

Ba bước điều tra hợp lý:

1. Đối chiếu 25 thao tác thiếu S với B, outbox, lỗi tiếp nhận và schema sau cùng cửa sổ trưởng thành. Lọc 80 bản ghi tồn đọng theo loại sự kiện, operation_id và nhóm ngày trước khi liên hệ; chúng có thể ngoài kỳ hoặc không phải kết quả tạo dự án nên không trừ thẳng được.
2. Lấy tổng số thao tác đủ điều kiện theo phiên bản để tính độ phủ riêng; kiểm tra phân bổ nền tảng, loại mạng và tình trạng phát/gửi sự kiện. Số thiếu tuyệt đối 300 so với 100 chưa cho biết phiên bản nào có tỷ lệ thiếu cao hơn.
3. Truy vết mẫu có server nhưng vắng C, kết hợp kiểm thử phản hồi, hiển thị, lỗi ứng dụng và bằng chứng hỗ trợ; phân biệt lỗi trải nghiệm với lỗi quan sát trước khi đề xuất quay về phiên bản cũ.

Ba tiêu chí nghiệm thu:

- Given giao dịch đã commit nhưng đường chuyển server tạm dừng; When xử lý lại sự kiện; Then kết quả nối đúng B, có dấu vết khôi phục và không tăng số thao tác thành công.
- Given client ngoại tuyến sau khi xác nhận được hiển thị và sự kiện được lưu hợp lệ; When kết nối lại trong cửa sổ; Then giữ event_id và nối về ngày commit ban đầu, không tạo thêm xác nhận logic.
- Given chỉ có bằng chứng server và không có bằng chứng hiển thị client; When khôi phục kết quả phân tích; Then chỉ khôi phục sự kiện nghiệp vụ được phép, C vẫn là chưa quan sát cho đến khi có chứng cứ hợp lệ.

Thông báo mẫu bốn câu:

> Nguồn nghiệp vụ xác nhận 5.000 thao tác thành công; độ phủ sự kiện server là 99,5%, quan sát xác nhận client là 92%. Chưa đủ cơ sở quay về giao diện cũ chỉ từ số sự kiện thiếu, vì chưa có mẫu số theo phiên bản hoặc bằng chứng lỗi hiển thị. Nhóm sẽ lọc và truy vết phần thiếu server, tính độ phủ từng phiên bản rồi kiểm thử luồng phản hồi và xác nhận. Tạm dùng B cho số thành công và đánh dấu chỉ số xác nhận đang được xác minh.

</details>

## Câu hỏi tự kiểm tra

1. event_id và operation_id khác nhau thế nào khi một sự kiện được gửi lại và một thao tác được thử lại?
2. Nếu S bằng C và mọi bản ghi hai phía đều nối được nhau, vì sao vẫn chưa chứng minh được độ phủ đầy đủ?
3. Vì sao không nên loại hành trình khi received_at của client muộn hơn received_at của server?
4. Khi nào chênh lệch timestamp client và server không thể dùng làm độ trễ mạng chính xác?
5. “Chưa quan sát được xác nhận” khác “người dùng không thấy xác nhận” ở điểm nào, và cần bằng chứng gì để phân biệt?
6. Transactional outbox giải quyết rủi ro nào, và vì sao vẫn cần khử trùng ở đầu nhận?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. **event_id** nhận diện một sự kiện logic nên giữ nguyên khi gửi lại sự kiện đó; **operation_id** nhận diện ý định nghiệp vụ nên giữ khi thử lại cùng thao tác. Các mốc gửi, commit và hiển thị có thể cùng operation_id nhưng phải có event_id riêng vì khác ngữ nghĩa.
2. Hai đường có thể cùng bỏ sót một nhóm hoặc cùng lọc sai phạm vi. Cần đối chiếu nguồn nghiệp vụ độc lập B trên cùng tập và thời gian để phát hiện điểm mù chung; sự khớp nhau chỉ chứng minh tính nhất quán trong phần đang quan sát.
3. received_at thể hiện thứ tự đến hệ thống tiếp nhận, không nhất thiết là thứ tự hành động. Hàng đợi hoặc mất mạng có thể làm sự kiện client tới sau; cần giữ khóa nối, các mốc thời gian và cửa sổ đến muộn thay vì loại hành trình chỉ vì thứ tự nhận.
4. Khi đồng hồ thiết bị lệch, hai mốc có nguồn thời gian khác nhau hoặc có hàng đợi, độ lệch có thể gồm cả sai đồng hồ và thời gian chờ. Dùng phép đo phù hợp trên cùng miền thời gian để đo chờ phía client hoặc thời gian xử lý phía server, không gán mọi chênh lệch thành độ trễ mạng.
5. Vế đầu là giới hạn dữ liệu, vế sau là kết luận về trải nghiệm. Thiếu C có thể do không hiển thị hoặc do đường ghi nhận hỏng; cần truy vết phản hồi, kiểm thử trạng thái hiển thị và sức khỏe hàng đợi hoặc bằng chứng trải nghiệm phù hợp, không suy ra từ commit đơn thuần.
6. Outbox giải quyết khoảng trống ghi hai nơi: dữ liệu nghiệp vụ và thông điệp cần phát được ghi trong cùng giao dịch được bảo đảm. Tiến trình chuyển tiếp vẫn có thể gửi lặp sau sự cố, nên bên nhận phải nhận diện sự kiện đã xử lý để gửi lại không làm tăng số thành công.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chỉ số có tử số, mẫu số, đơn vị đếm và nguồn chuẩn được ghi cụ thể.
- [ ] Từng sự kiện phân biệt được gửi yêu cầu, commit và xác nhận hiển thị; không dùng cùng nghĩa thành công cho cả ba.
- [ ] operation_id đi xuyên client và server; kiểm thử gửi lại giữ event_id và thử lại giữ đúng ý định nghiệp vụ.
- [ ] Từng loại sự kiện đã khử trùng, đưa về đúng mức chi tiết trước phép nối; ca nhiều-nhiều không làm tăng thành công.
- [ ] B là nguồn lịch sử nghiệp vụ độc lập phù hợp, không mất kết quả chỉ vì dự án đã bị xóa sau kỳ đo.
- [ ] Hai phía cùng môi trường, kênh, tập đủ điều kiện và quy tắc sampling; số ngoài phạm vi được giải thích riêng.
- [ ] Ngày nghiệp vụ, múi giờ, cửa sổ đến muộn và trạng thái trưởng thành được công bố trên báo cáo.
- [ ] Các nhóm chỉ S, chỉ C, cả hai, không có cả hai và không nối được B đều có số lượng hoặc bằng chứng kiểm tra.
- [ ] Ca mất phản hồi sau commit, từ chối quyền, ngoại tuyến và chuyển tài khoản có kết quả kỳ vọng đã kiểm chứng.
- [ ] Outbox và hàng đợi có chỉ báo tồn đọng, người nhận cảnh báo và quy trình khôi phục có khử trùng, không dựng sự kiện giao diện.
- [ ] Thuộc tính và quyền truy cập được rà soát; không dùng server phát bù hành vi ngoài phạm vi phân tích được phép.
- [ ] Thay đổi nguồn đo có so sánh song song, ghi chú mốc thay đổi và tách khỏi kết luận về hiệu quả tính năng.

## 11. Những điểm cần giữ khi ra quyết định sản phẩm

- Client phù hợp để quan sát ý định và trải nghiệm; server phù hợp để xác nhận các kết quả nghiệp vụ mà nó thật sự kiểm soát.
- Mỗi chỉ số cần nguồn chuẩn, đơn vị đếm và tập đủ điều kiện rõ ràng. Một nguồn không làm chuẩn cho mọi câu hỏi.
- Khóa nối xuyên suốt, định danh đúng thời điểm và ngữ nghĩa sự kiện nhất quán quan trọng hơn việc ghi nhiều sự kiện.
- Hàng đợi, thử lại và outbox giúp giảm rủi ro mất dữ liệu nhưng không loại bỏ nhu cầu khử trùng, giám sát và đối soát.
- Hai nguồn khớp nhau chưa chứng minh đã đủ. Nguồn nghiệp vụ độc lập giúp phát hiện điểm mù chung.
- Thiếu quan sát không tự động là thất bại sản phẩm; thay nguồn đo không tự động là cải thiện sản phẩm.
- Chỉ dùng dữ liệu đủ tin cậy cho mức độ quan trọng của quyết định. Khi chưa đủ, công bố giới hạn và chỉ rõ bước xác minh tiếp theo.

## Tài liệu tham khảo

1. [AWS Prescriptive Guidance — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)  
   Tra cứu rủi ro ghi dữ liệu và phát thông điệp không đồng bộ, giao dịch outbox và yêu cầu xử lý thông điệp lặp ở bên nhận.
2. [Twilio Segment — Spec: Common fields](https://www.twilio.com/docs/segment/connections/spec/common)  
   Tra cứu cấu trúc sự kiện, định danh và các mốc thời gian trong một hệ thống thu thập thực tế; tên trường của ví dụ trong bài là hợp đồng minh họa, không phải schema Segment bắt buộc.
3. [Google Analytics — Measurement Protocol](https://developers.google.com/analytics/devguides/collection/protocol/ga4)  
   Tra cứu cách bổ sung tương tác server và ngoại tuyến cho dữ liệu web/app, cùng giới hạn của việc thay thế hoàn toàn thu thập tự động bằng giao thức phía server.
