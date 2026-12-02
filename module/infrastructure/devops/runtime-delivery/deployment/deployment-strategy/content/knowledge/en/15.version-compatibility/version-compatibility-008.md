# Định nghĩa khoảng tương thích và điều kiện kết thúc hỗ trợ phiên bản cũ

> **Chương: Tương thích phiên bản.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này hướng dẫn xác định **khoảng thời gian các phiên bản phải cùng hoạt động**, xây dựng ma trận tương thích và đặt điều kiện có thể ngừng hỗ trợ phiên bản cũ mà không làm gián đoạn người dùng hoặc phá vỡ dữ liệu.

## 1. Tương thích phiên bản là gì?

Tương thích phiên bản (version compatibility) là khả năng các thành phần ở những phiên bản khác nhau vẫn giao tiếp và phối hợp đúng theo hợp đồng đã thống nhất. Các thành phần có thể là:

- Client web/mobile/desktop và backend API.
- Các service gọi API hoặc trao đổi message với nhau.
- Producer và consumer trong queue/event bus.
- Ứng dụng và database schema.
- Agent/worker và control plane.
- Manifest, chart, operator và Kubernetes API.
- Cache, session, token, file format và cấu hình.

Trong một lần Rolling Update, Blue-Green hoặc Canary, phiên bản cũ và mới có thể cùng tồn tại. Client cũ có thể tiếp tục gọi server mới; worker cũ có thể đọc message do producer mới phát; region chưa rollout có thể đọc dữ liệu do region đã rollout ghi. Nếu hợp đồng không tương thích, lỗi có thể xuất hiện dù từng phiên bản hoạt động tốt khi chạy riêng.

Tương thích không chỉ là “request không trả HTTP 500”. Hai phiên bản phải hiểu đúng ý nghĩa dữ liệu và hành vi nghiệp vụ. Ví dụ, một field vẫn là chuỗi nhưng đổi ý nghĩa từ “giá trước thuế” sang “giá sau thuế” có thể phá vỡ nghiệp vụ dù schema không đổi.

## 2. Backward compatibility và forward compatibility

Hai khái niệm này thường bị nhầm lẫn:

- **Backward compatibility (tương thích ngược):** phiên bản mới có thể làm việc với client, dữ liệu hoặc thành phần cũ.
- **Forward compatibility (tương thích xuôi):** phiên bản cũ có thể xử lý đầu vào hoặc dữ liệu được tạo bởi phiên bản mới, trong phạm vi hợp đồng đã thiết kế.

Ví dụ khi nâng API server từ v2 lên v3:

| Kết hợp | Câu hỏi | Ý nghĩa |
| --- | --- | --- |
| Server v3 + Client v2 | Server mới có tiếp tục hiểu request v2 không? | Backward compatibility của server |
| Server v2 + Client v3 | Server cũ có xử lý request/response mới không? | Forward compatibility của server hoặc khả năng client mới fallback |
| App v3 + Schema DB v2 | Code mới có chạy với schema hiện tại không? | Tương thích giữa ứng dụng và database |
| App v2 + Schema DB v3 | Code cũ có chạy sau migration không? | Điều kiện quan trọng để rollback |

Một release an toàn thường cần cả hai chiều trong giai đoạn chuyển tiếp, đặc biệt khi rollout không diễn ra đồng thời ở mọi client, service và region.

### 2.1. Ví dụ về field mới trong API

Response cũ:

```json
{
  "id": "order-1001",
  "status": "PAID"
}
```

Response mới:

```json
{
  "id": "order-1001",
  "status": "PAID",
  "currency": "VND"
}
```

Nếu client cũ bỏ qua field không biết, việc thêm `currency` có thể tương thích xuôi. Nhưng nếu client cũ dùng schema validation nghiêm ngặt và từ chối field lạ, thay đổi additive vẫn có thể phá vỡ client.

Ngược lại, nếu server mới bắt buộc request phải có `currency`, client cũ không gửi field này sẽ thất bại. Thay đổi này không backward-compatible nếu không có default hoặc quy tắc suy ra tương thích.

Không nên giả định mọi client đều là tolerant reader. Phải kiểm tra SDK, generated client, schema validator và consumer thực tế.

## 3. Xác định khoảng tương thích (compatibility window)

Compatibility window là khoảng thời gian mà tổ chức cam kết các phiên bản cũ và mới vẫn có thể cùng hoạt động an toàn. Khoảng này bắt đầu khi phiên bản mới hoặc thay đổi hợp đồng được đưa vào hệ thống và kết thúc khi phiên bản cũ không còn được hỗ trợ hoặc không còn được phép kết nối.

Một cửa sổ tương thích phải tính tới nhiều yếu tố:

