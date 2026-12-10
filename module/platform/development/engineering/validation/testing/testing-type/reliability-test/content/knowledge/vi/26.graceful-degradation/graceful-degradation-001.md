# Phân biệt phục vụ hạn chế với mất toàn bộ dịch vụ

Khi một phụ thuộc gặp sự cố hoặc hệ thống bị quá tải, dịch vụ có thể vẫn thực hiện được một phần công việc. Ví dụ, trang sản phẩm vẫn hiển thị dữ liệu đã lưu trong cache dù chức năng tìm kiếm trực tiếp đang lỗi; người dùng vẫn xem được đơn hàng nhưng chưa thể thanh toán; hoặc API vẫn nhận yêu cầu và xếp vào hàng đợi trong khi xử lý nền tạm chậm. Đây là các dạng phục vụ hạn chế (degraded service). Chúng khác với mất toàn bộ dịch vụ (complete service outage), khi người dùng không thể hoàn thành bất kỳ chức năng thiết yếu nào trong phạm vi được cam kết.

Phân biệt hai trạng thái này là trọng tâm của kiểm thử độ tin cậy. Một dịch vụ trả HTTP 200 chưa chắc đang phục vụ tốt: phản hồi có thể thiếu dữ liệu quan trọng, dữ liệu quá cũ, thao tác ghi chưa được lưu hoặc một luồng nghiệp vụ bị kẹt. Ngược lại, một endpoint trả lỗi có thể chỉ biểu thị một chức năng phụ đang tạm ngừng trong khi các hành trình cốt lõi vẫn hoạt động. Cần đánh giá từ góc nhìn người dùng và kết quả nghiệp vụ, không chỉ từ trạng thái tiến trình hay mã HTTP.

Bài học này trình bày cách xác định chức năng cốt lõi, mô tả các mức phục vụ, thiết kế cơ chế suy giảm có kiểm soát và kiểm thử ranh giới giữa phục vụ hạn chế với outage. Mục tiêu là chứng minh hệ thống duy trì được những khả năng quan trọng trong giới hạn an toàn, thông báo đúng trạng thái cho người dùng và phục hồi đầy đủ khi điều kiện lỗi được loại bỏ.

## 1. Phân biệt ba khái niệm: khỏe, suy giảm và outage

**Phục vụ bình thường (normal service)** nghĩa là các hành trình và chức năng trong phạm vi cam kết đáp ứng tiêu chí SLI/SLO đã xác định.

**Phục vụ suy giảm (degraded service)** nghĩa là một hoặc nhiều chức năng bị giới hạn, chậm, tạm hoãn hoặc thay thế bằng phương án dự phòng, nhưng ít nhất một tập chức năng cốt lõi vẫn hoàn thành đúng hợp đồng. Mức suy giảm phải được mô tả rõ: chức năng nào còn hoạt động, chức năng nào bị hạn chế, dữ liệu có thể cũ đến đâu, thao tác nào bị từ chối và điều kiện phục hồi là gì.

**Mất dịch vụ (service outage)** nghĩa là một hoặc nhiều hành trình thiết yếu không thể hoàn tất theo tiêu chí đã cam kết. Outage có thể ảnh hưởng toàn hệ thống hoặc chỉ một chức năng, tenant, vùng, nhóm người dùng hay phụ thuộc. Vì vậy, cần phân biệt outage toàn phần với outage một phần (partial outage).

| Trạng thái | Hành vi quan sát từ người dùng | Cách đánh giá |
|---|---|---|
| Bình thường | Các chức năng cốt lõi và phụ trợ đáp ứng cam kết | SLI/SLO trong ngưỡng |
| Suy giảm có kiểm soát | Một số chức năng phụ bị tắt, dữ liệu có thể cũ trong giới hạn hoặc thao tác chuyển sang xử lý bất đồng bộ; chức năng cốt lõi vẫn đúng | SLI riêng của chức năng cốt lõi đạt; mức suy giảm được công bố và giới hạn |
| Outage một phần | Một hành trình hoặc phân khúc người dùng không thể hoàn tất | SLI của hành trình bị ảnh hưởng không đạt |
| Outage toàn phần | Không có hành trình thiết yếu nào hoàn tất được trong phạm vi dịch vụ | SLI của các hành trình cốt lõi không đạt |

Các trạng thái này không nên được xác định chỉ bằng một health check. Một tiến trình có thể còn sống nhưng mọi thao tác ghi đều thất bại. Một API gateway có thể trả lời bình thường trong khi dịch vụ phía sau không xử lý được yêu cầu. Một chức năng tìm kiếm có thể lỗi nhưng người dùng vẫn xem và mua sản phẩm qua danh mục đã tải trước. Phải kiểm tra luồng nghiệp vụ đầu cuối để biết dịch vụ thực sự đang cung cấp điều gì.

## 2. Bắt đầu từ hành trình và chức năng thiết yếu

Trước khi thiết kế degradation, hãy liệt kê các hành trình người dùng và xác định mức độ quan trọng của từng hành trình. Phân loại nên dựa trên mục tiêu dịch vụ, tác động nghiệp vụ, nghĩa vụ dữ liệu và kỳ vọng người dùng.

Ví dụ với một nền tảng bán hàng:

