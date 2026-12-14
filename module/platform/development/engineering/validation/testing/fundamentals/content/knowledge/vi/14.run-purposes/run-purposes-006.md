# Kiểm thử bảo trì khi cấu hình, môi trường hoặc thư viện thay đổi

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích vì sao thay đổi cấu hình, môi trường hoặc thư viện vẫn cần kiểm thử dù mã nghiệp vụ không đổi; (2) phân biệt kiểm thử xác nhận thay đổi (confirmation testing/retesting) với kiểm thử hồi quy (regression testing); (3) phân tích ảnh hưởng và nhận diện thành phần, hành trình, dữ liệu, thuộc tính chất lượng có nguy cơ; (4) lập ma trận tương thích cho môi trường và dependency; (5) chọn phạm vi test theo rủi ro; (6) chuẩn bị baseline, dữ liệu, môi trường và bằng chứng để so sánh trước/sau; (7) kiểm tra chức năng, tích hợp, bảo mật, hiệu năng, vận hành và khả năng phục hồi sau thay đổi; và (8) đưa ra khuyến nghị triển khai, theo dõi hoặc rollback dựa trên tiêu chí rõ ràng.

Bài thuộc chương **Mục đích các lượt chạy** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào một tình huống dễ bị đánh giá thấp: **phần mã nghiệp vụ không đổi, nhưng cấu hình, nền tảng chạy hoặc thư viện phụ thuộc thay đổi — làm thế nào biết hệ thống vẫn hoạt động đúng?**

## 1. Vì sao thay đổi không chạm vào logic nghiệp vụ vẫn cần kiểm thử?

Một ứng dụng đặt lịch đang chạy ổn định. Nhóm không thêm chức năng mới, nhưng thực hiện các thay đổi bảo trì:

- Tăng giới hạn connection pool của database.
- Thay đổi timeout kết nối đến dịch vụ thanh toán.
- Nâng cấp thư viện truy cập database.
- Chuyển runtime lên phiên bản mới.
- Cập nhật image container và chứng thư TLS.
- Thay đổi cấu hình cache hoặc số worker.

Mỗi thay đổi đều có thể ảnh hưởng đến hành vi quan sát được. Driver database mới có thể xử lý kiểu dữ liệu hoặc transaction khác; timeout mới có thể khiến client retry trong khi request cũ vẫn đang chạy; runtime mới có thể làm thay đổi xử lý ngày giờ; image hệ điều hành mới có thể thay đổi chứng thư CA hoặc thư viện hệ thống; connection pool lớn hơn có thể làm database quá tải.

Do đó, **không thay đổi mã nghiệp vụ không đồng nghĩa không có rủi ro sản phẩm**. Hệ thống là kết quả của code, cấu hình, runtime, thư viện, dữ liệu, hạ tầng và các dịch vụ tích hợp. Khi một phần thay đổi, quan hệ giữa các phần cũng có thể thay đổi.

**Kiểm thử bảo trì (maintenance testing)** là hoạt động kiểm tra cần thiết sau khi hệ thống hoặc môi trường vận hành được sửa đổi, nâng cấp, di chuyển hay điều chỉnh để xác nhận thay đổi hoạt động như dự kiến và không gây ảnh hưởng không chấp nhận được đến phần hiện có.

### 1.1. Những loại thay đổi thường kích hoạt kiểm thử bảo trì

| Loại thay đổi | Ví dụ | Rủi ro có thể phát sinh |
|---|---|---|
| **Cấu hình ứng dụng** | Timeout, retry, cache TTL, feature flag, pool size | Hành vi khác, lỗi tăng, cache stale, tải dồn lên dependency |
| **Cấu hình hạ tầng** | CPU/RAM limit, autoscaling, load balancer, network policy | Bão hòa, kết nối lỗi, routing hoặc scale không đúng |
| **Môi trường chạy** | Runtime, OS, container base image, browser, thiết bị | Khác biệt tương thích, locale, timezone, thư viện hệ thống |
| **Database và middleware** | Database version, driver, proxy, message broker | Thay đổi transaction, query plan, protocol hoặc semantics |
| **Thư viện trực tiếp** | Nâng cấp HTTP client, ORM, parser, framework | API thay đổi, default thay đổi, lỗi tương thích |
| **Thư viện gián tiếp** | Dependency bậc hai thay đổi qua package update | Hành vi mới xuất hiện dù package trực tiếp không đổi |
| **Chứng thư và bảo mật** | CA bundle, TLS policy, secret rotation | Handshake lỗi, xác thực thất bại, quyền hoặc kết nối thay đổi |
| **Dữ liệu và schema** | Migration, index, collation, encoding | Query sai, dữ liệu không tương thích, migration mất dữ liệu |
| **Triển khai và vận hành** | CI image, startup command, worker count, rollout strategy | Build/deploy khác, job chạy lặp, readiness sai |

Danh sách này không có nghĩa mọi thay đổi đều cần chạy toàn bộ test suite. Nó giúp nhóm nhận diện các đường ảnh hưởng cần đánh giá trước khi quyết định phạm vi.

### 1.2. Kiểm thử bảo trì trả lời những câu hỏi nào?

1. Thay đổi có được áp dụng đúng và chỉ áp dụng vào phạm vi dự kiến không?
2. Chức năng hoặc thuộc tính chất lượng liên quan có còn đáp ứng yêu cầu không?
3. Các thành phần tích hợp có còn tương thích?
4. Dữ liệu hiện có có được đọc, ghi, chuyển đổi và bảo toàn đúng?
5. Có phát sinh lỗi hồi quy ở các luồng không được sửa trực tiếp?
6. Hiệu năng, bảo mật, độ ổn định hoặc khả năng phục hồi có thay đổi đáng kể?
7. Nếu triển khai thất bại, nhóm có thể dừng, quay lui hoặc phục hồi an toàn không?

## 2. Phân biệt confirmation testing và regression testing

Hai hoạt động thường được thực hiện trong một đợt bảo trì nhưng trả lời hai câu hỏi khác nhau.

- **Confirmation testing (retesting):** kiểm tra lại đúng vấn đề hoặc thay đổi đã được xử lý để xác nhận kết quả mong đợi đã đạt.
- **Regression testing:** kiểm tra các phần liên quan hoặc có nguy cơ bị ảnh hưởng để tìm lỗi mới do thay đổi gây ra.

Ví dụ, nhóm nâng cấp database driver vì một truy vấn bị lỗi với kiểu dữ liệu ngày:

- Confirmation test: chạy lại trường hợp truy vấn ngày đã từng fail và xác nhận kết quả đúng.
- Regression test: kiểm tra các truy vấn, transaction, mapping dữ liệu, báo cáo và luồng ghi/đọc khác có dùng driver mới để phát hiện tác dụng phụ.

