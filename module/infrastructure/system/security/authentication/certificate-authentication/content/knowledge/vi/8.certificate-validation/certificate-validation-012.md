# Giới hạn sai lệch đồng hồ khi kiểm tra thời điểm chứng chỉ có hiệu lực

## Mục tiêu

Chứng chỉ X.509 có thời điểm bắt đầu và kết thúc hiệu lực. Khi xác minh chứng chỉ, bên nhận phải so sánh thời điểm hiện tại với hai mốc này. Phép so sánh tưởng như đơn giản nhưng có thể cho kết quả khác nhau nếu đồng hồ của máy xác minh chạy nhanh, chạy chậm, chưa được đồng bộ hoặc biểu diễn thời gian sai.

Sai lệch đồng hồ (clock skew) có thể khiến một chứng chỉ hợp lệ bị từ chối sớm, hoặc khiến một chứng chỉ đã hết hạn vẫn được chấp nhận. Một số hệ thống áp dụng khoảng dung sai (clock-skew tolerance) quanh ranh giới hiệu lực để xử lý sai lệch nhỏ. Khoảng dung sai giúp tăng khả năng tương thích, nhưng đồng thời mở rộng khoảng thời gian mà chứng chỉ được chấp nhận. Vì vậy, nó phải có giới hạn, có lý do và được kiểm thử.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung trình bày nguyên tắc bảo mật chung, không phụ thuộc vào ngôn ngữ lập trình hoặc nền tảng triển khai. Sau bài học, bạn có thể:

- Giải thích cách notBefore và notAfter xác định khoảng hiệu lực của chứng chỉ.
- Phân biệt sai lệch đồng hồ với múi giờ, định dạng thời gian và độ trễ truyền tải.
- Mô tả cách một khoảng dung sai làm thay đổi ranh giới chấp nhận chứng chỉ.
- Chọn giới hạn dung sai dựa trên độ chính xác của nguồn thời gian và mức độ rủi ro.
- Phân biệt đồng hồ thời gian thực với đồng hồ đơn điệu dùng để đo khoảng thời gian.
- Nhận biết ảnh hưởng của sai lệch thời gian đến kiểm tra thu hồi và các dữ liệu có thời hạn.
- Thiết kế kiểm thử tại ranh giới thời gian và quy trình xử lý khi đồng hồ không đáng tin cậy.

## 1. Khoảng hiệu lực của chứng chỉ

Trong chứng chỉ X.509, extension Validity chứa hai thời điểm:

- **notBefore:** thời điểm chứng chỉ bắt đầu có hiệu lực.
- **notAfter:** thời điểm chứng chỉ kết thúc hiệu lực.

Theo quy tắc xác minh chứng chỉ PKIX, thời điểm kiểm tra phải nằm trong khoảng từ notBefore đến notAfter, bao gồm cả hai ranh giới. Có thể biểu diễn điều kiện cơ bản như sau:

\[
notBefore \leq t_{check} \leq notAfter
\]

Trong đó \(t_{check}\) là thời điểm mà bên xác thực dùng để kiểm tra chứng chỉ.

Ví dụ, một chứng chỉ có notBefore là 10:00 UTC và notAfter là 18:00 UTC. Nếu thời điểm kiểm tra là 09:59:59 UTC thì chứng chỉ chưa có hiệu lực. Nếu thời điểm kiểm tra là 18:00:01 UTC thì chứng chỉ đã hết hạn. Tại đúng hai mốc 10:00:00 và 18:00:00 UTC, chứng chỉ nằm trong khoảng hiệu lực theo quy tắc bao gồm ranh giới.

### Validity không phải thời gian của phiên kết nối

Thời hạn trong chứng chỉ là các mốc thời gian tuyệt đối. Nó không phải thời lượng của một phiên TLS, thời gian kể từ khi máy chủ khởi động hay thời điểm người dùng nhìn thấy thông báo.

Một kết nối được thiết lập khi chứng chỉ còn hiệu lực không tự động có nghĩa mọi lần xác minh về sau đều bỏ qua thời hạn. Mỗi lần xác minh cần tuân theo chính sách và thời điểm kiểm tra của giao thức. Một số hệ thống có thể duy trì phiên đã thiết lập trong một khoảng thời gian, nhưng đó là chính sách phiên và không thay đổi các mốc notBefore hoặc notAfter của chứng chỉ.

### Kiểm tra thời hạn chỉ là một phần của xác minh

Chứng chỉ nằm trong khoảng hiệu lực chưa chắc được chấp nhận. Bên xác thực còn phải kiểm tra chữ ký, chuỗi tin cậy, tên hoặc định danh mong đợi, Basic Constraints, Key Usage, Extended Key Usage, chính sách, trạng thái thu hồi và các điều kiện khác.

Ngược lại, chữ ký hợp lệ và chuỗi tin cậy đúng cũng không khắc phục được chứng chỉ chưa có hiệu lực hoặc đã hết hạn theo chính sách thời gian.

