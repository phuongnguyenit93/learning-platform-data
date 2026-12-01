# Giảm cache payload: tối thiểu hóa dữ liệu lưu tạm trong toàn bộ vòng đời

## 1. Vì sao phải giảm cache payload?

Trong chương **Minimization lưu trữ**, **giảm cache payload** là quá trình **tránh lưu, giảm thành phần và rút ngắn thời gian tồn tại của dữ liệu nằm trong bộ nhớ đệm** khi dữ liệu đó không cần thiết cho mục đích cải thiện hiệu năng hoặc trải nghiệm. “Payload” ở đây là **giá trị dữ liệu được lưu trong cache**, có thể là toàn bộ HTTP response, JSON object, kết quả truy vấn, file, token, ảnh, chuỗi văn bản hay một phần nội dung đã xử lý.

Cache thường được xem là một biện pháp tối ưu hóa: giảm số lần truy vấn database, tăng tốc API, phân phối nội dung gần người sử dụng. Nhưng một cache có thể **nhân bản dữ liệu nhạy cảm** sang bộ nhớ ứng dụng, Redis, cache của gateway, CDN, trình duyệt, service worker, đĩa cục bộ, snapshot hoặc backup. Nếu thiết kế không kiểm soát, dữ liệu đã được giới hạn ở database lại xuất hiện ở những nơi có **quyền đọc, phạm vi người nhận hoặc thời hạn giữ khác**.

Ví dụ, API cần hiển thị trạng thái của một đơn hàng cho nhân viên hỗ trợ. Nếu cache lưu nguyên đối tượng OrderEntity gồm tên người nhận, điện thoại, địa chỉ, lịch sử mua và ghi chú tự do, trong khi UI chỉ cần **mã đơn và trạng thái hiện tại**, cache đã tạo bản sao chứa nhiều dữ liệu hơn mục đích truy cập. Trường hợp nguy hiểm hơn là cache key chỉ dùng mã đơn nên một người hoặc tenant khác có thể nhận payload được cache cho người có quyền cao hơn.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, giảm cache payload liên hệ trực tiếp tới **kiểm kê nơi dữ liệu tồn tại, phân loại mức nhạy cảm, mục đích xử lý, quyền truy cập, giới hạn trường/bản ghi, masking, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử**.

> **Nguyên tắc cốt lõi:** Dữ liệu không được đưa vào cache thì không thể bị lộ **từ chính cache đó**. Khi cache thật sự cần thiết, chỉ lưu **đúng dữ liệu, đúng phạm vi, đúng người có quyền, trong khoảng thời gian cần thiết và tại những điểm có thể quản trị được**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện cache payload và các nơi tạo bản sao ngoài database chính.
2. Phân biệt giảm dữ liệu cache với masking, mã hóa, TTL, eviction và xóa dữ liệu.
3. Thiết kế cache theo **purpose-to-field mapping**, phân loại nhãn và mô hình đe dọa.
4. Lựa chọn giữa **không cache**, **cache metadata**, **cache projection tối thiểu** và **cache dữ liệu chi tiết có kiểm soát**.
5. Bảo vệ cache key, chống lộ dữ liệu giữa user/tenant, xử lý dữ liệu đã bị thu hồi quyền hoặc sửa đổi.
6. Áp dụng HTTP Cache-Control, ứng dụng/Redis cache, invalidation và retention một cách có căn cứ.
7. Kiểm tra bằng test tự động, data map và bằng chứng vận hành thay vì chỉ dựa trên cấu hình TTL.

## 2. Cache khác gì nguồn dữ liệu chính, log và backup?

**Cache** thường là dữ liệu được lưu nhằm tăng tốc hoặc giảm chi phí truy xuất, về mặt kiến trúc thường **có thể tạo lại từ nguồn đáng tin hơn**. Tuy nhiên, không phải mọi hệ thống cache đều chỉ chứa dữ liệu tạm đơn giản. Có nơi dùng Redis cho session, token, queue hoặc dữ liệu trạng thái quan trọng; nếu Redis là nguồn duy nhất của thông tin nghiệp vụ, không thể áp nguyên tắc “xóa cache không ảnh hưởng gì” mà chưa phân tích kiến trúc.

| Loại lưu trữ | Vai trò điển hình | Điểm cần kiểm tra về minimization |
| --- | --- | --- |
| **Database nguồn** | Lưu dữ liệu nghiệp vụ và trạng thái được quản trị. | Những trường nào cần lưu, mục đích và retention ra sao? |
| **Application in-memory cache** | Giữ kết quả tính hoặc truy vấn trong tiến trình. | Payload có chứa dữ liệu cá nhân, sống tới khi nào, có phân tách theo quyền? |
| **Distributed cache (Redis...)** | Chia sẻ kết quả cache giữa nhiều instance. | Ai đọc Redis, có persistence/replica/backup và key nhạy cảm không? |
| **HTTP cache / reverse proxy / CDN** | Lưu response nhằm phân phối hoặc giảm tải. | Response nào có thể được shared cache dùng lại cho người khác? |
| **Browser cache / service worker** | Giữ tài nguyên hoặc nội dung phía người dùng. | Tài khoản dùng chung thiết bị, đăng xuất, offline và dữ liệu cũ được xử lý thế nào? |
| **Log/tracing** | Chẩn đoán hoặc kiểm toán hoạt động. | Có ghi payload cache hit/miss, cache key hoặc response body không? |
| **Backup/snapshot** | Phục hồi trạng thái theo kế hoạch. | Có vô tình chứa cache payload và giữ lâu hơn cache chính không? |
| **Export/test dataset** | Chia sẻ hoặc thử nghiệm chức năng. | Có tạo bản sao từ cache chứa trường không cần thiết không? |

**Cache không đồng nghĩa dữ liệu vô hại.** Một bản cache tồn tại chỉ 30 giây vẫn có thể gây sự cố nghiêm trọng nếu cho người không đúng quyền đọc. Ngược lại, một cache số lượng đơn tổng hợp theo tỉnh có thể có tác động thấp hơn nhiều, nhưng vẫn cần xem khả năng suy luận từ các nhóm nhỏ.

## 3. Những đường làm cache payload bị phơi lộ

Muốn giảm payload đúng chỗ, trước hết cần biết dữ liệu xuất hiện ở đâu:

1. **Người dùng hoặc service gọi API:** application load entity từ database.
2. **Tầng dịch vụ tạo cache entry:** cache toàn bộ entity hay projection?
3. **Gateway/CDN có cache response:** có lưu nhầm response dành riêng cho người dùng?
4. **Trình duyệt/service worker giữ bản phản hồi:** có khả năng đọc lại trên thiết bị dùng chung?
5. **Redis được snapshot, sao chép hoặc export:** bản sao có giữ dữ liệu lâu hơn TTL?
6. **Log ghi khóa, giá trị và lỗi cache:** debugging có tái lưu thông tin nhạy cảm?
7. **Ứng dụng khác truy cập chung namespace:** có thể đoán key hoặc đọc nhầm tenant?
8. **Dữ liệu nguồn được sửa hoặc xóa:** cache cũ có còn được phục vụ?

~~~mermaid
flowchart TD
    U["Người dùng / service"] --> G["Gateway / CDN"]
    G --> A["API và kiểm tra quyền"]
    A --> C[("Application cache")]
    C --> R[("Redis / distributed cache")]
    A --> D[("Database nguồn")]
    D --> A
    A --> H["HTTP response"]
    H --> B[("Browser / service worker")]
    R -. "Replica / persistence" .-> S[("Snapshot / backup")]
    A -. "Telemetry" .-> L[("Log / trace")]
    R -. "Vận hành" .-> O["Admin / monitoring tools"]
    D --> E["Cập nhật / retention / xóa"]
    E --> I["Invalidation + đối soát bản sao"]
    I --> C
    I --> R
    I --> G
    I --> B
