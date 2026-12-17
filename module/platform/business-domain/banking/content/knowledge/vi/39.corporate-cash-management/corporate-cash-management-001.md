# Cấu trúc tài khoản của doanh nghiệp và các đơn vị thành viên

Doanh nghiệp có thể vận hành nhiều tài khoản tại một hoặc nhiều ngân hàng để thu tiền bán hàng, thanh toán nhà cung cấp, trả lương, nộp thuế, quản lý ngoại tệ và dự trữ thanh khoản. Khi có công ty mẹ, công ty con, chi nhánh hoặc đơn vị kinh doanh, ngân hàng cần hiểu rõ tài khoản nào thuộc pháp nhân nào, ai được quyền giao dịch, số dư nào được phép tập trung và giao dịch điều chuyển tiền có tạo nghĩa vụ nội bộ hay không.

Một cấu trúc tài khoản tốt phải trả lời được:

- Pháp nhân nào đứng tên và sở hữu số dư trên từng tài khoản?
- Tài khoản được mở để phục vụ mục đích nào và có hạn chế sử dụng nào?
- Tài khoản nào được nhóm chung để xem báo cáo, tài khoản nào thực sự tham gia điều chuyển tiền?
- Công ty mẹ, đơn vị thành viên và người dùng nào được xem số dư, lập lệnh, duyệt lệnh hoặc quản trị hồ sơ?
- Hạn mức được tính riêng từng tài khoản, theo pháp nhân hay tổng cả nhóm?
- Khi chuyển tiền giữa các tài khoản, tiền có đổi chủ sở hữu hay phát sinh khoản phải thu/phải trả nội bộ?

Ví dụ, Tập đoàn Minh Hải có công ty mẹ Minh Hải Holdings và hai công ty con là Minh Hải Logistics, Minh Hải Retail. Mỗi pháp nhân có tài khoản riêng. Tập đoàn muốn xem số dư hợp nhất và tập trung tiền nhàn rỗi về tài khoản trung tâm. Ngân hàng phải phân biệt việc nhóm tài khoản để báo cáo với việc thực sự chuyển tiền từ tài khoản công ty con sang tài khoản công ty mẹ. Hai việc này có quyền, chứng từ và tác động kế toán khác nhau.

## 1. Các lớp trong cấu trúc tài khoản doanh nghiệp

Không nên coi mọi tài khoản hiển thị dưới một nhóm trên ngân hàng điện tử là tài khoản của cùng một chủ thể. Cần phân biệt các lớp sau:

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| Nhóm doanh nghiệp/tập đoàn | Cấu trúc quan hệ phục vụ quản trị và báo cáo | Tập đoàn Minh Hải |
| Pháp nhân | Chủ thể đứng tên hợp đồng và chịu quyền/nghĩa vụ | Minh Hải Holdings, Minh Hải Logistics |
| Đơn vị phụ thuộc | Chi nhánh, địa điểm kinh doanh hoặc đơn vị nội bộ theo tư cách pháp lý | Chi nhánh miền Nam của Logistics |
| Tài khoản ngân hàng | Tài khoản thanh toán/tiền gửi đứng tên chủ thể hợp lệ | Tài khoản VND thu tiền của Logistics |
| Nhóm tài khoản | Nhóm logic để lọc, phân quyền, báo cáo hoặc quản trị | Nhóm tài khoản vận hành |
| Cấu trúc tài khoản mẹ-con | Quan hệ quản lý hoặc điều chuyển tiền được xác định trong sản phẩm | Tài khoản trung tâm và tài khoản thành viên |
| Tài khoản ảo (virtual account) | Mã nhận diện khoản thu/khách hàng/hóa đơn, thường ánh xạ về tài khoản thu thực | Mã VA riêng cho từng đại lý |
| Thỏa thuận cash pooling | Căn cứ tập trung số dư, bù trừ lãi hoặc điều chuyển tiền | Thỏa thuận zero balancing giữa các thành viên |

### 1.1. Pháp nhân đứng tên tài khoản

Pháp nhân đứng tên là chủ thể có quan hệ tài khoản với ngân hàng. Hồ sơ tài khoản phải liên kết đúng tên pháp lý, mã định danh, người đại diện/người được ủy quyền, địa chỉ và thông tin pháp lý cần thiết.

Nếu công ty con là pháp nhân độc lập, tài khoản đứng tên công ty con thuộc quyền và nghĩa vụ của công ty con theo hợp đồng. Công ty mẹ không tự động trở thành chủ sở hữu số dư chỉ vì có quan hệ sở hữu hoặc được xem tài khoản trên cùng một màn hình quản trị.

Nếu chi nhánh/đơn vị là đơn vị phụ thuộc không có tư cách pháp nhân riêng, tài khoản có thể đứng tên pháp nhân chủ quản với thông tin đơn vị sử dụng/địa điểm theo hồ sơ ngân hàng. Cần xác định đúng chủ thể mở tài khoản và người được ủy quyền giao dịch; không suy ra chỉ từ tên đơn vị.

### 1.2. Nhóm tài khoản để quản trị

Nhóm tài khoản là cách gom các tài khoản theo mục đích hoặc đơn vị. Ví dụ:

- Nhóm tài khoản thu tiền bán hàng.
- Nhóm tài khoản thanh toán nhà cung cấp.
- Nhóm tài khoản trả lương.
- Nhóm tài khoản nộp thuế.
- Nhóm tài khoản ngoại tệ.
- Nhóm tài khoản dự án/đầu tư.

Việc đưa tài khoản vào cùng nhóm có thể hỗ trợ báo cáo, lọc giao dịch, phân quyền hoặc cấu hình hạn mức. Bản thân việc nhóm không chuyển tiền, không thay đổi chủ tài khoản và không tạo quyền sử dụng số dư của pháp nhân khác.

### 1.3. Tài khoản mẹ-con

Thuật ngữ tài khoản mẹ-con có thể mô tả các cấu trúc khác nhau tùy sản phẩm:

- Quan hệ quản trị: tài khoản trung tâm hiển thị cùng các tài khoản thành viên.
- Quan hệ phân quyền: người quản trị ở cấp mẹ được xem hoặc thao tác trên một số tài khoản con.
- Quan hệ tập trung tiền: số dư tài khoản thành viên được chuyển về tài khoản trung tâm theo lịch/quy tắc.
- Quan hệ bù trừ lãi: ngân hàng tính lãi trên số dư tổng hợp của nhóm mà không nhất thiết chuyển tiền thực tế.

Hồ sơ sản phẩm và thỏa thuận phải nêu rõ đang sử dụng loại quan hệ nào. Không suy ra có quyền sweep hoặc quyền bù trừ lãi chỉ vì hệ thống hiển thị sơ đồ mẹ-con.

## 2. Các mô hình cấu trúc tài khoản

### 2.1. Mỗi pháp nhân quản lý tài khoản riêng

Mỗi công ty có hợp đồng và tài khoản riêng. Công ty mẹ có thể được cấp quyền xem báo cáo hợp nhất nếu các pháp nhân đã chấp thuận và ngân hàng có căn cứ phù hợp. Lệnh chuyển tiền giữa hai công ty vẫn là giao dịch giữa hai chủ thể, cần người lập/duyệt và căn cứ thanh toán.

Ưu điểm:

- Rõ quyền sở hữu số dư và trách nhiệm thanh toán.
- Dễ đối chiếu giao dịch theo từng pháp nhân.
- Hạn chế việc một công ty sử dụng tiền của công ty khác khi chưa có căn cứ.

Điểm cần quản lý là số lượng tài khoản, quyền truy cập, hạn mức và báo cáo hợp nhất.

### 2.2. Tài khoản trung tâm và tài khoản thành viên

