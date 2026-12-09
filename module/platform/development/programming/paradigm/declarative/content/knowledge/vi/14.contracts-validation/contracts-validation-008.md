# Thông báo vi phạm, đường dẫn dữ liệu và kết quả có cấu trúc

## 1. Vì sao thông báo lỗi cũng cần một hợp đồng?

Một chương trình khai báo nhận đầu vào là dữ liệu, biểu thức, quy tắc hoặc mô tả trạng thái mong muốn. Engine phân tích đầu vào, kiểm tra hợp đồng, suy luận hoặc lập kế hoạch rồi trả kết quả. Khi đầu vào không hợp lệ, người gọi cần biết điều gì sai, sai ở đâu và có thể sửa như thế nào.

Thông báo chỉ có một chuỗi như "Invalid input" không đủ cho một giao diện cần đánh dấu trường lỗi, cho một API client cần phân loại lỗi, hoặc cho một pipeline cần thống kê loại vi phạm. Nếu client phải phân tích câu tiếng Anh để đoán lỗi, thay đổi cách diễn đạt có thể làm hỏng tích hợp.

Một hợp đồng lỗi tốt tách ít nhất bốn nội dung:

- **Mã lỗi hoặc mã vi phạm:** định danh ổn định để chương trình phân loại.
- **Đường dẫn:** vị trí của dữ liệu hoặc biểu thức gây ra vấn đề.
- **Thông điệp:** giải thích cho người dùng bằng ngôn ngữ dễ hiểu.
- **Thông tin bổ sung:** tham số, mức độ, nguồn phát hiện, tài liệu hoặc gợi ý sửa.

Kết quả thành công cũng cần cấu trúc rõ ràng. Người gọi phải phân biệt được kết quả hợp lệ, kết quả bị từ chối do vi phạm, kết quả chưa hoàn tất vì lỗi vận hành và kết quả một phần nếu nghiệp vụ cho phép.

Trong lập trình khai báo, đây là một phần của ngữ nghĩa chương trình: engine không chỉ trả ra dữ liệu, mà còn cần diễn đạt vì sao đặc tả được chấp nhận, bị từ chối hoặc chưa thể thực hiện.

## 2. Phân biệt các giai đoạn có thể phát sinh lỗi

Không phải mọi lỗi đều là lỗi validation. Một pipeline thường có nhiều giai đoạn:

~~~text
Chuỗi đầu vào / request
        |
        v
Parse và giải mã
        |
        v
Kiểm tra schema và kiểu
        |
        v
Kiểm tra ngữ nghĩa và quy tắc nghiệp vụ
        |
        v
Kiểm tra quyền và policy
        |
        v
Lập kế hoạch / thực thi
        |
        v
Kiểm tra kết quả và trạng thái sau thực thi
~~~

Ví dụ với một yêu cầu tạo dịch vụ:

- JSON không đóng dấu ngoặc đúng là lỗi parse.
- Trường replicas có chuỗi thay vì số nguyên là lỗi kiểu hoặc schema.
- replicas bằng 0 có thể là lỗi miền giá trị hoặc quy tắc nghiệp vụ.
- Người gọi không có quyền tạo dịch vụ là lỗi authorization.
- Hệ thống hết quota khi cấp tài nguyên là lỗi thực thi hoặc điều kiện vận hành.
- Tài nguyên được tạo nhưng không vượt readiness là trạng thái chưa đạt mục tiêu, có thể cần retry hoặc báo blocked.

Phân loại đúng giúp chọn cách xử lý. Lỗi cú pháp thường cần sửa request; lỗi quyền cần thay đổi quyền; lỗi tạm thời có thể retry; lỗi trạng thái chưa sẵn sàng cần theo dõi tiến trình.

## 3. Validation, policy, authorization và execution error

| Nhóm | Câu hỏi | Ví dụ | Cách xử lý thường gặp |
| --- | --- | --- | --- |
| Parse error | Đầu vào có thể được đọc thành cấu trúc không? | JSON sai cú pháp, DSL thiếu dấu ngoặc | Sửa cú pháp |
| Schema/type violation | Cấu trúc và kiểu có đúng hợp đồng không? | Thiếu trường bắt buộc, sai kiểu | Sửa dữ liệu |
| Semantic violation | Giá trị có ý nghĩa trong miền không? | Ngày kết thúc trước ngày bắt đầu | Sửa tổ hợp giá trị |
| Business rule violation | Yêu cầu có thỏa quy tắc nghiệp vụ không? | Đơn hàng vượt hạn mức | Điều chỉnh nghiệp vụ hoặc xin ngoại lệ |
| Policy violation | Yêu cầu có tuân thủ chính sách không? | Image không được phê duyệt | Chọn cấu hình được phép hoặc xin duyệt |
| Authorization failure | Chủ thể có quyền thực hiện không? | User không được sửa resource | Cấp quyền phù hợp |
| Conflict | Trạng thái đã thay đổi khiến thao tác không còn áp dụng được? | Version cũ ghi đè version mới | Đọc lại và giải quyết conflict |
| Execution/operational error | Hệ thống có thực hiện được không? | Timeout, quota hết, provider unavailable | Retry, xử lý phụ thuộc hoặc can thiệp |
| Postcondition failure | Kết quả có đạt điều kiện sau thực thi không? | Workload không Ready | Theo dõi, retry hoặc rollback theo chính sách |

