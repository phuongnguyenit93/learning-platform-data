# Môi trường tạm thời cho xem xét và kiểm thử tích hợp

Môi trường tạm thời là một môi trường triển khai được tạo ra trong thời gian ngắn để nhóm xem xét một thay đổi và kiểm tra cách các thành phần của ứng dụng phối hợp trước khi phát hành. Môi trường này thường được gọi là preview environment hoặc ephemeral environment. Nó có thể được tạo tự động từ một pull request, một nhánh phát triển, một commit hoặc một lần chạy pipeline, rồi được hủy khi công việc kết thúc.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, môi trường tạm thời là một phần của việc lựa chọn và quản lý môi trường đích. Nó cho phép kiểm tra artifact trong điều kiện gần với cách ứng dụng sẽ được triển khai, đồng thời giúp người review nhìn thấy hành vi của thay đổi trong một phiên bản đang chạy. Để có giá trị, môi trường phải được tạo từ cấu hình có kiểm soát, dùng dữ liệu và bí mật phù hợp, có khả năng kết nối các dịch vụ cần kiểm thử và có vòng đời rõ ràng.

## 1. Môi trường tạm thời giải quyết vấn đề gì?

Một thay đổi có thể vượt qua unit test nhưng vẫn thất bại khi chạy cùng database, hàng đợi, cache, API hoặc dịch vụ xác thực. Một component có thể hoạt động riêng lẻ nhưng không tương thích với hợp đồng của component khác. Review mã nguồn cũng không luôn cho thấy giao diện, API hay workflow thực tế sau khi triển khai.

Môi trường tạm thời cung cấp một nơi chạy phiên bản cụ thể của thay đổi đó. Nhóm có thể:

- Xem trước giao diện hoặc hành vi của ứng dụng bằng URL riêng.
- Kiểm tra API và luồng nghiệp vụ trên artifact đã được build.
- Xác minh tích hợp giữa frontend, backend và các dịch vụ phụ trợ.
- Kiểm tra migration hoặc thay đổi schema trên database dùng riêng cho lần thử.
- Cho QA, người review sản phẩm và các nhóm liên quan cùng đánh giá một phiên bản.
- Phát hiện lỗi cấu hình, routing, quyền truy cập hoặc dependency chỉ xuất hiện khi triển khai.

Ví dụ, một pull request thêm bước thanh toán mới có thể tạo một preview gồm frontend, API và database thử nghiệm. Người review mở URL preview, tạo một giao dịch sandbox và kiểm tra kết quả. Khi pull request được đóng hoặc merge, môi trường preview sẽ được thu hồi theo chính sách.

Môi trường tạm thời bổ sung cho các tầng kiểm thử khác. Unit test kiểm tra logic nhỏ; integration test xác minh tương tác giữa các thành phần; preview environment cho phép triển khai và đánh giá một thay đổi trong một cấu hình gần thực tế hơn. Nó không tự thay thế staging hoặc kiểm thử tải, bảo mật và phục hồi chuyên sâu.

## 2. Phân biệt môi trường tạm thời với development, staging và production

Các môi trường có mục đích và vòng đời khác nhau. Không nên dùng chung một tên gọi để mô tả tất cả.

| Môi trường | Mục đích chính | Vòng đời và phạm vi |
|---|---|---|
| Development | Phát triển và thử nghiệm nhanh của cá nhân hoặc nhóm | Có thể thay đổi thường xuyên, thường dùng dữ liệu giả lập |
| Preview / ephemeral | Review một thay đổi cụ thể và kiểm thử tích hợp có phạm vi | Tạo theo PR, commit hoặc pipeline; hủy khi hết nhu cầu |
| Integration test | Kiểm tra hợp đồng và tương tác giữa các dịch vụ | Có thể được tạo theo job hoặc dùng hạ tầng kiểm thử dùng chung có cô lập |
| Staging | Xác minh bản phát hành ứng viên trong cấu hình gần production | Thường ổn định hơn, được quản lý theo đợt phát hành |
| Production | Phục vụ người dùng và xử lý dữ liệu thật | Có yêu cầu cao về sẵn sàng, bảo mật, quan sát và kiểm soát thay đổi |

