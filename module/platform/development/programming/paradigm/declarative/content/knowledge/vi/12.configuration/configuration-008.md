# Phân biệt thiếu giá trị, null, rỗng và giá trị mặc định

Trong **Declarative Programming (lập trình khai báo)**, cấu hình là cách mô tả trạng thái hoặc hành vi mong muốn của một thành phần. Để engine diễn giải cấu hình đúng, cần hiểu chính xác ý nghĩa của từng trường. Một thuộc tính không xuất hiện, một thuộc tính có giá trị `null`, một chuỗi rỗng, một collection rỗng và một giá trị mặc định có thể trông giống nhau ở giao diện hoặc sau khi deserialize, nhưng chúng không nhất thiết mang cùng ý nghĩa.

Ví dụ, một ứng dụng gửi email có trường `replyTo`. Các cấu hình sau có thể biểu thị những yêu cầu khác nhau:

~~~json
{}
~~~

Không khai báo `replyTo`: có thể dùng địa chỉ mặc định của hệ thống hoặc giữ cấu hình hiện tại.

~~~json
{"replyTo": null}
~~~

Khai báo `replyTo` với `null`: có thể có nghĩa xóa địa chỉ trả lời, yêu cầu kế thừa hoặc không có địa chỉ, tùy hợp đồng API.

~~~json
{"replyTo": ""}
~~~

Khai báo chuỗi rỗng: có một giá trị chuỗi đã được cung cấp, nhưng nội dung không có ký tự.

~~~json
{"replyTo": "support@example.com"}
~~~

Khai báo một địa chỉ cụ thể: dùng giá trị này thay cho giá trị khác.

Nếu hệ thống tự động thay mọi trường hợp trên bằng cùng một giá trị mặc định, nó có thể vô tình ghi đè lựa chọn của người dùng hoặc không thực hiện yêu cầu xóa. Vì vậy, trước khi xử lý cấu hình, cần phân biệt **presence (có hiện diện hay không)**, **nullability (có cho phép null hay không)**, **emptiness (có rỗng hay không)** và **defaulting (áp dụng giá trị mặc định)**.

~~~mermaid
flowchart TD
    A[Đọc một thuộc tính cấu hình] --> B{Thuộc tính có hiện diện?}
    B -->|Không| C[Absent: không được cung cấp]
    B -->|Có| D{Giá trị là null?}
    D -->|Có| E[Explicit null]
    D -->|Không| F{Giá trị rỗng?}
    F -->|Có| G[Empty: chuỗi / danh sách / object rỗng]
    F -->|Không| H[Giá trị cụ thể]
    C --> I[Áp dụng chính sách mặc định / kế thừa / giữ nguyên]
    E --> J[Áp dụng ngữ nghĩa null theo hợp đồng]
    G --> K[Chấp nhận, từ chối hoặc xử lý như một giá trị]
    H --> L[Validate và sử dụng giá trị]
~~~

## 1. Bốn trạng thái cần phân biệt

### 1.1. Thiếu giá trị (absent / missing)

Một thuộc tính bị thiếu khi nó không xuất hiện trong cấu trúc đầu vào. Ví dụ:

~~~json
{
  "name": "worker-a"
}
~~~

Object có trường `name` nhưng không có trường `replicas`. Điều này khác với việc trường `replicas` hiện diện và có giá trị `null`, `0` hoặc một số khác.

Thiếu giá trị thường được dùng để biểu thị:

- Người gửi không cung cấp thông tin này.
- Người gửi muốn hệ thống dùng giá trị mặc định.
- Người gửi không có ý định thay đổi trường này trong một bản cập nhật từng phần.
- Trường chỉ được áp dụng trong một số phiên bản hoặc chế độ cấu hình.

Ý nghĩa chính xác phải được quy định trong schema hoặc hợp đồng API. Không nên tự suy ra rằng mọi trường bị thiếu đều phải dùng default; trong API cập nhật, thiếu trường thường có nghĩa “giữ nguyên”.

### 1.2. Null (giá trị null tường minh)

`null` là một giá trị đặc biệt được biểu diễn tường minh trong nhiều định dạng dữ liệu. Nó thường biểu thị:

- Không có giá trị.
- Giá trị chưa biết hoặc chưa xác định.
- Giá trị đã được xóa.
- Không áp dụng trong ngữ cảnh hiện tại.

Các ý nghĩa này khác nhau về nghiệp vụ. Một trường `middleName: null` có thể chỉ có nghĩa người đó không cung cấp tên đệm; một trường `expiresAt: null` có thể có nghĩa không đặt thời hạn; còn `password: null` có thể bị từ chối hoàn toàn.

Vì `null` có nhiều cách diễn giải, schema cần nói rõ trường nào nullable và null có ý nghĩa gì. Không nên dùng null làm giá trị thay thế chung cho mọi loại thiếu dữ liệu.

### 1.3. Rỗng (empty)

Rỗng là một giá trị hiện diện nhưng không chứa phần tử hoặc nội dung. Tùy kiểu dữ liệu, rỗng có thể là:

| Kiểu | Ví dụ rỗng | Ý nghĩa thường gặp |
|---|---|---|
| String | `""` | Chuỗi có độ dài bằng 0 |
| List/Array | `[]` | Collection không có phần tử |
| Object/Map | `{}` | Cấu trúc không có thuộc tính |
| Set | `emptySet()` | Tập hợp không có phần tử |
| Optional | `Optional.empty()` | Không có giá trị được bọc |

Một collection rỗng không giống collection bị thiếu. Trong cấu hình danh sách quyền truy cập, `roles: []` có thể có nghĩa xóa tất cả vai trò; trường `roles` bị thiếu có thể có nghĩa giữ vai trò đang có hoặc dùng vai trò mặc định.

Chuỗi chỉ chứa dấu cách như `"   "` không phải chuỗi rỗng theo nghĩa độ dài bằng 0, nhưng có thể được coi là **blank** (chỉ chứa whitespace) theo quy tắc ứng dụng. `""`, `" "` và `null` cần được xử lý theo chính sách rõ ràng.

### 1.4. Giá trị mặc định (default)

Giá trị mặc định là giá trị được hệ thống chọn khi người dùng không cung cấp giá trị theo quy tắc đã định. Ví dụ:

~~~yaml
server:
  port: 8080
  timeoutSeconds: 30
~~~

Nếu cấu hình không khai báo `timeoutSeconds`, ứng dụng có thể sử dụng 30 giây. Nhưng default có thể được áp dụng ở nhiều tầng: schema, ứng dụng, framework, API server hoặc database. Cần biết tầng nào có thẩm quyền và thời điểm áp dụng.

Default không phải là một trạng thái đầu vào độc lập giống `null` hay `""`; nó là **kết quả của một chính sách** khi xử lý trạng thái đầu vào. Ví dụ, thiếu trường có thể kích hoạt default, trong khi null tường minh có thể bị từ chối hoặc có nghĩa xóa giá trị.

## 2. Bảng so sánh ngắn

| Trạng thái | Thuộc tính có hiện diện? | Có giá trị được cung cấp? | Có thể kích hoạt default? |
|---|---:|---:|---|
| Absent / missing | Không | Không | Thường có, tùy hợp đồng |
| Explicit null | Có | Có, giá trị null | Chỉ khi chính sách quy định |
| Empty string `""` | Có | Có | Thường không tự động |
| Empty list `[]` | Có | Có | Thường không tự động |
| Empty object `{}` | Có | Có | Thường không tự động |
| Concrete value | Có | Có | Không |
| Default đã áp dụng | Có trong trạng thái hiệu lực | Có | Là kết quả của defaulting |

