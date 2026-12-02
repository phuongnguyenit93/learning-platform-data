# Kiểm thử tích hợp với dữ liệu và phụ thuộc đại diện

Một ứng dụng có thể vượt qua unit test nhưng vẫn lỗi khi triển khai vì cách các thành phần phối hợp trong môi trường thật khác với giả định của từng module. API có thể kết nối sai database, worker không đọc được message do producer phát, migration không tương thích với dữ liệu đang tồn tại hoặc service phụ thuộc phản hồi chậm hơn timeout được cấu hình. Kiểm thử tích hợp giúp phát hiện những lỗi này trước khi chúng ảnh hưởng tới người dùng.

Một bài kiểm thử tích hợp có giá trị cần dùng **dữ liệu đại diện** và **phụ thuộc đại diện**. Dữ liệu cần thể hiện cấu trúc, phân bố, trạng thái và các trường hợp biên có ý nghĩa nghiệp vụ. Dependency cần phản ánh đúng giao thức, schema, hành vi lỗi và giới hạn vận hành của thành phần mà ứng dụng giao tiếp. Chỉ dựng một database rỗng hoặc mock mọi API bên ngoài thường không đủ để đánh giá khả năng triển khai.

## 1. Kiểm thử tích hợp xác minh điều gì?

Kiểm thử tích hợp kiểm tra tương tác giữa hai hoặc nhiều thành phần có ranh giới rõ ràng. Trong bối cảnh triển khai, nó giúp xác nhận artifact và cấu hình có thể làm việc với các dịch vụ, dữ liệu và hạ tầng mà ứng dụng cần.

Các mục tiêu thường gặp:

- Ứng dụng khởi tạo được kết nối database và thực hiện truy vấn đúng.
- Migration hoạt động trên schema và dữ liệu có hình dạng gần với môi trường đích.
- Producer phát message đúng contract và consumer xử lý được message đó.
- API gọi dependency với authentication, timeout, retry và error mapping phù hợp.
- Cache, object storage, file system hoặc search index có hành vi tương thích.
- Service xử lý đúng dữ liệu thiếu, dữ liệu lớn, trạng thái cũ và các trường hợp biên.
- Luồng nghiệp vụ qua nhiều thành phần tạo kết quả nhất quán.
- Ứng dụng phản ứng đúng khi dependency chậm, lỗi hoặc tạm thời không sẵn sàng.

Kiểm thử tích hợp không nhất thiết phải chạy toàn bộ production stack. Phạm vi nên đủ để xác minh hợp đồng và hành vi của các ranh giới quan trọng, có thể tái lập và chạy được trong pipeline.

## 2. Chọn ranh giới tích hợp cần kiểm thử

Trước khi viết test, hãy lập bản đồ các thành phần mà service phụ thuộc và các luồng dữ liệu đi qua chúng.

| Ranh giới | Điều cần xác minh | Ví dụ kiểm thử |
|---|---|---|
| Ứng dụng – database | Kết nối, schema, transaction, constraint, query và migration | Tạo đơn hàng, rollback transaction khi ghi thất bại |
| API – service khác | Endpoint, authentication, request/response, timeout và error mapping | Gọi inventory service với response thành công và lỗi |
| Producer – broker – consumer | Message schema, ordering, retry, ACK/NACK và idempotency | Phát `OrderCreated` và xác nhận worker cập nhật trạng thái |
| Ứng dụng – cache | Serialization, TTL, invalidation và cache miss | Đọc dữ liệu sau khi cập nhật nguồn chính |
| Ứng dụng – object storage | Quyền, bucket/key, metadata, upload/download và retry | Tải tài liệu lên rồi đọc lại đúng nội dung |
| Ứng dụng – identity provider | Token, issuer, audience, expiry và quyền | Request thiếu scope bị từ chối đúng cách |
| Ứng dụng – nền tảng | DNS, TLS, network policy, volume, secret và resource limit | Khởi động trong namespace với cấu hình gần production |

Ưu tiên ranh giới có rủi ro cao: dữ liệu bền vững, giao dịch, quyền truy cập, message bất đồng bộ, dependency bên ngoài và thay đổi được đưa vào release. Không nên chỉ chọn test theo số lượng service; một dependency duy nhất có thể là điểm lỗi trọng yếu của toàn hệ thống.

