# Phân biệt thiếu trường, null, chuỗi rỗng, danh sách rỗng và giá trị không

## 1. Vì sao một giá trị “trống” có thể làm sai hợp đồng API?

Trong tích hợp hệ thống, API là **hợp đồng giao tiếp**: bên gửi và bên nhận phải hiểu giống nhau không chỉ tên và kiểu trường, mà cả ý nghĩa của từng trạng thái dữ liệu. Một trường không xuất hiện trong JSON, xuất hiện với giá trị null, chuỗi rỗng, danh sách rỗng hay số 0 có thể dẫn đến năm hành động hoàn toàn khác nhau.

Giả sử hệ thống CRM cho phép sửa hồ sơ khách hàng:

- Không gửi trường **nickname**: giữ nguyên biệt danh hiện tại.
- Gửi **"nickname": null**: người dùng chủ động xóa biệt danh.
- Gửi **"nickname": ""**: đầu vào không hợp lệ vì biệt danh được gửi phải có nội dung.
- Gửi **"tags": []**: xóa hết các nhãn khách hàng.
- Gửi **"creditLimit": 0**: đặt hạn mức về 0, không phải bỏ qua thay đổi.
- Gửi **"marketingOptIn": false**: từ chối nhận tiếp thị, không phải “không có giá trị”.

Đây là **quy ước của API ví dụ**, không phải quy tắc tự động mà HTTP hay JSON áp dụng cho mọi hệ thống. Hợp đồng phải nêu rõ ý nghĩa cho từng trường và từng thao tác.

Nếu phía gửi loại bỏ các trường có giá trị 0, false hoặc rỗng khi tạo JSON, máy chủ có thể hiểu nhầm “muốn thay đổi” thành “không muốn thay đổi”. Nếu máy chủ tự biến null thành chuỗi rỗng, dữ liệu có thể mất khả năng phân biệt “chưa cung cấp” và “cố ý để trống”. Những sai lệch này dễ lan qua cổng API, hàng đợi, các tác vụ đồng bộ và cơ sở dữ liệu.

**Mục tiêu bài học:** đọc đúng trạng thái của một trường JSON, thiết kế quy tắc nghiệp vụ tương ứng, mô tả quy tắc bằng schema và kiểm thử đủ các trường hợp biên trước khi tích hợp.

## 2. Sáu trạng thái thường bị gộp nhầm

Xét một thuộc tính có tên **field** trong một đối tượng JSON. Các ví dụ dưới đây mô tả những đối tượng riêng biệt.

| Trạng thái | Biểu diễn JSON | Điều thực sự có trong JSON | Ý nghĩa nghiệp vụ có thể được chọn |
| --- | --- | --- | --- |
| Thiếu trường (*absent/missing*) | **{}** | Không tồn tại khóa **field** | Không thay đổi, dùng mặc định, hoặc báo thiếu bắt buộc |
| Giá trị null | **{"field": null}** | Khóa tồn tại; giá trị là null | Chưa biết, không áp dụng, xóa giá trị, hoặc báo lỗi |
| Chuỗi rỗng | **{"field": ""}** | Khóa tồn tại; giá trị là chuỗi độ dài 0 | Cho phép để trống hoặc từ chối |
| Danh sách rỗng | **{"field": []}** | Khóa tồn tại; mảng có 0 phần tử | Tập hợp có chủ ý không có phần tử |
| Giá trị số không | **{"field": 0}** | Khóa tồn tại; giá trị là số 0 | Một số hợp lệ, ví dụ hạn mức 0 hoặc số lượng 0 |
| Giá trị Boolean false | **{"field": false}** | Khóa tồn tại; giá trị Boolean false | Một lựa chọn phủ định rõ ràng |

Một số điểm nền tảng:

1. **Không có trường** khác **có trường với null**. Có thể kiểm tra sự hiện diện của khóa độc lập với giá trị của nó.
2. **null** là một giá trị JSON riêng, không đồng nghĩa với chuỗi văn bản **"null"**, số 0 hay Boolean false.
3. **""** là chuỗi; **[]** là mảng; **{}** là đối tượng; chúng có kiểu khác nhau dù đều có thể “rỗng” theo ngôn ngữ đời thường.
4. **0** là dữ liệu số có nghĩa. Số 0 khác chuỗi **"0"**, cũng khác null. Tương tự, false khác chuỗi **"false"**.
5. JSON không có token **undefined**. Khi dùng JavaScript, giá trị undefined trong đối tượng có thể bị bỏ qua lúc tuần tự hóa; đây là hành vi của thư viện/ngôn ngữ, không tạo thêm một trạng thái JSON trên đường truyền.

### 2.1. “Thiếu” là thuộc tính của cấu trúc, không phải một giá trị

Hai body sau không tương đương:

~~~json
{}
~~~

~~~json
{
  "nickname": null
}
~~~

Ở body đầu tiên, hoàn toàn không tồn tại khóa **nickname**. Ở body thứ hai, khóa tồn tại và giá trị được gửi là null. Nếu API cập nhật quy ước **thiếu = giữ nguyên** và **null = xóa**, việc mất thông tin về sự hiện diện của khóa sẽ gây thay đổi dữ liệu sai ý định.

