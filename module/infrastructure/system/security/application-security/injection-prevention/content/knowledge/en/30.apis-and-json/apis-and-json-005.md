# Prototype pollution: khi dữ liệu JSON thay đổi hành vi kế thừa thuộc tính trong JavaScript

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **prototype chain**, property lookup, **own property** và **inherited property** của đối tượng JavaScript.
2. Nhận diện **prototype pollution** khác với việc một JSON object bình thường chỉ có key trùng tên `__proto__`.
3. Phân tích hai đường phổ biến: **unsafe assignment/merge** với `__proto__` và **dynamic nested property path** đi qua `constructor.prototype`.
4. Phân biệt việc đổi prototype của **một object đích** với việc làm bẩn **`Object.prototype`** ảnh hưởng tới nhiều object khác.
5. Theo dõi trust boundary từ HTTP body/query, JSON/YAML parser, database, queue hoặc cấu hình tenant tới object construction, property lookup và **gadget/sink**.
6. Viết API an toàn bằng **schema allowlist, DTO có kiểu, `Object.hasOwn`, `Map`, object không prototype** và explicit field assignment.
7. Hiểu vì sao `JSON.parse` đơn lẻ, `Object.assign`, object spread, deep merge, TypeScript, `Object.freeze` và Node `--disable-proto` có **phạm vi bảo vệ khác nhau**.
8. Kiểm thử việc dữ liệu lạ không đổi prototype, không chèn thuộc tính kế thừa vào quyết định quyền và không bị tái diễn giải tại các bước downstream.
9. Phân biệt prototype pollution, **mass assignment**, **NoSQL/operator injection**, **DOM XSS**, **command injection**, cấu hình bị ghi đè và **authorization bypass**.

## 1. Vì sao Prototype pollution nằm trong chương API và JSON?

Một backend Node.js hoặc frontend JavaScript thường biến request body, query string hoặc cấu hình JSON thành **đối tượng**. JavaScript không chỉ lưu các cặp key/value; nhiều đối tượng còn có quan hệ **kế thừa thông qua prototype**.

Điểm nguy hiểm xuất hiện khi ứng dụng cho client cung cấp **key hoặc đường dẫn property**, rồi dùng chúng để sửa một object có prototype hoặc graph đối tượng dùng chung. Nếu key được diễn giải theo **ngữ nghĩa property của JavaScript**, dữ liệu có thể ảnh hưởng tới **lookup, cấu hình mặc định, nhánh điều kiện hoặc API được gọi**.

Đó là cơ chế **prototype pollution**: một actor không được cấp quyền có thể làm thay đổi prototype chain hoặc các property trên prototype mà chương trình khác tin tưởng khi đọc thuộc tính.

Bài này đặt trong module phòng chống injection vì có sự vượt ranh giới **input-as-data → property/graph semantics → hành vi của chương trình**. Tuy nhiên, không phải mọi lần gửi key `__proto__` đều tạo pollution, và không phải mọi pollution đều dẫn đến remote code execution (RCE).

**Trọng tâm:** dữ liệu bên ngoài chỉ được lựa chọn **giá trị theo schema đã duyệt**, không được điều khiển cấu trúc prototype hoặc quyền quyết định của hệ thống.

## 2. Prototype chain và cơ chế tra cứu thuộc tính

Xét:

```javascript
const base = { color: "blue" };
const item = Object.create(base);

item.id = "item-1";

console.log(item.id);                    // "item-1": own property
console.log(item.color);                 // "blue": inherited property
console.log(Object.hasOwn(item, "id"));  // true
console.log(Object.hasOwn(item, "color")); // false
```

Khi đọc `item.color`, JavaScript:

1. Tìm own property `color` trên `item`.
2. Nếu không có, đi tới prototype của `item`.
3. Tiếp tục tìm trên các prototype liên tiếp cho tới khi gặp property hoặc hết chain.

Đối tượng thường tạo bằng object literal có prototype là `Object.prototype`:

```javascript
const value = {};
console.log(Object.getPrototypeOf(value) === Object.prototype); // true
```

Với nhiều đối tượng thường, một property được thêm vào `Object.prototype` có thể xuất hiện như **inherited property** khi truy cập `value.someKey`. Chính vì vậy pollution ở prototype dùng chung có phạm vi rộng.

Nhưng **không phải mọi đối tượng đều kế thừa từ `Object.prototype`**: `Object.create(null)` tạo object không có prototype; các built-ins hoặc class instances có chains khác. Ảnh hưởng thực tế phụ thuộc graph và cách code đọc thuộc tính.

## 3. Own property, inherited property và những phép kiểm tra dễ nhầm

```javascript
const inherited = { isEnabled: true };
const config = Object.create(inherited);
config.theme = "dark";

console.log(config.isEnabled);                      // true
console.log("isEnabled" in config);                 // true
console.log(Object.hasOwn(config, "isEnabled"));    // false
console.log(Object.keys(config));                   // ["theme"]
```

| Cách kiểm tra | Bao gồm inherited property? | Hệ quả |
| --- | --- | --- |
| `obj.key` | Có thể | Có thể đọc giá trị từ prototype khi thiếu own key |
| `obj["key"]` | Có thể | Giống dot lookup |
| `"key" in obj` | **Có** | Không phù hợp để chứng minh client thật sự gửi key |
| `Object.hasOwn(obj, "key")` | **Không** | Kiểm tra trực tiếp own property |
| `Object.keys(obj)` | **Không**, chỉ own enumerable string keys | Hữu ích khi validate shape |
| `Object.entries(obj)` | **Không**, chỉ own enumerable string entries | Không tự validate schema hoặc nested structure |
| `for (const key in obj)` | **Có**, duyệt enumerable inherited keys | Nguy hiểm khi copy/merge không kiểm tra |
| `obj.hasOwnProperty(key)` | Là method có thể bị shadow, thiếu trên null-prototype object | Ưu tiên `Object.hasOwn` |

**Vấn đề bảo mật:** code có thể viết `if (user.isAdmin)` hoặc `if ("approved" in options)` rồi coi giá trị được đọc là **quyết định có quyền**. Nếu thuộc tính không được set trực tiếp và prototype bị điều khiển, logic có thể hoạt động ngoài ý định.

Cần lấy quyền từ **authenticated principal/authorization service**, dùng own-property semantics khi đọc input, và tuyệt đối không dùng object config có thể bị pollution làm bằng chứng authorization.

## 4. Prototype pollution là gì, và không phải gì?

Ba tình huống khác nhau:

**A. Dữ liệu chứa một key nhạy cảm nhưng chưa có hành vi nguy hiểm.**

```javascript
const input = JSON.parse('{"__proto__":{"flag":"demo"}}');
console.log(Object.hasOwn(input, "__proto__")); // true
console.log(Object.getPrototypeOf(input) === Object.prototype); // true
```

`JSON.parse` ở ví dụ này tạo **own data property** tên `__proto__`. Nó **không tự sửa `Object.prototype`** và không khiến `({}).flag` có giá trị `"demo"`.

**B. Ứng dụng gán dữ liệu vào object khác theo cách kích hoạt setter.**

```javascript
const input = JSON.parse('{"__proto__":{"flag":"demo"}}');
const target = {};
Object.assign(target, input);

console.log(Object.hasOwn(target, "flag")); // false
console.log(target.flag);                   // "demo" qua prototype của target
console.log(Object.getPrototypeOf(target).flag); // "demo"

// Không có bằng chứng Object.prototype đã bị sửa:
console.log(({}).flag); // undefined trong môi trường chưa bị pollution
```

Ở đây `Object.assign` đọc own key từ `input` rồi gán vào `target`. Với target có legacy `__proto__` setter kế thừa, assignment có thể thay **prototype của target**. Đây là một loại prototype manipulation, nhưng **chưa phải việc sửa global `Object.prototype`**.

**C. Một thuật toán gán property theo đường dẫn không tin cậy có thể tiến tới prototype chung.**

Ví dụ ý tưởng:

```text
dynamic path = ["constructor", "prototype", "someFlag"]

unsafe nested setter:
  current = target["constructor"]
  current = current["prototype"]
  current["someFlag"] = value
```

Với một ordinary object, lookup `constructor` có thể tìm đến built-in `Object`; `Object.prototype` là object prototype chung. Một thư viện không kiểm soát path có thể sửa prototype chung ở trường hợp tương ứng.

**Không bao giờ cần chạy thử việc thêm property vào `Object.prototype` trong một process dùng chung để hiểu lỗ hổng**. Các bài test trong tài liệu sẽ dùng **target cô lập** và xác minh rằng nguyên trạng prototype được giữ.

## 5. Điểm kích hoạt `__proto__` trong JavaScript

Ở nhiều ordinary objects, `__proto__` được triển khai như một accessor có setter trên `Object.prototype`. Điều này khác một property thông thường:

```javascript
const sample = {};
const newParent = { exampleFlag: true };

sample.__proto__ = newParent; // Minh họa legacy accessor behavior.

console.log(Object.getPrototypeOf(sample) === newParent); // true
console.log(Object.hasOwn(sample, "exampleFlag"));        // false
```

