# Feature flag và tập cấu hình cần được xác minh

Một lần chạy kiểm thử chỉ có ý nghĩa khi phần mềm được thực thi với đúng cấu hình và trạng thái tính năng dự kiến. Cùng một build có thể cho kết quả khác nhau khi feature flag được bật hoặc tắt, khi một dịch vụ trỏ tới sandbox hay hệ thống thật, hoặc khi timeout, locale, quyền truy cập và các tham số vận hành thay đổi. Nếu nhóm chỉ ghi nhận số build mà không biết cấu hình hiệu lực, kết quả có thể khó tái hiện và dễ dẫn đến kết luận sai.

**Feature flag** là cơ chế điều khiển một hành vi hoặc đường đi của ứng dụng trong lúc chạy. **Tập cấu hình** là nhóm giá trị cấu hình được quản lý như một đơn vị cho một môi trường, mục tiêu hoặc lần triển khai. Cả hai đều có thể làm thay đổi hành vi quan sát được, vì vậy cần được xem là một phần của điều kiện kiểm thử.

Bài học này tập trung vào cách xác định cấu hình cần kiểm tra, xác minh giá trị hiệu lực, thiết kế ma trận feature flag, quản lý thay đổi trong CI/CD và lưu bằng chứng đủ để tái lập kết quả. Mục tiêu không phải là kiểm tra mọi tổ hợp có thể có, mà là chọn các trạng thái quan trọng theo yêu cầu và rủi ro.

Sau bài học, người học có thể:

- Phân biệt feature flag, cấu hình tĩnh, cấu hình động và secret.
- Xác định tập cấu hình có hiệu lực cho một lần chạy.
- Thiết kế trường hợp kiểm thử cho flag bật, tắt, nhắm mục tiêu và tình huống lỗi.
- Xác minh schema, giá trị, nguồn cấu hình và quan hệ phụ thuộc.
- Tổ chức kiểm thử cấu hình trong pipeline và khi triển khai theo từng giai đoạn.
- Phát hiện configuration drift và xử lý thay đổi ngoài dự kiến.
- Lưu bằng chứng về cấu hình mà không làm lộ thông tin nhạy cảm.
- Quản lý vòng đời flag để tránh tích lũy trạng thái cũ và tổ hợp khó kiểm soát.

## 1. Feature flag và tập cấu hình trong vận hành kiểm thử

### 1.1. Feature flag là gì?

Feature flag (còn gọi là feature toggle) là một điều kiện cho phép ứng dụng chọn hành vi tại thời điểm chạy. Một flag có thể điều khiển việc bật tính năng mới, chuyển sang một thuật toán, giới hạn một chức năng cho nhóm người dùng, hoặc tắt nhanh một thành phần đang gây sự cố.

Flag đơn giản có thể có hai trạng thái bật/tắt. Flag nâng cao có thể có nhiều biến thể hoặc quy tắc nhắm mục tiêu theo người dùng, tenant, khu vực, vai trò, thiết bị hoặc tỷ lệ phần trăm lưu lượng. Vì vậy, kiểm thử flag cần xác định cả giá trị flag và ngữ cảnh đánh giá.

Một số nhóm flag thường gặp:

| Nhóm flag | Mục đích | Ví dụ |
|---|---|---|
| Release toggle | Phát hành tính năng khi mã đã triển khai nhưng chưa mở cho mọi người dùng | Bật giao diện thanh toán mới cho nhóm QA |
| Operational toggle | Điều khiển khả năng vận hành hoặc tắt một chức năng khi có sự cố | Tắt xử lý ảnh nền khi hàng đợi quá tải |
| Experiment toggle | Phân phối các biến thể để so sánh hành vi | Chia nhóm A/B cho hai cách trình bày |
| Permission hoặc entitlement toggle | Điều khiển khả năng sử dụng theo gói dịch vụ hoặc điều kiện được cấp | Mở báo cáo nâng cao cho tenant đủ điều kiện |

Các nhóm này có rủi ro khác nhau. Flag phục vụ quyền truy cập cần được kiểm tra cùng cơ chế authorization phía máy chủ. Flag chỉ ẩn nút trên giao diện không thể thay thế kiểm tra quyền đối với API hoặc dữ liệu.

### 1.2. Tập cấu hình là gì?

Tập cấu hình (configuration set) là một tập hợp các giá trị được quản lý cùng nhau và có thể xác định phiên bản. Nó có thể bao gồm:

- Tham số ứng dụng như timeout, giới hạn số lượng, locale và múi giờ.
- Endpoint và chế độ kết nối tới dịch vụ phụ thuộc.
- Feature flag mặc định và quy tắc nhắm mục tiêu.
- Thiết lập logging, tracing, retry và connection pool.
- Tham chiếu tới secret được cấp từ kho quản lý bí mật.
- Phiên bản schema, migration hoặc cấu hình tương thích.

Tập cấu hình cần gắn với môi trường và mục đích sử dụng. Ví dụ, một tập cấu hình staging có thể sử dụng cổng thanh toán sandbox, dữ liệu tổng hợp và một flag thử nghiệm đang bật. Tập cấu hình production có thể dùng endpoint, giới hạn và chính sách rollout khác.

