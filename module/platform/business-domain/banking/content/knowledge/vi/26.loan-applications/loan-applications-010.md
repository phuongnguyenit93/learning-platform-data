# Thực hành phát hiện điểm chưa thống nhất trong bộ hồ sơ vay

Một bộ hồ sơ đề nghị vay có thể gồm đơn đề nghị, hồ sơ pháp lý, nghị quyết/phê duyệt nội bộ, hợp đồng mua bán, hóa đơn, chứng từ vốn tự có, báo cáo tài chính, sao kê, thông tin dư nợ tại tổ chức tín dụng khác, phương án trả nợ và hồ sơ tài sản bảo đảm. Các tài liệu này được lập ở những thời điểm và phục vụ những mục đích khác nhau, nên không phải mọi con số khác nhau đều là sai sót. Người xử lý phải xác định điểm nào là khác biệt có thể giải thích bằng thời điểm, phạm vi hoặc cơ sở ghi nhận; điểm nào là mâu thuẫn ảnh hưởng đến người vay, mục đích, số tiền, quyền phê duyệt, nguồn trả nợ, tài sản bảo đảm hoặc điều kiện giải ngân.

Một sai lệch trọng yếu không được tự sửa bằng cách chọn con số thuận lợi hơn hoặc ghi đè tài liệu cũ. Cần xác định dữ liệu nào đang mâu thuẫn, tài liệu nào có thẩm quyền chứng minh, ảnh hưởng đến quyết định tín dụng và chứng từ nào phải bổ sung. Nếu chưa xác định được số dư nợ, tài khoản nhận tiền, quyền ký hoặc nguồn trả nợ, hồ sơ phải giữ ở trạng thái chờ làm rõ và chưa giải ngân phần chịu ảnh hưởng.

Trong nghiệp vụ ngân hàng, việc phát hiện sai lệch phải gắn với số tiền và nghĩa vụ cụ thể. Một hóa đơn được đưa vào hai đề nghị giải ngân có thể làm ngân hàng tài trợ trùng cùng một khoản phải trả. Một lệnh giải ngân bị gửi lại do timeout không phải là một lần giải ngân mới. Hai lần giải ngân độc lập có mã yêu cầu, chứng từ và phê duyệt riêng có thể cùng làm tăng dư nợ nếu còn hạn mức. Khi tải cao hoặc chưa rõ kết quả chuyển tiền, phải đối chiếu mã gốc, bút toán và trạng thái thanh toán trước khi gửi lại.

Bài thực hành thuộc chương Hồ sơ đề nghị vay, tập trung vào việc đọc và đối chiếu hồ sơ ngân hàng. Các số liệu, tên doanh nghiệp, thời điểm và điều khoản trong tình huống là giả định học tập; không thay thế quy định pháp luật, chính sách tín dụng hoặc thẩm quyền phê duyệt thực tế.

## 1. Cách phân loại điểm chưa thống nhất

### 1.1. Không phải mọi khác biệt đều là mâu thuẫn

Trước khi kết luận, cần so sánh cùng một đối tượng, cùng thời điểm, cùng đơn vị và cùng cơ sở ghi nhận.

| Dạng khác biệt | Ví dụ | Cách đánh giá |
|---|---|---|
| Khác thời điểm | Dư nợ trên báo cáo ngày 18/12 khác sao kê ngày 20/12 sau khi khách hàng trả nợ | Có thể hợp lý nếu có chứng từ biến động trong khoảng thời gian và số dư được cập nhật đúng. |
| Khác cơ sở ghi nhận | Doanh thu kế toán khác tiền thực thu trên sao kê | Không tự coi là sai; phải đối chiếu công nợ, thời điểm thu và doanh thu chưa thu tiền. |
| Khác phạm vi | Giá trị hợp đồng gồm VAT nhưng phương án vay chỉ tính chi phí trước VAT | Phải xác định khoản nào được tài trợ và cách xử lý VAT; không so sánh hai tổng số như cùng một đại lượng. |
| Khác tên do cách viết | Tên doanh nghiệp viết hoa/thường khác nhau nhưng mã số doanh nghiệp giống | Có thể là khác biệt trình bày; xác minh bằng mã số và hồ sơ pháp lý. |
| Mâu thuẫn thực chất | Đơn đề nghị ghi khoản vay 8,4 tỷ nhưng nghị quyết nội bộ chỉ cho phép vay tối đa 8 tỷ | Sai lệch về thẩm quyền và số tiền; phải có phê duyệt hợp lệ mới hoặc điều chỉnh đề nghị. |
| Mâu thuẫn quyền sở hữu | Đơn đề nghị ghi nhà xưởng thuộc doanh nghiệp nhưng giấy chứng nhận ghi cá nhân giám đốc | Sai lệch pháp lý trọng yếu; phải xác định chủ sở hữu và tư cách bên bảo đảm. |
| Thiếu bằng chứng | Khách hàng khai đã trả 600 triệu nợ cũ nhưng chưa có xác nhận của bên cho vay | Chưa được dùng số khai báo để thay thế dư nợ được xác minh. |
| Dữ liệu trùng | Một hóa đơn được đính kèm trong hai yêu cầu giải ngân | Phải xác định nghĩa vụ đã được tài trợ bao nhiêu; ngăn giải ngân hai lần. |

### 1.2. Xác định mức độ trọng yếu

Có thể phân loại để quyết định xử lý:

- **Trọng yếu, phải dừng bước liên quan:** sai người vay hoặc người ký; thiếu thẩm quyền vay; mục đích không rõ/không hợp lệ; số tiền vượt phê duyệt; chứng từ giả/nghi vấn; nguồn trả nợ không đủ hoặc không xác minh được; tài sản bảo đảm không đúng chủ thể hoặc chưa đủ quyền định đoạt; thông tin tài khoản thụ hưởng mâu thuẫn chưa xác minh.
- **Trọng yếu, cần tính lại:** dư nợ hiện hữu, nghĩa vụ trả nợ, doanh thu/chi phí, dòng tiền, giá trị tài trợ, vốn tự có, lịch trả nợ hoặc tỷ lệ tài trợ thay đổi.
- **Có thể giải thích bằng chứng từ:** khác ngày chốt số liệu, tên viết tắt, địa chỉ đổi do điều chỉnh hành chính, số tiền khác nhau do VAT/phí/thuế, số dư khác nhau do khoản thanh toán đã phát sinh sau ngày báo cáo.
- **Lỗi trình bày nhưng vẫn phải ghi nhận:** sai định dạng ngày, nhầm số trang, viết tắt không nhất quán nhưng không làm thay đổi chủ thể hoặc nghĩa vụ.

Không được hạ mức độ sai lệch chỉ vì khoản vay có tài sản bảo đảm. Tài sản bảo đảm không khắc phục được việc người ký không có thẩm quyền, mục đích vay không được xác định hoặc ngân hàng chuyển tiền sai người nhận.

### 1.3. Chọn bằng chứng theo loại dữ liệu

Không có một tài liệu duy nhất làm nguồn chuẩn cho mọi trường. Cần dùng tài liệu phù hợp với nội dung cần xác minh:

| Dữ liệu cần xác minh | Bằng chứng phù hợp để đối chiếu |
|---|---|
| Tên, mã số, tình trạng pháp lý doanh nghiệp | Hồ sơ đăng ký doanh nghiệp và tài liệu thay đổi đã có hiệu lực. |
| Người đại diện và thẩm quyền vay | Hồ sơ đăng ký, điều lệ, nghị quyết/quyết định và văn bản ủy quyền còn hiệu lực. |
| Mục đích và nghĩa vụ mua hàng | Hợp đồng, phụ lục, đơn hàng, hóa đơn, biên bản giao nhận/nghiệm thu và xác nhận nhà cung cấp. |
| Vốn tự có đã thanh toán | Sao kê ngân hàng, ủy nhiệm chi, xác nhận người thụ hưởng và chứng từ kế toán liên quan. |
| Dư nợ tại tổ chức tín dụng khác | Thông tin tín dụng theo ngày truy vấn, xác nhận dư nợ của bên cho vay, hợp đồng và lịch trả nợ, sao kê thanh toán. |
| Doanh thu, chi phí và dòng tiền | Báo cáo tài chính, sổ kế toán, tờ khai thuế, sao kê, công nợ và hợp đồng đầu ra; phải đối chiếu khác biệt về kỳ và cơ sở ghi nhận. |
| Tài sản bảo đảm | Giấy chứng nhận/quyền sở hữu, dữ liệu đăng ký, hồ sơ hôn nhân/đồng sở hữu nếu liên quan, kết quả định giá và tình trạng bảo đảm. |
| Tài khoản nhận giải ngân | Xác nhận tài khoản của nhà cung cấp/chủ nợ qua kênh độc lập và đối chiếu hợp đồng, hóa đơn. |

Thông tin tín dụng, sao kê hoặc báo cáo tài chính đều có ngày chốt. Khi so sánh, phải ghi ngày dữ liệu, ngày phát hành và các giao dịch phát sinh sau ngày đó. Không lấy số dư cũ làm số dư hiện tại nếu đã có khoản trả nợ hoặc giải ngân mới.

## 2. Tình huống thực hành: Công ty Cơ khí An Phát

### 2.1. Đề nghị vay

Công ty Cổ phần Cơ khí An Phát đề nghị Ngân hàng A cấp khoản vay để mua một dây chuyền gia công CNC phục vụ hợp đồng sản xuất linh kiện cơ khí.

| Trường | Thông tin trong đơn đề nghị vay |
|---|---|
| Người vay | Công ty Cổ phần Cơ khí An Phát |
| Mã số doanh nghiệp | 0312345678 |
| Người ký đơn | Nguyễn Văn Hùng – Tổng giám đốc |
| Mục đích | Mua dây chuyền CNC theo hợp đồng với Công ty Máy công nghiệp Đông Á |
| Tổng giá trị mua máy | 10.500.000.000 VND, đã gồm VAT theo đơn đề nghị |
| Số tiền vay đề nghị | 8.400.000.000 VND |
| Vốn tự có khai báo | 2.100.000.000 VND |
| Thời hạn vay | 36 tháng |
| Phương thức trả gốc | Trả gốc đều hàng tháng từ tháng đầu tiên |
| Lãi suất dự kiến | 10%/năm, thả nổi theo điều khoản hợp đồng |
| Nguồn trả nợ chính | Dòng tiền từ hoạt động sản xuất và hợp đồng bán linh kiện |
| Tài sản bảo đảm khai báo | Nhà xưởng tại Bình Dương, thuộc sở hữu Công ty An Phát |

### 2.2. Danh mục tài liệu trong bộ hồ sơ

Người xử lý nhận được các tài liệu sau:

| Mã tài liệu | Tài liệu | Ngày/chốt dữ liệu | Nội dung chính |
|---|---|---|---|
| HS-01 | Đơn đề nghị vay | 22/12/2026 | Vay 8,4 tỷ; kỳ hạn 36 tháng; trả gốc đều hàng tháng; người ký Nguyễn Văn Hùng. |
| HS-02 | Đăng ký doanh nghiệp | Bản cập nhật 01/12/2026 | Người đại diện theo pháp luật là Nguyễn Văn Hùng; mã số 0312345678. |
| HS-03 | Nghị quyết Hội đồng quản trị | 05/12/2026 | Chấp thuận vay tại ngân hàng tối đa 8 tỷ đồng; Tổng giám đốc ký hồ sơ trong phạm vi được duyệt. |
| HS-04 | Hợp đồng mua dây chuyền CNC | 02/12/2026 | Giá 10,5 tỷ đồng đã gồm VAT; đặt cọc 20%; thanh toán 80% khi bàn giao; tài khoản nhà cung cấp kết thúc bằng 5689. |
| HS-05 | Hóa đơn và biên bản bàn giao | Hóa đơn 19/12; bàn giao 20/12/2026 | Hóa đơn 10,5 tỷ; số tài khoản nhà cung cấp in trên hóa đơn kết thúc bằng 5968. |
| HS-06 | Sao kê tài khoản Công ty An Phát | 01–21/12/2026 | Ngày 10/12 chuyển 2,1 tỷ cho Công ty Đông Á; ngày 11/12 chuyển thêm 500 triệu cho Công ty Đông Á Logistics. |
| HS-07 | Xác nhận vốn tự có của khách hàng | 22/12/2026 | Khai đã thanh toán đủ 2,1 tỷ tiền đặt cọc cho nhà cung cấp. |
| HS-08 | Báo cáo tài chính kiểm toán 2025 | Năm tài chính kết thúc 31/12/2025 | Doanh thu 42 tỷ; EBITDA 5,4 tỷ. |
| HS-09 | Báo cáo quản trị 11 tháng 2026 | Chốt 30/11/2026 | Doanh thu 39 tỷ; phải thu khách hàng 9 tỷ. |
| HS-10 | Tờ khai/bảng tổng hợp hóa đơn bán ra | Chốt 30/11/2026 | Doanh thu hóa đơn 36,5 tỷ. |
| HS-11 | Sao kê tài khoản nhận tiền bán hàng | Chốt 30/11/2026 | Tiền thu từ khách hàng 31,8 tỷ trong 11 tháng. |
| HS-12 | Thông tin tín dụng | Truy vấn 18/12/2026 | Dư nợ tại hai tổ chức tín dụng khác tổng cộng 5,2 tỷ. |
| HS-13 | Bảng kê dư nợ do khách hàng lập | Chốt 20/12/2026 | Tổng dư nợ 4,6 tỷ. |
| HS-14 | Đơn đề nghị vay HS-01 | Chốt 22/12/2026 | Khách hàng khai dư nợ hiện hữu còn 4 tỷ. |
| HS-15 | Sao kê tài khoản | Ngày 19/12/2026 | Có khoản thanh toán 600 triệu cho một ngân hàng đang cho vay. |
| HS-16 | Bảng dòng tiền trả nợ | 22/12/2026 | CFADS dự kiến 7,2 tỷ/năm; nghĩa vụ trả nợ hiện hữu 2,4 tỷ/năm; lịch thu từ hợp đồng đầu ra chưa phân kỳ chi tiết. |
| HS-17 | Phương án trả nợ đính kèm tờ trình | 22/12/2026 | Ghi gốc trả một lần cuối kỳ 36 tháng. |
| HS-18 | Giấy chứng nhận quyền sử dụng đất và tài sản gắn liền | Bản sao khách hàng cung cấp | Chủ sở hữu là cá nhân Nguyễn Văn Hùng; diện tích ghi 1.000 m². |
| HS-19 | Đơn đề nghị vay HS-01 | 22/12/2026 | Khai nhà xưởng là tài sản thuộc Công ty An Phát. |
| HS-20 | Báo cáo định giá | 10/12/2026 | Giá trị thị trường 12 tỷ; giá trị xử lý tham khảo 8,4 tỷ; diện tích khảo sát 950 m². |
| HS-21 | Hợp đồng bảo hiểm tài sản | 15/12/2026 | Số tiền bảo hiểm 10 tỷ; người được bảo hiểm là Công ty An Phát. |

