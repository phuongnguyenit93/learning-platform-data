# Trạng thái mong muốn, trạng thái thực tế và vòng điều chỉnh

Trong triển khai ứng dụng, khai báo phiên bản cần chạy mới chỉ mô tả điều hệ thống phải đạt được. Ở thời điểm đó, máy chủ hoặc cụm container có thể vẫn đang chạy phiên bản cũ, thiếu instance, chưa tải được image hoặc chưa sẵn sàng nhận lưu lượng. Vì vậy, một nền tảng triển khai cần liên tục quan sát trạng thái đang có, so sánh với trạng thái được yêu cầu và thực hiện các thay đổi cần thiết. Cơ chế này thường được gọi là **vòng điều chỉnh (reconciliation loop)**.

Với DEVOPS_DEPLOYMENT_FUNDAMENTALS, việc hiểu mối quan hệ giữa trạng thái mong muốn và trạng thái thực tế giúp giải thích cách một deployment được duy trì sau lệnh khởi tạo, cách hệ thống xử lý sai lệch và vì sao trạng thái “đã gửi yêu cầu triển khai” chưa đồng nghĩa với “ứng dụng đã sẵn sàng”.

## 1. Hai góc nhìn về trạng thái của hệ thống

**Trạng thái mong muốn (desired state)** mô tả kết quả mà người vận hành hoặc pipeline yêu cầu nền tảng duy trì. Nó thường được thể hiện trong cấu hình khai báo, bản ghi triển khai hoặc thông số của một tài nguyên. Ví dụ, một dịch vụ cần chạy ba bản sao, sử dụng image `orders-api:2.3.1`, mở cổng 8080 và chỉ nhận lưu lượng khi kiểm tra readiness thành công.

**Trạng thái thực tế (actual state)** là những gì nền tảng quan sát được tại thời điểm hiện tại. Có thể chỉ hai trong ba bản sao đang hoạt động, một instance vẫn chạy image cũ, tiến trình mới chưa vượt qua readiness check hoặc một node đang mất kết nối. Trạng thái thực tế được thu thập từ tài nguyên, tiến trình, bộ lập lịch, health check và các thành phần liên quan.

Hai trạng thái có liên quan nhưng không nhất thiết giống nhau ngay sau khi có yêu cầu thay đổi:

| Khía cạnh | Trạng thái mong muốn | Trạng thái thực tế |
|---|---|---|
| Số bản sao | 3 instance | Hiện chỉ có 2 instance sẵn sàng |
| Phiên bản | `orders-api:2.3.1` | Một instance vẫn chạy `2.3.0` |
| Sức khỏe | Các instance phải đạt readiness | Một instance đang khởi động và chưa nhận traffic |
| Lưu lượng | Chỉ gửi yêu cầu đến instance sẵn sàng | Bộ cân bằng tải hiện có 2 endpoint hợp lệ |
| Cấu hình | Dùng cấu hình production đã khai báo | Một instance đang giữ cấu hình cũ |

Trạng thái mong muốn thể hiện ý định có thẩm quyền; trạng thái thực tế cung cấp bằng chứng về những gì đang diễn ra. Nền tảng cần cả hai để quyết định hành động tiếp theo và để người vận hành biết tiến trình triển khai đang ở đâu.

## 2. Vòng điều chỉnh hoạt động như thế nào?

Vòng điều chỉnh là chu trình lặp lại giữa việc đọc mục tiêu, quan sát hệ thống, xác định sai lệch và tác động để giảm sai lệch đó. Sau mỗi hành động, nền tảng quan sát lại vì kết quả có thể cần thời gian mới xuất hiện hoặc có thể khác với dự kiến.

```mermaid
flowchart TD
    A[Doc trang thai mong muon] --> B[Quan sat trang thai thuc te]
    B --> C[So sanh va tinh sai lech]
    C --> D{Da hoi tu?}
    D -- Co --> E[Ghi nhan trang thai va tiep tuc giam sat]
    E --> A
    D -- Chua --> F[Thuc hien hanh dong dieu chinh]
    F --> G[Cho he thong cap nhat]
    G --> B
```

Một vòng cụ thể thường có các bước sau:

1. **Đọc mục tiêu:** controller hoặc thành phần điều phối lấy cấu hình mong muốn, chẳng hạn số bản sao, phiên bản image, cấu hình mạng và chính sách health check.
2. **Quan sát thực tế:** hệ thống kiểm tra tài nguyên hiện có, trạng thái tiến trình, phiên bản đang chạy, kết quả health check và endpoint được công bố.
3. **Tính sai lệch:** so sánh từng thuộc tính để xác định điều gì đang thiếu, thừa hoặc khác với yêu cầu. Ví dụ: cần ba bản sao nhưng chỉ có hai bản sao sẵn sàng.
4. **Chọn hành động:** tạo bản sao còn thiếu, thay thế instance lỗi, cập nhật cấu hình hoặc chờ một phụ thuộc trở nên sẵn sàng. Hành động phải tuân theo giới hạn tài nguyên và chính sách triển khai.
5. **Quan sát lại:** sau khi hành động được gửi, hệ thống không mặc định rằng nó đã thành công. Nó tiếp tục kiểm tra kết quả ở các vòng tiếp theo.

Chu trình tiếp tục cho đến khi trạng thái thực tế đáp ứng các điều kiện mong muốn, hoặc nền tảng xác định có lỗi hay điều kiện chặn cần con người xử lý. Vòng điều chỉnh cũng tiếp tục sau khi deployment hoàn tất để phát hiện và xử lý những sai lệch phát sinh khi vận hành.

## 3. Hội tụ: khi hai trạng thái đạt mức phù hợp

**Hội tụ (convergence)** là quá trình trạng thái thực tế tiến gần đến và cuối cùng đáp ứng trạng thái mong muốn. Khi đã hội tụ, những thuộc tính được quản lý có giá trị tương ứng với cấu hình đã khai báo. Ví dụ, dịch vụ có đủ ba bản sao đúng phiên bản, các bản sao vượt qua readiness check và endpoint hợp lệ đã được công bố.

Hội tụ thường không xảy ra tức thời. Việc tải image, cấp phát máy, khởi động tiến trình, nạp cấu hình và kiểm tra phụ thuộc đều cần thời gian. Một yêu cầu triển khai có thể được chấp nhận trước, sau đó chuyển qua các trạng thái như `Progressing`, `Available` hoặc `Degraded` tùy nền tảng. Các nhãn cụ thể khác nhau, nhưng ý nghĩa chung là phải phân biệt yêu cầu đã được ghi nhận với kết quả đã đạt được.

Không phải mọi thuộc tính đều hội tụ cùng lúc. Ví dụ, instance mới có thể đã được tạo nhưng chưa sẵn sàng; số bản sao đang chạy có thể đúng nhưng bộ cân bằng tải chưa cập nhật endpoint. Vì vậy, tiêu chí hoàn tất cần xác định rõ thuộc tính nào phải đúng và điều kiện nào chứng minh ứng dụng đủ khả năng phục vụ.

Hội tụ cũng không có nghĩa hệ thống đứng yên mãi mãi. Node có thể hỏng, tiến trình có thể dừng hoặc cấu hình phụ thuộc có thể thay đổi. Vòng điều chỉnh phát hiện sai lệch mới và tiếp tục đưa hệ thống về trạng thái được yêu cầu.

## 4. Ví dụ: duy trì ba bản sao của một dịch vụ

Giả sử nhóm vận hành khai báo dịch vụ `orders-api` cần ba bản sao của image `orders-api:2.3.1`:

```yaml
service: orders-api
desiredReplicas: 3
image: orders-api:2.3.1
port: 8080
readinessProbe:
  path: /ready
```

Đây là ví dụ cấu hình minh họa cho các thuộc tính cần duy trì, không phải manifest hoàn chỉnh của một nền tảng cụ thể.

Ban đầu, trạng thái thực tế có thể là ba bản sao của phiên bản `2.3.0`. Khi cấu hình mong muốn đổi sang `2.3.1`, controller nhận thấy sai lệch về phiên bản và bắt đầu cập nhật theo chính sách rollout. Một bản sao mới được tạo và khởi động. Trong lúc ứng dụng chưa vượt qua readiness check, bản sao đó chưa được xem là sẵn sàng để nhận lưu lượng.

Sau khi bản sao mới vượt qua kiểm tra, controller hoặc bộ điều phối tiếp tục cập nhật các bản sao còn lại theo giới hạn rollout. Nếu một bản sao cũ dừng trước khi bản mới sẵn sàng, số bản sao khả dụng có thể tạm thời giảm. Nền tảng quan sát trạng thái đó và tiếp tục điều chỉnh trong giới hạn `maxUnavailable` hoặc chính sách tương đương đã cấu hình.

