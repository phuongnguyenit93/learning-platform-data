# Miễn giảm phí, ưu đãi và thời hạn hưởng ưu đãi

Phí ngân hàng là khoản tiền khách hàng phải trả khi sử dụng một sản phẩm hoặc dịch vụ theo biểu phí, hợp đồng và điều kiện đã công bố. Miễn phí, giảm phí hoặc ưu đãi có thể làm thay đổi số tiền phải thu, nhưng không tự động thay đổi số tiền gốc của giao dịch, hạn mức tài khoản hay quyền phê duyệt. Khi phân tích một trường hợp thu phí, cần xác định đúng khách hàng, sản phẩm, dịch vụ, thời điểm phát sinh, phiên bản biểu phí, điều kiện ưu đãi và chứng từ hạch toán.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Sản phẩm và biểu phí**. Nội dung tập trung vào quy tắc miễn giảm phí, chương trình ưu đãi và thời hạn hưởng; cách tính số phí khách hàng thực trả; ảnh hưởng đến số dư; xử lý giao dịch gửi lại, giao dịch độc lập, hủy/hoàn trả; quyền phê duyệt ngoại lệ và đối soát phí. Các mức phí, thuế, thời hạn và điều kiện nêu trong ví dụ chỉ để minh họa cách xác định quy tắc; khi áp dụng phải dùng biểu phí, hợp đồng, chương trình đã được phê duyệt và quy định hiện hành của ngân hàng.

## 1. Phân biệt các thành phần của một khoản phí

Một khoản thu cần được phân tích thành các thành phần riêng. Không nên chỉ nhìn số tiền bị trừ trên sao kê rồi kết luận đó là phí chuyển tiền, phí gói tài khoản hay một khoản phạt.

| Thành phần | Ý nghĩa nghiệp vụ | Bằng chứng cần kiểm tra |
|---|---|---|
| Sản phẩm/dịch vụ | Dịch vụ làm phát sinh khoản phí, như chuyển tiền, quản lý tài khoản, phát hành thẻ, thông báo, giải ngân hoặc trả nợ trước hạn | Hợp đồng, điều kiện sản phẩm, mã dịch vụ |
| Đối tượng chịu phí | Khách hàng cá nhân, doanh nghiệp, tài khoản, thẻ hoặc bên có nghĩa vụ trả phí | CIF, mã tài khoản/thẻ, hồ sơ khách hàng, điều khoản hợp đồng |
| Căn cứ tính phí | Số tiền giao dịch, số lượng giao dịch, kỳ duy trì, loại dịch vụ hoặc sự kiện nghiệp vụ | Biểu phí và dữ liệu giao dịch |
| Mức phí | Mức cố định, tỷ lệ phần trăm, mức tối thiểu/tối đa, mức bậc thang hoặc mức theo gói | Phiên bản biểu phí có hiệu lực tại thời điểm áp dụng |
| Ưu đãi | Miễn toàn bộ, giảm một phần, hoàn phí sau giao dịch hoặc miễn trong một số điều kiện | Thể lệ chương trình, mã ưu đãi, danh sách đủ điều kiện và phê duyệt |
| Thời hạn | Khoảng thời gian chương trình có hiệu lực hoặc thời gian khách hàng được hưởng quyền lợi | Ngày bắt đầu/kết thúc, múi giờ, sự kiện xác định thời điểm hưởng |
| Thuế và khoản thu khác | Thuế hoặc khoản thu phải cộng/trừ theo quy định và cách công bố giá | Quy tắc thuế, hóa đơn/chứng từ và cách thể hiện giá đã gồm hay chưa gồm thuế |
| Bút toán | Cách ghi nhận khoản phí phải thu, đã thu, được giảm hoặc hoàn lại | Mã giao dịch, mã bút toán, tài khoản kế toán đối ứng |

Cần phân biệt **miễn phí**, **giảm phí** và **hoàn phí**:

- **Miễn phí**: khách hàng không phải trả toàn bộ khoản phí đủ điều kiện. Phần phí được miễn cần có căn cứ và được ghi nhận theo chính sách kế toán, thuế của ngân hàng.
- **Giảm phí**: khách hàng trả một phần phí; phần giảm phải được tính theo tỷ lệ hoặc số tiền cụ thể, có giới hạn nếu chương trình quy định.
- **Hoàn phí**: ngân hàng thu phí trước hoặc thu theo biểu phí, sau đó trả lại toàn bộ/một phần khi điều kiện hoàn phí được đáp ứng. Hoàn phí có thể phát sinh sau giao dịch và cần liên kết với khoản thu ban đầu.

Một khoản phí cũng cần được phân biệt với lãi, tiền gốc, tiền phạt và khoản bồi hoàn. Ví dụ, lãi vay là giá của việc sử dụng vốn theo dư nợ và kỳ tính lãi; phí trả nợ trước hạn là khoản thu theo điều khoản sản phẩm; số tiền gốc trả nợ làm giảm dư nợ. Không gộp các thành phần này thành một khoản chung nếu chứng từ và quy tắc sản phẩm yêu cầu theo dõi riêng.

## 2. Xác định biểu phí áp dụng

Trước khi tính ưu đãi, cần xác định đúng mức phí gốc mà khách hàng phải chịu nếu không có ưu đãi. Biểu phí thường được phân theo sản phẩm, phân khúc khách hàng, loại tài khoản, kênh giao dịch, loại tiền, ngân hàng nhận, địa bàn hoặc gói dịch vụ.

