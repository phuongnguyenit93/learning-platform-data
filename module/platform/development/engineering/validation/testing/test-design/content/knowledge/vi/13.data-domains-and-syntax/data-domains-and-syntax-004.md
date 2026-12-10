# Kiểm thử JSON, XML và tệp có cấu trúc với trường bắt buộc, tùy chọn

Trong **VALIDATION_TESTING_TEST_DESIGN**, dữ liệu trao đổi thường được gửi dưới dạng JSON, XML hoặc một định dạng tệp có cấu trúc khác. Một tài liệu có thể đúng cú pháp nhưng vẫn thiếu trường bắt buộc, chứa kiểu dữ liệu sai hoặc vi phạm quy tắc nghiệp vụ. Ngược lại, một trường tùy chọn có thể bị bỏ qua hợp lệ, nhưng nếu được cung cấp thì vẫn phải tuân thủ kiểu, định dạng và giới hạn đã quy định.

Thiết kế test cho dữ liệu có cấu trúc cần phân biệt các lớp kiểm tra: cú pháp, cấu trúc/schema, kiểu và ràng buộc trường, quan hệ giữa các trường, rồi đến quy tắc nghiệp vụ. Với mỗi trường, người thiết kế cần xác định nó bắt buộc hay tùy chọn, được phép vắng mặt hay nhận giá trị rỗng, có chấp nhận null không, và hệ thống xử lý trường không được biết đến như thế nào.

Sau bài học, người học có thể:

- Phân biệt lỗi cú pháp, lỗi schema, lỗi kiểu dữ liệu và lỗi nghiệp vụ.
- Xác định trường bắt buộc, tùy chọn, lặp lại và có điều kiện.
- Phân biệt trường bị thiếu, null, chuỗi rỗng, khoảng trắng, giá trị mặc định và giá trị không hợp lệ.
- Thiết kế test cho JSON, XML và tệp có cấu trúc dựa trên hợp đồng dữ liệu.
- Kiểm tra trường lồng nhau, mảng, thuộc tính XML, namespace và thứ tự phần tử khi có quy định.
- Xác minh khả năng tương thích khi có trường mở rộng hoặc phiên bản schema mới.
- Ghi expected result và truy vết test về schema, yêu cầu và quy tắc nghiệp vụ.

## 1. Các lớp kiểm tra của một tệp có cấu trúc

Một tệp có cấu trúc có thể đi qua nhiều lớp xác minh. Không nên coi việc parse thành công là bằng chứng dữ liệu hợp lệ.

| Lớp kiểm tra | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Cú pháp (syntax) | Tài liệu có tuân thủ ngữ pháp định dạng không? | JSON thiếu dấu ngoặc hoặc XML không đóng thẻ |
| Cấu trúc/schema | Trường, phần tử, thuộc tính và cấu trúc có đúng hợp đồng không? | Thiếu trường bắt buộc hoặc sai thứ tự phần tử theo XSD |
| Kiểu và ràng buộc trường | Giá trị có đúng kiểu, định dạng, miền và giới hạn không? | Tuổi là chuỗi thay vì số nguyên |
| Quan hệ giữa các trường | Các giá trị có nhất quán với nhau không? | Ngày kết thúc trước ngày bắt đầu |
| Quy tắc nghiệp vụ | Dữ liệu có hợp lệ trong ngữ cảnh nghiệp vụ không? | Mã khách hàng tồn tại nhưng không được phép đặt loại hàng đó |
| Tích hợp và xử lý | Hệ thống có lưu, chuyển đổi hoặc từ chối dữ liệu đúng cách không? | Trường tùy chọn bị mất khi chuyển tiếp hoặc tạo bản ghi trùng |

Ví dụ, tài liệu JSON sau có cú pháp hợp lệ:

~~~json
{
  "orderId": "ORD-100",
  "quantity": "three"
}
~~~

Nhưng nếu hợp đồng yêu cầu quantity là số nguyên dương, tài liệu không hợp lệ ở lớp kiểu hoặc ràng buộc trường. Nếu quantity đúng là số nguyên nhưng vượt số lượng tồn kho, dữ liệu có thể qua schema nhưng vẫn bị từ chối ở lớp nghiệp vụ.

### Vì sao cần tách các lớp?

Tách lớp giúp xác định chính xác hành vi cần kiểm tra:

- Parser phải từ chối tài liệu sai cú pháp.
- Validator phải phát hiện trường bắt buộc bị thiếu hoặc kiểu không phù hợp.
- Bộ kiểm tra nghiệp vụ phải đánh giá quan hệ và chính sách.
- Bộ xử lý phải trả lỗi, ghi log hoặc giữ dữ liệu theo hợp đồng.

Nếu một test chỉ kiểm tra mã HTTP 400, chưa chắc đã chứng minh hệ thống từ chối đúng lý do hoặc không ghi dữ liệu một phần. Expected result nên xác định lớp lỗi và tác động cần hoặc không được xảy ra.

## 2. Trường bắt buộc và trường tùy chọn

Trường bắt buộc (required field) là trường phải xuất hiện trong tài liệu theo hợp đồng. Trường tùy chọn (optional field) có thể được bỏ qua mà tài liệu vẫn hợp lệ. Tính bắt buộc phải được xác định theo schema, phiên bản và ngữ cảnh cụ thể.

Ví dụ một hợp đồng đơn hàng:

