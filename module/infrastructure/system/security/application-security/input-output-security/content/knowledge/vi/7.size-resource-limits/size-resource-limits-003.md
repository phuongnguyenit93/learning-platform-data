# Giới hạn độ sâu JSON và nested structure

## Mục tiêu

JSON là định dạng trao đổi dữ liệu phổ biến, nhưng một tài liệu JSON hợp lệ về cú pháp vẫn có thể gây hại nếu cấu trúc quá sâu, có quá nhiều phần tử hoặc chứa những nhánh lồng nhau rất lớn. Parser, bộ kiểm tra schema và logic nghiệp vụ có thể tiêu thụ nhiều bộ nhớ, CPU hoặc ngăn xếp khi xử lý các cấu trúc này. Vì vậy, kiểm soát đầu vào JSON cần giới hạn độ sâu và kích thước cấu trúc ngay trong quá trình tiếp nhận, trước khi dữ liệu kích hoạt các bước xử lý tốn kém.

Sau bài học này, bạn có thể:

- Giải thích rủi ro của JSON lồng sâu và nested structure quá lớn.
- Định nghĩa rõ cách đếm độ sâu và đặt giới hạn phù hợp cho từng loại cấu trúc.
- Kết hợp giới hạn byte, độ sâu, số nút, số phần tử và kích thước chuỗi.
- Áp dụng giới hạn ngay ở parser hoặc luồng đọc dữ liệu, không chỉ sau khi parse xong.
- Kiểm thử các cấu trúc biên và thiết kế phản hồi lỗi an toàn.

## 1. Vì sao JSON lồng sâu là rủi ro

JSON cho phép object và array chứa các giá trị khác, bao gồm object hoặc array khác. Một request có thể lồng nhiều tầng dù tổng số byte không lớn. Ví dụ:

```json
{
  "profile": {
    "preferences": {
      "notifications": {
        "email": {
          "enabled": true
        }
      }
    }
  }
}
```

Đây là cấu trúc nhỏ và dễ đọc. Tuy nhiên, một đầu vào có hàng nghìn tầng lồng nhau có thể làm parser hoặc hàm xử lý đệ quy vượt giới hạn stack, gây lỗi hoặc làm tiến trình bị dừng. Cấu trúc có rất nhiều nhánh và phần tử có thể tạo áp lực bộ nhớ, khiến bước validate, ánh xạ object, ghi log hoặc lưu database tốn nhiều tài nguyên.

Các rủi ro thường gặp:

| Dạng đầu vào | Hệ quả có thể xảy ra |
| --- | --- |
| Object/array lồng rất sâu | Stack overflow, parser từ chối, lỗi khi duyệt đệ quy |
| Mảng có rất nhiều phần tử | Tăng bộ nhớ, số truy vấn hoặc số thao tác nghiệp vụ |
| Object có rất nhiều thuộc tính | Tăng chi phí parse, validate, tra cứu và serialize |
| Nhiều nhánh lồng nhau, mỗi nhánh chứa nhiều phần tử | Số nút tăng nhanh, làm tăng thời gian xử lý |
| Chuỗi lớn nằm trong cấu trúc | Tăng kích thước bộ nhớ và chi phí sao chép/ghi log |
| JSON nén có tỷ lệ giải nén rất cao | Dữ liệu sau giải nén lớn hơn nhiều so với dữ liệu truyền qua mạng |

JSON hợp lệ không đồng nghĩa với request an toàn. Kiểm tra kiểu và trường theo schema là cần thiết, nhưng ứng dụng còn phải đặt ngân sách tài nguyên cho toàn bộ cấu trúc.

## 2. Độ sâu JSON là gì?

Độ sâu (depth) mô tả số cấp object/array lồng nhau từ gốc tới một giá trị. Cần quy định một cách đếm nhất quán vì các thư viện có thể định nghĩa hoặc hiển thị độ sâu theo cách khác nhau.

Ví dụ, nếu quy ước object hoặc array gốc có độ sâu 1:

```json
{
  "account": {
    "settings": {
      "theme": "dark"
    }
  }
}
```

- Object gốc có độ sâu 1.
- Object `account` có độ sâu 2.
- Object `settings` có độ sâu 3.
- Giá trị `theme` nằm trong object ở độ sâu 3.