Một tài khoản trung tâm được dùng để quản lý thanh khoản; các tài khoản thành viên vẫn giữ số dư và chủ tài khoản riêng. Mô hình này có thể chỉ là quản trị tập trung hoặc có điều chuyển tiền thực tế.

Nếu có sweep vật lý, tiền được chuyển từ tài khoản thành viên sang tài khoản trung tâm hoặc ngược lại. Cần xác định:

- Tài khoản nào được tham gia.
- Ngưỡng số dư tối thiểu/tối đa.
- Thời điểm sweep và ngày giá trị.
- Pháp nhân sở hữu từng tài khoản.
- Quy tắc tính lãi và phí.
- Cách ghi nhận khoản nội bộ nếu chuyển giữa các pháp nhân.

### 2.3. Cấu trúc thu tập trung, chi phân tán

Doanh nghiệp có thể dùng một tài khoản trung tâm để nhận tiền từ khách hàng, sau đó phân bổ doanh thu về đơn vị bán hàng hoặc tài khoản kế toán nội bộ. Hoặc các đơn vị thu tiền tại tài khoản riêng nhưng lệnh chi được lập/duyệt tập trung.

Cần phân biệt:

- Người nhận tiền trên giao dịch ngân hàng.
- Đơn vị phát sinh doanh thu hoặc công nợ.
- Pháp nhân sở hữu tài khoản nhận.
- Mã đơn vị/đơn hàng/hóa đơn dùng để phân bổ nội bộ.

Tiền vào một tài khoản không tự chứng minh doanh thu thuộc đơn vị đứng tên tài khoản; việc phân bổ doanh thu phải theo hợp đồng, chứng từ và chính sách kế toán.

### 2.4. Cấu trúc tài khoản theo đơn vị phụ thuộc

Một pháp nhân có thể có nhiều chi nhánh/đơn vị kinh doanh với tài khoản hoặc mã nhận diện thu riêng. Tùy mô hình pháp lý, tài khoản có thể đứng tên pháp nhân hoặc đơn vị được phép mở tài khoản theo quy định.

Ngân hàng cần lưu:

- Pháp nhân chủ tài khoản.
- Đơn vị sử dụng hoặc địa điểm kinh doanh.
- Người được ủy quyền giao dịch.
- Phạm vi được xem/lập/duyệt.
- Quy tắc phân bổ giao dịch về đơn vị.

Không cấp quyền chỉ dựa trên tên chi nhánh trong hồ sơ. Cần căn cứ ủy quyền và ma trận quyền của khách hàng.

## 3. Phân biệt nhóm tài khoản với cash pooling

Đây là điểm quan trọng nhất khi thiết kế cấu trúc cho tập đoàn:

| Cơ chế | Có chuyển tiền thực tế? | Số dư tài khoản thành viên | Tác động nội bộ |
|---|---|---|---|
| Nhóm tài khoản để xem báo cáo | Không | Giữ nguyên | Không phát sinh bút toán điều chuyển |
| Phân quyền quản trị | Không | Giữ nguyên | Không phát sinh khoản phải thu/phải trả |
| Physical cash pooling/sweep | Có | Tăng/giảm theo số tiền chuyển | Có thể phát sinh khoản phải thu/phải trả giữa các pháp nhân |
| Notional pooling | Thường không chuyển tiền giữa các tài khoản | Từng tài khoản giữ số dư riêng | Ngân hàng tính lãi trên cơ sở số dư tổng hợp theo thỏa thuận |
| Virtual account collection | Tiền vào tài khoản thu thực; VA là mã nhận diện | VA thường không có số dư tiền gửi độc lập | Phân bổ khoản thu theo mã VA |

Không được mô tả notional pooling như một giao dịch chuyển tiền. Cũng không được coi việc gộp số dư để báo cáo là quyền bù trừ số dư pháp lý giữa các công ty.

### 3.1. Physical cash pooling

Physical pooling chuyển tiền thật giữa tài khoản thành viên và tài khoản trung tâm theo lịch hoặc ngưỡng đã thỏa thuận. Các kiểu thường gặp:

- Zero balancing: cuối ngày đưa số dư tài khoản thành viên về 0 hoặc mức quy định bằng cách chuyển toàn bộ phần dư/thiếu.
- Target balancing: duy trì số dư mục tiêu, chuyển phần vượt hoặc bù phần thiếu.
- Threshold sweep: chỉ sweep khi số dư vượt ngưỡng trên hoặc thấp hơn ngưỡng dưới.

Mỗi lần sweep phải có mã giao dịch, tài khoản nguồn, tài khoản đích, số tiền, đồng tiền, ngày giá trị và căn cứ thỏa thuận.

### 3.2. Notional pooling

Notional pooling tổng hợp số dư dương/âm của các tài khoản để tính lãi theo thỏa thuận, trong khi tiền vẫn nằm trên từng tài khoản. Ngân hàng có thể yêu cầu bảo lãnh, cam kết hoặc cấu trúc pháp lý riêng giữa các thành viên; điều kiện cụ thể phụ thuộc sản phẩm và thị trường.

Ví dụ:

| Tài khoản | Số dư cuối ngày |
|---|---:|
| Công ty mẹ | +2 tỷ VND |
| Công ty con A | -800 triệu VND |
| Công ty con B | +300 triệu VND |
| Tổng số dư tính toán | +1,5 tỷ VND |

Số dư từng tài khoản vẫn lần lượt là +2 tỷ, -800 triệu và +300 triệu. Tổng 1,5 tỷ là số tổng hợp phục vụ cơ chế tính lãi theo thỏa thuận, không phải số dư của một tài khoản duy nhất và không chứng minh công ty mẹ sở hữu 1,5 tỷ.

### 3.3. Không có pooling

Nếu doanh nghiệp chỉ cần xem tổng số dư của các tài khoản nhưng không muốn điều chuyển tiền hoặc bù trừ lãi, ngân hàng có thể cấu hình nhóm báo cáo. Khi đó, từng tài khoản vẫn hoạt động độc lập, số dư và quyền sử dụng tiền không thay đổi.

## 4. Phân loại tài khoản theo mục đích sử dụng

Một pháp nhân có thể có nhiều tài khoản để tách dòng tiền và kiểm soát rủi ro:

| Loại tài khoản | Mục đích | Kiểm soát nghiệp vụ cần lưu ý |
|---|---|---|
| Tài khoản thanh toán chính | Thu/chi vận hành chung | Hạn mức tổng, người lập/duyệt |
| Tài khoản chuyên thu | Nhận tiền bán hàng/thu công nợ | Mã đối soát, quyền rút/chuyển, lịch sweep |
| Tài khoản chuyên chi | Thanh toán nhà cung cấp | Danh sách người nhận, hạn mức và phê duyệt |
| Tài khoản trả lương | Chi lương nhân viên | File lương, người duyệt, bảo mật dữ liệu |
| Tài khoản nộp thuế | Nộp nghĩa vụ thuế | Tham chiếu kỳ thuế, cơ quan nhận, ngày đến hạn |
| Tài khoản ngoại tệ | Nhận/chi theo đồng tiền | Quy định ngoại hối, tỷ giá và nguồn tiền |
| Tài khoản dự án | Theo dõi dòng tiền dự án | Điều kiện giải ngân/chi theo hợp đồng |
| Tài khoản ký quỹ/escrow | Giữ tiền theo điều kiện | Quyền giải ngân, điều kiện giải tỏa |
| Tài khoản dự phòng thanh khoản | Duy trì số dư dự trữ | Ngưỡng tối thiểu, quyền sử dụng |

Tên gọi trên ngân hàng điện tử không quyết định tính chất pháp lý của tài khoản. Ví dụ, đặt biệt danh “Tài khoản thuế” không tự tạo hạn chế rút tiền hoặc bảo đảm tiền chỉ được dùng để nộp thuế. Hạn chế phải có căn cứ hợp đồng/sản phẩm hoặc quy định áp dụng.