| Tiêu chí | Confirmation testing | Regression testing |
|---|---|---|
| Câu hỏi | Vấn đề đã sửa/thay đổi đã đạt yêu cầu chưa? | Thay đổi có làm hỏng hành vi hiện có khác không? |
| Phạm vi | Tập trung vào lỗi hoặc yêu cầu vừa thay đổi | Các khu vực bị ảnh hưởng trực tiếp, gián tiếp hoặc theo rủi ro |
| Bằng chứng | Test cũ đã fail hoặc tiêu chí mới | Test liên quan, baseline, dependency map và rủi ro |
| Ví dụ | Xác nhận timeout mới được áp dụng | Kiểm tra retry, thanh toán, job nền và các API dùng cùng client |

Không nên dùng một trong hai thay cho hoạt động còn lại. Confirmation test pass không chứng minh các luồng lân cận vẫn đúng; regression test rộng không tự chứng minh defect gốc đã được sửa nếu không chạy lại trường hợp cụ thể.

### 2.1. Regression không có nghĩa chạy mọi test mọi lúc

Một test suite lớn có thể mất nhiều giờ, cần môi trường đắt tiền hoặc phụ thuộc đối tác. Chạy tất cả sau mỗi thay đổi nhỏ có thể làm vòng phản hồi chậm mà không tăng tương ứng giá trị bằng chứng.

Cần chọn test dựa trên:
- vùng code/configuration/dependency bị thay đổi;
- quan hệ phụ thuộc giữa các thành phần;
- lịch sử defect;
- mức độ nghiêm trọng nếu failure xảy ra;
- tần suất sử dụng và số người bị ảnh hưởng;
- khả năng phát hiện qua kiểm tra nhanh;
- chi phí và độ tin cậy của từng test.

Một cách thực tế là chạy lớp kiểm tra nhanh cho mọi thay đổi, sau đó bổ sung test tích hợp, hồi quy rộng, performance hoặc security theo loại và mức rủi ro.

## 3. Phân tích ảnh hưởng trước khi chọn test

**Impact analysis – phân tích ảnh hưởng** là quá trình xác định thành phần, hành vi, dữ liệu và hệ thống có thể bị tác động bởi thay đổi. Đây là bước quan trọng để tránh hai sai lầm: kiểm thử quá hẹp và bỏ sót rủi ro; hoặc kiểm thử quá rộng, tốn thời gian nhưng không có trọng tâm.

### 3.1. Xác định chính xác thay đổi

Trước khi thiết kế test, thu thập:
- giá trị/cấu hình cũ và mới;
- package/version cũ và mới;
- runtime/OS/image cũ và mới;
- commit, lockfile, build artifact;
- migration hoặc script triển khai;
- thay đổi mặc định của thư viện;
- changelog, release notes, deprecation và breaking changes;
- lý do thay đổi và tiêu chí thành công;
- phương án rollback hoặc khôi phục.

Không nên ghi “nâng cấp thư viện” mà thiếu tên package, phiên bản và cây dependency thực tế. Một package có thể kéo theo nhiều dependency bậc hai.

### 3.2. Lần theo đường phụ thuộc

Ví dụ timeout của HTTP client được thay đổi. Các thành phần có thể bị ảnh hưởng:

- API gọi dịch vụ thanh toán.
- Worker gửi webhook.
- Job đồng bộ dữ liệu.
- Luồng retry và circuit breaker.
- Connection pool hoặc socket reuse.
- Dashboard và cảnh báo theo dõi timeout.
- Quy trình đối soát các giao dịch có kết quả chưa xác định.

Một thay đổi ở thư viện dùng chung có thể tác động tới nhiều module dù chỉ một file cấu hình được chỉnh.

Có thể lập sơ đồ phụ thuộc:

~~~mermaid
flowchart TD
  A["HTTP client library / timeout config"] --> B["Payment adapter"]
  A --> C["Webhook sender"]
  A --> D["Background sync worker"]
  B --> E["Checkout flow"]
  B --> F["Refund flow"]
  C --> G["Partner callback"]
  D --> H["Reconciliation job"]
~~~

Sơ đồ không cần mô tả toàn bộ kiến trúc. Chỉ cần đủ để nhóm thấy các đường ảnh hưởng và chọn owner/test tương ứng.

### 3.3. Phân loại ảnh hưởng

| Nhóm ảnh hưởng | Câu hỏi cần kiểm tra |
|---|---|
| **Trực tiếp** | Thành phần hoặc cấu hình nào được thay đổi? |
| **Gián tiếp** | Module nào dùng chung dependency hoặc nhận kết quả từ thành phần đó? |
| **Dữ liệu** | Schema, encoding, precision, timezone, transaction có bị tác động? |
| **Tích hợp** | Protocol, contract, authentication, timeout, retry có thay đổi? |
| **Vận hành** | Startup, health check, autoscaling, alert, backup/restore có khác? |
| **Bảo mật** | Quyền, TLS, secret, dependency vulnerability và dữ liệu log có thay đổi? |
| **Hiệu năng** | CPU, memory, connection, queue, latency và throughput có khác? |
| **Tương thích** | Phiên bản client/server/runtime/browser/OS có nằm trong ma trận hỗ trợ? |

### 3.4. Xác định vùng bị ảnh hưởng nhưng không có bằng chứng trực tiếp

Không phải mọi phụ thuộc đều được mô tả đầy đủ. Nếu không có dependency map hoặc traceability, nhóm cần:
- tìm nơi sử dụng package/configuration;
- xem service catalog hoặc kiến trúc liên quan;
- tìm test và log có nhắc tới thành phần;
- hỏi owner của module;
- đánh dấu vùng chưa rõ;
- tăng mức kiểm tra ở vùng có tác động lớn hoặc khó phát hiện.

Thiếu thông tin không phải lý do để mặc định không có ảnh hưởng. Nó là một rủi ro cần ghi nhận.

## 4. Kiểm thử khi cấu hình thay đổi

Cấu hình quyết định cách ứng dụng chạy trong một môi trường. Thay đổi cấu hình có thể đổi hành vi dù binary hoặc source code giống hệt.

### 4.1. Các loại cấu hình cần xem xét

- Timeout và retry.
- Connection pool và thread/worker pool.
- Cache TTL, cache size và invalidation.
- Rate limit, quota và concurrency limit.
- Feature flag và rollout percentage.
- Locale, timezone và định dạng ngày/tiền.
- URL, endpoint, region và routing.
- Log level, sampling và retention.
- Authentication, authorization và certificate settings.
- Memory/CPU request-limit và autoscaling threshold.
- Queue visibility timeout, acknowledgement và batch size.

### 4.2. Kiểm tra đúng giá trị và đúng phạm vi

Cần xác minh:
- Giá trị mới thực sự được nạp sau deploy/restart theo cơ chế ứng dụng.
- Cấu hình áp dụng đúng service, environment, tenant hoặc region.
- Không ghi đè ngoài ý muốn từ biến môi trường, secret store hoặc config layer khác.
- Default và override hoạt động theo thứ tự đã thiết kế.
- Instance cũ và mới không chạy cấu hình lệch nhau ngoài kế hoạch.
- Không để lộ secret khi đọc hoặc log cấu hình.
- Feature flag có trạng thái và đối tượng áp dụng đúng.

