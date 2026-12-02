# Tổng quan

## Ranh giới với quản lý hạ tầng, CI/CD và quản lý bản phát hành

Triển khai ứng dụng là quá trình đưa một phiên bản phần mềm cùng cấu hình phù hợp vào môi trường đích, chuyển ứng dụng sang trạng thái có thể phục vụ người dùng, rồi kiểm tra kết quả sau khi phát hành. Quá trình này bao gồm việc chọn artifact, gắn cấu hình và tài nguyên môi trường, thực hiện rollout, kiểm tra sức khỏe hệ thống, điều phối lưu lượng và xác minh các chỉ số sau triển khai. Khi có sự cố, nhóm vận hành cần có phương án rollback hoặc roll-forward an toàn.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, triển khai được xem như một phần của vòng đời vận hành phần mềm. Để hiểu đúng phạm vi, cần phân biệt hoạt động triển khai với ba lĩnh vực thường phối hợp chặt chẽ: quản lý hạ tầng, CI/CD và quản lý bản phát hành. Các lĩnh vực này có thể dùng chung công cụ hoặc do cùng một nhóm phụ trách, nhưng chúng trả lời những câu hỏi khác nhau.

### 1. Triển khai ứng dụng chịu trách nhiệm điều gì?

Triển khai tập trung vào việc đưa một artifact cụ thể vào một môi trường cụ thể và xác nhận phiên bản đó hoạt động đúng. Artifact có thể là gói ứng dụng, binary, container image hoặc một đơn vị phát hành bất biến khác. Một lần triển khai thường phải xử lý các việc sau:

- **Chọn đúng artifact:** xác định phiên bản đã được xây dựng và kiểm thử, ưu tiên tham chiếu bằng phiên bản hoặc digest bất biến để tránh nhầm lẫn giữa các bản build.
- **Gắn cấu hình môi trường:** cung cấp endpoint, biến cấu hình, tham chiếu đến secret và các thiết lập phù hợp với môi trường đích. Giá trị bí mật cần được lấy từ cơ chế quản lý secret được phê duyệt, không nhúng trực tiếp vào artifact hoặc log.
- **Áp dụng phiên bản:** cập nhật workload, dịch vụ hoặc máy chủ theo chiến lược phù hợp, chẳng hạn rolling, blue-green hoặc canary.
- **Điều phối lưu lượng:** chỉ đưa phiên bản mới vào phục vụ khi các điều kiện ban đầu đạt yêu cầu; có thể tăng lưu lượng theo từng bước để giới hạn phạm vi ảnh hưởng.
- **Xác minh sau triển khai:** kiểm tra trạng thái tiến trình, health check, lỗi, độ trễ và các chỉ số nghiệp vụ liên quan. Việc lệnh triển khai kết thúc thành công chưa đủ chứng minh ứng dụng hoạt động tốt.
- **Khôi phục khi cần:** dừng rollout, chuyển lưu lượng về phiên bản ổn định, rollback hoặc triển khai bản sửa lỗi. Nếu thay đổi có tác động đến dữ liệu, kế hoạch khôi phục phải tính đến khả năng tương thích của schema và dữ liệu.

Triển khai sử dụng hạ tầng đã được cấp phát, artifact do quy trình build tạo ra và quyết định phát hành đã được thống nhất. Nó có thể yêu cầu thay đổi tài nguyên hoặc kích hoạt pipeline, nhưng các yêu cầu đó không làm mất đi ranh giới trách nhiệm giữa các hoạt động.

### 2. Phân biệt bốn lĩnh vực

| Lĩnh vực | Câu hỏi chính | Công việc điển hình | Kết quả cần bàn giao |
|---|---|---|---|
| Quản lý hạ tầng | Môi trường có những tài nguyên nào và chúng được vận hành ra sao? | Cấp phát compute, cluster, mạng, DNS, load balancer, lưu trữ, quyền truy cập, dung lượng và nền tảng chạy ứng dụng | Môi trường đích sẵn sàng, có năng lực và chính sách vận hành phù hợp |
| CI/CD | Mã nguồn được biến thành artifact đã kiểm tra và chuyển qua các môi trường như thế nào? | Build, chạy test, kiểm tra chất lượng, đóng gói, lưu artifact, quản lý pipeline và tự động hóa bước promotion | Artifact có thể truy xuất, kết quả kiểm thử và quy trình chuyển giao lặp lại được |
| Quản lý bản phát hành | Thay đổi nào được đưa đến người dùng, vào thời điểm nào và với mức rủi ro nào? | Xác định phạm vi release, lịch phát hành, phụ thuộc, phê duyệt, kế hoạch truyền thông, release notes và phối hợp các bên | Kế hoạch phát hành rõ ràng, người liên quan biết thay đổi và điều kiện phát hành |
| Triển khai ứng dụng | Phiên bản nào được áp dụng vào môi trường nào, rollout và xác minh ra sao? | Chọn artifact, áp dụng cấu hình, rollout, điều phối traffic, theo dõi health và thực hiện rollback/roll-forward | Phiên bản chạy trong môi trường đích và có bằng chứng xác minh sau triển khai |

