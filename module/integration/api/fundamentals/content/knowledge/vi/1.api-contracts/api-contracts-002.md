# Vai trò của bên cung cấp, bên tiêu thụ và chủ sở hữu API

## 1. API là hợp đồng giữa những ai?

Trong một hệ thống bán hàng, ứng dụng web cần hỏi dịch vụ kho xem sản phẩm có thể bán hay không. Nhóm phát triển dịch vụ kho tạo endpoint, nhóm phát triển ứng dụng web gọi endpoint, còn một đầu mối chịu trách nhiệm quyết định API này phục vụ nhu cầu nào, được hỗ trợ đến bao giờ và thay đổi thế nào. Ba vai trò đó lần lượt là **bên cung cấp API**, **bên tiêu thụ API** và **chủ sở hữu API**.

Thiết kế API cho tích hợp là thiết kế **một hợp đồng giao tiếp có người chịu trách nhiệm ở cả hai phía**. Một đặc tả request/response dù chính xác vẫn khó vận hành lâu dài nếu không rõ ai phê duyệt thay đổi, ai thông báo ngừng hỗ trợ, ai sửa lỗi, ai cập nhật ứng dụng phụ thuộc và ai quyết định ưu tiên khi nhu cầu hai bên xung đột.

Trong bài này, các vai trò được hiểu theo **trách nhiệm thực hiện**, không nhất thiết là chức danh hay ba nhóm tách biệt. Một kỹ sư có thể vừa làm API của mình vừa sử dụng API của nhóm khác; một đội nhỏ có thể đồng thời là bên cung cấp và chủ sở hữu API. Ngay cả khi một người đảm nhiệm nhiều vai trò, các quyết định và nghĩa vụ vẫn cần được phân định rõ.

| Vai trò | Câu hỏi cốt lõi | Kết quả phải bảo đảm |
| --- | --- | --- |
| **Bên cung cấp** (*API provider*) | “Làm sao thực hiện và vận hành khả năng đã công bố?” | API thực thi đúng hợp đồng, bảo mật, có thể theo dõi và xử lý lỗi. |
| **Bên tiêu thụ** (*API consumer*) | “Làm sao dùng API đúng để đạt mục tiêu của ứng dụng?” | Gửi yêu cầu hợp lệ, sử dụng dữ liệu đúng ngữ nghĩa và chịu được những trạng thái đã công bố. |
| **Chủ sở hữu** (*API owner*) | “Vì sao API tồn tại, phục vụ ai, thay đổi và được duy trì thế nào?” | Có mục tiêu, người chịu trách nhiệm, chính sách vòng đời và quyết định về tương thích. |

**Phân biệt quan trọng:** bên cung cấp thường chịu trách nhiệm kỹ thuật cho dịch vụ đang chạy; chủ sở hữu chịu trách nhiệm cuối cùng về hướng phát triển và vòng đời hợp đồng. Trong nhiều tổ chức, cả hai cùng một đội, nhưng **cùng một đội không có nghĩa là cùng một loại trách nhiệm**.

## 2. Bên cung cấp API: công bố và thực hiện cam kết

Bên cung cấp là đội hoặc hệ thống **triển khai, công bố và vận hành** khả năng mà hệ thống khác gọi tới. Với API truy vấn kho, bên cung cấp có thể là đội Inventory Service. Họ biết cách tính tồn kho thực tế, xử lý xác thực và vận hành máy chủ; bên gọi không cần biết cơ sở dữ liệu hoặc thuật toán nội bộ.

### 2.1. Trước khi công bố API

Bên cung cấp phối hợp với chủ sở hữu và các bên tiêu thụ để:

1. Làm rõ hành vi nghiệp vụ: “còn hàng” tính theo tồn vật lý hay tồn sau khi trừ số lượng đã đặt giữ?
2. Thiết kế giao diện: tài nguyên, HTTP method, đường dẫn, tham số, schema và cách biểu diễn ngày giờ, tiền tệ, đơn vị đo.
3. Nêu điều kiện thành công và thất bại: mã HTTP, mã lỗi ổn định, điều kiện xác thực và phân quyền.
4. Đánh giá giới hạn kỹ thuật: số lượng yêu cầu, kích thước dữ liệu, độ trễ, phân trang, độ tươi dữ liệu, khả năng retry.
5. Tạo tài liệu, ví dụ request/response và các kiểm thử chứng minh phần triển khai làm đúng điều đã công bố.

