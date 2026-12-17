# Giữ hạn mức cho yêu cầu giải ngân đang chờ duyệt

Khi khách hàng đã được cấp hạn mức tín dụng và gửi yêu cầu giải ngân, ngân hàng phải kiểm soát phần hạn mức dành cho yêu cầu đó trong suốt thời gian chờ thẩm định, phê duyệt và hoàn tất điều kiện giải ngân. Nếu không giữ trước phần hạn mức cần dùng, nhiều yêu cầu có thể cùng được tiếp nhận dựa trên một số dư khả dụng giống nhau; đến khi duyệt hoặc giải ngân, tổng nghĩa vụ có thể vượt hạn mức. Ngược lại, nếu giữ quá sớm, giữ sai số tiền hoặc không giải phóng yêu cầu đã bị từ chối/hủy, hạn mức của khách hàng bị khóa không cần thiết.

Nghiệp vụ này cần phân biệt ba phần: **dư nợ đã giải ngân**, **số tiền đã được giữ cho các yêu cầu giải ngân nhưng chưa giải ngân**, và **phần hạn mức còn có thể sử dụng**. Khoản giữ là kiểm soát hạn mức, không phải khoản tiền đã giải ngân và không tự làm tăng dư nợ gốc. Khi yêu cầu được phê duyệt, khoản giữ chuyển thành cam kết giải ngân được duyệt; khi tiền thực sự giải ngân, số tiền đó chuyển từ phần giữ sang dư nợ. Khi yêu cầu bị từ chối, khách hàng rút yêu cầu hoặc yêu cầu hết hiệu lực, phần giữ được giải phóng theo quy tắc.

Bài học tập trung vào quy tắc giữ hạn mức cho yêu cầu giải ngân đang chờ duyệt: thời điểm giữ, cách tính hạn mức khả dụng, xử lý nhiều yêu cầu cùng lúc, phê duyệt một phần, giải ngân từng phần, hết hạn, hủy và đối soát. Các ngưỡng, thời hạn, phí và cách quy đổi phải theo hợp đồng tín dụng, quyết định phê duyệt và chính sách quản trị rủi ro của ngân hàng.

## 1. Phân biệt hạn mức, dư nợ và khoản giữ

### 1.1. Hạn mức tín dụng được duyệt

Hạn mức tín dụng là giới hạn tối đa ngân hàng cho phép khách hàng sử dụng trong phạm vi sản phẩm, mục đích, thời hạn và điều kiện đã phê duyệt. Hạn mức có thể áp dụng ở nhiều cấp:

- Hạn mức cho một khoản vay hoặc một hợp đồng tín dụng.
- Hạn mức cho một khách hàng hoặc nhóm khách hàng có liên quan.
- Hạn mức theo sản phẩm, loại tiền, mục đích vay hoặc ngành nghề.
- Hạn mức con cho từng phương thức sử dụng vốn hoặc từng loại giao dịch.
- Hạn mức có điều kiện về tài sản bảo đảm, tỷ lệ cho vay trên giá trị tài sản hoặc điều kiện giải ngân.

Một yêu cầu giải ngân phải đồng thời nằm trong mọi giới hạn áp dụng. Còn hạn mức ở hợp đồng không có nghĩa khách hàng chắc chắn được giải ngân ngay; từng lần rút vốn vẫn phải đáp ứng điều kiện, thời hạn và quyền phê duyệt.

### 1.2. Dư nợ đã giải ngân

Dư nợ gốc đã giải ngân là số vốn ngân hàng đã thực tế chuyển cho khách hàng hoặc bên thụ hưởng theo chỉ định, trừ phần gốc đã thu và điều chỉnh hợp lệ. Đây là phần đã sử dụng hạn mức và được theo dõi trong sổ khoản vay.

Không tính một yêu cầu đang chờ duyệt là dư nợ gốc. Không ghi giảm dư nợ khi chỉ hủy phần hạn mức chưa giải ngân. Lãi vay thường tính trên dư nợ chịu lãi thực tế theo ngày giá trị và hợp đồng; khoản giữ chưa giải ngân không tự trở thành cơ sở tính lãi gốc.

### 1.3. Khoản giữ hạn mức (reservation)

Khoản giữ hạn mức là phần hạn mức tạm thời được dành riêng cho một yêu cầu giải ngân đã đủ điều kiện tiếp nhận vào quy trình phê duyệt. Khoản này làm giảm phần hạn mức còn có thể cấp cho yêu cầu mới, nhằm tránh nhiều yêu cầu cùng sử dụng một phần khả dụng.

Khoản giữ cần có mã riêng và liên kết với:

- Mã hạn mức/hợp đồng tín dụng.
- Mã yêu cầu giải ngân gốc.
- Khách hàng và đơn vị tiền tệ.
- Số tiền yêu cầu, số tiền được giữ và số tiền còn giữ.
- Ngày giờ bắt đầu giữ, thời hạn giữ và ngày hết hiệu lực.
- Trạng thái phê duyệt, điều kiện giải ngân và người có thẩm quyền.
- Lịch sử điều chỉnh, giải phóng hoặc chuyển thành dư nợ.

Khoản giữ là một trạng thái quản lý hạn mức. Tùy chế độ kế toán và báo cáo cam kết của ngân hàng, nghĩa vụ cam kết có thể được theo dõi ở sổ ngoại bảng hoặc sổ quản lý riêng; không được ghi nhận như dư nợ gốc đã giải ngân khi tiền chưa đi.

### 1.4. Hạn mức khả dụng

Để tránh trừ trùng, các phần sử dụng hạn mức phải được chia thành các nhóm không chồng lặp. Với một hạn mức có thể biểu diễn:

\[
\text{Khả dụng chưa giữ}
= \text{Hạn mức được phép sử dụng}
- \text{Dư nợ đã giải ngân}
- \text{Khoản đang giữ}
- \text{Khoản phong tỏa/chiếm dụng khác}
\]

Trong đó:

- **Hạn mức được phép sử dụng:** hạn mức còn hiệu lực sau khi xét thời hạn, điều kiện, hạn mức con và các quyết định điều chỉnh.
- **Dư nợ đã giải ngân:** phần vốn đã sử dụng, chưa được thu hồi bằng bút toán gốc hợp lệ.
- **Khoản đang giữ:** tổng khoản giữ của các yêu cầu giải ngân chưa chuyển thành dư nợ.
- **Khoản phong tỏa/chiếm dụng khác:** các nghĩa vụ khác cùng tiêu thụ giới hạn, nếu hợp đồng/chính sách quy định.

Nếu ngân hàng quản lý riêng cam kết chưa giải ngân đã phê duyệt, số tiền đó phải nằm trong nhóm khoản giữ/cam kết đang chiếm dụng và không được trừ thêm lần nữa ở một dòng khác. Mỗi đồng hạn mức chỉ được tính vào một nhóm tại cùng một thời điểm.

Với nhiều cấp giới hạn, phải tính phần khả dụng ở từng cấp. Số tiền có thể giữ cho yêu cầu mới không vượt phần khả dụng nhỏ nhất trong các giới hạn áp dụng, sau khi quy đổi cùng đơn vị tiền tệ và áp dụng quy tắc tỷ giá/haircut nếu có.

## 2. Khi nào tạo khoản giữ?

Không nên giữ hạn mức ngay khi khách hàng mới lưu bản nháp. Giữ quá sớm có thể làm giảm khả năng sử dụng vốn dù khách hàng chưa gửi yêu cầu chính thức hoặc hồ sơ chưa đủ dữ liệu để xem xét.

Một chính sách nghiệp vụ thường chia các mốc như sau:

| Giai đoạn yêu cầu | Cách quản lý hạn mức | Lý do |
|---|---|---|
| Nháp, khách hàng chưa gửi | Chưa giữ | Chưa có chỉ thị chính thức |
| Đã gửi nhưng thiếu thông tin cơ bản | Chưa giữ hoặc giữ rất ngắn theo chính sách riêng | Chưa đủ căn cứ xác định yêu cầu hợp lệ |
| Đã xác thực và đủ điều kiện tiếp nhận vào luồng phê duyệt | Tạo khoản giữ tạm thời | Tránh các yêu cầu khác dùng cùng phần khả dụng |
| Đang chờ phê duyệt | Duy trì khoản giữ đến thời hạn quy định | Hạn mức đã được dành cho yêu cầu cụ thể |
| Được duyệt toàn bộ | Chuyển trạng thái giữ sang cam kết giải ngân được duyệt | Không tạo thêm một khoản chiếm dụng thứ hai |
| Được duyệt một phần | Điều chỉnh khoản giữ về số được duyệt, giải phóng phần vượt | Chỉ giữ số tiền được phép giải ngân |
| Bị từ chối/rút/hết hiệu lực | Giải phóng khoản giữ | Trả phần khả dụng về hạn mức |
| Đang giải ngân | Giữ phần chưa giải ngân; phần đã đi chuyển thành dư nợ | Theo dõi đúng phần vốn đã sử dụng và phần còn chờ |

Thời điểm tạo giữ phải được công bố trong quy trình sản phẩm. Nếu ngân hàng chỉ giữ sau khi hồ sơ đã qua kiểm tra sơ bộ, phải bảo đảm mọi yêu cầu đã được chấp nhận vào hàng chờ phê duyệt đều được giữ trước khi có thể cấp thêm hạn mức cho yêu cầu khác.

### 2.1. Điều kiện trước khi giữ

Trước khi tạo khoản giữ, ngân hàng cần xác định:

- Hạn mức/hợp đồng còn hiệu lực và chưa bị đình chỉ.
- Khách hàng, bên vay và người yêu cầu giải ngân đúng với hồ sơ được duyệt.
- Yêu cầu thuộc đúng sản phẩm, mục đích, loại tiền và hạn mức con.
- Số tiền, đồng tiền, bên thụ hưởng và lịch giải ngân đã được cung cấp.
- Điều kiện tiên quyết để tiếp nhận phê duyệt đã đáp ứng.
- Phần khả dụng đủ để giữ toàn bộ số tiền theo quy tắc.
- Không có yêu cầu gốc đang tồn tại mà lần gửi hiện tại chỉ là retry.

Nếu khả dụng không đủ, ngân hàng không được giữ vượt hạn mức. Tùy chính sách, yêu cầu có thể bị từ chối tiếp nhận, chuyển trạng thái chờ khách hàng giảm số tiền, hoặc được trình phê duyệt ngoại lệ đúng thẩm quyền. Không tự động cắt giảm số tiền mà không có xác nhận của khách hàng và phê duyệt phù hợp.

## 3. Trạng thái khoản giữ và yêu cầu giải ngân

Trạng thái hồ sơ giải ngân và trạng thái khoản giữ liên quan nhưng không nên gộp làm một. Một yêu cầu có thể đang chờ phê duyệt trong khi khoản giữ đã được tạo; khoản giữ có thể được giải phóng khi hồ sơ bị từ chối.

| Trạng thái yêu cầu | Trạng thái hạn mức tương ứng | Ý nghĩa |
|---|---|---|
| Nháp | Chưa giữ | Chưa có yêu cầu chính thức |
| Đã gửi, chờ xác thực/kiểm tra | Chưa giữ hoặc giữ tạm theo chính sách | Chưa được đưa vào luồng phê duyệt đầy đủ |
| Đã tiếp nhận hợp lệ | Đã giữ tạm | Hạn mức được dành cho yêu cầu |
| Chờ phê duyệt | Đang giữ | Không cho yêu cầu khác sử dụng phần này |
| Được duyệt toàn bộ | Cam kết được duyệt, vẫn chiếm hạn mức | Chờ hoàn thành điều kiện và giải ngân |
| Được duyệt một phần | Giữ theo số được duyệt | Phần không được duyệt đã giải phóng |
| Chờ hoàn tất điều kiện | Cam kết được duyệt, chưa giải ngân | Tiếp tục chiếm dụng hạn mức trong thời hạn cam kết |
| Đang giải ngân một phần | Phần đã chuyển thành dư nợ, phần còn lại tiếp tục giữ | Theo dõi tách biệt hai phần |
| Đã giải ngân hết | Không còn khoản giữ của yêu cầu; số đã giải ngân nằm trong dư nợ | Hạn mức đã được sử dụng |
| Bị từ chối/hủy/hết hạn | Đã giải phóng | Trả khả dụng cho hạn mức |
| Đang tra soát kết quả giải ngân | Giữ phần có kết quả chưa rõ cho đến khi xác định | Tránh vừa giải phóng vừa ghi nhận tiền đã đi |