Ví dụ tăng timeout từ 2 giây lên 5 giây:
- Request chậm có thể hoàn tất nhiều hơn.
- Worker có thể giữ thread/connection lâu hơn.
- Client có thể chờ lâu hơn trước khi retry.
- Queue có thể tích tụ.
- Người dùng có thể thấy phản hồi chậm hơn.
- Timeout của gateway hoặc upstream vẫn có thể ngắn hơn 5 giây.

Vì vậy cần kiểm tra **toàn bộ chuỗi timeout**, không chỉ giá trị trong một file.

### 4.3. Kiểm tra tương tác giữa các cấu hình

Một giá trị có thể hợp lý khi đứng riêng nhưng gây lỗi khi kết hợp:

- HTTP client timeout = 5 giây, gateway timeout = 3 giây.
- Worker visibility timeout = 30 giây, xử lý thực tế có thể kéo dài 45 giây.
- Retry tối đa 5 lần, nhưng backoff và rate limit không đủ kiểm soát.
- Cache TTL dài hơn thời gian dữ liệu được phép stale.
- Connection pool lớn hơn giới hạn database.
- Autoscaling tăng worker nhưng dependency không mở rộng tương ứng.

Review và test cần kiểm tra các ràng buộc giữa cấu hình, không chỉ từng giá trị riêng.

### 4.4. Kiểm tra cấu hình an toàn

Với thay đổi có ảnh hưởng vận hành:
- kiểm tra schema/format và validation;
- kiểm tra quyền đọc/ghi;
- xác minh secret không bị ghi vào log;
- dùng môi trường thử trước;
- xác định giới hạn tải và điều kiện dừng;
- xác minh rollout và rollback;
- theo dõi metric sau áp dụng.

Không chạy thử tải lớn hoặc đổi cấu hình nguy hiểm trên production nếu chưa có phê duyệt và kế hoạch vận hành phù hợp.

## 5. Kiểm thử khi môi trường chạy thay đổi

Môi trường là tập hợp nền tảng và điều kiện mà phần mềm vận hành. Cùng một artifact có thể hoạt động khác nhau trên runtime, OS, container, database, browser hoặc network khác nhau.

### 5.1. Những thay đổi môi trường phổ biến

| Thành phần | Ví dụ thay đổi | Rủi ro |
|---|---|---|
| Runtime | Nâng phiên bản Java, .NET, Node.js, Python | Thay đổi API, GC, TLS, encoding hoặc hành vi mặc định |
| Hệ điều hành | Nâng Linux distribution hoặc Windows image | Thư viện hệ thống, quyền file, locale, process behavior |
| Container | Đổi base image, user, entrypoint | Thiếu CA certificate, binary, permission hoặc health check |
| Database | Nâng major/minor version | Query plan, SQL behavior, collation, transaction |
| Browser/device | Thay browser version hoặc OS mobile | UI, storage, rendering, security policy |
| Network | DNS, proxy, firewall, service mesh, TLS | Kết nối, latency, handshake, routing |
| Hạ tầng | Instance type, autoscaling, storage | Capacity, I/O, cold start, failure mode |
| Time/locale | Timezone, locale, clock synchronization | Ngày hết hạn, lịch, timestamp, định dạng tiền |

### 5.2. Xây dựng ma trận tương thích

Một hệ thống có thể hỗ trợ nhiều phiên bản môi trường. Ma trận tương thích giúp biết cấu hình nào phải kiểm.

Ví dụ:

| Thành phần | Phiên bản/cấu hình hiện tại | Phiên bản/cấu hình mục tiêu | Phạm vi kiểm |
|---|---|---|---|
| Runtime | Runtime A | Runtime B | Startup, API, date/time, GC |
| Database | DB version X | DB version Y | Query, transaction, migration, backup |
| Browser | Phiên bản hỗ trợ hiện tại | Phiên bản mới trong policy | UI, auth, storage, accessibility |
| Container image | Base image cũ | Base image mới | Entrypoint, CA, permission, health |
| Operating system | OS image cũ | OS image mới | File, process, network, locale |

Không cần test mọi tổ hợp nếu số chiều lớn. Có thể chọn:
- tổ hợp bắt buộc theo chính sách hỗ trợ;
- tổ hợp phổ biến nhất;
- tổ hợp có rủi ro tương tác;
- phiên bản cũ/mới ở ranh giới tương thích;
- tổ hợp có lịch sử defect.

Ghi rõ tổ hợp nào chưa kiểm và vì sao.

### 5.3. Kiểm tra parity giữa môi trường

Staging và production không nhất thiết giống tuyệt đối, nhưng khác biệt phải được biết:
- kích thước instance;
- số node và topology;
- network và region;
- database engine/config;
- feature flag;
- secret/certificate;
- dữ liệu và traffic;
- dependency thật hay sandbox/mock.

Nếu môi trường test khác production, kết quả vẫn có giá trị trong phạm vi điều kiện đã thử. Không nên suy rộng quá mức. Với rủi ro quan trọng, cân nhắc canary hoặc kiểm tra production có giới hạn sau khi được phê duyệt.

### 5.4. Kiểm tra thời gian, locale và timezone

Nâng runtime hoặc đổi container image có thể làm khác:
- timezone mặc định;
- cách parse/format timestamp;
- daylight saving time;
- locale và sorting;
- precision/rounding;
- encoding và collation.

Các hành trình nên xem:
- lịch hẹn qua ngày;
- coupon hết hạn;
- giao dịch ở nhiều múi giờ;
- báo cáo theo ngày;
- dữ liệu Unicode;
- sắp xếp tên có dấu;
- timestamp từ client và server.

Không dựa vào clock thực tế để test biên nếu có thể dùng clock được kiểm soát hoặc dữ liệu thời gian cố định.

## 6. Kiểm thử khi thư viện hoặc dependency thay đổi

Thư viện có thể thay đổi API, default, cách xử lý lỗi, bảo mật, hiệu năng và tương thích. Nâng cấp dependency là một thay đổi sản phẩm cần có lý do, phạm vi và bằng chứng.

### 6.1. Phân biệt dependency trực tiếp và gián tiếp

- **Direct dependency:** package mà ứng dụng khai báo sử dụng trực tiếp.
- **Transitive dependency:** package được kéo vào bởi một dependency khác.

Một thay đổi nhỏ ở package trực tiếp có thể nâng nhiều package gián tiếp. Vì vậy cần xem lockfile và dependency tree thực tế, không chỉ tên package trong manifest.

### 6.2. Đọc release notes và xác định thay đổi có ý nghĩa

