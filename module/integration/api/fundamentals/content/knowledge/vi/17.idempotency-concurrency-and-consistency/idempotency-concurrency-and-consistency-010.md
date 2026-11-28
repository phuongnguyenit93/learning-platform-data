# Cân nhắc phạm vi nguyên tử của một request và thao tác nhiều tài nguyên

Một API nhận yêu cầu **tạo đơn hàng**, **giữ tồn kho**, **trừ điểm khách hàng** và **thu tiền** có thể trông như chỉ một thao tác: người dùng nhấn “Đặt hàng” một lần, client gửi một HTTP request, server trả một response. Nhưng những thay đổi phía sau có thể nằm ở nhiều bảng, nhiều cơ sở dữ liệu hoặc nhiều dịch vụ độc lập. Nếu hệ thống đã tạo đơn nhưng thanh toán thất bại, liệu tất cả thay đổi có tự quay về trạng thái ban đầu?

**Không. Một HTTP request không tự động là một giao dịch nguyên tử.** Tính nguyên tử là cam kết về tập thay đổi được thực hiện hoặc không được thực hiện, và cam kết đó chỉ có ý nghĩa khi xác định được **ranh giới** và **cơ chế đảm bảo**. Bài này thuộc chương **Tính lũy đẳng, đồng thời và tính nhất quán** của module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu là thiết kế API như một hợp đồng giữa các hệ thống: chọn phạm vi nguyên tử hợp lý, diễn đạt kết quả thành công/thất bại rõ ràng, xử lý đồng thời và retry, đồng thời không hứa những bảo đảm vượt quá khả năng của kiến trúc.

## 1. Tính nguyên tử là gì?

**Atomicity** (*tính nguyên tử*) trong giao dịch nghĩa là một nhóm thay đổi thuộc cùng một ranh giới được thực hiện **tất cả hoặc không thực hiện thay đổi nào**. Ví dụ một giao dịch database chuyển tiền giữa hai tài khoản phải ghi cả khoản trừ và khoản cộng trong cùng giao dịch được hỗ trợ; không được chỉ ghi một nửa rồi coi như đã hoàn thành.

Điểm quan trọng là câu hỏi: **“Tất cả” ở đây bao gồm những gì?**

| Ranh giới đang xét | Có thể cam kết điều gì? | Không tự được cam kết |
| --- | --- | --- |
| **Một thao tác SQL** | Tính nguyên tử của câu lệnh theo cơ chế DB | Mọi câu lệnh khác trong request cũng commit cùng nhau |
| **Một transaction trong một database** | Các thay đổi thuộc transaction commit hoặc rollback cùng nhau | HTTP call tới dịch vụ ngoài hoặc email cũng rollback |
| **Một HTTP request** | Server trả một kết quả giao thức cho lời gọi | Toàn bộ side effect của nhiều hệ thống là một transaction |
| **Một batch gồm nhiều phần tử** | Phụ thuộc hợp đồng: toàn bộ hoặc từng phần tử độc lập | Batch mặc nhiên nguyên tử |
| **Một workflow đa dịch vụ** | Có thể hoàn thành từng bước và bù trừ khi lỗi | Mọi service và side effect cùng rollback tức thời |
| **Một thao tác bất đồng bộ** | Hợp đồng công bố trạng thái và kết quả cuối | HTTP 202 nghĩa là tác vụ đã thành công |

### 1.1. Phân biệt nguyên tử, nhất quán, cô lập và bền vững

Trong cơ sở dữ liệu quan hệ, **ACID** thường được dùng để mô tả các thuộc tính của giao dịch:

- **Atomicity:** nhóm thay đổi commit hoặc rollback cùng ranh giới.
- **Consistency:** các bất biến và ràng buộc của dữ liệu được duy trì theo quy tắc được thực thi.
- **Isolation:** các giao dịch đồng thời quan sát và ảnh hưởng nhau theo mức cô lập được chọn; không phải mọi mức đều loại bỏ mọi anomaly.
- **Durability:** thay đổi đã commit được lưu bền theo cam kết của hệ thống lưu trữ.

**Một transaction có atomicity không có nghĩa mọi điều kiện nghiệp vụ tự động đúng.** Ví dụ cùng một giao dịch vẫn có thể tạo đơn với giá sai nếu ứng dụng không kiểm tra bảng giá có thẩm quyền. Ngược lại, một workflow có thể nhất quán ở trạng thái cuối theo nghiệp vụ mà không nguyên tử xuyên nhiều dịch vụ.

### 1.2. Nguyên tử không đồng nghĩa lũy đẳng

Một request **lũy đẳng (idempotent)** có tác dụng dự kiến khi gửi nhiều lần giống như gửi một lần, theo ngữ nghĩa của thao tác. **Nguyên tử (atomic)** nói về việc các phần của **một lần thực hiện** có commit cùng nhau hay không.

Ví dụ:

| Tình huống | Atomic? | Idempotent? |
| --- | --- | --- |
| Transaction tạo hai bản ghi cùng commit | Có, trong DB | Chưa chắc: POST lặp có thể tạo thêm hai bản ghi |
| PUT đặt một cấu hình về giá trị cố định | Có thể, nếu ghi một bước | Thường có ngữ nghĩa idempotent nếu triển khai đúng |
| Workflow giữ hàng rồi thu tiền ở service ngoài | Không mặc nhiên atomic xuyên service | Có thể có idempotency key bảo vệ khỏi thực hiện trùng |
| Batch cập nhật từng phần tử độc lập | Không all-or-nothing | Từng phần tử vẫn có thể được thiết kế idempotent |

Muốn thao tác đáng tin khi gặp timeout hoặc client retry, nhiều hệ thống cần **cả ranh giới nguyên tử cục bộ, chính sách lũy đẳng và cơ chế phục hồi**.

## 2. Một request có thể thay đổi nhiều tài nguyên

Xét luồng đặt hàng với các tài nguyên:

| Tài nguyên | Đơn vị quản lý | Thay đổi dự kiến |
| --- | --- | --- |
| **Order** | Order Service | Tạo đơn, trạng thái pending |
| **Inventory reservation** | Inventory Service | Giữ số lượng hàng |
| **Payment** | Payment Service hoặc nhà cung cấp bên ngoài | Ghi nhận khoản thu |
| **Loyalty balance** | Loyalty Service | Trừ hoặc cộng điểm |
| **Notification** | Email/SMS provider | Gửi thông báo xác nhận |

Client gửi:

~~~http
POST /v1/checkouts HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: checkout-client42-req001
Content-Type: application/json

{
  "cart_id": "cart_901",
  "payment_method_id": "pm_7",
  "use_points": 100
}
~~~

**Đây chỉ là ví dụ hợp đồng.** Một API thực tế cần xác định danh tính/tenant, quyền thanh toán, nguồn giá, quyền dùng điểm, yêu cầu bảo mật và thời hạn idempotency key; không được lấy giá trị nhạy cảm như số tiền cuối cùng chỉ từ client.

~~~mermaid
flowchart TD
    C[Client: POST /checkouts] --> O[Order Service]
    O --> D[(Order Database)]
    O --> I[Inventory Service]
    O --> P[Payment Service]
    O --> L[Loyalty Service]
    O --> N[Notification Provider]
    I --> ID[(Inventory Database)]
    P --> PD[(Payment Data / Provider)]
    L --> LD[(Loyalty Database)]
~~~

Giả sử Order Database hỗ trợ transaction. Transaction đó có thể commit việc **tạo order và ghi một trạng thái chờ** trong cùng DB. Nhưng Order Service không thể mặc nhiên rollback một khoản thu tiền đã được nhà cung cấp thanh toán bên ngoài xác nhận, cũng không thể “thu hồi” email đã gửi chỉ bằng database rollback.

### 2.1. Phạm vi của một transaction phải được nói thành lời

Thay vì tuyên bố mơ hồ **“POST /checkouts là atomic”**, nên công bố cụ thể:

> Với một yêu cầu được chấp nhận, API ghi nguyên tử bản ghi checkout và thông tin điều phối trong cùng Order Database; việc giữ tồn kho và thanh toán được xử lý bởi workflow riêng, có trạng thái và cách phục hồi được công bố.

Hoặc, nếu mọi thay đổi cần thực hiện đều ở một database:

> Với **POST /v1/orders/{id}/items**, việc thêm nhiều dòng hàng và cập nhật tổng tiền được commit cùng một transaction. Khi bất kỳ dòng hàng nào không hợp lệ, không dòng nào trong request được ghi.

Hai hợp đồng trên phục vụ hai mô hình khác nhau. **Không nên dùng cùng từ “thành công” cho cả việc tiếp nhận tác vụ và việc nghiệp vụ hoàn tất.**

## 3. Khi các tài nguyên nằm trong cùng một database

Đây thường là ranh giới thuận lợi nhất để có **all-or-nothing**. Ví dụ tạo hóa đơn và ba dòng hóa đơn trong cùng database, với các khóa ngoại và ràng buộc cần thiết.

~~~sql
BEGIN;

INSERT INTO invoices (id, tenant_id, status, total_amount)
VALUES (:invoice_id, :tenant_id, 'draft', :total_amount);

INSERT INTO invoice_lines
  (invoice_id, tenant_id, line_no, product_id, quantity, unit_price)
VALUES
  (:invoice_id, :tenant_id, 1, :product_a, 2, :price_a),
  (:invoice_id, :tenant_id, 2, :product_b, 1, :price_b);

-- Chỉ COMMIT sau khi mọi kiểm tra và lệnh ghi đều thành công.
COMMIT;
~~~

Đây là SQL minh họa: **kiểm tra quyền tenant, giá trị tiền, ràng buộc quan hệ và tính toán tổng** cần được thực thi bằng cơ chế phù hợp trước hoặc trong transaction. Nếu một INSERT thất bại, mã ứng dụng cần đảm bảo transaction được **ROLLBACK**; không được tiếp tục COMMIT sau lỗi như thể mọi thay đổi đều hợp lệ. Cú pháp quản lý lỗi khác nhau giữa các hệ quản trị và thư viện.

### 3.1. Bất biến trước và sau transaction

Một API thêm dòng hàng có thể cần bảo vệ:

1. Tất cả dòng hàng thuộc cùng **tenant** và cùng hóa đơn.
2. Product ID tồn tại và có thể bán trong phạm vi được phép.
3. Số lượng là số nguyên dương trong giới hạn.
4. Tổng tiền được tính từ các dòng và chính sách giá đáng tin, không chỉ dùng số client tự gửi.
5. Khi toàn bộ yêu cầu bị từ chối, **không có dòng mới** và tổng tiền không thay đổi.
6. Các trạng thái hoặc phiên bản dùng trong điều kiện cập nhật chưa thay đổi do request khác.

Nếu những quy tắc này nằm ngoài cơ chế database constraint, ứng dụng phải thực thi chúng **trong ranh giới đồng thời thích hợp**. Ví dụ đọc tồn kho rồi cập nhật ở hai request/giao dịch tách biệt có thể dẫn đến tình trạng cả hai cùng nhìn thấy “còn đủ hàng”.

### 3.2. Atomicity không tự giải quyết race condition

Giả sử kho có **5 sản phẩm**. Hai request đồng thời đều muốn giữ **4 sản phẩm**:

~~~text
T1 đọc available = 5
T2 đọc available = 5
T1 ghi available = 1
T2 cũng ghi available = 1
Kết quả: hai đơn cùng được hứa giữ 4, trong khi kho chỉ có 5
~~~

Mỗi request có thể chạy trong transaction riêng nhưng logic đọc-kiểm tra-ghi vẫn sai nếu không có cơ chế đồng thời phù hợp. Một giải pháp với cơ sở dữ liệu hỗ trợ cập nhật có điều kiện:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :authorized_tenant_id
  AND sku = :sku
  AND available >= :quantity;
~~~

Chỉ coi việc giữ hàng thành công khi **đúng một dòng được cập nhật**; nếu không, báo không đủ tồn kho hoặc điều kiện không còn thỏa. Các hệ quản trị có cách thực thi khóa và cô lập khác nhau; cần kiểm thử trên hệ thống cụ thể. Đối với các phép cập nhật nhiều SKU cùng lúc, cần **transaction và thứ tự khóa phù hợp**, tránh trạng thái giữ một SKU nhưng không giữ SKU còn lại.

### 3.3. Conditional update và version

Khi người dùng sửa đơn hàng dựa trên một phiên bản đã đọc, có thể dùng optimistic concurrency:

~~~sql
UPDATE orders
SET shipping_note = :note,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id
  AND version = :expected_version
  AND status = 'draft';
~~~

Nếu số dòng bị cập nhật là **0**, phải xác định cách phản hồi theo nguyên nhân được phép công bố: tài nguyên không tồn tại trong tenant, phiên bản đã đổi hoặc trạng thái cấm sửa. Hợp đồng có thể dùng **409 Conflict** cho xung đột ứng dụng.

Với HTTP **If-Match** và ETag, cần lưu ý **precondition được kiểm tra trên đúng tài nguyên đích của HTTP request**. Ví dụ GET /v1/orders/ord_901 trả ETag rồi PATCH **cùng URI /v1/orders/ord_901** gửi If-Match; nếu điều kiện không thỏa, **412 Precondition Failed** phù hợp. Không tự lấy ETag của URI đơn hàng để giả định HTTP tự kiểm tra điều kiện đó cho URI action **/confirm** khác. Nếu API action cần version, có thể công bố **expected_version** ở body hoặc cơ chế tiền điều kiện khác được định nghĩa rõ.

## 4. All-or-nothing và kết quả thành công một phần

Khi một request chứa **nhiều phần tử**, server có hai lựa chọn hợp đồng quan trọng:

| Chính sách | Ý nghĩa | Phù hợp khi |
| --- | --- | --- |
| **All-or-nothing** | Một phần tử thất bại thì toàn bộ các phần tử thuộc cùng ranh giới không được ghi | Cần bất biến giữa các phần tử, đối soát chặt chẽ, dữ liệu nằm trong transaction hỗ trợ |
| **Partial success** | Từng phần tử có thể thành công/thất bại độc lập và API trả kết quả riêng | Batch nhập dữ liệu lớn, phần tử ít phụ thuộc nhau, cần tối ưu throughput |

Ví dụ import ba sản phẩm:

~~~json
{
  "items": [
    {"client_ref": "A", "sku": "SKU-1", "quantity": 2},
    {"client_ref": "B", "sku": "SKU-2", "quantity": -3},
    {"client_ref": "C", "sku": "SKU-3", "quantity": 1}
  ]
}
~~~

Vì phần tử B có số lượng không hợp lệ, có thể có hai hợp đồng:

**Phương án A — từ chối toàn bộ:**

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/batch-validation",
  "title": "Batch validation failed",
  "status": 422,
  "invalid_items": [
    {"client_ref": "B", "code": "QUANTITY_MUST_BE_POSITIVE"}
  ]
}
~~~

Hợp đồng cần nói **không có item A, B hoặc C được ghi**. Trong mô hình này, validate trước khi ghi giúp giảm rủi ro nhưng không thay thế transaction, vì tình trạng dữ liệu có thể thay đổi giữa validate và commit.

**Phương án B — xử lý từng phần tử:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {"client_ref": "A", "outcome": "created", "id": "item_101"},
    {"client_ref": "B", "outcome": "rejected", "code": "QUANTITY_MUST_BE_POSITIVE"},
    {"client_ref": "C", "outcome": "created", "id": "item_103"}
  ],
  "summary": {
    "created": 2,
    "rejected": 1
  }
}
~~~