| Hành trình | Mức quan trọng | Kết quả tối thiểu cần duy trì |
|---|---|---|
| Đăng nhập và xác thực | Cốt lõi | Xác minh danh tính và quyền truy cập đúng |
| Xem thông tin sản phẩm | Cốt lõi | Hiển thị thông tin đủ mới và có nguồn rõ ràng |
| Tạo đơn hàng | Cốt lõi | Không tạo đơn trùng; xác nhận trạng thái chính xác |
| Thanh toán | Cốt lõi | Không báo đã thanh toán khi nhà cung cấp chưa xác nhận |
| Gợi ý sản phẩm | Phụ trợ | Có thể ẩn hoặc thay bằng danh sách phổ biến |
| Tìm kiếm nâng cao | Quan trọng nhưng có phương án thay thế | Có thể chuyển sang tìm kiếm cơ bản hoặc duyệt danh mục |
| Email tiếp thị | Phụ trợ | Có thể xếp hàng gửi sau |
| Dashboard phân tích | Phụ trợ | Có thể chậm cập nhật trong giới hạn công bố |

Mức quan trọng không phải thuộc tính cố định của một thành phần. Cùng một dịch vụ phụ thuộc có thể là tùy chọn với trang xem sản phẩm nhưng lại thiết yếu với luồng thanh toán. Cần đánh giá theo hành trình và tác động của việc thiếu kết quả.

Với mỗi hành trình, ghi:

- Người dùng bắt đầu từ đâu và cần đạt kết quả nào.
- Các thành phần và phụ thuộc tham gia.
- Kết quả nào là bắt buộc để xem là thành công.
- Có thể bỏ qua, trì hoãn hoặc thay thế bước nào.
- Dữ liệu nào được phép cũ và giới hạn tuổi dữ liệu.
- Thao tác nào không được xác nhận thành công nếu chưa có bằng chứng.
- Phản hồi nào giúp người dùng hiểu họ có thể tiếp tục, thử lại hay cần chờ.

Đừng gọi một luồng là vẫn hoạt động nếu nó chỉ trả về trang giao diện nhưng không thể hoàn tất hành động mà người dùng cần. Ví dụ, màn hình đặt hàng tải được nhưng không thể xác nhận tồn kho hoặc lưu đơn thì hành trình tạo đơn chưa thành công.

## 3. Xác định mức phục vụ và hợp đồng suy giảm

Một mô hình hữu ích là định nghĩa các mức phục vụ (service modes) trước khi viết test. Ví dụ:

- **NORMAL:** mọi chức năng trong cam kết hoạt động bình thường.
- **DEGRADED:** một số chức năng phụ bị tắt hoặc thay thế; chức năng cốt lõi vẫn hoạt động.
- **READ_ONLY:** cho phép đọc dữ liệu đủ tin cậy nhưng từ chối ghi.
- **ASYNC_ACCEPTED:** tiếp nhận công việc vào hàng đợi bền vững và trả mã theo dõi; chưa tuyên bố công việc đã hoàn tất.
- **LIMITED_CAPACITY:** giới hạn tốc độ hoặc số người dùng để bảo vệ các luồng ưu tiên.
- **UNAVAILABLE:** không thể hoàn thành chức năng cốt lõi an toàn.
- **RECOVERING:** phụ thuộc đã trở lại nhưng hệ thống đang đồng bộ dữ liệu, làm ấm cache hoặc tăng tải dần.

Không phải dịch vụ nào cũng cần tất cả các mode. Chỉ tạo mode khi có hành vi và tiêu chí kiểm chứng cụ thể. Mỗi mode cần mô tả:

1. Điều kiện kích hoạt.
2. Chức năng được giữ lại.
3. Chức năng bị giới hạn hoặc tắt.
4. Cách phản hồi với người dùng và client.
5. Quy tắc dữ liệu và tính nhất quán.
6. Điều kiện thoát mode.
7. Metric và event để chứng minh mode đã được kích hoạt.

Ví dụ hợp đồng suy giảm cho chức năng xem sản phẩm có thể quy định: khi search service không khả dụng, trang dùng cache gần nhất nếu tuổi dữ liệu dưới 10 phút; hiển thị thời điểm cập nhật; vô hiệu hóa bộ lọc phụ thuộc search; không dùng cache đó để xác nhận giá hoặc tồn kho trước khi đặt hàng. Nhờ vậy, người dùng vẫn xem được nội dung nhưng các quyết định quan trọng vẫn được xác minh qua nguồn dữ liệu có thẩm quyền.

Hợp đồng suy giảm phải được thể hiện ở cả API và giao diện. API nên trả trạng thái, metadata hoặc mã lỗi đủ rõ để client biết kết quả là dữ liệu dự phòng, thao tác đang chờ hay chức năng không khả dụng. Giao diện không nên trình bày dữ liệu cũ như dữ liệu trực tiếp hoặc thông báo thành công cho một công việc chỉ mới được tiếp nhận.

## 4. Chọn chức năng nào được giữ lại và chức năng nào được hy sinh

Khi tài nguyên hoặc phụ thuộc suy giảm, hệ thống thường phải ưu tiên một số công việc. Có thể dùng phân loại theo mức độ quan trọng:

- **Critical:** chức năng cần thiết để bảo toàn dữ liệu, bảo mật, giao dịch hoặc mục tiêu dịch vụ cốt lõi.
- **Important:** chức năng có giá trị cao nhưng có thể tạm giới hạn hoặc thay thế.
- **Optional:** chức năng có thể tắt tạm thời mà không làm hỏng hành trình cốt lõi.

Ví dụ:

| Thành phần hoặc tính năng | Ưu tiên | Hành vi suy giảm có thể chọn |
|---|---|---|
| Xác thực và kiểm tra quyền | Critical | Fail closed nếu không thể xác minh quyền |
| Ghi sổ giao dịch | Critical | Từ chối ghi nếu không thể bảo đảm tính đúng đắn |
| Hiển thị trang sản phẩm | Important | Dùng cache trong giới hạn tuổi dữ liệu |
| Gợi ý cá nhân hóa | Optional | Tắt hoặc dùng danh sách mặc định |
| Báo cáo phân tích | Optional | Trì hoãn xử lý hoặc giảm tần suất cập nhật |
| Gửi email thông báo | Important/Optional tùy nghiệp vụ | Xếp hàng nếu hàng đợi bền vững còn khả dụng |
| Tìm kiếm nâng cao | Important | Chuyển sang tìm kiếm cơ bản hoặc duyệt danh mục |

