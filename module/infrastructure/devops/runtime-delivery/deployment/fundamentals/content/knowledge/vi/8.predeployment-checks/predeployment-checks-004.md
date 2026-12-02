# Đánh giá tương thích dữ liệu, API và cấu hình

Một phiên bản ứng dụng có thể được build thành công và vượt qua kiểm thử đơn vị nhưng vẫn gây lỗi khi triển khai cùng phiên bản đang chạy. Nguyên nhân thường nằm ở những hợp đồng mà ứng dụng chia sẻ với hệ thống khác: cấu trúc dữ liệu, API, thông điệp trong hàng đợi hoặc cấu hình runtime. Trong quá trình rolling deployment, phiên bản cũ và mới còn có thể chạy đồng thời. Một thay đổi chỉ hoạt động với phiên bản mới có thể làm hỏng request, job hoặc dữ liệu do phiên bản cũ tạo ra.

**Đánh giá tương thích (compatibility assessment)** là việc xác định các thành phần và phiên bản có thể cùng hoạt động an toàn trước, trong và sau một lần triển khai. Với DEVOPS_DEPLOYMENT_FUNDAMENTALS, đánh giá này giúp quyết định thứ tự migration, cách phát hành API, cách cung cấp cấu hình và thời điểm có thể loại bỏ cấu trúc cũ. Nó cũng xác định rollback có khả thi hay cần roll-forward hoặc phục hồi dữ liệu riêng.

## 1. Tương thích có nhiều chiều

Một thay đổi triển khai có thể tác động đến nhiều hợp đồng khác nhau. Cần xác định ít nhất bốn nhóm:

- **Tương thích dữ liệu:** phiên bản ứng dụng có thể đọc và ghi dữ liệu được tạo bởi phiên bản trước không? Schema, kiểu dữ liệu, constraint, index và định dạng lưu trữ có thay đổi không?
- **Tương thích API:** client và dịch vụ phụ thuộc có tiếp tục gọi được endpoint, gửi request và hiểu response của phiên bản mới không?
- **Tương thích cấu hình:** ứng dụng có hiểu các biến môi trường, tệp cấu hình, giá trị mặc định và secret reference đang được cung cấp không?
- **Tương thích thông điệp và giao thức:** producer và consumer có thể trao đổi message, event hoặc payload đã được lưu trong queue mà không mất khả năng xử lý không?

Tương thích cũng có chiều thời gian. Một thay đổi cần được đánh giá với phiên bản đang chạy, phiên bản sẽ rollout, các client chưa nâng cấp và những consumer có thể xử lý message cũ trong nhiều giờ hoặc nhiều ngày. Chỉ kiểm tra phiên bản mới chạy độc lập là chưa đủ.

## 2. Phân biệt backward compatibility và forward compatibility

Hai khái niệm này thường được dùng khi đánh giá thay đổi schema, API và message:

**Backward compatibility (tương thích ngược)** nghĩa là phiên bản mới có thể làm việc với dữ liệu hoặc đầu vào được tạo theo quy ước cũ. Ví dụ, ứng dụng mới vẫn đọc được bản ghi database chưa có giá trị ở cột vừa bổ sung.

**Forward compatibility (tương thích xuôi)** nghĩa là phiên bản cũ có thể tiếp tục xử lý dữ liệu hoặc đầu vào được tạo theo quy ước mới, trong giới hạn được thiết kế. Ví dụ, consumer cũ bỏ qua trường event mới mà nó chưa biết, thay vì từ chối toàn bộ message.

Trong rollout có nhiều phiên bản cùng tồn tại, cả hai chiều đều có thể cần thiết. Phiên bản mới thường phải đọc dữ liệu cũ; phiên bản cũ có thể phải tiếp tục hoạt động trong lúc phiên bản mới đã bắt đầu ghi dữ liệu. Mức tương thích cần đạt phụ thuộc thứ tự triển khai và cách chuyển đổi dữ liệu.