Một lỗi có thể liên quan nhiều tầng. Ví dụ một giá trị hợp lệ về schema nhưng vi phạm policy; hoặc một yêu cầu hợp lệ nhưng bị từ chối do quyền. API nên báo đúng tầng phát hiện thay vì gộp mọi trường hợp thành "invalid request".

## 4. Một violation có cấu trúc gồm những gì?

Một đối tượng vi phạm có thể được mô hình hóa như sau:

~~~json
{
  "code": "ORDER_TOTAL_EXCEEDS_LIMIT",
  "message": "Tổng giá trị đơn hàng vượt hạn mức được phép.",
  "path": "/items/2/quantity",
  "severity": "error",
  "source": "business-rule",
  "details": {
    "limit": 10,
    "actual": 14
  }
}
~~~

Đây là cấu trúc minh họa, không phải một chuẩn bắt buộc. Mỗi trường có vai trò riêng:

| Trường | Mục đích |
| --- | --- |
| code | Mã ổn định để client và log phân loại |
| message | Câu giải thích dành cho người đọc |
| path | Vị trí trong payload hoặc cấu trúc được kiểm tra |
| severity | Mức độ như error, warning hoặc info |
| source | Tầng hoặc thành phần phát hiện |
| details | Tham số có cấu trúc để hiển thị hoặc gợi ý |
| documentation | Liên kết hoặc mã tài liệu giải thích quy tắc |
| traceId | Mã tương quan để truy vết sự cố nếu có |

Không phải API nào cũng cần tất cả trường. Hợp đồng nhỏ, nhất quán thường hữu ích hơn một object quá nhiều trường không có ngữ nghĩa rõ.

### Mã lỗi cần ổn định hơn câu thông báo

Client nên dựa vào code để quyết định hành vi. Message có thể được biên tập, dịch sang ngôn ngữ khác hoặc cá nhân hóa theo ngữ cảnh. Nếu client so sánh message để phân nhánh, việc sửa câu chữ có thể trở thành breaking change.

Không dùng số thứ tự trong danh sách lỗi làm mã lỗi. Ví dụ violation 0 không phải một định danh ổn định vì thứ tự lỗi có thể thay đổi khi thêm validator hoặc đổi thứ tự xử lý.

## 5. Đường dẫn dữ liệu cho biết lỗi nằm ở đâu

Một path mô tả vị trí trong cấu trúc dữ liệu. Với request lồng nhau:

~~~json
{
  "customer": {
    "email": "not-an-email"
  },
  "items": [
    { "sku": "A-10", "quantity": 2 },
    { "sku": "B-20", "quantity": 1 },
    { "sku": "C-30", "quantity": -4 }
  ]
}
~~~

Đường dẫn đến quantity âm ở phần tử thứ ba có thể được biểu diễn là:

~~~text
/items/2/quantity
~~~

Đường dẫn đến email là:

~~~text
/customer/email
~~~

Path giúp form biết cần đánh dấu input nào, API client biết trường nào cần sửa và log biết vi phạm thuộc phần nào của payload.

### Path phải có ngữ nghĩa được công bố

Một chuỗi như customer.email có thể là:

- Đường dẫn thuộc tính theo quy ước của một thư viện.
- Tên field trong DTO.
- Biểu thức truy vấn.
- Một chuỗi khóa có dấu chấm trong tên.

Nếu không nói rõ cú pháp, client có thể diễn giải sai. Hợp đồng nên ghi path dùng JSON Pointer, JSONPath, property path của framework hay một định dạng riêng.

## 6. JSON Pointer: đường dẫn chính xác tới một vị trí

JSON Pointer được định nghĩa trong RFC 6901. Nó dùng dấu gạch chéo để phân tách các token từ gốc tài liệu JSON. Ví dụ:

~~~text
/customer/email
/items/2/quantity
~~~

Pointer rỗng biểu diễn toàn bộ tài liệu. Một token chứa ký tự đặc biệt cần escape:

- Dấu ngã được viết thành ~0.
- Dấu gạch chéo được viết thành ~1.

Ví dụ một object có khóa tên a/b:

~~~json
{
  "a/b": {
    "value": 5
  }
}
~~~

JSON Pointer tới value là:

~~~text
/a~1b/value
~~~

Nếu tên khóa là a~b, token tương ứng phải là a~0b. Thứ tự escape quan trọng: khi mã hóa, thay dấu ~ trước rồi mới thay dấu /.

JSON Pointer phù hợp khi một violation cần chỉ tới một vị trí cụ thể trong một JSON document. Nó không phải ngôn ngữ truy vấn tổng quát và không biểu diễn tập nhiều node bằng wildcard.

### Mảng dùng chỉ số bắt đầu từ 0

Trong JSON Pointer, token số được dùng để truy cập phần tử mảng theo chỉ số bắt đầu từ 0. Vì vậy /items/2/quantity là quantity của phần tử thứ ba.

Chỉ số có thể trở nên khó dùng nếu client đã sắp xếp hoặc biến đổi mảng trước khi gửi request. Vi phạm luôn tham chiếu đến payload mà server thực sự nhận được, không nhất thiết đến thứ tự trong giao diện trước khi client biến đổi dữ liệu.

## 7. JSONPath là truy vấn, không phải lúc nào cũng là một vị trí đơn

JSONPath là ngôn ngữ truy vấn để chọn node trong JSON. Một biểu thức như:

~~~text
$.items[*].quantity
~~~

có thể chọn quantity của nhiều phần tử. Trong khi đó, JSON Pointer xác định một vị trí cụ thể.

Phân biệt:

| Đặc điểm | JSON Pointer | JSONPath |
| --- | --- | --- |
| Mục tiêu | Xác định một vị trí trong document | Truy vấn/chọn node |
| Cú pháp ví dụ | /items/2/quantity | $.items[2].quantity |
| Wildcard/filter | Không | Có |
| Kết quả | Một vị trí hoặc không tồn tại | Có thể là nhiều node |
| Dùng trong violation | Rất phù hợp cho một lỗi tại một field | Hữu ích cho rule hoặc truy vấn tập hợp |

Không nên đặt tên trường là jsonPointer nếu giá trị thực tế là JSONPath. Tên trường phải khớp với ngữ nghĩa để client không dùng sai parser.

## 8. Đường dẫn thuộc tính trong Java và Bean Validation

Trong Java, Bean Validation có thể trả về ConstraintViolation với property path, message template, invalid value và constraint descriptor.

Ví dụ:

~~~java
public class OrderRequest {
    @NotBlank
    private String customerId;

    @Valid
    private List<OrderItem> items;
}

public class OrderItem {
    @NotBlank
    private String sku;

    @Positive
    private int quantity;
}
~~~

Nếu phần tử thứ ba có quantity âm, property path có thể chứa tên thuộc tính items, thông tin index hoặc key của phần tử và thuộc tính quantity. Cách biểu diễn chính xác phụ thuộc provider và loại node trong path.

Một adapter API có thể chuyển property path sang định dạng path công bố cho client. Cần làm rõ quy tắc chuyển đổi:

- Tên property Java có tương ứng chính xác với tên JSON sau Jackson naming strategy không?
- Index trong collection có được chuyển thành token số JSON Pointer không?
- Nested object và map key được biểu diễn thế nào?
- Alias hoặc field name trong DTO có khác tên thuộc tính domain không?

Không nên nối chuỗi property path một cách tùy tiện rồi tuyên bố đó là JSON Pointer. Nếu API nhận JSON, hãy chuyển đổi theo metadata serialization hoặc giữ cả source path nội bộ và public path đã chuẩn hóa.

## 9. Đường dẫn trong DSL và thông báo lỗi parser

Với DSL, lỗi không chỉ nằm ở một field JSON. Nó có thể nằm tại một token trong văn bản nguồn:

~~~text
service checkout {
    replicas = 3
    image = "example/checkout:v4"
    memory = "many"
}
~~~

Nếu memory cần giá trị có đơn vị như 512Mi, parser hoặc semantic checker nên trả:

- File hoặc tài liệu nguồn.
- Dòng và cột bắt đầu.
- Dòng và cột kết thúc.
- Tên token hoặc node AST.
- Mã lỗi ổn định.
- Thông điệp và gợi ý sửa nếu có.

Ví dụ:

~~~json
{
  "code": "INVALID_MEMORY_QUANTITY",
  "message": "Giá trị memory cần là một lượng tài nguyên hợp lệ.",
  "location": {
    "file": "service.dsl",
    "start": { "line": 4, "column": 14 },
    "end": { "line": 4, "column": 20 }
  }
}
~~~

Source span khác với data path. Data path trỏ đến một node trong dữ liệu đã parse; source span trỏ đến vị trí ký tự trong file. Một DSL có thể trả cả hai nếu cần liên kết từ lỗi ngữ nghĩa trở về văn bản gốc.

## 10. Path của schema và path của dữ liệu là hai thứ khác nhau

JSON Schema validation thường có hai vị trí hữu ích:

- **Instance location:** nơi trong dữ liệu thực tế vi phạm.
- **Schema location:** nơi trong schema khai báo quy tắc bị vi phạm.

Ví dụ schema yêu cầu quantity phải là số nguyên dương. Payload có quantity bằng -4 tại /items/2/quantity.

Instance location giúp UI đánh dấu field. Schema location giúp developer xác định validator hoặc định nghĩa schema gây ra thông báo.

Không nên dùng schema path làm đường dẫn field của form. Hai path trả lời hai câu hỏi khác nhau.

Một lỗi required cũng cần quy ước rõ: field bị thiếu nên không tồn tại để trỏ trực tiếp vào nó. Có thể trỏ đến object cha và đưa tên property thiếu vào details, hoặc tạo một path theo quy ước riêng của API. Nếu dùng JSON Pointer, path tới object chứa field bị thiếu là một lựa chọn dễ hiểu.

## 11. Mô hình nhiều vi phạm trong một kết quả

Một request có thể chứa nhiều lỗi độc lập. Ví dụ:

~~~json
{
  "customer": {
    "email": "abc"
  },
  "items": [
    { "sku": "", "quantity": 0 },
    { "sku": "B-20", "quantity": -2 }
  ]
}
~~~

Kết quả có thể gồm nhiều violation:

~~~json
{
  "code": "VALIDATION_FAILED",
  "message": "Yêu cầu có dữ liệu chưa hợp lệ.",
  "violations": [
    {
      "code": "EMAIL_FORMAT",
      "path": "/customer/email",
      "message": "Email không đúng định dạng."
    },
    {
      "code": "SKU_REQUIRED",
      "path": "/items/0/sku",
      "message": "Mã sản phẩm là bắt buộc."
    },
    {
      "code": "QUANTITY_POSITIVE",
      "path": "/items/0/quantity",
      "message": "Số lượng phải lớn hơn 0."
    },
    {
      "code": "QUANTITY_POSITIVE",
      "path": "/items/1/quantity",
      "message": "Số lượng phải lớn hơn 0."
    }
  ]
}
~~~

