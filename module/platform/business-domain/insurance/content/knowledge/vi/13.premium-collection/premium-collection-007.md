# Thu phí bổ sung khi tăng quyền lợi hoặc thêm đối tượng

> **Trọng tâm:** Một khoản tiền nộp thêm chỉ trở thành phí cho phần bảo hiểm tăng thêm khi được gắn đúng yêu cầu thay đổi, đúng kết quả thẩm định và đúng điều kiện hiệu lực. Bài học tập trung vào cách BA bảo hiểm nối ba luồng **thay đổi phạm vi bảo vệ, tính và thu phí, quản lý phiên bản hợp đồng**, không đồng nhất “đã nhận tiền” với “đã được bảo hiểm”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt tăng quyền lợi, thêm người hoặc tài sản được bảo hiểm với đóng phí định kỳ, khôi phục hiệu lực và nộp thêm vào tài khoản hợp đồng.
2. Xác định vai trò bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người thực tế chuyển tiền trong một yêu cầu bổ sung.
3. Lập bảng tính phí bổ sung có căn cứ về biểu phí, thời gian, thẩm định, làm tròn và phân bổ tiền.
4. Đặc tả điều kiện từ yêu cầu thay đổi đến xác nhận sửa đổi có hiệu lực, bao gồm các nhánh thiếu phí, nộp muộn, thay đổi báo phí và từ chối thẩm định.
5. Xử lý hồ sơ bổ sung, thông báo thanh toán lặp và nhiều yêu cầu thay đổi trên cùng hợp đồng mà không thu hoặc kích hoạt hai lần.
6. Bàn giao dữ liệu phiên bản cho giải quyết quyền lợi, giữ đúng phạm vi, khấu trừ và hạn mức tại ngày xảy ra sự kiện.
7. Viết tiêu chí nghiệm thu kiểm chứng đồng thời kết quả nghiệp vụ, số tiền và bằng chứng giải thích cho khách hàng.

## 1. Bối cảnh và phạm vi

Đây là nội dung thuộc **BUSINESS_DOMAIN_INSURANCE**: phân tích nghiệp vụ bảo hiểm xuyên suốt tư vấn, thẩm định, phát hành, thu phí, điều chỉnh, giải quyết quyền lợi và tái tục. Bài không giảng lại kỹ thuật phỏng vấn, mô hình yêu cầu hay công cụ BA cơ bản đã có trong module BUSINESS_ANALYSIS.

**Ranh giới áp dụng:** Các số hợp đồng, con người, sản phẩm, ngày giờ, biểu phí và hạn mức trong tình huống đều là dữ liệu giả lập phục vụ học tập. Chúng không mô tả một sản phẩm đang được chào bán và không phải khuyến nghị mua bảo hiểm. Công thức phân bổ theo ngày chỉ dùng khi quy tắc của sản phẩm và yêu cầu thay đổi cho phép; không coi đó là công thức bắt buộc của thị trường.

## 2. Nhận diện đúng nghiệp vụ trước khi tạo khoản thu

### 2.1. “Bổ sung” đang nói về tiền hay về bảo vệ?

Cùng một câu “khách muốn đóng thêm” có thể dẫn tới các nghiệp vụ hoàn toàn khác nhau:

| Ý định thực tế | Thay đổi nào cần xét? | Khoản thu phải gắn vào đâu? | Không được suy diễn |
|---|---|---|---|
| Tăng số tiền bảo hiểm của một quyền lợi hiện hữu | Mức bảo vệ mới, điều kiện chấp thuận, phần tăng | Yêu cầu tăng quyền lợi và báo phí được chấp nhận | Nộp tiền là tự tăng số tiền bảo hiểm |
| Thêm quyền lợi bổ trợ hoặc mở rộng phạm vi | Sản phẩm bán kèm, điều kiện tham gia, loại trừ, thời gian chờ nếu có | Dòng quyền lợi hoặc phụ lục tương ứng | Mọi điều khoản của sản phẩm chính áp dụng nguyên xi |
| Thêm người được bảo hiểm | Tư cách tham gia, thông tin khai báo, thẩm định của người mới | Người mới, quyền lợi mới, thời gian bảo hiểm của người đó | Người thụ hưởng mới là người được bảo hiểm mới |
| Thêm tài sản hoặc địa điểm được bảo hiểm | Định danh, giá trị, địa chỉ, công năng, rủi ro và giới hạn | Hạng mục tài sản hoặc địa điểm mới | Tài sản có trong danh sách nội bộ là đã được bảo hiểm |
| Đóng phí kỳ tiếp theo | Nghĩa vụ phí đã có theo lịch | Kỳ phí của hợp đồng hiện hữu | Đó là yêu cầu mở rộng bảo vệ |
| Khôi phục hiệu lực | Điều kiện khôi phục và trách nhiệm trong thời gian gián đoạn | Yêu cầu khôi phục theo quy tắc riêng | Đây chỉ là tăng quyền lợi thông thường |
| Nộp thêm vào tài khoản của sản phẩm liên kết đầu tư | Cơ chế phí đóng thêm, khấu trừ, đầu tư theo điều khoản | Tài khoản và loại phí tương ứng | Tiền nộp thêm luôn mua thêm quyền lợi rủi ro |

Trong bài này, **phí bổ sung** là khoản phí được xác định cho một thay đổi bảo vệ đã được xem xét theo sản phẩm. Đây là cách gọi nghiệp vụ trong bài, không thay thế thuật ngữ đã được định nghĩa riêng trong hợp đồng.

Ví dụ, khách chuyển thêm 5 triệu đồng kèm nội dung “tăng bảo hiểm cho con”. Nếu không có yêu cầu hợp lệ, thông tin người con và quyết định chấp thuận, bộ phận thu phí mới chỉ có một khoản tiền cần đối chiếu. Không thể từ số tiền đó tự suy ra người được bảo hiểm, gói quyền lợi hoặc ngày bắt đầu bảo vệ.

### 2.2. Vai trò không đi theo tài khoản ngân hàng

| Vai trò | Ý nghĩa cần giữ trong mô hình nghiệp vụ | Kiểm tra khi yêu cầu thay đổi |
|---|---|---|
| Bên mua bảo hiểm | Chủ thể giao kết và có nghĩa vụ phí theo hợp đồng | Thẩm quyền yêu cầu, chữ ký hoặc xác thực, chấp thuận điều kiện mới |
| Người được bảo hiểm | Chủ thể có tính mạng, sức khỏe hoặc lợi ích thuộc phạm vi bảo hiểm | Định danh, điều kiện tham gia, khai báo và sự đồng ý cần thiết |
| Người thụ hưởng | Chủ thể nhận tiền bảo hiểm theo chỉ định và thỏa thuận | Phạm vi chỉ định, quan hệ với quyền lợi đang sửa đổi |
| Người chuyển tiền | Chủ thể thực hiện giao dịch thanh toán | Nguồn chuyển, tham chiếu và quy định nhận tiền của doanh nghiệp |