| Thay đổi | Câu hỏi về backward compatibility | Câu hỏi về forward compatibility |
|---|---|---|
| Thêm cột nullable | Code mới có đọc được hàng cũ chưa có cột không? | Code cũ có bỏ qua cột mới khi đọc/ghi không? |
| Thêm trường response API | Client mới có xử lý response từ server cũ không? | Client cũ có bỏ qua trường mới từ server mới không? |
| Thêm loại event | Consumer mới có xử lý event cũ không? | Consumer cũ có bỏ qua hoặc xử lý an toàn event mới không? |
| Đổi tên cấu hình | Bản mới có chấp nhận tên cũ trong giai đoạn chuyển tiếp không? | Bản cũ có hoạt động khi cấu hình mới được thêm vào không? |

Không nên mặc định rằng thêm trường luôn an toàn. Một client dùng parser nghiêm ngặt có thể từ chối trường response chưa biết; một database có trigger hoặc stored procedure có thể phụ thuộc vào số cột; một consumer có thể coi enum chưa biết là lỗi. Tương thích phải được xác minh bằng hợp đồng và cách triển khai thực tế.

## 3. Đánh giá tương thích dữ liệu và schema

Database schema là hợp đồng giữa ứng dụng và dữ liệu được lưu. Thay đổi schema có thể tác động đến truy vấn, ORM mapping, báo cáo, tác vụ nền, stored procedure, ETL và các dịch vụ dùng chung database.

Trước khi migration, cần xác định:

- Bảng, cột, kiểu dữ liệu, constraint, index, view, trigger hoặc procedure nào thay đổi?
- Phiên bản ứng dụng cũ và mới truy cập các đối tượng đó theo cách nào?
- Dữ liệu hiện có có giá trị null, trùng lặp hoặc định dạng không đúng giả định mới không?
- Thay đổi có yêu cầu backfill hoặc chuyển đổi dữ liệu đang tồn tại không?
- Migration có khóa bảng, tạo tải I/O lớn hoặc làm tăng thời gian truy vấn không?
- Các consumer ngoài ứng dụng chính có đang đọc schema này không?
- Nếu rollout bị dừng giữa chừng, migration có thể tiếp tục an toàn hay cần bước khôi phục riêng?

### Những thay đổi thường ít rủi ro hơn

Một số thay đổi có thể giữ tương thích nếu được thiết kế cẩn thận:

- Thêm cột nullable mà code cũ không phụ thuộc vào số lượng cột cố định.
- Thêm bảng hoặc index không làm thay đổi kết quả truy vấn hiện có.
- Thêm trường tùy chọn với giá trị mặc định phù hợp và logic đọc có thể xử lý dữ liệu cũ.
- Mở rộng giới hạn kiểu dữ liệu mà không làm thay đổi cách diễn giải giá trị.

Tuy nhiên, các thay đổi này vẫn cần kiểm tra constraint, trigger, truy vấn `SELECT *`, ORM mapping và consumer dùng chung. Ví dụ, thêm cột `NOT NULL` không có default có thể thất bại khi bảng đã có dữ liệu; thêm index lớn có thể làm tăng tải hoặc khóa tùy database và phương pháp tạo index.

### Những thay đổi có nguy cơ phá vỡ tương thích

Các thao tác sau cần kế hoạch chuyển tiếp rõ ràng:

- Xóa hoặc đổi tên cột, bảng, endpoint hay trường message.
- Đổi kiểu dữ liệu hoặc đơn vị đo, ví dụ từ số nguyên sang chuỗi hoặc từ giây sang mili giây.
- Thay đổi ý nghĩa của giá trị hiện có mà không chuyển đổi dữ liệu.
- Thêm constraint bắt buộc khi dữ liệu cũ chưa đáp ứng.
- Đổi cách mã hóa, chuẩn hóa hoặc phân vùng dữ liệu.
- Thu hẹp tập giá trị hợp lệ của enum hoặc trạng thái nghiệp vụ.

Một thay đổi có thể giữ nguyên tên trường nhưng vẫn phá vỡ tương thích nếu ý nghĩa của trường đổi. Ví dụ, trước đây `amount` được lưu bằng đơn vị đồng, phiên bản mới diễn giải cùng giá trị là nghìn đồng. Schema vẫn hợp lệ nhưng kết quả nghiệp vụ sai. Vì vậy, đánh giá cần xem cả ngữ nghĩa dữ liệu, không chỉ cấu trúc.

## 4. Dùng chiến lược expand–migrate–contract