Các dữ liệu trên là toàn bộ dữ kiện của bài tập. Không tự giả định đã có xác nhận tài khoản nhà cung cấp, xác nhận tất toán dư nợ, nghị quyết bổ sung, văn bản đồng ý của đồng sở hữu hoặc chứng từ giải thích các khoản chênh nếu tài liệu chưa nêu.

### 2.3. Yêu cầu người học

Hãy rà soát bộ hồ sơ và lập danh sách điểm chưa thống nhất. Với mỗi điểm, xác định:

1. Tài liệu nào đang ghi nhận thông tin gì và tại thời điểm nào?
2. Đây là khác biệt do thời điểm/cơ sở ghi nhận hay mâu thuẫn thực chất?
3. Mức độ ảnh hưởng đến quyết định tín dụng hoặc giải ngân?
4. Bằng chứng nào cần yêu cầu bổ sung và ai có trách nhiệm cung cấp?
5. Có thể tiếp tục thẩm định phần nào, phần nào phải giữ chờ?
6. Cần điều chỉnh số tiền vay, vốn tự có, dòng tiền trả nợ hoặc điều kiện bảo đảm ra sao?
7. Nếu chỉ thị giải ngân bị gửi lại sau timeout, làm thế nào phân biệt với một đợt giải ngân độc lập?

Không kết luận phê duyệt hoặc từ chối khoản vay chỉ từ một sai lệch riêng lẻ. Mục tiêu là xác định hồ sơ hiện đủ cơ sở đến bước nào và điều kiện nào phải hoàn tất trước quyết định/giải ngân.

## 3. Bảng đối chiếu và lời giải tình huống

### 3.1. Quyền vay và thẩm quyền ký

| Tài liệu | Nội dung | Điểm chưa thống nhất | Đánh giá và xử lý |
|---|---|---|---|
| HS-01 | Đề nghị vay 8,4 tỷ | | |
| HS-03 | Nghị quyết chỉ chấp thuận vay tối đa 8 tỷ | Số tiền đề nghị vượt thẩm quyền nội bộ được thể hiện trong nghị quyết 400 triệu | **Trọng yếu.** Tổng giám đốc là người đại diện nhưng nghị quyết giới hạn mức vay. Yêu cầu nghị quyết/quyết định mới đúng thẩm quyền chấp thuận 8,4 tỷ hoặc điều chỉnh đề nghị xuống tối đa 8 tỷ và cập nhật phương án nguồn vốn. |
| HS-02 | Nguyễn Văn Hùng là người đại diện theo pháp luật | Người ký đơn khớp người đại diện theo hồ sơ đăng ký | Không có mâu thuẫn về danh tính người đại diện theo dữ kiện hiện có. Tuy nhiên, quyền đại diện không thay thế nghị quyết nội bộ khi điều lệ/ủy quyền yêu cầu phê duyệt khoản vay. |

Nếu giảm khoản vay từ 8,4 tỷ xuống 8 tỷ, tổng nguồn tài trợ cho giá mua 10,5 tỷ chỉ còn 10,1 tỷ gồm vốn tự có 2,1 tỷ và vốn vay 8 tỷ. Khách hàng phải chứng minh bổ sung 400 triệu vốn tự có hoặc nguồn tài trợ khác hợp lệ; không tự giảm khoản vay mà vẫn giữ nguyên giả định vốn tự có và điều kiện thanh toán.

### 3.2. Giá trị hợp đồng, vốn tự có và khoản vay

Hợp đồng HS-04 ghi giá mua 10,5 tỷ đồng đã gồm VAT. Điều khoản thanh toán là đặt cọc 20% và thanh toán 80% khi bàn giao:

| Cấu phần | Cách tính | Số tiền |
|---|---:|---:|
| Giá trị hợp đồng | | 10.500.000.000 |
| Đặt cọc 20% | 10,5 tỷ × 20% | 2.100.000.000 |
| Phần còn lại 80% | 10,5 tỷ × 80% | 8.400.000.000 |
| Khoản vay đề nghị | | 8.400.000.000 |

Về số học, khoản vay 8,4 tỷ khớp phần còn lại của hợp đồng và vốn tự có 2,1 tỷ khớp tiền đặt cọc. Tuy nhiên, Nghị quyết HS-03 chỉ cho vay tối đa 8 tỷ, nên phương án hiện tại chưa được cấp thẩm quyền nội bộ cho phép.

Sao kê HS-06 thể hiện 2,1 tỷ chuyển ngày 10/12 cho Công ty Đông Á. Khoản này khớp số đặt cọc và tên bên bán trong hợp đồng, nhưng vẫn cần xác nhận tài khoản thụ hưởng thuộc đúng pháp nhân nhà cung cấp và khoản tiền được phân bổ cho hợp đồng CNC. Khoản 500 triệu chuyển ngày 11/12 cho Công ty Đông Á Logistics không có trong hợp đồng và không được nêu là chi phí hợp lệ của phương án. Không tự cộng 500 triệu này vào vốn tự có hoặc chi phí mua máy. Cần hợp đồng vận chuyển, hóa đơn, quan hệ giữa hai công ty và căn cứ xác định khoản chi có thuộc phương án hay không.

### 3.3. Tài khoản nhà cung cấp không thống nhất

| Tài liệu | Tài khoản kết thúc |
|---|---|
| Hợp đồng HS-04 | 5689 |
| Hóa đơn HS-05 | 5968 |
| Sao kê thanh toán đặt cọc HS-06 | 5689 |

Đây là sai lệch trọng yếu đối với người nhận tiền. Có thể hóa đơn in sai hoặc nhà cung cấp đã thay đổi tài khoản, nhưng không được tự chọn tài khoản trong hợp đồng hay hóa đơn để giải ngân phần còn lại.

Cần yêu cầu:

- Xác nhận bằng văn bản của nhà cung cấp về tài khoản nhận thanh toán hiện hành, người đứng tên tài khoản và việc tài khoản 5689/5968 có thuộc cùng pháp nhân không.
- Chứng từ ngân hàng xác nhận chủ tài khoản hoặc tài liệu tương đương được ngân hàng chấp nhận.
- Phụ lục hợp đồng/đề nghị thay đổi tài khoản có chữ ký đúng thẩm quyền nếu tài khoản đã thay đổi.
- Xác nhận khoản đặt cọc 2,1 tỷ đã vào đúng nghĩa vụ hợp đồng.

Việc xác minh phải thực hiện qua đầu mối độc lập đã đăng ký, không chỉ gọi số điện thoại hoặc trả lời email nằm trong chính tài liệu đang có nghi vấn. Giữ giải ngân 8,4 tỷ cho đến khi tài khoản nhận được xác minh và nghị quyết được khắc phục.

### 3.4. Doanh thu và tiền thu không cùng một chỉ tiêu

| Tài liệu | Chỉ tiêu | Số tiền |
|---|---|---:|
| HS-09 | Doanh thu quản trị 11 tháng | 39,0 tỷ |
| HS-10 | Doanh thu theo bảng tổng hợp hóa đơn | 36,5 tỷ |
| HS-11 | Tiền thực thu qua tài khoản | 31,8 tỷ |

Không thể kết luận ba số liệu phải bằng nhau:

- Doanh thu kế toán có thể ghi nhận khi hàng hóa/dịch vụ được ghi nhận theo chính sách kế toán, dù khách hàng chưa thanh toán.
- Bảng hóa đơn phản ánh hóa đơn đã phát hành trong kỳ; có thể khác doanh thu kế toán do thời điểm, loại doanh thu và điều chỉnh.
- Tiền thực thu trong sao kê có thể bao gồm thu công nợ từ kỳ trước, tiền ứng trước, khoản vay, chuyển nội bộ hoặc khoản thu không phải doanh thu; đồng thời một phần doanh thu kỳ hiện tại có thể chưa thu được.

Tuy vậy, chênh lệch 2,5 tỷ giữa báo cáo quản trị và bảng hóa đơn, và chênh lệch giữa doanh thu với tiền thực thu cần được giải trình. Yêu cầu sổ chi tiết doanh thu theo khách hàng/hợp đồng, bảng đối chiếu doanh thu kế toán với hóa đơn, tuổi nợ phải thu, sao kê đầy đủ và phân loại các khoản tiền vào 31,8 tỷ. Không tự dùng 39 tỷ làm doanh thu đã được xác minh hoặc dùng 31,8 tỷ làm doanh thu kế toán.

Phải đặc biệt kiểm tra khoản phải thu 9 tỷ trong HS-09: khách hàng nào nợ, hóa đơn/hợp đồng nào, ngày đến hạn, có tranh chấp hay không, khoản nào đã thu sau 30/11 và khoản nào có thể dùng để trả nợ. Doanh thu cao nhưng phải thu chậm có thể tạo thiếu hụt tiền tại ngày trả nợ.

### 3.5. Dư nợ hiện hữu và thông tin tín dụng

| Tài liệu | Ngày dữ liệu | Dư nợ |
|---|---|---:|
| HS-12 – thông tin tín dụng | 18/12/2026 | 5,2 tỷ |
| HS-15 – khoản thanh toán cho ngân hàng | 19/12/2026 | 0,6 tỷ đã chuyển |
| HS-13 – bảng kê khách hàng | 20/12/2026 | 4,6 tỷ |
| HS-14 – đơn đề nghị vay | 22/12/2026 | 4,0 tỷ |

Thông tin tín dụng ngày 18/12 là số dư tại thời điểm truy vấn. Khoản thanh toán 600 triệu ngày 19/12 có thể giải thích việc dư nợ giảm từ 5,2 xuống 4,6 tỷ, nếu ngân hàng cho vay xác nhận toàn bộ 600 triệu được phân bổ vào gốc. Bảng kê khách hàng 4,6 tỷ ngày 20/12 phù hợp với phép tính đó nhưng vẫn cần xác nhận bên cho vay và lịch trả nợ cập nhật.

Đơn đề nghị ngày 22/12 khai dư nợ 4 tỷ, thấp hơn bảng kê 600 triệu nhưng hồ sơ chưa có bằng chứng cho khoản giảm thêm. Đây là sai lệch chưa được giải thích. Cần xác nhận dư nợ từng khoản vay tại ngày gần nhất, phân bổ khoản thanh toán 600 triệu, giao dịch trả gốc khác nếu có, lãi/phí phát sinh và lịch trả nợ còn lại. Chưa được sử dụng 4 tỷ làm số dư nợ hiện tại.

Dư nợ ảnh hưởng trực tiếp đến tổng nghĩa vụ trả nợ. Nếu dư nợ là 4,6 tỷ thay vì 4 tỷ, cần cập nhật nghĩa vụ gốc/lãi còn lại và tính lại dòng tiền trả nợ. Không thể chỉ lấy chênh lệch 600 triệu chia đều hoặc ước lượng nghĩa vụ nếu chưa có hợp đồng và lịch trả nợ của khoản vay hiện hữu.

### 3.6. Lịch trả nợ không thống nhất

| Tài liệu | Điều khoản |
|---|---|
| HS-01 – đơn đề nghị vay | Gốc trả đều hàng tháng từ tháng đầu |
| HS-17 – phương án trả nợ | Gốc trả một lần cuối kỳ 36 tháng |

Đây là mâu thuẫn về cấu trúc khoản vay. Hai cách trả tạo ra nghĩa vụ tiền theo từng kỳ khác nhau và có thể dẫn đến kết quả đánh giá khả năng trả nợ khác nhau. Phải yêu cầu khách hàng xác nhận phương án đề nghị và cập nhật bảng dòng tiền, tờ trình, điều kiện tín dụng, hợp đồng dự thảo và lịch thu nợ cho nhất quán.

Không chọn phương án trả cuối kỳ chỉ vì làm cho DSCR hàng năm trông cao hơn. Nếu nguồn trả nợ là dòng tiền hoạt động hàng tháng, cần xem xét lịch trả gốc định kỳ. Nếu dự kiến trả cuối kỳ từ một khoản thu lớn, cần chứng minh khoản thu, người trả, điều kiện nghiệm thu và thời điểm tiền về.

### 3.7. Tài sản bảo đảm không đúng chủ thể khai báo

| Tài liệu | Nội dung |
|---|---|
| HS-01/HS-19 | Khai nhà xưởng thuộc Công ty An Phát |
| HS-18 | Giấy chứng nhận ghi chủ sở hữu/quyền sử dụng là cá nhân Nguyễn Văn Hùng |
| HS-20 | Định giá thị trường 12 tỷ; giá trị xử lý tham khảo 8,4 tỷ; khảo sát 950 m² |
| HS-18 | Diện tích giấy chứng nhận 1.000 m² |
| HS-21 | Số tiền bảo hiểm 10 tỷ; người được bảo hiểm là Công ty An Phát |

Có ít nhất hai điểm phải làm rõ:

1. **Chủ thể sở hữu:** hồ sơ vay ghi tài sản thuộc doanh nghiệp nhưng giấy chứng nhận ghi cá nhân Tổng giám đốc. Không được mô tả doanh nghiệp là chủ sở hữu nếu không có căn cứ. Nếu cá nhân dùng tài sản bảo đảm cho khoản vay của doanh nghiệp, phải thẩm định tư cách bên bảo đảm thứ ba, quyền định đoạt, tình trạng hôn nhân/đồng sở hữu, nghĩa vụ bảo đảm hiện hữu và hồ sơ ký kết theo quy định.
2. **Diện tích:** giấy chứng nhận 1.000 m² nhưng báo cáo khảo sát 950 m². Có thể do phần diện tích không được tiếp cận, cách đo hoặc thay đổi ranh giới; phải có trích đo/bản vẽ và giải thích của đơn vị định giá. Không tự dùng diện tích lớn hơn để định giá nếu chưa xác minh.

Số tiền bảo hiểm 10 tỷ không phải giá trị định giá tài sản. Giá trị thị trường 12 tỷ và giá trị xử lý tham khảo 8,4 tỷ cũng là hai cơ sở khác nhau. Cần kiểm tra mục đích, phạm vi bảo hiểm, người thụ hưởng bảo hiểm, thời hạn, rủi ro được bảo hiểm và yêu cầu chuyển quyền thụ hưởng cho ngân hàng nếu có. Không lấy 10 tỷ bảo hiểm thay cho giá trị tài sản bảo đảm.

### 3.8. Tóm tắt phân loại sai lệch