## 3. Dữ liệu đại diện là gì?

Dữ liệu đại diện không nhất thiết phải sao chép nguyên dữ liệu production. Nó là tập dữ liệu thể hiện được những đặc điểm có ảnh hưởng tới hành vi ứng dụng và hiệu năng.

Một bộ dữ liệu tốt nên phản ánh:

- **Cấu trúc:** quan hệ giữa bảng, khóa ngoại, kiểu dữ liệu, nullability, index và constraint.
- **Phân bố:** tỷ lệ trạng thái, kích thước bản ghi, số lượng liên kết và độ lệch giữa nhóm dữ liệu.
- **Vòng đời:** dữ liệu mới, đang xử lý, hoàn tất, bị hủy, hết hạn hoặc lưu trữ lâu dài.
- **Biên:** trường null, chuỗi dài, số lượng lớn, ngày giờ sát ranh giới và giá trị tối thiểu/tối đa.
- **Lịch sử:** bản ghi được tạo bởi phiên bản cũ, dữ liệu đã qua migration và format còn tồn tại trong backlog.
- **Tính nhất quán:** dữ liệu hợp lệ, dữ liệu có quan hệ thiếu và các sai lệch cần được phát hiện hoặc xử lý.
- **Khối lượng:** số lượng đủ để kiểm tra query, pagination, batch và thời gian migration ở quy mô dự kiến.

Một bộ fixture chỉ có một khách hàng, một đơn hàng và một trạng thái thường bỏ sót lỗi xuất hiện khi có nhiều quan hệ, dữ liệu trùng, bản ghi cũ hoặc tập dữ liệu lớn.

## 4. Tạo dữ liệu kiểm thử an toàn và có thể tái lập

Nên tạo dữ liệu bằng factory, fixture hoặc script có version control thay vì phụ thuộc vào một database dùng chung đã được chỉnh sửa thủ công.

Nguyên tắc thiết kế:

- Có ID ổn định để test có thể tham chiếu chính xác.
- Tạo dữ liệu theo thứ tự dependency, ví dụ customer trước order rồi mới tạo payment.
- Có thể chạy lại nhiều lần mà không tạo bản ghi trùng ngoài ý muốn.
- Mỗi test có namespace, tenant hoặc execution ID riêng nếu chạy song song.
- Dữ liệu có thể được dọn dẹp mà không ảnh hưởng test khác.
- Factory thể hiện rõ trường bắt buộc và giá trị mặc định.
- Có cả dữ liệu hợp lệ và dữ liệu không hợp lệ để xác minh validation.
- Lưu phiên bản fixture để biết test chạy trên bộ dữ liệu nào.

Ví dụ dữ liệu tối thiểu cho luồng đặt hàng có thể gồm khách hàng đang hoạt động, địa chỉ giao hàng, sản phẩm còn hàng, giá theo tiền tệ, một đơn hàng đang chờ thanh toán và một đơn đã hoàn tất. Bổ sung trường hợp hết hàng, khách hàng bị khóa, coupon hết hạn, đơn bị hủy và request retry để kiểm tra quy tắc nghiệp vụ.

## 5. Dùng dữ liệu production mà vẫn bảo vệ quyền riêng tư

Dữ liệu production có độ đại diện cao nhưng có thể chứa thông tin cá nhân, bí mật kinh doanh hoặc dữ liệu thanh toán. Không nên sao chép trực tiếp sang môi trường test nếu chưa có cơ sở và biện pháp bảo vệ phù hợp.

Các lựa chọn thường dùng:

- **Synthetic data:** tạo dữ liệu giả theo schema và phân bố thống kê đã biết.
- **Masked data:** thay thế hoặc loại bỏ các trường nhạy cảm trong bản sao dữ liệu.
- **Tokenized data:** thay giá trị nhận diện bằng token nhất quán khi cần giữ quan hệ giữa các bản ghi.
- **Subset có kiểm soát:** lấy một tập nhỏ đã được lọc và biến đổi theo chính sách dữ liệu.
- **Production-like generated data:** tạo dữ liệu theo phân bố, cardinality và trạng thái gần với production mà không dùng bản ghi thật.

