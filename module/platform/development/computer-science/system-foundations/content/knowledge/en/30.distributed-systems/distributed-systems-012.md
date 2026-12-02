# Giới hạn phạm vi: khi nào một máy hoặc một cơ sở dữ liệu là đủ

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối cách máy tính thực thi chương trình, quản lý bộ nhớ, lưu trữ và truyền thông tin để giải thích hiệu năng, đồng bộ và độ tin cậy. Chương **Nền tảng phân tán** giúp người học hiểu cách nhiều máy phối hợp, nhưng trước khi chọn kiến trúc đó cần trả lời một câu hỏi cơ bản: hệ thống có thật sự cần phân tán hay một máy và một cơ sở dữ liệu đã đáp ứng yêu cầu?

Một hệ thống đơn giản có thể dễ phát triển, dễ kiểm thử, dễ triển khai và dễ vận hành hơn một hệ thống gồm nhiều dịch vụ, hàng đợi, bản sao dữ liệu và cơ chế đồng bộ. Phân tán có thể tăng khả năng mở rộng hoặc chịu lỗi, nhưng cũng tạo thêm giao tiếp qua mạng, độ trễ, lỗi từng phần, dữ liệu trùng lặp và công việc vận hành. Quyết định đúng phụ thuộc vào tải, giới hạn tài nguyên, yêu cầu sẵn sàng, vị trí người dùng, tốc độ tăng trưởng và năng lực của đội ngũ.

## 1. Xác định “một máy” và “một cơ sở dữ liệu” nghĩa là gì

Trong bài này, **một máy** là một nút tính toán chính đang chạy ứng dụng hoặc một nhóm chức năng chính của hệ thống. Máy đó có thể chạy nhiều tiến trình, container hoặc dịch vụ nội bộ. Việc một máy chạy nhiều tiến trình không tự biến hệ thống thành hệ phân tán.

**Một cơ sở dữ liệu** là một hệ quản trị dữ liệu có một điểm ghi chính và một miền giao dịch nhất quán cho ứng dụng. Cơ sở dữ liệu đó có thể chứa nhiều schema, bảng hoặc tenant. Một cụm cơ sở dữ liệu có nhiều node, bản sao hoặc phân vùng vật lý vẫn là một cơ sở dữ liệu logic đối với ứng dụng, nhưng đã có các vấn đề phân tán ở tầng triển khai.

Các cách triển khai thường gặp:

| Cách triển khai | Đặc điểm | Độ phức tạp chính |
|---|---|---|
| Một máy chạy ứng dụng và DB | Ít thành phần, giao tiếp nội bộ hoặc loopback | Cạnh tranh CPU, RAM, I/O giữa ứng dụng và DB; cùng miền lỗi phần cứng |
| Một máy ứng dụng, một máy DB | Tách tài nguyên ứng dụng và dữ liệu | Cần mạng và quản lý hai máy; DB vẫn là một điểm ghi chính |
| Nhiều máy ứng dụng, một DB chính | Có thể tăng năng lực xử lý request ở tầng ứng dụng | Tổng kết nối và tải truy vấn dồn về DB |
| Một DB chính và một bản sao dự phòng | Có thể cải thiện khả năng phục hồi hoặc đọc tùy cấu hình | Cần replication, giám sát độ trễ bản sao và quy trình failover |
| Nhiều DB phân vùng hoặc nhiều dịch vụ dữ liệu | Tách tải hoặc quyền sở hữu dữ liệu | Cần định tuyến, đồng bộ, xử lý giao dịch liên dịch vụ và vận hành phức tạp hơn |

Một máy chủ vật lý có thể chạy nhiều VM hoặc container, nhưng các workload đó vẫn có thể cùng chia sẻ một miền lỗi phần cứng. Ngược lại, hai máy có thể tạo thành hệ thống phân tán dù chỉ chạy một ứng dụng và một cơ sở dữ liệu. Hãy phân biệt số tiến trình, số máy, số điểm ghi và số miền lỗi khi mô tả kiến trúc.

## 2. “Đủ” nghĩa là đáp ứng yêu cầu trong giới hạn đã đặt

Một máy hoặc một DB là đủ khi nó đáp ứng các yêu cầu đã thống nhất trong điều kiện tải dự kiến và có thể dự đoán được. Không cần tối đa hóa số request mỗi giây hay loại bỏ mọi độ trễ; cần đạt mức dịch vụ mà sản phẩm thực sự cần.

Trước khi chọn kiến trúc, hãy xác định:

- **Chức năng:** hệ thống cần thực hiện những luồng nghiệp vụ nào, dữ liệu nào phải được đọc hoặc ghi.
- **Tải:** số người dùng, request mỗi giây, số tác vụ nền, kích thước dữ liệu và mức tăng theo thời gian.
- **Độ trễ:** thời gian phản hồi mục tiêu, thường theo percentile như p95 hoặc p99 thay vì chỉ dùng trung bình. p95 là mốc mà 95% request hoàn tất trong khoảng thời gian đó hoặc nhanh hơn; p99 dùng mốc 99%.
- **Thông lượng:** lượng công việc hệ thống phải hoàn thành trong một đơn vị thời gian.
- **Độ sẵn sàng:** thời gian gián đoạn có thể chấp nhận, thời gian phục hồi và mức mất dữ liệu cho phép; các mục tiêu này thường được mô tả bằng SLO (Service Level Objective, mục tiêu mức dịch vụ), RTO (thời gian phục hồi) và RPO (mức mất dữ liệu tối đa có thể chấp nhận).
- **Tính nhất quán:** dữ liệu nào phải được đọc ngay sau khi ghi, giao dịch nào cần nguyên tử.
- **Phạm vi địa lý:** người dùng và nguồn dữ liệu tập trung ở một khu vực hay phân bố trên nhiều vùng.
- **Ràng buộc vận hành:** ngân sách, nhân lực trực, khả năng quan sát, sao lưu, cập nhật và khôi phục.

Một hệ thống nội bộ chỉ hoạt động trong giờ hành chính có thể chấp nhận khởi động lại trong thời gian bảo trì. Một dịch vụ thanh toán công khai có thể cần thời gian gián đoạn rất thấp và quy trình khôi phục đã được diễn tập. Hai hệ thống có tải tương tự vẫn có thể cần kiến trúc khác nhau vì yêu cầu sẵn sàng khác nhau.

## 3. Dấu hiệu một máy có thể đáp ứng tốt

Một máy thường phù hợp khi tải có quy mô vừa phải, phần lớn công việc có thể xử lý trên cùng nút và tài nguyên có thể tăng thêm bằng cách nâng cấp máy. Các dấu hiệu thuận lợi gồm:

1. **Tải nằm trong năng lực đo được:** CPU, RAM, lưu trữ và mạng vẫn còn khoảng dự phòng ở giờ cao điểm.
2. **Độ trễ đáp ứng mục tiêu:** p95/p99 ổn định, hàng đợi không tăng liên tục và các tác vụ hoàn thành đúng hạn.
3. **Dữ liệu vừa với một nút lưu trữ:** dung lượng, tốc độ I/O, bộ nhớ cache và tốc độ sao lưu phù hợp với tốc độ tăng dữ liệu.
4. **Không cần mở rộng độc lập nhiều phần:** ứng dụng, worker và DB chưa có nhu cầu tăng quy mô rất khác nhau.
5. **Người dùng tập trung về địa lý:** một vùng triển khai đáp ứng được độ trễ và yêu cầu truy cập.
6. **Thời gian gián đoạn có thể chấp nhận:** một sự cố máy có thể được xử lý bằng khôi phục từ backup hoặc thay thế máy trong thời gian mục tiêu.
7. **Giao dịch cần tính nguyên tử ở một DB:** phần lớn nghiệp vụ có thể thực hiện trong một transaction mà không cần phối hợp nhiều kho dữ liệu.

Ví dụ, một ứng dụng quản lý tài sản cho một văn phòng có vài trăm người dùng, lượng giao dịch vừa phải và yêu cầu khôi phục trong vài giờ có thể chạy tốt trên một máy ứng dụng cùng một DB server. Tách thành nhiều dịch vụ và phân mảnh dữ liệu ngay từ đầu có thể tạo thêm công việc triển khai, giám sát và xử lý lỗi mà chưa đem lại lợi ích tương xứng.

## 4. Một cơ sở dữ liệu có thể là lựa chọn tốt khi nào?

Một DB chính thường phù hợp khi dữ liệu có quan hệ chặt chẽ, giao dịch cần cập nhật nhiều bảng nguyên tử và tải đọc/ghi vẫn nằm trong khả năng của một máy DB.

Một cơ sở dữ liệu tập trung đem lại một số lợi thế:

- **Giao dịch đơn giản:** có thể dùng transaction ACID (tính nguyên tử, nhất quán, cô lập và bền vững) để cập nhật nhiều bảng và bảo đảm các ràng buộc trong cùng một hệ quản trị.
- **Truy vấn linh hoạt:** join và tổng hợp dữ liệu có thể thực hiện trực tiếp, không cần gọi nhiều dịch vụ để ghép kết quả.
- **Một nguồn dữ liệu có thẩm quyền:** giảm số bản sao nghiệp vụ mà ứng dụng phải đối chiếu.
- **Sao lưu và phục hồi tập trung:** một quy trình backup/restore có thể bao phủ phần lớn dữ liệu nghiệp vụ.
- **Vận hành dễ theo dõi:** ít điểm ghi, ít đường truyền dữ liệu và ít cơ chế đồng bộ hơn.

Điều này không có nghĩa một DB duy nhất không có giới hạn. CPU, bộ nhớ, dung lượng lưu trữ, IOPS, băng thông, số kết nối, khóa và tốc độ ghi đều hữu hạn. Một bảng hoặc chỉ mục lớn có thể trở thành điểm nóng dù toàn DB chưa sử dụng hết tài nguyên. Cần đo đúng điểm nghẽn trước khi quyết định tách dữ liệu.

## 5. Đo tải trước khi thêm máy

Không nên quyết định phân tán chỉ từ số lượng người dùng đăng ký hoặc một con số request tổng. Hãy đo tải thực tế trong các giai đoạn bình thường, cao điểm, batch và sau khi triển khai phiên bản mới.

### Ở tầng ứng dụng

- Request mỗi giây và số request đồng thời.
- p50, p95, p99 của thời gian phản hồi theo endpoint.
- CPU, bộ nhớ, garbage collection hoặc page fault tùy runtime.
- Số worker đang bận, độ dài hàng đợi và số tác vụ chờ.
- Tỷ lệ lỗi, timeout, retry và request bị từ chối.
- Thời gian xử lý theo từng bước, ví dụ xác thực, gọi DB, gọi API ngoài và serialize response.

### Ở tầng cơ sở dữ liệu

- CPU, RAM khả dụng, cache hit, I/O latency, IOPS và dung lượng.
- Số kết nối active/idle, thời gian chờ lấy connection và thời gian giữ connection.
- Query chậm, lock wait, deadlock, transaction dài và số lần rollback.
- Tốc độ đọc/ghi, WAL (write-ahead log, nhật ký ghi trước) hoặc log phát sinh, checkpoint và thời gian backup.
- Kích thước dữ liệu, index, tốc độ tăng và thời gian phục hồi dự kiến.

### Ở tầng máy và mạng

- CPU utilization theo thời gian và mức bão hòa ở giờ cao điểm.
- Bộ nhớ khả dụng, swap, áp lực bộ nhớ và nguy cơ OOM.
- Dung lượng đĩa còn lại, độ trễ đọc/ghi và hàng đợi I/O.
- Lưu lượng mạng, lỗi truyền, độ trễ giữa các thành phần và giới hạn băng thông.
- Mức sử dụng file descriptor, socket và các giới hạn hệ điều hành liên quan.

Một ảnh chụp tại thời điểm duy nhất có thể bỏ lỡ sự cố ngắn hoặc tải theo chu kỳ. Nên lưu chuỗi thời gian, gắn nhãn theo phiên bản ứng dụng và đối chiếu metric với log, trace để tìm thành phần làm request chậm.

## 6. Ước lượng nhu cầu đồng thời

Định luật Little giúp liên hệ thông lượng, thời gian xử lý và số công việc đang nằm trong hệ thống:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\) là số công việc trung bình đang được xử lý hoặc chờ trong phạm vi đo.
- \(\lambda\) là tốc độ công việc hoàn tất trong trạng thái ổn định, ví dụ request mỗi giây.
- \(W\) là thời gian trung bình một công việc ở trong phạm vi đo, tính bằng giây.

Ví dụ, một dịch vụ xử lý 80 request mỗi giây và mỗi request mất trung bình 0,15 giây trong hệ thống. Số request trung bình đang xử lý hoặc chờ là:

\[
L = 80 \times 0.15 = 12
\]

Con số này không trực tiếp cho biết cần 12 worker hay 12 máy. Nó cho biết quy mô công việc đồng thời trong phạm vi đã đo. Nếu thời gian chờ DB tăng từ 20 ms lên 200 ms, tổng thời gian request tăng và số request đang tồn tại trong hệ thống cũng tăng dù tốc độ đến không đổi.

