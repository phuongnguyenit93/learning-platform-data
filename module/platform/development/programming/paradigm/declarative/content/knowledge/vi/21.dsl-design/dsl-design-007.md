# Tham số, biến, tham chiếu và quy tắc phạm vi

Một DSL (Domain-Specific Language) chỉ dễ dùng khi người viết biết một giá trị đến từ đâu và một tên được hiểu theo quy tắc nào. Trong biểu thức:

~~~text
total >= minimumAmount
AND customer.region IN allowedRegions
~~~

người đọc cần biết total là giá trị được tính trong biểu thức, minimumAmount là tham số do caller truyền vào hay giá trị cấu hình, customer.region trỏ tới thuộc tính nào, và allowedRegions thuộc mô-đun nào. Nếu DSL không quy định rõ những điều này, cùng một biểu thức có thể được hiểu khác nhau tùy nơi gọi hoặc môi trường chạy.

Thiết kế DSL vì vậy cần định nghĩa bốn khái niệm:

- **Tham số (parameter):** đầu vào được khai báo trên một đặc tả, hàm, rule hoặc mô-đun.
- **Biến (variable):** tên gắn với một giá trị hoặc một đại lượng trong phạm vi đánh giá.
- **Tham chiếu (reference):** cách chỉ tới một biến, thuộc tính, cấu hình hoặc thành phần được định danh ở nơi khác.
- **Phạm vi (scope):** vùng mà một khai báo có hiệu lực và quy tắc tìm tên khi biểu thức được đánh giá.

Bài học dùng một DSL chính sách đơn hàng làm ví dụ. Các cú pháp minh họa không phải cú pháp của một ngôn ngữ cụ thể; chúng cho thấy những quyết định mà người thiết kế DSL cần công bố.

## 1. Phân biệt tham số, biến và tham chiếu

Các khái niệm này liên quan nhưng không thể thay thế cho nhau.

| Khái niệm | Được khai báo ở đâu? | Vai trò | Ví dụ |
|---|---|---|---|
| Tham số | Chữ ký của policy, function hoặc module | Nhận dữ liệu từ caller | minimumAmount: Money |
| Biến cục bộ | Trong thân policy hoặc block | Đặt tên cho giá trị dùng lại | let total = order.total |
| Tham chiếu | Trong biểu thức | Trỏ tới tên hoặc thuộc tính đã khai báo | order.customer.region |
| Scope | Do cấu trúc DSL xác định | Giới hạn nơi tên có thể được nhìn thấy | Block của policy Checkout |

Ví dụ:

~~~text
policy Checkout(
    order: Order,
    minimumAmount: Money
) {
    let total = order.total
    require total >= minimumAmount
}
~~~

order và minimumAmount là tham số. total là biến cục bộ. Các biểu thức order.total và minimumAmount chứa tham chiếu đến dữ liệu đã được binding.

Tham số thường được gắn giá trị khi gọi policy. Biến cục bộ thường được tạo khi đánh giá thân policy. Tham chiếu là cách biểu thức sử dụng các binding đó.

## 2. Thiết kế tham số

Tham số xác định dữ liệu mà một đặc tả cần để có thể được đánh giá. Chữ ký tham số là một phần giao diện của DSL, do đó tên, kiểu, thứ tự, giá trị mặc định và quy tắc kiểm tra đều ảnh hưởng đến khả năng tái sử dụng.

### 2.1. Tham số bắt buộc

Tham số bắt buộc phải được caller cung cấp:

~~~text
policy IsEligible(
    customer: Customer,
    order: Order
) {
    require customer.isActive
    require order.total > VND(0)
}
~~~

Nếu caller bỏ order, DSL nên báo lỗi binding tại thời điểm kiểm tra hoặc biên dịch policy. Không nên âm thầm thay bằng null, đối tượng rỗng hoặc một giá trị toàn cục không được công bố.

Tham số bắt buộc giúp phát hiện thiếu dữ liệu sớm và làm rõ những gì policy cần để đưa ra kết quả.

### 2.2. Tham số có tên và tham số theo vị trí

DSL có thể hỗ trợ lời gọi theo vị trí:

~~~text
IsEligible(currentCustomer, currentOrder)
~~~

hoặc theo tên:

~~~text
IsEligible(
    customer = currentCustomer,
    order = currentOrder
)
~~~

Lời gọi theo vị trí ngắn gọn nhưng dễ nhầm khi có nhiều tham số cùng kiểu. Lời gọi theo tên dễ đọc hơn, thuận tiện khi thêm tham số tùy chọn và ít phụ thuộc thứ tự khai báo.

Một DSL có thể hỗ trợ cả hai, nhưng cần quy định rõ:

- Có được trộn tham số vị trí và tham số tên không?
- Tham số vị trí phải xuất hiện trước hay sau tham số tên?
- Một tham số có được truyền hai lần không?
- Tên tham số có phân biệt chữ hoa và chữ thường không?
- Tham số không tồn tại có gây lỗi ngay không?

Khuyến nghị phổ biến là từ chối tham số trùng, tham số không biết và trường hợp thiếu tham số bắt buộc.