| Yếu tố | Câu hỏi cần xác định |
|---|---|
| Sản phẩm | Phí thuộc tài khoản thanh toán, thẻ, tiền gửi, tín dụng hay dịch vụ thanh toán nào? |
| Phân khúc khách hàng | Biểu phí nào áp dụng cho cá nhân, doanh nghiệp, khách hàng ưu tiên hoặc nhóm được thỏa thuận riêng? |
| Kênh | Giao dịch tại quầy, ATM, Internet Banking, Mobile Banking, API doanh nghiệp hay kênh đối tác có mức phí khác nhau không? |
| Loại giao dịch | Chuyển tiền nội bộ, liên ngân hàng, nhanh, thường, quốc tế, phát hành thẻ, sao kê hay dịch vụ khác? |
| Loại tiền và địa bàn | Có quy tắc riêng cho VND, ngoại tệ, chuyển tiền trong nước hoặc quốc tế không? |
| Cách tính | Thu cố định, theo tỷ lệ, theo bậc, theo số lượng hay theo kỳ? |
| Ngưỡng | Có mức tối thiểu, tối đa, ngưỡng miễn phí hoặc số lượng giao dịch được bao gồm không? |
| Hiệu lực | Phiên bản biểu phí nào có hiệu lực tại thời điểm phát sinh sự kiện tính phí? |
| Thuế | Mức hiển thị đã bao gồm thuế hay thuế được tính riêng theo quy định? |

Biểu phí cần có ngày hiệu lực, phạm vi áp dụng và quy tắc chuyển tiếp. Khi biểu phí mới có hiệu lực, giao dịch đã phát sinh trước đó phải được xử lý theo điều khoản và thời điểm áp dụng đã công bố. Không được lấy mức phí hiện tại để tính lại một giao dịch lịch sử nếu hợp đồng hoặc chính sách không cho phép hồi tố.

### Các cách tính phổ biến

| Cách tính | Quy tắc | Ví dụ minh họa |
|---|---|---|
| Cố định | Mỗi sự kiện đủ điều kiện thu một số tiền cố định | Phí phát hành lại thẻ là 50.000 VND/lần |
| Theo tỷ lệ | Phí bằng giá trị tính phí nhân tỷ lệ | Chuyển 10.000.000 VND, phí 0,1% là 10.000 VND trước khi xét ngưỡng |
| Có mức tối thiểu/tối đa | Tính theo tỷ lệ rồi áp dụng sàn và trần | 0,1% số tiền chuyển, tối thiểu 5.000 VND, tối đa 30.000 VND |
| Theo bậc | Mức phí phụ thuộc khoảng giá trị hoặc số lượng | Giao dịch đến ngưỡng A áp dụng mức 1; phần hoặc nhóm vượt ngưỡng áp dụng mức 2 theo quy tắc công bố |
| Theo gói | Thu phí định kỳ để bao gồm một số dịch vụ/giao dịch | Gói tài khoản bao gồm 10 giao dịch chuyển tiền đủ điều kiện mỗi tháng |
| Theo kỳ duy trì | Thu theo tháng, quý, năm hoặc kỳ hợp đồng | Phí quản lý dịch vụ thu đầu mỗi tháng |
| Theo sự kiện tín dụng | Thu khi giải ngân, phát hành bảo lãnh, sửa đổi hồ sơ hoặc trả nợ trước hạn nếu hợp đồng quy định | Phí trả nợ trước hạn tính theo dư nợ gốc trả trước và thời điểm trả |

Với mức tối thiểu/tối đa, cần quy định rõ thứ tự tính. Ví dụ:

**Phí gốc = min(max(giá trị tính phí × tỷ lệ, mức tối thiểu), mức tối đa).**

Nếu giao dịch chuyển 50.000.000 VND, tỷ lệ 0,1%, tối thiểu 5.000 VND và tối đa 30.000 VND thì phí theo tỷ lệ là 50.000 VND, sau khi áp dụng mức tối đa, phí gốc còn 30.000 VND. Thuế, nếu có, được xử lý theo quy định và cách công bố phí của sản phẩm.

Đối với biểu phí bậc thang, phải làm rõ tính phí trên toàn bộ giá trị hay chỉ phần vượt ngưỡng. Hai cách tính có thể tạo ra kết quả khác nhau. Không để tên gọi “lũy tiến” hoặc “theo bậc” thay thế cho công thức và ví dụ tính cụ thể trong điều khoản.

## 3. Điều kiện hưởng miễn giảm và ưu đãi

Một chương trình ưu đãi cần mô tả rõ ai được hưởng, dịch vụ nào được hưởng, điều kiện nào phải đáp ứng, mức quyền lợi tối đa và cách xác định thời điểm. Khách hàng có mã ưu đãi hoặc thuộc nhóm tiếp thị không mặc nhiên được miễn mọi loại phí.

| Nhóm điều kiện | Nội dung cần xác định |
|---|---|
| Đối tượng | CIF, nhóm khách hàng, loại tài khoản, thẻ, doanh nghiệp, nhân viên, khách hàng mới hay khách hàng hiện hữu |
| Trạng thái | Tài khoản phải hoạt động, không bị đóng hoặc hạn chế; khách hàng có cần hoàn tất KYC hay điều kiện sản phẩm khác không |
| Dịch vụ | Loại giao dịch, kênh, ngân hàng nhận, loại tiền và phạm vi phí được ưu đãi |
| Giá trị/số lượng | Giá trị tối thiểu, số giao dịch miễn phí, tổng giá trị tối đa hoặc số tiền giảm tối đa |
| Hành vi | Đăng ký gói, duy trì số dư, nhận lương, chi tiêu thẻ, thanh toán hóa đơn hoặc điều kiện khác |
| Thời gian | Thời điểm đăng ký, thời gian kích hoạt, thời gian giao dịch và ngày kết thúc quyền lợi |
| Giới hạn sử dụng | Một lần/CIF, một lần/tài khoản, một lần/thẻ, mỗi tháng hoặc mỗi chương trình |
| Kết hợp ưu đãi | Có được cộng với gói tài khoản, giá ưu tiên, ưu đãi đối tác hoặc mã khác không |
| Loại trừ | Giao dịch nội bộ, giao dịch hoàn trả, giao dịch bị hủy, giao dịch qua kênh không áp dụng hoặc phí đã được miễn theo hợp đồng khác |

Điều kiện phải có thể kiểm tra từ dữ liệu ngân hàng. Nếu ưu đãi yêu cầu khách hàng duy trì số dư bình quân, cần xác định số dư được tính theo ngày nào, loại tài khoản nào, cách xử lý ngày nghỉ và khoản tiền bị phong tỏa. Nếu ưu đãi dành cho khách hàng nhận lương, cần xác định khoản tiền nào được coi là lương hợp lệ và kỳ đánh giá.

