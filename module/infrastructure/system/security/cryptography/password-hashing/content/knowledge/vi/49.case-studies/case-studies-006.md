# Kịch bản credential stuffing

Credential stuffing là kiểu tấn công trong đó kẻ tấn công thử đăng nhập bằng các cặp tên tài khoản và mật khẩu đã bị lộ từ dịch vụ khác. Họ dựa vào thói quen tái sử dụng mật khẩu của người dùng để tìm tài khoản còn dùng cùng thông tin đăng nhập. Lưu lượng có thể đến từ nhiều địa chỉ IP, thiết bị và mạng khác nhau, khiến việc phát hiện chỉ dựa vào một nguồn IP hoặc một ngưỡng số lần thử đơn giản không đủ tin cậy.

Case study này mô phỏng một dịch vụ thương mại điện tử có chức năng đăng nhập bằng email và mật khẩu. Mục tiêu là nhận biết credential stuffing, hạn chế chiếm quyền tài khoản, bảo vệ người dùng và duy trì khả năng xác minh mật khẩu an toàn. Các số liệu, tên dịch vụ và mốc thời gian trong bài đều là dữ liệu giả định để học tập; chúng không đại diện cho một sự cố có thật.

## Mục tiêu học tập

Sau khi hoàn thành tình huống, người học có thể:

- Phân biệt credential stuffing với brute force và password spraying.
- Nhận diện tín hiệu bất thường ở cấp tài khoản, nguồn truy cập, thiết bị và phiên đăng nhập.
- Kết hợp rate limit, kiểm tra rủi ro, MFA và kiểm soát phiên để giảm nguy cơ chiếm quyền.
- Giải thích vai trò và giới hạn của password hashing khi mật khẩu bị tái sử dụng.
- Ứng phó với sự cố mà không làm lộ thêm thông tin tài khoản hoặc gây khóa nhầm hàng loạt.
- Đánh giá tác động, theo dõi phục hồi và rút ra thay đổi dài hạn có thể kiểm chứng.

## Bối cảnh hệ thống giả định

Dịch vụ giả định tên là Mây Market, có 1,2 triệu tài khoản khách hàng. Người dùng đăng nhập bằng email và mật khẩu; một số thao tác nhạy cảm yêu cầu MFA hoặc xác minh lại. Dịch vụ chạy nhiều vùng, có CDN/WAF, API gateway, authentication service, cơ sở dữ liệu tài khoản và hệ thống quản lý phiên.

Luồng đăng nhập bình thường:

1. Trình duyệt hoặc ứng dụng gửi thông tin đăng nhập qua HTTPS.
2. Edge kiểm tra giới hạn lưu lượng và tín hiệu rủi ro có sẵn.
3. Authentication service chuẩn hóa định danh tài khoản theo quy tắc riêng, tra cứu verifier và trạng thái tài khoản.
4. Dịch vụ xác minh mật khẩu bằng thuật toán và tham số gắn với verifier.
5. Nếu xác minh thành công, chính sách MFA/risk engine quyết định có cần thêm bước xác minh.
6. Dịch vụ phát hành session hoặc token; các sự kiện được ghi nhận bằng metadata đã loại bỏ bí mật.

Verifier mật khẩu được lưu bằng password KDF chuyên dụng. Trong tình huống giả định, phần lớn tài khoản mới dùng Argon2id; một cohort tài khoản cũ vẫn dùng bcrypt. Mỗi verifier có salt riêng. Một số môi trường dùng pepper được bảo vệ trong KMS; thông tin trong log chỉ chứa mã phiên bản khóa, không chứa giá trị pepper.

## Phân biệt các kiểu thử đăng nhập

Các kiểu tấn công có thể cùng xuất hiện nhưng có đặc điểm khác nhau:

| Kiểu | Mẫu hành vi thường gặp | Mục tiêu |
|---|---|---|
| Brute force | Thử nhiều mật khẩu cho một tài khoản hoặc một nhóm tài khoản nhỏ | Tìm mật khẩu đúng bằng cách đoán |
| Password spraying | Thử một số ít mật khẩu phổ biến trên nhiều tài khoản | Tránh ngưỡng khóa tài khoản theo số lần sai |
| Credential stuffing | Thử các cặp username/password có khả năng đã bị lộ ở nơi khác trên nhiều tài khoản | Tận dụng mật khẩu người dùng tái sử dụng |

Credential stuffing thường có tỷ lệ thất bại cao nhưng vẫn có thể tạo ra một số lần đăng nhập thành công. Một lần đăng nhập thành công không chứng minh người dùng hợp lệ: thông tin có thể bị tái sử dụng, thiết bị có thể mới và vị trí có thể bất thường. Ngược lại, đăng nhập từ IP mới hoặc thiết bị mới cũng không tự động chứng minh có tấn công.

## Tình huống sự cố