Không được hy sinh tính đúng đắn, quyền riêng tư hoặc kiểm soát truy cập để giữ một chỉ số availability đẹp. Ví dụ, nếu dịch vụ xác thực không thể xác minh quyền, trả dữ liệu nhạy cảm từ cache công khai là một degradation không an toàn. Với thao tác ghi tài chính, từ chối tạm thời có thể tốt hơn việc chấp nhận giao dịch nhưng không thể xác định kết quả.

Một chính sách tốt ghi rõ thứ tự hy sinh: tắt tính năng tùy chọn trước, giới hạn công việc quan trọng tiếp theo, bảo vệ các chức năng critical và chuyển sang unavailable nếu không còn cách thực hiện an toàn. Cần có ngưỡng dừng để tránh hệ thống tiếp tục phục vụ theo cách tạo dữ liệu sai.

## 5. Những cơ chế graceful degradation thường gặp

### Tắt hoặc giảm tính năng phụ (feature shedding)

Khi một phụ thuộc tùy chọn gặp lỗi, hệ thống có thể tắt chức năng phụ thuộc đó. Ví dụ, bỏ gợi ý cá nhân hóa nhưng vẫn hiển thị danh mục sản phẩm. Việc tắt cần có tín hiệu rõ và không làm ảnh hưởng chức năng cốt lõi.

### Dùng cache hoặc snapshot có giới hạn tuổi

Cache giúp phục vụ đọc khi nguồn dữ liệu tạm thời không sẵn sàng. Cần xác định thời gian sống (TTL), tuổi tối đa cho từng loại dữ liệu, cách đánh dấu dữ liệu cũ và điều kiện không được dùng cache. Giá, tồn kho, quyền truy cập và trạng thái thanh toán có thể cần kiểm tra từ nguồn có thẩm quyền trước khi xác nhận giao dịch.

### Chuyển sang read-only

Khi không thể bảo đảm ghi bền vững hoặc nhất quán, dịch vụ có thể cho phép đọc và từ chối ghi. Read-only chỉ hữu ích nếu dữ liệu đọc còn đáng tin và quyền truy cập vẫn được kiểm tra. API cần phân biệt rõ lỗi tạm thời với trạng thái chỉ đọc có chủ đích.

### Tiếp nhận bất đồng bộ

Nếu xử lý trực tiếp chậm nhưng có thể lưu công việc an toàn, dịch vụ có thể ghi yêu cầu vào hàng đợi bền vững rồi trả mã theo dõi. Phản hồi phải thể hiện trạng thái ACCEPTED hoặc PENDING; chỉ khi worker hoàn tất mới chuyển thành COMPLETED. Cần có idempotency key, giới hạn queue, dead-letter handling và quy trình xử lý backlog.

### Giới hạn tải và ưu tiên yêu cầu

Admission control, rate limiting và quota giúp giữ năng lực cho luồng quan trọng. Có thể giới hạn người dùng, tenant hoặc loại giao dịch ít quan trọng hơn trong lúc quá tải. Chính sách phải công bằng, dễ quan sát và không cho phép một nhóm yêu cầu chiếm toàn bộ tài nguyên.

### Giảm độ chi tiết hoặc độ mới

Một số kết quả có thể được cung cấp ở độ chính xác hoặc độ mới thấp hơn, ví dụ dashboard cập nhật mỗi 5 phút thay vì gần thời gian thực. Chỉ áp dụng khi nghiệp vụ cho phép và giao diện công bố rõ giới hạn. Không áp dụng với dữ liệu mà sai lệch nhỏ cũng gây hậu quả lớn.

### Fallback có kiểm soát

Fallback có thể dùng dữ liệu mặc định, cache, một nhà cung cấp thay thế hoặc phản hồi tạm thời. Fallback phải được kiểm thử như một đường xử lý thực sự: nó có thể hỏng, quá tải hoặc trả dữ liệu sai. Không nên tạo fallback gọi lại chính phụ thuộc đang lỗi qua một đường khác.

## 6. Khi nào phục vụ hạn chế vẫn được tính là thành công?

Câu trả lời phải đến từ hợp đồng của từng hành trình và SLI, không phải từ mong muốn báo cáo. Một hành trình có thể được tính thành công trong degraded mode nếu kết quả tối thiểu vẫn đáp ứng cam kết đã định. Ví dụ, trang đọc chấp nhận dữ liệu cũ tối đa 5 phút có thể thành công khi cache 2 phút tuổi. Nhưng một giao dịch chuyển tiền không thể được xem là thành công nếu API chỉ nhận yêu cầu vào queue mà chưa ghi nhận giao dịch theo hợp đồng.

Nên phân biệt các kết quả:

- **Completed:** công việc đã hoàn tất và có bằng chứng kết quả.
- **Accepted/Pending:** công việc đã được tiếp nhận bền vững nhưng chưa hoàn tất.
- **Partially completed:** một số bước hoàn tất, các bước khác còn chờ hoặc cần bù trừ.
- **Rejected safely:** yêu cầu bị từ chối trước khi tạo tác động không thể đảo ngược.
- **Failed:** công việc không đạt kết quả theo hợp đồng.
- **Unknown:** không xác định được kết quả do mất phản hồi hoặc mất khả năng quan sát.

