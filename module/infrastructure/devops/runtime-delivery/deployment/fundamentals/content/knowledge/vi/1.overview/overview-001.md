# Triển khai phần mềm (deployment) là gì và giải quyết vấn đề nào

Một ứng dụng chỉ có thể phục vụ người dùng khi mã nguồn đã được chuyển thành phiên bản có thể chạy, được đưa đến môi trường đích và được khởi động với cấu hình phù hợp. Quá trình đưa phiên bản đó vào môi trường vận hành được gọi là **triển khai phần mềm (deployment)**.

Deployment là một phần của vòng đời đưa ứng dụng vào sử dụng. Công việc này bao gồm chuẩn bị artifact, cung cấp cấu hình và bí mật, chọn môi trường đích, cài đặt hoặc cập nhật phiên bản, kiểm tra sức khỏe ứng dụng, điều phối lưu lượng và xác minh sau khi thay đổi. Vì vậy, triển khai không đơn thuần là sao chép một tệp lên máy chủ. Một lần triển khai chỉ có ý nghĩa khi phiên bản mới thực sự chạy được trong môi trường dự kiến và hệ thống vẫn đáp ứng yêu cầu vận hành.

## 1. Từ mã nguồn đến phiên bản đang chạy

Trong quá trình phát triển, lập trình viên thường chạy ứng dụng trên máy cá nhân. Môi trường đó có thể chứa thư viện, biến môi trường, dữ liệu thử nghiệm và công cụ mà máy chủ thật không có. Để ứng dụng hoạt động ổn định ở nơi khác, nhóm phát triển cần tạo ra một đơn vị bàn giao rõ ràng và một quy trình đưa đơn vị đó vào môi trường đích.

Một luồng điển hình có thể được mô tả như sau:

```mermaid
flowchart LR
    A[Ma nguon] --> B[Build va kiem thu]
    B --> C[Artifact co phien ban]
    C --> D[Chuan bi cau hinh va moi truong]
    D --> E[Deploy]
    E --> F[Kiem tra health]
    F --> G[Dieu phoi traffic]
    G --> H[Xac minh va theo doi]
```

Các bước có thể được tự động hóa bằng pipeline CI/CD, nhưng mỗi bước vẫn giải quyết một trách nhiệm riêng:

- **Mã nguồn và build:** mã nguồn được biên dịch, đóng gói hoặc xây dựng thành sản phẩm có thể thực thi.
- **Artifact:** gói triển khai được định danh bằng phiên bản hoặc mã băm. Ví dụ gồm tệp thực thi, gói ứng dụng, container image hoặc gói phát hành.
- **Cấu hình và môi trường:** ứng dụng nhận các thiết lập cần thiết cho môi trường đích, chẳng hạn địa chỉ dịch vụ phụ thuộc, giới hạn tài nguyên và thông tin xác thực.
- **Cài đặt hoặc cập nhật:** artifact được đưa vào nền tảng chạy ứng dụng, chẳng hạn máy chủ, máy ảo, cụm container hoặc nền tảng đám mây.
- **Kiểm tra và chuyển lưu lượng:** hệ thống xác nhận phiên bản mới khởi động đúng, sau đó cho phép người dùng hoặc dịch vụ khác gửi yêu cầu đến phiên bản đó.
- **Xác minh sau triển khai:** nhóm vận hành kiểm tra hành vi thực tế, lỗi, độ trễ và các chỉ số quan trọng để phát hiện sự cố sớm.

Các bước trên tạo thành một chuỗi có liên hệ với nhau. Chẳng hạn, một container image được tạo thành công chưa chứng minh ứng dụng đã triển khai thành công: image còn phải được tải đến môi trường đích, chạy với cấu hình hợp lệ, vượt qua kiểm tra sức khỏe và nhận được lưu lượng phù hợp.

## 2. Những thành phần cần có trong một lần deployment