Danh sách violation giúp client hiển thị tất cả lỗi có thể sửa trong một lượt. Nếu API chỉ trả lỗi đầu tiên, người dùng có thể phải gửi đi gửi lại nhiều lần.

### Fail-fast hay collect-all?

Không phải lúc nào cũng nên chạy mọi validator:

- Fail-fast phù hợp khi lỗi parse khiến không thể tạo cấu trúc để kiểm tra tiếp.
- Collect-all phù hợp với lỗi field độc lập như email, quantity và tên bắt buộc.
- Dừng theo nhóm có thể phù hợp khi một lỗi gốc khiến các lỗi phụ phía sau không còn ý nghĩa.
- Quy tắc tốn kém hoặc phụ thuộc hệ thống ngoài có thể được chạy ở giai đoạn riêng.

Ví dụ, nếu JSON sai cú pháp thì không thể đáng tin cậy kiểm tra mọi field. Nhưng nếu JSON parse thành công và ba field độc lập sai, engine có thể trả cả ba lỗi.

## 12. Tránh báo lỗi dây chuyền và trùng lặp

Một giá trị có thể vi phạm nhiều quy tắc. Ví dụ quantity là chuỗi rỗng có thể bị báo required, type và positive. Ba lỗi này có thể làm người dùng bối rối nếu tất cả đều là hệ quả của cùng một lỗi gốc.

Một số nguyên tắc:

- Xác định thứ tự các tầng validation.
- Không chạy validator phụ thuộc khi tiền điều kiện kiểu hoặc cấu trúc chưa đạt.
- Gom các lỗi tương đương nếu chúng không cung cấp thông tin mới.
- Giữ nhiều lỗi khi chúng thực sự chỉ ra các hành động sửa khác nhau.
- Đặt giới hạn số lỗi trả về để tránh payload quá lớn.
- Báo rõ nếu kết quả đã bị giới hạn và còn vi phạm chưa được liệt kê.

Thứ tự violation nên ổn định, ví dụ theo thứ tự dữ liệu đầu vào rồi theo thứ tự quy tắc. Thứ tự ổn định giúp test, log và giao diện không nhấp nháy khi các lỗi giống nhau được phát hiện qua nhiều lần chạy.

## 13. Severity và trạng thái xử lý

Một số hệ thống cần phân biệt error, warning và info:

| Severity | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| error | Không thể chấp nhận hoặc thực hiện yêu cầu | Thiếu ID bắt buộc |
| warning | Có thể tiếp tục nhưng cần chú ý | Cấu hình sắp hết thời hạn hỗ trợ |
| info | Thông tin về lựa chọn hoặc chuẩn hóa | Giá trị mặc định đã được áp dụng |

Severity không thay thế kết quả tổng thể. Một response có warning vẫn có thể thành công; một response có error thường bị từ chối ở giai đoạn validation. Quy tắc tổng hợp phải được công bố.

Không nên dùng severity để mã hóa loại lỗi. Ví dụ code POLICY_DENIED vẫn cần giữ riêng, dù severity là error.

## 14. Phân biệt kết quả thành công và thất bại bằng kiểu dữ liệu

Một API hoặc thư viện có thể dùng một result envelope có discriminator:

~~~json
{
  "status": "success",
  "data": {
    "orderId": "O-1007",
    "total": 125000
  },
  "warnings": []
}
~~~

Khi thất bại do validation:

~~~json
{
  "status": "failure",
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Yêu cầu chưa hợp lệ.",
    "violations": [
      {
        "code": "QUANTITY_POSITIVE",
        "path": "/items/0/quantity",
        "message": "Số lượng phải lớn hơn 0."
      }
    ]
  }
}
~~~

Đây là một kiểu hợp đồng ứng dụng. Trong TypeScript có thể biểu diễn bằng discriminated union:

~~~typescript
type Violation = {
  code: string;
  path?: string;
  message: string;
  severity?: "error" | "warning" | "info";
};

type Result<T> =
  | {
      status: "success";
      data: T;
      warnings: Violation[];
    }
  | {
      status: "failure";
      error: {
        code: string;
        message: string;
        violations?: Violation[];
      };
    };
~~~

Client kiểm tra status trước khi truy cập data hoặc error. Kiểu dữ liệu giúp compiler phát hiện nhánh xử lý thiếu, thay vì dựa vào giả định rằng một field có thể luôn tồn tại.

## 15. Thành công một phần phải có hợp đồng riêng

Một batch có thể xử lý được một số phần tử nhưng một số phần tử khác bị từ chối. Không nên ép kết quả này thành success hoàn toàn hoặc failure hoàn toàn nếu nghiệp vụ cho phép xử lý từng phần.

Ví dụ:

~~~json
{
  "status": "partial",
  "accepted": [
    { "inputIndex": 0, "resourceId": "R-101" },
    { "inputIndex": 2, "resourceId": "R-103" }
  ],
  "rejected": [
    {
      "inputIndex": 1,
      "code": "DUPLICATE_NAME",
      "path": "/items/1/name",
      "message": "Tên đã được sử dụng."
    }
  ]
}
~~~