Nếu sử dụng OpenAPI, bên cung cấp thường duy trì các mô tả endpoint, schema và phản hồi. Các quy tắc nghiệp vụ không biểu diễn đủ bằng schema cần được giải thích bằng văn bản và ví dụ. **Tệp OpenAPI là một phần biểu đạt hợp đồng, không thay thế mọi trao đổi giữa các bên**.

### 2.2. Khi API hoạt động

Bên cung cấp thường đảm nhiệm vận hành: đo tỷ lệ lỗi và độ trễ, theo dõi khả năng sẵn sàng, cấu hình xác thực, ngăn lộ dữ liệu, điều tra sự cố và khôi phục dịch vụ. Khi hợp đồng có cam kết về độ tươi dữ liệu hay giới hạn hiệu năng, phần triển khai và giám sát phải giúp xác minh được cam kết ấy.

Khi xảy ra lỗi, bên cung cấp cần cung cấp **tín hiệu hữu ích cho bên gọi**: mã trạng thái phù hợp, mã lỗi có cấu trúc, `requestId` hoặc correlation ID; thông báo không nên tiết lộ bí mật, thông tin cá nhân hay chi tiết hạ tầng. Với lỗi có thể thử lại, API có thể công bố cách retry và header `Retry-After` khi phù hợp.

Quyền của bên cung cấp cũng có giới hạn: không nên tự ý thay đổi ý nghĩa trường, loại bỏ endpoint hoặc siết yêu cầu đầu vào làm hỏng client đang tuân thủ hợp đồng mà không có quyết định quản lý vòng đời phù hợp.

## 3. Bên tiêu thụ API: tích hợp đúng và xử lý điều kiện thực tế

Bên tiêu thụ là ứng dụng, dịch vụ, đối tác hoặc nhóm viết chương trình **gọi API để phục vụ nhu cầu của mình**. Ví dụ, ứng dụng thanh toán có thể tiêu thụ API đơn hàng; một dịch vụ xuất báo cáo có thể tiêu thụ API thanh toán. Một dịch vụ vừa cung cấp API cho hệ thống khác vừa tiêu thụ API của hệ thống thứ ba là điều bình thường.

### 3.1. Trước khi tích hợp

Bên tiêu thụ cần đọc và xác nhận những phần mình thực sự phụ thuộc:

- **Dữ liệu:** trường nào bắt buộc, trường nào tùy chọn, dữ liệu có thể thiếu hoặc `null` không, đơn vị đo và ý nghĩa nghiệp vụ là gì?
- **Luồng xử lý:** thao tác nào được phép gọi lặp, thao tác nào có tác dụng phụ, thành công và lỗi phải hiển thị cho người dùng như thế nào?
- **Quyền truy cập:** token lấy ở đâu, quyền tối thiểu cần có là gì, bí mật được lưu và làm mới thế nào?
- **Giới hạn:** timeout, rate limit, phân trang, kích thước phản hồi, độ tươi dữ liệu và thời gian đồng bộ có đáp ứng nhu cầu không?
- **Phiên bản:** hiện dùng phiên bản nào, khi thay đổi thì theo dõi thông báo ở đâu và ai chịu trách nhiệm nâng cấp?

Bên tiêu thụ phải kiểm tra **tính phù hợp với nhu cầu**. Ví dụ, dữ liệu tồn kho cập nhật mỗi 30 giây có thể đủ để hiển thị trang sản phẩm, nhưng có thể không đủ để chốt đơn. Khi ấy cần thỏa thuận một API giữ hàng hoặc xác nhận đơn với ràng buộc mạnh hơn, thay vì suy diễn API đọc tồn kho có thể bảo đảm không bán vượt số lượng.

### 3.2. Khi gọi API

Bên tiêu thụ có trách nhiệm gửi yêu cầu hợp lệ, bảo quản thông tin xác thực, tránh gửi dữ liệu không cần thiết và tuân thủ giới hạn đã công bố. Mã lỗi cần được xử lý như một phần bình thường của tích hợp.

Ví dụ, bên gọi không nên coi `200` với `availableQuantity: 0` là “lỗi máy chủ”; cũng không nên thử lại vô hạn khi nhận `401`, `403` hoặc `400` mà không thay đổi yêu cầu. Với `429` hoặc `503`, có thể retry nếu hợp đồng và ngữ nghĩa thao tác cho phép, sử dụng giới hạn số lần thử và backoff để không tăng tải khi dịch vụ suy yếu.

