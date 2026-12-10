# Kiểm tra chế độ suy giảm tự kết thúc đúng điều kiện

Chế độ suy giảm (degraded mode) cho phép dịch vụ tiếp tục cung cấp một phần chức năng khi phụ thuộc, tài nguyên hoặc một vùng hạ tầng không đáp ứng mức hoạt động bình thường. Ví dụ, dịch vụ có thể tạm dùng dữ liệu cache, tắt chức năng đề xuất, trì hoãn thông báo hoặc chỉ cho phép đọc khi database ghi chưa sẵn sàng. Tuy nhiên, một chế độ suy giảm chỉ an toàn khi có điều kiện bắt đầu, giới hạn hoạt động, tín hiệu phục hồi và quy tắc kết thúc rõ ràng.

Nếu dịch vụ tiếp tục ở chế độ suy giảm sau khi nguyên nhân đã được khắc phục, người dùng có thể vẫn nhận dữ liệu cũ, chức năng bị tắt hoặc xử lý chậm không cần thiết. Nếu dịch vụ thoát chế độ quá sớm, lỗi có thể tái diễn và tạo dao động giữa bình thường với suy giảm. Vì vậy, kiểm thử cần chứng minh chế độ suy giảm **tự kết thúc khi các điều kiện phục hồi đã được xác nhận**, đồng thời không kết thúc chỉ vì một probe đơn lẻ thành công hoặc một chỉ số tạm thời trở lại bình thường.

## 1. Mục tiêu và ranh giới của chế độ suy giảm

Chế độ suy giảm là một chính sách phục vụ có chủ đích khi hệ thống không thể cung cấp đầy đủ chức năng. Nó xác định chức năng nào được giữ, chức năng nào bị hạn chế, dữ liệu nào có thể dùng thay thế và điều kiện nào cho phép trở lại hoạt động bình thường.

Ví dụ:

- Dịch vụ danh mục dùng cache có giới hạn tuổi khi dịch vụ dữ liệu chính tạm thời không truy cập được.
- Trang phân tích tạm ẩn biểu đồ không thiết yếu khi kho dữ liệu chậm, nhưng vẫn cho phép người dùng xem thông tin cốt lõi.
- Dịch vụ đặt hàng tiếp tục nhận yêu cầu nhưng trì hoãn email thông báo vào hàng đợi bền vững.
- Một API chuyển sang chế độ chỉ đọc khi primary database chưa sẵn sàng nhận ghi.
- Dịch vụ đề xuất tắt mô hình cá nhân hóa và trả danh sách phổ biến đã được xác minh.

Chế độ suy giảm cần được định nghĩa theo luồng nghiệp vụ và tác động đến người dùng, không chỉ theo một cờ cấu hình. Ví dụ, degraded=true không đủ để biết người dùng còn làm được gì, dữ liệu có cũ đến mức nào hoặc khi nào hệ thống được phép bỏ chế độ đó.

Mỗi chế độ nên xác định:

- Sự cố hoặc điều kiện kích hoạt.
- Chức năng được giữ, bị hạn chế hoặc bị tắt.
- Nguồn dữ liệu thay thế và giới hạn độ mới.
- Thời gian tối đa có thể duy trì chế độ suy giảm.
- Tín hiệu phục hồi và cách xác minh phụ thuộc đã sẵn sàng.
- Điều kiện thoát, điều kiện quay lại suy giảm và số lần thử.
- Hành vi với request đang chạy, queue và dữ liệu phát sinh trong thời gian suy giảm.
- Metric, log, cảnh báo và người chịu trách nhiệm khi quá thời hạn.

## 2. Phân biệt tự phục hồi với thao tác kết thúc thủ công

Một hệ thống có thể vào degraded mode tự động nhưng chỉ thoát khi người vận hành đổi cấu hình hoặc khởi động lại tiến trình. Đây không phải hành vi tự kết thúc. Nếu yêu cầu vận hành là tự phục hồi, ứng dụng cần quan sát các điều kiện phục hồi và chuyển về normal mode theo chính sách đã định.

