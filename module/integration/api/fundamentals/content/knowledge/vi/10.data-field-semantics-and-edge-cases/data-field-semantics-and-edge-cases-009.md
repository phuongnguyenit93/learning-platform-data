# Định danh, mã nghiệp vụ và giá trị hiển thị có thể thay đổi

## 1. Vì sao không nên dùng tên hiển thị làm khóa của API?

Một doanh nghiệp bán hàng có sản phẩm “Bình giữ nhiệt 500 ml”, mã hàng `SKU-BINH-500` và một ID trong hệ thống danh mục là `prod_01J8X4M8`. Sau khi đổi thương hiệu, tên sản phẩm thành “Bình giữ nhiệt Urban 500 ml”; bộ phận kho cũng thay mã SKU theo quy ước mới. Nếu hệ thống đơn hàng liên kết đến sản phẩm chỉ bằng tên hoặc mã có thể đổi, những đơn hàng cũ, sự kiện tích hợp và dữ liệu báo cáo có nguy cơ không còn tìm đúng sản phẩm.

Đây là vấn đề **ngữ nghĩa trường dữ liệu**, không chỉ là vấn đề chọn kiểu `string` hay tạo URI. Ba giá trị có thể cùng “nhận diện” một sản phẩm trong hội thoại, nhưng chúng phục vụ mục đích khác nhau:

- **Định danh tài nguyên (resource identifier):** để hệ thống tham chiếu đến đúng một thực thể theo một phạm vi danh tính đã công bố.
- **Mã nghiệp vụ (business code):** để con người hoặc quy trình nghiệp vụ nhận biết, đối chiếu, nhập liệu và tra cứu; mã có thể có quy tắc riêng về thay đổi, duy nhất và tái sử dụng.
- **Giá trị hiển thị (display value):** để UI hoặc tài liệu mô tả thực thể theo ngôn ngữ, ngữ cảnh và thời điểm; thường có thể thay đổi mà thực thể vẫn là thực thể ấy.

Bài học thuộc chương **Ngữ nghĩa của trường dữ liệu và các trường hợp biên** trong module `INTEGRATION_API_FUNDAMENTALS`. Khi thiết kế API như hợp đồng giao tiếp giữa các hệ thống, nhóm tích hợp phải nói rõ định danh nào bền vững, mã nào được dùng đối soát, giá trị nào chỉ để hiển thị và các trường hợp đổi tên, đổi mã, gộp hồ sơ, xóa hoặc di chuyển dữ liệu.

**Kết quả học tập:** Bạn có thể phân biệt ba nhóm trường, thiết kế schema/URI không phụ thuộc nhãn hiển thị, xác định quy tắc duy nhất và thay đổi mã, giữ đúng quan hệ qua nhiều hệ thống, và kiểm thử bảo mật, tương thích, cache lẫn dữ liệu lịch sử.

## 2. Ba vai trò khác nhau của một trường dữ liệu

### 2.1. Định danh: trả lời “đây có phải cùng một thực thể không?”

Một **định danh** là giá trị được hệ thống hoặc hợp đồng dùng để nhận diện một đối tượng trong phạm vi xác định. Ví dụ `productId` có thể là khóa công khai ổn định của sản phẩm trong Catalog API.

```json
{
  "productId": "prod_01J8X4M8",
  "sku": "SKU-BINH-500",
  "displayName": "Bình giữ nhiệt 500 ml"
}
```

Các request như `GET /v1/products/prod_01J8X4M8` và các sự kiện như `ProductUpdated` có thể sử dụng `productId` để tham chiếu cùng đối tượng sau khi `sku` hay `displayName` thay đổi.

**Ổn định là cam kết hợp đồng**, không phải một thuộc tính thần kỳ của kiểu dữ liệu. Một khóa chỉ bền vững nếu hệ thống có chính sách không gán lại tùy tiện, quản lý các trường hợp hợp nhất/tách thực thể và duy trì cách ánh xạ trong thời hạn đã công bố.

### 2.2. Mã nghiệp vụ: trả lời “quy trình này gọi/tra cứu đối tượng bằng mã nào?”

Mã nghiệp vụ như SKU, số đơn hàng, mã khách, mã hợp đồng, mã hóa đơn hoặc mã kho thường được dùng trong màn hình, chứng từ, trao đổi với đối tác và đối soát.

Các mã này **không nhất thiết có cùng vòng đời**:

- Mã số hóa đơn chịu quy tắc ghi nhận và lưu trữ có thể cần bất biến theo chính sách.
- SKU có thể đổi khi điều chỉnh cấu trúc danh mục, thương hiệu hoặc hệ thống kho.
- Số đơn hàng có thể duy nhất theo một doanh nghiệp, một năm hoặc một kênh tùy hợp đồng.
- Mã khách từ CRM A có thể trùng với mã của CRM B mà không chỉ cùng một người.

Vì thế, **không mặc định mã nghiệp vụ luôn thay đổi được, cũng không mặc định luôn bất biến**. Cần xác định quyền sửa, phạm vi duy nhất, lịch sử thay đổi, thời gian hiệu lực và chính sách tái sử dụng riêng cho từng loại mã.

### 2.3. Giá trị hiển thị: trả lời “người dùng sẽ nhìn thấy gì?”

`displayName`, `label`, `title`, `description` hoặc `shortName` là những giá trị phục vụ trình bày. Chúng có thể đổi do:

- Chỉnh lỗi chính tả, đổi thương hiệu, đổi tên tổ chức.
- Dịch thuật hoặc bản địa hóa, ví dụ tiếng Việt so với tiếng Anh.
- Thay đổi ngữ cảnh: tên rút gọn trên điện thoại khác tên đầy đủ trên chứng từ.
- Quy tắc riêng tư: tên được ẩn hoặc rút gọn theo quyền người xem.

Giá trị hiển thị **không nên là khóa để cập nhật dữ liệu, ghép quan hệ hoặc chống trùng giao dịch**. Nếu hai sản phẩm có cùng tên “Áo thun trắng”, đó không phải bằng chứng chúng là một sản phẩm. Ngược lại, tên khác nhau cũng không chứng minh chúng là hai thực thể khác nhau.

### 2.4. So sánh nhanh

| Tiêu chí | Định danh tài nguyên | Mã nghiệp vụ | Giá trị hiển thị |
|---|---|---|---|
| Mục đích chính | Tham chiếu thực thể một cách nhất quán | Nhập liệu, tra cứu, chứng từ, đối soát | Trình bày, nhận biết bằng ngôn ngữ |
| Ví dụ | `productId = "prod_01J8X4M8"` | `sku = "SKU-BINH-500"` | `displayName = "Bình giữ nhiệt"` |
| Phạm vi duy nhất | Phải được công bố: toàn hệ thống, tenant hay miền | Do chính sách nghiệp vụ quyết định | Thường không yêu cầu duy nhất |
| Khả năng thay đổi | Nên ổn định trong phạm vi cam kết | Phụ thuộc loại mã và chính sách | Thường thay đổi được |
| Có thể tái sử dụng? | Thường không tái cấp cùng ID cho thực thể khác | Chỉ khi hợp đồng nghiệp vụ cho phép, có xử lý lịch sử | Có thể trùng và tái sử dụng |
| Dùng làm foreign key/sự kiện? | Thường nên dùng | Chỉ khi có cam kết phù hợp và cơ chế đổi mã | Không nên |
| Dùng hiển thị cho người? | Có thể nhưng thường không thân thiện | Thường phù hợp | Phù hợp nhất |
| Có nên xuất hiện trong URL? | Thường phù hợp | Có thể dùng cho lookup với quy tắc rõ | Chỉ khi có cơ chế slug/redirect riêng |

