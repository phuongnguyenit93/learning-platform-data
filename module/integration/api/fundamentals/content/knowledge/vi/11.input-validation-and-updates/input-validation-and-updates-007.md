# Chuẩn hóa dữ liệu đầu vào và nguy cơ làm thay đổi ý định của người gọi

## 1. “Dữ liệu sạch hơn” chưa chắc là “dữ liệu đúng hơn”

Một hệ thống bán hàng nhận request tạo đơn từ đối tác:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.org
Content-Type: application/json

{
  "externalOrderId": "000123",
  "couponCode": "SAVE10",
  "deliveryNote": "  Để tại quầy lễ tân  ",
  "quantity": 1
}
```

Một lập trình viên viết hàm “chuẩn hóa mọi dữ liệu” trước khi kiểm tra nghiệp vụ:

- Chuyển `"000123"` thành số `123` vì trông như số.
- Chuyển mọi chuỗi thành chữ thường: `"SAVE10"` → `"save10"`.
- Cắt khoảng trắng ở đầu và cuối mọi chuỗi.
- Biến chuỗi rỗng và `null` thành giá trị mặc định.

Mỗi thao tác có thể được thực hiện với ý định cải thiện chất lượng dữ liệu, nhưng chúng **không tự động bảo toàn ý định của phía gọi**. `"000123"` có thể là mã đơn khác `"123"`; mã ưu đãi có thể phân biệt chữ hoa/chữ thường; khoảng trắng trong ghi chú có thể do người dùng cố ý nhập; còn `null` có thể yêu cầu xóa một trường trong thao tác cập nhật.

**Chuẩn hóa dữ liệu đầu vào (*input normalization*) là một quyết định của hợp đồng API, không chỉ là thủ thuật xử lý chuỗi.** Nếu việc chuyển đổi làm thay đổi tài nguyên, số tiền, điều kiện lọc, định danh, quyền truy cập hoặc ý nghĩa cập nhật, nó có thể gây lỗi tích hợp dù request vẫn trả HTTP `200` hay `201`.

Trong chương **Tiếp nhận đầu vào, kiểm tra hợp lệ và cập nhật** của module `INTEGRATION_API_FUNDAMENTALS`, chúng ta sẽ học cách phân biệt **kiểm tra hợp lệ**, **chuẩn hóa**, **chuyển kiểu**, **làm sạch**, **mã hóa** và **quy tắc nghiệp vụ**; sau đó xây dựng quy trình tiếp nhận API vừa an toàn, vừa không tự ý sửa yêu cầu của consumer.

## 2. Phân biệt các thao tác dễ bị gọi chung là “sanitize”

| Thao tác | Mục tiêu | Ví dụ | Rủi ro khi áp dụng thiếu hợp đồng |
| --- | --- | --- | --- |
| **Parsing (phân tích cú pháp)** | Giải mã thông điệp theo media type thành dữ liệu có cấu trúc. | Byte JSON → object có `quantity: 1`. | Parser khác nhau khi key trùng, number lớn hoặc encoding sai. |
| **Validation (kiểm tra hợp lệ)** | Xác định đầu vào có đúng kiểu, phạm vi, ràng buộc và quyền không. | `quantity` phải là integer từ 1 đến 100. | Chỉ kiểm tra định dạng mà quên logic nghiệp vụ hoặc tenant. |
| **Normalization (chuẩn hóa)** | Đưa các cách biểu diễn **được hợp đồng coi là tương đương** về cùng dạng. | Tên người dùng *được quy định không phân biệt hoa/thường* → canonical key. | Hai giá trị vốn khác nhau bị gộp thành một. |
| **Canonicalization (chuẩn tắc hóa)** | Tạo biểu diễn chuẩn để so sánh, định danh hoặc ký số theo quy tắc cụ thể. | Canonical key cho email/domain hoặc JSON theo đặc tả ký. | Sai lệch chữ ký, nhầm cache key hoặc va chạm định danh. |
| **Type coercion (ép kiểu)** | Đổi từ kiểu này sang kiểu khác. | `"1"` → `1`. | Đổi mã định danh thành số, mất số 0 đầu, sai độ chính xác. |
| **Sanitization (làm sạch)** | Loại hoặc thay dữ liệu được xem là không mong muốn theo chính sách. | Loại ký tự điều khiển bị cấm khỏi field hiển thị. | Làm mất nội dung có chủ đích hoặc che lỗi đầu vào. |
| **Encoding/escaping (mã hóa theo ngữ cảnh)** | Biểu diễn dữ liệu an toàn cho đích sử dụng. | Encode một path segment; escape text khi đưa vào HTML. | Nhầm encoding với chuẩn hóa; double-encode/double-decode. |
| **Business transformation** | Áp dụng quy tắc miền nghiệp vụ đã được định nghĩa. | Chuyển giá từ đơn vị nhỏ nhất sang định dạng lưu trữ. | Tính sai tiền hoặc tự quyết định thay consumer. |

Một quy tắc hữu ích:

> Chỉ được chuẩn hóa tự động khi hợp đồng đã xác định rõ các giá trị đầu vào **tương đương về ngữ nghĩa**. Nếu không chắc, hãy giữ nguyên, kiểm tra và từ chối khi cần — đừng âm thầm “sửa hộ” consumer.

### 2.1. Chuẩn hóa khác với xác thực và phân quyền

Giả sử API nhận `customerId: "C-001"`. Dù client đưa mã về đúng chữ hoa hay server chuẩn hóa thành một lookup key, server vẫn phải kiểm tra **caller có quyền truy cập khách C-001 hay không**. Không có phép chuẩn hóa nào thay thế authentication, authorization hoặc object-level access control.

Tương tự, việc xóa dấu nháy đơn khỏi tên khách hàng không phải cách chống SQL injection; hãy sử dụng **parameterized queries**. Việc xóa ký tự `<` và `>` khỏi văn bản không phải chiến lược XSS đầy đủ; hãy **encode ở nơi xuất dữ liệu theo ngữ cảnh HTML/attribute/URL/script tương ứng**, kết hợp chính sách render phù hợp.

## 3. Hợp đồng phải quyết định từng field có được biến đổi hay không

Không nên viết một bộ lọc “trim/lowercase/replace null” dùng chung cho mọi field. Quy tắc phải theo **ý nghĩa của field**.

| Field | Đầu vào minh họa | Quyết định hợp đồng có thể hợp lý | Vì sao |
| --- | --- | --- | --- |
| `externalOrderId` | `"000123"` | Giữ nguyên chuỗi; validate độ dài và ký tự được phép. | Số 0 đầu có thể là phần của định danh. |
| `displayName` | `"  Nguyễn An  "` | Có thể trim nếu UI/API nói rõ; hoặc giữ nguyên trong tên pháp lý. | Khoảng trắng có thể là lỗi nhập nhưng cũng có thể là dữ liệu gốc. |
| `username` | `"Alice_09"` | Chỉ lowercase nếu định danh được thiết kế case-insensitive. | Quy tắc uniqueness và đăng nhập phải nhất quán. |
| `couponCode` | `"SAVE10"` | Không đổi case trừ khi mã coupon được công bố case-insensitive. | Có thể dẫn đến áp dụng sai ưu đãi. |
| `postalCode` | `"00123"` | Giữ dạng string. | Không phải phép đo số học; số 0 đầu có ý nghĩa. |
| `amountMinor` | `125000` | Integer, đơn vị tiền tệ được quy định. | Không tự làm tròn số thập phân thành tiền khác. |
| `quantity` | `1` | Integer, không tự nhận `"1"` trừ khi có compatibility rule. | Ép kiểu có thể che lỗi consumer. |
| `occurredAt` | `"2026-11-27T15:20:00+07:00"` | Parse thành instant nhưng lưu nguồn/offset nếu cần. | Chuyển UTC có thể đúng về thời điểm nhưng làm mất thông tin gốc. |
| `shippingNote` | `"Không gọi điện"` | Giữ nội dung, giới hạn kích thước và xử lý an toàn lúc hiển thị. | Text tự do không phải định danh để fold case/loại dấu. |
| `tags` | `["vip","new","vip"]` | Giữ thứ tự/trùng hoặc deduplicate **theo mô hình tài nguyên được công bố**. | Array có thể là list, không nhất thiết là set. |

Định nghĩa schema có thể nêu loại dữ liệu, nhưng **không đủ nói hết quy tắc chuẩn hóa**. API nên ghi tường minh: “Trường này phân biệt hoa/thường”, “Trường này được trim đầu/cuối”, “Số điện thoại được trả về dạng E.164”, “Client không được gửi giá trị null”, hoặc “null xóa thuộc tính trong JSON Merge Patch”.

## 4. Quy trình tiếp nhận: giữ ranh giới biến đổi rõ ràng

Một mô hình xử lý gợi ý:

```mermaid
flowchart TD
    A["Byte request + HTTP metadata"] --> B["Giới hạn kích thước, media type, encoding"]
    B --> C["Xác minh chữ ký trên biểu diễn được quy ước"]
    C --> D["Parse và kiểm tra cấu trúc ban đầu"]
    D --> E["Kiểm tra từng field và chọn normalization rule theo contract"]
    E --> F["Kiểm tra trên biểu diễn đã chuẩn hóa: range, collision, ownership"]
    F --> G["Authentication / authorization và quy tắc nghiệp vụ"]
    G --> H["Transaction + persistence + side effects"]
    H --> I["Response thể hiện giá trị canonical và kết quả rõ ràng"]