Không nên dùng trạng thái “đã giải ngân” ngay khi lệnh mới được tạo. Cần phân biệt lệnh lập, lệnh gửi, ngân hàng thanh toán chấp nhận, tiền đã chuyển và khoản vay đã ghi sổ theo bằng chứng và ngày giá trị.

## 4. Công thức xác định số tiền được giữ

### 4.1. Hạn mức đơn

Giả sử hạn mức được phép sử dụng là \(L\), dư nợ đã giải ngân là \(U\), các khoản giữ hiện hữu là \(R\), khoản phong tỏa khác là \(B\):

\[
H = L-U-R-B
\]

Trong đó \(H\) là phần khả dụng chưa giữ. Với yêu cầu giải ngân mới có số tiền \(Q\):

\[
\text{Số tiền giữ mới} \leq \min(Q,H)
\]

Nếu chính sách yêu cầu giữ toàn bộ yêu cầu mới, chỉ tiếp nhận vào luồng phê duyệt khi \(Q \leq H\). Nếu chính sách cho phép khách hàng điều chỉnh yêu cầu, khách hàng phải xác nhận số tiền mới trước khi giữ.

### 4.2. Nhiều hạn mức cùng áp dụng

Một yêu cầu có thể tiêu thụ đồng thời hạn mức khoản vay, hạn mức khách hàng, hạn mức nhóm khách hàng và hạn mức con theo sản phẩm. Gọi \(H_j\) là phần khả dụng của từng giới hạn \(j\), số tiền được giữ không vượt giới hạn nhỏ nhất sau khi quy đổi:

\[
\text{Số tiền giữ tối đa} = \min(Q,H_1,H_2,\ldots,H_m)
\]

Nếu các giới hạn dùng đồng tiền khác nhau, ngân hàng phải xác định tỷ giá quy đổi, thời điểm lấy tỷ giá, biên độ an toàn và cách xử lý khi tỷ giá thay đổi trong thời gian giữ. Không dùng số tiền nguyên tệ của yêu cầu để so trực tiếp với hạn mức khác đồng tiền.

### 4.3. Cơ sở tính tiêu thụ hạn mức

Chính sách phải xác định hạn mức bị chiếm dụng theo:

- Gốc giải ngân, hay gốc cộng thêm phí/chi phí được tài trợ.
- Số tiền gộp trước hay sau khấu trừ phí.
- Đồng tiền giải ngân hay đồng tiền hạn mức.
- Dư nợ gốc hay tổng nghĩa vụ gồm cả cam kết khác.
- Giá trị tài sản bảo đảm sau haircut, nếu có giới hạn theo tài sản.

Ví dụ khách hàng yêu cầu giải ngân 100 triệu đồng và ngân hàng thu phí riêng 1 triệu đồng. Nếu hạn mức tiêu thụ theo gốc giải ngân, khoản giữ là 100 triệu; nếu hợp đồng cho phép tài trợ phí và phí cũng sử dụng hạn mức, khoản giữ có thể là 101 triệu. Không tự cộng phí vào khoản giữ khi chính sách quy định phí thu riêng ngoài hạn mức.

## 5. Ví dụ: giữ hạn mức cho yêu cầu đang chờ duyệt

Giả sử một khách hàng có hạn mức tín dụng 1.000.000.000 VND. Dư nợ gốc đã giải ngân là 600.000.000 VND. Không có khoản phong tỏa khác và chưa có khoản giữ nào.

Khách hàng gửi yêu cầu giải ngân 250.000.000 VND. Sau khi xác thực và kiểm tra đủ điều kiện tiếp nhận, ngân hàng tạo khoản giữ 250.000.000 VND trong khi chờ cấp phê duyệt.

| Chỉ tiêu | Trước khi giữ | Sau khi giữ |
|---|---:|---:|
| Hạn mức được phép sử dụng | 1.000.000.000 | 1.000.000.000 |
| Dư nợ đã giải ngân | 600.000.000 | 600.000.000 |
| Khoản giữ chờ duyệt | 0 | 250.000.000 |
| Khả dụng chưa giữ | 400.000.000 | 150.000.000 |

Kết quả:

- Dư nợ gốc vẫn là 600.000.000 VND.
- Khách hàng còn 150.000.000 VND khả dụng cho yêu cầu khác.
- Yêu cầu 250.000.000 VND chưa được coi là khoản vay đã giải ngân.
- Lãi vay không tự phát sinh trên 250.000.000 VND chỉ vì ngân hàng đã giữ hạn mức.

### 5.1. Yêu cầu được duyệt toàn bộ

Nếu cấp có thẩm quyền duyệt đủ 250.000.000 VND, khoản giữ 250.000.000 VND chuyển từ trạng thái chờ duyệt sang cam kết được duyệt/chờ giải ngân. Tổng số chiếm dụng hạn mức không thay đổi; khả dụng vẫn là 150.000.000 VND.

Khi ngân hàng giải ngân toàn bộ 250.000.000 VND:

| Chỉ tiêu | Trước giải ngân | Sau giải ngân |
|---|---:|---:|
| Hạn mức | 1.000.000.000 | 1.000.000.000 |
| Dư nợ đã giải ngân | 600.000.000 | 850.000.000 |
| Khoản giữ của yêu cầu | 250.000.000 | 0 |
| Khả dụng chưa giữ | 150.000.000 | 150.000.000 |

