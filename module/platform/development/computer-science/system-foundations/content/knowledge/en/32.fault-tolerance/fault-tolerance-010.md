# Giảm chức năng, từ chối tải và ưu tiên công việc khi quá tải

Trong mô-đun **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối kiến thức về hệ điều hành, mạng, hiệu năng và hệ phân tán để giải thích cách hệ thống duy trì độ tin cậy khi một thành phần gặp sự cố hoặc phải xử lý nhu cầu vượt quá năng lực. Trong chương **Chịu lỗi**, bài này trình bày cách một dịch vụ tiếp tục cung cấp phần chức năng quan trọng khi tải tăng cao bằng ba nhóm kỹ thuật: giảm chức năng (graceful degradation), từ chối tải (load shedding) và ưu tiên công việc (work prioritization).

Một dịch vụ có thể hoạt động tốt khi tải thấp nhưng mất ổn định khi lượng yêu cầu vượt năng lực xử lý. Hàng đợi tăng, thời gian chờ kéo dài, timeout xuất hiện và client gửi lại yêu cầu. Những lần thử lại làm tải tăng thêm, khiến các dịch vụ phụ thuộc cũng quá tải. Nếu hệ thống tiếp tục nhận mọi yêu cầu, nó có thể mất khả năng phục vụ cả những thao tác quan trọng.

Mục tiêu của quản lý quá tải là giữ hệ thống trong trạng thái có thể kiểm soát: bảo vệ tài nguyên thiết yếu, hoàn thành công việc có giá trị cao, từ chối sớm những yêu cầu không thể xử lý đúng hạn và phục hồi có trật tự khi tải giảm.

## 1. Quá tải xảy ra như thế nào?

Một hệ thống có năng lực hữu hạn. CPU, bộ nhớ, băng thông mạng, kết nối cơ sở dữ liệu, số luồng, dung lượng hàng đợi và giới hạn của dịch vụ phụ thuộc đều có thể trở thành nút thắt cổ chai.

**Quá tải (overload)** xảy ra khi nhu cầu sử dụng một tài nguyên hoặc năng lực xử lý vượt quá mức mà thành phần có thể phục vụ trong một khoảng thời gian. Quá tải có thể xuất hiện do:

- Lượng người dùng hoặc yêu cầu tăng đột ngột.
- Một chiến dịch, sự kiện hoặc đợt phát hành tạo ra lưu lượng lớn.
- Một client gửi yêu cầu quá nhanh hoặc tạo tải không cân bằng.
- Một dịch vụ phụ thuộc phản hồi chậm, khiến kết nối và luồng bị giữ lâu hơn.
- Một truy vấn hoặc tác vụ tiêu tốn CPU, bộ nhớ hoặc I/O nhiều hơn dự kiến.
- Retry đồng loạt sau timeout hoặc lỗi mạng.
- Một vùng triển khai bị lỗi khiến lưu lượng dồn sang các instance còn lại.

### Hàng đợi làm độ trễ tăng nhanh

Khi tốc độ yêu cầu đến gần bằng hoặc vượt tốc độ xử lý, công việc bắt đầu tích tụ trong hàng đợi. Nếu tốc độ đến trung bình là \(\lambda\) yêu cầu/giây và tốc độ phục vụ trung bình là \(\mu\) yêu cầu/giây, hệ thống chỉ có thể ổn định trong mô hình đơn giản khi \(\lambda < \mu\).

Trong mô hình hàng đợi M/M/1 lý tưởng, thời gian ở hệ thống có dạng:

\[
W = \frac{1}{\mu - \lambda}
\]

Công thức này không mô tả đầy đủ mọi hệ thống thực tế, nhưng minh họa một đặc điểm quan trọng: khi \(\lambda\) tiến gần \(\mu\), thời gian chờ tăng rất nhanh. Khi yêu cầu đến nhiều hơn khả năng phục vụ trong thời gian dài, hàng đợi tiếp tục tăng và có thể chiếm hết bộ nhớ hoặc giữ hết kết nối.