```

Sơ đồ thể hiện **các kiểm soát logic**, không bắt buộc thứ tự duy nhất cho mọi kiến trúc. Chẳng hạn authentication có thể thực hiện ở gateway **trước** parsing body, nhưng object-level authorization cần identity đã xác thực **và** resource ID đã được giải nghĩa đúng. Với chữ ký, phải xác minh trên **đúng biểu diễn được giao thức ký quy định** trước khi một phép biến đổi làm mất dữ liệu cần để kiểm tra chữ ký.

Những nguyên tắc cần giữ:

1. **Giới hạn sớm:** kích thước body, nesting depth, số phần tử, số chữ số và thời gian parse trước khi xử lý dữ liệu tùy ý.
2. **Decode một cách nhất quán:** tránh mỗi tầng gateway/app lại percent-decode hoặc Unicode-convert theo cách khác.
3. **Không sửa mù quáng:** mọi normalization rule phải theo field và được công bố.
4. **Validate giá trị cuối:** nếu có canonicalization, kiểm tra format, độ dài, uniqueness và quyền **trên biểu diễn được dùng thực sự để truy vấn/lưu trữ**.
5. **Bảo tồn nguồn cần thiết:** giữ original value/provenance khi yêu cầu audit, đối soát hoặc giải quyết tranh chấp; kiểm soát việc lưu dữ liệu nhạy cảm.
6. **Phản hồi minh bạch:** trả giá trị đã được chấp nhận hoặc canonical value để consumer biết server đã làm gì.
7. **Không che lỗi:** phép sửa tự động không được biến request sai thành tác động nghiệp vụ bất ngờ.

### 4.1. “Validate rồi normalize” hay “normalize rồi validate”?

Đây không phải lựa chọn nhị phân. Một pipeline an toàn thường có **hai lớp kiểm tra**:

- **Trước chuẩn hóa:** xác minh media type, cấu trúc JSON, kiểu dữ liệu, giới hạn kích thước và các điều kiện không được phép biến đổi.
- **Sau chuẩn hóa được cho phép:** xác minh constraints trên giá trị canonical, tính duy nhất, quyền, số tiền, định dạng thực sự sẽ lưu và sự phù hợp nghiệp vụ.

Ví dụ username giới hạn 32 ký tự: nếu áp dụng Unicode normalization hoặc case folding, độ dài có thể thay đổi; cần định nghĩa độ dài đếm theo đơn vị nào và kiểm tra **sau bước transform được phép**. Với mã định danh không cho phép biến đổi, kiểm tra nguyên văn và từ chối nếu không khớp.

## 5. Unicode, dấu tiếng Việt và chuẩn hóa văn bản

Hai chuỗi **nhìn giống nhau** không nhất thiết có cùng chuỗi code point. Ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc chuỗi ký tự cơ sở cộng dấu kết hợp. Unicode cung cấp nhiều dạng chuẩn hóa như **NFC**, **NFD**, **NFKC** và **NFKD**.

```javascript
const a = "é";                 // Ký tự dựng sẵn
const b = "e" + "\u0301";      // e + dấu sắc kết hợp
console.log(a === b);          // false trước khi normalize
console.log(a.normalize("NFC") === b.normalize("NFC")); // true
```

Đoạn code cho thấy sự khác biệt **biểu diễn Unicode**, không chứng minh mọi field cần tự động NFC. Với field dùng để tìm kiếm hoặc so khớp tên, NFC có thể hợp lý khi các bên đã thống nhất. Với dữ liệu gốc cần kiểm toán hoặc chữ ký byte, chuyển đổi có thể làm mất biểu diễn ban đầu và khiến việc đối chiếu không còn nguyên vẹn.

### 5.1. NFC khác NFKC

- **NFC** chuẩn hóa theo tương đương canonical; thường phù hợp hơn khi mục tiêu là nhất quán biểu diễn văn bản mà không chủ đích gộp các ký tự tương thích.
- **NFKC** còn gộp một số ký tự *compatibility* có thể khác ý nghĩa trong bối cảnh nhất định, chẳng hạn ký tự toàn chiều rộng hoặc một số kiểu số/ký hiệu.
- **NFD/NFKD** phân rã các thành phần Unicode; không đồng nghĩa với “loại bỏ dấu tiếng Việt”.

Không dùng NFKC toàn hệ thống một cách mặc định cho mã sản phẩm, mật khẩu, tên pháp lý hoặc nội dung được ký số. Nếu muốn gộp các ký tự tương đương để so sánh identifier, contract phải chỉ rõ **quy tắc chính xác, phạm vi áp dụng và xử lý collision**.

### 5.2. Không được tự xóa dấu và đổi nghĩa tên người

`"Đặng"`, `"Dang"` và `"Dáng"` không phải những giá trị có thể coi là đồng nhất chỉ vì một ứng dụng muốn tìm kiếm dễ hơn. Một hệ thống có thể tạo **search index không dấu** để hỗ trợ tìm gần đúng, nhưng vẫn phải lưu và hiển thị tên gốc chính xác.

Một kiến trúc hữu ích là tách:

```text
displayName:       "Đặng Ngọc Ánh"      (giá trị gốc/được xác nhận)
searchNameKey:     "dang ngoc anh"      (chỉ là khóa tìm kiếm theo policy)
customerId:        "cus_81a"           (định danh chính, không dựa vào tên)
```

Khóa tìm kiếm có thể tạo **nhiều kết quả trùng**, vì vậy không được dùng nó làm căn cứ duy nhất cho xác thực danh tính hoặc gán quyền.

### 5.3. Trim và khoảng trắng

Các loại khoảng trắng không chỉ có ASCII space. Dữ liệu có thể chứa tab, newline, non-breaking space và các ký tự Unicode có tính chất gần giống khoảng trắng. Hàm `trim()` của mỗi nền tảng có quy tắc cụ thể; “trim ở mọi phía” có thể:

- Làm mất dấu thụt đầu dòng trong note nhiều dòng.
- Làm thay đổi một chuỗi khóa, chữ ký hoặc mã kết nối.
- Biến `"   "` thành chuỗi rỗng, khác với trường không được gửi.
- Gây khác biệt giữa client, gateway và database nếu dùng các tập ký tự khác nhau.

Đối với field như `firstName`, hệ thống có thể công bố trim khoảng trắng đầu/cuối; đối với văn bản tự do, bảo tồn nội dung thường phù hợp hơn. Nếu có chuẩn hóa whitespace bên trong, cần đặc tả có gộp nhiều khoảng trắng, newline hoặc tab không.

### 5.4. Độ dài ký tự không chỉ là số byte

`maxLength: 50` cần được hiểu phù hợp với schema/tooling và nhu cầu sản phẩm. UTF-8 byte count, số Unicode code points, UTF-16 code units và **grapheme clusters** có thể khác nhau. Không dùng byte count như “số chữ cái người dùng nhìn thấy” mà không nêu lý do.

Giới hạn byte cho hạ tầng và giới hạn ký tự hiển thị cho trải nghiệm người dùng là **hai ràng buộc khác nhau**; có thể cần kiểm tra cả hai.

## 6. Case folding: username, email, mã giảm giá và identifier

Một thay đổi tưởng vô hại:

```text
Input:       "Alice_09"
Normalized:  "alice_09"
```

Nó chỉ hợp lệ khi API **cam kết username không phân biệt chữ hoa/chữ thường**. Nếu hai tài khoản `Alice_09` và `alice_09` đã tồn tại trong hệ thống cũ, áp dụng lowercase mới có thể làm chúng **va chạm định danh**, khiến login trỏ sai người.

### 6.1. Case-insensitive không đồng nghĩa luôn gọi toLowerCase()

Case folding Unicode và quy tắc theo locale có thể phức tạp. Một số ngôn ngữ có cách biến đổi chữ hoa/thường đặc biệt, ví dụ chữ I trong tiếng Thổ Nhĩ Kỳ. Một API identifier cần:

1. Định nghĩa tập ký tự được chấp nhận.
2. Định nghĩa locale hoặc thuật toán so khớp **ổn định và thống nhất** giữa các hệ thống.
3. Xác định canonical form nào dùng cho uniqueness, routing và authorization.
4. Kiểm tra collision trước migration và dưới concurrency.

Với identifier kỹ thuật đơn giản, có thể chọn alphabet ASCII rõ ràng và quy tắc case cụ thể để giảm nhập nhằng. Nhưng không vì thế mà áp dụng quy tắc ASCII cho **tên người** hoặc nội dung tự do.

### 6.2. Email cần chính sách riêng

Tên miền email vận hành theo quy tắc DNS vốn không phân biệt hoa/thường, nhưng phần **local-part** của địa chỉ email có thể có ngữ nghĩa khác theo provider; không có một quy tắc xóa dấu chấm, xóa hậu tố `+tag` hoặc lowercase toàn bộ local-part áp dụng an toàn cho mọi nhà cung cấp.

Ví dụ:

```text
User.Name+news@example.org
username@example.org
```

Không tự coi hai địa chỉ trên là cùng một hòm thư. Nếu API dùng email làm định danh tài khoản, cần chính sách uniqueness, xác minh sở hữu email và cơ chế account recovery, không dựa chỉ vào một hàm canonicalization đoán theo nhà cung cấp.

### 6.3. Mã ưu đãi có thể phân biệt case

`SAVE10` và `save10` có thể là hai mã riêng hoặc một mã theo hợp đồng. Nếu một hệ thống dự định mã phân biệt case nhưng service khác tự uppercase trước khi tra, API có thể áp dụng **sai chương trình khuyến mãi**.

Để tránh, ghi rõ:

```text
couponCode:
  type: string
  matching: case-sensitive
  whitespace: exact
  normalization: none
