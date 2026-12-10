# Xử lý backup hỏng, thiếu hoặc không truy cập được

Backup chỉ có giá trị khi có thể tìm thấy, đọc được, giải mã được và khôi phục thành dữ liệu nhất quán trong thời gian đáp ứng yêu cầu nghiệp vụ. Một công việc sao lưu báo thành công chưa chứng minh rằng bản sao lưu có thể dùng khi xảy ra sự cố. File có thể bị hỏng âm thầm, thiếu một phần, mất metadata, nằm trong vùng lưu trữ không truy cập được hoặc phụ thuộc vào khóa mã hóa đã thất lạc.

Trong kiểm thử độ tin cậy, cần chủ động tạo và xử lý các tình huống này. Mục tiêu là phát hiện sớm bản sao lưu không sử dụng được, chọn được nguồn khôi phục đáng tin cậy, khôi phục trong giới hạn RTO/RPO và chứng minh dữ liệu sau khôi phục đáp ứng các bất biến nghiệp vụ. Bài học này thuộc module kiểm thử độ tin cậy, tập trung vào SLI/SLO, fault injection, khả năng phục hồi sau sự cố và bằng chứng kiểm thử.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt backup hỏng, backup thiếu và backup không truy cập được dựa trên triệu chứng và bằng chứng.
- Kiểm tra tính toàn vẹn của từng file, manifest, metadata, chuỗi full/incremental/differential và log phục hồi.
- Chọn nguồn khôi phục thay thế khi một bản sao lưu hoặc một thành phần của chuỗi không dùng được.
- Thiết kế kịch bản fault injection an toàn cho lỗi lưu trữ, quyền truy cập, khóa mã hóa, catalog và dữ liệu.
- Thực hiện restore trong môi trường cô lập, xác minh tính nhất quán ứng dụng và đo RTO/RPO.
- Xây dựng SLI/SLO để theo dõi khả năng khôi phục thực tế thay vì chỉ theo dõi trạng thái job backup.

## 1. Nhận diện ba nhóm sự cố

Ba nhóm sự cố có thể cùng xuất hiện nhưng cần được phân loại riêng vì cách chẩn đoán và xử lý khác nhau.

| Nhóm | Dấu hiệu thường gặp | Rủi ro chính |
|---|---|---|
| Backup hỏng | Hash không khớp, lỗi giải nén/đọc block, chữ ký sai, định dạng không hợp lệ, restore dừng giữa chừng | Dữ liệu bị thay đổi hoặc không thể đọc đầy đủ |
| Backup thiếu | Thiếu file, chunk, volume, manifest, catalog, WAL/binlog hoặc một điểm trong chuỗi incremental | Không thể dựng lại trạng thái cần thiết tại thời điểm yêu cầu |
| Backup không truy cập được | Timeout, lỗi DNS/network, quyền bị từ chối, bucket/vault không khả dụng, khóa hoặc thông tin xác thực không có | Không lấy được dữ liệu dù bản sao lưu có thể vẫn nguyên vẹn |

Không nên kết luận nguyên nhân chỉ từ một thông báo lỗi chung như “restore failed”. Hãy xác định lỗi xảy ra ở bước nào: tìm kiếm bản sao lưu, tải dữ liệu, xác minh checksum, giải mã, dựng chuỗi, áp dụng log, khởi động dịch vụ hay kiểm tra dữ liệu sau restore.

Một bản backup có checksum đúng vẫn có thể chứa dữ liệu ứng dụng đã sai trước thời điểm sao lưu. Ngược lại, một lần restore thất bại do thiếu quyền truy cập không chứng minh file backup bị hỏng. Phân biệt tính toàn vẹn vật lý, tính đầy đủ của chuỗi và tính đúng đắn logic của dữ liệu là nền tảng để chọn cách phục hồi phù hợp.

## 2. Những thành phần cần kiểm tra trước khi restore

Một bản backup thường không chỉ là một file dữ liệu. Tùy công nghệ, việc phục hồi có thể phụ thuộc vào các thành phần sau:

- **Dữ liệu backup:** file, block, snapshot, object, volume hoặc các chunk đã được lưu.
- **Manifest và checksum:** danh sách thành phần, kích thước, thứ tự, mã định danh và giá trị kiểm tra toàn vẹn.
- **Catalog và metadata:** thông tin định vị bản backup, loại backup, thời điểm, phiên bản, quan hệ phụ thuộc và chính sách lưu giữ.
- **Chuỗi log:** WAL, transaction log, binlog hoặc journal cần thiết để phục hồi đến một thời điểm cụ thể.
- **Khóa và thông tin giải mã:** khóa mã hóa, key-encryption key, secret hoặc dịch vụ quản lý khóa.
- **Cấu hình phục hồi:** phiên bản phần mềm, schema, tham số tương thích, mapping thiết bị và cấu hình dịch vụ.
- **Quyền và đường truy cập:** tài khoản, role, network route, endpoint, DNS, chứng thư và chính sách truy cập kho lưu trữ.