Ví dụ, một dịch vụ xử lý trung bình 900 yêu cầu mỗi giây. Khi lượng đến tăng từ 500 lên 800 yêu cầu mỗi giây, phần năng lực dự phòng giảm đáng kể. Nếu tải tăng lên 1.000 yêu cầu mỗi giây, hàng đợi sẽ tăng nếu không có cơ chế giới hạn hoặc từ chối.

Quá tải thường tạo thành vòng lặp khuếch đại:

1. Yêu cầu đến nhiều hơn khả năng xử lý.
2. Hàng đợi và thời gian phản hồi tăng.
3. Client timeout và gửi lại yêu cầu.
4. Retry làm lưu lượng tăng thêm.
5. Các dịch vụ phụ thuộc bị chậm hoặc lỗi.
6. Nhiều yêu cầu hơn bị giữ lại, khiến toàn hệ thống suy giảm.

Do đó, chỉ tăng số lần thử lại hoặc kéo dài timeout không giải quyết được nguyên nhân quá tải. Hệ thống cần điều khiển lượng công việc được nhận vào.

## 2. Giảm chức năng để duy trì phần dịch vụ quan trọng

**Giảm chức năng (graceful degradation)** là cách hệ thống chủ động tạm tắt, làm đơn giản hoặc thay thế những chức năng ít quan trọng khi tài nguyên khan hiếm, để phần chức năng cốt lõi tiếp tục hoạt động.

Ví dụ, một ứng dụng thương mại điện tử có thể có các chức năng:

- Xem thông tin sản phẩm và giá.
- Tạo đơn hàng và xử lý thanh toán.
- Gợi ý sản phẩm cá nhân hóa.
- Hiển thị đánh giá và số liệu thống kê.
- Tạo ảnh thu nhỏ hoặc nội dung phân tích.

Khi dịch vụ gợi ý bị quá tải, hệ thống có thể tạm thời bỏ phần gợi ý và hiển thị danh sách phổ biến đã lưu cache. Khi dịch vụ phân tích chậm, ứng dụng vẫn cho phép tạo đơn hàng và ghi sự kiện vào hàng đợi bền vững để xử lý sau. Nhờ vậy, chức năng mua hàng cốt lõi được bảo vệ.

### Phân loại chức năng theo mức độ quan trọng

Trước khi xảy ra quá tải, nhóm phát triển cần xác định chức năng nào thiết yếu, chức năng nào có thể trì hoãn hoặc thay thế.

| Nhóm chức năng | Hành vi khi quá tải | Ví dụ |
|---|---|---|
| Cốt lõi, cần tính đúng đắn | Duy trì năng lực phục vụ được bảo vệ; nếu không thể xử lý an toàn thì từ chối rõ ràng | Xác nhận thanh toán, cập nhật số dư, tạo đơn hàng |
| Quan trọng nhưng có thể dùng dữ liệu gần đúng | Dùng cache, bản sao gần nhất hoặc kết quả rút gọn có ghi rõ giới hạn | Giá trị thống kê, số lượng xem, trạng thái hiển thị |
| Có thể trì hoãn | Đưa vào hàng đợi có giới hạn để xử lý sau | Gửi email, tạo báo cáo, phân tích sự kiện |
| Tùy chọn hoặc tốn tài nguyên | Tạm tắt hoặc giảm chất lượng | Gợi ý cá nhân hóa, ảnh độ phân giải cao, tìm kiếm nâng cao |

Phân loại phải dựa trên tác động nghiệp vụ và yêu cầu nhất quán. Không phải chức năng nào cũng có thể dùng dữ liệu cũ. Ví dụ, giá sản phẩm có thể chấp nhận cache ngắn tùy chính sách, nhưng số dư tài khoản dùng để quyết định thanh toán không được tùy tiện thay bằng giá trị cũ.

### Các cách giảm chức năng

**Dùng cache hoặc dữ liệu gần nhất.** Khi dịch vụ phụ thuộc không phản hồi kịp, hệ thống có thể dùng kết quả đã lưu trước đó nếu nghiệp vụ cho phép. Cần xác định thời gian tối đa dữ liệu được coi là đủ mới, hiển thị trạng thái dữ liệu cũ khi cần và tránh dùng cache cho quyết định đòi hỏi tính nhất quán mạnh.

