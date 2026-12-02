# Khác biệt giữa triển khai dịch vụ độc lập và triển khai cần phối hợp

Trong hệ thống gồm nhiều dịch vụ, một thay đổi ở một thành phần có thể ảnh hưởng đến các thành phần khác thông qua API, database, message, sự kiện hoặc cấu hình dùng chung. Có dịch vụ có thể triển khai và phát hành riêng mà không cần chờ các dịch vụ còn lại. Có thay đổi lại đòi hỏi nhiều thành phần cùng hỗ trợ một hợp đồng mới hoặc phải chuyển đổi theo thứ tự xác định.

**Triển khai dịch vụ độc lập** cho phép một service thay phiên bản trong khi các service phụ thuộc vẫn tiếp tục hoạt động với phiên bản hiện tại. **Triển khai cần phối hợp** là cách đưa thay đổi qua nhiều thành phần theo một kế hoạch chung vì các phiên bản hoặc dữ liệu phải tương thích trong một giai đoạn chuyển tiếp.

Mục tiêu kiến trúc tốt là tăng khả năng triển khai độc lập bằng hợp đồng ổn định và thay đổi tương thích ngược. Khi có thay đổi phá vỡ hợp đồng, đội ngũ cần lập kế hoạch phối hợp rõ ràng, xác định thứ tự, cửa sổ tương thích, điều kiện dừng và cách phục hồi. Không nên giả định một hệ thống phân tán có thể cập nhật mọi dịch vụ như một giao dịch nguyên tử.

## 1. Triển khai độc lập và triển khai phối hợp là gì?

Một dịch vụ có thể triển khai độc lập khi phiên bản mới vẫn tương tác đúng với những phiên bản phụ thuộc đang tồn tại trong môi trường. Điều này thường đạt được khi API, schema dữ liệu, message contract và hành vi vận hành có tính tương thích trong thời gian chuyển đổi.

Ví dụ, Orders API bổ sung một trường tùy chọn trong response mà client cũ có thể bỏ qua. Service có thể được triển khai trước; các client chưa cập nhật vẫn đọc được những trường cũ. Sau đó client mới được phát hành khi phù hợp.

Triển khai cần phối hợp xuất hiện khi thay đổi yêu cầu nhiều thành phần chuyển đổi cùng nhau hoặc theo thứ tự ràng buộc. Ví dụ, service A bắt đầu gửi một loại message mới mà consumer B chưa thể phân tích. Nếu A phát message ngay khi B chưa được cập nhật, consumer có thể từ chối message hoặc đưa vào dead-letter queue. Đội ngũ phải triển khai consumer hỗ trợ định dạng mới trước, sau đó mới bật producer phát định dạng đó.

| Khía cạnh | Triển khai độc lập | Triển khai cần phối hợp |
|---|---|---|
| Phạm vi | Một service hoặc một thành phần | Nhiều service, schema hoặc client |
| Điều kiện chính | Hợp đồng tương thích với các phiên bản đang chạy | Có thứ tự hoặc điểm chuyển đổi chung |
| Thời gian | Có thể chọn lịch riêng theo service | Cần đồng bộ cửa sổ hoặc checkpoint |
| Rủi ro | Chủ yếu trong phạm vi service và hợp đồng của nó | Có thể lan qua nhiều dependency |
| Phục hồi | Thường rollback service riêng nếu dữ liệu tương thích | Cần xét trạng thái của toàn bộ nhóm thành phần |
| Bằng chứng | Contract test và kiểm tra service | Kiểm thử tích hợp liên thành phần và xác minh chuỗi chuyển đổi |

Triển khai độc lập không có nghĩa service không có dependency. Nó có nghĩa các dependency được quản lý qua hợp đồng đủ ổn định để mỗi bên thay đổi theo nhịp riêng. Ngược lại, triển khai phối hợp không nhất thiết yêu cầu deploy mọi service trong cùng một giây; thường đó là một chuỗi bước có thứ tự và có thể tồn tại giai đoạn chạy song song.

