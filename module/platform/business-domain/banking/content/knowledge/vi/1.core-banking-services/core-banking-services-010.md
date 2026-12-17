# Tình huống truy tìm nguyên nhân số tiền nhận khác số tiền gửi

Trong một giao dịch chuyển tiền, số tiền người gửi nhìn thấy trên lệnh chuyển, số tiền tài khoản nguồn bị ghi nợ, số tiền ngân hàng chuyển qua hệ thống thanh toán và số tiền người thụ hưởng thực nhận có thể khác nhau. Muốn xác định chênh lệch có hợp lệ hay không, cần lần theo toàn bộ hồ sơ giao dịch, các bút toán và biến động số dư ở từng ngân hàng tham gia.

Phạm vi bài này là nghiệp vụ chuyển tiền trong ngân hàng: xác định đúng các loại số tiền, truy nguyên phí và quy đổi ngoại tệ, kiểm tra ghi sổ và xử lý trường hợp giao dịch chưa rõ kết quả. Không thể kết luận có sai sót chỉ bằng cách so sánh hai con số trên biên nhận và sao kê; trước hết phải xác định hai con số đó đại diện cho bước nào trong vòng đời giao dịch.

## 1. Xác định chính xác hai số tiền đang được so sánh

Trong trao đổi với khách hàng, “số tiền gửi” và “số tiền nhận” thường được dùng theo nghĩa rộng. Khi kiểm tra nghiệp vụ, cần tách ít nhất các đại lượng sau:

| Đại lượng | Ý nghĩa nghiệp vụ | Nơi thường tìm thấy |
|---|---|---|
| Số tiền trên lệnh (instructed amount) | Khoản tiền người gửi yêu cầu chuyển cho người thụ hưởng hoặc ngân hàng nhận, theo điều kiện của sản phẩm | Lệnh chuyển tiền, màn hình xác nhận, hồ sơ phê duyệt |
| Số tiền ghi nợ tài khoản nguồn | Tổng số tiền thực tế làm giảm tiền gửi của người chuyển; có thể gồm tiền chuyển và phí người gửi chịu | Sổ phụ tài khoản nguồn, bút toán core banking |
| Phí người gửi chịu | Phí dịch vụ, phí kênh hoặc khoản thu khác được thu riêng từ tài khoản nguồn | Biểu phí áp dụng, chi tiết giao dịch, bút toán phí |
| Số tiền thanh toán | Số tiền được gửi qua hệ thống thanh toán hoặc chuyển cho ngân hàng/correspondent tiếp theo | Điện thanh toán, thông điệp clearing, hồ sơ quyết toán |
| Số tiền ngân hàng nhận thực nhận | Số tiền ngân hàng thụ hưởng nhận được sau các khoản khấu trừ ở các khâu trước đó | Báo có nostro, thông điệp thanh toán đến, báo cáo settlement |
| Số tiền ghi có người thụ hưởng | Số tiền cuối cùng được ghi tăng vào tài khoản người nhận, bằng đồng tiền ghi có của tài khoản | Bút toán ghi có, sổ phụ người thụ hưởng |

Hai số tiền chỉ có thể so sánh trực tiếp khi cùng đồng tiền, cùng phạm vi phí và cùng trạng thái ghi sổ. Ví dụ, số tiền ghi nợ tài khoản nguồn có thể lớn hơn số tiền trên lệnh vì ngân hàng thu phí riêng; số tiền người thụ hưởng có thể thấp hơn số tiền trên lệnh vì phí ngân hàng trung gian hoặc phí ngân hàng nhận được khấu trừ. Nếu lệnh chuyển bằng VND nhưng tài khoản nhận được ghi có bằng USD, hai con số còn khác cả đơn vị tiền tệ.

Trước khi điều tra, hãy ghi lại tối thiểu:

- Số tiền, mã tiền tệ và số chữ số thập phân của từng con số.
- Tài khoản nguồn, tài khoản thụ hưởng và ngân hàng tham gia.
- Thời điểm lập lệnh, thời điểm ghi nợ, ngày giá trị và thời điểm ghi có.
- Trạng thái giao dịch tại từng bước: đã tiếp nhận, đã duyệt, đang xử lý, đã gửi, đã quyết toán, đã ghi có, bị từ chối hay đã hoàn trả.
- Mã giao dịch nội bộ, mã tham chiếu liên ngân hàng và mã tham chiếu đầu cuối nếu hệ thống có hỗ trợ.

Không dùng thời điểm thông báo SMS hoặc thời điểm khách hàng chụp màn hình làm bằng chứng duy nhất về thời điểm ghi sổ. Bằng chứng quyết định số dư là bút toán đã hạch toán trên sổ cái/tài khoản, kèm trạng thái giao dịch tương ứng.