```

Đây là **mô tả quy tắc minh họa, không phải keyword chuẩn của JSON Schema/OpenAPI**. Khi đưa vào OpenAPI, đặt trong `description` hoặc một extension tự định nghĩa, đồng thời thực thi trong logic thực tế.

## 7. Mã định danh và dữ liệu “trông như số”

`"000123"` và `123` thuộc hai kiểu khác nhau. Nếu field là **identifier**, thêm số 0 ở đầu, dấu gạch nối, chữ hoa/thường hoặc độ dài cố định có thể mang nghĩa.

| Field | Ví dụ | Xử lý phù hợp |
| --- | --- | --- |
| Mã đơn đối tác | `"000123"` | String; giữ nguyên khi scope/format cho phép. |
| Mã bưu điện | `"00123"` | String; không chuyển sang số. |
| Số thẻ thành viên | `"00004567"` | String; không tính toán số học. |
| Số lượng hàng | `3` | Integer; kiểm tra miền giá trị và đơn vị. |
| Giá tiền theo đơn vị nhỏ nhất | `125000` | Integer hoặc decimal type được công bố, không xem là ID. |
| Giá trị boolean | `true` | Boolean; không tự chuyển từ `"yes"`, `"false"`, `1` nếu không được hỗ trợ. |

### 7.1. JSON number có giới hạn đối với một số runtime

JSON phân biệt string và number, nhưng một số môi trường (như JavaScript `Number`) không biểu diễn chính xác mọi số nguyên lớn. Với ID 18 chữ số, chuyển `"9007199254740993"` sang Number trong JavaScript có thể mất độ chính xác.

Nếu ID có thể lớn vượt giới hạn safe integer của client, nên công bố **ID là string** và kiểm tra dài/ký tự phù hợp. Nếu API chọn truyền số nguyên rất lớn, phải bảo đảm consumer có cách parse chính xác đã được thống nhất.

### 7.2. Tiền, đơn vị và làm tròn

Yêu cầu thanh toán:

```json
{"amountMinor":125001,"currency":"VND"}
```

Nếu hợp đồng nói `amountMinor` là integer theo một đơn vị được xác định, server **không** được âm thầm chuyển `125001` thành `125000` “cho tròn”. Tương tự, nếu API cho phép decimal:

```json
{"unitPrice":"1.005","currency":"USD"}
```

Server phải công bố scale, đơn vị, rounding mode, phạm vi và thời điểm làm tròn. Việc tự làm tròn `1.005` thành `1.01` hoặc `1.00` không có policy có thể thay đổi tổng tiền, thuế hoặc kết quả đối soát.

**Nguyên tắc:** số tiền là **dữ liệu nghiệp vụ có ngữ nghĩa**, không phải chuỗi cần “làm sạch”. Ưu tiên kiểu decimal chính xác hoặc đơn vị nguyên theo contract, tránh dựa vào floating-point nhị phân khi cần tính tiền chính xác.

## 8. Ngày giờ: UTC là biểu diễn, không phải toàn bộ ý nghĩa

Với một mốc thời gian (*instant*):

```json
{
  "clientOccurredAt":"2026-11-27T15:20:00+07:00",
  "serverReceivedAt":"2026-11-27T08:32:03Z"
}
```

Chuỗi `2026-11-27T15:20:00+07:00` tương ứng instant `2026-11-27T08:20:00Z`. Chuyển đổi sang UTC có thể đúng về mặt mốc thời gian, nhưng **không nên tự xóa thông tin offset/zone gốc** nếu nghiệp vụ hoặc audit cần biết client đã cung cấp gì.

Đặc biệt phải phân biệt:

- **Instant**: một thời điểm trên dòng thời gian; có thể biểu diễn bằng RFC 3339 có offset hoặc UTC.
- **Local date**: ngày sinh, ngày giao dự kiến, ngày bắt đầu hợp đồng theo lịch địa phương; không nhất thiết biểu diễn bằng một UTC timestamp.
- **Local time + time zone**: lịch “09:00 mỗi ngày tại địa phương” cần vùng thời gian IANA và quy tắc đổi giờ theo mùa ở nơi áp dụng.
- **Event time từ client** so với **server received/processed time**: có thể khác nhau vì offline và lệch đồng hồ, không được gộp một cách mặc định.

Một lỗi thường gặp là lấy `"2026-11-27"` (ngày địa phương) ép thành `"2026-11-27T00:00:00Z"` khi contract không nói timezone. Với người dùng ở vùng âm UTC, hiển thị lại có thể thành ngày **26/11**, thay đổi ý định chọn ngày.

### 8.1. Timestamp vô nghĩa nếu thiếu nguồn và policy

Không tự thay timestamp client sai hoặc quá cũ bằng `now()`. Hãy validate sai lệch đồng hồ, độ trễ offline và giới hạn thời gian theo nghiệp vụ; khi phù hợp lưu cả `clientOccurredAt` và `serverReceivedAt`. Một ngày do người dùng nhập có thể cần kiểm tra quyền sửa/hồi tố, không thể chỉ xác minh chuỗi parse được.

## 9. Vắng mặt, null, chuỗi rỗng và giá trị mặc định

Một hợp đồng JSON có thể gặp:

```json
{}
```

```json
{"phone":null}
```

```json
{"phone":""}
```

```json
{"phone":" "}
```

Đây là **bốn tình huống khác nhau**. Không nên biến chúng thành một “giá trị trống” rồi tự áp default.

| Giá trị | Ý nghĩa có thể có | Rủi ro nếu tự chuẩn hóa |
| --- | --- | --- |
| Field vắng mặt | Client không cung cấp/không muốn cập nhật. | Gán default có thể ghi đè giá trị hiện có. |
| `null` | “Không có giá trị”, “muốn xóa”, hoặc giá trị nullable theo contract. | Xóa trường ngoài ý muốn hoặc lẫn với “không cập nhật”. |
| `""` | String hợp lệ có độ dài 0, nếu schema cho phép. | Chuyển sang null làm mất phân biệt. |
| `" "` | Một chuỗi chứa whitespace. | Trim thành rỗng dù người dùng có thể muốn giữ. |
| `0` | Một số bằng 0. | Logic kiểu “falsy thì lấy default” thay bằng số khác. |
| `false` | Boolean false. | Logic kiểu “falsy thì true” làm đảo ý định. |
| `[]` | Collection rỗng có chủ đích. | Bỏ qua thay đổi hoặc suy thành “không có input”. |

### 9.1. Sai lầm với phép lấy default dựa trên truthy/falsy

```javascript
const input = { quantity: 0, notify: false, nickname: "" };