- Thời gian triển khai phiên bản mới qua tất cả region/cluster.
- Thời gian client cập nhật, bao gồm người dùng ít hoạt động.
- Thiết bị offline hoặc không thể cập nhật ngay.
- Session, access token, refresh token và cache còn hiệu lực.
- Job dài, worker, consumer và message tồn tại trong queue.
- Replica database hoặc hệ thống đồng bộ còn độ trễ.
- Rollback window cần giữ khả năng chạy lại phiên bản trước.
- Thời gian thông báo khách hàng và nghĩa vụ hợp đồng.

Có thể lập kế hoạch theo mô hình:

```text
Compatibility window tối thiểu cần xem xét =
  max(
    thời gian rollout tới toàn bộ phạm vi,
    thời gian cập nhật client dài nhất được hỗ trợ,
    thời gian session/token/cache cũ còn hiệu lực,
    thời gian job/message cũ có thể tồn tại,
    rollback window,
    thời gian thông báo đã cam kết
  )
```

Đây là mô hình lập kế hoạch, không phải công thức tự động quyết định ngày kết thúc hỗ trợ. Một số khoảng thời gian có thể chồng lấp; một số nghĩa vụ pháp lý hoặc hợp đồng là giới hạn bắt buộc. Cần dùng số đo thực tế và chính sách sản phẩm.

### 3.1. Ví dụ tính compatibility window

Một dịch vụ có các đặc điểm:

| Yếu tố | Thời gian |
| --- | ---: |
| Rollout backend qua tất cả region | 2 ngày |
| 99% mobile client cập nhật | 21 ngày |
| Access token tối đa | 12 giờ |
| Job nền dài nhất | 3 ngày |
| Rollback window sau cutover | 7 ngày |
| Thời gian thông báo khách hàng theo chính sách | 30 ngày |

Trong ví dụ này, thời gian thông báo 30 ngày là ràng buộc dài nhất. Tuy nhiên, không thể kết luận cứ sau 30 ngày là an toàn để ngừng v2: vẫn cần kiểm tra client thực tế, job/message còn tồn tại, dữ liệu và điều khoản hỗ trợ. Nếu có thiết bị offline lâu hơn 30 ngày mà sản phẩm vẫn cam kết hỗ trợ, cửa sổ phải được điều chỉnh hoặc có cơ chế bắt buộc cập nhật khi thiết bị kết nối lại.

### 3.2. Compatibility window khác support window

- **Compatibility window:** các phiên bản được thiết kế để cùng hoạt động an toàn.
- **Support window:** thời gian tổ chức cam kết sửa lỗi, hỗ trợ hoặc cung cấp bản vá cho phiên bản.
- **Deprecation window:** khoảng thời gian thông báo trước khi một API/tính năng/phiên bản bị ngừng.
- **Rollback window:** khoảng thời gian giữ khả năng quay lại release trước.

Các cửa sổ có liên quan nhưng không nhất thiết trùng nhau. Một API có thể vẫn tương thích nhưng đã hết hỗ trợ; một phiên bản vẫn được hỗ trợ bảo mật nhưng không còn được khuyến nghị cho client mới.

## 4. Xây dựng ma trận tương thích

Ma trận tương thích ghi rõ những tổ hợp phiên bản nào được hỗ trợ, được phép triển khai và đã được kiểm thử.

### 4.1. Ma trận client-server

Ví dụ chính sách API:

| Client / Server | API v2 | API v3 |
| --- | --- | --- |
| Client v1 | Supported | Supported with compatibility adapter |
| Client v2 | Supported | Supported |
| Client v3 | Not supported | Supported |

Bảng này chỉ là ví dụ. Mỗi ô cần có bằng chứng contract test và phạm vi hỗ trợ. “Supported with adapter” phải chỉ rõ adapter nằm ở đâu, có giới hạn gì và khi nào bị loại bỏ.

### 4.2. Ma trận ứng dụng-database

| Ứng dụng | Schema v17 | Schema v18 (expand) | Schema v19 (contract) |
| --- | --- | --- | --- |
| App v2.4 | Supported | Supported nếu field mới additive | Not supported nếu đã xóa field cũ |
| App v2.5 | Có thể hỗ trợ trong giai đoạn chuyển tiếp | Supported | Supported sau khi migration hoàn tất |

Điểm cần bảo đảm là app cũ vẫn chạy được với schema trong rollback window. Nếu migration contract xóa field cũ trước khi rollback window kết thúc, rollback binary có thể không còn khả thi.

### 4.3. Ma trận producer-consumer

| Producer | Consumer cũ | Consumer mới | Điều kiện |
| --- | --- | --- | --- |
| Event v1 | Supported | Supported | Consumer mới hiểu schema cũ |
| Event v2 additive | Chỉ supported nếu tolerant reader | Supported | Consumer cũ bỏ qua field mới hoặc có adapter |
| Event v2 đổi semantics | Không mặc định supported | Supported | Cần version/topic mới hoặc chuyển đổi |