Trước khi thao tác, lập một bản ghi sự cố gồm mã lần chạy, mã backup, thời điểm backup, thời điểm cần khôi phục, nguồn lưu trữ, loại backup, các thành phần phụ thuộc, lỗi quan sát được và người thực hiện. Bản ghi này giúp phân biệt các lần thử và tránh vô tình thay đổi bằng chứng ban đầu.

### 2.1. Kiểm tra chuỗi backup

Backup full thường có thể làm điểm bắt đầu độc lập, trong khi backup incremental cần bản full nền và tất cả phần tăng dần theo thứ tự. Backup differential thường cần bản full nền và bản differential phù hợp. Cách triển khai cụ thể tùy sản phẩm, vì vậy phải đọc manifest và hướng dẫn phục hồi của hệ thống đang dùng thay vì suy luận chỉ từ tên file.

Ví dụ, nếu trạng thái cần khôi phục phụ thuộc vào `full-100`, `inc-101`, `inc-102` và log giao dịch đến thời điểm T, thiếu `inc-101` có thể khiến các phần sau không áp dụng được. Không thể coi `inc-102` là một bản backup độc lập nếu định dạng của nó tham chiếu dữ liệu từ phần trước.

```text
Full F100
   |
   +--> Incremental I101
            |
            +--> Incremental I102
                     |
                     +--> Transaction logs đến thời điểm T
```

Trước khi restore, xác minh:

1. Có bản full nền tương thích với điểm phục hồi cần chọn.
2. Tất cả thành phần incremental/differential bắt buộc đều tồn tại và đúng thứ tự.
3. Manifest xác nhận đúng mã định danh, kích thước và quan hệ phụ thuộc.
4. Log phục hồi liên tục đến điểm thời gian mục tiêu, không có khoảng trống không thể bù.
5. Phiên bản phần mềm và định dạng backup tương thích với công cụ restore.

Nếu thiếu một mắt xích bắt buộc, đánh dấu chuỗi đó là không đủ điều kiện khôi phục tại điểm đã chọn. Chọn một chuỗi hoàn chỉnh khác hoặc một điểm phục hồi sớm hơn có bằng chứng đầy đủ. Không ghép các phần từ nhiều chuỗi chỉ vì tên file hoặc thời gian có vẻ gần nhau.

## 3. Xử lý backup hỏng

### 3.1. Phân biệt hỏng vật lý và hỏng logic

Hỏng vật lý có thể phát hiện bằng checksum, hash, chữ ký, lỗi đọc block, lỗi giải nén hoặc lỗi định dạng. Hỏng logic xảy ra khi dữ liệu được sao lưu đã không nhất quán, đã bị xóa nhầm, đã bị mã hóa bởi mã độc hoặc chứa lỗi nghiệp vụ trước lúc backup. Kiểm tra checksum chỉ chứng minh dữ liệu đọc ra khớp với giá trị checksum đã ghi; nó không chứng minh dữ liệu có ý nghĩa nghiệp vụ đúng.

Để kiểm tra vật lý, so sánh checksum của từng thành phần với manifest đáng tin cậy. Nếu manifest và dữ liệu được lưu cùng một nơi có thể bị sửa đồng thời, hãy xác minh chữ ký hoặc nguồn metadata độc lập nếu hệ thống hỗ trợ. Kiểm tra kích thước, số chunk, phiên bản định dạng và khả năng giải mã. Với kho lưu trữ hỗ trợ kiểm tra checksum phía server, đối chiếu kết quả đó với phép kiểm tra phía client theo hợp đồng của nhà cung cấp.

### 3.2. Cô lập bản hỏng và tìm bản thay thế

Khi phát hiện backup hỏng:

1. Ghi lại mã backup, thành phần lỗi, checksum kỳ vọng, checksum thực tế, log và thời điểm phát hiện.
2. Đánh dấu bản backup hoặc chuỗi liên quan là không đủ điều kiện restore để bộ lập lịch không tiếp tục chọn nó như nguồn hợp lệ.
3. Giữ lại bản gốc và bằng chứng phục vụ điều tra; thực hiện thử nghiệm trên bản sao hoặc môi trường cô lập.
4. Tìm bản sao độc lập khác, bản full gần nhất còn hợp lệ hoặc bản lưu tại vùng/nhà cung cấp khác.
5. Kiểm tra lại toàn bộ chuỗi phụ thuộc và log trước khi bắt đầu restore từ nguồn thay thế.

