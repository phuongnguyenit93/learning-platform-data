# Thiết kế theo mẫu truy cập và giới hạn truy vấn ngoài khóa

Một nền tảng đào tạo Java lưu hàng triệu đơn đăng ký khóa học trên Amazon DynamoDB. API thường cần: lấy đơn theo mã trong tổ chức; liệt kê các đơn tháng này theo thời gian; hiển thị đơn đang chờ xử lý; đôi khi tra đơn theo email người mua. Nếu nhóm kỹ thuật tạo bảng chỉ với **orderId** làm khóa rồi viết mọi truy vấn từ một repository tổng quát, các API còn lại rất dễ rơi vào **Scan** toàn bảng hoặc **FilterExpression** trên rất nhiều item. Kết quả có thể đúng với mười bản ghi thử nghiệm nhưng tốn chi phí và chậm khi có hàng triệu item.

**DynamoDB được thiết kế từ mẫu truy cập (access patterns) trước, không phải từ danh sách các trường của object Java.** Một bảng có thể chứa nhiều kiểu item; key và index quyết định truy vấn nào có thể được định tuyến hiệu quả. Thêm điều kiện lọc sau khi đọc không tương đương tạo một đường truy cập mới.

Bài thuộc chương **DynamoDB** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, trong lộ trình khảo sát cách ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph. Ngoài MongoDB, Redis, Cassandra, Neo4j, DynamoDB cung cấp một ví dụ quan trọng về key-value/document được vận hành như một dịch vụ: phải chọn API, driver/SDK và cách thiết kế dữ liệu dựa trên ràng buộc truy vấn, nhất quán, chỉ mục, mở rộng, giao dịch và lỗi.

Sau bài học, bạn có thể:

- Thu thập và ưu tiên **access patterns**, tính được input key nào có sẵn từ từng API.
- Phân biệt **partition key**, **sort key**, **GetItem**, **Query**, **Scan** và **FilterExpression**.
- Thiết kế khóa có tenant scope, time bucket và tie-breaker để phục vụ truy vấn theo thứ tự.
- Chọn **GSI** và **LSI** dựa vào yêu cầu, đánh đổi throughput, lag và tính nhất quán.
- Giải thích vì sao Query có **giới hạn 1 MB mỗi trang**, và vì sao trang rỗng vẫn có thể có **LastEvaluatedKey**.
- Dùng **AWS SDK for Java 2.x** để đọc bằng GetItem/Query, phân trang và ghi có điều kiện.
- Phát hiện **hot partition**, chi phí RCU/WCU, thiết kế index dư thừa, vấn đề multi-tenant và cập nhật nhiều item.
- Xây dựng integration tests cho truy vấn, pagination, uniqueness, eventual consistency và lỗi.

## 1. Mẫu truy cập là bản đặc tả của bảng DynamoDB

Trước khi viết entity, hãy hỏi:

1. **Ai gọi API?** Có phân tổ chức/tenant và role không?
2. **Có những input nào?** Org ID, order ID, tháng/ngày, status, khoảng thời gian?
3. **Kết quả là một item hay danh sách?** Có cần sắp theo thời gian không?
4. **Giới hạn là bao nhiêu?** 20, 50 hay hàng triệu item? Có pagination không?
5. **Tần suất đọc/ghi, SLA và tính nhất quán?** Dữ liệu mới ghi có phải hiện ngay ở mọi màn hình không?
6. **Khối lượng và phân phối tải?** Một tenant lớn có thể chiếm phần lớn request không?
7. **Lúc đổi trạng thái, dữ liệu nào phải cập nhật cùng nhau?**

Ví dụ yêu cầu của service **Orders**:

| Mã | API/mẫu truy cập | Input thực sự có | Kết quả | Tần suất | Đòi hỏi |
| --- | --- | --- | --- | --- | --- |
| **AP1** | Xem một đơn | tenantId + orderId | Một đơn | Rất cao | Tránh quét, bảo vệ tenant |
| **AP2** | Danh sách đơn theo tháng | tenantId + yyyyMM | 50 đơn/trang | Cao | Mới nhất trước |
| **AP3** | Danh sách theo trạng thái | tenantId + status + yyyyMM | 50 đơn/trang | Cao | Chấp nhận trễ nhỏ nếu là dashboard |
| **AP4** | Đơn trong khoảng nhiều tháng | tenantId + tập bucket | Nhiều trang | Trung bình | Giới hạn fan-out và tổng kết quả |
| **AP5** | Tìm theo email khách hàng | tenantId + email | Một hoặc nhiều đơn | Thấp | Quy định rõ PII và index nếu thực sự cần |
| **AP6** | Báo cáo toàn bộ giao dịch | Khoảng ngày/toàn hệ | Khối lượng lớn | Theo lịch | Không chạy Scan không giới hạn trong request |

Ngay từ bảng này thấy **orderId-only** không đáp ứng AP2/AP3. Và **tenantId + month** không tự đáp ứng AP1 nếu API chỉ biết orderId, không biết month. Từng access pattern cần một đường truy cập rõ: khóa bảng chính, index, item tra cứu hoặc một pipeline báo cáo riêng.

### 1.1. Thiết kế access pattern không giống “tạo index cho mọi trường”

DynamoDB không cung cấp cùng mô hình tối ưu truy vấn tùy ý như một SQL query planner với nhiều dạng join/index tổng quát. **FilterExpression không biến một cột thường thành khóa được tìm hiệu quả**. GSI giúp thêm một đường truy cập nhưng cần write/throughput/storage và dữ liệu GSI có thể trễ so với bảng.

**Không phải tất cả yêu cầu tìm kiếm phải nằm trong cùng một bảng**. Với tìm kiếm toàn văn, thống kê khối lượng lớn hay báo cáo nhiều chiều, đôi khi giải pháp đúng là một datastore/index chuyên dụng hoặc projection/batch pipeline khác, có chiến lược đồng bộ.

## 2. Partition key và sort key quyết định khả năng truy vấn

Một bảng DynamoDB có **primary key** thuộc một trong hai dạng:

- **Simple primary key:** chỉ có **partition key** (hash key). Một giá trị partition key xác định một item.
- **Composite primary key:** gồm **partition key + sort key**. Cặp giá trị này xác định một item; nhiều item có thể chia sẻ một partition key nhưng có sort key khác nhau.

Ví dụ:

~~~text
PK = ORG#org-42#MONTH#202611
SK = ORDER#2026-11-29T09:17:04.123Z#order-100

PK = ORG#org-42#MONTH#202611
SK = ORDER#2026-11-28T15:04:10.000Z#order-099

PK = ORG#org-99#MONTH#202611
SK = ORDER#2026-11-29T11:00:00.000Z#order-300
~~~

Đối với bảng có PK/SK:

| Thao tác | Điều kiện | Đặc điểm |
| --- | --- | --- |
| **GetItem** | Cung cấp **đúng cả PK và SK** | Đọc một item bằng khóa đầy đủ |
| **Query** | **PK = giá trị**; tùy chọn điều kiện trên SK | Đọc các item trong một key partition, theo sort key |
| **Scan** | Không cần partition key | Duyệt item trên bảng/index, có thể rất tốn chi phí |
| **FilterExpression** | Lọc dữ liệu sau quá trình đọc của Query/Scan | Không giảm item được đọc để tính read capacity |

Trong một **Query**, biểu thức điều kiện khóa luôn đòi hỏi **so sánh bằng đối với partition key**. Sort key (nếu có) hỗ trợ các điều kiện như bằng, so sánh phạm vi, **BETWEEN** hoặc **begins_with** theo loại dữ liệu/cú pháp phù hợp. Không thể thay **PK = :pk** bằng **PK LIKE '%foo%'**, cũng không tự query mọi PK có prefix giống nhau từ khóa bảng chính.

### 2.1. Sort key là chuỗi có thứ tự byte, không phải phép tìm kiếm tự do

Nếu dùng String sort key theo thời gian, chuẩn hóa timestamp:

~~~text
ORDER#2026-11-29T09:17:04.123Z#order-100
ORDER#2026-11-29T09:17:04.123Z#order-101
ORDER#2026-11-30T00:00:00.000Z#order-102
~~~

Chọn **UTC**, số chữ số cố định và một chuẩn biểu diễn duy nhất để thứ tự từ điển phù hợp thứ tự thời gian. **orderId** cuối key là tie-breaker khi hai đơn được tạo cùng millisecond.

Không trộn các biểu diễn **+07:00**, **Z**, số chữ số mili-giây dài ngắn khác nhau rồi mặc định sắp xếp chuỗi là sắp xếp thời gian tuyệt đối. Nếu muốn dùng số, có thể lưu timestamp epoch trong sort key kiểu Number, nhưng cách ghép prefix và ID cần thay đổi; phải chọn một dạng nhất quán.

### 2.2. Nhóm logic không đồng nghĩa một physical partition

Các item có cùng **partition key** tạo thành một item collection logic; DynamoDB ánh xạ dữ liệu đến physical partitions nội bộ và có thể điều chỉnh khi mở rộng. Nhưng **một giá trị key bị truy cập quá nóng vẫn có thể gây giới hạn/điểm nóng**. Không suy rằng mọi tenant nên có một PK duy nhất vì hệ thống tự mở rộng.

## 3. Một thiết kế thực tế cho AP1, AP2 và AP3

Để phục vụ nhiều yêu cầu mà không quét, ta dùng **một bảng CourseOrders** chứa hai loại item và một **GSI1**. Đây là một phương án minh họa, không phải schema duy nhất.

### 3.1. Item dạng OrderSummary cho danh sách theo tháng

~~~text
PK        = ORG#<tenant>#MONTH#<yyyyMM>
SK        = ORDER#<createdAtUtc>#<orderId>
entity    = OrderSummary
tenantId  = <tenant>
orderId   = <orderId>
createdAt = <ISO-UTC>
status    = PENDING
totalCents = 125000

GSI1PK    = ORG#<tenant>#STATUS#PENDING#MONTH#<yyyyMM>
GSI1SK    = ORDER#<createdAtUtc>#<orderId>
~~~

**AP2:** Query bảng chính bằng **PK = ORG#org-42#MONTH#202611**, điều kiện sort key **begins_with(SK,'ORDER#')**, **ScanIndexForward=false** để đảo thứ tự.

**AP3:** Query **GSI1** bằng **GSI1PK = ORG#org-42#STATUS#PENDING#MONTH#202611**, lấy item mới nhất trước theo **GSI1SK**.

