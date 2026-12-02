# Vì sao một lần triển khai không phải giao dịch nguyên tử của toàn hệ thống

Khi triển khai một phiên bản mới, nhiều thành phần phải thay đổi để cùng tạo nên một dịch vụ hoạt động: artifact được tải lên môi trường chạy, các instance mới được khởi động, bộ định tuyến cập nhật danh sách endpoint, cấu hình và secret được nạp, cơ sở dữ liệu có thể được migration, hàng đợi và cache tiếp tục xử lý dữ liệu, còn hệ thống bên ngoài vẫn nhận các yêu cầu phát sinh. Những thay đổi này không diễn ra trong một thao tác duy nhất và thường do nhiều thành phần độc lập điều khiển.

Vì vậy, một lần triển khai không có tính nguyên tử ở phạm vi toàn hệ thống. Trong một khoảng thời gian, phiên bản cũ và mới có thể cùng tồn tại; một số thành phần đã cập nhật trong khi thành phần khác vẫn đang ở trạng thái cũ; một bước có thể thành công còn bước tiếp theo thất bại. Đội ngũ vận hành phải thiết kế quy trình để hệ thống tiếp tục hoạt động trong các trạng thái chuyển tiếp đó, phát hiện lỗi sớm và phục hồi có kiểm soát.

Chủ đề này thuộc module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nơi người học tìm hiểu vòng đời triển khai ứng dụng từ artifact, cấu hình và môi trường đích đến health check, điều phối lưu lượng và xác minh sau phát hành. Hiểu giới hạn của tính nguyên tử giúp lựa chọn chiến lược rollout, quản lý thay đổi dữ liệu, tự động hóa CI/CD và lập kế hoạch rollback phù hợp.

## 1. Tính nguyên tử trong giao dịch có nghĩa là gì?

Trong một giao dịch cơ sở dữ liệu, tính nguyên tử (atomicity) có nghĩa là các thao tác thuộc giao dịch được xem như một đơn vị: hoặc toàn bộ giao dịch được commit, hoặc các thay đổi của giao dịch được rollback. Người dùng không quan sát thấy trạng thái chỉ có một phần thao tác đã được áp dụng trong phạm vi giao dịch đó.

Ví dụ, một giao dịch chuyển 100.000 đồng từ tài khoản A sang tài khoản B cần đồng thời trừ tiền ở A và cộng tiền ở B. Nếu thao tác cộng tiền thất bại, giao dịch phải hủy thao tác trừ tiền để tổng số dư không bị sai lệch.

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 'B';

COMMIT;
~~~

Ví dụ trên minh họa một giao dịch nằm trong ranh giới của cùng một hệ quản trị cơ sở dữ liệu. Database có thể quản lý khóa, log giao dịch và quy tắc commit/rollback để bảo đảm các thay đổi được áp dụng như một đơn vị.

Một lần triển khai ứng dụng có ranh giới rộng hơn nhiều. Nó có thể bao gồm nhiều máy chủ, container, dịch vụ cloud, database, message broker, bộ định tuyến, hệ thống quản lý secret và dịch vụ của bên thứ ba. Không có một transaction manager chung có thể khóa và commit tất cả những thành phần này như một giao dịch cơ sở dữ liệu thông thường.

Do đó, không nên hiểu từ “triển khai” là một lệnh đổi phiên bản duy nhất. Đó là một quy trình gồm nhiều bước, có trạng thái trung gian và có thể kéo dài từ vài giây đến nhiều giờ.

## 2. Một lần triển khai thay đổi những gì?

Tùy kiến trúc, một release có thể tác động đến nhiều loại tài nguyên:

| Thành phần | Thay đổi có thể xảy ra | Trạng thái chuyển tiếp thường gặp |
|---|---|---|
| Artifact và image | Tải phiên bản mới, xác minh digest, lưu vào registry hoặc node | Artifact đã có nhưng workload chưa chạy |
| Instance hoặc container | Tạo instance mới, chờ khởi động, dừng instance cũ | Phiên bản cũ và mới cùng tồn tại |
| Bộ định tuyến và load balancer | Cập nhật endpoint hoặc tỷ lệ traffic | Một số yêu cầu đi đến phiên bản mới, số khác vẫn đến phiên bản cũ |
| Cấu hình và secret | Thay biến môi trường, tham chiếu secret hoặc cấu hình runtime | Instance mới dùng cấu hình mới, instance cũ vẫn giữ cấu hình trước đó |
| Cơ sở dữ liệu | Thêm cột, tạo bảng, chuyển đổi dữ liệu hoặc thay đổi index | Schema mới đã có nhưng dữ liệu chưa được chuyển hết |
| Cache và session | Thay đổi key, định dạng dữ liệu hoặc chính sách hết hạn | Cache chứa dữ liệu từ nhiều phiên bản |
| Message broker và consumer | Thay đổi schema message, số lượng consumer hoặc logic xử lý | Producer và consumer chạy phiên bản khác nhau |
| Dịch vụ bên ngoài | Gửi yêu cầu thanh toán, email, webhook hoặc tác vụ khác | Tác động đã xảy ra và không thể tự động thu hồi chỉ bằng cách đổi image |

Mỗi thành phần có cơ chế cập nhật, thời gian hoàn thành và cách báo lỗi riêng. Một bộ điều phối container có thể xác nhận rằng một Pod đã sẵn sàng, nhưng điều đó không chứng minh rằng migration database, consumer hàng đợi và tích hợp thanh toán đều đã hoàn tất.

Điểm cần quan sát là trạng thái của toàn bộ luồng nghiệp vụ. Một instance khỏe mạnh không đủ để kết luận cả release đã thành công.

## 3. Vì sao các bước triển khai không thể cùng commit?

Có một số nguyên nhân kỹ thuật và vận hành khiến triển khai không thể được xem như giao dịch nguyên tử toàn hệ thống.

### 3.1. Các thành phần có ranh giới quản lý khác nhau

Ứng dụng có thể chạy trên Kubernetes, database nằm trong một dịch vụ quản lý độc lập, artifact được lưu trong container registry, còn traffic đi qua load balancer hoặc CDN. Mỗi hệ thống có API, quyền truy cập, trạng thái và cơ chế phục hồi riêng.

Pipeline gọi các API đó theo thứ tự. Một lệnh cập nhật deployment có thể thành công, trong khi lệnh migration database bị timeout. Pipeline có thể biết một phần kết quả, nhưng không có lệnh rollback chung để đưa mọi hệ thống trở lại đúng trạng thái trước đó.

### 3.2. Các bước có thời gian thực thi khác nhau

Tải image có thể mất vài giây; khởi động ứng dụng mất vài chục giây; backfill hàng triệu bản ghi có thể kéo dài nhiều phút hoặc nhiều giờ. Trong lúc chờ, dịch vụ vẫn có thể nhận yêu cầu và dữ liệu vẫn tiếp tục thay đổi.

Giữ toàn bộ hệ thống trong một transaction mở suốt thời gian đó sẽ đòi hỏi khóa hoặc giữ tài nguyên quá lâu, làm giảm khả năng phục vụ và tăng nguy cơ lỗi dây chuyền. Các nền tảng triển khai thường chọn cách tiến hành theo từng bước, kiểm tra kết quả rồi tiếp tục.

### 3.3. Hoạt động phân tán có thể thất bại một phần

Một thao tác điều khiển từ xa có thể đã được thực thi nhưng phản hồi bị mất. Ví dụ, pipeline gửi yêu cầu tạo instance mới; nền tảng đã tạo instance thành công nhưng kết nối trả kết quả bị timeout. Pipeline không biết chắc thao tác đã xảy ra hay chưa.