Ma trận nên bao gồm mọi consumer đang hoạt động, kể cả batch job, analytics, webhook, data pipeline và hệ thống đối tác. Chỉ kiểm tra service trực tiếp không đủ nếu event được phát tới nhiều nhóm khác.

## 5. Tương thích API và giao thức

### 5.1. Những thay đổi API thường tương thích

Tùy hợp đồng và client, các thay đổi sau thường có khả năng tương thích:

- Thêm field response optional mà client cũ bỏ qua được.
- Thêm endpoint mới mà không đổi endpoint cũ.
- Thêm query parameter optional có default tương thích.
- Mở rộng enum nếu consumer cũ có nhánh fallback cho giá trị chưa biết.
- Thêm header không bắt buộc và không thay đổi semantics hiện có.

“Thường có khả năng” không có nghĩa luôn an toàn. Client code generation, strict schema validation, gateway policy và consumer bên thứ ba có thể làm một thay đổi additive trở thành breaking change.

### 5.2. Thay đổi có nguy cơ breaking

- Xóa hoặc đổi tên field/endpoint.
- Đổi kiểu dữ liệu hoặc format ngày/tiền tệ.
- Biến field optional thành required.
- Đổi ý nghĩa enum hoặc trạng thái.
- Thay đổi semantics của HTTP status, retry hoặc idempotency.
- Đổi thứ tự xử lý hoặc quy tắc phân trang.
- Thay đổi authentication scope, token claim hoặc quyền mặc định.
- Giảm rate limit hoặc timeout mà client cũ phụ thuộc.

Trước khi triển khai, phân loại thay đổi theo contract và kiểm thử với các client còn trong support window.

### 5.3. Version negotiation

Có thể version hóa API bằng URL path, header hoặc media type:

```http
GET /api/v2/orders/1001
Accept: application/vnd.example.orders-v2+json
```

Hoặc:

```http
GET /api/v3/orders/1001
Accept: application/json
```

Chọn một cơ chế rõ ràng và tài liệu hóa. Không nên để client tự khai một version tùy ý rồi server xử lý theo cách không được kiểm soát. Server cần xác thực version được hỗ trợ, trả lỗi có thể hiểu được khi version đã bị sunset và cung cấp thông tin migration.

### 5.4. Quy tắc xử lý giá trị chưa biết

Với enum hoặc field mở rộng, client có thể:

- Hiển thị trạng thái “khác/không xác định” thay vì crash.
- Bỏ qua field không ảnh hưởng tới tính đúng đắn.
- Từ chối thao tác nhạy cảm nếu giá trị không hiểu làm thay đổi quyền hoặc trạng thái tài chính.

Không dùng tolerant reader một cách mù quáng. Bỏ qua field mới có thể khiến client bỏ qua điều kiện quan trọng. Quy tắc phải theo semantics: có thể bỏ qua metadata phụ, nhưng không được bỏ qua một trạng thái nghiệp vụ quyết định việc thanh toán, giao hàng hoặc quyền truy cập.

## 6. Tương thích database và migration theo giai đoạn

Trong rollout, nhiều phiên bản ứng dụng có thể dùng chung database. Cách an toàn thường là expand-contract.

### 6.1. Expand

- Thêm cột nullable, bảng hoặc index mới.
- Giữ field cũ để phiên bản trước vẫn hoạt động.
- Tránh rename/drop ngay trong release đầu.
- Kiểm tra lock, thời gian DDL và tác động replication.

### 6.2. Migrate/backfill

- Deploy code có thể đọc cấu trúc cũ và mới.
- Backfill theo batch, có checkpoint và idempotency.
- Đối chiếu số lượng record, checksum và invariant nghiệp vụ.
- Theo dõi replication lag, lock và lỗi.

### 6.3. Contract

Chỉ xóa cấu trúc cũ sau khi:

- Không còn app/worker/consumer cần field cũ.
- Mọi region đã chuyển sang phiên bản hỗ trợ schema mới.
- Client cũ hết support window hoặc có adapter.
- Rollback window kết thúc và quyết định giữ release mới được phê duyệt.
- Dữ liệu đã được backfill và đối chiếu.

Ví dụ:

```sql
-- Release đầu: chỉ thêm field mới, giữ field cũ
ALTER TABLE orders
ADD COLUMN currency_code CHAR(3) NULL;

-- Backfill theo batch sau khi xác định nguồn dữ liệu đúng
UPDATE orders
SET currency_code = 'VND'
WHERE currency_code IS NULL;

-- Chỉ trong một release contract sau này, khi không còn consumer cũ:
-- ALTER TABLE orders DROP COLUMN legacy_currency;
```