### Phân biệt ưu đãi tự động và ưu đãi cần đăng ký

- **Tự động**: khách hàng được gắn quyền lợi khi đáp ứng tiêu chí của chương trình, ví dụ thuộc phân khúc hoặc mở tài khoản trong chiến dịch.
- **Cần đăng ký/kích hoạt**: khách hàng phải đồng ý điều khoản, nhập mã, đăng ký gói hoặc hoàn thành một hành động trước thời điểm quy định.
- **Theo phê duyệt riêng**: miễn/giảm được cấp theo thẩm quyền, ví dụ hỗ trợ khách hàng doanh nghiệp hoặc xử lý khiếu nại. Cần lưu lý do, phạm vi, thời hạn và người duyệt.
- **Hoàn phí có điều kiện**: phí được thu trước, sau đó hoàn khi khách hàng đáp ứng điều kiện trong kỳ đánh giá.

Không được áp dụng hồi tố quyền lợi cần đăng ký nếu thể lệ quy định phải kích hoạt trước giao dịch. Nếu ngân hàng có chính sách hỗ trợ ngoại lệ, cần ghi nhận đó là một quyết định miễn/giảm riêng với căn cứ và thẩm quyền, không sửa thời điểm đăng ký của khách hàng.

## 4. Thời hạn hưởng ưu đãi

Thời hạn là một phần của điều kiện quyền lợi, không chỉ là ngày bắt đầu và ngày kết thúc hiển thị trong tài liệu tiếp thị. Cần xác định sự kiện nào quyết định giao dịch được hưởng ưu đãi.

| Mốc thời gian | Ý nghĩa | Câu hỏi cần làm rõ |
|---|---|---|
| Thời gian đăng ký | Khoảng thời gian khách hàng có thể tham gia chương trình | Đăng ký trước hay sau khi mở tài khoản; thời điểm nào ghi nhận đăng ký thành công? |
| Thời điểm kích hoạt | Khi quyền lợi bắt đầu gắn vào khách hàng/tài khoản | Kích hoạt ngay, sau khi xác minh, sau khi đạt điều kiện hay đầu kỳ kế tiếp? |
| Thời gian hưởng | Khoảng thời gian giao dịch được tính ưu đãi | Tính theo ngày lịch, tháng, kỳ sao kê hay thời hạn riêng của từng khách hàng? |
| Mốc ghi nhận giao dịch | Sự kiện dùng để xác định giao dịch nằm trong thời gian ưu đãi | Dựa vào lúc tạo lệnh, ngân hàng tiếp nhận, ghi sổ, quyết toán hay hoàn tất? |
| Thời điểm kết thúc | Khi quyền lợi ngừng áp dụng | Hết ngày theo múi giờ nào; giao dịch đang chờ có được bảo lưu không? |
| Kỳ đối soát/hoàn phí | Thời điểm kiểm tra điều kiện và trả quyền lợi | Hoàn theo ngày, tháng hay sau khi đối tác xác nhận giao dịch? |

Ví dụ, chương trình ghi “áp dụng đến hết ngày 30/06” nhưng không nói rõ mốc ghi nhận. Một lệnh được khách hàng tạo lúc 23:58 ngày 30/06, ngân hàng tiếp nhận lúc 23:59 nhưng ghi sổ ngày 01/07. Ngân hàng phải áp dụng tiêu chí thời điểm đã được thể lệ công bố. Nếu dùng thời điểm tiếp nhận, cần lưu dấu thời gian tiếp nhận đáng tin cậy; nếu dùng ngày ghi sổ, phải thông báo rõ khả năng giao dịch được tính vào kỳ sau.

Đối với giao dịch liên ngân hàng, thời điểm khách hàng gửi lệnh, thời điểm ngân hàng tiếp nhận, thời điểm ghi Nợ và thời điểm hệ thống thanh toán quyết toán có thể khác nhau. Không được mặc nhiên dùng thời điểm quyết toán của đối tác để xác định ưu đãi nếu thể lệ đã quy định mốc khác. Giao dịch ở trạng thái chưa rõ kết quả phải được xử lý theo quy tắc bảo lưu, xác minh và hoàn phí đã công bố.

Thời hạn cũng phải xác định múi giờ và cách xử lý cuối ngày. Với chương trình toàn quốc, cần thống nhất múi giờ dùng để đánh giá thời điểm. Nếu chương trình tính theo tháng, cần làm rõ tháng lịch hay chu kỳ sao kê riêng của khách hàng; kỳ đầu/cuối không đủ tháng có được tính đủ quyền lợi hay tính theo tỷ lệ.

## 5. Cách tính số phí khách hàng thực trả

Quy trình tính phí nên theo thứ tự nghiệp vụ nhất quán:

1. Xác định giao dịch có thuộc loại dịch vụ chịu phí không.
2. Chọn biểu phí đúng với khách hàng, sản phẩm, kênh, loại tiền và thời điểm áp dụng.
3. Xác định giá trị tính phí và cách tính: cố định, tỷ lệ, bậc thang, tối thiểu/tối đa hoặc theo gói.
4. Kiểm tra khách hàng có quyền miễn/giảm/hoàn phí còn hiệu lực không.
5. Kiểm tra hạn mức ưu đãi: số lần, số tiền tối đa, giá trị giao dịch tối thiểu và điều kiện khác.
6. Tính khoản giảm hoặc miễn theo đúng thứ tự và giới hạn của thể lệ.
7. Tính thuế và các khoản liên quan theo quy định, đồng thời xác định giá công bố đã gồm thuế hay chưa.
8. Làm tròn theo quy tắc của biểu phí và loại tiền.
9. Thông báo số tiền phí, số tiền giao dịch và tổng tiền tài khoản phải chịu trước khi khách hàng xác nhận, nếu quy trình yêu cầu.
10. Ghi nhận mã phí, mã ưu đãi và căn cứ tính vào hồ sơ giao dịch để tra soát.

### Ví dụ: giảm một phần phí chuyển tiền