## 2. Sai lệch đồng hồ là gì?

Clock skew là chênh lệch giữa thời gian mà một đồng hồ báo và thời gian tham chiếu đáng tin cậy. Trong hệ thống phân tán, các máy có thể nhận thời gian từ nhiều nguồn hoặc đồng bộ ở các thời điểm khác nhau.

Giả sử:

- \(T\) là thời gian tham chiếu.
- \(C\) là thời gian mà máy xác minh đang báo.
- \(e\) là sai lệch của đồng hồ máy xác minh.

Khi đó:

\[
C = T + e
\]

- Nếu \(e > 0\), đồng hồ chạy nhanh (clock ahead).
- Nếu \(e < 0\), đồng hồ chạy chậm (clock behind).
- Nếu \(e = 0\), đồng hồ trùng với thời gian tham chiếu trong giới hạn đo lường.

Sai lệch có thể xuất hiện do:

- Máy mới khởi động chưa đồng bộ thời gian.
- Nguồn thời gian không khả dụng hoặc trả dữ liệu sai.
- Cấu hình múi giờ hoặc chuyển đổi thời gian không đúng.
- Đồng hồ phần cứng chạy nhanh hoặc chậm.
- Máy ảo được khôi phục từ snapshot cũ.
- Thiết bị mất kết nối mạng trong thời gian dài.
- Người vận hành chỉnh đồng hồ thủ công.
- Các nút trong cùng hệ thống dùng nguồn thời gian hoặc chính sách đồng bộ khác nhau.

### Ví dụ đồng hồ chạy nhanh

Chứng chỉ bắt đầu có hiệu lực lúc 12:00 UTC. Thời gian tham chiếu hiện tại là 11:58 UTC, nhưng đồng hồ máy xác minh chạy nhanh hai phút và báo 12:00 UTC.

Nếu không có dung sai, máy có thể chấp nhận chứng chỉ sớm hơn hai phút so với thời điểm tham chiếu. Đây là false acceptance tại ranh giới notBefore.

### Ví dụ đồng hồ chạy chậm

Chứng chỉ hết hạn lúc 12:00 UTC. Thời gian tham chiếu hiện tại là 12:02 UTC, nhưng đồng hồ máy xác minh chạy chậm hai phút và báo 12:00 UTC.

Máy có thể tiếp tục xem chứng chỉ còn hiệu lực, dù theo thời gian tham chiếu chứng chỉ đã hết hạn. Đây là false acceptance sau ranh giới notAfter.

Sai lệch đồng hồ có thể gây cả từ chối nhầm và chấp nhận nhầm. Hướng sai lệch và ranh giới đang được kiểm tra quyết định loại lỗi nào xuất hiện.

## 3. Phân biệt clock skew với múi giờ và định dạng thời gian

Clock skew thường bị nhầm với lỗi múi giờ. Hai vấn đề này khác nhau.

- **Clock skew:** đồng hồ báo một thời điểm sớm hơn hoặc muộn hơn thời điểm tham chiếu.
- **Time zone:** cách biểu diễn cùng một thời điểm theo khu vực địa lý, chẳng hạn UTC+7 hoặc UTC.
- **Format/parsing error:** dữ liệu thời gian được phân tích sai định dạng hoặc hiểu nhầm trường dữ liệu.
- **Network delay:** độ trễ khi truyền dữ liệu hoặc khi nhận phản hồi; không tự làm thay đổi thời điểm tuyệt đối trong chứng chỉ.

Chứng chỉ X.509 biểu diễn các mốc thời gian theo quy tắc UTC của định dạng chứng chỉ. Bên xác thực cần chuyển chúng thành các thời điểm tuyệt đối để so sánh. Việc hiển thị cùng một thời điểm theo UTC+7 hay UTC không làm thay đổi tính hợp lệ.

Ví dụ, 10:00 UTC tương ứng 17:00 ở múi giờ UTC+7. Hai cách hiển thị này là cùng một thời điểm. Nếu một hệ thống đọc 10:00 UTC rồi coi đó là 10:00 giờ địa phương UTC+7, nó đã tạo ra sai lệch bảy giờ do chuyển đổi sai, chứ không phải clock skew vài phút.

### Các nguyên tắc xử lý thời gian

- Phân tích thời gian chứng chỉ theo định dạng X.509 và chuyển thành một thời điểm UTC.
- So sánh các thời điểm tuyệt đối, không so sánh chuỗi hiển thị.
- Không tự cộng hoặc trừ múi giờ lần thứ hai nếu dữ liệu đã được biểu diễn bằng UTC.
- Không dùng định dạng ngày giờ tùy biến thay cho parser tuân thủ định dạng chứng chỉ.
- Xử lý giá trị không hợp lệ, thiếu múi giờ hoặc không thể phân tích theo chính sách từ chối an toàn.
- Ghi log thời gian theo một chuẩn thống nhất, tốt nhất có thể đối chiếu rõ với UTC.