Partial success cần nói rõ:

- Phần nào đã được commit.
- Phần nào bị từ chối.
- Có rollback toàn batch hay không.
- Có thể retry riêng phần thất bại không.
- Input index có tham chiếu đúng payload ban đầu không.
- Có operation ID để theo dõi phần xử lý bất đồng bộ không.

Nếu hệ thống yêu cầu atomicity toàn batch, không được trả partial success khi chỉ một phần đã được ghi. Khi đó, lỗi phải phản ánh transaction đã rollback hoặc trạng thái chưa xác định nếu không thể xác minh.

## 16. HTTP API và Problem Details

Với HTTP API, RFC 9457 định nghĩa Problem Details để biểu diễn lỗi HTTP bằng một cấu trúc JSON có các thành phần như type, title, status, detail và instance. API có thể mở rộng thêm các trường chuyên biệt, chẳng hạn violations.

Ví dụ:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields do not satisfy the request contract.",
  "instance": "/orders",
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "code": "QUANTITY_POSITIVE",
      "path": "/items/0/quantity",
      "message": "Số lượng phải lớn hơn 0."
    }
  ]
}
~~~

Đây là ví dụ mở rộng Problem Details. Client cần hiểu các extension field theo tài liệu API; không nên giả định mọi server đều dùng đúng cấu trúc violations giống nhau.

Một số mã HTTP thường gặp:

| HTTP status | Trường hợp thường dùng |
| ---: | --- |
| 400 | Request không thể parse hoặc sai cú pháp |
| 401 | Chưa xác thực hoặc credential không hợp lệ |
| 403 | Đã xác thực nhưng không được phép |
| 404 | Tài nguyên không tồn tại hoặc không được tiết lộ |
| 409 | Xung đột với trạng thái hiện tại |
| 422 | Nội dung có cú pháp hợp lệ nhưng không thể xử lý theo ngữ nghĩa/hợp đồng |
| 429 | Vượt giới hạn tốc độ |
| 500 | Lỗi nội bộ không dự kiến |
| 503 | Dịch vụ tạm thời không sẵn sàng |

Việc chọn 400 hay 422 phụ thuộc hợp đồng API và cách phân loại request. Điều quan trọng là nhất quán, tài liệu hóa và không dùng HTTP status để thay thế mã lỗi chi tiết trong body.

## 17. Mã lỗi nghiệp vụ và thông tin kỹ thuật

Một response dành cho client nên có mã lỗi nghiệp vụ ổn định, ví dụ:

~~~json
{
  "code": "ACCOUNT_CREDIT_LIMIT_EXCEEDED",
  "message": "Giao dịch vượt hạn mức tín dụng hiện tại.",
  "path": "/payment/amount",
  "details": {
    "currency": "VND",
    "limit": 5000000
  }
}
~~~

Thông tin kỹ thuật như stack trace, tên bảng nội bộ, SQL statement, đường dẫn filesystem hoặc credential không nên gửi trực tiếp cho client. Có thể lưu chúng trong log nội bộ gắn với trace ID.

Không nên để client phụ thuộc vào mã exception của một thư viện hoặc tên class nội bộ. Adapter ở ranh giới ứng dụng nên chuyển lỗi kỹ thuật thành hợp đồng lỗi công khai.

## 18. Vi phạm từ SQL và constraint của cơ sở dữ liệu

Cơ sở dữ liệu có thể từ chối ghi vì NOT NULL, UNIQUE, CHECK hoặc FOREIGN KEY. Đây là một lớp bảo vệ quan trọng, nhưng thông báo của database không phải lúc nào cũng là hợp đồng API phù hợp.

Ví dụ:

~~~sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT uq_order_item UNIQUE (order_id, sku)
);
~~~

Nếu quantity bằng 0, database từ chối thao tác do CHECK constraint. Nếu cặp order_id và sku trùng, UNIQUE constraint được kích hoạt.

Ứng dụng nên ánh xạ lỗi dựa trên mã trạng thái hoặc mã constraint có cấu trúc mà driver cung cấp, không phân tích câu thông báo tự do. Tên constraint có thể là một phần của hợp đồng nội bộ giữa schema database và adapter.

Ví dụ ánh xạ:

| Database constraint | Mã lỗi ứng dụng |
| --- | --- |
| CHECK quantity positive | QUANTITY_POSITIVE |
| UNIQUE order and sku | DUPLICATE_ORDER_ITEM |
| FOREIGN KEY customer | CUSTOMER_REFERENCE_NOT_FOUND |
| NOT NULL customer_id | CUSTOMER_REQUIRED |

Lỗi từ database có thể xảy ra sau khi validation ứng dụng đã chạy vì dữ liệu thay đổi đồng thời hoặc có writer khác. Không được bỏ constraint ở database chỉ vì đã kiểm tra trước ở application layer.

### Path trong SQL không tự động giống JSON Pointer

Database có thể báo tên cột hoặc constraint, ví dụ order_items.quantity. API cần biết record nào và phần tử request nào tương ứng với dòng bị từ chối. Nếu một batch tạo nhiều hàng, adapter cần giữ mapping từ input index hoặc client reference sang row được insert.

Không nên giả định database luôn trả lại vị trí request chính xác. Với batch insert, transaction và driver khác nhau, thông tin lỗi có thể chỉ xác định constraint hoặc statement. Nếu không thể ánh xạ chắc chắn, hãy trả lỗi ở cấp resource/batch thay vì bịa một JSON path.