## 2. Xác định dependency và hợp đồng giữa các thành phần

Trước khi chọn cách triển khai, cần biết service nào gọi service nào, ai tạo dữ liệu và ai tiêu thụ dữ liệu. Một dependency graph giúp nhìn ra các quan hệ có thể bị ảnh hưởng.

Các loại hợp đồng phổ biến:

- **API contract:** endpoint, method, header, request/response schema, mã lỗi, semantics và giới hạn.
- **Database contract:** bảng, cột, kiểu dữ liệu, constraint, index, transaction và quyền truy cập.
- **Message/event contract:** tên event, schema, version, key, ordering, delivery semantics và acknowledgement.
- **Configuration contract:** tên biến, ý nghĩa giá trị, default, secret reference và quy tắc ưu tiên.
- **Operational contract:** health endpoint, timeout, retry, rate limit, shutdown, capacity và SLO.
- **Identity/security contract:** token claim, scope, certificate, role và trust relationship.

Dependency graph có thể mô tả luồng đơn giản:

~~~mermaid
flowchart LR
    W["Web client"] --> O["Orders API"]
    O --> P["Payment service"]
    O --> Q["Message broker"]
    Q --> I["Inventory consumer"]
    O --> D[("Orders database")]
    P --> PD[("Payment database")]
~~~

Sơ đồ này cho thấy Orders API phụ thuộc Payment service, broker và database; Inventory consumer phụ thuộc message contract do producer phát. Một thay đổi ở API có thể ảnh hưởng web client, trong khi thay đổi event có thể ảnh hưởng consumer chưa được triển khai cùng đợt.

Với mỗi dependency, ghi nhận:

- Thành phần cung cấp và thành phần tiêu thụ hợp đồng.
- Phiên bản hiện tại và các phiên bản còn được hỗ trợ.
- Hướng thay đổi: thêm, sửa, loại bỏ hay thay đổi ý nghĩa.
- Khả năng tương thích giữa producer và consumer cũ/mới.
- Người sở hữu hợp đồng và quy trình thông báo thay đổi.
- Cách kiểm thử, giám sát và phục hồi khi không tương thích.

Đừng chỉ dựa vào sơ đồ gọi API trực tiếp. Một thay đổi có thể lan qua event, scheduled job, báo cáo, data pipeline, mobile client cũ hoặc tích hợp của đối tác mà đội triển khai không kiểm soát trực tiếp.

## 3. Tương thích ngược và tương thích tiến

Trong giai đoạn rollout, nhiều phiên bản có thể cùng tồn tại. Hợp đồng cần được đánh giá theo cả hai hướng:

- **Backward compatibility (tương thích ngược):** phiên bản mới vẫn hỗ trợ client, producer, consumer hoặc dữ liệu cũ.
- **Forward compatibility (tương thích tiến):** thành phần cũ có thể xử lý một phần dữ liệu hoặc message được tạo theo phiên bản mới, trong phạm vi được thiết kế.

Ví dụ, khi response API có thêm một trường tùy chọn, client cũ thường vẫn hoạt động nếu bỏ qua trường không nhận diện. Nhưng nếu API đổi tên trường bắt buộc hoặc thay kiểu dữ liệu, client cũ có thể lỗi.

Với message schema, consumer nên bỏ qua trường không biết nếu định dạng và serializer cho phép; producer nên thêm trường mới theo cách optional hoặc có default phù hợp. Tuy nhiên, việc xóa trường, đổi ý nghĩa trường hoặc thay enum có thể phá vỡ consumer cũ.

Ma trận tương thích cần xét cả hai phiên bản ở hai phía:

| Producer / Consumer | Consumer cũ | Consumer mới |
|---|---|---|
| Producer cũ | Cặp phiên bản hiện tại | Consumer mới có đọc được dữ liệu cũ không? |
| Producer mới | Consumer cũ có đọc được dữ liệu mới không? | Cặp phiên bản mới |

