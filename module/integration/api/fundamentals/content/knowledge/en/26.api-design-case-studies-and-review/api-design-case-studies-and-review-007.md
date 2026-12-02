# Lập phương án chuyển phiên bản mà các tích hợp hiện có vẫn hoạt động

Khi một API được nhiều hệ thống sử dụng, thay đổi cấu trúc dữ liệu hoặc hành vi của nó có thể khiến một tích hợp đang chạy ổn định bị lỗi ngay sau khi triển khai. Vì vậy, chuyển phiên bản API là bài toán quản lý **hợp đồng giao tiếp** giữa bên cung cấp và bên tiêu thụ, chứ không chỉ là đổi `/v1` thành `/v2`.

Bài học thuộc chủ đề **Tình huống tổng hợp và rà soát hợp đồng API** của nền tảng **INTEGRATION_API_FUNDAMENTALS**. Ta sẽ thiết kế một phương án chuyển phiên bản dựa trên kiến thức về request–response, URI, HTTP, cấu trúc dữ liệu, mã lỗi, bảo mật, độ tin cậy và hiệu năng. Đích đến là đưa tính năng mới vào sử dụng mà các tích hợp hiện hữu vẫn đáp ứng đúng hợp đồng đã cam kết trong suốt giai đoạn chuyển đổi.

## 1. Tình huống: API đơn hàng cần đổi cấu trúc

Giả sử một dịch vụ quản lý đơn hàng có API v1 đang phục vụ ba nhóm tiêu thụ:

| Bên tiêu thụ | Cách dùng API v1 | Ràng buộc cần làm rõ |
| --- | --- | --- |
| Đối tác vận chuyển | Đọc đơn hàng và trạng thái giao hàng theo lịch | Không thể cập nhật chương trình ngay khi nhà cung cấp phát hành phiên bản mới |
| Hệ thống kế toán | Đồng bộ tổng tiền và trạng thái thanh toán mỗi đêm | Có đối soát số liệu, yêu cầu đơn vị tiền và ý nghĩa trạng thái không thay đổi |
| Ứng dụng di động đời cũ | Hiển thị đơn hàng qua API | Một phần người dùng vẫn chạy bản ứng dụng cũ trong nhiều tuần hoặc nhiều tháng |

Đội phát triển muốn chuẩn hóa mô hình tài nguyên và bổ sung dữ liệu cho sản phẩm mới. API v1 trả về:

```http
GET /v1/orders/ord_1024 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "orderId": "ord_1024",
  "status": "paid",
  "total": 150000,
  "currency": "VND"
}
```

Trong hợp đồng v1, `total` là **số nguyên biểu thị đơn vị tiền nhỏ nhất**, `status` nhận các giá trị chữ thường như `pending`, `paid`, `cancelled`; `orderId` là định danh mà bên tiêu thụ sử dụng để đối chiếu đơn hàng.

Thiết kế đề xuất cho v2 là:

```http
GET /v2/orders/ord_1024 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```json
{
  "id": "ord_1024",
  "state": "PAID",
  "amount": {
    "minorUnits": 150000,
    "currency": "VND"
  },
  "updatedAt": "2026-06-02T08:30:00Z"
}
```

V2 đổi tên `orderId` thành `id`, `status` thành `state`, chuyển `total` và `currency` vào `amount`, đồng thời bổ sung thời điểm cập nhật. Nếu thay trực tiếp response v1 bằng response v2, chương trình kế toán đang đọc `total` có thể mất dữ liệu; ứng dụng cũ chỉ hiểu `status: "paid"` có thể hiển thị sai. Dù server vẫn trả `200 OK`, **hợp đồng tích hợp đã bị phá vỡ**.

**Yêu cầu đầu ra:** thiết kế v2 rõ ràng, tiếp tục phục vụ v1 theo đúng ngữ nghĩa cũ, chuyển dần từng bên tiêu thụ và chỉ ngừng v1 khi có bằng chứng về mức độ sẵn sàng.

## 2. Rà soát hợp đồng trước khi quyết định nâng phiên bản

Một hợp đồng API không chỉ gồm tên trường trong JSON. Cần kiểm tra đồng thời năm nhóm cam kết:

1. **Cấu trúc:** URI, phương thức HTTP, header, query parameter, tên trường, kiểu dữ liệu, giá trị bắt buộc và `null`.
2. **Ngữ nghĩa:** đơn vị đo, cách tính tổng tiền, ý nghĩa trạng thái, quy tắc lọc và phân trang.
3. **Hành vi:** mã trạng thái HTTP, lỗi, thứ tự sự kiện, idempotency, retry, thời điểm dữ liệu có hiệu lực.
4. **Bảo mật:** cách xác thực, phạm vi quyền, dữ liệu được phép nhìn thấy, hạn mức truy cập.
5. **Vận hành:** độ trễ, khả năng sẵn sàng, giới hạn kích thước, thời gian lưu trữ và nhịp phát hành.

Bảng dưới đây giúp phân loại một số thay đổi thường gặp. Kết luận về tương thích phải dựa vào **cách bên tiêu thụ thực sự xử lý phản hồi**, không chỉ dựa vào suy đoán của bên cung cấp.

| Thay đổi đề xuất | Rủi ro với khách hàng v1 | Hướng xử lý |
| --- | --- | --- |
| Thêm `updatedAt` dạng tùy chọn | Có thể an toàn nếu client bỏ qua trường lạ; client kiểm tra JSON theo schema đóng vẫn có thể lỗi | Kiểm thử với client hiện hữu trước khi bổ sung vào v1 |
| Đổi `total` từ số nguyên sang object | Client đọc số tiền sẽ lỗi hoặc hiểu sai | Chỉ áp dụng ở v2; v1 vẫn trả số nguyên |
| Đổi `paid` thành `PAID` | Client so sánh chuỗi hoặc dùng tập giá trị cố định sẽ lỗi | Giữ mã trạng thái cũ ở v1, ánh xạ ở adapter |
| Bắt buộc trường mới khi `POST` | Request hợp lệ trước đây có thể bị từ chối | Bổ sung giá trị mặc định/đường xử lý cũ ở v1 hoặc yêu cầu v2 |
| Thêm giá trị trạng thái mới | Client dùng enum đóng có thể không nhận ra | Xác định quy tắc tương thích trước khi mở tính năng |
| Đổi `201 Created` thành `200 OK`, đổi mã lỗi | Logic phía client có thể dựa vào mã HTTP | Giữ hành vi HTTP của v1; tài liệu hóa v2 riêng |
| Đổi đơn vị tiền hoặc quy tắc làm tròn | Có thể tạo chênh lệch tài chính dù JSON hợp lệ | Giữ đơn vị của v1; chuyển đổi có kiểm soát và kiểm thử số biên |
| Thay quyền truy cập hoặc giới hạn tải | Tích hợp có thể bị `401`, `403`, `429` hoặc suy giảm hiệu năng | Đánh giá bảo mật và khả năng tương thích theo từng nhóm client |

Đặc biệt, **thay đổi có vẻ chỉ là bổ sung** vẫn có thể gây lỗi nếu client giải mã nghiêm ngặt, xử lý mọi trạng thái bằng `switch` không có nhánh mặc định, hoặc dựa vào thứ tự dữ liệu. Quyết định phiên bản phải được xác nhận qua hợp đồng và kiểm thử thực tế.

### Lập danh mục bên tiêu thụ

Trước khi phát hành v2, lập bảng có thể cập nhật được cho từng tích hợp:

| Trường cần ghi nhận | Câu hỏi phải trả lời |
| --- | --- |
| Tên ứng dụng, đơn vị sở hữu, đầu mối | Ai có thể sửa và phát hành bản client? |
| Endpoint/phương thức và webhook đang dùng | Bên tiêu thụ phụ thuộc vào phần nào của hợp đồng? |
| Phiên bản thư viện/ứng dụng đang chạy | Có bao nhiêu bản cũ chưa thể nâng? |
| Lưu lượng theo client và phiên bản | Còn client nào đang dùng v1? Đo theo ngày/tuần ra sao? |
| Hành vi retry, cache, timeout, idempotency | Việc chuyển đổi có làm lặp giao dịch hoặc mất sự kiện không? |
| Môi trường kiểm thử, lịch phát hành, người xác nhận | Khi nào có thể chạy thử và chấp thuận chuyển đổi? |
| Mức độ quan trọng và đường quay lui | Sự cố sẽ ảnh hưởng đến nghiệp vụ nào? |

Không có dữ liệu lưu lượng không đồng nghĩa với không còn người sử dụng. Nếu chưa nhận diện đầy đủ client, cần bổ sung log/metric theo danh tính ứng dụng hoặc API key (không ghi token nhạy cảm), kết hợp liên hệ các đơn vị tích hợp.

## 3. Chốt chiến lược phiên bản và quy tắc tương thích

Với tình huống trên, phương án hợp lý là **chạy đồng thời `/v1` và `/v2` trên cùng dịch vụ nghiệp vụ**:

- `/v1` tiếp tục nhận request và trả response đúng hợp đồng v1, bao gồm tên trường, kiểu dữ liệu, ý nghĩa và mã lỗi đã cam kết.
- `/v2` công bố hợp đồng riêng; client mới hoặc đã nâng cấp chủ động gọi v2.
- Bên cung cấp không tự động điều hướng request v1 sang đường v2 rồi trả payload v2.
- Cả hai phiên bản thao tác trên cùng nguồn dữ liệu và quy tắc nghiệp vụ để tránh tạo hai bản ghi đơn hàng hay hai kết quả thanh toán khác nhau.

```mermaid
flowchart LR
    A["Đối tác / client cũ"] --> V1["/v1: kiểm tra + chuyển đổi hợp đồng v1"]
    B["Client đã nâng cấp"] --> V2["/v2: kiểm tra + chuyển đổi hợp đồng v2"]
    V1 --> S["Dịch vụ nghiệp vụ chung"]
    V2 --> S
    S --> D[("Dữ liệu đơn hàng thống nhất")]
    S --> E["Hàng đợi sự kiện / tích hợp nội bộ"]