Vào một buổi sáng trong tuần, đội vận hành phát hiện số lần đăng nhập thất bại tăng nhanh trong khi lưu lượng truy cập trang chủ gần như bình thường. Thử đăng nhập đến từ nhiều mạng và nhiều vùng địa lý. Hàng nghìn tài khoản khác nhau bị thử trong cùng khoảng thời gian; một tỷ lệ nhỏ có đăng nhập thành công, sau đó xuất hiện một số yêu cầu xem địa chỉ giao hàng và thay đổi thông tin liên hệ.

Các tín hiệu ban đầu:

| Chỉ số giả định | Baseline 7 ngày | Trong sự cố |
|---|---:|---:|
| Login attempts/phút | 1.800 | 18.500 |
| Tỷ lệ thất bại | 4,5% | 91% |
| Tài khoản duy nhất được thử mỗi 10 phút | 420 | 8.900 |
| Tỷ lệ thành công | 95,5% | 9% |
| MFA challenge trên login rủi ro | 2% | 27% |
| Tài khoản có dấu hiệu truy cập bất thường | Ổn định | Tăng nhanh |

Đây là ví dụ về dữ liệu tổng hợp, không phải ngưỡng phát hiện phổ quát. Một dịch vụ có mùa cao điểm, chiến dịch marketing hoặc thay đổi ứng dụng có thể có biến động hợp lệ. Phải so sánh với baseline theo giờ, ngày trong tuần, khu vực, nền tảng và cohort người dùng.

Nhóm ứng phó tạm thời đặt giả thuyết có credential stuffing vì nhiều tài khoản bị thử với tỷ lệ thất bại cao, nguồn phân tán và một số lần thành công tiếp theo là hành vi nhạy cảm. Nhóm chưa kết luận chỉ từ một dấu hiệu; họ cần đối chiếu log xác thực, lịch sử phiên, MFA và tín hiệu người dùng.

## Tín hiệu phát hiện và cách tương quan

Phát hiện tốt cần kết hợp nhiều chiều. Một IP có thể phục vụ nhiều người dùng hợp lệ, và một kẻ tấn công có thể phân tán lưu lượng qua nhiều nguồn. Không nên dùng một chỉ số đơn lẻ làm điều kiện khóa tài khoản.

### Ở cấp tài khoản

Theo dõi:

- Số lần đăng nhập thất bại trong các cửa sổ thời gian khác nhau.
- Số nguồn mạng, thiết bị hoặc user agent mới được quan sát.
- Tỷ lệ thành công/thất bại theo lịch sử của tài khoản.
- Các lần đăng nhập thành công bất thường ngay sau chuỗi thất bại.
- Thay đổi email, số điện thoại, địa chỉ, phương thức thanh toán hoặc thông tin khôi phục sau đăng nhập rủi ro.
- Yêu cầu reset mật khẩu, thêm MFA hoặc tắt MFA bất thường.
- Nhiều phiên mới hoặc refresh token xuất hiện trong khoảng thời gian ngắn.

Không đưa email hoặc username thô vào metric label. Dùng định danh giả danh hoặc khóa tổng hợp có kiểm soát truy cập; tránh hash username bằng thuật toán không có khóa vì dữ liệu định danh dễ bị dò ngược.

### Ở cấp nguồn và mạng

Theo dõi tốc độ thử đăng nhập, số tài khoản khác nhau được thử, tỷ lệ thất bại, độ phân tán theo ASN/khu vực và sự thay đổi so với baseline. Tín hiệu IP reputation có thể hỗ trợ quyết định, nhưng không nên là bằng chứng duy nhất. Mạng di động, NAT doanh nghiệp, VPN hợp pháp và proxy bảo mật có thể khiến nhiều người dùng chia sẻ cùng nguồn.

### Ở cấp thiết bị và phiên

Có thể dùng tín hiệu thiết bị đã đăng ký, cookie bảo mật, app instance, thông tin phiên trước đó và mức độ ổn định của client. Các tín hiệu này cần được đánh giá về quyền riêng tư, độ chính xác và khả năng giả mạo. User agent hoặc fingerprint không phải danh tính đáng tin cậy.

Sau khi đăng nhập thành công, kiểm tra hành vi tiếp theo: thay đổi thông tin khôi phục, thêm thiết bị, tạo API token, tải dữ liệu hàng loạt hoặc thao tác có rủi ro cao. Đừng chỉ quan sát request đăng nhập rồi bỏ qua những hành động xảy ra sau đó.

### Ví dụ sự kiện đã loại bỏ bí mật

Một sự kiện xác thực có thể lưu metadata theo schema thống nhất:

```json
{
  "event": "auth.login",
  "timestamp": "2026-11-29T02:15:00Z",
  "account_ref": "acct-pseudo-7f2a",
  "source_group": "network-risk-medium",
  "device_ref": "device-pseudo-91c0",
  "client_type": "web",
  "outcome": "failure",
  "reason_class": "credential_mismatch",
  "kdf_profile": "argon2id-v3",
  "latency_bucket": "100-250ms",
  "mfa_required": false,
  "request_id": "req-pseudo-183a"
}
```