### 4.1. Tài khoản thu tập trung

Nếu khách hàng có nhiều cửa hàng/đại lý, ngân hàng có thể cấp số tài khoản hoặc mã VA riêng để nhận diện khoản thu. Tiền có thể được ghi Có vào một tài khoản thu thực; báo cáo giao dịch cần ánh xạ mã VA, cửa hàng, hóa đơn và người nộp.

Nếu mỗi cửa hàng có một tài khoản tiền gửi thật, số dư và quyền giao dịch được quản lý theo tài khoản đó. Không gọi mã VA là tài khoản tiền gửi riêng nếu sản phẩm chỉ dùng VA để nhận diện giao dịch.

### 4.2. Tài khoản chi tập trung

Doanh nghiệp có thể tập trung thanh toán nhà cung cấp từ một tài khoản, trong khi các đơn vị tạo đề nghị thanh toán. Ngân hàng cần phân biệt người tạo đề nghị, người duyệt nội bộ, người ký lệnh ngân hàng và chủ tài khoản.

Nếu một đơn vị thành viên không phải chủ tài khoản, đơn vị đó chỉ được lập/duyệt theo quyền được chủ tài khoản cấp hợp lệ. Không được tự suy ra quyền chi tiền từ quyền xem báo cáo.

## 5. Hồ sơ cấu trúc tài khoản

Ngân hàng cần lưu một hồ sơ cấu trúc có thể truy xuất và kiểm tra:

- Mã nhóm doanh nghiệp/tập đoàn.
- Danh sách pháp nhân và quan hệ sở hữu/đơn vị phụ thuộc theo hồ sơ khách hàng.
- Mã khách hàng và chủ tài khoản tại ngân hàng.
- Số tài khoản, loại tài khoản, đồng tiền, chi nhánh mở và trạng thái.
- Mục đích sử dụng và hạn chế giao dịch.
- Quan hệ nhóm/mẹ-con và loại quan hệ (báo cáo, phân quyền, pooling, VA).
- Tài khoản trung tâm, tài khoản thành viên và quy tắc tham gia.
- Thỏa thuận cash pooling, ủy quyền, bảo lãnh hoặc hợp đồng liên quan.
- Ma trận quyền, người lập/duyệt, hạn mức và ngày hiệu lực.
- Ngưỡng sweep, lịch sweep, số dư mục tiêu và cách tính phí/lãi.
- Phiên bản cấu trúc, người thay đổi, người duyệt và lịch sử hiệu lực.

### 5.1. Quan hệ tài khoản và chủ sở hữu

Mỗi tài khoản phải có một chủ tài khoản được xác định theo hồ sơ ngân hàng. Một nhóm có thể chứa tài khoản của nhiều pháp nhân, nhưng không được làm mất quan hệ sở hữu gốc.

Ví dụ:

| Pháp nhân | Tài khoản | Đồng tiền | Vai trò |
|---|---|---|---|
| Minh Hải Holdings | 001-100 | VND | Tài khoản trung tâm |
| Minh Hải Logistics | 002-210 | VND | Thu cước và vận hành |
| Minh Hải Logistics | 002-211 | USD | Thu/chi ngoại tệ |
| Minh Hải Retail | 003-310 | VND | Thu doanh thu cửa hàng |
| Minh Hải Retail | 003-311 | VND | Thanh toán nhà cung cấp |

Tất cả có thể hiển thị trong nhóm tập đoàn nếu có quyền và căn cứ phù hợp. Nhưng tài khoản 002-210 vẫn thuộc Minh Hải Logistics; tài khoản 003-310 vẫn thuộc Minh Hải Retail.

### 5.2. Tài khoản dùng chung và đồng sở hữu

Nếu sản phẩm có tài khoản đồng sở hữu hoặc tài khoản có nhiều người được quyền ký, ngân hàng phải lưu quy tắc chữ ký: một người ký, hai người cùng ký, ký theo ngưỡng hoặc quy tắc khác. Không coi đây là tài khoản mẹ-con giữa các công ty.

Với tài khoản dùng cho dự án có nhiều bên góp vốn, phải xác định ai là chủ tài khoản, ai có quyền yêu cầu giải ngân và điều kiện đồng thuận. Tên dự án hoặc tên liên danh không đủ để xác định chủ thể pháp lý.

## 6. Phân quyền quản trị và giao dịch

Quyền xem, quyền quản trị hồ sơ và quyền sử dụng tiền phải được phân biệt. Cấu trúc tài khoản doanh nghiệp thường cần nhiều vai trò:

| Vai trò | Quyền có thể được cấp | Giới hạn |
|---|---|---|
| Quản trị tập đoàn | Xem cấu trúc và tổng hợp số dư trong phạm vi được ủy quyền | Không mặc nhiên có quyền trích tiền |
| Quản trị pháp nhân | Quản lý người dùng/tài khoản của pháp nhân | Chỉ trong phạm vi pháp nhân |
| Người xem | Xem số dư, sao kê, báo cáo | Không lập/duyệt lệnh |
| Người lập lệnh | Tạo lệnh chuyển tiền/đề nghị sweep | Không tự duyệt nếu yêu cầu maker-checker |
| Người duyệt | Duyệt lệnh theo hạn mức | Không vượt quyền và phạm vi tài khoản |
| Người quản lý VA | Quản lý mã nhận diện thu | Không có quyền rút tiền chỉ từ quyền quản lý VA |
| Người đối soát | Tải sao kê, đối chiếu giao dịch | Không tự sửa bút toán ngân hàng |
| Người quản lý pooling | Theo dõi/cấu hình theo thỏa thuận | Thay đổi phải được phê duyệt |

### 6.1. Ma trận quyền theo pháp nhân và tài khoản

Quyền nên được gắn với cả pháp nhân, tài khoản, loại giao dịch và kênh. Ví dụ một kế toán của Logistics có thể xem tài khoản 002-210 và lập lệnh từ tài khoản đó, nhưng không được lập lệnh từ tài khoản của Retail.

Nếu công ty mẹ được quyền xem số dư công ty con, quyền xem không tự mở rộng thành quyền lập lệnh hoặc duyệt lệnh. Nếu công ty mẹ được phép điều chuyển tiền, cần có thỏa thuận và ủy quyền rõ phạm vi.

### 6.2. Maker-checker

Với lệnh chi hoặc thay đổi cấu trúc có rủi ro cao:

- Maker tạo yêu cầu.
- Checker kiểm tra tài khoản nguồn, tài khoản đích, số tiền và căn cứ.
- Người có thẩm quyền duyệt theo ma trận.
- Ngân hàng thực hiện khi đủ điều kiện.

Nếu chính sách yêu cầu người lập và người duyệt tách biệt, không cho cùng một người tự duyệt lệnh do mình tạo. Với doanh nghiệp có nhiều cấp duyệt, có thể cần hai hoặc nhiều chữ ký theo số tiền hoặc loại giao dịch.

### 6.3. Hạn mức

Hạn mức có thể áp dụng theo:

- Từng giao dịch.
- Tổng giao dịch trong ngày.
- Tài khoản nguồn.
- Pháp nhân.
- Người dùng/người ký.
- Kênh ngân hàng điện tử/API/quầy.
- Loại giao dịch (chuyển nội bộ, liên ngân hàng, payroll, sweep).
- Người thụ hưởng hoặc nhóm người thụ hưởng.
- Đồng tiền hoặc quốc gia nhận.

Phải xác định thứ tự kiểm tra khi nhiều hạn mức cùng áp dụng. Ví dụ lệnh 2 tỷ VND từ tài khoản công ty con có thể nằm trong hạn mức tài khoản 3 tỷ, nhưng vượt hạn mức người duyệt 1 tỷ; lệnh vẫn phải bị chặn hoặc yêu cầu cấp duyệt cao hơn.

### 6.4. Thay đổi cấu trúc và quyền

