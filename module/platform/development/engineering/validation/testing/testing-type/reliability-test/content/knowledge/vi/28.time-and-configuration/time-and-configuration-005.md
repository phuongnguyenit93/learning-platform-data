# Config reload, giá trị thiếu và cấu hình không hợp lệ

Cấu hình quyết định cách một dịch vụ kết nối đến phụ thuộc, đặt timeout, giới hạn tải, bật tính năng và xử lý lỗi. Một thay đổi cấu hình có thể ảnh hưởng đến nhiều request đang chạy mà không cần triển khai phiên bản ứng dụng mới. Vì vậy, khả năng nạp lại cấu hình (config reload) phải được kiểm thử như một phần của độ tin cậy: hệ thống cần nhận cấu hình mới một cách có kiểm soát, phát hiện giá trị thiếu hoặc không hợp lệ, giữ dịch vụ ở trạng thái an toàn khi reload thất bại và cung cấp bằng chứng về cấu hình thực sự đang có hiệu lực.

Một lần reload thành công không chỉ có nghĩa file đã được đọc. Cấu hình phải được phân tích cú pháp, kiểm tra kiểu và ràng buộc, chuẩn bị tài nguyên liên quan, áp dụng nhất quán và có thể xác định phiên bản đang được sử dụng. Nếu cấu hình mới sai, hệ thống cần từ chối thay đổi đó và tiếp tục bằng cấu hình hợp lệ gần nhất theo chính sách đã thiết kế.

## 1. Vai trò của cấu hình trong độ tin cậy

Cấu hình thường chứa:

- Địa chỉ và thông tin kết nối đến database, cache, queue hoặc API bên ngoài.
- Timeout, deadline, retry, backoff và circuit breaker thresholds.
- Giới hạn concurrency, pool size, queue capacity và rate limit.
- Feature flag, chế độ fallback và mức độ phục vụ khi phụ thuộc lỗi.
- Đường dẫn lưu trữ, lịch tác vụ, retention và tham số backup.
- TLS certificate, secret reference, token audience và quyền truy cập.
- Tham số quan sát như sampling, log level, metric interval và alert threshold.

Một giá trị sai có thể gây ảnh hưởng lớn dù ứng dụng vẫn khởi động. Ví dụ, timeout bị đặt thành 0 có thể làm lời gọi thất bại ngay hoặc mang nghĩa vô hạn tùy thư viện; pool size quá nhỏ làm tăng thời gian chờ; retry count quá cao khuếch đại tải; endpoint sai khiến mọi request phụ thuộc thất bại. Nếu reload áp dụng từng trường một, request đang chạy còn có thể quan sát một tổ hợp giá trị chưa từng được xác thực.

Kiểm thử cần xác minh ba thuộc tính:

1. **Tính hợp lệ:** cấu hình mới đáp ứng schema, kiểu dữ liệu, giới hạn và quy tắc nghiệp vụ.
2. **Tính nhất quán:** mỗi request hoặc tác vụ nhìn thấy một phiên bản cấu hình hoàn chỉnh theo chính sách.
3. **Khả năng phục hồi:** reload lỗi không làm mất cấu hình đang hoạt động hoặc để dịch vụ ở trạng thái nửa cũ nửa mới.

## 2. Phân biệt giá trị thiếu, null, rỗng và giá trị mặc định

Các biểu diễn cấu hình có thể mang ý nghĩa khác nhau. Không nên xem tất cả trường hợp không có nội dung là tương đương.

| Trạng thái đầu vào | Ý nghĩa có thể có | Cách xử lý cần định nghĩa |
| --- | --- | --- |
| Trường không xuất hiện | Người cấu hình không cung cấp giá trị | Dùng default có tài liệu hoặc báo thiếu nếu trường bắt buộc |
| null | Giá trị được đặt rõ là không có | Chấp nhận chỉ khi schema cho phép; có thể khác với không khai báo |
| Chuỗi rỗng | Có trường nhưng không có ký tự | Từ chối, xem như không cấu hình hoặc cho phép theo hợp đồng |
| Chuỗi chỉ có khoảng trắng | Có dữ liệu nhưng không có nội dung hữu ích | Thường cần trim rồi xác thực; tránh coi là chuỗi hợp lệ |
| Số 0 | Giá trị số bằng không | Có thể hợp lệ, ví dụ retry count bằng 0; không tự thay bằng default |
| Boolean false | Tắt một hành vi | Phải được giữ nguyên; không coi là thiếu |
| Danh sách rỗng | Không có phần tử nào | Có thể hợp lệ hoặc vi phạm yêu cầu tối thiểu |
| Giá trị mặc định | Ứng dụng tự cung cấp khi không có override | Phải có nguồn, phiên bản và hành vi rõ ràng |