Không ghi password, request body, verifier đầy đủ, salt, pepper, session token, refresh token hoặc reset token. Trường `reason_class` phải là danh mục an toàn, không chứa nội dung người dùng nhập. Nếu cần điều tra sâu, dùng hệ thống lưu bằng chứng có phân quyền và thời hạn phù hợp.

## Phân tích sự cố theo dữ liệu giả định

Trong 20 phút đầu, nhóm phân tích phát hiện 8.900 tài khoản duy nhất bị thử từ nhiều nguồn. Các nguồn riêng lẻ có lưu lượng thấp đến trung bình, nhưng tổng số tài khoản được thử trên toàn hệ thống cao bất thường. Một số tài khoản có login success từ thiết bị chưa từng thấy; ngay sau đó xuất hiện yêu cầu đổi thông tin liên hệ.

Nhóm kiểm tra các giả thuyết cạnh tranh:

| Giả thuyết | Bằng chứng cần tìm | Cách diễn giải |
|---|---|---|
| Lỗi ứng dụng làm login thất bại | Phiên bản client mới, lỗi đồng loạt, cùng reason code | Nếu trùng thời điểm phát hành, cần loại trừ lỗi hệ thống trước khi quy kết tấn công. |
| Chiến dịch thử nghiệm hợp lệ | Lịch marketing, traffic test, tài khoản thử đã phê duyệt | Xác nhận owner và dải tài khoản thử nghiệm; không loại trừ rộng khỏi giám sát. |
| Brute force tập trung | Nhiều mật khẩu thử trên một tài khoản hoặc một nhóm nhỏ | Khác với việc thử nhiều cặp trên số lượng tài khoản lớn. |
| Password spraying | Một số mật khẩu phổ biến được thử trên nhiều tài khoản | Cần kiểm tra mẫu theo danh mục bí mật nội bộ mà không ghi mật khẩu vào báo cáo. |
| Credential stuffing | Nhiều cặp đăng nhập trên nhiều tài khoản, nguồn phân tán, có một số success và hành vi tiếp theo bất thường | Kết luận mạnh hơn khi nhiều tín hiệu độc lập cùng xuất hiện. |

Sau khi loại trừ một đợt kiểm thử đã đăng ký và một lỗi client ở khu vực nhỏ, các mẫu còn lại phù hợp với credential stuffing. Nhóm mở incident mức nghiêm trọng cao theo quy trình nội bộ vì có bằng chứng một số tài khoản bị truy cập trái phép.

## Ứng phó theo giai đoạn

### 1. Xác nhận và thiết lập điều phối

Incident commander xác định phạm vi ban đầu, người phụ trách kỹ thuật, bảo mật, hỗ trợ khách hàng và truyền thông. Ghi thời điểm phát hiện, nguồn cảnh báo, giả thuyết, mức độ tin cậy và các quyết định đã thực hiện.

Giữ lại log cần thiết theo quy trình evidence preservation. Dùng bản sao có kiểm soát, quyền truy cập tối thiểu và audit trail. Không xuất danh sách password, hash đầy đủ hoặc token ra bảng tính để điều tra.

### 2. Giảm lưu lượng nguy hiểm

Áp dụng kiểm soát nhiều lớp và điều chỉnh theo tín hiệu:

- Giới hạn tốc độ theo tài khoản và nguồn, có cửa sổ ngắn và dài.
- Kết hợp giới hạn toàn cục, theo vùng, theo thiết bị và theo nhóm rủi ro.
- Tăng friction có chọn lọc, chẳng hạn CAPTCHA hoặc challenge bổ sung khi có tín hiệu rủi ro đáng tin cậy.
- Dùng progressive delay hoặc tạm hoãn thử đăng nhập ở mức hợp lý.
- Chặn nguồn có bằng chứng lạm dụng mạnh, nhưng tránh block rộng theo ASN hoặc quốc gia chỉ dựa trên tỷ lệ thất bại.
- Giới hạn concurrency và admission control để KDF không làm cạn CPU/RAM.
- Theo dõi false positive và cung cấp đường hỗ trợ cho người dùng bị ảnh hưởng.

Tránh khóa cứng tài khoản chỉ vì nhiều lần đăng nhập thất bại. Kẻ tấn công có thể cố tình làm người dùng hợp lệ bị khóa. Nếu cần hạn chế tài khoản, dùng trạng thái tạm thời có thời hạn, xác minh bổ sung và cơ chế khôi phục rõ ràng.

### 3. Bảo vệ các lần đăng nhập thành công có rủi ro

Đánh giá login success theo risk score và tín hiệu sau đăng nhập. Có thể yêu cầu MFA step-up, xác minh lại trước thao tác nhạy cảm, hoặc tạm dừng một số hành động có nguy cơ cao. Đừng coi MFA là lý do để bỏ qua giám sát; MFA fatigue, phishing hoặc recovery yếu vẫn có thể bị khai thác.

Nếu xác nhận tài khoản bị chiếm quyền:

- Thu hồi các phiên và refresh token có liên quan.
- Tăng phiên bản bảo mật tài khoản hoặc credential version để vô hiệu hóa token cũ nếu kiến trúc hỗ trợ.
- Yêu cầu xác minh lại trước khi thay đổi email, số điện thoại hoặc phương thức thanh toán.
- Kiểm tra thiết bị mới, token mới và các thao tác sau login.
- Bảo toàn lịch sử sự kiện để điều tra tác động.

Thu hồi phải được xác nhận ở các vùng và dịch vụ sử dụng phiên. Chỉ xóa cookie trên trình duyệt không đảm bảo token đã bị vô hiệu hóa phía máy chủ.

### 4. Reset mật khẩu có mục tiêu

Không yêu cầu toàn bộ 1,2 triệu tài khoản reset chỉ vì có một đợt thử đăng nhập. Xác định cohort dựa trên bằng chứng: tài khoản có login success đáng ngờ, có hành vi hậu đăng nhập bất thường, có dấu hiệu lộ thông tin xác thực hoặc thuộc nhóm rủi ro được xác nhận.

Luồng reset phải:

- Dùng token ngẫu nhiên có entropy cao, lưu dạng hash và chỉ sử dụng một lần.
- Có thời hạn ngắn, ràng buộc với tài khoản và mục đích reset.
- Không tiết lộ tài khoản có tồn tại hay không qua nội dung hoặc timing.
- Không ghi token vào log, analytics hoặc URL referrer ngoài kiểm soát.
- Thu hồi hoặc vô hiệu hóa token reset sau khi dùng, và xử lý các phiên hiện tại theo chính sách.
- Thông báo cho người dùng qua kênh liên hệ đã xác minh; cảnh giác với thay đổi email vừa xảy ra trong phiên rủi ro.

Nếu buộc phải reset diện rộng do bằng chứng compromise nghiêm trọng, cần lập kế hoạch capacity, hỗ trợ khách hàng, thông báo và xử lý tài khoản không hoạt động. Đừng thực hiện một đợt reset lớn mà không kiểm thử hệ thống gửi email, KDF, queue và recovery.

## Password hashing đóng vai trò gì?

Credential stuffing khai thác mật khẩu người dùng đã tái sử dụng. Nếu cặp email/mật khẩu bị lộ từ một website khác, kẻ tấn công có thể thử trực tiếp trên Mây Market mà không cần lấy database verifier của Mây Market. Vì vậy, password hashing mạnh không ngăn được việc kẻ tấn công thử thông tin đăng nhập hợp lệ trên endpoint online.

Password hashing vẫn rất quan trọng khi database verifier của chính dịch vụ bị truy cập trái phép. Salt riêng làm cho mỗi verifier khác nhau ngay cả khi người dùng chọn cùng mật khẩu; KDF có chi phí tính toán và/hoặc bộ nhớ làm tăng chi phí đoán ngoại tuyến; pepper được bảo vệ tách biệt có thể bổ sung lớp phòng thủ nếu database bị lộ nhưng khóa vẫn an toàn.

Các nguyên tắc cần giữ:

- Dùng password KDF chuyên dụng, ưu tiên Argon2id khi môi trường và thư viện hỗ trợ tốt; lựa chọn khác phải theo baseline đã phê duyệt.
- Sinh salt ngẫu nhiên riêng cho từng verifier bằng CSPRNG.
- Lưu metadata thuật toán và tham số theo định dạng có phiên bản, để có thể xác minh và nâng cấp.
- Bảo vệ pepper riêng khỏi database nếu sử dụng; có kế hoạch key version, rotation và recovery.
- Không lưu mật khẩu dạng rõ, không dùng mã hóa thuận nghịch để khôi phục mật khẩu và không ghi bí mật vào log.
- Giới hạn kích thước và tham số verifier trước khi gọi KDF để tránh resource exhaustion.
- Chỉ rehash sau khi xác minh mật khẩu thành công; không hash lại chuỗi verifier cũ để giả lập chuyển thuật toán.
- Giữ chính sách xử lý đầu vào nhất quán, bao gồm UTF-8, Unicode và giới hạn mật khẩu dài.

Không giảm tham số KDF chỉ để hấp thụ đợt tấn công. Nếu login endpoint quá tải, ưu tiên admission control, rate limit, queue có giới hạn, scale có kiểm soát và giảm lưu lượng nguy hiểm. Mọi thay đổi tham số phải qua đánh giá bảo mật và quy trình phê duyệt.

## Cách xử lý verifier khi có nhiều profile

Trong tình huống giả định, một số tài khoản vẫn dùng bcrypt. Authentication service phải xác minh theo metadata của từng verifier và chỉ tạo verifier mới theo profile hiện hành. Không được giả định mọi bản ghi trong database đều đã chuyển sang Argon2id.

Sau khi đăng nhập thành công bằng bcrypt, dịch vụ có thể rehash bằng Argon2id nếu:

1. Thư viện xác minh bcrypt và cách xử lý đầu vào của nó đã được kiểm tra.
2. Mật khẩu được xác minh thành công.
3. Verifier cũ thực sự cần nâng cấp theo policy.
4. Hệ thống có đủ capacity để tạo verifier mới.
5. Cập nhật được bảo vệ khỏi race với reset hoặc đổi mật khẩu.

Nếu có cập nhật đồng thời, dùng compare-and-swap hoặc versioning để rehash không ghi đè thay đổi mới hơn. Theo dõi số verifier theo profile, tỷ lệ rehash thành công, conflict và số tài khoản legacy còn lại.

Đối với bcrypt, kiểm tra giới hạn 72 byte và hành vi cụ thể của thư viện. Không âm thầm cắt mật khẩu dài. Khi chuyển sang thuật toán khác, cần đảm bảo người dùng có thể đăng nhập bằng đúng chuỗi mật khẩu họ đã chọn và dữ liệu lịch sử được xử lý theo chính sách đã định.

## Theo dõi tác động và hiệu quả kiểm soát

Dashboard sự cố nên tách tín hiệu bảo mật khỏi tình trạng sức khỏe dịch vụ. Những chỉ số hữu ích:

| Nhóm | Chỉ số | Cách sử dụng |
|---|---|---|
| Lưu lượng xác thực | Login attempts, unique accounts, unique source groups | Nhận diện thay đổi quy mô và độ phân tán. |
| Kết quả | Success rate, failure rate, MFA challenge, step-up success | Theo dõi thay đổi kết quả và hiệu quả challenge. |
| Rủi ro | Suspicious success, new device, sensitive action after login | Tập trung vào tài khoản có khả năng bị chiếm quyền. |
| Bảo vệ online | Rate-limit decisions, challenge rate, temporary restrictions | Xác định kiểm soát có đang kích hoạt và có gây false positive không. |
| KDF/service health | Verify latency p50/p95/p99, CPU, RAM, queue wait, timeout | Bảo đảm KDF không làm dịch vụ mất ổn định. |
| Phiên | Session revocation count, refresh rejection, token version mismatch | Xác nhận thu hồi phiên có hiệu lực. |
| Khôi phục | Reset requests, completion, delivery failures, support contacts | Đo khả năng người dùng lấy lại quyền truy cập. |
| Migration | Verifier profile counts, rehash success/failure/conflict | Theo dõi tình trạng thuật toán và cohort legacy. |

Định nghĩa rõ denominator. Ví dụ, tỷ lệ thất bại là số lần xác thực thất bại chia cho tổng lần thử trong cùng khoảng thời gian và cùng phạm vi; không chia số tài khoản thất bại cho số request nếu một tài khoản có nhiều lần thử. Tỷ lệ tài khoản bị ảnh hưởng phải dựa trên tập tài khoản duy nhất, không dựa trên số event.

Không dùng account ID, email, IP hoặc device ID làm nhãn metric có cardinality cao. Có thể dùng log có phân quyền để điều tra chi tiết, còn metric tổng hợp nên có nhãn giới hạn như region, client_type, outcome và kdf_profile.

## Ví dụ truy vấn phát hiện ở mức tổng hợp

Đoạn SQL sau chỉ minh họa cách tổng hợp sự kiện đã được loại bỏ bí mật. Tên bảng và cột là giả định; cần điều chỉnh theo schema của hệ thống. Truy vấn không đọc password hay verifier.

```sql
SELECT
    window_start,
    COUNT(*) AS login_attempts,
    COUNT(DISTINCT account_ref) AS unique_accounts,
    COUNT(DISTINCT source_group) AS source_groups,
    SUM(CASE WHEN outcome = 'failure' THEN 1 ELSE 0 END) AS failures,
    SUM(CASE WHEN outcome = 'success' THEN 1 ELSE 0 END) AS successes
FROM auth_event_5m
WHERE event_time >= :from_time
  AND event_time < :to_time
GROUP BY window_start
ORDER BY window_start;
```

Để phát hiện các lần thành công cần xem xét thêm, ghép sự kiện đăng nhập với tín hiệu thiết bị mới, MFA, thay đổi thông tin tài khoản và hành động nhạy cảm. Tránh tạo truy vấn xuất danh sách mật khẩu, hash hoặc token. Việc ghép dữ liệu định danh phải tuân theo quyền truy cập và mục đích điều tra.

## Ví dụ quy tắc quyết định rủi ro

Một hệ thống có thể tính điểm rủi ro từ nhiều tín hiệu, nhưng không nên dùng một công thức minh họa làm ngưỡng production mà chưa hiệu chỉnh. Ví dụ các nhóm tín hiệu:

- Tốc độ thử nhiều tài khoản từ một nhóm nguồn.
- Tài khoản có chuỗi thất bại rồi thành công từ thiết bị mới.
- Thành công theo sau bởi hành động nhạy cảm bất thường.
- MFA bị bỏ qua, thất bại hoặc có thay đổi phương thức xác minh.
- Nguồn có reputation xấu đã được kiểm chứng.