```

Tại đây, `/v1` và `/v2` là phiên bản **hợp đồng công khai**, không nhất thiết tương ứng với hai bản triển khai ứng dụng. Lớp adapter hoặc facade của từng phiên bản chịu trách nhiệm xác thực dữ liệu, ánh xạ request/response và mã lỗi; dịch vụ nghiệp vụ chung xử lý quy tắc đơn hàng.

**Vì sao chọn version trong URI?** Trường hợp này cần hai hợp đồng tồn tại song song và nhiều nhóm client có chu kỳ nâng cấp khác nhau. Đường dẫn `/v1` và `/v2` dễ nhận biết, định tuyến, ghi log và đưa vào tài liệu. Header hoặc media type cũng là lựa chọn hợp lệ nếu hệ sinh thái đã thống nhất cách đó. Điều quan trọng là quy ước phải nhất quán; không tạo hai cơ chế chọn phiên bản mâu thuẫn nhau.

### Quy tắc bất biến cho v1

Cần ghi rõ trong tài liệu và kiểm thử hợp đồng:

- Các request v1 từng hợp lệ tiếp tục được chấp nhận với cùng ý nghĩa, trừ thay đổi bắt buộc vì yêu cầu bảo mật đã được xử lý bằng kế hoạch riêng.
- Trường v1 không bị xóa, đổi tên, đổi kiểu hoặc đổi đơn vị một cách âm thầm.
- Các trạng thái, lỗi và header mà client phụ thuộc phải được giữ tương thích.
- Việc cập nhật mô hình lưu trữ nội bộ không được làm mất khả năng dựng response v1.
- Nếu một tính năng mới tạo dữ liệu mà v1 không biểu diễn chính xác được, phải giải quyết khả năng tương thích **trước khi** cho phép tính năng đó ảnh hưởng đến client v1.

Chỉ gắn thêm hậu tố phiên bản mà không duy trì các quy tắc trên sẽ không bảo vệ được tích hợp cũ.

## 4. Thiết kế lớp chuyển đổi và xử lý trường hợp khó

Một bảng ánh xạ giúp tách thay đổi về **cách biểu diễn** khỏi thay đổi về **nghiệp vụ**:

| Dữ liệu chuẩn dùng chung | Response v1 | Response v2 |
| --- | --- | --- |
| `order.id` | `orderId` | `id` |
| `order.paymentState = PAID` | `status: "paid"` | `state: "PAID"` |
| `order.totalMinorUnits` | `total` (số nguyên) | `amount.minorUnits` (số nguyên) |
| `order.currency` | `currency` | `amount.currency` |
| `order.updatedAt` | Không bắt buộc công khai | `updatedAt` theo ISO 8601 UTC |

Ví dụ pseudocode cho hai bộ trình bày:

```ts
function toV1(order: Order) {
  return {
    orderId: order.id,
    status: toLegacyStatus(order.paymentState),
    total: order.totalMinorUnits,
    currency: order.currency
  };
}

