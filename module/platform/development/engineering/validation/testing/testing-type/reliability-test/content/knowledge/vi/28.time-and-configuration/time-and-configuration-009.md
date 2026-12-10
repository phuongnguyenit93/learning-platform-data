# Xác minh phục hồi sau khi thời gian hoặc cấu hình được sửa

Sửa đồng hồ hoặc cấu hình chỉ là bước đầu của quá trình khôi phục. Một máy chủ có thể hiển thị giờ đúng nhưng các dịch vụ vẫn giữ dữ liệu cấu hình cũ; một thay đổi cấu hình có thể đã được triển khai nhưng chưa có hiệu lực trên tất cả nút; hàng đợi và tác vụ định kỳ có thể vẫn chứa công việc bị trễ hoặc được lên lịch sai. Vì vậy, cần kiểm tra cả trạng thái hạ tầng, hành vi ứng dụng, dữ liệu và các phụ thuộc sau khi sửa.

Bài học thuộc chương **Thời gian và cấu hình**, trong module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Module tập trung vào kiểm thử độ tin cậy qua SLI/SLO, chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Người học cần xây dựng kịch bản đo lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu và xác minh bằng chứng phục hồi theo RTO/RPO. Với chủ đề này, mục tiêu là chứng minh hệ thống đã trở lại trạng thái hoạt động đúng sau khi thời gian hoặc cấu hình sai được khắc phục, đồng thời phát hiện các tác động còn tồn đọng.

Sau bài học, người học có thể:

- Phân biệt khôi phục đồng hồ, khôi phục cấu hình và khôi phục hành vi nghiệp vụ.
- Xác định các thành phần chịu ảnh hưởng của sai lệch thời gian hoặc cấu hình.
- Thiết kế kiểm thử trước và sau sửa đổi, bao gồm kiểm thử lan truyền cấu hình, failover và chạy ổn định dài hạn.
- Xác minh tác vụ định kỳ, hạn dùng, lease, token, chứng thư, log và dữ liệu sau khôi phục.
- Thu thập bằng chứng để đánh giá SLI/SLO, RTO và RPO.

## 1. Vì sao sửa xong chưa có nghĩa là đã phục hồi

Thời gian và cấu hình là đầu vào chung của nhiều thành phần. Một sai lệch nhỏ ở một nút có thể làm các thành phần khác đưa ra quyết định khác nhau. Ví dụ, một nút có đồng hồ chạy nhanh có thể coi token đã hết hạn trong khi nút khác vẫn chấp nhận token đó. Một dịch vụ dùng cấu hình timeout cũ có thể tiếp tục ngắt kết nối quá sớm dù cấu hình trung tâm đã được sửa.

Quá trình phục hồi cần được xem xét ở ba lớp:

| Lớp | Điều cần khôi phục | Ví dụ bằng chứng |
| --- | --- | --- |
| Hạ tầng và runtime | Đồng hồ, nguồn đồng bộ, múi giờ, phiên bản cấu hình và trạng thái tiến trình | Độ lệch đồng hồ, nguồn thời gian, phiên bản và checksum cấu hình, trạng thái dịch vụ |
| Hành vi ứng dụng | Quy tắc timeout, lịch chạy, xác thực, retry, lease và xử lý sự kiện | Kết quả request, lần chạy scheduler, log có tương quan, trạng thái phụ thuộc |
| Dữ liệu và nghiệp vụ | Bản ghi, sự kiện, tác vụ chờ và kết quả đã phát sinh trong thời gian lỗi | Đối soát dữ liệu, event ID, số lượng tác vụ, trạng thái giao dịch |

Chỉ kiểm tra một lệnh hiển thị giờ hoặc một màn hình cấu hình là chưa đủ. Hệ thống có thể báo đồng hồ đã đồng bộ trong khi ứng dụng vẫn dùng cache cũ; cấu hình mới có thể được lưu nhưng chưa được tiến trình nạp; hoặc tiến trình đã nạp cấu hình nhưng dữ liệu phát sinh trong thời gian lỗi vẫn chưa được xử lý.

Một tiêu chí phục hồi tốt phải trả lời được ba câu hỏi: hệ thống hiện đang dùng đúng thời gian và cấu hình nào; các hành vi bị ảnh hưởng đã trở lại đúng chưa; và những tác động phát sinh trong khoảng thời gian lỗi đã được giải quyết hay chưa.

## 2. Xác định phạm vi ảnh hưởng trước khi xác minh