## 4. Khoảng dung sai đồng hồ hoạt động thế nào?

Một số bộ xác minh cho phép cấu hình một khoảng dung sai để bù sai lệch nhỏ giữa đồng hồ máy xác minh và thời gian tham chiếu. Dung sai thường mở rộng khoảng thời gian được chấp nhận quanh hai ranh giới.

Gọi:

- \(t_{check}\): thời điểm mà đồng hồ máy xác minh báo.
- \(t_{start}\): notBefore.
- \(t_{end}\): notAfter.
- \(\delta_{early}\): dung sai cho phép trước notBefore.
- \(\delta_{late}\): dung sai cho phép sau notAfter.

Điều kiện có dung sai có thể được biểu diễn:

\[
t_{start} - \delta_{early}
\leq t_{check}
\leq
t_{end} + \delta_{late}
\]

Nếu dùng cùng một dung sai \(\delta\) cho hai phía:

\[
t_{start} - \delta
\leq t_{check}
\leq t_{end} + \delta
\]

Công thức chỉ mô tả một chính sách mở rộng ranh giới thường gặp. Cách cấu hình cụ thể phụ thuộc bộ xác minh và chính sách hệ thống. Không nên giả định mọi thư viện đều áp dụng dung sai giống nhau hoặc tự động bật dung sai.

### Dung sai mở rộng thời gian được chấp nhận

Giả sử chứng chỉ bắt đầu lúc 12:00 UTC và kết thúc lúc 18:00 UTC. Nếu chính sách cho phép dung sai hai phút ở cả hai phía, khoảng chấp nhận hiệu dụng trở thành:

\[
11{:}58 \leq t_{check} \leq 18{:}02 \quad (UTC)
\]

Điều này có thể giúp tránh từ chối một chứng chỉ mới chỉ vì đồng hồ máy xác minh chạy nhanh một lượng nhỏ. Nhưng nó cũng cho phép chấp nhận trước thời điểm bắt đầu và sau thời điểm hết hạn theo thời gian tham chiếu.

Dung sai không sửa đồng hồ. Nó chỉ thay đổi cách bộ xác minh xử lý sai lệch tại ranh giới.

### Dung sai không phải cách bỏ qua thời hạn

Không được đặt dung sai quá lớn để che giấu việc đồng hồ không được đồng bộ. Nếu máy có thể lệch hàng giờ hoặc hàng ngày, một khoảng dung sai rộng sẽ kéo dài đáng kể thời gian chứng chỉ được chấp nhận ngoài khoảng đã được CA cấp.

Khi sai lệch vượt mức dự kiến, cần xử lý nguồn thời gian hoặc trạng thái đồng hồ. Không nên tăng dung sai liên tục để làm cho lỗi biến mất.

## 5. Dung sai trước notBefore và sau notAfter có rủi ro khác nhau

Hai phía của khoảng hiệu lực có thể cần đánh giá riêng.

### Dung sai trước notBefore

Nếu đồng hồ máy xác minh chạy nhanh, nó có thể cho rằng chứng chỉ đã đến thời điểm bắt đầu trong khi thời gian tham chiếu vẫn còn trước notBefore.

Cho phép một khoảng dung sai trước notBefore có thể giảm lỗi từ chối do đồng hồ nhanh nhẹ. Đổi lại, hệ thống có thể chấp nhận chứng chỉ trước thời điểm CA dự kiến nó có hiệu lực.

Rủi ro cần cân nhắc:

- Chứng chỉ được phát hành nhưng chưa đến thời điểm được phép sử dụng.
- Một chứng chỉ được chuẩn bị trước cho đợt triển khai có thể được chấp nhận sớm hơn dự kiến.
- Quy trình chuyển đổi chứng chỉ hoặc chính sách phát hành có thể bị lệch thứ tự.

### Dung sai sau notAfter

Nếu đồng hồ máy xác minh chạy chậm, nó có thể tiếp tục xem chứng chỉ đã hết hạn là còn hiệu lực.

Cho phép dung sai sau notAfter có thể giảm lỗi từ chối trong một số tình huống đồng hồ lệch nhỏ, nhưng nó trực tiếp kéo dài thời gian mà chứng chỉ hết hạn vẫn được chấp nhận.

Rủi ro cần cân nhắc:

- Khóa hoặc danh tính có thể tiếp tục được chấp nhận sau thời hạn dự kiến.
- Chứng chỉ cũ có thể tiếp tục hoạt động khi hệ thống mong đợi đã chuyển sang chứng chỉ mới.
- Thời gian phơi bày khi khóa bị lộ có thể tăng.
- Các chính sách yêu cầu chứng chỉ ngắn hạn có thể bị suy yếu.

### Có nên dùng dung sai đối xứng?

