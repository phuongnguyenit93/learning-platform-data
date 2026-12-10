# Phân biệt kiểm tra schema với kiểm tra ngữ nghĩa hợp đồng

## Mục tiêu học tập

Sau bài học, bạn có thể phân biệt kiểm tra cấu trúc dữ liệu (schema validation) với kiểm tra ngữ nghĩa hợp đồng API (semantic contract validation); xác định loại quy tắc phù hợp với từng lớp; thiết kế kiểm tra cho request, response, mã lỗi và tác động trạng thái; nhận biết giới hạn của JSON Schema hoặc OpenAPI; và xây dựng test case có dữ liệu, expected result, nguồn quy tắc cùng khả năng truy vết rõ ràng.

## 1. Schema và ngữ nghĩa hợp đồng trả lời hai câu hỏi khác nhau

Một API có thể nhận được JSON đúng cấu trúc nhưng vẫn vi phạm quy tắc nghiệp vụ. Ngược lại, một yêu cầu có ý định nghiệp vụ hợp lệ vẫn có thể bị từ chối vì payload sai kiểu hoặc thiếu trường bắt buộc.

Hai lớp kiểm tra thường được dùng để phát hiện hai nhóm vấn đề này:

- **Schema validation (kiểm tra schema):** xác minh dữ liệu có đúng hình dạng và ràng buộc cấu trúc đã công bố hay không. Ví dụ: object có trường bắt buộc, kiểu dữ liệu đúng, chuỗi đúng mẫu, số nằm trong giới hạn tĩnh và không có thuộc tính lạ nếu schema cấm.
- **Semantic contract validation (kiểm tra ngữ nghĩa hợp đồng):** xác minh request và response có ý nghĩa đúng theo hợp đồng API, quy tắc nghiệp vụ, quan hệ giữa các trường, quyền truy cập và trạng thái hệ thống hay không.

Ví dụ, request chuyển tiền có thể chứa hai mã tài khoản hợp lệ về định dạng UUID, số tiền là chuỗi thập phân đúng mẫu và currency thuộc danh sách hỗ trợ. Schema có thể chấp nhận payload đó. Nhưng nếu tài khoản nguồn và đích giống nhau, tài khoản nguồn bị khóa hoặc số dư không đủ, yêu cầu vẫn phải bị từ chối theo quy tắc nghiệp vụ.

Schema trả lời: **Dữ liệu có đúng cấu trúc và các ràng buộc khai báo không?**

Kiểm tra ngữ nghĩa trả lời: **Dữ liệu và hành động có hợp lệ theo ý nghĩa của API trong bối cảnh hiện tại không?**

Cả hai lớp đều cần thiết. Chỉ kiểm tra schema có thể để lọt request vô nghĩa hoặc trái quy tắc. Chỉ kiểm tra nghiệp vụ có thể khiến API xử lý dữ liệu sai định dạng, lỗi kiểu hoặc thiếu trường không an toàn.

## 2. API contract gồm những gì?

Hợp đồng API mô tả cách client và provider giao tiếp. Tùy API, hợp đồng có thể bao gồm:

- Đường dẫn, HTTP method và phiên bản.
- Header bắt buộc hoặc tùy chọn.
- Cấu trúc request path, query, header và body.
- Kiểu dữ liệu, trường bắt buộc, giới hạn và enum.
- Quy tắc kết hợp giữa các trường.
- Điều kiện nghiệp vụ và trạng thái cho phép.
- Cấu trúc response và ý nghĩa từng trường.
- HTTP status code và error code.
- Xác thực, phân quyền và quyền sở hữu tài nguyên.
- Tính nhất quán, idempotency, retry và thứ tự thao tác.
- Tác động có thể quan sát như tạo bản ghi, giữ tồn kho hoặc phát event.
- Quy tắc tương thích và versioning.

Schema thường mô tả phần cấu trúc của request và response. Ngữ nghĩa hợp đồng bao gồm cả các điều kiện làm cho dữ liệu và hành vi có ý nghĩa trong miền nghiệp vụ.

Một API contract tốt cần đủ rõ để client biết phải gửi gì, có thể nhận kết quả nào và cần xử lý từng trường hợp ra sao. Provider cần có test chứng minh implementation tuân thủ các quy tắc đó.

## 3. Schema validation kiểm tra điều gì?

Schema mô tả cấu trúc và các ràng buộc có thể biểu diễn trên dữ liệu. Với JSON, các thuộc tính thường gặp gồm:

- Kiểu dữ liệu: object, array, string, number, integer, boolean hoặc null.
- Trường bắt buộc: required.
- Trường được phép: properties.
- Trường không được phép: additionalProperties.
- Giới hạn độ dài: minLength, maxLength.
- Giới hạn số: minimum, maximum, exclusiveMinimum, exclusiveMaximum.
- Số phần tử: minItems, maxItems.
- Giá trị thuộc tập: enum hoặc const.
- Mẫu chuỗi: pattern.
- Cấu trúc lồng nhau: items, properties và schema tham chiếu.
- Điều kiện khai báo: allOf, anyOf, oneOf, not, if/then/else và dependentRequired.

Ví dụ, request tạo chuyển khoản có thể được mô tả bằng JSON Schema:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "fromAccountId",
    "toAccountId",
    "amount",
    "currency"
  ],
  "properties": {
    "fromAccountId": {
      "type": "string",
      "format": "uuid"
    },
    "toAccountId": {
      "type": "string",
      "format": "uuid"
    },
    "amount": {
      "type": "string",
      "pattern": "^(0|[1-9][0-9]*)(\\.[0-9]{1,2})?$"
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    },
    "reference": {
      "type": "string",
      "maxLength": 120
    }
  }
}
~~~

Schema này có thể phát hiện:
- Body không phải object.
- Thiếu fromAccountId, toAccountId, amount hoặc currency.
- ID không phải chuỗi.
- Amount không theo mẫu số thập phân đã khai báo.
- Currency không nằm trong tập VND và USD.
- Reference dài quá giới hạn.
- Có trường không được công bố.

Mẫu amount ở đây chỉ minh họa định dạng chuỗi có tối đa hai chữ số thập phân. Hợp đồng thực tế cần xác định thêm quy tắc dấu âm, dấu phân cách, scale theo currency và cách chuẩn hóa.

### 3.1. Kiểm tra format cần cấu hình đúng

Một số schema validator coi các từ khóa format như uuid, date-time hoặc email là annotation nếu chưa bật chế độ format assertion hoặc chưa cài format checker tương ứng. Vì vậy, schema có khai báo format không tự động bảo đảm mọi công cụ đều từ chối giá trị sai format.

Khi kiểm thử:
- Xác định draft JSON Schema hoặc phiên bản OpenAPI đang dùng.
- Kiểm tra validator có thực thi format assertion không.
- Dùng test input hợp lệ và không hợp lệ cho từng format quan trọng.
- Ghi rõ cấu hình validator trong test.
- Không coi format là bằng chứng xác thực hoặc kiểm tra quyền.

Ví dụ, một chuỗi có dạng UUID hợp lệ không chứng minh tài khoản đó tồn tại hoặc người gọi có quyền sử dụng tài khoản.

### 3.2. Schema có thể biểu diễn một số điều kiện giữa các trường

Không nên hiểu schema chỉ kiểm tra từng trường độc lập. JSON Schema có thể biểu diễn một số điều kiện cấu trúc hoặc điều kiện phụ thuộc:
- Nếu deliveryMode là SHIP thì cần shippingAddress.
- Nếu loại phương thức là CARD thì cần cardToken.
- Một object phải khớp một trong các biến thể đã định nghĩa.
- Một trường chỉ xuất hiện khi trường khác có giá trị nhất định.

Ví dụ dùng if/then:

~~~json
{
  "type": "object",
  "properties": {
    "deliveryMode": {
      "type": "string",
      "enum": ["SHIP", "PICKUP"]
    },
    "shippingAddress": {
      "type": "object"
    },
    "pickupLocationId": {
      "type": "string"
    }
  },
  "required": ["deliveryMode"],
  "allOf": [
    {
      "if": {
        "properties": {
          "deliveryMode": { "const": "SHIP" }
        },
        "required": ["deliveryMode"]
      },
      "then": {
        "required": ["shippingAddress"]
      }
    },
    {
      "if": {
        "properties": {
          "deliveryMode": { "const": "PICKUP" }
        },
        "required": ["deliveryMode"]
      },
      "then": {
        "required": ["pickupLocationId"]
      }
    }
  ]
}
~~~

Các điều kiện tĩnh có thể biểu diễn trong schema nếu chúng rõ ràng, ổn định và được validator hỗ trợ. Tuy nhiên, schema thông thường không thể xác nhận trạng thái tài khoản hiện tại trong database, số dư khả dụng, quyền sở hữu tài nguyên, hạn mức đang dùng hoặc một giao dịch đã được ghi nhận hay chưa. Những quy tắc đó cần lớp kiểm tra ngữ nghĩa và các phụ thuộc tương ứng.

## 4. Semantic contract validation kiểm tra điều gì?

Kiểm tra ngữ nghĩa xác minh dữ liệu đúng ý nghĩa theo hợp đồng và bối cảnh thực thi. Có thể chia thành một số nhóm.

### 4.1. Quan hệ giữa các trường