Trong quy ước này, cấu trúc có độ sâu tối đa là 3. Một số parser đếm theo số lần đi qua container hoặc tính giá trị lá khác nhau; do đó, hợp đồng nội bộ phải nêu rõ quy tắc, và cấu hình parser phải được kiểm tra bằng các test tương ứng.

Độ sâu không phải số phần tử. Một object có 5 thuộc tính ở cùng cấp có thể chỉ có độ sâu 1, nhưng vẫn cần giới hạn số thuộc tính. Ngược lại, một chuỗi object mỗi object chỉ có một thuộc tính có thể có độ sâu lớn dù tổng số thuộc tính không nhiều. Vì vậy, cần giới hạn cả độ sâu và số nút.

## 3. Đặt giới hạn cho nested structure

### 3.1. Xác định ngân sách theo cấu trúc thực tế

Không có một giá trị max depth phù hợp cho mọi API. Một endpoint nhận hồ sơ người dùng có thể chỉ cần vài tầng; endpoint nhập biểu mẫu động hoặc cây phân cấp có thể cần sâu hơn. Hãy dựa vào schema và nhu cầu thực tế để đặt giới hạn nhỏ nhất vẫn đáp ứng chức năng.

Một hợp đồng JSON nên xem xét các giới hạn sau:

| Giới hạn | Đo lường | Mục đích |
| --- | --- | --- |
| Request bytes | Tổng số byte nhận được | Giới hạn lượng dữ liệu phải tiếp nhận |
| Decompressed bytes | Tổng byte sau giải nén | Ngăn dữ liệu nén phình lớn trong bộ nhớ |
| Max depth | Số cấp object/array lồng nhau | Ngăn cấu trúc quá sâu |
| Max total nodes | Tổng số object, array và giá trị trong cây | Giới hạn độ lớn tổng thể |
| Max properties | Số thuộc tính trong một object | Ngăn object quá rộng |
| Max items | Số phần tử trong một array | Giới hạn collection |
| Max string bytes | Số byte của từng chuỗi | Giới hạn trường văn bản riêng lẻ |
| Max aggregate string bytes | Tổng byte của mọi chuỗi | Giới hạn tổng bộ nhớ dành cho văn bản |

Ví dụ, một endpoint có thể quy định request tối đa 1 MiB, độ sâu tối đa 12, không quá 5.000 nút, mỗi object tối đa 100 thuộc tính và mỗi array tối đa 500 phần tử. Đây chỉ là giá trị minh họa; con số thực tế phải được đo và điều chỉnh theo schema, tải hệ thống và ngân sách tài nguyên.

### 3.2. Giới hạn ở nhiều tầng

Một giới hạn ở tầng API không tự bảo vệ mọi thành phần xử lý. Hãy áp dụng ngân sách tại các ranh giới liên quan:

- **Gateway/web server:** giới hạn kích thước request, thời gian đọc và loại content encoding được hỗ trợ.
- **Body reader:** đếm số byte thực nhận, kể cả khi request dùng truyền theo chunk và không có `Content-Length` đáng tin cậy.
- **Giải nén:** giới hạn cả kích thước sau giải nén và tỷ lệ nở; không giải nén toàn bộ vào bộ nhớ trước khi kiểm tra.
- **JSON parser:** cấu hình giới hạn độ sâu, độ dài token/chuỗi hoặc các giới hạn parser hỗ trợ.
- **Schema validator:** giới hạn số phần tử, thuộc tính, kiểu và trường hợp lồng nhau theo hợp đồng endpoint.
- **Logic nghiệp vụ:** giới hạn số thao tác, số truy vấn và số lần gọi dịch vụ ngoài phát sinh từ dữ liệu.
- **Serializer/response:** giới hạn kích thước và độ sâu đầu ra để tránh lỗi khi serialize dữ liệu nội bộ hoặc dữ liệu đã lưu.

Nếu parser không có tùy chọn giới hạn độ sâu, cân nhắc parser hỗ trợ giới hạn, parser streaming hoặc một cơ chế đọc có thể dừng sớm khi vượt ngân sách. Không đợi đến khi toàn bộ object đã được tạo trong bộ nhớ mới kiểm tra độ sâu.

## 4. Kiểm tra trong và sau khi parse

### 4.1. Ưu tiên giới hạn ngay trong parser

