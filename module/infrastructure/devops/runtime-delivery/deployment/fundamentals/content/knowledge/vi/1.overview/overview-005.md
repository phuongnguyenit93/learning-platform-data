# Các thành phần: gói phần mềm, cấu hình, môi trường và tiến trình

## 1. Triển khai ứng dụng gồm những gì?

Triển khai ứng dụng (deployment) là quá trình đưa một phiên bản phần mềm đã được chuẩn bị đến môi trường đích, khởi chạy nó và xác minh rằng phiên bản đó hoạt động đúng. Một lần triển khai thành công cần nhiều thành phần phối hợp: **gói phần mềm** cung cấp mã và tài nguyên sẽ chạy; **cấu hình** quyết định ứng dụng hoạt động với những tham số nào; **môi trường** cung cấp nền tảng và tài nguyên để chạy; **tiến trình** thực thi ứng dụng và phục vụ yêu cầu.

Có thể hình dung một dịch vụ API được xây dựng thành image phiên bản orders-api:2.4.1. Image này được đưa lên môi trường staging, nhận cấu hình kết nối cơ sở dữ liệu staging, sau đó khởi chạy thành một hoặc nhiều tiến trình. Hệ thống kiểm tra sức khỏe, thử các luồng nghiệp vụ chính rồi mới cho phép lưu lượng người dùng đi vào. Cùng image đó có thể được triển khai lên production với cấu hình, quyền truy cập và tài nguyên phù hợp với production.

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Gói phần mềm (artifact) | Chính xác phiên bản nào sẽ được triển khai? | Image orders-api:2.4.1, file JAR hoặc gói frontend đã build |
| Cấu hình (configuration) | Phiên bản đó sẽ hoạt động với tham số nào? | Cổng lắng nghe, URL dịch vụ phụ thuộc, giới hạn timeout |
| Môi trường (environment) | Ứng dụng sẽ chạy ở đâu và dựa vào tài nguyên nào? | Staging trên cụm Kubernetes, production trên hạ tầng cloud |
| Tiến trình (process) | Thành phần nào đang thực thi và được quản lý ra sao? | Tiến trình Java, container hoặc Pod chạy dịch vụ |

Bốn thành phần có quan hệ chặt chẽ nhưng không thay thế cho nhau. Một artifact đúng phiên bản vẫn có thể không chạy nếu thiếu cấu hình; cấu hình đúng vẫn có thể thất bại nếu môi trường thiếu quyền hoặc tài nguyên; tiến trình có thể khởi động nhưng ứng dụng vẫn chưa sẵn sàng phục vụ. Vì vậy, cần kiểm tra từng thành phần và cả cách chúng kết hợp.

## 2. Gói phần mềm: đơn vị được chuyển giao

Gói phần mềm triển khai (deployment artifact) là đầu ra đã được đóng gói từ quá trình build, đủ thông tin để đưa ứng dụng đến môi trường chạy. Tùy kiến trúc và công nghệ, artifact có thể là:

- File thực thi hoặc thư viện như .jar, .war, binary.
- Gói frontend gồm HTML, CSS, JavaScript và tài nguyên tĩnh đã tối ưu.
- Container image chứa ứng dụng, runtime và các phụ thuộc cần thiết.
- Gói cài đặt, chart hoặc bundle kèm manifest mô tả cách cài đặt.

Artifact thường bao gồm mã đã biên dịch hoặc mã nguồn cần thiết ở runtime, thư viện phụ thuộc, tài nguyên tĩnh, metadata phiên bản và đôi khi có cấu trúc thư mục hay manifest. Artifact không nên chứa dữ liệu riêng của một môi trường như mật khẩu production, khóa truy cập hoặc URL nội bộ cố định. Những giá trị đó thuộc cấu hình được cung cấp khi triển khai.

Một artifact đáng tin cậy cần có các đặc điểm sau:

1. **Có định danh rõ ràng:** tên ứng dụng, phiên bản, commit hoặc build ID giúp truy ra nguồn tạo ra nó.
2. **Có thể kiểm tra tính toàn vẹn:** checksum hoặc digest giúp xác nhận gói nhận được đúng là gói đã được tạo và lưu trữ.
3. **Có thể tái sử dụng:** cùng một artifact đã được kiểm thử có thể đi qua staging rồi production, trong khi cấu hình được thay theo môi trường.
4. **Có thể truy xuất nguồn gốc:** biết mã nguồn, phụ thuộc, công cụ build và pipeline đã tạo artifact.
5. **Được lưu trữ có quản lý:** registry hoặc artifact repository lưu các phiên bản, quyền truy cập và chính sách lưu giữ.

Ví dụ, orders-api:2.4.1 là một nhãn dễ đọc, còn digest của image xác định chính xác nội dung image. Nếu một nhãn có thể bị gán lại cho image khác, chỉ dựa vào nhãn sẽ khó bảo đảm rằng staging và production chạy cùng một nội dung. Trong quy trình cần độ tin cậy cao, pipeline nên ghi nhận và triển khai theo digest hoặc cơ chế định danh bất biến tương đương.

**Build một lần, triển khai nhiều môi trường** giúp giảm sai khác giữa các lần phát hành. Nếu mỗi môi trường tự build lại từ mã nguồn, kết quả có thể khác do phiên bản compiler, dependency, biến build hoặc thời điểm lấy dữ liệu. Khi dùng cùng artifact đã được kiểm thử, phạm vi thay đổi giữa staging và production chủ yếu nằm ở cấu hình và hạ tầng đích.

## 3. Cấu hình: điều khiển hành vi theo môi trường

Cấu hình là tập hợp các giá trị ảnh hưởng đến cách ứng dụng hoạt động mà không cần thay đổi mã nguồn hoặc build lại artifact. Cấu hình thường bao gồm:

- **Tham số runtime:** cổng lắng nghe, mức log, timeout, số luồng hoặc giới hạn kết nối.
- **Địa chỉ phụ thuộc:** URL của database, cache, message broker hoặc dịch vụ bên ngoài.
- **Cờ tính năng:** bật hoặc tắt một chức năng theo giai đoạn phát hành.
- **Chính sách vận hành:** giới hạn tài nguyên, số bản sao, ngưỡng retry hoặc circuit breaker.
- **Thông tin nhạy cảm:** mật khẩu, token, private key và chứng thư cần được quản lý như secret.

Cấu hình có thể được cung cấp qua biến môi trường, file cấu hình, tham số dòng lệnh, hệ thống quản lý cấu hình hoặc secret manager. Ứng dụng cần có quy tắc rõ ràng về nguồn cấu hình và thứ tự ưu tiên khi nhiều nguồn cùng cung cấp một giá trị. Nếu thứ tự này không nhất quán, cùng một bản triển khai có thể hoạt động khác nhau giữa các lần khởi chạy.

Không nên đóng cứng giá trị riêng của môi trường vào mã nguồn hoặc artifact. Ví dụ, địa chỉ database staging và production cần được cung cấp từ cấu hình tương ứng. Khi cấu hình thay đổi, cần biết thay đổi đó có được ứng dụng nhận ngay hay chỉ có hiệu lực sau khi khởi động lại hoặc tạo phiên bản triển khai mới.

### Phân biệt cấu hình thông thường và secret

Cấu hình thông thường có thể gồm tên môi trường, cổng hoặc timeout. Secret là dữ liệu có thể cấp quyền truy cập hoặc làm lộ hệ thống nếu bị tiết lộ, chẳng hạn mật khẩu database và token API. Secret nên được lưu trong hệ thống quản lý bí mật, cấp quyền theo nguyên tắc tối thiểu và không ghi vào log, image, repository hoặc artifact công khai.

Ứng dụng nên kiểm tra cấu hình ngay khi khởi động. Nếu thiếu biến bắt buộc, URL không hợp lệ hoặc secret không thể truy cập, ứng dụng cần báo lỗi rõ ràng và không giả vờ sẵn sàng. Việc kiểm tra sớm giúp phát hiện lỗi cấu hình trước khi lưu lượng thật được chuyển đến phiên bản mới.

Ví dụ cấu hình minh họa cho một dịch vụ:

~~~yaml
application:
  name: orders-api
  port: 8080
  logLevel: INFO
  requestTimeout: 3s
  database:
    url: ${DATABASE_URL}
    password: ${DATABASE_PASSWORD}