**Tắt chức năng tùy chọn.** Feature flag hoặc chế độ vận hành có thể tắt các bước tốn tài nguyên như cá nhân hóa, phân tích trực tuyến hoặc truy vấn phụ. Việc tắt cần có giới hạn và quan sát để tránh quên bật lại sau sự cố.

**Trả kết quả rút gọn.** Một API có thể trả dữ liệu cốt lõi trước, còn thông tin bổ sung được tải sau. Giao diện nên biểu diễn rõ phần nào chưa có, tránh làm người dùng hiểu nhầm rằng dữ liệu thiếu là dữ liệu bằng không.

**Chuyển xử lý sang nền.** Những công việc không cần kết quả tức thì có thể được ghi vào hàng đợi bền vững và xử lý sau. Hàng đợi vẫn cần giới hạn dung lượng, thời hạn giữ và chính sách loại bỏ; nếu không, nó chỉ chuyển quá tải từ CPU sang bộ nhớ hoặc đĩa.

**Giảm chất lượng theo mức tải.** Ví dụ, giảm kích thước ảnh, bỏ truy vấn xếp hạng phức tạp hoặc giảm số kết quả tìm kiếm. Cần đặt ngưỡng chất lượng tối thiểu để kết quả vẫn có ích và đúng hợp đồng.

Giảm chức năng cần được thiết kế trước. Nếu chỉ bắt đầu tắt tính năng khi sự cố đã xảy ra, nhóm vận hành có thể không biết phần nào an toàn để tắt hoặc tác động của việc thay đổi.

## 3. Từ chối tải để bảo vệ hệ thống

**Từ chối tải (load shedding)** là việc chủ động loại bỏ một phần yêu cầu hoặc công việc trước khi chúng tiêu thụ quá nhiều tài nguyên. Thay vì để mọi yêu cầu đi sâu vào hệ thống rồi cùng thất bại, dịch vụ từ chối sớm những yêu cầu vượt quá giới hạn có thể phục vụ.

Từ chối tải có thể diễn ra ở nhiều lớp:

- Cổng vào hoặc load balancer giới hạn lưu lượng trước khi chuyển đến dịch vụ.
- API gateway giới hạn tốc độ theo client, người dùng hoặc tenant.
- Ứng dụng giới hạn số yêu cầu đang xử lý đồng thời.
- Worker từ chối lấy thêm công việc khi hàng đợi nội bộ đã đầy.
- Một dịch vụ phụ thuộc từ chối nhận thêm yêu cầu khi đạt giới hạn kết nối hoặc năng lực xử lý.

### Admission control: quyết định trước khi nhận việc

**Admission control** là cơ chế quyết định yêu cầu nào được phép đi vào một tài nguyên hoặc giai đoạn xử lý. Quyết định này có thể dựa trên:

- Số yêu cầu đang xử lý đồng thời.
- Độ dài và tuổi của hàng đợi.
- CPU, bộ nhớ hoặc số kết nối đang sử dụng.
- Deadline còn lại của yêu cầu.
- Hạn mức theo client, tenant hoặc nhóm chức năng.
- Mức ưu tiên và khả năng hoàn tất công việc.

Một quy tắc đơn giản là giới hạn số yêu cầu đang hoạt động. Nếu dịch vụ có tối đa 200 slot xử lý, khi cả 200 slot đều bận, yêu cầu mới sẽ bị từ chối nhanh hoặc được đưa vào một hàng đợi nhỏ có giới hạn. Hệ thống không tạo thêm hàng đợi vô hạn để che giấu việc thiếu năng lực.

### Hàng đợi cần giới hạn

Hàng đợi giúp hấp thụ dao động ngắn hạn, nhưng hàng đợi quá dài có thể làm độ trễ tăng đến mức công việc không còn giá trị. Ví dụ, một yêu cầu tìm kiếm có deadline 500 ms nhưng phải chờ trong hàng đợi 3 giây sẽ thất bại dù cuối cùng vẫn được xử lý.

