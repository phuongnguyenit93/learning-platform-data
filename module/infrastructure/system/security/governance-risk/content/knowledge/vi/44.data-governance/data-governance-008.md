# Data sharing governance

Trong chương **Data governance**, quản trị chia sẻ dữ liệu là tập hợp nguyên tắc, vai trò, quy trình, thỏa thuận và biện pháp kiểm soát giúp tổ chức quyết định dữ liệu nào được chia sẻ, chia sẻ với ai, vì mục đích gì, trong phạm vi nào, bằng phương thức nào và trong thời gian bao lâu. Hoạt động này áp dụng cho cả chia sẻ nội bộ giữa các đơn vị và chia sẻ bên ngoài với khách hàng, đối tác, nhà cung cấp, cơ quan có thẩm quyền hoặc bên xử lý dữ liệu.

Trong module **SECURITY_GOVERNANCE_RISK**, chia sẻ dữ liệu cần được quản lý đồng thời theo giá trị nghiệp vụ, quyền riêng tư, an toàn thông tin, nghĩa vụ pháp lý và rủi ro bên thứ ba. Một yêu cầu chia sẻ hợp lệ phải có mục đích rõ, căn cứ phù hợp, chủ sở hữu phê duyệt, dữ liệu tối thiểu cần thiết, người nhận được xác minh, kênh truyền an toàn và cơ chế giám sát. Việc gửi được một tệp hoặc mở một API chỉ chứng minh dữ liệu đã được chuyển; nó không chứng minh việc chia sẻ được phép hoặc được quản lý đúng.

## 1. Data sharing governance là gì?

**Data sharing governance (quản trị chia sẻ dữ liệu)** là cách tổ chức kiểm soát việc cung cấp dữ liệu cho một bên khác hoặc cho một đơn vị khác trong tổ chức, từ lúc phát sinh nhu cầu đến khi quyền truy cập kết thúc và dữ liệu được lưu giữ, hoàn trả hoặc xóa theo yêu cầu.

Một chương trình quản trị chia sẻ dữ liệu cần trả lời:
- Dữ liệu nào được chia sẻ và dữ liệu thuộc sở hữu hoặc trách nhiệm của ai?
- Mục đích nghiệp vụ nào cần dữ liệu?
- Căn cứ pháp lý, hợp đồng hoặc chính sách nào cho phép chia sẻ?
- Người nhận có đúng danh tính, vai trò và thẩm quyền không?
- Dữ liệu nào là tối thiểu để đạt mục đích?
- Có dữ liệu cá nhân, bí mật kinh doanh, dữ liệu nhạy cảm hoặc thông tin xác thực không?
- Dữ liệu được truyền qua kênh nào, lưu ở đâu và ai có thể truy cập?
- Người nhận được phép sử dụng, kết hợp, lưu giữ hoặc chuyển tiếp dữ liệu đến đâu?
- Ai giám sát việc sử dụng và xử lý sai lệch?
- Khi nào quyền chia sẻ hết hạn và dữ liệu được xử lý ra sao?

Quản trị chia sẻ dữ liệu không chỉ là kiểm soát quyền truy cập. Nó còn bao gồm tính hợp lệ của mục đích, chất lượng dữ liệu, giới hạn sử dụng, trách nhiệm của bên nhận, thời hạn, bằng chứng và khả năng thu hồi.

## 2. Vì sao cần quản trị chia sẻ dữ liệu?

Chia sẻ dữ liệu có thể cải thiện phối hợp, phân tích, cung cấp dịch vụ, báo cáo và ra quyết định. Tuy nhiên, khi dữ liệu rời khỏi ranh giới của một hệ thống hoặc đơn vị, tổ chức có thể mất một phần khả năng kiểm soát trực tiếp.

Quản trị tốt giúp:
1. Bảo đảm dữ liệu chỉ được chia sẻ cho mục đích đã được phê duyệt.
2. Giảm nguy cơ tiết lộ dữ liệu vượt phạm vi hoặc cho sai người nhận.
3. Bảo vệ dữ liệu cá nhân, bí mật kinh doanh và thông tin nhạy cảm.
4. Làm rõ trách nhiệm của bên cung cấp, bên nhận và bên xử lý.
5. Hạn chế việc sử dụng lại, kết hợp hoặc chuyển tiếp dữ liệu trái phép.
6. Quản lý rủi ro nhà cung cấp, đối tác và các bên tiếp tục xử lý dữ liệu.
7. Duy trì khả năng truy nguyên, điều tra và chứng minh tuân thủ.
8. Bảo đảm dữ liệu được cập nhật, chính xác và phù hợp với mục đích.
9. Kiểm soát thời hạn lưu giữ, hoàn trả, xóa và thu hồi quyền.
10. Tạo nền tảng cho trao đổi dữ liệu an toàn và hợp tác lâu dài.

Nếu không có quản trị, dữ liệu có thể được gửi qua email cá nhân, kho lưu trữ không được phê duyệt, tài khoản dùng chung hoặc API không giới hạn. Ngay cả khi không xảy ra sự cố, tổ chức vẫn có thể không chứng minh được ai đã nhận dữ liệu, dữ liệu được dùng cho mục đích nào và khi nào việc sử dụng kết thúc.

## 3. Phạm vi chia sẻ dữ liệu

Chia sẻ dữ liệu xuất hiện trong nhiều tình huống, không chỉ khi gửi tệp cho một công ty bên ngoài.

### 3.1. Chia sẻ nội bộ

Ví dụ:
- Bộ phận kinh doanh cung cấp thông tin khách hàng cho bộ phận hỗ trợ.
- Nhân sự chia sẻ dữ liệu nhân viên với bộ phận tính lương.
- Security cung cấp log cho SOC hoặc nhóm điều tra.
- Nhóm phân tích sử dụng dữ liệu giao dịch đã giảm định danh.
- Công ty con nhận dữ liệu từ công ty mẹ trong một quy trình dùng chung.

Chia sẻ nội bộ vẫn cần kiểm soát mục đích, quyền truy cập, phân tách nhiệm vụ và giới hạn sử dụng. Việc hai đơn vị cùng thuộc một pháp nhân không có nghĩa mọi nhân viên đều được quyền truy cập mọi dữ liệu.

### 3.2. Chia sẻ bên ngoài

Ví dụ:
- Cung cấp dữ liệu cho nhà cung cấp xử lý dịch vụ.
- Chia sẻ dữ liệu với đối tác tích hợp hoặc phân phối.
- Gửi báo cáo cho khách hàng hoặc cơ quan có thẩm quyền.
- Cung cấp dữ liệu cho kiểm toán viên hoặc đơn vị tư vấn.
- Trao đổi dữ liệu với tổ chức tài chính, bảo hiểm hoặc đối tác thanh toán.