Không phải mọi hệ thống đều đóng gói các giá trị này trong một file. Cấu hình có thể đến từ file, biến môi trường, hệ thống quản lý cấu hình, nền tảng triển khai hoặc dịch vụ quản lý feature flag. Điều quan trọng là nhóm xác định được giá trị hiệu lực cuối cùng và nguồn tạo ra giá trị đó.

### 1.3. Phân biệt các thành phần cấu hình

| Thành phần | Đặc điểm | Cách kiểm tra |
|---|---|---|
| Default trong ứng dụng | Giá trị dự phòng được định nghĩa trong mã hoặc schema | Xác nhận đúng khi không có override |
| Cấu hình theo môi trường | Giá trị riêng cho development, staging hoặc production | Kiểm tra đúng môi trường và phiên bản |
| Cấu hình triển khai | Giá trị được truyền khi deploy hoặc khởi động | Đối chiếu với manifest và kết quả triển khai |
| Cấu hình động | Có thể thay đổi khi ứng dụng đang chạy | Ghi nhận thời điểm, phiên bản và trạng thái hiệu lực |
| Feature flag | Quyết định hành vi theo giá trị hoặc ngữ cảnh | Kiểm tra trạng thái, quy tắc targeting và fallback |
| Secret | Thông tin xác thực hoặc khóa nhạy cảm | Xác minh tham chiếu và khả năng truy cập; không in giá trị |

Secret không nên được đưa trực tiếp vào tập cấu hình có thể đọc công khai hoặc lưu trong artifact kiểm thử. Tập cấu hình chỉ nên chứa tham chiếu tới secret và thông tin phiên bản cần thiết để truy vết.

## 2. Xác định cấu hình hiệu lực

Một hệ thống có thể nhận cấu hình từ nhiều nguồn. Nếu không có quy tắc ưu tiên rõ ràng, nhóm có thể nhìn thấy một giá trị trong file nhưng ứng dụng lại sử dụng giá trị khác.

### 2.1. Liệt kê nguồn cấu hình

Trước khi kiểm thử, lập danh sách các nguồn có thể ảnh hưởng tới hành vi:

- Giá trị mặc định trong ứng dụng hoặc thư viện.
- File cấu hình được quản lý trong repository.
- File hoặc manifest riêng cho môi trường.
- Biến môi trường được cấp cho tiến trình.
- Tham số triển khai hoặc cấu hình của nền tảng điều phối.
- Hệ thống quản lý cấu hình động.
- Dịch vụ feature flag và quy tắc targeting.
- Tham số theo request, tenant, người dùng hoặc phiên làm việc.

Thứ tự ưu tiên giữa các nguồn phụ thuộc kiến trúc của sản phẩm. Không có một thứ tự chung áp dụng cho mọi hệ thống. Nhóm phát triển cần ghi rõ nguồn nào ghi đè nguồn nào, trường hợp nào bị cấm ghi đè và cách ứng dụng xử lý khi nguồn không khả dụng.

### 2.2. Ghi nhận giá trị hiệu lực thay vì chỉ ghi file nguồn

Ví dụ, file cấu hình khai báo timeout là 3.000 ms nhưng biến môi trường khi triển khai đặt thành 5.000 ms. Nếu báo cáo chỉ đính kèm file, người điều tra có thể hiểu sai điều kiện thực thi.

Một bản ghi cấu hình hiệu lực nên chứa:

- Tên khóa cấu hình.
- Giá trị hiệu lực đã được lọc an toàn.
- Nguồn cung cấp giá trị hoặc lớp ưu tiên đã áp dụng.
- Phiên bản hoặc mã định danh của tập cấu hình.
- Thời điểm lấy snapshot.
- Trạng thái xác thực schema và các quy tắc liên trường.

Với secret, chỉ ghi tên tham chiếu, phiên bản secret hoặc trạng thái đã nạp thành công. Không ghi giá trị secret, token, mật khẩu hay nội dung chứng chỉ riêng tư.

### 2.3. Phiên bản hóa tập cấu hình

Mỗi tập cấu hình được dùng cho một đợt kiểm thử nên có mã hoặc phiên bản ổn định. Khi giá trị thay đổi, cần tạo phiên bản mới hoặc ghi nhận thay đổi theo cơ chế quản lý đã thống nhất.

Ví dụ:

    config_set_id: checkout-staging-v4
    environment: staging
    application_config_version: app-config-2026.12.11.2
    feature_flag_snapshot: flags-staging-184
    secret_references:
      payment_api_key:
        reference: secret://staging/payment-api-key
        version: "12"

Các giá trị trên chỉ minh họa cấu trúc. Hệ thống thực tế cần dùng định dạng tham chiếu secret và mã phiên bản do nền tảng của nhóm hỗ trợ.

Không chỉnh sửa âm thầm một tập cấu hình đã được dùng làm bằng chứng cho lần chạy cũ. Khi thay đổi, ghi lại người thay đổi, lý do, thời điểm, giá trị trước/sau đã lọc an toàn và các lần chạy bị ảnh hưởng.

### 2.4. Snapshot và cấu hình động