Giả sử biểu phí minh họa quy định chuyển tiền có mức 0,1%, tối thiểu 5.000 VND và tối đa 30.000 VND. Chương trình dành cho khách hàng đủ điều kiện giảm 50% phí, tối đa giảm 10.000 VND. Các số phí trong ví dụ được giả định đã bao gồm mọi khoản thu áp dụng để dễ theo dõi.

Khách hàng chuyển 50.000.000 VND:

| Bước | Cách tính | Kết quả |
|---|---|---:|
| Phí theo tỷ lệ | 50.000.000 × 0,1% | 50.000 VND |
| Áp dụng mức tối đa | min(50.000, 30.000) | 30.000 VND |
| Mức giảm theo tỷ lệ | 30.000 × 50% | 15.000 VND |
| Áp dụng trần giảm | min(15.000, 10.000) | 10.000 VND |
| Phí khách hàng phải trả | 30.000 − 10.000 | 20.000 VND |
| Tổng tiền tài khoản nguồn chịu | Tiền chuyển + phí phải trả | 50.020.000 VND |

Nếu cùng giao dịch không đủ điều kiện ưu đãi, khách hàng phải trả 30.000 VND phí theo biểu phí. Nếu được miễn toàn bộ phí, số tiền tài khoản nguồn chịu là 50.000.000 VND, giả định không có khoản thu khác.

### Ví dụ: gói miễn một số giao dịch mỗi tháng

Giả sử gói tài khoản bao gồm 10 giao dịch chuyển tiền nội địa đủ điều kiện mỗi tháng; từ giao dịch thứ 11, áp dụng phí 3.000 VND/giao dịch. Khách hàng đã có 9 giao dịch đủ điều kiện được ghi nhận trong tháng.

| Sự kiện | Số thứ tự | Phí áp dụng | Số lượt miễn còn lại |
|---|---:|---:|---:|
| Giao dịch đủ điều kiện tiếp theo | 10 | 0 VND | 0 |
| Giao dịch đủ điều kiện sau đó | 11 | 3.000 VND | 0 |
| Lần gửi lại của giao dịch thứ 11 với cùng mã lệnh | Không tăng số thứ tự | Không thu thêm phí | 0 |
| Một giao dịch mới độc lập tiếp theo | 12 | 3.000 VND | 0 |

Thể lệ phải nói rõ giao dịch nào được tính vào số lượt: lệnh được tiếp nhận, giao dịch đã ghi sổ hay giao dịch hoàn tất. Thông thường, giao dịch bị từ chối trước khi phát sinh dịch vụ hoặc lần gửi lại cùng lệnh không nên tiêu thụ thêm lượt miễn phí. Tuy nhiên, quy tắc chính thức phải được ghi rõ theo sản phẩm. Nếu giao dịch đã ghi sổ rồi được hoàn trả, cần quy định lượt miễn phí có được phục hồi hay không và thời điểm phục hồi.

## 6. Ảnh hưởng của ưu đãi đến số dư và bút toán

Miễn hoặc giảm phí làm thay đổi khoản phí phải thu từ khách hàng. Nó không tự động thay đổi số tiền gốc của lệnh chuyển tiền, dư nợ khoản vay hoặc số tiền gửi. Cần tách riêng tiền gốc, phí gốc, phần giảm/miễn, thuế và tổng số tiền thực thu.

### Ví dụ hạch toán phí chuyển tiền

Giả sử khách hàng chuyển nội bộ 20.000.000 VND. Phí gốc là 5.000 VND và khách hàng được giảm 2.000 VND, nên phí thực trả là 3.000 VND. Bảng dưới minh họa cách nhìn nghiệp vụ; tài khoản kế toán cụ thể và cách ghi nhận khoản giảm phụ thuộc chính sách kế toán của ngân hàng.

| Thành phần | Số tiền (VND) | Tác động |
|---|---:|---|
| Tiền chuyển | 20.000.000 | Ghi Nợ tài khoản nguồn, ghi Có tài khoản thụ hưởng |
| Phí theo biểu phí | 5.000 | Mức phí trước ưu đãi |
| Giảm phí | 2.000 | Khoản ngân hàng miễn/giảm theo chương trình |
| Phí thực thu | 3.000 | Ghi Nợ khách hàng theo chứng từ thu phí |
| Tổng ghi Nợ tài khoản nguồn | 20.003.000 | Tiền chuyển cộng phí thực thu |

Nếu không có ưu đãi, tổng ghi Nợ là 20.005.000 VND. Nếu miễn toàn bộ phí, tổng ghi Nợ là 20.000.000 VND. Sao kê cần thể hiện rõ tiền chuyển và phí hoặc tổng thu cùng phần diễn giải đủ để khách hàng hiểu số tiền đã bị trừ.

Với khoản phí đã thu trước rồi hoàn lại, không xóa giao dịch thu phí ban đầu. Cần có giao dịch hoàn phí riêng liên kết đến mã thu phí gốc, lý do hoàn, số tiền hoàn và thời điểm hạch toán. Khi hoàn một phần, số tiền còn lại phải được tính rõ.

### Tác động đến số dư khả dụng

Nếu phí được thu cùng lúc với giao dịch, số dư khả dụng phải đủ cho tổng số tiền khách hàng chịu, trừ khi hợp đồng hoặc sản phẩm có quy tắc khác được phép.

Ví dụ, tài khoản có 20.002.000 VND khả dụng, lệnh chuyển 20.000.000 VND và phí sau ưu đãi là 3.000 VND. Tổng cần trừ là 20.003.000 VND, nên giao dịch không đủ số dư theo giả định không có thấu chi. Nếu ngân hàng giữ tiền trước, khoản giữ phải bao gồm đúng số tiền gốc và phí dự kiến hoặc phải có quy tắc riêng cho việc thu phí sau. Không được kiểm tra số dư chỉ trên tiền gốc rồi để tài khoản âm do phí.

Khi phí được miễn hoàn toàn, hệ thống không được tạo khoản giữ hoặc bút toán thu phí như trường hợp thu phí thông thường. Nếu miễn phí chỉ áp dụng sau khi khách hàng đáp ứng điều kiện hoàn phí, ngân hàng có thể thu trước theo biểu phí rồi hoàn theo thời hạn và quy trình đã công bố.