Trước khi nâng cấp:
- breaking changes;
- API bị deprecate hoặc loại bỏ;
- thay đổi default;
- thay đổi kiểu dữ liệu hoặc exception;
- thay đổi timeout/retry/connection behavior;
- thay đổi serialization/parsing;
- thay đổi yêu cầu runtime hoặc OS;
- bản vá bảo mật;
- thay đổi license hoặc điều khoản sử dụng khi có liên quan.

Không giả định minor/patch update luôn không có tác động. Quy tắc versioning là tín hiệu hữu ích, nhưng phải đối chiếu changelog, ecosystem và chính sách của dự án.

### 6.3. Rủi ro theo nhóm thư viện

| Loại dependency | Vùng cần kiểm |
|---|---|
| ORM/database driver | Query, mapping, transaction, migration, pool, locking |
| HTTP client | TLS, timeout, retry, redirect, connection reuse, proxy |
| Serialization/parser | Schema, Unicode, null, number precision, backward compatibility |
| Framework/web server | Routing, middleware, auth, session, error handling |
| Authentication/crypto | Token, certificate, signature, key rotation, protocol |
| UI component/library | Rendering, event, accessibility, browser compatibility |
| Logging/telemetry | Structured log, sampling, redaction, trace propagation |
| Queue/message client | Ack, retry, ordering, duplicate delivery, visibility timeout |

### 6.4. Kiểm tra tương thích API và hành vi

Một package mới có thể giữ nguyên tên hàm nhưng đổi semantics:
- default timeout;
- thứ tự callback;
- cách xử lý redirect;
- kiểu lỗi được ném;
- retry tự động;
- cách parse date hoặc số;
- transaction isolation;
- cách encode/decode dữ liệu.

Do đó không chỉ kiểm tra “code compile”. Cần test hành vi có ý nghĩa đối với ứng dụng và các contract tích hợp.

### 6.5. Dependency security và nguồn gốc

Khi nâng cấp thư viện:
- quét lỗ hổng đã biết;
- kiểm tra package source và tính toàn vẹn artifact theo quy trình tổ chức;
- lưu lockfile và phiên bản;
- xem xét dependency bậc hai;
- xác minh không có package ngoài ý muốn;
- đánh giá license khi chính sách yêu cầu;
- không đưa secret hoặc token vào log/build artifact.

Security scan là một phần bằng chứng, nhưng không thay thế review nguồn gốc và đánh giá mức khai thác trong bối cảnh triển khai.

## 7. Lập kế hoạch kiểm thử bảo trì theo rủi ro

### 7.1. Đánh giá rủi ro

Có thể dùng mô hình định tính:

\[
\text{Risk priority} \approx \text{Likelihood} \times \text{Impact}
\]

Điểm số chỉ giúp ưu tiên; cần xét thêm khả năng phát hiện, khả năng phục hồi, phạm vi ảnh hưởng và nghĩa vụ bắt buộc.

Ví dụ khi nâng database driver:

| Rủi ro | Khả năng | Tác động | Ưu tiên kiểm thử |
|---|---|---|---|
| Mapping ngày/giờ thay đổi | Trung bình | Cao | Cao |
| Transaction hoặc rollback khác | Thấp–trung bình | Rất cao | Cao/bắt buộc |
| Connection pool không giải phóng | Trung bình | Cao | Cao |
| Một báo cáo ít dùng chậm hơn | Trung bình | Thấp–trung bình | Theo mức sử dụng |
| Startup health check thay đổi | Thấp | Cao | Cao |
| Một cảnh báo lint mới | Trung bình | Thấp | Xử lý theo policy |

### 7.2. Chọn phạm vi theo tầng

Một chiến lược thường gồm:

1. **Kiểm tra cấu hình/build:** format, schema, version, secret, dependency tree.
2. **Smoke test:** ứng dụng khởi động, health check và các endpoint cơ bản.
3. **Confirmation test:** test chứng minh thay đổi cụ thể hoạt động đúng.
4. **Targeted regression:** test các module và hành trình có quan hệ phụ thuộc.
5. **Integration/contract:** xác minh giao tiếp với database, provider, broker và API.
6. **Performance/reliability/security:** bổ sung khi thay đổi có thể tác động các thuộc tính này.
7. **Operational verification:** monitoring, alert, rollback, backup/restore và readiness.
8. **Broader regression:** chạy trước release hoặc khi mức ảnh hưởng đủ lớn.

### 7.3. Ma trận thay đổi – kiểm tra

| Thay đổi | Kiểm tra tối thiểu | Kiểm tra bổ sung theo rủi ro |
|---|---|---|
| Timeout/retry config | Kiểm tra config được nạp, smoke và test timeout | Retry, idempotency, load, queue, dependency failure |
| Connection pool | Startup, DB read/write, transaction | Concurrency, pool exhaustion, leak, DB capacity |
| Runtime/OS image | Build/startup, smoke, file/network/locale | Compatibility, security, performance, long-running |
| Database version/driver | Migration, CRUD, query, transaction | Locking, precision, backup/restore, performance |
| HTTP client library | Contract, TLS, error mapping | Timeout, redirect, retry, proxy, throughput |
| Cache library/config | Cache hit/miss, invalidation, consistency | Stampede, stale data, memory, failover |
| Logging/telemetry | Log/metric/trace xuất hiện đúng | Throughput, redaction, sampling, cardinality |
| Browser update | Core UI smoke, login, navigation | Cross-browser, storage, accessibility, visual |

Bảng là gợi ý khởi đầu. Phạm vi thật phụ thuộc hệ thống, thay đổi và rủi ro.

## 8. Chuẩn bị baseline và điều kiện so sánh trước/sau

Để biết thay đổi có cải thiện hay làm xấu hệ thống, cần một baseline có thể đối chiếu.

### 8.1. Baseline là gì?

**Baseline** là tập dữ liệu tham chiếu về trạng thái hoặc kết quả trước thay đổi, được ghi trong điều kiện cụ thể. Có thể gồm:
- build và commit;
- version dependency;
- cấu hình;
- môi trường và hạ tầng;
- dữ liệu;
- test case/run;
- kết quả latency/throughput/error;
- metric và log;
- defect đã biết;
- giới hạn hoặc ngoại lệ.

Không có baseline không có nghĩa không thể kiểm thử, nhưng làm việc so sánh trước/sau khó hơn. Khi không có baseline, hãy xác định tiêu chí độc lập từ yêu cầu, SLO hoặc test oracle đã duyệt.

### 8.2. So sánh công bằng

Để so sánh trước/sau:
- giữ workload và dataset tương đương;
- dùng cùng môi trường hoặc ghi khác biệt;
- giữ cấu hình ngoài phạm vi thay đổi;
- đo cùng metric và cửa sổ;
- lặp lại nếu có nhiễu;
- không chỉ chọn lần chạy thuận lợi;
- ghi rõ cache cold/warm và warm-up.

Nếu nâng runtime đồng thời tăng CPU, thay database và đổi workload, không thể quy toàn bộ chênh lệch hiệu năng cho runtime.

### 8.3. Ghi lại thay đổi như một bộ artifact

Một change record có thể gồm:

~~~text
Change ID: CHG-DB-042
Mục đích: Nâng database driver để hỗ trợ runtime mới
Phiên bản cũ: driver 4.x
Phiên bản mới: driver 5.x
Thay đổi kèm theo: cập nhật connection pool config
Thành phần sử dụng: order service, report worker, reconciliation job
Rủi ro: mapping ngày, transaction, pool, query performance
Baseline: build/config/test run trước thay đổi
Test plan: smoke, confirmation, targeted regression, integration, performance
Rollback: artifact và config version trước; quy trình khôi phục đã review
Owner: service owner / QA / operations
~~~

Ghi chép này giúp người khác tái hiện kết quả và hiểu chính xác điều đã thay đổi.

## 9. Thiết kế test case cho thay đổi bảo trì

Test case nên liên kết với thay đổi, rủi ro và test basis. Không viết một danh sách chung chung như “kiểm tra ứng dụng sau upgrade”.

### 9.1. Cấu trúc test case

- ID và mục tiêu.
- Change ID/build/version.
- Test basis hoặc release note liên quan.
- Thành phần và rủi ro.
- Tiền điều kiện, môi trường và cấu hình.
- Input/test data.
- Bước thực hiện.
- Expected output.
- Expected state và side effect.
- Metric hoặc ngưỡng nếu liên quan hiệu năng.
- Evidence cần lưu.
- Cleanup/rollback khi cần.

### 9.2. Ví dụ test case sau khi nâng HTTP client

| Trường | Nội dung |
|---|---|
| ID | MAINT-HTTP-RETRY-01 |
| Mục tiêu | Xác minh hành vi timeout và retry sau nâng client |
| Tiền điều kiện | Sandbox provider có thể giả lập phản hồi chậm; request có idempotency key thử |
| Input | Tạo payment request hợp lệ; provider phản hồi chậm hơn timeout cấu hình |
| Action | Gửi request; quan sát response và retry; tra cứu giao dịch provider |
| Expected output | API trả trạng thái theo contract, không tuyên bố thành công khi chưa có xác nhận |
| Expected state | Payment/order ở trạng thái có thể đối soát; không có giao dịch trùng |
| Side effect | Số lần gửi và capture tuân theo chính sách; log có correlation ID nhưng không lộ secret |
| Evidence | Request trace, client metrics, provider sandbox record, DB readback |
| Cleanup | Hủy giao dịch thử hoặc hoàn tất quy trình sandbox theo hướng dẫn |

### 9.3. Ví dụ regression sau thay đổi pool database

Các test condition:
- API đọc/ghi cơ bản.
- Transaction commit và rollback.
- Nhiều request đồng thời.
- Hết connection pool và phục hồi sau khi tải giảm.
- Worker/job sử dụng cùng pool.
- Đóng connection khi exception.
- Startup và shutdown sạch.
- Backup/restore nếu thay đổi database hoặc cấu hình liên quan.

Expected phải dựa trên contract của hệ thống. Không tự đặt số connection hoặc timeout như chuẩn chung.

## 10. Kiểm thử migration và dữ liệu hiện có

Thay đổi database, ORM, driver hoặc schema có thể ảnh hưởng dữ liệu đã tồn tại. Kiểm thử không nên chỉ tạo một database rỗng rồi chạy test mới.

### 10.1. Các lớp kiểm tra dữ liệu

- **Schema compatibility:** bảng, cột, kiểu, index, constraint.
- **Migration:** thứ tự, tính lặp an toàn, khả năng tiếp tục khi lỗi.
- **Data integrity:** số bản ghi, quan hệ, unique, nullability và invariant.
- **Read/write compatibility:** phiên bản ứng dụng cũ/mới đọc ghi dữ liệu trong giai đoạn rollout nếu kiến trúc yêu cầu.
- **Precision/encoding:** số tiền, Unicode, collation, timezone.
- **Backup/restore:** khả năng khôi phục theo quy trình.
- **Rollback/forward recovery:** trạng thái dữ liệu nếu deploy dừng giữa chừng.

### 10.2. Migration có tính phá hủy

Nếu migration đổi kiểu dữ liệu, xóa cột hoặc biến đổi giá trị:
- tạo backup hoặc snapshot theo chính sách;
- thử trên bản sao dữ liệu đại diện;
- kiểm tra số lượng và phân bố bản ghi;
- xác minh các invariant trước/sau;
- thử quy trình khôi phục;
- xác định tương thích giữa app version và schema version;
- có kế hoạch cho migration chạy lâu hoặc bị gián đoạn.

Không thực hiện destructive migration trên production chỉ dựa vào một lần chạy thành công trên dữ liệu nhỏ.

### 10.3. Expand-and-contract

Với hệ thống cần rollout liên tục, có thể dùng chiến lược:
1. **Expand:** thêm cấu trúc mới tương thích với phiên bản cũ.
2. Triển khai ứng dụng có thể đọc/ghi theo cách tương thích.
3. Chuyển dữ liệu hoặc chuyển dần traffic.
4. Xác minh mọi consumer đã dùng cấu trúc mới.
5. **Contract:** chỉ loại bỏ cấu trúc cũ khi không còn consumer phụ thuộc.

Chiến lược này giảm rủi ro phiên bản ứng dụng và schema không tương thích trong thời gian rollout. Nó cần test cả trạng thái chuyển tiếp, không chỉ trạng thái cuối.

## 11. Kiểm thử bảo mật và tương thích sau thay đổi

Một nâng cấp có thể vá lỗ hổng nhưng cũng có thể thay đổi protocol, quyền hoặc hành vi xác thực.

Cần xem:
- TLS/certificate handshake;
- token, signature và key rotation;
- authentication/authorization;
- cookie/session behavior;
- CORS và security header;
- dependency vulnerability;
- secret injection và permission;
- dữ liệu nhạy cảm trong log;
- compatibility với client/server version được hỗ trợ.

### 11.1. Kiểm tra cả luồng hợp lệ và từ chối

Ví dụ thay đổi thư viện authentication:
- người dùng hợp lệ vẫn đăng nhập được;
- token hết hạn bị từ chối;
- token sai chữ ký bị từ chối;
- role không đủ quyền không thể truy cập;
- logout/revoke có hiệu lực;
- session không bị chia sẻ sai giữa tenant;
- audit và log không chứa token.

Một thay đổi bảo mật không nên chỉ kiểm tra rằng login thành công. Các nhánh từ chối là phần thiết yếu của contract.

### 11.2. Tương thích ngược và tương thích tiến

- **Backward compatibility:** phiên bản mới có thể tiếp tục hỗ trợ client hoặc dữ liệu cũ theo cam kết.
- **Forward compatibility:** thành phần cũ có thể xử lý dữ liệu/giao thức mới trong giới hạn đã thiết kế.

Không phải hệ thống nào cũng yêu cầu cả hai. Cần xác định phiên bản được hỗ trợ và kiểm các tổ hợp thực tế trong ma trận tương thích.

