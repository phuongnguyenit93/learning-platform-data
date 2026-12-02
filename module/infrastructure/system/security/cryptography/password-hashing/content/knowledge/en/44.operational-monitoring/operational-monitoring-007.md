# Phát hiện tải bất thường

Một hệ thống xác minh mật khẩu có thể bị quá tải ngay cả khi kẻ tấn công không đoán đúng mật khẩu nào. Mỗi lần đăng nhập thường phải đọc bản ghi tài khoản, áp dụng thuật toán băm mật khẩu có chủ đích tốn tài nguyên rồi mới so sánh kết quả. Khi số yêu cầu tăng đột ngột, phần xử lý băm có thể chiếm CPU, bộ nhớ và worker của dịch vụ xác thực.

Giám sát tốt giúp phát hiện sớm thay đổi này, phân biệt tấn công với lưu lượng hợp lệ hoặc lỗi cấu hình, rồi chọn biện pháp giảm tải mà vẫn giữ nguyên yêu cầu xác minh mật khẩu an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao luồng đăng nhập có thể trở thành điểm nóng tài nguyên khi có nhiều lần xác minh mật khẩu.
- Chọn các chỉ số cần theo dõi ở lớp HTTP, xác thực, thuật toán băm và hạ tầng.
- Nhận biết dấu hiệu của credential stuffing, brute force trực tuyến, từ chối dịch vụ và lỗi cấu hình.
- Thiết lập ngưỡng cảnh báo dựa trên đường cơ sở, tỷ lệ và độ trễ.
- Điều tra một cảnh báo và giảm tải mà không vô hiệu hóa cơ chế băm mật khẩu.

## Vì sao xác minh mật khẩu tạo ra tải đáng kể?

Khi người dùng đăng nhập, dịch vụ thường thực hiện các bước sau:

1. Nhận yêu cầu và áp dụng kiểm soát lưu lượng ban đầu.
2. Tra cứu tài khoản và lấy chuỗi hash đã lưu cùng tham số thuật toán.
3. Chạy thuật toán xác minh với mật khẩu người dùng vừa gửi.
4. So sánh kết quả theo cách chống rò rỉ thông tin qua thời gian thực thi.
5. Ghi nhận kết quả và tạo phiên nếu thông tin hợp lệ.

Thuật toán băm mật khẩu được thiết kế để mỗi lần xác minh tiêu tốn tài nguyên đủ lớn nhằm làm chậm việc thử nhiều mật khẩu. Argon2id và scrypt chủ động sử dụng bộ nhớ; bcrypt và PBKDF2 chủ yếu tạo chi phí tính toán CPU. Chi phí cao giúp chống dò đoán ngoại tuyến khi cơ sở dữ liệu hash bị lộ, nhưng cũng khiến endpoint đăng nhập cần được bảo vệ trước lưu lượng trực tuyến bất thường.

Ví dụ, nếu mỗi lần xác minh Argon2id cần khoảng 64 MiB bộ nhớ và dịch vụ cho phép 100 lần xác minh chạy đồng thời, riêng phần bộ nhớ làm việc của các phép xác minh có thể đạt xấp xỉ 6,25 GiB. Con số thực tế còn phụ thuộc cách triển khai, mức song song, runtime và bộ nhớ của các thành phần khác. Vì vậy, tăng số worker hoặc tăng mức đồng thời một cách thiếu kiểm soát có thể làm máy chủ hết bộ nhớ.

Cần phân biệt hai tình huống:

- **Dò đoán trực tuyến:** kẻ tấn công gửi nhiều yêu cầu đến dịch vụ đăng nhập. Các yêu cầu này tạo tải có thể quan sát qua request rate, thời gian xác minh và tài nguyên máy chủ.
- **Dò đoán ngoại tuyến:** kẻ tấn công đã lấy được hash và thử đoán trên thiết bị của họ. Hoạt động này không tạo request đến dịch vụ xác thực, vì vậy dashboard đăng nhập không thể trực tiếp phát hiện tốc độ dò đoán ngoại tuyến.

Giám sát tải đăng nhập tập trung vào tình huống trực tuyến và sức khỏe của hệ thống. Việc bảo vệ dữ liệu hash bị đánh cắp vẫn cần kiểm soát quyền truy cập, phát hiện truy cập dữ liệu bất thường, quy trình ứng phó sự cố và chính sách hash phù hợp.

