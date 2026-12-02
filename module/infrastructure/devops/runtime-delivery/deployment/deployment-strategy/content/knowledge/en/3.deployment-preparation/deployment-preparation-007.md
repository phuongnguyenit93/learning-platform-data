# Kiểm tra khả năng tương thích API, schema và phụ thuộc trước thay đổi

> **Chương:** Chuẩn bị triển khai  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Phạm vi học tập:** chuẩn bị rollout Recreate, Rolling Update, Blue-Green và Canary bằng cách kiểm tra API contract, database schema, event/message schema và các phụ thuộc trước khi chuyển lưu lượng; bảo đảm các phiên bản có thể cùng hoạt động và rollback an toàn trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao phiên bản mới chạy tốt trong môi trường riêng vẫn có thể phá vỡ hệ thống khi triển khai cùng phiên bản cũ.
2. Phân biệt **backward compatibility**, **forward compatibility** và **full compatibility** trong giao tiếp giữa producer, consumer, client và server.
3. Đánh giá thay đổi API, database schema, event/message schema và cấu hình phụ thuộc theo ma trận phiên bản.
4. Lập thứ tự triển khai an toàn khi có nhiều service, worker, client và database cùng tham gia.
5. Sử dụng contract test, integration test, migration test và kiểm tra dependency để phát hiện incompatibility trước rollout.
6. Xây dựng phương án Expand–Migrate–Contract và xác minh khả năng rollback ở cả lớp ứng dụng lẫn dữ liệu.

## 2. Vì sao cần kiểm tra tương thích trước khi triển khai?

Một lần phát hành hiếm khi chỉ có một phiên bản chạy độc lập. Trong Rolling Update, Pod cũ và mới thường cùng tồn tại. Blue-Green giữ hai môi trường cùng chạy. Canary đưa một phần request đến phiên bản mới trong khi Stable vẫn phục vụ phần còn lại. Ngay cả Recreate, dù tránh chạy hai nhóm ứng dụng đồng thời, vẫn có thể gặp client cũ, message cũ trong queue hoặc database được tạo bởi phiên bản trước.

Do đó, câu hỏi quan trọng không chỉ là:

> “Phiên bản mới có chạy được không?”

Mà còn là:

> “Phiên bản mới có giao tiếp đúng với tất cả thành phần mà nó sẽ gặp trong thời gian rollout, và phiên bản cũ có tiếp tục hoạt động với trạng thái hệ thống sau khi thay đổi không?”

Ví dụ, `checkout-api:v2` đổi tên trường JSON `customerName` thành `fullName`. Unit test của v2 có thể pass vì test chỉ gửi `fullName`. Nhưng mobile app cũ vẫn gửi `customerName`, worker cũ vẫn đọc trường cũ, và một service khác vẫn kỳ vọng response có `customerName`. Khi v2 nhận request thật, lỗi contract xuất hiện dù Pod Ready.

Tương tự, v2 có thể đổi cột DB `promotion_amount` thành `discount_total` và xóa cột cũ ngay trong migration. Trong lúc Rolling Update, Pod v1 vẫn chạy và truy vấn cột đã bị xóa. Rollback image về v1 cũng không sửa được schema.

**Tương thích (compatibility)** là khả năng hai thành phần hoặc hai phiên bản cùng trao đổi và xử lý dữ liệu theo hợp đồng đã thống nhất. Kiểm tra tương thích giúp giảm lỗi triển khai, giới hạn phạm vi ảnh hưởng và bảo toàn khả năng rollback.

## 3. Phân biệt backward, forward và full compatibility

Ba thuật ngữ này mô tả hướng tương thích giữa producer và consumer. Cần xác định rõ bên nào tạo dữ liệu, bên nào đọc dữ liệu và phiên bản nào được coi là cũ/mới.

### 3.1. Backward compatibility — phiên bản mới hiểu dữ liệu/hợp đồng cũ

Một consumer mới có thể tiếp tục xử lý dữ liệu hoặc request theo định dạng cũ.

Ví dụ:

- API v2 vẫn chấp nhận request có trường `customerName` từ client v1.
- Service mới đọc được record DB được ghi theo schema cũ.
- Consumer mới đọc được message đã được producer cũ phát vào queue.

Đây là điều đặc biệt quan trọng khi client cũ tồn tại lâu hơn thời gian triển khai backend, hoặc khi queue vẫn còn message cũ.

### 3.2. Forward compatibility — phiên bản cũ chịu được dữ liệu/hợp đồng mới