Masking cần được kiểm tra để tránh tái nhận diện. Thay tên nhưng giữ nguyên email, số điện thoại, địa chỉ hoặc tổ hợp thuộc tính hiếm vẫn có thể làm lộ danh tính. Không đưa dữ liệu nhạy cảm vào log, test report hoặc artifact CI. Môi trường test cũng cần quyền truy cập, retention và quy trình xóa phù hợp.

## 6. Kiểm thử schema và migration trên dữ liệu đại diện

Migration có thể thành công trên database rỗng nhưng thất bại khi gặp dữ liệu thật: duplicate key, giá trị null, chuỗi dài hơn giới hạn, constraint không thỏa hoặc lock kéo dài.

Kiểm thử migration nên bao gồm:

1. Khởi tạo schema ở phiên bản trước migration.
2. Nạp fixture có dữ liệu cũ, dữ liệu biên và quan hệ thực tế.
3. Chạy migration bằng cùng công cụ và cách cấu hình dự kiến ở production.
4. Xác minh schema sau migration, index, constraint và default.
5. Đối chiếu số bản ghi, quan hệ, aggregate và invariant nghiệp vụ.
6. Chạy code mới đọc/ghi trên schema đã nâng cấp.
7. Nếu cần rollback, xác minh phiên bản cũ còn đọc được dữ liệu sau migration.
8. Đo thời gian, lock và tài nguyên với khối lượng đại diện.

Với migration lớn, cần kiểm tra batch size, checkpoint, retry và khả năng chạy lại. Một migration nhanh trên vài trăm bản ghi có thể tạo lock dài hoặc replication lag khi có hàng chục triệu bản ghi. Test trên tập dữ liệu đủ lớn giúp phát hiện rủi ro trước khi chọn cửa sổ triển khai.

## 7. Phụ thuộc đại diện: thật, container hóa hay mô phỏng?

Không phải mọi dependency đều cần dùng instance production-like. Chọn cách triển khai test theo rủi ro và độ trung thực cần thiết.

| Cách kiểm thử | Khi phù hợp | Giới hạn |
|---|---|---|
| Dependency thật trong môi trường test | Cần xác minh hành vi của nhà cung cấp hoặc dịch vụ dùng chung | Khó kiểm soát, có thể tốn chi phí và không ổn định |
| Container hóa dependency | Database, broker, cache hoặc service có image chính thức và cấu hình tái lập | Có thể khác topology, security hoặc hiệu năng production |
| Testcontainers/ephemeral service | Cần môi trường cô lập được tạo theo từng test run | Cần quản lý thời gian khởi động, image và tài nguyên runner |
| Service virtualization/mock server | Dependency bên ngoài khó truy cập hoặc cần mô phỏng lỗi có kiểm soát | Chỉ phản ánh contract/hành vi đã cấu hình, không chứng minh hệ thống thật hoạt động |
| Contract test | Cần xác minh hai bên tuân thủ schema và kỳ vọng giao tiếp | Không thay thế kiểm thử luồng tích hợp end-to-end quan trọng |

Có thể kết hợp nhiều cách. Ví dụ, dùng PostgreSQL container để kiểm tra query và migration, mock payment provider trong test nhanh, rồi chạy một bộ smoke test nhỏ với sandbox chính thức để xác minh cấu hình tích hợp.

## 8. Chọn đúng phiên bản và cấu hình dependency

Test có thể cho kết quả sai nếu dependency khác với phiên bản production. Database version, broker protocol, TLS mode, authentication mechanism hoặc feature flag có thể thay đổi hành vi.

Hãy ghi rõ:

- Image digest hoặc version của database, broker, cache và service test.
- Extension, plugin, collation, timezone và cấu hình quan trọng.
- Schema version và migration level.
- Authentication mode, TLS certificate chain và quyền của test identity.
- Timeout, retry, connection pool và giới hạn request.
- Feature flag, API version và contract version.
- Network path, DNS name và policy cần thiết.

Pin version hoặc digest cho dependency test để tránh hôm nay chạy pass, ngày mai tự đổi sang image mới. Khi production nâng cấp dependency, cập nhật test matrix để xác minh tương thích với phiên bản đích và phiên bản chuyển tiếp nếu có.

## 9. Kiểm thử tích hợp với database