Một hàng đợi nên có các giới hạn:

- **Giới hạn số phần tử:** tránh tăng bộ nhớ không giới hạn.
- **Giới hạn tổng byte:** quan trọng khi kích thước tác vụ khác nhau.
- **Giới hạn thời gian chờ:** loại bỏ công việc đã hết deadline hoặc không còn hữu ích.
- **Giới hạn theo tenant hoặc nhóm chức năng:** ngăn một nguồn tải chiếm hết năng lực.
- **Chính sách khi đầy:** từ chối, thay thế công việc cũ hoặc loại bỏ công việc ít ưu tiên theo quy tắc rõ ràng.

Không phải công việc nào cũng có thể bỏ tùy ý. Nếu một sự kiện là dữ liệu nghiệp vụ bắt buộc, hệ thống cần lưu bền vững hoặc trả lỗi để bên gửi có thể xử lý lại. Việc loại bỏ âm thầm sẽ tạo mất dữ liệu khó phát hiện.

### Rate limiting và load shedding khác nhau thế nào?

Hai cơ chế có liên quan nhưng giải quyết hai mục tiêu khác nhau:

| Cơ chế | Mục tiêu chính | Ví dụ |
|---|---|---|
| Rate limiting | Giữ tốc độ yêu cầu của một nguồn trong hạn mức đã định | Mỗi API key được gửi tối đa 100 request/giây |
| Load shedding | Bảo vệ hệ thống khi năng lực phục vụ thực tế không đủ | Từ chối yêu cầu mới khi hàng đợi hoặc số slot xử lý vượt ngưỡng |
| Admission control | Quyết định yêu cầu có được nhận vào một giai đoạn xử lý hay không | Chỉ nhận truy vấn nếu deadline còn đủ và có slot |
| Backpressure | Báo ngược tình trạng bận để nguồn gửi giảm tốc độ | Consumer yêu cầu producer giảm tốc hoặc tạm dừng |

Rate limit có thể được áp dụng ngay cả khi hệ thống đang rảnh để công bằng hoặc kiểm soát chi phí. Load shedding thường phản ứng theo tình trạng năng lực hiện tại. Một hệ thống có thể kết hợp cả hai.

### Phản hồi từ chối cần rõ ràng

Với API HTTP, hai mã thường gặp là:

- **429 Too Many Requests:** thường dùng khi client vượt hạn mức tốc độ hoặc quota được áp dụng.
- **503 Service Unavailable:** thường dùng khi dịch vụ tạm thời không thể nhận hoặc xử lý thêm tải.

Phản hồi có thể kèm header **Retry-After** để gợi ý thời điểm client nên thử lại. Tuy nhiên, client vẫn cần giới hạn retry, dùng backoff và tôn trọng deadline. Không nên trả 200 với một kết quả rỗng nếu yêu cầu thực sự chưa được xử lý, vì client có thể hiểu nhầm là thành công.

Đối với RPC, cần dùng mã trạng thái tương ứng của giao thức và mô tả rõ lỗi có thể thử lại hay không. Phản hồi từ chối nên nhẹ, tránh thực hiện thêm truy vấn cơ sở dữ liệu hoặc ghi log đồng bộ tốn tài nguyên trong lúc hệ thống đang quá tải.

## 4. Ưu tiên công việc khi năng lực có hạn

Khi không thể xử lý mọi yêu cầu, hệ thống cần quyết định công việc nào được phục vụ trước. **Ưu tiên công việc (work prioritization)** là cách phân bổ năng lực dựa trên giá trị, mức khẩn cấp, deadline hoặc cam kết dịch vụ.

Ví dụ, trong hệ thống đặt vé:

- Xác nhận giao dịch đang chờ có thể quan trọng hơn tải bảng xếp hạng.
- Yêu cầu hủy giao dịch có thể cần xử lý trước tác vụ phân tích.
- Tác vụ gửi thông báo có thể trì hoãn trong vài phút.
- Yêu cầu tìm kiếm nâng cao có thể giảm chất lượng hoặc bị từ chối tạm thời.