function toV2(order: Order) {
  return {
    id: order.id,
    state: order.paymentState,
    amount: {
      minorUnits: order.totalMinorUnits,
      currency: order.currency
    },
    updatedAt: order.updatedAt.toISOString()
  };
}
```

Hàm `toLegacyStatus` phải có bảng chuyển đổi được kiểm thử. Ví dụ `PAID → paid`, `PENDING → pending`, `CANCELLED → cancelled`. Không được âm thầm ánh xạ một trạng thái mới như `PARTIALLY_REFUNDED` thành `paid` chỉ để tránh lỗi kỹ thuật: kế toán có thể hiểu nhầm toàn bộ tiền vẫn đã thanh toán.

Khi v2 bổ sung trạng thái mới chưa có trong v1, nhóm thiết kế phải chọn và ghi nhận một quyết định nghiệp vụ rõ ràng, chẳng hạn:

1. Chưa bật tính năng tạo trạng thái mới cho đơn hàng mà client v1 vẫn phải xử lý.
2. Chỉ đưa tính năng vào nhóm đã nâng lên v2, có kiểm tra khả năng tương thích của dữ liệu được chia sẻ.
3. Bổ sung biểu diễn tương thích được các client v1 chấp nhận **sau khi kiểm thử và thỏa thuận**, nếu việc bổ sung không làm sai ý nghĩa.

Nếu chưa có cách biểu diễn trung thực, đây là **điều kiện chặn phát hành**, không phải lỗi có thể giải quyết bằng một giá trị mặc định tùy tiện.

### Request ghi dữ liệu, retry và idempotency

Bài toán tương thích quan trọng nhất thường nằm ở API ghi dữ liệu. Giả sử v1 dùng:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: req-789
```

```json
{
  "total": 150000,
  "currency": "VND"
}
```

V2 dùng cấu trúc `amount`, nhưng cả hai phải gọi cùng quy tắc tạo đơn hàng. Nếu một client gửi lại request vì timeout, `Idempotency-Key` phải giúp tránh tạo trùng đơn; cơ chế lưu và so khớp khóa cần xác định theo danh tính client, loại thao tác và nội dung nghiệp vụ chuẩn hóa. Không được để hai adapter thực hiện hai lệnh ghi độc lập cho cùng một ý định nghiệp vụ.

Cần thống nhất cả các tình huống lỗi:

- Client v1 gửi request thiếu `total`: trả mã HTTP và cấu trúc lỗi đúng v1.
- Client v2 gửi `amount.minorUnits` không hợp lệ: trả lỗi theo hợp đồng v2.
- Cả hai cùng gặp xung đột nghiệp vụ: dùng chung quy tắc nghiệp vụ, nhưng chuyển mã/response lỗi về dạng tương ứng với từng phiên bản.
- Timeout hoặc lỗi tạm thời: quy tắc retry, `Retry-After` nếu có, và idempotency phải tránh hiệu ứng lặp ngoài ý muốn.

### Webhook và các hợp đồng liên đới