Đặt tenantId trong cả PK chính và GSI1PK giúp query index luôn có điểm bắt đầu trong phạm vi tenant. Điều này **không thay thế kiểm tra quyền của user**, nhưng tránh kiểu GSI theo status toàn hệ dễ gây nóng hoặc lẫn dữ liệu tổ chức.

### 3.2. Item dạng OrderLocator cho tra cứu theo orderId

Vì AP1 chỉ có tenantId và orderId, không có month/createdAt, ta lưu một item tra cứu riêng:

~~~text
PK          = ORG#<tenant>#ORDER#<orderId>
SK          = META
entity      = OrderLocator
tenantId    = <tenant>
orderId     = <orderId>
monthBucket = <yyyyMM>
createdAt   = <ISO-UTC>
status      = PENDING
totalCents  = 125000
~~~

**AP1:** GetItem đúng **PK=ORG#org-42#ORDER#order-100**, **SK=META**. Nếu locator chỉ chứa khóa tới summary, có thể GetItem lần hai để lấy đầy đủ dữ liệu. Nếu locator chứa mọi thuộc tính cần cho màn hình chi tiết, một lần đọc là đủ nhưng sẽ có dữ liệu nhân bản.

**Đánh đổi:** khi tạo đơn, ta cần ghi locator và summary. DynamoDB **TransactWriteItems** có thể thực hiện một nhóm thao tác được hỗ trợ trên các item trong phạm vi giao dịch của DynamoDB, nhưng không miễn phí về chi phí, độ trễ và giới hạn service. Nếu một bên ghi thành công và bên kia không, dữ liệu có thể không nhất quán nếu chỉ gọi hai PutItem độc lập. Dùng transaction hoặc một workflow projection có reconcile theo mức độ yêu cầu.

### 3.3. Sơ đồ các đường truy cập

~~~mermaid
flowchart TD
    A["AP1: tenant + orderId"] --> B["GetItem: OrderLocator"]
    C["AP2: tenant + month"] --> D["Query: CourseOrders PK"]
    E["AP3: tenant + status + month"] --> F["Query: GSI1PK"]
    B --> G["Chi tiết đơn"]
    D --> H["Danh sách theo createdAt"]
    F --> I["Danh sách theo status"]
    J["AP4: nhiều tháng"] --> K["Nhiều Query có giới hạn + merge"]
~~~

### 3.4. Một bảng chứa nhiều entity types có phức tạp không?

Có. Đây là **single-table design**: dùng chung PK/SK với các prefix để phục vụ nhiều mẫu truy cập. Nó có thể giảm số hệ cần quản lý và giúp transaction giữa các item trong cùng bảng, nhưng đòi hỏi hợp đồng chặt chẽ về:

- Prefix, các kiểu item và version schema.
- Thuộc tính nào bắt buộc với OrderLocator hay OrderSummary.
- Ai là writer của mỗi loại item; khi đổi status, cập nhật/đối soát hai bản sao ra sao.
- GSI nào chỉ áp dụng cho loại item nào.
- TTL, retention, backfill và migration.

Không phải mọi bài toán nên dùng một bảng duy nhất. Nếu module nhỏ và access patterns đơn giản, nhiều bảng rõ ràng có thể dễ vận hành hơn. **Tối ưu số bảng không phải mục tiêu thay thế tối ưu truy vấn và độ tin cậy.**

## 4. Query khác Scan: điểm mấu chốt về giới hạn ngoài khóa

Trong DynamoDB:

~~~text
Query:
  KeyConditionExpression (dùng key để chọn phạm vi đọc)
     -> đọc item theo key/index
     -> áp FilterExpression (nếu có)
     -> trả kết quả

Scan:
  đọc một phần/toàn bộ bảng hoặc index
     -> áp FilterExpression (nếu có)
     -> trả kết quả
~~~

Giả sử một tháng có **200.000 đơn** của một tổ chức, trong đó chỉ **500 đơn** có status=PENDING.

| Phương án | Truy vấn | Dữ liệu phải xem xét |
| --- | --- | --- |
| **Query bảng + Filter** | PK=tenant-month, filter status=PENDING | Có thể phải đọc rất nhiều item trong tháng trước khi lọc |
| **Query GSI1** | GSI1PK=tenant-status-month | Định tuyến thẳng tới nhóm item theo status |
| **Scan + Filter** | Không có PK, filter tenant/status | Có thể phải đọc qua dữ liệu nhiều tổ chức/tháng |

**FilterExpression được áp sau bước đọc theo khóa**, nên không làm giảm read capacity đã tiêu thụ để đọc các item đó. Nó có thể giúp giảm payload trả về, nhưng không làm Query trở thành index lookup theo field ngoài key. Tương tự, **ProjectionExpression** hạn chế các thuộc tính trả về, không làm giảm chi phí RCU của dữ liệu được đọc theo cách tính kích thước item của DynamoDB.

### 4.1. Cú pháp KeyConditionExpression và FilterExpression

Ví dụ một Query đúng key:

~~~text
KeyConditionExpression:
  #pk = :partition AND begins_with(#sk, :prefix)

ExpressionAttributeNames:
  #pk -> PK
  #sk -> SK

ExpressionAttributeValues:
  :partition -> "ORG#org-42#MONTH#202611"
  :prefix    -> "ORDER#"
~~~

Nếu thêm filter:

~~~text
FilterExpression:
  #status = :status

ExpressionAttributeNames:
  #status -> status

ExpressionAttributeValues:
  :status -> "PENDING"
~~~

Query vẫn **đọc theo PK và SK trước**, rồi mới lọc status. Nếu status là tiêu chí được sử dụng thường xuyên, cần đánh giá **GSI hoặc cách sắp xếp item khác**.

### 4.2. Những gì KeyConditionExpression không làm được

Một số yêu cầu **không thể chuyển trực tiếp** thành Query theo bảng mẫu:

- “Tìm tất cả đơn có email chứa tên miền example.com” khi email không là key/index.
- “Lấy mọi đơn PENDING trên tất cả tenant” nếu không có một access path riêng.
- “Tìm tổng tiền lớn hơn 500.000, sắp theo giá trị giảm dần” khi trường tiền không nằm trong khóa/index phù hợp.
- “Tìm theo một phần orderId ở giữa chuỗi” không phải key equality hoặc begins_with trên SK.
- “Đọc orderId đơn lẻ trên bảng summary theo tenant-month” khi request thiếu month/createdAt.

Không nên chữa những trường hợp này bằng cách thêm **FilterExpression** và hy vọng cơ sở dữ liệu tự tìm ra index. Cần xác định lại API input, bổ sung locator/GSI, bảng projection hoặc dùng một hệ truy vấn/search khác.

## 5. GSI và LSI bổ sung access paths như thế nào?

**Global Secondary Index (GSI)** có partition key và sort key riêng (sort key có thể không có), có thể khác key của bảng chính. **Local Secondary Index (LSI)** chia sẻ partition key của bảng chính nhưng có sort key thay thế.

| Tiêu chí | GSI | LSI |
| --- | --- | --- |
| Partition key | Có thể khác base table | **Giống** base table |
| Sort key | Tùy chọn, có thể khác | Cần một sort key của index |
| Thời điểm tạo | Có thể thêm sau khi bảng tồn tại theo khả năng dịch vụ | Phải xác định khi tạo bảng |
| Consistent read | **Eventual consistency** cho GSI | Có thể strong hoặc eventual như đọc bảng, theo API |
| Capacity/throughput | Sử dụng năng lực đọc/ghi index riêng theo mô hình capacity | Đọc dùng năng lực bảng, có giới hạn item collection đặc thù |
| Projection | KEYS_ONLY, INCLUDE, ALL | Tương tự; LSI có thể đọc thêm thuộc tính từ bảng nếu chưa được project, với chi phí |
| Khả năng đọc theo tenant+status+month | Có, nếu key GSI được thiết kế phù hợp | Chỉ nếu partition key cơ sở đã hỗ trợ cùng key |

### 5.1. GSI không phải index duy nhất (unique index)

GSI cho phép **nhiều item cùng một giá trị GSI partition/sort key**; nó không tự đặt uniqueness constraint kiểu SQL. Nếu cần duy nhất của orderId theo tenant, dùng **conditional write trên item locator** hoặc một phương án kiểm soát uniqueness khác. Không kiểm tra “Query GSI không có item” rồi Put để suy rằng create-only an toàn dưới concurrent writes.

### 5.2. Sparse GSI

Chỉ item có các thuộc tính khóa GSI phù hợp mới được đưa vào index. Có thể tạo một index **thưa (sparse index)**: chỉ gán GSI1PK/GSI1SK cho những item thuộc loại cần index hoặc những trạng thái cần tìm.

Ví dụ chỉ PENDING order summary có GSI1PK:

~~~text
OrderSummary đang PENDING:
GSI1PK = ORG#org-42#STATUS#PENDING#MONTH#202611
  GSI1SK = ORDER#2026-11-29T09:17:04.123Z#order-100

OrderSummary đã COMPLETED:
  Không còn GSI1PK/GSI1SK (theo thiết kế index chỉ PENDING)
~~~

Như vậy Query GSI1 theo PENDING không cần FilterExpression status. Nhưng đường cập nhật trạng thái phải **thêm/xóa đúng các thuộc tính khóa GSI**; dữ liệu index được cập nhật bất đồng bộ, nên không bảo đảm node vừa chuyển trạng thái đã xuất hiện/biến mất ngay trong kết quả GSI.

Không trộn hai thiết kế GSI trong cùng adapter mà không công bố hợp đồng: một index đầy đủ theo status và một index sparse chỉ PENDING sẽ có semantics khi cập nhật và truy vấn khác nhau.

### 5.3. Projection: trả được gì từ GSI?

Ba kiểu projection thường gặp:

- **KEYS_ONLY:** các key của bảng/index bắt buộc.
- **INCLUDE:** key cộng một số thuộc tính non-key đã khai báo.
- **ALL:** tất cả thuộc tính của item.

**Query GSI chỉ đọc dữ liệu được project vào index**. Nếu UI yêu cầu payload không có trong projection, có thể cần GetItem thêm từ bảng chính theo PK/SK; không giả định DynamoDB tự fetch thuộc tính chưa project từ base table khi Query GSI. Ngược lại, **LSI** có khả năng fetch phần thuộc tính chưa được project từ base table trong trường hợp cho phép, làm thay đổi chi phí đọc.

