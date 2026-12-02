# Mối liên hệ giữa sẵn sàng vận hành, độ tin cậy và trải nghiệm người dùng

Một dịch vụ có thể chạy thành công trên môi trường production nhưng vẫn chưa sẵn sàng để được vận hành. Ví dụ, API trả về mã HTTP 200 trong thử nghiệm nhưng không ai chịu trách nhiệm khi nó lỗi; dashboard có nhiều biểu đồ nhưng không phát hiện được người dùng không thể hoàn tất giao dịch; nhóm phát triển triển khai được phiên bản mới nhưng chưa có cách quay lui an toàn. Những khoảng trống đó thường xuất hiện khi đội ngũ chỉ đánh giá chức năng và hạ tầng mà chưa xem xét toàn bộ khả năng vận hành dịch vụ.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, trọng tâm là đánh giá mức sẵn sàng vận hành của dịch vụ trước khi đưa vào production: từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Bài học này giải thích cách ba khái niệm **sẵn sàng vận hành**, **độ tin cậy** và **trải nghiệm người dùng** liên kết với nhau, cũng như cách dùng bằng chứng trong Operational Readiness Review (ORR) để quyết định triển khai và bàn giao an toàn.

## 1. Ba khái niệm có vai trò khác nhau

### Sẵn sàng vận hành

Sẵn sàng vận hành (operational readiness) là mức độ một dịch vụ và đội ngũ phụ trách có thể đưa dịch vụ vào hoạt động, theo dõi, hỗ trợ, xử lý lỗi và khôi phục dịch vụ một cách có kiểm soát. Đây là năng lực tổng hợp của con người, quy trình và kỹ thuật.

Một dịch vụ sẵn sàng vận hành cần có ít nhất:

- **Quyền sở hữu rõ ràng:** biết đội ngũ nào chịu trách nhiệm, ai trực hỗ trợ, liên hệ ở đâu và ai có quyền đưa ra quyết định khi có sự cố.
- **Mục tiêu vận hành có thể đo lường:** xác định hành trình người dùng quan trọng, SLI để đo chất lượng và SLO để đặt mục tiêu.
- **Năng lực hệ thống phù hợp:** hiểu giới hạn tải, dung lượng, phụ thuộc, hành vi khi quá tải và phương án mở rộng.
- **Khả năng quan sát và cảnh báo:** thu thập tín hiệu đủ để nhận biết tác động đến người dùng, phát hiện xu hướng suy giảm và gọi đúng người xử lý.
- **Cách xử lý và khôi phục đã được chuẩn bị:** runbook, quy trình ứng phó sự cố, triển khai, quay lui, sao lưu và phục hồi có thể thực hiện được.

Sẵn sàng vận hành không phải một thuộc tính có thể xác nhận vĩnh viễn tại ngày go-live. Nó thay đổi khi lưu lượng, kiến trúc, phụ thuộc, đội ngũ hoặc mức độ quan trọng của dịch vụ thay đổi.

### Độ tin cậy

Độ tin cậy (reliability) mô tả khả năng dịch vụ thực hiện đúng chức năng đã cam kết trong những điều kiện sử dụng dự kiến và trong khoảng thời gian cần thiết. Người dùng thường cảm nhận độ tin cậy qua việc họ có hoàn thành được công việc hay không, kết quả có chính xác không, thao tác có phản hồi đủ nhanh không và dịch vụ có phục hồi hợp lý khi xảy ra lỗi không.

Độ tin cậy vì vậy rộng hơn trạng thái “máy chủ đang chạy”. Một trang chủ vẫn tải được nhưng chức năng thanh toán liên tục thất bại thì dịch vụ vẫn đang có vấn đề về độ tin cậy. Tương tự, một yêu cầu trả về thành công nhưng ghi sai dữ liệu cũng là lỗi đối với người dùng.

Đội ngũ thường biểu diễn độ tin cậy bằng các chỉ số mức dịch vụ:

- **SLI (Service Level Indicator):** chỉ số đo một khía cạnh cụ thể của dịch vụ, chẳng hạn tỷ lệ giao dịch thành công, độ trễ hoặc độ mới của dữ liệu.
- **SLO (Service Level Objective):** mục tiêu nội bộ cho một SLI trong một cửa sổ thời gian xác định.
- **SLA (Service Level Agreement):** cam kết dịch vụ với khách hàng hoặc đối tác, thường gắn với điều khoản và hệ quả khi không đạt cam kết.
- **Error budget:** phần sai lệch được phép theo SLO. Nếu SLO cho phép một tỷ lệ lỗi nhất định, error budget giúp nhóm cân bằng tốc độ thay đổi với mức độ ổn định.

SLI và SLO cần phản ánh điều người dùng cần đạt được. CPU, bộ nhớ, số pod hay số lần restart hữu ích để chẩn đoán nguyên nhân, nhưng riêng chúng không chứng minh người dùng đang có trải nghiệm tốt.

### Trải nghiệm người dùng

Trải nghiệm người dùng (user experience, UX) là cách người dùng cảm nhận và hoàn thành mục tiêu khi tương tác với sản phẩm. UX chịu ảnh hưởng của nhiều yếu tố như tính dễ hiểu, khả năng tiếp cận, thiết kế luồng thao tác, nội dung, tính chính xác và độ tin cậy của dịch vụ.

Độ tin cậy là nền tảng quan trọng của UX, nhưng không phải toàn bộ UX. Một dịch vụ luôn sẵn sàng vẫn có thể khó sử dụng; một luồng thao tác được thiết kế tốt vẫn gây thất vọng nếu thường xuyên mất dữ liệu hoặc phản hồi chậm. Khi đo lường, cần kết hợp tín hiệu kỹ thuật với kết quả của hành trình người dùng.

## 2. Độ tin cậy phải được nhìn từ hành trình người dùng

Để đánh giá đúng độ tin cậy, hãy bắt đầu bằng câu hỏi: người dùng đang cố hoàn thành việc gì? Sau đó phân rã hành trình thành các bước và xác định bước nào là thiết yếu.

Ví dụ, với hành trình đặt hàng:

1. Người dùng mở trang sản phẩm.
2. Thêm sản phẩm vào giỏ.
3. Nhập địa chỉ giao hàng.
4. Thanh toán.
5. Nhận xác nhận đơn hàng.

Nếu chỉ đo thời gian phản hồi của trang chủ, nhóm có thể bỏ sót lỗi ở bước thanh toán hoặc việc đơn hàng đã thanh toán nhưng không được tạo. Các SLI nên bao phủ những kết quả quan trọng của hành trình, ví dụ:

| Khía cạnh | SLI có thể dùng | Tác động người dùng |
|---|---|---|
| Thành công | Tỷ lệ phiên hoặc giao dịch hoàn tất hợp lệ | Người dùng có hoàn thành mục tiêu hay không |
| Độ trễ | Phân vị p95 hoặc p99 của thời gian hoàn tất thao tác | Người dùng phải chờ bao lâu; một nhóm nhỏ có bị chậm nghiêm trọng không |
| Tính chính xác | Tỷ lệ kết quả hoặc bản ghi được xác nhận là đúng | Người dùng có nhận đúng kết quả và dữ liệu hay không |
| Tính sẵn sàng | Tỷ lệ thời gian hoặc yêu cầu mà chức năng thiết yếu có thể phục vụ | Người dùng có thể truy cập chức năng khi cần hay không |
| Độ mới dữ liệu | Tuổi của dữ liệu tại thời điểm được hiển thị hoặc xử lý | Người dùng có đang quyết định dựa trên dữ liệu lỗi thời hay không |

Không phải dịch vụ nào cũng cần mọi loại SLI. Hãy chọn một số chỉ số gắn trực tiếp với hành trình quan trọng, có định nghĩa rõ ràng, đo được ổn định và có thể dẫn đến hành động.

### Từ SLI đến SLO

Giả sử nhóm vận hành một dịch vụ đặt hàng. Một SLI có thể được định nghĩa như sau:

**Tỷ lệ hoàn tất đặt hàng = số lượt đặt hàng hợp lệ được xác nhận thành công / tổng số lượt đặt hàng hợp lệ được gửi đến dịch vụ.**

