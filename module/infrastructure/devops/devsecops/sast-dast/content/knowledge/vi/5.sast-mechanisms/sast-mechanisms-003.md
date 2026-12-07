# Phân tích luồng điều khiển và đồ thị lời gọi

## 1. Vì sao SAST phải hiểu đường đi của chương trình?

Một quy tắc tìm kiếm chuỗi có thể nhận ra đoạn mã chứa `db.query(...)`, `exec(...)` hoặc `res.json(...)`. Nhưng để nhận định rủi ro bảo mật, ta còn phải trả lời: **nhánh nào dẫn đến lời gọi đó, dữ liệu đến từ đâu, kiểm tra bảo mật đã được thực thi trên mọi đường đi liên quan chưa, và lời gọi có đi qua hàm khác không?** Đây là những câu hỏi trọng tâm của **phân tích luồng điều khiển** (*control-flow analysis*) và **đồ thị lời gọi** (*call graph*) trong SAST.

Trong mô-đun **DEVSECOPS_SAST_DAST**, SAST được dùng để phát hiện khả năng có lỗ hổng ngay trong mã nguồn; DAST kiểm tra hành vi của ứng dụng đang chạy. Hiểu hai loại đồ thị giúp người học đọc kết quả của **Semgrep** và **CodeQL** chính xác hơn, phân biệt cảnh báo đáng sửa với cảnh báo sai và biết khi nào cần kiểm chứng bổ sung bằng **OWASP ZAP** hoặc integration test. Một đường đi trong đồ thị tĩnh thể hiện **khả năng theo mô hình phân tích**, không mặc nhiên chứng minh rằng đường đi đó xảy ra được với cấu hình và dữ liệu runtime cụ thể.

Mục tiêu học tập là: dựng được CFG của một đoạn mã ngắn; xác định nhánh có thể bỏ qua kiểm tra xác thực/phân quyền; đọc được call graph có lời gọi trực tiếp, gián tiếp và đệ quy; kết hợp hai đồ thị với phân tích dữ liệu từ *source* đến *sink*; và diễn giải kết quả SAST trong một pipeline DevSecOps có bước xác minh và xử lý cảnh báo sai.

## 2. Đồ thị luồng điều khiển (Control-Flow Graph – CFG)

**CFG** mô tả các vị trí chương trình có thể đi qua và những bước chuyển hợp lệ giữa chúng trong phạm vi một hàm hoặc thủ tục. Ta thường biểu diễn CFG bằng đồ thị có hướng `G = (V, E)`, trong đó:

- **Đỉnh (`V`)**: một câu lệnh hoặc một *basic block* — chuỗi câu lệnh có một điểm vào và một điểm ra theo luồng tuần tự.
- **Cạnh (`E`)**: khả năng chuyển quyền điều khiển từ đỉnh này đến đỉnh khác, chẳng hạn đi tiếp, chọn nhánh đúng/sai, lặp, trả về hoặc phát sinh ngoại lệ.
- **Entry/exit**: điểm bắt đầu và các điểm kết thúc. Một hàm có thể có nhiều `return`, `throw` hoặc đường thoát do lỗi.

Ví dụ đơn giản:

```js
function discount(total, isMember) {
  if (isMember) {
    return total * 0.9;
  }
  return total;
}
```

CFG cấp câu lệnh cho hàm này có hai đường đi, tùy giá trị `isMember`:

```mermaid
flowchart TD
    A([Entry]) --> B{"isMember?"}
    B -- Đúng --> C["return total * 0.9"]
    B -- Sai --> D["return total"]
    C --> E([Exit])
    D --> E
```

Nếu chỉ đọc chữ `return`, ta chưa biết câu lệnh nào được thực thi. Nhìn CFG sẽ thấy hai kết quả là **hai nhánh loại trừ**. Trong mã có kiểm tra bảo mật, việc một nhánh trả `401` hoặc `403` phải kết thúc thực sự; nếu nó chỉ ghi log rồi tiếp tục tới câu lệnh trả dữ liệu thì kiểm tra không chặn được truy cập trái phép.

### 2.1. Các mẫu luồng điều khiển thường gặp

| Cấu trúc mã | Cạnh hoặc đỉnh cần nghĩ đến | Ý nghĩa khi kiểm tra bảo mật |
|---|---|---|
| Chuỗi lệnh tuần tự | `A → B → C` | Kiểm tra có diễn ra trước thao tác nhạy cảm không? |
| `if/else`, toán tử điều kiện | Nhánh điều kiện đúng/sai và điểm hợp lưu | Có nhánh nào bỏ qua kiểm tra hay làm sạch dữ liệu? |
| `switch` / `match` | Nhiều nhánh theo giá trị, có thể có default | Giá trị chưa dự kiến có được xử lý an toàn? |
| `for`, `while`, `do…while` | Cạnh quay lại điều kiện và cạnh thoát vòng lặp | Có đường đi không lặp hoặc thoát sớm bỏ qua kiểm tra? |
| `break`, `continue`, `return` | Chuyển đích hoặc kết thúc luồng hiện tại | Code sau câu lệnh còn được thực thi trên đường đi này không? |
| `try/catch/finally`, `throw` | Cạnh ngoại lệ, handler và dọn dẹp | Có lỗi nào dẫn đến xử lý không an toàn hoặc bỏ qua cleanup? |
| `await`, Promise, callback | Tiếp tục sau bất đồng bộ và các nhánh lỗi | Kiểm tra được thực hiện trước hay sau thao tác bất đồng bộ? |

