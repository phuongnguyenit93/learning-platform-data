# Phát hiện database leak

Rò rỉ database xảy ra khi dữ liệu trong cơ sở dữ liệu hoặc một bản sao của nó bị truy cập, sao chép hay công khai trái phép. Sự cố có thể bắt đầu từ tài khoản cơ sở dữ liệu bị chiếm quyền, lỗ hổng trong ứng dụng, quyền cloud cấu hình sai, bản sao lưu đặt công khai hoặc một tác vụ xuất dữ liệu bị lạm dụng. Vì vậy, chỉ theo dõi đăng nhập vào máy chủ database là chưa đủ.

Trong hệ thống xác thực, bảng người dùng có thể chứa tên đăng nhập, email, password hash, salt, tham số thuật toán, token đặt lại mật khẩu và thông tin phiên. Nếu password hash bị lấy đi, kẻ tấn công có thể thử đoán mật khẩu ngoại tuyến mà không cần gửi yêu cầu đến hệ thống. Salt riêng cho từng mật khẩu và thuật toán băm mật khẩu có chi phí cao như Argon2id giúp làm chậm quá trình đó, nhưng không làm cho dữ liệu đã lộ trở nên vô hại.

Mục tiêu của phát hiện sự cố là nhận ra hành vi bất thường sớm, xác định dữ liệu và tài khoản có thể bị ảnh hưởng, tìm đường truy cập và giữ lại bằng chứng đủ tin cậy để điều tra. Cần phân biệt ba mức độ: có dấu hiệu truy cập trái phép, có bằng chứng dữ liệu đã được trích xuất, và có bằng chứng dữ liệu đã bị công khai hoặc chuyển cho bên không được phép. Một truy vấn lạ là tín hiệu cần điều tra, nhưng tự nó chưa chứng minh dữ liệu đã rời khỏi hệ thống.

Sau bài học, người học có thể:

- Nhận diện các dấu hiệu truy cập và trích xuất database bất thường.
- Kết hợp log database với log ứng dụng, danh tính, mạng và dịch vụ cloud.
- Triage cảnh báo để phân biệt tác vụ hợp lệ với hành vi đáng ngờ.
- Xác định phạm vi lộ lọt, ưu tiên password hash và dữ liệu phục hồi tài khoản.
- Thực hiện các bước phát hiện, bảo toàn bằng chứng và cô lập ban đầu.

## 1. Xác định những nơi dữ liệu có thể bị lộ

Phạm vi điều tra phải bao gồm dữ liệu chính và mọi bản sao có thể chứa cùng thông tin. Một database production được bảo vệ tốt vẫn có thể bị lộ qua bản backup, snapshot, replica hoặc file export có quyền truy cập yếu hơn.

| Bề mặt dữ liệu | Ví dụ | Dấu hiệu cần theo dõi |
| --- | --- | --- |
| Database chính | Bảng users, credentials, sessions | Kết nối từ danh tính hoặc máy chủ lạ; truy vấn đọc hàng loạt; cấp quyền mới |
| Read replica | Replica phục vụ báo cáo hoặc phân tích | Tài khoản đọc bất thường; lưu lượng đọc tăng mạnh; replica mới được tạo |
| Backup và snapshot | File dump, snapshot volume, bản backup tự động | Tạo snapshot ngoài lịch; thay đổi quyền chia sẻ; tải xuống số lượng lớn |
| File export và data lake | CSV, Parquet, object storage, kho phân tích | Tác vụ export mới; ghi file vào bucket lạ; tải file từ bên ngoài |
| Log và cache | Log truy vấn, cache ứng dụng, bản sao debug | Dữ liệu nhạy cảm xuất hiện trong log; truy cập log hoặc cache trái phép |

