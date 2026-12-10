# Xác định hành trình người dùng và chức năng thiết yếu

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), việc đầu tiên là xác định người dùng đang cố hoàn thành việc gì và phần nào của hệ thống phải hoạt động để họ đạt được kết quả đó. Danh sách máy chủ, API hay dịch vụ riêng lẻ chưa cho biết đầy đủ mức độ ảnh hưởng khi có sự cố. Một dịch vụ có thể vẫn trả mã HTTP thành công nhưng người dùng không hoàn tất được giao dịch; ngược lại, một chức năng phụ có thể tạm ngừng mà hành trình chính vẫn tiếp tục được.

Bài học này hướng dẫn cách lập bản đồ hành trình, phân loại chức năng thiết yếu, nhận diện phụ thuộc và chuyển các rủi ro thành yêu cầu có thể kiểm chứng. Kết quả là cơ sở để thiết kế kiểm thử SLI/SLO, chạy tải dài hạn, fault injection, failover và xác minh khả năng khôi phục theo RTO/RPO.

Sau bài học, bạn có thể:

- Mô tả hành trình người dùng từ lúc bắt đầu đến khi đạt kết quả cuối cùng, kể cả các bước bất đồng bộ.
- Xác định chức năng thiết yếu, chức năng hỗ trợ và hành vi suy giảm được chấp nhận.
- Lần theo phụ thuộc nội bộ, bên ngoài và luồng dữ liệu của từng hành trình.
- Nhận diện rủi ro về lỗi phụ thuộc, quá tải, mất nhất quán, chuyển đổi dự phòng và khôi phục.
- Viết yêu cầu độ tin cậy gắn với SLI/SLO, RTO/RPO và bằng chứng kiểm thử.

## 1. Hành trình người dùng là đơn vị để đánh giá độ tin cậy

Hành trình người dùng (user journey) là chuỗi bước mà một người hoặc một hệ thống khách hàng thực hiện để đạt một mục tiêu có ý nghĩa. Hành trình bắt đầu bằng một tác nhân hoặc sự kiện, đi qua một hay nhiều chức năng, rồi kết thúc bằng một kết quả có thể xác minh.

Ví dụ, hành trình đặt hàng trực tuyến có thể gồm: xem sản phẩm, thêm vào giỏ, xác nhận địa chỉ, thanh toán, tạo đơn và nhận xác nhận. Với người dùng, mục tiêu là đặt được đơn hàng hợp lệ. Việc từng API trả về thành công chưa đủ chứng minh mục tiêu đã hoàn thành: hệ thống còn phải ghi nhận đơn, xử lý kết quả thanh toán và giữ trạng thái tồn kho nhất quán.

Khi lập hành trình, hãy ghi rõ:

1. **Tác nhân và điểm bắt đầu:** người dùng, ứng dụng di động, hệ thống tích hợp hoặc sự kiện lịch chạy; điều gì kích hoạt hành trình?
2. **Mục tiêu cuối:** kết quả nào khiến người dùng xem là hoàn tất? Kết quả đó được xác nhận ở đâu?
3. **Các bước và trạng thái:** người dùng thấy gì, hệ thống ghi nhận trạng thái nào, bước nào đồng bộ và bước nào xử lý nền?
4. **Điểm thất bại:** nếu một bước chậm, lỗi hoặc bị lặp, người dùng nhìn thấy điều gì và dữ liệu ở trạng thái nào?
5. **Đường thay thế:** người dùng có thể thử lại, lưu tạm, tiếp tục sau hay chuyển sang kênh khác không?

Không chỉ lập hành trình cho thao tác trên giao diện. Các công việc nền như gửi thông báo, đồng bộ dữ liệu, xử lý hàng đợi, đối soát thanh toán hoặc tạo báo cáo cũng có thể là một phần của mục tiêu người dùng. Nếu công việc nền chậm đến mức làm kết quả chính không còn hữu ích, nó cần được đưa vào phạm vi đánh giá.

