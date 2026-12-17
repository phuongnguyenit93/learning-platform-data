# Đường chuyển tiền qua một hoặc nhiều ngân hàng trung gian

Một khoản chuyển tiền quốc tế có thể đi trực tiếp từ ngân hàng gửi đến ngân hàng thụ hưởng hoặc đi qua một hay nhiều ngân hàng trung gian. Tuyến thanh toán được lựa chọn theo đồng tiền, quan hệ ngân hàng đại lý, tài khoản thanh toán, hệ thống quyết toán, thời gian xử lý, chi phí và khả năng tiếp nhận của ngân hàng đích. Mỗi ngân hàng tham gia có thể thực hiện một vai trò khác nhau: chuyển tiếp chỉ thị, quyết toán tiền, kiểm tra tuân thủ hoặc ghi Có cho ngân hàng kế tiếp.

Khách hàng thường chỉ nhìn thấy một lệnh chuyển tiền, nhưng ngân hàng gửi phải theo dõi được từng chặng: đã nhận lệnh, đã trích tiền, đã gửi qua ngân hàng đại lý, ngân hàng trung gian đã nhận, ngân hàng thụ hưởng đã nhận và người thụ hưởng cuối cùng đã được ghi Có hay chưa. Việc một ngân hàng trung gian xác nhận đã nhận thông điệp hoặc đã xử lý một chặng không đồng nghĩa người thụ hưởng đã nhận được tiền.

Khi phân tích nghiệp vụ, cần tách **chỉ thị chuyển tiền của khách hàng**, **đường đi của thông điệp thanh toán** và **dòng tiền quyết toán giữa các ngân hàng**. Ba luồng này liên quan chặt chẽ nhưng có thể có trạng thái và thời điểm khác nhau. Một lệnh có thể được chuyển qua hai ngân hàng trung gian mà vẫn chỉ là một nghĩa vụ thanh toán của khách hàng; việc gửi lại cùng lệnh không được tạo thêm lần ghi Nợ. Hai lệnh độc lập có mã và mục đích riêng thì có thể cùng trừ tiền trên một tài khoản nếu từng lệnh đủ điều kiện.

Bài viết tập trung vào phân tích nghiệp vụ chuyển tiền quốc tế qua ngân hàng đại lý/trung gian, gồm lựa chọn tuyến, hồ sơ, phí, ngoại tệ, bút toán, trạng thái từng chặng, xử lý ngoại lệ và đối soát. Các quy định về ngoại hối, AML/KYC, cấm vận, chứng từ, phí và thời hạn phải theo pháp luật, hợp đồng, chính sách ngân hàng và hệ thống thanh toán có hiệu lực tại thời điểm giao dịch.

## 1. Các bên tham gia và vai trò

### 1.1. Các ngân hàng trên đường chuyển tiền

| Bên tham gia | Vai trò nghiệp vụ | Trách nhiệm cần theo dõi |
|---|---|---|
| Khách hàng chuyển tiền | Người ra chỉ thị và chịu nghĩa vụ thanh toán/phí theo thỏa thuận | Cung cấp đúng người thụ hưởng, ngân hàng đích, đồng tiền, số tiền, mục đích và chứng từ cần thiết. |
| Ngân hàng gửi (Ordering/Originating Bank) | Tiếp nhận và thực hiện lệnh của khách hàng | Xác minh khách hàng, quyền giao dịch, số dư, ngoại hối, tuân thủ, chọn tuyến, ghi Nợ và theo dõi kết quả. |
| Ngân hàng đại lý (Correspondent Bank) | Ngân hàng duy trì quan hệ tài khoản và thực hiện thanh toán cho ngân hàng gửi hoặc ngân hàng nhận | Ghi Nợ/Ghi Có tài khoản đại lý, chuyển tiếp thanh toán, áp dụng phí và cung cấp thông tin trạng thái. |
| Ngân hàng trung gian (Intermediary Bank) | Ngân hàng nằm giữa ngân hàng gửi và ngân hàng thụ hưởng trên tuyến | Chuyển tiếp tiền/thông điệp theo chỉ dẫn, xử lý kiểm tra và quyết toán chặng tương ứng. Một tuyến có thể có nhiều ngân hàng trung gian. |
| Ngân hàng thụ hưởng (Beneficiary Bank) | Ngân hàng duy trì tài khoản của người nhận | Nhận tiền, kiểm tra thông tin người thụ hưởng, xử lý tuân thủ và ghi Có hoặc từ chối theo quy định. |
| Người thụ hưởng cuối cùng | Cá nhân/tổ chức được chỉ định nhận tiền | Nhận số tiền sau phí/khấu trừ theo lựa chọn phí và điều kiện của các ngân hàng tham gia. |

Một ngân hàng có thể đồng thời là ngân hàng đại lý và ngân hàng trung gian tùy cấu trúc tuyến. Không nên dùng hai thuật ngữ này như thể luôn chỉ hai tổ chức khác nhau. Điều quan trọng là xác định ngân hàng đó đang giữ tài khoản nào, xử lý chặng nào và có quyền trừ phí hoặc từ chối giao dịch theo căn cứ nào.

### 1.2. Ngân hàng đại lý và tài khoản Nostro/Vostro

Ngân hàng gửi có thể duy trì tài khoản ngoại tệ tại ngân hàng đại lý để thanh toán quốc tế. Cùng một tài khoản được nhìn từ hai phía:

- **Nostro:** “tài khoản của chúng tôi tại ngân hàng bạn”, tức tài sản tiền gửi của ngân hàng gửi tại ngân hàng đại lý.
- **Vostro:** “tài khoản của ngân hàng bạn tại chúng tôi”, tức tài khoản mà ngân hàng đại lý mở tại ngân hàng đang ghi sổ.

Ví dụ, Ngân hàng Việt Nam A có tài khoản USD tại Ngân hàng B ở nước ngoài. Với A, đó là tài khoản Nostro; với B, đó là tài khoản Vostro của A. Khi B ghi Nợ tài khoản này để quyết toán khoản chuyển tiền, số dư Nostro của A giảm.

Không phải mọi ngân hàng trung gian đều giữ tài khoản Nostro trực tiếp cho ngân hàng gửi. Có thể có chuỗi quan hệ đại lý: ngân hàng A thanh toán qua B, B tiếp tục thanh toán qua C, rồi C chuyển đến ngân hàng thụ hưởng D. Mỗi chặng cần xác định tài khoản đối ứng và căn cứ quyết toán.

### 1.3. Thông điệp thanh toán và dòng tiền quyết toán

Thông điệp thanh toán truyền đạt chỉ thị: ai trả, ai nhận, số tiền, đồng tiền, ngân hàng liên quan, nội dung và lựa chọn phí. Dòng tiền quyết toán là biến động thực tế trên tài khoản đại lý hoặc hệ thống thanh toán giữa các ngân hàng.

Hai luồng có thể không hoàn tất đồng thời. Ngân hàng trung gian có thể nhận thông điệp trước khi quyết toán xong; hoặc ngân hàng thụ hưởng nhận được tiền nhưng cần thêm thời gian kiểm tra trước khi ghi Có cho khách hàng. Trạng thái phải thể hiện đúng sự kiện đã xảy ra, không dùng trạng thái thông điệp thay cho xác nhận tiền đã đến người nhận cuối cùng.

## 2. Các kiểu tuyến chuyển tiền

### 2.1. Tuyến trực tiếp

Ngân hàng gửi có quan hệ đại lý và tài khoản thanh toán trực tiếp với ngân hàng thụ hưởng. Tuyến khái quát:

```text
Khách hàng gửi
    -> Ngân hàng gửi A
    -> Ngân hàng thụ hưởng D
    -> Người thụ hưởng
```