Một số vụ rò rỉ không cần đăng nhập trực tiếp vào database. Ví dụ, kẻ tấn công có thể tìm thấy bucket chứa bản dump được cấp quyền công khai, lấy snapshot qua một danh tính cloud bị chiếm quyền, hoặc truy cập file export trên máy chủ báo cáo. Vì vậy, danh sách tài sản cần giám sát phải được lập từ luồng dữ liệu thực tế: database tạo bản sao ở đâu, ai có thể đọc bản sao đó và dữ liệu được chuyển đến dịch vụ nào.

## 2. Các tín hiệu cho thấy database có thể đang bị xâm phạm

Không có một dấu hiệu đơn lẻ nào luôn chứng minh được rò rỉ. Tín hiệu có giá trị nhất thường xuất hiện khi ghép danh tính, hành động, nguồn truy cập, khối lượng dữ liệu và đích đến.

| Nhóm tín hiệu | Ví dụ quan sát | Ý nghĩa điều tra |
| --- | --- | --- |
| Xác thực database | Đăng nhập thành công từ IP, máy chủ hoặc vị trí mới; nhiều lần thất bại rồi thành công; kết nối vào giờ ít hoạt động | Có thể là thông tin đăng nhập bị lộ hoặc một workload lạ |
| Quyền và danh tính | Tạo user mới; cấp quyền đọc rộng; thêm role; thay đổi quyền của service account | Có thể là bước chuẩn bị để đọc dữ liệu hoặc duy trì quyền truy cập |
| Truy vấn dữ liệu | Đọc toàn bộ bảng; quét nhiều hàng; truy vấn bảng credentials; dùng lệnh dump, COPY hoặc export ngoài quy trình | Có thể là hành vi thu thập dữ liệu |
| Lưu lượng và khối lượng | Số hàng trả về, byte truyền ra hoặc số kết nối tăng đột biến | Có thể cho thấy dữ liệu đang được lấy ra; cần đối chiếu với baseline |
| Hoạt động cloud | Tạo snapshot; đổi chính sách bucket; gọi API liệt kê hoặc tải object; giải mã khóa KMS bất thường | Có thể cho thấy bản sao database đang bị truy cập |
| Mạng | Database hoặc máy chủ export gửi lượng dữ liệu lớn đến đích chưa được phê duyệt | Có thể là đường truyền dữ liệu ra ngoài |
| Ứng dụng | Tăng lỗi SQL; mẫu truy vấn thay đổi; dấu hiệu SQL injection; service account phát sinh hành vi khác thường | Có thể là điểm xâm nhập hoặc dấu hiệu ứng dụng bị lạm dụng |
| Kiểm soát giám sát | Audit log bị tắt; cấu hình ghi log bị sửa; log ngừng đổ về hệ thống tập trung | Có thể là hành vi che giấu hoặc một khoảng trống quan sát nghiêm trọng |
| Tín hiệu bên ngoài | Khách hàng báo tài khoản bị chiếm; dữ liệu xuất hiện trên diễn đàn hoặc dịch vụ chia sẻ | Có thể xác nhận phạm vi ảnh hưởng, nhưng thường đến muộn |

Đặc biệt chú ý các bảng và cột liên quan đến xác thực: password hash, salt, thuật toán và phiên bản hash, tham số chi phí, pepper nếu có, token đặt lại mật khẩu, session token, API key và dữ liệu MFA. Không phải tất cả các trường đều có cùng mức độ nhạy cảm. Ví dụ, salt không cần giữ bí mật để password hashing hoạt động đúng, nhưng việc lộ cả hash lẫn salt vẫn tạo điều kiện cho dò đoán ngoại tuyến.

### Những chuỗi hành vi đáng chú ý

Một cảnh báo riêng lẻ có thể là nhiễu. Chuỗi sự kiện liên tiếp thường có độ tin cậy cao hơn:

1. Một danh tính mới đăng nhập vào database từ máy chủ chưa từng được dùng.
2. Danh tính đó được cấp thêm quyền đọc hoặc sử dụng role có phạm vi rộng.
3. Nó đọc lượng lớn hàng từ bảng người dùng hoặc bảng credentials.
4. Một tác vụ export tạo file trong object storage hoặc snapshot mới.
5. File được tải xuống, chia sẻ công khai hoặc truyền đến một đích mạng lạ.