### Phí liên quan đến tiền gửi và tín dụng

Đối với tiền gửi, cần phân biệt phí quản lý tài khoản, phí tất toán hoặc dịch vụ đặc thù với lãi tiền gửi và khoản điều chỉnh do rút trước hạn. Lãi tiền gửi được tính theo số dư, lãi suất và kỳ hạn theo hợp đồng; ưu đãi miễn phí dịch vụ không tự động làm thay đổi lãi suất hoặc cách tính lãi.

Đối với khoản vay, cần tách phí thẩm định, phí thu xếp/giải ngân nếu được phép, phí quản lý, phí trả nợ trước hạn và tiền lãi. Nếu ưu đãi giảm phí trả nợ trước hạn, dư nợ gốc vẫn giảm theo số tiền gốc khách hàng thực trả; phần phí được giảm chỉ làm thay đổi tổng khoản thu. Không dùng quyền miễn phí để thay đổi lịch trả nợ, lãi suất hoặc dư nợ nếu không có điều khoản riêng.

## 7. Gửi lại giao dịch, giao dịch độc lập và sử dụng ưu đãi

Quy tắc miễn giảm phải gắn với **một giao dịch nghiệp vụ**, không gắn đơn giản với mỗi lần yêu cầu được gửi đến hệ thống. Nếu khách hàng gửi lại cùng một lệnh do không nhận được phản hồi, ngân hàng không được thu phí lần thứ hai hoặc tiêu thụ thêm lượt ưu đãi cho cùng một giao dịch.

### Cùng một lệnh được gửi lại

Giả sử khách hàng tạo lệnh ORD-2001 chuyển 10.000.000 VND, phí sau ưu đãi là 0 VND. Ngân hàng đã ghi sổ nhưng kênh bị mất phản hồi. Khách hàng gửi lại cùng mã lệnh và khóa chống gửi trùng:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | ORD-2001 | ORD-2001 |
| Khóa chống gửi trùng | IDEM-2001 | IDEM-2001 |
| Mã lần gửi | REQ-01 | REQ-02 |
| Giao dịch lõi | TX-2001 | Trả lại kết quả TX-2001 |
| Bút toán tiền gốc | JRN-2001 | Không tạo bộ mới |
| Bút toán phí | Không thu do được miễn | Không thu thêm |
| Lượt ưu đãi | Một lượt theo quy tắc chương trình | Không tiêu thụ thêm lượt |

Nếu lần đầu đã thu phí, lần gửi lại phải trả về cùng kết quả thu phí của lệnh gốc, không tạo khoản thu mới. Nếu lần đầu đang chưa rõ kết quả, cần tra cứu theo mã lệnh và khóa ban đầu trước khi quyết định trạng thái phí hoặc lượt ưu đãi.

### Hai giao dịch độc lập

Nếu khách hàng tạo ORD-2001 và ORD-2002 như hai chỉ thị độc lập, mỗi lệnh được xác thực riêng và đủ điều kiện, mỗi lệnh được tính phí và quyền lợi riêng theo thể lệ. Nếu chương trình chỉ miễn 10 giao dịch mỗi tháng và khách hàng còn một lượt, lệnh đủ điều kiện đầu tiên có thể dùng lượt đó; lệnh thứ hai phải chịu mức phí sau khi hết lượt, trừ khi chương trình quy định khác.

Không được gộp hai lệnh hợp lệ chỉ vì cùng tài khoản nguồn, cùng người thụ hưởng và cùng số tiền. Ngược lại, không được xem hai lần gửi của cùng một lệnh là hai giao dịch độc lập để thu phí hoặc trừ hai lượt ưu đãi.

### Chống áp dụng ưu đãi trùng

Một khách hàng có thể đồng thời thuộc gói tài khoản, chương trình khách hàng ưu tiên và chiến dịch miễn phí theo kênh. Thể lệ cần quy định thứ tự áp dụng hoặc quy tắc chọn một ưu đãi tốt nhất:

- Nếu ưu đãi được cộng dồn, phải xác định thứ tự tính và giới hạn tổng mức giảm.
- Nếu không cộng dồn, phải xác định ưu đãi nào được ưu tiên và cách xử lý khi khách hàng có nhiều quyền lợi.
- Nếu khách hàng có miễn phí theo hợp đồng riêng, cần xác định hợp đồng đó thay thế hay cộng với ưu đãi chiến dịch.
- Không được áp dụng hai lần cùng một mã ưu đãi cho một giao dịch nếu thể lệ không cho phép.

## 8. Hủy, đảo, hoàn trả và hoàn phí

Kết quả phí phụ thuộc thời điểm hủy và trạng thái của giao dịch gốc.

| Tình huống | Cách xử lý phí cần xác định |
|---|---|
| Lệnh bị từ chối trước khi thực hiện dịch vụ | Thông thường không thu phí giao dịch chưa phát sinh; nếu có phí tra soát riêng phải có căn cứ công bố |
| Lệnh bị hủy trước ghi sổ | Giải tỏa khoản giữ; không ghi thu phí giao dịch nếu điều kiện thu phí chưa phát sinh |
| Lệnh đã ghi sổ, sau đó được hoàn trả | Xác định phí có được hoàn toàn bộ, một phần hay không theo biểu phí và thể lệ; tạo giao dịch hoàn phí liên kết với phí gốc |
| Giao dịch bị đảo do lỗi ngân hàng | Xử lý phí theo chính sách khắc phục lỗi và quy định áp dụng; lưu lý do và phê duyệt nếu cần |
| Khách hàng tự yêu cầu hủy sau khi dịch vụ đã hoàn thành | Áp dụng điều kiện hủy và phí đã công bố; không mặc nhiên hoàn phí |
| Giao dịch bị hoàn trả từ ngân hàng nhận | Xác định phí chuyển đi, phí ngân hàng trung gian và phí hoàn trả thuộc bên nào theo điều khoản; không tự động hoàn tất cả khoản phí |
| Hoàn một phần tiền gốc | Xác định phí tính theo giao dịch ban đầu hay giá trị cuối cùng; xử lý theo biểu phí và thỏa thuận |
| Hoàn phí sau khi hết chương trình | Đánh giá quyền lợi theo giao dịch gốc và thời điểm phát sinh; không từ chối chỉ vì ngày hoàn tiền nằm ngoài thời hạn nếu thể lệ bảo lưu quyền lợi |