Chia sẻ bên ngoài thường cần đánh giá thêm hợp đồng, tư cách pháp lý, địa điểm xử lý, nhà thầu phụ, chuyển dữ liệu và quyền kiểm tra.

### 3.3. Chia sẻ qua hệ thống và giao diện

Dữ liệu có thể được chia sẻ bằng:
- API và tích hợp hệ thống.
- SFTP hoặc cổng trao đổi tệp được quản lý.
- Kho dữ liệu, data lake hoặc data warehouse.
- Nền tảng chia sẻ tài liệu.
- Dashboard hoặc báo cáo truy cập từ xa.
- Luồng sự kiện, message broker hoặc webhook.
- Truy vấn liên kết hoặc môi trường phân tích dùng chung.

Với luồng tự động, cần quản lý cả tài khoản máy, khóa API, quyền dịch vụ, log, giới hạn tốc độ, schema, phiên bản và quy trình thu hồi.

## 4. Nguyên tắc quản trị chia sẻ dữ liệu

Một chính sách chia sẻ dữ liệu nên dựa trên các nguyên tắc sau:

- **Mục đích xác định:** dữ liệu chỉ được chia sẻ cho mục đích đã được nêu và phê duyệt.
- **Tối thiểu cần thiết:** chỉ cung cấp trường dữ liệu, số lượng bản ghi và thời gian truy cập cần thiết.
- **Phân loại trước khi chia sẻ:** xác định độ nhạy cảm, nghĩa vụ và giới hạn xử lý.
- **Chủ sở hữu chịu trách nhiệm:** có người có thẩm quyền phê duyệt nội dung và phạm vi.
- **Người nhận được xác minh:** xác định đúng pháp nhân, cá nhân, tài khoản và vai trò.
- **Bảo vệ theo rủi ro:** chọn biện pháp kỹ thuật và tổ chức phù hợp với mức độ nhạy cảm.
- **Giới hạn sử dụng:** quy định việc lưu giữ, sao chép, kết hợp, công bố và chuyển tiếp.
- **Truy nguyên được:** lưu yêu cầu, phê duyệt, giao nhận, truy cập và thay đổi.
- **Giám sát liên tục:** kiểm tra việc chia sẻ và xử lý khi điều kiện thay đổi.
- **Kết thúc có kiểm soát:** thu hồi quyền, hoàn trả hoặc xóa dữ liệu và lưu bằng chứng.
- **Minh bạch và công bằng:** không che giấu mục đích hoặc sử dụng dữ liệu vượt điều đã thông báo.
- **Chất lượng phù hợp:** dữ liệu được chia sẻ phải có nguồn, thời điểm, định nghĩa và giới hạn rõ.

Các nguyên tắc này cần được chuyển thành quy trình và kiểm soát cụ thể. Một tuyên bố “chia sẻ dữ liệu an toàn” không đủ nếu không xác định người phê duyệt, kênh truyền, thời hạn và cách xác minh.

## 5. Phân loại dữ liệu trước khi chia sẻ

Phân loại dữ liệu giúp xác định mức bảo vệ và điều kiện chia sẻ. Tổ chức cần sử dụng taxonomy được phê duyệt, đồng thời xem xét nghĩa vụ gắn với từng loại dữ liệu.

Một mô hình minh họa:

| Mức phân loại | Đặc điểm | Ví dụ | Hướng chia sẻ |
|---|---|---|---|
| Công khai (Public) | Được phép công bố rộng rãi | Thông tin sản phẩm đã phát hành, báo cáo công khai | Có thể chia sẻ sau kiểm tra tính chính xác và quyền công bố |
| Nội bộ (Internal) | Dành cho hoạt động nội bộ | Quy trình vận hành, danh bạ nội bộ | Chỉ chia sẻ cho người có nhu cầu công việc |
| Mật (Confidential) | Có thể gây thiệt hại nếu tiết lộ | Hợp đồng, dữ liệu kinh doanh, báo cáo nội bộ nhạy cảm | Cần phê duyệt, xác minh người nhận và bảo vệ khi truyền/lưu |
| Hạn chế cao (Restricted) | Tác động lớn hoặc chịu nghĩa vụ đặc biệt | Dữ liệu cá nhân nhạy cảm, thông tin xác thực, khóa bí mật, dữ liệu thanh toán | Chia sẻ rất giới hạn, kiểm soát tăng cường và ghi nhận đầy đủ |

Tên và số mức phải theo chính sách của tổ chức. Một dữ liệu có thể đồng thời thuộc nhiều nhóm, chẳng hạn dữ liệu khách hàng vừa là dữ liệu cá nhân vừa là thông tin mật theo hợp đồng.

Cần phân biệt dữ liệu công khai với dữ liệu đã được giảm định danh. Dữ liệu được loại bỏ tên hoặc mã định danh trực tiếp vẫn có thể nhận diện một cá nhân khi kết hợp với nguồn khác. Vì vậy, kỹ thuật ẩn danh, giả danh hoặc tổng hợp phải được đánh giá theo khả năng tái nhận diện và mục đích sử dụng.

## 6. Vai trò và trách nhiệm

Chia sẻ dữ liệu cần có sự phân công rõ giữa người sở hữu dữ liệu, người yêu cầu, người phê duyệt, người vận hành và người nhận.

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Quyết định mục đích, phạm vi và điều kiện chia sẻ trong thẩm quyền |
| Data steward | Duy trì định nghĩa, phân loại, chất lượng và metadata |
| Data custodian / IT owner | Vận hành kho dữ liệu, quyền truy cập, truyền và lưu trữ |
| Requester | Nêu nhu cầu, mục đích, người nhận, dữ liệu và thời hạn |
| Business owner | Xác nhận nhu cầu nghiệp vụ và lợi ích |
| Security | Đánh giá kiểm soát bảo mật, kênh truyền và rủi ro kỹ thuật |
| Privacy / Data protection | Đánh giá dữ liệu cá nhân, vai trò xử lý và quyền của chủ thể |
| Legal / Compliance | Xác minh căn cứ, nghĩa vụ, hợp đồng và giới hạn sử dụng |
| Data recipient | Sử dụng dữ liệu theo mục đích, bảo vệ và xử lý đúng thỏa thuận |
| Third-party risk function | Thẩm định rủi ro bên nhận và nhà thầu phụ |
| Internal audit | Đánh giá độc lập thiết kế và hiệu lực của chương trình |

Data owner không nhất thiết là người quản trị hệ thống. Chủ sở hữu dữ liệu quyết định việc sử dụng và chia sẻ theo thẩm quyền; custodian chịu trách nhiệm vận hành các biện pháp kỹ thuật. Cần tránh để người yêu cầu tự phê duyệt quyền truy cập dữ liệu nhạy cảm của chính mình nếu chính sách yêu cầu phân tách.