Nếu gửi lại một cách mù quáng, có thể tạo tài nguyên trùng lặp hoặc thực hiện tác động hai lần. Nếu không gửi lại, hệ thống có thể dừng ở trạng thái chưa hoàn thành. Vì thế, thao tác cần có khả năng truy vấn trạng thái, nhận diện yêu cầu và chạy lại an toàn.

### 3.4. Một số tác động không thể đảo ngược

Đổi traffic về phiên bản cũ có thể thực hiện nhanh, nhưng không thể làm một email đã gửi biến mất khỏi hộp thư người nhận. Một giao dịch thanh toán đã được cổng thanh toán chấp nhận cũng không tự hoàn lại khi container bị rollback. Tương tự, dữ liệu đã bị xóa hoặc chuyển đổi mất thông tin không thể luôn phục hồi bằng một lệnh ngược.

Rollback mã nguồn chỉ khôi phục được phần trạng thái mà mã nguồn kiểm soát và có khả năng thay thế. Nó không tự động hoàn tác mọi tác động bên ngoài đã xảy ra trong thời gian release.

## 4. Trạng thái trung gian xuất hiện như thế nào?

Hãy xem một dịch vụ đặt hàng có bốn instance phiên bản 2.3.0. Nhóm muốn triển khai phiên bản 2.4.0 bằng rolling update. Bộ điều phối lần lượt tạo instance mới, chờ readiness, rồi loại bỏ instance cũ.

Trong quá trình này, hệ thống có thể trải qua các trạng thái:

| Thời điểm | Instance đang chạy | Traffic | Database |
|---|---|---|---|
| Trước release | 4 instance 2.3.0 | 100% vào 2.3.0 | Schema cũ |
| Bắt đầu rollout | 4 instance 2.3.0, 1 instance 2.4.0 đang khởi động | Vẫn vào 2.3.0 | Schema mới đã được mở rộng |
| Instance mới sẵn sàng | 4 instance 2.3.0, 1 instance 2.4.0 | Một phần traffic có thể vào 2.4.0 | Schema mới, dữ liệu cũ chưa backfill hết |
| Tiếp tục rollout | Một số instance 2.3.0 và 2.4.0 | Cả hai phiên bản cùng nhận yêu cầu | Hai phiên bản phải cùng tương thích schema |
| Hoàn tất | 4 instance 2.4.0 | 100% vào 2.4.0 | Schema mới, migration theo kế hoạch |

Trạng thái hỗn hợp này không nhất thiết là lỗi. Nó là một phần bình thường của rolling update. Release chỉ an toàn nếu phiên bản cũ và mới có thể cùng hoạt động trong khoảng chuyển tiếp, đồng thời database chấp nhận thao tác từ cả hai phiên bản.

Nếu một instance mới khởi động thành công nhưng lỗi khi xử lý yêu cầu thực tế, pipeline có thể dừng rollout. Khi đó, một phần tài nguyên đã được cập nhật, nhưng hệ thống vẫn phải tiếp tục phục vụ bằng các instance còn tốt. Quy trình cần biết chính xác những gì đã hoàn thành để quyết định bước tiếp theo.

## 5. Ví dụ về một release thất bại giữa chừng

Giả sử phiên bản 2.4.0 bổ sung trường ghi chú giao hàng và thay đổi cách xác nhận thanh toán. Pipeline thực hiện các bước:

1. Build và xuất bản image 2.4.0.
2. Thêm cột mới vào database.
3. Backfill dữ liệu cũ.
4. Triển khai một nhóm instance canary.
5. Chuyển 5% traffic sang canary.
6. Theo dõi tỷ lệ lỗi và tỷ lệ thanh toán thành công.
7. Tăng traffic nếu các chỉ số đạt ngưỡng.

Giả sử bước 5 đã thành công nhưng bước 6 phát hiện tỷ lệ thanh toán lỗi tăng cao. Một số yêu cầu đã được xử lý bởi phiên bản mới, một số khác vẫn được xử lý bởi phiên bản cũ. Database đã có cột mới và có thể đã chứa dữ liệu do phiên bản mới ghi.

