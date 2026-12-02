# Từ mã nguồn đến phiên bản thực sự phục vụ người dùng

Một ứng dụng hoàn thành việc lập trình và chạy được trên máy của lập trình viên vẫn chưa phải là một dịch vụ sẵn sàng phục vụ người dùng. Để biến mã nguồn thành một phiên bản đang hoạt động ổn định, đội ngũ cần tạo ra một gói phát hành có thể xác định, đưa gói đó vào đúng môi trường, cung cấp cấu hình và dữ liệu tương thích, chuyển lưu lượng đến phiên bản mới, rồi kiểm tra hành vi thực tế sau khi phát hành.

Đó là vòng đời triển khai ứng dụng. Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, người học tìm hiểu toàn bộ quá trình này: từ artifact, cấu hình và môi trường đích đến kiểm tra sức khỏe, điều phối lưu lượng và xác minh sau phát hành; đồng thời học cách chọn chiến lược rollout, xử lý thay đổi dữ liệu, tự động hóa CI/CD và hoàn tác an toàn khi có lỗi.

## 1. Phân biệt mã nguồn, artifact, deployment và release

Bốn khái niệm thường xuất hiện cùng nhau nhưng mô tả những phần việc khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Mã nguồn (source code) | Các tệp và tài nguyên mà nhóm phát triển duy trì | Mã của API đặt hàng, cấu hình build, kiểm thử |
| Artifact | Sản phẩm đầu ra đã được đóng gói từ một lần build và có thể triển khai | Tệp JAR, gói frontend, container image |
| Deployment | Đưa một artifact cùng cấu hình cần thiết vào môi trường đích | Chạy image phiên bản 2.4.1 trên cụm production |
| Release | Cho phép người dùng hoặc một nhóm người dùng tiếp cận chức năng mới | Bật tính năng thanh toán mới cho 10% lưu lượng |

Một lần deployment không nhất thiết làm thay đổi trải nghiệm của tất cả người dùng. Chẳng hạn, nhóm có thể triển khai mã mới lên production nhưng giữ feature flag ở trạng thái tắt. Khi kiểm tra kỹ thuật đạt yêu cầu, nhóm mới bật tính năng cho một nhóm nhỏ. Cách tách deployment khỏi release giúp kiểm soát thời điểm và phạm vi tiếp cận chức năng.

## 2. Tạo artifact có thể truy vết và tái sử dụng

Pipeline thường bắt đầu bằng việc lấy mã nguồn từ hệ thống quản lý phiên bản, cài đặt các phụ thuộc đã khóa phiên bản, biên dịch hoặc đóng gói, rồi chạy kiểm thử. Kết quả là artifact được lưu trong kho lưu trữ như package registry hoặc container registry.

Artifact nên có danh tính rõ ràng. Tùy công nghệ, danh tính đó có thể gồm:

- Tên ứng dụng và phiên bản phát hành.
- Mã commit hoặc mã build đã tạo ra artifact.
- Thời điểm build và phiên bản công cụ build.
- Kết quả kiểm thử, quét lỗ hổng và thông tin nguồn gốc artifact.
- Hash hoặc digest để xác định chính xác nội dung đã được đóng gói.

Với container image, tag như **checkout:2.4.1** giúp con người nhận biết phiên bản, còn digest xác định nội dung image cụ thể. Tag có thể bị gán lại nếu registry cho phép; digest gắn với nội dung nên phù hợp hơn khi cần xác minh chính xác image đã chạy.

Một nguyên tắc quan trọng là **build một lần, triển khai nhiều môi trường**. Cùng một artifact đã được kiểm thử ở staging nên được đưa lên production. Nếu mỗi môi trường tự build lại từ mã nguồn, kết quả có thể khác nhau do phụ thuộc, công cụ build hoặc trạng thái repository thay đổi. Khi có sự cố, việc xác định chính xác gói nào đã được kiểm thử và gói nào đang chạy cũng trở nên khó hơn.

Artifact cần được lưu trong kho có kiểm soát quyền truy cập và chính sách lưu giữ phù hợp. Pipeline phải xác minh rằng artifact đã được tải lên thành công trước khi chuyển sang bước triển khai; không nên tiếp tục chỉ vì lệnh build kết thúc với mã thoát thành công.

