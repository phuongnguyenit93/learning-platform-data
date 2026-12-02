# Phân loại dữ liệu nhạy cảm và mức độ tin cậy giữa các bên

## 1. Vì sao phải phân loại dữ liệu trước khi thiết kế API?

Một sàn thương mại điện tử tích hợp với đối tác giao hàng. Đối tác cần biết địa chỉ nhận hàng và cách liên hệ với người nhận để phát kiện. Nhưng hệ thống bán hàng còn lưu lịch sử mua sắm, phương thức thanh toán, giá vốn, ghi chú chăm sóc khách hàng và khóa truy cập dịch vụ. Nếu xây API bằng cách đưa nguyên đối tượng `Order` ra ngoài, đối tác có thể nhận nhiều thông tin hơn mục đích giao hàng yêu cầu.

Ngược lại, nếu chỉ cho đối tác xem mã đơn và tình trạng “đang vận chuyển”, họ có thể không đủ thông tin để thực hiện công việc. Vì vậy, người thiết kế API cần giải quyết **hai câu hỏi khác nhau nhưng liên quan chặt chẽ**:

1. **Dữ liệu nào được trao đổi, nhạy cảm đến mức nào và vì sao cần trao đổi?**
2. **Bên nào được quyền thực hiện thao tác nào trên dữ liệu nào, trong điều kiện nào?**

Đây là phần quan trọng của việc **xác định nhu cầu tích hợp và phạm vi hợp đồng API**. Quyết định về dữ liệu ảnh hưởng trực tiếp tới cấu trúc request/response, lỗi, xác thực, phân quyền, lưu trữ, ghi log, hiệu năng, độ tin cậy và khả năng thay đổi API về sau.

> Trong bài này, các nhãn phân loại và mức độ tin cậy là **mô hình minh họa** cho việc phân tích yêu cầu. Không có một bộ tên nhãn hay một hệ thống cấp độ tin cậy duy nhất áp dụng cho mọi tổ chức. Việc phân loại thực tế phải dựa vào chính sách nội bộ, ngữ cảnh dữ liệu và nghĩa vụ pháp lý/hợp đồng liên quan.

## 2. Phân loại dữ liệu theo mức độ nhạy cảm

**Dữ liệu nhạy cảm** là thông tin mà việc lộ, thay đổi sai, sử dụng sai mục đích hoặc mất khả năng truy cập có thể gây ảnh hưởng đáng kể tới cá nhân, tổ chức hay hoạt động của hệ thống. Nhạy cảm không đồng nghĩa với “phải có mật khẩu”; một địa chỉ giao hàng hợp lệ vẫn có thể gây hại nếu bị chia sẻ sai đối tượng.

Một mô hình phân loại tham khảo:

| Mức | Đặc điểm | Ví dụ | Định hướng trao đổi qua API |
| --- | --- | --- | --- |
| **Công khai** | Được phép công bố cho mọi người theo chủ đích | Danh mục điểm giao dịch công khai, tài liệu API công khai | Vẫn bảo đảm tính toàn vẹn; không suy ra mọi endpoint liên quan đều công khai |
| **Nội bộ** | Phục vụ hoạt động trong tổ chức, không dự kiến công bố rộng | Chỉ số vận hành nội bộ, mã quy trình, báo cáo nhóm | Chỉ cấp cho hệ thống/nhân sự có nhu cầu; hạn chế xuất ra đối tác |
| **Mật / hạn chế chia sẻ** | Tiết lộ có thể ảnh hưởng khách hàng, hoạt động hoặc lợi thế kinh doanh | Địa chỉ giao hàng, số điện thoại, danh sách đơn hàng, giá theo hợp đồng | Xác thực và phân quyền theo đối tượng; tối thiểu hóa trường, phạm vi và thời gian truy cập |
| **Đặc biệt nhạy cảm / bí mật** | Tiết lộ hoặc lạm dụng có thể gây thiệt hại nghiêm trọng; có thể chịu quy định chuyên biệt | Mật khẩu, khóa API, private key, token truy cập còn hiệu lực, dữ liệu tài chính hoặc sức khỏe thuộc diện bảo vệ nghiêm ngặt | Tránh trao đổi nếu không thực sự cần; dùng cơ chế chuyên dụng, kiểm soát chặt, không ghi log bí mật |

Các ví dụ trong bảng **không phải danh sách phân loại mặc định**. Chẳng hạn, giá bán công khai có thể là dữ liệu công khai, còn giá chiết khấu riêng cho đối tác có thể là bí mật kinh doanh. Thông tin vị trí, địa chỉ IP hay mã khách hàng có thể cần bảo vệ khi có khả năng liên kết với cá nhân.

### 2.1. Không chỉ nhìn vào kiểu trường

Hãy xem ba trường cùng có kiểu `string`:

```json
{
  "shipmentId": "SHP-5831",
  "recipientPhone": "+84-***-***-521",
  "accessToken": "<secret>"
}
```

- `shipmentId` là mã kiện hàng. Riêng nó có thể chưa tiết lộ nhiều, nhưng nếu tra cứu mã này trả về danh tính người nhận thì mã cũng cần được bảo vệ khỏi việc dò đoán.
- `recipientPhone` là thông tin liên hệ của cá nhân; quyền truy cập cần gắn với mục đích giao hàng và thời gian phù hợp.
- `accessToken` là **thông tin xác thực**. Ai chiếm được token hợp lệ có thể gọi API với quyền mà token đại diện. Token cần được xử lý như bí mật dù nó có cùng kiểu `string` với hai trường còn lại.

Schema JSON chỉ mô tả cấu trúc. **Ý nghĩa, ngữ cảnh sử dụng và hậu quả của việc rò rỉ** mới là yếu tố quyết định mức độ nhạy cảm.

### 2.2. Xem xét cả tính bí mật, toàn vẹn và sẵn sàng

Ba thuộc tính thường dùng để đánh giá ảnh hưởng là:

- **Confidentiality – tính bí mật:** dữ liệu có bị lộ cho người hoặc hệ thống không được phép không?
- **Integrity – tính toàn vẹn:** dữ liệu có bị sửa sai, giả mạo hoặc mất tính chính xác không?
- **Availability – tính sẵn sàng:** bên được phép có truy cập dữ liệu đúng lúc để hoàn thành nghiệp vụ không?

Ví dụ, địa chỉ người nhận bị lộ gây rủi ro về **bí mật**; địa chỉ bị thay thành địa chỉ của kẻ gian gây rủi ro **toàn vẹn**; dịch vụ không trả được địa chỉ khi tài xế đang giao hàng gây vấn đề **sẵn sàng**. Cùng một trường dữ liệu có thể quan trọng ở cả ba chiều, và mức độ bảo vệ không nhất thiết giống nhau.

Một bảng đánh giá sơ bộ:

| Dữ liệu | Rò rỉ | Bị sửa sai | Không truy cập được |
| --- | --- | --- | --- |
| Địa chỉ giao hàng | Lộ thông tin cá nhân, nơi nhận hàng | Giao nhầm hoặc chuyển hướng kiện | Trễ hoặc không giao được |
| Trạng thái giao hàng | Có thể lộ hoạt động mua sắm khi gắn với người nhận | Cập nhật sai quy trình hoặc thông báo khách hàng | Không theo dõi được tiến độ |
| Khóa truy cập API | Có thể bị chiếm quyền gọi API | Có thể dẫn đến mất quyền hoặc dùng sai danh tính | Tích hợp không xác thực được |
| Giá vốn sản phẩm | Lộ bí mật kinh doanh | Báo cáo sai, quyết định giá sai | Ảnh hưởng một số quy trình nội bộ |

Mức ảnh hưởng cụ thể phải được chấm theo nghiệp vụ, quy mô dữ liệu và chính sách của tổ chức. Không nên gán mức “cao” hoặc “thấp” chỉ từ tên cột.

### 2.3. Dữ liệu được kết hợp có thể nhạy cảm hơn từng trường

Một mã vận đơn đơn lẻ có vẻ ít nhạy cảm. Nhưng khi ghép mã vận đơn với địa chỉ, số điện thoại, thời gian giao hàng và lịch sử đơn, đối tác có thể suy ra hành vi của người nhận. Vì thế, phải đánh giá **toàn bộ response**, cả khả năng liên kết nhiều lần gọi và dữ liệu đã có ở phía tiêu thụ.

Ẩn vài ký tự, băm mã định danh hay thay tên bằng một mã khác chưa chắc biến dữ liệu thành vô danh: nếu vẫn có cách liên kết để nhận diện cá nhân, dữ liệu vẫn cần được bảo vệ theo chính sách phù hợp. Mã định danh có thể trở thành khóa truy cập gián tiếp nếu endpoint cho phép tra cứu quá rộng.

## 3. Mức độ tin cậy giữa các bên tích hợp

**Mức độ tin cậy** ở đây là cách mô tả mức độ một bên đã được xác minh và được phép thực hiện các thao tác cụ thể trong một mối quan hệ tích hợp. Nó không phải điểm đánh giá đạo đức của công ty hay một quyền sử dụng dữ liệu vô hạn.

Một phân nhóm thực dụng khi khảo sát hệ thống:

| Quan hệ | Ví dụ | Cần xác minh và giới hạn |
| --- | --- | --- |
| Trong cùng ứng dụng/nhóm vận hành | Frontend gọi backend của cùng sản phẩm | Danh tính người dùng, quyền từng tài nguyên, giả định bảo mật giữa trình duyệt và server |
| Giữa các dịch vụ nội bộ | Order Service gọi Inventory Service | Danh tính workload, quyền tác vụ, phạm vi dịch vụ, khả năng truy vết |
| Với đối tác đã có hợp đồng | Sàn thương mại gọi API công ty vận chuyển | Danh tính tổ chức và ứng dụng, mục đích dùng dữ liệu, phạm vi kiện hàng, giới hạn chia sẻ và trách nhiệm sự cố |
| Với ứng dụng hoặc người dùng bên ngoài | Khách hàng gọi API tra cứu đơn | Xác thực phù hợp, quyền đối với chính đơn đó, bảo vệ chống dò mã và lạm dụng |

**Ở cùng mạng nội bộ không có nghĩa luôn đáng tin.** Một dịch vụ nội bộ có thể bị lỗi hoặc bị chiếm quyền; một đối tác đã ký hợp đồng vẫn có thể dùng token quá rộng. Quyền API nên được quyết định từ danh tính, vai trò, tài nguyên, ngữ cảnh và chính sách đã công bố, chứ không chỉ từ địa chỉ mạng hoặc tên tổ chức.

### 3.1. Phân biệt xác thực, phân quyền và niềm tin nghiệp vụ

Ba câu hỏi thường bị nhập làm một:

1. **Authentication – xác thực:** Ai đang gọi? Ví dụ token hợp lệ đại diện cho ứng dụng giao vận A.
2. **Authorization – phân quyền:** Với danh tính đó, thao tác trên **kiện hàng cụ thể** có được phép không? Ứng dụng A chỉ được đọc những kiện đã giao cho A.
3. **Độ tin cậy đối với dữ liệu và hành vi:** Có thể chấp nhận thông tin do đối tác gửi ở mức nào? Ví dụ sự kiện “đã giao hàng” có cần kiểm tra chữ ký, mã đối chiếu hoặc bằng chứng từ quy trình khác không?

Xác thực thành công **không tự động cấp quyền** đọc mọi đơn hàng. Cũng không có nghĩa tất cả nội dung trong request là sự thật. Một đối tác có thể gửi `shipmentId` mà họ không được phân công, hoặc cập nhật một trạng thái không hợp lệ theo quy trình.

### 3.2. Trust boundary – ranh giới tin cậy

**Ranh giới tin cậy** là điểm dữ liệu hoặc quyền điều khiển đi từ một miền có cách quản lý, danh tính hay bảo đảm an toàn khác sang miền của hệ thống nhận. Mỗi lần vượt ranh giới, cần xác minh những giả định đã dùng.

```mermaid
flowchart LR
    subgraph Partner["Miền đối tác vận chuyển"]
        P["Ứng dụng đối tác"]
    end
    subgraph Company["Miền hệ thống bán hàng"]
        G["API Gateway / Điểm vào"]
        S["Shipment Service"]
        D[("CSDL đơn giao hàng")]
    end
    P -->|"HTTPS + credential"| G
    G -->|"Danh tính đã kiểm tra"| S
    S -->|"Dữ liệu được phép đọc"| D
    D --> S
    S -->|"Phản hồi tối thiểu theo quyền"| G
    G --> P
```

Trong sơ đồ, ranh giới rõ nhất là **đối tác ↔ API của công ty**. Bên trong công ty cũng có thể có ranh giới khác giữa gateway, dịch vụ và cơ sở dữ liệu. Kiểm tra token ở gateway hữu ích, nhưng dịch vụ nghiệp vụ vẫn phải kiểm soát quyền với **từng kiện hàng** vì gateway có thể chưa biết quan hệ phân công giao hàng.

Điểm cần ghi khi phân tích ranh giới gồm: nguồn gọi, chủ thể được xác thực, dữ liệu đầu vào, tài nguyên đích, quyền cần có, cơ chế kiểm chứng, dữ liệu trả ra và nhật ký cần giữ.

## 4. Chuyển mức độ nhạy cảm và tin cậy thành phạm vi hợp đồng API

Mỗi luồng tích hợp nên trả lời được:

**Ai** cần **dữ liệu nào**, để làm **nghiệp vụ gì**, trong **khoảng thời gian nào**, qua **thao tác nào**, và **điều kiện gì khiến truy cập bị từ chối**?

Ví dụ yêu cầu “đối tác cần thông tin đơn hàng” còn quá rộng. Một bản yêu cầu đã giới hạn rõ hơn:

> Ứng dụng của đối tác vận chuyển được đọc địa chỉ giao hàng và số điện thoại chuyển tiếp của **những kiện đã được phân công cho chính đối tác đó**, trong thời gian phục vụ giao hàng; không được xem giá vốn, lịch sử mua sắm, thông tin thanh toán hoặc đơn thuộc đối tác khác.

