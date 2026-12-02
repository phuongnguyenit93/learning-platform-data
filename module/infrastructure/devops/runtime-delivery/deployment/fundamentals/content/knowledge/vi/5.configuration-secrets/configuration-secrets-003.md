# Thứ tự ưu tiên và cách kiểm tra cấu hình có hiệu lực

Một ứng dụng có thể nhận cấu hình từ nhiều nơi: giá trị mặc định trong mã nguồn, file cấu hình, biến môi trường, tham số dòng lệnh, secret manager hoặc hệ thống cấu hình từ xa. Khi nhiều nguồn cùng khai báo một thuộc tính, ứng dụng phải quyết định giá trị nào được sử dụng. Giá trị cuối cùng mà tiến trình thực sự đọc được gọi là **cấu hình có hiệu lực** (effective configuration).

Hiểu thứ tự ưu tiên và biết cách kiểm tra cấu hình có hiệu lực là yêu cầu quan trọng khi triển khai. Một file cấu hình đúng chưa đủ chứng minh ứng dụng đang dùng giá trị đó. Tiến trình có thể nhận biến môi trường cũ, tham số khởi chạy ghi đè file, secret reference trỏ sai phiên bản hoặc vẫn giữ cấu hình đã nạp từ trước. Nếu chỉ kiểm tra file trên máy chủ, đội ngũ có thể bỏ sót nguyên nhân khiến ứng dụng kết nối nhầm database, dùng sai endpoint hoặc bật nhầm tính năng.

## 1. Phân biệt cấu hình được khai báo và cấu hình đang có hiệu lực

Cấu hình được khai báo là các giá trị xuất hiện trong một nguồn cụ thể. Cấu hình có hiệu lực là kết quả sau khi ứng dụng đọc các nguồn, áp dụng quy tắc ưu tiên, chuyển đổi kiểu dữ liệu, ghép cấu trúc và giải quyết tham chiếu.

Ví dụ, một ứng dụng có thể có:

- Giá trị mặc định trong chương trình: cổng HTTP là 8080.
- File cấu hình chung: cổng HTTP là 8081.
- File cấu hình môi trường production: cổng HTTP là 8082.
- Biến môi trường: cổng HTTP là 8083.
- Tham số dòng lệnh: cổng HTTP là 8084.

Nếu ứng dụng quy định tham số dòng lệnh có ưu tiên cao nhất, tiến trình sẽ lắng nghe trên cổng 8084. Việc mở file production và nhìn thấy 8082 không phản ánh giá trị đang chạy.

Cần phân biệt ba lớp thông tin:

1. **Giá trị nguồn:** giá trị được khai báo trong file, môi trường, tham số hoặc dịch vụ cấu hình.
2. **Giá trị đã phân giải:** giá trị sau khi áp dụng thứ tự ưu tiên, quy tắc merge, chuyển đổi kiểu và thay thế tham chiếu.
3. **Giá trị đang được tiến trình sử dụng:** giá trị đã được nạp vào ứng dụng và đang chi phối hành vi thực tế.

Ba lớp này có thể khác nhau. Chẳng hạn, file cấu hình đã được cập nhật nhưng tiến trình chưa reload; khi đó giá trị nguồn mới đã tồn tại nhưng tiến trình vẫn sử dụng giá trị cũ.

Một kiểm tra triển khai đáng tin cậy cần xác định được ứng dụng đã nạp đúng cấu hình dự kiến và hành vi thực tế phù hợp với cấu hình đó.

## 2. Các nguồn cấu hình và thứ tự ưu tiên

Các nguồn thường gặp gồm:

| Nguồn | Mục đích thường dùng | Điểm cần lưu ý |
|---|---|---|
| Giá trị mặc định trong ứng dụng | Cung cấp giá trị cơ sở để ứng dụng có thể khởi tạo | Không nên đặt secret hoặc giá trị phụ thuộc môi trường ở đây |
| File cấu hình chung | Khai báo các giá trị dùng chung giữa môi trường | Cần kiểm soát quyền đọc, phiên bản và đường dẫn |
| File cấu hình theo môi trường | Ghi đè hoặc bổ sung cấu hình riêng cho dev, staging, production | Phải xác định rõ cách chọn đúng môi trường |
| Biến môi trường | Truyền cấu hình khi khởi chạy tiến trình hoặc container | Có thể bị kế thừa từ shell, service manager hoặc runtime |
| Tham số dòng lệnh | Cho phép điều chỉnh một số giá trị ở lần chạy cụ thể | Có thể xuất hiện trong danh sách process và bị lộ nếu chứa secret |
| Secret manager | Cấp thông tin nhạy cảm như mật khẩu, token hoặc certificate | Cần xác minh danh tính, quyền và phiên bản secret |
| Hệ thống cấu hình từ xa | Cung cấp cấu hình động hoặc tập trung cho nhiều instance | Cần xác định cache, thời điểm cập nhật và hành vi khi mất kết nối |

Không có một thứ tự ưu tiên duy nhất áp dụng cho mọi framework và runtime. Mỗi ứng dụng phải công bố quy tắc của mình. Một quy ước phổ biến có thể là:

```text
Giá trị mặc định
    ↓
File cấu hình chung
    ↓
File cấu hình theo môi trường
    ↓
Biến môi trường
    ↓
Tham số dòng lệnh
    ↓
Giá trị override được cấp qua kênh quản trị có kiểm soát
```

Trong quy ước này, nguồn nằm dưới có thể ghi đè nguồn nằm trên. Đây chỉ là ví dụ về một chính sách; thứ tự thực tế có thể khác. Một số ứng dụng nạp biến môi trường trước file, một số framework ghép file theo thứ tự riêng, và một số nền tảng đưa secret vào file được mount thay vì biến môi trường.

Đội ngũ triển khai cần biết chính xác:

- Những nguồn nào được ứng dụng hỗ trợ?
- Nguồn nào được đọc trước và nguồn nào có quyền ghi đè?
- Cấu hình theo môi trường được chọn bằng biến nào hoặc tham số nào?
- Khi một thuộc tính xuất hiện ở nhiều nguồn, giá trị nào thắng?
- Nếu nguồn cấu hình không truy cập được, ứng dụng sẽ dừng, dùng cache hay dùng giá trị mặc định?
- Khi giá trị không hợp lệ, ứng dụng báo lỗi hay âm thầm bỏ qua?

Không nên suy luận thứ tự ưu tiên chỉ từ tên file hoặc vị trí lưu trữ. Hãy xem tài liệu của framework và cấu hình khởi tạo thực tế của ứng dụng, sau đó ghi rõ quy tắc vào tài liệu vận hành.

## 3. Quy tắc merge có thể làm thay đổi kết quả

Thứ tự ưu tiên trả lời nguồn nào có quyền ghi đè. Quy tắc merge trả lời các cấu trúc được ghép như thế nào. Đây là hai vấn đề riêng.

Giả sử file cấu hình chung có:

```yaml
http:
  host: 0.0.0.0
  port: 8080
  requestTimeoutSeconds: 30

database:
  host: db.internal
  port: 5432
  poolSize: 20
```

File production chỉ khai báo:

```yaml
http:
  port: 8082

database:
  poolSize: 40
```

Nếu ứng dụng merge sâu theo từng thuộc tính, cấu hình kết quả có thể là:

```yaml
http:
  host: 0.0.0.0
  port: 8082
  requestTimeoutSeconds: 30

database:
  host: db.internal
  port: 5432
  poolSize: 40
```

Nếu ứng dụng thay thế toàn bộ object khi gặp object mới, kết quả có thể khác: các thuộc tính không xuất hiện trong file production bị mất hoặc trở về mặc định. Không thể biết kết quả chỉ bằng cách nhìn hai file; cần hiểu thuật toán merge của ứng dụng.

Một số trường hợp cần xác định rõ:

- **Object lồng nhau:** merge từng thuộc tính hay thay thế toàn bộ object?
- **Array:** nối thêm phần tử, loại bỏ phần tử trùng hay thay thế toàn bộ danh sách?
- **Giá trị null:** có nghĩa là xóa cấu hình, đặt rỗng hay bỏ qua?
- **Chuỗi rỗng:** có ghi đè giá trị trước đó hay được xem như chưa khai báo?
- **Boolean và số:** chuỗi từ biến môi trường được chuyển thành kiểu dữ liệu nào?
- **Tên thuộc tính:** dấu chấm, dấu gạch dưới và chữ hoa/thường được ánh xạ ra sao?
- **Giá trị tham chiếu:** secret hoặc biến nội suy được giải quyết ở thời điểm khởi động hay mỗi lần đọc?

Ví dụ, một biến môi trường có thể ánh xạ vào thuộc tính lồng nhau bằng quy ước riêng của framework. Tên `DATABASE_POOL_SIZE` có thể ánh xạ đến `database.poolSize` trong một ứng dụng, nhưng không phải quy tắc phổ quát. Cần kiểm tra cách parser xử lý dấu phân cách, chữ hoa/thường và kiểu dữ liệu.

Đối với danh sách như allowed origins, firewall rules hoặc danh sách endpoint, việc nối thêm ngoài ý muốn có thể mở rộng quyền truy cập. Với danh sách chứng thư hoặc key rotation, việc thay thế toàn bộ có thể làm mất key còn cần dùng. Vì vậy, quy tắc merge phải được xác định theo ý nghĩa của từng trường, không chỉ theo cấu trúc dữ liệu.

## 4. Ví dụ xác định giá trị có hiệu lực

Giả sử ứng dụng Orders API sử dụng quy ước ưu tiên sau: mặc định < file chung < file production < biến môi trường < tham số dòng lệnh.

| Thuộc tính | File chung | File production | Environment | Command line | Kết quả |
|---|---|---|---|---|---|
| HTTP port | 8080 | 8082 | 8083 | 8084 | 8084 |
| Log level | Info | Warning | Debug | Không khai báo | Debug |
| Database host | localhost | db.prod.internal | Không khai báo | Không khai báo | db.prod.internal |
| Feature flag | false | true | Không khai báo | Không khai báo | true |

Kết quả chỉ đúng theo quy ước giả định đã nêu. Nếu framework đặt file production sau biến môi trường, hoặc tham số dòng lệnh không được đăng ký cho thuộc tính đó, kết quả sẽ thay đổi.

Khi điều tra một giá trị bất ngờ, hãy lập bảng tương tự cho thuộc tính đang gặp vấn đề. Ghi giá trị tại từng nguồn, nguồn nào được đọc, quy tắc merge và giá trị cuối cùng. Không đưa mật khẩu, token hoặc private key vào bảng chia sẻ; với giá trị nhạy cảm, chỉ ghi nguồn, phiên bản hoặc trạng thái đã phân giải.

Ví dụ, nếu ứng dụng kết nối nhầm database, hãy kiểm tra lần lượt:

1. File cấu hình chung khai báo host nào?
2. File production được chọn đúng chưa?
3. Biến môi trường có ghi đè host không?
4. Tham số dòng lệnh có truyền giá trị khác không?
5. Secret hoặc remote config có cung cấp connection string đầy đủ và ghi đè các thành phần riêng lẻ không?
6. Tiến trình có đang dùng cấu hình mới hay vẫn giữ snapshot từ lần khởi động trước?

Cách kiểm tra theo từng nguồn giúp tìm ra nguyên nhân mà không phải thay đổi nhiều giá trị cùng lúc.

## 5. Kiểm tra cấu hình có hiệu lực an toàn

Cần kiểm tra cấu hình ở đúng nơi ứng dụng sử dụng nó. Có thể kết hợp các phương pháp sau.

### Kiểm tra metadata khi khởi động

Ứng dụng có thể ghi một bản tóm tắt cấu hình sau khi nạp thành công. Bản tóm tắt nên có:

- Tên môi trường và định danh instance.
- Phiên bản ứng dụng, artifact hoặc commit.
- Phiên bản file cấu hình hoặc config revision.
- Tên nguồn đã được nạp.
- Tên các thuộc tính quan trọng và nguồn cung cấp của chúng.
- Trạng thái kiểm tra cấu hình và thời điểm nạp.

