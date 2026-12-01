# Xác minh đồng bộ thời gian cho log, xác thực và tác vụ theo lịch

Đồng hồ hệ thống cần đủ chính xác và nhất quán để các thành phần ghi nhận sự kiện, xác thực danh tính và thực thi công việc theo thời gian hoạt động đúng. Khi máy chủ lệch giờ, log từ nhiều dịch vụ có thể bị sắp xếp sai, token hợp lệ có thể bị từ chối, chứng thư TLS có thể bị xem là chưa có hiệu lực hoặc đã hết hạn, và tác vụ theo lịch có thể chạy sớm, muộn hoặc lặp lại.

Đồng bộ thời gian là một kiểm soát vận hành có ảnh hưởng trực tiếp đến khả năng quan sát, bảo mật và độ tin cậy. Trong Operational Readiness, nhóm cần xác định nguồn thời gian, cách đồng bộ trên từng nền tảng, giới hạn sai lệch chấp nhận được, cách phát hiện mất đồng bộ và phương án xử lý khi nguồn thời gian không khả dụng. Việc chỉ cấu hình một máy chủ NTP trong tài liệu chưa đủ; cần có bằng chứng rằng các node thực sự đồng bộ và các ứng dụng xử lý thời gian đúng cách.

Với module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nội dung này giúp nhóm đánh giá khả năng truy vết sự cố qua log và trace, bảo đảm luồng xác thực hoạt động ổn định, và vận hành các tác vụ định kỳ có thể dự đoán. Phạm vi bao gồm đồng hồ hệ thống, UTC và múi giờ, NTP/Chrony, container và nền tảng điều phối, xác thực dựa trên thời gian, lịch chạy, quan sát và kiểm thử readiness.

## Vì sao thời gian chính xác quan trọng?

Các máy trong hệ thống phân tán có đồng hồ riêng. Dù được cấu hình cùng múi giờ, chúng vẫn có thể lệch nhau do sai khác phần cứng, bộ dao động, tải, cấu hình đồng bộ hoặc nguồn thời gian. Mỗi máy có thể ghi timestamp khác nhau cho cùng một chuỗi sự kiện.

Sai lệch thời gian thường gây ra các nhóm vấn đề sau:

| Lĩnh vực | Hậu quả khi đồng hồ lệch |
|---|---|
| Log và audit | Sự kiện xuất hiện sai thứ tự; khó xác định request bắt đầu ở đâu, lỗi xảy ra trước hay sau thay đổi, hoặc ai thực hiện hành động trước |
| Distributed tracing | Span ở dịch vụ downstream có timestamp sớm hơn span upstream; thời lượng tính từ timestamp của hai máy có thể âm hoặc vô lý |
| Token và phiên xác thực | JWT hoặc token có `nbf`, `iat`, `exp` có thể bị từ chối sớm, được chấp nhận lâu hơn dự kiến hoặc không thể làm mới đúng lúc |
| TLS và chứng thư | Kiểm tra `notBefore` và `notAfter` có thể thất bại khi đồng hồ máy khách hoặc máy chủ sai |
| Kerberos và giao thức có chống replay | Sai lệch vượt ngưỡng cho phép có thể khiến xác thực thất bại hoặc bị xem là nguy cơ phát lại |
| Tác vụ theo lịch | Job chạy sớm, muộn, bỏ lỡ hoặc chạy hai lần khi đồng hồ nhảy, múi giờ đổi hoặc DST bắt đầu/kết thúc |
| Replication và dữ liệu | Timestamp dùng để sắp xếp, kiểm tra freshness hoặc xử lý xung đột có thể gây kết quả sai nếu ứng dụng dựa vào thời gian tường |
| Lock và lease | Lease hết hạn sớm hoặc muộn theo nhận định của các node khác nhau; hai tiến trình có thể cùng tin rằng mình đang giữ quyền sở hữu |
| SLO và điều tra sự cố | Cửa sổ đo, thời điểm bắt đầu sự cố, thời gian phản hồi và quan hệ với bản phát hành bị sai lệch |

Đồng bộ thời gian không làm mọi máy có cùng một thời điểm tuyệt đối. Mục tiêu thực tế là giữ sai lệch trong giới hạn đã xác định, biết độ bất định của phép đo và bảo đảm ứng dụng không giả định thứ tự toàn cục chỉ từ timestamp.

## Phân biệt đồng hồ tường, đồng hồ đơn điệu và múi giờ

### Đồng hồ tường (wall clock)

Đồng hồ tường biểu diễn thời điểm lịch, thường được hệ điều hành cung cấp qua system clock. Nó được dùng để ghi timestamp, kiểm tra thời hạn token, so sánh với thời điểm hết hạn chứng thư và kích hoạt lịch chạy. Giá trị có thể được điều chỉnh bởi dịch vụ đồng bộ thời gian, quản trị viên hoặc thay đổi cấu hình.

Đồng hồ tường có thể tiến hoặc lùi khi hệ thống sửa sai lệch. Vì vậy, không nên dùng nó để đo khoảng thời gian thực thi trong một tiến trình. Nếu đồng hồ được chỉnh lùi giữa hai lần đọc, phép trừ timestamp có thể cho thời lượng âm.

### Đồng hồ đơn điệu (monotonic clock)

Đồng hồ đơn điệu dùng để đo khoảng thời gian. Giá trị của nó tăng đều trong suốt vòng đời mà không bị điều chỉnh lùi theo việc sửa giờ lịch. Các API như `System.nanoTime()` trong Java hoặc `time.monotonic()` trong Python phù hợp để đo timeout, latency, deadline tương đối và thời lượng retry.

