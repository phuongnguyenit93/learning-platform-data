# Phân biệt xây dựng, chuyển giao, triển khai và phát hành

Trong một quy trình DevOps, bốn từ **xây dựng (build)**, **chuyển giao (delivery)**, **triển khai (deployment)** và **phát hành (release)** thường xuất hiện cạnh nhau. Chúng có liên hệ chặt chẽ nhưng mô tả những việc khác nhau. Nếu gộp chúng thành một thao tác, nhóm phát triển khó xác định lỗi đang nằm ở khâu tạo phần mềm, phân phối gói phần mềm, đưa phần mềm vào môi trường chạy hay mở tính năng cho người dùng.

Có thể hình dung vòng đời này bằng bốn câu hỏi:

1. **Xây dựng:** Mã nguồn đã trở thành một artifact có thể kiểm thử và phân phối chưa?
2. **Chuyển giao:** Artifact đã được lưu trữ, xác thực và chuẩn bị để đưa tới môi trường đích chưa?
3. **Triển khai:** Artifact đã được cài đặt hoặc khởi chạy trong môi trường đích chưa?
4. **Phát hành:** Người dùng hoặc hệ thống tiêu thụ đã được phép sử dụng chức năng mới chưa?

Bốn câu hỏi này giúp nhóm theo dõi trạng thái của một phiên bản phần mềm xuyên suốt vòng đời triển khai, từ thay đổi mã nguồn đến thời điểm thay đổi có tác động tới người dùng.

## 1. Bốn hoạt động và kết quả của chúng

| Hoạt động | Mục tiêu | Kết quả có thể kiểm tra |
|---|---|---|
| Xây dựng (build) | Chuyển mã nguồn và các phụ thuộc thành gói phần mềm | Artifact có phiên bản hoặc mã định danh, chẳng hạn file JAR hay container image |
| Chuyển giao (delivery) | Đưa artifact vào nơi lưu trữ/phân phối và chuẩn bị thông tin cần thiết để triển khai | Artifact có thể được truy xuất, xác minh nguồn gốc và chọn để triển khai |
| Triển khai (deployment) | Đưa artifact vào môi trường đích và làm cho tiến trình/dịch vụ chạy tại đó | Phiên bản mới đang chạy; trạng thái rollout và kiểm tra sức khỏe được ghi nhận |
| Phát hành (release) | Cho phép người dùng hoặc một nhóm người dùng tiếp cận chức năng mới | Phạm vi người dùng, lưu lượng hoặc tính năng được bật theo chính sách phát hành |

Một artifact được build thành công chưa chắc đã được chuyển giao. Artifact đã nằm trong registry chưa chắc đã được triển khai. Một phiên bản đã chạy trong production cũng chưa chắc đã được phát hành cho tất cả người dùng.

Trong thực tế, một hệ thống nhỏ có thể thực hiện triển khai và phát hành gần như cùng lúc. Khi hệ thống cần kiểm soát rủi ro, hai bước này thường được tách riêng để nhóm có thể đưa mã mới vào môi trường production trước, sau đó quyết định thời điểm và phạm vi người dùng được tiếp cận.

## 2. Xây dựng (Build): tạo artifact từ mã nguồn

Xây dựng là quá trình biến mã nguồn cùng các phụ thuộc thành một đơn vị phần mềm có thể lưu trữ, kiểm thử, chuyển giao và triển khai. Đầu vào thường gồm mã nguồn tại một commit cụ thể, cấu hình công cụ build, phiên bản runtime và danh sách phụ thuộc.

Một công việc build thường gồm các bước:

- Lấy mã nguồn từ hệ thống quản lý phiên bản.
- Khôi phục các phụ thuộc theo phiên bản đã khai báo.
- Biên dịch mã, đóng gói tài nguyên và tạo artifact.
- Chạy các kiểm tra phù hợp như unit test, kiểm tra kiểu, lint hoặc quét bảo mật.
- Gắn thông tin nhận diện như phiên bản, commit SHA và thời điểm tạo.