Đặc biệt, nếu gửi `POST` tạo đơn nhưng kết nối bị ngắt trước khi nhận phản hồi, bên gọi **không thể suy ra đơn đã tạo hay chưa**. Tự động gửi lại có thể tạo đơn trùng. Để hỗ trợ thử lại an toàn, cả hai bên có thể thỏa thuận **idempotency key**: bên gọi gửi một khóa ổn định cho cùng thao tác, bên cung cấp lưu và xử lý yêu cầu lặp theo hợp đồng đã công bố. Phạm vi, thời hạn giữ khóa và cách xử lý payload khác nhau dùng cùng khóa đều phải được xác định rõ.

### 3.3. Khi API thay đổi

Bên tiêu thụ cần biết mình đang dùng những endpoint và trường nào; kiểm thử tích hợp với các thay đổi đã được thông báo; nâng cấp trước hạn dừng hỗ trợ. Khi phát hiện hành vi khác hợp đồng, bên tiêu thụ cần cung cấp ví dụ tái hiện, thời điểm, mã lỗi và `requestId` (nếu có), đồng thời bảo vệ bí mật và dữ liệu cá nhân trong báo cáo sự cố.

Bên tiêu thụ có thể đề xuất hợp đồng mới, nhưng không mặc nhiên quyết định mọi thay đổi theo nhu cầu của mình khi API còn phục vụ các khách hàng khác.

## 4. Chủ sở hữu API: chịu trách nhiệm về sản phẩm và vòng đời hợp đồng

Chủ sở hữu API là **đầu mối có trách nhiệm giải trình** về việc API có mục đích rõ ràng, phục vụ đúng đối tượng và phát triển theo một quy trình thống nhất. Đây có thể là product owner, trưởng nhóm nghiệp vụ, trưởng đội nền tảng hoặc nhóm quản trị API, tùy tổ chức. Điều quan trọng là quyền quyết định và kênh liên hệ được công bố.

### 4.1. Những quyết định chủ sở hữu cần dẫn dắt

- **Phạm vi và giá trị:** API cung cấp nghiệp vụ nào, ai là người dùng chính, những yêu cầu nào nằm ngoài phạm vi?
- **Ưu tiên:** khi nhiều bên muốn bổ sung trường, tăng giới hạn hoặc đổi hành vi, quyết định nào mang lại giá trị và chấp nhận được về chi phí/rủi ro?
- **Hợp đồng và phiên bản:** thay đổi nào cần phiên bản mới, cần duy trì phiên bản cũ bao lâu, ai thông báo và theo dõi việc chuyển đổi?
- **Chính sách truy cập:** nhóm đối tượng nào được phép đăng ký sử dụng; quyền, phân loại dữ liệu và quy định bảo mật nào cần được phê duyệt với đội chuyên trách?
- **Chất lượng dịch vụ:** yêu cầu về tính sẵn sàng, độ trễ, dữ liệu, hỗ trợ và các thước đo phù hợp; ai chịu trách nhiệm đáp ứng hoặc đàm phán các mức cam kết?
- **Chủ quyền và bàn giao:** nếu đội triển khai đổi người hoặc API chuyển sang nền tảng khác, ai bảo đảm còn đầu mối bảo trì và hỗ trợ bên tiêu thụ?

**Chủ sở hữu không nhất thiết tự viết code hoặc trực tiếp trực ca sự cố.** Họ cần bảo đảm có đội phụ trách những việc đó, có cơ chế xử lý ưu tiên và đưa ra quyết định khi lợi ích các bên xung đột. Cơ chế phê duyệt phải phù hợp tổ chức; không nên mặc định chủ sở hữu có quyền đơn phương bỏ qua các yêu cầu an toàn, pháp lý hoặc vận hành đã được xác lập.

### 4.2. Phân biệt chủ sở hữu API và chủ sở hữu hệ thống

Đội vận hành hệ thống kho có thể sở hữu hạ tầng và cơ sở dữ liệu, nhưng một API chung cho nhiều kênh bán hàng cần có người chịu trách nhiệm **cam kết công khai với các bên gọi**. Hai loại ownership có thể trùng nhau, song một việc thay đổi bảng dữ liệu nội bộ và một việc đổi ý nghĩa `availableQuantity` là hai quyết định có phạm vi ảnh hưởng khác nhau.