## Những kiểu tải bất thường thường gặp

| Kiểu hoạt động | Dấu hiệu thường thấy | Điều cần xác minh |
|---|---|---|
| Credential stuffing | Nhiều tài khoản khác nhau, tỷ lệ đăng nhập thất bại cao, nguồn truy cập phân tán | Có nhiều tài khoản bị thử trong cùng khoảng thời gian không; có cụm IP, ASN, thiết bị hoặc mẫu request liên quan không |
| Brute force trực tuyến | Một hoặc một nhóm nhỏ tài khoản nhận rất nhiều lần thử; đôi khi một nguồn gửi liên tục | Tần suất thử trên từng tài khoản và từng nguồn; có dấu hiệu phân tán để né giới hạn không |
| Từ chối dịch vụ nhắm vào đăng nhập | Request rate hoặc số phép xác minh đồng thời tăng mạnh; CPU, bộ nhớ, hàng đợi và độ trễ xấu đi | Tải có tập trung ở endpoint xác minh mật khẩu không; request có bị chặn trước khi chạy hash không |
| Thay đổi cấu hình hash ngoài dự kiến | Lưu lượng không đổi nhưng thời gian xác minh, CPU hoặc bộ nhớ tăng sau một lần triển khai | Thuật toán, phiên bản profile, memory cost, time cost hoặc số worker có vừa thay đổi không |
| Đợt nâng cấp hash | Số phép rehash tăng sau khi người dùng đăng nhập; tải tăng trong giai đoạn chuyển đổi | Có thay đổi chính sách hash hoặc lượng lớn tài khoản dùng profile cũ không |
| Lưu lượng hợp lệ tăng | Request rate và số lần đăng nhập thành công cùng tăng; mẫu người dùng và nguồn truy cập phù hợp hoạt động kinh doanh | Có chiến dịch, đợt mở bán, ngày đầu tuần, kỳ nhập học hoặc thay đổi sản phẩm giải thích được mức tăng không |
| Sự cố phụ thuộc | Request đăng nhập tăng độ trễ nhưng thời gian chạy hash ổn định | Cơ sở dữ liệu, dịch vụ định danh, bộ nhớ đệm, DNS hoặc dịch vụ rate limit có đang chậm không |

Không kết luận có tấn công chỉ từ một chỉ số. Tỷ lệ thất bại cao có thể do người dùng nhập sai mật khẩu, nhà cung cấp SSO gặp lỗi hoặc một bản phát hành làm hỏng luồng đăng nhập. Ngược lại, credential stuffing phân tán có thể giữ request rate ở mức vừa phải trên từng máy chủ nhưng vẫn tạo tổng tải lớn trên toàn hệ thống.

## Xây dựng bộ chỉ số giám sát

Một dashboard hữu ích cần cho thấy được mối liên hệ giữa lưu lượng đầu vào, công việc xác minh mật khẩu và tài nguyên tiêu thụ. Nên đo ở nhiều lớp để biết tải tăng ở đâu.

### Lưu lượng và kết quả đăng nhập

Theo dõi tối thiểu:

- Tổng số yêu cầu đăng nhập theo phút hoặc giây.
- Số lần đăng nhập thành công và thất bại.
- Số yêu cầu bị rate limit, từ chối hoặc lỗi trước khi xác minh.
- Tỷ lệ thất bại trên tổng số lần xác minh thực sự được xử lý.
- Số tài khoản phân biệt và số nhóm nguồn truy cập phân biệt trong một cửa sổ thời gian.

Cần định nghĩa rõ thời điểm ghi nhận từng bộ đếm. Ví dụ, một request bị chặn ở gateway không nên bị tính là một lần hash verification. Một request đi đến bước xác minh nhưng mật khẩu sai vẫn phải được tính là một phép xác minh thất bại. Định nghĩa nhất quán giúp so sánh lưu lượng giữa gateway, ứng dụng và worker hash.

### Chi phí của thuật toán băm

Đo riêng công việc băm mật khẩu để không nhầm nó với độ trễ của toàn bộ endpoint:

- Thời gian xác minh mật khẩu, nên dùng histogram để tính p50, p95 và p99.
- Số phép xác minh đang chạy đồng thời.
- Số phép tạo hash mới và số phép rehash.
- Tỷ lệ phép xác minh theo thuật toán hoặc profile cấu hình đã được cho phép.
- Số lỗi như timeout, hết bộ nhớ hoặc worker bị hủy khi xử lý hash.