## 3. Tên trường giống nhau không bảo đảm cùng ý nghĩa

Hai hệ thống có thể cùng có trường `id` nhưng **định danh các đối tượng khác nhau**. Ví dụ:

```json
{
  "productId": "prod_01J8X4M8",
  "catalogId": "cat_01J7",
  "externalReferences": [
    {
      "system": "WMS-A",
      "externalId": "000845"
    },
    {
      "system": "MARKETPLACE-B",
      "externalId": "845"
    }
  ]
}
```

`externalId = "000845"` là định danh của thực thể **trong không gian tên WMS-A**, không tự là cùng khóa với `"845"` từ Marketplace B. Nếu hệ thống nào đó chuyển cả hai sang số nguyên 845, nó có thể tạo ánh xạ sai.

Các câu hỏi cần trả lời cho mỗi trường:

1. **Nó định danh cái gì?** Sản phẩm, biến thể sản phẩm, gói hàng hay một dòng chứng từ?
2. **Ai phát hành?** Catalog, OMS, ERP, đối tác vận chuyển?
3. **Phạm vi duy nhất ở đâu?** Toàn cầu, trong tenant, trong cửa hàng, theo năm hay theo loại nghiệp vụ?
4. **Nó có thay đổi không?** Nếu có, ai được sửa và có giữ alias không?
5. **Giá trị cũ còn hiệu lực không?** Dùng để tra cứu, đối soát hay chỉ được lưu lịch sử?
6. **Có thể bị xóa/tái cấp không?** Quy tắc xử lý dữ liệu tham chiếu cũ ra sao?
7. **Client được làm gì?** Đọc, tìm kiếm, sửa, dùng để tạo quan hệ hay chỉ hiển thị?

Một trường `code` không có câu trả lời cho các câu hỏi này là **một hợp đồng chưa đủ chặt**, dù JSON Schema có khai báo `"type":"string"`.

## 4. Định danh bền vững và lựa chọn kiểu dữ liệu

### 4.1. ID opaque: client không đoán cấu trúc nội bộ

Một API có thể dùng UUID, ULID, chuỗi có tiền tố như `ord_...` hoặc khóa số tự tăng. Tuy nhiên, với client, ID nên được xem là **opaque identifier**: giá trị cần được lưu và truyền đúng, không phân tích ngày tạo, vùng máy chủ, số tenant hoặc vị trí database từ nội dung ID.

Ví dụ:

```http
GET /v1/orders/ord_01JABCD HTTP/1.1
Host: api.example.test
Accept: application/json
```

Client không nên sinh `ord_01JABCE` để tìm đơn tiếp theo, hoặc suy ra đơn số 101 phải đến sau đơn 100 chỉ từ ID. Nếu hệ thống muốn hỗ trợ phân trang, dùng cursor và liên kết đã công bố; **không cộng trừ giá trị ID**.

### 4.2. Khi ID là số, cẩn thận giới hạn của client

Số nguyên 64-bit có thể vượt vùng biểu diễn nguyên chính xác của JavaScript Number (giá trị nguyên an toàn tối đa là `2^53 - 1`). Ví dụ một ID số rất lớn trong JSON có nguy cơ bị làm tròn nếu client parse như number.

Nếu API phục vụ nhiều ngôn ngữ và ID không dùng để tính toán, **định danh dạng string thường an toàn hơn**:

```json
{
  "orderId": "9223372036854775807"
}
```

`"9223372036854775807"` được truyền đúng dưới dạng chuỗi. Điều này khác với một số lượng `quantity` hoặc giá trị đo lường thực sự cần phép toán số học. Không dùng `number` chỉ vì ID nhìn giống toàn chữ số.

### 4.3. Số 0 ở đầu, chữ hoa/thường và Unicode

Các mã sau là **ba chuỗi khác nhau** nếu hợp đồng không có quy tắc chuẩn hóa:

```text
000845
845
SKU-AbC
SKU-ABC
```

Mất số 0 ở đầu có thể phá mã khách, mã bưu chính hoặc khóa của đối tác. Đặc biệt không chuyển ID/mã nghiệp vụ sang số rồi định dạng lại nếu chúng không có ngữ nghĩa số lượng.

Với mã có chữ cái hoặc Unicode, phải công bố **phân biệt hoa/thường hay không**, có trim khoảng trắng không, giới hạn tập ký tự và có chuẩn hóa Unicode hay không. Hai chuỗi trông giống nhau trên giao diện có thể được biểu diễn bởi các chuỗi Unicode khác nhau. Không tự áp dụng case-folding hay Unicode normalization tại một hệ thống trong khi hệ thống khác so sánh chuỗi thô, vì có thể gây trùng hoặc không tìm thấy bản ghi.

### 4.4. ID bí mật không đồng nghĩa quyền truy cập

Một ID khó đoán giúp giảm nguy cơ dò đoán đơn giản, nhưng **không phải cơ chế phân quyền**. Với `GET /v1/orders/{orderId}`, server vẫn phải kiểm tra caller có quyền với đơn hàng cụ thể hay không. Đừng đặt token, số định danh nhạy cảm hoặc thông tin cá nhân vào URI chỉ để dễ định tuyến.

## 5. Mã nghiệp vụ có vòng đời và phạm vi duy nhất riêng

### 5.1. Tránh tuyên bố “duy nhất” mà không nói trong phạm vi nào

`orderNumber = "000123"` có thể duy nhất **trong một cửa hàng và năm**, nhưng không duy nhất toàn tập đoàn. Khi tích hợp:

```json
{
  "orderId": "ord_01JABCD",
  "orderNumber": "000123",
  "storeId": "store_9",
  "fiscalYear": 2026
}
```

Một khóa tra cứu nghiệp vụ có thể là tổ hợp:

```text
(storeId, fiscalYear, orderNumber)
```

Nếu client chỉ gửi `GET /orders/by-number/000123` mà server có nhiều đơn trùng số trong các cửa hàng, request là **mơ hồ**. Endpoint cần bổ sung phạm vi hoặc trả lỗi có ngữ nghĩa rõ, không chọn ngẫu nhiên một đơn.

### 5.2. Mã có thể được phát sinh trước hoặc sau khi tạo

