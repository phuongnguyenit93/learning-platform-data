# Bảo vệ tài nguyên trước truy vấn tốn kém và hành vi khai thác luồng nghiệp vụ

## 1. Một request hợp lệ vẫn có thể gây hại

Giả sử một API tích hợp cung cấp hai chức năng:

- Tìm kiếm đơn hàng theo bộ lọc, sắp xếp và phân trang.
- Giữ hàng trong kho trong thời gian ngắn trước khi khách hoàn tất thanh toán.

Hai request sau đều có thể được gửi bởi một client đã xác thực:

~~~http
GET /v1/orders?limit=100000&sort=customerName&include=items,payments,history HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
POST /v1/inventory-holds HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "sku": "SKU-501",
  "quantity": 1,
  "requestedHoldSeconds": 3600
}
~~~

Request tìm kiếm có thể buộc server đọc, sắp xếp, kết hợp và serialize quá nhiều dữ liệu. Request giữ hàng có thể hợp cú pháp và được cấp quyền nhưng, nếu bị lặp liên tục, có thể khiến hàng bị giữ mà không được mua, làm giảm khả năng phục vụ những khách hàng khác.

**Chặn SQL injection hoặc kiểm tra access token chưa giải quyết được hai rủi ro này.** Input vẫn có thể hợp lệ về cú pháp, người gọi vẫn có thể được phép sử dụng endpoint, nhưng **chi phí xử lý** hoặc **tần suất thực hiện một hành vi nghiệp vụ** vượt khỏi mục tiêu mà API được thiết kế.

Bài này thuộc chương **“Bảo vệ API trước đầu vào và lưu lượng không tin cậy”** trong module **INTEGRATION_API_FUNDAMENTALS**. Vì API là **hợp đồng giao tiếp giữa các hệ thống**, cần làm rõ không chỉ request/response và mã HTTP, mà còn **giới hạn tài nguyên, quy tắc trạng thái nghiệp vụ, quota, chống lặp, hành vi phục hồi và các điều kiện bảo mật**.

### Sau bài học, bạn có thể

1. Nhận diện request gây chi phí cao về CPU, bộ nhớ, cơ sở dữ liệu, băng thông hoặc dịch vụ bên ngoài.
2. Phân biệt **validation**, **rate limiting**, **quota**, **giới hạn đồng thời**, **giới hạn chi phí** và **business-flow protection**.
3. Thiết kế phòng vệ cho tìm kiếm, lọc phức tạp, phân trang sâu, truy vấn GraphQL, export và batch.
4. Bảo vệ quy trình giữ hàng, đặt chỗ, ưu đãi, OTP, mời người dùng và thanh toán khỏi tự động hóa hoặc lặp ngoài ý muốn.
5. Xử lý các trường hợp chạy đồng thời, retry, idempotency, 429, 409, 412, 422 và 503 đúng ngữ nghĩa.
6. Tổ chức kiểm thử, quan sát và xử lý sự cố mà không gây thiệt hại cho người dùng hợp lệ.

## 2. Hai lớp rủi ro: tiêu thụ tài nguyên và lạm dụng quy trình

### 2.1. Truy vấn tốn kém

Một thao tác có thể tiêu tốn tài nguyên quá mức vì:

- Đọc quá nhiều dòng hoặc trường dữ liệu.
- Sắp xếp trên cột không có index thích hợp.
- Phân trang với offset quá sâu.
- Kết hợp nhiều bảng hoặc gọi nhiều service phụ thuộc.
- Bộ lọc lồng sâu, phép tìm kiếm hoặc biểu thức phức tạp.
- Truy vấn GraphQL có chiều sâu hoặc số lượng node lớn.
- Trả dữ liệu lớn, nén/giải nén hoặc serialize tốn CPU.
- Export/report cần tổng hợp khối lượng lớn.
- Thực hiện lặp quá nhiều request nhỏ khiến tổng chi phí tăng.

Rủi ro gồm **Resource Exhaustion**, tăng độ trễ, tăng chi phí tài nguyên, timeout và làm suy giảm chất lượng cho những người dùng khác. Trong OWASP API Security Top 10 (2023), nhóm này gần với **API4: Unrestricted Resource Consumption**.

### 2.2. Khai thác luồng nghiệp vụ

Một hành vi có thể gây hại cho nghiệp vụ ngay cả khi nó không dùng nhiều CPU. Ví dụ:

- Tạo nhiều lượt **giữ hàng/giữ vé** nhưng không hoàn tất mua.
- Sử dụng lại mã ưu đãi vượt chính sách.
- Gửi quá nhiều yêu cầu **SMS/OTP** khiến phát sinh chi phí.
- Tạo hàng loạt lời mời, tài khoản dùng thử hoặc yêu cầu hoàn tiền.
- Thực hiện bước “xác nhận” mà chưa thỏa điều kiện của bước trước.
- Lặp thao tác thanh toán/đặt hàng sau timeout, gây tác dụng phụ trùng.
- Dùng nhiều tài khoản để vượt giới hạn theo một tài khoản.

Nhóm này gần với **API6: Unrestricted Access to Sensitive Business Flows** trong OWASP API Security Top 10 (2023). **Tên nhóm không thay cho phân tích nghiệp vụ cụ thể**: cần hiểu tài nguyên kinh tế hoặc trải nghiệm người dùng nào đang bị tác động.

### 2.3. Hai lớp rủi ro có thể xuất hiện cùng lúc

| Tình huống | Chi phí kỹ thuật | Hậu quả nghiệp vụ |
| --- | --- | --- |
| Tìm kiếm hàng triệu đơn bằng nhiều bộ lọc nặng | Database/CPU/IO cao | Người dùng khác chậm hoặc không lấy được dữ liệu |
| Giữ hàng một chiếc mỗi giây | Mỗi request có thể rẻ | Tồn kho có thể bị giữ hết dù không có giao dịch thật |
| Gửi OTP liên tục | Gọi nhà cung cấp SMS tốn tiền | Người dùng bị làm phiền, tăng gian lận |
| Tạo nhiều báo cáo lớn | CPU, lưu trữ, hàng đợi | Người dùng hợp lệ bị kẹt job |
| Thử áp dụng mã giảm giá nhiều lần | Có thể rẻ từng request | Vượt hạn mức khuyến mại hoặc dò ra quy tắc nội bộ |

**Điểm chung:** một request hợp lệ không có nghĩa **tổng hành vi** đã được cho phép hoặc chấp nhận về chi phí.

## 3. Xây threat model từ tài nguyên và mục đích nghiệp vụ

Không thể bảo vệ bằng một ngưỡng `100 requests/minute` áp cho mọi endpoint. Trước hết cần mô hình hóa **ai gọi gì, tạo chi phí ở đâu và điều gì phải luôn đúng**.

### 3.1. Những tài nguyên cần bảo vệ

| Tài nguyên | Vì sao có giá trị/giới hạn? | Dấu hiệu quá tải |
| --- | --- | --- |
| CPU | Parse, nén, tìm kiếm, mã hóa, tổng hợp | CPU cao, latency tăng |
| RAM | Buffer, kết quả trung gian, cache, job | GC nhiều, OOM |
| DB connections | Số kết nối và transaction hữu hạn | Pool cạn, timeout |
| DB IO/locks | Scan, sort, join, lock bản ghi | Query chậm, deadlock, lock wait |
| Network | Response lớn, fan-out, upload | Băng thông tăng, proxy timeout |
| Hàng đợi/job worker | Số job có thể xử lý mỗi khoảng | Queue age, retry backlog tăng |
| Dịch vụ bên ngoài | SMS, email, payment, geocoding | Chi phí tiền, quota đối tác |
| Tài nguyên nghiệp vụ | Hàng tồn kho, slot đặt chỗ, coupon, hạn mức | Người dùng thật không còn khả năng giao dịch |

Đặc biệt, **tài nguyên nghiệp vụ không đo hoàn toàn bằng CPU**. Một request giữ chỗ rất nhẹ có thể chiếm slot hiếm.

### 3.2. Những chủ thể cần phân biệt

- Người dùng chưa xác thực và người dùng đã xác thực.
- API client/đối tác hợp lệ theo `client_id`.
- Tenant/tổ chức sử dụng chung hạ tầng.
- Người dùng hoặc tài khoản có hành vi bất thường.
- Job nội bộ, integration service, retry từ SDK/gateway.
- Nhiều tài khoản/định danh được điều khiển bởi một nhóm tự động hóa.

Đừng cho rằng **đã xác thực là có thiện chí**. Tài khoản hợp lệ có thể bị chiếm dụng, bị lỗi script hoặc sử dụng API theo cách ngoài dự kiến.

### 3.3. Đặt câu hỏi về bất biến nghiệp vụ

Ví dụ với luồng giữ hàng:

1. Mỗi đơn có thể giữ tối đa bao nhiêu item?
2. Một người/tenant có thể giữ tối đa bao nhiêu đơn hoặc tổng số lượng?
3. Một SKU hiếm được phép giữ tối đa bao nhiêu phần trăm tồn?
4. Giữ hàng có thời hạn bao lâu và có cho gia hạn không?
5. Đơn đã thanh toán có bị tạo thêm lượt giữ không?
6. Hủy đơn, timeout và retry có giải phóng/giữ đúng trạng thái không?
7. Nhiều request đồng thời có thể vượt tồn hay không?

Với OTP, bất biến khác: số tin trong một khoảng, chi phí theo tài khoản/điện thoại/thiết bị và chống cấp lại vô hạn. **Mỗi quy trình phải có threat model riêng**.

## 4. Dùng ngân sách tài nguyên thay vì chỉ đếm số request

Hai request cùng đếm là **một lần gọi** nhưng chi phí có thể khác rất xa:

~~~text
GET /v1/orders/ord-501
GET /v1/orders?limit=100&include=items,payments,history
~~~

Request đầu có thể đọc một đơn theo ID. Request thứ hai có thể đọc một trăm đơn, nhiều quan hệ và dữ liệu lịch sử.

### 4.1. Ngân sách theo nhiều chiều

Một hợp đồng có thể giới hạn:

- **Request rate:** số request trong một khoảng.
- **Request complexity:** số điều kiện, độ sâu, trọng số trường hoặc số phần tử.
- **Concurrent operations:** số request/job đang chạy.
- **Data volume:** số bản ghi, byte và trang trả về.
- **Total work:** tổng đơn vị chi phí trong một khoảng theo client/tenant.
- **Business quota:** số OTP, số giữ chỗ, lượt dùng ưu đãi, số export.
- **Deadline:** thời gian xử lý tối đa của một operation.

Không một chiều nào bao trùm tất cả. Ví dụ rate limit có thể chặn spam nhiều request nhỏ nhưng **không chặn một request truy vấn cực nặng**.

### 4.2. Mô hình “cost units” minh họa

Giả sử API quy định mô hình ước tính:

~~~text
cost(request) =
    1
  + 1 * pageSize
  + 5 * numberOfExpensiveIncludes
  + 2 * numberOfFilterGroups
~~~

Với `pageSize=20`, một quan hệ đắt và hai nhóm lọc:

~~~text
cost = 1 + 20 + 5 + 4 = 30 units
~~~

Đây là **mô hình nội bộ minh họa**, không phải công thức chuẩn HTTP. Thực tế cost cần được đo/điều chỉnh theo query plan, DB, số fan-out và cấu trúc dữ liệu. Không suy đoán rằng một trường `include` luôn tốn đúng 5 units.

### 4.3. Kiểm soát trước và sau khi thực thi

- **Trước thực thi:** kiểm tra page size, độ sâu, whitelist sort/filter, số phép lồng, giới hạn quota.
- **Trong thực thi:** đặt timeout, giới hạn tài nguyên/kết quả, ràng buộc concurrency, hỗ trợ hủy query.
- **Sau thực thi:** ghi metrics về chi phí thực, cập nhật mô hình và phát hiện outlier.
- **Ở downstream:** giới hạn fan-out và ngân sách riêng cho mỗi dependency.

Không được chờ đến lúc trả response mới kiểm tra giới hạn tài nguyên, vì lúc đó thiệt hại đã xảy ra.

## 5. Giới hạn đầu vào có thể làm truy vấn bùng nổ chi phí

### 5.1. Pagination: limit và offset

Không nhận `limit=100000` chỉ vì nó parse được thành số nguyên.

~~~http
GET /v1/orders?limit=50&offset=100 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Một hợp đồng có thể đặt:

~~~text
defaultLimit = 20
maxLimit = 100
maxOffset = 10000
~~~

Các con số chỉ là ví dụ. Server cần validate `limit` là số nguyên dương, `offset` là số nguyên không âm, không tràn số và không vượt phạm vi cho phép.

**Offset rất sâu** có thể đòi hỏi DB duyệt hoặc bỏ qua nhiều hàng trước khi trả một trang nhỏ. Nếu use case là duyệt liên tục dữ liệu lớn, **cursor/keyset pagination** thường hữu ích hơn, nhưng vẫn cần kiểm soát số trang, timeouts và quyền truy cập.

### 5.2. Nhiều bộ lọc, OR và sort đắt

Ví dụ:

~~~http
GET /v1/orders?sort=customerDisplayName&status=ACTIVE&include=items,history,paymentSummary HTTP/1.1
Host: api.example.com
~~~

Server nên công bố:

- Danh sách **sort keys** được hỗ trợ.
- Những bộ lọc nào được kết hợp và giới hạn số lượng.
- Các quan hệ `include` được phép và chi phí thực tế.
- Giới hạn độ sâu, số nhóm điều kiện và số phần tử trong danh sách.
- Những tổ hợp truy vấn không được hỗ trợ vì quá tốn kém.

Không dựng SQL bằng cách nối trực tiếp `sort`, tên cột hoặc filter từ query. Dùng **whitelist các trường có thể sắp xếp** và parameterized query; đồng thời tối ưu index theo mô hình truy vấn thật.

### 5.3. Tìm kiếm toàn văn và biểu thức chính quy

Một endpoint nhận `regex`, wildcard hoặc query DSL do client gửi có thể làm tăng chi phí CPU/IO. Nếu không thật sự cần, hãy giới hạn về **chuỗi tìm kiếm thông thường** với tính năng có thể dự đoán.

Nếu thật sự hỗ trợ regex hoặc biểu thức phức tạp, cần:

- Giới hạn độ dài pattern và phạm vi dữ liệu quét.
- Dùng engine/cấu hình tránh hành vi không giới hạn.
- Áp dụng timeout và complexity policy.
- Kiểm soát các toán tử, recursive wildcard và nesting.
- Tránh lộ chi tiết nội bộ query engine trong thông báo lỗi.

Đừng coi “ký tự hợp lệ” là bằng chứng rằng **biểu thức không tốn kém**.

### 5.4. Export, batch, count và aggregate

Các tham số như `includeAll=true`, `export=true`, `groupBy=*` hoặc `countExact=true` có thể đổi một request nhẹ thành truy vấn toàn bộ dữ liệu.

Nên phân biệt:

- **List API:** trang nhỏ, phản hồi nhanh.
- **Export API:** job bất đồng bộ, hạn mức riêng, quota/concurrency rõ.
- **Aggregate/report API:** các chiều tính toán được kiểm soát và có giới hạn.
- **Batch API:** giới hạn số phần tử và số thao tác, có quy tắc partial failure.

Cách giới hạn phải nằm trong **hợp đồng API**, không chỉ cấu hình ẩn của database.

## 6. Truy vấn GraphQL: kiểm soát độ sâu và số node

GraphQL cho client chọn trường cần lấy nhưng cũng cho phép tạo truy vấn lồng nhau. Một query hợp lệ về cú pháp có thể gây nhiều phép truy xuất:

~~~graphql
query {
  customers(first: 50) {
    nodes {
      id
      orders(first: 50) {
        nodes {
          id
          items(first: 50) {
            nodes {
              sku
            }
          }
        }
      }
    }
  }
}
~~~

Nếu mọi tầng đều có tối đa 50 phần tử, kích thước lý thuyết của một phép duyệt lồng có thể tăng mạnh. Số trường nhìn trên màn hình không phản ánh đầy đủ tổng công việc ở resolver, DB và downstream.

### 6.1. Biện pháp phù hợp

1. **Giới hạn depth** của truy vấn.
2. **Giới hạn breadth/list size** ở mọi field có danh sách, không chỉ root.
3. **Tính độ phức tạp có trọng số**, kể cả đối với resolver đắt.
4. **Giới hạn alias, fragment expansion** và số operation theo chính sách.
5. Sử dụng batching/DataLoader hoặc truy vấn gộp để giảm **N+1 query**.
6. Đặt concurrency, timeout và tổng ngân sách theo caller/tenant.
7. Bảo đảm field-level authorization vẫn được áp dụng ở từng resolver.

Ví dụ khai báo budget minh họa:

~~~text
maxDepth = 6
maxComplexityUnits = 500
maxListItemsPerField = 100
maxConcurrentRequestsPerTenant = 10
~~~

Không có bộ số chung cho mọi GraphQL API; cần benchmark và công bố chính sách có ý nghĩa với client.

### 6.2. Persisted queries và allowlisting

Với một số tích hợp đóng hoặc ứng dụng đã biết trước query, **persisted queries / allowlisted operations** có thể giảm bề mặt nhận truy vấn tùy ý. Tuy nhiên, một operation đã được allowlist **vẫn cần kiểm soát biến đầu vào**: `first=1000000` hoặc filter nặng vẫn có thể làm nó tốn kém.