Ví dụ:
- fromAccountId phải khác toAccountId.
- endDate phải sau startDate.
- Tổng số dòng phải khớp tổng đơn.
- currency của các thành phần phải tương thích.
- Nếu yêu cầu giao tận nơi thì phải có địa chỉ giao hàng.
- Số lượng và đơn giá phải tạo ra tổng hợp lệ theo quy tắc.

Một số quan hệ đơn giản có thể biểu diễn bằng schema condition, nhưng test ngữ nghĩa vẫn cần xác minh implementation thực thi đúng quy tắc đó.

### 4.2. Quy tắc miền nghiệp vụ

Ví dụ:
- Số tiền chuyển phải lớn hơn 0.
- Số lượng đặt hàng không vượt hạn mức.
- Không được áp dụng mã giảm giá đã hết hạn.
- Đơn đã hủy không thể chuyển sang đã giao.
- Người dùng không thể thanh toán đơn thuộc tài khoản khác nếu không có quyền phù hợp.

Những quy tắc này xuất phát từ yêu cầu và chính sách nghiệp vụ.

### 4.3. Trạng thái hiện tại

Một request có thể đúng cấu trúc và đúng quan hệ giữa các trường nhưng vẫn không hợp lệ trong trạng thái hiện tại.

Ví dụ:
- Tài khoản nguồn bị khóa.
- Đơn đã thanh toán.
- Sản phẩm hết tồn kho.
- Phiên đăng nhập đã hết hạn.
- Giao dịch đang được xử lý.
- Hạn mức trong ngày đã được sử dụng hết.

Các kiểm tra này cần dữ liệu hoặc dịch vụ phản ánh trạng thái hiện tại. Test cần thiết lập trạng thái ban đầu và xác minh expected result sau request.

### 4.4. Xác thực và phân quyền

Schema có thể xác nhận token là chuỗi hoặc header có mặt. Nó không chứng minh:
- Token còn hiệu lực.
- Chữ ký token hợp lệ.
- Người gọi có đúng scope.
- Người gọi sở hữu tài nguyên.
- Người gọi được phép thực hiện hành động trong tenant hiện tại.

Đó là trách nhiệm của lớp xác thực và phân quyền. Test cần kiểm tra cả kết quả từ chối và việc không rò rỉ dữ liệu hoặc tạo tác động phụ.

### 4.5. Idempotency và tương tác nhiều request

Một request có thể hợp lệ khi chạy lần đầu nhưng gửi lại cùng idempotency key không được tạo tác động trùng. Schema không thể tự chứng minh quy tắc này.

Cần kiểm tra:
- Gửi lại cùng key và cùng payload.
- Gửi lại cùng key với payload khác.
- Retry sau timeout.
- Hai request đồng thời dùng cùng key.
- Trạng thái và số tác động cuối cùng.

### 4.6. Ý nghĩa của response

Response có thể đúng schema nhưng sai nghiệp vụ. Ví dụ:
- Status là SUCCESS nhưng transaction state vẫn PENDING.
- totalAmount đúng kiểu number nhưng sai giá trị.
- Có transactionId nhưng ID không tham chiếu tới giao dịch vừa tạo.
- Error response đúng schema nhưng mã lỗi không phù hợp với nguyên nhân.
- API trả danh sách đủ trường nhưng thứ tự không đúng nếu hợp đồng yêu cầu sắp xếp.

Kiểm tra ngữ nghĩa phải xác minh response thể hiện đúng kết quả của hành động và nhất quán với trạng thái được lưu.

## 5. Ví dụ xuyên suốt: API chuyển tiền

Giả sử API minh họa:

~~~text
POST /v1/transfers
~~~

Request gồm:
- fromAccountId: tài khoản nguồn.
- toAccountId: tài khoản đích.
- amount: số tiền dạng chuỗi thập phân.
- currency: loại tiền.
- reference: nội dung tham chiếu tùy chọn.
- Idempotency-Key: header dùng để nhận diện lần gửi logic.

Quy tắc nghiệp vụ đã xác nhận trong ví dụ:
1. Hai tài khoản phải khác nhau.
2. Số tiền phải lớn hơn 0.
3. Currency phải được hỗ trợ và phù hợp với cả hai tài khoản.
4. Tài khoản nguồn và đích phải tồn tại, đang hoạt động.
5. Người gọi phải có quyền chuyển tiền từ tài khoản nguồn.
6. Số dư khả dụng phải đủ.
7. Không được vượt hạn mức giao dịch.
8. Một idempotency key chỉ đại diện cho một payload logic.
9. Gửi lại cùng key và cùng payload không tạo giao dịch thứ hai.
10. Giao dịch bị từ chối không làm thay đổi số dư.

Đây là hợp đồng minh họa. API thực tế cần xác nhận chính xác mã lỗi, cách tính số dư khả dụng, hạn mức, quyền sở hữu và trạng thái giao dịch.