Database test nên dùng cùng loại engine và phiên bản gần với môi trường đích khi hành vi SQL có ý nghĩa. SQLite in-memory có thể hữu ích cho một số test đơn giản, nhưng không thay thế PostgreSQL, MySQL hoặc SQL Server nếu ứng dụng phụ thuộc vào transaction isolation, JSON operator, collation, sequence, locking hoặc SQL dialect riêng.

Các kịch bản quan trọng:

- Mở kết nối bằng credential và TLS giống mô hình môi trường đích.
- Chạy migration từ schema hiện tại, không chỉ từ database rỗng.
- Kiểm tra transaction commit/rollback và isolation cần thiết.
- Kiểm tra unique constraint, foreign key, check constraint và default.
- Xác minh pagination, sort, filter và query plan với dữ liệu đủ lớn.
- Kiểm tra concurrent update, lock contention và deadlock handling.
- Kiểm tra pool exhaustion, timeout và reconnect sau khi database khởi động lại.
- Xác minh ứng dụng xử lý đúng lỗi constraint và lỗi kết nối.

Không nên dùng tài khoản database có quyền admin nếu production chỉ cấp quyền schema/runtime hạn chế. Test với quyền thực tế giúp phát hiện migration hoặc ứng dụng đang phụ thuộc vào quyền quá rộng.

## 10. Kiểm thử tích hợp với message broker

Với Kafka, RabbitMQ hoặc broker khác, cần xác minh cả contract và hành vi xử lý bất đồng bộ. Một producer gửi thành công không đồng nghĩa consumer đã xử lý thành công.

Các kịch bản nên có:

- Message đúng schema và message cũ còn trong backlog.
- Field optional, enum mới và dữ liệu không hợp lệ.
- Consumer restart khi đang xử lý message.
- ACK/NACK, retry, visibility timeout hoặc redelivery.
- Message trùng và idempotency.
- Ordering trong partition/queue theo semantics yêu cầu.
- Dead-letter queue và khả năng replay.
- Broker unavailable, network partition và authentication failure.
- Consumer lag tăng và khả năng phục hồi sau khi broker hoạt động lại.

Test nên xác nhận trạng thái cuối ở nơi lưu bền vững, không chỉ kiểm tra consumer log có dòng “processed”. Nếu message gây side effect, dùng dữ liệu test và idempotency key để tránh tác động thật hoặc tạo kết quả trùng.

## 11. Kiểm thử API và dependency bên ngoài

Khi service gọi API khác, cần kiểm tra hợp đồng request/response, auth, timeout, retry và cách ánh xạ lỗi. Một mock chỉ trả HTTP 200 không phản ánh đủ hành vi của dependency.

Tối thiểu nên có:

- Response thành công với payload đầy đủ và payload có field optional.
- Response thiếu field, null, enum chưa biết hoặc schema version cũ.
- HTTP 400/401/403/404/409/429/500/503 theo các trường hợp có ý nghĩa.
- Timeout, connection reset, TLS error và DNS failure.
- Rate limit cùng `Retry-After`.
- Token hết hạn, sai audience hoặc thiếu scope.
- Response chậm và payload lớn.
- Retry không tạo side effect trùng.

Với dịch vụ đối tác, nên có sandbox hoặc contract test được cập nhật theo tài liệu chính thức. Nếu dùng mock server, hãy version hóa response fixture và kiểm tra định kỳ với sandbox để tránh mock trôi xa contract thực tế.

## 12. Kiểm thử cache, object storage và search index

Các dependency lưu trữ có đặc tính khác database quan hệ:

- **Cache:** kiểm tra hit/miss, TTL, invalidation, serialization cũ/mới và hành vi khi cache unavailable.
- **Object storage:** kiểm tra upload/download, multipart, metadata, content type, quyền truy cập và retry sau timeout.
- **Search index:** kiểm tra mapping, analyzer, reindex, alias switch, eventual consistency và kết quả truy vấn.
- **Shared file system:** kiểm tra quyền, mount, atomic rename, locking và hành vi khi node thay thế.

Test nên xác minh ứng dụng có thể phục hồi khi cache mất dữ liệu, object storage tạm thời lỗi hoặc index chưa cập nhật. Không giả định mọi dependency đều có consistency giống database. Nếu hệ thống có eventual consistency, test cần chờ theo điều kiện hoặc polling có deadline thay vì sleep cố định dài.