Nếu chuỗi này xuất hiện trong cùng một khoảng thời gian và có cùng danh tính, workload hoặc địa chỉ nguồn, mức độ nghi ngờ tăng đáng kể. Hãy giữ lại mối liên hệ giữa các sự kiện thay vì chỉ lưu từng cảnh báo độc lập.

## 3. Thu thập log đủ để phát hiện và điều tra

Phát hiện tốt phụ thuộc vào việc log trả lời được các câu hỏi: ai thực hiện, từ đâu, vào lúc nào, tác động đến dữ liệu nào, hành động có thành công không và dữ liệu đi đâu.

| Nguồn log | Trường thông tin hữu ích |
| --- | --- |
| Database audit | Thời gian, user/role, database, client address, application name, session ID, loại hành động, bảng/cột, trạng thái thành công, số hàng hoặc dung lượng nếu hệ thống hỗ trợ |
| IAM và hệ thống danh tính | Người dùng hoặc service principal, đăng nhập, MFA, token được tạo, role được cấp, thay đổi quyền và thời điểm |
| Cloud control plane | Tạo/xóa snapshot, thay đổi bucket policy, tải object, tạo replica, thao tác KMS và thay đổi cấu hình audit |
| Network flow và DNS | Nguồn, đích, cổng, dung lượng, thời gian kết nối, tên miền được truy vấn |
| Ứng dụng và API | Request ID, user hoặc service gọi API, endpoint, trạng thái, lỗi, query fingerprint và workload thực thi |
| Hệ thống export/backup | Người yêu cầu, lịch chạy, nguồn dữ liệu, số hàng, kích thước file, vị trí lưu và danh tính tải file |

Bật audit cho các hành động nhạy cảm như xác thực, thay đổi quyền, đọc bảng credentials, tạo snapshot, export và thay đổi cấu hình ghi log. Nếu database không ghi được số hàng trả về hoặc byte truyền, hãy kết hợp query audit với metric kết nối, metric I/O, log của ứng dụng và network flow. Đừng giả định rằng log của mọi hệ quản trị cơ sở dữ liệu đều có cùng trường dữ liệu.

Đưa log về một nơi tập trung có quyền truy cập tách biệt với database. Giới hạn người có thể sửa hoặc xóa log; bật cảnh báo khi pipeline log ngừng hoạt động; đồng bộ thời gian giữa các hệ thống để có thể dựng timeline. Với sự cố nghiêm trọng, bản log bất biến hoặc được lưu ở tài khoản quản trị độc lập giúp giảm nguy cơ bằng chứng bị sửa cùng lúc với hệ thống bị xâm nhập.

Log cũng có thể trở thành nơi rò rỉ dữ liệu mới. Không ghi password, password hash, token phiên, API key hoặc toàn bộ câu lệnh có tham số nhạy cảm vào log ứng dụng. Ưu tiên ghi query fingerprint, tên bảng, loại hành động, danh tính và metadata cần cho điều tra; che hoặc loại bỏ giá trị tham số. Bảo vệ log theo mức nhạy cảm tương ứng và đặt thời hạn lưu giữ phù hợp với yêu cầu điều tra.

## 4. Xây dựng quy tắc phát hiện

Trước tiên, lập baseline cho từng workload: danh tính nào thường kết nối, từ máy chủ nào, vào khung giờ nào, đọc những bảng nào và có khối lượng dữ liệu điển hình ra sao. Baseline cần được cập nhật có kiểm soát khi có thay đổi triển khai hoặc tác vụ mới. Không nên cho phép một service account đọc mọi bảng chỉ vì nó đã tồn tại lâu.

Các quy tắc khởi đầu có thể gồm:

**Đăng nhập thành công từ nguồn mới.** Cảnh báo khi một database principal truy cập từ địa chỉ hoặc workload chưa được phê duyệt, nhất là sau một chuỗi đăng nhập thất bại, ngoài lịch hoạt động thông thường hoặc ngay sau khi thông tin xác thực bị thay đổi.

**Đọc lượng lớn dữ liệu nhạy cảm.** Cảnh báo khi một principal đọc bảng users hoặc credentials với số hàng, dung lượng hay tần suất vượt baseline. Tăng mức ưu tiên nếu truy vấn đọc nhiều cột, dùng lệnh export hoặc principal đó không thuộc dịch vụ xác thực, báo cáo đã được duyệt.

**Thay đổi quyền trước khi đọc dữ liệu.** Liên kết sự kiện tạo user, cấp role, đổi quyền hoặc tạo credential mới với các truy vấn đọc dữ liệu xuất hiện ngay sau đó.

**Snapshot hoặc export ngoài quy trình.** Cảnh báo khi có snapshot, bản dump hoặc file export được tạo ngoài lịch, bởi danh tính lạ, ở vùng lưu trữ mới hoặc với chính sách chia sẻ rộng hơn quy định.

**Truy cập dữ liệu sau khi lấy bản sao.** Kết hợp sự kiện tải object, giải mã KMS, tải snapshot và network egress để phát hiện một bản sao database đang được đưa ra khỏi vùng kiểm soát.

**Mất khả năng quan sát.** Cảnh báo khi audit bị tắt, log sink bị thay đổi, quyền xóa log được cấp hoặc luồng log không gửi dữ liệu trong khoảng thời gian bất thường.

Ví dụ dưới đây là logic giả mã để diễn đạt một quy tắc đọc dữ liệu nhạy cảm. Tên sự kiện và trường cần được điều chỉnh theo hệ quản trị cơ sở dữ liệu và nền tảng SIEM đang dùng:

~~~text
IF action IN (SELECT, COPY, EXPORT)
AND table IN (users, credentials, password_resets)
AND principal NOT IN approved_principals
AND (
    rows_returned > baseline_rows_for(principal, table)
    OR bytes_returned > baseline_bytes_for(principal, table)
    OR export_destination NOT IN approved_destinations
)
THEN create_alert(
    severity = HIGH,
    include = [principal, source, table, action, time, session_id]
)
~~~

Ngưỡng phải dựa trên hành vi thực tế. Một hệ thống nhỏ có thể coi vài nghìn hàng là bất thường; một kho phân tích có thể đọc hàng triệu hàng trong một tác vụ hợp lệ. Nếu chỉ dùng một ngưỡng cố định cho mọi môi trường, cảnh báo sẽ hoặc quá nhiều hoặc bỏ sót hành vi đáng ngờ. Hãy kết hợp nhiều thuộc tính: danh tính, nguồn, bảng, thời điểm, khối lượng, đích nhận và thay đổi quyền gần thời điểm đó.

Không cần cảnh báo ở mức cao cho mọi lần đọc bảng users. Dịch vụ đăng nhập có thể cần đọc một bản ghi để xác minh mật khẩu. Hãy phân biệt truy vấn tra cứu theo tài khoản với truy vấn quét hàng loạt; phân biệt service account của ứng dụng với tài khoản quản trị hoặc tài khoản export; và kiểm tra xem tác vụ có ticket, lịch chạy, chủ sở hữu và đích lưu được phê duyệt hay không.

## 5. Triage cảnh báo và xác định mức độ sự cố

Khi nhận cảnh báo, người trực cần dựng lại ngữ cảnh trước khi kết luận. Có thể đi theo trình tự sau:

1. **Xác minh danh tính:** principal thuộc người dùng, dịch vụ hay tác vụ tự động nào? Có role kế thừa hoặc quyền vừa được cấp không? Credential có vừa bị xoay vòng, tạo mới hoặc sử dụng từ nơi bất thường không?
2. **Xác minh nguồn:** IP, máy chủ, container, runner CI/CD hoặc workload có nằm trong danh sách được phép không? Có thay đổi triển khai hoặc bảo trì đã được phê duyệt không?
3. **Xác minh hành động:** truy vấn chỉ được gửi hay đã chạy thành công? Nó đọc bảng và cột nào? Có bao nhiêu hàng hoặc byte được trả về? Có tạo dump, snapshot hay file export không?
4. **Tìm đích đến:** dữ liệu được ghi vào bucket, ổ đĩa, replica hay máy chủ nào? Có lượt tải xuống, chia sẻ công khai, KMS decrypt hoặc lưu lượng ra ngoài tương ứng không?
5. **Mở rộng timeline:** trước truy vấn có đăng nhập bất thường, SQL injection, cấp quyền hoặc thay đổi secret không? Sau truy vấn có hành vi đăng nhập đáng ngờ vào tài khoản người dùng không?
6. **Ghi lại bằng chứng:** lưu query ID, session ID, principal, nguồn, khoảng thời gian, tên tài sản, log liên quan và người xác minh. Ghi rõ điều đã xác nhận và điều vẫn chưa biết.

Có thể dùng cách phân loại sau để thống nhất phản ứng:

| Mức | Bằng chứng | Hành động |
| --- | --- | --- |
| Thông tin | Tác vụ hợp lệ có thay đổi nhỏ so với baseline và đã xác minh được chủ sở hữu, lịch chạy, nguồn, đích đến | Ghi nhận lý do, cập nhật baseline nếu thay đổi là hợp lệ |
| Trung bình | Có đăng nhập hoặc truy vấn bất thường nhưng chưa thấy truy cập thành công vào dữ liệu nhạy cảm hay dấu hiệu trích xuất | Điều tra thêm, tăng giám sát principal và nguồn liên quan |
| Cao | Truy cập thành công vào lượng lớn dữ liệu nhạy cảm bởi danh tính hoặc workload không được phép; có dấu hiệu tạo bản sao | Kích hoạt quy trình ứng phó, cô lập quyền truy cập và xác định phạm vi dữ liệu |
| Nghiêm trọng | Có bằng chứng dữ liệu đã được tải ra, chia sẻ công khai hoặc xuất hiện ở nơi không được phép; có thể bao gồm hash và token xác thực | Điều phối incident response, bảo toàn bằng chứng, ngăn truy cập tiếp và đánh giá nghĩa vụ thông báo |

Một truy vấn đọc thành công không đồng nghĩa chắc chắn dữ liệu đã bị exfiltrate. Ngược lại, không thấy lưu lượng mạng lớn cũng không đủ để kết luận không có rò rỉ: dữ liệu có thể được lấy qua nhiều lần nhỏ, qua bản snapshot, hoặc qua một dịch vụ cloud khác. Kết luận phải dựa trên nhiều nguồn bằng chứng và nêu rõ giới hạn quan sát.

### Các nguyên nhân hợp lệ dễ tạo cảnh báo giả

Backup, báo cáo định kỳ, ETL, migration, tạo index, khôi phục sau sự cố và kiểm tra hiệu năng đều có thể tạo truy vấn hoặc lưu lượng lớn. Trước khi hạ mức cảnh báo, xác minh đủ các yếu tố: danh tính chạy tác vụ, lịch và ticket, nguồn thực thi, tập dữ liệu được phép, vị trí đầu ra và người sở hữu. Không loại trừ một IP hoặc principal khỏi mọi quy tắc chỉ vì nó từng chạy tác vụ hợp lệ; tài khoản hợp lệ vẫn có thể bị chiếm quyền.

## 6. Ví dụ điều tra một lần đọc dữ liệu bất thường