Cũng cần phân biệt đối tượng rỗng **{}** với danh sách rỗng **[]**. Đối tượng dùng tên thuộc tính; danh sách dùng các phần tử theo thứ tự. Chúng không thể thay cho nhau chỉ vì đều không có nội dung.

### 2.2. “Rỗng” không nói lên tính hợp lệ

Một chuỗi rỗng có thể hợp lệ cho ghi chú tùy chọn, nhưng thường không hợp lệ cho tên hiển thị, mã quốc gia hoặc mật khẩu. Một danh sách rỗng có thể hợp lệ cho tập nhãn, nhưng không hợp lệ cho đơn hàng bắt buộc có ít nhất một dòng hàng. Số 0 có thể hợp lệ cho số lượng tồn kho nhưng không hợp lệ cho số lượng đặt hàng nếu tối thiểu là 1.

Vì vậy cần trả lời riêng **hai câu hỏi**: “Dữ liệu này là trạng thái nào?” và “Trạng thái đó có được phép với trường này, trong thao tác này không?”.

## 3. Ý nghĩa phụ thuộc vào POST, PUT, PATCH và chiều dữ liệu

Một trường có thể có quy tắc khác nhau khi **tạo mới**, **thay thế toàn bộ**, **cập nhật một phần** và **trả dữ liệu**. Không nên suy ra quy tắc từ kiểu JSON đơn thuần.

| Ngữ cảnh | Nếu thiếu trường | Nếu gửi null | Nếu gửi giá trị rỗng hoặc 0 |
| --- | --- | --- | --- |
| POST tạo mới | Có thể lấy mặc định hoặc báo lỗi nếu bắt buộc | Cho phép khi trường nullable; nếu không thì lỗi | Kiểm tra theo ràng buộc của trường |
| PUT thay thế tài nguyên | Phải tuân theo hợp đồng biểu diễn đầy đủ; trường bị thiếu có thể bị loại bỏ/đặt về mặc định hoặc bị từ chối | Tuân theo quy tắc nullable của biểu diễn | Giá trị được gửi rõ ràng, phải được kiểm tra |
| PATCH cập nhật một phần | Thường có nghĩa không thay đổi khi hợp đồng quy định như vậy | Phụ thuộc **định dạng patch**, có thể là xóa trường, gán null hoặc lỗi | Có thể là thao tác cập nhật rõ ràng |
| GET/response | Có thể nghĩa là không áp dụng, chưa tải, bị ẩn hoặc phiên bản cũ không có trường | Trường hiện diện nhưng giá trị null, theo hợp đồng phản hồi | Là giá trị trả về với đúng kiểu của nó |

**Không có một quy tắc PATCH chung cho mọi media type.** Chẳng hạn JSON Merge Patch và JSON Patch có ngữ nghĩa khác nhau; phần 5 trình bày rõ điều này.

Đối với response, “không có khóa” đôi khi phản ánh quyền truy cập hoặc cách chọn trường, nhưng **không được mặc định kết luận** đó là dữ liệu không tồn tại. Một API có trường bị ẩn vì phân quyền cần mô tả hành vi của nó để tránh khách hàng vô tình ghi đè giá trị chưa nhìn thấy.

## 4. Tình huống xuyên suốt: cập nhật hồ sơ khách hàng

Giả sử tài nguyên hiện tại là:

~~~json
{
  "id": "cus_42",
  "displayName": "An",
  "nickname": "Na",
  "tags": ["vip", "email"],
  "creditLimit": 250000,
  "marketingOptIn": true
}
~~~

Hợp đồng API ví dụ định nghĩa:

| Trường | Kiểu và ràng buộc | Ý nghĩa khi tạo mới | Ý nghĩa trong cập nhật một phần tùy biến |
| --- | --- | --- | --- |
| **displayName** | String, bắt buộc, không rỗng sau khi chuẩn hóa | Phải gửi; thiếu/null/rỗng là lỗi | Không được sửa trong endpoint ví dụ |
| **nickname** | String không rỗng hoặc null | Thiếu có thể khởi tạo null; null được phép | Thiếu: giữ nguyên; null: xóa biệt danh; chuỗi không rỗng: thay mới |
| **tags** | Array các chuỗi không rỗng, không lặp | Thiếu: mặc định **[]** | Thiếu: giữ nguyên; **[]**: thay danh sách bằng rỗng; null: lỗi |
| **creditLimit** | Integer lớn hơn hoặc bằng 0 | Thiếu: mặc định **0** | Thiếu: giữ nguyên; **0**: đặt về 0; null/chuỗi **"0"**: lỗi |
| **marketingOptIn** | Boolean | Thiếu: mặc định **false** | Thiếu: giữ nguyên; **false**: đặt về false; null: lỗi |