### 5.1. Một request đúng schema nhưng sai ngữ nghĩa

~~~json
{
  "fromAccountId": "4b1c7b12-0e20-4d54-8c2d-9f23f2b5a100",
  "toAccountId": "4b1c7b12-0e20-4d54-8c2d-9f23f2b5a100",
  "amount": "0.00",
  "currency": "VND",
  "reference": "Chuyen tien"
}
~~~

Payload có thể thỏa schema:
- Các trường bắt buộc đều có.
- ID có dạng chuỗi UUID.
- Amount theo mẫu số thập phân.
- Currency thuộc enum.
- Reference là chuỗi trong giới hạn.

Nhưng request vi phạm ít nhất hai quy tắc:
- Tài khoản nguồn và đích giống nhau.
- Số tiền bằng 0, trong khi yêu cầu phải lớn hơn 0.

Nếu chỉ kiểm tra schema, test có thể kết luận payload hợp lệ dù API phải từ chối theo quy tắc nghiệp vụ.

### 5.2. Phân tách lớp kiểm tra

| Lớp | Ví dụ kiểm tra | Nguồn quy tắc |
|---|---|---|
| Parsing | Body là JSON hợp lệ | Giao thức HTTP và parser |
| Schema | Trường bắt buộc, kiểu, pattern, enum | OpenAPI/JSON Schema |
| Static semantic | Tài khoản nguồn khác tài khoản đích | Quy tắc chuyển tiền |
| Domain/state | Tài khoản hoạt động, đủ số dư, còn hạn mức | Trạng thái và chính sách nghiệp vụ |
| Authorization | Người gọi được phép dùng tài khoản nguồn | Chính sách phân quyền |
| Idempotency | Retry cùng key không tạo giao dịch trùng | Hợp đồng API |
| Response contract | Status, body và transaction state đúng | Hợp đồng response |
| Side effects | Số dư thay đổi đúng một lần | Quy tắc nghiệp vụ và invariant |

Các lớp có thể được triển khai ở nhiều thành phần khác nhau. Điều quan trọng là test phải xác định lớp nào chịu trách nhiệm và xác minh kết quả qua giao diện có thể quan sát.

## 6. Thiết kế test case riêng cho schema

Schema test tập trung vào cấu trúc và ràng buộc khai báo. Mỗi test nên thay đổi một yếu tố chính để xác định schema phát hiện lỗi nào.

### 6.1. Các nhóm test thường dùng

| Nhóm | Ví dụ input | Expected |
|---|---|---|
| Body sai kiểu | Gửi array thay vì object | Từ chối schema |
| Thiếu trường | Bỏ amount | Từ chối schema |
| Sai kiểu | amount là object | Từ chối schema |
| Sai pattern | amount là "1,2,3" | Từ chối schema |
| Sai enum | currency là "ABC" | Từ chối schema |
| Quá dài | reference vượt 120 ký tự | Từ chối schema |
| Trường lạ | Thêm trường debug khi additionalProperties=false | Từ chối schema |
| Giá trị biên hợp lệ | reference có đúng 120 ký tự | Chấp nhận schema |
| Giá trị biên không hợp lệ | reference có 121 ký tự | Từ chối schema |
| Định dạng hợp lệ | UUID đúng định dạng | Chấp nhận schema khi format assertion được bật |

### 6.2. Kiểm tra trường bắt buộc

Test cần phân biệt:
- Trường không có mặt.
- Trường có mặt với null.
- Trường có mặt với chuỗi rỗng.
- Trường có mặt với giá trị mặc định.

Ví dụ, required thường yêu cầu trường phải xuất hiện, nhưng không tự động cấm null hoặc chuỗi rỗng. Nếu hợp đồng không cho phép null, schema phải khai báo kiểu phù hợp. Nếu không cho phép chuỗi rỗng, cần minLength hoặc pattern thích hợp.

Không giả định required đồng nghĩa với non-null hoặc non-empty.

### 6.3. Kiểm tra kiểu và ranh giới

Với trường amount:
- Chuỗi đúng định dạng.
- Số JSON nếu hợp đồng yêu cầu string.
- Chuỗi rỗng.
- Chuỗi có dấu âm.
- Có quá nhiều chữ số thập phân.
- Có khoảng trắng đầu/cuối.
- Có ký pháp khoa học nếu không được hỗ trợ.

Với reference:
- Độ dài 0 nếu được phép.
- Độ dài tối đa.
- Vượt giới hạn một ký tự.
- Unicode.
- Ký tự điều khiển nếu bị cấm.

### 6.4. Kiểm tra cấu trúc lồng nhau và mảng

Nếu request có danh sách giao dịch hoặc danh sách mặt hàng:
- Kiểu phần tử.
- Trường bắt buộc trong từng phần tử.
- Số phần tử tối thiểu/tối đa.
- Phần tử trùng lặp nếu schema có thể biểu diễn ràng buộc.
- Cấu trúc lồng sâu.
- Trường không được phép trong phần tử.