Không dùng giá trị monotonic như timestamp có thể chia sẻ giữa các máy hoặc lưu làm thời điểm lịch. Mốc monotonic thường chỉ có ý nghĩa trong phạm vi hệ điều hành/boot cụ thể. Khi cần deadline truyền giữa dịch vụ, dùng thời điểm tường có quy ước rõ ràng hoặc truyền ngân sách thời gian còn lại theo hợp đồng đã thiết kế.

### Múi giờ và UTC

UTC là hệ quy chiếu thời gian chung phù hợp cho trao đổi và lưu trữ timestamp. Múi giờ là quy tắc chuyển đổi thời điểm UTC sang giờ địa phương, bao gồm độ lệch và các thay đổi theo lịch sử hoặc quy định pháp luật. `Asia/Ho_Chi_Minh` là tên múi giờ IANA có thể dùng để hiển thị giờ Việt Nam; không nên tự cộng cố định một số giờ trong code vì quy tắc múi giờ có thể thay đổi.

Thực hành phổ biến:

- Đồng bộ đồng hồ hệ thống theo nguồn thời gian đáng tin cậy.
- Lưu thời điểm sự kiện dưới dạng UTC hoặc epoch với độ chính xác được xác định.
- Chỉ chuyển sang múi giờ địa phương ở lớp hiển thị hoặc khi định nghĩa lịch nghiệp vụ yêu cầu.
- Lưu tên múi giờ IANA cùng lịch chạy theo giờ địa phương để xử lý thay đổi DST hoặc quy định vùng.
- Phân biệt timestamp sự kiện, timestamp ingest và timestamp xử lý khi dữ liệu đi qua nhiều hệ thống.

Ví dụ, một sự kiện xảy ra tại `2026-12-01T03:15:00Z` có thể được hiển thị theo múi giờ Việt Nam là `2026-12-01 10:15:00 +07:00`. Giá trị UTC biểu diễn cùng một thời điểm, còn phần offset chỉ cách trình bày tại một múi giờ.

## NTP và cơ chế đồng bộ thời gian

Network Time Protocol (NTP) cho phép máy khách ước lượng độ lệch giữa đồng hồ cục bộ và nguồn thời gian từ xa, đồng thời điều chỉnh đồng hồ để giảm sai lệch. NTP thường sử dụng UDP port 123. Nguồn thời gian có thể đến từ máy chủ nội bộ, thiết bị mạng, dịch vụ thời gian của cloud hoặc nguồn công cộng được tổ chức phê duyệt.

### Các khái niệm cần hiểu

- **Offset:** chênh lệch ước lượng giữa đồng hồ cục bộ và nguồn tham chiếu. Offset có dấu cho biết đồng hồ đang nhanh hay chậm theo quy ước của công cụ.
- **Delay / round-trip delay:** thời gian trao đổi gói tin, ảnh hưởng độ tin cậy của phép ước lượng offset.
- **Jitter:** mức biến động của các phép đo offset hoặc delay qua thời gian, tùy cách công cụ định nghĩa.
- **Drift:** tốc độ đồng hồ phần cứng chạy nhanh hoặc chậm so với thời gian tham chiếu.
- **Stratum:** khoảng cách logic từ nguồn tham chiếu. Stratum thấp thường gần nguồn hơn, nhưng số stratum nhỏ không tự chứng minh nguồn đáng tin hoặc chính xác.
- **Leap second:** điều chỉnh liên quan đến chênh lệch giữa UTC và thời gian quay của Trái Đất. Hệ thống và nhà cung cấp có thể xử lý bằng cách chèn, lặp hoặc smear theo chính sách.
- **Holdover:** khoảng thời gian thiết bị tiếp tục duy trì thời gian tương đối khi tạm mất nguồn tham chiếu, dựa trên độ ổn định của đồng hồ nội bộ.

NTP thường ước lượng offset từ thời điểm gửi và nhận ở cả hai phía, đồng thời giả định một số đặc tính về đường truyền. Bất đối xứng mạng, độ trễ lớn, mất gói hoặc nguồn sai có thể làm phép đo kém chính xác. Một node hiển thị trạng thái “synchronized” vẫn cần được theo dõi offset, độ ổn định và nguồn mà nó đang chọn.

### Chọn nguồn thời gian

Ưu tiên nguồn được tổ chức hoặc nhà cung cấp nền tảng quản lý. Trong mạng doanh nghiệp, có thể triển khai một tập máy chủ thời gian nội bộ lấy nguồn từ các upstream được phê duyệt, sau đó các node đồng bộ về các máy nội bộ này. Mô hình phân cấp giúp kiểm soát firewall, nguồn tin cậy và lưu lượng.

Khi chọn nguồn, xem xét:

- Nguồn có được tổ chức phê duyệt và có chủ sở hữu vận hành không?
- Có nhiều nguồn độc lập để phát hiện một nguồn sai hoặc mất kết nối không?
- Nguồn có sẵn trong từng vùng mạng, vùng cloud hoặc site dự phòng không?
- UDP 123 có được cho phép đúng chiều và đúng phạm vi không?
- Có chính sách xác thực nguồn hoặc bảo vệ chống giả mạo phù hợp không?
- Có giám sát offset, reachability, stratum, nguồn đang chọn và trạng thái holdover không?
- Nhà cung cấp có công bố chính sách leap smear hoặc cách xử lý leap second không?

Không cấu hình tất cả node chỉ trỏ đến một máy chủ duy nhất nếu dịch vụ cần sẵn sàng cao. Một nguồn duy nhất là điểm lỗi chung và có thể trở thành điểm phát tán thời gian sai. Dùng nhiều nguồn theo khuyến nghị của nền tảng và tránh tự kết hợp nguồn có chính sách leap smear không tương thích.