## 3. Đưa cấu hình và bí mật vào đúng môi trường

Artifact chứa chương trình, nhưng hành vi của chương trình còn phụ thuộc vào môi trường chạy. Một dịch vụ có thể dùng cơ sở dữ liệu khác nhau ở môi trường phát triển, kiểm thử và production; địa chỉ dịch vụ phụ trợ, giới hạn tài nguyên và chính sách quan sát cũng có thể khác nhau.

Thông thường, cấu hình theo môi trường được cung cấp khi chạy ứng dụng, chẳng hạn qua biến môi trường, tệp cấu hình được mount, ConfigMap hoặc một hệ thống quản lý cấu hình. Mật khẩu, token và khóa mã hóa phải được lấy từ secret manager hoặc cơ chế quản lý bí mật tương đương. Không nhúng bí mật vào mã nguồn, artifact, image, log hay tham số dòng lệnh có thể bị ghi lại.

Ví dụ cấu hình minh họa:

~~~yaml
service:
  name: checkout
  port: 8080

database:
  host: DB_HOST_FROM_ENV
  name: checkout

logging:
  level: INFO
~~~

Giá trị **DB_HOST_FROM_ENV** là chỗ giữ cho tên biến môi trường hoặc giá trị được cung cấp bởi nền tảng triển khai. Mật khẩu kết nối nên được tham chiếu từ kho bí mật theo cơ chế của nền tảng, không đặt trực tiếp trong tệp cấu hình thông thường.

Trước khi khởi động phiên bản mới, hệ thống nên kiểm tra cấu hình bắt buộc, định dạng, quyền truy cập và khả năng kết nối đến các phụ thuộc quan trọng. Kiểm tra sớm giúp phát hiện lỗi thiếu biến môi trường hoặc secret sai quyền trước khi phiên bản nhận lưu lượng thật.

Không phải mọi thay đổi hành vi đều cần một lần triển khai mới. Feature flag có thể bật hoặc tắt chức năng trong lúc cùng một artifact vẫn đang chạy. Tuy vậy, flag cũng cần chủ sở hữu, thời hạn xem xét và quy tắc mặc định an toàn; flag cũ không được quản lý sẽ làm cấu hình hệ thống ngày càng khó hiểu.

## 4. Triển khai vào môi trường đích

Môi trường đích là nơi artifact được thực thi và kết nối với các dịch vụ cần thiết. Tùy kiến trúc, môi trường đó có thể là máy chủ vật lý, máy ảo, nền tảng container, cụm Kubernetes hoặc dịch vụ cloud được quản lý.

Một deployment thường cần thực hiện các việc sau:

1. Xác thực quyền truy cập vào môi trường và lấy cấu hình tương ứng.
2. Tải đúng artifact theo phiên bản hoặc digest đã chọn.
3. Chuẩn bị tài nguyên chạy, mạng, volume và danh tính dịch vụ.
4. Khởi động instance mới hoặc thay thế instance cũ theo chiến lược rollout.
5. Chờ ứng dụng khởi động và xác nhận trạng thái sẵn sàng.
6. Chỉ chuyển lưu lượng khi các điều kiện kiểm tra đã đạt.

Deployment cần có thể lặp lại. Nếu cùng một artifact và cùng một bộ cấu hình được triển khai lại trong điều kiện tương đương, quy trình nên tạo ra trạng thái mong đợi có thể dự đoán. Những bước thực hiện thủ công, không được ghi lại hoặc phụ thuộc vào trí nhớ của người vận hành làm tăng nguy cơ các môi trường bị lệch nhau.

## 5. Chọn chiến lược rollout phù hợp

Rollout là cách thay thế phiên bản đang chạy bằng phiên bản mới. Chiến lược phù hợp phụ thuộc vào khả năng chịu gián đoạn, số lượng instance, năng lực tài nguyên, cách quản lý phiên người dùng và mức độ rủi ro của thay đổi.