Nếu hệ thống phát sự kiện `order.paid`, cần rà soát **payload webhook, tên sự kiện, cơ chế ký, retry, thứ tự giao nhận và quy tắc xác nhận**. Một client gọi REST v1 có thể đồng thời nhận webhook v1; chỉ chuyển endpoint REST là chưa đủ. Có thể gán phiên bản đăng ký webhook cho từng consumer, giữ payload cũ cho đăng ký v1 và phát payload v2 cho đăng ký mới. Hai sự kiện cho hai phiên bản chỉ là hai **cách biểu diễn của cùng một sự kiện nghiệp vụ**, không phải hai giao dịch.

Không tự thay OAuth scope, mở rộng quyền xem đơn hàng hoặc bỏ kiểm tra phân quyền trong adapter cũ. Mỗi phiên bản đều phải thực thi chính sách truy cập ở mức người dùng/đơn hàng phù hợp, và log không được để lộ access token hoặc dữ liệu cá nhân không cần thiết.

## 5. Kế hoạch chuyển đổi có cổng kiểm soát

Dưới đây là một kế hoạch mẫu theo **các giai đoạn**, không mặc định một số ngày cố định. Thời lượng hỗ trợ v1 cần dựa trên cam kết dịch vụ, mức độ quan trọng và khả năng phát hành của từng đối tác.

| Giai đoạn | Công việc chính | Điều kiện đi tiếp |
| --- | --- | --- |
| **0. Kiểm kê** | Xác định consumer, endpoint, webhook, mức sử dụng, hợp đồng và người chịu trách nhiệm | Có danh mục bên tiêu thụ và đường liên hệ; đã nêu rõ những client chưa đo được |
| **1. Đóng băng hợp đồng v1** | Lưu OpenAPI/schema v1, ví dụ request–response, mã lỗi và test hành vi; thiết kế OpenAPI v2 | Review xác nhận thay đổi breaking nằm ở v2; không có đổi ngữ nghĩa ngầm trong v1 |
| **2. Triển khai song song** | Thêm adapter v2 dùng chung nghiệp vụ; giữ tuyến v1 và dữ liệu thống nhất | Test hợp đồng v1 pass; kiểm thử chức năng/bảo mật của v2 pass |
| **3. Thử nghiệm có kiểm soát** | Chạy môi trường thử nghiệm, so sánh response; shadow traffic chỉ cho tác vụ đọc và có bảo vệ dữ liệu | Chênh lệch ngữ nghĩa đã giải thích; không phát sinh giao dịch trùng hoặc rò rỉ dữ liệu |
| **4. Chuyển từng nhóm** | Mở v2 theo client/tenant, hỗ trợ SDK, tài liệu, test sandbox, theo dõi lỗi và độ trễ | Client thử nghiệm xác nhận kết quả nghiệp vụ, chỉ số đạt ngưỡng đã thống nhất |
| **5. Công bố lộ trình ngừng v1** | Thông báo chính thức, hỗ trợ nâng cấp, theo dõi traffic v1, nhắc nhóm chưa chuyển | Có xác nhận từ chủ sở hữu và bằng chứng không còn phụ thuộc v1 cần duy trì |
| **6. Ngừng v1 có kiểm soát** | Chặn hoặc gỡ v1 theo lịch đã cam kết, chuẩn bị hỗ trợ sự cố | Qua thời hạn đã thông báo, xử lý xong ngoại lệ và đạt điều kiện tắt v1 |

Các nhóm có thể ở các giai đoạn khác nhau: client A đã dùng v2, client B vẫn gọi v1. Không ép toàn hệ thống chuyển một lần nếu không có yêu cầu nghiệp vụ buộc làm vậy.

**Quy trình cho một client cụ thể:**

1. Gửi tài liệu khác biệt v1/v2, hướng dẫn chuyển đổi, ví dụ request/response, schema lỗi và sandbox.
2. Client xác nhận luồng đọc, tạo/cập nhật đơn, phân trang, webhook và xử lý retry trên môi trường thử nghiệm.
3. Bật v2 cho một phần lưu lượng hoặc một tenant; theo dõi kết quả nghiệp vụ cùng lỗi kỹ thuật.
4. Mở rộng khi tiêu chí nghiệm thu đạt và có người chịu trách nhiệm phê duyệt.
5. Chỉ đánh dấu “đã chuyển” khi xác nhận client không còn request và đăng ký webhook v1 cần thiết.