Ví dụ, retry_count bằng 0 có thể là cấu hình hợp lệ để tắt retry. Nếu code dùng kiểm tra kiểu “giá trị falsy thì dùng default”, số 0 sẽ bị thay bằng số lần retry mặc định ngoài ý muốn. Tương tự, feature_enabled bằng false không được biến thành true chỉ vì hệ thống nhầm false với trường bị thiếu.

Với trường bắt buộc như database.host, thiếu trường hoặc chuỗi rỗng nên làm validation thất bại trước khi ứng dụng thay cấu hình đang chạy. Với trường tùy chọn như metrics.description, default có thể hợp lý. Quy tắc phải được ghi trong schema hoặc tài liệu cấu hình, không phụ thuộc vào suy đoán của từng nơi đọc.

### Default và precedence

Một giá trị cuối cùng có thể đến từ nhiều nguồn: default trong ứng dụng, file cấu hình, biến môi trường, tham số dòng lệnh hoặc hệ thống quản lý cấu hình. Cần xác định thứ tự ưu tiên (precedence) một cách rõ ràng và có thể quan sát.

Ví dụ, nếu biến môi trường có ưu tiên cao hơn file, reload file sẽ không thay đổi trường đã bị environment override. Người vận hành có thể tưởng reload không hoạt động dù thực tế giá trị mới đang bị một nguồn khác ghi đè. Khi kiểm tra cấu hình hiệu lực, nên ghi nhận nguồn của giá trị theo cách không làm lộ secret.

Không nên tự động chuyển kiểu tùy tiện. Giá trị "false" là chuỗi; false là boolean. Giá trị "30" có thể được parse thành số nguyên chỉ khi schema quy định. Parse mơ hồ có thể khiến cùng một file được hiểu khác nhau giữa các phiên bản ứng dụng.

## 3. Xác thực cấu hình trước khi áp dụng

Validation nên được chia thành nhiều lớp để lỗi được phát hiện sớm và thông báo cụ thể:

1. **Cú pháp:** JSON, YAML, TOML hoặc định dạng tương ứng có parse được không?
2. **Schema:** trường bắt buộc, trường không được hỗ trợ, kiểu dữ liệu và cấu trúc lồng nhau có đúng không?
3. **Miền giá trị:** số có nằm trong min/max; chuỗi có đúng định dạng; danh sách có giới hạn kích thước không?
4. **Ràng buộc liên trường:** timeout có phù hợp với deadline; min pool có nhỏ hơn hoặc bằng max pool; retry/backoff có nằm trong ngân sách thời gian không?
5. **Tính tương thích:** cấu hình có được phiên bản ứng dụng hiện tại hỗ trợ không; endpoint, protocol hoặc schema có tương thích không?
6. **Kiểm tra khả năng chuẩn bị:** certificate đọc được, secret reference tồn tại, tài nguyên có thể khởi tạo và kết nối thử theo chính sách không?

Ví dụ về ràng buộc:

- request_timeout phải lớn hơn 0 và không vượt request_deadline.
- min_connections không lớn hơn max_connections.
- retry_attempts không âm; tổng thời gian retry không vượt ngân sách request.
- open_duration của circuit breaker phải dương và probe limit phải lớn hơn 0.
- URL phụ thuộc phải có scheme và hostname được phép.
- Nếu bật TLS, certificate và private key phải tương ứng và còn hiệu lực.

Validation không nên tạo side effect trước khi biết toàn bộ cấu hình hợp lệ. Ví dụ, không mở một pool mới, thay endpoint đang dùng hoặc đóng pool cũ trong lúc các trường còn lại chưa được xác minh. Hãy phân tích và kiểm tra toàn bộ cấu hình trước, rồi mới bước sang giai đoạn chuẩn bị và commit.

## 4. Quy trình reload an toàn và nguyên tử

Một quy trình reload đáng tin cậy thường có các giai đoạn:

1. **Phát hiện thay đổi:** nhận tín hiệu, sự kiện từ config service hoặc phát hiện file mới.
2. **Đọc một phiên bản nhất quán:** tránh đọc file khi tiến trình ghi còn đang diễn ra.
3. **Parse và validate:** kiểm tra cú pháp, schema, miền giá trị, ràng buộc và tương thích.
4. **Prepare:** tạo các tài nguyên mới cần thiết như connection pool hoặc TLS context mà chưa thay thế tài nguyên hiện tại.
5. **Commit nguyên tử:** chuyển con trỏ cấu hình hiệu lực sang snapshot mới sau khi mọi bước chuẩn bị đạt.
6. **Retire:** để request đang dùng snapshot cũ hoàn tất, sau đó đóng tài nguyên cũ an toàn.
7. **Publish trạng thái:** ghi phiên bản, thời điểm áp dụng và kết quả reload.

Mục tiêu là request nhìn thấy toàn bộ cấu hình cũ hoặc toàn bộ cấu hình mới, không nhìn thấy trạng thái trung gian. Có thể triển khai bằng immutable configuration object và thao tác thay thế tham chiếu nguyên tử, hoặc một cơ chế đồng bộ tương đương.

### Snapshot cấu hình cho mỗi request

Một request nên lấy snapshot cấu hình một lần ở đầu quá trình xử lý và dùng snapshot đó cho toàn bộ thao tác. Nếu mỗi bước đọc trực tiếp từ cấu hình global, reload giữa request có thể khiến request dùng endpoint database cũ nhưng timeout, credential hoặc schema mới.

Ví dụ:

    request bắt đầu
        -> lấy config snapshot version 42
        -> gọi dịch vụ A theo version 42
        -> reload commit version 43
        -> request hiện tại tiếp tục dùng version 42
        -> request mới lấy version 43

Snapshot cũ chỉ được giải phóng khi không còn request hoặc tác vụ nào sử dụng nó. Với tài nguyên như connection pool, cần cơ chế reference counting, lease hoặc quản lý vòng đời tương đương để tránh đóng pool khi request còn đang dùng.

### Ghi file cấu hình an toàn

Nếu reload từ file, cách ghi file có ảnh hưởng đến tính nhất quán. Ghi đè trực tiếp có thể khiến watcher đọc một file mới chỉ được ghi một phần. Một quy trình an toàn thường ghi nội dung vào file tạm cùng filesystem, flush theo yêu cầu độ bền, rồi rename/replace nguyên tử sang tên file chính. Cần xác minh hành vi rename trên filesystem và nền tảng thực tế; không giả định mọi mount mạng có cùng bảo đảm.

File watcher có thể phát nhiều sự kiện cho một lần cập nhật hoặc bỏ lỡ sự kiện khi buffer đầy. Nên debounce hoặc coalesce sự kiện, sau đó đọc lại phiên bản hoàn chỉnh và so sánh checksum/version. Cũng cần có cơ chế phát hiện định kỳ hoặc reload thủ công để phục hồi khi watcher không nhận được sự kiện.

## 5. Giữ last-known-good khi reload thất bại

Khi cấu hình mới không hợp lệ hoặc không thể chuẩn bị, hệ thống thường nên tiếp tục dùng **last-known-good configuration**: phiên bản gần nhất đã được xác thực và commit thành công. Điều này ngăn một lỗi chỉnh sửa file làm dịch vụ ngừng hoạt động ngay lập tức.

Quy tắc xử lý:

- Không thay cấu hình hiệu lực trước khi parse, validation và prepare hoàn tất.
- Nếu bất kỳ bước nào thất bại, hủy các tài nguyên tạm đã tạo và giữ snapshot đang hoạt động.
- Ghi rõ phiên bản được yêu cầu, giai đoạn thất bại và lý do; không ghi secret hoặc nội dung nhạy cảm vào log.
- Phát metric/cảnh báo reload thất bại để người vận hành biết file mới chưa có hiệu lực.
- Không liên tục retry một cấu hình sai với tốc độ cao; dùng backoff hoặc chỉ thử lại khi nội dung thay đổi.
- Cho phép rollback về phiên bản đã biết hợp lệ nếu lỗi chỉ xuất hiện sau khi commit và chính sách cho phép.

Last-known-good không có nghĩa giữ cấu hình cũ mãi mãi trong mọi trường hợp. Nếu credential cũ đã bị thu hồi hoặc certificate hết hiệu lực, tiếp tục dùng cấu hình cũ có thể không an toàn. Cần định nghĩa riêng hành vi cho các trường hợp cần dừng nhận traffic, chuyển sang chế độ hạn chế hoặc yêu cầu can thiệp. Chính sách phải phân biệt lỗi reload thông thường với trường hợp cấu hình hiện tại không còn an toàn.