**Lưu ý:** hình CFG trong tài liệu là mô hình giản lược để giải thích. CFG thực tế phụ thuộc ngôn ngữ, runtime, frontend của công cụ phân tích và mức chi tiết mô hình hóa ngoại lệ hoặc bất đồng bộ.

## 3. Dựng CFG để phát hiện đường đi bỏ qua phân quyền

Xét API đọc đơn hàng trong ứng dụng Node.js/Express. Đoạn code dưới đây **cố ý có lỗi** để học cách xác minh:

```js
async function getOrder(req, res) {
  if (!req.user) {
    return res.sendStatus(401);
  }

  const order = await repository.findById(req.params.id);
  if (!order) {
    return res.sendStatus(404);
  }

  if (req.user.role !== 'admin' && order.ownerId !== req.user.id) {
    auditDenied(req.user.id, order.id);
  }

  return res.json(order);
}
```

Tác giả có ý định chỉ cho admin hoặc chủ đơn hàng xem dữ liệu. Nhưng trong nhánh **không phải admin và không phải chủ đơn**, mã chỉ gọi `auditDenied(...)` rồi tiếp tục chạy tới `res.json(order)`.

```mermaid
flowchart TD
    A([Entry]) --> B{"Có req.user?"}
    B -- Không --> R401["401 và return"]
    B -- Có --> C["repository.findById(id)"]
    C --> D{"Có order?"}
    D -- Không --> R404["404 và return"]
    D -- Có --> E{"Không admin và khác chủ?"}
    E -- Có --> F["auditDenied(...)"]
    E -- Không --> G["res.json(order)"]
    F --> G
    R401 --> X([Exit])
    R404 --> X
    G --> X
```

Đường đi có vấn đề: `Entry → có req.user → có order → không admin và khác chủ → auditDenied → res.json(order)`. Nếu `auditDenied` không ném lỗi hoặc kết thúc request, một tài khoản hợp lệ nhưng thiếu quyền vẫn nhận dữ liệu của người khác. Không cần đầu vào chứa chuỗi khai thác phức tạp: chỉ cần **hai tài khoản tổng hợp và một đơn hàng không thuộc tài khoản đang gọi** để kiểm chứng hành vi.

Sửa lỗi bằng cách khiến nhánh từ chối **kết thúc rõ ràng**:

```js
async function getOrder(req, res) {
  if (!req.user) {
    return res.sendStatus(401);
  }

  const order = await repository.findById(req.params.id);
  if (!order) {
    return res.sendStatus(404);
  }

  if (req.user.role !== 'admin' && order.ownerId !== req.user.id) {
    auditDenied(req.user.id, order.id);
    return res.sendStatus(403);
  }

  return res.json(order);
}
```

Trong code đã sửa, một request thuộc nhánh từ chối không thể đi tiếp tới `res.json(order)` theo **luồng bình thường**. Tuy nhiên, vẫn phải xác minh `req.user` do middleware đáng tin cậy gắn vào, `ownerId` biểu diễn đúng quyền sở hữu và role `admin` có được phép truy cập tài nguyên này hay không. CFG giúp kiểm tra **cấu trúc đường đi**; nó không tự biết quy định nghiệp vụ nào là đúng.

### 3.1. Đọc lần lượt từng đường đi

Với một hàm nhạy cảm, có thể thực hiện các bước:

1. Xác định **sink**: chỗ trả dữ liệu, ghi database, ghi file, gọi lệnh hệ thống hoặc cập nhật trạng thái.
2. Truy ngược các đường đi trong CFG tới entry. Đặc biệt chú ý `return` sớm, nhánh lỗi và điểm nhập các nhánh.
3. Ghi điều kiện để đi qua mỗi cạnh. Hỏi xem đường đi tới sink có khả thi với đầu vào và trạng thái hợp lệ không.
4. Đánh dấu kiểm tra xác thực, phân quyền và validation. Xác nhận chúng **có tác dụng trên mọi đường đi cần được bảo vệ**.
5. Tạo ca kiểm thử động tương ứng với đường đi nghi ngờ; không khẳng định chắc chắn lỗi chỉ vì một đường đi do công cụ suy ra.

Trong ví dụ trên, ca test quan trọng không phải chỉ là “đã login, GET đơn hàng trả `200`”, mà là “tài khoản A yêu cầu đơn hàng thuộc tài khoản B, API từ chối và không trả dữ liệu B”.

## 4. Các khái niệm giúp đọc CFG sâu hơn

### 4.1. Reachability — khả năng đi tới một điểm mã

Đỉnh `B` **reachable** từ `A` nếu tồn tại đường đi có hướng từ `A` tới `B` trong đồ thị. Với CFG, đây thường là **khả năng theo mô hình**. Một đường đi được kết nối trong đồ thị nhưng yêu cầu hai điều kiện mâu thuẫn có thể không xảy ra trong thực tế; phân tích nhạy đường đi (*path-sensitive*) có thể loại trừ một số trường hợp như vậy.

Ví dụ:

```js
if (value > 10) {
  if (value < 0) {
    dangerousOperation();
  }
}
```

