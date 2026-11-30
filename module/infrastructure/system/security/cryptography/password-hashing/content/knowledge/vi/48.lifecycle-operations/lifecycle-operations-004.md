# Review policy

Chính sách password hashing quy định cách hệ thống tạo, lưu, xác minh và nâng cấp bộ kiểm tra mật khẩu. Chính sách cần được xem xét định kỳ và khi bối cảnh thay đổi, vì thuật toán, thư viện, phần cứng, tải đăng nhập và yêu cầu bảo mật đều có thể thay đổi theo thời gian. Một cấu hình từng đáp ứng mục tiêu có thể trở nên quá yếu, quá tốn tài nguyên hoặc không còn phù hợp với nền tảng mới.

Review policy là hoạt động quản trị có bằng chứng: xác định phạm vi, đánh giá rủi ro hiện tại, kiểm tra cấu hình thực tế, quyết định có cần thay đổi hay không, phê duyệt người chịu trách nhiệm và theo dõi việc triển khai đến khi hoàn tất. Kết quả có thể là giữ nguyên chính sách với lý do rõ ràng, tăng chi phí KDF, chuyển thuật toán, thay đổi quy trình nâng cấp hash, bổ sung kiểm soát vận hành hoặc lập kế hoạch loại bỏ cấu hình cũ.

## Phân biệt chính sách, tiêu chuẩn và cấu hình triển khai

Ba lớp tài liệu thường liên quan nhưng có mục đích khác nhau:

| Lớp | Câu hỏi cần trả lời | Ví dụ nội dung |
|---|---|---|
| Chính sách (policy) | Tổ chức yêu cầu điều gì và ai chịu trách nhiệm? | Mọi mật khẩu người dùng phải được xử lý bằng password KDF chuyên dụng; không lưu mật khẩu dạng rõ; thay đổi thuật toán cần được phê duyệt. |
| Tiêu chuẩn (standard) | Mức kỹ thuật tối thiểu được chấp nhận là gì? | Thuật toán được phép, yêu cầu salt, cách bảo vệ pepper, nguyên tắc chọn tham số và định dạng verifier. |
| Cấu hình (configuration) | Dịch vụ đang chạy với giá trị cụ thể nào? | Argon2id với phiên bản và bộ tham số được phê duyệt; mã phiên bản policy; giới hạn tài nguyên và timeout. |

Runbook mô tả cách vận hành thay đổi, xử lý lỗi, khôi phục và theo dõi. Bằng chứng review ghi lại dữ liệu đã xem xét, quyết định, người phê duyệt và kết quả triển khai. Không nên chỉ sửa một file cấu hình rồi xem đó là hoàn tất review: cấu hình cần truy xuất được về tiêu chuẩn và quyết định có thẩm quyền.

Phạm vi chính sách phải nói rõ loại thông tin xác thực nào được quản lý. Bài này tập trung vào mật khẩu người dùng do dịch vụ xác minh. API key, token, khóa dịch vụ và bí mật máy móc có vòng đời riêng; không tự động áp dụng password KDF cho mọi loại secret. Nếu một hệ thống dùng mật khẩu cho tài khoản dịch vụ, phải xác định riêng chủ sở hữu, cách cấp phát và cách xoay vòng.

## Khi nào cần review?

Nên đặt chu kỳ review theo mức độ rủi ro và yêu cầu quản trị của tổ chức. Chu kỳ thường kỳ giúp phát hiện thay đổi chậm; sự kiện kích hoạt giúp phản ứng khi giả định ban đầu không còn đúng. Một chính sách có thể quy định mốc review tối đa, đồng thời cho phép review sớm hơn khi xuất hiện các trigger sau:

- Có khuyến cáo mới hoặc phát hiện lỗ hổng ảnh hưởng đến thuật toán, thư viện, định dạng hash hay cách triển khai.
- Tiêu chuẩn bảo mật nội bộ, yêu cầu pháp lý, hợp đồng hoặc khung tuân thủ thay đổi.
- Hệ thống chuyển cloud, thay loại CPU, thay giới hạn RAM, thay container quota hoặc thay đổi đáng kể năng lực phần cứng.
- Lưu lượng đăng nhập, số lượng tài khoản hoặc mức đồng thời tăng khiến chi phí KDF ảnh hưởng đến SLO.
- Xuất hiện dấu hiệu dò đoán ngoại tuyến, rò rỉ verifier, chiếm quyền tài khoản hoặc sự cố liên quan đến pepper.
- Dịch vụ thêm nền tảng, vùng địa lý, nhà cung cấp danh tính hoặc luồng đăng nhập mới.
- Bắt đầu hỗ trợ mật khẩu dài hơn, Unicode, password manager hoặc thay đổi quy tắc xử lý đầu vào.
- Có kế hoạch nâng cấp runtime, framework, thư viện mật mã hoặc thay đổi định dạng lưu trữ.
- Tỷ lệ verifier cũ, tài khoản không hoạt động hoặc lỗi nâng cấp hash vượt ngưỡng đã định.
- Kết quả benchmark hoặc giám sát cho thấy cấu hình hiện tại không còn đạt mục tiêu bảo mật hay vận hành.