**Artifact triển khai** là đầu ra đã được đóng gói từ quá trình build. Artifact nên có định danh rõ ràng để nhóm có thể biết chính xác phiên bản nào đang chạy và có thể triển khai lại cùng một phiên bản khi cần. Với container, định danh có thể là tên image kèm tag phiên bản hoặc digest. Dùng một tag thay đổi liên tục như `latest` khiến việc truy vết và khôi phục khó tin cậy hơn.

**Cấu hình** mô tả cách ứng dụng hoạt động trong một môi trường cụ thể. Cùng một artifact có thể chạy ở môi trường kiểm thử và môi trường production với các cấu hình khác nhau, ví dụ địa chỉ cơ sở dữ liệu, tên hàng đợi, mức log hoặc giới hạn tài nguyên. Tách cấu hình khỏi artifact giúp nhóm không phải tạo một bản build riêng cho từng môi trường.

**Bí mật (secrets)** là thông tin cần được bảo vệ, như mật khẩu, token và khóa truy cập. Chúng cần được cấp từ cơ chế quản lý bí mật phù hợp và giới hạn quyền đọc. Không nên nhúng bí mật trực tiếp vào mã nguồn, image hoặc tệp cấu hình được lưu công khai.

**Môi trường đích** là nơi ứng dụng sẽ chạy. Một hệ thống có thể có môi trường development, test, staging và production. Mỗi môi trường có tài nguyên, quyền truy cập, dữ liệu và mức độ quan trọng khác nhau. Quy trình triển khai cần xác định rõ đích đến để tránh đưa nhầm phiên bản hoặc cấu hình vào hệ thống đang phục vụ người dùng.

**Nền tảng thực thi** cung cấp tài nguyên để chạy ứng dụng: hệ điều hành, máy chủ, máy ảo, container runtime, bộ điều phối hoặc dịch vụ nền tảng. Nền tảng này quyết định cách ứng dụng được khởi động, giám sát, mở rộng và kết nối với các dịch vụ khác.

**Cơ chế kiểm tra và điều phối lưu lượng** xác định khi nào phiên bản mới đủ điều kiện nhận yêu cầu. Health check, readiness check, bộ cân bằng tải hoặc cơ chế định tuyến trong nền tảng điều phối giúp ngăn lưu lượng đi đến một phiên bản chưa sẵn sàng.

## 3. Deployment giải quyết những vấn đề nào?

### Giảm khác biệt giữa các môi trường

Một ứng dụng có thể chạy tốt trên máy của lập trình viên nhưng lỗi ở staging hoặc production vì phiên bản thư viện, biến môi trường, quyền truy cập hay dịch vụ phụ thuộc khác nhau. Nếu nhóm triển khai bằng các thao tác thủ công riêng lẻ, những khác biệt này rất dễ tích tụ.

Quy trình deployment chuẩn hóa cách chọn artifact, nạp cấu hình và khởi động ứng dụng. Nhờ đó, cùng một artifact có thể được đưa qua nhiều môi trường theo các bước nhất quán, trong khi cấu hình được cung cấp riêng cho từng môi trường. Cách làm này giảm hiện tượng “máy tôi chạy được” và giúp tái hiện sự cố dễ hơn.

### Làm cho việc phát hành có thể lặp lại và truy vết

Khi triển khai thủ công, người thực hiện có thể quên một bước, dùng nhầm tệp hoặc thay đổi cấu hình mà không ghi lại. Kết quả là nhóm khó trả lời những câu hỏi cơ bản: phiên bản nào đang chạy, được triển khai lúc nào, bởi quy trình nào và thay đổi nào đã đi kèm?

Deployment có kiểm soát gắn mỗi lần thay đổi với artifact, môi trường, cấu hình và lịch sử thực thi cụ thể. Nhờ vậy, nhóm có thể tái triển khai một phiên bản đã biết, so sánh hai lần triển khai và điều tra nguyên nhân khi có lỗi.

### Hạn chế gián đoạn dịch vụ và rủi ro thay đổi