Một CFG không kèm suy luận điều kiện vẫn có đường từ entry tới `dangerousOperation()`, nhưng với `value` là số thông thường, hai điều kiện `value > 10` và `value < 0` không thể đồng thời đúng. Cảnh báo chỉ dựa trên reachability có thể là **false positive** nếu không xét được ràng buộc logic. Trong JavaScript, khi phân tích trường hợp dữ liệu không phải số, còn cần xem quy tắc ép kiểu và kiểu thực tế; ví dụ này giả định giá trị được định kiểu số để minh họa.

### 4.2. Dominator — điểm phải đi qua trước một đỉnh khác

Trong CFG với một entry, đỉnh `D` **dominate** đỉnh `N` nếu mọi đường đi từ entry tới `N` đều đi qua `D`. Nếu một phép kiểm xác thực thực sự dominate điểm trả dữ liệu, nó là dấu hiệu rằng yêu cầu phải qua vị trí kiểm tra trước khi tới sink. Tuy nhiên, **việc một câu lệnh kiểm tra dominate sink không chứng minh nó kiểm tra đúng hoặc từ chối người dùng không hợp lệ**.

Ở ví dụ `getOrder`, điều kiện `if (!req.user)` nằm trên mọi đường bình thường tới `res.json(order)`. Nhưng điều kiện về chủ sở hữu không chặn nhánh thiếu quyền, vì thiếu `return` hoặc `throw` sau `auditDenied`. Kết luận bảo mật cần kiểm tra **tác động của nhánh** chứ không chỉ sự hiện diện của câu lệnh `if`.

### 4.3. Post-dominator và điểm kết thúc

Đỉnh `P` **post-dominate** đỉnh `N` nếu mọi đường đi từ `N` đến exit thích hợp đều đi qua `P` theo mô hình đồ thị. Khái niệm này hữu ích khi đánh giá điểm hợp lưu và hành vi sau một nhánh, nhưng cần cẩn thận với **nhiều loại exit, ngoại lệ, vòng lặp không kết thúc và bất đồng bộ**. Không nên xem post-dominance đơn giản là bằng chứng một thao tác cleanup luôn xảy ra khi có exception hoặc process bị dừng.

### 4.4. Control dependence và dữ liệu

Một câu lệnh phụ thuộc điều khiển vào nhánh khi việc nó có chạy hay không phụ thuộc kết quả nhánh. Chẳng hạn `auditDenied(...)` phụ thuộc điều kiện quyền sở hữu, trong khi `res.json(order)` nằm **sau điểm nhập hai nhánh** nên có thể được gọi dù điều kiện kiểm tra trả đúng hay sai. 

**Control flow** trả lời “câu lệnh nào có thể chạy tiếp?”, còn **data flow** trả lời “giá trị nào có thể đến vị trí này?”. Cần cả hai để giải thích nhiều lỗi bảo mật. Một luồng điều khiển hợp lệ chưa nói dữ liệu được xử lý an toàn; một giá trị đi từ input đến SQL chưa đủ kết luận injection nếu nó đã được tham số hóa đúng cách.

## 5. Vòng lặp, ngoại lệ và bất đồng bộ làm phân tích khó hơn ra sao?

### 5.1. Vòng lặp và điểm bất động (*fixed point*)

CFG cho vòng lặp có cạnh quay lại, nên có vô số **lần thực thi** có thể xảy ra dù đồ thị hữu hạn. Công cụ phân tích tĩnh thường tính dần thông tin trạng thái qua vòng lặp đến khi kết quả ổn định theo mô hình trừu tượng, thay vì chạy mọi số lần lặp.

```js
for (const item of items) {
  if (!item.approved) continue;
  processApprovedItem(item);
}
```

Nhánh `continue` làm code xử lý chỉ chạy cho item thỏa điều kiện ở **lượt lặp hiện tại**. Khi review, cần kiểm tra `processApprovedItem` có thực sự được bảo vệ đúng tiêu chí hay chỉ được bảo vệ bởi một biến có thể bị giả mạo. Nếu có thao tác cập nhật **ngoài** vòng lặp, điều kiện kiểm tra từng item có thể không áp dụng cho thao tác đó.

### 5.2. `try/catch/finally` và luồng ngoại lệ

```js
async function updateOrder(orderId, input) {
  const lock = await acquireLock(orderId);
  try {
    await validateAndUpdate(orderId, input);
  } finally {
    await lock.release();
  }
}
```

Ở luồng bình thường và khi lỗi đi qua `finally` theo ngữ nghĩa ngôn ngữ, lệnh giải phóng lock được thực thi. Nhưng không thể suy ra từ đó lock chắc chắn được giải phóng trong mọi tình huống: process bị dừng, lỗi khi tạo lock, lỗi trong `release()` hoặc sự cố hạ tầng vẫn có thể ảnh hưởng. Phân tích chỉ theo cạnh bình thường có thể bỏ sót `throw` và xử lý trong `catch`, khiến kết luận bảo mật thiếu chính xác.

### 5.3. Callback và `async/await`

Trong JavaScript, một hàm có thể được truyền làm callback, gọi trong middleware hoặc thực thi sau Promise. Ví dụ:

```js
router.get('/orders/:id', authenticate, getOrder);
```