~~~

Đây là ví dụ về cấu trúc cấu hình, không phải định dạng bắt buộc của một nền tảng cụ thể. Giá trị DATABASE_URL và DATABASE_PASSWORD được cung cấp khi chạy; mật khẩu phải đến từ nguồn quản lý secret phù hợp. Không ghi giá trị bí mật thật vào file ví dụ hoặc repository.

## 4. Môi trường: nơi ứng dụng được thực thi

Môi trường triển khai là tập hợp nền tảng, tài nguyên, dịch vụ phụ thuộc, mạng, danh tính và chính sách mà ứng dụng sử dụng khi chạy. Một môi trường có thể nằm trên máy chủ vật lý, máy ảo, nền tảng container, cụm Kubernetes hoặc dịch vụ cloud được quản lý.

Các môi trường thường gặp trong vòng đời phát triển gồm:

| Môi trường | Mục đích chính | Đặc điểm thường gặp |
|---|---|---|
| Development | Phát triển và kiểm tra nhanh | Dữ liệu thử nghiệm, thay đổi thường xuyên, tài nguyên nhỏ |
| Test/QA | Kiểm thử chức năng và tích hợp | Có dịch vụ phụ thuộc và dữ liệu kiểm thử được kiểm soát |
| Staging | Diễn tập phát hành trước production | Cấu trúc gần production, dùng để kiểm tra quy trình triển khai và hành vi vận hành |
| Production | Phục vụ người dùng thật | Yêu cầu cao về bảo mật, độ sẵn sàng, giám sát, sao lưu và kiểm soát thay đổi |

Môi trường không chỉ là một tên như staging hay production. Nó còn bao gồm:

- **Nền tảng chạy:** hệ điều hành, kiến trúc CPU, runtime, container engine hoặc nền tảng điều phối.
- **Tài nguyên:** CPU, bộ nhớ, dung lượng lưu trữ, giới hạn và quota.
- **Mạng:** DNS, địa chỉ IP, cổng, firewall, ingress, load balancer và kết nối đến dịch vụ phụ thuộc.
- **Danh tính và quyền:** service account, role, policy và quyền đọc secret hoặc truy cập tài nguyên.
- **Dữ liệu:** database, schema, dữ liệu mẫu hoặc dữ liệu production; mỗi loại có yêu cầu bảo vệ khác nhau.
- **Vận hành:** log, metrics, tracing, cảnh báo, sao lưu và chính sách khôi phục.

Staging nên tương đồng với production ở những đặc điểm ảnh hưởng đến hành vi ứng dụng, chẳng hạn phiên bản runtime, cách định tuyến mạng, cơ chế xác thực và cách cấp tài nguyên. Nếu staging dùng cấu hình hoặc nền tảng quá khác, kiểm thử có thể bỏ sót lỗi chỉ xuất hiện ở production. Tuy nhiên, không phải mọi giá trị đều cần giống nhau: dữ liệu, quy mô tài nguyên và thông tin truy cập thường phải tách biệt để bảo đảm an toàn và kiểm soát chi phí.

**Sai lệch môi trường (environment drift)** xảy ra khi các môi trường thay đổi theo những cách không được quản lý thống nhất. Ví dụ, staging đã nâng phiên bản runtime nhưng production chưa nâng; một biến cấu hình tồn tại trên máy chủ production nhưng không có trong cấu hình được quản lý; hoặc một cổng mạng được mở thủ công mà không có trong mã hạ tầng. Drift làm cho kết quả kiểm thử khó dự đoán và khiến triển khai phụ thuộc vào những thay đổi không được ghi nhận.

Infrastructure as Code (IaC), cấu hình được quản lý tập trung và quy trình review thay đổi giúp mô tả môi trường bằng phiên bản có thể kiểm tra. Nhờ đó, nhóm vận hành có thể biết môi trường được tạo từ cấu hình nào, phát hiện sai lệch và tái tạo hạ tầng khi cần.

## 5. Tiến trình: ứng dụng đang chạy và được quản lý