Schema test nên kiểm tra cả request và response. Response schema cần bảo đảm API không bỏ trường bắt buộc, trả sai kiểu hoặc phát sinh trường ngoài hợp đồng khi điều đó bị cấm.

## 7. Thiết kế test case cho ngữ nghĩa hợp đồng

Semantic test bắt đầu từ một payload có cấu trúc hợp lệ. Sau đó thay đổi quan hệ, trạng thái hoặc quyền để kiểm tra quy tắc nghiệp vụ.

### 7.1. Quy tắc giữa các trường

Ví dụ:
- fromAccountId = toAccountId.
- amount = "0.00".
- currency không khớp với currency của tài khoản.
- Hai trường ngày có thứ tự không hợp lệ.
- Chế độ giao hàng SHIP nhưng thiếu địa chỉ nếu quy tắc này được kiểm tra ở domain layer.

Các test này giúp phân biệt schema pass với semantic fail.

### 7.2. Quy tắc trạng thái

Thiết lập trạng thái ban đầu có thể kiểm soát:
- Tài khoản ACTIVE.
- Tài khoản LOCKED.
- Số dư đủ.
- Số dư không đủ.
- Hạn mức còn.
- Hạn mức đã dùng hết.

Sau request, kiểm tra:
- Status code và error code.
- Transaction state.
- Số dư trước và sau.
- Số bản ghi giao dịch.
- Event hoặc notification nếu hợp đồng yêu cầu.

### 7.3. Quy tắc phân quyền

Chuẩn bị người gọi và tài khoản với các quan hệ:
- Chủ tài khoản.
- Người được ủy quyền.
- Người dùng khác.
- Người dùng không có token hợp lệ.
- Token hợp lệ nhưng thiếu scope.
- Tenant không khớp.

Expected cần đến từ chính sách phân quyền đã xác nhận. Với request bị từ chối, cần kiểm tra dữ liệu nhạy cảm không bị trả về và không có tác động ghi dữ liệu.

### 7.4. Idempotency và retry

Có thể dùng bảng:

| Lần gọi | Idempotency key | Payload | Expected |
|---|---|---|---|
| 1 | K-100 | Chuyển 100 từ A sang B | Tạo giao dịch T-1 |
| 2 | K-100 | Payload giống lần 1 | Trả kết quả của T-1, không tạo mới |
| 3 | K-100 | Payload đổi thành 200 | Từ chối xung đột theo hợp đồng |
| 4 | K-101 | Payload mới hợp lệ | Tạo giao dịch mới |

Cần xác minh cả response và tác động thực tế. Hai response giống nhau không chứng minh database chỉ có một giao dịch.

### 7.5. Response semantic

Khi API thành công:
- transactionId phải trỏ tới giao dịch vừa tạo.
- status phải phù hợp với trạng thái thực tế.
- amount và currency phải khớp request đã được chấp nhận.
- Các số dư sau giao dịch phải đúng.
- Các trường timestamp phải phản ánh thời điểm theo quy ước timezone.
- Không được trả dữ liệu tài khoản không liên quan.

Khi API từ chối:
- Error code phải phân biệt nguyên nhân theo hợp đồng.
- Không được tạo giao dịch.
- Số dư không thay đổi.
- Response không tiết lộ thông tin không được phép.

## 8. Một test case đầy đủ cần có gì?

Một test case cho API nên ghi cả schema result và semantic result khi hai lớp đều liên quan.

Có thể dùng các trường:

| Trường | Nội dung |
|---|---|
| Test ID | Mã ca kiểm thử |
| Requirement/Contract ID | Yêu cầu hoặc điều khoản API |
| Endpoint | Method và path |
| Preconditions | Trạng thái ban đầu |
| Headers | Authorization, Content-Type, Idempotency-Key |
| Request body | Payload |
| Schema expectation | Schema pass/fail và lý do |
| Semantic expectation | Quy tắc nghiệp vụ pass/fail |
| HTTP expectation | Status code |
| Response expectation | Schema, error code và giá trị |
| State expectation | Dữ liệu trước/sau |
| Evidence | Log, response, transaction ID và truy vết |

Ví dụ:

| Trường | Giá trị |
|---|---|
| Test ID | API-TRF-SEM-004 |
| Contract ID | TRF-RULE-02 |
| Endpoint | POST /v1/transfers |
| Preconditions | Hai tài khoản ACTIVE, người gọi có quyền nguồn |
| Headers | Authorization hợp lệ, Idempotency-Key = K-104 |
| Request | fromAccountId và toAccountId giống nhau; amount = "100.00"; currency = "VND" |
| Schema expectation | PASS |
| Semantic expectation | FAIL: tài khoản nguồn phải khác tài khoản đích |
| HTTP expectation | 422 theo hợp đồng minh họa |
| Response expectation | errorCode = SAME_ACCOUNT |
| State expectation | Không tạo transaction; số dư không đổi |
| Evidence | Response, số dư trước/sau, transaction query |