## 2. Phân loại chức năng thiết yếu

Một chức năng thiết yếu là chức năng mà khi không hoạt động, hành trình quan trọng không thể hoàn thành hoặc gây hậu quả không thể chấp nhận được. Chức năng hỗ trợ có thể làm trải nghiệm kém thuận tiện, nhưng hành trình vẫn có thể hoàn tất trong một khoảng thời gian hoặc bằng một phương án thay thế đã được chấp thuận.

Không nên phân loại chỉ dựa trên tên dịch vụ hay mức độ phức tạp kỹ thuật. Hãy đánh giá từng chức năng theo các câu hỏi sau:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Tác động đến mục tiêu | Nếu chức năng dừng, người dùng còn hoàn tất được hành trình không? |
| Phạm vi ảnh hưởng | Bao nhiêu người dùng, giao dịch hoặc quy trình bị ảnh hưởng? |
| Hậu quả dữ liệu | Có nguy cơ mất, nhân đôi, sai lệch hoặc lộ dữ liệu không? |
| Hậu quả nghiệp vụ | Có gây thất thu, vi phạm cam kết, chậm vận hành hoặc ảnh hưởng an toàn không? |
| Khả năng thay thế | Có chế độ dự phòng hoặc cách làm thủ công được chấp thuận không? |
| Thời gian chịu đựng | Hành trình có thể gián đoạn bao lâu trước khi hậu quả trở nên nghiêm trọng? |

Có thể dùng ba nhóm để bắt đầu:

- **Thiết yếu:** phải hoạt động hoặc phải có phương án dự phòng đáp ứng yêu cầu. Ví dụ: xác thực giao dịch, ghi nhận đơn hàng, lưu trạng thái thanh toán.
- **Hỗ trợ quan trọng:** có thể suy giảm tạm thời nếu hệ thống thông báo rõ, bảo toàn dữ liệu và có thời hạn khôi phục. Ví dụ: cập nhật trạng thái đơn theo thời gian thực khi người dùng vẫn có thể tra cứu lại.
- **Không thiết yếu đối với hành trình đang xét:** có thể tắt hoặc trì hoãn mà không làm mất kết quả cốt lõi. Ví dụ: gợi ý sản phẩm hoặc gửi email quảng bá sau khi đơn đã được ghi nhận.

Phân loại phụ thuộc vào hành trình và cam kết sản phẩm. Cùng một chức năng có thể là thiết yếu trong hành trình này nhưng chỉ là hỗ trợ trong hành trình khác. Chẳng hạn, gửi thông báo có thể là chức năng phụ khi xác nhận đơn hàng, nhưng lại là chức năng thiết yếu trong hệ thống cảnh báo sự cố.

## 3. Lập bản đồ phụ thuộc và luồng dữ liệu

Sau khi xác định các bước, hãy nối mỗi bước với thành phần thực hiện nó. Ghi nhận cả phụ thuộc trực tiếp lẫn gián tiếp:

- **Phụ thuộc nội bộ:** API, cơ sở dữ liệu, bộ nhớ đệm, hàng đợi, dịch vụ xác thực, dịch vụ cấu hình.
- **Phụ thuộc bên ngoài:** cổng thanh toán, nhà cung cấp định danh, dịch vụ vận chuyển, nền tảng gửi tin.
- **Tài nguyên dùng chung:** CPU, bộ nhớ, kết nối cơ sở dữ liệu, dung lượng lưu trữ, băng thông và giới hạn kết nối.
- **Phụ thuộc dữ liệu:** bản ghi nào là nguồn sự thật, dữ liệu nào được sao chép, đồng bộ hoặc xử lý bất đồng bộ.

Sơ đồ đơn giản dưới đây minh họa hành trình đặt hàng. Mũi tên thể hiện quan hệ xử lý; các bước thanh toán và ghi đơn cần được kiểm tra cùng nhau để tránh trạng thái thanh toán thành công nhưng không có đơn hợp lệ.