| Trường | Bắt buộc? | Kiểu | Quy tắc minh họa |
|---|---|---|---|
| orderId | Có | Chuỗi | Không rỗng, duy nhất trong phạm vi yêu cầu |
| customerId | Có | Chuỗi | Tham chiếu khách hàng hợp lệ |
| quantity | Có | Số nguyên | Lớn hơn 0 |
| note | Không | Chuỗi | Nếu có, tối đa 500 ký tự |
| deliveryInstructions | Không | Chuỗi | Nếu có, phải đáp ứng giới hạn nội dung |
| requestedAt | Có | Chuỗi ngày giờ | Đúng định dạng và múi giờ theo hợp đồng |
| giftWrap | Không | Boolean | Mặc định chỉ áp dụng nếu hợp đồng quy định |

Không suy ra tính bắt buộc từ tên trường, giao diện hoặc dữ liệu mẫu. Một trường xuất hiện trong mọi ví dụ chưa chắc là bắt buộc; một trường ít xuất hiện vẫn có thể bắt buộc trong một phiên bản hoặc loại thông điệp cụ thể.

### Trường tùy chọn không có nghĩa là không cần kiểm tra

Với trường tùy chọn, cần kiểm tra ít nhất hai nhánh:

1. Trường không xuất hiện: hệ thống xử lý theo mặc định hoặc bỏ qua trường đó như hợp đồng quy định.
2. Trường xuất hiện: hệ thống xác minh kiểu, định dạng, giới hạn và ý nghĩa của giá trị.

Ví dụ, note có thể không xuất hiện. Nếu note được gửi, nó phải là chuỗi và không vượt quá 500 ký tự. Trường tùy chọn không được miễn kiểm tra nội dung.

### Trường bắt buộc có điều kiện

Một số trường chỉ bắt buộc khi điều kiện khác được thỏa mãn:

- deliveryAddress bắt buộc khi phương thức giao là giao tận nơi.
- taxId bắt buộc khi loại khách hàng là doanh nghiệp.
- refundReason bắt buộc khi yêu cầu hoàn tiền vượt một ngưỡng.
- guardianId bắt buộc khi người đăng ký thuộc nhóm tuổi cần người giám hộ.

Đây là trường bắt buộc có điều kiện. Test cần bao phủ cả trường hợp điều kiện kích hoạt và không kích hoạt:

| Điều kiện | Trường có cần xuất hiện? | Expected |
|---|---|---|
| Giao tận nơi | Có | Thiếu địa chỉ thì từ chối |
| Nhận tại điểm giao dịch | Không | Có thể bỏ qua địa chỉ giao tận nơi |
| Khách doanh nghiệp | Có | Thiếu taxId thì từ chối |
| Khách cá nhân | Không | Không bắt buộc taxId doanh nghiệp |

Nếu hợp đồng chỉ mô tả required ở cấp schema mà không diễn đạt điều kiện, có thể cần nhiều schema theo loại thông điệp hoặc một bước xác thực nghiệp vụ bổ sung. Không tự giả định schema tự hiểu được điều kiện nghiệp vụ phức tạp.

## 3. Phân biệt thiếu, null, rỗng và giá trị mặc định

Đây là nhóm trường hợp thường bị gộp nhầm khi thiết kế test. Chúng có thể mang ý nghĩa khác nhau.

### Trường bị thiếu

Trường bị thiếu (absent) nghĩa là tên trường hoặc phần tử không xuất hiện trong tài liệu.

~~~json
{
  "orderId": "ORD-100"
}
~~~

Trong ví dụ, note bị thiếu. Nếu note là tùy chọn, tài liệu có thể hợp lệ. Nếu note là bắt buộc, validator phải từ chối.

### Giá trị null

Trong JSON, null là một giá trị riêng biệt. Nó không giống với việc bỏ trường:

~~~json
{
  "orderId": "ORD-100",
  "note": null
}
~~~

Một schema có thể cho phép trường note xuất hiện nhưng giá trị là null, hoặc có thể chỉ cho phép chuỗi. Việc trường có tùy chọn không tự động có nghĩa nó chấp nhận null.

### Chuỗi rỗng và chỉ có khoảng trắng

~~~json
{
  "orderId": "ORD-100",
  "note": ""
}
~~~

~~~json
{
  "orderId": "ORD-100",
  "note": "   "
}
~~~

Chuỗi rỗng và chuỗi chỉ có khoảng trắng đều là giá trị chuỗi, nhưng quy tắc nghiệp vụ có thể xử lý khác nhau. Một trường ghi chú có thể cho phép chuỗi rỗng, trong khi mã định danh hoặc tên người nhận phải chứa ký tự có ý nghĩa.

### Giá trị mặc định

Giá trị mặc định là giá trị được áp dụng khi trường không được cung cấp hoặc khi một điều kiện nhất định xảy ra, theo hợp đồng. Ví dụ, nếu giftWrap không xuất hiện thì hệ thống mặc định là false.

Không tự coi false, 0 hoặc chuỗi rỗng là trường bị thiếu. Chúng là các giá trị cụ thể:

| Dữ liệu | Ý nghĩa |
|---|---|
| Trường không xuất hiện | Không có giá trị được gửi |
| null | Giá trị null được gửi |
| "" | Chuỗi có độ dài bằng 0 |
| "   " | Chuỗi chứa khoảng trắng |
| false | Giá trị Boolean sai |
| 0 | Giá trị số không |
| [] | Mảng rỗng |
| {} | Đối tượng rỗng |