Ở phương án này **HTTP 200** nghĩa endpoint đã **xử lý thành công yêu cầu batch và trả báo cáo**, không có nghĩa mọi item thành công. Client phải đọc **results**. Có thể chọn mã HTTP hoặc mô hình envelope khác nếu công bố rõ. **207 Multi-Status** là mã bắt nguồn từ WebDAV, không phải quy ước bắt buộc cho mọi REST batch; nếu dùng ngoài ngữ cảnh WebDAV, cần mô tả chi tiết semantics để client hiểu.

**Không tự động dùng HTTP 500** chỉ vì một item lỗi nghiệp vụ; cũng không được dùng HTTP 200 không có trạng thái từng phần tử rồi khiến caller tưởng cả batch thành công. Hợp đồng phải gắn rõ HTTP status với **kết quả request ở mức bao**, và kết quả item ở **mức phần tử**.

### 4.1. Tại sao không nên làm batch all-or-nothing quá lớn?

Một transaction trên hàng trăm nghìn dòng có thể:

- Giữ khóa lâu, làm các request khác phải chờ.
- Tăng độ trễ, log giao dịch và nguy cơ timeout.
- Tăng xác suất deadlock hoặc xung đột đồng thời.
- Khi gặp một dòng lỗi gần cuối, phải rollback công việc lớn.
- Khó phối hợp với tác dụng phụ ở dịch vụ ngoài.

Vì vậy, đôi khi tốt hơn là chia thành nhiều **batch nhỏ với kết quả từng phần** hoặc xử lý bất đồng bộ có checkpoint. Cần cân bằng giữa invariant nghiệp vụ, hiệu năng, khả năng retry và mức chấp nhận thành công một phần.

### 4.2. Partial success cũng cần ranh giới nguyên tử rõ

Với batch có phần tử độc lập, có thể công bố:

> Mỗi item được áp dụng nguyên tử trong phạm vi giao dịch của chính item đó. Một item thất bại không rollback các item đã thành công. Response chứa kết quả cho từng client_ref, và client có thể retry riêng item thất bại theo chính sách idempotency.

Nếu hai item cùng sửa một tài nguyên, việc xử lý “độc lập” có thể xung đột theo thứ tự thực hiện. Hợp đồng cần quy định **thứ tự**, **khả năng xử lý song song** và **điều kiện xung đột**; không để client mặc định batch được xử lý tuần tự theo thứ tự JSON nếu server chưa hứa điều đó.

## 5. Khi thao tác trải qua nhiều database hoặc nhiều service

Ví dụ Checkout Service phải gọi Inventory Service và Payment Service; mỗi bên có database, thời gian phản hồi và chính sách retry riêng. Transaction trong Order Database **không bao trùm tự động** các database còn lại. Một request có thể tạo thay đổi theo thứ tự:

~~~text
1. Tạo checkout trong Order Database           -> thành công
2. Giữ hàng trong Inventory Database           -> thành công
3. Gửi lệnh thu tiền tới Payment Provider       -> timeout
4. Gửi xác nhận cho khách                      -> chưa được thực hiện
~~~

Nếu không nhận response ở bước 3, hệ thống **không biết chỉ từ timeout** rằng nhà cung cấp đã thu tiền hay chưa. Việc gọi rollback ở Order Database chỉ hoàn nguyên những thay đổi **còn nằm trong transaction của database đó**; nó không tự hoàn nguyên việc giữ hàng hoặc thu tiền bên ngoài.

### 5.1. So sánh các chiến lược

| Chiến lược | Nguyên tắc | Ưu điểm | Chi phí và giới hạn |
| --- | --- | --- | --- |
| **Một transaction DB cục bộ** | Thực hiện các thay đổi cần all-or-nothing cùng ranh giới DB | Dễ diễn đạt invariant và rollback | Không bao trùm hệ thống ngoài |
| **Saga / workflow có trạng thái** | Nhiều bước commit cục bộ; lỗi được xử lý bằng hành động bù trừ và phục hồi | Phù hợp nhiều service độc lập | Có trạng thái trung gian, bù trừ có thể lỗi |
| **Transactional outbox** | Ghi thay đổi nghiệp vụ và thông điệp cần phát trong cùng DB transaction | Giảm nguy cơ DB commit nhưng quên phát event | Consumer vẫn phải xử lý thông điệp trùng và sai thứ tự |
| **Distributed transaction / 2PC** | Phối hợp commit trên nhiều participant thực sự hỗ trợ giao thức | Có thể cung cấp tính nguyên tử phân tán ở phạm vi được quản lý | Độ phức tạp, chờ khóa, lỗi coordinator, khả năng hỗ trợ của participant |
| **Asynchronous job + trạng thái** | Tiếp nhận yêu cầu rồi thực hiện, quan sát và đối soát các bước sau | Tránh giữ HTTP request và khóa lâu | Client phải theo dõi kết quả, chấp nhận eventual completion |

Không có chiến lược nào phù hợp cho mọi nghiệp vụ. Một database lớn có thể hỗ trợ atomicity cho nhiều bảng tốt hơn nhiều service nhỏ bị chia theo công nghệ; ngược lại, việc yêu cầu nhiều dịch vụ ngoài tham gia cùng transaction thường không khả thi. **Ranh giới dịch vụ nên xét cùng bất biến cần được bảo vệ**, không chỉ là cách tổ chức code.

### 5.2. Vì sao không giữ transaction mở khi gọi HTTP ra ngoài?

Ví dụ thiết kế dễ gặp:

~~~text
BEGIN transaction on Order Database
UPDATE order status = pending_payment
POST payment-provider /charge     # chờ vài giây hoặc timeout
UPDATE order status = paid
COMMIT
~~~

Trong khoảng chờ payment provider, transaction có thể giữ khóa và kết nối DB; sự cố mạng làm thời gian kéo dài không dự đoán được. Nếu provider đã thu tiền nhưng transaction nội bộ rollback, **hai hệ thống bất đồng trạng thái**. Không nên coi việc “ôm transaction quanh HTTP call” là cách biến service ngoài thành thành phần của cùng một transaction.

Thay vào đó, nên thiết kế một **state machine** với thao tác cục bộ ngắn, ID giao dịch có thể truy vấn, idempotency và cơ chế bù trừ hoặc đối soát.

## 6. Transactional outbox: nối database commit với việc phát sự kiện

Một lỗi phổ biến khi xử lý nhiều tài nguyên là:

~~~text
UPDATE orders SET status = 'confirmed' ...;  # DB commit thành công
publish event OrderConfirmed ...;            # message broker lỗi
~~~

Kết quả: đơn đã xác nhận trong DB, nhưng dịch vụ khác không nhận được sự kiện. Đảo thứ tự cũng nguy hiểm: broker nhận event trước, sau đó DB rollback, khiến consumer xử lý một sự kiện không tương ứng với trạng thái thực tế.

**Transactional outbox** ghi thay đổi nghiệp vụ và một record thông điệp dự kiến phát **trong cùng transaction của database cục bộ**:

~~~sql
BEGIN;

UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'draft';

-- Ứng dụng phải kiểm tra UPDATE thật sự tác động đúng một dòng.
-- Chỉ khi thao tác nghiệp vụ thành công mới ghi event tương ứng.
INSERT INTO outbox_events
  (event_id, aggregate_id, tenant_id, event_type, payload, created_at)
VALUES
  (:event_id, :order_id, :authorized_tenant_id,
   'OrderConfirmed', :event_payload, CURRENT_TIMESTAMP);

COMMIT;
~~~

Đoạn SQL là **sơ đồ ý tưởng**, không phải một transaction hoàn chỉnh có kiểm tra số dòng: ứng dụng phải rollback nếu UPDATE không thỏa điều kiện, không được tạo outbox event cho một lần xác nhận không diễn ra. Tên cột, cách lưu payload và cơ chế khóa tùy hệ thống.

Một worker khác đọc outbox và gửi message lên broker. Nếu worker gửi thành công nhưng crash **trước khi ghi nhận đã gửi**, message có thể được phát lần nữa. Vì vậy:

- Outbox hỗ trợ **không bỏ sót ý định phát sự kiện do commit và publish bị tách rời**, trong những giả định vận hành phù hợp.
- Nó **không tự bảo đảm exactly-once delivery** tới mọi consumer.
- Mỗi event cần **event_id** ổn định; consumer có thể dùng **inbox/dedup** hoặc điều kiện cập nhật để không áp dụng tác dụng phụ hai lần.
- Với luồng có thứ tự quan trọng, cần thiết kế **aggregate version, partition key hoặc cơ chế ordering** phù hợp.
- Đừng xóa outbox record quá sớm trước khi cơ chế phát và giám sát xác định trạng thái có thể phục hồi.

### 6.1. Bảo đảm ở ranh giới nào?

Trong ví dụ trên, **order status và outbox record** commit cùng nhau trong Order Database. Nhưng **việc giao thông điệp tới broker** xảy ra sau commit. Consumer có thể cập nhật dữ liệu nhiều giây sau, và có thể thấy event lặp. Đây là một hợp đồng nhất quán cuối cùng (*eventual consistency*) giữa các dịch vụ, không phải một transaction nguyên tử xuyên toàn hệ thống.

## 7. Saga: tiến trình nhiều bước và bù trừ

**Saga** biểu diễn một chuỗi giao dịch cục bộ. Sau mỗi bước thành công, hệ thống chuyển sang bước tiếp theo. Nếu bước sau không thể hoàn thành, một hoặc nhiều **compensating action** cố đưa hệ thống về trạng thái nghiệp vụ chấp nhận được.

Ví dụ:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> StockReserved: Giữ tồn kho thành công
    Requested --> Rejected: Không đủ hàng
    StockReserved --> PaymentPending: Gửi yêu cầu thanh toán
    PaymentPending --> Completed: Thanh toán xác nhận
    PaymentPending --> PaymentUnknown: Timeout/chưa biết kết quả
    PaymentPending --> ReleasingStock: Thanh toán thất bại rõ ràng
    PaymentUnknown --> Completed: Đối soát: đã thanh toán
    PaymentUnknown --> ReleasingStock: Đối soát: chưa thanh toán
    ReleasingStock --> Cancelled: Hoàn trả giữ hàng thành công
    ReleasingStock --> RecoveryRequired: Bù trừ cần retry/can thiệp
~~~

Điểm quan trọng: **bù trừ không phải rollback vật lý của transaction trước đó**. Nếu đã gửi email, đã giao hàng hoặc đã thu phí cho đối tác, “hoàn tác” có thể là một **sự kiện mới** (gửi email đính chính, tạo hoàn tiền, yêu cầu thu hồi vận chuyển) và có thể mất thời gian hoặc thất bại.

### 7.1. Cần thiết kế trạng thái trung gian có ý nghĩa

Một checkout chưa được thanh toán không nên trả về như thể hoàn tất chỉ vì đã tạo record. Có thể có các trạng thái:

| Trạng thái | Ý nghĩa công bố | Hành động phù hợp |
| --- | --- | --- |
| **requested** | Đã nhận ý định checkout | Đợi xử lý hoặc xem trạng thái |
| **stock_reserved** | Đã giữ hàng trong phạm vi hệ thống kho | Chưa được coi đã thanh toán |
| **payment_pending** | Đã gửi hoặc chuẩn bị yêu cầu thanh toán | Không tự tạo lệnh thanh toán mới |
| **payment_unknown** | Không xác định kết quả thanh toán do timeout | Tra cứu provider/đối soát; tránh retry mù |
| **completed** | Các điều kiện hoàn tất đã được xác nhận | Có thể hiển thị đơn thành công |
| **compensating** | Đang hoàn tác theo nghĩa nghiệp vụ | Chưa coi là đã hủy hoàn chỉnh |
| **cancelled** | Đã hoàn thành các bước hủy đã cam kết | Trả trạng thái cuối theo hợp đồng |
| **recovery_required** | Không thể tự phục hồi trong giới hạn | Chuyển quy trình xử lý sự cố có kiểm soát |

Không nhất thiết endpoint công khai mọi trạng thái nội bộ. Tuy nhiên, những trạng thái ảnh hưởng quyết định của client (ví dụ **không được gửi lại thanh toán**, hoặc **cần kiểm tra kết quả**) phải có cách biểu diễn rõ ràng.

### 7.2. Orchestration và choreography

Hai cách tổ chức saga thường gặp:

- **Orchestration:** một bộ điều phối giữ trạng thái workflow và chỉ định bước tiếp theo. Dễ tập trung quyết định và tra cứu trạng thái, nhưng coordinator phải bền vững và có khả năng phục hồi.
- **Choreography:** các service phản ứng với event của nhau theo hợp đồng. Giảm điều phối tập trung, nhưng luồng tổng thể dễ khó quan sát và phụ thuộc vào version/order của event.

Không nên chọn chỉ dựa trên tên mô hình. Cần trả lời ai chịu trách nhiệm **timeout**, **bù trừ**, **idempotency**, **quyết định đã hoàn tất** và **xử lý khi consumer không hoạt động**. Một workflow không có bên chịu trách nhiệm cuối cùng rất khó bảo đảm tính nhất quán khi lỗi.

### 7.3. Một compensating action cũng cần idempotency

Ví dụ lệnh **release-reservation** có thể được gọi lặp do worker retry. Nếu mỗi lần lặp đều cộng tồn kho mà không kiểm tra reservation ID và trạng thái, lần bù trừ thứ hai làm tăng tồn kho sai.

Thiết kế tốt là mỗi reservation có **ID ổn định** và state machine riêng; thao tác release chỉ chuyển reservation từ **active** sang **released** một lần, với điều kiện nguyên tử, rồi điều chỉnh tồn kho tương ứng trong cùng transaction cục bộ. Nếu đã released, việc nhận lại lệnh cũ không được cộng tồn kho thêm lần nữa.

## 8. Có nên dùng distributed transaction và two-phase commit?

Một số cơ sở dữ liệu hoặc middleware hỗ trợ giao thức **two-phase commit (2PC)** để điều phối transaction trên nhiều participant tương thích. Ý tưởng rút gọn:

1. **Prepare:** mỗi participant kiểm tra khả năng commit và giữ trạng thái cần thiết.
2. **Commit/abort:** coordinator ra quyết định chung và các participant hoàn tất theo giao thức.

Nếu được hỗ trợ và triển khai đúng trong phạm vi rõ ràng, cơ chế này có thể cung cấp atomicity phân tán. Nhưng không phải mọi service hoặc API HTTP đều tham gia được, và việc coordinator hoặc mạng bị lỗi có thể làm participant phải chờ quyết định, tiêu tốn tài nguyên hoặc tạo khó khăn vận hành.

**Không thể đơn giản đặt một HTTP POST thanh toán bên ngoài vào 2PC** nếu nhà cung cấp không hỗ trợ giao thức transaction tương ứng. Cũng không nên khẳng định “microservices luôn không thể dùng 2PC”: tính khả thi phụ thuộc participant, hạ tầng và mục tiêu hệ thống.

### 8.1. Tiêu chí lựa chọn ranh giới

| Câu hỏi | Nếu câu trả lời là “có” |
| --- | --- |
| Các thay đổi cùng ở một database, cần ràng buộc mạnh? | Ưu tiên transaction cục bộ khi phù hợp |
| Các participant hỗ trợ distributed commit thực sự? | Có thể đánh giá 2PC cùng chi phí, tính sẵn sàng và phục hồi |
| Có payment provider/email/service ngoài không thể rollback? | Cần workflow trạng thái, idempotency, bù trừ hoặc đối soát |
| Kết quả cuối có thể đến sau vài giây/phút? | Thiết kế tác vụ bất đồng bộ và status resource |
| Các phần tử batch độc lập và số lượng lớn? | Xem xét partial success, chunking và checkpoint |
| Một lỗi giữa các bước không thể chấp nhận về nghiệp vụ? | Thiết kế lại ranh giới sở hữu dữ liệu hoặc quy trình; không chỉ thêm retry |