Ca này chứng minh rõ vì sao schema pass không có nghĩa request hợp lệ theo nghiệp vụ.

## 9. HTTP status và error contract

API contract không chỉ quy định body. Nó còn quy định cách server phản hồi qua HTTP.

Một ví dụ hợp đồng minh họa:

| Tình huống | Status | Error code |
|---|---:|---|
| JSON sai cú pháp hoặc schema không hợp lệ | 400 | INVALID_REQUEST |
| Token thiếu hoặc không hợp lệ | 401 | UNAUTHENTICATED |
| Không có quyền sử dụng tài khoản | 403 | FORBIDDEN |
| Tài khoản nguồn không tồn tại | 404 | SOURCE_ACCOUNT_NOT_FOUND |
| Quy tắc nghiệp vụ không được đáp ứng | 422 | BUSINESS_RULE_VIOLATION |
| Xung đột trạng thái hoặc idempotency key | 409 | CONFLICT |

Đây là lựa chọn minh họa, không phải quy ước bắt buộc cho mọi API. Một hệ thống có thể dùng 400 hoặc 409 cho một số trường hợp khác tùy hợp đồng đã công bố.

Test cần xác minh:
- Status code.
- Content-Type.
- Error body schema.
- Error code.
- Thông điệp đủ rõ nhưng không lộ dữ liệu nhạy cảm.
- Không có side effect ngoài dự kiến.

Không chỉ kiểm tra “status khác 200”. Một lỗi sai status hoặc sai error code có thể làm client xử lý sai, retry không đúng hoặc hiển thị thông báo không phù hợp.

## 10. Kiểm tra request và response schema riêng biệt

Request schema và response schema phục vụ hai phía khác nhau.

### 10.1. Request schema

Bảo vệ provider khỏi dữ liệu không đúng cấu trúc và giúp client hiểu payload hợp lệ. Test có thể kiểm tra:
- Required fields.
- Kiểu dữ liệu.
- Enum.
- Pattern.
- Min/max.
- Cấu trúc lồng nhau.
- Thuộc tính không được phép.
- Conditional shape.

### 10.2. Response schema

Bảo vệ client khỏi thay đổi response ngoài hợp đồng. Test có thể kiểm tra:
- Trường bắt buộc luôn có.
- Kiểu dữ liệu ổn định.
- Nullability đúng.
- Enum status được công bố.
- Error body theo schema.
- Không có trường nội bộ bị lộ.
- Response pagination có cursor hoặc metadata đúng cấu trúc.

### 10.3. Response schema pass nhưng response vẫn sai

Ví dụ, response:

~~~json
{
  "transactionId": "TR-100",
  "status": "COMPLETED",
  "amount": "100.00",
  "currency": "VND"
}
~~~

Có thể đúng schema nhưng vẫn sai nếu:
- Giao dịch thực tế đang FAILED.
- Amount thực tế được ghi nhận là 90.00.
- transactionId thuộc giao dịch khác.
- Currency không khớp tài khoản.
- Giao dịch đã được ghi hai lần.

Vì vậy, response schema cần kết hợp với kiểm tra ngữ nghĩa và trạng thái.

## 11. Contract testing giữa consumer và provider

Contract testing xác minh consumer và provider thống nhất về cách giao tiếp.

- **Consumer contract:** điều consumer cần từ API, ví dụ path, method, header, request fields và response fields mà client sử dụng.
- **Provider verification:** provider xác minh implementation đáp ứng các tương tác đã công bố.
- **Schema contract:** kiểm tra cấu trúc request/response.
- **Semantic contract:** kiểm tra ý nghĩa của trường, điều kiện, status và hành vi.
- **Integration test:** kiểm tra các thành phần thực sự phối hợp trong môi trường gần thực tế.

Consumer contract có thể phát hiện provider xóa trường mà client đang dùng. Nhưng một contract chỉ kiểm tra response có field status kiểu string vẫn có thể bỏ sót việc provider trả status COMPLETED trong khi giao dịch thất bại.

Cần bổ sung các ví dụ hoặc provider state có expected semantic cụ thể.

### 11.1. Provider state

Khi kiểm tra tương tác, provider cần trạng thái ban đầu xác định. Ví dụ:
- Tài khoản A tồn tại, ACTIVE và có số dư 500.
- Tài khoản B tồn tại, ACTIVE.
- Người gọi được quyền chuyển tiền từ A.