Chi phí của **ALL** có thể lớn khi item chứa payload rộng: index chiếm thêm storage và write capacity. Với danh sách, thường chỉ cần các trường nhỏ như orderId, status, createdAt, totalCents.

### 5.4. LSI có ràng buộc item collection

Khi bảng có LSI, DynamoDB áp giới hạn kích thước **10 GB cho một item collection tương ứng partition key** theo quy tắc dịch vụ. Đừng chọn **PK = ORG#big-tenant** rồi lưu nhiều năm dữ liệu vào một item collection khi cần LSI. Time bucket có thể giúp phân nhỏ, nhưng làm truy vấn qua nhiều tháng phức tạp hơn.

## 6. Query theo tháng và GSI với dữ liệu ví dụ

Giả sử:

~~~text
Base table CourseOrders

PK=ORG#org-42#MONTH#202611
  SK=ORDER#2026-11-29T09:17:04.123Z#order-100
  SK=ORDER#2026-11-28T08:15:00.000Z#order-099
  SK=ORDER#2026-11-20T12:00:00.000Z#order-080

GSI1 (trên OrderSummary):
GSI1PK=ORG#org-42#STATUS#PENDING#MONTH#202611
  GSI1SK=ORDER#2026-11-29T09:17:04.123Z#order-100
  GSI1SK=ORDER#2026-11-20T12:00:00.000Z#order-080
~~~

Trong bảng chính, **Query PK** lấy tất cả đơn tháng 11; **ScanIndexForward=false** trả theo SK giảm dần. Trong **GSI1**, Query GSI1PK chỉ lấy các đơn PENDING được index và sắp theo GSI1SK.

Hai truy vấn có thể nhận khác kết quả trong một khoảng ngắn sau khi trạng thái thay đổi, vì **GSI chỉ hỗ trợ eventual consistency**. Khi API cần xác minh trạng thái ngay sau thao tác thanh toán, đọc bảng chính/locator phù hợp và kiểm tra trạng thái nguồn thay vì mặc định dashboard GSI đã cập nhật tức thì.

## 7. 1 MB, Limit và LastEvaluatedKey: phân trang đúng

DynamoDB **Query và Scan xử lý tối đa khoảng 1 MB dữ liệu cho mỗi page phản hồi trước khi lọc**, hoặc dừng sớm theo **Limit** số item được đánh giá, tùy điều kiện tới trước.

Phân biệt:

| Thuộc tính/khái niệm | Ý nghĩa |
| --- | --- |
| **Limit = 50** | Giới hạn số **item được đánh giá** trong một operation trước FilterExpression; không bảo đảm 50 item khớp |
| **FilterExpression** | Loại bỏ item sau đọc, có thể tạo trang trả ít hoặc 0 item |
| **Count** | Số item trả về sau filter trong một response |
| **ScannedCount** | Số item đã được đánh giá trước filter trong một response |
| **LastEvaluatedKey** | Vị trí cần dùng để tiếp tục nếu còn khả năng có thêm dữ liệu; không phải business ID |
| **ExclusiveStartKey** | Key continuation của request trang sau |
| **1 MB/page** | Giới hạn kích thước dữ liệu trên một operation, không phải số row cố định |

Ví dụ: Query với **Limit=50** trên partition có hàng trăm đơn, nhưng chỉ 3 item đầu thỏa filter status=PENDING. Response có thể có **Count=3**, **ScannedCount=50** và **LastEvaluatedKey** không rỗng. Nếu 50 item đều bị filter, **items có thể rỗng mà LastEvaluatedKey vẫn còn**. Chỉ dừng khi quy tắc hết trang/continuation của DynamoDB cho thấy đã duyệt xong.

~~~mermaid
flowchart TD
    A["Query PK = tenant-month"] --> B["Đọc tối đa 1 MB hoặc Limit item"]
    B --> C["Áp FilterExpression"]
    C --> D["Trả items + Count + ScannedCount"]
    D --> E{"LastEvaluatedKey còn?"}
    E -- "Có" --> F["Request tiếp với ExclusiveStartKey"]
    F --> B
    E -- "Không" --> G["Kết thúc traversal"]
~~~

### 7.1. Một trang UI không luôn tương ứng một Query

Nếu UI yêu cầu **25 item phù hợp filter**, nhưng mỗi page chỉ trả 2 hoặc 3 item vì filter hẹp, backend phải quyết định:

- Trả số item thực tế cùng continuation token.
- Hoặc lặp thêm Query trong **ngân sách số lần gọi/bytes/deadline** cho đến khi đủ 25, nhưng phải lưu continuation chính xác và tránh đọc vượt các giới hạn.
- Tốt hơn, nếu access pattern phổ biến, thiết kế GSI để giảm nhu cầu filter.

Không viết vòng lặp “cho đến khi tìm đủ 25” không có giới hạn: có thể đọc gần hết bảng, gây bão RCU trong một HTTP request.

### 7.2. Page token không phải bằng chứng quyền truy cập

**LastEvaluatedKey** có thể chứa PK/SK và thông tin định danh. Không trả raw token nếu nó có thể bị client chỉnh sửa để dùng cho tenant/index/query khác mà không được kiểm chứng.

Một API an toàn thường tạo continuation token opaque hoặc được ký, gắn với:

- tenantId đã được ủy quyền;
- mẫu truy vấn, index, bucket, sort direction và filter;
- page size/giới hạn, thời điểm hết hạn token;
- dữ liệu **LastEvaluatedKey** cần để tái tạo request.

Trước khi đọc trang kế, validate token và quyền một lần nữa. Token không tự tạo snapshot; item thêm/xóa/sửa giữa các trang có thể ảnh hưởng kết quả. Nếu yêu cầu xuất dữ liệu đầy đủ đúng một lần, cần checkpoint/idempotency ở job phù hợp, không coi paging state là transaction snapshot.

## 8. Java: chuẩn hóa khóa bằng một KeyFactory

Ứng dụng không nên ghép tên khóa rải rác trong controller, service, repository và scheduled job. Một **KeyFactory** tạo đúng chuỗi key từ dữ liệu đã được kiểm tra; nó cũng tránh tenantId hoặc orderId chứa ký tự phân cách **#** tạo va chạm.

Ví dụ Java 17+:

~~~java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.Objects;

public final class OrderKeyFactory {
    private static final DateTimeFormatter MONTH =
        DateTimeFormatter.ofPattern("yyyyMM")
            .withZone(ZoneOffset.UTC);

    private static final DateTimeFormatter UTC_MILLIS =
        new DateTimeFormatterBuilder()
            .appendInstant(3)
            .toFormatter();

    private static String encoded(String source) {
        Objects.requireNonNull(source, "ID");
        byte[] bytes = source.getBytes(StandardCharsets.UTF_8);
        if (source.isBlank() || bytes.length > 128) {
            throw new IllegalArgumentException("ID không hợp lệ");
        }
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }

    private static String utcTime(Instant time) {
        Objects.requireNonNull(time);
        return UTC_MILLIS.format(
            time.truncatedTo(ChronoUnit.MILLIS));
    }

    public String summaryPk(String tenantId, Instant time) {
        return "ORG#" + encoded(tenantId)
            + "#MONTH#" + MONTH.format(time);
    }

    public String summarySk(Instant time, String orderId) {
        return "ORDER#" + utcTime(time)
            + "#" + encoded(orderId);
    }

    public String locatorPk(String tenantId, String orderId) {
        return "ORG#" + encoded(tenantId)
            + "#ORDER#" + encoded(orderId);
    }

    public String statusIndexPk(
            String tenantId, String status, Instant time) {
        String safeStatus = switch (status) {
            case "PENDING" -> "PENDING";
            case "COMPLETED" -> "COMPLETED";
            case "CANCELLED" -> "CANCELLED";
            default -> throw new IllegalArgumentException(
                "Trạng thái không hỗ trợ");
        };
        return "ORG#" + encoded(tenantId)
            + "#STATUS#" + safeStatus
            + "#MONTH#" + MONTH.format(time);
    }
}
~~~

**Đọc kỹ các giới hạn:**

- Base64 URL-safe của UTF-8 chỉ ngăn lẫn ký tự phân cách; **không mã hóa bảo mật** và có thể giải ngược. Không đưa email/token/secret thô làm key.
- Việc chuẩn hóa ID (hoa/thường, UUID) phải theo domain contract trước khi gọi factory. Base64 không biến hai biểu diễn tương đương thành một ID.
- Ví dụ thu gọn thời gian tới mili-giây để sort key ổn định. Nếu nghiệp vụ thực sự cần phân biệt hai thời điểm trong cùng một mili-giây, ID cuối key phải bảo đảm khác nhau hoặc định nghĩa đơn vị timestamp khác.
- Factory không xác minh người gọi thuộc tenant; **authorization phải xảy ra trước**.
- Code này tạo **cùng định dạng** nhưng item ví dụ trước viết tenantId dễ đọc. Trong DB thực, các token động phải dùng kết quả encode nhất quán cho mọi đường ghi/đọc.
- Một schema key đã triển khai là hợp đồng dữ liệu bền vững; đổi cách encode cần migration, không chỉ sửa một method.

### 8.1. Vì sao không dùng email hoặc tên tổ chức làm key?

Tên/email có thể thay đổi, trùng, chứa PII và khiến xóa/chuyển namespace khó kiểm soát. Dùng **tenant ID và order ID ổn định**. Nếu access pattern tìm theo email là bắt buộc, tạo một **HMAC digest bằng secret do hệ thống quản lý** hoặc một mã định danh được cấp riêng, cùng index/lookup phù hợp; lưu ý giải pháp này vẫn cần chính sách rotate secret, chuẩn hóa email và hạn chế quyền. **Hash thường trên email có không gian đoán được không phải biện pháp bảo vệ PII đầy đủ.**

## 9. Java AWS SDK v2: đọc một đơn bằng GetItem

Khi biết tenantId và orderId, **OrderLocator** có khóa đầy đủ:

~~~text
PK = ORG#<encodedTenantId>#ORDER#<encodedOrderId>
SK = META
~~~

Ví dụ:

~~~java
import java.util.Map;
import java.util.Optional;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public final class OrderLookupStore {
    private final DynamoDbClient dynamo;
    private final OrderKeyFactory keys;
    private final String tableName;

    public OrderLookupStore(
            DynamoDbClient dynamo,
            OrderKeyFactory keys,
            String tableName) {
        this.dynamo = dynamo;
        this.keys = keys;
        this.tableName = tableName;
    }

    private static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    public Optional<Map<String, AttributeValue>> find(
            String authorizedTenantId, String orderId) {
        Map<String, AttributeValue> key = Map.of(
            "PK", s(keys.locatorPk(
                authorizedTenantId, orderId)),
            "SK", s("META")
        );
        GetItemResponse response = dynamo.getItem(
            GetItemRequest.builder()
                .tableName(tableName)
                .key(key)
                .consistentRead(true)
                .build()
        );
        return response.item().isEmpty()
            ? Optional.empty()
            : Optional.of(response.item());
    }
}
~~~

**Đây là lookup key-based**, không phải Scan. **consistentRead(true)** có thể dùng khi đọc trực tiếp base table trong Region cho phép; nó không phải bảo đảm transaction giữa hai item locator/summary và **không áp dụng cho GSI**.

**Optional.empty** ở đây biểu diễn item không được tìm thấy. Nếu DynamoDB trả lỗi permission, timeout, throttling hoặc sai schema, SDK sẽ ném exception; đừng bắt toàn bộ exception rồi trả Optional.empty, vì lỗi hạ tầng không đồng nghĩa dữ liệu không tồn tại.

Với dữ liệu production, nên map **Map<String, AttributeValue>** sang một domain DTO được validate: kiểm tra entity type, tenantId, version, kiểu String/Number, trạng thái và quyền. Không trả raw item chứa thuộc tính nội bộ trực tiếp cho HTTP client.

## 10. Java AWS SDK v2: Query danh sách theo tháng

**QueryRequest** dùng KeyConditionExpression để chọn item theo **PK và prefix SK**. Ví dụ mã Java:

~~~java
import java.time.Instant;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

public final class OrderListStore {
    private final DynamoDbClient dynamo;
    private final OrderKeyFactory keys;
    private final String tableName;

    public OrderListStore(
            DynamoDbClient dynamo,
            OrderKeyFactory keys,
            String tableName) {
        this.dynamo = dynamo;
        this.keys = keys;
        this.tableName = tableName;
    }

    private static AttributeValue s(String text) {
        return AttributeValue.builder().s(text).build();
    }

    public QueryResponse newestInMonth(
            String authorizedTenantId,
            Instant dateWithinMonth,
            Map<String, AttributeValue> continuation) {

        QueryRequest.Builder request = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression(
                "#pk = :pk AND begins_with(#sk, :prefix)")
            .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK"
            ))
            .expressionAttributeValues(Map.of(
                ":pk", s(keys.summaryPk(
                    authorizedTenantId, dateWithinMonth)),
                ":prefix", s("ORDER#")
            ))
            .scanIndexForward(false)
            .limit(50)
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

        if (continuation != null && !continuation.isEmpty()) {
            request.exclusiveStartKey(continuation);
        }
        return dynamo.query(request.build());
    }
}
~~~

Ở đây **dateWithinMonth** chỉ được dùng để tính đúng bucket yyyyMM; nó không phải điều kiện thời gian chi tiết. Nếu API cần giới hạn từ ngày 10 tới ngày 20 của tháng, hãy bổ sung điều kiện SK phù hợp, không dùng FilterExpression trên createdAt nếu thứ tự SK có thể tận dụng range.

**Quan trọng:** method này trả **một trang DynamoDB**, không nhất thiết 50 item. Nó không tự fetch tất cả trang. Caller phải đọc **response.lastEvaluatedKey()** và dùng cho request kế tiếp nếu hợp lệ.

### 10.1. Duyệt trang trong một job có trần

~~~java
import java.time.Instant;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

public int inspectAtMostThreePages(
        OrderListStore store, String authorizedTenantId,
        Instant month) {

    Map<String, AttributeValue> last = Map.of();
    int totalReturned = 0;

    for (int page = 0; page < 3; page++) {
        QueryResponse response =
            store.newestInMonth(authorizedTenantId, month, last);

        totalReturned += response.items().size();
        System.out.println(
            "page=" + page +
            ", returned=" + response.count() +
            ", evaluated=" + response.scannedCount()
        );

        last = response.lastEvaluatedKey();
        if (last == null || last.isEmpty()) {
            break;
        }
    }
    return totalReturned;
}
~~~

Đây là **fragment method** đặt trong class sử dụng OrderListStore. Job thật cần deadline, số lần gọi tối đa, metric RCU, kiểm soát memory và checkpoint. Nếu dừng sau ba page nhưng last key vẫn còn, phải báo rõ **kết quả chưa đầy đủ**, không tuyên bố đã duyệt hết tháng.

### 10.2. Vì sao không dùng FilterExpression để luôn trả đủ 50 row?

Nếu Query đọc 50 item rồi filter còn 0, việc tiếp tục cần **ExclusiveStartKey**. Nếu callback/API chỉ kiểm tra **response.items().isEmpty()** rồi kết luận hết dữ liệu, sẽ làm mất bản ghi hợp lệ ở trang sau.

Ví dụ bổ sung filter vào QueryRequest:

~~~java
QueryRequest.Builder filtered = QueryRequest.builder()
    .tableName(tableName)
    .keyConditionExpression("#pk = :pk")
    .filterExpression("#st = :status")
    .expressionAttributeNames(Map.of(
        "#pk", "PK",
        "#st", "status"
    ))
    .expressionAttributeValues(Map.of(
        ":pk", s(pk),
        ":status", s("PENDING")
    ))
    .limit(50);
~~~

Đây là fragment sử dụng các biến **tableName, pk** và helper **s** tại call-site. Khi dùng FilterExpression như ví dụ này, **Limit=50** áp ở bước item được xét, **không** có nghĩa luôn trả đủ 50 item PENDING. Với AP3 thường xuyên, **Query GSI1** phù hợp hơn.

## 11. Java AWS SDK v2: Query theo GSI1

Giả sử index **GSI1** có key schema:

~~~text
GSI1PK (String partition key)
GSI1SK (String sort key)
~~~

Với một summary trạng thái PENDING, index key đã được ghi/duy trì trong item. Query:

~~~java
import java.time.Instant;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

public QueryResponse pendingInMonth(
        String authorizedTenantId, Instant month) {

    String pk = keys.statusIndexPk(
        authorizedTenantId, "PENDING", month);

    QueryRequest request = QueryRequest.builder()
        .tableName(tableName)
        .indexName("GSI1")
        .keyConditionExpression(
            "#gpk = :pk AND begins_with(#gsk, :prefix)")
        .expressionAttributeNames(Map.of(
            "#gpk", "GSI1PK",
            "#gsk", "GSI1SK"
        ))
        .expressionAttributeValues(Map.of(
            ":pk", s(pk),
            ":prefix", s("ORDER#")
        ))
        .scanIndexForward(false)
        .limit(50)
        .consistentRead(false)
        .build();

    return dynamo.query(request);
}
~~~

Đây là **method fragment** dùng lại fields **dynamo, keys, tableName** và helper **s** từ một adapter tương tự OrderListStore. **consistentRead(false)** được ghi tường minh để nhắc rằng **GSI chỉ hỗ trợ đọc eventual-consistent**; yêu cầu **consistentRead(true)** trên GSI là không hợp lệ.

**Không thể chỉ thêm indexName nếu item chưa có thuộc tính khóa của GSI**. Cần thiết kế đường ghi cập nhật GSI1PK/GSI1SK và projection; khi status thay đổi, dữ liệu GSI được cập nhật bất đồng bộ. Nếu ứng dụng phải trả kết quả chính xác ngay sau thanh toán, xác minh bằng base-table lookup hoặc một workflow nhất quán phù hợp, không coi dashboard GSI là nguồn sự thật tức thời.

## 12. DynamoDbEnhancedClient: có cần dùng thay low-level SDK?

AWS SDK for Java 2.x cung cấp **DynamoDbClient** (low-level, trả AttributeValue) và **DynamoDbEnhancedClient** (ánh xạ bean/immutable schema). Enhanced Client giảm code mapping:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbBean;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbAttribute;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSortKey;

@DynamoDbBean
public class OrderLocatorItem {
    private String pk;
    private String sk;
    private String tenantId;
    private String orderId;
    private String status;

    @DynamoDbPartitionKey
    @DynamoDbAttribute("PK")
    public String getPk() { return pk; }
    public void setPk(String pk) { this.pk = pk; }

    @DynamoDbSortKey
    @DynamoDbAttribute("SK")
    public String getSk() { return sk; }
    public void setSk(String sk) { this.sk = sk; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }
    public String getOrderId() { return orderId; }
    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }
    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

Ví dụ ánh xạ bảng:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;

DynamoDbEnhancedClient enhanced =
    DynamoDbEnhancedClient.builder()
        .dynamoDbClient(dynamo)
        .build();

DynamoDbTable<OrderLocatorItem> orders =
    enhanced.table(
        "CourseOrders",
        TableSchema.fromBean(OrderLocatorItem.class)
    );
~~~

Enhanced Client giúp giữ schema của một **item type** rõ ràng, nhưng **không tự thiết kế PK/SK/GSI hay rewrite một Query thành index lookup**. Trong single-table design có nhiều loại item, bạn có thể cần các schema/adapter riêng với item discriminator **entity**, hoặc dùng low-level SDK cho một số phép đọc/ghi. Cần hiểu mapping trong production, null behavior, converters, version và index keys.

**Không nhầm annotation @DynamoDbPartitionKey/@DynamoDbSortKey với annotation của Spring Data Cassandra/MongoDB**; mỗi công nghệ có semantics của key/index khác nhau.

## 13. Ghi điều kiện: uniqueness và idempotency theo đúng khóa

Một yêu cầu tạo order có thể được gửi hai lần vì người dùng bấm lại hoặc gateway retry. **PutItem** thông thường có thể thay thế item cùng khóa; muốn tạo mới có điều kiện, sử dụng **ConditionExpression**.

Ví dụ tạo locator:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;

Map<String, AttributeValue> locator = Map.of(
    "PK", AttributeValue.builder()
        .s(keys.locatorPk(tenantId, orderId)).build(),
    "SK", AttributeValue.builder().s("META").build(),
    "entity", AttributeValue.builder().s("OrderLocator").build(),
    "orderId", AttributeValue.builder().s(orderId).build(),
    "tenantId", AttributeValue.builder().s(tenantId).build()
);