Một đối tượng có thể có `resourceId` ngay khi được ghi nhận, trong khi mã nghiệp vụ chính thức được cấp sau khi duyệt:

```json
{
  "invoiceId": "inv_01JXYZ",
  "invoiceNumber": null,
  "status": "DRAFT"
}
```

Khi hóa đơn được phát hành, `invoiceNumber` mới có giá trị theo quy tắc đánh số. Điều này không có nghĩa `invoiceId` đã đổi. Với loại chứng từ có quy định pháp lý, việc sửa hoặc tái cấp số sau phát hành có thể bị hạn chế; **chính sách phải được xác nhận theo miền nghiệp vụ và quy định áp dụng**, không suy ra từ tên `invoiceNumber`.

### 5.3. Mã có thể đổi theo chính sách

Ví dụ Catalog thay `sku`:

```text
productId: prod_01J8X4M8
SKU cũ:   SKU-BINH-500
SKU mới:   SKU-URBAN-500
```

Nếu `sku` được phép đổi, API cần làm rõ:

- Ai có quyền yêu cầu đổi và điều kiện đổi là gì?
- Mã cũ có được giữ làm alias để tìm sản phẩm không, trong bao lâu?
- Có được cấp mã cũ cho sản phẩm khác không? Nếu có, cách tránh làm sai tra cứu lịch sử?
- Những sự kiện nào được phát tới OMS, WMS, Search và đối tác?
- Cache và index tra cứu mã được làm mới như thế nào?
- Đơn hàng lịch sử lưu SKU tại thời điểm đặt đơn như dữ liệu snapshot hay luôn hiển thị SKU hiện hành?

Đổi mã là một **biến cố nghiệp vụ** nếu đối tác đã tham chiếu mã đó, không nên chỉ là sửa chuỗi âm thầm trong database.

## 6. Tên hiển thị không phải danh tính, kể cả khi trông “duy nhất”

### 6.1. Một tên có thể chỉ nhiều thực thể

Hai khách hàng cùng tên “Nguyễn An”; hai sản phẩm cùng tên “Áo thun trắng”; hai địa điểm cùng tên “Kho trung tâm”. Không dùng tên hiển thị để xác định đối tượng trong lệnh ghi:

```json
{
  "productName": "Áo thun trắng",
  "quantity": 1
}
```

Yêu cầu trên không đủ xác định biến thể sản phẩm, màu hoặc size nếu có nhiều kết quả. Hợp đồng tạo đơn nên dùng ID biến thể hoặc tài nguyên được chọn chính xác:

```json
{
  "variantId": "var_01JWHITE-M",
  "quantity": 1
}
```

Tên hiển thị có thể được gửi bổ sung như thông tin để người dùng kiểm tra nhưng **không thay thế khóa tham chiếu có thẩm quyền**.

### 6.2. Một thực thể có nhiều tên theo ngữ cảnh

Ví dụ:

```json
{
  "productId": "prod_01J8X4M8",
  "displayNames": {
    "vi-VN": "Bình giữ nhiệt 500 ml",
    "en-US": "Insulated bottle 500 ml"
  },
  "shortLabel": "Bình 500 ml"
}
```

Một API khác có thể dùng `Accept-Language` để trả một `displayName` đã được địa phương hóa. Nếu biểu diễn phụ thuộc header chọn ngôn ngữ, chính sách cache như `Vary: Accept-Language` phải được xét phù hợp. Tên hiển thị có thể không có đủ mọi ngôn ngữ; contract cần quy định fallback.

Client không nên đặt logic nghiệp vụ như “nếu tên sản phẩm chứa chữ ‘Bình’ thì áp thuế X”. Dùng loại sản phẩm, mã phân loại hoặc thuộc tính nghiệp vụ được định nghĩa rõ cho quyết định đó.

### 6.3. Display name là dữ liệu chưa tin cậy

Tên do người dùng nhập có thể chứa dấu nháy, ký tự HTML, chữ Unicode hoặc ký tự xuống dòng. UI phải **escape/encode đúng ngữ cảnh** khi hiển thị để tránh XSS hoặc sai định dạng tài liệu; backend cũng cần validation độ dài và quy tắc được công bố. Không cấm bừa ký tự hợp lệ chỉ để tránh lỗi frontend; hãy tách việc lưu dữ liệu và việc hiển thị an toàn.

## 7. URI nên dùng ID, business code hay slug?

Giả sử cần công bố trang chi tiết sản phẩm.

| URI | Ưu điểm | Đánh đổi |
|---|---|---|
| `/v1/products/prod_01J8X4M8` | Ổn định khi đổi tên/SKU; rõ thực thể | Ít thân thiện với con người. |
| `/v1/products/by-sku/SKU-BINH-500` | Thuận tiện cho tích hợp kho hoặc người nhập mã | Cần quy tắc duy nhất, encode, alias và thay đổi SKU. |
| `/v1/products/binh-giu-nhiet-500ml` | Dễ đọc trên trang web | Dễ đổi khi tên đổi, dễ trùng slug, cần redirect/alias. |
| `/v1/products/prod_01J8X4M8-binh-giu-nhiet` | Có ID ổn định và slug mô tả | Server phải xác định phần nào của path là ID, phần nào là slug có thể đổi. |

Không có quy định HTTP bắt buộc URI phải dùng một dạng. Điều quan trọng là **bảo đảm cách nhận diện đúng thực thể, ổn định hoặc có chiến lược tiến hóa**, và tránh để client phụ thuộc vào tên hiển thị.

### 7.1. Tách endpoint canonical và endpoint tra cứu

Một thiết kế minh họa:

```http
GET /v1/products/prod_01J8X4M8 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-prod_01J8X4M8-v6"

{
  "id": "prod_01J8X4M8",
  "sku": "SKU-URBAN-500",
  "displayName": "Bình giữ nhiệt Urban 500 ml",
  "_links": {
    "self": {"href": "/v1/products/prod_01J8X4M8"}
  }
}
```

Một endpoint tra cứu mã nghiệp vụ:

```http
GET /v1/products/by-sku/SKU-URBAN-500 HTTP/1.1
Host: api.example.test
Accept: application/json
```

có thể trả representation hoặc `303 See Other` dẫn đến URI canonical theo hợp đồng. Lợi ích là **client tìm bằng mã, nhưng lưu tham chiếu bằng ID**.

### 7.2. Khi slug hoặc mã trong URI đổi

Với URI chỉ phục vụ đọc và đã được công bố lâu dài, server có thể duy trì alias hoặc redirect có kiểm soát sang URI mới:

```http
HTTP/1.1 308 Permanent Redirect
Location: /v1/products/prod_01J8X4M8
Cache-Control: public, max-age=300
```

**Không áp dụng redirect vĩnh viễn một cách máy móc**: `308` giữ nguyên method, có hệ quả nếu áp dụng lên POST/PATCH; có thể bị cache và cần phân quyền. Khi mục tiêu chỉ là hướng client đọc một tài nguyên khác bằng GET, `303 See Other` có ngữ nghĩa khác và có thể phù hợp hơn. Với API chỉ dùng URI canonical, có thể tránh phải dựa vào slug cho tương tác ghi.