## 2. Lần theo dòng tiền từ lệnh chuyển đến tài khoản nhận

Một giao dịch chuyển tiền có thể đi qua nhiều chặng. Ở mỗi chặng, cần xác định số tiền đầu vào, số tiền đầu ra, đồng tiền, phí và tham chiếu liên kết.

1. **Khởi tạo lệnh:** ngân hàng tiếp nhận người gửi, tài khoản nguồn, người thụ hưởng, ngân hàng nhận, số tiền, đồng tiền, mục đích và lựa chọn phí. Hồ sơ cần lưu phiên bản lệnh đã được khách hàng xác nhận.
2. **Kiểm tra và phê duyệt:** hệ thống kiểm tra trạng thái tài khoản, số dư khả dụng, hạn mức, điều kiện người thụ hưởng và thẩm quyền phê duyệt. Lệnh bị từ chối trước khi ghi sổ không được làm giảm số dư sổ cái; nếu đã phong tỏa tiền thì phải có bút toán hoặc sự kiện giải tỏa tương ứng.
3. **Ghi nợ và phát lệnh:** ngân hàng ghi nhận khoản tiền chuyển và phí theo quy tắc sản phẩm, sau đó phát lệnh tới hệ thống thanh toán hoặc ngân hàng tiếp theo. Cần phân biệt ghi nợ đã hạch toán với khoản tiền mới được giữ chỗ.
4. **Clearing và settlement:** hệ thống thanh toán hoặc ngân hàng trung gian tiếp nhận, bù trừ và quyết toán. Số tiền có thể bị khấu trừ phí hoặc chuyển đổi tiền tệ theo thỏa thuận và quy tắc của tuyến thanh toán.
5. **Ngân hàng thụ hưởng tiếp nhận:** ngân hàng nhận kiểm tra thông điệp, tài khoản thụ hưởng, điều kiện tuân thủ và số tiền thực nhận. Nếu hợp lệ, ngân hàng ghi có người thụ hưởng; nếu cần tra soát hoặc không thể ghi có, giao dịch có thể ở trạng thái chờ xử lý hoặc được hoàn trả.
6. **Đối soát và thông báo:** các bên so khớp lệnh, thông điệp thanh toán, bút toán và số dư. Trạng thái hoàn tất chỉ được xác nhận khi có bằng chứng phù hợp với quy tắc của sản phẩm, không chỉ vì hệ thống gửi đã nhận phản hồi kỹ thuật.

Một bảng truy vết nên có một dòng cho mỗi chặng:

| Chặng | Số tiền vào | Phí/điều chỉnh | Số tiền ra | Đồng tiền | Tham chiếu và trạng thái |
|---|---:|---:|---:|---|---|
| Lệnh của khách hàng | Theo lệnh | Theo lựa chọn phí | Theo lệnh | Tiền lệnh | Mã giao dịch nội bộ |
| Ngân hàng gửi | Số tiền được ghi nợ cho khoản chuyển | Phí thu riêng | Số tiền phát đi | Tiền thanh toán | Mã lệnh thanh toán |
| Ngân hàng trung gian, nếu có | Số tiền nhận | Phí trung gian, quy đổi nếu có | Số tiền chuyển tiếp | Tiền chặng tiếp theo | Mã tham chiếu của trung gian |
| Ngân hàng thụ hưởng | Số tiền quyết toán nhận được | Phí ngân hàng nhận, quy đổi nếu có | Số tiền ghi có | Tiền tài khoản nhận | Mã giao dịch đến |
| Tài khoản thụ hưởng | Số dư trước giao dịch | Các bút toán liên quan | Số dư sau giao dịch | Tiền tài khoản | Số bút toán/sổ phụ |

Không phải giao dịch nào cũng có đủ các chặng trung gian. Với chuyển tiền nội bộ cùng ngân hàng, dòng tiền có thể được ghi nợ và ghi có trong cùng hệ thống. Với chuyển tiền liên ngân hàng trong nước, cần xem quy tắc của kênh thanh toán. Với chuyển tiền quốc tế, có thể có một hoặc nhiều ngân hàng đại lý và mỗi bên có thể thu phí theo thỏa thuận.

## 3. Các nguyên nhân nghiệp vụ thường làm số tiền nhận khác số tiền gửi

### 3.1. Phí được thu ở các bên khác nhau

Phí có thể được thu từ người gửi, khấu trừ trên số tiền chuyển hoặc thu từ người thụ hưởng. Với một số tuyến chuyển tiền quốc tế, lựa chọn phí thường được mô tả như sau:

| Lựa chọn | Cách phân bổ phí theo thông lệ | Điều cần xác minh |
|---|---|---|
| OUR | Người gửi chịu phí theo điều kiện dịch vụ | Phí nào được thu trước, phí nào do ngân hàng gửi cam kết chịu, có khoản phí phát sinh ngoài phạm vi cam kết hay không |
| SHA | Người gửi chịu phí ngân hàng gửi; người nhận chịu phí của ngân hàng trung gian/ngân hàng nhận theo tuyến áp dụng | Mỗi bên đã thu khoản phí nào và khoản nào bị khấu trừ khỏi tiền chuyển |
| BEN | Phí được khấu trừ vào số tiền người thụ hưởng nhận | Tổng khoản khấu trừ, bên thu phí và số tiền ròng được ghi có |

Tên lựa chọn phí không thay thế điều khoản cụ thể của sản phẩm hoặc tuyến thanh toán. Cần kiểm tra biểu phí, bản xác nhận lệnh, điều khoản dịch vụ và thông điệp thực tế. Không được mặc định mọi ngân hàng trung gian đều thu cùng một mức phí hoặc lựa chọn OUR luôn bảo đảm người thụ hưởng nhận đúng số tiền danh nghĩa trong mọi tuyến.

**Ví dụ cùng đồng tiền:** khách hàng lập lệnh chuyển 1.000 USD. Theo lựa chọn phí của sản phẩm, ngân hàng trung gian khấu trừ 20 USD và ngân hàng nhận thu 5 USD từ khoản tiền đến. Nếu không có khoản điều chỉnh nào khác, người thụ hưởng nhận 975 USD. Chênh lệch 25 USD có thể là hợp lệ nếu hồ sơ chứng minh đúng hai khoản phí được phép khấu trừ và lựa chọn phí đã được công bố. Nếu khách hàng chọn phương án mà ngân hàng gửi phải chịu các khoản phí đó, cần tra soát bên thu phí theo cam kết của dịch vụ.

Khi kiểm tra, không gộp mọi chênh lệch thành “phí ngân hàng”. Mỗi khoản phải có loại phí, bên thu, căn cứ tính, đồng tiền, thời điểm thu và bút toán tương ứng. Phí do ngân hàng gửi thu từ tài khoản nguồn thường xuất hiện thành bút toán riêng hoặc một thành phần được nhận diện rõ trong chi tiết giao dịch.

### 3.2. Chuyển đổi ngoại tệ

Số tiền lệnh và số tiền nhận không thể đối chiếu bằng phép trừ trực tiếp nếu khác đồng tiền. Cần dựng lại phép quy đổi với đúng tỷ giá, chiều tỷ giá, thời điểm áp dụng và quy tắc làm tròn.

Các điểm cần kiểm tra:

- Đồng tiền của lệnh, đồng tiền thanh toán và đồng tiền tài khoản thụ hưởng.
- Tỷ giá đã được báo và khách hàng chấp thuận; tỷ giá thực tế được áp dụng tại thời điểm xử lý.
- Tỷ giá là số đơn vị tiền A cho một đơn vị tiền B hay ngược lại.
- Có một lần quy đổi hay nhiều lần quy đổi qua đồng tiền trung gian.
- Phí quy đổi, biên độ tỷ giá và quy tắc làm tròn theo từng đồng tiền.
- Tỷ giá có hết hiệu lực trước khi giao dịch được xử lý hay không; nếu có, sản phẩm cho phép áp dụng tỷ giá thay thế theo quy tắc nào.

**Ví dụ:** lệnh chuyển 10.000.000 VND được quy đổi theo tỷ giá đã xác nhận là 25.000 VND/USD. Số tiền quy đổi trước phí là 400 USD. Nếu ngân hàng nhận khấu trừ phí 3 USD theo điều kiện lệnh, số tiền ghi có là 397 USD. Khi kiểm tra, cần đối chiếu 10.000.000 VND với giá trị quy đổi 400 USD, sau đó đối chiếu 400 USD với 397 USD sau phí. Không kết luận thiếu 9.999.603 đơn vị tiền chỉ vì lấy số VND trừ số USD.

Nếu tỷ giá trong biên nhận khác tỷ giá trên bút toán, cần xác định biên nhận hiển thị tỷ giá dự kiến hay tỷ giá cuối cùng. Phần chênh do biến động tỷ giá chỉ được chấp nhận khi điều khoản sản phẩm cho phép, khách hàng đã được thông tin theo quy định và hệ thống lưu được tỷ giá cùng thời điểm áp dụng.

### 3.3. Làm tròn và đơn vị tiền tệ