**Quản lý hạ tầng** quản lý nền tảng mà ứng dụng cần để chạy. Ví dụ, nhóm hạ tầng tạo cluster, cấu hình mạng, cấp dung lượng lưu trữ và thiết lập quyền truy cập. Nhóm triển khai sử dụng các tài nguyên đó để chạy phiên bản ứng dụng. Nếu cluster thiếu dung lượng hoặc DNS chưa được cấu hình, triển khai có thể bị chặn và cần phối hợp với nhóm hạ tầng.

**CI/CD** quản lý luồng tự động từ thay đổi mã nguồn đến artifact và việc chuyển artifact qua các bước kiểm tra hoặc môi trường. Continuous Integration (CI) thường tập trung tích hợp mã, build và kiểm thử thường xuyên. Continuous Delivery/Deployment (CD) mở rộng luồng đó để chuẩn bị hoặc tự động đưa thay đổi đến môi trường đích. Vì CD có thể trực tiếp gọi công cụ triển khai, một pipeline có thể thực hiện cả tự động hóa CI/CD lẫn thao tác triển khai. Ranh giới nằm ở trách nhiệm: pipeline tạo và điều phối luồng tự động; hoạt động triển khai áp dụng phiên bản vào môi trường, quản lý rollout và xác minh kết quả.

**Quản lý bản phát hành** điều phối thay đổi ở góc độ sản phẩm và tổ chức. Một bản phát hành có thể gồm nhiều dịch vụ, thay đổi cấu hình, cập nhật tài liệu hoặc bật một tính năng. Người phụ trách release cần nắm phạm vi, phụ thuộc, thời điểm, mức độ rủi ro và thông tin gửi đến các bên liên quan. Họ không nhất thiết trực tiếp chạy lệnh cập nhật workload.

**Triển khai ứng dụng** là bước kỹ thuật làm cho một phiên bản có mặt trong môi trường chạy. Một phiên bản có thể được triển khai trước nhưng chưa hiển thị cho người dùng; ngược lại, một tính năng đã được triển khai từ trước có thể được phát hành cho người dùng bằng cách bật feature flag. Vì vậy, “đã triển khai” và “đã phát hành cho người dùng” không phải lúc nào cũng đồng nghĩa.

### 3. Ranh giới là trách nhiệm, không phải tên công cụ hay tên nhóm

Trong thực tế, một nền tảng có thể dùng cùng một công cụ để quản lý hạ tầng, chạy CI/CD và triển khai ứng dụng. Một nhóm DevOps hoặc Platform Engineering cũng có thể phụ trách nhiều phần của quy trình. Không nên xác định phạm vi chỉ dựa vào tên công cụ hoặc sơ đồ tổ chức. Hãy xác định ai chịu trách nhiệm cho đầu vào, quyết định và kết quả của từng hoạt động.

Ví dụ:

- Một pipeline tạo container image và đẩy image lên registry: đây là phần CI/CD.
- Một cấu hình khai báo cluster, subnet và dung lượng ổ đĩa: đây là phần quản lý hạ tầng.
- Một kế hoạch xác định dịch vụ nào được phát hành vào tối thứ Sáu, các nhóm nào cần phối hợp và người dùng cần được thông báo gì: đây là phần quản lý bản phát hành.
- Một quy trình cập nhật image của dịch vụ trên cluster, tăng traffic theo từng giai đoạn và dừng rollout khi tỷ lệ lỗi vượt ngưỡng: đây là phần triển khai.

Các công việc có thể nối tiếp hoặc gọi lẫn nhau. Ví dụ, pipeline CD gọi bộ điều khiển triển khai; bộ điều khiển triển khai lại đọc cấu hình từ hệ thống quản lý cấu hình và chạy trên hạ tầng do nhóm nền tảng cung cấp. Việc tích hợp kỹ thuật không đồng nghĩa trách nhiệm đã trở thành một.