Để lập kế hoạch, cần kiểm thử tải ở mức dự kiến và mức đột biến, quan sát độ trễ cùng tài nguyên. Đừng giả định CPU 100% là mục tiêu tốt: ở gần bão hòa, một lượng tải tăng nhỏ có thể làm hàng đợi và độ trễ tăng mạnh. Cũng không nên chọn máy chỉ dựa vào CPU; ứng dụng có thể bị giới hạn bởi RAM, I/O, khóa DB hoặc mạng trước khi CPU đạt mức cao.

## 7. Tăng quy mô một máy trước khi phân tán

**Mở rộng theo chiều dọc (vertical scaling)** là tăng tài nguyên của một máy: CPU mạnh hơn, thêm RAM, lưu trữ nhanh hơn hoặc tăng băng thông. Đây thường là bước hợp lý khi một nút còn có thể nâng cấp và kiến trúc hiện tại vẫn đáp ứng yêu cầu.

Trước hoặc cùng lúc nâng cấp phần cứng, có thể cải thiện hiệu quả bằng cách:

- Tối ưu thuật toán và cấu trúc dữ liệu để giảm công việc CPU và cấp phát bộ nhớ.
- Dùng index phù hợp, xem execution plan và tránh truy vấn đọc nhiều dữ liệu không cần thiết.
- Phân trang kết quả, xử lý batch có giới hạn và tránh tải toàn bộ tập dữ liệu vào RAM.
- Cache kết quả đọc phù hợp với chính sách nhất quán và thời hạn dữ liệu.
- Dùng connection pool, giới hạn đồng thời và rút ngắn transaction.
- Chuyển tác vụ không cần hoàn thành trong request sang hàng đợi hoặc worker nền có giới hạn.
- Nén dữ liệu truyền, giảm payload và tránh gọi dịch vụ ngoài dư thừa.

Vertical scaling có giới hạn: phần cứng lớn nhất vẫn có trần, nâng cấp có thể cần downtime và một máy vẫn là một miền lỗi chính. Nhưng nếu một máy đã đáp ứng được tải và yêu cầu sẵn sàng, việc tăng thêm node có thể tạo ra nhiều vấn đề hơn lợi ích.

## 8. Khi nào nên tách ứng dụng khỏi DB?

Nếu ứng dụng và DB cùng chạy trên một máy, chúng tranh chấp CPU, RAM, đĩa và băng thông I/O. Khi một workload tăng đột biến, nó có thể làm phần còn lại chậm theo. Tách ứng dụng và DB thành hai máy là một bước mở rộng ngang theo thành phần, dù DB vẫn có một điểm ghi chính.

Việc tách thường có ích khi:

- DB cần RAM hoặc I/O ổn định và không muốn worker ứng dụng cạnh tranh cùng tài nguyên.
- Ứng dụng cần tăng CPU hoặc số replica độc lập với DB.
- Cần áp dụng chính sách bảo mật, backup hoặc vận hành riêng cho tầng dữ liệu.
- Tải ứng dụng thay đổi mạnh nhưng tải DB ít thay đổi, hoặc ngược lại.

Đổi lại, ứng dụng phải giao tiếp với DB qua mạng. Cần cấu hình timeout, TLS hoặc mạng riêng phù hợp, giới hạn kết nối, xử lý lỗi kết nối và theo dõi độ trễ. Tách hai máy không tự động làm DB chịu tải tốt hơn; nó chỉ cô lập tài nguyên và cho phép quản lý từng tầng độc lập.

## 9. Dấu hiệu một nút đã gần giới hạn

Một nút có thể chưa hỏng nhưng đã gần giới hạn vận hành. Các dấu hiệu đáng chú ý:

- Độ trễ p95/p99 tăng theo tải dù phiên bản ứng dụng và dữ liệu không đổi.
- Hàng đợi tăng liên tục và không trở về mức bình thường sau giờ cao điểm.
- CPU, RAM, I/O hoặc network duy trì gần bão hòa trong thời gian dài.
- DB có nhiều lock wait, transaction dài hoặc connection chờ.
- Sao lưu, restore, migration hoặc vacuum không hoàn tất trong cửa sổ thời gian cho phép.
- Mỗi lần tăng tải nhỏ đều cần tăng tài nguyên lớn hoặc làm SLO bị vi phạm.
- Không còn đủ dung lượng cho tăng trưởng dữ liệu, chỉ mục, log và bản sao lưu.

Một metric cao riêng lẻ chưa đủ kết luận phải phân tán. Ví dụ, CPU cao nhưng độ trễ và hàng đợi vẫn trong mục tiêu có thể là sử dụng tài nguyên hiệu quả. Ngược lại, CPU thấp nhưng DB lock wait cao vẫn có thể làm hệ thống chậm. Hãy liên kết metric với SLO và loại công việc thực tế.

