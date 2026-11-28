# Nhận diện bên sử dụng, ca sử dụng và hành trình tích hợp

> **Chương:** Xác định nhu cầu tích hợp và phạm vi hợp đồng  
> **Học phần:** INTEGRATION_API_FUNDAMENTALS

## 1. Vì sao phải tìm hiểu người sử dụng trước khi thiết kế API?

API là **hợp đồng giao tiếp giữa các hệ thống**: nó quy định bên nào được yêu cầu việc gì, dữ liệu được gửi và nhận ra sao, kết quả nào được cam kết và các bên xử lý tình huống bất thường thế nào. Vì vậy, chọn ngay đường dẫn như `POST /orders` hoặc viết danh sách trường JSON khi chưa biết ai sử dụng có thể tạo ra một API đúng cú pháp HTTP nhưng không giải quyết được quy trình nghiệp vụ.

Ví dụ, một doanh nghiệp bán hàng muốn kết nối với hãng vận chuyển. Yêu cầu ban đầu có thể chỉ là “cần API tạo vận đơn”. Tuy nhiên, câu hỏi thực sự bao gồm:

- Ai khởi tạo vận đơn: nhân viên kho, hệ thống quản lý đơn hàng hay một đối tác bán hàng?
- Vận đơn được tạo ngay khi đặt hàng hay chỉ sau khi kho đóng gói xong?
- Người mua cần nhìn thấy trạng thái nào, trong bao lâu và ở màn hình nào?
- Nếu yêu cầu bị gửi hai lần do mất kết nối, hệ thống có được tạo hai vận đơn không?
- Ai phát hiện, sửa địa chỉ giao hàng sai và thông báo cho người mua?
- Nếu hãng vận chuyển tiếp nhận yêu cầu nhưng chưa cấp mã theo dõi, bên gọi API nên hiển thị điều gì?

Những câu trả lời này quyết định **ranh giới tích hợp, thiết kế request–response, HTTP status, xử lý lỗi, dữ liệu, bảo mật, độ tin cậy và khả năng tương thích**. Nhận diện bên sử dụng, ca sử dụng và hành trình tích hợp là công việc khám phá nhu cầu trước khi chốt hợp đồng API.

Sau bài này, người học có thể:

1. Phân biệt người hưởng lợi, người thao tác, hệ thống trực tiếp gọi API và các bên chịu trách nhiệm vận hành.
2. Viết ca sử dụng tích hợp từ mục tiêu nghiệp vụ, sự kiện kích hoạt, điều kiện trước và kết quả cần đạt.
3. Vẽ hành trình xuyên hệ thống, chỉ ra nơi dữ liệu chuyển giao, trạng thái thay đổi và lỗi cần được xử lý.
4. Chuyển hành trình thành yêu cầu hợp đồng API có thể kiểm thử, đồng thời xác định phạm vi của phiên bản đầu tiên.

## 2. Bắt đầu bằng bản đồ các bên liên quan

Một tích hợp luôn có nhiều vai trò hơn “client” và “server”. Người hưởng lợi không nhất thiết là người gửi HTTP request; hệ thống gọi API có thể hoàn toàn không có giao diện người dùng.

| Vai trò | Câu hỏi nhận diện | Ví dụ trong luồng tạo vận đơn |
| --- | --- | --- |
| **Người hưởng lợi cuối** | Ai mong nhận được kết quả nghiệp vụ? | Người mua muốn nhận hàng và tra cứu vận chuyển. |
| **Người thao tác** | Ai trực tiếp đưa quy trình tiến lên? | Nhân viên kho xác nhận đã đóng gói. |
| **API consumer** (bên gọi) | Ứng dụng/dịch vụ nào gửi yêu cầu và đọc kết quả? | Dịch vụ quản lý đơn hàng gửi yêu cầu tạo vận đơn. |
| **API provider** (bên cung cấp) | Hệ thống nào công bố hợp đồng và xử lý yêu cầu? | Hệ thống hãng vận chuyển. |
| **Chủ dữ liệu** | Hệ thống nào là nguồn tin cậy của từng thông tin? | Hệ thống đơn hàng giữ thông tin mua hàng; hãng vận chuyển quản lý mã vận đơn và trạng thái giao. |
| **Chủ nghiệp vụ** | Ai quyết định quy tắc và tiêu chí chấp nhận? | Bộ phận vận hành giao nhận. |
| **Chủ kỹ thuật/vận hành** | Ai chịu trách nhiệm giám sát, xử lý sự cố và thay đổi hợp đồng? | Nhóm tích hợp của hai doanh nghiệp. |
| **Bên kiểm soát rủi ro** | Ai đưa ra yêu cầu về quyền truy cập và dữ liệu? | Bộ phận bảo mật, pháp chế hoặc quản trị dữ liệu. |

Đây là **vai trò**, không phải danh sách tổ chức bắt buộc. Một nhóm có thể kiêm nhiều vai trò; một hệ thống cũng có thể vừa là consumer ở luồng này vừa là provider ở luồng khác.

### 2.1. Phân biệt ba khái niệm dễ nhầm

- **Người dùng nghiệp vụ (business user):** cần hoàn thành công việc, chẳng hạn nhân viên CSKH muốn biết vận đơn đang ở đâu.
- **Tác nhân tích hợp (integration actor):** người hoặc hệ thống tạo ra một sự kiện hoặc thực hiện một tương tác, chẳng hạn tác vụ tự động chạy khi đơn được đóng gói.
- **API consumer:** thành phần kỹ thuật thực sự ký/gửi yêu cầu hoặc nhận thông báo, chẳng hạn `order-service` gọi API vận chuyển bằng danh tính dịch vụ.