Phần giữ giảm 250 triệu đồng đồng thời dư nợ tăng 250 triệu đồng. Khả dụng không thay đổi tại thời điểm chuyển trạng thái vì khoản đã giữ nay trở thành dư nợ đã sử dụng.

### 5.2. Yêu cầu chỉ được duyệt một phần

Nếu cấp có thẩm quyền chỉ duyệt 200.000.000 VND:

- Khoản giữ được điều chỉnh từ 250.000.000 xuống 200.000.000 VND.
- Phần 50.000.000 VND không được duyệt được giải phóng.
- Khả dụng chưa giữ tăng từ 150.000.000 lên 200.000.000 VND.
- Chỉ được giải ngân tối đa 200.000.000 VND theo quyết định mới.

Nếu khách hàng không chấp nhận số tiền duyệt một phần, yêu cầu phải được hủy theo quy trình và toàn bộ khoản giữ còn lại được giải phóng.

### 5.3. Yêu cầu bị từ chối hoặc khách hàng rút

Nếu yêu cầu 250.000.000 VND bị từ chối hoặc khách hàng rút hợp lệ trước giải ngân:

- Khoản giữ 250.000.000 VND được giải phóng.
- Dư nợ vẫn là 600.000.000 VND.
- Khả dụng chưa giữ trở lại 400.000.000 VND.
- Không tạo bút toán giảm dư nợ vì chưa có giải ngân.

Nếu đã có phí xử lý hoặc phí cam kết, xử lý riêng theo hợp đồng; không khấu trừ phí vào dư nợ gốc khi không có căn cứ.

## 6. Nhiều yêu cầu giải ngân đồng thời

Một khách hàng có thể gửi nhiều yêu cầu trong cùng ngày hoặc nhiều đơn vị kinh doanh có thể lập yêu cầu gần như đồng thời. Nếu mỗi yêu cầu đều đọc cùng một số khả dụng trước khi giữ, tổng khoản giữ có thể vượt hạn mức.

Ví dụ hạn mức 1.000.000.000 VND, dư nợ đã giải ngân 600.000.000 VND, khả dụng ban đầu 400.000.000 VND. Hai yêu cầu độc lập đến gần như đồng thời:

- Yêu cầu A: 250.000.000 VND.
- Yêu cầu B: 200.000.000 VND.

Tổng yêu cầu là 450.000.000 VND, cao hơn khả dụng 50.000.000 VND. Ngân hàng không thể giữ cả A và B đầy đủ.

Nếu A được giữ trước:

| Chỉ tiêu | Sau khi giữ A |
|---|---:|
| Hạn mức | 1.000.000.000 |
| Dư nợ | 600.000.000 |
| Giữ A | 250.000.000 |
| Giữ B | 0 |
| Khả dụng còn lại | 150.000.000 |

Yêu cầu B không được giữ đủ 200.000.000 VND. Tùy chính sách, B có thể bị từ chối tiếp nhận, chuyển chờ khách hàng giảm số tiền xuống tối đa 150.000.000 VND hoặc được trình ngoại lệ theo thẩm quyền. Không tự động phê duyệt cả hai và không để tổng dư nợ cộng khoản giữ vượt 1 tỷ đồng.

### 6.1. Quy tắc ưu tiên

Nếu nhiều yêu cầu cạnh tranh cùng phần khả dụng, ngân hàng cần có quy tắc ưu tiên rõ ràng, ví dụ:

- Thời điểm yêu cầu hợp lệ được tiếp nhận.
- Mức độ ưu tiên theo hợp đồng hoặc mục đích giải ngân.
- Hạn giải ngân và tính cấp thiết đã được cấp có thẩm quyền xác nhận.
- Thứ tự xử lý theo đơn vị/luồng nghiệp vụ nếu chính sách quy định.

Không để nhân viên tùy ý chọn yêu cầu được giữ mà không có dấu vết. Nếu có điều chỉnh thứ tự, cần lưu người quyết định, căn cứ và thời điểm.

### 6.2. Hai yêu cầu hợp lệ và retry cùng một yêu cầu

**Retry cùng yêu cầu:** khách hàng gửi lại cùng mã yêu cầu giải ngân do không nhận được phản hồi. Ngân hàng phải tra cứu khoản giữ đã gắn với mã gốc và trả trạng thái hiện tại. Không tạo khoản giữ thứ hai.

**Hai yêu cầu độc lập:** khách hàng xác nhận hai chỉ thị giải ngân riêng, mỗi chỉ thị có mã gốc và số tiền riêng. Mỗi yêu cầu cần được kiểm tra hạn mức và giữ riêng. Nếu tổng hai yêu cầu vượt khả dụng, chỉ yêu cầu được giữ theo quy tắc ưu tiên mới chiếm dụng hạn mức; yêu cầu còn lại phải chờ, giảm số tiền hoặc bị từ chối.

Không phân biệt chỉ dựa trên cùng khách hàng, cùng số tiền hoặc cùng thời điểm. Cần kiểm tra mã yêu cầu gốc, hợp đồng, mục đích, chỉ thị xác nhận và lịch sử xử lý.

## 7. Điều chỉnh khoản giữ theo kết quả phê duyệt

### 7.1. Duyệt đúng số tiền yêu cầu

Giữ nguyên số tiền đã giữ và đổi trạng thái từ chờ phê duyệt sang được duyệt/chờ giải ngân. Không tạo thêm khoản giữ mới cho cùng số tiền.

### 7.2. Duyệt thấp hơn yêu cầu

Giảm khoản giữ về số tiền được duyệt, giải phóng phần chênh. Nếu khách hàng phải xác nhận lại số tiền hoặc lịch giải ngân, chỉ chuyển sang trạng thái sẵn sàng giải ngân sau khi có xác nhận đó.

### 7.3. Duyệt cao hơn yêu cầu

Không tự động tăng khoản giữ vượt số tiền khách hàng yêu cầu. Nếu cấp phê duyệt đề xuất số tiền cao hơn, cần có yêu cầu/đồng ý mới của khách hàng, kiểm tra khả dụng còn lại và phê duyệt điều chỉnh theo thẩm quyền. Phần tăng chỉ được giữ sau khi kiểm tra lại hạn mức.