## 10. Khi nào cần nhiều máy hoặc nhiều cơ sở dữ liệu?

Phân tán trở nên đáng cân nhắc khi có một yêu cầu cụ thể mà một nút không thể đáp ứng hợp lý bằng tối ưu hoặc nâng cấp. Một số trường hợp điển hình:

### Nhu cầu thông lượng vượt khả năng một nút

Nếu tải đã tối ưu vẫn vượt năng lực CPU, bộ nhớ, I/O hoặc kết nối của một máy, có thể thêm nhiều instance ứng dụng để xử lý song song. Nếu DB trở thành nút thắt, có thể xem xét read replica, partitioning hoặc sharding tùy kiểu truy cập và yêu cầu dữ liệu.

### Cần khả năng chịu lỗi cao hơn

Nếu một máy hỏng làm toàn dịch vụ ngừng hoạt động lâu hơn mức cho phép, cần có dự phòng ở miền lỗi khác. Có thể dùng standby, replication, failover tự động hoặc triển khai nhiều instance qua các vùng độc lập. Tuy nhiên, dự phòng phải có quy trình phát hiện lỗi, chuyển vai trò, kiểm tra tính nhất quán và diễn tập phục hồi.

### Người dùng phân bố trên nhiều vùng địa lý

Nếu người dùng ở nhiều khu vực và độ trễ tới một vùng trung tâm không đạt yêu cầu, có thể cần edge, regional deployment hoặc bản sao dữ liệu gần người dùng. Cách này phát sinh bài toán định tuyến, đồng bộ và xử lý xung đột khi nhiều vùng cùng ghi.

### Các thành phần cần mở rộng độc lập

Nếu API, xử lý ảnh, tìm kiếm và tác vụ nền có mức tải hoặc yêu cầu tài nguyên khác nhau, có thể tách chúng thành dịch vụ hoặc worker riêng. Mỗi thành phần được cấp tài nguyên theo nhu cầu. Đổi lại, hệ thống cần giao tiếp mạng, hợp đồng API, retry, timeout, giám sát và xử lý lỗi từng phần.

### Dữ liệu hoặc tốc độ ghi vượt giới hạn một DB

Khi một DB đã được tối ưu và nâng cấp nhưng vẫn không đáp ứng dung lượng, tốc độ ghi hoặc yêu cầu phân vùng địa lý, có thể cân nhắc partitioning hoặc sharding. Đây là bước có chi phí cao vì ứng dụng phải biết dữ liệu nằm ở đâu, truy vấn liên phân vùng phức tạp hơn và giao dịch nhiều phân vùng khó quản lý hơn.

## 11. Những lựa chọn trung gian trước khi sharding

Không phải mọi vấn đề của DB đều cần nhiều DB độc lập. Có một số bước trung gian:

| Lựa chọn | Giải quyết vấn đề | Chi phí hoặc giới hạn |
|---|---|---|
| Tối ưu truy vấn và index | Giảm CPU, I/O và thời gian giữ khóa | Cần hiểu workload và duy trì index |
| Tăng tài nguyên DB | Tăng khả năng xử lý trên một nút | Có trần phần cứng và có thể cần downtime |
| Cache | Giảm số lần đọc DB cho dữ liệu phù hợp | Cần xử lý hết hạn, invalidation và dữ liệu cũ |
| Read replica | Phân tải một phần truy vấn đọc | Có replication lag; không phù hợp mọi truy vấn cần đọc ngay sau ghi |
| Hàng đợi và worker | Tách công việc nền khỏi request đồng bộ, làm phẳng tải | Xử lý bất đồng bộ, retry, thứ tự và idempotency |
| Partitioning trong một DB | Tổ chức dữ liệu lớn thành các phân vùng dễ quản lý hơn | Cần chọn khóa phân vùng và tránh phân vùng lệch tải |
| Sharding | Chia dữ liệu và tải ghi giữa nhiều DB node | Định tuyến, giao dịch liên shard, di chuyển dữ liệu và vận hành phức tạp |

Read replica không tự động làm mọi truy vấn nhanh hơn. Nếu ứng dụng ghi liên tục hoặc cần đọc dữ liệu vừa ghi với độ mới tuyệt đối, độ trễ replication có thể khiến replica không phù hợp. Cache cũng không phù hợp với mọi dữ liệu; trạng thái tài chính hoặc tồn kho cần chính sách nhất quán rõ ràng.