Một số đồng tiền không dùng hai chữ số thập phân; một số đồng tiền có quy tắc làm tròn riêng. Khi đi qua nhiều chặng quy đổi, làm tròn ở từng chặng có thể tạo ra chênh lệch nhỏ so với việc chỉ làm tròn một lần ở cuối.

Phải xác định quy tắc làm tròn theo đồng tiền và sản phẩm: làm tròn ở cấp lệnh, cấp khoản thanh toán hay cấp bút toán; dùng quy tắc làm tròn nào; phần dư được xử lý vào tài khoản nào. Không tự cộng hoặc bỏ phần lẻ để ép số tiền khớp. Sai lệch làm tròn phải nằm trong giới hạn được quy định và có thể tái tính từ dữ liệu gốc.

### 3.4. Chuyển tiền từng phần, chia lệnh hoặc ghi có một phần

Một lệnh có thể được thanh toán thành nhiều phần nếu sản phẩm hoặc tuyến thanh toán hỗ trợ. Ngân hàng nhận cũng có thể tạm ghi có một phần và giữ phần còn lại để xác minh. Khi đó, cần phân biệt:

- **Chuyển tiền từng phần hợp lệ:** có nhiều khoản thanh toán liên kết với cùng lệnh gốc, mỗi khoản có số tiền, tham chiếu và trạng thái riêng; tổng các khoản được quyết toán phải khớp số tiền phải thanh toán sau phí.
- **Ghi có một phần do xử lý:** ngân hàng nhận đã nhận một phần tiền nhưng chưa thể ghi có phần còn lại; hồ sơ phải thể hiện số đã ghi có, số đang chờ và lý do.
- **Hoàn trả một phần:** một phần tiền đã được trả lại; cần có giao dịch hoàn trả liên kết và bút toán đảo/ghi có phù hợp.

Không được xem một khoản ghi có một phần là giao dịch hoàn tất nếu vẫn còn số dư phải thanh toán. Trạng thái cuối cùng phải phản ánh rõ số tiền đã ghi có, số tiền đang chờ, số tiền hoàn trả và phần chênh còn phải xử lý.

### 3.5. Thuế, khấu trừ hoặc điều chỉnh theo quy định

Một số giao dịch hoặc thị trường có thể phát sinh thuế, khoản khấu trừ bắt buộc hoặc điều chỉnh theo quy định. Khoản này phải có căn cứ pháp lý/sản phẩm, cách tính, bên chịu và chứng từ. Không gán chênh lệch cho “thuế” nếu không có mã khoản thu, quy tắc áp dụng và bút toán chứng minh.

### 3.6. Sai thông tin, từ chối hoặc hoàn trả

Ngân hàng nhận có thể không ghi có vì tài khoản không tồn tại, tài khoản đóng, thông tin người thụ hưởng không khớp, giao dịch cần kiểm tra hoặc vi phạm điều kiện tiếp nhận. Khi hoàn trả, số tiền về có thể thấp hơn số tiền đã gửi do phí phát sinh ở các ngân hàng trên đường đi hoặc do quy đổi tiền tệ. Cần kiểm tra thông điệp từ chối/hoàn trả, số tiền hoàn, đồng tiền hoàn, phí và bút toán ghi có lại tài khoản nguồn.

Hoàn trả phải được liên kết với giao dịch gốc. Không xóa bút toán đã hạch toán để làm số dư quay về như cũ; cần có bút toán đảo hoặc giao dịch hoàn trả theo quy trình, giữ được dấu vết kiểm toán và quan hệ với lệnh ban đầu.

## 4. Đọc bút toán và kiểm tra biến động số dư

Lệnh chuyển tiền là chỉ thị nghiệp vụ; bút toán mới thể hiện tác động đã hạch toán lên tài khoản. Khi điều tra, phải xác định bút toán nào đã ghi sổ, bút toán nào chỉ là giữ chỗ và bút toán nào đang chờ quyết toán.

### 4.1. Tài khoản nguồn

Với ngân hàng, tiền gửi của khách hàng là một khoản nợ phải trả. Khi ghi nợ tiền gửi khách hàng để chuyển tiền, bút toán tổng quát thường có dạng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng (giảm nghĩa vụ phải trả khách hàng) | Số tiền chuyển | |
| Phải trả thanh toán/clearing (hoặc tài khoản trung gian phù hợp) | | Số tiền chuyển |

Nếu thu phí riêng từ tài khoản nguồn, có thể có bút toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | Phí thu khách hàng | |
| Thu nhập phí hoặc tài khoản phải trả phù hợp | | Phí thu khách hàng |