Trước khi sửa hoặc kiểm thử sau sửa, cần lập bản đồ các thành phần phụ thuộc vào thời gian và cấu hình. Phạm vi không chỉ gồm máy chủ phát hiện lỗi đầu tiên. Cần xét các nút dự phòng, worker, cơ sở dữ liệu, message broker, gateway, dịch vụ xác thực, scheduler, hệ thống giám sát và các dịch vụ bên ngoài.

### Các tác động phổ biến của sai lệch thời gian

- **Timeout và deadline:** một nút có thể hết thời gian chờ sớm hoặc muộn hơn các nút khác, gây retry không cần thiết hoặc giữ tài nguyên quá lâu.
- **Token và chứng thư:** thời điểm bắt đầu hiệu lực và hết hạn của token, chứng thư TLS hoặc khóa ký có thể bị đánh giá sai.
- **Lease và distributed lock:** đồng hồ không nhất quán có thể làm lease hết hạn quá sớm, quá muộn hoặc khiến hai chủ thể cùng tin rằng mình đang giữ quyền sở hữu.
- **Scheduler và tác vụ định kỳ:** tác vụ có thể bị bỏ lỡ, chạy lặp hoặc chạy dồn sau khi đồng hồ nhảy tiến hoặc lùi.
- **TTL và dữ liệu hết hạn:** cache, session, bản ghi tạm hoặc dữ liệu có thời hạn có thể bị xóa quá sớm hoặc tồn tại quá lâu.
- **Log và tracing:** dấu thời gian không đồng nhất gây khó khăn khi sắp xếp sự kiện và dựng lại trình tự sự cố.
- **Replication và đối soát:** hệ thống dựa vào timestamp có thể xử lý sai sự kiện đến muộn hoặc ghi nhận thứ tự không đúng.

### Các tác động phổ biến của cấu hình sai

- Timeout, retry, circuit breaker hoặc giới hạn kết nối không phù hợp.
- Địa chỉ dịch vụ, endpoint, thông tin xác thực hoặc tham số kết nối trỏ đến môi trường sai.
- Feature flag, chính sách định tuyến hoặc giới hạn tài nguyên không đồng nhất giữa các nút.
- Cấu hình đã sửa ở kho trung tâm nhưng chưa được phân phối, nạp lại hoặc áp dụng sau restart.
- Cache cấu hình hoặc biến môi trường của tiến trình vẫn giữ giá trị cũ.
- Một phần cụm đã nhận cấu hình mới trong khi phần còn lại vẫn dùng phiên bản trước.

Hãy lập danh sách thành phần và mối quan hệ phụ thuộc, ghi rõ thành phần nào sở hữu cấu hình, thành phần nào tiêu thụ cấu hình và cách quan sát phiên bản hiệu lực. Với thời gian, ghi rõ nguồn thời gian, cơ chế đồng bộ và ứng dụng dùng đồng hồ hệ thống hay đồng hồ monotonic cho từng loại phép đo.

## 3. Phân biệt thời gian thực và thời gian đo khoảng

Hai loại đồng hồ thường có vai trò khác nhau:

- **Đồng hồ thời gian thực (wall clock)** biểu diễn ngày giờ theo lịch. Nó phù hợp cho timestamp cần đối chiếu với lịch, thời hạn, chứng thư và báo cáo.
- **Đồng hồ monotonic** chỉ tiến theo một trục thời gian dùng để đo khoảng thời gian. Nó phù hợp cho deadline, timeout và đo độ trễ vì không bị đảo ngược khi đồng hồ lịch được chỉnh.

Không nên tính thời lượng bằng cách lấy hai timestamp wall clock rồi trừ nhau nếu đồng hồ có thể được đồng bộ hoặc điều chỉnh trong lúc đo. Một bước chỉnh đồng hồ lùi có thể khiến thời lượng tính ra âm; bước chỉnh tiến có thể khiến thời lượng bị phóng đại. Với phép đo thời gian thực thi trong một tiến trình, hãy dùng đồng hồ monotonic theo API của nền tảng.

Timestamp wall clock vẫn cần thiết cho log và đối soát giữa nhiều hệ thống, nhưng không nên coi chúng là bằng chứng tuyệt đối về thứ tự nhân quả. Khi cần xác định thứ tự sự kiện, hãy kết hợp timestamp với sequence number, event ID, trace span, offset của log hoặc cơ chế đồng bộ thứ tự phù hợp. Hai sự kiện có timestamp gần nhau hoặc bằng nhau không nhất thiết xảy ra đồng thời.