Kết quả có thể phân thành mức thấp, trung bình và cao. Mức thấp cho phép tiếp tục luồng bình thường nhưng vẫn ghi nhận; mức trung bình yêu cầu challenge hoặc step-up; mức cao có thể tạm dừng hành động nhạy cảm, yêu cầu xác minh mạnh hơn hoặc chuyển sang điều tra. Mỗi quyết định phải có giải thích, thời hạn và cơ chế khiếu nại/khôi phục phù hợp.

Không nên cộng điểm theo cách khiến một tín hiệu yếu như IP mới đủ để khóa tài khoản. Kiểm thử false positive trên người dùng đi du lịch, người dùng mạng di động, doanh nghiệp dùng NAT và khách hàng sử dụng VPN hợp pháp.

## Kết quả sau khi áp dụng biện pháp

Trong ví dụ giả định, nhóm triển khai rate limit đa chiều, admission control cho KDF, challenge theo rủi ro và MFA step-up cho các phiên đáng ngờ. Họ cũng tạm dừng một số hành động nhạy cảm sau login rủi ro, thu hồi phiên của tài khoản đã xác nhận bị chiếm quyền và yêu cầu reset theo cohort.

| Chỉ số giả định | Trước ứng phó | Sau 2 giờ | Sau 24 giờ |
|---|---:|---:|---:|
| Login attempts/phút | 18.500 | 6.200 | 2.100 |
| Tỷ lệ thất bại | 91% | 84% | 8% |
| KDF verify p95 | 240 ms | 260 ms | 190 ms |
| Queue wait p95 | 310 ms | 85 ms | 25 ms |
| Tài khoản bị xác nhận compromise | 34 | 34 | 34 |
| Phiên đáng ngờ đã thu hồi | 0 | 29 | 34 |
| Tài khoản thuộc cohort reset có mục tiêu | 0 | 34 | 34 |

Các số liệu trên chỉ minh họa cách trình bày tiến triển. Tỷ lệ thất bại giảm không tự động chứng minh sự cố đã chấm dứt; lưu lượng có thể chuyển nguồn hoặc giảm tạm thời. Cần tiếp tục theo dõi tài khoản bị ảnh hưởng, phiên, yêu cầu khôi phục và hành vi hậu đăng nhập trong thời gian tăng cường giám sát.

## Khôi phục và kết thúc sự cố

Chỉ kết thúc incident khi có đủ bằng chứng theo tiêu chí của tổ chức. Các điều kiện thường gồm:

- Lưu lượng bất thường đã giảm về gần baseline trong khoảng thời gian quan sát đủ dài.
- Các nguồn và mẫu lạm dụng đã được kiểm soát, không có dấu hiệu chuyển sang đường đăng nhập khác.
- Tài khoản bị xác nhận chiếm quyền đã được bảo vệ, phiên liên quan đã bị thu hồi và reset đã được hoàn tất hoặc có kế hoạch theo dõi.
- Các hành động nhạy cảm sau đăng nhập đã được rà soát trong phạm vi có thể xác định.
- Login SLO, KDF latency, queue và tài nguyên trở lại mức ổn định.
- Hỗ trợ khách hàng có hướng dẫn xử lý tài khoản bị ảnh hưởng và khiếu nại false positive.
- Bằng chứng, quyết định và action item đã được lưu với owner và deadline.

Sau khi giảm biện pháp khẩn cấp, giữ lại các kiểm soát phòng ngừa đã được phê duyệt. Không xóa log hoặc bằng chứng chỉ vì dashboard đã trở lại bình thường. Thực hiện post-incident review để xác định nguyên nhân gốc, điểm phát hiện chậm, kiểm soát thiếu và việc cần thay đổi.

## Phân tích nguyên nhân và bài học

Trong kịch bản giả định, nguyên nhân trực tiếp là người dùng tái sử dụng mật khẩu đã bị lộ từ một dịch vụ khác. Các yếu tố góp phần có thể gồm:

- Hệ thống trước đó dựa nhiều vào rate limit theo IP, trong khi lưu lượng tấn công phân tán.
- Challenge chỉ kích hoạt sau nhiều lần thất bại trên cùng một tài khoản, không nhận diện tốt hành vi thử trên nhiều tài khoản.
- Một số tài khoản chưa bật MFA.
- Hệ thống chưa liên kết login success với hành động nhạy cảm sau đăng nhập.
- Dashboard hiển thị số lần thử nhưng thiếu số tài khoản duy nhất và độ phân tán nguồn.
- Quy trình thu hồi phiên chưa có kiểm tra xác nhận trên mọi vùng.
- Tài khoản legacy và profile KDF chưa có inventory đầy đủ.

Password hashing không phải nguyên nhân khiến credential stuffing xảy ra; nó bảo vệ verifier lưu trữ khi database bị lộ. Tuy nhiên, nếu hệ thống xác minh mật khẩu có lỗi xử lý đầu vào, lưu plaintext hoặc để lộ verifier, sự cố online có thể đi kèm rủi ro offline. Cần tách hai threat model và có biện pháp cho cả hai.

