# Rà soát định kỳ password hashing

Rà soát định kỳ giúp xác nhận hệ thống vẫn lưu và xác minh mật khẩu theo chính sách bảo mật hiện hành khi thuật toán, thư viện, phần cứng, lưu lượng và yêu cầu vận hành thay đổi. Một cấu hình từng phù hợp có thể trở nên quá yếu khi năng lực phần cứng tăng, quá tốn tài nguyên sau khi thay đổi hạ tầng, hoặc không còn được thư viện hỗ trợ. Rà soát đều đặn giúp phát hiện những thay đổi này trước khi chúng gây ra sự cố hoặc làm chậm quá trình nâng cấp hash.

Hoạt động rà soát cần xem toàn bộ vòng đời: tạo mật khẩu và hash mới, lưu metadata, xác minh khi đăng nhập, nâng cấp hash cũ, quản lý salt/pepper, bảo vệ endpoint xác thực, giám sát và khôi phục. Kết quả phải chỉ ra cấu hình nào còn phù hợp, rủi ro nào cần xử lý, ai chịu trách nhiệm và thời hạn hoàn tất.

## 1. Xác định lịch và các sự kiện kích hoạt rà soát

Không có một chu kỳ duy nhất phù hợp với mọi hệ thống. Chọn lịch dựa trên mức độ quan trọng của dịch vụ, tốc độ thay đổi, yêu cầu kiểm toán, thời gian phát hiện sự cố và khả năng của nhóm vận hành. Có thể tổ chức rà soát theo nhiều nhịp:

| Nhịp rà soát | Nội dung phù hợp |
|---|---|
| Liên tục hoặc theo ngày | Cảnh báo lỗi verify, độ trễ KDF, worker bão hòa, lỗi kho credential, lỗi truy cập pepper và dấu hiệu lạm dụng đăng nhập |
| Theo tháng | Xem xu hướng hash legacy, lỗi rehash, thay đổi bất thường trong phân bố thuật toán, cảnh báo và capacity |
| Theo quý hoặc theo chu kỳ kiểm soát nội bộ | Đối chiếu cấu hình runtime với chính sách, quyền truy cập, dependency, benchmark và tiến độ khắc phục |
| Hằng năm hoặc theo chu kỳ đánh giá rủi ro | Rà soát lại chính sách, mục tiêu chi phí KDF, yêu cầu pháp lý/hợp đồng, kế hoạch phục hồi và phạm vi hỗ trợ thuật toán |

Các mốc trên chỉ là ví dụ để thiết kế lịch. Chủ sở hữu hệ thống cần phê duyệt chu kỳ thực tế và rút ngắn khi mức rủi ro hoặc tốc độ thay đổi yêu cầu.

Ngoài lịch cố định, cần kích hoạt rà soát khi có một trong các sự kiện sau:

- Có lỗ hổng hoặc khuyến cáo bảo mật ảnh hưởng tới KDF, thư viện, runtime, hệ điều hành hoặc thành phần xác thực.
- Thay đổi Argon2id, bcrypt, scrypt, PBKDF2, tham số chi phí, định dạng lưu hoặc phiên bản thư viện.
- Thay đổi loại máy, CPU, bộ nhớ, container limit, concurrency, autoscaling hoặc nền tảng triển khai.
- Tỷ lệ đăng nhập, độ trễ, hàng đợi KDF, lỗi OOM hoặc tỷ lệ bị rate limit thay đổi đáng kể.
- Phát hiện rò rỉ password hash, pepper, token, session hoặc có sự cố credential.
- Thay đổi chính sách mật khẩu, MFA, rate limit, yêu cầu khách hàng, tiêu chuẩn hoặc nghĩa vụ pháp lý.
- Có thay đổi lớn về số người dùng, địa lý, mô hình đăng nhập hoặc tích hợp bên thứ ba.

Một đợt rà soát ngoài lịch không cần đợi đến kỳ kế tiếp nếu sự kiện mới làm thay đổi đáng kể rủi ro.

## 2. Chuẩn bị phạm vi và nguồn dữ liệu

Trước khi bắt đầu, ghi rõ dịch vụ, môi trường, thời điểm đánh giá, phiên bản phần mềm, người tham gia và các hệ thống phụ thuộc. Xác định câu hỏi cần trả lời và bằng chứng nào có thể hỗ trợ kết luận.