Giả sử dịch vụ định nghĩa **PATCH /v1/customers/cus_42** với **Content-Type: application/json** và **quy tắc cập nhật một phần riêng**: khóa nào không có thì không sửa; khóa có mặt sẽ được kiểm tra và áp dụng theo bảng trên. Hợp đồng cần công bố cụ thể cách hiểu đó.

~~~http
PATCH /v1/customers/cus_42 HTTP/1.1
Content-Type: application/json
If-Match: "customer-v7"

{
  "nickname": null,
  "tags": [],
  "creditLimit": 0,
  "marketingOptIn": false
}
~~~

Sau khi cập nhật thành công, trạng thái mong đợi:

~~~json
{
  "id": "cus_42",
  "displayName": "An",
  "nickname": null,
  "tags": [],
  "creditLimit": 0,
  "marketingOptIn": false
}
~~~

Diễn giải:

- **displayName** không được gửi nên giữ giá trị **"An"**.
- **nickname** được gửi bằng null, nghĩa là xóa biệt danh theo *hợp đồng riêng của endpoint này*.
- **tags** bằng **[]**, nghĩa là người dùng đã loại bỏ toàn bộ nhãn.
- **creditLimit** bằng **0**, nghĩa là đặt giới hạn về đúng số 0.
- **marketingOptIn** bằng **false**, nghĩa là rút lựa chọn nhận tiếp thị.

Nếu phía máy khách tự xóa các giá trị “falsy” khi tạo body, ba ý định cuối sẽ biến mất. Hệ thống có thể trả thành công nhưng dữ liệu không đổi — một lỗi tích hợp khó phát hiện hơn lỗi cú pháp.

### 4.1. Phân biệt “không đổi”, “xóa” và “gán giá trị”

Với một trường cập nhật, tối thiểu cần mô hình hóa ba hành động:

~~~text
          Trạng thái yêu cầu
                  |
       +----------+-----------+
       |                      |
   Không có khóa           Có khóa
       |                      |
   Giữ nguyên           Kiểm tra giá trị
                              |
                     +--------+---------+
                     |                  |
                    null            Giá trị khác
                     |                  |
             Xóa hoặc lỗi       Gán hoặc lỗi
             theo hợp đồng      theo ràng buộc
~~~

Với **nickname**, null được chọn là hành động xóa. Với **tags**, null bị từ chối; **[]** mới là hành động xóa toàn bộ nhãn. Hai trường cùng thuộc một payload nhưng có quy tắc khác nhau vì ngữ nghĩa nghiệp vụ khác nhau.

### 4.2. Một số request dễ gây nhầm

~~~json
{}
~~~

Theo hợp đồng ví dụ, body này không cập nhật trường nào. Dịch vụ có thể từ chối một PATCH rỗng để tránh một lệnh không có tác dụng, và nên công bố quy tắc đó.

~~~json
{
  "nickname": "",
  "tags": null,
  "creditLimit": "0",
  "marketingOptIn": "false"
}
~~~

Body này chứa bốn lỗi khác nhau: biệt danh rỗng, mảng nhãn bị gửi null, hạn mức ở dạng chuỗi, và lựa chọn nhận tiếp thị ở dạng chuỗi. Một API có kiểm tra kiểu chặt chẽ nên phản hồi lỗi có thông tin đường dẫn trường, loại lỗi và quy tắc bị vi phạm; không tự ép các giá trị về kiểu “gần đúng”.

~~~json
{
  "tags": []
}
~~~

Body trên **không giống** body rỗng. Nó yêu cầu gán danh sách nhãn thành rỗng. Nếu dữ liệu đang có nhãn, đây là thay đổi thực sự.

## 5. Hai chuẩn PATCH khác nhau: JSON Merge Patch và JSON Patch

Thuật ngữ **PATCH** trong HTTP không tự quy định null hoặc khóa bị thiếu có ý nghĩa gì. Cần xác định **media type** và quy tắc xử lý.

### 5.1. JSON Merge Patch — RFC 7396

Định dạng **application/merge-patch+json** mô tả thay đổi dựa trên cấu trúc đối tượng:

- Khóa **không có** trong bản vá: không sửa khóa đó.
- Khóa có giá trị **null**: yêu cầu **loại bỏ thành viên** tương ứng khỏi đối tượng đích.
- Khóa có giá trị khác null: thay thế hoặc cập nhật đệ quy theo quy tắc Merge Patch.
- Mảng được xem như một giá trị để thay thế toàn bộ, không phải danh sách thao tác trên từng phần tử.

Tài nguyên ban đầu:

~~~json
{
  "nickname": "Na",
  "tags": ["vip"],
  "creditLimit": 250000
}
~~~

Yêu cầu Merge Patch:

~~~http
PATCH /v1/customers/cus_42 HTTP/1.1
Content-Type: application/merge-patch+json

{
  "nickname": null,
  "tags": [],
  "creditLimit": 0
}
~~~

Theo thao tác Merge Patch ở cấp JSON, thành viên **nickname** sẽ **bị xóa khỏi đối tượng**; **tags** trở thành mảng rỗng và **creditLimit** trở thành 0. Kết quả cấu trúc:

~~~json
{
  "tags": [],
  "creditLimit": 0
}
~~~

