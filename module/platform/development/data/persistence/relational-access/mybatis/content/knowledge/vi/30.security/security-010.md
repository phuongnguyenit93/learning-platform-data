# Quản lý thông tin kết nối và mã hóa đường truyền

MyBatis sử dụng kết nối JDBC do `DataSource` cung cấp. Vì vậy, tên đăng nhập, mật khẩu, địa chỉ database và cấu hình TLS cần được quản lý ở ranh giới tạo kết nối, thay vì đặt rải rác trong mapper hoặc SQL.

Một kết nối được bảo vệ cần đồng thời trả lời hai câu hỏi: ứng dụng lấy thông tin xác thực từ đâu và làm cách nào biết mình đang nói chuyện với đúng máy chủ qua một đường truyền được bảo vệ. Chỉ giữ mật khẩu ngoài mã nguồn hoặc chỉ bật một cờ có tên `ssl` chưa đủ để kết luận cả hai yêu cầu đã được đáp ứng.

## 1. Xác định nơi chịu trách nhiệm

```text
Nguồn bí mật và cấu hình triển khai
                |
                v
      DataSource / connection pool
                |
                v
            JDBC driver
                |
                | TLS và xác thực database
                v
          Database hoặc proxy
                ^
                |
        Kết nối được MyBatis sử dụng
```

Trong ứng dụng Spring Boot, datasource thường được cấu hình ở tầng ứng dụng và cấp cho MyBatis. Không nên tạo thêm một pool riêng trong cấu hình MyBatis chỉ để truyền lại cùng bộ thông tin kết nối.

Với MyBatis độc lập, `Environment` và datasource là nơi liên quan. Mapper XML chỉ nên chứa logic SQL và ánh xạ; không chứa mật khẩu, private key hoặc thông tin xác thực của một kết nối riêng.

## 2. Phân loại thông tin kết nối

| Thông tin | Cách nhìn nhận |
|---|---|
| Mật khẩu database | Bí mật xác thực |
| Token truy cập ngắn hạn | Bí mật có thời hạn và vòng đời làm mới |
| Private key phía client | Bí mật cần kiểm soát quyền đọc và sử dụng |
| Trust bundle hoặc CA certificate | Thường không cần giữ bí mật như private key nhưng phải bảo vệ tính toàn vẹn |
| JDBC URL | Có thể chứa topology, tên database và cả bí mật nếu cấu hình sai |
| Username | Có thể là thông tin vận hành nhạy cảm, không nên công bố tùy ý |
| Tên host, schema | Không tự là mật khẩu nhưng có thể tiết lộ cấu trúc hệ thống |

Không coi toàn bộ URL là một giá trị được phép log. Một số cấu hình đặt username, password, token hoặc tham số bảo mật trong query string của URL. Khi đó một thông báo lỗi tưởng chỉ chứa “địa chỉ kết nối” có thể làm lộ bí mật.

## 3. Không lưu mật khẩu thật trong mã nguồn

Ví dụ cần tránh:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.example.internal:5432/app
    username: app_runtime
    password: REAL_PASSWORD_HERE