**Không sử dụng cú pháp `obj.__proto__ = ...` trong production code.** Nó được minh họa ở đây chỉ để chỉ ra điều gì xảy ra khi một công cụ merge vô tình đi qua property này.

Có hai điểm ngữ nghĩa dễ nhầm:

- Trong một **JSON string**, tên `"__proto__"` là một key dữ liệu; `JSON.parse` không gọi setter chỉ vì key tồn tại.
- Trong một **assignment** vào ordinary target, một property name `"__proto__"` có thể gặp accessor/setter và thay prototype của target.

Một object literal có cú pháp đặc biệt `{ __proto__: parent }` cũng không đồng nghĩa với một own data property `"__proto__"`; muốn có property dữ liệu tường minh cần dùng API phù hợp như `Object.defineProperty` hoặc data-only parsing.

Trong bài toán API, **tránh dựa vào những khác biệt cú pháp tinh vi này**: nhận fields theo schema hẹp và không copy raw arbitrary keys vào config/domain objects.

## 6. `constructor.prototype` và dynamic property paths

Không phải đường dẫn nào cũng bắt đầu bằng `__proto__`. Một số nested-path utilities nhận:

```json
{
  "path": "profile.displayName",
  "value": "An"
}
```

Business chỉ muốn sửa tên hiển thị. Nhưng nếu utility chấp nhận **bất kỳ** chuỗi property path và tự duyệt graph, nó có thể bị dẫn tới các properties như `constructor` và `prototype`.

Mẫu pseudo-code không an toàn:

```javascript
// KHÔNG AN TOÀN: chỉ mô tả cách một path setter sai hoạt động.
// Không gọi hàm này với input tùy ý.
function unsafeSetPath(root, segments, value) {
  let node = root;
  for (const segment of segments.slice(0, -1)) {
    if (node[segment] == null) node[segment] = {};
    node = node[segment]; // Có thể đi theo inherited property.
  }
  node[segments[segments.length - 1]] = value;
}
```

Các câu hỏi cần xem ở path setter:

1. Nó có **đọc inherited properties** để chuyển node không?
2. Nó có cấm `__proto__`, `prototype` và `constructor` ở vị trí có thể tạo prototype path không?
3. Nó có phân biệt **own data property** với accessor/getter không?
4. Nó có cho client truyền arbitrary nested path không, hay chỉ một tập path đã review?
5. Nó có dùng `Object.create(null)`, `Map` hay cấu trúc có kiểu không?
6. Nó có thể đi tới object chia sẻ hoặc class prototype không?

Chặn ba tên đặc biệt là **lớp bảo vệ phụ** cho generic path utilities. **Giải pháp tốt hơn** là để caller chọn một **field ID enum**, rồi code sở hữu đường gán thực tế.

## 7. Luồng tấn công: từ JSON tới security-sensitive gadget

```mermaid
flowchart TD
    A["Client JSON / query / import"] --> B["Parser thành keys/values"]
    B --> C["Unsafe merge / deep setter / hydrator"]
    C --> D["Prototype hoặc inherited config thay đổi"]
    D --> E["Một code path khác đọc property"]
    E --> F{"Property tác động tới điều gì?"}
    F --> G["Authorization/default config"]
    F --> H["URL/HTML/command/query sink"]
    F --> I["Resource/DoS"]
    G --> J["Hậu quả phụ thuộc gadget, quyền và môi trường"]
    H --> J
    I --> J
```

Các thành phần:

- **Source:** input từ HTTP, GraphQL variables, file import, URL query, cookie, queue, database hoặc tenant configuration.
- **Parser:** có thể chỉ tạo object bình thường; bản thân parser chưa chắc nguy hiểm.
- **Pollution sink:** merge/assign/nested setter sử dụng keys như một phần **cấu trúc JavaScript**.
- **Gadget:** code trong ứng dụng hoặc thư viện **đọc một property** rồi thực hiện hành vi nhạy cảm.
- **Impact:** phụ thuộc việc gadget có reachable không, lớp quyền và bề mặt sink.

**Prototype pollution không tự động bằng RCE, XSS hay auth bypass.** Cần có cả một **property có thể điều khiển** và một code path thực sự dùng property đó theo cách không an toàn.

## 8. Unsafe shallow merge bằng Object.assign

Ví dụ ứng dụng nhận tùy chọn giao diện:

```javascript
function unsafeMergePreferences(rawBody) {
  const parsed = JSON.parse(rawBody); // Data-only ở bước này.
  const preferences = { theme: "light" };

  // KHÔNG AN TOÀN nếu keys tùy ý từ client:
  Object.assign(preferences, parsed);
  return preferences;
}

const prefs = unsafeMergePreferences(
  '{"__proto__":{"featureFlag":true}}'
);

console.log(prefs.featureFlag);          // true: inherited từ prototype mới
console.log(Object.hasOwn(prefs, "featureFlag")); // false
```

Kết quả cho thấy **prototype của object `preferences` có thể đổi**, nhưng **không chứng minh `Object.prototype` của toàn process đã bị sửa**. Đừng gắn nhãn “global pollution” cho mọi phép gán `__proto__`.

Ngay cả thay prototype của **một config object** cũng có thể nghiêm trọng nếu code dùng `preferences.featureFlag` để quyết định feature hoặc quyền. Nếu config truyền sâu vào thư viện khác, ảnh hưởng có thể xảy ra cách xa endpoint nhận request.

### Đường sửa: không copy raw keys

```javascript
function parsePreferences(rawBody) {
  const input = JSON.parse(rawBody);

  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Preferences phải là JSON object");
  }

  const allowed = new Set(["theme", "notifications"]);
  for (const key of Object.keys(input)) {
    if (!allowed.has(key)) {
      throw new TypeError("Field ngoài schema");
    }
  }

  if (!Object.hasOwn(input, "theme") ||
      input.theme !== "light" && input.theme !== "dark") {
    throw new TypeError("Theme không hợp lệ");
  }
  if (!Object.hasOwn(input, "notifications") ||
      typeof input.notifications !== "boolean") {
    throw new TypeError("notifications không hợp lệ");
  }

  // Mỗi field được gán bởi code, không lặp qua raw object.
  return {
    theme: input.theme,
    notifications: input.notifications,
  };
}
```

Đây chỉ là parser nhỏ. Production cần giới hạn byte/depth, xử lý duplicate JSON keys theo policy, authentication và authorization riêng. Nhưng đường code này không cho user tùy ý điều khiển property name của output object.

## 9. Deep merge: recursion tạo thêm bề mặt

Các hàm deep merge thường dùng để trộn config:

```text
defaults:
  theme: light
  notifications:
    email: true

request:
  notifications:
    email: false

result:
  theme: light
  notifications:
    email: false
```

Nếu merge tự động đi qua **mọi nested key** và tạo/gán object tại mỗi cấp, attacker có thể thử các property paths dẫn tới prototype. Lỗi có thể nằm trong:

- Utility merge do nhóm tự viết.
- Một dependency đã lỗi thời.
- Query/body parsers tạo nested objects từ `a[b][c]`.
- Settings editor lưu arbitrary keys.
- Template/ORM hydrator.
- Các plugin hoặc import pipelines áp config patch.
- Function dạng `set(object, path, value)`.

Một code review chỉ tìm `Object.assign` sẽ bỏ qua **deep merge**; cần tìm cả `merge`, `defaultsDeep`, `set`, `assignIn`, custom recursive loops và những API tạo object từ path.

Đặc biệt với config có nhiều tầng, **validate toàn bộ cây** trước khi merge. Validate chỉ root fields nhưng bỏ qua nested properties vẫn có thể mở đường qua `settings.theme.custom` hoặc các options objects.

## 10. “Chặn key nguy hiểm” có đủ không?

Một guard thường gặp:

```javascript
const FORBIDDEN_STRUCTURAL_KEYS = new Set([
  "__proto__", "prototype", "constructor",
]);

function assertSafeStructuralKey(key) {
  if (FORBIDDEN_STRUCTURAL_KEYS.has(key)) {
    throw new TypeError("Key không được phép trong object path");
  }
}
```

Guard này có ích trong những generic object-construction utilities, nhưng cần hiểu giới hạn:

- **Không phải mọi chuỗi `"constructor"` trong mọi trường đều nguy hiểm.** Một trường free-form text chứa từ đó là dữ liệu hợp lệ; chính **vị trí được dùng làm structural key/path** mới quan trọng.
- Chặn một key ở **root** không bảo vệ các nested keys.
- Parser có thể tạo keys bằng encoded paths, Unicode normalization hoặc dot/bracket notation khác.
- Một utility có thể đọc getters/accessors hoặc kế thừa properties ngoài ý muốn ngay cả khi những key cụ thể bị cấm.
- Unsafe merge có thể ảnh hưởng config/authorization bởi **các field bình thường** như `isAdmin` hoặc `debug` (đó là mass assignment/logic flaw riêng).
- Các thư viện và runtime khác nhau có thêm những trường hợp prototype/type semantics khác nhau.
- Allowlist keys không thay kiểm tra **kiểu và miền giá trị**.

Do đó ưu tiên **positive schema allowlist** và **typed field mapping**; forbidden keys là defense in depth khi phải giữ một generic setter.