## 6. Thay đổi nhiều trường và nhiều thành phần

Một cấu hình có thể chứa các trường liên quan chặt chẽ. Ví dụ, đổi endpoint database thường đi cùng credential, TLS setting và pool. Nếu từng trường được áp dụng riêng, ứng dụng có thể kết nối endpoint mới bằng credential cũ hoặc dùng certificate không tương thích.

Nên xem một lần thay đổi là một đơn vị cấu hình có version. Tất cả trường liên quan được validate và commit cùng nhau. Nếu tài nguyên mới không thể khởi tạo, giữ toàn bộ snapshot cũ thay vì áp dụng một phần.

Với nhiều instance, reload có thể diễn ra không đồng thời. Trong một khoảng thời gian, instance A dùng version 12 và instance B dùng version 13. Điều này chỉ an toàn nếu hai phiên bản tương thích trong giai đoạn chuyển tiếp. Ví dụ, khi đổi schema hoặc credential, cần có quy trình overlap: cấp credential mới, cho các instance chuyển đổi, xác minh, rồi mới thu hồi credential cũ.

Nếu một thay đổi yêu cầu tất cả instance cùng chuyển phiên bản, cần cơ chế phối hợp hoặc rollout theo bước với điều kiện tương thích. Không giả định một lệnh publish config đã làm mọi instance áp dụng ngay. Hãy theo dõi version hiệu lực trên từng instance và định nghĩa ngưỡng hoàn tất rollout.

## 7. Kiểm tra cấu hình phụ thuộc thời gian và tài nguyên

Một số giá trị có ý nghĩa theo thời gian: timeout, retry delay, circuit breaker open duration, cache TTL, lease duration và lịch tác vụ. Kiểm thử cần xác minh cả giá trị được parse lẫn hành vi sau reload.

Ví dụ, khi thay timeout từ 2 giây lên 5 giây:

- Request mới phải dùng timeout 5 giây sau khi snapshot mới được commit.
- Request đang chạy có thể tiếp tục dùng 2 giây nếu chính sách snapshot theo request được áp dụng.
- Các retry phải nằm trong deadline tổng thể; không cộng timeout mới vào một request đang chạy nếu thiết kế không cho phép.
- Metric cần cho thấy thời gian chờ và tỷ lệ timeout thay đổi theo phiên bản cấu hình.

Khi thay TTL hoặc lịch tác vụ, cần xác định ảnh hưởng đến timer đang tồn tại. Có hệ thống áp dụng giá trị mới chỉ cho timer được tạo sau reload; hệ thống khác tính lại deadline của timer đang chạy. Cả hai có thể hợp lệ nếu được định nghĩa rõ. Kiểm thử cần kiểm tra không bỏ lỡ hoặc chạy lặp tác vụ tại thời điểm chuyển cấu hình.

Với pool hoặc giới hạn concurrency, thay đổi giá trị mới có thể cần tạo tài nguyên mới, drain tài nguyên cũ hoặc chờ công việc đang dùng hoàn tất. Không nên giả định thay một số trong memory sẽ tự điều chỉnh mọi tài nguyên đang tồn tại.

## 8. Kiểm thử giá trị thiếu và cấu hình không hợp lệ

Nên có bộ dữ liệu kiểm thử theo từng loại lỗi, thay vì chỉ thử một file sai cú pháp.

| Nhóm đầu vào | Ví dụ | Kết quả mong đợi |
| --- | --- | --- |
| Thiếu trường bắt buộc | Bỏ database.host | Validation thất bại; snapshot hiệu lực không đổi |
| Trường tùy chọn bị bỏ | Bỏ metrics.description | Dùng default được tài liệu hóa nếu schema cho phép |
| Null không được phép | database.host là null | Báo lỗi kiểu/giá trị rõ ràng; không reload |
| Chuỗi rỗng | database.host là chuỗi rỗng | Từ chối hoặc xử lý theo hợp đồng đã định |
| Kiểu sai | request_timeout là chuỗi fast | Báo lỗi parse/kiểu; không ép kiểu mơ hồ |
| Ngoài miền | request_timeout bằng -1 | Validation thất bại |
| Giá trị biên | retry_attempts bằng 0 | Giữ nguyên nếu 0 là giá trị hợp lệ |
| Boolean false | feature_enabled bằng false | Tính năng thực sự tắt sau reload |
| Danh sách rỗng | trusted_hosts là danh sách rỗng | Áp dụng hoặc từ chối theo yêu cầu tối thiểu |
| Trường không hỗ trợ | Khóa cấu hình sai tên | Báo lỗi hoặc bỏ qua theo chế độ strict đã chọn |
| Xung đột liên trường | min_pool lớn hơn max_pool | Từ chối toàn bộ snapshot mới |
| Secret không truy cập được | Key reference không tồn tại | Không commit cấu hình cần secret đó |
| Certificate không hợp lệ | Sai cặp key/certificate hoặc hết hạn | Giữ cấu hình cũ hoặc chuyển sang chế độ an toàn theo chính sách |
| File chưa ghi xong | Watcher đọc file tạm thời thiếu dấu đóng | Không commit bản chưa hoàn chỉnh; chờ phiên bản ổn định |