Hệ thống có thể quy định các trường hợp này tương đương trong một số ngữ cảnh, nhưng test phải dựa trên hợp đồng đã xác nhận.

### Ma trận test cho trường tùy chọn

Giả sử note là trường tùy chọn, nếu có phải là chuỗi tối đa 500 ký tự và cho phép chuỗi rỗng:

| Test ID | Dữ liệu note | Mục tiêu | Expected |
|---|---|---|---|
| TC-OPT-01 | Không xuất hiện | Kiểm tra trường tùy chọn bị thiếu | Chấp nhận; áp dụng hành vi mặc định theo hợp đồng |
| TC-OPT-02 | null | Kiểm tra null | Từ chối nếu schema chỉ cho phép chuỗi |
| TC-OPT-03 | "" | Kiểm tra chuỗi rỗng | Chấp nhận theo giả định đã nêu |
| TC-OPT-04 | "   " | Kiểm tra khoảng trắng | Theo quy tắc trim hoặc kiểm tra nội dung đã xác nhận |
| TC-OPT-05 | Chuỗi 500 ký tự | Kiểm tra đúng giới hạn | Chấp nhận |
| TC-OPT-06 | Chuỗi 501 ký tự | Kiểm tra vượt giới hạn | Từ chối |

Ví dụ này minh họa cách chuyển quy tắc thành test; nếu chính sách không cho phép chuỗi rỗng hoặc có trim tự động, expected cần điều chỉnh theo đặc tả thực tế.

## 4. JSON: cú pháp, trường và cấu trúc

JSON biểu diễn dữ liệu bằng object, array và các giá trị string, number, boolean, null. JSON không có kiểu ngày giờ riêng; ngày giờ thường được truyền dưới dạng chuỗi theo một định dạng được hợp đồng quy định.

### Các lỗi cú pháp JSON

Ví dụ lỗi cú pháp:

~~~json
{
  "orderId": "ORD-100",
  "quantity": 2,
}
~~~

Dấu phẩy sau phần tử cuối không thuộc cú pháp JSON chuẩn. Parser phải từ chối tài liệu này.

Các trường hợp cú pháp cần xem xét:

- Thiếu dấu ngoặc nhọn hoặc ngoặc vuông.
- Thiếu dấu hai chấm giữa tên trường và giá trị.
- Thiếu dấu phẩy giữa các cặp trường hoặc phần tử.
- Dùng dấu nháy đơn thay cho dấu nháy kép quanh chuỗi.
- Dùng giá trị không thuộc JSON như NaN hoặc Infinity.
- Chuỗi có ký tự escape không hợp lệ.
- Tài liệu bị cắt giữa chừng.

Test cú pháp nên xác minh parser từ chối tài liệu và không tạo dữ liệu nghiệp vụ một phần.

### Kiểm tra trường bắt buộc bằng JSON Schema

Ví dụ schema đơn giản:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "customerId", "quantity"],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1
    },
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "note": {
      "type": "string",
      "maxLength": 500
    },
    "giftWrap": {
      "type": "boolean"
    }
  },
  "additionalProperties": false
}
~~~

Trong ví dụ:

- required xác định những tên trường phải xuất hiện.
- properties mô tả kiểu và ràng buộc của trường.
- note và giftWrap là tùy chọn vì chúng không nằm trong danh sách required.
- additionalProperties: false từ chối trường không được khai báo.

Lưu ý: required chỉ kiểm tra sự hiện diện của tên trường. Nó không tự bảo đảm chuỗi không rỗng; ràng buộc minLength được dùng cho mục tiêu đó. Một trường tùy chọn có thể xuất hiện với giá trị không hợp lệ và vẫn phải bị từ chối.

### Kiểm tra kiểu và giới hạn

Với quantity là số nguyên từ 1 đến 100, các giá trị sau cần được phân biệt:

| Giá trị | Kiểu hoặc vị trí | Expected theo schema ví dụ |
|---|---|---|
| 1 | Số nguyên, đúng biên dưới | Chấp nhận |
| 100 | Số nguyên, đúng biên trên | Chấp nhận |
| 0 | Số nguyên dưới giới hạn | Từ chối |
| 101 | Số nguyên trên giới hạn | Từ chối |
| 2.5 | Số không nguyên | Từ chối |
| "2" | Chuỗi | Từ chối |
| null | Null | Từ chối |

Không tự chuyển chuỗi "2" thành số 2 trừ khi hợp đồng quy định có bước ép kiểu. Việc ép kiểu ngầm có thể che lỗi phía gửi dữ liệu và làm kết quả khác nhau giữa các nền tảng.

### Object lồng nhau và mảng

JSON có thể chứa object hoặc array lồng nhau. Cần kiểm tra trường bắt buộc ở đúng cấp:

~~~json
{
  "orderId": "ORD-100",
  "shipping": {
    "method": "HOME_DELIVERY",
    "address": {
      "city": "HCMC",
      "street": "Example Street"
    }
  },
  "items": [
    {
      "sku": "SKU-01",
      "quantity": 2
    }
  ]
}
~~~

Test nên kiểm tra:

- shipping có xuất hiện khi phương thức yêu cầu giao tận nơi không.
- address có đủ city và street theo schema không.
- items có phải mảng và có số phần tử tối thiểu không.
- Mỗi phần tử trong items có sku và quantity hợp lệ không.
- quantity của từng dòng và tổng quantity có tuân thủ giới hạn riêng không.