Lúc này, “hủy toàn bộ release” không đơn giản là xóa image 2.4.0 và phục hồi database. Làm vậy có thể gây lỗi nếu phiên bản cũ không hiểu các bản ghi mới hoặc nếu migration đã thay đổi dữ liệu.

Một quy trình phục hồi an toàn có thể là:

- Dừng việc tăng traffic và ngăn tạo thêm instance mới.
- Chuyển traffic về nhóm phiên bản ổn định nếu phiên bản cũ vẫn tương thích schema.
- Giữ schema đã mở rộng để phiên bản cũ tiếp tục hoạt động.
- Tắt feature flag gây lỗi nếu chức năng có thể được vô hiệu hóa độc lập.
- Thu thập logs, traces và metrics theo phiên bản để tìm nguyên nhân.
- Sửa lỗi và triển khai bản kế tiếp, hoặc thực hiện migration phục hồi đã được kiểm chứng nếu cần.
- Chạy lại smoke test và xác minh các chỉ số nghiệp vụ trước khi mở traffic.

Điều quan trọng là xác định được trạng thái thực tế của từng thành phần trước khi chọn hành động. Một rollback vội vàng có thể biến lỗi ứng dụng thành lỗi dữ liệu hoặc làm gián đoạn toàn bộ dịch vụ.

## 6. Vì sao không dùng một distributed transaction cho toàn bộ release?

Trong hệ thống phân tán, có những giao thức như two-phase commit (2PC) để phối hợp commit giữa nhiều resource manager có hỗ trợ giao dịch. Về nguyên tắc, coordinator yêu cầu các bên chuẩn bị commit, sau đó quyết định commit hoặc abort theo giao thức.

Tuy nhiên, một quy trình triển khai thực tế thường không có các điều kiện cần để áp dụng 2PC cho mọi thành phần:

- Không phải load balancer, registry, hệ thống secret, orchestrator hay dịch vụ bên thứ ba nào cũng tham gia cùng một giao thức transaction.
- Một số bước kéo dài, có thể cần chờ kiểm tra sức khỏe hoặc theo dõi chỉ số trong thời gian dài.
- Các yêu cầu của người dùng vẫn tiếp tục tạo ra dữ liệu và tác động trong lúc rollout.
- Việc giữ tài nguyên hoặc trạng thái chuẩn bị trong thời gian dài có thể ảnh hưởng khả năng sẵn sàng.
- Một số tác động bên ngoài không cung cấp thao tác rollback tương ứng.

Ngay cả khi một thành phần hỗ trợ transaction, phạm vi bảo đảm của transaction đó chỉ bao phủ tài nguyên tham gia. Chẳng hạn, migration có thể commit nguyên tử trong database, nhưng điều đó không khiến việc cập nhật database, triển khai container và đổi traffic trở thành một giao dịch duy nhất.

Vì vậy, thiết kế triển khai thường dựa trên tiến trình có điều phối, trạng thái rõ ràng, các bước có thể chạy lại và hành động phục hồi phù hợp với từng thành phần.

## 7. Phân biệt nguyên tử cục bộ với nguyên tử toàn hệ thống

Một số thao tác trong release vẫn có thể có tính nguyên tử trong phạm vi nhỏ. Phân biệt đúng ranh giới giúp tránh khái quát quá mức.

| Phạm vi | Bảo đảm có thể có | Giới hạn |
|---|---|---|
| Một transaction database | Nhiều thay đổi dữ liệu commit hoặc rollback cùng nhau | Không bao phủ container, traffic hay dịch vụ bên ngoài |
| Một lần thay symlink hoặc tham chiếu phiên bản trên filesystem hỗ trợ thao tác nguyên tử | Người đọc thấy tham chiếu cũ hoặc mới | Không bảo đảm mọi tiến trình đã nạp cùng phiên bản |
| Một lần cập nhật cấu hình route | Bộ định tuyến có thể áp dụng một cấu hình mới như một đơn vị | Các kết nối đang mở và backend khác vẫn có vòng đời riêng |
| Một rollout của một workload | Bộ điều phối có thể quản lý số replica, readiness và tiến trình thay thế | Không tự động đồng bộ database, queue, cache và các workload khác |
| Một release nhiều dịch vụ | Pipeline có thể điều phối thứ tự, kiểm tra và phục hồi | Không có tính nguyên tử toàn cục nếu các thành phần không cùng tham gia một giao dịch |