Không gộp Accepted vào Completed nếu SLO đo giao dịch hoàn tất. Có thể có SLI riêng cho tỷ lệ tiếp nhận thành công và tỷ lệ hoàn tất đúng hạn. Điều này đặc biệt quan trọng với xử lý bất đồng bộ.

Ví dụ, một API gửi yêu cầu xuất báo cáo có thể trả 202 và job ID khi hàng đợi còn hoạt động. Đây là thành công của bước tiếp nhận, không phải thành công của việc tạo báo cáo. SLI tiếp nhận và SLI hoàn tất cần được đo riêng, cùng với tuổi backlog và tỷ lệ job thất bại.

## 7. Đo mức suy giảm bằng SLI/SLO theo hành trình

Một SLI tổng hợp có thể che khuất outage một phần. Nếu 99% endpoint trả lời nhưng endpoint thanh toán quan trọng thất bại hoàn toàn, availability tổng hợp có thể trông tốt trong khi hành trình có giá trị cao bị gián đoạn.

Nên xây dựng SLI riêng cho từng hành trình quan trọng:

| Hành trình | SLI phù hợp | Lưu ý khi degraded |
|---|---|---|
| Xem nội dung | Tỷ lệ yêu cầu trả nội dung hợp lệ trong giới hạn latency và tuổi dữ liệu | Cache chỉ được tính đạt khi tuổi dữ liệu dưới ngưỡng |
| Tìm kiếm | Tỷ lệ truy vấn trả kết quả hợp lệ | Tìm kiếm cơ bản có thể là mode thay thế nếu hợp đồng cho phép |
| Tạo đơn | Tỷ lệ đơn đạt trạng thái đã commit đúng một lần | ACCEPTED vào queue chưa đồng nghĩa đơn đã tạo |
| Thanh toán | Tỷ lệ giao dịch có kết quả xác nhận rõ ràng và đúng | Unknown cần được đối soát, không coi là success |
| Gửi thông báo | Tỷ lệ thông báo được tiếp nhận và hoàn tất trong thời hạn | Có thể có SLI tiếp nhận và SLI gửi thành công riêng |

Với mỗi SLI, ghi mẫu số, phạm vi, cửa sổ thời gian, cách loại yêu cầu không hợp lệ và cách phân loại degraded result. Nếu có nhiều mức dịch vụ, hãy theo dõi cả:

- Tỷ lệ thời gian ở NORMAL, DEGRADED, READ_ONLY và UNAVAILABLE.
- Tỷ lệ yêu cầu được phục vụ ở từng mode.
- Tỷ lệ hành trình cốt lõi hoàn tất đúng.
- Tỷ lệ chức năng phụ bị tắt hoặc fallback được sử dụng.
- Tuổi dữ liệu cache, backlog và thời gian xử lý bù.
- Số người dùng hoặc tenant bị ảnh hưởng.

Một SLO có thể cho phép một khoảng suy giảm ngắn, nhưng không nên dùng ngân sách lỗi để hợp thức hóa dữ liệu sai hoặc vi phạm bảo mật. Các bất biến an toàn vẫn là điều kiện bắt buộc.

## 8. Thiết kế chuyển trạng thái và tránh dao động

Chuyển mode liên tục giữa NORMAL và DEGRADED có thể khiến người dùng thấy hành vi thất thường, cache liên tục bị làm mới hoặc tính năng bật/tắt quá nhanh. Hiện tượng chuyển qua lại thường được gọi là flapping.

Một state machine đơn giản:

~~~text
NORMAL
  | điều kiện suy giảm vượt ngưỡng
  v
DEGRADED
  | phụ thuộc phục hồi và probe đạt
  v
RECOVERING
  | đồng bộ, backlog và SLI đạt
  v
NORMAL

DEGRADED
  | chức năng cốt lõi không còn an toàn
  v
UNAVAILABLE
  | điều kiện phục hồi được xác nhận
  v
RECOVERING
~~~

Cần định nghĩa riêng ngưỡng vào và ngưỡng thoát mode. Ví dụ, vào DEGRADED khi lỗi phụ thuộc vượt 40% trong cửa sổ quan sát đủ mẫu; chỉ thoát khi tỷ lệ lỗi thấp hơn 5% trong một cửa sổ dài hơn và các probe đạt. Khoảng cách giữa hai ngưỡng tạo hysteresis, giúp tránh flapping.

Các điều kiện chuyển trạng thái nên gồm:
- Ngưỡng lỗi hoặc slow-call rate.
- Số mẫu tối thiểu và cửa sổ quan sát.
- Health probe độc lập.
- Tuổi cache hoặc độ trễ replication.
- Queue depth và tuổi backlog.
- Tài nguyên còn lại.
- Trạng thái các phụ thuộc critical.
- Kết quả xác minh nghiệp vụ.

Không nên chuyển NORMAL chỉ vì một health endpoint trả thành công. Hãy xác minh các chức năng cốt lõi đã hoạt động, dữ liệu đã hội tụ và backlog đã được xử lý trong giới hạn.

## 9. Kiểm thử khi một phụ thuộc tùy chọn bị lỗi

Đây là tình huống phù hợp để chứng minh graceful degradation. Ví dụ, dịch vụ gợi ý sản phẩm ngừng hoạt động nhưng danh mục và giỏ hàng vẫn khỏe.