## 12. Cái giá của phân tán

Khi chuyển từ một nút sang nhiều nút, mạng trở thành một phần của đường đi xử lý. Mạng có thể chậm, mất gói, phân vùng hoặc làm một thành phần không thể truy cập trong khi các thành phần khác vẫn hoạt động. Hệ thống phải xử lý các trạng thái trung gian và kết quả không chắc chắn.

Những vấn đề thường xuất hiện gồm:

- **Độ trễ giao tiếp:** gọi một dịch vụ khác tốn thời gian và có thể cộng dồn qua nhiều hop.
- **Lỗi từng phần:** API có thể hoạt động trong khi DB, queue hoặc một node khác không sẵn sàng.
- **Nhất quán dữ liệu:** các bản sao có thể cập nhật không cùng thời điểm; đọc ở replica có thể thấy dữ liệu cũ.
- **Giao dịch liên dịch vụ:** một nghiệp vụ cần cập nhật nhiều DB không còn được bảo vệ bằng một transaction cục bộ duy nhất.
- **Trùng lặp và thứ tự thông điệp:** message có thể được gửi lại, đến trễ hoặc xử lý nhiều lần; consumer cần idempotency và cơ chế theo dõi.
- **Vận hành:** cần service discovery, cấu hình, secrets, logging, tracing, metric, cảnh báo, triển khai và rollback nhiều thành phần.
- **Kiểm thử:** lỗi mạng, failover, replica lag và trạng thái phục hồi khó tái hiện hơn trong môi trường đơn máy.

Một hệ phân tán tốt phải có lý do rõ ràng cho từng ranh giới. Nếu tách dịch vụ chỉ để chia thư mục mã nguồn, nhưng các phần luôn phải gọi nhau đồng bộ và cập nhật cùng dữ liệu, chi phí mạng và phối hợp có thể vượt lợi ích.

## 13. Tính sẵn sàng khác với khả năng mở rộng

Hai mục tiêu này thường bị nhầm lẫn:

- **Khả năng mở rộng (scalability):** hệ thống xử lý được nhiều công việc hơn khi tăng tài nguyên hoặc số node.
- **Tính sẵn sàng (availability):** hệ thống tiếp tục cung cấp dịch vụ trong khoảng thời gian yêu cầu, kể cả khi có lỗi được dự kiến.

Thêm nhiều máy ứng dụng có thể tăng thông lượng nhưng không loại bỏ điểm lỗi duy nhất nếu tất cả vẫn phụ thuộc vào một DB không có phương án phục hồi phù hợp. Ngược lại, một DB chính có standby có thể cải thiện khả năng phục hồi nhưng chưa chắc tăng thông lượng ghi.

Backup, replication và high availability cũng là các khái niệm khác nhau:

- **Backup** là bản sao dùng để khôi phục dữ liệu sau mất mát hoặc hỏng dữ liệu. Backup không tự động tiếp nhận lưu lượng khi máy chính hỏng.
- **Replication** là quá trình truyền thay đổi từ node nguồn sang node đích. Bản sao có thể phục vụ đọc hoặc làm standby tùy cấu hình.
- **Failover** là chuyển dịch vụ sang node dự phòng khi node chính không còn phục vụ được. Cần tránh split-brain, tức hai node cùng nghĩ mình là điểm ghi chính.
- **High availability** là thiết kế tổng thể gồm dự phòng, phát hiện lỗi, chuyển đổi, giám sát và diễn tập để đáp ứng mục tiêu gián đoạn.

Ngay cả hệ thống một DB cũng cần backup và kiểm thử restore. Nếu thời gian khôi phục cho phép là vài giờ, backup và quy trình khôi phục có thể đáp ứng. Nếu yêu cầu chuyển đổi trong vài giây hoặc vài phút, cần đánh giá standby và failover; điều đó làm kiến trúc có thêm thành phần phân tán.

## 14. Khung quyết định chọn kiến trúc

Có thể dùng trình tự sau trước khi thêm node hoặc tách DB:

```mermaid
flowchart TD
    A[Xác định tải, SLO và yêu cầu dữ liệu] --> B[Đo hệ thống hiện tại]
    B --> C{Đang vi phạm SLO?}
    C -->|Không| D[Giữ kiến trúc và tiếp tục theo dõi]
    C -->|Có| E[Tìm điểm nghẽn cụ thể]
    E --> F{Có thể tối ưu hoặc tăng tài nguyên một nút?}
    F -->|Có| G[Tối ưu query, code, cache hoặc nâng cấp máy]
    G --> B
    F -->|Không| H{Yêu cầu cần giải quyết là gì?}
    H --> I[Thông lượng: scale ứng dụng, replica đọc hoặc phân vùng]
    H --> J[Sẵn sàng: standby, failover, nhiều miền lỗi]
    H --> K[Địa lý: triển khai vùng hoặc dữ liệu gần người dùng]
    H --> L[Độc lập tải: tách worker hoặc dịch vụ]
    I --> M[Đánh giá nhất quán, lỗi từng phần và vận hành]
    J --> M
    K --> M
    L --> M
    M --> N[Kiểm thử tải và diễn tập lỗi]
    N --> O[So sánh lợi ích với chi phí]
```

Một quyết định có thể được ghi lại bằng bảng ngắn:

| Câu hỏi | Nếu câu trả lời là “có” | Hướng xem xét |
|---|---|---|
| Một nút đáp ứng SLO ở tải đỉnh và tăng trưởng dự kiến? | Có | Giữ kiến trúc đơn giản, theo dõi khoảng dự phòng tài nguyên (headroom) |
| Điểm nghẽn có thể giải quyết bằng tối ưu hoặc nâng cấp? | Có | Tối ưu hoặc scale theo chiều dọc trước |
| Ứng dụng và DB tranh chấp tài nguyên? | Có | Tách tầng ứng dụng và dữ liệu |
| Chỉ đọc mới là phần tải vượt năng lực? | Có | Cache hoặc read replica sau khi xét độ mới dữ liệu |
| Một node hỏng gây downtime vượt mục tiêu? | Có | Dự phòng, replication và failover |
| Dữ liệu hoặc tốc độ ghi vượt khả năng một DB sau tối ưu? | Có | Đánh giá partitioning hoặc sharding |
| Người dùng ở nhiều vùng cần độ trễ thấp? | Có | Xem xét regional deployment và chiến lược dữ liệu |
| Đội ngũ chưa thể vận hành thêm các thành phần? | Có | Giảm phạm vi, tự động hóa và xây năng lực trước khi mở rộng kiến trúc |

Quyết định nên gắn với một giả thuyết có thể kiểm chứng, ví dụ: “Read replica sẽ giảm p95 của truy vấn báo cáo vì tải đọc đang chiếm phần lớn I/O của DB chính”. Sau khi triển khai, đo lại cùng loại tải để xác nhận giả thuyết. Tránh dùng những mục tiêu chung chung như “kiến trúc phải hiện đại” làm lý do phân tán.

## 15. Ví dụ: ứng dụng quản lý đơn hàng cho một cửa hàng

Một cửa hàng có một ứng dụng quản lý sản phẩm, đơn hàng và tồn kho. Mỗi đơn hàng cập nhật trạng thái đơn và giảm số lượng tồn kho trong cùng một giao dịch. Người dùng chủ yếu ở một địa điểm, tải cao điểm ổn định và DB hiện tại đáp ứng độ trễ mục tiêu.

Ở giai đoạn này, một ứng dụng và một DB quan hệ có thể là lựa chọn phù hợp. Transaction giúp cập nhật đơn hàng và tồn kho nguyên tử; truy vấn có thể join sản phẩm, đơn hàng và khách hàng; backup có thể được thực hiện tập trung. Đội ngũ ít thành phần cần triển khai và giám sát.

Sau một thời gian, cửa hàng mở thêm kênh bán trực tuyến và lượng đọc tăng mạnh. Trước tiên cần đo xem tải đọc có chiếm phần lớn DB hay không, tối ưu truy vấn và cache dữ liệu danh mục. Nếu báo cáo đọc nặng ảnh hưởng tới giao dịch ghi, có thể chuyển báo cáo sang read replica hoặc kho phân tích riêng, sau khi chấp nhận độ trễ đồng bộ phù hợp.

Nếu lượng người dùng tăng khiến tầng API trở thành nút thắt nhưng DB vẫn còn dư năng lực, có thể chạy nhiều replica ứng dụng phía sau load balancer và giữ một DB chính. Nếu DB ghi trở thành nút thắt sau khi tối ưu, lúc đó mới đánh giá partitioning hoặc sharding dựa trên khóa phân vùng, kiểu truy vấn và yêu cầu giao dịch. Mỗi bước mở rộng giải quyết một giới hạn đã đo được.

Nếu cửa hàng cần dịch vụ hoạt động liên tục khi máy DB hỏng, cần thêm standby hoặc cơ chế HA (high availability, tính sẵn sàng cao) và diễn tập failover. Đây là nhu cầu về tính sẵn sàng, khác với nhu cầu tăng thông lượng. Backup vẫn cần thiết để khôi phục sau lỗi logic hoặc xóa nhầm dữ liệu.