Không có yêu cầu rằng dung sai phải giống nhau ở cả hai phía. Một hệ thống có thể chọn dung sai nhỏ cho notBefore và không cho phép hoặc chỉ cho phép mức rất nhỏ sau notAfter, tùy mức bảo đảm và khả năng đồng bộ.

Quyết định phải dựa trên:

- Độ chính xác đã đo của đồng hồ trong toàn bộ môi trường.
- Khả năng đồng bộ và phát hiện mất đồng bộ.
- Mức độ nhạy cảm của dịch vụ.
- Thời hạn chứng chỉ và thời gian chuyển đổi.
- Hậu quả của việc chấp nhận chứng chỉ quá sớm hoặc quá muộn.
- Hành vi thực tế của bộ xác minh.

Không nên chọn một giá trị chung cho toàn tổ chức chỉ vì một dịch vụ có yêu cầu tương thích riêng.

## 6. Cách chọn giới hạn dung sai

Dung sai nên được xác định từ dữ liệu vận hành và yêu cầu bảo mật. Một quy trình hợp lý gồm:

1. Đo độ lệch thời gian của các máy xác minh so với nguồn thời gian đáng tin cậy.
2. Xác định mức lệch bình thường, mức lệch tối đa trong điều kiện được hỗ trợ và thời gian phát hiện mất đồng bộ.
3. Phân loại dịch vụ theo mức độ rủi ro nếu chấp nhận chứng chỉ trước hoặc sau thời hạn.
4. Chọn dung sai nhỏ nhất đủ xử lý sai lệch bình thường đã quan sát.
5. Đặt ngưỡng cảnh báo thấp hơn ngưỡng mà hệ thống phải từ chối.
6. Kiểm thử cả hai ranh giới và các trường hợp đồng hồ chạy nhanh, chạy chậm.
7. Ghi lại lý do, chủ sở hữu, phạm vi áp dụng và ngày đánh giá lại chính sách.
8. Theo dõi dữ liệu thực tế và giảm hoặc loại bỏ dung sai khi đồng bộ thời gian đã đủ tin cậy.

Không nên chọn dung sai bằng cách lấy một con số phổ biến trên mạng rồi áp dụng cho mọi hệ thống. Các môi trường khác nhau có nguồn thời gian, độ ổn định mạng, loại thiết bị và hậu quả bảo mật khác nhau.

### Ví dụ về chính sách

Một hệ thống nội bộ đo được độ lệch đồng hồ bình thường nhỏ hơn vài giây và có cảnh báo khi vượt ngưỡng đã xác định. Hệ thống có thể đặt dung sai rất nhỏ để xử lý sai lệch còn lại, đồng thời từ chối hoặc chuyển sang trạng thái lỗi khi đồng hồ lệch quá xa.

Một thiết bị ngoại tuyến lâu ngày có thể không bảo đảm được thời gian chính xác. Thay vì cho phép dung sai hàng giờ hoặc hàng ngày, hệ thống nên xác định thiết bị có được phép xác thực khi nguồn thời gian không đáng tin cậy hay không, và có cơ chế đồng bộ hoặc cấp lại thông tin xác thực phù hợp.

## 7. Đồng bộ thời gian đáng tin cậy

Giải pháp bền vững nhất là duy trì đồng hồ chính xác và phát hiện sớm khi đồng hồ mất đồng bộ. Dung sai chỉ là hàng rào phụ.

### Nguồn thời gian

Hệ thống có thể đồng bộ qua dịch vụ thời gian mạng hoặc hạ tầng thời gian nội bộ. Khi yêu cầu bảo đảm cao, cần xem xét:

- Nguồn thời gian có được quản lý và giám sát không.
- Kết nối đến nguồn có được bảo vệ và xác thực phù hợp không.
- Có nhiều nguồn độc lập để phát hiện nguồn sai không.
- Máy có cảnh báo khi mất đồng bộ hoặc offset tăng không.
- Ai có quyền thay đổi cấu hình thời gian.
- Có kiểm soát việc chỉnh đồng hồ thủ công không.

Network Time Protocol (NTP) thường được dùng để đồng bộ thời gian. Network Time Security (NTS) có thể bổ sung cơ chế bảo vệ và xác thực cho NTP khi được hỗ trợ. Dù dùng giao thức nào, hệ thống vẫn cần quản lý nguồn, giám sát chất lượng và xử lý khi nguồn không khả dụng.

### Nguồn thời gian dự phòng

Nhiều nguồn thời gian giúp phát hiện bất đồng giữa các nguồn. Tuy nhiên, không nên đơn giản lấy trung bình mọi giá trị nếu một nguồn có thể bị lỗi hoặc bị thao túng. Cần chính sách chọn nguồn, đánh giá độ tin cậy và cảnh báo khi các nguồn lệch nhau vượt ngưỡng.

Nguồn dự phòng cũng cần độc lập hợp lý. Nhiều địa chỉ dịch vụ cùng phụ thuộc vào một nguồn gốc không tạo ra sự độc lập thực sự.