Đối với API, có thể lập ma trận tương tự giữa client và server. Không chỉ kiểm tra “mới gọi mới”; trong rolling deployment cần kiểm tra cả client cũ gọi server mới và client mới gọi server cũ nếu routing có thể tạo ra hai trường hợp đó.

Tương thích không chỉ là cú pháp. Một API có thể giữ nguyên schema nhưng thay ý nghĩa trường, thứ tự ưu tiên hoặc cách xử lý lỗi. Những thay đổi ngữ nghĩa như vậy vẫn có thể phá vỡ client.

## 4. Khi nào service có thể triển khai độc lập?

Một thay đổi thường có thể triển khai riêng khi đáp ứng các điều kiện sau:

- Hợp đồng công khai vẫn tương thích với phiên bản phụ thuộc đang chạy.
- Không yêu cầu thay đổi schema theo cách làm phiên bản cũ không đọc hoặc ghi được.
- Message mới vẫn có thể được consumer hiện tại bỏ qua hoặc xử lý an toàn.
- Cấu hình mới có default phù hợp và không buộc service khác phải đổi cùng lúc.
- Service có thể khởi động, đạt readiness và phục vụ request mà không cần trạng thái mới ở dependency.
- Có thể rollback service mà không làm hỏng dữ liệu hoặc message đã tạo.
- Có contract test, integration test và telemetry đủ để phát hiện sai lệch.
- Thay đổi không dựa vào một shared library hoặc runtime contract buộc mọi consumer nâng cấp cùng lúc.

Ví dụ, thêm metric nội bộ, tối ưu truy vấn không đổi kết quả, thêm trường response optional hoặc sửa lỗi chỉ nằm trong service thường có thể triển khai độc lập nếu các điều kiện trên được kiểm chứng.

Tuy nhiên, service có thể độc lập ở lớp deploy nhưng vẫn cần phối hợp release. Ví dụ, API đã hỗ trợ trường mới nhưng giao diện chỉ nên hiển thị tính năng sau khi backend và cấu hình đã sẵn sàng. Tách deploy khỏi release giúp đưa backend trước, kiểm tra rồi mới bật hành vi cho người dùng.

## 5. Khi nào cần phối hợp triển khai?

Cần lập kế hoạch phối hợp khi một thay đổi phá vỡ hoặc thay đổi đồng thời hợp đồng giữa nhiều thành phần.

Các tình huống thường gặp:

- Đổi tên hoặc xóa field API đang được client hoặc service khác sử dụng.
- Thay đổi kiểu dữ liệu, semantics hoặc mã lỗi mà consumer phụ thuộc.
- Đổi schema database khiến phiên bản cũ không thể chạy cùng phiên bản mới.
- Đổi message format mà consumer cũ không thể đọc.
- Thay đổi authentication claim, token audience, certificate hoặc permission cần nhiều service cùng cập nhật.
- Chuyển từ một provider sang provider khác với khác biệt về semantics.
- Thay đổi protocol hoặc runtime mà nhiều thành phần phải nâng cấp đồng bộ.
- Thay đổi shared database hoặc shared library được nhiều service dùng trực tiếp.

Phối hợp không nhất thiết là dừng toàn bộ hệ thống rồi deploy cùng lúc. Có thể chia thành nhiều giai đoạn tương thích: mở rộng schema, triển khai consumer hỗ trợ cả cũ và mới, chuyển producer, xác minh rồi mới loại bỏ phần cũ.

Chỉ nên dùng lockstep deployment khi không thể tạo cửa sổ tương thích một cách an toàn hoặc khi có ràng buộc kỹ thuật thực sự buộc các thành phần thay đổi đồng thời. Lockstep làm tăng phụ thuộc lịch phát hành và khiến một thành phần chậm có thể chặn toàn bộ nhóm.

