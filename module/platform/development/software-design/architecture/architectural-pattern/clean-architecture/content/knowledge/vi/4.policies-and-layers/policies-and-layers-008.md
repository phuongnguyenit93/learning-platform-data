# Lập bảng sở hữu trách nhiệm để tránh logic bị đặt sai tầng

Trong **Clean Architecture**, việc vẽ đủ vòng tròn *entity – use case – interface adapter – framework* chưa bảo đảm mã nguồn được phân chia đúng. Một controller vẫn có thể tính chiết khấu, một repository vẫn có thể quyết định ai được hủy đơn, hoặc một use case vẫn có thể chứa truy vấn SQL. Vấn đề gốc là **chưa xác định rõ ai sở hữu từng quyết định và vì sao quyết định ấy phải đặt ở đó**.

**Bảng sở hữu trách nhiệm** (*responsibility ownership matrix*) là công cụ biến các yêu cầu và quyết định trong một luồng nghiệp vụ thành danh sách có thể kiểm tra: quyết định nào thuộc domain, use case, port, adapter, hạ tầng; ai có thẩm quyền thay đổi quy tắc; thành phần nào thực thi; và kiểm thử nào chứng minh việc phân chia hợp lý.

Bài này thuộc phần **Chính sách và tầng** của Clean Architecture. Mục tiêu là giúp người học giữ chính sách nghiệp vụ độc lập với giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời sử dụng bảng trách nhiệm khi thiết kế entity, use case, boundary, adapter, composition root và khi tái cấu trúc hệ thống.

Sau bài học, bạn có thể:

- Phân biệt **sở hữu quyết định**, **thực thi cơ chế** và **chịu trách nhiệm về vận hành**.
- Lập bảng trách nhiệm từ một use case thực tế, điền các trường chính và giải thích tiêu chí phân tầng.
- Xác định phần việc nằm trong domain, application, boundary, adapter và composition root.
- Xử lý các trường hợp dễ nhầm: validation, authorization, transaction, idempotency, logging và xử lý lỗi.
- Dùng bảng để phát hiện logic nằm sai tầng, thiết kế refactor từng bước và lập kế hoạch kiểm thử phụ thuộc.

## 1. Vì sao cần bảng sở hữu trách nhiệm?

Giả sử một hệ thống bán hàng có API hủy đơn. Controller thực hiện tuần tự:

1. Đọc token, tìm khách hàng.
2. Truy vấn đơn hàng trực tiếp qua ORM.
3. Kiểm tra người yêu cầu có phải chủ đơn.
4. Kiểm tra trạng thái đơn có cho phép hủy không.
5. Cập nhật database, ghi log và trả JSON.

Luồng trên có thể chạy đúng hôm nay. Nhưng khi bổ sung chức năng hủy đơn qua ứng dụng chăm sóc khách hàng, quy tắc về quyền hủy và trạng thái dễ bị viết lại ở controller thứ hai. Khi chuyển ORM, controller cũng phải đổi. Khi chính sách hủy thay đổi, người bảo trì khó xác định tất cả nơi cần sửa.

Không thể khắc phục bằng cách đổi tên controller thành `CancelOrderService` rồi giữ nguyên toàn bộ logic. Cần xác định rõ **mỗi quyết định do thành phần nào làm nguồn sự thật (*source of truth*)**, và thành phần nào chỉ chuyển đổi hoặc thực thi nó.

Bảng trách nhiệm hỗ trợ ba câu hỏi trước khi viết mã:

1. **Quyết định này xuất phát từ điều gì?** Quy tắc kinh doanh, quy trình ứng dụng, giao thức, công nghệ hay yêu cầu vận hành?
2. **Ai được thay đổi nó và thay đổi vì lý do nào?** Bộ phận nghiệp vụ, chủ sở hữu use case, nhóm API, nhóm dữ liệu hay vận hành?
3. **Thành phần nào phải biết và kiểm thử quyết định?** Chỗ chứa chính sách, hợp đồng port, adapter hay điểm lắp ghép?

> **Nguyên tắc:** Một quyết định nên có một nơi sở hữu ngữ nghĩa rõ ràng, dù nhiều nơi có thể thực thi các biện pháp bảo vệ bổ sung. “Một nơi sở hữu” không có nghĩa mọi kiểm tra chỉ được thực hiện một lần.

## 2. Phân biệt bốn khái niệm trước khi điền bảng

| Khái niệm | Câu hỏi cần trả lời | Ví dụ với hủy đơn |
| --- | --- | --- |
| **Chủ sở hữu quyết định nghiệp vụ** | Ai xác định điều kiện đúng/sai của quy tắc? | Bộ phận vận hành đơn hàng quyết định trạng thái nào được hủy. |
| **Chủ sở hữu trong mã nguồn** | Thành phần nào lưu giữ và kiểm soát quy tắc? | Entity `Order` giữ bất biến chuyển trạng thái; use case `CancelOrder` điều phối yêu cầu. |
| **Thành phần thực thi cơ chế** | Công nghệ hoặc adapter nào biến quyết định thành hành động? | SQL adapter ghi trạng thái mới, HTTP adapter trả mã phản hồi. |
| **Người/nhóm chịu trách nhiệm triển khai** | Ai duy trì, review và vận hành mã cụ thể? | Nhóm phát triển ứng dụng hoặc nhóm hạ tầng tương ứng. |