Cấu hình động và feature flag có thể đổi trong khi một bộ kiểm thử đang chạy. Điều này tạo ra tình huống hai case trong cùng một run nhưng lại sử dụng trạng thái khác nhau.

Để tránh kết quả không xác định:

- Chụp snapshot cấu hình và flag trước khi chạy.
- Nếu hệ thống hỗ trợ, ghim phiên bản cấu hình trong suốt test run.
- Nếu không thể ghim, ghi nhận sự kiện thay đổi và thời điểm áp dụng.
- Ghi rõ ngữ cảnh đánh giá flag như tenant, user group hoặc request context.
- Không đưa dữ liệu nhạy cảm của người dùng vào báo cáo.
- Khi một flag thay đổi giữa run, phân biệt các case chạy trước và sau thay đổi.

Một test run cần có đủ thông tin để trả lời: tại thời điểm case được thực thi, ứng dụng đã nhìn thấy cấu hình và flag nào?

## 3. Thiết kế tập cấu hình có thể xác minh

Một tập cấu hình tốt cần có cấu trúc, quy tắc và tiêu chí hợp lệ rõ ràng. Chỉ lưu một file với nhiều giá trị không tự động làm cho cấu hình an toàn hoặc đúng.

### 3.1. Schema và trường bắt buộc

Xác định schema cho từng nhóm cấu hình:

- Tên khóa và kiểu dữ liệu.
- Trường bắt buộc và trường tùy chọn.
- Giá trị mặc định.
- Miền giá trị, giới hạn và đơn vị.
- Giá trị enum được chấp nhận.
- Quan hệ giữa các trường.
- Chính sách khi thiếu, sai kiểu hoặc có khóa không được hỗ trợ.

Ví dụ, timeout phải là số nguyên dương trong giới hạn được quy định; số lần retry không được âm; endpoint phải có scheme và hostname hợp lệ; môi trường production không được trỏ tới sandbox nếu chính sách không cho phép.

### 3.2. Kiểm tra quan hệ giữa các khóa

Một số giá trị chỉ hợp lệ khi kết hợp với nhau. Ví dụ:

- Nếu payment provider là sandbox, endpoint phải trỏ tới sandbox.
- Nếu flag checkout mới được bật, phiên bản API phụ thuộc phải hỗ trợ hợp đồng tương ứng.
- Nếu có retry, tổng thời gian chờ dự kiến của các lần thử và khoảng nghỉ phải nằm trong ngân sách thời gian của request gọi.
- Nếu bật tính năng lưu trữ, bucket hoặc storage class phải được khai báo.
- Nếu dùng locale cụ thể, định dạng tiền và múi giờ phải phù hợp với yêu cầu kiểm thử.

Các điều kiện này nên được thể hiện thành validation có thể chạy trước khi bắt đầu test. Tránh để một tổ hợp cấu hình sai chỉ được phát hiện sau khi nhiều bài kiểm thử nghiệp vụ đã chạy.

### 3.3. Kiểm tra drift giữa cấu hình mong muốn và thực tế

Configuration drift xảy ra khi cấu hình đang chạy khác với cấu hình được phê duyệt hoặc mong đợi. Nguyên nhân có thể là chỉnh sửa thủ công, biến môi trường cũ, rollout chưa đồng bộ, cache chưa cập nhật hoặc một job triển khai dùng nhầm manifest.

Để phát hiện drift:

1. Xác định tập cấu hình và phiên bản mong muốn.
2. Lấy snapshot cấu hình hiệu lực từ ứng dụng hoặc nền tảng.
3. Chuẩn hóa các giá trị có thể so sánh.
4. So sánh các khóa quan trọng và phân loại khác biệt.
5. Ghi lại nguồn của giá trị khác biệt và mức độ ảnh hưởng.
6. Chặn test nếu khác biệt vi phạm điều kiện bắt buộc.

Không nên so sánh các secret bằng cách ghi giá trị ra báo cáo. Có thể so sánh tham chiếu, phiên bản secret hoặc trạng thái nạp theo cơ chế an toàn.

### 3.4. Ví dụ một tập cấu hình kiểm thử

    config_set_id: checkout-staging-v4
    environment: staging
    application:
      locale: vi-VN
      timezone: Asia/Ho_Chi_Minh
      request_timeout_ms: 3000
      retry_limit: 1
    integrations:
      payment_provider: sandbox
      payment_endpoint: https://sandbox.example.test
    feature_flags:
      coupon_v2:
        default: false
        targeting:
          qa_tenant:
            enabled: true
      checkout_summary:
        default: true
    secrets:
      payment_api_key_ref: secret://staging/payment-api-key

Đây là ví dụ minh họa. Không dùng endpoint giả định trong môi trường thật. Giá trị, khóa và quy tắc targeting cần được điều chỉnh theo schema của ứng dụng. Secret chỉ được tham chiếu, không lưu giá trị trực tiếp.

## 4. Thiết kế kiểm thử feature flag

Kiểm thử flag cần xác nhận cả hai nhánh hành vi và cách hệ thống quyết định nhánh nào áp dụng cho một ngữ cảnh cụ thể.