## 12. Kiểm thử hiệu năng và độ ổn định sau thay đổi

Thay đổi pool, runtime, cache, driver, network hoặc thư viện có thể làm hiệu năng thay đổi dù chức năng vẫn pass.

### 12.1. Chọn metric theo thay đổi

| Thay đổi | Metric nên theo dõi |
|---|---|
| Runtime/GC | CPU, memory, allocation, GC pause, latency |
| Database driver/pool | Connection wait, pool utilization, query latency, lock |
| HTTP client | Connection reuse, DNS/TLS time, timeout, retry, error |
| Cache | Hit ratio, eviction, stale read, memory |
| Worker count/queue | Queue depth, lag, processing time, retry |
| Container/OS | Startup time, resource limit, file/network behavior |
| Logging/telemetry | CPU, I/O, log volume, sampling, latency overhead |

### 12.2. So sánh baseline

Dùng workload và dữ liệu tương đương để so:
- p50/p95/p99;
- throughput thành công;
- error rate;
- CPU/memory;
- connection/pool wait;
- queue depth/lag;
- thời gian startup và phục hồi.

Một thay đổi có thể cải thiện p50 nhưng làm p99 xấu đi. Cần đọc phân phối và hành vi dưới tải, không chỉ average.

### 12.3. Kiểm tra thời gian dài và phục hồi

Nếu thay đổi ảnh hưởng quản lý tài nguyên:
- chạy soak test đủ lâu;
- quan sát memory/connection/queue trend;
- kiểm tra restart và rolling deployment;
- xác minh worker không xử lý message hai lần ngoài contract;
- kiểm tra hệ thống hồi phục sau khi dependency trở lại;
- xác minh alert và runbook.

## 13. Quy trình kiểm thử bảo trì từ đầu đến cuối

### 13.1. Trước khi thay đổi

1. Ghi change request, mục đích và phạm vi.
2. Xác định version/configuration hiện tại và mục tiêu.
3. Đọc release notes, dependency tree và tài liệu liên quan.
4. Thực hiện impact analysis.
5. Xác định rủi ro, test condition và acceptance criteria.
6. Lưu baseline cần thiết.
7. Chuẩn bị môi trường, dữ liệu, công cụ và phương án rollback.
8. Thống nhất owner và điều kiện dừng.

### 13.2. Trong khi thay đổi

- Áp dụng thay đổi trong nhánh/build/môi trường kiểm soát.
- Kiểm tra cấu hình và artifact đúng version.
- Chạy lint/type/build/scan nếu phù hợp.
- Chạy smoke và confirmation test.
- Chạy targeted regression theo impact map.
- Chạy integration, performance, security hoặc migration test theo rủi ro.
- Thu log, trace, metric và test report.
- Ghi nhận mọi sai khác so với kế hoạch.

### 13.3. Trước triển khai rộng

- Xác nhận các tiêu chí bắt buộc đạt.
- Đánh giá defect và rủi ro còn lại.
- Kiểm tra rollback/restore hoặc forward recovery.
- Xác nhận monitoring, alert và owner trực.
- Chuẩn bị rollout có giới hạn/canary nếu phù hợp.
- Thống nhất ngưỡng dừng hoặc quay lui.
- Có người có thẩm quyền quyết định.

### 13.4. Sau triển khai

- Smoke test trong phạm vi được phép.
- Theo dõi error rate, latency, saturation và business metric.
- So sánh với baseline production.
- Kiểm tra log/trace và alert.
- Xác nhận giao dịch, dữ liệu và job nền.
- Giữ khả năng rollback trong thời gian quan sát nếu kế hoạch yêu cầu.
- Đóng change khi có đủ bằng chứng và lưu kết quả.

### 13.5. Sơ đồ quy trình

~~~mermaid
flowchart TD
  A["Change request"] --> B["Impact analysis và risk assessment"]
  B --> C["Baseline, test plan và rollback"]
  C --> D["Thay đổi trong môi trường kiểm soát"]
  D --> E["Config/build/security checks"]
  E --> F["Smoke + confirmation tests"]
  F --> G["Targeted regression và test chuyên sâu"]
  G --> H{"Exit criteria đạt?"}
  H -- "Chưa" --> I["Điều tra, sửa hoặc rollback"]
  I --> D
  H -- "Đạt" --> J["Triển khai có kiểm soát"]
  J --> K["Production verification và monitoring"]
  K --> L{"Ngưỡng vận hành đạt?"}
  L -- "Không" --> M["Dừng rollout / rollback / phục hồi"]
  L -- "Có" --> N["Đóng change và lưu bằng chứng"]
~~~

## 14. Xử lý kết quả không đạt và quyết định rollback

Không phải mọi regression đều cần rollback toàn bộ; cũng không phải mọi lỗi nhỏ đều có thể bỏ qua. Quyết định phụ thuộc tác động, khả năng khắc phục, phạm vi và mức an toàn dữ liệu.

### 14.1. Phân loại kết quả

- **Pass:** tiêu chí trong phạm vi đạt, bằng chứng đủ.
- **Fail:** quan sát sai khác với expected hoặc ngưỡng bắt buộc.
- **Blocked:** không thể thực hiện do môi trường, quyền hoặc dependency.
- **Inconclusive:** đã thực hiện nhưng bằng chứng chưa đủ để kết luận.
- **Not run:** chưa thực hiện, cần ghi lý do và rủi ro.

Không đánh dấu blocked hoặc inconclusive thành pass để giữ lịch.

### 14.2. Khi nào cần dừng rollout hoặc rollback?

Có thể cần dừng hoặc rollback khi:
- lỗi dữ liệu hoặc giao dịch có tác động nghiêm trọng;
- authentication/authorization không còn đúng;
- tỷ lệ lỗi/latency vượt ngưỡng vận hành;
- migration làm mất hoặc sai dữ liệu;
- dependency mới không tương thích với thành phần quan trọng;
- hệ thống không thể phục hồi hoặc quan sát;
- có nguy cơ tiếp tục làm tăng tác động nếu rollout mở rộng.

Điều kiện cụ thể phải được xác định trước. Một rollback code không tự khôi phục dữ liệu đã migration; cần kiểm tra backward compatibility và phương án phục hồi dữ liệu.

### 14.3. Rollback cũng cần được kiểm thử

Cần biết:
- artifact và config version nào sẽ được khôi phục;
- schema mới có tương thích với app cũ không;
- dữ liệu phát sinh sau deploy có bị mất khi quay lui không;
- queue/event đang xử lý được giải quyết thế nào;
- secret/certificate đã rotate có còn dùng được không;
- ai thực hiện và ai xác nhận;
- sau rollback cần smoke/regression nào.

Nếu không thể rollback an toàn, có thể cần phương án roll-forward hoặc migration bù. Không nên coi nút rollback là bằng chứng rằng hệ thống có thể phục hồi.

## 15. Ví dụ xuyên suốt: nâng cấp database driver