### Quay lui và an toàn dữ liệu

Trong giai đoạn chuyển đổi, giữ tuyến v1 hoạt động để client có thể đổi cấu hình gọi về v1 **nếu tính năng mà họ đang dùng vẫn tương thích với v1**. Nếu v2 đã tạo dữ liệu hoặc trạng thái mới mà v1 không hiểu, cần có cơ chế tương thích đã thiết kế sẵn hoặc giới hạn phát hành tính năng đó trước khi sử dụng v2; việc đổi URL đơn thuần không thể quay lui dữ liệu.

Có thể dùng feature flag theo client/tenant để tắt nhanh tính năng mới và tuyến v2 gặp sự cố. Cần phân biệt:

- **Quay lui client:** đưa client thử nghiệm về hợp đồng v1 đang được hỗ trợ.
- **Quay lui logic ứng dụng:** tắt hoặc trở lại phiên bản code xử lý an toàn.
- **Quay lui thay đổi dữ liệu:** chỉ thực hiện khi đã có kịch bản migration ngược được kiểm chứng; không giả định có thể tự động đảo mọi thay đổi CSDL.

Không thực hiện “ghi kép” v1/v2 vào hai cơ sở dữ liệu riêng nếu không có thiết kế nhất quán và đối soát rõ ràng. Một nguồn dữ liệu thống nhất giảm nguy cơ hai phiên bản trả các kết quả nghiệp vụ khác nhau.

## 6. Kiểm thử hợp đồng và nghiệm thu tương thích

Kiểm thử ở hai góc nhìn: **v1 có tiếp tục hoạt động như trước không**, và **v2 có đáp ứng hợp đồng mới không**.

### Bộ kiểm thử tối thiểu

| Nhóm kiểm thử | Trường hợp tiêu biểu | Kết quả mong đợi |
| --- | --- | --- |
| Hợp đồng v1 | Client cũ giải mã response, gửi request hợp lệ, đọc các enum cũ | Không phải sửa client vẫn hoạt động đúng |
| Hợp đồng v2 | Trường bắt buộc, loại dữ liệu, `null`, `amount`, timestamp, mã lỗi | Khớp OpenAPI/schema v2 |
| Ngữ nghĩa | Tiền nhiều chữ số, đơn hàng hủy, hoàn tiền, làm tròn, trạng thái mới | Kết quả không sai đơn vị hoặc ý nghĩa |
| Hành vi HTTP | `200/201/204`, `400/401/403/404/409/422/429`, retry, cache | Mã và hành vi đúng từng hợp đồng đã công bố |
| Ghi dữ liệu | Gửi lại cùng idempotency key, retry sau timeout, gửi qua hai phiên bản | Không tạo tác dụng nghiệp vụ trùng ngoài quy tắc đã định |
| Phân quyền | Không đọc được đơn của tenant khác; scope/token hết hạn | Cả v1 và v2 đều áp dụng kiểm tra quyền |
| Webhook | Payload, signature, duplicate, retry, ACK, thứ tự sự kiện | Consumer phiên bản cũ vẫn xử lý sự kiện hợp lệ |
| Hiệu năng và chịu tải | Lưu lượng hỗn hợp v1/v2, request lớn, lỗi phụ thuộc | Đạt SLO và giới hạn tài nguyên đã thỏa thuận |

Ngoài kiểm tra schema, cần chạy **contract test với phiên bản client thật** hoặc bộ test do đối tác cung cấp. OpenAPI có thể xác nhận cấu trúc nhưng không tự phát hiện client đang hiểu `total` theo đơn vị khác hoặc sắp xếp bản ghi theo một thứ tự không được ghi trong hợp đồng.

Ví dụ kiểm thử hồi quy cho v1 (TypeScript minh họa):