| Chiến lược | Cách hoạt động | Ưu điểm | Điểm cần cân nhắc |
|---|---|---|---|
| Recreate | Dừng phiên bản cũ rồi khởi chạy phiên bản mới | Đơn giản, dễ hiểu | Có thể gây gián đoạn trong thời gian thay thế |
| Rolling update | Thay từng nhóm instance, giữ một phần phiên bản cũ phục vụ trong quá trình cập nhật | Giảm nhu cầu tạo môi trường song song | Có thể đồng thời tồn tại hai phiên bản; cần tương thích API và dữ liệu |
| Blue-Green | Duy trì hai môi trường; triển khai và kiểm tra phiên bản mới ở môi trường chưa nhận lưu lượng rồi chuyển traffic | Chuyển đổi nhanh, có đường quay lại rõ | Tốn tài nguyên; dữ liệu dùng chung và phiên người dùng cần được xử lý cẩn thận |
| Canary | Chuyển một tỷ lệ nhỏ lưu lượng sang phiên bản mới, đánh giá rồi tăng dần | Giới hạn phạm vi ảnh hưởng và thu thập tín hiệu thực tế | Cần định tuyến theo tỷ lệ và hệ thống đo lường đáng tin cậy |

### Rolling update

Giả sử một dịch vụ có bốn instance. Thay vì dừng cả bốn cùng lúc, bộ điều phối có thể tạo một instance mới, chờ instance đó sẵn sàng, rồi mới loại bỏ một instance cũ. Quy trình lặp lại cho đến khi toàn bộ nhóm chạy phiên bản mới.

Trong thời gian chuyển đổi, phiên bản cũ và mới có thể cùng xử lý yêu cầu. Vì vậy, thay đổi giao thức nội bộ, cấu trúc dữ liệu hoặc định dạng message phải tương thích trong giai đoạn chuyển tiếp. Nếu phiên bản mới không thể đọc dữ liệu do phiên bản cũ tạo ra, rollout có thể thất bại dù từng instance khởi động thành công.

### Blue-Green

Blue là môi trường đang phục vụ người dùng; Green là môi trường được chuẩn bị cho phiên bản mới. Sau khi Green vượt qua kiểm tra, bộ định tuyến chuyển lưu lượng sang Green. Nếu phát hiện lỗi, có thể chuyển lưu lượng trở lại Blue khi Blue vẫn còn khả năng hoạt động và dữ liệu chưa bị thay đổi theo cách không tương thích.

Chuyển traffic có thể nhanh, nhưng không có nghĩa mọi thứ đều được hoàn tác tức thì. Những thao tác đã ghi vào cơ sở dữ liệu, gửi email hoặc gọi hệ thống thanh toán là tác động bên ngoài môi trường ứng dụng. Cần thiết kế tính lặp an toàn, đối soát và xử lý dữ liệu riêng.

### Canary

Canary bắt đầu bằng một tỷ lệ nhỏ, ví dụ 5% lưu lượng, cho phiên bản mới. Hệ thống so sánh tỷ lệ lỗi, độ trễ và các chỉ số nghiệp vụ giữa nhóm canary với nhóm ổn định. Nếu các chỉ số nằm trong ngưỡng chấp nhận được, tỷ lệ có thể tăng lên 25%, 50% rồi 100%. Nếu vượt ngưỡng, pipeline dừng tăng lưu lượng và chuyển về phiên bản ổn định.

Canary chỉ hữu ích khi mẫu lưu lượng đủ đại diện và các chỉ số phản ánh đúng trải nghiệm. Một tỷ lệ nhỏ nhưng chỉ chứa loại yêu cầu rất đơn giản có thể bỏ sót lỗi xảy ra ở luồng nghiệp vụ phức tạp.

## 6. Quản lý thay đổi cơ sở dữ liệu và dữ liệu dùng chung

Triển khai ứng dụng thường đi cùng thay đổi schema hoặc cách diễn giải dữ liệu. Đây là một trong những nguyên nhân khiến rollback khó hơn việc chỉ đổi lại image.

Giả sử phiên bản mới cần thêm cột **delivery_note** vào bảng đơn hàng. Nếu phiên bản mới lập tức yêu cầu cột này tồn tại và phiên bản cũ không biết cách xử lý dữ liệu mới, rollout rolling có thể tạo ra trạng thái mà hai phiên bản không thể cùng hoạt động.