Không ghi đè lên bản backup lỗi bằng dữ liệu mới rồi giữ nguyên mã định danh cũ. Việc thay thế phải tạo ra một phiên bản hoặc mã backup mới, có manifest và checksum mới để lịch sử kiểm toán vẫn phân biệt được bản ban đầu với bản thay thế.

Nếu một chunk bị hỏng trong kho deduplicated hoặc backup theo block, chỉ phục hồi chunk từ nguồn khác khi có thể xác minh đúng nội dung và đúng phiên bản. Không tự tạo chunk giả, bỏ qua lỗi đọc hoặc đánh dấu bước restore thành công khi công cụ đã bỏ qua dữ liệu bắt buộc.

### 3.3. Chọn điểm phục hồi khi một bản backup bị hỏng

Chọn điểm phục hồi theo thứ tự ưu tiên có thể kiểm chứng:

- Một chuỗi backup độc lập và đầy đủ có thể phục hồi đến điểm gần nhất đáp ứng RPO.
- Một bản full cũ hơn nhưng còn nguyên vẹn, kết hợp với log liên tục đến điểm phù hợp.
- Một bản sao ở vùng lưu trữ khác đã được xác minh độc lập.
- Nguồn dữ liệu tái tạo hoặc replica còn nhất quán, nếu đã được đánh giá và cho phép dùng làm nguồn phục hồi.

Nếu không có nguồn nào đáp ứng RPO, cần ghi rõ điểm dữ liệu gần nhất có thể khôi phục và lượng dữ liệu có nguy cơ mất. Việc chấp nhận RPO vượt mục tiêu phải được quyết định theo quy trình sự cố và thẩm quyền nghiệp vụ. Không được che giấu khoảng mất dữ liệu bằng cách báo restore thành công.

## 4. Xử lý backup thiếu

Backup thiếu có thể là thiếu toàn bộ bản, thiếu file hoặc chunk, thiếu metadata, thiếu khóa, hoặc thiếu log cần thiết để tiến đến thời điểm mục tiêu. Hãy xác định chính xác thành phần nào thiếu và thành phần đó có bắt buộc cho đường phục hồi đã chọn hay không.

### 4.1. Thiếu file hoặc chunk

Đối chiếu danh sách thành phần trong manifest với inventory thực tế ở kho lưu trữ. Kiểm tra xem object có bị xóa theo lifecycle policy, bị chuyển sang tier lưu trữ lạnh, chưa hoàn tất upload multipart hay nằm ở vùng lưu trữ khác hay không. Nếu backup được chia thành nhiều volume, xác minh thứ tự và tổng số volume.

Nếu một thành phần có thể lấy lại từ bản sao độc lập, xác minh mã backup, phiên bản, kích thước và checksum trước khi đưa vào chuỗi restore. Nếu không thể tìm thấy, loại chuỗi đó khỏi lựa chọn tại điểm phục hồi tương ứng. Có thể chọn full backup khác hoặc thời điểm sớm hơn, miễn là mọi phụ thuộc đều đầy đủ.

### 4.2. Thiếu catalog hoặc metadata

Catalog mất không nhất thiết đồng nghĩa dữ liệu backup đã mất. Tuy nhiên, nếu không có metadata đáng tin cậy để xác định loại backup, thứ tự, phiên bản và phụ thuộc, việc tự ghép file có thể dẫn đến phục hồi sai.

Hãy thử tái tạo catalog từ bản sao metadata độc lập, manifest đã ký hoặc chức năng scan được nhà cung cấp hỗ trợ. Sau khi tái tạo, so sánh danh sách backup, mã định danh, thời gian và quan hệ phụ thuộc với nguồn kiểm kê khác. Chỉ dùng catalog được tái tạo khi các quan hệ cần thiết đã được xác minh.

### 4.3. Thiếu transaction log hoặc khoảng trống log

Để phục hồi đến một thời điểm, cơ sở dữ liệu có thể cần chuỗi WAL, transaction log hoặc binlog liên tục sau bản full. Nếu thiếu một đoạn log, không thể giả định rằng log sau đó sẽ tự đưa cơ sở dữ liệu vượt qua khoảng trống.

Xác định log cuối cùng có thể áp dụng liên tục và điểm dữ liệu tương ứng. Nếu hệ thống hỗ trợ một nguồn log độc lập, hãy kiểm tra và bổ sung đoạn thiếu từ nguồn đó. Nếu không, chọn điểm phục hồi sớm hơn và tính toán RPO thực tế. Sau restore, xác minh transaction cuối cùng đã commit và những giao dịch nào không thể khôi phục.

### 4.4. Thiếu khóa mã hóa hoặc secret