Không ghi toàn bộ cấu hình vào log. Các giá trị secret, token, password, private key, connection string có thông tin xác thực và dữ liệu cá nhân phải được che hoặc loại bỏ. Nếu cần chứng minh một secret đã thay đổi, có thể ghi secret version ID hoặc metadata do secret manager cung cấp; không ghi giá trị secret và không tự tạo hash có thể dùng để dò lại secret yếu.

Ví dụ log an toàn:

```text
config_loaded
environment=production
app_version=2026.12.02
config_revision=cfg-184
database.host_source=production-file
database.password_source=secret-manager
database.password_status=resolved
http.port_source=environment
http.port=8083
validation=passed
```

Log này cho biết nguồn và trạng thái mà không tiết lộ mật khẩu. Cần kiểm soát quyền đọc log vì metadata vận hành vẫn có thể tiết lộ tên hệ thống nội bộ.

### Cung cấp endpoint hoặc lệnh kiểm tra đã giới hạn quyền

Một số ứng dụng cung cấp endpoint quản trị để hiển thị trạng thái cấu hình. Endpoint này chỉ nên trả về danh sách thuộc tính được cho phép, nguồn, revision và kết quả validation. Nó cần được bảo vệ bằng xác thực, phân quyền và giới hạn truy cập mạng.

Không tạo endpoint công khai trả về toàn bộ object cấu hình. Ngay cả khi che một vài trường quen thuộc, cấu hình có thể chứa secret dưới tên khác hoặc thông tin nội bộ nhạy cảm.

Nếu ứng dụng có lệnh CLI như `config validate` hoặc `config show-effective`, cần xác định lệnh đó kiểm tra cùng quy trình nạp cấu hình với tiến trình thật hay chỉ đọc file. Một lệnh chạy trong shell quản trị có thể nhận environment khác service đang chạy, nên kết quả của nó chưa chắc đại diện cho runtime.

### Kiểm tra hành vi thực tế

Đối với thuộc tính ảnh hưởng đến kết nối hoặc hành vi, hãy kiểm tra kết quả từ chính tiến trình:

- HTTP server đang bind vào địa chỉ và cổng dự kiến.
- Database connection pool trỏ đến đúng môi trường.
- Worker đang nhận thông điệp từ đúng queue hoặc subscription.
- Feature flag có tác dụng đúng trên nhóm người dùng dự kiến.
- TLS đang dùng certificate và trust chain hợp lệ.
- Timeout, retry, concurrency và resource limit đang có giá trị như kế hoạch.

Ưu tiên kiểm tra bằng tín hiệu không nhạy cảm, trạng thái kết nối và hành vi quan sát được. Không cần truy xuất hay hiển thị secret thô để xác minh một cấu hình đã được nạp.

## 6. Cấu hình thay đổi khi nào có hiệu lực?

Việc thay đổi file hoặc secret không đồng nghĩa tiến trình tự động sử dụng giá trị mới. Thời điểm áp dụng phụ thuộc cách ứng dụng đọc cấu hình.

| Cơ chế | Thời điểm có hiệu lực | Cách xác minh |
|---|---|---|
| Đọc một lần khi khởi động | Sau lần start/restart tiếp theo | Startup log, config revision và hành vi sau restart |
| Reload theo tín hiệu hoặc lệnh | Sau khi reload thành công | Reload result, revision mới và kiểm tra hành vi |
| Polling định kỳ | Sau chu kỳ polling hoặc cache refresh | Last refresh time, revision và trạng thái đồng bộ |
| Push từ hệ thống cấu hình | Khi nhận và chấp nhận bản cập nhật | Event nhận cấu hình, revision và validation |
| Đọc mỗi lần truy cập | Khi thao tác tiếp theo đọc nguồn | Nguồn dữ liệu, cache và kết quả thao tác |

Các thuộc tính như port bind, service account hoặc cấu hình thread pool thường cần khởi động lại hay tái tạo thành phần. Một số thuộc tính như log level hoặc feature flag có thể hỗ trợ reload động. Không nên giả định mọi thuộc tính đều có thể reload.