Một consumer cũ có thể xử lý an toàn dữ liệu được producer mới tạo ra.

Ví dụ:

- Client cũ bỏ qua trường JSON mới mà nó không nhận biết.
- Consumer cũ xử lý message có thêm field tùy chọn mà không lỗi.
- Service cũ không thất bại khi schema trả về có một thuộc tính mới không liên quan.

Forward compatibility phụ thuộc cách parser và contract được thiết kế. Một client dùng parser strict, từ chối mọi field lạ, sẽ không có khả năng này.

### 3.3. Full compatibility — hai hướng đều được hỗ trợ

Trong giai đoạn chuyển đổi, thường cần cả hai hướng:

- Thành phần mới đọc được dữ liệu/hợp đồng cũ.
- Thành phần cũ vẫn xử lý được dữ liệu/hợp đồng mới.

Điều này giúp hai phiên bản cùng hoạt động khi rollout và cho phép quay lại phiên bản trước trong cửa sổ rollback.

| Hướng tương thích | Câu hỏi kiểm tra | Tình huống ví dụ |
|---|---|---|
| Backward | Consumer mới có đọc được dữ liệu cũ không? | v2 đọc message được v1 ghi |
| Forward | Consumer cũ có chịu được dữ liệu mới không? | v1 bỏ qua field tùy chọn do v2 thêm |
| Full | Hai phiên bản có trao đổi an toàn theo cả hai hướng không? | v1 và v2 cùng chạy, cùng đọc/ghi dữ liệu trong rollout |

Không phải thay đổi nào cũng cần full compatibility mãi mãi. Nhưng nếu phiên bản cũ còn tồn tại trong production, có message cũ chưa xử lý hoặc rollback vẫn cần thiết, phải xác định rõ thời gian và phạm vi tương thích cần duy trì.

## 4. Kiểm tra tương thích API

API contract bao gồm method, path, query parameter, header, authentication, status code, cấu trúc request/response, ý nghĩa field, quy tắc validation, pagination, rate limit và semantics nghiệp vụ. Một thay đổi có thể không làm đổi cấu trúc JSON nhưng vẫn phá contract nếu thay đổi ý nghĩa hoặc điều kiện lỗi.

### 4.1. Các thay đổi thường an toàn hơn

Tùy contract và client, các thay đổi sau thường có khả năng tương thích cao:

- Thêm endpoint mới mà không thay endpoint cũ.
- Thêm response field tùy chọn khi client cho phép bỏ qua field lạ.
- Thêm request field tùy chọn có default hợp lý ở server.
- Mở rộng enum chỉ khi consumer đã được thiết kế để xử lý giá trị chưa biết.
- Thêm header tùy chọn không làm thay đổi hành vi của client cũ.

Ngay cả thay đổi “thêm field” cũng có thể breaking nếu client dùng schema strict, deserialize thành kiểu không cho phép unknown property, hoặc coi field mới là bắt buộc.

### 4.2. Các thay đổi có nguy cơ breaking

| Thay đổi | Vì sao có thể phá client/consumer? | Cách giảm rủi ro |
|---|---|---|
| Xóa hoặc đổi tên field | Client cũ vẫn đọc tên cũ | Thêm field mới, duy trì field cũ trong giai đoạn chuyển đổi |
| Đổi kiểu dữ liệu | Client kỳ vọng string nhưng nhận number/object | Giữ kiểu cũ hoặc tạo version/field mới |
| Chuyển field optional thành required | Request cũ không gửi field | Có default, rollout client trước hoặc thêm endpoint/version mới |
| Thay enum bằng tập giá trị mới | Client có thể từ chối giá trị lạ | Thiết kế unknown/default handling và kiểm thử |
| Đổi status code hoặc error format | Client retry/hiển thị sai | Giữ semantics cũ hoặc version contract |
| Đổi ý nghĩa field mà giữ nguyên tên | Không lỗi parse nhưng sai nghiệp vụ | Đặt tên/contract mới và migration có kiểm soát |
| Thay auth scope hoặc token claim | Client/service không đủ quyền | Kiểm tra token, role và rollout quyền trước code |
| Thay pagination/sort semantics | Client bỏ sót hoặc lặp bản ghi | Giữ semantics, bổ sung tham số có default tương thích |

### 4.3. Ví dụ thay đổi response có tương thích

Giả sử API cũ trả:

```json
{
  "orderId": "ORD-1001",
  "customerName": "Lan",
  "total": 250000
}
```