Tên tài khoản kế toán cụ thể phụ thuộc sơ đồ tài khoản và mô hình hạch toán của ngân hàng. Điều cần kiểm tra là tổng Nợ bằng tổng Có, khoản ghi nợ tiền gửi khớp số tiền và phí được phép thu, đồng thời tài khoản đối ứng phản ánh đúng nghĩa vụ thanh toán hoặc doanh thu phí.

Nếu hệ thống phong tỏa tiền trước khi gửi lệnh, số dư khả dụng có thể giảm trước khi số dư sổ cái giảm. Khi giao dịch được hạch toán, khoản giữ chỗ phải được tất toán/giải tỏa theo đúng quy tắc để không trừ tiền hai lần. Nếu lệnh bị hủy hoặc từ chối, khoản giữ chỗ phải được giải tỏa và số dư khả dụng được khôi phục.

### 4.2. Ngân hàng trung gian và ngân hàng thụ hưởng

Ở mỗi ngân hàng, cần đối chiếu số tiền thực nhận với số tiền ghi trên thông điệp thanh toán và khoản phí được thu tại ngân hàng đó. Ví dụ, nếu ngân hàng thụ hưởng nhận 980 USD và thu phí nhận 5 USD, bút toán có thể phản ánh 980 USD tăng ở tài khoản thanh toán/nostro, 975 USD ghi có nghĩa vụ tiền gửi khách hàng và 5 USD ghi nhận thu nhập phí. Nếu 5 USD đã bị ngân hàng trung gian khấu trừ trước khi tiền đến, ngân hàng thụ hưởng có thể chỉ nhận 980 USD và ghi có đủ 980 USD cho khách hàng; phí trung gian phải được truy nguyên ở ngân hàng đã khấu trừ.

Không được suy ra phí của ngân hàng nhận chỉ từ chênh lệch giữa số tiền lệnh và số tiền ghi có. Phải xác định ngân hàng nào thực nhận bao nhiêu và ngân hàng nào ghi nhận khoản thu nào.

### 4.3. Tính lại số dư

Đối với tài khoản tiền gửi thông thường:

\[
\text{Số dư sổ cái sau giao dịch}
= \text{Số dư sổ cái trước giao dịch}
+ \text{Tổng ghi có}
- \text{Tổng ghi nợ}
\]

Số dư khả dụng có thể được tính theo quy tắc sản phẩm, thường xét thêm khoản phong tỏa, giữ chỗ, hạn chế giao dịch và hạn mức thấu chi được phép. Vì vậy, cần kiểm tra riêng:

- Số dư sổ cái trước và sau từng bút toán.
- Số dư khả dụng trước và sau khi giữ chỗ, hạch toán hoặc giải tỏa.
- Khoản phí có bị thu hai lần hay không.
- Bút toán chuyển tiền và bút toán phí có cùng liên kết giao dịch hay không.
- Ngày hạch toán và ngày giá trị có đúng quy tắc sản phẩm hay không.

Một thông báo “đã trừ tiền” có thể phản ánh khoản giữ chỗ hoặc bút toán đã hạch toán. Hai trường hợp có tác động khác nhau đến số dư sổ cái và cách xử lý khi giao dịch thất bại. Phải đọc trạng thái và loại bút toán trước khi yêu cầu ghi nợ lại hoặc hoàn tiền.

## 5. Phân biệt gửi lại một lệnh với hai lệnh chuyển tiền hợp lệ

Đây là điểm dễ gây nhầm lẫn khi khách hàng bấm gửi lại do ứng dụng quay lâu, mất kết nối hoặc không nhận được thông báo. Cần phân biệt hai tình huống:

**Gửi lại cùng một yêu cầu:** khách hàng hoặc kênh giao dịch gửi lại yêu cầu do chưa nhận được phản hồi. Nếu đây là cùng một lệnh nghiệp vụ, hệ thống phải nhận diện bằng mã yêu cầu duy nhất/idempotency key hoặc cơ chế tương đương. Việc gửi lại chỉ trả về kết quả của lệnh gốc hoặc tiếp tục xử lý lệnh đó; không tạo thêm một khoản ghi nợ và một lệnh thanh toán mới.

**Tạo hai lệnh hợp lệ:** khách hàng chủ động xác nhận hai lệnh riêng biệt, mỗi lệnh có mã giao dịch, nội dung và sự chấp thuận riêng. Nếu cả hai lệnh đáp ứng điều kiện số dư, hạn mức và phê duyệt, mỗi lệnh có thể làm giảm số dư tài khoản nguồn một lần. Hai khoản ghi nợ trong trường hợp này không phải giao dịch trùng chỉ vì cùng người nhận và cùng số tiền.