const wrongQuantity = input.quantity || 1;       // 1: đã đổi giá trị 0
const wrongNotify = input.notify || true;        // true: đã đổi false
const wrongNickname = input.nickname || "guest"; // "guest": đã đổi chuỗi rỗng

// Dùng kiểm tra presence, nullability và validation theo contract.
const quantity = Object.hasOwn(input, "quantity")
  ? input.quantity : undefined;
```

`??` giải quyết một số trường hợp do `||` coi `0` hoặc `false` là falsy, nhưng `??` **vẫn gộp null và undefined**. Nếu `null` và “field vắng mặt” có ý nghĩa khác nhau, phải kiểm tra sự hiện diện bằng một cơ chế tương ứng với parser/language.

### 9.2. Giá trị mặc định phải có nghĩa nghiệp vụ rõ

Với thao tác tạo tài nguyên, server có thể đặt mặc định `status="draft"` nếu client không gửi. Nhưng nếu request chủ động gửi `status:null`, việc mặc nhiên biến nó thành `"draft"` có thể che lỗi hoặc làm sai ý định. Contract cần quy định default chỉ áp dụng **khi field vắng mặt**, hay cả khi null, và liệu client có được gửi field đó hay không.

## 10. Đặc biệt nguy hiểm trong cập nhật một phần: PATCH

Ở thao tác cập nhật, “chuẩn hóa” có thể vô tình đổi **hành động**.

### 10.1. JSON Merge Patch: null có ngữ nghĩa xóa thành viên

Với `Content-Type: application/merge-patch+json` theo RFC 7396, một patch:

```http
PATCH /v1/customers/C-19 HTTP/1.1
Host: api.example.org
Content-Type: application/merge-patch+json
If-Match: "customer-v7"

{"phone":null}
```

Theo ngữ nghĩa merge patch trên object, `phone: null` yêu cầu **loại bỏ thành viên** `phone` trong target object. Nếu middleware “chuẩn hóa” xóa tất cả field có null trước khi xử lý, request trở thành `{}` và **không còn yêu cầu xóa số điện thoại**. Nếu middleware đổi null thành chuỗi rỗng, nó lại trở thành hành động **đặt phone = ""** (khi schema cho phép).

Ngược lại:

```http
PATCH /v1/customers/C-19 HTTP/1.1
Content-Type: application/merge-patch+json

{}
```

Đối với target object, patch rỗng thường không yêu cầu thay đổi member nào. Vì vậy, **vắng mặt khác null** là một phần của semantics, không chỉ khác biệt về dữ liệu.

**Lưu ý:** JSON Merge Patch không phù hợp để biểu đạt “đặt một thuộc tính của object thành giá trị null” theo cách đơn giản, vì null là tín hiệu xóa member. Nếu domain cần phân biệt cập nhật thành null với xóa member, phải thiết kế media type/operation khác, ví dụ JSON Patch.

### 10.2. JSON Patch: operation và giá trị phải được giữ nguyên

Với `Content-Type: application/json-patch+json` theo RFC 6902:

```http
PATCH /v1/customers/C-19 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/phone","value":null}
]
```

Ở đây `replace` đặt **giá trị thành JSON null** nếu path hợp lệ, khác với:

```json
[
  {"op":"remove","path":"/phone"}
]
```

Hai operation không được “chuẩn hóa” thành một. Với JSON Patch, thứ tự operations có ý nghĩa; không tự sắp xếp mảng patch theo đường dẫn hoặc loại bỏ operation trùng chỉ vì muốn “gọn dữ liệu”.

### 10.3. PUT cũng có rủi ro từ việc thêm default

PUT hướng đến tạo/thay thế trạng thái của target resource theo representation. Nếu client gửi một object với các trường đã chọn mà server âm thầm thêm hoặc đổi default theo phiên bản mới, việc PUT lặp có thể làm mất thuộc tính hiện có hoặc tạo side effect không dự kiến.

Provider phải công bố phần representation nào được PUT thay thế, field server-owned nào không được client ghi, required fields và quy tắc default. Với cập nhật đồng thời, cân nhắc `ETag`/`If-Match` để tránh lost update; đây là vấn đề khác với phép chuẩn hóa text.

## 11. URL, path, query và nguy cơ chuẩn hóa ở nhiều tầng

HTTP request đi qua browser, proxy, CDN, gateway, router và ứng dụng. Mỗi tầng có thể xử lý percent-encoding, dấu `/`, dấu `.`, dấu `?` hoặc Unicode khác nhau.

Giả sử một API có:

```text
GET /v1/files/{fileId}
```

Client gửi:

```text
/v1/files/A%2FB
```

`%2F` biểu diễn ký tự slash được percent-encode. Nếu một tầng decode thành `/v1/files/A/B` trước khi định tuyến, router có thể hiểu thành **hai path segments** thay vì một file ID. Khi gateway và backend có quy tắc khác nhau, client có thể truy cập nhầm tài nguyên hoặc vượt qua kiểm tra bảo mật.

### 11.1. Decode đúng một lần ở đúng lớp đã định nghĩa

- Không tự gọi URL decode nhiều lần lên một giá trị đã được framework/router decode.
- Không nối chuỗi input thô vào URI; dùng API encode **một path segment** hoặc query parameter đúng ngữ cảnh.
- Không dựa vào việc “đã sanitize ở gateway” nếu backend còn có thể decode/normalize khác đi.
- Với dấu `..`, encoded slash, encoded percent và Unicode, kiểm tra sự nhất quán của đường đi công khai đến downstream.
- Nếu cần cấm ký tự đặc biệt trong ID, chọn alphabet ID rõ ràng và **từ chối** đầu vào ngoài phạm vi thay vì cố sửa thành một ID khác.

```javascript
const fileId = "A/B";
const url = "/v1/files/" + encodeURIComponent(fileId);
console.log(url); // /v1/files/A%2FB
```

Kết quả trên chỉ nói client đã encode đúng một path segment theo JavaScript; **không bảo đảm** gateway/server chấp nhận encoded slash. Đây phải là yêu cầu được kiểm thử trên đường đi thực tế.

### 11.2. Query parameter trùng và khác thứ tự

```text
GET /v1/products?tag=red&tag=blue
GET /v1/products?tag=blue&tag=red
GET /v1/products?tag=red,blue
```

Ba request có thể mang nghĩa khác nhau. Một số framework lấy giá trị đầu, giá trị cuối hoặc danh sách khi tên query bị lặp. Nếu signature/cache/routing đọc tham số theo một cách còn ứng dụng xử lý theo cách khác, nguy cơ **bypass hoặc cache poisoning** có thể xuất hiện.

Hợp đồng cần xác định rõ tên nào được lặp, thứ tự có ý nghĩa không, định dạng array ra sao và cách từ chối input nhập nhằng. Không tự sort query hay gộp giá trị mà chưa biết semantics; nhất là với các request được ký.

### 11.3. Chuẩn hóa URL không tự giải quyết SSRF/path traversal

Chuẩn hóa path hoặc hostname không thay thế việc kiểm tra endpoint được phép truy cập, DNS/redirect và IP thực tế khi server gọi URL do client cung cấp. Với SSRF, cần chính sách egress, allowlist phù hợp, kiểm tra URL sau canonicalization theo đúng hợp đồng và xử lý redirects/dải IP bị cấm; không chỉ so sánh chuỗi đầu vào.

Với file path, dùng cơ chế xác định đường dẫn an toàn trong thư mục được phép, không nối trực tiếp giá trị từ URL vào filesystem rồi hy vọng bước `replace("../","")` sẽ ngăn mọi đường thoát thư mục.

## 12. Chữ ký, webhook, HMAC và idempotency: không được sửa input trước khi đối chiếu

Một webhook có thể kèm chữ ký tính trên **raw request body bytes**:

```http
POST /v1/webhooks/provider HTTP/1.1
Host: api.example.org
Content-Type: application/json
X-Signature: <signature-of-raw-body>