Hãy lưu ý rằng “có giá trị được cung cấp” trong bảng có nghĩa trường đã xuất hiện trong payload; với null, giá trị được cung cấp chính là null. Một số framework làm mất thông tin presence khi deserialize, vì thế tầng ứng dụng có thể không còn phân biệt được absent với explicit null.

## 3. Phân biệt trong JSON

JSON hỗ trợ `null`, string, number, boolean, array và object. JSON không có literal `undefined`, cũng không có cú pháp riêng cho “absent”: một thuộc tính absent đơn giản là không xuất hiện trong object.

Bốn ví dụ:

~~~json
{}
{"timeout": null}
{"timeout": ""}
{"timeout": 30}
~~~

Chúng lần lượt biểu diễn:

1. Không có thuộc tính `timeout`.
2. Có thuộc tính `timeout` với giá trị null.
3. Có thuộc tính `timeout` là chuỗi rỗng.
4. Có thuộc tính `timeout` là số 30.

Một array rỗng và object rỗng cũng là các giá trị JSON hợp lệ:

~~~json
{
  "allowedOrigins": [],
  "metadata": {}
}
~~~

`allowedOrigins` hiện diện và không có phần tử; `metadata` hiện diện và không có thuộc tính con. Chúng khác với trường hợp hai thuộc tính này không có trong payload.

### Không dùng kiểm tra truthy/falsy để xác định presence

Trong JavaScript, các giá trị `undefined`, `null`, `""`, `0` và `false` đều falsy. Nhưng chúng không có cùng ý nghĩa. Đoạn code sau làm mất phân biệt giữa absent, null, chuỗi rỗng, 0 và false:

~~~javascript
if (!config.timeout) {
  config.timeout = 30;
}
~~~

Nếu `timeout` bằng 0 có nghĩa tắt timeout, đoạn code vẫn ghi đè thành 30. Nếu `false` là lựa chọn hợp lệ, nó cũng bị ghi đè.

Muốn kiểm tra thuộc tính có tồn tại trong object hay không, dùng:

~~~javascript
if (Object.hasOwn(config, "timeout")) {
  // Thuộc tính có mặt, kể cả khi giá trị là null, "", 0 hoặc false.
} else {
  // Thuộc tính không được cung cấp.
}
~~~

`"timeout" in config` còn kiểm tra cả thuộc tính kế thừa từ prototype; `Object.hasOwn` chỉ kiểm tra thuộc tính trực tiếp của object. Với dữ liệu JSON parse thành object thông thường, `Object.hasOwn` thường phù hợp hơn để kiểm tra field được gửi.

### Phân biệt undefined và null trong JavaScript

JavaScript có `undefined`, nhưng JSON không thể biểu diễn trực tiếp giá trị này:

~~~javascript
const a = {};
const b = { timeout: undefined };
const c = { timeout: null };

Object.hasOwn(a, "timeout"); // false
Object.hasOwn(b, "timeout"); // true
Object.hasOwn(c, "timeout"); // true

JSON.stringify(a); // "{}"
JSON.stringify(b); // "{}"
JSON.stringify(c); // "{\"timeout\":null}"
~~~

Khi stringify object, thuộc tính có giá trị `undefined` thường bị bỏ qua; thuộc tính có giá trị `null` được giữ lại. Vì vậy, việc chuyển object JavaScript sang JSON có thể làm mất khác biệt giữa absent và thuộc tính `undefined`.

## 4. Phân biệt trong YAML

YAML có nhiều cách biểu diễn null và chuỗi rỗng. Ví dụ:

~~~yaml
defaults:
  retries: 3

explicitNull: null
alsoNull: ~
emptyString: ""
emptyList: []
emptyMap: {}
zero: 0
disabled: false
text: "null"
~~~

Trong ví dụ:

- `defaults` không có key `timeout`.
- `explicitNull` và `alsoNull` có giá trị null theo YAML 1.2.
- `emptyString` là chuỗi có độ dài 0.
- `emptyList` là danh sách rỗng.
- `emptyMap` là map rỗng.
- `zero` là số 0.
- `disabled` là boolean false.
- `text` là chuỗi bốn ký tự `null`, không phải null.

Một giá trị key không có nội dung sau dấu hai chấm, chẳng hạn `timeout:`, thường được parser YAML diễn giải là null. Để biểu diễn chuỗi rỗng, nên viết rõ `timeout: ""`.

### Chú ý phiên bản và parser YAML

YAML 1.1 và YAML 1.2 có khác biệt trong cách phân loại một số scalar không đặt trong dấu nháy, ví dụ `yes`, `no`, `on`, `off`. Một số thư viện vẫn có hành vi tương thích YAML 1.1. Vì vậy, cấu hình cần được kiểm tra bằng parser thực tế mà ứng dụng sử dụng; không nên chỉ dựa vào cách mắt người đọc nhìn chuỗi.

Để giảm mơ hồ:

- Dùng `null` hoặc `~` khi chủ đích khai báo null và parser hỗ trợ theo phiên bản đã chọn.
- Dùng `""` cho chuỗi rỗng.
- Dùng `[]` cho danh sách rỗng.
- Dùng `{}` cho map rỗng.
- Đặt chuỗi có thể bị parser diễn giải thành boolean, số hoặc null trong dấu nháy khi cần giữ kiểu string.

## 5. Phân biệt trong Java: null, Optional và giá trị mặc định

Java có `null` cho kiểu tham chiếu, nhưng không có giá trị null cho primitive như `int`, `boolean` hoặc `long`. Một trường primitive trong DTO có thể mất thông tin về việc người gửi có cung cấp trường hay không.

~~~java
class ServerConfig {
    int timeoutSeconds;
    boolean enabled;
}
~~~

Nếu bộ deserialize tạo object mới mà payload không có hai trường trên, chúng nhận giá trị mặc định của Java: `timeoutSeconds` là `0`, `enabled` là `false`. Sau đó, code không thể biết người gửi đã gửi `0`/`false` hay không gửi trường.

Dùng kiểu bọc có thể giữ khả năng null:

~~~java
class ServerConfig {
    Integer timeoutSeconds;
    Boolean enabled;
}
~~~

Nhưng chỉ dùng wrapper vẫn chưa chắc phân biệt được absent và explicit null: nhiều thư viện deserialize cả hai thành `null`. Muốn phân biệt, cần cơ chế giữ presence, chẳng hạn:

- API binding cung cấp cờ `hasField`.
- DTO lưu riêng `isPresent`.
- Dùng wrapper `FieldUpdate<T>` có các trạng thái rõ ràng.
- Dùng JSON tree/node API trước khi chuyển thành object miền.
- Dùng JSON Patch hoặc một định dạng cập nhật có ngữ nghĩa presence rõ ràng.

### `Map.get` và `containsKey`

Với Java `Map`, `get(key)` có thể trả `null` cả khi key không tồn tại lẫn khi key có tồn tại và được ánh xạ tới null (nếu map cho phép null). Cần dùng `containsKey` để phân biệt:

~~~java
Map<String, Object> config = new HashMap<>();
config.put("timeout", null);

boolean present = config.containsKey("timeout"); // true
Object value = config.get("timeout");             // null

boolean missing = !config.containsKey("retries");
~~~

`getOrDefault` chỉ dùng default khi key không có mapping; nếu key hiện diện và mapping là null, kết quả vẫn là null:

~~~java
config.put("timeout", null);

Object timeout = config.getOrDefault("timeout", 30); // null
Object retries = config.getOrDefault("retries", 3);  // 3
~~~

Đây là khác biệt quan trọng khi triển khai cấu hình động.

### Optional không tự giữ đủ ba trạng thái

`Optional<T>` biểu diễn có giá trị hoặc không có giá trị. Nó hữu ích cho kết quả có thể vắng mặt, nhưng một `Optional.empty()` không tự cho biết trường JSON đã bị thiếu hay được gửi rõ ràng là null. Nhiều bộ deserialize sẽ quy cả hai về cùng một trạng thái.

Không nên dùng `Optional<T>` như cách duy nhất để biểu diễn PATCH nếu nghiệp vụ cần phân biệt “không thay đổi” với “xóa giá trị”. Cần một kiểu có presence riêng.

### Mô hình ba trạng thái cho cập nhật

Một mô hình cập nhật thường cần ba trạng thái:

1. **Absent:** không yêu cầu thay đổi trường.
2. **Set(value):** đặt trường thành giá trị cụ thể; giá trị có thể là chuỗi rỗng hoặc 0 nếu được phép.
3. **Clear:** xóa giá trị hoặc đặt null theo hợp đồng.

Có thể mô tả bằng một kiểu Java:

~~~java
import java.util.Objects;

public final class FieldUpdate<T> {
    public enum Kind { ABSENT, SET, CLEAR }

    private final Kind kind;
    private final T value;

    private FieldUpdate(Kind kind, T value) {
        this.kind = kind;
        this.value = value;
    }

    public static <T> FieldUpdate<T> absent() {
        return new FieldUpdate<>(Kind.ABSENT, null);
    }

    public static <T> FieldUpdate<T> set(T value) {
        return new FieldUpdate<>(Kind.SET, Objects.requireNonNull(value));
    }

    public static <T> FieldUpdate<T> clear() {
        return new FieldUpdate<>(Kind.CLEAR, null);
    }

    public Kind kind() { return kind; }
    public T value() { return value; }
}
~~~

Đây là ví dụ khái niệm; cần thêm validation và giới hạn truy cập theo yêu cầu dự án. Khi áp dụng:

~~~java
switch (update.kind()) {
    case ABSENT -> { /* Giữ nguyên giá trị hiện tại. */ }
    case SET -> current.setValue(update.value());
    case CLEAR -> current.setValue(null);
}
~~~

Nếu trường không nullable, `CLEAR` nên bị từ chối thay vì âm thầm đổi thành default. Với Java 17 trở lên, có thể mô hình hóa các trạng thái bằng sealed interface và record để compiler hỗ trợ kiểm tra đầy đủ nhánh.

Ba trạng thái trên phù hợp khi hợp đồng coi CLEAR là đặt null hoặc xóa giá trị theo cùng một ý nghĩa. Nếu hệ thống phân biệt **xóa thuộc tính khỏi object** với **giữ thuộc tính nhưng lưu explicit null**, cần thêm trạng thái riêng, ví dụ REMOVE, bên cạnh ABSENT, SET và CLEAR (trong đó CLEAR có nghĩa đặt null). Mô hình dữ liệu phải giữ đúng khác biệt mà API hoặc persistence layer cần bảo toàn.

## 6. Null trong SQL và cơ sở dữ liệu

SQL có `NULL`, nhưng ngữ nghĩa của nó không giống chuỗi rỗng hoặc số 0. `NULL` thường biểu thị giá trị không biết hoặc không có. Vì vậy, phép so sánh thông thường với null không cho kết quả true/false như so sánh hai giá trị xác định.

~~~sql
SELECT *
FROM users
WHERE middle_name = NULL;
~~~

Truy vấn trên không tìm được hàng có `middle_name` null theo cách người viết thường mong đợi. Cần dùng:

~~~sql
SELECT *
FROM users
WHERE middle_name IS NULL;
~~~

SQL dùng logic ba giá trị (**three-valued logic**): điều kiện có thể là `TRUE`, `FALSE` hoặc `UNKNOWN`. Ví dụ:

| Biểu thức | Kết quả |
|---|---|
| `NULL = NULL` | UNKNOWN |
| `NULL <> 5` | UNKNOWN |
| `NOT (NULL = 5)` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `NULL IS NOT NULL` | FALSE |

Trong `WHERE`, chỉ hàng có điều kiện `TRUE` được giữ; `FALSE` và `UNKNOWN` đều bị loại. Vì vậy, `NOT (column = 5)` cũng không lấy hàng có `column IS NULL`. Nếu muốn lấy cả giá trị khác 5 lẫn null, cần viết điều kiện rõ ràng:

~~~sql
WHERE column <> 5 OR column IS NULL
~~~

### Empty string trong SQL

Trong phần lớn hệ quản trị cơ sở dữ liệu, chuỗi rỗng `''` khác `NULL`. Tuy nhiên, Oracle Database xử lý chuỗi ký tự có độ dài bằng 0 như `NULL` trong nhiều ngữ cảnh SQL. Điều này có thể khiến ứng dụng chuyển từ PostgreSQL/MySQL sang Oracle gặp khác biệt.

Không nên giả định mọi database có cùng semantics cho `''`, `NULL`, unique constraint hoặc phép so sánh. Hãy kiểm tra tài liệu và hành vi của database đích.

### Default trong INSERT và UPDATE

Default của cột database thường được áp dụng khi câu lệnh INSERT bỏ qua cột hoặc dùng từ khóa `DEFAULT`, tùy hệ quản trị. Gửi explicit `NULL` thường có nghĩa lưu null và có thể vi phạm `NOT NULL`; nó không tự động kích hoạt default.

~~~sql
CREATE TABLE jobs (
    id BIGINT PRIMARY KEY,
    retry_limit INTEGER DEFAULT 3
);

INSERT INTO jobs (id) VALUES (1);                 -- retry_limit dùng default 3
INSERT INTO jobs (id, retry_limit) VALUES (2, 0); -- lưu giá trị 0
INSERT INTO jobs (id, retry_limit) VALUES (3, NULL); -- null nếu cột cho phép
~~~

Nếu muốn ghi đè giá trị cũ bằng default khi UPDATE, phải dùng cú pháp phù hợp với database hoặc cập nhật rõ giá trị mặc định. Không nên mặc định rằng `NULL` có nghĩa “hãy dùng default”.
# Phân biệt thiếu giá trị, null, rỗng và giá trị mặc định

Trong **Declarative Programming (lập trình khai báo)**, cấu hình là cách mô tả trạng thái hoặc hành vi mong muốn của một thành phần. Để engine diễn giải cấu hình đúng, cần hiểu chính xác ý nghĩa của từng trường. Một thuộc tính không xuất hiện, một thuộc tính có giá trị null, một chuỗi rỗng, một collection rỗng và một giá trị mặc định có thể trông giống nhau ở giao diện hoặc sau khi deserialize, nhưng chúng không nhất thiết mang cùng ý nghĩa.

Ví dụ, một ứng dụng gửi email có trường replyTo. Các cấu hình sau có thể biểu thị những yêu cầu khác nhau:

~~~json
{}
~~~

Không khai báo replyTo: có thể dùng địa chỉ mặc định của hệ thống hoặc giữ cấu hình hiện tại.

~~~json
{"replyTo": null}
~~~

Khai báo replyTo với null: có thể có nghĩa xóa địa chỉ trả lời, yêu cầu kế thừa hoặc không có địa chỉ, tùy hợp đồng API.

