# Lược đồ ứng dụng, kiểm tra dữ liệu và chuyển đổi phiên bản khi lưu JSON trong Redis

## 1. Vì sao JSON hợp lệ vẫn có thể làm ứng dụng lỗi?

Redis thường được dùng để cache đối tượng, lưu trạng thái session và chia sẻ dữ liệu giữa các dịch vụ Java. Cùng một đối tượng có thể được lưu dưới dạng **RedisJSON document** (khi server có khả năng JSON), **String chứa văn bản JSON** hoặc **Hash** với các field. Dù chọn cách nào, ứng dụng vẫn phải trả lời ba câu hỏi:

1. **Lược đồ (schema):** đối tượng có những trường nào, kiểu dữ liệu là gì, trường nào bắt buộc, quan hệ giữa các trường ra sao?
2. **Kiểm tra dữ liệu (validation):** làm sao loại bỏ dữ liệu thiếu, sai kiểu, không hợp lệ về nghiệp vụ hoặc do phiên bản cũ tạo ra?
3. **Chuyển đổi phiên bản (migration):** khi schema thay đổi, dữ liệu đã tồn tại trong Redis được đọc và cập nhật an toàn thế nào mà không làm hỏng ứng dụng đang chạy?

Xét một String JSON:

```json
{"id":"user-42","name":"An","active":true}
```

Sau một bản triển khai mới, mã Java chuyển sang yêu cầu `displayName` và `status` có giá trị `"ACTIVE"` hoặc `"INACTIVE"`. Chuỗi JSON cũ vẫn **hợp lệ về cú pháp**, nhưng nếu mã mới đọc ngay `displayName` như trường bắt buộc, ứng dụng có thể lỗi hoặc trả kết quả không đúng.

**Redis không tự biết schema nghiệp vụ của đối tượng.** Lệnh `SET` chỉ ghi byte của String. Lệnh `HSET` ghi field/value của Hash. Khả năng JSON document có thể kiểm tra cú pháp JSON, kiểu của một số thao tác và đường dẫn, nhưng **không mặc nhiên thực thi toàn bộ JSON Schema hoặc quy tắc nghiệp vụ của ứng dụng**.

Mục tiêu bài học là xây dựng một hợp đồng dữ liệu rõ ràng, đặt validation ở các ranh giới cần thiết và thiết kế migration phiên bản có thể triển khai an toàn.

## 2. Phân biệt schema, JSON syntax, schema version và revision

Các khái niệm dưới đây liên quan nhưng không thay thế cho nhau:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **JSON syntax** | Dữ liệu có tuân cú pháp JSON không? | `{"active":true}` hợp lệ; `{active:true}` không hợp lệ. |
| **Application schema** | Đối tượng được phép có trường/kiểu/ràng buộc gì? | `id` là chuỗi không rỗng; `status` thuộc tập giá trị xác định. |
| **Business validation** | Đối tượng có hợp lệ theo quy tắc nghiệp vụ không? | Tài khoản bị khóa không được chuyển thẳng sang trạng thái hoạt động. |
| **schemaVersion** | Dữ liệu đang theo phiên bản **cấu trúc** nào? | `1` hay `2`. |
| **revision/version ghi** | Đối tượng đã được sửa bao nhiêu lần, dùng để kiểm soát ghi đồng thời? | `revision: 17`. |
| **API version** | Hợp đồng request/response bên ngoài thuộc phiên bản nào? | `/api/v2/users`. |

Một thay đổi dữ liệu có thể làm `revision` tăng từ 17 lên 18 mà **không đổi** `schemaVersion = 2`. Ngược lại, migration từ schema 1 sang 2 là một thay đổi cấu trúc, không có nghĩa tự động là bản API v2. Không nên dùng cùng một trường `version` mơ hồ cho cả hai nhiệm vụ.

**Ba lớp kiểm tra:**

```text
HTTP / message / data import
           |
           v
    (1) Parse JSON syntax
           |
           v
    (2) Validate schema
           |
           v
    (3) Validate nghiệp vụ/quyền truy cập
           |
           v
        Write Redis
           |
           v
 Read Redis -> nhận diện schemaVersion -> migrate nếu cần
           |
           v
  Validate kết quả -> sử dụng trong Java
```

Validation lúc ghi giúp giảm dữ liệu xấu; validation lúc đọc giúp ứng dụng tự bảo vệ trước dữ liệu cũ, bản ghi hỏng, ghi từ client khác hoặc thay đổi schema chưa hoàn tất.

## 3. Ví dụ xuyên suốt: hồ sơ người dùng từ schema v1 sang v2

**Phiên bản 1** có các trường phẳng:

```json
{
  "schemaVersion": 1,
  "id": "user-42",
  "name": "An",
  "active": true,
  "email": "an@example.invalid"
}
```

**Phiên bản 2** chuyển tên trường và bổ sung cấu trúc rõ hơn:

```json
{
  "schemaVersion": 2,
  "id": "user-42",
  "displayName": "An",
  "status": "ACTIVE",
  "contact": {
    "email": "an@example.invalid"
  },
  "preferences": {
    "marketingEmail": false
  }
}
```

Quy tắc chuyển đổi minh họa:

| V1 | V2 | Điều kiện/chính sách |
| --- | --- | --- |
| `schemaVersion: 1` | `schemaVersion: 2` | Chỉ ghi 2 khi toàn bộ đối tượng đã được chuyển đổi và xác thực thành công. |
| `id` | `id` | Không đổi định danh. |
| `name` | `displayName` | Không chấp nhận tên thiếu hoặc chuỗi rỗng. |
| `active: true` | `status: "ACTIVE"` | Chuyển giá trị Boolean theo một quy tắc xác định. |
| `active: false` | `status: "INACTIVE"` | Không tự suy luận sang trạng thái khác. |
| `email` | `contact.email` | Bảo toàn dữ liệu sau khi kiểm tra định dạng/chính sách. |
| Chưa có | `preferences.marketingEmail: false` | Giá trị mặc định phải được **nghiệp vụ phê duyệt**; không suy đoán sự đồng ý nhận quảng cáo. |

Ví dụ này cố ý chọn giá trị mặc định `false` cho cờ đồng ý nhận quảng cáo. Với dữ liệu nhạy cảm hoặc có quy định pháp lý, không nên tự điền `true`, không giả định “thiếu = đã đồng ý”.