try {
    dynamo.putItem(PutItemRequest.builder()
        .tableName(tableName)
        .item(locator)
        .conditionExpression("attribute_not_exists(#pk)")
        .expressionAttributeNames(Map.of("#pk", "PK"))
        .build());
} catch (ConditionalCheckFailedException alreadyExists) {
    // Đây là xung đột khóa hoặc attempt trùng, không phải lỗi mạng.
    // Đọc/đối soát business ID và trả kết quả phù hợp.
}
~~~

Đây là fragment với **dynamo, keys, tenantId, orderId, tableName** đã được định nghĩa. Vì PutItem nhắm một item với khóa **PK+SK** đầy đủ, điều kiện **attribute_not_exists(PK)** được đánh giá trên item tại đúng khóa đó. Nó ngăn ghi đè item đã có cùng PK/SK.

**Không tự suy ra global uniqueness của orderId** từ một khóa gồm tenantId và orderId. Nếu yêu cầu orderId duy nhất toàn hệ, cần một khóa/locator có phạm vi toàn hệ hoặc cơ chế dedup riêng, với ràng buộc bảo mật thích hợp.

### 13.1. Tạo locator và summary cùng nhau

Nếu yêu cầu cả locator và summary xuất hiện đồng thời theo business flow, dùng **TransactWriteItems** cho một nhóm thay đổi được DynamoDB hỗ trợ:

~~~java
import java.util.List;
import software.amazon.awssdk.services.dynamodb.model.Put;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItem;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItemsRequest;

TransactWriteItem locatorWrite = TransactWriteItem.builder()
    .put(Put.builder()
        .tableName(tableName)
        .item(locatorItem)
        .conditionExpression("attribute_not_exists(PK)")
        .build())
    .build();

TransactWriteItem summaryWrite = TransactWriteItem.builder()
    .put(Put.builder()
        .tableName(tableName)
        .item(summaryItem)
        .conditionExpression("attribute_not_exists(PK)")
        .build())
    .build();

dynamo.transactWriteItems(
    TransactWriteItemsRequest.builder()
        .clientRequestToken(operationId)
        .transactItems(List.of(locatorWrite, summaryWrite))
        .build()
);
~~~

Ở đây **locatorItem/summaryItem** là hai map AttributeValue đầy đủ khóa và các field contract; **operationId** là token yêu cầu ổn định khi retry, theo giới hạn/độ dài/khung idempotency của API DynamoDB. Tạo lại payload khác trong khi dùng cùng token có thể gây xung đột idempotent parameters.

**Phạm vi transaction là các item cơ sở nằm trong khả năng của TransactWriteItems**, không phải một transaction liên DynamoDB và Redis/MongoDB/Neo4j. Cần kiểm tra giới hạn số item, tổng dung lượng, Region/account và loại thao tác theo phiên bản dịch vụ. GSI được cập nhật bất đồng bộ từ thay đổi bảng chính, không biến Query GSI thành consistent read ngay sau transaction.

Nếu kiến trúc chọn **projection eventual** thay vì transaction, cần công bố rõ locator/summary có thể lệch tạm, kèm retry, event idempotency, reconcile và observability.

### 13.2. Cập nhật trạng thái với condition/version

Khi order đi từ PENDING sang COMPLETED, cập nhật có điều kiện:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;

dynamo.updateItem(UpdateItemRequest.builder()
    .tableName(tableName)
    .key(orderSummaryKey)
    .updateExpression(
        "SET #st = :next, #v = :nextVersion, " +
        "#gsi = :newGsiPk")
    .conditionExpression(
        "#st = :expected AND #v = :expectedVersion")
    .expressionAttributeNames(Map.of(
        "#st", "status",
        "#v", "version",
        "#gsi", "GSI1PK"
    ))
    .expressionAttributeValues(Map.of(
        ":next", AttributeValue.builder().s("COMPLETED").build(),
        ":expected", AttributeValue.builder().s("PENDING").build(),
        ":expectedVersion", AttributeValue.builder().n("3").build(),
        ":nextVersion", AttributeValue.builder().n("4").build(),
        ":newGsiPk", AttributeValue.builder().s(
            keys.statusIndexPk(tenantId, "COMPLETED", createdAt)
        ).build()
    ))
    .build());
~~~

Đây là một **fragment minh họa**, giả định item có status/version và GSI1PK theo thiết kế **index đầy đủ theo status**. Nếu dùng **sparse GSI chỉ index PENDING**, chuyển COMPLETED phải **REMOVE GSI1PK/GSI1SK** theo quy tắc thay vì SET key COMPLETED.

**UpdateItem chỉ thay một item**. Nếu locator cũng lưu status, phải cập nhật/đối soát nó, có thể đưa hai updates vào transaction theo nhu cầu. ConditionExpression ngăn writer dựa trên version cũ ghi đè; **ConditionalCheckFailedException** cần được chuyển thành conflict/đối soát, không retry vô hạn.

Khi response timeout, không tự suy ghi đã thất bại. Đọc lại item theo khóa (với consistency phù hợp), kiểm tra version/operationId rồi quyết định retry. Retry thao tác **ADD counter** hoặc tạo ID mới mỗi lần có thể gây tác dụng lặp.

## 14. Chi phí đọc/ghi: biết DynamoDB tính theo item nào

DynamoDB cung cấp mô hình **on-demand** hoặc **provisioned throughput** với các đơn vị năng lực đọc/ghi. Chi phí thực phụ thuộc table class, Region, kiểu capacity, kích thước item, consistency, giao dịch, backup và các tính năng liên quan; không dùng một công thức duy nhất để dự đoán toàn bộ hóa đơn.

Về nguyên lý:

- Đọc được tính theo **đơn vị kích thước item** và loại consistency. Với standard reads, một strongly consistent read của tối đa 4 KB thường cần 1 read capacity unit; eventual-consistent read của cùng mức dữ liệu thường dùng một nửa năng lực đó. Đọc transaction có cách tính khác.
- Ghi tiêu thụ năng lực theo kích thước item và tính chất thao tác, thường theo bậc 1 KB với write thông thường. Transactional writes và các tính năng bổ sung có chi phí khác.
- **Query với FilterExpression** vẫn tiêu thụ read capacity cho dữ liệu đã được đọc/đánh giá trước lọc.
- **Query trên GSI** tiêu thụ năng lực đọc index, dựa trên item được project, không nhất thiết có kích thước như item bảng chính.
- **GSI write** phát sinh năng lực ghi và storage theo dữ liệu index; sửa status dẫn đến thay đổi các thuộc tính khóa GSI có thể tạo nhiều hoạt động index.
- Truy vấn nhiều partition hoặc quá nhiều page làm tổng chi phí tăng ngay cả khi mỗi request nhỏ.

| Thay đổi thiết kế | Tác động có thể thấy | Cần đo |
| --- | --- | --- |
| Filter status trên bảng chính | Đọc cả item không khớp rồi loại đi | **ScannedCount/Count**, RCU và latency |
| Query đúng GSI status | Đọc nhóm item phù hợp hơn | GSI RCU, write/storage overhead, lag |
| Project chỉ các field danh sách vào GSI | Item index nhỏ hơn | Chi phí GSI và cần GetItem thêm hay không |
| Query nhiều tháng | Tăng số lần Query/fan-out | Request count, tail latency, tổng RCU |
| Dùng ALL projection trên payload rộng | Index phình to | Storage, WCU, latency |
| Lặp GetItem nhiều lần để lấy chi tiết | Tăng round-trip | BatchGetItem khi phù hợp, retry unprocessed keys |
| Thêm status vào partition key | Đọc status tốt hơn | Chi phí migration/cập nhật item khi status đổi |

**ProjectionExpression không phải “giảm RCU theo số cột trả ra”.** DynamoDB tính capacity theo kích thước item đọc từ table/index và loại consistency, không chỉ theo bytes xuất ra HTTP. Tuy nhiên projection vẫn giảm payload mạng và chi phí deserialize ở Java, nên vẫn hữu ích.

### 14.1. Theo dõi ConsumedCapacity

Với AWS SDK v2, request có thể bật:

~~~java
QueryRequest request = QueryRequest.builder()
    .tableName(tableName)
    .keyConditionExpression("#pk = :pk")
    .expressionAttributeNames(Map.of("#pk", "PK"))
    .expressionAttributeValues(Map.of(":pk", s(pk)))
    .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
    .build();

QueryResponse result = dynamo.query(request);
if (result.consumedCapacity() != null) {
    System.out.println(
        "capacity=" + result.consumedCapacity().capacityUnits()
    );
}
System.out.println(
    "returned=" + result.count()
    + ", evaluated=" + result.scannedCount()
);
~~~

Đây là fragment cùng namespace/import helper như **OrderListStore** trước đó. **ConsumedCapacity** là số liệu phản hồi theo phạm vi request, không phải toàn bộ hóa đơn hoặc mọi tác động hệ thống. Với giao dịch, index và workload đa request cần ghi metric trên đúng thao tác/nguồn. Không gắn raw tenantId/orderId làm metric label với cardinality không kiểm soát.

## 15. Hot partitions, write sharding và time buckets

Giả sử một tổ chức rất lớn tạo hàng chục nghìn đơn mỗi giây. Nếu mọi đơn của tháng dùng cùng:

~~~text
PK = ORG#big-tenant#MONTH#202611
~~~

thì một giá trị partition key có thể tạo **hot key** dù service DynamoDB tự quản lý physical partitions và có cơ chế thích ứng throughput. Đây là một rủi ro thiết kế riêng với skew theo tenant.

### 15.1. Chọn kích thước bucket theo dữ liệu và tải

| Bucket | Điểm mạnh | Điểm yếu |
| --- | --- | --- |
| Một PK cho cả tenant | Query lịch sử đơn giản | Dễ thành item collection/hot key lớn |
| Theo tháng | Ít partition logic, query UI tháng thuận tiện | Tenant siêu lớn vẫn nóng |
| Theo ngày | Phân tán hơn theo thời gian | Query tháng cần nhiều ngày/Query |
| Theo giờ | Hạn chế khối lượng mỗi bucket | Query nhiều giờ, sắp xếp/tổng hợp phức tạp |
| Tenant + tháng + shard | Giảm tải trên một giá trị PK | Query phải fan-out nhiều shard rồi merge |

Chọn bucket theo **lưu lượng tối đa của một tenant**, phân phối read/write theo thời gian, yêu cầu API và giới hạn vận hành. Không phải cứ tăng shard là tốt: càng nhiều shard thì API danh sách phải Query nhiều partition, kiểm soát concurrency, sắp xếp và checkpoint khó hơn.