Kịch bản:
1. Chạy các hành trình xem sản phẩm, thêm vào giỏ và thanh toán ở tải đại diện.
2. Ghi baseline của SLI theo từng hành trình.
3. Tiêm lỗi vào recommendation service.
4. Xác minh recommendation bị tắt hoặc chuyển sang danh sách mặc định.
5. Tiếp tục các hành trình cốt lõi và đo latency, tỷ lệ hoàn tất.
6. Xác minh không có request retry vô hạn tới recommendation.
7. Gỡ lỗi, kiểm tra tính năng chỉ bật lại sau khi probe đạt.
8. Xác minh dữ liệu hoặc cache được làm mới đúng cách.

Điều kiện đạt:
- Chức năng gợi ý được thể hiện là không khả dụng hoặc đang dùng phương án thay thế.
- Xem sản phẩm, giỏ hàng và thanh toán vẫn đáp ứng SLO.
- Lỗi của recommendation không làm cạn thread hoặc connection pool của các chức năng khác.
- Không có dữ liệu giả được trình bày như gợi ý cá nhân hóa thật.
- Sau phục hồi, chức năng gợi ý trở lại mà không tạo burst tải bất thường.

Nếu toàn bộ trang sản phẩm không tải được chỉ vì recommendation service lỗi, đó là coupling không cần thiết giữa chức năng phụ và chức năng cốt lõi.

## 10. Kiểm thử khi phụ thuộc thiết yếu bị lỗi

Khi một phụ thuộc critical bị lỗi, graceful degradation có thể không còn khả thi cho hành trình liên quan. Ví dụ, nếu không thể xác minh quyền truy cập, dịch vụ phải từ chối thao tác nhạy cảm. Nếu database không thể bảo đảm ghi bền vững, hệ thống không được báo giao dịch đã hoàn tất.

Kịch bản cần xác minh:
- Chức năng nào còn an toàn để cung cấp.
- Chức năng nào chuyển READ_ONLY hoặc UNAVAILABLE.
- Có dữ liệu cache nào được phép đọc không.
- Thao tác ghi có bị từ chối trước khi tạo tác động một phần không.
- Client nhận mã lỗi và hướng dẫn thử lại phù hợp.
- Giao dịch đang xử lý được phân loại rõ Completed, Pending, Failed hay Unknown.
- Không có quyền truy cập được cấp chỉ vì hệ thống xác thực đang lỗi.
- Sau phục hồi, dữ liệu được đối soát trước khi cho phép ghi trở lại.

Ví dụ với database chính:
- Trang trợ giúp tĩnh và tài liệu công khai vẫn có thể phục vụ.
- Một số trang đọc có thể dùng read replica hoặc snapshot nếu tuổi dữ liệu nằm trong giới hạn.
- Tạo đơn hoặc cập nhật số dư phải bị từ chối nếu không thể bảo đảm ghi bền vững.
- Không được trả success chỉ vì request đã vào bộ nhớ hoặc queue không bền vững.

Trong trường hợp này, toàn bộ dịch vụ không nhất thiết outage, nhưng hành trình tạo đơn hoặc cập nhật tài khoản có thể outage hoàn toàn. Báo cáo cần nêu phạm vi chính xác.

## 11. Kiểm thử quá tải và ưu tiên chức năng cốt lõi

Quá tải có thể khiến mọi chức năng cùng chậm nếu chúng dùng chung pool, thread, database connection hoặc hàng đợi. Degradation có kiểm soát cần giảm tải ở những nơi có thể hy sinh để giữ năng lực cho chức năng critical.

Một kịch bản:
1. Tạo workload hỗn hợp với giao dịch critical và optional.
2. Tăng tải theo từng bậc tới vùng gần bão hòa.
3. Kích hoạt admission control hoặc feature shedding theo chính sách.
4. Xác minh công việc optional bị giảm hoặc từ chối trước.
5. Theo dõi tài nguyên dành cho luồng critical.
6. Giữ tải trong khoảng đo rồi giảm tải.
7. Xác minh backlog và tài nguyên phục hồi.

Các tín hiệu cần thu:
- Tỷ lệ request bị từ chối theo lớp ưu tiên.
- Throughput và latency của từng hành trình.
- Queue depth và tuổi yêu cầu cũ nhất.
- CPU, memory, thread, connection pool và I/O.
- Số retry, timeout và circuit breaker transition.
- Tỷ lệ giao dịch cốt lõi hoàn tất.
- Thời gian trở lại NORMAL sau khi bỏ tải.

Một hệ thống đạt graceful degradation khi nó từ chối có kiểm soát công việc ít quan trọng, duy trì được hành trình critical trong ngưỡng và không tạo backlog không thể phục hồi. Nếu tất cả request đều bị timeout, hệ thống đã mất khả năng phục vụ ở mức rộng hơn.

## 12. Kiểm thử dữ liệu cũ, cache và tính nhất quán

Dùng cache trong lúc phụ thuộc lỗi có thể duy trì khả năng đọc, nhưng cũng tạo rủi ro người dùng ra quyết định dựa trên dữ liệu không còn đúng. Mỗi loại dữ liệu cần có chính sách riêng:

| Dữ liệu | Có thể dùng cache khi suy giảm? | Kiểm soát cần có |
|---|---|---|
| Ảnh, nội dung tĩnh | Thường có | TTL, phiên bản và nguồn |
| Mô tả sản phẩm | Có thể | Thời điểm cập nhật và giới hạn tuổi |
| Giá bán | Tùy nghiệp vụ | Xác minh lại trước khi chốt đơn |
| Tồn kho | Rất hạn chế | Không xác nhận còn hàng nếu nguồn có thẩm quyền không sẵn sàng |
| Quyền truy cập | Không dùng cache không phù hợp | Kiểm tra quyền theo chính sách bảo mật |
| Trạng thái thanh toán | Không suy đoán từ cache | Đối soát với payment ledger |
| Số dư hoặc dữ liệu tài chính | Chỉ theo mô hình nhất quán được định nghĩa | Không trả giá trị cũ như số dư hiện tại |