### 7.4. Duyệt có điều kiện

Nếu quyết định chỉ có hiệu lực khi hoàn thành điều kiện tiên quyết, khoản giữ tiếp tục chiếm dụng theo thời hạn cam kết hoặc thời hạn giữ được quy định. Điều kiện có thể gồm hoàn thiện chứng từ, đăng ký biện pháp bảo đảm, cung cấp hóa đơn/chứng từ mục đích vay hoặc xác nhận bên thụ hưởng.

Nếu điều kiện không hoàn tất trước ngày hết hiệu lực, ngân hàng xử lý hết hạn và giải phóng khoản giữ theo quyết định. Nếu gia hạn, phải có phê duyệt và cập nhật ngày hết hạn; không tự động gia hạn vô thời hạn.

### 7.5. Từ chối sau khi đã giữ

Khi yêu cầu bị từ chối, hệ thống cần ghi nhận:

- Mã quyết định và lý do từ chối.
- Người phê duyệt và thời điểm hiệu lực.
- Số tiền giữ trước khi từ chối.
- Số tiền được giải phóng và thời điểm giải phóng.
- Số khả dụng trước/sau giải phóng.

Việc từ chối không tạo bút toán giảm dư nợ nếu chưa có giải ngân. Nếu đã có khoản phí được phép thu, hạch toán riêng theo hợp đồng.

## 8. Giải ngân một phần và nhiều đợt

Một yêu cầu có thể được giải ngân một lần hoặc nhiều đợt. Khoản giữ phải giảm đúng phần đã thực tế giải ngân, còn phần chưa giải ngân tiếp tục giữ trong thời hạn được duyệt.

Ví dụ yêu cầu được duyệt 200.000.000 VND. Ngân hàng giải ngân đợt đầu 150.000.000 VND:

- Dư nợ tăng thêm 150.000.000 VND.
- Khoản giữ giảm 150.000.000 VND.
- Phần giữ còn lại là 50.000.000 VND.
- Khả dụng chưa giữ không thay đổi tại thời điểm chuyển đổi, nếu không có phí hoặc điều chỉnh khác.

Nếu đợt hai giải ngân 50.000.000 VND, dư nợ tăng thêm 50 triệu và khoản giữ về 0. Nếu khách hàng hủy đợt hai trước khi giải ngân, phần giữ 50 triệu được giải phóng; dư nợ của đợt đầu vẫn tồn tại.

Không giải phóng toàn bộ khoản giữ khi mới giải ngân một phần nếu phần còn lại vẫn được duyệt và khách hàng còn quyền rút trong thời hạn.

## 9. Hết hạn, hủy và gia hạn khoản giữ

### 9.1. Hết hạn khi đang chờ duyệt

Khoản giữ tạm phải có thời hạn. Khi hết hạn mà chưa có quyết định phê duyệt, ngân hàng có thể giải phóng theo quy tắc. Nếu hồ sơ vẫn đang xử lý và khách hàng còn nhu cầu, phải kiểm tra lại hạn mức khả dụng trước khi tạo khoản giữ mới.

Không mặc định gia hạn khoản giữ chỉ vì hồ sơ chưa được xử lý xong. Nếu việc hết hạn làm yêu cầu không còn đủ hạn mức, cần thông báo và xin xác nhận phương án tiếp theo.

### 9.2. Hết hạn sau phê duyệt

Khi yêu cầu đã được duyệt nhưng chưa giải ngân, cần phân biệt thời hạn của quyết định phê duyệt, thời hạn của cam kết và thời hạn của khoản giữ. Nếu offer/commitment hết hiệu lực, phần chưa giải ngân được giải phóng sau khi xác nhận không còn lệnh giải ngân đang chờ.

Nếu quyết định còn hiệu lực nhưng điều kiện giải ngân chưa hoàn tất, khoản giữ được duy trì theo điều khoản hoặc được gia hạn bởi cấp có thẩm quyền. Không kéo dài ngày giữ chỉ bằng thao tác vận hành không có căn cứ.

### 9.3. Khách hàng hủy yêu cầu

Khi khách hàng rút yêu cầu giải ngân, cần xác thực đúng người có quyền, xác định mã yêu cầu và kiểm tra có lệnh chuyển tiền đang xử lý hay không. Nếu chưa gửi lệnh giải ngân, khoản giữ có thể được giải phóng sau phê duyệt cần thiết. Nếu lệnh đã gửi hoặc kết quả chưa rõ, phải tra soát trước khi kết luận.

### 9.4. Gia hạn

Gia hạn cần nêu:

- Số tiền còn giữ.
- Lý do gia hạn và tình trạng điều kiện giải ngân.
- Ngày hết hạn mới.
- Tình trạng hạn mức và các yêu cầu khác đang cạnh tranh.
- Người đề xuất và người phê duyệt theo thẩm quyền.
- Xác nhận khách hàng nếu điều kiện hoặc lịch giải ngân thay đổi.

Gia hạn không làm tăng số tiền giữ, trừ khi có phê duyệt và yêu cầu điều chỉnh riêng.

## 10. Bút toán và theo dõi cam kết

### 10.1. Tạo khoản giữ chưa giải ngân

Khi tạo khoản giữ 250.000.000 VND cho yêu cầu đang chờ duyệt, ngân hàng cập nhật sổ quản lý hạn mức:

| Chỉ tiêu quản lý | Trước | Sau |
|---|---:|---:|
| Dư nợ gốc | 600.000.000 | 600.000.000 |
| Khoản giữ | 0 | 250.000.000 |
| Khả dụng chưa giữ | 400.000.000 | 150.000.000 |

Đây là thay đổi trạng thái chiếm dụng hạn mức. Không ghi Nợ tài khoản cho vay khách hàng 250 triệu đồng chỉ vì tạo khoản giữ. Nếu chính sách kế toán yêu cầu ghi nhận cam kết ngoại bảng, thực hiện theo hệ thống tài khoản và quy định tương ứng; số liệu cam kết phải liên kết mã yêu cầu và không bị cộng thêm lần nữa vào dư nợ gốc.