## 7. Xác định mục đích và căn cứ chia sẻ

Mục đích phải cụ thể, hợp pháp và tương xứng với loại dữ liệu. Những mô tả như “phục vụ kinh doanh”, “phân tích” hoặc “hỗ trợ vận hành” thường quá rộng nếu không làm rõ hoạt động cụ thể.

Một yêu cầu nên ghi:
- Kết quả nghiệp vụ cần đạt.
- Hoạt động cụ thể cần sử dụng dữ liệu.
- Người hoặc nhóm người sử dụng.
- Đối tượng dữ liệu và loại dữ liệu.
- Phạm vi bản ghi và trường dữ liệu.
- Tần suất và thời gian sử dụng.
- Căn cứ pháp lý, hợp đồng hoặc chính sách.
- Có cần sự đồng ý, thông báo hoặc cơ chế khác theo yêu cầu áp dụng không.
- Có xử lý dữ liệu cho mục đích mới hoặc kết hợp nguồn khác không.
- Điều kiện kết thúc và xử lý dữ liệu sau khi hoàn thành.

Căn cứ chia sẻ cần được xác minh theo pháp nhân, vai trò, loại dữ liệu, địa bàn và hoạt động. Không nên mặc định một hợp đồng thương mại tự động cho phép mọi hình thức sử dụng dữ liệu. Với dữ liệu cá nhân hoặc dữ liệu thuộc phạm vi quản lý đặc biệt, cần xác định vai trò của các bên, mục đích, điều kiện xử lý và nghĩa vụ áp dụng theo văn bản còn hiệu lực.

## 8. Đánh giá tính cần thiết và tối thiểu hóa dữ liệu

Trước khi chia sẻ, cần chứng minh dữ liệu được yêu cầu là cần thiết để đạt mục đích. Nếu có thể dùng dữ liệu tổng hợp, giả danh hoặc tập trường ít nhạy cảm hơn, nên xem xét phương án đó.

Quy trình tối thiểu hóa:
1. Liệt kê trường dữ liệu được yêu cầu.
2. Gắn từng trường với mục đích sử dụng cụ thể.
3. Loại bỏ trường không cần thiết.
4. Giảm độ chi tiết hoặc tổng hợp khi phù hợp.
5. Giới hạn số lượng bản ghi và khoảng thời gian.
6. Đánh giá khả năng tái nhận diện khi kết hợp dữ liệu.
7. Xác định cách xử lý dữ liệu thiếu hoặc sai.
8. Ghi nhận quyết định và người phê duyệt.

Ví dụ, đối tác phân tích xu hướng mua hàng có thể chỉ cần mã nhóm khách hàng, nhóm sản phẩm, tháng giao dịch và giá trị tổng hợp. Họ có thể không cần tên, số điện thoại, địa chỉ hoặc thông tin thanh toán. Việc gửi toàn bộ bản ghi cá nhân sẽ làm tăng rủi ro mà không tạo thêm giá trị cần thiết.

## 9. Đánh giá rủi ro trước khi chia sẻ

Mức đánh giá cần tương xứng với độ nhạy cảm, quy mô, mục đích và bên nhận. Một luồng chia sẻ dữ liệu công khai có thể chỉ cần kiểm tra nội dung; một luồng dữ liệu cá nhân hoặc dữ liệu mật đến nhà cung cấp cần thẩm định sâu hơn.

Các miền rủi ro:
- **Confidentiality:** người không có thẩm quyền có thể xem hoặc lấy dữ liệu.
- **Integrity:** dữ liệu bị sửa, thay thế hoặc diễn giải sai.
- **Availability:** người dùng hợp lệ không truy cập được dữ liệu khi cần.
- **Privacy:** dữ liệu được xử lý vượt mục đích hoặc quyền hợp lệ.
- **Legal and contractual:** chia sẻ không đáp ứng nghĩa vụ hoặc điều khoản.
- **Third-party:** bên nhận hoặc nhà thầu phụ không có kiểm soát phù hợp.
- **Transfer and location:** dữ liệu được lưu hoặc truy cập ở địa điểm không được phép.
- **Re-identification:** dữ liệu giảm định danh có thể bị kết hợp để nhận diện cá nhân.
- **Misuse and onward sharing:** người nhận sử dụng lại hoặc chuyển tiếp ngoài phạm vi.
- **Retention:** dữ liệu tồn tại lâu hơn thời gian cần thiết.
- **Operational:** sai schema, dữ liệu lỗi hoặc luồng chia sẻ làm gián đoạn hệ thống.
- **Concentration:** nhiều luồng dữ liệu phụ thuộc một nền tảng hoặc bên nhận.

Đánh giá nên ghi kịch bản, tài sản, tác động, khả năng xảy ra, kiểm soát hiện có, rủi ro còn lại, owner và quyết định. Với chia sẻ có rủi ro cao, có thể cần đánh giá tác động quyền riêng tư hoặc đánh giá chuyên sâu theo quy trình tổ chức và yêu cầu áp dụng.

## 10. Quy trình phê duyệt yêu cầu chia sẻ dữ liệu

Một quy trình chuẩn có thể gồm:

~~~mermaid
flowchart TD
    A["Gửi yêu cầu chia sẻ"] --> B["Xác định mục đích và căn cứ"]
    B --> C["Phân loại dữ liệu và người nhận"]
    C --> D["Tối thiểu hóa và đánh giá rủi ro"]
    D --> E["Rà soát Security, Privacy, Legal"]
    E --> F{"Đủ điều kiện?"}
    F -->|Có| G["Data owner phê duyệt"]
    F -->|Chưa| H["Yêu cầu sửa đổi hoặc từ chối"]
    G --> I["Ký thỏa thuận và cấu hình kiểm soát"]
    I --> J["Chuyển dữ liệu và xác minh nhận"]
    J --> K["Giám sát, rà soát và kết thúc quyền"]
    H --> L["Đóng yêu cầu, lưu lý do"]
~~~

### Bước 1: Tiếp nhận yêu cầu

Yêu cầu phải có requester, đơn vị, mục đích, data owner, người nhận, dữ liệu, phương thức, thời hạn và căn cứ dự kiến.

### Bước 2: Xác định người nhận

Xác minh tên pháp lý, domain, cá nhân đầu mối, tài khoản, tổ chức và vai trò. Với bên ngoài, kiểm tra quan hệ hợp đồng và người có quyền đại diện.

### Bước 3: Phân loại và tối thiểu hóa

Data steward hoặc owner xác định phân loại, trường dữ liệu và phạm vi tối thiểu. Ghi nhận dữ liệu bị loại bỏ hoặc được biến đổi.