Nhóm có thể đặt một SLO minh họa là ít nhất 99,9% lượt đặt hàng hợp lệ được xác nhận thành công trong cửa sổ 30 ngày. Con số này chỉ là ví dụ; mục tiêu thực tế phải dựa trên mức độ quan trọng của hành trình, kỳ vọng người dùng, chi phí để đạt mục tiêu và khả năng của hệ thống.

Định nghĩa SLI cần ghi rõ mẫu số, điều kiện loại trừ và điểm bắt đầu/kết thúc phép đo. Chẳng hạn, một lượt người dùng tự hủy trước khi gửi yêu cầu có thể được xử lý khác với một yêu cầu đã gửi nhưng thất bại do dịch vụ. Nếu định nghĩa không rõ, nhóm có thể báo cáo một tỷ lệ đẹp nhưng không phản ánh trải nghiệm thật.

SLO cũng nên được xem cùng error budget. Khi dịch vụ tiêu thụ error budget nhanh, nhóm có thể giảm rủi ro thay đổi, ưu tiên khắc phục nguyên nhân gây lỗi hoặc tăng năng lực trước khi tiếp tục phát hành tính năng. Khi còn đủ ngân sách và các tín hiệu ổn định, nhóm có thêm cơ sở để thực hiện thay đổi có kiểm soát.

### Đo triệu chứng và chẩn đoán nguyên nhân

Nên tách hai nhóm tín hiệu:

- **Tín hiệu triệu chứng:** tỷ lệ giao dịch thất bại, độ trễ mà người dùng cảm nhận, số phiên không hoàn tất hoặc độ mới dữ liệu. Đây là tín hiệu cho biết dịch vụ có đang làm tốt công việc của người dùng hay không.
- **Tín hiệu nguyên nhân:** CPU, bộ nhớ, độ sâu hàng đợi, kết nối cơ sở dữ liệu, lỗi từ dịch vụ phụ thuộc, số lần retry hoặc dung lượng đĩa. Đây là tín hiệu giúp giải thích vì sao triệu chứng xuất hiện.

Một dashboard chỉ có tín hiệu nguyên nhân có thể khiến đội ngũ bỏ lỡ sự cố mà người dùng đang gặp. Ngược lại, chỉ có tín hiệu triệu chứng có thể giúp phát hiện vấn đề nhưng không đủ thông tin để xử lý nhanh. Một hệ thống quan sát tốt kết hợp cả hai và cho phép lần theo mối liên hệ giữa yêu cầu, thành phần và phụ thuộc.

## 3. Sẵn sàng vận hành là cầu nối bảo vệ độ tin cậy và UX

Độ tin cậy không tự xuất hiện sau khi triển khai. Nó phụ thuộc vào việc đội ngũ đã chuẩn bị để phát hiện và xử lý các tình huống thực tế hay chưa. Các năng lực trong operational readiness kết nối với kết quả người dùng theo cách sau:

| Năng lực sẵn sàng | Đóng góp cho độ tin cậy | Giá trị đối với UX |
|---|---|---|
| Chủ sở hữu và lịch trực rõ ràng | Sự cố có người nhận trách nhiệm và ra quyết định | Giảm thời gian người dùng phải chịu ảnh hưởng |
| Bản đồ kiến trúc và phụ thuộc | Nhận biết điểm lỗi đơn, giới hạn và vùng ảnh hưởng | Giảm lỗi lan truyền giữa các chức năng |
| SLI/SLO gắn với hành trình | Đo đúng chất lượng mà người dùng cần | Ưu tiên sửa những lỗi cản trở mục tiêu của người dùng |
| Monitoring và alerting có thể hành động | Phát hiện suy giảm trước khi tác động kéo dài | Tăng cơ hội xử lý sớm và minh bạch |
| Runbook và diễn tập | Giúp người trực xử lý nhất quán, giảm thao tác mò mẫm | Rút ngắn thời gian gián đoạn và giảm lỗi khi khôi phục |
| Triển khai, quay lui và quản lý thay đổi | Hạn chế tác động của phiên bản lỗi | Tránh làm hỏng luồng thao tác đang hoạt động |
| Sao lưu, phục hồi và kế hoạch liên tục | Khôi phục dữ liệu và chức năng sau sự cố lớn | Bảo vệ dữ liệu, giảm mất mát và gián đoạn dài |
| Quản lý bảo mật và quyền truy cập | Giảm nguy cơ lộ lọt, sửa đổi trái phép hoặc thao tác nhầm | Duy trì niềm tin và bảo vệ thông tin người dùng |