Phiên bản mới cần trả tên đầy đủ theo mô hình mới. Một quá trình chuyển đổi an toàn có thể trả cả hai field:

```json
{
  "orderId": "ORD-1001",
  "customerName": "Lan",
  "fullName": "Lan Nguyen",
  "total": 250000
}
```

Sau khi client và consumer đã chuyển sang `fullName`, đội phát triển có thể ngừng dùng `customerName`, theo dõi telemetry để xác nhận không còn consumer phụ thuộc, rồi mới xóa field cũ trong một release riêng.

Nếu đổi trực tiếp `customerName` thành `fullName`, client cũ có thể mất dữ liệu ngay khi request được route đến v2.

### 4.4. API versioning và deprecation

Có thể quản lý breaking change bằng version rõ ràng như `/v1/orders` và `/v2/orders`, hoặc header/media type versioning tùy kiến trúc. Versioning giúp hai contract tồn tại đồng thời nhưng làm tăng chi phí duy trì, tài liệu, kiểm thử và vận hành.

Một quy trình deprecation nên có:

1. Công bố field/endpoint cũ sẽ bị loại bỏ và mốc thời gian.
2. Đo lượng request và consumer vẫn dùng contract cũ.
3. Cung cấp migration guide và thời gian chuyển đổi.
4. Giữ hành vi cũ trong cửa sổ hỗ trợ đã cam kết.
5. Chỉ xóa sau khi có bằng chứng consumer đã chuyển và không còn traffic hợp lệ cần contract cũ.

Không dùng version mới để che giấu một thay đổi không được kiểm tra. Dù có /v2, dữ liệu dùng chung và các service phụ thuộc vẫn phải tương thích.

## 5. Kiểm tra tương thích database schema

Database schema là hợp đồng giữa ứng dụng và dữ liệu. Nó bao gồm bảng, cột, kiểu dữ liệu, nullability, default, index, constraint, foreign key, trigger, view, stored procedure và quyền truy cập.

### 5.1. Các thao tác schema có rủi ro khác nhau

| Thao tác | Rủi ro khi hai phiên bản cùng chạy | Cách xử lý |
|---|---|---|
| Thêm cột nullable | Thường thấp, nhưng có thể ảnh hưởng lock/DDL | Đo tác động DDL, giữ code cũ đọc được |
| Thêm cột NOT NULL không default | Insert cũ có thể thất bại | Thêm nullable/default phù hợp, backfill, rồi mới đặt NOT NULL |
| Đổi tên cột | Code cũ không tìm thấy cột | Thêm cột mới, dual-read/write có kế hoạch, loại bỏ cột cũ sau |
| Xóa cột | Code cũ và rollback có thể lỗi | Chỉ contract sau khi không còn consumer |
| Đổi kiểu dữ liệu | Query, index hoặc ORM có thể không tương thích | Chuyển đổi theo giai đoạn, kiểm tra dữ liệu và hiệu năng |
| Thêm constraint | Dữ liệu hiện có có thể vi phạm; write mới có thể bị từ chối | Audit/backfill và validate trước khi enforce |
| Thêm index lớn | DDL có thể khóa bảng hoặc tăng I/O | Dùng cách tạo index online/concurrently nếu DB hỗ trợ và đánh giá tải |

“DDL không phá ứng dụng” không có nghĩa là “DDL không có tác động vận hành”. Migration thêm index có thể tiêu thụ I/O/CPU; thay kiểu dữ liệu có thể khóa bảng; backfill lớn có thể làm tăng replication lag. Cần xem tài liệu của hệ quản trị DB và thử trên dữ liệu gần với production.

### 5.2. Expand–Migrate–Contract

Đây là mẫu tiến hóa schema theo từng giai đoạn để phiên bản cũ và mới cùng tồn tại.

**Giai đoạn 1 — Expand**

- Thêm cột hoặc cấu trúc mới theo cách không phá code hiện tại.
- Giữ cột cũ.
- Deploy ứng dụng có khả năng đọc dữ liệu cũ và mới.
- Nếu cần ghi hai nơi, xác định nguồn dữ liệu chuẩn và cơ chế tránh lệch.

**Giai đoạn 2 — Migrate**

- Backfill dữ liệu cũ sang cấu trúc mới theo batch có thể retry.
- Theo dõi số bản ghi, lỗi, lag và thời gian.
- Chuyển dần code sang đọc cấu trúc mới.
- Đảm bảo writer cũ và mới không ghi ra hai giá trị mâu thuẫn.

**Giai đoạn 3 — Verify**

