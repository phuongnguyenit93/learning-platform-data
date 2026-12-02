# Control password hashing

## Mục tiêu

Sau bài này, bạn có thể mô tả một control bảo vệ mật khẩu đã lưu, xác định bằng chứng cần thu thập để chứng minh control được thiết kế và vận hành hiệu quả, chuẩn bị evidence package an toàn cho kiểm toán, và xử lý các ngoại lệ như hash cũ, tham số yếu hoặc hệ thống dùng định dạng không còn được hỗ trợ.

Trong module SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING, control này tập trung vào cách lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến. Bằng chứng phải giúp người đánh giá xác nhận thuật toán, salt, tham số, quy trình xác minh và nâng cấp hash đang được kiểm soát; đồng thời không tạo thêm bản sao mật khẩu hay hash thật trong hồ sơ kiểm toán.

## 1. Control password hashing bảo vệ điều gì?

Control password hashing là tập hợp chính sách, cấu hình kỹ thuật, quy trình vận hành và hoạt động giám sát nhằm bảo đảm mật khẩu người dùng được lưu dưới dạng hash phù hợp. Khi kẻ tấn công đọc được cơ sở dữ liệu credential, họ không thể giải mã trực tiếp giá trị đã lưu để lấy lại mật khẩu. Họ vẫn có thể thử các phỏng đoán ngoại tuyến, vì vậy control cần làm cho mỗi lần thử tốn chi phí đáng kể và giảm khả năng nhiều tài khoản dùng chung một giá trị hash.

Một control tốt cần đạt các mục tiêu sau:

- Mật khẩu được xử lý bằng password hashing chuyên dụng có chi phí tính toán hoặc bộ nhớ phù hợp.
- Mỗi mật khẩu được tạo salt ngẫu nhiên riêng; salt được lưu cùng hash hoặc trong định dạng có thể khôi phục để xác minh.
- Thuật toán, biến thể và tham số được định nghĩa trong chính sách được phê duyệt, có phiên bản và có thể kiểm tra.
- Luồng xác minh sử dụng thư viện tin cậy, so sánh an toàn và xử lý lỗi định dạng có kiểm soát.
- Hash cũ được nhận diện, theo dõi và nâng cấp theo kế hoạch; việc thay đổi chính sách có kiểm soát.
- Quyền đọc cơ sở dữ liệu credential, bản sao lưu, bản export và hệ thống bí mật được giới hạn.
- Log, báo cáo và evidence package không làm lộ mật khẩu, hash, salt, pepper hoặc token.
- Có bằng chứng định kỳ cho thấy các yêu cầu trên đang được thực hiện trong môi trường thực tế.

Password hashing khác với mã hóa thông thường. Mã hóa được thiết kế để khôi phục dữ liệu gốc khi có khóa giải mã; password hashing được thiết kế để xác minh một phỏng đoán bằng cách tính lại giá trị tương ứng. Không lưu mật khẩu bằng mã hóa có thể giải mã thay cho password hashing. Cũng không dùng hàm hash nhanh tổng quát như SHA-256 đơn lẻ để lưu mật khẩu vì tốc độ cao khiến kẻ tấn công thử được rất nhiều phỏng đoán.

## 2. Xác định phạm vi control

Trước khi lập hồ sơ tuân thủ, phải xác định rõ control áp dụng cho hệ thống nào và dữ liệu nào. Phạm vi thường bao gồm dịch vụ đăng ký và đăng nhập, API xác minh mật khẩu, bảng credential, kho lưu trữ, replica, backup, pipeline export, công cụ hỗ trợ vận hành và môi trường triển khai.

Nếu một ứng dụng dùng nhà cung cấp danh tính bên ngoài, cần ghi rõ ranh giới trách nhiệm. Ứng dụng có thể không lưu mật khẩu, nhưng vẫn phải chứng minh cách tích hợp, cách chuyển tiếp xác thực, cấu hình MFA, quản lý token và việc đánh giá nhà cung cấp theo quy định nội bộ. Không đưa hệ thống bên ngoài vào phạm vi control nội bộ nếu tổ chức không vận hành nó; thay vào đó lưu bằng chứng phù hợp về trách nhiệm và giám sát nhà cung cấp.

Một bảng phạm vi nên có tối thiểu:

| Trường | Nội dung cần xác định |
|---|---|
| Hệ thống và môi trường | Tên dịch vụ, production/staging, vùng triển khai và tài khoản cloud liên quan |
| Kho credential | Database, bảng hoặc collection, replica, backup và nơi lưu bản export |
| Nhóm tài khoản | Người dùng, quản trị viên, tài khoản dịch vụ có mật khẩu và tài khoản legacy |
| Luồng xác thực | Đăng ký, đăng nhập, đổi mật khẩu, reset, import và migration |
| Chủ sở hữu control | Nhóm chịu trách nhiệm kỹ thuật và người phê duyệt chính sách |
| Chu kỳ đánh giá | Tần suất kiểm tra cấu hình, quyền truy cập, inventory và ngoại lệ |
| Ranh giới bên ngoài | IdP, dịch vụ xác thực thuê ngoài hoặc hệ thống tích hợp |

Không chỉ kiểm tra bảng dữ liệu chính. Một bản dump cũ, replica có quyền đọc rộng hoặc file export nằm trong bucket chia sẻ có thể làm mất hiệu lực của nhiều biện pháp bảo vệ ở tầng ứng dụng.

## 3. Định nghĩa chính sách hash được phê duyệt

Chính sách phải mô tả đầy đủ cách tạo và xác minh hash. Tên thuật toán đơn lẻ chưa đủ để xác định mức bảo vệ. Ví dụ, hai bản ghi bcrypt có cost khác nhau có chi phí xác minh khác nhau; hai bản ghi Argon2id có memory cost hoặc time cost khác nhau cũng có mức bảo vệ và yêu cầu tài nguyên khác nhau.

| Thành phần chính sách | Yêu cầu cần ghi nhận |
|---|---|
| Thuật toán | Thuật toán password hashing được phép, ví dụ Argon2id, scrypt, bcrypt hoặc PBKDF2 |
| Biến thể và phiên bản | Biến thể cụ thể và phiên bản định dạng/thuật toán được thư viện hỗ trợ |
| Tham số | Memory cost, time cost, parallelism, cost factor, số vòng lặp, PRF và độ dài đầu ra tùy thuật toán |
| Salt | Được sinh ngẫu nhiên bằng nguồn ngẫu nhiên mật mã, đủ độ dài theo thư viện và duy nhất cho từng hash |
| Định dạng lưu trữ | Có thể nhận diện thuật toán, tham số, salt và digest để xác minh về sau |
| Mã chính sách | Mã phiên bản bất biến, ví dụ `pwd-v3`, gắn với một cấu hình cụ thể |
| Pepper (nếu có) | Cách lưu, cấp quyền, xoay vòng và khôi phục bí mật bên ngoài database |
| Quy trình nâng cấp | Điều kiện rehash, cách xử lý tài khoản không hoạt động và thời điểm ngừng hỗ trợ định dạng cũ |

Argon2id thường là lựa chọn ưu tiên cho hệ thống mới khi thư viện và môi trường hỗ trợ. scrypt là lựa chọn memory-hard khác. bcrypt và PBKDF2 có thể xuất hiện trong hệ thống hiện hữu hoặc trong môi trường có yêu cầu tương thích cụ thể. Mỗi lựa chọn phải được đánh giá theo tham số, thư viện, môi trường vận hành và yêu cầu tuân thủ đang áp dụng. Không coi tên thuật toán là bằng chứng duy nhất rằng control đạt yêu cầu.

Tham số cần được benchmark trên phần cứng gần với production. Đo thời gian tạo hash và xác minh, p95/p99, mức sử dụng CPU và bộ nhớ khi có tải đồng thời. Với Argon2id và scrypt, bộ nhớ trên mỗi phép xác minh ảnh hưởng trực tiếp đến số request có thể xử lý song song. Với bcrypt và PBKDF2, cost hoặc số vòng lặp ảnh hưởng mạnh đến CPU. Chọn ngân sách đủ bảo vệ nhưng vẫn đáp ứng tải dịch vụ; lưu kết quả benchmark, cấu hình máy và ngày đo để người đánh giá có thể hiểu căn cứ lựa chọn.

Không thay đổi tham số của một mã chính sách đã phát hành mà không lưu dấu vết. Khi cấu hình thay đổi, tạo mã chính sách mới hoặc một bản ghi phiên bản mới trong registry. Ví dụ `pwd-v3` luôn phải trỏ tới cùng một tập thuật toán và tham số trong suốt thời gian áp dụng. Điều này giúp báo cáo inventory, log xác minh và evidence của các kỳ kiểm toán có thể so sánh.