### Máy ảo, container và thiết bị ngoại tuyến

- Máy ảo có thể bị lệch sau khi khôi phục snapshot hoặc tạm dừng lâu.
- Container thường dùng đồng hồ của host; cấu hình thời gian ở lớp ứng dụng không tự sửa được đồng hồ máy chủ.
- Thiết bị ngoại tuyến có thể tích lũy sai lệch khi không đồng bộ.
- Thiết bị có pin đồng hồ yếu hoặc bị mất nguồn có thể khởi động với thời gian không hợp lệ.

Hệ thống cần xác minh trạng thái thời gian trước khi thực hiện các quyết định bảo mật quan trọng. Không được mặc định rằng mọi môi trường đều có cùng chất lượng đồng hồ.

## 8. Đồng hồ thời gian thực và đồng hồ đơn điệu

Hai loại đồng hồ có mục đích khác nhau.

**Đồng hồ thời gian thực (wall clock)** biểu diễn ngày giờ theo một mốc lịch, thường được chuyển đổi hoặc đồng bộ với UTC. Nó phù hợp để so sánh notBefore và notAfter.

**Đồng hồ đơn điệu (monotonic clock)** được thiết kế để đo khoảng thời gian trôi qua mà không bị lùi hoặc nhảy theo các thay đổi lịch giờ thông thường. Nó phù hợp để đo timeout, thời lượng thao tác hoặc thời gian chờ.

| Nhu cầu | Loại đồng hồ phù hợp | Lý do |
|---|---|---|
| Kiểm tra chứng chỉ bắt đầu hoặc hết hạn | Wall clock theo UTC | Cần so sánh với mốc thời gian tuyệt đối |
| Đo thời gian chờ phản hồi | Monotonic clock | Không bị ảnh hưởng bởi thay đổi lịch giờ |
| Đo thời lượng xử lý | Monotonic clock | Đo khoảng thời gian trôi qua |
| Ghi thời điểm sự kiện để đối chiếu | Wall clock theo UTC | Có thể so sánh giữa các hệ thống |
| Đo thời gian kể từ khi nhận challenge | Monotonic clock, gắn với thời hạn giao dịch | Tránh việc đồng hồ lịch nhảy làm sai thời lượng |

Không dùng đồng hồ đơn điệu thay cho thời gian UTC khi so sánh với mốc notBefore hoặc notAfter, vì giá trị monotonic thường không biểu diễn một ngày giờ tuyệt đối có thể đối chiếu với chứng chỉ.

Ngược lại, không nên đo timeout chỉ bằng cách trừ hai lần đọc wall clock nếu hệ thống có thể chỉnh giờ giữa hai lần đọc. Một bước đồng bộ hoặc chỉnh đồng hồ có thể làm thời lượng tính ra âm hoặc lớn bất thường.

## 9. Ảnh hưởng đến kiểm tra thu hồi và dữ liệu có thời hạn

Sai lệch thời gian không chỉ ảnh hưởng Validity của chứng chỉ. Nó còn có thể làm sai quyết định đối với dữ liệu trạng thái và thông tin xác thực khác.

### CRL

Certificate Revocation List (CRL) thường chứa các mốc như thisUpdate và nextUpdate. Bên xác thực dùng chúng để đánh giá danh sách thu hồi có còn phù hợp với thời điểm kiểm tra hay không.

Nếu đồng hồ chạy nhanh hoặc chậm, một CRL mới có thể bị xem là chưa có hiệu lực, hoặc một CRL cũ có thể bị xem là còn dùng được lâu hơn dự kiến. Dung sai cho Validity của chứng chỉ không nên tự động được áp dụng cho độ mới của CRL.

### OCSP

Online Certificate Status Protocol (OCSP) có các mốc thời gian trong phản hồi, chẳng hạn thisUpdate, nextUpdate và producedAt. Bên xác thực cần đánh giá thời điểm phản hồi theo quy tắc của giao thức và chính sách freshness.

Không nên dùng một giá trị clock skew duy nhất cho mọi loại thời gian. Chính sách freshness của CRL/OCSP cần được định nghĩa riêng, bao gồm cách xử lý phản hồi cũ, phản hồi ở tương lai và khi không thể lấy trạng thái mới.

### Token và challenge

Token, nonce, challenge và phiên làm việc cũng có thể chứa thời hạn. Một hệ thống có thể chấp nhận chứng chỉ nhưng từ chối token vì đồng hồ xử lý hai loại thời hạn khác nhau. Ngược lại, nới rộng thời gian của mọi loại thông tin xác thực để xử lý một lỗi đồng hồ có thể tạo ra cửa sổ phát lại lớn hơn.

Mỗi cơ chế cần có chính sách thời gian riêng và được kiểm thử trong điều kiện đồng hồ lệch.

### Dấu thời gian tin cậy