Chế độ strict thường phù hợp với cấu hình quan trọng: trường không biết hoặc không hợp lệ làm reload thất bại để tránh lỗi chính tả âm thầm. Một số trường metadata có thể cho phép bỏ qua. Quyết định cần nhất quán và được kiểm thử.

## 9. Kiểm thử reload khi dịch vụ đang có tải

Kiểm thử ở trạng thái không có request chỉ chứng minh parser có thể đọc cấu hình. Để xác minh độ tin cậy, cần reload khi có request đồng thời, tác vụ nền và lời gọi phụ thuộc đang diễn ra.

Một kịch bản cơ bản:

1. Khởi động nhiều instance với cấu hình version A và ghi nhận checksum/version hiệu lực.
2. Gửi tải đại diện, gồm request ngắn, request dài và thao tác ghi có thể đối soát.
3. Tạo version B hợp lệ với một thay đổi quan sát được, ví dụ timeout hoặc endpoint phụ thuộc trong môi trường thử.
4. Phát sự kiện reload trong khi request đang chạy.
5. Xác minh mỗi request dùng một snapshot hoàn chỉnh; request cũ có thể dùng A, request mới dùng B theo chính sách.
6. Xác minh tài nguyên cũ chỉ đóng khi không còn người dùng.
7. Kiểm tra SLI, lỗi, độ trễ, pool, retry và kết quả nghiệp vụ trong suốt quá trình.
8. Xác minh mọi instance đã áp dụng version B hoặc báo rõ instance chưa cập nhật.

Các biến thể quan trọng:

- Reload cùng một version nhiều lần để kiểm tra idempotency.
- Hai thay đổi đến gần nhau để kiểm tra event coalescing và thứ tự version.
- File bị ghi dở hoặc rename thất bại.
- Cấu hình sai cú pháp, sai kiểu, thiếu trường và xung đột liên trường.
- Tài nguyên mới không khởi tạo được dù schema hợp lệ.
- Một instance mất kết nối đến config service trong khi instance khác nhận version mới.
- Reload trong lúc request đang dùng pool, certificate hoặc secret cũ.
- Rollback sau khi phát hiện lỗi vận hành với version mới.

Không nên để test chỉ kiểm tra log “reload success”. Cần quan sát version hiệu lực, hành vi thực tế và kết quả đầu cuối.

## 10. Kiểm thử rollback và phục hồi sau reload lỗi

Rollback cần có tiêu chí kích hoạt, nguồn version trước đó và cách chuyển lại an toàn. Một kịch bản:

1. Xác nhận version A đang hoạt động và có bằng chứng cấu hình.
2. Reload version B hợp lệ về cú pháp nhưng gây lỗi chức năng có thể quan sát trong môi trường thử.
3. Phát hiện điều kiện rollback theo SLI hoặc probe đã định.
4. Yêu cầu quay về version A hoặc version last-known-good.
5. Xác minh mọi instance đã áp dụng version A, tài nguyên của B được giải phóng và request mới hoạt động đúng.
6. Đối soát request đang chạy trong lúc chuyển đổi và dữ liệu đã ghi.

Nếu version A phụ thuộc credential hoặc endpoint đã bị thu hồi, rollback có thể không an toàn. Khi đó cần một version sửa lỗi khác hoặc chế độ phục vụ hạn chế. Hệ thống phải báo rõ không thể rollback thay vì âm thầm giữ trạng thái không hợp lệ.

## 11. Quan sát và bằng chứng cấu hình hiệu lực