Mối liên hệ này có thể hình dung như một vòng phản hồi:

~~~mermaid
flowchart TD
    A[Hành trình và kỳ vọng người dùng] --> B[SLI đo kết quả thực tế]
    B --> C[SLO xác định mức dịch vụ cần đạt]
    C --> D[Monitoring và cảnh báo]
    D --> E[Người trực, runbook và ứng phó sự cố]
    E --> F[Khôi phục dịch vụ và giảm tác động]
    F --> G[Đánh giá sự cố và cải tiến]
    G --> A
    H[Operational Readiness Review] -. kiểm tra bằng chứng .-> B
    H -. kiểm tra bằng chứng .-> D
    H -. kiểm tra bằng chứng .-> E
    H -. quyết định triển khai .-> F
~~~

Operational Readiness Review (ORR) kiểm tra xem các mắt xích này đã được chuẩn bị và chứng minh bằng bằng chứng hay chưa. ORR giúp phát hiện khoảng trống trước khi người dùng phải chịu hậu quả, đồng thời tạo cơ sở thống nhất để quyết định triển khai, triển khai có điều kiện hoặc hoãn triển khai.

## 4. Đánh giá readiness bằng bằng chứng

Một cuộc ORR hiệu quả không chỉ hỏi “đã có dashboard chưa?” hay “đã viết runbook chưa?”. Cần kiểm tra tài liệu có đúng với hệ thống hiện tại không, người trực có dùng được không và quy trình có hoạt động khi được thử hay không.

### Quyền sở hữu và hỗ trợ

Bằng chứng nên cho thấy:

- Có đội ngũ hoặc cá nhân chịu trách nhiệm rõ ràng cho dịch vụ và các phụ thuộc quan trọng.
- Có kênh liên hệ, lịch trực, cơ chế chuyển cấp và người có thẩm quyền ra quyết định.
- Phạm vi hỗ trợ, thời gian hỗ trợ và trách nhiệm giữa các nhóm đã được thống nhất.
- Người trực có quyền truy cập cần thiết và biết cách yêu cầu hỗ trợ khi vượt thẩm quyền.

Tên nhóm trong một tài liệu chưa đủ. Hãy xác nhận người trực có thể nhận cảnh báo và tìm được người hỗ trợ trong một tình huống mô phỏng.

### Kiến trúc, phụ thuộc và năng lực

Đội ngũ cần hiểu các thành phần chính, luồng dữ liệu, phụ thuộc bên ngoài, giới hạn tài nguyên và cách hệ thống phản ứng khi một thành phần chậm hoặc không khả dụng. Bằng chứng có thể gồm sơ đồ kiến trúc cập nhật, kết quả kiểm thử tải, giới hạn đã biết, chính sách timeout/retry, cơ chế giới hạn lưu lượng và phương án suy giảm chức năng.

Kiểm thử tải chỉ có ý nghĩa khi tải thử đại diện cho cách người dùng thực sự sử dụng dịch vụ. Cần ghi nhận giả định về lưu lượng, dữ liệu, độ dài bài kiểm thử và các điểm nghẽn quan sát được. Nếu năng lực chưa đủ cho tải dự kiến, phải có kế hoạch giảm tải, mở rộng hoặc giới hạn phạm vi phát hành.

### SLI/SLO và khả năng quan sát

Hãy kiểm tra xem SLI có đại diện cho hành trình quan trọng, SLO có cơ sở và dashboard có thể trả lời các câu hỏi vận hành hay không:

- Chức năng thiết yếu có đang phục vụ thành công không?
- Tỷ lệ lỗi hoặc độ trễ đang thay đổi như thế nào?
- SLO đang được đáp ứng hay error budget đang bị tiêu thụ nhanh?
- Tác động tập trung ở một vùng, một phiên bản, một nhóm người dùng hay một phụ thuộc?
- Có thể lần từ triệu chứng đến log, trace và thành phần liên quan không?

Định nghĩa đo lường, nhãn, đơn vị, cửa sổ thời gian và nguồn dữ liệu phải nhất quán. Dashboard cần có người sử dụng và mục đích rõ ràng; thêm nhiều biểu đồ không đồng nghĩa với tăng khả năng quan sát.

### Cảnh báo và runbook

Một cảnh báo tốt gắn với triệu chứng hoặc rủi ro có ý nghĩa, có ngưỡng và thời gian đánh giá phù hợp, chỉ định người nhận và nêu hành động tiếp theo. Cảnh báo quá nhạy gây mệt mỏi; cảnh báo chỉ dựa trên tài nguyên có thể không phản ánh tác động thực tế; cảnh báo không có người nhận thường không giúp giảm thời gian khôi phục.

Runbook nên mô tả:

1. Triệu chứng và điều kiện kích hoạt.
2. Mức độ ảnh hưởng cần xác định.
3. Các bước kiểm tra theo thứ tự an toàn.
4. Hành động giảm thiểu hoặc khôi phục được phép thực hiện.
5. Điều kiện dừng, quay lui hoặc chuyển cấp.
6. Cách xác nhận dịch vụ và hành trình người dùng đã phục hồi.
7. Kênh cập nhật trạng thái và thông tin cần ghi lại sau sự cố.

Runbook chỉ được xem là bằng chứng tốt khi người có nhiệm vụ trực có thể làm theo. Nên thử nghiệm trong môi trường phù hợp hoặc diễn tập có kiểm soát, đặc biệt với thao tác có thể ảnh hưởng dữ liệu.

### Phát hành, quay lui và khôi phục dữ liệu

ORR cần xem xét cách thay đổi được đưa vào production: có kiểm soát phạm vi, theo dõi sau triển khai và dừng phát hành khi có dấu hiệu xấu hay không. Nhóm cần biết cách quay lui hoặc tắt tính năng, các thay đổi dữ liệu có tương thích ngược không và ai quyết định kích hoạt phương án dự phòng.

Với dữ liệu quan trọng, cần xác định mục tiêu thời gian khôi phục (RTO) và điểm khôi phục dữ liệu (RPO) phù hợp với nhu cầu dịch vụ. Có bản sao lưu chưa chứng minh được khả năng khôi phục; cần có kết quả kiểm thử phục hồi, ghi nhận thời gian thực tế và các giới hạn còn tồn tại.

## 5. Ví dụ: đánh giá readiness cho dịch vụ đặt hàng

Giả sử một nhóm chuẩn bị đưa dịch vụ đặt hàng lên production. Trong kiểm thử chức năng, các API đều trả về kết quả mong đợi. Tuy nhiên, ORR phát hiện một số vấn đề:

- SLI hiện chỉ đo tỷ lệ phản hồi HTTP thành công của API, chưa đo tỷ lệ đơn hàng được tạo và xác nhận đầy đủ.
- Dashboard hiển thị CPU và bộ nhớ nhưng không có tín hiệu về đơn hàng chờ xử lý hoặc thời gian xác nhận thanh toán.
- Cảnh báo lỗi cơ sở dữ liệu gửi đến một kênh không có lịch trực rõ ràng.
- Runbook yêu cầu khởi động lại worker nhưng chưa mô tả cách kiểm tra các đơn hàng đang nằm trong hàng đợi.
- Nhóm có bản sao lưu cơ sở dữ liệu nhưng chưa diễn tập phục hồi.

Những vấn đề này liên quan trực tiếp đến UX. Người dùng có thể đã thanh toán nhưng chưa thấy đơn hàng; yêu cầu có thể bị xử lý lặp; sự cố có thể kéo dài vì cảnh báo không đến đúng người; dữ liệu có thể không khôi phục được trong thời gian mong muốn.