Thay thế toàn bộ phiên bản đang chạy trong một thời điểm có thể làm dịch vụ ngừng đáp ứng trong lúc ứng dụng khởi động. Nếu phiên bản mới có lỗi, toàn bộ người dùng có thể bị ảnh hưởng. Deployment cho phép tổ chức việc thay đổi theo từng bước và kiểm tra ở mỗi bước.

Tùy yêu cầu hệ thống, nhóm có thể dùng rolling deployment để thay thế từng nhóm instance, blue-green deployment để chuyển lưu lượng giữa hai môi trường phiên bản, hoặc canary deployment để thử phiên bản mới với một phần lưu lượng nhỏ. Các chiến lược này có cách vận hành và đánh đổi khác nhau, nhưng đều hướng đến việc giới hạn phạm vi ảnh hưởng khi thay đổi.

### Đưa ứng dụng đến đúng nơi và đủ điều kiện vận hành

Ứng dụng cần tài nguyên, quyền truy cập mạng, dịch vụ phụ thuộc và cấu hình tương ứng với môi trường đích. Một deployment tốt xác định những điều kiện đó trước khi chuyển phiên bản vào phục vụ. Health check và readiness check giúp phân biệt tiến trình đã khởi động với ứng dụng thực sự sẵn sàng xử lý yêu cầu.

### Hỗ trợ phục hồi khi triển khai gặp lỗi

Một phiên bản mới có thể gây lỗi khởi động, tăng tỷ lệ phản hồi lỗi hoặc làm độ trễ vượt ngưỡng. Quy trình deployment cần cung cấp thông tin để phát hiện tình trạng này và một phương án phục hồi đã được chuẩn bị. Tùy tình huống, nhóm có thể rollback về phiên bản trước hoặc roll forward bằng một bản sửa lỗi. Khả năng phục hồi đặc biệt quan trọng khi thay đổi phần mềm đi cùng thay đổi dữ liệu.

## 4. Một lần triển khai thường diễn ra như thế nào?

Quy trình cụ thể tùy nền tảng, nhưng có thể chia thành các chặng sau:

1. **Xác định phiên bản:** chọn artifact đã được build và kiểm thử; ghi nhận phiên bản hoặc digest để biết chính xác nội dung sẽ triển khai.
2. **Kiểm tra điều kiện:** xác nhận môi trường đích, quyền truy cập, tài nguyên, cấu hình, secrets và các dịch vụ phụ thuộc đã sẵn sàng.
3. **Thực hiện rollout:** cài đặt phiên bản mới theo chiến lược đã chọn. Quy trình cần biết có thể cập nhật toàn bộ cùng lúc hay phải thay từng nhóm instance.
4. **Kiểm tra khởi động và sức khỏe:** xác nhận tiến trình chạy, các phụ thuộc thiết yếu có thể truy cập và ứng dụng đáp ứng tiêu chí readiness.
5. **Điều phối lưu lượng:** cho phép bộ cân bằng tải hoặc hệ thống định tuyến gửi yêu cầu đến phiên bản mới theo phạm vi đã định.
6. **Xác minh sau triển khai:** kiểm tra chức năng quan trọng và theo dõi log, metric, trace hoặc cảnh báo để so sánh tình trạng trước và sau thay đổi.
7. **Hoàn tất hoặc phục hồi:** ghi nhận kết quả triển khai; nếu các tiêu chí không đạt, dừng rollout và thực hiện phương án rollback hoặc sửa lỗi đã chuẩn bị.

Không phải hệ thống nào cũng cần một công cụ riêng cho từng chặng. Một nền tảng điều phối có thể tự thực hiện rollout, health check và điều phối lưu lượng. Dù vậy, nhóm vẫn cần hiểu mục đích của từng chặng để cấu hình đúng và xác định được điểm thất bại khi có sự cố.

## 5. Ví dụ: triển khai một API đặt hàng