- Kiểm tra dữ liệu đầy đủ, không mất hoặc nhân đôi.
- Chạy cả phiên bản cũ và mới với schema hiện tại.
- Xác minh rollback image về phiên bản cũ vẫn đọc/ghi được.
- Xác nhận backup/restore và kế hoạch sửa dữ liệu nếu migration lỗi.

**Giai đoạn 4 — Contract**

- Chỉ sau khi không còn code/consumer dùng cấu trúc cũ, xóa cột cũ hoặc constraint cũ.
- Thực hiện trong một thay đổi riêng, có theo dõi và kế hoạch phục hồi dữ liệu phù hợp.

### 5.3. Ví dụ đổi tên cột an toàn

Giả sử bảng `orders` đang có cột `customer_name`, v2 muốn dùng `buyer_name`.

```sql
-- Expand: thêm cột mới, giữ cột cũ.
ALTER TABLE orders ADD COLUMN buyer_name VARCHAR(200);

-- Backfill theo batch trong migration job:
-- UPDATE orders
-- SET buyer_name = customer_name
-- WHERE buyer_name IS NULL
--   AND id BETWEEN :start_id AND :end_id;
```

Sau đó ứng dụng có thể đọc theo thứ tự ưu tiên: `buyer_name` nếu có, nếu không thì fallback `customer_name`. Trong giai đoạn dual-write, phải bảo đảm mọi đường ghi đều cập nhật nhất quán hai cột hoặc có cơ chế đồng bộ đáng tin cậy.

Khi tất cả writer đã ghi field mới và backfill hoàn tất, kiểm tra không còn reader phụ thuộc field cũ. Chỉ sau khi cửa sổ rollback kết thúc mới xóa `customer_name` trong một migration riêng.

Không chạy backfill hàng triệu bản ghi trong một transaction lớn nếu nó gây lock, log tăng mạnh hoặc replication lag. Chia batch, có checkpoint, giới hạn tốc độ và cơ chế retry idempotent.

## 6. Kiểm tra event, message và queue contract

Không chỉ API đồng bộ mới cần tương thích. Các event trong Kafka, message trong RabbitMQ, queue job, webhook và payload lưu trữ lâu dài cũng là contract.

Một producer v2 có thể phát event trong khi consumer v1 vẫn đang chạy. Queue có thể giữ message nhiều giờ hoặc nhiều ngày; rollback producer không làm biến mất message đã ghi.

### 6.1. Quy tắc tiến hóa event an toàn

- Ưu tiên thêm field tùy chọn có default/semantics rõ.
- Consumer nên bỏ qua field không biết nếu contract cho phép.
- Không đổi ý nghĩa field hiện có mà giữ nguyên tên.
- Tránh đổi kiểu field hoặc tái sử dụng tên field cho nghĩa khác.
- Khi cần loại bỏ field, duy trì trong giai đoạn deprecation và xác minh toàn bộ consumer.
- Có version/schema identifier nếu nền tảng cần quản lý nhiều contract.
- Giữ tính tương thích của message đã lưu trong queue, dead-letter queue và event archive.

Ví dụ event cũ:

```json
{
  "eventType": "OrderCreated",
  "orderId": "ORD-1001",
  "total": 250000
}
```

Event mới thêm field tùy chọn:

```json
{
  "eventType": "OrderCreated",
  "orderId": "ORD-1001",
  "total": 250000,
  "currency": "VND"
}
```

Consumer cũ có thể tiếp tục xử lý nếu parser chấp nhận field lạ và nghiệp vụ cũ không cần field đó. Nếu currency bắt buộc để tính toán đúng, cần xác định cách consumer cũ xử lý an toàn, ví dụ default có căn cứ hoặc phát event version mới và định tuyến tới consumer tương ứng.

### 6.2. Consumer-driven contract

Với hệ thống có nhiều service, producer không thể tự biết tất cả giả định của consumer. Consumer-driven contract test ghi lại cách consumer gọi API hoặc đọc event, rồi kiểm tra provider có còn đáp ứng contract đó không.

Contract test hữu ích để phát hiện:

- Field bị xóa hoặc đổi kiểu.
- Status code thay đổi.
- Authentication/authorization scope bị thiếu.
- Event thiếu field mà consumer yêu cầu.
- Semantics response hoặc error format thay đổi.

Contract test không thay thế integration test, kiểm tra tải, migration test hoặc xác minh hành vi nghiệp vụ. Nó chỉ kiểm tra những giả định đã được mô tả trong contract.