Thêm tài khoản thành viên, đổi tài khoản trung tâm, thay đổi người quản trị hoặc tăng hạn mức là các thay đổi có ảnh hưởng đến phạm vi kiểm soát tiền. Cần kiểm tra:

- Người yêu cầu có quyền đại diện pháp nhân nào.
- Hồ sơ pháp lý và ủy quyền còn hiệu lực.
- Các pháp nhân tham gia đã chấp thuận nếu cấu trúc liên quan nhiều bên.
- Người lập và người duyệt thay đổi.
- Ngày hiệu lực và lệnh đang chờ bị ảnh hưởng.
- Thông báo tới người quản trị/đơn vị liên quan.

Không cho phép một quản trị viên của công ty mẹ tự thêm tài khoản công ty con vào pool nếu chưa có căn cứ chấp thuận từ chủ tài khoản và thỏa thuận cần thiết.

## 7. Tập trung tiền giữa các pháp nhân

Khi tài khoản mẹ và tài khoản con thuộc cùng một pháp nhân, chuyển tiền giữa chúng thường là điều chuyển nội bộ của cùng chủ tài khoản. Khi tài khoản thuộc hai pháp nhân độc lập, chuyển tiền có thể làm phát sinh khoản phải thu/phải trả, khoản vay nội bộ, thanh toán công nợ hoặc giao dịch khác tùy bản chất.

### 7.1. Điều chuyển trong cùng pháp nhân

Ví dụ hai tài khoản VND cùng đứng tên Minh Hải Logistics:

- Tài khoản thu có số dư 500 triệu VND.
- Tài khoản chi cần 400 triệu VND.
- Doanh nghiệp chuyển 400 triệu từ tài khoản thu sang tài khoản chi.

Tổng tiền gửi của pháp nhân không đổi (bỏ qua phí/lãi); chỉ cơ cấu số dư giữa hai tài khoản thay đổi. Bút toán kế toán nội bộ của doanh nghiệp có thể là chuyển giữa hai tiểu khoản tiền gửi ngân hàng, không phát sinh công nợ với pháp nhân khác.

### 7.2. Điều chuyển giữa công ty con và công ty mẹ

Ví dụ Minh Hải Logistics chuyển 400 triệu VND sang tài khoản Minh Hải Holdings. Đây là giao dịch giữa hai chủ tài khoản khác nhau. Cần có căn cứ: thanh toán công nợ, góp vốn, cho vay nội bộ, phân phối lợi nhuận hoặc cơ chế cash pool được chấp thuận. Không dùng nhãn “sweep tự động” để bỏ qua bản chất pháp lý và kế toán.

Nếu là khoản vay nội bộ, có thể phát sinh khoản phải thu tại Logistics và khoản phải trả tại Holdings, cùng các điều kiện về lãi, kỳ hạn, chứng từ và quy định áp dụng. Nếu là thanh toán công nợ, phải tham chiếu hóa đơn/hợp đồng và giảm đúng công nợ tương ứng.

### 7.3. Tác động tới số dư và quyền

Một lệnh sweep giữa hai pháp nhân phải kiểm tra:

- Số dư khả dụng tài khoản nguồn sau khi giữ các khoản đang chờ.
- Số dư tối thiểu doanh nghiệp yêu cầu duy trì.
- Hạn mức chuyển tiền và quyền của người duyệt.
- Tài khoản đích và pháp nhân nhận.
- Căn cứ chuyển tiền và thỏa thuận pooling.
- Ngày giá trị và lịch sweep.
- Nghĩa vụ nội bộ sau khi chuyển.

Không được sweep số dư bị phong tỏa, ký quỹ, giữ chỗ hoặc thuộc khoản tiền bị hạn chế nếu không có căn cứ cho phép.

## 8. Cơ chế sweep theo số dư mục tiêu

Sweep có thể được cấu hình theo số dư mục tiêu. Giả sử tài khoản thành viên phải giữ lại 100 triệu VND:

\[
Số\ tiền\ sweep = \max(0, Số\ dư\ đủ\ điều\ kiện - Số\ dư\ mục\ tiêu)
\]

Ví dụ tài khoản Logistics có số dư đủ điều kiện 500 triệu VND, số dư mục tiêu 100 triệu VND:

\[
Sweep = 500 - 100 = 400\ triệu\ VND
\]

Sau khi sweep thành công:

| Tài khoản | Trước sweep | Điều chuyển | Sau sweep |
|---|---:|---:|---:|
| Logistics – tài khoản thành viên | 500 triệu | -400 triệu | 100 triệu |
| Holdings – tài khoản trung tâm | 200 triệu | +400 triệu | 600 triệu |
| Tổng hai tài khoản | 700 triệu | 0 | 700 triệu |

Tổng số dư trong ví dụ không đổi vì chỉ điều chuyển giữa hai tài khoản trong cùng ngân hàng và không tính phí. Nếu hai tài khoản thuộc hai pháp nhân, tổng số dư nhóm vẫn là 700 triệu nhưng quyền sở hữu và công nợ nội bộ thay đổi.

### 8.1. Zero balancing

Nếu sweep về 0, số tiền chuyển bằng toàn bộ số dư đủ điều kiện. Tuy nhiên, số dư kế toán và số dư khả dụng có thể khác nhau do giao dịch chờ, tiền bị giữ, khoản phong tỏa hoặc séc/chứng từ chưa thanh toán. Cấu hình phải xác định rõ cơ sở lấy số dư:

- Số dư sổ cái.
- Số dư khả dụng.
- Số dư sau khi trừ khoản giữ/ủy nhiệm chi chờ.
- Số dư đủ điều kiện theo thỏa thuận pooling.

Không sweep theo số dư sổ cái nếu giao dịch đang chờ làm giảm khả năng chi trả và sản phẩm yêu cầu duy trì thanh khoản khả dụng.

### 8.2. Ngưỡng trên/ngưỡng dưới

Ví dụ:

- Nếu số dư vượt 300 triệu VND, sweep phần vượt về tài khoản trung tâm.
- Nếu số dư thấp hơn 50 triệu VND, top-up từ tài khoản trung tâm để đưa về 100 triệu VND.

Quy tắc top-up phải xác định tài khoản nguồn trung tâm có đủ số dư, hạn mức và quyền điều chuyển hay không. Nếu không đủ tiền, tài khoản thành viên giữ số dư hiện tại và cảnh báo; không ghi Có giả định trước khi tiền thực sự chuyển.

### 8.3. Tần suất và ngày giá trị

Sweep có thể chạy cuối ngày, theo giờ, theo lịch hoặc theo sự kiện. Cần xác định:

- Ngày làm việc và ngày nghỉ.
- Giờ cắt lệnh.
- Ngày giá trị của khoản chuyển.
- Xử lý giao dịch phát sinh sau thời điểm sweep.
- Xử lý lệnh đang chờ hoặc bị từ chối.
- Số lần retry và cách tra cứu trạng thái.

Nếu sweep cuối ngày bị timeout, không gửi lại một lệnh mới trước khi tra cứu giao dịch gốc và số dư hai tài khoản.

## 9. Tài khoản ảo và đối soát dòng tiền thu

Virtual account (VA) thường là mã định danh dùng để phân biệt người nộp, đại lý, cửa hàng hoặc hóa đơn. VA có thể ánh xạ về một tài khoản thu thực; không mặc nhiên là tài khoản tiền gửi có số dư độc lập.

Ví dụ doanh nghiệp bán hàng cho 500 đại lý. Ngân hàng cấp một mã VA cho mỗi đại lý, nhưng tiền được ghi Có vào tài khoản thu tập trung. Khi có tiền vào, báo cáo trả về mã VA, số tiền, thời gian, người chuyển và tham chiếu để doanh nghiệp phân bổ công nợ.

### 9.1. Trường thông tin cần đối soát