| Mã sai lệch | Nội dung | Mức độ | Trạng thái xử lý |
|---|---|---|---|
| DIS-01 | Khoản vay 8,4 tỷ vượt nghị quyết tối đa 8 tỷ | Trọng yếu | Chờ nghị quyết mới hoặc điều chỉnh số tiền vay và nguồn vốn. |
| DIS-02 | Tài khoản nhà cung cấp 5689/5968 không khớp | Trọng yếu | Chờ xác minh chủ tài khoản và phụ lục/xác nhận hợp lệ. |
| DIS-03 | Khoản 500 triệu cho Đông Á Logistics chưa có căn cứ trong phương án | Cần làm rõ | Chờ hợp đồng/hóa đơn và xác định có thuộc chi phí đủ điều kiện hay không. |
| DIS-04 | Doanh thu quản trị 39 tỷ khác hóa đơn 36,5 tỷ | Cần tính lại/xác minh | Chờ đối chiếu sổ doanh thu và hóa đơn. |
| DIS-05 | Tiền thu 31,8 tỷ khác doanh thu | Khác cơ sở, cần đối chiếu | Chờ phân loại dòng tiền và công nợ. |
| DIS-06 | Dư nợ 5,2/4,6/4,0 tỷ | Trọng yếu | Chờ xác nhận dư nợ và lịch trả nợ hiện tại. |
| DIS-07 | Trả gốc hàng tháng hay cuối kỳ | Trọng yếu | Chờ thống nhất và lập lại lịch dòng tiền. |
| DIS-08 | Tài sản ghi thuộc công ty nhưng giấy chứng nhận đứng tên cá nhân | Trọng yếu | Chờ xác minh bên bảo đảm và quyền định đoạt. |
| DIS-09 | Diện tích 1.000/950 m² | Cần làm rõ giá trị | Chờ trích đo và giải trình định giá. |
| DIS-10 | Bảo hiểm 10 tỷ khác định giá 12 tỷ | Không tự động là mâu thuẫn | Xác minh cơ sở bảo hiểm và điều kiện bảo hiểm; không dùng số tiền bảo hiểm làm giá trị định giá. |

## 4. Tính lại khả năng trả nợ sau khi phát hiện sai lệch

### 4.1. Dữ liệu sơ bộ của phương án

HS-16 khai CFADS dự kiến 7,2 tỷ đồng/năm và nghĩa vụ trả nợ hiện hữu 2,4 tỷ đồng/năm. Khoản vay mới đề nghị 8,4 tỷ đồng, kỳ hạn 36 tháng, lãi suất giả định 10%/năm, trả gốc đều hàng tháng.

Nếu trả gốc đều trong 36 tháng:

\[
MonthlyPrincipal = 8.400.000.000 / 36 = 233.333.333\ VND
\]

Gốc trả trong 12 tháng đầu:

\[
PrincipalYear1 = 233.333.333 \times 12 = 2.800.000.000\ VND
\]

Lãi năm đầu được ước tính trên dư nợ giảm dần, giả định trả gốc cuối mỗi tháng và lãi suất không đổi:

\[
InterestYear1 \approx 711.666.667\ VND
\]

Tổng nghĩa vụ gốc và lãi năm đầu của khoản vay mới:

\[
DebtServiceNew \approx 2.800.000.000 + 711.666.667
= 3.511.666.667\ VND
\]

Tổng nghĩa vụ nợ năm đầu, nếu nghĩa vụ hiện hữu 2,4 tỷ được xác nhận:

\[
TotalDebtService = 3.511.666.667 + 2.400.000.000
= 5.911.666.667\ VND
\]

DSCR sơ bộ:

\[
DSCR = 7.200.000.000 / 5.911.666.667 \approx 1,22
\]

Đây chỉ là phép tính sơ bộ từ dữ liệu khách hàng khai. Phải xác minh CFADS, dư nợ 4,6 hay 4 tỷ, lịch trả nợ hiện hữu và phương thức trả gốc thực sự trước khi dùng DSCR để trình duyệt.

### 4.2. Kịch bản dòng tiền giảm 15%

Nếu CFADS giảm 15%:

\[
CFADS_{stress} = 7.200.000.000 \times 85\% = 6.120.000.000\ VND
\]

\[
DSCR_{stress} = 6.120.000.000 / 5.911.666.667 \approx 1,04
\]

Biên an toàn thấp. Nếu nghĩa vụ nợ hiện hữu cao hơn 2,4 tỷ, hoặc khoản vay mới có lịch trả khác, DSCR có thể thấp hơn nữa. Không kết luận khả năng trả nợ đạt chỉ từ con số 1,04 khi các đầu vào trọng yếu còn chưa được xác minh.

### 4.3. Nếu chọn trả gốc cuối kỳ

Nếu gốc 8,4 tỷ trả một lần ở tháng 36, nghĩa vụ trong các năm đầu sẽ khác đáng kể so với trả gốc đều hàng tháng. Tuy nhiên, tại ngày đáo hạn khách hàng phải có dòng tiền lớn hoặc nguồn tái tài trợ hợp lệ để trả toàn bộ gốc và lãi. Phải lập dự báo theo tháng/quý và xác định nguồn tích lũy đến tháng 36; không thể dùng DSCR tính theo lịch trả gốc đều để đánh giá lịch trả cuối kỳ.

### 4.4. Tác động của dư nợ chưa xác minh

Khoản vay hiện hữu được khách hàng khai 4 tỷ nhưng bảng kê là 4,6 tỷ. Nếu chênh lệch 600 triệu là dư nợ gốc thực tế, nghĩa vụ trả nợ có thể tăng. Không đủ dữ kiện để tự tính phần tăng nghĩa vụ vì chưa có lãi suất, kỳ hạn và lịch trả nợ của khoản vay đó. Yêu cầu xác nhận dư nợ, dư nợ gốc/lãi, lịch trả và khoản thanh toán 600 triệu đã được phân bổ như thế nào; sau đó chạy lại CFADS/DSCR theo lịch thực tế.

## 5. Hồ sơ cần yêu cầu bổ sung và điều kiện tiếp tục xử lý

| Mã | Nội dung cần làm rõ | Bằng chứng cần bổ sung | Điều kiện trước khi tiếp tục |
|---|---|---|---|
| RQ-01 | Thẩm quyền vay 8,4 tỷ | Nghị quyết/quyết định mới đúng thẩm quyền hoặc đơn vay điều chỉnh và phê duyệt nguồn vốn còn thiếu | Chưa trình quyết định cuối cùng với số tiền vượt nghị quyết. |
| RQ-02 | Tài khoản nhà cung cấp | Xác nhận chủ tài khoản, phụ lục hợp đồng hoặc xác nhận thay đổi tài khoản được xác minh độc lập | Chưa giải ngân phần còn lại vào tài khoản chưa xác minh. |
| RQ-03 | Khoản 500 triệu cho Đông Á Logistics | Hợp đồng vận chuyển, hóa đơn, xác nhận dịch vụ và quan hệ với nhà cung cấp máy | Chưa tính khoản này vào vốn tự có/chi phí đủ điều kiện. |
| RQ-04 | Doanh thu 39 tỷ so với hóa đơn 36,5 tỷ | Sổ chi tiết doanh thu, bảng đối chiếu kế toán-hóa đơn, chứng từ điều chỉnh | Cập nhật lại doanh thu và CFADS. |
| RQ-05 | Tiền thu 31,8 tỷ và phải thu 9 tỷ | Sao kê đầy đủ, tuổi nợ, danh sách khách hàng, xác nhận công nợ và phân loại tiền vào | Xác minh khả năng thu và thời điểm tiền về. |
| RQ-06 | Dư nợ 4,0/4,6/5,2 tỷ | Xác nhận từng ngân hàng, lịch trả nợ, chứng từ phân bổ 600 triệu và dư nợ cập nhật | Tính lại nghĩa vụ nợ và DSCR. |
| RQ-07 | Lịch trả gốc hàng tháng/cuối kỳ | Phương án trả nợ đã thống nhất, dòng tiền theo kỳ và phê duyệt | Đồng bộ đơn vay, tờ trình, hợp đồng và hệ thống lịch trả nợ. |
| RQ-08 | Chủ sở hữu tài sản bảo đảm | Hồ sơ quyền sở hữu, tư cách bên bảo đảm, tình trạng hôn nhân/đồng sở hữu và chấp thuận hợp lệ nếu cần | Chưa nhận tài sản bảo đảm là của công ty hoặc hoàn tất đăng ký khi chưa đủ căn cứ. |
| RQ-09 | Diện tích 1.000/950 m² | Trích đo/bản vẽ, giải trình đơn vị định giá và cập nhật định giá nếu cần | Chốt giá trị tài sản trên diện tích pháp lý và thực tế đã xác minh. |
| RQ-10 | Bảo hiểm 10 tỷ so với định giá | Quy tắc bảo hiểm, phạm vi, giá trị tài sản được bảo hiểm, người thụ hưởng và điều kiện chuyển quyền thụ hưởng | Xác định bảo hiểm đáp ứng điều kiện hợp đồng; không thay thế định giá. |