Điều này ảnh hưởng trực tiếp đến bảo mật. Nếu `order-service` gọi hãng vận chuyển thay cho hệ thống doanh nghiệp, cần xác thực dịch vụ và phân quyền dữ liệu phù hợp. Nếu một ứng dụng thao tác **thay mặt người dùng** để truy cập dữ liệu cá nhân của họ, cần xác định danh tính và quyền ủy quyền của người dùng. Không thể chỉ nhìn vào HTTP request để mặc định hai tình huống dùng chung một cách cấp quyền.

### 2.2. Cách lập bản đồ bên sử dụng

Với mỗi bên, hãy ghi lại tối thiểu:

| Trường | Ý nghĩa |
| --- | --- |
| Vai trò và tên hệ thống | Con người/bộ phận hoặc ứng dụng cụ thể, tránh ghi chung chung “user”. |
| Mục tiêu | Giá trị bên đó cần nhận được sau tích hợp. |
| Hành động và điểm kích hoạt | Bên đó bắt đầu hoặc tham gia ở bước nào. |
| Dữ liệu cần đọc/ghi | Chỉ nêu dữ liệu thực sự phục vụ mục tiêu. |
| Quyền hạn | Được xem, tạo, sửa hoặc hủy đối tượng nào, thuộc đơn vị/khách hàng nào. |
| Phụ thuộc và người xử lý lỗi | Cần hệ thống khác nào; khi thất bại thì ai giải quyết. |

Hãy hỏi cả các bên **không trực tiếp gọi API**. CSKH, kế toán, vận hành và đội hỗ trợ thường phát hiện các nhánh lỗi bị bỏ sót khi chỉ phỏng vấn lập trình viên.

## 3. Biến nhu cầu thành ca sử dụng tích hợp

**Ca sử dụng (use case)** mô tả một mục tiêu có ý nghĩa với nghiệp vụ và các tương tác cần có để đạt mục tiêu đó. Một endpoint chỉ là một khả năng kỹ thuật; một ca sử dụng có thể đi qua nhiều endpoint, webhook, thông điệp hoặc thao tác thủ công.

So sánh:

| Mô tả còn mơ hồ | Mô tả ca sử dụng có thể thiết kế |
| --- | --- |
| “Lấy dữ liệu đơn hàng.” | “Khi nhân viên CSKH tra cứu mã đơn, hiển thị trạng thái giao hàng mới nhất mà họ có quyền xem.” |
| “Đồng bộ với kho.” | “Sau khi đơn được thanh toán, chuyển yêu cầu giữ hàng sang kho và phản hồi trạng thái giữ thành công/thất bại.” |
| “Tạo vận đơn.” | “Sau khi kho đóng gói hoàn tất, hệ thống đơn hàng yêu cầu tạo đúng một vận đơn cho một lần giao, kể cả khi phải gửi lại yêu cầu do timeout.” |

### 3.1. Mẫu mô tả một ca sử dụng

Viết ngắn gọn theo cấu trúc:

| Thuộc tính | Nội dung cần làm rõ |
| --- | --- |
| Mã và tên | `UC-01 – Tạo vận đơn sau đóng gói`. |
| Mục tiêu | Kết quả nghiệp vụ có thể quan sát. |
| Tác nhân và bên liên quan | Ai kích hoạt, ai hưởng lợi, consumer và provider nào tham gia. |
| Sự kiện kích hoạt | Sự kiện nghiệp vụ hoặc thao tác cụ thể. |
| Điều kiện trước | Dữ liệu và trạng thái bắt buộc trước khi bắt đầu. |
| Luồng thành công | Các bước nghiệp vụ theo thứ tự, có điểm chuyển giao giữa hệ thống. |
| Nhánh thay thế và lỗi | Dữ liệu thiếu, hệ thống chậm, quyền không hợp lệ, kết quả lặp hoặc đến sai thứ tự. |
| Kết quả và hậu điều kiện | Trạng thái cuối, dữ liệu được tạo và hệ thống có trách nhiệm lưu. |
| Ràng buộc | Bảo mật, tốc độ phản hồi, giới hạn tải, truy vết và nhu cầu hỗ trợ. |
| Tiêu chí chấp nhận | Điều kiện có thể xác minh bằng thử nghiệm hoặc đối soát. |

### 3.2. Ví dụ hoàn chỉnh: UC-01 – Tạo vận đơn sau khi đóng gói

**Bối cảnh:** Nền tảng bán hàng có hệ thống đơn hàng riêng và kết nối với một đối tác vận chuyển. Ví dụ dưới đây là tình huống giả định để minh họa quá trình phân tích, không phải hợp đồng thực tế của một hãng vận chuyển.

**Tác nhân kích hoạt:** nhân viên kho hoàn tất đóng gói, khiến hệ thống đơn hàng nhận trạng thái `PACKED`. **Consumer:** dịch vụ quản lý đơn hàng. **Provider:** API của hãng vận chuyển. **Người hưởng lợi:** người mua và bộ phận vận hành.

**Điều kiện trước:** đơn hợp lệ; địa chỉ nhận hàng và thông tin kiện hàng đã được xác nhận; chưa có vận đơn đang hoạt động cho cùng lần giao; dịch vụ có quyền gửi dữ liệu cần thiết đến đối tác.