~~~

Sơ đồ chỉ là kiến trúc minh họa; không phải hệ thống nào cũng dùng mọi lớp. **Data map thực tế** phải nêu lớp cache có thật, loại payload, owner, người được đọc, cách làm mới, thời hạn giữ, cơ chế xóa và giới hạn kỹ thuật. Trình duyệt hoặc CDN bên ngoài có thể **không hỗ trợ xóa chủ động mọi bản đã phân phối**.

## 4. Đánh giá có nên cache hay không

Không nên bắt đầu bằng câu hỏi “TTL đặt bao nhiêu?”, mà bằng câu hỏi **“cache giá trị này có thật sự cần không?”**.

### Quy trình quyết định

1. **Mục đích hiệu năng:** cache đang giải quyết truy vấn đắt, tải cao, độ trễ hay khả năng chịu lỗi nào?
2. **Tập trường cần thiết:** người nhận và chức năng cần những thuộc tính nào?
3. **Tác động nếu lộ:** dữ liệu có nhận diện cá nhân, secret, hồ sơ nhạy cảm hoặc khả năng liên kết không?
4. **Tần suất thay đổi:** kết quả có dễ lỗi thời, nhất là quyền truy cập và trạng thái đơn?
5. **Nơi lưu và người quản trị:** cache dùng riêng một phiên người dùng hay chia sẻ nhiều tenant?
6. **Chi phí không cache:** có thể truy vấn lại, tính toán trước dữ liệu tổng hợp hoặc dùng index/query tốt hơn không?
7. **Giới hạn vòng đời:** có thể xóa hoặc hết hiệu lực khi mục đích kết thúc và quyền bị thu hồi không?

| Chiến lược | Khi có thể phù hợp | Điều kiện trọng tâm |
| --- | --- | --- |
| **Không cache payload** | Secret, thông tin cực nhạy cảm, dữ liệu truy cập hiếm hoặc có quyền thay đổi nhanh. | Chấp nhận chi phí truy vấn; cải thiện hiệu năng bằng phương pháp không nhân bản dữ liệu nhạy cảm. |
| **Chỉ cache metadata không nhạy cảm** | Cache trạng thái tổng quát, mã lỗi, khả năng phục vụ, cấu hình công khai. | Metadata vẫn phải được đánh giá khả năng liên kết và quyền. |
| **Cache projection tối thiểu** | UI thường xuyên cần một vài trường, truy vấn nguồn đắt. | Trường/hàng đúng purpose; key tách phạm vi; TTL/invalidation đúng ngữ cảnh. |
| **Cache kết quả tổng hợp** | Dashboard cần tổng số hoặc tỷ lệ. | Không lưu bảng nguồn chi tiết; xét nhóm nhỏ, bộ lọc và cập nhật chỉ số. |
| **Cache dữ liệu chi tiết có bảo vệ** | Có nhu cầu hiệu năng đã chứng minh và không có phương án nhẹ hơn. | Phân loại, quyền, mã hóa khi thích hợp, khóa tách biệt, TTL ngắn và kiểm thử sự cố. |

**Không cache** là lựa chọn kỹ thuật hợp lệ. Một cơ sở dữ liệu được đánh index đúng, phép projection ở SQL hoặc dữ liệu tính sẵn không chứa định danh có thể đáp ứng nhu cầu mà không cần sao chép toàn bộ hồ sơ vào một cache chung.

## 5. Giảm cache payload bằng field projection

**Field projection** là chỉ lấy và lưu các thuộc tính thực sự dùng cho một trường hợp cụ thể.

### Ví dụ sai: cache toàn bộ OrderEntity

Giả sử OrderEntity có các trường:

~~~text
order_ref
buyer_name
buyer_email
recipient_name
recipient_phone
delivery_address
item_details
purchase_history
free_text_note
delivery_status
last_updated_at
~~~

UI tổng quan đơn chỉ cần **order_ref, delivery_status và last_updated_at**. Nếu cache cả OrderEntity, một lỗi ở cache hoặc việc mở quyền sai có thể làm lộ nhiều trường không liên quan tới UI.

### Ví dụ đúng hướng: DTO tối thiểu

~~~json
{
  "order_ref": "ORD-DEMO-0042",
  "delivery_status": "IN_TRANSIT",
  "last_updated_at": "2026-11-30T06:00:00Z"
}
~~~

**Cần phân biệt hai lớp:** cache DTO tối thiểu **không tự loại bỏ dữ liệu thừa khỏi database nguồn**, nhưng ngăn việc nhân bản nhiều trường vào cache. Để đạt minimization tại cache, service nên tạo DTO từ phép truy vấn chỉ lấy trường cần thiết, thay vì đọc nguyên entity rồi vô tình serialize toàn bộ đối tượng.

### SQL projection minh họa

~~~sql
-- Tên bảng/cột giả định. Thao tác thực tế vẫn phải kiểm tra
-- quyền truy cập theo đơn và tenant ở tầng tin cậy.
SELECT
    order_ref,
    delivery_status,
    last_updated_at
FROM orders
WHERE tenant_ref = :authorized_tenant_ref
  AND order_ref = :authorized_order_ref;
~~~

Kết quả chỉ gồm ba cột; điều kiện tenant và order phải được xác minh từ danh tính/quyền thực, **không tin tenant_ref do client tự khai**. Nếu cache cho từng quyền truy cập khác nhau, phải đánh giá khóa cache và việc xác thực lại ở mỗi lần dùng.

### Loại bỏ trường không đủ nếu vẫn cache quá nhiều hàng

Một cache chỉ chứa **status** nhưng lưu trạng thái của hàng triệu đơn và để người đọc đoán order_ref có thể vẫn làm lộ hoạt động nghiệp vụ. Cần giới hạn cả **row scope**, khả năng liệt kê và quyền truy vấn.

## 6. Cache-aside, read-through và write-through: điểm phát sinh dữ liệu thừa

Các mô hình cache khác nhau quyết định lúc dữ liệu được tạo bản sao:

| Mô hình | Luồng cơ bản | Rủi ro dữ liệu thừa |
| --- | --- | --- |
| **Cache-aside** | Ứng dụng đọc cache; nếu miss, đọc DB và tự ghi cache. | Dễ cache nguyên entity vì thuận tiện ở tầng service. |
| **Read-through** | Tầng cache tự load dữ liệu khi miss. | Loader có thể lấy quá nhiều trường hoặc không nhận đủ ngữ cảnh quyền. |
| **Write-through** | Ghi dữ liệu qua cache và nguồn theo thiết kế. | Dễ nhân bản bản ghi đầy đủ, tăng số điểm cần xóa/kiểm soát. |
| **Write-behind / write-back** | Ghi cache trước, nguồn cập nhật bất đồng bộ. | Không phải chỉ cache tối ưu; có thể giữ trạng thái chưa bền vững, cần thiết kế nhất quán và bảo vệ riêng. |

Không nên chọn chính sách xóa cache chỉ dựa vào tên mô hình. Nếu một tầng là **nguồn duy nhất của dữ liệu chưa flush**, xóa hoặc giảm payload có thể gây mất dữ liệu nghiệp vụ. Trước khi tối thiểu hóa, phải xác nhận **cache có thể tái tạo** hay đang kiêm trách nhiệm lưu trữ chính.

### Thứ tự thao tác an toàn