Các cải tiến dài hạn có thể gồm MFA hoặc passkey cho thao tác nhạy cảm, phát hiện rủi ro đa chiều, kiểm soát session tập trung, reset an toàn, tăng cường bảo vệ tài khoản và quy trình kiểm thử định kỳ. Người dùng cũng cần được khuyến khích dùng mật khẩu duy nhất cho mỗi dịch vụ và password manager.

## Kế hoạch hành động sau sự cố

| Hành động | Owner gợi ý | Bằng chứng hoàn tất |
|---|---|---|
| Xây dựng dashboard theo tài khoản duy nhất và nguồn phân tán | Security engineering | Dashboard và định nghĩa metric được review |
| Thêm rate limit đa chiều và admission control | Platform/SRE | Load test và cấu hình production đã xác nhận |
| Bổ sung risk-based MFA cho thao tác nhạy cảm | Identity team | Test matrix và tỷ lệ step-up thành công |
| Chuẩn hóa thu hồi phiên đa vùng | Authentication team | Kiểm thử refresh token/session invalidation |
| Hoàn thiện reset flow và thông báo | Product/security | Kiểm thử token một lần, TTL, anti-enumeration |
| Rà soát verifier legacy và profile KDF | Credential platform | Inventory theo profile và migration plan |
| Kiểm tra log redaction | Security operations | Kiểm thử không có secret trong log/trace |
| Diễn tập credential stuffing | Incident response | Biên bản diễn tập và action item đóng |
| Hướng dẫn người dùng dùng mật khẩu duy nhất | Product/communications | Nội dung trợ giúp và kênh hỗ trợ |

Mỗi hành động cần có deadline, mức ưu tiên và người xác nhận. Không coi việc tạo ticket là hoàn tất; cần kiểm tra bằng chứng triển khai.

## Ma trận kiểm thử phòng thủ

Các kiểm thử nên chạy trong môi trường được phép, dùng tài khoản và mật khẩu giả. Không dùng danh sách credential bị lộ hoặc tài khoản khách hàng thật để mô phỏng.

| ID | Tình huống kiểm thử | Kết quả mong đợi |
|---|---|---|
| CS-01 | Nhiều lần đăng nhập sai cho một tài khoản thử nghiệm | Rate limit hoặc delay được áp dụng theo policy; không lộ tài khoản tồn tại. |
| CS-02 | Thử đăng nhập trên nhiều tài khoản thử nghiệm từ một nguồn | Phát hiện tốc độ và số tài khoản bất thường; không phụ thuộc duy nhất vào lockout. |
| CS-03 | Lưu lượng thử nghiệm phân tán qua các nguồn được kiểm soát | Tín hiệu tổng hợp toàn cục phát hiện bất thường dù mỗi nguồn dưới ngưỡng riêng. |
| CS-04 | Người dùng hợp lệ đăng nhập từ mạng NAT dùng chung | Không khóa hàng loạt chỉ vì nhiều tài khoản chia sẻ IP. |
| CS-05 | Người dùng hợp lệ đổi thiết bị hoặc đi du lịch | Risk engine có thể yêu cầu step-up nhưng có đường xác minh và khôi phục. |
| CS-06 | Đăng nhập thành công từ thiết bị mới rồi yêu cầu đổi email | Hành động nhạy cảm yêu cầu xác minh bổ sung theo policy. |
| CS-07 | Phiên bị đánh dấu compromise | Session và refresh token bị thu hồi ở mọi vùng liên quan. |
| CS-08 | Tài khoản cần reset mật khẩu | Token reset một lần, hết hạn, được lưu dạng hash và không lộ qua log. |
| CS-09 | Người dùng không tồn tại gửi login | Thông báo và hành vi không cho phép enumeration dễ dàng; chi phí xử lý được giới hạn. |
| CS-10 | KDF verify tăng tải | Admission control, queue và timeout bảo vệ tài nguyên. |
| CS-11 | Verifier Argon2id và bcrypt cùng tồn tại | Mỗi verifier được xác minh đúng profile; profile mới chỉ dùng để tạo verifier mới. |
| CS-12 | Rehash đồng thời với password reset | Cơ chế version/CAS ngăn rehash cũ ghi đè verifier mới. |
| CS-13 | Mật khẩu dài và Unicode | Đầu vào được xử lý nguyên vẹn theo policy; không cắt hoặc trim ngoài ý muốn. |
| CS-14 | Log và trace trong login thất bại/thành công | Không có password, verifier đầy đủ, salt, pepper hoặc token. |
| CS-15 | Challenge provider gián đoạn | Hành vi fallback được xác định, giới hạn rủi ro và có giám sát. |
| CS-16 | KMS gián đoạn trong môi trường dùng pepper | Xác minh và phản ứng theo runbook; không log hoặc fallback bằng cách lộ pepper. |
| CS-17 | Rollout rule mới gây false positive | Có thể điều chỉnh/dừng rollout, hỗ trợ người dùng và lưu quyết định. |
| CS-18 | Tải giảm nhưng xuất hiện nguồn mới | Incident không tự đóng chỉ vì một nguồn hoặc một chỉ số giảm. |

