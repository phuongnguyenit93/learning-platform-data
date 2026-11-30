# Đo rate limit

Rate limit giới hạn số yêu cầu mà một người dùng, địa chỉ mạng hoặc hệ thống có thể gửi trong một khoảng thời gian. Trong luồng đăng nhập, mục tiêu của nó là làm chậm việc thử mật khẩu trực tuyến và bảo vệ tài nguyên dùng để xác minh mật khẩu. Đo rate limit giúp xác nhận rằng giới hạn thực sự được áp dụng đúng, phát hiện trường hợp người dùng hợp lệ bị chặn và nhận biết khi tải xác minh mật khẩu tiến gần khả năng phục vụ.

Rate limit chỉ bảo vệ luồng xác thực trực tuyến. Nếu kẻ tấn công đã lấy được cơ sở dữ liệu chứa hash mật khẩu, họ có thể thử đoán ngoại tuyến mà không đi qua endpoint đăng nhập. Vì vậy, rate limit phải đi cùng thuật toán băm mật khẩu phù hợp, salt riêng cho từng mật khẩu, tham số chi phí được hiệu chỉnh và quy trình nâng cấp hash.

## 1. Xác định điều cần giới hạn

Một yêu cầu đăng nhập và một lần xác minh mật khẩu là hai đại lượng khác nhau. Một request có thể bị từ chối trước khi hệ thống tra cứu tài khoản hoặc chạy hàm password verification. Đây là điểm quan trọng: phép băm như Argon2id, bcrypt, scrypt hoặc PBKDF2 tiêu tốn CPU và có thể cả bộ nhớ. Nếu mọi request đều chạy phép băm trước khi kiểm tra giới hạn, rate limit sẽ không bảo vệ được phần tài nguyên đắt nhất.

Một chính sách thường kết hợp nhiều phạm vi:

- **Theo tài khoản:** giới hạn các lần xác thực thất bại cho cùng một định danh đăng nhập. Khóa giới hạn cần được tạo từ định danh đã chuẩn hóa; có thể dùng HMAC với khóa bí mật của dịch vụ để tránh lưu email hoặc tên đăng nhập thô trong kho đếm.
- **Theo nguồn gửi:** giới hạn số request từ một IP hoặc một dải mạng trong thời gian ngắn. Phạm vi này giúp chặn một nguồn gửi quá nhiều yêu cầu, nhưng cần tính đến NAT, mạng công ty và mạng di động nơi nhiều người dùng chung IP.
- **Theo thiết bị hoặc phiên:** bổ sung tín hiệu khi hệ thống có định danh thiết bị đáng tin cậy. Không nên xem cookie hoặc dấu vân tay thiết bị là bằng chứng danh tính tuyệt đối.
- **Theo toàn dịch vụ:** giới hạn tổng số phép xác minh đang chạy hoặc số request được phép đi vào hàng đợi. Lớp này bảo vệ CPU, bộ nhớ và các worker khi lưu lượng tăng đột biến hoặc phân tán qua nhiều IP.

Không nên chỉ khóa cứng tài khoản sau một số lần nhập sai. Kẻ tấn công có thể cố tình nhập sai mật khẩu để khóa tài khoản của người khác. Kết hợp giới hạn theo tài khoản với giới hạn theo nguồn gửi, trì hoãn tăng dần hoặc bước xác minh bổ sung sẽ giảm rủi ro này. Chính sách cụ thể cần cân bằng giữa bảo vệ hệ thống và khả năng đăng nhập của người dùng hợp lệ.

## 2. Chọn cách tính giới hạn

Trước khi đo, cần ghi rõ các thành phần của chính sách: phạm vi áp dụng, số lượng tối đa, khoảng thời gian, cách xử lý request vượt ngưỡng và thời điểm bộ đếm được làm mới.

| Cơ chế | Cách hoạt động | Điểm cần đo |
|---|---|---|
| Fixed window | Đếm request trong các cửa sổ cố định, chẳng hạn từng phút | Có thể cho phép một cụm request ở cuối cửa sổ và một cụm khác ngay đầu cửa sổ kế tiếp |
| Sliding window | Tính số request trong khoảng thời gian trượt tính từ thời điểm hiện tại | Đo độ chính xác ở ranh giới thời gian và chi phí lưu bộ đếm |
| Token bucket | Token được nạp lại theo tốc độ cấu hình; mỗi request tiêu thụ token | Đo tốc độ duy trì, dung lượng burst và thời gian hồi phục sau burst |