**Ưu tiên độ đơn giản của ranh giới thật sự cần bảo vệ.** Tránh biến mọi thao tác thành distributed transaction vì muốn “một request trông thật atomic” trong khi nhu cầu nghiệp vụ chỉ là biết trạng thái và không nhân đôi side effect.

## 9. Công bố hợp đồng HTTP tương ứng với ranh giới thực thi

HTTP status mô tả kết quả xử lý request ở tầng giao thức. Nó **không tự động nói toàn bộ các dịch vụ phụ trợ đã commit cùng nhau**. API cần mô tả chính xác **khi nào một response được trả** và **điều gì đã được hoàn tất tại thời điểm đó**.

| Trường hợp | Hướng response thường gặp | Điều client được phép kết luận |
| --- | --- | --- |
| Tạo tài nguyên đã commit thành công | **201 Created**, Location nếu thích hợp | Tài nguyên đã được tạo theo hợp đồng của endpoint |
| Yêu cầu hợp lệ đã được nhận để xử lý sau | **202 Accepted** và cách theo dõi trạng thái | Server đã tiếp nhận; kết quả nghiệp vụ cuối **chưa được bảo đảm** |
| Thao tác đồng bộ đã hoàn thành | **200 OK** hoặc **204 No Content** theo thiết kế | Phần công việc được cam kết hoàn thành, không mặc nhiên bao gồm mọi hiệu ứng ngoài ranh giới |
| Validation thất bại trước khi ghi | **400** hoặc **422** theo chính sách | Request bị từ chối; cam kết side effect phụ thuộc hợp đồng nguyên tử |
| Xung đột trạng thái hoặc version ứng dụng | **409 Conflict** nếu phù hợp | Cần đọc lại trạng thái hoặc quyết định lại thao tác |
| HTTP If-Match không thỏa tại URI đích | **412 Precondition Failed** | Không thực hiện thay đổi có điều kiện như yêu cầu |
| Chưa thể xử lý vì dịch vụ phụ thuộc hỏng | **503 Service Unavailable** hoặc lỗi được định nghĩa | Không suy ra rollback toàn hệ thống chỉ từ mã 5xx |
| Batch từng phần | **200** với kết quả item, hoặc thiết kế khác rõ ràng | Phải đọc trạng thái mỗi item; không suy ra tất cả thành công |

Các ví dụ trên là **gợi ý thiết kế**, không phải ánh xạ bắt buộc cho mọi tình huống nghiệp vụ. Đặc biệt, **202 chỉ báo đã được chấp nhận để xử lý**, không phải thanh toán đã thành công. **504 Gateway Timeout** hoặc client timeout cũng không có nghĩa operation đã rollback: một dịch vụ phía sau có thể đã commit nhưng chưa gửi được response.

### 9.1. Ví dụ API bất đồng bộ công bố ranh giới

Client gửi:

~~~http
POST /v1/checkouts HTTP/1.1
Idempotency-Key: client-42-checkout-901
Content-Type: application/json

{
  "cart_id": "cart_901",
  "payment_method_id": "pm_7"
}
~~~

Server **ghi nhận công việc bền vững trong ranh giới đã định nghĩa**, rồi có thể trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json

{
  "operation_id": "op_901",
  "status": "processing",
  "links": {
    "self": "/v1/operations/op_901"
  }
}
~~~

Client theo dõi:

~~~http
GET /v1/operations/op_901 HTTP/1.1
Accept: application/json
~~~

Khi hoàn thành:

~~~json
{
  "operation_id": "op_901",
  "status": "succeeded",
  "result": {
    "checkout_id": "chk_901",
    "order_id": "ord_901",
    "payment_id": "pay_901"
  },
  "completed_at": "2026-11-27T08:04:00Z"
}
~~~

Một kết quả cuối thất bại có thể là:

~~~json
{
  "operation_id": "op_901",
  "status": "failed",
  "error": {
    "code": "PAYMENT_DECLINED",
    "message": "Thanh toán không được chấp nhận."
  },
  "compensation": {
    "status": "completed"
  }
}
~~~

**Đây là schema tự định nghĩa của API ví dụ**, không phải định dạng bất đồng bộ chuẩn bắt buộc. Một operation có thể có trạng thái **compensating**, **recovery_required** hoặc **pending_confirmation** trước khi kết thúc; hợp đồng cần liệt kê giá trị và cách client xử lý giá trị mới hoặc chưa biết.

### 9.2. Xác định “đã tiếp nhận” phải bền ở mức nào

Nếu API trả 202 ngay sau khi đẩy job vào **hàng đợi chỉ lưu ở bộ nhớ**, nhưng node crash khiến job mất, chữ **Accepted** có thể gây kỳ vọng quá cao. Hợp đồng nên nêu server lưu operation ở đâu, có thể truy vấn lại sau restart hay không, thời hạn lưu trạng thái, cách phục hồi khi queue/broker lỗi và liệu có thể hoàn tất sau khi request HTTP kết thúc.

Không nhất thiết công bố chi tiết nội bộ của database, nhưng **độ tin cậy quan sát được** phải rõ: một operation ID đã trả có tiếp tục truy vấn được không? Nếu job bị từ chối ở tầng downstream, client nhận trạng thái gì và ai có trách nhiệm retry?

### 9.3. Timeout không có nghĩa là không commit

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as API
    participant DB as Database
    C->>API: POST tạo thao tác, Idempotency-Key K
    API->>DB: COMMIT thay đổi và operation K
    DB-->>API: Commit thành công
    Note over API,C: Kết nối đứt trước khi response tới client
    C--xAPI: Timeout hoặc mất kết nối
    C->>API: Retry cùng K theo hợp đồng
    API->>DB: Tra cứu K và trạng thái ghi nhận
    DB-->>API: Operation đã tồn tại
    API-->>C: Trả kết quả hoặc trạng thái của cùng operation
~~~

Với **POST tạo thanh toán**, request thứ hai **không được mặc nhiên tạo thanh toán thứ hai**. Idempotency key và trạng thái lưu bền giúp client gửi lại cùng ý định mà không lặp tác dụng phụ, trong phạm vi và thời hạn hợp đồng.

## 10. Thiết kế idempotency bên cạnh tính nguyên tử

Nếu endpoint có thể được retry, một **idempotency record** có thể dùng khóa:

~~~text
(authenticated_client_id, tenant_id, operation_name, idempotency_key)
~~~

Record lưu thêm **fingerprint của tham số nghiệp vụ**, **operation ID**, **trạng thái xử lý** và **kết quả đã ghi nhận**. Cần định nghĩa fingerprint sao cho không phụ thuộc các trường thay đổi không liên quan, nhưng đủ phát hiện client dùng lại cùng key cho ý định khác.

Một mô hình tối giản:

~~~json
{
  "idempotency_key": "client-42-checkout-901",
  "client_id": "client_42",
  "tenant_id": "org_sun",
  "operation": "checkout.create",
  "request_fingerprint": "sha256-placeholder",
  "operation_id": "op_901",
  "state": "processing"
}
~~~

**sha256-placeholder** chỉ minh họa fingerprint, không phải hash hợp lệ. Với dữ liệu nhạy cảm hoặc entropy thấp, không tự coi hash đơn thuần là dữ liệu công khai an toàn; record cần nằm trong hệ thống có phân quyền phù hợp.

Hợp đồng phải quy định:

- Một key đại diện cho **một ý định nghiệp vụ** và được giữ nguyên khi retry cùng ý định.
- **Cùng key, cùng payload** nhận lại trạng thái/kết quả của operation cũ thay vì tạo side effect mới.
- **Cùng key, payload khác** bị từ chối rõ ràng, ví dụ 409 theo quy ước API.
- **Key đang processing** có hành vi rõ (trả operation ID hoặc báo đang xử lý), không khởi chạy song song một bản khác.
- Thời hạn lưu record và hậu quả khi key hết hạn; giao dịch tài chính có thể cần ràng buộc nghiệp vụ lâu dài hơn TTL ở API.
- Client, tenant và operation là một phần phạm vi định danh; không để hai tenant cùng key nhận kết quả của nhau.