### Múi giờ và thay đổi lịch

Nên lưu thời điểm sự kiện dưới dạng UTC hoặc một biểu diễn có offset rõ ràng; chỉ chuyển sang múi giờ địa phương ở lớp hiển thị hoặc khi áp dụng quy tắc nghiệp vụ theo lịch địa phương. Tên múi giờ nên dùng định danh vùng chuẩn như Asia/Ho_Chi_Minh, thay vì chỉ lưu một độ lệch cố định, vì quy tắc lịch có thể thay đổi theo vùng và theo thời gian.

Khi kiểm thử thay đổi múi giờ hoặc dữ liệu quy tắc DST, cần xét hai tình huống:

- Một giờ địa phương có thể không tồn tại khi đồng hồ chuyển tiến.
- Một giờ địa phương có thể xuất hiện hai lần khi đồng hồ chuyển lùi.

Ứng dụng cần có quy tắc rõ ràng cho thời điểm bị thiếu hoặc bị lặp, đặc biệt với lịch thanh toán, đặt chỗ và tác vụ định kỳ. Không được giả định mọi ngày đều có cùng số giờ hoặc mọi giờ địa phương đều ánh xạ đến duy nhất một thời điểm UTC.

## 4. Quy trình xác minh sau khi sửa thời gian

Việc đồng bộ thời gian thường dựa vào nguồn thời gian đáng tin cậy và một cơ chế điều chỉnh có kiểm soát. Cần xác minh đồng hồ trên toàn bộ nút liên quan, không chỉ máy chủ điều phối hoặc một nút đang hoạt động.

Một quy trình có thể thực hiện như sau:

1. **Ghi nhận trạng thái trước sửa:** lưu thời điểm quan sát, độ lệch so với nguồn tham chiếu, nguồn đồng bộ, trạng thái đồng bộ và các nút chịu ảnh hưởng.
2. **Xác định nguồn chuẩn:** xác minh nguồn thời gian được phê duyệt, đường truyền đến nguồn đó và cấu hình đồng bộ trên từng nút.
3. **Áp dụng điều chỉnh có kiểm soát:** chọn cách điều chỉnh phù hợp với độ lệch và đặc tính hệ điều hành. Việc nhảy đồng hồ tiến hoặc lùi đột ngột có thể ảnh hưởng đến lease, scheduler, log và ứng dụng đang chạy.
4. **Xác minh đồng bộ trên tất cả nút:** kiểm tra offset, trạng thái nguồn, độ ổn định và khả năng tiếp tục đồng bộ. Không chỉ dựa vào một dòng báo “synchronized”.
5. **Kiểm tra ứng dụng:** xác minh timeout, token, chứng thư, lease, scheduler, TTL và log có hành vi đúng sau điều chỉnh.
6. **Đối soát công việc trong khoảng lỗi:** tìm tác vụ bị bỏ lỡ, chạy trùng, hết hạn sai hoặc đang chờ; xử lý theo quy tắc idempotency và nghiệp vụ.
7. **Chạy quan sát kéo dài:** theo dõi độ lệch, lỗi đồng bộ, độ trễ, retry và các chỉ số nghiệp vụ qua nhiều chu kỳ lịch.

Ngưỡng độ lệch chấp nhận được phụ thuộc vào hệ thống. Một ứng dụng ghi log có thể chấp nhận độ lệch lớn hơn hệ thống điều phối lease hoặc xử lý giao dịch nhạy với thời gian. Tiêu chí cần được xác định trước kiểm thử, theo yêu cầu nghiệp vụ và cam kết dịch vụ. Không chọn một con số chung cho mọi hệ thống.

### Kiểm tra hành vi sau khi đồng hồ được sửa

| Thành phần | Cách kiểm tra | Kết quả cần xác minh |
| --- | --- | --- |
| Timeout và deadline | Gửi request có thời gian xử lý đã biết; đo bằng đồng hồ monotonic | Timeout xảy ra trong giới hạn thiết kế, không phụ thuộc bước nhảy wall clock |
| Token và chứng thư | Kiểm tra token trước/sau thời điểm hiệu lực và chứng thư gần thời điểm hết hạn | Quy tắc not-before/expiry được áp dụng nhất quán trên các nút |
| Lease và lock | Giữ, gia hạn, hết hạn và giành lại lease trong môi trường thử nghiệm | Không có hai chủ thể cùng được xác nhận sở hữu trong cùng khoảng hiệu lực |
| Scheduler | Kiểm tra tác vụ trước, trong và sau mốc lịch bị ảnh hưởng | Không bỏ sót hoặc chạy lặp ngoài chính sách đã định |
| TTL và cache | Tạo dữ liệu có thời hạn ngắn, quan sát hết hạn và làm mới | Thời điểm hết hạn phù hợp với chính sách và không xóa nhầm dữ liệu |
| Log và tracing | Tạo một luồng request qua nhiều dịch vụ | Có thể liên kết sự kiện bằng trace ID và xác định thứ tự bằng dữ liệu bổ sung |
| Replication và event | Phát sự kiện có timestamp và sequence number đã biết | Không mất, nhân đôi hoặc đảo thứ tự xử lý ngoài hợp đồng |