Với thay đổi schema có khả năng phá vỡ tương thích, nên chia thành nhiều giai đoạn để phiên bản cũ và mới cùng hoạt động an toàn trong cửa sổ rollout.

```mermaid
flowchart LR
    A[Expand schema] --> B[Deploy code compatible with old and new]
    B --> C[Backfill or migrate data]
    C --> D[Switch reads and writes]
    D --> E[Verify no old consumers remain]
    E --> F[Contract old schema]
```

**Expand:** thêm cấu trúc mới mà không xóa cấu trúc cũ. Ví dụ, thêm cột `delivery_status` nullable trong khi vẫn giữ `status`.

**Deploy code tương thích:** phát hành phiên bản có thể đọc cấu trúc cũ và mới. Trong giai đoạn chuyển tiếp, code có thể ghi đồng thời hai trường hoặc duy trì một quy tắc ánh xạ rõ ràng.

**Migrate/backfill:** chuyển dữ liệu cũ sang cấu trúc mới theo batch có giới hạn. Backfill nên có thể tiếp tục sau khi bị gián đoạn, có checkpoint và không tạo bản ghi trùng khi chạy lại.

**Switch:** chuyển việc đọc và ghi chính sang cấu trúc mới. Theo dõi lỗi, số lượng bản ghi chưa chuyển, dữ liệu lệch giữa hai trường và các consumer còn sử dụng cấu trúc cũ.

**Contract:** chỉ xóa cột hoặc đường xử lý cũ sau khi xác nhận mọi phiên bản, job, báo cáo và consumer không còn phụ thuộc. Bước này thường diễn ra ở một release sau, khi cửa sổ rollback về phiên bản cũ đã kết thúc.

Không nên gộp cả expand và contract vào cùng một lần deploy nếu phiên bản cũ còn có thể chạy. Nếu rollback về code cũ sau khi cột cũ đã bị xóa, ứng dụng có thể không khởi động hoặc truy vấn thất bại.

## 5. Kiểm tra tương thích API và hợp đồng client

API là hợp đồng giữa provider và consumer. Provider có thể là backend service; consumer có thể là web/mobile app, đối tác, worker hoặc dịch vụ nội bộ khác. Trước khi phát hành, cần kiểm tra cả request, response, lỗi, xác thực và ngữ nghĩa nghiệp vụ.

Các thay đổi cần xem xét:

**Endpoint và method:** đổi path, HTTP method hoặc cách định tuyến có thể làm client cũ không còn truy cập được.

**Request schema:** đổi tên trường, kiểu dữ liệu, chuyển trường tùy chọn thành bắt buộc hoặc thêm enum mới có thể khiến client cũ gửi request không hợp lệ.

**Response schema:** xóa trường, đổi kiểu, đổi cấu trúc lồng nhau hoặc thay đổi cách biểu diễn null có thể làm client không phân tích được response.

**Mã trạng thái và lỗi:** thay đổi từ `404` sang `403`, từ lỗi đồng bộ sang xử lý bất đồng bộ hoặc thay đổi error code có thể phá vỡ logic retry và xử lý lỗi của consumer.

**Ngữ nghĩa:** cùng một request nhưng kết quả, thứ tự, đơn vị đo, quy tắc phân trang hoặc tính idempotent thay đổi vẫn là thay đổi hợp đồng dù schema không đổi.

**Xác thực và quyền:** thay đổi scope, audience, token claim hoặc cách kiểm tra quyền có thể khiến client không truy cập được dù endpoint vẫn tồn tại.

Những thay đổi API thường an toàn hơn khi bổ sung trường tùy chọn, giữ nguyên ý nghĩa trường cũ và để consumer bỏ qua dữ liệu chưa biết. Nhưng điều này chỉ đúng khi client và framework thực sự cho phép bỏ qua trường mới. Với thay đổi không tương thích, có thể dùng versioned endpoint, content negotiation hoặc giai đoạn deprecation có thông báo và thời hạn rõ ràng.

### Consumer-driven contract testing

Contract test kiểm tra rằng provider đáp ứng những kỳ vọng mà consumer phụ thuộc. Consumer mô tả request và response mà nó cần; provider chạy kiểm thử để xác minh hợp đồng trước khi release. Cách này giúp phát hiện việc provider vô tình xóa trường hoặc thay đổi hành vi mà test nội bộ của provider không nhận ra.