Khi thiết kế reload, ứng dụng cần xác thực cấu hình mới trước khi thay thế cấu hình đang hoạt động. Nếu cấu hình mới không hợp lệ, ứng dụng nên giữ bản hợp lệ trước đó hoặc chuyển sang trạng thái an toàn theo chính sách đã xác định. Tránh cập nhật từng trường riêng lẻ khiến một request nhìn thấy tổ hợp cấu hình nửa cũ nửa mới.

Với secret rotation, cần xem xét thời gian sống của connection pool và token đã phát hành. Secret manager có thể đã cấp phiên bản mới nhưng connection đang tồn tại vẫn dùng credential cũ cho đến khi được tạo lại. Quy trình rotation phải phối hợp giữa cập nhật secret, khả năng chấp nhận song song credential cũ/mới, reload hoặc restart và xác minh kết nối.

## 7. Validate cấu hình trước khi ứng dụng phục vụ lưu lượng

Một cấu hình có cú pháp hợp lệ vẫn có thể sai về ý nghĩa. Validation nên kiểm tra nhiều cấp:

- **Cấu trúc:** file đúng định dạng, tên trường hợp lệ và không có khóa bị lặp ngoài dự kiến.
- **Kiểu dữ liệu:** port là số nguyên, timeout là số dương, flag là boolean thực sự.
- **Miền giá trị:** port nằm trong khoảng hợp lệ, pool size không âm, retry limit không vượt giới hạn vận hành.
- **Ràng buộc giữa trường:** TLS bật thì phải có certificate và private key phù hợp; nếu bật authentication thì phải khai báo issuer hoặc cơ chế xác minh.
- **Tính đầy đủ:** các trường bắt buộc phải có giá trị; không dùng giá trị mặc định nguy hiểm cho production.
- **Khả năng truy cập:** file tồn tại, secret reference được phân giải, danh tính service có quyền đọc và endpoint phụ thuộc có thể kết nối.
- **Tính tương thích:** cấu hình phù hợp với phiên bản ứng dụng và schema mà artifact hỗ trợ.

Nên validate trước khi nhận lưu lượng. Nếu một trường bắt buộc thiếu hoặc sai, ứng dụng nên dừng khởi động với thông báo rõ tên trường và nguyên nhân, đồng thời không ghi giá trị bí mật vào log. Cách fail fast giúp phát hiện lỗi ngay trong giai đoạn triển khai.

Không nên âm thầm thay cấu hình production bị thiếu bằng localhost, tài khoản mặc định hoặc chế độ bảo mật yếu. Một fallback tiện lợi cho môi trường phát triển có thể gây sự cố nghiêm trọng nếu vô tình được dùng ở production.

## 8. Quy trình kiểm tra cấu hình trong một lần triển khai

Có thể tổ chức việc kiểm tra theo các bước sau.

### Trước khi triển khai

1. Xác định phiên bản ứng dụng và schema cấu hình mà phiên bản đó hỗ trợ.
2. Xác định môi trường đích và nguồn cấu hình sẽ được nạp.
3. Kiểm tra file, biến môi trường, tham số khởi chạy và secret reference theo đúng chính sách ưu tiên.
4. Kiểm tra quyền đọc file và quyền truy cập secret của danh tính chạy service.
5. Chạy validation, phát hiện trường thiếu, sai kiểu hoặc xung đột.
6. Ghi nhận config revision và các giá trị không nhạy cảm cần đối chiếu.

### Trong khi khởi động

1. Xác minh service manager hoặc runtime đã truyền đúng environment và arguments.
2. Kiểm tra ứng dụng đã chọn đúng môi trường và nạp đủ nguồn cấu hình.
3. Xác nhận secret reference được phân giải thành công mà không log secret.
4. Kiểm tra startup validation và trạng thái readiness.
5. Đối chiếu config revision, nguồn của các thuộc tính trọng yếu và trạng thái runtime.

### Sau khi khởi động

1. Gửi smoke test đến endpoint hoặc worker theo đường đi thực tế.
2. Xác minh kết nối đến database, broker và dịch vụ phụ thuộc đúng môi trường.
3. Kiểm tra các thuộc tính quan trọng bằng trạng thái hoặc hành vi quan sát được.
4. So sánh cấu hình có hiệu lực giữa các instance trong cùng rollout.
5. Theo dõi log và metric để phát hiện instance dùng revision cũ hoặc nhận cấu hình không đồng nhất.
6. Lưu kết quả kiểm tra cùng phiên bản artifact, config revision và quyết định rollout.