Ở đây **“owner” trong bảng kiến trúc** chủ yếu là thành phần *sở hữu logic và lý do thay đổi*, không nhất thiết là tên một cá nhân. Nhóm nghiệp vụ sở hữu ý nghĩa của quy tắc; lớp hoặc module trong mã sở hữu cách biểu diễn quy tắc đó. Hai góc nhìn này nên được ghi rõ, tránh nhầm với bảng RACI về phân công nhân sự.

### 2.1. Chính sách khác cơ chế

**Chính sách (*policy*)** trả lời “khi nào, có được hay không, kết quả hợp lệ là gì?”. **Cơ chế (*mechanism*)** trả lời “làm bằng công nghệ, giao thức hoặc công cụ nào?”.

| Chính sách | Cơ chế tương ứng |
| --- | --- |
| Chỉ chủ đơn hoặc nhân viên hỗ trợ có quyền phù hợp được hủy đơn. | Middleware xác thực token, lấy danh tính và quyền từ nhà cung cấp định danh. |
| Không được hủy đơn đã giao cho đơn vị vận chuyển. | ORM đọc/cập nhật cột `status` của bảng đơn hàng. |
| Hủy đơn thành công phải được lưu bền vững. | SQL transaction, chỉ mục, câu lệnh `UPDATE`, optimistic locking. |
| Khách cần biết yêu cầu hủy đã thành công hay bị từ chối. | HTTP status, JSON body, giao diện người dùng. |

Chi tiết kỹ thuật có thể là yêu cầu cực kỳ quan trọng về bảo mật, độ bền, hiệu năng hoặc khả năng quan sát. Gọi chúng là “cơ chế” không đồng nghĩa được phép bỏ qua. Điều cần tránh là để API của công nghệ quyết định hình dạng và vị trí của chính sách nghiệp vụ.

### 2.2. Phân tầng theo lý do thay đổi

| Tầng / thành phần | Sở hữu nội dung chính | Không nên sở hữu |
| --- | --- | --- |
| **Entity, value object, domain service** | Bất biến, phép tính, chuyển trạng thái và quy tắc có ý nghĩa ổn định trong miền nghiệp vụ. | HTTP request, SQL, ORM, đối tượng của framework. |
| **Use case / application service** | Mục tiêu ứng dụng, thứ tự điều phối, điều kiện quyền truy cập ở cấp use case, yêu cầu nhất quán và kết quả đầu ra. | Câu SQL cụ thể, định dạng phản hồi HTTP, SDK của bên thứ ba. |
| **Boundary / port** | Hợp đồng diễn đạt nhu cầu giao tiếp của phần trong. | API chi tiết của ORM hoặc framework được sao chép nguyên xi. |
| **Input adapter / controller** | Đọc giao thức, xác thực định dạng, chuyển dữ liệu vào use case, ánh xạ lỗi/đầu ra ra giao thức. | Chính sách hủy đơn, tính phí, bất biến của entity. |
| **Output adapter / repository implementation** | Ánh xạ dữ liệu, gọi database, dịch vụ ngoài, bảo đảm cơ chế theo hợp đồng port. | Tự ý tạo thêm điều kiện nghiệp vụ mà use case/domain không biết. |
| **Composition root** | Khởi tạo, cấu hình và lắp ghép port với adapter, quản lý vòng đời dependency. | Quy tắc quyết định đơn có được hủy hay không. |

Đây là **quy tắc định hướng**, không phải mệnh lệnh “mỗi chức năng một lớp”. Một quyết định có thể cần phối hợp nhiều tầng, nhưng phải xác định thành phần giữ ý nghĩa của quyết định.

## 3. Mẫu bảng sở hữu trách nhiệm có thể dùng ngay

Đối với mỗi use case hoặc luồng nghiệp vụ, tạo một dòng cho **mỗi quyết định hoặc trách nhiệm có lý do thay đổi riêng**.

| Cột | Nội dung cần ghi | Câu hỏi kiểm tra |
| --- | --- | --- |
| **ID** | Mã ổn định, ví dụ `CANCEL-03`. | Có thể trỏ chính xác đến quyết định trong review và kiểm thử không? |
| **Quyết định / trách nhiệm** | Mệnh đề cụ thể, có thể kiểm chứng. | Có đang gộp nhiều chính sách hoặc nhiều cơ chế vào một dòng không? |
| **Nguồn thay đổi** | Chính sách nghiệp vụ, quy trình use case, hợp đồng API, công nghệ lưu trữ, bảo mật/vận hành. | Ai và vì sao sẽ yêu cầu sửa? |
| **Owner chính trong kiến trúc** | Entity, domain service, use case, port, adapter, composition root... | Chỉ rõ một nơi chịu trách nhiệm về ý nghĩa quyết định chưa? |
| **Nơi thực hiện / cộng tác** | Lớp gọi, adapter, database constraint, presenter hoặc service liên quan. | Ranh giới và chiều phụ thuộc có rõ ràng không? |
| **Hợp đồng / dữ liệu đi qua biên** | Input/output DTO, kiểu miền, port, lỗi có ý nghĩa. | Có làm rò rỉ HTTP/ORM/SDK vào trong không? |
| **Bằng chứng kiểm thử** | Unit, integration, architecture test; tên trường hợp cụ thể. | Kiểm thử nào sẽ thất bại nếu quyết định bị làm sai? |