Khi xác minh chữ ký của một tài liệu hoặc gói phát hành được tạo trong quá khứ, thời điểm hiện tại không nhất thiết là thời điểm cần dùng để đánh giá chứng chỉ ký. Một dấu thời gian tin cậy có thể cung cấp bằng chứng rằng chữ ký tồn tại tại một thời điểm cụ thể.

Việc xác minh lịch sử cần kiểm tra dấu thời gian, chuỗi tin cậy và trạng thái chứng chỉ theo quy tắc áp dụng tại thời điểm liên quan. Không nên chỉ dùng đồng hồ hiện tại để kết luận một chữ ký lịch sử hợp lệ hay không.

## 10. Xử lý khi đồng hồ không đáng tin cậy

Nếu hệ thống phát hiện đồng hồ lệch vượt giới hạn, cần có hành vi được xác định trước. Không nên âm thầm tăng dung sai hoặc bỏ qua kiểm tra thời hạn.

Các lựa chọn chính sách có thể gồm:

- Từ chối xác minh và yêu cầu khôi phục đồng bộ thời gian.
- Tạm dừng các thao tác nhạy cảm cho đến khi có nguồn thời gian đáng tin cậy.
- Chuyển sang nguồn thời gian dự phòng đã được phê duyệt.
- Cho phép một dung sai dự phòng rất nhỏ trong phạm vi được phê duyệt, đồng thời ghi nhận và cảnh báo.
- Với thiết bị ngoại tuyến, dùng một cơ chế quản lý thời gian hoặc xác thực riêng đã được đánh giá rủi ro, thay vì bỏ qua Validity.

Cần phân biệt lỗi dịch vụ thời gian với chứng chỉ thực sự hết hạn. Log và thông báo nên cho biết thời điểm máy đang dùng, nguồn thời gian, offset ước tính, notBefore, notAfter và chính sách dung sai đã áp dụng. Không ghi bí mật hoặc dữ liệu nhạy cảm không cần thiết.

### Fail closed hay tiếp tục hoạt động?

Với dịch vụ có mức bảo đảm cao, nếu không thể xác định thời gian đủ tin cậy, từ chối xác minh có thể là lựa chọn an toàn hơn. Với một số thiết bị hoặc hệ thống có yêu cầu sẵn sàng đặc biệt, tổ chức có thể định nghĩa chế độ dự phòng giới hạn.

Quyết định cần dựa trên hậu quả của việc chấp nhận chứng chỉ sai thời điểm so với hậu quả của việc từ chối kết nối. Chính sách phải được phê duyệt, giới hạn rõ, giám sát và có điều kiện thoát khỏi chế độ dự phòng.

Không nên dùng “bỏ qua lỗi thời hạn” như một cách khôi phục dịch vụ chung. Điều đó có thể biến lỗi đồng hồ thành đường vượt kiểm tra chứng chỉ.

## 11. Ví dụ phân tích ranh giới

Giả sử chứng chỉ có:

- notBefore: 12:00:00 UTC.
- notAfter: 18:00:00 UTC.
- Chính sách dung sai: 30 giây ở mỗi phía.

Khoảng chấp nhận theo chính sách là 11:59:30 đến 18:00:30 UTC, bao gồm hai ranh giới theo cách biểu diễn trên.

| Thời điểm đồng hồ máy xác minh | Kết quả theo chính sách ví dụ | Giải thích |
|---|---|---|
| 11:59:20 | Từ chối | Sớm hơn ranh giới đã mở rộng |
| 11:59:30 | Chấp nhận | Đúng ranh giới sớm được dung sai |
| 11:59:50 | Chấp nhận | Nằm trong khoảng dung sai trước notBefore |
| 12:00:00 | Chấp nhận | Đúng notBefore |
| 17:59:59 | Chấp nhận | Nằm trong khoảng hiệu lực |
| 18:00:00 | Chấp nhận | Đúng notAfter |
| 18:00:20 | Chấp nhận | Nằm trong khoảng dung sai sau notAfter |
| 18:00:30 | Chấp nhận | Đúng ranh giới muộn được dung sai |
| 18:00:31 | Từ chối | Muộn hơn ranh giới đã mở rộng |

Ví dụ chỉ minh họa một chính sách dung sai đối xứng. Một hệ thống có thể dùng dung sai khác nhau hoặc không cho phép dung sai sau notAfter. Kết quả thực tế phải theo cấu hình đã được xác định và kiểm thử.

### Phân tích theo thời gian tham chiếu

Giả sử thời gian tham chiếu là 11:59:40 UTC, nhưng đồng hồ máy xác minh chạy nhanh 20 giây và báo 12:00:00 UTC. Bộ xác minh không biết chính xác thời gian tham chiếu nếu không có thông tin offset đáng tin cậy. Nếu chỉ dùng đồng hồ cục bộ và không có dung sai, chứng chỉ được chấp nhận sớm hơn thời điểm tham chiếu.