### Hàng đợi theo mức ưu tiên

Một hệ thống có thể phân chia công việc thành các lớp:

| Mức ưu tiên | Loại công việc | Chính sách khi quá tải |
|---|---|---|
| P0 – thiết yếu | Bảo toàn dữ liệu, hoàn tất giao dịch đang diễn ra, thao tác bảo vệ an toàn | Dành năng lực dự phòng và giới hạn nghiêm ngặt nhưng tránh bị công việc thấp chiếm chỗ |
| P1 – cao | Yêu cầu tương tác cốt lõi của người dùng | Ưu tiên xử lý trong deadline |
| P2 – thông thường | Tìm kiếm, đọc dữ liệu, thao tác nghiệp vụ ít khẩn cấp | Phục vụ khi còn năng lực |
| P3 – nền/thấp | Phân tích, báo cáo, cá nhân hóa, gửi thông báo không khẩn cấp | Trì hoãn hoặc giảm tốc khi tải tăng |

Mức ưu tiên phải phản ánh tác động nghiệp vụ, không chỉ dựa trên việc client tự khai báo. Nếu bất kỳ client nào cũng có thể gắn P0 cho yêu cầu của mình, cơ chế ưu tiên sẽ mất tác dụng. Server cần xác định hoặc kiểm chứng mức ưu tiên dựa trên danh tính, quyền và loại thao tác.

### Tránh starvation

Nếu hệ thống luôn lấy công việc ưu tiên cao trước, công việc ưu tiên thấp có thể không bao giờ được xử lý khi tải cao kéo dài. Hiện tượng này gọi là **starvation**.

Có một số cách giảm starvation:

- **Weighted fair scheduling:** phân chia năng lực theo tỷ trọng giữa các lớp, chẳng hạn P1 nhận tối thiểu 60%, P2 nhận 25%, P3 nhận 15% khi các lớp đều có việc.
- **Reserved capacity:** dành một phần năng lực cho công việc thiết yếu, đồng thời giới hạn phần này để tránh lãng phí khi không có yêu cầu.
- **Aging:** tăng dần mức ưu tiên của công việc chờ lâu, trong giới hạn không làm ảnh hưởng thao tác thực sự khẩn cấp.
- **Deadline-aware scheduling:** xét thời gian còn lại và chi phí xử lý, tránh giữ slot cho công việc đã hết hạn.
- **Per-tenant fairness:** giới hạn hoặc chia sẻ năng lực giữa các khách hàng để một tenant lớn không chiếm toàn bộ tài nguyên.

Không có chính sách duy nhất phù hợp với mọi hệ thống. Dịch vụ thanh toán, hệ thống telemetry và nền tảng xử lý ảnh có yêu cầu ưu tiên khác nhau. Chính sách phải được mô tả, đo lường và kiểm thử dưới tải.

### Ưu tiên không có nghĩa là bỏ qua tính đúng đắn

Một yêu cầu ưu tiên cao vẫn phải tuân thủ xác thực, phân quyền, kiểm tra dữ liệu và quy tắc giao dịch. Không được bỏ bước kiểm tra an toàn hoặc tính nhất quán chỉ để tăng tốc độ. Khi hệ thống không thể xử lý một thao tác quan trọng một cách an toàn, từ chối rõ ràng có thể tốt hơn trả kết quả sai.

## 5. Backpressure: điều tiết công việc từ nguồn gửi

**Backpressure** là cơ chế để thành phần nhận báo cho thành phần gửi rằng nó đang bận hoặc cần giảm tốc độ gửi. Mục tiêu là ngăn dữ liệu tiếp tục tích tụ tại consumer.

Ví dụ, một worker xử lý thông điệp từ hàng đợi. Khi worker và các dịch vụ phụ thuộc đã gần đạt giới hạn, consumer có thể giảm số thông điệp lấy ra hoặc tạm dừng nhận thêm. Broker giữ công việc trong giới hạn đã cấu hình và producer nhận biết tốc độ tiêu thụ giảm.