### 10.2. Khi giải ngân thực tế

Giả sử giải ngân 250.000.000 VND cho khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng – dư nợ gốc | 250.000.000 | |
| Tiền gửi khách hàng/tiền thanh toán bên thụ hưởng | | 250.000.000 |

Đồng thời, khoản giữ 250 triệu được giảm về 0 trong sổ quản lý hạn mức. Dư nợ tăng 250 triệu và phần giữ giảm 250 triệu; không tiếp tục giữ cùng số tiền sau khi đã ghi nhận giải ngân.

### 10.3. Từ chối hoặc hủy trước giải ngân

Khi yêu cầu bị từ chối hoặc hủy trước khi có giải ngân:

- Giải phóng khoản giữ trong sổ quản lý hạn mức.
- Dư nợ gốc không đổi.
- Không ghi bút toán đảo dư nợ vì chưa có bút toán giải ngân.
- Phí đã thu/được hoàn xử lý theo căn cứ riêng.

### 10.4. Giải ngân từng phần

Nếu giải ngân 150 triệu trên khoản giữ 200 triệu, bút toán dư nợ chỉ ghi nhận 150 triệu. Sổ giữ giảm còn 50 triệu. Phần 50 triệu còn lại vẫn chiếm dụng hạn mức nếu khách hàng còn quyền giải ngân và cam kết còn hiệu lực.

## 11. Quyền phê duyệt và giới hạn thẩm quyền

Giữ hạn mức không thay thế phê duyệt tín dụng. Nhân viên tiếp nhận có thể kiểm tra điều kiện và tạo khoản giữ theo chính sách, nhưng không được tự quyết định cho vay hoặc thay đổi hạn mức.

Các cấp kiểm soát có thể gồm:

- **Tiếp nhận/quan hệ khách hàng:** xác nhận yêu cầu, thông tin người vay, số tiền, mục đích và chứng từ.
- **Vận hành tín dụng:** kiểm tra trạng thái hợp đồng, điều kiện tiếp nhận, hạn mức còn khả dụng và tạo/đối chiếu khoản giữ theo phân quyền.
- **Thẩm định tín dụng:** đánh giá điều kiện sử dụng vốn, khả năng trả nợ và rủi ro.
- **Cấp phê duyệt:** duyệt, duyệt một phần, từ chối, yêu cầu bổ sung hoặc phê duyệt ngoại lệ trong thẩm quyền.
- **Vận hành giải ngân:** xác minh điều kiện giải ngân, người thụ hưởng, chứng từ và thực hiện lệnh theo quyết định.
- **Kiểm soát/kiểm toán:** rà soát ngoại lệ, khoản giữ quá hạn, giữ không có hồ sơ hoặc giải phóng sai.

Thẩm quyền cần xét số tiền yêu cầu, tổng mức sử dụng của khách hàng/nhóm liên quan, loại sản phẩm, tài sản bảo đảm, xếp hạng rủi ro, ngoại lệ và mức độ thay đổi so với phê duyệt ban đầu. Một yêu cầu nằm dưới ngưỡng của riêng nó vẫn có thể vượt thẩm quyền nếu cộng với dư nợ và cam kết khác.

Nếu phê duyệt làm thay đổi số tiền, kỳ hạn, mục đích, bên thụ hưởng hoặc điều kiện tài sản bảo đảm, cần xác định có phải thẩm định/phê duyệt lại và giữ lại hạn mức mới hay không. Không sửa nội dung yêu cầu đã được duyệt mà không lưu phiên bản và căn cứ.

## 12. Đối soát khoản giữ với hạn mức và giải ngân

Đối soát phải bảo đảm mọi khoản chiếm dụng hạn mức có nguồn gốc và trạng thái rõ ràng.

Các nội dung cần so:

1. Hạn mức được duyệt, hạn mức còn hiệu lực và hạn mức con.
2. Dư nợ gốc đã giải ngân trên sổ khoản vay.
3. Danh sách khoản giữ theo từng yêu cầu giải ngân.
4. Cam kết đã duyệt nhưng chưa giải ngân.
5. Các khoản phong tỏa/chiếm dụng khác cùng tiêu thụ hạn mức.
6. Lệnh giải ngân đã gửi, kết quả thanh toán, ngày giá trị và bút toán.
7. Khoản giữ đã chuyển thành dư nợ, khoản đã giải phóng và khoản còn treo.
8. Các khoản giữ hết hạn, hồ sơ bị từ chối, yêu cầu bị hủy và yêu cầu đã gia hạn.

### 12.1. Đối chiếu tổng hạn mức

Với các nhóm không chồng lặp:

\[
\text{Hạn mức còn khả dụng}
= \text{Hạn mức hiệu lực}
- \text{Dư nợ gốc}
- \text{Khoản giữ}
- \text{Khoản chiếm dụng khác}
\]

Tổng số tiền giữ phải bằng tổng chi tiết các yêu cầu đang giữ. Mỗi yêu cầu chỉ có một khoản giữ còn hiệu lực tại cùng thời điểm, trừ trường hợp có các đợt/tiểu khoản được quản lý riêng và tổng của chúng vẫn nằm trong số tiền được duyệt.

### 12.2. Đối chiếu từng yêu cầu

Với từng mã yêu cầu, đối chiếu:

- Số tiền khách hàng yêu cầu.
- Số tiền đã được giữ.
- Số tiền được duyệt.
- Số tiền đã giải ngân.
- Số tiền giữ còn lại.
- Số tiền đã giải phóng.
- Ngày hết hạn và lý do giữ/hủy.

Nếu khoản giữ là 250 triệu, quyết định duyệt 200 triệu và đã giải ngân 150 triệu, kết quả phải là: giữ còn 50 triệu, giải phóng 50 triệu do không được duyệt, dư nợ tăng 150 triệu. Không được tính giữ còn 100 triệu hoặc giải phóng toàn bộ 250 triệu.