Backup được mã hóa nhưng không có khóa giải mã có thể còn nguyên vẹn về mặt vật lý mà vẫn không thể sử dụng. Xác minh key ID, phiên bản khóa, quyền truy cập KMS/HSM, chính sách rotation, bản sao lưu khóa và quy trình khôi phục quyền. Không ghi khóa bí mật vào log hoặc tài liệu kiểm thử.

Kiểm thử phải chứng minh rằng người trực ca có thể lấy được khóa theo quy trình được phê duyệt, có audit trail và không phụ thuộc duy nhất vào một cá nhân hoặc một hệ thống đang nằm trong cùng miền sự cố. Nếu khóa đã bị hủy vĩnh viễn và không có bản sao hợp lệ, ghi nhận backup đó không thể giải mã; không có thao tác checksum nào khắc phục được việc mất khóa.

## 5. Xử lý backup không truy cập được

Khi backup không truy cập được, trước hết xác định lỗi thuộc lớp nào. Chẩn đoán có thể bao gồm DNS, kết nối mạng, endpoint, TLS/chứng thư, quyền IAM/ACL, tài khoản hết hạn, rate limit, sự cố vùng lưu trữ, trạng thái archive tier, quota hoặc dịch vụ quản lý khóa.

| Lớp lỗi | Cách kiểm tra | Hướng xử lý thường gặp |
|---|---|---|
| Mạng/DNS | Kiểm tra phân giải tên, route, firewall và kết nối đến endpoint | Khôi phục route hoặc rule theo thay đổi được phê duyệt |
| Xác thực | Kiểm tra danh tính dịch vụ, token, thời hạn và đồng hồ hệ thống | Cấp lại thông tin xác thực qua secret manager và kiểm tra audit |
| Phân quyền | Kiểm tra role, bucket policy, ACL và quyền đọc/giải mã | Khôi phục quyền tối thiểu cần thiết |
| Chứng thư/TLS | Kiểm tra hạn chứng thư, trust chain và cấu hình TLS | Cập nhật chứng thư hoặc trust store theo quy trình |
| Storage tier | Kiểm tra object có ở archive/cold tier và thời gian rehydrate | Khởi tạo rehydrate, tính thời gian chờ vào kế hoạch RTO |
| Dịch vụ/vùng lưu trữ | Kiểm tra trạng thái dịch vụ và endpoint thay thế | Dùng bản sao độc lập hoặc vùng dự phòng đã được kiểm chứng |
| KMS/HSM | Kiểm tra key ID, quyền decrypt và tính sẵn sàng của dịch vụ khóa | Khôi phục đường truy cập khóa theo quy trình an toàn |

Không thay đổi hàng loạt quyền hoặc tắt cơ chế bảo vệ chỉ để làm cho một lệnh restore chạy qua. Thử kết nối bằng tài khoản và quyền tối thiểu cần thiết, ghi lại thay đổi, người phê duyệt và kết quả. Nếu kho lưu trữ có thời gian rehydrate, hãy đo cả thời gian chờ đó; một bản backup không thể tải về trong thời gian yêu cầu có thể không đáp ứng RTO dù dữ liệu còn nguyên.

Nếu endpoint chính không khả dụng, kiểm tra bản sao ở vùng khác hoặc nhà cung cấp khác. Bản sao chỉ được xem là phương án dự phòng khi đã xác minh được quyền truy cập, khóa, metadata và khả năng restore độc lập. Replication có thể sao chép cả thao tác xóa hoặc dữ liệu đã hỏng, nên không mặc định replica là bản backup sạch.

## 6. Quy trình quyết định và khôi phục

Áp dụng một quy trình nhất quán để tránh chọn nhầm nguồn dữ liệu khi chịu áp lực thời gian.

### Bước 1: Xác định mục tiêu nghiệp vụ

Ghi nhận dịch vụ cần khôi phục, phạm vi dữ liệu, thời điểm dữ liệu cần đạt, mức độ chấp nhận mất dữ liệu và thời hạn dịch vụ phải hoạt động. Chuyển các yêu cầu đó thành điểm phục hồi mục tiêu, RPO và RTO đã thống nhất. Xác định người có thẩm quyền quyết định nếu không thể đáp ứng các mục tiêu.

### Bước 2: Kiểm kê các nguồn có thể dùng

Tìm backup full, incremental/differential, snapshot, transaction log, bản sao vùng khác và các bản sao offline/immutable. Với mỗi nguồn, ghi nhận tuổi dữ liệu, tính đầy đủ, checksum, metadata, khả năng giải mã, quyền truy cập và thời gian cần để lấy dữ liệu.

### Bước 3: Xác minh trước khi restore