**Luồng thành công:**

1. Kho xác nhận đóng gói; hệ thống đơn hàng ghi nhận sự kiện `OrderPacked`.
2. Dịch vụ đơn hàng tạo một mã định danh yêu cầu ổn định cho lần giao này và gửi thông tin tạo vận đơn.
3. Hãng vận chuyển xác nhận đã tiếp nhận yêu cầu. Nếu xử lý bất đồng bộ, trạng thái trước mắt là “đang tạo vận đơn”.
4. Khi vận đơn được cấp, hệ thống đơn hàng nhận thông báo hoặc truy vấn trạng thái, kiểm tra tính hợp lệ và ghi mã vận đơn.
5. Người mua và CSKH nhìn thấy mã vận đơn cùng trạng thái thích hợp.

**Nhánh ngoại lệ cần thống nhất trước khi triển khai:**

- Địa chỉ không hợp lệ: yêu cầu bị từ chối có lý do đủ rõ để nhân viên sửa và gửi lại.
- Hết thời gian chờ sau khi gửi yêu cầu: không biết provider đã xử lý chưa; consumer phải có cách gửi lại an toàn hoặc tra cứu theo mã yêu cầu.
- Thông báo vận đơn đến hai lần: chỉ ghi nhận một lần chuyển trạng thái và không phát sinh hai quy trình giao hàng.
- Thông báo đến muộn hoặc sai thứ tự: không được ghi đè trạng thái mới bằng trạng thái cũ.
- Provider ngừng hoạt động: ghi nhận việc chờ xử lý và thông báo cho vận hành theo cơ chế đã thống nhất.

**Hậu điều kiện thành công:** một lần giao có đúng một vận đơn hợp lệ theo quy tắc nghiệp vụ; trạng thái và mã vận đơn được lưu, có thể truy vết đến yêu cầu khởi tạo. Nếu không tạo được vận đơn, hệ thống giữ trạng thái thất bại hoặc cần xử lý, không tự giả định thành công.

### 3.3. Tìm đủ ca sử dụng, không chỉ “happy path”

Từ cùng một hành trình, có thể xuất hiện các ca sử dụng:

| Mã | Ca sử dụng | Ai cần kết quả? | Mức ưu tiên ví dụ |
| --- | --- | --- | --- |
| UC-01 | Tạo vận đơn cho đơn đã đóng gói | Kho, người mua | P0 |
| UC-02 | Theo dõi tình trạng tạo và giao vận đơn | Người mua, CSKH | P0 |
| UC-03 | Sửa thông tin khi provider từ chối | Vận hành | P0 |
| UC-04 | Hủy vận đơn trước khi bàn giao hàng | Kho, vận hành | P1 |
| UC-05 | Đối soát yêu cầu thất lạc hoặc lệch trạng thái | Nhóm hỗ trợ | P1 |

`P0/P1` ở đây chỉ là **ví dụ phân loại theo một đợt phát hành giả định**. Mức ưu tiên thực tế phải được chốt theo giá trị nghiệp vụ, tần suất, mức thiệt hại khi thất bại, phụ thuộc kỹ thuật và thời hạn triển khai.

Một cách rà soát hữu ích là xét từng ca sử dụng theo bốn chiều: **ai** thực hiện, **khi nào** kích hoạt, **kết quả nào** có ý nghĩa và **điều gì xảy ra nếu thất bại**.

## 4. Vẽ hành trình tích hợp qua ranh giới hệ thống

**Hành trình người dùng** cho thấy một người tiến đến mục tiêu như thế nào. **Hành trình tích hợp** giải thích các ứng dụng và dịch vụ phối hợp qua những điểm giao tiếp nào để hỗ trợ mục tiêu ấy. Hai góc nhìn cần được liên kết: nếu API trả thành công nhưng người dùng vẫn không biết đơn hàng ra sao, hành trình vẫn có lỗ hổng.

### 4.1. Bản đồ hành trình theo chặng

| Chặng nghiệp vụ | Mong đợi của người dùng | Hệ thống khởi phát → nhận | Thông tin chuyển giao | Trạng thái và trách nhiệm |
| --- | --- | --- | --- | --- |
| Đặt hàng | Biết đơn đã được ghi nhận | Ứng dụng bán hàng → đơn hàng | Giỏ hàng, địa chỉ theo phạm vi cần thiết | Hệ thống đơn hàng giữ trạng thái đơn. |
| Đóng gói | Đơn sẵn sàng giao | Kho → đơn hàng | `orderId`, trạng thái `PACKED`, thông tin kiện | Kho xác nhận hoàn tất; đơn hàng quyết định có đủ điều kiện tạo vận đơn. |
| Đề nghị vận chuyển | Thấy quá trình giao được bắt đầu | Đơn hàng → hãng vận chuyển | Mã tham chiếu, địa chỉ, đặc tính kiện | Provider xác nhận tiếp nhận hoặc từ chối yêu cầu. |
| Cấp mã vận đơn | Tra cứu được mã theo dõi | Hãng vận chuyển → đơn hàng | Mã vận đơn, trạng thái, mã tương quan | Provider sở hữu dữ liệu vận đơn; consumer cập nhật bản sao hiển thị. |
| Theo dõi giao | Biết tiến độ thực tế | Hãng vận chuyển → đơn hàng → giao diện | Sự kiện trạng thái giao | Consumer xử lý sự kiện trùng, muộn, thiếu. |
| Hỗ trợ sự cố | Có người chịu trách nhiệm giải quyết | CSKH/vận hành ↔ hai hệ thống | Mã đơn, mã yêu cầu, mã vận đơn, mã lỗi | Có quy trình điều tra, sửa dữ liệu hoặc đối soát. |