Không nên chờ đến kỳ review tiếp theo nếu phát hiện thuật toán hoặc phiên bản thư viện không còn được khuyến nghị. Khi có sự cố, review có thể chuyển thành đánh giá khẩn cấp với phạm vi hẹp, người phê duyệt rõ ràng và thời hạn xử lý cụ thể.

## Ai tham gia và ai phê duyệt?

Review cần có chủ sở hữu chính sách và đại diện của các nhóm hiểu rõ cả rủi ro lẫn tác động triển khai. Tùy quy mô tổ chức, một người có thể đảm nhiệm nhiều vai trò, nhưng quyết định và trách nhiệm vẫn cần được ghi nhận.

| Vai trò | Trách nhiệm trong review |
|---|---|
| Chủ sở hữu dịch vụ xác thực | Cung cấp kiến trúc, inventory, cấu hình thực tế, lưu lượng và kế hoạch rollout. |
| Nhóm bảo mật | Đánh giá threat model, thuật toán, tham số, salt, pepper, lỗ hổng và yêu cầu kiểm soát. |
| Nhóm nền tảng/SRE | Đánh giá CPU, RAM, concurrency, queue, SLO, giới hạn tài nguyên và khả năng phục hồi. |
| Nhóm phát triển | Xác nhận thư viện, parser, định dạng verifier, tương thích đầu vào và cách rehash. |
| Quản trị rủi ro/tuân thủ | Kiểm tra yêu cầu nội bộ, bằng chứng, ngoại lệ và thời hạn khắc phục. |
| Người phê duyệt | Chấp nhận rủi ro còn lại, phê duyệt tiêu chuẩn hoặc ngoại lệ theo thẩm quyền. |

Người viết đề xuất không nên tự phê duyệt ngoại lệ của chính mình nếu quy trình phân quyền yêu cầu kiểm soát độc lập. Review cũng cần người chịu trách nhiệm triển khai và người xác nhận hoàn tất; một quyết định không có owner và deadline thường sẽ không được thực hiện.

## Chuẩn bị dữ liệu trước khi đánh giá

Bắt đầu bằng inventory có thể kiểm chứng. Inventory nên mô tả trạng thái của verifier mà không xuất password, hash đầy đủ, salt, pepper hoặc dữ liệu có thể dùng để thử đoán. Thông tin hữu ích thường gồm:

- Dịch vụ, môi trường, vùng triển khai và hệ thống lưu trữ liên quan.
- Thuật toán, phiên bản định dạng, bộ tham số và phiên bản policy đang áp dụng.
- Số lượng tài khoản theo từng cấu hình verifier, trạng thái hoạt động và cohort cần migration.
- Cách sinh salt, độ dài salt, nguồn ngẫu nhiên và định dạng lưu salt.
- Có dùng pepper hay không; mã phiên bản khóa và nơi quản lý khóa, không đưa giá trị khóa vào báo cáo.
- Phiên bản thư viện, runtime, framework và dependency mật mã.
- Cách xử lý đầu vào: encoding, Unicode policy, giới hạn kích thước, hành vi với mật khẩu dài và quy tắc tương thích lịch sử.
- Cơ chế xác minh, dummy verify, rate limit, admission control và xử lý lỗi.
- Cơ chế rehash-on-login, cập nhật đồng thời, tài khoản không hoạt động và chính sách loại bỏ verifier cũ.
- Các chỉ số vận hành tổng hợp: latency, throughput, CPU, RAM, queue wait, timeout, lỗi và tác động lên login SLO.

Tách cấu hình mong muốn khỏi cấu hình thực tế. Chính sách có thể nói dịch vụ phải dùng profile mới, trong khi một số instance vẫn chạy image cũ hoặc một shard còn verifier theo profile trước. Cần kiểm tra cả mã nguồn, cấu hình triển khai, runtime và dữ liệu inventory để xác định trạng thái thực tế.

Không đưa dữ liệu bí mật vào tài liệu review. Nếu cần xác minh định dạng verifier, hãy dùng fixture tổng hợp hoặc bản ghi thử nghiệm có kiểm soát. Log, dashboard và export phục vụ review cũng phải loại bỏ password, token, hash đầy đủ, salt và pepper.

## Đánh giá thuật toán và tham số KDF

Review phải kiểm tra thuật toán có còn phù hợp với threat model và nền tảng triển khai hay không. Với hệ thống mới, Argon2id thường là lựa chọn ưu tiên khi thư viện và môi trường hỗ trợ tốt. scrypt có thể phù hợp khi cần KDF memory-hard và hệ thống đã hỗ trợ an toàn. bcrypt hoặc PBKDF2 có thể còn xuất hiện do tương thích, hệ sinh thái hoặc yêu cầu tiêu chuẩn cụ thể. Không chọn thuật toán chỉ vì benchmark một lần cho thấy nó nhanh nhất.