### 4. Cách các lĩnh vực phối hợp trong một lần phát hành

Giả sử nhóm phát triển cần đưa dịch vụ `orders-api` phiên bản `2.4.0` lên môi trường production:

1. **Hạ tầng chuẩn bị môi trường:** cluster có đủ tài nguyên, network policy cho phép các kết nối cần thiết, load balancer và DNS trỏ đúng đích, quyền truy cập đã được cấp theo chính sách.
2. **CI/CD tạo artifact:** pipeline lấy mã nguồn đã được chấp nhận, chạy build và test, sau đó xuất bản container image `orders-api:2.4.0`. Pipeline lưu lại định danh bất biến của image cùng kết quả kiểm tra để lần triển khai có thể truy xuất đúng artifact.
3. **Quản lý bản phát hành điều phối thay đổi:** người phụ trách xác nhận phạm vi dịch vụ, phụ thuộc với các thành phần khác, cửa sổ triển khai, tiêu chí dừng, người trực và thông tin cần gửi cho các bên liên quan.
4. **Quy trình triển khai áp dụng phiên bản:** hệ thống cập nhật cấu hình tham chiếu image mới, khởi chạy rollout theo chiến lược đã chọn và chỉ tăng traffic khi các bước kiểm tra đạt yêu cầu.
5. **Nhóm vận hành xác minh kết quả:** theo dõi health check, tỷ lệ lỗi, độ trễ và các chỉ số nghiệp vụ như tỷ lệ tạo đơn thành công. Nếu tiêu chí không đạt, nhóm dừng rollout và thực hiện phương án khôi phục đã chuẩn bị.
6. **Đóng hoạt động phát hành:** kết quả, sự cố nếu có và trạng thái cuối cùng được ghi nhận để người phụ trách release cập nhật cho các bên liên quan.

Luồng phối hợp có thể hình dung như sau:

~~~mermaid
flowchart TD
    A["Quản lý hạ tầng<br/>Môi trường sẵn sàng"] --> D["Triển khai<br/>Áp dụng artifact và cấu hình"]
    B["CI/CD<br/>Artifact đã build và kiểm tra"] --> D
    C["Quản lý bản phát hành<br/>Phạm vi, lịch và tiêu chí"] --> D
    D --> E["Rollout và điều phối traffic"]
    E --> F["Health check và chỉ số vận hành"]
    F --> G{"Đạt tiêu chí?"}
    G -->|Có| H["Xác nhận kết quả và đóng phát hành"]
    G -->|Không| I["Dừng rollout, rollback hoặc roll-forward"]
    I --> F
~~~

Sơ đồ thể hiện ba nguồn đầu vào phối hợp tại bước triển khai. Trình tự thực tế có thể khác nhau: hạ tầng thường được chuẩn bị từ trước, CI/CD có thể tạo artifact trước ngày phát hành, còn kế hoạch release có thể được chốt song song. Điều quan trọng là trước khi rollout bắt đầu, nhóm triển khai phải có artifact xác định được, môi trường đủ điều kiện và tiêu chí xử lý kết quả đã thống nhất.

### 5. Các điểm giao nhau cần thống nhất

Một số quyết định cần nhiều lĩnh vực cùng tham gia:

- **Cấu hình và secret:** hạ tầng hoặc nhóm nền tảng cung cấp cơ chế lưu trữ, phân quyền và truy cập; CI/CD có thể truyền tham chiếu qua pipeline; quy trình triển khai gắn cấu hình phù hợp vào workload. Giá trị secret cần được bảo vệ xuyên suốt các bước.
- **Thay đổi schema dữ liệu:** nhóm phát triển và chủ sở hữu dữ liệu xác định tính tương thích; CI/CD có thể tự động chạy migration; nhóm triển khai xác định thứ tự rollout và kiểm tra; quản lý bản phát hành điều phối phụ thuộc và rủi ro. Với hệ thống cần chạy đồng thời phiên bản cũ và mới, nên thiết kế migration theo hướng tương thích ngược, thường dùng cách mở rộng trước rồi mới loại bỏ cấu trúc cũ.
- **Điều kiện dừng rollout:** nhóm kỹ thuật xác định tín hiệu đo được như tỷ lệ lỗi, độ trễ hoặc health check; người phụ trách release đưa các điều kiện này vào kế hoạch và phối hợp quyết định khi phát sinh sự cố.
- **Rollback:** nhóm triển khai thực hiện thao tác kỹ thuật; CI/CD có thể cung cấp pipeline hoặc artifact của phiên bản trước; nhóm hạ tầng hỗ trợ nếu vấn đề nằm ở tài nguyên hoặc nền tảng; quản lý bản phát hành điều phối thông tin và quyết định về phạm vi phát hành tiếp theo. Rollback ứng dụng không tự động đảo ngược mọi thay đổi dữ liệu.