Ví dụ, một chính sách minh họa có thể cho phép tối đa 5 lần xác thực thất bại cho một tài khoản trong 10 phút, đồng thời giới hạn request theo IP và giới hạn số phép xác minh mật khẩu chạy đồng thời. Các con số này chỉ để minh họa cách kiểm thử; ngưỡng triển khai phải được chọn từ dữ liệu tải thực tế và yêu cầu sản phẩm.

Khi request vượt giới hạn, dịch vụ thường trả HTTP `429 Too Many Requests` và có thể kèm `Retry-After` để chỉ thời điểm được thử lại. Nội dung phản hồi đăng nhập cần tránh tiết lộ tài khoản có tồn tại hay không. Hệ thống cũng cần tin cậy đúng proxy biên khi xác định IP; không lấy trực tiếp `X-Forwarded-For` từ client tùy ý, vì client có thể giả mạo header này để né giới hạn.

## 3. Thu thập số liệu có ích

Ghi nhận quyết định của rate limiter tại thời điểm nó cho phép hoặc từ chối request, trước khi chạy password hash verification. Tối thiểu nên có các số liệu sau:

| Số liệu | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tổng request đăng nhập | Lưu lượng đi vào endpoint | Làm mẫu số để tính tỷ lệ bị giới hạn |
| Request được cho phép và bị giới hạn | Kết quả quyết định của limiter | Kiểm tra ngưỡng có được áp dụng và phát hiện đột biến |
| Số lần xác minh mật khẩu thực sự chạy | Khối lượng công việc KDF đã thực hiện | Xác nhận request bị chặn không tiêu tốn tài nguyên băm |
| Thời gian xác minh mật khẩu p50, p95, p99 | Phân bố thời gian của hàm verify | Phát hiện độ trễ tăng do tham số KDF, tải CPU hoặc bộ nhớ |
| Số phép xác minh đang chạy và độ dài hàng đợi | Mức sử dụng năng lực xử lý | Phát hiện nguy cơ bão hòa worker |
| Đăng nhập thành công, thất bại và bị giới hạn | Ảnh hưởng tới người dùng và tín hiệu bất thường | Theo dõi cả hiệu quả bảo vệ lẫn tác động tới đăng nhập hợp lệ |
| `Retry-After` và thời gian tới khi được thử lại | Thời gian người dùng phải chờ | Kiểm tra hành vi phục hồi sau khi chạm ngưỡng |

Từ các số liệu này, có thể tính một số chỉ số vận hành:

\[
\text{Tỷ lệ bị giới hạn} = \frac{\text{Request bị giới hạn}}{\text{Tổng request đăng nhập}} \times 100\%
\]

\[
\text{Tỷ lệ request chạy KDF} = \frac{\text{Số lần verify mật khẩu}}{\text{Tổng request đăng nhập}} \times 100\%
\]

\[
\text{Độ trễ thực thi giới hạn} = t_{\text{request đầu tiên bị chặn}} - t_{\text{thời điểm chạm ngưỡng}}
\]

Độ trễ thực thi giới hạn nên gần bằng không theo độ phân giải của hệ thống đo. Nếu request thứ N+1 vẫn được cho phép sau khi N request đã chạm ngưỡng, hãy kiểm tra cách tính cửa sổ, tính nguyên tử của bộ đếm và việc đồng bộ trạng thái giữa các instance.

Không đưa mật khẩu, hash mật khẩu, token phiên, email, tên đăng nhập hoặc IP thô vào nhãn metric. Nhãn có giá trị thay đổi liên tục như `user_id` sẽ làm tăng cardinality và có thể gây quá tải hệ thống giám sát. Dùng nhãn có tập giá trị nhỏ như `scope`, `decision`, `policy` và `reason`; nếu cần điều tra một sự kiện cụ thể, dùng log có kiểm soát quyền truy cập, thời hạn lưu và quy tắc che dữ liệu phù hợp.

## 4. Quy trình đo trong môi trường kiểm thử

Thực hiện phép đo trên staging hoặc môi trường kiểm thử được cho phép, với tài khoản và dữ liệu thử nghiệm. Không tạo tải dò mật khẩu trên tài khoản người dùng thật.