## 11. Inherited defaults: gadget phổ biến ở ứng dụng

Một gadget không nhất thiết là lời gọi shell. Ví dụ đơn giản về default:

```javascript
const inheritedConfig = { allowExport: true };
const requestConfig = Object.create(inheritedConfig);

if (requestConfig.allowExport) {
  // Nhánh được chạy dù requestConfig không có own allowExport.
}

console.log(Object.hasOwn(requestConfig, "allowExport")); // false
```

Nếu ứng dụng viết:

```javascript
// SAI nếu điều kiện được dùng làm bằng chứng phân quyền:
if (requestOptions.isAdmin) {
  return exportAllTenantRecords();
}
```

thì một inherited property có thể gây ra quyết định sai nếu object hoặc prototype bị nhiễm.

**Không sửa vấn đề này bằng cách chỉ thêm `Object.hasOwn(requestOptions, "isAdmin")` rồi tin dữ liệu từ client.** Nếu client có thể gửi own `isAdmin: true`, nó vẫn là giá trị **không có thẩm quyền**.

Mô hình đúng:

```javascript
function mayExport(principal, tenantId) {
  // Ví dụ: authorization service đã xác minh principal và tenant.
  return authz.can(principal, "records.export", tenantId);
}

if (!mayExport(ctx.principal, ctx.tenant.id)) {
  throw new ForbiddenError();
}
```

Prototype pollution có thể làm lộ ra một authorization flaw, nhưng **nguồn của quyền** phải là identity/ACL/trusted policy, không phải một object request/config bất kỳ.

## 12. Những hậu quả có thể xảy ra, và điều kiện đi kèm

| Nhóm hậu quả | Gadget/đường đọc property cần có | Không nên kết luận vội |
| --- | --- | --- |
| **Authorization bypass** | Code dùng property kế thừa làm cờ quyền | Không phải mọi pollution đều bypass auth |
| **Configuration override** | Library đọc default options từ object bị pollution | Phụ thuộc object flow và phiên bản |
| **DOM XSS** | Frontend gadget đưa value vào HTML/script sink | Prototype pollution không tự là XSS |
| **Server-side injection** | Property bị nhiễm ảnh hưởng shell/SQL/template construction | Cần có sink và đường dataflow thực |
| **SSRF / URL misuse** | Gadget dùng inherited URL/host/proxy option | Phải có server-side request và quyền mạng |
| **Denial of service** | Property thay đổi chế độ xử lý, tạo recursion/cost lớn | Phụ thuộc runtime và resource limits |
| **Data leak** | Output serializer/cache đọc thuộc tính không đúng scope | Cần có đường truy xuất/response thực |
| **Unexpected business behavior** | Flags, formatting, feature options bị ảnh hưởng | Cần kiểm chứng trong ứng dụng |

Không có một payload chung làm được tất cả. Một thư viện có gadget ở phiên bản A có thể không có ở phiên bản B. **Đánh giá thực tế dựa trên sink reachability, runtime, thư viện và quyền process**.

Nếu một báo cáo chỉ ghi “có `__proto__` nên RCE”, cần yêu cầu chứng cứ về **pollution sink, property bị nhiễm, gadget được gọi và tác động**.

## 13. Object spread khác Object.assign ở điểm quan trọng nào?

Xét:

```javascript
const untrusted = JSON.parse('{"__proto__":{"flag":"x"}}');

const viaAssign = Object.assign({}, untrusted);
const viaSpread = { ...untrusted };

console.log(Object.getPrototypeOf(viaAssign).flag); // "x"
console.log(Object.getPrototypeOf(viaSpread) === Object.prototype); // true
console.log(Object.hasOwn(viaSpread, "__proto__")); // true
```

Khi copy own enumerable properties:

- `Object.assign(target, source)` dùng phép **Set** trên target; điều này có thể gọi inherited setter `__proto__`.
- Object spread `{...source}` tạo **own data properties** trên object mới, không thực hiện `Set` theo cùng cách đối với `__proto__` trên target.
- Tuy vậy, `viaSpread` vẫn **mang một own key `__proto__`**. Nếu tiếp tục đưa nó vào một unsafe merge/path setter ở tầng sau, rủi ro có thể quay lại.
- Cả hai cách đều có thể **đọc getter** từ source object nếu source không phải JSON plain data.
- Cả hai không thay **schema validation** hoặc authorization.

Vì thế, nói “object spread an toàn hơn đối với setter `__proto__` ở bước copy này” là chính xác hơn khẳng định “spread làm dữ liệu tùy ý trở nên an toàn vĩnh viễn”.

Tương tự, `structuredClone` hoặc `JSON.stringify` không phải một **security sanitizer tổng quát**: dữ liệu/keys vẫn có thể được tiêu thụ bởi một sink nguy hiểm ở bước kế tiếp.

## 14. for...in và inherited enumeration

`for...in` duyệt enumerable string properties, gồm cả inherited enumerable properties. Mẫu code này không nên dùng để copy dữ liệu từ object chưa được kiểm soát:

```javascript
// KHÔNG AN TOÀN nếu source có inherited enumerable properties.
function copyAll(source, target) {
  for (const key in source) {
    target[key] = source[key];
  }
  return target;
}
```

Hai điểm rủi ro:

1. **Đọc source:** vòng lặp có thể thấy inherited keys, không chỉ keys client gửi.
2. **Ghi target:** nếu key đụng accessor trên target, phép gán có thể gây tác dụng ngoài ý muốn.

Sửa một phần:

```javascript
for (const key of Object.keys(input)) {
  // Vẫn cần schema allowlist và validation value.
  if (!ALLOWED_KEYS.has(key)) continue;
  destination[key] = validateField(key, input[key]);
}
```

**Đừng bỏ qua việc `destination[key] = ...` vẫn là dynamic assignment**. Với allowlist hẹp và target mới có cấu trúc rõ, rủi ro giảm đáng kể; với một “generic merge” cho phép mọi key thì không.

Đối với các cấu hình nhỏ, **gán từng field tường minh** thường dễ review hơn một vòng lặp động.

## 15. JSON.parse và query parsers: lỗi thường xuất hiện ở bước kế tiếp

Một HTTP body có thể là JSON:

```http
POST /api/preferences
Content-Type: application/json

{"theme":"dark","notifications":true}
```

`JSON.parse` không tự thực thi code hoặc sửa `Object.prototype` chỉ vì một key `__proto__` có trong JSON. Rủi ro có thể phát sinh ở bước sau:

```text
HTTP raw body
  -> JSON.parse                  // data-only object
  -> deepMerge(defaults, body)   // nguy cơ
  -> useConfig(...)              // gadget có thể đọc inherited property
```

Nguồn khác là **URL-encoded query/body** dùng bracket/dot notation để biểu diễn nested keys:

```text
preferences[theme]=dark
preferences[notifications]=true
```

Một số parser có thể tạo nested objects. Rủi ro cụ thể phụ thuộc **parser, version, defaults, flags và downstream use**. Không khẳng định mọi query parser đều dễ bị pollution; cần kiểm chứng đường xử lý thật và phiên bản đang dùng.

Nên coi dữ liệu từ `req.body`, `req.query` và mọi parser là **untrusted plain data**. Sau parser vẫn cần schema và field mapping, không chỉ “đã parse đúng JSON là an toàn”.

## 16. Schema allowlist: cách phòng vệ chủ đạo cho API JSON

Một contract rõ ràng:

```json
{
  "theme": "dark",
  "notifications": true,
  "timezone": "Asia/Ho_Chi_Minh"
}
```

Server định nghĩa chính xác:

| Field | Kiểu | Giá trị cho phép | Quyền |
| --- | --- | --- | --- |
| `theme` | String | `light` hoặc `dark` | User sửa own profile |
| `notifications` | Boolean | `true`/`false` | User sửa own profile |
| `timezone` | String | Tập timezone hệ thống hỗ trợ | User sửa own profile |

Không nhận:

- Arbitrary keys ngoài schema.
- Arbitrary nested property paths.
- Object mang metadata kiểu `class` hoặc `constructor` để runtime instantiate.
- Config flags có quyền cao như `isAdmin`/`skipAuth`/`debugMode` từ client.
- Các field hoặc nested objects không dùng đến chỉ để “dễ mở rộng”.

Ví dụ code explicit mapping:

```javascript
function mapPreferences(input) {
  const allowedKeys = new Set([
    "theme", "notifications", "timezone",
  ]);
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Preferences phải là JSON object");
  }

  for (const key of Object.keys(input)) {
    if (!allowedKeys.has(key)) {
      throw new TypeError("Field không được phép");
    }
  }
  if (!Object.hasOwn(input, "theme") ||
      !["light", "dark"].includes(input.theme)) {
    throw new TypeError("Theme ngoài policy");
  }
  if (!Object.hasOwn(input, "notifications") ||
      typeof input.notifications !== "boolean") {
    throw new TypeError("notifications sai kiểu");
  }
  if (!Object.hasOwn(input, "timezone") ||
      typeof input.timezone !== "string" ||
      input.timezone.length > 64) {
    throw new TypeError("timezone sai kiểu/độ dài");
  }

  return {
    theme: input.theme,
    notifications: input.notifications,
    timezone: input.timezone,
  };
}
```