Mỗi lần reload nên tạo một bản ghi sự kiện có thể tương quan:

- Config version, checksum hoặc revision ID.
- Nguồn cấu hình và thời điểm đọc.
- Instance/service đã áp dụng.
- Kết quả parse, validation, prepare, commit hoặc rollback.
- Lý do thất bại theo tên trường và loại lỗi, không ghi giá trị secret.
- Thời gian reload và số request/tác vụ còn dùng snapshot cũ.
- Trạng thái tài nguyên cũ và mới, ví dụ pool hoặc TLS context.
- Kết quả probe và SLI sau khi áp dụng.

Metric hữu ích gồm config_reload_total, config_reload_failure_total, config_version, config_reload_duration, config_last_success_timestamp và số instance chưa áp dụng version mong muốn. Nhãn metric nên có tập giá trị giới hạn như service, environment, result và config source; không đưa checksum, user ID hoặc secret vào nhãn có độ đa dạng cao.

Dashboard nên phân biệt:

- Version được yêu cầu.
- Version đã validate.
- Version đã commit trên từng instance.
- Version đang được request hoặc worker sử dụng nếu hệ thống hỗ trợ theo dõi.
- Version last-known-good.

Điều này giúp phát hiện trường hợp một instance không nhận reload, reload thất bại nhưng dashboard tổng vẫn báo thành công hoặc các instance đang chạy phiên bản cấu hình không tương thích.

## 12. Những lỗi thường gặp

- Coi trường thiếu, null, rỗng, 0 và false là cùng một trạng thái.
- Dùng default ngầm mà không ghi rõ nguồn và precedence.
- Chỉ parse cú pháp mà không kiểm tra miền giá trị hoặc ràng buộc liên trường.
- Áp dụng từng trường riêng lẻ, khiến request nhìn thấy tổ hợp cấu hình nửa cũ nửa mới.
- Đọc file trong lúc đang ghi và commit nội dung chưa hoàn chỉnh.
- Đóng tài nguyên cũ trước khi request đang chạy kết thúc.
- Reload sai nhưng xóa hoặc ghi đè last-known-good.
- Retry reload lỗi liên tục, tạo tải lên config service hoặc log.
- Chỉ xác minh một instance trong khi các instance khác chưa cập nhật.
- Log toàn bộ cấu hình và vô tình làm lộ password, token hoặc private key.
- Cho rằng thay đổi timeout, TTL hoặc pool trong memory tự cập nhật timer và tài nguyên đang tồn tại.
- Coi log “reload success” là bằng chứng hành vi ứng dụng đã thay đổi đúng.

## 13. Checklist kiểm thử config reload

- [ ] Schema xác định rõ trường bắt buộc, tùy chọn, kiểu và default.
- [ ] Missing, null, empty, zero, false và empty collection được xử lý theo hợp đồng riêng.
- [ ] Precedence giữa default, file, environment và nguồn quản lý cấu hình được kiểm tra.
- [ ] Validation bao gồm cú pháp, schema, miền giá trị, ràng buộc liên trường và tương thích.
- [ ] Cấu hình mới được prepare đầy đủ trước khi commit.
- [ ] Reload áp dụng nguyên tử; request đang chạy dùng snapshot nhất quán.
- [ ] File watcher hoặc config event không làm đọc nội dung ghi dở; có cơ chế phát hiện thay đổi bị bỏ lỡ.
- [ ] Reload lỗi giữ last-known-good và phát cảnh báo có thể hành động.
- [ ] Tài nguyên cũ chỉ được đóng sau khi không còn request sử dụng.
- [ ] Nhiều instance có version hiệu lực được theo dõi và tương thích trong giai đoạn chuyển tiếp.
- [ ] Rollback được kiểm thử với dữ liệu và tài nguyên thực tế trong môi trường thử.
- [ ] Secret không xuất hiện trong log, metric hoặc báo cáo reload.
- [ ] SLI, request đầu cuối và dữ liệu được kiểm tra sau reload và rollback.

Config reload đáng tin cậy đòi hỏi cấu hình được xác thực đầy đủ, áp dụng như một phiên bản nhất quán và có đường lui khi thay đổi thất bại. Khi kiểm thử riêng giá trị thiếu, null, rỗng, giá trị biên, lỗi liên trường, reload đồng thời và rollback, nhóm có thể chứng minh dịch vụ tiếp tục vận hành bằng cấu hình hợp lệ và biết chính xác phiên bản nào đang có hiệu lực.
