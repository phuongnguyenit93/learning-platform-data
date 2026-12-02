# Đơn vị triển khai: ứng dụng, dịch vụ, tác vụ và thành phần dùng chung

Trước khi thiết kế pipeline CI/CD, cần xác định hệ thống sẽ được phát hành theo những đơn vị nào. Một sản phẩm có thể gồm giao diện web, API, worker xử lý nền, tác vụ định kỳ và các thành phần dùng chung. Nếu gom tất cả vào một gói, mỗi thay đổi nhỏ có thể buộc phải triển khai toàn bộ hệ thống. Nếu tách quá nhỏ, nhóm vận hành phải quản lý nhiều artifact, cấu hình, phụ thuộc và lần phát hành hơn.

**Đơn vị triển khai (deployment unit)** là phạm vi phần mềm hoặc thành phần có thể được đóng gói, cấu hình, đưa vào môi trường và theo dõi như một đối tượng trong quy trình phát hành. Đơn vị này có thể là toàn bộ ứng dụng, một dịch vụ, một tác vụ chạy nền hoặc một thành phần dùng chung. Việc chọn ranh giới phù hợp giúp cân bằng tốc độ phát hành, khả năng mở rộng, độ tin cậy và chi phí vận hành.

## 1. Ứng dụng: phát hành một sản phẩm như một đơn vị

Ứng dụng (application) thường là đơn vị ở cấp sản phẩm mà người dùng hoặc hệ thống khác nhận biết. Một ứng dụng có thể gồm nhiều module bên trong nhưng được build và triển khai cùng nhau. Ví dụ, một ứng dụng quản lý nội bộ có giao diện, API và logic nghiệp vụ được đóng gói thành một artifact hoặc một tập artifact luôn phát hành đồng bộ.

Mô hình triển khai ứng dụng nguyên khối (monolithic deployment) phù hợp khi các phần của sản phẩm thay đổi cùng nhau, có chung vòng đời, quy mô vận hành vừa phải và cần giữ cách triển khai đơn giản. Một pipeline có thể build một artifact, chạy kiểm thử rồi triển khai toàn bộ ứng dụng lên môi trường đích.

Ứng dụng nguyên khối không đồng nghĩa với mã nguồn phải lộn xộn hoặc không có module. Một hệ thống vẫn có thể chia module theo miền nghiệp vụ, quy định giao diện nội bộ và kiểm thử riêng, trong khi giữ một đơn vị phát hành. Cách này thường được gọi là modular monolith.

Điểm hạn chế xuất hiện khi các phần có nhu cầu phát hành, mở rộng hoặc yêu cầu tài nguyên rất khác nhau. Chẳng hạn, thay đổi ở chức năng báo cáo nhưng phải phát hành lại toàn bộ ứng dụng có thể làm tăng thời gian chờ và phạm vi ảnh hưởng của một lần rollout.

## 2. Dịch vụ: triển khai một năng lực có thể vận hành độc lập

Dịch vụ (service) là một thành phần phần mềm cung cấp một năng lực thông qua giao diện được xác định, thường là HTTP API, gRPC, message broker hoặc một giao thức nội bộ khác. Một hệ thống có thể gồm nhiều dịch vụ, mỗi dịch vụ được build, phát hành, cấu hình, mở rộng và theo dõi riêng.

Ví dụ, một nền tảng thương mại điện tử có thể tách thành `catalog-service` quản lý danh mục, `order-service` xử lý đơn hàng và `payment-service` tích hợp thanh toán. Mỗi dịch vụ có thể có image, phiên bản, pipeline và cấu hình triển khai riêng. Nhóm sở hữu dịch vụ có thể phát hành thay đổi khi hợp đồng giao tiếp với các thành phần liên quan vẫn tương thích.

Một dịch vụ chỉ thực sự độc lập về triển khai khi có ranh giới vận hành rõ ràng. Cần xác định:

- **Giao diện và hợp đồng:** các API hoặc message schema mà bên gọi sử dụng, cùng quy tắc tương thích khi thay đổi.
- **Quyền sở hữu dữ liệu:** dịch vụ nào chịu trách nhiệm ghi và duy trì dữ liệu nghiệp vụ; tránh để nhiều dịch vụ cùng sửa trực tiếp một cơ sở dữ liệu theo cách không kiểm soát.
- **Cấu hình và bí mật:** biến môi trường, endpoint phụ thuộc, quyền truy cập và secret được cấp cho đúng dịch vụ.
- **Vòng đời vận hành:** health check, logging, metrics, tracing, giới hạn tài nguyên và quy trình rollback.
- **Trách nhiệm:** nhóm hoặc chủ sở hữu chịu trách nhiệm build, phát hành, hỗ trợ và xử lý sự cố.