### 2.3. Giá trị mặc định

Tham số tùy chọn có thể khai báo giá trị mặc định:

~~~text
policy Checkout(
    order: Order,
    minimumAmount: Money = VND(100000)
) {
    require order.total >= minimumAmount
}
~~~

Caller có thể bỏ minimumAmount để dùng giá trị mặc định hoặc truyền giá trị riêng:

~~~text
Checkout(order = currentOrder)

Checkout(
    order = currentOrder,
    minimumAmount = VND(500000)
)
~~~

DSL cần quy định thời điểm áp dụng mặc định. Một lựa chọn dễ dự đoán là mặc định được tính khi tạo binding cho lời gọi, theo ngữ cảnh đã công bố. Nếu giá trị mặc định phụ thuộc môi trường hoặc cấu hình thay đổi theo thời gian, cần xác định snapshot được dùng cho toàn bộ lần đánh giá.

Giá trị mặc định nên ổn định, có kiểu và không tạo tác dụng phụ. Không nên gửi request mạng hoặc cập nhật dữ liệu chỉ vì một tham số bị bỏ qua. Nếu default được phép tham chiếu tham số khác, DSL cần quy định thứ tự phụ thuộc và phát hiện chu trình; một thiết kế đơn giản hơn là chỉ cho default dùng hằng và built-in thuần.

Quy tắc binding nên dễ đoán: giá trị caller truyền tường minh được ưu tiên; nếu caller bỏ tham số thì dùng default. Giá trị cấu hình chỉ tham gia khi biểu thức tham chiếu namespace config hoặc khi chữ ký khai báo rõ nguồn đó, không tự động ghi đè đối số.

### 2.4. Tham số có kiểu

Kiểu giúp DSL kiểm tra giá trị truyền vào trước khi chạy:

~~~text
policy ShippingFee(
    weight: Decimal,
    region: Region,
    express: Boolean = false
)
~~~

Kiểu không chỉ giúp phát hiện chuỗi được truyền nhầm vào tham số số học. Kiểu miền (domain type) còn giúp tránh nhầm đơn vị:

- Money khác Decimal.
- Duration khác Integer.
- Region khác String.
- Percentage khác Money.

Ví dụ VND(100000) biểu đạt rõ đơn vị hơn số 100000 không có ngữ cảnh. DSL nên ưu tiên kiểu miền cho các giá trị có ý nghĩa nghiệp vụ.

### 2.5. Tham số có ràng buộc

Tham số có thể có điều kiện hợp lệ:

~~~text
policy BulkDiscount(
    quantity: Integer where quantity > 0,
    rate: Percentage where rate >= 0 and rate <= 30
)
~~~

Ràng buộc tham số cần được kiểm tra tại ranh giới binding. Nếu rate nằm ngoài miền cho phép, lỗi nên chỉ rõ tên tham số, giá trị nhận được và điều kiện bị vi phạm.

Không nên chờ đến một biểu thức sâu bên trong mới phát hiện tham số không hợp lệ, vì khi đó thông báo lỗi khó truy nguyên hơn.

### 2.6. Tham số danh sách và số lượng biến thiên

Một số đặc tả cần nhận tập giá trị:

~~~text
policy RegionPolicy(
    allowedRegions: Set<Region>
)
~~~

Caller có thể truyền một tập:

~~~text
RegionPolicy(
    allowedRegions = {NORTH, CENTRAL, SOUTH}
)
~~~

Nếu DSL hỗ trợ tham số biến thiên (variadic), cần phân biệt một danh sách được truyền như một giá trị với nhiều đối số riêng lẻ. Cũng cần quy định thứ tự, giới hạn số phần tử và cách xử lý danh sách rỗng.

## 3. Biến và binding

Biến là tên được gắn với một giá trị trong một môi trường đánh giá. DSL có thể dùng từ khóa let, var hoặc const để thể hiện cách binding.

### 3.1. Binding bất biến

Với let, tên thường được gắn một lần:

~~~text
policy Price(order: Order, taxRate: Percentage) {
    let subtotal = order.items.subtotal
    let tax = subtotal * taxRate
    let total = subtotal + tax
}
~~~

Sau khi binding, subtotal, tax và total không được gán lại. Binding bất biến giúp biểu thức dễ suy luận và cho phép engine tái sử dụng kết quả khi ngữ nghĩa và dữ liệu đầu vào bảo đảm điều đó.

Trong DSL khai báo, binding bất biến thường là lựa chọn mặc định tốt. Nó hạn chế thay đổi trạng thái ẩn trong quá trình đánh giá.

### 3.2. Binding có thể thay đổi

Một DSL có thể hỗ trợ biến mutable:

~~~text
var retryCount = 0
retryCount = retryCount + 1
~~~

Tuy nhiên, biến mutable đưa trạng thái và thứ tự thực thi vào ngôn ngữ. Nếu DSL chủ yếu mô tả điều kiện hoặc trạng thái mong muốn, nên giới hạn biến mutable hoặc đặt nó trong phần thủ tục riêng.

Nếu hỗ trợ mutable, cần quy định:

- Ai được phép gán lại biến?
- Biến tồn tại đến khi nào?
- Có chia sẻ giữa các lần đánh giá không?
- Có được đọc và ghi đồng thời không?
- Engine có được tối ưu hoặc đánh giá lại biểu thức không?

### 3.3. Biến dẫn xuất

Biến dẫn xuất (derived variable) đặt tên cho một biểu thức tính từ dữ liệu khác:

~~~text
policy Price(order: Order, taxRate: Percentage) {
    let itemCount = count(order.items)
    let subtotal = sum(order.items, item => item.price * item.quantity)
    let tax = subtotal * taxRate
    let total = subtotal + tax
    let isLargeOrder = itemCount >= 10
}
~~~

Trong ví dụ, count và sum là built-in giả định của DSL; taxRate là tham số có kiểu Percentage. Các biến giúp biểu thức sau ngắn và có ý nghĩa. Chúng không nhất thiết là dữ liệu được lưu riêng; engine có thể tính khi cần hoặc lưu kết quả tạm trong lần đánh giá.

DSL cần công bố việc đánh giá là eager (tính ngay khi binding) hay lazy (tính khi được tham chiếu). Eager giúp lỗi xuất hiện sớm; lazy có thể tránh tính biểu thức không được dùng. Lazy evaluation cần phát hiện chu trình tham chiếu và xác định cách memoize.

### 3.4. Biến logic trong DSL khai báo

Không phải mọi DSL đều dùng biến theo nghĩa gắn sẵn một giá trị. Trong logic programming hoặc constraint DSL, biến có thể đại diện cho giá trị chưa biết mà solver cần tìm.

Ví dụ minh họa:

~~~text
variables:
    x: Integer
    y: Integer

constraints:
    x + y = 10
    x > 0
    y > 0
~~~

Ở đây x và y không nhất thiết được gán trước. Solver tìm các giá trị thỏa ràng buộc. Một nghiệm có thể là x = 4, y = 6; nghiệm khác cũng có thể hợp lệ.

Điều này khác với biến runtime:

~~~text
let x = 4
let y = 6
~~~

Trong trường hợp thứ nhất, biến là ẩn cần giải (unknown). Trong trường hợp thứ hai, biến đã được binding với giá trị. DSL phải phân biệt rõ hai mô hình để người dùng không nhầm việc khai báo một biến với việc gán giá trị cho nó.

## 4. Tham chiếu và đường dẫn thuộc tính

Tham chiếu cho phép biểu thức sử dụng một giá trị đã được khai báo hoặc cung cấp bởi dữ liệu đầu vào.

### 4.1. Tham chiếu tên đơn

Tên đơn trỏ đến một binding trong scope hiện tại:

~~~text
let total = order.total
require total >= minimumAmount
~~~

total tham chiếu biến cục bộ; minimumAmount tham chiếu tham số.

### 4.2. Tham chiếu thuộc tính

Đường dẫn thuộc tính (property path) truy cập thành phần lồng nhau:

~~~text
order.customer.address.region
~~~

DSL cần quy định:

- Mỗi thành phần đường dẫn được phân giải theo kiểu của đối tượng trước đó.
- Thuộc tính không tồn tại gây lỗi hay trả về giá trị thiếu?
- Nếu một thành phần ở giữa là null thì xử lý thế nào?
- Getter có được phép thực hiện I/O hoặc tác dụng phụ không?
- Có hỗ trợ index như order.items[0] không?

Đường dẫn thuộc tính nên truy cập dữ liệu theo hợp đồng rõ ràng. Không nên tự động gọi method bất kỳ theo tên vì có thể làm lộ hành vi không mong muốn.

### 4.3. Tham chiếu có namespace

Namespace phân biệt các tên đến từ mô-đun khác nhau:

~~~text
Customer.Policy.isActive(order.customer)
Inventory.Policy.isAvailable(order.items)
Shipping.Policy.isSupported(order.address.region)
~~~

Nếu nhiều mô-đun cùng khai báo isValid, namespace giúp tránh mơ hồ. DSL có thể hỗ trợ alias:

~~~text
import Inventory.Policy as Stock

require Stock.isAvailable(order.items)
~~~

Tên alias phải được khai báo trong phạm vi xác định và không được xung đột với tham số, biến hoặc alias khác.

### 4.4. Tham chiếu cấu hình

Giá trị cấu hình nên có namespace riêng:

~~~text
config.checkout.minimumAmount
config.shipping.allowedRegions
config.payment.maxAttempts
~~~

Namespace config cho người đọc biết đây là giá trị cấu hình, không phải biến cục bộ hoặc thuộc tính của đơn hàng. DSL nên xác định schema và kiểu của từng đường dẫn cấu hình.

### 4.5. Tham chiếu môi trường

Nếu DSL cần đọc biến môi trường, nên dùng hàm hoặc namespace tường minh:

~~~text
env("DEPLOYMENT_REGION")
~~~

Không nên để mọi tên chưa phân giải tự động rơi xuống environment variable hoặc system property. Cách fallback ngầm này khiến kết quả phụ thuộc máy chạy và dễ tạo lỗi khó tái hiện.