### 4.1. Các trạng thái cần xem xét

Với flag boolean, tối thiểu cần xác định:

- Bật: đường đi mới được sử dụng và đáp ứng yêu cầu.
- Tắt: đường đi cũ hoặc hành vi dự phòng vẫn hoạt động đúng.
- Không có giá trị: ứng dụng áp dụng default đã quy định.
- Không đọc được dịch vụ flag: ứng dụng áp dụng fallback an toàn đã thiết kế.
- Giá trị không hợp lệ hoặc flag chưa được khai báo: xử lý theo hợp đồng, có log và không gây hành vi bất ngờ.

Không có một fallback đúng cho mọi flag. Flag điều khiển quyền hoặc thao tác nhạy cảm thường cần mặc định an toàn theo chính sách bảo mật. Flag điều khiển một giao diện thử nghiệm có thể có fallback khác. Nhóm cần ghi rõ hành vi dự kiến cho từng flag.

### 4.2. Kiểm tra targeting

Nếu flag áp dụng theo nhóm, cần xác định các ngữ cảnh được phép và không được phép:

| Case ID | Ngữ cảnh | Kết quả flag mong đợi |
|---|---|---|
| FLAG-TARGET-001 | Tenant QA được nhắm mục tiêu | Bật |
| FLAG-TARGET-002 | Tenant ngoài danh sách | Tắt |
| FLAG-TARGET-003 | Người dùng không có thuộc tính cần thiết | Theo default |
| FLAG-TARGET-004 | Vai trò không đủ điều kiện | Flag không bật cho vai trò này; API vẫn từ chối nếu yêu cầu vượt quyền |
| FLAG-TARGET-005 | Request không có context hợp lệ | Fallback đã định nghĩa |

Kiểm tra targeting phải dùng dữ liệu kiểm thử có kiểm soát. Không dựa vào tài khoản cá nhân hoặc một nhóm người dùng đang thay đổi ngoài quy trình. Nếu flag dùng tỷ lệ phần trăm, cần xác định cách phân nhóm ổn định và cách ghi nhận cohort trong báo cáo.

### 4.3. Kiểm tra tính nhất quán giữa các thành phần

Một flag có thể được đọc bởi frontend, API gateway và nhiều dịch vụ backend. Nếu mỗi thành phần nhận trạng thái khác nhau, người dùng có thể thấy giao diện mới nhưng API lại xử lý theo hợp đồng cũ.

Cần kiểm tra:

- Tất cả thành phần liên quan dùng đúng key và kiểu flag.
- Phiên bản cấu hình flag tương thích giữa các dịch vụ.
- Cách cập nhật và cache flag được hiểu thống nhất.
- Thời gian lan truyền thay đổi nằm trong giới hạn đã định nghĩa.
- Khi một dịch vụ chưa cập nhật, hệ thống xử lý theo chính sách tương thích.
- Báo cáo có thể xác định flag evaluation ở từng thành phần khi cần điều tra.

Không nên giả định thay đổi flag được áp dụng tức thì. Nếu hệ thống có cache hoặc polling, cần kiểm tra thời gian đồng bộ theo thiết kế.

### 4.4. Flag không thay thế authorization

Feature flag thường điều khiển trải nghiệm hoặc đường đi xử lý. Nó không phải cơ chế bảo vệ dữ liệu duy nhất. Nếu một tính năng yêu cầu quyền, API và tầng dữ liệu vẫn phải xác minh quyền độc lập.

Ví dụ, tắt nút “Xuất báo cáo” trên giao diện không đủ để ngăn người dùng gọi trực tiếp endpoint xuất dữ liệu. Test cần xác nhận API từ chối người dùng không đủ quyền dù giao diện có hiển thị flag theo trạng thái nào.

## 5. Xây dựng ma trận kiểm thử cấu hình và flag

Khi có nhiều flag và tham số, số tổ hợp tăng rất nhanh. Với n flag boolean độc lập, số trạng thái tổng thể có thể lên tới 2^n. Không nên mặc định chạy mọi tổ hợp trong mọi pipeline.

### 5.1. Chọn trường hợp theo rủi ro

Ưu tiên các trạng thái:

- Default của từng flag.
- Flag bật và tắt đối với luồng quan trọng.
- Nhóm người dùng được và không được nhắm mục tiêu.
- Cấu hình biên hoặc không hợp lệ.
- Tổ hợp flag có phụ thuộc lẫn nhau.
- Trạng thái fallback khi dịch vụ cấu hình không khả dụng.
- Trạng thái chuyển đổi trong rollout và rollback.
- Các tổ hợp từng gây defect hoặc vừa thay đổi.

Nếu hai flag không ảnh hưởng cùng một luồng, không cần kiểm tra toàn bộ kết hợp của chúng. Nếu hai flag có tương tác, cần tạo case riêng cho các kết hợp có thể làm thay đổi kết quả.

### 5.2. Ví dụ ma trận kiểm thử

Giả sử ứng dụng có flag coupon_v2 và checkout_summary:

| Case ID | coupon_v2 | checkout_summary | Tenant | Kết quả chính cần xác nhận |
|---|---|---|---|---|
| CFG-FLAG-001 | Tắt | Bật | QA | Luồng cũ áp dụng mã giảm giá; tóm tắt đơn hiển thị |
| CFG-FLAG-002 | Bật | Bật | QA | Luồng mới tính giảm giá đúng; tóm tắt đơn hiển thị |
| CFG-FLAG-003 | Bật | Tắt | QA | Luồng mới hoạt động; phần tóm tắt tuân thủ trạng thái tắt |
| CFG-FLAG-004 | Tắt | Tắt | QA | Luồng cũ hoạt động; phần tóm tắt không hiển thị và thanh toán không phụ thuộc vào phần này |
| CFG-FLAG-005 | Bật theo targeting | Bật | Tenant ngoài danh sách | Tenant ngoài danh sách vẫn nhận hành vi mặc định |
| CFG-FLAG-006 | Không truy cập được nguồn flag | Theo default | QA | Hành vi theo fallback đã khai báo được sử dụng và có log chẩn đoán |

Ma trận này là ví dụ lựa chọn có chủ đích, không phải tập hợp đầy đủ cho mọi sản phẩm. Với flag ảnh hưởng quyền, thanh toán hoặc dữ liệu, cần bổ sung kiểm tra bảo mật và tính toàn vẹn riêng.

### 5.3. Kiểm tra tổ hợp và pairwise

Pairwise testing có thể giảm số tổ hợp khi có nhiều tham số độc lập. Tuy nhiên, nó không thay thế việc hiểu quan hệ giữa flag và cấu hình. Các tương tác có rủi ro cao phải được chỉ định rõ, kể cả khi pairwise không chọn được.

Có thể tổ chức ma trận theo ba tầng:

- **Tầng cơ bản:** default và trạng thái bật/tắt cho từng flag quan trọng.
- **Tầng tương tác:** tổ hợp giữa các flag hoặc tham số có phụ thuộc.
- **Tầng mở rộng:** ma trận nhiều môi trường, cohort, cấu hình và phiên bản dịch vụ theo lịch hoặc trước phát hành.

Mỗi hàng của ma trận cần có ID ổn định và expected result rõ. Tránh tạo test chỉ để tăng số tổ hợp mà không có mục tiêu kiểm tra.

## 6. Quy trình xác minh trước và trong một lần chạy

Xác minh cấu hình nên được thực hiện trước các test nghiệp vụ phụ thuộc vào nó, sau đó theo dõi thay đổi trong suốt run.

1. **Chốt mục tiêu:** xác định môi trường, build, tập cấu hình, flag và nhóm người dùng cần kiểm tra.
2. **Kiểm tra nguồn:** xác nhận file, biến môi trường, manifest và dịch vụ flag đúng nguồn.
3. **Validate schema:** kiểm tra trường bắt buộc, kiểu, miền giá trị và quy tắc liên trường.
4. **Resolve giá trị hiệu lực:** lấy cấu hình cuối cùng mà ứng dụng sử dụng.
5. **Kiểm tra flag theo context:** đánh giá từng flag với tenant, user, role hoặc request context đã định nghĩa.
6. **So sánh với baseline:** phát hiện drift và sai khác ngoài dự kiến.
7. **Chạy test:** thực thi các case theo ma trận và ghi nhận phiên bản cấu hình.
8. **Theo dõi thay đổi:** ghi sự kiện nếu flag hoặc cấu hình động thay đổi trong run.
9. **Tổng hợp và quyết định:** PASS, FAIL, BLOCKED hoặc WARN theo tiêu chí đã công bố.

Nếu bước validate cấu hình thất bại, các test phụ thuộc nên được chặn. Không tiếp tục chạy một bộ hồi quy dài trên cấu hình sai vì kết quả có thể tạo ra nhiều lỗi thứ cấp.

### 6.1. Ví dụ test case xác minh cấu hình

| Case ID | Mục tiêu | Điều kiện | Kết quả mong đợi |
|---|---|---|---|
| CFG-REQ-001 | Kiểm tra khóa bắt buộc | Thiếu payment_provider | Validation từ chối trước khi chạy |
| CFG-TYPE-002 | Kiểm tra kiểu timeout | timeout là chuỗi thay vì số | Báo lỗi schema có tên khóa |
| CFG-RANGE-003 | Kiểm tra miền retry | retry_limit âm | Cấu hình không hợp lệ |
| CFG-ENV-004 | Kiểm tra endpoint theo môi trường | Staging dùng endpoint sandbox | Giá trị hiệu lực khớp baseline |
| CFG-FLAG-005 | Kiểm tra flag bật | coupon_v2 bật cho QA tenant | Đường đi mới được sử dụng |
| CFG-FLAG-006 | Kiểm tra flag tắt | coupon_v2 tắt | Đường đi mặc định hoạt động |
| CFG-DRIFT-007 | Phát hiện drift | Giá trị runtime khác config set | Chặn hoặc cảnh báo theo chính sách |
| CFG-SECRET-008 | Kiểm tra tham chiếu secret | Secret reference không tồn tại | Báo lỗi an toàn, không in giá trị bí mật |

### 6.2. Ví dụ kiểm tra giá trị hiệu lực