Provider verification chạy request và kiểm tra response theo hợp đồng. Test state cần dọn dữ liệu hoặc reset để các lần chạy độc lập.

Không nên để contract test phụ thuộc dữ liệu production hoặc trạng thái ngẫu nhiên không kiểm soát.

### 11.2. Contract versioning

Khi schema hoặc semantics thay đổi:
- Thêm trường optional thường ít rủi ro hơn thêm trường required.
- Đổi kiểu dữ liệu có thể phá consumer.
- Thu hẹp enum có thể khiến client cũ không xử lý được giá trị.
- Đổi error code có thể thay đổi luồng xử lý.
- Thay quy tắc idempotency có thể làm phát sinh tác động trùng.
- Đổi ý nghĩa status mà giữ nguyên kiểu string vẫn là thay đổi hợp đồng.

Kiểm tra tương thích cần xem cả schema và ngữ nghĩa. Một thay đổi không làm schema validator báo lỗi vẫn có thể là breaking change đối với consumer.

## 12. Trình tự kiểm tra và phân loại lỗi

Một pipeline kiểm tra API có thể đi theo thứ tự:

1. Parse HTTP và JSON.
2. Kiểm tra header, method, path và content type.
3. Kiểm tra request schema.
4. Kiểm tra các điều kiện ngữ nghĩa tĩnh.
5. Xác thực danh tính và quyền truy cập.
6. Kiểm tra trạng thái và quy tắc nghiệp vụ.
7. Thực hiện hành động.
8. Kiểm tra response schema.
9. Kiểm tra response semantic.
10. Kiểm tra trạng thái và tác động phụ.

Đây là một trình tự tham khảo. Hệ thống thực tế có thể xác thực danh tính trước khi đọc body hoặc tổ chức validation khác. Điều quan trọng là các lớp có trách nhiệm rõ và lỗi được trả theo hợp đồng.

### 12.1. Vì sao cần phân loại lỗi?

Nếu payload sai JSON, API không nên truy cập domain service với dữ liệu chưa parse được. Nếu payload đúng schema nhưng số dư không đủ, lỗi nên phản ánh quy tắc nghiệp vụ đã công bố.

Phân loại rõ giúp:
- Client biết có nên sửa request hay thử lại.
- QA biết test đang kiểm tra lớp nào.
- Developer tìm đúng thành phần xử lý.
- Log và metric có ý nghĩa hơn.
- API không vô tình trả lỗi nội bộ cho dữ liệu đầu vào bình thường.

### 12.2. Không để validation tạo tác động phụ

Request bị từ chối ở schema hoặc semantic validation thường không được tạo giao dịch hoặc thay đổi số dư. Test cần xác minh hậu điều kiện này, nhất là khi validation diễn ra sau một phần xử lý.

Nếu API có quy tắc ghi audit log cho request bị từ chối, đó là tác động được phép và cần kiểm tra riêng. Không nên giả định mọi request bị từ chối đều không có bất kỳ ghi nhận nào; hãy dựa vào hợp đồng.

## 13. Các kỹ thuật thiết kế test bổ trợ

Schema và semantic validation có thể kết hợp với các kỹ thuật thiết kế test khác.

| Kỹ thuật | Ứng dụng với API |
|---|---|
| Phân lớp tương đương | Nhóm payload đúng schema, sai kiểu, thiếu trường, sai enum |
| Giá trị biên | Min/max, độ dài chuỗi, số chữ số thập phân, giới hạn mảng |
| Bảng quyết định | Kết hợp trạng thái tài khoản, quyền, số dư và currency |
| Chuyển trạng thái | Kiểm tra request hợp lệ theo trạng thái đơn hoặc tài khoản |
| Kiểm thử tổ hợp | Kết hợp header, query, payload và cấu hình |
| Property-based testing | Kiểm tra invariant trên nhiều request hợp lệ |
| Fuzzing | Tạo payload bất thường, sai encoding, kích thước và cấu trúc |
| Mutation testing | Đánh giá test có phát hiện thay đổi trong validation rule hay không |
| Differential testing | So sánh nhiều implementation hoặc phiên bản theo cùng hợp đồng |

Không cần dùng mọi kỹ thuật cho mỗi endpoint. Chọn theo độ phức tạp, rủi ro, loại dữ liệu và hành vi cần xác minh.

## 14. Những lỗi thường gặp khi kiểm tra schema và semantics