Code này không chứa raw merge hay nested setter; nó lấy chính xác những giá trị được phép. Hãy bổ sung **timezone registry validation**, body size limit, duplicate keys policy và quyền profile ở service layer.

## 17. Dùng Ajv/JSON Schema và hiểu đúng phạm vi

Một schema JSON có thể định nghĩa shape:

```json
{
  "type": "object",
  "required": ["theme", "notifications"],
  "additionalProperties": false,
  "properties": {
    "theme": {
      "type": "string",
      "enum": ["light", "dark"]
    },
    "notifications": {
      "type": "boolean"
    }
  }
}
```

Trong Node.js, có thể dùng một thư viện JSON Schema validator như **Ajv**:

```javascript
import Ajv from "ajv";

const ajv = new Ajv({
  allErrors: false,
  removeAdditional: false,
  useDefaults: false,
  coerceTypes: false,
});

const schema = {
  type: "object",
  required: ["theme", "notifications"],
  additionalProperties: false,
  properties: {
    theme: { type: "string", enum: ["light", "dark"] },
    notifications: { type: "boolean" },
  },
};

const validate = ajv.compile(schema);

function parsePreferencesObject(input) {
  if (!validate(input)) {
    throw new TypeError("Payload sai schema");
  }
  // Không đưa raw input thẳng vào một config object dùng chung.
  return {
    theme: input.theme,
    notifications: input.notifications,
  };
}
```

Các flags minh họa là lựa chọn chính sách: với API cần strict input, đừng âm thầm **coerce** hoặc **remove** fields ngoài schema nếu điều đó che dấu request bị sai. Tính năng và defaults thực tế phụ thuộc **phiên bản thư viện**.

**Lưu ý an toàn:**

1. Schema phải ràng buộc **nested objects/arrays**, không chỉ root.
2. Nếu lấy `schema` từ client, đó là một ngôn ngữ khác cần quyền và review; đừng cho user chỉnh validator policy.
3. Validation không thay byte limit, parser depth, content type hoặc runtime quotas.
4. Validation không chứng minh user có quyền sửa profile đó.
5. Sau validation, code khác vẫn có thể làm unsafe merge nếu tiếp tục chuyển raw payload qua generic utility; dùng **typed DTO/map explicit**.
6. Với custom keywords/validators hoặc object khác JSON data, cần xem có getters, mutating validation hoặc side effects không.

## 18. TypeScript không thay runtime validation

TypeScript cho phép mô tả cấu trúc:

```typescript
type PreferencesInput = {
  theme: "light" | "dark";
  notifications: boolean;
};

function updatePreferences(p: PreferencesInput) {
  // ...
}
```

Nhưng dữ liệu từ HTTP vẫn là **bytes/JSON runtime**. TypeScript types chủ yếu được kiểm tra khi biên dịch và không tự loại `__proto__` hoặc unknown keys khi parser tạo object.

Sai:

```typescript
// KHÔNG AN TOÀN: casting bỏ qua runtime shape.
const prefs = req.body as PreferencesInput;
Object.assign(account.settings, prefs);
```

Tốt hơn:

```typescript
function requirePreferences(input: unknown): PreferencesInput {
  // Runtime schema validation được triển khai riêng.
  const parsed = parsePreferencesObject(input);
  return {
    theme: parsed.theme,
    notifications: parsed.notifications,
  };
}
```

TypeScript giúp developer dùng API đúng **sau khi đã xác minh runtime input**. Nó không thể bảo vệ một process Node.js khỏi một deep-merge library gọi dynamic property setter trên dữ liệu ngoài schema.

## 19. Null-prototype objects và Map cho dynamic key/value data

Nếu nghiệp vụ thực sự cần lưu arbitrary keys — ví dụ dictionary, tag map, cache các field tùy chọn — đừng tự động dùng ordinary object rồi merge mọi key.

**Map**:

```javascript
const metadata = new Map();

function putMetadata(key, value) {
  if (typeof key !== "string" || key.length > 64) {
    throw new TypeError("Metadata key sai kiểu/độ dài");
  }
  if (typeof value !== "string" || value.length > 256) {
    throw new TypeError("Metadata value sai kiểu/độ dài");
  }

  metadata.set(key, value);
}

putMetadata("__proto__", "được xem là key dữ liệu");
console.log(metadata.get("__proto__")); // String, không đổi prototype.
```

`Map` tách **keys** khỏi property lookup theo prototype. Tuy vậy, nó không tự giới hạn số phần tử, không tự kiểm tra quyền và không tự làm dữ liệu an toàn nếu sau đó chuyển lại thành ordinary object rồi deep merge.

**Object không prototype:**

```javascript
const dictionary = Object.create(null);

dictionary["__proto__"] = "metadata";
dictionary["constructor"] = "metadata";

console.log(Object.getPrototypeOf(dictionary)); // null
console.log(Object.hasOwn(dictionary, "__proto__")); // true
```

Vì không có prototype, dictionary không kế thừa legacy `__proto__` setter. Nhưng:

- Không có các methods kế thừa như `toString`, `hasOwnProperty`; code phải sử dụng API đúng.
- Chuyển dictionary trở lại ordinary object có thể mở lại rủi ro tại chặng copy.
- Dù dictionary an toàn về prototype, key `"isAdmin"` vẫn không được phép trở thành cờ phân quyền.
- Vẫn cần size/length quotas, schema/key rules và ownership.

**Chọn `Map` cho tập keys động**, object không prototype cho dictionary có format phù hợp, và **typed DTO** nếu keys thực tế đã biết từ trước.

## 20. Thiết kế path setter an toàn: field ID thay arbitrary path

Một API sửa settings có thể muốn cho client cập nhật riêng một field:

```json
{
  "field": "theme",
  "value": "dark"
}
```

Không cần client gửi `path: "settings.theme"` rồi tách dấu chấm và duyệt graph.

Cách làm an toàn:

```javascript
function applyPreferenceChange(current, field, value) {
  // current là DTO từ domain layer, không phải raw shared config.
  if (field === "theme") {
    if (value !== "light" && value !== "dark") {
      throw new TypeError("Theme không hợp lệ");
    }
    return { ...current, theme: value };
  }

  if (field === "notifications") {
    if (typeof value !== "boolean") {
      throw new TypeError("notifications phải là boolean");
    }
    return { ...current, notifications: value };
  }

  throw new TypeError("Field không được hỗ trợ");
}
```

Ở đây `field` được dùng như **enum** trong control flow, không trở thành một path có khả năng đi tới runtime prototype. Các giá trị output được gán vào keys cố định do code sở hữu.

Nếu có nhu cầu thiết kế patch API lớn, cân nhắc:

- JSON Patch với **allowlisted JSON Pointer paths**, validation schema và authorization cho từng path.
- Explicit patch operations dưới dạng enum/action DTO.
- Không chấp nhận `constructor.prototype` hoặc `__proto__` làm **cấu trúc patch**.
- Chỉ patch những DTO con có owner/tenant/scope rõ.
- Không chạy generic path setter trên object có class methods, prototypes, credentials hoặc config được chia sẻ.
- Test parser decoding của JSON Pointer escapes (`~0`, `~1`), dot/bracket notation và mọi representation trước khi quyết định path hợp lệ.
- Không dùng `remove`/`replace` trên property ngoài scope dù syntax đúng.

**Patch path validation là authorization boundary**, không chỉ kỹ thuật chặn ba chuỗi đặc biệt.

## 21. Đọc config: own-property semantics, default rõ ràng

Mẫu code rủi ro:

```javascript
const enabled = requestOptions.enableExports || defaultConfig.enableExports;
```

Nếu `requestOptions.enableExports` là inherited property bị nhiễm, nhánh có thể chạy ngoài ý định. Còn `||` có lỗi nghiệp vụ khi user truyền giá trị falsy hợp lệ như `false`.

Mẫu phù hợp khi đây thực sự là **tùy chọn bình thường, không phải quyền**:

```javascript
function readExportPreference(input) {
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Options sai kiểu");
  }

  if (!Object.hasOwn(input, "enableExports")) {
    return false; // Default do server xác định.
  }

  if (typeof input.enableExports !== "boolean") {
    throw new TypeError("enableExports phải là boolean");
  }
  return input.enableExports;
}
```

Với quyền thực sự, không đọc `requestOptions.enableExports` như quyết định authorization, kể cả nó là own property. Cần kết hợp:

```javascript
const userPrefersExport = readExportPreference(req.body);
const userMayExport = await authz.can(
  ctx.principal, "records.export", ctx.tenant.id
);

if (userPrefersExport && userMayExport) {
  // Còn phải authorize object/data scope cụ thể.
}
```

**Phân biệt preference và permission** giúp tránh cả prototype pollution lẫn mass assignment.

## 22. Authorization bypass và mass assignment: liên quan nhưng không giống nhau

**Mass assignment** xảy ra khi ứng dụng ánh xạ quá nhiều field từ user vào domain model:

```javascript
// KHÔNG AN TOÀN: user có thể gửi isAdmin nếu model có field đó.
Object.assign(account, req.body);
```

Một request có own field `isAdmin: true` có thể gây authorization bug **mà không cần đổi prototype**. Prototype pollution lại có thể khiến `account.isAdmin` được đọc từ inherited property, hoặc thay object config mà app dùng cho quyền.

Vì vậy:

- **Chặn `__proto__`** không ngăn user gửi own `isAdmin` qua mass assignment.
- **Own-property validation** không chứng minh field có thẩm quyền được phép cập nhật.
- **JSON Schema** phải chỉ cho những fields nghiệp vụ user được quyền sửa, không mirror toàn bộ database entity.
- **Authorization service** phải lấy principal/roles/scopes từ trusted session/identity source.
- **Object authorization** phải được kiểm tra theo record/tenant được cập nhật hoặc đọc.

Một flow chuẩn:

```text
HTTP request
  -> authenticate principal
  -> parse DTO với allowlisted user-editable fields
  -> authorize account/tenant
  -> domain method chỉ sửa các fields được phép
  -> database update có scoped predicate
```

Không có bước nào cấp quyền dựa trên một string `isAdmin` trong raw body hoặc inherited property của object do client có thể ảnh hưởng.

## 23. Prototype pollution và DOM XSS ở frontend

Prototype pollution cũng có thể xảy ra trong JavaScript chạy trên browser, chẳng hạn khi ứng dụng merge query parameters, URL hash hoặc storage JSON vào options rồi chuyển options tới một UI helper.

Mối nguy là một **DOM gadget**: code đọc một property không có own value, sau đó dùng nó làm HTML/script/URL content.

Ví dụ một thiết kế UI sai:

```javascript
// KHÔNG AN TOÀN nếu trustedConfig không được kiểm soát.
function renderBanner(element, trustedConfig) {
  if (trustedConfig.renderAsHtml) {
    element.innerHTML = trustedConfig.message;
  } else {
    element.textContent = trustedConfig.message;
  }
}
```

Nếu `trustedConfig` có thể bị pollution ở những property được đọc và `renderAsHtml` bị bật ngoài ý định, dữ liệu được truyền tới `innerHTML` có thể trở thành **DOM XSS sink**.

Phòng vệ:

1. Không nhận arbitrary options từ URL/query/storage rồi merge vào UI framework config.
2. Dùng `textContent` hoặc các DOM text APIs khi hiển thị text.
3. Chỉ cho phép HTML có chủ đích qua sanitizer phù hợp và trusted rendering path.
4. Dùng static options/typed DTO; không dùng inherited values để chọn rendering mode.
5. Review sink như `innerHTML`, `outerHTML`, `insertAdjacentHTML`, dynamic script/template APIs và URL navigation.
6. CSP/Trusted Types (nếu hỗ trợ) là defense in depth; **không** chữa pollution ở object construction.

**Một prototype pollution chưa chắc gây XSS.** Phải có gadget đi từ polluted property tới DOM sink có khả năng diễn giải HTML/script.

## 24. Ảnh hưởng ở Node.js: cấu hình thư viện và side-effect sinks

Trên backend, một object config có thể điều khiển HTTP client, template engine, path selection hoặc process execution. Nếu một helper đọc các inherited options không được dự kiến, việc thay prototype/config có thể gây:

- Chọn URL/host hoặc proxy option ngoài policy.
- Thay xử lý template/HTML encoding.
- Thay tham số cho command/script execution.
- Kích hoạt debug/export/serialization behavior.
- Thay kích thước batch, timeouts hoặc retry policy.
- Làm sai phạm vi database query.
- Gây DoS do recursion/cost bất thường.

Tuy nhiên **không phải mỗi option bị thay đều gây SSRF/RCE**. Ví dụ, để có SSRF thì service phải thực hiện **server-side request** đến đích mà attacker chi phối, không chỉ có một string URL xuất hiện trong JSON.

Phòng vệ chính:

- API config objects được dựng từ **explicit trusted fields**, không lấy raw req.body.
- HTTP URL destinations dùng origin/host allowlist và SSRF network egress controls.
- OS command sử dụng argv/allowlist, không ghép shell string.
- SQL/NoSQL queries dùng parameterization/typed operators, không ghép raw snippets.
- HTML output dùng contextual encoding/DOM APIs.
- Process secrets và permissions theo least privilege.
- Mọi logic authentication/authorization không dựa vào config nhận từ client.

**Prototype pollution có thể là “điểm khởi phát”; lỗi ở sink tiếp theo vẫn cần được phòng vệ độc lập.**

## 25. Query/NoSQL injection qua object shape: phân biệt cơ chế

Một Node.js backend có thể nhận object filter:

```json
{
  "status": "open",
  "limit": 20
}
```

Nếu không kiểm tra schema và đưa nguyên raw object vào database API, một client có thể thử **operator injection** hoặc thay đổi query shape. Đây là một bề mặt liên quan nhưng khác prototype pollution.

| Tình huống | Điểm lỗi chính |
| --- | --- |
| Request gửi operator object không được phép | NoSQL/query operator injection hoặc query-shape abuse |
| Request gửi own field `role: "admin"` rồi ORM cập nhật | Mass assignment/authorization flaw |
| Dynamic merge đi qua `__proto__`/`constructor.prototype` | Prototype pollution |
| Object bị nhiễm làm inherited `filter`/`limit` được đọc | Prototype-polluted config gadget |
| SQL builder nối string từ object field | SQL injection ở sink query |

Không nên “vá” tất cả bằng regex chặn một vài ký tự đặc biệt. Dùng DTO cho filter:

```javascript
function parseOrderFilter(input) {
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) throw new TypeError("Sai kiểu");

  for (const key of Object.keys(input)) {
    if (!["status", "limit"].includes(key)) {
      throw new TypeError("Field không hỗ trợ");
    }
  }

  const status = input.status;
  const limit = input.limit;

  if (!["open", "closed"].includes(status)) {
    throw new TypeError("status ngoài enum");
  }
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new TypeError("limit ngoài range");
  }

  return { status, limit };
}
```

Sau đó query database theo typed criteria và **tenant-scoped predicate** do server thiết lập, không cho input quyết định operator hoặc authorization scope.

## 26. Browser, Node, bundler và third-party dependencies

Prototype pollution có thể xuất hiện ở:

- Browser app: state stores, router query parsing, localization/config merging.
- Server app: Express/Koa/Fastify hoặc custom middleware.
- Package ecosystem: deep merge, path setter, defaults, query parsers, template adapters.
- Build tools: config loaders, plugin registries, developer scripts.
- Worker/queue services: event payload hydration, caches và dashboard configuration.
- Electron hoặc hybrid app: shared JS objects ở renderer/backend boundaries.

**Không tuyên bố rằng mọi framework hoặc mọi phiên bản thư viện kể trên đều có lỗ hổng.** Rủi ro phụ thuộc code path, dependency version, options và việc dữ liệu không tin cậy có tới pollution sink thực tế hay không.

Một số lỗi đã được vá ở các bản thư viện mới; do đó cần **pin versions, dependency scanning, patching và regression tests**. Nhưng thay dependency không loại rủi ro nếu trong code ứng dụng vẫn tồn tại một hàm `unsafeSetPath` tự viết.

Khi review một dependency, chú ý:

1. Nó có nhận untrusted object hoặc nested path không?
2. Nó có dùng dynamic assignment/accessors hoặc inherited lookups không?
3. Nó có xử lý `__proto__`, `constructor`, `prototype` an toàn ở mọi depth không?
4. Nó có tạo null-prototype dictionary/Map hay copy data properties không?
5. Tests regression cho prototype pollution có được duy trì không?
6. Có chuyển object output cho một gadget downstream nhạy cảm không?

## 27. Node.js `--disable-proto` là defense in depth, không phải giải pháp chính

Node.js có runtime option `--disable-proto` (ở các phiên bản hỗ trợ), với hành vi như:

```text
node --disable-proto=delete app.js
node --disable-proto=throw app.js
```

Mục tiêu là hạn chế **legacy `Object.prototype.__proto__` accessor** theo chế độ được chọn.

Cần hiểu:

- Đây là lựa chọn **runtime/deployment-specific**, không có cùng ý nghĩa trên mọi JavaScript engine/browser.
- Nó có thể làm hỏng code cũ đang dựa vào `__proto__`.
- Nó không tự chặn mọi đường pollution, đặc biệt các đường dùng **`constructor.prototype`**, custom prototype methods hoặc unsafe merge semantics khác.
- Nó không chống mass assignment, SQL injection, XSS hay authorization bug.
- Nó không thay schema/DTO, explicit field mapping và tests.
- Cần kiểm tra CLI option, deployment config và test trên **Node version đang dùng**.

Không chọn một runtime flag rồi coi mọi object có thể nhận keys từ client đều an toàn. **Fix sink và nguồn dữ liệu** vẫn là chiến lược chính.

## 28. Object.freeze, Object.seal và immutable state có giúp gì?

Một số ứng dụng cân nhắc:

```javascript
const settings = Object.freeze({
  theme: "light",
  notifications: true,
});
```