Khi dùng stale cache, nên trả metadata như thời điểm cập nhật hoặc tuổi dữ liệu, nếu hợp đồng cho phép. Cần kiểm tra stale-while-revalidate, TTL hết hạn, cache stampede và hành vi khi nguồn dữ liệu không phục hồi.

Một bài test nên:
- Làm nguồn dữ liệu chính mất kết nối.
- Xác minh cache chỉ phục vụ dữ liệu trong giới hạn tuổi.
- Tạo dữ liệu đã thay đổi ở nguồn thử nghiệm hoặc sau khi phụ thuộc phục hồi.
- Khôi phục kết nối và xác minh cache được cập nhật.
- Kiểm tra không có dữ liệu cũ ghi đè dữ liệu mới.
- Đối chiếu bất biến nghiệp vụ và version của bản ghi.

Không nên gọi stale response là thành công nếu SLI yêu cầu dữ liệu mới. Có thể theo dõi một SLI riêng cho tỷ lệ phản hồi stale trong giới hạn cho phép.

## 13. Hàng đợi và xử lý bất đồng bộ trong mode suy giảm

Hàng đợi có thể giúp hấp thụ đỉnh tải hoặc tạm thời tách caller khỏi worker chậm. Tuy nhiên, việc nhận message thành công không bảo đảm công việc cuối cùng sẽ hoàn tất.

Một chính sách async cần xác định:
- Queue có bền vững qua restart và failover không.
- Dung lượng tối đa và hành vi khi đầy.
- Tuổi tối đa của công việc trước khi hết hạn.
- Idempotency key để tránh xử lý trùng.
- Retry policy, backoff và giới hạn attempt.
- Dead-letter queue và quy trình xử lý.
- Cách người dùng tra cứu trạng thái.
- SLI cho tiếp nhận và hoàn tất riêng biệt.

Khi queue gần đầy, cần có backpressure hoặc admission control. Không tiếp tục nhận công việc nếu không còn khả năng lưu bền vững. Một phản hồi 202 chỉ nên được trả khi công việc đã được tiếp nhận theo cam kết durability.

Trong quá trình phục hồi, worker có thể tạo burst để xử lý backlog. Cần tăng concurrency từ từ và theo dõi tải lên phụ thuộc. Nếu phục hồi backlog làm hệ thống lại quá tải, degradation mode có thể kéo dài hoặc quay lại.

## 14. Thông báo trạng thái đúng cho người dùng và client

Một phần của graceful degradation là truyền đạt chính xác điều gì đang xảy ra. Thông báo không rõ có thể khiến người dùng gửi lại thao tác, tạo duplicate hoặc hiểu nhầm dữ liệu cũ là mới.

API nên phân biệt:
- Kết quả hoàn tất.
- Yêu cầu đã tiếp nhận và đang chờ.
- Chức năng hiện không khả dụng.
- Yêu cầu bị từ chối do giới hạn tải.
- Kết quả chưa xác định và cần truy vấn trạng thái.

Với HTTP, có thể dùng mã phù hợp như 202 cho tiếp nhận bất đồng bộ, 429 cho rate limiting, 503 cho chức năng tạm không khả dụng, cùng Retry-After khi có thể xác định thời gian thử lại. Mã cụ thể phải theo semantics của API và không thay thế metadata nghiệp vụ.

Giao diện nên:
- Hiển thị chức năng nào đang hạn chế.
- Cho biết dữ liệu có thể cũ và thời điểm cập nhật.
- Không hiển thị trạng thái hoàn tất trước khi có xác nhận.
- Giữ lại mã theo dõi cho công việc async.
- Tránh tự retry thao tác ghi không idempotent.
- Cung cấp đường tiếp tục hoặc kiểm tra trạng thái khi phù hợp.

Nên kiểm thử cả client behavior. Một backend degrade đúng nhưng client liên tục retry hoặc che thông báo có thể biến tình trạng suy giảm thành overload hoặc khiến người dùng tạo nhiều thao tác trùng.

## 15. Phân biệt partial outage với degraded service

Hai khái niệm này gần nhau nhưng không hoàn toàn giống nhau. Degraded service thường mô tả hệ thống đang cung cấp một chế độ thay thế có chủ đích và vẫn đáp ứng một hợp đồng tối thiểu. Partial outage mô tả một phần dịch vụ hoặc một nhóm người dùng không thể sử dụng chức năng đã cam kết.

Ví dụ:
- Search nâng cao bị tắt nhưng tìm kiếm cơ bản vẫn đáp ứng hợp đồng: có thể là degraded service.
- Tìm kiếm hoàn toàn không hoạt động với nhóm người dùng ở một vùng: partial outage.
- Một số tenant không thể đăng nhập do lỗi identity partition: partial outage theo tenant.
- Dashboard chậm cập nhật nhưng dữ liệu giao dịch vẫn chính xác: degraded reporting.
- Tạo đơn trả 202 nhưng worker không xử lý được và backlog vượt thời hạn cam kết: hành trình tạo đơn có thể đã outage dù API vẫn nhận yêu cầu.

Báo cáo phải phân rã theo hành trình, chức năng và phân khúc người dùng. Một con số availability tổng thể không thể hiện được blast radius nếu nhiều nhóm có trải nghiệm khác nhau.

## 16. Xác định điều kiện chuyển sang UNAVAILABLE

Degradation chỉ có ý nghĩa khi vẫn còn cách phục vụ an toàn. Nếu các điều kiện bảo đảm tính đúng đắn, bảo mật hoặc durability không còn, cần chuyển chức năng liên quan sang UNAVAILABLE.