## 4. Các yêu cầu kỹ thuật phải kiểm soát

**Tạo hash.** Dùng API của thư viện password hashing đã được phê duyệt. Để thư viện sinh salt bằng bộ sinh số ngẫu nhiên mật mã; không dùng timestamp, username, ID tài khoản hoặc salt cố định. Mỗi mật khẩu mới hoặc mỗi lần đổi mật khẩu phải tạo salt mới. Không tự thiết kế định dạng mật mã nếu thư viện đã cung cấp định dạng chuẩn có thể tự mô tả.

**Lưu trữ.** Chỉ lưu hash và thông tin cần thiết để xác minh. Định dạng lưu trữ phải bảo toàn thuật toán, tham số và salt. Nếu metadata chính sách được lưu ở cột riêng để truy vấn nhanh, cập nhật metadata cùng hash trong một transaction và có kiểm tra tính nhất quán. Giới hạn quyền đọc bảng credential và các bản sao; mã ứng dụng chỉ được cấp quyền cần thiết.

**Xác minh.** Dùng hàm verify của cùng thư viện hoặc một thư viện tương thích đã được kiểm tra. Không tự viết phép so sánh digest thông thường. Thư viện phải xử lý phép so sánh an toàn và định dạng hash. Kiểm tra lỗi parse, thuật toán không hỗ trợ và tham số vượt giới hạn để request không thể ép dịch vụ tiêu tốn tài nguyên không kiểm soát.

**Pepper.** Pepper là lớp bí mật bổ sung tùy chọn, được giữ ngoài cơ sở dữ liệu, chẳng hạn trong secret manager hoặc HSM. Pepper không thay thế salt, thuật toán password hashing hay quyền truy cập database. Chính sách phải mô tả cách ứng dụng lấy pepper, quyền truy cập, xoay vòng, backup và xử lý khi pepper bị lộ. Nếu không dùng pepper, ghi rõ control dựa vào salt và password hashing có chi phí cao; không tạo một yêu cầu pepper giả định nếu tiêu chuẩn hoặc chính sách nội bộ không bắt buộc.

**Nâng cấp.** Khi xác minh thành công, ứng dụng có thể kiểm tra hash có cần nâng cấp theo chính sách hiện tại hay không. Nếu cần, tạo hash mới từ mật khẩu vừa xác minh và cập nhật có điều kiện để tránh ghi đè thay đổi mật khẩu đồng thời. Không thể nâng cấp đúng cách bằng cách băm lại chuỗi hash cũ vì ứng dụng không có mật khẩu gốc. Với tài khoản không hoạt động, phải có kế hoạch riêng như yêu cầu reset theo mức rủi ro hoặc thời hạn hỗ trợ phiên bản.

**Vận hành.** Rate limit và kiểm soát tải đăng nhập giúp bảo vệ dịch vụ khỏi lạm dụng trực tuyến. Theo dõi độ trễ, lỗi xác minh, lỗi định dạng, số hash theo chính sách và tỷ lệ rehash. Những kiểm soát này bổ trợ cho password hashing; chúng không thay thế việc lưu hash đúng cách.

## 5. Bằng chứng cần có cho từng phần của control

Một hồ sơ tuân thủ có thể kết hợp tài liệu thiết kế, cấu hình, kết quả kiểm thử, báo cáo vận hành, lịch sử thay đổi và bằng chứng quản lý quyền. Mỗi tài liệu phải chứng minh một khẳng định cụ thể.