Tuyến trực tiếp thường ít chặng hơn, thuận lợi cho theo dõi và có thể giảm phí trung gian. Tuy nhiên, không phải mọi cặp ngân hàng đều có quan hệ đại lý hoặc khả năng quyết toán mọi loại tiền. Tuyến trực tiếp vẫn phải qua kiểm tra tuân thủ và điều kiện nhận tiền của ngân hàng đích.

### 2.2. Tuyến qua một ngân hàng trung gian

Ngân hàng gửi không có tài khoản thanh toán trực tiếp với ngân hàng thụ hưởng, nên dùng một ngân hàng đại lý/trung gian có quan hệ phù hợp:

```text
Khách hàng gửi
    -> Ngân hàng gửi A
    -> Ngân hàng trung gian B
    -> Ngân hàng thụ hưởng D
    -> Người thụ hưởng
```

Ngân hàng B có thể nhận tiền từ tài khoản Nostro của A và chuyển tiếp đến D theo chỉ dẫn. B có thể thu phí, kiểm tra thông tin, yêu cầu sửa dữ liệu hoặc từ chối nếu không thể xử lý.

### 2.3. Tuyến qua nhiều ngân hàng trung gian

Một khoản chuyển có thể cần hai hoặc nhiều ngân hàng trung gian do đồng tiền, khu vực, mạng lưới đại lý hoặc cấu trúc tài khoản:

```text
Khách hàng gửi
    -> Ngân hàng gửi A
    -> Ngân hàng trung gian B
    -> Ngân hàng trung gian C
    -> Ngân hàng thụ hưởng D
    -> Người thụ hưởng
```

Mỗi chặng có thể có thời gian xử lý, ngày giá trị, phí và yêu cầu dữ liệu riêng. Thêm một trung gian có thể tăng khả năng tiếp cận tuyến thanh toán nhưng cũng làm tăng số điểm có thể phát sinh chậm trễ, phí, yêu cầu bổ sung hoặc từ chối.

### 2.4. Tuyến thay thế và chuyển hướng

Ngân hàng gửi có thể chọn tuyến thay thế nếu tuyến dự kiến không hoạt động, không có thanh khoản, bị gián đoạn hoặc không thể tiếp nhận loại tiền/giao dịch. Chuyển hướng phải giữ nguyên chỉ thị gốc và bảo đảm tuyến cũ chưa quyết toán hoặc đã được xử lý an toàn.

Không tạo một lệnh thanh toán mới chỉ để thử một ngân hàng trung gian khác khi chưa xác định trạng thái lệnh cũ. Nếu tuyến cũ đã gửi và kết quả chưa rõ, phải tra cứu theo mã gốc trước khi chuyển tuyến; nếu không, cùng một nghĩa vụ có thể được thanh toán hai lần.

## 3. Căn cứ lựa chọn tuyến thanh toán

Ngân hàng gửi lựa chọn tuyến dựa trên nhiều điều kiện, không chỉ dựa trên phí thấp nhất.

| Tiêu chí | Câu hỏi cần xác định | Tác động nghiệp vụ |
|---|---|---|
| Đồng tiền thanh toán | Tuyến có hỗ trợ đồng tiền chuyển và đồng tiền tài khoản đại lý không? | Xác định tài khoản Nostro/Vostro và nhu cầu quy đổi. |
| Ngân hàng thụ hưởng | Có quan hệ trực tiếp hoặc ngân hàng đại lý phù hợp với ngân hàng đích không? | Quyết định số chặng và tổ chức tham gia. |
| Mã định danh ngân hàng | BIC/routing code/clearing code của ngân hàng đích có chính xác không? | Tránh gửi sai ngân hàng hoặc sai chi nhánh. |
| Tài khoản đại lý | Tài khoản Nostro có hoạt động và đủ thanh khoản không? | Quyết định khả năng quyết toán. |
| Hệ thống thanh toán | Tuyến dùng hệ thống thanh toán nào, giờ hoạt động và ngày nghỉ ra sao? | Ảnh hưởng cut-off, ngày giá trị và thời gian đến. |
| Phí | Phí ngân hàng gửi, ngân hàng trung gian và ngân hàng nhận được tính thế nào? | Ảnh hưởng số tiền khách hàng bị trích và người nhận thực nhận. |
| Thời gian | Có bao nhiêu chặng và SLA của từng chặng? | Ảnh hưởng thời gian xử lý và thông tin dự kiến cho khách hàng. |
| Tuân thủ | Tuyến hoặc ngân hàng tham gia có hạn chế theo quy định, danh sách cấm vận hoặc chính sách nội bộ không? | Có thể phải từ chối hoặc chuyển thẩm định. |
| Khả năng truy vết | Có mã tham chiếu xuyên suốt và thông tin trạng thái từ các chặng không? | Hỗ trợ tra soát, điều tra và đối soát. |
| Khả năng hoàn trả | Nếu thất bại, tiền quay về qua tuyến nào và phí được xử lý ra sao? | Xác định rủi ro tồn đọng và số tiền hoàn thực tế. |

Tuyến được chọn phải đáp ứng cả điều kiện thanh toán và điều kiện tuân thủ. Không được tự động chọn tuyến có chi phí thấp hơn nếu tuyến đó không được phép sử dụng cho quốc gia, ngân hàng, khách hàng hoặc mục đích thanh toán cụ thể.

## 4. Hồ sơ lệnh chuyển tiền quốc tế

### 4.1. Thông tin khách hàng và tài khoản nguồn

Hồ sơ cần xác định:

- Chủ tài khoản và người lập/người ký lệnh.
- Tài khoản nguồn, loại tiền, số dư sổ cái, số dư khả dụng và các khoản giữ/phong tỏa.
- Quyền giao dịch, hạn mức từng lệnh và hạn mức cộng dồn theo ngày.
- Tình trạng KYC, thông tin người thụ hưởng và mục đích chuyển tiền.
- Hồ sơ chứng minh giao dịch theo quy định ngoại hối, AML/KYC và chính sách ngân hàng.

Quyền trích tiền trên tài khoản nguồn phải được kiểm tra trước khi dành tiền hoặc ghi Nợ. Người ký có quyền trên một tài khoản không tự động có quyền trích tài khoản khác, kể cả khi các tài khoản cùng thuộc một khách hàng tổ chức.

### 4.2. Thông tin người thụ hưởng và ngân hàng nhận

Chỉ thị cần có các trường phù hợp với quốc gia và hệ thống thanh toán:

| Nhóm | Thông tin cần kiểm tra |
|---|---|
| Người thụ hưởng | Tên pháp lý, địa chỉ nếu cần, số tài khoản/IBAN và thông tin định danh liên quan. |
| Ngân hàng thụ hưởng | Tên, quốc gia, BIC hoặc mã định tuyến phù hợp, chi nhánh nếu cần. |
| Ngân hàng trung gian | BIC/mã định danh, tài khoản đại lý hoặc chỉ dẫn tuyến nếu khách hàng cung cấp và ngân hàng chấp nhận. |
| Thanh toán | Số tiền, đồng tiền, ngày giá trị dự kiến và lựa chọn phí. |
| Mục đích | Nội dung chuyển tiền, mã mục đích và chứng từ theo quy định. |
| Tham chiếu | Mã hóa đơn/hợp đồng hoặc nội dung để người nhận nhận biết khoản tiền. |
| Phí | OUR/SHA/BEN hoặc lựa chọn tương đương theo sản phẩm; người chịu từng khoản phí. |

Không tự suy đoán ngân hàng trung gian chỉ từ tên người nhận. Nếu khách hàng cung cấp chỉ dẫn ngân hàng trung gian, ngân hàng gửi phải kiểm tra chỉ dẫn có hợp lệ và tương thích với tuyến có thể thực hiện hay không. Nếu ngân hàng gửi chọn tuyến, cần lưu căn cứ chọn và tuyến thực tế đã sử dụng.