Nhóm có thể cải thiện readiness theo các bước:

1. Định nghĩa SLI cho tỷ lệ đơn hàng hợp lệ được tạo và xác nhận, đồng thời đo độ trễ từ lúc gửi yêu cầu đến khi người dùng nhận xác nhận.
2. Bổ sung dashboard về tỷ lệ thành công, độ trễ, độ sâu hàng đợi, tuổi của thông điệp cũ nhất và lỗi từ cổng thanh toán.
3. Thiết lập cảnh báo theo mức độ ảnh hưởng đến hành trình và chuyển cảnh báo đến lịch trực đã xác nhận.
4. Cập nhật runbook để kiểm tra trạng thái giao dịch, xử lý thông điệp tồn đọng, tránh tạo đơn trùng và chuyển cấp khi trạng thái thanh toán không rõ ràng.
5. Thử nghiệm quy trình quay lui và diễn tập phục hồi dữ liệu; ghi lại thời gian, kết quả và điểm chưa đạt.
6. Chạy lại ORR, xem bằng chứng mới và quyết định phạm vi phát hành phù hợp.

Ví dụ SLI/SLO minh họa cho dịch vụ này:

| Mục tiêu người dùng | SLI | SLO minh họa |
|---|---|---|
| Đặt hàng được xác nhận | Tỷ lệ yêu cầu đặt hàng hợp lệ có xác nhận cuối cùng | Ít nhất 99,9% trong 30 ngày |
| Nhận phản hồi kịp thời | p95 thời gian từ lúc gửi yêu cầu đến phản hồi chấp nhận | Không quá 2 giây trong điều kiện tải đã xác định |
| Trạng thái đơn hàng được cập nhật | Tỷ lệ cập nhật trạng thái đến nơi tiêu thụ trong giới hạn tuổi dữ liệu | Ít nhất 99,5% trong cửa sổ đo đã thống nhất |

Các ngưỡng trên chỉ nhằm minh họa cách liên kết mục tiêu người dùng với phép đo. Khi áp dụng thực tế, nhóm phải xác định rõ cách tính, điều kiện loại trừ, cửa sổ đo và mức cam kết phù hợp với đặc tính nghiệp vụ. Một SLO không có định nghĩa đo lường đáng tin cậy sẽ không thể làm căn cứ cho quyết định readiness.

## 6. Quyết định sau Operational Readiness Review

ORR nên kết thúc bằng một quyết định rõ ràng, gắn với bằng chứng và người chịu trách nhiệm. Có thể sử dụng ba dạng kết quả:

- **Go:** các yêu cầu thiết yếu đã có bằng chứng đạt; rủi ro còn lại được hiểu và chấp nhận; đội ngũ sẵn sàng hỗ trợ.
- **Conditional go:** có thể triển khai trong phạm vi hoặc điều kiện cụ thể, chẳng hạn giới hạn lưu lượng, bật dần theo nhóm người dùng, tăng cường giám sát hoặc hoàn thành một hành động trong thời hạn đã thống nhất. Điều kiện phải có chủ sở hữu và tiêu chí đóng.
- **No-go:** còn khoảng trống có thể gây tác động nghiêm trọng mà chưa có biện pháp kiểm soát đáng tin cậy. Cần hoãn triển khai cho đến khi có bằng chứng khắc phục.

Một số dấu hiệu thường cần dừng để xử lý trước khi go-live:

- Không có đội ngũ chịu trách nhiệm hoặc không có đường dây hỗ trợ khi xảy ra sự cố.
- Chưa đo được kết quả của hành trình người dùng thiết yếu.
- Không có cảnh báo hữu ích cho lỗi nghiêm trọng hoặc cảnh báo không đến được người trực.
- Không có phương án giảm thiểu, quay lui hoặc xử lý dữ liệu khi phát hành gây lỗi.
- Dữ liệu quan trọng chưa có phương án phục hồi đã kiểm chứng.
- Có rủi ro nghiêm trọng đã biết nhưng chưa có chủ sở hữu, biện pháp giảm thiểu hoặc quyết định chấp nhận rủi ro.