Đối với API của bên thứ ba, tổ chức sử dụng API không trở thành chủ sở hữu của API bên ngoài. Tổ chức vẫn nên xác định **chủ sở hữu tích hợp nội bộ**: người theo dõi hợp đồng, chi phí, khóa truy cập, phụ thuộc và kế hoạch khi nhà cung cấp ngừng hỗ trợ phiên bản.

## 5. Cùng một yêu cầu, ba góc nhìn khác nhau

Giả sử một sàn thương mại điện tử cần hiển thị tồn kho theo từng kho. Đội Inventory xây API, đội Checkout tiêu thụ API; một owner của năng lực tồn kho chịu trách nhiệm chính sách dữ liệu và vòng đời.

```mermaid
flowchart LR
    O["Chủ sở hữu API<br/>mục tiêu, hợp đồng, vòng đời"]
    P["Bên cung cấp<br/>Inventory Service"]
    C["Bên tiêu thụ<br/>Checkout Service"]
    O -. "định hướng và phê duyệt thay đổi" .-> P
    C -. "nhu cầu và phản hồi" .-> O
    C -->|"GET /v1/inventory/{sku}"| P
    P -->|"HTTP + JSON + mã lỗi"| C
    C -. "báo lỗi, đề xuất thay đổi" .-> P
```

Một yêu cầu minh họa:

```http
GET /v1/inventory/SKU-1024?warehouseId=HCM-01 HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Phản hồi minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-1024",
  "warehouseId": "HCM-01",
  "availableQuantity": 18,
  "asOf": "2026-11-27T09:30:00Z"
}
```

Thay vì chỉ hỏi “API có trả về JSON không?”, cả ba vai trò cần thống nhất thêm các câu hỏi:

| Vấn đề | Bên cung cấp cần làm | Bên tiêu thụ cần làm | Chủ sở hữu cần quyết định/điều phối |
| --- | --- | --- | --- |
| Ý nghĩa `availableQuantity` | Tính đúng theo định nghĩa, kiểm thử trường hợp hàng đã giữ chỗ | Dùng đúng cho chức năng hiển thị hoặc đặt hàng | Chốt định nghĩa nghiệp vụ chung giữa các kênh |
| Độ tươi dữ liệu `asOf` | Công bố và đáp ứng độ trễ làm mới đã thống nhất | Kiểm tra độ mới trước khi áp dụng cho nghiệp vụ nhạy cảm | Chọn mức độ tươi phù hợp giá trị và chi phí |
| `404` hoặc `503` | Trả mã và nội dung lỗi theo hợp đồng | Phân biệt dữ liệu không tồn tại với dịch vụ tạm lỗi | Thống nhất cách thông báo sự cố tới các bên liên quan |
| Quyền đọc theo kho | Kiểm tra quyền phía máy chủ | Chỉ dùng token có phạm vi cần thiết | Phê duyệt nguyên tắc cấp quyền và dữ liệu chia sẻ |
| Thêm thông tin mới | Đánh giá kỹ thuật, cập nhật schema và kiểm thử | Xác nhận nhu cầu và thử tích hợp | Ưu tiên và điều phối lịch phát hành |

Một bản hợp đồng có thể được biểu đạt qua tài liệu và OpenAPI, nhưng việc **ai chịu trách nhiệm giữ hợp đồng luôn đúng và còn được hỗ trợ** cần đi kèm với tài liệu kỹ thuật.

## 6. Ai làm gì trong vòng đời API?

Bảng dưới là **phân công tham khảo**, không phải một chuẩn tổ chức bắt buộc. “Dẫn dắt” là vai trò chủ trì công việc; những bên khác vẫn phải tham gia hoặc phê duyệt trong phạm vi trách nhiệm của mình.