| Mục tiêu control | Bằng chứng phù hợp | Điều người đánh giá cần xác nhận |
|---|---|---|
| Có chính sách được phê duyệt | Password hashing standard, registry phiên bản, quyết định phê duyệt | Thuật toán, tham số, phạm vi và chủ sở hữu được xác định |
| Cấu hình đang triển khai khớp chính sách | Cấu hình runtime đã làm sạch, manifest release, thông tin phiên bản thư viện | Môi trường thực tế dùng đúng policy ID và dependency được phê duyệt |
| Salt được tạo đúng cách | Tài liệu thư viện, kiểm thử sinh hash, báo cáo aggregate về salt | Salt được sinh ngẫu nhiên và không dùng chung giữa các bản ghi |
| Xác minh an toàn | Test report cho mật khẩu đúng/sai, lỗi định dạng và luồng verify | Mật khẩu đúng được chấp nhận, sai bị từ chối, lỗi được xử lý an toàn |
| Tham số đáp ứng yêu cầu | Benchmark có ngày đo, cấu hình máy và tải thử | Chi phí tính toán phù hợp với ngân sách và mục tiêu bảo mật |
| Hash cũ được quản lý | Inventory theo policy, kế hoạch migration, báo cáo rehash | Phiên bản yếu được nhận diện và giảm theo kế hoạch |
| Quyền truy cập được giới hạn | Access review, IAM/DB role, audit truy cập | Chỉ danh tính cần thiết được đọc hoặc thay đổi credential |
| Log không làm lộ bí mật | Logging schema, cấu hình redaction, kiểm thử log | Không có password, hash, salt, pepper, token hoặc OTP trong log |
| Thay đổi có kiểm soát | Pull request, change ticket, approval, release record | Thay đổi chính sách được xem xét, phê duyệt và có thể truy vết |
| Backup và incident được quản lý | Backup access review, restore test, incident record | Bản sao credential được bảo vệ và sự cố được xử lý có bằng chứng |

Bằng chứng nên có ngày, môi trường, hệ thống nguồn, người thu thập, người xem xét, phạm vi và kết quả. Một ảnh chụp màn hình không có timestamp hoặc không cho biết môi trường nào thường không đủ để chứng minh cấu hình production. Một tài liệu chính sách được ký duyệt chứng minh control được thiết kế; nó chưa chứng minh ứng dụng production đang thực thi đúng chính sách đó.

## 6. Phân biệt hiệu lực thiết kế và hiệu lực vận hành

**Hiệu lực thiết kế (design effectiveness)** trả lời câu hỏi: nếu control được thực hiện đúng như mô tả, nó có xử lý được rủi ro không? Bằng chứng thường là chính sách, threat model, kiến trúc, lựa chọn thuật toán, tiêu chí tham số, trách nhiệm và quy trình xử lý ngoại lệ.

**Hiệu lực vận hành (operating effectiveness)** trả lời câu hỏi: trong kỳ được kiểm toán, control có thực sự hoạt động nhất quán không? Bằng chứng thường là cấu hình production, log sự kiện đã làm sạch, kết quả test định kỳ, inventory, access review, change record và mẫu giao dịch thực tế.

| Câu hỏi của auditor | Design evidence | Operating evidence |
|---|---|---|
| Thuật toán nào được phép? | Chính sách và registry được phê duyệt | Cấu hình runtime và inventory theo thuật toán |
| Tham số được chọn thế nào? | Tiêu chí lựa chọn và benchmark phê duyệt | Hash policy thực tế và kết quả đo độ trễ/tài nguyên |
| Salt có được tạo riêng? | Thiết kế sử dụng API sinh salt của thư viện | Test report và số liệu aggregate về bản ghi |
| Hash cũ được nâng cấp ra sao? | Quy trình rehash và thời hạn xử lý | Số lượng hash cũ, số lần rehash và lỗi cập nhật |
| Ai có thể đọc credential? | Ma trận vai trò và quy tắc phân quyền | Access review, danh sách quyền hiện tại và audit truy cập |
| Log có bảo vệ bí mật? | Logging schema và danh sách trường cấm | Kết quả kiểm tra log ở các luồng đăng nhập thực tế |

Đừng dùng một tài liệu thiết kế để thay thế bằng chứng vận hành. Ngược lại, vài dòng log thành công cũng không chứng minh toàn bộ thiết kế đủ an toàn. Kết luận kiểm toán nên chỉ rõ bằng chứng nào hỗ trợ từng phần của control và phần nào chưa có bằng chứng.

## 7. Thu thập evidence package an toàn

Thực hiện thu thập theo một quy trình nhất quán:

1. **Chốt yêu cầu và kỳ kiểm toán.** Xác định control ID, yêu cầu cần chứng minh, hệ thống, môi trường, thời gian và định dạng evidence được chấp nhận.
2. **Xác định nguồn chuẩn.** Chọn nơi lưu chính sách, registry, cấu hình runtime, repository, CI/CD, database audit, SIEM và hệ thống quản lý quyền.
3. **Thu thập bằng quyền tối thiểu.** Người thu thập chỉ được truy cập các nguồn cần thiết. Ưu tiên báo cáo aggregate, cấu hình đã làm sạch và test với tài khoản synthetic.
4. **Che dữ liệu nhạy cảm trước khi xuất.** Không export bảng credential hoặc log thô nếu chúng chứa bí mật. Kiểm tra cả metadata, URL, header, tên file và ảnh chụp.
5. **Ghi nguồn gốc.** Ghi thời điểm, môi trường, truy vấn hoặc phiên bản công cụ, người thu thập và phạm vi dữ liệu.
6. **Kiểm tra tính toàn vẹn.** Lưu evidence trong kho được kiểm soát truy cập; tạo checksum cho từng tệp và dùng cơ chế lưu trữ bất biến hoặc chữ ký nếu quy trình yêu cầu.
7. **Rà soát độc lập.** Người xem xét xác nhận nội dung liên quan, đủ phạm vi, không lộ bí mật và có thể tái lập.
8. **Đóng gói và lưu giữ.** Đánh số evidence, liên kết tới control, áp dụng thời hạn lưu và quyền truy cập theo chính sách.

Có thể tổ chức evidence register như sau:

| Evidence ID | Tên tài liệu | Kỳ dữ liệu | Nguồn | Người thu thập | Người duyệt | Trạng thái |
|---|---|---|---|---|---|---|
| `PH-001` | Password hashing policy | Phiên bản hiện hành | Policy repository | Security owner | Control owner | Approved |
| `PH-002` | Hash policy registry | Ngày chụp | Config repository | Platform team | Security reviewer | Reviewed |
| `PH-003` | Production configuration summary | Kỳ kiểm toán | Runtime config | SRE | Security reviewer | Reviewed |
| `PH-004` | Credential inventory summary | Ngày chụp | Aggregate report | Database owner | Control owner | Reviewed |
| `PH-005` | Password verify test report | Bản phát hành | CI test report | QA/Security | Engineering owner | Passed |
| `PH-006` | Hash benchmark | Ngày đo | Benchmark environment | Platform team | Security owner | Approved |
| `PH-007` | Database access review | Kỳ kiểm toán | IAM/DB audit | Database owner | Data owner | Reviewed |

Tên mã chỉ là ví dụ. Mỗi evidence ID cần trỏ tới một artifact cụ thể có quyền truy cập phù hợp; không ghi dữ liệu nhạy cảm trực tiếp vào bảng đăng ký.

## 8. Báo cáo inventory mà không xuất hash thật

Inventory cho biết hệ thống đang lưu bao nhiêu credential theo từng thuật toán, policy và trạng thái. Đây là bằng chứng quan trọng để chứng minh chính sách thực tế đang được dùng và các phiên bản cũ được kiểm soát.

Nếu metadata đã được chuẩn hóa trong database, có thể tạo báo cáo aggregate:

~~~sql
SELECT
    hash_scheme,
    hash_policy,
    COUNT(*) AS credential_count
FROM user_credentials
WHERE password_hash IS NOT NULL
GROUP BY hash_scheme, hash_policy
ORDER BY hash_scheme, hash_policy;
~~~

Nếu salt được lưu ở cột riêng, có thể kiểm tra số lượng salt khác nhau và bản ghi thiếu salt bằng truy vấn aggregate trong môi trường có kiểm soát:

~~~sql
SELECT
    hash_policy,
    COUNT(*) AS credential_count,
    COUNT(salt) AS records_with_salt,
    COUNT(DISTINCT salt) AS distinct_salts
FROM user_credentials
WHERE password_hash IS NOT NULL
GROUP BY hash_policy;
~~~

Chỉ xuất kết quả tổng hợp. Không xuất giá trị salt, digest hoặc password_hash. Nếu salt nằm bên trong định dạng hash tự mô tả, dùng parser của thư viện trong một tác vụ kiểm tra có quyền giới hạn để tính số liệu; không viết parser regex đơn giản hoặc dump chuỗi hash ra file. Nếu metadata policy và nội dung hash có thể lệch nhau, kiểm tra tính nhất quán bằng mã ứng dụng hoặc công cụ parser đã được kiểm chứng.