Không chỉ kiểm tra mảng có tồn tại. Mảng có thể rỗng, chứa phần tử sai kiểu hoặc chứa phần tử hợp lệ về cấu trúc nhưng không hợp lệ về nghiệp vụ.

### Trường không được khai báo

Nếu schema từ chối trường bổ sung, test gửi một trường không biết đến để xác minh hệ thống từ chối. Nếu hợp đồng cho phép mở rộng, test cần xác minh trường không biết đến được bỏ qua, giữ lại hoặc chuyển tiếp theo đúng quy tắc.

Đây là quyết định tương thích quan trọng. Không nên đặt additionalProperties false hoặc true theo thói quen; cần căn cứ vào chính sách phiên bản và khả năng mở rộng của API.

## 5. XML: phần tử, thuộc tính và schema

XML biểu diễn dữ liệu bằng phần tử, thuộc tính, nội dung văn bản và cấu trúc lồng nhau. Một hợp đồng XML có thể xác định tên phần tử, namespace, thứ tự, số lần xuất hiện và kiểu dữ liệu.

Ví dụ:

~~~xml
<Order xmlns="urn:example:orders:v1">
  <OrderId>ORD-100</OrderId>
  <CustomerId>CUST-10</CustomerId>
  <Quantity>2</Quantity>
  <Note>Giao trong giờ hành chính</Note>
</Order>
~~~

### Phần tử bắt buộc và tùy chọn

Trong XML Schema (XSD), minOccurs và maxOccurs xác định số lần phần tử có thể xuất hiện:

- minOccurs="1" thường biểu thị phần tử phải xuất hiện ít nhất một lần.
- minOccurs="0" cho phép phần tử không xuất hiện.
- maxOccurs="1" giới hạn tối đa một lần.
- maxOccurs="unbounded" cho phép lặp không giới hạn theo schema.

Ví dụ:

~~~xml
<xs:element name="OrderId" type="xs:string" minOccurs="1"/>
<xs:element name="Note" type="xs:string" minOccurs="0"/>
~~~

OrderId là bắt buộc; Note có thể vắng mặt. Tuy nhiên, nếu Note xuất hiện thì vẫn phải tuân thủ kiểu xs:string và các ràng buộc khác được khai báo.

### Phân biệt phần tử vắng mặt, rỗng và nil

Các trường hợp sau không giống nhau:

~~~xml
<Order>
  <OrderId>ORD-100</OrderId>
</Order>
~~~

Note không xuất hiện.

~~~xml
<Order>
  <OrderId>ORD-100</OrderId>
  <Note/>
</Order>
~~~

Note xuất hiện nhưng không có nội dung văn bản; với kiểu chuỗi, thường được hiểu là chuỗi rỗng.

~~~xml
<Order xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <OrderId>ORD-100</OrderId>
  <Note xsi:nil="true"/>
</Order>
~~~

Note được đánh dấu nil. Cách này chỉ hợp lệ nếu khai báo schema cho phép nillable. Không tự coi phần tử rỗng tương đương với nil hoặc vắng mặt.

### Thứ tự phần tử

XML Schema có thể quy định thứ tự phần tử bằng xs:sequence. Nếu schema dùng sequence, thay đổi thứ tự có thể làm tài liệu không hợp lệ dù tất cả phần tử đều xuất hiện.

~~~xml
<xs:sequence>
  <xs:element name="OrderId" type="xs:string"/>
  <xs:element name="CustomerId" type="xs:string"/>
  <xs:element name="Quantity" type="xs:positiveInteger"/>
</xs:sequence>
~~~

Trong ví dụ, thứ tự phải là OrderId, CustomerId, Quantity. Nếu schema dùng xs:all hoặc một cấu trúc khác, quy tắc thứ tự có thể khác. Test phải căn cứ vào XSD thực tế.

### Namespace

Namespace phân biệt tên phần tử có cùng cách viết nhưng thuộc các không gian tên khác nhau. Test cần kiểm tra:

- Namespace đúng theo phiên bản hợp đồng.
- Namespace bị thiếu.
- Namespace sai hoặc không được hỗ trợ.
- Prefix khác nhưng cùng namespace URI có được chấp nhận không.
- Phần tử con có namespace đúng theo schema không.

Không nên chỉ so sánh chuỗi prefix. Trong XML, prefix có thể thay đổi trong khi namespace URI vẫn giữ nguyên ý nghĩa.

### Thuộc tính XML

Thuộc tính có quy tắc riêng, ví dụ mã phiên bản hoặc loại thông điệp:

~~~xml
<Order version="1" source="web">
  <OrderId>ORD-100</OrderId>
</Order>
~~~

XSD có thể khai báo thuộc tính bắt buộc hoặc tùy chọn. Test cần kiểm tra thiếu thuộc tính bắt buộc, giá trị không hợp lệ, thuộc tính không được biết đến và giá trị mặc định nếu schema có quy định.

## 6. So sánh trường bắt buộc và tùy chọn trong JSON và XML