### 7.3. Encode mã nghiệp vụ khi ở path hoặc query

Mã có dấu `/`, `#`, `?`, khoảng trắng hay Unicode cần được percent-encode đúng vị trí. Không tự nối chuỗi rồi giả định mọi proxy/backend diễn giải giống nhau:

```text
Business code: ACME/2026#17
Path segment (minh họa): ACME%2F2026%2317
```

Nếu hệ thống có các proxy giải mã `%2F` khác nhau, mã chứa slash trong **path segment** có thể bị diễn giải thành nhiều segment. Khi cho phép những ký tự này, có thể thiết kế **query parameter** để tra cứu, với quy tắc encode và phân quyền rõ ràng, thay vì chấp nhận một API mơ hồ. Không dùng URL chứa thông tin cá nhân nhạy cảm nếu có cách định danh an toàn hơn.

## 8. Các trạng thái đổi tên, đổi mã, gộp và tách thực thể

### 8.1. Đổi tên không tạo ra thực thể mới

Một sản phẩm đổi `displayName`; `productId` thường giữ nguyên. Client phải cập nhật biểu diễn hiển thị khi nhận version/event mới, chứ không tạo một hàng mới vì tên khác.

### 8.2. Đổi mã không nhất thiết đổi ID

`sku` có thể đổi theo chính sách, còn ID bền vững. Nếu các hệ thống ngoài đã dùng SKU như khóa, cần **lộ trình chuyển đổi**: phát sự kiện đổi mã, duy trì alias, cập nhật mapping và kiểm tra đồng bộ.

### 8.3. Gộp hai hồ sơ cần có ánh xạ danh tính rõ

Giả sử CRM phát hiện hai hồ sơ khách trùng và quyết định gộp:

```text
customerId c_17  +  customerId c_92  ->  canonical customerId c_17
```

Không được đơn giản xóa `c_92` rồi để tất cả đơn, ticket và hóa đơn cũ thành tham chiếu vô hiệu. Cần chính sách về:

- ID nào trở thành **canonical** và ID nào là alias/tombstone.
- Có trả redirect, `404`, `410` hay một response cho biết đã được hợp nhất không (tùy bảo mật và contract)?
- Các quan hệ lịch sử giữ ID cũ hay được di chuyển? Có audit giải thích việc gộp không?
- Việc gộp có đúng về pháp lý và quyền riêng tư không? Không phải mọi hồ sơ giống tên đều được phép gộp.
- Event `CustomerMerged` có những trường và version nào để consumer không thực hiện gộp trùng?

**Gộp thực thể là quyết định nghiệp vụ**, không phải một phép so sánh tên hoặc email tự động.

### 8.4. Tách một thực thể thành nhiều thực thể

Một “sản phẩm” trước đây có ID duy nhất nhưng sau này tách thành nhiều biến thể hoặc nhiều SKU. Không thể luôn bảo tồn quan hệ một–một của ID cũ. Hợp đồng cần nêu ID cũ đại diện cho thực thể cha hay thực thể đã ngừng sử dụng, và client cần chọn biến thể mới bằng cách nào.

### 8.5. Xóa mềm và tái sử dụng mã

Một mã bị xóa khỏi hệ thống hiện tại có thể vẫn xuất hiện trong đơn hàng, hóa đơn, báo cáo hoặc event cũ. Nếu tái cấp mã đó cho thực thể mới, những consumer xử lý sự kiện chậm có thể gán nhầm dữ liệu.

Vì vậy, với business code từng được dùng làm tham chiếu, chính sách **không tái sử dụng** hoặc **tái sử dụng có phân biệt thời điểm/phạm vi** cần được định nghĩa rõ. ID canonical của hai thực thể khác nhau không được đánh đồng chỉ vì chúng từng chia sẻ một mã ở các giai đoạn khác nhau.

## 9. Dữ liệu hiện tại và dữ liệu lịch sử có thể khác nhau có chủ đích

Một đơn hàng được chốt ngày 01/11/2026, khi sản phẩm có tên `"Bình giữ nhiệt 500 ml"` và SKU `"SKU-BINH-500"`. Ngày 27/11/2026 Catalog đổi tên và SKU.

Nếu xem đơn cũ, người dùng nên thấy tên/SKU mới hay tên/SKU lúc mua? Không có câu trả lời chung: **phụ thuộc mục đích nghiệp vụ**.

Một representation có thể phân biệt hai nguồn thông tin:

```json
{
  "orderId": "ord_01JABCD",
  "items": [
    {
      "productId": "prod_01J8X4M8",
      "skuAtPurchase": "SKU-BINH-500",
      "nameAtPurchase": "Bình giữ nhiệt 500 ml",
      "quantity": 2,
      "unitPriceAtPurchase": 249000
    }
  ],
  "createdAt": "2026-11-01T10:00:00Z"
}
```

`productId` dùng để liên kết tới thực thể hiện tại; `skuAtPurchase` và `nameAtPurchase` là **snapshot lịch sử**. Nếu muốn hiển thị dữ liệu Catalog mới, API có thể cung cấp link đến `GET /v1/products/{id}` hoặc một `currentProductSummary` có độ mới được công bố.

Việc tên đơn hàng khác tên Catalog hôm nay **không mặc nhiên là lỗi đồng bộ**. Hai giá trị trả lời hai câu hỏi khác nhau: “đã mua gì vào thời điểm đó?” và “hiện nay Catalog gọi sản phẩm này là gì?”.

Đặc biệt với số tiền, thuế, hợp đồng và chứng từ, không tự cập nhật các snapshot lịch sử chỉ vì nhãn sản phẩm hiện hành thay đổi.

## 10. Mô hình schema rõ ngữ nghĩa: định danh không phải một string chung chung

JSON Schema và OpenAPI có thể kiểm tra **kiểu, giới hạn và cấu trúc**, nhưng không tự xác lập mọi ngữ nghĩa nghiệp vụ. Hợp đồng cần có cả tên trường, mô tả, ví dụ và quy tắc vòng đời.