~~~json
{"replyTo": ""}
~~~

Khai báo chuỗi rỗng: có một giá trị chuỗi đã được cung cấp, nhưng nội dung không có ký tự.

~~~json
{"replyTo": "support@example.com"}
~~~

Khai báo một địa chỉ cụ thể: dùng giá trị này thay cho giá trị khác.

Nếu hệ thống tự động thay mọi trường hợp trên bằng cùng một giá trị mặc định, nó có thể vô tình ghi đè lựa chọn của người dùng hoặc không thực hiện yêu cầu xóa. Vì vậy, trước khi xử lý cấu hình, cần phân biệt **presence (có hiện diện hay không)**, **nullability (có cho phép null hay không)**, **emptiness (có rỗng hay không)** và **defaulting (áp dụng giá trị mặc định)**.

~~~mermaid
flowchart TD
    A[Đọc một thuộc tính cấu hình] --> B{Thuộc tính có hiện diện?}
    B -->|Không| C[Absent: không được cung cấp]
    B -->|Có| D{Giá trị là null?}
    D -->|Có| E[Explicit null]
    D -->|Không| F{Giá trị rỗng?}
    F -->|Có| G[Empty: chuỗi / danh sách / object rỗng]
    F -->|Không| H[Giá trị cụ thể]
    C --> I[Áp dụng chính sách mặc định / kế thừa / giữ nguyên]
    E --> J[Áp dụng ngữ nghĩa null theo hợp đồng]
    G --> K[Chấp nhận, từ chối hoặc xử lý như một giá trị]
    H --> L[Validate và sử dụng giá trị]
~~~

## 1. Bốn trạng thái cần phân biệt

### 1.1. Thiếu giá trị (absent / missing)

Một thuộc tính bị thiếu khi nó không xuất hiện trong cấu trúc đầu vào. Ví dụ:

~~~json
{
  "name": "worker-a"
}
~~~

Object có trường name nhưng không có trường replicas. Điều này khác với việc trường replicas hiện diện và có giá trị null, 0 hoặc một số khác.

Thiếu giá trị thường được dùng để biểu thị:

- Người gửi không cung cấp thông tin này.
- Người gửi muốn hệ thống dùng giá trị mặc định.
- Người gửi không có ý định thay đổi trường này trong một bản cập nhật từng phần.
- Trường chỉ được áp dụng trong một số phiên bản hoặc chế độ cấu hình.

Ý nghĩa chính xác phải được quy định trong schema hoặc hợp đồng API. Không nên tự suy ra rằng mọi trường bị thiếu đều phải dùng default; trong API cập nhật, thiếu trường thường có nghĩa “giữ nguyên”.

### 1.2. Null (giá trị null tường minh)

Null là một giá trị đặc biệt được biểu diễn tường minh trong nhiều định dạng dữ liệu. Nó thường biểu thị:

- Không có giá trị.
- Giá trị chưa biết hoặc chưa xác định.
- Giá trị đã được xóa.
- Không áp dụng trong ngữ cảnh hiện tại.

Các ý nghĩa này khác nhau về nghiệp vụ. Một trường middleName có thể null vì người đó không cung cấp tên đệm; expiresAt có thể null vì không đặt thời hạn; còn password null có thể bị từ chối hoàn toàn.

Vì null có nhiều cách diễn giải, schema cần nói rõ trường nào nullable và null có ý nghĩa gì. Không nên dùng null làm giá trị thay thế chung cho mọi loại thiếu dữ liệu.

### 1.3. Rỗng (empty)

Rỗng là một giá trị hiện diện nhưng không chứa phần tử hoặc nội dung. Tùy kiểu dữ liệu, rỗng có thể là:

| Kiểu | Ví dụ rỗng | Ý nghĩa thường gặp |
|---|---|---|
| String | chuỗi rỗng | Chuỗi có độ dài bằng 0 |
| List/Array | [] | Collection không có phần tử |
| Object/Map | {} | Cấu trúc không có thuộc tính |
| Set | emptySet() | Tập hợp không có phần tử |
| Optional | Optional.empty() | Không có giá trị được bọc |

Một collection rỗng không giống collection bị thiếu. Trong cấu hình danh sách quyền truy cập, roles là danh sách rỗng có thể có nghĩa xóa tất cả vai trò; trường roles bị thiếu có thể có nghĩa giữ vai trò đang có hoặc dùng vai trò mặc định.

Chuỗi chỉ chứa dấu cách như "   " không phải chuỗi rỗng theo nghĩa độ dài bằng 0, nhưng có thể được coi là **blank** (chỉ chứa whitespace) theo quy tắc ứng dụng. Chuỗi rỗng, chuỗi chứa dấu cách và null cần được xử lý theo chính sách rõ ràng.

### 1.4. Giá trị mặc định (default)

Giá trị mặc định là giá trị được hệ thống chọn khi người dùng không cung cấp giá trị theo quy tắc đã định. Ví dụ:

~~~yaml
server:
  port: 8080
  timeoutSeconds: 30
~~~

Nếu cấu hình không khai báo timeoutSeconds, ứng dụng có thể sử dụng 30 giây. Nhưng default có thể được áp dụng ở nhiều tầng: schema, ứng dụng, framework, API server hoặc database. Cần biết tầng nào có thẩm quyền và thời điểm áp dụng.

Default không phải là một trạng thái đầu vào độc lập giống null hay chuỗi rỗng; nó là **kết quả của một chính sách** khi xử lý trạng thái đầu vào. Ví dụ, thiếu trường có thể kích hoạt default, trong khi null tường minh có thể bị từ chối hoặc có nghĩa xóa giá trị.

## 2. Bảng so sánh ngắn

| Trạng thái | Thuộc tính có hiện diện? | Có giá trị được cung cấp? | Có thể kích hoạt default? |
|---|---:|---:|---|
| Absent / missing | Không | Không | Thường có, tùy hợp đồng |
| Explicit null | Có | Có, giá trị null | Chỉ khi chính sách quy định |
| Empty string | Có | Có | Thường không tự động |
| Empty list | Có | Có | Thường không tự động |
| Empty object | Có | Có | Thường không tự động |
| Concrete value | Có | Có | Không |
| Default đã áp dụng | Có trong trạng thái hiệu lực | Có | Là kết quả của defaulting |

Hãy lưu ý rằng “có giá trị được cung cấp” trong bảng có nghĩa trường đã xuất hiện trong payload; với null, giá trị được cung cấp chính là null. Một số framework làm mất thông tin presence khi deserialize, vì thế tầng ứng dụng có thể không còn phân biệt được absent với explicit null.

## 3. Phân biệt trong JSON

JSON hỗ trợ null, string, number, boolean, array và object. JSON không có literal undefined, cũng không có cú pháp riêng cho “absent”: một thuộc tính absent đơn giản là không xuất hiện trong object.

Bốn ví dụ:

~~~json
{}
{"timeout": null}
{"timeout": ""}
{"timeout": 30}
~~~

Chúng lần lượt biểu diễn:

1. Không có thuộc tính timeout.
2. Có thuộc tính timeout với giá trị null.
3. Có thuộc tính timeout là chuỗi rỗng.
4. Có thuộc tính timeout là số 30.

Một array rỗng và object rỗng cũng là các giá trị JSON hợp lệ:

~~~json
{
  "allowedOrigins": [],
  "metadata": {}
}
~~~