- Mã VA và đơn vị/đại lý/hóa đơn được ánh xạ.
- Tài khoản thu thực.
- Tên người chuyển và tài khoản nguồn nếu được cung cấp.
- Số tiền, đồng tiền và ngày giá trị.
- Mã tham chiếu ngân hàng.
- Nội dung chuyển khoản.
- Trạng thái ghi Có và hoàn/trả nếu có.
- Quy tắc phân bổ vào công nợ/đơn hàng.

### 9.2. VA không khớp

Nếu tiền đã vào tài khoản thu nhưng mã VA không tồn tại hoặc hết hiệu lực:

- Ghi nhận tiền vào tài khoản thu thực theo trạng thái ngân hàng.
- Đưa giao dịch vào danh sách chưa phân bổ.
- Tra cứu nội dung, người nộp, chứng từ và xác nhận từ đơn vị kinh doanh.
- Không tự gán cho đại lý có số dư công nợ gần nhất.
- Chỉ phân bổ sau khi có bằng chứng và người có thẩm quyền xác nhận theo quy trình.

Việc chưa phân bổ nội bộ không có nghĩa tiền chưa được ghi Có vào tài khoản ngân hàng; hai trạng thái cần được theo dõi riêng.

## 10. Quản lý tài khoản đa tiền tệ

Một tập đoàn có thể có tài khoản VND, USD, EUR hoặc đồng tiền khác tại nhiều ngân hàng. Cấu trúc tài khoản phải giữ riêng đồng tiền và không cộng trực tiếp số dư khác tiền tệ nếu chưa quy đổi theo quy tắc báo cáo.

Các nội dung cần xác định:

- Pháp nhân chủ tài khoản và đồng tiền tài khoản.
- Mục đích nhận/chi ngoại tệ.
- Nguồn tiền và căn cứ giao dịch.
- Tỷ giá báo cáo và ngày đánh giá.
- Tỷ giá thực hiện nếu có chuyển đổi.
- Phí ngân hàng và chênh lệch tỷ giá.
- Quy tắc chuyển giữa tài khoản cùng/khác đồng tiền.

Ví dụ tài khoản VND có 2 tỷ và tài khoản USD có 50.000 USD. Không cộng thành 2,05 tỷ hoặc so sánh với hạn mức VND nếu chưa chọn tỷ giá báo cáo và ngày quy đổi. Khi sweep giữa hai đồng tiền, cần một giao dịch FX và hai chân tiền tệ; không coi đó là chuyển nội bộ cùng đồng tiền.

Nếu tài khoản ngoại tệ thuộc pháp nhân khác, phải kiểm tra cả căn cứ điều chuyển giữa pháp nhân và điều kiện giao dịch ngoại tệ. Quyền xem số dư hợp nhất không đồng nghĩa được phép tự do chuyển đổi ngoại tệ giữa các đơn vị.

## 11. Bút toán và biến động số dư

Tài khoản ngân hàng đứng tên pháp nhân và sổ kế toán của doanh nghiệp phải đối chiếu được. Bút toán dưới đây là ví dụ cho chuyển tiền nội bộ trong cùng ngân hàng; tài khoản cụ thể tùy sơ đồ tài khoản và chính sách kế toán.

### 11.1. Điều chuyển giữa hai tài khoản cùng pháp nhân

Minh Hải Logistics chuyển 400 triệu VND từ tài khoản thu sang tài khoản chi:

**Trên sổ ngân hàng:**

| Tài khoản tiền gửi của khách hàng | Nợ ngân hàng | Có ngân hàng |
|---|---:|---:|
| Tiền gửi thanh toán – Logistics (giảm nghĩa vụ tiền gửi của ngân hàng) | 400.000.000 | |
| Tiền gửi thanh toán – Logistics (tài khoản nhận) | | 400.000.000 |

**Trên sổ doanh nghiệp:**

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi ngân hàng – tài khoản chi | 400.000.000 | |
| Tiền gửi ngân hàng – tài khoản thu | | 400.000.000 |

Tổng tiền gửi của Logistics không đổi, chỉ chuyển giữa hai tài khoản. Không phát sinh phải thu/phải trả nội bộ giữa các pháp nhân.

### 11.2. Sweep giữa công ty con và công ty mẹ

Giả sử Logistics chuyển 400 triệu VND cho Holdings theo thỏa thuận khoản vay nội bộ. Trên sổ ngân hàng:

| Tài khoản tiền gửi | Nợ ngân hàng | Có ngân hàng |
|---|---:|---:|
| Tiền gửi – Logistics | 400.000.000 | |
| Tiền gửi – Holdings | | 400.000.000 |

Trên sổ Logistics, nếu bản chất là cho công ty mẹ vay:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải thu cho vay nội bộ – Holdings | 400.000.000 | |
| Tiền gửi ngân hàng | | 400.000.000 |

Trên sổ Holdings:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi ngân hàng | 400.000.000 | |
| Phải trả vay nội bộ – Logistics | | 400.000.000 |

Nếu giao dịch là thanh toán công nợ, góp vốn hoặc phân phối lợi nhuận thì tài khoản kế toán khác. Không mặc định mọi sweep giữa pháp nhân đều là khoản vay nội bộ.

### 11.3. Top-up từ tài khoản trung tâm

Nếu Holdings chuyển 100 triệu VND cho Retail để đáp ứng số dư mục tiêu, ngân hàng ghi Nợ tài khoản Holdings và ghi Có tài khoản Retail. Retail ghi nhận theo bản chất: khoản vay nội bộ, khoản phải thu, tiền cấp vốn hoặc thanh toán công nợ. Chỉ khi tiền được ghi Có theo ngày giá trị mới tăng số dư tài khoản Retail.

### 11.4. Phí sweep

Nếu ngân hàng thu phí sweep 10.000 VND:

- Ghi Nợ tài khoản bị thu phí theo thỏa thuận.
- Ghi Có tài khoản thu nhập phí/ phải thu phí theo chính sách kế toán.
- Báo cáo sweep phải tách số tiền điều chuyển và phí.

Không tính phí vào số tiền gốc điều chuyển nếu biểu phí quy định thu riêng. Nếu phí được khấu trừ từ số tiền chuyển, phải thể hiện số tiền nguồn bị trích, số tiền đích nhận và phần phí.

## 12. Hạn mức và số dư khả dụng trong cấu trúc nhiều tài khoản

Hạn mức cần được định nghĩa rõ phạm vi. Một tập đoàn có thể có hạn mức tổng cho nhóm nhưng từng pháp nhân vẫn có giới hạn riêng. Không dùng hạn mức nhóm để cho phép một pháp nhân sử dụng số dư của pháp nhân khác khi chưa có cơ chế điều chuyển hợp lệ.

### 12.1. Ví dụ hạn mức

Giả sử:

- Hạn mức chuyển mỗi giao dịch của Logistics: 2 tỷ VND.
- Hạn mức tổng trong ngày của Logistics: 5 tỷ VND.
- Hạn mức người duyệt cấp 1: 1 tỷ VND.
- Lệnh hiện tại: 1,5 tỷ VND.

Lệnh nằm trong hạn mức mỗi giao dịch và hạn mức ngày còn lại, nhưng vượt hạn mức người duyệt cấp 1. Cần người duyệt cấp cao hơn theo ma trận; không được cho qua chỉ vì hạn mức pháp nhân còn đủ.

### 12.2. Số dư sổ cái và số dư khả dụng

Số dư sổ cái phản ánh số dư đã ghi sổ; số dư khả dụng còn xét khoản giữ, phong tỏa, lệnh chờ và hạn chế sử dụng. Sweep cần căn cứ số dư đủ điều kiện theo thỏa thuận.