Quy tắc này quyết định **cấu trúc response** và **logic phân quyền** chứ không chỉ quyết định việc có token hay không.

### 4.1. Lập danh mục dữ liệu theo nhu cầu sử dụng

| Trường dữ liệu | Mục đích bên giao vận | Mức nhạy cảm minh họa | Quyết định về API |
| --- | --- | --- | --- |
| `shipmentId` | Nhận diện kiện và đối chiếu trạng thái | Nội bộ hoặc mật tùy khả năng liên kết | Trả về cho đúng đối tác được phân công |
| `deliveryAddress` | Giao kiện đúng nơi | Mật / dữ liệu cá nhân | Chỉ trả cho đối tác chịu trách nhiệm giao; giới hạn thời gian |
| `relayPhone` | Liên hệ người nhận | Mật / dữ liệu liên hệ | Ưu tiên số chuyển tiếp có giới hạn hiệu lực nếu hệ thống hỗ trợ |
| `deliveryWindow` | Sắp xếp tuyến giao | Nội bộ hoặc mật khi liên kết người nhận | Chỉ trả khoảng thời gian cần cho điều phối |
| `customerPurchaseHistory` | Không cần cho việc giao kiện | Mật | **Không đưa vào API giao vận** |
| `paymentCardData` | Không cần cho việc giao kiện | Đặc biệt nhạy cảm | **Không đưa vào API giao vận** |
| `internalCost` | Không cần cho việc giao kiện | Bí mật kinh doanh | **Không đưa vào API giao vận** |
| Token của dịch vụ | Chỉ dùng để xác thực request | Bí mật xác thực | Gửi ở kênh thích hợp, không nằm trong response nghiệp vụ |

Việc **tối thiểu hóa dữ liệu** nên diễn ra từ thiết kế: chọn các trường thực sự cần, tách endpoint cho mục đích khác nhau và tránh trả toàn bộ đối tượng cơ sở dữ liệu rồi trông chờ phía gọi tự bỏ bớt.

### 4.2. Ví dụ request và response tối thiểu

Một endpoint giả định:

```http
GET /v1/shipments/SHP-5831/delivery-brief HTTP/1.1
Host: shipping-api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Phản hồi thành công **chỉ khi token đại diện đối tác được giao kiện**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "shipmentId": "SHP-5831",
  "deliveryAddress": {
    "line1": "12 Duong Minh Hoa",
    "district": "Quan 3",
    "city": "TP. Ho Chi Minh",
    "country": "VN"
  },
  "relayPhone": "+84-***-***-521",
  "deliveryWindow": {
    "from": "2026-11-28T02:00:00Z",
    "to": "2026-11-28T05:00:00Z"
  }
}
```

Các giá trị chỉ để minh họa; `relayPhone` trong ví dụ là dữ liệu dạng số chuyển tiếp đã được rút gọn để trình bày, không phải quy tắc định dạng cho một nhà cung cấp viễn thông. **Nếu bên giao hàng cần thực sự gọi điện**, hệ thống phải cung cấp số chuyển tiếp hoặc kênh liên lạc sử dụng được theo chính sách, thay vì chỉ trả số đã che không thể gọi.

`Cache-Control: no-store` là chỉ dẫn không lưu phản hồi trong cache tuân thủ HTTP; nó **không thay thế** cơ chế giới hạn lưu trữ trong ứng dụng đối tác. Phía đối tác vẫn cần tuân thủ hợp đồng về thời gian lưu và xóa dữ liệu.

### 4.3. Phân quyền phải gắn với đối tượng, không chỉ với loại endpoint

Giả sử ứng dụng Partner A có quyền `shipments:read-assigned`. Khi Partner A gọi một `shipmentId` thuộc Partner B, chỉ kiểm tra scope là chưa đủ: cả A và B đều có scope đọc kiện được phân công.

Điều kiện quyền cần là:

```text
được_đọc =
    token_hợp_lệ
    AND scope_chứa("shipments:read-assigned")
    AND kiện_hàng.đối_tác_được_giao == đối_tác_từ_danh_tính_đã_xác_thực
    AND kiện_hàng_còn_trong_giai_đoạn_được_phép_truy_cập
```

Đây là pseudocode, không phải cú pháp chính thức của ngôn ngữ phân quyền. Quan hệ “được giao” phải lấy từ nguồn tin cậy của dịch vụ, **không tin vào `partnerId` do client tự điền**. Nếu không kiểm tra quyền ở cấp tài nguyên, API có thể bị lỗi truy cập đối tượng trái phép (*Broken Object Level Authorization*, BOLA/IDOR).

Về mặt hợp đồng, cần quy định rõ khi bị từ chối thì trả `403 Forbidden` hay che giấu sự tồn tại của tài nguyên bằng `404 Not Found` theo chính sách. Cả hai cách có thể phù hợp trong những thiết kế khác nhau; điều quan trọng là dùng nhất quán, tránh làm lộ thông tin qua khác biệt phản hồi và kiểm thử trường hợp truy cập chéo đối tác.