### 10.1. Claim operation phải nguyên tử

Hai request cùng key có thể đến đồng thời hai node. Không nên thực hiện:

~~~text
if not found(idempotency_key):
    create_payment()
    save(idempotency_key)
~~~

Vì cả hai node có thể cùng đọc “chưa có” trước khi tạo payment. Cần **unique constraint** hoặc thao tác ghi có điều kiện nguyên tử cho idempotency record trước khi quyết định thực thi. Nhưng **ghi idempotency record trước side effect** lại tạo tình huống crash giữa hai bước; cần trạng thái processing và quy trình phục hồi, hoặc thiết kế commit cùng transaction cục bộ khi có thể.

Việc request đã có idempotency key **không tự bảo đảm side effect ở nhà cung cấp ngoài thực hiện đúng một lần**. Khi gọi payment provider, nên dùng ID hoặc idempotency key mà chính provider hỗ trợ và có cơ chế tra cứu/đối soát kết quả; không tự tạo lệnh mới khi timeout nếu chưa biết kết quả.

### 10.2. Hành vi retry theo tác vụ

| Loại tác vụ | Hướng retry khi timeout | Điều kiện |
| --- | --- | --- |
| GET thuần đọc | Thường có thể retry có giới hạn | Server/khách chịu được tải, có timeout/backoff |
| PATCH với If-Match | Có thể đọc lại, quyết định theo ETag/version mới | Không tự bỏ precondition hoặc ghi đè bản mới |
| POST tạo đơn | Retry với cùng Idempotency-Key nếu API hỗ trợ | Record và kết quả trùng có phạm vi rõ |
| POST thu tiền | Tra cứu payment ID và dùng cơ chế chống trùng của payment provider | Tránh thu tiền hai lần |
| Batch partial | Retry các item thất bại theo ID/key riêng | Không tạo lại item đã thành công |
| Saga đang compensating | Không tự khởi chạy checkout khác | Theo dõi trạng thái và chính sách bù trừ |

Không phải mọi 5xx đều có thể retry an toàn; lỗi có thể lặp do dữ liệu, cấu hình hoặc đối tác không sẵn sàng. Nên có số lần retry tối đa, exponential backoff, jitter, deadline và khả năng báo lỗi cuối cùng.

## 11. Đồng thời và nhất quán khi nhiều tài nguyên liên quan

Một request có thể cập nhật nhiều tài nguyên **ngay trong cùng database**, nhưng nếu nhiều request cùng chạy, bất biến liên tài nguyên có thể bị vi phạm nếu transaction isolation hoặc cơ chế khóa không phù hợp.

### 11.1. Ví dụ chuyển điểm giữa hai ví

Giả sử hai ví loyalty A và B cùng một database. Một thao tác chuyển 100 điểm cần:

1. Xác định đúng hai ví trong phạm vi tenant được phép.
2. Bảo đảm ví A có đủ điểm.
3. Trừ A và cộng B **trong cùng transaction**.
4. Ghi ledger/transaction ID giúp truy vết và ngăn thực thi trùng.

Nếu hai request cùng trừ điểm từ A, đọc trước rồi ghi sau không có kiểm soát có thể gây âm điểm hoặc mất cập nhật. Cần dùng **conditional update hoặc khóa phù hợp**, giữ thứ tự khóa nhất quán để giảm deadlock, và kiểm tra affected rows. Nếu chuyển điểm vượt tenant hoặc được phép chuyển giữa các tổ chức, hợp đồng phải công bố kiểm soát quyền/ledger và quy tắc đối soát.

### 11.2. Lost update và write skew

- **Lost update:** hai request cùng đọc version cũ rồi ghi; một thay đổi bị che bởi request kia. Dùng optimistic version/ETag hoặc khóa phù hợp.
- **Write skew:** hai transaction đọc một điều kiện chung rồi cập nhật các hàng khác nhau, khiến invariant tổng hợp bị vi phạm ở một số mức isolation. Ví dụ quy tắc “luôn có ít nhất một người trực” nhưng hai người đồng thời xin nghỉ sau khi cùng thấy người còn lại đang trực. Cần isolation/locking/constraint phù hợp với invariant.
- **Deadlock:** hai transaction khóa nhiều tài nguyên theo thứ tự khác nhau. Hệ quản trị có thể hủy một transaction; API cần retry an toàn hoặc báo xung đột, không bỏ qua lỗi rồi trả thành công.

**Atomicity của từng transaction không đồng nghĩa tất cả transaction chạy như một thứ tự tuần tự.** Mức cô lập, cấu trúc dữ liệu và cơ chế điều kiện ghi quyết định có bảo vệ được invariant dưới đồng thời hay không.

### 11.3. Một phản hồi thành công không bảo đảm mọi hệ thống đọc thấy ngay

Sau khi Order Service commit, Search Index hoặc Reporting Service có thể cập nhật chậm hơn. Nếu client ngay lập tức gọi API tìm kiếm, chưa chắc đã thấy đơn mới. Điều này có thể đúng với hợp đồng **eventual consistency**, nhưng dễ gây hiểu lầm nếu chưa được công bố.

Cần trả lời:

- Endpoint **GET theo ID** có hỗ trợ *read-your-writes* sau response thành công không?
- Endpoint tìm kiếm và báo cáo có dữ liệu từ replica hoặc index cập nhật trễ không?
- Có cơ chế phiên bản hoặc checkpoint để client **đợi cho đến khi projection bắt kịp** không?
- Độ trễ có giới hạn cam kết, cảnh báo và cách xử lý khi vượt ngưỡng không?
- Nếu client thấy các trạng thái khác nhau ở các endpoint, nguồn nào là **source of truth**?

Đừng tự khẳng định mọi cách đọc đều nhất quán tức thời chỉ vì một transaction trong hệ thống ghi đã commit.

## 12. Những trường hợp biên khiến hợp đồng nguyên tử bị hiểu sai

### 12.1. Một request gồm nhiều tài nguyên nhưng không cùng nguồn dữ liệu

Ví dụ endpoint cập nhật hồ sơ khách hàng và tạo file hợp đồng:

~~~text
UPDATE customer trong database -> commit
Upload file lên object storage -> thất bại
~~~

Nếu API hứa “cả hồ sơ và file được lưu cùng nhau” nhưng không có cơ chế điều phối/khôi phục, lời hứa đó không được bảo đảm. Có thể thiết kế:

- Lưu trạng thái **pending_document**, upload bất đồng bộ và chỉ công bố **ready** khi file có thể tải.
- Lưu trước object ở vùng tạm, kiểm tra, ghi database rồi có quy trình **garbage collection** cho object mồ côi nếu DB thất bại.
- Dùng workflow có ID rõ và hỗ trợ xóa/cập nhật bù trừ, biết rằng thao tác object storage có thể có độ trễ và chính sách lưu riêng.

Không nên xem **file tồn tại** và **metadata DB đã commit** là một sự kiện nguyên tử nếu hai hệ thống độc lập không cùng giao thức transaction.

### 12.2. Gửi email hoặc webhook trước commit

Nếu email “đơn hàng đã xác nhận” được gửi trước khi DB commit và sau đó transaction rollback, người dùng có thể nhận thông báo về trạng thái không có thật. Tránh phát hiệu ứng bên ngoài trước khi quyết định giao dịch cục bộ được ghi nhận bền vững. Dùng outbox hoặc cơ chế tương đương để lưu **ý định phát sau commit**, đồng thời chấp nhận và xử lý khả năng message trùng.

Ngay cả khi email gửi sau commit, vẫn có trường hợp đã gửi nhưng không nhận được xác nhận từ provider, dẫn đến lần gửi lại. Cần xác định liệu có thể dedup theo notification ID, chấp nhận email trùng hiếm gặp hay dùng quy trình khác; không hứa “email gửi đúng một lần” nếu không có cơ chế phù hợp.