Khi parser hỗ trợ `maxDepth` hoặc tùy chọn tương đương, cấu hình giới hạn theo hợp đồng của endpoint. Khi parser gặp container vượt độ sâu cho phép, dừng xử lý và trả lỗi validation. Kiểm tra tài liệu thư viện để hiểu chính xác parser đếm độ sâu như thế nào và liệu giới hạn có áp dụng cho cả object lẫn array hay không.

Kiểm tra sau parse vẫn hữu ích để áp dụng giới hạn theo schema, nhưng có hạn chế: parser đã phải đọc và tạo cấu trúc trước khi ứng dụng duyệt nó. Nếu dữ liệu đã làm cạn stack hoặc bộ nhớ trong bước parse, bước kiểm tra sau đó không thể bảo vệ parser.

### 4.2. Duyệt cấu trúc có giới hạn

Nếu cần kiểm tra thêm số nút, số thuộc tính hoặc tổng byte chuỗi, có thể duyệt cây JSON sau parse. Ưu tiên cách duyệt lặp với stack do ứng dụng quản lý, đồng thời dừng ngay khi một ngân sách bị vượt. Cách này giúp tránh dùng đệ quy không giới hạn trong chính bộ kiểm tra.

Pseudocode minh họa:

```text
limits = {
    maxDepth: 12,
    maxNodes: 5000,
    maxPropertiesPerObject: 100,
    maxItemsPerArray: 500,
    maxStringBytes: 16384
}

stack = [(root, 0)]  # parent container depth; root container becomes depth 1
nodeCount = 0

while stack is not empty:
    (value, parentDepth) = stack.pop()
    nodeCount += 1

    if nodeCount > limits.maxNodes:
        reject("json_too_many_nodes")

    if value is object:
        depth = parentDepth + 1
        if depth > limits.maxDepth:
            reject("json_too_deep")
        if value.propertyCount > limits.maxPropertiesPerObject:
            reject("too_many_properties")
        for each child in value.values:
            stack.push((child, depth))

    else if value is array:
        depth = parentDepth + 1
        if depth > limits.maxDepth:
            reject("json_too_deep")
        if value.itemCount > limits.maxItemsPerArray:
            reject("too_many_items")
        for each child in value:
            stack.push((child, depth))

    else if value is string:
        if utf8ByteLength(value) > limits.maxStringBytes:
            reject("string_too_large")
```

Đây là pseudocode; triển khai thực tế cần định nghĩa chính xác việc tính `nodeCount`, độ sâu của root, byte chuỗi và cách xử lý giá trị null/số/boolean. Nếu cần giới hạn tổng byte của tất cả chuỗi, hãy cộng dồn và kiểm tra ngân sách tổng ngoài giới hạn từng chuỗi.

### 4.3. Không dùng đệ quy không giới hạn

Các hàm xử lý JSON thường được viết theo kiểu gọi lại chính mình cho mỗi object hoặc array con. Cách này dễ đọc nhưng có thể vượt giới hạn stack nếu dữ liệu lồng sâu. Nếu cấu trúc có độ sâu tối đa được bảo đảm nhỏ và parser đã áp dụng giới hạn, đệ quy có thể phù hợp; nếu không, dùng vòng lặp và stack tường minh, hoặc giới hạn độ sâu trước khi gọi logic đệ quy.

Hãy áp dụng cùng nguyên tắc cho các bước khác như ánh xạ object, kiểm tra quyền, chuyển đổi DTO, tính toán cây và serialize. Một parser an toàn không bảo đảm hàm nghiệp vụ phía sau cũng chịu được cấu trúc sâu.

## 5. JSON Schema và giới hạn độ sâu

JSON Schema hữu ích để mô tả kiểu, trường bắt buộc, số thuộc tính và số phần tử. Ví dụ:

```json
{
  "type": "object",
  "maxProperties": 20,
  "properties": {
    "children": {
      "type": "array",
      "maxItems": 100,
      "items": {
        "type": "object",
        "maxProperties": 10
      }
    }
  }
}
```

Các từ khóa `maxProperties` và `maxItems` giới hạn độ rộng của object và array tại vị trí được áp dụng. Chúng không tạo ra một giới hạn độ sâu tổng quát cho mọi JSON. Nếu schema dùng `$ref`, `$defs` hoặc cấu trúc đệ quy, việc lặp lại schema không tự giới hạn số lần lồng nhau trong dữ liệu.