## 19. Validation trong Java: giữ nguyên path và constraint metadata

Ví dụ kiểm tra một DTO bằng Bean Validation:

~~~java
Set<ConstraintViolation<OrderRequest>> violations =
    validator.validate(request);

if (!violations.isEmpty()) {
    List<ApiViolation> errors = violations.stream()
        .map(v -> new ApiViolation(
            mapCode(v.getConstraintDescriptor()),
            convertPropertyPath(v.getPropertyPath()),
            v.getMessage()
        ))
        .toList();

    return Result.failure("VALIDATION_FAILED", errors);
}
~~~

Đây là pseudocode gần với Java hiện đại; ApiViolation, mapCode và convertPropertyPath là phần adapter do ứng dụng định nghĩa.

Một adapter nên:

- Ánh xạ annotation hoặc validator sang code công khai.
- Chuyển property path theo quy tắc serialization.
- Không phụ thuộc message mặc định của provider để phân nhánh.
- Không đưa invalid value nhạy cảm vào response.
- Sắp xếp lỗi ổn định trước khi trả.
- Giữ thông tin constraint descriptor trong log nếu cần điều tra.

Nếu validator dùng message template có tham số, có thể trả tham số an toàn trong details thay vì chỉ trả câu đã format. Ví dụ MIN có giá trị tối thiểu 1; client có thể dùng min để hiển thị thông báo phù hợp.

## 20. Validation kết hợp trong Java Stream

Java Stream thường được dùng để biến đổi và tổng hợp dữ liệu. Khi kiểm tra một tập hợp, có thể tạo danh sách violation thay vì ném exception ở lỗi đầu tiên:

~~~java
List<Violation> violations =
    items.stream()
        .flatMap(item -> validateItem(item).stream())
        .toList();

if (!violations.isEmpty()) {
    return Result.failure("VALIDATION_FAILED", violations);
}
~~~

validateItem trả về một danh sách vi phạm cho một phần tử. flatMap kết hợp các danh sách đó thành một luồng lỗi phẳng.

Nếu cần gắn vị trí phần tử, đưa index hoặc stable item ID vào context khi duyệt. Một IntStream có thể dùng để tạo index, nhưng cần giữ đúng quan hệ với danh sách đầu vào sau khi filter hoặc sort.

Không nên dùng parallel stream cho validator có side effect ghi vào một ArrayList dùng chung. Nếu cần xử lý song song, hãy dùng collector an toàn hoặc thu kết quả độc lập rồi hợp nhất. Validation thuần, không thay đổi trạng thái bên ngoài, thường dễ kiểm thử và song song hóa hơn.

## 21. Vi phạm từ logic rule và constraint solver

Trong rule engine, một fact có thể không suy ra được vì thiếu dữ liệu, vì quy tắc phủ định hoặc vì có mâu thuẫn. "Không có kết luận" không nhất thiết đồng nghĩa "vi phạm".

Ví dụ:

- Không tìm thấy fact địa chỉ: dữ liệu chưa biết hoặc chưa đồng bộ.
- Rule yêu cầu phải có địa chỉ: đây là violation nếu hợp đồng coi địa chỉ bắt buộc.
- Có hai fact xung đột về trạng thái: đây có thể là consistency violation.

Trong constraint solver, một mô hình vô nghiệm có thể được giải thích bằng một tập ràng buộc xung đột (unsatisfiable core) nếu solver hỗ trợ. Core là tập ràng buộc đủ để gây vô nghiệm, không nhất thiết là tập nhỏ nhất.

Ứng dụng có thể ánh xạ mỗi constraint về trường dữ liệu, tên rule hoặc nguồn đặc tả để tạo violation có path. Nếu solver chỉ trả "unsat" mà không có explanation, không nên bịa một field path cụ thể. Có thể trả lỗi ở cấp mô hình và bổ sung ID của constraint hoặc tài liệu liên quan nếu có.

## 22. Vi phạm trong desired state và controller

Một desired-state controller cần phân biệt cấu hình không hợp lệ với trạng thái chưa hội tụ:

- Spec sai schema: từ chối hoặc đánh dấu InvalidSpec.
- Spec hợp lệ nhưng policy cấm: PolicyDenied.
- Thiếu quota hoặc dependency: Blocked hoặc Reconciling với reason rõ.
- Provider timeout: lỗi tạm thời, có thể retry.
- Tài nguyên đang khởi động: Reconciling, chưa phải validation failure.
- Điều kiện Ready đạt: trạng thái thành công theo tiêu chí.

Ví dụ status:

~~~yaml
status:
  observedGeneration: 12
  conditions:
    - type: Ready
      status: "False"
      reason: InsufficientQuota
      message: "Không đủ quota để tạo replica bổ sung."
~~~

Condition status và violation response không hoàn toàn giống nhau. Violation thường mô tả vì sao một yêu cầu bị từ chối; condition mô tả trạng thái hiện tại và lý do chưa đạt. Cả hai nên dùng reason/code ổn định cùng message dễ hiểu.

## 23. Đường dẫn, mã lỗi và thông điệp phải tách biệt

Một lỗi nên có ba lớp:

1. **Identity:** code hoặc type ổn định.
2. **Location:** path, source span hoặc resource reference.
3. **Presentation:** message được hiển thị cho người dùng.