| Giai đoạn | Bên cung cấp | Bên tiêu thụ | Chủ sở hữu |
| --- | --- | --- | --- |
| Khảo sát nhu cầu | Đánh giá tính khả thi, chi phí kỹ thuật | Mô tả luồng nghiệp vụ, dữ liệu và giới hạn cần thiết | **Dẫn dắt** xác định mục tiêu, phạm vi và mức ưu tiên |
| Thiết kế hợp đồng | **Dẫn dắt** thiết kế endpoint, schema, lỗi, đặc tính kỹ thuật | Rà soát khả năng dùng được, trường hợp biên | Chốt ngữ nghĩa nghiệp vụ và nguyên tắc tương thích |
| Xây dựng và thử nghiệm | **Dẫn dắt** triển khai, kiểm thử và tài liệu | Tích hợp thử, kiểm tra kỳ vọng của mình | Quyết định tiêu chí đủ điều kiện công bố |
| Phát hành | Triển khai, quan sát và sẵn sàng xử lý lỗi | Cấu hình và phát hành phía client | Phối hợp kế hoạch và thông báo tới bên sử dụng |
| Vận hành | **Dẫn dắt** giám sát, khắc phục sự cố kỹ thuật | Theo dõi lỗi ảnh hưởng ứng dụng, xử lý suy giảm | Quản lý ưu tiên sự cố và thông tin ảnh hưởng nghiệp vụ |
| Thay đổi hoặc ngừng phiên bản | Xây dựng phiên bản mới, duy trì và rút phiên bản cũ | Kiểm thử, nâng cấp và xác nhận di trú | **Dẫn dắt** chính sách phiên bản, lịch chuyển đổi và thông báo |

### 6.1. Điểm kiểm soát trước khi công bố

Trước khi một API phục vụ hệ thống khác, nhóm liên quan nên có ít nhất:

1. **Đầu mối rõ ràng:** tên API, người/chức năng chủ sở hữu, kênh hỗ trợ, đội cung cấp và các bên gọi chính.
2. **Hợp đồng có thể kiểm chứng:** mô tả đầu vào/đầu ra, ý nghĩa dữ liệu, lỗi, xác thực, phân quyền, giới hạn và ví dụ.
3. **Kiểm thử đủ cho tích hợp:** kiểm tra request/response, hành vi nghiệp vụ quan trọng, trường hợp biên và quyền truy cập.
4. **Phương án vận hành:** theo dõi lỗi/độ trễ, quy trình xử lý sự cố và trách nhiệm liên hệ khi API gây gián đoạn.
5. **Quy tắc phát triển:** cách đề xuất thay đổi, đánh giá tương thích, thông báo phiên bản và quản lý thời hạn hỗ trợ.

Đây là các câu hỏi giúp nhóm làm việc hiệu quả; quy trình cụ thể có thể nhẹ hoặc chặt tùy API nội bộ, API công khai, mức độ nhạy cảm của dữ liệu và hậu quả khi tích hợp sai.

## 7. Khi có yêu cầu thay đổi hoặc sự cố, trách nhiệm dịch chuyển ra sao?

### Tình huống A: muốn bổ sung trường thông tin

Checkout đề xuất thêm `reservedQuantity` vào phản hồi tồn kho. Bên tiêu thụ nêu mục đích và cách dùng; bên cung cấp đánh giá có tính chính xác được trường mới hay không, tác động hiệu năng và khả năng công bố schema; chủ sở hữu xem nhu cầu này có đúng phạm vi API và có làm lộ thông tin không phù hợp hay không.

Nếu trường mới **tùy chọn**, được thêm theo quy tắc mở rộng đã công bố và client chấp nhận trường lạ, thay đổi thường tương thích ngược. Nhưng nếu client kiểm tra JSON theo tập trường cố định hoặc cách tính trường cũ bị đổi, vẫn có rủi ro. Bên cung cấp cần kiểm thử thực tế; chủ sở hữu điều phối thông báo; bên tiêu thụ thử phiên bản mới ở môi trường tích hợp.

### Tình huống B: đổi nghĩa trường hiện có

Đội kho muốn `availableQuantity` chuyển từ **số sản phẩm** sang **số thùng hàng**, trong khi tên trường và kiểu `integer` giữ nguyên. Đây là **thay đổi phá vỡ hợp đồng về ngữ nghĩa**: Checkout có thể bán sai số lượng dù request và response vẫn đúng schema.

Bên cung cấp phải cảnh báo tác động; bên tiêu thụ cung cấp những luồng đang phụ thuộc vào đơn vị cũ; chủ sở hữu quyết định một phương án như thêm trường mới có tên/đơn vị rõ ràng hoặc công bố phiên bản mới, đồng thời xác định thời gian chuyển đổi. Không nên để một thay đổi triển khai nội bộ âm thầm biến thành thay đổi nghiệp vụ bên ngoài.

### Tình huống C: dịch vụ trả nhiều lỗi `503`