Mỗi thuật toán có cách điều chỉnh chi phí riêng:

| Thuật toán | Tham số cần review | Điểm cần xác nhận |
|---|---|---|
| Argon2id | Phiên bản, memory cost (m), time cost (t), parallelism (p), độ dài đầu ra | Mức tiêu thụ RAM, thời gian xác minh, giới hạn concurrency và profile được thư viện hỗ trợ. |
| scrypt | N, r, p, giới hạn bộ nhớ | Chi phí bộ nhớ và CPU, kiểm tra tràn số, giới hạn tài nguyên và tương thích thư viện. |
| bcrypt | Cost factor, phiên bản biến thể, cách mã hóa đầu vào | Chi phí tăng theo cost; giới hạn đầu vào phổ biến 72 byte và hành vi cụ thể của thư viện. |
| PBKDF2 | PRF, số vòng lặp, độ dài đầu ra | PRF được chọn, số vòng lặp hiện hành, yêu cầu tiêu chuẩn và benchmark trên phần cứng thực tế. |

Không so sánh trực tiếp con số cost giữa các thuật toán. Ví dụ, cost factor của bcrypt không cùng đơn vị với memory cost của Argon2id hay số vòng lặp PBKDF2. Review cần đánh giá từng profile theo chuẩn bảo mật hiện hành, khả năng chống dò đoán ngoại tuyến và chi phí trên hệ thống thực tế.

Đối với mỗi profile, cần trả lời:

1. Profile có đạt baseline bảo mật đã được tổ chức phê duyệt không?
2. Thư viện còn được duy trì và có hỗ trợ phiên bản/định dạng cần dùng không?
3. Tham số có được đặt từ cấu hình được kiểm soát, hay bị hard-code rải rác?
4. Giá trị đầu vào có bị cắt, chuẩn hóa hoặc biến đổi khác nhau giữa tạo hash và verify không?
5. Có giới hạn parser để một verifier độc hại hoặc hỏng không yêu cầu tài nguyên vô hạn không?
6. Hệ thống có đủ năng lực xử lý tải bình thường và tải đỉnh mà không bỏ qua kiểm soát bảo mật không?
7. Có kế hoạch nâng cấp verifier cũ khi người dùng đăng nhập hoặc khi có sự kiện đặt lại mật khẩu không?

Mức tham số mục tiêu phải lấy từ baseline đã phê duyệt và tài liệu đáng tin cậy hiện hành. Không sao chép một con số từ bài viết cũ mà không kiểm tra phiên bản thuật toán, thư viện, nền tảng và yêu cầu áp dụng. Khi baseline thay đổi, ghi lại lý do, nguồn tham chiếu, ngày đánh giá và phiên bản policy.

## Salt, pepper và định dạng verifier

Mỗi mật khẩu phải có salt ngẫu nhiên riêng, được tạo bằng bộ sinh số ngẫu nhiên mật mã an toàn. Salt không phải bí mật; nó thường được lưu cùng verifier để thuật toán có thể xác minh sau này. Review cần xác nhận salt không bị tái sử dụng giữa tài khoản, không được tạo từ username hoặc timestamp dễ đoán và không bị mất khi sao lưu/khôi phục.

Pepper là bí mật bổ sung tùy chọn, thường được bảo vệ tách khỏi cơ sở dữ liệu verifier bằng KMS, HSM hoặc kho bí mật có kiểm soát truy cập. Nếu sử dụng pepper, review cần kiểm tra:

- Khóa được quản lý bởi hệ thống nào, ai có quyền sử dụng và quyền truy cập được audit ra sao.
- Verifier hoặc metadata có thể xác định phiên bản pepper mà không tiết lộ khóa hay không.
- Quy trình xoay vòng, chuyển đổi phiên bản và xử lý khi KMS/HSM gián đoạn.
- Cách phục hồi sau mất khóa, backup, disaster recovery và phân tách môi trường.
- Tác động của pepper rotation lên người dùng không đăng nhập trong thời gian dài.

Không ghi pepper vào cùng cơ sở dữ liệu với verifier, không đưa giá trị khóa vào log hoặc tài liệu review. Nếu pepper bị lộ, cần đánh giá phạm vi ảnh hưởng và kế hoạch phản ứng; không giả định chỉ đổi khóa là mọi verifier cũ lập tức an toàn.

Verifier nên dùng định dạng tự mô tả hoặc có version rõ ràng, chứa đủ thông tin để xác minh và quyết định có cần rehash. Ví dụ, định dạng PHC có thể thể hiện thuật toán, tham số, salt và digest. Parser phải kiểm tra thuật toán trong allowlist, giới hạn kích thước và tham số trong miền hợp lệ trước khi cấp phát tài nguyên. Không tin mù quáng tham số đọc từ database: bản ghi hỏng hoặc bị sửa có thể yêu cầu lượng RAM/CPU quá lớn.

Review cần xác nhận hệ thống giữ được khả năng xác minh verifier cũ trong thời gian migration có kiểm soát, đồng thời không tạo mới verifier theo profile đã bị loại bỏ. Mọi profile cũ phải có owner, số lượng còn lại, tiêu chí loại bỏ và thời hạn xử lý.