Ví dụ, việc chuyển một con trỏ route từ blue sang green có thể là thao tác rất nhanh. Nhưng những request đang xử lý, kết nối WebSocket, cache cũ và dữ liệu đã ghi vẫn tồn tại. Thao tác chuyển route có thể nguyên tử ở ranh giới cấu hình định tuyến mà toàn bộ release vẫn không nguyên tử.

## 8. Thiết kế release an toàn khi có trạng thái một phần

Thay vì giả định mọi bước sẽ thành công cùng lúc, quy trình triển khai nên được thiết kế để các trạng thái chuyển tiếp vẫn an toàn.

### 8.1. Giữ tương thích giữa phiên bản cũ và mới

Trong rolling update hoặc canary, hai phiên bản có thể cùng nhận yêu cầu. Vì vậy, API, schema database, message và cấu hình dùng chung cần hỗ trợ giai đoạn chuyển tiếp.

Một thay đổi an toàn thường có thể chia thành các bước:

1. Mở rộng cấu trúc để phiên bản cũ vẫn hoạt động.
2. Triển khai mã mới có khả năng đọc dữ liệu cũ và mới.
3. Chuyển dần luồng ghi hoặc đọc sang cấu trúc mới.
4. Chỉ loại bỏ cấu trúc cũ sau khi không còn phiên bản hoặc consumer nào phụ thuộc.

Đây là cách tiếp cận expand–migrate–contract. Nó tạo ra khoảng tương thích đủ dài để release có thể tiến hành từng phần.

### 8.2. Thiết kế thao tác có thể chạy lại an toàn

Trong hệ thống phân tán, timeout không luôn có nghĩa là thao tác thất bại. Pipeline cần truy vấn trạng thái trước khi quyết định gửi lại.

Một thao tác idempotent có cùng kết quả cuối khi được thực hiện một hoặc nhiều lần với cùng đầu vào. Ví dụ, đặt trạng thái một deployment thành phiên bản 2.4.0 có thể được thực hiện lại mà không tạo thêm một phiên bản logic mới, nếu API và quy trình được thiết kế phù hợp.

Đối với các tác vụ không tự idempotent, có thể dùng request ID, idempotency key hoặc bảng ghi nhận trạng thái để nhận diện yêu cầu đã xử lý. Không nên retry mù các thao tác như tạo thanh toán, gửi thông báo hoặc tạo tài nguyên có chi phí.

### 8.3. Lưu trạng thái và checkpoint của pipeline

Pipeline cần ghi nhận mỗi bước đã được yêu cầu, đã hoàn thành, đang chờ hay thất bại. Khi pipeline bị ngắt hoặc runner khởi động lại, trạng thái đó giúp tiếp tục từ điểm phù hợp và tránh thực hiện lại các tác động đã hoàn tất.

Một bản ghi release có thể lưu:

- Mã release và thời điểm bắt đầu.
- Commit nguồn, artifact digest và cấu hình theo môi trường.
- Trạng thái của từng bước triển khai và migration.
- Replica hoặc nhóm traffic đã được cập nhật.
- Kết quả health check, smoke test và các ngưỡng giám sát.
- Người hoặc chính sách đã phê duyệt bước tiếp theo.
- Hành động phục hồi đã thực hiện và kết quả xác minh.

Checkpoint không làm quy trình trở thành transaction nguyên tử. Nó giúp biết hệ thống đang ở trạng thái nào và điều phối bước kế tiếp có căn cứ.