Preview environment thường gắn với một thay đổi cụ thể, vì vậy nó có thể tồn tại ngắn hơn staging. Staging thường đại diện cho một bản phát hành ứng viên đã tích hợp nhiều thay đổi, trong khi preview giúp xem xét từng thay đổi riêng. Một tổ chức có thể không cần tạo một bản sao đầy đủ của toàn bộ production cho mỗi pull request; mức độ giống nhau cần dựa trên rủi ro và mục tiêu kiểm thử.

## 3. Các thành phần của một preview environment

Một môi trường tạm thời thường bao gồm các thành phần sau:

1. **Artifact:** image hoặc gói ứng dụng được build từ commit cụ thể. Artifact phải có định danh để biết preview đang chạy mã nào.
2. **Runtime:** container, namespace, function, máy ảo hoặc môi trường thực thi do nền tảng cung cấp.
3. **Cấu hình:** biến môi trường, URL, feature flag, timeout và giới hạn tài nguyên.
4. **Dữ liệu kiểm thử:** dữ liệu tổng hợp, dữ liệu đã ẩn danh hoặc bản dữ liệu nhỏ được phê duyệt.
5. **Dịch vụ phụ trợ:** database, queue, cache, object storage hoặc dịch vụ sandbox cần cho luồng kiểm thử.
6. **Ingress và định tuyến:** URL hoặc endpoint riêng, TLS và quy tắc truy cập.
7. **Danh tính và quyền:** tài khoản dịch vụ với phạm vi quyền giới hạn cho preview.
8. **Quan sát:** log, metric, trace và liên kết đến pipeline hoặc pull request tạo môi trường.

Luồng triển khai có thể mô tả như sau:

~~~mermaid
flowchart TD
    PR[Pull request hoặc commit] --> CI[CI: build và kiểm thử]
    CI --> Artifact[Artifact có version hoặc digest]
    Artifact --> Provision[Tạo hạ tầng tạm bằng IaC]
    Provision --> Config[Cấu hình, secret và dữ liệu thử]
    Config --> Deploy[Deploy phiên bản ứng dụng]
    Deploy --> Verify[Smoke test và integration test]
    Verify --> URL[URL preview cho reviewer]
    URL --> Review[Review và phản hồi]
    Review --> Decision{PR đóng hoặc hết TTL?}
    Decision -->|Có| Cleanup[Thu hồi tài nguyên và dữ liệu]
    Decision -->|Chưa| PR
~~~

Các thành phần có thể nằm trong một cluster hoặc trên nhiều dịch vụ. Điều quan trọng là mọi tài nguyên thuộc về cùng một định danh môi trường để có thể tìm, theo dõi và thu hồi đầy đủ.

## 4. Tạo môi trường từ cấu hình có thể lặp lại

Preview environment nên được tạo tự động từ một định nghĩa có kiểm soát phiên bản, thường bằng Infrastructure as Code (IaC), Helm chart, manifest Kubernetes, template cloud hoặc công cụ provisioning của tổ chức.

Cấu hình tạo môi trường cần xác định:

- Tên hoặc ID duy nhất gắn với pull request, branch hay pipeline.
- Phiên bản artifact cần triển khai.
- Số lượng replica, CPU, bộ nhớ và quota.
- Database, queue, cache và bucket riêng hoặc namespace được cô lập.
- Biến môi trường, secret reference và feature flag.
- Domain, ingress, chứng chỉ TLS và yêu cầu xác thực.
- Chính sách lưu log, dữ liệu thử nghiệm và thời hạn sống (TTL).
- Nhãn hoặc metadata để xác định owner, repository và mục đích tạo.