Điểm rất quan trọng: với Merge Patch, **null không mang nghĩa “gán giá trị JSON null”**. Muốn lưu một giá trị null thực sự trong trường cũng cần được phép xóa khỏi biểu diễn thì phải cân nhắc định dạng khác hoặc thiết kế hợp đồng rõ ràng.

### 5.2. JSON Patch — RFC 6902

Định dạng **application/json-patch+json** là **mảng các thao tác**, có các lệnh như **add**, **remove**, **replace**, **test**. Nó cho phép phân biệt xóa thành viên với gán thành viên bằng null.

~~~http
PATCH /v1/customers/cus_42 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op": "replace", "path": "/nickname", "value": null},
  {"op": "replace", "path": "/tags", "value": []},
  {"op": "replace", "path": "/creditLimit", "value": 0}
]
~~~

Khi các đường dẫn đang tồn tại và các kiểu giá trị được hợp đồng tài nguyên cho phép, ví dụ này **gán nickname thành null** (không loại bỏ khóa). Nếu dùng thao tác **remove** trên **/nickname** thì ý định ở mức cấu trúc JSON là **loại bỏ thành viên**. Thao tác **replace** yêu cầu đường dẫn đích đã tồn tại; với đường dẫn mới, phải dùng thao tác phù hợp như **add**.

Một PATCH không tự động bảo đảm tính idempotent: ví dụ **replace tags = []** có thể cho cùng kết quả khi lặp lại, nhưng một lệnh “tăng bộ đếm thêm 1” thì không. Khi có nguy cơ sửa đồng thời, nên kết hợp với cơ chế kiểm tra phiên bản, chẳng hạn **ETag/If-Match**, theo hợp đồng API.