### 8.4. Dùng health gate trước khi mở rộng phạm vi

Sau khi một nhóm instance mới được tạo, cần chờ readiness và chạy các kiểm tra cần thiết trước khi chuyển thêm traffic. Sau mỗi đợt rollout, pipeline đánh giá tỷ lệ lỗi, độ trễ, tài nguyên và chỉ số nghiệp vụ.

Một health gate nên có:

- Chỉ số cần theo dõi và phạm vi phiên bản cần đo.
- Ngưỡng chấp nhận được và khoảng thời gian đánh giá.
- Quy tắc tiếp tục, tạm dừng hoặc phục hồi.
- Hành động khi không thu thập được dữ liệu đáng tin cậy.

Không nên tăng traffic chỉ vì instance đã ở trạng thái Running. Running cho biết tiến trình đã được khởi chạy; readiness và kiểm tra nghiệp vụ mới cung cấp thêm bằng chứng về khả năng phục vụ.

### 8.5. Phân chia rollout thành các đợt nhỏ

Canary và rolling update giới hạn số người dùng hoặc instance chịu tác động khi lỗi xuất hiện. Với hệ thống nhiều vùng, có thể triển khai một vùng trước, đánh giá rồi mới mở rộng. Cách này giảm blast radius và tạo cơ hội phát hiện vấn đề trước khi toàn bộ hệ thống bị ảnh hưởng.

Tuy nhiên, một đợt nhỏ chỉ có ý nghĩa khi traffic và dữ liệu thử nghiệm đại diện cho hành vi thực tế. Nhóm cần theo dõi cả các luồng hiếm nhưng quan trọng như hoàn tiền, hủy đơn hoặc xử lý retry.

### 8.6. Chuẩn bị hành động phục hồi cho từng loại thay đổi

Không phải mọi lỗi đều cần rollback toàn bộ. Có thể chọn:

- Dừng rollout và giữ nguyên nhóm instance ổn định.
- Chuyển traffic khỏi phiên bản mới.
- Tắt feature flag để vô hiệu hóa chức năng lỗi.
- Khôi phục cấu hình trước đó.
- Chạy forward fix để sửa lỗi trong khi giữ schema tương thích.
- Thực hiện migration phục hồi hoặc đối soát dữ liệu theo runbook.

Với các tác động như thanh toán, gửi email hay phát message, cần có cơ chế nghiệp vụ riêng như idempotency, hủy giao dịch, hoàn tiền hoặc xử lý bù. Những hành động bù này là một phần của thiết kế quy trình, không phải rollback tự động của một transaction toàn cục.

## 9. Saga và hành động bù trong quy trình phát hành

Saga là cách tổ chức một quy trình phân tán thành nhiều bước cục bộ. Mỗi bước hoàn thành một thay đổi trong phạm vi của nó; nếu bước sau thất bại, hệ thống có thể chạy các hành động bù tương ứng cho những bước trước.

Trong một quy trình triển khai, có thể hình dung:

| Bước | Hành động chính | Hành động bù hoặc phục hồi có thể dùng |
|---|---|---|
| Chuẩn bị artifact | Xuất bản image mới | Đánh dấu artifact không được dùng hoặc thu hồi quyền phát hành theo chính sách |
| Mở rộng schema | Thêm cột tương thích | Giữ nguyên schema mở rộng; xóa sau khi xác minh không còn phụ thuộc nếu an toàn |
| Triển khai canary | Tạo nhóm instance mới | Dừng nhóm canary và giữ nhóm ổn định |
| Chuyển traffic | Gửi một phần yêu cầu đến phiên bản mới | Chuyển traffic về nhóm ổn định |
| Bật chức năng | Bật feature flag | Tắt flag hoặc chuyển chức năng sang chế độ an toàn |