Giả sử hệ thống SIEM phát hiện lúc 02:14 một service account tên report-exporter kết nối vào database từ một runner CI chưa từng xuất hiện. Principal này đọc bảng users với khối lượng lớn hơn nhiều so với baseline. Vài phút sau, cloud audit ghi nhận một object mới trong bucket không thuộc quy trình báo cáo; tiếp đó có thao tác giải mã bằng KMS và lượt tải dữ liệu lớn từ một địa chỉ ngoài danh sách cho phép.

Không nên chỉ nhìn riêng truy vấn SELECT và kết luận database đã bị đánh cắp. Người điều tra cần đối chiếu:

- Runner CI có thuộc pipeline đã được phê duyệt không? Có thay đổi mã nguồn hoặc cấu hình pipeline trước đó không?
- Credential của report-exporter được cấp cho ai, có được dùng ở workload khác không và gần đây có bị lộ trong log hoặc biến môi trường không?
- Truy vấn thực tế đọc những bảng và cột nào? Có chứa password hash, token hoặc thông tin cá nhân không?
- Object được tạo ở bucket nào, ai có quyền đọc, ai đã tải và KMS key nào được sử dụng?
- Có ticket báo cáo tương ứng không? Tên file, kích thước, thời gian và đích tải có khớp với tác vụ hợp lệ không?

Nếu chủ sở hữu pipeline xác nhận không có tác vụ được duyệt, runner không thuộc hạ tầng công ty và object đã được tải ra ngoài, đây là bằng chứng mạnh về truy cập và trích xuất trái phép. Đội ứng phó cần giữ lại log và metadata của object, vô hiệu hóa hoặc thu hẹp credential bị lạm dụng, chặn đường truyền liên quan, khóa quyền truy cập object và tìm các bản sao khác. Sau đó lập danh sách bảng/cột bị đọc để xác định nhóm người dùng và loại thông tin chịu ảnh hưởng.

Nếu kiểm tra cho thấy runner là một runner mới được triển khai theo ticket hợp lệ, object nằm trong bucket đã phê duyệt và lượt tải do hệ thống báo cáo thực hiện, cảnh báo có thể được đóng sau khi ghi lại bằng chứng xác minh. Baseline chỉ nên cập nhật sau khi chủ sở hữu, lịch chạy và đích lưu được xác nhận.

## 7. Hành động ban đầu khi nghi ngờ database leak

Ứng phó cần phối hợp giữa đội database, ứng dụng, hạ tầng, bảo mật và chủ sở hữu dữ liệu. Trình tự cụ thể phụ thuộc mức độ sự cố, nhưng các việc sau thường cần được thực hiện sớm:

1. **Kích hoạt quy trình sự cố và lập timeline.** Ghi nhận thời điểm phát hiện, cảnh báo gốc, người xử lý, hệ thống liên quan và quyết định đã thực hiện.
2. **Bảo toàn bằng chứng.** Xuất log audit, IAM, cloud, network và ứng dụng; giữ query ID, snapshot metadata, object metadata và cấu hình quyền. Bảo vệ bản bằng chứng khỏi bị sửa hoặc xóa. Nếu cần cô lập khẩn cấp, ghi lại hành động và thời điểm trước hoặc ngay sau khi thực hiện.
3. **Chặn đường truy cập bị lạm dụng.** Vô hiệu hóa principal hoặc token bị xâm phạm, thu hẹp quyền, chặn nguồn truy cập và hạn chế egress theo kế hoạch ứng phó. Tránh làm gián đoạn dịch vụ rộng hơn mức cần thiết nếu chưa hiểu quan hệ phụ thuộc.
4. **Khóa các bản sao bị lộ.** Thu hồi quyền chia sẻ công khai, cô lập bucket hoặc file export, hạn chế truy cập snapshot và replica, đồng thời giữ lại metadata cần cho điều tra.
5. **Xác định dữ liệu và người dùng bị ảnh hưởng.** Đối chiếu bảng/cột, thời gian truy cập, số hàng, bản sao đã tạo và đích nhận. Phân biệt dữ liệu chỉ có khả năng bị truy cập với dữ liệu có bằng chứng đã được tải ra.
6. **Xử lý rủi ro thông tin xác thực.** Nếu password hash bị lộ, coi hash của các tài khoản liên quan là đã bị xâm phạm. Đánh giá thuật toán, tham số chi phí, tuổi của hash và việc có lộ pepper hay không; yêu cầu người dùng bị ảnh hưởng đặt mật khẩu mới theo kế hoạch ứng phó. Thu hồi session hoặc token nếu chúng nằm trong dữ liệu bị lộ hoặc có nguy cơ bị sử dụng. Xoay vòng credential dịch vụ và khóa có liên quan.
7. **Phối hợp thông báo và khôi phục.** Đội phụ trách pháp lý, quyền riêng tư và bảo mật đánh giá nghĩa vụ thông báo theo hợp đồng và quy định áp dụng. Chỉ khôi phục quyền truy cập sau khi đã xử lý nguyên nhân, xác minh cấu hình và tăng giám sát.