| Tình huống | JSON | XML |
|---|---|---|
| Trường bắt buộc | Tên trường nằm trong required của schema hoặc hợp đồng | Phần tử/thuộc tính có số lần xuất hiện tối thiểu hoặc use bắt buộc |
| Trường tùy chọn | Không nằm trong required; nếu xuất hiện vẫn phải hợp lệ | minOccurs="0" hoặc use="optional" |
| Trường bị thiếu | Không có cặp tên/giá trị | Không có phần tử hoặc thuộc tính |
| Giá trị rỗng | Chuỗi "" hoặc object/array rỗng tùy kiểu | Phần tử có mặt nhưng nội dung rỗng |
| Null | Giá trị null nếu schema cho phép | xsi:nil="true" nếu khai báo nillable |
| Lặp | Mảng | Phần tử lặp theo maxOccurs |
| Thứ tự | Thứ tự thuộc tính object không có ý nghĩa theo JSON | Có thể quan trọng theo cấu trúc XSD, đặc biệt xs:sequence |
| Trường mở rộng | additionalProperties và quy tắc schema | Quy tắc phần tử/thuộc tính bổ sung, wildcard và namespace |

Không chuyển khái niệm giữa hai định dạng một cách máy móc. Ví dụ, mảng JSON thường tương ứng với phần tử XML lặp, nhưng cách biểu diễn phần tử rỗng, null và thứ tự có thể khác nhau. Nếu hệ thống chuyển đổi JSON sang XML hoặc ngược lại, cần test riêng các quy tắc ánh xạ.

## 7. Kiểm tra quan hệ giữa các trường

Schema thường kiểm tra kiểu và ràng buộc cục bộ. Một số quy tắc cần xét nhiều trường hoặc cần dữ liệu bên ngoài nên phải được xác minh ở lớp nghiệp vụ.

Ví dụ:

- endDate phải lớn hơn hoặc bằng startDate.
- discountAmount không vượt subtotal.
- quantity nhân unitPrice phải phù hợp lineTotal theo quy tắc làm tròn.
- shippingAddress bắt buộc khi deliveryMethod là HOME_DELIVERY.
- taxId bắt buộc khi customerType là BUSINESS.
- currency phải phù hợp với loại tài khoản hoặc thị trường.

### Ma trận test cho trường bắt buộc có điều kiện

Giả sử deliveryAddress chỉ bắt buộc khi deliveryMethod là HOME_DELIVERY:

| Test ID | deliveryMethod | deliveryAddress | Expected |
|---|---|---|---|
| TC-COND-01 | HOME_DELIVERY | Có địa chỉ hợp lệ | Chấp nhận |
| TC-COND-02 | HOME_DELIVERY | Thiếu | Từ chối vì thiếu địa chỉ |
| TC-COND-03 | HOME_DELIVERY | Chuỗi rỗng | Từ chối nếu địa chỉ phải có nội dung |
| TC-COND-04 | PICKUP | Thiếu | Chấp nhận nếu địa chỉ giao tận nơi không áp dụng |
| TC-COND-05 | Giá trị phương thức không hỗ trợ | Có địa chỉ | Từ chối phương thức không hợp lệ |

TC-COND-04 xác minh trường tùy chọn theo điều kiện. TC-COND-02 và TC-COND-03 phân biệt thiếu với có nhưng rỗng.

### Kiểm tra quan hệ ngày tháng

Với startDate và endDate:

- Cả hai hợp lệ và endDate sau startDate: chấp nhận.
- endDate bằng startDate: theo chính sách có cho phép khoảng 0 ngày hay không.
- endDate trước startDate: từ chối.
- Thiếu startDate: từ chối nếu bắt buộc.
- Thiếu endDate: xử lý theo chính sách nếu trường tùy chọn.

Không tự giả định trường tùy chọn sẽ được thay bằng ngày hiện tại. Giá trị mặc định phải có trong hợp đồng.

## 8. Ma trận kiểm thử trường bắt buộc và tùy chọn

Với mỗi trường, lập ma trận tối thiểu để không bỏ sót các khác biệt quan trọng:

| Trạng thái trường | Câu hỏi cần kiểm tra |
|---|---|
| Có giá trị hợp lệ | Hệ thống chấp nhận và sử dụng giá trị đúng không? |
| Bị thiếu | Trường có bắt buộc trong ngữ cảnh này không? |
| Null hoặc nil | Hợp đồng có cho phép giá trị null không? |
| Rỗng | Chuỗi hoặc phần tử rỗng có được phép không? |
| Chỉ có khoảng trắng | Có trim hoặc từ chối theo quy tắc không? |
| Sai kiểu | Validator có từ chối thay vì ép kiểu ngoài hợp đồng không? |
| Sai định dạng | Định dạng ngày, mã, email hoặc enum có được kiểm tra không? |
| Dưới giới hạn | Có chấp nhận đúng miền tối thiểu không? |
| Đúng giới hạn | Giá trị tại biên có được xử lý đúng không? |
| Trên giới hạn | Có từ chối giá trị vượt ngưỡng không? |
| Trường không biết đến | Bị từ chối, bỏ qua hay chuyển tiếp theo hợp đồng? |

Không phải mọi hàng đều áp dụng cho mọi kiểu. Ví dụ, null không phải giá trị hợp lệ cho một trường JSON Schema chỉ cho phép integer; xsi:nil chỉ áp dụng với XML có khai báo nillable. Hãy chọn trường hợp có ý nghĩa theo hợp đồng.

### Ví dụ ma trận cho object đơn hàng

Giả sử hợp đồng quy định:

- orderId: bắt buộc, chuỗi không rỗng.
- quantity: bắt buộc, số nguyên từ 1 đến 100.
- note: tùy chọn, chuỗi tối đa 500 ký tự; null không được phép.
- giftWrap: tùy chọn, Boolean; mặc định false nếu không xuất hiện.

| Test ID | orderId | quantity | note | giftWrap | Expected |
|---|---|---:|---|---|---|
| TC-OBJ-01 | Hợp lệ | 2 | Không xuất hiện | Không xuất hiện | Chấp nhận; giftWrap mặc định false |
| TC-OBJ-02 | Thiếu | 2 | Không xuất hiện | false | Từ chối thiếu orderId |
| TC-OBJ-03 | Rỗng | 2 | Không xuất hiện | false | Từ chối orderId rỗng |
| TC-OBJ-04 | Hợp lệ | 0 | Không xuất hiện | false | Từ chối quantity dưới 1 |
| TC-OBJ-05 | Hợp lệ | 100 | "" | true | Chấp nhận theo quy tắc note cho phép rỗng |
| TC-OBJ-06 | Hợp lệ | 101 | Không xuất hiện | false | Từ chối quantity vượt 100 |
| TC-OBJ-07 | Hợp lệ | 2 | null | false | Từ chối note null |
| TC-OBJ-08 | Hợp lệ | "2" | Không xuất hiện | false | Từ chối quantity sai kiểu |
| TC-OBJ-09 | Hợp lệ | 2 | Chuỗi 501 ký tự | false | Từ chối note vượt giới hạn |

Các trường hợp trong cùng bảng có thể làm nhiều trường thay đổi để minh họa lỗi riêng. Khi tạo test case thực tế, nên giữ các trường còn lại hợp lệ để cô lập nguyên nhân; chỉ kết hợp nhiều lỗi khi mục tiêu là kiểm tra cách hệ thống báo cáo nhiều lỗi cùng lúc.

## 9. Trường lặp, mảng và phần tử lồng nhau

Một trường có thể lặp lại nhiều lần hoặc chứa danh sách phần tử. Test cần kiểm tra cả số lượng và từng phần tử.

### Số lượng phần tử

Nếu một mảng yêu cầu từ 1 đến 10 phần tử, kiểm tra:

- Không có mảng hoặc trường bị thiếu.
- Mảng rỗng.
- Một phần tử.
- Đúng 10 phần tử.
- 11 phần tử.

Trong JSON Schema, minItems và maxItems có thể biểu diễn số lượng phần tử. Với XML, minOccurs và maxOccurs thường quy định số lần phần tử xuất hiện.

### Nội dung phần tử

Ngay cả khi số phần tử hợp lệ, từng phần tử vẫn có thể sai:

- Phần tử sai kiểu.
- Thiếu trường bắt buộc bên trong object.
- Giá trị nằm ngoài miền.
- Phần tử trùng lặp khi hợp đồng yêu cầu duy nhất.
- Quan hệ giữa các phần tử không hợp lệ.

Ví dụ, danh sách items có thể chứa 3 dòng nhưng một dòng có quantity bằng 0. Schema cần kiểm tra từng phần tử; nghiệp vụ có thể kiểm tra SKU tồn tại, trạng thái bán và tổng số lượng.

### Mảng rỗng và trường bị thiếu

Mảng rỗng [] khác với việc không gửi trường items. Nếu items là bắt buộc và cần ít nhất một dòng, cả hai trường hợp có thể bị từ chối nhưng vì lý do khác nhau:

- Thiếu items: lỗi trường bắt buộc.
- items = []: trường xuất hiện nhưng không đạt minItems.

Nếu items là tùy chọn, việc bỏ trường có thể hợp lệ trong khi mảng rỗng có thể được chấp nhận hoặc từ chối theo quy tắc riêng.

## 10. Trường mở rộng và tương thích phiên bản

Tệp có cấu trúc thường thay đổi theo thời gian. Một phiên bản mới có thể thêm trường, đổi tên trường hoặc thay đổi quy tắc bắt buộc. Test cần xác định cách phiên bản cũ và mới tương tác.

### Trường không được biết đến

Khi nhận trường không có trong schema:

- Hệ thống từ chối nếu hợp đồng đóng.
- Hệ thống bỏ qua nếu hợp đồng cho phép mở rộng và trường không ảnh hưởng.
- Hệ thống giữ hoặc chuyển tiếp nếu hợp đồng yêu cầu bảo toàn trường mở rộng.

Không tự chọn một hành vi chung. Quyết định phải được nêu trong hợp đồng.

### Phiên bản schema

Test nên bao phủ:

- Tài liệu đúng phiên bản hiện tại.
- Tài liệu có phiên bản cũ còn được hỗ trợ.
- Tài liệu có phiên bản mới hơn mà hệ thống chưa hỗ trợ.
- Thiếu thông tin phiên bản nếu trường đó bắt buộc.
- Trường mới chỉ được phép trong phiên bản mới.
- Trường cũ bị loại bỏ hoặc được giữ tương thích theo chính sách.

### Thay đổi trường bắt buộc

Nếu một trường tùy chọn ở phiên bản 1 trở thành bắt buộc ở phiên bản 2, test cần xác minh:

- Tài liệu v1 vẫn được xử lý theo chính sách tương thích.
- Tài liệu v2 thiếu trường mới bị từ chối.
- Tài liệu v2 có trường mới hợp lệ được chấp nhận.
- Bộ chuyển đổi hoặc migration xử lý dữ liệu cũ đúng cách.