Ví dụ JSON Schema 2020-12 cho representation sản phẩm:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Product",
  "type": "object",
  "required": ["id", "sku", "displayName", "status"],
  "properties": {
    "id": {
      "type": "string",
      "minLength": 1,
      "description": "Opaque canonical product ID; stable across SKU and display-name changes; not reused for another product."
    },
    "sku": {
      "type": "string",
      "minLength": 1,
      "description": "Business code unique within the Catalog tenant; may be changed only by authorized SKU-change workflow."
    },
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 200,
      "description": "Human-readable label; may change without changing product identity."
    },
    "status": {
      "type": "string",
      "enum": ["ACTIVE", "DISCONTINUED"]
    },
    "externalReferences": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["system", "externalId"],
        "properties": {
          "system": {"type": "string"},
          "externalId": {"type": "string"}
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

Đây là **schema minh họa** cho một API giả định. Các cam kết “ổn định”, “duy nhất theo tenant” và “chỉ được đổi qua workflow” nằm trong `description`; JSON Schema không thể chỉ bằng `type` mà chứng minh chúng đúng ở database hoặc toàn hệ thống.

### 10.1. Các hợp đồng request nên tách riêng

**Không** sử dụng nguyên schema ProductResponse như schema PATCH/POST rồi cho client sửa cả `id` hay `status`. Có thể tách:

- `CreateProductRequest`: các input cần thiết; có thể để server cấp ID và mã.
- `UpdateProductDisplayRequest`: những trường hiển thị được phép chỉnh.
- `ChangeSkuRequest`: yêu cầu đổi mã có kiểm tra quyền, trùng mã và audit.
- `ProductResponse`: ID canonical, mã hiện tại, nhãn và liên kết chỉ đọc.

Một vài trường có thể có tên giống nhau giữa các schema, nhưng **quyền ghi và ý nghĩa của trạng thái thiếu/null** phải được công bố theo từng thao tác.

### 10.2. Không dùng `format` hoặc `pattern` như cam kết nghiệp vụ duy nhất

Một pattern như `^[A-Z0-9-]+$` có thể bảo vệ cú pháp SKU, nhưng **không xác minh mã còn khả dụng hoặc có được phép tái cấp**. Kiểm tra uniqueness phải diễn ra tại nguồn có thẩm quyền, trong ranh giới giao dịch phù hợp để chống hai request đồng thời tạo cùng mã.

### 10.3. Định danh bên ngoài là tổ hợp namespace và giá trị

Khi lưu mapping, ưu tiên mô hình:

```json
{
  "system": "ERP-SEA",
  "tenantId": "company_22",
  "externalId": "000845",
  "canonicalProductId": "prod_01J8X4M8"
}
```

Khóa mapping có thể là `(system, tenantId, externalId)`. Không dùng một trường `externalId` đơn lẻ trên toàn doanh nghiệp nếu có khả năng xung đột giữa hệ thống nguồn.

## 11. Tra cứu theo mã nghiệp vụ: thiết kế API tránh mơ hồ

Một API có thể hỗ trợ **lookup** theo mã cho tiện tích hợp, nhưng nên trả kết quả có ID canonical:

```http
GET /v1/products?sku=SKU-URBAN-500 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "prod_01J8X4M8",
      "sku": "SKU-URBAN-500",
      "displayName": "Bình giữ nhiệt Urban 500 ml"
    }
  ]
}
```

Nếu SKU chỉ duy nhất trong một tenant, query phải được ràng buộc với tenant đã xác thực hoặc có tham số/phạm vi được quyền sử dụng. Một mã không khớp cũng phải có hành vi rõ: danh sách rỗng hay `404` theo endpoint/contract. Nếu mã đang là alias cũ, response có thể cung cấp `matchedBy: "legacySku"` hoặc trạng thái deprecation theo một schema được định nghĩa.

### 11.1. Không dùng tên hiển thị để định vị duy nhất

`GET /v1/products?name=Áo%20thun%20trắng` nên được coi là **tìm kiếm**, thường trả danh sách với thứ tự và phân trang, không phải phép xác định duy nhất. Các thao tác ghi cần ID/URI tài nguyên đã được xác minh sau khi chọn.

### 11.2. Mã đã đổi và URL cũ

Nếu mã cũ không còn hợp lệ, có thể công bố alias trong một khoảng chuyển đổi. Tuy nhiên, nếu mã cũ **được cấp lại** cho một sản phẩm khác, alias sẽ mơ hồ. Phải chọn chính sách nhất quán thay vì “ưu tiên mã mới” hoặc “chọn bản ghi gần nhất” một cách âm thầm. Những hệ thống có yêu cầu đối soát nghiêm ngặt có thể cần tra cứu mã kèm **ngày hiệu lực và namespace**.

### 11.3. Không giả định lookup từ cache là quyết định ghi

Một search index có thể cập nhật chậm. Client tìm SKU rồi nhận `productId` từ cache; khi tạo đơn, OMS vẫn phải xác nhận sản phẩm/biến thể còn hợp lệ với hệ thống có thẩm quyền theo quy tắc nghiệp vụ. Search giúp định vị, không tự trở thành nguồn quyết định giá hoặc tồn kho.

## 12. Sự kiện đổi mã và cách đồng bộ qua nhiều hệ thống

Khi mã hoặc nhãn thay đổi, consumer nên nhận được **ID ổn định** để gắn thay đổi với đúng thực thể. Ví dụ một sự kiện minh họa:

```json
{
  "eventId": "evt_901",
  "eventType": "ProductSkuChanged",
  "occurredAt": "2026-11-27T09:00:00Z",
  "productId": "prod_01J8X4M8",
  "version": 12,
  "oldSku": "SKU-BINH-500",
  "newSku": "SKU-URBAN-500"
}
```

Client không nên dùng `oldSku` làm khóa để tìm sản phẩm hiện tại nếu đã có `productId`. Các hệ thống nhận sự kiện nên cập nhật **bản sao mã** hoặc mapping liên quan theo ID, nhưng không tùy ý đổi ID của sản phẩm.

```mermaid
sequenceDiagram
    participant C as Catalog
    participant B as Event Broker
    participant W as WMS
    participant O as OMS
    C->>C: Đổi SKU, giữ nguyên productId
    C->>B: ProductSkuChanged(productId, oldSku, newSku, version=12)
    B-->>W: Chuyển sự kiện
    B-->>O: Chuyển sự kiện
    W->>W: Cập nhật mapping theo productId
    O->>O: Cập nhật reference hiện hành; giữ snapshot đơn cũ
    B-->>O: Phát lại sự kiện trùng
    O->>O: Bỏ qua eventId/version đã áp dụng
```

### Những cam kết đồng bộ cần có

| Nội dung | Câu hỏi hợp đồng |
|---|---|
| **Nguồn có thẩm quyền** | Ai được quyền quyết định mã chính thức và phát sự kiện? |
| **Định danh sự kiện** | `eventId` có duy nhất và xử lý trùng như thế nào? |
| **Định danh thực thể** | `productId` có ổn định và không tái cấp không? |
| **Thứ tự** | Nếu `version=13` đến trước `version=12`, consumer xử lý thế nào? |
| **Thời điểm hiệu lực** | `occurredAt` hay `effectiveAt` quyết định mã dùng cho chứng từ nào? |
| **Đồng bộ trễ** | Client biết bản sao mã được cập nhật lần cuối khi nào? |
| **Replay/đối soát** | Mất sự kiện thì consumer tra cứu nguồn gốc bằng cách nào? |
| **Bảo mật** | Event có chứa dữ liệu riêng tư hoặc mã không được chia sẻ ra ngoài không? |

Một event cũng có thể đến trễ hoặc bị phát lại khi consumer xử lý xong nhưng mất ACK. Thiết kế cần idempotency, kiểm soát phiên bản và khả năng tra cứu nguồn, không giả định delivery “đúng một lần” chỉ từ việc dùng message broker.

## 13. Thay đổi định danh và code ảnh hưởng cache, URI và phiên bản ra sao?

### 13.1. Cache theo ID có lợi ích ổn định

URI `/v1/products/prod_01J8X4M8` có thể giữ nguyên khi `displayName` và `sku` đổi. Khi representation thay đổi, ETag mới hoặc chính sách cache giúp client nhận nội dung mới mà không phải thay URI. Nếu lookup theo SKU hoặc slug, hệ thống còn phải xử lý **cache key cũ**, alias và redirect.

### 13.2. Đổi tên không cần phát hành API version mới nếu hợp đồng cho phép

Khi `displayName` thay đổi từ “Bình giữ nhiệt” sang “Bình giữ nhiệt Urban”, schema vẫn có `displayName: string`. Nếu hợp đồng cho phép giá trị thay đổi, đây là thay đổi dữ liệu thông thường. Nhưng nếu client **hard-code** một tên làm điều kiện nghiệp vụ, nó sẽ bị lỗi dù schema không đổi. Đây là ví dụ **phụ thuộc ngầm** cần được loại bỏ.

### 13.3. Đổi ý nghĩa trường mới là thay đổi hợp đồng

Nếu `sku` trước đây là mã tồn kho của từng biến thể nhưng sau nâng cấp lại là mã chung của cả họ sản phẩm, đó là **đổi ngữ nghĩa**, có thể phá vỡ API ngay khi vẫn dùng `string`. Cần giới thiệu trường mới (ví dụ `variantSku`), phiên bản hợp đồng hoặc kế hoạch chuyển đổi rõ, thay vì âm thầm tái định nghĩa.

### 13.4. Một số alias cần ngày hết hiệu lực

Khi duy trì mã cũ như alias, phải công bố khoảng thời gian hỗ trợ, mức độ nhất quán tra cứu và hậu quả khi hết hạn. Không đưa ra redirect vĩnh viễn rồi tái sử dụng cùng mã cho đối tượng khác nếu có nguy cơ client lưu nhầm quan hệ.

## 14. Tên, email và số điện thoại có phải định danh người dùng không?

Những giá trị như email, số điện thoại, tên đăng nhập và tên thật **có thể là dấu hiệu dùng để tìm tài khoản**, nhưng không nên mặc định chúng là khóa định danh bất biến.

- **Email** có thể đổi, được tái cấp hoặc thuộc địa chỉ chung; việc có cùng email không luôn bảo đảm cùng một người qua thời gian.
- **Số điện thoại** có thể thay, dùng chung, chuyển chủ; còn cần quy tắc chuẩn hóa số và vùng quốc gia.
- **Username** có thể đổi khi người dùng đổi thương hiệu hoặc chính sách hiển thị.
- **Tên hiển thị** có thể trùng và có yêu cầu riêng tư/bản địa hóa.
- **External identity subject** từ nhà cung cấp danh tính có phạm vi issuer và vòng đời riêng; không nên so sánh `sub` một mình giữa các issuer khác nhau.

Một user resource có thể là:

```json
{
  "userId": "usr_01J9XYZ",
  "username": "an.nguyen",
  "displayName": "Nguyễn An",
  "email": "an@example.test",
  "emailVerified": true,
  "externalIdentities": [
    {
      "issuer": "https://identity.example.test",
      "subject": "ext_00421"
    }
  ]
}
```

`userId` là ID nội bộ mà API công bố theo cam kết. Email và username phục vụ đăng nhập/liên hệ nhưng có quy tắc riêng về thay đổi, xác minh và tái sử dụng. Với dữ liệu từ OAuth/OIDC, không suy ra quyền truy cập từ tên hiển thị hoặc email do một hệ thống không đáng tin tự khai.

**Bảo mật:** Không dùng đường dẫn `/users/{email}` nếu không cần, vì email trong URI có thể xuất hiện trong log và lịch sử trình duyệt. Khi đổi email, cần xác minh quyền sở hữu và không để thay đổi profile trở thành cách chiếm đoạt tài khoản.

## 15. ID, business code, idempotency key và correlation ID là bốn thứ khác nhau

Trong cùng một request tạo đơn có thể có nhiều định danh:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: create-order-intent-0f6a8
Content-Type: application/json
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{
  "customerId": "c_17",
  "clientReference": "WEB-CART-771"
}
```

Server có thể trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_01JABCD
Content-Type: application/json

{
  "id": "ord_01JABCD",
  "orderNumber": "000123",
  "clientReference": "WEB-CART-771",
  "status": "CREATED"
}
```

| Giá trị | Vai trò | Quy tắc sử dụng |
|---|---|---|
| `id = ord_01JABCD` | Định danh tài nguyên đơn hàng | Dùng tham chiếu, cập nhật, liên kết sự kiện và truy vấn canonical. |
| `orderNumber = 000123` | Mã nghiệp vụ phục vụ khách và chứng từ | Tra cứu theo phạm vi, chính sách đổi/tái sử dụng đã thỏa thuận. |
| `clientReference` | Mã tham chiếu do client/đối tác cung cấp | Phải biết namespace; không tự coi là ID canonical hoặc duy nhất toàn cầu. |
| `Idempotency-Key` | Nhận diện **một ý định ghi** xuyên các lần retry | Do API quy định phạm vi, TTL, so khớp payload và xử lý trùng. |
| `traceparent` / correlation ID | Liên kết dữ liệu quan sát qua nhiều hop | Dùng chẩn đoán, **không** thay quyền truy cập hoặc idempotency. |

Các định danh phục vụ các mục đích khác nhau; **không dùng trace ID làm khóa chống trùng chỉ vì nó là một chuỗi có vẻ duy nhất**. Một retry có thể tạo trace mới nhưng phải giữ idempotency key nếu vẫn là cùng ý định nghiệp vụ.

Khi client mất response `201` sau khi server commit, nó có thể không biết `orderId`; vì vậy cần key hoặc client request ID đã lưu **trước lần gửi đầu** để tra cứu và phục hồi. Nếu mỗi lần retry sinh `clientReference` mới hoặc idempotency key mới, nguy cơ tạo đơn trùng tăng lên.

## 16. Lỗi và phản hồi API khi mã thay đổi hoặc không còn hợp lệ

Mỗi loại lookup/operation cần mã lỗi nhất quán. Không có một status duy nhất đúng cho mọi trường hợp; phải gắn với ngữ nghĩa endpoint.

| Trường hợp | Response khả dĩ | Điều cần mô tả |
|---|---|---|
| GET theo ID không tồn tại | `404 Not Found` | Có thể ẩn sự tồn tại theo chính sách quyền. |
| GET theo ID đã xóa vĩnh viễn và biết rõ lịch sử | `410 Gone` nếu phù hợp | Không phải mọi API bắt buộc tiết lộ đã từng tồn tại. |
| GET theo business code không tìm thấy | `200` với danh sách rỗng hoặc `404` tùy dạng endpoint | Phân biệt search collection và lookup một kết quả. |
| Business code trùng trong phạm vi yêu cầu duy nhất | `409 Conflict` | Ràng buộc nguồn có thẩm quyền, tránh race condition. |
| Gửi code sai cú pháp | `400` hoặc `422` theo chính sách | Validation không tự đổi thành một mã “gần đúng”. |
| Gửi code có phạm vi mơ hồ | `400`/`409` theo hợp đồng | Không chọn ngẫu nhiên một thực thể. |
| PATCH đổi code với `If-Match` cũ | `412 Precondition Failed` | Client đọc lại phiên bản trước khi quyết định. |
| Không đủ quyền sửa mã | `403 Forbidden` | ID có thể biết nhưng không cấp quyền thay mã. |
| Alias dẫn tới URI canonical | `303` hoặc redirect phù hợp cho lookup đọc theo hợp đồng | Không redirect lệnh ghi tùy tiện. |
| Hệ thống downstream chưa đồng bộ mã mới | Phản ánh độ trễ hoặc trạng thái chưa xác định | Không đổi ID/sự thật nghiệp vụ chỉ vì bản sao còn cũ. |

Với lỗi JSON, có thể dùng `application/problem+json` (RFC 9457), kèm mã lỗi ứng dụng và thông tin sửa request phù hợp. Không tiết lộ mã khách, dữ liệu cá nhân hoặc mapping nội bộ của tenant khác trong phản hồi lỗi.

Ví dụ mã đã tồn tại:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/sku-already-used",
  "title": "SKU already used in this catalog",
  "status": 409,
  "detail": "Choose a different SKU for this tenant."
}
```

Không nên trả một bản ghi của tenant khác để giải thích mã đang trùng, trừ khi caller có quyền xem thông tin đó.

## 17. Thiết kế một quy trình đổi mã nghiệp vụ có thể kiểm chứng

Giả sử người quản lý cần đổi SKU từ `SKU-BINH-500` sang `SKU-URBAN-500` mà không làm hỏng đơn lịch sử.

Một quy trình minh họa:

1. **Xác minh danh tính và quyền:** người gọi có quyền đổi SKU trong catalog/tenant đó.
2. **Định danh bằng ID canonical:** request nhắm tới `productId`, không phải tên/SKU cũ.
3. **Kiểm tra phiên bản:** client dùng `If-Match` hoặc điều kiện khác để tránh sửa trên dữ liệu stale.
4. **Kiểm tra mã mới:** cú pháp, uniqueness theo phạm vi và quy tắc không tái cấp.
5. **Commit thay đổi và lịch sử:** nguồn có thẩm quyền cập nhật SKU mới, lưu phiên bản/bản ghi audit và alias (nếu chính sách cho phép).
6. **Phát thay đổi:** dùng event/outbox hoặc cơ chế đồng bộ đáng tin, gắn `productId` và version để downstream cập nhật.
7. **Đối soát:** kiểm tra mapping WMS/OMS và index tìm kiếm, cảnh báo dữ liệu lệch kéo dài.
8. **Không sửa snapshot chứng từ tùy tiện:** giữ SKU/tên tại thời điểm mua nếu hợp đồng lịch sử yêu cầu.
9. **Cung cấp cách tra cứu:** client tìm theo mã cũ trong thời hạn chuyển đổi, nhưng nên lưu ID canonical.

Ví dụ request đổi mã bằng tài nguyên yêu cầu:

```http
POST /v1/products/prod_01J8X4M8/sku-change-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: change-sku-prod-01J8X4M8-req-17