## 6. Thay đổi API: triển khai provider và consumer theo thứ tự

Với API, một nguyên tắc thường an toàn là mở rộng khả năng của provider trước, sau đó mới chuyển consumer sang sử dụng khả năng mới.

Ví dụ, Orders API cần trường `deliveryZone` từ Customer API:

1. Customer API bổ sung trường mới theo dạng optional, vẫn giữ trường cũ.
2. Deploy Customer API và xác minh cả client cũ lẫn mới đều đọc được response.
3. Deploy Orders API có khả năng đọc trường mới nhưng vẫn xử lý được khi trường chưa có.
4. Bật cấu hình để Orders API sử dụng trường mới sau khi kiểm tra dữ liệu.
5. Theo dõi các client và consumer còn dùng trường cũ.
6. Chỉ loại bỏ trường cũ trong một release sau khi hết thời gian hỗ trợ và đã xác minh không còn consumer.

Nếu consumer được deploy trước, nó cần xử lý response cũ trong thời gian provider chưa được cập nhật. Nếu provider được deploy trước, nó cần giữ response cũ để consumer chưa cập nhật tiếp tục hoạt động. Điều quan trọng là cả hai chiều trong giai đoạn chuyển tiếp đều có hợp đồng hợp lệ.

Với thay đổi phá vỡ, có thể dùng API versioning như `/v1` và `/v2`, header version hoặc một cơ chế tương đương. Versioning giúp duy trì hai hợp đồng, nhưng làm tăng chi phí hỗ trợ, kiểm thử, telemetry và thời gian loại bỏ phiên bản cũ. Cần có chính sách deprecation, thời hạn hỗ trợ và cách nhận diện client còn sử dụng version cũ.

## 7. Thay đổi database: expand-and-contract

Database thường là điểm phối hợp khó nhất vì nhiều phiên bản ứng dụng cùng đọc và ghi một schema dùng chung. Một migration phá vỡ có thể khiến phiên bản cũ lỗi ngay cả khi code cũ chưa được thay thế.

Chiến lược expand-and-contract chia thay đổi thành các bước tương thích:

1. **Expand:** thêm cột, bảng, index hoặc cấu trúc mới mà phiên bản hiện tại vẫn hoạt động được.
2. **Deploy compatibility code:** phát hành ứng dụng hiểu được cả cấu trúc cũ và mới.
3. **Backfill:** chuyển dữ liệu cũ sang cấu trúc mới theo từng đợt, có thể tiếp tục và kiểm tra được.
4. **Switch:** chuyển đọc/ghi sang cấu trúc mới bằng cấu hình hoặc release có kiểm soát.
5. **Verify:** xác nhận mọi instance, job và consumer đã dùng cấu trúc mới; đối soát dữ liệu.
6. **Contract:** loại bỏ cột, bảng hoặc đường đọc cũ trong một lần thay đổi sau, khi không còn phiên bản nào phụ thuộc.

Ví dụ, đổi `full_name` thành `display_name` không nên xóa cột cũ ngay. Có thể thêm `display_name`, cập nhật code ghi cả hai trường trong giai đoạn chuyển tiếp, backfill dữ liệu, chuyển đọc sang trường mới rồi mới ngừng ghi và xóa trường cũ sau khi xác nhận.

Cần kiểm tra transaction, lock, thời gian migration, replication lag và ảnh hưởng đến tải production. Migration lớn có thể cần chạy riêng như một job có checkpoint thay vì nằm trong startup của mọi replica. Không để nhiều instance đồng thời chạy cùng một migration nếu công cụ không bảo đảm locking và idempotency.

## 8. Thay đổi message và event: consumer thường cần sẵn sàng trước producer

Với kiến trúc event-driven, producer và consumer có thể deploy ở thời điểm khác nhau và queue có thể giữ message cũ trong thời gian dài. Vì vậy, schema message phải tương thích với cả message đang tồn tại và message mới.

Một trình tự thường an toàn:

1. Cập nhật consumer để chấp nhận cả schema cũ và schema mới.
2. Deploy consumer mới và xác minh xử lý được message đang tồn tại.
3. Cập nhật producer để phát schema mới hoặc thêm field mới.
4. Theo dõi lỗi parse, dead-letter, retry và consumer lag.
5. Chỉ ngừng hỗ trợ schema cũ sau khi message cũ đã hết vòng đời và mọi consumer được xác minh.

Consumer-first là quy tắc hữu ích khi consumer mới có thể đọc cả định dạng cũ và mới. Nếu producer phát định dạng mới trước, consumer cũ có thể không đọc được message. Tuy nhiên, thứ tự chính xác phụ thuộc semantics của broker, retention, replay và khả năng tương thích của schema registry.

Cần lưu ý:

- Message đã nằm trong queue có thể được xử lý nhiều giờ hoặc nhiều ngày sau khi producer đã đổi version.
- Replay từ event store có thể phát lại dữ liệu cũ hơn nhiều so với retention của queue.
- Consumer có thể xử lý message theo thứ tự khác nhau hoặc giao lại message.
- Đổi tên event hoặc thay ý nghĩa field có thể ảnh hưởng đến data pipeline và hệ thống phân tích.
- Schema compatibility trong registry không thay thế kiểm thử logic nghiệp vụ.

Nên gắn schema version hoặc event type rõ ràng, giữ consumer tolerant trong phạm vi hợp lý và có kiểm thử với fixture của các version cũ còn được hỗ trợ.

## 9. Phối hợp cấu hình, identity và bảo mật

Một thay đổi có thể yêu cầu đồng bộ nhiều thành phần dù API và database không đổi. Ví dụ, đổi issuer của token, audience, signing key hoặc certificate có thể khiến service gọi nhau thất bại nếu một bên chuyển trước bên kia.

Với key/certificate rotation, thường cần một khoảng chấp nhận đồng thời:

1. Cập nhật consumer để tin cậy key/certificate mới nhưng vẫn chấp nhận key cũ.
2. Triển khai cấu hình trust mới đến các thành phần cần xác minh.
3. Chuyển issuer hoặc producer sang ký bằng key mới.
4. Theo dõi xác thực thành công và các client còn dùng key cũ.
5. Chỉ loại bỏ key cũ sau khi token, certificate và phiên làm việc cũ hết hạn hoặc được thu hồi theo chính sách.

Không thu hồi key cũ ngay khi issuer bắt đầu dùng key mới nếu còn token hợp lệ được ký bằng key cũ. Ngược lại, không giữ key cũ vô thời hạn; cần thời hạn, owner, audit và xác nhận việc loại bỏ.

Tương tự, khi đổi tên biến môi trường hoặc secret reference, có thể hỗ trợ cả tên cũ và mới trong một giai đoạn. Đừng cập nhật service producer cấu hình trước khi consumer đã có khả năng đọc giá trị mới.

## 10. Lập thứ tự triển khai từ dependency graph

Khi nhiều thành phần cần phối hợp, hãy xây dựng thứ tự dựa trên chiều phụ thuộc và khả năng tương thích.

Một phương pháp:

1. Liệt kê service, client, worker, database và hệ thống ngoài liên quan.
2. Vẽ dependency graph và xác định ai cung cấp hợp đồng, ai tiêu thụ.
3. Đánh dấu thay đổi tương thích và thay đổi phá vỡ.
4. Xác định thành phần cần được mở rộng khả năng trước.
5. Chọn thứ tự triển khai để mọi cặp phiên bản trong giai đoạn overlap vẫn tương thích.
6. Đặt checkpoint kiểm tra sau mỗi nhóm.
7. Chỉ contract hoặc xóa hỗ trợ cũ khi mọi consumer đã chuyển và bằng chứng đủ.

Ví dụ với thay đổi event:

~~~mermaid
flowchart TD
    A["Xác định schema event mới"] --> B["Deploy consumer tương thích cũ và mới"]
    B --> C["Kiểm tra queue, replay và dead-letter"]
    C --> D["Deploy producer phát schema mới"]
    D --> E["Theo dõi consumer và đối soát"]
    E --> F{"Không còn consumer phụ thuộc schema cũ?"}
    F -- "Chưa" --> G["Giữ hỗ trợ schema cũ"]
    F -- "Rồi" --> H["Loại bỏ schema cũ theo kế hoạch"]
~~~

Không phải mọi graph đều có một thứ tự tuyến tính. Có thể có nhiều nhánh triển khai độc lập chạy song song, sau đó hội tụ tại một checkpoint. Nhưng nếu hai thành phần có dependency vòng hoặc cùng thay đổi hợp đồng, cần xác định một cửa sổ tương thích hoặc một bước trung gian để phá vòng phụ thuộc.

## 11. Lockstep deployment và giới hạn của cập nhật đồng thời

Lockstep deployment là cách yêu cầu một nhóm thành phần được nâng cấp như một đơn vị phát hành. Nó có thể cần thiết khi các thành phần có giao thức nội bộ không tương thích và không thể hỗ trợ hai phiên bản cùng lúc.

Ưu điểm:

- Giảm thời gian tồn tại của trạng thái version skew.
- Hữu ích khi thay đổi protocol hoặc shared runtime không thể tương thích.
- Có thể đơn giản hóa kiểm thử cho một tập thành phần nhỏ, được kiểm soát.

Hạn chế:

- Một service chưa sẵn sàng có thể chặn toàn bộ đợt phát hành.
- Cửa sổ triển khai và phục hồi phức tạp hơn.
- Nhiều nhóm phải đồng bộ lịch, owner và phê duyệt.
- Rollback cần đưa toàn bộ nhóm về một tổ hợp phiên bản tương thích.
- Khó áp dụng nếu client ngoài hoặc mobile app không thể nâng cấp đồng thời.

Ngay cả khi dùng lockstep, các thao tác triển khai phân tán vẫn có thể thất bại một phần. Một node có thể đã cập nhật trong khi node khác chưa cập nhật; một service có thể khởi động lại chậm hoặc mất kết nối. Vì vậy, cần trạng thái trung gian an toàn, checkpoint và khả năng tiếp tục hoặc phục hồi. Không coi việc “chạy cùng pipeline” là bằng chứng các thành phần được cập nhật nguyên tử.

## 12. Kiểm thử tương thích trước khi phối hợp phát hành

Kiểm thử cần bao phủ các tổ hợp phiên bản có thể tồn tại trong giai đoạn rollout, không chỉ tổ hợp cuối cùng.

Các loại kiểm tra hữu ích:

- **Consumer-driven contract test:** consumer mô tả hợp đồng mà nó cần; provider xác minh đáp ứng hợp đồng đó.
- **Provider contract test:** kiểm tra provider giữ đúng schema và semantics đã công bố.
- **Compatibility matrix test:** chạy các tổ hợp producer/consumer cũ và mới.
- **Schema migration test:** kiểm tra migration trên dữ liệu đại diện, bao gồm dữ liệu cũ và trường hợp biên.
- **Replay test:** consumer mới xử lý được message lịch sử còn trong retention hoặc event store.
- **Rolling overlap test:** mô phỏng nhiều replica của hai version cùng chạy và cùng truy cập dữ liệu.
- **Rollback compatibility test:** xác minh phiên bản cũ vẫn chạy sau khi schema đã expand hoặc dữ liệu mới đã được ghi.
- **Security compatibility test:** xác minh token, certificate và policy trong giai đoạn chuyển đổi.

Một ma trận kiểm thử đơn giản:

| Tổ hợp | Câu hỏi |
|---|---|
| Client cũ → API mới | API mới còn hỗ trợ contract cũ không? |
| Client mới → API cũ | Client có fallback khi field hoặc endpoint mới chưa có không? |
| Producer cũ → Consumer mới | Consumer mới đọc được message cũ không? |
| Producer mới → Consumer cũ | Consumer cũ có bỏ qua field mới hoặc xử lý an toàn không? |
| App cũ → Schema mới | Migration có giữ khả năng đọc/ghi của app cũ không? |
| App mới → Schema cũ | App mới có khởi động và hoạt động trước khi migration hoàn tất không? |
| Rollback app cũ → Dữ liệu đã ghi bởi app mới | App cũ có đọc được dữ liệu mới không? |

Không phải mọi tổ hợp đều cần được hỗ trợ. Nhưng những tổ hợp có thể xuất hiện trong rollout, retry, failover hoặc rollback phải được kiểm tra hoặc được loại trừ bằng cơ chế điều phối rõ ràng.

## 13. Rollback trong hệ thống nhiều dịch vụ

Rollback một service riêng chỉ an toàn nếu phiên bản cũ tương thích với API, schema, message và dữ liệu hiện tại. Nếu service khác đã bắt đầu dùng hợp đồng mới, rollback provider có thể làm consumer mới thất bại.

Trước khi rollback, cần xác định:

- Service nào đã được cập nhật và service nào vẫn ở phiên bản cũ?
- Producer đã phát message theo schema mới chưa?
- Consumer đã ghi dữ liệu theo format mới chưa?
- Database migration có tương thích ngược không?
- Client mới có gọi endpoint hoặc gửi field mà server cũ không hiểu không?
- Secret, certificate hoặc token policy đã chuyển đổi chưa?
- Có side effect ngoài hệ thống đã xảy ra không?

Có thể cần rollback theo thứ tự ngược với rollout, nhưng không phải lúc nào cũng vậy. Nếu migration đã expand và giữ tương thích, có thể rollback code trước mà không rollback schema. Nếu producer đã phát message mới, cần giữ consumer tương thích hoặc chuyển producer về định dạng cũ trước khi hạ consumer. Nếu dữ liệu không thể đảo ngược, forward-fix có thể an toàn hơn.

Nên phân biệt rollback artifact, rollback routing, rollback config và rollback data. Mỗi lớp có cơ chế, giới hạn và bằng chứng phục hồi riêng. Không chạy migration ngược tự động chỉ vì pipeline triển khai thất bại.

## 14. Ví dụ: thay đổi hợp đồng giữa Orders và Inventory

Giả sử Orders API hiện phát event `OrderCreated` với trường `productId`. Inventory consumer dùng trường đó để giữ hàng. Phiên bản mới muốn đổi sang `sku` và thêm `warehouseId`.

Nếu producer mới phát event chỉ có `sku`, consumer cũ sẽ không biết cách giữ hàng. Có thể phối hợp theo các bước:

1. **Mở rộng consumer:** Inventory consumer được cập nhật để hiểu cả `productId` và `sku`, đồng thời hỗ trợ trường `warehouseId` nếu có.
2. **Deploy consumer mới:** triển khai trước và xác minh nó xử lý được event cũ trong queue, replay và event mới ở chế độ thử.
3. **Mở rộng producer:** Orders API phát cả `productId` và `sku`, thêm `warehouseId` theo schema tương thích.
4. **Xác minh:** theo dõi consumer error, dead-letter, reservation correctness và đối soát order/inventory.
5. **Chuyển nguồn chuẩn:** khi mọi consumer đã dùng `sku`, đánh dấu `productId` là deprecated.
6. **Loại bỏ trường cũ:** chỉ sau khi không còn consumer, replay hoặc tích hợp nào cần `productId`.

Nếu có mobile app, data warehouse hoặc đối tác ngoài cũng tiêu thụ event, phải đưa họ vào dependency graph. Việc Inventory consumer mới hoạt động không chứng minh mọi consumer đều đã chuyển.