Kiểm tra manifest, chuỗi phụ thuộc, checksum, chữ ký nếu có, khả năng giải mã và tính tương thích. Nếu công cụ có chế độ verify hoặc test-read, chạy trên bản sao hoặc theo cách không làm thay đổi nguồn. Kết quả verify không thay thế một lần restore thực tế.

### Bước 4: Chọn nguồn và ghi nhận đánh đổi

Chọn nguồn có bằng chứng tốt nhất và đáp ứng điểm phục hồi. Nếu phải dùng điểm cũ hơn, tính khoảng mất dữ liệu so với RPO. Nếu cần nguồn thay thế hoặc thao tác thủ công, ghi rõ lý do, rủi ro và người quyết định. Không kết hợp các chuỗi không có quan hệ phụ thuộc đã được chứng minh.

### Bước 5: Restore trong môi trường cô lập

Khôi phục vào môi trường kiểm thử hoặc vùng phục hồi cô lập trước khi chuyển lưu lượng sản xuất. Giữ lại nguồn backup gốc, giới hạn quyền truy cập, tránh kết nối nhầm đến hệ thống thật và không để job tự động ghi đè lên dữ liệu đang điều tra. Kiểm tra phiên bản, schema, cấu hình, khóa và các dependency cần thiết.

### Bước 6: Xác minh dữ liệu và ứng dụng

Kiểm tra tính toàn vẹn vật lý, khả năng mở dữ liệu, số lượng bản ghi, ràng buộc tham chiếu, transaction cuối cùng, chỉ mục, schema và các bất biến nghiệp vụ. Khởi động ứng dụng trong chế độ kiểm tra, chạy health check và một tập truy vấn hoặc giao dịch kiểm chứng đã định nghĩa. Với dữ liệu phân tán, đối chiếu các thành phần liên quan để bảo đảm snapshot hoặc chuỗi log tạo ra một trạng thái nhất quán.

### Bước 7: Chuyển dịch vụ và theo dõi

Chỉ chuyển lưu lượng khi các tiêu chí chấp nhận đã đạt và người có thẩm quyền xác nhận. Theo dõi lỗi, độ trễ, hàng đợi, dữ liệu phát sinh mới và các chỉ số đối soát. Giữ kế hoạch quay lui hoặc dừng chuyển đổi nếu phát hiện sai lệch sau khi mở dịch vụ.

### Bước 8: Lưu bằng chứng và cải tiến

Lưu mã backup, nguồn được chọn, manifest, kết quả kiểm tra, log restore, thời điểm bắt đầu/kết thúc, điểm dữ liệu cuối cùng, kết quả đối soát và quyết định ngoại lệ. Ghi lại nguyên nhân gốc và hành động phòng ngừa như sửa retention, sao lưu catalog/khóa, bổ sung bản sao độc lập hoặc điều chỉnh cảnh báo.

## 7. Kiểm thử fault injection cho backup/restore

Các thử nghiệm nên chạy trong môi trường được kiểm soát, dùng dữ liệu giả lập hoặc bản sao không gây tác động lên dữ liệu sản xuất. Mỗi thử nghiệm cần có điều kiện dừng, phạm vi lỗi, tiêu chí khôi phục và cách xác minh sau thử nghiệm. Không cố tình phá hủy bản backup duy nhất hoặc làm mất khóa duy nhất để mô phỏng lỗi.

| Kịch bản | Cách tiêm lỗi | Kết quả mong đợi |
|---|---|---|
| File backup bị thay đổi | Thay đổi byte trong bản sao thử nghiệm sau khi tạo checksum | Verify phát hiện sai lệch và loại bản đó khỏi nguồn restore hợp lệ |
| Chunk bị thiếu | Bỏ một chunk trong bản sao của chuỗi incremental | Manifest hoặc restore phát hiện thiếu; hệ thống chọn chuỗi khác hoặc điểm cũ hơn |
| Backup bị cắt cụt | Ngắt upload hoặc tạo file thử nghiệm không đủ kích thước | Job không công bố backup hoàn tất; restore không đánh dấu thành công |
| Catalog mất | Ẩn catalog thử nghiệm nhưng giữ metadata độc lập | Quy trình tái tạo catalog được kiểm chứng trước khi restore |
| Incremental ở sai thứ tự | Đổi thứ tự các phần trong môi trường thử nghiệm | Kiểm tra phụ thuộc từ chối chuỗi không hợp lệ |
| Transaction log bị đứt | Loại một đoạn log khỏi bản thử nghiệm | Công cụ xác định điểm cuối liên tục và báo RPO thực tế |
| Quyền đọc bị thu hồi | Gỡ quyền của tài khoản restore thử nghiệm | Lỗi truy cập được phân loại đúng; cảnh báo và quy trình cấp quyền hoạt động |
| Endpoint lưu trữ không khả dụng | Chặn endpoint chính trong thời gian kiểm soát | Hệ thống chuyển sang nguồn dự phòng đã xác minh hoặc báo không đáp ứng RTO |
| Object ở archive tier | Đặt object thử nghiệm vào tier cần rehydrate | Thời gian rehydrate được đo và tính vào thời gian phục hồi |
| Khóa không khả dụng | Dùng key ID thử nghiệm không có quyền decrypt | Restore dừng an toàn, không lộ secret và chỉ tiếp tục sau khi khôi phục khóa đúng |
| Chứng thư hết hạn | Dùng chứng thư thử nghiệm hết hạn | Lỗi TLS được nhận diện và xử lý theo runbook |
| Dữ liệu logic sai | Tạo backup thử nghiệm sau một thao tác xóa nhầm có chủ đích | Kiểm tra nghiệp vụ phát hiện dữ liệu sai dù checksum hợp lệ |
| Sự cố giữa lúc restore | Dừng tiến trình restore giữa chừng rồi khởi động lại theo hướng dẫn | Có thể tiếp tục hoặc làm lại an toàn; không công bố trạng thái hoàn tất giả |
| Replica sao chép dữ liệu hỏng | Đồng bộ một tập dữ liệu thử nghiệm đã bị sửa sang replica | Kiểm thử cho thấy replica không tự động được coi là bản backup sạch |