Ứng dụng không có dòng code trực tiếp `getOrder(req, res)` trong module đăng ký route; framework gọi callback khi request phù hợp. CFG của `getOrder` mô tả luồng **bên trong handler**, nhưng để chứng minh mọi request đều qua `authenticate`, công cụ phân tích phải hiểu ngữ nghĩa router/middleware hoặc người kiểm thử phải kiểm tra cấu hình runtime. Việc thấy `authenticate` trong cùng một dòng đăng ký route chưa thay thế ca kiểm thử xác thực.

## 6. Đồ thị lời gọi (Call Graph) là gì?

**Call graph** mô tả **hàm nào có thể gọi hàm nào**. Với đồ thị hướng, đỉnh đại diện cho hàm/phương thức và cạnh `F → G` cho biết có lời gọi từ `F` tới `G` theo mô hình phân tích. Nếu CFG là bản đồ các nhánh **bên trong một hàm**, call graph là bản đồ quan hệ giữa **các hàm**.

Ví dụ cấu trúc API đọc đơn hàng:

```js
router.get('/orders/:id', authenticate, getOrder);

async function getOrder(req, res) {
  const order = await orderService.load(req.params.id);
  return res.json(order);
}

async function loadOrder(id) {
  return orderRepository.findById(id);
}

async function findById(id) {
  return db.query('SELECT * FROM orders WHERE id = $1', [id]);
}
```

Các hàm `loadOrder` và `findById` trong ví dụ cần được gán vào `orderService` và `orderRepository` tương ứng. Đây là mô phỏng cấu trúc module, không phải tệp JavaScript hoàn chỉnh có thể chạy ngay.

```mermaid
flowchart LR
    R["Express router"] --> A["authenticate middleware"]
    R --> H["getOrder handler"]
    H --> S["orderService.load"]
    S --> Q["orderRepository.findById"]
    Q --> DB["db.query"]
    H --> RESP["res.json"]
```

Đồ thị thể hiện **quan hệ gọi khả dĩ**, không khẳng định thứ tự thực thi hoặc rằng request nào cũng đi qua tất cả nhánh. Hai cạnh từ router tới `authenticate` và `getOrder` biểu diễn mô hình framework điều phối middleware/handler; **không có nghĩa router gọi chúng đồng thời**. Đường gọi còn có thể phụ thuộc vào `next()`, lỗi xác thực, khớp route và cấu hình framework.

### 6.1. Lời gọi trực tiếp, gián tiếp, đệ quy

| Kiểu gọi | Ví dụ | Khó khăn cho phân tích tĩnh |
|---|---|---|
| Trực tiếp | `calculatePrice(order)` | Thường dễ xác định đích gọi |
| Phương thức đối tượng | `service.load(id)` | Cần biết đối tượng `service` thực sự thuộc kiểu/implementation nào |
| Callback/hàm bậc cao | `items.map(validate)` | Hàm được gọi qua thư viện, không nằm ở cú pháp `validate(...)` ngay tại vị trí đăng ký |
| Dynamic dispatch | `handler = handlers[type]; handler(input)` | Đích gọi phụ thuộc giá trị runtime và các hàm được lưu trong bảng |
| Reflection/plugin/module động | Nạp module hoặc hàm theo cấu hình | Công cụ có thể không thấy mọi đích nếu thiếu thông tin runtime |
| Đệ quy | `walk(node)` gọi lại `walk(child)` | Call graph có chu trình; phân tích liên thủ tục cần giới hạn và hội tụ |
| Thư viện/framework | Router gọi middleware hoặc callback | Cần mô hình thư viện, framework và cơ chế đăng ký |

**Call graph tĩnh** thường ước lượng tập các đích gọi có thể có bằng suy luận từ mã. **Call graph động** có thể được thu từ trace thực thi, nhưng chỉ phản ánh những đường đi đã chạy. Đồ thị tĩnh có thể có cạnh **không xảy ra trong lần chạy cụ thể**; đồ thị động có thể **bỏ sót** các nhánh chưa được thử. Cả hai đều cần được hiểu theo phạm vi và cách thu thập.

### 6.2. Ví dụ lời gọi động

```js
const handlers = {
  created: handleCreated,
  cancelled: handleCancelled,
};

function processOrder(order) {
  const handler = handlers[order.status];
  if (!handler) throw new Error('Unsupported status');
  return handler(order);
}
```

Nếu không biết chính xác `order.status`, call graph tĩnh có thể biểu diễn cả hai cạnh `processOrder → handleCreated` và `processOrder → handleCancelled`. Đó là hành vi **thận trọng** với thông tin chưa chắc chắn. Nếu công cụ giả định chỉ có một đích gọi trong khi giá trị runtime có thể chọn đích khác, lỗ hổng trong nhánh còn lại có thể bị bỏ sót (*false negative*).

## 7. Kết hợp CFG và call graph để phân tích liên thủ tục

CFG thường bắt đầu trong phạm vi một hàm; call graph nối các hàm với nhau. Khi cần hiểu dữ liệu hoặc quyền đi qua nhiều lớp `controller → service → repository → database`, công cụ phải phân tích **liên thủ tục** (*interprocedural analysis*). Một mô hình liên thủ tục có thể kết nối điểm gọi, điểm vào hàm được gọi, giá trị tham số và giá trị trả về. Phân tích cũng phải xét việc gọi nhiều lần với **ngữ cảnh khác nhau**.