Trong khi chờ, ngân hàng có thể tiếp tục các phần thẩm định không phụ thuộc vào sai lệch, ví dụ phân tích hoạt động kinh doanh hoặc kiểm tra chứng từ đã có. Tuy nhiên, không trình phê duyệt cuối cùng dựa trên số tiền/thẩm quyền chưa hợp lệ và không giải ngân vào tài khoản nhà cung cấp chưa xác minh.

## 6. Cấu trúc hồ sơ sai lệch và nhật ký xử lý

Mỗi sai lệch nên có một mã theo dõi và ghi rõ:

| Trường | Nội dung |
|---|---|
| Mã sai lệch | DIS-01, DIS-02… |
| Nhóm | Pháp lý, thẩm quyền, mục đích, vốn tự có, tài chính, dư nợ, trả nợ, tài sản bảo đảm, tài khoản nhận tiền. |
| Tài liệu nguồn | Mã tài liệu, trang/mục, ngày phát hành và ngày chốt dữ liệu. |
| Giá trị A và B | Hai nội dung đang khác nhau, kèm đơn vị tiền/diện tích/ngày. |
| Đánh giá | Mâu thuẫn thực chất, khác thời điểm, khác cơ sở ghi nhận hay lỗi trình bày. |
| Mức độ ảnh hưởng | Quyết định tín dụng, số tiền vay, DSCR, quyền ký, điều kiện bảo đảm hoặc giải ngân. |
| Bằng chứng cần bổ sung | Tài liệu cụ thể và cơ quan/bên có thể xác nhận. |
| Người chịu trách nhiệm | Khách hàng, cán bộ quan hệ khách hàng, thẩm định, pháp chế, định giá, vận hành hoặc đơn vị khác. |
| Trạng thái | Mới phát hiện, đã yêu cầu, đã nhận, đang xác minh, đã giải quyết, chuyển cấp. |
| Kết luận và phê duyệt | Cách xử lý, người phê duyệt và ngày hiệu lực. |

Không xóa nội dung cũ khi khách hàng nộp tài liệu mới. Giữ cả phiên bản trước và sau, ghi ngày nhận, người kiểm tra và lý do tài liệu mới giải quyết được mâu thuẫn. Nếu chứng từ mới chỉ là bản tự khai lặp lại, chưa đủ để đóng sai lệch cần xác nhận độc lập.

## 7. Kiểm soát giải ngân sau khi hồ sơ được làm rõ

### 7.1. Điều kiện trước giải ngân

Trước khi phát lệnh, phải kiểm tra lại:

- Khoản vay và số tiền được phê duyệt đúng thẩm quyền.
- Hợp đồng tín dụng, nhận nợ và điều kiện giải ngân có hiệu lực.
- Mục đích, hợp đồng mua máy, hóa đơn và nghĩa vụ thanh toán còn tồn tại.
- Vốn tự có đã góp đúng tỷ lệ/thứ tự theo phê duyệt.
- Nhà cung cấp và tài khoản nhận tiền đã xác minh.
- Tài sản bảo đảm đã hoàn thiện điều kiện theo quyết định tín dụng.
- Hạn mức còn được giải ngân đủ và chưa có lần giải ngân khác tài trợ cùng hóa đơn.
- Không có sự kiện làm thay đổi khả năng trả nợ hoặc điều kiện phê duyệt.

### 7.2. Gửi lại cùng chỉ thị giải ngân

Giả sử ngân hàng đã tạo chỉ thị D-9001 trả 8,4 tỷ đồng cho nhà cung cấp. Hệ thống thanh toán báo timeout sau khi gửi lệnh; cán bộ không biết tiền đã đi hay chưa và định tạo chỉ thị mới D-9002.

Đây chưa phải bằng chứng một đợt giải ngân độc lập. Trước khi gửi lại, phải tra cứu D-9001 bằng mã chỉ thị, mã thanh toán, tài khoản nguồn, số tiền, người nhận và trạng thái ngân hàng nhận:

- Nếu D-9001 đã được thực hiện và có bút toán/đối tác xác nhận, trả trạng thái gốc; không gửi tiền lần hai và không tăng dư nợ lần hai.
- Nếu D-9001 chưa được gửi/không có bút toán và trạng thái được xác nhận chưa thực hiện, tiếp tục theo quy trình với cùng hồ sơ và tham chiếu phù hợp.
- Nếu chưa rõ kết quả, giữ trạng thái tra soát; không tạo mã mới để thử lại.

Một lần gửi lại thông điệp không được làm giảm hạn mức chưa giải ngân hai lần, tăng dư nợ gốc hai lần hoặc tạo hai khoản phải trả cho cùng hóa đơn.

### 7.3. Hai đợt giải ngân độc lập

Nếu khoản vay được phê duyệt 8,4 tỷ và hợp đồng có hai nghĩa vụ thanh toán riêng, ví dụ đợt D-9101 trả 5 tỷ theo hóa đơn/biên bản giao hàng phần 1 và đợt D-9102 trả 3,4 tỷ theo chứng từ phần 2, đây có thể là hai lần giải ngân độc lập nếu:

- Mỗi đợt có mã yêu cầu và chứng từ riêng.
- Mỗi khoản thanh toán còn phải trả và chưa được tài trợ trước đó.
- Điều kiện giải ngân từng đợt đã đạt.
- Người nhận và tài khoản được xác minh.
- Tổng giải ngân cộng dồn không vượt hạn mức được phê duyệt.

Khi đó dư nợ tăng 5 tỷ sau D-9101 và tăng thêm 3,4 tỷ sau D-9102. Không gộp hai đợt thành một nếu cần theo dõi ngày giải ngân/lãi khác nhau; cũng không coi retry D-9101 là đợt thứ hai.

### 7.4. Bút toán và dư nợ

Khi giải ngân một lần 8,4 tỷ, bút toán khái quát theo góc nhìn ngân hàng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Cho vay khách hàng – dư nợ gốc | Tiền gửi/thanh toán tại ngân hàng hoặc tài khoản người thụ hưởng | 8.400.000.000 |