### 7.1. Ví dụ: chuỗi incremental thiếu một phần

Giả sử hệ thống có full backup lúc 00:00, incremental lúc 01:00, 02:00 và 03:00, cùng transaction log đến 03:45. Mục tiêu là khôi phục dữ liệu gần 03:30. Trong môi trường thử nghiệm, cố ý làm cho incremental 02:00 không thể đọc được.

1. Chạy verify và ghi lại manifest của full, từng incremental và log.
2. Bắt đầu restore đến 03:30; xác minh công cụ phát hiện mắt xích 02:00 không hợp lệ và không tuyên bố hoàn tất.
3. Cung cấp một bản sao độc lập của incremental 02:00 có checksum khớp, rồi chạy lại verify toàn chuỗi.
4. Nếu không có bản thay thế, chọn điểm phục hồi sớm nhất có chuỗi đầy đủ; xác định transaction log có thể áp dụng liên tục đến đâu.
5. Restore vào môi trường cô lập, kiểm tra transaction cuối cùng và các bất biến nghiệp vụ.
6. Đo thời gian tìm nguồn thay thế, tải dữ liệu, restore và xác minh; so sánh điểm dữ liệu cuối cùng với RPO.

Tiêu chí đạt không chỉ là lệnh restore kết thúc với mã thành công. Chuỗi được chọn phải đầy đủ, dữ liệu phải qua kiểm tra logic và báo cáo phải thể hiện chính xác thời điểm phục hồi cuối cùng.

### 7.2. Ví dụ: backup có nhưng không truy cập được

Giả sử manifest cho thấy bản full còn nguyên và checksum đã được xác minh, nhưng tài khoản restore bị từ chối quyền đọc object. Kiểm thử cần chứng minh nhóm trực ca xác định được lỗi quyền, khôi phục đúng role tối thiểu qua quy trình phê duyệt, truy cập lại object và tiếp tục restore. Đo cả thời gian chờ phê duyệt và thời gian khôi phục quyền vì chúng ảnh hưởng trực tiếp đến RTO.

Một biến thể khác là object nằm trong archive tier. Hệ thống phải nhận diện thời gian rehydrate, hiển thị trạng thái chờ và cập nhật dự báo RTO. Nếu thời gian chờ vượt ngưỡng, runbook cần chỉ ra nguồn dự phòng có thể sử dụng và người quyết định chuyển sang nguồn đó.

## 8. SLI, SLO và đo lường khả năng khôi phục

Chỉ số “backup job thành công” không đủ để mô tả khả năng khôi phục. Cần đo từ lúc tạo backup đến lúc bản backup được xác minh, rồi đến lúc dữ liệu và ứng dụng thực sự hoạt động sau restore.