Ở mỗi điểm chuyển giao, hãy hỏi: **bên gửi biết chắc điều gì, bên nhận cam kết điều gì, người dùng nhìn thấy gì và ai chịu trách nhiệm khi hai bên hiểu khác nhau?**

### 4.2. Sơ đồ trình tự cho luồng chính

```mermaid
sequenceDiagram
    autonumber
    actor Buyer as Người mua
    participant Store as Ứng dụng bán hàng
    participant Order as Dịch vụ đơn hàng
    participant Carrier as API vận chuyển
    participant Ops as Vận hành
    Buyer->>Store: Đặt hàng
    Store->>Order: Ghi nhận đơn
    Order-->>Store: Mã đơn và trạng thái đơn
    Note over Order,Carrier: Khi kho xác nhận đã đóng gói
    Order->>Carrier: POST /v1/shipments + Idempotency-Key
    alt Yêu cầu hợp lệ
        Carrier-->>Order: 202 Accepted + operationId
        Order-->>Store: Đang tạo vận đơn
        Carrier-->>Order: Thông báo vận đơn đã sẵn sàng
        Order-->>Store: Mã vận đơn và trạng thái mới
    else Dữ liệu không hợp lệ
        Carrier-->>Order: 422 + chi tiết lỗi
        Order-->>Ops: Yêu cầu sửa thông tin giao hàng
    end
```

Sơ đồ diễn tả **một phương án giao tiếp bất đồng bộ giả định**: `202 Accepted` chỉ xác nhận yêu cầu đã được tiếp nhận, **chưa có nghĩa vận đơn đã tạo xong**. Nếu nghiệp vụ và provider hỗ trợ xử lý đồng bộ, kết quả và cách trả HTTP có thể khác; lựa chọn phải dựa trên hành trình đã làm rõ.

### 4.3. Các điểm cần đánh dấu trên sơ đồ

1. **Điểm kích hoạt:** sự kiện nghiệp vụ nào gây ra lời gọi API? Có thể xảy ra nhiều lần không?
2. **Ranh giới hệ thống:** ai quản lý quy tắc, dữ liệu và trạng thái trước/sau điểm chuyển giao?
3. **Điểm đồng bộ/bất đồng bộ:** bên gọi có cần kết quả cuối ngay lập tức hay có thể tiếp tục khi yêu cầu đang được xử lý?
4. **Điểm xác nhận:** nhận HTTP response, nhận webhook, đọc trạng thái và xác nhận nghiệp vụ là những việc khác nhau.
5. **Điểm thất bại và phục hồi:** timeout, dữ liệu sai, quá tải, mất thông báo, gửi trùng và thao tác thủ công.
6. **Điểm quan sát:** các bên ghép nối log và trạng thái bằng khóa nào; ai nhận cảnh báo, ai đối soát?

Đừng chỉ vẽ đường đi thành công. Một sơ đồ tốt cần ít nhất một luồng lỗi thực tế và cách quay lại tiến trình bình thường.

## 5. Từ hành trình tới điều khoản của hợp đồng API

Chỉ sau khi xác định nhu cầu mới chọn tài nguyên, HTTP method, cấu trúc dữ liệu và hình thức phản hồi. Bảng sau nối câu hỏi nghiệp vụ với quyết định kỹ thuật cần thống nhất:

| Câu hỏi từ hành trình | Điều khoản API cần làm rõ |
| --- | --- |
| Ai được yêu cầu tạo vận đơn? | Cách xác thực consumer, phạm vi quyền, quyền theo khách hàng/đơn vị. |
| Một lần giao được định danh thế nào? | `orderId`, `shipmentRequestId`, khóa chống tạo trùng và quy tắc duy nhất. |
| Provider cần dữ liệu gì? | Trường bắt buộc, kiểu dữ liệu, định dạng, giá trị cho phép, quy tắc xác thực và tối thiểu hóa dữ liệu cá nhân. |
| Khi nào xem là thành công? | Ý nghĩa của `201`, `202`, trạng thái xử lý, cấu trúc response và nguồn tin cậy của kết quả cuối. |
| Người dùng chờ bao lâu? | Kỳ vọng thời gian HTTP, thời gian xử lý nghiệp vụ và cách hiển thị trạng thái chờ. |
| Khi dữ liệu sai thì sửa ở đâu? | Mã lỗi ổn định, thông điệp theo trường, phân biệt lỗi có thể sửa và lỗi cần hỗ trợ. |
| Nếu timeout hoặc gửi trùng? | Idempotency, tra cứu theo mã yêu cầu, retry/backoff và giới hạn thời gian lưu khóa. |
| Nếu thông báo đến trễ? | Mô hình trạng thái, thứ tự phiên bản/sự kiện, deduplication và cơ chế đối soát. |
| Khi thay đổi hợp đồng? | Phiên bản, tương thích ngược, thời gian thông báo và chính sách ngừng hỗ trợ. |

### 5.1. Một lát cắt request–response minh họa

Giả định provider hỗ trợ tiếp nhận yêu cầu bất đồng bộ:

```http
POST /v1/shipments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: ship-order-7841-attempt-group-1

{
  "shipmentRequestId": "ship-7841-1",
  "orderId": "order-7841",
  "recipient": {
    "name": "Nguyen Van A",
    "phone": "+84xxxxxxxxx"
  },
  "package": {
    "weightGrams": 850
  }
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "op-5501",
  "shipmentRequestId": "ship-7841-1",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-5501"
}
```

Đây là **mẫu minh họa**, không phải chuẩn bắt buộc. Trong thiết kế thật, cần làm rõ thêm địa chỉ, số điện thoại và dữ liệu nào thực sự cần gửi; quyền xử lý và thời hạn lưu dữ liệu; cách xác thực; thời hạn hiệu lực của khóa idempotency; response khi cùng khóa được gửi lại; cách tra cứu trạng thái và bảo vệ webhook. Không dùng token hoặc dữ liệu cá nhân thật trong tài liệu và log thử nghiệm.

Một số kết quả HTTP thường gặp khi thiết kế hợp đồng:

| Mã | Diễn giải trong ca sử dụng giả định |
| --- | --- |
| `201 Created` | Tài nguyên đã được tạo tại thời điểm trả lời; có thể cung cấp URI của tài nguyên. |
| `202 Accepted` | Yêu cầu đã được tiếp nhận để xử lý tiếp; chưa đảm bảo nghiệp vụ hoàn tất. |
| `400 Bad Request` | Cú pháp hoặc hình dạng yêu cầu không hợp lệ. |
| `401 Unauthorized` | Yêu cầu chưa có thông tin xác thực hợp lệ. |
| `403 Forbidden` | Danh tính đã được nhận diện nhưng không được phép thực hiện hành động. |
| `409 Conflict` | Yêu cầu xung đột với trạng thái hiện có theo quy tắc đã định nghĩa. |
| `422 Unprocessable Content` | Cấu trúc có thể đọc được nhưng dữ liệu không đáp ứng quy tắc nghiệp vụ/validation. |
| `429 Too Many Requests` | Bên gọi vượt giới hạn tần suất. |
| `500/503` | Lỗi phía provider hoặc dịch vụ tạm không khả dụng; không mặc định rằng thao tác trước đó chưa xảy ra. |

Các mã, schema lỗi và quy tắc sử dụng phải **nhất quán với hợp đồng được hai bên chấp nhận**. Tên trạng thái HTTP không tự giải quyết được ý nghĩa nghiệp vụ.

### 5.2. Chuyển một nhu cầu thành yêu cầu có thể kiểm thử

Thay vì ghi “API phải ổn định”, hãy phát biểu thành hành vi có thể kiểm chứng:

> Với một `shipmentRequestId` và một khóa idempotency hợp lệ, khi consumer gửi lại cùng yêu cầu do timeout, provider không tạo thêm vận đơn cho cùng lần giao; consumer có cách xác định kết quả hiện tại.

Điều khoản trên dẫn tới các phép kiểm thử cụ thể: gửi lặp cùng payload, gửi đồng thời, mất response ở lần đầu, khác payload nhưng dùng cùng khóa, tra cứu trạng thái sau retry. Các giới hạn cụ thể như thời gian lưu khóa cần được thống nhất trước khi chốt kiểm thử.

## 6. Thiết kế nhánh lỗi ngay trong hành trình

Tích hợp thường thất bại ở vùng giữa hai hệ thống, nơi không thể suy ra trạng thái nghiệp vụ chỉ từ việc HTTP kết nối có thành công hay không.

| Tình huống | Rủi ro đối với hành trình | Cách làm rõ từ giai đoạn yêu cầu |
| --- | --- | --- |
| Timeout sau khi gửi | Provider có thể đã tiếp nhận; gửi lại có thể tạo trùng. | Cần idempotency và mã tham chiếu để truy vấn/đối soát. |
| Request được chấp nhận nhưng xử lý sau đó lỗi | Giao diện báo thành công quá sớm. | Phân biệt `PENDING`, `SUCCEEDED`, `FAILED` và cách cập nhật. |
| Webhook trùng hoặc sai thứ tự | Trạng thái bị cập nhật lặp hay quay lùi. | Quy tắc dedup, thứ tự phiên bản, chuyển trạng thái hợp lệ. |
| Xác thực hết hạn hoặc thiếu quyền | Lời gọi bị từ chối. | Nêu rõ danh tính, phạm vi quyền và cách làm mới thông tin xác thực phù hợp. |
| Provider giới hạn tần suất | Hàng đợi tăng, thao tác trễ. | Thống nhất giới hạn, retry có backoff, giới hạn số lần và cảnh báo. |
| Mất webhook | Consumer thiếu trạng thái cuối. | Cần endpoint truy vấn, đối soát định kỳ hoặc cơ chế phát lại có kiểm soát. |
| Dữ liệu tại hai phía không khớp | CSKH và người mua thấy kết quả khác nhau. | Xác định nguồn tin cậy, quy tắc cập nhật và quy trình hòa giải. |
| Nghiệp vụ cần hủy sau khi đã tạo | Hai bên có thể có trạng thái khác nhau. | Định nghĩa điều kiện hủy, kết quả hủy, thời điểm không còn hủy được và thao tác bù trừ. |

Ba khái niệm quan trọng:

- **Retry** là gửi lại một tương tác sau lỗi có thể phục hồi; retry thiếu kiểm soát dễ khuếch đại quá tải hoặc tạo thao tác trùng.
- **Idempotency** là bảo đảm yêu cầu lặp theo quy ước xác định không tạo thêm tác động nghiệp vụ ngoài ý muốn. Khóa idempotency chỉ hữu ích khi provider định nghĩa rõ phạm vi, thời hạn và hành vi cho yêu cầu lặp.
- **Eventual consistency** là việc các bản sao dữ liệu có thể chưa trùng nhau ngay lập tức nhưng hội tụ theo quy tắc cập nhật; hành trình cần trạng thái trung gian và cách xử lý chậm trễ.

Đặc biệt, **không đánh đồng “không nhận response” với “provider chưa xử lý”**. Đây là lý do cần hành trình khôi phục và đối soát trước khi chọn cơ chế retry.

## 7. Làm rõ phạm vi hợp đồng cho phiên bản đầu tiên

Một ca sử dụng có thể đòi nhiều khả năng; không phải mọi khả năng đều nên đưa vào cùng một đợt phát hành. Phạm vi cần đủ để hoàn thành **hành trình có giá trị từ đầu đến cuối**, gồm cả xử lý lỗi tối thiểu, thay vì chỉ bàn giao endpoint tạo dữ liệu.

### 7.1. Ví dụ phân định phạm vi

| Nhóm | Trong phạm vi phiên bản đầu (ví dụ) | Ngoài phạm vi phiên bản đầu (ví dụ) |
| --- | --- | --- |
| Luồng chính | Tạo vận đơn khi `PACKED`; tra cứu kết quả xử lý. | Tối ưu chọn nhiều hãng vận chuyển theo giá và thời gian. |
| Trạng thái | Hiển thị đang xử lý, tạo thành công và bị từ chối. | Dự báo giao hàng bằng mô hình học máy. |
| Khôi phục | Retry an toàn; phân loại lỗi; đối soát yêu cầu chưa rõ kết quả. | Hệ thống tự giải quyết mọi tranh chấp nhiều bên. |
| Bảo mật | Xác thực consumer; phân quyền; bảo vệ dữ liệu trao đổi và webhook. | Cổng quản trị quyền phức tạp cho mọi đối tác tương lai. |
| Vận hành | Log theo mã tương quan, cảnh báo lỗi thiết yếu và quy trình hỗ trợ. | Dashboard phân tích lịch sử nâng cao nhiều năm. |

Đây là phạm vi **giả định phục vụ học tập**. Dự án thật phải kiểm tra xem các mục “ngoài phạm vi” có phải điều kiện pháp lý, an toàn hay nghiệp vụ bắt buộc không trước khi loại bỏ.

### 7.2. Bốn nhóm ràng buộc cần ghi lại

**Nghiệp vụ và dữ liệu:** quy tắc một lần giao/một vận đơn, điều kiện kích hoạt, cách xác định nguồn tin cậy, chất lượng địa chỉ, dữ liệu bắt buộc và chính sách lưu giữ.

**Bảo mật và quyền riêng tư:** ai được gọi, dữ liệu nào có thể truy cập theo phạm vi khách hàng, xác thực hai bên, kênh truyền an toàn, bảo vệ webhook, ghi log tránh lộ thông tin nhạy cảm, yêu cầu tuân thủ áp dụng.

**Độ tin cậy và vận hành:** tần suất gọi ước tính, lưu lượng đỉnh, thời gian xử lý kỳ vọng, timeout, retry/backoff, giới hạn tải, thời gian giữ hàng đợi, theo dõi và đối soát. Các con số phải đến từ nhu cầu và đo đạc thực tế, không tùy tiện đưa ra như một cam kết.

**Tiến hóa hợp đồng:** nguyên tắc thêm trường tùy chọn, cách xử lý trường không biết, tương thích của enum/trạng thái, versioning, thời gian báo trước thay đổi phá vỡ tương thích và trách nhiệm kiểm thử của mỗi bên.

### 7.3. Ghi rõ giả định, phụ thuộc và câu hỏi mở

Ví dụ:

| Loại | Nội dung | Bên cần xác nhận |
| --- | --- | --- |
| Giả định | Mỗi lần giao có một mã yêu cầu ổn định, riêng với `orderId`. | Chủ nghiệp vụ đơn hàng. |
| Phụ thuộc | Provider có thể truy vấn trạng thái tạo vận đơn theo mã yêu cầu. | Nhóm API đối tác. |
| Câu hỏi mở | Trạng thái nào là đủ để người mua thấy “đã bàn giao vận chuyển”? | CSKH, vận hành. |
| Câu hỏi mở | Khi gửi lại một request có nội dung khác nhưng cùng khóa idempotency, API phản hồi ra sao? | Nhóm API đối tác. |
| Phụ thuộc | Hệ thống kho cung cấp sự kiện `PACKED` một cách đáng tin cậy. | Nhóm kho. |

Phân biệt thông tin **đã xác nhận** với giả định giúp tránh biến một phỏng đoán thành điều khoản hợp đồng.

## 8. Thu thập yêu cầu bằng câu hỏi và bằng chứng

Đừng chỉ hỏi “cần những endpoint nào?”. Phỏng vấn nên đi từ kết quả nghiệp vụ tới các tình huống cụ thể:

1. **Mục tiêu:** “Khi tích hợp thành công, điều gì thay đổi đối với khách hàng và đội vận hành?”
2. **Nguồn kích hoạt:** “Sự kiện chính xác nào cho phép bắt đầu? Một đơn có thể kích hoạt nhiều lần không?”
3. **Bên tham gia:** “Hệ thống nào gọi API; hệ thống nào lưu trạng thái chính; ai sửa dữ liệu khi bị từ chối?”
4. **Dữ liệu:** “Thông tin nào phải có, thông tin nào có thể thiếu, ai xác nhận tính đúng đắn?”
5. **Thời gian:** “Điều gì phải biết ngay, điều gì được phép hoàn thành sau và người dùng nhìn thấy gì trong lúc chờ?”
6. **Lỗi:** “Sự cố thực tế thường gặp là gì; hiện đội hỗ trợ giải quyết bằng cách nào?”
7. **Quy mô và quyền:** “Số sự kiện/ngày, tải cao điểm, loại dữ liệu nhạy cảm và phạm vi người/đối tác được phép?”
8. **Thành công:** “Chúng ta sẽ kiểm thử gì để khẳng định quy trình đủ tốt để vận hành?”

Bằng chứng nên gồm quan sát thao tác thực tế, mẫu dữ liệu đã ẩn danh, ví dụ lỗi hiện có, quy trình xử lý thủ công, chính sách hiện hành và thống kê lưu lượng khi có. Một câu trả lời từ cuộc họp có thể cần được đối chiếu với tình huống vận hành thật.

### 8.1. Bộ tài liệu bàn giao gọn nhưng đủ

Kết thúc bước khám phá yêu cầu, nhóm thiết kế API nên có:

- **Bản đồ actor–stakeholder:** bên tham gia, mục tiêu, quyền hạn, người sở hữu dữ liệu và người chịu trách nhiệm hỗ trợ.
- **Danh mục ca sử dụng:** mã, ưu tiên, trigger, điều kiện trước, luồng chính, nhánh ngoại lệ và kết quả.
- **Sơ đồ hành trình:** trình tự giữa các hệ thống cùng các trạng thái người dùng nhìn thấy.
- **Ma trận yêu cầu → hợp đồng:** từng nhu cầu dẫn đến dữ liệu, thao tác, response, lỗi, bảo mật và tiêu chí chấp nhận nào.
- **Phạm vi phát hành:** những gì có trong/ngoài phạm vi, giả định, phụ thuộc, quyết định đã chốt và câu hỏi còn mở.

Ma trận truy vết có thể rất đơn giản:

| Nhu cầu | Ca sử dụng | Phần hợp đồng liên quan | Cách kiểm chứng |
| --- | --- | --- | --- |
| Không tạo hai vận đơn khi mạng chập chờn | UC-01 | Khóa idempotency, tra cứu bằng mã yêu cầu | Gửi cùng yêu cầu lặp lại, kiểm tra chỉ một kết quả nghiệp vụ. |
| Người mua biết đơn đang được xử lý | UC-02 | `202`, trạng thái `PENDING`, endpoint kiểm tra hoặc webhook | Giả lập xử lý chậm, xác minh giao diện không báo “đã tạo xong”. |
| Nhân viên sửa được địa chỉ sai | UC-03 | Mã lỗi validation và trường lỗi rõ ràng | Gửi địa chỉ thiếu, kiểm tra phản hồi và luồng sửa dữ liệu. |
| Có thể điều tra thiếu sự kiện | UC-05 | ID tương quan và cơ chế đối soát | Bỏ qua webhook có kiểm soát, kiểm tra hệ thống phục hồi trạng thái. |

## 9. Tiêu chí chấp nhận: kiểm thử hành trình thay vì chỉ endpoint

Một endpoint trả `2xx` chỉ chứng minh một bước giao tiếp thành công. Kiểm thử tích hợp cần xác nhận **kết quả xuyên suốt và tính nhất quán của các trạng thái**.

Ví dụ tiêu chí theo cách diễn đạt Given–When–Then:

**AC-01 – Luồng tạo thành công**

```gherkin
Given một đơn hàng hợp lệ đã được đóng gói và chưa có vận đơn
When hệ thống đơn hàng gửi yêu cầu tạo vận đơn
Then đối tác tiếp nhận yêu cầu theo hợp đồng
And hệ thống đơn hàng hiển thị đúng trạng thái trung gian nếu đang xử lý
And khi nhận kết quả cuối, mã vận đơn được gắn với đúng lần giao
```

**AC-02 – Mất response và gửi lại**

```gherkin
Given đối tác có thể đã nhận yêu cầu đầu tiên nhưng consumer không nhận phản hồi
When consumer gửi lại cùng yêu cầu với khóa idempotency đã thống nhất
Then không xuất hiện vận đơn thứ hai cho cùng lần giao
And consumer có thể xác định kết quả hiện tại của yêu cầu
```

**AC-03 – Lỗi dữ liệu**

```gherkin
Given địa chỉ giao hàng thiếu thông tin bắt buộc
When hệ thống đơn hàng yêu cầu tạo vận đơn
Then provider từ chối theo schema lỗi đã thống nhất
And đội vận hành thấy lý do có thể hành động để sửa dữ liệu
And hệ thống không hiển thị vận đơn đã được tạo
```

Các bài kiểm thử bổ sung nên bao phủ quyền truy cập sai phạm vi, sự kiện trùng, sự kiện đến không đúng thứ tự, mất webhook, rate limit, thay đổi schema có tính tương thích và quy trình đối soát. Số liệu độ trễ và ngưỡng lỗi cần được đưa vào kiểm thử sau khi hai bên xác nhận yêu cầu phi chức năng.