**Tài liệu chuẩn:** [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), [RFC 5789 — HTTP PATCH](https://www.rfc-editor.org/rfc/rfc5789).

## 6. Biểu đạt hợp đồng bằng OpenAPI và JSON Schema

Schema giúp xác định **trường có bắt buộc xuất hiện không**, **giá trị có thể là null không** và **giá trị rỗng có hợp lệ không**. Đây là ba chiều độc lập.

### 6.1. Một trường bắt buộc vẫn có thể nullable

Ví dụ schema kiểu JSON Schema:

~~~yaml
type: object
required:
  - nickname
properties:
  nickname:
    type: [string, "null"]
    minLength: 1
~~~

Schema này yêu cầu khóa **nickname** phải tồn tại; giá trị có thể là null hoặc chuỗi dài ít nhất một ký tự. Vì vậy:

- **{}**: sai vì thiếu khóa bắt buộc.
- **{"nickname": null}**: hợp lệ.
- **{"nickname": ""}**: sai vì chuỗi ngắn hơn 1.
- **{"nickname": "Na"}**: hợp lệ.

Ngược lại, bỏ **nickname** khỏi danh sách **required** chỉ làm khóa đó **không bắt buộc hiện diện**. Nếu loại của khóa vẫn là **string** thì **{"nickname": null}** vẫn sai. **Optional** không đồng nghĩa với **nullable**.

### 6.2. Schema ví dụ cho tạo mới và cập nhật một phần

OpenAPI 3.1 dùng cú pháp JSON Schema cho union type bao gồm null. Hai schema sau cố ý tách create và patch vì quy tắc hiện diện của trường khác nhau:

~~~yaml
openapi: 3.1.0
info:
  title: Customer Integration API
  version: 1.0.0
components:
  schemas:
    CustomerCreate:
      type: object
      additionalProperties: false
      required:
        - displayName
      properties:
        displayName:
          type: string
          minLength: 1
        nickname:
          type: [string, "null"]
          minLength: 1
        tags:
          type: array
          uniqueItems: true
          items:
            type: string
            minLength: 1
        creditLimit:
          type: integer
          minimum: 0
        marketingOptIn:
          type: boolean

    CustomerPatch:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        nickname:
          type: [string, "null"]
          minLength: 1
        tags:
          type: array
          uniqueItems: true
          items:
            type: string
            minLength: 1
        creditLimit:
          type: integer
          minimum: 0
        marketingOptIn:
          type: boolean
~~~

Ý nghĩa của schema trên:

- **CustomerCreate** yêu cầu **displayName**. Những trường còn lại có thể vắng mặt; **mặc định khi vắng mặt** là trách nhiệm quy định và triển khai của dịch vụ, không được bảo đảm chỉ vì viết schema.
- **CustomerPatch** không có trường nào bắt buộc riêng lẻ, nhưng **minProperties: 1** yêu cầu ít nhất một thuộc tính cập nhật.
- **nickname** cho phép null nhưng không cho phép chuỗi rỗng.
- **tags** cho phép **[]** vì không có **minItems: 1**, nhưng không cho phép null.
- **creditLimit** nhận 0 và các số nguyên không âm; không nhận null hoặc chuỗi **"0"**.
- **marketingOptIn** nhận true/false; không nhận null.
- **additionalProperties: false** từ chối tên trường không có trong schema; đây là một lựa chọn thiết kế cần cân nhắc về khả năng mở rộng hợp đồng.

Schema **chưa diễn tả đầy đủ hành động nghiệp vụ** “nickname null = xóa” hay “tags [] = xóa hết”; những hành động ấy phải xuất hiện trong mô tả endpoint, ví dụ request/response và kiểm thử hợp đồng.

Với **OpenAPI 3.0**, cách thường dùng để cho phép null là **type: string** cùng **nullable: true**. Với **OpenAPI 3.1**, có thể dùng **type: [string, "null"]** theo JSON Schema. Không nên sao chép cú pháp giữa hai phiên bản mà không kiểm tra mức hỗ trợ của công cụ.

### 6.3. Schema không thay thế kiểm tra nghiệp vụ

**minLength: 1** loại bỏ chuỗi **""**, nhưng chuỗi **"   "** vẫn có độ dài lớn hơn 0. Tên hiển thị có thể cần chuẩn hóa khoảng trắng và kiểm tra sau chuẩn hóa. Ngược lại, trường ghi chú hoặc nội dung biên tập có thể cần giữ nguyên khoảng trắng vì chúng mang ý nghĩa.

**uniqueItems: true** kiểm tra trùng phần tử theo giá trị JSON. Nó không tự biết **"VIP"** và **"vip"** có phải cùng một nhãn trong quy tắc nghiệp vụ không. Nếu cần so sánh không phân biệt chữ hoa/thường, dịch vụ phải quy định cách chuẩn hóa.

## 7. Xử lý sự hiện diện mà không đánh mất giá trị hợp lệ

### 7.1. Cạm bẫy trong JavaScript/TypeScript

Mã sau sai với các trường có 0, false hoặc chuỗi rỗng hợp lệ:

~~~javascript
// Sai: 0 và false bị coi như "không có".
const limit = request.creditLimit || current.creditLimit;
const optIn = request.marketingOptIn || current.marketingOptIn;
~~~

Toán tử **||** kiểm tra tính *truthy/falsy* chứ không kiểm tra khóa có xuất hiện hay không. Toán tử **??** giúp giữ 0 và false nhưng vẫn coi **null** và **undefined** tương đương; nó cũng không đủ nếu null có nghĩa là xóa.

Cách mô hình hóa an toàn hơn là lưu **ba trạng thái riêng biệt** trước khi kiểm tra kiểu:

~~~typescript
type FieldInput<T> =
  | { kind: "missing" }
  | { kind: "null" }
  | { kind: "value"; value: T };

function readField<T>(
  body: Record<string, unknown>,
  fieldName: string
): FieldInput<T> {
  if (!Object.prototype.hasOwnProperty.call(body, fieldName)) {
    return { kind: "missing" };
  }

  const value = body[fieldName];
  if (value === null) {
    return { kind: "null" };
  }

  return { kind: "value", value: value as T };
}
~~~

Kết quả phân loại:

~~~typescript
readField({}               , "creditLimit"); // missing
readField({creditLimit: null}, "creditLimit"); // null
readField({creditLimit: 0}  , "creditLimit"); // value(0)
readField({tags: []}        , "tags");        // value([])
readField({marketingOptIn: false}, "marketingOptIn"); // value(false)
~~~

Đây chỉ là **mã phân loại trạng thái**, không phải bộ kiểm tra an toàn kiểu dữ liệu. Ép kiểu **as T** không tự kiểm chứng body thực tế. Sau bước này, phải dùng validation/schema để xác minh đúng kiểu và ràng buộc, rồi mới quyết định giữ, xóa, gán hay trả lỗi. Trong sản phẩm thật, cũng nên kiểm tra body có phải một đối tượng JSON phù hợp hay không trước khi gọi hàm.

### 7.2. Chú ý khi ánh xạ vào backend và cơ sở dữ liệu

Các ngôn ngữ, framework và thư viện serialize có thể làm mất khác biệt giữa **missing** và **null** nếu gán cả hai vào một thuộc tính nullable thông thường. Ví dụ DTO có thuộc tính **nickname** chỉ mang giá trị null sau parse không cho biết người gửi **bỏ qua nickname** hay **chủ động gửi nickname: null**. Với API cập nhật một phần, cần dùng cơ chế theo dõi sự hiện diện của khóa, một kiểu bao ba trạng thái, hoặc dữ liệu patch có biểu diễn thao tác.

Không nên thực hiện cập nhật theo mẫu:

~~~sql
UPDATE customer
SET nickname = COALESCE(:incoming_nickname, nickname)
WHERE id = :customer_id;
~~~

Với **nickname** trong hợp đồng ví dụ, null là lệnh xóa biệt danh, nhưng **COALESCE** sẽ giữ nguyên dữ liệu cũ và làm mất ý định. Cách cập nhật cần dựa vào **cờ hiện diện/hành động**, sau đó mới gán giá trị phù hợp. Với **creditLimit**, null vốn là đầu vào sai và phải bị chặn trước khi truy vấn.

Việc serialize response cũng cần kiểm soát: thư viện tự **bỏ qua tất cả giá trị null** có thể biến **"nickname": null** thành **thiếu nickname**, khiến khách hàng hiểu sai trạng thái. Cần chọn chính sách serialize nhất quán với hợp đồng.

## 8. Các trường hợp biên dễ xuất hiện khi tích hợp nhiều hệ thống

### 8.1. Dữ liệu từ form và hệ thống cũ

Form HTML thường cung cấp dữ liệu dưới dạng chuỗi. Một ô nhập **0** có thể xuất hiện thành **"0"**, checkbox không chọn có thể không xuất hiện trong một số cách gửi form, còn JSON API mong muốn **0** kiểu number và **false** kiểu Boolean. Lớp chuyển đổi phải quy định cụ thể, không giả định mọi đầu vào cùng kiểu.

Một ứng dụng nhập số lượng không được tự biến **"0"** thành thiếu hoặc null. Ngược lại, API không nên lặng lẽ chấp nhận chuỗi số ở nơi hợp đồng đòi số, trừ khi chính hợp đồng quy định rõ cách ép kiểu và lỗi tương ứng.

### 8.2. Chuỗi rỗng, khoảng trắng và Unicode

Các chuỗi **""**, **" "** và **"\n"** đều khác nhau. Chuỗi một khoảng trắng có độ dài khác 0; chuỗi chứa ký tự xuống dòng cũng khác chuỗi rỗng. Quy tắc **trim** nên được áp dụng có chủ đích theo từng trường.

Văn bản Unicode có thể có nhiều cách biểu diễn tương đương về mặt người đọc; một số thao tác như đo độ dài, chuẩn hóa tên hoặc so sánh nhãn cần được thống nhất giữa dịch vụ. Không tự loại bỏ ký tự chỉ vì chúng “trông như khoảng trắng” nếu đó là nội dung hợp lệ.

### 8.3. Mảng rỗng, mảng chứa null và mảng chứa chuỗi rỗng

Ba giá trị dưới đây khác nhau:

~~~json
{
  "a": [],
  "b": [null],
  "c": [""]
}
~~~

- **a** có **0 phần tử**.
- **b** có **1 phần tử**, và phần tử đó là null.
- **c** có **1 phần tử**, và phần tử đó là chuỗi rỗng.

Nếu danh sách nhãn chỉ cho phép chuỗi không rỗng thì chỉ **a** hợp lệ; **b** và **c** sai. Bên gửi cũng không nên chuyển các phần tử null trong mảng thành việc xóa phần tử nếu hợp đồng chưa quy định.

### 8.4. Số 0, số âm, kiểu số và giới hạn miền

**0** có thể biểu thị số dư bằng không, giới hạn không được cấp, số lượng chưa có hoặc vị trí bắt đầu. Nhưng số lượng món hàng trong đơn đặt có thể bắt buộc lớn hơn 0. Kiểm tra **type: integer** chỉ xác định dạng số nguyên; cần thêm **minimum**, **maximum** và quy tắc nghiệp vụ theo đơn vị đo.

Trong JSON, **0** là number, còn **"0"** là string. JSON chuẩn không cho phép các token **NaN** và **Infinity** làm số. Khi tích hợp giữa các ngôn ngữ, cũng phải chú ý mất độ chính xác với số nguyên rất lớn hoặc sai số của số thực; mã định danh dài nên có quyết định kiểu biểu diễn rõ ràng, không mặc định dùng number.

### 8.5. Đối tượng lồng nhau và đường dẫn cập nhật

Giả sử tài nguyên có **address.city** và **address.postalCode**. Payload **{"address": {}}** có thể mang nghĩa khác hoàn toàn với không gửi **address**. Với JSON Merge Patch, đối tượng rỗng làm việc theo quy tắc merge đệ quy, trong khi mảng rỗng thay cả mảng. Với hợp đồng PATCH riêng, có nơi gán **address** thành đối tượng rỗng, có nơi chỉ cập nhật các thành viên xuất hiện; phải ghi rõ quy tắc.

Tương tự, một đối tượng **{"address": {"city": null}}** không tự nói rằng địa chỉ bị xóa, thành phố bị xóa hay thành phố được gán null; điều đó do định dạng patch và hợp đồng xác định.

### 8.6. Trường trùng tên, trường lạ và khác biệt phiên bản

JSON có thể bị gửi với tên thuộc tính xuất hiện lặp lại. Các bộ phân tích cú pháp có thể xử lý khác nhau; không nên dựa vào “giá trị cuối thắng” khi nhận body có khóa trùng. Nên xác định chính sách từ chối hoặc xử lý một cách thống nhất, đặc biệt ở các lớp gateway và backend.

API cần nêu chính sách với **trường lạ**: từ chối, bỏ qua hay lưu lại để chuyển tiếp. Từ chối giúp phát hiện lỗi gõ sai; cho phép mở rộng có thể giúp tương thích với một số client nhưng dễ che giấu lỗi. Khi thêm trường mới, tránh làm thay đổi ý nghĩa của các trường cũ hoặc đột ngột yêu cầu client cũ gửi thêm trường bắt buộc.

## 9. Thiết kế lỗi, phản hồi và bảo toàn dữ liệu

Khi đầu vào không đáp ứng hợp đồng, trả lỗi đủ rõ để máy khách biết **trường nào**, **đang nhận giá trị/kiểu gì** và **cần sửa thế nào**. Ví dụ lỗi kiểm tra nghiệp vụ (HTTP 422 là một lựa chọn; hệ thống cũng có thể quy định HTTP 400 nhất quán):

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-field",
  "title": "Dữ liệu cập nhật không hợp lệ",
  "status": 422,
  "errors": [
    {
      "path": "/creditLimit",
      "code": "expected_integer",
      "message": "creditLimit phải là số nguyên không âm; không nhận chuỗi."
    },
    {
      "path": "/tags",
      "code": "expected_array",
      "message": "tags phải là mảng; dùng [] nếu muốn xóa hết nhãn."
    }
  ]
}
~~~