Giả sử nhóm phát triển dịch vụ `orders-api` và chuẩn bị đưa phiên bản `2.3.1` lên production. Pipeline tạo container image `orders-api:2.3.1` sau khi build và chạy kiểm thử. Image được lưu trong registry, còn cấu hình production chứa địa chỉ cơ sở dữ liệu, tên dịch vụ thanh toán và các giới hạn tài nguyên. Thông tin đăng nhập được lấy từ kho secrets của nền tảng.

Khi bắt đầu deployment, hệ thống cập nhật các instance theo chiến lược rolling. Instance mới khởi động và thực hiện readiness check. Những instance chưa sẵn sàng chưa nhận lưu lượng. Khi một nhóm instance vượt qua kiểm tra, bộ cân bằng tải có thể đưa chúng vào phục vụ trong khi các instance còn lại tiếp tục được cập nhật.

Sau khi rollout, nhóm kiểm tra một luồng đặt hàng thử nghiệm và theo dõi tỷ lệ lỗi, độ trễ cùng log của dịch vụ. Nếu tỷ lệ lỗi tăng bất thường, nhóm dừng rollout để điều tra. Nếu nguyên nhân nằm ở phiên bản ứng dụng và phiên bản trước vẫn tương thích với dữ liệu hiện tại, nhóm có thể đưa lưu lượng trở lại phiên bản trước. Nếu deployment có thay đổi cấu trúc dữ liệu, việc phục hồi cần được đánh giá riêng vì chỉ khôi phục image cũ chưa chắc đã đưa dữ liệu về trạng thái tương thích.

Ví dụ này cho thấy thành công của deployment phụ thuộc vào cả artifact, cấu hình, môi trường, trạng thái ứng dụng và cách điều phối lưu lượng. Một lệnh cập nhật image chỉ là một phần của quy trình.

## 6. Phân biệt deployment và release

Hai khái niệm này thường đi cùng nhau nhưng mô tả hai việc khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Deployment | Đưa phiên bản phần mềm vào môi trường chạy hoặc cập nhật phiên bản đang chạy | Triển khai image mới của `orders-api` lên production |
| Release | Cho phép người dùng hoặc nhóm người dùng sử dụng một tính năng hay phiên bản | Bật tính năng thanh toán mới bằng feature flag cho 10% người dùng |

Trong một hệ thống đơn giản, deployment và release có thể diễn ra gần như đồng thời. Với hệ thống dùng feature flag hoặc triển khai tách biệt theo dịch vụ, mã mới có thể đã được deploy nhưng tính năng vẫn chưa được release cho người dùng. Phân biệt hai khái niệm giúp nhóm kiểm soát thời điểm thay đổi kỹ thuật và thời điểm thay đổi trải nghiệm người dùng.

## 7. Dấu hiệu của một quy trình deployment đáng tin cậy

Một quy trình có thể được xem là đáng tin cậy khi nhóm có thể trả lời rõ ràng các câu hỏi sau:

- Artifact nào đang được triển khai, và có thể xác định lại chính xác artifact đó không?
- Cấu hình và secrets được cung cấp từ đâu, có đúng với môi trường đích không?
- Các bước triển khai có thể lặp lại và có lưu lại kết quả thực thi không?
- Ứng dụng đã sẵn sàng trước khi nhận lưu lượng chưa?
- Nhóm dựa vào health check, log, metric hoặc trace nào để xác minh kết quả?
- Khi có lỗi, nhóm biết cách dừng rollout và phục hồi phiên bản hoặc trạng thái tương thích không?

Các câu hỏi này tạo nền tảng cho những chủ đề tiếp theo như mô hình triển khai, artifact, cấu hình và secrets, môi trường đích, kiểm tra sức khỏe, chiến lược rollout, tự động hóa CI/CD và rollback. Khi hiểu deployment giải quyết vấn đề gì, người học có thể đánh giá một quy trình triển khai dựa trên khả năng tái lập, kiểm soát rủi ro và xác minh vận hành thay vì chỉ dựa vào việc lệnh triển khai đã chạy xong.