### 6.3. Complexity không thay phân quyền

Một GraphQL query có cost thấp vẫn không được phép đọc thông tin của tenant khác. Và một query của quản trị viên có đủ quyền **vẫn phải chịu giới hạn tài nguyên** để bảo vệ những người dùng khác.

## 7. Tối ưu tầng dữ liệu và tránh fan-out không kiểm soát

Giới hạn request có ích nhưng không thể thay việc **thiết kế truy vấn hiệu quả**.

### 7.1. Index, projection và sort

Trên một bảng đơn hàng, ví dụ SQL theo tenant và trạng thái:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

Điều kiện phân quyền/tenant được áp dụng **trong truy vấn**, không đọc cả bảng rồi lọc trong memory. Truy vấn chỉ lấy các trường cần trả thay vì `SELECT *`. Cần index phù hợp với workload thực tế; không tự suy ra một index luôn tối ưu mọi DBMS.

### 7.2. N+1 query

Nếu API trả 100 đơn rồi mỗi đơn lại gọi DB một lần để lấy items, số truy vấn có thể tăng từ một vài lệnh thành hơn 100 lệnh. Thêm quan hệ lồng nhau làm tình hình tệ hơn.

Cân nhắc **batch loading, join/projection hợp lý, cache đúng phạm vi quyền** và giới hạn `include`. Đo **số truy vấn/response** cùng latency p95/p99 để phát hiện regression.

### 7.3. Fan-out tới service phụ thuộc

Một request “xem chi tiết đơn” có thể gọi:

~~~text
Orders API
  -> Payment Service
  -> Inventory Service
  -> Shipping Service
  -> Customer Service
~~~

Nếu mỗi service lại gọi nhiều service khác, chi phí tăng theo cây phụ thuộc. Cần:

- **Timeout và deadline** từ request gốc truyền xuống downstream.
- **Concurrency cap** cho từng dependency.
- **Bulkhead** để một downstream chậm không chiếm hết worker pool.
- **Circuit breaker** và fallback có chủ đích khi phù hợp.
- Cache/projection hoặc response tối giản nếu một số trường không cần thiết.
- Tránh retry nhiều tầng khiến một request ban đầu nhân thành nhiều request con.

### 7.4. Cache vừa giúp hiệu năng vừa tạo rủi ro

Có thể cache catalog công khai hoặc kết quả tổng hợp ổn định để giảm tải. Tuy nhiên, cache của dữ liệu cá nhân phải **phân vùng quyền/tenant** và tuân thủ chính sách HTTP. Cache key không đúng có thể gây rò rỉ, còn cache stampede có thể đẩy tải đột biến vào database.

Không dùng cache để che sự thiếu phân quyền hoặc để lưu raw access token.

## 8. Rate limiting: hạn chế tần suất nhưng không định nghĩa mọi chi phí

**Rate limiting** giới hạn số hoặc trọng số request một chủ thể có thể tạo trong một cửa sổ hoặc theo tốc độ trung bình.

Ví dụ chính sách:

~~~text
GET /v1/orders:
  120 requests / minute / API client

POST /v1/otp/send:
  3 sends / 10 minutes / verified phone
  cùng các giới hạn theo tài khoản và nguồn gọi
~~~

Các số trên chỉ là ví dụ minh họa. **Ngưỡng OTP không thể áp dụng mặc định cho mọi sản phẩm** và cần xét người dùng hợp lệ, nguy cơ SMS abuse, nhà cung cấp và khả năng tiếp cận.

### 8.1. Các cách tính phổ biến

| Kỹ thuật | Đặc tính chính | Điểm cần lưu ý |
| --- | --- | --- |
| Fixed window counter | Đếm trong khoảng cố định | Có thể dồn lưu lượng ở ranh giới hai cửa sổ |
| Sliding window | Giảm vấn đề ranh giới | Tăng chi phí ghi nhận/truy vấn |
| Token bucket | Cho phép burst có giới hạn và nạp token theo tốc độ | Cần thiết kế dung lượng bucket, tốc độ nạp, đồng bộ |
| Leaky bucket / queue smoothing | San phẳng tốc độ xử lý | Có thể tăng độ trễ, queue vẫn phải giới hạn |
| Weighted cost limiter | Trừ điểm theo request cost | Cần mô hình chi phí và đo thực tế |

Ví dụ **token bucket**:

~~~text
capacity = 20 tokens
refillRate = 2 tokens/second

GET /orders/{id}            cost 1 token
GET /orders?limit=100        cost 8 tokens
POST /reports/export         cost 10 tokens

Nếu bucket không đủ token:
    từ chối / hoãn theo hợp đồng
~~~

Cơ chế này không phải công thức chuẩn HTTP. Đây là cách minh họa **request đắt phải chịu mức giá cao hơn** thay vì mọi request luôn tốn một đơn vị.

### 8.2. Theo định danh nào?

Giới hạn theo một tiêu chí duy nhất thường chưa đủ:

- IP có thể đại diện nhiều người sau NAT, văn phòng hoặc mạng di động.
- API key có thể dùng chung cho nhiều tác vụ.
- User ID có thể bị tạo nhiều tài khoản.
- Tenant có thể có nhiều user và service cùng tiêu thụ ngân sách.
- Một tài nguyên khan hiếm có thể bị nhiều caller chiếm giữ.

Do đó có thể cần các giới hạn **nhiều tầng**: theo IP/source khi chưa xác thực, API client, account, tenant, endpoint, tài nguyên nghiệp vụ và tổng hệ thống.

**Không nên lấy một tín hiệu như IP làm bằng chứng tuyệt đối về danh tính**, vì có thể gây chặn nhầm người dùng hợp lệ.

### 8.3. Đồng bộ giới hạn trên nhiều instance

Một ứng dụng chạy trên mười máy nếu mỗi máy tự cho 100 request/phút thì tổng khả năng có thể cao hơn chính sách mong đợi. Các hệ thống phân tán cần thiết kế **shared limiter**, phân vùng quota hoặc một mức sai số chấp nhận được.

Cân nhắc tính **atomicity** của bộ đếm, chi phí gọi storage chung và chính sách khi limiter storage lỗi (*fail-open* hay *fail-closed*) theo mức độ rủi ro của endpoint. Không mặc định một lựa chọn phù hợp cho cả chức năng xem danh mục và tạo thanh toán.

## 9. Quota, concurrency limit và rate limit không thay thế nhau

Một user gửi đúng một request mỗi phút vẫn có thể gửi **60 công việc kéo dài 10 phút** nếu mỗi request tạo job riêng. Rate limit 1/minute không ngăn số job đang chạy tăng.

| Cơ chế | Bảo vệ điều gì? | Ví dụ |
| --- | --- | --- |
| **Rate limit** | Tốc độ request/đơn vị thời gian | 60 lần gọi/phút |
| **Quota** | Tổng ngân sách một kỳ | 100 export/ngày |
| **Concurrency limit** | Số thao tác đồng thời | Tối đa 2 export đang xử lý/tenant |
| **Cost budget** | Tổng trọng số công việc | 5000 query units/giờ |
| **Data-size limit** | Kích thước payload/kết quả | Tối đa 10 MB/upload |
| **Execution timeout** | Thời gian xử lý mỗi yêu cầu | Query tối đa 3 giây |
| **Business cap** | Lượng tài nguyên nghiệp vụ bị giữ/sử dụng | Tối đa 2 hold đang hoạt động/user |

Các con số chỉ để minh họa. Mỗi cơ chế nên có **vị trí thực thi**, mã lỗi, thông tin cho client và điều kiện khôi phục cụ thể.

### 9.1. Deadline và cancellation

Một request bị client hủy không nên tiếp tục giữ query hoặc downstream calls vô thời hạn, nếu hủy được an toàn. Cần deadline xuyên suốt, cơ chế cancellation phù hợp và cách dọn tài nguyên ở nhánh lỗi.

Tuy nhiên, **hủy HTTP connection không tự động rollback transaction đã commit hoặc hủy job nền**. Tác vụ nghiệp vụ phải có trạng thái và quy tắc hoàn tất/hủy riêng.

### 9.2. Bulkhead và load shedding

Khi tài nguyên gần cạn, ứng dụng có thể từ chối sớm những request vượt khả năng, ưu tiên thao tác quan trọng theo policy và bảo vệ tài nguyên dành cho hệ thống thiết yếu.

Ví dụ phân vùng:

~~~text
Pool A: truy vấn danh mục tương tác
Pool B: export/report nền
Pool C: xác nhận đơn hàng và thanh toán

Không cho export chiếm hết worker của luồng thanh toán.
~~~

Đây là ví dụ kiến trúc, không có nghĩa mọi service phải có ba pool vật lý. **Load shedding có kiểm soát thường tốt hơn nhận tất cả request rồi timeout hàng loạt**.