Không nên đánh đồng mọi thiếu sót. Lỗi chính tả trong tài liệu và việc không thể khôi phục dữ liệu có mức độ ảnh hưởng khác nhau. ORR cần đánh giá theo tác động đến người dùng, xác suất xảy ra, khả năng phát hiện, mức độ khôi phục và các biện pháp kiểm soát hiện có. Quyết định chấp nhận rủi ro phải được ghi nhận bởi đúng người có thẩm quyền.

## 7. Readiness tiếp tục sau khi triển khai

Go-live là điểm bắt đầu của vận hành thực tế. Lưu lượng thực có thể khác kiểm thử; người dùng có thể tạo ra cách sử dụng chưa dự đoán; nhà cung cấp hoặc dịch vụ phụ thuộc có thể thay đổi. Vì vậy, nhóm cần duy trì vòng phản hồi:

1. Theo dõi SLI, SLO, error budget và các hành trình trọng yếu sau phát hành.
2. Đối chiếu tín hiệu kỹ thuật với phản hồi, khiếu nại và hành vi hoàn thành của người dùng.
3. Khi có sự cố, xác định tác động thực tế, khôi phục dịch vụ và truyền đạt trạng thái phù hợp.
4. Sau sự cố, tìm nguyên nhân hệ thống, cập nhật cảnh báo, runbook, kiến trúc hoặc quy trình.
5. Đánh giá lại readiness khi có thay đổi lớn về kiến trúc, lưu lượng, dữ liệu, phụ thuộc, quyền sở hữu hoặc mức độ quan trọng của dịch vụ.

Một dịch vụ có thể đạt readiness tại thời điểm phát hành nhưng mất trạng thái đó khi đội ngũ thay đổi, runbook lỗi thời hoặc một phụ thuộc mới được thêm vào mà chưa có giám sát. Vì thế, tài liệu và bằng chứng vận hành phải được duy trì như một phần của vòng đời phát triển.

## 8. Câu hỏi tự kiểm tra trước khi bàn giao

Trước khi xác nhận một dịch vụ sẵn sàng vận hành, hãy tự hỏi:

- Hành trình nào quan trọng nhất đối với người dùng và làm sao biết hành trình đó đang hoạt động tốt?
- SLI có đo kết quả người dùng nhận được hay chỉ đo trạng thái của hạ tầng?
- SLO có định nghĩa rõ, có cơ sở và có thể theo dõi liên tục không?
- Khi một SLI xấu đi, cảnh báo có đến đúng người và người đó biết phải làm gì không?
- Runbook đã được thử nghiệm bởi người có nhiệm vụ trực chưa?
- Nhóm có biết cách giới hạn tác động, quay lui và khôi phục dữ liệu không?
- Các rủi ro còn lại đã có chủ sở hữu, biện pháp giảm thiểu và quyết định chấp nhận phù hợp chưa?
- Bằng chứng có phản ánh phiên bản, kiến trúc và điều kiện vận hành sẽ được đưa lên production không?

Nếu chưa trả lời được những câu hỏi này bằng bằng chứng, quyết định triển khai vẫn còn thiếu cơ sở.

## Kết luận

Sẵn sàng vận hành là năng lực giúp đội ngũ duy trì dịch vụ trong thực tế; độ tin cậy là khả năng dịch vụ đáp ứng đúng kỳ vọng; trải nghiệm người dùng là kết quả mà người dùng trực tiếp cảm nhận. Ba yếu tố gắn chặt với nhau: readiness cung cấp con người, quy trình và cơ chế kỹ thuật để bảo vệ reliability; reliability giúp người dùng hoàn thành mục tiêu ổn định; dữ liệu về UX lại cho biết nhóm đang đo và bảo vệ đúng điều quan trọng hay chưa.

Một Operational Readiness Review tốt kết nối các yếu tố đó bằng bằng chứng cụ thể. Nó giúp đội ngũ nhìn thấy khoảng trống trước go-live, quyết định phạm vi triển khai phù hợp và tiếp tục cải tiến sau khi dịch vụ đi vào hoạt động.