Ví dụ:

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái | 500 triệu |
| Lệnh chi đã giữ tiền | 80 triệu |
| Khoản phong tỏa | 20 triệu |
| Số dư khả dụng minh họa | 400 triệu |
| Số dư mục tiêu cần giữ | 100 triệu |
| Số tiền sweep tối đa theo số dư khả dụng | 300 triệu |

Nếu sweep 400 triệu dựa trên số dư sổ cái, tài khoản có thể thiếu khả năng thanh toán cho lệnh chi đã giữ. Phải xác định số dư đủ điều kiện theo sản phẩm, không chỉ nhìn số dư sổ cái.

### 12.3. Hạn mức tổng nhóm

Nếu ngân hàng cấp hạn mức nhóm cho nhiều tài khoản, cần quy định:

- Hạn mức được dùng chung hay chỉ là giới hạn báo cáo.
- Tài khoản nào tham gia.
- Số dư nào được tính bù trừ.
- Có cho phép một pháp nhân dùng hạn mức của pháp nhân khác không.
- Cách xử lý khi một thành viên bị khóa hoặc rút khỏi nhóm.
- Thời điểm cập nhật hạn mức sau giao dịch đang xử lý.

Không coi số dư dương của công ty A tự động bù cho số dư âm của công ty B nếu không có thỏa thuận pooling/credit support tương ứng.

## 13. Đối soát cấu trúc tài khoản và dòng tiền

Đối soát phải nối được cấu trúc đã duyệt, quyền sử dụng, lệnh điều chuyển, sao kê ngân hàng và sổ kế toán từng pháp nhân.

### 13.1. Đối soát hồ sơ cấu trúc

- Pháp nhân và chủ tài khoản.
- Danh sách tài khoản thành viên và đồng tiền.
- Nhóm tài khoản, tài khoản trung tâm và loại quan hệ.
- Thỏa thuận pooling/ủy quyền có hiệu lực.
- Ma trận quyền và hạn mức.
- Trạng thái tài khoản và ngày hiệu lực.
- Lịch sử thêm/xóa tài khoản và thay đổi người quản trị.

### 13.2. Đối soát từng giao dịch sweep

- Mã yêu cầu sweep và mã giao dịch ngân hàng.
- Tài khoản nguồn/đích và pháp nhân tương ứng.
- Số tiền, đồng tiền, tỷ giá nếu có.
- Số dư trước/sau và số dư khả dụng.
- Ngưỡng mục tiêu, quy tắc sweep và lịch chạy.
- Ngày giá trị và phí.
- Bút toán Nợ/Có hai tài khoản.
- Khoản phải thu/phải trả nội bộ nếu khác pháp nhân.

### 13.3. Đối soát ví dụ target balance

Với Logistics có 500 triệu, target 100 triệu và sweep 400 triệu:

| Đối tượng | Trước | Sau |
|---|---:|---:|
| Tài khoản Logistics | 500 triệu | 100 triệu |
| Tài khoản Holdings | 200 triệu | 600 triệu |
| Tổng nhóm | 700 triệu | 700 triệu |

Nếu sao kê Logistics ghi Nợ 400 triệu nhưng Holdings chưa được ghi Có, giao dịch cần được tra soát qua tài khoản trung gian/clearing. Không coi sweep hoàn tất chỉ vì tài khoản nguồn đã bị trừ. Nếu cả hai tài khoản đã ghi sổ nhưng sổ kế toán công ty con không ghi nhận phải thu nội bộ, cần đối chiếu bản chất và bút toán nội bộ.

### 13.4. Đối soát virtual account

Tổng tiền ghi Có vào tài khoản thu thực phải khớp tổng các giao dịch nhận được từ các VA, cộng/trừ các khoản hoàn, phí và khoản chưa phân bổ. Mỗi mã VA phải ánh xạ đúng khách hàng/đại lý/hóa đơn. Giao dịch chưa nhận diện phải nằm trong danh sách suspense/unallocated với tuổi tồn và người phụ trách.

## 14. Thay đổi cấu trúc, thêm/bớt thành viên

Khi một công ty con tham gia hoặc rời cash pool, cần xử lý:

- Xác nhận chủ tài khoản và người đại diện có thẩm quyền.
- Thu thập chấp thuận/thỏa thuận của các bên liên quan.
- Xác định ngày bắt đầu/kết thúc tham gia.
- Kiểm tra dư nợ, khoản phải thu/phải trả và sweep đang chờ.
- Cập nhật tài khoản trung tâm, ngưỡng và lịch.
- Cập nhật quyền xem/lập/duyệt.
- Thông báo thay đổi tới các đơn vị.
- Đối soát số dư và giao dịch tại thời điểm chuyển trạng thái.

Nếu thành viên rời pool, không xóa lịch sử giao dịch hoặc khoản nội bộ còn phải thanh toán. Tài khoản có thể vẫn hoạt động độc lập sau khi ngừng pooling.

### 14.1. Đóng tài khoản thành viên

Trước khi đóng:

- Không còn lệnh sweep hoặc thanh toán đang chờ.
- Không còn số dư, khoản giữ, phong tỏa hoặc giao dịch chưa rõ.
- Đã xử lý khoản phải thu/phải trả nội bộ.
- Đã chuyển các khoản thu định kỳ/đối tác sang tài khoản mới.
- Đã thu hồi quyền truy cập và người dùng không còn nhiệm vụ.
- Đã lưu sao kê và chứng từ cần thiết.

Đóng tài khoản không tự động chấm dứt hợp đồng cash pool nếu các tài khoản khác còn tham gia; cần xử lý thay đổi phạm vi thỏa thuận.

## 15. Phân biệt retry với hai lệnh điều chuyển hợp lệ

Sweep tự động hoặc lệnh chuyển tiền nội bộ có thể bị gửi lại khi không nhận được phản hồi. Ngân hàng phải phân biệt retry của cùng chỉ thị với hai lệnh hợp lệ riêng.

**Retry cùng lệnh:** cùng mã yêu cầu gốc, cùng tài khoản nguồn, tài khoản đích, số tiền, đồng tiền, ngày giá trị, quy tắc sweep và chỉ thị đã được chấp thuận. Lần gửi lại phải tra cứu trạng thái gốc; không trừ tiền lần hai và không tạo bút toán điều chuyển thứ hai.

**Hai lệnh hợp lệ:** hai chỉ thị riêng được tạo theo hai lần sweep hoặc hai nhu cầu điều chuyển khác nhau, có mã riêng và đáp ứng số dư, hạn mức, quyền duyệt. Cùng một tài khoản nguồn có thể bị trừ hai lần nếu hai lệnh thực sự độc lập và số dư đủ sau lần thứ nhất.

| Dấu hiệu | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã yêu cầu gốc | Cùng mã | Hai mã riêng |
| Chỉ thị/quy tắc sweep | Một chỉ thị được gửi lại | Hai chỉ thị hoặc hai kỳ sweep độc lập |
| Tài khoản nguồn/đích | Cùng cặp tài khoản | Có thể cùng cặp nhưng hai chỉ thị riêng |
| Tác động số dư | Một lần ghi Nợ và một lần ghi Có | Mỗi lệnh ghi nhận riêng |
| Phí | Thu một lần theo lệnh gốc | Thu theo từng lệnh nếu biểu phí quy định |
| Đối soát | Nối mọi lần gửi về mã gốc | Đối chiếu từng mã và ngày giá trị |

Ví dụ tài khoản Logistics có 600 triệu, ngưỡng sweep mục tiêu 100 triệu. Một lệnh sweep 500 triệu được gửi nhưng phản hồi timeout. Nếu lệnh đã ghi Nợ tài khoản nguồn, lần gửi lại cùng mã không được sweep thêm 500 triệu. Nếu sau đó có một lệnh sweep mới theo kỳ kế tiếp, số tiền phải tính từ số dư khả dụng mới nhất và ngưỡng đang hiệu lực; đó có thể là lệnh thứ hai độc lập.