## 10. Khi tác vụ thật sự tốn kém: xử lý bất đồng bộ

Nếu xuất báo cáo có thể mất hàng phút, không nên giữ một request HTTP đồng bộ vô hạn.

### 10.1. Phát hành job

~~~http
POST /v1/exports HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: export-tenant-a-2026-11
Content-Type: application/json

{
  "reportType": "ORDERS_SUMMARY",
  "dateFrom": "2026-11-01",
  "dateTo": "2026-11-30"
}
~~~

Nếu được chấp nhận để xử lý:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job-701
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "job-701",
  "status": "QUEUED",
  "statusUrl": "/v1/export-jobs/job-701"
}
~~~

**202 Accepted không bảo đảm job sẽ hoàn thành thành công.** Client tra cứu trạng thái theo hợp đồng.

Với báo cáo đọc dữ liệu thay đổi liên tục, server còn phải công bố **phạm vi nhất quán**: job đọc theo một **snapshot** tại thời điểm bắt đầu, theo watermark được chốt, hay theo dữ liệu mới nhất trong lúc chạy? Snapshot có thể tăng chi phí duy trì phiên đọc hoặc lưu trữ, nên cần giới hạn thời hạn và tài nguyên. Không để client hiểu nhầm báo cáo là ảnh chụp chính xác tại một thời điểm nếu kết quả thực tế có thể trộn nhiều phiên bản dữ liệu.

~~~http
GET /v1/export-jobs/job-701 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job-701",
  "status": "RUNNING",
  "progressPercent": 45
}
~~~

### 10.2. Bảo vệ worker và queue

Job nền vẫn cần:

- Giới hạn số job **QUEUED** và **RUNNING** cho mỗi user/tenant.
- Quota tổng theo kỳ, kích thước export và thời hạn job.
- Deadline, cancellation và cleanup file trung gian.
- Chống trùng khi client retry tạo job.
- Giới hạn polling status để tránh tạo một dạng quá tải mới.
- Quyền tra cứu/tải kết quả theo tenant và người tạo.
- TTL cho kết quả và URL tải tạm; không công bố file ngoài quyền.
- Xử lý khi hệ thống lỗi, retry job có giới hạn và dead-letter/escalation phù hợp.

Hàng đợi chỉ **dịch chuyển chi phí khỏi request đồng bộ**; nếu không giới hạn queue, hệ thống vẫn có thể bị quá tải.

### 10.3. GET job status là polling, không phải retry tạo job

Nếu job đang `RUNNING`, client nên GET trạng thái sau khoảng được công bố, không POST lại `/v1/exports` liên tục. Một job thất bại cần trả **mã lỗi nghiệp vụ** để client quyết định sửa input hay tạo job mới.

## 11. Bảo vệ luồng nghiệp vụ: kiểm soát trạng thái và quyền

Rate limiting chủ yếu đo **tần suất**, trong khi lạm dụng nghiệp vụ thường xuất phát từ **điều kiện cho phép chuyển trạng thái**.

Ví dụ luồng giữ hàng và thanh toán:

~~~mermaid
flowchart LR
    C["CART"] -->|"reserve, đủ hàng"| H["HELD"]
    H -->|"confirm, thanh toán thành công"| P["PURCHASED"]
    H -->|"hết hạn"| E["EXPIRED"]
    H -->|"khách hủy"| X["CANCELLED"]
    C -->|"khách hủy"| X
~~~

Trạng thái đơn giản để học tập. Thực tế cần mô hình các giao dịch thất bại, thanh toán đang xử lý, trả hàng hoặc bù trừ.

### 11.1. Không để client tự quyết định trạng thái

Một request kiểu:

~~~json
{
  "orderId": "ord-501",
  "status": "PURCHASED"
}
~~~

không đủ làm bằng chứng đã thanh toán. Server phải kiểm tra **trạng thái hiện tại, quyền, kết quả thanh toán đáng tin và các điều kiện bất biến** trước khi chuyển sang PURCHASED.

Thay vì cho client `PATCH status` tùy ý, nhiều API định nghĩa **operation có ngữ nghĩa rõ** như:

~~~text
POST /v1/orders/{id}/confirmations
POST /v1/inventory-holds
DELETE /v1/inventory-holds/{id}
~~~

Các endpoint và trạng thái chỉ là ví dụ. **Không có quy tắc rằng POST tự động an toàn hơn PATCH**; quan trọng là server xác minh transition và side effect.

### 11.2. Một transition phải có điều kiện

Ví dụ với `HELD -> PURCHASED`:

- Hold còn hiệu lực.
- Đơn thuộc đúng tenant và người dùng có quyền.
- Số lượng và giá được chốt theo chính sách.
- Đã có bằng chứng thanh toán phù hợp, không chỉ `paymentSucceeded=true` do client tự khai.
- Transition chưa được thực hiện trước đó.
- Inventory không bị ghi âm hoặc phát sinh hai lần side effect.

**Validation theo state machine phải được thực thi tại server**, không chỉ ẩn nút “Confirm” trên giao diện.

### 11.3. Phát hiện chuỗi hành vi ngoài mong đợi

Một request giữ hàng đơn lẻ có thể hợp lệ. Nhưng 100 lượt giữ hàng không chuyển sang mua, trên cùng SKU, trong thời gian ngắn có thể cần đánh giá theo:

- Số hold đang hoạt động.
- Tỉ lệ hold → purchase.
- Lượt hủy và gia hạn.
- Tần suất theo account/tenant/tài nguyên.
- Tình trạng khan hiếm của SKU.
- Mẫu hoạt động khác thường so với baseline.

Không có **một ngưỡng duy nhất** chứng minh hành vi ác ý. Cần cơ chế điều tra, giảm false positive và hỗ trợ người dùng hợp lệ.

## 12. Đồng thời và race condition: giới hạn phải được thực thi nguyên tử

Một lỗi nghiêm trọng xảy ra khi backend thực hiện:

~~~text
1. SELECT available_quantity
2. Nếu available_quantity >= requested_quantity:
3.     UPDATE available_quantity = old_value - requested_quantity
~~~

Nếu hai request chạy đồng thời cùng nhìn thấy tồn kho 1, cả hai có thể cùng tin rằng mình được giữ hàng. Kiểm tra bằng code đơn giản nhưng **không bảo đảm nguyên tử**.

### 12.1. Ví dụ cập nhật có điều kiện

Pseudocode SQL minh họa:

~~~sql
BEGIN;

UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available_quantity >= :quantity;

-- Kiểm tra đúng 1 row được cập nhật;
-- nếu không: không đủ hàng hoặc không tìm thấy item trong phạm vi quyền.
-- Tạo hold với khóa định danh/idempotency phù hợp trong cùng
-- ranh giới transaction hoặc thiết kế điều phối được chứng minh an toàn.

COMMIT;
~~~

Cần dùng transaction và **kiểm tra affected rows**, isolation/concurrency controls phù hợp với DBMS. Đây là ví dụ khái niệm, **không phải triển khai hoàn chỉnh** cho hệ thống phân tán nhiều kho.

### 12.2. Bất biến số lượng phải áp dụng cả khi retry

Một số bất biến quan trọng:

~~~text
availableQuantity >= 0
activeHoldQuantity <= policyLimit
onePaymentIntent -> at most one accepted business effect
couponRedemptions <= couponLimit
userActiveHolds <= activeHoldCap
~~~

Muốn giữ những bất biến này dưới concurrency, phải dùng **ràng buộc tại tầng dữ liệu, giao dịch, unique constraint hoặc coordination** theo kiến trúc, không chỉ kiểm tra rồi cập nhật bằng hai request rời nhau.

### 12.3. TOCTOU trong workflow

**Time-of-check to time-of-use**: hệ thống kiểm tra điều kiện ở một thời điểm rồi dùng kết quả sau khi trạng thái đã đổi. Ví dụ kiểm tra `stock > 0` ở bước xem giỏ hàng, nhưng đơn được xác nhận sau vài phút.

Đọc lại hoặc kiểm tra điều kiện **ngay tại bước commit**; không dùng trạng thái UI cũ làm căn cứ thực thi giao dịch.

## 13. Idempotency, replay và retry an toàn

Tạo đơn, giữ hàng, mua voucher và thanh toán thường có tác dụng phụ. Nếu response bị mất sau khi server đã xử lý, client có thể tự retry và làm lặp thao tác.

### 13.1. Dùng idempotency key đúng mục đích

~~~http
POST /v1/inventory-holds HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: hold-intent-501
Content-Type: application/json

{
  "sku": "SKU-501",
  "quantity": 1,
  "requestedHoldSeconds": 300
}
~~~

Hợp đồng cần nêu:

- Phạm vi khóa: theo tenant, principal, endpoint và loại operation.
- Một khóa gắn với **cùng ý định, cùng payload** theo quy tắc cụ thể.
- Khóa sống bao lâu và sau khi hết hạn xảy ra điều gì.
- Cách xử lý hai request đồng thời cùng khóa.
- Cách phát lại kết quả hoặc tra cứu operation trước.
- Cách từ chối **cùng khóa nhưng payload khác**.
- Cách xử lý trạng thái “đã nhận nhưng chưa hoàn tất”.

**Chỉ có header `Idempotency-Key` không đủ** nếu backend không thực thi cơ chế chống trùng và ràng buộc với transaction.

### 13.2. Không dùng idempotency để bỏ qua quota

Một request mới với idempotency key mới vẫn phải chịu **quota và giới hạn hold**. Trái lại, retry cùng ý định không nên tạo thêm hold mới hoặc làm lặp phí giao dịch theo hợp đồng.

Có thể cần tách:

~~~text
API attempt:       một lần HTTP request
Business intent:   một ý định giữ hàng/đặt đơn
Business effect:   kết quả thay đổi trạng thái đã được commit
~~~

Đếm rate limit theo HTTP attempts, nhưng đếm quota giữ hàng theo **business effects** và trạng thái đang hoạt động để tránh sai lệch.

### 13.3. 409/412 và điều kiện cập nhật

- **409 Conflict:** thao tác không phù hợp với trạng thái nghiệp vụ hoặc bị xung đột.
- **412 Precondition Failed:** một điều kiện HTTP như `If-Match` không còn đúng.
- Cả hai thường cần **đọc lại trạng thái**, không retry mù request cũ.
- Không loại bỏ precondition chỉ để làm request “chạy qua”, vì có thể làm mất thay đổi của bên khác.

## 14. Các luồng dễ bị lạm dụng ngoài thương mại điện tử

| Luồng | Tài nguyên/hậu quả | Biện pháp chính |
| --- | --- | --- |
| **SMS/OTP** | Chi phí tin nhắn, làm phiền người nhận | Cooldown, quota nhiều chiều, ràng buộc mục đích và trạng thái |
| **Email invitation** | Spam và uy tín tên miền | Giới hạn lời mời, xác minh quyền mời, chống tạo trùng |
| **Coupon/promotion** | Ngân sách khuyến mại | Ràng buộc sử dụng nguyên tử theo user/đơn/chiến dịch |
| **Inventory/seat holds** | Khan hiếm hàng/slot | TTL, cap active holds, chống gia hạn vô hạn, trạng thái nguyên tử |
| **Checkout/payment** | Thu tiền/trừ tồn nhiều lần | Idempotency, đối soát, transaction/state machine |
| **Refund/cancellation** | Tổn thất tài chính, giao dịch không hợp lệ | Quyền, trạng thái, giới hạn số lần và kiểm toán |
| **Free trial/account creation** | Tiêu thụ dịch vụ miễn phí | Anti-automation nhiều tín hiệu, quota công bằng, xác minh khi cần |
| **Report export** | CPU, storage, dữ liệu nhạy cảm | Async job, quota, quyền, expiry và audit |
| **Public search** | Database/CPU, scraping | Complexity budget, pagination, caching và abuse monitoring |

Một API có thể cần kết hợp **rate limiting** với **business invariants**. Ví dụ OTP: ngoài giới hạn theo IP, cần hạn mức theo mục đích, tài khoản và điểm đến để tránh nhiều IP cùng gửi đến một số; nhưng cũng phải tránh chặn mọi người sau NAT chung.

### 14.1. Cooldown khác quota

- **Cooldown:** khoảng tối thiểu giữa hai hành động đối với cùng đối tượng/mục đích.
- **Quota:** tổng hành động trong một cửa sổ thời gian.
- **Concurrency/active cap:** số hành động đang có hiệu lực cùng lúc.

Ví dụ một số điện thoại được giới hạn **một mã chưa hết hạn tại một thời điểm**, đồng thời có cooldown và quota. Mỗi cơ chế bảo vệ một khía cạnh khác nhau.

### 14.2. Đừng tiết lộ tài nguyên khan hiếm qua lỗi quá chi tiết

Thông báo “Tài khoản này đã đặt giữ 997/1000 slot” hoặc “mã ưu đãi tồn tại nhưng thuộc khách X” có thể rò rỉ dữ liệu nghiệp vụ. Lỗi cần đủ cho client xử lý nhưng không công bố thông tin không cần thiết về tài nguyên ngoài quyền.

## 15. Phòng vệ với tự động hóa: tín hiệu hành vi và phản ứng theo mức rủi ro

Một client có thể tuân thủ mọi định dạng request và vẫn điều khiển một số lượng lớn tài khoản hoặc script. WAF hay giới hạn IP **không đủ** để nhận diện mọi hình thức khai thác business flow.

### 15.1. Tín hiệu có thể cân nhắc

- Tốc độ thao tác theo thời gian và theo đối tượng.
- Số tài khoản/tenant cùng tác động tới một tài nguyên khan hiếm.
- Tỉ lệ bắt đầu → hoàn tất giao dịch.
- Tỉ lệ tạo → hủy → tạo lại.
- Số lần thử vượt quy tắc trạng thái hoặc lặp lỗi cùng mã.
- Mức tiêu thụ quota, giá trị đơn hàng và tỷ lệ thành công bất thường.
- Độ lệch khỏi mẫu hành vi đã đo trong use case thật.

**Tín hiệu không phải bằng chứng tuyệt đối**. Người dùng hợp lệ có thể thao tác nhanh, dùng chung IP hoặc có nhu cầu theo mùa rất khác nhau.

### 15.2. Phản ứng theo mức độ rủi ro

~~~text
Bình thường:
    cho phép trong ngân sách

Gần giới hạn:
    giảm burst / gửi cảnh báo quota

Vượt giới hạn rõ:
    429 + Retry-After khi phù hợp

Bất thường với hành vi nhạy cảm:
    yêu cầu xác minh thêm / hạn chế tạm theo policy

Nguy cơ cao, có bằng chứng:
    chặn có thời hạn, chuyển kiểm tra thủ công hoặc xử lý sự cố
~~~

Có thể dùng challenge, MFA step-up, xác minh liên hệ hoặc phê duyệt thủ công ở một số điểm nhạy cảm, nhưng **không biến tất cả người dùng thành đối tượng bị nghi ngờ**. Cần hỗ trợ khả năng tiếp cận, cơ chế kháng nghị và tránh thiên lệch theo mạng/IP/thiết bị.

### 15.3. Quyền riêng tư của hệ thống chống lạm dụng

Để đo hành vi, hệ thống có thể thu thập dữ liệu người dùng/thiết bị. Phải xác định mục đích, phạm vi, thời hạn lưu và quyền truy cập. **Chống abuse không phải lý do mặc định để ghi toàn bộ payload, fingerprint xâm lấn hoặc giữ log vô thời hạn.**

Dùng aggregation, pseudonymous identifiers và structured logging khi phù hợp; không log bearer token hoặc dữ liệu nhạy cảm chỉ vì phục vụ phát hiện bot.

## 16. Ranh giới tin cậy: gateway, ứng dụng và database

Một kiến trúc phòng vệ theo nhiều lớp:

~~~mermaid
flowchart TD
    C["Client / đối tác"] --> G["API Gateway / WAF"]
    G -->|"Authn, size/rate thô"| A["Application API"]
    A -->|"Schema + cost budget + Authz"| P["Business policy"]
    P -->|"State machine + quota + idempotency"| D["Database / transactional store"]
    P -->|"Job quota + concurrency"| Q["Worker queue"]
    P -->|"Timeout, bulkhead"| X["External provider"]
    G --> M["Structured monitoring"]
    A --> M
    Q --> M
    D --> M
~~~

### 16.1. Gateway bảo vệ điều gì?

Gateway có thể hỗ trợ:

- Kiểm tra giới hạn request size/URI/header.
- Xác thực token hoặc lớp chặn request chưa xác thực phù hợp.
- Rate limiting thô theo API key, tenant, IP/source.
- WAF rule trước những biểu mẫu khai thác đã biết.
- TLS, timeout, giới hạn connection.

Nhưng gateway thường **không đủ hiểu** một voucher có được dùng hai lần hay không, một hold có còn hợp lệ hay một tenant có giữ quá nhiều slot không.

### 16.2. Application bảo vệ điều gì?

Application cần:

- Validate input, schema, phạm vi filter/sort/include.
- Tính chi phí truy vấn trước khi chạy.
- Phân quyền theo object/field/tenant.
- Áp dụng business quota, trạng thái và thứ tự bước.
- Giới hạn concurrency, deadline và tác dụng phụ của operation.
- Trả HTTP status/error code nhất quán.

### 16.3. Database và downstream bảo vệ điều gì?