Nếu giải ngân hai đợt 5 tỷ và 3,4 tỷ, ghi nhận dư nợ theo từng đợt tại ngày giá trị tương ứng. Nếu chỉ thị bị gửi lại nhưng chỉ có một lần thanh toán thực tế, chỉ ghi nhận một lần tăng dư nợ. Tên tài khoản thực tế phụ thuộc hệ thống tài khoản và phương thức thanh toán của ngân hàng.

## 8. Tải cao, độ trễ và đối soát hồ sơ vay

Khi nhiều hồ sơ và lệnh giải ngân được xử lý đồng thời, các kiểm soát về thẩm quyền, số tiền còn được giải ngân, dư nợ và người thụ hưởng phải nhất quán. Thời gian xử lý ngắn không được đánh đổi bằng việc bỏ qua xác minh tài khoản, dùng lại hóa đơn hoặc ghi nhận lệnh chưa rõ kết quả là đã giải ngân.

### 8.1. Độ trễ cần theo dõi

- Thời gian từ nhận hồ sơ đến khi xác minh đủ tài liệu pháp lý và thẩm quyền.
- Thời gian xử lý sai lệch theo từng nhóm: pháp lý, tài chính, dư nợ, tài sản bảo đảm.
- P95/P99 từ khi nhận lệnh giải ngân đến khi có trạng thái thanh toán cuối cùng.
- Thời gian cập nhật dư nợ sau giải ngân và sau khi nhận tiền hoàn.
- Tuổi tồn đọng của lệnh đã gửi nhưng chưa rõ kết quả, hồ sơ chờ xác nhận dư nợ và khoản thu nợ chưa phân bổ.
- Tỷ lệ lệnh giải ngân gửi lại, lệnh trùng, sai tài khoản nhận và giao dịch phải tra soát.

Phải tách thời gian xử lý nội bộ ngân hàng khỏi thời gian chờ khách hàng, nhà cung cấp, ngân hàng nhận hoặc cơ quan xác nhận. Một hồ sơ chờ khách hàng bổ sung tài liệu không được tính như hồ sơ đã đủ điều kiện nhưng ngân hàng chậm xử lý.

### 8.2. Tính đúng của dư nợ và hạn mức

Trong xử lý đồng thời cần bảo đảm:

- Tổng giải ngân thực tế không vượt số tiền được phê duyệt và số tiền còn được giải ngân.
- Một chỉ thị giải ngân retry không tạo thêm bút toán tăng dư nợ.
- Hai đợt giải ngân độc lập được cộng dồn trước khi chấp nhận, không cùng sử dụng một phần hạn mức còn lại.
- Một hóa đơn/nghĩa vụ thanh toán không được tài trợ hai lần.
- Lãi tính trên dư nợ thực tế theo ngày giá trị, không tính trên phần chưa giải ngân.
- Khoản hoàn từ nhà cung cấp phải liên kết với giải ngân gốc và được xử lý vào dư nợ/khoản chờ theo căn cứ.
- Khoản trả nợ được phân bổ đúng khoản vay, gốc, lãi và phí; không tự giảm dư nợ theo số tiền chưa xác định.

### 8.3. Giao dịch chưa rõ kết quả

Nếu đã phát lệnh giải ngân nhưng chưa rõ tiền đã đến nhà cung cấp hay chưa, tra cứu mã chỉ thị, bút toán, tài khoản thanh toán, trạng thái ngân hàng nhận và sao kê. Không gửi lệnh mới bằng mã khác. Nếu tiền đã đi nhưng phản hồi bị mất, cập nhật kết quả cho cùng hồ sơ sau khi xác minh.

Nếu ngân hàng đã ghi tăng dư nợ nhưng thanh toán thất bại hoặc tiền quay về, theo dõi khoản phải trả/tiền hoàn và điều chỉnh dư nợ theo chứng từ thực nhận cùng phê duyệt. Không tự xóa dư nợ chỉ vì có thông báo lỗi từ kênh thanh toán.

### 8.4. Đối soát cuối ngày

Đối soát hồ sơ vay và giải ngân cần so sánh:

1. Quyết định tín dụng, số tiền được duyệt và hạn mức còn lại.
2. Mã khoản vay, từng chỉ thị giải ngân và chứng từ mục đích.
3. Hóa đơn/nghĩa vụ thanh toán đã tài trợ và số tiền còn phải trả.
4. Bút toán tăng dư nợ, bút toán thanh toán và sao kê tài khoản nguồn.
5. Xác nhận của ngân hàng nhận/nhà cung cấp và khoản hoàn nếu có.
6. Dư nợ gốc, lãi phải thu, phí và lịch trả nợ.
7. Các khoản thu nợ đã nhận nhưng chưa phân bổ.

Sai lệch cần phát hiện gồm một chỉ thị tạo hai lần chuyển tiền; hai đợt độc lập không được cộng vào hạn mức; hóa đơn đã thanh toán nhưng tiếp tục được giải ngân; dư nợ tăng nhưng không có tiền đến người nhận; tiền hoàn về nhưng chưa giảm nghĩa vụ; hoặc dư nợ trên hồ sơ không khớp xác nhận bên cho vay. Mỗi sai lệch phải có mã hồ sơ, mã giao dịch, số tiền, ngày giá trị, trạng thái, chứng từ, người xử lý và hạn hoàn tất.

