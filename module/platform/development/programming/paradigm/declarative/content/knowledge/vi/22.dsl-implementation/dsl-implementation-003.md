# Phân giải tên, tham chiếu và phạm vi biến

Một DSL thường cho phép người viết đặt tên cho nguồn dữ liệu, trường, biến, hàm, rule, kiểu, resource hoặc module rồi tham chiếu lại chúng ở nơi khác. Ví dụ, một query có thể gọi `orders`, truy cập `customerId`, dùng biến `minTotal` và gọi hàm `isPaid`. Trước khi executor có thể kiểm tra kiểu hay lập kế hoạch, hệ thống phải xác định mỗi tên đang chỉ đến khai báo nào.

Quá trình đó gọi là **phân giải tên** (*name resolution*). Nó liên kết một lần xuất hiện của identifier với một symbol cụ thể trong một phạm vi (*scope*) và namespace phù hợp. Quy tắc phân giải quyết định tên nào nhìn thấy được, tên nào che khuất tên khác, import được tìm theo thứ tự nào, tham chiếu chưa khai báo bị xử lý ra sao và khi có nhiều ứng viên thì lỗi được báo thế nào.

Trong DSL khai báo, phân giải tên là nền tảng của semantics. Cùng một chuỗi `status` có thể là cột của bảng, biến cục bộ, thuộc tính resource hoặc tên enum. Nếu không có quy tắc rõ, cùng một đặc tả có thể được hiểu khác nhau giữa parser, validator và executor. Một triển khai tốt xây dựng symbol table và scope graph rõ ràng, phân giải trước khi thực thi, rồi giữ liên kết symbol xuyên suốt type checking, optimization và diagnostics.

## 1. Identifier, declaration, reference và symbol

Bốn khái niệm cần phân biệt:

- **Identifier:** chuỗi ký tự dùng làm tên, ví dụ `minTotal`.
- **Declaration:** nơi định nghĩa tên và ý nghĩa của nó, ví dụ `let minTotal: Money = ...`.
- **Reference:** nơi sử dụng tên đã được khai báo, ví dụ `total >= minTotal`.
- **Symbol:** đối tượng nội bộ đại diện cho thực thể được khai báo, mang thông tin như kind, type, visibility, scope và source location.

Ví dụ DSL:

```text
let minimum = 100_000

query orders {
  where total >= minimum
}
```

`minimum` ở dòng đầu là declaration; `minimum` trong predicate là reference. Parser có thể tạo hai node AST chứa cùng spelling, nhưng resolver phải liên kết reference thứ hai với symbol được tạo từ declaration thứ nhất.

### 1.1. Tên không phải lúc nào cũng là biến

Trong DSL, identifier có thể thuộc nhiều loại:

| Kind | Ví dụ | Ý nghĩa |
|---|---|---|
| Variable | `minimum` | Giá trị trong một scope |
| Parameter | `customerId` | Giá trị được truyền khi chạy |
| Field/column | `orders.total` | Trường của record hoặc nguồn dữ liệu |
| Function | `isPaid(order)` | Hàm hoặc operator có chữ ký |
| Type | `Money` | Kiểu dữ liệu |
| Rule | `eligibleCustomer` | Đặc tả rule được tham chiếu |
| Resource | `deployment.api` | Đối tượng hoặc resource được quản lý |
| Module/namespace | `billing` | Không gian tên chứa khai báo khác |

Resolver cần biết ngữ cảnh cú pháp và namespace đang tìm kiếm. Không nên coi mọi identifier đều là biến có thể đọc giá trị.

## 2. Vì sao phải có name resolution riêng?

Parser chỉ có thể xác định cấu trúc cú pháp. Khi parser gặp:

```text
where total >= minimum
```

nó có thể tạo node `Compare(GreaterOrEqual, Name("total"), Name("minimum"))`. Parser chưa nhất thiết biết `total` là cột nào, `minimum` là biến hay parameter, hoặc hai tên có tồn tại trong schema hay không.

Name resolution trả lời:

- `total` có được khai báo trong row type của `orders` không?
- `minimum` có nằm trong scope hiện tại hoặc scope cha không?
- Nếu có cả field và variable cùng tên, cú pháp này ưu tiên namespace nào?
- Symbol có được export/import và có visibility phù hợp không?
- Có nhiều declaration cùng tên gây ambiguity không?

Sau khi resolver liên kết tên, type checker mới có thể kiểm tra phép so sánh có hợp lệ. Việc phân giải thành công không có nghĩa kiểu tương thích hoặc caller có quyền truy cập dữ liệu.

## 3. Pipeline từ parse đến bound reference

Một pipeline thường tách các bước:

```mermaid
flowchart TD
    A[Source text] --> B[Lexer and parser]
    B --> C[AST with unresolved names]
    C --> D[Collect declarations]
    D --> E[Build scope and symbol tables]
    E --> F[Resolve references]
    F --> G[Type and semantic checking]
    G --> H[Validated specification]
    H --> I[Plan and execute]
```

Ở một số compiler, declaration collection và reference resolution được thực hiện trong nhiều pass. Cách này hỗ trợ forward reference và mutual recursion. Với DSL nhỏ, resolver có thể chạy khi duyệt AST một lần nếu ngôn ngữ không cho phép tham chiếu về phía trước.

### 3.1. AST trước và sau resolution

Trước resolution:

```text
NameReference("minimum")
```

Sau resolution:

```text
BoundReference(
  symbolId = "symbol-42",
  name = "minimum",
  type = Decimal
)
```

Executor không cần tìm lại tên từ đầu. Nó có thể dùng symbol ID hoặc slot/index đã được gán trong scope layout. Điều này tránh việc semantics thay đổi vì môi trường tên bị thay đổi sau validation.

## 4. Symbol table lưu điều gì?

Symbol table là cấu trúc dữ liệu ánh xạ tên và namespace tới declaration tương ứng. Một symbol có thể chứa:

```text
Symbol {
  id: stable identifier
  name: "minimum"
  kind: VARIABLE
  type: Decimal
  mutability: IMMUTABLE
  visibility: MODULE
  declaringScope: scope-17
  source: policy.yml#/variables/minimum
}
```

Thông tin thường cần:

- Tên đã chuẩn hóa theo quy tắc ngôn ngữ.
- Symbol ID ổn định trong compilation unit hoặc revision.
- Kind: variable, function, field, type, rule, resource...
- Type hoặc type scheme.
- Scope khai báo và visibility.
- Mutability hoặc effect nếu có.
- Source range và origin metadata.
- Module/export status.
- Overload signatures nếu symbol là function.

### 4.1. Stable symbol ID và spelling là hai thứ khác nhau

Hai declaration có thể có cùng spelling trong hai scope khác nhau nhưng là hai symbol khác nhau. Ngược lại, một symbol có thể được tham chiếu bằng tên ngắn và tên qualified. Do đó, không nên dùng chuỗi tên làm định danh nội bộ duy nhất.

### 4.2. Scope table có thể lồng nhau

Một scope thường giữ:

- Map từ namespace và normalized name tới symbol hoặc tập overload.
- Liên kết tới scope cha.
- Danh sách declaration thuộc scope.
- Quy tắc import và visibility.
- Metadata về module hoặc lexical owner.

Tra cứu tên không tìm thấy ở scope hiện tại có thể tiếp tục lên scope cha theo quy tắc lexical lookup.

## 5. Lexical scope: tên được nhìn thấy theo cấu trúc chương trình

Lexical scope (còn gọi là static scope) xác định phạm vi tên dựa trên vị trí khai báo trong cấu trúc văn bản/AST, không dựa trên chuỗi lời gọi runtime.

Ví dụ:

```text
let threshold = 100

rule isLarge(order) {
  order.total >= threshold
}
```

`threshold` nằm trong scope ngoài và có thể được tham chiếu bên trong rule nếu DSL cho phép capture từ scope cha. Resolver xác định liên kết dựa trên cấu trúc khai báo.

Lexical scope dễ phân tích tĩnh: compiler có thể biết một reference trỏ đến declaration nào trước khi chạy. Đây là lựa chọn phổ biến cho DSL cần kiểm tra, tối ưu hoặc thực thi ở nhiều môi trường.

### 5.1. Scope lồng nhau

```text
let region = "APAC"

rule report(customer) {
  let minimum = 100

  if customer.active {
    customer.region == region
      and customer.score >= minimum
  }
}
```

Scope của `if` có thể là scope con của rule; scope rule lại là con của module. `region` được tìm thấy ở module scope, `minimum` ở rule scope, còn `customer` là parameter của rule.

### 5.2. Scope không nhất thiết trùng với block runtime

DSL có thể quy định block chỉ nhóm cú pháp mà không tạo scope mới. Ngược lại, một block có thể tạo scope mới dù executor không tạo stack frame riêng. Scope là quy tắc ngôn ngữ, không phải hệ quả tự động của dấu ngoặc.

## 6. Thứ tự tra cứu tên trong scope chain

Với lexical scope, resolver thường tìm từ scope gần nhất ra ngoài:

1. Tìm trong scope chứa reference.
2. Nếu không thấy, tìm scope cha.
3. Tiếp tục đến module hoặc global scope theo quy tắc DSL.
4. Xét imported symbols hoặc built-in namespace ở vị trí được quy định.
5. Nếu không có ứng viên, báo `UNRESOLVED_NAME`.