{"eventId":"E-19","displayName":"Đặng An"}
```

Nếu middleware parse JSON, trim tên, đổi Unicode form, sắp xếp keys hoặc serialize lại JSON **trước khi xác minh**, byte sequence có thể khác và chữ ký không khớp. Ngược lại, nếu logic ký được thiết kế dựa trên một **canonical representation được đặc tả**, phải dùng **đúng thuật toán canonicalization đó** ở cả hai bên.

Đặc biệt:

1. **Signature verification:** xác minh trên dữ liệu được quy tắc ký định nghĩa — có thể là raw bytes, canonical request hoặc canonical JSON. Không tự đoán.
2. **Sau khi xác minh:** vẫn phải parse, validate, xác thực nguồn, kiểm tra quyền và business rules; chữ ký hợp lệ không biến payload thành dữ liệu đúng nghiệp vụ.
3. **Replay protection:** message hợp lệ có thể được gửi lại; dùng event ID, timestamp tolerance, nonce hoặc dedup theo contract.
4. **Audit:** nếu cần bằng chứng nguyên vẹn, giữ hash của raw bytes hoặc bản gốc với kiểm soát lưu trữ/thời hạn thích hợp, không tự lưu toàn bộ secrets vào logs.

### 12.1. Không tự xem hai payload khác nhau là cùng một yêu cầu

```json
{"externalOrderId":"000123","quantity":1}
```

và

```json
{"externalOrderId":"123","quantity":1}
```

Nếu API xem `externalOrderId` là chuỗi phân biệt số 0 đầu, đây là **hai yêu cầu khác nhau**. Một lớp “chuẩn hóa toàn bộ JSON” trước khi tính hash dedup có thể gộp sai hai business operations.

Với `Idempotency-Key`, provider phải định nghĩa namespace, TTL, xử lý **cùng key + payload khác nhau** và concurrency. Không tự quyết định hai payload tương đương chỉ vì sau một phép ép kiểu thiếu hợp đồng chúng giống nhau.

**RFC 8785 (JSON Canonicalization Scheme)** là một ví dụ đặc tả canonical JSON cho các mục đích phù hợp; nó không cho phép tự tiện Unicode-normalize các string values như một bước mặc định. Trước khi thiết kế hash/signature, phải quyết định cần đồng nhất **biểu diễn byte**, **cấu trúc JSON** hay **ý nghĩa nghiệp vụ** — đây là ba mức khác nhau.

## 13. Bảo mật: chuẩn hóa sai có thể tạo lỗi phân quyền

Một gateway nhận `/tenants/A/orders/000123`, còn ứng dụng sau gateway tự lowercase tenant và chuyển mã đơn thành số. Nếu quy tắc quyền và định danh không thống nhất, API có thể truy vấn sai bản ghi.

```mermaid
flowchart LR
    C["Caller request"] --> G["Gateway xác thực / route"]
    G --> A["API parse và normalize"]
    A --> L["Lookup / Authorization"]
    L --> DB[("Database")]
    L --> R["Response"]
```

Nguy cơ xuất hiện khi:

- Gateway kiểm tra quyền trên **giá trị thô**, backend truy vấn bằng **giá trị đã canonicalize**.
- Service A tạo uniqueness key khác Service B, khiến cùng identifier được hiểu thành hai hoặc nhiều tài nguyên.
- Cache dùng raw URL làm key còn backend trả cùng resource cho nhiều URL, hoặc ngược lại; dữ liệu nhạy cảm có thể bị cache sai theo tenant.
- Request bị decode nhiều lần, dẫn tới khác biệt đường dẫn và quyền truy cập.
- Parser chấp nhận **duplicate JSON object keys**, còn validator và business handler chọn giá trị đầu/cuối khác nhau.

### 13.1. Kiểm tra trên cùng identity được dùng để truy cập dữ liệu

Nếu hợp đồng cho phép username không phân biệt case, hãy tính một canonical key theo **cùng quy tắc** cho:

1. Uniqueness index.
2. Lookup tài khoản.
3. Xác định ownership/authorization.
4. Audit/reconciliation khi cần.

Tuy nhiên, quyền truy cập phải được quyết định bằng **identity đã xác thực** và resource có thẩm quyền, không chỉ bằng một giá trị username do client nhập. Nếu có collision hoặc không thể xác định danh tính, **từ chối và giải quyết dữ liệu**, không tùy tiện chọn một kết quả đầu tiên.

### 13.2. Dùng parameterized queries và output encoding

Ví dụ một tên khách hàng có dấu nháy `O'Connor` là giá trị hợp lệ. Đừng loại bỏ dấu nháy để “an toàn SQL” rồi lưu thành `OConnor`. Dùng prepared statements/bind parameters; tại tầng hiển thị dùng output encoding phù hợp để phòng XSS. **Bảo mật không cần đánh đổi tính toàn vẹn tên người dùng bằng việc xóa ký tự bừa bãi.**

## 14. Phát hiện collision, kiểm soát đồng thời và migration

Một API công bố username case-insensitive:

```text
displayUsername  canonicalUsername
Alice_09         alice_09
alice_09         alice_09
```

Hai giá trị đầu vào khác nhau nhưng canonical key giống nhau. Nếu cả hai cùng được tạo đồng thời, việc chỉ dùng `SELECT` để kiểm tra “chưa tồn tại” rồi `INSERT` không đủ. Cần ràng buộc **UNIQUE trên canonical key trong scope thích hợp**, transaction hoặc cơ chế tương đương.

```sql
CREATE TABLE accounts (
  id                 VARCHAR(80) PRIMARY KEY,
  tenant_id          VARCHAR(80) NOT NULL,
  display_username   VARCHAR(100) NOT NULL,
  canonical_username VARCHAR(100) NOT NULL,
  UNIQUE (tenant_id, canonical_username)
);
```

Đây là model minh họa: canonical key phải được tính đúng quy tắc đã công bố. Nếu dùng database collation để so sánh, hãy xác minh collation **thật sự tương đương** với quy tắc của ứng dụng, đặc biệt với Unicode và locale. Không giả định mọi DB/library sử dụng cùng thuật toán.

### 14.1. Thay đổi quy tắc chuẩn hóa có thể là breaking change

Provider ban đầu cho phép `A-001` và `a-001` là hai ID khác nhau, sau đó muốn đổi thành case-insensitive. Các thay đổi cần giải quyết:

- Dữ liệu cũ có những collision nào?
- URI và link đã phát hành có trở nên nhập nhằng không?
- Token/quyền/cache key có trỏ đến sai resource không?
- Client cũ có đang dựa vào việc chữ hoa/chữ thường được bảo toàn không?
- Nếu cần chuyển đổi, có mapping/alias/redirect và công bố deprecation không?

Đổi thuật toán Unicode normalization, bỏ dấu, trim hay collapse whitespace đều có thể **thay đổi ngữ nghĩa** dù JSON schema vẫn ghi `type: string`. Cần có migration, compatibility tests và kiểm toán tác động.

## 15. Thiết kế một API cụ thể: chuẩn hóa username có kiểm soát

Giả sử sản phẩm **chủ động cam kết** username là định danh ASCII không phân biệt chữ hoa/thường, cho phép ký tự `a-z`, `0-9` và underscore, dài 3–32, không chấp nhận khoảng trắng đầu/cuối. Khác với tên hiển thị, identifier này có thể có canonical form:

```http
POST /v1/accounts HTTP/1.1
Host: accounts.example.org
Content-Type: application/json

{
  "username": "Alice_09",
  "displayName": "Đặng Ngọc Ánh"
}
```

Server lưu `canonicalUsername = "alice_09"` và giữ `username = "Alice_09"` cho hiển thị nếu hợp đồng cho phép.

```http
HTTP/1.1 201 Created
Location: /v1/accounts/acc_81a
Content-Type: application/json

{
  "id": "acc_81a",
  "username": "Alice_09",
  "canonicalUsername": "alice_09",
  "displayName": "Đặng Ngọc Ánh"
}
```

### 15.1. Pseudo-code minh họa

```typescript
function canonicalizeUsername(value: unknown): string {
  if (typeof value !== "string") {
    throw validationError("USERNAME_MUST_BE_STRING");
  }

  // Không trim âm thầm: contract cấm whitespace.
  if (!/^[A-Za-z0-9_]{3,32}$/.test(value)) {
    throw validationError("USERNAME_INVALID_FORMAT");
  }

  // ASCII-only đã được kiểm tra, nên lowercasing được định nghĩa rõ.
  return value.toLowerCase();
}

async function createAccount(input: AccountInput, caller: AuthContext) {
  authorizeCreateAccount(caller);
  validateDisplayName(input.displayName);
  const key = canonicalizeUsername(input.username);

  // Storage phải enforce UNIQUE(tenantId, canonicalUsername).
  return transaction(async (tx) => {
    const account = await tx.insertAccount({
      tenantId: caller.tenantId,
      displayUsername: input.username,
      canonicalUsername: key,
      displayName: input.displayName
    });
    return account;
  });
}
```

Đây là **pseudo-code học tập**. Một triển khai thực cần bắt lỗi unique constraint, quy định response `409 Conflict` cho collision và kiểm soát số lượng request, authentication, authorization, audit. Không được lấy `tenantId` tự khai trong body làm nguồn quyền.

### 15.2. Khi nào nên từ chối thay vì tự sửa?

Theo contract ví dụ:

| Input | Kết quả đúng ý nghĩa |
| --- | --- |
| `"Alice_09"` | Hợp lệ; canonical key `alice_09`. |
| `"alice_09"` | Hợp lệ; cùng canonical key, phải kiểm tra collision. |
| `" Alice_09 "` | **Từ chối** vì whitespace ngoài alphabet; không tự trim. |
| `"Ánh"` | **Từ chối** vì identifier được giới hạn ASCII (dù display name được Unicode). |
| `"A"` | **Từ chối** vì quá ngắn. |
| `null` | **Từ chối** vì required string. |
| `123` | **Từ chối** vì sai kiểu; không đổi thành `"123"`. |

Ví dụ này không tuyên bố mọi username nên giới hạn ASCII. Nó chứng minh rằng **một quy tắc rõ, có chủ đích và được thực thi đồng bộ** tốt hơn kiểu “tự động cố làm sạch mọi chuỗi”.

## 16. Phản hồi rõ ràng khi input bị thay đổi hoặc từ chối

Không phải mọi vấn đề nên trả cùng mã:

| Tình huống | HTTP status thường phù hợp | Ý nghĩa |
| --- | --- | --- |
| JSON sai cú pháp, format không thể parse | `400 Bad Request` | Không xử lý được request như một thông điệp hợp lệ. |
| Kiểu/schema hoặc semantic validation không thỏa | `400` hoặc `422 Unprocessable Content` theo quy ước API | Client cần sửa input; dùng nhất quán. |
| Canonical key đụng với tài nguyên khác | `409 Conflict` | Xung đột với trạng thái resource hiện tại. |
| Điều kiện version `If-Match` không thỏa | `412 Precondition Failed` | Không được ghi đè tài nguyên đã thay đổi. |
| Thiếu xác thực hoặc không có quyền | `401` / `403` / `404` tùy ngữ nghĩa và chính sách | Không được tự normalize thành tài nguyên khác để qua kiểm tra. |
| Payload quá lớn | `413 Content Too Large` | Không tiếp nhận dữ liệu vượt giới hạn. |
| Không hỗ trợ media type | `415 Unsupported Media Type` | Client phải gửi đúng kiểu nội dung. |