### 12.3. Bù trừ thất bại hoặc không thể bù trừ

Một giao dịch đã thu tiền có thể không thể hoàn tác bằng cách xóa record. Quy trình hoàn tiền thường là **giao dịch mới**, có thời gian xử lý, phí và giới hạn của nhà cung cấp. Nếu hoàn tiền thất bại, hệ thống cần trạng thái và quy trình xử lý thật, chẳng hạn **refund_pending** hoặc **manual_review**; không được báo checkout đã hủy hoàn toàn.

Trạng thái “đã bù trừ” cũng có thể chưa trả hệ thống về **đúng cùng trạng thái ban đầu**. Ví dụ giữ hàng rồi thả hàng có thể làm thay đổi thứ tự ưu tiên, chính sách phân phối hoặc lịch sử audit. Vì vậy saga cam kết **tính đúng nghiệp vụ theo quy tắc bù trừ**, không phải rollback như transaction DB.

### 12.4. Một API đã trả lỗi nhưng side effect vẫn xảy ra

Ví dụ payment provider xử lý thành công nhưng gateway trả 504. Nếu client tự hiểu 504 là “tiền chưa bị trừ” rồi gửi lại lệnh với key mới, có thể bị thu hai lần.

Hợp đồng cần cung cấp một trong những cách phục hồi:

- Retry **cùng idempotency key** trong khoảng thời gian được hỗ trợ.
- Truy vấn **operation ID / payment ID** đã được xác định ổn định.
- Hỗ trợ tra cứu theo **client reference** không trùng.
- Đối soát bất đồng bộ bằng webhook đã xác minh và API truy vấn trạng thái.

Không yêu cầu client “đơn giản cứ gửi lại request mới” khi trạng thái tác dụng phụ chưa chắc chắn.

### 12.5. Bỏ qua lỗi một item rồi tiếp tục có thể gây sai dữ liệu

Với batch thay đổi **giá và thuế** của một invoice, hai item có thể phụ thuộc chặt vào nhau. Nếu giá được cập nhật mà thuế thất bại, dữ liệu trở nên sai dù từng item độc lập về mặt kỹ thuật. Cần thiết kế **đơn vị nguyên tử theo invariant** (ví dụ cả dòng invoice và tổng thuế cùng một transaction), thay vì mặc định batch nào cũng được partial success.

### 12.6. Một request có thể bị xử lý hai lần ngay cả khi server không gửi hai response

Client retry, load balancer retry, queue redelivery, timeout hoặc operator chạy lại job đều có thể tạo lặp. Một request có transaction hoàn chỉnh vẫn có thể chạy lại **một transaction mới** và tạo tài nguyên khác. Do đó, ngoài atomicity cần **định danh nghiệp vụ, idempotency và cơ chế dedup** ở mỗi ranh giới có khả năng lặp.

## 13. Checklist thiết kế hợp đồng API nhiều tài nguyên

Khi thêm một endpoint, nên quyết định rõ từng điểm thay vì chỉ đặt tên “atomic API”:

| Câu hỏi thiết kế | Quyết định phải công bố hoặc thực thi |
| --- | --- |
| **Đơn vị nghiệp vụ là gì?** | Một đơn hàng, một lô hàng, một lần hoàn tiền, hay một batch nhiều item? |
| **Những tài nguyên nào thay đổi?** | Xác định mỗi bảng, service, provider và side effect |
| **Những bất biến nào bắt buộc đúng ngay?** | Tổng tiền, tồn kho, tenant, số dư, quan hệ và trạng thái |
| **Ranh giới nguyên tử vật lý ở đâu?** | Một transaction, nhiều transaction, tác vụ có bù trừ, hoặc partial |
| **Kết quả khi lỗi giữa chừng là gì?** | Rollback, trạng thái trung gian, compensating, recovery_required |
| **Khi nào server trả HTTP response?** | Sau commit cục bộ, sau workflow hoàn tất hay chỉ sau khi tiếp nhận bền vững |
| **Client quan sát kết quả bằng gì?** | Resource URI, operation ID, status endpoint, webhook xác thực |
| **Retry có an toàn không?** | Idempotency key, unique constraint, expected version, dedup ở downstream |
| **Hai request đồng thời được xử lý thế nào?** | Isolation level, lock, conditional write, thứ tự hoặc conflict |
| **Có thể thành công một phần không?** | Trả trạng thái từng item, quy tắc batch và checkpoint |
| **Thao tác bù trừ có chắc thành công không?** | Cần retry, kiểm soát trùng, trạng thái lỗi cuối, hỗ trợ vận hành |
| **Thông điệp có thể trùng/sai thứ tự không?** | Event ID, inbox/outbox, version và kiểm tra bất biến consumer |
| **Dữ liệu đọc sau ghi có đồng nhất không?** | Source of truth, read replica, search index và độ trễ |
| **Quyền và tenant được kiểm tra ở đâu?** | Mỗi transaction, message và thao tác qua tài nguyên khác |
| **Hệ thống hoạt động ra sao khi phụ thuộc lỗi?** | Timeout, circuit breaker, dead-letter, fail-safe và đối soát |

### 13.1. Ma trận chọn cách thực thi

| Bối cảnh | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Tạo hóa đơn và các dòng hóa đơn trong một database | **Một transaction DB**, validation và constraint | Có bất biến liên bảng, rollback khả thi |
| Trừ và cộng số dư giữa hai ví trong cùng database | **Một transaction** với kiểm soát đồng thời | Không được commit chỉ một phía |
| Import 50.000 dữ liệu độc lập | **Chunking và partial results** hoặc async job | Transaction rất lớn dễ tốn kém; cho retry phần thất bại |
| Tạo đơn, giữ hàng, thu tiền ở ba service | **Saga + trạng thái + idempotency**, có outbox nếu phù hợp | Không có transaction chung mặc định |
| Ghi trạng thái DB và phát event cho báo cáo | **Transactional outbox + consumer idempotent** | Không muốn commit DB nhưng mất ý định phát event |
| Cập nhật một tài nguyên từ nhiều client | **Version/If-Match/conditional write** | Phòng lost update, bảo toàn ý định của caller |
| Công việc chạy nhiều phút | **202 + operation resource + deadline/compensation** | HTTP response không nên bị giữ đến hết workflow |

Đây là **gợi ý ban đầu**, không thay thế phân tích workload, đặc tính transaction thực tế, khả năng phục hồi và yêu cầu pháp lý/nghiệp vụ của hệ thống.

## 14. Kiểm thử tính nguyên tử và khả năng phục hồi

Bài kiểm thử tốt phải xác minh cả **database state, thông điệp, tác dụng phụ, kết quả quan sát và đường retry**. Chỉ kiểm tra HTTP 200/500 không đủ để chứng minh không có cập nhật một nửa.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Một dòng invoice không hợp lệ trong batch all-or-nothing | Không có invoice line hoặc tổng tiền nào bị ghi một phần |
| Constraint DB thất bại sau lệnh ghi thứ nhất | Transaction rollback toàn bộ thay đổi thuộc ranh giới |
| Hai request đồng thời giữ cùng lượng tồn kho còn ít | Không oversell; điều kiện ghi/cô lập được bảo vệ |
| Hai PATCH cùng If-Match từ một ETag | Chỉ request hợp lệ theo điều kiện thành công; request còn lại nhận 412 |
| Hai POST cùng Idempotency-Key đến hai node | Chỉ một operation được tạo; request kia lấy kết quả/trạng thái tương ứng |
| Cùng key với payload khác | Từ chối dùng lại key cho nghiệp vụ khác |
| Request timeout sau khi DB commit | Client có thể truy vấn/retry theo key mà không tạo tài nguyên trùng |
| Worker outbox crash trước khi publish | Event còn khả năng được phát sau khi phục hồi |
| Worker outbox crash sau khi publish nhưng trước khi đánh dấu | Consumer không tạo tác dụng phụ trùng khi event được phát lại |
| Payment provider timeout sau khi có thể đã thu tiền | Không tự tạo lệnh thu mới; đối soát hoặc dùng provider idempotency |
| Inventory giữ hàng xong, payment từ chối | Bù trừ giữ hàng và cập nhật trạng thái, hoặc báo recovery_required |
| Bù trừ release bị retry | Không cộng tồn kho nhiều lần |
| Batch partial có item lỗi | Các item thành công vẫn đúng; response xác định rõ từng kết quả |
| Batch all-or-nothing có item lỗi | Không có tác dụng phụ của item đã validate trước đó |
| Message đến trùng hoặc đảo thứ tự | Consumer không ghi đè trạng thái mới bằng event cũ |
| API 202 rồi worker chết | Operation vẫn có trạng thái có thể phục hồi; không biến mất im lặng |
| Tenant khác thử dùng operation ID | Không đọc hoặc điều khiển tác vụ ngoài quyền |
| Đọc ngay từ search index sau khi DB commit | Hành vi trễ/consistency đúng với hợp đồng đã công bố |
| Database deadlock hoặc transaction serialization failure | Có rollback và retry an toàn/HTTP error đúng chính sách |