1. **Ghi lại cấu hình:** lưu phạm vi giới hạn, ngưỡng, cửa sổ, thuật toán đếm, quy tắc làm mới và phản hồi khi vượt ngưỡng. Ghi riêng cấu hình KDF như thuật toán, memory cost, time cost và parallelism để đối chiếu với thời gian verify.
2. **Đo đường cơ sở:** gửi lượng request thấp, tương tự lưu lượng hợp lệ dự kiến. Ghi thông lượng, độ trễ endpoint, độ trễ verify, CPU, bộ nhớ và số phép verify đồng thời.
3. **Kiểm tra ranh giới:** gửi đúng số request trong ngưỡng rồi gửi thêm một request. Xác nhận số request được cho phép, request bị chặn, mã phản hồi và `Retry-After` đúng với chính sách.
4. **Kiểm tra thời gian hồi phục:** chờ qua thời gian cửa sổ hoặc thời gian nạp lại token rồi gửi lại. Xác nhận limiter mở lại đúng lúc, không giữ trạng thái chặn lâu hơn cấu hình.
5. **Kiểm tra nhiều chiều:** thử nhiều IP trên cùng tài khoản, nhiều tài khoản từ cùng IP và nhiều request đồng thời tới các instance khác nhau. Việc này phát hiện giới hạn chỉ hoạt động cục bộ trên một máy hoặc bị né bằng cách phân tán nguồn gửi.
6. **Kiểm tra tải KDF:** tạo tải kiểm thử có kiểm soát để quan sát số phép verify đang chạy, hàng đợi, p95/p99, CPU và bộ nhớ. Xác nhận giới hạn tổng thể hoặc semaphore ngăn số phép băm vượt năng lực đã định.
7. **Kiểm tra tình huống lỗi:** mô phỏng kho đếm không khả dụng, timeout hoặc lỗi kết nối. Xác nhận hành vi fail-open/fail-closed đúng quyết định thiết kế và có cảnh báo vận hành.
8. **Đối chiếu và lưu kết quả:** so sánh số request gửi đi với số được cho phép, bị chặn và số lần verify thực tế. Lưu cấu hình, thời điểm chạy, kết quả và phiên bản dịch vụ để lần đo sau có thể so sánh.

Ma trận kiểm thử mẫu:

| Tình huống | Kết quả mong đợi |
|---|---|
| Request hợp lệ dưới ngưỡng | Được xử lý; độ trễ nằm trong đường cơ sở |
| Request thứ N+1 sau khi đã dùng hết N lượt | Bị chặn theo chính sách; không chạy KDF nếu limiter đặt trước bước verify |
| Gửi lại sau khi cửa sổ hết hạn | Được đánh giá theo bộ đếm mới hoặc token đã nạp lại |
| Nhiều IP cùng thử một tài khoản | Giới hạn theo tài khoản vẫn có hiệu lực |
| Một IP thử nhiều tài khoản | Giới hạn theo IP vẫn có hiệu lực |
| Request đồng thời đi qua nhiều instance | Không vượt ngưỡng do cập nhật bộ đếm thiếu tính nguyên tử |
| Nhiều request hợp lệ cùng dùng chung NAT | Theo dõi tỷ lệ chặn nhầm và tác động tới nhóm người dùng |
| Kho đếm bị lỗi | Hành vi đúng với chính sách dự phòng; lỗi được ghi nhận và cảnh báo |

## 5. Đọc kết quả và điều chỉnh

Tỷ lệ bị giới hạn tăng đột ngột có thể báo hiệu một đợt thử mật khẩu, nhưng cũng có thể xuất phát từ một đợt đăng nhập tập trung, thay đổi mạng của người dùng hoặc cấu hình quá chặt. Đối chiếu số liệu theo thời gian với tỷ lệ đăng nhập thành công, nguồn gửi, độ trễ và phản hồi từ bộ phận hỗ trợ trước khi thay đổi ngưỡng.

Một vài dấu hiệu thường gặp:

- **Tỷ lệ bị giới hạn thấp nhưng hàng đợi KDF tăng:** limiter có thể chưa bao phủ đủ phạm vi, chỉ đếm theo IP hoặc kiểm tra quá muộn. Kiểm tra giới hạn theo tài khoản, giới hạn tổng thể và vị trí limiter so với bước verify.
- **Tỷ lệ bị giới hạn cao cùng tỷ lệ đăng nhập thành công giảm:** có thể có người dùng hợp lệ bị chặn. Kiểm tra nhóm dùng chung NAT, cửa sổ quá ngắn, ngưỡng quá thấp và cách làm mới bộ đếm.
- **CPU hoặc bộ nhớ tăng dù nhiều request đã bị chặn:** kiểm tra xem request bị từ chối có chạy KDF trước đó không, có đường đăng nhập phụ bỏ qua limiter không, và số phép verify đồng thời có được giới hạn không.
- **Một instance chặn đúng nhưng toàn cụm vượt ngưỡng:** bộ đếm có thể nằm trong bộ nhớ cục bộ hoặc thao tác đọc-cập nhật không nguyên tử. Dùng kho trạng thái dùng chung và thao tác cập nhật nguyên tử phù hợp với cơ chế cửa sổ.
- **Người dùng bị chặn lâu hơn dự kiến:** kiểm tra TTL, đồng hồ hệ thống, cách làm tròn thời gian và logic tính `Retry-After`.