Không phải mọi bước đều có hành động bù đối xứng. Artifact đã xuất bản thường có thể giữ lại; schema đã mở rộng có thể để nguyên; dữ liệu đã được chuyển đổi có thể cần tác vụ sửa tiến thay vì đảo ngược. Một saga tốt xác định hành động phục hồi thực tế cho từng bước, kể cả trường hợp chỉ có thể dừng và yêu cầu xử lý thủ công.

Saga cũng không tự bảo đảm toàn bộ quy trình thành công. Nó cung cấp mô hình điều phối và phục hồi khi có lỗi một phần. Đội ngũ vẫn cần theo dõi trạng thái, xử lý timeout, tránh thực thi trùng và kiểm tra kết quả sau mỗi hành động bù.

## 10. Quan sát trạng thái release trên toàn hệ thống

Vì không có một commit toàn cục, người vận hành cần ghép tín hiệu từ nhiều thành phần để biết release đang ở đâu.

**Metrics** cho biết tỷ lệ lỗi, độ trễ, lưu lượng, số replica sẵn sàng, mức sử dụng tài nguyên, độ dài hàng đợi và các chỉ số nghiệp vụ. Khi có thể, hãy phân tách theo release ID hoặc phiên bản để so sánh nhóm mới với nhóm ổn định.

**Logs** cung cấp chi tiết sự kiện như bắt đầu migration, cập nhật cấu hình, instance khởi động, lỗi kết nối hoặc thao tác phục hồi. Log nên có timestamp, service, version và correlation ID phù hợp.

**Traces** giúp theo dõi một request đi qua nhiều dịch vụ. Khi request lỗi trong lúc rollout, trace có thể cho thấy nó đã đi qua phiên bản nào, gọi phụ thuộc nào và bị timeout ở đâu.

**Release record** liên kết commit, artifact digest, cấu hình, môi trường, thời điểm rollout, kết quả gate và hành động phục hồi. Đây là cơ sở để điều tra và xác minh rằng trạng thái mong đợi đã thực sự đạt được.

Các tín hiệu cần được xem cùng nhau. Một instance có readiness thành công nhưng tỷ lệ thanh toán thất bại tăng là dấu hiệu release chưa đạt mục tiêu nghiệp vụ. Một cảnh báo CPU đơn lẻ có thể không đủ để dừng rollout nếu độ trễ, lỗi và các chỉ số quan trọng vẫn ổn định.

## 11. Ví dụ xuyên suốt: triển khai dịch vụ đặt hàng theo từng bước

Một nhóm phát hành phiên bản 3.1.0 của dịch vụ đặt hàng. Phiên bản mới bổ sung trạng thái giao hàng và phát một message mới cho hệ thống kho. Dịch vụ có ba thành phần: API đặt hàng, worker xử lý message và database.

**Giai đoạn chuẩn bị:** CI tạo artifact cho API và worker, ghi nhận digest, chạy kiểm thử và xuất bản cả hai image. Pipeline xác nhận các artifact có thể tải lại.

**Giai đoạn mở rộng dữ liệu:** migration thêm trường trạng thái giao hàng và bảng lưu thông tin bổ sung. Phiên bản 3.0.0 vẫn hoạt động vì các trường mới chưa bắt buộc và cấu trúc message cũ vẫn được hỗ trợ.

**Giai đoạn triển khai worker:** worker 3.1.0 được triển khai trước nhưng vẫn có thể đọc message theo schema cũ. Nhóm kiểm tra hàng đợi, tốc độ xử lý, retry và dead-letter queue.

**Giai đoạn triển khai API:** một nhóm nhỏ API 3.1.0 được đưa vào canary. Readiness thành công, smoke test đạt và traffic bắt đầu chuyển từng phần. API cũ và mới cùng ghi dữ liệu trong giai đoạn chuyển tiếp.

**Giai đoạn phát hiện lỗi:** metrics cho thấy một loại message mới bị worker xử lý lặp lại. Pipeline dừng tăng traffic. Nhóm chuyển traffic API về phiên bản ổn định, giữ schema mở rộng và tạm dừng producer phát message mới. Những message đã nằm trong hàng đợi được xử lý theo quy trình đối soát và chống trùng.