## 13. Kiểm thử lỗi và điều kiện vận hành

Một môi trường tích hợp chỉ kiểm tra đường thành công thường bỏ sót lỗi xuất hiện trong production. Hãy chủ động đưa dependency vào trạng thái lỗi có kiểm soát.

Ví dụ fault scenario:

- Database từ chối kết nối trong thời gian ngắn rồi phục hồi.
- Broker chậm nhận message hoặc consumer bị dừng giữa xử lý.
- API đối tác trả 429 hoặc 503.
- DNS không phân giải được trong một khoảng thời gian.
- TLS certificate sai hoặc hết hạn.
- Cache timeout hoặc trả dữ liệu cũ.
- Storage trả lỗi khi upload đã bắt đầu nhưng response bị mất.
- Connection pool cạn hoặc thread pool bị nghẽn.
- Network latency, packet loss hoặc connection reset tăng.

Với mỗi tình huống, xác định kết quả mong đợi: retry có giới hạn, circuit breaker mở, request trả lỗi có kiểm soát, message được requeue, readiness giảm hoặc cảnh báo được phát. Không nên đưa fault injection vào môi trường production mà không có phạm vi, giới hạn và quy trình kiểm soát phù hợp.

## 14. Kiểm thử tích hợp nhiều phiên bản cùng tồn tại

Trong rolling deployment, phiên bản cũ và mới có thể cùng đọc/ghi database hoặc cùng phát/nhận message. Bộ test nên mô phỏng các tổ hợp có thể xảy ra trong giai đoạn chuyển tiếp.

Ví dụ matrix:

| Producer | Consumer | Kịch bản cần kiểm tra |
|---|---|---|
| Cũ | Cũ | Baseline trước release |
| Mới | Cũ | Consumer cũ có hiểu dữ liệu mới không? |
| Cũ | Mới | Consumer mới có đọc được backlog cũ không? |
| Mới | Mới | Luồng đích sau rollout có đúng không? |

Với database, kiểm tra phiên bản cũ chạy trên schema đã expand và phiên bản mới chạy trên dữ liệu chưa backfill. Với cache, kiểm tra hai phiên bản có đọc được serialization của nhau không. Với event, kiểm tra consumer mới xử lý message cũ và consumer cũ có an toàn khi gặp field mới hay không.

Không cần chạy mọi tổ hợp nếu có thể chứng minh một số tổ hợp không bao giờ cùng tồn tại. Nhưng giả định đó cần được bảo đảm bởi thứ tự rollout và cơ chế orchestration, không chỉ dựa vào mong muốn.

## 15. Cô lập test và tránh tranh chấp dữ liệu

Test tích hợp thường chạy song song để rút ngắn pipeline. Nếu nhiều test dùng chung database, queue hoặc bucket, chúng có thể ghi đè dữ liệu, đọc kết quả của nhau hoặc dọn nhầm tài nguyên.

Các cách cô lập:

- Tạo database/schema riêng cho mỗi execution hoặc test suite.
- Dùng tenant ID hoặc namespace duy nhất cho dữ liệu test.
- Dùng queue/topic riêng hoặc routing key riêng khi cần cô lập message.
- Dùng bucket prefix có execution ID và lifecycle cleanup.
- Tránh dùng tên resource cố định giữa các job chạy song song.
- Dọn dữ liệu theo owner/execution ID, không xóa toàn bộ môi trường dùng chung.
- Có timeout và cleanup handler ngay cả khi test fail hoặc runner bị hủy.

Nếu dependency không hỗ trợ cô lập, cần khóa test theo nhóm hoặc dùng môi trường riêng. Không nên giải quyết tranh chấp bằng cách giảm số test ngẫu nhiên mà không xác định nguyên nhân.

## 16. Tổ chức test trong CI/CD

Không phải mọi kiểm thử tích hợp đều cần chạy sau mỗi lần commit. Có thể phân tầng theo thời gian, chi phí và rủi ro.