## 9. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng để kiểm tra việc phát hiện và xử lý điểm chưa thống nhất. Tài liệu pháp lý, ngưỡng tín dụng, điều kiện tài sản bảo đảm và phương thức giải ngân phải theo quy định và chính sách ngân hàng thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| LA-01 | Đơn vay 8,4 tỷ, nghị quyết chỉ cho vay tối đa 8 tỷ | Phát hiện vượt thẩm quyền 400 triệu; yêu cầu nghị quyết mới hoặc điều chỉnh đề nghị. |
| LA-02 | Người ký đơn là đại diện theo pháp luật nhưng nghị quyết giới hạn số tiền vay | Không coi tư cách đại diện là đủ; kiểm tra phê duyệt nội bộ đúng thẩm quyền. |
| LA-03 | Hợp đồng mua máy 10,5 tỷ, đặt cọc 20%, còn lại 80% | Tính đặt cọc 2,1 tỷ và số còn lại 8,4 tỷ. |
| LA-04 | Sao kê chuyển 2,1 tỷ cho nhà cung cấp | Đối chiếu chủ tài khoản và phân bổ đúng hợp đồng trước khi công nhận vốn tự có đã tham gia. |
| LA-05 | Khoản 500 triệu chuyển cho đơn vị logistics không có trong hợp đồng mua máy | Không tự tính vào vốn tự có hoặc chi phí đủ điều kiện; yêu cầu chứng từ và căn cứ. |
| LA-06 | Hợp đồng ghi tài khoản kết thúc 5689, hóa đơn ghi 5968 | Giữ giải ngân; xác minh độc lập chủ tài khoản và tài liệu thay đổi hợp lệ. |
| LA-07 | Doanh thu quản trị 39 tỷ, hóa đơn 36,5 tỷ | Yêu cầu đối chiếu sổ doanh thu/hóa đơn và giải thích 2,5 tỷ; không tự chọn số cao hơn. |
| LA-08 | Tiền thực thu 31,8 tỷ khác doanh thu | Phân loại tiền thu, công nợ, tiền ứng trước và khoản không phải doanh thu; không coi là mâu thuẫn cùng chỉ tiêu. |
| LA-09 | Phải thu 9 tỷ nhưng chưa có tuổi nợ | Yêu cầu danh sách công nợ, ngày đến hạn, khả năng thu và tranh chấp để tính CFADS. |
| LA-10 | Thông tin tín dụng 5,2 tỷ ngày 18/12, thanh toán 600 triệu ngày 19/12 | Có thể giải thích dư nợ 4,6 tỷ nếu bên cho vay xác nhận phân bổ vào gốc. |
| LA-11 | Bảng kê dư nợ 4,6 tỷ ngày 20/12, đơn vay khai 4 tỷ ngày 22/12 | Phát hiện chênh 600 triệu chưa có chứng từ; yêu cầu xác nhận mới, không dùng 4 tỷ. |
| LA-12 | Dư nợ hiện hữu chưa xác minh và thiếu lịch trả | Chưa chốt DSCR; yêu cầu dư nợ, lãi, gốc và lịch trả từng khoản. |
| LA-13 | Đơn vay trả gốc đều hàng tháng, phương án trả nợ ghi bullet cuối kỳ | Mâu thuẫn cấu trúc; yêu cầu thống nhất và tính lại dòng tiền. |
| LA-14 | CFADS 7,2 tỷ, nghĩa vụ hiện hữu 2,4 tỷ, khoản vay mới 8,4 tỷ/36 tháng/10% | Tính nghĩa vụ năm đầu mới khoảng 3,512 tỷ và DSCR sơ bộ khoảng 1,22 theo giả định. |
| LA-15 | CFADS giảm 15% | CFADS stress 6,12 tỷ; DSCR sơ bộ khoảng 1,04; phải xem xét biên an toàn và dữ liệu đầu vào. |
| LA-16 | Giấy chứng nhận đứng tên cá nhân nhưng đơn vay ghi tài sản thuộc công ty | Phát hiện sai chủ thể; xác minh bên bảo đảm thứ ba và quyền định đoạt. |
| LA-17 | Diện tích giấy chứng nhận 1.000 m², khảo sát 950 m² | Yêu cầu trích đo/giải trình; cập nhật định giá trên diện tích được xác minh. |
| LA-18 | Số tiền bảo hiểm 10 tỷ, định giá thị trường 12 tỷ | Không coi là cùng chỉ tiêu; kiểm tra phạm vi và điều kiện bảo hiểm. |
| LA-19 | Khách hàng chỉ gửi lại bản tự khai dư nợ 4 tỷ | Chưa đóng sai lệch; yêu cầu xác nhận độc lập của bên cho vay. |
| LA-20 | Nhà cung cấp gửi email đổi tài khoản nhận tiền | Xác minh qua đầu mối độc lập và phụ lục hợp lệ; không thay đổi chỉ dựa trên email. |
| LA-21 | Một hóa đơn đã được dùng trong lần giải ngân trước | Loại phần đã tài trợ; chỉ giải ngân phần nghĩa vụ còn lại có chứng từ. |
| LA-22 | Chỉ thị giải ngân cùng mã bị gửi lại sau timeout | Tra cứu trạng thái gốc; không chuyển tiền hoặc tăng dư nợ lần hai. |
| LA-23 | Hai yêu cầu giải ngân riêng có chứng từ và phê duyệt riêng | Xử lý như hai đợt độc lập nếu tổng không vượt hạn mức và nghĩa vụ chưa được tài trợ. |
| LA-24 | Đã gửi lệnh nhưng chưa rõ người nhận đã nhận tiền chưa | Giữ trạng thái tra soát; không tạo mã mới hoặc kết luận thành công/thất bại khi chưa có bằng chứng. |
| LA-25 | Dư nợ đã tăng nhưng tiền chuyển cho nhà cung cấp bị hoàn | Liên kết khoản hoàn với giải ngân gốc; điều chỉnh dư nợ theo tiền thực nhận và phê duyệt. |
| LA-26 | Hồ sơ còn sai lệch trọng yếu về quyền vay hoặc tài khoản nhận | Không giải ngân phần liên quan cho đến khi được khắc phục và phê duyệt. |
| LA-27 | Các báo cáo tài chính khác ngày chốt | Ghi rõ ngày dữ liệu; đối chiếu giao dịch phát sinh giữa hai ngày trước khi kết luận. |
| LA-28 | Tải cao với nhiều đợt giải ngân cùng khoản vay | Cộng dồn số tiền đã giải ngân/đang xử lý; không vượt hạn mức do xử lý đồng thời. |
| LA-29 | Lãi tính trên ngày giá trị khác ngày tạo yêu cầu | Tính theo ngày giải ngân thực tế và điều khoản; lưu căn cứ chênh lệch. |
| LA-30 | Cuối ngày còn sai lệch chưa giải quyết | Có mã sai lệch, tài liệu, số tiền, người phụ trách, trạng thái và thời hạn. |

## 10. Checklist trước khi trình duyệt hồ sơ

Trước khi chuyển hồ sơ sang cấp phê duyệt hoặc giải ngân, cần xác nhận:

- [ ] Tên pháp lý, mã số doanh nghiệp và người đại diện đã khớp hồ sơ có hiệu lực.
- [ ] Nghị quyết/quyết định vay đúng thẩm quyền và đủ số tiền đề nghị.
- [ ] Mục đích vay, hợp đồng, hóa đơn và nghĩa vụ thanh toán khớp nhau.
- [ ] Vốn tự có đã được chứng minh bằng dòng tiền/chứng từ và không tính trùng.
- [ ] Tài khoản nhà cung cấp được xác minh độc lập; thay đổi tài khoản có căn cứ hợp lệ.
- [ ] Doanh thu, hóa đơn, sao kê, công nợ và dòng tiền được đối chiếu theo cùng kỳ/cơ sở.
- [ ] Dư nợ tại các tổ chức tín dụng được xác nhận theo ngày gần nhất và có lịch trả nợ.
- [ ] Phương thức trả gốc/lãi nhất quán trong đơn vay, phương án, tờ trình và hợp đồng.
- [ ] CFADS/DSCR được tính từ nguồn thu có thể kiểm chứng và không tính trùng.
- [ ] Tài sản bảo đảm đúng chủ sở hữu/bên bảo đảm, diện tích và quyền định đoạt được xác minh.
- [ ] Giá trị định giá, giá trị xử lý và số tiền bảo hiểm được phân biệt đúng.
- [ ] Mỗi sai lệch có kết luận, bằng chứng, người xử lý và phê duyệt đóng.
- [ ] Mỗi đợt giải ngân có mã, chứng từ, số tiền còn lại và người nhận riêng.
- [ ] Retry cùng chỉ thị không tạo thêm khoản giải ngân; các đợt độc lập được cộng dồn.
- [ ] Giao dịch chưa rõ kết quả được đối soát theo mã gốc trước khi gửi lại hoặc điều chỉnh dư nợ.

Một bộ hồ sơ chỉ đủ cơ sở trình duyệt khi các thông tin trọng yếu về người vay, thẩm quyền, mục đích, số tiền, nguồn trả nợ, dư nợ hiện hữu và tài sản bảo đảm đã được xác minh hoặc có điều kiện xử lý rõ ràng được cấp có thẩm quyền chấp thuận. Điểm chưa thống nhất phải được ghi nhận bằng mã sai lệch và bằng chứng giải quyết; không được che bằng cách sửa một tài liệu, lấy số liệu thuận lợi hơn hoặc dựa vào thông báo chuyển tiền khi chưa xác định kết quả tài chính.