## Triển khai đồng bộ thời gian trên máy chủ và nền tảng

### Linux với Chrony

Chrony là một triển khai NTP phổ biến trên Linux, phù hợp cả máy luôn kết nối mạng lẫn máy có kết nối không ổn định. Dịch vụ thường gồm `chronyd` và công cụ `chronyc` để truy vấn trạng thái.

Ví dụ cấu hình rút gọn trong `/etc/chrony/chrony.conf` hoặc đường dẫn tương ứng của bản phân phối:

```conf
server ntp-a.internal.example iburst
server ntp-b.internal.example iburst
server ntp-c.internal.example iburst

makestep 1.0 3
rtcsync
```

Đây là cấu hình minh họa. Tên host, chính sách step/slew, quyền truy cập và nguồn thời gian phải phù hợp với môi trường. `iburst` giúp đồng bộ ban đầu nhanh hơn bằng cách gửi một loạt gói thăm dò. `makestep` cho phép hiệu chỉnh bước trong một số lần cập nhật đầu nếu offset vượt ngưỡng; cần cân nhắc vì thay đổi bước thời gian có thể ảnh hưởng ứng dụng đang chạy. `rtcsync` hỗ trợ đồng bộ đồng hồ phần cứng (RTC) theo cơ chế của hệ điều hành.

Các lệnh kiểm tra thường dùng:

```bash
timedatectl status
chronyc tracking
chronyc sources -v
chronyc sourcestats -v
```

`timedatectl status` cho biết đồng hồ hệ thống, múi giờ và trạng thái đồng bộ do hệ thống quản lý. `chronyc tracking` hiển thị nguồn tham chiếu, stratum, offset và các thông tin ước lượng. `chronyc sources -v` liệt kê nguồn và trạng thái lựa chọn. Cần đọc ý nghĩa ký hiệu theo tài liệu phiên bản đang cài; không chỉ dựa vào việc lệnh trả exit code 0.

Không chạy đồng thời nhiều daemon NTP độc lập cùng điều chỉnh system clock trên một máy nếu cấu hình nền tảng không hỗ trợ. Chọn một cơ chế đồng bộ do hệ điều hành hoặc image chuẩn quản lý, ghi rõ owner và cách cập nhật cấu hình.

### systemd-timesyncd và các dịch vụ thời gian khác

Một số bản Linux sử dụng `systemd-timesyncd` hoặc dịch vụ do nhà cung cấp phân phối. Máy có thể dùng `timedatectl timesync-status` để xem trạng thái nếu phiên bản hỗ trợ. Tên file cấu hình và cách bật dịch vụ khác nhau giữa các bản phân phối. Trước khi áp dụng lệnh, xác minh dịch vụ đồng bộ đang hoạt động để tránh hai daemon cùng điều chỉnh đồng hồ.

### Windows Time Service

Trên Windows domain, Windows Time Service (`W32Time`) thường đồng bộ theo cấu trúc domain và chính sách Active Directory. Máy chủ domain có vai trò phù hợp có thể lấy thời gian từ nguồn ngoài được chỉ định; các máy thành viên thường đồng bộ theo hierarchy domain. Không nên cấu hình từng máy thành viên trỏ đến một nguồn công cộng riêng nếu tổ chức đã quản lý thời gian qua domain.

Có thể xem trạng thái bằng các lệnh quản trị như:

```powershell
w32tm /query /status
w32tm /query /source
w32tm /query /peers
```

Thay đổi cấu hình W32Time cần theo chính sách domain và quyền quản trị. Sau thay đổi, xác minh nguồn thực tế, trạng thái đồng bộ và độ lệch đo được trên các máy đại diện.

### Cloud và máy ảo

Nhà cung cấp cloud có thể cung cấp endpoint thời gian tối ưu cho hạ tầng của họ, đôi khi có khả năng độ chính xác cao hoặc tích hợp với dịch vụ đồng bộ riêng. Dùng đúng endpoint và cấu hình do nhà cung cấp công bố cho loại instance, network và khu vực đang chạy. Không giả định endpoint nội bộ của một cloud có thể truy cập từ cloud khác hoặc từ mạng on-premises.

Máy ảo có thể chịu ảnh hưởng từ host clock, hypervisor, suspend/resume, live migration hoặc snapshot restore. Hệ điều hành khách vẫn cần cơ chế đồng bộ được hỗ trợ. Nếu workload nhạy với thời gian, kiểm tra offset sau khi VM resume, migrate hoặc phục hồi từ snapshot.

### Container và Kubernetes

Container thông thường dùng chung kernel và clock của node host; nó không có một đồng hồ phần cứng độc lập để tự đồng bộ bằng NTP. Vì vậy, đồng bộ thời gian cần được quản lý ở node hoặc nền tảng máy chủ. Không cài NTP daemon trong từng container ứng dụng như cách xử lý mặc định.

Trong Kubernetes, cần kiểm tra thời gian trên tất cả node có thể chạy workload, bao gồm node pool, vùng và nhóm autoscaling. Pod có thể được schedule sang node khác sau rollout hoặc reschedule, nên chỉ xác minh một node là chưa đủ. Với workload chạy trên nhiều cluster hoặc cloud, đồng bộ theo từng miền hạ tầng và xác minh offset giữa các miền.

Đảm bảo container có timezone database phù hợp nếu ứng dụng chuyển timestamp sang giờ địa phương. Tuy nhiên, giữ system clock theo UTC thường giúp log nhất quán và giảm nhầm lẫn. Nếu container dùng image tối giản thiếu tzdata, các phép chuyển đổi múi giờ có thể sai hoặc thất bại dù đồng hồ node chính xác.

## Sai lệch thời gian và cách hiệu chỉnh