### Bước 4: Rà soát căn cứ và rủi ro

Legal/Compliance, Privacy và Security xem xét nghĩa vụ, hợp đồng, mục đích, địa điểm, phương thức, rủi ro và biện pháp bảo vệ.

### Bước 5: Phê duyệt

Data owner hoặc cấp có thẩm quyền phê duyệt, từ chối hoặc yêu cầu điều chỉnh. Quyết định cần có điều kiện, phạm vi, thời hạn và người chịu trách nhiệm.

### Bước 6: Hoàn tất thỏa thuận

Khi cần, ký Data Sharing Agreement, Data Processing Agreement hoặc phụ lục liên quan trước khi chuyển dữ liệu.

### Bước 7: Cấu hình kiểm soát

Thiết lập quyền, mã hóa, kênh truyền, watermark, DLP, logging, giới hạn tải xuống và ngày hết hạn.

### Bước 8: Chuyển và xác minh

Gửi dữ liệu qua kênh được duyệt, xác minh người nhận, số lượng, tính toàn vẹn và xác nhận tiếp nhận.

### Bước 9: Giám sát và rà soát

Theo dõi truy cập, sử dụng, sự cố, thay đổi người nhận, nhà thầu phụ và thời hạn.

### Bước 10: Kết thúc

Thu hồi quyền, xử lý bản sao, yêu cầu hoàn trả hoặc xóa dữ liệu khi phù hợp, xác nhận hoàn tất và lưu hồ sơ.

## 11. Data Sharing Agreement và các thỏa thuận liên quan

**Data Sharing Agreement (DSA)** là thỏa thuận xác định điều kiện các bên chia sẻ và sử dụng dữ liệu. DSA có thể là tài liệu độc lập hoặc một phần của hợp đồng chính.

Các nội dung nên xem xét:
- Danh tính và vai trò của các bên.
- Mục đích và phạm vi chia sẻ.
- Loại dữ liệu, trường dữ liệu và chủ thể liên quan.
- Căn cứ và điều kiện xử lý.
- Phương thức, tần suất và định dạng trao đổi.
- Biện pháp bảo mật và kiểm soát truy cập.
- Quyền sử dụng, kết hợp, sao chép và công bố.
- Hạn chế chuyển tiếp và nhà thầu phụ.
- Địa điểm xử lý và chuyển dữ liệu.
- Chất lượng, cập nhật và xử lý dữ liệu sai.
- Thời hạn lưu giữ, hoàn trả và xóa.
- Thông báo và phối hợp xử lý sự cố.
- Quyền audit, cung cấp evidence và khắc phục.
- Trách nhiệm, giới hạn và cơ chế giải quyết tranh chấp.
- Ngày hiệu lực, gia hạn, sửa đổi và chấm dứt.

Cần phân biệt:
- **DSA:** điều kiện chia sẻ và sử dụng dữ liệu giữa các bên.
- **Data Processing Agreement (DPA):** phân định vai trò và nghĩa vụ khi một bên xử lý dữ liệu thay mặt bên khác, theo yêu cầu áp dụng.
- **NDA:** nghĩa vụ bảo mật thông tin; thường không mô tả đầy đủ mục đích, phạm vi, quyền xử lý và vòng đời dữ liệu.
- **SLA:** mức dịch vụ và chỉ số vận hành; có thể bổ sung nhưng không thay thế điều khoản quản trị dữ liệu.

Một NDA đơn lẻ thường không đủ để quản lý một luồng dữ liệu phức tạp. Thỏa thuận cần phản ánh đúng vai trò và hoạt động thực tế của các bên.

## 12. Kiểm soát kỹ thuật khi chia sẻ dữ liệu

Biện pháp cần được chọn theo phân loại dữ liệu, phương thức trao đổi, rủi ro và năng lực của bên nhận.

### 12.1. Xác thực và phân quyền

- Xác thực người dùng và hệ thống nhận.
- Dùng MFA cho tài khoản có quyền truy cập dữ liệu nhạy cảm.
- Áp dụng quyền tối thiểu và phân tách vai trò.
- Dùng tài khoản dịch vụ riêng cho luồng tự động.
- Giới hạn IP, mạng hoặc workload identity khi phù hợp.
- Đặt ngày hết hạn cho quyền và token.
- Rà soát quyền định kỳ và khi thay đổi nhân sự.

### 12.2. Mã hóa và bảo vệ khóa

- Mã hóa dữ liệu khi truyền qua mạng.
- Mã hóa dữ liệu khi lưu nếu mức phân loại yêu cầu.
- Quản lý khóa trong hệ thống được phê duyệt.
- Phân tách quyền quản trị khóa và dữ liệu.
- Luân chuyển, thu hồi khóa và secret theo chính sách.
- Không gửi khóa giải mã cùng kênh với dữ liệu được mã hóa.

### 12.3. DLP và kiểm soát nội dung

- Phát hiện trường dữ liệu nhạy cảm.
- Cảnh báo hoặc chặn gửi đến domain không được phép.
- Giới hạn tải xuống, sao chép hoặc in khi phù hợp.
- Áp dụng watermark và nhãn phân loại.
- Kiểm tra tệp đính kèm và mã độc.
- Kiểm soát clipboard hoặc đồng bộ thiết bị nếu cần.

### 12.4. API và tích hợp

- Xác thực client và phân quyền theo scope.
- Dùng TLS và quản lý chứng thư.
- Kiểm tra schema, kiểu dữ liệu và đầu vào.
- Giới hạn rate, quota và kích thước payload.
- Ghi log metadata cần thiết mà không làm lộ dữ liệu nhạy cảm.
- Quản lý phiên bản và thay đổi API.
- Phát hiện truy cập bất thường và thu hồi credential.

### 12.5. Tệp và kho chia sẻ

- Dùng kho lưu trữ hoặc cổng trao đổi được phê duyệt.
- Giới hạn người nhận cụ thể thay vì liên kết công khai.
- Đặt ngày hết hạn và giới hạn tải xuống.
- Quét mã độc và kiểm tra định dạng.
- Ghi nhận checksum khi cần xác minh tính toàn vẹn.
- Xóa quyền chia sẻ sau khi hoàn tất.
- Tránh lưu dữ liệu nhạy cảm ở thiết bị cá nhân không được quản lý.

## 13. Kiểm soát tổ chức và quy trình

Kiểm soát kỹ thuật cần được hỗ trợ bởi quy trình và trách nhiệm.