Phần **errors** là trường mở rộng do API ví dụ tự định nghĩa; không phải thành phần bắt buộc của chuẩn Problem Details. Nên cung cấp mã lỗi ổn định để client xử lý, tránh buộc client phân tích thông báo tiếng Việt.

Một số nguyên tắc vận hành:

- **Kiểm tra toàn bộ yêu cầu trước khi thay đổi dữ liệu** nếu nghiệp vụ yêu cầu cập nhật nguyên tử. Không áp dụng được một nửa rồi trả lỗi cho nửa còn lại mà không có giao kèo rõ ràng.
- **Phân biệt lỗi kiểu, lỗi ràng buộc và lỗi đồng thời.** Ví dụ chuỗi thay cho số là lỗi kiểu, số âm là lỗi miền dữ liệu, còn **If-Match** không khớp là lỗi tiền điều kiện (thường HTTP 412).
- **Không tự điền giá trị 0 hoặc false cho trường bị thiếu khi cập nhật một phần.** Nếu không, một phiên bản client cũ có thể vô tình đặt lại trường mới trên server.
- **Không ghi log quá mức dữ liệu nhạy cảm.** Log tên trường, trạng thái **missing/null/value**, loại lỗi và mã request có thể hữu ích, nhưng giá trị như thông tin cá nhân không nên mặc định được ghi đầy đủ.
- **Kiểm soát vòng đồng bộ.** Nếu hệ thống A xuất **null** còn B bỏ khóa, đồng bộ hai chiều có thể liên tục ghi/xóa hoặc diễn giải khác nhau. Cần bảng ánh xạ trạng thái rõ ràng giữa hợp đồng của A và B.