```

Chuỗi minh họa không phải mật khẩu thật, nhưng cách tổ chức trên dễ dẫn đến việc commit thông tin xác thực, sao chép vào image, artifact hoặc chia sẻ qua bản chụp cấu hình.

Nguồn bí mật có thể là:

- Secret manager của nền tảng triển khai.
- Một file được mount với quyền đọc giới hạn.
- Cơ chế định danh workload hoặc token của nhà cung cấp database.
- Biến môi trường được hệ thống triển khai cấp trong phạm vi phù hợp.

Lựa chọn phụ thuộc môi trường. Biến môi trường là một cách đưa bí mật vào tiến trình, không phải một cơ chế mã hóa bí mật; nó vẫn có thể xuất hiện trong công cụ quản trị, dump hoặc script chẩn đoán nếu không kiểm soát.

Tương tự, đổi mật khẩu thành Base64 hoặc một chuỗi “mã hóa” với khóa giải mã nằm ngay cạnh cấu hình không tạo ra ranh giới bảo vệ đáng tin cậy.

## 4. Cấu hình thiếu bí mật nên thất bại rõ ràng

Không nên dùng một mật khẩu dự phòng như:

```text
Nếu không có APP_DB_PASSWORD thì dùng mật khẩu mặc định.
```

Điều đó dễ làm môi trường mới vô tình sử dụng một tài khoản hoặc bí mật không đúng dự kiến. Với ứng dụng cần database, thiếu cấu hình bắt buộc nên làm khởi tạo datasource thất bại theo cách có thể chẩn đoán mà không xuất giá trị bí mật.

Các thông tin có thể ghi nhận an toàn hơn gồm:

```text
component=database
reason=missing_required_credential
configurationKey=APP_DB_PASSWORD
```

Không ghi giá trị của key đó, không dump toàn bộ environment và không in toàn bộ object cấu hình datasource khi khởi động thất bại.

## 5. TLS cần bảo vệ cả đường truyền và danh tính máy chủ

Các yêu cầu cốt lõi gồm:

1. Dữ liệu được mã hóa trên chặng kết nối cần bảo vệ.
2. Chứng chỉ máy chủ được kiểm tra với nguồn tin cậy đã cấu hình.
3. Tên máy chủ kết nối khớp danh tính trong chứng chỉ.
4. Khi một yêu cầu không đạt, kết nối bị từ chối theo chính sách, không tự hạ xuống kết nối không được bảo vệ.

Mã hóa nhưng không xác minh danh tính máy chủ có thể khiến ứng dụng thiết lập một kênh mã hóa tới một đầu cuối không mong muốn. Vì vậy, cần kiểm tra chính xác chế độ xác minh của driver.

Tên option như `ssl`, `sslmode`, `sslMode`, `encrypt` hoặc thuộc tính trust không có ý nghĩa giống nhau giữa mọi JDBC driver. Phải đối chiếu với đúng driver và phiên bản đang sử dụng, thay vì sao chép một bộ tham số của database khác.

## 6. Ví dụ Spring Boot với PostgreSQL JDBC

Ví dụ sau minh họa một datasource dùng PostgreSQL JDBC, yêu cầu chế độ `verify-full` và cung cấp CA certificate qua một đường dẫn được triển khai cấp:

```yaml
spring:
  datasource:
    url: "jdbc:postgresql://${APP_DB_HOST}:${APP_DB_PORT:5432}/${APP_DB_NAME}"
    username: ${APP_DB_USERNAME}
    password: ${APP_DB_PASSWORD}
    hikari:
      data-source-properties:
        sslmode: verify-full
        sslrootcert: ${APP_DB_CA_CERT_PATH}