Một cách giảm rủi ro là mô hình **expand – migrate – contract**:

1. **Expand:** thêm cấu trúc mới theo cách tương thích ngược, chẳng hạn thêm cột cho phép giá trị rỗng hoặc thêm bảng mới mà phiên bản cũ vẫn hoạt động.
2. **Migrate:** cập nhật dữ liệu cũ theo từng đợt, có giới hạn tốc độ và theo dõi tiến độ.
3. **Chuyển ứng dụng:** triển khai mã có thể đọc dữ liệu cũ và mới, sau đó chuyển dần sang ghi hoặc đọc cấu trúc mới.
4. **Contract:** chỉ xóa cột, bảng hoặc đường tương thích cũ sau khi chắc chắn mọi phiên bản đang chạy không còn phụ thuộc vào chúng.

Migration cần được quản lý như một phần của release. Nhóm nên xem xét thời gian chạy, khóa bảng, dung lượng phát sinh, khả năng chạy lại, tính idempotent và cách phục hồi nếu migration dừng giữa chừng. Với bảng lớn, có thể cần backfill theo lô thay vì cập nhật toàn bộ trong một transaction dài.

Không phải migration nào cũng có thể rollback bằng một lệnh ngược. Khi đã xóa hoặc biến đổi dữ liệu theo cách mất thông tin, phương án an toàn có thể là sửa tiến về phía trước (forward fix), khôi phục từ backup theo quy trình đã kiểm chứng hoặc chạy tác vụ đối soát. Backup chỉ có giá trị vận hành khi nhóm biết thời gian khôi phục và đã thử phục hồi.

## 7. Tự động hóa quy trình bằng CI/CD

CI (Continuous Integration) tự động tích hợp và kiểm tra thay đổi mã nguồn. CD (Continuous Delivery hoặc Continuous Deployment, tùy cách tổ chức) tự động hóa việc chuẩn bị và đưa artifact qua các môi trường. Pipeline giúp các bước được thực hiện nhất quán, có log và có thể truy vết.

Một pipeline triển khai điển hình có thể gồm:

~~~yaml
pipeline:
  validate:
    - checkout_source
    - install_locked_dependencies
    - lint_and_unit_tests

  build:
    - build_artifact
    - calculate_digest
    - publish_artifact

  verify:
    - dependency_and_image_scan
    - deploy_to_staging
    - integration_and_smoke_tests

  production:
    - verify_approval_or_release_policy
    - deploy_canary
    - evaluate_health_and_business_metrics
    - increase_traffic_or_rollback
~~~

Đây là sơ đồ logic, không phải cú pháp có thể chạy trực tiếp trên mọi hệ thống CI/CD. Tên bước và cách khai báo phụ thuộc vào nền tảng mà tổ chức sử dụng.

Pipeline tốt cần xác định rõ điều kiện thành công của từng bước. Ví dụ, bước publish chỉ thành công khi registry trả về artifact có thể tải lại; bước deploy chỉ thành công khi workload được tạo đúng; bước smoke test chỉ thành công khi các luồng quan trọng trả về kết quả mong đợi.

Các thông tin về commit, artifact digest, cấu hình, môi trường, người phê duyệt và kết quả rollout nên được lưu cùng bản ghi phát hành. Khi cần điều tra, nhóm có thể trả lời được phiên bản nào đang chạy, được tạo từ thay đổi nào và đã đi qua những cổng kiểm tra nào.

Tự động hóa không loại bỏ nhu cầu phán đoán. Với thay đổi có tác động lớn, tổ chức có thể yêu cầu phê duyệt, cửa sổ triển khai hoặc rollout theo từng vùng. Phê duyệt cần gắn với thông tin cụ thể như phạm vi ảnh hưởng, kết quả kiểm thử và kế hoạch phục hồi.

## 8. Kiểm tra sức khỏe trước và trong khi phục vụ

Một tiến trình đang chạy chưa chắc đã sẵn sàng nhận yêu cầu. Kiểm tra sức khỏe (health check) cung cấp tín hiệu để bộ điều phối và hệ thống giám sát quyết định instance có thể phục vụ hay cần được xử lý.

Ba loại probe thường gặp trong nền tảng điều phối container:

| Loại kiểm tra | Câu hỏi cần trả lời | Hành động thường gắn với kết quả |
|---|---|---|
| Startup probe | Ứng dụng đã khởi động xong chưa? | Cho phép ứng dụng có thời gian khởi động dài trước khi áp dụng các probe khác |
| Readiness probe | Instance hiện có thể nhận lưu lượng chưa? | Thêm hoặc loại instance khỏi nhóm endpoint phục vụ |
| Liveness probe | Tiến trình có còn ở trạng thái có thể tiếp tục hoạt động không? | Khởi động lại container khi kiểm tra thất bại liên tiếp theo chính sách |

Readiness và liveness có mục đích khác nhau. Nếu readiness thất bại, instance thường được ngừng nhận lưu lượng nhưng không nhất thiết bị khởi động lại. Nếu liveness thất bại, nền tảng có thể khởi động lại container. Dùng liveness để kiểm tra một dịch vụ phụ trợ tạm thời bị gián đoạn có thể khiến nhiều instance khởi động lại liên tục, làm sự cố lan rộng.

Endpoint health check nên phản ánh trạng thái cần thiết cho quyết định vận hành. Một kiểm tra quá nông có thể báo khỏe dù luồng nghiệp vụ chính đang lỗi; kiểm tra quá sâu, phụ thuộc vào mọi dịch vụ bên ngoài, lại có thể làm instance bị đánh dấu không khỏe khi một thành phần không thiết yếu gặp sự cố. Cần xác định rõ phụ thuộc nào thực sự quyết định khả năng phục vụ.

## 9. Điều phối lưu lượng và bảo vệ người dùng

Sau khi phiên bản mới sẵn sàng, bộ định tuyến hoặc load balancer quyết định yêu cầu đi đến instance nào. Trong rollout, hệ thống có thể chỉ đưa endpoint đã readiness vào pool, phân phối theo tỷ lệ, chuyển theo nhóm người dùng hoặc rút dần instance cũ.

Khi loại một instance khỏi pool, cần cho các yêu cầu đang xử lý có thời gian hoàn tất (connection draining hoặc graceful shutdown). Nếu dừng tiến trình ngay lập tức, người dùng có thể gặp lỗi giữa chừng dù phiên bản mới đã khỏe.

Một số yếu tố cần xem xét khi điều phối traffic:

- **Phiên người dùng:** nếu ứng dụng lưu session trong bộ nhớ instance, việc chuyển yêu cầu sang instance khác có thể làm mất trạng thái. Lưu session ở nơi dùng chung hoặc thiết kế stateless giúp rollout linh hoạt hơn.
- **Kết nối dài:** WebSocket, streaming và kết nối TCP dài cần chính sách chuyển đổi riêng; thay đổi tỷ lệ traffic không tự động di chuyển kết nối đang mở.
- **Giới hạn tải:** phiên bản mới có thể tiêu thụ CPU, bộ nhớ hoặc kết nối cơ sở dữ liệu nhiều hơn. Tăng traffic quá nhanh có thể làm quá tải cả ứng dụng lẫn phụ thuộc.
- **Phân vùng:** triển khai theo vùng hoặc cụm giúp giới hạn phạm vi ảnh hưởng và phát hiện lỗi phụ thuộc vào một khu vực.
- **Khả năng tương thích:** khi hai phiên bản cùng chạy, API, message và dữ liệu dùng chung phải tương thích trong khoảng thời gian chuyển tiếp.

## 10. Xác minh sau phát hành

Triển khai hoàn tất về mặt kỹ thuật chỉ cho biết nền tảng đã thực hiện các bước được yêu cầu. Nhóm vẫn cần xác minh phiên bản mới có phục vụ đúng hành vi mong đợi hay không.

Một quy trình xác minh thường kết hợp:

1. **Smoke test:** kiểm tra nhanh các đường đi thiết yếu như đăng nhập, đọc dữ liệu và tạo đơn hàng thử nghiệm.
2. **Synthetic check:** gửi yêu cầu mô phỏng từ bên ngoài để xác nhận hệ thống có thể được truy cập qua đường đi thực tế.
3. **Metrics:** theo dõi tỷ lệ lỗi, độ trễ, lưu lượng, CPU, bộ nhớ, số kết nối và hàng đợi.
4. **Logs và traces:** tìm lỗi mới, timeout, retry bất thường và vị trí thời gian bị tiêu tốn trong một request.
5. **Chỉ số nghiệp vụ:** theo dõi tỷ lệ thanh toán thành công, đơn hàng được tạo hoặc tác vụ hoàn tất.

Các tín hiệu nên được so sánh với baseline trước phát hành và theo từng phiên bản khi có thể. Chỉ số tổng hợp toàn hệ thống có thể che giấu lỗi chỉ xảy ra trên phiên bản mới hoặc một nhóm người dùng cụ thể.

Nhóm cần định nghĩa trước ngưỡng dừng rollout. Ví dụ: nếu tỷ lệ lỗi của canary cao hơn ngưỡng đã thống nhất trong một khoảng thời gian đủ dài, pipeline ngừng tăng traffic và kích hoạt quy trình phục hồi. Ngưỡng phải xét đến lưu lượng nền và độ biến động thông thường để tránh phản ứng quá mức với một mẫu nhỏ.

Không nên chỉ dựa vào một tín hiệu. CPU tăng có thể là bình thường khi tải tăng; độ trễ tăng kèm tỷ lệ lỗi và số lần retry tăng lại là dấu hiệu đáng quan tâm hơn. Kết hợp metrics, logs, traces và chỉ số nghiệp vụ giúp xác định tác động thực tế.

## 11. Hoàn tác và xử lý khi triển khai gặp lỗi

Rollback là đưa hệ thống về một trạng thái phát hành đã biết là ổn định. Tùy nguyên nhân, việc phục hồi có thể bao gồm đổi traffic về phiên bản cũ, triển khai lại artifact trước đó, khôi phục cấu hình, tắt feature flag hoặc áp dụng một bản sửa tiến về phía trước.

Trước khi triển khai, cần xác định:

- Artifact và cấu hình nào là phiên bản ổn định gần nhất.
- Điều kiện nào sẽ dừng rollout hoặc kích hoạt rollback.
- Ai hoặc hệ thống nào có quyền thực hiện thao tác phục hồi.
- Những thay đổi dữ liệu nào đã diễn ra và có tương thích với phiên bản cũ không.
- Cách kiểm tra hệ thống đã trở lại trạng thái phục vụ ổn định.

Với lỗi chỉ nằm ở mã ứng dụng và dữ liệu vẫn tương thích, chuyển traffic về phiên bản cũ thường là lựa chọn nhanh. Nếu migration đã xóa cột mà phiên bản cũ cần dùng, đổi image về bản cũ có thể khiến dịch vụ lỗi nặng hơn. Vì vậy, khả năng rollback phải được thiết kế cùng migration và rollout.

Một số lỗi phù hợp hơn với forward fix. Ví dụ, nếu phiên bản mới có lỗi nhỏ nhưng schema đã được mở rộng theo cách tương thích, nhóm có thể sửa và phát hành bản kế tiếp thay vì đảo ngược migration. Quyết định cần dựa trên mức độ ảnh hưởng, thời gian khôi phục, tính toàn vẹn dữ liệu và khả năng kiểm soát lưu lượng.

Sau khi phục hồi, nhóm cần xác minh lại readiness, smoke test, metrics và chỉ số nghiệp vụ. Đồng thời lưu lại artifact, cấu hình, thời điểm, tín hiệu kích hoạt và thao tác đã thực hiện để phục vụ điều tra nguyên nhân và cải thiện quy trình.

## 12. Ví dụ xuyên suốt: phát hành phiên bản mới của dịch vụ đặt hàng

Giả sử nhóm phát triển dịch vụ **checkout** phiên bản 2.4.1. Phiên bản này bổ sung trường ghi chú giao hàng và cải thiện bước xác nhận thanh toán.

**Bước 1 – Build:** CI lấy commit đã được review, cài phụ thuộc theo lockfile, chạy unit test và tạo container image. Image được gắn tag phiên bản, tính digest và đẩy lên registry. Pipeline lưu mã commit cùng kết quả kiểm tra.

