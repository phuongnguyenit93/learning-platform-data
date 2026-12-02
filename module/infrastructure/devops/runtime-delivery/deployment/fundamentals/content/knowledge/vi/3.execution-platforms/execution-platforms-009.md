# Tiêu chí lựa chọn cách triển khai theo nhu cầu vận hành

Không có một nền tảng triển khai phù hợp với mọi ứng dụng. Một dịch vụ nội bộ chạy theo giờ hành chính, một API giao dịch cần hoạt động liên tục và một hệ thống xử lý dữ liệu theo lô có yêu cầu rất khác nhau về tính sẵn sàng, tài nguyên, bảo mật và cách vận hành. Vì vậy, lựa chọn cách triển khai cần bắt đầu từ nhu cầu thực tế của workload và đội ngũ chịu trách nhiệm vận hành, sau đó mới đối chiếu với khả năng của máy chủ vật lý, máy ảo, container, nền tảng quản lý hoặc dịch vụ serverless.

Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, quyết định này ảnh hưởng đến toàn bộ vòng đời triển khai: cách đóng gói artifact, cấp cấu hình, kiểm tra sức khỏe, điều phối lưu lượng, mở rộng tài nguyên, quan sát hệ thống và phục hồi khi có lỗi. Một lựa chọn tốt đáp ứng yêu cầu vận hành với độ phức tạp và chi phí mà tổ chức có thể duy trì lâu dài.

## 1. Bắt đầu từ workload và yêu cầu vận hành

Trước khi chọn công nghệ, cần mô tả ứng dụng sẽ chạy như thế nào và điều gì quan trọng nhất đối với người sử dụng.

**Kiểu workload:** ứng dụng là API phục vụ liên tục, website, worker xử lý hàng đợi, tác vụ batch, hệ thống streaming, ứng dụng desktop hay dịch vụ có trạng thái? Workload chạy liên tục hay chỉ xuất hiện theo đợt? Nó có cần xử lý tác vụ dài, kết nối lâu hoặc truy cập phần cứng đặc biệt không?

**Mức độ quan trọng:** nếu ứng dụng ngừng hoạt động trong vài phút, tác động là gì? Một công cụ nội bộ có thể chấp nhận cửa sổ bảo trì; hệ thống thanh toán hoặc xác thực có thể cần khả năng phục vụ liên tục và cơ chế chuyển vùng khi hỏng.

**Mô hình tải:** lưu lượng ổn định, tăng theo giờ cao điểm, có đột biến khó dự báo hay phụ thuộc vào lịch xử lý? Cần biết cả mức tải trung bình, đỉnh, thời gian duy trì đỉnh và tốc độ tăng tải. Số request mỗi giây chưa đủ để mô tả workload nếu mỗi request có mức sử dụng CPU, bộ nhớ hoặc I/O khác nhau.

**Dữ liệu và trạng thái:** ứng dụng có lưu session trong bộ nhớ cục bộ, ghi file trên đĩa, sử dụng database, queue hoặc volume lâu dài không? Có thể chạy nhiều instance song song hay phải giữ thứ tự xử lý? Cách lưu trạng thái ảnh hưởng trực tiếp đến khả năng mở rộng và thay thế instance.

**Ràng buộc kỹ thuật:** ứng dụng có yêu cầu hệ điều hành, kiến trúc CPU, thư viện native, thiết bị GPU, kết nối mạng riêng hoặc vị trí dữ liệu cụ thể không? Những ràng buộc này có thể loại bỏ một số lựa chọn ngay từ đầu.

## 2. Các tiêu chí cần đánh giá

### Tính sẵn sàng và khả năng chịu lỗi

Xác định mục tiêu sẵn sàng của dịch vụ, thời gian gián đoạn có thể chấp nhận và cách hệ thống phục hồi khi một thành phần hỏng. Cần xem nền tảng có hỗ trợ nhiều instance, kiểm tra sức khỏe, tự khởi động lại, phân tán workload qua nhiều node hoặc vùng, và chuyển lưu lượng khi có lỗi hay không.