## 7. Kiểm tra phụ thuộc và tương thích runtime

Một phiên bản ứng dụng còn phụ thuộc vào runtime, thư viện, nền tảng, service bên ngoài và cấu hình môi trường. Dependency compatibility cần được kiểm tra trước khi rollout, không chỉ sau khi Pod đã khởi chạy.

### 7.1. Nhóm phụ thuộc cần rà soát

| Nhóm | Câu hỏi cần kiểm tra | Ví dụ rủi ro |
|---|---|---|
| Runtime và nền tảng | Phiên bản ngôn ngữ, JVM/Node/Python, OS image có được hỗ trợ? | Binary dùng API runtime mới nhưng base image cũ |
| Thư viện/SDK | Dependency có API/ABI tương thích? License và lỗ hổng đã được rà soát? | SDK đổi cách retry hoặc timeout |
| Database driver/ORM | Driver hỗ trợ server version và kiểu dữ liệu? | ORM sinh SQL không tương thích |
| Cache | Key format, serialization, TTL có tương thích? | v2 ghi object mới, v1 không deserialize được |
| Queue/broker | Protocol, auth, consumer group, message format có tương thích? | Worker cũ không đọc event mới |
| Service nội bộ | API contract, TLS, auth, timeout và rate limit có phù hợp? | Service downstream chưa có endpoint mới |
| Cloud/Kubernetes | API version, admission policy, CNI, CSI, ingress/Gateway controller? | Manifest dùng field chưa được cluster hỗ trợ |
| Secret/config | Tên key, kiểu dữ liệu, quyền và thời điểm rotate? | v2 yêu cầu secret mới nhưng chưa được cấp |
| Network/security | DNS, firewall, egress, certificate, IAM/RBAC? | Pod mới không truy cập được dependency |
| Observability | Agent/collector có nhận format metric/log mới? | Dashboard mất phân biệt version hoặc log parser lỗi |

### 7.2. Ma trận phiên bản dependency

Tạo danh sách phiên bản tối thiểu cần tương thích:

| Thành phần | Phiên bản hiện tại | Phiên bản mới yêu cầu | Kiểm tra bắt buộc |
|---|---|---|---|
| Kubernetes | Cluster hiện tại | API/resource version được hỗ trợ | Server-side dry-run, policy và controller |
| Runtime | Runtime v1 | Runtime v2 hoặc cùng major | Build/test trên image production |
| Database | DB hiện tại | Schema sau migration | Migration test, rollback compatibility |
| Cache | Serialization cũ | Format mới | v1 đọc được dữ liệu v2 hoặc namespace/key tách biệt |
| Broker | Broker hiện tại | Protocol/schema mới | Consumer cũ đọc event mới, replay test |
| Downstream API | Contract hiện tại | Endpoint/field mới | Contract test và auth check |

Không nên chỉ ghi “đã nâng thư viện”. Cần ghi dependency nào đổi, phiên bản tối thiểu, thành phần nào gọi nó và bằng chứng test.

## 8. Ma trận tương thích giữa các phiên bản

Trước rollout, liệt kê những phiên bản có thể cùng tồn tại và các hướng giao tiếp cần kiểm tra.

Ví dụ:

| Producer / Consumer | Consumer v1 | Consumer v2 |
|---|---|---|
| Producer v1 | Tương thích baseline | v2 phải đọc được dữ liệu v1 |
| Producer v2 | v1 phải chịu được dữ liệu v2 nếu cùng tồn tại | Tương thích baseline mới |

Điền trạng thái bằng bằng chứng, không đánh dấu PASS theo giả định. Các ô có thể là PASS, FAIL, NOT TESTED hoặc NOT APPLICABLE kèm link test/log.

Trong rollout Rolling Update, thường có thể gặp ít nhất bốn cặp: producer v1 → consumer v1, producer v1 → consumer v2, producer v2 → consumer v1 và producer v2 → consumer v2. Nếu v1/v2 cùng truy cập DB, cần kiểm tra reader/writer compatibility tương ứng.

Với API, ma trận nên thêm client mobile/web phiên bản cũ và mới. Với event, thêm message đã nằm trong queue trước khi deploy. Với database, thêm trạng thái schema trước migration, sau Expand, sau Migrate và sau Contract.

## 9. Kiểm thử tương thích trước khi triển khai

Một bộ kiểm thử có thể chia thành nhiều lớp:

1. **Unit test:** kiểm tra logic chuyển đổi và xử lý dữ liệu.
2. **Schema validation:** validate request/response/event theo schema đã công bố.
3. **Consumer-driven contract test:** provider vẫn đáp ứng yêu cầu của consumer.
4. **Integration test:** kết nối thật với DB, cache, broker, service downstream.
5. **Migration test:** nâng DB từ snapshot gần production, kiểm tra dữ liệu và thời gian migration.
6. **Mixed-version test:** chạy v1 và v2 cùng lúc, thử request, write, read, retry và rollback.
7. **Replay test:** phát lại message cũ từ queue/archive vào consumer mới.
8. **Load/performance test:** xác minh query, connection pool, serialization và downstream không suy giảm dưới tải.
9. **Security/config test:** xác minh token, secret, TLS, IAM/RBAC và policy.
10. **Rollback test:** triển khai v2, áp dụng migration tương thích, sau đó quay lại v1 và kiểm tra hệ thống.

### Ví dụ kiểm tra contract trong pipeline

Một pipeline có thể chạy contract test trước khi tạo release artifact:

```yaml
name: contract-check
on:
  pull_request:
jobs:
  provider-contract:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Set up runtime
        run: echo "Configure the project runtime here"
      - name: Run provider contract tests
        run: ./scripts/test-provider-contracts.sh
```

Đây là khung minh họa. Tên runtime, lệnh script và cách lưu/publish contract phải thay bằng công cụ thực tế của dự án. Pipeline chỉ có ý nghĩa khi contract test bao phủ consumer đang được hỗ trợ và thất bại sẽ chặn merge/release theo chính sách.

### Kiểm tra manifest Kubernetes trước khi áp dụng

Có thể dùng server-side dry-run để kiểm tra schema API và admission policy trên cluster:

```bash
kubectl apply --dry-run=server -f deployment.yaml
kubectl diff -f deployment.yaml
```

Dry-run kiểm tra khả năng API server chấp nhận tài nguyên và một phần admission logic; nó không chứng minh image chạy được, DB tương thích hoặc downstream có thể phục vụ. Vẫn cần integration và mixed-version test.

## 10. Sắp xếp thứ tự triển khai theo quan hệ phụ thuộc

Khi nhiều service cùng thay đổi, thứ tự rollout có thể quyết định thành công.

Một nguyên tắc thường dùng là **mở rộng contract trước, chuyển consumer/producer sau, thu hẹp contract cuối cùng**:

1. Mở rộng database/API/event schema để chấp nhận cả định dạng cũ và mới.
2. Triển khai provider hoặc consumer có khả năng hiểu cả hai định dạng.
3. Chuyển từng nhóm consumer sang contract mới và theo dõi.
4. Chuyển producer sang ghi/phát định dạng mới theo kế hoạch.
5. Đo và xác nhận không còn consumer phụ thuộc định dạng cũ.
6. Chỉ sau cửa sổ rollback mới xóa field, endpoint hoặc schema cũ.

Thứ tự cụ thể phụ thuộc chiều dữ liệu. Ví dụ nếu consumer mới cần field mới do producer cung cấp, phải bảo đảm consumer có thể chịu được khi field chưa xuất hiện trước khi producer bắt đầu phát field đó. Nếu producer mới phát field ngay khi deploy và consumer cũ strict, phải nâng consumer hoặc giữ producer ở định dạng cũ cho tới khi consumer tương thích.

### Sơ đồ triển khai an toàn

```mermaid
flowchart TD
  A[Liệt kê API, schema và dependency] --> B[Đánh giá breaking changes]
  B --> C{Tương thích v1/v2?}
  C -->|Chưa| D[Thiết kế adapter hoặc migration theo giai đoạn]
  D --> E[Contract, integration và migration tests]
  C -->|Rồi| E
  E --> F{Tất cả kiểm tra PASS?}
  F -->|Không| G[Dừng release, sửa contract]
  F -->|Có| H[Expand schema / deploy tương thích]
  H --> I[Mixed-version rollout]
  I --> J[Quan sát lỗi, dữ liệu và dependency]
  J --> K{Ổn định và hết rollback window?}
  K -->|Không| L[Rollback code / route, giữ schema cũ]
  K -->|Có| M[Contract: dọn cấu trúc cũ]
```

## 11. Liên hệ với Recreate, Rolling Update, Blue-Green và Canary

Tương thích là yêu cầu chung cho cả bốn chiến lược; khác nhau ở khoảng thời gian các phiên bản cùng tồn tại và cách request tiếp cận chúng.