Có thể tạo một bước preflight đọc cấu hình hiệu lực từ endpoint nội bộ được bảo vệ hoặc từ API quản trị của ứng dụng. Kết quả nên được chuẩn hóa thành bản ghi không chứa secret.

    effective_config:
      config_set_id: checkout-staging-v4
      environment: staging
      request_timeout_ms: 3000
      retry_limit: 1
      payment_provider: sandbox
      feature_flags:
        coupon_v2:
          value: true
          evaluated_for: qa-tenant
          rule_id: qa-tenant-rollout
      validation:
        schema: PASS
        required_keys: PASS
        cross_field_rules: PASS
      snapshot_time: "2026-12-11T09:00:00+07:00"

Đây là bản ghi minh họa. Endpoint và quyền truy cập cần tuân theo thiết kế bảo mật của sản phẩm. Không tạo endpoint công khai để lộ toàn bộ cấu hình nội bộ.

## 7. Tích hợp xác minh cấu hình vào CI/CD

Cấu hình và feature flag nên được kiểm tra tại các thời điểm có thay đổi hoặc trước khi mở cổng kiểm thử.

### 7.1. Các điểm kiểm soát trong pipeline

Một pipeline có thể có các bước:

- **Trước deploy:** validate schema, required keys, kiểu dữ liệu và tham chiếu secret.
- **Sau deploy:** xác nhận build, cấu hình hiệu lực và trạng thái dịch vụ.
- **Trước smoke test:** xác nhận flag, endpoint và dữ liệu theo môi trường.
- **Trước regression:** kiểm tra ma trận flag và các cấu hình ảnh hưởng tới phạm vi hồi quy.
- **Trước release:** xác nhận rollout target, tỷ lệ phân phối, chính sách rollback và trạng thái flag đã được review.

Nếu config validation thất bại, pipeline nên dừng ở gate tương ứng và lưu báo cáo. Không đưa giá trị secret vào artifact hoặc log CI.

### 7.2. Phân tách kiểm tra tĩnh và kiểm tra runtime

Kiểm tra tĩnh có thể phát hiện lỗi schema, khóa thiếu, giá trị sai kiểu, tham chiếu không hợp lệ hoặc cấu hình production trỏ nhầm sandbox. Kiểm tra runtime xác nhận ứng dụng thực sự nạp và sử dụng giá trị đúng sau khi các nguồn cấu hình được hợp nhất.

Cả hai đều cần thiết. Một file hợp lệ về cú pháp chưa chứng minh ứng dụng đã nhận đúng giá trị; ngược lại, một ứng dụng khởi động thành công chưa chứng minh mọi cấu hình đều đúng mục tiêu kiểm thử.

### 7.3. Quản lý rollout theo giai đoạn

Khi mở flag theo từng nhóm hoặc tỷ lệ phần trăm, cần xác minh từng giai đoạn:

1. Flag ở trạng thái mặc định an toàn.
2. Bật cho nhóm nội bộ hoặc tenant QA.
3. Kiểm tra log, metric và luồng nghiệp vụ trong nhóm thử nghiệm.
4. Mở rộng theo tiêu chí rollout đã định nghĩa.
5. Theo dõi lỗi và điều kiện dừng.
6. Hoàn tất rollout hoặc quay về trạng thái trước đó.

Không nên dùng một lần chạy smoke thành công để tự động mở flag cho mọi người dùng. Quyết định rollout cần xét tới tín hiệu vận hành, rủi ro và phạm vi ảnh hưởng.

### 7.4. Rollback cấu hình và flag

Cần xác định trước cách khôi phục khi cấu hình hoặc flag gây lỗi:

- Ai có quyền đổi trạng thái flag?
- Có thể khôi phục phiên bản cấu hình trước không?
- Thay đổi có lan truyền tới tất cả instance không?
- Cache có cần làm mới không?
- Có cần rollback ứng dụng cùng cấu hình không?
- Bằng chứng nào xác nhận rollback đã có hiệu lực?

Một rollback flag có thể giảm tác động nhanh, nhưng không thay thế việc sửa lỗi gốc. Sau rollback, cần chạy lại các smoke test hoặc kiểm tra trọng yếu để xác nhận trạng thái phục hồi.

## 8. Phân tích thất bại do cấu hình hoặc feature flag

Khi test thất bại, cần xác định hành vi thực tế có xuất phát từ lỗi phần mềm, cấu hình, targeting hay trạng thái rollout.

| Nhóm nguyên nhân | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Sai tập cấu hình | Build đúng nhưng một hoặc nhiều giá trị hiệu lực sai | Đối chiếu config set, nguồn override và snapshot |
| Sai feature flag | Luồng mới hoặc cũ được chọn ngoài dự kiến | Kiểm tra key, default, rule và evaluation context |
| Targeting sai | Một tenant hoặc user nhận nhầm biến thể | Kiểm tra thuộc tính context, cohort và rule priority |
| Cache hoặc đồng bộ | Một instance thấy flag mới, instance khác thấy flag cũ | Kiểm tra phiên bản, thời gian polling và invalidation |
| Thiếu secret hoặc quyền | Kết nối phụ thuộc thất bại sau deploy | Kiểm tra tham chiếu, scope và thời hạn; không in secret |
| Drift | Runtime khác baseline | Xác định nguồn thay đổi và thời điểm phát sinh |
| Không tương thích | Flag bật nhưng dịch vụ phụ thuộc chưa hỗ trợ | Đối chiếu phiên bản API và trình tự rollout |
| Test setup sai | Test chạy với tenant, role hoặc environment khác dự kiến | Kiểm tra fixture và context được truyền vào |