Không nên chỉ hỏi nền tảng có tính năng high availability hay không. Cần xác định failure domain mà nó bảo vệ. Nhiều instance cùng chạy trên một máy chủ hoặc một vùng lỗi vẫn có thể ngừng hoạt động đồng thời. Nếu yêu cầu phục hồi bao gồm cả mất vùng, kiến trúc cần có tài nguyên và dữ liệu ở vùng khác cùng quy trình chuyển đổi đã được kiểm thử.

### Khả năng mở rộng và hiệu quả sử dụng tài nguyên

Đánh giá khả năng tăng hoặc giảm số instance, CPU, bộ nhớ và thông lượng lưu trữ theo tải. Một số workload có thể mở rộng ngang bằng cách thêm bản sao; workload khác cần tăng tài nguyên cho một tiến trình đơn lẻ hoặc phụ thuộc vào database có giới hạn kết nối.

Nền tảng cũng cần đáp ứng tốc độ mở rộng mong muốn. Tạo một máy ảo mới có thể mất nhiều thời gian hơn khởi động một container đã có image trên node. Serverless có thể tự mở rộng theo request nhưng vẫn có giới hạn concurrency, thời gian chạy hoặc cold start. Các giới hạn này phải được đối chiếu với đặc tính workload.

### Mức độ kiểm soát và linh hoạt

Một số hệ thống cần quyền kiểm soát sâu đối với hệ điều hành, kernel, mạng, runtime hoặc lịch cập nhật. Những hệ thống khác ưu tiên giao phần lớn việc quản lý nền tảng cho nhà cung cấp để tập trung vào logic ứng dụng.

Kiểm soát cao giúp tùy biến nhưng cũng làm tăng trách nhiệm vá lỗi, nâng cấp, giám sát và xử lý sự cố. Mức trừu tượng cao giảm công việc hạ tầng nhưng có thể giới hạn lựa chọn runtime, cấu hình mạng, thời gian thực thi hoặc khả năng di chuyển sang nền tảng khác.

### Bảo mật và tuân thủ

Xác định cách cô lập workload, quản lý danh tính và quyền, lưu trữ secrets, mã hóa dữ liệu, ghi audit log và kiểm soát truy cập quản trị. Với dữ liệu nhạy cảm, cần xem xét vị trí lưu trữ, luồng truyền dữ liệu, yêu cầu lưu giữ và khả năng chứng minh tuân thủ.

Không nên coi việc chạy trong private network hoặc container là bằng chứng đầy đủ về bảo mật. Cần đánh giá toàn bộ chuỗi cung ứng artifact, quyền của pipeline, cấu hình runtime, phân đoạn mạng và trách nhiệm giữa đội ứng dụng với nhà cung cấp nền tảng.

### Khả năng quan sát và hỗ trợ vận hành

Nền tảng cần cung cấp đủ tín hiệu để biết ứng dụng đang hoạt động ra sao: log, metric, trace, event, health check và trạng thái rollout. Cần xác định cách kết nối các tín hiệu này với công cụ cảnh báo và quy trình xử lý sự cố hiện có.

Một nền tảng có nhiều tính năng nhưng đội ngũ không thể đọc log, điều tra lỗi hoặc hiểu trạng thái triển khai sẽ làm tăng thời gian khôi phục. Cần xem xét khả năng truy cập dữ liệu chẩn đoán, thời gian lưu giữ, chi phí telemetry và quyền truy cập khi sự cố xảy ra.

### Khả năng triển khai, phục hồi và di chuyển

Kiểm tra cách nền tảng hỗ trợ rolling update, canary hoặc blue-green, readiness gate, dừng rollout, rollback và roll-forward. Với ứng dụng có dữ liệu, cần đánh giá tương thích giữa phiên bản ứng dụng và schema, khả năng backup/restore và cách xử lý migration bị gián đoạn.