Dung sai 30 giây có thể giúp giảm lỗi từ chối khi đồng hồ chạy nhanh hoặc chậm nhẹ, nhưng nó không làm cho thời điểm cục bộ trở thành thời gian chính xác. Muốn kết luận chắc chắn hơn, hệ thống phải cải thiện nguồn thời gian và giám sát offset.

## 12. Kiểm thử chính sách clock skew

Kiểm thử cần bao phủ ranh giới, hướng lệch và trạng thái nguồn thời gian. Không chỉ kiểm tra một trường hợp chứng chỉ hợp lệ ở giữa khoảng.

### Kiểm thử ranh giới

Với dung sai sớm \(\delta_{early}\) và dung sai muộn \(\delta_{late}\), nên kiểm tra:

- Thời điểm ngay trước notBefore - δ_early: phải bị từ chối.
- Đúng notBefore - δ_early: kết quả theo chính sách ranh giới đã chọn.
- Nằm trong khoảng dung sai trước notBefore: chỉ chấp nhận nếu chính sách cho phép.
- Đúng notBefore: phải được xem là trong khoảng hiệu lực.
- Nằm giữa notBefore và notAfter: phải qua kiểm tra thời hạn.
- Đúng notAfter: phải được xem là trong khoảng hiệu lực.
- Nằm trong khoảng dung sai sau notAfter: chỉ chấp nhận nếu chính sách cho phép.
- Ngay sau notAfter + δ_late: phải bị từ chối.

### Kiểm thử sai lệch đồng hồ

- Đồng hồ nhanh hơn nguồn tham chiếu một lượng nhỏ.
- Đồng hồ chậm hơn nguồn tham chiếu một lượng nhỏ.
- Sai lệch vượt giới hạn dung sai.
- Đồng hồ ngừng đồng bộ hoặc nguồn thời gian không khả dụng.
- Đồng hồ nhảy tiến hoặc lùi sau thao tác chỉnh giờ.
- Máy ảo được khôi phục từ snapshot.
- Thời gian không hợp lệ hoặc không thể phân tích.
- Các nút trong cùng hệ thống có offset khác nhau.

### Kiểm thử các thành phần liên quan

- CRL hoặc OCSP mới và cũ ở các ranh giới thời gian.
- Chứng chỉ được gia hạn có khoảng chồng lấn giữa chứng chỉ cũ và mới.
- Dấu thời gian của chữ ký lịch sử.
- Token hoặc challenge có thời hạn riêng.
- Cache kết quả xác minh khi đồng hồ thay đổi.
- Hành vi khi dịch vụ thời gian phục hồi sau một khoảng gián đoạn.

Không nên chỉ dùng sleep thật để kiểm tra thời gian vì kết quả phụ thuộc môi trường và khó tái lập. Nên sử dụng một nguồn thời gian có thể điều khiển trong kiểm thử hoặc cơ chế giả lập thời điểm được kiểm soát. Cách triển khai cụ thể phụ thuộc hệ thống, nhưng bài kiểm thử phải cho phép đặt chính xác thời điểm và offset.

## 13. Những sai lầm thường gặp

**Đặt dung sai rất lớn để mọi chứng chỉ đều qua kiểm tra.** Điều này mở rộng đáng kể thời gian chấp nhận chứng chỉ hết hạn hoặc chưa đến thời điểm hiệu lực.

**Nhầm múi giờ với clock skew.** Chuyển đổi UTC sang giờ địa phương chỉ thay cách hiển thị. Cần kiểm tra việc phân tích và chuyển đổi thay vì tăng dung sai.

**Dùng đồng hồ đơn điệu để so sánh với notBefore và notAfter.** Đồng hồ đơn điệu phù hợp đo khoảng thời gian, không biểu diễn trực tiếp thời điểm lịch tuyệt đối.

**Dùng wall clock để đo timeout khi đồng hồ có thể bị chỉnh.** Thay đổi lịch giờ có thể làm thời lượng tính ra sai; dùng đồng hồ đơn điệu cho khoảng thời gian.

**Chỉ kiểm tra notBefore.** Chứng chỉ hết hạn vẫn phải bị từ chối theo chính sách; kiểm tra một ranh giới không đủ.

**Áp dụng cùng dung sai cho Validity, CRL, OCSP và token.** Các dữ liệu có thời hạn khác nhau cần chính sách thời gian và freshness riêng.

**Không giám sát nguồn thời gian.** Dung sai có thể che giấu lỗi đồng bộ kéo dài nếu không có cảnh báo offset.

**Coi chứng chỉ mới được phát hành là luôn dùng được ngay ở mọi nơi.** notBefore, độ trễ phân phối và đồng hồ của các nút có thể tạo ra khác biệt. Quy trình triển khai cần kiểm thử thời điểm bắt đầu và khoảng chuyển đổi.

**Chỉnh đồng hồ thủ công mà không ghi nhận.** Thay đổi đột ngột có thể ảnh hưởng đến chứng chỉ, token, log, giao dịch và các cơ chế chống phát lại.