Ví dụ:

```text
let mode = "module"

rule calculate() {
  let mode = "rule"
  return mode
}
```

Nếu DSL dùng nearest-scope-wins, `return mode` tham chiếu biến trong rule scope. Biến module vẫn tồn tại nhưng bị che khuất trong vùng này.

Thứ tự chính xác giữa local, import, built-in và global phải được ngôn ngữ công bố. Không nên để thứ tự tra cứu phụ thuộc cấu trúc map hoặc thứ tự load file.

## 7. Shadowing: khai báo gần hơn che khuất tên bên ngoài

Shadowing xảy ra khi scope con khai báo tên trùng với tên trong scope cha:

```text
let limit = 100

rule discount(order) {
  let limit = 20
  order.total > limit
}
```

Trong rule, `limit` tham chiếu biến cục bộ có giá trị 20. Sau khi rời scope rule, `limit` ở module scope vẫn là 100.

### 7.1. Có nên cho phép shadowing?

Cho phép shadowing giúp tái sử dụng tên trong scope cục bộ, nhưng có thể khiến người đọc nhầm lẫn. DSL có thể chọn:

- Cho phép hoàn toàn theo nearest-scope-wins.
- Cho phép nhưng cảnh báo khi che khuất biến ngoài.
- Cấm shadowing trong cùng namespace.
- Chỉ cho phép shadowing với khai báo tường minh như `override`.

Quy tắc cần nhất quán và diagnostic phải chỉ ra cả declaration mới lẫn declaration bị che khuất nếu đó là cảnh báo.

### 7.2. Shadowing giữa namespace khác nhau

Một variable tên `sum` và một function tên `sum` có thể cùng tồn tại nếu DSL phân tách namespace. Nếu không phân tách, ngôn ngữ phải định nghĩa cách cú pháp gọi hàm hoặc truy cập biến phân biệt hai trường hợp.

## 8. Namespace: phân biệt loại tên và tránh xung đột

Namespace là không gian tên dành cho một nhóm symbol. Một DSL có thể tách:

- Namespace value: biến và constant.
- Namespace type: kiểu và schema.
- Namespace function: hàm và operator.
- Namespace resource: bảng, topic, service hoặc resource.
- Namespace module: module/package.

Ví dụ:

```text
type Money = Decimal
let Money = 100
function Money(value: Decimal): Money { ... }
```

Đoạn này chỉ hợp lệ nếu ngôn ngữ cho phép các namespace riêng và cú pháp xác định rõ cách tham chiếu. Nếu không, declaration trùng tên phải bị từ chối.

### 8.1. Built-in namespace

Hàm dựng sẵn có thể được đặt trong namespace như `math.sum`, `string.trim`, `date.today`. Namespace tường minh giúp tránh va chạm với function do người dùng định nghĩa và làm rõ nguồn cung cấp capability.

### 8.2. Không nên tự động ưu tiên built-in một cách bí mật

Nếu người dùng định nghĩa `sum` riêng, việc resolver âm thầm ưu tiên built-in hoặc user function có thể gây bất ngờ. Hãy quy định shadowing, qualification và import precedence. Với hàm quan trọng về bảo mật hoặc effect, có thể yêu cầu qualified name.

## 9. Qualified name và đường dẫn tham chiếu

Qualified name định danh symbol qua namespace/module path:

```text
billing.tax.calculate
common.money.Currency
resources.production.database
```

Tên ngắn `calculate` chỉ có thể resolve nếu scope hiện tại có import hoặc declaration phù hợp. Tên đầy đủ giúp tránh ambiguity và có thể được dùng trong cấu hình cần ổn định.

### 9.1. Dotted path có thể mang nhiều semantics

`customer.address.city` có thể là:

- Truy cập field lồng nhau.
- Namespace/module qualification.
- Resource path.
- Property lookup trong object.

Grammar và resolver phải phân biệt các ngữ cảnh. Không nên mặc định mọi dấu chấm đều là module separator.

### 9.2. Optional path và missing field

Nếu DSL có optional access như `customer?.address?.city`, cần xác định semantics khi một phần path null hoặc không tồn tại: trả null/None, trả Option, short-circuit hay báo lỗi. Đây là vấn đề type/semantic sau khi các thành phần tên đã được resolve.

## 10. Import, export và module visibility

Module cho phép chia đặc tả thành các phần có thể tái sử dụng. Một module có thể export symbol công khai và giữ declaration nội bộ private.

```text
module billing.tax {
  export function calculate(amount: Money): Money { ... }
  private let internalRate = 0.08
}

import billing.tax.calculate

calculate(order.total)
```

Resolver cần biết:

- Module nào được import.
- Symbol nào được export.
- Import tên đầy đủ hay import alias.
- Có import wildcard không.
- Import có re-export không.
- Hai module cùng export một tên thì xử lý thế nào.