| Dấu hiệu | Gửi lại cùng yêu cầu | Hai lệnh hợp lệ |
|---|---|---|
| Định danh nghiệp vụ | Cùng mã yêu cầu/lệnh gốc | Hai mã lệnh riêng |
| Xác nhận của khách hàng | Một lần xác nhận nghiệp vụ; lần gửi lại chỉ lặp yêu cầu | Hai lần xác nhận hoặc hai chỉ thị độc lập theo quy tắc kênh |
| Bút toán ghi nợ | Chỉ một lần cho lệnh gốc | Mỗi lệnh có một lần ghi nợ |
| Lệnh thanh toán đầu ra | Một lệnh nghiệp vụ; có thể có nhiều lần truyền kỹ thuật | Hai lệnh nghiệp vụ riêng |
| Cách xử lý | Truy vấn trạng thái lệnh gốc, không ghi nợ lại | Kiểm tra riêng từng lệnh và tính hợp lệ của cả hai |

Khi nghi ngờ bị trừ tiền hai lần, hãy đối chiếu mã lệnh, mã yêu cầu, dấu thời gian, thông tin xác nhận, bút toán và thông điệp gửi đi. Hai dòng sao kê giống số tiền và người nhận chưa đủ để kết luận là trùng. Ngược lại, hai lần truyền thông điệp kỹ thuật cũng không đủ để kết luận có hai lệnh hợp lệ.

Nếu kết quả của lần gửi đầu chưa rõ, không phát lệnh mới chỉ để “thử lại”. Trước tiên truy vấn theo mã giao dịch gốc và đối chiếu với sổ cái, hàng đợi thanh toán, phản hồi của hệ thống thanh toán và xác nhận từ ngân hàng nhận. Chỉ tạo lệnh mới sau khi đã xác định lệnh trước không còn khả năng được thực hiện và quy trình nghiệp vụ cho phép.

## 6. Xử lý giao dịch chưa rõ kết quả và đối soát

Giao dịch chưa rõ kết quả xảy ra khi ngân hàng gửi đã phát lệnh nhưng chưa nhận được phản hồi cuối cùng, kết nối bị gián đoạn hoặc trạng thái giữa các hệ thống chưa đồng bộ. Trạng thái kỹ thuật “timeout” không chứng minh giao dịch thất bại; lệnh có thể đã được ngân hàng nhận xử lý dù phản hồi không quay về ngân hàng gửi.

Quy trình xử lý cần giữ nguyên định danh giao dịch gốc:

1. **Đóng băng việc gửi lại theo cách tạo lệnh mới:** kênh giao dịch truy vấn trạng thái bằng mã lệnh/mã yêu cầu gốc. Nếu khách hàng thao tác lại, hệ thống phải nhận diện yêu cầu trùng theo cơ chế đã thiết kế.
2. **Kiểm tra sổ cái và giữ chỗ:** xác định tài khoản nguồn đã bị ghi nợ, chỉ bị giữ chỗ hay chưa có tác động số dư. Kiểm tra tài khoản đối ứng và trạng thái giải tỏa.
3. **Kiểm tra hàng đợi và thông điệp thanh toán:** xác định lệnh đã được phát, được hệ thống thanh toán tiếp nhận, bị từ chối hay đang chờ. Đối chiếu mã tham chiếu, số tiền, đồng tiền và ngày giá trị.
4. **Tra soát ngân hàng nhận hoặc ngân hàng trung gian:** dùng tham chiếu liên ngân hàng; với chuyển tiền quốc tế, sử dụng mã tham chiếu phù hợp của tuyến thanh toán, chẳng hạn UETR khi giao dịch hỗ trợ SWIFT gpi.
5. **Đối chiếu sao kê và báo cáo settlement:** ghép lệnh với dòng tiền thực tế. Nếu chưa ghép được, đưa khoản chênh vào trạng thái/tài khoản chờ xử lý theo quy định, có chủ sở hữu và thời hạn tra soát.
6. **Chốt trạng thái và hạch toán:** chỉ ghi có, hoàn trả, đảo hoặc giải tỏa khi đã có căn cứ. Mọi bút toán điều chỉnh phải liên kết giao dịch gốc và lưu lý do, người/đơn vị phê duyệt.

Đối soát phải kiểm tra cả số lượng giao dịch và tổng giá trị theo từng đồng tiền, trạng thái và ngày giá trị. Chỉ so tổng tiền có thể che khuất một giao dịch thiếu và một giao dịch thừa có cùng giá trị. Ngược lại, chỉ so mã giao dịch có thể bỏ sót sai lệch tổng tiền do phí, quy đổi hoặc làm tròn.