Một quy tắc mặc định khi **POST** có thể phù hợp cho khởi tạo tài nguyên, nhưng khi **PATCH**, cùng quy tắc đó dễ phá hủy dữ liệu. Tách riêng logic “khởi tạo với default” và “cập nhật dựa trên trường xuất hiện” là quyết định thiết kế quan trọng.

## 10. Ma trận kiểm thử hợp đồng

Giả sử dùng hợp đồng **CustomerPatch** tùy biến ở phần 4. Mỗi test chạy trên trạng thái ban đầu đã biết; kết quả bên dưới là kỳ vọng nghiệp vụ của ví dụ.

| STT | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| 1 | Không có **nickname** trong body nhưng có trường hợp lệ khác | Giữ nguyên biệt danh |
| 2 | **nickname: null** | Xóa biệt danh; response biểu diễn null theo hợp đồng |
| 3 | **nickname: ""** | Từ chối vì chuỗi rỗng |
| 4 | **nickname: " "** | Từ chối nếu quy tắc tên sau chuẩn hóa là không rỗng |
| 5 | **nickname: "Mây"** | Thay biệt danh thành “Mây” |
| 6 | Không có **tags**, nhưng có trường hợp lệ khác | Giữ nguyên mảng nhãn |
| 7 | **tags: []** | Đặt mảng nhãn rỗng |
| 8 | **tags: null** | Từ chối vì sai kiểu/không nullable |
| 9 | **tags: [null]** hoặc **tags: [""]** | Từ chối do phần tử không hợp lệ |
| 10 | Không có **creditLimit**, nhưng có trường hợp lệ khác | Giữ hạn mức |
| 11 | **creditLimit: 0** | Đặt hạn mức 0 |
| 12 | **creditLimit: "0"** | Từ chối vì gửi chuỗi thay cho số |
| 13 | **creditLimit: -1** | Từ chối vì nhỏ hơn 0 |
| 14 | **creditLimit: null** | Từ chối vì không nullable |
| 15 | **marketingOptIn: false** | Chuyển lựa chọn về false |
| 16 | **marketingOptIn: "false"** hoặc **null** | Từ chối vì sai kiểu/nullable |
| 17 | Body **{}** | Từ chối vì yêu cầu ít nhất một trường cập nhật |
| 18 | Body có **displayName** hoặc trường không được khai báo | Từ chối vì trường không được endpoint này hỗ trợ |
| 19 | Body chứa một trường đúng và một trường sai | Không cập nhật nửa chừng nếu quy định nguyên tử |
| 20 | Hai client cập nhật cùng phiên bản bằng **If-Match** | Client với phiên bản cũ bị từ chối; tránh ghi đè ngoài ý muốn |