Không kết luận hai lệnh là retry chỉ vì cùng số tiền và cùng cặp tài khoản. Cũng không coi hai lần gửi thông điệp khác nhau là hai lệnh hợp lệ nếu cùng xuất phát từ một chỉ thị sweep gốc.

## 16. Timeout và giao dịch điều chuyển chưa rõ kết quả

Timeout có thể xảy ra sau khi ghi Nợ tài khoản nguồn, trước khi ghi Có tài khoản đích, hoặc sau khi cả hai đã ghi sổ nhưng phản hồi không về. Phải tra cứu từng chân và trạng thái cuối trước khi gửi lại.

Thông tin cần tra cứu:

- Mã yêu cầu sweep/chuyển tiền gốc.
- Tài khoản nguồn, tài khoản đích và pháp nhân sở hữu.
- Số tiền, đồng tiền, ngày giá trị và phí.
- Thời điểm tạo, xác nhận, ghi Nợ và ghi Có.
- Số dư sổ cái và số dư khả dụng trước/sau.
- Mã giao dịch ngân hàng, clearing/settlement và tài khoản trung gian.
- Bút toán hai tài khoản và trạng thái hoàn/đảo.
- Thỏa thuận pooling và quy tắc sweep tại ngày giao dịch.

### 16.1. Trạng thái xử lý

| Trạng thái | Ý nghĩa | Xử lý |
|---|---|---|
| Đã tạo | Yêu cầu được lập | Kiểm tra quyền, số dư, hạn mức |
| Chờ duyệt | Chưa đủ phê duyệt | Không thực hiện điều chuyển |
| Đã duyệt | Được phép thực hiện | Chờ xử lý |
| Đã ghi Nợ nguồn | Tài khoản nguồn đã giảm | Tra cứu chân đích, không gửi lệnh mới |
| Chờ ghi Có đích | Tiền đang qua clearing/trung gian | Theo dõi và đối soát |
| Đã ghi Có đích | Tài khoản đích đã tăng | Xác nhận hoàn tất sau đối soát |
| Đã hoàn/đảo | Giao dịch thất bại hoặc được hoàn | Khôi phục số dư theo bút toán |
| Đang tra soát | Chưa có kết quả cuối | Giữ mã gốc và chờ xác minh |

Nếu tài khoản nguồn đã ghi Nợ nhưng đích chưa ghi Có, không được tạo thêm lệnh sweep. Nếu giao dịch đã hoàn/đảo, chỉ tạo lệnh mới sau khi xác nhận số dư và căn cứ thực hiện.

## 17. Ngoại lệ nghiệp vụ

| Ngoại lệ | Rủi ro | Xử lý |
|---|---|---|
| Công ty mẹ xem tài khoản con nhưng không có quyền giao dịch | Vượt phạm vi ủy quyền | Tách quyền xem khỏi quyền lập/duyệt |
| Tài khoản thuộc pháp nhân khác bị đưa vào nhóm | Nhầm quyền sở hữu | Xác minh chủ tài khoản và chấp thuận |
| Nhóm báo cáo bị hiểu là cash pool | Điều chuyển tiền không có căn cứ | Xác định rõ nhóm chỉ báo cáo hay có pooling |
| Sweep giữa pháp nhân không có thỏa thuận | Phát sinh khoản nội bộ thiếu căn cứ | Dừng/tra soát và bổ sung căn cứ hợp lệ |
| Số dư sổ cái khác số dư khả dụng | Sweep vượt tiền có thể sử dụng | Tính số dư đủ điều kiện sau khoản giữ/phong tỏa |
| Tài khoản nguồn bị phong tỏa/ký quỹ | Chuyển tiền bị cấm hoặc vi phạm điều kiện | Loại khỏi sweep theo phạm vi hạn chế |
| Tài khoản đích bị khóa | Tiền không được ghi Có | Kiểm tra trạng thái và xử lý hoàn/tra soát |
| Sai ngưỡng target balance | Chuyển thiếu/thừa | Tính lại theo ngưỡng, số dư và ngày hiệu lực |
| Tài khoản khác đồng tiền | Ghi nhận sai số tiền hoặc tỷ giá | Xử lý giao dịch FX và hai chân tiền tệ riêng |
| VA không ánh xạ được | Phân bổ nhầm doanh thu | Đưa vào khoản chưa phân bổ và xác minh |
| Thay đổi thành viên đang có lệnh pending | Lệnh chạy theo cấu trúc cũ ngoài ý muốn | Rà soát lệnh và thời điểm hiệu lực |
| Người duyệt hết quyền | Lệnh được duyệt sai thẩm quyền | Kiểm tra hiệu lực ma trận quyền tại thời điểm duyệt |
| Hai lệnh cùng lúc dùng một số dư cũ | Trừ vượt số dư | Kiểm tra số dư khả dụng mới nhất và giữ tiền theo lệnh |
| Retry cùng sweep | Trừ tiền hai lần | Tra cứu mã gốc và hai tài khoản |
| Hai sweep riêng bị gộp nhầm | Bỏ sót giao dịch hợp lệ | Xác minh hai kỳ/chỉ thị và mã riêng |
| Nguồn đã ghi Nợ, đích chưa ghi Có | Chênh lệch tiền trung gian | Đối soát clearing và tài khoản trung gian |
| Số dư tổng hợp âm/dương bị hiểu là số dư pháp lý | Dùng tiền của pháp nhân khác không đúng căn cứ | Phân biệt notional pooling và tiền thực |
| Thành viên rời pool nhưng còn công nợ nội bộ | Đóng cấu trúc khi nghĩa vụ chưa xong | Đối soát và tất toán khoản nội bộ |

## 18. Yêu cầu khi tải cao

Cuối ngày, ngày trả lương hoặc thời điểm thu tiền cao điểm, doanh nghiệp có thể phát sinh hàng nghìn khoản thu, lệnh chi và sweep. Hệ thống phải giữ đúng số dư từng pháp nhân, hạn mức và trạng thái hai chân điều chuyển.

- **Độ trễ số dư:** xác định SLA cập nhật số dư sổ cái/khả dụng sau giao dịch; theo dõi p95/p99 giữa ghi Nợ nguồn và ghi Có đích.
- **Tính đúng số dư:** không dùng cùng một số dư cũ để chấp nhận nhiều lệnh; giữ tiền hoặc giảm số dư khả dụng theo từng lệnh đã được chấp nhận.
- **Tính đúng sở hữu:** báo cáo nhóm có thể tổng hợp nhưng vẫn phải giữ số dư theo từng chủ tài khoản/pháp nhân.
- **Sweep theo lịch:** xác định giờ cắt, thứ tự xử lý, ngưỡng, ngày giá trị và cách xử lý lệnh chưa xong từ kỳ trước.
- **Kiểm soát hạn mức:** áp dụng hạn mức tài khoản, pháp nhân, người duyệt, kênh và nhóm theo đúng phạm vi; không tự bù hạn mức bằng số dư pháp nhân khác.
- **Xử lý đồng thời:** nhiều lệnh cùng nguồn phải kiểm tra số dư khả dụng sau các khoản giữ/lệnh đã chấp nhận.
- **Retry an toàn:** cùng mã sweep không tạo thêm lần ghi Nợ/Ghi Có; lệnh độc lập có mã riêng.
- **Đối soát giao dịch chưa rõ:** tra cứu mã gốc, tài khoản nguồn/đích, clearing, tài khoản trung gian và bút toán trước khi retry.
- **Đối soát VA:** phát hiện tiền đã ghi Có tài khoản thu nhưng chưa ánh xạ đơn vị/hóa đơn; theo dõi tuổi khoản chưa phân bổ.
- **Tính nhất quán đa kênh:** số dư và quyền trên ngân hàng điện tử, API, quầy và báo cáo phải phản ánh cùng trạng thái.
- **Báo cáo cuối ngày:** tổng hợp số dư theo pháp nhân, tài khoản, đồng tiền; phân biệt số dư thực, số dư bị giữ, số dư pool và số dư báo cáo quy đổi.