Tách dịch vụ đem lại khả năng phát hành và scale độc lập, nhưng làm tăng số lượng thành phần cần giám sát. Giao tiếp qua mạng cũng tạo thêm độ trễ, lỗi kết nối, timeout và yêu cầu xử lý tình huống một dịch vụ phụ thuộc tạm thời không sẵn sàng. Vì vậy, không nên tách dịch vụ chỉ để đạt một con số kiến trúc; ranh giới cần phản ánh nhu cầu thay đổi và vận hành thực tế.

## 3. Tác vụ: triển khai chương trình chạy nền hoặc theo lịch

Tác vụ (task hoặc job) là một đơn vị thực thi nhằm hoàn thành công việc có điểm bắt đầu và kết thúc, hoặc được kích hoạt theo lịch/sự kiện. Khác với một API service thường chạy liên tục để nhận request, task có thể chạy trong thời gian ngắn rồi thoát.

Các ví dụ thường gặp gồm:

- Job nhập dữ liệu từ hệ thống bên ngoài mỗi đêm.
- Worker tiêu thụ message trong queue để gửi email hoặc xử lý đơn hàng.
- Tác vụ tạo báo cáo lớn theo yêu cầu.
- Job dọn dữ liệu hết hạn hoặc đồng bộ chỉ mục tìm kiếm.
- Tác vụ migration được chạy có kiểm soát trong một đợt phát hành.

Task có thể dùng chung source code hoặc image nền với một dịch vụ, nhưng lệnh khởi chạy, quyền hạn, tài nguyên và chính sách retry có thể khác. Ví dụ, image `billing-worker` có thể được chạy bằng lệnh xử lý hàng đợi liên tục, còn `billing-reconcile` dùng cùng thư viện nghiệp vụ nhưng chạy một lần theo lịch để đối soát giao dịch.

Khi thiết kế đơn vị triển khai cho task, cần quyết định rõ:

- **Kích hoạt:** chạy theo lịch, theo sự kiện, theo yêu cầu hay liên tục tiêu thụ queue.
- **Tính lặp an toàn:** nếu job được retry hoặc chạy lại sau timeout, kết quả có bị nhân đôi không? Các thao tác quan trọng nên có cơ chế idempotency hoặc phát hiện công việc đã xử lý.
- **Thời hạn và retry:** giới hạn thời gian chạy, số lần thử lại, backoff và điều kiện chuyển message sang dead-letter queue.
- **Trạng thái và quan sát:** ghi nhận job ID, số lần thử, thời điểm bắt đầu/kết thúc, số bản ghi xử lý và kết quả.
- **Tài nguyên và quyền:** cấp CPU, memory, network và quyền dữ liệu theo đúng công việc cần làm.

Việc đóng gói task thành đơn vị riêng giúp thay đổi lịch chạy, scale worker và giới hạn tài nguyên độc lập. Tuy nhiên, task vẫn có thể phụ thuộc vào schema dữ liệu hoặc API của dịch vụ khác; các thay đổi hợp đồng phải được phối hợp theo thứ tự an toàn.

## 4. Thành phần dùng chung: thư viện, image nền và dịch vụ nền tảng

Thành phần dùng chung (shared component) được nhiều ứng dụng hoặc dịch vụ tái sử dụng. Khái niệm này bao gồm nhiều loại có vòng đời triển khai khác nhau, vì thế cần phân biệt hai nhóm chính.

**Thành phần được nhúng vào ứng dụng:** thư viện, SDK, module dùng chung hoặc image nền. Chúng thường được build và phát hành thành package hoặc image, sau đó được tích hợp vào artifact của ứng dụng tiêu thụ. Thư viện logging phiên bản `3.2.0` có thể được nhiều dịch vụ sử dụng, nhưng cập nhật thư viện không tự động thay đổi các tiến trình đang chạy. Mỗi ứng dụng thường phải cập nhật dependency, build lại và triển khai artifact mới để sử dụng phiên bản đó.

**Thành phần chạy như một dịch vụ riêng:** ví dụ hệ thống định danh, message broker, cache dùng chung, service discovery hoặc nền tảng cấu hình. Thành phần này có runtime, endpoint, cấu hình, khả năng mở rộng và lịch bảo trì riêng. Nhiều ứng dụng kết nối tới nó qua mạng; do đó, thay đổi hoặc sự cố ở thành phần dùng chung có thể ảnh hưởng nhiều hệ thống cùng lúc.

| Loại thành phần | Cách sử dụng | Đơn vị phát hành thường gặp |
|---|---|---|
| Thư viện/SDK | Được liên kết hoặc đóng gói vào ứng dụng | Package có phiên bản; ứng dụng tiêu thụ cần build và triển khai lại |
| Image nền | Là cơ sở để build image của ứng dụng | Base image; các image tiêu thụ cần build lại để nhận thay đổi |
| Dịch vụ định danh | Nhiều ứng dụng gọi qua API hoặc giao thức xác thực | Một service deployment có phiên bản và cấu hình riêng |
| Message broker/cache | Nhiều thành phần kết nối để gửi nhận message hoặc lưu dữ liệu tạm | Cụm dịch vụ hoặc tài nguyên nền tảng có quy trình nâng cấp riêng |