Nguồn dữ liệu thường gồm:

- Chính sách password hashing, tiêu chuẩn nội bộ và hồ sơ phê duyệt tham số.
- Cấu hình mong muốn trong repository/IaC và báo cáo cấu hình thực tế từ runtime.
- Phiên bản thư viện, lockfile, SBOM, image/container và bản ghi triển khai.
- Thống kê tổng hợp về thuật toán, phiên bản, tham số và số lượng hash legacy.
- Kết quả benchmark KDF trên phần cứng đại diện và số liệu production đã loại dữ liệu nhạy cảm.
- Metric về verify, rehash, CPU, memory, hàng đợi, rate limit, timeout và lỗi dependency.
- Bằng chứng quyền truy cập database, secret manager, KMS/HSM và audit log đã làm sạch.
- Báo cáo kiểm thử, sự cố trước đây, runbook và danh sách hành động còn mở.

Không cần xuất password hash, salt, mật khẩu, pepper hoặc token thật để thực hiện rà soát. Dùng số liệu tổng hợp, báo cáo runtime an toàn và test fixture riêng. Nếu phải xem một bản ghi để điều tra lỗi cụ thể, dùng quy trình truy cập có kiểm soát và không đưa giá trị bí mật vào báo cáo.

## 3. Rà soát thuật toán và tham số KDF

Kiểm tra thuật toán được dùng cho mật khẩu mới và những thuật toán còn tồn tại trong dữ liệu cũ. Đánh giá cả tính phù hợp về bảo mật lẫn khả năng vận hành.

| Thuật toán | Nội dung cần rà soát |
|---|---|
| Argon2id | Phiên bản, memory cost, time cost, parallelism, độ dài salt/digest và giới hạn bộ nhớ theo worker |
| bcrypt | Prefix/phiên bản, cost factor, giới hạn độ dài đầu vào theo byte của thư viện và hành vi với chuỗi dài |
| scrypt | `N`, `r`, `p`, memory requirement, giới hạn tài nguyên và định dạng lưu |
| PBKDF2 | PRF, iteration count, salt, độ dài đầu ra và yêu cầu của môi trường tương thích hoặc module mật mã được phê duyệt |

Argon2id thường là lựa chọn ưu tiên cho triển khai mới khi môi trường và thư viện hỗ trợ phù hợp. bcrypt, scrypt hoặc PBKDF2 có thể vẫn cần thiết do tương thích, hệ thống cũ hoặc yêu cầu của môi trường triển khai. Quyết định giữ hoặc chuyển thuật toán phải được ghi rõ lý do, giới hạn và kế hoạch chuyển đổi.

Không dựa vào tên thuật toán để kết luận cấu hình an toàn. Tham số phải được đối chiếu với giá trị ứng dụng thực sự truyền vào thư viện và với mục tiêu chi phí đã được phê duyệt. Xác minh các điểm sau:

- Tham số hiện hành có còn đáp ứng chính sách và hướng dẫn bảo mật đang áp dụng không?
- Giá trị trong cấu hình mong muốn có khớp runtime ở mọi instance và vùng triển khai không?
- Tham số có được lưu cùng hash để verify đúng cấu hình lúc tạo không?
- Thư viện có thay đổi mặc định, cách diễn giải tham số hoặc giới hạn đầu vào sau lần nâng cấp gần nhất không?
- Có hash dùng thuật toán hoặc tham số thấp hơn mà hệ thống vẫn cho phép xác minh không?
- Có giới hạn trên để dữ liệu hash bị sửa không thể yêu cầu KDF tiêu thụ tài nguyên vô hạn không?

Nếu thay đổi tham số, thực hiện benchmark trên phần cứng đại diện, đo thời gian và bộ nhớ ở tải bình thường lẫn tải cao, sau đó đánh giá concurrency và năng lực worker. Mục tiêu là tăng chi phí chống đoán ngoại tuyến trong giới hạn vẫn phục vụ đăng nhập ổn định. Không tăng memory cost hoặc time cost chỉ dựa trên một con số tham khảo mà chưa đo trên môi trường thực tế.

## 4. Rà soát salt, pepper và quản lý khóa