Backpressure và load shedding có thể kết hợp:

- Backpressure yêu cầu nguồn giảm tốc hoặc chờ.
- Load shedding từ chối phần tải vượt khả năng tiếp nhận.
- Hàng đợi giới hạn hấp thụ dao động ngắn hạn.
- Admission control giữ công việc không đi vào giai đoạn xử lý không còn đủ năng lực.

Nếu producer không hỗ trợ backpressure hoặc không thể giảm tốc, hệ thống cần một chính sách từ chối hoặc lưu trữ bền vững. Không thể giả định mọi nguồn gửi đều hợp tác.

### Hàng đợi hữu hạn và tín hiệu điều tiết

Một kiến trúc xử lý sự kiện có thể dùng luồng sau:

~~~mermaid
flowchart LR
    P["Producer"] --> B["Broker / Hàng đợi hữu hạn"]
    B --> C["Consumer"]
    C --> W["Worker"]
    W --> D["Dịch vụ phụ thuộc"]
    C -. "giảm tốc / tạm dừng nhận" .-> B
    B -. "phản hồi bận / giới hạn" .-> P
    B -->|Đầy| R["Từ chối hoặc lưu theo chính sách"]
~~~

Hàng đợi hữu hạn tạo ra một ranh giới rõ ràng. Khi hàng đợi đầy, hệ thống phải chọn một hành động: chặn producer nếu giao thức hỗ trợ, từ chối yêu cầu, ghi vào kho bền vững có quota hoặc loại bỏ một loại sự kiện đã được xác định là có thể bỏ.

Không nên tăng giới hạn hàng đợi vô hạn để tránh lỗi ngay trước mắt. Hàng đợi lớn có thể làm độ trễ và lượng bộ nhớ tăng lên, kéo dài thời gian phục hồi và khiến yêu cầu hết hạn vẫn chiếm tài nguyên.

## 6. Retry, circuit breaker và hiệu ứng dây chuyền

Khi một dịch vụ phụ thuộc chậm, client có thể timeout và retry. Nếu mọi tầng đều retry độc lập, một yêu cầu ban đầu có thể tạo ra nhiều yêu cầu ở các tầng dưới. Khi hệ thống đang quá tải, điều này làm tải tăng theo cấp số nhân hoặc tạo ra những đợt tải lặp lại.

Một số nguyên tắc giúp tránh khuếch đại:

- Retry hữu hạn, chỉ áp dụng cho lỗi có khả năng phục hồi.
- Exponential backoff và jitter để tránh các client thử lại cùng lúc.
- Chia sẻ deadline hoặc ngân sách thời gian giữa các tầng.
- Retry budget giới hạn tỷ lệ request phát sinh do retry.
- Idempotency key cho thao tác ghi có thể được gửi lại.
- Không retry ở mọi tầng cùng lúc; xác định rõ tầng chịu trách nhiệm retry.

### Circuit breaker

**Circuit breaker** là cơ chế ngừng gửi yêu cầu tới một dịch vụ phụ thuộc khi tỷ lệ lỗi hoặc timeout vượt ngưỡng. Nó thường có ba trạng thái:

- **Closed:** yêu cầu được gửi bình thường và hệ thống theo dõi lỗi.
- **Open:** tạm thời chặn yêu cầu mới tới dịch vụ phụ thuộc, trả lỗi nhanh hoặc dùng fallback.
- **Half-open:** sau một khoảng chờ, cho phép một số ít yêu cầu thử để kiểm tra dịch vụ đã phục hồi chưa.

Circuit breaker giảm lượng yêu cầu vô ích tới một thành phần đang lỗi và bảo vệ tài nguyên ở phía gọi. Nó không tự sửa dịch vụ phụ thuộc và cũng không thay thế load shedding cho chính dịch vụ hiện tại.

Khi circuit breaker mở, ứng dụng có thể dùng dữ liệu cache hoặc giảm chức năng nếu phù hợp. Nếu không có fallback an toàn, trả lỗi nhanh và rõ ràng tốt hơn giữ request trong hàng đợi lâu.