| SLI | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ backup được xác minh | Số bản backup vượt qua kiểm tra / tổng số bản đến hạn kiểm tra | Mức độ tin cậy của kho backup |
| Tỷ lệ restore thành công | Số lần restore đạt đầy đủ tiêu chí / tổng số lần restore thử | Khả năng sử dụng backup trong thực tế |
| Tuổi của lần restore gần nhất đã xác minh | Thời gian từ lần diễn tập restore thành công gần nhất | Khoảng thời gian tổ chức chưa có bằng chứng phục hồi mới |
| Tỷ lệ chuỗi backup đầy đủ | Số điểm phục hồi có đủ phụ thuộc / tổng số điểm được kiểm tra | Khả năng chọn điểm phục hồi |
| Thời gian phát hiện backup lỗi | Từ lúc lỗi xuất hiện đến lúc hệ thống phát hiện | Mức độ sớm của kiểm soát toàn vẹn |
| Thời gian lấy được backup | Từ yêu cầu truy cập đến lúc dữ liệu sẵn sàng để restore | Tác động của mạng, quyền và storage tier |
| Thời gian restore đến ứng dụng sẵn sàng | Từ lúc bắt đầu phục hồi đến lúc health check và kiểm tra nghiệp vụ đạt | RTO thực tế |
| Sai lệch dữ liệu sau restore | Số bất biến hoặc đối soát không đạt | Mức độ chính xác của dữ liệu phục hồi |
| Số nguồn backup độc lập còn dùng được | Đếm các bản sao có thể truy cập, giải mã và restore độc lập | Khả năng chống sự cố ở một miền lưu trữ |

SLO cần dựa trên yêu cầu dịch vụ và mức độ quan trọng của dữ liệu. Ví dụ, có thể đặt mục tiêu rằng mọi hệ thống quan trọng phải có ít nhất một lần restore thử nghiệm đạt trong chu kỳ xác định, hoặc một tỷ lệ điểm phục hồi được xác minh phải đáp ứng RPO. Mỗi SLO cần có cửa sổ đo, phạm vi dịch vụ, điều kiện đạt và người chịu trách nhiệm.

### 8.1. Đo RTO

RTO là khoảng thời gian tối đa chấp nhận được để khôi phục dịch vụ về mức hoạt động đã định. Khi đo, ghi riêng các giai đoạn: phát hiện và quyết định, xác định nguồn backup, cấp quyền/khôi phục khóa, rehydrate hoặc tải dữ liệu, restore, áp dụng log, kiểm tra dữ liệu, khởi động ứng dụng và chuyển lưu lượng.

Điểm kết thúc RTO phải là mức sẵn sàng nghiệp vụ đã định nghĩa, không chỉ là lúc lệnh restore kết thúc. Nếu ứng dụng chưa thể xử lý giao dịch hoặc dữ liệu chưa qua đối soát, dịch vụ chưa đạt điều kiện phục hồi. Ghi lại từng mốc thời gian giúp xác định phần nào đang tiêu tốn RTO nhiều nhất.

### 8.2. Đo RPO

RPO là lượng dữ liệu tối đa có thể mất được chấp nhận sau sự cố. Ghi lại thời điểm giao dịch cuối cùng được xác nhận trong dữ liệu phục hồi và so sánh với thời điểm xảy ra sự cố hoặc thời điểm dữ liệu cần có theo định nghĩa của bài kiểm thử. Phải nêu rõ múi giờ, nguồn thời gian và loại giao dịch được tính.

Nếu thiếu log khiến chỉ khôi phục được đến 02:15 trong khi mục tiêu là 03:00, khoảng chênh cần được báo cáo rõ. Không suy ra RPO từ thời điểm tạo file backup nếu hệ thống còn dựa vào transaction log hoặc replication để giảm mất dữ liệu. Đối với hệ thống có nhiều dịch vụ, kiểm tra điểm dữ liệu của từng thành phần và bảo đảm chúng tạo thành trạng thái nghiệp vụ tương thích.

## 9. Bảo vệ để giảm nguy cơ backup hỏng hoặc mất

Các biện pháp phòng ngừa giúp giảm xác suất sự cố và tăng cơ hội có nguồn thay thế:

- Duy trì nhiều bản sao ở các miền lỗi khác nhau; cân nhắc nguyên tắc 3-2-1 và một bản offline hoặc immutable phù hợp với mô hình đe dọa.
- Kiểm tra checksum khi ghi, khi đọc và trong các lần scrub định kỳ; lưu manifest và metadata ở vị trí độc lập.
- Dùng retention và lifecycle policy có kiểm soát; cảnh báo trước khi xóa hoặc chuyển dữ liệu cần cho chuỗi phục hồi.
- Bảo vệ backup bằng quyền tối thiểu, MFA cho thao tác quản trị, audit log và cơ chế chống sửa/xóa khi phù hợp.
- Sao lưu và diễn tập khôi phục catalog, cấu hình, khóa mã hóa và thông tin cần để truy cập kho backup.
- Theo dõi dung lượng, lỗi upload, số chunk, độ trễ replication, tuổi backup và tính liên tục của transaction log.
- Thực hiện restore thử nghiệm định kỳ từ nguồn thực tế, bao gồm nguồn dự phòng và môi trường/vùng khác.
- Giữ runbook dễ truy cập ngay cả khi hệ thống tài liệu hoặc danh tính chính đang gặp sự cố.