## 16. Những sai lầm khi quyết định phân tán

- **Tách dịch vụ quá sớm:** thêm nhiều deployable unit khi tải, ranh giới nghiệp vụ và quyền sở hữu dữ liệu chưa rõ.
- **Dùng số người dùng làm thước đo duy nhất:** số người dùng không cho biết request đồng thời, kiểu truy vấn hoặc tải nền.
- **Đánh đồng CPU thấp với hệ thống còn khỏe:** ứng dụng có thể đang chờ DB lock, I/O, network hoặc pool connection.
- **Tăng máy nhưng không tìm điểm nghẽn:** thêm replica ứng dụng không giúp nếu tất cả request vẫn chờ cùng một DB đang bão hòa.
- **Tạo read replica nhưng không xét replication lag:** báo cáo hoặc màn hình vừa ghi có thể hiển thị dữ liệu cũ.
- **Sharding chỉ để chia bảng lớn:** nếu truy vấn thường xuyên cần ghép dữ liệu giữa shard, chi phí phối hợp có thể rất cao.
- **Coi backup là HA:** backup hỗ trợ phục hồi dữ liệu nhưng không tự động tiếp nhận request.
- **Bỏ qua chi phí vận hành:** mỗi node và dịch vụ mới cần giám sát, cập nhật, bảo mật, backup hoặc quy trình phục hồi phù hợp.
- **Không thử phục hồi:** cấu hình dự phòng chưa được diễn tập có thể không hoạt động khi sự cố thật xảy ra.

## 17. Tự kiểm tra

**Tình huống 1:** Một ứng dụng nội bộ có 200 người dùng, p95 thấp hơn mục tiêu, CPU và I/O còn dư ở giờ cao điểm, dữ liệu tăng chậm. Có cần chuyển ngay sang microservices và sharding không?

**Gợi ý:** Chưa có bằng chứng về giới hạn cần giải quyết. Một máy ứng dụng và một DB có thể đáp ứng tốt; tiếp tục theo dõi tải và tăng trưởng là hợp lý.

**Tình huống 2:** Nhiều replica ứng dụng đã được thêm nhưng p99 vẫn tăng. DB cho thấy lock wait và truy vấn chậm tăng mạnh. Vì sao scale tầng ứng dụng không giải quyết được?

**Gợi ý:** Tất cả replica vẫn dùng chung DB. Tăng replica có thể tăng số truy vấn đồng thời và làm DB chịu áp lực lớn hơn. Cần tối ưu query, transaction và giới hạn đồng thời trước khi xem xét phân vùng dữ liệu.

**Tình huống 3:** Một hệ thống có thông lượng ghi thấp nhưng yêu cầu chuyển sang máy dự phòng trong vòng một phút nếu máy chính hỏng. Đây là bài toán gì?

**Gợi ý:** Đây chủ yếu là yêu cầu sẵn sàng và thời gian phục hồi, không phải tăng thông lượng. Cần đánh giá standby, replication, failover, split-brain và diễn tập khôi phục.

**Tình huống 4:** Một ứng dụng có người dùng ở nhiều quốc gia và yêu cầu dữ liệu phản hồi rất nhanh tại từng khu vực. Vì sao triển khai nhiều vùng có thể làm bài toán khó hơn?

**Gợi ý:** Cần định tuyến tới vùng phù hợp, sao chép dữ liệu, xử lý độ trễ đồng bộ, xung đột ghi và sự cố liên vùng. Lợi ích về độ trễ phải được cân nhắc với chi phí nhất quán và vận hành.

**Tình huống 5:** Trước khi thêm read replica, cần biết điều gì?

**Gợi ý:** Xác định tỷ lệ đọc/ghi, loại truy vấn có thể chuyển, yêu cầu đọc ngay sau ghi, mức replication lag chấp nhận được, năng lực DB chính và cách ứng dụng chọn nguồn đọc.

Khi biết xác định SLO, đo tải và tìm đúng điểm nghẽn, người học có thể chọn giữ một máy, nâng cấp một nút, tách tầng, thêm bản sao hoặc phân vùng dữ liệu theo nhu cầu thực tế. Năng lực thiết kế hệ thống phân tán bắt đầu từ việc nhận ra lúc nào chưa cần phân tán và chỉ chấp nhận độ phức tạp mới khi lợi ích có thể đo lường được.