### 15.2. Write sharding cho tenant quá nóng

Một phương án:

~~~text
PK = ORG#<tenant>#MONTH#<yyyyMM>#SHARD#00
PK = ORG#<tenant>#MONTH#<yyyyMM>#SHARD#01
PK = ORG#<tenant>#MONTH#<yyyyMM>#SHARD#02
PK = ORG#<tenant>#MONTH#<yyyyMM>#SHARD#03
~~~

Writer chọn shard bằng **hash ổn định của orderId** modulo số shard, tránh dùng random shard khác nhau qua mỗi retry. Reader cần Query đủ các shard được hỗ trợ và merge theo createdAt/orderId. Nếu đổi số shard, cùng orderId có thể bị định tuyến sang nơi khác; cần version cho shard scheme, lookup ổn định hoặc kế hoạch migration.

**GSI cũng có thể nóng.** Nếu mọi đơn PENDING của tenant lớn dùng một **GSI1PK** duy nhất, tối ưu base table vẫn chưa đủ. Phải đo traffic theo **base PK và GSI PK**; cân nhắc bucket hoặc shard index theo yêu cầu.

### 15.3. Truy vấn qua nhiều bucket

AP4 “tất cả đơn ba tháng gần nhất” có thể:

1. Xác định danh sách bucket tháng UTC cần đọc.
2. Query mỗi bucket với giới hạn page và concurrency.
3. Merge kết quả theo timestamp và tie-breaker.
4. Trả một trang kết quả với token chứa trạng thái continuation **của từng bucket**, được xác thực.
5. Chặn số bucket tối đa và đặt deadline.

Không chỉ nối ba danh sách rồi sort một trang là đủ cho mọi pagination: nếu bucket A có hàng nghìn item và B/C ít hơn, cần một cách merge đảm bảo không bỏ sót hoặc lặp khi đọc trang sau. Với nhu cầu cross-bucket thường xuyên, cân nhắc một index/projection khác phù hợp hơn.

## 16. Multi-tenancy: tenant trong key không tự cấp quyền

Trong schema mẫu, PK luôn bắt đầu bằng **ORG#...** nhưng ứng dụng phải bảo đảm tenantId là ID đã được xác thực/ủy quyền. Một request:

~~~text
GET /orgs/org-B/orders/order-100
User đang đăng nhập thuộc org-A
~~~

có thể tạo PK hợp lệ theo org-B. Nếu controller đưa thẳng orgId từ URL vào KeyFactory mà không kiểm tra membership, DynamoDB không tự biết người dùng HTTP thuộc tổ chức nào.

Luồng an toàn:

~~~mermaid
flowchart TD
    A["HTTP request + identity"] --> B["Xác thực"]
    B --> C{"Có quyền tenant và hành động?"}
    C -- "Không" --> F["Trả lỗi trước khi gọi DB"]
    C -- "Có" --> D["Validate ID/bucket/filter/page size"]
    D --> E["OrderKeyFactory tạo PK/SK và GSI key"]
    E --> G["GetItem/Query/Update có condition"]
    G --> H["Map item -> DTO theo quyền"]
~~~

Các lớp bảo vệ:

- **Application authorization:** xác định active tenant từ security context; kiểm tra role/quyền ở từng API.
- **IAM least privilege:** cấp cho service chỉ những hành động/bảng/index cần dùng; xem xét condition keys như **dynamodb:LeadingKeys** trong kiến trúc cho phép ràng buộc key prefix.
- **Credential scope:** một IAM role dùng chung cho mọi tenant không tự ánh xạ một người dùng HTTP thành IAM principal riêng. Nếu dùng chung role, application boundary vẫn rất quan trọng.
- **Encryption, logging, backup và retention:** không lưu PII không cần thiết trong PK/GSI key hoặc log.
- **Rate limit/quota theo tenant:** bảo vệ shared capacity trước tổ chức gửi quá nhiều truy vấn.
- **Tenant isolation test:** cùng orderId ở hai tenant không được trả dữ liệu chéo, kể cả khi dùng GSI, pagination token hoặc lookup.

**ConditionExpression và PK scope không tự thay thế authorization.** Chúng hỗ trợ dữ liệu đúng và chống xung đột, còn quyền truy cập là quyết định độc lập.

## 17. Consistency: bảng chính, GSI và giao dịch không giống nhau

Một thiết kế tốt phải xác định **màn hình nào chấp nhận eventual consistency** và **màn hình nào cần đọc được ghi mới nhất**.

| Đường đọc | Consistency | Hệ quả thiết kế |
| --- | --- | --- |
| GetItem trên base table | Có thể eventual hoặc strongly consistent theo yêu cầu/API/Region | Dùng strong nếu cần đọc ngay sau một ghi thành công |
| Query trên base table | Có thể chọn strong theo khả năng DynamoDB | Chú ý chi phí/độ trễ và paging |
| Query trên LSI | Có thể strong hoặc eventual theo hỗ trợ | LSI dùng cùng partition key table |
| Query trên GSI | **Chỉ eventual consistency** | Không yêu cầu strong read trên GSI |
| TransactGetItems | Transactionally consistent trên các item được đọc trong phạm vi API | Không biến GSI thành snapshot nhất quán |
| TransactWriteItems | Ghi nhiều item theo transactional semantics của service trong giới hạn | GSI vẫn phản ánh bất đồng bộ sau commit |

Ví dụ thanh toán vừa cập nhật status:

~~~text
T0: OrderSummary status chuyển PENDING -> COMPLETED.
T1: Giao dịch base-table hoàn tất.
T2: API GET bằng key chính (strong read) thấy COMPLETED.
T3: GSI PENDING hoặc COMPLETED có thể còn phản ánh cũ.
T4: GSI được cập nhật, dashboard phản ánh mới.
~~~

**Đừng lấy sự trễ của GSI làm bằng chứng đơn hàng chưa được thanh toán.** Nếu UI yêu cầu phản hồi ngay, dùng trạng thái từ kết quả ghi/bảng chính hoặc bổ sung chiến lược read-after-write hợp lệ. Với báo cáo/dashboard, eventual consistency thường là đánh đổi chấp nhận được nhưng cần được công bố.

### 17.1. Transaction không kéo theo MongoDB/Redis/Neo4j

Nếu service ghi đơn hàng vào DynamoDB rồi cập nhật Redis cache và phát message, một **TransactWriteItems** không bao gồm Redis/message broker. Khi lỗi xuất hiện giữa các hệ, cần **outbox, event-driven projection, saga hoặc reconciliation** theo yêu cầu nghiệp vụ. Không bọc nhiều SDK call vào một Java method rồi gọi đó là ACID transaction.

## 18. Giới hạn kích thước item và mô hình dữ liệu

DynamoDB có giới hạn kích thước **400 KB cho một item**. Vì vậy một item chứa toàn bộ bài học, mọi lượt tương tác hoặc một mảng growing list của khóa học có thể không phù hợp.

Thay vì:

~~~text
PK = COURSE#course-100
SK = META
enrollments = [hàng trăm nghìn userId...]
~~~

hãy nghĩ tới các item quan hệ theo access pattern:

~~~text
PK = COURSE#course-100
SK = ENROLLMENT#user-001

PK = COURSE#course-100
SK = ENROLLMENT#user-002
~~~

Query một course bằng PK và prefix SK **ENROLLMENT#** có thể phân trang. Nếu cần “mọi khóa học của một user”, lại cần GSI hoặc bảng/projection theo user. Điều này minh họa **một access pattern bổ sung có thể dẫn đến một đường key khác**, không phải một FilterExpression trên array đang lớn dần.

**Không dùng DynamoDB như công cụ full-text search tùy ý**. Dữ liệu blob lớn có thể đặt ở một object storage phù hợp, còn DynamoDB giữ metadata/đường dẫn/version; kiểm soát transaction, IAM và lifecycle giữa các hệ.

## 19. TTL và vòng đời: xóa không diễn ra đúng tại thời điểm hết hạn

DynamoDB hỗ trợ **TTL** bằng một thuộc tính thời gian hết hạn phù hợp, thông thường là **epoch seconds**. Sau thời điểm đó, dịch vụ xử lý xóa item theo cơ chế **bất đồng bộ**, không cam kết item biến mất đúng giây đã định.

Một item:

~~~text
PK = ORG#org-42#ORDER#order-100
SK = META
expiresAt = 1796000000
~~~

Nếu service coi TTL là ranh giới bảo mật hoặc deadline của session, **đường đọc phải kiểm tra expiresAt**, không chỉ tin GetItem không trả item. TTL không phải công cụ duy nhất để xóa dữ liệu nhạy cảm ngay hoặc chứng minh đã xóa mọi backup/replica theo chính sách.

Trong schema OrderLocator + OrderSummary:

- Nếu locator hết TTL trước summary, AP1 không tìm thấy đơn nhưng AP2 vẫn có item.
- Nếu summary hết TTL trước locator, API chi tiết vẫn thấy đơn nhưng danh sách tháng thiếu.
- Khi một summary bị xóa do TTL, entry GSI liên quan cũng sẽ biến mất theo quá trình cập nhật, có độ trễ.
- Nếu dùng TTL cho dữ liệu audit bắt buộc phải giữ, có thể vi phạm retention. Cần phân loại dữ liệu.

**TTL của DynamoDB không giống Redis EXPIRE key hoặc TTL từng cell của Cassandra**. Mỗi engine có đơn vị và thời điểm dọn khác nhau; application không nên dùng một abstraction chung làm mất semantics.

## 20. Throttling, retry và kết quả ghi không chắc chắn

Ngay cả khi PK/index được thiết kế tốt, ứng dụng Java có thể gặp:

| Trường hợp | Cách hiểu và xử lý |
| --- | --- |
| **ThrottlingException** hoặc giới hạn throughput liên quan | Retry có backoff/jitter và giới hạn; xem hot key/capacity |
| **ProvisionedThroughputExceededException** | Xem provisioned capacity, workload/index; không retry sát nhau vô hạn |
| **ConditionalCheckFailedException** | Điều kiện business/version không thỏa; thường là conflict, không phải sự cố mạng |
| **TransactionCanceledException** | Xem lý do hủy/điều kiện; không mặc định mọi lần đều retry được |
| **ResourceNotFoundException** | Sai table/index/Region hoặc chưa sẵn sàng; điều tra cấu hình |
| **ValidationException** | Sai key schema, expression, type, size hoặc request | Sửa input/code, không retry cùng request |
| **AccessDenied/IAM** | Quyền hoặc credential chưa đúng | Không che bằng cache miss |
| **Timeout sau một Put/Update** | Ghi có thể đã xảy ra | Đối soát theo business key/version trước retry |
| **GSI chưa có item** | Có thể do index lag hoặc không có item | Xem consistency, kiểm tra nguồn chính nếu yêu cầu |