Thông tin bí mật như token hoặc password cần đi qua secret provider được kiểm soát. Không nên in giá trị bí mật vào diagnostics, log hoặc thông báo lỗi binding.

## 5. Scope: phạm vi hiệu lực của tên

Scope xác định một khai báo có thể được nhìn thấy và sử dụng ở đâu. Nếu không có quy tắc scope rõ, tên biến dễ bị trùng, rò rỉ giữa module hoặc phụ thuộc vào ngữ cảnh gọi.

### 5.1. Block scope

Biến khai báo trong block chỉ tồn tại trong block đó:

~~~text
policy Checkout(order: Order) {
    let total = order.total

    if total > VND(1000000) {
        let reviewRequired = true
        require reviewRequired
    }

    require total > VND(0)
}
~~~

reviewRequired chỉ có ý nghĩa trong block if. Sau block, tên này không còn được phân giải. total được khai báo ở block ngoài nên có thể được dùng trong block con và phần còn lại của policy.

Scope và lifetime (vòng đời) là hai khái niệm liên quan nhưng khác nhau. Scope quyết định nơi mã nguồn có thể tham chiếu tên. Lifetime quyết định binding hoặc giá trị được giữ trong bộ nhớ đến khi nào. Ví dụ, một closure có thể giữ binding của scope đã kết thúc về mặt luồng điều khiển; tên không còn nhìn thấy bên ngoài nhưng giá trị vẫn tồn tại vì closure còn sử dụng nó. DSL không có closure có thể chọn lifetime ngắn theo invocation để đơn giản hóa quản lý tài nguyên.

### 5.2. Lexical scope

Lexical scope (phạm vi từ vựng) được xác định bởi cấu trúc văn bản của chương trình. Một biểu thức tìm tên trong block hiện tại, rồi lần lượt tìm các block bao quanh theo quy tắc đã định.

Ví dụ:

~~~text
let threshold = VND(100000)

policy Check(order) {
    let amount = order.total

    if amount > threshold {
        require amount <= VND(1000000)
    }
}
~~~

threshold được khai báo bên ngoài policy nhưng trong phạm vi bao quanh. Với lexical scope, cách phân giải được xác định từ vị trí khai báo, không phụ thuộc ai gọi policy.

Lexical scope giúp code dễ đọc, dễ kiểm tra tĩnh và dễ tái hiện kết quả.

### 5.3. Module scope

Khai báo ở cấp mô-đun có thể được dùng trong các thành phần thuộc mô-đun đó:

~~~text
module CheckoutPolicies {
    const DEFAULT_MINIMUM = VND(100000)

    export policy BasicOrder(order: Order) {
        require order.total >= DEFAULT_MINIMUM
    }
}
~~~

DEFAULT_MINIMUM thuộc module scope. BasicOrder được export để mô-đun khác có thể import. Nếu không export, tên đó chỉ được dùng nội bộ theo quy tắc module.

DSL nên yêu cầu khai báo export/import rõ ràng thay vì tự động công khai mọi tên.

### 5.4. Function hoặc policy scope

Tham số và biến cục bộ của một function hoặc policy chỉ tồn tại trong lần đánh giá tương ứng:

~~~text
function isLargeOrder(order: Order, limit: Money) {
    let total = order.total
    return total >= limit
}
~~~

order, limit và total không nên bị chia sẻ giữa hai lời gọi đồng thời. Mỗi invocation cần có environment binding riêng.

### 5.5. Lexical scope và dynamic scope

Dynamic scope phân giải tên theo chuỗi lời gọi tại thời điểm chạy. Hai lời gọi cùng một policy có thể nhìn thấy giá trị khác nhau chỉ vì caller khác nhau.

Ví dụ giả định:

~~~text
let region = NORTH

function outer() {
    let region = SOUTH
    return inner()
}

function inner() {
    return region
}
~~~

Với lexical scope, inner tham chiếu region theo nơi inner được định nghĩa. Với dynamic scope, nó có thể lấy region từ caller đang hoạt động. Hai mô hình cho kết quả khác nhau.

DSL chính sách thường nên dùng lexical scope vì kết quả ít phụ thuộc chuỗi gọi. Nếu cần context động như tenant hoặc request, hãy truyền nó thành tham số hoặc context tường minh.

## 6. Shadowing và quy tắc trùng tên

Shadowing xảy ra khi một scope bên trong khai báo tên trùng với tên ở scope bên ngoài:

~~~text
let limit = VND(100000)

policy Checkout(order: Order) {
    let limit = VND(500000)
    require order.total >= limit
}
~~~

Trong block policy, limit trỏ tới biến cục bộ có giá trị 500.000. Binding bên ngoài bị che khuất trong phạm vi đó.

Shadowing có thể hữu ích nhưng cũng dễ gây nhầm. DSL nên chọn một chính sách nhất quán:

- Cấm khai báo trùng tên trong scope lồng nhau.
- Cho phép shadowing nhưng cảnh báo khi tên bị che.
- Cho phép shadowing có chủ đích với cú pháp hoặc annotation rõ.