Lệnh backfill chỉ hợp lệ nếu mọi record thiếu currency thực sự dùng VND. Không gán giá trị mặc định để làm hết NULL khi chưa xác minh dữ liệu nguồn.

## 7. Tương thích event, message và worker

Queue/event bus thường làm compatibility window dài hơn API request-response vì message có thể tồn tại trong queue, retry hoặc dead-letter.

Các câu hỏi cần trả lời:

- Producer mới có phát schema mà consumer cũ đọc được không?
- Consumer mới có xử lý message cũ còn trong queue không?
- Có message được retry sau nhiều ngày không?
- Dead-letter queue có thể replay sau khi phiên bản cũ đã hết hỗ trợ không?
- Worker chạy dài có thể giữ code cũ sau khi API server đã nâng cấp không?
- Event mới có thay đổi semantics, ordering hoặc idempotency key không?

### 7.1. Version hóa event

Ví dụ event có version rõ:

```json
{
  "event_type": "OrderPaid",
  "schema_version": 2,
  "event_id": "evt-1001",
  "data": {
    "order_id": "order-1001",
    "amount": 90000,
    "currency": "VND"
  }
}
```

Consumer nên khai báo các schema version hỗ trợ và cách xử lý khi gặp version chưa biết. Nếu v2 đổi semantics của field, không chỉ thêm `schema_version` rồi kỳ vọng consumer cũ tự hiểu.

### 7.2. Queue retention kéo dài compatibility window

Nếu queue giữ message 7 ngày và dead-letter có thể replay trong 30 ngày, consumer mới cần hỗ trợ message cũ trong thời gian tương ứng hoặc phải có quy trình chuyển đổi/replay. Ngừng hỗ trợ consumer cũ không có nghĩa có thể xóa parser cũ ngay nếu message cũ vẫn còn được phép xử lý.

## 8. Tương thích client mobile, desktop và thiết bị offline

Client không cập nhật đồng thời như backend. Người dùng có thể:

- Không mở ứng dụng trong nhiều tuần.
- Tắt cập nhật tự động.
- Dùng thiết bị cũ không còn hỗ trợ phiên bản mới.
- Đi qua mạng không ổn định hoặc proxy giữ cache.
- Có nhiều thiết bị cùng một tài khoản.

Vì vậy, support window cần dựa trên phân bố phiên bản đang hoạt động, không chỉ ngày phát hành app mới.

### 8.1. Telemetry phiên bản client

Thu thập tối thiểu:

- Phiên bản app và build number.
- OS/device class nếu cần để đánh giá hỗ trợ.
- Số user/device active theo phiên bản.
- API version đang gọi.
- Lỗi tương thích, update failure và crash rate.
- Thời điểm hoạt động gần nhất theo chính sách retention.

Không thu thập định danh thiết bị hoặc dữ liệu cá nhân vượt quá mục đích. Dùng aggregate và pseudonymous ID khi phù hợp.

### 8.2. Minimum supported version

Ứng dụng có thể đặt minimum supported version (phiên bản tối thiểu được hỗ trợ). Khi client thấp hơn ngưỡng:

1. Hiển thị thông báo phiên bản không còn được hỗ trợ.
2. Cung cấp đường dẫn cập nhật hoặc hướng dẫn nâng cấp.
3. Nếu có thể, vẫn cho phép luồng an toàn như xem dữ liệu hoặc tải bản cập nhật.
4. Từ chối các thao tác không còn an toàn bằng lỗi có mã và thông tin rõ.
5. Không làm mất dữ liệu local chưa đồng bộ; cần có quy trình backup/sync trước khi chặn.

Với thiết bị offline, server chỉ có thể thực thi minimum version khi thiết bị kết nối lại. Phải xác định thời gian grace và cách xử lý dữ liệu local được tạo bằng phiên bản cũ.

## 9. Định nghĩa vòng đời: Current, Deprecated, End of Support và End of Life

Các trạng thái vòng đời cần được phân biệt:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Current | Phiên bản hiện hành, được khuyến nghị | Nhận tính năng và hỗ trợ theo chính sách |
| Supported | Phiên bản cũ vẫn nằm trong phạm vi hỗ trợ | Nhận bản vá/giúp đỡ theo cam kết; có thể không nhận tính năng mới |
| Deprecated | Đã thông báo sẽ ngừng hỗ trợ hoặc ngừng sử dụng | Khuyến nghị chuyển đổi, theo dõi adoption và chuẩn bị sunset |
| End of Support (EOS) | Hết thời gian hỗ trợ đã cam kết | Không còn cam kết sửa lỗi/hỗ trợ thông thường; cần nêu rõ ngoại lệ bảo mật nếu có |
| End of Life (EOL) | Phiên bản/dịch vụ đã kết thúc vòng đời | Có thể bị vô hiệu hóa, gỡ bỏ hoặc không còn hoạt động |