Các biện pháp tổ chức:
- Chính sách chia sẻ dữ liệu được phê duyệt và truyền đạt.
- Danh mục dữ liệu, data owner và phân loại được duy trì.
- Mẫu yêu cầu và DSA/DPA được chuẩn hóa.
- Rà soát pháp lý, privacy và security theo ngưỡng rủi ro.
- Đào tạo nhân viên về chia sẻ đúng kênh.
- Quy trình phê duyệt ngoại lệ và quản lý thay đổi.
- Rà soát người nhận và quyền định kỳ.
- Quy trình xử lý khiếu nại, yêu cầu truy cập và sự cố.
- Kiểm tra tuân thủ của bên nhận và nhà thầu phụ.
- Lưu hồ sơ quyết định, giao nhận và kết thúc.

Không nên phụ thuộc vào trí nhớ hoặc hướng dẫn miệng của nhân viên. Những luồng chia sẻ lặp lại cần được chuẩn hóa, tự động hóa và gắn với owner.

## 14. Chia sẻ với nhà cung cấp và bên xử lý dữ liệu

Khi chia sẻ với nhà cung cấp, tổ chức cần đánh giá nhà cung cấp như một bên thứ ba có thể truy cập hoặc xử lý dữ liệu. Phạm vi thẩm định phụ thuộc dữ liệu, quyền, dịch vụ và mức độ trọng yếu.

Cần xem xét:
- Tư cách pháp lý và năng lực cung cấp dịch vụ.
- Vai trò của bên nhận trong hoạt động xử lý.
- Hệ thống, địa điểm và nhân sự có thể truy cập dữ liệu.
- Kiểm soát IAM, mã hóa, logging và bảo vệ endpoint.
- Nhà thầu phụ và các bên xử lý tiếp.
- Báo cáo assurance, chứng nhận và ngoại lệ.
- Thời hạn thông báo sự cố.
- Quyền audit và cung cấp bằng chứng.
- Lưu giữ, hoàn trả, xóa và xác nhận xóa dữ liệu.
- Khả năng chuyển đổi hoặc kết thúc dịch vụ.

Cần phân biệt vai trò theo hoạt động thực tế. Một nhà cung cấp có thể chỉ xử lý dữ liệu theo hướng dẫn của tổ chức; một đối tác khác có thể tự quyết định mục đích và phương tiện sử dụng dữ liệu. Vai trò và nghĩa vụ pháp lý cần được xác định theo luật và hợp đồng áp dụng, không chỉ theo tên gọi trong hợp đồng.

## 15. Chia sẻ dữ liệu với nhà thầu phụ và onward sharing

Nếu bên nhận được phép sử dụng nhà thầu phụ hoặc chuyển tiếp dữ liệu, cần xác định rõ điều kiện. Chia sẻ ban đầu không nên tự động tạo quyền chia sẻ không giới hạn cho các bên tiếp theo.

Cần quy định:
- Có được thuê nhà thầu phụ hay không.
- Cần phê duyệt trước hay thông báo trước.
- Danh sách bên xử lý tiếp và vai trò.
- Dữ liệu, mục đích và địa điểm mỗi bên được tiếp cận.
- Nghĩa vụ bảo mật và bảo vệ dữ liệu phải được flow-down.
- Cách giám sát và cung cấp bằng chứng.
- Quyền phản đối hoặc yêu cầu thay thế.
- Trách nhiệm khi nhà thầu phụ vi phạm.
- Cách xử lý dữ liệu và quyền truy cập khi thay đổi.

Bên nhận cần thông báo khi thay đổi chuỗi xử lý theo thỏa thuận. Tổ chức phải đánh giá tác động trước khi cho phép thay đổi trọng yếu, đặc biệt khi dữ liệu nhạy cảm, dữ liệu cá nhân hoặc dịch vụ trọng yếu bị ảnh hưởng.

## 16. Chuyển dữ liệu qua biên giới và địa điểm xử lý

Một luồng chia sẻ có thể liên quan đến nơi gửi, nơi nhận, nơi lưu trữ, nơi sao lưu và nơi nhân sự truy cập. Cần lập bản đồ đầy đủ thay vì chỉ ghi quốc gia của nhà cung cấp ký hợp đồng.

Các câu hỏi:
- Dữ liệu được lưu tại quốc gia hoặc vùng nào?
- Nhân sự ở đâu có thể truy cập từ xa?
- Backup, log, telemetry và bản sao có nằm ở nơi khác không?
- Nhà thầu phụ có xử lý ở địa điểm khác không?
- Có yêu cầu về vị trí lưu trữ hoặc chuyển dữ liệu không?
- Có cơ chế, đánh giá hoặc thông báo cần thiết theo luật áp dụng không?
- Có thể giới hạn vùng, mã hóa hoặc giảm dữ liệu để giảm rủi ro không?

Không nên mặc định máy chủ đặt tại một quốc gia nghĩa là toàn bộ dữ liệu chỉ được xử lý tại đó. Cần kiểm tra luồng vận hành và quyền truy cập thực tế. Các nghĩa vụ chuyển dữ liệu xuyên biên giới thay đổi theo loại dữ liệu, vai trò, pháp nhân và quy định áp dụng; cần được xác minh bởi Legal/Privacy trước khi triển khai.

## 17. Chất lượng và tính toàn vẹn dữ liệu được chia sẻ

Dữ liệu sai, cũ hoặc thiếu ngữ cảnh có thể dẫn đến quyết định sai, tranh chấp hoặc tác động đến người dùng. Quản trị chia sẻ cần xác định chất lượng dữ liệu và trách nhiệm sửa lỗi.

Các chiều chất lượng:
- **Accuracy:** dữ liệu phản ánh đúng thực tế.
- **Completeness:** đủ trường và bản ghi cần thiết.
- **Timeliness:** cập nhật đúng thời điểm.
- **Consistency:** định nghĩa và giá trị nhất quán giữa các nguồn.
- **Validity:** phù hợp định dạng và quy tắc.
- **Uniqueness:** hạn chế bản ghi trùng.
- **Lineage:** truy nguyên nguồn và biến đổi.

Khi chia sẻ, nên kèm:
- Data dictionary hoặc schema.
- Định nghĩa trường và mã giá trị.
- Thời điểm trích xuất và kỳ dữ liệu.
- Quy tắc lọc, làm sạch hoặc tổng hợp.
- Giới hạn, giả định và cảnh báo chất lượng.
- Phiên bản dữ liệu và cách xử lý lỗi.

Cần quy định bên nào chịu trách nhiệm sửa dữ liệu nguồn, bên nào thông báo lỗi và cách phát hành lại tập dữ liệu. Nếu dữ liệu được biến đổi hoặc tổng hợp, cần lưu phương pháp để có thể giải thích kết quả.

## 18. Giám sát việc sử dụng dữ liệu sau khi chia sẻ