1. Xác định lớp tạo entry và nơi load dữ liệu.
2. Đặt mục đích cho từng cache namespace.
3. Tạo projection riêng, không cache entity dùng cho nhiều mục đích.
4. Kiểm tra quyền và phạm vi trước khi load hoặc phục vụ entry.
5. Xác định cách invalidation khi nguồn/nhãn/quyền thay đổi.
6. Ràng buộc TTL và giám sát, đối soát bản sao.

## 7. Cache key cũng có thể là dữ liệu nhạy cảm

Người phát triển thường chỉ quan tâm **cache value**, nhưng **cache key** có thể chứa email, số điện thoại, token, URL có query string, địa chỉ hoặc mã tham chiếu dễ liên kết.

### Ví dụ key không phù hợp

~~~text
customer:nguoimau@example.invalid:profile
phone:0000000000:delivery-status
auth-token:EXAMPLE-TOKEN-VALUE:result
GET:/orders?phone=0000000000&address=...
~~~

Ngay cả khi value đã được masking, người có quyền xem danh sách key, metrics, dump hoặc log cache có thể thấy thông tin nhạy cảm. **Không đưa access token hoặc mật khẩu vào key**, kể cả khi chỉ dùng để “phân biệt user”.

### Hướng thiết kế tốt hơn

- Dùng **opaque internal reference** được cấp cho use case, không dùng giá trị nhận diện trực tiếp khi không cần.
- Đặt **namespace** theo nhóm tài sản/mục đích và phiên bản schema.
- Với hệ đa tenant, bao gồm **phạm vi tenant** trong danh tính cache nếu dữ liệu không được dùng chung.
- Với kết quả phụ thuộc quyền, không dùng chung entry giữa những người có phạm vi truy cập khác nhau.
- Không ghi raw key vào log/metrics nếu key vẫn có thể liên kết với cá nhân; dùng loại cache, mã lỗi và số liệu tổng hợp.
- Tránh key được ghép từ chuỗi người dùng chưa kiểm tra, có thể gây collision hoặc tạo nhiều entry không kiểm soát.

**Băm key không tự động làm dữ liệu ẩn danh.** Email/điện thoại có không gian dự đoán được, nên một hàm băm thông thường có thể bị dò. Khi cần biểu diễn định danh dạng khó đảo ngược cho một use case có quyền, có thể đánh giá **HMAC có khóa quản lý an toàn**, nhưng cần xem khả năng liên kết, xoay khóa, tính nhất quán và nghĩa vụ xử lý. Giải pháp tốt nhất nhiều khi là **không dùng dữ liệu nhận diện làm key ngay từ đầu**.

## 8. Chống lộ giữa người dùng và tenant

Một lỗi cache nghiêm trọng là **cache entry được tạo cho actor có quyền cao nhưng sau đó được trả cho actor không có quyền**.

### Tình huống

Một endpoint trả chi tiết đơn:

~~~text
GET /orders/ORD-EXAMPLE-42
~~~

Tài khoản A được phép xem đơn thuộc tenant A, backend lưu response vào cache với key chỉ gồm **order_ref**. Tài khoản B ở tenant B gọi cùng URL và nhận cache hit. Nếu tầng ứng dụng **bỏ qua authorization khi cache hit**, B có thể thấy thông tin của A.

### Nguyên tắc phòng ngừa

1. **Xác thực và kiểm tra authorization trên mỗi yêu cầu** tại điểm phù hợp; không được giả định cache hit tự tạo quyền.
2. **Key phản ánh đúng phạm vi tái sử dụng** (tenant, purpose, loại dữ liệu, phiên bản) nếu entry không công khai chung.
3. **Không cache output đã cá nhân hóa ở shared cache** khi không thể chứng minh cách tách biệt người dùng và quyền.
4. **Không cho user tùy ý chọn key hoặc tenant** mà không xác thực.
5. **Khi quyền bị thu hồi**, phải bảo đảm entry cũ không cho phép bypass quyền; invalidation là biện pháp bổ sung, không thay authorization.
6. **Kiểm thử với hai user/tenant khác quyền**, bao gồm cùng order_ref giả và các trường hợp đổi vai trò, đổi quyền giữa các lần gọi.

### Permission snapshot có thể lỗi thời

Không nên cache boolean **isAuthorized=true** lâu hơn thời gian quyền có thể thay đổi, rồi dùng nó như nguồn quyết định vĩnh viễn. Chính sách có thể cần xác thực lại từ nguồn quyền hiện hành, dùng version/quyền được kiểm soát hoặc thời hạn rất ngắn; lựa chọn tùy hệ thống nhưng phải có phép kiểm thử khi thu hồi quyền.

## 9. HTTP caching: phân biệt no-store, private và no-cache

Cache không chỉ ở Redis. **Trình duyệt, proxy và CDN** có thể lưu response theo HTTP caching semantics. Với API trả thông tin nhạy cảm cá nhân, phải chủ động xác định response có được lưu hay không và bởi lớp nào.

| Chỉ thị HTTP | Ý nghĩa khái quát | Lưu ý về dữ liệu nhạy cảm |
| --- | --- | --- |
| **Cache-Control: no-store** | Chỉ thị các cache tuân thủ không lưu response/request theo quy tắc tương ứng. | Phù hợp để yêu cầu không lưu response nhạy cảm; không bảo đảm xóa các bản đã lưu trước đó hoặc ngăn chụp màn hình. |
| **Cache-Control: private** | Chỉ cho private cache lưu, không cho shared cache lưu response theo chỉ thị. | **Không có nghĩa không lưu**; browser cache vẫn có thể giữ dữ liệu. |
| **Cache-Control: no-cache** | Có thể lưu nhưng cần revalidate trước khi tái sử dụng. | **Không có nghĩa không lưu** payload. |
| **Cache-Control: max-age=N** | Đặt độ tươi trong N giây cho cache theo ngữ cảnh. | Chỉ dùng khi response phù hợp phạm vi và người nhận. |
| **Vary: ...** | Phân biệt biến thể response theo header được chỉ định. | Không thay thế authorization; không dựa một mình vào Vary để cách ly dữ liệu riêng tư. |

### Ví dụ response nhạy cảm không nên lưu

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"order_ref":"ORD-DEMO-0042","recipient_phone":"0000000000"}
~~~

### Ví dụ response công khai có thể cache

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300

{"product_category":"office","display_name":"San pham mau"}
~~~

**Đây là ví dụ định hướng**, không phải policy mặc định. Phải xem response thật có tính cá nhân hóa, cookie, header xác thực, nhãn đã phê duyệt và các điểm CDN/proxy. Cache response được tạo bởi request có Authorization chịu quy tắc HTTP riêng; không tự tin rằng một header hoặc cấu hình toàn cục sẽ an toàn cho mọi endpoint.

### Các nhầm lẫn phổ biến

- **no-cache không phải no-store**: revalidation vẫn có thể dùng dữ liệu được lưu.
- **private không phải không lưu**: trình duyệt người dùng vẫn có thể lưu.
- **max-age=0 không phải lệnh xóa dữ liệu**: chỉ làm response hết độ tươi theo cơ chế cache.
- **Xóa entry ở Redis không xóa browser cache**: nhiều lớp cache có vòng đời riêng.
- **Đăng xuất không tự xóa mọi cache**: nhất là service worker, tệp offline và cache do ứng dụng tự quản lý.

Khi thay policy từ cho cache sang no-store, cần đánh giá **entry cũ đã phát tán**. Header mới chỉ ảnh hưởng những response và cache hành xử theo chỉ thị tương ứng; không có khả năng thu hồi mọi bản copy trong quá khứ.

## 10. Browser và service worker: dữ liệu còn trên thiết bị