## 7. Luồng quyết định khi hệ thống quá tải

Một request đi vào dịch vụ có thể được xử lý theo thứ tự:

1. Xác thực và xác định tenant, phương thức, mức ưu tiên.
2. Kiểm tra deadline và giới hạn request.
3. Kiểm tra trạng thái tài nguyên và hàng đợi.
4. Nếu còn năng lực, đưa request vào lớp ưu tiên phù hợp.
5. Nếu thiếu năng lực, thử giảm chức năng hoặc dùng fallback đã định nghĩa.
6. Nếu vẫn không thể xử lý trong deadline, từ chối sớm với mã lỗi phù hợp.
7. Ghi nhận số liệu và tín hiệu quá tải để điều chỉnh admission control.

~~~mermaid
flowchart TD
    A["Request đến"] --> B["Xác thực, phân loại và kiểm tra deadline"]
    B --> C{"Còn năng lực tiếp nhận?"}
    C -->|Có| D["Xếp vào hàng đợi ưu tiên có giới hạn"]
    D --> E["Xử lý chức năng cốt lõi"]
    C -->|Không| F{"Có fallback an toàn?"}
    F -->|Có| G["Giảm chức năng hoặc dùng dữ liệu cache"]
    G --> H{"Còn đủ thời gian và năng lực?"}
    H -->|Có| I["Trả kết quả rút gọn"]
    H -->|Không| J["Từ chối sớm"]
    F -->|Không| J
    J --> K["429 / 503 hoặc mã lỗi RPC phù hợp"]
    E --> L["Ghi nhận kết quả và metrics"]
    I --> L
    K --> M["Client backoff theo hướng dẫn"]
~~~

Ví dụ, một API tra cứu đơn hàng có thể ưu tiên truy vấn trạng thái giao dịch và bỏ phần gợi ý sản phẩm. Nếu số slot xử lý vẫn đầy, API từ chối yêu cầu mới bằng phản hồi tạm thời thay vì giữ request trong hàng đợi vô hạn. Client có thể thử lại sau thời gian được hướng dẫn, với giới hạn retry và deadline của chính nó.

## 8. Đo lường và vận hành chế độ quá tải

Chính sách quá tải chỉ hiệu quả nếu nhóm vận hành biết khi nào hệ thống bước vào trạng thái suy giảm, yêu cầu nào bị từ chối và chức năng nào đang bị tắt.

Các chỉ số hữu ích gồm:

| Chỉ số | Điều cần quan sát | Tín hiệu cảnh báo |
|---|---|---|
| Request rate | Số yêu cầu đến và được xử lý mỗi giây | Tốc độ đến cao hơn tốc độ hoàn tất trong thời gian kéo dài |
| Queue depth | Số phần tử đang chờ | Hàng đợi tăng liên tục hoặc chạm giới hạn |
| Queue age | Tuổi của yêu cầu chờ lâu nhất hoặc phân vị thời gian chờ | Công việc gần hết deadline trước khi bắt đầu xử lý |
| In-flight requests | Số yêu cầu đang xử lý | Đạt giới hạn đồng thời trong thời gian dài |
| Latency percentiles | p50, p95, p99 | Độ trễ đuôi tăng mạnh |
| Rejection rate | Tỷ lệ request bị từ chối | Tăng đột ngột hoặc tập trung ở một tenant |
| Retry rate | Tỷ lệ request phát sinh do retry | Retry chiếm tỷ lệ lớn trong tổng lưu lượng |
| Dependency health | Độ trễ, lỗi và trạng thái circuit breaker | Dịch vụ phụ thuộc gây tắc nghẽn |
| Degradation state | Tính năng đang bị tắt hoặc dùng fallback | Chế độ suy giảm kéo dài hoặc không tự phục hồi |

Không nên chỉ theo dõi CPU. Một dịch vụ có thể bị quá tải do cạn kết nối cơ sở dữ liệu hoặc hàng đợi dù CPU vẫn thấp. Cần quan sát tài nguyên thực sự giới hạn throughput và latency.

