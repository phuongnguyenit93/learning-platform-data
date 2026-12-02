# Khi nào quay lại phiên bản cũ làm tình hình xấu hơn

Rollback thường được xem là cách nhanh nhất để thoát khỏi một release lỗi: đưa traffic về bản ổn định trước đó và khôi phục hành vi quen thuộc. Cách này hữu ích khi phiên bản cũ vẫn tương thích với trạng thái hiện tại của hệ thống. Nhưng trong nhiều hệ thống đang hoạt động, dữ liệu, schema, message, cấu hình và các dịch vụ phụ thuộc đã thay đổi trong lúc phiên bản mới chạy. Khi đó, quay lại binary cũ có thể tạo ra một lỗi mới nghiêm trọng hơn lỗi ban đầu.

Một phiên bản cũ từng hoạt động tốt không có nghĩa nó còn an toàn với trạng thái hiện tại. Nó có thể không đọc được dữ liệu mới, ghi đè thông tin đã cập nhật, phát message theo contract lỗi thời, bỏ qua một bản vá bảo mật hoặc không tương thích với dependency đã được nâng cấp. Nếu nhiều thành phần đã chuyển đổi một phần, rollback một service riêng lẻ còn có thể tạo ra tổ hợp phiên bản chưa từng được kiểm thử.

Quyết định phục hồi cần đánh giá **trạng thái hiện tại của hệ thống**, không chỉ so sánh hai artifact. Bài học này giúp nhận diện các trường hợp rollback làm tình hình xấu hơn, chọn giữa rollback có kiểm soát và forward-fix, đồng thời thiết kế release để luôn có đường phục hồi an toàn.

## 1. Rollback không phải lúc nào cũng đảo ngược được trạng thái

Rollback thường đưa một thành phần về artifact hoặc cấu hình trước đó. Nó không tự động đưa mọi thành phần liên quan về trạng thái trước release.

Một lần phát hành có thể đã làm thay đổi nhiều lớp:

- **Application artifact:** binary, container image, package hoặc runtime.
- **Configuration:** biến môi trường, feature flag, secret reference, routing và policy.
- **Database:** schema, dữ liệu, index, constraint và migration history.
- **Message/event:** event đã publish, message đang nằm trong queue, consumer offset và dữ liệu đã xử lý.
- **External systems:** payment provider, email, webhook, identity provider và cloud resource.
- **Runtime topology:** replica, service endpoint, connection pool, cache và worker.
- **Security posture:** bản vá, quyền, certificate, signing key và trust policy.

Nếu chỉ rollback image trong khi database đã chuyển sang schema mới, hệ thống sẽ ở trạng thái lai. Nếu revert cấu hình trong khi token hoặc certificate đã được rotate, client có thể mất khả năng xác thực. Nếu quay lại consumer cũ sau khi producer đã phát message mới, queue có thể chứa dữ liệu mà consumer cũ không hiểu.

Vì vậy, cần hỏi “phiên bản cũ có tương thích với trạng thái hiện tại không?” trước khi hỏi “làm sao triển khai lại phiên bản cũ?”.

## 2. Phân biệt các lớp rollback

Từ “rollback” có thể chỉ nhiều hành động khác nhau. Cần gọi đúng lớp để tránh kỳ vọng sai:

| Hành động | Thay đổi gì? | Điều không tự được hoàn tác |
|---|---|---|
| Artifact rollback | Chạy lại binary/image cũ | Schema, dữ liệu và side effect |
| Traffic rollback | Chuyển request về backend hoặc pool cũ | Job đã chạy và dữ liệu đã ghi |
| Configuration rollback | Khôi phục giá trị cấu hình trước | Tác động đã phát sinh từ cấu hình mới |
| Feature disable | Ngăn nhánh tính năng tiếp tục được kích hoạt | Request đang chạy và side effect đã commit |
| Database restore/migration ngược | Phục hồi hoặc chuyển dữ liệu theo kế hoạch riêng | Giao dịch hợp lệ sau thời điểm phục hồi có thể bị ảnh hưởng |
| Message compensation | Sửa hoặc bù tác động của event đã xử lý | Lịch sử message và tác động ngoài hệ thống |