{
  "newSku": "SKU-URBAN-500",
  "reason": "CATALOG_REBRANDING"
}
```

Nếu cần duyệt hoặc đồng bộ bất đồng bộ, server có thể trả `202 Accepted` và URI tài nguyên theo dõi theo **quy ước hợp đồng**; nếu đổi trực tiếp qua PATCH có điều kiện thì cần mô tả trạng thái thành công và validator mới. Không tự kết luận mọi thay đổi SKU đều cần POST: chọn thao tác dựa trên vòng đời nghiệp vụ và yêu cầu audit/approval.

```mermaid
flowchart LR
    A[Người dùng yêu cầu đổi SKU] --> B[Catalog kiểm tra quyền và tính duy nhất]
    B --> C{Hợp lệ?}
    C -- Không --> D[Trả lỗi, không thay đổi]
    C -- Có --> E[Commit SKU mới + audit + version]
    E --> F[Phát sự kiện theo productId]
    F --> G[OMS giữ snapshot cũ, cập nhật tham chiếu hiện tại]
    F --> H[WMS cập nhật mapping]
    F --> I[Search index cập nhật dữ liệu đọc]
    G --> J[Đối soát độ trễ và xung đột]
    H --> J
    I --> J
```

## 18. Checklist kiểm thử hợp đồng

Đừng chỉ kiểm tra response JSON có đủ `id`, `sku` và `displayName`. Kiểm thử phải xác nhận **danh tính liên tục**, tính duy nhất, quyền và trạng thái trong hệ thống nguồn khi dữ liệu thay đổi.

| Tình huống | Điều cần chứng minh |
|---|---|
| Đổi `displayName` | `productId` và quan hệ đơn hàng không đổi; UI hiện tên mới theo cache policy. |
| Đổi SKU | ID không đổi, SKU mới hợp lệ, SKU cũ theo alias policy, sự kiện đúng version. |
| Hai sản phẩm cùng tên | Tìm kiếm có thể trả hai kết quả; lệnh ghi yêu cầu ID chính xác. |
| Hai hệ thống ngoài cùng `externalId` | Mapping theo `system/tenant` không làm lẫn dữ liệu. |
| Mã có số 0 đầu | `000845` không bị parse thành số 845; round-trip giữ nguyên chuỗi. |
| ID số vượt `2^53 - 1` | Client không làm tròn nếu hợp đồng dùng string. |
| Mã hoa/thường, Unicode, khoảng trắng | Chuẩn hóa/so sánh theo quy tắc hợp đồng; không tạo trùng ngoài ý muốn. |
| SKU mới bị hai request đồng thời cùng xin | Chỉ một request thành công trong phạm vi uniqueness. |
| Mã cũ được tra cứu khi đã đổi | Lookup/alias trả đúng thực thể hoặc trạng thái hết hiệu lực theo hợp đồng. |
| Mã từng dùng bị tái cấp | Dữ liệu lịch sử không được gắn nhầm thực thể mới. |
| Gộp hai customer | Canonical ID, alias, đơn cũ, audit và quyền được xử lý nhất quán. |
| Bản sao downstream chậm | Không mất mapping; client biết độ mới và có cách đối soát. |
| User khác tenant biết `productId` | Không đọc/ghi dữ liệu trái quyền nếu thuộc tính bị hạn chế. |
| URL có mã chứa `/` hoặc `#` | Encoding và routing không đổi tài nguyên ngoài ý muốn. |
| Response `201` bị mất | Retry cùng idempotency key không tạo thực thể trùng; có thể tra cứu kết quả. |
| Đổi mã khi `If-Match` cũ | Từ chối theo precondition, không ghi đè version mới. |
| Event đổi mã phát lại/sai thứ tự | Consumer xử lý trùng và version, không đưa mã về trạng thái cũ. |
| Tên bản địa hóa | API/UI trả đúng ngôn ngữ hoặc fallback, không dùng nhãn làm khóa. |
| Lược đồ đổi ý nghĩa `sku` | Version/contract tests bắt client có thể bị ảnh hưởng. |