Có thể thêm cột **người duyệt quy tắc**, **tần suất thay đổi**, **rủi ro**, **trạng thái refactor** khi phục vụ dự án lớn. Tránh thêm quá nhiều cột khiến nhóm không còn cập nhật bảng.

### Mẫu trống để sao chép

~~~markdown
| ID | Quyết định / trách nhiệm | Nguồn thay đổi | Owner chính |
| --- | --- | --- | --- |
| UC-01 | ... | Nghiệp vụ / Use case / Giao thức / Hạ tầng | ... |

| ID | Nơi thực hiện / cộng tác | Hợp đồng qua biên | Kiểm thử xác nhận |
| --- | --- | --- | --- |
| UC-01 | ... | ... | ... |
~~~

Tách bảng thành hai phần trong tài liệu lớn giúp tránh cột quá rộng; cùng một **ID** liên kết hai phần. Khi dùng một bảng duy nhất trong công cụ quản lý công việc, có thể giữ đủ bảy cột.

## 4. Quy trình lập bảng từ một yêu cầu thực tế

### Bước 1 — Chọn một luồng có điểm bắt đầu và kết quả rõ ràng

Ví dụ: “Khách hàng yêu cầu hủy đơn hàng; hệ thống kiểm tra điều kiện, ghi trạng thái mới và phản hồi”.

Đặt phạm vi đủ nhỏ để có thể liệt kê quyết định nhưng đủ trọn vẹn để thấy các ranh giới. Với một hệ thống lớn, nên lập bảng cho từng use case trước khi tổng hợp các chính sách dùng chung.

### Bước 2 — Liệt kê các quy tắc và thao tác, chưa gán tầng

Viết từng câu dưới dạng có thể kiểm chứng:

- “Người gọi đã được xác thực”.
- “Người gọi là chủ đơn hoặc nhân viên có quyền hủy hộ”.
- “Đơn ở trạng thái `PENDING` hoặc `CONFIRMED` thì mới được hủy”.
- “Hủy thành công phải được lưu bền vững”.
- “Hai yêu cầu đồng thời không được âm thầm ghi đè thay đổi của nhau”.
- “API trả kết quả dễ hiểu cho client”.

Tránh mục mơ hồ như “xử lý đơn hàng” hoặc “validate tất cả”, vì không thể xác định ai sở hữu hay kiểm thử cái gì.

### Bước 3 — Đánh dấu “quyết định” hay “cơ chế”

Hãy thử thay đổi công nghệ mà giữ nguyên nghiệp vụ:

- Nếu chuyển HTTP sang CLI, quy tắc hủy còn đúng không? **Có:** khả năng cao thuộc domain hoặc use case.
- Nếu chuyển PostgreSQL sang một kho dữ liệu khác, điều kiện chuyển trạng thái còn đúng không? **Có:** không nên nằm độc quyền trong SQL adapter.
- Nếu đổi cách mã hóa token nhưng chính sách quyền giữ nguyên, đoạn mã nào thay đổi? **Adapter xác thực.**

Không phải mọi quyết định “không phụ thuộc công nghệ” đều thuộc domain. Chính sách điều phối một mục tiêu ứng dụng thường thuộc use case; bất biến của đối tượng nghiệp vụ thường thuộc entity hoặc domain service.

### Bước 4 — Chọn owner bằng các tiêu chí nhất quán

Đặt lần lượt các câu hỏi:

1. **Quy tắc có cần luôn đúng với một entity, bất kể ai gọi?** Đặt trong entity/value object/domain service.
2. **Quy tắc mô tả điều phối, quyền thực thi hoặc thứ tự công việc của một use case?** Đặt trong application/use case.
3. **Use case cần dữ liệu hoặc hành vi ở bên ngoài?** Định nghĩa port phía trong; adapter phía ngoài hiện thực.
4. **Công việc chỉ đọc/ghi/chuyển đổi giao thức hoặc dữ liệu?** Đặt trong adapter.
5. **Công việc chỉ kết nối các thành phần vào lúc khởi động?** Đặt trong composition root.

Nếu câu trả lời chưa rõ, ghi mục đó là **cần quyết định** và đưa ra ví dụ thay đổi/kiểm thử để phân định. Tránh tự ý để cùng một quy tắc được cập nhật độc lập ở nhiều nơi.

### Bước 5 — Vẽ phụ thuộc và xác định dữ liệu qua biên

Trong Clean Architecture, chiều phụ thuộc của **mã nguồn** hướng vào trong. Vòng trong không import framework, database hoặc adapter. Use case có thể gọi một port để ghi dữ liệu lúc chương trình chạy, nhưng interface của port thuộc phía trong và SQL adapter phụ thuộc vào nó.