Backup immutable hoặc replica không thay thế việc kiểm tra restore. Immutable bảo vệ khả năng bị sửa/xóa trong thời gian lưu giữ theo chính sách; nó không bảo đảm nội dung ban đầu đúng, đủ hoặc có thể giải mã. Replica tăng khả năng sẵn có nhưng có thể sao chép cả lỗi logic. Chỉ một lần khôi phục và xác minh đầy đủ mới cung cấp bằng chứng về khả năng phục hồi đầu cuối.

## 10. Bằng chứng và tiêu chí hoàn tất một bài kiểm thử

Một báo cáo restore có thể được người khác kiểm tra lại cần ghi:

- Mục tiêu, phạm vi, môi trường, mã lần chạy và người thực hiện.
- RPO/RTO mục tiêu, điểm phục hồi mong muốn và lý do chọn điểm đó.
- Danh sách nguồn backup, mã định danh, manifest, chuỗi phụ thuộc và kết quả checksum/chữ ký.
- Các lỗi được tiêm hoặc quan sát, thời điểm, thành phần ảnh hưởng và log liên quan.
- Quyết định loại bỏ nguồn lỗi, chọn nguồn thay thế hoặc chấp nhận điểm phục hồi cũ hơn.
- Thời gian từng giai đoạn, thời điểm dữ liệu cuối cùng và thời điểm ứng dụng sẵn sàng.
- Kết quả kiểm tra logic, đối soát dữ liệu, health check và giao dịch thử.
- Sai lệch so với RTO/RPO, ngoại lệ đã được phê duyệt và hành động khắc phục.

Một lần kiểm thử chỉ được đánh dấu đạt khi:

1. Nguồn được chọn có manifest và chuỗi phụ thuộc hợp lệ; các thành phần cần thiết đều đọc được và giải mã được.
2. Restore hoàn tất mà không bỏ qua dữ liệu bắt buộc hoặc che giấu lỗi.
3. Dữ liệu sau restore đáp ứng các kiểm tra kỹ thuật và bất biến nghiệp vụ đã định nghĩa.
4. Thời điểm dữ liệu cuối cùng đáp ứng RPO, thời điểm dịch vụ sẵn sàng đáp ứng RTO, hoặc ngoại lệ được ghi nhận và phê duyệt đúng quy trình.
5. Bằng chứng đủ để tái hiện đường phục hồi và giải thích mọi quyết định.

Nếu không tìm được backup hợp lệ, kết quả là thất bại của khả năng khôi phục và cần một kế hoạch xử lý sự cố. Nếu restore thành công nhưng vượt RTO hoặc RPO, ghi nhận là không đạt mục tiêu tương ứng. Nếu cần thao tác thủ công để mở khóa hoặc khôi phục quyền, đo thời gian đó và lưu audit trail; không loại bỏ thời gian này khỏi kết quả chỉ vì thao tác được thực hiện ngoài công cụ backup.

## 11. Quy trình thực hành tổng hợp

Khi gặp cảnh báo backup hỏng, thiếu hoặc không truy cập được, hãy thực hiện theo trình tự sau:

1. Phân loại lỗi và khoanh vùng bước thất bại: inventory, truy cập, đọc, kiểm tra, giải mã, dựng chuỗi, áp dụng log hay xác minh ứng dụng.
2. Bảo toàn log, manifest và bản gốc; ghi mã backup, thời điểm và phạm vi ảnh hưởng.
3. Kiểm tra nguồn độc lập, catalog, khóa và các thành phần phụ thuộc để xác định chuỗi nào còn đủ điều kiện.
4. Chọn điểm phục hồi đáp ứng yêu cầu nghiệp vụ; tính trước RPO thực tế và thời gian lấy dữ liệu.
5. Restore trong môi trường cô lập, xác minh dữ liệu và ứng dụng bằng các tiêu chí định trước.
6. Chỉ chuyển dịch vụ sau khi có bằng chứng đạt và quyết định phù hợp; theo dõi đối soát sau chuyển đổi.
7. Báo cáo RTO/RPO thực tế, nguyên nhân gốc, nguồn backup không hợp lệ và hành động phòng ngừa.

Khả năng backup đáng tin cậy được chứng minh bằng việc có thể phục hồi dữ liệu đúng và dịch vụ hoạt động trở lại khi nguồn backup chính gặp sự cố. Phát hiện bản hỏng sớm, hiểu đầy đủ chuỗi phụ thuộc, duy trì quyền và khóa, có nguồn độc lập, rồi diễn tập restore với bằng chứng rõ ràng sẽ giúp tổ chức xử lý được cả backup hỏng, thiếu lẫn không truy cập được.