Ví dụ:

~~~json
{
  "code": "DATE_RANGE_INVALID",
  "path": "/period/endDate",
  "message": "Ngày kết thúc phải sau ngày bắt đầu.",
  "details": {
    "relatedPath": "/period/startDate"
  }
}
~~~

Một vi phạm có thể liên quan nhiều trường. relatedPath cho biết field liên quan để UI có thể đánh dấu cả hai hoặc đặt thông báo ở cấp nhóm.

Không nên nhồi đường dẫn vào message rồi bắt client tách ra. Cũng không nên tạo code từ message vì câu chữ có thể thay đổi.

## 24. Nhiều path và lỗi ở cấp đối tượng

Một số quy tắc không thuộc riêng một field. Ví dụ ngày bắt đầu phải trước ngày kết thúc. Lỗi có thể được đặt ở cấp object:

~~~json
{
  "code": "DATE_RANGE_INVALID",
  "path": "/period",
  "message": "Khoảng thời gian không hợp lệ.",
  "details": {
    "relatedPaths": [
      "/period/startDate",
      "/period/endDate"
    ]
  }
}
~~~

Quy tắc tổng thể như "ít nhất một trong email hoặc số điện thoại phải có" cũng nên chỉ ra object hoặc nhóm trường cùng các path liên quan.

Nếu vi phạm không gắn với một field cụ thể, path có thể là root hoặc bị bỏ trống theo hợp đồng. Cần phân biệt rõ "lỗi ở toàn request" với "server không biết path".

## 25. Thông điệp dành cho người dùng và dữ liệu dành cho máy

Message cần ngắn, cụ thể và nói cách sửa khi có thể. Code và details dành cho chương trình; message dành cho người đọc.

Ví dụ kém:

~~~json
{
  "message": "Error 1042"
}
~~~

Ví dụ tốt hơn:

~~~json
{
  "code": "QUANTITY_POSITIVE",
  "message": "Số lượng phải lớn hơn 0.",
  "path": "/items/0/quantity",
  "details": {
    "minimumExclusive": 0
  }
}
~~~

Không nên đưa vào message:

- Stack trace hoặc tên class nội bộ.
- Câu SQL hoặc tên bảng nhạy cảm.
- Credential, token hoặc dữ liệu bí mật.
- Toàn bộ payload người dùng gửi.
- Thông tin xác nhận một tài khoản hoặc tài nguyên riêng tư tồn tại khi điều đó có thể tạo rủi ro enumeration.

Thông tin chi tiết cho developer nên được ghi log nội bộ có kiểm soát và liên kết bằng trace ID.

## 26. Localization và message template

Nếu API phục vụ nhiều ngôn ngữ, code nên ổn định còn message có thể được dịch. Có thể trả message mặc định cùng message key:

~~~json
{
  "code": "MIN_VALUE",
  "messageKey": "validation.min",
  "message": "Giá trị phải lớn hơn hoặc bằng mức tối thiểu.",
  "details": {
    "minimum": 1
  }
}
~~~

Client có thể dùng messageKey và details để hiển thị theo locale. Nếu server đã trả message đã dịch, client có thể hiển thị trực tiếp. Hợp đồng cần xác định ai chịu trách nhiệm localization để tránh dịch hai lần hoặc không dịch.

Không đưa dữ liệu người dùng vào message template bằng phép nối chuỗi thiếu escaping. Dùng formatter có hỗ trợ tham số và quy tắc locale.

## 27. Versioning hợp đồng lỗi

Client thường phụ thuộc vào code và shape của violation. Vì vậy, thay đổi hợp đồng cần có chính sách versioning:

- Thêm một code mới thường là thay đổi mở rộng nếu client xử lý code chưa biết một cách an toàn.
- Đổi tên hoặc đổi nghĩa code cũ có thể phá client.
- Đổi path format từ property path sang JSON Pointer là thay đổi có ảnh hưởng lớn.
- Đổi index base hoặc cách biểu diễn field thiếu có thể làm UI đánh dấu sai.
- Bỏ field bắt buộc hoặc đổi kiểu details có thể là breaking change.
- Thay đổi message thường ít rủi ro hơn nếu client không parse message.

Client nên có nhánh fallback cho code chưa biết: hiển thị message chung, ghi log code và không crash. Không nên giả định danh sách code là đóng nếu server có thể thêm quy tắc mới.

## 28. Bảo mật khi trả violation

Thông báo lỗi có thể làm lộ dữ liệu hoặc cấu trúc nội bộ nếu không được kiểm soát:

- Không trả invalid value mặc định; chỉ trả khi giá trị an toàn và thực sự cần cho UI.
- Mask email, số điện thoại hoặc định danh nhạy cảm nếu cần.
- Không tiết lộ tài nguyên tồn tại hay không trong endpoint cần chống enumeration.
- Không trả stack trace, SQL, filesystem path hoặc secret.
- Giới hạn số violation và kích thước details.
- Không cho phép message do người dùng nhập được render như HTML không an toàn.
- Làm sạch ký tự điều khiển trong log để tránh log injection.
- Áp dụng quyền truy cập cho endpoint truy vấn lỗi chi tiết.

Path thường ít nhạy cảm hơn value nhưng tên field hoặc cấu trúc schema vẫn có thể tiết lộ thông tin nội bộ. Hãy công bố chỉ những path thuộc API public.