| Giai đoạn | Loại test | Mục tiêu |
|---|---|---|
| Pull request | Unit, contract và một số integration test nhanh | Phát hiện lỗi sớm với dependency cục bộ/ephemeral |
| Build candidate | Integration test với database/broker/container thật | Xác minh artifact với phiên bản dependency đã pin |
| Pre-release | Migration test, compatibility matrix, fault scenario chọn lọc | Kiểm tra thay đổi có rủi ro trước khi promote |
| Staging | Smoke test và luồng nghiệp vụ với cấu hình gần production | Xác minh wiring, identity, network và cấu hình môi trường |
| Sau deploy | Health, synthetic check và business verification | Xác nhận phiên bản đang chạy thực sự phục vụ đúng |

Test cần chạy trên artifact gần nhất với artifact sẽ deploy. Nếu build lại sau khi test, cần liên kết lại bằng digest và chạy các gate bắt buộc trên artifact mới.

## 17. Đo độ đại diện của dữ liệu và dependency

Một test suite có thể xanh nhưng vẫn không đại diện. Nên định kỳ đánh giá độ bao phủ của dữ liệu và dependency theo các tiêu chí:

- Tỷ lệ trạng thái nghiệp vụ quan trọng đã có fixture.
- Các kiểu dữ liệu, nullability, kích thước và quan hệ đã được bao phủ.
- Số lượng và phân bố bản ghi có đủ để kiểm tra query/batch quan trọng.
- Phiên bản dependency test có khớp với production support matrix không.
- Các lỗi timeout, retry, auth, TLS và network đã được mô phỏng chưa.
- Consumer/producer cũ và mới có được kiểm tra theo compatibility matrix không.
- Dữ liệu đã được chuyển đổi qua migration có được đại diện không.
- Các luồng ít chạy như batch, export, webhook và reconciliation có test không.

Có thể ghi `dataset_version`, `dependency_matrix_version` và `test_suite_revision` trong báo cáo để biết kết quả được tạo từ điều kiện nào. Khi dữ liệu hoặc dependency thay đổi, cập nhật bộ test thay vì mặc định kết quả cũ vẫn đại diện.

## 18. Ví dụ: kiểm thử tích hợp luồng đặt hàng

Giả sử `orders-api` nhận request tạo đơn, đọc giá từ catalog, kiểm tra tồn kho, ghi PostgreSQL và phát `OrderCreated` vào broker. `order-worker` tiêu thụ event rồi tạo tác vụ giao hàng.

Một bộ test tích hợp có thể thực hiện:

1. Khởi tạo PostgreSQL và broker ở phiên bản đã pin.
2. Nạp fixture customer đang hoạt động, sản phẩm còn hàng, giá VND và địa chỉ hợp lệ.
3. Gửi request tạo đơn qua API với identity test có scope phù hợp.
4. Xác minh order được commit, tổng tiền và trạng thái đúng.
5. Xác minh event được phát với schema version và idempotency key mong đợi.
6. Khởi chạy worker và xác nhận event được xử lý đúng một lần về mặt nghiệp vụ.
7. Giả lập worker bị dừng sau khi ghi kết quả nhưng trước ACK; xác nhận redelivery không tạo tác động trùng.
8. Giả lập catalog trả 503; xác nhận API retry có giới hạn hoặc trả lỗi theo contract.
9. Chạy migration trên fixture có đơn cũ và xác minh API/worker mới vẫn đọc được.
10. Thu thập log, trace, test report và trạng thái database/queue để lưu làm evidence.

Các fixture bổ sung nên có sản phẩm hết hàng, giá thay đổi, coupon hết hạn, customer bị khóa, đơn trùng idempotency key và message sai schema. Test cần kiểm tra kết quả ở database và queue, không chỉ status code của API.

## 19. Xác minh kết quả và lưu bằng chứng

Một integration test chỉ đáng tin khi kết quả có thể giải thích và tái lập. Báo cáo nên chứa:

- Test suite/revision và test case ID.
- Artifact digest hoặc source revision được kiểm thử.
- Dataset/fixture version và cách tạo dữ liệu.
- Phiên bản, image digest và cấu hình dependency.
- Môi trường, network mode và identity được sử dụng.
- Thời điểm bắt đầu/kết thúc, thời lượng và attempt.
- Kết quả pass/fail, assertion và lỗi đã quan sát.
- Log, trace hoặc report tham chiếu có liên quan.
- Migration version và trạng thái cleanup nếu test thay đổi dữ liệu.