Ví dụ rủi ro SQL Injection trải qua ba hàm:

```js
// HTTP handler: nguồn dữ liệu không tin cậy.
async function getUser(req, res) {
  const result = await userService.findUser(req.query.id);
  return res.json(result.rows);
}

// Service chuyển tiếp input.
const userService = {
  findUser(id) {
    return userRepository.loadById(id);
  },
};

// Repository: ví dụ cố ý không an toàn.
const userRepository = {
  loadById(id) {
    return db.query(`SELECT id, email FROM users WHERE id = ${id}`);
  },
};
```

Để phát hiện rủi ro, công cụ cần kết hợp:

1. **Call graph:** `getUser → userService.findUser → userRepository.loadById → db.query`.
2. **Data flow:** giá trị từ `req.query.id` truyền vào tham số `id` qua hai lời gọi; cuối cùng được chèn vào template literal dùng tạo SQL.
3. **Control flow:** xét các nhánh kiểm tra hoặc đường thoát sớm ở từng hàm. Trong ví dụ, không có bước nào tách dữ liệu khỏi cú pháp SQL.
4. **Mô hình source/sink:** `req.query.id` là dữ liệu do người gọi có thể tác động; câu truy vấn xây bằng ghép chuỗi đưa vào `db.query` là điểm nguy hiểm cần rà soát.

```mermaid
flowchart LR
    SRC["HTTP query: req.query.id"] --> C["getUser"]
    C --> S["userService.findUser(id)"]
    S --> R["userRepository.loadById(id)"]
    R --> SQL["Tạo SQL bằng ghép chuỗi"]
    SQL --> SINK["db.query(sql)"]
```

**Lưu ý:** sơ đồ trên mô tả **luồng dữ liệu qua các lời gọi**, không phải chỉ call graph. Call graph tự nó không mang đủ thông tin về giá trị đối số và không chứng minh một input nguy hiểm thực sự đến sink. Ngay cả khi công cụ báo đường đi source–sink, người phân tích vẫn phải kiểm tra sanitizer, kiểu dữ liệu, điều kiện runtime và API thư viện thực tế.

### 7.1. Sửa nguyên nhân gốc bằng tham số hóa

Với driver PostgreSQL hỗ trợ placeholder `$1`, sửa repository thành:

```js
const userRepository = {
  loadById(id) {
    return db.query(
      'SELECT id, email FROM users WHERE id = $1',
      [id]
    );
  },
};
```

Ở đây, `id` đi qua lời gọi liên thủ tục nhưng được truyền làm **tham số truy vấn** thay vì một phần của cú pháp SQL. API vẫn cần validation kiểu, quyền truy cập tài khoản và xử lý lỗi theo hợp đồng. Nếu thư viện hoặc wrapper không thực hiện tham số hóa như giả định, phải xem cách triển khai thật. SAST có thể ngừng báo cảnh báo sau khi sửa, nhưng quyết định “đã khắc phục” nên dựa vào code review, test và phân tích lại.

### 7.2. Một vài đặc tính phân tích ảnh hưởng kết quả

| Đặc tính | Cách hiểu | Đánh đổi thường gặp |
|---|---|---|
| **Flow-sensitive** | Phân biệt trạng thái dữ liệu trước/sau từng lệnh | Tốn chi phí hơn phân tích bỏ qua thứ tự |
| **Path-sensitive** | Cân nhắc điều kiện của các nhánh khác nhau | Giảm đường đi giả nhưng dễ bùng nổ số trường hợp |
| **Context-sensitive** | Phân biệt các ngữ cảnh gọi cùng một hàm | Chính xác hơn, chi phí phân tích cao hơn |
| **Field-sensitive** | Phân biệt dữ liệu ở các trường đối tượng khác nhau | Hữu ích với mã dùng object/struct phức tạp |
| **Points-to/alias analysis** | Ước lượng biến/tham chiếu có thể trỏ cùng đối tượng | Cần thiết cho lời gọi động và giá trị thay đổi qua alias |
| **Function summary** | Tóm tắt tác dụng của hàm mà không phân tích lại toàn bộ mỗi lần | Tăng tốc, phụ thuộc chất lượng mô hình hàm/thư viện |

Ví dụ, nếu `sanitize()` chỉ được gọi ở nhánh `if (isTrusted)`, phân tích bỏ qua đường đi có thể đánh đồng giá trị đã xử lý và chưa xử lý. Ngược lại, phân tích quá thận trọng có thể báo một đường đi bất khả thi. Không phải công cụ SAST nào cũng hỗ trợ tất cả các đặc tính này cho mọi ngôn ngữ và framework.

## 8. Khi nào CFG và call graph dẫn đến cảnh báo sai hoặc bỏ sót?

### 8.1. False positive: đồ thị cho phép đường đi chưa chắc khả thi

Một cảnh báo SAST có thể xuất phát từ **điểm gọi được ước lượng quá rộng**, nhánh mâu thuẫn điều kiện, mô hình chưa hiểu sanitizer, hoặc wrapper thư viện đã thực hiện kiểm soát phù hợp. Ví dụ call graph coi một interface có thể gọi mọi implementation, trong khi cấu hình triển khai chỉ tạo implementation an toàn. Để đóng cảnh báo sai cần chứng minh **cấu hình, đường gọi, dữ liệu và giả định của công cụ**, chứ không chỉ ghi “không tái hiện được”.