## 13. Ngoại lệ nghiệp vụ

| Ngoại lệ | Rủi ro | Xử lý |
|---|---|---|
| Giữ trước khi yêu cầu hợp lệ | Hạn mức bị khóa cho yêu cầu nháp/thiếu dữ liệu | Chỉ tạo giữ theo mốc tiếp nhận được quy định; tự hết hạn nếu không hoàn thiện |
| Giữ vượt khả dụng | Tổng dư nợ và khoản giữ vượt hạn mức | Từ chối giữ, yêu cầu điều chỉnh hoặc trình ngoại lệ đúng thẩm quyền |
| Hai yêu cầu đồng thời | Cả hai cùng dùng một phần khả dụng | Ưu tiên theo quy tắc và xác nhận kết quả giữ; không chấp nhận vượt |
| Retry cùng yêu cầu | Tạo khoản giữ trùng | Tra cứu mã yêu cầu gốc và trả trạng thái khoản giữ hiện tại |
| Phê duyệt thấp hơn khoản giữ | Khóa phần không được duyệt | Điều chỉnh giữ theo số được duyệt, giải phóng phần dư |
| Phê duyệt cao hơn yêu cầu | Tự tăng cam kết ngoài chỉ thị khách hàng | Yêu cầu xác nhận mới, kiểm tra khả dụng và phê duyệt điều chỉnh |
| Từ chối nhưng chưa giải phóng | Hạn mức bị khóa không cần thiết | Đối chiếu quyết định và giải phóng theo thời hạn |
| Hết hạn khi phê duyệt còn chờ | Hồ sơ vẫn xử lý nhưng không còn giữ | Kiểm tra khả dụng và tạo khoản giữ mới trước khi duyệt/giải ngân |
| Đã duyệt nhưng điều kiện chưa hoàn tất | Giải ngân khi chưa đủ điều kiện hoặc giữ vô thời hạn | Duy trì trong thời hạn cam kết; gia hạn có phê duyệt hoặc giải phóng |
| Giải ngân một phần | Giữ toàn bộ hoặc giải phóng quá mức | Giảm giữ đúng số tiền đã giải ngân; phần còn lại giữ theo cam kết |
| Lệnh giải ngân timeout | Có thể tiền đã đi nhưng khoản giữ bị giải phóng | Tra soát lệnh, tài khoản nguồn/nhận và sổ khoản vay trước khi thay đổi giữ |
| Sai tỷ giá quy đổi | Tính sai phần hạn mức tiêu thụ | Dùng tỷ giá và buffer theo chính sách, lưu ngày/nguồn tỷ giá |
| Hạn mức bị giảm/đình chỉ khi đang giữ | Tổng chiếm dụng vượt giới hạn mới | Đánh giá hiệu lực quyết định, dừng yêu cầu mới và xử lý cam kết theo hợp đồng |
| Tài sản bảo đảm giảm giá trị | Hạn mức được hỗ trợ bởi tài sản không còn đủ | Tính lại khả năng sử dụng và xử lý theo điều khoản, không tự bỏ qua haircut |

## 14. Xử lý timeout, tải cao và yêu cầu chưa rõ kết quả

Trong ngày cao điểm giải ngân, nhiều yêu cầu có thể được gửi và phê duyệt gần như đồng thời. Nghiệp vụ phải bảo đảm một phần hạn mức chỉ được dành một lần và kết quả tiền thực tế không bị nhầm với trạng thái thông điệp.

- **Độ trễ:** theo dõi thời gian từ khi yêu cầu hợp lệ được tiếp nhận đến khi tạo khoản giữ, phê duyệt, giải ngân và cập nhật dư nợ; đo SLA, p95/p99, tỷ lệ pending và tuổi khoản giữ.
- **Tính đúng hạn mức:** tại mọi thời điểm, dư nợ cộng khoản giữ và các khoản chiếm dụng không vượt hạn mức hiệu lực ở từng cấp.
- **Yêu cầu đồng thời:** khi hai yêu cầu cùng cạnh tranh phần khả dụng, kết quả giữ phải phản ánh một thứ tự nhất quán; không cả hai cùng nhận xác nhận giữ vượt hạn mức.
- **Retry an toàn:** gửi lại cùng mã yêu cầu không tạo khoản giữ mới; hai yêu cầu độc lập phải có hai mã và hai khoản giữ riêng.
- **Chuyển trạng thái đúng:** phê duyệt chuyển loại khoản giữ, giải ngân chuyển khoản giữ thành dư nợ; không có khoảng thời gian mà cả hai cùng chiếm dụng hoặc cả hai cùng không chiếm dụng.
- **Timeout giải ngân:** tra cứu mã lệnh, tài khoản nguồn, bên thụ hưởng, clearing/settlement và sổ khoản vay trước khi giữ tiếp, giải phóng hoặc gửi lệnh mới.
- **Đối soát:** chạy theo yêu cầu và tổng hạn mức; phát hiện khoản giữ không có hồ sơ, khoản đã từ chối nhưng còn giữ, dư nợ đã tăng nhưng khoản giữ chưa giảm.
- **Thông báo:** khách hàng và đơn vị kinh doanh nhận được số tiền được giữ, số khả dụng còn lại, thời hạn giữ và kết quả phê duyệt.

Không dùng phản hồi “đã nhận lệnh” làm bằng chứng tiền đã giải ngân. Không giải phóng khoản giữ của yêu cầu đang có kết quả giải ngân chưa rõ cho đến khi xác định được tiền đã đi hay chưa. Ngược lại, không tiếp tục giữ số tiền đã được ghi nhận giải ngân như một khoản chưa sử dụng.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Chức năng giữ hạn mức cho yêu cầu giải ngân đang chờ duyệt được nghiệm thu khi đáp ứng:

1. **Phân biệt đúng ba nhóm:** dư nợ đã giải ngân, khoản giữ/cam kết chưa giải ngân và phần hạn mức khả dụng.
2. **Đúng thời điểm giữ:** không giữ cho bản nháp; chỉ tạo khoản giữ khi yêu cầu đạt điều kiện tiếp nhận theo chính sách.
3. **Đúng số tiền:** số giữ không vượt yêu cầu, khả dụng và mọi hạn mức con áp dụng.
4. **Không trừ trùng:** cùng một số tiền không đồng thời bị tính vào dư nợ, khoản giữ và một nhóm cam kết khác.
5. **Kiểm soát nhiều cấp hạn mức:** kiểm tra giới hạn khoản vay, khách hàng, nhóm liên quan, sản phẩm, loại tiền và tài sản bảo đảm.
6. **Xử lý yêu cầu đồng thời:** tổng khoản giữ và dư nợ không vượt giới hạn dù nhiều yêu cầu được gửi cùng lúc.
7. **Phân biệt retry và yêu cầu riêng:** retry cùng mã yêu cầu không tạo khoản giữ thứ hai; hai yêu cầu độc lập được giữ riêng và cạnh tranh cùng phần khả dụng.
8. **Duyệt toàn bộ/một phần:** khoản giữ được chuyển hoặc điều chỉnh đúng số tiền được duyệt; phần không được duyệt được giải phóng.
9. **Duyệt cao hơn yêu cầu:** không tự tăng số tiền; cần chỉ thị khách hàng, kiểm tra khả dụng và phê duyệt điều chỉnh.
10. **Quản lý điều kiện:** cam kết được duyệt nhưng chưa đủ điều kiện giải ngân tiếp tục được theo dõi trong thời hạn; gia hạn cần thẩm quyền.
11. **Giải ngân từng phần:** phần đã giải ngân chuyển thành dư nợ, phần còn lại tiếp tục giữ đúng số tiền và thời hạn.
12. **Từ chối/hủy/hết hạn:** giải phóng khoản giữ đúng một lần, không tạo bút toán giảm dư nợ khi chưa giải ngân.
13. **Xử lý thay đổi hạn mức:** giảm/đình chỉ hạn mức đang có khoản giữ phải được đánh giá và xử lý theo hợp đồng, không tự vượt giới hạn mới.
14. **Bút toán đúng:** tạo khoản giữ không ghi nhận dư nợ gốc; giải ngân ghi Nợ khoản cho vay/Có tài khoản tiền tương ứng; khoản giữ giảm đồng thời.
15. **Xử lý timeout:** tra cứu trạng thái lệnh gốc và bằng chứng dòng tiền trước khi giải phóng, giữ lại hoặc gửi lại yêu cầu.
16. **Đối soát đầy đủ:** tổng hạn mức, dư nợ, khoản giữ, cam kết, giải ngân và số khả dụng khớp với chi tiết từng mã yêu cầu.
17. **Đáp ứng SLA tải cao:** đo được độ trễ tạo giữ, phê duyệt, giải ngân và cập nhật hạn mức theo SLA/p95/p99; không phát sinh vượt hạn mức hoặc giữ trùng.
18. **Lịch sử kiểm toán:** lưu mã yêu cầu, mã khoản giữ, số tiền, thời hạn, người tạo/duyệt, lý do điều chỉnh, bút toán và kết quả đối soát.
19. **Thông báo rõ ràng:** hiển thị số tiền đã giữ, số khả dụng còn lại, trạng thái, điều kiện còn thiếu và thời hạn hiệu lực cho đúng đối tượng.

## 16. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn thay đổi giữa các câu:

1. Hạn mức 1 tỷ đồng, dư nợ 600 triệu đồng, không có khoản giữ khác. Khách hàng yêu cầu giải ngân 250 triệu đồng và hồ sơ được tiếp nhận hợp lệ. Tính khả dụng trước/sau khi giữ và giải thích vì sao dư nợ chưa đổi.
2. Yêu cầu 250 triệu được duyệt 200 triệu. Xác định khoản giữ còn lại, phần giải phóng và khả dụng mới.
3. Yêu cầu được duyệt 200 triệu, giải ngân đợt đầu 150 triệu. Xác định dư nợ tăng thêm, khoản giữ còn lại và điều kiện xử lý đợt tiếp theo.
4. Hạn mức 1 tỷ, dư nợ 600 triệu; hai yêu cầu độc lập 250 triệu và 200 triệu đến đồng thời. Xác định tổng khả dụng, quy tắc giữ và cách xử lý yêu cầu không đủ hạn mức.
5. Cùng một mã yêu cầu giải ngân 250 triệu được gửi lại do timeout. Nêu cách xác định khoản giữ hiện hữu và các trường hợp cần tra soát trước khi gửi lại.

Khi trả lời, cần nêu hạn mức hiệu lực, dư nợ, khoản giữ trước/sau, số khả dụng, trạng thái yêu cầu, quyết định phê duyệt, số tiền đã giải ngân và bằng chứng đối soát. Không xem khoản giữ là tiền đã giải ngân.

## 17. Kết luận

Giữ hạn mức cho yêu cầu giải ngân đang chờ duyệt giúp ngân hàng dành đúng phần khả dụng cho một yêu cầu đã được tiếp nhận hợp lệ và ngăn các yêu cầu khác sử dụng trùng giới hạn. Khoản giữ phải có mã, số tiền, thời hạn và trạng thái; được tính riêng với dư nợ đã giải ngân và các khoản chiếm dụng khác.

Khi phê duyệt, khoản giữ chuyển thành cam kết được duyệt mà không làm tăng dư nợ. Khi giải ngân, phần giữ giảm đúng số tiền thực chuyển và dư nợ tăng tương ứng. Khi từ chối, hủy hoặc hết hạn, khoản giữ được giải phóng theo căn cứ. Với yêu cầu đồng thời hoặc kết quả chưa rõ, ngân hàng phải kiểm tra hạn mức tại thời điểm giữ, tra cứu mã yêu cầu gốc và đối soát bút toán trước khi thay đổi trạng thái để không vượt hạn mức, giữ trùng hoặc bỏ sót khoản tiền đã giải ngân.