```

Các placeholder trong đoạn này thuộc cơ chế cấu hình Spring, không phải `${...}` dùng để chèn văn bản vào SQL MyBatis.

Các giả định cần kiểm tra khi áp dụng:

- Ứng dụng thực sự dùng Hikari và datasource được cấu hình từ nhóm property này.
- PostgreSQL JDBC driver nhận được các thuộc tính `sslmode` và `sslrootcert` như dự kiến.
- File CA tồn tại trong môi trường chạy, có quyền đọc phù hợp và không bị thay đổi trái phép.
- Host trong URL khớp với danh tính được cấp trong chứng chỉ.
- Database hoặc proxy hỗ trợ TLS theo chính sách của hệ thống.

Không đồng thời đặt cùng một tùy chọn TLS ở URL và một nhóm driver properties khác với các giá trị mâu thuẫn. Quy tắc ưu tiên phụ thuộc driver/cách cấu hình và dễ khiến người đọc nhầm chế độ thực tế. Giữ một nguồn cấu hình rõ, đồng thời kiểm soát URL không chứa tham số làm hạ yêu cầu bảo mật.

Đây là ví dụ cho PostgreSQL JDBC. Không đổi tiền tố URL sang một database khác rồi giữ nguyên các thuộc tính và cho rằng có cùng hành vi.

## 7. Không dùng tùy chọn bỏ xác minh làm cách sửa lỗi chứng chỉ

Khi kết nối TLS thất bại, những nguyên nhân thường cần kiểm tra gồm:

- CA cần thiết chưa có trong nguồn tin cậy.
- Chuỗi chứng chỉ máy chủ không đầy đủ.
- Chứng chỉ hết hạn hoặc chưa có hiệu lực.
- Tên host không khớp với chứng chỉ.
- Ứng dụng đang kết nối nhầm endpoint hoặc proxy.
- Driver đang dùng một nguồn trust khác với nơi quản trị viên vừa cập nhật.

Cách sửa cần xử lý nguyên nhân tương ứng. Không chuyển sang chế độ chấp nhận mọi chứng chỉ hoặc bỏ kiểm tra hostname chỉ để kết nối thành công.

Với PostgreSQL JDBC, cần phân biệt một chế độ chỉ yêu cầu đường truyền TLS với chế độ có kiểm tra đầy đủ như `verify-full`; không coi chúng là hợp đồng tương đương. Với driver khác, tìm chế độ xác minh danh tính tương ứng theo tài liệu của nó.

Cũng không suy ra rằng cài CA vào Java truststore sẽ có tác dụng với mọi cấu hình driver. Một driver hoặc chế độ TLS có thể dùng file CA hay trust store riêng. Nguồn trust thực tế phải được xác định rõ.

## 8. Tên host, IP và endpoint phải nhất quán

Nếu chứng chỉ được cấp cho một tên DNS, đổi URL sang địa chỉ IP để “dễ kết nối” có thể khiến xác minh danh tính thất bại, trừ khi chứng chỉ cũng có danh tính IP phù hợp.

Trong các môi trường có load balancer hoặc proxy:

```text
Ứng dụng -- TLS chặng 1 --> Proxy -- TLS chặng 2 --> Database
```

Cần xác định bên nào kết thúc TLS và từng chặng có yêu cầu gì. TLS từ ứng dụng đến proxy không tự chứng minh chặng proxy đến database cũng được mã hóa và xác minh theo cùng chính sách.

Mạng riêng, VPN hoặc vị trí cùng trung tâm dữ liệu có thể là những lớp bảo vệ khác, nhưng không thay cho việc xác định rõ trạng thái TLS của kết nối database mà ứng dụng thực sự dùng.

## 9. Xác thực client bằng certificate khi hệ thống yêu cầu

Một số môi trường dùng chứng chỉ client hoặc mTLS thay cho, hoặc kết hợp với, mật khẩu. Khi đó cần quản lý thêm:

- Certificate client và thời hạn của nó.
- Private key tương ứng.
- Quyền truy cập file hoặc cơ chế sử dụng key.
- Ánh xạ danh tính certificate sang tài khoản database.
- Thu hồi và thay mới khi cần.

Private key không được đặt trong repository hoặc log. Nếu key được mount vào container hoặc máy chạy ứng dụng, giới hạn đối tượng có thể đọc và sao chép nó.

Tên property, định dạng key và yêu cầu password của key phụ thuộc driver. Không xem cấu hình mTLS như việc thêm một dòng chung dùng cho mọi datasource.

## 10. Tài khoản ứng dụng không nên là tài khoản quản trị

Thông tin xác thực được bảo vệ tốt vẫn có thể gây hậu quả lớn nếu tài khoản có quyền vượt nhu cầu.

Tách các vai trò khi phù hợp:

| Vai trò | Phạm vi điển hình |
|---|---|
| Ứng dụng runtime | Đọc/ghi dữ liệu theo nhu cầu của ứng dụng |
| Migration | Quyền thay đổi schema được cấp theo quy trình triển khai |
| Báo cáo chỉ đọc | Truy cập các bảng/view cần thiết |
| Generator hoặc công cụ phát triển | Quyền metadata và phạm vi schema phù hợp |

Không dùng chung tài khoản quản trị cho web application, tác vụ migration và công cụ sinh mã chỉ để giảm số cấu hình.

Một transaction được đánh dấu `readOnly` ở Spring không tự biến tài khoản database thành tài khoản chỉ đọc. Nếu cần ranh giới quyền ở database, phải cấu hình role và quyền phù hợp.

## 11. Connection pool làm thay đổi cách rotation hoạt động

Pool thường giữ các kết nối vật lý để tái sử dụng. Mật khẩu hoặc token thường tham gia khi tạo kết nối mới, không phải mỗi lần mapper được gọi.

Vì vậy, khi đổi bí mật:

- Kết nối đang mở có thể tiếp tục hoạt động theo hành vi của database.
- Kết nối mới có thể thất bại nếu ứng dụng vẫn dùng bí mật cũ.
- Chỉ sửa một biến môi trường bên ngoài không bảo đảm datasource đang chạy tự đọc lại nó.
- Thay file certificate không bảo đảm mọi connection đã mở thực hiện lại handshake.

Cần dùng cơ chế làm mới mà datasource/nền tảng thực sự hỗ trợ, hoặc thay datasource/rolling restart theo kế hoạch. Không mặc định rằng một setter, một file mount hoặc một lần refresh cấu hình sẽ làm toàn bộ pool thay đổi đúng cùng lúc.

## 12. Một trình tự rotation thông tin xác thực

Một workflow có thể gồm:

1. Chuẩn bị credential hoặc danh tính mới theo cơ chế database hỗ trợ.
2. Cấp quyền đúng và kiểm tra khả năng kết nối bằng cấu hình mới.
3. Cập nhật nguồn bí mật của ứng dụng.
4. Làm mới dần các instance hoặc datasource bằng cơ chế đã được kiểm thử.
5. Xác nhận các kết nối mới và các luồng nghiệp vụ chính hoạt động.
6. Xác nhận tác vụ nền, công cụ vận hành và các consumer liên quan đã chuyển.
7. Thu hồi credential cũ theo kế hoạch.

Tùy database, có thể dùng hai tài khoản hoặc cơ chế cho phép chuyển tiếp bí mật mà không ngắt toàn bộ hệ thống. Không giả định đổi password tự đóng mọi session cũ hoặc tự cung cấp một khoảng chồng lấp an toàn.

Nếu dùng token ngắn hạn, cần hiểu thời điểm driver/pool cần token mới và cách cấp lại trước khi mở kết nối. Không đặt một token vào cấu hình cố định rồi coi nó là mật khẩu dài hạn.

## 13. Rotation CA hoặc certificate cần có giai đoạn tương thích

Thay certificate máy chủ có thể làm mọi kết nối mới thất bại nếu ứng dụng chưa tin CA mới.

Một cách chuyển tiếp thường cần:

```text
Ứng dụng tin bộ CA phù hợp cho giai đoạn chuyển tiếp
                    |
                    v