Một web app có thể dùng HTTP cache, Cache API của service worker, IndexedDB, local storage hoặc cơ chế offline riêng. Chúng **không hoàn toàn giống nhau**: Cache-Control của network response không tự kiểm soát mọi thao tác lưu thủ công trong IndexedDB hoặc storage của ứng dụng.

### Câu hỏi cần đưa vào inventory

- Ứng dụng có lưu JSON cá nhân hóa ở Cache API hoặc IndexedDB không?
- Có cache một trang chứa thông tin liên hệ và cho hiển thị khi offline không?
- Khi đổi tài khoản trên thiết bị chung, dữ liệu tài khoản trước có còn trong local cache không?
- Logout có xử lý dữ liệu tạm do app quản lý không và có giới hạn kỹ thuật gì?
- Khi người dùng xóa hồ sơ hoặc bị thu hồi quyền, ứng dụng còn hiển thị bản cũ offline không?
- Bản cache frontend có chứa mã bí mật hoặc token mà ứng dụng không cần giữ không?

### Thiết kế an toàn hơn

**Không đưa dữ liệu cá nhân nhạy cảm vào cache offline** nếu chức năng không thật sự cần. Với offline use case có căn cứ, lưu projection tối thiểu, tách dữ liệu theo tài khoản và hạn chế thời gian, bảo vệ bằng biện pháp nền tảng phù hợp, có cơ chế xóa tại chỗ khi logout/đổi tài khoản nếu khả thi.

Tuy nhiên, xóa ở ứng dụng **không bảo đảm tuyệt đối** loại mọi bản còn trong snapshot thiết bị hoặc dữ liệu do người dùng đã sao chép. Cần mô tả rõ phạm vi khả năng kiểm soát và không đưa cam kết xóa vượt năng lực kỹ thuật.

## 11. TTL, eviction và invalidation: ba cơ chế khác nhau

Trong cache, các khái niệm sau **không thể thay thế nhau**:

| Cơ chế | Mục đích chính | Không bảo đảm điều gì? |
| --- | --- | --- |
| **TTL (time to live)** | Đặt thời hạn hiệu lực/tồn tại logic của entry. | Không bảo đảm dữ liệu đã biến mất tức thì khỏi mọi bản sao, snapshot hoặc backup. |
| **Eviction** | Loại entry theo giới hạn dung lượng/chính sách bộ nhớ. | Không phải lịch retention đáng tin; entry nhạy cảm có thể bị giữ lâu hoặc bị loại sớm bất ngờ. |
| **Invalidation** | Đánh dấu/xóa entry khi dữ liệu nguồn, quyền hoặc logic thay đổi. | Không tự xóa mọi lớp cache ngoài phạm vi của cơ chế invalidation. |
| **Purge** | Chủ động làm sạch theo khóa, namespace hoặc quy trình. | Không chứng minh xóa vật lý khỏi replica/backup không được kiểm soát. |
| **Retention/deletion** | Chính sách xử lý dữ liệu khi hết mục đích/nghĩa vụ. | Không hoàn thành chỉ bằng cấu hình TTL của một cache. |

### Ví dụ invalidation cần thiết

Nhân viên cập nhật số điện thoại người nhận. Nếu cache giá trị cũ còn phục vụ, hệ thống có thể dùng dữ liệu sai hoặc gửi nhầm thông tin. Nếu quyền truy cập hồ sơ bị thu hồi, cache cũ không được cho phép người đã mất quyền tiếp tục đọc.

### TTL nên chọn thế nào?

Chọn TTL dựa trên **mục đích và độ tươi chấp nhận được**, mức nhạy cảm, tần suất thay đổi, khả năng invalidation và chi phí đọc lại. Không có một TTL “an toàn” mặc định cho mọi cache. Một cache 30 giây vẫn có thể rò rỉ dữ liệu ngay khi được truy cập sai; một cache 10 phút của số liệu công khai có thể hoàn toàn phù hợp.

### Cache expiration không đồng nghĩa secure deletion

Ở những hệ thống như Redis, entry hết TTL có thể bị xử lý theo cơ chế chủ động/lười và được thay đổi cấu trúc bộ nhớ tùy runtime. Bản persistence, replica, snapshot hoặc backup có thể đã lưu nội dung trước khi entry hết hạn. **TTL không phải bằng chứng dữ liệu đã bị xóa khỏi toàn bộ hạ tầng**.

Khi có yêu cầu xóa theo policy, cần phối hợp owner cache, backup, nền tảng lưu và quy trình khôi phục. Không tự hứa “xóa sạch khỏi mọi ổ đĩa” chỉ vì gửi lệnh xóa một key.

## 12. Redis và distributed cache: giảm payload trước khi cấu hình giữ dữ liệu

### 12.1. Những kiểm soát cần xem

1. **Namespace theo purpose:** cache trạng thái đơn, cấu hình công khai, phiên truy cập và dữ liệu tạm không nên trộn với nhau.
2. **Value projection:** tránh serialize nguyên entity hoặc response không cần.
3. **Key không chứa secret/thông tin nhận diện thô:** dùng tham chiếu nội bộ có kiểm soát.
4. **Phân quyền và kết nối an toàn:** hạn chế client, lệnh quản trị, network và quyền đọc theo nhu cầu.
5. **TTL/invalidation:** có lịch cho từng namespace; xử lý thay đổi dữ liệu và quyền.
6. **Persistence/replication:** xác định Redis có bật RDB/AOF, replica hay backup không.
7. **Quyền giám sát:** dashboard, dump, slowlog, tracing và công cụ vận hành có thể thấy key/value ở mức nào?
8. **Môi trường thử nghiệm:** không copy snapshot Redis sản xuất sang dev/staging không được bảo vệ.

### 12.2. Tại sao tăng RAM không giải quyết minimization?

Một cache lớn giữ nhiều object hơn có thể giúp hit rate, nhưng cũng tăng **khối lượng dữ liệu nằm ngoài database nguồn**. Cần cân đối hiệu năng với phạm vi ảnh hưởng khi cache bị truy cập trái quyền. Nếu hit rate chỉ tăng nhờ giữ nhiều dữ liệu cá nhân không cần thiết, hãy xem lại cách cache, projection và phân tầng dữ liệu trước khi mở rộng dung lượng.

### 12.3. Những hiểu nhầm cần tránh

- Mã hóa khi truyền không xóa dữ liệu thừa trong cache.
- Mã hóa khi lưu không biến người có quyền giải mã thành người được phép dùng dữ liệu cho mọi mục đích.
- Đặt maxmemory + LRU không phải chính sách xóa khi hết mục đích.
- Xóa key trong instance chính không chứng minh tất cả bản backup và bản xuất đã được xử lý.
- Redis là “cache” theo tên không có nghĩa mọi dữ liệu ở đó đều có thể xóa mà không ảnh hưởng giao dịch đang xử lý.

## 13. Ví dụ Spring Boot: chỉ cache dữ liệu tổng hợp cần thiết

Giả sử một hệ thống Spring Boot cần hiển thị **số lượt giao đúng hạn theo tỉnh/tháng**. Không cần cache danh sách từng khách hàng nếu UI chỉ dùng số đếm.

### 13.1. DTO theo mục đích

~~~java
public record DeliveryKpi(
    String provinceCode,
    String month,
    long totalDeliveries,
    long onTimeDeliveries
) {}
~~~

### 13.2. Service chỉ cache kết quả tổng hợp

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class DeliveryKpiService {

    private final DeliveryReportRepository repository;

    public DeliveryKpiService(DeliveryReportRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "deliveryKpi",
        key = "#tenantRef + ':' + #provinceCode + ':' + #month"
    )
    public DeliveryKpi summarize(
        String tenantRef,
        String provinceCode,
        String month
    ) {
        // Các tham số phải được kiểm tra và tenantRef phải xuất phát
        // từ context đáng tin; không tin tenant từ request tùy ý.
        return repository.summarizeForAuthorizedTenant(
            tenantRef, provinceCode, month
        );
    }
}
~~~