## 29. Kiểm thử hợp đồng violation

Một test chỉ kiểm tra HTTP status là chưa đủ. Cần kiểm tra cấu trúc và ý nghĩa:

1. Code có ổn định và đúng loại lỗi không?
2. Path có trỏ đúng field trong payload đã gửi không?
3. Path dùng đúng chuẩn được công bố không?
4. Array index có đúng với payload gốc không?
5. Field thiếu được biểu diễn theo quy ước nào?
6. Nhiều lỗi độc lập có được trả đầy đủ không?
7. Lỗi dây chuyền có bị hạn chế không?
8. Message có thể thay đổi mà client vẫn hoạt động không?
9. Details có kiểu và tên trường ổn định không?
10. Response có loại bỏ dữ liệu nhạy cảm không?
11. Partial result có chỉ rõ phần đã commit không?
12. Lỗi không biết code có được client xử lý an toàn không?

### Property-based testing cho path

Có thể sinh object JSON lồng nhau với khóa chứa dấu chấm, dấu gạch chéo, dấu ngã, Unicode và mảng. Với mỗi node được chọn:

- Tạo JSON Pointer.
- Resolve pointer trên document gốc.
- Xác minh node được trả về đúng node đã chọn.
- Kiểm tra round-trip escape của token.

Điều này phát hiện lỗi nối path bằng dấu chấm, xử lý sai ~0/~1 và nhầm chỉ số mảng.

### Contract test giữa server và client

Lưu một số response mẫu cho các code phổ biến và kiểm tra client:

- Parse đúng discriminator.
- Hiển thị message.
- Đánh dấu field theo path.
- Hiển thị lỗi cấp object.
- Bỏ qua extension field chưa biết.
- Không crash khi có code mới.

## 30. Ví dụ end-to-end: API tạo đơn hàng

Giả sử endpoint nhận:

~~~http
POST /orders
Content-Type: application/json
~~~

Payload:

~~~json
{
  "customerId": "C-10",
  "items": [
    { "sku": "A-10", "quantity": 2 },
    { "sku": "B-20", "quantity": -1 }
  ]
}
~~~

Quy trình:

1. Parser đọc JSON; nếu cú pháp sai, trả parse error.
2. Schema validator kiểm tra customerId và items có đúng kiểu.
3. Domain validator kiểm tra quantity dương và sku hợp lệ.
4. Authorization kiểm tra người gọi có quyền đặt hàng cho customerId.
5. Business service kiểm tra hạn mức và trạng thái khách hàng.
6. Transaction ghi đơn hàng cùng các dòng.
7. Postcondition hoặc event xác nhận đơn hàng được tạo.

Nếu quantity âm, không nên mở transaction ghi đơn hàng rồi mới phát hiện lỗi. Response validation:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "code": "QUANTITY_POSITIVE",
      "path": "/items/1/quantity",
      "message": "Số lượng phải lớn hơn 0.",
      "severity": "error"
    }
  ]
}
~~~

Nếu customerId hợp lệ về schema nhưng người gọi không có quyền, trả authorization error theo chính sách API. Không gắn lỗi đó vào /customerId như thể dữ liệu sai; vấn đề nằm ở quyền của chủ thể gọi.

Nếu database mất kết nối sau khi request đã qua validation, trả operational error có trace ID và chính sách retry phù hợp. Không trả VALIDATION_FAILED vì người dùng không thể sửa payload để khắc phục lỗi kết nối.

## 31. Checklist thiết kế hợp đồng kết quả

Trước khi công bố API hoặc DSL, hãy xác định:

- Kết quả thành công có data, metadata và warning nào?
- Thất bại có discriminator và mã lỗi tổng thể không?
- Violation có code, path, message, severity và details không?
- Path dùng chuẩn nào và có quy tắc escape ra sao?
- Lỗi field thiếu trỏ vào đâu?
- Lỗi cấp object và lỗi nhiều field được biểu diễn thế nào?
- Có trả nhiều violation hay fail-fast?
- Thứ tự và giới hạn số lỗi có ổn định không?
- Lỗi nghiệp vụ, quyền, conflict và vận hành được phân biệt thế nào?
- Partial success có được phép và transaction semantics là gì?
- Client xử lý code chưa biết ra sao?
- Message được localization ở server hay client?
- Details có thể làm lộ dữ liệu nhạy cảm không?
- Contract có test cho path, code và response version không?

## Kết luận

Thông báo vi phạm là một phần của hợp đồng giữa đặc tả khai báo, engine và người gọi. Một violation có mã ổn định, đường dẫn đúng, message dễ hiểu và details có cấu trúc giúp giao diện đánh dấu trường, API client xử lý tự động và hệ thống vận hành phân loại lỗi.

Đường dẫn phải có cú pháp được công bố: JSON Pointer phù hợp để xác định một vị trí cụ thể; JSONPath dùng để truy vấn có thể chọn nhiều node; property path của Java và source span của DSL cần được chuyển đổi hoặc giữ riêng theo ngữ nghĩa. Kết quả cũng phải phân biệt thành công, validation failure, authorization, conflict, lỗi vận hành và partial success.

Khi tách code khỏi message, path khỏi schema location, validation khỏi execution error, đồng thời kiểm thử versioning và bảo mật của response, hợp đồng lỗi trở thành dữ liệu có thể tin cậy và xử lý bằng chương trình thay vì một chuỗi văn bản khó đoán.