Trong ngữ cảnh vận hành, tiến trình (process) là một phiên thực thi của chương trình do hệ điều hành hoặc nền tảng runtime quản lý. Khi triển khai một ứng dụng, artifact được khởi chạy thành tiến trình hoặc đơn vị chạy tương đương, chẳng hạn container hay Pod. Một dịch vụ có thể có một tiến trình hoặc nhiều bản sao để đáp ứng tải và tăng khả năng sẵn sàng.

Tiến trình thường có các thuộc tính cần quản lý:

- **Lệnh khởi chạy và tham số:** xác định chương trình nào được chạy và cách chương trình nhận cấu hình.
- **Danh tính thực thi:** user, group hoặc service account mà tiến trình sử dụng.
- **Tài nguyên:** giới hạn CPU, bộ nhớ, số file mở và các tài nguyên khác.
- **Kết nối:** cổng lắng nghe, socket, kết nối mạng và các dịch vụ phụ thuộc.
- **Vòng đời:** khởi động, sẵn sàng, đang phục vụ, dừng có kiểm soát và kết thúc bất thường.
- **Tín hiệu vận hành:** mã thoát, log, metrics, trạng thái sức khỏe và dấu vết phân tán.

Khởi chạy thành công chưa đồng nghĩa ứng dụng đã sẵn sàng. Tiến trình có thể vẫn đang tải cấu hình, kết nối database, chạy migration hoặc khởi tạo cache. Vì vậy, nền tảng triển khai thường phân biệt trạng thái tiến trình với trạng thái sẵn sàng phục vụ.

Ba loại kiểm tra sức khỏe thường được sử dụng trong môi trường container hoặc hệ thống điều phối:

| Kiểm tra | Mục đích | Khi thất bại |
|---|---|---|
| Startup check | Xác nhận ứng dụng đã hoàn tất giai đoạn khởi động | Nền tảng có thể tiếp tục chờ hoặc khởi động lại theo chính sách |
| Liveness check | Xác nhận tiến trình còn hoạt động và không bị treo | Nền tảng có thể khởi động lại tiến trình |
| Readiness check | Xác nhận ứng dụng hiện có thể nhận lưu lượng | Nền tảng tạm ngừng gửi lưu lượng đến bản sao chưa sẵn sàng |

Các kiểm tra cần phản ánh đúng mục tiêu. Nếu liveness phụ thuộc trực tiếp vào một dịch vụ bên ngoài vốn có thể gián đoạn tạm thời, một sự cố phụ thuộc có thể khiến toàn bộ tiến trình liên tục bị khởi động lại. Readiness có thể kiểm tra các phụ thuộc cần thiết để phục vụ yêu cầu, nhưng cần tránh tạo ra vòng kiểm tra quá nặng hoặc gây tải lên chính dịch vụ phụ thuộc.

Khi dừng phiên bản cũ, hệ thống nên cho tiến trình thời gian kết thúc các yêu cầu đang xử lý, ngừng nhận yêu cầu mới và giải phóng tài nguyên. Cơ chế dừng có kiểm soát (graceful shutdown) giúp giảm lỗi giữa chừng, đặc biệt với API, worker xử lý hàng đợi và tác vụ nền.

### Tiến trình triển khai và tiến trình ứng dụng

Hai cách dùng từ “tiến trình” cần được phân biệt trong thực tế:

- **Quy trình triển khai (deployment workflow)** là chuỗi công việc đưa phiên bản mới vào môi trường: chọn artifact, nạp cấu hình, cập nhật hạ tầng, khởi chạy, kiểm tra và chuyển lưu lượng.
- **Tiến trình ứng dụng (runtime process)** là chương trình đang thực thi sau khi được khởi chạy, nhận yêu cầu hoặc xử lý tác vụ.

Quy trình triển khai điều khiển việc tạo, cập nhật hoặc dừng các tiến trình ứng dụng. Nếu chỉ kiểm tra pipeline đã chạy xong mà không kiểm tra tiến trình và khả năng phục vụ, ta chưa có đủ bằng chứng rằng phát hành thành công.

## 6. Cách bốn thành phần kết hợp trong một lần triển khai

Một quy trình triển khai điển hình có thể được mô tả như sau:

~~~mermaid
flowchart TD
    A[Build mã nguồn] --> B[Đóng gói artifact có phiên bản]
    B --> C[Lưu artifact vào registry]
    C --> D[Chọn môi trường đích]
    D --> E[Nạp cấu hình và secrets]
    E --> F[Khởi chạy tiến trình mới]
    F --> G[Kiểm tra startup, liveness, readiness]
    G --> H{Phiên bản mới sẵn sàng?}
    H -->|Có| I[Chuyển hoặc tăng lưu lượng]
    H -->|Không| J[Giữ lưu lượng ở phiên bản ổn định và xử lý lỗi]
    I --> K[Theo dõi và xác minh sau phát hành]
~~~

Các bước có thể được tự động hóa trong CI/CD, nhưng mỗi bước vẫn cần đầu vào và điều kiện thành công rõ ràng:

1. **Build và đóng gói:** pipeline tạo artifact từ một revision xác định, chạy kiểm tra cần thiết và gắn định danh phiên bản.
2. **Lưu trữ và chọn artifact:** artifact được đưa vào registry; bước triển khai lấy đúng phiên bản hoặc digest đã được phê duyệt.
3. **Chuẩn bị môi trường:** xác nhận hạ tầng, quyền truy cập, mạng, dung lượng và các dịch vụ phụ thuộc đã sẵn sàng.
4. **Cung cấp cấu hình:** nạp giá trị phù hợp với môi trường, lấy secret từ nguồn được cấp quyền và xác thực các giá trị bắt buộc.
5. **Khởi chạy:** tạo tiến trình hoặc bản sao mới theo lệnh, tài nguyên và chính sách vòng đời đã định nghĩa.
6. **Kiểm tra:** chờ startup hoàn tất, xác nhận tiến trình còn sống và kiểm tra readiness trước khi chuyển lưu lượng.
7. **Phát hành và quan sát:** chuyển lưu lượng theo chiến lược rollout, theo dõi lỗi, độ trễ và chỉ số nghiệp vụ; xác minh hành vi sau khi phát hành.

Trong một số hệ thống, thứ tự có thể có thêm bước chuẩn bị dữ liệu hoặc migration schema trước khi phiên bản mới chạy. Thay đổi dữ liệu cần được thiết kế tương thích với các phiên bản đang chạy trong giai đoạn chuyển tiếp, vì lúc rollout có thể đồng thời tồn tại tiến trình cũ và mới.

## 7. Ví dụ: triển khai dịch vụ orders-api

Giả sử nhóm phát triển phát hành orders-api:2.4.1:

- **Artifact:** container image được build từ commit đã kiểm thử và lưu trong registry. Digest được ghi vào thông tin phát hành để xác định chính xác image.
- **Cấu hình:** staging dùng URL database staging, log level DEBUG và giới hạn timeout phù hợp cho kiểm thử. Production dùng URL database production, log level INFO và secret được lấy từ secret manager.
- **Môi trường:** cả hai môi trường đều có runtime tương thích, DNS và quyền truy cập database. Production có giới hạn tài nguyên, chính sách mạng, giám sát và nhiều bản sao phù hợp với tải thật.
- **Tiến trình:** nền tảng khởi chạy các bản sao từ cùng digest. Mỗi bản sao đọc cấu hình, kết nối database, mở cổng HTTP và báo readiness khi có thể phục vụ.

Khi triển khai lên staging, pipeline xác nhận image đúng digest, kiểm tra cấu hình, khởi chạy bản sao và chạy kiểm thử tích hợp. Sau khi đạt điều kiện, cùng artifact được đưa lên production với bộ cấu hình production. Hệ thống có thể tăng dần số bản sao mới và chuyển từng phần lưu lượng sang chúng. Nếu readiness thất bại hoặc chỉ số lỗi vượt ngưỡng, pipeline dừng rollout để nhóm vận hành điều tra; nếu cần, lưu lượng được đưa về phiên bản ổn định trước đó.

Ví dụ này cho thấy mỗi thành phần có một vai trò riêng. Artifact xác định nội dung phần mềm; cấu hình điều chỉnh hành vi; môi trường cung cấp nơi chạy; tiến trình biến artifact thành dịch vụ đang thực thi. Kiểm soát định danh artifact, cấu hình và trạng thái tiến trình giúp nhóm phát hành có thể giải thích điều gì đang chạy ở từng môi trường.