## 14. Checklist review chính sách thời gian

Trước khi đưa xác minh chứng chỉ vào vận hành, hãy kiểm tra:

- [ ] notBefore và notAfter được phân tích theo định dạng chứng chỉ và chuyển thành thời điểm UTC?
- [ ] Hệ thống so sánh thời điểm tuyệt đối thay vì chuỗi ngày giờ đã định dạng?
- [ ] Đồng hồ wall clock được đồng bộ từ nguồn thời gian đáng tin cậy?
- [ ] Offset và trạng thái đồng bộ được giám sát, có cảnh báo khi vượt ngưỡng?
- [ ] Dung sai có giá trị nhỏ nhất cần thiết dựa trên dữ liệu đo thực tế?
- [ ] Dung sai trước notBefore và sau notAfter đã được đánh giá riêng?
- [ ] Chính sách có giới hạn trên cho phép bù sai lệch và hành vi khi vượt giới hạn?
- [ ] Dịch vụ nhạy cảm có từ chối hoặc tạm dừng khi thời gian không đáng tin cậy?
- [ ] Đồng hồ đơn điệu được dùng cho timeout, còn wall clock UTC được dùng cho mốc chứng chỉ?
- [ ] Kiểm tra CRL/OCSP freshness có chính sách riêng?
- [ ] Dấu thời gian lịch sử được đánh giá theo thời điểm tin cậy thay vì mặc định dùng giờ hiện tại?
- [ ] Kiểm thử bao phủ hai ranh giới, cả hai hướng lệch và tình huống nguồn thời gian lỗi?
- [ ] Log ghi đủ thông tin chẩn đoán nhưng không tiết lộ khóa hoặc bí mật?
- [ ] Dung sai và nguồn thời gian có chủ sở hữu, lý do và lịch đánh giá lại?

## 15. Bài tập phân tích

Một hệ thống xác minh chứng chỉ cho nhiều dịch vụ. Một số máy có đồng hồ chạy nhanh khoảng một phút sau khi khởi động; một số thiết bị ngoại tuyến có thể chậm nhiều phút. Nhóm vận hành đề xuất tăng dung sai chung lên mười phút để tránh lỗi kết nối.

Hãy phân tích:

1. Dung sai mười phút có thể khiến chứng chỉ được chấp nhận sớm hoặc muộn đến mức nào?
2. Vì sao tăng dung sai không sửa được nguồn thời gian sai?
3. Nên phân loại các máy theo chất lượng đồng hồ và yêu cầu dịch vụ ra sao?
4. Cần bổ sung giám sát nào để phát hiện máy chưa đồng bộ?
5. Dịch vụ có yêu cầu bảo đảm cao nên xử lý thế nào khi đồng hồ lệch vượt giới hạn?
6. Vì sao không dùng cùng một dung sai cho notBefore, notAfter, OCSP và token?
7. Khi xác minh một chữ ký tài liệu từ quá khứ, cần thông tin thời gian nào?
8. Cần thiết kế bài kiểm thử nào để chứng minh hệ thống từ chối đúng ngoài khoảng dung sai?

**Gợi ý tự kiểm tra:**

- Dung sai mười phút có thể mở rộng khoảng chấp nhận thêm tối đa mười phút ở mỗi phía nếu cấu hình đối xứng.
- Đồng hồ sai cần được đồng bộ hoặc xử lý theo trạng thái lỗi; dung sai chỉ thay đổi phép so sánh.
- Thiết bị ngoại tuyến cần chính sách riêng và không nên được cấp một khoảng dung sai không giới hạn.
- Cần đo offset, giám sát nguồn, phát hiện mất đồng bộ và kiểm thử sau khi khôi phục snapshot.
- Dịch vụ nhạy cảm có thể từ chối xác minh khi không có thời gian đáng tin cậy.
- CRL, OCSP, token và dấu thời gian có ngữ nghĩa freshness hoặc thời điểm riêng.
- Chữ ký lịch sử cần được đánh giá theo dấu thời gian tin cậy và chính sách xác minh tại thời điểm liên quan.
- Bài kiểm thử cần đặt thời gian chính xác quanh các ranh giới đã mở rộng và kiểm tra cả trường hợp ngay ngoài ranh giới.

Kiểm tra thời điểm chứng chỉ có hiệu lực phụ thuộc vào chất lượng đồng hồ của bên xác minh. Một khoảng dung sai nhỏ có thể xử lý sai lệch bình thường, nhưng nó cũng mở rộng thời gian chấp nhận chứng chỉ. Hệ thống cần ưu tiên đồng bộ UTC đáng tin cậy, giám sát offset, tách biệt chính sách Validity với freshness của dữ liệu khác và kiểm thử đầy đủ các ranh giới. Khi thời gian không còn đáng tin cậy, cần xử lý trạng thái đồng hồ theo chính sách thay vì âm thầm bỏ qua thời hạn chứng chỉ.