### 10.1. Import trực tiếp và wildcard

Import trực tiếp làm dependency rõ:

```text
import billing.tax.calculate
```

Wildcard import có thể tiện:

```text
import billing.tax.*
```

Nhưng wildcard làm tăng nguy cơ ambiguity khi module mới thêm symbol. Với DSL cấu hình và policy, explicit import thường dễ audit hơn.

### 10.2. Import alias

```text
import billing.tax as tax

tax.calculate(order.total)
```

Alias tạo một tên namespace cục bộ. Resolver cần kiểm tra alias không xung đột với declaration hoặc alias khác trong scope.

### 10.3. Visibility không đồng nghĩa authorization

`private`/`public` thường là quy tắc truy cập symbol trong module. Authorization quyết định caller có quyền đọc/ghi dữ liệu hoặc thực hiện action tại runtime. Một function public vẫn có thể từ chối request vì caller không có quyền.

## 11. Phân giải field trong row context

Trong DSL truy vấn, identifier có thể được hiểu như cột của row hiện tại:

```text
from orders
where status == "PAID"
select orderId, total
```

Resolver cần một row scope chứa field từ schema của `orders`. `status`, `orderId` và `total` được resolve thành field symbol, không phải module variable.

### 11.1. Row scope và lexical scope

Một DSL có thể có nhiều môi trường tên cùng lúc:

- Lexical scope chứa biến, parameter và function.
- Row scope chứa field của bản ghi hiện tại.
- Module scope chứa declaration và import.
- Built-in scope chứa function/operator chuẩn.

Ngôn ngữ phải quy định thứ tự hoặc cú pháp qualification. Ví dụ `row.status` có thể chỉ rõ field, còn `vars.status` chỉ biến. Điều này tránh việc một biến cùng tên vô tình che khuất cột hoặc ngược lại.

### 11.2. Alias trong join

```text
from orders as o
join customers as c on o.customerId == c.id
select o.orderId, c.name
```

`o` và `c` là relation alias. Resolver tạo symbol cho alias và gắn mỗi field reference với schema tương ứng. Nếu bỏ alias và cả hai nguồn có field `id`, reference `id` có thể mơ hồ.

### 11.3. Correlated reference

Trong subquery, một reference có thể tìm thấy field ở row scope bên ngoài. Ví dụ:

```sql
SELECT c.id
FROM customers c
WHERE EXISTS (
  SELECT 1
  FROM orders o
  WHERE o.customer_id = c.id
);
```

`c.id` bên trong subquery là correlated reference đến scope ngoài. Resolver cần giữ liên kết scope ngoài và phân biệt với `o.customer_id` thuộc scope trong.

## 12. Alias và quy tắc visibility theo clause

DSL truy vấn có thể có alias cho biểu thức:

```text
select total * taxRate as taxAmount
```

Alias `taxAmount` có thể được tham chiếu trong `orderBy`, nhưng có được dùng ngay trong `where` hay không phụ thuộc ngữ nghĩa DSL và SQL dialect mà nó mô phỏng. SQL không có một quy tắc duy nhất áp dụng cho mọi clause và mọi dialect; ví dụ nhiều DBMS không cho dùng select-list alias trong `WHERE` cùng query block vì `WHERE` được xử lý trước projection theo semantics của chúng.

Nếu DSL muốn portable, nên định nghĩa clause scope riêng:

- `FROM` tạo relation scope.
- `WHERE` nhìn thấy relation fields và outer references hợp lệ.
- `SELECT` tạo projection aliases.
- `ORDER BY` có thể nhìn thấy projection aliases theo hợp đồng DSL.
- `GROUP BY` và `HAVING` có quy tắc riêng.

Không nên để thứ tự resolve phụ thuộc thứ tự builder call nếu DSL có semantics khai báo độc lập với thứ tự viết. Hãy định nghĩa scope theo cấu trúc query.

## 13. Forward reference và hai-pass resolution

Một số DSL cho phép tham chiếu declaration xuất hiện phía sau:

```text
rule canApprove(order) {
  hasFinanceRole() and withinLimit(order)
}

rule hasFinanceRole() { ... }
rule withinLimit(order) { ... }
```

Nếu cho phép forward reference, resolver không thể chỉ tìm trong các declaration đã gặp khi duyệt từ trên xuống. Một chiến lược phổ biến là hai pass:

1. **Declaration pass:** thu thập symbol và đăng ký tên, chữ ký, scope.
2. **Resolution pass:** duyệt các reference và liên kết đến symbol đã thu thập.

Sau đó type checker kiểm tra chữ ký và thân hàm/rule.

### 13.1. Mutual recursion