**Bước 2 – Chuẩn bị môi trường:** pipeline lấy cấu hình staging, secret kết nối cơ sở dữ liệu và cấu hình dịch vụ thanh toán từ nguồn quản lý tương ứng. Ứng dụng kiểm tra cấu hình bắt buộc trước khi khởi động.

**Bước 3 – Mở rộng schema:** migration thêm cột ghi chú giao hàng theo cách tương thích với phiên bản cũ. Việc backfill dữ liệu cũ được thực hiện theo lô và có theo dõi tiến độ.

**Bước 4 – Triển khai canary:** một phần nhỏ instance chạy image 2.4.1. Readiness chỉ cho phép instance nhận traffic sau khi khởi động và hoàn tất kiểm tra cần thiết. Bộ định tuyến gửi 5% lưu lượng phù hợp đến nhóm canary.

**Bước 5 – Đánh giá:** pipeline chạy smoke test cho luồng tạo đơn hàng và thanh toán. Nhóm theo dõi lỗi HTTP, độ trễ, timeout từ cổng thanh toán và tỷ lệ thanh toán thành công. Nếu các chỉ số đạt ngưỡng, tỷ lệ traffic tăng dần.

**Bước 6 – Hoàn tất:** sau khi toàn bộ traffic chuyển sang phiên bản mới và hệ thống ổn định, nhóm tiếp tục theo dõi. Chỉ khi không còn phiên bản cũ sử dụng schema cũ mới xem xét bước contract để loại bỏ cấu trúc tương thích trước đó.

Nếu canary phát hiện tỷ lệ thanh toán lỗi tăng, pipeline dừng tăng traffic và chuyển yêu cầu về phiên bản ổn định. Vì schema đã được mở rộng theo hướng tương thích, phiên bản cũ vẫn có thể tiếp tục hoạt động. Nhóm điều tra lỗi, sửa mã và phát hành lại sau khi xác minh.

Ví dụ này cho thấy deployment là chuỗi quyết định có quan hệ với nhau. Artifact đúng nhưng cấu hình sai vẫn có thể làm dịch vụ không khởi động; ứng dụng khỏe nhưng migration không tương thích vẫn có thể làm rollout thất bại; rollout thành công nhưng không theo dõi chỉ số nghiệp vụ vẫn có thể để lỗi đến với người dùng.

## 13. Checklist cho một lần phát hành

Trước khi triển khai, nhóm có thể rà soát các câu hỏi sau:

- [ ] Artifact có phiên bản hoặc digest xác định, có thể tải lại và truy vết về commit nguồn.
- [ ] Kiểm thử, kiểm tra phụ thuộc và các cổng chất lượng bắt buộc đã đạt.
- [ ] Cấu hình môi trường và secret đã được xác thực, có quyền truy cập phù hợp.
- [ ] Kế hoạch migration tương thích với các phiên bản cùng tồn tại và có phương án phục hồi dữ liệu.
- [ ] Chiến lược rollout phù hợp với yêu cầu sẵn sàng, năng lực tài nguyên và mức độ rủi ro.
- [ ] Readiness, liveness và startup check phản ánh đúng trạng thái cần kiểm tra.
- [ ] Pipeline có smoke test, ngưỡng dừng rollout và cách chuyển traffic về trạng thái ổn định.
- [ ] Metrics, logs, traces và chỉ số nghiệp vụ có thể quan sát trong suốt quá trình.
- [ ] Có người chịu trách nhiệm, runbook và thông tin liên hệ khi cần xử lý sự cố.
- [ ] Sau phát hành đã xác minh phiên bản thực tế đang chạy và hành vi người dùng mong đợi.

Một lần phát hành đáng tin cậy kết thúc khi đội ngũ xác nhận được cả ba điều: đúng artifact đang chạy trong đúng môi trường, lưu lượng được chuyển theo kế hoạch, và hệ thống tiếp tục đáp ứng yêu cầu kỹ thuật lẫn nghiệp vụ. CI/CD giúp lặp lại quy trình; rollout và health check giới hạn rủi ro khi thay đổi; quan sát sau phát hành và kế hoạch phục hồi giúp đội ngũ phản ứng có kiểm soát khi thực tế khác với dự đoán.