`Object.freeze` ngăn sửa một object cụ thể ở mức own properties/prototype theo semantics tương ứng, nhưng nó **không deep-freeze toàn bộ nested graph**:

```javascript
const outer = Object.freeze({
  nested: { enabled: false },
});
outer.nested.enabled = true; // Nested object chưa được freeze.
```

Các giới hạn:

- Freeze một config object không tự chặn pollution ở **object khác** hoặc prototype khác.
- Freeze `Object.prototype` toàn process có thể phá code/dependencies và không thay mọi đường đi.
- `seal` và `preventExtensions` cũng chỉ áp cho object cụ thể.
- Một immutable DTO vẫn phải có input schema và quyền.
- Một getter hoặc method trong object graph vẫn có thể gây side effect khi đọc nếu design cho phép.

Với API input, **immutable domain value sau validation** là tốt; tuy nhiên đây là *kết quả* của việc dựng object an toàn, không thay thế việc không nhận arbitrary structural keys.

## 29. Input canonicalization và nested-key notations

Một input có thể đi qua nhiều parser:

```text
HTTP query / body
  -> URL decode
  -> parser tạo nested object từ bracket/dot notation
  -> service validation
  -> generic deep merge/path setter
```

Những sai sót có thể xuất hiện khi:

- Validation kiểm tra **raw bytes** nhưng parser ở bước sau decode thành key khác.
- Key bị split theo dấu chấm hoặc bracket sau khi đã được cho phép.
- Ký tự path escape như JSON Pointer `~0`/`~1` được decode ở một tầng khác.
- Unicode normalization hoặc case conversion làm thay identity của key ngoài hợp đồng.
- Một nested object được tạo từ query parameters mà developer không dự tính.
- String `__proto__` được kiểm tra ở một cấp nhưng xuất hiện ở nested path.
- Data import từ YAML hoặc CSV được dùng để tạo object keys động.

**Không decode đến khi hết encoding markers**. Định nghĩa một canonical representation duy nhất ở biên API, validate **cấu trúc đã được parser tạo**, rồi chỉ map những fields có nghĩa trong contract.

Đối với config patch đa tầng, nên dùng **array of typed operations** với enum field paths hơn là cho client gửi raw arbitrary paths.

## 30. Second-order prototype pollution: dữ liệu lưu từ trước

Một input có thể được lưu vào database bằng SQL parameterization hoàn toàn đúng:

```text
Ngày 1:
  Client gửi một JSON preferences blob.
  Backend lưu nguyên blob bằng prepared SQL.
  => Không có SQL injection tại INSERT.

Ngày 2:
  Background job đọc blob và deepMerge nó vào shared defaults.
  => Có thể xảy ra prototype pollution ở bước merge.
```

Đây là đường **second-order**: data được lưu an toàn về mặt SQL, nhưng sau đó bị diễn giải thành **cấu trúc object** ở một sink khác.

Nguồn thường gặp:

- Tenant configuration/feature flags trong database.
- Session/cookie state được khôi phục.
- Cache payload hoặc Redis entries.
- Job messages trong queue.
- Webhook/third-party integration data.
- Import JSON/YAML/CSV.
- Dashboard saved searches.
- LLM/automation output được đưa vào config processor.
- Plugin manifest hoặc template metadata.

Không có lý do coi input là trusted chỉ vì nó đã qua database hoặc queue. Truy vết **ai có quyền ghi**, **ai dùng ở bước sau** và **tại đó có generic assignment/merge không**.

## 31. Logging, monitoring và điều tra pollution

Prototype pollution có thể khó phát hiện nếu tác động xuất hiện **ở request sau** hoặc ở một code path dùng config chung. Vì vậy nên ghi lại các tín hiệu ở **đúng ranh giới**, thay vì chỉ đợi khi một hành vi nguy hiểm xảy ra.

Các events hữu ích:

- API nhận JSON có unknown structural keys.
- Schema validation từ chối `__proto__`, `constructor` hoặc nested properties ngoài policy.
- Generic path setter (nếu còn) từ chối một path nằm ngoài allowlist.
- Mutation bất thường của shared config object hoặc class prototype trong test.
- Thay đổi unexpected runtime flags/feature options.
- Lỗi ủy quyền xuất hiện đồng thời với cấu hình không hợp lệ.
- Tăng đột biến lỗi parser, deep merge, template renderer hoặc HTTP client.
- Dependency upgrade kéo theo thay đổi ở utility merge/parsing.
- Tỷ lệ payload sai schema/too-deep/oversized tăng.

Ví dụ **audit event** không cần ghi raw payload:

```json
{
  "event": "api.preferences.reject",
  "reason": "unknown_field",
  "tenantId": "tenant-a",
  "schemaId": "preferences-v1",
  "requestId": "req-205",
  "outcome": "blocked"
}
```

`tenantId`, `schemaId` và `outcome` phải được server xác minh/tạo, không lấy nguyên từ request rồi coi là metadata đáng tin.

**Không log raw JSON hoặc toàn bộ object prototype chain** trên production chỉ để điều tra: chúng có thể mang token, PII, dữ liệu tenant, cyclic references hoặc getter với side effects. Structured logging, redaction và retention policy vẫn áp dụng.

Nếu cần ghi key bị từ chối, dùng một cách **serialize/escape** không để control characters tạo log lines mới; giới hạn độ dài và tránh đưa dữ liệu cá nhân vào logs.

## 32. Ma trận kiểm thử prototype pollution

Test nên chạy trong process/môi trường được cấp phép và kiểm chứng **không có mutation không mong muốn**. Khi kiểm thử một path có nguy cơ thay `Object.prototype`, ưu tiên **test worker process cô lập** thay vì chạy trực tiếp trên process test dùng chung.

| Ca thử | Input/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Valid preferences | `{"theme":"dark","notifications":true}` | DTO đúng |
| Wrong type | `theme: 123` | Schema reject |
| Unknown own key | `{"extra":1}` | Reject |
| JSON own `__proto__` | Raw JSON có key này | Parser có thể tạo data key; API schema reject |
| Shallow merge `__proto__` | Raw object vào merge legacy | Test xác định sink; không cho xuất hiện ở production |
| Nested `__proto__` | Key ở cấp con | Reject tại cấp con |
| `constructor.prototype` path | Dynamic path do client gửi | Reject trước traversal |
| `prototype` segment | Arbitrary path | Reject theo policy |
| Dot notation | `settings.theme` vs raw path | Chỉ allowlisted paths |
| Bracket notation | `settings[theme]` | Parser/contract thống nhất |
| Encoded key | Key được URL-decode | Validate biểu diễn sau parse |
| JSON Pointer escape | `~0`/`~1` | Không bypass path policy |
| Inherited property | Object test có prototype riêng | Security logic không tin inherited flag |
| Shadowed `hasOwnProperty` | Input có key tên method | Dùng `Object.hasOwn` |
| Null-prototype input | `Object.create(null)` | Validator hoạt động không phụ thuộc methods |
| `for...in` inherited key | Source kế thừa enumerable key | Không copy untrusted inherited entries |
| `Object.assign` target | JSON có own `__proto__` | Không dùng raw assign vào sensitive config |
| Object spread | Copy vào object mới | Không gọi `__proto__` setter ở copy step; vẫn validate |
| Mass assignment | Client gửi own `isAdmin` | Không cập nhật quyền |
| Auth bypass attempt | Inherited `isAdmin` true | Authorization dùng trusted principal |
| Tenant crossing | User A chỉnh settings B | Authorize object/tenant |
| Nested array/object | Type không đúng schema | Reject |
| Deep nesting | JSON vượt parser depth/work budget | Reject sớm |
| Duplicate keys | JSON key lặp | Áp canonical/duplicate policy rõ |
| Unexpected getter | Non-JSON object có accessor | Không dùng arbitrary object trong privileged merge |
| Config default | Missing own field | Dùng explicit default, không inherited default |
| HTML sink | Data giống markup | Text API/contextual encoding |
| NoSQL filter | Data giống query operator | Typed query builder/allowlist |
| Command/URL sink | Inherited option ảnh hưởng sink | Không đi vào raw shell/unsafe URL |
| Database second-order | Blob lưu trước rồi đọc lại | Validate trước consumption |
| Queue/webhook source | Producer ngoài trust boundary | DTO schema và authorization |
| Dependency version | Merge/parser library mới | Regression suite PASS |
| Runtime flag | Node `--disable-proto` bật/tắt trong test | Không phụ thuộc flag để an toàn |
| Many requests | Cross-request config objects | Không có state leakage |
| Cache | Tenant A/B dùng same key names | Không share sensitive config |
| Logging | Payload có CRLF/PII giả | Structured event, không lộ raw content |
| Parser failure | Invalid JSON/schema | Không fallback sang unsafe merge |
| Result serialization | Object có own unusual keys | Serialize theo contract, không mất quyền |

**Một test chỉ assert HTTP 400 chưa đủ** nếu code đã mutate config/shared prototype **trước khi trả lỗi**. Cần assert **không có side effects** và không có thay đổi ở các objects quan trọng.

## 33. Unit test Node.js: kiểm chứng data-only parser và prototype không đổi