Khi rollout kết thúc, trạng thái thực tế có ba bản sao của `2.3.1`, tất cả đạt điều kiện readiness và các endpoint hợp lệ đã được công bố. Khi đó, các thuộc tính liên quan đã hội tụ với trạng thái mong muốn. Nếu một bản sao bị lỗi sau đó, vòng điều chỉnh có thể tạo bản thay thế để khôi phục số lượng yêu cầu.

## 5. Khai báo trạng thái và mô tả từng bước thực hiện

Có hai cách phổ biến để mô tả việc thay đổi hệ thống:

| Cách tiếp cận | Nội dung yêu cầu | Trách nhiệm của công cụ |
|---|---|---|
| Mệnh lệnh (imperative) | Mô tả hành động cần thực hiện, chẳng hạn chạy lệnh tạo thêm một instance hoặc cập nhật image | Thực hiện hành động được chỉ định; người vận hành hoặc script thường phải quyết định bước tiếp theo |
| Khai báo (declarative) | Mô tả kết quả cần đạt, chẳng hạn dịch vụ phải có ba bản sao của image phiên bản 2.3.1 | So sánh trạng thái thực tế với mục tiêu và xác định hành động để giảm sai lệch |

Với cách khai báo, người vận hành tập trung vào kết quả và để controller quyết định các thao tác cụ thể. Điều này phù hợp với hệ thống cần duy trì trạng thái trong thời gian dài, vì controller có thể xử lý việc instance hỏng hoặc cấu hình bị lệch sau lần triển khai ban đầu.

Hai cách tiếp cận có thể cùng xuất hiện trong một quy trình. Pipeline có thể dùng một lệnh để cập nhật cấu hình mong muốn; sau đó controller liên tục điều chỉnh tài nguyên thực tế theo cấu hình đó. Lệnh cập nhật là thao tác khởi đầu, còn vòng điều chỉnh duy trì kết quả.

## 6. Drift: khi trạng thái thực tế lệch khỏi cấu hình

**Drift** là sai lệch giữa trạng thái thực tế và trạng thái mong muốn hoặc cấu hình được quản lý. Drift có thể xuất hiện do thao tác thủ công, thay đổi ngoài pipeline, lỗi hạ tầng, tiến trình bị dừng, tài nguyên bị xóa hoặc một hệ thống phụ thuộc cập nhật ngoài dự kiến.

Ví dụ, cấu hình yêu cầu ba bản sao nhưng một người vận hành xóa thủ công một instance để điều tra sự cố. Ở lần quan sát tiếp theo, controller phát hiện chỉ còn hai bản sao và có thể tạo instance thay thế. Một ví dụ khác là ai đó thay đổi biến môi trường trực tiếp trên máy chủ; nếu cấu hình khai báo vẫn giữ giá trị cũ, controller hoặc công cụ quản lý cấu hình có thể khôi phục giá trị đã khai báo.

Việc tự động sửa drift cần có chính sách rõ ràng. Một số thay đổi nên được tự động đưa về cấu hình chuẩn; một số thay đổi có thể là thao tác khẩn cấp cần giữ lại để điều tra. Nếu nền tảng lập tức ghi đè mọi thay đổi thủ công, người vận hành có thể mất cơ hội xử lý sự cố. Nếu nền tảng bỏ qua drift, hệ thống có thể âm thầm chạy sai cấu hình. Do đó, cần quy định nguồn sự thật, quyền thay đổi, ngoại lệ và cách ghi nhận drift.

Các biện pháp hạn chế drift gồm quản lý cấu hình trong hệ thống kiểm soát phiên bản, giới hạn quyền thay đổi trực tiếp, ghi log thao tác, phát hiện khác biệt định kỳ và yêu cầu thay đổi đi qua pipeline được kiểm soát. Khi cần thao tác khẩn cấp, nhóm nên ghi nhận thay đổi và đồng bộ lại cấu hình chuẩn sau khi xử lý.

## 7. Retry, tính lặp an toàn và giới hạn của vòng điều chỉnh

Trong môi trường phân tán, một hành động có thể thất bại tạm thời vì node mất kết nối, registry chưa truy cập được hoặc tài nguyên chưa sẵn sàng. Controller thường cần thử lại ở vòng tiếp theo. Điều này làm cho **tính lặp an toàn (idempotence)** trở nên quan trọng: áp dụng cùng một yêu cầu nhiều lần không được tạo ra tác dụng phụ ngoài dự kiến.