Giả sử Checkout có tỷ lệ lỗi truy vấn kho tăng cao:

- **Bên tiêu thụ**: ghi nhận yêu cầu bị ảnh hưởng, áp dụng timeout/retry có kiểm soát khi an toàn, hiển thị trạng thái phù hợp và cung cấp `requestId` để điều tra.
- **Bên cung cấp**: kiểm tra log và chỉ số, tìm nguyên nhân, giảm tải hoặc khôi phục dịch vụ, công bố tình trạng kỹ thuật và thời điểm cập nhật tiếp theo theo quy trình vận hành.
- **Chủ sở hữu**: xác định mức ảnh hưởng nghiệp vụ, phối hợp ưu tiên khắc phục và liên lạc đến các bên phụ thuộc, quyết định việc thay đổi hợp đồng nếu sự cố bộc lộ giới hạn thiết kế kéo dài.

Một lỗi triển khai thường được kỹ sư bên cung cấp xử lý trực tiếp; nhưng nếu không có chủ sở hữu và kênh trao đổi, các đội tiêu thụ khó biết tình trạng chung và quyết định phương án nghiệp vụ.

### Tình huống D: ngừng hỗ trợ `/v1`

Chủ sở hữu cần duy trì danh sách bên sử dụng hoặc ít nhất một kênh liên hệ; cùng bên cung cấp xác định hành vi của `/v2`, đánh giá thay đổi phá vỡ hợp đồng, lịch hỗ trợ song song và thông báo mốc ngừng `/v1`. Bên tiêu thụ có trách nhiệm thử tương thích, nâng cấp và xác nhận không còn sử dụng `/v1` trước thời hạn đã thống nhất.

Đánh số phiên bản mới không tự bảo đảm quá trình di trú an toàn. Cần tính đến các client ít được cập nhật, tác vụ chạy theo lịch và tích hợp của bên thứ ba; chủ sở hữu nên dựa vào dữ liệu sử dụng (nếu có) cùng phản hồi từ consumer trước khi rút phiên bản cũ.

## 8. Trách nhiệm phối hợp về bảo mật, độ tin cậy và hiệu năng

### Bảo mật: kiểm soát từ nhiều phía

**Bên cung cấp** thực thi xác thực và phân quyền phía máy chủ, kiểm tra đầu vào, giảm lộ dữ liệu và bảo vệ hệ thống. **Bên tiêu thụ** cất giữ token an toàn, cấp quyền tối thiểu, không ghi bí mật vào log và không chuyển dữ liệu sang nơi không được phép. **Chủ sở hữu** cùng các bộ phận có thẩm quyền xác định đối tượng được truy cập, mức độ nhạy cảm của dữ liệu, quy tắc cấp/thu hồi quyền và chính sách chia sẻ.

Nếu token bị lộ, phía tiêu thụ phải ngừng sử dụng và thay token; phía cung cấp có thể cần thu hồi credential, rà soát truy cập và hỗ trợ kiểm soát tác động; chủ sở hữu phối hợp thông báo và khắc phục theo mức độ ảnh hưởng. Không một vai trò nào tự mình giải quyết toàn bộ vấn đề bảo mật.

### Độ tin cậy: cam kết và hành vi của client phải tương thích

**Bên cung cấp** định nghĩa rõ thao tác có thể được gọi lặp, phản hồi khi giới hạn yêu cầu hoặc dịch vụ lỗi, và chỉ tiêu dịch vụ đã được thống nhất. **Bên tiêu thụ** thiết kế timeout, backoff, cơ chế ngắt mạch hoặc dự phòng nghiệp vụ khi phù hợp; không mặc định mọi `POST` có thể retry. **Chủ sở hữu** thống nhất nhu cầu cấp dịch vụ tương ứng với rủi ro nghiệp vụ và chi phí duy trì.

Ví dụ, màn hình gợi ý sản phẩm có thể tạm hiển thị dữ liệu cũ trong thời gian ngắn, trong khi một bước trừ tiền cần yêu cầu xác nhận kết quả rõ ràng và hạn chế tạo giao dịch trùng. Sự khác biệt về mức yêu cầu phải được đưa vào thiết kế API thay vì để mỗi bên tự đoán.

### Hiệu năng: hai phía cùng tạo nên tải