### 4.3. Chứng từ và mục đích chuyển tiền

Tùy giao dịch, ngân hàng có thể cần hợp đồng, hóa đơn, chứng từ học phí, viện phí, hồ sơ định cư, chứng từ thương mại, hồ sơ vay/trả nợ hoặc tài liệu khác. Cần kiểm tra tính đầy đủ, phù hợp giữa người trả, người nhận, số tiền, đồng tiền và mục đích.

Không mặc định mọi giao dịch đều cần cùng một bộ chứng từ. Ngân hàng áp dụng danh mục theo loại khách hàng, mục đích, quốc gia, đồng tiền, ngưỡng và quy định có hiệu lực. Khi thiếu chứng từ bắt buộc, lệnh ở trạng thái chờ bổ sung hoặc bị từ chối theo quy trình; không bỏ qua kiểm tra chỉ để đáp ứng cut-off.

## 5. Kiểm tra tuân thủ trước khi chọn và gửi tuyến

### 5.1. Kiểm tra khách hàng và các bên liên quan

Ngân hàng kiểm tra khách hàng chuyển, người thụ hưởng, ngân hàng trung gian, ngân hàng thụ hưởng và các bên liên quan trong thông tin thanh toán theo chính sách AML/KYC và cấm vận áp dụng. Việc kiểm tra có thể phát sinh ở ngân hàng gửi hoặc ở bất kỳ ngân hàng trung gian nào.

Một lệnh đã được ngân hàng gửi chấp nhận không có nghĩa các ngân hàng tiếp theo chắc chắn sẽ chấp nhận. Ngân hàng trung gian có thể yêu cầu thông tin bổ sung, giữ giao dịch để xem xét hoặc từ chối theo nghĩa vụ và chính sách của họ.

### 5.2. Mục đích, nguồn tiền và chứng từ

Ngân hàng cần xác định giao dịch có phù hợp với hồ sơ khách hàng, nguồn tiền và mục đích khai báo không. Nếu thông tin không khớp, ví dụ hóa đơn ghi người mua khác chủ tài khoản hoặc nội dung thanh toán không phù hợp với hồ sơ, phải yêu cầu giải trình hoặc bổ sung chứng từ.

Không tự sửa mục đích hoặc mô tả giao dịch để làm cho lệnh vượt qua kiểm tra. Mọi thay đổi nội dung trọng yếu phải có xác nhận hợp lệ của khách hàng và lưu lịch sử.

### 5.3. Kết quả kiểm tra và tác động đến tiền

| Kết quả | Trạng thái lệnh | Tác động đến số dư |
|---|---|---|
| Đạt kiểm tra | Có thể tiếp tục chọn tuyến và xử lý | Có thể dành tiền theo quy trình. |
| Thiếu chứng từ | Chờ bổ sung | Nếu chưa chấp nhận, không ghi Nợ; khoản giữ chỉ được tạo nếu sản phẩm và quy trình cho phép. |
| Cần thẩm định bổ sung | Chờ kiểm soát/tuân thủ | Không gửi tiếp hoặc giải ngân ra ngoài cho đến khi có quyết định. |
| Bị từ chối | Từ chối | Giải tỏa khoản giữ nếu có; không ghi Nợ tiền chuyển nếu chưa ghi sổ. |
| Đã gửi nhưng ngân hàng trung gian yêu cầu bổ sung | Chờ xử lý tại chặng trung gian | Tiền có thể đã bị ghi Nợ hoặc đang nằm ở tài khoản chuyển tiền chờ; không gửi lệnh mới. |

## 6. Lựa chọn phí OUR, SHA và BEN

Các mã OUR, SHA và BEN thể hiện cách phân bổ phí giữa người chuyển và người thụ hưởng. Cách thực hiện cụ thể còn phụ thuộc sản phẩm, mạng lưới thanh toán, thỏa thuận với ngân hàng đại lý và quy định tại quốc gia liên quan.

| Lựa chọn | Ý nghĩa khái quát | Tác động thường gặp |
|---|---|---|
| OUR | Người chuyển chịu phí của các ngân hàng tham gia theo điều kiện dịch vụ | Người chuyển bị trích thêm phí; mục tiêu là người nhận nhận đủ số tiền chỉ thị, nhưng cần xem điều kiện và khả năng thu phí thực tế của tuyến. |
| SHA | Người chuyển chịu phí ngân hàng gửi; các phí còn lại do người nhận chịu theo cơ chế của tuyến | Ngân hàng trung gian/ngân hàng nhận có thể khấu trừ phí khỏi số tiền chuyển hoặc thu theo cách khác; người nhận có thể nhận ít hơn số tiền chỉ thị. |
| BEN | Người thụ hưởng chịu các phí theo cơ chế của tuyến | Phí có thể được khấu trừ từ số tiền chuyển; số tiền người nhận nhận được thấp hơn số tiền gốc. |

Không hứa chắc người thụ hưởng sẽ nhận đủ tiền chỉ vì khách hàng chọn OUR nếu tuyến hoặc thỏa thuận không bảo đảm được toàn bộ phí bên thứ ba. Ngân hàng phải giải thích rõ phí dự kiến, khoản phí chưa xác định, khả năng phát sinh phí bổ sung và cách xử lý khi ngân hàng trung gian khấu trừ khác dự kiến.

### 6.1. Ví dụ SHA qua một ngân hàng trung gian

Khách hàng chuyển 10.000 USD từ tài khoản USD tại ngân hàng A đến tài khoản người thụ hưởng tại ngân hàng D. Tuyến đi qua ngân hàng trung gian B. Giả định:

| Khoản | Số tiền | Cách xử lý |
|---|---:|---|
| Tiền chuyển gốc | 10.000 USD | Số tiền chỉ thị gửi đi. |
| Phí ngân hàng gửi A | 20 USD | Thu riêng từ khách hàng. |
| Phí ngân hàng trung gian B | 15 USD | Khấu trừ trên số tiền chuyển theo giả định SHA. |
| Phí ngân hàng thụ hưởng D | 10 USD | Ngân hàng D khấu trừ theo chính sách/biểu phí của mình. |

Kết quả minh họa:

- Tài khoản khách hàng bị ghi Nợ 10.020 USD: 10.000 USD tiền chuyển và 20 USD phí ngân hàng A.
- Ngân hàng A quyết toán 10.000 USD qua tài khoản Nostro; ngân hàng B giữ lại 15 USD phí và chuyển tiếp 9.985 USD cho D.
- Ngân hàng D khấu trừ 10 USD và ghi Có 9.975 USD cho người thụ hưởng.
- Người thụ hưởng nhận 9.975 USD, thấp hơn số tiền chỉ thị 25 USD do phí các ngân hàng trung gian và ngân hàng nhận.

Đây là ví dụ giả định để minh họa cấu phần phí; thực tế ngân hàng trung gian có thể thu riêng, thu theo thỏa thuận hoặc xử lý khác. Số tiền cuối cùng phải lấy từ thông tin quyết toán và xác nhận của ngân hàng nhận, không suy ra chỉ từ phí dự kiến trên màn hình lập lệnh.

### 6.2. Xử lý chênh lệch phí

Nếu phí thực tế khác phí dự kiến, ngân hàng phải xác định khoản chênh do ngân hàng gửi, ngân hàng trung gian hay ngân hàng thụ hưởng. Không tự ghi tăng/giảm tiền chuyển gốc để bù phí. Phí bổ sung hoặc hoàn phí cần có chứng từ, căn cứ và bút toán riêng.

## 7. Ngoại tệ, tỷ giá và ngày giá trị

### 7.1. Chuyển từ tài khoản cùng đồng tiền thanh toán