Do đó, cần kết hợp JSON Schema với giới hạn parser hoặc bộ kiểm tra cấu trúc riêng. Không giả định rằng schema hợp lệ hoặc validator hoàn tất thành công có nghĩa tài liệu đã nằm trong ngân sách tài nguyên của hệ thống.

## 6. Cẩn trọng với cấu trúc đệ quy và mô hình dữ liệu

Một số API nhận cây phân cấp như danh mục, sơ đồ tổ chức, thư mục hoặc câu trả lời biểu mẫu. Mỗi nút có thể chứa danh sách con, tạo ra cấu trúc đệ quy tự nhiên. Hãy xác định rõ:

- Độ sâu tối đa của cây.
- Số con tối đa của mỗi nút.
- Tổng số nút tối đa trên toàn cây.
- Kích thước tối đa của dữ liệu ở mỗi nút.
- Có cho phép tham chiếu vòng hay chỉ biểu diễn cây không có chu trình.

JSON thuần không có tham chiếu đối tượng chuẩn như một số định dạng đồ thị, nhưng ứng dụng có thể dùng ID trong các trường để tham chiếu lẫn nhau. Khi dựng đồ thị từ ID, phải phát hiện chu trình nếu nghiệp vụ yêu cầu cấu trúc cây. Cũng cần tránh thuật toán duyệt lặp vô hạn khi dữ liệu tham chiếu tạo chu trình.

Không tự động ánh xạ dữ liệu JSON tùy ý thành kiểu lớp hoặc đối tượng theo tên kiểu do client cung cấp. Dùng schema và kiểu DTO cụ thể được ứng dụng cho phép. Điều này giúp tránh việc dữ liệu điều khiển cơ chế khởi tạo đối tượng hoặc kích hoạt logic không dự kiến.

## 7. Giải nén và giới hạn kích thước thực

Nếu API chấp nhận `gzip` hoặc một content encoding khác, kích thước truyền trên mạng có thể nhỏ hơn nhiều so với dữ liệu sau giải nén. Giới hạn `Content-Length` đơn thuần không bảo đảm giới hạn bộ nhớ parser sẽ sử dụng.

Hãy đếm byte trong luồng sau giải nén và dừng khi vượt giới hạn. Có thể giới hạn thêm tỷ lệ giữa số byte giải nén và số byte nén, thời gian giải nén và số tầng xử lý. Không đọc toàn bộ dữ liệu nén vào bộ nhớ rồi mới giải nén, và không để một request giữ tài nguyên vô thời hạn.

Sau khi đọc body, parser vẫn cần giới hạn độ sâu và cấu trúc. Một payload nhỏ có thể chứa nhiều dấu ngoặc lồng sâu; một payload lớn có thể chứa mảng rất rộng. Giới hạn byte và giới hạn cấu trúc bảo vệ các dạng chi phí khác nhau.

## 8. Phản hồi lỗi và quan sát vận hành

Khi vượt giới hạn, dừng xử lý và trả lỗi client có thể hiểu, chẳng hạn `request_too_large`, `json_too_deep`, `json_too_many_nodes` hoặc `too_many_items`. Có thể dùng HTTP 413 cho nội dung vượt giới hạn kích thước request và HTTP 400 cho JSON không hợp lệ hoặc vi phạm cấu trúc theo hợp đồng; mã trạng thái cụ thể cần thống nhất với API.

Thông báo không nên chứa stack trace, dữ liệu JSON đầy đủ hoặc thông tin nội bộ của parser. Log nên ghi mã lỗi, endpoint, request ID, giới hạn bị vi phạm và số đo cần thiết. Tránh ghi nguyên payload không tin cậy vào log vì payload có thể rất lớn, chứa dữ liệu nhạy cảm hoặc ký tự điều khiển.

Theo dõi số lần request vượt giới hạn, độ sâu lớn nhất được quan sát, số byte sau giải nén, thời gian parse và tỷ lệ lỗi. Các số đo giúp điều chỉnh giới hạn theo dữ liệu thật, đồng thời nhận diện hành vi lạm dụng. Không tăng giới hạn chỉ để che lỗi thiết kế hoặc một endpoint đang thực hiện quá nhiều công việc.

## 9. Ví dụ hợp đồng cho API nhận cây danh mục

