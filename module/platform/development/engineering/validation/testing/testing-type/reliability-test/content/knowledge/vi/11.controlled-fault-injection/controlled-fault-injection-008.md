# Cơ chế dừng khẩn cấp và tự gỡ điều kiện lỗi

Kiểm thử fault injection chủ động tạo ra một điều kiện lỗi để quan sát cách hệ thống phát hiện, cô lập và phục hồi. Vì điều kiện được tạo có thể làm suy giảm dịch vụ, kéo dài hàng đợi hoặc ảnh hưởng đến dữ liệu, mọi thử nghiệm cần có cơ chế dừng khẩn cấp và tự gỡ lỗi đã cài đặt. Cơ chế này phải hoạt động ngay cả khi bộ điều khiển thử nghiệm bị treo, mất kết nối hoặc chính dịch vụ đang được kiểm thử không còn phản hồi.

Mục tiêu không chỉ là dừng công cụ tạo lỗi. Sau khi dừng, hệ thống phải xác minh điều kiện lỗi đã được loại bỏ, tài nguyên và cấu hình đã trở về trạng thái mong đợi, các thao tác đang dở được xử lý theo quy tắc, và dịch vụ đã phục hồi theo SLI/SLO. Nếu không thể xác nhận những điều đó, kết quả phải được ghi là chưa phục hồi hoàn toàn và cần người vận hành tiếp tục xử lý.

## 1. Vì sao cần cả dừng khẩn cấp và tự gỡ lỗi?

Một kịch bản có thể làm tăng độ trễ mạng, giới hạn băng thông, từ chối kết nối đến phụ thuộc, dừng một tiến trình thử nghiệm, làm đầy vùng lưu trữ dùng riêng hoặc gây lỗi có chủ đích trong một thành phần. Các hành động này có thể tạo ra hiệu ứng dây chuyền:

- Retry tăng khiến tải lên phụ thuộc tiếp tục tăng.
- Hàng đợi tích lũy và tiếp tục tiêu thụ dung lượng ngay cả sau khi lỗi ban đầu đã hết.
- Circuit breaker mở, pool kết nối cạn hoặc các worker không tự khởi động lại.
- Một nút bị cô lập khiến cụm mất quorum hoặc chuyển quyền ghi.
- Bộ điều khiển fault injection mất kết nối nên không gửi được lệnh khôi phục.
- Điều kiện lỗi tồn tại lâu hơn dự kiến vì tiến trình kiểm thử bị dừng hoặc máy chạy thử khởi động lại.

**Dừng khẩn cấp (emergency stop)** là hành động ưu tiên chấm dứt thử nghiệm và yêu cầu loại bỏ điều kiện lỗi ngay khi có dấu hiệu vượt giới hạn an toàn. **Tự gỡ lỗi (automatic fault removal/cleanup)** là cơ chế có thể tự hết hạn hoặc được bộ giám sát độc lập kích hoạt để xóa điều kiện lỗi mà không phụ thuộc vào việc người tạo lỗi còn hoạt động.

Hai cơ chế bổ sung cho nhau. Lệnh dừng khẩn cấp giúp người hoặc hệ thống giám sát phản ứng nhanh; thời hạn tự hết hiệu lực bảo vệ khi lệnh dừng không thể đến nơi. Không nên coi việc tiến trình tạo lỗi đã kết thúc là bằng chứng lỗi đã được gỡ, vì thay đổi có thể nằm trong proxy, firewall thử nghiệm, bộ điều phối, cấu hình runtime hoặc trạng thái bên ngoài tiến trình.

## 2. Xác định ranh giới an toàn trước khi tạo lỗi

Trước khi chạy, cần mô tả rõ điều kiện lỗi sẽ được áp dụng ở đâu, tác động đến thành phần nào và giới hạn tối đa là gì. Phạm vi thử nghiệm nên được giới hạn bằng định danh môi trường, cụm, namespace, dịch vụ, phiên bản, nhóm request hoặc tập tài nguyên được cho phép.

Một cấu hình thử nghiệm tối thiểu cần nêu:

| Thuộc tính | Nội dung cần xác định |
| --- | --- |
| Experiment ID | Mã duy nhất để liên kết lệnh tạo lỗi, dừng, cleanup và bằng chứng |
| Target scope | Danh sách tài nguyên được phép tác động, kèm môi trường và nhãn nhận diện |
| Fault type | Loại lỗi, tham số và vị trí áp dụng |
| Start condition | Điều kiện bắt đầu và xác nhận hệ thống ở trạng thái sẵn sàng |
| Maximum duration | Thời gian hiệu lực tối đa của điều kiện lỗi |
| Stop conditions | Ngưỡng SLI, tài nguyên, lỗi hoặc phạm vi ảnh hưởng buộc phải dừng |
| Cleanup action | Thao tác khôi phục cụ thể và trạng thái mong đợi sau khôi phục |
| Owner and contact | Người hoặc nhóm chịu trách nhiệm, kênh liên lạc trong thời gian thử |

Chỉ cho phép fault injector tác động lên target nằm trong allowlist của experiment. Kiểm tra cả môi trường và định danh tài nguyên ngay trước khi áp dụng lỗi, vì cấu hình có thể thay đổi giữa lúc lập kế hoạch và lúc chạy. Nếu không xác định chắc chắn target, không bắt đầu thử nghiệm.

Nên tách quyền tạo lỗi, quyền dừng và quyền gỡ lỗi. Người vận hành hoặc bộ giám sát cần có khả năng dừng một thử nghiệm mà không phải có quyền tạo thêm lỗi. Lệnh dừng cũng nên được kiểm tra quyền, ghi nhận người gọi và có mã thử nghiệm cụ thể để tránh dừng nhầm thử nghiệm khác.

## 3. Thiết kế đường dừng khẩn cấp độc lập

Đường dừng phải còn sử dụng được khi thành phần đang thử nghiệm hoặc đường dữ liệu chính bị lỗi. Nếu lệnh dừng được gửi qua chính API, mạng hoặc hàng đợi đang bị fault injection làm gián đoạn, hệ thống có thể không nhận được lệnh khi cần nhất.

Một thiết kế thực tế thường có các phần:

1. **Control plane riêng:** nhận lệnh bắt đầu, dừng và trạng thái thử nghiệm qua kênh quản trị có độ tin cậy phù hợp. Kênh này không đi qua phụ thuộc đang bị làm lỗi nếu có thể tránh.
2. **Kill switch:** một tín hiệu dừng có thể được phát từ người vận hành, hệ thống giám sát hoặc chính sách an toàn. Tín hiệu được gắn với Experiment ID và có ưu tiên cao hơn lệnh tiếp tục.
3. **Watchdog độc lập:** theo dõi heartbeat hoặc lease của bộ điều khiển. Khi heartbeat mất quá hạn hoặc lease hết hiệu lực, watchdog kích hoạt cleanup.
4. **Bộ gỡ lỗi tại nơi áp dụng:** thành phần thực sự cài điều kiện lỗi phải biết cách xóa điều kiện đó, kể cả khi controller không còn kết nối.
5. **Bằng chứng và trạng thái:** ghi lại thời điểm nhận lệnh dừng, bắt đầu cleanup, từng thao tác hoàn tất và kết quả xác minh.

Đường dừng nên có ít phụ thuộc, ít bước và ít trạng thái hơn đường bắt đầu thử nghiệm. Nếu có nhiều nguồn dừng, tất cả nên hội tụ vào cùng một chuyển trạng thái an toàn và thao tác cleanup có thể gọi lặp lại.

### Phân biệt dừng thử nghiệm và khôi phục dịch vụ

Dừng thử nghiệm có nghĩa là không tiếp tục tạo tải hoặc tạo lỗi mới. Khôi phục dịch vụ có nghĩa là loại bỏ điều kiện lỗi và xử lý các hậu quả đã phát sinh. Ví dụ, tắt bộ tạo độ trễ mạng có thể đưa độ trễ về bình thường, nhưng hàng đợi vẫn có thể tồn đọng và circuit breaker vẫn mở. Vì vậy, trạng thái dừng và trạng thái phục hồi cần được theo dõi riêng.

## 4. Tự hết hạn bằng TTL hoặc lease

Mỗi điều kiện lỗi nên có thời hạn tối đa được xác định trước. Có thể triển khai bằng TTL (time to live), lease có thời hạn hoặc lịch tự động xóa cấu hình. Khi hết hạn, thành phần áp dụng lỗi phải tự gỡ điều kiện lỗi ngay cả khi controller không gửi lệnh kết thúc.

Nguyên tắc thiết kế:

- Thời hạn được gắn với từng Experiment ID và từng target, không dùng một TTL chung khó đối soát.
- Thời hạn được đặt trước khi bật lỗi; không có trạng thái lỗi vô thời hạn.
- Gia hạn phải là hành động rõ ràng, có quyền, có giới hạn tối đa và được ghi log.
- Mất heartbeat hoặc lease hết hạn dẫn đến trạng thái dừng và cleanup.
- Nếu không đọc được thời gian hoặc trạng thái lease một cách đáng tin cậy, hệ thống chọn hành vi an toàn đã định nghĩa, thường là không tiếp tục tạo lỗi và yêu cầu gỡ điều kiện đang tồn tại.
- TTL phải bao gồm biên cho sai lệch đồng hồ và thời gian thực thi cleanup; không đợi đến đúng thời điểm hết hạn mới bắt đầu lập kế hoạch khôi phục.

Ví dụ, thử nghiệm tăng độ trễ 200 ms trong tối đa 10 phút. Bộ điều khiển tạo một lease 10 phút gắn với target cụ thể. Nếu controller mất kết nối, injector vẫn theo dõi thời hạn lease và tự xóa quy tắc độ trễ. Nếu người vận hành dừng ở phút thứ 3, lệnh dừng làm lease bị thu hồi ngay và kích hoạt cleanup. Trong cả hai trường hợp, bộ kiểm thử phải xác minh độ trễ trở về baseline và không còn quy tắc thử nghiệm đang hoạt động.

TTL không tự bảo đảm cleanup thành công nếu thành phần lưu quy tắc đã dừng hoặc thiết bị áp dụng lỗi không hỗ trợ hết hạn. Với các loại lỗi đó, cần một watchdog bên ngoài hoặc cơ chế khôi phục ở lớp hạ tầng có thể kiểm tra trạng thái thực tế.

## 5. Mô hình trạng thái cho một thử nghiệm

Một thử nghiệm nên có trạng thái tường minh để tránh tình huống controller nghĩ đã dừng trong khi injector vẫn áp dụng lỗi.

| Trạng thái | Ý nghĩa | Hành động được phép |
| --- | --- | --- |
| PREPARED | Đã kiểm tra target, giới hạn và kế hoạch cleanup | Có thể bắt đầu nếu precondition còn đúng |
| ACTIVE | Điều kiện lỗi đang được áp dụng trong thời hạn | Theo dõi SLI, tài nguyên, lease và điều kiện dừng |
| STOP_REQUESTED | Có lệnh dừng hoặc điều kiện an toàn đã bị vi phạm | Chặn mọi lệnh tạo thêm lỗi; bắt đầu cleanup |
| CLEANING | Đang gỡ điều kiện lỗi và khôi phục trạng thái | Chỉ cho phép các bước cleanup có kiểm soát |
| VERIFYING | Đã thực hiện cleanup, đang xác minh trạng thái thực tế | Đọc trạng thái, chạy probe và đối soát |
| RECOVERED | Không còn điều kiện lỗi và các tiêu chí phục hồi đã đạt | Lưu bằng chứng và đóng thử nghiệm |
| RECOVERY_FAILED | Cleanup hoặc xác minh không đạt | Cảnh báo, giữ thông tin lỗi và yêu cầu xử lý |

Các chuyển trạng thái quan trọng:

- PREPARED sang ACTIVE chỉ khi precondition đúng và lease đã được tạo thành công.
- ACTIVE sang STOP_REQUESTED khi nhận kill switch, lease hết hạn, watchdog mất heartbeat hoặc ngưỡng an toàn bị vi phạm.
- STOP_REQUESTED sang CLEANING phải chặn các thao tác tạo lỗi mới trước khi gỡ các điều kiện đang áp dụng.
- CLEANING sang VERIFYING chỉ khi các thao tác cleanup đã trả kết quả hoặc đã được ghi nhận là không xác định để tiếp tục đối soát.
- VERIFYING sang RECOVERED chỉ khi các kiểm tra hậu điều kiện đạt.
- Bất kỳ lỗi cleanup hoặc quá hạn xác minh nào đều dẫn đến RECOVERY_FAILED và phát cảnh báo.

Trạng thái RECOVERED không nên được gán chỉ vì lệnh xóa cấu hình trả về thành công. Phải kiểm tra nơi thực thi lỗi đã thực sự bỏ điều kiện đó và dịch vụ đã trở lại trạng thái có thể phục vụ.

## 6. Quy trình dừng và tự gỡ điều kiện lỗi

Một quy trình có thể áp dụng cho nhiều loại fault injection:

1. **Nhận tín hiệu dừng:** từ người vận hành, kill switch, watchdog, TTL hoặc ngưỡng SLI/tài nguyên.
2. **Đóng cổng tạo lỗi:** từ chối mọi yêu cầu thêm lỗi hoặc gia hạn lease của experiment đã dừng.
3. **Đánh dấu STOP_REQUESTED:** ghi thời điểm, nguồn dừng, lý do và trạng thái cuối cùng của bộ điều khiển.
4. **Gỡ điều kiện lỗi:** xóa rule, trả tham số về giá trị trước thử nghiệm hoặc giải phóng tài nguyên thử nghiệm theo cấu hình đã lưu.
5. **Xác minh target:** đọc lại cấu hình và trạng thái thực tế tại thành phần áp dụng lỗi; xác nhận không còn rule gắn với Experiment ID.
6. **Kiểm tra hậu quả:** quan sát kết nối, hàng đợi, circuit breaker, worker, replica, giao dịch dở dang và dữ liệu nghiệp vụ.
7. **Chạy probe phục hồi:** gửi một tập yêu cầu an toàn, kiểm tra SLI, độ trễ và lỗi phụ thuộc trong khoảng xác minh đã định.
8. **Đóng hoặc báo lỗi:** chỉ chuyển sang RECOVERED khi các hậu điều kiện đạt; nếu không, chuyển RECOVERY_FAILED, cảnh báo người chịu trách nhiệm và giữ nguyên bằng chứng.

Cleanup phải được thiết kế theo kiểu idempotent: gọi một lần hay nhiều lần đều đưa hệ thống về cùng trạng thái cuối, không tạo thêm tác động phụ. Ví dụ, xóa một rule đã bị xóa trước đó vẫn phải trả về trạng thái “đã vắng mặt”; giải phóng lease đã hết hạn không được cấp lại lease; khôi phục tham số phải dùng baseline đã lưu cho experiment, không lấy một giá trị mặc định có thể khác cấu hình ban đầu.

## 7. Lưu baseline và khôi phục đúng trạng thái trước thử nghiệm

Không nên khôi phục bằng cách đoán giá trị mặc định. Trước khi áp dụng lỗi, lưu baseline đủ để tái lập trạng thái trước thử nghiệm:

- Cấu hình hoặc rule ban đầu tại đúng target.
- Giá trị tham số trước khi bị thay đổi và định danh phiên bản cấu hình.
- Trạng thái dịch vụ, replica, pool, queue và các tài nguyên liên quan.
- Những thay đổi nào do experiment sở hữu, phân biệt với thay đổi độc lập do hệ thống vận hành.
- Mã phiên bản hoặc checksum để phát hiện cấu hình đã bị một tác nhân khác cập nhật trong khi thử nghiệm diễn ra.

Khi cleanup, chỉ hoàn tác thay đổi do experiment sở hữu. Nếu cấu hình đã được một hoạt động triển khai hợp lệ khác cập nhật sau lúc bắt đầu thử nghiệm, không ghi đè mù quáng baseline cũ lên cấu hình mới. Đánh dấu xung đột, dừng thao tác ghi đè và chuyển cho người vận hành xác định trạng thái đúng.

Với lỗi mạng, xác minh rule đã bị xóa ở đúng lớp áp dụng và đường truyền đã trở lại. Với lỗi giới hạn tài nguyên, xác minh quota, dung lượng hoặc giới hạn thử nghiệm đã được hoàn lại. Với lỗi ở tiến trình, kiểm tra tiến trình hoặc replica đã được đưa về trạng thái mong đợi theo quy trình phục hồi. Với lỗi dữ liệu thử, thực hiện đối soát và khôi phục dữ liệu theo kế hoạch riêng; xóa fault condition không tự sửa dữ liệu đã bị tác động.

## 8. Xử lý trường hợp cleanup bị gián đoạn hoặc thất bại

Cleanup cũng có thể gặp lỗi: API quản trị không truy cập được, injector bị restart, một phần target đã được khôi phục nhưng phần còn lại chưa, hoặc lệnh xóa thành công ở control plane nhưng chưa truyền đến data plane. Cần thiết kế để có thể tiếp tục từ trạng thái đã ghi nhận.

Các nguyên tắc quan trọng:

- **Chia nhỏ theo target:** theo dõi kết quả cleanup cho từng target, không đánh dấu cả experiment hoàn tất nếu chỉ một phần được khôi phục.
- **Retry có giới hạn:** retry lỗi tạm thời với backoff và giới hạn số lần; không tạo vòng retry vô hạn làm quá tải control plane.
- **Đọc lại trạng thái:** sau timeout của lệnh cleanup, truy vấn trạng thái thực tế trước khi gửi lại. Timeout không cho biết thao tác đã thất bại hay đã hoàn tất nhưng mất phản hồi.
- **Không mở lại fault:** khi đã vào STOP_REQUESTED, không tự quay về ACTIVE chỉ vì cleanup thất bại hoặc controller khởi động lại.
- **Cảnh báo rõ ràng:** thông báo target nào chưa sạch, điều kiện lỗi nào còn tồn tại, lần thử cleanup cuối và hành động tiếp theo.
- **Giữ dấu vết:** lưu lỗi, timestamp, Experiment ID và baseline để người vận hành tiếp tục xử lý mà không phải suy đoán.

Nếu watchdog và controller cùng gửi cleanup, thao tác cần an toàn khi chạy đồng thời hoặc được khóa theo Experiment ID. Cần tránh tình huống hai luồng khôi phục ghi các baseline khác nhau. Một cơ chế compare-and-set hoặc khóa ngắn hạn có thể giúp chỉ một tiến trình sở hữu bước cập nhật trạng thái tại một thời điểm; bản thân thao tác xóa rule vẫn cần idempotent.

## 9. Ngưỡng kích hoạt dừng khẩn cấp

Ngưỡng phải được đặt trước khi chạy, dựa trên SLO, giới hạn hạ tầng và phạm vi tác động cho phép. Một số tín hiệu thường dùng:

| Nhóm tín hiệu | Ví dụ điều kiện dừng |
| --- | --- |
| Trải nghiệm người dùng | Tỷ lệ lỗi hoặc p95/p99 vượt ngưỡng trong một khoảng liên tục |
| Phụ thuộc | Database timeout, lỗi kết nối hoặc replication lag vượt giới hạn |
| Tài nguyên | CPU, bộ nhớ, dung lượng, file descriptor hoặc connection pool chạm ngưỡng an toàn |
| Hàng đợi | Backlog hoặc tuổi message tăng vượt giới hạn đã đặt |
| Dữ liệu | Phát hiện giao dịch trùng, mất bản ghi đã xác nhận hoặc bất biến nghiệp vụ bị vi phạm |
| Phạm vi | Fault injector tác động ra ngoài allowlist hoặc không còn xác định được target |
| Điều khiển thử nghiệm | Lease hết hạn, heartbeat mất, trạng thái controller không xác định hoặc không nhận được xác nhận an toàn |

Không nên dùng một mẫu số liệu duy nhất để kích hoạt dừng nếu tín hiệu có nhiễu. Có thể yêu cầu ngưỡng bị vi phạm liên tục trong một khoảng ngắn hoặc kết hợp nhiều tín hiệu, nhưng phải giữ đường dừng tức thời cho các điều kiện nghiêm trọng như tác động sai môi trường, dữ liệu bị hỏng hoặc mất quyền kiểm soát injector.

Khi nhận dừng khẩn cấp, ưu tiên loại bỏ điều kiện lỗi và ngăn tác động lan rộng. Sau đó mới thực hiện các bước phục hồi bổ sung như đóng circuit breaker theo quy trình, xử lý backlog, khởi động lại worker hoặc đối soát dữ liệu. Những bước này cần có tiêu chí riêng; không tự động thực hiện hành động có thể ghi đè dữ liệu hoặc làm gián đoạn thêm một thành phần khác.

## 10. Ví dụ: dừng thử nghiệm tăng độ trễ đến dịch vụ phụ thuộc

Giả sử nhóm muốn kiểm tra khả năng chịu lỗi khi API thanh toán phản hồi chậm. Injector áp dụng độ trễ bổ sung có giới hạn cho các request thử nghiệm đến đúng target trong môi trường kiểm thử.

**Trước khi chạy:**

- Lưu baseline rule mạng và định danh target.
- Gắn Experiment ID, TTL tối đa và owner.
- Xác nhận lệnh dừng đi qua control plane độc lập.
- Đặt ngưỡng dừng dựa trên SLI lỗi, p99, timeout và backlog.
- Chuẩn bị probe kiểm tra thanh toán thử, trạng thái hàng đợi và giao dịch idempotent.

**Khi chạy:**

- Theo dõi SLI/SLO, retry, timeout, connection pool và queue depth.
- Ghi nhận từng lần áp dụng lỗi và thời hạn lease.
- Nếu ngưỡng bị vi phạm hoặc người vận hành kích hoạt kill switch, chuyển sang STOP_REQUESTED.