Khi phát hiện đồng hồ lệch, cần biết mức lệch, chiều lệch, thời gian kéo dài, số node ảnh hưởng và các dịch vụ đang phụ thuộc vào thời gian đó. Có hai cách hiệu chỉnh phổ biến:

- **Slew:** điều chỉnh tốc độ đồng hồ dần dần để bù offset. Cách này tránh nhảy thời gian nhưng có thể cần thời gian để hội tụ.
- **Step:** đặt đồng hồ nhảy trực tiếp đến thời điểm mới. Cách này sửa offset nhanh nhưng có thể khiến timestamp nhảy tiến hoặc lùi, ảnh hưởng timeout, log, lịch chạy và ứng dụng đang hoạt động.

Chính sách hiệu chỉnh nên phân biệt giai đoạn khởi động với máy đang phục vụ. Một bước chỉnh lớn lúc boot có thể chấp nhận được trước khi ứng dụng nhận traffic; step giữa lúc production đang chạy cần đánh giá tác động và có thể yêu cầu drain hoặc bảo trì. Không thực hiện lệnh chỉnh giờ thủ công trên nhiều máy mà không xác định nguồn và kế hoạch đồng bộ lại.

Đối với ứng dụng, không giả định timestamp luôn tăng đơn điệu. Dùng monotonic clock để đo timeout và thời lượng. Khi xử lý sự kiện phân tán, dùng request ID, trace ID, sequence number, offset của message hoặc version/causal metadata để xác định quan hệ; timestamp là tín hiệu hỗ trợ chứ không phải bằng chứng duy nhất về thứ tự nhân quả.

### Leap second và leap smear

Leap second là tình huống đặc biệt có thể khiến đồng hồ hoặc nguồn thời gian áp dụng điều chỉnh theo chính sách. Một số nhà cung cấp smear thời gian trong một khoảng, thay vì chèn hoặc lặp một giây tại một thời điểm. Nếu các nguồn upstream và downstream dùng chính sách khác nhau, đồng hồ có thể lệch đáng kể trong giai đoạn smear.

Nhóm cần ghi chính sách leap handling của nguồn thời gian và chọn nguồn tương thích trong cùng hệ thống. Các ứng dụng không nên giả định mọi ngày đều có đúng cùng một số giây đo theo quy ước lịch. Với tác vụ tài chính hoặc nghiệp vụ nhạy cảm, làm rõ quy tắc thời gian được dùng trong hợp đồng dữ liệu và kiểm thử biên thời gian.

## Đồng bộ thời gian cho log và truy vết sự cố

Log cần timestamp có định dạng và độ chính xác nhất quán. Khuyến nghị lưu timestamp sự kiện ở UTC, có offset hoặc `Z`, và dùng định dạng chuẩn như RFC 3339/ISO 8601. Ví dụ:

```json
{
  "timestamp": "2026-12-01T03:15:00.123Z",
  "service": "orders-api",
  "instance": "orders-api-7d8c9",
  "trace_id": "example-trace-id",
  "event": "order_created"
}
```

Trong pipeline log, phân biệt:

- **Event time:** thời điểm ứng dụng cho rằng sự kiện xảy ra.
- **Observed/ingest time:** thời điểm collector hoặc hệ thống log nhận sự kiện.
- **Processing time:** thời điểm pipeline xử lý hoặc lưu trữ sự kiện.

Nếu event time lệch nhưng ingest time bình thường, nhóm có thể phát hiện vấn đề ở nguồn ghi log. Nếu cả hai lệch, cần kiểm tra collector và nền tảng lưu trữ. Giữ cả timestamp và nguồn tạo timestamp giúp điều tra, nhất là khi log đến muộn hoặc được buffer trước khi gửi.

Với distributed tracing, thời lượng span nên được tính ở cùng tiến trình bằng monotonic clock khi có thể. Khi hiển thị span giữa nhiều máy, hệ thống có thể hiệu chỉnh hoặc đánh dấu clock skew; không nên kết luận một service xử lý âm thời gian chỉ dựa trên timestamp bắt đầu/kết thúc từ hai host khác nhau. Trace ID và quan hệ parent/child giúp xác định luồng xử lý ngay cả khi đồng hồ lệch nhẹ.

Các kiểm tra trong ORR nên bao gồm:

- Log từ các node khác nhau dùng UTC và định dạng timestamp thống nhất.
- Có trường định danh instance, service, environment, release và trace/request ID.
- Collector giữ được event time và ingest time khi cần điều tra log đến muộn.
- Dashboard có thể phát hiện timestamp bất thường hoặc log đến trễ.
- Quy trình incident response ghi nhận thời điểm theo một quy ước chung.

## Đồng bộ thời gian cho xác thực và bảo mật

Nhiều cơ chế bảo mật sử dụng thời gian để giới hạn hiệu lực và chống replay. Đồng hồ lệch có thể tạo lỗi khó hiểu vì một thành phần cho rằng token hoặc chứng thư hợp lệ, còn thành phần khác cho rằng nó chưa có hiệu lực hoặc đã hết hạn.

### JWT và token có thời hạn

JWT có thể chứa các claim thời gian như:

- `iat`: thời điểm token được phát hành.
- `nbf`: thời điểm token bắt đầu có hiệu lực.
- `exp`: thời điểm token hết hiệu lực.

Resource server so sánh các giá trị này với thời gian hiện tại của nó. Nếu đồng hồ resource server chạy nhanh, token có thể bị coi là hết hạn sớm. Nếu đồng hồ chạy chậm, token có thể được chấp nhận lâu hơn dự kiến. Một số thư viện hỗ trợ clock skew/leeway để chịu được sai lệch nhỏ, nhưng giá trị này phải được giới hạn và thống nhất; tăng leeway quá lớn làm kéo dài cửa sổ chấp nhận token.