### 18.1. Kiểm tra khi tích hợp qua HTTP

```bash
# Truy xuất bằng định danh canonical
curl -i -H 'Accept: application/json' \
  'https://api.example.test/v1/products/prod_01J8X4M8'

# Tra cứu mã nghiệp vụ trong đúng phạm vi API đã công bố
curl -i -H 'Accept: application/json' \
  'https://api.example.test/v1/products?sku=SKU-URBAN-500'
```

`example.test` là miền ví dụ, không phải API đang hoạt động. Trong môi trường thật, bổ sung xác thực theo chính sách và đối chiếu log/trace. Không cần dùng dữ liệu cá nhân thật để thử các trường hợp mã trùng hay ID khó đoán.

## 19. Bài tập tình huống: đồng bộ danh mục với kho và marketplace

Doanh nghiệp có Catalog, WMS và Marketplace:

- Catalog phát hành `productId` ổn định như `prod_01J8X4M8`.
- WMS dùng `externalId = "000845"` trong namespace `WMS-SEA`.
- Marketplace dùng `externalId = "845"` trong namespace `MP-VN`.
- Catalog có SKU hiện tại `SKU-BINH-500` và tên hiển thị tiếng Việt `Bình giữ nhiệt 500 ml`.
- Bộ phận sản phẩm muốn đổi SKU thành `SKU-URBAN-500` và đổi tên hiển thị thành `Bình giữ nhiệt Urban 500 ml`.
- Một số đơn cũ đã được ghi khi SKU cũ còn hiệu lực.
- Một nhân viên đề nghị dùng `displayName` làm khóa đồng bộ vì người mua dễ đọc.
- Một service khác đề nghị chuyển toàn bộ `externalId` sang số nguyên để “đỡ tốn dung lượng”.