## Đánh giá chi phí vận hành và khả năng chống lạm dụng

KDF chậm và tốn bộ nhớ giúp tăng chi phí dò đoán ngoại tuyến, nhưng cũng tiêu thụ tài nguyên khi người dùng đăng nhập hợp lệ. Kẻ tấn công có thể khai thác endpoint đăng nhập để buộc dịch vụ thực hiện nhiều lần verify. Review cần đánh giá bảo mật và năng lực vận hành cùng lúc.

Sử dụng benchmark đại diện cho môi trường triển khai thực tế. Đo riêng thời gian verify KDF và latency toàn bộ luồng đăng nhập. Theo dõi p50, p95, p99, throughput, CPU, RAM, queue wait, timeout và lỗi dưới tải đồng thời. Kiểm tra các cấu hình CPU quota, memory limit, autoscaling và sự khác biệt giữa môi trường staging với production.

Các kiểm soát cần được xem xét gồm:

- Rate limit theo tài khoản, IP, thiết bị hoặc tín hiệu rủi ro phù hợp; tránh phụ thuộc duy nhất vào IP vì NAT và mạng di động có thể gom nhiều người dùng.
- Admission control và giới hạn concurrency để KDF không chiếm hết worker hoặc bộ nhớ.
- Queue có giới hạn, timeout và hành vi từ chối có kiểm soát khi quá tải.
- Giới hạn độ dài đầu vào và kích thước verifier trước khi gọi KDF.
- Dummy verify hoặc biện pháp tương đương để giảm khác biệt thời gian gây account enumeration, với chi phí được tính vào capacity.
- Giám sát bất thường mà không ghi mật khẩu hoặc verifier nhạy cảm.
- Kiểm thử tải hỗn hợp gồm tài khoản dùng profile mới, verifier legacy, tài khoản không tồn tại và login thất bại.

Không giảm chi phí KDF âm thầm để chữa sự cố tải. Khi cần thay đổi, đánh giá rủi ro bảo mật, đặt thời hạn và xin phê duyệt theo quy trình. Trong sự cố quá tải, có thể điều chỉnh admission control, scale tài nguyên hoặc giới hạn lưu lượng theo runbook đã duyệt. Mọi thay đổi tham số cần có kiểm soát và bằng chứng.

## Xử lý đầu vào và tương thích mật khẩu

Password manager có thể tạo mật khẩu dài, ngẫu nhiên, có dấu cách và ký tự Unicode. Review cần kiểm tra dữ liệu được xử lý nhất quán trong toàn bộ vòng đời. Không trim khoảng trắng, đổi chữ hoa/thường, xóa ký tự đặc biệt hoặc cắt chuỗi nếu chính sách không định nghĩa rõ hành vi đó.

Thống nhất encoding, thường là UTF-8, và quy tắc đo giới hạn giữa frontend, API, backend và thư viện KDF. Số ký tự không luôn bằng số byte. Nếu hệ thống áp dụng chuẩn hóa Unicode, phải ghi rõ dạng chuẩn hóa và bảo đảm hành vi giống nhau khi đăng ký, xác minh và nâng cấp verifier. Thay đổi chính sách chuẩn hóa có thể làm người dùng hiện tại không đăng nhập được, vì vậy phải có kế hoạch tương thích.

Với bcrypt, nhiều triển khai có giới hạn đầu vào 72 byte. Cần xác minh chính xác thư viện đang dùng xử lý đầu vào dài hơn như thế nào; có thư viện từ chối, có thư viện cắt bớt. Không để hai mật khẩu có phần đầu giống nhau vô tình được xem là cùng một giá trị chỉ vì phần đuôi bị bỏ. Khi chuyển thuật toán, kiểm thử các trường hợp dài, Unicode, byte boundary và dữ liệu lịch sử trước khi rollout.

Review cũng cần xác nhận frontend không chặn paste hoặc password manager, backend không ghi mật khẩu vào log, và lỗi đầu vào được trả về mà không làm lộ tài khoản hay bí mật.

## Kế hoạch rehash và loại bỏ cấu hình cũ

Khi tăng chi phí hoặc chuyển thuật toán, không nhất thiết phải buộc mọi người dùng đổi mật khẩu ngay lập tức. Một chiến lược phổ biến là rehash-on-login:

1. Người dùng gửi mật khẩu qua luồng đăng nhập bảo vệ bằng HTTPS.
2. Dịch vụ đọc verifier và xác định profile/phiên bản đang dùng.
3. Dịch vụ xác minh mật khẩu bằng đúng thuật toán và tham số của verifier đó.
4. Nếu xác minh thành công và verifier chưa đạt policy hiện hành, dịch vụ tạo verifier mới bằng profile mục tiêu.
5. Dịch vụ cập nhật verifier theo cách an toàn trước các thay đổi đồng thời.
6. Ghi nhận sự kiện nâng cấp bằng metadata không nhạy cảm và tiếp tục luồng đăng nhập.