Khi triển khai tự động, nên kiểm tra cả **HTTP status**, **mã lỗi**, **nội dung lưu trữ sau xử lý** và **biểu diễn response**. Chỉ kiểm tra server trả 2xx là chưa đủ: lỗi xóa mất 0, false hoặc [] có thể vẫn trả thành công.

### 10.1. Kiểm thử ánh xạ giữa hai hệ thống

Ví dụ CRM A cho phép **nickname = null**, trong khi CRM B có thuộc tính **alias** dạng chuỗi và quy định **"" = không có biệt danh**. Bộ tích hợp cần một bảng ánh xạ đã được nghiệp vụ phê duyệt, chẳng hạn:

| CRM A | CRM B | Điều cần xác nhận |
| --- | --- | --- |
| Thiếu **nickname** trong sự kiện cập nhật | Không gửi trường **alias** trong bản cập nhật B | B có hiểu thiếu là giữ nguyên không? |
| **nickname: null** | **alias: ""** | B có dùng chuỗi rỗng làm lệnh xóa không? |
| **nickname: "Na"** | **alias: "Na"** | Có cần chuẩn hóa khoảng trắng/Unicode không? |

Đây chỉ là ánh xạ **nếu đúng hợp đồng của CRM B**. Không thể suy diễn rằng mọi hệ thống đều coi chuỗi rỗng là xóa. Nếu B không có cách biểu diễn thao tác xóa, bộ tích hợp phải dùng endpoint/lệnh xóa phù hợp hoặc phản hồi lỗi có thể xử lý; không được lặng lẽ làm mất yêu cầu.

## 11. Quy trình ra quyết định khi thiết kế một trường API

Với mỗi trường trong request và response, người thiết kế nên chốt lần lượt:

1. **Tên và kiểu:** đây là chuỗi, số, Boolean, mảng, đối tượng hay union type? Có cần giới hạn miền giá trị?
2. **Sự hiện diện:** trường có bắt buộc khi tạo không? Khi cập nhật một phần, thiếu trường có nghĩa là gì?
3. **Khả năng null:** null có được nhận không? Nếu nhận, nghĩa là chưa biết, không áp dụng, lưu null hay yêu cầu xóa?
4. **Giá trị rỗng:** **""**, **[]**, **{}**, **0** và **false** có hợp lệ cho đúng trường đó không? Mỗi giá trị hợp lệ sẽ gây hành động nào?
5. **Hành vi theo phương thức:** POST, PUT, PATCH và GET có cùng hay khác quy tắc? PATCH dùng media type nào?
6. **Mặc định và chuẩn hóa:** mặc định chỉ xuất hiện khi tạo mới hay cả khi đọc? Có trim chuỗi, quy đổi đơn vị hoặc chuẩn hóa nhãn không?
7. **Tương thích:** khi thêm trường hoặc thay đổi nullability, các client và server phiên bản cũ sẽ xử lý ra sao?
8. **Lỗi và kiểm thử:** trường hợp nào trả lỗi kiểu, lỗi nghiệp vụ, lỗi đồng thời? Có test cho cả missing/null/rỗng/0/false không?

Nên viết **bảng quy tắc trường dữ liệu** trong tài liệu API, minh họa bằng payload hợp lệ và không hợp lệ, rồi đưa chính những ví dụ đó vào contract test. Nhờ vậy, người triển khai phía frontend, backend, gateway, SDK và các hệ thống đồng bộ có cùng cách hiểu.

## 12. Ghi nhớ

- **Thiếu trường** là sự vắng mặt của khóa; **null** là một giá trị JSON được gửi rõ ràng.
- **Chuỗi rỗng**, **mảng rỗng**, **số 0** và **false** là những giá trị có kiểu và có thể mang ý nghĩa nghiệp vụ hợp lệ; không gộp chúng thành “không có dữ liệu”.
- **Optional**, **nullable** và **cho phép rỗng** là ba quyết định khác nhau trong schema và validation.
- **PATCH phải nêu rõ định dạng và hành vi**: JSON Merge Patch sử dụng null để xóa thành viên; JSON Patch có thao tác xóa và gán null riêng; một API PATCH tùy biến có thể dùng quy tắc khác nếu được mô tả đầy đủ.
- Hệ thống tích hợp phải **giữ thông tin về sự hiện diện của trường** khi parse, validate, cập nhật, lưu trữ và serialize. Đây là điều kiện để không biến “không thay đổi” thành “xóa” hoặc bỏ qua các giá trị 0/false/[] có chủ ý.

Khi các ngữ nghĩa này được định nghĩa ngay trong hợp đồng API, việc trao đổi dữ liệu qua HTTP trở nên dễ kiểm thử hơn, hạn chế lỗi mất dữ liệu và giúp những lần mở rộng API tương thích hơn với các hệ thống đang tích hợp.