```ts
it("giữ nguyên dữ liệu mà client v1 cần", async () => {
  const response = await api.get("/v1/orders/ord_1024");

  expect(response.status).toBe(200);
  expect(response.data.orderId).toBe("ord_1024");
  expect(response.data.status).toBe("paid");
  expect(response.data.total).toBe(150000);
  expect(typeof response.data.total).toBe("number");
  expect(response.data.currency).toBe("VND");
});
```

Bài test trên chỉ minh họa các trường trọng yếu. Trong dự án thực tế cần thêm kiểm thử các nhánh lỗi, tập trạng thái, phân quyền, response header và ca đối soát cuối ngày. Khi thay đổi schema, nên so sánh định nghĩa v1 mới với bản hợp đồng v1 đã phát hành và chặn những khác biệt chưa được phê duyệt.

### Theo dõi khi chạy song song

Dashboard cần phân tách theo `api_version`, `client_id` hoặc tenant, endpoint và mã HTTP. Các tín hiệu nên có:

- Số request, số client còn hoạt động trên v1 và xu hướng qua các cửa sổ thời gian phù hợp.
- Tỷ lệ lỗi `4xx`, `5xx`, timeout, độ trễ phân vị cao; so sánh v1 trước/sau khi ra v2.
- Số lượng lỗi parse/schema ở client, tỷ lệ thất bại chuyển đổi và mã lỗi chưa ánh xạ được.
- Số lần xử lý trùng idempotency key, kết quả đối soát tiền/đơn hàng, sai lệch giữa dữ liệu v1 và v2.
- Tỷ lệ giao webhook thành công, số lần retry, sự kiện chưa được xác nhận.
- Trạng thái hoàn thành nâng cấp do từng bên tiêu thụ xác nhận.

Thiết lập ngưỡng và cảnh báo từ SLO thực tế; không lấy con số tùy ý làm bằng chứng “an toàn”. Khi cần đối chiếu hai response, dùng cùng dữ liệu nghiệp vụ chuẩn và so sánh **giá trị sau chuẩn hóa**, không so sánh hai JSON như chuỗi vì tên trường cố ý khác nhau.

## 7. Truyền thông và tiêu chí kết thúc hỗ trợ v1

Công bố phiên bản mới cần tối thiểu một bộ tài liệu: hợp đồng v1/v2; bảng thay đổi breaking; ví dụ chuyển đổi; hướng dẫn SDK/config; sandbox; mốc thông báo và thời hạn hỗ trợ; đầu mối xử lý lỗi; tiêu chí xác nhận đã chuyển. Có thể bổ sung thông tin deprecation hoặc sunset qua tài liệu và HTTP header phù hợp, nhưng không chỉ dựa vào header để truyền thông cho các tích hợp chạy theo lịch hay ít được cập nhật.

Mẫu nội dung thông báo ngắn, cần thay các ô bằng giá trị được phê duyệt:

> API đơn hàng v2 đã sẵn sàng tại `/v2/orders`. API v1 tại `/v1/orders` tiếp tục được hỗ trợ trong giai đoạn chuyển đổi. V2 thay `orderId` bằng `id`, `status` bằng `state` và gom `total`/`currency` vào `amount`. Vui lòng kiểm thử ở môi trường sandbox, xác nhận lịch nâng cấp với nhóm tích hợp trước **[ngày xác nhận]**. Ngày dự kiến kết thúc hỗ trợ v1 là **[ngày đã thống nhất]**; mọi thay đổi lịch sẽ được thông báo qua **[kênh liên hệ]**.

Chỉ đề xuất tắt v1 khi có bằng chứng đáp ứng các điều kiện sau:

- Không còn client cần hỗ trợ v1 theo phạm vi và cửa sổ quan sát đã thống nhất; các trường hợp ngoại lệ có quyết định xử lý.
- Đã xác nhận các luồng request ghi, đọc, webhook, retry, đối soát và quyền truy cập của từng tích hợp quan trọng ở v2.
- Các chỉ số lỗi, độ trễ, tính nhất quán và mất sự kiện đạt tiêu chí nghiệm thu.
- Đã thông báo đúng hạn, có đầu mối hỗ trợ và phương án xử lý sự cố sau khi chuyển.
- Không còn tính năng hoặc dữ liệu mới phụ thuộc vào giả định sai về khả năng tương thích ngược.