Lỗi có thể dùng **Problem Details** theo RFC 9457:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.org/problems/invalid-username",
  "title": "Định danh không hợp lệ",
  "status": 422,
  "code": "USERNAME_INVALID_FORMAT",
  "detail": "username chỉ chấp nhận a-z, A-Z, 0-9, _ và dài 3–32 ký tự.",
  "invalidParams": [
    {"name": "username", "reason": "Không được chứa khoảng trắng."}
  ]
}
```

`code` và `invalidParams` là **extension do API tự định nghĩa**, không phải member bắt buộc của RFC 9457. API nên công bố error codes ổn định, không để client parse `detail` văn bản làm logic nghiệp vụ.

### 16.1. Khi server chủ động chuẩn hóa, hãy công bố kết quả

Nếu API cho phép chuẩn hóa phone hoặc username, response nên thể hiện **giá trị được chấp nhận** khi cần. Với thay đổi có thể gây bất ngờ, API có thể cho phép client kiểm tra trước bằng một operation validation/preview hoặc trả thông tin warnings rõ ràng. Tuy nhiên, không nên đòi mọi endpoint phải có warning schema; quan trọng là người gọi có cách **dự đoán và xác nhận** kết quả.

## 17. Mô tả quy tắc trong OpenAPI 3.1

OpenAPI có thể mô tả schema, media type, status và phần giải thích normalization. Ví dụ rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Accounts API
  version: 1.0.0
servers:
  - url: https://accounts.example.org/v1
paths:
  /accounts:
    post:
      summary: Tạo tài khoản
      description: >
        username không phân biệt hoa/thường theo quy tắc ASCII.
        Server tạo canonicalUsername bằng ASCII lowercase.
        Không trim, tự đổi kiểu hoặc bỏ dấu. Collision theo tenant
        được từ chối bằng 409.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [username, displayName]
              properties:
                username:
                  type: string
                  pattern: "^[A-Za-z0-9_]{3,32}$"
                  description: >
                    Identifier ASCII, 3–32 ký tự; server so khớp
                    không phân biệt case và giữ original display form.
                displayName:
                  type: string
                  minLength: 1
                  maxLength: 120
                  description: >
                    Tên hiển thị bằng Unicode; không xóa dấu hoặc
                    lowercase; field này không phải khóa đăng nhập.
      responses:
        "201":
          description: Tài khoản đã được tạo
          headers:
            Location:
              schema:
                type: string
        "409":
          description: Username canonical đã tồn tại trong tenant
        "422":
          description: Input không đáp ứng quy tắc xác thực
```

`pattern` và `type` giúp kiểm tra cú pháp, nhưng **không tự đảm bảo** quy tắc uniqueness, case folding, trùng dưới concurrency, object-level authorization hoặc migration. Các quy tắc này cần logic, ràng buộc dữ liệu và integration tests. Với nullable/default semantics, phải mô tả riêng cho POST/PUT/PATCH và media type — nhất là JSON Merge Patch so với JSON Patch.

## 18. Kiểm thử normalization phải kiểm cả dữ liệu và side effects

Một số test không thể bỏ qua:

| Nhóm kiểm thử | Input/giả lập | Kỳ vọng |
| --- | --- | --- |
| Giữ số 0 đầu | `externalOrderId="000123"` và `"123"` | Không gộp nếu field là case-sensitive string ID. |
| Phân biệt ký tự Unicode | Chuỗi dựng sẵn và combining marks | Theo đúng Unicode policy của field; không áp quy tắc tìm kiếm cho tên pháp lý. |
| Case collision | `"Alice_09"`, `"alice_09"` cùng tenant | Một canonical identity, ràng buộc uniqueness và lỗi rõ. |
| Case scope | Cùng username ở **tenant khác nhau** | Theo scope uniqueness được công bố; không rò dữ liệu tenant. |
| Khoảng trắng | `" Alice "`, `"Alice"` và `"Alice  Bob"` | Reject/normalize đúng field policy, không xóa nội dung tự do ngoài ý muốn. |
| Kiểu dữ liệu | `quantity:"1"`, `quantity:1`, `quantity:null` | Xử lý đúng schema, không silent coercion. |
| Giá trị falsy | `0`, `false`, `""`, `[]` | Không bị gán default nhầm. |
| Missing vs null | PATCH `{}` và `{"phone":null}` | Không cập nhật và xóa member có kết quả khác nhau với Merge Patch. |
| Patch order | JSON Patch operations theo thứ tự khác | Không tự sort/dedup; kiểm tra hiệu ứng thực. |
| Số tiền | `1.005`, số nguyên lớn, đơn vị tiền | Không sai precision hoặc làm tròn ngầm. |
| Thời gian | Offset khác nhau cho cùng instant; date-only | Không tự đổi ý nghĩa ngày địa phương thành UTC instant. |
| URL encoding | `%2F`, `%252F`, dot segments, query lặp | Gateway/backend giải nghĩa thống nhất hoặc từ chối input nhập nhằng. |
| Chữ ký | Raw body có whitespace/Unicode khác nhưng JSON parse tương đương | Verify theo đúng bytes/canonical scheme, không bỏ qua integrity. |
| Xử lý đồng thời | Hai POST cùng canonical key | Không tạo hai tài khoản tương đương do race. |
| Backward compatibility | Client cũ gửi ID dùng case khác | Thay đổi normalization không làm trỏ sai account hoặc xóa nhầm dữ liệu. |

### 18.1. Property-based và fuzz testing

Ngoài các case cố định, có thể sinh nhiều chuỗi Unicode, độ dài biên, ký tự điều khiển, số cực lớn, JSON keys trùng và chuỗi encode sâu để kiểm tra:

- **Idempotence của chính hàm normalize** theo contract: normalize(normalize(x)) = normalize(x), nếu được thiết kế như vậy.
- **Không tạo collision ngoài phạm vi đã chấp nhận:** hai ID khác nhau không bị gộp khi contract nói chúng khác.
- **Round-trip có kiểm soát:** serializing/parsing không thay dữ liệu quan trọng.
- **Tính nhất quán đa tầng:** gateway, API, database và cache sử dụng cùng quy tắc identity.
- **Không thay đổi quyền:** normalization không làm một caller truy cập resource của tenant khác.

Kiểm thử normalization **không chỉ so JSON response**; còn phải kiểm xem tài nguyên nào được tạo/cập nhật, số lượng giao dịch, idempotency key, event và audit trail có thay đổi ngoài ý định hay không.

## 19. Case study: nhập nhằng mã đơn và cập nhật số điện thoại

### 19.1. Bối cảnh

Hai hệ thống tích hợp:

- Đối tác A có `externalOrderId="000123"`.
- Đối tác B có `externalOrderId="123"`.
- Nền tảng xử lý đơn dùng `externalOrderId` làm string, với uniqueness theo `(partnerId, externalOrderId)`.

Một middleware mới tự ép `externalOrderId` thành number rồi chuyển trở lại string. Đồng thời middleware xóa mọi trường null trước khi chuyển PATCH đến ứng dụng.

### 19.2. Hậu quả

**Vấn đề 1 — Đổi định danh:** `"000123"` thành `"123"` khiến người gọi không còn nhận diện đơn theo khóa gốc. Nếu middleware còn làm mất partner scope, hệ thống có nguy cơ gắn nhầm đơn vào người khác hoặc từ chối giả vì collision.

**Vấn đề 2 — Thay đổi ý định cập nhật:** client gửi Merge Patch `{"phone":null}` để xóa số điện thoại; middleware xóa field null khiến backend nhận `{}` và không xóa gì.

**Vấn đề 3 — Che lỗi tích hợp:** API vẫn có thể trả `200` hoặc `204` vì handler xử lý request đã bị sửa, nên monitoring HTTP success trông bình thường trong khi business outcome sai.

### 19.3. Phương án khắc phục

1. Giữ `externalOrderId` theo string; validation độ dài/format, không ép số.
2. Ràng buộc partner/tenant từ danh tính đáng tin cậy và uniqueness theo scope đã cam kết.
3. Tách normalization policy theo endpoint, field và media type.
4. Xử lý JSON Merge Patch **đúng semantics**, giữ phân biệt missing và null.
5. Tăng contract tests từ client qua gateway đến database, bao gồm timeout và retry.
6. Ghi audit đủ để đối chiếu request gốc và giá trị đã chấp nhận, theo chính sách bảo vệ dữ liệu.
7. Khi khôi phục dữ liệu đã bị canonicalize sai, xác định mapping bằng business evidence; **không tự đoán** `"123"` trước đây là `"000123"` hay giá trị nào khác.

**Kết luận của tình huống:** API “sạch” về kiểu và casing chưa chắc đúng. Chất lượng tích hợp đến từ việc **giữ nghĩa**, phát hiện input sai và trả kết quả rõ ràng chứ không tự biến đổi dữ liệu nghiệp vụ.

## 20. Bài tập vận dụng