- **Coi schema pass là request hợp lệ:** schema chỉ xác minh những điều được biểu diễn và thực thi trong schema. Hãy bổ sung kiểm tra nghiệp vụ, quyền và trạng thái.
- **Coi schema chỉ kiểm tra kiểu dữ liệu:** schema còn hỗ trợ required, enum, pattern, giới hạn, cấu trúc lồng và một số điều kiện phụ thuộc.
- **Giả định format luôn được kiểm tra:** validator có thể chỉ coi format là annotation. Hãy xác minh cấu hình và test format assertion.
- **Dùng schema để kiểm tra database:** schema không biết tài khoản có tồn tại hoặc còn hoạt động. Hãy kiểm tra qua domain/service phù hợp.
- **Bỏ qua quan hệ giữa các trường:** từng trường hợp lệ nhưng kết hợp lại có thể vô nghĩa. Hãy tạo test cho các quan hệ như nguồn khác đích hoặc ngày kết thúc sau ngày bắt đầu.
- **Chỉ test request schema:** response có thể sai kiểu, thiếu trường hoặc lộ dữ liệu. Hãy kiểm tra cả response schema.
- **Chỉ kiểm tra response schema:** body đúng cấu trúc vẫn có thể chứa status hoặc số tiền sai. Hãy kiểm tra semantic result.
- **Chỉ kiểm tra status code:** status đúng nhưng error code, body hoặc side effect có thể sai. Hãy kiểm tra toàn bộ phần hợp đồng có ý nghĩa.
- **Không kiểm tra trạng thái sau request:** response thành công không chứng minh dữ liệu được cập nhật đúng. Hãy xác minh hậu điều kiện.
- **Không kiểm tra request bị từ chối có side effect:** validation có thể xảy ra quá muộn. Hãy xác minh giao dịch và số dư không bị thay đổi ngoài hợp đồng.
- **Dùng cùng fixture cho mọi trạng thái:** test có thể không tạo đúng điều kiện. Hãy chuẩn bị provider state riêng.
- **Không kiểm tra idempotency:** retry có thể tạo giao dịch trùng. Hãy test cùng key, payload giống và payload khác.
- **Coi contract test thay thế integration test:** contract test có thể không kiểm tra đầy đủ database, queue hoặc transaction. Hãy bổ sung integration test theo rủi ro.
- **Không quản lý thay đổi ngữ nghĩa:** schema giữ nguyên nhưng ý nghĩa field hoặc status đổi. Hãy review cả điều khoản semantic khi versioning.
- **Không lưu nguồn quy tắc:** expected trở nên khó xác minh. Hãy liên kết test tới requirement hoặc contract clause.

## 15. Checklist trước khi bàn giao bộ test API

### Request schema
- Body và content type được xác định.
- Trường bắt buộc, kiểu và nullability được kiểm tra.
- Enum, pattern và giới hạn có test hợp lệ/không hợp lệ.
- Trường lạ được xử lý theo hợp đồng.
- Format assertion của validator được xác minh.
- Cấu trúc lồng và điều kiện khai báo được kiểm tra.

### Semantic contract
- Quan hệ giữa các trường được kiểm tra.
- Quy tắc nghiệp vụ và miền giá trị được kiểm tra.
- Trạng thái ban đầu và trạng thái sau request được xác định.
- Xác thực và phân quyền được kiểm tra.
- Hạn mức, số dư, quyền sở hữu và trạng thái có dữ liệu phù hợp.
- Retry và idempotency được kiểm tra khi áp dụng.

### Response contract
- Status code và Content-Type đúng.
- Response body tuân schema.
- Giá trị và status có ý nghĩa đúng.
- Error code phù hợp với nguyên nhân.
- Không rò rỉ dữ liệu.
- Tác động phụ và hậu điều kiện được xác minh.

### Truy vết và vận hành
- Mỗi test có ID và contract/requirement ID.
- Expected result có nguồn xác nhận.
- Provider state có thể tái lập.
- Test không phụ thuộc dữ liệu production.
- Test có cleanup hoặc reset phù hợp.
- Phạm vi schema và semantic được báo cáo riêng.
- Thay đổi hợp đồng có đánh giá tương thích.

## 16. Nguyên tắc thực hành

Hãy bắt đầu bằng cách xác định API công bố cấu trúc nào và quy tắc nào quyết định request có ý nghĩa. Dùng schema để kiểm tra hình dạng, kiểu, trường bắt buộc, giới hạn và các điều kiện khai báo có thể mô tả tĩnh. Dùng kiểm tra ngữ nghĩa để xác minh quan hệ giữa dữ liệu, quy tắc nghiệp vụ, quyền, trạng thái và tác động của request.

Với mỗi test, hãy ghi rõ lớp kiểm tra, input, trạng thái ban đầu, expected result và nguồn quy tắc. Một request có thể pass schema nhưng fail semantic; một response có thể pass schema nhưng vẫn sai ý nghĩa. Khi kiểm tra cả hai lớp cho request và response, đồng thời xác minh trạng thái sau hành động, bộ test có thể phát hiện lỗi cấu trúc, lỗi nghiệp vụ và vi phạm hợp đồng giữa consumer với provider.