## 5. Quy trình xác minh sau khi sửa cấu hình

Khôi phục cấu hình cần chứng minh rằng giá trị mong muốn đã trở thành giá trị hiệu lực trên tất cả thành phần liên quan. Có thể dùng một quy trình gồm các bước:

1. **Chốt phiên bản chuẩn:** xác định bản cấu hình được phê duyệt, mã thay đổi, người sở hữu và các tham số cần khôi phục.
2. **Lưu bằng chứng trước thay đổi:** ghi phiên bản, checksum hoặc dấu vân tay cấu hình, giá trị hiệu lực và phạm vi triển khai.
3. **Triển khai theo phạm vi nhỏ:** áp dụng trên một nút hoặc nhóm canary nếu kiến trúc cho phép; kiểm tra hành vi trước khi mở rộng.
4. **Xác minh lan truyền:** kiểm tra từng nút, worker và tiến trình. So sánh desired state với effective state, phiên bản và checksum.
5. **Xác minh nạp cấu hình:** xác nhận ứng dụng đã reload hoặc restart đúng cách; nếu cần restart, kiểm tra health check và khả năng nhận tải sau khi khởi động.
6. **Kiểm tra cache và phụ thuộc:** xác minh cache cấu hình, secret, service discovery, gateway và dịch vụ phụ thuộc không giữ giá trị cũ.
7. **Kiểm thử hành vi:** chạy request đại diện cho các luồng quan trọng và xác minh timeout, retry, routing, giới hạn tải hoặc chính sách đã sửa.
8. **Quan sát hội tụ:** tiếp tục theo dõi cho đến khi toàn bộ cụm dùng cùng phiên bản và các chỉ số ổn định.

Không nên chỉ dựa vào trạng thái “deploy thành công” của công cụ triển khai. Một thay đổi có thể được ghi thành công vào kho cấu hình nhưng tiến trình không nạp được; một số nút có thể bị mất kết nối và chưa nhận bản cập nhật. Hệ thống nên cung cấp cách truy vấn phiên bản cấu hình hiệu lực từ từng nút hoặc qua telemetry có định danh nút.

### Kiểm tra tính nhất quán cấu hình

| Thuộc tính | Cách xác minh | Dấu hiệu đạt |
| --- | --- | --- |
| Phiên bản mong muốn | Đối chiếu mã phiên bản hoặc revision đã phê duyệt | Tất cả thành phần mục tiêu tham chiếu đúng revision |
| Nội dung cấu hình | So sánh checksum hoặc tập tham số hiệu lực | Không có khác biệt ngoài ngoại lệ đã được phê duyệt |
| Trạng thái nạp | Kiểm tra thời điểm nạp, kết quả parse và trạng thái reload | Không có lỗi parse hoặc tiến trình dùng cấu hình cũ |
| Phạm vi triển khai | Đối chiếu danh sách nút/worker với inventory của cụm | Không còn nút mục tiêu bị bỏ sót |
| Phụ thuộc cấu hình | Kiểm tra secret, endpoint, feature flag và cache liên quan | Các phụ thuộc cùng phản ánh phiên bản tương thích |
| Hành vi runtime | Gọi luồng nghiệp vụ đại diện | Kết quả phù hợp với chính sách mới |

Nếu cấu hình chứa secret hoặc dữ liệu nhạy cảm, bằng chứng nên lưu phiên bản, checksum và trạng thái áp dụng thay vì sao chép giá trị bí mật vào log hoặc báo cáo kiểm thử.

## 6. Khôi phục tác động tồn đọng trong thời gian lỗi

Sau khi thời gian hoặc cấu hình đã đúng, hệ thống vẫn có thể còn công việc chưa được xử lý. Đây là phần dễ bị bỏ qua khi chỉ kiểm tra health check.

Ví dụ:

- Scheduler không chạy trong một khoảng thời gian và để lại các tác vụ đến hạn.
- Scheduler chạy lại sau khi đồng hồ được chỉnh tiến và phát sinh nhiều lần thực thi.
- Một worker dùng cấu hình cũ đã gửi thông điệp với retry policy khác.
- Token hoặc session bị đánh dấu hết hạn sai, làm người dùng phải xác thực lại.
- Cache hoặc TTL bị xóa nhầm, khiến tải dồn về cơ sở dữ liệu sau khi sửa.
- Một số nút dùng endpoint cũ và ghi dữ liệu sang hệ thống không còn là nguồn chuẩn.

Trước khi phát lại hoặc xử lý bù, cần phân loại tác động:

1. **Công việc chưa bắt đầu:** có thể đưa lại vào hàng đợi nếu vẫn còn hiệu lực.
2. **Công việc đã bắt đầu nhưng chưa hoàn tất:** cần tra cứu trạng thái trước khi retry để tránh tạo side effect trùng.
3. **Công việc đã hoàn tất nhưng thiếu xác nhận:** đối chiếu dữ liệu đích hoặc operation ID trước khi phát lại.
4. **Công việc đã hết hiệu lực:** áp dụng quy tắc nghiệp vụ để hủy, bỏ qua hoặc xử lý bù.
5. **Dữ liệu đã ghi sai:** xác định nguồn dữ liệu có thẩm quyền, lập kế hoạch sửa và giữ lại dấu vết kiểm toán.

Các thao tác replay hoặc bù trừ phải có idempotency key, event ID hoặc cơ chế deduplication phù hợp. Không nên xóa hàng đợi, reset offset hoặc chạy lại toàn bộ tác vụ chỉ để làm cho dashboard trở về màu xanh. Cần ghi nhận số lượng công việc được phát lại, bỏ qua, bù trừ và còn tồn đọng.

Với quy trình nhiều dịch vụ, kiểm tra trạng thái từng bước và các hành động bù trừ. Nếu một bước đã hoàn tất còn bước sau chưa chạy, tiếp tục quy trình từ điểm an toàn đã ghi nhận. Nếu không thể tiếp tục, thực hiện hành động bù trừ đã thiết kế và xác minh kết quả cuối ở tất cả hệ thống liên quan.

## 7. Thiết kế fault injection cho thời gian và cấu hình

Kiểm thử phục hồi nên tái tạo lỗi trong môi trường có kiểm soát. Mỗi thử nghiệm cần xác định phạm vi tác động, điều kiện dừng, dữ liệu kiểm thử, tiêu chí thành công và cách khôi phục môi trường. Không đưa thay đổi đồng hồ hoặc cấu hình gây ảnh hưởng diện rộng vào môi trường sản xuất nếu chưa có quy trình phê duyệt và giới hạn blast radius.

| Kịch bản | Cách tạo lỗi có kiểm soát | Điều cần xác minh sau sửa | Bằng chứng |
| --- | --- | --- | --- |
| Một nút lệch giờ so với cụm | Dùng môi trường thử nghiệm để tạo offset có giới hạn | Nút hội tụ về ngưỡng cho phép; lease và xác thực hoạt động nhất quán | Offset theo nút, log đồng bộ, kết quả lease và request |
| Nguồn thời gian tạm thời không truy cập được | Chặn kết nối đến nguồn thời gian trong thời lượng kiểm thử | Cảnh báo xuất hiện; khi kết nối lại, đồng hồ đồng bộ ổn định | Trạng thái nguồn, thời gian mất đồng bộ và thời gian phục hồi |
| Đồng hồ nhảy tiến hoặc lùi | Mô phỏng điều chỉnh thời gian trong sandbox | Timeout vẫn đo bằng monotonic; scheduler và TTL xử lý theo chính sách | Độ trễ đo được, lịch chạy, event ID và bản ghi hết hạn |
| Thay đổi múi giờ hoặc quy tắc lịch | Dùng dữ liệu lịch thử nghiệm có giờ thiếu hoặc giờ lặp | Tác vụ theo lịch không mất hoặc chạy trùng ngoài quy tắc | Lịch UTC, múi giờ áp dụng và số lần thực thi |
| Cấu hình chỉ cập nhật một phần cụm | Cố ý giữ một nút ở revision cũ | Hệ thống phát hiện lệch phiên bản và không báo phục hồi hoàn tất | Revision/checksum từng nút, cảnh báo và trạng thái hội tụ |
| Ứng dụng không reload cấu hình | Làm reload thất bại trong môi trường thử nghiệm | Lỗi được phát hiện; tiến trình không âm thầm dùng cấu hình cũ | Log reload, effective config và health check |
| Cache cấu hình bị cũ | Giữ cache ở phiên bản trước trong một khoảng kiểm thử | Cache được làm mới hoặc bị vô hiệu hóa theo chính sách | Revision cache, thời gian refresh và kết quả request |
| Failover trong lúc đang cập nhật | Chuyển vai trò nút khi rollout chưa hoàn tất | Nút mới hoạt động dùng cấu hình tương thích và dữ liệu nhất quán | Lịch sử failover, revision hiệu lực và đối soát dữ liệu |
| Scheduler bị gián đoạn rồi phục hồi | Dừng worker qua một số chu kỳ lịch | Công việc được xử lý bù có kiểm soát, không tạo hiệu ứng lặp | Số job đến hạn, số job replay, số job trùng và trạng thái cuối |
| Thay đổi cấu hình gây quá tải | Hạ giới hạn tài nguyên hoặc thay timeout trong sandbox | Rollback hoặc sửa cấu hình phục hồi tải và độ trễ | CPU, queue depth, latency, error rate và thời gian hội tụ |