Chỉ rehash sau khi xác minh thành công, vì dịch vụ cần mật khẩu dạng rõ do người dùng vừa cung cấp. Không thể chuyển đổi verifier cũ sang thuật toán mới chỉ bằng cách hash lại chuỗi hash cũ; thao tác đó tạo ra một bí mật khác và làm thay đổi giao thức xác minh.

Cập nhật verifier cần xử lý cạnh tranh với đổi mật khẩu, reset mật khẩu hoặc đăng nhập đồng thời. Dùng compare-and-swap, version column hoặc cơ chế transaction tương đương để không ghi đè verifier mới hơn bằng kết quả rehash cũ. Nếu phát hiện xung đột, đọc lại trạng thái và xử lý theo quy tắc đã định.

Tài khoản ít hoạt động có thể không bao giờ đăng nhập để kích hoạt rehash. Chính sách phải quy định cách xử lý cohort này: giữ verifier legacy trong thời hạn giới hạn, yêu cầu reset khi đăng nhập lại, áp dụng reset có mục tiêu dựa trên rủi ro hoặc vô hiệu hóa theo vòng đời tài khoản. Không tự động chọn một phương án cho mọi dịch vụ; cần cân nhắc tác động người dùng, bằng chứng rủi ro và khả năng hỗ trợ.

Theo dõi tiến độ bằng số lượng verifier theo profile, tỷ lệ tài khoản đã nâng cấp, số lần rehash thành công/thất bại, conflict và số tài khoản còn lại. Dùng denominator rõ ràng, chẳng hạn cohort tài khoản đủ điều kiện tại thời điểm bắt đầu migration. Không chỉ báo cáo số lần rehash vì một tài khoản có thể tạo nhiều sự kiện.

## Quy trình thực hiện một kỳ review

Một quy trình review có thể triển khai theo các bước sau:

1. **Mở review:** ghi phạm vi dịch vụ, kỳ review, trigger, owner, reviewer, người phê duyệt và deadline.
2. **Thu thập bằng chứng:** lấy policy hiện hành, tiêu chuẩn, inventory, cấu hình production, phiên bản thư viện, benchmark, metrics, incident và exception còn hiệu lực.
3. **Xác minh thực tế:** đối chiếu policy với code, config, deployment và dữ liệu verifier; ghi rõ phần chưa thể xác minh.
4. **Đánh giá rủi ro:** xem xét thuật toán, tham số, salt, pepper, đầu vào, parser, online abuse, capacity, migration và tài khoản legacy.
5. **Đề xuất quyết định:** giữ nguyên, tăng chi phí, chuyển thuật toán, bổ sung kiểm soát, loại bỏ profile hoặc mở ngoại lệ có thời hạn.
6. **Đánh giá tác động:** mô phỏng tương thích, benchmark, kiểm thử tải, ước lượng số tài khoản ảnh hưởng, tác động login SLO và kế hoạch hỗ trợ.
7. **Phê duyệt:** ghi quyết định, rủi ro còn lại, điều kiện, người phê duyệt và thời hạn.
8. **Triển khai:** phát hành theo giai đoạn, có giám sát và cơ chế dừng rollout.
9. **Xác nhận:** kiểm tra cấu hình thực tế, migration progress, lỗi, hiệu năng và việc loại bỏ profile cũ.
10. **Đóng review:** lưu bằng chứng, cập nhật ngày review tiếp theo và chuyển các việc còn lại thành action item có owner.

Không nên đánh dấu review hoàn tất chỉ vì tài liệu policy đã được cập nhật. Cần có bằng chứng dịch vụ đã triển khai đúng quyết định hoặc ghi nhận rõ trạng thái còn mở, lý do và deadline.

## Đánh giá thay đổi trước khi phê duyệt

Mỗi thay đổi quan trọng cần có bản phân tích tác động. Bảng sau giúp reviewer so sánh các khía cạnh cần kiểm tra:

| Khía cạnh | Câu hỏi đánh giá |
|---|---|
| Bảo mật | Có tăng khả năng chống dò đoán ngoại tuyến? Có giảm rủi ro từ thư viện hoặc thuật toán cũ? |
| Tương thích | Verifier cũ còn xác minh được? Mật khẩu dài, Unicode và password manager có hoạt động? |
| Hiệu năng | Verify latency, CPU, RAM và throughput thay đổi ra sao ở tải đỉnh? |
| Độ tin cậy | KDF quá tải, KMS lỗi hoặc rollout thất bại thì dịch vụ phản ứng thế nào? |
| Dữ liệu | Định dạng verifier mới có thể lưu, backup, restore và phân tích inventory không? |
| Migration | Có thể nâng cấp dần? Làm gì với tài khoản không hoạt động? |
| Khôi phục | Có thể dừng rollout mà không hạ chuẩn bảo mật hoặc làm mất khả năng xác minh không? |
| Tuân thủ | Có yêu cầu thuật toán, module hoặc quy trình phê duyệt cụ thể nào không? |
| Người dùng | Có cần reset, đăng nhập lại hoặc thay đổi trải nghiệm không? |