Môi trường phải có thể tái tạo từ cùng đầu vào. Nếu nhóm phải đăng nhập vào máy chủ để sửa tay cấu hình sau mỗi lần tạo, môi trường sẽ khó lặp lại và khó so sánh. Các giá trị khác nhau giữa preview và production nên được khai báo rõ ràng, không phụ thuộc vào những thao tác không được ghi lại.

Một cách đặt tên có thể dùng ID pull request và tên dịch vụ, ví dụ preview của PR 248 cho API thanh toán. Tránh dùng tên branch nguyên văn làm định danh tài nguyên mà không chuẩn hóa, vì branch có thể chứa ký tự không hợp lệ hoặc trùng tên sau khi rút gọn. Hệ thống nên tạo ID ổn định, kiểm tra va chạm và gắn ID đó vào mọi tài nguyên.

## 5. Cô lập tài nguyên giữa các lần review

Nếu nhiều pull request cùng dùng một database, queue hoặc bucket, các bài kiểm thử có thể tác động lẫn nhau. Một test xóa dữ liệu có thể làm hỏng phiên review khác; hai phiên bản schema khác nhau có thể ghi dữ liệu không tương thích; một message có thể được consumer của môi trường khác nhận.

Mức cô lập cần phù hợp với loại tài nguyên:

- **Ứng dụng:** mỗi preview có deployment, container hoặc namespace riêng.
- **Database:** ưu tiên database/schema riêng hoặc database ephemeral riêng cho mỗi môi trường. Nếu dùng chung cluster, phải giới hạn quyền và namespace dữ liệu.
- **Queue/topic:** tạo queue hoặc subscription riêng, hoặc dùng routing key có namespace rõ ràng.
- **Object storage:** dùng bucket riêng hoặc prefix có quyền truy cập được giới hạn.
- **Cache:** dùng instance hoặc key prefix riêng để tránh đụng khóa.
- **Domain:** dùng hostname riêng và cấu hình routing đến đúng deployment.
- **Tài khoản tích hợp:** dùng sandbox account hoặc test tenant riêng của hệ thống ngoài.

Namespace chỉ có tác dụng khi mọi thành phần đều tôn trọng nó. Nếu hai preview cùng ghi vào một bảng không phân biệt tenant hoặc cùng sử dụng một khóa cache, chúng vẫn có thể gây nhiễu dù chạy trong hai namespace Kubernetes khác nhau.

Cần có quota để một pull request không tạo ra quá nhiều tài nguyên. Với hệ thống nhiều nhóm, có thể giới hạn số preview đồng thời theo repository, nhóm hoặc loại workload.

## 6. Quản lý dữ liệu kiểm thử và migration

Dữ liệu là một trong những phần dễ gây rủi ro nhất khi tạo môi trường gần production. Không nên sao chép nguyên dữ liệu production vào preview nếu chưa có cơ sở pháp lý, biện pháp bảo vệ và phê duyệt phù hợp. Dữ liệu có thể chứa thông tin cá nhân, thông tin thanh toán, bí mật thương mại hoặc token đang hoạt động.

Các lựa chọn thường dùng:

- **Dữ liệu tổng hợp:** tạo bản ghi giả theo schema và quy tắc nghiệp vụ. Đây thường là lựa chọn an toàn, dễ tái tạo và phù hợp cho phần lớn kiểm thử.
- **Dữ liệu đã ẩn danh:** chỉ dùng khi quy trình biến đổi đã loại bỏ hoặc làm không thể liên kết lại các thông tin nhạy cảm theo chính sách.
- **Bộ dữ liệu mẫu nhỏ:** tập dữ liệu được tuyển chọn, kiểm tra quyền và giới hạn trường dữ liệu trước khi sử dụng.
- **Fixture và seed script:** tạo trạng thái ban đầu nhất quán cho từng lần chạy test.