Để tránh khoảng trống trách nhiệm, mỗi lần triển khai nên xác định rõ: artifact nào sẽ được dùng, môi trường và cấu hình nào là đích, ai phê duyệt hoặc điều phối, ai theo dõi sau rollout, tiêu chí nào khiến rollout phải dừng và ai có quyền kích hoạt phương án khôi phục.

### 6. Cách nhận diện một công việc thuộc lĩnh vực nào

Khi tiếp nhận một yêu cầu, có thể phân loại bằng câu hỏi mà yêu cầu đó cần giải quyết:

- Nếu yêu cầu tạo hoặc thay đổi máy chủ, cluster, mạng, lưu trữ, quyền truy cập hay dung lượng nền tảng, đó chủ yếu là quản lý hạ tầng.
- Nếu yêu cầu tự động build, test, đóng gói, lưu artifact hoặc chuyển artifact qua các bước kiểm tra, đó chủ yếu là CI/CD.
- Nếu yêu cầu xác định phạm vi, lịch, mức độ rủi ro, phê duyệt hoặc truyền thông về một thay đổi, đó chủ yếu là quản lý bản phát hành.
- Nếu yêu cầu áp dụng một phiên bản và cấu hình vào môi trường, điều khiển rollout, traffic, health check hoặc khôi phục, đó chủ yếu là triển khai ứng dụng.

Một yêu cầu có thể đi qua nhiều lĩnh vực. Chẳng hạn, “đưa phiên bản mới lên production trước chiến dịch bán hàng” cần kế hoạch release để thống nhất thời điểm, CI/CD để cung cấp artifact, hạ tầng để bảo đảm năng lực và quy trình triển khai để rollout có kiểm soát. Khi đó, hãy tách yêu cầu thành các đầu việc có đầu ra và người chịu trách nhiệm rõ ràng, đồng thời thống nhất điểm bàn giao giữa chúng.

### 7. Những nhầm lẫn thường gặp

**Cho rằng triển khai và phát hành là một việc.** Một image có thể đã chạy trong production nhưng tính năng vẫn bị tắt bằng feature flag. Cũng có trường hợp một release cần nhiều lần triển khai ở các vùng hoặc dịch vụ khác nhau. Cần xác định rõ trạng thái kỹ thuật của deployment và trạng thái cung cấp tính năng cho người dùng.

**Cho rằng có pipeline CD thì mọi vấn đề triển khai đã được giải quyết.** Pipeline có thể chạy đúng nhưng artifact sai, cấu hình môi trường không phù hợp, cluster thiếu tài nguyên hoặc chỉ số sau rollout xấu. Tự động hóa giúp thực hiện nhất quán; nó không thay thế việc chọn tiêu chí, quan sát hệ thống và xử lý ngoại lệ.

**Cho rằng triển khai thành công nghĩa là phát hành thành công.** Một lệnh cập nhật workload có thể trả về thành công trong khi tỷ lệ lỗi tăng hoặc luồng nghiệp vụ bị hỏng. Cần xác minh ở cả mức kỹ thuật lẫn mức nghiệp vụ trước khi xác nhận hoàn tất.

**Cho rằng rollback luôn đưa hệ thống về trạng thái cũ.** Việc quay lại phiên bản ứng dụng không nhất thiết đảo ngược migration, dữ liệu đã ghi hoặc tác động bên ngoài. Kế hoạch triển khai cần xác định trước phần nào có thể rollback, phần nào cần roll-forward và dữ liệu được bảo vệ ra sao.

### Kết luận

Quản lý hạ tầng chuẩn bị nền tảng chạy ứng dụng; CI/CD tạo và chuyển giao artifact qua quy trình tự động; quản lý bản phát hành điều phối phạm vi, thời điểm và thông tin của thay đổi; triển khai áp dụng phiên bản vào môi trường, điều phối rollout và xác minh kết quả. Hiểu rõ các ranh giới này giúp nhóm phối hợp đúng đầu vào, bàn giao đúng thời điểm và xử lý sự cố có trách nhiệm trong toàn bộ vòng đời triển khai ứng dụng.