**Bên cung cấp** quản lý truy vấn, bộ nhớ đệm, phân trang, giới hạn tải và quan sát độ trễ. **Bên tiêu thụ** không gọi API thừa, áp dụng cache theo chỉ dẫn, phân trang đúng và kiểm soát số kết nối đồng thời. **Chủ sở hữu** cân nhắc mục tiêu trải nghiệm với chi phí, thỏa thuận ngưỡng hoặc SLA khi cần thiết. Mức “nhanh” hoặc “ổn định” chỉ đo được khi các bên thống nhất chỉ số, cách đo và phạm vi áp dụng.

## 9. Những hiểu lầm thường gây xung đột giữa các bên

| Hiểu lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| “Đội viết code sở hữu mọi quyết định về API.” | Thay đổi vì thuận tiện nội bộ có thể làm hỏng các hệ thống phụ thuộc. | Phân biệt trách nhiệm triển khai với quyết định về hợp đồng và vòng đời. |
| “Có API owner thì đội cung cấp không cần trao đổi với consumer.” | Thiết kế hợp đồng thiếu ca sử dụng thực tế và các trường hợp biên. | Review hợp đồng với bên tiêu thụ và chia sẻ phản hồi trực tiếp. |
| “Bên tiêu thụ chỉ cần gọi endpoint và đọc `200`.” | Lỗi quyền, hết hạn token, timeout hoặc dữ liệu khác nghĩa gây sai nghiệp vụ. | Đọc và kiểm thử đủ phản hồi thành công, thất bại và giới hạn. |
| “Đã có OpenAPI thì không cần nêu trách nhiệm hỗ trợ.” | Khi lỗi hoặc ngừng phiên bản, không có người quyết định và phối hợp. | Ghi đầu mối owner/provider, quy trình thay đổi và kênh liên hệ. |
| “Thêm một phiên bản mới nghĩa là có thể xóa phiên bản cũ ngay.” | Consumer chưa nâng cấp bị gián đoạn. | Có chính sách hỗ trợ, cảnh báo, hướng dẫn di trú và theo dõi mức sử dụng. |
| “Một nhóm nhỏ không cần phân vai.” | Việc xác định ai quyết định và ai chịu trách nhiệm dễ bị bỏ sót khi nhóm lớn lên. | Có thể một người kiêm nhiều vai trò, nhưng vẫn ghi rõ các nghĩa vụ. |

## 10. Bài tập tự kiểm tra trách nhiệm

Xét một API `POST /v1/orders` do đội Orders xây dựng, được ứng dụng Mobile và website cùng sử dụng. Một đối tác đề xuất thay đổi để bắt buộc thêm trường `campaignCode` cho **mọi** yêu cầu tạo đơn.

Hãy tự trả lời:

1. Ai cần nêu nhu cầu và chứng minh lợi ích của `campaignCode`? **Bên tiêu thụ** có yêu cầu, phối hợp với chủ sở hữu để làm rõ mục tiêu.
2. Ai đánh giá phương án bắt buộc trường mới có làm hỏng các client cũ? **Bên cung cấp** phân tích tương thích kỹ thuật và kiểm thử; **các bên tiêu thụ** cung cấp hành vi client thực tế.
3. Ai quyết định chính sách phát hành và chuyển đổi nếu thay đổi bắt buộc là cần thiết? **Chủ sở hữu**, trong phạm vi quy trình phê duyệt và ràng buộc liên quan.
4. Giải pháp ít gây gián đoạn hơn có thể là gì? Cân nhắc trường tùy chọn với quy tắc mặc định rõ ràng, hoặc endpoint/phiên bản mới khi ý nghĩa nghiệp vụ yêu cầu thay đổi không tương thích.
5. Ai xác nhận Mobile và website tiếp tục tạo đơn đúng sau khi phát hành? **Mỗi bên tiêu thụ** kiểm thử luồng của mình, trong khi **bên cung cấp** bảo đảm phần triển khai đáp ứng hợp đồng.

Khi xem xét một API như **hợp đồng giao tiếp giữa các hệ thống**, hãy luôn xác định đủ ba góc nhìn: **ai tạo và giữ lời hứa kỹ thuật, ai dựa vào lời hứa đó để xây dựng ứng dụng, và ai chịu trách nhiệm các quyết định xuyên suốt vòng đời của lời hứa**. Phân vai rõ giúp thiết kế request/response, xử lý lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng thành những cam kết có thể thực hiện được.