Khi hash mật khẩu bị lộ, cần giải thích rõ với đội ứng phó rằng salt không phải khóa bí mật và việc có salt không ngăn được dò đoán ngoại tuyến. Hash được tạo bằng thuật toán chuyên dụng, có chi phí phù hợp sẽ làm tăng chi phí đoán mật khẩu, nhưng mật khẩu yếu vẫn có thể bị tìm ra. Nếu hệ thống dùng pepper, xác minh pepper có được lưu tách khỏi database và liệu khóa đó có bị truy cập hay không. Không gửi hash hoặc token bị lộ qua email, ticket công khai hay kênh trao đổi không được bảo vệ.

Không xóa dump, snapshot hoặc log ngay khi phát hiện chỉ để làm sạch hệ thống. Trước hết phải phối hợp bảo toàn bằng chứng và kiểm soát quyền truy cập. Việc xóa bản sao sau đó cần theo quyết định của nhóm ứng phó và chính sách lưu giữ dữ liệu.

## 8. Thiết kế hệ thống để dễ phát hiện hơn

Các biện pháp phòng ngừa cũng làm cho tín hiệu phát hiện rõ ràng hơn:

- Cấp quyền tối thiểu cho từng service account. Dịch vụ đăng nhập chỉ nên đọc các trường cần thiết để xác minh tài khoản; tác vụ báo cáo không nên có quyền đọc password hash nếu không có lý do nghiệp vụ rõ ràng.
- Tách danh tính của ứng dụng, migration, backup, phân tích và quản trị. Tránh dùng chung một tài khoản database cho nhiều workload vì sẽ khó quy trách nhiệm khi có truy vấn bất thường.
- Giới hạn quyền tạo snapshot, dump, export, tải object và giải mã KMS. Theo dõi thay đổi chính sách truy cập của bucket và quyền chia sẻ bản sao lưu.
- Mã hóa backup và dữ liệu lưu trữ, quản lý khóa tách biệt, đồng thời kiểm tra quyền đọc thực tế. Mã hóa at rest không ngăn người có quyền hợp lệ hoặc credential bị chiếm quyền đọc dữ liệu.
- Bật audit cho bảng và hành động nhạy cảm; kiểm tra định kỳ rằng log vẫn được gửi, có thể tìm kiếm và không bị principal của database sửa hoặc xóa.
- Định danh rõ từng tác vụ tự động bằng service principal riêng, gắn owner, lịch chạy và đích lưu được duyệt. Điều này giúp phân biệt hoạt động hợp lệ với hành vi lạm dụng.
- Giảm dữ liệu lưu trữ và thời gian lưu giữ. Không đưa token, password hoặc hash vào log, cache hay file export nếu không cần thiết.
- Duy trì password hashing an toàn. Dùng thuật toán chuyên dụng như Argon2id, bcrypt, scrypt hoặc PBKDF2 với cấu hình phù hợp; tạo salt riêng cho từng mật khẩu và lưu metadata thuật toán để có thể nâng cấp hash. Những biện pháp này giảm rủi ro khi hash bị lấy đi nhưng không thay thế kiểm soát truy cập, mã hóa bản sao lưu và giám sát.