DB có thể dùng transaction, constraint, index và query timeout phù hợp. Downstream cần quota, thời hạn, cancellation và quyền riêng. Một giới hạn chỉ tồn tại ở application memory không nhất thiết giữ đúng dưới nhiều instance hoặc khi process restart.

**Phòng vệ nhiều lớp không có nghĩa các lớp tự động thống nhất:** cần chốt key, policy, đơn vị, clock và cách xử lý lỗi giữa các thành phần.

## 17. HTTP status và error contract cho lỗi chi phí và abuse

Không phải mọi yêu cầu bị chặn đều nên trả **429**. Cần phân biệt **lỗi đầu vào**, **giới hạn tần suất** và **xung đột nghiệp vụ**.

| Tình huống | Status thường phù hợp | Hành động client |
| --- | --- | --- |
| `limit=-1`, field sai kiểu | **400 Bad Request** hoặc 422 theo contract | Sửa request |
| Truy vấn hợp cú pháp nhưng vượt complexity policy | **422 Unprocessable Content** hoặc 400 theo contract | Giảm depth/filter/page size |
| Request body quá lớn | **413 Content Too Large** | Giảm kích thước |
| URI quá dài | **414 URI Too Long** | Đổi cách truyền hoặc giảm query |
| Bị vượt request rate/budget trong kỳ | **429 Too Many Requests** | Chờ theo policy, giảm tốc |
| Hệ thống tạm quá tải | **503 Service Unavailable** | Retry có giới hạn khi an toàn |
| Giữ hàng xung đột với trạng thái hiện tại | **409 Conflict** | Đọc lại trạng thái, quyết định tiếp |
| `If-Match` không còn khớp | **412 Precondition Failed** | Refresh phiên bản/precondition |
| Dữ liệu nghiệp vụ không hợp lệ | **422 Unprocessable Content** | Sửa giá trị hoặc luồng |
| Không có quyền truy cập tài nguyên | **403 Forbidden**, đôi khi 404 theo policy | Không cố vượt quyền |
| Tác vụ export đã được nhận để xử lý | **202 Accepted** | Poll job, không POST lặp |

### 17.1. 429 và Retry-After

Ví dụ:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Vượt giới hạn yêu cầu",
  "status": 429,
  "code": "RATE_LIMITED",
  "detail": "Giảm tốc độ và thử lại sau khoảng chờ phù hợp.",
  "retryable": true
}
~~~

`Retry-After: 30` có nghĩa là **30 giây**, không phải milliseconds. Header này cũng có thể dùng **HTTP-date**. `retryable` là extension minh họa, không phải member bắt buộc của RFC 9457 Problem Details.

**Retry-After không có nghĩa** client được bỏ qua quyền, quota cứng, hoặc được retry mọi POST có tác dụng phụ. Client cần deadline, backoff/jitter, chống trùng và hiểu sự khác nhau giữa quota dài hạn với rate limit ngắn hạn.

### 17.2. Lỗi complexity nên hướng dẫn sửa input

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/query-too-complex",
  "title": "Truy vấn vượt ngân sách",
  "status": 422,
  "code": "QUERY_COMPLEXITY_EXCEEDED",
  "detail": "Giảm số cấp truy vấn, trường mở rộng hoặc kích thước trang.",
  "constraints": {
    "maxPageSize": 100,
    "maxDepth": 6
  }
}
~~~

Các giá trị là ví dụ policy công khai. Không nhất thiết tiết lộ chi tiết về câu truy vấn SQL, dữ liệu ngoài quyền hoặc thuật toán phát hiện abuse.

### 17.3. Tránh retry storm

Khi API trả 429/503, client không nên ngay lập tức retry trong nhiều tầng. Cần giới hạn số lần, **overall deadline**, backoff+jitter, và với POST nhạy cảm phải kiểm tra idempotency hoặc tra cứu trạng thái.

## 18. Thiết kế OpenAPI 3.1 để công bố giới hạn và lỗi

Ví dụ rút gọn cho **truy vấn danh sách** và **tạo hold**:

~~~yaml
openapi: 3.1.0
info:
  title: Orders and Inventory API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: Tra cứu đơn với giới hạn chi phí
      description: >
        limit mặc định 20, tối đa 100. Sắp xếp chỉ theo các
        trường đã công bố. Hệ thống giới hạn truy vấn và lưu
        lượng theo client/tenant.
      security:
        - ordersOAuth: [orders:read]
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: sort
          in: query
          required: false
          schema:
            type: string
            enum: [createdAt_desc, createdAt_asc]
      responses:
        "200":
          description: Trang đơn trong phạm vi quyền
        "400":
          description: Query sai cú pháp
        "422":
          description: Query vượt giới hạn đã công bố
        "429":
          description: Rate/cost limit exceeded
  /v1/inventory-holds:
    post:
      summary: Giữ hàng trước khi thanh toán
      description: >
        Áp dụng giới hạn số hold đang hoạt động, thời hạn tối
        đa và idempotency; mọi thay đổi tồn kho phải nguyên tử.
      security:
        - ordersOAuth: [inventory:hold]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [sku, quantity, requestedHoldSeconds]
              properties:
                sku:
                  type: string
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 5
                requestedHoldSeconds:
                  type: integer
                  minimum: 30
                  maximum: 300
      responses:
        "201":
          description: Hold được tạo
        "400":
          description: Request sai cú pháp
        "409":
          description: Xung đột trạng thái, trùng intent không phù hợp
        "422":
          description: Không đạt quy tắc nghiệp vụ
        "429":
          description: Vượt quota/tần suất theo hợp đồng
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            orders:read: Đọc đơn trong phạm vi quyền
            inventory:hold: Tạo hold theo chính sách
~~~

Đây là **OpenAPI minh họa**, không mô tả hết response schemas, Problem Details, cách cấp token hoặc mọi giới hạn vận hành. Một số giới hạn như **active holds per user** không thể biểu diễn đầy đủ chỉ bằng `maximum`; cần mô tả ở contract và thực thi tại server.

**OpenAPI chỉ là tài liệu/schema; nó không tự tạo rate limiter, transaction, access control hay bot protection.**

## 19. Tình huống tích hợp: giữ hàng cho đối tác phân phối

Hệ thống A (đối tác) gọi hệ thống B (nền tảng kho) để đặt giữ một sản phẩm hiếm trước khi tạo đơn. Nhu cầu hợp lệ: B cho phép một người dùng giữ hàng tạm thời để có đủ thời gian thanh toán. Rủi ro: nhiều hold không hoàn tất làm mất khả năng mua của người khác.

### 19.1. Quy tắc bảo vệ minh họa

| Điều kiện | Chính sách |
| --- | --- |
| Quyền | Chỉ đối tác đã được cấp `inventory:hold` trong tenant phù hợp |
| Số lượng mỗi hold | Tối đa 5 đơn vị |
| Thời gian giữ | 30–300 giây |
| Active holds | Tối đa 2 hold đang hoạt động/user |
| SKU khan hiếm | Giới hạn bổ sung theo SKU/chiến dịch |
| Rate | Tối đa 10 request tạo hold/phút/client, minh họa |
| Idempotency | Cùng intent + cùng key không tạo hold thứ hai |
| Cạnh tranh tồn kho | Atomic/transactional update và business constraints |
| Retry sau timeout | Tra cứu intent/hold status rồi mới quyết định |
| Hết hạn | Dọn trạng thái và trả lại tồn kho đúng một lần |
| Giám sát | Tỉ lệ hold → purchase, active holds, thời gian giữ |

Các ngưỡng trên **không phải khuyến nghị chung**; hệ thống cần đo tác động lên người mua hợp lệ, từng SKU và mùa cao điểm.

### 19.2. Request hợp lệ

~~~http
POST /v1/inventory-holds HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: hold-intent-501
Content-Type: application/json

{
  "sku": "SKU-501",
  "quantity": 1,
  "requestedHoldSeconds": 300
}
~~~

Response minh họa:

~~~http
HTTP/1.1 201 Created
Location: /v1/inventory-holds/hold-801
Content-Type: application/json
Cache-Control: no-store

{
  "holdId": "hold-801",
  "status": "HELD",
  "expiresAt": "2026-11-27T10:05:00Z"
}
~~~

Trong ví dụ, thời điểm hết hạn được chọn để minh họa cách biểu diễn, **không tính từ thời điểm thực hiện hiện tại**. Server phải dựa vào thời gian đáng tin và chính sách để tính `expiresAt` khi triển khai.

### 19.3. Khi user đã có hai hold đang hoạt động

Một hệ thống có thể trả **409 Conflict** vì điều kiện trạng thái/giới hạn nghiệp vụ:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/active-hold-limit",
  "title": "Đã đạt giới hạn giữ hàng đang hoạt động",
  "status": 409,
  "code": "ACTIVE_HOLD_LIMIT_REACHED",
  "detail": "Hãy hoàn tất hoặc hủy lượt giữ hàng hiện có."
}
~~~