**Lưu ý quan trọng về ví dụ:** Repository và chính sách tenant được giả định; đây là code minh họa thiết kế chứ không phải một hệ thống hoàn chỉnh có thể chạy độc lập. Nếu người gọi **không được phép truy cập báo cáo của tenant**, quyền đó phải được kiểm tra **trước khi phương thức cache có thể trả hit**, ví dụ tại API/service authorization đặt ở đường gọi phù hợp. Key chứa tenant giúp tách namespace nhưng **không tự đảm bảo authorization**. Nếu quyền xem phụ thuộc cả vai trò hoặc nhóm nhỏ, phải đánh giá lại việc cache chung theo tenant.

### 13.3. Ví dụ TTL cho Redis cache

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class CacheConfigurationExample {

    @Bean
    public RedisCacheManager redisCacheManager(
        RedisConnectionFactory connectionFactory
    ) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .build();
    }
}
~~~

**TTL năm phút chỉ là con số minh họa** và không nên áp toàn cục cho mọi namespace nếu có loại dữ liệu cần thời gian khác. Trong thực tế cần kiểm tra serializer, quyền Redis, version Spring Data Redis, cơ chế invalidation và khả năng stale data. Ví dụ giả định dự án có cấu hình Spring Cache và Redis cần thiết. Nó **không bảo đảm không lộ dữ liệu giữa tenant**, không xóa backup và không tự đáp ứng retention.

### 13.4. Với response nhạy cảm, có thể chủ động không cho HTTP cache

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderContactControllerExample {

    private final AuthorizedOrderContactService contactService;

    public OrderContactControllerExample(
        AuthorizedOrderContactService contactService
    ) {
        this.contactService = contactService;
    }

    @GetMapping("/api/orders/{orderRef}/contact")
    public ResponseEntity<OrderContactDto> contact(
        @PathVariable String orderRef
    ) {
        // contactService phải tự kiểm tra danh tính, quyền,
        // tenant, mục đích và phạm vi dữ liệu theo chính sách.
        OrderContactDto data = contactService.getForCurrentActor(orderRef);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(data);
    }
}
~~~

Các kiểu **AuthorizedOrderContactService** và **OrderContactDto** là thành phần giả định, không có trong ví dụ đầy đủ. Mục đích là minh họa việc **không đưa response chứa thông tin liên hệ vào HTTP cache theo chỉ thị**. Header này **không xóa** mọi bản mà ứng dụng, proxy hoặc client đã lưu trái phép hoặc từ trước, và không thay thế phân quyền.

## 14. Cập nhật, thu hồi quyền và xóa: phối hợp với cache

### 14.1. Khi dữ liệu nguồn đổi

Ví dụ số điện thoại hoặc địa chỉ giao được sửa. Nếu cache chứa những trường đó, phải xác định cơ chế **invalidate theo event/cập nhật, version key, TTL hoặc phối hợp**. Không nên dựa hoàn toàn vào TTL dài cho dữ liệu cần chính xác tức thời.

### 14.2. Khi quyền truy cập bị thu hồi

Việc có cache hit **không phải lý do bỏ qua authorization**. Nếu hệ thống cache kết quả theo người dùng, phải xem cách vô hiệu hóa hoặc từ chối sau khi quyền đổi. Không để một quyết định ALLOWED trước đây trở thành quyền truy cập vĩnh viễn.

### 14.3. Khi dữ liệu hết retention hoặc có yêu cầu xử lý

Một quy trình có thể bao gồm:

1. Xác định **asset_ref, purpose, subject/tenant scope** và những nơi dữ liệu có mặt.
2. Xử lý dữ liệu nguồn theo lịch và điều kiện được duyệt.
3. Invalidate/purge cache thuộc phạm vi do tổ chức kiểm soát, gồm namespace và key liên quan.
4. Điều chỉnh hoặc xóa các bản dẫn xuất, search index, export và dữ liệu offline nếu thuộc phạm vi/cơ chế kiểm soát.
5. Áp lịch quản lý backup/snapshot và quy tắc xử lý khi khôi phục.
6. Ghi **bằng chứng tối thiểu** về tác vụ, trạng thái, lỗi và ngoại lệ hợp lệ.
7. Rà soát các đường cache mới để tránh dữ liệu bị tạo lại từ một nguồn còn tồn tại trái chính sách.

**Không tự xóa toàn bộ hệ thống backup** để xử lý một entry hết hạn nếu điều đó trái kiến trúc phục hồi hoặc nghĩa vụ khác; cần phương án được phê duyệt để hạn chế sử dụng dữ liệu đã hết mục đích và xử lý sau khi restore.

### 14.4. Xóa theo subject khó khi key không truy vết được

Nếu cache key là một hash không quản lý ánh xạ, tổ chức có thể **không tìm được các entry liên quan tới một cá nhân cần xử lý**. Cần cân bằng minimization của key với khả năng thực hiện xóa có mục tiêu: có thể dùng **namespace, index tham chiếu hạn chế quyền hoặc cơ chế version/purge theo nhóm** nếu thật sự cần. Tránh xây một reverse index chứa toàn bộ dữ liệu cá nhân thô chỉ để xóa cache.

## 15. Cache payload liên quan tới label như thế nào?

Một tài sản đã được gắn nhãn **Confidential** ở database không tự làm các bản sao trong cache được phân loại hoặc bảo vệ tương đương. Khi tạo cache value, cần đánh giá **nội dung thật được lưu và đối tượng có thể đọc**.

| Loại payload cache | Nhận định minh họa | Control cần cân nhắc |
| --- | --- | --- |
| Danh mục sản phẩm đã phê duyệt công khai. | Có thể phù hợp cache rộng với thời hạn hợp lý. | Đảm bảo đúng phiên bản và không nhầm dữ liệu chưa công bố. |
| Số lượt giao đúng hạn theo tỉnh/tháng. | Có thể ít nhạy cảm hơn hồ sơ cá nhân nhưng cần xét nhóm nhỏ. | Cache số tổng hợp, giới hạn filter và đánh giá khả năng suy luận. |
| Trạng thái của một đơn cụ thể. | Có thể liên kết hoạt động nghiệp vụ. | Phân quyền theo đơn/tenant, key tách phạm vi, TTL/invalidation. |
| Tên, điện thoại, địa chỉ và ghi chú của khách. | Có thể gây ảnh hưởng riêng tư khi lộ. | Ưu tiên không cache nếu không cần; nếu cần, projection, quyền và giữ ngắn. |
| Token, khóa bí mật hoặc session credential. | Thường có hậu quả lớn nếu bị lộ. | Tránh cache ngoài cơ chế quản lý credential được thiết kế riêng; không ghi vào key/log. |
| Lịch sử truy cập/audit chi tiết. | Có thể tiết lộ hành vi người dùng và quản trị. | Hạn chế sao chép, phân quyền, retention và kiểm tra aggregate impact. |

Không phải mọi dữ liệu có nhãn cao đều phải bị cấm cache trong mọi kiến trúc, cũng không phải dữ liệu ít trường thì tự nhiên ít nhạy cảm. Phải xét **mục đích hiệu năng, tác động khi tiết lộ, quy mô, quyền và các bản sao**.

## 16. Data minimization theo mục đích ở cache

Giả sử một hệ thống bán hàng có bốn use case:

- **UC1:** trang danh mục công khai trả tên, mô tả, giá đã công bố.
- **UC2:** trang trạng thái đơn cho người được phân quyền.
- **UC3:** bộ phận hỗ trợ xem thông tin giao nhận khi xử lý yêu cầu cụ thể.
- **UC4:** dashboard tổng số đơn theo tỉnh/tháng.

### Ma trận quyết định cache

| Use case | Payload cần | Chiến lược cache khởi đầu | Điều kiện |
| --- | --- | --- | --- |
| **UC1 – Danh mục công khai** | Các trường đã công bố. | Có thể cache HTTP/CDN với TTL phù hợp. | Không đưa giá nội bộ hoặc dữ liệu cá nhân vào response công khai. |
| **UC2 – Trạng thái đơn** | order_ref, status, updated_at. | Cache projection ngắn nếu có nhu cầu thật. | Authorization mỗi request, key có phạm vi tenant, invalidation cập nhật. |
| **UC3 – Liên hệ giao nhận** | Trường cần cho case được phân công. | Ưu tiên không cache/shared-cache; nếu cần thì cách ly và kiểm soát chặt. | Không dùng shared HTTP cache; không lưu secret hoặc ghi chú thừa. |
| **UC4 – KPI tỉnh/tháng** | Mã tỉnh, tháng, các số đếm. | Cache kết quả tổng hợp. | Kiểm soát nhóm nhỏ, quyền báo cáo, độ tươi và nguồn tính. |

### Vì sao không dùng chung một cache DTO?

Nếu mọi endpoint đều cache **CustomerFullProfile**, UC2 và UC4 vô tình nhân bản email, địa chỉ và lịch sử mua chỉ vì UC3 có thể cần đọc một số thông tin. Nên thiết kế **DTO và cache namespace theo purpose**, không tái sử dụng toàn bộ object vì thuận tiện.

### Cân bằng kết quả nghiệp vụ và minimization

Với dashboard có yêu cầu phản ánh số liệu gần thời gian thực, TTL quá dài có thể khiến quyết định dựa vào dữ liệu sai. Với trạng thái đơn, invalidation theo sự kiện có thể quan trọng hơn TTL. **Giảm cache payload phải đi cùng tính toàn vẹn và độ tươi của thông tin**, không chỉ giảm số byte.

## 17. Log, tracing, observability: không biến việc sửa lỗi cache thành bản sao khác

Cache miss/hit, serialization error, timeout và invalidation cần được theo dõi. Tuy nhiên, hệ thống không cần ghi nguyên payload để biết cache hoạt động tốt hay không.

### Ghi gì là đủ?

~~~json
{
  "event_type": "CACHE_LOOKUP",
  "cache_namespace": "deliveryKpi",
  "result": "MISS",
  "duration_ms": 8,
  "schema_version": 2,
  "request_ref": "request-demo-901"
}
~~~

Không ghi **customer_email, token, nguyên cache key có PII, value JSON hoặc body request** trong log thông thường. Nếu cần điều tra một lỗi hiếm, nên có quy trình tăng mức chẩn đoán **có quyền, thời hạn và kiểm soát phạm vi**, không để bật debug toàn payload vĩnh viễn.

### Các nguồn dữ liệu phát sinh ngoài ý muốn

- Stack trace của serializer có thể chứa nội dung value nếu exception message nhúng data.
- Metrics có nhãn **cache_key** hoặc **user_id** có thể tạo danh sách định danh ngoài mục đích.
- Tracing tự động có thể ghi query string, header xác thực hoặc request/response body.
- Lệnh debug hoặc màn hình quản trị Redis có thể hiển thị key/value cho người không cần đọc.
- Dead-letter queue hoặc bản dump tiến trình có thể lưu dữ liệu đang nằm trong cache.

**Giới hạn truy cập vào công cụ vận hành** cần được xem là một phần của policy cache. Một dashboard giám sát hit rate không cần quyền đọc toàn bộ customer profile.

## 18. Test và staging: cache giả nhưng điều kiện phải thật

Không nên lấy Redis snapshot chứa dữ liệu khách hàng sản xuất rồi dùng làm fixture trong dev/staging. Bản sao có thể chứa cả những trường đang được cố loại bỏ khỏi cache mới, cộng với lịch sử quyền và token hết hiệu lực hoặc còn hiệu lực.

### Dữ liệu kiểm thử phù hợp

- Tạo **đơn, khách, tenant và địa chỉ giả**, không dùng thông tin thật.
- Tạo hai tenant có mã đơn **giống nhau** để kiểm tra tách key và authorization.
- Thử user từng có quyền rồi bị thu hồi khi entry vẫn tồn tại.
- Thử đổi địa chỉ/trạng thái và kiểm tra cache invalidation.
- Thử response chứa chuỗi đánh dấu giả; tìm chuỗi đó trong log, metrics và snapshot kiểm thử.
- Thử API nhạy cảm với gateway/browser-cache giả, kiểm tra Cache-Control.
- Thử Redis TTL và quy trình restore bằng dữ liệu giả, không tuyên bố TTL là xóa vật lý.
- Thử payload lớn hoặc trường mới để phát hiện serialize nguyên entity.

### Ma trận kiểm thử kỹ thuật

| Nhóm | Tình huống thử | Kết quả mong đợi |
| --- | --- | --- |
| **Field minimization** | Load OrderEntity giả có 11 trường; gọi API chỉ cần 3 trường. | Cache value chỉ có 3 trường được phép, không serialize nguyên entity. |
| **Row scope** | User chỉ được xem một đơn được phân công. | Cache không cho truy vấn hoặc liệt kê đơn khác. |
| **Cross-tenant** | Tenant A và B có cùng order_ref. | Không phục vụ data A cho B dù cache hit. |
| **Revocation** | Thu hồi quyền user sau khi có entry. | User bị từ chối ở request tiếp theo theo chính sách. |
| **Data update** | Đổi delivery_status, entry trước đó còn TTL. | Trạng thái hiển thị theo độ tươi yêu cầu/invalidation. |
| **Sensitive HTTP response** | Gọi endpoint thông tin liên hệ. | Có chỉ thị không lưu phù hợp và không đưa vào shared cache của hệ thống kiểm thử. |
| **Cache key** | Đầu vào email/phone giả được đưa vào flow. | Không có raw email/phone/token trong key, log hoặc tên metric. |
| **Cache miss logging** | Kích hoạt serializer error bằng fixture. | Log chỉ chứa metadata chẩn đoán cần thiết, không dump payload. |
| **TTL** | Đợi entry giả hết hạn theo cấu hình thử. | Không phục vụ entry hết hiệu lực, đồng thời hiểu đây chưa là bằng chứng xóa từ backup. |
| **Deletion** | Xử lý subject/order đã hết mục đích. | Entry thuộc phạm vi kiểm soát được invalidate/purge, ghi trạng thái và ngoại lệ. |
| **Restore** | Khôi phục snapshot có entry giả đã hết hạn hoặc bị thu hồi. | Có đối soát, không phục vụ quyền/dữ liệu cũ trái policy. |
| **Schema change** | Thêm trường recipient_phone vào entity. | Contract test ngăn cache projection tự xuất hiện trường đó. |
| **Logout/offline** | Đổi tài khoản trên thiết bị thử có service worker. | Không lộ dữ liệu tài khoản trước qua luồng cache của ứng dụng. |
| **Bypass UI** | Gọi API trực tiếp để lấy payload. | Authorization áp độc lập với UI và cache. |

### Acceptance criteria dạng Gherkin