Mỗi preview nên có quy trình khởi tạo dữ liệu xác định. Seed script cần có thể chạy lặp mà không tạo dữ liệu trùng ngoài dự kiến. Nếu test yêu cầu một trạng thái đặc biệt, hãy tạo trạng thái đó qua fixture hoặc API kiểm thử thay vì sửa thủ công database.

Migration cần chạy trên database hoặc schema thuộc môi trường tạm thời. Pipeline cần xác minh cả migration tiến và hành vi ứng dụng với schema mới. Nếu migration có thể ảnh hưởng đến dữ liệu dùng chung, phải cô lập trước khi chạy. Preview không phải nơi thử một migration phá hủy trên database staging dùng chung.

Dữ liệu kiểm thử có thể được xóa cùng môi trường. Nếu cần giữ bằng chứng kiểm thử, chỉ lưu log, report hoặc fixture cần thiết theo thời hạn và chính sách lưu trữ đã định.

## 7. Kết nối dịch vụ phụ trợ và kiểm thử tích hợp

Một preview chỉ kiểm tra được tích hợp nếu các thành phần liên quan có thể giao tiếp theo đúng hợp đồng. Cần quyết định dịch vụ nào sẽ chạy thật trong môi trường thử nghiệm, dịch vụ nào dùng sandbox và dịch vụ nào được thay bằng mock hoặc stub.

- **Dùng dịch vụ thật trong môi trường thử:** phù hợp khi cần xác minh giao thức, transaction, query hoặc hành vi phụ thuộc nền tảng. Phải cấp tài nguyên riêng và giới hạn quyền.
- **Dùng sandbox của nhà cung cấp:** phù hợp với thanh toán, email, SMS, OAuth hoặc API bên ngoài có môi trường thử nghiệm. Cần bảo đảm endpoint và credential là sandbox.
- **Dùng mock/stub:** phù hợp để kiểm tra logic với phản hồi xác định, lỗi mạng, timeout hoặc trường hợp hiếm. Mock không chứng minh dịch vụ thật hoạt động đúng.
- **Contract test:** xác minh producer và consumer tuân theo schema hoặc giao thức đã thỏa thuận. Có thể chạy nhanh hơn việc dựng toàn bộ hệ thống.

Không nên để preview vô tình gửi email thật, tạo thanh toán thật, gửi SMS đến người dùng hoặc gọi API production có tác động không thể đảo ngược. Dùng endpoint sandbox, tài khoản thử, giới hạn mạng và policy để ngăn kết nối ngoài ý muốn.

Integration test nên bao phủ cả đường đi thành công và lỗi quan trọng: timeout, phản hồi không hợp lệ, dịch vụ phụ trợ không sẵn sàng, retry, message trùng và quyền bị từ chối. Khi kiểm thử bất đồng bộ, cần đợi trạng thái cuối theo timeout có giới hạn thay vì dùng khoảng sleep cố định dễ gây flaky test.

## 8. Bảo mật và quyền truy cập vào preview

Preview có thể chứa code chưa được review đầy đủ. Vì vậy, việc mở endpoint công khai cho mọi người hoặc cấp quyền production cho workload preview có thể tạo ra rủi ro.

Một số biện pháp cần áp dụng:

- Yêu cầu đăng nhập hoặc xác thực trước khi truy cập URL preview.
- Giới hạn quyền truy cập theo nhóm review hoặc người được mời.
- Dùng service account riêng với quyền tối thiểu.
- Dùng secret riêng cho preview và có thời hạn; không tái sử dụng credential production.
- Giới hạn network egress để ngăn workload truy cập tùy ý vào hệ thống nội bộ.
- Chặn truy cập đến database, metadata service và API production trừ khi có thiết kế được phê duyệt.
- Quét image, dependency và artifact trước khi triển khai.
- Không ghi dữ liệu nhạy cảm vào log hoặc URL.
- Thu hồi token, secret, certificate và domain khi môi trường bị hủy.