Khi điều tra lỗi xác thực, kiểm tra timestamp trên issuer, resource server và thời điểm phát hành token. Không ghi token đầy đủ vào log. Chỉ ghi claim thời gian đã được làm sạch, issuer, audience, mã lỗi và trace ID theo chính sách bảo mật.

### TLS và chứng thư số

Chứng thư X.509 có khoảng hiệu lực xác định bởi `notBefore` và `notAfter`. Máy có đồng hồ sai có thể từ chối chứng thư hợp lệ hoặc chấp nhận chứng thư trong khoảng thời gian không đúng như dự kiến. Đồng bộ thời gian là một điều kiện cần cho TLS, nhưng không thay thế xác minh chain, hostname, trust store và trạng thái thu hồi khi áp dụng.

Theo dõi thời gian hết hạn chứng thư và đồng bộ đồng hồ trên cả client, server, proxy, ingress và workload. Khi chứng thư mới vừa được phát hành, đồng hồ sai có thể khiến `notBefore` nằm trong tương lai theo nhận định của một node. Runbook cần phân biệt lỗi thời gian với lỗi chain hoặc hostname.

### Kerberos và cơ chế chống replay

Kerberos sử dụng timestamp và giới hạn clock skew để chống phát lại. Nếu client và KDC lệch quá ngưỡng chính sách, xác thực có thể thất bại dù mật khẩu hoặc key đúng. Các giao thức có timestamp, nonce hoặc thời hạn ngắn khác cũng có thể bị ảnh hưởng tương tự.

Không nên tăng ngưỡng clock skew để che giấu lỗi đồng bộ kéo dài. Hãy sửa nguồn thời gian và kiểm tra các máy tham gia xác thực. Với môi trường domain, tuân thủ hierarchy thời gian và chính sách của domain controller.

## Đồng bộ thời gian cho tác vụ theo lịch

Tác vụ theo lịch thường được định nghĩa theo giờ UTC hoặc giờ địa phương. Chọn cách biểu diễn phụ thuộc vào ý nghĩa nghiệp vụ:

- Dùng UTC cho tác vụ cần chạy tại một thời điểm tuyệt đối, ví dụ một lần xử lý dữ liệu lúc `03:00Z`.
- Dùng múi giờ IANA cho tác vụ gắn với giờ địa phương, ví dụ gửi báo cáo lúc 08:00 theo giờ Việt Nam.
- Lưu timezone cùng lịch và phiên bản quy tắc nếu hệ thống cần tái hiện lịch sử hoặc xử lý thay đổi luật múi giờ.
- Xác định rõ hành vi khi hệ thống scheduler hoặc worker ngừng hoạt động đúng thời điểm cần chạy.

### DST và giờ địa phương không tồn tại hoặc lặp lại

Ở vùng có daylight saving time (DST), khi chuyển sang giờ mùa hè, một khoảng giờ địa phương có thể không tồn tại. Khi quay lại giờ chuẩn, một khoảng giờ có thể xuất hiện hai lần. Ví dụ, lịch “02:30 mỗi ngày” có thể không có thời điểm tương ứng trong ngày chuyển sang DST hoặc có hai thời điểm tương ứng khi đồng hồ lùi.

Chính sách scheduler cần xác định rõ:

- Khi giờ được chỉ định không tồn tại: bỏ lần chạy, chạy ngay sau khoảng trống hay chuyển sang thời điểm hợp lệ kế tiếp?
- Khi giờ được chỉ định xuất hiện hai lần: chạy một lần hay hai lần, và chọn offset nào?
- Khi múi giờ hoặc quy tắc pháp luật thay đổi: cập nhật timezone database ra sao và ai phê duyệt?
- Khi job bị bỏ lỡ do downtime: chạy bù (catch-up), bỏ qua hay yêu cầu phê duyệt?

Không giả định mọi thư viện scheduler xử lý DST giống nhau. Kiểm tra tài liệu và thử nghiệm đúng timezone của lịch nghiệp vụ. Việt Nam hiện không áp dụng DST trong lịch dân sự hiện hành, nhưng hệ thống đa vùng hoặc lịch chuyển dữ liệu quốc tế vẫn có thể chịu ảnh hưởng từ DST của vùng khác.

### Job chạy lặp, chạy bù và idempotency

Scheduler có thể phát lại một lần chạy khi leader thay đổi, worker restart, retry hoặc job kéo dài qua cửa sổ tiếp theo. Một lịch chạy “mỗi ngày lúc 01:00” không tự bảo đảm chỉ có đúng một lần thực thi trong toàn hệ thống.

Thiết kế job với:

- **Idempotency:** chạy lại cùng một kỳ không tạo tác dụng phụ trùng lặp.
- **Execution key:** định danh lần chạy theo job và kỳ lịch, chẳng hạn `daily-report:2026-12-01`.
- **Concurrency policy:** xác định cho phép chạy song song, bỏ lần mới, xếp hàng hay thay thế lần cũ.
- **Misfire policy:** xác định hành vi khi scheduler bỏ lỡ thời điểm chạy.
- **Timeout và retry:** giới hạn thời gian, backoff và số lần thử.
- **Checkpoint:** lưu tiến độ cho job dài để có thể tiếp tục sau restart.
- **Audit:** ghi scheduled time, actual start, finish, result và retry count.

Timestamp nên được dùng để xác định kỳ nghiệp vụ, còn khóa idempotency hoặc trạng thái lưu bền vững kiểm soát việc thực thi trùng. Không dùng mỗi `now()` để tạo khóa nếu retry sẽ tạo khóa mới cho cùng một kỳ.