**Luồng minh họa:** Người dùng xác nhận giỏ hàng → API đặt hàng → kiểm tra tồn kho và xử lý thanh toán → ghi nhận đơn hàng → hàng đợi xử lý sau đặt hàng → gửi thông báo. Từ bước ghi nhận đơn hàng, người dùng cũng có thể tra cứu trạng thái đơn.

Với mỗi phụ thuộc, hãy ghi ít nhất: chủ sở hữu, cách gọi, thời gian chờ, giới hạn tải, cơ chế thử lại, cách phát hiện lỗi, hành vi khi không khả dụng và cách phục hồi. Đặc biệt, xác định nơi dữ liệu được ghi trước, nơi có thể ghi trễ và cách xử lý khi cùng một yêu cầu được gửi nhiều lần.

Một bảng phụ thuộc hữu ích có thể có cấu trúc như sau:

| Bước hành trình | Thành phần/phụ thuộc | Dữ liệu hoặc kết quả | Khi phụ thuộc lỗi |
|---|---|---|---|
| Xác nhận giỏ | API đặt hàng | Yêu cầu tạo đơn | Báo lỗi rõ ràng, không tạo đơn một phần |
| Kiểm tra tồn kho | Dịch vụ tồn kho, cơ sở dữ liệu | Số lượng có thể bán | Không xác nhận vượt tồn kho; có thể yêu cầu thử lại |
| Thanh toán | Cổng thanh toán | Mã giao dịch, kết quả thanh toán | Truy vấn trạng thái trước khi gửi lại để tránh thu tiền hai lần |
| Ghi nhận đơn | Cơ sở dữ liệu đơn hàng | Mã đơn và trạng thái | Bảo toàn tính nhất quán giữa thanh toán và đơn |
| Thông báo | Hàng đợi, nhà cung cấp tin nhắn | Sự kiện thông báo | Có thể trì hoãn và gửi bù mà không làm mất đơn |

Sơ đồ cần phản ánh kiến trúc thực tế ở mức đủ để kiểm thử. Nếu chưa biết một phụ thuộc có tồn tại hay không, hãy xác minh với chủ sở hữu hệ thống trước khi đưa nó thành giả định trong kịch bản.

## 4. Chuyển hành trình thành yêu cầu độ tin cậy

Yêu cầu độ tin cậy phải mô tả kết quả người dùng cần, điều kiện đo và giới hạn chấp nhận được. Cụm từ như “hệ thống phải ổn định” hoặc “dịch vụ luôn sẵn sàng” không thể dùng trực tiếp làm tiêu chí kiểm thử.

### 4.1 Chọn SLI phù hợp

SLI (Service Level Indicator) là chỉ số đo chất lượng dịch vụ. Chọn chỉ số ở cấp hành trình và ở cấp thành phần khi cần chẩn đoán nguyên nhân.

| Khía cạnh | SLI có thể dùng | Cần làm rõ |
|---|---|---|
| Tính sẵn sàng | Tỷ lệ hành trình hoàn tất thành công | Định nghĩa thế nào là một lần thử hợp lệ và một lần thành công |
| Độ trễ | Thời gian từ lúc bắt đầu đến khi đạt kết quả | Dùng phân vị phù hợp, chẳng hạn p95 hoặc p99; không chỉ dùng trung bình |
| Tỷ lệ lỗi | Tỷ lệ yêu cầu hoặc giao dịch thất bại | Phân biệt lỗi do người dùng nhập sai với lỗi hệ thống |
| Tính toàn vẹn dữ liệu | Số giao dịch thiếu, trùng hoặc sai trạng thái | Đối soát giữa các hệ thống và khoảng thời gian hoàn tất đồng bộ |
| Độ mới dữ liệu | Độ trễ từ lúc phát sinh sự kiện đến khi dữ liệu có thể sử dụng | Xác định ngưỡng trễ chấp nhận được cho từng hành trình |