| Cách kết thúc | Đặc điểm | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Tự động theo probe | Ứng dụng kiểm tra phụ thuộc và thoát khi đủ điều kiện | Probe quá nhẹ hoặc chỉ thành công một lần có thể gây thoát sớm |
| Tự động theo ngưỡng ổn định | Chỉ thoát sau khi chỉ số đạt ngưỡng liên tục trong một cửa sổ | Cửa sổ quá ngắn gây dao động; quá dài làm suy giảm kéo dài |
| Tự động theo sự kiện điều phối | Nhận tín hiệu vùng/instance đã phục hồi | Sự kiện đến trễ, trùng hoặc sai thứ tự |
| Thủ công có kiểm soát | Người vận hành xác nhận và cho phép thoát | Có thể bị quên, chậm hoặc phụ thuộc một cá nhân |
| Kết hợp | Tự động xác minh, có quyền can thiệp khi bất thường | Cần quy định rõ ai có thể giữ hoặc buộc chuyển trạng thái |

Ngay cả khi có thao tác thủ công làm quyền kiểm soát cuối cùng, hệ thống vẫn có thể tự đánh giá và đề xuất điều kiện thoát. Báo cáo cần phân biệt “đã đủ điều kiện phục hồi”, “đã bắt đầu chuyển về bình thường” và “đã hoàn tất phục hồi”.

## 3. Mô hình trạng thái và chuyển đổi

Một mô hình dễ kiểm thử gồm các trạng thái:

1. **NORMAL:** cung cấp đầy đủ chức năng theo SLI/SLO bình thường.
2. **DEGRADED:** cung cấp tập chức năng hạn chế theo chính sách.
3. **RECOVERY_CHECK:** phụ thuộc có dấu hiệu phục hồi; hệ thống chạy probe hoặc đánh giá cửa sổ ổn định.
4. **RESTORING:** khôi phục dữ liệu, queue, cache hoặc chức năng bị tạm dừng trước khi mở đầy đủ lưu lượng.
5. **NORMAL:** các kiểm tra hoàn tất và dịch vụ trở lại mức bình thường.

Nếu kiểm tra phục hồi thất bại trong RECOVERY_CHECK hoặc RESTORING, hệ thống quay lại DEGRADED theo chính sách. Việc chuyển trạng thái phải an toàn khi có nhiều request hoặc nhiều instance cùng đánh giá.

    NORMAL
      | điều kiện lỗi vượt ngưỡng
      v
    DEGRADED
      | phụ thuộc có dấu hiệu phục hồi
      v
    RECOVERY_CHECK
      | probe/cửa sổ ổn định đạt
      v
    RESTORING
      | dữ liệu và chức năng đã sẵn sàng
      v
    NORMAL

    RECOVERY_CHECK hoặc RESTORING
      | probe lỗi, SLI xấu hoặc dữ liệu chưa sẵn sàng
      +--------------------------------------> DEGRADED

Không phải hệ thống nào cũng cần trạng thái RESTORING riêng. Nhưng nếu việc thoát degraded mode cần làm mới cache, xử lý backlog, đồng bộ dữ liệu hoặc tăng tải dần, cần một trạng thái thể hiện các công việc đó để tránh bật tất cả chức năng quá sớm.

## 4. Xác định điều kiện phục hồi

Điều kiện thoát phải phản ánh khả năng thực hiện chức năng thực tế. Chỉ kiểm tra process còn sống hoặc endpoint trả HTTP 200 thường không đủ.

Tùy loại phụ thuộc, tín hiệu có thể gồm:

- Database đã sẵn sàng cho đúng loại thao tác, bao gồm đọc/ghi và vai trò primary/replica.
- Connection pool tạo được session hợp lệ và truy vấn đại diện hoàn tất.
- Broker cho phép publish/consume đúng topic và backlog có thể xử lý.
- API bên ngoài vượt qua xác thực, TLS và một thao tác có thể xác định.
- Cache đã được nạp hoặc xác minh theo revision dữ liệu cần thiết.
- Queue age, replication lag, error rate và latency trở về ngưỡng.
- Các request đầu cuối đại diện hoàn tất với dữ liệu và quyền đúng.

Điều kiện phục hồi nên chia thành:

**Điều kiện cần (hard gates):** thiếu bất kỳ điều kiện nào thì không được thoát degraded mode. Ví dụ, database ghi chưa sẵn sàng, quyền ghi chưa được fencing hoặc dữ liệu phục hồi chưa qua đối soát.

**Điều kiện ổn định (stability signals):** cần duy trì trong một cửa sổ hoặc số mẫu tối thiểu. Ví dụ, tỷ lệ lỗi dưới ngưỡng, p95 latency trong SLO và queue backlog giảm ổn định.

**Điều kiện năng lực (capacity gates):** phụ thuộc không chỉ trả lời mà còn có đủ năng lực tiếp nhận lưu lượng dự kiến. Một database chỉ xử lý được vài probe mỗi giây chưa chắc sẵn sàng nhận toàn bộ traffic.

Các điều kiện này phải được định nghĩa trước khi chạy test. Không nới ngưỡng sau khi xem kết quả để làm cho quá trình thoát có vẻ thành công.

## 5. Probe phục hồi phải đại diện cho chức năng cần bật lại

Probe quá nhẹ có thể tạo false positive. Ví dụ, một TCP connect thành công không chứng minh truy vấn database hoạt động; health endpoint của API có thể trả lời mà không kiểm tra credential hoặc phụ thuộc quan trọng; broker có thể báo node healthy nhưng topic cần dùng chưa có quyền publish.

Probe nên được chọn theo mục tiêu:

| Phụ thuộc/chức năng | Probe tối thiểu có thể cần | Kiểm tra bổ sung trước khi thoát |
| --- | --- | --- |
| Database ghi | Kết nối bằng credential ứng dụng và thao tác ghi thử có thể rollback hoặc vào dữ liệu kiểm thử | Primary role, replication lag, pool health và tính nhất quán |
| Database đọc | Truy vấn đại diện qua đường client thật | Replica lag, dữ liệu mới nhất và quyền đọc |
| Message broker | Publish/consume message kiểm thử trên topic cần dùng | Consumer group, offset, backlog và quyền |
| API ngoài | Request có xác thực và response theo hợp đồng | Latency, quota, lỗi theo endpoint và trạng thái nghiệp vụ |
| Cache | Đọc entry có version đã biết hoặc warm-up key kiểm thử | Revision nguồn, stale entry, hit/miss và tải nguồn chính |
| Dịch vụ định danh | Xác thực tài khoản thử và kiểm tra quyền | Token/credential mới, cache quyền và thời hạn |

Probe không nên tạo tác dụng nghiệp vụ thật ngoài ý muốn. Dùng dữ liệu kiểm thử, thao tác có thể rollback hoặc endpoint health chuyên biệt đã được thiết kế cho mục đích này. Nếu probe tạo giao dịch, phải có ID để đối soát và dọn dẹp.

## 6. Hysteresis: tránh chuyển đổi qua lại liên tục

Khi phụ thuộc vừa phục hồi, chỉ số có thể dao động quanh ngưỡng. Nếu hệ thống thoát degraded mode ngay khi một mẫu thành công và quay lại degraded ngay khi một mẫu lỗi, trạng thái sẽ flapping. Điều này làm người dùng thấy chức năng liên tục bật/tắt, tạo tải lên phụ thuộc và khiến backlog khó ổn định.

Hysteresis dùng điều kiện vào và ra khác nhau hoặc yêu cầu ổn định qua một khoảng thời gian:

- Ngưỡng vào degraded có thể nhạy để bảo vệ hệ thống khi lỗi tăng.
- Ngưỡng thoát degraded có thể nghiêm hơn, yêu cầu tỷ lệ lỗi thấp hơn hoặc latency tốt hơn.
- Điều kiện thoát có thể cần tối thiểu N probe thành công liên tiếp hoặc tỷ lệ thành công trong cửa sổ trượt.
- Sau một lần phục hồi thất bại, có thể tăng thời gian chờ trước lần thử tiếp theo.
- Jitter có thể phân tán thời điểm probe giữa các instance.

Ví dụ minh họa: vào degraded khi tỷ lệ lỗi vượt 5% trong cửa sổ 1 phút; chỉ bắt đầu recovery check khi tỷ lệ lỗi dưới 1% liên tục 5 phút và p95 dưới ngưỡng đã định. Đây là con số giả định để giải thích hysteresis; giá trị thật phải dựa trên SLO, lưu lượng và khả năng phụ thuộc.