allowedOrigins hiện diện và không có phần tử; metadata hiện diện và không có thuộc tính con. Chúng khác với trường hợp hai thuộc tính này không có trong payload.

### Không dùng kiểm tra truthy/falsy để xác định presence

Trong JavaScript, các giá trị undefined, null, chuỗi rỗng, 0 và false đều falsy. Nhưng chúng không có cùng ý nghĩa. Đoạn code sau làm mất phân biệt giữa absent, null, chuỗi rỗng, 0 và false:

~~~javascript
if (!config.timeout) {
  config.timeout = 30;
}
~~~

Nếu timeout bằng 0 có nghĩa tắt timeout, đoạn code vẫn ghi đè thành 30. Nếu false là lựa chọn hợp lệ, nó cũng bị ghi đè.

Muốn kiểm tra thuộc tính có tồn tại trong object hay không, dùng:

~~~javascript
if (Object.hasOwn(config, "timeout")) {
  // Thuộc tính có mặt, kể cả khi giá trị là null, "", 0 hoặc false.
} else {
  // Thuộc tính không được cung cấp.
}
~~~

Toán tử in còn kiểm tra cả thuộc tính kế thừa từ prototype; Object.hasOwn chỉ kiểm tra thuộc tính trực tiếp của object. Với dữ liệu JSON parse thành object thông thường, Object.hasOwn thường phù hợp hơn để kiểm tra field được gửi.

Object.hasOwn có từ ECMAScript 2022. Với môi trường JavaScript cũ hơn, có thể dùng Object.prototype.hasOwnProperty.call(config, "timeout") để kiểm tra thuộc tính trực tiếp.

### Phân biệt undefined và null trong JavaScript

JavaScript có undefined, nhưng JSON không thể biểu diễn trực tiếp giá trị này:

~~~javascript
const a = {};
const b = { timeout: undefined };
const c = { timeout: null };

Object.hasOwn(a, "timeout"); // false
Object.hasOwn(b, "timeout"); // true
Object.hasOwn(c, "timeout"); // true

JSON.stringify(a); // "{}"
JSON.stringify(b); // "{}"
JSON.stringify(c); // "{\"timeout\":null}"
~~~

Khi stringify object, thuộc tính có giá trị undefined thường bị bỏ qua; thuộc tính có giá trị null được giữ lại. Vì vậy, việc chuyển object JavaScript sang JSON có thể làm mất khác biệt giữa absent và thuộc tính undefined.

## 4. Phân biệt trong YAML

YAML có nhiều cách biểu diễn null và chuỗi rỗng. Ví dụ:

~~~yaml
defaults:
  # key "timeout" không xuất hiện

explicitNull: null
alsoNull: ~
emptyString: ""
emptyList: []
emptyMap: {}
zero: 0
disabled: false
text: "null"
~~~

Trong ví dụ:

- defaults có key retries nhưng không có key timeout.
- explicitNull và alsoNull có giá trị null theo YAML 1.2.
- emptyString là chuỗi có độ dài 0.
- emptyList là danh sách rỗng.
- emptyMap là map rỗng.
- zero là số 0.
- disabled là boolean false.
- text là chuỗi bốn ký tự null, không phải null.

Một giá trị key không có nội dung sau dấu hai chấm, chẳng hạn timeout:, thường được parser YAML diễn giải là null. Để biểu diễn chuỗi rỗng, nên viết rõ timeout: "".

### Chú ý phiên bản và parser YAML

YAML 1.1 và YAML 1.2 có khác biệt trong cách phân loại một số scalar không đặt trong dấu nháy, ví dụ yes, no, on, off. Một số thư viện vẫn có hành vi tương thích YAML 1.1. Vì vậy, cấu hình cần được kiểm tra bằng parser thực tế mà ứng dụng sử dụng; không nên chỉ dựa vào cách mắt người đọc nhìn chuỗi.

Để giảm mơ hồ:

- Dùng null hoặc ~ khi chủ đích khai báo null và parser hỗ trợ theo phiên bản đã chọn.
- Dùng chuỗi rỗng có dấu nháy kép cho giá trị string rỗng.
- Dùng [] cho danh sách rỗng.
- Dùng {} cho map rỗng.
- Đặt chuỗi có thể bị parser diễn giải thành boolean, số hoặc null trong dấu nháy khi cần giữ kiểu string.

## 5. Phân biệt trong Java: null, Optional và giá trị mặc định

Java có null cho kiểu tham chiếu, nhưng không có giá trị null cho primitive như int, boolean hoặc long. Một trường primitive trong DTO có thể làm mất thông tin về việc người gửi có cung cấp trường hay không.

~~~java
class ServerConfig {
    int timeoutSeconds;
    boolean enabled;
}
~~~

Nếu bộ deserialize tạo object mới mà payload không có hai trường trên, chúng nhận giá trị mặc định của Java: timeoutSeconds là 0, enabled là false. Sau đó, code không thể biết người gửi đã gửi 0/false hay không gửi trường.

Dùng kiểu bọc có thể giữ khả năng null:

~~~java
class ServerConfig {
    Integer timeoutSeconds;
    Boolean enabled;
}
~~~

Nhưng chỉ dùng wrapper vẫn chưa chắc phân biệt được absent và explicit null: nhiều thư viện deserialize cả hai thành null. Muốn phân biệt, cần cơ chế giữ presence, chẳng hạn:

- API binding cung cấp cờ hasField.
- DTO lưu riêng isPresent.
- Dùng wrapper FieldUpdate<T> có các trạng thái rõ ràng.
- Dùng JSON tree/node API trước khi chuyển thành object miền.
- Dùng JSON Patch hoặc một định dạng cập nhật có ngữ nghĩa presence rõ ràng.

### Map.get và containsKey

Với Java Map, get(key) có thể trả null cả khi key không tồn tại lẫn khi key có tồn tại và được ánh xạ tới null (nếu map cho phép null). Cần dùng containsKey để phân biệt:

~~~java
Map<String, Object> config = new HashMap<>();
config.put("timeout", null);

boolean present = config.containsKey("timeout"); // true
Object value = config.get("timeout");             // null

boolean missing = !config.containsKey("retries");
~~~

getOrDefault chỉ dùng default khi key không có mapping; nếu key hiện diện và mapping là null, kết quả vẫn là null:

~~~java
config.put("timeout", null);

Object timeout = config.getOrDefault("timeout", 30); // null
Object retries = config.getOrDefault("retries", 3);  // 3
~~~

Đây là khác biệt quan trọng khi triển khai cấu hình động.

### Optional không tự giữ đủ ba trạng thái

Optional<T> biểu diễn có giá trị hoặc không có giá trị. Nó hữu ích cho kết quả có thể vắng mặt, nhưng một Optional.empty() không tự cho biết trường JSON đã bị thiếu hay được gửi rõ ràng là null. Nhiều bộ deserialize sẽ quy cả hai về cùng một trạng thái.

Không nên dùng Optional<T> như cách duy nhất để biểu diễn PATCH nếu nghiệp vụ cần phân biệt “không thay đổi” với “xóa giá trị”. Cần một kiểu có presence riêng.

### Mô hình ba trạng thái cho cập nhật

Một mô hình cập nhật thường cần ba trạng thái:

1. **Absent:** không yêu cầu thay đổi trường.
2. **Set(value):** đặt trường thành giá trị cụ thể; giá trị có thể là chuỗi rỗng hoặc 0 nếu được phép.
3. **Clear:** xóa giá trị hoặc đặt null theo hợp đồng.