Đối với thay đổi thuật toán, cần thử nghiệm trên fixture có mật khẩu giả, salt mới và các trường hợp biên. Đối với thay đổi tham số, benchmark phải dùng phần cứng và concurrency đại diện. Đối với thay đổi pepper, phải thử quy trình truy cập phiên bản khóa cũ, phiên bản mới, lỗi KMS và khôi phục.

## Rollout, giám sát và phương án dừng

Rollout nên có giai đoạn rõ ràng: môi trường thử nghiệm, nhóm nội bộ, cohort nhỏ, tăng dần tỷ lệ và triển khai toàn bộ. Mỗi giai đoạn có điều kiện tiếp tục và điều kiện dừng. Theo dõi login success rate, verify latency, timeout, KDF error, CPU, memory pressure, queue, rate-limit outcomes và migration progress.

Có thể dùng feature flag hoặc profile registry để kiểm soát profile tạo verifier mới. Tuy nhiên, flag không được làm mất khả năng xác minh verifier đang tồn tại. Tách hai quyết định: profile dùng để tạo verifier mới và danh sách profile được phép xác minh verifier cũ. Khi dừng rollout, dịch vụ có thể ngừng tạo verifier theo profile mới trong khi vẫn xác minh các verifier đã tạo, nếu profile đó còn an toàn.

Rollback phải được thiết kế trước. Nếu phiên bản phần mềm mới gây lỗi parser hoặc không tương thích định dạng, cần khả năng quay lại phiên bản ứng dụng vẫn hiểu định dạng hiện có. Không ghi đè verifier mới bằng dữ liệu cũ từ backup nếu việc đó làm mất cập nhật mật khẩu gần đây. Nếu phát hiện profile mới yếu hoặc có lỗ hổng, không dùng rollback để tiếp tục tạo verifier yếu; chuyển sang profile an toàn khác theo quyết định khẩn cấp.

Sau rollout, xác nhận thực tế bằng inventory và telemetry. Kiểm tra các instance đã nhận cấu hình, số lượng verifier mới, lỗi xác minh, rehash conflict và cohort chưa nâng cấp. Nếu migration không tiến triển, xác định nguyên nhân thay vì kéo dài vô thời hạn.

## Ngoại lệ và chấp nhận rủi ro

Ngoại lệ chỉ nên được dùng khi có lý do cụ thể và biện pháp xử lý. Hồ sơ ngoại lệ cần ghi:

- Yêu cầu chính sách không thể đáp ứng và dịch vụ/phạm vi bị ảnh hưởng.
- Lý do kỹ thuật hoặc nghiệp vụ, cùng bằng chứng hỗ trợ.
- Rủi ro phát sinh và đối tượng có thể bị ảnh hưởng.
- Kiểm soát bù đắp, chẳng hạn giới hạn truy cập, giám sát tăng cường hoặc kế hoạch reset.
- Người chịu trách nhiệm, người phê duyệt và thời điểm hết hạn.
- Kế hoạch khắc phục, milestone và điều kiện đóng ngoại lệ.

Ngoại lệ không được trở thành cấu hình mặc định lâu dài. Cần review lại khi trigger thay đổi, khi biện pháp bù đắp không còn hiệu quả hoặc khi đến hạn. Không ghi password, hash đầy đủ, salt hay pepper vào hồ sơ ngoại lệ.

## Bằng chứng cần lưu

Bằng chứng nên đủ để reviewer độc lập hiểu quyết định và kiểm tra trạng thái triển khai. Một bộ hồ sơ review có thể gồm:

| Bằng chứng | Nội dung tối thiểu |
|---|---|
| Policy và standard | Phiên bản trước/sau, phạm vi, ngày hiệu lực, owner và phê duyệt. |
| Inventory verifier | Số lượng theo thuật toán/profile/version, thời điểm chụp và nguồn dữ liệu; không chứa verifier bí mật. |
| Cấu hình triển khai | Profile đang chạy, phiên bản ứng dụng/thư viện, vùng triển khai và bằng chứng đối chiếu production. |
| Benchmark | Phần cứng, runtime, thư viện, concurrency, phương pháp đo, p50/p95/p99, CPU/RAM và giới hạn thử nghiệm. |
| Threat/risk assessment | Rủi ro đã xem xét, giả định, tác động và rủi ro còn lại. |
| Kiểm thử | Test case, kết quả, lỗi, tương thích và bằng chứng rollout. |
| Quyết định | Phương án chọn, lý do, người phê duyệt và ngày phê duyệt. |
| Migration | Cohort ban đầu, tiến độ, số verifier còn lại, lỗi và tiêu chí kết thúc. |
| Exception | Phạm vi, kiểm soát bù đắp, owner, deadline và trạng thái. |
| Closure | Cấu hình sau triển khai, action item còn mở và ngày review tiếp theo. |