## 5. Chọn biện pháp kiểm soát phù hợp với ranh giới tin cậy

Không có một lớp bảo vệ nào giải quyết mọi rủi ro. Có thể thiết kế phòng vệ nhiều lớp nhưng cần hiểu từng lớp bảo vệ điều gì.

| Biện pháp | Bảo vệ chính | Giới hạn cần nhớ |
| --- | --- | --- |
| HTTPS/TLS | Bảo vệ dữ liệu trên đường truyền khỏi bị đọc hoặc sửa trái phép theo khả năng TLS | Không quyết định người gọi có quyền đọc bản ghi nào |
| OAuth 2.0 access token hoặc credential phù hợp | Xác thực/ủy quyền cho ứng dụng theo cơ chế triển khai | Token có scope đúng vẫn có thể cần kiểm tra quyền trên từng tài nguyên |
| mTLS khi cần xác thực hai chiều giữa workload | Xác minh danh tính kết nối giữa các hệ thống được cấu hình | Không thay thế kiểm tra quyền của người dùng hoặc đơn hàng |
| Phân quyền theo tài nguyên, thuộc tính và ngữ cảnh | Giới hạn người gọi được thao tác lên dữ liệu cụ thể | Cần nguồn quan hệ và thuộc tính đáng tin cậy |
| Chỉ trả trường cần thiết | Giảm lượng thông tin bị lộ trong response | Không bảo vệ được những trường nhạy cảm vẫn phải trả |
| Mã hóa dữ liệu lưu trữ và quản lý khóa | Giảm rủi ro khi dữ liệu lưu trữ bị truy cập trái phép | Dịch vụ đã giải mã vẫn có thể xuất dữ liệu sai quyền |
| Giới hạn tần suất, quota, chống dò tài nguyên | Giảm lạm dụng và hỗ trợ tính sẵn sàng | Không đủ ngăn việc một request có quyền sai lấy dữ liệu |
| Log kiểm soát và audit | Phát hiện, điều tra truy cập hoặc sự cố | Log có thể trở thành nguồn rò rỉ nếu chứa token/dữ liệu nhạy cảm |

### 5.1. Kiểm soát danh tính và quyền

Với tích hợp giữa các dịch vụ, cần phân biệt **danh tính ứng dụng** và **danh tính người dùng cuối**. Token dạng client credentials thường chứng minh ứng dụng được cấp quyền; nếu một thao tác còn phụ thuộc quyền người dùng cuối, phải có thiết kế bổ sung để xác thực và truyền ngữ cảnh người dùng một cách đáng tin cậy. Không lấy trường `userId` trong JSON làm bằng chứng người dùng đó đã xác thực.

Nếu dùng OAuth 2.0, phải kiểm tra chữ ký hoặc theo cơ chế xác thực token phù hợp, nhà phát hành, người nhận dự kiến (audience), thời hạn và scope/claim liên quan. Chi tiết phụ thuộc loại token và kiến trúc, không thể áp dụng cùng một phép kiểm tra cho mọi kiểu credential.

**Nguyên tắc quyền tối thiểu:** token chỉ cần quyền đọc kiện được phân công thì không nên có quyền cập nhật giao hàng, xem thanh toán hay đọc toàn bộ đơn. Quyền truy cập cũng nên được thu hồi khi đối tác chấm dứt hợp tác, kết thúc phân công hoặc xảy ra sự cố.

### 5.2. Kiểm soát nội dung và luồng dữ liệu

- **Đầu vào:** xác thực schema, giới hạn độ dài/kích thước, kiểm tra quyền, từ chối trường không được chấp nhận theo chính sách và không tin giá trị trạng thái do phía gọi tự khai báo.
- **Đầu ra:** lựa chọn trường dựa trên mục đích và quyền; tránh trả thêm thông tin nội bộ trong lỗi, header hoặc log.
- **Khi truyền:** dùng TLS phù hợp; với webhook nhận từ đối tác, cân nhắc xác minh chữ ký, timestamp, định danh sự kiện và chống phát lại theo hợp đồng.
- **Khi lưu:** xác định thời hạn lưu, điều kiện xóa/thu hồi, bảo vệ bản sao và bản sao lưu; tránh ghi body có thông tin cá nhân vào log ứng dụng theo mặc định.
- **Khi thay đổi:** xem xét lại phân loại và phân quyền mỗi lần thêm trường, endpoint, đối tác hoặc trường hợp sử dụng.

Ký số webhook **không có nghĩa nội dung sự kiện luôn đúng nghiệp vụ**; chữ ký chỉ hỗ trợ kiểm tra nguồn gửi và tính toàn vẹn theo cơ chế ký. Server vẫn phải xác nhận sự kiện thuộc đối tượng hợp lệ và trạng thái chuyển đổi được phép.