Với hàm `parsePreferences` ở mục 8 (nhận **raw JSON string**), có thể viết tests dùng `node:test`:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

// Giả định import hàm parsePreferences từ module đã triển khai.

test("valid input maps to explicit DTO", () => {
  const dto = parsePreferences(
    '{"theme":"dark","notifications":true}'
  );

  assert.deepEqual(dto, {
    theme: "dark",
    notifications: true,
  });
});

test("reject own __proto__ key in JSON", () => {
  const before = Object.getPrototypeOf({});
  const payload =
    '{"theme":"dark","notifications":true,' +
    '"__proto__":{"featureFlag":true}}';

  assert.throws(() => parsePreferences(payload), TypeError);

  assert.equal(Object.getPrototypeOf({}), before);
  assert.equal(({}).featureFlag, undefined);
});

test("reject constructor/prototype paths as unknown fields", () => {
  const payload =
    '{"theme":"dark","notifications":true,' +
    '"constructor":{"prototype":{"featureFlag":true}}}';

  assert.throws(() => parsePreferences(payload), TypeError);
});

test("reject privileged business field", () => {
  const payload =
    '{"theme":"dark","notifications":true,"isAdmin":true}';

  assert.throws(() => parsePreferences(payload), TypeError);
});

test("reject invalid field types", () => {
  assert.throws(() => parsePreferences(
    '{"theme":"dark","notifications":"yes"}'
  ), TypeError);
});
```

Những tests này không tự thực thi một gadget khai thác, mà kiểm tra **tập keys và prototype invariants**. Trong thực tế, baseline `Object.getPrototypeOf({})` chỉ kiểm tra chain, không chứng minh không có **property được thêm vào Object.prototype** ở nơi khác; cần thêm assertions hoặc isolated worker nếu test một merge utility thực sự.

### Test inherited property bằng prototype cô lập

```javascript
test("do not use inherited fields as input fields", () => {
  const inherited = { notifications: true };
  const input = Object.create(inherited);
  input.theme = "dark";
  input.timezone = "Asia/Ho_Chi_Minh";

  assert.equal(Object.hasOwn(input, "notifications"), false);

  // Một validator yêu cầu cả hai own fields phải reject.
  // Tránh chạy code có hiệu ứng ngoài process/shared prototype.
  assert.throws(() => mapPreferences(input), TypeError);
});
```

**Cẩn trọng:** Fixture đã có `theme` và `timezone` hợp lệ dưới dạng own properties, nhưng `notifications` chỉ nằm trên prototype. Test này chứng minh validator phải yêu cầu **own field** cho input; không dùng một inherited value như dữ liệu mà client đã cung cấp. Với mã production, còn nên assert mã lỗi cụ thể để tránh PASS giả do một nhánh lỗi khác.

Không sửa `Object.prototype` trong global test process. Dùng fake prototype cục bộ, separate worker hoặc ephemeral process để quan sát một sink còn rủi ro.

## 34. Integration test: Express API và dataflow rõ ràng

Ví dụ về cách phân lớp ở backend:

```text
PATCH /profiles/:id/preferences
  -> JSON body limit
  -> authentication principal
  -> schema validation / explicit mapping
  -> authorization profile/tenant
  -> domain update chỉ những fields được phép
  -> parameterized DB update / scoped repository
  -> response serialization
```

Một skeleton Express:

```javascript
import express from "express";

const app = express();
app.use(express.json({ limit: "4kb", strict: true }));

app.patch("/profiles/:id/preferences", async (req, res, next) => {
  try {
    const principal = requireAuthenticatedPrincipal(req);

    let input;
    try {
      input = parsePreferencesObject(req.body);
    } catch {
      return res.status(400).json({ error: "Invalid preferences" });
    }

    const profile = await getAuthorizedProfileForUpdate(
      principal, req.params.id
    );
    if (!profile) return res.sendStatus(404);

    // Repository tự enforce tenant/profile scope; không mass assign.
    const saved = await updatePreferencesScoped(principal, profile.id, {
      theme: input.theme,
      notifications: input.notifications,
    });

    return res.json({
      theme: saved.theme,
      notifications: saved.notifications,
    });
  } catch (error) {
    next(error);
  }
});
```

`requireAuthenticatedPrincipal`, `getAuthorizedProfileForUpdate` và `updatePreferencesScoped` là **domain/security APIs cần triển khai**, không phải built-ins của Express. Ví dụ này giả định `parsePreferencesObject` từ mục 17 đã có schema validation.

Điểm đáng chú ý:

1. `express.json` hỗ trợ limit body; reverse proxy cũng cần ingress limits.
2. Parsed body vẫn là **untrusted data**.
3. Validator từ chối unknown keys và tạo DTO có cấu trúc.
4. Profile thuộc principal được xác minh trước update.
5. Repository update đúng hai field, **không** gọi `Object.assign(profile, req.body)`.
6. Response không trả raw profile object hoặc các inherited properties.
7. Errors không dẫn tới fallback merge raw input.

**Các trường hợp integration test:** client gửi `__proto__`, `constructor.prototype`, `isAdmin`, nested/oversized payload, user tenant A sửa profile B, simultaneous requests và API version updates. Kiểm tra database không cập nhật field ngoài policy và trạng thái tenant khác không thay đổi.

## 35. Case study: settings API của một SaaS nhiều tenant

Một sản phẩm SaaS có endpoint:

```http
PATCH /api/workspaces/ws-100/settings
Content-Type: application/json

{"theme":"dark","notifications":{"email":false}}
```

Để hỗ trợ tùy biến, nhóm phát triển dùng:

```javascript
// KHÔNG AN TOÀN: generic merge với dữ liệu do client kiểm soát.
app.patch("/api/workspaces/:id/settings", async (req, res) => {
  const workspace = await db.getWorkspace(req.params.id);
  deepMerge(workspace.settings, req.body);

  await db.saveWorkspace(workspace);
  res.json(workspace.settings);
});
```

Trong production, `deepMerge` là utility cũ; `workspace.settings` đôi khi là object cache dùng giữa nhiều requests. Một số resolver đọc `settings.enableExports`, `settings.renderHtml` hoặc `settings.auditMode` và có những default không được set trực tiếp.

### 35.1. Những lỗi và trust boundaries

1. **Unknown keys:** server không giới hạn fields từ client.
2. **Prototype pollution:** utility có thể duyệt/gán nested paths ảnh hưởng prototype.
3. **Mass assignment:** ngay cả own key bình thường như `enableExports` cũng không được phép tự do ghi.
4. **Authorization:** lookup workspace bằng ID không chứng minh caller có quyền sửa.
5. **Shared cache:** nếu config object được share, một request có thể ảnh hưởng request sau.
6. **Sensitive gadgets:** code đọc inherited flags để chọn HTML rendering, export hoặc audit behavior.
7. **Downstream injection:** nếu option làm dữ liệu đi vào `innerHTML`, shell hoặc URL sink, cần kiểm soát riêng.
8. **Second-order:** một JSON blob lưu DB an toàn về SQL nhưng bị unsafe-merge khi worker đọc lại.
9. **Resource exhaustion:** deep nested payload hoặc nhiều entries gây CPU/RAM lớn.
10. **No rollback boundary:** object có thể bị mutate **trước** khi authorization hoặc validation thất bại.
11. **Log/audit:** raw input nếu được log có thể chứa PII hoặc control characters.
12. **Library risk:** phiên bản deepMerge phụ thuộc dependency tree và các paths thực dùng.

### 35.2. Contract mới

Thay vì arbitrary settings object, dùng DTO có schema:

```json
{
  "theme": "dark",
  "notifications": {
    "email": false
  }
}
```

Schema áp tại từng cấp:

```text
workspace.settings.patch:
  root: object, no additional properties
  theme: enum(light, dark)
  notifications: object, no additional properties
  notifications.email: boolean
```

Với authorization:

```text
authenticated principal
  -> can edit workspace ws-100?
  -> derive tenant from trusted identity/workspace record
  -> validate typed patch
  -> load settings from trusted storage
  -> explicit immutable update
  -> save only permitted columns / fields