Khi hoàn phí, cần có ít nhất mã giao dịch gốc, mã thu phí, lý do, số tiền được hoàn, phần còn giữ lại, thời điểm, người hoặc quy trình phê duyệt và bút toán hoàn. Khách hàng cần được thông báo khoản hoàn là hoàn phí hay hoàn tiền giao dịch để tránh nhầm lẫn.

Nếu giao dịch gốc đang ở trạng thái chưa rõ kết quả, không nên hoàn phí hoặc thu phí lần nữa chỉ dựa trên việc kênh không nhận phản hồi. Cần xác minh giao dịch đã được thực hiện, đã ghi sổ hay đã bị từ chối. Nếu chưa thể xác định, khoản phí và quyền lợi cần được theo dõi theo trạng thái chờ, có thời hạn xử lý và người chịu trách nhiệm.

## 9. Quyền phê duyệt miễn giảm ngoài chương trình

Miễn/giảm phí ngoài biểu phí hoặc ngoài chương trình là một ngoại lệ thương mại và phải có thẩm quyền. Nhân viên không được tự thay đổi mức phí trên giao dịch chỉ vì khách hàng yêu cầu hoặc vì muốn xử lý nhanh một khiếu nại.

| Nội dung phê duyệt | Điều cần ghi nhận |
|---|---|
| Người đề nghị | Đơn vị/nhân viên và lý do đề nghị |
| Khách hàng | CIF, tài khoản, hợp đồng hoặc quan hệ doanh nghiệp liên quan |
| Khoản phí | Mã phí, phí gốc, mức miễn/giảm và phí còn phải trả |
| Phạm vi | Một giao dịch, một tài khoản, một sản phẩm, một kỳ hay toàn bộ quan hệ trong thời hạn cụ thể |
| Căn cứ | Hợp đồng, cam kết thương mại, lỗi dịch vụ, khiếu nại được chấp thuận hoặc chính sách hỗ trợ |
| Thời hạn | Ngày bắt đầu, ngày kết thúc và sự kiện áp dụng |
| Thẩm quyền | Cấp phê duyệt theo giá trị, phân khúc, loại phí và phạm vi miễn giảm |
| Dấu vết | Người duyệt, thời điểm, lý do, phiên bản chính sách và chứng từ liên quan |

Quyền phê duyệt có thể theo cấp giá trị hoặc loại phí. Ví dụ, trưởng đơn vị được miễn phí một giao dịch trong giới hạn được giao; mức miễn cho toàn bộ doanh nghiệp trong một năm cần cấp phê duyệt cao hơn. Ma trận cụ thể phụ thuộc chính sách ngân hàng. Hệ thống cần ngăn người đề nghị tự phê duyệt nếu nguyên tắc kiểm soát yêu cầu phân tách nhiệm vụ.

Ưu đãi đã được phê duyệt cần có phạm vi rõ. Một quyết định miễn phí quản lý tài khoản trong ba tháng không mặc nhiên miễn phí chuyển tiền, phí thẻ hoặc phí trả nợ trước hạn. Khi hết thời hạn, biểu phí mặc định được áp dụng lại theo thông báo và điều khoản đã công bố.

## 10. Đối soát phí và xử lý sai lệch

Đối soát cần nối dữ liệu giao dịch, biểu phí, quyền ưu đãi, bút toán thu/giảm/hoàn và sao kê khách hàng. Mục tiêu là chứng minh mỗi khoản phí được tính đúng, thu đúng một lần, miễn giảm đúng điều kiện và hoàn trả đúng căn cứ.

### Các lớp dữ liệu cần đối chiếu

1. **Giao dịch gốc**: mã lệnh, mã giao dịch, khách hàng, tài khoản, dịch vụ, số tiền, loại tiền, kênh và thời điểm.
2. **Biểu phí**: mã phí, phiên bản, công thức, ngưỡng, ngày hiệu lực và quy tắc thuế.
3. **Quyền ưu đãi**: mã chương trình, khách hàng đủ điều kiện, thời gian hưởng, số lượt/giá trị còn lại và thứ tự áp dụng.
4. **Kết quả tính phí**: phí gốc, số tiền giảm, thuế, phí thực thu và tổng tiền tài khoản chịu.
5. **Bút toán**: khoản ghi Nợ khách hàng, khoản ghi Có doanh thu phí hoặc tài khoản liên quan, khoản giảm/hoàn và tài khoản đối ứng.
6. **Sao kê/thông báo**: nội dung hiển thị cho khách hàng có khớp với kết quả hạch toán không.

### Sai lệch thường gặp

| Sai lệch | Điều cần kiểm tra |
|---|---|
| Thu phí dù khách hàng đủ điều kiện miễn | CIF/tài khoản đã được gắn chương trình chưa; thời hạn và loại dịch vụ có đúng không? |
| Giảm phí sai mức | Công thức, trần giảm, mức tối thiểu/tối đa và thứ tự áp dụng có đúng không? |
| Thu phí hai lần | Có hai mã giao dịch độc lập hay một lệnh bị gửi lại; các mã lần gửi và khóa chống gửi trùng liên kết thế nào? |
| Hai giao dịch độc lập chỉ bị thu một lần | Có gộp nhầm theo tài khoản, người thụ hưởng hoặc số tiền không? |
| Trừ hai lượt ưu đãi cho một lệnh | Lần gửi lại có bị tính thành giao dịch mới không? |
| Hết lượt miễn phí nhưng vẫn miễn | Bộ đếm lượt có được cập nhật nhất quán; các giao dịch đang chờ có chiếm lượt theo thể lệ không? |
| Từ chối hoàn phí không đúng | Giao dịch gốc có được hoàn trả/đảo; quyền hoàn phí có được bảo lưu từ thời điểm giao dịch không? |
| Thu phí theo biểu phí cũ | Ngày hiệu lực và mốc xác định phiên bản biểu phí có đúng không? |
| Bút toán phí không có giao dịch gốc | Có sai liên kết, điều chỉnh thủ công hoặc khoản thu ngoài luồng không? |
| Sao kê khác bút toán | Cách hiển thị gộp/tách phí, ngày hạch toán, loại tiền hoặc dữ liệu đồng bộ có sai không? |