### Ngưỡng và hysteresis

Nếu bật/tắt chế độ suy giảm ngay tại một ngưỡng duy nhất, hệ thống có thể dao động liên tục khi tải lên xuống quanh ngưỡng. **Hysteresis** dùng ngưỡng bật và ngưỡng tắt khác nhau, hoặc yêu cầu trạng thái ổn định trong một khoảng thời gian.

Ví dụ:

- Bật chế độ giảm chức năng khi hàng đợi vượt 800 yêu cầu trong 30 giây.
- Chỉ tắt chế độ khi hàng đợi giảm dưới 300 và độ trễ p95 ổn định trong một khoảng thời gian.

Các giá trị cụ thể phải được xác định bằng kiểm thử tải và đặc điểm dịch vụ. Cần có cả cơ chế tự động lẫn khả năng điều khiển vận hành có kiểm soát.

### Kiểm thử khả năng chịu quá tải

Trước khi đưa chính sách vào production, nên kiểm thử:

- Tải tăng đột ngột (spike) và tải cao kéo dài.
- Một tenant gửi phần lớn lưu lượng.
- Dịch vụ phụ thuộc phản hồi chậm hoặc ngừng phản hồi.
- Hàng đợi đạt giới hạn và producer không hỗ trợ backpressure.
- Retry đồng loạt sau một lần mất kết nối.
- Công việc ưu tiên thấp chờ lâu trong lúc ưu tiên cao liên tục đến.
- Hệ thống phục hồi sau khi tải giảm, tránh tạo một đợt retry hoặc backlog mới.

Kết quả kiểm thử cần trả lời: phần chức năng cốt lõi còn hoạt động không, hệ thống từ chối ở đâu, hàng đợi có bị tăng vô hạn không, client có retry đúng cách không và chế độ suy giảm có được tắt an toàn sau khi phục hồi không.

## 9. Nguyên tắc thiết kế

Một thiết kế chịu quá tải tốt thường tuân theo các nguyên tắc sau:

- **Xác định chức năng cốt lõi trước khi có sự cố:** ghi rõ chức năng nào có thể tắt, trì hoãn hoặc dùng dữ liệu gần nhất.
- **Giới hạn mọi hàng đợi và tài nguyên đồng thời:** gồm số phần tử, số byte, số kết nối, số worker và thời gian chờ.
- **Từ chối sớm:** không giữ yêu cầu khi deadline đã hết hoặc hệ thống không có khả năng xử lý.
- **Ưu tiên theo giá trị nghiệp vụ:** không để công việc tùy chọn chiếm tài nguyên dành cho giao dịch thiết yếu.
- **Bảo vệ công bằng:** giới hạn theo tenant và dùng chính sách chống starvation.
- **Kết hợp backpressure với load shedding:** giảm tốc nguồn gửi khi có thể và từ chối phần tải không thể tiếp nhận.
- **Kiểm soát retry:** dùng backoff, jitter, retry budget, deadline và idempotency.
- **Fallback phải an toàn:** dữ liệu cũ, kết quả rút gọn hoặc thao tác trì hoãn phải phù hợp ngữ nghĩa nghiệp vụ.
- **Đo lường theo từng lớp:** theo dõi queue, latency, rejection, retry và sức khỏe dịch vụ phụ thuộc.
- **Diễn tập phục hồi:** xác minh hệ thống trở lại chế độ đầy đủ mà không gây dao động hoặc xử lý trùng lặp.

Giảm chức năng giữ lại trải nghiệm quan trọng khi một phần hệ thống suy yếu. Từ chối tải bảo vệ tài nguyên bằng cách giới hạn lượng công việc được nhận. Ưu tiên phân bổ năng lực cho thao tác có giá trị cao, còn backpressure giúp điều tiết tốc độ từ nguồn gửi. Kết hợp các cơ chế này với deadline, retry có kiểm soát và quan sát vận hành giúp hệ thống duy trì trạng thái có thể phục hồi khi nhu cầu vượt quá năng lực.