### Giá trị enum mới

Nếu một trường có tập giá trị đóng, giá trị mới có thể khiến consumer cũ từ chối. Nếu hợp đồng cho phép giá trị mở rộng, consumer có thể cần xử lý giá trị chưa biết một cách an toàn. Test tương thích phải xác minh hành vi đã thỏa thuận, không giả định mọi consumer đều phải chấp nhận enum mới.

## 11. Kiểm tra tệp và parser an toàn

Với tệp được tải lên hoặc nhận từ bên ngoài, ngoài cú pháp và schema còn cần kiểm tra cách hệ thống xử lý kích thước, mã hóa và cấu trúc bất thường.

Các trường hợp nên xem xét theo hợp đồng và rủi ro:

- Tệp rỗng hoặc bị cắt giữa chừng.
- Mã hóa không được hỗ trợ hoặc khai báo encoding không khớp dữ liệu.
- Tệp lớn hơn giới hạn.
- Cấu trúc lồng quá sâu hoặc có quá nhiều phần tử.
- Nội dung chứa ký tự điều khiển hoặc ký tự không hợp lệ.
- Tệp có phần mở rộng khác với nội dung thực tế.
- Nội dung XML có DTD hoặc tham chiếu thực thể ngoài.
- JSON có khóa trùng lặp.

Với XML, parser cần được cấu hình theo chính sách bảo mật của hệ thống. Không cho phép tải thực thể hoặc tài nguyên ngoài một cách không kiểm soát; cần kiểm tra rằng tài liệu độc hại không khiến parser truy cập tệp cục bộ hoặc tài nguyên mạng. Việc tắt DTD hoặc external entities là lựa chọn cấu hình phổ biến khi ứng dụng không cần chúng, nhưng phải tuân thủ yêu cầu tương thích của hệ thống.

JSON cho phép tên thành viên object theo cú pháp, nhưng cách xử lý khóa trùng lặp có thể khác nhau giữa parser. Một hệ thống có thể giữ giá trị đầu, giữ giá trị cuối hoặc từ chối. Nếu dữ liệu đầu vào có thể chứa khóa trùng lặp, hợp đồng và test cần xác định hành vi để tránh diễn giải không nhất quán.

## 12. Từ hợp đồng dữ liệu đến test case

Một quy trình thực tế:

1. Xác định định dạng, phiên bản và schema nguồn.
2. Liệt kê trường, kiểu, tính bắt buộc, số lần xuất hiện và giới hạn.
3. Xác định trường có điều kiện và quan hệ giữa trường.
4. Phân biệt absent, null, empty, default và unknown.
5. Chia lớp hợp lệ và không hợp lệ cho từng trường.
6. Chọn giá trị đại diện và giá trị biên.
7. Tạo test cú pháp, schema, nghiệp vụ và tích hợp riêng theo mục tiêu.
8. Xác minh cả phản hồi và tác động dữ liệu.
9. Liên kết test với trường, quy tắc, schema và phiên bản.
10. Rà soát lại khi hợp đồng thay đổi.

### Một test case nên ghi gì?

| Trường | Nội dung |
|---|---|
| Test ID / Tên | Hành vi dữ liệu cần kiểm tra |
| Mục tiêu | Cú pháp, schema, kiểu, quan hệ hay nghiệp vụ |
| Schema / phiên bản | Định danh và phiên bản hợp đồng |
| Trường liên quan | Tên đường dẫn JSON hoặc đường dẫn phần tử XML |
| Trạng thái trường | Có giá trị, thiếu, null, rỗng hoặc lặp |
| Đầu vào | Tệp hoặc payload cụ thể |
| Tiền điều kiện | Trạng thái, tài khoản, cấu hình hoặc dữ liệu tham chiếu |
| Thao tác | Upload, parse, validate, import hoặc gửi API |
| Expected | Chấp nhận/từ chối, lỗi cụ thể, dữ liệu lưu và tác động phụ |
| Nguồn | Requirement ID, schema ID, Rule ID và Risk ID |

### Ví dụ test case cho trường bắt buộc

~~~text
Test ID: TC-JSON-REQ-01
Tên: Đơn hàng - Từ chối JSON khi thiếu customerId

Mục tiêu:
Xác minh trường customerId bắt buộc được kiểm tra trước khi tạo đơn.

Schema:
OrderRequest v1

Đầu vào:
{
  "orderId": "ORD-100",
  "quantity": 2
}

Thao tác:
Gửi payload tới API tạo đơn.

Expected:
- Yêu cầu bị từ chối do thiếu customerId.
- Phản hồi chỉ rõ đường dẫn hoặc mã lỗi theo hợp đồng.
- Không tạo đơn hàng hoặc bản ghi nghiệp vụ một phần.
~~~

### Ví dụ test case cho trường tùy chọn

~~~text
Test ID: TC-JSON-OPT-01
Tên: Đơn hàng - Chấp nhận payload khi bỏ qua note tùy chọn

Mục tiêu:
Xác minh note có thể vắng mặt mà không làm yêu cầu hợp lệ bị từ chối.

Đầu vào:
{
  "orderId": "ORD-101",
  "customerId": "CUST-10",
  "quantity": 2
}