Salt cần được tạo ngẫu nhiên bằng nguồn ngẫu nhiên mật mã, riêng cho từng mật khẩu và được lưu cùng metadata hash. Trong kỳ rà soát, xác minh ứng dụng dùng API salt của thư viện đã chọn, định dạng hash giữ được salt và không có logic tự tạo salt bằng timestamp, ID người dùng hoặc PRNG không mật mã.

Nếu hệ thống dùng pepper, kiểm tra:

- Pepper nằm ngoài kho password hash và được lưu trong secret manager, KMS hoặc HSM phù hợp.
- Chỉ service/role cần thiết có quyền sử dụng pepper; quyền đọc hoặc thao tác khóa được rà soát định kỳ.
- Không có pepper hoặc key material trong source code, image, biến log, dump database hay evidence bundle.
- Có phiên bản hóa, audit trail, quy trình xoay vòng và cách xử lý hash gắn với pepper cũ.
- Có phương án ứng phó khi KMS/HSM không khả dụng hoặc khóa bị nghi lộ.

Xoay vòng pepper cần kế hoạch tương thích với hash hiện có. Vì hệ thống không thể khôi phục mật khẩu rõ từ hash, việc chuyển pepper thường cần thực hiện khi người dùng đăng nhập thành công và có mật khẩu đầu vào, hoặc theo quy trình đặt lại mật khẩu. Không xóa pepper cũ trước khi xác định các bản ghi còn phụ thuộc nó và hoàn tất kế hoạch chuyển đổi.

## 5. Đánh giá định dạng lưu và thư viện

Rà soát định dạng hash như một phần của khả năng duy trì lâu dài. Mỗi bản ghi cần chứa hoặc tham chiếu rõ thuật toán, phiên bản, tham số, salt và digest. Xác minh parser chỉ chấp nhận định dạng/thuật toán được hỗ trợ và kiểm tra tham số trong giới hạn chính sách trước khi chạy KDF.

Các câu hỏi nên đặt ra:

- Có định dạng legacy nào không còn được duy trì hoặc có parser không còn được hỗ trợ?
- Database có cột quá ngắn, collation hoặc tầng serialization có thể cắt cụt/biến đổi chuỗi hash không?
- Có sự khác nhau giữa định dạng trong repository, runtime và dữ liệu thực tế không?
- Phiên bản thư viện hiện tại có bản vá bảo mật và còn được nhà cung cấp duy trì không?
- Dependency có nguồn phát hành tin cậy, lockfile và quy trình cập nhật rõ ràng không?
- Nâng cấp thư viện có giữ khả năng verify các hash đã tạo trước đó không?

Khi cập nhật thư viện, kiểm tra release note, advisory và thay đổi hành vi parser/verify. Chạy test vector tổng hợp cho mọi định dạng đang hỗ trợ. Nếu thư viện ngừng hỗ trợ một định dạng cũ, cần lập lộ trình migration hoặc reset password có thời hạn; không xóa hỗ trợ đột ngột khi vẫn còn tài khoản phụ thuộc.

## 6. Rà soát hash legacy và tiến độ rehash

Hash legacy là các bản ghi dùng thuật toán, phiên bản hoặc tham số không còn là cấu hình mục tiêu. Lập báo cáo phân bố theo thuật toán và policy version để biết số lượng còn lại, tốc độ chuyển đổi và nhóm tài khoản chưa được nâng cấp.

Một quy trình nâng cấp điển hình:

1. Khi đăng nhập, xác minh mật khẩu bằng định dạng cũ còn được hỗ trợ.
2. Sau khi xác minh thành công, kiểm tra `needs_rehash` so với chính sách hiện hành.
3. Nếu cần, tạo hash mới từ mật khẩu rõ vừa được người dùng nhập, dùng salt mới và tham số hiện hành.
4. Cập nhật bản ghi có điều kiện để không ghi đè thay đổi mật khẩu xảy ra đồng thời.
5. Ghi metric tổng hợp về kết quả rehash và cập nhật phân bố hash.
6. Đặt mốc kết thúc hỗ trợ cho định dạng cũ và xác định cách xử lý tài khoản không hoạt động.