## Diễn tập tabletop

Nhóm có thể diễn tập bằng các câu hỏi sau:

1. Ai là incident commander khi tỷ lệ login failure tăng gấp nhiều lần?
2. Dữ liệu nào đủ để phân biệt credential stuffing với lỗi client?
3. Ai có quyền áp dụng rate limit khẩn cấp và trong thời gian bao lâu?
4. Làm thế nào bảo vệ người dùng bị khóa nhầm?
5. Điều kiện nào kích hoạt MFA step-up hoặc tạm dừng thao tác nhạy cảm?
6. Làm sao xác nhận phiên đã bị thu hồi ở mọi vùng?
7. Khi nào cần reset mật khẩu và xác định cohort ra sao?
8. Nếu KDF latency tăng, kiểm soát nào được điều chỉnh trước?
9. Bằng chứng nào được lưu và ai có quyền truy cập?
10. Ai xác nhận incident đủ điều kiện đóng?

Diễn tập cần tạo action item cụ thể. Nếu nhóm không biết lấy số liệu, ai phê duyệt hoặc làm sao xác nhận thu hồi phiên, đó là khoảng trống cần xử lý trước sự cố thật.

## Checklist vận hành

- [ ] Baseline login attempts, failure rate và unique accounts đã được xác định theo thời gian.
- [ ] Có phát hiện đa chiều theo tài khoản, nguồn, thiết bị và hành vi sau login.
- [ ] Rate limit và admission control không phụ thuộc duy nhất vào IP.
- [ ] Lockout không dễ bị lợi dụng để từ chối dịch vụ cho người dùng.
- [ ] MFA step-up bảo vệ tài khoản và thao tác nhạy cảm theo rủi ro.
- [ ] Session và refresh token có cơ chế thu hồi được kiểm chứng.
- [ ] Password reset dùng token an toàn, một lần, có TTL và anti-enumeration.
- [ ] Password KDF dùng profile được phê duyệt, salt riêng và pepper được bảo vệ nếu có.
- [ ] Verifier parser có allowlist và giới hạn tài nguyên.
- [ ] Rehash chỉ diễn ra sau verify thành công và không ghi đè thay đổi đồng thời.
- [ ] Log/metric không chứa password, hash đầy đủ, salt, pepper hoặc token.
- [ ] Dashboard có KDF latency, CPU, RAM, queue và login SLO.
- [ ] Có playbook, owner, incident commander và tiêu chí kết thúc.
- [ ] Có ma trận kiểm thử và diễn tập dùng dữ liệu tổng hợp.
- [ ] Các action item sau incident có owner, deadline và bằng chứng đóng.

## Câu hỏi tự kiểm tra

1. Credential stuffing khác password spraying ở cách sử dụng thông tin đăng nhập như thế nào?
2. Vì sao password hashing không ngăn kẻ tấn công thử cặp credential hợp lệ trên endpoint online?
3. Password hashing giúp ích ra sao khi database verifier bị lộ?
4. Vì sao chỉ rate limit theo IP không đủ?
5. Những dấu hiệu nào sau login có thể cho thấy tài khoản đã bị chiếm quyền?
6. Vì sao không nên khóa cứng tài khoản chỉ dựa trên số lần đăng nhập sai?
7. Khi nào nên yêu cầu MFA step-up?
8. Cần làm gì để xác nhận session và refresh token đã bị thu hồi?
9. Vì sao chỉ reset nhóm tài khoản có bằng chứng rủi ro trong nhiều tình huống?
10. Rehash-on-login cần điều kiện nào và xử lý race ra sao?
11. Những trường nào không được ghi vào log xác thực?
12. Vì sao cần theo dõi cả KDF latency lẫn queue wait?
13. Làm thế nào phân biệt lưu lượng tấn công với chiến dịch kiểm thử hợp lệ?
14. Điều kiện nào cho phép kết thúc incident?
15. Những hành động dài hạn nào giảm nguy cơ tái diễn?

Credential stuffing khai thác việc người dùng dùng lại mật khẩu giữa nhiều dịch vụ. Một hệ thống xác thực cần phát hiện hành vi trên nhiều chiều, bảo vệ lần đăng nhập thành công, kiểm soát phiên và hỗ trợ khôi phục an toàn. Password hashing với salt riêng, KDF có chi phí phù hợp và quy trình nâng cấp verifier bảo vệ dữ liệu xác thực lưu trữ; rate limit, MFA và phát hiện rủi ro bảo vệ endpoint online. Hai lớp kiểm soát phải được vận hành cùng nhau để giảm nguy cơ chiếm quyền và giữ trải nghiệm đăng nhập đáng tin cậy.