Khi diễn giải số liệu salt, phải xác định đúng mẫu số. `COUNT(DISTINCT salt)` bằng số bản ghi có salt là dấu hiệu phù hợp với tính duy nhất trong tập dữ liệu được kiểm tra; nó không tự chứng minh salt được sinh từ nguồn ngẫu nhiên mật mã. Muốn chứng minh nguồn sinh, cần thêm bằng chứng thiết kế, thư viện, cấu hình và kiểm thử. Nếu có tài khoản chứa nhiều credential hoặc nhiều bản ghi lịch sử, hãy định nghĩa rõ đơn vị đếm.

Inventory cần phân loại cả hash hiện tại, hash cũ còn được hỗ trợ, định dạng không nhận diện, bản ghi thiếu metadata và tài khoản nằm ngoài phạm vi. Ghi rõ thời điểm chụp và điều kiện lọc. So sánh giữa các kỳ để chứng minh hash cũ giảm, nhưng giải thích biến động do tài khoản mới, xóa tài khoản, reset mật khẩu hoặc thay đổi phạm vi.

## 9. Kiểm thử để chứng minh control hoạt động

Một bộ kiểm thử có thể dùng tài khoản synthetic trong môi trường kiểm thử được kiểm soát. Không cần tạo hoặc thu thập mật khẩu của người dùng thật để chứng minh luồng hoạt động.

| Trường hợp | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Tạo hash cho hai tài khoản thử nghiệm cùng mật khẩu | Hash khác nhau do salt riêng | Test assertion hoặc báo cáo aggregate |
| Xác minh đúng mật khẩu | Verify thành công | Test report |
| Xác minh mật khẩu sai | Verify thất bại | Test report |
| Hash có định dạng không hỗ trợ | Bị từ chối có kiểm soát và phát sinh sự kiện lỗi | Test report và log đã làm sạch |
| Hash cũ hợp lệ còn trong thời hạn hỗ trợ | Xác minh được bằng bộ kiểm tra tương thích | Compatibility test |
| Hash cũ sau khi xác minh đúng | Được đánh dấu cần rehash theo policy hiện tại | Test report và metric rehash |
| Mật khẩu sai với hash cũ | Không thực hiện rehash | Test report |
| Hai request cập nhật credential đồng thời | Không ghi đè thay đổi mật khẩu mới hơn | Concurrency test |
| Log xác thực | Không chứa password, hash, salt, pepper, token hoặc OTP | Log inspection report |

Kiểm thử cần ghi lại phiên bản code, thư viện, cấu hình, môi trường, thời gian chạy, kết quả và người xem xét. Nếu test thất bại, lưu issue hoặc ticket xử lý, chủ sở hữu, thời hạn và kết quả retest. Một ảnh chụp màn hình báo PASS không thay thế được test report có thể truy vết tới build hoặc commit.

Ngoài kiểm thử chức năng, thực hiện benchmark theo tải đại diện. Báo cáo nên tách thời gian hash và verify, p50/p95/p99, CPU, bộ nhớ, concurrency và giới hạn môi trường. Không dùng tham số benchmark làm cấu hình production cho tới khi có đánh giá và phê duyệt.

## 10. Quản lý thay đổi và ngoại lệ

Mọi thay đổi thuật toán, tham số, thư viện hoặc định dạng hash cần có change record. Hồ sơ thay đổi nên nêu lý do, rủi ro, phạm vi tài khoản ảnh hưởng, kết quả benchmark, kiểm thử tương thích, kế hoạch rollout, cách rollback và người phê duyệt.

Ngoại lệ thường gặp gồm:

- Ứng dụng cũ chỉ hỗ trợ thuật toán hoặc định dạng yếu hơn chính sách hiện tại.
- Tài khoản không hoạt động vẫn giữ hash cũ.
- Dữ liệu import có định dạng không nhận diện được.
- Tham số mới vượt ngân sách tài nguyên của một nhóm dịch vụ.
- Nhà cung cấp bên ngoài chưa cung cấp đủ bằng chứng kỹ thuật.

Mỗi ngoại lệ cần có mô tả, lý do, phạm vi, đánh giá rủi ro, biện pháp bù đắp, người chịu trách nhiệm, ngày phê duyệt, thời hạn hết hiệu lực và kế hoạch khắc phục. Không để ngoại lệ vô thời hạn hoặc coi việc ghi nhận ngoại lệ là đã xử lý rủi ro.