SLI ở cấp API có thể tốt trong khi SLI hành trình xấu. Ví dụ, API thanh toán trả lời nhanh nhưng hàng đợi ghi nhận đơn bị tắc khiến người dùng không thấy kết quả. Vì vậy, cần đo kết quả đầu cuối mà người dùng quan tâm.

### 4.2 Viết SLO có thể kiểm chứng

SLO (Service Level Objective) là mục tiêu cho SLI trong một cửa sổ thời gian xác định. Một SLO cần nêu rõ:

- hành trình hoặc nhóm người dùng được đo;
- công thức và nguồn dữ liệu của SLI;
- mục tiêu và cửa sổ đo;
- điều kiện loại trừ, nếu có;
- cách xử lý khi mục tiêu không đạt.

Ví dụ minh họa: “Trong mỗi cửa sổ 30 ngày, ít nhất 99,9% yêu cầu đặt hàng hợp lệ phải tạo được một mã đơn có thể tra cứu; 95% hành trình hoàn tất trong không quá 3 giây.” Đây chỉ là số liệu giả định để minh họa cách viết. Mục tiêu thực tế phải dựa trên nhu cầu nghiệp vụ, năng lực hệ thống và cam kết sản phẩm.

Đối với từng chức năng thiết yếu, hãy xác định cả yêu cầu khi hoạt động bình thường lẫn khi suy giảm. Ví dụ: nếu cổng thanh toán tạm thời không phản hồi, hệ thống phải giữ trạng thái giao dịch có thể đối soát, tránh gửi thanh toán lặp và cho phép tra cứu hoặc tiếp tục xử lý sau khi dịch vụ phục hồi.

### 4.3 Gắn thời gian phục hồi với hậu quả nghiệp vụ

RTO (Recovery Time Objective) là khoảng thời gian gián đoạn tối đa có thể chấp nhận trước khi dịch vụ phải được khôi phục. RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận, thường diễn đạt bằng khoảng thời gian dữ liệu có thể bị mất.

RTO/RPO cần được xác định theo hành trình và loại dữ liệu. Một chức năng tra cứu phụ có thể chấp nhận RTO dài hơn chức năng ghi nhận giao dịch. Dữ liệu giao dịch đã xác nhận có thể cần RPO gần bằng không, trong khi dữ liệu phân tích có thể chấp nhận tái tạo từ nguồn khác. Không áp một cặp RTO/RPO chung cho mọi thành phần mà không xét hậu quả.

## 5. Nhận diện rủi ro từ hành trình

Khi đã có hành trình, chức năng thiết yếu và bản đồ phụ thuộc, hãy xem xét điều gì xảy ra nếu mỗi bước hoạt động sai, chậm, mất kết nối hoặc phục hồi không đầy đủ. Những nhóm rủi ro thường gặp gồm:

| Nhóm rủi ro | Câu hỏi phân tích | Hướng kiểm thử |
|---|---|---|
| Lỗi phụ thuộc | Dịch vụ bên ngoài timeout, từ chối kết nối hoặc trả kết quả không hợp lệ thì hành trình ra sao? | Fault injection: timeout, lỗi kết nối, phản hồi lỗi, phản hồi chậm |
| Quá tải | Khi lưu lượng tăng đột biến, hàng đợi hoặc pool kết nối có cạn không? | Tăng tải theo bậc, tải đỉnh và tải kéo dài; theo dõi độ trễ và backlog |
| Lỗi dữ liệu | Thử lại hoặc xử lý song song có tạo bản ghi trùng hay trạng thái mâu thuẫn không? | Gửi lặp, đảo thứ tự sự kiện, gián đoạn giữa hai lần ghi và đối soát dữ liệu |
| Chuyển đổi dự phòng | Khi nút hoặc vùng chính mất, hệ thống chuyển sang bản dự phòng có giữ được chức năng cốt lõi không? | Chủ động kích hoạt failover và kiểm tra hành trình đầu cuối |
| Khôi phục | Sau khi dịch vụ trở lại, dữ liệu và tác vụ đang chờ có được xử lý đúng không? | Diễn tập phục hồi, đo RTO/RPO, kiểm tra đối soát và xử lý hàng đợi tồn |
| Suy giảm dài hạn | Chạy liên tục có làm rò rỉ bộ nhớ, tăng kết nối hoặc tích tụ tác vụ không? | Soak test và theo dõi xu hướng tài nguyên, lỗi, độ trễ |