Một số tình huống chỉ cần tắt feature flag hoặc chuyển traffic. Một số cần rollback artifact. Một số khác cần giữ nguyên artifact hiện tại và phát hành bản sửa. Không nên dùng rollback toàn bộ chỉ vì một thành phần gặp lỗi nếu có cách giới hạn tác động an toàn hơn.

## 3. Trường hợp nguy hiểm: schema đã thay đổi theo hướng không tương thích

Database schema là lý do phổ biến khiến rollback binary cũ thất bại.

Ví dụ, phiên bản mới đã:
- Xóa cột mà phiên bản cũ còn truy vấn.
- Đổi tên cột hoặc đổi kiểu dữ liệu.
- Thay đổi constraint khiến câu lệnh ghi cũ bị từ chối.
- Chuyển dữ liệu sang định dạng mới mà code cũ không đọc được.
- Xóa bảng hoặc index mà phiên bản cũ cần.
- Thay đổi semantics của một trường dù tên và kiểu vẫn giữ nguyên.

Khi đó, binary cũ có thể không khởi động, lỗi truy vấn, ghi dữ liệu sai hoặc âm thầm diễn giải giá trị theo nghĩa cũ.

Ví dụ: bản mới chuyển trạng thái đơn hàng từ chuỗi tự do sang enum có giá trị mới như PARTIALLY_FULFILLED. Bản cũ chỉ biết CREATED, PAID và FULFILLED. Khi đọc record mới, bản cũ có thể trả lỗi, bỏ qua trạng thái hoặc xử lý đơn hàng sai.

Trước khi rollback, kiểm tra schema thực tế, migration ledger, dữ liệu đã ghi và các giá trị mới đã xuất hiện hay chưa. Nếu thay đổi phá vỡ đã được áp dụng, forward-fix thường an toàn hơn: giữ schema hiện tại, sửa code mới để xử lý đúng hoặc triển khai một adapter tương thích.

## 4. Trường hợp nguy hiểm: dữ liệu đã được ghi theo semantics mới

Schema có thể không thay đổi nhưng ý nghĩa dữ liệu đã thay đổi. Đây là loại incompatibility khó phát hiện hơn.

Ví dụ:

- Phiên bản mới lưu tiền theo đơn vị nhỏ nhất của tiền tệ; bản cũ hiểu giá trị là đơn vị lớn.
- Trường timestamp chuyển từ local time sang UTC.
- Một trường boolean được diễn giải thành ba trạng thái.
- Quy tắc làm tròn hoặc tính phí đã thay đổi.
- ID mới được tạo theo format mà parser cũ không hỗ trợ.
- Dữ liệu đã được chuẩn hóa hoặc mã hóa theo quy tắc mới.

Binary cũ có thể đọc được record nhưng tạo kết quả sai mà không crash. Đây có thể nguy hiểm hơn lỗi hiển thị rõ ràng vì dữ liệu sai tiếp tục được ghi hoặc lan sang hệ thống khác.

Cần kiểm tra không chỉ schema mà cả semantics, phạm vi record đã cập nhật, tỷ lệ dữ liệu mới và khả năng đọc/ghi của phiên bản cũ. Nếu dữ liệu mới đã trở thành trạng thái chuẩn, quay về code cũ có thể làm hỏng tính đúng đắn của nghiệp vụ.

## 5. Trường hợp nguy hiểm: message mới đã vào queue hoặc event store

Trong hệ thống bất đồng bộ, producer và consumer có thể được triển khai ở thời điểm khác nhau. Sau khi producer mới phát message theo schema mới, rollback consumer về phiên bản cũ có thể làm message bị từ chối hoặc xử lý sai.

Các tình huống thường gặp:

- Message có thêm field bắt buộc hoặc đổi tên field.
- Enum mới được producer phát nhưng consumer cũ không nhận diện.
- Event semantics thay đổi dù schema không đổi.
- Consumer mới đã ghi dữ liệu theo format mới.
- Event replay có thể phát lại message mới sau nhiều giờ hoặc nhiều ngày.
- Queue có message của cả phiên bản cũ và mới trong cùng backlog.

Trước khi rollback consumer, xác định producer nào đang phát message, message version nào còn tồn tại, consumer group đã xử lý đến đâu và replay có thể xảy ra không. Có thể cần giữ consumer mới nhưng sửa logic, chuyển producer về format tương thích hoặc dùng adapter đọc cả hai schema.

Không purge queue chỉ để làm cho consumer cũ khởi động được. Message có thể đại diện cho giao dịch hợp lệ. Nếu phải cách ly hoặc chuyển đổi message, cần có kế hoạch bảo toàn, deduplication và replay.

## 6. Trường hợp nguy hiểm: side effect đã xảy ra ngoài hệ thống

Rollback code không thể thu hồi một hành động mà hệ thống khác đã thực hiện.

Ví dụ:
- Payment provider đã capture tiền.
- Email hoặc SMS đã được gửi.
- Webhook đã kích hoạt quy trình ở đối tác.
- Một shipment đã được tạo.
- Message đã khiến consumer thực hiện hành động.
- Cloud resource đã bị xóa hoặc tạo mới.
- Quyền truy cập đã được cấp hoặc thu hồi.

Khi phiên bản cũ chạy lại, nó có thể tiếp tục xử lý cùng giao dịch theo logic khác và tạo side effect thứ hai. Ví dụ, bản cũ không nhận ra payment attempt mới đã capture, nên thử thanh toán lại.

Cần tra cứu trạng thái ở hệ thống có thẩm quyền, dùng transaction ID hoặc idempotency key, phân loại requested/accepted/completed/unknown và thực hiện compensation khi cần. Không giả định rollback image sẽ hoàn tác giao dịch hoặc xóa dấu vết.

## 7. Trường hợp nguy hiểm: phiên bản cũ chứa lỗ hổng bảo mật đã được vá

Rollback có thể đưa hệ thống trở lại một phiên bản có lỗ hổng đã biết. Nếu release mới bao gồm bản vá bảo mật, certificate validation, authorization fix hoặc dependency update để khắc phục CVE, quay về bản cũ có thể mở lại đường tấn công.

Cần xem xét:

- Release mới có bản vá bảo mật hoặc thay đổi trust policy không?
- Lỗ hổng có đang bị khai thác hoặc có exploit công khai không?
- Phiên bản cũ có thể được cô lập đủ để giảm rủi ro không?
- Có thể forward-fix trên nền code đã vá không?
- Dependency hoặc base image cũ có còn được hỗ trợ?
- Rollback có làm khôi phục credential, endpoint hoặc permission đã bị thu hồi không?

Nếu release mới có bản vá quan trọng, ưu tiên sửa tiếp trên nhánh đã vá hoặc triển khai một bản hotfix tương thích. Chỉ dùng phiên bản cũ như biện pháp tạm thời khi rủi ro được đánh giá, có containment rõ và thời hạn loại bỏ cụ thể.

Không đánh đồng “phiên bản trước ổn định” với “phiên bản trước an toàn”. Trạng thái bảo mật là một phần của điều kiện rollback.

## 8. Trường hợp nguy hiểm: dependency đã được nâng cấp độc lập

Một service có thể phụ thuộc vào database, broker, API, runtime, protocol hoặc thư viện dùng chung. Nếu dependency đã được nâng cấp và không còn hỗ trợ phiên bản cũ, rollback service có thể tạo lỗi tương thích.

Ví dụ:

- Database đã ngừng hỗ trợ authentication method cũ.
- API upstream đã bỏ field hoặc endpoint cũ.
- Broker đã chuyển protocol hoặc schema policy.
- Runtime hoặc base image không còn thư viện mà binary cũ cần.
- TLS policy mới từ chối cipher hoặc certificate mà client cũ sử dụng.
- Shared library hoặc service contract đã đổi.

Cần kiểm tra dependency version và compatibility matrix ở thời điểm rollback. Không chỉ nhìn manifest của service; xác minh trạng thái thật của upstream/downstream và các policy đang có hiệu lực.

Nếu dependency không thể rollback an toàn, hãy sửa service hiện tại để tương thích với dependency mới hoặc deploy một adapter. Việc đưa toàn bộ dependency về phiên bản cũ có thể mở rộng phạm vi ảnh hưởng và tạo thêm downtime.

## 9. Trường hợp nguy hiểm: rollout đã tạo trạng thái mixed-version

Trong rolling deployment, canary hoặc blue-green, có thể tồn tại nhiều phiên bản cùng hoạt động. Nếu một phần instance mới đã xử lý request hoặc ghi dữ liệu, rollback chỉ một số replica có thể tạo tổ hợp chưa được kiểm thử.

Ví dụ:
- Replica mới ghi dữ liệu theo format mới, replica cũ đọc cùng bảng.
- Producer mới phát event trong khi consumer cũ vẫn chạy.
- Worker mới claim job theo semantics khác với worker cũ.
- Cache key mới và cũ cùng tồn tại.
- Request được xử lý qua nhiều service ở các version khác nhau.

Cần lập inventory instance và version, xác định request nào đi qua từng version và dữ liệu nào được tạo. Nếu hệ thống yêu cầu compatibility trong giai đoạn overlap, hãy xác minh các tổ hợp còn chạy.

Không scale down candidate trước khi biết nó còn job đang chạy hoặc message đang xử lý không. Có thể cần drain, pause consumer hoặc chờ transaction hoàn tất trước khi chuyển traffic.

## 10. Trường hợp nguy hiểm: rollback cấu hình làm mất điều kiện vận hành hiện tại

Cấu hình có thể thay đổi độc lập với artifact. Một release có thể đã:
- Rotate secret hoặc certificate.
- Đổi endpoint, DNS hoặc routing.
- Thay pool size, timeout hoặc retry policy.
- Cấp quyền mới hoặc thu hồi quyền cũ.
- Bật feature flag hoặc đổi cohort.
- Thay encryption key hoặc format cấu hình.

Nếu khôi phục toàn bộ config snapshot cũ, hệ thống có thể sử dụng credential đã thu hồi, gọi endpoint cũ không còn tồn tại hoặc khôi phục quyền không còn được phép.

Hãy phân loại config theo loại và tính chất: có thể rollback trực tiếp, cần chuyển đổi tương thích, hay không được phục hồi vì lý do bảo mật. Với secret/certificate, dùng quy trình rotation riêng và xác minh consumer. Với routing, kiểm tra DNS TTL, connection pool và backend health. Với feature flag, đánh giá request đang chạy và side effect đã bắt đầu.

## 11. Trường hợp nguy hiểm: rollback phá vỡ tiến trình migration hoặc job đang chạy

Một migration hoặc background job có thể đã chạy một phần. Nếu rollback ứng dụng hoặc manifest trong khi job còn hoạt động, hệ thống có thể rơi vào trạng thái không nhất quán.

Ví dụ:
- Backfill đã cập nhật một số partition nhưng chưa hoàn tất.
- Migration DDL đã commit nhưng ledger chưa được ghi.
- Worker mới đang xử lý message theo checkpoint mới.
- Job định kỳ đã tạo các bản ghi nhưng chưa cập nhật trạng thái cuối.
- Một thao tác cleanup đã xóa dữ liệu tạm mà phiên bản cũ còn cần.

Trước khi rollback, xác định job còn chạy không, checkpoint ở đâu, batch nào đã commit, lock/lease còn được giữ không và thao tác có thể resume hoặc idempotent không. Không xóa job hoặc lock record chỉ để pipeline chuyển sang bước tiếp theo.