Quy trình triage nên giữ lại:

1. Run ID, build, commit và môi trường.
2. Config set ID và snapshot cấu hình hiệu lực.
3. Flag key, giá trị được đánh giá, rule ID và context đã lọc an toàn.
4. Thời điểm xảy ra lỗi và các sự kiện thay đổi cấu hình.
5. Expected result và actual result.
6. Log, trace, correlation ID và các dịch vụ liên quan.
7. Phân loại lỗi, owner và hành động khắc phục.

Nếu chưa thể xác định nguyên nhân, giữ trạng thái lỗi hoặc blocked và ghi rõ phần chưa biết. Không đổi kết quả thành pass chỉ vì bật/tắt flag hoặc retry làm hành vi thay đổi một lần.

## 9. Bằng chứng và khả năng tái lập

Một kết quả kiểm thử chỉ có thể tái lập khi người khác khôi phục được không chỉ build mà cả tập cấu hình và ngữ cảnh đánh giá flag.

Một run manifest nên ghi:

| Nhóm | Thông tin |
|---|---|
| Nhận diện | Run ID, thời điểm, người hoặc job thực thi |
| Phần mềm | Build, commit, phiên bản các dịch vụ liên quan |
| Môi trường | Environment, region, tenant thử nghiệm, thiết bị nếu cần |
| Cấu hình | Config set ID, phiên bản, nguồn cấu hình và snapshot đã lọc |
| Feature flag | Flag key, giá trị được đánh giá, rule hoặc cohort ID |
| Secret | Tham chiếu và phiên bản secret; không ghi giá trị |
| Kết quả | Test ID, Case ID, expected, actual, trạng thái và thời lượng |
| Bằng chứng | Log, trace, báo cáo, correlation ID và defect liên quan |

Nếu flag thay đổi trong lúc chạy, cần lưu sự kiện và thời điểm thay đổi. Nếu không có thông tin này, hai lần chạy cùng build có thể không thể so sánh chính xác.

Bảo vệ dữ liệu trong toàn bộ quy trình:

- Không ghi secret, token, cookie hoặc khóa riêng vào log.
- Không xuất toàn bộ cấu hình nội bộ qua endpoint công khai.
- Lọc dữ liệu cá nhân và thông tin tenant trước khi chia sẻ báo cáo.
- Giới hạn quyền đọc snapshot cấu hình theo vai trò.
- Chỉ lưu giá trị cần thiết để giải thích kết quả.

## 10. Quản lý vòng đời feature flag

Flag được tạo để giải quyết một nhu cầu cụ thể. Nếu không có owner và kế hoạch loại bỏ, các flag cũ tích lũy sẽ làm tăng số tổ hợp cần kiểm thử và khiến hành vi ứng dụng khó hiểu.

Mỗi flag nên có metadata tối thiểu:

- Key duy nhất và mô tả mục đích.
- Loại flag và owner chịu trách nhiệm.
- Default và fallback khi dịch vụ flag không khả dụng.
- Quy tắc targeting và thuộc tính context cần dùng.
- Các dịch vụ hoặc luồng bị ảnh hưởng.
- Ngày tạo, thời hạn review hoặc ngày dự kiến loại bỏ.
- Test case và dashboard liên quan.
- Điều kiện bật, tắt và rollback.

Vòng đời có thể gồm:

1. **Đề xuất:** ghi mục đích, rủi ro, owner và phạm vi.
2. **Tạo flag:** định nghĩa key, kiểu, default và fallback.
3. **Kiểm thử:** xác nhận nhánh bật/tắt, targeting, quyền và tương thích.
4. **Rollout:** mở theo từng giai đoạn và theo dõi tín hiệu.
5. **Ổn định:** xác nhận tính năng đã được chấp nhận và không còn cần điều khiển tạm thời.
6. **Loại bỏ:** xóa flag, nhánh mã cũ, cấu hình và test không còn cần thiết; cập nhật tài liệu.