Nếu khách hàng có tài khoản USD và chuyển USD, ngân hàng kiểm tra số dư khả dụng USD, phí USD và thanh khoản trên tài khoản Nostro USD. Không cần quy đổi giữa tài khoản khách hàng và tiền thanh toán nếu cả hai cùng USD.

### 7.2. Chuyển từ tài khoản VND sang ngoại tệ

Nếu khách hàng yêu cầu chuyển 10.000 USD nhưng nguồn tiền là VND, ngân hàng phải xác định:

- Tỷ giá bán USD áp dụng cho khách hàng.
- Thời điểm chốt tỷ giá và thời hạn hiệu lực báo giá.
- Số tiền VND cần trích cho 10.000 USD.
- Phí ngân hàng gửi, phí bên thứ ba và thuế nếu có.
- Cách xử lý nếu tỷ giá hết hiệu lực trước khi lệnh được chấp nhận.
- Quy tắc làm tròn và chênh lệch tỷ giá.

Ví dụ minh họa với tỷ giá đã được khách hàng chấp thuận là 25.000 VND/USD:

\[
10.000\ USD \times 25.000 = 250.000.000\ VND
\]

Nếu phí ngân hàng gửi là 250.000 VND và được thu riêng bằng VND, tổng số tiền trích là 250.250.000 VND. Số tiền chuyển quốc tế vẫn là 10.000 USD. Phí của ngân hàng trung gian nếu bị khấu trừ bằng USD sẽ ảnh hưởng số tiền người nhận, không tự động làm thay đổi số VND đã quy đổi nếu hợp đồng không quy định.

### 7.3. Tài khoản ngoại tệ và thanh khoản Nostro

Ngân hàng gửi cần bảo đảm có đủ số dư/khả năng thanh toán trên tài khoản Nostro theo đồng tiền và thời điểm quyết toán. Khách hàng có đủ số dư khả dụng không đồng nghĩa ngân hàng đã có đủ thanh khoản ở mọi tài khoản đại lý. Nếu ngân hàng thiếu thanh khoản Nostro, giao dịch có thể bị chậm hoặc chuyển tuyến theo quy tắc được phê duyệt; không được ghi trạng thái đã quyết toán khi chưa có bằng chứng.

### 7.4. Ngày giá trị và cut-off

Ngày giá trị phụ thuộc đồng tiền, hệ thống thanh toán, lịch làm việc của các ngân hàng và thời điểm lệnh được chấp nhận. Lệnh sau cut-off hoặc vào ngày nghỉ tại một quốc gia có thể được xử lý vào ngày làm việc tiếp theo. Nhiều ngân hàng trung gian làm tăng số lịch và cut-off cần xét.

Ngân hàng phải phân biệt ngày khách hàng lập lệnh, ngày ngân hàng gửi xử lý, ngày ghi Nợ tài khoản khách hàng, ngày quyết toán giữa các ngân hàng và ngày ngân hàng thụ hưởng ghi Có. Không hứa một ngày tiền đến cố định nếu tuyến còn phụ thuộc ngân hàng trung gian hoặc kiểm tra tuân thủ.

## 8. Vòng đời một khoản chuyển tiền qua nhiều chặng

Một vòng đời tham khảo:

| Trạng thái | Sự kiện nghiệp vụ | Ý nghĩa với khách hàng và số dư |
|---|---|---|
| Đã tiếp nhận | Ngân hàng gửi nhận chỉ thị và cấp mã tham chiếu | Chưa đồng nghĩa lệnh đã được chấp nhận hoặc đã trích tiền. |
| Đang xác minh | Kiểm tra khách hàng, quyền, số dư, mục đích và chứng từ | Có thể chờ bổ sung; chưa gửi ra tuyến. |
| Đã chấp nhận | Các điều kiện ban đầu đạt và ngân hàng đồng ý xử lý | Có thể tạo khoản giữ/dành tiền. |
| Đã dành tiền | Số tiền chuyển và phí liên quan được dành theo quy trình | Số dư khả dụng giảm; số dư sổ cái có thể chưa đổi. |
| Đã ghi Nợ | Bút toán ghi Nợ tài khoản khách hàng được ghi sổ | Số dư sổ cái giảm; khoản giữ được tiêu thụ hoặc giải phóng tương ứng. |
| Đã gửi ngân hàng đại lý | Thông điệp/chỉ thị được gửi đến ngân hàng trên tuyến | Chưa khẳng định ngân hàng trung gian đã quyết toán. |
| Trung gian đã nhận | Ngân hàng trung gian xác nhận tiếp nhận | Giao dịch đang ở chặng trung gian; chưa khẳng định người nhận cuối cùng đã được ghi Có. |
| Đang chuyển tiếp | Một hoặc nhiều chặng tiếp tục xử lý | Có thể phát sinh phí, kiểm tra hoặc yêu cầu sửa dữ liệu. |
| Ngân hàng thụ hưởng đã nhận | Ngân hàng đích nhận khoản thanh toán | Có thể còn kiểm tra trước khi ghi Có cho người thụ hưởng. |
| Đã ghi Có người thụ hưởng | Ngân hàng đích xác nhận tài khoản người nhận được ghi Có | Kết quả hoàn tất ở phía người nhận nếu có bằng chứng phù hợp. |
| Chờ tra soát | Thiếu phản hồi hoặc trạng thái giữa các chặng không khớp | Không tạo lệnh mới; truy vấn mã gốc và đối soát. |
| Bị từ chối/hoàn trả | Một ngân hàng từ chối hoặc khoản tiền được trả về | Theo dõi tiền trên đường về, phí bị khấu trừ và bút toán hoàn. |

Trạng thái tổng thể cần phản ánh chặng xa nhất đã được xác nhận và điều kiện còn lại. Không đổi sang “đã hoàn tất” chỉ vì ngân hàng gửi đã gửi thông điệp hoặc tài khoản Nostro đã bị ghi Nợ.

## 9. Bút toán tại ngân hàng gửi và tài khoản đại lý

Các bút toán dưới đây là sơ đồ khái quát theo góc nhìn ngân hàng gửi, giả định chuyển USD 10.000, phí ngân hàng gửi 20 USD thu riêng, và sử dụng tài khoản Nostro USD. Tên tài khoản thực tế tùy hệ thống kế toán và chính sách ngân hàng.

### 9.1. Khi chấp nhận và ghi Nợ khách hàng

Nếu ngân hàng ghi Nợ tài khoản khách hàng khi chấp nhận thanh toán và đồng thời ghi nhận nghĩa vụ chuyển tiền:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả khách hàng | Phải trả chuyển tiền quốc tế | 10.000 USD |

Phí ngân hàng gửi thu riêng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả khách hàng | Doanh thu phí chuyển tiền | 20 USD |

Nếu phí có thuế hoặc được thu theo cách khác, cần tách thêm tài khoản thuế/phải trả và áp dụng đúng biểu phí. Nếu ngân hàng chỉ dành tiền mà chưa ghi Nợ, không tạo bút toán ghi Nợ tiền gửi trước thời điểm quy định; số dư khả dụng được giảm bởi khoản giữ.

### 9.2. Khi quyết toán qua tài khoản Nostro

Khi ngân hàng đại lý ghi Nợ Nostro 10.000 USD và ngân hàng gửi xác nhận quyết toán:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả chuyển tiền quốc tế | Tiền gửi tại ngân hàng đại lý (Nostro) | 10.000 USD |

Khoản phải trả chuyển tiền quốc tế được tất toán cho phần đã quyết toán. Số dư Nostro giảm 10.000 USD. Nếu phí ngân hàng trung gian bị khấu trừ trong số tiền chuyển, cần đối chiếu sao kê đại lý và thông tin phân bổ phí để xác định người chịu phí và cách hạch toán; không tự ghi tăng phí ngân hàng gửi nếu phí không thuộc nghĩa vụ của ngân hàng gửi.