**Câu hỏi:**

1. Chỉ ra định danh canonical, mã nghiệp vụ, external references và giá trị hiển thị; chúng có cùng phạm vi duy nhất không?
2. Vì sao hai đề nghị dùng `displayName` và ép `externalId` thành số đều nguy hiểm?
3. Thiết kế một representation ProductResponse và schema mapping giữa Catalog với WMS/Marketplace.
4. Khi đổi SKU, sự kiện nên chứa những trường nào để downstream cập nhật đúng sản phẩm?
5. Đơn lịch sử nên giữ SKU/tên lúc mua, dùng tên hiện tại, hay cả hai? Giải thích theo yêu cầu nghiệp vụ.
6. Khi một event cũ `version=11` đến sau `version=12`, consumer nên làm gì?
7. Nếu hai người cùng xin SKU mới giống nhau, cơ chế nào bảo đảm tính duy nhất?
8. Nếu một ngày Catalog phải gộp hai product ID, API nên làm gì với URI và mapping cũ?
9. Những kiểm thử bảo mật nào cần có khi tra cứu sản phẩm theo mã từ hai tenant khác nhau?

**Gợi ý giải quyết:**

- **(1)** `productId` là định danh Catalog; `sku` là mã hàng nghiệp vụ; `displayName` là nhãn; external references phải gắn `system`/`tenant`. Mỗi trường có phạm vi và vòng đời riêng.
- **(2)** Tên có thể trùng, đổi và dịch; `"000845"` chuyển thành số 845 làm mất số 0 và có thể tạo xung đột với mã ở namespace khác.
- **(3)** Dùng `id`/`productId` canonical, `sku`, `displayName`, và danh sách `externalReferences: [{system, tenantId, externalId}]`. Schema mô tả uniqueness và vòng đời trong hợp đồng; backend thực thi các ràng buộc.
- **(4)** Event gồm `eventId`, `productId`, `version`, `oldSku`, `newSku`, thời điểm và nguồn phát; consumer xử lý trùng và thứ tự.
- **(5)** Lưu snapshot `skuAtPurchase` và `nameAtPurchase` để bảo vệ lịch sử; có thể hiển thị thêm tên hiện tại theo nhu cầu rõ ràng.
- **(6)** Không dùng event cũ ghi đè version mới; bỏ qua hoặc đối soát theo chính sách ordering/version.
- **(7)** Unique constraint hoặc cơ chế transaction phù hợp tại nguồn có thẩm quyền, kết hợp lỗi `409` và kiểm tra điều kiện đồng thời.
- **(8)** Quy định canonical ID, alias/tombstone/redirect, audit và di chuyển quan hệ theo đúng nghiệp vụ; không gộp chỉ vì tên giống nhau.
- **(9)** Kiểm tra quyền theo tenant trên cả lookup và canonical URI; không dùng ID khó đoán làm bằng chứng quyền và không làm rò mapping đối tác khác.

**Bài tập mở rộng:** Lập ma trận gồm `tên trường – mục đích – nguồn phát hành – phạm vi duy nhất – có thể thay đổi – có thể tái sử dụng – cách đồng bộ – cách kiểm thử` cho `productId`, `sku`, `displayName`, `externalId`, `orderNumber` và `idempotencyKey`.

## 20. Ghi nhớ

**Định danh, mã nghiệp vụ và nhãn hiển thị không thể thay thế nhau chỉ vì đều có kiểu `string`.** Định danh dùng để giữ quan hệ tham chiếu ổn định; mã nghiệp vụ có chính sách duy nhất, hiệu lực và khả năng đổi riêng; tên/nhãn phục vụ người dùng, có thể trùng, đổi hoặc được bản địa hóa.

Một API tích hợp bền vững cần công bố **định danh gì, do ai cấp, duy nhất trong phạm vi nào, có đổi/tái dùng được không và điều gì xảy ra với tham chiếu cũ**. Khi tích hợp nhiều hệ thống, lưu external ID kèm namespace, giữ snapshot lịch sử khi cần, xử lý sự kiện đổi mã có version, bảo vệ phân quyền và tránh giả định timeout nghĩa request chưa được thực hiện. Thiết kế những quy tắc này trong hợp đồng schema, URI và luồng lỗi sẽ giảm phụ thuộc ngầm và giúp các hệ thống tiến hóa độc lập mà không làm sai dữ liệu.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (định danh tài nguyên, method, status và validator); [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) (URI, percent-encoding và URI reference); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) (cấu trúc và ràng buộc schema); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả hợp đồng HTTP); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (biểu diễn lỗi).