Một khoản chênh lệch chưa xác định không được tự động ghi nhận thành phí hoặc xóa khỏi danh sách chờ. Cần giữ nguyên số tiền, đồng tiền, tham chiếu, thời điểm phát sinh, trạng thái hiện tại, bằng chứng đã nhận và bước xử lý tiếp theo. Nếu quá thời hạn xử lý, thực hiện escalations/tra soát theo quy định nghiệp vụ và thỏa thuận với đối tác.

## 7. Yêu cầu khi xử lý tải cao

Trong giờ cao điểm, số lượng lệnh tăng có thể làm phản hồi chậm, thông điệp bị gửi lại hoặc trạng thái giữa kênh giao dịch, core banking và hệ thống thanh toán cập nhật lệch thời điểm. Yêu cầu nghiệp vụ cần bảo đảm đồng thời ba điểm:

- **Độ trễ có ngưỡng đo được:** xác định thời gian phản hồi cho khách hàng, thời gian ghi nhận lệnh, thời gian cập nhật số dư và thời gian hoàn tất/đối soát theo từng kênh. Theo dõi các phân vị độ trễ như p95/p99 và tỷ lệ giao dịch ở trạng thái chờ; ngưỡng cụ thể phải theo SLA và năng lực đã cam kết của sản phẩm.
- **Số dư chính xác:** hai lệnh hợp lệ cạnh tranh trên cùng tài khoản không được cùng sử dụng một phần số dư vượt quá số dư khả dụng/hạn mức. Một yêu cầu bị gửi lại không được tạo thêm bút toán ghi nợ. Việc giữ chỗ, ghi sổ và giải tỏa phải nhất quán để khách hàng không bị trừ tiền hai lần hoặc sử dụng cùng một khoản tiền hai lần.
- **Kết quả chưa rõ phải truy vết được:** timeout phải giữ trạng thái chờ xác minh thay vì tự kết luận thất bại. Có thể truy vấn lại bằng mã lệnh gốc, đối chiếu bút toán và thông điệp thanh toán, rồi mới quyết định hoàn tất, từ chối hoặc hoàn trả.

Khi hai lệnh riêng cùng yêu cầu chuyển tiền từ một tài khoản, hệ thống phải kiểm tra số dư khả dụng và hạn mức tại thời điểm chấp nhận/ghi nợ theo cơ chế kiểm soát đồng thời của ngân hàng. Không được chỉ kiểm tra số dư ở màn hình trước khi khách hàng xác nhận, vì một giao dịch khác có thể đã sử dụng số dư đó.

Chỉ tiêu tải cao cần được nghiệm thu bằng dữ liệu đo được: độ trễ theo từng bước, tỷ lệ timeout, số giao dịch chờ, số trường hợp gửi lại, số bút toán trùng, số dư âm ngoài hạn mức, và số khoản chênh chưa đối soát. Không đặt một con số độ trễ chung cho mọi sản phẩm; phải ghi rõ điểm bắt đầu, điểm kết thúc, tải thử, phân vị và ngưỡng theo SLA được phê duyệt.

## 8. Ví dụ truy tìm nguyên nhân

Khách hàng cho biết đã chuyển 1.000 USD nhưng người thụ hưởng chỉ nhận 975 USD. Hồ sơ ban đầu có mã lệnh, biên nhận 1.000 USD, sao kê tài khoản nguồn và thông báo ghi có 975 USD.

| Bằng chứng cần kiểm tra | Kết quả giả định trong hồ sơ | Ý nghĩa |
|---|---|---|
| Lệnh đã xác nhận | 1.000 USD; lựa chọn phí BEN | Người thụ hưởng chịu các khoản phí được phép khấu trừ |
| Bút toán tài khoản nguồn | Ghi nợ 1.000 USD; không có phí gửi thu riêng | Số tiền tài khoản nguồn giảm đúng bằng khoản chuyển |
| Thông điệp ngân hàng gửi | Phát 1.000 USD, có mã tham chiếu liên kết lệnh | Ngân hàng gửi đã phát đúng số tiền lệnh |
| Xác nhận ngân hàng trung gian | Khấu trừ 20 USD phí xử lý, chuyển tiếp 980 USD | Xác định được khoản giảm đầu tiên |
| Báo có ngân hàng thụ hưởng | Nhận 980 USD; thu phí nhận 5 USD | Ngân hàng nhận có căn cứ thu 5 USD |
| Bút toán tài khoản thụ hưởng | Ghi có 975 USD | Khớp số tiền ròng sau hai khoản phí |

Phép đối chiếu:

\[
1.000 - 20 - 5 = 975\ \text{USD}
\]