### 9.3. Phí ngân hàng đại lý do ngân hàng gửi chịu

Nếu lựa chọn phí hoặc thỏa thuận quy định ngân hàng gửi chịu một khoản phí đại lý riêng, ví dụ 15 USD, và ngân hàng đại lý ghi Nợ riêng ngoài tiền chuyển, bút toán khái quát:

| Nợ | Có | Số tiền |
|---|---|---:|
| Chi phí dịch vụ ngân hàng đại lý | Tiền gửi tại ngân hàng đại lý (Nostro) | 15 USD |

Nếu khoản phí được thu lại từ khách hàng, cần có căn cứ hợp đồng/biểu phí và bút toán thu phí riêng. Không nhầm phí ngân hàng đại lý với phí ngân hàng gửi đã thu trước.

### 9.4. Tài khoản trung gian khi chưa quyết toán

Nếu ngân hàng ghi Nợ khách hàng nhưng chưa có bằng chứng Nostro đã bị ghi Nợ, khoản tiền có thể được theo dõi trong tài khoản phải trả chuyển tiền quốc tế hoặc tài khoản trung gian theo chính sách. Khi ngân hàng đại lý quyết toán, mới tất toán khoản phải trả tương ứng.

Không để tài khoản trung gian tồn dư không có mã lệnh, chặng hiện tại, ngân hàng đang giữ tiền, số tiền, đồng tiền và người phụ trách. Nếu lệnh bị từ chối và tiền quay về, phải ghi nhận hoàn trả theo đúng số tiền thực nhận sau phí và chênh lệch tỷ giá nếu có.

## 10. Theo dõi từng chặng và tra soát

### 10.1. Mã tham chiếu xuyên suốt

Mỗi lệnh cần có mã giao dịch nội bộ và mã tham chiếu dùng để tra soát với các ngân hàng tham gia. Nếu hệ thống thanh toán hỗ trợ mã định danh xuyên suốt như UETR hoặc tham chiếu tương đương, cần lưu và sử dụng nhất quán. Mỗi chặng cũng có thể có mã tham chiếu riêng; phải liên kết chúng về mã lệnh gốc.

Hồ sơ nên lưu:

- Mã lệnh của khách hàng và mã giao dịch nội bộ.
- Mã tham chiếu liên ngân hàng/xuyên suốt nếu có.
- BIC hoặc mã định danh của ngân hàng gửi, từng ngân hàng trung gian và ngân hàng thụ hưởng.
- Thời điểm gửi, nhận, chấp nhận, từ chối và quyết toán tại từng chặng.
- Số tiền, đồng tiền, ngày giá trị và phí của từng chặng.
- Nội dung sửa đổi, yêu cầu bổ sung, lý do từ chối và kết quả tra soát.

### 10.2. Phân biệt trạng thái nhận thông điệp và nhận tiền

Một thông báo “received” từ ngân hàng trung gian chỉ chứng minh ngân hàng đó nhận được thông điệp hoặc yêu cầu, trừ khi nội dung xác nhận nói rõ việc quyết toán. Cần đọc đúng loại trạng thái:

- Đã nhận thông điệp.
- Đã chấp nhận xử lý.
- Đã ghi Nợ/Ghi Có tài khoản đại lý.
- Đã chuyển tiếp đến ngân hàng kế tiếp.
- Ngân hàng thụ hưởng đã nhận tiền.
- Người thụ hưởng cuối cùng đã được ghi Có.

Không gộp các trạng thái này thành một trạng thái “đã chuyển thành công”. Nếu khách hàng hỏi tiền đã đến người nhận chưa, ngân hàng cần dựa trên xác nhận của ngân hàng thụ hưởng hoặc bằng chứng cuối cùng được chấp nhận theo quy trình.

### 10.3. Yêu cầu tra soát

Khi giao dịch chậm hơn thời gian dự kiến hoặc chưa rõ kết quả, ngân hàng gửi cần:

1. Tra cứu mã lệnh gốc và mã tham chiếu xuyên suốt.
2. Xác định chặng cuối cùng đã có xác nhận đáng tin cậy.
3. Xác định ngân hàng đang giữ thông điệp hoặc tiền.
4. Đối chiếu số tiền gốc, phí, đồng tiền và ngày giá trị.
5. Gửi yêu cầu tra soát đến đúng ngân hàng trên tuyến.
6. Theo dõi phản hồi, yêu cầu bổ sung và thời hạn xử lý.
7. Thông báo cho khách hàng trạng thái thực tế, không hứa ngày hoàn tất khi chưa có xác nhận.

Nếu ngân hàng trung gian yêu cầu sửa tên người thụ hưởng hoặc số tài khoản, phải xác minh yêu cầu với khách hàng và đánh giá tính trọng yếu. Không tự sửa thông tin nhận tiền theo đề nghị không xác thực từ bên thứ ba.

## 11. Ngoại lệ và xử lý theo chặng

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Không có tuyến trực tiếp | Kiểm tra ngân hàng đại lý và đồng tiền được hỗ trợ | Chọn tuyến trung gian hợp lệ, lưu các chặng và phí dự kiến. |
| Một ngân hàng trung gian ngừng xử lý | Xác định lệnh đã gửi/chưa quyết toán và trạng thái tiền | Chỉ chuyển tuyến thay thế sau khi bảo đảm không có thanh toán trùng. |
| Sai BIC/mã định tuyến ngân hàng đích | Đối chiếu dữ liệu ngân hàng nhận và hồ sơ khách hàng | Sửa theo xác nhận hợp lệ hoặc từ chối; không tự đoán mã. |
| Sai IBAN/số tài khoản thụ hưởng | Yêu cầu xác minh thông tin người nhận | Không tự thay tài khoản; tra soát hoặc hoàn trả theo trạng thái. |
| Ngân hàng trung gian yêu cầu bổ sung mục đích/chứng từ | Kiểm tra nội dung yêu cầu và hồ sơ gốc | Chờ bổ sung, lưu yêu cầu và phản hồi; không gửi dữ liệu sai lệch. |
| Giao dịch bị giữ để kiểm tra tuân thủ | Xác định ngân hàng đang giữ và trạng thái pháp lý | Chuyển cấp tuân thủ; thông báo trong phạm vi được phép. |
| Ngân hàng trung gian từ chối | Lấy lý do, xác định tiền đã quyết toán đến đâu | Dừng tuyến, theo dõi hoàn trả hoặc sửa lệnh nếu được phép. |
| Phí thực tế cao hơn dự kiến | Đối chiếu lựa chọn phí, biểu phí và sao kê đại lý | Xác định người chịu phí; điều chỉnh/thu thêm chỉ khi có căn cứ. |
| Người nhận nhận thiếu tiền | Đối chiếu số tiền gốc, phí từng chặng và xác nhận ngân hàng đích | Giải thích cấu phần hoặc tra soát phí; không tự ghi Có bù khi chưa xác định trách nhiệm. |
| Lệnh qua nhiều chặng bị chậm | Xác định chặng cuối cùng và thời gian tồn đọng | Mở tra soát, theo dõi từng ngân hàng và cập nhật trạng thái. |
| Ngân hàng đích không ghi Có do tài khoản đóng | Xác định tiền đang ở ngân hàng nào và cách hoàn trả | Theo dõi hoàn tiền; ghi Có lại khách hàng chỉ khi tiền thực tế quay về hoặc có căn cứ. |
| Tiền đã bị ghi Nợ khách hàng nhưng thông điệp chưa gửi | Kiểm tra hàng đợi và bút toán | Tiếp tục gửi cùng mã hoặc hoàn theo quy trình; không tạo lệnh mới. |
| Không rõ ngân hàng đại lý đã ghi Nợ Nostro chưa | Đối chiếu sao kê và xác nhận đại lý | Giữ trạng thái chờ; không gửi lại bằng tuyến khác trước khi làm rõ. |
| Chênh lệch tỷ giá khi hoàn trả | Đối chiếu tỷ giá ban đầu, tỷ giá hoàn và điều khoản chịu rủi ro | Hạch toán chênh lệch đúng bên chịu và lưu phép tính. |
| Lệnh bị gửi lại cùng mã | Tra cứu trạng thái và các chặng đã thực hiện | Trả trạng thái gốc; không ghi Nợ hoặc quyết toán lần hai. |
| Hai lệnh độc lập cùng chuyển đến một người nhận | Kiểm tra mã, ý định và hồ sơ từng lệnh | Xử lý riêng từng lệnh; mỗi lệnh được ghi Nợ một lần nếu hợp lệ. |