### 8.2. False negative: mô hình thiếu cạnh hoặc thiếu source/sink

SAST có thể bỏ sót lỗi nếu lời gọi qua reflection, callback, code sinh động, thư viện không có model, quy tắc chưa bao phủ hoặc dòng dữ liệu được truyền qua cơ chế công cụ không hiểu. Một CFG chỉ xây trên nhánh bình thường có thể không thấy xử lý trong `catch` hoặc nhánh bất đồng bộ. Vì vậy, **không có cảnh báo không phải bằng chứng mọi đường đi an toàn**.

### 8.3. Vấn đề nằm trong dữ liệu hoặc quyền nghiệp vụ

Một công cụ có thể thấy code gọi `authorize(order, user)` trước khi trả dữ liệu mà không biết hàm `authorize` có thực hiện chính sách “chủ đơn hoặc admin được quyền xem” hay không. Cần **unit/integration test với người dùng, role và tài nguyên tổng hợp** để kiểm chứng. Với phân quyền nhiều tenant, phải thử ít nhất hai tenant theo phạm vi. DAST có thể đưa bằng chứng hành vi runtime, còn việc kiểm tra nguyên nhân trong mã vẫn phụ thuộc vào review và phân tích tĩnh.

## 9. Đọc kết quả Semgrep và CodeQL liên quan tới luồng chương trình

### 9.1. Semgrep

**Semgrep** hỗ trợ kiểm tra mẫu cú pháp và, với quy tắc/cấu hình phù hợp, phân tích luồng dữ liệu. Trong một repository đã cài CLI, có thể tạo báo cáo JSON bằng lệnh minh họa:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

`--config auto` chọn cấu hình tự động và **không bảo đảm** có quy tắc kiểm tra mọi CFG, call graph, injection hay phân quyền của dự án. Trong CI, nên quản lý phiên bản, bộ quy tắc và phạm vi quét để kết quả có thể tái hiện. Khi đọc cảnh báo, ghi nhận **rule ID, file, dòng mã, ngữ cảnh pattern, độ tin cậy (nếu có), loại source/sink và gợi ý khắc phục**. Một quy tắc đơn giản có thể chỉ phát hiện mẫu `db.query` dùng template literal; không nên trình bày nó như bằng chứng đã chạy phân tích liên thủ tục đầy đủ.

### 9.2. CodeQL

**CodeQL** có mô hình mã và ngôn ngữ truy vấn cho nhiều bài toán tĩnh, bao gồm control flow và data flow theo thư viện/ngôn ngữ được hỗ trợ. Kết quả của các truy vấn liên quan đến luồng dữ liệu có thể hiển thị **chuỗi bước từ source đến sink** để người đọc lần theo các lời gọi. Trong GitHub code scanning, cảnh báo có thể gắn commit, vị trí và trạng thái triage.

Quy trình khái niệm của một job CodeQL:

```text
Checkout đúng commit
    → thiết lập môi trường và ngôn ngữ cần phân tích
    → tạo/trích xuất database CodeQL phù hợp
    → chạy bộ truy vấn bảo mật đã chọn
    → thu SARIF / cảnh báo cùng đường đi dữ liệu
    → triage → sửa → phân tích lại
```

Nếu tích hợp qua GitHub Actions, cần chọn phiên bản `github/codeql-action` đang được hỗ trợ, ngôn ngữ và cách build phù hợp tại thời điểm triển khai. Không mặc định rằng CodeQL sẽ tự hiểu mọi reflection, callback hay framework; chất lượng kết quả phụ thuộc model và query. Với các đường đi liên thủ tục, hãy kiểm tra từng bước truyền đối số, giá trị trả về, hàm wrapper và điều kiện chặn, thay vì chỉ nhìn dòng sink được gạch chân.

### 9.3. Cách đọc một cảnh báo theo đường đi

| Thông tin | Câu hỏi nên đặt |
|---|---|
| Entry point | Request, event, job hay API công khai nào có thể kích hoạt luồng? |
| Source | Giá trị nào không đáng tin? Có thực sự do người dùng/đối tác kiểm soát? |
| Nhánh CFG | Điều kiện nào cần đúng để tới sink? Có đường đi nào không khả thi? |
| Call graph | Các hàm trung gian, callback, adapter và thư viện nào tham gia? |
| Data flow | Dữ liệu đi qua tham số/return/field nào? Có được thay đổi hay làm sạch? |
| Guard/sanitizer | Kiểm tra có tác dụng trên **mọi đường đi cần bảo vệ**? Có dùng cơ chế đúng với sink? |
| Sink/impact | Thao tác nhạy cảm gì được thực hiện và với quyền/dữ liệu nào? |
| Runtime evidence | Có test hoặc DAST xác nhận hành vi trong staging không? |
| Decision | Sửa, đánh dấu chưa đủ bằng chứng, hay false positive có lý do? |

**Không đồng nhất “đã tìm thấy đường đi” với “đã chứng minh khai thác được”.** Đường đi tĩnh giúp xây giả thuyết lỗi; kiểm thử động, review mã và xác minh cấu hình giúp đánh giá ảnh hưởng thực tế.