| Chiến lược | Tình huống tương thích cần đặc biệt chú ý | Kiểm tra trước rollout |
|---|---|---|
| **Recreate** | Client cũ, message tồn đọng, dữ liệu/schema hiện hữu vẫn tồn tại dù không chạy song song Pod | v2 đọc dữ liệu cũ, client cũ được hỗ trợ, queue replay và migration |
| **Rolling Update** | v1/v2 cùng chạy và cùng đọc/ghi DB, cache, queue | Full compatibility trong cửa sổ mixed-version, graceful shutdown, API/event contract |
| **Blue-Green** | Blue và Green cùng truy cập tài nguyên chung; rollback route về Blue | Blue đọc được dữ liệu do Green ghi; config, secret, session và dependency của cả hai môi trường |
| **Canary** | Một phần traffic dùng v2, nhưng side effect có thể ảnh hưởng dữ liệu và dịch vụ chung | Contract theo backend, metric phân biệt version, dữ liệu an toàn khi dừng Canary |

**Recreate không xóa nhu cầu tương thích.** Mobile app cũ có thể tiếp tục gọi API sau khi backend đổi; message cũ vẫn nằm trong queue; DB vẫn chứa record theo schema cũ. **Blue-Green cũng không tạo hai database độc lập mặc định.** Nếu Blue và Green dùng chung DB, thay đổi schema vẫn phải tương thích hai chiều trong thời gian giữ Blue.

## 12. Rollback: code cũ phải hiểu được trạng thái dữ liệu mới

Rollback không chỉ là đưa image tag về bản trước. Trước khi triển khai, hãy trả lời:

- v1 có đọc được tất cả record mà v2 có thể tạo ra không?
- v1 có xử lý được event/message mà v2 đã phát không?
- v1 có hoạt động với API/dependency đang được nâng cấp không?
- Migration có thể đảo ngược an toàn không, hay cần forward-fix/restore?
- Nếu v2 ghi dữ liệu sai, cách phát hiện và sửa dữ liệu là gì?
- Có thể giữ schema mở rộng trong bao lâu trước khi contract?

Một số thay đổi dữ liệu không thể rollback bằng SQL đơn giản: gộp hai field làm mất nguồn ban đầu, làm tròn tiền, xóa dữ liệu, gửi thanh toán, gửi email hoặc phát event cho hệ thống ngoài. Cần backup/restore đã thử, audit log, idempotency và quy trình compensation/reconciliation.

### Mẫu quyết định rollback

| Tình huống | Hành động đầu tiên | Điều kiện trước khi rollback code |
|---|---|---|
| API v2 trả response sai nhưng schema tương thích | Dừng tăng traffic, route về Stable | Stable còn Ready và nhận được request |
| v2 ghi dữ liệu sai vào cột mới | Ngừng writer/flag liên quan, khoanh vùng dữ liệu | v1 không đọc dữ liệu sai hoặc đã có kế hoạch sửa |
| Consumer v1 không đọc event v2 | Dừng producer mới hoặc chuyển về schema cũ | Queue message mới được xử lý/replay an toàn |
| Dependency mới không tương thích | Dừng rollout, giữ phiên bản dependency an toàn | Binary cũ và cấu hình cũ vẫn hoạt động |
| Migration phá schema cũ | Khôi phục compatibility bằng forward migration hoặc restore có kiểm soát | Đã xác minh dữ liệu và mọi consumer |

Không chạy down migration một cách tự động nếu nó có thể xóa dữ liệu đã ghi sau migration. Với production, nhiều trường hợp an toàn hơn là **forward-fix** để tái lập tương thích, sau đó mới quyết định phiên bản ứng dụng.

## 13. Bài thực hành: kiểm tra tương thích trước khi rollout checkout-api v2

**Bối cảnh:** `checkout-api:v1` đang phục vụ đơn hàng. v2 muốn đổi `customer_name` thành `buyer_name`, thêm event field `currency` và nâng SDK gọi `payment-service`. Cluster dùng Rolling Update, có thể có v1/v2 chạy song song trong 10 phút. Một số mobile client cũ và worker v1 vẫn được hỗ trợ.

### Nhiệm vụ