Ví dụ điều kiện chuyển:
- Không thể xác minh quyền truy cập.
- Không thể ghi dữ liệu bền vững cho giao dịch quan trọng.
- Không thể xác định kết quả của giao dịch tài chính và không có cơ chế đối soát.
- Cache vượt tuổi tối đa cho phép của dữ liệu quan trọng.
- Queue đầy hoặc không còn khả năng lưu công việc an toàn.
- Các phụ thuộc critical cùng lỗi và không có fallback hợp lệ.
- Phát hiện dữ liệu sai lệch hoặc bất biến nghiệp vụ bị vi phạm.

Khi chuyển UNAVAILABLE:
1. Dừng nhận thao tác có nguy cơ tạo trạng thái sai.
2. Trả lỗi có thể hiểu được và hướng dẫn phù hợp.
3. Giữ lại định danh để truy vấn các thao tác chưa rõ kết quả.
4. Bảo toàn log, event và dữ liệu đối soát.
5. Phát cảnh báo và ghi nhận phạm vi ảnh hưởng.
6. Chỉ mở lại khi điều kiện phục vụ an toàn được xác minh.

Không nên chuyển sang UNAVAILABLE cho toàn bộ sản phẩm nếu chỉ một chức năng phụ hỏng. Hãy cô lập phạm vi càng chính xác càng tốt để phần còn lại tiếp tục phục vụ.

## 17. Phục hồi từ DEGRADED về NORMAL

Phụ thuộc vừa trả lời lại không đồng nghĩa dịch vụ đã phục hồi hoàn toàn. Có thể vẫn còn backlog, cache stale, replica lag, giao dịch chưa rõ kết quả hoặc các circuit breaker chưa cho traffic bình thường đi qua.

Quy trình phục hồi nên có giai đoạn RECOVERING:

1. Xác nhận phụ thuộc đã khỏe qua probe phù hợp.
2. Khôi phục kết nối và kiểm tra pool, thread, queue.
3. Đồng bộ dữ liệu và đối soát giao dịch chưa rõ kết quả.
4. Làm mới cache theo giới hạn tải.
5. Tăng concurrency hoặc traffic dần thay vì dồn toàn bộ backlog.
6. Theo dõi SLI/SLO của hành trình cốt lõi.
7. Xác nhận chức năng phụ hoạt động lại.
8. Chuyển về NORMAL khi các điều kiện đã đạt trong cửa sổ ổn định.

Có thể dùng gradual ramp-up, canary hoặc giới hạn tỷ lệ traffic để tránh phục hồi đồng loạt gây overload lần nữa. Điều kiện thoát RECOVERING cần rõ ràng, ví dụ backlog dưới ngưỡng, tuổi message cũ nhất trong giới hạn, replication lag đạt yêu cầu, cache freshness phù hợp và SLI ổn định trong một cửa sổ quan sát.

Nếu một số chức năng vẫn bị tắt sau khi phụ thuộc phục hồi, cần có trạng thái và lý do rõ. Tránh tự động bật lại mọi feature chỉ vì health check chuyển xanh.

## 18. Ví dụ đầu cuối: dịch vụ đặt hàng khi payment provider suy giảm

Giả sử hệ thống đặt hàng phụ thuộc vào payment provider, inventory service và recommendation service. Khi payment provider trả timeout, recommendation vẫn khỏe và inventory vẫn hoạt động.

### Trước khi tiêm lỗi

- Chạy workload đại diện cho xem sản phẩm, thêm giỏ và tạo đơn.
- Ghi baseline SLI theo từng hành trình.
- Tạo order ID và idempotency key duy nhất.
- Xác minh trạng thái tồn kho và payment ledger ban đầu.
- Ghi cấu hình timeout, retry, circuit breaker và queue.

### Khi payment provider suy giảm

- Tạo timeout có kiểm soát ở payment provider.
- Xác minh breaker mở khi đủ ngưỡng.
- Recommendation tiếp tục hoạt động hoặc được giảm ưu tiên nếu tài nguyên cần bảo vệ.
- Xem sản phẩm và giỏ hàng vẫn hoạt động.
- Tạo đơn mới có thể chuyển sang PENDING_PAYMENT nếu nghiệp vụ cho phép và yêu cầu đã được lưu bền vững.
- Nếu không thể bảo đảm trạng thái pending an toàn, từ chối tạo đơn và trả thông báo rõ.
- Không đánh dấu đơn là PAID hoặc COMPLETED khi chưa có xác nhận thanh toán.

### Khi phụ thuộc phục hồi

- Cho breaker chuyển HALF_OPEN và xác minh probe.
- Xử lý các đơn pending theo thứ tự và chính sách đã định.
- Dùng idempotency key để tránh thanh toán trùng.
- Đối soát trạng thái payment với order.
- Kiểm tra backlog và SLI.
- Bật lại chức năng thanh toán đầy đủ khi điều kiện đạt.

### Điều kiện đạt

- Xem sản phẩm và giỏ hàng tiếp tục đáp ứng SLO.
- Chức năng thanh toán được thể hiện là pending hoặc unavailable theo đúng hợp đồng.
- Không có đơn bị báo đã thanh toán khi chưa được xác nhận.
- Không tạo giao dịch thanh toán trùng khi retry hoặc xử lý backlog.
- Các đơn pending có trạng thái truy vấn được.
- Khi phục hồi, mọi đơn được hoàn tất hoặc từ chối theo quy tắc, không còn trạng thái không xác định vượt giới hạn.
- SLI của từng hành trình phản ánh đúng mức phục vụ trong suốt bài thử.

## 19. Ma trận kiểm thử mức suy giảm