### Trình tự thực hiện một bài kiểm thử

1. Ghi baseline: phiên bản cấu hình, offset đồng hồ, trạng thái dịch vụ, tải, hàng đợi và dữ liệu nghiệp vụ.
2. Tạo một lỗi có phạm vi xác định và gắn mã thử nghiệm với trace/log.
3. Xác nhận lỗi đã tạo ra tác động dự kiến; nếu không, đánh dấu thử nghiệm không hợp lệ thay vì kết luận hệ thống đã chịu lỗi tốt.
4. Thực hiện sửa thời gian hoặc cấu hình theo runbook.
5. Kiểm tra trạng thái kỹ thuật trên tất cả nút và thành phần phụ thuộc.
6. Chạy kiểm thử nghiệp vụ, đối soát dữ liệu và kiểm tra các tác vụ tồn đọng.
7. Thực hiện failover nếu kịch bản yêu cầu, sau đó xác minh nút nhận vai trò mới cũng dùng trạng thái đúng.
8. Chạy soak test đủ lâu để bao phủ nhiều chu kỳ scheduler, đồng bộ, refresh cache và xử lý hàng đợi.
9. Lưu bằng chứng, so sánh với baseline và xác định thử nghiệm đạt hay không đạt theo tiêu chí đặt trước.

## 8. SLI/SLO và tiêu chí chấp nhận phục hồi

Một hệ thống có thể trở lại trạng thái healthy nhưng vẫn có độ trễ cao, queue backlog lớn hoặc dữ liệu chưa được đối soát. Vì vậy, cần kết hợp chỉ số hạ tầng và chỉ số nghiệp vụ.

| SLI | Cách đo | Điều cần quan sát sau sửa |
| --- | --- | --- |
| Độ lệch đồng hồ | Offset giữa từng nút và nguồn tham chiếu | Tất cả nút nằm trong ngưỡng đã định và ổn định |
| Tính sẵn sàng nguồn thời gian | Tỷ lệ thời gian nguồn đồng bộ khả dụng | Không còn cảnh báo mất nguồn kéo dài |
| Độ hội tụ cấu hình | Thời gian từ lúc phát hành đến khi mọi nút dùng revision mục tiêu | Cụm hội tụ trong mục tiêu đã công bố |
| Tỷ lệ lỗi nạp cấu hình | Số lần reload/parse thất bại trên tổng lần áp dụng | Không còn lỗi chưa xử lý |
| Scheduler lag | Khoảng trễ giữa thời điểm job đến hạn và lúc bắt đầu/chạy xong | Backlog được giải quyết theo chính sách |
| Tỷ lệ job trùng hoặc bị bỏ lỡ | Số job trùng/bỏ lỡ trên tổng job đến hạn | Nằm trong giới hạn nghiệp vụ |
| Request success và latency | Tỷ lệ thành công, p95/p99 latency theo luồng nghiệp vụ | Trở lại SLO trong cửa sổ quan sát |
| Tỷ lệ retry và timeout | Số retry/timeout trên tổng request | Không còn retry storm hoặc timeout bất thường |
| Sai lệch dữ liệu | Chênh lệch giữa nguồn và đích sau đối soát | Không còn sai lệch ngoài ngoại lệ được chấp nhận |