Phê duyệt ban đầu không thay thế giám sát. Tổ chức cần kiểm tra việc sử dụng dữ liệu có còn phù hợp với mục đích và điều kiện đã thống nhất không.

Hoạt động giám sát:
- Theo dõi tài khoản, truy cập, truy vấn và tải xuống.
- Kiểm tra lượng dữ liệu được truyền và tần suất.
- Phát hiện truy cập bất thường hoặc vượt quota.
- Rà soát người dùng và nhà thầu phụ của bên nhận.
- Kiểm tra việc sử dụng dữ liệu theo mục đích.
- Theo dõi thời hạn lưu giữ và ngày hết hạn quyền.
- Rà soát báo cáo assurance và phát hiện bảo mật.
- Kiểm tra việc chuyển tiếp hoặc kết hợp dữ liệu.
- Xác nhận dữ liệu đã được xóa hoặc hoàn trả khi đến hạn.
- Đánh giá lại rủi ro khi mục đích, dữ liệu hoặc bên nhận thay đổi.

Với chia sẻ tự động, nên giám sát cả số lượng bản ghi, tốc độ, lỗi, đích đến và thay đổi schema. Với chia sẻ thủ công, cần kiểm tra yêu cầu, phê duyệt, danh sách người nhận và hồ sơ giao nhận.

## 19. Quản lý sự cố và vi phạm chia sẻ dữ liệu

Sự cố có thể gồm gửi nhầm người, lộ liên kết, tải dữ liệu trái phép, truy cập ngoài mục đích, mất thiết bị, chuyển tiếp trái phép hoặc bên nhận bị xâm nhập.

Khi phát hiện:
1. Xác định dữ liệu, người nhận, kênh và thời điểm.
2. Ngăn chặn luồng chia sẻ hoặc thu hồi quyền nếu phù hợp.
3. Bảo toàn log, email, ticket và bằng chứng liên quan.
4. Đánh giá loại dữ liệu, số lượng bản ghi và nhóm người bị ảnh hưởng.
5. Xác định bên kiểm soát, bên xử lý và các bên liên quan.
6. Kích hoạt quy trình ứng phó sự cố và thông báo theo yêu cầu áp dụng.
7. Yêu cầu bên nhận bảo toàn bằng chứng, ngừng sử dụng và phối hợp điều tra.
8. Xác định dữ liệu đã bị tải, sao chép, chuyển tiếp hay công bố chưa.
9. Thực hiện containment, khắc phục và biện pháp bảo vệ người bị ảnh hưởng.
10. Cập nhật Risk Register, Data Sharing Register và hồ sơ phát hiện.
11. Đánh giá nguyên nhân gốc và cải thiện kiểm soát.

Không nên giả định thu hồi liên kết đồng nghĩa dữ liệu đã bị xóa khỏi thiết bị hoặc bản sao của người nhận. Cần xác minh phạm vi bản sao, cache, backup và các bên tiếp theo. Thời hạn thông báo phải căn cứ vào nghĩa vụ và quy trình áp dụng; cần tránh tự đặt một thời hạn chung cho mọi loại sự cố.

## 20. Kết thúc chia sẻ, thu hồi và xử lý dữ liệu

Khi mục đích hoàn tất, hợp đồng hết hạn hoặc quyền chia sẻ bị thu hồi, tổ chức cần xác minh các bước kết thúc.

Các hoạt động:
- Dừng luồng truyền tự động.
- Thu hồi tài khoản, token, API key, chứng thư và quyền chia sẻ.
- Vô hiệu hóa liên kết hoặc cổng trao đổi.
- Xác định bản dữ liệu đang hoạt động, bản sao, cache và backup.
- Yêu cầu hoàn trả hoặc xóa theo thỏa thuận và nghĩa vụ lưu giữ.
- Nhận xác nhận hoặc bằng chứng xóa khi phù hợp.
- Kiểm tra các bản sao do nhà thầu phụ nắm giữ.
- Lưu hồ sơ kết thúc và quyết định giữ lại nếu có căn cứ.
- Cập nhật inventory, hợp đồng và risk register.

Cần phân biệt xóa dữ liệu với ngừng truy cập. Thu hồi quyền không tự động xóa dữ liệu đã tải xuống. Ngược lại, một số dữ liệu có thể phải lưu giữ theo nghĩa vụ hợp lệ; trong trường hợp đó cần giới hạn mục đích, quyền truy cập và thời gian giữ.

## 21. Quản lý ngoại lệ và thay đổi

Có thể phát sinh nhu cầu chia sẻ khẩn cấp, thay đổi người nhận, mở rộng trường dữ liệu hoặc sử dụng mục đích mới. Mọi thay đổi trọng yếu cần được đánh giá trước khi triển khai.

Một yêu cầu thay đổi cần:
- Mô tả nội dung thay đổi và lý do.
- Xác định dữ liệu, người nhận, mục đích và thời hạn bị ảnh hưởng.
- Đánh giá lại căn cứ, hợp đồng và quyền của các bên.
- Đánh giá rủi ro và kiểm soát cần bổ sung.
- Xác định cần sửa DSA/DPA hay thông báo lại không.
- Phê duyệt bởi đúng owner và cấp có thẩm quyền.
- Cập nhật cấu hình, register và hướng dẫn.
- Lưu lịch sử và thông báo cho người liên quan.

Ngoại lệ khẩn cấp cần có phạm vi tối thiểu, người phê duyệt, thời hạn, biện pháp bù đắp và rà soát sau sự kiện. Không được dùng ngoại lệ nội bộ để bỏ qua nghĩa vụ bắt buộc hoặc quyền của chủ thể dữ liệu.

## 22. Data Sharing Register

Một Data Sharing Register giúp tổ chức có cái nhìn tổng thể về các luồng chia sẻ và trạng thái kiểm soát.

Các trường dữ liệu gợi ý:

| Nhóm | Trường |
|---|---|
| Định danh | Sharing ID, tên luồng, trạng thái |
| Chủ sở hữu | Data owner, business owner, requester, steward |
| Người nhận | Pháp nhân, đơn vị, cá nhân/nhóm, vai trò |
| Mục đích | Mục đích, hoạt động, kết quả mong đợi |
| Căn cứ | Căn cứ pháp lý, hợp đồng, chính sách hoặc quyết định |
| Dữ liệu | Data asset, phân loại, trường, số lượng, chủ thể dữ liệu |
| Phạm vi | Đơn vị, hệ thống, địa điểm và kỳ |
| Phương thức | API, SFTP, kho chia sẻ, dashboard hoặc phương thức khác |
| Bảo vệ | Mã hóa, IAM, DLP, logging, watermark, hạn tải |
| Bên tiếp theo | Nhà cung cấp, subprocessor, nhà thầu phụ và onward sharing |
| Thỏa thuận | DSA, DPA, NDA, hợp đồng và phiên bản |
| Đánh giá | Risk assessment, privacy assessment, quyết định |
| Thời hạn | Ngày bắt đầu, ngày hết hạn, retention và review date |
| Giám sát | KPI/KRI, truy cập, sự cố và rà soát |
| Kết thúc | Thu hồi quyền, hoàn trả/xóa, xác nhận và ngày đóng |
| Lịch sử | Người cập nhật, thời điểm, thay đổi và lý do |