Không thể chuyển đổi trực tiếp hash cũ sang hash mới nếu không có mật khẩu gốc. Với tài khoản lâu không đăng nhập, đánh giá thời hạn tương thích và phương án yêu cầu đặt lại mật khẩu. Nếu thuật toán cũ quá yếu hoặc định dạng có lỗi nghiêm trọng, có thể cần biện pháp khẩn cấp thay vì tiếp tục chờ đăng nhập tự nhiên.

Theo dõi tối thiểu:

- Tổng số hash theo thuật toán và phiên bản chính sách.
- Tỷ lệ hash legacy trên tổng số tài khoản có credential.
- Số lượt rehash thành công, thất bại và bị bỏ qua.
- Số tài khoản chưa hoạt động còn phụ thuộc định dạng cũ.
- Thời gian dự kiến để hoàn tất migration theo tốc độ hiện tại.

Không dùng email, user ID, hash, salt hoặc token làm nhãn metric. Báo cáo theo nhóm và số liệu tổng hợp để tránh lộ dữ liệu cá nhân và cardinality quá cao.

## 7. Rà soát hiệu năng và năng lực phục vụ

Chi phí KDF phải đủ cao để làm chậm đoán mật khẩu ngoại tuyến nhưng không làm máy chủ cạn tài nguyên khi nhiều người đăng nhập đồng thời. Đánh giá cả thời gian thực thi và bộ nhớ, đặc biệt với Argon2id và scrypt.

| Chỉ số | Câu hỏi rà soát |
|---|---|
| Verify latency p50/p95/p99 | Độ trễ có nằm trong mục tiêu dịch vụ và có tăng sau thay đổi không? |
| CPU và memory | Có worker nào bão hòa, swap hoặc OOM không? |
| Số verify đồng thời | Concurrency có phù hợp memory cost và giới hạn worker không? |
| Queue depth và timeout | Hàng đợi có tăng kéo dài hoặc làm người dùng không thể đăng nhập không? |
| Rate limit decisions | Request bất thường có bị giới hạn trước khi chạy KDF không? |
| Error rate | Có lỗi từ thư viện, kho hash, KMS/HSM hoặc cập nhật rehash không? |

Rà soát vị trí áp dụng rate limit và giới hạn tổng số phép verify đồng thời. Request bị chặn nên bị từ chối trước khi thực hiện phép băm tốn tài nguyên. Kiểm tra nhiều chiều theo tài khoản, nguồn gửi và toàn dịch vụ; chỉ giới hạn theo IP có thể không phát hiện tấn công phân tán, còn chỉ giới hạn theo tài khoản có thể bị lợi dụng để khóa tài khoản người khác.

Nếu latency tăng, đối chiếu thời điểm thay đổi KDF, rollout, phần cứng, autoscaling, lưu lượng và dependency. Không tự ý giảm tham số KDF trong production chỉ để giảm tải. Nếu cần thay đổi khẩn cấp, ghi nhận rủi ro, phê duyệt, thời hạn và kế hoạch phục hồi tham số bảo vệ.

## 8. Rà soát toàn bộ luồng xác thực

Đánh giá password hashing trong bối cảnh ứng dụng sử dụng nó. Một KDF phù hợp không đủ nếu luồng đăng nhập có thể bị bỏ qua, rò rỉ thông tin hoặc cấp session không an toàn.

Kiểm tra các bước:

- Đăng ký và đổi mật khẩu gọi đúng hàm tạo hash với cấu hình hiện hành.
- Đăng nhập dùng hàm verify của thư viện; không so sánh hash tự xây dựng hoặc dùng mã hóa có thể đảo ngược.
- Thông báo lỗi không tiết lộ tài khoản có tồn tại hay không.
- Rate limit, MFA và cơ chế phát hiện bất thường hoạt động trên các endpoint đăng nhập, khôi phục và tích hợp liên quan.
- Session ID được xoay sau xác thực hoặc nâng quyền; quy trình thu hồi session/token có thể được thực hiện khi credential bị lộ.
- Quy trình reset password dùng token một lần, có thời hạn và không ghi token vào log.
- Các endpoint phụ, API cũ, mobile API và luồng SSO không bỏ qua kiểm soát đã phê duyệt.
- Log và telemetry không chứa mật khẩu, hash đầy đủ, pepper, cookie hoặc bearer token.