```

### 35.3. Refactor code

```javascript
function applyWorkspaceSettings(existing, patch) {
  // Giả định patch đã được runtime schema validator xác minh.
  const next = {
    theme: existing.theme,
    notifications: {
      email: existing.notifications.email,
    },
  };

  if (Object.hasOwn(patch, "theme")) {
    next.theme = patch.theme;
  }

  if (Object.hasOwn(patch, "notifications") &&
      Object.hasOwn(patch.notifications, "email")) {
    next.notifications.email = patch.notifications.email;
  }

  return next;
}
```

Hàm này **không truy cập những keys bất kỳ** để gán vào object graph. Những fields được tạo ra chỉ nằm trong contract. Đối với patch semantics, schema phải xác định rõ **omitted, null và empty object** có nghĩa gì.

Nếu existing data có thể đã bị pollution hoặc đến từ nguồn khác không tin cậy, cần validate/normalize `existing` thành DTO trước khi xây `next`. Không chỉ tin rằng một blob cũ trong DB chắc chắn sạch.

### 35.4. Tests quyết định

- `__proto__` và nested structural keys bị từ chối.
- `constructor.prototype` không được chấp nhận làm path.
- Workspace khác tenant không bị sửa.
- `enableExports` hoặc `renderHtml` từ request không thể thay config có quyền cao.
- Saved DTO chỉ có fields được allowlist, không giữ own unknown keys.
- Shared/default config object không bị mutate.
- Không có inherited field ảnh hưởng permission, HTML/URL/command behavior.
- Invalid input không làm DB update hoặc enqueue job.
- Deep nested/large JSON bị chặn bởi byte/depth quotas.
- Migrations từ blob legacy có schema check và không dùng unsafe fallback.
- Sau dependency upgrade, regression tests vẫn PASS.
- Concurrent requests từ tenant A/B không chia sẻ state hoặc pollution effects.

## 36. Quy trình rà soát và sửa một prototype pollution sink

Nếu phát hiện source chưa tin cậy chảy vào merge/path setter:

**Bước 1 — Xác định source:** HTTP body/query, JSON file, DB, queue, cache, plugin hay client-side storage? Ai có quyền sửa?

**Bước 2 — Xác định sink:** `Object.assign`, dynamic setter, deep merge, config hydrator, parser với nested paths hoặc code khác. Kiểm tra implementation, không chỉ tên function.

**Bước 3 — Xác minh phạm vi:** chỉ đổi prototype của local object, hay có khả năng tác động shared prototype/config? Object có dùng chung giữa requests/tenants không?

**Bước 4 — Xác định gadget:** property nào được đọc bằng prototype lookup? Nó có ảnh hưởng auth, URL, HTML, command, DB, cache, serialization hoặc business decision không?

**Bước 5 — Chặn nguồn:** schema/allowlist ở biên API, hạn chế arbitrary keys/paths và byte/depth budget.

**Bước 6 — Sửa sink:** thay generic merge bằng explicit DTO mapping; với map keys động, dùng `Map`/null-prototype dictionary; kiểm tra own properties.

**Bước 7 — Sửa quyền:** không dùng request config làm authority; kiểm tra principal, tenant, object và field access.

**Bước 8 — Giảm hậu quả:** contextual output encoding, SQL binding, safe command APIs, URL allowlists, least privilege, runtime hardening.

**Bước 9 — Regression:** test isolated objects và integration paths, gồm variants nested/encoded/cross-tenant; verify không có side effects trước reject.

**Bước 10 — Deploy:** cập nhật dependencies, theo dõi invalid-schema events, thay đổi caches và rollout theo quy trình có rollback an toàn.

Trong kiểm thử/incident response, **không sửa trực tiếp `Object.prototype` trong process production** để “chứng minh” lỗi. Nếu cần xác minh một gadget cụ thể, dùng staging/worker cô lập với fixture vô hại và quyền kiểm thử được cấp.

## 37. Checklist code review cho Prototype pollution

Khi review API JSON hoặc một utility xây object:

1. Input nào có thể điều khiển **property keys** hoặc **nested path segments**?
2. Dữ liệu có đi từ HTTP/query/DB/queue/tenant config vào `merge`, `set`, `assign` hoặc object hydrator không?
3. Có phân biệt `JSON.parse` tạo data key và bước assignment gây prototype mutation không?
4. Có đánh giá **target object** là local hay shared/global không?
5. Có đường qua `__proto__` hoặc `constructor.prototype` không?
6. Các nested keys có được validate ở **mọi cấp** không?
7. Có tránh `for...in` trên untrusted objects hoặc kiểm tra own properties không?
8. Có dùng `Object.hasOwn` thay phụ thuộc `obj.hasOwnProperty` không?
9. Có cho client gửi arbitrary `isAdmin`, `role` hoặc sensitive options không?
10. Có gán DTO bằng **explicit keys** thay `Object.assign(model, req.body)` không?
11. Với dynamic dictionary, có dùng `Map`/null-prototype object và resource quotas không?
12. Object spread có được hiểu đúng là chỉ giảm rủi ro setter tại bước copy, không phải sanitizer không?
13. Có đường dùng own `__proto__` key từ spread/JSON object ở bước merge sau không?
14. Có parser hỗ trợ bracket/dot notation, Unicode/URL decoding, JSON Pointer escapes không?
15. Input size/depth/array length và duplicate-key policy có rõ không?
16. TypeScript input có đi qua runtime validator/schema không?
17. Schema có `additionalProperties: false` ở các nested objects phù hợp không?
18. Có bảo vệ custom validators/getters/accessors trong nguồn non-JSON không?
19. Có đoạn code đọc inherited flags/defaults để quyết định authorization không?
20. Quyền tenant/object/field có lấy từ authenticated context không?
21. Có shared config/caches hoặc mutable objects qua nhiều requests không?
22. Dependencies `merge`/`set`/query parsers có pin version và regression tests không?
23. Runtime hardening `--disable-proto` có được xem là lớp phụ, không thay fix code không?
24. Có test local vs `Object.prototype` mutation để tránh kết luận sai phạm vi không?
25. Downstream HTML, URL, SQL/NoSQL, shell và logging có phòng vệ theo sink không?
26. Có phát hiện sự cố second-order từ database/import/queue/cookie không?
27. Có kiểm tra không có mutation/side effect **trước khi API trả error** không?
28. Có limit process/tenant concurrency và không để invalid inputs gây DoS không?
29. Incident response có quy trình cô lập/test thay vì sửa shared prototype trong production không?
30. Người phụ trách schema và merge utility có chịu trách nhiệm khi API mở rộng field không?

## 38. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
| --- | --- |
| “Có `__proto__` trong JSON là chắc chắn pollution” | `JSON.parse` tạo own data key; sink tiếp theo mới quyết định |
| “Object.assign luôn sửa Object.prototype toàn cục” | Thường có thể đổi prototype của **target cụ thể** qua setter; global pollution là cơ chế khác |
| “Chặn `__proto__` là đủ” | `constructor.prototype` và generic path traversal vẫn cần kiểm soát |
| “Object spread là sanitizer tuyệt đối” | Copy step khác `Object.assign` nhưng key vẫn tồn tại và có thể bị sink sau dùng |
| “Object.hasOwn chứng minh user có quyền” | Own property không đồng nghĩa permission |
| “TypeScript type tự validate JSON” | Types không thay runtime parsing/schema |
| “Đã dùng Ajv thì không cần authz” | Schema validity khác object/tenant authorization |
| “`Object.freeze` một object bảo vệ cả process” | Freeze nông, scope chỉ object đó |
| “Bật `--disable-proto` chặn mọi prototype pollution” | Không xử lý mọi đường/engine, nhất là `constructor.prototype` |
| “`for...in` chỉ duyệt fields từ JSON” | Có thể duyệt enumerable inherited properties |
| “Lỗi chỉ xảy ra khi có RCE” | Auth/config/DoS/XSS/data leak cũng có thể nghiêm trọng |
| “Một gadget cụ thể chắc chắn có trong mọi version” | Phụ thuộc code, dependency versions và reachability |
| “Parser đã chuẩn hóa input nên trusted” | Parser không cấp quyền hoặc giới hạn dataflow tiếp theo |
| “Prepared SQL bảo vệ toàn bộ pipeline” | JSON blob vẫn có thể gây second-order pollution khi merge |
| “Chặn tất cả từ khóa constructor trong mọi text” | Cần kiểm soát **structural keys**, không cấm từ ngữ ở dữ liệu bình thường |
| “Validation sau merge vẫn chặn được side effects” | Prototype/config có thể đã bị mutate trước khi reject |
| “Test HTTP 400 nghĩa là không có tác hại” | Cần quan sát shared state, DB, cache và side effects |

## 39. Tổng kết

**Prototype pollution** phát sinh khi dữ liệu không tin cậy được dùng để **điều khiển property/prototype semantics** của JavaScript, thường qua unsafe merge, assignment hoặc nested path setter. Cần phân biệt **một own key `"__proto__"` từ JSON**, **việc thay prototype của một object cụ thể**, và **việc ảnh hưởng `Object.prototype` dùng chung** — không đánh đồng chúng.

Phòng vệ hiệu quả nhất là **không cho API client cung cấp arbitrary structural keys/paths** khi business chỉ cần một tập fields xác định. Dùng **schema allowlist, DTO có kiểu, explicit field assignment, `Object.hasOwn`, `Map` hoặc null-prototype dictionary** khi phù hợp. Runtime flags, object spread, frozen objects và dependency updates là những lớp có ích trong phạm vi riêng, **không thay thế** source/sink separation.

Nếu có prototype pollution, phải xem **gadget nào đọc giá trị kế thừa** và quyền của gadget đó: authorization, HTML/DOM, SQL/NoSQL, URL/SSRF, shell/OS command, template, logs hay cache. Mỗi downstream sink vẫn phải được bảo vệ bằng **authorization, parameterization, contextual encoding và least privilege**.

Một API an toàn giữ ranh giới rõ: **untrusted JSON → data-only parser → schema/own fields → typed DTO → authorization → domain operation**, chứ không cho raw JSON biến thành **prototype path hoặc shared config** rồi tác động hành vi của hệ thống.