## 10. Bổ sung kiểm chứng động bằng DAST và integration test

**DAST** kiểm tra ứng dụng đã chạy thông qua HTTP/API. Với ví dụ bypass phân quyền ở phần 3, một kịch bản kiểm thử có hai tài khoản tổng hợp có thể xác minh được kết quả mong đợi:

```gherkin
Feature: Kiểm soát quyền đọc đơn hàng

  Scenario: Chủ đơn hàng được đọc tài nguyên của mình
    Given A đã đăng nhập và sở hữu orderA trên staging
    When A gửi GET /api/orders/orderA
    Then API trả 200 với dữ liệu được phép của orderA

  Scenario: Khách hàng không được đọc đơn của người khác
    Given A và B là hai tài khoản khác nhau
    And B sở hữu orderB
    When A gửi GET /api/orders/orderB
    Then API từ chối theo hợp đồng phân quyền
    And phản hồi không chứa dữ liệu riêng tư của orderB
    And orderB không bị thay đổi
```

Một cách triển khai pseudocode:

```python
def test_cannot_read_foreign_order(api_client, fixture):
    token_a = fixture.token_for("customer-a")
    order_b = fixture.order_for("customer-b")

    response = api_client.get(
        f"/api/orders/{order_b.id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )

    assert response.status_code in (403, 404)  # Theo hợp đồng thực tế
    assert order_b.private_marker not in response.text
```

Đây là pseudocode; `api_client` và `fixture` phải được dự án cung cấp. Trong một ca test thật, chọn **một** mã trạng thái theo hợp đồng API, so khớp toàn bộ trường nhạy cảm và kiểm tra trạng thái dữ liệu. Với HTTP client, việc API trả `403` cho A/B là bằng chứng hành vi của **phiên bản staging đang chạy**; nó không tự bảo đảm tất cả các nhánh và endpoint khác đều an toàn.

**OWASP ZAP** hữu ích cho một số vấn đề ứng dụng web và API, nhưng một lượt ZAP Baseline không tự hiểu ma trận quyền sở hữu đơn hàng. Cần cấu hình account, context, endpoint và kịch bản riêng cho các kiểm thử có xác thực. Chạy quét trong **môi trường được phép**, dùng dữ liệu tổng hợp, giới hạn tải và làm sạch request/response có thể chứa token. DAST bổ sung bằng chứng về hành vi của các đường đã được thực thi; nó không thay thế việc đọc CFG/call graph để tìm các nhánh chưa được thử.

## 11. Đưa kiểm tra liên quan CFG/call graph vào CI/CD

Mỗi lớp kiểm tra nên trả lời một câu hỏi cụ thể và lưu bằng chứng:

| Điểm trong pipeline | Phép kiểm | Bằng chứng/kết quả cần lưu |
|---|---|---|
| Lập trình hoặc pull request | Semgrep theo bộ quy tắc codebase; review guard trước sink | File/dòng, rule, commit, phát hiện mới cần triage |
| Phân tích chuyên sâu trên main hoặc theo lịch | CodeQL với query về source–sink/call path phù hợp | SARIF, call/data-flow path, phiên bản database/query |
| Unit test | Kiểm tra các nhánh `if`, `return`, exception trong hàm nhạy cảm | Test result theo case ID; ca bị từ chối và ca được cho phép |
| Integration test trên staging | Nhiều tài khoản/tenant/role cho các endpoint có dữ liệu riêng tư | HTTP response, trạng thái dữ liệu, build/fixture version |
| DAST staging | ZAP/HTTP test theo phạm vi, account và giới hạn cho phép | Báo cáo động, URL, cấu hình, trạng thái xử lý cảnh báo |
| Release gate | Đối chiếu những phát hiện đã xác minh và ca test bắt buộc | PASS/FAIL/BLOCKED/NEEDS_REVIEW, owner, ngoại lệ có thời hạn |

```mermaid
flowchart TD
    A["PR / commit"] --> B["Semgrep: rules trên mã thay đổi"]
    B --> C["Review các nhánh nguy hiểm"]
    C --> D{"Có lỗi đã xác minh?"}
    D -- Có --> E["Sửa mã và thêm regression test"]
    E --> A
    D -- Không --> F["Build và integration tests"]
    F --> G["Deploy staging với dữ liệu tổng hợp"]
    G --> H["DAST + test phân quyền theo role"]
    H --> I["CodeQL/truy vết sâu và triage"]
    I --> J{"Đủ bằng chứng theo chính sách?"}
    J -- Không --> E
    J -- Có --> K["Đánh giá phát hành"]
```

Quy tắc chặn phải minh bạch: **không để một phát hiện mới có mức rủi ro cao đã xác minh đi qua**, nhưng cũng không chặn vô thời hạn chỉ vì một cảnh báo chưa có bằng chứng hoặc xuất phát từ đường đi không khả thi. Với kết quả chưa xác minh, cần owner và thời hạn triage. Với test bị lỗi môi trường/thiếu dữ liệu, ghi `BLOCKED` thay vì gắn `PASS`. Ngoại lệ chấp nhận rủi ro phải có phạm vi, người phê duyệt, lý do và thời hạn.