### Scheduler phân tán và leader election

Trong cụm nhiều replica, nếu mỗi replica đều đăng ký cùng một cron job, có thể xảy ra chạy trùng. Dùng scheduler tập trung, leader election, distributed lock hoặc cơ chế claim job có tính nguyên tử. Tuy nhiên, distributed lock dựa trên thời gian hết hạn cần được thiết kế cẩn thận: clock skew, pause dài hoặc network partition có thể khiến một tiến trình nghĩ lease còn hiệu lực trong khi tiến trình khác đã tiếp quản.

Khi dùng lease, nên có fencing token hoặc số phiên tăng đơn điệu để tài nguyên đích từ chối thao tác của holder cũ. Không chỉ dựa vào đồng hồ tường của hai máy để quyết định ai là chủ sở hữu duy nhất. Lease duration cần tính đến sai lệch thời gian, độ trễ mạng, thời gian pause và cơ chế gia hạn.

## Giám sát độ lệch và cảnh báo

Đồng bộ thời gian phải được giám sát liên tục. Chỉ kiểm tra một lần trong quá trình dựng máy không phát hiện được việc upstream mất kết nối, daemon dừng hoặc đồng hồ phần cứng bắt đầu drift.

Các tín hiệu cần theo dõi gồm:

| Tín hiệu | Ý nghĩa vận hành |
|---|---|
| Clock offset | Mức lệch so với nguồn tham chiếu, dùng để đánh giá có vượt ngưỡng không |
| Root dispersion / uncertainty | Độ bất định tích lũy của thời gian ước lượng, tùy giao thức và công cụ |
| Source reachability | Node có liên lạc được với nguồn đã cấu hình không |
| Selected source / stratum | Nguồn nào đang được chọn và khoảng cách logic tới nguồn tham chiếu |
| Synchronization state | Đồng hồ đang đồng bộ, holdover hay mất nguồn |
| Frequency / drift estimate | Đồng hồ nội bộ có xu hướng chạy nhanh/chậm bao nhiêu |
| Offset giữa các node | Mức chênh lệch trong cùng cluster, vùng hoặc domain xác thực |
| Time jump event | Có bước chỉnh giờ lớn hoặc thay đổi bất thường không |
| Job lateness | Tác vụ bắt đầu muộn so với scheduled time bao nhiêu |

Ngưỡng cảnh báo phải dựa trên yêu cầu ứng dụng và sai số nguồn đo. Một hệ thống có token sống vài phút, giao thức Kerberos hoặc timestamp audit nghiêm ngặt có thể cần ngưỡng chặt hơn một batch job chạy mỗi đêm. Đặt cảnh báo trước khi vượt giới hạn mà ứng dụng không thể chịu được, đồng thời tránh cảnh báo liên tục với offset rất nhỏ không có tác động.

Có thể định nghĩa các mức xử lý:

- **Thông tin:** offset tăng so với baseline nhưng vẫn trong giới hạn; theo dõi xu hướng và upstream.
- **Cảnh báo:** offset, dispersion hoặc trạng thái holdover gần ngưỡng; kiểm tra nguồn, network và daemon.
- **Nghiêm trọng:** mất đồng bộ kéo dài, offset vượt ngưỡng bảo mật/ứng dụng hoặc có time step bất thường; đánh giá tác động, giới hạn rollout hoặc chuyển workload theo runbook.

Dashboard nên hiển thị theo node và nhóm node, không chỉ một giá trị trung bình của cluster. Một node lệch mạnh có thể gây lỗi ngẫu nhiên khi load balancer gửi request đến đúng node đó. Với Kubernetes, liên kết offset với node name, zone, node pool và Pod đang chạy trên node để khoanh vùng ảnh hưởng.

## Runbook khi mất đồng bộ thời gian

Khi có cảnh báo, người trực cần xác định phạm vi trước khi điều chỉnh. Một quy trình xử lý tham khảo:

1. **Xác định triệu chứng:** log sai thứ tự, token bị từ chối, lỗi TLS, job chạy sai giờ hay cảnh báo offset.
2. **Xác định phạm vi:** node, cluster, zone, domain hoặc dịch vụ nào bị ảnh hưởng; kiểm tra nhiều máy độc lập.
3. **Kiểm tra nguồn và trạng thái:** daemon có chạy không, nguồn nào được chọn, peer có reachable không, offset và dispersion ra sao.
4. **Kiểm tra đường mạng:** DNS, route, firewall, UDP 123, packet loss, latency và thay đổi mạng gần đây.
5. **Kiểm tra host và nền tảng:** VM vừa resume/migrate không, node vừa restore snapshot không, có nhiều daemon đồng bộ cùng chạy không.
6. **Đánh giá tác động ứng dụng:** xác thực, chứng thư, log, scheduler, lease, replication và SLO có bị ảnh hưởng không.
7. **Khôi phục nguồn tin cậy:** sửa cấu hình upstream hoặc network, khởi động lại đúng dịch vụ đồng bộ theo quy trình, rồi xác minh trạng thái và offset.
8. **Xử lý sai lệch lớn:** đánh giá việc step hay slew, có cần drain workload hoặc bảo trì không; tránh chỉnh thủ công khi chưa biết nguyên nhân.
9. **Xác minh sau khôi phục:** kiểm tra nhiều node, token/TLS, log ordering, job schedule và cảnh báo.
10. **Ghi nhận và phòng ngừa:** lưu timeline, node ảnh hưởng, offset lớn nhất, thời gian mất đồng bộ, nguyên nhân và hành động khắc phục.