Một cá nhân có thể giữ nhiều vai trò, nhưng không được dùng một trường “khách hàng” thay cho tất cả. Tài liệu thuật ngữ AIA phân biệt các vai trò và cho thấy xác nhận sửa đổi là một phần của bộ hợp đồng; đây là nguồn tham khảo thuật ngữ, không phải điều khoản áp dụng chung cho mọi sản phẩm. [AIA Việt Nam, Thuật ngữ bảo hiểm](https://www.aia.com.vn/vi/tro-giup/hieu-ve-bao-hiem/thuat-ngu-bao-hiem.html).

**Ví dụ phân biệt:** Chị Lan là bên mua; anh Minh là người được bảo hiểm của quyền lợi sức khỏe; bà Hòa được chỉ định thụ hưởng một quyền lợi tử vong riêng; anh Nam chuyển tiền thay Lan. Thêm con của Lan vào bảo hiểm không làm Nam trở thành bên mua, không làm Hòa thành người được bảo hiểm, cũng không tự sửa người thụ hưởng của quyền lợi tử vong.

### 2.3. Căn cứ phải xác định theo sản phẩm và thời điểm

BA cần chỉ ra ba lớp căn cứ: pháp luật áp dụng, bộ hợp đồng đang có hiệu lực và quy tắc vận hành đã được phê duyệt. Điều 17 của Luật Kinh doanh bảo hiểm quy định các nội dung hợp đồng, gồm phạm vi, thời điểm hiệu lực và phí; Điều 23 điều chỉnh trường hợp thay đổi mức độ rủi ro trên cơ sở thỏa thuận. Hai trường hợp này không có nghĩa mọi yêu cầu tăng quyền lợi đều tự được chấp thuận. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Điều 17 và 23](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Từ đó, hồ sơ phân tích nên có một bảng căn cứ cụ thể, không chỉ ghi “theo quy định công ty”:

| Câu hỏi nghiệp vụ | Bằng chứng cần gắn vào yêu cầu |
|---|---|
| Hợp đồng này cho phép thay đổi giữa kỳ không? | Mã sản phẩm, phiên bản quy tắc, điều khoản cho phép và phạm vi áp dụng |
| Tăng mức hay thêm người có phải thẩm định? | Ma trận thẩm quyền, tiêu chí và kết quả thẩm định tương ứng |
| Có được tách chấp thuận từng phần không? | Quy tắc xử lý gói thay đổi và lựa chọn được khách xác nhận |
| Số tiền phải nộp dựa trên biểu phí nào? | Phiên bản biểu phí, dữ liệu đầu vào và ngày định giá |
| Khi nào phần tăng bắt đầu bảo vệ? | Điều kiện và mốc thời gian trên quyết định chấp thuận, xác nhận sửa đổi |
| Có thời gian chờ hoặc loại trừ riêng? | Quy định cho đúng người, quyền lợi và riêng phần tăng nếu có |
| Không thu đủ thì ảnh hưởng gì tới phần cũ? | Điều khoản về phần cũ và phần thay đổi, không suy từ tên trạng thái hệ thống |

Một FAQ công khai của PRU-Thiết Thực nêu việc tăng số tiền bảo hiểm có thể phụ thuộc thẩm định và có hiệu lực theo thời điểm trong văn bản chấp thuận. Ví dụ này giúp nhận ra sự tách biệt giữa yêu cầu và hiệu lực, nhưng tài liệu mang đường dẫn lưu trữ 2022 chỉ dùng tham khảo một sản phẩm cụ thể, không chứng minh điều kiện của hợp đồng khác hoặc tình trạng phân phối hiện tại. [Prudential, FAQ PRU-Thiết Thực, câu hỏi về thay đổi số tiền bảo hiểm](https://www.prudential.com.vn/export/sites/prudential-vn/vi/.thu-vien/pdf/tai-lieu-bieu-mau/2022/pru-thiet-thuc-FAQ.pdf).

## 3. Hồ sơ thay đổi phải đủ để tính và đủ để giải thích

### 3.1. Tách yêu cầu, quyết định, khoản phải thu và tiền thực nhận

Một bộ hồ sơ thay đổi nên liên kết ít nhất các đối tượng nghiệp vụ sau:

1. **Yêu cầu thay đổi:** Khách muốn thay đổi điều gì; ai yêu cầu; ngày mong muốn; căn cứ hợp đồng ban đầu.
2. **Hồ sơ khai báo và bổ sung:** Thông tin người hoặc tài sản mới, chứng từ và các lần hoàn thiện hồ sơ.
3. **Kết quả thẩm định:** Chấp thuận tiêu chuẩn, chấp thuận có điều kiện, yêu cầu bổ sung, hoãn hoặc từ chối theo phân loại sản phẩm.
4. **Báo phí có phiên bản:** Phí cho nội dung được chấp thuận, thời gian dùng để tính, hạn chấp nhận và điều kiện thanh toán.
5. **Khoản phải thu thay đổi:** Nghĩa vụ thu theo báo phí được khách chấp nhận, chưa phải tiền đã về.
6. **Giao dịch nhận tiền và phân bổ:** Tiền thực nhận, trạng thái xác nhận, số phân bổ cho yêu cầu; phần chờ xử lý hoặc hoàn lại.
7. **Xác nhận sửa đổi hợp đồng:** Nội dung cuối cùng và thời điểm phần thay đổi bắt đầu có hiệu lực.
8. **Dấu vết bàn giao:** Phiên bản quyền lợi và hạn mức để dịch vụ hợp đồng, giải quyết quyền lợi, tái tục sử dụng.

Không dùng báo phí thay cho xác nhận sửa đổi; cũng không dùng một phiếu thu thay cho cả hai. Báo phí có thể hết hạn hoặc bị thay thế trong khi chứng từ tiền vẫn tồn tại và phải được xử lý đến cùng.

### 3.2. Bộ dữ liệu tối thiểu của một yêu cầu

| Nhóm | Dữ liệu điển hình | Vì sao quan trọng trong thu bổ sung |
|---|---|---|
| Định danh | Mã hợp đồng, mã yêu cầu, phiên bản hợp đồng làm căn cứ | Tránh thu vào nhầm hợp đồng hoặc tính trên trạng thái đã cũ |
| Chủ thể | Mã bên mua, mã người được bảo hiểm, mã đối tượng, người yêu cầu và căn cứ đại diện | Không gắn quyền lợi mới vào người chuyển tiền |
| Nội dung trước/sau | Quyền lợi, mức cũ, mức đề nghị, đối tượng thêm, phạm vi loại trừ | Tách phần tăng để định phí và áp dụng điều kiện riêng |
| Mốc thời gian | Ngày nhận yêu cầu, ngày đủ hồ sơ, ngày thẩm định, ngày nhận tiền, ngày hiệu lực dự kiến | Chỉ rõ mốc nào điều khiển từng quyết định |
| Định phí | Biểu phí và phiên bản, tuổi hoặc nhóm rủi ro theo quy tắc, hệ số, thời đoạn, cách làm tròn | Có thể tính lại và giải thích chênh lệch |
| Chấp thuận | Kết quả thẩm định, điều kiện kèm theo, hạn hiệu lực của chấp thuận | Tiền nộp đủ vẫn có thể chưa đủ điều kiện phát hành |
| Đồng ý của khách | Báo phí được chấp nhận, nội dung thay đổi, ngày giờ và bằng chứng | Không tự dùng tiền để chấp nhận mức hoặc loại trừ mới |
| Thanh toán | Mã giao dịch bên thu, số tiền, thời điểm, tiền tệ, trạng thái và số tham chiếu | Kiểm tra giao dịch thật, nhận trùng và thanh toán muộn |
| Phân bổ | Số tiền gán từng khoản phải thu, phần chưa phân bổ, hoàn hoặc đảo | Tiền chỉ được sử dụng một lần |
| Phiên bản bảo vệ | Mã xác nhận sửa đổi, khoảng hiệu lực, điều kiện riêng từng quyền lợi | Giải quyết sự kiện đúng lịch sử hợp đồng |
| Hạn mức | Mã nhóm hạn mức, kỳ hạn mức, quy tắc chuyển số đã sử dụng và đang giữ chỗ | Không tự cấp lại hạn mức chỉ vì thu thêm phí |
| Kiểm soát | Người xử lý, người duyệt, thời điểm, lý do ngoại lệ và tài liệu tham chiếu | Chứng minh ai quyết định, theo căn cứ nào |

Thông tin sức khỏe hoặc tài liệu thẩm định chi tiết không cần xuất hiện trong màn hình thu tiền. Bộ phận thu thường chỉ cần trạng thái đủ điều kiện, tham chiếu quyết định và số phải thu; quyền đọc dữ liệu nhạy cảm phải được giới hạn theo vai trò.

### 3.3. Hồ sơ bổ sung không phải yêu cầu mới mặc định

Giả sử yêu cầu YC-001 thiếu thông tin nghề nghiệp. Khách gửi tài liệu lần hai thì nên ghi nhận **lần bổ sung của YC-001**, không tạo yêu cầu YC-002 rồi giữ cả hai khoản thu đang mở. Cần lưu ngày nhận, loại tài liệu, phiên bản, kiểm tra tính đầy đủ và người xác minh.

Tuy nhiên, nếu khách đồng thời sửa mức bảo vệ mong muốn hoặc người cần thêm, đó không chỉ là bổ sung chứng từ. Nội dung thay đổi phải được đánh giá lại, có thể phát sinh báo phí phiên bản mới và yêu cầu đồng ý mới. Dữ liệu cũ được giữ để truy vết, không được sửa lùi như thể khách đã đề nghị nội dung mới ngay từ đầu.

## 4. Xác định số phí bổ sung mà không lẫn với số phải nộp

### 4.1. Có nhiều cơ chế định phí hợp lệ theo sản phẩm

Các cơ chế dưới đây là các khả năng cần làm rõ khi khảo sát, không phải danh sách quy tắc áp dụng đồng loạt:

- Tính chênh lệch phí của mức mới và mức cũ cho khoảng còn lại, nếu cùng cơ sở định phí và sản phẩm cho phép.
- Tính phí riêng cho người, tài sản hoặc quyền lợi mới từ thời điểm được chấp thuận đến ngày kết thúc tương ứng.
- Tính lại toàn bộ gói sau thay đổi do ngưỡng số người, mức bảo vệ hoặc chiết khấu nhóm bị thay đổi; không cộng cơ học từng người.
- Thu phí theo kỳ hoặc mức tối thiểu thay vì theo từng ngày.
- Thu theo biểu phí ngắn hạn hoặc phương pháp riêng đã được chấp thuận, không tuyến tính theo thời gian.
- Với sản phẩm có tài khoản, phát sinh thay đổi phí rủi ro, khấu trừ hoặc cấu trúc phí theo điều khoản riêng; không áp công thức của bảo hiểm sức khỏe năm.

BA xác định dữ liệu, căn cứ và cách tái lập phép tính; không tự đặt mức phí hoặc thay thế quyết định của bộ phận định phí, thẩm định.

### 4.2. Công thức minh họa cho sản phẩm giả lập cho phép phân bổ theo ngày

Giả sử sản phẩm cho phép tính tuyến tính, cùng tiền tệ, cùng cơ sở năm và không có thuế hoặc khoản thu riêng trong tình huống:

```text
Phí tăng mức = (Phí năm của mức mới - Phí năm của mức cũ)
              × Số ngày được tính phí / Mẫu số ngày của năm phí

Phí thêm đối tượng = Phí năm của đối tượng mới
                    × Số ngày được tính phí / Mẫu số ngày của năm phí

Tổng phí bổ sung = Tổng các dòng đã tính và làm tròn theo quy tắc

Số còn phải nộp = Tổng phải thu của báo phí được chấp nhận
                 - Tiền hợp lệ đã phân bổ vào báo phí đó
```

Hai dòng cuối khác nhau: **phí bổ sung** xuất phát từ thay đổi bảo vệ; **số còn phải nộp** còn phụ thuộc tiền đã nhận và cách phân bổ. Nếu có thuế, phụ phí, khoản điều chỉnh hoặc hoàn bù được phép, phải trình bày thành dòng có căn cứ riêng; không tự giấu trong “phí khác”.

Các câu hỏi bắt buộc trước khi dùng công thức:

- Khoảng tính có bao gồm ngày đầu và loại trừ ngày cuối không?
- Mẫu số là 365, 366 hay một quy ước khác của sản phẩm?
- Lấy ngày hiệu lực được duyệt, ngày yêu cầu hay mốc nào khác làm đầu kỳ?
- Phí cũ và mới có cùng cơ sở tuổi, nghề nghiệp, kỳ đóng và nhóm tham gia không?
- Mức tăng có hệ số hoặc điều kiện thẩm định riêng không?
- Làm tròn từng dòng rồi cộng hay cộng số chưa làm tròn rồi làm tròn tổng?
- Có mức phí tối thiểu, điều kiện số người hoặc thay đổi chiết khấu không?
- Có khoản đã thu cho cùng khoảng thời gian cần điều chỉnh theo quy tắc không?

Không chọn câu trả lời từ thói quen kế toán hoặc từ hệ thống cũ. Mỗi câu phải có chủ sở hữu quy tắc và bằng chứng được phê duyệt.

### 4.3. Bảng báo phí phải tách hai thời đoạn

Một thay đổi giữa kỳ thường cần cho khách thấy:

| Nội dung | Giai đoạn chuyển tiếp trong kỳ đang chạy | Kỳ kế tiếp |
|---|---|---|
| Phần tăng quyền lợi | Số thu cho thời đoạn được tính phí của phần tăng | Phí của mức bảo vệ mới theo điều kiện kỳ sau |
| Người hoặc tài sản mới | Phí tương ứng thời gian tham gia thực tế theo quy tắc | Phí kỳ sau theo tuổi, rủi ro và biểu phí áp dụng |
| Ngày bắt đầu bảo vệ | Theo xác nhận sửa đổi và điều kiện liên quan | Theo hiệu lực tái tục hoặc kỳ mới |
| Căn cứ phí | Báo phí thay đổi đã chấp nhận | Báo phí tái tục hoặc thông báo kỳ phí tương ứng |

Không thông báo “sau này mỗi năm đóng đúng bằng số này” khi báo phí chỉ xác nhận phần còn lại của năm hiện tại. Việc nhân số thu giữa kỳ lên đủ năm cũng không thay thế báo phí tái tục.

## 5. Điều phối thẩm định, thu tiền và hiệu lực

### 5.1. Ba trục trạng thái độc lập

| Trục | Một số trạng thái nghiệp vụ cần phân biệt | Sai lầm khi gộp |
|---|---|---|
| Yêu cầu thay đổi | Đã nhận, thiếu hồ sơ, đang thẩm định, chấp thuận, từ chối, khách rút | Đã thu tiền thì bỏ qua thẩm định |
| Khoản thu | Chưa có báo phí, chờ nộp, nộp một phần, đủ đã phân bổ, dư, chờ hoàn, đã hoàn | Giao dịch ngân hàng thành công là toàn bộ khoản phải thu đã tất toán |
| Phần bảo vệ thay đổi | Chưa phát sinh, đã lập xác nhận chờ hiệu lực, đang hiệu lực, không phát hành, kết thúc | Hợp đồng gốc đang hiệu lực thì mọi yêu cầu mới cũng đang hiệu lực |

Tên trạng thái có thể khác giữa doanh nghiệp, nhưng các ý nghĩa này phải nhìn thấy được. Ví dụ “chấp thuận, nộp một phần, chưa phát hành” là một tổ hợp có thể tồn tại; nó không tự mâu thuẫn.

### 5.2. Luồng chuẩn và các điểm dừng

```mermaid
flowchart TD
    A["Nhận yêu cầu tăng quyền lợi hoặc thêm đối tượng"] --> B["Kiểm tra chủ thể, hợp đồng và nội dung trước/sau"]
    B --> C{"Hồ sơ đủ và yêu cầu hợp lệ?"}
    C -- "Chưa đủ" --> D["Gắn hồ sơ bổ sung vào cùng yêu cầu"]
    D --> B
    C -- "Đủ" --> E["Thẩm định theo sản phẩm"]
    E --> F{"Được chấp thuận?"}
    F -- "Không" --> G["Đóng nhánh thay đổi và xử lý tiền đã nhận"]
    F -- "Có điều kiện hoặc tiêu chuẩn" --> H["Lập báo phí có phiên bản và điều kiện"]
    H --> I["Nhận đồng ý của bên mua và đối chiếu tiền"]
    I --> J{"Đủ phí, đúng hạn, đủ điều kiện hiệu lực?"}
    J -- "Chưa đạt" --> K["Chờ bổ sung hoặc xử lý hết hạn, không tự kích hoạt"]
    K -- "Cần báo phí mới" --> H
    J -- "Đạt" --> L["Phát hành xác nhận sửa đổi gắn thời điểm hiệu lực"]
    L --> M["Bàn giao phiên bản và quy tắc hạn mức"]
    M --> N["Đối soát, thông báo và đóng yêu cầu"]
```

Sơ đồ minh họa luồng báo phí sau thẩm định. Nếu doanh nghiệp nhận tiền dự kiến trước thẩm định, bổ sung một nhánh **tiền chờ xử lý**, không nối thẳng nhánh đó vào “đủ điều kiện hiệu lực”. Điều kiện về tiền được kiểm tra theo sản phẩm, không áp quan niệm mọi sản phẩm đều bắt buộc trả trước hoặc đều có thể nợ phí.

### 5.3. Những mốc không thể dùng thay cho nhau

| Mốc | Câu hỏi mốc đó trả lời | Không chứng minh được điều gì? |
|---|---|---|
| Ngày yêu cầu | Khách gửi ý định thay đổi lúc nào? | Phần tăng đã được chấp thuận |
| Ngày đủ hồ sơ | Doanh nghiệp đủ dữ liệu để xử lý từ khi nào? | Mọi điều kiện đều đạt |
| Ngày chấp thuận thẩm định | Kết quả đánh giá rủi ro được duyệt lúc nào? | Khách đã đồng ý điều kiện hoặc phí mới |
| Ngày tiền được ghi nhận | Doanh nghiệp có bằng chứng khoản nhận tiền lúc nào? | Tiền đã gắn đúng báo phí |
| Ngày phân bổ | Khoản nhận đã được sử dụng cho nghĩa vụ nào? | Quyền lợi bắt đầu ngay trong ngày đó |
| Ngày phát hành sửa đổi | Xác nhận sửa đổi được lập lúc nào? | Ngày này luôn bằng ngày hiệu lực |
| Ngày hiệu lực của thay đổi | Từ khi nào nội dung mới được áp dụng? | Phần mới bao phủ sự kiện xảy ra trước đó |

Nếu có đề nghị hiệu lực lùi, xử lý theo thẩm quyền và căn cứ được phép, kèm thông tin sự kiện đã biết; không để người thu phí sửa ngày để “khớp với tiền”. Ngày hiệu lực không phải công cụ xử lý chênh lệch đối soát.

## 6. Ví dụ hoàn chỉnh: tăng mức cho một người và thêm một người

### 6.1. Dữ kiện hợp đồng giả lập

Hợp đồng sức khỏe gia đình **SK-2601** có kỳ bảo hiểm từ **00:00 ngày 01/01/2027 đến trước 00:00 ngày 01/01/2028**, múi giờ Việt Nam, UTC+07:00. Không có nợ phí của phần hiện hữu và hợp đồng cũ đang có hiệu lực.

- Bên mua: chị Lan, mã KH-LAN.
- Người được bảo hiểm hiện có: Lan, mã P01; chồng là Minh, mã P02.
- Người dự kiến thêm: con là An, mã P03; hồ sơ quan hệ và các đồng ý cần thiết đã được xác minh trong tình huống.
- Bà Hòa là người thụ hưởng được chỉ định của một quyền lợi tử vong riêng của Minh. Yêu cầu lần này không sửa quyền lợi tử vong hay chỉ định thụ hưởng đó.
- Yêu cầu **YC-0410**, nhận ngày 10/04/2027: tăng hạn mức sức khỏe năm của Minh từ 100 triệu lên 150 triệu đồng và thêm An với hạn mức năm 50 triệu đồng.

**Quy tắc giả lập áp dụng riêng cho tình huống:**

1. Cho phép thay đổi giữa kỳ sau thẩm định; một gói yêu cầu chỉ phát hành khi cả hai nội dung được chấp thuận và đủ phí. Muốn tách gói phải có đề nghị và chấp thuận mới.
2. Chấp thuận ngày 13/04/2027; không có phụ phí rủi ro, loại trừ mới hay thời gian chờ đối với thay đổi trong tình huống. Không suy quy tắc này ra sản phẩm thật.
3. Phần thay đổi có hiệu lực từ 00:00 ngày 15/04/2027 nếu khách chấp nhận báo phí và toàn bộ phí hợp lệ được nhận, xác minh, phân bổ **không muộn hơn 17:00 ngày 14/04/2027**.
4. Tính phí theo ngày, gồm ngày hiệu lực và không gồm ngày kết thúc, mẫu số 365. Làm tròn mỗi dòng tới đồng gần nhất, phần lẻ từ 0,5 đồng làm tròn lên; sau đó cộng các dòng đã làm tròn.
5. Phí năm làm căn cứ: mức cũ của Minh 4.800.000 đồng; mức mới của Minh 6.300.000 đồng; người mới An 3.650.000 đồng. Không có thuế hoặc khoản thu khác trong phép tính này.
6. Hạn mức năm của Minh là hạn mức **cá nhân**, không phải quỹ chung cả nhà. Tăng mức không đặt lại số đã chi trả hoặc khoản giữ chỗ hợp lệ trong cùng năm. An có hạn mức cá nhân riêng theo điều kiện được duyệt.
7. Phần hợp đồng cũ vẫn tiếp tục theo điều khoản riêng của nó nếu gói thay đổi không phát hành. Không áp hậu quả thiếu phí bổ sung của gói này cho toàn hợp đồng khi không có căn cứ.

### 6.2. Tính báo phí Q-0410 phiên bản 1

Từ 01/01 đến trước 15/04 có 104 ngày: tháng 1 có 31, tháng 2 có 28, tháng 3 có 31 và 14 ngày đầu tháng 4. Khoảng từ 15/04 đến trước 01/01 năm sau còn **365 − 104 = 261 ngày**.

| Dòng thay đổi | Căn cứ năm | Hệ số thời gian | Kết quả trước làm tròn | Số phải thu |
|---|---:|---:|---:|---:|
| Tăng mức của Minh | 6.300.000 − 4.800.000 = 1.500.000 | 261/365 | 1.072.602,7397… | 1.072.603 đồng |
| Thêm An | 3.650.000 | 261/365 | 2.610.000 | 2.610.000 đồng |
| **Tổng phí bổ sung** | | | | **3.682.603 đồng** |

Không thu 6.300.000 đồng cho Minh trong giai đoạn chuyển tiếp vì phí của mức cũ trong kỳ đã được đóng theo dữ kiện. Cũng không lấy tổng hạn mức mới chia tổng hạn mức cũ để nhân phí: trong tình huống này mức phí năm mới đã có sẵn theo biểu phí được duyệt.

Báo phí phải nêu đủ: YC-0410, Q-0410-v1, hai dòng thay đổi, thời đoạn 261 ngày, tổng 3.682.603 đồng, điều kiện và hạn 17:00 ngày 14/04, hiệu lực dự kiến 15/04, cách xử lý nếu nộp thiếu hoặc muộn. Khách chấp thuận báo phí và nội dung thay đổi ngày 13/04, bằng chứng được gắn cùng phiên bản.

**Phí kỳ sau:** 6.300.000 đồng và 3.650.000 đồng chỉ là mức năm dùng tính tình huống hiện tại. Không hứa đó là phí tái tục năm 2028; kỳ sau cần báo phí theo tuổi, rủi ro và điều kiện thực tế áp dụng lúc đó.

### 6.3. Từ tiền thực nhận đến đủ điều kiện phát hành

| Thời điểm giả lập | Sự kiện | Tổng tiền hợp lệ đã phân bổ Q-0410-v1 | Số còn phải nộp | Kết luận |
|---|---|---:|---:|---|
| 14/04, 09:00 | Giao dịch TX-A được xác nhận 2.000.000 đồng | 2.000.000 | 1.682.603 | Nộp một phần; chưa đủ điều kiện tiền |
| 14/04, 09:02 | Thông báo TX-A được gửi lại cùng mã, cùng số tiền | 2.000.000 | 1.682.603 | Thông báo lặp, không tạo khoản nhận thứ hai |
| 14/04, 16:05 | Nhận giao dịch TX-B 1.682.603 đồng, đang đối chiếu | 2.000.000 | 1.682.603 | Chưa cộng tiền khi chưa xác minh theo quy tắc tình huống |
| 14/04, 16:10 | TX-B xác minh xong và phân bổ đúng Q-0410-v1 | 3.682.603 | 0 | Đủ tiền trước hạn |
| 14/04, 16:15 | Kiểm tra các điều kiện còn lại đều đạt; phát hành SĐ-0415 | 3.682.603 | 0 | Sửa đổi đã lập, chờ hiệu lực 15/04 |
| 15/04, 00:00 | Đến thời điểm hiệu lực đã ghi nhận | 3.682.603 | 0 | Áp dụng nội dung mới trong phạm vi được duyệt |

AIA hướng dẫn khách lưu chứng từ và mô tả bước xác nhận của đối tác thu hộ tách với xác nhận đóng phí của doanh nghiệp. Đây là ví dụ thực tế cho nhu cầu đối chiếu bằng chứng qua nhiều hệ thống, không phải quy định rằng mọi khoản thu phải trải qua đúng các trạng thái giả lập trên. [AIA Việt Nam, Các kênh và cách kiểm tra đóng phí](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).

Nếu TX-A là hai giao dịch thực sự khác nhau, mỗi giao dịch 2 triệu đồng với hai mã độc lập, không được xóa một giao dịch chỉ vì số tiền trùng. Khi đó có thể có nộp dư; cần xác minh nguồn và phân bổ theo quy tắc. **Thông báo lặp** và **khách chuyển tiền hai lần** là hai vấn đề khác nhau.

### 6.4. Kết quả bàn giao đã điền, không chỉ là mẫu trống

| Trường bàn giao | Giá trị sau khi hoàn tất YC-0410 |
|---|---|
| Hợp đồng / yêu cầu | SK-2601 / YC-0410 |
| Bên mua yêu cầu và chấp nhận | KH-LAN; đồng ý Q-0410-v1 ngày 13/04/2027 |
| Phiên bản làm căn cứ | V1, hiệu lực từ 01/01/2027 |
| Nội dung chấp thuận | P02: hạn mức năm 100 → 150 triệu; thêm P03: hạn mức năm 50 triệu |
| Báo phí và thời đoạn | Q-0410-v1; từ 15/04/2027 đến trước 01/01/2028; 261 ngày |
| Phải thu / thực phân bổ | 3.682.603 / 3.682.603 đồng; TX-A 2.000.000 và TX-B 1.682.603 |
| Kết quả đối soát | Đủ phí 14/04 lúc 16:10; TX-A lặp không ghi nhận thêm |
| Xác nhận sửa đổi | SĐ-0415, phát hành 14/04 lúc 16:15 |
| Phiên bản mới | V2 từ 00:00 ngày 15/04/2027 đến trước 00:00 ngày 01/01/2028 |
| Khoảng hiệu lực V1 sau sửa đổi | Từ 00:00 ngày 01/01/2027 đến trước 00:00 ngày 15/04/2027 |
| Điều kiện riêng của thay đổi | Không có phụ phí rủi ro, loại trừ hoặc thời gian chờ mới theo giả định tình huống |
| Quy tắc số đã dùng | P02 tiếp tục số đã trả và giữ chỗ trong năm; không tạo quỹ 150 triệu mới độc lập |
| Chủ thể không thay đổi | Bên mua vẫn là Lan; chỉ định thụ hưởng quyền lợi tử vong của Minh không thay đổi |
| Thông báo cho khách | Nêu hai thay đổi, số đã thu, thời điểm hiệu lực, xác nhận sửa đổi và phạm vi không thay đổi |
| Bàn giao cho giải quyết quyền lợi | Truy vấn theo ngày sự kiện, mã người, mã quyền lợi, phiên bản điều khoản và nhóm hạn mức |

**Nội dung thông báo minh họa, chưa phải một giao tiếp đã gửi:** “Yêu cầu YC-0410 được xác nhận với tổng phí bổ sung 3.682.603 đồng đã phân bổ đủ. Theo xác nhận sửa đổi SĐ-0415, từ 00:00 ngày 15/04/2027, hạn mức sức khỏe năm của Minh tăng lên 150 triệu đồng và An được thêm với hạn mức năm 50 triệu đồng, theo các điều kiện đính kèm. Các nội dung khác không được sửa đổi tiếp tục thực hiện theo hợp đồng.”

Thông báo thu tiền đơn thuần trước khi có xác nhận sửa đổi không được dùng đoạn “được thêm” hoặc “tăng lên” như một kết luận đã có hiệu lực.

### 6.5. Vì sao chọn thiết kế này và kết thúc nhánh ngoại lệ thế nào?

Bộ báo phí, diễn biến thu tiền, bảng bàn giao và thông báo ở trên là sản phẩm hoàn chỉnh cho nhánh đạt của YC-0410. Ba quyết định dưới đây giải thích vì sao kết quả đó có thể kiểm chứng, thay vì chỉ mô tả một luồng thao tác thành công:

| Quyết định trong SK-2601 | Căn cứ lựa chọn và kết quả cần bảo vệ |
|---|---|
| Giữ cả hai dòng trong Q-0410-v1 và phát hành một gói | Quy tắc tình huống không cho tách gói tự động. Vì thế khoản 2 triệu của TX-A không được tự dùng để phát hành riêng phần Minh hoặc An; khách phải chấp nhận lại nếu đề nghị thay đổi gói. |
| Ghi TX-A một lần, còn TX-B chờ xác minh trước khi phân bổ | Thông báo lặp không phải dòng tiền mới. Vì vậy lúc 09:02 số thiếu vẫn là 1.682.603 đồng; chỉ lúc 16:10 mới xác nhận điều kiện tiền đã đạt. |
| Tách thời điểm lập SĐ-0415 khỏi hiệu lực V2 | Việc lập văn bản lúc 16:15 ngày 14/04 không cấp bảo vệ sớm hơn ngày được duyệt. Giữ V1 trước ranh giới và V2 từ 00:00 ngày 15/04 giúp tra đúng mức cho sự kiện, không ghi đè lịch sử. |

Các nhánh dưới đây là **biến thể độc lập** thay thế diễn biến chuẩn; không cộng tiền hoặc kết quả giữa các nhánh:

| Biến thể của YC-0410 | Kết thúc nghiệp vụ cần ghi lại |
|---|---|
| TX-B chỉ được xác minh và phân bổ lúc 17:01 ngày 14/04 | Q-0410-v1 không đạt điều kiện đúng hạn; không lập SĐ-0415 theo nhánh chuẩn, không tạo V2 hiệu lực 15/04. Ghi đủ tiền đến muộn vào ngoại lệ, xin xử lý/báo phí mới theo thẩm quyền; phần cũ tiếp tục theo giả định đã công bố. |
| An bị từ chối trước khi phát hành, dù đã nhận đủ tổng tiền | Không phát hành gói không còn đủ hai nội dung được duyệt. Giữ quyết định từ chối, số tiền thật và phương án hoàn/điều chuyển có căn cứ; muốn chỉ tăng Minh cần đề nghị, báo phí và đồng ý mới phù hợp. |
| Sau khi V2 hiệu lực, khách gửi thêm hóa đơn của sự kiện ngày 12/04 | Gắn chứng từ vào cùng hồ sơ sự kiện, không tạo thay đổi bảo vệ mới. Bàn giao V1 và lịch sử đã chi/giữ chỗ cho bộ phận giải quyết quyền lợi; không dùng ngày bổ sung để chuyển sang V2. |

Khi nghiệm thu, đối chiếu các nhánh này với AC-02, AC-03, AC-05 đến AC-09 ở mục 10; bằng chứng hoàn tất phải gồm cả quyết định không phát hành hoặc chuyển ngoại lệ, không chỉ số tiền đã thu.

## 7. Tại sao thu phí bổ sung phải nối tới phiên bản hợp đồng và hạn mức?

### 7.1. Ngày sự kiện quyết định phiên bản cần xét

Trong tình huống SK-2601:

| Ngày xảy ra sự kiện | Ngày tiếp nhận yêu cầu chi trả | Phiên bản quyền lợi cần tra |
|---|---|---|
| 12/04/2027 | 17/04/2027 | V1; việc tiếp nhận sau ngày tăng mức không đưa sự kiện vào V2 |
| 15/04/2027 sau 00:00 | 20/04/2027 | V2, sau khi kiểm tra đúng quyền lợi và các điều kiện liên quan |
| Chưa xác định được thời điểm tại ranh giới 15/04 | Bất kỳ | Chờ xác minh mốc sự kiện theo loại quyền lợi; không tự chọn mức cao hơn hoặc thấp hơn |

Đây là **nguyên tắc thiết kế dữ liệu và kiểm soát nghiệp vụ** của bài: không ghi đè V1 bằng V2 rồi để mọi yêu cầu dùng “mức hiện tại”. Khi giải quyết quyền lợi, cần tra cả phạm vi, loại trừ, khấu trừ, giới hạn từng quyền lợi, kỳ hạn mức và lịch sử sử dụng thích hợp, không chỉ tra số tiền bảo hiểm.

Không mặc định ngày nhập viện, ngày chẩn đoán, ngày tổn thất hay ngày phát hành hóa đơn luôn là ngày sự kiện cho mọi sản phẩm. Định nghĩa sự kiện và cách xác định thời điểm phải theo đúng quyền lợi được xét.

### 7.2. Tăng hạn mức không đồng nghĩa nạp lại một quỹ trống

Tiếp tục giả định của SK-2601: trước khi xử lý các hồ sơ dưới đây, Minh đã được chi trả **40 triệu đồng** trong năm; hồ sơ C-199 đang giữ chỗ hợp lệ **10 triệu đồng**. Các khoản này đều dùng chung hạn mức năm cá nhân của Minh. Khấu trừ của quyền lợi là **500.000 đồng mỗi sự kiện**, không đồng chi trả và không có giới hạn phụ trong các phép tính minh họa.

Trong mô hình của tình huống, khi xét một hồ sơ chưa có khoản giữ chỗ của chính nó:

```text
Số có thể trả theo chi phí = max(0, chi phí hợp lệ - khấu trừ sự kiện)

Số còn có thể cam kết = max(0, hạn mức áp dụng cho sự kiện
                              - tổng đã chi trong cùng kỳ, cùng nhóm hạn mức
                              - các khoản giữ chỗ hợp lệ của hồ sơ khác)

Số có thể duyệt = min(số có thể trả theo chi phí, số còn có thể cam kết)
```

Công thức này là quy tắc giản lược đã khai báo của tình huống, không thay cho toàn bộ thứ tự giới hạn, đồng chi trả hay cách khấu trừ của sản phẩm thật. Nếu hồ sơ đang xét đã giữ chỗ, phải chuyển hoặc điều chỉnh chính khoản giữ chỗ đó, không trừ nó thêm lần nữa như giữ chỗ của hồ sơ khác.

**Hồ sơ C-201:** Sự kiện của Minh ngày 12/04, chi phí hợp lệ 80 triệu, nộp ngày 17/04, chưa giữ chỗ. Dùng V1: hạn mức 100 triệu; sau khấu trừ còn 79,5 triệu; khả năng cam kết còn 100 − 40 − 10 = **50 triệu**. Duyệt tối đa 50 triệu theo giả định. Không dùng mức 150 triệu của V2 để trả phần còn lại của sự kiện cũ.

Sau khi C-201 đã chi trả 50 triệu, tổng đã trả của Minh trong năm là **90 triệu** và C-199 vẫn giữ chỗ 10 triệu. Với sự kiện thuộc V2, phần có thể cam kết lúc này là 150 − 90 − 10 = **50 triệu**, không phải 150 triệu.

**Hồ sơ C-202:** Sự kiện 20/04, chi phí hợp lệ 35,5 triệu, sau khấu trừ là 35 triệu. Dùng V2 và duyệt, chi trả 35 triệu; tổng đã trả tăng lên 125 triệu, giữ chỗ vẫn 10 triệu. Phần có thể cam kết còn **15 triệu**.

**Hồ sơ C-203:** Sự kiện 21/04, sau khấu trừ còn 25 triệu, chưa giữ chỗ. Chỉ được giữ chỗ tối đa **15 triệu**. Khi đã giữ chỗ 15 triệu cho C-203, tổng giữ chỗ là 25 triệu gồm C-199 và C-203; số còn có thể cam kết bằng 0. Không để một hồ sơ song song khác tiếp tục đọc số cũ 15 triệu rồi cùng cam kết vượt trần.

Trong chuỗi trên, thời điểm xem xét các hồ sơ và quy tắc chia sẻ hạn mức đã được chỉ rõ. Với quy tắc khác, như hạn mức theo quyền lợi, theo gia đình, theo tổn thất hoặc được tái lập theo điều khoản, mô hình cần khác. Không dùng hạn mức năm cá nhân của ví dụ để suy ra tất cả sản phẩm đều có cùng cấu trúc quỹ.

### 7.3. Hồ sơ bổ sung và hồ sơ trùng khi đã thay đổi quyền lợi

- Khách bổ sung hóa đơn cho **cùng sự kiện C-201** sau ngày 15/04: gắn vào hồ sơ cũ, tra V1, tính phần còn được chi theo các giới hạn và khoản đã trả của chính sự kiện. Không mở hồ sơ V2 để dùng mức tăng.
- Khách gửi lại toàn bộ yêu cầu C-202 qua kênh khác: so khớp người, sự kiện, chứng từ và hồ sơ gốc để xác minh trùng. Trạng thái “đã chi trả” của hồ sơ gốc phải ngăn một chi trả lặp cho cùng khoản yêu cầu.
- Hai sự kiện khác nhau của Minh: không gộp thành hồ sơ trùng chỉ vì cùng người, cùng bệnh viện hoặc cùng số tiền. Chúng có thể là hai hồ sơ hợp lệ nhưng cùng dùng một hạn mức năm.
- Hồ sơ của An cho sự kiện trước thời điểm An được thêm: không suy quyền lợi từ việc gia đình đã chuyển tiền. Chuyển nghiệp vụ kiểm tra phạm vi tại thời điểm sự kiện; không tự hứa chi trả hay kết luận từ chối chỉ bằng trạng thái thu phí.

Bộ phận thu phí không quyết định số tiền bồi thường. Trách nhiệm của luồng thu bổ sung là cung cấp được chứng cứ về thay đổi, tiền và hiệu lực để bộ phận có thẩm quyền quyết định đúng.

## 8. Ngoại lệ thường gặp và cách ra quyết định

### 8.1. Bảng xử lý ngoại lệ

| Tình huống | Việc cần kiểm tra | Hướng xử lý nghiệp vụ và phần không được tự làm |
|---|---|---|
| Khách nộp một phần | Báo phí có cho nộp nhiều lần không, hạn đủ phí, tổng phân bổ | Ghi nhận phần đã nhận; chỉ phát hành khi đạt điều kiện. Không tự hạ mức bảo vệ để vừa số tiền |
| Khách nộp dư | Có hai giao dịch thật không, nguồn tiền, quyền xử lý dư | Tách khoản dư; chờ hoàn hoặc xử lý theo lựa chọn/quy tắc được phép. Không tự tăng tiếp quyền lợi |
| Đã nộp đủ nhưng thẩm định từ chối | Tiền đang chờ hay đã phân bổ; khoản nào thực sự được chấp nhận | Không phát hành phần bị từ chối; xử lý hoàn hoặc điều chuyển theo căn cứ được duyệt |
| Thẩm định chấp nhận mức thấp hơn | Báo phí và điều kiện cuối, ý kiến khách | Tạo báo phí mới, nhận chấp thuận thích hợp, tính lại chênh lệch; không dùng đồng ý cho mức cũ |
| Thêm hai người nhưng chỉ một người được duyệt | Cho phép tách gói không; mong muốn khách | Nếu không cho tách thì chưa phát hành gói; nếu cho tách, xác nhận rõ phần được phát hành và tiền từng phần |
| Đổi ngày hiệu lực | Thẩm quyền, tác động ngày tính phí và thời gian chờ | Lập lại kết quả và báo phí cần thiết; không sửa ngày đơn lẻ trong khoản thu |
| Tiền đến sau hạn báo phí | Định nghĩa thời điểm nhận đủ, quy tắc hết hạn | Giữ tiền đúng trạng thái; cần xác nhận lại hoặc báo phí mới. Không kích hoạt lùi tự động |
| Biên lai có nhưng chưa tìm thấy tiền | Mã giao dịch, kênh, số hợp đồng, kết quả đối tác | Chờ đối soát hoặc xử lý ngoại lệ được duyệt; không coi ảnh chụp là chứng cứ tiền cuối cùng |
| Báo phí thay đổi khi đã nhận tiền | Phiên bản nào khách chấp nhận, số được phép chuyển | Không sửa tổng báo phí đã chấp nhận tại chỗ; tách báo phí thay thế, xử lý tiền và nhận đồng ý |
| Giao dịch bị hoàn trả hoặc đảo sau khi sửa đổi đã phát hành | Sửa đổi đã có hiệu lực chưa, nguyên nhân và quyền xử lý | Tạo ngoại lệ có kiểm soát, chuyển nghiệp vụ phù hợp; không tự xóa lịch sử bảo vệ hoặc từ chối hồ sơ chi trả |
| Hợp đồng có hai yêu cầu tăng mức cùng lúc | Phiên bản căn cứ, thứ tự, hiệu lực chồng lấn | Tuần tự hóa hoặc tính lại trên trạng thái đã duyệt, không cộng hai chênh lệch cùng lấy mức cũ |
| Đề nghị thêm đối tượng đã có trong hợp đồng | Định danh và khoảng bảo hiểm, quyền lợi khác nhau | Phân biệt trùng thật với tham gia quyền lợi khác; không thu một lần nữa cho cùng thay đổi |

### 8.2. Không nộp đủ phí bổ sung có làm mất phần bảo vệ cũ?

Không trả lời bằng một quy tắc chung. Cần phân biệt:

1. Phần tăng chưa đạt điều kiện và không phát hành; phần cũ tiếp tục theo điều khoản riêng.
2. Có khoản phí đến hạn của phần cũ chưa được thanh toán, cần xử lý theo lịch và điều khoản phần cũ.
3. Thay đổi là một gói tái cấu trúc có điều kiện liên kết, cần xem đúng chấp thuận và đồng ý của khách.
4. Phần sửa đổi đã phát hành rồi phát sinh đảo tiền; phải qua quy trình ngoại lệ, không quay lại trường hợp “chưa phát hành” bằng cách xóa dữ liệu.

Trong SK-2601, tình huống đã **giả định rõ trường hợp 1**. Không được dùng giả định đó như lời khuyên về mọi hợp đồng thực tế, cũng không tự áp thời gian gia hạn đóng phí của hợp đồng gốc cho phí tăng quyền lợi.

### 8.3. Hai yêu cầu cùng sửa một quyền lợi

Giả sử mức hiện tại là 100 triệu. Yêu cầu A tăng lên 150 triệu, B tăng lên 200 triệu, cả hai được tạo khi mức còn 100 triệu. Nếu A đã có hiệu lực, không được vẫn thu cho B theo chênh lệch 100 → 200 mà không xem lại phạm vi B; B có thể là đề nghị thay thế A hoặc tăng tiếp từ 150 → 200.

BA cần xác định rõ ý định, thứ tự hiệu lực và cách xử lý phí đã thu của A. Hệ thống phải phát hiện phiên bản căn cứ của B đã cũ và yêu cầu tính lại hoặc phê duyệt, thay vì thu hai lần phần 100 → 150. Trong thời gian xử lý, mỗi báo phí và khoản tiền vẫn giữ lịch sử riêng để đối soát.

## 9. Các quyết định thiết kế cần giải thích được

### 9.1. Giữ phiên bản báo phí bất biến khi đã chấp nhận

**Lựa chọn:** Mỗi lần đổi nội dung có ảnh hưởng phí sinh phiên bản mới; tiền phân bổ và đồng ý của khách trỏ đúng phiên bản.

**Lý do:** Khách có thể thanh toán theo thông báo cũ sau khi chuyên viên đã điều chỉnh mức chấp nhận. Nếu chỉ sửa một con số tổng, không thể giải thích tiền thiếu do khách nộp ít hay do doanh nghiệp đổi báo phí.

**Đánh đổi:** Có thêm trạng thái thay thế và khoản tiền cần điều chuyển. Bù lại, truy vết rõ số nào từng được thông báo và số nào cuối cùng có căn cứ thu.

### 9.2. Tách tiền nhận với tiền phân bổ

**Lựa chọn:** Giữ chứng từ tiền nhận độc lập; phân bổ vào khoản phải thu là thao tác có căn cứ và giới hạn số tiền.

**Lý do:** Một khoản chuyển có thể thiếu tham chiếu, thanh toán nhiều yêu cầu hoặc đến sau khi yêu cầu bị từ chối. Gán cứng tiền vào hợp đồng chỉ dựa vào tài khoản chuyển dễ làm mất dấu phần dư và hoàn nhầm.

**Đánh đổi:** Phải theo dõi tiền chưa phân bổ và tuổi tồn của ngoại lệ. Không giải quyết bằng cách tự phân bổ cho khoản nợ đầu tiên nếu chưa có quy tắc hoặc chỉ dẫn phù hợp.

### 9.3. Lưu quyền lợi theo khoảng hiệu lực, hạn mức theo nhóm sử dụng

**Lựa chọn:** Bản sửa đổi tạo lịch sử quyền lợi theo thời gian; phần đã dùng và giữ chỗ tiếp tục đi theo mã nhóm hạn mức và kỳ áp dụng, theo quy tắc sản phẩm.

**Lý do:** Phiên bản mới không được làm sự kiện cũ hưởng mức mới hoặc xóa số đã chi. Hai hồ sơ đúng có thể chia sẻ một hạn mức, dù chúng không phải hồ sơ trùng.

**Đánh đổi:** Cần giải thích được lịch sử tại ngày sự kiện đồng thời số đã sử dụng tại thời điểm quyết định. Không thể chỉ lưu một trường “hạn mức còn lại” trên hồ sơ khách hàng.

### 9.4. Các bất biến để phát hiện lỗi

- Một thông báo thu tiền lặp không làm tổng tiền nhận tăng thêm.
- Tổng tiền phân bổ của một giao dịch không vượt số tiền hợp lệ có thể sử dụng của giao dịch đó.
- Tiền chờ phân bổ không đồng thời được coi là tiền đã tất toán phí tăng quyền lợi.
- Sửa báo phí không tự làm thay đổi bằng chứng đồng ý trước đó của khách.
- Không có hai phiên bản hiệu lực chồng nhau cho cùng phần bảo vệ nếu mô hình sản phẩm yêu cầu duy nhất một phiên bản tại mỗi thời điểm.
- Phát hành lại thông báo sửa đổi không tạo thêm lần tăng quyền lợi hoặc khoản phải thu.
- Tăng hạn mức không tự xóa số đã chi hoặc các giữ chỗ hợp lệ trong cùng nhóm hạn mức.
- Bổ sung chứng từ cho sự kiện cũ không đổi ngày sự kiện để dùng phiên bản mới.
- Hoàn hoặc đảo tiền phải có liên kết với khoản gốc; không xóa chứng từ gốc khỏi lịch sử.

Các bất biến là tiêu chí kiểm soát thiết kế trong bài. Khi triển khai, phải cụ thể hóa cho mô hình sản phẩm, không viết kiểm tra cứng làm vô hiệu ngoại lệ hợp lệ đã được phê duyệt.

## 10. Tiêu chí nghiệm thu

### Bộ tiêu chí nghiệm thu có thể kiểm chứng

| Mã | Dữ kiện kiểm thử nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| AC-01 | YC-0410 đúng dữ kiện, thời đoạn 261 ngày | Hai dòng thu 1.072.603 và 2.610.000; tổng 3.682.603 đồng |
| AC-02 | Chỉ TX-A 2 triệu đã phân bổ | Còn phải nộp 1.682.603; chưa cho phần thay đổi đạt điều kiện tiền |
| AC-03 | Cùng thông báo TX-A được nhận thêm ba lần | Tổng tiền và phân bổ vẫn 2 triệu; lưu dấu xử lý lặp |
| AC-04 | Có TX-B nhưng chưa xác minh xong | Không cộng vào số đủ phí theo quy tắc tình huống; hiển thị tiền đang đối chiếu |
| AC-05 | TX-B phân bổ lúc 16:10 ngày 14/04, đủ mọi điều kiện | Cho lập SĐ-0415; không hiển thị quyền lợi mới đã hiệu lực trước 15/04 |
| AC-06 | TX-B chỉ được xác minh, phân bổ sau hạn đã quy định | Không tự phát hành theo Q-0410-v1; vào ngoại lệ hết hạn |
| AC-07 | Thẩm định từ chối An, gói không cho tách | Không phát hành riêng phần tăng Minh bằng cách dùng toàn bộ số tiền gói |
| AC-08 | Báo phí v2 thay v1, khách mới chỉ đồng ý v1 | Chặn kết luận đã chấp nhận v2; giữ liên kết tiền và chấp thuận đúng phiên bản |
| AC-09 | C-201 xảy ra 12/04 nhưng nhận 17/04 | Tra V1 và hạn mức 100 triệu; không tra V2 theo ngày nhập hồ sơ |
| AC-10 | C-201 đã trả 50 triệu theo dữ kiện mục 7 | Tổng đã trả 90 triệu; giữ chỗ C-199 vẫn 10 triệu; V2 còn có thể cam kết 50 triệu |
| AC-11 | C-203 đã giữ chỗ 15 triệu, hồ sơ khác xin giữ thêm cùng hạn mức | Không cho cùng cam kết vượt 150 triệu khi cộng số đã trả và giữ chỗ |
| AC-12 | Yêu cầu chi trả trùng C-202 qua kênh khác | Chuyển xác minh trùng, không tạo chi trả lặp; không gộp các sự kiện khác nhau tự động |
| AC-13 | Giao dịch thật thứ hai gây nộp dư | Ghi nhận tiền thật và phần dư, không xóa giao dịch như thông báo lặp |
| AC-14 | YC khác dựa V1 trong khi V2 vừa có hiệu lực | Phát hiện căn cứ cũ, yêu cầu tính lại/phê duyệt; không thu trùng phần tăng |

Nghiệm thu không dừng ở màn hình “thành công”. Cần đối chiếu số tiền, báo phí được khách đồng ý, xác nhận sửa đổi, khoảng hiệu lực và dữ liệu được hệ thống giải quyết quyền lợi đọc lại.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hậu quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Đặt tên một trạng thái “đã đóng phí = có hiệu lực” | Khách có thể được thông báo bảo vệ trước khi thẩm định hoặc trước ngày được duyệt | Tách ba trục trạng thái; trong YC-0410, lúc 16:15 ngày 14/04 ghi “sửa đổi đã lập, chờ hiệu lực”, không ghi V2 đang hiệu lực |
| Lấy ngày yêu cầu để tính phí nhưng ngày khác để mở quyền lợi, không giải thích | Thu sai thời đoạn hoặc tạo khoảng bảo vệ không rõ | Ghi riêng mốc và quy tắc tính; SK-2601 dùng 15/04 đến trước 01/01/2028 là 261 ngày, không dùng ngày nhận yêu cầu 10/04 |
| Nhân tuyến tính số tiền bảo hiểm để suy phí | Bỏ qua biểu phí bậc thang, nhóm rủi ro hoặc cấu trúc gói | Tra biểu phí có phiên bản; ở SK-2601 dùng chênh lệch phí năm 6.300.000 − 4.800.000, không nhân phí cũ với tỷ lệ 150/100 |
| Cộng lặp thông báo thanh toán | Đủ phí giả, có thể hoàn tiền không có thật | Đối chiếu mã giao dịch gốc và nguồn thu: TX-A gửi lại vẫn chỉ là 2 triệu; mã độc lập phải xác minh có dòng tiền thứ hai trước khi phân loại là nộp dư |
| Dùng tiền bổ sung để trả phí định kỳ mà không có căn cứ | Phần tăng thiếu tiền trong khi khách tưởng đã hoàn tất | Phân bổ theo chỉ dẫn/quy tắc được phép và thông báo kết quả rõ |
| Ghi đè hạn mức trên bản hợp đồng cũ | Sự kiện trước ngày thay đổi bị xét sai mức | Lưu phiên bản theo khoảng hiệu lực; sự kiện 12/04 tra V1 mức 100 triệu dù hồ sơ nhận sau 15/04, rồi kiểm tra các điều kiện chi trả khác |
| Tạo hạn mức mới rỗng khi tăng mức | Chi vượt do quên số đã dùng và giữ chỗ | Giữ cùng nhóm hạn mức nếu sản phẩm quy định tiếp nối; sau C-201, sự kiện V2 chỉ còn có thể cam kết 150 − 90 − 10 = 50 triệu, không phải 150 triệu |
| Từ chối toàn bộ hợp đồng vì thiếu phí phần tăng | Áp sai hậu quả đối với quyền lợi cũ | Tách nghĩa vụ và xem điều khoản tác động từng phần |
| Sửa âm số tiền nhận để “làm sạch” chênh lệch | Mất dấu hoàn, đảo và trách nhiệm xử lý | Ghi sự kiện điều chỉnh liên kết giao dịch gốc |
| Chỉ thông báo tổng thu, không thông báo hiệu lực và điều kiện | Khách hiểu tiền đã mua bảo vệ cho mọi thời điểm | Nêu rõ nội dung đã chấp thuận và thời điểm áp dụng |

## Bài thực hành

Các bài dưới đây độc lập với SK-2601 và độc lập với nhau. Mọi dữ kiện đều giả lập; chỉ dùng các quy tắc được nêu trong từng bài, không mang khoản đã thu, hạn mức hoặc số đã trả từ bài khác sang.

### Bài 1. Phân loại vai trò và ý định

**Dữ kiện:** Bên mua Mai yêu cầu thêm con là Bình vào quyền lợi sức khỏe của hợp đồng. Bà ngoại Vân là người thụ hưởng của quyền lợi tử vong riêng của Mai. Cậu Huy chuyển 1 triệu đồng với nội dung “phí bảo hiểm Bình”. Chưa có hồ sơ khai báo cho Bình, chưa có báo phí hay kết quả thẩm định. Quy tắc sản phẩm yêu cầu đủ các bước này trước khi phát hành phần thêm.

**Yêu cầu:** Xác định bốn vai trò; kết luận có được ghi Bình đã được bảo hiểm không; nêu ba việc cần làm tiếp theo.

<details>
<summary>Đáp án đối chiếu bài 1</summary>

- Mai là bên mua; Bình là người đề nghị thêm làm người được bảo hiểm, chưa được xác nhận đã tham gia; Vân là người thụ hưởng của quyền lợi tử vong đã nêu; Huy là người chuyển tiền.
- Chưa đủ căn cứ ghi Bình đã được bảo hiểm. Tiền chuyển không thay cho hồ sơ, báo phí, thẩm định và xác nhận sửa đổi.
- Tiếp theo: (1) kiểm tra thẩm quyền yêu cầu và điều kiện thêm Bình, thu hồ sơ cần thiết; (2) xác minh khoản tiền và để đúng trạng thái chờ xử lý, gắn tham chiếu yêu cầu nhưng không tự coi đủ phí; (3) hoàn tất thẩm định, báo phí và đồng ý của khách, sau đó kiểm tra điều kiện phát hành theo sản phẩm.
- Không đổi người thụ hưởng thành Bình hoặc bên mua thành Huy chỉ từ nội dung chuyển tiền.

</details>

### Bài 2. Tính phí và số thiếu

**Dữ kiện:** Một sản phẩm giả lập cho phép phân bổ theo ngày với mẫu số 365. Phần còn lại được tính phí có 146 ngày. Phí năm mức cũ của người A là 4.000.000 đồng, mức mới 5.825.000 đồng. Người B được thêm có phí năm 3.650.000 đồng. Không có thuế, phụ phí, chiết khấu; làm tròn từng dòng tới đồng gần nhất rồi cộng. Báo phí đã được chấp thuận; có 2.000.000 đồng hợp lệ đã phân bổ. Chưa được phát hành khi chưa đủ phí.

**Yêu cầu:** Tính hai dòng phí, tổng phí bổ sung, số còn phải nộp và trạng thái phần thay đổi.

<details>
<summary>Đáp án đối chiếu bài 2</summary>

- Tăng mức A: (5.825.000 − 4.000.000) × 146/365 = **730.000 đồng**.
- Thêm B: 3.650.000 × 146/365 = **1.460.000 đồng**.
- Tổng phải thu: **2.190.000 đồng**; còn phải nộp **190.000 đồng**.
- Khoản thu ở trạng thái nộp một phần; phần thay đổi chưa phát hành vì chưa đủ điều kiện tiền. Không tự giảm mức A hoặc bỏ B để khớp 2 triệu đồng.
- Khoản đã phân bổ thuộc báo phí này nên mới được trừ. Nếu chỉ có tiền chờ xác minh thì không được dùng cùng kết luận.

</details>

### Bài 3. Tiền đến trước quyết định có tạo bảo vệ lùi không?

**Dữ kiện:** Ngày 03/06/2027, khách yêu cầu tăng mức và nộp tiền dự kiến. Ngày 07/06 xảy ra một sự kiện. Ngày 08/06 thẩm định chấp thuận. Báo phí cuối được khách chấp nhận và tiền được xác minh đủ ngày 08/06. Văn bản chấp thuận và sửa đổi ghi phần tăng có hiệu lực từ 00:00 ngày 09/06. Quyền lợi cũ liên tục có hiệu lực và không có sửa đổi lùi. Hồ sơ chi trả được nộp ngày 12/06.

**Yêu cầu:** Xét phần tăng theo ngày nào? Tiền ngày 03/06 có đủ để dùng mức mới cho sự kiện 07/06 không? Bộ phận thu phí cần bàn giao gì, có được kết luận toàn bộ hồ sơ không được chi không?

<details>
<summary>Đáp án đối chiếu bài 3</summary>

- Sự kiện 07/06 nằm trước hiệu lực phần tăng 09/06, nên phải tra phiên bản cũ cho sự kiện đó theo dữ kiện. Ngày nộp hồ sơ 12/06 không chuyển sự kiện sang mức mới.
- Tiền ngày 03/06 là tiền dự kiến trước chấp thuận; không tạo bảo vệ lùi. Ngay cả tiền đủ đã xác minh ngày 08/06 cũng không thay mốc 09/06 của văn bản.
- Bàn giao lịch sử phiên bản, ngày sự kiện, chấp thuận, báo phí được đồng ý, tiền và ngày hiệu lực. Không được kết luận toàn bộ hồ sơ không được chi chỉ vì phần tăng chưa hiệu lực: quyền lợi cũ vẫn phải được bộ phận có thẩm quyền xem xét theo phạm vi, khấu trừ và hạn mức của nó.

</details>

### Bài 4. Nộp muộn và thông báo lặp

**Dữ kiện:** Q1 yêu cầu 2.400.000 đồng, phải nhận, xác minh và phân bổ đủ trước hoặc đúng 16:00 ngày 20/08/2027. Giao dịch T1 là 1.200.000 đồng đã hoàn tất lúc 15:00, thông báo T1 được gửi lại hai lần. Giao dịch thật T2 là 1.200.000 đồng hoàn tất lúc 16:03. Q1 hết hạn nếu không đủ tiền đúng mốc; không có ngoại lệ tự động. Do thay đổi ngày bảo vệ, báo phí mới Q2 là 2.500.000 đồng. Khách chưa chấp nhận Q2; chưa có chỉ dẫn hoặc quy tắc cho phép tự điều chuyển tiền từ Q1.

**Yêu cầu:** Q1 có đủ điều kiện đúng hạn không? Tổng tiền thực là bao nhiêu? Q2 có thể được tất toán tự động không? Nếu sau đó khách chấp nhận Q2 và việc điều chuyển toàn bộ được duyệt, còn thiếu bao nhiêu?

<details>
<summary>Đáp án đối chiếu bài 4</summary>

- Lúc 16:00 Q1 mới có 1.200.000 đồng; không đạt điều kiện. Các thông báo T1 lặp không tăng số tiền, còn T2 hoàn tất sau hạn.
- Tổng tiền thực hợp lệ sau T2 là **2.400.000 đồng**, không phải 4.800.000 đồng do đếm ba thông báo T1.
- Không tự tất toán Q2: thiếu chấp nhận báo phí mới và thiếu căn cứ điều chuyển. Giữ lịch sử Q1, Q2 và trạng thái tiền chờ xử lý; giải thích phần thay đổi chưa được kích hoạt theo Q1.
- Khi khách chấp nhận Q2 và điều chuyển toàn bộ 2.400.000 đồng được duyệt, còn thiếu **100.000 đồng**. Vẫn cần kiểm tra hạn và điều kiện hiệu lực của Q2; không hồi tố theo ngày Q1 chỉ vì tiền đã đến.

</details>

### Bài 5. Bổ sung chứng từ, phiên bản và hạn mức dùng chung

**Dữ kiện:** Một người được bảo hiểm có hạn mức năm cá nhân 120 triệu theo V1; từ 01/07 tăng thành 180 triệu theo V2. Quy tắc giả lập: số đã trả và giữ chỗ tiếp tục trong cùng năm; không tái lập quỹ. Khấu trừ 0,5 triệu mỗi sự kiện; không đồng chi trả hay giới hạn phụ. Ban đầu đã trả 70 triệu và giữ chỗ hợp lệ cho hồ sơ X là 20 triệu.

Hồ sơ A chưa giữ chỗ, sự kiện ngày 28/06, chi phí hợp lệ 60,5 triệu, được nộp và giải quyết sau 01/07. Sau khi A được chi trả theo giới hạn, hai hồ sơ khác cho hai sự kiện sau 01/07 là B và C lần lượt đề nghị giữ chỗ; số sau khấu trừ tương ứng 45 và 30 triệu. B được xử lý trước C. Sau đó khách gửi lại B qua kênh thứ hai và gửi thêm chứng từ cho cùng sự kiện A. Không có việc giải phóng giữ chỗ X trong suốt bài.

**Yêu cầu:** Tính tối đa cho A; số còn có thể cam kết thuộc V2 sau khi A chi trả; số giữ chỗ tối đa cho B, C; xử lý lần gửi lại B và hồ sơ bổ sung A.

<details>
<summary>Đáp án đối chiếu bài 5</summary>

1. A thuộc V1. Sau khấu trừ: 60,5 − 0,5 = 60 triệu. Phần còn có thể cam kết theo V1 là 120 − 70 − 20 = **30 triệu**. A được chi tối đa 30 triệu theo dữ kiện, không lấy trần V2 cho sự kiện 28/06.
2. Sau A, tổng đã trả là 100 triệu, X vẫn giữ chỗ 20 triệu. Với sự kiện V2, phần còn có thể cam kết là 180 − 100 − 20 = **60 triệu**.
3. B được giữ chỗ 45 triệu. Sau đó còn 15 triệu; C chỉ được giữ chỗ tối đa **15 triệu**, không phải 30 triệu. Tổng đã trả và giữ chỗ bằng 100 + 20 + 45 + 15 = 180 triệu.
4. Lần gửi lại B phải liên kết và xác minh trùng với B gốc; không giữ chỗ thêm 45 triệu.
5. Chứng từ bổ sung A gắn cùng sự kiện và phiên bản V1, xem lại số đã chi, khấu trừ đã áp và hạn mức; không tạo A mới thuộc V2. Theo dữ kiện, A đã dùng hết phần có thể chi theo V1 tại lần xét và không có khoản giữ chỗ nào được giải phóng; không có căn cứ dùng phần tăng V2 để trả thêm cho sự kiện đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một khoản chuyển tiền thành công chưa đủ để kết luận người mới đã được bảo hiểm?
2. Báo phí cũ đã được khách đồng ý có thể bị sửa trực tiếp khi thẩm định thay đổi điều kiện không?
3. Khi nào phép tính chênh lệch phí năm nhân số ngày còn lại có thể không phù hợp?
4. Thông báo thanh toán lặp khác khách chuyển hai lần ở điểm nào?
5. Nộp thiếu phí phần tăng có luôn làm phần cũ mất hiệu lực không?
6. Sự kiện trước ngày tăng mức nhưng nộp hồ sơ sau ngày tăng dùng phiên bản nào?
7. Vì sao hai hồ sơ không trùng vẫn cần kiểm soát cùng hạn mức?
8. Nếu tiền bị đảo sau khi xác nhận sửa đổi đã có hiệu lực, có được xóa sửa đổi để cân sổ không?

<details>
<summary>Đáp án gợi ý tự kiểm tra</summary>

1. Còn cần yêu cầu hợp lệ, hồ sơ, quyết định thẩm định, báo phí được chấp nhận, phân bổ đúng và điều kiện hiệu lực theo sản phẩm.
2. Không nên sửa đè phiên bản đã chấp nhận; tạo phiên bản mới, giữ lịch sử và kiểm tra lại đồng ý của khách cùng cách xử lý tiền.
3. Khi sản phẩm dùng biểu phí ngắn hạn, kỳ tối thiểu, cấu trúc phí khác, thay đổi chiết khấu toàn gói hoặc cơ chế khấu trừ tài khoản; phải dùng căn cứ đúng.
4. Thông báo lặp cùng mô tả một giao dịch thật; hai giao dịch thật có mã và dòng tiền riêng. Chỉ trường hợp đầu không tăng tiền thực nhận.
5. Không. Phải tách nghĩa vụ và điều khoản của phần cũ, phần tăng; không áp một hậu quả chung từ tên trạng thái thu tiền.
6. Tra phiên bản có hiệu lực tại ngày sự kiện theo định nghĩa quyền lợi, không theo ngày nhận hồ sơ; tiếp tục kiểm tra điều kiện chi trả khác.
7. Hai sự kiện hợp lệ có thể cùng tiêu dùng một hạn mức năm, gia đình hoặc nhóm quyền lợi; phải kiểm soát số đã trả và giữ chỗ để không cam kết vượt.
8. Không tự xóa lịch sử. Ghi ngoại lệ, liên kết giao dịch đảo và chuyển bộ phận có thẩm quyền xử lý theo điều khoản, giữ bằng chứng về bảo vệ đã được xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Đã phân loại tăng mức, thêm quyền lợi hay thêm người/tài sản; không lẫn với phí định kỳ hoặc khôi phục.
- [ ] Đã tách bên mua, người được bảo hiểm, người thụ hưởng và người chuyển tiền.
- [ ] Đã có mã hợp đồng, yêu cầu và phiên bản hợp đồng làm căn cứ.
- [ ] Đã xác minh điều kiện tham gia và yêu cầu đồng ý/đại diện phù hợp.
- [ ] Hồ sơ bổ sung liên kết đúng yêu cầu, giữ các lần nộp và thay đổi nội dung.
- [ ] Kết quả thẩm định và điều kiện riêng áp đúng từng phần thay đổi.
- [ ] Báo phí có phiên bản, dữ liệu đầu vào và cách làm tròn tái lập được.
- [ ] Đã quy định khoảng thời gian, mẫu số và mốc dùng tính phí.
- [ ] Đã tách phí kỳ chuyển tiếp với thông tin phí kỳ kế tiếp.
- [ ] Có bằng chứng khách chấp nhận đúng báo phí và điều kiện cuối.
- [ ] Tiền nhận, tiền đã phân bổ, tiền chờ và phần dư không bị gộp.
- [ ] Đã có cách phân biệt thông báo lặp, giao dịch thật thứ hai và chuyển nhầm.
- [ ] Đã quy định thiếu tiền, nộp muộn, báo phí hết hạn và chấp thuận từng phần.
- [ ] Điều kiện phát hành và ngày hiệu lực không suy trực tiếp từ ngày chuyển tiền.
- [ ] Có kiểm soát hai yêu cầu cùng sửa một quyền lợi và phiên bản căn cứ bị cũ.
- [ ] Giải quyết quyền lợi nhận được lịch sử phạm vi, khấu trừ, giới hạn và ngày hiệu lực.
- [ ] Tăng hạn mức không tự đặt lại số đã trả; giữ chỗ dùng chung được kiểm soát.
- [ ] Hồ sơ chi trả bổ sung hoặc trùng không tạo thêm lần chi hay dùng sai phiên bản.
- [ ] Hoàn và đảo tiền có lý do, phê duyệt và liên kết chứng từ gốc.
- [ ] Thông báo khách và báo cáo đối soát phản ánh đúng số thu lẫn trạng thái bảo vệ.

**Kết luận:** Kết quả của thu phí bổ sung không chỉ là một khoản thu đủ. Đó là một thay đổi bảo vệ có căn cứ, được khách chấp nhận, được tài trợ bằng tiền phân bổ đúng và được biểu diễn bằng phiên bản hợp đồng đủ rõ để các sự kiện trước, trong và sau thời điểm thay đổi đều được xét nhất quán.

## Tài liệu tham khảo

Các nguồn dưới đây được kiểm tra khi biên soạn ngày 17/12/2026. Nguồn sản phẩm dùng để nhận diện cách biểu đạt nghiệp vụ, không chuyển điều kiện của nguồn sang sản phẩm giả lập hoặc hợp đồng khác.

1. [Cổng Thông tin điện tử Chính phủ: Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026 về Luật Kinh doanh bảo hiểm](https://vanban.chinhphu.vn/?classid=0&docid=217203&pageid=27160), kèm [bản PDF chính thức](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Tham khảo Điều 17 và 23; khi triển khai phải kiểm tra văn bản áp dụng, hiệu lực và quy định chuyển tiếp cho trường hợp thực tế.
2. [AIA Việt Nam: Thuật ngữ bảo hiểm](https://www.aia.com.vn/vi/tro-giup/hieu-ve-bao-hiem/thuat-ngu-bao-hiem.html). Tham khảo sự phân biệt vai trò và thành phần bộ hợp đồng; không thay thế định nghĩa trong bộ điều khoản đang áp dụng.
3. [AIA Việt Nam: Các kênh và cách kiểm tra đóng phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html). Tham khảo chứng từ và bước xác nhận đóng phí; không suy ra thời điểm hiệu lực của phần tăng.
4. [Prudential Việt Nam: Câu hỏi thường gặp PRU-Thiết Thực, bản lưu trong thư mục 2022](https://www.prudential.com.vn/export/sites/prudential-vn/vi/.thu-vien/pdf/tai-lieu-bieu-mau/2022/pru-thiet-thuc-FAQ.pdf). Tham khảo trường hợp tăng số tiền bảo hiểm cần chấp thuận và thời điểm nêu trong văn bản; đây không phải xác nhận sản phẩm còn phân phối hoặc điều khoản của mọi hợp đồng hiện tại.