~~~gherkin
Feature: Storage minimization for cached payloads

  Scenario: Cache only the fields required for order status
    Given an order contains contact data and delivery history
    And an authenticated user is authorized to see its status
    When the service caches the order status projection
    Then the cached value contains only order reference, status and update time
    And the cached value contains no contact details or purchase history

  Scenario: A cache hit never bypasses authorization
    Given tenant A has a cached order status entry
    And tenant B uses a different authorized identity
    When tenant B requests an order using a colliding reference
    Then the service does not return tenant A data
    And authorization is enforced independently of cache hit or miss

  Scenario: Revocation blocks stale cached access
    Given a user previously had access to an order
    And a cache entry still exists
    When the user's access is revoked
    Then later requests are denied according to current policy
    And any applicable cache invalidation is initiated

  Scenario: Personal contact response is not HTTP cached
    Given a user is authorized to view the contact for an assigned order
    When the API returns the contact response
    Then it includes a Cache-Control no-store directive
    And the application's shared response cache does not store that payload
~~~

Những kịch bản này là **yêu cầu cần kiểm thử**, không phải kết quả đã chạy. Phải kiểm tra cache thực tế, quyền, nội dung serialized value và các lớp trung gian, không chỉ phản hồi của service.

## 19. Đo hiệu quả: tối ưu hit rate không phải mục tiêu duy nhất

Nếu chỉ đo **cache hit ratio**, đội phát triển có thể cố giữ càng nhiều dữ liệu càng tốt. Một thiết kế minimization cần đánh giá hiệu năng **cùng với phạm vi phơi lộ và khả năng kiểm soát vòng đời**.

| Chỉ số | Mục đích theo dõi | Cần tránh |
| --- | --- | --- |
| **Cache payload bytes / entry** | Phát hiện object đang lớn dần do có trường mới. | Xem giảm byte là đủ dù vẫn chứa secret hoặc dữ liệu rất nhạy cảm. |
| **Sensitive-field incidence** | Tỷ lệ entry chứa các trường thuộc nhóm không được phép cache. | Thu thập chính giá trị nhạy cảm vào metric để đo. |
| **Namespace purpose coverage** | Bao nhiêu namespace có owner, mục đích, nhãn, TTL và invalidation? | Chỉ quản lý Redis mà quên browser/CDN/app cache. |
| **Cache hit/miss và latency** | Kiểm tra minimization có ảnh hưởng trải nghiệm trong giới hạn chấp nhận không. | Tăng payload chỉ để tối đa hit rate. |
| **Stale response incidence** | Phát hiện trạng thái/ quyền cũ được dùng sai. | Coi TTL nhỏ là không thể có dữ liệu stale. |
| **Cross-tenant authorization failures** | Phát hiện lỗ hổng cách ly và kiểm tra quyền. | Dùng số sự cố ít làm bằng chứng hệ thống an toàn tuyệt đối. |
| **Invalidation completion** | Theo dõi xử lý cập nhật, thu hồi quyền và xóa. | Coi đã xóa key là xong toàn bộ bản sao. |
| **Unexpected persistence copies** | Biết namespace có mặt trong snapshot/backup/test hay không. | Bỏ qua cấu hình persistence của distributed cache. |
| **Audit leakage findings** | Phát hiện cache value/key lọt vào log/trace/ticket. | Ghi lại nguyên dữ liệu để “chứng minh” đã rò rỉ. |

**KPI tốt cần gắn với hành động:** nếu payload tăng sau một thay đổi schema, đội phụ trách cache phải được báo để xem vì sao. Nếu cache cho một nhóm không còn mục đích, nên dừng ghi entry mới, xóa bản thuộc phạm vi và cập nhật inventory.

## 20. Những sai lầm phổ biến khi giảm cache payload

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Cache nguyên entity cho tiện. | Nhân bản nhiều trường không phục vụ use case. | DTO/projection riêng theo mục đích. |
| Nghĩ Redis chỉ là bộ nhớ tạm nên không nhạy cảm. | Có thể có replica, RDB/AOF, dump, backup và quyền quản trị. | Inventory toàn bộ lớp lưu, quyền và persistence. |
| Dùng email/token làm cache key. | Key xuất hiện trong log, metrics, dump và có thể đoán. | Tham chiếu nội bộ có kiểm soát; không dùng secret. |
| Chỉ thêm tenant vào key rồi bỏ authorization. | Phân tách tên key không phải kiểm tra quyền. | Authorization ở tầng tin cậy trên mọi request. |
| Dùng no-cache khi muốn không lưu. | no-cache cho phép lưu để revalidate. | Chọn no-store khi mục tiêu là yêu cầu không lưu. |
| Dùng private rồi coi browser không lưu. | Private cache có thể vẫn lưu. | Đánh giá thiết bị và dữ liệu; no-store nếu cần. |
| TTL 60 giây được hiểu là xóa sạch. | Dữ liệu có thể còn trong bản sao hoặc backup. | TTL + invalidation + retention + backup/restore policy. |
| LRU được coi là lịch lưu giữ. | Eviction không bảo đảm xóa khi hết mục đích. | Đặt lịch và cơ chế xóa phù hợp. |
| Cache kết quả authorization lâu. | Người bị thu hồi quyền vẫn có thể nhận data. | Kiểm tra quyền hiện tại và invalidation/version. |
| File gốc xóa nhưng cache vẫn còn. | Bản sao có thể tiếp tục phục vụ dữ liệu hết mục đích. | Kết nối workflow xóa với các lớp cache và kiểm chứng. |
| Dùng log raw key/value để debug. | Log trở thành kho dữ liệu nhạy cảm thứ cấp. | Metadata tối thiểu, quyền và giới hạn thời gian debug. |
| Chỉ tối ưu backend Redis. | CDN, browser, service worker, gateway vẫn lưu response. | Data map xuyên suốt đường dữ liệu. |
| Copy Redis snapshot sản xuất sang staging. | Chuyển dữ liệu thật tới nơi ít bảo vệ. | Tạo fixture nhân tạo và kiểm thử chính sách. |
| Mã hóa là đủ để cache mọi thứ. | Dữ liệu thừa vẫn tồn tại và người có khóa có thể đọc. | Giảm payload trước, bảo vệ sau, kiểm tra mục đích. |
| Hạ nhãn vì cache chỉ giữ vài trường. | Một trường có thể rất nhạy cảm hoặc có thể liên kết lại. | Đánh giá impact của chính payload và đối tượng có thể đọc. |
| Cắt dữ liệu làm sai báo cáo. | Minimization không bảo vệ tính toàn vẹn của kết quả. | Xác định đúng dữ liệu tối thiểu để tính chỉ số. |

## 21. Bài tập thực hành: giảm payload của hệ thống đặt lịch

**Bối cảnh.** Một hệ thống đặt lịch dịch vụ có bảng Appointment gồm:

- appointment_ref, tenant_ref, service_type, location_code, appointment_time, status;
- customer_name, contact_email, contact_phone, home_address, free_text_note;
- created_at, updated_at và thông tin tác vụ hỗ trợ.

Hiện tại:

1. Redis cache toàn bộ Appointment theo key **appointment_ref**, TTL 24 giờ.
2. API **/appointments/{ref}/status** trả JSON có cả customer_name, contact_email và free_text_note mặc dù UI chỉ hiển thị thời gian và trạng thái.
3. Gateway cho phép lưu response HTTP theo cấu hình mặc định, không phân biệt dữ liệu cá nhân.
4. Nhóm debug ghi nguyên key và JSON value mỗi khi cache miss.
5. Khi lịch bị hủy, nguồn được cập nhật nhưng cache không bị invalidate.
6. Snapshot Redis sản xuất được sao chép sang staging mỗi tuần.

### Yêu cầu