## 8. Lỗi thường gặp khi các thành phần không khớp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Image chạy ở staging nhưng không chạy ở production | Khác runtime, kiến trúc, quyền, tài nguyên hoặc phụ thuộc | So sánh digest, nền tảng, quyền và điều kiện môi trường |
| Ứng dụng khởi động nhưng không kết nối được database | URL, DNS, firewall, credential hoặc quyền sai | Kiểm tra cấu hình đã nạp, secret, phân giải tên và kết nối mạng |
| Pipeline báo thành công nhưng người dùng gặp lỗi | Chỉ kiểm tra lệnh triển khai, chưa xác minh readiness hoặc luồng nghiệp vụ | Kiểm tra health check, log, metrics và thử nghiệm sau phát hành |
| Bản triển khai không thể tái tạo | Artifact bị thay thế, thiếu phiên bản hoặc phụ thuộc không được khóa | Dùng định danh bất biến, digest và metadata build |
| Tiến trình liên tục khởi động lại | Lỗi cấu hình, thiếu tài nguyên, lỗi startup hoặc health check sai | Kiểm tra mã thoát, log khởi động, giới hạn tài nguyên và thiết kế probe |
| Rollback ứng dụng làm lỗi dữ liệu | Schema đã thay đổi theo cách phiên bản cũ không đọc được | Thiết kế migration tương thích ngược và kế hoạch phục hồi dữ liệu |

Khi xử lý sự cố, nên lần theo cùng một chuỗi bằng chứng: artifact nào được chọn, cấu hình thực tế đã nạp, môi trường cung cấp những gì, tiến trình khởi chạy với trạng thái nào và lưu lượng đã được chuyển đến đâu. Cách kiểm tra này giúp khoanh vùng nguyên nhân thay vì chỉ chạy lại pipeline.

## 9. Checklist trước và sau triển khai

**Trước triển khai:**

- [ ] Artifact có phiên bản hoặc digest xác định và truy xuất được nguồn build.
- [ ] Artifact đã qua các kiểm tra cần thiết và được lưu trong registry tin cậy.
- [ ] Cấu hình bắt buộc đã có, đúng môi trường và được kiểm tra hợp lệ.
- [ ] Secret được cấp qua cơ chế an toàn, đúng quyền và không nằm trong artifact.
- [ ] Môi trường có đủ tài nguyên, mạng, quyền và dịch vụ phụ thuộc.
- [ ] Lệnh khởi chạy, giới hạn tài nguyên, health check và thời gian dừng đã được xác định.
- [ ] Kế hoạch rollout, xử lý migration và điều kiện rollback đã rõ ràng.

**Sau triển khai:**

- [ ] Tiến trình mới khởi động ổn định và đạt readiness.
- [ ] Kiểm tra được các luồng chức năng quan trọng bằng dữ liệu phù hợp.
- [ ] Lưu lượng được chuyển theo đúng chiến lược và không có bản sao lỗi nhận traffic.
- [ ] Log, metrics, tracing và cảnh báo cho thấy hệ thống hoạt động bình thường.
- [ ] Kết quả phát hành, artifact, cấu hình và môi trường được ghi nhận để truy vết.

## 10. Kết nối với các chủ đề triển khai tiếp theo

Nắm rõ bốn thành phần giúp hiểu các quyết định ở những phần khác của vòng đời triển khai. Artifact và registry liên quan đến quản lý phiên bản; cấu hình và secrets liên quan đến bảo mật và khác biệt giữa môi trường; tiến trình và health check liên quan đến giám sát, điều phối và khả năng phục hồi. Khi chuyển lưu lượng, cần phối hợp trạng thái tiến trình với chiến lược rolling, blue-green hoặc canary. Khi thay đổi schema hay dữ liệu, cần xét khả năng tương thích giữa phiên bản cũ và mới. Khi phát hành gặp lỗi, việc quay lại artifact trước đó chỉ an toàn nếu cấu hình, môi trường và trạng thái dữ liệu cũng tương thích.

Do đó, triển khai đáng tin cậy là kết quả của việc quản lý đồng bộ artifact, cấu hình, môi trường và tiến trình trong toàn bộ chu trình từ build đến xác minh sau phát hành.