Nếu policy được mô hình hóa là **quota theo thời gian**, 429 cũng có thể phù hợp theo hợp đồng; cần phân biệt rõ **giới hạn trạng thái đang hoạt động** với **giới hạn tốc độ request**. Không dùng một status mơ hồ cho mọi lỗi.

### 19.4. Khi B bị quá tải

Nếu B không thể nhận thêm request do tài nguyên hạ tầng:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 10

{
  "type": "https://api.example.com/problems/temporarily-unavailable",
  "title": "Dịch vụ tạm không sẵn sàng",
  "status": 503,
  "code": "TEMPORARY_OVERLOAD"
}
~~~

Client chỉ retry có giới hạn sau khi bảo đảm **cùng business intent có chống trùng**. Nếu nhận 504/read timeout và không biết B đã commit hold hay chưa, client **đối soát qua idempotency key hoặc định danh nghiệp vụ** theo API, không tạo intent mới tùy tiện.

### 19.5. Đối soát và giải phóng hold

Một hold có thể chuyển:

~~~text
HELD -> PURCHASED
HELD -> CANCELLED
HELD -> EXPIRED
~~~

Khi hết hạn/hủy, việc cộng lại tồn kho phải thực thi **một lần có kiểm soát**. Nếu worker xử lý sự kiện hết hạn bị retry, nó không được cộng tồn hai lần. Có thể cần unique event ID, transaction, compare-and-set theo trạng thái hoặc outbox/inbox pattern phù hợp.

**Đây là lý do business-flow protection không thể chỉ đặt ở WAF.**

## 20. Đo lường để tinh chỉnh giới hạn mà không làm hại người dùng thật

Một hệ thống bảo vệ tốt cần phân biệt **đúng tác động** với **false positive**.

### 20.1. Metric về tài nguyên

| Metric | Ý nghĩa |
| --- | --- |
| Request latency p50/p95/p99 theo endpoint | Phát hiện truy vấn đắt và đuôi độ trễ |
| DB query duration và rows scanned/returned | Tìm truy vấn tốn IO hoặc thiếu index |
| Query complexity units và actual CPU time | Kiểm tra mô hình dự báo cost |
| Concurrent requests/jobs và queue age | Phát hiện bão hòa capacity |
| Memory/CPU/connection pool usage | Xác định điểm nghẽn |
| 429/503 rate và Retry-After | Kiểm tra chặn quá tải/giới hạn |
| Retry attempts và downstream fan-out | Phát hiện nhân tải không chủ ý |

### 20.2. Metric về luồng nghiệp vụ

| Metric | Ý nghĩa |
| --- | --- |
| Hold created / hold expired / purchase completed | Đo hiệu quả và dấu hiệu giữ hàng không mua |
| Active holds theo tenant/SKU đã tổng hợp | Phát hiện tài nguyên khan hiếm bị chiếm |
| OTP sent / verified và chi phí nhà cung cấp | Đo tác động và chất lượng |
| Coupon redemption success/failure | Theo dõi gian lận hoặc sai policy |
| Idempotency replay/conflict | Theo dõi retry và rủi ro tạo trùng |
| Tỉ lệ người dùng hợp lệ bị chặn | Đo false positive/ảnh hưởng trải nghiệm |
| Time to recovery và backlog sau sự cố | Đo hiệu quả bảo vệ |

### 20.3. Quan sát không được trở thành kênh rò rỉ

Log nên ghi **route template, request ID, status, error code, cost bucket, duration và quyết định policy ở mức tối thiểu**. Không ghi raw access token, secret, thông tin thanh toán, body hay các bộ lọc chứa dữ liệu cá nhân.

Metric labels không nên chứa email, số điện thoại, order ID hoặc URL tùy ý, vì tăng nguy cơ rò rỉ và cardinality. Một số chính sách cần dữ liệu liên kết để chống abuse nhưng phải quản lý mục đích, quyền truy cập và retention.

## 21. Ma trận kiểm thử: truy vấn nặng, đồng thời và hành vi nghiệp vụ

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| `limit=20` trong ngưỡng | Trả trang đúng phạm vi quyền |
| `limit=100000` | Từ chối hoặc clamp theo hợp đồng, không quét toàn bộ vô hạn |
| Offset rất sâu | Từ chối hoặc dùng cơ chế giới hạn phù hợp |
| Sort field không được hỗ trợ | Lỗi validation, không ghép SQL tùy ý |
| Filter lồng sâu/vượt complexity | Bị chặn trước khi chạy truy vấn đắt |
| Query GraphQL vượt depth | Lỗi có thể lập trình, không thực thi toàn bộ |
| Query có list nested với `first` lớn | Giới hạn số node/complexity |
| GraphQL có nhiều resolver N+1 | Quan sát/giới hạn query count, tối ưu batching |
| Query nhỏ lặp với tốc độ cao | Rate limit theo identity phù hợp |
| Một query rất nặng nhưng tần suất thấp | Cost budget/timeout vẫn giới hạn |
| Export tạo quá nhiều job đồng thời | Concurrency/quota chặn hoặc queue có giới hạn |
| Job RUNNING bị client POST tạo lại | Không tạo trùng khi có cùng business intent/idempotency |
| Client hủy HTTP giữa thao tác ghi | Không giả định transaction rollback; đối soát |
| Hai request giữ chiếc hàng tồn kho cuối cùng | Không bán/giữ vượt tồn nhờ thao tác nguyên tử |
| Hai request cùng idempotency key và payload | Không tạo hai business effects |
| Cùng key nhưng payload khác | Từ chối theo chính sách chống trùng |
| Tạo hold vượt active cap | Lỗi nghiệp vụ rõ ràng, không lách bằng retry |
| Hold hết hạn và sự kiện hết hạn xử lý lặp | Chỉ trả tồn đúng một lần |
| Attempt PURCHASED khi chưa thanh toán | Server từ chối transition |
| OTP gửi lại quá sớm | Cooldown và quota được kiểm tra |
| Nhiều tài khoản cùng tác động một SKU | Giới hạn theo tài nguyên và phân tích nhiều tín hiệu |
| User khác nhau sau cùng NAT | Không chặn hàng loạt chỉ vì dùng chung IP |
| Token hợp lệ nhưng sai tenant | Không truy cập/trừ quota của tenant khác |
| Client nhận 429 | Tuân thủ Retry-After/deadline, không retry storm |
| Upstream quá tải | Load shedding/circuit breaker bảo vệ pool |
| Limiter store lỗi | Chính sách fail-open/closed được kiểm thử theo rủi ro |
| Thay đổi ngưỡng max page size | Test client cũ và hành vi lỗi tương thích |
| Logs/traces khi bị chặn | Không echo credential hoặc input nhạy cảm |
| Người dùng hợp lệ bị đánh dấu bất thường | Có cơ chế giảm false positive và hỗ trợ |

**Không chỉ kiểm thử request đơn lẻ.** Nhiều lỗi chỉ xuất hiện khi **hai request đến đồng thời**, khi nhiều instance cùng xử lý, khi một worker retry event hoặc khi người dùng thao tác giữa các trạng thái.

## 22. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có access token thì request nào cũng nên cho chạy.” | Quyền gọi API khác với quyền dùng vô hạn tài nguyên |
| “Rate limit 100/phút giải quyết mọi truy vấn nặng.” | Một request vẫn có thể vượt ngân sách CPU/DB |
| “Query hợp cú pháp thì không phải rủi ro bảo mật.” | Cú pháp đúng vẫn có thể gây cạn tài nguyên |
| “Dùng pagination là luôn rẻ.” | Offset sâu, sort/filter đắt vẫn có thể chậm |
| “Chỉ cần chặn SQL injection.” | Cần giới hạn độ phức tạp, quota và nghiệp vụ |
| “GraphQL trả đúng trường nên không tốn nhiều tài nguyên.” | Resolver lồng, N+1 và list size có thể bùng nổ |
| “Async queue giải quyết mọi quá tải.” | Queue cũng có giới hạn và chi phí worker |
| “Quota và concurrency limit là một.” | Một cái đếm tổng, một cái chặn số thao tác đang chạy |
| “Mọi 4xx đều là lỗi phải retry.” | 400/422 cần sửa input; 409 cần xử lý trạng thái; 429 thường cần chờ |
| “Có 429 thì client có thể retry POST không chống trùng.” | Retry vẫn phải an toàn về tác dụng phụ |
| “Một user chỉ tạo một hold mỗi lần nên không lạm dụng.” | Tổng số hold đang hoạt động mới có thể gây hại |
| “Bảo vệ ở gateway đủ cho coupon/giữ hàng.” | Phải có bất biến nghiệp vụ và transaction |
| “Giấu nút confirm trên frontend là đã bảo vệ state machine.” | API phải kiểm tra transition trên server |
| “Một request không lặp thì không cần idempotency.” | Timeout và retry mạng có thể làm phát sinh request lặp |
| “Idempotency-Key giúp vượt mọi quota.” | Khóa chống lặp intent, không cấp quyền vượt giới hạn |
| “Kiểm tra tồn kho rồi UPDATE là luôn an toàn.” | Có race condition nếu không có atomicity/transaction |
| “Đặt limit trên mỗi instance là tổng limit toàn hệ thống.” | Nhiều instance cần coordination hoặc policy phân tán |
| “Chặn theo IP là luôn công bằng.” | NAT và mạng dùng chung gây false positive |
| “Bot detection chắc chắn đúng.” | Tín hiệu có sai số, cần giám sát và kháng nghị |
| “Log nguyên body giúp chống abuse tốt hơn.” | Tăng rủi ro riêng tư và rò rỉ credential |
| “503 có nghĩa thao tác ghi chưa commit.” | Trạng thái nghiệp vụ có thể chưa biết, cần đối soát |

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Một client gửi đúng một request/phút nhưng mỗi request có `limit=100000`. Rate limit có đủ không?