Ví dụ, yêu cầu “đảm bảo có ba bản sao” có thể được đánh giá lại nhiều lần. Nếu đã có đủ ba bản sao, vòng tiếp theo không nên tạo thêm bản thứ tư. Ngược lại, một lệnh không idempotent như “tạo thêm một bản sao” nếu bị gửi lặp có thể liên tục làm tăng số lượng instance. Thiết kế controller cần dựa trên trạng thái đích và thao tác có thể lặp lại an toàn.

Vòng điều chỉnh cũng có giới hạn:

- **Mục tiêu không thể đạt:** thiếu tài nguyên, image không tồn tại hoặc cấu hình không hợp lệ khiến trạng thái không thể hội tụ. Nền tảng cần báo điều kiện lỗi thay vì thử vô hạn mà không có thông tin.
- **Phụ thuộc chưa sẵn sàng:** cơ sở dữ liệu, DNS, mạng hoặc dịch vụ bên ngoài có thể khiến ứng dụng chưa vượt qua readiness check. Controller phải quan sát điều kiện phụ thuộc và tránh chuyển lưu lượng quá sớm.
- **Nhiều bộ điều khiển cùng ghi:** hai hệ thống cùng quản lý một thuộc tính nhưng yêu cầu giá trị khác nhau có thể liên tục ghi đè lẫn nhau, tạo vòng lặp dao động. Mỗi thuộc tính cần có chủ sở hữu rõ ràng.
- **Thay đổi không thể tự động đảo ngược:** cập nhật schema cơ sở dữ liệu hoặc thay đổi dữ liệu có thể không được phục hồi chỉ bằng cách đưa image về phiên bản trước. Cần kế hoạch tương thích dữ liệu và rollback/roll-forward riêng.
- **Hành động điều chỉnh có tác động lớn:** tự động xóa, thay thế hoặc chuyển lưu lượng có thể gây gián đoạn nếu chính sách không giới hạn phạm vi và tốc độ.

Một controller tốt cần giới hạn tần suất thử lại, ghi nhận lỗi có thể hành động, áp dụng timeout hoặc ngưỡng thất bại phù hợp và cung cấp trạng thái dễ quan sát. Khi cần can thiệp, người vận hành phải biết mục tiêu hiện tại, sai lệch đang tồn tại, hành động gần nhất và nguyên nhân khiến hệ thống chưa hội tụ.

## 8. Quan sát tiến trình điều chỉnh và xác nhận hoàn tất

Để biết một deployment đã hội tụ hay chưa, nhóm vận hành cần theo dõi cả trạng thái mong muốn lẫn trạng thái thực tế. Các thông tin hữu ích thường gồm:

- Phiên bản và cấu hình được yêu cầu, kèm thời điểm hoặc revision của thay đổi.
- Số tài nguyên mong muốn, số tài nguyên hiện có và số tài nguyên sẵn sàng.
- Trạng thái rollout, readiness, health check và endpoint đang nhận lưu lượng.
- Các sự kiện tạo, thay thế, khởi động lại hoặc xóa tài nguyên.
- Lỗi của controller, số lần thử lại, thời gian chờ và nguyên nhân chưa hội tụ.
- Metric vận hành sau khi chuyển lưu lượng, chẳng hạn tỷ lệ lỗi, độ trễ và mức sử dụng tài nguyên.

Một tiêu chí hoàn tất nên kết hợp trạng thái tài nguyên với khả năng phục vụ thực tế. Ví dụ, “đã tạo đủ ba container” chưa đủ nếu một container liên tục restart hoặc không thể truy cập cơ sở dữ liệu. Cần xác nhận các bản sao đạt readiness, traffic được định tuyến đúng và các chỉ số quan trọng nằm trong giới hạn chấp nhận được.

Khi trạng thái không hội tụ trong khoảng thời gian dự kiến, nhóm nên kiểm tra cấu hình mong muốn, sự khác biệt thực tế, sự kiện gần nhất và các phụ thuộc. Nếu nguyên nhân là lỗi phiên bản, có thể dừng rollout và thực hiện rollback hoặc roll-forward theo kế hoạch. Nếu nguyên nhân nằm ở tài nguyên, mạng hay dữ liệu, cần xử lý đúng lớp gây lỗi trước khi tiếp tục.

Trạng thái mong muốn, trạng thái thực tế và vòng điều chỉnh tạo thành nền tảng cho mô hình triển khai khai báo. Chúng giúp hệ thống tự phục hồi khỏi sai lệch có thể xử lý, đồng thời cung cấp bằng chứng để người vận hành xác nhận deployment đã đạt mục tiêu và an toàn để tiếp tục phục vụ người dùng.