Tính đến thời điểm tắt v1, việc “không thấy request trong một ngày” có thể chưa đủ: một tiến trình kế toán có thể chỉ chạy cuối tháng hoặc khi phát sinh giao dịch hiếm. Cửa sổ đo phải bao phủ chu kỳ sử dụng thực tế.

## 8. Bài tập rà soát phương án

Giả sử v2 bổ sung trạng thái `PARTIALLY_REFUNDED`. Một đề xuất là giữ nguyên `/v1/orders`, đổi `status` trả về thành `PARTIALLY_REFUNDED`, và thông báo “client v1 chỉ cần bỏ qua giá trị lạ”.

**Hãy đánh giá:**

1. Hợp đồng v1 có được giữ nguyên không? Vì sao?
2. Nếu hệ thống kế toán chỉ hiểu `paid`, `pending`, `cancelled`, rủi ro nghiệp vụ là gì?
3. Cần thêm quyết định thiết kế và phép kiểm thử nào trước khi bật tính năng?
4. Điều kiện nào cho phép chuyển đối tác kế toán sang v2 và cuối cùng ngừng v1?

**Gợi ý lời giải:** Đề xuất ban đầu chưa an toàn vì mở rộng enum có thể làm lỗi chương trình dùng tập trạng thái đóng; quan trọng hơn, trạng thái hoàn tiền ảnh hưởng trực tiếp đến số liệu đối soát. Cần xác định cách thể hiện đúng nghĩa, giới hạn tính năng cho các bên đã nâng cấp hoặc có biểu diễn tương thích được kiểm chứng. Sau đó kiểm thử client kế toán, dữ liệu tiền, webhook, retry và đối soát. Chỉ khi đối tác xác nhận luồng nghiệp vụ mới, lưu lượng v1 đã được kiểm tra trong một chu kỳ đủ dài và đáp ứng điều kiện công bố ngừng hỗ trợ mới được tắt v1.

## 9. Mẫu phương án để sử dụng trong dự án

Có thể chốt bản kế hoạch chuyển phiên bản bằng một trang quyết định gồm các nội dung:

| Mục | Nội dung cần ghi |
| --- | --- |
| Phạm vi | API nào đổi, endpoint nào giữ nguyên, có webhook/SDK đi kèm hay không |
| Lý do | Nhu cầu nghiệp vụ nào bắt buộc thay đổi hợp đồng |
| Hợp đồng v1/v2 | URI, request/response, lỗi, trạng thái, đơn vị, phân quyền |
| Phân loại tương thích | Danh sách thay đổi breaking và cách xử lý từng thay đổi |
| Kiến trúc | Adapter từng phiên bản, dịch vụ và dữ liệu dùng chung, kiểm soát tính năng |
| Danh mục consumer | Chủ sở hữu, phiên bản đang dùng, lịch nâng cấp, dữ liệu lưu lượng |
| Kế hoạch theo giai đoạn | Thử nghiệm, mở rộng, cổng nghiệm thu, truyền thông, thời hạn hỗ trợ |
| Đo lường và quay lui | Chỉ số, cảnh báo, người trực, điều kiện tắt/đảo tuyến an toàn |
| Quyết định còn mở | Trạng thái không ánh xạ, dữ liệu không biểu diễn được, client chưa liên hệ |
| Phê duyệt | Đại diện nghiệp vụ, kỹ thuật, bảo mật và các bên tích hợp quan trọng |

Một phương án tốt cần chứng minh được cả hai điều: **client cũ tiếp tục thực hiện đúng nghiệp vụ theo hợp đồng v1**, và **client mới nhận được khả năng của v2 theo một lộ trình có thể đo lường, xác nhận và xử lý sự cố**. Đây là chuẩn để rà soát một ca chuyển phiên bản API xuyên hệ thống.