### 15.1. Bối cảnh

Một dịch vụ đặt lịch nâng database driver từ phiên bản 4.x lên 5.x để hỗ trợ runtime mới. Đồng thời nhóm điều chỉnh connection pool từ 20 lên 40 kết nối.

Các rủi ro:
- mapping timestamp thay đổi;
- transaction/rollback khác;
- connection không được giải phóng;
- query plan hoặc hiệu năng thay đổi;
- database bị quá tải khi số connection tăng;
- job nền dùng chung pool gặp lỗi;
- startup health check thay đổi.

### 15.2. Impact analysis

| Thành phần | Ảnh hưởng cần xem | Bằng chứng dự kiến |
|---|---|---|
| Booking API | Tạo, đọc, cập nhật lịch | API response và DB readback |
| Availability query | Query theo thời gian/zone | Boundary test và query result |
| Cancellation | Transaction, rollback và side effect | State trước/sau, audit |
| Report worker | Query dài và pool dùng chung | Job result, queue lag, connection metric |
| Reconciliation | Đối chiếu dữ liệu cũ | Count, aggregate và invariant |
| Startup/health | Khởi tạo pool và readiness | Log, health endpoint |
| Database | Connection, lock, I/O | DB dashboard, query plan |

### 15.3. Test plan rút gọn

1. Xác minh artifact, driver version, lockfile và config.
2. Chạy smoke: startup, health, kết nối DB, CRUD.
3. Confirmation test: trường timestamp từng gặp lỗi ở driver cũ.
4. Regression: booking, reschedule, cancellation, report và reconciliation.
5. Integration: transaction commit/rollback, connection error, retry.
6. Concurrency: nhiều request giữ cùng slot.
7. Performance: cùng workload trước/sau, so p95/p99, throughput và pool wait.
8. Soak: theo dõi connection và memory trong thời gian đủ đại diện.
9. Operational: restart, rolling deploy, readiness, alert và rollback.
10. Báo cáo kết quả và quyết định rollout.

### 15.4. Ví dụ kết quả giả định

| Chỉ số | Baseline | Sau thay đổi | Nhận xét |
|---|---:|---:|---|
| Startup time | 18 giây | 21 giây | Tăng 3 giây, cần đối chiếu ngưỡng |
| API p95 | 280 ms | 310 ms | Xấu hơn nhẹ |
| API p99 | 650 ms | 1.200 ms | Đuôi latency tăng đáng kể |
| Successful throughput | 180 RPS | 178 RPS | Gần baseline |
| Pool wait p95 | 12 ms | 190 ms | Chờ connection tăng |
| Connection leak | Không phát hiện | Không phát hiện trong cửa sổ đo | Chưa chứng minh không có leak dài hạn |
| Data integrity | Đạt | Đạt trong tập kiểm | Phạm vi dữ liệu đã kiểm cần nêu |

Không thể kết luận thay đổi đạt chỉ vì throughput gần như giữ nguyên. p99 và pool wait xấu đi; nhóm cần điều tra connection lifecycle, transaction duration, query và tác động của pool size. Nếu startup time vẫn trong ngưỡng đã duyệt, đó có thể là chênh lệch chấp nhận được; nếu không, cần xử lý.

### 15.5. Kết luận mẫu

> **Chưa đủ điều kiện mở rộng rollout.** Smoke và confirmation test đạt; các luồng booking và cancellation đạt trong tập dữ liệu đã kiểm. Tuy nhiên p99 tăng từ 650 ms lên 1.200 ms và pool wait p95 tăng từ 12 ms lên 190 ms. Chưa phát hiện connection leak trong cửa sổ đo, nhưng chưa đủ thời gian để kết luận về tải kéo dài. Cần điều tra pool/transaction, chạy lại performance và soak test, sau đó đối chiếu exit criteria trước khi triển khai rộng.

## 16. Những sai lầm thường gặp khi kiểm thử bảo trì

| Sai lầm | Vì sao nguy hiểm | Cách làm tốt hơn |
|---|---|---|
| Cho rằng không đổi code thì không cần test | Config/runtime/dependency vẫn thay đổi hành vi | Đánh giá mọi change theo impact và risk |
| Chỉ chạy smoke test | Smoke không bao phủ tương thích, transaction hoặc regression | Kết hợp confirmation và targeted regression |
| Chỉ chạy lại test đã fail | Không phát hiện tác dụng phụ ở vùng khác | Bổ sung regression theo dependency map |
| Nâng nhiều dependency cùng lúc | Khó xác định thay đổi nào gây lỗi | Chia thay đổi hoặc ghi rõ tổ hợp và baseline |
| Không đọc release notes | Bỏ sót breaking change và default mới | Review changelog, migration guide và dependency tree |
| Chỉ test trên DB rỗng | Bỏ qua dữ liệu cũ và migration | Dùng bản sao dữ liệu đại diện và kiểm invariant |
| Không kiểm cấu hình thực tế sau deploy | Config có thể bị override hoặc không được nạp | Readback/verification theo cơ chế an toàn |
| Không so sánh baseline | Không biết hiệu năng tốt/xấu đi bao nhiêu | Giữ workload, dataset và môi trường tương đương |
| Chỉ nhìn average latency | Che p95/p99 và saturation | Xem phân phối, throughput, error và resource |
| Bỏ qua rollback | Có thể không phục hồi được sau migration hoặc secret rotation | Test rollback/restore hoặc roll-forward |
| Đóng change khi còn blocked test | Quyết định dựa trên bằng chứng thiếu | Ghi giới hạn, owner và chấp nhận rủi ro đúng thẩm quyền |
| Suppress cảnh báo dependency rộng | Che cả vấn đề mới trong tương lai | Suppression có scope, lý do, owner và thời hạn |

## 17. Bài thực hành: thay đổi runtime và thư viện HTTP client

### Bối cảnh

Một hệ thống thương mại điện tử thực hiện hai thay đổi trong cùng một release:
- Nâng runtime lên phiên bản mới.
- Nâng HTTP client library lên phiên bản mới.
- Timeout kết nối provider thay đổi từ 2 giây lên 4 giây.
- Retry tối đa vẫn là 2 lần nhưng backoff được thay đổi.

Các hành trình sử dụng client:
- checkout và thanh toán;
- hoàn tiền;
- gửi webhook;
- đồng bộ trạng thái đơn;
- job đối soát.

Nhóm có staging và sandbox provider. Production nhận lượng giao dịch lớn hơn staging; chưa có baseline performance chi tiết cho job đối soát.

### 17.1. Nhiệm vụ

1. Liệt kê direct và transitive dependency cần xem.
2. Lập impact map cho năm hành trình sử dụng HTTP client.
3. Phân biệt confirmation test với regression test trong tình huống này.
4. Viết test condition cho timeout, retry, callback chậm và idempotency.
5. Chọn metric để so sánh trước/sau.
6. Nêu cách kiểm tra compatibility giữa runtime, HTTP client và provider sandbox.
7. Xác định điều kiện dừng rollout.
8. Viết kết luận nếu checkout đạt nhưng job đối soát chưa có baseline và chưa test đủ lâu.