**Khi cleanup:**

- Chặn việc gia hạn hoặc tạo thêm rule độ trễ.
- Xóa rule gắn với Experiment ID.
- Đọc lại trạng thái injector và cấu hình mạng để xác nhận rule đã biến mất.
- Kiểm tra retry và backlog đã trở về mức chấp nhận được.
- Gửi probe đến dịch vụ phụ thuộc, xác minh độ trễ và tỷ lệ thành công.
- Đối soát các giao dịch thử nghiệm để phát hiện thao tác chưa xác định hoặc trùng lặp.

Nếu rule đã bị xóa nhưng p99 vẫn cao do backlog, experiment chưa thể được báo cáo là RECOVERED. Cần ghi rõ fault condition đã được gỡ nhưng dịch vụ còn đang phục hồi, tiếp tục theo dõi hoặc chuyển cho nhóm vận hành xử lý.

## 11. Bằng chứng cần lưu cho mỗi lần dừng

Một báo cáo dừng cần cho biết ai hoặc điều gì đã kích hoạt dừng, điều kiện lỗi nào tồn tại, cleanup đã làm gì và bằng chứng nào xác nhận trạng thái sau cùng.

- Experiment ID, target, loại lỗi, tham số và baseline trước thử nghiệm.
- Thời điểm bắt đầu lỗi, thời hạn TTL/lease và các lần gia hạn.
- Nguồn dừng: người vận hành, kill switch, watchdog, TTL hay ngưỡng tự động.
- Timestamp của STOP_REQUESTED, CLEANING, VERIFYING và kết quả cuối.
- Kết quả cleanup theo từng target, bao gồm retry và lỗi.
- Trạng thái rule/cấu hình sau khi gỡ, xác nhận không còn fault condition đang hoạt động.
- SLI/SLO, tài nguyên, queue depth, replication lag và probe trước/sau phục hồi.
- Kết quả đối soát dữ liệu, giao dịch chưa xác định và mọi thao tác phục hồi bổ sung.
- Cảnh báo đã phát, người nhận trách nhiệm và hành động còn mở nếu cleanup không hoàn tất.

Phân biệt rõ ba kết quả: **fault removed** nghĩa là điều kiện lỗi đã được loại bỏ; **service recovered** nghĩa là dịch vụ đã trở lại tiêu chí phục vụ; **data verified** nghĩa là dữ liệu và giao dịch đã được đối soát. Một thử nghiệm chỉ hoàn tất đầy đủ khi đạt các tiêu chí cần thiết của cả ba phần hoặc ghi rõ phần nào chưa đạt.

## 12. Checklist trước khi cho phép fault injection

- [ ] Target và môi trường được giới hạn bằng allowlist và được kiểm tra ngay trước khi áp dụng lỗi.
- [ ] Có Experiment ID, owner, loại lỗi, baseline và thời hạn tối đa.
- [ ] Đường dừng khẩn cấp độc lập với thành phần hoặc đường truyền đang bị làm lỗi.
- [ ] Có TTL/lease hoặc watchdog có thể kích hoạt cleanup khi controller mất kết nối.
- [ ] Lệnh dừng chặn việc tạo lỗi mới và gia hạn lease.
- [ ] Cleanup idempotent, có thể retry an toàn và theo dõi kết quả từng target.
- [ ] Baseline được lưu; xung đột cấu hình được phát hiện trước khi hoàn tác.
- [ ] Có ngưỡng dừng cho SLI, tài nguyên, phụ thuộc, dữ liệu và phạm vi tác động.
- [ ] Có probe và hậu điều kiện để xác minh fault condition đã biến mất.
- [ ] Có cách xử lý RECOVERY_FAILED, cảnh báo và bàn giao người vận hành.
- [ ] Báo cáo phân biệt fault removed, service recovered và data verified.

Cơ chế dừng khẩn cấp và tự gỡ điều kiện lỗi là một phần của thiết kế kiểm thử, phải được kiểm chứng trước khi thử nghiệm có thể gây ảnh hưởng đáng kể. Khi kết hợp đường dừng độc lập, TTL/lease, watchdog, cleanup idempotent và xác minh hậu điều kiện, nhóm kiểm thử có thể giới hạn thời gian tồn tại của lỗi có chủ đích và chứng minh hệ thống đã trở về trạng thái an toàn.