Máy chủ hoặc proxy chuyển sang certificate mới
                    |
                    v
Xác nhận các client đều kết nối được bằng cấu hình mới
                    |
                    v
Loại bỏ nguồn tin cậy cũ theo kế hoạch
```

Các chi tiết phải theo chính sách PKI và nền tảng cụ thể. Không bỏ kiểm tra chứng chỉ trong thời gian rotation để “tránh lỗi tạm thời”.

Cần kiểm kê cả client ít xuất hiện: job định kỳ, ứng dụng phụ trợ, công cụ migration và môi trường khôi phục. Một ứng dụng web đã chuyển thành công không chứng minh toàn bộ hệ thống đã sẵn sàng bỏ CA cũ.

## 14. Kiểm chứng TLS trên kết nối thực tế

Kiểm tra cấu hình là cần thiết nhưng chưa đủ. Nên xác nhận một connection được lấy từ chính datasource ứng dụng đang dùng.

Với PostgreSQL và quyền phù hợp, có thể xem thông tin TLS của session hiện tại qua truy vấn như:

```sql
SELECT ssl, version, cipher
FROM pg_stat_ssl
WHERE pid = pg_backend_pid()
```

Truy vấn phải chạy trên cùng connection cần quan sát. Một công cụ quản trị kết nối TLS không chứng minh datasource ứng dụng cũng dùng TLS.

Kết quả cho biết trạng thái và thông tin đường truyền của session đó; nó không tự chứng minh client đã kiểm tra hostname hoặc dùng đúng nguồn trust. Muốn kiểm chứng chính sách xác minh, cần thêm các kiểm thử thất bại có chủ đích trong môi trường kiểm thử.

Nếu database hoặc dịch vụ quản lý cung cấp cơ chế quan sát khác, dùng cơ chế tương ứng và phân biệt rõ điều nó chứng minh với điều nó không quan sát được ở phía client.

## 15. Kiểm thử kết nối phải có các ca bị từ chối

Một bộ kiểm thử cấu hình có ý nghĩa gồm:

| Tình huống | Kỳ vọng |
|---|---|
| Certificate hợp lệ, đúng host và CA | Kết nối thành công |
| CA không được tin cậy | Kết nối bị từ chối |
| Host không khớp certificate | Kết nối bị từ chối |
| Certificate hết hạn theo chính sách kiểm tra | Kết nối bị từ chối |
| Endpoint không đáp ứng TLS bắt buộc | Kết nối bị từ chối |
| Credential sai | Kết nối thất bại, đầu ra không lộ credential |
| Thiếu nguồn bí mật | Khởi tạo thất bại theo hợp đồng |
| Sau rotation | Kết nối mới và thao tác mapper hoạt động |

Các thử nghiệm certificate sai cần thực hiện trong môi trường kiểm thử có kiểm soát. Không sửa endpoint vận hành để tạo một tình huống lỗi.

Không coi kiểm thử “kết nối được” là đủ. Một cấu hình bỏ mọi xác minh cũng có thể vượt qua ca thành công nhưng thất bại hoàn toàn về mục tiêu xác thực máy chủ.

## 16. Log, exception và công cụ chẩn đoán cũng thuộc đường đi của bí mật

Các nơi dễ vô tình xuất thông tin gồm:

- Log khởi tạo datasource hoặc pool ở mức chi tiết.
- Exception chứa JDBC URL hay driver properties.
- Endpoint hiển thị cấu hình hoặc môi trường.
- Heap dump, support bundle hoặc bản chụp tiến trình.
- Script triển khai in toàn bộ biến môi trường.
- Pipeline build ghi lệnh có credential vào log.

Nên chọn đầu ra theo danh sách trường được phép, chẳng hạn loại driver, nhãn datasource cố định và mã lỗi phân loại. Không serialize toàn bộ cấu hình rồi chỉ che một property có tên `password`; token hoặc secret có thể nằm ở nơi khác.

Đường phản hồi cho client không nên trả nguyên stack trace, URL, username hay thông tin certificate nội bộ. Hệ thống vận hành có thể giữ chi tiết cần thiết trong phạm vi truy cập phù hợp, nhưng vẫn phải tránh lưu bí mật.

## 17. TLS không thay thế chính sách dữ liệu và truy vấn

Kênh truyền được bảo vệ không tự làm các việc sau:

- Ngăn SQL injection nếu ứng dụng ghép dữ liệu vào `${...}`.
- Kiểm tra người gọi có quyền đọc bản ghi.
- Che tham số nhạy cảm trong log MyBatis hoặc JDBC.
- Mã hóa mọi bản sao dữ liệu trên đĩa, backup hoặc file xuất.
- Hạn chế quyền quá rộng của tài khoản database.

Các lớp này cần được thiết kế phù hợp với yêu cầu của ứng dụng. Với MyBatis, tiếp tục dùng binding cho giá trị, giữ phạm vi truy vấn rõ và chỉ quan sát metadata cần thiết.

## 18. Đừng nhầm timeout với cấu hình bảo mật đường truyền

Khi kết nối lỗi, cần phân biệt:

| Loại timeout | Phạm vi điển hình |
|---|---|
| Chờ lấy connection từ pool | Pool chưa cung cấp được connection trong thời gian cho phép |
| Kết nối của driver | Thiết lập kết nối mạng và các bước liên quan theo driver |
| Socket/read timeout | Chờ dữ liệu trên kết nối |
| Query/statement timeout | Giới hạn thời gian thực thi hoặc chờ của statement theo cơ chế cụ thể |

Tăng timeout không sửa được CA không tin cậy hoặc hostname không khớp. Tắt xác minh TLS để làm health check xanh cũng không xử lý đúng một lỗi cấu hình chứng chỉ.

Khi chẩn đoán, phân loại lỗi kết nối, TLS, xác thực, pool và SQL trước, rồi sửa đúng lớp. Không đưa mật khẩu vào log để chứng minh nó đã được nạp.

## 19. Bộ quy tắc áp dụng cho một ứng dụng MyBatis

- Datasource có một nguồn cấu hình rõ và được MyBatis sử dụng nhất quán.
- Bí mật không nằm trong mã nguồn, artifact hoặc URL được ghi log.
- Thiếu cấu hình bắt buộc không tự chuyển sang credential mặc định.
- Driver được cấu hình để yêu cầu TLS và xác minh danh tính máy chủ theo chính sách.
- Nguồn trust, certificate và host được quản lý có chủ đích.
- Không bỏ kiểm tra chứng chỉ khi gặp lỗi triển khai.
- Tài khoản runtime có quyền phù hợp với chức năng ứng dụng.
- Rotation xét cả bí mật, certificate, connection pool và các client liên quan.
- Kiểm thử có cả ca thành công lẫn ca phải bị từ chối.
- Quan sát kết nối không làm phát sinh bản sao credential trong log hoặc công cụ hỗ trợ.

Bảo vệ kết nối MyBatis bắt đầu từ cấu hình datasource và driver, rồi tiếp tục qua toàn bộ vòng đời triển khai. Khi nguồn bí mật, danh tính máy chủ và cách làm mới kết nối đều được xác định rõ, ứng dụng có thể sử dụng JDBC một cách nhất quán mà không phải đặt logic bảo mật kết nối vào từng mapper.