Nếu phát hiện lỗi sau bước producer phát schema mới, có thể tạm chuyển producer về dạng event tương thích cũ trong khi giữ consumer mới. Không nên rollback consumer về phiên bản cũ nếu queue đã chứa event chỉ có schema mới.

## 15. Release gate và điều phối nhiều thành phần

Một đợt phối hợp nên có release gate ở từng checkpoint thay vì chỉ một bước “all green” cuối cùng.

**Trước khi bắt đầu:**

- Dependency graph và owner của từng hợp đồng đã được xác định.
- Ma trận tương thích cũ/mới được ghi lại.
- Artifact, digest, config revision và migration plan đã cố định.
- Test matrix bao phủ các tổ hợp có thể xuất hiện.
- Capacity, thời gian triển khai, cửa sổ quan sát và người trực đã sẵn sàng.

**Trong quá trình:**

- Chỉ chuyển bước khi thành phần trước đạt readiness và contract check.
- Theo dõi traffic, error, latency, queue lag và dữ liệu theo version.
- Ghi nhận thành phần nào đã cập nhật, version nào còn hoạt động.
- Giữ hỗ trợ hợp đồng cũ trong toàn bộ cửa sổ tương thích.
- Dừng nếu phát hiện producer/consumer mismatch hoặc dữ liệu sai.

**Sau khi chuyển đổi:**

- Xác minh mọi service và client mục tiêu đã dùng hợp đồng mới.
- Đối soát dữ liệu, message backlog và các tác vụ còn tồn.
- Kiểm tra không còn traffic hoặc consumer phụ thuộc hợp đồng cũ.
- Chỉ thực hiện contract step sau khi có bằng chứng và owner xác nhận.
- Cập nhật release record, dependency map và thời hạn loại bỏ version cũ.

Nếu một thành phần chậm hơn kế hoạch, cần giữ trạng thái tương thích hiện tại hoặc tạm dừng phần thay đổi phụ thuộc. Không ép thành phần còn lại chuyển sang contract mới khi consumer chưa sẵn sàng.

## 16. Checklist chọn triển khai độc lập hay phối hợp

Trước khi chốt kế hoạch, hãy xác nhận:

- [ ] Đã liệt kê service, client, worker, database và hệ thống ngoài bị ảnh hưởng.
- [ ] Dependency graph thể hiện producer, consumer và hướng dữ liệu.
- [ ] API, schema, message, config và security contract được xác định.
- [ ] Đã kiểm tra backward và forward compatibility cần thiết.
- [ ] Các tổ hợp version cũ/mới có thể tồn tại trong rollout được kiểm thử.
- [ ] Thay đổi additive có thể triển khai riêng mà không phá consumer hiện tại.
- [ ] Breaking change có kế hoạch versioning hoặc expand-and-contract.
- [ ] Thứ tự provider/consumer, producer/consumer và migration được xác định.
- [ ] Queue, replay, mobile client cũ và tích hợp ngoài đã được tính đến.
- [ ] Rollback được đánh giá với schema, message và dữ liệu đã ghi.
- [ ] Release gate, checkpoint, owner và điều kiện dừng được ghi rõ.
- [ ] Chỉ loại bỏ contract cũ khi đã chứng minh không còn consumer phụ thuộc.
- [ ] Sau triển khai đã xác minh hành vi liên thành phần và đối soát dữ liệu.

Triển khai độc lập là kết quả của hợp đồng ổn định và khả năng tương thích trong thời gian version overlap. Khi một thay đổi phá vỡ hợp đồng, đội ngũ cần phối hợp theo dependency graph, chuẩn bị phiên bản trung gian và chuyển đổi theo thứ tự có thể kiểm chứng. Dù dùng cách nào, hệ thống phải duy trì trạng thái an toàn trong lúc các thành phần chưa đồng bộ, có bằng chứng cho từng checkpoint và có phương án phục hồi phù hợp với dữ liệu đã phát sinh.