Không tắt xác minh thời hạn token hoặc kiểm tra chứng thư để né lỗi do đồng hồ sai. Cách đó làm suy yếu kiểm soát bảo mật và có thể che khuất nguyên nhân. Nếu dịch vụ cần tiếp tục hoạt động, người có thẩm quyền phải quyết định biện pháp tạm thời có giới hạn, ghi rõ phạm vi và thời hạn.

## Kiểm thử đồng bộ thời gian trước khi phát hành

Kiểm thử nên xác minh cả hạ tầng và hành vi ứng dụng. Các tình huống sau có thể thực hiện trên môi trường kiểm thử hoặc theo kế hoạch được phê duyệt:

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Node mới khởi động | Kiểm tra đồng bộ trước khi đưa node vào workload quan trọng | Node đạt ngưỡng offset và có nguồn tham chiếu hợp lệ trước khi nhận workload |
| Mất upstream NTP | Chặn kết nối tới một nguồn trong môi trường thử | Node chuyển sang holdover hoặc nguồn dự phòng; trạng thái được giám sát và cảnh báo |
| Một nguồn trả thời gian sai | Dùng nguồn giả lập được cô lập | Cơ chế chọn nguồn phát hiện bất đồng và không tin mù quáng một peer |
| Offset tăng dần | Mô phỏng drift hoặc dùng công cụ test có kiểm soát | Cảnh báo kích hoạt trước khi ứng dụng vượt giới hạn chấp nhận |
| Time step | Thực hiện trong VM thử nghiệm, không có workload quan trọng | Ứng dụng không tạo hỏng dữ liệu; log và scheduler thể hiện hành vi đã định nghĩa |
| JWT gần hết hạn | Kiểm thử issuer và resource server với offset mô phỏng | Token được chấp nhận/từ chối đúng theo clock skew đã cấu hình |
| Chứng thư vừa có hiệu lực/hết hạn | Kiểm thử `notBefore` và `notAfter` với clock được kiểm soát | Kết quả xác thực nhất quán, có log chẩn đoán rõ |
| Job qua mốc DST | Chạy test với timezone có DST và lịch vào giờ bị lặp/không tồn tại | Misfire/duplicate policy thực hiện đúng hợp đồng |
| Job chạy trùng | Restart scheduler hoặc thay leader khi job đang chạy | Idempotency và concurrency policy ngăn tác dụng phụ trùng |
| Node lệch trong cluster | Mô phỏng offset ở một node thử | Dashboard định danh đúng node; alert và quy trình cô lập hoạt động |

Thử nghiệm chỉnh đồng hồ có thể ảnh hưởng TLS, token, database và các tiến trình khác. Chỉ thực hiện trong môi trường cô lập, dùng công cụ giả lập thời gian ở cấp ứng dụng khi phù hợp hoặc theo change plan có điều kiện dừng. Không thay đổi clock của node production tùy tiện để kiểm tra.

## Ví dụ: kiểm tra thời gian trong cụm Kubernetes

Một dịch vụ API chạy trên nhiều node ở hai vùng. JWT do identity service phát hành có thời hạn ngắn, log được tập trung vào hệ thống phân tích và một CronJob chạy tổng hợp dữ liệu lúc 02:00 theo giờ nghiệp vụ.

Nhóm readiness thực hiện các bước:

1. Lập danh sách node pool, vùng và image hệ điều hành; xác nhận mỗi node dùng cùng chính sách đồng bộ thời gian do nền tảng quản lý.
2. Thu thập offset, nguồn đang chọn và trạng thái đồng bộ từ từng node. Xác định ngưỡng cảnh báo dựa trên giới hạn của token, yêu cầu audit và độ chính xác của scheduler.
3. Xác nhận Pod dùng clock của node, image có timezone database cần thiết và ứng dụng lưu timestamp sự kiện ở UTC.
4. Kiểm thử JWT ở issuer và API khi token mới phát hành, gần `nbf` và gần `exp`; xác nhận clock skew trong thư viện được giới hạn.
5. Kiểm tra chứng thư TLS ở ingress, service mesh và API; xác minh cảnh báo trước hạn hết chứng thư.
6. Kiểm tra CronJob dùng timezone được khai báo rõ ràng theo phiên bản Kubernetes đang triển khai. Nếu lịch gắn với giờ địa phương, xác định hành vi khi DST áp dụng ở vùng liên quan.
7. Restart một scheduler/worker trong môi trường thử để xác nhận job có execution key, idempotency và concurrency policy phù hợp.
8. Đưa kết quả, giới hạn và owner vào ORR; chỉ kết luận đạt khi mọi node thuộc phạm vi có bằng chứng đồng bộ và các luồng ứng dụng quan trọng đã được kiểm tra.

Nếu một node không đồng bộ nhưng vẫn nhận Pod, lỗi có thể xuất hiện ngẫu nhiên theo node. Nhóm cần xác định cách ngăn node không đạt ngưỡng nhận workload quan trọng, chẳng hạn node health check, automation hoặc quy trình cordon/drain có kiểm soát. Cách thực hiện phụ thuộc nền tảng; điều quan trọng là có owner và hành động tự động hoặc runbook rõ ràng.

## Mẫu chính sách đồng bộ thời gian

YAML sau minh họa các thông tin nên có trong hồ sơ vận hành. Đây không phải schema chuẩn bắt buộc.

```yaml
service: example-api
time_policy:
  system_timezone: UTC
  storage_format: RFC3339_UTC
  sync_mechanism: chrony
  approved_sources:
    - ntp-a.internal.example
    - ntp-b.internal.example
  max_offset_ms: 100
  max_holdover_minutes: 30
  leap_policy: "provider-documented-policy"
  owner: "platform-operations"
application_requirements:
  token_clock_skew_seconds: 30
  scheduled_jobs:
    - name: daily-report
      timezone: Asia/Ho_Chi_Minh
      schedule: "08:00 daily"
      misfire_policy: catch_up_once
      concurrency_policy: forbid
      idempotency_key: "job-name:business-date"
monitoring:
  offset_warning_ms: 50
  offset_critical_ms: 100
  alert_owner: "on-call-platform"
```