Expected:
- Payload qua kiểm tra schema.
- Đơn được tạo theo các quy tắc nghiệp vụ còn lại.
- note được xử lý theo mặc định đã công bố; không tự tạo nội dung.
~~~

## 13. Phân biệt lỗi đầu tiên và báo cáo nhiều lỗi

Một validator có thể dừng ở lỗi đầu tiên hoặc trả về danh sách nhiều lỗi. Đây là hành vi hợp đồng cần được xác định.

Nếu dừng ở lỗi đầu tiên:

- Test nên cô lập một lỗi để xác minh mã lỗi và đường dẫn.
- Khi có nhiều lỗi, expected cần nêu lỗi nào được ưu tiên nếu thứ tự là một phần của hợp đồng.

Nếu báo nhiều lỗi:

- Test có thể gửi nhiều trường sai cùng lúc.
- Expected xác minh tập lỗi, đường dẫn và quy tắc tương ứng.
- Không phụ thuộc thứ tự danh sách lỗi nếu hợp đồng không quy định thứ tự.

Không gộp test cô lập lỗi với test nhiều lỗi khi chúng có mục tiêu khác nhau. Test cô lập giúp xác định validator nhận diện từng quy tắc; test nhiều lỗi giúp xác minh khả năng tổng hợp lỗi.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Coi trường tùy chọn là không cần test | Bỏ sót kiểu và giới hạn khi trường xuất hiện | Kiểm tra cả nhánh vắng mặt và nhánh có giá trị |
| Coi thiếu, null và rỗng là giống nhau | Expected không đúng hợp đồng | Tạo trường hợp riêng cho từng trạng thái |
| Chỉ kiểm tra parser thành công | Bỏ qua schema và nghiệp vụ | Tách các lớp xác minh |
| Tự ép kiểu dữ liệu | Che lỗi phía gửi và tạo khác biệt giữa hệ thống | Kiểm tra đúng kiểu theo hợp đồng |
| Chỉ kiểm tra object ngoài cùng | Bỏ sót lỗi trong mảng và phần tử lồng | Kiểm tra đệ quy từng cấu trúc |
| Không kiểm tra trường bắt buộc có điều kiện | Bỏ sót nhánh theo loại giao dịch hoặc vai trò | Dùng bảng quyết định cho điều kiện kích hoạt |
| Giả định thứ tự JSON có ý nghĩa | Test phụ thuộc cách serialize không cần thiết | Không kiểm tra thứ tự thuộc tính object |
| Bỏ qua thứ tự XML khi schema yêu cầu | Chấp nhận tài liệu sai cấu trúc | Kiểm tra xs:sequence và quy tắc XSD |
| So sánh prefix XML thay vì namespace URI | Báo lỗi sai khi prefix đổi nhưng namespace không đổi | Xác minh namespace theo URI |
| Không kiểm tra phiên bản schema | Consumer có thể xử lý sai tài liệu mới/cũ | Bao phủ phiên bản được hỗ trợ và không hỗ trợ |
| Chỉ kiểm tra phản hồi lỗi | Dữ liệu một phần vẫn có thể được ghi | Xác minh không có tác động lưu trữ ngoài ý muốn |
| Không xác định chính sách trường mở rộng | Consumer mới và cũ không tương thích | Ghi rõ từ chối, bỏ qua hay chuyển tiếp |

## 15. Checklist trước khi duyệt bộ test dữ liệu có cấu trúc

- [ ] Định dạng và phiên bản schema được xác định.
- [ ] Trường bắt buộc, tùy chọn và bắt buộc có điều kiện được liệt kê.
- [ ] Kiểu dữ liệu, miền giá trị, định dạng và giới hạn được ghi.
- [ ] Trường thiếu, null, rỗng và khoảng trắng được phân biệt.
- [ ] Giá trị mặc định có nguồn từ hợp đồng.
- [ ] Mảng và phần tử lồng nhau được kiểm tra về số lượng và nội dung.
- [ ] Quan hệ giữa nhiều trường được kiểm tra ở lớp phù hợp.
- [ ] JSON được kiểm tra cú pháp, required, type, giới hạn và trường mở rộng.
- [ ] XML được kiểm tra phần tử, thuộc tính, namespace, thứ tự và min/max occurrence theo XSD.
- [ ] Trường không biết đến có hành vi đã xác định.
- [ ] Phiên bản cũ, mới và không được hỗ trợ được xem xét.
- [ ] Tệp rỗng, bị cắt, sai mã hóa và vượt kích thước được xem xét khi liên quan.
- [ ] Parser xử lý nội dung XML không tin cậy theo cấu hình an toàn.
- [ ] Expected xác định lỗi, đường dẫn và tác động dữ liệu.
- [ ] Mỗi test liên kết với schema, yêu cầu, quy tắc và rủi ro.

## Kết luận

Kiểm thử JSON, XML và tệp có cấu trúc cần bao phủ cả cú pháp, schema, kiểu dữ liệu, quan hệ giữa trường và quy tắc nghiệp vụ. Trường bắt buộc phải xuất hiện; trường tùy chọn có thể vắng mặt nhưng vẫn phải hợp lệ khi được gửi. Việc phân biệt absent, null, empty và default giúp tránh các kết luận sai. Khi kết hợp ma trận trường, giá trị biên, kiểm tra cấu trúc lồng nhau, tương thích phiên bản và truy vết, nhóm có thể thiết kế test dữ liệu rõ ràng và đáng tin cậy.