EOS và EOL đôi khi được tổ chức dùng như từ đồng nghĩa. Trong chính sách nội bộ, hãy định nghĩa rõ để khách hàng biết sau mốc nào không còn hỗ trợ, sau mốc nào endpoint hoặc binary thực sự bị ngừng.

### 9.1. Chính sách hỗ trợ theo các thế hệ N, N-1 và N-2

Một tổ chức có thể quy định số thế hệ được hỗ trợ thay vì chỉ nói “hỗ trợ phiên bản cũ”:

| Thế hệ | Trạng thái ví dụ | Mức hỗ trợ |
| --- | --- | --- |
| N | Current | Tính năng mới, sửa lỗi và bản vá bảo mật |
| N-1 | Supported maintenance | Sửa lỗi quan trọng và bản vá bảo mật |
| N-2 | Deprecated | Chỉ hỗ trợ chuyển đổi hoặc ngoại lệ có thời hạn |
| N-3 trở xuống | EOS/EOL | Không còn hỗ trợ thông thường; có thể bị chặn theo lịch |

Đây là một policy mẫu, không phải quy tắc chung. Một SDK công khai có thể cần hỗ trợ nhiều major version hơn; một ứng dụng nội bộ có thể chỉ hỗ trợ N và N-1. Phải xác định riêng theo sản phẩm, API, client và mức độ rủi ro. Không suy ra rằng N-1 của server tương thích với N-1 của client nếu hai thành phần có lịch phát hành khác nhau.

### 9.2. Deprecation không phải tắt ngay

Một API có thể được đánh dấu deprecated nhưng vẫn hoạt động trong thời gian thông báo. Trong giai đoạn này:

- Tài liệu chỉ rõ API/field thay thế.
- Log/metric đo client còn sử dụng.
- Client mới được hướng dẫn dùng API mới.
- Có thông báo theo kênh phù hợp với khách hàng.
- Có ngày EOS/Sunset và người chịu trách nhiệm.
- Có quy trình ngoại lệ cho khách hàng chưa thể chuyển đổi.

Có thể dùng response header `Deprecation` hoặc `Sunset` khi phù hợp với giao thức và chính sách API; đồng thời cung cấp tài liệu migration. Header không thay thế thông báo trực tiếp hoặc hợp đồng hỗ trợ.

## 10. Điều kiện kết thúc hỗ trợ phiên bản cũ

Không nên kết thúc hỗ trợ chỉ vì đã phát hành phiên bản mới hoặc vì tỷ lệ sử dụng cũ “có vẻ thấp”. Cần có tiêu chí đo được và người phê duyệt.

### 10.1. Điều kiện kỹ thuật

- Phiên bản thay thế đã được phát hành và vận hành ổn định.
- Tất cả API/SDK/agent/consumer liên quan có đường nâng cấp được hỗ trợ.
- Schema, event và config không còn yêu cầu phiên bản cũ.
- Migration/backfill hoàn tất và dữ liệu được đối chiếu.
- Không còn job, token, session, cache hoặc message cần parser cũ.
- Rollback window kết thúc hoặc có phương án rollback tương thích khác.
- Monitoring xác nhận phiên bản cũ không còn hoạt động hoặc nằm dưới ngưỡng đã duyệt.

### 10.2. Điều kiện sản phẩm và khách hàng

- Đã thông báo theo thời hạn trong hợp đồng/chính sách.
- Tài liệu nâng cấp, SDK và hướng dẫn khắc phục đã sẵn sàng.
- Khách hàng/tenant quan trọng đã được liên hệ hoặc có kế hoạch xử lý riêng.
- Support và account team biết mốc EOS/EOL.
- Có chính sách cho khách hàng không thể nâng cấp vì thiết bị, tích hợp hoặc ràng buộc pháp lý.
- Có đường liên hệ để xin ngoại lệ và thời hạn ngoại lệ rõ ràng.

### 10.3. Điều kiện bảo mật và tuân thủ

Phiên bản cũ có lỗ hổng nghiêm trọng, runtime hết vòng đời hoặc không còn đáp ứng yêu cầu compliance có thể cần rút ngắn support window. Tuy nhiên, phải đánh giá:

- Có thể backport bản vá không?
- Có thể disable một chức năng rủi ro bằng ops/release flag không?
- Có thể chặn endpoint cụ thể thay vì tắt toàn bộ client không?
- Có nghĩa vụ thông báo hoặc thời gian chuyển đổi bắt buộc không?
- Có cách bảo toàn dữ liệu local và giao dịch đang xử lý không?

Trường hợp có nguy cơ bảo mật nghiêm trọng, tổ chức có thể cần hành động khẩn cấp theo incident policy. Quyết định phải ghi rõ rủi ro, phạm vi, ngoại lệ và cách hỗ trợ người dùng bị ảnh hưởng.