Khả năng đóng gói artifact chuẩn, lưu cấu hình dưới dạng mã và tự động hóa quy trình giúp triển khai lặp lại. Nếu có nguy cơ phụ thuộc nhà cung cấp, cần xem xét định dạng artifact, API, dịch vụ độc quyền và chi phí chuyển dữ liệu khi di chuyển.

### Chi phí tổng thể và năng lực đội ngũ

Chi phí không chỉ là giá CPU hoặc số giờ máy chủ. Cần tính cả lưu trữ, truyền dữ liệu, license, dịch vụ quản lý, log/metric, môi trường dự phòng, hỗ trợ, thời gian trực vận hành và công sức nâng cấp nền tảng.

Một nền tảng mạnh nhưng đòi hỏi đội ngũ chưa có kinh nghiệm vận hành có thể làm tăng rủi ro và thời gian xử lý sự cố. Ngược lại, dịch vụ quản lý có chi phí đơn vị cao hơn nhưng giảm công việc quản trị có thể phù hợp hơn nếu tổng chi phí sở hữu (TCO) thấp hơn và đáp ứng yêu cầu kỹ thuật.

## 3. Những cách triển khai phổ biến và đánh đổi

Các lựa chọn dưới đây không phải các nhóm loại trừ nhau. Một hệ thống có thể kết hợp máy ảo cho database, container cho API và dịch vụ serverless cho tác vụ theo sự kiện.

| Cách triển khai | Phù hợp khi | Điểm mạnh | Đánh đổi cần tính đến |
|---|---|---|---|
| Máy chủ vật lý (bare metal) | Cần hiệu năng phần cứng, thiết bị chuyên dụng hoặc kiểm soát hạ tầng sâu | Kiểm soát tài nguyên và cấu hình phần cứng trực tiếp | Cấp phát và thay thế chậm hơn; đội ngũ chịu trách nhiệm nhiều lớp hạ tầng |
| Máy ảo (VM) | Cần cô lập hệ điều hành, chạy ứng dụng legacy hoặc nhiều runtime khác nhau | Ranh giới VM rõ, hệ sinh thái quản trị phong phú, dễ đóng gói máy theo mẫu | Tốn tài nguyên cho hệ điều hành khách; quản lý image, patch và capacity |
| Container trên máy chủ hoặc cụm điều phối | Cần đóng gói nhất quán, triển khai thường xuyên và mở rộng nhiều bản sao | Artifact nhất quán, khởi động nhanh, hỗ trợ rollout và scheduling | Cần quản lý image, network, storage, security context và nền tảng điều phối |
| PaaS hoặc nền tảng ứng dụng quản lý | Muốn tập trung vào ứng dụng và dùng quy trình deploy được chuẩn hóa | Giảm quản trị hệ điều hành và runtime; tích hợp build/deploy thường thuận tiện | Ít quyền kiểm soát hơn; giới hạn cấu hình và phụ thuộc cách triển khai của nhà cung cấp |
| Serverless hoặc function as a service | Tác vụ ngắn, theo sự kiện, tải biến động hoặc không cần máy chủ chạy liên tục | Tự động cấp phát theo nhu cầu và giảm công việc quản lý máy chủ | Có thể gặp cold start, giới hạn thời gian/concurrency, mô hình quan sát và chi phí cần đánh giá kỹ |

Việc chọn một cách triển khai không tự động quyết định chiến lược rollout. Container có thể được cập nhật theo rolling, canary hoặc blue-green; ứng dụng trên VM cũng có thể triển khai song song rồi chuyển traffic. Cần phân biệt nền tảng chạy ứng dụng với chiến lược thay đổi phiên bản.

## 4. Quy trình ra quyết định có căn cứ

Một quy trình lựa chọn đơn giản có thể thực hiện theo các bước sau:

```mermaid
flowchart TD
    A[Mo ta workload va muc tieu van hanh] --> B[Xac dinh rang buoc bat buoc]
    B --> C[Lap danh sach nen tang kha thi]
    C --> D[So sanh ky thuat, van hanh va chi phi]
    D --> E[Thu nghiem voi workload dai dien]
    E --> F{Dat nguong chap nhan?}
    F -- Khong --> C
    F -- Co --> G[Chon phuong an va ke hoach rollout]
    G --> H[Do luong sau khi dua vao van hanh]
```

**Bước 1 – Mô tả workload và mục tiêu:** ghi nhận kiểu xử lý, tải trung bình và tải đỉnh, yêu cầu latency, thời gian hoạt động, dữ liệu, phụ thuộc và thời gian phục hồi.

**Bước 2 – Xác định ràng buộc bắt buộc:** ví dụ phải chạy trong một khu vực dữ liệu nhất định, cần GPU, hỗ trợ hệ điều hành cụ thể hoặc đạt mục tiêu RTO/RPO. Những điều kiện không thể thương lượng giúp loại bỏ lựa chọn không phù hợp.

**Bước 3 – Lập danh sách ứng viên:** chọn một số nền tảng có thể đáp ứng ràng buộc, bao gồm cả phương án hiện tại nếu đang cân nhắc thay đổi.

**Bước 4 – So sánh theo tiêu chí:** đánh giá độ sẵn sàng, mở rộng, kiểm soát, bảo mật, khả năng quan sát, quy trình rollout, phục hồi, TCO và kỹ năng vận hành. Phân biệt điều kiện bắt buộc với ưu tiên để tránh một điểm số tổng hợp che khuất rủi ro nghiêm trọng.

**Bước 5 – Thử nghiệm workload đại diện:** triển khai một dịch vụ hoặc luồng xử lý có đặc tính gần với production. Đo thời gian khởi động, latency, thông lượng, mức sử dụng tài nguyên, hành vi khi tăng tải, khả năng quan sát và thời gian phục hồi khi cố ý gây lỗi trong môi trường thử nghiệm.

**Bước 6 – Chọn và lập kế hoạch vận hành:** xác định người sở hữu nền tảng, trách nhiệm vá lỗi, quy trình triển khai, quyền truy cập, cảnh báo, backup, rollback và kế hoạch nâng cấp.

**Bước 7 – Đánh giá lại bằng dữ liệu thực tế:** sau khi đưa vào sử dụng, so sánh chi phí và SLO thực tế với giả định ban đầu. Nhu cầu có thể thay đổi khi tải tăng hoặc kiến trúc phát triển.

## 5. Ví dụ lựa chọn nền tảng cho ba workload

### API thương mại điện tử

Một API nhận yêu cầu liên tục, có tải tăng mạnh trong các chiến dịch và cần rolling update để hạn chế gián đoạn. Container trên cụm điều phối có thể phù hợp vì hỗ trợ nhiều bản sao, health check, autoscaling và nhiều chiến lược rollout. Đổi lại, nhóm phải có năng lực quản lý cụm, network, storage, secrets và quan sát. Nếu đội ngũ nhỏ, PaaS quản lý có thể giảm đáng kể gánh nặng vận hành, miễn là đáp ứng được yêu cầu về mạng, dữ liệu và khả năng mở rộng.

### Ứng dụng nội bộ cũ

Một ứng dụng legacy phụ thuộc vào phiên bản hệ điều hành và thư viện cố định, có tải ổn định và ít thay đổi. VM có thể là bước chuyển tiếp hợp lý vì cung cấp môi trường hệ điều hành quen thuộc và ranh giới cô lập rõ. Sau khi đóng gói và chuẩn hóa cấu hình, nhóm có thể đánh giá việc chuyển sang container nếu lợi ích về tốc độ triển khai và tính nhất quán đủ lớn.