Thử nghiệm trên môi trường kiểm thử bằng tài khoản giả. Nếu phát hiện đường xác thực bỏ qua rate limit hoặc dùng một chính sách hash cũ ngoài dự kiến, ghi nhận như một phát hiện cần xử lý và xác định phạm vi tài khoản/endpoint bị ảnh hưởng.

## 9. Rà soát quyền truy cập, giám sát và ứng phó sự cố

Kiểm tra ai có quyền đọc kho credential, thay đổi cấu hình KDF, truy cập pepper, triển khai dịch vụ và xuất audit log. Tách biệt quyền phát triển, phê duyệt, triển khai và quản trị dữ liệu nhạy cảm khi phù hợp. Xác nhận quyền tạm thời được thu hồi sau khi hoàn thành nhiệm vụ.

Đánh giá dashboard và cảnh báo có bao phủ các tín hiệu sau không:

- Tỷ lệ lỗi nội bộ khi verify tăng hoặc xuất hiện parse failure.
- Độ trễ p95/p99, số verify đồng thời, hàng đợi và OOM của worker KDF.
- Lỗi đọc/ghi kho hash và lỗi truy cập pepper/KMS/HSM.
- Tỷ lệ rate limit, thất bại đăng nhập và hành vi credential stuffing bất thường.
- Rehash thất bại hoặc tỷ lệ hash legacy không giảm theo kế hoạch.
- Mất metric, exporter hoặc pipeline audit.

Kiểm tra runbook xử lý hash database bị lộ, pepper bị lộ, session/token bị đánh cắp, thư viện KDF có lỗ hổng và sự cố cạn tài nguyên. Diễn tập ít nhất các bước xác định phạm vi, thu hồi session/token, đổi hoặc đặt lại mật khẩu khi cần, bảo vệ evidence, thông báo người dùng và xác nhận hệ thống đã phục hồi.

## 10. Quy trình thực hiện một kỳ rà soát

Một kỳ rà soát có thể triển khai theo trình tự sau:

1. **Mở kỳ rà soát:** xác định phạm vi, người chịu trách nhiệm, thời gian, trigger và yêu cầu cần đối chiếu.
2. **Thu thập dữ liệu:** lấy policy, cấu hình runtime, dependency, metric, test report và audit evidence đã làm sạch.
3. **Đối chiếu:** so sánh cấu hình thực tế với chính sách, kiểm tra thuật toán, tham số, salt/pepper, định dạng và phiên bản thư viện.
4. **Đánh giá vận hành:** xem hiệu năng, concurrency, rate limit, lỗi xác minh, rehash và hash legacy.
5. **Kiểm tra kiểm soát:** rà soát quyền, logging, cảnh báo, retention và runbook sự cố.
6. **Phân loại phát hiện:** ghi mức độ, phạm vi, bằng chứng, tác động và nguyên nhân có thể.
7. **Lập kế hoạch xử lý:** gán owner, deadline, biện pháp tạm thời, phương án rollout/rollback và tiêu chí đóng.
8. **Phê duyệt và lưu hồ sơ:** người có thẩm quyền xác nhận kết quả, ngoại lệ và rủi ro chấp nhận.
9. **Theo dõi đến khi đóng:** kiểm tra bằng chứng khắc phục, cập nhật trạng thái và đưa phát hiện tồn đọng sang kỳ kế tiếp.

Không đánh dấu một phát hiện đã đóng chỉ vì pull request đã merge. Cần xác minh thay đổi đã triển khai đúng môi trường, cấu hình runtime đã khớp và kiểm thử sau triển khai đã đạt.

## 11. Mẫu biên bản rà soát

Có thể dùng mẫu sau để lưu kết quả. Các trường trong ngoặc vuông phải được điền bằng dữ liệu thực tế đã xác minh.

```yaml
review:
  id: "[review-id]"
  service: "[authentication-service]"
  environment: "[production/staging]"
  period: "[period]"
  reviewed_at: "[UTC timestamp]"
  owner: "[responsible team/person]"
  trigger: "[scheduled/change/incident/advisory]"
scope:
  algorithms_reviewed:
    - argon2id
    - bcrypt
    - scrypt
    - pbkdf2
  runtime_versions: "[service and library versions]"
  policy_version: "[approved policy version]"
findings:
  - id: "[finding-id]"
    severity: "[critical/high/medium/low]"
    description: "[verified finding]"
    evidence: "[evidence reference]"
    owner: "[action owner]"
    due_date: "[date]"
    status: "[open/in-progress/closed]"
decisions:
  parameter_change_required: "[yes/no and rationale]"
  legacy_migration_required: "[yes/no and scope]"
  exceptions: "[approved exceptions or none]"
approval:
  reviewer: "[reviewer]"
  approver: "[approver]"
  approved_at: "[UTC timestamp]"
next_review:
  date_or_trigger: "[date or event]"
```