Nếu pull request đến từ fork hoặc nguồn không tin cậy, không nên cấp secret có quyền ghi vào registry, cloud hoặc repository. Pipeline có thể chạy các bước kiểm thử không cần bí mật trước, sau đó chỉ cho phép bước triển khai có quyền cao hơn chạy với thay đổi đã qua chính sách phê duyệt.

## 9. Tự động hóa vòng đời trong CI/CD

Môi trường tạm thời có giá trị nhất khi vòng đời được tự động hóa và liên kết với sự kiện của repository.

Một pipeline thường có các giai đoạn:

1. **Trigger:** mở hoặc cập nhật pull request, tạo commit hay yêu cầu preview.
2. **Build:** cài dependency từ lockfile, chạy kiểm tra mã nguồn và tạo artifact.
3. **Scan:** kiểm tra lỗ hổng, secret bị lộ và policy artifact.
4. **Provision:** tạo tài nguyên tạm từ IaC với ID duy nhất.
5. **Configure:** cấp cấu hình, secret reference và dữ liệu seed.
6. **Deploy:** triển khai artifact theo đúng digest.
7. **Verify:** chạy smoke test, health check và integration test.
8. **Publish preview link:** đưa URL và trạng thái kiểm thử vào pull request hoặc hệ thống review.
9. **Update:** khi có commit mới, cập nhật preview theo chính sách; có thể triển khai lại hoặc tạo revision mới.
10. **Cleanup:** hủy tài nguyên khi PR đóng, merge hoặc hết TTL.

Các bước nên có timeout, retry có giới hạn và trạng thái rõ ràng. Nếu provision thành công nhưng deploy thất bại, pipeline phải biết tài nguyên nào đã được tạo để có thể tiếp tục hoặc dọn dẹp. Nếu cleanup thất bại, cần phát cảnh báo và đưa tài nguyên vào danh sách cần xử lý lại.

Không nên xem việc pipeline báo deploy thành công là bằng chứng duy nhất. Cần kiểm tra URL thực tế, phiên bản artifact, health endpoint hoặc một thao tác nghiệp vụ mẫu để xác nhận môi trường sẵn sàng cho review.

## 10. Quản lý cập nhật và xung đột giữa các commit

Một pull request có thể nhận nhiều commit trong khi preview đang được sử dụng. Nếu hai pipeline chạy đồng thời, lần deploy cũ có thể hoàn tất sau lần deploy mới và vô tình đưa preview quay lại phiên bản trước.

Cần áp dụng cơ chế điều phối:

- Mỗi preview có một định danh và một nguồn commit rõ ràng.
- Chỉ một deployment operation được cập nhật một môi trường tại một thời điểm, hoặc dùng khóa/lease.
- Ghi nhận commit SHA và artifact digest đang được preview sử dụng.
- Bỏ qua hoặc hủy pipeline cũ khi đã có commit mới hơn.
- Trước khi chuyển trạng thái thành Ready, xác minh digest đang chạy khớp với commit dự kiến.
- Nếu cần giữ phiên bản đang review, tạo revision hoặc preview riêng thay vì để một pipeline ghi đè không báo trước.

Khi PR thay đổi cấu hình hoặc schema, pipeline cần chạy lại các bước liên quan. Nếu chỉ thay đổi tài liệu, có thể bỏ qua việc dựng lại môi trường ứng dụng theo rule đã định, miễn là kết quả đó có thể giải thích và truy vết.

## 11. TTL, cleanup và kiểm soát chi phí

Môi trường tạm thời chỉ thực sự tạm thời khi tài nguyên được thu hồi đúng lúc. Nếu mỗi PR tạo một database, load balancer, IP, volume và log stream nhưng không có cleanup, chi phí sẽ tăng và tài nguyên cũ có thể trở thành bề mặt tấn công.