Hai rule có thể gọi nhau. Ngôn ngữ cần quyết định có cho phép hay không và giới hạn recursion như thế nào. Với logic DSL, recursion có thể cần điều kiện termination hoặc stratification. Resolver có thể xác định symbol tồn tại, nhưng semantic checker phải xác minh recursion phù hợp với execution model.

### 13.2. Chu trình import khác chu trình gọi rule

Import cycle có thể làm module initialization hoặc export resolution mơ hồ. Rule recursion có thể là tính năng hợp lệ. Hai loại chu trình phải được phân tích riêng và diagnostic cần chỉ ra cạnh tạo chu trình.

## 14. Overload resolution cho function

Một function name có thể có nhiều chữ ký:

```text
function sum(values: List<Integer>): Integer
function sum(values: List<Decimal>): Decimal
```

Khi gặp `sum(items)`, resolver tìm tập symbol cùng tên trong function namespace. Type checker/overload resolver dùng kiểu đối số để chọn chữ ký phù hợp.

Một thứ tự lựa chọn có thể là:

1. Exact type match.
2. Conversion được cho phép tường minh.
3. Widening conversion theo quy tắc đã định nghĩa.
4. Nếu không có ứng viên phù hợp, báo `NO_MATCHING_OVERLOAD`.
5. Nếu nhiều ứng viên có độ phù hợp ngang nhau, báo `AMBIGUOUS_OVERLOAD`.

Không nên chọn tùy ý ứng viên đầu tiên trong symbol table. Thứ tự đăng ký module không phải quy tắc overload resolution ổn định.

### 14.1. Name resolution và overload resolution liên quan nhưng khác nhau

Name resolution xác định tập declaration mà tên có thể chỉ đến. Overload resolution chọn một chữ ký trong tập function candidates dựa trên kiểu và conversion. Việc gộp hai bước thành một khiến diagnostic khó phân biệt “không tìm thấy hàm” với “có hàm nhưng không có chữ ký phù hợp”.

## 15. Binding thời điểm compile-time và runtime

Không phải mọi reference đều được resolve ở cùng thời điểm.

| Binding mode | Thời điểm | Ví dụ |
|---|---|---|
| Static/compile-time | Khi compile hoặc validate đặc tả | Function, type, field trong schema đã biết |
| Link/deploy-time | Khi ghép module hoặc triển khai | Resource reference được resolve theo registry môi trường |
| Runtime/dynamic | Khi thực thi | Tên field được chọn từ map hoặc dynamic context |

Static binding giúp phát hiện lỗi sớm và tối ưu. Dynamic binding linh hoạt khi schema hoặc key chỉ biết lúc chạy, nhưng có thể làm lỗi xuất hiện muộn và hạn chế tối ưu.

### 15.1. Dynamic lookup cần có hợp đồng rõ

Ví dụ:

```text
value = context.lookup(parameterName)
```

Resolver không thể liên kết `parameterName` đến một declaration cố định nếu giá trị tên chỉ có lúc runtime. API cần định nghĩa hành vi khi không có key, khi kiểu không đúng và khi caller không có quyền. Nếu dynamic lookup được dùng trong policy hoặc query, cần whitelist namespace và giới hạn truy cập.

### 15.2. Tránh trộn static và dynamic một cách ngầm định

Nếu `customerId` đôi lúc là parameter tĩnh, đôi lúc được đọc từ context runtime tùy việc có declaration hay không, semantics khó dự đoán. Dùng cú pháp phân biệt như `$customerId`, `context.customerId` hoặc `param("customerId")` để thể hiện binding mode.

## 16. Variable scope, lifetime và closure capture

Scope xác định nơi tên nhìn thấy; lifetime xác định giá trị tồn tại trong bao lâu. Hai khái niệm liên quan nhưng không giống nhau.

Một biến lexical có thể được capture bởi lambda hoặc rule closure:

```text
let threshold = 100

let predicate = order => order.total >= threshold
```

Nếu DSL hỗ trợ closure, cần quy định capture theo value hay theo reference, biến có được thay đổi không và closure có thể được serialize hay không.

### 16.1. Capture by value

Closure giữ giá trị tại thời điểm tạo. Nếu `threshold` sau đó thay đổi ở scope ngoài, closure vẫn dùng giá trị đã capture. Cách này dễ tái lập hơn nếu value bất biến.

### 16.2. Capture by reference

Closure giữ tham chiếu đến binding bên ngoài. Nếu binding thay đổi, lần gọi sau có thể thấy giá trị mới. Điều này có thể gây bất ngờ khi đặc tả được lưu rồi chạy sau hoặc gửi đến executor khác.

Với DSL khai báo cần serialize hoặc phân tán, capture by value hoặc explicit parameter thường dễ quản lý hơn. Nếu capture reference, cần định nghĩa lifetime và concurrency semantics.