SLO cần định nghĩa rõ đối tượng đo, cửa sổ thời gian, mẫu số, ngưỡng và cách loại trừ tác vụ bị hủy hợp lệ. Ví dụ, một dịch vụ có thể đặt mục tiêu tất cả nút hội tụ về cùng revision cấu hình trong một khoảng thời gian đã thỏa thuận, đồng thời các request hợp lệ trở lại SLO độ trễ và tỷ lệ thành công sau sửa. Ngưỡng cụ thể phải dựa trên yêu cầu dịch vụ và baseline, không lấy ví dụ minh họa làm chuẩn mặc định.

Nên có tiêu chí chấp nhận ở nhiều cấp:

- **Kỹ thuật:** đồng hồ và cấu hình trên mọi nút đạt trạng thái mong muốn; không còn drift chưa giải thích.
- **Chức năng:** luồng nghiệp vụ quan trọng hoạt động đúng với thời gian và cấu hình đã sửa.
- **Dữ liệu:** không mất hoặc nhân đôi giao dịch ngoài quy tắc; công việc tồn đọng đã được xử lý hoặc phân loại.
- **Vận hành:** cảnh báo, dashboard, runbook và cơ chế rollback hoạt động; nhóm trực có thể nhận biết nếu lỗi tái diễn.
- **Ổn định:** các chỉ số duy trì trong giới hạn qua một khoảng soak test đủ dài và qua các chu kỳ lịch có liên quan.

## 9. Xác minh RTO, RPO và bằng chứng phục hồi

RTO là mục tiêu thời gian khôi phục dịch vụ về mức hoạt động chấp nhận được. RPO là mục tiêu về lượng dữ liệu có thể mất khi khôi phục. Khi thời gian hoặc cấu hình sai gây ra sự cố, cần đo riêng thời gian sửa kỹ thuật và thời gian giải quyết hết tác động nghiệp vụ.

Một timeline kiểm thử nên ghi:

- Thời điểm phát hiện sai lệch hoặc cấu hình lỗi.
- Thời điểm bắt đầu giảm thiểu tác động.
- Thời điểm áp dụng bản sửa.
- Thời điểm tất cả nút hội tụ về trạng thái đúng.
- Thời điểm các luồng nghiệp vụ trở lại SLO.
- Thời điểm backlog, giao dịch và dữ liệu được đối soát xong.

Không nên dừng đồng hồ RTO chỉ vì dịch vụ trả health check thành công nếu người dùng vẫn không thể hoàn thành nghiệp vụ. Nhóm cần thống nhất định nghĩa “dịch vụ phục hồi” cho từng SLO, ví dụ request quan trọng thành công, độ trễ đạt ngưỡng và dữ liệu cần thiết có thể truy cập.

Đối với RPO, xác định những thay đổi nào đã được xác nhận bền vững trước và trong sự cố, sau đó so sánh với dữ liệu sau failover hoặc restore. Timestamp có thể không đủ để kết luận dữ liệu bị mất do chính đồng hồ đang là đối tượng kiểm thử. Hãy dùng transaction ID, sequence number, log offset, event ID hoặc dấu mốc commit đáng tin cậy để đối soát.

### Hồ sơ bằng chứng tối thiểu

| Bằng chứng | Nội dung cần lưu |
| --- | --- |
| Mã sự cố và mã thử nghiệm | Phạm vi, thời điểm, người sở hữu và kịch bản |
| Trạng thái thời gian | Offset từng nút, nguồn đồng bộ, trạng thái trước/sau sửa |
| Trạng thái cấu hình | Revision, checksum, desired/effective state và nút chưa hội tụ |
| Log và trace | Trace ID, event ID, sequence number, lỗi và thời điểm xử lý |
| Dữ liệu nghiệp vụ | Số lượng bản ghi, giao dịch, job, sự kiện trước/sau đối soát |
| Chỉ số vận hành | Latency, error rate, retry, queue depth, scheduler lag và cảnh báo |
| Timeline phục hồi | Các mốc phát hiện, sửa, hội tụ, trở lại SLO và hoàn tất đối soát |
| Kết quả tiêu chí | PASS/FAIL theo từng điều kiện, ngoại lệ và công việc còn lại |

Hồ sơ phải đủ để một người khác có thể dựng lại quá trình phục hồi và xác minh kết luận. Tránh chỉ lưu ảnh chụp dashboard mà không có khoảng thời gian, bộ lọc, định danh nút hoặc truy vấn nguồn dữ liệu.