Có thể mô tả bằng một kiểu Java:

~~~java
public final class FieldUpdate<T> {
    public enum Kind { ABSENT, SET, CLEAR }

    private final Kind kind;
    private final T value;

    private FieldUpdate(Kind kind, T value) {
        this.kind = kind;
        this.value = value;
    }

    public static <T> FieldUpdate<T> absent() {
        return new FieldUpdate<>(Kind.ABSENT, null);
    }

    public static <T> FieldUpdate<T> set(T value) {
        return new FieldUpdate<>(Kind.SET, Objects.requireNonNull(value));
    }

    public static <T> FieldUpdate<T> clear() {
        return new FieldUpdate<>(Kind.CLEAR, null);
    }

    public Kind kind() { return kind; }
    public T value() { return value; }
}
~~~

Đây là ví dụ khái niệm; cần thêm validation và giới hạn truy cập theo yêu cầu dự án. Khi áp dụng:

~~~java
import java.util.Objects;

switch (update.kind()) {
    case ABSENT -> { /* Giữ nguyên giá trị hiện tại. */ }
    case SET -> current.setValue(update.value());
    case CLEAR -> current.setValue(null);
}
~~~

Nếu trường không nullable, CLEAR nên bị từ chối thay vì âm thầm đổi thành default. Với Java 17 trở lên, có thể mô hình hóa các trạng thái bằng sealed interface và record để compiler hỗ trợ kiểm tra đầy đủ nhánh.

Ba trạng thái trên phù hợp khi hợp đồng coi CLEAR là đặt null hoặc xóa giá trị theo cùng một ý nghĩa. Nếu hệ thống phân biệt **xóa thuộc tính khỏi object** với **giữ thuộc tính nhưng lưu explicit null**, cần thêm trạng thái riêng, ví dụ REMOVE, bên cạnh ABSENT, SET và SET_NULL. Mô hình dữ liệu phải giữ đúng khác biệt mà API hoặc persistence layer cần bảo toàn.

## 6. Null trong SQL và cơ sở dữ liệu

SQL có NULL, nhưng ngữ nghĩa của nó không giống chuỗi rỗng hoặc số 0. NULL thường biểu thị giá trị không biết hoặc không có. Vì vậy, phép so sánh thông thường với null không cho kết quả true/false như so sánh hai giá trị xác định.

~~~sql
SELECT *
FROM users
WHERE middle_name = NULL;
~~~

Truy vấn trên không tìm được hàng có middle_name null theo cách người viết thường mong đợi. Cần dùng:

~~~sql
SELECT *
FROM users
WHERE middle_name IS NULL;
~~~

SQL dùng logic ba giá trị (**three-valued logic**): điều kiện có thể là TRUE, FALSE hoặc UNKNOWN. Ví dụ:

| Biểu thức | Kết quả |
|---|---|
| NULL = NULL | UNKNOWN |
| NULL <> 5 | UNKNOWN |
| NOT (NULL = 5) | UNKNOWN |
| NULL IS NULL | TRUE |
| NULL IS NOT NULL | FALSE |

Trong WHERE, chỉ hàng có điều kiện TRUE được giữ; FALSE và UNKNOWN đều bị loại. Vì vậy, NOT (column = 5) cũng không lấy hàng có column IS NULL. Nếu muốn lấy cả giá trị khác 5 lẫn null, cần viết điều kiện rõ ràng:

~~~sql
WHERE column <> 5 OR column IS NULL
~~~

### Empty string trong SQL

Trong phần lớn hệ quản trị cơ sở dữ liệu, chuỗi rỗng khác NULL. Tuy nhiên, Oracle Database xử lý chuỗi ký tự có độ dài bằng 0 như NULL trong nhiều ngữ cảnh SQL. Điều này có thể khiến ứng dụng chuyển từ PostgreSQL/MySQL sang Oracle gặp khác biệt.

Không nên giả định mọi database có cùng semantics cho chuỗi rỗng, NULL, unique constraint hoặc phép so sánh. Hãy kiểm tra tài liệu và hành vi của database đích.

### Default trong INSERT và UPDATE

Default của cột database thường được áp dụng khi câu lệnh INSERT bỏ qua cột hoặc dùng từ khóa DEFAULT, tùy hệ quản trị. Gửi explicit NULL thường có nghĩa lưu null và có thể vi phạm NOT NULL; nó không tự động kích hoạt default.

~~~sql
CREATE TABLE jobs (
    id BIGINT PRIMARY KEY,
    retry_limit INTEGER DEFAULT 3
);

INSERT INTO jobs (id) VALUES (1);                 -- retry_limit dùng default 3
INSERT INTO jobs (id, retry_limit) VALUES (2, 0); -- lưu giá trị 0
INSERT INTO jobs (id, retry_limit) VALUES (3, NULL); -- null nếu cột cho phép
~~~

Nếu muốn ghi đè giá trị cũ bằng default khi UPDATE, phải dùng cú pháp phù hợp với database hoặc cập nhật rõ giá trị mặc định. Không nên mặc định rằng NULL có nghĩa “hãy dùng default”.

## 7. API cập nhật: PUT, PATCH và ý nghĩa của absent/null

API cần quy định rõ absent và null có ý nghĩa gì. Hai phương thức thường gặp là PUT và PATCH:

- **PUT** thường thay thế toàn bộ representation của tài nguyên theo hợp đồng API. Nếu trường bị thiếu, server có thể coi là không được cung cấp trong representation mới và áp dụng validation/default tương ứng.
- **PATCH** cập nhật một phần tài nguyên. Trường bị thiếu thường có nghĩa không thay đổi trường đó; explicit null có thể có nghĩa xóa hoặc đặt null tùy định dạng patch.

Không nên suy ra semantics chỉ từ HTTP method; phải đọc hợp đồng API và media type của payload.

### JSON Merge Patch

JSON Merge Patch (RFC 7396) dùng object JSON để mô tả phần cập nhật:

~~~json
{
  "displayName": "An",
  "middleName": null,
  "tags": []
}
~~~

Trong JSON Merge Patch:

- Trường không xuất hiện: giữ nguyên trường tương ứng trong target.
- Trường có giá trị null: xóa thành viên đó khỏi target object.
- Trường có giá trị khác null: thay thế hoặc merge theo quy tắc của định dạng.
- Array được thay thế như một giá trị toàn bộ; danh sách rỗng đặt array thành rỗng.
- Object lồng nhau được merge đệ quy; object rỗng không tự động xóa toàn bộ các thuộc tính con đang có.

Do đó, Merge Patch dùng null làm lệnh xóa thành viên, không phải cách đặt thuộc tính thành explicit null trong mọi trường hợp. Nếu API cần lưu null như một giá trị thực, phải chọn cách biểu diễn cập nhật khác hoặc định nghĩa hợp đồng riêng.

### JSON Patch

JSON Patch (RFC 6902) mô tả thao tác rõ ràng:

~~~json
[
  {"op": "remove", "path": "/middleName"},
  {"op": "replace", "path": "/displayName", "value": "An"},
  {"op": "replace", "path": "/nickname", "value": null}
]
~~~

remove xóa thuộc tính; replace với value null đặt thuộc tính thành null. Cách này phân biệt hành động xóa với giá trị null tường minh.

### Thiết kế API rõ ràng

Với mỗi field, tài liệu API nên nêu:

| Trường hợp | Hành vi |
|---|---|
| Bị thiếu | Giữ nguyên, dùng default hay báo lỗi? |
| null | Xóa, lưu null, kế thừa hay báo lỗi? |
| Chuỗi rỗng | Giá trị hợp lệ, chuẩn hóa thành null hay từ chối? |
| Danh sách rỗng | Xóa hết phần tử hay dùng danh sách mặc định? |
| Giá trị cụ thể | Thay thế, merge hay thêm vào? |

Một bảng như vậy ngăn client và server hiểu khác nhau về cùng một payload.

## 8. Giá trị mặc định có thể đến từ nhiều tầng

Trong một ứng dụng, default có thể được xác định ở nhiều nơi:

1. **Default trong schema:** mô tả giá trị mặc định của trường theo hợp đồng dữ liệu.
2. **Default trong code:** constructor, builder hoặc logic khởi tạo gán giá trị.
3. **Default của framework:** framework tự gán giá trị khi bind cấu hình.
4. **Default ở API server:** server điền giá trị trước khi lưu tài nguyên.
5. **Default của database:** cột có DEFAULT khi insert theo quy tắc của database.
6. **Default theo môi trường:** giá trị khác nhau giữa development, staging và production.

Nếu nhiều tầng cùng đặt default, cần quy định thứ tự ưu tiên. Một quy tắc phổ biến là giá trị tường minh của người dùng ưu tiên hơn file cấu hình, file cấu hình ưu tiên hơn biến môi trường mặc định, và giá trị mặc định của ứng dụng được dùng cuối cùng. Nhưng đây chỉ là một chính sách mẫu; hệ thống phải định nghĩa cụ thể.

### Biến môi trường và chuỗi rỗng

Biến môi trường thường được đọc như chuỗi. Cần phân biệt biến không tồn tại với biến tồn tại nhưng có giá trị chuỗi rỗng. Ví dụ, APP_REGION không được đặt khác với APP_REGION được đặt thành chuỗi rỗng. API đọc environment cần cung cấp cách kiểm tra presence hoặc trả về null khi biến không tồn tại; sau đó ứng dụng mới quyết định chuỗi rỗng có hợp lệ hay được xem là cấu hình sai.

Không nên dùng thao tác trim rồi kiểm tra chuỗi rỗng cho mọi biến: với một số trường, khoảng trắng có thể là giá trị literal; với trường khác, whitespace-only cần bị từ chối. Quy tắc phụ thuộc kiểu và miền dữ liệu.

### Default trong JSON Schema

JSON Schema có keyword default để mô tả giá trị mặc định được đề xuất cho một thuộc tính. Keyword này mang tính annotation; bản thân bước validation không bắt buộc phải sửa instance hoặc chèn giá trị đó vào payload. Một validator hoặc ứng dụng có thể chọn triển khai bước defaulting riêng, nhưng không nên giả định rằng chỉ khai báo default trong schema là dữ liệu sẽ tự được điền.

Điều này quan trọng khi nhiều client dùng cùng schema: một client có thể tự áp dụng default trong khi client khác chỉ validate. Nếu muốn giá trị mặc định thực sự được lưu, cần quy định rõ thành phần nào chịu trách nhiệm materialize giá trị.

### Ví dụ hợp nhất cấu hình nhiều nguồn

Giả sử ứng dụng lấy cấu hình từ:

- Giá trị mặc định trong code: timeout = 30.
- File cấu hình: timeout = 45.
- Biến môi trường: APP_TIMEOUT = 60.
- Tham số dòng lệnh: --timeout = 90.

Nếu thứ tự ưu tiên là CLI > environment > file > code default, kết quả hiệu lực là 90. Việc merge nên giữ được nguồn gốc để người vận hành biết giá trị đến từ đâu.

Một bảng truy vết cấu hình có thể gồm:

| Field | Giá trị | Nguồn | Có tường minh? |
|---|---:|---|---|
| timeout | 90 | CLI | Có |
| retries | 3 | Code default | Không |
| region | ap-southeast-1 | Environment | Có |

### Null có tham gia vào precedence không?

Đây là quyết định phải làm rõ. Có ít nhất ba chính sách phổ biến:

- **Null được xem như absent:** bỏ qua null và lấy giá trị từ nguồn thấp hơn.
- **Null là giá trị tường minh:** null chặn nguồn thấp hơn và được lưu như một giá trị.
- **Null là lệnh xóa/clear:** xóa giá trị đã được cung cấp ở nguồn thấp hơn.

Không có chính sách nào đúng cho mọi hệ thống. Ví dụ, với secret, null có thể không được phép; với trường description, null có thể xóa mô tả; với biến môi trường, chuỗi rỗng thường là một giá trị hiện diện và không nên tự động coi là absent.

## 9. Defaulting và validation phải tách biệt

Defaulting quyết định giá trị hiệu lực khi không có giá trị tường minh. Validation kiểm tra giá trị được chọn có hợp lệ không. Hai việc này nên là các bước riêng:

1. Parse dữ liệu đầu vào và giữ thông tin presence.
2. Xác định nguồn có thẩm quyền và áp dụng precedence.
3. Áp dụng default theo chính sách cho những trường hợp được phép.
4. Kiểm tra kiểu, miền giá trị và ràng buộc liên trường.
5. Tạo cấu hình hiệu lực bất biến để phần còn lại của ứng dụng sử dụng.

Ví dụ, timeoutSeconds có default là 30 và cho phép khoảng từ 1 đến 300:

| Đầu vào | Kết quả |
|---|---|
| Absent | Dùng 30 |
| null | Từ chối nếu trường không nullable |
| Chuỗi rỗng | Từ chối vì không phải số nguyên hợp lệ |
| 0 | Từ chối vì nằm ngoài miền cho phép |
| 60 | Chấp nhận |
| 500 | Từ chối vì vượt giới hạn |

Không nên biến mọi đầu vào không hợp lệ thành default một cách âm thầm. Điều đó che giấu lỗi cấu hình và khiến hệ thống chạy với hành vi khác điều người vận hành mong muốn.

### Giá trị mặc định cần an toàn

Default là hành vi thực tế của hệ thống khi người dùng không chỉ định. Vì vậy, cần chọn default theo nguyên tắc an toàn:

- Timeout có giới hạn để tránh request treo vô hạn.
- Retry có giới hạn để tránh tạo tải lặp.
- Quyền truy cập mặc định nên theo nguyên tắc least privilege.
- Không bật chế độ debug hoặc public access nếu không có yêu cầu.
- Không dùng secret mặc định yếu trong môi trường thật.
- Không chọn một giá trị có chi phí lớn hoặc tác động phá hủy chỉ vì tiện triển khai.

Một default an toàn và được ghi rõ giúp cấu hình ngắn gọn mà vẫn dự đoán được hành vi.

## 10. Trường hợp thực tế: cập nhật danh sách quyền

Giả sử API quản lý danh sách roles của một người dùng:

~~~json
{}
~~~

Không gửi roles: giữ nguyên danh sách hiện tại trong một PATCH.

~~~json
{"roles": []}
~~~

Gửi danh sách rỗng: xóa tất cả vai trò, nếu chính sách cho phép.

~~~json
{"roles": null}
~~~

Gửi null: có thể bị từ chối vì roles là collection không nullable, hoặc có thể mang ý nghĩa xóa toàn bộ nếu hợp đồng quy định như vậy.

~~~json
{"roles": ["reader", "editor"]}
~~~

Gửi danh sách mới: thay thế danh sách hoặc merge theo hợp đồng API.

Nếu backend dùng đoạn code:

~~~java
if (request.getRoles() == null || request.getRoles().isEmpty()) {
    user.setRoles(defaultRoles);
}
~~~

thì request roles: [] cũng bị chuyển thành defaultRoles. Điều này có thể làm người dùng không thể xóa hết vai trò. Nếu muốn hỗ trợ đủ ngữ nghĩa, backend cần biết field có được gửi hay không và xử lý empty list riêng.

## 11. Trường hợp thực tế: cấu hình timeout

Một cấu hình dịch vụ có thể dùng các giá trị:

| Đầu vào | Diễn giải được chọn |
|---|---|
| Thiếu timeoutMs | Dùng default 3000 ms |
| timeoutMs là null | Báo lỗi vì trường không nullable |
| timeoutMs là chuỗi rỗng | Báo lỗi kiểu dữ liệu |
| timeoutMs bằng 0 | Tắt timeout nếu hợp đồng cho phép; nếu không thì báo lỗi |
| timeoutMs bằng 5000 | Timeout 5 giây |

Không nên mặc định rằng 0 nghĩa là “chưa cung cấp”. Trong nhiều API, 0 có nghĩa tắt, không giới hạn hoặc xử lý ngay. Ý nghĩa cần được ghi rõ và kiểm thử.

## 12. Cấu hình bất biến và nguồn gốc giá trị

Sau khi parse, merge và defaulting, nên tạo một đối tượng **effective configuration** có đầy đủ giá trị hiệu lực và không thay đổi trong suốt một đơn vị xử lý. Điều này giúp các thành phần trong ứng dụng không phải tự diễn giải absent/null/default theo cách riêng.

Ví dụ:

~~~java
public record EffectiveServerConfig(
    int timeoutSeconds,
    int retryLimit,
    boolean enabled
) {}
~~~

Đối tượng hiệu lực có thể không chứa null nếu toàn bộ trường bắt buộc đã được resolve và validate. Nếu cần giải thích vì sao giá trị được chọn, có thể giữ metadata nguồn cấu hình riêng:

~~~java
public record ResolvedValue<T>(
    T value,
    String source,
    boolean explicitlyProvided
) {}
~~~

Không phải ứng dụng nào cũng cần lưu source metadata ở runtime. Nhưng với hệ thống có nhiều lớp cấu hình, việc biết giá trị đến từ CLI, environment, file hay default rất hữu ích khi debug.

## 13. Kiểm thử presence, null, empty và default

Đừng chỉ kiểm thử giá trị hợp lệ điển hình. Mỗi trường cấu hình cần bộ test bao phủ các trạng thái:

| Test case | Điều cần xác nhận |
|---|---|
| Field absent | Có áp dụng default hoặc giữ nguyên đúng hợp đồng không? |
| Explicit null | Có bị từ chối, clear hay lưu null theo quy định không? |
| Empty string | Có được chấp nhận, chuẩn hóa hay từ chối không? |
| Whitespace-only string | Có khác empty string không? |
| Empty array/list | Có thực sự xóa hết phần tử hay được coi như không cung cấp? |
| Empty object/map | Có nghĩa là cấu hình rỗng hay merge không thay đổi? |
| Zero | Có phải giá trị hợp lệ hay mang ý nghĩa đặc biệt? |
| False | Có được giữ nguyên hay bị ghi đè bởi default? |
| Explicit default value | Có phân biệt với việc không cung cấp không nếu cần? |
| Nhiều nguồn cùng đặt giá trị | Thứ tự ưu tiên có được áp dụng nhất quán không? |

### Kiểm thử tương thích giữa client và server

Với API, nên có contract test để xác nhận:

- Client gửi absent, null, empty và concrete value tạo ra payload như dự kiến.
- Server deserialize mà không làm mất presence cần thiết.
- PATCH có semantics đúng cho remove, replace và merge.
- Response phản ánh trạng thái sau khi defaulting theo hợp đồng.
- Các client phiên bản cũ vẫn hoạt động khi server thêm trường mới có default.

### Kiểm thử round-trip

Một bài test hữu ích là parse cấu hình, serialize lại rồi parse lần nữa. Nếu hệ thống cần bảo toàn explicit null hoặc empty, hãy kiểm tra round-trip có giữ được các trạng thái đó không. Một số serializer bỏ qua null hoặc trường default, khiến thông tin presence bị mất.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Thiếu trường và null giống nhau | Absent không xuất hiện; null là giá trị được gửi tường minh. |
| Chuỗi rỗng là null | Chuỗi rỗng là string hiện diện có độ dài 0; null là giá trị riêng. |
| Danh sách rỗng là không gửi danh sách | Danh sách rỗng là một collection hiện diện không có phần tử. |
| 0 và false là thiếu giá trị | Đây có thể là giá trị hợp lệ và không nên bị ghi đè bằng default. |
| Default luôn thay thế null | Default thường áp dụng khi absent; null cần chính sách riêng. |
| Java primitive giữ được việc field có được gửi không | Primitive tự có giá trị mặc định và thường làm mất thông tin presence. |
| Optional phân biệt absent với explicit null | Optional thường chỉ biểu diễn có/không có giá trị; cần presence wrapper nếu phải phân biệt. |
| SQL column = NULL là cách tìm null | Dùng IS NULL; so sánh với NULL tạo kết quả UNKNOWN. |
| PATCH luôn hiểu null là xóa | Ngữ nghĩa phụ thuộc định dạng; JSON Merge Patch và JSON Patch xử lý khác nhau. |
| Default database luôn chạy khi gửi null | Thường chỉ áp dụng khi bỏ cột hoặc yêu cầu DEFAULT; explicit NULL là một giá trị khác. |

## 15. Câu hỏi tự kiểm tra

Một API quản lý cấu hình thông báo có các trường senderName, replyTo và recipients. Hợp đồng quy định:

- senderName thiếu thì dùng tên mặc định; null bị từ chối; chuỗi rỗng bị từ chối.
- replyTo thiếu thì giữ nguyên; null có nghĩa xóa; chuỗi rỗng bị từ chối.
- recipients thiếu thì giữ nguyên; danh sách rỗng có nghĩa xóa toàn bộ; null bị từ chối.

Hãy xác định kết quả của các payload sau trong một PATCH:

~~~json
{}
{"senderName": null}
{"replyTo": null}
{"recipients": []}
{"senderName": "", "recipients": ["a@example.com"]}
~~~

Sau đó suy nghĩ:

- Vì sao không thể dùng một phép kiểm tra truthy/falsy cho cả ba trường?
- DTO Java dùng primitive hoặc wrapper sẽ giữ được bao nhiêu trạng thái?
- Nếu backend nhận JSON Merge Patch, replyTo null được hiểu thế nào?
- Nếu cần đặt một trường thành explicit null thay vì xóa nó, nên chọn định dạng patch nào?
- Nếu default xuất hiện ở cả file cấu hình, environment và code, làm sao biết nguồn nào thắng?
- Khi serialize response, có nên bỏ các trường null hoặc trường đang có giá trị default không? Điều đó ảnh hưởng client như thế nào?

Khi phân biệt được absent, explicit null, empty và default, ta có thể thiết kế schema, API và cấu hình với ngữ nghĩa rõ ràng. Điều này giúp tránh việc vô tình ghi đè giá trị, xóa nhầm dữ liệu, kích hoạt default sai thời điểm hoặc làm mất ý định của người gửi. Đây là một phần quan trọng của lập trình khai báo: mô tả trạng thái cần đạt phải giữ được chính xác ý nghĩa của từng giá trị đầu vào.