Có thể dùng tên metric minh họa sau:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| auth_login_attempts_total | Counter | Số request đăng nhập theo kết quả đã chuẩn hóa |
| password_verify_duration_seconds | Histogram | Thời gian thực hiện một phép xác minh mật khẩu |
| password_hash_operations_total | Counter | Số thao tác verify, create hoặc rehash |
| password_verifier_inflight | Gauge | Số phép xác minh đang chạy đồng thời |
| auth_rate_limited_total | Counter | Số request bị giới hạn theo phạm vi nguồn, tài khoản hoặc toàn cục |
| auth_queue_depth | Gauge | Số request đang chờ được xử lý |
| auth_login_errors_total | Counter | Số lỗi của luồng đăng nhập, phân loại theo nhóm lỗi ổn định |

Tên metric có thể khác tùy hệ thống. Điều quan trọng là giữ định nghĩa và nhãn nhất quán giữa các phiên bản triển khai.

### Tài nguyên và phụ thuộc

Theo dõi thêm:

- CPU sử dụng, mức bão hòa CPU và thời gian chờ CPU.
- Bộ nhớ đang dùng, bộ nhớ khả dụng, garbage collection nếu runtime có sử dụng, số lần OOM kill và restart.
- Số worker đang hoạt động, số worker chờ và độ sâu hàng đợi.
- Độ trễ truy vấn cơ sở dữ liệu tài khoản và tỷ lệ lỗi kết nối.
- Độ trễ của rate limiter, cache, dịch vụ SSO hoặc nhà cung cấp định danh.
- Tỷ lệ lỗi HTTP 429, 5xx và timeout trên endpoint đăng nhập.

Nếu thời gian verify tăng cùng CPU hoặc bộ nhớ, cần điều tra nhánh băm mật khẩu. Nếu thời gian verify ổn định nhưng độ trễ endpoint tăng, hãy kiểm tra các bước khác như database hoặc dịch vụ định danh.

### Log và dữ liệu phục vụ điều tra

Một sự kiện đăng nhập có thể ghi nhận thời điểm, request ID, endpoint, kết quả chuẩn hóa, thời gian xử lý, quyết định rate limit, phiên bản profile hash và mã định danh tài khoản đã được giả danh hóa. Dữ liệu nguồn mạng hoặc thiết bị chỉ nên được lưu và truy cập theo chính sách bảo mật, quyền riêng tư và thời hạn lưu trữ của tổ chức.

Không ghi mật khẩu, chuỗi hash đầy đủ, salt, token phiên, cookie xác thực hoặc nội dung bí mật vào log. Không dùng email, username, IP hay request ID có độ phân biệt cao làm nhãn metric không giới hạn trong Prometheus; việc này có thể làm tăng cardinality và khiến chính hệ thống giám sát quá tải. Hãy dùng metric tổng hợp với tập nhãn hữu hạn, còn phân tích theo tài khoản hoặc nguồn cụ thể nên thực hiện trong hệ thống log hoặc công cụ phát hiện chuyên dụng có kiểm soát truy cập.

Nếu cần liên kết nhiều sự kiện của cùng một tài khoản, có thể dùng mã giả danh tạo bằng HMAC với khóa được bảo vệ. Hash thông thường của email hoặc username không đủ để ẩn danh vì các giá trị phổ biến có thể bị dò ngược bằng từ điển.

## Thiết lập đường cơ sở và cảnh báo

Không có một ngưỡng request rate phù hợp cho mọi hệ thống. Một dịch vụ nội bộ có vài chục người dùng có đường cơ sở rất khác một nền tảng có hàng triệu tài khoản. Hãy xây dựng đường cơ sở từ dữ liệu vận hành bình thường, tách theo khung giờ, ngày trong tuần, khu vực triển khai và nhóm sản phẩm nếu các nhóm đó có hành vi khác nhau.

Các phép so sánh hữu ích gồm:

- Lưu lượng hiện tại so với trung vị hoặc phân vị cao của cùng khung giờ trong các tuần trước.
- Tỷ lệ thất bại hiện tại so với đường cơ sở.
- Số tài khoản hoặc nhóm nguồn phân biệt trong cùng cửa sổ thời gian.
- p95 và p99 của thời gian verify so với SLO.
- Mức sử dụng CPU, bộ nhớ, worker và hàng đợi.
- Tỷ lệ thành công trước và sau khi lưu lượng tăng.