**Bài 1.** API nhận `{"externalOrderId":"000007"}`. Một middleware chuyển thành số `7`. Vì sao có thể sai dù cả hai đều “chỉ một con số”?

**Bài 2.** Hai user có `displayName` là `"Đặng An"` và `"Dang An"`. Có nên bỏ dấu tiếng Việt để gộp chúng thành một customer record không? Có thể vẫn hỗ trợ tìm kiếm không dấu như thế nào?

**Bài 3.** Một API username cho phép ASCII và không phân biệt hoa/thường. Hai request đồng thời tạo `Alice_09` và `alice_09`. Vì sao việc chỉ kiểm tra trước bằng `SELECT` là chưa đủ?

**Bài 4.** Cùng là `PATCH /customers/C-1`, hãy phân biệt:

```json
{}
```

```json
{"phone":null}
```

```json
{"phone":""}
```

Giả sử Content-Type là `application/merge-patch+json`.

**Bài 5.** Một ứng dụng dùng `quantity || 1` làm giá trị mặc định. Điều gì xảy ra khi request gửi `quantity:0`? Cách xử lý đúng?

**Bài 6.** Hai hệ thống biểu diễn cùng instant bằng `2026-11-27T15:20:00+07:00` và `2026-11-27T08:20:00Z`. Có thể chuẩn hóa về UTC không? Khi nào vẫn cần lưu offset/timezone gốc?

**Bài 7.** Một webhook có chữ ký trên raw body. Gateway parse JSON rồi sắp xếp keys trước khi verify. Rủi ro gì xảy ra?

**Bài 8.** Vì sao chuẩn hóa `/files/A%2FB` thành `/files/A/B` ở gateway có thể gây sự cố bảo mật/tương thích? Cần thống nhất điều gì giữa router và backend?

**Bài 9.** API trả `409 Conflict` khi canonical username đụng key đã tồn tại. Consumer có nên cứ retry lại cùng username không? Nếu muốn đổi quy tắc chuẩn hóa để cho phép tên mới, phải kiểm tra gì?

**Bài 10.** Một dịch vụ tự động chuyển tất cả input có giá trị `null` thành field không xuất hiện. Điều này có thể làm thay đổi update semantics của JSON Patch, Merge Patch và POST như thế nào?

<details>
<summary>Gợi ý đáp án</summary>

1. `"000007"` là string ID; số 0 đầu có thể mang nghĩa. Ép kiểu làm mất thông tin và có thể ánh xạ sai tài nguyên, ảnh hưởng đối soát.
2. Không gộp các customer chỉ dựa vào tên không dấu. Có thể tạo search index không dấu riêng, giữ displayName gốc và dùng customerId cùng bằng chứng khác cho identity.
3. Hai request có thể cùng thấy “chưa tồn tại” rồi insert. Phải enforce UNIQUE trên canonical key trong scope tenant và xử lý conflict atomically.
4. `{}` không yêu cầu sửa member nào; `{"phone":null}` yêu cầu xóa member `phone` theo RFC 7396; `{"phone":""}` đặt phone thành chuỗi rỗng nếu contract/schema cho phép.
5. `0` là falsy nên bị đổi thành `1`; phải phân biệt field vắng mặt với giá trị 0, sau đó validate 0 có hợp lệ theo nghiệp vụ hay không.
6. Có thể chuyển hai biểu diễn về cùng UTC instant. Nhưng nếu cần giải thích giờ địa phương người dùng đã nhập, offset gốc, vùng IANA hoặc audit, phải bảo tồn metadata nguồn thích hợp.
7. Byte được xác minh có thể khác byte đã được ký, làm chữ ký sai hoặc tạo điểm yếu nếu các thành phần bất nhất. Verify theo biểu diễn được scheme ký định nghĩa và sau đó validate nội dung.
8. Encoded slash có thể là dữ liệu của một path segment; decode sớm thành slash thay đổi routing. Thống nhất xử lý URL, allowed alphabet, số lần decode và object-level authorization trên resource cuối.
9. Không retry vô hạn cùng input; collision là điều kiện dữ liệu cần thay đổi/giải quyết. Trước khi thay rule, kiểm tra collision của dữ liệu cũ, URI, uniqueness, auth, cache, client compatibility và migration.
10. Merge Patch mất tín hiệu xóa member; JSON Patch có thể làm mất giá trị null của operation `replace`; với POST, việc gộp null/vắng mặt thay đổi default và validation. Cần xử lý theo media type và field contract.

</details>

## 21. Checklist trước khi đưa normalization vào production

1. **Xác định ý nghĩa từng field:** identifier, display text, monetary amount, timestamp, boolean, collection hay business operation?
2. **Công bố equivalence rule:** giá trị nào được xem là giống nhau; Unicode form, case, whitespace, locale, timezone hoặc precision như thế nào?
3. **Phân biệt mục đích:** validation, normalization, sanitization, type conversion, search key, signature canonicalization và output encoding có bị lẫn không?
4. **Giữ ý định update:** missing, null, empty, false, 0, array order và semantics của POST/PUT/PATCH có được bảo toàn không?
5. **Không sửa identifier bất ngờ:** số 0 đầu, Unicode, chữ hoa/thường, encoded slash và external reference có còn đúng định danh không?
6. **Đồng nhất ranh giới bảo mật:** gateway, API, database, cache và auth có hiểu cùng canonical identity không; có kiểm tra quyền trên resource thực sự không?
7. **Giữ integrity:** request signature, hash, idempotency key và audit dựa trên biểu diễn nào; có bị biến đổi trước khi xác minh không?
8. **Kiểm soát lỗi và concurrency:** uniqueness/collision được enforce atomically; validation error, conflict và precondition có status đúng không?
9. **Giữ dữ liệu gốc khi cần:** có bảo vệ privacy, retention và truy vết được sự biến đổi không?
10. **Đảm bảo tính tương thích:** thay quy tắc normalization có làm ID, link, query, cache key hoặc kết quả business khác trước không?
11. **Test cả đường đi thực:** kiểm thử parser, Unicode, query/path decoding, media type, PATCH, proxy, storage và retry.
12. **Minh bạch với consumer:** response phản ánh giá trị được chấp nhận; những chuyển đổi hợp lệ nhưng không hiển nhiên đã được tài liệu hóa.

## 22. Tài liệu tham khảo và điểm ghi nhớ

- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON strings, numbers, object members và các rủi ro tương tác giữa parser.
- [RFC 8785 — JSON Canonicalization Scheme (JCS)](https://www.rfc-editor.org/rfc/rfc8785): canonical JSON cho các trường hợp cần biểu diễn ổn định.
- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): NFC, NFD, NFKC và NFKD.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI, percent-encoding và ranh giới path/query.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, request/response, status codes, preconditions và ngữ nghĩa tài nguyên.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): ý nghĩa null, trường vắng mặt và cập nhật kiểu merge patch.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): các thao tác `add`, `remove`, `replace`, `test` và thứ tự operations.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): biểu diễn instant với offset/UTC.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): lỗi validation và conflict có cấu trúc.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): schema, request/response, description và quy tắc hợp đồng công bố cho consumer.

**Điểm ghi nhớ:** Chuẩn hóa chỉ đúng khi **các giá trị được hợp đồng coi là tương đương**. Đối với dữ liệu tích hợp, một dấu cách, chữ hoa, số 0 đầu, giá trị `null`, offset thời gian hoặc ký tự Unicode có thể mang ý nghĩa. Hãy **giữ nguyên ý định người gọi, validate trên biểu diễn được sử dụng thực sự, kiểm tra quyền và công bố mọi biến đổi**. Khi không thể chứng minh biến đổi bảo toàn nghĩa, từ chối rõ ràng thường an toàn hơn là âm thầm sửa.