Hysteresis không nên tạo thời gian chờ tùy tiện. Nếu cửa sổ thoát quá dài, người dùng có thể bị giữ ở chức năng suy giảm dù hệ thống đã ổn định. Cần đo trade-off giữa nguy cơ flapping và thời gian phục hồi.

## 7. Phục hồi dữ liệu và công việc trước khi thoát

Một số chế độ suy giảm giữ lại công việc hoặc dùng dữ liệu thay thế. Trước khi trở lại bình thường, hệ thống phải xử lý phần chênh lệch.

Các ví dụ:

- Queue thông báo đã tích lũy cần được drain theo tốc độ không làm quá tải nhà cung cấp.
- Cache đã dùng dữ liệu cũ cần refresh hoặc invalidation theo revision mới.
- Giao dịch được tiếp nhận nhưng chưa xác nhận cần tra cứu trạng thái và đối soát.
- Chức năng ghi bị tạm dừng cần kiểm tra request chờ và quyền ghi duy nhất.
- Worker bị pause cần resume theo checkpoint, tránh xử lý trùng.
- Dữ liệu replica cần bắt kịp primary trước khi chuyển traffic đọc.

Không nên thoát degraded mode chỉ vì dependency healthy nếu công việc tồn đọng vẫn có thể làm sai dữ liệu hoặc gây quá tải. Xác định rõ điều kiện backlog, queue age, replication lag và reconciliation trước khi mở lại toàn bộ chức năng.

### Xử lý backlog có giới hạn

Khi queue tích lũy trong thời gian suy giảm, việc mở toàn bộ consumer có thể làm downstream quá tải. Cần tăng concurrency theo bước, theo dõi tuổi message và lỗi xử lý, giữ retry có giới hạn và chuyển message lỗi sang dead-letter theo chính sách. Chỉ kết thúc RESTORING khi backlog và tuổi message đạt tiêu chí, hoặc khi phần còn lại đã được bàn giao an toàn.

### Làm mới cache và dữ liệu tạm

Nếu degraded mode dùng stale cache, cần xác định entry nào được phép tiếp tục phục vụ, entry nào phải refresh và entry nào phải loại. Có thể dùng generation/version để ngăn dữ liệu cũ được ghi lại sau invalidation. Nếu không thể xác minh revision, không dùng entry đó làm căn cứ cho giao dịch quan trọng.

## 8. Khôi phục lưu lượng theo từng bước

Phụ thuộc có thể vừa phục hồi nhưng chưa đủ năng lực nhận toàn bộ traffic. Một lần chuyển đột ngột từ 0% lên 100% có thể tạo đợt tải tăng mạnh, làm phụ thuộc tái lỗi.

Một cách triển khai là tăng lưu lượng theo các bước có điều kiện:

1. Chạy probe và một nhóm request kiểm thử nhỏ.
2. Mở một tỷ lệ traffic giới hạn hoặc một nhóm instance/tenant.
3. Quan sát error rate, latency, pool, queue và tải phụ thuộc trong cửa sổ định trước.
4. Nếu các chỉ số đạt, tăng tỷ lệ traffic theo bước tiếp theo.
5. Nếu có dấu hiệu suy giảm, dừng tăng và quay lại chế độ an toàn.
6. Chỉ đánh dấu NORMAL khi toàn bộ tiêu chí phục hồi và luồng nghiệp vụ đã đạt.

Tỷ lệ và thời gian mỗi bước cần dựa vào năng lực thực tế. Nếu dùng canary hoặc traffic shifting, cần có khả năng quan sát theo nhóm traffic để phân biệt lỗi của phần đã mở với phần vẫn đang suy giảm.

## 9. Phạm vi trạng thái giữa nhiều instance

Trong hệ thống nhiều instance, trạng thái degraded có thể được quản lý cục bộ hoặc phối hợp ở cấp dịch vụ. Hai cách có đặc tính khác nhau:

- **Cục bộ:** mỗi instance tự đánh giá phụ thuộc và chuyển trạng thái. Một instance có thể thoát trước instance khác. Cần bảo đảm điều này không làm tải tổng vượt năng lực hoặc tạo hành vi nghiệp vụ không nhất quán.
- **Chia sẻ:** trạng thái được lưu ở control plane hoặc một kho chung. Cần kiểm tra tính sẵn sàng, độ trễ truyền trạng thái, quyền cập nhật và cách xử lý khi control plane lỗi.
- **Kết hợp:** instance tự bảo vệ cục bộ nhưng nhận chính sách hoặc epoch chung để phối hợp mở lại chức năng.

Các vấn đề cần kiểm tra:

- Nhiều instance có cùng phiên bản policy và cùng ngưỡng không?
- Instance mới khởi động có biết trạng thái degraded hiện tại không?
- Sự kiện phục hồi bị trùng hoặc đến sai thứ tự có làm chuyển trạng thái sai không?
- Một instance mất liên lạc với control plane sẽ giữ chế độ an toàn hay tự thoát?
- Có fencing/epoch để một instance cũ không ghi đè trạng thái mới không?
- Khi chỉ một vùng phục hồi, traffic có được định tuyến theo vùng và năng lực không?

Không nên giả định trạng thái của một instance đại diện cho toàn dịch vụ. Báo cáo cần ghi trạng thái theo instance hoặc nhóm, cùng thời điểm hội tụ.

## 10. Kiểm thử chế độ suy giảm tự kết thúc

Một bài kiểm thử cần chứng minh cả ba phần: vào degraded đúng lúc, duy trì an toàn trong lúc sự cố và tự thoát sau khi phục hồi thật sự.

### Chuẩn bị

1. Chọn luồng nghiệp vụ và xác định chức năng bình thường, chức năng suy giảm và giới hạn được phép.
2. Xác định phụ thuộc kích hoạt chế độ suy giảm và tín hiệu phục hồi.
3. Định nghĩa hard gates, stability window, capacity gates và điều kiện quay lại degraded.
4. Ghi config revision, phiên bản ứng dụng, dữ liệu, tải và ngưỡng SLI/SLO.
5. Chuẩn bị probe an toàn, dữ liệu đối soát và điều kiện dừng.

### Thực hiện

1. Chạy dịch vụ ở NORMAL và ghi baseline.
2. Tạo lỗi phụ thuộc hoặc quá tải có kiểm soát.
3. Xác minh dịch vụ chuyển sang DEGRADED theo ngưỡng; chức năng còn lại hoạt động đúng.
4. Khôi phục phụ thuộc nhưng duy trì một số điều kiện chưa đạt trong môi trường thử để kiểm tra không thoát sớm.
5. Cho probe và chỉ số phục hồi đạt lần lượt; xác minh hệ thống chỉ chuyển sang RECOVERY_CHECK khi hard gates đã sẵn sàng.
6. Tạo một probe lỗi hoặc latency vượt ngưỡng trong cửa sổ ổn định; xác minh hệ thống quay lại DEGRADED và không mở traffic toàn phần.
7. Cho các probe đạt liên tục theo chính sách; xác minh RESTORING thực hiện refresh dữ liệu, drain backlog hoặc các bước cần thiết.
8. Xác minh traffic tăng theo kế hoạch và luồng nghiệp vụ đầu cuối hoạt động đúng.
9. Xác nhận trạng thái NORMAL tự động được ghi nhận khi mọi tiêu chí đạt.
10. Theo dõi thêm một cửa sổ sau phục hồi để phát hiện flapping hoặc lỗi quay lại.

### Kiểm tra kết thúc đúng điều kiện

Không chỉ kiểm tra “cuối cùng trạng thái đã là NORMAL”. Cần chứng minh:

- Tất cả hard gates đã đạt trước khi bắt đầu thoát.
- Stability window và số mẫu tối thiểu đã đủ.
- Không có probe hoặc SLI bắt buộc bị bỏ qua.
- Backlog, cache và dữ liệu tạm được xử lý theo tiêu chí.
- Traffic được mở lại theo giới hạn đã định.
- Không có lỗi hoặc flapping ngay sau khi chuyển NORMAL.
- Nếu điều kiện phục hồi mất đi giữa chừng, hệ thống quay lại trạng thái an toàn.

## 11. Ma trận tình huống cần kiểm tra