Khi áp dụng thật, phải xác định thêm cách xử lý trường `email` thiếu, dữ liệu `name` sai kiểu, ID trùng, tài khoản đã bị xóa và những giá trị không thể chuyển đổi tự động. Các bản ghi lỗi phải đi qua luồng kiểm tra/quarantine, không bị âm thầm biến thành dữ liệu hợp lệ giả.

## 4. JSON Schema: định nghĩa hợp đồng có thể kiểm tra bằng công cụ

**JSON Schema** là cách mô tả các ràng buộc cấu trúc của tài liệu JSON. Ví dụ dưới đây sử dụng cú pháp JSON Schema Draft 2020-12 cho schema v2:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.invalid/learning/user-profile.v2.schema.json",
  "title": "UserProfileV2",
  "type": "object",
  "required": ["schemaVersion", "id", "displayName", "status", "contact", "preferences"],
  "properties": {
    "schemaVersion": {
      "type": "integer",
      "const": 2
    },
    "id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 128
    },
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    },
    "status": {
      "type": "string",
      "enum": ["ACTIVE", "INACTIVE"]
    },
    "contact": {
      "type": "object",
      "properties": {
        "email": {
          "type": "string",
          "format": "email",
          "maxLength": 254
        }
      },
      "additionalProperties": false
    },
    "preferences": {
      "type": "object",
      "required": ["marketingEmail"],
      "properties": {
        "marketingEmail": {
          "type": "boolean"
        }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

Trong ví dụ này, `schemaVersion` bắt buộc bằng số nguyên 2, `status` thuộc hai giá trị định nghĩa, tên không được rỗng. `contact.email` là **tùy chọn** vì nó không nằm trong `required` của `contact`; nếu có thì phải là chuỗi. Nếu sản phẩm thực yêu cầu email bắt buộc, cần thêm `"required": ["email"]` cho object `contact` theo quyết định nghiệp vụ.

**Lưu ý quan trọng về `format`:** trong JSON Schema Draft 2020-12, một số validator có thể xem `format: "email"` là chú thích nếu chưa bật chế độ kiểm tra định dạng. Do đó không được chỉ nhìn schema mà kết luận email chắc chắn được kiểm tra cú pháp. Cấu hình validator, phiên bản draft và quy tắc nghiệp vụ về email phải được kiểm thử.

### Khi nào dùng `additionalProperties: false`?

Chế độ nghiêm ngặt giúp phát hiện tên field sai, ví dụ `displayname` thay vì `displayName`. Nhưng nó cũng có thể **phá tương thích khi triển khai nhiều phiên bản cùng lúc**: writer mới thêm field, reader cũ dùng schema chặn mọi field lạ sẽ từ chối dữ liệu.

Có hai hướng:

- **Schema nghiêm ngặt:** hợp khi cả luồng dữ liệu có kiểm soát, version được điều phối và người dùng không được thêm trường tự do.
- **Reader chấp nhận trường không biết:** hợp khi cần rolling deployment; vẫn kiểm tra những trường quan trọng và không dùng field lạ cho quyết định bảo mật.

Chọn chính sách có chủ đích. Không “bỏ hết validation” chỉ để vượt lỗi rollout, và cũng không áp dụng `additionalProperties: false` cho mọi reader nếu chưa có kế hoạch tương thích xuôi.

### JSON Schema không thay thế business validation

Một đối tượng có `status: "ACTIVE"` đúng enum vẫn có thể vi phạm quy tắc nghiệp vụ nếu tài khoản đã bị khóa trong database chính. Tương tự, `id` đúng kiểu chuỗi chưa xác nhận ID đó thuộc tenant đang truy cập.

Schema có thể kiểm tra hình dạng dữ liệu; quyền truy cập, quyền sở hữu, quan hệ giữa bản ghi và chuyển trạng thái hợp lệ phải được thực thi tại tầng dịch vụ/nguồn dữ liệu đáng tin cậy.

## 5. Redis có thực thi JSON Schema khi JSON.SET không?

**Không nên giả định như vậy.** Redis có hai khái niệm khác nhau:

- **Redis String chứa JSON:** `SET` chỉ ghi byte; Redis không tự kiểm tra byte đó có phải JSON hợp lệ hay không.
- **Tài liệu JSON có lệnh `JSON.*`:** Redis cần dữ liệu JSON hợp lệ theo định dạng tính năng JSON; lệnh cũng thực hiện một số kiểm tra kiểu và đường dẫn, nhưng **không mặc định thực thi JSON Schema ứng dụng** nói trên.

Các lệnh `JSON.SET`, `JSON.GET` chỉ có khi server đã đăng ký khả năng JSON (ví dụ RedisJSON/Redis Stack hoặc bản phân phối có tính năng tương ứng), không phải mọi Redis standalone đều có.

Kiểm tra trên server thử nghiệm:

```redis
INFO server
COMMAND INFO JSON.SET JSON.GET JSON.NUMINCRBY
```

Nếu `JSON.SET` không có, dùng Redis String hoặc Hash và kiểm tra schema trong Java; không cố chạy các ví dụ `JSON.*` trên server không hỗ trợ. Nếu dùng Redis JSON với index tìm kiếm, cũng phải xác định riêng cơ chế index. **Có index không đồng nghĩa có unique constraint, foreign key hay JSON Schema validation tự động** như một database quan hệ.

### Ví dụ một JSON document sai nghiệp vụ nhưng đúng cú pháp

Trên server hỗ trợ `JSON.*`:

```redis
JSON.SET lab:profile:schema-test $ '{"schemaVersion":2,"id":"user-42","displayName":"","status":"UNKNOWN","contact":{},"preferences":{"marketingEmail":false}}'
JSON.GET lab:profile:schema-test $
```

Đối tượng trên đúng cú pháp JSON nhưng **không đạt** schema v2 vì `displayName` rỗng và `status` không nằm trong enum. Không nên dựa vào việc lệnh Redis trả `OK` để kết luận dữ liệu nghiệp vụ đã hợp lệ.

Thông thường ứng dụng nên validate **trước khi ghi**, sau đó có thể validate lại **sau khi migrate hoặc khi đọc dữ liệu rủi ro cao**.

## 6. Validation theo tầng: từ HTTP đến Redis và trở lại

Một pipeline kiểm tra dễ bảo trì thường gồm các tầng sau:

| Tầng | Nhiệm vụ | Ví dụ lỗi |
| --- | --- | --- |
| **Transport/parsing** | Kiểm tra Content-Type, kích thước request, cú pháp JSON và giới hạn độ sâu. | JSON chưa đóng dấu ngoặc, payload quá lớn. |
| **Schema** | Kiểm tra `required`, kiểu, enum, giới hạn độ dài, cấu trúc object/array. | `schemaVersion="2"` là chuỗi thay vì số nguyên. |
| **Semantic/business** | Kiểm tra quan hệ trường, trạng thái hợp lệ, deadline và chính sách. | Tài khoản bị cấm nhưng status yêu cầu ACTIVE. |
| **Authorization/tenant** | Kiểm tra người gọi có quyền thao tác trên đối tượng/key. | User của tenant A sửa profile của tenant B. |
| **Concurrency** | Kiểm tra revision/điều kiện cập nhật nếu cần. | Hai request cùng đọc revision 17 rồi ghi đè nhau. |
| **Storage response** | Kiểm tra lỗi Redis, timeout, kiểu key, TTL/ACL. | `WRONGTYPE`, `NOPERM`, `MOVED` hoặc mất kết nối. |
| **Read/migration** | Kiểm tra phiên bản dữ liệu đã có; chuyển đổi hoặc từ chối theo chính sách. | Redis còn schemaVersion 1 trong khi service yêu cầu v2. |

### Không coi validation là thao tác thay thế bảo mật

Hạn chế kích thước các field như `displayName`, số phần tử trong array, độ sâu JSON và kích thước toàn bộ tài liệu. Một payload có cú pháp hợp lệ nhưng chứa hàng triệu phần tử có thể gây áp lực CPU/heap khi parse ở Java hoặc chiếm nhiều bộ nhớ trong Redis.

Với user/tenant ID, hãy xác thực ở tầng dịch vụ trước khi tạo tên khóa Redis. Redis ACL có thể giới hạn key pattern, nhưng không tự kiểm tra quyền nghiệp vụ của từng trường JSON trong một key chung.

Không log toàn bộ JSON có thông tin cá nhân hoặc token khi lỗi validation; ghi mã lỗi, vị trí field và định danh trace đã được xử lý phù hợp để chẩn đoán.

### Chuẩn hóa trước hay sau validation?

Một số quy tắc như trim khoảng trắng tên hoặc chuẩn hóa email có thể làm thay đổi dữ liệu. Cần xác định thứ tự rõ ràng:

```text
Parse -> chuẩn hóa được cho phép -> validate schema -> validate nghiệp vụ -> ghi
```

Không tự xóa trường lạ hoặc tự sửa dữ liệu nhạy cảm chỉ để đạt schema nếu việc sửa đó làm mất thông tin. Với dữ liệu nhập cũ, nên có báo cáo các trường bị loại bỏ/biến đổi trong migration.

## 7. Schema versioning: đặt trường nhận diện ở đâu?

Một phương án thông dụng là đặt `schemaVersion` **ở gốc của tài liệu**, có mặt trong mỗi bản ghi:

```json
{
  "schemaVersion": 2,
  "id": "user-42",
  "displayName": "An",
  "status": "ACTIVE",
  "contact": {},
  "preferences": {"marketingEmail": false}
}
```

Khi đọc, ứng dụng quyết định:

```text
schemaVersion == CURRENT
    -> validate, dùng trực tiếp

schemaVersion < CURRENT và có đường nâng cấp được hỗ trợ
    -> migrate từng bước, validate kết quả, sử dụng

schemaVersion > CURRENT
    -> reader quá cũ; không tự ghi đè

schemaVersion thiếu / sai kiểu / không có đường nâng cấp
    -> báo lỗi dữ liệu hoặc chuyển vào quy trình sửa dữ liệu
```

**Không mặc định “không có schemaVersion = phiên bản 1”.** Chỉ cho phép suy luận đó khi dữ liệu legacy được nhận dạng tin cậy qua key namespace, thời điểm tạo, contract cũ hoặc metadata khác. Nếu không, một String lỗi cũng có thể bị hiểu nhầm là dữ liệu v1 rồi bị migrate sai.

### `schemaVersion` khác `revision`

Ví dụ:

```json
{
  "schemaVersion": 2,
  "revision": 18,
  "id": "user-42",
  "displayName": "An",
  "status": "ACTIVE",
  "contact": {},
  "preferences": {"marketingEmail": false}
}
```

`schemaVersion` diễn giải **cấu trúc**. `revision` có thể dùng cho optimistic concurrency control. Nếu dùng một revision trong payload, cần cập nhật nó cùng nội dung bằng thao tác nguyên tử/so sánh điều kiện thích hợp; đọc revision rồi ghi lại ở client không tự bảo vệ khỏi race condition.

Một lựa chọn khác là sử dụng namespace key theo phiên bản, ví dụ `profile:v1:user-42` và `profile:v2:user-42`. Điều này hữu ích khi hai phiên bản phải tồn tại song song, nhưng không thay thế việc mô tả schema trong tài liệu hoặc quản lý TTL/cutover.

## 8. Tương thích ngược và tương thích xuôi trong rolling deployment

Ứng dụng Java không nhất thiết cập nhật đồng thời trên mọi instance. Trong một khoảng triển khai, có thể tồn tại:

```text
Instance A: phiên bản phần mềm cũ, đọc/ghi schema 1
Instance B: phiên bản phần mềm mới, đọc/ghi schema 2
Redis: dữ liệu v1 và v2 cùng tồn tại
```

**Backward compatibility:** reader mới đọc được bản ghi do writer cũ tạo ra.

**Forward compatibility:** reader cũ đọc được dữ liệu do writer mới tạo ra, ít nhất với những trường nó biết và những ràng buộc không bị thay đổi.

Ví dụ đổi `name` thành `displayName` ngay khi một instance cũ vẫn dùng `name` có thể làm instance đó lỗi. Đổi `active: true` thành `status: "ACTIVE"` còn là **thay đổi kiểu và ý nghĩa**, nên không thể giải quyết chỉ bằng việc cho phép trường lạ.

### Mô hình expand–migrate–contract

1. **Expand reader:** triển khai phiên bản mới biết đọc cả v1 và v2; với dữ liệu cũ, chuyển sang domain model thống nhất trong bộ nhớ.
2. **Expand writer nếu cần:** trong giai đoạn chuyển tiếp, giữ định dạng ghi mà reader cũ vẫn hiểu hoặc áp dụng cơ chế dual-write có kiểm soát.
3. **Migrate:** chuyển dữ liệu hiện có theo lô/đọc tới đâu chuyển tới đó, có kiểm tra và retry.
4. **Quan sát:** theo dõi tỷ lệ bản ghi v1/v2, số lỗi validation/migration, độ trễ và consistency.
5. **Contract:** chỉ loại bỏ hỗ trợ v1, field cũ và namespace cũ sau khi xác nhận không còn reader/writer cũ.

Một cách đơn giản để tránh dual-write phức tạp là **triển khai reader hiểu v1/v2 trước**, chờ toàn bộ instance cũ được thay thế, rồi mới bật writer ghi v2. Mọi chiến lược cần được quyết định theo yêu cầu tương thích và khả năng triển khai của hệ thống thực.

Không nâng `schemaVersion` lên 2 khi chỉ đổi một field rồi các field còn lại vẫn ở cấu trúc v1: đó là bản ghi “nửa vời” không tuân thủ hợp đồng v2.

## 9. Chuyển đổi bằng các hàm thuần: v1 → v2 → v3

Một thiết kế dễ kiểm thử là viết **mỗi bước migration thành một hàm xác định**, có đầu vào rõ ràng:

```text
JSON v1
  |
  +--> validate tối thiểu theo quy tắc v1
  |
  v
migrateV1ToV2
  |
  +--> validate toàn bộ v2
  |
  v
JSON v2
  |
  +--> migrateV2ToV3 (khi có bản 3)
  |
  v
JSON v3
```

Các đặc tính nên có:

- **Deterministic:** với cùng input và cùng chính sách, luôn tạo cùng output; không phụ thuộc ngẫu nhiên hoặc thời gian hiện tại nếu không truyền thời gian vào rõ ràng.
- **Không mất dữ liệu âm thầm:** những trường quan trọng bị xóa hoặc đổi nghĩa phải có chính sách và kiểm thử.
- **Idempotent ở cấp orchestration:** nếu bản ghi đã là v2 thì không chạy lại migration v1→v2; nếu job retry sau timeout phải kiểm tra trạng thái hiện có.
- **Có đường báo lỗi:** dữ liệu sai kiểu, phiên bản không hỗ trợ hoặc vi phạm invariant phải được ghi nhận, không tự sửa bằng giá trị giả.
- **Không giả vờ đảo ngược được:** một migration xóa trường cũ có thể không thể rollback dữ liệu nếu chưa có bản sao nguồn hoặc dual-write.

### Ví dụ một quy tắc migration không an toàn

```text
if active is missing:
    status = "ACTIVE"   # Sai: tự cho phép tài khoản đang thiếu trạng thái.
```

Thay vì tự suy luận trạng thái nhạy cảm, hãy phân biệt bản ghi legacy được xác minh rõ (`active` Boolean) và bản ghi sai schema (`active` thiếu hoặc sai kiểu). Chỉ migrate trường hợp đầu, còn trường hợp sau đưa ra luồng xử lý lỗi.

### Cần dùng source of truth khi nào?

Nếu Redis chỉ là **cache**, phương án tốt nhất đôi khi là **invalidate key cũ rồi xây cache v2 từ database chính**, thay vì viết migration phức tạp ngay trên Redis. Nhưng nếu Redis là nơi chứa trạng thái duy nhất của một luồng hoặc data stream quan trọng, xóa và dựng lại không đơn giản; phải có chiến lược backup, durability và đối soát riêng.

## 10. Ví dụ RedisJSON: đọc phiên bản, nâng cấp và kiểm tra lại

Các lệnh sau chỉ chạy được trên **server hỗ trợ JSON.***. Dữ liệu minh họa dùng key riêng:

```redis
JSON.SET lab:profile:json:migrate $ '{"schemaVersion":1,"id":"user-42","name":"An","active":true,"email":"an@example.invalid"}'
JSON.GET lab:profile:json:migrate '$.schemaVersion'
JSON.GET lab:profile:json:migrate $
```

Với JSONPath bắt đầu bằng `$`, kết quả có thể được bọc trong **mảng các kết quả khớp**. Ví dụ truy vấn `$.schemaVersion` có thể trả `[1]`, không phải một số nguyên thô. Client phải giải mã theo hợp đồng của phiên bản RedisJSON đang dùng.

Sau khi **ứng dụng đã validate v1 và chuyển toàn bộ thành v2**, có thể ghi lại gốc tài liệu:

```redis
JSON.SET lab:profile:json:migrate $ '{"schemaVersion":2,"id":"user-42","displayName":"An","status":"ACTIVE","contact":{"email":"an@example.invalid"},"preferences":{"marketingEmail":false}}'
JSON.GET lab:profile:json:migrate '$.schemaVersion'
JSON.GET lab:profile:json:migrate '$.displayName'
```

Lệnh `JSON.SET ... $` ghi giá trị JSON tại gốc; **không tự chạy hàm migrate hoặc JSON Schema validation** của ứng dụng. Ví dụ tuần tự trên chỉ minh họa kết quả mong muốn; **không an toàn trước ghi đồng thời** nếu giữa lúc đọc và ghi có client khác sửa tài liệu. Phần tiếp theo mô tả cách kiểm soát tranh chấp.

### Khi nào cập nhật từng path thay vì thay cả gốc?

Nếu chỉ cần thay `displayName`, `JSON.SET key '$.displayName' '"An"'` có thể phù hợp. Nhưng khi migrate đổi **nhiều trường có ràng buộc với nhau**, cập nhật từng path qua nhiều lệnh có thể khiến reader nhìn thấy trạng thái trung gian; khi đó nên dùng một thao tác thay toàn gốc có điều kiện, transaction hoặc script phù hợp với hạ tầng.

Không dựa vào giá trị `OK` của Redis để kết luận domain invariants đã được xác minh. Redis kiểm tra lệnh, không thay thế validator và authorization của dịch vụ.

## 11. String JSON và Hash: schema phải nằm trong contract ứng dụng

Nếu server không hỗ trợ RedisJSON, vẫn có thể versioning với String hoặc Hash.

### String chứa JSON

```redis
SET lab:profile:string:v1 '{"schemaVersion":1,"id":"user-42","name":"An","active":true}' EX 3600
GET lab:profile:string:v1
TTL lab:profile:string:v1
```

Ứng dụng parse String JSON, kiểm tra `schemaVersion`, migrate sang v2, validate kết quả rồi ghi lại. **Đừng** chỉ dùng `SET key newJson` trong quá trình migration khi chưa xét TTL: `SET` thông thường loại bỏ TTL cũ khi ghi đè.

Redis hỗ trợ `SET key value KEEPTTL` trên những phiên bản phù hợp để giữ hạn hiện có khi ghi đè. Nếu yêu cầu một deadline mới, dùng `SET ... EX/PX/EXAT/PXAT` theo quy tắc nghiệp vụ; không tự gia hạn cache vô tình chỉ vì chuyển schema.

### Redis Hash

Một Hash cũng có thể lưu `schemaVersion` thành một field:

```redis
HSET lab:profile:hash:v1 schemaVersion "1" id "user-42" name "An" active "true"
HGET lab:profile:hash:v1 schemaVersion
HGETALL lab:profile:hash:v1
```

Hash field là các chuỗi byte. `schemaVersion "1"` trong Hash **không** là Number JSON; khi đọc, ứng dụng phải parse và xác minh. Migration có thể dùng `HSET` nhiều field trong **một lệnh**, kết hợp `HDEL` để bỏ field cũ nếu cần. Nhưng `HSET` và `HDEL` là hai lệnh riêng; nếu cần thay đổi toàn bộ schema nguyên tử, dùng transaction/script hoặc key namespace mới với chiến lược chuyển đổi.

**Không chuyển cùng một tên key từ Hash sang String/JSON document trong khi reader cũ vẫn hoạt động.** `GET` trên Hash hoặc `HGET` trên String có thể trả `WRONGTYPE`. Khi thay kiểu lưu, chọn key mới như `profile:v2:user-42` và thay đường đọc/ghi theo kế hoạch.

## 12. Tránh lost update khi migration và request người dùng cùng ghi

Timeline lỗi khi service migrate theo kiểu “đọc–sửa–ghi” không bảo vệ:

```text
T1  Migration đọc v1: name="An"
T2  Request người dùng đổi tên thành "An Tran"
T3  Migration dựa trên bản v1 cũ, ghi v2: displayName="An"

=> Cập nhật mới của người dùng bị ghi đè bởi dữ liệu cũ.
```

Một lệnh `JSON.SET` hay `SET` **nguyên tử ở mức lệnh** không ngăn lost update đã hình thành từ quá trình đọc và tính toán trước đó.

### Optimistic locking với WATCH/MULTI/EXEC

Với một key String JSON hoặc RedisJSON, có thể sử dụng mẫu:

```text
1. WATCH profile:key
2. GET profile:key                    (hoặc JSON.GET trên server hỗ trợ)
3. Parse, kiểm tra phiên bản, migrate và validate tại ứng dụng
4. MULTI
5. SET profile:key <v2> KEEPTTL       (hoặc JSON.SET key $ <v2>)
6. EXEC

Nếu key bị client khác thay đổi trong khoảng WATCH -> EXEC:
  EXEC thất bại/không thực thi transaction -> đọc lại và thử lại có giới hạn.
```

Mẫu trên cần **cùng kết nối** dành cho `WATCH` và `EXEC`, không xen lẫn thao tác của request khác trên kết nối đó. Khi dùng Redis Cluster, các key trong transaction phải thỏa điều kiện hash slot tương thích. Nếu key đã hết hạn hoặc biến mất, xử lý như một trạng thái riêng; không coi migration cache đã thành công rồi vô ý tạo một key v2 vĩnh viễn.

Thực tế cần phân biệt:

- **Concurrency control:** `WATCH` phát hiện key bị đổi trong khoảng xử lý để tránh ghi đè yên lặng.
- **Schema correctness:** validator kiểm tra v2 trước khi gửi lệnh ghi.
- **TTL correctness:** `KEEPTTL` hoặc chiến lược deadline rõ ràng tránh thay đổi thời gian sống ngoài ý muốn.
- **Domain correctness:** chuyển trạng thái nghiệp vụ có thể cần kiểm tra database chính hay nhiều key.

Không kết luận `WATCH` trên một key giải quyết được mọi giao dịch nhiều hệ thống. Khi liên quan SQL và Redis, phải định nghĩa source of truth, idempotency, retry và xử lý lỗi giữa hai hệ thống.

### Cập nhật nhiều trường trong cùng tài liệu

Với migration JSON document gồm `name -> displayName`, `active -> status`, `email -> contact.email`, việc ghi đè **toàn bộ v2 hợp lệ bằng một lệnh**, có `WATCH`/điều kiện thích hợp, thường dễ giữ invariant hơn gửi nhiều `JSON.SET` rời rạc rồi cuối cùng mới cập nhật `schemaVersion`.

Chỉ ghi `schemaVersion:2` **khi tất cả field mới đã được tạo thành công**. Nếu dùng nhiều lệnh để chuyển, cần phối hợp atomicity hoặc reader phải biết xử lý trạng thái trung gian — vốn tăng phức tạp và dễ lỗi.

## 13. Java với Jackson: kiểm tra rồi migrate bằng hàm thuần

Ví dụ sau mô tả **validation thủ công ở mức các field cốt lõi** và chuyển JSON v1 sang v2. Nó minh họa phương pháp, **không thay thế validator JSON Schema đầy đủ** cho tất cả ràng buộc của ứng dụng. Khi muốn chạy JSON Schema Draft 2020-12, hãy chọn thư viện Java hỗ trợ đúng draft và cấu hình kiểm tra `format` theo yêu cầu.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

public class ProfileSchemaMigration {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        String input = """
                {
                  "schemaVersion": 1,
                  "id": "user-42",
                  "name": "An",
                  "active": true,
                  "email": "an@example.invalid"
                }
                """;

        JsonNode source = MAPPER.readTree(input); // Chỉ parse cú pháp.
        JsonNode migrated = toCurrentVersion(source);
        validateV2(migrated);
        System.out.println(MAPPER.writeValueAsString(migrated));
    }

    static JsonNode toCurrentVersion(JsonNode source) {
        if (!source.isObject() || !source.path("schemaVersion").isInt()) {
            throw new IllegalArgumentException("Missing/invalid schemaVersion");
        }

        int version = source.path("schemaVersion").intValue();
        if (version == 2) {
            return source; // Vẫn phải validate ở bên gọi.
        }
        if (version != 1) {
            throw new IllegalArgumentException("Unsupported schema version: " + version);
        }

        requireText(source, "id");
        requireText(source, "name");
        JsonNode active = source.get("active");
        if (active == null || !active.isBoolean()) {
            throw new IllegalArgumentException("active must be boolean");
        }
        JsonNode email = source.get("email");
        if (email != null && !email.isNull() && !email.isTextual()) {
            throw new IllegalArgumentException("email must be string if present");
        }

        ObjectNode v2 = MAPPER.createObjectNode();
        v2.put("schemaVersion", 2);
        v2.put("id", source.get("id").asText());
        v2.put("displayName", source.get("name").asText());
        v2.put("status", active.booleanValue() ? "ACTIVE" : "INACTIVE");

        ObjectNode contact = v2.putObject("contact");
        if (email != null && !email.isNull()) {
            contact.put("email", email.asText());
        }
        v2.putObject("preferences").put("marketingEmail", false);
        return v2;
    }

    static void validateV2(JsonNode doc) {
        if (!doc.isObject() || !doc.path("schemaVersion").isInt()
                || doc.path("schemaVersion").intValue() != 2) {
            throw new IllegalArgumentException("Expected schema version 2");
        }
        requireText(doc, "id");
        requireText(doc, "displayName");
        String status = requireText(doc, "status");
        if (!status.equals("ACTIVE") && !status.equals("INACTIVE")) {
            throw new IllegalArgumentException("Invalid status");
        }
        JsonNode contact = doc.get("contact");
        JsonNode prefs = doc.get("preferences");
        if (contact == null || !contact.isObject()
                || prefs == null || !prefs.isObject()
                || !prefs.path("marketingEmail").isBoolean()) {
            throw new IllegalArgumentException("Invalid nested fields");
        }
    }

    private static String requireText(JsonNode object, String field) {
        JsonNode value = object.get(field);
        if (value == null || !value.isTextual() || value.asText().isBlank()) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return value.asText();
    }
}
```

**Điểm cần nhận xét:**

- `readTree` xác nhận văn bản parse được thành JSON, **không** tự xác nhận schema.
- `toCurrentVersion` từ chối phiên bản không biết và dữ liệu v1 sai kiểu thay vì âm thầm sửa.
- Bản ghi v2 được trả nguyên trạng nếu phiên bản đã đúng, nhưng **vẫn được validate**; không được tin mọi tài liệu có `schemaVersion:2`.
- `validateV2` là ví dụ rút gọn; production phải dùng validator/DTO constraint đầy đủ, kiểm tra giới hạn độ dài, email, trường lạ, quyền truy cập và các invariant nghiệp vụ.
- Hàm thuần chỉ **tạo dữ liệu đã chuyển trong bộ nhớ**. Đưa dữ liệu trở lại Redis phải đi qua optimistic locking/transaction hoặc quy trình ghi đã kiểm soát ở mục trước.

Các đoạn code Java dùng text block và `String.isBlank()`, nên cần JDK hỗ trợ (ví dụ JDK 17). `ObjectMapper` cần thư viện Jackson phù hợp. Không nhầm code chuyển đổi minh họa với một migration job đã có batching, metrics, retry hoặc rollback.

## 14. TTL, cache invalidation và quyết định migrate hay rebuild

Redis sử dụng TTL ở **cấp key** cho String JSON, Hash và JSON document thông thường. Khi thay schema, phải quyết định liệu hành động đó có kéo dài thời gian sống hay không.

| Tình huống | Lựa chọn cần cân nhắc | Rủi ro |
| --- | --- | --- |
| Cache còn 20 giây TTL, migrate tại lần đọc | Giữ deadline cũ nếu chỉ đổi cấu trúc. | `SET` bình thường xóa TTL, có thể biến cache thành key vĩnh viễn. |
| Cache gần hết hạn, nguồn dữ liệu chính có sẵn | Invalidate rồi cache lại từ nguồn với TTL mới nếu nghiệp vụ cho phép. | Thêm tải nguồn; cần chống cache stampede. |
| State chỉ có trong Redis | Migrate có kiểm soát, xác thực và có recovery. | Xóa key để rebuild có thể làm mất dữ liệu không thể tái tạo. |
| Dữ liệu đang bị writer cũ cập nhật | Trì hoãn migration hoặc dùng tương thích/dual-write. | Writer cũ có thể ghi đè tài liệu mới, dù migration đã thành công. |
| Có key v1 và v2 đồng thời | TTL/retention riêng cho cả hai; quy tắc read fallback rõ. | Key cũ tồn tại vô thời hạn hoặc được dùng lại sau cutover. |

**Đặc biệt:** `SET newJson KEEPTTL` có thể giữ hạn cũ của String nếu server hỗ trợ, nhưng chỉ phù hợp khi có cùng key và đúng ngữ nghĩa chuyển đổi. Khi tạo key mới `profile:v2:...`, phải **đặt TTL cho key mới riêng**, vì `KEEPTTL` không có hạn cũ để kế thừa.

Với JSON document, không tự suy đoán mọi lệnh `JSON.SET` có chính xác hành vi TTL giống `SET` String. Kiểm tra `PTTL key` trước/sau trên phiên bản và loại thao tác thực tế, đặc biệt khi migration thay gốc hoặc tái tạo key.

Nếu retention gắn với thời điểm cụ thể (ví dụ 7 ngày sau khi chốt đơn), hãy dùng deadline tuyệt đối/TTL còn lại từ nguồn đáng tin cậy, không tính lại 7 ngày từ mỗi lượt migrate.

## 15. Lập kế hoạch backfill và triển khai không dừng dịch vụ

Với hàng triệu bản ghi, không nên dùng một vòng quét nóng toàn keyspace rồi ghi lại ồ ạt. Kế hoạch thường gồm:

**Giai đoạn 1 — Đo và chuẩn bị**

- Thống kê tỷ lệ v1/v2, số key cần migrate, kích thước tài liệu và trường hợp dữ liệu không hợp lệ.
- Kiểm tra persistence/replication, giới hạn bộ nhớ, thời gian giữ dữ liệu và khả năng rollback.
- Xây bộ test cho migration với bản ghi thật đã được loại thông tin nhạy cảm.
- Định nghĩa migration ID, trạng thái job, metrics và ngưỡng dừng nếu lỗi tăng.

**Giai đoạn 2 — Mở rộng khả năng đọc**

- Triển khai reader hiểu cả v1 và v2, validate trước khi dùng.
- Tách code `toCurrentVersion` ra khỏi luồng lưu trữ để có thể test độc lập.
- Tránh bật writer chỉ ghi v2 cho tới khi các reader cũ không còn bị ảnh hưởng.

**Giai đoạn 3 — Backfill theo lô**

- Quét key theo phạm vi đã xác định, dùng `SCAN` có giới hạn nếu cần phát hiện key (không dùng `KEYS *` trên production).
- **`SCAN` không phải snapshot và có thể trả trùng hoặc bỏ qua key thay đổi trong lúc quét.** Job phải idempotent và có cơ chế rà soát lại.
- Giới hạn số key/giây, CPU, băng thông và kích thước batch; tạm dừng khi p95/p99 latency hoặc lỗi vượt ngưỡng.
- Khi tìm thấy v1, đọc dữ liệu, migrate, validate rồi ghi bằng thao tác có kiểm soát tranh chấp.
- Ghi lại số lượng `migrated`, `already_v2`, `invalid`, `conflict_retry`, `expired`, `failed` để đối soát.

**Giai đoạn 4 — Chuyển writer và đóng hỗ trợ cũ**

- Chỉ bật writer v2 khi các instance cũ và job nền không còn ghi v1.
- Giám sát các bản ghi v1 mới xuất hiện sau cutover để phát hiện writer bị bỏ sót.
- Sau một khoảng tương thích được xác nhận, loại bỏ code v1 và key namespace cũ.
- Giữ phương án rollback **có thể thực thi**: nếu writer đã dùng trường v2 không thể chuyển ngược, rollback phần mềm cũ có thể không an toàn.

### Migration khi đọc hay migration theo lô?

| Cách | Ưu điểm | Hạn chế |
| --- | --- | --- |
| **Lazy migration khi đọc** | Chỉ xử lý key còn được sử dụng, giảm việc quét tất cả cache. | Tăng latency của request đầu; key ít truy cập có thể mãi ở v1. |
| **Eager migration theo lô** | Có thể chủ động đạt tiến độ và số liệu kiểm soát. | Tạo tải Redis, cần checkpoint, retry và xử lý scan không ổn định. |
| **Invalidate và rebuild cache** | Đơn giản khi nguồn dữ liệu chính đáng tin cậy. | Cache miss tăng, có thể gây tải nguồn đột biến. |
| **Dual-read/dual-write có kế hoạch** | Hỗ trợ nhiều phiên bản cùng tồn tại. | Phức tạp về thứ tự cập nhật, lỗi từng nhánh và đối soát. |

Chọn kết hợp theo yêu cầu dữ liệu và quy mô. Không cần chạy backfill mọi cache ngắn hạn nếu key sẽ tự hết TTL trước khi writer mới bắt đầu, **miễn là** các reader cũ/mới đã được điều phối đúng.

## 16. Xác minh sau migration và khả năng rollback

Migration không hoàn tất chỉ vì Redis trả `OK` hoặc `EXEC` thành công. Cần **readback và đối soát** theo nhiều lớp:

| Kiểm tra | Cách thực hiện | Ý nghĩa |
| --- | --- | --- |
| Định dạng | Parse lại tài liệu đã ghi. | Phát hiện lỗi serialization hoặc kiểu key sai. |
| Phiên bản | Xác nhận `schemaVersion == 2`. | Không còn trạng thái trung gian được xem là v2. |
| Schema | Chạy validator v2 trên dữ liệu đã đọc. | Đủ required/enum/kiểu/giới hạn. |
| Business invariant | Kiểm tra các trường thiết yếu với nguồn dữ liệu chính. | Không mất ID, trạng thái hoặc thông tin được bảo toàn. |
| TTL | So sánh `PTTL`/deadline theo chính sách. | Không làm key có hạn thành vĩnh viễn hay kéo hạn sai. |
| Concurrency | Kiểm tra conflict/retry và số bản ghi bị writer cũ sửa lại. | Tránh mất cập nhật âm thầm. |
| Metrics | Theo dõi số v1 còn lại, lỗi, latency và memory. | Xác nhận rollout an toàn. |

**Rollback software** chỉ an toàn nếu reader/writer cũ vẫn hiểu các bản ghi sau migration. **Rollback data** có thể cần bản sao v1, event log hoặc khả năng tái tạo từ source of truth; không tự động có khi schema v2 đã bỏ những trường không thể suy ngược.

Với cache, xóa bản ghi đã migrate rồi rebuild có thể là đường rollback phù hợp. Với state nghiệp vụ chỉ nằm trong Redis, phải định nghĩa backup/restore và thời điểm kiểm tra nhất quán cụ thể, thay vì coi `DEL` là giải pháp rollback.

## 17. Các lỗi thường gặp và hướng xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `JSON.SET` trả `OK` nhưng dữ liệu vi phạm schema. | Redis không mặc nhiên thực thi JSON Schema ứng dụng. | Validate ở Java trước khi ghi và khi đọc/migrate. |
| Reader mới lỗi với bản ghi cũ. | Đổi tên trường hoặc kiểu dữ liệu nhưng chưa có migration/dual-read. | Triển khai reader hỗ trợ cả hai phiên bản trước. |
| `schemaVersion: "2"` bị parse sai. | Chuỗi `"2"` khác số nguyên `2` trong JSON. | Kiểm tra đúng kiểu; không tự ép kiểu tùy tiện. |
| Writer cũ làm mất field `status` sau migration. | Triển khai writer v2 trước khi thay thế writer v1. | Điều phối expand–migrate–contract và theo dõi v1 mới phát sinh. |
| Một migration ghi đè tên vừa sửa. | Đọc–sửa–ghi không có optimistic locking. | Dùng WATCH/CAS hoặc cấu trúc transaction phù hợp. |
| Cache không còn hết hạn. | Ghi đè String bằng `SET` mà không giữ/đặt TTL. | `KEEPTTL` hoặc deadline đúng; kiểm tra PTTL. |
| Key mới mất dữ liệu sau TTL cũ. | Sao chép chính sách TTL không phù hợp với mô hình mới. | Xác định retention của v2 từ nghiệp vụ, không chỉ copy mù quáng. |
| Validator cũ từ chối field mới. | `additionalProperties: false` trong giai đoạn nhiều phiên bản. | Mở rộng reader hoặc dùng hợp đồng tương thích có kiểm soát. |
| Dữ liệu có `schemaVersion:99` bị ghi ngược thành v2. | Reader cũ tự downgrade phiên bản không biết. | Từ chối hoặc route cho dịch vụ mới hơn; không ghi đè. |
| Hash sau chuyển đổi trả `WRONGTYPE`. | Đổi loại key nhưng giữ nguyên tên trong lúc còn client cũ. | Dùng namespace phiên bản và cutover có kế hoạch. |
| `SCAN` chạy mãi hoặc xử lý trùng. | SCAN không snapshot, keyspace thay đổi. | Batch có checkpoint, idempotency và vòng rà soát cuối. |
| Dữ liệu chuyển đổi sai nhưng test đều xanh. | Test chỉ dùng bản ghi lý tưởng, thiếu dữ liệu legacy xấu. | Thêm test cho null/missing/unknown enum/timestamp/giới hạn. |
| RedisJSON hoạt động trên test nhưng không có trên production. | Hai deployment khác khả năng hoặc ACL. | Kiểm tra `COMMAND INFO`, phiên bản và quyền từng môi trường. |

## 18. Bài thực hành và tự đánh giá

### Bài A — Thiết kế schema và chỉ ra dữ liệu không hợp lệ

Cho schema v2 ở mục 4. Hãy đánh giá các JSON:

```json
{"schemaVersion":2,"id":"user-42","displayName":"An","status":"ACTIVE","contact":{},"preferences":{"marketingEmail":false}}
```

```json
{"schemaVersion":"2","id":"user-42","displayName":"","status":"UNKNOWN","contact":{},"preferences":{"marketingEmail":"false"}}
```

Tài liệu thứ nhất có hợp lệ không khi `email` là trường tùy chọn? Tài liệu thứ hai vi phạm những constraint nào? Giải thích vì sao parser JSON có thể chấp nhận cả hai nhưng schema validator chỉ chấp nhận tài liệu đáp ứng cấu trúc.

### Bài B — Chuyển v1 sang v2

Cho bản ghi:

```json
{"schemaVersion":1,"id":"user-77","name":"Binh","active":false}
```

Hãy xây bản v2 có `displayName`, `status`, `contact` và `preferences` theo chính sách minh họa. Giải thích vì sao `contact` có thể là object rỗng, vì sao `marketingEmail` không nên mặc định thành `true`.

Thử chạy hàm `toCurrentVersion` với `schemaVersion:99`, `active:"false"` và `name:null`. Những trường hợp nào cần từ chối thay vì tự sửa?

### Bài C — Phân tích tranh chấp và TTL

Một String JSON v1 có TTL còn 30 giây. Migration đọc bản ghi, user đồng thời đổi tên, migration ghi bản v2 sau 200 ms.

1. Vẽ timeline dẫn tới lost update.
2. Viết các bước `WATCH` → `GET` → validate/migrate → `MULTI` → `SET ... KEEPTTL` → `EXEC`.
3. Nếu `EXEC` bị hủy vì conflict, cần làm gì với dữ liệu đọc cũ?
4. Nếu key đã hết hạn trước khi ghi, có nên tạo lại ngay không?
5. Kiểm tra `PTTL` như thế nào để bảo đảm không vô tình kéo dài thời gian sống?

### Bài D — Rolling deployment không dừng dịch vụ

Giả sử có 12 instance Java cùng đọc/ghi Redis, một nửa chạy phần mềm v1. Hãy đề xuất trình tự:

- Bổ sung reader hiểu v1/v2.
- Thời điểm bật writer v2.
- Cách xử lý bản ghi v1 còn sót.
- Số liệu để biết không còn writer cũ.
- Kế hoạch xử lý dữ liệu không thể migrate.
- Điều kiện đủ để xóa hỗ trợ v1 và namespace cũ.

### Câu hỏi tự kiểm tra

1. JSON parse thành công có đồng nghĩa đối tượng đạt schema nghiệp vụ không?
2. RedisJSON có mặc nhiên kiểm tra `required`, `enum`, `additionalProperties` theo JSON Schema ứng dụng không?
3. `schemaVersion` và `revision` có cùng ý nghĩa không?
4. Vì sao không nên diễn giải bản ghi thiếu version là v1 trong mọi trường hợp?
5. `additionalProperties: false` có thể gây vấn đề gì khi rolling deployment?
6. Vì sao migrate `name` sang `displayName` mà chưa thay reader cũ có thể gây lỗi?
7. Một migration v1→v2 an toàn cần xử lý `active` không phải Boolean như thế nào?
8. `WATCH` giúp tránh loại lost update nào, và nó không giải quyết những giao dịch ngoài Redis nào?
9. Tại sao dùng `SET key newJson` trong migration có thể làm mất TTL?
10. Khi nào nên invalidate/rebuild cache thay vì backfill mọi key trên Redis?
11. Vì sao cần validate bản ghi v2 khi đọc, dù trường `schemaVersion` đã bằng 2?
12. Rollback phần mềm có luôn tương đương rollback schema dữ liệu không?

## 19. Kết luận

Khi lưu JSON trong Redis, **lược đồ thuộc trách nhiệm của ứng dụng**: Redis String, Hash hay JSON document đều không tự thay thế validation nghiệp vụ. Cần phân biệt cú pháp JSON với schema, schemaVersion với revision, và kiểm tra dữ liệu ở cả điểm ghi lẫn điểm đọc những dữ liệu có thể đã lỗi thời.

Chiến lược chuyển đổi nên dùng những hàm migration xác định, validate sau mỗi bước, và triển khai **expand–migrate–contract** để các instance Java không bị lệch hợp đồng. Khi ghi lại Redis, phải bảo vệ cập nhật đồng thời, TTL, kiểu key và quyền truy cập; với Redis Cluster cần xem ràng buộc hash slot cho các thao tác transaction/script nhiều key. Hãy dùng đo lường, readback và khả năng rollback có kiểm chứng trước khi tuyên bố hoàn tất nâng cấp phiên bản.