Nên dùng cửa sổ ngắn để phát hiện burst và cửa sổ dài hơn để xác định tình trạng kéo dài. Một cảnh báo tốt thường kết hợp nhiều điều kiện, chẳng hạn request rate cao hơn nhiều lần đường cơ sở, tỷ lệ thất bại tăng mạnh và CPU hoặc độ trễ verify tiến gần giới hạn. Các tỷ lệ như 80% thất bại hoặc mức tăng gấp ba chỉ là ví dụ ban đầu; phải điều chỉnh bằng dữ liệu thật và kiểm tra false positive.

Ví dụ truy vấn Prometheus dưới đây giả định hệ thống đã phát hành các metric có tên như trong bảng. Đây là mẫu để điều chỉnh theo cách đặt tên và nhãn thực tế.

Tốc độ request đăng nhập trong năm phút:

~~~promql
sum(rate(auth_login_attempts_total[5m]))
~~~

Tỷ lệ xác minh thất bại trong số request đã đi đến bước xác minh:

~~~promql
sum(rate(auth_login_attempts_total{result="failure"}[5m]))
/
clamp_min(
  sum(rate(auth_login_attempts_total{result=~"success|failure"}[5m])),
  1e-9
)
~~~

Phân vị 95 của thời gian xác minh mật khẩu:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(password_verify_duration_seconds_bucket[5m])
  )
)
~~~

Tốc độ thao tác băm theo loại thao tác:

~~~promql
sum by (operation) (
  rate(password_hash_operations_total[5m])
)
~~~

Khi thiết kế cảnh báo, hãy phân biệt request bị chặn trước xác minh với request đã chạy thuật toán hash. Nếu trộn hai loại vào cùng mẫu số, tỷ lệ thất bại có thể bị hiểu sai. Cũng cần kiểm tra trường hợp không có request trong cửa sổ đo để tránh phép chia cho 0.

Một cảnh báo có thể được nâng mức khi đồng thời có các dấu hiệu sau:

1. Request rate cao bất thường so với đường cơ sở.
2. Tỷ lệ thất bại hoặc số lần thử trên mỗi tài khoản tăng rõ rệt.
3. p95 verify, CPU, bộ nhớ hoặc hàng đợi xấu đi.
4. Mẫu nguồn truy cập hoặc phân bố tài khoản khác đáng kể so với hoạt động bình thường.

Cảnh báo nên chứa liên kết đến dashboard, khoảng thời gian, cụm dịch vụ bị ảnh hưởng và các chỉ số đã kích hoạt. Tránh tạo một cảnh báo riêng cho mỗi tài khoản hoặc IP vì có thể tạo ra hàng nghìn thông báo trong một đợt tấn công.

## Quy trình điều tra khi tải tăng đột ngột

### 1. Xác nhận phạm vi và tác động

Kiểm tra cảnh báo có đang xảy ra trên một instance, một vùng hay toàn bộ dịch vụ. So sánh request rate, tỷ lệ thành công, p95/p99, CPU, bộ nhớ, số worker và hàng đợi. Xác định người dùng có bị timeout hoặc không thể đăng nhập hay chưa.

Nếu chỉ một instance bất thường, hãy kiểm tra tình trạng máy đó, phân phối tải và sự kiện triển khai cục bộ. Nếu tất cả instance cùng tăng tải, hãy xem xét lưu lượng đầu vào, thay đổi cấu hình dùng chung hoặc sự cố ở dịch vụ phụ thuộc.

### 2. Xác định tải nằm ở bước nào

So sánh thời gian tra cứu tài khoản, thời gian verify hash và thời gian còn lại của request. Nếu verify chiếm phần lớn độ trễ, xem số phép xác minh đồng thời, loại thuật toán và profile đang dùng. Nếu verify ổn định nhưng request chậm, kiểm tra database, SSO, cache và rate limiter.

Không suy ra thuật toán băm bị chậm chỉ từ CPU tổng thể. Các worker khác, tác vụ nền hoặc một phụ thuộc bị lỗi cũng có thể làm CPU tăng.

### 3. Phân tích mẫu request

Trong hệ thống log có kiểm soát truy cập, xem xét:

- Một tài khoản có nhận nhiều lần thử trong thời gian ngắn không?
- Nhiều tài khoản có bị thử từ cùng một nhóm nguồn không?
- Có nhiều nguồn khác nhau cùng thử trên một nhóm tài khoản không?
- User agent, mẫu thiết bị, vùng địa lý hoặc thời điểm có bất thường không?
- Tỷ lệ thành công có thay đổi theo nhóm nguồn hoặc nhóm tài khoản không?

Credential stuffing thường tạo ra nhiều lần thử trên nhiều tài khoản và có thể phân tán qua nhiều nguồn. Brute force có thể tập trung vào một tài khoản hoặc một số ít tài khoản. Tuy nhiên, các mẫu này chỉ là tín hiệu điều tra; không nên tự động quy kết người dùng hợp lệ là kẻ tấn công dựa trên một thuộc tính đơn lẻ.

### 4. Đối chiếu với thay đổi gần đây

Kiểm tra thời điểm triển khai, thay đổi cấu hình hash, thay đổi số worker, cập nhật rate limit và các chiến dịch sản phẩm. Nếu lưu lượng không tăng nhưng p95 verify tăng ngay sau khi phát hành, hãy kiểm tra profile hash và môi trường thực thi.

Với chuỗi hash theo định dạng PHC, ứng dụng có thể đọc thuật toán và tham số đã lưu để chọn đúng quy trình xác minh. Khi giám sát, chỉ nên phát hành nhãn profile hoặc phiên bản cấu hình nằm trong danh sách cho phép. Không đưa toàn bộ chuỗi hash vào metric hoặc log.

### 5. Phân loại nguyên nhân và ghi nhận bằng chứng

Ghi lại thời điểm bắt đầu, dịch vụ bị ảnh hưởng, metric liên quan, phiên bản triển khai, mẫu request đã được làm sạch và quyết định ứng phó. Phân loại sơ bộ thành tấn công trực tuyến, lưu lượng hợp lệ, lỗi cấu hình, sự cố phụ thuộc hoặc chưa xác định. Nếu chưa đủ bằng chứng, giữ trạng thái chưa xác định và tiếp tục thu thập dữ liệu.

## Giảm tải mà vẫn bảo vệ xác minh mật khẩu

Khi đã xác nhận tải bất thường, biện pháp ứng phó cần giảm số request đi đến phép xác minh đắt đỏ và giữ cho tài nguyên có giới hạn.

### Áp dụng giới hạn ở nhiều lớp

Có thể kết hợp:

- Giới hạn tốc độ tổng thể tại gateway để bảo vệ dịch vụ.
- Giới hạn theo nguồn hoặc nhóm mạng để giảm burst từ một nguồn.
- Giới hạn theo tài khoản để giảm số lần thử nhắm vào một danh tính.
- Giới hạn số phép verify đồng thời để bảo vệ bộ nhớ và CPU.
- Challenge bổ sung hoặc xác thực đa yếu tố khi tín hiệu rủi ro tăng.

Giới hạn chỉ theo IP có thể bị né bằng botnet hoặc proxy phân tán. Giới hạn cứng theo tài khoản có thể bị lợi dụng để khóa người dùng hợp lệ bằng cách liên tục gửi mật khẩu sai. Nên dùng kết hợp nhiều tín hiệu, tăng độ trễ hoặc yêu cầu challenge theo rủi ro và có cơ chế khôi phục phù hợp.

Rate limit cần được áp dụng trước khi chạy phép hash tốn tài nguyên, nhưng thông báo cho người dùng vẫn phải tránh tiết lộ tài khoản có tồn tại hay không. Nếu hệ thống dùng phép hash giả để giảm rò rỉ thời gian cho tài khoản không tồn tại, hãy tính cả chi phí của phép hash giả vào ngân sách tài nguyên và bảo vệ luồng này bằng giới hạn phù hợp.

### Giới hạn đồng thời và hàng đợi

Đặt giới hạn số phép xác minh chạy đồng thời dựa trên benchmark và ngân sách bộ nhớ thực tế. Ví dụ, nếu một phép verify có thể cần 64 MiB, không nên cho phép hàng trăm phép chạy đồng thời trên một container chỉ có vài GiB bộ nhớ khả dụng. Chừa dung lượng cho runtime, database client, cache và các request khác.