## 6. Ranh giới dữ liệu còn liên quan tới hành vi và độ tin cậy nghiệp vụ

Mức độ tin cậy không chỉ ảnh hưởng ai được **đọc** dữ liệu mà còn ảnh hưởng ai được **thay đổi** sự thật nghiệp vụ.

Giả sử đối tác gọi:

```http
POST /v1/shipments/SHP-5831/events HTTP/1.1
Host: shipping-api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: event-partner-a-927

{
  "eventId": "EVT-927",
  "type": "DELIVERED",
  "occurredAt": "2026-11-28T03:15:00Z"
}
```

Một token hợp lệ chứng minh danh tính ứng dụng theo cơ chế xác thực, nhưng chưa đủ để khẳng định kiện hàng đã được giao. Hợp đồng cần nêu:

1. Partner A chỉ được gửi sự kiện cho kiện đang được phân công; Partner B bị từ chối.
2. `type` chỉ được nhận những giá trị đã định nghĩa; `occurredAt` phải theo quy tắc thời gian và mức độ trễ được công bố.
3. Sự kiện mới phải phù hợp trạng thái hiện có; chẳng hạn không tự động quay từ `DELIVERED` về `IN_TRANSIT` nếu không có nghiệp vụ hoàn tác.
4. Khi yêu cầu lặp lại do mất phản hồi, cách chống trùng phải được quy định: phạm vi, thời hạn hiệu lực và hành vi khi dùng lại khóa cho payload khác.
5. Khi phát hiện sai lệch giữa sự kiện đối tác và dữ liệu nội bộ, cần quy trình đối chiếu hoặc tranh chấp; không mặc định mọi dữ liệu từ hệ thống “đã tin cậy” đều đúng.

Với các hệ thống tích hợp nhiều bên, việc đặt **nguồn dữ liệu có thẩm quyền** cho từng sự thật nghiệp vụ là quan trọng. Ví dụ, đơn hàng do hệ thống bán hàng sở hữu, còn một sự kiện quét tại điểm giao được đối tác vận chuyển cung cấp. API cần nêu hệ thống nào được phép tạo, xác nhận hoặc sửa từng thông tin, và bên còn lại sử dụng thông tin ấy với mức bảo đảm nào.

### 6.1. Cân bằng bảo mật, độ tin cậy và hiệu năng

Mỗi biện pháp kiểm soát có chi phí và tác động tới thời gian đáp ứng. Kiểm tra quyền theo tài nguyên có thể cần thêm truy vấn; mã hóa, kiểm soát chữ ký và ghi nhận audit cũng có chi phí. Nhưng bỏ qua kiểm tra quyền để giảm độ trễ là đánh đổi sai nếu API chia sẻ dữ liệu nhạy cảm.

Có thể tối ưu bằng cache **kết quả phân quyền với thời hạn và điều kiện thu hồi phù hợp**, thiết kế chỉ mục dữ liệu, giảm số trường trả về và giới hạn fan-out tới dịch vụ phụ thuộc. Phải tính tới nguy cơ cache trả dữ liệu cho nhầm đối tác, cache không được cập nhật khi kiện chuyển đơn vị giao hoặc token bị thu hồi. Với thông tin cá nhân, chính sách cache cần tương thích với yêu cầu bảo vệ và thời gian lưu dữ liệu.

Khi đối tác gửi nhiều request hoặc hệ thống tạm lỗi, cần giới hạn tần suất, timeout và retry có kiểm soát; chỉ thử lại thao tác ghi khi tính idempotent hoặc cơ chế đối chiếu được xác định. Đó là phần hợp đồng hành vi và vận hành liên quan trực tiếp tới độ tin cậy của dữ liệu.

## 7. Mẫu phân tích yêu cầu bảo mật cho một API tích hợp

Trước khi chốt contract, hãy điền một phiếu khảo sát ngắn. Ví dụ đối với API đọc thông tin giao hàng:

| Câu hỏi | Câu trả lời mẫu |
| --- | --- |
| Mục tiêu nghiệp vụ | Đối tác giao kiện đến đúng người nhận |
| Ai là bên cung cấp? | Shipment Service của sàn bán hàng |
| Ai là bên tiêu thụ? | Ứng dụng backend của đối tác vận chuyển được phê duyệt |
| Chủ thể xác thực | Ứng dụng của đối tác qua cơ chế access token |
| Tài nguyên được phép | Các kiện còn được phân công cho đối tác đó |
| Trường cần chia sẻ | Mã kiện, địa chỉ giao, kênh liên hệ cần thiết, cửa sổ giao |
| Trường phải loại trừ | Dữ liệu thẻ thanh toán, lịch sử mua hàng, giá vốn, bí mật hệ thống |
| Điều kiện từ chối | Token sai/hết hạn; không đủ quyền; kiện thuộc đối tác khác; phân công đã hết hiệu lực |
| Giới hạn dùng dữ liệu | Chỉ phục vụ giao hàng; thời gian giữ và xóa theo thỏa thuận đã xác nhận |
| Theo dõi và điều tra | Nhật ký tối thiểu về danh tính đối tác, thao tác, tài nguyên, kết quả, thời điểm và request ID |
| Thay đổi hợp đồng | Review lại mức nhạy cảm khi thêm trường hoặc mở rộng nhóm đối tác |