**Giai đoạn phục hồi:** nhóm sửa logic idempotency của worker, tạo artifact mới và kiểm tra với message đã lưu. Sau khi canary đạt ngưỡng, rollout tiếp tục. Khi toàn bộ API và worker đã dùng schema mới và không còn consumer cũ, nhóm mới lên kế hoạch loại bỏ tương thích cũ trong một release riêng.

Trong ví dụ này, API, worker và database đã thay đổi ở những thời điểm khác nhau. Release vẫn có thể được quản lý an toàn vì mỗi giai đoạn có điều kiện tương thích, checkpoint và cách phục hồi cụ thể.

## 12. Những hiểu lầm thường gặp

| Nhận định | Cách hiểu chính xác |
|---|---|
| Pipeline báo thành công nghĩa là toàn hệ thống đã chuyển phiên bản cùng lúc | Pipeline cần xác minh trạng thái của từng thành phần và các luồng nghiệp vụ |
| Container mới chạy được thì có thể nhận traffic | Cần readiness và kiểm tra phù hợp trước khi đưa vào pool |
| Rollback image sẽ đưa hệ thống về trạng thái trước release | Database, message, cache và tác động bên ngoài có thể đã thay đổi |
| Blue-Green làm release nguyên tử | Chuyển route có thể nhanh, nhưng dữ liệu, kết nối đang mở và phụ thuộc vẫn có trạng thái riêng |
| Migration thành công nghĩa là rollout an toàn | Phiên bản cũ và mới vẫn phải tương thích trong giai đoạn cùng tồn tại |
| Retry một bước luôn an toàn | Cần biết thao tác đã được thực thi hay chưa và bảo đảm idempotency hoặc có cơ chế nhận diện trùng |
| Canary 5% luôn giới hạn lỗi ở 5% người dùng | Một lỗi ở phụ thuộc dùng chung hoặc migration có thể ảnh hưởng toàn bộ hệ thống |

## 13. Checklist thiết kế một release chịu được lỗi một phần

Trước khi phát hành, đội ngũ có thể rà soát:

- [ ] Đã liệt kê các thành phần thay đổi: artifact, workload, cấu hình, database, cache, queue, traffic và dịch vụ ngoài.
- [ ] Đã xác định thứ tự phụ thuộc và trạng thái trung gian có thể xuất hiện.
- [ ] Phiên bản cũ và mới tương thích trong thời gian rollout.
- [ ] Migration có kế hoạch expand–migrate–contract và có cách xử lý khi dừng giữa chừng.
- [ ] Các thao tác có thể retry được thiết kế idempotent hoặc có request ID để tránh xử lý trùng.
- [ ] Pipeline lưu trạng thái, checkpoint và kết quả từng bước.
- [ ] Health gate kiểm tra readiness, smoke test và các chỉ số nghiệp vụ trước khi mở rộng traffic.
- [ ] Canary hoặc rollout theo đợt giới hạn phạm vi ảnh hưởng.
- [ ] Có phương án riêng cho traffic, cấu hình, dữ liệu và tác động bên ngoài.
- [ ] Đã xác định trường hợp cần rollback, forward fix, hành động bù hoặc xử lý thủ công.
- [ ] Metrics, logs, traces và release record có thể liên kết với phiên bản đang triển khai.
- [ ] Sau phục hồi hoặc hoàn tất rollout, nhóm xác minh trạng thái thực tế của toàn bộ luồng nghiệp vụ.

Một release đáng tin cậy không phụ thuộc vào giả định rằng mọi thành phần sẽ thay đổi cùng lúc. Nó được thiết kế để các phiên bản và trạng thái chuyển tiếp có thể cùng tồn tại an toàn, từng bước có điều kiện hoàn thành rõ ràng, và khi một bước thất bại, đội ngũ biết chính xác cần dừng, tiếp tục hay phục hồi phần nào của hệ thống.