AWS SDK v2 có cơ chế retry theo policy của SDK. Khi bọc thêm retry ở HTTP/gateway/service, cần kiểm soát **tổng số attempts**, deadline, jitter, exponential backoff và circuit breaker để tránh retry storm.

### 20.1. Ghi idempotent và không idempotent

| Thao tác | Rủi ro khi retry sau timeout |
| --- | --- |
| **GetItem/Query** | Thường an toàn để đọc lại, nhưng dữ liệu có thể đã thay đổi |
| **PutItem cùng key/value có condition create-only** | Lần hai có thể báo ConditionalCheckFailed, cần đối soát xem do attempt đầu |
| **UpdateItem SET field = giá trị cố định** | Có thể ghi đè writer mới hơn nếu thiếu condition/version |
| **UpdateItem ADD counter :one** | Có thể cộng hai lần nếu response đầu mất |
| **TransactWriteItems với clientRequestToken ổn định** | Hỗ trợ idempotency trong cửa sổ dịch vụ quy định; vẫn cần kiểm tra token/payload và business dedup lâu dài |
| **Tạo orderId mới mỗi attempt** | Có thể tạo hai order khác nhau cho một lệnh đặt hàng |

**Retry an toàn không chỉ là lặp cùng hàm Java.** Cần một operationId không đổi và mô hình dữ liệu đủ để phân biệt “chưa ghi”, “đã ghi” và “bị writer khác thay đổi”.

## 21. Thay đổi access pattern là một bài toán migration

Ví dụ giai đoạn đầu chỉ có AP1 bằng orderId. Sau sáu tháng, sản phẩm bổ sung dashboard AP3 theo status. Nhóm có thể cần GSI:

1. **Xác nhận query mới:** tenant+status+month, thứ tự, trang, freshness, giới hạn tải.
2. **Thiết kế key GSI:** chọn GSI1PK/GSI1SK và projection, dự đoán hot key/chi phí.
3. **Cập nhật writer:** mọi order mới có thuộc tính khóa GSI đúng; status transition phải sửa/remove index keys theo contract.
4. **Backfill item cũ:** item không có GSI1PK/GSI1SK sẽ không xuất hiện trong sparse index. Quét/batch migration có giới hạn hoặc pipeline có checkpoint.
5. **Chờ index sẵn sàng và theo dõi backfill:** không chuyển toàn bộ traffic khi index chưa ở trạng thái cho phép/query chưa chính xác.
6. **Dual-read/đối soát có hạn:** so sánh kết quả truy vấn cũ/mới cho một mẫu dữ liệu, chú ý GSI eventual consistency.
7. **Chuyển API sang Query GSI:** đo Count/ScannedCount, ConsumedCapacity, latency và lỗi.
8. **Dọn đường cũ:** chỉ khi bảo đảm không còn client phụ thuộc và có rollback plan.

**Thêm GSI không tự tạo giá trị khóa index cho item cũ** nếu trước đó item chưa có các thuộc tính GSI cần thiết. Migration cần phân biệt **thêm index trên thuộc tính đã tồn tại** với **đưa thuộc tính GSI mới vào từng item**.

### 21.1. Đổi PK/SK của base table

Muốn đổi từ bucket tháng sang bucket ngày không thể chỉ sửa Java KeyFactory rồi mong DynamoDB tự chuyển item. **Primary key schema của bảng không được thay đổi trực tiếp như một field thường**. Thông thường cần bảng/projection mới, backfill, dual-write/dual-read có kế hoạch và chuyển traffic.

Nếu chỉ thay cách đặt **giá trị** PK/SK trong cùng bảng, cũng phải xử lý item cũ, các index và các continuation token đang được client dùng. Đừng coi đổi prefix là một refactor nội bộ không ảnh hưởng dữ liệu.

## 22. Quan sát workload theo access pattern

| Metric | Câu hỏi thiết kế |
| --- | --- |
| **query_shape** | AP1, AP2, AP3 hay một đường quét ngoài dự kiến? |
| **ConsumedCapacity** | Mỗi request/page tiêu thụ bao nhiêu capacity? |
| **Count vs ScannedCount** | FilterExpression có đang loại bỏ gần hết dữ liệu đã đọc? |
| **LastEvaluatedKey rate** | API có phải duyệt nhiều page? |
| **Latency p50/p95/p99** | GSI/query shape/bucket nào chậm? |
| **ThrottledRequests** | Hot key, GSI write bottleneck hay thiếu capacity? |
| **Conditional failures** | Có xung đột version/idempotency bất thường? |
| **Transaction cancellations** | Giao dịch hai item có nhiều contention không? |
| **GSI lag/consistency symptoms** | Dashboard có đọc dữ liệu stale sau ghi không? |
| **Item bytes/index bytes** | Projection và payload có phình quá lớn? |
| **Tenant traffic distribution** | Có một tổ chức tạo phần lớn lưu lượng không? |
| **Scan usage** | Có đường API production vô tình gọi Scan không? |
| **Pagination token failures** | Token không khớp tenant/query hoặc bị chỉnh sửa? |

**Không gắn PK, email, orderId hoặc tenantId thô làm metric labels cardinality cao.** Có thể log có kiểm soát theo traceId và query shape, che dữ liệu định danh; đo mức chênh lệch theo tenant bằng cơ chế dashboard/cardinality phù hợp.

## 23. Kiểm thử đúng access path thay vì chỉ mock SDK

Mock DynamoDbClient có thể xác minh code gọi **query**, nhưng không chứng minh **KeyConditionExpression** tương thích key schema hoặc **GSI projection** có trường mà DTO cần. Cần unit test factory và integration test với DynamoDB Local hoặc môi trường AWS thử nghiệm phù hợp.

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Cùng tenant/orderId canonical | KeyFactory tạo cùng locator PK |
| Tenant A và B có cùng orderId | Locator PK khác, không đọc lẫn |
| Timestamp ở ranh giới tháng UTC | Bucket và SK dùng cùng UTC contract |
| Hai order cùng mili-giây | SK khác nhờ orderId |
| GetItem locator | Đọc đúng một item theo PK+SK |
| Query tháng | Chỉ các OrderSummary trong bucket, thứ tự mới trước |
| Query GSI status | Chỉ item có GSI key hợp lệ và projection đủ |
| Query với FilterExpression | Count khác ScannedCount theo dữ liệu test |
| Trang trả 0 item nhưng có LastEvaluatedKey | Consumer không dừng sớm |
| Data lớn hơn 1 MB hoặc Limit thấp | Có continuation và không đọc vô hạn |
| Reuse LastEvaluatedKey với tenant khác | API token validation từ chối |
| Create-only cùng locator key | Một attempt tạo thành công, attempt trùng bị condition chặn |
| Transaction hai item | Locator/summary cùng xuất hiện hoặc xử lý lỗi đúng |
| Version update cạnh tranh | Một writer thắng, writer stale nhận conflict |
| GSI eventual consistency | Không đòi strong read; có fallback/read base khi cần |
| Hot tenant/stress | Đo skew, throttling, fan-out và p99 |
| TTL hết hạn | Application có logic hết hạn, không giả định xóa chính xác đến giây |
| Migration GSI | Item cũ có key index sau backfill; không thiếu mảng dữ liệu |
| Item thiếu field/AttributeValue sai type | Bị từ chối hoặc repair có kiểm soát |

### 23.1. Unit test cho KeyFactory

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class OrderKeyFactoryTest {
    private final OrderKeyFactory keys = new OrderKeyFactory();

    @Test
    void tenantAndOrderIdentityAreSeparated() {
        String a = keys.locatorPk("org-A", "order-42");
        String b = keys.locatorPk("org-B", "order-42");
        assertNotEquals(a, b);
        assertEquals(a, keys.locatorPk("org-A", "order-42"));
    }

    @Test
    void utcMonthIsDeterministic() {
        Instant timestamp =
            Instant.parse("2026-11-29T23:45:00Z");
        String pk = keys.summaryPk("org-A", timestamp);
        assertTrue(pk.endsWith("#MONTH#202611"));
    }

    @Test
    void separatorCharactersCannotBreakTheKey() {
        String key = keys.locatorPk(
            "org:#A", "order#with:delimiters");
        assertFalse(key.contains("org:#A"));
        assertFalse(key.contains("order#with:delimiters"));
    }

    @Test
    void invalidStatusIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> keys.statusIndexPk(
                "org-A", "PENDING#OTHER",
                Instant.parse("2026-11-29T09:00:00Z")));
    }
}
~~~

Test này xác minh chuỗi key và UTC bucket; **không** chứng minh query/index/consistency vận hành đúng. Cần integration test với DynamoDB thực hoặc emulator có semantics phù hợp cho đường DB.

### 23.2. Integration test key condition và pagination

Một test:

1. Tạo table với PK/SK và GSI1 theo schema được quản lý cho môi trường test.
2. Tạo một tenant A, B; cùng orderId nhưng khác tenant.
3. Ghi ít nhất 120 OrderSummary của tenant A cùng tháng, có timestamp và ID khác nhau; thêm OrderLocator theo contract.
4. Query AP2 với Limit=20, xác minh key order và continuation trên nhiều trang.
5. Query AP3 trên GSI1; nếu test thực sự kiểm tra kết quả eventually consistent, dùng **bounded polling** thay vì giả định GSI cập nhật ngay.
6. Test một Query có FilterExpression làm **Count=0** nhưng **LastEvaluatedKey** còn; đảm bảo cursor tiếp tục.
7. Dùng condition PutItem cho hai request cạnh tranh cùng locator; xác minh uniqueness theo khóa.
8. Thử update version với expectedVersion cũ; nhận ConditionalCheckFailedException.
9. Gửi page token của tenant A vào request tenant B; API phải từ chối.
10. Dọn dữ liệu theo key test riêng, không Scan/Delete không giới hạn trong production.

**DynamoDB Local không mô phỏng đầy đủ mọi giới hạn dịch vụ quản lý** như capacity/throttling, replication, lag GSI và IAM. Dùng emulator để kiểm tra schema/API cơ bản, dùng AWS test account với quota/cleanup khi cần kiểm chứng hành vi dịch vụ thật. Không khẳng định benchmark trên Local phản ánh throughput production.