## 10. Những lỗi phân tích yêu cầu thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Bắt đầu bằng danh sách endpoint | Thiếu bối cảnh và luồng phục hồi. | Phác họa mục tiêu, actor và hành trình trước. |
| Gọi chung mọi bên là “user” | Phân quyền và trách nhiệm mơ hồ. | Phân biệt người hưởng lợi, người thao tác, consumer, provider và chủ dữ liệu. |
| Đồng nhất HTTP thành công với nghiệp vụ thành công | Báo sai trạng thái trong xử lý bất đồng bộ. | Định nghĩa trạng thái cuối, trung gian và cách xác nhận kết quả. |
| Chỉ mô tả trường hợp thành công | Gặp lỗi thật mới phát hiện thiếu thiết kế. | Thêm timeout, retry, dữ liệu sai, sự kiện trùng và khả năng đối soát. |
| Không chỉ rõ nguồn tin cậy của dữ liệu | Hai hệ thống ghi đè lẫn nhau hoặc hiển thị trái ngược. | Chỉ định bên sở hữu từng đối tượng/trạng thái. |
| Coi mọi thông tin là bắt buộc gửi | Tăng rủi ro riêng tư, coupling và chi phí thay đổi. | Xác định mục đích và tối thiểu hóa dữ liệu. |
| Chốt “phải nhanh, phải ổn định” | Không thể ước lượng hoặc kiểm thử. | Thống nhất chỉ số, ngưỡng và cách đo dựa trên nhu cầu thật. |
| Không ghi phụ thuộc, giả định | Quyết định thiết kế dựa trên thông tin chưa xác nhận. | Duy trì danh sách câu hỏi mở và chủ sở hữu xác nhận. |

## 11. Bài thực hành ngắn

**Đề bài:** Một nền tảng học trực tuyến cần tích hợp hệ thống cấp chứng chỉ. Khi học viên hoàn tất khóa học, hệ thống tạo yêu cầu cấp chứng chỉ. Việc tạo PDF có thể kéo dài; học viên muốn tải được chứng chỉ ngay sau khi xử lý xong. Có trường hợp sự kiện hoàn thành khóa học được gửi lại.

Hãy thực hiện bốn việc:

1. Liệt kê người hưởng lợi, actor kích hoạt, API consumer, API provider, chủ dữ liệu chứng chỉ và đội xử lý lỗi.
2. Viết ca sử dụng “Cấp chứng chỉ sau hoàn thành khóa học” với trigger, điều kiện trước, luồng chính, nhánh lỗi và hậu điều kiện.
3. Vẽ hành trình từ “học viên hoàn thành” đến “học viên tải PDF”, đánh dấu chỗ xử lý bất đồng bộ và cập nhật trạng thái.
4. Đề xuất ít nhất ba tiêu chí chấp nhận, gồm một trường hợp lặp sự kiện và một trường hợp cấp chứng chỉ thất bại.

**Gợi ý đối chiếu:** người hưởng lợi là học viên; một dịch vụ học tập có thể là consumer còn dịch vụ cấp chứng chỉ là provider. Sự kiện hoàn thành là trigger, nhưng cần xác minh đã đạt điều kiện cấp chứng chỉ. Có thể biểu diễn trạng thái `REQUESTED → PROCESSING → ISSUED` hoặc `FAILED`. Khóa nghiệp vụ như `(learnerId, courseId, completionId)` *có thể* dùng để xác định một lần cấp chứng chỉ, nhưng quy tắc cấp lại hoặc nhiều chứng chỉ phải được chủ nghiệp vụ xác nhận trước. Học viên chỉ nhận liên kết tải khi tệp thực sự sẵn sàng; sự kiện trùng không được gây ra hai chứng chỉ ngoài ý muốn. Nếu cấp lỗi, cần trạng thái và đường phục hồi rõ ràng.

## 12. Tự kiểm tra trước khi chuyển sang thiết kế chi tiết

- [ ] Nêu được ai hưởng lợi, ai kích hoạt, ứng dụng nào là consumer/provider và bên nào sở hữu dữ liệu.
- [ ] Mỗi ca sử dụng có mục tiêu, trigger, điều kiện trước, luồng thành công, nhánh lỗi và kết quả nghiệp vụ.
- [ ] Hành trình thể hiện mọi điểm chuyển giao giữa các hệ thống, kể cả thời gian chờ và phương án phục hồi.
- [ ] Có quy tắc xử lý request lặp, timeout, dữ liệu lỗi và trạng thái đến trễ khi liên quan.
- [ ] Mọi yêu cầu dữ liệu và quyền truy cập đều có lý do từ nhu cầu thực tế.
- [ ] Phân biệt kết quả HTTP với trạng thái hoàn tất nghiệp vụ; có cách truy vấn hoặc nhận kết quả cuối.
- [ ] Xác định được phạm vi, phụ thuộc, giả định và người có thẩm quyền chốt các câu hỏi mở.
- [ ] Các yêu cầu quan trọng liên kết được với điều khoản hợp đồng và phép thử chấp nhận cụ thể.

**Ghi nhớ:** thiết kế API bắt đầu từ **ai cần đạt kết quả gì trong hành trình nào**. Khi điều đó được mô tả đủ rõ, mới có cơ sở chọn request–response, HTTP, cách trao đổi dữ liệu, xử lý lỗi, phiên bản và các cam kết về bảo mật, độ tin cậy, hiệu năng, tương thích sao cho phục vụ đúng nhu cầu tích hợp.