Giả sử một endpoint nhận cây danh mục có tối đa 6 tầng, mỗi nút có tối đa 30 nút con, tổng cộng tối đa 1.000 nút và tên nút tối đa 120 code point. Hợp đồng có thể nêu:

```text
request:
  maxBytes: 512 KiB
  maxDecompressedBytes: 2 MiB
  maxDepth: 6
  maxTotalNodes: 1000

node:
  type: object
  required: ["name"]
  maxProperties: 3
  name:
    type: string
    minLength: 1
    maxLength: 120
  children:
    type: array
    maxItems: 30
```

Đây là mô tả hợp đồng, không phải cú pháp JSON Schema hoàn chỉnh. `maxDepth` và `maxTotalNodes` cần được thực thi bằng cấu hình parser hoặc bộ kiểm tra cấu trúc bổ sung. Khi xử lý, máy chủ cần kiểm tra tổng số nút trên toàn cây, không chỉ kiểm tra số con của từng nút. Nếu mỗi nút có 30 con, nhiều tầng có thể tạo ra số nút lớn hơn rất nhiều so với 30.

## 10. Kiểm thử giá trị biên

Hãy xây dựng bộ kiểm thử gồm dữ liệu hợp lệ và các trường hợp vượt giới hạn:

| Nhóm | Trường hợp thử | Kết quả mong đợi |
| --- | --- | --- |
| Depth | Độ sâu max - 1, đúng max, max + 1 | Chấp nhận trong giới hạn; từ chối vượt giới hạn |
| Root | Root là object, array hoặc scalar theo hợp đồng | Chỉ chấp nhận loại root được API cho phép |
| Width | Object có đúng maxProperties và vượt một thuộc tính | Từ chối object quá rộng |
| Array | Mảng rỗng, đúng maxItems, maxItems + 1 | Thực thi min/max theo schema |
| Total nodes | Nhiều nhánh nhỏ nhưng tổng nút vượt giới hạn | Dừng khi vượt ngân sách tổng |
| String | Chuỗi đúng giới hạn byte và vượt một byte | Từ chối chuỗi quá lớn |
| Decompression | Payload nén có kích thước sau giải nén vượt mức | Dừng giải nén trước khi tiêu thụ quá ngân sách |
| Malformed JSON | Thiếu dấu đóng, token sai hoặc cú pháp không hợp lệ | Từ chối an toàn, không tiếp tục xử lý |
| Recursion | Cây tham chiếu tạo chu trình trong mô hình ứng dụng | Phát hiện chu trình hoặc từ chối theo hợp đồng |
| Concurrency/load | Nhiều request lớn cùng lúc | Hệ thống giữ được ngân sách CPU, bộ nhớ và thời gian |

Kiểm tra parser có dừng sớm khi vượt giới hạn và giải phóng tài nguyên sau lỗi. Kiểm thử cả các bước sau parse như validator, mapper, logger và serializer. Một request bị từ chối đúng ở parser vẫn có thể gây lỗi nếu mã xử lý ngoại lệ cố serialize hoặc ghi log toàn bộ payload.

## 11. Danh sách rà soát khi triển khai

- API đã quy định loại root, độ sâu tối đa và cách đếm depth chưa?
- Có giới hạn tổng byte request và byte sau giải nén không?
- Parser có dừng trước khi tạo cấu trúc vượt độ sâu hoặc kích thước cho phép không?
- Có giới hạn số nút, số thuộc tính, số phần tử và kích thước chuỗi không?
- Schema validator và logic nghiệp vụ có dùng cùng ngân sách cấu trúc không?
- Các hàm duyệt cây có tránh đệ quy không giới hạn không?
- Có phát hiện chu trình khi ứng dụng dựng đồ thị từ ID tham chiếu không?
- Có giới hạn số thao tác DB, dịch vụ ngoài và thời gian xử lý phát sinh từ request không?
- Lỗi có được trả gọn và log an toàn mà không ghi nguyên payload không?
- Bộ kiểm thử có độ sâu max/max+1, cấu trúc rộng, tổng nút lớn, dữ liệu nén và tải đồng thời không?

Giới hạn độ sâu JSON và nested structure cần được thực thi từ lúc đọc dữ liệu đến các bước xử lý tiếp theo. Kết hợp giới hạn byte, độ sâu, số nút, số phần tử và ngân sách công việc giúp ứng dụng xử lý dữ liệu không tin cậy trong phạm vi tài nguyên có thể dự đoán.