Đây là mẫu hồ sơ, không phải kết quả rà soát đã thực hiện. Không điền giá trị suy đoán hoặc dùng ví dụ làm bằng chứng production. Tài liệu cần liên kết tới report, commit, deployment ID, dashboard và test run tương ứng; các tham chiếu phải cho phép người kiểm tra truy xuất đúng nguồn.

## 12. Đánh giá và ưu tiên phát hiện

Phân loại phát hiện theo tác động và khả năng khai thác, không chỉ theo số lượng lỗi. Một hash dùng thuật toán nhanh hoặc thiếu salt riêng có thể là rủi ro cao nếu kho credential có khả năng bị truy cập. Một cảnh báo latency nhỏ nhưng kéo dài có thể trở thành vấn đề sẵn sàng dịch vụ khi lưu lượng tăng.

| Mức độ | Ví dụ | Cách xử lý |
|---|---|---|
| Critical | Pepper hoặc credential store bị lộ; thuật toán lưu mật khẩu không an toàn trên diện rộng; xác thực bị vô hiệu hóa | Kích hoạt quy trình sự cố, ngăn truy cập tiếp diễn và xử lý ngay theo kế hoạch ứng phó |
| High | Tham số KDF thấp hơn chính sách, parser cho phép tham số không giới hạn, endpoint xác thực bỏ qua rate limit | Đặt thời hạn khắc phục ngắn, biện pháp tạm thời và xác minh sau triển khai |
| Medium | Migration hash legacy chậm, alert thiếu một tín hiệu, quyền truy cập chưa được rà soát đầy đủ | Lập kế hoạch có owner/deadline và theo dõi tới kỳ tiếp theo |
| Low | Tài liệu chưa cập nhật, metadata evidence thiếu trường không ảnh hưởng trực tiếp tới bảo vệ | Bổ sung trong chu kỳ quản lý tài liệu và kiểm soát |

Mức độ cụ thể phải theo quy trình phân loại rủi ro của tổ chức. Nếu chấp nhận ngoại lệ, ghi người phê duyệt, lý do, rủi ro còn lại, kiểm soát bù, thời hạn hết hiệu lực và điều kiện xem xét lại. Ngoại lệ không nên tự động kéo dài qua các kỳ rà soát.

## 13. Tiêu chí hoàn tất một kỳ rà soát

Một kỳ rà soát có thể được xem là hoàn tất khi:

- Phạm vi, trigger, thời gian, owner và phiên bản chính sách được ghi rõ.
- Thuật toán, phiên bản thư viện và tham số runtime đã được đối chiếu với chính sách.
- Salt, pepper và quyền truy cập khóa được kiểm tra theo thiết kế thực tế.
- Định dạng lưu, parser, giới hạn tham số và khả năng tương thích hash legacy được đánh giá.
- Benchmark và số liệu production cho thấy KDF vẫn đáp ứng mục tiêu bảo mật và năng lực phục vụ.
- Tiến độ rehash, lỗi verify, rate limit và các endpoint xác thực phụ đã được xem xét.
- Logging, cảnh báo, retention, quyền truy cập và runbook sự cố đã được rà soát.
- Mọi phát hiện có mức độ, evidence, owner, deadline và tiêu chí đóng.
- Ngoại lệ được phê duyệt có thời hạn và kiểm soát bù phù hợp.
- Kết quả được lưu trong kho evidence có kiểm soát và có lịch hoặc trigger cho kỳ tiếp theo.

Rà soát định kỳ biến chính sách password hashing thành một kiểm soát sống theo sự thay đổi của hệ thống. Khi kết quả được gắn với cấu hình runtime, số liệu vận hành và hành động có người chịu trách nhiệm, tổ chức có thể duy trì khả năng chống đoán mật khẩu ngoại tuyến mà vẫn bảo đảm luồng đăng nhập hoạt động ổn định.