Register cần liên kết với Data Catalog, Asset Register, Contract Register, Risk Register, Vendor Register và hệ thống IAM. Các mã định danh ổn định giúp truy nguyên từ một luồng chia sẻ đến dữ liệu, người nhận, hợp đồng và evidence.

## 23. Bằng chứng cho quản trị chia sẻ dữ liệu

Bằng chứng cần chứng minh cả tính hợp lệ của quyết định và việc kiểm soát thực tế.

| Mục tiêu | Evidence có thể dùng |
|---|---|
| Nhu cầu và mục đích | Request form, business justification, phê duyệt |
| Quyền chia sẻ | Căn cứ, DSA/DPA, hợp đồng và legal review |
| Phân loại | Data classification, data catalog, owner approval |
| Tối thiểu hóa | Data mapping, danh sách trường, kết quả masking/aggregation |
| Xác minh người nhận | Hồ sơ pháp nhân, domain, danh sách tài khoản và xác nhận |
| Bảo vệ khi truyền | Cấu hình TLS/SFTP, mã hóa, key management |
| Kiểm soát truy cập | IAM, MFA, scope, quyền và ngày hết hạn |
| Giám sát | Access log, API log, DLP alert, báo cáo truy vấn |
| Chất lượng | Schema, data dictionary, validation report và lineage |
| Bên thứ ba | Due diligence, assurance report, subcontractor register |
| Sự cố | Incident ticket, timeline, thông báo và điều tra |
| Kết thúc | Access revocation, deletion certificate, handover record |
| Kiểm soát thay đổi | Change request, phê duyệt và lịch sử cấu hình |

Evidence cần có nguồn, thời điểm, phạm vi, người cung cấp và thời hạn lưu giữ. Không nên lưu bản sao dữ liệu thật trong hồ sơ audit nếu chỉ cần metadata, checksum hoặc bằng chứng đã che dữ liệu.

## 24. Chỉ số quản trị chia sẻ dữ liệu

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Tỷ lệ luồng chia sẻ đã đăng ký | Luồng có Sharing ID / tổng luồng phát hiện từ các nguồn | Đo độ bao phủ |
| Tỷ lệ luồng có owner | Luồng có data owner và business owner / tổng luồng hoạt động | Đo trách nhiệm |
| Tỷ lệ chia sẻ có căn cứ được xác minh | Luồng có căn cứ và phê duyệt hợp lệ / tổng luồng thuộc phạm vi | Đo quản trị đầu vào |
| Tỷ lệ chia sẻ có thỏa thuận phù hợp | Luồng cần DSA/DPA có thỏa thuận hiệu lực / tổng luồng cần thỏa thuận | Đo kiểm soát hợp đồng |
| Tỷ lệ dữ liệu được tối thiểu hóa | Luồng có đánh giá trường dữ liệu và phương án giảm thiểu / tổng luồng cần đánh giá | Đo giảm phơi nhiễm |
| Tỷ lệ rà soát đúng hạn | Luồng được review đúng kỳ / tổng luồng đến hạn | Đo giám sát |
| Tỷ lệ quyền hết hạn được thu hồi | Quyền được thu hồi đúng hạn / tổng quyền đến hạn | Đo kết thúc truy cập |
| Số sự cố chia sẻ dữ liệu | Số sự cố theo mức độ và kỳ | Theo dõi rủi ro |
| Tỷ lệ bên nhận được thẩm định | Bên nhận trọng yếu có due diligence còn hiệu lực / tổng bên nhận trọng yếu | Đo kiểm soát bên thứ ba |
| Tỷ lệ kết thúc có xác nhận xử lý dữ liệu | Luồng kết thúc có evidence hoàn trả/xóa hoặc căn cứ lưu giữ / tổng luồng kết thúc | Đo offboarding |
| Tỷ lệ chia sẻ ngoài mục đích | Luồng hoặc sự kiện sử dụng sai mục đích / tổng luồng được giám sát | Phát hiện misuse |

Cần thống nhất mẫu số và nguồn dữ liệu. Không nên loại các luồng chưa đăng ký khỏi mẫu số để tạo tỷ lệ bao phủ cao. Dashboard nên tách luồng nội bộ và bên ngoài, dữ liệu nhạy cảm và thông thường, luồng thủ công và tự động, đồng thời thể hiện các ngoại lệ và phần chưa đánh giá.

## 25. Ví dụ: chia sẻ dữ liệu khách hàng với đối tác phân tích

Một doanh nghiệp bán lẻ muốn chia sẻ dữ liệu giao dịch với đối tác phân tích để hiểu xu hướng mua hàng và tối ưu danh mục sản phẩm.

### 25.1. Yêu cầu ban đầu

Đối tác yêu cầu:
- Mã khách hàng.
- Tên và thông tin liên hệ.
- Ngày giao dịch.
- Sản phẩm, số lượng và giá trị.
- Địa chỉ giao hàng.
- Thông tin thanh toán.

Mục đích được mô tả là “phân tích khách hàng”. Mô tả này chưa đủ cụ thể để phê duyệt.

### 25.2. Làm rõ mục đích và tối thiểu hóa

Business owner xác định mục tiêu là phân tích xu hướng theo nhóm khách hàng, khu vực và tháng. Data owner cùng Privacy rà soát và đề xuất:
- Dùng mã giả danh thay cho tên và thông tin liên hệ.
- Tổng hợp địa chỉ thành vùng địa lý phù hợp.
- Loại bỏ thông tin thanh toán.
- Chỉ chia sẻ ngày ở mức tháng nếu không cần độ chi tiết từng giao dịch.
- Giới hạn tập dữ liệu trong khoảng thời gian phục vụ phân tích.

Đối tác cần chứng minh không thể đạt mục tiêu bằng dữ liệu ít nhạy cảm hơn trước khi đề xuất mở rộng phạm vi.

### 25.3. Đánh giá và thỏa thuận

Security, Privacy, Legal và TPRM đánh giá:
- Căn cứ và vai trò của các bên.
- Khả năng tái nhận diện khi kết hợp dữ liệu.
- Năng lực bảo vệ và địa điểm xử lý của đối tác.
- Nhà thầu phụ và quyền truy cập.
- Thời hạn lưu giữ, sử dụng lại và onward sharing.
- Cơ chế thông báo sự cố và hỗ trợ điều tra.