## 11. Đặt ngưỡng sử dụng và thời gian quan sát trước EOS

Một chính sách có thể yêu cầu:

- Tỷ lệ request từ phiên bản cũ dưới ngưỡng trong một số cửa sổ liên tiếp.
- Không còn tenant quan trọng hoặc workflow cốt lõi chỉ hoạt động trên phiên bản cũ.
- Không có giao dịch đang xử lý hoặc message cũ cần consumer cũ.
- Tất cả region đã triển khai adapter/API mới.
- Client update adoption đạt mục tiêu và số thiết bị offline đã được đánh giá.

Ví dụ policy:

```yaml
versionLifecycle:
  product: orders-api
  version: "v2"
  replacementVersion: "v3"
  lifecycle:
    status: deprecated
    announcedAt: "2026-11-01"
    endOfSupportAt: "2027-02-01"
    endOfLifeAt: "2027-03-01"
  retirementGates:
    oldVersionRequestShareBelowPercent: 0.1
    consecutiveObservationDays: 14
    criticalTenantsRemaining: 0
    oldQueueMessagesRemaining: 0
    migrationVerified: true
    rollbackWindowClosed: true
  exceptions:
    requireOwner: true
    requireExpiryDate: true
```

Schema trên chỉ minh họa cách ghi chính sách. Ngưỡng 0,1%, 14 ngày và ngày lịch không phải khuyến nghị chung. Với API thanh toán, một request cũ dù rất hiếm vẫn có thể quan trọng; với client offline, request share hiện tại có thể bằng 0 nhưng thiết bị vẫn sẽ quay lại sau nhiều tháng.

### 11.1. Dùng cả số tuyệt đối và tỷ lệ

Tỷ lệ 0,01% có thể tương ứng hàng nghìn request mỗi ngày ở hệ thống lớn. Vì vậy, cần theo dõi:

- Request count tuyệt đối theo version.
- User/device/tenant còn hoạt động.
- Số lỗi và giao dịch nghiệp vụ.
- Số khách hàng quan trọng chưa migrate.
- Số message/job/token còn phụ thuộc version cũ.

Ngưỡng EOS cần gắn với mức rủi ro, không chỉ một phần trăm tổng hợp.

## 12. Quy trình deprecate và kết thúc hỗ trợ

### Giai đoạn A — Công bố deprecation

1. Xác định phiên bản/API/SDK bị ảnh hưởng.
2. Ghi ngày thông báo, EOS và EOL dự kiến.
3. Công bố phiên bản thay thế và migration guide.
4. Gửi thông báo qua kênh phù hợp với hợp đồng và phân khúc khách hàng.
5. Gắn owner, support contact và quy trình xin ngoại lệ.

### Giai đoạn B — Đo adoption và hỗ trợ chuyển đổi

1. Thu metric theo version, user, tenant và region.
2. Theo dõi update failure và lỗi tương thích.
3. Hỗ trợ SDK/client migration và contract test.
4. Kiểm tra các tenant/device offline hoặc tích hợp đặc thù.
5. Xử lý ngoại lệ có thời hạn, không kéo dài vô hạn.

### Giai đoạn C — Chuẩn bị EOS

1. Xác nhận migration/schema/event đã hoàn tất.
2. Xác nhận không còn consumer/job/message phụ thuộc.
3. Kiểm tra rollback window và artifact cũ.
4. Chạy thử policy từ chối client cũ trong staging hoặc cohort nội bộ.
5. Chuẩn bị dashboard, alert và support runbook.

### Giai đoạn D — Ngừng hỗ trợ

1. Chuyển trạng thái version sang EOS theo lịch đã công bố.
2. Dừng nhận yêu cầu hỗ trợ thông thường theo policy.
3. Nếu cần, từ chối request từ version cũ bằng lỗi rõ và hướng dẫn nâng cấp.
4. Theo dõi lỗi, khách hàng còn sót và tác động dữ liệu.
5. Giữ audit, tài liệu và artifact theo retention.

### Giai đoạn E — End of Life

1. Xác nhận không còn traffic hoặc thiết bị được phép sử dụng.
2. Gỡ endpoint/adapter/feature path cũ.
3. Xóa code, schema và config cũ trong release riêng.
4. Thu hồi credential, certificate và quyền cũ theo kế hoạch.
5. Xác minh không còn consumer hoặc dependency ẩn.
6. Đóng lifecycle record và lưu bằng chứng.

EOS và EOL nên là các quyết định có thể kiểm toán, không phải thay đổi âm thầm trong cấu hình.

## 13. Triển khai policy minimum version trên API

Một API gateway hoặc service có thể kiểm tra version client trước khi cho phép thao tác. Ví dụ logic:

```typescript
function enforceMinimumClientVersion(request) {
  const clientVersion = parseVersion(request.headers["x-client-version"]);
  const minimum = policy.minimumSupportedVersion;

  if (!clientVersion) {
    return rejectWithUpgradeRequired("CLIENT_VERSION_REQUIRED");
  }

  if (compareVersions(clientVersion, minimum) < 0) {
    return rejectWithUpgradeRequired("CLIENT_VERSION_UNSUPPORTED");
  }

  return continueRequest();
}
```

Đây là pseudocode, không phải implementation đầy đủ. Trong production:

- Không tin header version như bằng chứng bảo mật; client có thể giả mạo.
- Dùng version để chọn contract/compatibility policy, không dùng để cấp quyền.
- Có ngoại lệ cho health check, update endpoint hoặc luồng cứu hộ cần thiết.
- Trả lỗi có mã ổn định, tài liệu và hướng dẫn cập nhật.
- Không chặn các giao dịch đang xử lý giữa chừng.
- Có metric để đo số request bị từ chối theo version/tenant.
- Nếu client không gửi version, xử lý theo policy tương thích rõ ràng thay vì suy đoán.

Với client cũ không thể cập nhật ngay, có thể duy trì adapter ở gateway trong thời gian giới hạn. Adapter cần được theo dõi và có kế hoạch loại bỏ.

## 14. Tương thích Kubernetes và công cụ triển khai

Trong Kubernetes, cần xem xét nhiều lớp version:

- Kubernetes API version trong manifest.
- Version của control plane và node components.
- Version của Helm chart, operator và CRD.
- Container image và runtime dependency.
- API giữa service trong cluster.

Một manifest có thể còn chạy trên cluster hiện tại nhưng dùng API đã deprecated hoặc bị loại bỏ ở phiên bản Kubernetes tương lai. Cần kiểm tra API deprecation trước khi nâng cấp cluster, cập nhật manifest/CRD/operator theo thứ tự tương thích và tham khảo chính sách version skew của phiên bản Kubernetes đang vận hành.

### 14.1. Giữ metadata phiên bản trong workload