Flag đã hoàn tất rollout không nên tồn tại vô thời hạn nếu không còn mục đích. Trước khi xóa, cần xác nhận trạng thái cuối, loại bỏ nhánh không dùng và cập nhật bộ hồi quy để tránh giữ lại test cho một trạng thái không còn được hỗ trợ.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ ghi build, không ghi config set | Không tái hiện được hành vi | Ghi config set ID và snapshot hiệu lực |
| Chỉ kiểm tra giá trị trong file | Bỏ sót override từ runtime hoặc môi trường | Xác minh giá trị ứng dụng thực sự sử dụng |
| Chỉ test flag bật | Không phát hiện lỗi ở nhánh mặc định hoặc đường cũ | Kiểm tra cả bật, tắt và fallback theo rủi ro |
| Không kiểm tra targeting | Người dùng hoặc tenant nhận sai biến thể | Test context được phép và không được phép |
| Coi flag là cơ chế bảo mật | API có thể vẫn truy cập trái phép | Kiểm tra authorization độc lập ở backend |
| Thay đổi flag giữa test run mà không ghi nhận | Kết quả trong cùng run không nhất quán | Ghim snapshot hoặc ghi sự kiện thay đổi |
| Để flag cũ tồn tại lâu | Số tổ hợp và chi phí bảo trì tăng | Gán owner, thời hạn review và kế hoạch xóa |
| Đưa secret vào report | Rò rỉ thông tin xác thực | Chỉ lưu tham chiếu và phiên bản secret |
| Bật flag toàn bộ sau một smoke test | Mở rộng rủi ro quá sớm | Rollout theo giai đoạn và tiêu chí quan sát |

## 12. Checklist review tập cấu hình và feature flag

Trước khi dùng một tập cấu hình cho đợt kiểm thử, người phụ trách có thể xác nhận:

- [ ] Môi trường, build và config set ID đúng mục tiêu.
- [ ] Schema, trường bắt buộc, kiểu dữ liệu và miền giá trị đã được xác minh.
- [ ] Quy tắc liên trường và phiên bản tương thích đã được kiểm tra.
- [ ] Nguồn cấu hình và thứ tự override được tài liệu hóa.
- [ ] Giá trị hiệu lực đã được lấy và so sánh với baseline.
- [ ] Không có configuration drift chưa được giải thích hoặc chấp nhận.
- [ ] Feature flag có key, default, fallback và owner rõ ràng.
- [ ] Targeting được kiểm tra với context đại diện và context ngoài phạm vi.
- [ ] Các flag có tương tác đã có test case theo rủi ro.
- [ ] Secret chỉ được tham chiếu; log và artifact không chứa giá trị nhạy cảm.
- [ ] Cấu hình động không thay đổi âm thầm trong test run.
- [ ] Có kế hoạch rollout, dừng và rollback.
- [ ] Run manifest lưu được phiên bản cấu hình, flag evaluation và bằng chứng.
- [ ] Flag cũ có kế hoạch review hoặc loại bỏ.

## 13. Chỉ số giúp cải thiện quản lý cấu hình

Chỉ số nên phản ánh độ tin cậy và khả năng kiểm soát thay đổi:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ config validation đạt | Chất lượng cấu hình trước khi chạy | Theo dõi lỗi schema và giá trị không hợp lệ |
| Số lần configuration drift | Mức độ khác biệt giữa mong muốn và runtime | Tìm nguồn override hoặc thay đổi ngoài quy trình |
| Tỷ lệ flag có owner và thời hạn review | Mức độ quản trị vòng đời flag | Ưu tiên flag thiếu metadata |
| Tỷ lệ case flag pass/fail theo trạng thái | Độ tin cậy của các nhánh hành vi | Phân tích theo build, tenant và rule |
| Thời gian lan truyền thay đổi flag | Độ nhất quán giữa các instance | Đánh giá cache và cơ chế cập nhật |
| Số flag cũ chưa loại bỏ | Nợ bảo trì và độ phức tạp tổ hợp | Lập kế hoạch dọn dẹp |
| Tỷ lệ run có manifest đầy đủ | Khả năng tái lập kết quả | Cải thiện thu thập bằng chứng |

Không nên tối ưu số lượng flag hoặc tỷ lệ pass riêng lẻ. Một hệ thống có ít flag nhưng không kiểm soát được targeting vẫn có rủi ro. Một hệ thống có nhiều cấu hình hợp lệ nhưng thiếu snapshot vẫn khó tái hiện lỗi. Hãy đánh giá chỉ số cùng tác động thực tế và lịch sử sự cố.

## 14. Nguyên tắc vận hành cần ghi nhớ

- Xem feature flag và cấu hình hiệu lực là một phần của điều kiện kiểm thử.
- Xác định nguồn cấu hình, thứ tự ưu tiên và phiên bản trước khi chạy.
- Kiểm tra schema, miền giá trị và quan hệ giữa các khóa.
- Kiểm thử flag bật, tắt, default, fallback và targeting theo rủi ro.
- Không dùng feature flag thay thế authorization ở backend.
- Ghi snapshot hoặc sự kiện thay đổi để kết quả có thể tái lập.
- Phát hiện drift trước khi chạy test nghiệp vụ phụ thuộc.
- Tích hợp validation vào CI/CD và rollout theo từng giai đoạn.
- Lưu bằng chứng có ngữ cảnh nhưng không làm lộ secret hoặc dữ liệu nhạy cảm.
- Gán owner và thời hạn review để loại bỏ flag không còn cần thiết.

Khi tập cấu hình được phiên bản hóa và feature flag được kiểm thử theo đúng ngữ cảnh, nhóm có thể giải thích vì sao cùng một build tạo ra hành vi khác nhau, tái hiện chính xác điều kiện gây lỗi và kiểm soát rủi ro khi mở rộng hoặc khôi phục tính năng.