Nên bao gồm các consumer quan trọng: ứng dụng web, mobile app còn được hỗ trợ, dịch vụ nội bộ, đối tác và worker nền. Mobile app có thể được nâng cấp chậm hơn backend nhiều tuần; do đó, kiểm tra chỉ với phiên bản client mới nhất có thể bỏ sót lỗi tương thích.

## 6. Tương thích thông điệp và dữ liệu bất đồng bộ

Hàng đợi và event stream tạo ra một loại hợp đồng khác: producer ghi message ở một thời điểm, consumer có thể xử lý message đó sau nhiều phút hoặc nhiều ngày. Trong khoảng thời gian này, schema và code consumer có thể đã thay đổi.

Trước khi thay đổi message schema, cần xác định:

- Producer cũ và mới có thể cùng ghi message trong rollout không?
- Consumer cũ và mới có thể đọc message từ cả hai producer không?
- Message tồn đọng trong queue có thể còn dùng schema cũ trong bao lâu?
- Consumer có bỏ qua field không biết và xử lý giá trị mặc định đúng không?
- Việc đổi enum, field bắt buộc hoặc encoding có làm message cũ bị dead-letter không?
- Có thể replay message sau khi nâng cấp consumer không?

Một cách an toàn là bổ sung field tùy chọn, giữ cách diễn giải cũ và triển khai consumer có khả năng đọc cả hai dạng trước khi producer bắt đầu ghi dạng mới. Chỉ xóa field cũ sau khi queue backlog, dead-letter queue và các producer/consumer liên quan đã được xử lý.

Với schema registry, cần chọn compatibility mode phù hợp với cách rollout và khả năng tương thích của serializer/deserializer. Cấu hình backward, forward hoặc full compatibility có thể kiểm soát một số thay đổi schema, nhưng không thay thế kiểm thử ngữ nghĩa nghiệp vụ hoặc kiểm tra consumer thực tế.

## 7. Đánh giá tương thích cấu hình

Cấu hình cũng là một hợp đồng giữa pipeline, nền tảng và ứng dụng. Một phiên bản mới có thể yêu cầu biến môi trường mới, đổi tên key, thay đổi kiểu dữ liệu hoặc đổi giá trị mặc định. Nếu cấu hình không được cập nhật cùng lúc hoặc không tương thích với phiên bản cũ, ứng dụng có thể khởi động thất bại hoặc hoạt động sai.

Các câu hỏi cần trả lời:

- Key cấu hình mới có bắt buộc không? Nếu thiếu thì ứng dụng có default an toàn không?
- Key cũ có còn được hỗ trợ trong giai đoạn chuyển tiếp không?
- Kiểu dữ liệu và đơn vị có thay đổi không, ví dụ `TIMEOUT=30` là giây hay mili giây?
- Giá trị hợp lệ, giới hạn min/max và định dạng có được validate không?
- Secret reference có đúng tên, đúng môi trường, đúng quyền và còn hiệu lực không?
- Cấu hình được nạp lúc khởi động hay có thể reload? Thay đổi có yêu cầu restart không?
- Phiên bản cũ và mới chạy đồng thời có thể dùng chung một bộ cấu hình không?

Khi đổi tên key, có thể hỗ trợ cả key mới và cũ trong một giai đoạn. Ứng dụng ưu tiên key mới, phát cảnh báo khi key cũ được dùng và loại bỏ hỗ trợ key cũ ở release sau khi đã xác nhận mọi môi trường được cập nhật.

Không nên thay đổi default một cách âm thầm nếu nó ảnh hưởng đến bảo mật hoặc hành vi nghiệp vụ. Ví dụ, đổi `TLS_REQUIRED` từ `false` sang `true` có thể làm ứng dụng cũ không kết nối được đến endpoint chưa cấu hình TLS. Thay đổi default cần được ghi rõ trong release note và kiểm tra với cấu hình thực tế.

## 8. Ma trận tương thích trong quá trình rollout

Trong rolling deployment, nhiều phiên bản có thể cùng chạy. Một ma trận giúp xác định cặp phiên bản cần kiểm thử:

| Thành phần | Phiên bản cũ | Phiên bản mới | Điều cần xác minh |
|---|---|---|---|
| Application code | 3.3.x | 3.4.0 | Hai phiên bản có thể cùng chạy trong thời gian rollout không? |
| Database schema | Schema N | Schema N+1 | Code cũ có hoạt động với N+1 và code mới có đọc dữ liệu N không? |
| API provider | API v1 | API v1 có mở rộng | Client cũ có tiếp tục gửi request và đọc response không? |
| Message producer | Event v1 | Event v1 có field mới | Consumer cũ có xử lý được event mới không? |
| Configuration | Key cũ | Key mới và key cũ | Cả hai phiên bản có thể dùng cấu hình trong giai đoạn chuyển tiếp không? |

Không phải mọi tổ hợp đều cần được hỗ trợ vô thời hạn. Cần xác định rõ các tổ hợp tồn tại trong cửa sổ rollout và rollback. Ví dụ, nếu code cũ chỉ hỗ trợ schema N, migration N+1 phải chờ đến khi code cũ đã được thay thế hoặc cần giữ schema N tương thích cho đến khi cửa sổ rollback kết thúc.

Một sơ đồ triển khai có thể giúp nhìn rõ thứ tự:

```mermaid
sequenceDiagram
    participant DB as Database
    participant Old as App 3.3
    participant New as App 3.4
    DB->>DB: Expand schema N+1
    Old->>DB: Continue using old fields
    New->>DB: Read old and new fields
    DB->>DB: Backfill existing records
    New->>DB: Switch to new field
    Old->>DB: Old version removed after rollout
    DB->>DB: Contract schema in later release
```

## 9. Các loại kiểm thử cần có trước khi triển khai

Đánh giá tương thích nên được chứng minh bằng kiểm thử ở nhiều cấp:

- **Schema migration test:** áp dụng migration trên bản sao dữ liệu đại diện; kiểm tra thời gian, khóa, constraint, backfill và khả năng tiếp tục sau gián đoạn.
- **Old/new application compatibility test:** chạy phiên bản cũ với schema mới và phiên bản mới với dữ liệu cũ.
- **API contract test:** xác minh provider đáp ứng hợp đồng của các consumer còn được hỗ trợ.
- **Consumer/provider integration test:** chạy luồng gọi thực tế giữa các dịch vụ, bao gồm xác thực, lỗi và timeout.
- **Message compatibility test:** kiểm tra producer/consumer cũ và mới với message mẫu, backlog và replay.
- **Configuration validation test:** kiểm tra key bắt buộc, default, kiểu dữ liệu, giá trị biên, secret reference và cấu hình của từng môi trường.
- **Rollback test:** xác minh code cũ có thể chạy với schema, API và cấu hình sau migration hay không; nếu không, kiểm tra kế hoạch roll-forward.
- **End-to-end test:** xác nhận luồng nghiệp vụ quan trọng vẫn đúng sau khi kết hợp tất cả thành phần.

Dữ liệu kiểm thử nên bao gồm bản ghi cũ, giá trị null, giá trị biên, dữ liệu không chuẩn và trường hợp hiếm gặp. Chỉ tạo dữ liệu mới theo schema mới có thể bỏ sót lỗi khi ứng dụng phải đọc dữ liệu lịch sử.

## 10. Ví dụ: nâng cấp Orders API từ 3.3 lên 3.4

Giả sử phiên bản `3.4.0` cần thay đổi trạng thái giao hàng từ trường `status` sang `delivery_status`, bổ sung trường `estimated_arrival` trong response API và đổi cấu hình `ROUTE_TIMEOUT` thành `DELIVERY_ROUTE_TIMEOUT`.

Nếu đổi tên cột, trường API và key cấu hình trong một lần phát hành, phiên bản `3.3.x` đang chạy có thể lỗi ngay khi schema hoặc cấu hình thay đổi. Client cũ cũng có thể không hiểu response mới. Nhóm nên chia thay đổi thành các bước:

1. Thêm cột `delivery_status` nullable; giữ nguyên `status` để code 3.3 tiếp tục hoạt động.
2. Phát hành code 3.4 có thể đọc cả hai cột và hỗ trợ cả key cấu hình cũ lẫn mới. Khi key mới có mặt, ứng dụng ưu tiên key mới; nếu chỉ có key cũ, ứng dụng phát cảnh báo.
3. Backfill dữ liệu từ `status` sang `delivery_status` theo batch, ghi nhận số hàng đã chuyển và có thể chạy lại an toàn.
4. Bổ sung `estimated_arrival` như trường response tùy chọn; xác minh client cũ bỏ qua trường chưa biết hoặc giữ API version riêng nếu client không hỗ trợ.
5. Chạy contract test, kiểm thử dữ liệu lịch sử và kiểm thử cả code 3.3 với schema đã expand.
6. Rollout 3.4 theo nhóm nhỏ, quan sát lỗi truy vấn, response contract và tỷ lệ xử lý đơn.
7. Sau khi mọi instance và consumer đã chuyển, cửa sổ rollback về 3.3 đã kết thúc và dữ liệu được xác minh, mới lên kế hoạch release sau để xóa `status` và key cấu hình cũ.

Nếu rollout 3.4 phải rollback trước bước contract, code 3.3 vẫn có thể dùng cột `status`. Nếu đã xóa cột cũ, rollback sẽ không còn an toàn. Đây là lý do bước contract nên tách khỏi lần rollout ban đầu.

## 11. Quyết định tiếp tục, trì hoãn hoặc thay đổi kế hoạch

Kết quả đánh giá tương thích cần dẫn đến quyết định rõ ràng. Có thể phân loại như sau:

| Kết quả | Ví dụ | Hành động |
|---|---|---|
| Compatible | Thêm trường tùy chọn; code cũ và mới đều xử lý được | Có thể tiếp tục theo rollout plan |
| Compatible with transition | Cần dual-read/dual-write hoặc hỗ trợ key cũ trong một thời gian | Tiếp tục theo từng giai đoạn và theo dõi thời hạn chuyển tiếp |
| Breaking but schedulable | Xóa API cũ hoặc cột cũ sau khi consumer đã chuyển | Chia thành release riêng, có deprecation window và xác nhận consumer |
| Incompatible or unknown | Code cũ không đọc được schema mới; chưa biết client nào dùng endpoint | Dừng rollout, thu thập bằng chứng hoặc thiết kế lại thứ tự thay đổi |

Nếu phát hiện thay đổi phá vỡ tương thích, các lựa chọn gồm giữ cấu trúc cũ lâu hơn, thêm lớp chuyển đổi, version API, triển khai consumer trước producer, trì hoãn migration hoặc chuẩn bị roll-forward. Không nên dựa vào rollback như giải pháp mặc định khi dữ liệu đã bị biến đổi không thể đảo ngược.

## 12. Checklist đánh giá tương thích trước release

Trước khi cho phép rollout, người phụ trách cần xác nhận:

- Đã liệt kê các producer, consumer, client và job phụ thuộc vào schema/API/config/message bị thay đổi.
- Đã xác định backward và forward compatibility cần thiết trong cửa sổ rollout và rollback.
- Migration giữ tương thích với phiên bản đang chạy hoặc đã có thứ tự chuyển đổi được phê duyệt.
- Dữ liệu lịch sử, giá trị null, giá trị biên và message tồn đọng đã được kiểm thử.
- API contract test bao phủ các client còn được hỗ trợ và hành vi lỗi quan trọng.
- Cấu hình mới có schema, default, validation và kế hoạch chuyển tiếp cho key cũ.
- Consumer và producer có thể cùng hoạt động trong giai đoạn nâng cấp.
- Backfill có checkpoint, giới hạn tải và khả năng chạy lại an toàn.
- Có tiêu chí xác minh dữ liệu sau migration và quan sát lỗi tương thích sau rollout.
- Rollback hoặc roll-forward đã được đánh giá dựa trên trạng thái schema và dữ liệu thực tế.
- Bước loại bỏ cấu trúc cũ có điều kiện hoàn tất riêng, không diễn ra trước khi hết phụ thuộc.

Đánh giá tương thích dữ liệu, API và cấu hình giúp nhóm nhìn thấy những hợp đồng mà một lần triển khai có thể làm thay đổi. Khi các hợp đồng được kiểm thử với phiên bản cũ, phiên bản mới và consumer thực tế, nhóm có thể sắp xếp migration và rollout theo thứ tự an toàn, giữ khả năng phục hồi và tránh biến một thay đổi nhỏ thành gián đoạn trên toàn hệ thống.