Không điều chỉnh tham số Argon2id, bcrypt, scrypt hoặc PBKDF2 chỉ để làm đẹp số liệu rate limit. Hai phép đo phục vụ hai mục tiêu khác nhau: rate limit kiểm soát tốc độ request; benchmark KDF xác định chi phí xác minh mật khẩu và năng lực máy chủ. Khi thay đổi tham số KDF, cần benchmark lại trên phần cứng triển khai và xem xét số phép verify đồng thời để tránh làm tăng độ trễ hoặc cạn bộ nhớ.

## 6. Ví dụ đọc một kết quả đo

Giả sử môi trường staging cấu hình giới hạn minh họa là 5 lần xác thực thất bại trong 10 phút cho mỗi tài khoản. Bộ kiểm thử gửi 6 lần đăng nhập sai trong cùng cửa sổ. Kết quả ghi nhận 5 request được limiter cho phép, request thứ sáu nhận `429`, và bộ đếm số lần gọi hàm verify tăng đúng 5.

Kết quả này cho thấy giới hạn theo tài khoản đang được áp dụng trước bước xác minh mật khẩu trong tình huống đơn giản. Tuy nhiên, chưa thể kết luận hệ thống chống được tấn công phân tán. Cần tiếp tục thử cùng tài khoản từ nhiều IP, nhiều tài khoản từ một IP, request đồng thời trên nhiều instance và tải tổng thể lên worker KDF. Cũng cần kiểm tra người dùng hợp lệ dùng chung NAT có bị chặn nhầm hay không.

Một luồng xử lý minh họa:

```text
Nhận request đăng nhập
        |
        v
Chuẩn hóa định danh và xác định IP từ proxy đáng tin cậy
        |
        v
Kiểm tra giới hạn theo tài khoản, nguồn gửi và toàn dịch vụ
        |
        +---- Vượt ngưỡng ----> Ghi metric/log an toàn -> Trả 429
        |
        v
Kiểm tra năng lực worker KDF
        |
        v
Tra cứu thông tin xác thực và chạy password hash verification
        |
        v
Ghi nhận thành công/thất bại, thời gian xử lý và cập nhật bộ đếm
```

Trong triển khai thực tế, cần bảo đảm nhánh tài khoản không tồn tại cũng có phản hồi phù hợp để tránh dò tìm tài khoản; đồng thời tránh để request bị giới hạn tiêu thụ tài nguyên KDF. Các thao tác tăng bộ đếm dùng chung phải an toàn khi có nhiều request đồng thời. Cấu hình dự phòng khi kho đếm gặp sự cố phải được quyết định rõ, đo được và có cảnh báo.

## 7. Tiêu chí hoàn tất phép đo

Một lần đo có thể xem là đạt khi nhóm vận hành chứng minh được các điểm sau:

- Ngưỡng và phạm vi giới hạn được ghi lại, có chủ sở hữu và lý do lựa chọn.
- Request vượt ngưỡng bị chặn đúng thời điểm; phản hồi và thời gian thử lại phù hợp chính sách.
- Request bị chặn không chạy password hash verification nếu limiter được thiết kế để bảo vệ bước này.
- Bộ đếm vẫn chính xác khi request đồng thời và khi lưu lượng đi qua nhiều instance.
- Số liệu thể hiện được tỷ lệ bị chặn, độ trễ xác minh, số phép verify đồng thời và tác động tới đăng nhập hợp lệ.
- Log và metric không làm lộ mật khẩu, hash, token hoặc định danh cá nhân dưới dạng nhãn có cardinality cao.
- Có kiểm thử cho kho đếm lỗi, cảnh báo phù hợp và quy trình điều chỉnh ngưỡng dựa trên dữ liệu.

Đo rate limit là hoạt động lặp lại sau khi thay đổi lưu lượng, hạ tầng, chính sách đăng nhập hoặc tham số KDF. Theo dõi cả hiệu quả chặn request bất thường và tỷ lệ người dùng hợp lệ bị ảnh hưởng giúp hệ thống duy trì khả năng chống thử mật khẩu trực tuyến mà vẫn phục vụ đăng nhập ổn định.