## 10. Lỗi thường gặp khi xác nhận đã phục hồi

- **Chỉ kiểm tra giờ trên một máy:** các nút còn lại có thể vẫn lệch. Hãy thu thập offset và nguồn đồng bộ trên toàn bộ phạm vi.
- **Dùng wall clock để đo timeout:** bước chỉnh đồng hồ làm phép đo sai. Hãy dùng monotonic clock cho thời lượng.
- **Coi deploy thành công là cấu hình đã có hiệu lực:** tiến trình có thể chưa reload hoặc cache chưa được làm mới. Hãy đọc effective state từ từng thành phần.
- **Bỏ qua công việc tồn đọng:** health check xanh nhưng scheduler và queue vẫn có backlog. Hãy đối soát job và event theo định danh.
- **Phát lại mọi tác vụ mà không tra cứu:** side effect có thể bị lặp. Hãy dùng idempotency và kiểm tra trạng thái trước replay.
- **Chỉ đo thời gian khôi phục kỹ thuật:** nghiệp vụ có thể vẫn sai hoặc dữ liệu chưa hội tụ. Hãy đo đến khi các điều kiện SLO và đối soát được đáp ứng.
- **Không chạy soak test:** lỗi chỉ xuất hiện ở lần đổi ngày, refresh token hoặc chu kỳ scheduler tiếp theo. Hãy quan sát đủ lâu để bao phủ chu kỳ liên quan.
- **Không kiểm thử failover sau sửa:** nút dự phòng có thể giữ cấu hình cũ. Hãy xác minh trạng thái trên nút nhận vai trò mới.
- **Ghi secret vào bằng chứng:** báo cáo có thể làm lộ thông tin xác thực. Hãy dùng revision, checksum và trạng thái áp dụng.

## 11. Bài tập vận dụng

Một cụm xử lý đơn hàng có năm nút. Một nút chạy nhanh hơn các nút còn lại; sau đó nhóm vận hành cập nhật cấu hình timeout và lịch chạy scheduler. Bản cấu hình mới đã được phát hành, nhưng một worker vẫn báo revision cũ. Trong khoảng thời gian lỗi, một số tác vụ đến hạn chưa được xử lý và một số request đã timeout ở client.

Hãy lập kế hoạch xác minh phục hồi và trả lời:

1. Cần thu thập bằng chứng nào để xác nhận cả năm nút đã đồng bộ thời gian trong ngưỡng của dịch vụ?
2. Làm thế nào phân biệt cấu hình đã được lưu ở kho trung tâm với cấu hình thực sự đang được worker sử dụng?
3. Cần kiểm tra những tác vụ và request timeout nào trước khi replay để tránh tạo đơn hàng hoặc side effect trùng?
4. Những luồng nghiệp vụ nào phải được kiểm tra sau khi sửa timeout và scheduler? Hãy nêu ít nhất một kiểm thử cho job bị trễ và một kiểm thử cho request bị timeout.
5. Cần ghi các mốc nào để chứng minh RTO đã đạt? Dùng định danh nào để xác minh RPO và tính toàn vẹn dữ liệu khi timestamp của một nút không đáng tin cậy?
6. Soak test nên bao phủ những chu kỳ nào để phát hiện lỗi chỉ xuất hiện khi đổi ngày, refresh token hoặc chạy scheduler?

Một kế hoạch tốt phải có tiêu chí trước khi chạy, kiểm tra toàn bộ nút, xác minh effective configuration, xử lý backlog có kiểm soát, đối soát dữ liệu và lưu timeline phục hồi. Nếu một worker chưa hội tụ hoặc còn tác động nghiệp vụ chưa giải quyết, trạng thái phục hồi phải được ghi là chưa hoàn tất.

## Kết luận

Xác minh phục hồi sau khi sửa thời gian hoặc cấu hình cần kiểm tra đồng thời trạng thái kỹ thuật, hành vi ứng dụng và tính toàn vẹn dữ liệu. Đồng hồ phải đồng bộ trong ngưỡng phù hợp; cấu hình phải hội tụ và thực sự có hiệu lực trên mọi thành phần; scheduler, timeout, token, lease, cache và các phụ thuộc phải hoạt động đúng. Công việc tồn đọng cần được tra cứu, phát lại hoặc bù trừ theo cách idempotent. Cuối cùng, soak test, failover, SLI/SLO và bằng chứng transaction/event phải chứng minh hệ thống trở lại mức dịch vụ chấp nhận được trong mục tiêu RTO/RPO.