Ví dụ, nếu một dịch vụ legacy còn lưu bcrypt với cost thấp, báo cáo phải nêu số lượng tài khoản bị ảnh hưởng, dịch vụ sở hữu, khả năng xác minh hiện tại, kế hoạch rehash hoặc reset, biện pháp hạn chế truy cập và ngày dự kiến loại bỏ. Bằng chứng của kỳ tiếp theo phải cho thấy tiến độ thực tế. Không được ghi rằng hệ thống đã đạt chính sách mới khi inventory vẫn còn bản ghi yếu chưa được xử lý.

## 11. Bảo vệ tính toàn vẹn và chuỗi quản lý bằng chứng

Evidence package cũng là dữ liệu cần bảo vệ. Nếu một người có thể sửa tài liệu sau khi được duyệt mà không để lại dấu vết, người đánh giá khó tin tưởng nội dung. Áp dụng các biện pháp sau:

- Lưu trong kho có phân quyền theo vai trò, audit thao tác và phiên bản.
- Giữ bản gốc ở chế độ chỉ đọc hoặc bất biến khi quy trình yêu cầu.
- Tính checksum cho tệp bằng một hàm hash mật mã phù hợp, ví dụ SHA-256, để kiểm tra tệp có bị thay đổi sau khi thu thập.
- Ghi người tạo, người thu thập, người xem xét, thời điểm và nguồn gốc.
- Ghi rõ nội dung đã được redacted và lý do redaction.
- Giữ truy vấn hoặc script tạo báo cáo cùng phiên bản, nhưng kiểm tra để chúng không chứa thông tin bí mật.
- Áp dụng thời hạn lưu và quy trình hủy theo chính sách hồ sơ, quyền riêng tư và yêu cầu pháp lý.

Checksum SHA-256 ở đây dùng để kiểm tra tính toàn vẹn của tệp evidence; nó không phải thuật toán được đề xuất để lưu mật khẩu. Không nhầm hai mục đích này. Nếu evidence có thể chứa thông tin cá nhân hoặc dữ liệu bảo mật, giới hạn người xem và chỉ cung cấp phần tối thiểu cần thiết cho auditor.

Một manifest tối giản có thể như sau:

~~~json
{
  "evidence_id": "PH-004",
  "control_id": "PASSWORD-HASHING",
  "period": "2026-Q4",
  "system": "identity-api-production",
  "artifact": "credential-inventory-summary.csv",
  "source": "approved-aggregate-report",
  "captured_at": "2026-11-29T10:30:00Z",
  "captured_by": "security-operations",
  "reviewed_by": "control-owner",
  "scope": "active-password-credentials",
  "redaction": "aggregate-only; no password or hash values",
  "integrity_sha256": "<checksum-of-evidence-file>"
}
~~~

Các giá trị chỉ minh họa. Manifest không nên chứa password hash hoặc định danh người dùng trực tiếp. Checksum phải được tính trên đúng artifact sau khi redaction và lưu kèm artifact trong kho evidence được kiểm soát.

## 12. Chuẩn bị cho buổi kiểm toán

Trước khi cung cấp hồ sơ, người phụ trách control nên tự trả lời được các câu hỏi sau:

1. Chính sách nào đang áp dụng cho từng hệ thống trong phạm vi?
2. Mã policy trong registry ánh xạ tới thuật toán, biến thể và tham số cụ thể nào?
3. Làm thế nào để chứng minh cấu hình production khớp với chính sách được phê duyệt?
4. Salt được tạo và lưu thế nào? Bằng chứng nào chứng minh cơ chế sinh salt?
5. Các bản ghi cũ hoặc không nhận diện được đang chiếm bao nhiêu và có kế hoạch xử lý nào?
6. Ai có quyền đọc bảng credential, backup và bản export? Quyền đã được rà soát khi nào?
7. Các kiểm thử xác minh và rehash gần nhất chạy trên phiên bản nào, kết quả ra sao?
8. Có sự cố hoặc ngoại lệ nào trong kỳ? Chúng đã được xử lý và phê duyệt thế nào?
9. Evidence có thể tái lập, có nguồn gốc và không chứa bí mật không?