SLA cần tách thời gian tiếp nhận lệnh, phê duyệt, ghi Nợ nguồn, ghi Có đích, cập nhật số dư và hoàn tất đối soát. Một phản hồi thành công từ bộ lập lịch sweep không chứng minh hai tài khoản đã ghi sổ khớp.

## 19. Tiêu chí nghiệm thu nghiệp vụ

Chức năng cấu trúc tài khoản doanh nghiệp và đơn vị thành viên được nghiệm thu khi đáp ứng:

1. **Đúng chủ tài khoản:** mỗi tài khoản liên kết đúng pháp nhân/chủ thể theo hồ sơ ngân hàng.
2. **Phân biệt đơn vị phụ thuộc:** chi nhánh/đơn vị nội bộ không bị mặc định là pháp nhân độc lập hoặc ngược lại.
3. **Phân biệt nhóm và pooling:** nhóm báo cáo, phân quyền, physical pooling và notional pooling có ý nghĩa/trạng thái riêng.
4. **Đúng loại tài khoản:** tài khoản thu, chi, lương, thuế, ngoại tệ, ký quỹ và VA được mô tả theo bản chất sản phẩm.
5. **Không nhầm VA:** mã VA được ánh xạ đúng tài khoản thu thực và không bị coi là tài khoản tiền gửi độc lập nếu sản phẩm không quy định.
6. **Cấu trúc mẹ-con rõ:** tài khoản trung tâm, thành viên, loại quan hệ và ngày hiệu lực được lưu đầy đủ.
7. **Quyền xem tách quyền giao dịch:** quyền xem số dư không tự cấp quyền lập/duyệt/chuyển tiền.
8. **Quyền theo pháp nhân:** người dùng chỉ thao tác trên pháp nhân/tài khoản được ủy quyền.
9. **Maker-checker:** áp dụng đúng phân tách người lập/người duyệt và cấp duyệt theo ma trận.
10. **Hạn mức đúng phạm vi:** kiểm tra hạn mức giao dịch, ngày, tài khoản, pháp nhân, người dùng, kênh, nhóm và đồng tiền.
11. **Pooling có căn cứ:** có thỏa thuận/ủy quyền và danh sách thành viên được phép tham gia.
12. **Phân biệt physical/notional:** physical tạo giao dịch tiền; notional không tự tạo bút toán chuyển tiền giữa tài khoản.
13. **Sweep đúng ngưỡng:** tính số tiền theo số dư đủ điều kiện, target/zero balance và ngưỡng đã được duyệt.
14. **Không sweep tiền hạn chế:** loại trừ khoản phong tỏa, ký quỹ hoặc khoản giữ theo quy tắc.
15. **Đúng ngày giá trị:** giờ cắt, ngày nghỉ, lịch sweep và ngày ghi sổ được áp dụng nhất quán.
16. **Đúng đồng tiền:** giao dịch khác đồng tiền có tỷ giá, phí và hai chân tiền tệ riêng.
17. **Đúng bút toán:** tài khoản nguồn giảm, tài khoản đích tăng; sổ từng pháp nhân ghi nhận đúng bản chất nội bộ.
18. **Không tự tạo công nợ sai:** chuyển giữa pháp nhân được phân loại theo khoản vay, công nợ, góp vốn hoặc căn cứ thực tế.
19. **Retry an toàn:** cùng mã yêu cầu chỉ ghi nhận một lần điều chuyển.
20. **Hai lệnh độc lập:** hai chỉ thị riêng có thể cùng trừ tài khoản nếu số dư/hạn mức đủ; từng lệnh có mã và bút toán riêng.
21. **Timeout:** tra cứu cả nguồn, đích, clearing, tài khoản trung gian và trạng thái bút toán trước khi gửi lại.
22. **Đối soát:** cấu trúc, quyền, lệnh sweep, sao kê, bút toán và công nợ nội bộ khớp.
23. **Thay đổi thành viên:** thêm/rời thành viên có căn cứ, ngày hiệu lực và xử lý giao dịch/công nợ pending.
24. **SLA tải cao:** đo p95/p99 cho sweep, cập nhật số dư và đối soát; không phát sinh số dư âm ngoài thỏa thuận hoặc trừ tiền trùng.
25. **Lịch sử kiểm toán:** lưu người tạo/duyệt, thay đổi cấu trúc, hạn mức, ngưỡng, tài khoản tham gia và thời điểm hiệu lực.

## 20. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn dữ kiện giữa các câu:

1. Tập đoàn có công ty mẹ và hai công ty con, mỗi công ty có tài khoản riêng. Xác định dữ liệu cần lưu để hiển thị báo cáo hợp nhất nhưng vẫn giữ đúng chủ sở hữu số dư.
2. Hai tài khoản cùng đứng tên một công ty có số dư 500 triệu và 200 triệu. Doanh nghiệp chuyển 400 triệu từ tài khoản thứ nhất sang tài khoản thứ hai. Nêu tác động số dư và bút toán trên sổ doanh nghiệp.
3. Tài khoản công ty con có 500 triệu, target balance 100 triệu; tài khoản trung tâm có 200 triệu. Tính số sweep và số dư hai tài khoản sau giao dịch.
4. Công ty con có 500 triệu số dư sổ cái, 80 triệu đã giữ cho lệnh chi và 20 triệu bị phong tỏa. Target là 100 triệu. Tính số tiền sweep tối đa nếu căn cứ số dư khả dụng như ví dụ.
5. Một lệnh sweep 500 triệu timeout sau khi tài khoản nguồn đã ghi Nợ. Xác định dữ liệu phải tra cứu trước khi retry và các trạng thái có thể có.
6. Một nhóm tài khoản có công ty mẹ và công ty con độc lập. Xác định bút toán nội bộ nếu sweep 400 triệu là khoản vay nội bộ; nêu lý do không thể chỉ coi đây là thay đổi số dư báo cáo.

Khi giải, cần nêu pháp nhân, chủ tài khoản, loại quan hệ mẹ-con, quyền thao tác, hạn mức, số dư sổ cái/khả dụng, số dư mục tiêu, mã giao dịch, ngày giá trị, bút toán ngân hàng và bút toán nội bộ. Không coi nhóm tài khoản là cash pool và không coi số dư tổng hợp là tiền thuộc quyền sử dụng của một pháp nhân duy nhất.

## 21. Kết luận

Cấu trúc tài khoản doanh nghiệp phải bắt đầu từ chủ tài khoản và pháp nhân, sau đó mới xác định nhóm tài khoản, quyền quản trị và cơ chế tập trung tiền. Nhóm tài khoản để xem báo cáo không tạo quyền sử dụng tiền; quan hệ mẹ-con trên ngân hàng điện tử không tự động cho phép công ty mẹ điều chuyển số dư của công ty con. Physical pooling có chuyển tiền thực tế và có thể phát sinh công nợ nội bộ; notional pooling tổng hợp số dư để tính lãi theo thỏa thuận mà không tự chuyển tiền giữa tài khoản.

Ngân hàng cần quản lý đúng loại tài khoản, đồng tiền, số dư khả dụng, hạn mức, người lập/duyệt, ngưỡng sweep và ngày giá trị. Mỗi lần điều chuyển phải có mã giao dịch và bút toán riêng; khi các pháp nhân khác nhau, cần ghi nhận đúng bản chất khoản nội bộ. Khi retry, hai lệnh độc lập hoặc timeout, phải tra cứu mã gốc, sao kê hai tài khoản, clearing và bút toán trước khi gửi lại để tránh trừ tiền hai lần hoặc làm sai quyền sở hữu số dư.