### 17.2. Gợi ý đáp án

**Dependency cần xem:**
- HTTP client trực tiếp;
- adapter/wrapper nội bộ;
- package TLS, connection pool, serialization và retry được kéo theo;
- runtime và thư viện hệ thống;
- proxy/service mesh nếu tham gia đường kết nối.

**Impact map:**
- Checkout: response, timeout, retry, giao dịch trùng.
- Refund: amount, retry, trạng thái chưa xác định, đối soát.
- Webhook: signature, delivery, retry và duplicate.
- Order sync: ordering, stale state, throughput.
- Reconciliation: batch duration, pagination, timeout và completeness.

**Confirmation:** tái chạy test đã chứng minh timeout hoặc lỗi tương thích ở phiên bản trước, xác nhận hành vi mới đúng tiêu chí. **Regression:** kiểm các hành trình khác dùng cùng client và các side effect như payment, refund, webhook, order state.

**Test condition:**
- Provider phản hồi nhanh hơn timeout: xử lý theo contract.
- Provider phản hồi chậm hơn timeout: trạng thái không được xác nhận thành công giả.
- Response mất sau khi provider đã xử lý: retry không tạo giao dịch trùng.
- Callback đến trễ hoặc lặp: state cuối đúng và side effect không lặp trái phép.
- Retry đạt giới hạn: lỗi được phân loại, trace đủ và queue không tăng vô hạn.

**Metric:** p50/p95/p99, successful throughput, timeout/error breakdown, connection reuse, handshake time, retry count, queue lag, worker completion time, CPU/memory và provider latency.

**Compatibility:** build đúng runtime/client, kiểm handshake TLS, request/response schema, proxy, authentication, timeout, redirect và error mapping trong sandbox. Ghi rõ sandbox không đại diện đầy đủ production.

**Điều kiện dừng:** giao dịch trùng/mất, sai amount, trạng thái không nhất quán, security failure, error/latency vượt ngưỡng, queue backlog không phục hồi hoặc monitoring không hoạt động.

**Kết luận khi job chưa đủ bằng chứng:** không tuyên bố toàn bộ release đạt. Ghi checkout đã kiểm đạt trong phạm vi, job đối soát blocked/chưa đủ bằng chứng do thiếu baseline và cửa sổ soak; mô tả rủi ro, owner, phép kiểm còn thiếu và yêu cầu người có thẩm quyền quyết định trước khi mở rộng rollout.

### Câu hỏi tự kiểm tra

1. Vì sao thay đổi cấu hình hoặc thư viện vẫn cần kiểm thử bảo trì?
2. Confirmation testing khác regression testing như thế nào?
3. Impact analysis giúp chọn phạm vi test ra sao?
4. Vì sao phải kiểm tra các cấu hình có tương tác với nhau?
5. Nâng cấp package trực tiếp có thể ảnh hưởng dependency gián tiếp thế nào?
6. Vì sao test trên database rỗng chưa đủ cho migration?
7. Baseline cần chứa những thông tin nào để so sánh có ý nghĩa?
8. Khi nào cần bổ sung performance, security hoặc soak test?
9. Vì sao rollback cũng cần được kiểm thử?
10. Một test bị blocked có thể được báo cáo là pass không?

**Định hướng trả lời:** (1) Runtime, config và dependency có thể đổi hành vi dù source code nghiệp vụ không đổi. (2) Confirmation kiểm thay đổi cụ thể; regression tìm tác dụng phụ ở hành vi hiện có. (3) Lần theo thành phần, dependency, dữ liệu, tích hợp và thuộc tính chất lượng bị ảnh hưởng. (4) Timeout, pool, retry, queue và gateway có thể tạo hành vi khác khi kết hợp. (5) Package trực tiếp có thể kéo phiên bản mới của dependency bậc hai. (6) Không đại diện dữ liệu cũ, quan hệ, migration và invariant. (7) Build, version, config, environment, data, workload, test result và metric. (8) Khi thay đổi có thể tác động tài nguyên, protocol, bảo mật hoặc độ ổn định. (9) Vì code rollback không tự khôi phục dữ liệu, queue, secret hoặc trạng thái bên ngoài. (10) Không; phải ghi blocked và rủi ro chưa có bằng chứng.

## 18. Checklist kiểm thử bảo trì

**Trước thay đổi**
- [ ] Change request, mục đích và phạm vi đã rõ?
- [ ] Phiên bản/configuration cũ và mới được ghi?
- [ ] Release notes, breaking changes và dependency tree đã review?
- [ ] Impact map và risk assessment có owner?
- [ ] Baseline phù hợp đã lưu?
- [ ] Test data, environment và sandbox đã chuẩn bị?
- [ ] Acceptance/exit criteria và điều kiện dừng đã thống nhất?
- [ ] Rollback/restore hoặc roll-forward plan đã review?

**Trong kiểm thử**
- [ ] Cấu hình/artifact đúng version và đúng môi trường?
- [ ] Smoke và confirmation test đã chạy?
- [ ] Regression được chọn theo dependency và rủi ro?
- [ ] Migration và dữ liệu cũ được kiểm nếu liên quan?
- [ ] Compatibility, security và performance được kiểm khi cần?
- [ ] Output, state, side effect và business invariant được xác minh?
- [ ] Log, trace, metric và test result có thể truy vết?
- [ ] Blocked, inconclusive và not run được ghi rõ?

**Trước và sau rollout**
- [ ] Exit criteria bắt buộc đạt hoặc có quyết định chấp nhận hợp lệ?
- [ ] Monitoring, alert, owner trực và runbook sẵn sàng?
- [ ] Có canary/rollout giới hạn nếu phù hợp?
- [ ] Ngưỡng dừng và rollback được xác định?
- [ ] Sau triển khai đã chạy smoke/production verification được phép?
- [ ] Metric thực tế được so với baseline và SLO?
- [ ] Giao dịch, dữ liệu, queue và job nền được kiểm?
- [ ] Change report lưu kết quả, giới hạn, rủi ro và hành động tiếp theo?

---

**Ghi nhớ:** Kiểm thử bảo trì cần được kích hoạt khi cấu hình, môi trường, runtime, database hoặc thư viện thay đổi, kể cả khi mã nghiệp vụ không đổi. Hãy bắt đầu bằng **impact analysis**, phân biệt **confirmation testing** với **regression testing**, giữ baseline có thể so sánh và chọn phạm vi theo rủi ro. Kiểm tra không chỉ startup hay một luồng happy path mà còn tương thích, dữ liệu, transaction, retry, hiệu năng, bảo mật và vận hành khi phù hợp. Chỉ kết luận đạt khi điều kiện đo, bằng chứng và giới hạn được ghi rõ; rollback/restore cũng phải có phương án đã kiểm chứng.