### 16.3. Scope không phải security boundary

Không nhìn thấy một biến trong lexical scope không đồng nghĩa caller không thể truy cập dữ liệu tương ứng qua một resource khác. Authorization phải được kiểm tra ở executor/resource boundary, không dựa vào việc tên có nằm trong scope hay không.

## 17. Macro, template và hygienic name resolution

Macro có thể tạo declaration và reference mới. Nếu macro sinh ra một tên tạm như `temp`, tên đó có thể vô tình xung đột với tên do người dùng khai báo.

Ví dụ macro không hygienic:

```text
macro withTemporary(expr) {
  let temp = expr
  use(temp)
}
```

Nếu caller đã có `temp`, expansion có thể capture hoặc shadow nhầm binding.

### 17.1. Hygienic macro

Macro hygiene bảo đảm identifier do macro sinh ra không vô tình capture identifier của caller và ngược lại, trừ khi macro cố ý yêu cầu capture. Một cách triển khai là gắn scope mark hoặc unique symbol ID cho identifier sinh ra, thay vì chỉ dựa vào spelling.

### 17.2. Intentional capture cần được thể hiện rõ

Một macro đôi khi cần tham chiếu tên từ call-site. Nếu cho phép, DSL nên có cú pháp hoặc API explicit để phân biệt identifier từ definition-site và call-site. Không nên dựa vào việc trùng chuỗi tên một cách tình cờ.

### 17.3. Template substitution và origin

Khi template thay tham số, reference trong template và argument ở call-site có origin khác nhau. Resolver cần giữ cả definition scope và call scope để báo lỗi đúng nơi.

## 18. Name normalization: hoa thường, Unicode và ký tự đặc biệt

Quy tắc so sánh tên phải được xác định trong grammar. Một DSL có thể phân biệt hoa thường (`CustomerId` khác `customerId`) hoặc không phân biệt.

Với Unicode, hai chuỗi có thể hiển thị giống nhau nhưng có cách mã hóa khác nhau. Ví dụ ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc ký tự cơ sở cộng combining mark. Nếu ngôn ngữ chuẩn hóa Unicode, cần chọn normalization form (thường cân nhắc NFC) và áp dụng nhất quán trước khi so sánh identifier.

Các lưu ý:

- Không dùng locale của máy để lowercase identifier nếu semantics cần ổn định giữa môi trường.
- Xác định có cho phép ký tự Unicode trong tên không.
- Tránh identifier có ký tự nhìn giống nhau nhưng khác code point nếu có nguy cơ gây nhầm lẫn.
- Giữ spelling gốc để hiển thị diagnostic, song dùng normalized form để tra cứu.
- Không thay đổi normalization policy giữa các phiên bản mà không có migration hoặc compatibility rule.

Với DSL có tên resource hoặc field lấy từ hệ thống ngoài, có thể cần quy tắc quoting/escaping riêng thay vì áp dụng identifier normalization chung.

## 19. Ambiguity và diagnostic khi không phân giải được

Một reference có thể có:

- Không có ứng viên: unresolved name.
- Một ứng viên: resolve thành công.
- Nhiều ứng viên: ambiguous name.
- Ứng viên tồn tại nhưng không visible: inaccessible symbol.
- Symbol có tên đúng nhưng kind sai: expected function, found variable.

Thông báo lỗi nên phân biệt các trường hợp này.

Ví dụ:

```text
AMBIGUOUS_NAME: 'status' refers to more than one field

Candidates:
  orders.status       declared by relation alias 'o'
  payments.status     declared by relation alias 'p'

Use a qualified reference:
  o.status or p.status
```

Một diagnostic `UNRESOLVED_NAME` tốt có thể nêu:

- Tên không tìm thấy và namespace đang tra cứu.
- Scope hiện tại hoặc module.
- Các tên gần giống (suggestions) nếu an toàn.
- Import có thể bị thiếu.
- Source range của reference.

Không nên tự động chọn một ứng viên vì nó được import trước hoặc nằm trong file được load trước, trừ khi thứ tự đó là semantics được công bố.

## 20. Symbol resolution và type checking

Hai giai đoạn cần phối hợp nhưng không thay thế nhau.

```text
Reference: amount + taxRate

Resolution:
  amount  -> field Order.amount : Money
  taxRate -> variable taxRate  : Decimal

Type checking:
  Money + Decimal -> invalid
```

Resolver tìm được cả hai symbol, nhưng biểu thức vẫn không hợp lệ về kiểu. Ngược lại, nếu `taxRate` không tồn tại, type checker không thể kiểm tra phép cộng.

### 20.1. Type-directed name resolution