Sai lệch cần được ghi nhận thành trường hợp tra soát có mã, số tiền, loại tiền, mã giao dịch gốc, mã phí, mã ưu đãi, trạng thái, nguyên nhân, người xử lý và thời hạn. Không tự xóa bút toán để làm số liệu khớp; mọi điều chỉnh phải có chứng từ và dấu vết.

### Đối soát cuối ngày

Cuối ngày, ngân hàng cần đối chiếu tổng số phí phải thu theo giao dịch với số phí đã ghi nhận, số phí được miễn/giảm, số hoàn phí và số còn chờ. Với chương trình có hạn mức số lượt hoặc ngân sách, cần đối chiếu bộ đếm sử dụng với các giao dịch đủ điều kiện. Giao dịch chưa rõ kết quả phải nằm trong danh sách chờ, không tự động coi là giao dịch thành công để tiêu thụ ưu đãi hoặc là giao dịch thất bại để trả lại lượt.

Nếu hệ thống thanh toán bên ngoài xác nhận muộn, cần lưu thời điểm giao dịch gốc và áp dụng quy tắc thời gian của chương trình. Khi kết quả cuối cùng được xác định, cập nhật đúng giao dịch và điều chỉnh phí/lượt ưu đãi bằng chứng từ liên kết. Không tạo một giao dịch phí mới không có quan hệ với lệnh ban đầu.

## 11. Yêu cầu khi tải giao dịch cao

Trong thời điểm tải cao, nhiều giao dịch có thể cùng kiểm tra một quyền ưu đãi hoặc số lượt miễn phí còn lại. Nếu kiểm tra và cập nhật bộ đếm không nhất quán, ngân hàng có thể cấp quá số lượt, thu phí sai hoặc ghi nhận quyền lợi không đồng nhất giữa các kênh.

Các yêu cầu nghiệp vụ cần được xác định:

- Một lệnh nghiệp vụ chỉ được tính phí và tiêu thụ quyền lợi tối đa một lần, kể cả khi nhiều lần gửi lại đến đồng thời.
- Hai lệnh độc lập phải tiêu thụ hai lượt hoặc hai phần hạn mức ưu đãi riêng nếu đều đủ điều kiện.
- Khi số lượt miễn phí còn một và có hai giao dịch độc lập đến đồng thời, chỉ một giao dịch được dùng lượt cuối cùng theo thứ tự xác định; giao dịch còn lại áp dụng mức phí tiếp theo.
- Phí, khoản giảm và tổng tiền phải thu phải được tính nhất quán trên cùng một phiên bản biểu phí và quyền ưu đãi.
- Nếu giao dịch chưa rõ kết quả, trạng thái giữ chỗ của lượt ưu đãi và phí phải được xác định; không vừa cấp lại lượt vừa để giao dịch gốc có thể hoàn tất và dùng lượt lần nữa.
- Khi dịch vụ phục hồi sau gián đoạn, đối soát phải xác định giao dịch đã thu phí, miễn phí, hoàn phí hay đang chờ; không nhân đôi bút toán hoặc quyền lợi.

Độ trễ cần đo riêng theo từng mốc: thời gian xác định biểu phí, kiểm tra điều kiện ưu đãi, tính phí, phản hồi số tiền cho khách hàng và ghi nhận bút toán. SLA cần quy định ngưỡng P95/P99 theo kênh và tải đỉnh đã thống nhất. Ví dụ minh họa, ngân hàng có thể đặt mục tiêu phản hồi tính phí P95 không quá 1 giây và P99 không quá 3 giây trong tải đỉnh; đây không phải chuẩn chung và phải được chốt theo năng lực, hợp đồng dịch vụ và yêu cầu sản phẩm.

Tính đúng đắn quan trọng hơn việc chỉ đạt thời gian phản hồi. Một kết quả nhanh nhưng áp dụng sai chương trình, cấp vượt lượt miễn phí, thu phí hai lần hoặc làm sai số dư khách hàng là không đạt. Các chỉ tiêu tải phải được kiểm tra cùng độ chính xác phí, số dư, bộ đếm ưu đãi và khả năng đối soát giao dịch chưa rõ kết quả.