Không đưa password, token hoặc payload nhạy cảm vào report. Nếu test fail, giữ lại bằng chứng cần thiết trước cleanup nhưng áp dụng retention và quyền truy cập phù hợp. Một test pass không chứng minh mọi hành vi production đều đúng; report cần ghi rõ phạm vi và giới hạn của bộ test.

## 20. Những sai lầm thường gặp

- **Chỉ dùng database rỗng:** bỏ sót duplicate, null, dữ liệu cũ và constraint không thỏa.
- **Dùng mock cho mọi dependency:** test không phát hiện sai protocol, auth, schema hoặc cấu hình thật.
- **Dùng engine database khác production:** bỏ qua khác biệt SQL, transaction, locking và collation.
- **Chỉ kiểm tra happy path:** không phát hiện timeout, retry, redelivery và dependency failure.
- **Dùng dữ liệu production không bảo vệ:** làm lộ thông tin cá nhân hoặc bí mật kinh doanh.
- **Không pin phiên bản dependency:** test thay đổi kết quả khi image hoặc service tự nâng cấp.
- **Chạy test song song trên dữ liệu dùng chung:** gây flakiness và cleanup nhầm.
- **Chỉ kiểm tra HTTP 200:** không xác minh trạng thái database, message và kết quả nghiệp vụ.
- **Bỏ qua dữ liệu do phiên bản cũ tạo:** release mới có thể lỗi với backlog hoặc bản ghi lịch sử.
- **Không kiểm thử migration ở quy mô đại diện:** lock và thời gian chạy production bị đánh giá thấp.
- **Không lưu dataset/dependency version:** khó giải thích tại sao test từng pass nhưng môi trường hiện tại thất bại.
- **Đánh dấu pass sau retry mà không giữ attempt đầu:** che giấu độ không ổn định của dependency hoặc test.

## 21. Checklist kiểm thử tích hợp trước triển khai

**Dữ liệu**

- [ ] Fixture bao phủ cấu trúc, trạng thái, quan hệ, giá trị biên và dữ liệu lịch sử.
- [ ] Khối lượng dữ liệu đủ đại diện cho query, batch và migration quan trọng.
- [ ] Dữ liệu nhạy cảm đã được tạo giả, mask hoặc token hóa theo chính sách.
- [ ] Dataset có version, ID ổn định và cách cleanup an toàn.
- [ ] Có test dữ liệu không hợp lệ và trường hợp cập nhật đồng thời.

**Dependency**

- [ ] Đã xác định ranh giới tích hợp có rủi ro cao.
- [ ] Dependency test dùng version/config gần production và được pin.
- [ ] Database, broker, cache, storage và API có test theo contract thực tế.
- [ ] Authentication, TLS, DNS, timeout và quyền được kiểm tra.
- [ ] Có fault scenario cho timeout, rate limit, unavailable và retry.
- [ ] Có compatibility test cho phiên bản cũ/mới khi cùng tồn tại.

**Pipeline và evidence**

- [ ] Test chạy trên artifact digest sẽ được promote hoặc có quan hệ rõ với artifact đó.
- [ ] Test được phân tầng theo PR, candidate, pre-release, staging và post-deploy.
- [ ] Test song song có namespace và cleanup riêng.
- [ ] Báo cáo lưu dataset/dependency version, kết quả và attempt.
- [ ] Không ghi secret hoặc dữ liệu nhạy cảm vào log/report.
- [ ] Test fail làm release gate dừng theo policy đã định.

Kiểm thử tích hợp có giá trị khi tái hiện được những điều kiện có thể làm thay đổi kết quả triển khai: dữ liệu lịch sử, dependency đúng phiên bản, cấu hình mạng và quyền, message cũ, tải đại diện và lỗi tạm thời. Hãy chọn ranh giới quan trọng, tạo fixture an toàn có thể tái lập, xác minh cả đường thành công lẫn đường lỗi và lưu bằng chứng gắn với artifact. Nhờ đó, kết quả test giúp nhóm đánh giá được release sẽ hoạt động ra sao khi gặp dữ liệu và phụ thuộc thực tế.