Không nên để shadowing xảy ra ngầm mà không có quy tắc được công bố.

### 6.1. Tên trùng trong cùng scope

Hai khai báo cùng tên trong cùng một scope thường nên bị từ chối:

~~~text
let amount = order.total
let amount = order.discountedTotal
~~~

Nếu DSL cho phép khai báo lại, cần xác định rõ đây là binding mới, gán lại hay lỗi. Với binding bất biến, từ chối tên trùng trong cùng scope giúp phát hiện lỗi sớm.

### 6.2. Thứ tự khai báo

DSL cần quy định một tên có thể được tham chiếu trước khi khai báo hay không.

Một chính sách đơn giản là chỉ cho tham chiếu tên đã được khai báo trước trong cùng block:

~~~text
policy Price(order: Order, taxRate: Percentage) {
    let subtotal = order.subtotal
    let tax = subtotal * taxRate
}
~~~

Nếu DSL hỗ trợ forward reference, engine phải xây dựng symbol table trước khi đánh giá và phát hiện chu trình:

~~~text
let a = b + 1
let b = a + 1
~~~

Hai binding tạo thành vòng tham chiếu và không thể tính theo eager evaluation thông thường.

### 6.3. Các giai đoạn phân giải

Một engine có thể tách việc phân giải tên thành các giai đoạn:

1. Parser tạo AST và ghi lại identifier cùng vị trí nguồn.
2. Bộ thu thập khai báo xây dựng symbol table cho block, policy và module.
3. Name resolver liên kết identifier với symbol cụ thể theo scope và import.
4. Bộ binding nhận đối số, áp dụng default và gắn tham số với giá trị đã phân giải.
5. Type checker xác minh kiểu của binding và từng thành phần property path.
6. Evaluator tạo environment cho invocation và tính biểu thức.

Tên không tồn tại hoặc mơ hồ nên được phát hiện trước evaluation nếu có thể. Lỗi chỉ phụ thuộc dữ liệu runtime, chẳng hạn một trường nullable có giá trị null, sẽ được xử lý khi đánh giá theo hợp đồng của DSL.

## 7. Quy tắc phân giải tên

Name resolution là quá trình chuyển một identifier trong biểu thức thành binding cụ thể. DSL cần định nghĩa thứ tự tìm kiếm để kết quả không phụ thuộc phỏng đoán.

Một quy tắc lexical resolution có thể dùng thứ tự:

1. Binding trong block hiện tại.
2. Tham số và binding của function hoặc policy hiện tại.
3. Các scope bao quanh theo thứ tự từ gần đến xa.
4. Tên công khai trong module đã import.
5. Built-in được DSL công bố.
6. Namespace cấu hình hoặc môi trường chỉ khi biểu thức dùng tiền tố tường minh.

Đây là một chính sách thiết kế mẫu. DSL có thể chọn thứ tự khác, nhưng phải ghi rõ và nhất quán.

### 7.1. Không tìm thấy tên

Nếu identifier không có binding:

~~~text
require order.total >= minimunAmount
~~~

minimunAmount có thể là lỗi chính tả của minimumAmount. DSL nên báo unresolved identifier cùng vị trí nguồn, tên gần giống nếu có và scope đang được kiểm tra.

Không nên tự tạo biến mới với giá trị null khi gặp tên lạ. Cách làm đó che giấu lỗi đánh máy và làm policy cho kết quả khó dự đoán.

### 7.2. Tên mơ hồ

Nếu hai module import cùng export một tên:

~~~text
import Customer.Policy
import LegacyCustomer.Policy

require isActive(customer)
~~~

DSL cần báo tên isActive mơ hồ hoặc yêu cầu namespace:

~~~text
require Customer.Policy.isActive(customer)
~~~

Không nên chọn module theo thứ tự import nếu đó không phải quy tắc ưu tiên công khai.

### 7.3. Tham chiếu đường dẫn và kiểm tra kiểu

Với order.customer.address.region, resolver nên kiểm tra từng thành phần:

1. order có binding và kiểu Order.
2. Kiểu Order có thuộc tính customer.
3. Kiểu của customer có thuộc tính address.
4. Kiểu của address có thuộc tính region.
5. Kiểu cuối có tương thích với phép so sánh hoặc membership đang dùng.

Kiểm tra tĩnh giúp phát hiện sai tên thuộc tính và sai kiểu trước khi chạy policy.

## 8. Môi trường đánh giá và truyền context

Khi một policy chạy, engine cần một môi trường (environment) chứa các binding có hiệu lực:

~~~text
EvaluationEnvironment
    parameters
    localBindings
    enclosingScopes
    importedModules
    builtins
    explicitConfig
~~~

Environment không nên là một túi biến toàn cục có thể thay đổi tùy ý. Nó cần có ranh giới và vòng đời rõ ràng.

### 8.1. Mỗi invocation có environment riêng

Nếu hai request đánh giá cùng một policy với hai đơn hàng khác nhau, binding order và các biến dẫn xuất phải tách biệt:

~~~text
Invocation A:
    order = orderA
    minimumAmount = VND(100000)

Invocation B:
    order = orderB
    minimumAmount = VND(500000)
~~~

Không được để biến cục bộ của A ghi đè hoặc rò sang B. Nếu DSL cho phép cache kết quả, cache key phải bao gồm mọi đầu vào và phiên bản cấu hình ảnh hưởng đến kết quả.

### 8.2. Snapshot cấu hình

Giả sử config.checkout.minimumAmount thay đổi giữa lúc policy đang đánh giá. Nếu một biểu thức đọc giá trị cũ và biểu thức khác đọc giá trị mới, kết quả có thể không nhất quán.

Một cách thiết kế là tạo snapshot cấu hình tại đầu invocation. Toàn bộ policy dùng cùng snapshot đó. Nếu cần áp dụng cấu hình mới, lần đánh giá tiếp theo nhận snapshot mới.

### 8.3. Context không nên là biến ngầm

Tenant, user, locale, thời điểm và môi trường có thể ảnh hưởng kết quả. Nên truyền chúng qua tham số hoặc context object được khai báo:

~~~text
policy CanAccess(
    resource: Resource,
    principal: Principal,
    context: EvaluationContext
)
~~~

Việc khai báo context giúp người đọc biết chính sách phụ thuộc thông tin nào. Nó cũng làm unit test dễ thiết lập và tránh kết quả phụ thuộc thread-local hoặc biến global ẩn.

## 9. Thứ tự đánh giá, lazy binding và tham chiếu vòng

DSL cần định nghĩa khi nào biểu thức được tính.

### 9.1. Eager binding

Với eager binding, biểu thức được tính khi khai báo:

~~~text
let total = order.items.total
let tax = calculateTax(total, taxRate)
~~~

Nếu order.items thiếu hoặc calculateTax lỗi, lỗi xuất hiện tại thời điểm binding. Cách này dễ truy vết nhưng có thể tính giá trị không được sử dụng.

### 9.2. Lazy binding

Với lazy binding, biểu thức chỉ được tính khi có tham chiếu:

~~~text
lazy let fraudScore = FraudModel.score(order)
~~~

Lazy binding có thể tiết kiệm công việc khi biểu thức nằm trong nhánh không được dùng. Nhưng nếu FraudModel.score có I/O hoặc kết quả thay đổi theo thời gian, việc đánh giá muộn và có thể lặp lại cần được kiểm soát.

Một DSL khai báo nên ưu tiên lazy cho biểu thức thuần và xác định rõ có memoize kết quả trong cùng invocation hay không.

### 9.3. Chu trình tham chiếu

Ví dụ:

~~~text
let a = b + 1
let b = c + 1
let c = a + 1
~~~

Nếu các biến được định nghĩa bằng biểu thức eager, chu trình không thể khởi tạo theo thứ tự thông thường. Nếu DSL hỗ trợ biến logic hoặc recursive definition, cần có ngữ nghĩa riêng như fixed point hoặc solver. Nếu không, engine nên phát hiện dependency cycle và báo lỗi với chuỗi tên liên quan.

## 10. Tham số hóa mô-đun và import

Mô-đun có thể công bố tham số cấu hình và các đặc tả được export:

~~~text
module ShippingPolicy(
    allowedRegions: Set<Region>,
    freeShippingThreshold: Money
) {
    export policy IsSupported(address: Address) {
        require address.region IN allowedRegions
    }

    export policy IsFree(order: Order) {
        require order.total >= freeShippingThreshold
    }
}
~~~

Caller tạo hoặc import mô-đun với bộ tham số:

~~~text
import ShippingPolicy(
    allowedRegions = {NORTH, CENTRAL},
    freeShippingThreshold = VND(500000)
) as Shipping
~~~

Sau đó tham chiếu đặc tả công khai:

~~~text
require Shipping.IsSupported(order.address)
require Shipping.IsFree(order)
~~~

Tham số mô-đun có thể được binding một lần khi khởi tạo module instance. Cần xác định hai import cùng module nhưng khác tham số có tạo hai instance độc lập hay chia sẻ một instance. Không nên để câu trả lời phụ thuộc cache nội bộ của engine.

## 11. Thiết kế kiểu dữ liệu và giá trị thiếu

Phạm vi và name resolution xác định tên trỏ tới đâu; type system xác định giá trị đó có thể được sử dụng như thế nào.

### 11.1. Type checking

Ví dụ:

~~~text
let amount: Money = order.total
let region: Region = order.address.region
require amount >= VND(100000)
require region IN allowedRegions
~~~

Nếu allowedRegions có kiểu Set<Region>, phép membership hợp lệ. Nếu nó là Set<Money>, DSL nên báo lỗi kiểu thay vì đợi đến runtime.

### 11.2. Null, missing và unknown

DSL cần phân biệt:

- Null: có binding nhưng giá trị rỗng theo kiểu nullable.
- Missing: không có giá trị hoặc trường không được cung cấp.
- Unknown: chưa thể xác định giá trị hoặc kết quả logic.