Thành phần dùng chung giúp tránh sao chép chức năng và tạo cách vận hành nhất quán. Đổi lại, nó có thể trở thành điểm ảnh hưởng rộng hoặc nút thắt nếu có một phiên bản không tương thích, cấu hình sai hay sự cố hạ tầng. Nên quản lý phiên bản, công bố hợp đồng, thử nghiệm tương thích và lập kế hoạch rollout/rollback phù hợp với phạm vi người dùng của thành phần.

## 5. So sánh các đơn vị triển khai

| Đơn vị | Vòng đời điển hình | Khi phù hợp | Điều cần quản lý |
|---|---|---|---|
| Ứng dụng | Nhiều module phát hành cùng nhau | Các phần thay đổi và vận hành đồng bộ | Phạm vi rollout lớn, thời gian build và kiểm thử toàn ứng dụng |
| Dịch vụ | Chạy liên tục, cung cấp API hoặc giao tiếp qua message | Cần phát hành, scale hoặc sở hữu nghiệp vụ độc lập | Hợp đồng giao tiếp, dữ liệu, phụ thuộc mạng và giám sát |
| Tác vụ | Chạy một lần, theo lịch hoặc xử lý queue | Công việc nền, batch, xử lý bất đồng bộ | Retry, idempotency, timeout và kết quả thực thi |
| Thành phần dùng chung | Được nhúng vào artifact khác hoặc chạy như dịch vụ nền tảng | Nhiều hệ thống cần tái sử dụng một năng lực | Tương thích phiên bản, phạm vi ảnh hưởng và phối hợp nâng cấp |

Không có một kiểu đơn vị nào luôn đúng cho mọi hệ thống. Một sản phẩm có thể dùng ứng dụng nguyên khối cho giao diện và nghiệp vụ chính, một dịch vụ riêng cho thanh toán, vài worker xử lý queue và một dịch vụ định danh dùng chung. Điều quan trọng là mỗi đơn vị có lý do tồn tại và ranh giới phát hành có thể giải thích được.

## 6. Chọn ranh giới triển khai

Khi quyết định tách hay gộp thành phần, hãy xem xét các câu hỏi sau:

1. **Thay đổi có độc lập không?** Nếu một phần thường xuyên cần phát hành mà không cần thay đổi phần khác, đó là dấu hiệu có thể tách đơn vị triển khai.
2. **Nhu cầu scale có khác nhau không?** Một worker xử lý ảnh có thể cần CPU/GPU lớn trong khi API chỉ cần tài nguyên vừa phải. Tách riêng giúp cấp tài nguyên theo tải.
3. **Vòng đời thực thi có khác nhau không?** Một API chạy liên tục và một job chạy mỗi đêm thường cần lịch, quyền và chính sách retry khác nhau.
4. **Ranh giới dữ liệu và hợp đồng có rõ không?** Nếu hai thành phần luôn phải thay đổi cùng nhau vì chia sẻ cấu trúc nội bộ, việc tách chúng có thể tạo chi phí phối hợp lớn.
5. **Có thể vận hành và quan sát độc lập không?** Mỗi đơn vị cần có health check hoặc tín hiệu hoàn thành, log, metric, cảnh báo và người chịu trách nhiệm phù hợp.
6. **Phạm vi ảnh hưởng khi phát hành là gì?** Thành phần dùng chung có thể tác động nhiều ứng dụng; cần đánh giá tương thích và cách rollout có kiểm soát.

Một quy tắc thực tế là bắt đầu từ ranh giới nghiệp vụ và vòng đời thay đổi. Chỉ tách khi lợi ích về phát hành, mở rộng, cô lập lỗi hoặc quyền sở hữu lớn hơn chi phí quản lý giao tiếp và hạ tầng. Khi các phần luôn cần phát hành cùng nhau, giữ chúng trong cùng đơn vị có thể đơn giản và an toàn hơn.

## 7. Ví dụ: xác định đơn vị triển khai cho một nền tảng bán hàng

Giả sử nền tảng bán hàng có các chức năng duyệt sản phẩm, đặt hàng, thanh toán, gửi thông báo và lập báo cáo. Một cách chia hợp lý có thể là:

```mermaid
flowchart TD
    U[Web application] --> API[Order API service]
    API --> PAY[Payment service]
    API --> Q[Message queue]
    Q --> W[Notification worker]
    Q --> R[Reporting job]
    API --> ID[Shared identity service]
    PAY --> ID
    W --> LIB[Shared logging library]
```