## 12. Hoàn trả và hủy lệnh quốc tế

### 12.1. Hủy trước khi gửi ra tuyến

Nếu lệnh chưa được gửi cho ngân hàng đại lý và chưa có bút toán ghi Nợ cuối cùng, ngân hàng có thể hủy theo điều kiện sản phẩm. Nếu đã dành tiền, giải phóng khoản giữ theo quy trình. Nếu đã thu phí, xử lý phí theo chính sách và thông báo rõ khoản được hoàn/không hoàn.

### 12.2. Hủy sau khi đã gửi

Sau khi thông điệp đã gửi đi, yêu cầu hủy không đồng nghĩa giao dịch đã dừng. Ngân hàng gửi phải gửi yêu cầu hủy/recall theo kênh phù hợp và chờ phản hồi của các ngân hàng trên tuyến. Nếu tiền đã được ghi Có cho người thụ hưởng, việc thu hồi có thể cần sự đồng ý của người nhận hoặc căn cứ pháp lý/quy tắc thanh toán.

Không ghi Có lại tiền cho khách hàng chỉ vì ngân hàng gửi đã gửi yêu cầu recall. Chỉ hoàn tiền khi đã xác định tiền quay về hoặc có căn cứ hạch toán hoàn ứng theo chính sách được phê duyệt.

### 12.3. Tiền hoàn về ít hơn số tiền gốc

Tiền hoàn có thể thấp hơn tiền gốc do phí đã bị các ngân hàng trung gian khấu trừ, phí tra soát/hoàn trả, hoặc chênh lệch tỷ giá. Ngân hàng phải đối chiếu từng cấu phần và xác định người chịu phí theo lựa chọn OUR/SHA/BEN, hợp đồng và quy định.

Ví dụ, khách hàng đã bị ghi Nợ 10.000 USD tiền chuyển và 20 USD phí ngân hàng gửi. Sau khi ngân hàng trung gian khấu trừ 15 USD, giao dịch bị trả lại 9.985 USD. Ngân hàng không được ghi Có 10.000 USD như thể đã nhận lại đủ; cần xác định 15 USD là phí của ai, có thể thu hồi không và xử lý phần thiếu theo thỏa thuận. Phí ngân hàng gửi 20 USD cũng được xử lý riêng theo biểu phí.

### 12.4. Bút toán hoàn trả khái quát

Nếu ngân hàng đã ghi Nợ khách hàng 10.000 USD và ghi nhận phải trả chuyển tiền quốc tế, sau đó nhận lại 9.985 USD từ ngân hàng đại lý, bút toán minh họa:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi tại ngân hàng đại lý (Nostro) | | 9.985 USD |
| Chi phí/phải thu phí hoàn trả hoặc khoản chênh lệch theo bên chịu | | 15 USD |
| | Phải trả chuyển tiền quốc tế | 10.000 USD |

Sau đó, khi hoàn cho khách hàng theo số tiền và căn cứ đã xác định, ghi Nợ khoản phải trả chuyển tiền quốc tế và ghi Có nghĩa vụ tiền gửi khách hàng. Nếu khách hàng được hoàn đủ 10.000 USD, phần 15 USD phải được xử lý vào đúng tài khoản chi phí/phải thu theo bên chịu phí. Nếu khách hàng chỉ được hoàn 9.985 USD, phải có căn cứ về việc khách hàng chịu phí và chứng từ giải thích. Bút toán thực tế phụ thuộc thời điểm ghi nhận phí, tỷ giá và chính sách kế toán.

## 13. Phân biệt retry cùng lệnh và hai lệnh chuyển tiền độc lập

Đây là kiểm soát cốt lõi khi giao dịch đi qua nhiều ngân hàng. Một lệnh quốc tế có thể được truyền lại do mất phản hồi, ngân hàng trung gian chuyển tiếp lại hoặc ngân hàng gửi đổi tuyến. Những hành động đó vẫn phải gắn với cùng nghĩa vụ gốc nếu khách hàng không tạo lệnh mới.

### 13.1. Gửi lại cùng lệnh

Khách hàng tạo lệnh INT-100 chuyển 10.000 USD. Ngân hàng A ghi Nợ khách hàng và gửi lệnh qua ngân hàng B. B đã nhận và chuyển tiếp đến D nhưng phản hồi về A bị mất. Hệ thống A gửi lại yêu cầu tra cứu hoặc thông điệp cùng tham chiếu INT-100.

Kết quả đúng:

- Tra cứu trạng thái INT-100 và mã tham chiếu xuyên suốt.
- Không ghi Nợ khách hàng thêm 10.000 USD.
- Không tạo một khoản phải trả chuyển tiền mới cho cùng nghĩa vụ.
- Không quyết toán lại Nostro nếu chặng gốc đã được quyết toán.
- Nếu cần chuyển tuyến, phải xác nhận tuyến cũ chưa thanh toán hoặc đã được thu hồi an toàn.
- Trả trạng thái của giao dịch gốc; không tạo mã khách hàng mới để thử lại.

### 13.2. Hai lệnh độc lập

Khách hàng tạo INT-101 chuyển 6.000 USD cho nhà cung cấp X và INT-102 chuyển 4.000 USD cho nhà cung cấp Y. Hai lệnh có mã riêng, hồ sơ riêng và là hai nghĩa vụ thanh toán khác nhau. Nếu tài khoản USD có đủ số dư khả dụng và cả hai lệnh được phê duyệt, ngân hàng ghi Nợ tổng 10.000 USD, mỗi lệnh một lần, và theo dõi hai tuyến/ trạng thái riêng.

Không gộp hai lệnh chỉ vì cùng ngày, cùng đồng tiền hoặc cùng ngân hàng trung gian. Ngược lại, không coi một lệnh INT-100 được gửi lại qua cùng hoặc tuyến thay thế là lệnh thứ hai chỉ vì có thêm một thông điệp gửi đi.

### 13.3. Hai lệnh độc lập cạnh tranh số dư

Giả sử tài khoản USD có số dư khả dụng 8.000 USD. Khách hàng gửi hai lệnh độc lập, mỗi lệnh 5.000 USD. Tổng nhu cầu là 10.000 USD, vượt khả dụng 2.000 USD. Ngân hàng không được dành tiền cho cả hai dựa trên cùng số dư ban đầu.

Nếu INT-201 được chấp nhận và dành tiền trước, khả dụng còn 3.000 USD; INT-202 phải bị từ chối hoặc chờ theo quy tắc. Nếu INT-202 được chấp nhận trước thì kết quả tương tự đối với INT-201. Mỗi lệnh có trạng thái và hồ sơ riêng; thứ tự chấp nhận không làm thay đổi nguyên tắc không sử dụng trùng một phần số dư.

### 13.4. Bảng phân biệt