1. Liệt kê producer/consumer của API, DB, event và payment service.
2. Đánh dấu từng thay đổi là backward-compatible, forward-compatible, breaking hoặc chưa rõ; ghi giả định.
3. Thiết kế API response có thể phục vụ client cũ và mới trong giai đoạn chuyển tiếp.
4. Viết migration Expand–Migrate–Contract cho `buyer_name`; bảo đảm v1 tiếp tục đọc/ghi được trong rollout.
5. Xác định consumer v1 xử lý event có thêm `currency` thế nào; nếu không thể bỏ qua field lạ, đề xuất versioning hoặc adapter.
6. Kiểm tra SDK mới tương thích với phiên bản payment service, TLS/auth, timeout và retry.
7. Lập ma trận test producer/consumer v1/v2, gồm replay message cũ và mixed-version test.
8. Thực hiện thử nghiệm: deploy v2, tạo request cũ/mới, ghi dữ liệu, đọc từ v1, phát event, rollback image và xác minh.
9. Chỉ đề xuất xóa cột/field cũ khi có bằng chứng không còn consumer sử dụng và cửa sổ rollback đã kết thúc.

### Ví dụ ma trận kiểm tra cho bài tập

| Kiểm tra | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Client mobile cũ gửi `customerName` tới v2 | API tiếp nhận và xử lý đúng | Contract test |
| Client mới gửi `buyerName` tới backend cũ trong giai đoạn chuyển tiếp | Adapter/default xử lý được hoặc route theo version | Integration test |
| v1 đọc record được v2 ghi | Không lỗi schema, kết quả nghiệp vụ đúng | Mixed-version DB test |
| Worker v1 nhận event có `currency` | Bỏ qua field mới hoặc dùng contract version tương thích | Replay test |
| v2 gọi payment-service | Auth, TLS, timeout và retry đúng | Dependency integration test |
| Rollback về v1 sau Expand/Migrate | v1 vẫn hoạt động và dữ liệu không mất | Rollback test |

### Câu hỏi tự kiểm tra

1. **Thêm một response field luôn backward-compatible phải không?**  
   *Không. Client strict có thể từ chối field lạ; phải kiểm tra parser và contract thực tế.*

2. **Vì sao thêm cột mới rồi xóa cột cũ ngay trong một release là rủi ro?**  
   *Pod cũ, worker, job hoặc rollback version vẫn có thể đọc cột cũ.*

3. **Tại sao Recreate vẫn cần tương thích với message cũ?**  
   *Queue có thể chứa message được phát bởi phiên bản trước và consumer mới phải xử lý chúng.*

4. **Canary 5% có làm schema migration an toàn hơn không?**  
   *Không tự động. Migration và side effect thường tác động lên dữ liệu dùng chung, không bị giới hạn theo tỷ trọng traffic.*

5. **Khi nào được xóa field cũ?**  
   *Khi đã xác minh không còn consumer phụ thuộc, dữ liệu mới đầy đủ, cửa sổ rollback kết thúc và có kế hoạch phục hồi phù hợp.*

## 14. Checklist tương thích trước khi cho phép rollout

- [ ] Đã liệt kê API client, provider/consumer, worker, queue và downstream service.
- [ ] Đã phân loại thay đổi thành additive, breaking hoặc chưa rõ.
- [ ] Đã kiểm tra backward/forward compatibility theo đúng chiều producer–consumer.
- [ ] Đã kiểm tra request/response, status code, auth, enum, nullability và semantics.
- [ ] Đã kiểm tra DDL, index, constraint, migration time và tác động lock/I/O.
- [ ] Đã có kế hoạch Expand–Migrate–Contract khi cần đổi schema.
- [ ] Đã kiểm tra message cũ trong queue, dead-letter queue và event archive.
- [ ] Đã rà soát runtime, library, SDK, database driver, cache, broker, secret và cloud/Kubernetes API.
- [ ] Đã chạy contract, integration, migration, mixed-version và replay test phù hợp.
- [ ] Đã xác minh phiên bản cũ đọc/ghi được trạng thái dữ liệu sau thay đổi.
- [ ] Đã xác định ngưỡng dừng, dashboard và owner quyết định rollback.
- [ ] Đã thử rollback hoặc forward-fix trên dữ liệu đại diện trước production.
- [ ] Chỉ lên kế hoạch contract/xóa cấu trúc cũ sau khi hết nhu cầu tương thích.

**Kết luận:** kiểm tra API, schema và dependency là bước xác nhận rằng các thành phần có thể cùng hoạt động trong toàn bộ vòng đời rollout. Backward/forward compatibility, contract test và Expand–Migrate–Contract giúp phiên bản cũ/mới cùng tồn tại, bảo vệ dữ liệu và giữ đường rollback khả dụng. Chỉ nên chuyển traffic khi có bằng chứng tương thích ở cả lớp ứng dụng, dữ liệu, message và hạ tầng phụ thuộc.