Đầu ra có thể là file JAR/WAR, gói nhị phân, gói frontend hoặc container image. Ví dụ, một lần build dịch vụ có thể tạo image **registry.example.com/checkout-api:2.4.0** hoặc image được định danh bằng digest.

Artifact nên được xem là **bất biến sau khi tạo**. Nếu cần sửa mã nguồn, nhóm tạo một artifact mới thay vì thay nội dung của artifact cũ nhưng giữ nguyên nhãn phiên bản. Nhờ vậy, nhóm có thể xác định chính xác phiên bản nào đã được kiểm thử, chuyển giao và triển khai.

Một build có khả năng tái lập cần kiểm soát phiên bản compiler, thư viện, base image và công cụ đóng gói. Khi cùng một đầu vào tạo ra kết quả khác nhau ngoài dự kiến, việc điều tra và tái tạo bản phát hành sẽ khó hơn.

Cấu hình riêng của từng môi trường, chẳng hạn địa chỉ cơ sở dữ liệu production hoặc mật khẩu dịch vụ, thường không nên được nhúng trực tiếp vào artifact. Artifact cần mang phần mềm; môi trường đích cung cấp cấu hình và bí mật phù hợp khi triển khai.

**Build thành công có nghĩa là gói phần mềm đã được tạo ra và vượt qua các kiểm tra được cấu hình ở bước build.** Điều đó chưa chứng minh gói đã có mặt ở registry, hoạt động tốt trong môi trường production hoặc đã sẵn sàng cho người dùng.

## 3. Chuyển giao (Delivery): chuẩn bị artifact để triển khai

Chuyển giao là quá trình đưa artifact đã tạo tới hệ thống lưu trữ hoặc phân phối mà các bước sau có thể truy xuất. Trong CI/CD, delivery còn bao hàm việc chuẩn bị artifact và thông tin triển khai để phiên bản đó có thể được đưa tới môi trường đích một cách có kiểm soát.

Các hoạt động thường gặp gồm:

- Đẩy artifact lên registry hoặc kho lưu trữ phù hợp.
- Gắn nhãn phiên bản và lưu digest để nhận diện chính xác nội dung.
- Lưu manifest, metadata, ghi nhận commit nguồn và kết quả kiểm tra.
- Ký artifact hoặc kiểm tra chữ ký, nguồn gốc build và chính sách bảo mật khi quy trình yêu cầu.
- Chuẩn bị tham chiếu tới cấu hình, secret và tài nguyên cần có ở môi trường đích.
- Cấp quyền truy xuất artifact cho hệ thống triển khai.

Ví dụ, sau khi build image **checkout-api**, pipeline đẩy image lên container registry và lưu digest của image. Manifest triển khai tham chiếu tới digest đó. Nhóm vận hành có thể dùng cùng một artifact đã kiểm thử ở staging để triển khai production.

Điểm quan trọng là **chuyển giao không nên âm thầm tạo ra một bản build khác**. Nếu staging dùng image được build từ commit A nhưng production lại build lại từ nhánh hiện tại, hai môi trường có thể chạy các nội dung khác nhau dù cùng mang nhãn phiên bản. Quy trình promotion nên chuyển cùng một artifact qua các môi trường và chỉ thay đổi cấu hình dành riêng cho môi trường.

Chuyển giao cũng không đồng nghĩa với việc người dùng đã nhận được chức năng mới. Artifact có thể đã được lưu trữ và sẵn sàng triển khai trong khi chưa có workload nào sử dụng nó.

### Continuous Delivery

**Continuous Delivery (chuyển giao liên tục)** là cách tổ chức pipeline để mỗi thay đổi vượt qua các cổng kiểm tra cần thiết đều tạo ra phiên bản có thể phát hành. Pipeline có thể tự động build, kiểm thử, đóng gói và đưa artifact tới môi trường kiểm thử hoặc môi trường tiền production. Việc đưa phiên bản tới production có thể vẫn cần một quyết định hoặc phê duyệt của con người.