~~~mermaid
flowchart TB
  subgraph OUT["Vòng ngoài: adapter / framework"]
    CT["HTTP Controller"]
    DB["SQL Order Adapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    UC["CancelOrder Use Case"]
    PORT["OrderStore Port"]
  end
  subgraph DOM["Domain"]
    ORD["Order Entity"]
  end
  CT --> UC
  UC --> PORT
  UC --> ORD
  DB -. "implements / phụ thuộc" .-> PORT
  ROOT --> CT
  ROOT --> DB
  ROOT --> UC
~~~

Mũi tên trên sơ đồ biểu thị **phụ thuộc mã nguồn**, không phải thứ tự gọi lúc chạy. Composition root ở vòng ngoài được phép biết các thành phần cần lắp ghép. Với input boundary tách riêng, controller sẽ phụ thuộc vào interface đầu vào do application định nghĩa và interactor hiện thực interface đó.

### Bước 6 — Gắn kiểm thử và rà soát các quyết định “chưa có owner”

Mỗi dòng chính sách nên có kiểm thử hành vi; mỗi adapter quan trọng nên có kiểm thử tích hợp; mỗi quy tắc phụ thuộc kiến trúc nên có kiểm tra import/module dependency nếu công cụ dự án cho phép. Một bảng có nhiều dòng không có kiểm thử hoặc không có owner là tín hiệu tốt để ưu tiên refactor.

## 5. Ví dụ đầy đủ: bảng sở hữu trách nhiệm cho hủy đơn hàng

**Giả định nghiệp vụ của ví dụ** (không phải quy tắc chung cho mọi cửa hàng):

- Hệ thống quản lý các đơn **chưa thanh toán**; xử lý hoàn tiền không thuộc phạm vi use case này.
- Đơn ở trạng thái `PENDING` hoặc `CONFIRMED` có thể hủy. Đơn `SHIPPED` hoặc `CANCELED` không thể hủy lần nữa.
- Khách hàng chỉ hủy đơn do mình sở hữu; nhân viên hỗ trợ có quyền phù hợp có thể hủy hộ.
- Cập nhật trạng thái phải chống ghi đè khi có thay đổi đồng thời.
- Hệ thống có thể cung cấp API HTTP và sau này có thêm giao diện cho nhân viên.

### 5.1. Ma trận sở hữu quyết định

| ID | Quyết định hoặc trách nhiệm | Nguồn thay đổi | Owner chính | Nơi thực hiện / cộng tác |
| --- | --- | --- | --- | --- |
| C-01 | Giải mã HTTP request, lấy mã đơn từ đường dẫn. | Giao thức API | **HTTP controller** | HTTP router, request validator. |
| C-02 | Xác thực người gọi và tạo danh tính tin cậy. | Cơ chế bảo mật | **Authentication adapter** | Middleware, identity provider. |
| C-03 | Chỉ chủ đơn hoặc người có quyền hủy hộ được yêu cầu hủy. | Chính sách truy cập nghiệp vụ | **CancelOrder use case** (hoặc domain policy khi được nhiều use case dùng) | Controller chuyển thông tin người gọi đã xác thực. |
| C-04 | Chỉ `PENDING` và `CONFIRMED` chuyển sang `CANCELED`. | Quy tắc vòng đời đơn hàng | **Order entity / domain policy** | Use case gọi hành vi `order.cancel()`. |
| C-05 | Đọc đơn, kiểm tra quyền, yêu cầu hủy, yêu cầu lưu và trả kết quả theo đúng thứ tự. | Quy trình ứng dụng | **CancelOrder use case** | Gọi domain và `OrderStore` port. |
| C-06 | Mô tả nhu cầu đọc và lưu đơn, không phụ thuộc database cụ thể. | Hợp đồng application | **OrderStore port** | `getById`, `saveIfVersion`. |
| C-07 | Ánh xạ bản ghi lưu trữ sang entity và ngược lại. | Công nghệ persistence | **SQL Order adapter** | ORM, SQL, mapping. |
| C-08 | Phát hiện ghi đè khi hai yêu cầu sửa cùng một phiên bản đơn. | Yêu cầu nhất quán dữ liệu | **Use case/port** xác định cam kết; **adapter** thực hiện kiểm tra nguyên tử | Version column, optimistic locking; lỗi cạnh tranh có nghĩa ở application. |
| C-09 | Trả về kết quả hủy theo dữ liệu của application. | Hợp đồng use case | **CancelOrder use case** | Output DTO. |
| C-10 | Ánh xạ kết quả và lỗi thành HTTP `200`, `403`, `404`, `409`. | Giao thức API | **HTTP controller / presenter** | Error mapper, response DTO. |
| C-11 | Ghi metric, trace, log kỹ thuật. | Yêu cầu vận hành | **Observability adapter/infrastructure** | Middleware, tracer, logger; không thay đổi chính sách hủy. |
| C-12 | Khởi tạo repository, use case, controller và gắn dependency. | Cấu hình triển khai | **Composition root** | DI container hoặc cấu hình thủ công. |

**Cách đọc một hàng:** C-04 có owner là domain bởi điều kiện hủy là bất biến của vòng đời đơn, dù SQL adapter cũng cần cập nhật cột `status`. C-08 có **hai phần rõ ràng**: use case/port yêu cầu tính nhất quán, adapter quyết định cách thực hiện; không được gộp toàn bộ chính sách cạnh tranh vào một câu SQL mà không có hợp đồng nào mô tả.

### 5.2. Bảng hợp đồng và bằng chứng kiểm thử

| ID | Hợp đồng / dữ liệu qua biên | Kiểm thử cần có |
| --- | --- | --- |
| C-01, C-02 | HTTP request → `CancelOrderInput`; `AuthenticatedActor` từ cơ chế xác thực. | Adapter test: đường dẫn sai, body sai, thiếu hoặc sai danh tính. |
| C-03 | `AuthenticatedActor` + `Order.customerId`. | Use case test: đúng chủ đơn; người khác; nhân viên có và không có quyền. |
| C-04 | `Order.cancel()` và trạng thái thuộc miền nghiệp vụ. | Domain test: các trạng thái cho phép và bị cấm. |
| C-05, C-06 | `OrderStore`, `CancelOrderInput` và `CancelOrderOutput`. | Use case test: gọi đúng thứ tự; từ chối thì không lưu. |
| C-07, C-08 | `saveIfVersion(order, expectedVersion)`. | Integration test: ánh xạ dữ liệu, hai yêu cầu cạnh tranh, 0 hàng cập nhật. |
| C-09, C-10 | Output DTO / mã lỗi ứng dụng → HTTP response. | Controller/presenter test: `403`, `404`, `409` và phản hồi thành công. |
| C-11, C-12 | Logger/tracer; các port được inject. | Integration/smoke test: khởi tạo được, log không chứa dữ liệu nhạy cảm. |

Hai bảng sử dụng **cùng một bộ ID** để kết nối quyết định với bằng chứng. Khi yêu cầu thay đổi, nhóm có thể rà soát những dòng cùng chịu ảnh hưởng và kiểm thử tương ứng.

## 6. Minh họa mã nguồn sau khi phân trách nhiệm

Mã TypeScript dưới đây tập trung vào cấu trúc phụ thuộc và quy tắc hủy đơn. Các lớp lỗi, nguồn danh tính và cách mapping chi tiết được rút gọn để làm rõ ownership.

### 6.1. Domain giữ quy tắc chuyển trạng thái

~~~ts
// domain/order.ts
export type OrderStatus =
  | "PENDING"
  | "CONFIRMED"
  | "SHIPPED"
  | "CANCELED";

export class OrderNotCancelable extends Error {}

export class Order {
  constructor(
    public readonly id: string,
    public readonly customerId: string,
    private currentStatus: OrderStatus,
    public readonly version: number,
  ) {}

  get status(): OrderStatus {
    return this.currentStatus;
  }

  cancel(): void {
    if (this.currentStatus !== "PENDING" &&
        this.currentStatus !== "CONFIRMED") {
      throw new OrderNotCancelable("Trạng thái đơn không cho phép hủy");
    }
    this.currentStatus = "CANCELED";
  }
}
~~~

Entity không biết HTTP, database hay vai trò người dùng trong hệ thống danh tính. Domain sở hữu quy tắc: trạng thái nào có thể chuyển sang `CANCELED`. Nếu tất cả đường vào đều sử dụng entity này để đổi trạng thái, quy tắc hủy được giữ nhất quán.

### 6.2. Use case sở hữu điều phối và quyền thực hiện

~~~ts
// application/cancel-order.ts
import { Order } from "../domain/order";

export type AuthenticatedActor = Readonly<{
  userId: string;
  canCancelAnyOrder: boolean;
}>;

export type CancelOrderInput = Readonly<{
  orderId: string;
  actor: AuthenticatedActor;
}>;

export type CancelOrderOutput = Readonly<{
  orderId: string;
  status: "CANCELED";
}>;

export interface OrderStore {
  getById(id: string): Promise<Order | null>;
  saveIfVersion(order: Order, expectedVersion: number): Promise<void>;
}

export class OrderNotFound extends Error {}
export class CancelNotAllowed extends Error {}

export class CancelOrder {
  constructor(private readonly store: OrderStore) {}

  async execute(input: CancelOrderInput): Promise<CancelOrderOutput> {
    const order = await this.store.getById(input.orderId);
    if (order === null) throw new OrderNotFound();

    const isOwner = order.customerId === input.actor.userId;
    if (!isOwner && !input.actor.canCancelAnyOrder) {
      throw new CancelNotAllowed();
    }

    const expectedVersion = order.version;
    order.cancel();
    await this.store.saveIfVersion(order, expectedVersion);

    return { orderId: order.id, status: "CANCELED" };
  }
}
~~~

Điểm quan trọng về bảo mật: `AuthenticatedActor` **phải được tạo từ cơ chế xác thực đáng tin cậy** và không được lấy trực tiếp từ body do người gọi tự khai. Input adapter hoặc một auth boundary chịu trách nhiệm cung cấp danh tính đã xác minh. Use case quyết định liệu danh tính đó có được hủy đơn này hay không.

`saveIfVersion` biểu diễn một **yêu cầu của application**: chỉ lưu nếu không có thay đổi cạnh tranh. Use case không cần biết optimistic locking được hiện thực bằng SQL, NoSQL hay một cơ chế khác.

### 6.3. Adapter lưu trữ hiện thực hợp đồng

SQL adapter có thể hiện thực `saveIfVersion` bằng thao tác điều kiện nguyên tử:

~~~sql
UPDATE orders
SET status = :new_status,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version;
~~~

Adapter phải kiểm tra số hàng bị tác động. Nếu không cập nhật được hàng nào, nó cần kiểm tra và chuyển tình huống sang một lỗi cạnh tranh hoặc lỗi không tồn tại phù hợp với hợp đồng application. Trong hệ thống có thể cập nhật nhiều bản ghi/sự kiện cùng lúc, adapter còn cần transaction hoặc cơ chế nhất quán tương ứng.

Không nên đặt điều kiện nghiệp vụ kiểu `status IN ('PENDING', 'CONFIRMED')` **chỉ** trong adapter rồi bỏ quy tắc `Order.cancel()`. SQL constraint có thể được dùng như lớp bảo vệ bổ sung, nhưng domain vẫn phải thể hiện quy tắc để các luồng khác không vô tình vượt qua chính sách.

### 6.4. HTTP adapter chuyển giao thức thành input

~~~ts
// infrastructure/http/cancel-order-route.ts (minh họa)
router.delete("/orders/:id", async (request, response, next) => {
  try {
    const result = await cancelOrder.execute({
      orderId: request.params.id,
      actor: {
        userId: request.auth.userId,
        canCancelAnyOrder: request.auth.permissions.includes("order:cancel:any"),
      },
    });
    response.status(200).json(result);
  } catch (error) {
    next(error);
  }
});
~~~

Đoạn này giả định middleware đã xác thực `request.auth`, request đã được kiểm tra định dạng và error handler ánh xạ lỗi có chủ đích. Controller không chứa điều kiện trạng thái được hủy. Nếu đổi từ HTTP sang CLI, adapter mới vẫn có thể gọi cùng use case.

### 6.5. Kiểm thử quy tắc và biên phụ thuộc

~~~ts
// Các đoạn minh họa, giả định đã import assert và các lớp cần thiết.
const shipped = new Order("o-1", "customer-1", "SHIPPED", 2);
assert.throws(() => shipped.cancel(), OrderNotCancelable);

const pending = new Order("o-2", "customer-1", "PENDING", 1);
pending.cancel();
assert.equal(pending.status, "CANCELED");

const saved: Order[] = [];
const fakeStore: OrderStore = {
  async getById() {
    return new Order("o-3", "customer-1", "PENDING", 1);
  },
  async saveIfVersion(order) {
    saved.push(order);
  },
};

await assert.rejects(
  new CancelOrder(fakeStore).execute({
    orderId: "o-3",
    actor: { userId: "someone-else", canCancelAnyOrder: false },
  }),
  CancelNotAllowed,
);
assert.equal(saved.length, 0);
~~~

Các kiểm thử trên xác nhận **chính sách** và **hành vi use case** mà không cần mở HTTP server hay kết nối SQL. Kiểm thử adapter riêng phải xác nhận việc cập nhật version thực sự nguyên tử. Kiểm thử kiến trúc có thể xác nhận `domain` không import `application` hoặc `infrastructure`, còn `application` không import framework/ORM.

## 7. Những trách nhiệm dễ đặt sai tầng

Một số quyết định có phần **chính sách** và phần **cơ chế** rất gần nhau. Khi lập bảng, nên tách thành hai dòng có quan hệ thay vì gán toàn bộ cho một tầng.

| Chủ đề | Phần chính sách / nơi sở hữu | Phần cơ chế / nơi thực hiện | Dấu hiệu đặt sai tầng |
| --- | --- | --- | --- |
| **Validation** | Entity bảo vệ bất biến; use case kiểm tra điều kiện nghiệp vụ của thao tác. | Controller kiểm tra cú pháp, schema, kiểu dữ liệu request. | Controller là nơi duy nhất kiểm tra “trạng thái được hủy”. |
| **Authentication / authorization** | Use case hoặc domain policy quyết định ai được phép làm gì với đối tượng nào. | Middleware giải mã và xác minh token, adapter cung cấp danh tính tin cậy. | Entity import JWT library; chỉ middleware quyết định quyền truy cập từng đơn. |
| **Transaction / consistency** | Use case yêu cầu các thay đổi liên quan thành công hoặc thất bại theo nguyên tắc nào. | SQL adapter, transaction manager, optimistic locking, outbox. | Use case tự gọi `BEGIN TRANSACTION` bằng API của ORM. |
| **Idempotency** | Use case/API contract quy định tác động của yêu cầu lặp lại. | Idempotency store, unique key, message deduplication. | Retry một HTTP request có thể tạo hai hành động nghiệp vụ trái yêu cầu. |
| **Thời gian** | Domain/use case quyết định thời hạn và cách đánh giá điều kiện thời gian. | Clock port, system clock adapter, thư viện thời gian. | Entity gọi trực tiếp system clock khiến kiểm thử phụ thuộc thời điểm chạy. |
| **Báo lỗi** | Domain/use case tạo lỗi có ý nghĩa nghiệp vụ. | Presenter/controller đổi lỗi sang HTTP status hoặc giao diện khác. | Entity trả trực tiếp `HttpResponse` hoặc ném lỗi framework. |
| **Thông báo / tích hợp** | Use case quyết định khi nào cần phát sự kiện hoặc yêu cầu thông báo. | Email provider, message broker, webhook adapter. | Provider API quyết định trực tiếp có được hủy đơn không. |
| **Caching** | Use case/domain yêu cầu dữ liệu đủ mới để quyết định đúng. | Cache adapter, TTL, invalidation, storage. | Dữ liệu cache cũ làm bỏ qua bất biến mà không có chiến lược nhất quán. |
| **Logging / tracing** | Chính sách audit nghiệp vụ xác định sự kiện nào bắt buộc ghi nhận. | Tracer/logger/metric SDK ghi telemetry kỹ thuật. | Domain import logger SDK hoặc log kỹ thuật thay thế chứng cứ audit bắt buộc. |

### 7.1. Một quy tắc có thể được kiểm tra tại nhiều lớp

Ví dụ, “số lượng đặt phải là số nguyên dương” có thể được:

- Controller kiểm tra sớm để trả thông báo nhập liệu rõ ràng.
- Domain/value object kiểm tra để bảo vệ bất biến khi được gọi từ mọi kênh.
- Database áp dụng constraint phù hợp để bảo vệ dữ liệu nếu có lỗi ở một đường ghi khác.

Đây không nhất thiết là vi phạm DRY. **Domain sở hữu ý nghĩa của quy tắc**, còn những lớp khác bổ sung cơ chế bảo vệ hoặc cải thiện trải nghiệm. Khi thay đổi quy tắc, các kiểm tra bổ sung phải được rà soát đồng bộ; không để chúng trở thành những chính sách mâu thuẫn.

### 7.2. Transaction là một cam kết, không chỉ là lời gọi API

Nếu hủy đơn đồng thời phải ghi nhật ký audit nghiệp vụ, use case cần xác định **hai thay đổi nào phải nhất quán**. Port có thể cung cấp một thao tác nguyên tử hoặc một boundary giao dịch; adapter mới quyết định dùng transaction của database hay outbox.

Nếu còn gọi dịch vụ email hoặc hoàn tiền bên ngoài, một SQL transaction không tự động bao trùm các thao tác mạng. Cần xem xét outbox, retry an toàn, idempotency, saga hoặc bù trừ tùy yêu cầu. Bảng trách nhiệm phải nêu rõ **cam kết nghiệp vụ** và **cơ chế thực thi**, không chỉ ghi chung “transaction: repository”.

### 7.3. Đặt owner theo lý do thay đổi, không theo tên thư mục

Một file nằm trong `domain/` nhưng import `PrismaClient` vẫn phụ thuộc ORM. Một file `application/Service` chỉ chuyển lời gọi sang controller khác mà không điều phối mục tiêu ứng dụng chưa chắc là use case đúng nghĩa.

Kiểm tra chiều import và các kiểu dữ liệu lộ qua method signature quan trọng hơn vị trí thư mục. Trong Clean Architecture, phụ thuộc mã nguồn của vòng ngoài hướng về hợp đồng ở vòng trong; các lời gọi khi chạy có thể đi qua adapter theo hướng ngược lại.

## 8. Dùng bảng để tái cấu trúc hệ thống đã tồn tại

Khi chưa thể viết lại toàn bộ ứng dụng, bảng có thể trở thành kế hoạch refactor theo từng lát nghiệp vụ.

| Hiện trạng | Quyết định cần tách | Việc thay đổi ưu tiên | Cách xác minh |
| --- | --- | --- | --- |
| Controller chứa `if (order.status === ...)`. | Quy tắc trạng thái ở C-04. | Đưa hành vi hủy vào entity; controller gọi use case. | Unit test trạng thái; API regression test. |
| Controller dùng ORM trực tiếp. | Điều phối ở C-05, lưu trữ ở C-06/C-07. | Tạo `OrderStore` port và SQL adapter, inject vào use case. | Unit test use case bằng fake; integration test SQL adapter. |
| Vai trò người dùng được kiểm tra ở từng route. | Quyền nghiệp vụ ở C-03; lấy danh tính ở C-02. | Chuẩn hóa trusted actor; chuyển quyết định hủy vào use case/policy. | Test người lạ, chủ đơn, nhân viên hỗ trợ; test thiếu token. |
| Hủy đơn có thể ghi đè cập nhật đồng thời. | Cam kết nhất quán ở C-08. | Bổ sung version/concurrency contract, thực hiện cập nhật điều kiện. | Integration test hai lệnh hủy/sửa cạnh tranh. |
| Use case trả thẳng đối tượng response của framework. | Kết quả ứng dụng ở C-09, HTTP ở C-10. | Trả output DTO thuần, map sang HTTP tại adapter. | Test adapter và kiểm tra dependency. |

Trình tự thực hành hợp lý:

1. **Ghi lại hành vi hiện tại:** xác định API hoặc luồng nào đang hoạt động, các trường hợp thành công và lỗi.
2. **Lập bảng “hiện tại”**: ghi rõ logic thực sự nằm ở đâu, kể cả khi sai tầng.
3. **Lập bảng “đích”**: chỉ rõ owner chính sách, hợp đồng mới và kiểm thử cần bổ sung.
4. **Tạo kiểm thử hành vi trước khi di chuyển logic phức tạp** nếu nguy cơ thay đổi chức năng cao.
5. **Di chuyển từng quyết định** theo thứ tự domain → use case/port → adapter/composition root; cập nhật caller.
6. **Xóa đường thực hiện cũ** khi đường mới đã được xác minh, tránh hai nguồn sự thật song song.
7. **Kiểm tra kiến trúc**: import từ trong ra ngoài, logic nghiệp vụ trùng ở controller/SQL, và type framework rò qua port.

Đừng tạo lớp mới chỉ để đạt “đủ tầng”. Nếu một hàm thuần và quy tắc đã rõ ràng, không cần thêm interface vô ích. Tập trung vào những ranh giới giúp giới hạn lý do thay đổi và giảm chi phí kiểm thử.

## 9. Checklist review bảng sở hữu trách nhiệm

Trước khi chấp nhận thiết kế hoặc pull request, thử trả lời:

- [ ] Mỗi quy tắc có **một owner chính về ngữ nghĩa**, được diễn đạt bằng ngôn ngữ nghiệp vụ.
- [ ] Mỗi use case có trách nhiệm và đầu vào/đầu ra rõ ràng.
- [ ] Domain không import HTTP, ORM, SDK hay lớp adapter.
- [ ] Application chỉ biết port và kiểu dữ liệu cần thiết; adapter cụ thể nằm ngoài.
- [ ] Controller không quyết định các bất biến hoặc tính toán nghiệp vụ cốt lõi.
- [ ] Repository/adapter không lén định nghĩa quy tắc nghiệp vụ mà domain/use case không biết.
- [ ] Authentication (xác minh danh tính) được phân biệt với authorization (quyết định quyền).
- [ ] Cam kết transaction/idempotency/concurrency được ghi như yêu cầu và có cơ chế đáp ứng.
- [ ] Các kiểm tra ở nhiều lớp có một nguồn ý nghĩa thống nhất, không mâu thuẫn.
- [ ] Mỗi quyết định quan trọng có test xác nhận; adapter quan trọng có integration test.
- [ ] Khi đổi kênh giao diện hoặc database, các chính sách liên quan không buộc phải viết lại.
- [ ] Composition root thể hiện chỗ kết nối các port và adapter cụ thể.

Nếu bảng vẫn có dòng như “xử lý dữ liệu”, “kiểm tra hợp lệ”, “thao tác đơn” hoặc “business logic”, hãy chia nhỏ đến khi có thể chỉ ra **quyết định cụ thể, owner cụ thể và kiểm thử cụ thể**.

## 10. Bài tập tự thực hành

### Tình huống A — Giảm giá khi đặt hàng

Yêu cầu: đơn hàng từ 1.000.000 VND giảm 10% nhưng không quá 100.000 VND. Ứng dụng có website, CLI nhập đơn và database SQL. Hãy lập ít nhất năm dòng cho bảng sở hữu trách nhiệm, bao gồm công thức giảm giá, lấy đơn giá, lưu đơn và trả phản hồi.

**Gợi ý:**

| Trách nhiệm | Owner phù hợp | Kiểm thử |
| --- | --- | --- |
| Tính giảm giá theo ngưỡng và mức trần. | Domain policy / domain service. | Các trường hợp dưới ngưỡng, đúng ngưỡng, vượt trần. |
| Điều phối lấy giá, tính tổng, yêu cầu lưu. | Use case `PlaceOrder`. | Fake catalog và fake order store. |
| Định nghĩa khả năng lấy giá đáng tin cậy. | `ProductCatalog` port trong application. | Contract test với adapter. |
| Lưu giá chốt và đơn hàng. | Persistence adapter theo `OrderStore` port. | Integration test và transaction. |
| Trả JSON hoặc in ra CLI. | Từng input/output adapter. | Test mapping theo kênh. |

### Tình huống B — Người dùng không được xem đơn người khác

Một nhóm đặt việc kiểm tra quyền vào middleware bằng cách lấy ID từ URL và tra database. Nhóm khác chỉ kiểm tra trong use case. Phương án nào thể hiện trách nhiệm đúng?

**Gợi ý:** Middleware có thể kiểm tra danh tính, chuẩn hóa thông tin người gọi và thực hiện kiểm tra sơ bộ. **Quyết định truy cập một đơn cụ thể** phải được sở hữu bởi chính sách có thể tái sử dụng ở use case hoặc domain policy, để API mới không bỏ qua kiểm tra. Tránh để chính sách duy nhất phụ thuộc vào một middleware của framework.

### Tình huống C — Thông báo sau khi hủy đơn

Yêu cầu: “Khi hủy thành công, hệ thống phải ghi sự kiện nghiệp vụ để có thể gửi thông báo; không mất sự kiện nếu tiến trình lỗi ngay sau khi lưu đơn”. Hãy phân loại yêu cầu và cơ chế.

**Gợi ý:** “Hủy thành công phải tạo được sự kiện cần thông báo” và “không mất sự kiện” là **cam kết hành vi/nhất quán** do use case xác định. Việc ghi trạng thái kèm outbox trong cùng transaction, chạy worker và gọi email provider là cơ chế của adapter/hạ tầng. Kiểm thử gồm transaction rollback, công bố lại an toàn và xử lý trùng khi worker retry.

### Tình huống D — Phân tích thay đổi

Một ngân hàng muốn chuyển dữ liệu giao dịch từ PostgreSQL sang kho lưu trữ khác mà không thay đổi quy tắc hạn mức giao dịch. Hãy chỉ ra ba dòng trong bảng cần giữ nguyên và ba dòng có thể thay đổi.

**Gợi ý:** Quy tắc tính hạn mức ở domain, thứ tự xử lý ở use case và hợp đồng port ổn định thường được giữ nguyên nếu yêu cầu không đổi. Persistence adapter, mapping schema và cấu hình composition root có thể thay đổi. Integration test adapter cần chạy lại với kho dữ liệu mới.

## Kết luận

Bảng sở hữu trách nhiệm biến lời khuyên “đặt đúng logic vào đúng tầng” thành quyết định có thể review: **quy tắc nào, nguồn thay đổi nào, owner nào, hợp đồng nào và kiểm thử nào**. Domain sở hữu bất biến và chính sách cốt lõi; use case sở hữu quy trình ứng dụng; port diễn đạt nhu cầu của phía trong; adapter thực hiện bằng công nghệ cụ thể; composition root lắp ghép các thành phần.

Giá trị của bảng không nằm ở số dòng hay số lớp được tạo ra, mà ở khả năng **xác định một nguồn sự thật cho mỗi chính sách, phát hiện phụ thuộc sai chiều và cô lập ảnh hưởng khi giao diện, cơ sở dữ liệu hoặc framework thay đổi**.