Một chính sách vòng đời nên xác định:

- Sự kiện tạo môi trường.
- Sự kiện cập nhật môi trường.
- TTL tối đa kể từ lần hoạt động cuối hoặc thời điểm tạo.
- Sự kiện cleanup như PR merged, PR closed, branch deleted hoặc TTL hết hạn.
- Thứ tự xóa tài nguyên có phụ thuộc.
- Chính sách giữ report, log hoặc snapshot cần thiết.
- Cơ chế retry và cảnh báo khi cleanup thất bại.

Nên gắn tag hoặc label lên mọi tài nguyên với environment ID, repository, PR number, owner, thời điểm tạo và thời hạn hết hạn. Một job định kỳ có thể tìm tài nguyên quá hạn, xác minh trạng thái PR rồi thu hồi theo policy. Cần tránh xóa tài nguyên chỉ vì nhãn thiếu hoặc tên trông giống preview; cleanup phải dựa trên metadata được tạo và xác minh bởi hệ thống.

Một số tài nguyên như database có thể cần thời gian xóa hoặc có chi phí lưu trữ sau khi workload đã dừng. Vì vậy, cleanup phải bao gồm cả volume, snapshot, load balancer, DNS record, certificate, secret, queue, bucket và log retention theo chính sách. Có thể đặt quota, giới hạn số môi trường đồng thời và tự động tạm dừng preview không được sử dụng.

## 12. Kiểm tra chất lượng và tiêu chí sẵn sàng review

Một preview chỉ nên được đánh dấu Ready khi những kiểm tra cần thiết đã đạt. Bộ tiêu chí phụ thuộc loại ứng dụng, nhưng thường bao gồm:

- Artifact đã được build từ commit dự kiến và có định danh.
- Provisioning và deployment hoàn tất.
- Cấu hình bắt buộc và secret reference hợp lệ.
- Runtime khởi động và readiness check thành công.
- Smoke test xác nhận endpoint chính hoạt động.
- Integration test cần thiết đã chạy.
- Migration đã hoàn tất trên dữ liệu thử nghiệm.
- URL preview truy cập được bởi đúng nhóm review.
- Log và trace có thể tra cứu khi test thất bại.
- Không có lỗi bảo mật hoặc policy nghiêm trọng chưa được xử lý.

Có thể phân biệt trạng thái như Pending, Provisioning, Deploying, Verifying, Ready, Failed và Cleaning. Trạng thái cần phản ánh kết quả thực tế. Nếu test fail, preview có thể vẫn hữu ích để điều tra, nhưng không nên hiển thị như một bản đã sẵn sàng cho review chức năng.

Reviewer nên biết commit nào đang được xem, các test nào đã chạy, test nào chưa chạy và giới hạn của môi trường. Một đường dẫn preview không có thông tin phiên bản có thể dẫn đến review nhầm commit sau khi môi trường đã được cập nhật.

## 13. Giới hạn của môi trường tạm thời

Môi trường preview không thể đại diện hoàn toàn cho production trong mọi trường hợp.

- Dữ liệu thường nhỏ hoặc tổng hợp, nên không phản ánh phân bố và quy mô dữ liệu thật.
- Tài nguyên có quota thấp, nên không dùng để kết luận về hiệu năng production.
- Dịch vụ ngoài có thể là sandbox hoặc mock, nên một số khác biệt chỉ xuất hiện khi dùng dịch vụ thật.
- Network, identity và policy có thể khác môi trường production.
- Nhiều preview đồng thời có thể tạo tải cạnh tranh lên cluster hoặc dịch vụ dùng chung.
- Thời gian sống ngắn khiến một số lỗi chỉ xuất hiện sau thời gian dài khó được phát hiện.

Do đó, preview nên là một tầng trong chiến lược xác minh. Staging vẫn cần kiểm tra bản phát hành ứng viên trong cấu hình gần production; kiểm thử tải, bảo mật, backup/restore và phục hồi cần chạy ở môi trường được thiết kế cho mục tiêu đó.