## 24. Những nhầm lẫn thường gặp

**“FilterExpression giúp Query ít tốn RCU hơn khi status hiếm.”** Sai. Filter được áp sau khi đọc các item; chi phí đọc không giảm chỉ vì nhiều item bị lọc.

**“Query có thể tìm trên bất cứ field nào của item.”** Sai. Query cần partition key của bảng/index và điều kiện sort key phù hợp; field khác có thể chỉ filter sau đọc.

**“Scan có FilterExpression là một index lookup.”** Sai. Scan duyệt item của bảng/index trước khi lọc.

**“GSI có thể strong consistent read khi cần.”** Sai. GSI hỗ trợ eventual consistency.

**“GSI bảo đảm customerId/orderId duy nhất.”** Sai. GSI không phải unique constraint.

**“LSI có thể thêm sau bất kỳ lúc nào.”** Sai. LSI được định nghĩa lúc tạo table và có ràng buộc item collection.

**“GSI sẽ chứa mọi thuộc tính của item.”** Sai nếu projection KEYS_ONLY/INCLUDE không có đủ thuộc tính.

**“Query Limit=50 bảo đảm response có 50 item sau FilterExpression.”** Sai. Limit áp trước filter và còn có giới hạn kích thước trang.

**“Response items rỗng nghĩa là đã hết dữ liệu.”** Sai khi **LastEvaluatedKey** còn.

**“Query 1 MB là giới hạn tổng dữ liệu có thể lấy.”** Sai. Đó là giới hạn một lượt/trang; có thể phân trang tiếp.

**“Một PK cho mỗi tenant tự động mở rộng vô hạn.”** Sai. Có nguy cơ hot key/large item collection.

**“Thêm tenantId vào PK nghĩa là người dùng HTTP không thể đọc tenant khác.”** Sai. Authorization ở application/IAM vẫn cần.

**“TransactWriteItems làm GSI nhất quán ngay và bao cả Redis.”** Sai. GSI cập nhật bất đồng bộ và transaction không mở rộng sang Redis.

**“TTL hết hạn có nghĩa item đã biến mất ngay.”** Sai. DynamoDB TTL dọn bất đồng bộ; ứng dụng cần kiểm tra deadline nếu bắt buộc.

**“PutItem có condition thất bại là lỗi mạng phải retry vô hạn.”** Sai. Conditional failure thường là business conflict.

**“Thêm index là tự sửa được dữ liệu item cũ không có thuộc tính khóa index.”** Sai. Cần backfill thuộc tính và kiểm chứng index state.

## 25. Bài tập tình huống

**Câu 1 — Access patterns.** API cần danh sách đơn theo tenant+tháng và sort thời gian mới nhất. Bảng chỉ có partition key orderId. Tại sao Query không giải quyết trực tiếp? Đề xuất key.

**Câu 2 — Thiếu đầu vào.** Bảng summary dùng PK tenant-month và SK createdAt-orderId; API GET chỉ có tenantId/orderId. Thiếu gì và chọn đường lookup nào?

**Câu 3 — Filter vs index.** Một tenant có 200.000 đơn/tháng, 500 đơn PENDING. Vì sao Query PK+Filter PENDING có thể tốn hơn Query GSI tenant-status-month?

**Câu 4 — Sort key.** API lưu timestamp lúc thì **2026-11-29T09:00:00Z**, lúc thì **2026-11-29T16:00:00+07:00** vào String SK. Kết quả sort có luôn đúng theo thời gian tuyệt đối không?

**Câu 5 — LastEvaluatedKey.** Query Limit=50 trả 0 item, nhưng LastEvaluatedKey không rỗng. Client nên làm gì?

**Câu 6 — Count/ScannedCount.** Response Count=2, ScannedCount=50. Giải thích ý nghĩa và hướng tối ưu nếu lặp lại thường xuyên.

**Câu 7 — GSI consistency.** Sau khi đổi PENDING → COMPLETED, Query GSI PENDING còn thấy đơn. Có chắc transaction cập nhật thất bại không?

**Câu 8 — GSI projection.** Index chỉ KEYS_ONLY nhưng UI cần totalCents và status. Có thể đọc trực tiếp hai field đó từ Query GSI không?

**Câu 9 — Uniqueness.** Hai request cùng đặt một orderId; code Query GSI thấy chưa có rồi đều PutItem. GSI đã bảo vệ uniqueness chưa?

**Câu 10 — Partition nóng.** Một tổ chức có lưu lượng đơn rất lớn, PK theo tháng của tổ chức trở thành điểm nóng. Những phương án bucket/shard nào phù hợp và đánh đổi?

**Câu 11 — Sparse index.** Một OrderSummary thiếu GSI1PK nhưng có status=PENDING. Nó có xuất hiện trong Query GSI1 PENDING không?

**Câu 12 — Tăng tải khi bổ sung GSI.** Hệ thêm GSI1 để tăng tốc read status, vì sao write cost và storage có thể tăng?

**Câu 13 — Item size.** Team muốn lưu 200.000 enrollment IDs trong một array property của một item course. Rủi ro nào và thiết kế khác?

**Câu 14 — Tenant security.** Một user của org-A truyền orgId của org-B; adapter vẫn tạo đúng PK org-B và query thành công. Lỗi nằm ở đâu?

**Câu 15 — TTL.** Item session hết hạn lúc 12:00 nhưng GetItem lúc 12:02 vẫn trả về. Có phải DynamoDB TTL hỏng? Service xử lý thế nào?

**Câu 16 — Retry.** UpdateItem ADD điểm +10 timeout. SDK/client thử lại, điểm tăng +20. Tại sao? Cần cơ chế nào?

**Câu 17 — Transaction.** Service tạo locator và summary bằng hai PutItem riêng; crash sau Put locator. Hệ xảy ra tình trạng gì và chọn công cụ nào?

**Câu 18 — GSI lag sau transaction.** TransactWriteItems tạo hai base items thành công, GSI không hiện summary ngay. Có mâu thuẫn với atomicity của transaction không?

**Câu 19 — Report.** Admin muốn tìm mọi order theo email trên tất cả tenant và lọc khoảng tiền. Có nên quét toàn bảng trên mỗi HTTP request không? Nên điều chỉnh kiến trúc thế nào?

**Câu 20 — Migration.** Table cũ không có thuộc tính GSI1PK; team thêm GSI rồi chuyển API sang đó ngay. Vì sao đơn cũ không xuất hiện?

### Gợi ý trả lời

1. Bảng theo orderId không gom item theo tenant/month. Thiết kế PK = tenant-month, SK = ORDER#UTC-timestamp#orderId và Query PK theo sort key giảm dần.
2. Thiếu month/createdAt để dựng khóa summary; dùng OrderLocator theo tenantId+orderId, hoặc thay API contract để cung cấp đầy đủ key.
3. Filter chỉ loại item sau đọc; GSI tổ chức dữ liệu theo status trong partition index nên có thể đọc ít item hơn, đổi lại chi phí GSI và lag.
4. Không. String sort theo biểu diễn ký tự, không tự chuẩn hóa timezone. Dùng UTC, độ chính xác và định dạng cố định.
5. Không kết luận hết; dùng LastEvaluatedKey làm ExclusiveStartKey trang sau, trong giới hạn ngân sách.
6. Có 2 item trả sau filter, 50 item được xét trước filter. Nếu workload chính, cần key/GSI theo access pattern.
7. Không chắc. GSI eventual-consistent; kiểm tra base table/locator theo consistency và đợi index cập nhật nếu dashboard.
8. Không, KEYS_ONLY không project totalCents/status trừ trường hợp các field đó là key được project bắt buộc. Cần INCLUDE/ALL hoặc GetItem bảng chính.
9. Không. GSI không unique. Dùng condition PutItem trên locator key hoặc transactional uniqueness theo business ID.
10. Chia bucket ngày/giờ hoặc sharding ổn định theo orderId; đọc phải fan-out/merge và token phức tạp hơn.
11. Không. Sparse GSI chỉ có entry khi các thuộc tính khóa index đủ điều kiện; cần writer/backfill bảo đảm đầy đủ.
12. GSI thêm item được lưu và cập nhật, phát sinh write capacity/storage và có thể hot partition.
13. Vượt giới hạn 400 KB và tạo item/ghi quá lớn. Mỗi enrollment thành item riêng theo course/user access pattern và query theo key.
14. Thiếu authorization trước adapter; key có tenantId không tự chặn request trái quyền.
15. Không nhất thiết. TTL dọn bất đồng bộ; đường đọc phải kiểm tra expiresAt theo UTC/epoch seconds nếu bắt buộc hết hạn.
16. ADD không idempotent, response timeout không chứng minh lệnh đầu chưa chạy. Dùng operationId/dedup hoặc conditional version/counter workflow phù hợp.
17. Có locator mồ côi/summary thiếu, API đọc chi tiết và danh sách lệch nhau. Dùng TransactWriteItems trong phạm vi cho phép hoặc projection có reconcile.
18. Không. Transaction base-table không tạo strong-consistent GSI read ngay; index phản ánh bất đồng bộ.
19. Không nên. Xác định báo cáo/search riêng theo nghiệp vụ, index/projection và quyền PII; dùng batch/export/search engine phù hợp.
20. Thêm GSI không tự tạo giá trị GSI1PK/GSI1SK cho các item không có. Cần backfill key attrs, chờ index sẵn sàng và đối soát.

## Ghi nhớ

**Trong DynamoDB, thiết kế bảng bắt đầu bằng câu hỏi API sẽ truy vấn bằng khóa nào.** Partition key/sort key quyết định GetItem và Query; **FilterExpression không giảm chi phí đọc theo field ngoài key**, còn Scan không thay thế một access path phù hợp. Dùng GSI/LSI khi đúng yêu cầu, hiểu projection, consistency, storage, write cost và giới hạn item collection. Với dữ liệu tăng trưởng, thiết kế bucket/shard tránh hot keys; với paging, xử lý **1 MB, Limit và LastEvaluatedKey** thay vì xem trang rỗng là kết thúc. Trong Java, tập trung KeyFactory, dùng AWS SDK v2, conditional writes và transaction đúng phạm vi, kiểm tra authorization tenant và idempotency. Một mô hình truy cập tốt được chứng minh bằng **Query/GetItem không quét ngoài dự kiến**, chi phí đo được và integration test trên dữ liệu/khối lượng gần thực tế.