Hàng đợi cần có giới hạn kích thước và thời gian chờ. Khi đã đầy, trả phản hồi tạm thời phù hợp như 429 hoặc 503 kèm Retry-After nếu kiến trúc hỗ trợ. Một hàng đợi vô hạn chỉ chuyển tình trạng quá tải thành độ trễ rất dài và có thể làm hệ thống sụp đổ muộn hơn.

### Bảo vệ cấu hình hash

Không hạ thấp tham số Argon2id, bcrypt, scrypt hoặc PBKDF2 trên toàn hệ thống chỉ để làm giảm CPU trong một sự cố. Việc đó làm giảm chi phí của mỗi lần đoán mật khẩu nếu hash bị đánh cắp. Trước hết hãy kiểm soát lưu lượng, giới hạn đồng thời, xử lý hàng đợi và mở rộng năng lực đã được kiểm chứng.

Nếu phát hiện cấu hình mới làm chi phí verify tăng ngoài dự kiến, xác minh thay đổi và khôi phục về profile đã được phê duyệt theo quy trình vận hành. Mọi thay đổi tham số phải được benchmark, thử tải, triển khai có kiểm soát và theo dõi sau phát hành.

Nếu hệ thống đang nâng cấp hash khi người dùng đăng nhập, hãy theo dõi riêng số phép rehash và tốc độ chuyển đổi. Tránh tạo một đợt rehash nền không giới hạn làm tranh chấp tài nguyên với đăng nhập bình thường. Có thể giới hạn tốc độ tác vụ nền và ưu tiên request xác thực tương tác trong ngân sách tài nguyên đã định.

### Duy trì hành vi xác thực an toàn

Trong sự cố quá tải, không bỏ qua bước verify, không coi lỗi timeout là đăng nhập thành công và không fail open cho endpoint xác thực. Nếu không thể xử lý an toàn, hãy từ chối tạm thời hoặc yêu cầu thử lại sau. Duy trì phản hồi lỗi chung để tránh tiết lộ tài khoản hợp lệ, đồng thời ghi nhận đủ thông tin vận hành để điều tra.

## Ví dụ điều tra: lưu lượng đăng nhập tăng gấp nhiều lần

Giả sử đường cơ sở của dịch vụ là 40 request đăng nhập mỗi giây, khoảng 20% thất bại, p95 verify là 120 ms, CPU ở mức 45% và bộ nhớ ở mức 55%.

Trong một khoảng thời gian ngắn, dashboard ghi nhận:

- Lưu lượng tăng lên 300 request mỗi giây.
- 94% lần xác minh thất bại.
- Nhiều tài khoản khác nhau bị thử trong cùng cửa sổ thời gian.
- Nguồn truy cập phân tán qua nhiều nhóm mạng.
- p95 verify tăng lên 350 ms, CPU gần bão hòa và bộ nhớ tăng nhanh.
- Tỷ lệ đăng nhập thành công không tăng tương ứng.

Tổ hợp tín hiệu này phù hợp với khả năng credential stuffing hoặc một đợt thử mật khẩu tự động. Nhóm vận hành cần kiểm tra mẫu tài khoản, nguồn truy cập, quyết định rate limit và phân bố tải giữa các instance. Nếu xác nhận request đã đi đến bước verify với tần suất lớn, áp dụng giới hạn ở gateway và theo tài khoản, giới hạn số verify đồng thời, rồi theo dõi xem hàng đợi và p95 có giảm hay không.

Một tình huống khác có biểu hiện gần giống nhưng nguyên nhân khác: request rate giữ nguyên, tỷ lệ thành công không đổi, nhưng p95 verify và bộ nhớ tăng ngay sau khi triển khai. Khi đó, cần ưu tiên kiểm tra tham số hash, số worker và giới hạn đồng thời. Tăng rate limit trong trường hợp này có thể làm người dùng bị chặn mà không giải quyết được nguyên nhân cấu hình.

Hai ví dụ cho thấy cần đọc đồng thời lưu lượng, kết quả, thời gian verify và tài nguyên. Một metric đơn lẻ hiếm khi đủ để xác định nguyên nhân.

## Chuẩn bị trước để phản ứng nhanh

Trước khi có sự cố, đội vận hành nên:

1. Định nghĩa SLO cho độ trễ đăng nhập và tỷ lệ lỗi, bao gồm p95 hoặc p99 phù hợp với trải nghiệm người dùng.
2. Benchmark từng profile hash trên đúng loại máy, container limit và runtime dự kiến triển khai.
3. Thử tải với các mức đồng thời khác nhau để xác định giới hạn CPU, bộ nhớ và worker an toàn.
4. Đặt giới hạn cho hàng đợi, số phép verify đồng thời và tốc độ rehash nền.
5. Xây dashboard nối request rate, tỷ lệ thành công/thất bại, thời gian verify, tài nguyên và phụ thuộc.
6. Kiểm tra cảnh báo bằng dữ liệu lịch sử hoặc thử tải có kiểm soát để giảm cảnh báo giả.
7. Diễn tập quy trình giảm tải, khôi phục cấu hình và thông báo cho bộ phận hỗ trợ.
8. Rà soát quyền truy cập log, dữ liệu giả danh hóa và thời hạn lưu trữ.

Mỗi thay đổi thuật toán hoặc tham số hash cần có phiên bản cấu hình được quản lý. Dashboard nên cho thấy phiên bản đang hoạt động và số thao tác theo profile để đội vận hành liên hệ được một thay đổi cấu hình với biến động tài nguyên.

## Danh sách kiểm tra khi nhận cảnh báo

- [ ] Xác định thời điểm bắt đầu, phạm vi instance và người dùng bị ảnh hưởng.
- [ ] So sánh request rate, tỷ lệ thất bại và số tài khoản phân biệt với đường cơ sở.
- [ ] Kiểm tra p95/p99 verify, số phép verify đồng thời, CPU, bộ nhớ và hàng đợi.
- [ ] Phân biệt thời gian chạy hash với thời gian database và dịch vụ phụ thuộc.
- [ ] Kiểm tra mẫu nguồn truy cập, tài khoản và thay đổi triển khai gần thời điểm cảnh báo.
- [ ] Áp dụng giới hạn lưu lượng và giới hạn đồng thời theo chính sách đã phê duyệt.
- [ ] Theo dõi tác động đến đăng nhập hợp lệ và điều chỉnh biện pháp giảm tải.
- [ ] Lưu bằng chứng đã làm sạch, ghi nhận quyết định và cập nhật kết quả sự cố.

## Tự kiểm tra

**1. Vì sao tỷ lệ đăng nhập thất bại tăng có thể làm CPU và bộ nhớ tăng?**

Vì mỗi lần thử vẫn có thể chạy thuật toán xác minh mật khẩu trước khi kết luận mật khẩu sai. Nếu request không bị chặn sớm, nhiều phép verify đồng thời có thể tiêu thụ lượng CPU và bộ nhớ lớn.

**2. Vì sao không nên dùng IP làm nhãn metric cho mọi request?**

IP có độ phân biệt cao và thay đổi liên tục, khiến cardinality tăng nhanh. Điều này có thể làm hệ thống metric tiêu tốn quá nhiều bộ nhớ và khó vận hành. Phân tích theo nguồn cụ thể nên dùng hệ thống log hoặc công cụ phát hiện chuyên dụng với quyền truy cập và thời hạn lưu trữ phù hợp.

**3. Nếu request rate không đổi nhưng p95 verify và bộ nhớ tăng sau triển khai, nên kiểm tra gì trước?**

Kiểm tra thay đổi thuật toán hoặc profile hash, memory cost, time cost, mức song song, số worker và giới hạn đồng thời. Đồng thời xác minh benchmark có phản ánh đúng môi trường triển khai không.

**4. Vì sao không nên giảm chi phí hash ngay khi dịch vụ quá tải?**

Vì chi phí hash thấp hơn làm việc thử mật khẩu ngoại tuyến nhanh hơn nếu dữ liệu hash bị đánh cắp. Nên giảm tải bằng kiểm soát request, giới hạn đồng thời, hàng đợi có giới hạn và khôi phục cấu hình ngoài dự kiến theo quy trình được phê duyệt.

**5. Dashboard đăng nhập có phát hiện trực tiếp việc kẻ tấn công đang dò hash ngoại tuyến không?**

Không. Dò đoán ngoại tuyến diễn ra trên thiết bị của kẻ tấn công và không gửi request đến dịch vụ xác thực. Cần các biện pháp bảo vệ dữ liệu hash và phát hiện truy cập dữ liệu bất thường riêng.