## 14. Ví dụ: preview cho pull request thay đổi API và database

Giả sử nhóm phát triển thêm trường trạng thái vào API đơn hàng và cập nhật schema database. Khi pull request được mở, pipeline thực hiện:

1. Build backend và frontend từ commit của PR, tạo artifact có digest.
2. Tạo namespace riêng cho PR và database thử nghiệm.
3. Khởi tạo database từ schema chuẩn rồi chạy migration của PR.
4. Seed một tập dữ liệu đơn hàng tổng hợp.
5. Triển khai API và frontend vào namespace.
6. Cấu hình frontend gọi đúng API preview; API dùng database preview và queue thử nghiệm riêng.
7. Chạy contract test, integration test và smoke test.
8. Tạo URL preview có xác thực, gắn link vào PR cùng commit SHA và kết quả kiểm thử.
9. Reviewer kiểm tra tạo đơn, cập nhật trạng thái và xem lịch sử.
10. Khi PR được merge hoặc đóng, pipeline thu hồi namespace, database, queue, domain và secret tạm; giữ report theo thời hạn quy định.

Nếu một commit mới được đẩy lên PR trong lúc review, pipeline cập nhật preview theo commit mới nhất và hiển thị lại trạng thái kiểm thử. Reviewer cần xác nhận rằng mình đang xem đúng commit trước khi đưa ra quyết định.

## 15. Checklist vận hành môi trường tạm thời

Trước khi tạo:

- [ ] Xác định rõ mục đích review hoặc loại integration test.
- [ ] Có ID duy nhất gắn với PR, commit hoặc pipeline.
- [ ] Artifact được build và nhận diện bằng version hoặc digest.
- [ ] IaC/template tạo được tài nguyên theo cách lặp lại.
- [ ] Tài nguyên và dữ liệu được cô lập phù hợp.
- [ ] Dữ liệu thử nghiệm không chứa thông tin nhạy cảm ngoài chính sách.
- [ ] Secret, danh tính và network access được giới hạn.
- [ ] Có quota và TTL.

Trong khi sử dụng:

- [ ] Ghi nhận commit và artifact đang chạy.
- [ ] Health check, smoke test và integration test có kết quả rõ ràng.
- [ ] URL được bảo vệ và chỉ cấp cho người cần review.
- [ ] Log, metric và trace có thể tra cứu.
- [ ] Pipeline cũ không thể ghi đè revision mới hơn.
- [ ] Reviewer biết giới hạn và phạm vi kiểm thử.

Khi kết thúc:

- [ ] PR đóng, merge hoặc TTL hết hạn kích hoạt cleanup.
- [ ] Deployment và ingress đã bị thu hồi.
- [ ] Database, queue, bucket, volume và tài nguyên phụ trợ đã được xử lý.
- [ ] Secret, token và certificate tạm đã bị thu hồi.
- [ ] DNS và domain preview đã được dọn dẹp.
- [ ] Report cần lưu được giữ theo retention policy.
- [ ] Cleanup thất bại được cảnh báo và có cơ chế thử lại.
- [ ] Không còn tài nguyên quá hạn thuộc preview đã kết thúc.

## Kết luận

Môi trường tạm thời giúp nhóm xem xét và kiểm thử tích hợp một thay đổi trong điều kiện triển khai có thể tái tạo. Giá trị của nó đến từ việc tạo tự động theo commit, cô lập tài nguyên và dữ liệu, sử dụng artifact có định danh, bảo vệ bí mật, xác minh kết quả và thu hồi đúng hạn. Preview giúp phát hiện lỗi trước khi hợp nhất hoặc phát hành, còn staging và các tầng kiểm thử chuyên sâu tiếp tục xác minh bản phát hành ứng viên theo yêu cầu của production.