Để tránh *false green*, pipeline cần lưu **commit SHA, phiên bản công cụ, rule/query pack, cấu hình build, nhánh/endpoint được kiểm thử, phiên bản fixture, các test bị bỏ qua và lý do**. Nếu báo cáo chứa request/response HTTP, hãy che token, cookie và dữ liệu nhạy cảm trước khi lưu artifact hoặc chia sẻ cho người triage.

## 12. Bài thực hành: dựng đồ thị và xác minh cảnh báo

Đọc hàm mô phỏng xử lý thay đổi trạng thái đơn hàng dưới đây:

```js
async function changeStatus(req, res) {
  if (!req.user) return res.sendStatus(401);

  const order = await orderService.load(req.params.id);
  if (!order) return res.sendStatus(404);

  if (order.ownerId !== req.user.id && req.user.role !== 'admin') {
    auditDenied(req.user.id, order.id);
  }

  await orderService.setStatus(order.id, req.body.status);
  return res.sendStatus(204);
}
```

**Nhiệm vụ:**

1. Liệt kê các nhánh từ entry tới lời gọi `orderService.setStatus(...)`; chỉ ra đường đi từ chối chưa kết thúc.
2. Vẽ call graph ở mức hàm với `changeStatus`, `orderService.load`, `auditDenied` và `orderService.setStatus`.
3. Xác định **source** là `req.params.id` và `req.body.status`; phân biệt việc những giá trị này đi vào service với việc chúng có thể gây SQL Injection hoặc cập nhật trạng thái trái phép. Chỉ call graph chưa đủ trả lời hai câu hỏi đó.
4. Đề xuất thay đổi code để nhánh không có quyền dừng trước khi cập nhật; bổ sung test cho khách A sửa đơn B và test cho trạng thái đơn không hợp lệ.
5. Xây một kịch bản DAST/API test trên staging với **dữ liệu tổng hợp**, nêu rõ điều kiện thành công và bằng chứng cần lưu.

**Gợi ý giải:** nhánh `order.ownerId !== req.user.id && req.user.role !== 'admin'` đang ghi audit rồi vẫn cho phép `setStatus`. Thêm `return res.sendStatus(403)` tại nhánh từ chối, sau đó kiểm tra trạng thái được phép đổi theo chính sách nghiệp vụ trước khi gọi `setStatus`. Đối với thao tác cập nhật, không chỉ kiểm tra HTTP status: phải đối chiếu **trạng thái đơn trước/sau** để xác nhận người thiếu quyền không thay đổi dữ liệu. Nếu `setStatus` nhận trạng thái chưa được kiểm tra hoặc tạo SQL động, cần đánh giá tiếp data flow và cách truy vấn; kết luận đó **không thể rút ra chỉ từ sơ đồ lời gọi**.

## 13. Checklist phân tích một phát hiện SAST

- [ ] Xác định **entry point**, **sink** và hành vi cần bảo vệ.
- [ ] Dựng CFG hoặc đọc nhánh liên quan: `if/else`, `return`, `throw`, loop và xử lý lỗi.
- [ ] Kiểm tra mọi đường đi có thể đến sink; đánh dấu điều kiện, guard và điểm hợp lưu.
- [ ] Xác nhận lời gọi có thể qua controller, service, repository, callback hoặc framework middleware.
- [ ] Phân biệt **call graph** với **data-flow path**; kiểm tra đối số, return và sanitizer nếu kết luận phụ thuộc dữ liệu.
- [ ] Xem các đường đi có thực sự khả thi hay bị ràng buộc điều kiện mâu thuẫn.
- [ ] Đánh giá việc công cụ có mô hình được ngoại lệ, bất đồng bộ, thư viện và dynamic dispatch không.
- [ ] Đọc đầy đủ rule ID, vị trí, version, source/sink và điều kiện của cảnh báo Semgrep/CodeQL.
- [ ] Tạo ca test động phù hợp với rủi ro; dùng tài khoản/dữ liệu tổng hợp và staging có phạm vi được phép.
- [ ] Lưu kết quả triage, lý do false positive, commit sửa và regression test; không tắt rule một cách thiếu kiểm soát.
- [ ] Đưa kết quả có bằng chứng vào CI/CD với cơ chế `PASS/FAIL/BLOCKED/NEEDS_REVIEW` rõ ràng.

## 14. Tổng kết

**CFG** cho biết những nhánh và điểm kết thúc một hàm có thể đi qua; **call graph** cho biết quan hệ gọi giữa các hàm. Khi nối chúng với **data flow**, SAST có thể phát hiện những vấn đề như kiểm tra quyền không chặn được đường đi tới thao tác nhạy cảm, hoặc dữ liệu từ request chảy qua nhiều lớp tới câu SQL không tham số hóa. Những mô hình này luôn có giới hạn vì mã động, thư viện, điều kiện runtime và bài toán nghiệp vụ phức tạp.

Trong **DEVSECOPS_SAST_DAST**, người học cần dùng **Semgrep/CodeQL** để đặt giả thuyết dựa trên mã, đọc và xác minh từng đường đi, dùng **ZAP cùng kiểm thử API** để kiểm chứng hành vi đã triển khai, rồi ghi nhận kết quả và kiểm thử hồi quy trong CI/CD. Hiểu CFG và call graph giúp đưa ra kết luận có căn cứ hơn, vừa xử lý cảnh báo sai hợp lý vừa giảm nguy cơ bỏ sót lỗi bảo mật thực sự.