Mục tiêu là giữ cho phần mềm luôn ở trạng thái có thể phát hành với quy trình lặp lại và có bằng chứng kiểm tra rõ ràng.

## 4. Triển khai (Deployment): đưa artifact vào môi trường chạy

Triển khai là quá trình cài đặt, cập nhật hoặc khởi chạy artifact trong một môi trường cụ thể. Môi trường có thể là development, testing, staging hoặc production. Ở bước này, hệ thống triển khai kết hợp artifact với cấu hình môi trường và các tài nguyên runtime cần thiết.

Một lần triển khai có thể thực hiện các việc sau:

1. Chọn artifact đã được phê duyệt và xác minh đúng phiên bản.
2. Cấp phát hoặc cập nhật tài nguyên chạy như máy ảo, container, pod hay serverless function.
3. Nạp cấu hình, secret, quyền truy cập và kết nối tới dịch vụ phụ thuộc.
4. Thực hiện rollout theo chiến lược đã chọn.
5. Kiểm tra trạng thái tiến trình, readiness, health check và log.
6. Ghi nhận phiên bản đang chạy cùng kết quả triển khai.

Ví dụ, khi triển khai một container image lên Kubernetes, hệ thống có thể cập nhật image trong Deployment, tạo các Pod mới, chờ Pod đạt trạng thái sẵn sàng rồi lần lượt thay thế Pod cũ. Nếu Pod mới liên tục không sẵn sàng, rollout có thể bị dừng hoặc hệ thống vận hành có thể khôi phục phiên bản trước.

Triển khai thành công cần được xác nhận bằng trạng thái runtime và các kiểm tra phù hợp. Việc lệnh deploy kết thúc với mã thoát bằng 0 chưa đủ để kết luận dịch vụ hoạt động đúng. Một container có thể khởi động nhưng không kết nối được cơ sở dữ liệu; một tiến trình có thể sống nhưng không đáp ứng yêu cầu nghiệp vụ.

Các chiến lược như rolling deployment, blue-green deployment và canary deployment quyết định cách phiên bản mới thay thế hoặc chạy song song với phiên bản cũ. Chúng tác động tới tốc độ rollout, khả năng quan sát và cách khôi phục khi có lỗi.

## 5. Phát hành (Release): mở chức năng cho người dùng

Phát hành là quyết định đưa một phiên bản hoặc chức năng vào sử dụng. Quyết định này xác định **ai được sử dụng, sử dụng vào thời điểm nào và nhận bao nhiêu lưu lượng**. Phát hành có thể diễn ra cùng lúc với triển khai, nhưng cũng có thể được tách thành một bước độc lập.

Một số cách kiểm soát phát hành thường gặp:

- **Feature flag:** triển khai mã mới nhưng giữ chức năng ở trạng thái tắt; bật chức năng khi đã sẵn sàng.
- **Phát hành theo nhóm:** chỉ mở chức năng cho nhân viên nội bộ, một nhóm khách hàng hoặc một tenant trước.
- **Phân luồng lưu lượng:** chuyển một tỷ lệ yêu cầu sang phiên bản mới rồi tăng dần khi số liệu vận hành ổn định.
- **Phát hành theo lịch:** triển khai trước, sau đó mở chức năng vào thời điểm đã định.
- **Phát hành theo quyền:** chỉ người dùng có vai trò hoặc gói dịch vụ phù hợp mới nhìn thấy chức năng.

Ví dụ, image **checkout-api:2.4.0** đã được triển khai lên production và vượt qua health check. Tuy nhiên, feature flag **new_checkout** vẫn tắt nên khách hàng tiếp tục dùng luồng thanh toán cũ. Khi nhóm vận hành xác nhận số liệu và điều kiện hỗ trợ đã sẵn sàng, nhóm bật flag cho nhân viên nội bộ, sau đó cho 5% người dùng và cuối cùng mở rộng tới toàn bộ người dùng.