Phiếu này giúp nhóm xác định yêu cầu nhưng chưa thay thế tài liệu chi tiết về chính sách lưu trữ, quyền dữ liệu hay các nghĩa vụ pháp lý có thể áp dụng.

### 7.1. Viết tiêu chí chấp nhận kiểm chứng được

Yêu cầu mơ hồ: “API cần bảo mật và chỉ cho đối tác xem dữ liệu cần thiết.”

Có thể chuyển thành các tiêu chí cụ thể:

1. **Đúng danh tính:** request không có credential hợp lệ bị từ chối theo hợp đồng xác thực.
2. **Đúng quyền trên tài nguyên:** Partner A đọc được kiện đang phân công cho A, nhưng không đọc được kiện thuộc B dù biết chính xác `shipmentId`.
3. **Đúng phạm vi trường:** response thành công không có `paymentCardData`, `internalCost` hoặc `customerPurchaseHistory`.
4. **Không rò rỉ qua lỗi:** lỗi không chứa token, dữ liệu cá nhân hoặc chi tiết hệ thống; thông tin về kiện không được phép được che theo chính sách đã chọn.
5. **Đúng thời điểm:** sau khi quyền phân công được thu hồi, request mới không còn được phép đọc kiện theo giới hạn hiệu lực đã xác định.
6. **Đúng chính sách quan sát:** log đủ để điều tra truy cập chéo đối tác nhưng không ghi nguyên access token và payload chứa thông tin nhạy cảm.
7. **Đúng giới hạn vận hành:** khi vượt rate limit, phản hồi phù hợp và không tiết lộ dữ liệu của khách hàng khác.

Cần thử cả trường hợp thành công và các trường hợp từ chối. Chỉ kiểm thử “có token thì trả 200” sẽ bỏ sót lỗi quyền theo từng kiện.

### 7.2. Ma trận kiểm thử tối thiểu

| Tình huống | Kỳ vọng |
| --- | --- |
| A gọi kiện đang giao cho A với quyền đọc phù hợp | `200`, đúng trường được công bố |
| Không gửi hoặc gửi credential không hợp lệ | `401` theo cơ chế xác thực của API |
| A gọi kiện thuộc B | `403` hoặc `404` theo chính sách che giấu đã công bố; không lộ nội dung kiện |
| A có token đọc nhưng gọi thao tác cập nhật yêu cầu quyền ghi | Bị từ chối; không đổi trạng thái |
| A gọi kiện vừa bị thu hồi phân công | Bị từ chối theo chính sách hiệu lực quyền |
| Payload gửi sự kiện có trạng thái không hỗ trợ | Lỗi đầu vào/kiểm tra ngữ nghĩa phù hợp; không cập nhật dữ liệu |
| Đối tác gọi vượt rate limit | `429` theo chính sách, không lẫn dữ liệu giữa request |
| Log khi gặp lỗi từ chối | Có mã truy vết/metadata cần thiết, không có credential thô |

Trong bài, mã `401`, `403`, `404` và `429` là những quy ước HTTP phổ biến. **Mã lỗi chi tiết và chính sách phản hồi cuối cùng phải được thống nhất trong hợp đồng API cụ thể**, bao gồm các trường hợp cố ý không tiết lộ sự tồn tại của tài nguyên.

## 8. Vai trò và quy trình rà soát khi có thay đổi

Để việc phân loại không chỉ nằm trong một bảng tài liệu, cần đưa nó vào vòng đời API:

- **Chủ sở hữu dữ liệu/nghiệp vụ** xác nhận mục đích chia sẻ, mức độ nhạy cảm, phạm vi đối tác và thời hạn sử dụng.
- **Bên cung cấp API** triển khai schema, lọc trường, phân quyền cấp tài nguyên, xác thực, audit và giới hạn vận hành; kiểm thử cả đường thành công lẫn đường từ chối.
- **Bên tiêu thụ API** chỉ sử dụng dữ liệu đúng mục đích, bảo quản credential, thực hiện nghĩa vụ lưu/xóa, giám sát lạm dụng và thông báo sự cố theo thỏa thuận.
- **Bộ phận bảo mật, quyền riêng tư hoặc pháp lý** tham gia khi dữ liệu/luồng trao đổi cần đánh giá chuyên biệt theo chính sách hoặc quy định áp dụng.