Các ngưỡng trong ví dụ chỉ để minh họa và không phải khuyến nghị chung. Nhóm cần xác định giới hạn theo ứng dụng, giao thức, nguồn thời gian, sai số đo và chính sách của tổ chức. Đặc biệt, `max_holdover_minutes` phải dựa trên độ ổn định đồng hồ và rủi ro khi mất upstream, không chọn tùy ý.

## Checklist cho Operational Readiness Review

- [ ] Nguồn thời gian được tổ chức phê duyệt, có owner và có dự phòng phù hợp.
- [ ] Mọi máy chủ/node trong phạm vi được đồng bộ theo cơ chế được quản lý; không có nhiều daemon xung đột.
- [ ] Offset, dispersion/uncertainty, reachability và trạng thái nguồn được giám sát.
- [ ] Ngưỡng cảnh báo được xác định từ yêu cầu xác thực, audit, scheduler và độ chính xác ứng dụng.
- [ ] Chính sách timezone rõ ràng; timestamp lưu trữ và trao đổi dùng UTC hoặc định dạng có offset.
- [ ] Ứng dụng dùng monotonic clock để đo duration, timeout và latency.
- [ ] Log có event time, ingest time khi cần, trace/request ID và định danh instance.
- [ ] JWT, TLS certificate và cơ chế xác thực dùng thời gian đã được kiểm thử với clock skew phù hợp.
- [ ] Tác vụ theo lịch khai báo rõ UTC hoặc timezone IANA; có chính sách DST và misfire.
- [ ] Job có idempotency, execution key và concurrency policy để xử lý retry hoặc chạy trùng.
- [ ] Distributed lock/lease có biện pháp chống holder cũ, chẳng hạn fencing token khi cần.
- [ ] Có runbook khi mất upstream, offset vượt ngưỡng hoặc time step bất thường.
- [ ] Có bằng chứng kiểm thử trên các node, vùng và loại workload đại diện.
- [ ] Các sai lệch và ngoại lệ còn mở có owner, thời hạn, biện pháp giảm thiểu và điều kiện đánh giá lại.

Mục không áp dụng cần ghi lý do; mục được đánh dấu đạt cần liên kết với kết quả đo hoặc thử nghiệm. Không kết luận đồng bộ đạt chỉ vì dịch vụ NTP đang chạy hoặc một node hiển thị trạng thái synchronized.

## Những sai lầm thường gặp

- **Chỉ cấu hình NTP mà không giám sát offset:** daemon có thể chạy nhưng không liên lạc được nguồn hoặc chọn nguồn sai. Theo dõi trạng thái và độ lệch thực tế.
- **Dùng một nguồn thời gian duy nhất:** mất nguồn hoặc nguồn sai ảnh hưởng toàn hệ thống. Thiết kế nhiều nguồn phù hợp và giám sát nguồn được chọn.
- **Chỉ đồng bộ một số node:** Pod có thể được schedule sang node chưa đồng bộ. Xác minh toàn bộ node pool và vùng trong phạm vi.
- **Chạy NTP daemon trong mọi container:** container thường dùng clock của host và cách này có thể xung đột hoặc tăng độ phức tạp. Quản lý thời gian ở node theo nền tảng.
- **Dùng wall clock đo timeout:** time step có thể làm duration âm hoặc dài bất thường. Dùng monotonic clock cho khoảng thời gian.
- **Lưu giờ địa phương không kèm timezone:** khi quy tắc múi giờ thay đổi, dữ liệu khó diễn giải. Lưu UTC hoặc timestamp có offset và tên timezone khi cần.
- **Tăng clock skew allowance để che lỗi:** token hoặc giao thức có thể được chấp nhận ngoài thời gian dự kiến. Sửa đồng bộ và giữ leeway trong giới hạn có lý do.
- **Coi timestamp là thứ tự nhân quả tuyệt đối:** đồng hồ các máy luôn có sai số. Dùng trace, sequence, offset hoặc metadata nhân quả cùng timestamp.
- **Bỏ qua DST và misfire:** job có thể bị bỏ lỡ hoặc chạy hai lần. Định nghĩa rõ timezone và chính sách xử lý giờ bị lặp/không tồn tại.
- **Cho rằng cron bảo đảm chạy đúng một lần:** scheduler restart hoặc leader change có thể tạo lần chạy trùng. Thiết kế idempotency và concurrency control.
- **Chỉnh giờ bằng tay trên production:** step có thể làm gián đoạn token, TLS, log, lease và scheduler. Xác định nguyên nhân, đánh giá tác động và theo quy trình thay đổi.
- **Không kiểm thử sau khi mất nguồn thời gian:** hệ thống có thể hoạt động trong điều kiện bình thường nhưng lỗi khi holdover kéo dài. Diễn tập mất upstream và xác minh cảnh báo, hành vi ứng dụng.

Đồng bộ thời gian đáng tin cậy cần nguồn được quản lý, độ lệch được đo, chính sách UTC/múi giờ nhất quán và ứng dụng sử dụng đúng loại đồng hồ cho từng mục đích. Khi những điều kiện này được kiểm chứng trên toàn bộ node và gắn với log, xác thực, lịch chạy cùng runbook, nhóm có thể tin cậy hơn vào bằng chứng ORR và khả năng điều tra sự cố sau bàn giao.