Tình huống này cho thấy một phiên bản có thể **đã triển khai nhưng chưa phát hành**. Ngược lại, nếu chức năng đã có sẵn trong phần mềm đang chạy, nhóm có thể phát hành chức năng đó bằng cách bật feature flag mà không cần tạo một lần triển khai mới.

Phát hành cần có tiêu chí theo dõi rõ ràng, chẳng hạn tỷ lệ lỗi, độ trễ, tỷ lệ giao dịch thành công và phản hồi của người dùng. Nếu các chỉ số vượt ngưỡng, nhóm có thể tắt feature flag hoặc điều chỉnh phân luồng để ngừng mở rộng phạm vi sử dụng.

## 6. Ví dụ xuyên suốt: phát hành phiên bản mới của dịch vụ thanh toán

Giả sử nhóm phát triển thay đổi luồng thanh toán trong dịch vụ **checkout-api**. Pipeline có thể đi qua các trạng thái sau:

| Giai đoạn | Việc thực hiện | Bằng chứng/trạng thái |
|---|---|---|
| Xây dựng | Build commit **abc123**, chạy test và tạo image **checkout-api:2.4.0** | Build xanh; image có digest |
| Chuyển giao | Đẩy image lên registry, lưu metadata và manifest | Registry truy xuất được đúng digest |
| Triển khai staging | Cập nhật staging bằng image đã tạo | Pod sẵn sàng; kiểm thử tích hợp đạt |
| Triển khai production | Rollout image lên production, giữ feature flag tắt | Phiên bản mới chạy; health check đạt |
| Phát hành thử | Bật chức năng cho nhóm nội bộ rồi 5% người dùng | Theo dõi lỗi, độ trễ và giao dịch |
| Mở rộng phát hành | Tăng dần phạm vi tới toàn bộ người dùng | Chỉ mở rộng khi các chỉ số đạt ngưỡng |

Sơ đồ dưới đây thể hiện luồng chính và điểm có thể dừng để xử lý sự cố:

~~~mermaid
flowchart TD
    A["Commit mã nguồn"] --> B["Build và kiểm thử"]
    B -->|Đạt| C["Artifact bất biến"]
    B -->|Không đạt| X["Sửa mã nguồn"]
    C --> D["Chuyển giao lên registry"]
    D --> E["Triển khai staging"]
    E --> F{"Kiểm tra staging đạt?"}
    F -->|Không| Y["Điều tra và sửa lỗi"]
    F -->|Đạt| G["Triển khai production"]
    G --> H{"Health check đạt?"}
    H -->|Không| Z["Dừng rollout hoặc khôi phục"]
    H -->|Đạt| I["Phát hành cho nhóm nhỏ"]
    I --> J{"Chỉ số vận hành đạt?"}
    J -->|Không| K["Tắt flag hoặc chuyển lưu lượng về bản ổn định"]
    J -->|Đạt| L["Mở rộng phát hành"]
~~~

Ở ví dụ này, pipeline không chỉ trả lời câu hỏi “deploy thành công chưa?”. Nó còn cho biết artifact nào đã được tạo, artifact đó được chuyển giao ở đâu, môi trường nào đang chạy phiên bản nào và chức năng mới đã mở cho nhóm người dùng nào.

## 7. Xác định lỗi và chọn cách khôi phục

Phân biệt bốn hoạt động giúp khoanh vùng sự cố và chọn hành động phù hợp:

| Dấu hiệu | Khả năng nằm ở bước | Hướng xử lý thường dùng |
|---|---|---|
| Không biên dịch được, test thất bại, không tạo được gói | Xây dựng | Sửa mã nguồn, phụ thuộc hoặc cấu hình build rồi tạo artifact mới |
| Artifact không có trong registry, sai digest, thiếu metadata hoặc không truy xuất được | Chuyển giao | Kiểm tra quyền, registry, bước upload và tính toàn vẹn của artifact |
| Pod không sẵn sàng, tiến trình không khởi động hoặc health check thất bại | Triển khai | Dừng rollout, điều tra cấu hình/runtime và cân nhắc khôi phục phiên bản đang ổn định |
| Lỗi nghiệp vụ tăng sau khi mở chức năng hoặc một nhóm người dùng gặp vấn đề | Phát hành | Tắt feature flag, thu hẹp nhóm người dùng hoặc chuyển lưu lượng về phiên bản ổn định |

Cần phân biệt **khôi phục triển khai** với **hoàn tác thay đổi dữ liệu**. Đưa ứng dụng về image cũ không tự động khôi phục schema cơ sở dữ liệu hoặc dữ liệu đã được ghi bởi phiên bản mới. Vì vậy, thay đổi dữ liệu cần được thiết kế tương thích với các phiên bản có thể cùng tồn tại trong quá trình rollout và khôi phục. Các bước migration có ảnh hưởng lớn cần được đánh giá riêng trước khi phát hành.

## 8. Phân biệt Continuous Delivery và Continuous Deployment

Hai thuật ngữ này gần nhau nhưng thể hiện mức độ tự động hóa khác nhau:

- **Continuous Delivery:** pipeline tự động kiểm tra và chuẩn bị thay đổi để có thể phát hành. Một bước phê duyệt hoặc thao tác thủ công có thể vẫn cần thiết trước khi triển khai production hoặc mở chức năng cho người dùng.
- **Continuous Deployment:** mọi thay đổi vượt qua các cổng kiểm tra được tự động triển khai lên production mà không cần phê duyệt thủ công cho từng lần triển khai.

Continuous Deployment thường đòi hỏi kiểm thử tự động, quan sát hệ thống, cơ chế giới hạn tác động và khôi phục đáng tin cậy. Dù dùng mô hình nào, nhóm vẫn cần quyết định cách và thời điểm phát hành chức năng nếu deployment và release được tách riêng.

Không nên suy ra rằng một tổ chức đang dùng Continuous Deployment chỉ vì pipeline tự động build hoặc tự động cập nhật staging. Cần xác định rõ pipeline tự động dừng ở đâu, ai hoặc điều kiện nào cho phép bước tiếp theo diễn ra.

## 9. Câu hỏi cần trả lời khi theo dõi một lần phát hành

Khi xem trạng thái của một thay đổi, nhóm phát triển và vận hành nên có thể trả lời các câu hỏi sau:

- Artifact được tạo từ commit nào, có phiên bản và digest nào?
- Artifact đã được chuyển giao tới registry hoặc kho lưu trữ nào?
- Các môi trường đang chạy artifact nào; có môi trường nào đang chạy phiên bản khác không?
- Cấu hình và secret được nạp từ đâu, có đúng với môi trường đích không?
- Rollout đã hoàn tất chưa; readiness và health check có đạt không?
- Chức năng mới đã được phát hành cho nhóm người dùng nào, theo tỷ lệ lưu lượng nào?
- Chỉ số nào cho phép tiếp tục mở rộng; ngưỡng nào khiến nhóm phải dừng hoặc khôi phục?
- Nếu cần quay lại phiên bản trước, thay đổi dữ liệu có còn tương thích không?

Khi các câu trả lời này được ghi nhận trong pipeline và hệ thống quan sát, trạng thái phát hành trở nên rõ ràng, có thể truy vết và dễ xử lý hơn. Đây là nền tảng để lựa chọn chiến lược rollout, kiểm soát thay đổi cấu hình và dữ liệu, tự động hóa CI/CD, cũng như hoàn tác an toàn khi triển khai gặp lỗi.