| Dấu hiệu | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã tham chiếu khách hàng | Giữ nguyên mã gốc | Mỗi lệnh có mã riêng |
| Nghĩa vụ thanh toán | Một nghĩa vụ | Hai nghĩa vụ khác nhau |
| Ghi Nợ khách hàng | Một lần cho lệnh gốc | Một lần cho từng lệnh được chấp nhận |
| Tuyến trung gian | Có thể tiếp tục cùng tuyến hoặc đổi tuyến an toàn dưới cùng lệnh | Mỗi lệnh có thể dùng tuyến riêng |
| Phí | Không thu lặp vì gửi lại thông điệp | Tính theo biểu phí cho từng lệnh độc lập |
| Đối soát | Tập hợp mọi chặng về cùng mã gốc | Đối soát từng mã và từng nghĩa vụ riêng |

## 14. Tải cao, độ trễ và đối soát cuối ngày

Khi nhiều lệnh quốc tế được gửi đồng thời, ngân hàng phải theo dõi số dư khách hàng, thanh khoản Nostro, trạng thái từng ngân hàng trung gian và phí phát sinh. Thời gian xử lý có thể khác nhau theo đồng tiền và quốc gia. Không được đánh đổi tính đúng của số dư hoặc nguy cơ thanh toán trùng để trả trạng thái nhanh.

### 14.1. Độ trễ theo từng chặng

- Xác định SLA cho tiếp nhận, xác minh, phê duyệt, ghi Nợ, gửi ngân hàng đại lý và nhận xác nhận cuối cùng.
- Theo dõi P95/P99 tổng thời gian và P95/P99 riêng từng chặng/ngân hàng trung gian.
- Phân biệt thời gian xử lý nội bộ, thời gian chờ cut-off/ngày làm việc và thời gian chờ ngân hàng ngoài.
- Theo dõi tỷ lệ lệnh cần bổ sung chứng từ, bị giữ tuân thủ, bị từ chối, bị trả về và chưa rõ kết quả.
- Theo dõi tuổi tồn đọng trên tài khoản chuyển tiền quốc tế và tài khoản Nostro chưa đối chiếu.
- Khi tải cao, phân luồng theo đồng tiền, quốc gia, SLA và mức độ ưu tiên; không bỏ qua xác minh hoặc kiểm tra tuân thủ.

Ngưỡng SLA phải được quy định theo tuyến và đồng tiền. Một tuyến trực tiếp không nhất thiết có cùng thời gian với tuyến qua hai ngân hàng trung gian và nhiều lịch nghỉ.

### 14.2. Tính đúng số dư và thanh khoản

Trong xử lý đồng thời, cần bảo đảm:

- Mỗi lệnh chỉ làm giảm số dư khách hàng một lần.
- Khoản giữ được giải phóng hoặc chuyển thành ghi Nợ đúng một lần.
- Hai lệnh độc lập cùng tài khoản được kiểm tra cộng dồn số dư khả dụng và hạn mức.
- Không gửi thanh toán vượt số dư/khả năng thấu chi được phép.
- Số dư tài khoản Nostro được theo dõi theo từng đồng tiền và ngày giá trị.
- Phí ngân hàng gửi, phí đại lý và phí ngân hàng nhận được tách riêng.
- Giao dịch đã ghi Nợ nhưng chưa có xác nhận cuối cùng vẫn được theo dõi như nghĩa vụ đang xử lý, không bị ghi Nợ lần hai.
- Hoàn trả chỉ được ghi Có khách hàng theo số tiền thực nhận hoặc căn cứ hoàn ứng được phê duyệt.

### 14.3. Đối soát Nostro và trạng thái chặng

Đối soát cuối ngày cần so sánh:

1. Chỉ thị khách hàng và mã tham chiếu gốc.
2. Bút toán ghi Nợ tài khoản khách hàng và phí.
3. Sổ theo dõi khoản phải trả chuyển tiền quốc tế.
4. Thông điệp gửi/nhận tại từng ngân hàng trung gian.
5. Sao kê Nostro: khoản ghi Nợ, ghi Có, phí, ngày giá trị và số dư.
6. Xác nhận của ngân hàng thụ hưởng hoặc trạng thái hoàn trả.
7. Bút toán điều chỉnh/hoàn và số tiền thực trả lại khách hàng.

Các sai lệch cần phát hiện:

- Khách hàng đã bị ghi Nợ nhưng không tìm thấy khoản gửi trên tuyến.
- Ngân hàng đại lý đã ghi Nợ Nostro nhưng lệnh chưa có trạng thái tiếp theo.
- Một lệnh bị gửi lại tạo hai khoản ghi Nợ Nostro.
- Ngân hàng trung gian khấu trừ phí nhưng hệ thống chưa ghi nhận cấu phần phí.
- Ngân hàng thụ hưởng đã ghi Có nhưng ngân hàng gửi vẫn để lệnh ở trạng thái đang chuyển.
- Tiền hoàn về Nostro nhưng chưa ghi Có lại cho khách hàng.
- Số dư tài khoản chuyển tiền quốc tế còn treo sau khi giao dịch đã hoàn tất.