Nếu trạng thái không rõ, giữ rollout ở trạng thái hold, truy vấn nguồn dữ liệu có thẩm quyền và đối soát trước khi thay đổi tiếp.

## 12. Khi rollback có thể làm tăng blast radius

Rollback có thể biến một lỗi giới hạn thành lỗi toàn hệ thống khi:

- Candidate chỉ ảnh hưởng một cohort nhưng rollback đưa toàn bộ traffic về bản cũ có incompatibility.
- Phiên bản cũ không hỗ trợ schema hoặc message đã được tạo bởi candidate.
- Một service bị rollback làm nhiều consumer downstream không còn nhận contract mong đợi.
- Rollback đồng thời nhiều service tạo ra tổ hợp version chưa từng được kiểm thử.
- Quay về config cũ làm mất kết nối với dependency đã chuyển đổi.
- Rollback mở lại lỗ hổng bảo mật hoặc credential đã bị thu hồi.

Hãy so sánh blast radius của các lựa chọn: giữ nguyên candidate và tắt feature, chuyển traffic một phần, rollback riêng service, forward-fix hoặc phục hồi dữ liệu. Chọn hành động giới hạn tác động trong khi vẫn duy trì tính tương thích của toàn hệ thống.

## 13. Ma trận quyết định: rollback hay forward-fix?

Bảng sau là khung tham khảo. Quyết định thực tế phải dựa trên bằng chứng về trạng thái hệ thống.

| Điều kiện | Rollback có thể phù hợp khi | Forward-fix thường phù hợp hơn khi |
|---|---|---|
| Schema | Schema vẫn tương thích với bản cũ | Migration phá vỡ đã áp dụng |
| Dữ liệu | Dữ liệu mới vẫn đọc/ghi an toàn bằng bản cũ | Semantics hoặc format dữ liệu đã đổi |
| Message | Queue không có message mới hoặc bản cũ đọc được | Message mới đã phát và consumer cũ không hiểu |
| Side effect | Chưa có hoặc đã được đối soát | Side effect đang diễn ra hoặc chưa rõ |
| Security | Bản cũ không mở lại lỗ hổng nghiêm trọng | Bản mới chứa bản vá bảo mật quan trọng |
| Dependency | Upstream/downstream vẫn hỗ trợ bản cũ | Dependency đã chuyển và không thể quay lại |
| Mixed version | Tổ hợp cũ/mới được kiểm thử | Tổ hợp rollback chưa được kiểm chứng |
| Recovery time | Rollback nhanh và đã diễn tập | Rollback cần migration ngược hoặc restore rủi ro |
| Root cause | Lỗi nằm riêng trong candidate và bản cũ an toàn | Lỗi nằm ở dữ liệu, config hoặc dependency chung |

Có thể chọn hành động trung gian: tắt feature flag, dừng mở rộng canary, chuyển traffic cho một cohort, giữ consumer tương thích hoặc triển khai adapter. Không cần ép quyết định thành rollback toàn bộ hoặc giữ nguyên toàn bộ.

## 14. Quy trình đánh giá trước khi rollback

Trước khi chạy rollback trong production, hãy đi qua các bước sau:

1. **Xác định mục tiêu:** cần ngừng lỗi nào, giảm tác động nào và mức dịch vụ tối thiểu cần giữ?
2. **Đóng băng mở rộng:** dừng promotion hoặc tăng traffic trong khi đánh giá.
3. **Xác định trạng thái hiện tại:** artifact digest, config revision, schema version, queue và các operation đang chạy.
4. **Lập phạm vi mixed-version:** service, worker, region, tenant và cohort đang chạy phiên bản nào.
5. **Kiểm tra tương thích:** binary cũ với schema, dữ liệu, message, config và dependency hiện tại.
6. **Kiểm tra security:** xác định bản cũ có bỏ bản vá hoặc khôi phục quyền/credential không an toàn không.
7. **Đánh giá side effect:** tra cứu giao dịch, webhook, message và thao tác ngoài hệ thống.
8. **Ước lượng blast radius:** so sánh rollback, feature disable, traffic shift và forward-fix.
9. **Chọn phương án và owner:** ghi rõ người quyết định, hành động, điều kiện dừng và tiêu chí thành công.
10. **Thực hiện theo từng bước:** thay đổi một lớp có kiểm soát, quan sát và xác minh trước khi tiếp tục.