### 14.1. Tiêm lỗi đúng vị trí

Để thực sự kiểm chứng hợp đồng, cần tạo lỗi ở **trước commit**, **sau commit nhưng trước response**, **trước publish**, **sau publish nhưng trước ack**, **khi nhận callback trùng**, **khi bù trừ** và **khi hai worker cùng xử lý operation**.

Ví dụ với một workflow:

~~~text
T0: Request được xác thực và ủy quyền
T1: Transaction ghi operation và outbox commit
T2: Worker gửi lệnh giữ tồn kho
T3: Inventory trả reservation ID
T4: Worker gửi lệnh thanh toán
T5: Payment provider xử lý hoặc timeout
T6: Order Service ghi trạng thái kết quả
T7: Notification Service nhận event
~~~

Thử crash ở mọi khoảng **T1–T7**, sau đó chạy lại đúng workflow để xem có **mất operation**, **trùng giữ hàng**, **trùng thu tiền**, **trùng event** hoặc **bỏ sót bù trừ** hay không. Từng side effect cần một ID có thể truy vết và cơ chế thực thi lại an toàn ở ranh giới thích hợp.

### 14.2. Quan sát vận hành

Nên theo dõi số operation đang **processing**, tuổi operation lâu nhất, tỷ lệ **recovery_required**, số lần retry, xung đột version, độ trễ từ outbox tới consumer, số sự kiện trùng và số bước bù trừ thất bại.

Log có thể lưu **operation_id**, **request_id**, tenant đã được ủy quyền, trạng thái trước/sau và loại lỗi. Không nên đưa bearer token, dữ liệu thẻ, khóa idempotency nhạy cảm hoặc payload người dùng đầy đủ vào log không kiểm soát. Định danh duy nhất ngẫu nhiên không nên được dùng trực tiếp làm label metric gây cardinality quá lớn.

## 15. Bài tập tình huống: một request, ba loại cam kết

Một nền tảng thương mại điện tử cung cấp **POST /v1/checkouts**. Các thao tác dự kiến:

1. Tạo order trong database A.
2. Giữ 3 sản phẩm tại Inventory Service có database B.
3. Thu 750.000 VND qua Payment Provider.
4. Ghi điểm thưởng tại Loyalty Service.
5. Gửi email xác nhận.

Trong một lần gọi, order đã tạo, tồn kho đã giữ, nhưng lệnh thanh toán timeout. Client không nhận được response vì đường truyền bị ngắt. Ba phút sau, khách hàng bấm “Thanh toán lại”, khiến hệ thống gửi yêu cầu tương tự.

Hãy thiết kế **ba phương án** và giải thích ưu/nhược:

**Phương án 1 — Cố gắng xử lý đồng bộ.** Server chỉ trả thành công khi thanh toán và giữ hàng đã được xác nhận. Khi một service thất bại, điều gì có thể rollback thực sự? Có thể hứa atomicity xuyên mọi thành phần không? Response timeout sẽ khiến client xử lý ra sao?

**Phương án 2 — Workflow bất đồng bộ.** Server trả 202 với operation ID sau khi ghi nhận yêu cầu bền vững. Những trạng thái nào cần có? Khi payment timeout, làm thế nào đối soát trước khi quyết định hủy hoặc hoàn tất? Ai chịu trách nhiệm bù trừ nếu giữ hàng đã thành công?

**Phương án 3 — Phân rã hợp đồng.** Client tạo cart/quote, xác nhận giá, yêu cầu giữ hàng và chỉ sau đó gọi thanh toán theo các bước có ranh giới riêng. Cần đảm bảo điều gì với expiry, phiên bản giá, reservation ID và quyền truy cập để các bước không xung đột?

Sau đó, hãy trả lời:

1. **HTTP 202** có cho phép client hiển thị “Đã thanh toán thành công” ngay không?
2. Nếu hai POST cùng Idempotency-Key đến hai node đồng thời, cần cơ chế nào ở nơi lưu operation?
3. Vì sao không thể suy ra payment chưa thực hiện từ **timeout**?
4. Nếu bước giữ hàng đã commit rồi Loyalty Service thất bại, bù trừ là gì và có bảo đảm hoàn nguyên tức thời không?
5. Nếu gửi email sau khi DB commit nhưng worker crash sau publish, làm sao hạn chế email trùng?
6. Nếu client mở trang danh sách đơn ngay sau response 202 và chưa thấy đơn trong search index, đó là vi phạm hợp đồng hay là độ trễ đã được cho phép?

**Hướng giải tham khảo:** Nên chọn ranh giới transaction cục bộ để ghi operation/order và outbox, dùng workflow có trạng thái và ID ổn định cho mỗi lần checkout, giữ cùng idempotency key khi retry cùng ý định, tra cứu payment provider trước khi tạo lệnh thu mới, và có compensating action với reservation ID không tạo tác dụng phụ lặp. Response 202 chỉ là đã tiếp nhận để xử lý, không xác nhận thanh toán. Việc hiển thị ngay từ search index phụ thuộc chính sách read-after-write/eventual consistency đã công bố; client có thể ưu tiên đọc operation resource làm nguồn trạng thái của workflow.

## 16. Tóm tắt: nói chính xác điều gì là nguyên tử

- **Một request HTTP không đồng nghĩa một transaction.** Mọi lời hứa all-or-nothing phải nêu rõ tài nguyên và ranh giới thực thi.
- **Trong một database**, transaction, constraint và cơ chế đồng thời thích hợp có thể bảo vệ nhiều thay đổi liên quan; atomicity không thay thế kiểm tra invariant hoặc isolation.
- **Batch nhiều item** phải chọn và công bố all-or-nothing hay partial success, cùng định nghĩa response và retry.
- **Qua nhiều service**, saga, outbox, idempotency và trạng thái bất đồng bộ thường giúp hệ thống phục hồi; bù trừ không phải rollback hoàn hảo.
- **HTTP 201, 200, 202 hay 5xx** đều phải được diễn giải theo hợp đồng và trạng thái thực tế; timeout không cho biết chắc chắn side effect đã xảy ra hay chưa.
- **Retry và đồng thời** cần idempotency key, unique constraint, version/ETag hoặc điều kiện cập nhật, cùng sự bảo vệ ở downstream.
- **Tính nhất quán quan sát được** có thể khác nhau giữa nguồn ghi và search/reporting; hãy công bố thời điểm hoàn tất, cách tra cứu và giới hạn độ trễ.

**Nguyên tắc thiết kế:** Trước khi cam kết “request này nguyên tử”, hãy hỏi: **nguyên tử đối với tài nguyên nào, được bảo đảm bởi cơ chế nào, trong bao lâu, và client phải làm gì khi chỉ nhận được timeout hoặc trạng thái trung gian?** Một hợp đồng trả lời được bốn câu hỏi đó đáng tin cậy hơn nhiều so với một HTTP response đơn giản che giấu các bước phía sau.