| Tình huống | Cách tạo | Kết quả mong đợi |
| --- | --- | --- |
| Phụ thuộc phục hồi ổn định | Khôi phục endpoint và duy trì SLI tốt | Degraded tự kết thúc sau khi đủ probe và stability window |
| Probe thành công một lần | Cho một probe thành công rồi làm phụ thuộc lỗi lại | Không thoát degraded chỉ từ một mẫu |
| Health endpoint tốt nhưng thao tác thật lỗi | Health trả thành công, query/operation đại diện thất bại | Hard gate chưa đạt; tiếp tục degraded |
| Latency dao động quanh ngưỡng | Thay đổi độ trễ gần ngưỡng thoát | Hysteresis ngăn flapping |
| Phụ thuộc khỏe nhưng backlog lớn | Khôi phục broker nhưng giữ queue backlog cao | Chưa mở toàn bộ traffic hoặc consumer |
| Cache còn dữ liệu cũ | Khôi phục snapshot cache trước revision nguồn | Refresh/verify trước khi kết thúc degraded |
| Một instance chưa nhận sự kiện | Làm một instance bỏ lỡ config/event phục hồi | Không tuyên bố toàn dịch vụ NORMAL; phát hiện instance lệch |
| Control plane mất liên lạc | Ngắt kết nối instance đến nơi lưu trạng thái chung | Instance giữ chính sách an toàn theo thiết kế |
| Reconnect gây quá tải | Cho nhiều client reconnect cùng lúc | Traffic tăng có giới hạn; không tái kích hoạt lỗi |
| Phục hồi rồi tái lỗi | Cho SLI đạt rồi gây lỗi lại ngay sau chuyển NORMAL | Tự quay lại DEGRADED theo ngưỡng vào |
| Tác vụ nền chưa đối soát | Giữ một số message/giao dịch chưa xác định | Chưa kết thúc RESTORING cho đến khi có kết quả an toàn |
| Thời gian suy giảm vượt giới hạn | Giữ phụ thuộc lỗi lâu hơn degraded-mode maximum duration | Cảnh báo/escalation theo chính sách, không giữ chế độ im lặng vô hạn |

## 12. Đo thời gian và chất lượng phục hồi

Ghi các mốc:

- t_degraded: thời điểm dịch vụ vào chế độ suy giảm.
- t_dependency_ready: thời điểm phụ thuộc đạt readiness theo chức năng cần dùng.
- t_recovery_check: thời điểm bắt đầu kiểm tra phục hồi.
- t_stability_met: thời điểm cửa sổ ổn định và số mẫu tối thiểu đạt.
- t_restoring: thời điểm bắt đầu khôi phục dữ liệu/chức năng.
- t_normal: thời điểm dịch vụ chuyển về NORMAL.
- t_service_slo: thời điểm SLI/SLO đầu cuối trở lại ngưỡng.

Các khoảng đo:

- Thời gian phụ thuộc phục hồi = t_dependency_ready - t_degraded.
- Thời gian chờ xác nhận ổn định = t_stability_met - t_dependency_ready.
- Thời gian restore = t_normal - t_restoring.
- Thời gian ở degraded mode = t_normal - t_degraded.
- Thời gian đến khi SLO phục hồi = t_service_slo - t_degraded.

Không giả định t_normal luôn bằng t_service_slo. Dịch vụ có thể chuyển trạng thái quá sớm và cần thêm thời gian để backlog hoặc latency trở về bình thường. Nếu vậy, tiêu chí kết thúc chưa phản ánh đúng trạng thái phục vụ. Cần định nghĩa trước liệu trạng thái NORMAL có yêu cầu SLI đạt ngay hay cần một bước xác nhận sau chuyển đổi.

Với thời lượng và cửa sổ đo, dùng đồng hồ đồng bộ giữa các thành phần; duration trong một tiến trình nên dùng monotonic clock. Ghi rõ nguồn timestamp, clock skew và khoảng trống telemetry.

## 13. Quan sát và bằng chứng

Một báo cáo cần cho thấy vì sao chế độ suy giảm bắt đầu, vì sao nó được phép kết thúc và chức năng đã thực sự phục hồi:

- Trạng thái hiện tại, lịch sử chuyển đổi và policy/config version.
- Lý do vào DEGRADED và các chức năng bị hạn chế.
- Probe result, hard gate, stability window, số mẫu và ngưỡng thoát.
- Error rate, latency p95/p99, throughput và các SLI theo luồng nghiệp vụ.
- Trạng thái dependency, connection pool, circuit breaker và capacity.
- Queue backlog, queue age, retry, dead-letter và replication lag.
- Cache generation/version, số entry được refresh hoặc loại bỏ.
- Số giao dịch chưa xác định và kết quả đối soát.
- Traffic ramp percentage, thời điểm mở từng bước và kết quả canary.
- Thời điểm NORMAL và thời điểm SLI đầu cuối đạt lại ngưỡng.

Metric có thể gồm degraded_mode_state, degraded_mode_transitions_total, recovery_probe_success_total, recovery_check_duration, degraded_duration, restore_backlog và traffic_ramp_percent. Nhãn nên có tập giá trị giới hạn như service, mode, dependency và result; không dùng request ID hoặc user ID làm nhãn metric.

Log và trace nên liên kết bằng Run ID/Experiment ID, instance, config revision và timestamp. Không chỉ lưu trạng thái cuối; cần có lịch sử chuyển trạng thái để phát hiện thoát sớm, flapping hoặc instance không hội tụ.

## 14. Những lỗi thường gặp

- Thoát degraded mode ngay sau một health check thành công.
- Dùng probe không đại diện cho thao tác mà người dùng cần.
- Không phân biệt phụ thuộc healthy với phụ thuộc đủ capacity.
- Không có stability window hoặc hysteresis nên trạng thái flapping.
- Mở toàn bộ traffic ngay lập tức khi phụ thuộc vừa phục hồi.
- Bỏ qua backlog, cache cũ, transaction chưa xác định hoặc message chưa xử lý.
- Một instance thoát degraded trong khi instance khác vẫn chưa sẵn sàng.
- Sự kiện phục hồi cũ hoặc trùng làm ghi đè trạng thái hiện hành.
- Không có giới hạn thời gian ở degraded mode hoặc không cảnh báo khi quá hạn.
- Chỉ đo thời điểm dependency ready mà không đo thời điểm service SLO phục hồi.
- Coi việc chuyển state sang NORMAL là bằng chứng chức năng đã hoạt động bình thường.

## 15. Checklist xác minh degraded mode tự kết thúc

- [ ] Điều kiện vào degraded và tập chức năng bị hạn chế được định nghĩa rõ.
- [ ] Hard gates, stability signals và capacity gates được xác định trước.
- [ ] Probe đại diện cho đúng thao tác và quyền mà ứng dụng cần.
- [ ] Một probe thành công đơn lẻ không làm thoát sớm nếu policy yêu cầu ổn định.
- [ ] Hysteresis và cửa sổ ổn định ngăn flapping.
- [ ] Cache, backlog, transaction và dữ liệu tạm được xử lý trước khi mở đủ chức năng.
- [ ] Traffic được khôi phục theo bước và có điều kiện dừng/quay lui.
- [ ] Nhiều instance hội tụ đúng hoặc trạng thái lệch được phát hiện.
- [ ] Khi phụ thuộc tái lỗi trong recovery, hệ thống quay lại degraded an toàn.
- [ ] Degraded mode có thời hạn và cảnh báo/escalation khi vượt giới hạn.
- [ ] Thời gian dependency ready, recovery check, NORMAL và SLO recovered được đo riêng.
- [ ] Bằng chứng bao gồm policy version, state transitions, probe, SLI và đối soát dữ liệu.

Chế độ suy giảm chỉ nên tự kết thúc khi phụ thuộc đã sẵn sàng theo đúng chức năng, các chỉ số ổn định đủ lâu, năng lực đáp ứng tải và dữ liệu/công việc tồn đọng đã được xử lý an toàn. Kiểm thử toàn bộ chuyển đổi từ DEGRADED qua RECOVERY_CHECK và RESTORING về NORMAL giúp chứng minh hệ thống không giữ suy giảm quá lâu, cũng không mở lại quá sớm khi phục hồi chưa bền vững.