Nếu thiếu bằng chứng về tương thích, không giả định rollback an toàn. Giữ trạng thái hold, giới hạn traffic hoặc vô hiệu hóa hành vi gây lỗi trong khi điều tra.

## 15. Khi nào forward-fix là lựa chọn an toàn hơn?

Forward-fix là triển khai một phiên bản mới sửa lỗi trên nền trạng thái hiện tại. Nó thường phù hợp khi hệ thống đã chuyển sang trạng thái mà binary cũ không còn hiểu hoặc không thể khôi phục an toàn.

Các trường hợp thường ưu tiên forward-fix:

- Schema đã contract hoặc dữ liệu đã chuyển sang format mới.
- Producer đã phát message mới mà consumer cũ không thể xử lý.
- Bản mới có bản vá bảo mật cần giữ.
- Dependency đã được nâng cấp và không thể quay lại.
- Side effect đã xảy ra và cần code mới để đối soát hoặc bù trừ.
- Rollback tạo tổ hợp mixed-version không tương thích.
- Migration ngược có nguy cơ mất dữ liệu hoặc lock kéo dài.

Một forward-fix nên có phạm vi tối thiểu, sửa nguyên nhân đã xác định và giữ các thay đổi tương thích cần thiết. Không đưa thêm refactor hoặc tính năng không liên quan vào hotfix. Artifact mới cần được build từ source tin cậy, kiểm thử trọng điểm và promotion theo canary nếu điều kiện cho phép.

## 16. Tách giảm tác động khỏi sửa nguyên nhân

Trong incident, có thể cần hai luồng hành động:

**Giảm tác động ngay:** tắt feature flag, dừng consumer, pause job, chuyển traffic, giới hạn tenant hoặc chặn một endpoint.

**Sửa nguyên nhân:** sửa code, migration, contract, cấu hình hoặc dependency; sau đó build và triển khai bản sửa.

Tách hai luồng giúp đội ngũ không phải rollback toàn bộ chỉ để dừng một hành vi lỗi. Tuy nhiên, biện pháp giảm tác động phải được xác minh: request mới không còn đi vào nhánh gây lỗi, in-flight work được xử lý và side effect không tiếp tục phát sinh ngoài ý muốn.

Không dùng feature flag nếu nhánh lỗi đã ảnh hưởng đến startup, authentication hoặc một thành phần nền mà flag không thể kiểm soát. Trong trường hợp đó, cần traffic shift hoặc thay artifact theo kế hoạch phục hồi.

## 17. Ví dụ: rollback Orders API sau khi schema và dữ liệu đã đổi

Giả sử phiên bản Orders API mới thay đổi cách lưu trạng thái fulfillment. Migration đã thêm trường mới, backfill đã chạy cho phần lớn đơn hàng và candidate đã ghi một số trạng thái mới. Sau đó, một lỗi khiến đơn hàng ở trạng thái PARTIALLY_FULFILLED không được tính đúng trong báo cáo.

Nếu rollback binary cũ ngay:
- Code cũ không nhận diện trạng thái mới.
- Một số query có thể bỏ qua hoặc diễn giải sai record.
- Worker cũ có thể phát lại event theo semantics trước.
- Báo cáo có thể tạo kết quả sai hoặc ghi đè trạng thái mới.

Phương án an toàn hơn:

1. Dừng mở rộng release và tắt nhánh báo cáo mới nếu có thể.
2. Xác định record đã backfill, record đã được cập nhật bởi traffic và event đã phát.
3. Kiểm tra binary cũ với schema và các giá trị mới bằng dữ liệu đại diện.
4. Nếu không tương thích, giữ schema và dữ liệu hiện tại.
5. Sửa logic báo cáo trong một forward-fix nhỏ, vẫn hiểu cả trạng thái cũ và mới.
6. Chạy kiểm thử contract, truy vấn đối soát và canary trên cohort giới hạn.
7. Chỉ mở rộng khi số liệu báo cáo khớp nguồn dữ liệu chuẩn.

Trong trường hợp này, rollback code có thể làm sai dữ liệu nghiệp vụ trên diện rộng; forward-fix giữ trạng thái dữ liệu hiện tại và sửa cách đọc là lựa chọn an toàn hơn.

## 18. Ví dụ: bản mới vá bảo mật nhưng có regression hiệu năng

Giả sử release mới cập nhật thư viện TLS để khắc phục lỗ hổng, nhưng một số client cũ có handshake latency tăng. Rollback về image trước có thể giảm latency nhưng cũng đưa thư viện dễ bị khai thác trở lại.

Cách xử lý nên xem xét:

1. Xác định mức độ nghiêm trọng và khả năng khai thác của lỗ hổng đã vá.
2. Giữ bản vá bảo mật trong artifact đang phục vụ.
3. Phân loại client bị ảnh hưởng theo version và cipher/protocol.
4. Tìm cấu hình tương thích hoặc cập nhật client mà không hạ trust policy.
5. Tạo hotfix trên dependency đã vá và kiểm tra handshake, latency, security policy.
6. Triển khai canary, theo dõi cả security signal và performance.
7. Chỉ cân nhắc fallback tạm thời nếu có containment được security owner phê duyệt và thời hạn rõ ràng.

Ví dụ này cho thấy metric hiệu năng không thể là tiêu chí duy nhất cho rollback. Tình trạng bảo mật và mức rủi ro của phiên bản cũ phải được đưa vào quyết định.

## 19. Thực hiện rollback có kiểm soát khi đã xác nhận an toàn

Nếu đánh giá cho thấy rollback phù hợp, thực hiện theo một chuỗi có thể dừng ở từng checkpoint:

1. Ghi lại release hiện tại, target revision và lý do rollback.
2. Dừng promotion và khóa các pipeline có thể ghi đè thay đổi.
3. Xác nhận artifact cũ, digest và nguồn gốc vẫn đáng tin.
4. Xác nhận schema, data, message, config và dependency tương thích.
5. Xử lý hoặc drain request/job đang chạy theo policy.
6. Chuyển traffic hoặc triển khai artifact cũ trong phạm vi đã định.
7. Theo dõi readiness, error rate, latency và các metric nghiệp vụ.
8. Kiểm tra side effect và đối soát dữ liệu.
9. Xác nhận các thành phần liên quan đang ở tổ hợp version được hỗ trợ.
10. Lưu recovery record và quyết định tiếp theo.

Không rollback tất cả service cùng lúc nếu dependency graph yêu cầu thứ tự. Có thể cần chuyển producer trước, giữ consumer mới, hoặc chỉ rollback một service sau khi adapter tương thích đã sẵn sàng.

Nếu bất kỳ checkpoint nào cho thấy dữ liệu sai, error tăng hoặc dependency không tương thích, dừng chuỗi và quay lại trạng thái phục hồi đã được xác minh.

## 20. Thiết kế release để rollback luôn có đường lui

Khả năng rollback phải được thiết kế trước khi deploy. Một số thực hành giúp giữ lựa chọn phục hồi:

- Dùng expand-and-contract cho schema.
- Duy trì API và message compatibility trong cửa sổ version overlap.
- Đưa feature flag tại ranh giới side effect quan trọng.
- Pin artifact bằng digest và giữ lại bản build tin cậy.
- Lưu config revision, migration version và release metadata.
- Kiểm thử rollback với dữ liệu đã được candidate tạo ra.
- Kiểm tra consumer cũ với message mới nếu có thể xảy ra.
- Dùng idempotency và reconciliation cho side effect.
- Có runbook dừng traffic, drain worker và phục hồi.
- Xác định bản vá bảo mật hoặc dependency không được phép rollback.
- Diễn tập forward-fix và restore trên môi trường gần production.

Một release gate tốt không chỉ hỏi “candidate có thể deploy không?” mà còn hỏi “nếu candidate gây lỗi sau khi ghi dữ liệu, chúng ta có thể phục hồi bằng cách nào?”. Nếu không có câu trả lời, cần giảm phạm vi release hoặc bổ sung compatibility trước khi mở rộng.

## 21. Ghi nhận quyết định và bằng chứng

Recovery record nên cho biết vì sao rollback được chọn hoặc bị loại trừ. Nội dung nên gồm:

- Incident ID, release ID và thời điểm phát hiện.
- Artifact digest, version và config revision hiện tại.
- Target revision được cân nhắc.
- Schema/migration version và loại dữ liệu đã thay đổi.
- Message schema, queue backlog và consumer version.
- Dependency và security posture.
- Side effect đã xảy ra, đang chạy hoặc chưa rõ.
- Các phương án đã đánh giá: rollback, disable, traffic shift, forward-fix, restore.
- Blast radius và lý do chọn phương án.
- Owner, người phê duyệt và checkpoint.
- Smoke test, business verification và reconciliation result.
- Tác động còn lại và hành động tiếp theo.

Không lưu secret, token hoặc dữ liệu cá nhân không cần thiết trong record. Dùng định danh giao dịch và tham chiếu đến hệ thống có phân quyền.

## 22. Checklist: khi nào phiên bản cũ có thể làm tình hình xấu hơn?

Trước khi rollback, hãy xác nhận:

- [ ] Schema hiện tại vẫn tương thích với binary cũ.
- [ ] Dữ liệu đã ghi không chứa format hoặc semantics mà bản cũ hiểu sai.
- [ ] Migration, backfill và job đang chạy đã được xác định trạng thái.
- [ ] Message mới trong queue/event store được consumer cũ xử lý an toàn.
- [ ] Side effect ngoài hệ thống đã được tra cứu và đối soát.
- [ ] Phiên bản cũ không mở lại lỗ hổng bảo mật hoặc trust policy đã loại bỏ.
- [ ] Dependency, protocol, database và runtime vẫn hỗ trợ phiên bản cũ.
- [ ] Mixed-version topology và thứ tự rollback đã được đánh giá.
- [ ] Secret, certificate, key và cấu hình hiện tại tương thích với bản cũ.
- [ ] Artifact cũ có digest và nguồn gốc tin cậy.
- [ ] Blast radius của rollback thấp hơn hoặc có thể kiểm soát hơn các lựa chọn khác.
- [ ] Có phương án dừng, drain, traffic shift và phục hồi tại từng checkpoint.
- [ ] Forward-fix hoặc feature disable đã được xem xét.
- [ ] Sau hành động có health check, smoke test, business verification và reconciliation.
- [ ] Quyết định và bằng chứng được ghi vào recovery record.

Rollback chỉ an toàn khi phiên bản cũ còn tương thích với dữ liệu, hợp đồng, dependency và trạng thái bảo mật hiện tại. Nếu release đã làm thay đổi schema, semantics dữ liệu, message hoặc side effect, quay lại binary cũ có thể tạo thêm lỗi hoặc mở rộng phạm vi ảnh hưởng. Khi đó, hãy giữ trạng thái đã chuyển đổi, giới hạn hành vi gây lỗi và phát hành forward-fix có kiểm soát. Thiết kế compatibility và kiểm thử phục hồi từ trước giúp đội ngũ chọn đúng cách xử lý khi sự cố xảy ra, thay vì mặc định quay lại phiên bản trước.