Đối với mỗi rủi ro, ghi rõ nguyên nhân, bước bị ảnh hưởng, tác động đến người dùng, khả năng phát hiện, biện pháp giảm thiểu và bằng chứng cần thu. Có thể xếp mức ưu tiên theo mức độ ảnh hưởng và khả năng xảy ra. Thang điểm chỉ giúp sắp thứ tự xử lý; nó không thay thế phân tích hậu quả cụ thể.

## 6. Ví dụ: phân tích hành trình đặt hàng

Giả sử sản phẩm cần hỗ trợ hành trình đặt hàng trực tuyến. Bảng sau minh họa cách đi từ mục tiêu người dùng đến yêu cầu và kịch bản kiểm thử.

| Thành phần của hành trình | Phân loại | Yêu cầu độ tin cậy | Rủi ro cần kiểm chứng |
|---|---|---|---|
| Xác nhận giỏ hàng | Thiết yếu | Yêu cầu hợp lệ phải được tiếp nhận hoặc bị từ chối rõ ràng; không tạo đơn một phần | API chậm, gửi yêu cầu lặp, quá tải |
| Kiểm tra và giữ tồn kho | Thiết yếu | Không xác nhận số lượng vượt khả năng cung ứng; thao tác giữ hàng phải có thể đối soát | Cạnh tranh cập nhật, timeout, bản ghi tồn kho không nhất quán |
| Xử lý thanh toán | Thiết yếu | Kết quả thanh toán phải gắn với mã giao dịch duy nhất; trạng thái không rõ phải được truy vấn trước khi thử lại | Cổng thanh toán không phản hồi, phản hồi đến trễ hoặc trùng |
| Ghi nhận đơn | Thiết yếu | Đơn đã xác nhận phải có mã tra cứu và trạng thái nhất quán với thanh toán | Cơ sở dữ liệu lỗi sau khi thanh toán thành công, failover trong lúc ghi |
| Gửi thông báo | Hỗ trợ quan trọng | Thông báo có thể gửi trễ; sự cố gửi tin không được làm mất đơn | Nhà cung cấp tin nhắn lỗi, hàng đợi tăng kéo dài |
| Gợi ý sản phẩm | Không thiết yếu đối với việc hoàn tất đơn | Có thể tắt hoặc trả nội dung thay thế khi dịch vụ gợi ý lỗi | Dịch vụ gợi ý quá tải làm ảnh hưởng tài nguyên của luồng đặt hàng |

Từ bảng này, nhóm kiểm thử có thể xây dựng các tình huống cụ thể:

1. **Lỗi phụ thuộc thanh toán:** làm cổng thanh toán phản hồi chậm hoặc mất kết nối. Xác minh người dùng nhận được trạng thái có thể hiểu, hệ thống không thu tiền lặp và giao dịch chưa rõ kết quả được đối soát sau đó.
2. **Quá tải:** tăng dần số yêu cầu đặt hàng và giữ tải ổn định trong thời gian dài. Theo dõi tỷ lệ hoàn tất hành trình, p95/p99, số kết nối, độ sâu hàng đợi và tỷ lệ từ chối có kiểm soát.
3. **Tính nhất quán:** gửi cùng một yêu cầu nhiều lần, làm gián đoạn xử lý giữa bước thanh toán và ghi đơn, rồi khởi động lại worker. Đối chiếu số tiền, mã giao dịch, mã đơn, tồn kho và sự kiện trong hàng đợi.
4. **Failover:** chuyển cơ sở dữ liệu hoặc thành phần xử lý sang bản dự phòng trong lúc có giao dịch. Xác minh yêu cầu mới được xử lý, yêu cầu đang chạy có trạng thái xác định và dữ liệu không bị nhân đôi.
5. **Khôi phục:** phục hồi từ bản sao lưu hoặc cơ chế dự phòng đã thiết kế. Đo thời gian từ lúc bắt đầu sự cố đến khi hành trình hoạt động lại; xác định điểm dữ liệu mới nhất được khôi phục và đối chiếu với RPO.
6. **Chạy dài hạn:** duy trì tải đại diện cho một khoảng thời gian đủ dài để quan sát xu hướng. Kiểm tra bộ nhớ, CPU, kết nối, dung lượng đĩa, backlog, độ trễ và tỷ lệ lỗi có tăng dần hay không.

Một kịch bản chỉ được xem là đạt khi kiểm tra được kết quả nghiệp vụ. Ví dụ, “dịch vụ cơ sở dữ liệu đã khởi động lại” không chứng minh đơn hàng được phục hồi. Cần xác minh mã đơn có thể tra cứu, trạng thái thanh toán khớp, tồn kho được đối soát và các tác vụ nền còn thiếu đã được xử lý theo chính sách.

## 7. Ghi yêu cầu và rủi ro thành hồ sơ có thể kiểm thử

Mỗi hành trình quan trọng nên có một hồ sơ ngắn, có thể cập nhật khi sản phẩm hoặc kiến trúc thay đổi. Mẫu dưới đây giúp kết nối nhu cầu người dùng với bằng chứng kỹ thuật:

| Trường | Nội dung cần ghi |
|---|---|
| Tên hành trình | Tên mục tiêu người dùng cần hoàn thành |
| Tác nhân và điểm bắt đầu | Ai hoặc sự kiện nào khởi tạo hành trình |
| Điều kiện hoàn tất | Bằng chứng nghiệp vụ cho thấy mục tiêu đã đạt |
| Chức năng thiết yếu | Các chức năng không thể thiếu và lý do |
| Phụ thuộc | Dịch vụ, tài nguyên, nhà cung cấp và dữ liệu liên quan |
| SLI/SLO | Chỉ số, công thức, nguồn đo, mục tiêu và cửa sổ đo |
| RTO/RPO | Giới hạn phục hồi và mất dữ liệu có thể chấp nhận |
| Rủi ro | Nguyên nhân, tác động, khả năng phát hiện và mức ưu tiên |
| Kịch bản kiểm thử | Điều kiện lỗi/tải, bước thực hiện và kết quả mong đợi |
| Bằng chứng | Dashboard, log, trace, mã giao dịch và kết quả đối soát |

Yêu cầu nên dùng câu có thể xác minh. Ví dụ:

> Khi dịch vụ thông báo không khả dụng, hành trình đặt hàng vẫn phải tạo và tra cứu được đơn hợp lệ. Sự kiện thông báo phải được lưu để xử lý lại sau khi dịch vụ phục hồi; không được tạo thêm đơn hoặc thay đổi kết quả thanh toán.

Từ yêu cầu này, có thể tạo kịch bản làm nhà cung cấp thông báo ngừng phản hồi, duy trì tải đặt hàng, sau đó khôi phục nhà cung cấp và xác minh hàng đợi được xử lý hết trong giới hạn đã thống nhất. Bằng chứng gồm tỷ lệ hoàn tất đặt hàng, số sự kiện chờ, số sự kiện gửi thành công, mã đơn và log xử lý lại.

## 8. Thu thập bằng chứng và tiêu chí hoàn tất

Một cuộc kiểm thử độ tin cậy cần cho phép người khác tái dựng điều đã xảy ra. Với mỗi lần chạy, hãy lưu:

- phiên bản ứng dụng, cấu hình, môi trường và thời điểm bắt đầu/kết thúc;
- hành trình, dữ liệu thử, tải nền và điều kiện lỗi đã kích hoạt;
- SLI trước, trong và sau sự cố; kết quả so với SLO;
- log, metric, trace có mã tương quan để nối các bước của cùng một giao dịch;
- trạng thái dữ liệu trước và sau kiểm thử, kết quả đối soát và các bản ghi sai lệch;
- thời điểm phát hiện, bắt đầu phục hồi, hành trình hoạt động lại và điểm dữ liệu được phục hồi để tính RTO/RPO;
- lỗi còn tồn tại, giới hạn phép thử và hành động khắc phục.

Trước khi kết thúc phân tích một hành trình, hãy tự kiểm tra:

- [ ] Mục tiêu người dùng và điều kiện hoàn tất đã được mô tả rõ.
- [ ] Chức năng thiết yếu và chức năng có thể suy giảm đã được phân loại cùng lý do.
- [ ] Phụ thuộc đồng bộ, bất đồng bộ, bên ngoài và tài nguyên dùng chung đã được ghi nhận.
- [ ] SLI/SLO đo được kết quả đầu cuối, có công thức và cửa sổ đo.
- [ ] Rủi ro lỗi phụ thuộc, quá tải, tính nhất quán, failover và khôi phục có kịch bản kiểm chứng.
- [ ] RTO/RPO gắn với hậu quả nghiệp vụ và có cách đo bằng dữ liệu thực tế.
- [ ] Bằng chứng đủ để xác nhận hành trình và dữ liệu đã phục hồi đúng.

## 9. Những sai lầm thường gặp

- **Chỉ đo trạng thái máy chủ hoặc API:** hệ thống có thể “xanh” nhưng người dùng vẫn không hoàn thành hành trình. Hãy đo cả kết quả đầu cuối.
- **Coi mọi chức năng quan trọng như nhau:** cách phân loại này khiến nhóm kiểm thử bỏ sót luồng cốt lõi hoặc dành quá nhiều nguồn lực cho chức năng ít ảnh hưởng. Hãy gắn mức thiết yếu với hậu quả cụ thể.
- **Bỏ qua xử lý nền:** yêu cầu có thể được tiếp nhận nhưng không bao giờ hoàn tất. Hãy theo dõi tuổi hàng đợi, số tác vụ tồn và thời gian xử lý đến kết quả cuối.
- **Thử lại vô hạn:** retry dồn dập có thể làm dịch vụ phụ thuộc quá tải nặng hơn. Cần kiểm tra giới hạn thử lại, backoff, timeout và cơ chế ngắt mạch nếu kiến trúc sử dụng.
- **Chỉ xác nhận dịch vụ đã hoạt động lại:** tiến trình có thể chạy nhưng dữ liệu vẫn thiếu hoặc mâu thuẫn. Hãy kiểm tra trạng thái nghiệp vụ, đối soát dữ liệu và tác vụ tồn.
- **Đặt SLO hoặc RTO/RPO theo cảm tính:** mục tiêu không phản ánh nhu cầu thực tế sẽ tạo tiêu chí kiểm thử sai. Hãy thống nhất với chủ sở hữu sản phẩm và dữ liệu về hậu quả có thể chấp nhận.

## Kết luận

Hành trình người dùng cho biết hệ thống cần bảo vệ kết quả nào; việc phân loại chức năng thiết yếu cho biết phần nào phải tiếp tục hoạt động hoặc có phương án dự phòng; bản đồ phụ thuộc cho biết sự cố có thể lan truyền qua đâu. Khi ba phần này được liên kết với SLI/SLO, rủi ro và RTO/RPO, nhóm có thể thiết kế kiểm thử độ tin cậy sát thực tế và xác minh phục hồi bằng bằng chứng nghiệp vụ lẫn kỹ thuật.