Trong tình huống giả định này, chênh lệch 25 USD được giải thích bằng hai khoản phí có chứng từ và phù hợp lựa chọn BEN. Nếu hồ sơ không có xác nhận khấu trừ 20 USD, không được mặc nhiên chấp nhận phần chênh đó; cần tra soát ngân hàng trung gian. Nếu lựa chọn phí là OUR và điều khoản sản phẩm quy định ngân hàng gửi chịu khoản phí tương ứng, cần kiểm tra nghĩa vụ hoàn bù cho người thụ hưởng.

## 9. Tiêu chí nghiệm thu nghiệp vụ

Một chức năng chuyển tiền và tra soát chênh lệch số tiền có thể được nghiệm thu khi đáp ứng các điều kiện sau:

1. **Hiển thị và lưu đúng các loại số tiền:** lệnh, số tiền ghi nợ, phí người gửi, số tiền thanh toán, số tiền thực nhận và số tiền ghi có có nhãn, đồng tiền và nguồn dữ liệu rõ ràng. Không hiển thị các đại lượng khác đồng tiền như thể có thể so sánh trực tiếp.
2. **Tính đúng số tiền ròng:** với giao dịch cùng đồng tiền, số tiền ghi có bằng số tiền thanh toán sau các khoản phí/khấu trừ được phép. Với giao dịch ngoại tệ, số tiền ghi có tái tính được từ số tiền gốc, tỷ giá, phí và quy tắc làm tròn đã áp dụng.
3. **Thu phí đúng điều kiện:** lựa chọn phí đã xác nhận được lưu cùng lệnh; từng khoản phí có bên chịu, bên thu, căn cứ, đồng tiền và bút toán. Không có khoản phí không xác định được nguồn gốc.
4. **Bút toán cân bằng và số dư chính xác:** tổng Nợ bằng tổng Có; biến động số dư sổ cái và số dư khả dụng đúng theo trạng thái giữ chỗ, hạch toán, giải tỏa, ghi có và hoàn trả. Không có ghi nợ hoặc ghi có lặp do gửi lại cùng yêu cầu.
5. **Phân biệt đúng lệnh trùng và lệnh riêng:** gửi lại cùng mã yêu cầu không tạo thêm giao dịch/bút toán; hai lệnh độc lập đã được khách hàng xác nhận có hai định danh và được kiểm tra số dư, hạn mức, phê duyệt riêng.
6. **Xử lý được kết quả chưa rõ:** timeout không tự biến thành thất bại hoặc thành công; có thể truy vấn bằng mã lệnh gốc, đối chiếu với hệ thống thanh toán và ngân hàng nhận, đồng thời giữ trạng thái chờ cho đến khi có bằng chứng kết luận.
7. **Đối soát đầy đủ:** đối chiếu được theo mã tham chiếu, số tiền, đồng tiền, ngày giá trị, trạng thái và tổng giá trị; khoản không khớp có trạng thái, nguyên nhân tạm thời, người/đơn vị xử lý và thời hạn tra soát.
8. **Có dấu vết điều chỉnh:** mọi khoản hoàn phí, ghi có bổ sung, đảo bút toán hoặc hoàn trả đều liên kết giao dịch gốc, có lý do và phê duyệt theo thẩm quyền; không sửa/xóa lịch sử bút toán đã ghi sổ.
9. **Đáp ứng tải theo SLA:** đo được độ trễ phản hồi và cập nhật số dư theo phân vị đã thống nhất; dưới tải kiểm thử không phát sinh ghi nợ trùng, mất giao dịch, sử dụng vượt số dư/hạn mức hoặc chênh lệch không thể đối soát.

## 10. Kết luận một hồ sơ tra soát

Kết luận tra soát cần trả lời rõ bốn câu hỏi: số tiền nào đã được khách hàng chỉ thị; tài khoản nguồn thực tế bị ghi nợ bao nhiêu; các ngân hàng đã nhận, khấu trừ và chuyển tiếp bao nhiêu; tài khoản thụ hưởng cuối cùng được ghi có bao nhiêu. Mỗi khoản chênh phải được giải thích bằng điều kiện phí, tỷ giá, quy tắc làm tròn, thanh toán từng phần, hoàn trả hoặc một sai lệch đã được xác nhận.

Hồ sơ chỉ được đóng khi số tiền cuối cùng khớp quy tắc sản phẩm và toàn bộ bút toán/biến động số dư đã được đối chiếu. Nếu chưa xác định được kết quả, phải giữ trạng thái chờ tra soát và chỉ rõ bằng chứng còn thiếu, bên cần phản hồi và thời hạn xử lý. Cách làm này bảo vệ số dư khách hàng, tránh ghi nợ lặp và giúp ngân hàng chứng minh được vì sao số tiền người nhận khác số tiền người gửi đã chỉ thị.