Ba trạng thái này có thể cần cách xử lý khác nhau. Ví dụ order.customer.phone có thể null trong khi tham số minimumAmount bị thiếu là lỗi binding.

Với DSL dùng trong policy hoặc quyền truy cập, phải quy định rõ cách xử lý unknown. Một lựa chọn an toàn là không cho phép unknown tự động trở thành điều kiện cho phép.

### 11.3. Coercion và chuyển đổi kiểu

Tự động chuyển chuỗi "100000" thành số có thể tiện nhưng gây mơ hồ khi có đơn vị, locale hoặc định dạng khác nhau. DSL nên:

- Ưu tiên kiểu tường minh.
- Chỉ hỗ trợ coercion có quy tắc rõ.
- Từ chối chuyển đổi mất dữ liệu.
- Có hàm chuyển đổi có tên và kiểm tra lỗi.

Ví dụ VND("100000") thể hiện ý định rõ hơn việc tự chuyển một chuỗi bất kỳ thành Money.

## 12. Cú pháp tham chiếu và an toàn

DSL có thể cho phép người dùng viết biểu thức từ cấu hình hoặc nguồn bên ngoài. Khi đó, tham chiếu và name resolution là ranh giới bảo mật.

### 12.1. Không đánh giá mã tùy ý

Nếu cấu hình chứa:

~~~text
order.total >= config.checkout.minimumAmount
~~~

engine nên parse biểu thức theo grammar được hỗ trợ, kiểm tra AST và chỉ cho phép các phép toán, hàm, thuộc tính đã công bố.

Không nên dùng eval hoặc thực thi mã Java tùy ý từ chuỗi cấu hình. Cách đó có thể cho phép truy cập filesystem, mạng, reflection hoặc dữ liệu ngoài phạm vi policy.

### 12.2. Allowlist hàm và thuộc tính

DSL nên có danh sách hàm được phép:

~~~text
Money.min(a, b)
Date.isBefore(a, b)
String.startsWith(value, prefix)
~~~

Hàm nên có chữ ký kiểu rõ, giới hạn chi phí và hợp đồng về tính thuần. Tránh cho phép gọi method bất kỳ trên object đầu vào.

### 12.3. Giới hạn tài nguyên đánh giá

Một policy do người dùng cung cấp có thể chứa biểu thức quá sâu hoặc tính toán quá tốn kém. Engine nên có giới hạn:

- Độ sâu AST.
- Số lượng node hoặc bước đánh giá.
- Kích thước collection.
- Thời gian thực thi.
- Số lần gọi hàm.
- Đệ quy hoặc vòng lặp nếu DSL hỗ trợ.

Giới hạn này ngăn một biểu thức hợp lệ về cú pháp chiếm hết tài nguyên của dịch vụ.

## 13. Chẩn đoán lỗi binding và tham chiếu

Thông báo lỗi nên chỉ rõ nguồn và phạm vi:

| Lỗi | Ví dụ | Chẩn đoán hữu ích |
|---|---|---|
| Thiếu tham số | Không truyền order | Tên tham số và lời gọi thiếu |
| Sai kiểu | Truyền String vào Money | Kiểu mong đợi và kiểu nhận được |
| Tên chưa khai báo | minimunAmount | Identifier, vị trí và gợi ý tên gần |
| Tên mơ hồ | Hai module export isActive | Danh sách nguồn xung đột |
| Thuộc tính không tồn tại | order.customer.regoin | Đường dẫn và kiểu tại vị trí lỗi |
| Tham chiếu vòng | a -> b -> c -> a | Chu trình binding |
| Giá trị thiếu | Không có config.checkout.minimumAmount | Đường dẫn cấu hình và nguồn config |

Lỗi nên được phát hiện càng sớm càng tốt: parse time cho cú pháp, validation hoặc compile time cho tên và kiểu, binding time cho tham số và cấu hình, runtime cho lỗi dữ liệu chỉ có thể biết khi đánh giá.

## 14. Kiểm thử tham số, biến và scope

Kiểm thử DSL cần xác minh không chỉ giá trị cuối mà cả cách tên được phân giải.

### 14.1. Kiểm thử binding tham số

- Tham số bắt buộc bị thiếu.
- Tham số tùy chọn dùng đúng default.
- Giá trị caller truyền ghi đè default theo hợp đồng.
- Tham số trùng hoặc không tồn tại bị từ chối.
- Kiểu và miền giá trị được kiểm tra.
- Lời gọi theo tên và theo vị trí cho kết quả tương đương khi truyền cùng binding.

### 14.2. Kiểm thử scope

- Biến trong block không bị nhìn thấy bên ngoài.
- Biến ở scope cha được truy cập từ block con theo lexical rule.
- Shadowing hoạt động đúng hoặc bị từ chối theo chính sách.
- Import alias không xung đột.
- Hai invocation đồng thời không chia sẻ local binding.
- Thay đổi cấu hình không làm một invocation đang chạy đọc snapshot không nhất quán.

### 14.3. Kiểm thử tham chiếu