Bằng chứng phải có nguồn, thời điểm, người tạo và cách kiểm tra tính toàn vẹn phù hợp với quy trình nội bộ. Phân quyền truy cập theo nhu cầu công việc và thời hạn lưu trữ. Nếu cần chia sẻ cho auditor, tạo bản đã loại bỏ thông tin nhạy cảm.

## Mẫu biên bản review

Có thể dùng mẫu sau để chuẩn hóa hồ sơ giữa các dịch vụ:

```text
Policy ID:
Policy version:
Service / environment:
Review date:
Review trigger:
Review owner:
Security reviewer:
Operations reviewer:
Approver:

Scope:
- Credential types covered:
- Algorithms and verifier profiles:
- Pepper/key management:
- Legacy cohorts:
- Exclusions and rationale:

Evidence reviewed:
- Inventory snapshot and timestamp:
- Runtime/library versions:
- Production configuration:
- Benchmark and capacity results:
- Security findings/incidents:
- Current exceptions:

Assessment:
- Algorithm and parameter status:
- Salt and pepper controls:
- Input/Unicode compatibility:
- Parser and resource limits:
- Online abuse controls:
- Rehash and migration status:
- Operational risks:

Decision:
- Retain / strengthen / migrate / retire / exception:
- Rationale:
- Residual risk:
- Required approvals:

Actions:
- Action / owner / due date / completion evidence:

Rollout and rollback:
- Stages and gates:
- Stop conditions:
- Recovery plan:

Closure:
- Production verification:
- Remaining legacy verifier count:
- Open actions/exceptions:
- Next review date:
```

Mẫu này là khung ghi nhận; trường nào không áp dụng cần ghi rõ lý do. Không điền bí mật thật vào mẫu.

## Các tình huống review thường gặp

### Tình huống 1: Dịch vụ vẫn dùng bcrypt

Inventory cho thấy một phần tài khoản dùng bcrypt. Reviewer cần kiểm tra phiên bản thư viện, cost factor, hành vi giới hạn 72 byte, khả năng tương thích và baseline bảo mật hiện hành. Nếu bcrypt vẫn được chấp nhận trong bối cảnh cụ thể, có thể duy trì xác minh verifier cũ trong giai đoạn chuyển đổi và tạo verifier mới bằng profile được phê duyệt. Lập kế hoạch đo tiến độ, xử lý tài khoản không hoạt động và thời hạn loại bỏ profile cũ.

Không nên chỉ tăng cost factor mà bỏ qua giới hạn đầu vào hoặc tác động CPU. Cũng không nên chuyển đổi bằng cách băm trực tiếp chuỗi hash bcrypt hiện có.

### Tình huống 2: Chuyển sang Argon2id

Đề xuất cần nêu phiên bản Argon2id, memory/time/parallelism cost, thư viện, benchmark và mức concurrency dự kiến. Kiểm thử verify trên các nền tảng triển khai, giới hạn RAM, parser và các trường hợp mật khẩu dài/Unicode. Chọn chiến lược rehash-on-login hoặc reset có mục tiêu theo rủi ro. Trong rollout, theo dõi login latency, memory pressure và tỷ lệ verifier theo profile.

### Tình huống 3: Có yêu cầu môi trường dùng PBKDF2

Trước tiên xác minh yêu cầu đến từ tiêu chuẩn, hợp đồng hay giới hạn kỹ thuật nào, và áp dụng cho thành phần nào. Chọn PRF và số vòng lặp theo baseline được phê duyệt tại thời điểm triển khai; kiểm tra thư viện và môi trường vận hành. Ghi rõ lý do chọn PBKDF2 và kế hoạch xem xét lại khi ràng buộc thay đổi. Không suy luận rằng một yêu cầu tuân thủ có nghĩa PBKDF2 luôn là lựa chọn tốt nhất cho mọi dịch vụ.

### Tình huống 4: Pepper cần xoay vòng

Review xác minh key version, quyền truy cập, audit, quy trình tạo phiên bản mới và khả năng dùng phiên bản cũ trong thời gian chuyển đổi. Thử nghiệm lỗi KMS, backup/restore và tài khoản không đăng nhập. Xác định liệu hệ thống có thể rehash khi người dùng đăng nhập hay cần một quy trình reset. Nếu nghi ngờ khóa đã bị lộ, xử lý như một sự cố bảo mật với đánh giá phạm vi ảnh hưởng và kế hoạch ứng phó.

### Tình huống 5: Latency tăng sau khi tăng chi phí KDF

Không vội giảm tham số. So sánh benchmark trước/sau trên cùng loại phần cứng, kiểm tra concurrency, queue wait, CPU quota, RAM và autoscaling. Xác định liệu latency tăng ở KDF verify hay ở phần khác của luồng đăng nhập. Có thể cần điều chỉnh capacity, admission control hoặc rollout theo giai đoạn. Nếu phải thay đổi profile, đánh giá lại mục tiêu chống dò đoán và xin phê duyệt.

### Tình huống 6: Thư viện KDF có cảnh báo bảo mật