Các vai trò có thể do cùng một nhóm hoặc nhiều nhóm thực hiện; điều cần thiết là có người có thẩm quyền quyết định, người triển khai và kênh phối hợp.

Mỗi khi thêm trường như `recipientBirthDate`, mở API cho đối tác mới, cho phép xuất hàng loạt hoặc thay đổi thời hạn lưu dữ liệu, hãy xem xét lại **nhu cầu**, **phân loại**, **quan hệ tin cậy**, **quyền**, **mức ảnh hưởng** và **kiểm thử**. Trường tùy chọn mới có thể tương thích với schema cũ nhưng vẫn tạo rủi ro dữ liệu hoàn toàn mới.

## 9. Các nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng hơn |
| --- | --- |
| “API có HTTPS thì dữ liệu đã an toàn.” | TLS bảo vệ đường truyền; vẫn cần xác thực, phân quyền, tối thiểu hóa dữ liệu và bảo vệ nơi lưu. |
| “Đối tác đã ký hợp đồng nên được xem toàn bộ đơn.” | Quyền phải gắn với mục đích, thao tác và tài nguyên cụ thể. |
| “Dịch vụ nội bộ thì không cần phân quyền.” | Dịch vụ nội bộ cũng là một ranh giới tin cậy, có thể lỗi hoặc bị chiếm quyền. |
| “Biết mã kiện hàng nghĩa là có quyền đọc kiện.” | Mã định danh là dữ liệu đầu vào, không phải bằng chứng phân quyền. |
| “Ẩn vài ký tự là đã vô danh hóa.” | Thông tin vẫn có thể được liên kết với cá nhân hoặc bị lộ qua luồng khác. |
| “Bản ghi hợp lệ theo schema tức là dữ liệu đáng tin.” | Schema không xác minh được quyền, nguồn sự thật hoặc hành vi nghiệp vụ. |
| “Thêm trường mới chỉ là thay đổi response.” | Trường mới có thể tăng độ nhạy cảm, nghĩa vụ lưu trữ và rủi ro chia sẻ. |
| “Log càng chi tiết càng an toàn.” | Log chứa token hoặc dữ liệu cá nhân có thể tạo một nguồn rò rỉ khác. |

## 10. Bài tập tình huống

Một ứng dụng chăm sóc khách hàng bên ngoài đề nghị tích hợp API tìm kiếm đơn theo **số điện thoại**. Họ muốn API trả mọi đơn khớp số điện thoại, gồm địa chỉ, giá trị thanh toán, lịch sử trao đổi và trạng thái giao hàng.

Hãy phân tích theo bốn bước:

1. **Mục đích và dữ liệu:** cần xác minh đơn nào và hỗ trợ tác vụ nào? Có thực sự cần mọi đơn, địa chỉ đầy đủ hay lịch sử thanh toán không?
2. **Ranh giới tin cậy:** ứng dụng bên ngoài đại diện cho ai? Nhân viên chăm sóc khách hàng, người mua hay một dịch vụ đối tác? Làm sao chứng minh quan hệ với từng đơn?
3. **Hợp đồng và kiểm soát:** nên thiết kế tìm kiếm theo ngữ cảnh đã xác thực, giới hạn kết quả, lọc trường theo quyền, tránh dò số điện thoại, quy định lỗi và log thế nào?
4. **Kiểm thử:** nếu nhân viên chỉ có quyền hỗ trợ khu vực A truy vấn đơn thuộc khu vực B thì hệ thống có từ chối không? Nếu token bị thu hồi thì request mới còn được truy cập không?

Một phương án có thể là cho phép truy vấn những đơn nằm trong **phạm vi được phân công** của phiên làm việc đã xác thực, trả trước thông tin tối thiểu để xác định đơn, sau đó chỉ cấp thêm dữ liệu khi nghiệp vụ và quyền chứng minh là cần thiết. Cách triển khai cụ thể phụ thuộc quy trình CSKH, chính sách dữ liệu và yêu cầu của tổ chức; không nên cho rằng biết số điện thoại là đủ để chứng minh quyền truy cập.

Khi thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, phân loại dữ liệu giúp xác định **được phép chia sẻ điều gì**, còn phân tích mức độ tin cậy giúp xác định **ai được làm gì trong hoàn cảnh nào**. Hai kết quả này cần được phản ánh vào request/response, quyền truy cập cấp tài nguyên, mã lỗi, chính sách lưu trữ, giới hạn vận hành và kiểm thử. Một API phù hợp nhu cầu tích hợp phải hữu ích cho bên gọi đồng thời giữ đúng ranh giới dữ liệu mà các bên đã thống nhất.