Nếu một instance không nạp được cấu hình mới, hãy giữ hoặc loại instance đó khỏi lưu lượng theo chính sách readiness và rollout. Không tiếp tục mở rộng chỉ vì một số instance khác đã khởi động thành công.

## 9. Sự cố thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| File có giá trị đúng nhưng ứng dụng dùng giá trị khác | Nguồn có ưu tiên cao hơn ghi đè | Kiểm tra environment, arguments, remote config và nguồn của thuộc tính |
| Chỉ một số instance có hành vi khác | Environment, config revision hoặc cache không đồng nhất | So sánh metadata cấu hình giữa các instance |
| Cập nhật file nhưng ứng dụng không thay đổi | Cấu hình chỉ đọc khi khởi động hoặc reload chưa chạy | Kiểm tra cơ chế reload và thời điểm nạp gần nhất |
| Service chạy trong shell nhưng thất bại khi chạy nền | Service manager truyền environment hoặc working directory khác | Kiểm tra service definition và danh tính thực thi |
| Giá trị boolean hoặc số bị đọc sai | Chuyển đổi kiểu từ chuỗi không đúng quy ước | Kiểm tra parser, tên biến và validation |
| Một thuộc tính lồng nhau bị mất | Quy tắc merge thay thế object hoặc array | Kiểm tra thứ tự nguồn và semantics merge |
| Kết nối database thất bại sau rotation | Process hoặc connection pool vẫn giữ credential cũ | Kiểm tra secret version, refresh và tái tạo kết nối |
| Production dùng giá trị mặc định | Nguồn production không được chọn hoặc lỗi bị bỏ qua | Kiểm tra environment selector và startup validation |
| Endpoint kiểm tra cấu hình làm lộ thông tin | Trả về cấu hình thô hoặc chưa che trường nhạy cảm | Giới hạn schema phản hồi, xác thực và audit truy cập |

Khi điều tra, hãy thay đổi một nguồn tại một thời điểm và ghi lại revision trước/sau. Nếu thay nhiều nguồn cùng lúc, sẽ khó xác định nguồn nào đã tạo ra khác biệt. Giữ lại log khởi động, metadata và cấu hình đã che secret để hỗ trợ đối chiếu.

## 10. Checklist xác nhận cấu hình có hiệu lực

Trước khi kết luận một lần triển khai đã nạp đúng cấu hình, hãy kiểm tra:

- [ ] Đã xác định thứ tự ưu tiên chính xác của ứng dụng và framework.
- [ ] Đúng môi trường và đúng các file cấu hình được chọn.
- [ ] Biến môi trường và tham số dòng lệnh được truyền đúng cho tiến trình.
- [ ] Quy tắc merge object, array, null và chuỗi rỗng đã được hiểu rõ.
- [ ] Kiểu dữ liệu, miền giá trị và ràng buộc giữa các trường đã được validate.
- [ ] Secret reference được phân giải bằng danh tính có quyền phù hợp.
- [ ] Log hoặc metadata cho biết nguồn và revision mà không tiết lộ secret.
- [ ] Đã xác định thuộc tính nào cần restart, reload hoặc chờ refresh.
- [ ] Các instance trong rollout sử dụng revision và giá trị trọng yếu nhất quán.
- [ ] Smoke test xác nhận hành vi thực tế phù hợp với cấu hình dự kiến.
- [ ] Có bằng chứng và người chịu trách nhiệm quyết định tiếp tục hoặc dừng rollout.

Cấu hình có hiệu lực là kết quả mà tiến trình thực sự sử dụng sau khi đọc, ưu tiên, merge và phân giải các nguồn. Kiểm tra đúng giá trị cuối cùng, nguồn cung cấp, revision và hành vi runtime giúp phát hiện sớm sai lệch giữa môi trường khai báo và môi trường đang chạy. Đây là cơ sở để triển khai lặp lại được, xử lý sự cố chính xác và giữ bí mật cấu hình trong suốt vòng đời phát hành.