Ví dụ Deployment ghi nhận release và contract:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        app.kubernetes.io/name: orders-api
        app.kubernetes.io/version: "3.2.0"
      annotations:
        delivery.example.com/release-id: "orders-api-3.2.0-prod"
        delivery.example.com/api-contract: "v2,v3"
        delivery.example.com/db-schema-min: "18"
        delivery.example.com/db-schema-max: "19"
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
```

Các annotation là metadata nội bộ để truy vết, không tự enforce compatibility. Pipeline hoặc policy controller cần kiểm tra chúng với ma trận hỗ trợ. Label version cũng cần tuân thủ quy tắc label của Kubernetes.

## 15. Tình huống thực tế

### Tình huống A — Mobile client cập nhật chậm

Backend v4 đã triển khai, nhưng 8% thiết bị vẫn dùng client v2 do người dùng ít mở ứng dụng. Client v2 gọi API v2 và vẫn tạo đơn hàng.

**Đánh giá:** Không nên xóa API v2 chỉ vì backend v4 đã rollout xong. Kiểm tra request/device activity, thông báo deprecation, hỗ trợ adapter hoặc API v2 trong compatibility window, rồi đặt điều kiện EOS theo adoption và nghĩa vụ hỗ trợ.

### Tình huống B — Worker cũ còn message trong queue

Producer mới phát event schema v3, nhưng queue còn message v2 và một worker cũ chỉ đọc v2.

**Đánh giá:** Consumer mới cần đọc được v2 trong thời gian message cũ còn tồn tại hoặc phải chuyển đổi/replay queue có kiểm soát. Không kết thúc hỗ trợ parser v2 chỉ dựa trên version worker đang chạy.

### Tình huống C — Database contract quá sớm

App v3 đã chạy ở 70% region. Migration xóa cột mà App v2 cần, trong khi 30% region còn lại chưa rollout.

**Đánh giá:** Đây là lỗi thứ tự phát hành. Phải dừng wave, đánh giá khả năng khôi phục schema và giữ tương thích. Contract migration chỉ thực hiện sau khi toàn bộ region, worker và rollback window không còn cần cột cũ.

### Tình huống D — Phiên bản cũ có lỗ hổng nghiêm trọng

Một client cũ vẫn hoạt động nhưng runtime có lỗ hổng đang bị khai thác. Một số thiết bị không thể nâng cấp trong vài tuần.

**Đánh giá:** Cần incident/security policy để giảm thời gian hỗ trợ: có thể chặn endpoint rủi ro, giới hạn quyền, bắt buộc cập nhật khi thiết bị online hoặc tắt tính năng dễ bị khai thác. Phải đánh giá tác động tới dữ liệu local, hợp đồng và người dùng; không kéo dài phiên bản dễ bị khai thác chỉ vì adoption chưa đạt.

## 16. Bài thực hành: xác định ngày kết thúc hỗ trợ API cũ

### Bối cảnh

Một nền tảng SaaS có API v1 và v2. API v2 đã phục vụ 95% request. Còn lại 5% request từ 40 tenant, trong đó 5 tenant có tích hợp quan trọng. Queue giữ message cũ tối đa 14 ngày và một số client desktop có thể offline 45 ngày. Rollback window của backend là 7 ngày. Chính sách hợp đồng yêu cầu thông báo trước 60 ngày.

### Nhiệm vụ

1. Xác định các thành phần kéo dài compatibility window.
2. Phân biệt deprecation, EOS và EOL cho API v1.
3. Đề xuất cách làm việc với 5 tenant tích hợp quan trọng.
4. Xác định khi nào có thể dừng parser message v1.
5. Đặt metric và điều kiện cho phép từ chối request API v1.
6. Nêu cách xử lý client desktop offline 45 ngày.
7. Xác định dữ liệu và artifact cần giữ cho rollback.

### Gợi ý lời giải

Thông báo hợp đồng 60 ngày và client offline 45 ngày là hai giới hạn quan trọng; queue message cũ cần được xử lý ít nhất theo retention 14 ngày hoặc có cơ chế chuyển đổi. Không nên kết thúc API v1 chỉ vì request share đã giảm còn 5%. Cần liên hệ tenant tích hợp, cung cấp adapter/migration guide, theo dõi request theo tenant và chốt ngoại lệ có ngày hết hạn.

Có thể đánh dấu v1 deprecated và công bố ngày EOS sau thời hạn thông báo. Chỉ từ chối request khi đã kiểm tra các tenant/clients còn lại, có đường nâng cấp và ngoại lệ được xử lý. Parser message v1 chỉ được gỡ sau khi queue, retry và dead-letter không còn message v1 hoặc có quy trình replay/transform. Client offline cần nhận thông báo/cơ chế cập nhật khi kết nối lại và không bị mất dữ liệu local. Giữ artifact/config/schema tương thích trong rollback window.

## 17. Checklist trước khi kết thúc hỗ trợ phiên bản cũ

### Compatibility

- [ ] Ma trận client-server, app-database và producer-consumer đã được cập nhật.
- [ ] Backward/forward compatibility được kiểm thử với các phiên bản còn hỗ trợ.
- [ ] Không còn session/token/cache/job/message cần phiên bản cũ.
- [ ] Schema và dữ liệu đã migrate/backfill, invariant được xác minh.
- [ ] Tất cả region/cluster/worker đã chuyển khỏi contract cũ.

### Adoption và khách hàng

- [ ] Metric request/user/device/tenant theo version đã được kiểm tra.
- [ ] Thiết bị offline và khách hàng tích hợp đặc thù đã được đánh giá.
- [ ] Thông báo EOS/deprecation đáp ứng hợp đồng/chính sách.
- [ ] Migration guide, SDK và support runbook sẵn sàng.
- [ ] Ngoại lệ có owner, lý do và expiry date.

### Recovery và security

- [ ] Rollback window đã kết thúc hoặc có kế hoạch tương thích.
- [ ] Artifact/config cũ được giữ theo retention cần thiết.
- [ ] Forward-fix/data recovery được xác định nếu không thể rollback.
- [ ] Lỗ hổng bảo mật và yêu cầu compliance đã được xử lý.
- [ ] Có metric/alert cho request bị từ chối và client cũ còn hoạt động.

### Quyết định EOS/EOL

- [ ] EOS và EOL được định nghĩa riêng trong chính sách.
- [ ] Có người phê duyệt và ngày hiệu lực.
- [ ] Có kế hoạch chặn request, gỡ adapter và thu hồi credential.
- [ ] Có audit record và bằng chứng không còn dependency ẩn.

## Ghi nhớ

Khoảng tương thích phải bao phủ thời gian các client, service, worker, region, message và dữ liệu cũ còn có thể xuất hiện. Backward compatibility giúp thành phần mới làm việc với thành phần cũ; forward compatibility giúp thành phần cũ xử lý đầu vào mới trong giới hạn được thiết kế. Ma trận tương thích phải được kiểm thử, không chỉ ghi trên tài liệu.

Chỉ kết thúc hỗ trợ phiên bản cũ khi adoption, dữ liệu, queue, session, region, rollback và nghĩa vụ khách hàng đều đạt điều kiện. Phân biệt rõ deprecation, End of Support và End of Life; thông báo trước, đo mức sử dụng thực tế và có phương án cho thiết bị offline hoặc tích hợp đặc thù. Kết thúc hỗ trợ là một quyết định kỹ thuật và sản phẩm có bằng chứng, không đơn thuần là xóa code cũ.