- `web-application` chứa giao diện và được phát hành khi có thay đổi giao diện.
- `order-api` cung cấp API đặt hàng và có thể scale theo lưu lượng request.
- `payment-service` được quản lý riêng vì có tích hợp bên ngoài, quyền truy cập và yêu cầu vận hành riêng.
- `notification-worker` tiêu thụ queue, có thể tăng số worker khi lượng message tăng.
- `reporting-job` chạy theo lịch hoặc theo yêu cầu, có thể dùng tài nguyên lớn trong thời gian ngắn.
- `identity-service` là dịch vụ dùng chung, được nhiều ứng dụng gọi qua giao thức đã công bố.
- `shared-logging-library` là package được nhúng vào các artifact khi build; cập nhật package đòi hỏi các ứng dụng tiêu thụ build lại để nhận phiên bản mới.

Đây chỉ là một phương án. Nếu sản phẩm còn nhỏ và các chức năng thay đổi cùng nhau, nhóm có thể giữ `order-api` và `payment` trong một modular monolith trước, rồi tách khi có nhu cầu vận hành được chứng minh. Sơ đồ đơn vị triển khai nên phản ánh cách hệ thống thực sự được build, cấu hình, phát hành và hỗ trợ.

## 8. Phối hợp triển khai giữa các đơn vị

Khi một thay đổi liên quan đến nhiều đơn vị, pipeline cần thể hiện quan hệ phụ thuộc. Ví dụ, một phiên bản mới của dịch vụ định danh có thể bổ sung trường trong token. Nếu dịch vụ tiêu thụ chưa hiểu trường mới, triển khai đồng thời thiếu phối hợp có thể gây lỗi xác thực.

Các biện pháp giảm rủi ro gồm:

- Thiết kế thay đổi API và schema theo hướng tương thích ngược trong giai đoạn chuyển tiếp.
- Triển khai bên cung cấp trước nếu phiên bản mới vẫn hỗ trợ consumer cũ; sau đó cập nhật consumer theo từng đợt.
- Dùng expand-and-contract cho thay đổi cấu trúc dữ liệu: bổ sung cấu trúc mới, chuyển consumer, xác minh rồi mới loại bỏ cấu trúc cũ.
- Gắn phiên bản artifact, deployment revision và cấu hình vào từng đơn vị để có thể truy vết.
- Kiểm tra sức khỏe và tín hiệu nghiệp vụ sau mỗi đợt; dừng rollout khi điều kiện xác minh không đạt.
- Chuẩn bị cách rollback riêng cho từng đơn vị, đồng thời xem xét tương thích dữ liệu và hợp đồng khi quay lại phiên bản trước.

Việc triển khai theo thứ tự phụ thuộc không nhất thiết là một chuỗi cứng cho mọi lần phát hành. Nếu hợp đồng tương thích, các đơn vị có thể rollout độc lập hoặc song song. Nếu thay đổi phá vỡ tương thích, cần chia thành các bước chuyển tiếp có thể xác minh và có phương án phục hồi.

## 9. Những lỗi thiết kế ranh giới thường gặp

- **Tách quá nhiều dịch vụ nhỏ:** mỗi thay đổi đòi hỏi phối hợp nhiều pipeline và kết nối mạng; nhóm phải gánh thêm giám sát, bảo mật, cấu hình và xử lý sự cố phân tán.
- **Gộp task vào service không cần thiết:** job batch có thể chiếm CPU hoặc memory của API, làm tăng độ trễ request và khó đặt chính sách scale riêng.
- **Coi thư viện dùng chung như dịch vụ runtime:** thư viện được nhúng vào artifact không thể được nâng cấp ở các tiến trình đang chạy chỉ bằng cách phát hành package; ứng dụng tiêu thụ cần build và triển khai lại.
- **Không quản lý hợp đồng:** dịch vụ cung cấp thay đổi API hoặc message schema mà không kiểm tra consumer, khiến các lần phát hành độc lập trở nên không an toàn.
- **Không có chủ sở hữu rõ ràng:** khi một đơn vị triển khai lỗi, không xác định được nhóm chịu trách nhiệm theo dõi và khôi phục.
- **Tách đơn vị nhưng dùng chung trạng thái không kiểm soát:** nhiều thành phần cùng ghi vào dữ liệu nội bộ có thể tạo phụ thuộc ngầm, làm mất lợi ích của việc phát hành độc lập.

Khi lập kế hoạch triển khai, hãy ghi rõ danh sách đơn vị, artifact tương ứng, môi trường đích, cấu hình, phụ thuộc, chủ sở hữu và cách xác minh sau phát hành. Bản đồ này là cơ sở để tổ chức pipeline CI/CD, chọn chiến lược rollout và xác định phạm vi rollback cho từng phần của hệ thống.