Có thể tổ chức các kịch bản theo thành phần lỗi và mức dịch vụ mong đợi:

| Tác nhân lỗi | Hành vi mong đợi | Phạm vi cần xác minh |
|---|---|---|
| Recommendation service lỗi | Tắt gợi ý hoặc dùng danh sách mặc định | Xem sản phẩm, giỏ và thanh toán vẫn hoạt động |
| Search index lỗi | Chuyển sang tìm kiếm cơ bản hoặc duyệt danh mục | Kết quả có giới hạn được công bố |
| Cache hết hạn, nguồn đọc lỗi | Từ chối dữ liệu quá cũ hoặc dùng snapshot trong giới hạn | Tuổi dữ liệu và hành vi UI |
| Payment provider timeout | Pending hoặc từ chối an toàn | Không thanh toán trùng, không báo success sai |
| Database ghi lỗi | Read-only hoặc unavailable cho thao tác ghi | Durability và trạng thái giao dịch |
| Queue gần đầy | Backpressure, rate limit hoặc từ chối tiếp nhận | Không mất công việc đã xác nhận |
| Quá tải CPU | Feature shedding và admission control | Chức năng critical còn trong SLO |
| Một vùng lỗi | Chuyển traffic hoặc giới hạn phạm vi | Blast radius và tính nhất quán dữ liệu |
| Identity provider lỗi | Từ chối chức năng cần xác thực | Không bypass kiểm soát truy cập |

Với mỗi ca, ghi trước điều kiện đầu vào, workload, fault, mode mong đợi, SLI, tiêu chí dữ liệu, thời gian phục hồi và điều kiện dừng.

## 20. Bằng chứng và cách kết luận

Bằng chứng cần trả lời được hệ thống đã phục vụ những chức năng nào trong thời gian suy giảm, chức năng nào bị dừng và người dùng nào bị ảnh hưởng.

Thu thập:
- Event chuyển mode: NORMAL, DEGRADED, READ_ONLY, ASYNC_ACCEPTED, UNAVAILABLE, RECOVERING.
- SLI theo từng hành trình và phân khúc người dùng.
- Tỷ lệ request thành công, bị từ chối, pending và failed.
- Tuổi cache, replication lag và queue backlog.
- Số lần fallback, feature shedding và circuit breaker transition.
- Latency, throughput, tài nguyên và retry.
- Danh sách giao dịch thử cùng trạng thái cuối.
- Dòng thời gian fault, chuyển mode, phục hồi và đối soát.
- Thông báo mà API và giao diện đã trả về.

Báo cáo nên tách:
1. **Phạm vi còn phục vụ:** hành trình, chức năng, tenant hoặc vùng nào tiếp tục hoạt động.
2. **Phạm vi suy giảm hoặc outage:** chức năng nào bị giới hạn và trong bao lâu.
3. **Tính đúng đắn:** dữ liệu, quyền truy cập và giao dịch có giữ được bất biến không.
4. **Trải nghiệm:** người dùng có nhận biết được trạng thái và cách tiếp tục không.
5. **Phục hồi:** backlog, cache, dữ liệu và SLI đã trở lại điều kiện bình thường chưa.

Chỉ kết luận degraded service thành công nếu chức năng được giữ lại hoàn tất đúng hợp đồng tối thiểu. Nếu chỉ endpoint còn phản hồi nhưng hành trình không thể hoàn tất, hãy ghi nhận outage cho hành trình đó. Nếu dữ liệu hoặc bằng chứng không đủ để xác định trạng thái, phân loại là inconclusive thay vì suy đoán.

## 21. Checklist hoàn tất kiểm thử

- [ ] Đã xác định hành trình và chức năng cốt lõi theo nhu cầu người dùng.
- [ ] Đã định nghĩa NORMAL, DEGRADED và UNAVAILABLE với hành vi cụ thể.
- [ ] Đã phân loại phụ thuộc và tính năng theo mức critical, important, optional.
- [ ] Đã xác định chức năng nào được giữ, giới hạn, thay thế hoặc tắt.
- [ ] Đã định nghĩa giới hạn tuổi dữ liệu, tính nhất quán và durability.
- [ ] Đã phân biệt Completed, Accepted/Pending, Failed và Unknown.
- [ ] Đã có SLI riêng cho hành trình quan trọng và kết quả degraded.
- [ ] Đã kiểm tra feature shedding, cache, read-only, queue và admission control nếu có.
- [ ] Đã xác minh bảo mật và tính đúng đắn vẫn được giữ khi suy giảm.
- [ ] Đã kiểm tra chuyển mode, hysteresis và tránh flapping.
- [ ] Đã kiểm tra partial outage và blast radius theo nhóm người dùng.
- [ ] Đã xác minh điều kiện chuyển UNAVAILABLE khi không còn cách phục vụ an toàn.
- [ ] Đã kiểm tra RECOVERING, backlog, cache refresh và đối soát giao dịch.
- [ ] Đã thu thập event, metric, trace và trạng thái cuối.
- [ ] Kết luận phản ánh đúng chức năng còn hoạt động và phạm vi không đạt.

Phục vụ hạn chế có giá trị khi nó giữ được một tập chức năng quan trọng với kết quả đúng, giới hạn rõ và thông tin minh bạch cho người dùng. Mất toàn bộ dịch vụ hoặc outage một phần phải được xác định theo hành trình không thể hoàn tất, không theo việc máy chủ còn phản hồi. Khi các mode, SLI, bất biến dữ liệu và điều kiện phục hồi được định nghĩa trước, kiểm thử có thể chứng minh hệ thống suy giảm an toàn và biết lúc nào cần ngừng phục vụ để tránh tạo thêm lỗi.