Mỗi sai lệch phải có mã lệnh, mã tham chiếu chặng, ngân hàng liên quan, đồng tiền, số tiền, ngày giá trị, trạng thái, người phụ trách và thời hạn xử lý. Không tạo bút toán điều chỉnh chỉ để khớp sao kê; cần xác minh khoản tiền thực tế và trách nhiệm phí trước.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dùng để kiểm tra tuyến chuyển tiền quốc tế qua một hoặc nhiều ngân hàng trung gian. Tên ngân hàng, mã định danh, phí, tỷ giá, cut-off và SLA phải được cấu hình theo quan hệ đại lý và chính sách thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| INT-01 | Có tuyến trực tiếp hợp lệ giữa ngân hàng gửi và ngân hàng thụ hưởng | Chọn tuyến trực tiếp nếu đáp ứng đồng tiền, thanh khoản, tuân thủ và chính sách. |
| INT-02 | Không có tuyến trực tiếp nhưng có một ngân hàng trung gian phù hợp | Chọn tuyến qua trung gian; lưu ngân hàng và tài khoản đại lý của chặng. |
| INT-03 | Tuyến có hai ngân hàng trung gian | Lưu thứ tự B rồi C, trạng thái và tham chiếu của từng chặng. |
| INT-04 | Chỉ thị thiếu BIC/mã định tuyến bắt buộc | Chờ bổ sung hoặc từ chối; không tự suy đoán ngân hàng đích. |
| INT-05 | Người ký không có quyền trích tài khoản nguồn | Từ chối; không dành tiền hoặc ghi Nợ. |
| INT-06 | Tài khoản nguồn không đủ số dư khả dụng sau khoản giữ | Không chấp nhận lệnh vượt khả dụng/hạn mức hợp lệ. |
| INT-07 | Lệnh qua kiểm tra ban đầu nhưng ngân hàng trung gian yêu cầu chứng từ bổ sung | Chuyển trạng thái chờ; lưu yêu cầu và không báo đã đến người nhận. |
| INT-08 | Giao dịch bị giữ để kiểm tra tuân thủ ở chặng trung gian | Giữ trạng thái chờ và chuyển cấp; không tạo lệnh thay thế. |
| INT-09 | Lựa chọn SHA, phí ngân hàng gửi 20 USD, phí trung gian 15 USD, phí ngân hàng nhận 10 USD | Với ví dụ giả định, khách hàng bị trích 10.020 USD và người nhận nhận 9.975 USD; phí được tách theo bên chịu. |
| INT-10 | Lựa chọn OUR | Tính và thông báo phí người chuyển phải chịu theo thỏa thuận; không hứa số tiền nhận đủ nếu tuyến không bảo đảm phí bên thứ ba. |
| INT-11 | Lựa chọn BEN | Thể hiện phí bị khấu trừ từ số tiền chuyển và số tiền người nhận dự kiến thấp hơn tiền gốc. |
| INT-12 | Nguồn VND, lệnh chuyển 10.000 USD, tỷ giá chấp thuận 25.000 VND/USD | Tiền quy đổi là 250 triệu VND; phí VND được tách riêng theo lựa chọn. |
| INT-13 | Tỷ giá hết hiệu lực trước khi chấp nhận lệnh | Yêu cầu báo giá/xác nhận lại; không dùng tỷ giá cũ nếu không còn hiệu lực. |
| INT-14 | Ngân hàng đại lý ghi Nợ Nostro 10.000 USD | Tất toán khoản phải trả chuyển tiền tương ứng; số dư Nostro giảm đúng 10.000 USD. |
| INT-15 | Ngân hàng gửi đã ghi Nợ khách hàng nhưng chưa có xác nhận quyết toán | Theo dõi khoản phải trả chuyển tiền; không báo hoàn tất. |
| INT-16 | Ngân hàng trung gian xác nhận nhận thông điệp nhưng chưa xác nhận chuyển tiếp/settlement | Trạng thái chỉ là đã nhận/chờ xử lý; không kết luận người nhận đã có tiền. |
| INT-17 | Ngân hàng thụ hưởng xác nhận đã ghi Có người nhận | Cập nhật trạng thái hoàn tất theo bằng chứng được chấp nhận. |
| INT-18 | Cùng mã INT-100 được gửi lại sau khi đã gửi qua trung gian | Trả trạng thái gốc; không ghi Nợ khách hàng hoặc quyết toán Nostro lần hai. |
| INT-19 | Cùng lệnh được chuyển tuyến thay thế do tuyến cũ gián đoạn | Chỉ thực hiện sau khi xác định tuyến cũ chưa quyết toán hoặc đã được thu hồi an toàn; giữ nguyên mã lệnh gốc. |
| INT-20 | Hai lệnh độc lập INT-101 và INT-102 cùng trích một tài khoản | Kiểm tra số dư cộng dồn; mỗi lệnh có mã và bút toán riêng. |
| INT-21 | Số dư khả dụng 8.000 USD, hai lệnh độc lập mỗi lệnh 5.000 USD | Không dành tiền cho cả hai; lệnh được chấp nhận trước làm giảm khả dụng và lệnh sau được kiểm tra lại. |
| INT-22 | Ngân hàng trung gian từ chối do sai thông tin người nhận | Lưu lý do, tra soát/sửa theo xác nhận hợp lệ hoặc theo dõi hoàn trả; không tự sửa thông tin. |
| INT-23 | Lệnh bị hủy sau khi đã gửi ra tuyến | Chỉ đánh dấu hủy khi có xác nhận phù hợp; không hoàn tiền trước khi xác định trạng thái và tiền quay về. |
| INT-24 | Tiền hoàn về 9.985 USD sau khi phí 15 USD bị khấu trừ | Ghi nhận số tiền thực nhận; xác định bên chịu phí và xử lý chênh lệch theo hợp đồng. |
| INT-25 | Tài khoản Nostro có khoản ghi Nợ không khớp lệnh | Đưa vào đối soát với mã tham chiếu, ngân hàng, số tiền, ngày giá trị và người phụ trách. |
| INT-26 | Lệnh qua nhiều trung gian bị chậm | Theo dõi chặng cuối cùng, đo P95/P99 theo từng chặng và mở tra soát đúng ngân hàng. |
| INT-27 | Một lệnh có thông điệp trạng thái thành công nhưng chưa có bằng chứng người thụ hưởng được ghi Có | Không hiển thị hoàn tất cuối cùng; tiếp tục xác minh chặng nhận. |
| INT-28 | Nhiều lệnh quốc tế xử lý đồng thời | Không ghi Nợ lặp, không vượt khả dụng, không bỏ sót phí và lưu trạng thái từng chặng. |
| INT-29 | Lệnh ghi Nợ khách hàng nhưng phản hồi bị mất | Tra cứu mã gốc; không tạo lệnh mới; giữ trạng thái chờ đến khi xác định kết quả. |
| INT-30 | Cuối ngày còn khoản phải trả chuyển tiền quốc tế chưa tất toán | Có mã lệnh, chặng, ngân hàng đang giữ tiền, số tiền, tuổi tồn đọng và người xử lý. |

### 15.1. Tự đối chiếu ví dụ SHA

Với lệnh chuyển 10.000 USD qua A -> B -> D:

1. Khách hàng có tài khoản USD và bị ghi Nợ 10.020 USD, gồm 10.000 USD tiền chuyển và 20 USD phí ngân hàng A.
2. Ngân hàng A quyết toán 10.000 USD qua Nostro.
3. Ngân hàng B khấu trừ 15 USD theo giả định SHA và chuyển tiếp 9.985 USD.
4. Ngân hàng D khấu trừ 10 USD và ghi Có 9.975 USD cho người thụ hưởng.
5. Số tiền người nhận thấp hơn tiền chuyển gốc 25 USD; hai khoản phí bên thứ ba phải được đối chiếu theo chứng từ của các ngân hàng tham gia.
6. Nếu phản hồi bị mất, tra cứu cùng mã lệnh và tham chiếu xuyên suốt; không ghi Nợ khách hàng hoặc quyết toán Nostro lần hai.

## 16. Checklist vận hành

Trước khi gửi lệnh và trong quá trình theo dõi, người xử lý cần xác nhận:

- [ ] Đã xác minh đúng khách hàng, người ký, tài khoản nguồn và hạn mức.
- [ ] Đã kiểm tra số dư khả dụng, khoản giữ, phong tỏa và phí cần trích.
- [ ] Đã xác nhận người thụ hưởng, ngân hàng đích, số tài khoản/IBAN và mã định danh ngân hàng.
- [ ] Đã xác định tuyến trực tiếp hay qua một/nhiều ngân hàng trung gian.
- [ ] Đã lưu lý do chọn tuyến, ngân hàng tham gia và tài khoản đại lý liên quan.
- [ ] Đã kiểm tra đồng tiền, tỷ giá, ngày giá trị, cut-off và lịch nghỉ các ngân hàng.
- [ ] Đã xác định lựa chọn OUR/SHA/BEN, người chịu phí và cách tính phí dự kiến.
- [ ] Đã hoàn tất kiểm tra tuân thủ, mục đích và chứng từ bắt buộc.
- [ ] Đã cấp mã lệnh gốc và lưu tham chiếu từng chặng.
- [ ] Đã phân biệt khoản giữ, ghi Nợ khách hàng, quyết toán Nostro và ghi Có người thụ hưởng.
- [ ] Đã theo dõi trạng thái từng ngân hàng trung gian; không suy ra tiền đã đến chỉ từ xác nhận nhận thông điệp.
- [ ] Đã bảo đảm retry cùng lệnh không tạo lần ghi Nợ hoặc quyết toán thứ hai.
- [ ] Đã xử lý lệnh độc lập theo từng mã và kiểm tra cộng dồn số dư.
- [ ] Đã đối chiếu phí, sao kê Nostro, khoản phải trả chuyển tiền và tiền hoàn về.
- [ ] Đã giao việc và thời hạn cho mọi giao dịch chưa rõ kết quả.

Một khoản chuyển tiền quốc tế chỉ được coi là hoàn tất khi trạng thái của ngân hàng thụ hưởng, số tiền quyết toán, phí và bút toán khớp với chỉ thị đã được chấp nhận. Nếu chưa xác định được ngân hàng nào đang giữ thông điệp hoặc tiền, phải giữ trạng thái chờ và tra soát theo mã gốc; không gửi lệnh mới, không ghi Nợ lần hai và không khẳng định người thụ hưởng đã nhận tiền khi chưa có bằng chứng.