Nếu auditor yêu cầu một mẫu bản ghi hash thật, hãy làm rõ mục đích và phương án thay thế. Thông thường có thể cung cấp định dạng synthetic thể hiện thuật toán và tham số, cùng kết quả kiểm thử với tài khoản giả lập. Chỉ chia sẻ dữ liệu credential thật khi có căn cứ, phê duyệt, kênh bảo vệ và phạm vi tối thiểu theo quy trình của tổ chức. Không gửi bảng hash qua email hoặc đính kèm vào ticket thông thường.

## 13. Tình huống thực hành: chứng minh control sau khi nâng cấp chính sách

Một tổ chức chuyển dịch vụ đăng nhập từ `pwd-v2` sang `pwd-v3`. Auditor yêu cầu bằng chứng cho quý hiện tại rằng mật khẩu mới được tạo theo chính sách mới, hash cũ được quản lý và dữ liệu credential được bảo vệ.

Một evidence package hợp lý có thể gồm:

- Chính sách và registry cho `pwd-v2`, `pwd-v3`, kèm phê duyệt thay đổi.
- Kết quả benchmark và test tương thích cho thư viện, thuật toán và tham số mới.
- Manifest release và cấu hình production đã làm sạch, chứng minh dịch vụ đang tạo hash theo `pwd-v3`.
- Inventory aggregate tại đầu kỳ và cuối kỳ, phân loại số credential theo policy và định dạng.
- Báo cáo rehash thành công/thất bại, đối chiếu với thay đổi inventory.
- Kiểm thử xác minh mật khẩu đúng/sai, rehash chỉ sau xác minh thành công và cập nhật đồng thời.
- Database access review, backup access review và log kiểm tra quyền.
- Báo cáo kiểm tra log cho thấy không có mật khẩu, hash, salt, pepper hoặc token.
- Danh sách ngoại lệ còn mở, chủ sở hữu, biện pháp bù đắp và thời hạn xử lý.

Giả sử inventory cuối kỳ vẫn có 4% credential thuộc `pwd-v2`. Không thể kết luận control thất bại chỉ từ tỷ lệ này nếu chính sách cho phép hỗ trợ định dạng cũ trong giai đoạn chuyển đổi. Nhưng tổ chức phải chứng minh `pwd-v2` vẫn được xác minh an toàn trong thời gian cho phép, rehash hoạt động khi có đăng nhập hợp lệ, số lượng đang giảm hoặc có kế hoạch xử lý tài khoản không hoạt động, và thời hạn hỗ trợ đã được phê duyệt. Nếu không có kế hoạch hoặc chủ sở hữu, đây là khoảng trống control cần ghi nhận.

Kết luận kiểm toán nên phân biệt rõ: control được thiết kế ra sao, bằng chứng nào cho thấy nó vận hành, ngoại lệ nào còn tồn tại, rủi ro còn lại là gì và ai chịu trách nhiệm khắc phục. Không biến một báo cáo tổng hợp thành tuyên bố rằng mọi tài khoản đều đã được nâng cấp.

## 14. Checklist hoàn thiện hồ sơ

- [ ] Phạm vi control bao gồm ứng dụng, database, replica, backup và luồng export liên quan.
- [ ] Có chính sách được phê duyệt và registry policy bất biến.
- [ ] Thuật toán, biến thể, tham số, salt và định dạng lưu trữ được mô tả rõ.
- [ ] Có bằng chứng cấu hình production khớp chính sách hiện hành.
- [ ] Có test report cho tạo hash, xác minh, lỗi định dạng và rehash.
- [ ] Có benchmark phản ánh CPU, bộ nhớ, độ trễ và tải đồng thời.
- [ ] Có inventory aggregate và kế hoạch xử lý hash cũ.
- [ ] Có access review cho credential store, backup và bản export.
- [ ] Log và evidence package không chứa password, hash, salt, pepper, token hoặc OTP.
- [ ] Có change record, exception register, người phê duyệt và thời hạn xử lý.
- [ ] Evidence có nguồn gốc, timestamp, người thu thập, người duyệt và checksum.
- [ ] Có thể tái lập kết quả mà không phải xuất dữ liệu credential thật.

Một hồ sơ control password hashing tốt liên kết được chính sách với cấu hình thực tế, kết quả kiểm thử và số liệu vận hành trong cùng kỳ. Bằng chứng phải đủ để kiểm tra thuật toán, tham số, salt, xác minh, nâng cấp và quyền truy cập; đồng thời giữ cho mật khẩu và dữ liệu hash thật nằm trong các hệ thống được bảo vệ.