Xác định phiên bản bị ảnh hưởng, điều kiện khai thác, dịch vụ và verifier liên quan. Kiểm tra bản vá, tương thích định dạng, hành vi parser và benchmark sau nâng cấp. Nếu cần hành động khẩn cấp, mở review ngoài chu kỳ, giới hạn phạm vi theo bằng chứng và theo dõi việc cập nhật đến khi mọi instance được xác nhận.

## Lỗi thường gặp khi review policy

- **Chỉ đọc tài liệu mà không kiểm tra production:** policy có thể đúng nhưng cấu hình chạy thực tế đã lệch.
- **Chỉ xem thuật toán:** bỏ qua tham số, salt, pepper, parser, thư viện và xử lý đầu vào.
- **So sánh cost giữa thuật toán:** các tham số không cùng đơn vị và không thể xếp hạng trực tiếp.
- **Chọn cấu hình từ một benchmark đơn lẻ:** kết quả không phản ánh tải đồng thời, phần cứng hoặc SLO thực tế.
- **Bỏ quên tài khoản legacy:** policy mới không có kế hoạch xử lý verifier cũ và tài khoản không hoạt động.
- **Đánh dấu hoàn tất khi chỉ có quyết định:** chưa có bằng chứng rollout và xác minh production.
- **Không gắn owner và deadline:** action item không có người chịu trách nhiệm thường bị bỏ dở.
- **Để ngoại lệ hết hạn nhưng vẫn tồn tại:** rủi ro cũ tiếp tục mà không được phê duyệt lại.
- **Đưa bí mật vào evidence:** hash, salt, pepper hoặc password bị sao chép vào ticket và báo cáo.
- **Dùng rollback để hạ chuẩn:** sự cố rollout dẫn đến việc tạo verifier yếu hơn mà không có đánh giá rủi ro.

## Checklist cho reviewer

- [ ] Phạm vi chính sách và loại credential được xác định rõ.
- [ ] Owner, reviewer, approver và kỳ review được ghi nhận.
- [ ] Các trigger và thay đổi kể từ kỳ trước đã được xem xét.
- [ ] Inventory phản ánh cấu hình verifier thực tế và có thời điểm chụp.
- [ ] Thuật toán, phiên bản thư viện và tham số đáp ứng baseline được phê duyệt.
- [ ] Salt riêng, ngẫu nhiên và được lưu cùng verifier đúng cách.
- [ ] Pepper, nếu có, được bảo vệ tách biệt và có kế hoạch xoay vòng/khôi phục.
- [ ] Parser và tham số verifier có allowlist cùng giới hạn tài nguyên.
- [ ] Mật khẩu dài, Unicode và password manager được xử lý nhất quán.
- [ ] Rate limit, dummy verify, admission control và capacity đã được đánh giá.
- [ ] Benchmark đại diện cho phần cứng, runtime và concurrency thực tế.
- [ ] Rehash, tài khoản không hoạt động và thời hạn loại bỏ profile cũ có kế hoạch.
- [ ] Rollout, điều kiện dừng và rollback được kiểm thử.
- [ ] Ngoại lệ có owner, phê duyệt, kiểm soát bù đắp và ngày hết hạn.
- [ ] Quyết định có bằng chứng, action item, deadline và xác nhận triển khai.
- [ ] Hồ sơ review không chứa password, verifier đầy đủ, salt hoặc pepper.

## Câu hỏi tự kiểm tra

1. Vì sao review policy phải kiểm tra cả cấu hình production thay vì chỉ đọc tài liệu?
2. Policy, standard, configuration và runbook khác nhau ở mục đích nào?
3. Những sự kiện nào cần kích hoạt review ngoài chu kỳ?
4. Vì sao không thể so sánh trực tiếp cost factor giữa Argon2id, bcrypt, scrypt và PBKDF2?
5. Salt cần đáp ứng những yêu cầu nào và vì sao có thể lưu cùng verifier?
6. Pepper cần được bảo vệ và quản lý vòng đời ra sao?
7. Vì sao parser phải giới hạn tham số được đọc từ verifier?
8. Những chỉ số nào giúp đánh giá tác động KDF lên login SLO?
9. Rehash-on-login cần xử lý thế nào khi người dùng đổi mật khẩu đồng thời?
10. Vì sao tài khoản không hoạt động làm migration kéo dài?
11. Khi nào cần mở review khẩn cấp?
12. Bằng chứng nào chứng minh quyết định đã được triển khai đúng?
13. Ngoại lệ cần có những trường thông tin và thời hạn nào?
14. Vì sao rollback không được tự động đưa hệ thống về profile yếu hơn?
15. Điều kiện nào cho phép đóng một kỳ review?

Một kỳ review tốt để lại quyết định có thể giải thích, cấu hình có thể truy xuất, người chịu trách nhiệm và bằng chứng xác nhận. Khi thuật toán, tham số hoặc quy trình cần thay đổi, kế hoạch migration và vận hành phải được xem xét cùng với mục tiêu chống dò đoán ngoại tuyến để hệ thống tiếp tục xác minh mật khẩu an toàn trong suốt vòng đời.