- Tên đơn được phân giải đúng.
- Property path hợp lệ theo type.
- Tên không tồn tại tạo diagnostics rõ.
- Tên mơ hồ không được chọn ngẫu nhiên.
- Tham chiếu cấu hình có schema và kiểu.
- Chu trình tham chiếu được phát hiện.

### 14.4. Property-based testing

Với một policy như amount >= minimumAmount, có thể sinh nhiều cặp giá trị để kiểm tra tính chất:

~~~text
For all amount and minimumAmount:
    if amount >= minimumAmount
    then policy must accept the amount condition
~~~

Property-based testing hữu ích khi có nhiều kiểu, miền giá trị hoặc tổ hợp tham số mà unit test thủ công khó bao phủ hết.

## 15. Quy trình thiết kế một DSL có binding rõ ràng

Một quy trình thực tế:

1. Liệt kê dữ liệu mà policy cần nhận.
2. Khai báo tham số bắt buộc, tùy chọn và giá trị mặc định.
3. Chọn kiểu dữ liệu và domain type cho tham số.
4. Xác định binding bất biến, mutable hoặc biến logic cần solver.
5. Định nghĩa cú pháp tham chiếu tên đơn và property path.
6. Chọn lexical scope và quy tắc shadowing.
7. Xác định module export, import và namespace.
8. Quy định thứ tự name resolution, lỗi tên thiếu và tên mơ hồ.
9. Xác định null, missing, unknown và coercion.
10. Chọn eager/lazy evaluation và cách phát hiện dependency cycle.
11. Tạo environment riêng cho mỗi invocation và snapshot cấu hình.
12. Giới hạn hàm, thuộc tính và tài nguyên được phép đánh giá.
13. Kiểm thử binding, scope, type và diagnostics.
14. Version hóa giao diện và thay đổi default có ảnh hưởng hành vi.

## 16. Những lỗi thiết kế thường gặp

**Tham số bị thiếu nhưng được thay bằng giá trị ngầm.** Policy chạy với dữ liệu không đúng ý caller và khó truy nguyên.

**Trộn tham số với biến cục bộ.** Người đọc không biết giá trị đến từ lời gọi hay được tính bên trong policy.

**Không phân biệt biến runtime với biến logic.** Người dùng tưởng solver sẽ tự tìm giá trị trong khi DSL đang yêu cầu một binding đã có.

**Dynamic scope không được công bố.** Kết quả phụ thuộc caller và khó tái hiện.

**Shadowing tùy tiện.** Tên cục bộ che tham số hoặc cấu hình mà người đọc không nhận ra.

**Fallback tên chưa phân giải sang biến môi trường.** Lỗi chính tả biến thành phụ thuộc môi trường ngoài ý muốn.

**Dùng getter tùy ý trong property path.** Đánh giá policy có thể vô tình thực hiện I/O hoặc tác dụng phụ.

**Chia sẻ biến mutable giữa invocation.** Các request đồng thời có thể làm sai binding của nhau.

**Không phát hiện tham chiếu vòng.** Lazy binding hoặc forward reference có thể đệ quy vô hạn.

**Đánh giá chuỗi cấu hình như mã thực thi.** DSL mở rộng quyền vượt quá các biểu thức đã được cho phép.

## 17. Nhìn theo lập trình khai báo

Tham số mô tả dữ liệu mà một đặc tả cần. Biến đặt tên cho giá trị hoặc đại lượng trong lần đánh giá. Tham chiếu nối biểu thức với các binding đã được khai báo. Scope xác định ranh giới và thứ tự phân giải tên.

Khi DSL công bố rõ các quy tắc này, người dùng có thể viết policy độc lập với nơi gọi, còn engine có thể parse, xây dựng AST, kiểm tra kiểu, tạo environment và đánh giá biểu thức theo một ngữ nghĩa ổn định.

Lexical scope, binding bất biến, tham số có kiểu, namespace tường minh và context được truyền rõ thường giúp policy dễ kiểm tra và tái hiện. Nếu DSL hỗ trợ biến mutable, dynamic scope, lazy reference hoặc biến logic, mỗi cơ chế cần hợp đồng riêng về vòng đời, thứ tự đánh giá và cách xử lý lỗi.

## 18. Kết luận

Thiết kế tham số, biến, tham chiếu và scope là nền tảng để một DSL có ngữ nghĩa rõ ràng. Tham số tạo giao diện đầu vào; biến tạo binding trong quá trình đánh giá; tham chiếu chỉ tới binding hoặc thuộc tính; scope quyết định tên nào được nhìn thấy và cách phân giải tên.

Một DSL dễ dự đoán thường dùng tham số có kiểu và ràng buộc, binding bất biến, lexical scope, namespace tường minh và environment riêng cho mỗi invocation. Engine cần phát hiện tên chưa khai báo, tên mơ hồ, sai kiểu và tham chiếu vòng; đồng thời kiểm soát truy cập cấu hình, hàm được phép và tài nguyên đánh giá. Khi các quy tắc này được xác định từ đầu, DSL có thể tái sử dụng policy qua nhiều mô-đun mà vẫn giữ kết quả nhất quán, dễ kiểm thử và an toàn.