## 12. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| FEE-01 | Giao dịch thuộc biểu phí cố định | Thu đúng mức phí theo phiên bản biểu phí có hiệu lực và đúng đối tượng |
| FEE-02 | Phí tính theo tỷ lệ có mức tối thiểu/tối đa | Áp dụng đúng công thức, thứ tự và quy tắc làm tròn |
| FEE-03 | Khách hàng đủ điều kiện miễn toàn bộ phí | Phí thực thu bằng 0; giao dịch gốc vẫn được ghi nhận đúng số tiền |
| FEE-04 | Khách hàng được giảm phí có trần giảm | Tính đúng tỷ lệ giảm và mức tối đa được giảm; hiển thị phí còn phải trả |
| FEE-05 | Khách hàng không đủ điều kiện chương trình | Áp dụng biểu phí mặc định; lưu lý do không hưởng nếu cần tra soát |
| FEE-06 | Giao dịch sát thời điểm bắt đầu/kết thúc ưu đãi | Xác định quyền lợi theo mốc thời gian và múi giờ đã công bố |
| FEE-07 | Giao dịch bị từ chối trước khi phát sinh dịch vụ | Không thu phí giao dịch nếu điều kiện thu phí chưa phát sinh; giải tỏa khoản giữ theo quy tắc |
| FEE-08 | Một lệnh được gửi lại với cùng mã và khóa chống gửi trùng | Không thu phí lần hai, không tiêu thụ thêm lượt ưu đãi; trả lại kết quả của lệnh gốc |
| FEE-09 | Hai lệnh độc lập cùng tài khoản, người thụ hưởng và số tiền | Tính phí/ưu đãi riêng cho từng lệnh theo điều kiện thực tế |
| FEE-10 | Khách hàng đạt ngưỡng số lượt miễn phí | Lượt được sử dụng đúng một lần; giao dịch tiếp theo áp dụng đúng mức phí |
| FEE-11 | Giao dịch gốc được hoàn trả sau khi thu phí | Xử lý hoàn phí theo thể lệ; có chứng từ liên kết với phí và giao dịch gốc |
| FEE-12 | Ưu đãi được cộng với một chương trình khác | Thứ tự cộng dồn, giới hạn và tổng quyền lợi tuân thủ thể lệ |
| FEE-13 | Miễn/giảm phí ngoài chương trình | Có căn cứ, phạm vi, thời hạn và phê duyệt đúng thẩm quyền |
| FEE-14 | Phí và giao dịch cùng được ghi sổ | Tổng ghi Nợ tài khoản khớp tiền gốc cộng phí thực thu và các khoản thu hợp lệ |
| FEE-15 | Đối soát cuối ngày | Giao dịch, biểu phí, ưu đãi, bút toán và sao kê khớp hoặc sai lệch được theo dõi có trách nhiệm |
| FEE-16 | Tải cao với một lượt ưu đãi cuối cùng và nhiều lệnh đồng thời | Chỉ số lệnh được phép dùng lượt cuối cùng theo quy tắc; không cấp vượt hoặc dùng trùng |
| FEE-17 | Giao dịch chưa rõ kết quả sau gián đoạn | Giữ dấu vết phí và quyền lợi theo lệnh gốc; tra cứu trước khi thu lại, hoàn phí hoặc cấp lại lượt |
| FEE-18 | Phiên bản biểu phí thay đổi | Giao dịch lịch sử dùng đúng phiên bản và ngày hiệu lực theo điều khoản; không hồi tố ngoài chính sách |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — giảm phí có giới hạn**

- Phí theo biểu phí sau khi áp dụng mức tối thiểu/tối đa là 30.000 VND.
- Chương trình giảm 50%, tối đa giảm 10.000 VND.
- Kết quả đạt: số tiền giảm là 10.000 VND; khách hàng trả 20.000 VND; chứng từ thể hiện được phí gốc và phần giảm.

**Tình huống 2 — gửi lại cùng lệnh**

- Một lệnh chuyển tiền được ghi sổ, nhưng phản hồi bị mất; khách hàng gửi lại cùng mã lệnh và khóa chống gửi trùng.
- Kết quả đạt: chỉ một bút toán phí và một lần tiêu thụ ưu đãi; lần gửi lại trả về kết quả của lệnh gốc.

**Tình huống 3 — hai lệnh độc lập**

- Khách hàng tạo hai lệnh riêng có xác thực/phê duyệt riêng, cùng tài khoản nguồn, người thụ hưởng và số tiền.
- Kết quả đạt: từng lệnh được tính phí và quyền lợi riêng; không gộp hai lệnh chỉ vì thông tin giống nhau.

**Tình huống 4 — hết lượt miễn phí trong giao dịch đồng thời**

- Khách hàng chỉ còn một lượt miễn phí trong tháng; hai lệnh độc lập đủ điều kiện đến đồng thời.
- Kết quả đạt: một lệnh được dùng lượt cuối theo quy tắc thứ tự; lệnh còn lại chịu phí kế tiếp. Tổng số lượt sử dụng không vượt giới hạn.

**Tình huống 5 — giao dịch chưa rõ kết quả qua ngày hết ưu đãi**

- Lệnh được tiếp nhận trước thời điểm kết thúc chương trình nhưng phản hồi từ hệ thống thanh toán đến sau đó.
- Kết quả đạt: quyền lợi được xác định theo mốc thời gian thể lệ đã công bố; giao dịch được tra cứu theo mã gốc; phí và lượt ưu đãi chỉ được chốt sau khi có kết quả phù hợp, không thu hoặc cấp lại hai lần.

## 13. Checklist rà soát một khoản phí

Khi kiểm tra một khoản phí cụ thể, cần xác nhận:

1. Dịch vụ nào đã phát sinh và khách hàng/tài khoản nào chịu phí?
2. Biểu phí và phiên bản nào áp dụng tại thời điểm quy định?
3. Căn cứ tính phí, mức tối thiểu/tối đa, bậc và quy tắc làm tròn là gì?
4. Khách hàng có thuộc đối tượng ưu đãi; đã đăng ký/kích hoạt đúng hạn chưa?
5. Giao dịch có nằm trong thời hạn hưởng, đúng kênh, loại tiền và loại dịch vụ không?
6. Số lượt hoặc ngân sách ưu đãi còn lại bao nhiêu; giao dịch nào đã sử dụng quyền lợi?
7. Có chương trình khác hoặc thỏa thuận riêng cần xét thứ tự áp dụng không?
8. Phí gốc, phần miễn/giảm, thuế và phí thực thu được tính ra sao?
9. Tổng tiền bị trừ có khớp số tiền gốc cộng phí thực thu và các khoản hợp lệ không?
10. Nếu giao dịch bị gửi lại, hủy, đảo hoặc hoàn trả, phí và lượt ưu đãi được xử lý thế nào?
11. Nếu miễn/giảm ngoài chương trình, ai phê duyệt, theo căn cứ và thời hạn nào?
12. Bút toán, sao kê và kết quả đối soát có liên kết được với giao dịch gốc không?

Một khoản phí được xử lý đúng khi ngân hàng giải thích được **dịch vụ nào phát sinh phí, biểu phí nào được dùng, khách hàng có quyền lợi gì trong thời điểm đó, số tiền thực thu được tính thế nào và bút toán nào chứng minh kết quả**. Quy tắc này giúp bảo vệ số dư khách hàng, thực hiện đúng cam kết ưu đãi và kiểm soát doanh thu phí trong cả giao dịch thông thường lẫn trường hợp tải cao hoặc kết quả chưa rõ.