Thỏa thuận quy định mục đích, trường dữ liệu, giới hạn sử dụng, cấm tái nhận diện nếu phù hợp, hạn chế chuyển tiếp, bảo mật, thời hạn, quyền audit và xử lý khi kết thúc.

### 25.4. Truyền và giám sát

Dữ liệu được tạo từ pipeline đã duyệt, kiểm tra schema và giảm định danh. Tập dữ liệu được truyền qua kênh mã hóa đến tài khoản cụ thể của đối tác. Hệ thống lưu log giao nhận, checksum, số lượng bản ghi và xác nhận tiếp nhận. TPRM theo dõi báo cáo assurance; data owner rà soát mục đích và phạm vi theo kỳ.

### 25.5. Kết thúc

Khi dự án phân tích kết thúc, tổ chức dừng pipeline, thu hồi credential và yêu cầu đối tác xử lý dữ liệu theo thỏa thuận. Bên nhận cung cấp xác nhận xóa hoặc căn cứ lưu giữ nếu có. Data Sharing Register được cập nhật trạng thái kết thúc cùng evidence.

Ví dụ cho thấy quyết định chia sẻ bắt đầu từ mục đích và tính cần thiết, sau đó mới chọn dữ liệu, bên nhận, phương thức và biện pháp bảo vệ.

## 26. Những sai lầm thường gặp

- **Chia sẻ theo yêu cầu miệng:** không có mục đích, owner và phê duyệt truy nguyên.
- **Dùng mục đích quá rộng:** “phục vụ kinh doanh” không giới hạn hoạt động cụ thể.
- **Gửi nhiều dữ liệu hơn cần thiết:** tăng rủi ro mà không tạo giá trị.
- **Không phân loại dữ liệu:** áp dụng cùng một kênh cho dữ liệu công khai và dữ liệu hạn chế.
- **Nhầm NDA với thỏa thuận chia sẻ đầy đủ:** thiếu phạm vi, mục đích, thời hạn và xử lý dữ liệu.
- **Không xác minh người nhận:** gửi đến domain hoặc tài khoản không được xác nhận.
- **Bỏ qua nhà thầu phụ:** không biết dữ liệu được chuyển tiếp đến ai.
- **Không kiểm tra địa điểm:** bỏ sót nơi lưu, backup hoặc truy cập từ xa.
- **Chỉ mã hóa khi truyền:** không kiểm soát quyền, bản sao và thời gian lưu giữ.
- **Không giám sát sau chia sẻ:** quyền và luồng dữ liệu tồn tại sau khi mục đích kết thúc.
- **Coi thu hồi liên kết là xóa dữ liệu:** bỏ qua bản tải xuống và bản sao.
- **Không quản lý chất lượng:** người nhận dùng dữ liệu sai, cũ hoặc thiếu ngữ cảnh.
- **Không có cơ chế sự cố:** không biết ai thông báo và ai điều tra.
- **Không cập nhật register:** không thể biết luồng nào còn hoạt động.
- **Đánh giá rủi ro một lần:** bỏ qua thay đổi mục đích, người nhận và nhà thầu phụ.

## 27. Checklist trước khi phê duyệt chia sẻ dữ liệu

1. Mục đích chia sẻ có cụ thể, cần thiết và được xác nhận không?
2. Căn cứ pháp lý, hợp đồng hoặc chính sách đã được xác minh chưa?
3. Data owner, requester và người nhận đã được xác định chưa?
4. Dữ liệu đã được phân loại và xác định chủ thể liên quan chưa?
5. Các trường dữ liệu đã được tối thiểu hóa chưa?
6. Có thể dùng dữ liệu tổng hợp, giả danh hoặc giảm định danh không?
7. Rủi ro bảo mật, quyền riêng tư và bên thứ ba đã được đánh giá chưa?
8. Vai trò của các bên và trách nhiệm xử lý đã rõ chưa?
9. DSA/DPA hoặc điều khoản hợp đồng cần thiết đã có hiệu lực chưa?
10. Nhà thầu phụ, địa điểm và onward sharing đã được kiểm soát chưa?
11. Kênh truyền, mã hóa, xác thực, quyền và logging đã được kiểm tra chưa?
12. Chất lượng, schema, nguồn và kỳ dữ liệu đã được mô tả chưa?
13. Thời hạn truy cập, lưu giữ và ngày rà soát đã được xác định chưa?
14. Có cơ chế xử lý sự cố, thay đổi và yêu cầu kết thúc không?
15. Có người chịu trách nhiệm giám sát và lưu evidence không?

## 28. Bài tập thực hành

Một đơn vị nội bộ muốn cung cấp dữ liệu nhân viên cho một nhà cung cấp dịch vụ phúc lợi. Nhà cung cấp đề nghị nhận họ tên, mã nhân viên, email, số điện thoại, ngày sinh, đơn vị, thông tin người phụ thuộc và lịch sử đăng ký phúc lợi. Họ muốn lưu dữ liệu trong nền tảng SaaS và thuê một đơn vị hỗ trợ kỹ thuật ở nước khác.

Hãy xây dựng đề xuất quản trị chia sẻ:
1. Làm rõ mục đích và căn cứ của từng trường dữ liệu.
2. Xác định vai trò của tổ chức, nhà cung cấp SaaS và đơn vị hỗ trợ.
3. Đề xuất tập dữ liệu tối thiểu.
4. Xác định rủi ro về quyền riêng tư, truy cập, vị trí và nhà thầu phụ.
5. Liệt kê điều khoản cần có trong DSA/DPA và hợp đồng.
6. Chọn phương thức truyền, xác thực, mã hóa và logging.
7. Xác định owner, reviewer, approver và lịch giám sát.
8. Đưa ra tiêu chí kết thúc, thu hồi quyền và xử lý dữ liệu.

Không thể phê duyệt chỉ dựa trên việc nhà cung cấp cam kết bảo mật. Cần xác minh căn cứ, vai trò, địa điểm, nhà thầu phụ và biện pháp thực tế trước khi chia sẻ.

Quản trị chia sẻ dữ liệu giúp tổ chức khai thác giá trị dữ liệu trong khi duy trì quyền kiểm soát và khả năng giải trình. Khi mục đích và căn cứ được xác minh, dữ liệu được tối thiểu hóa, người nhận và trách nhiệm được xác định, thỏa thuận và biện pháp kỹ thuật được triển khai, hoạt động được giám sát và kết thúc có bằng chứng, việc chia sẻ có thể hỗ trợ nghiệp vụ mà vẫn quản lý được rủi ro an toàn thông tin và quyền riêng tư.