**Trả lời:** Không. Cần validation page size, query cost budget, timeout, kiểm soát DB/CPU và có thể dùng cursor/async tùy use case.

**Câu 2.** Vì sao giữ hàng liên tục là dạng abuse dù mỗi HTTP request rất nhẹ?

**Trả lời:** Nó chiếm **tài nguyên nghiệp vụ khan hiếm** khiến người mua hợp lệ không thể đặt hàng. Cần active-hold cap, TTL, chuyển trạng thái và giới hạn theo SKU/user/tenant.

**Câu 3.** Một request GraphQL có độ sâu 3 nhưng mỗi cấp trả tối đa 1000 item. Chỉ giới hạn depth=5 đã đủ chưa?

**Trả lời:** Chưa. Cần giới hạn breadth/list size, tổng node/complexity và chi phí resolver.

**Câu 4.** Client đã gửi POST giữ hàng, nhận timeout. Có nên tạo khóa idempotency mới và gửi lại ngay?

**Trả lời:** Không nên. Kết quả có thể đã commit. Hãy tra cứu trạng thái và dùng **cùng key cho cùng ý định** theo hợp đồng để tránh tạo trùng.

**Câu 5.** Tại sao `Retry-After` của 429 không phải giấy phép thử lại mọi thao tác?

**Trả lời:** Nó chỉ gợi ý thời điểm chờ; retry còn phụ thuộc deadline, quota, tính idempotent và tác dụng phụ của nghiệp vụ.

**Câu 6.** Tại sao phải giới hạn số export đang chạy nếu đã có quota 100 export/ngày?

**Trả lời:** Cùng lúc có thể có 100 export dài, vượt CPU/worker/queue. Concurrency limit bảo vệ tải đồng thời, khác với quota theo ngày.

**Câu 7.** Hai request đồng thời cùng thấy tồn kho 1 và đều tạo hold thành công. Lỗi thuộc lớp nào?

**Trả lời:** Race condition/TOCTOU phá vỡ bất biến nghiệp vụ. Cần cập nhật tồn kho có điều kiện, transaction hoặc coordination phù hợp.

**Câu 8.** API trả 422 `QUERY_COMPLEXITY_EXCEEDED`. Client nên làm gì?

**Trả lời:** Giảm độ phức tạp bộ lọc, page size, include hoặc chọn cách lấy dữ liệu được API công bố; không retry nguyên request vô hạn.

**Câu 9.** Một gateway chặn đúng request rate nhưng hệ thống vẫn bị spam OTP trên nhiều tài khoản. Thiếu gì?

**Trả lời:** Cần business-flow controls nhiều chiều theo tài khoản, mục đích, điểm đến, chi phí và tín hiệu hành vi; một rate limit theo IP/key có thể không đủ.

**Câu 10.** Giải pháp chống abuse có nên lưu toàn bộ số điện thoại, token và payload để phân tích không?

**Trả lời:** Không mặc định. Cần data minimization, structured logging, bảo vệ quyền riêng tư, retention và tín hiệu được chứng minh là cần thiết.

## 24. Checklist thiết kế và vận hành

- [ ] Đã liệt kê các endpoint có **chi phí cao** và **luồng nghiệp vụ nhạy cảm**.
- [ ] Có threat model cho từng tài nguyên: CPU, DB, mạng, queue, chi phí bên thứ ba, tồn kho/slot.
- [ ] Có **default/max page size**, giới hạn offset sâu hoặc cursor phù hợp.
- [ ] Bộ lọc, sort, include, search DSL và batch size có allowlist/complexity policy.
- [ ] GraphQL có giới hạn **depth, breadth, complexity, alias/operation** và xử lý N+1.
- [ ] Query được tối ưu bằng index, projection, batching và kiểm tra quyền đúng phạm vi.
- [ ] Có **rate limit** đa tầng theo principal/client/tenant/nguồn và khi phù hợp theo resource.
- [ ] Có **quota** theo kỳ, **cost budget** và **concurrency limit** riêng.
- [ ] Các giới hạn phân tán qua nhiều instance được thiết kế và kiểm thử đúng.
- [ ] Có deadline, timeout, cancellation và xử lý overload/load shedding.
- [ ] Export/report lớn được đưa sang job async có quota, TTL và quyền phù hợp.
- [ ] Job queue/polling không thể tăng vô hạn; có xử lý retry và cleanup.
- [ ] Mỗi luồng nghiệp vụ có **state machine và invariants** được server cưỡng chế.
- [ ] Giới hạn active holds, OTP, coupon, lời mời hoặc thanh toán theo mục đích.
- [ ] Giao dịch tồn kho/giữ chỗ/ưu đãi có atomicity hoặc cơ chế điều phối đáng tin.
- [ ] POST có tác dụng phụ hỗ trợ **idempotency hoặc tra cứu kết quả** theo hợp đồng.
- [ ] Không cho client vượt workflow chỉ bằng thay field/trạng thái trong body.
- [ ] 400/409/412/422/429/503 được phân biệt, trả error code có thể lập trình.
- [ ] `Retry-After`, backoff+jitter, retry budget và deadline được công bố/kiểm thử.
- [ ] Gateway/WAF chỉ là một lớp; application/DB/downstream cùng bảo vệ.
- [ ] Có monitoring **resource cost**, behavior abuse, false positive và tác động người dùng thật.
- [ ] Không log secret/raw payload nhạy cảm để chống abuse; retention được kiểm soát.
- [ ] Kiểm thử đồng thời, race condition, trùng intent, key reuse, limiter failure và multi-tenant.
- [ ] Khi đổi quota, page size, job policy hay trạng thái, đánh giá **khả năng tương thích API**.
- [ ] Có cơ chế xử lý sự cố, hoàn trả tài nguyên bị giữ sai và hỗ trợ người dùng bị chặn nhầm.

## 25. Kết luận

**Bảo vệ API không chỉ là ngăn request sai cú pháp hoặc người gọi chưa xác thực.** Một request hợp lệ vẫn có thể tiêu tốn quá nhiều CPU, DB, băng thông hoặc dịch vụ bên ngoài. Một thao tác hợp lệ đơn lẻ vẫn có thể trở thành **hành vi gây hại cho luồng nghiệp vụ** khi bị tự động hóa, lặp hoặc phối hợp nhiều tài khoản.

Cách tiếp cận hiệu quả là **giới hạn theo nhiều chiều**: schema và complexity validation; page size, query budget, rate limit, quota và concurrency; deadline, queue và load shedding; **state machine, bất biến nghiệp vụ, atomic transaction và idempotency**. Các lớp gateway, application, database và downstream phải thực thi chính sách nhất quán, đồng thời theo dõi tác động thực tế và false positive.

Trong hợp đồng tích hợp, hãy mô tả rõ **chi phí được phép, giới hạn, lỗi và Retry-After, cách đối soát, điều kiện chuyển trạng thái và quy trình phục hồi**. Khi đó API vừa an toàn trước lưu lượng không tin cậy, vừa duy trì độ tin cậy, hiệu năng và trải nghiệm công bằng cho những người dùng hợp lệ.

**Tài liệu tham khảo định hướng:** OWASP API Security Top 10 (2023), đặc biệt **API4: Unrestricted Resource Consumption** và **API6: Unrestricted Access to Sensitive Business Flows**; OWASP Automated Threats to Web Applications; RFC 9110 (*HTTP Semantics*); RFC 6585 (*Additional HTTP Status Codes*, 429); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1. Các URI, ngưỡng, thuật toán tính cost và chính sách trong bài là ví dụ giáo dục, cần hiệu chỉnh theo hệ thống và rủi ro thực tế.