## 9. Kiểm tra khả năng phát hiện

Một quy tắc chỉ có ích khi log nguồn hoạt động và cảnh báo đến đúng người. Có thể kiểm tra trong môi trường staging bằng dữ liệu giả:

1. Dùng principal thử nghiệm kết nối từ một nguồn chưa được phê duyệt và xác minh cảnh báo đăng nhập bất thường.
2. Đọc một lượng hàng giả lập vượt baseline từ bảng credentials thử nghiệm và xác minh cảnh báo đọc hàng loạt.
3. Tạo snapshot hoặc file export thử nghiệm theo quy trình được duyệt, sau đó thử thay đổi quyền hoặc truy cập từ danh tính không được duyệt để kiểm tra cảnh báo cloud.
4. Ngắt luồng log trong môi trường kiểm thử và xác minh hệ thống cảnh báo mất khả năng quan sát.
5. Kiểm tra người trực có thể truy ngược từ alert đến principal, session, query, object và network event hay không.

Không dùng dữ liệu người dùng thật hoặc thử xuất dữ liệu production để kiểm tra quy tắc. Ghi nhận các chỉ số như thời gian từ sự kiện đến cảnh báo, tỷ lệ sự kiện nhạy cảm có thể gắn với danh tính, độ trễ log, thời gian xác định phạm vi và số cảnh báo giả đã được xác minh. Khi thay đổi schema, workload hoặc pipeline dữ liệu, kiểm tra lại các quy tắc liên quan.

## 10. Bài tập tình huống

Một cảnh báo cho biết tài khoản database của dịch vụ báo cáo đăng nhập lúc 01:30 từ một máy chủ mới. Tài khoản này đọc bảng users với số hàng lớn gấp 40 lần mức thường ngày. Cùng thời điểm, cloud audit ghi nhận một snapshot mới. Chưa có log xác nhận snapshot đã được tải xuống.

Hãy trả lời:

1. Những bằng chứng nào đã xác nhận được và những điểm nào vẫn chỉ là nghi vấn?
2. Bạn cần kiểm tra log hoặc hệ thống nào để xác định snapshot có bị truy cập hay không?
3. Những thông tin nào cần thu thập để xác định password hash hoặc token có nằm trong phạm vi ảnh hưởng?
4. Hành động cô lập ban đầu nào có thể thực hiện trong khi vẫn bảo toàn bằng chứng?

**Gợi ý trả lời:** Hiện đã xác nhận có đăng nhập từ nguồn mới, truy vấn đọc khối lượng lớn và snapshot được tạo. Chưa đủ bằng chứng để kết luận snapshot đã bị tải ra ngoài. Cần kiểm tra danh tính tạo snapshot, quyền chia sẻ, object/snapshot access log, thao tác KMS, network flow và ticket backup hoặc báo cáo. Đối chiếu bảng/cột được đọc với schema để xác định có password hash, token hay dữ liệu cá nhân; đồng thời xác minh query có chạy thành công và số hàng thực tế. Có thể bảo toàn log và metadata, vô hiệu hóa principal nếu đã xác định bị lạm dụng, giới hạn quyền đọc snapshot và tăng giám sát nguồn liên quan. Mọi kết luận cần ghi rõ phần đã xác minh và phần chưa thể xác định.

Phát hiện database leak hiệu quả đòi hỏi quan sát cả đường đi của dữ liệu: từ database, qua bản sao lưu và dịch vụ export, đến nơi lưu hoặc nơi nhận. Khi log gắn được hành động với danh tính, nguồn và đích đến, đội ứng phó có thể phát hiện sớm hơn, khoanh vùng chính xác hơn và xử lý đúng mức độ ảnh hưởng của password hash cùng các credential liên quan.