1. Xác định **ít nhất tám điểm có thể gây lưu thừa hoặc phơi lộ dữ liệu**, kể cả cache key và các bản sao.
2. Xây **purpose-to-field mapping** cho màn hình trạng thái, thông báo nhắc lịch và tác vụ hỗ trợ; trường nào thật sự cần ở từng nơi?
3. Đề xuất **DTO cache trạng thái tối thiểu** và quyết định có cache số liên hệ hay không.
4. Thiết kế cache key có phạm vi tenant/actor hoặc một phương án không cache phù hợp; giải thích vì sao **key không tự tạo authorization**.
5. Đề xuất TTL/invalidation khi cập nhật giờ, hủy lịch, thu hồi quyền hoặc xóa dữ liệu, và chỉ ra hạn chế của TTL.
6. Chọn HTTP Cache-Control phù hợp cho endpoint nhạy cảm; giải thích khác biệt giữa **no-store**, **private** và **no-cache**.
7. Viết data map có API, Redis, gateway/CDN, browser, log, snapshot, staging và backup; đánh dấu lớp nào tổ chức kiểm soát được.
8. Thiết kế ít nhất **tám phép kiểm thử** về field projection, hai tenant có cùng reference, đổi quyền, cache stale, raw payload trong log, response headers, snapshot restore và retention.
9. Đề xuất metrics kết hợp **hit rate, payload bytes, dữ liệu nhạy cảm bị cache, invalidation và scan của log** mà không thu thêm dữ liệu cá nhân thật.
10. So sánh hai kiến trúc: **(A) cache cả hồ sơ 24 giờ** và **(B) cache trạng thái tối thiểu trong thời hạn ngắn có invalidation**, nêu đánh đổi hiệu năng, tính toàn vẹn và phạm vi lộ lọt.

### Hướng giải tham khảo

**Các vấn đề nổi bật:** cache nguyên entity, key chỉ gồm appointment_ref có thể trùng phạm vi, endpoint trả trường thừa, HTTP cache không được đánh giá, log dump payload, TTL quá dài cho trạng thái thay đổi, thiếu invalidation, dữ liệu sản xuất lan sang staging và bản snapshot tiếp tục tồn tại.

Một DTO trạng thái có thể chỉ cần **appointment_ref, appointment_time, status, updated_at**, cộng thông tin dịch vụ/địa điểm nếu giao diện thật sự hiển thị. Trường liên hệ dùng cho mục đích nhắc lịch không tự thuộc response status và không cần nhân bản trong cùng cache. Nếu service muốn gửi lời nhắc, nên tạo một luồng riêng có quyền, phạm vi và retention tương ứng; việc có thể cache hay không phải được thẩm định theo use case.

Nên **authorization trên mọi request**, dùng key cách ly phạm vi dữ liệu nếu cache được chia sẻ, và đặt invalidation khi trạng thái thay đổi. API có payload nhạy cảm nên tránh shared HTTP cache bằng cấu hình thích hợp; khi yêu cầu không lưu, dùng **no-store** theo ngữ cảnh. Log chỉ chứa namespace, kết quả hit/miss, duration và mã tương quan. Test dùng hai tenant giả, tài khoản giả và các chuỗi đánh dấu không phải dữ liệu khách thật. Snapshot staging phải được thay bằng fixture hoặc cơ chế tạo dữ liệu test có kiểm soát.

### Bảng so sánh minh họa

| Yếu tố | A: Cache toàn hồ sơ | B: Cache projection theo purpose |
| --- | --- | --- |
| **Khối lượng dữ liệu nhạy cảm trong cache** | Nhiều trường không phục vụ trang status. | Chỉ trường cần hiển thị/truy vấn. |
| **Tác động khi Redis bị lộ** | Có thể lộ liên hệ, địa chỉ, ghi chú và lịch sử. | Thường giảm phần thông tin có thể lộ; vẫn phải xét khả năng liên kết. |
| **Nguy cơ stale** | TTL dài, thiếu invalidation. | Có cơ chế cập nhật và kiểm tra độ tươi theo mục đích. |
| **Hiệu năng** | Có thể tái sử dụng ở nhiều màn hình nhưng dễ mở rộng dữ liệu thừa. | Cần quản lý nhiều projection/cache namespace, nhưng rõ trách nhiệm. |
| **Xóa và quản trị** | Nhiều trường và bản sao cần xử lý. | Dễ giới hạn phạm vi, song vẫn cần backup/restore policy. |

**Không nên tuyên bố B an toàn tuyệt đối.** Nếu key sai, quyền bị bỏ qua, log lộ dữ liệu hoặc báo cáo từ projection cho phép suy luận thông tin cá nhân, hệ thống vẫn có rủi ro. Thiết kế B có lợi khi **phạm vi dữ liệu tối thiểu được kiểm tra thật và control hoạt động ở mọi lớp**.

## 22. Checklist áp dụng giảm cache payload

1. **Có biết cache ở đâu không?** In-memory, Redis, gateway, CDN, browser, service worker, snapshot và staging đã được kiểm kê?
2. **Mục đích cache đã rõ chưa?** Cache để giải quyết độ trễ/tải nào, có phương án không cache tốt hơn không?
3. **Payload có tối thiểu không?** Có cache DTO/projection đúng trường thay vì nguyên entity?
4. **Đã giới hạn hàng và độ chi tiết chưa?** Có lộ cả tập khách hàng hoặc nhóm nhỏ dễ suy luận?
5. **Cache key có nhạy cảm không?** Có email, điện thoại, token, URL query hoặc mã liên kết quá rộng?
6. **Tenant/user/purpose có được phân tách không?** Cache hit có thể trả sai đối tượng không?
7. **Authorization có chạy đúng không?** Không dùng cache key hoặc cache hit như bằng chứng đã được phép?
8. **HTTP caching đã cấu hình rõ chưa?** Có phân biệt no-store, private, no-cache và response công khai?
9. **Có quản lý offline/browser cache không?** Logout, đổi tài khoản, service worker và dữ liệu đã thu hồi được xử lý ra sao?
10. **TTL và invalidation có được thử không?** Quyền, trạng thái và nội dung đổi có tạo stale data không?
11. **Có hiểu persistence và backup không?** TTL/eviction không được xem là xóa khỏi mọi bản sao?
12. **Retention và xóa gắn data map chưa?** Nguồn, cache, index, log, backup/restore và export có kế hoạch?
13. **Có quản lý log/metrics không?** Không ghi raw key/value, secret, contact data hoặc body request?
14. **Test/staging có dùng dữ liệu giả không?** Không copy snapshot sản xuất trái phạm vi?
15. **Nhãn và purpose được đánh giá không?** Có xét confidentiality impact và aggregate impact của cache thật?
16. **Cache có phải nguồn duy nhất của dữ liệu không?** Không xóa mù quáng dữ liệu đang giữ vai trò nghiệp vụ quan trọng?
17. **Có ca kiểm thử cross-tenant, revocation, stale và restore không?** Kết quả được đo ở cache/response thực tế?
18. **Có owner và metric không?** Payload tăng, quyền thay, namespace mới hoặc TTL đổi có kích hoạt review?

**Giảm cache payload là một biện pháp tối thiểu hóa ở tầng lưu trữ: không nhân bản những gì không cần, chỉ cache đúng dữ liệu cho đúng mục đích, hạn chế thời gian và số người có thể tiếp cận.** TTL, mã hóa và nhãn phân loại là các kiểm soát hỗ trợ chứ không thay cho việc **giảm payload ngay từ nguồn**. Khi kết hợp projection, authorization, cache key phù hợp, HTTP caching, invalidation, retention/xóa và quản trị log, backup, test, tổ chức có thể cải thiện hiệu năng mà không vô tình biến cache thành kho dữ liệu nhạy cảm thứ hai.