Một số ngôn ngữ cho phép overload hoặc field lookup phụ thuộc kiểu receiver. Khi đó resolver và type checker có thể cần lặp hoặc trao đổi thông tin. Ví dụ `value.format()` cần biết type của `value` để chọn method set.

Để tránh vòng lặp không kiểm soát, ngôn ngữ phải quy định thuật toán: resolve receiver trước, suy luận type, sau đó tìm method candidate. Nếu type vẫn chưa xác định, có thể giữ candidate set và giải quyết sau theo type inference.

### 20.2. Name binding không phải authorization

Resolver có thể xác định `payroll.salary` là field hợp lệ trong schema. Nhưng caller vẫn có thể không được phép đọc field đó. Type correctness và access control là các kiểm tra riêng; authorization phải được áp dụng trước hoặc trong execution theo trust boundary.

## 21. Incremental resolution khi đặc tả thay đổi

Trong IDE hoặc hệ thống compile lớn, không cần phân giải lại mọi tên sau mỗi ký tự người dùng gõ. Có thể lưu dependency từ reference đến symbol và scope.

Khi declaration thay đổi:

1. Xác định symbol hoặc scope bị ảnh hưởng.
2. Tìm các reference phụ thuộc vào symbol đó.
3. Invalidate binding/type result tương ứng.
4. Resolve lại các node bị ảnh hưởng.
5. Cập nhật diagnostics và dependency graph.

Ví dụ đổi tên field `customerId` thành `accountId` cần invalidate những reference trỏ đến symbol field cũ. Nếu chỉ so sánh spelling trong text, hệ thống có thể bỏ sót reference qua alias hoặc import.

### 21.1. Cache binding phải gắn với revision

Kết quả resolution phụ thuộc source revision, import graph, schema version và symbol table. Cache chỉ dựa trên tên reference là không đủ. Nếu module được cập nhật nhưng cache giữ binding cũ, compiler có thể liên kết tới declaration đã bị xóa.

### 21.2. Rename refactoring cần symbol identity

IDE nên đổi tên theo symbol ID và các reference đã resolve, không thay mọi chuỗi có cùng spelling. Nếu đổi tên `status` của bảng orders, không được vô tình đổi `status` của bảng payments hoặc biến local cùng tên.

## 22. Thiết kế scope cho các loại DSL khác nhau

### 22.1. Query DSL

Scope gồm relation aliases, column symbols, select aliases và outer correlated scopes. Cần quy định visibility theo clause và ambiguity khi nhiều relation có cùng field.

### 22.2. Logic/rule DSL

Scope gồm predicate, variable trong rule, fact schema và built-in predicate. Một số logic language có quy tắc biến phải xuất hiện ở positive literal hoặc quy tắc safety riêng; đó là semantic validation sau khi tên được resolve.

### 22.3. Constraint DSL

Scope gồm decision variable, parameter, constraint name và objective. Cần phân biệt biến quyết định với biến trung gian, đồng thời xác định phạm vi constraint group và cách tham chiếu biến giữa các group.

### 22.4. Configuration/desired-state DSL

Scope có thể chứa resource name, namespace, reference đến resource khác và biến template. Một reference như `service.database.endpoint` có thể được resolve qua resource registry hoặc schema, không nhất thiết là biến lexical. Cần phân biệt reference hợp lệ về cấu trúc với resource có tồn tại ở môi trường triển khai.

## 23. Ví dụ resolver tối giản

Đoạn Java dưới đây minh họa lexical scope chain. Đây là mã rút gọn cho một DSL có một namespace value; production resolver cần bổ sung namespace riêng, import, type, visibility và diagnostics đầy đủ. Ví dụ dùng Java 16 trở lên vì có `record`; các import cần thiết được liệt kê trong snippet.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

record Symbol(String id, String name, String type) {}

final class Scope {
    private final Scope parent;
    private final Map<String, Symbol> values = new HashMap<>();

    Scope(Scope parent) {
        this.parent = parent;
    }

    void declare(Symbol symbol) {
        Symbol previous = values.putIfAbsent(symbol.name(), symbol);
        if (previous != null) {
            throw new IllegalArgumentException(
                "duplicate declaration: " + symbol.name()
            );
        }
    }

    Optional<Symbol> resolve(String name) {
        Symbol local = values.get(name);
        if (local != null) {
            return Optional.of(local);
        }
        return parent == null
            ? Optional.empty()
            : parent.resolve(name);
    }
}
```

Sử dụng:

```java
Scope moduleScope = new Scope(null);
moduleScope.declare(new Symbol("s1", "threshold", "Decimal"));

Scope ruleScope = new Scope(moduleScope);
ruleScope.declare(new Symbol("s2", "threshold", "Integer"));