### Tác vụ xử lý ảnh theo sự kiện

Một tác vụ nhận ảnh từ object storage, chạy xử lý trong thời gian ngắn rồi kết thúc. Serverless có thể phù hợp khi số sự kiện biến động và không cần tiến trình chạy liên tục. Cần kiểm tra giới hạn thời gian, bộ nhớ, dung lượng tệp, concurrency, cold start và chi phí theo số lần gọi. Nếu tác vụ cần GPU lâu dài hoặc xử lý dữ liệu lớn theo batch, worker chạy trên container hoặc VM có thể hiệu quả hơn.

Các ví dụ cho thấy lựa chọn phụ thuộc vào workload, ràng buộc và năng lực vận hành. Không nên chọn công nghệ chỉ vì mức độ phổ biến hoặc vì một tính năng đơn lẻ.

## 6. Tránh các sai lầm thường gặp

**Chọn theo xu hướng:** chuyển tất cả workload sang Kubernetes hoặc serverless mà chưa xác định nhu cầu có thể tạo thêm lớp phức tạp, chi phí và kỹ năng phải duy trì.

**Chỉ so sánh giá tài nguyên:** giá compute thấp không đảm bảo TCO thấp nếu phải tự quản lý nhiều thành phần, trả phí truyền dữ liệu hoặc cần đội trực lớn hơn.

**Bỏ qua trạng thái và dữ liệu:** một nền tảng hỗ trợ scale nhanh vẫn có thể không phù hợp nếu ứng dụng giữ session cục bộ, ghi file không chia sẻ hoặc cần thứ tự xử lý nghiêm ngặt.

**Đồng nhất nền tảng với rollout:** chuyển từ VM sang container không tự làm deployment an toàn. Vẫn cần readiness check, giới hạn phạm vi, quan sát và phương án phục hồi.

**Không tính đến năng lực đội ngũ:** một nền tảng chỉ vận hành tốt khi có người hiểu cách cập nhật, giám sát, xử lý sự cố và kiểm soát quyền của nó.

**Không kiểm thử tình huống lỗi:** thử nghiệm chỉ đo hiệu năng khi mọi thứ bình thường sẽ bỏ sót thời gian phục hồi, hành vi khi node hỏng, registry không truy cập được hoặc một vùng mất kết nối.

## 7. Kết nối lựa chọn nền tảng với vòng đời deployment

Sau khi chọn nền tảng, nhóm cần chuyển các tiêu chí vận hành thành yêu cầu cụ thể cho quy trình triển khai:

- **Artifact:** định dạng đóng gói, registry, cách gắn phiên bản và kiểm tra nguồn gốc artifact.
- **Cấu hình và secrets:** nơi lưu, cách phân phối, quyền truy cập và cách thay đổi theo môi trường.
- **Môi trường đích:** cách cấp phát tài nguyên, phân vùng, mạng và kết nối với dịch vụ phụ thuộc.
- **Health và traffic:** tiêu chí startup/readiness/liveness, cách đăng ký endpoint và điều phối lưu lượng.
- **Rollout:** chiến lược cập nhật, giới hạn unavailable, canary cohort hoặc cơ chế chuyển traffic.
- **Quan sát:** log, metric, trace, event, cảnh báo và người chịu trách nhiệm phản ứng.
- **Phục hồi:** rollback/roll-forward, backup/restore, tương thích dữ liệu và kiểm thử diễn tập.

Lựa chọn cách triển khai là một quyết định kiến trúc gắn với trách nhiệm vận hành lâu dài. Khi quyết định dựa trên workload, mục tiêu dịch vụ, ràng buộc bảo mật, khả năng phục hồi, chi phí tổng thể và năng lực đội ngũ, nền tảng được chọn sẽ hỗ trợ tốt hơn cho việc phát hành thường xuyên, kiểm soát thay đổi và duy trì dịch vụ ổn định.