Symbol resolved = ruleScope.resolve("threshold").orElseThrow();
// resolved là symbol s2 theo quy tắc nearest-scope-wins.
```

Ví dụ minh họa shadowing. Nó chưa hỗ trợ qualified name, overload, Unicode normalization, import, immutable scope, concurrent access hoặc source location. Trong compiler thật, nên trả về `ResolutionResult` có trạng thái `Resolved`, `Unresolved`, `Ambiguous` hoặc `Inaccessible`, thay vì ném exception chung cho mọi lỗi.

## 24. Kiểm thử name resolution

Resolver cần test theo semantics, không chỉ kiểm tra một lookup thành công.

| Nhóm test | Trường hợp cần xác minh |
|---|---|
| Local lookup | Tìm declaration trong scope hiện tại |
| Parent lookup | Tìm declaration ở scope cha |
| Shadowing | Scope con thắng theo quy tắc đã chọn |
| Duplicate declaration | Từ chối tên trùng trong cùng namespace/scope nếu không cho phép |
| Namespace | Cùng spelling trong namespace khác nhau được xử lý đúng |
| Qualification | Tên đầy đủ resolve đúng module/symbol |
| Import | Explicit, alias, wildcard và conflict đúng semantics |
| Visibility | Private/inaccessible symbol không bị resolve như public |
| Forward reference | Được chấp nhận hoặc từ chối đúng quy tắc |
| Recursion | Mutual recursion và import cycle được phân biệt |
| Overload | Exact match, conversion, no-match và ambiguity đúng |
| Row scope | Field, alias và correlated reference resolve đúng |
| Dynamic binding | Missing key, type mismatch và permission được xử lý rõ |
| Unicode | Normalization và case sensitivity ổn định |
| Incremental | Thay đổi declaration invalidate đúng references |
| Refactoring | Rename chỉ sửa reference đến symbol mục tiêu |

### 24.1. Property-based tests

Có thể sinh ngẫu nhiên cây scope với declaration và reference rồi kiểm tra invariant:

- Một reference resolved trỏ tới symbol tồn tại.
- Symbol thuộc scope có thể nhìn thấy theo quy tắc lookup.
- Shadowing luôn chọn declaration gần nhất nếu DSL dùng nearest-scope-wins.
- Không có ambiguity bị giải quyết tùy thứ tự map.
- Resolve cùng source/import/schema revision cho kết quả ổn định.

### 24.2. Golden diagnostics

Lưu fixture cho unresolved, ambiguous, inaccessible và duplicate declarations. Kiểm tra error code, primary source range, related declaration locations và candidate list. Tránh chỉ so sánh chuỗi message vì nội dung có thể được bản địa hóa.

## 25. Checklist thiết kế phân giải tên và phạm vi biến

1. Identifier có thể đại diện cho những kind symbol nào?
2. Có namespace riêng cho value, type, function, field, rule và resource không?
3. Scope được tạo bởi module, function, rule, block, query clause hay construct nào?
4. Lookup đi từ scope hiện tại ra scope cha theo thứ tự nào?
5. Shadowing được cho phép, cảnh báo hay cấm?
6. Có hỗ trợ qualified name, alias, import và re-export không?
7. Import wildcard và xung đột tên được xử lý thế nào?
8. Field lookup trong row scope có tách khỏi lexical variable không?
9. Alias có visibility trong từng query clause ra sao?
10. Có forward reference hoặc mutual recursion không?
11. Overload resolution tách khỏi name resolution như thế nào?
12. Binding diễn ra ở compile-time, deploy-time hay runtime?
13. Closure capture theo value hay reference?
14. Macro có hygiene và scope mark để tránh capture không?
15. Case sensitivity và Unicode normalization được quy định chưa?
16. Symbol ID, source origin và revision có được giữ xuyên compiler pipeline không?
17. Incremental resolver invalidates reference khi declaration/import/schema thay đổi thế nào?
18. Authorization có được kiểm tra riêng với name visibility không?
19. Diagnostic phân biệt unresolved, ambiguous, inaccessible, wrong-kind và no-overload chưa?
20. Có test scope chain, import, row alias, Unicode, refactoring và incremental resolution không?

Phân giải tên biến một chuỗi identifier thành liên kết cụ thể với declaration trong một namespace và scope. Symbol table lưu danh tính, kiểu và nguồn gốc của declaration; scope graph quy định nơi tên được nhìn thấy; import và qualification mở rộng phạm vi tham chiếu; shadowing và overload cần quy tắc xác định; type checking và authorization tiếp tục kiểm tra các điều kiện khác sau resolution. Khi binding được thực hiện tường minh và giữ ổn định xuyên pipeline, DSL có thể phát hiện lỗi sớm, tối ưu an toàn và giải thích chính xác tên nào đang được tham chiếu trong từng đặc tả.
