# Yêu cầu thu hồi trước và sau khi người hưởng nhận tiền

Khi người chuyển phát hiện chuyển nhầm, gửi trùng, nhập sai số tiền hoặc nghi ngờ gian lận, họ có thể yêu cầu ngân hàng thu hồi giao dịch. Khả năng xử lý phụ thuộc vào trạng thái tiền tại thời điểm ngân hàng nhận yêu cầu. Nếu tiền chưa được ghi Có vào tài khoản người hưởng, ngân hàng có thể còn khả năng dừng hoặc trả lại khoản tiền theo quy tắc của tuyến thanh toán. Nếu tài khoản người hưởng đã được ghi Có, yêu cầu thu hồi thường chỉ là đề nghị ngân hàng nhận phối hợp lấy lại tiền; việc ghi Nợ tài khoản người hưởng cần có căn cứ và thẩm quyền phù hợp.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Tra soát và hoàn trả**. Nội dung tập trung vào yêu cầu thu hồi trước và sau khi người hưởng nhận tiền; phân biệt tiền đã đến ngân hàng nhận với tiền đã ghi Có tài khoản người hưởng; xác định quyền, căn cứ, trạng thái, bút toán, phí và kết quả thu hồi; xử lý một phần, giao dịch chưa rõ kết quả và đối soát. Các ví dụ bút toán chỉ minh họa bản chất nghiệp vụ; tài khoản chi tiết, thời hạn xử lý và quyền thu hồi phải theo hợp đồng, quy định pháp luật và quy tắc của từng hệ thống thanh toán.

## 1. Phân biệt yêu cầu thu hồi, hủy lệnh và hoàn trả

Các hành động này có thể cùng xuất hiện trong một hồ sơ tra soát nhưng không có cùng ý nghĩa.

| Hành động | Bản chất | Thời điểm thường áp dụng | Kết quả tài chính |
|---|---|---|---|
| Hủy lệnh | Chấm dứt chỉ thị thanh toán trước khi giao dịch hoàn tất theo quy tắc | Lệnh còn trong phạm vi ngân hàng có thể dừng | Giải phóng khoản giữ hoặc hoàn lại khoản đã ghi Nợ nếu chưa ghi Có người hưởng |
| Dừng xử lý | Tạm ngăn lệnh đi tiếp để kiểm tra | Lệnh đang chờ xử lý, chờ tuân thủ hoặc đang truyền | Chưa khẳng định đã hủy; tiền có thể vẫn bị giữ hoặc nằm ở tài khoản trung gian |
| Yêu cầu thu hồi (recall) | Đề nghị ngân hàng nhận/ngân hàng liên quan trả lại giao dịch đã gửi | Lệnh đã rời ngân hàng gửi hoặc đã đến ngân hàng nhận | Chỉ thành công khi có kết quả trả tiền và bút toán tương ứng |
| Đảo giao dịch | Ghi bút toán đối ứng với giao dịch gốc theo căn cứ được phép | Có lỗi ghi sổ hoặc căn cứ điều chỉnh phù hợp | Tạo bút toán mới liên kết giao dịch gốc; không xóa lịch sử |
| Hoàn trả (return/refund) | Trả lại tiền bằng giao dịch hoặc luồng hoàn trả có tham chiếu | Ngân hàng nhận/người hưởng trả tiền hoặc giao dịch bị trả về | Tiền thực tế quay về ngân hàng gửi; có thể bị khấu trừ phí |
| Khiếu nại/tra soát | Yêu cầu điều tra và xác định trạng thái/trách nhiệm | Có tranh chấp, sai lệch hoặc chưa rõ kết quả | Có thể dẫn đến giữ, thu hồi, hoàn trả, điều chỉnh hoặc từ chối |

**Gửi yêu cầu thu hồi không đồng nghĩa tiền đã được thu hồi.** Ngân hàng phải theo dõi riêng các mốc: đã tiếp nhận yêu cầu, đã gửi yêu cầu đến ngân hàng nhận, ngân hàng nhận đã phản hồi, người hưởng đồng ý hoặc từ chối, tiền đã được ghi Nợ/thu hồi, tiền đã quay về và tài khoản người chuyển đã được ghi Có lại.

## 2. Xác định đúng mốc người hưởng đã nhận tiền

Trong thanh toán, cụm từ “người hưởng đã nhận tiền” có thể được dùng cho nhiều sự kiện khác nhau. Phân tích nghiệp vụ phải xác định đang nói đến sự kiện nào:

1. **Ngân hàng nhận đã nhận thông điệp thanh toán**: ngân hàng nhận biết có một lệnh đến; chưa chứng minh đã nhận tiền quyết toán.
2. **Ngân hàng nhận đã nhận tiền quyết toán/liên ngân hàng**: tiền đã đến tài khoản thanh toán hoặc tài khoản nostro của ngân hàng nhận; chưa chắc tài khoản người hưởng đã được ghi Có.
3. **Ngân hàng nhận đã chấp nhận lệnh nhưng đang giữ/chờ xử lý**: tiền có thể nằm ở tài khoản chờ, suspense hoặc trạng thái kiểm soát.
4. **Tài khoản người hưởng đã được ghi Có trên sổ cái**: số dư sổ cái người hưởng đã tăng; đây là mốc quan trọng để xác định yêu cầu có còn là dừng trước ghi Có hay đã chuyển sang thu hồi sau ghi Có.
5. **Tiền đã khả dụng hoặc đã được người hưởng sử dụng**: người hưởng có thể rút, chuyển tiếp hoặc chi tiêu; khả năng thu hồi thực tế có thể giảm.

Thông báo SMS/app cho người hưởng không phải bằng chứng duy nhất. Thông báo có thể đến chậm hoặc đến trước khi tiền khả dụng. Cần đối chiếu journal và trạng thái tài khoản.

### Bảng xác định mốc và cách xử lý

| Trạng thái tại ngân hàng nhận | Tài khoản người hưởng | Hướng xử lý |
|---|---|---|
| Chưa nhận được lệnh/tiền | Chưa ghi Có | Ngân hàng gửi có thể đề nghị dừng/hủy theo trạng thái tuyến; tiếp tục theo dõi |
| Đã nhận thông điệp nhưng chưa quyết toán | Chưa ghi Có | Gửi yêu cầu dừng/thu hồi ngay; xác minh lệnh có còn khả năng ngăn thực hiện |
| Đã nhận tiền quyết toán, đang chờ phân bổ | Chưa ghi Có | Ngân hàng nhận kiểm tra và có thể giữ/trả theo quy tắc; không ghi Có người hưởng khi lệnh đã bị chặn hợp lệ |
| Đã ghi Có nhưng đang phong tỏa/hạn chế | Số dư sổ cái tăng, khả dụng bị hạn chế | Xử lý theo căn cứ phong tỏa và quyền điều chỉnh; không tự động trừ chỉ vì có yêu cầu thu hồi |
| Đã ghi Có và khả dụng | Số dư sổ cái/khả dụng tăng | Yêu cầu thu hồi sau ghi Có; cần sự đồng ý hoặc căn cứ hợp pháp để ghi Nợ |
| Đã ghi Có và đã sử dụng một phần/toàn bộ | Số dư còn lại thấp hơn hoặc bằng 0 | Xem xét thu hồi phần đủ điều kiện; theo dõi phần còn thiếu, không tự tạo số dư âm trái quy định |

Với một số tuyến, quyết toán liên ngân hàng có thể đã hoàn tất trước khi ngân hàng nhận ghi Có tài khoản người hưởng. Vì vậy, “tiền đã đến ngân hàng nhận” và “người hưởng đã nhận tiền” phải là hai trường trạng thái riêng trong hồ sơ tra soát.

## 3. Các lý do yêu cầu thu hồi

Ngân hàng cần phân loại lý do vì quyền thu hồi, bằng chứng, mức độ khẩn cấp và cách xử lý khác nhau.

| Lý do | Ví dụ | Thông tin cần xác minh |
|---|---|---|
| Chuyển nhầm người hưởng | Chọn sai tài khoản hoặc tên người nhận | Chỉ thị gốc, thông tin người hưởng đúng/sai, thời điểm phát hiện |
| Sai số tài khoản/định danh | Nhập sai một hoặc nhiều ký tự | Dữ liệu đã gửi, dữ liệu ngân hàng nhận xử lý, kết quả tra soát |
| Sai số tiền | Chuyển 50 triệu thay vì 5 triệu | Số tiền được phê duyệt, số tiền đã ghi Nợ/Có, phần chênh cần thu hồi |
| Gửi trùng một lệnh | Kênh timeout nên gửi lại cùng chỉ thị | Mã lệnh gốc, khóa chống trùng, mã request và các bút toán |
| Hai lệnh độc lập bị hiểu nhầm là trùng | Hai hóa đơn hoặc hai nghĩa vụ riêng cùng số tiền | Mục đích, chứng từ, kỳ thanh toán và phê duyệt của từng lệnh |
| Lệnh được gửi không đúng thẩm quyền | Người lập/duyệt không đủ quyền | Hồ sơ ủy quyền, hạn mức và nhật ký phê duyệt |
| Nghi ngờ gian lận/lừa đảo | Khách hàng bị giả mạo chỉ thị hoặc bị dụ chuyển tiền | Thời gian phát hiện, phương thức xác thực, dấu hiệu gian lận và hồ sơ điều tra |
| Giao dịch sai do ngân hàng | Ghi Có nhầm hoặc xử lý sai chỉ thị | Nhật ký, bút toán, lỗi nghiệp vụ và căn cứ điều chỉnh |
| Giao dịch bị hủy theo thỏa thuận | Nghĩa vụ thanh toán đã chấm dứt | Xác nhận của các bên và điều khoản liên quan |
| Tranh chấp hàng hóa/dịch vụ | Người chuyển không hài lòng với hàng hóa/dịch vụ | Hợp đồng, bằng chứng giao nhận và quy tắc tranh chấp áp dụng |

Không phải mọi tranh chấp thương mại đều là căn cứ để ngân hàng tự thu hồi một khoản đã ghi Có. Ngân hàng cần phân biệt lỗi thanh toán, giao dịch không được phép, gian lận, sai sót của ngân hàng và tranh chấp giữa các bên. Quyền thu hồi phải dựa trên quy định, thỏa thuận hoặc cơ chế của tuyến.

## 4. Hồ sơ yêu cầu thu hồi

Hồ sơ phải cho phép ngân hàng nhận diện chính xác giao dịch gốc và xác định người yêu cầu có quyền đề nghị thu hồi hay không.

| Nhóm thông tin | Dữ liệu cần có | Mục đích |
|---|---|---|
| Người yêu cầu | CIF, tên/chủ thể, tài khoản, người đại diện/ủy quyền | Xác minh đúng khách hàng và quyền yêu cầu |
| Giao dịch gốc | Mã lệnh, mã giao dịch, ngày giờ, số tiền, loại tiền | Truy vết chính xác khoản cần thu hồi |
| Tài khoản nguồn | Tên, số tài khoản, số tiền ghi Nợ và ngày giá trị | Đối chiếu tác động đến người chuyển |
| Người hưởng | Tên, tài khoản/IBAN, ngân hàng nhận, quốc gia | Xác định bên nhận và tuyến xử lý |
| Lý do thu hồi | Chuyển nhầm, sai số tiền, trùng, gian lận hoặc lý do khác | Phân loại quyền và luồng xử lý |
| Bằng chứng | Chỉ thị, chứng từ, xác nhận sai sót, hồ sơ gian lận hoặc quyết định liên quan | Chứng minh căn cứ yêu cầu |
| Số tiền yêu cầu | Thu hồi toàn bộ hay một phần, loại tiền | Xác định phạm vi đề nghị |
| Phê duyệt | Người lập, người duyệt, cấp duyệt và thời điểm | Kiểm soát thẩm quyền |
| Liên hệ | Thông tin phản hồi và kênh liên lạc hợp lệ | Trao đổi với khách hàng/ngân hàng nhận |
| Kết quả | Ngân hàng nhận phản hồi, đồng ý/từ chối, số tiền thực thu hồi | Đóng hoặc tiếp tục hồ sơ |

### Xác minh người yêu cầu

Người chuyển, chủ tài khoản hoặc người đại diện được ủy quyền hợp lệ có thể gửi yêu cầu theo quy định sản phẩm. Người thụ hưởng không thể yêu cầu ngân hàng gửi tự ý ghi Nợ tài khoản người chuyển. Nhân viên ngân hàng có thể lập hồ sơ nội bộ khi phát hiện lỗi, nhưng phải có người/cấp có thẩm quyền xác nhận theo quy trình.

Với tài khoản doanh nghiệp, kiểm tra người yêu cầu có quyền tra soát và quyền yêu cầu thu hồi hay không. Nếu lệnh gốc cần hai cấp phê duyệt, chính sách có thể yêu cầu mức phê duyệt tương ứng cho việc thu hồi hoặc điều chỉnh.

### Nội dung yêu cầu phải cụ thể

Không chỉ ghi “xin thu hồi giao dịch”. Cần nêu:

- Mã giao dịch gốc.
- Lý do cụ thể.
- Số tiền cần thu hồi.
- Thu hồi toàn bộ hay một phần.
- Người hưởng và tài khoản nhận liên quan.
- Bằng chứng kèm theo.
- Thời điểm phát hiện và tính khẩn cấp.

Nếu khách hàng yêu cầu thu hồi một phần do chuyển thừa, phải nêu số tiền đúng theo nghĩa vụ và phần chênh cần thu hồi. Không yêu cầu ngân hàng thu hồi toàn bộ nếu một phần tiền đã được chuyển hợp lệ.

## 5. Quy trình thu hồi trước khi tài khoản người hưởng ghi Có

Đây là giai đoạn ngân hàng nhận chưa ghi Có tài khoản người hưởng. Tuy nhiên, tiền có thể đã đến ngân hàng nhận hoặc đã được quyết toán liên ngân hàng.

### Trường hợp lệnh chưa rời ngân hàng gửi

Nếu lệnh còn ở trạng thái chờ duyệt, chờ lịch, chờ xử lý hoặc đã giữ tiền nhưng chưa gửi đi:

1. Xác minh người yêu cầu và mã lệnh.
2. Kiểm tra lệnh đã được duyệt, ghi Nợ hay chưa.
3. Chặn lệnh khỏi tiến trình gửi nếu còn quyền dừng.
4. Hủy lệnh theo thẩm quyền.
5. Giải phóng khoản giữ nếu đã tạo.
6. Nếu đã ghi Nợ nguồn, ghi bút toán hoàn lại phù hợp.
7. Xác nhận số dư và thông báo kết quả cho khách hàng.

Nếu chưa ghi Nợ nguồn và chưa có khoản giữ, không tạo bút toán hoàn tiền. Nếu đã giữ tiền, giải phóng hold làm tăng số dư khả dụng nhưng không làm thay đổi số dư sổ cái.

### Trường hợp đã gửi nhưng chưa đến ngân hàng nhận

Ngân hàng gửi cần gửi yêu cầu dừng/thu hồi theo kênh thanh toán và tra cứu trạng thái gốc. Nếu tuyến xác nhận lệnh chưa được ngân hàng nhận xử lý và có thể hủy, ngân hàng gửi cập nhật trạng thái và chờ tiền/settlement được hoàn về.

Không coi việc đã gửi thông điệp yêu cầu thu hồi là bằng chứng lệnh gốc đã dừng. Phải nhận phản hồi có thẩm quyền và đối chiếu tài khoản thanh toán.

### Trường hợp ngân hàng nhận đã nhận tiền nhưng chưa ghi Có người hưởng

Ngân hàng nhận có thể đang giữ khoản tiền ở tài khoản chờ phân bổ, suspense hoặc trạng thái kiểm soát. Khi nhận yêu cầu thu hồi:

- Xác định tiền đã được quyết toán và đang ở tài khoản nào.
- Kiểm tra lệnh gốc có bị từ chối, giữ vì tuân thủ hoặc chờ xác minh người hưởng không.
- Nếu chưa ghi Có người hưởng và quy tắc cho phép trả lại, dừng phân bổ, lập kết quả return và chuyển tiền về ngân hàng gửi.
- Nếu có nghĩa vụ giữ tiền theo pháp luật/kiểm soát, xử lý theo yêu cầu có thẩm quyền; không tự trả lại để đáp ứng yêu cầu của người gửi.
- Lưu lý do, thời điểm, người xử lý và mã tham chiếu trả tiền.

### Bút toán minh họa trước khi ghi Có

Giả sử ngân hàng nhận đã nhận 20.000.000 VND nhưng chưa ghi Có tài khoản người hưởng. Tiền đang được theo dõi ở tài khoản chờ:

| Bút toán nhận tiền | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-IN-01 | Tiền thanh toán liên ngân hàng/nostro | 20.000.000 |  |
| JRN-IN-01 | Tiền chuyển đến chờ phân bổ |  | 20.000.000 |

Ngân hàng nhận xác nhận có thể trả lại toàn bộ trước khi ghi Có người hưởng:

| Bút toán trả lại | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-RET-01 | Tiền chuyển đến chờ phân bổ | 20.000.000 |  |
| JRN-RET-01 | Tiền thanh toán liên ngân hàng/nostro |  | 20.000.000 |

Kết quả:

- Tài khoản người hưởng không có bút toán ghi Có.
- Khoản chờ phân bổ giảm về 0.
- Tiền được trả về ngân hàng gửi theo mã tham chiếu.
- Ngân hàng gửi chỉ ghi Có lại tài khoản người chuyển khi xác nhận tiền hoàn về hoặc có căn cứ hạch toán phù hợp.

Tài khoản kế toán thực tế phụ thuộc mô hình nostro/clearing và loại tiền. Bảng trên chỉ thể hiện việc loại bỏ nghĩa vụ chờ phân bổ và giảm tiền thanh toán khi trả lại.

## 6. Quy trình thu hồi sau khi tài khoản người hưởng đã ghi Có

Sau khi tài khoản người hưởng đã được ghi Có, yêu cầu từ người chuyển không tự động cho phép ngân hàng nhận ghi Nợ tài khoản người hưởng. Ngân hàng nhận phải xác định căn cứ có thể thu hồi và cách liên hệ/đề nghị người hưởng trả lại tiền.

### Các trường hợp có thể xử lý

| Căn cứ | Hướng xử lý | Điều kiện kiểm soát |
|---|---|---|
| Người hưởng đồng ý hoàn trả | Nhận chỉ thị hoàn trả hợp lệ và chuyển tiền về ngân hàng gửi | Xác thực người hưởng, số tiền, tài khoản nguồn và mã giao dịch gốc |
| Ngân hàng nhận ghi Có nhầm do lỗi của mình | Điều chỉnh/đảo theo quyền và quy định áp dụng | Có bằng chứng lỗi, phê duyệt độc lập và bút toán liên kết |
| Giao dịch được thực hiện trái thẩm quyền hoặc có gian lận | Kích hoạt điều tra, phong tỏa/thu hồi khi có căn cứ | Tuân thủ pháp luật, quy định báo cáo và thẩm quyền |
| Có quyết định hợp lệ của cơ quan có thẩm quyền | Thực hiện trong phạm vi quyết định | Kiểm tra đối tượng, số tiền, tài khoản và hiệu lực quyết định |
| Có điều khoản hợp đồng/quy tắc cho phép điều chỉnh | Xử lý theo phạm vi đã thỏa thuận | Chứng minh điều khoản áp dụng và điều kiện phát sinh |
| Người hưởng từ chối hoặc không phản hồi | Ghi nhận kết quả không thu hồi được ở thời điểm hiện tại | Thông báo người gửi và hướng dẫn bước tiếp theo phù hợp |

### Không tự ý ghi Nợ người hưởng

Ngân hàng không nên ghi Nợ tài khoản người hưởng chỉ dựa trên yêu cầu của người chuyển. Cần có một trong các căn cứ hợp lệ như:

- Người hưởng đồng ý hoặc gửi chỉ thị hoàn trả hợp lệ.
- Lỗi ghi sổ thuộc ngân hàng và có quyền điều chỉnh theo quy định/hợp đồng.
- Quyết định hoặc yêu cầu hợp pháp của cơ quan có thẩm quyền.
- Điều khoản/ủy quyền đã được xác lập và có thể áp dụng cho trường hợp cụ thể.

Việc tài khoản người hưởng còn đủ số dư không tự tạo quyền thu hồi. Việc ngân hàng gửi đã ghi Nợ người chuyển cũng không tự tạo quyền ghi Nợ người hưởng.

### Liên hệ người hưởng

Ngân hàng nhận cần tuân thủ bảo mật và quy trình liên hệ. Nội dung đề nghị hoàn trả nên nêu giao dịch liên quan, số tiền, lý do yêu cầu và cách xác nhận. Không tiết lộ dữ liệu không cần thiết của người chuyển hoặc cáo buộc gian lận chưa được xác minh.

Nếu người hưởng đồng ý, ngân hàng xác nhận:

- Người đồng ý có quyền trên tài khoản nhận không.
- Số tiền đồng ý hoàn trả là toàn bộ hay một phần.
- Tài khoản còn đủ số dư khả dụng hay có hạn chế.
- Phí và loại tiền hoàn trả.
- Người hưởng đã hiểu việc ghi Nợ tài khoản của mình.
- Chỉ thị có được xác thực và lưu chứng từ hay không.

## 7. Thu hồi toàn bộ, một phần và không thu hồi được

Không phải mọi yêu cầu đều thu hồi được toàn bộ. Người hưởng có thể đã sử dụng một phần tiền, tài khoản bị hạn chế hoặc chỉ đồng ý hoàn trả một phần.

### Ví dụ thu hồi một phần

Ngân hàng ghi Có nhầm 20.000.000 VND vào tài khoản người hưởng. Người hưởng đã sử dụng 8.000.000 VND và đồng ý trả lại phần còn khả dụng 12.000.000 VND:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số tiền ghi Có ban đầu | 20.000.000 VND |
| Phần người hưởng đã sử dụng | 8.000.000 VND |
| Phần đồng ý hoàn trả | 12.000.000 VND |
| Phần chưa thu hồi | 8.000.000 VND |

Ngân hàng nhận chỉ ghi Nợ 12.000.000 VND khi có chỉ thị/căn cứ hợp lệ. Phần 8.000.000 VND còn lại được theo dõi trong hồ sơ, không tự động làm số dư người hưởng âm.

### Bút toán minh họa khi người hưởng đồng ý hoàn trả

Giả sử tài khoản người hưởng đã được ghi Có 20.000.000 VND. Người hưởng xác nhận hoàn trả 12.000.000 VND:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REC-01 | Tiền gửi người hưởng | 12.000.000 |  |
| JRN-REC-01 | Phải trả chuyển hoàn/clearing |  | 12.000.000 |

Khi chuyển tiền hoàn về ngân hàng gửi:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REC-02 | Phải trả chuyển hoàn/clearing | 12.000.000 |  |
| JRN-REC-02 | Tiền thanh toán liên ngân hàng/nostro |  | 12.000.000 |

Ngân hàng gửi chỉ ghi Có lại tài khoản người chuyển khi tiền hoàn đã được nhận hoặc theo căn cứ hạch toán của tuyến. Không ghi Có người chuyển chỉ vì ngân hàng nhận đã chấp thuận đề nghị nhưng chưa chuyển tiền.

### Không đủ số dư hoặc người hưởng không hợp tác

Nếu người hưởng không còn đủ tiền hoặc từ chối hoàn trả:

- Ghi nhận số tiền yêu cầu, số tiền đã thu hồi và số còn thiếu.
- Lưu kết quả liên hệ, lý do từ chối hoặc không phản hồi.
- Chuyển hồ sơ theo quy trình tranh chấp/pháp lý/gian lận nếu có căn cứ.
- Thông báo người chuyển về kết quả thực tế, không cam kết thu hồi phần còn lại.
- Không tự tạo số dư âm hoặc khoản vay bắt buộc trên tài khoản người hưởng.

Nếu có quyết định hợp pháp cho phép thu hồi từ tài khoản hoặc tài sản khác, xử lý đúng phạm vi quyết định và thẩm quyền. Không suy rộng quyền từ một khoản tiền sang mọi tài khoản của cùng người hưởng.

## 8. Phân biệt giao dịch gửi lại với hai giao dịch hợp lệ độc lập

Một yêu cầu thu hồi có thể phát sinh do người chuyển nghi ngờ đã gửi lệnh hai lần. Ngân hàng cần xác định có thực sự là một lệnh bị gửi lại hay hai chỉ thị thanh toán độc lập. Nếu nhầm, có thể thu hồi nhầm một khoản hợp lệ hoặc để tồn tại một khoản ghi Nợ trùng.

### Một lệnh bị gửi lại

Khách hàng gửi lệnh TRF-9001 chuyển 20.000.000 VND từ tài khoản A sang B. Giao dịch đã ghi Có B nhưng kênh không nhận được phản hồi. Khách hàng gửi lại cùng mã lệnh/khóa chống trùng:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | TRF-9001 | TRF-9001 |
| Khóa chống gửi trùng | IDEM-9001 | IDEM-9001 |
| Mã request | REQ-01 | REQ-02 |
| Mã giao dịch lõi | TX-9001 | Trả lại TX-9001 |
| Mã bút toán | JRN-9001 | Không tạo bộ mới |
| Ghi Nợ A | 20.000.000 VND một lần | 0 VND bổ sung |
| Ghi Có B | 20.000.000 VND một lần | 0 VND bổ sung |

Nếu người chuyển yêu cầu thu hồi vì tưởng tiền bị trừ hai lần, ngân hàng phải tra soát sao kê A, journal và trạng thái B. Nếu chỉ có một lần ghi Nợ và một lần ghi Có, không có giao dịch thứ hai để thu hồi.

### Hai giao dịch hợp lệ độc lập

Khách hàng chủ động tạo hai chỉ thị riêng, TRF-9001 và TRF-9002, mỗi lệnh chuyển 20.000.000 VND cho B. Hai lệnh có mã, thời điểm, xác thực và phê duyệt riêng. Nếu cả hai đều hợp lệ, A giảm 40.000.000 VND và B tăng 40.000.000 VND. Không gộp chúng thành một giao dịch chỉ vì cùng tài khoản nguồn, người hưởng và số tiền.

| Thuộc tính | Giao dịch 1 | Giao dịch 2 |
|---|---|---|
| Mã lệnh | TRF-9001 | TRF-9002 |
| Khóa chống trùng | IDEM-9001 | IDEM-9002 |
| Mã giao dịch | TX-9001 | TX-9002 |
| Mã bút toán | JRN-9001 | JRN-9002 |
| Ý định | Chỉ thị chuyển tiền thứ nhất | Chỉ thị chuyển tiền thứ hai |
| Tác động A | Ghi Nợ 20.000.000 VND | Ghi Nợ 20.000.000 VND |
| Tác động B | Ghi Có 20.000.000 VND | Ghi Có 20.000.000 VND |

Nếu khách hàng khẳng định giao dịch thứ hai bị gửi trùng, ngân hàng phải kiểm tra bằng chứng ý định, xác thực, mã lệnh, khóa chống trùng và lịch sử phê duyệt. Không chỉ dựa trên việc hai khoản có cùng số tiền.

### Tiêu chí phân biệt

- Cùng mã lệnh/khóa chống trùng và cùng nội dung chỉ thị thường là dấu hiệu gửi lại.
- Mã request khác nhau không nhất thiết là giao dịch mới; một lệnh có thể có nhiều lần truyền.
- Hai mã lệnh và hai khóa chống trùng riêng có thể là hai chỉ thị độc lập, nhưng vẫn cần kiểm tra nghĩa vụ và xác thực.
- Hai khoản cùng số tiền/người hưởng không đủ để kết luận trùng.
- Cùng một hóa đơn hoặc nghĩa vụ bị thanh toán hai lần cần kiểm tra nội dung hợp đồng, lịch sử và xác nhận các bên.
- Chỉ thu hồi giao dịch đã được xác định là sai/trùng theo căn cứ; không thu hồi khoản hợp lệ chỉ vì có đặc điểm giống khoản khác.

## 9. Phí, tỷ giá và số tiền thực tế được thu hồi

Số tiền yêu cầu thu hồi có thể khác số tiền quay về tài khoản người chuyển do phí ngân hàng trung gian, phí tra soát, tỷ giá hoặc khấu trừ theo quy tắc tuyến.

### Phân biệt các số tiền

| Chỉ tiêu | Ý nghĩa |
|---|---|
| Số tiền giao dịch gốc | Số tiền ngân hàng đã gửi/ghi Nợ theo lệnh ban đầu |
| Số tiền yêu cầu thu hồi | Số tiền người chuyển đề nghị lấy lại |
| Số tiền ngân hàng nhận đồng ý trả | Số tiền được chấp nhận hoàn theo phản hồi |
| Số tiền thực nhận về ngân hàng gửi | Tiền thực tế về sau phí/khấu trừ |
| Số tiền ghi Có lại người chuyển | Số tiền được hoàn cho khách hàng sau quy đổi và xử lý phí |
| Số tiền còn chưa thu hồi | Chênh lệch chưa thu được, đang tranh chấp hoặc bị từ chối |

### Ví dụ thu hồi chuyển tiền khác loại tiền

Khách hàng chuyển 5.000 USD từ tài khoản VND với tỷ giá ban đầu 25.000 VND/USD. Tiền gốc quy đổi là 125.000.000 VND. Sau đó ngân hàng nhận đồng ý hoàn đủ 5.000 USD nhưng ngân hàng trung gian khấu trừ phí 20 USD, nên ngân hàng gửi thực nhận 4.980 USD.

Ngân hàng phải xác định:

- Phí 20 USD do khách hàng hay ngân hàng chịu theo điều khoản và nguyên nhân.
- Tỷ giá dùng khi ghi Có lại VND theo hợp đồng/chính sách.
- Có phải hoàn phí chuyển ban đầu hay phí tra soát không.
- Chênh lệch tỷ giá được ghi nhận vào đâu và thông báo thế nào.

Không tự động ghi Có 125.000.000 VND nếu ngân hàng thực nhận chỉ 4.980 USD và điều khoản không cam kết bảo toàn giá trị quy đổi. Cũng không tự động trừ phí nếu lỗi thuộc ngân hàng và chính sách yêu cầu ngân hàng chịu.

### Phí thu hồi

Phí thu hồi/tra soát cần có biểu phí hoặc căn cứ hợp đồng. Hồ sơ phải phân biệt:

- Phí tiếp nhận yêu cầu.
- Phí gửi yêu cầu qua ngân hàng đại lý.
- Phí chuyển hoàn.
- Phí ngân hàng nhận hoặc trung gian khấu trừ.
- Khoản phí được miễn/hoàn do lỗi của ngân hàng.

Thông báo cho khách hàng về khả năng phát sinh phí trước khi thực hiện nếu quy định yêu cầu. Không khấu trừ phí vào số tiền thu hồi mà không có căn cứ.

## 10. Trạng thái hồ sơ thu hồi và thông báo kết quả

Hồ sơ thu hồi cần có trạng thái riêng với trạng thái thanh toán gốc. Giao dịch gốc có thể đã hoàn tất trong khi yêu cầu thu hồi vẫn đang chờ phản hồi.

| Trạng thái hồ sơ | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| Mới tiếp nhận | Ngân hàng nhận yêu cầu từ khách hàng/nội bộ | Mã hồ sơ, người yêu cầu, thời điểm |
| Đang xác minh | Kiểm tra giao dịch gốc, quyền và căn cứ | Chỉ thị gốc, journal, xác thực |
| Chờ phê duyệt | Đủ thông tin nhưng cần cấp duyệt | Quyết định/phê duyệt theo hạn mức |
| Đã gửi yêu cầu thu hồi | Ngân hàng đã gửi yêu cầu tới ngân hàng liên quan | Mã tham chiếu và thời điểm gửi |
| Ngân hàng nhận đã nhận yêu cầu | Đối tác xác nhận tiếp nhận | Phản hồi tiếp nhận; chưa chứng minh đồng ý trả |
| Chờ người hưởng phản hồi | Ngân hàng nhận đang liên hệ người hưởng | Nhật ký liên hệ và hạn phản hồi |
| Được chấp thuận toàn bộ | Đồng ý trả toàn bộ số tiền yêu cầu | Phản hồi chấp thuận và số tiền |
| Được chấp thuận một phần | Chỉ đồng ý trả một phần | Số tiền chấp thuận và phần còn lại |
| Bị từ chối | Ngân hàng nhận/người hưởng từ chối | Lý do từ chối |
| Đang chuyển hoàn | Tiền được xử lý trả về | Mã giao dịch hoàn và trạng thái chuyển |
| Đã nhận tiền hoàn | Ngân hàng gửi đã nhận được tiền | Sao kê/nostro và mã tham chiếu |
| Đã ghi Có lại người chuyển | Tài khoản người chuyển được hoàn tiền | Journal ghi Có và sao kê |
| Chưa rõ kết quả | Chưa xác định trạng thái hoặc tiền đang trên đường hoàn | Mã gốc, người phụ trách và lịch tra soát |
| Đóng hồ sơ | Kết quả cuối đã được thông báo và đối soát | Hồ sơ, bút toán, thông báo và căn cứ |

Không dùng trạng thái “đã gửi yêu cầu” thay cho “đã thu hồi”. Không dùng “được chấp thuận” thay cho “đã nhận tiền hoàn”. Không đóng hồ sơ nếu tiền chưa được đối soát hoặc còn khoản chưa thu hồi mà không có trạng thái theo dõi riêng.

### Nội dung thông báo cho người chuyển

Thông báo nên chỉ rõ:

- Mã giao dịch gốc và mã hồ sơ thu hồi.
- Ngày tiếp nhận yêu cầu và lý do.
- Yêu cầu đã được gửi đến ngân hàng nhận hay chưa.
- Kết quả phản hồi: chấp thuận, chấp thuận một phần, từ chối hoặc chưa có kết quả.
- Số tiền đã thực thu hồi và số còn chưa thu hồi.
- Phí/tỷ giá áp dụng và số tiền ghi Có lại.
- Thời điểm ghi Có lại người chuyển nếu đã hoàn tất.
- Bước tiếp theo và đầu mối tra soát nếu hồ sơ còn mở.

Không hứa chắc tiền sẽ được thu hồi chỉ vì ngân hàng đã gửi yêu cầu. Nếu người hưởng từ chối hoặc tiền đã được sử dụng, phải nêu đúng giới hạn xử lý và hướng tiếp theo theo quy định.

## 11. Quyền phê duyệt và kiểm soát nghiệp vụ

Yêu cầu thu hồi có thể ảnh hưởng đến quyền lợi của người chuyển, người hưởng và ngân hàng. Cần tách người yêu cầu, người kiểm tra, người phê duyệt và người thực hiện bút toán theo ma trận quyền.

| Vai trò | Trách nhiệm | Kiểm soát |
|---|---|---|
| Khách hàng/người được ủy quyền | Yêu cầu thu hồi và cung cấp căn cứ | Xác thực danh tính và quyền trên tài khoản |
| Giao dịch viên/CSKH | Tiếp nhận, kiểm tra dữ liệu ban đầu | Không cam kết thu hồi thành công |
| Bộ phận tra soát | Gửi yêu cầu, theo dõi đối tác và kết quả | Giữ mã tham chiếu và nhật ký liên hệ |
| Bộ phận thanh toán | Dừng lệnh/nhận tiền hoàn/ghi sổ | Chỉ ghi bút toán theo trạng thái và căn cứ |
| Kiểm soát viên | Kiểm tra chứng từ và số tiền | Độc lập với người lập khi chính sách yêu cầu |
| Cấp phê duyệt | Chấp thuận thu hồi/đảo/hoàn theo ngưỡng | Đúng hạn mức và lý do |
| Tuân thủ/pháp chế | Đánh giá gian lận, phong tỏa hoặc yêu cầu pháp lý | Tuân thủ quy định và bảo mật |

### Ma trận quyết định tham khảo

| Tình huống | Quyết định nghiệp vụ | Cấp kiểm soát |
|---|---|---|
| Lệnh chưa ghi Nợ, chưa gửi | Hủy theo quyền lệnh gốc | Theo quyền lập/duyệt giao dịch |
| Đã giữ tiền nhưng chưa ghi Nợ | Hủy và giải phóng hold | Xác minh người yêu cầu và mã hold |
| Đã ghi Nợ, chưa ghi Có | Dừng/thu hồi trước ghi Có và hoàn nguồn khi có xác nhận | Kiểm soát thanh toán và phê duyệt theo quy định |
| Ngân hàng nhận đã nhận tiền nhưng người hưởng chưa ghi Có | Đề nghị giữ/trả theo quy tắc tuyến | Bộ phận thanh toán/tra soát |
| Người hưởng đã ghi Có, đồng ý trả | Nhận chỉ thị hoàn trả và xử lý giao dịch hoàn | Xác thực người hưởng, quyền và phê duyệt |
| Người hưởng đã ghi Có, không đồng ý trả | Không tự ghi Nợ; chuyển hướng tranh chấp/pháp lý nếu có căn cứ | Tuân thủ/pháp chế và cấp có thẩm quyền |
| Ngân hàng ghi Có nhầm | Điều chỉnh/đảo theo quy định | Phê duyệt độc lập và bằng chứng lỗi |
| Có quyết định pháp lý | Thực hiện đúng phạm vi | Pháp chế/tuân thủ xác nhận |

## 12. Ngoại lệ và hướng xử lý

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Người gửi yêu cầu thu hồi sau khi người hưởng đã ghi Có | Khách hàng kỳ vọng ngân hàng tự động lấy lại tiền | Giải thích quy trình sau ghi Có; gửi đề nghị và chờ căn cứ/đồng ý |
| Ngân hàng nhận đã nhận tiền nhưng chưa phân bổ | Có thể trả lại hoặc vẫn đang kiểm soát | Kiểm tra suspense/clearing và quy tắc tuyến trước khi trả |
| Không xác định được đã ghi Có hay chưa | Hoàn tiền sai hoặc thu hồi trùng | Giữ trạng thái chưa rõ; tra cứu journal và đối tác |
| Người hưởng đã sử dụng một phần | Không đủ số dư thu hồi toàn bộ | Thu hồi phần có căn cứ, theo dõi phần còn lại |
| Người hưởng từ chối hoàn trả | Yêu cầu không đạt kết quả | Lưu phản hồi, thông báo người gửi và chuyển bước tranh chấp phù hợp |
| Tài khoản người hưởng bị phong tỏa | Có giới hạn pháp lý trên tài khoản | Làm theo quyết định phong tỏa; không tự ý ghi Nợ |
| Giao dịch gửi trùng do timeout | Có thể tạo hai lần ghi Nợ/Có | Đối chiếu mã lệnh/khóa và journal trước khi yêu cầu thu hồi |
| Hai lệnh độc lập bị nhận diện nhầm là trùng | Có thể thu hồi một giao dịch hợp lệ | Kiểm tra hai chỉ thị, chứng từ và phê duyệt riêng |
| Ngân hàng nhận chấp thuận nhưng tiền chưa về | Ghi Có lại người chuyển quá sớm | Chờ tiền thực nhận hoặc căn cứ ghi sổ đã được phê duyệt |
| Tiền hoàn về thiếu phí | Sai lệch số tiền | Đối chiếu sao kê đại lý, chỉ dẫn phí và điều khoản |
| Hoàn trả bằng loại tiền khác | Phát sinh chênh lệch tỷ giá | Tính theo quy tắc tỷ giá hoàn và thông báo khách hàng |
| Đã ghi Có người chuyển nhưng tiền hoàn về bị đảo ngược | Nguy cơ số dư âm/thiếu đối ứng | Tra soát bút toán, điều chỉnh theo căn cứ và phê duyệt |
| Yêu cầu thu hồi không có quyền | Rủi ro lộ dữ liệu hoặc điều chỉnh trái phép | Từ chối, lưu lý do, không liên hệ người hưởng nếu chưa đủ căn cứ |
| Nhiều yêu cầu thu hồi cho cùng giao dịch | Gửi trùng yêu cầu và phí | Dùng mã hồ sơ gốc, gắn request mới vào hồ sơ hiện có |
| Thu hồi một phần nhưng hồ sơ đóng toàn bộ | Che giấu phần chưa thu hồi | Giữ số dư còn phải thu hồi và trạng thái mở |

## 13. Đối soát bút toán và số dư

Đối soát cần trả lời được tiền đang ở đâu, ai đang giữ, khoản nào đã ghi Có, khoản nào đã hoàn và số tiền thực tế người chuyển được nhận lại.

### Dữ liệu cần đối chiếu

1. Chỉ thị thanh toán gốc và mã giao dịch.
2. Hồ sơ yêu cầu thu hồi, lý do và người yêu cầu.
3. Tài khoản nguồn và bút toán ghi Nợ ban đầu.
4. Tài khoản người hưởng và bút toán ghi Có (nếu có).
5. Tài khoản suspense/clearing hoặc tài khoản thanh toán liên ngân hàng.
6. Yêu cầu thu hồi gửi đi và phản hồi ngân hàng nhận.
7. Chỉ thị đồng ý hoàn trả hoặc căn cứ pháp lý/điều chỉnh.
8. Bút toán ghi Nợ người hưởng và chuyển hoàn (nếu có).
9. Sao kê nostro/clearing chứng minh tiền đã về ngân hàng gửi.
10. Bút toán ghi Có lại người chuyển, phí và chênh lệch tỷ giá.

### Công thức kiểm soát

Với khoản thu hồi một loại tiền và không có phí/chênh lệch:

\[
\text{Số tiền yêu cầu thu hồi}
= \text{Đã thu hồi}
+ \text{Còn chưa thu hồi}
\]

Với mô hình có tài khoản trung gian, số tiền đã ghi Nợ nguồn phải được giải thích bởi số đã ghi Có người hưởng, số đã trả về nguồn và số còn ở clearing/chờ xử lý. Không cộng trùng một khoản ở nhiều nhóm.

### Ví dụ đối soát

Giao dịch gốc 20.000.000 VND đã ghi Có người hưởng. Người hưởng đồng ý hoàn 12.000.000 VND. Ngân hàng nhận đã ghi Nợ người hưởng và chuyển hoàn; ngân hàng gửi đã nhận đủ 12.000.000 VND và ghi Có lại người chuyển:

| Chỉ tiêu | Số tiền | Bằng chứng |
|---|---:|---|
| Giao dịch gốc đã ghi Nợ người chuyển | 20.000.000 VND | Journal nguồn |
| Giao dịch gốc đã ghi Có người hưởng | 20.000.000 VND | Journal đích |
| Số tiền người hưởng đồng ý hoàn | 12.000.000 VND | Chỉ thị hoàn trả |
| Số tiền ngân hàng gửi thực nhận | 12.000.000 VND | Sao kê thanh toán |
| Số tiền ghi Có lại người chuyển | 12.000.000 VND | Journal hoàn nguồn |
| Số tiền còn chưa thu hồi | 8.000.000 VND | Hồ sơ thu hồi còn mở |

Không đóng hồ sơ toàn bộ như đã thu hồi đủ. Cần ghi rõ 12 triệu đã thu hồi, 8 triệu chưa thu hồi và căn cứ/trạng thái của phần còn lại.

## 14. Giao dịch chưa rõ kết quả và xử lý khi tải cao

Trong thời điểm cao điểm hoặc khi mạng thanh toán gián đoạn, yêu cầu thu hồi có thể được gửi nhiều lần trong khi giao dịch gốc vẫn đang được xử lý. Ngân hàng cần tránh hai sai lầm: hoàn tiền trước khi biết giao dịch gốc đã được ghi Có hay chưa; và gửi lại lệnh gốc trong khi yêu cầu thu hồi đang được xử lý.

### Quy trình xử lý chưa rõ kết quả

1. Giữ mã giao dịch gốc, mã hồ sơ thu hồi và khóa chống gửi trùng.
2. Tra cứu trạng thái tại ngân hàng gửi và ngân hàng nhận.
3. Kiểm tra bút toán ghi Nợ nguồn, ghi Có người hưởng và tài khoản clearing.
4. Kiểm tra yêu cầu thu hồi đã gửi, phản hồi tiếp nhận và kết quả chấp thuận/từ chối.
5. Nếu người hưởng chưa ghi Có và tiền còn ở tài khoản chờ, xử lý theo nhánh trước ghi Có.
6. Nếu người hưởng đã ghi Có, chuyển sang nhánh sau ghi Có và xác định căn cứ.
7. Nếu tiền đã chuyển hoàn, chờ xác nhận thực nhận trước khi ghi Có lại người chuyển.
8. Nếu chưa thể kết luận, duy trì trạng thái chưa rõ, có người phụ trách, thời hạn và lịch tra soát.

Không tạo giao dịch hoàn tiền thủ công để làm giảm khiếu nại khi chưa có tiền hoàn hoặc căn cứ ghi sổ. Không gửi thêm một lệnh chuyển mới cho cùng nghĩa vụ trong lúc giao dịch cũ chưa rõ kết quả.

### Độ trễ cần đo

- Thời gian tiếp nhận và xác thực yêu cầu thu hồi.
- Thời gian xác định trạng thái ghi Nợ/ghi Có từ sổ cái.
- Thời gian gửi yêu cầu tới ngân hàng nhận.
- Thời gian nhận phản hồi tiếp nhận và kết quả xử lý.
- Thời gian người hưởng phản hồi đồng ý/từ chối nếu cần.
- Thời gian tiền hoàn về và ghi Có lại người chuyển.
- Thời gian xử lý sai lệch/ngoại lệ và đóng hồ sơ.

SLA cần phân biệt phần ngân hàng kiểm soát trực tiếp với thời gian phụ thuộc ngân hàng đối tác/người hưởng. Có thể đo P95/P99 cho bước tra cứu nội bộ, ví dụ P95 không quá 2 giây và P99 không quá 5 giây cho truy vấn trạng thái sổ cái trong điều kiện tải mục tiêu. Thời gian phản hồi ngân hàng nhận và thời gian người hưởng đồng ý hoàn trả phải có SLA riêng theo tuyến/quy tắc; không áp đặt một thời hạn chung cho mọi giao dịch.

### Tính đúng số dư trong tải cao

- Một giao dịch gốc chỉ có một hiệu ứng ghi Nợ nguồn và một hiệu ứng ghi Có đích theo chỉ thị.
- Gửi lại cùng yêu cầu thu hồi không tạo yêu cầu thu hồi tài chính mới hoặc bút toán hoàn tiền mới.
- Hai lệnh độc lập có đủ xác thực/phê duyệt vẫn được xử lý riêng.
- Không ghi Nợ người hưởng khi chưa có quyền/căn cứ.
- Không ghi Có lại người chuyển trước khi tiền hoàn về hoặc có căn cứ hạch toán được phê duyệt.
- Tiền đang ở clearing phải gắn với mã giao dịch và không bị dùng cho hai nhánh xử lý.
- Thu hồi một phần phải duy trì số dư còn chưa thu hồi.
- Sau gián đoạn, đối chiếu lại từng mã giao dịch và journal trước khi chạy tiếp batch.

## 15. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| RET-01 | Khách hàng yêu cầu thu hồi | Tạo hồ sơ gắn mã giao dịch gốc, người yêu cầu, lý do, số tiền và thời điểm |
| RET-02 | Xác minh người yêu cầu | Chỉ chủ thể/người được ủy quyền hợp lệ được yêu cầu theo quy định |
| RET-03 | Lệnh chưa ghi Nợ/chưa gửi | Có thể hủy theo quyền; không tạo bút toán hoàn tiền |
| RET-04 | Lệnh đã giữ tiền nhưng chưa ghi Nợ | Giải phóng đúng khoản giữ; số dư sổ cái không đổi |
| RET-05 | Lệnh đã ghi Nợ nhưng chưa đến ngân hàng nhận | Gửi yêu cầu dừng/thu hồi theo tuyến; theo dõi phản hồi và tiền hoàn |
| RET-06 | Ngân hàng nhận đã nhận tiền nhưng người hưởng chưa ghi Có | Phân biệt tiền quyết toán với tiền ghi Có; xử lý giữ/trả theo quy tắc |
| RET-07 | Người hưởng đã ghi Có | Không tự động coi yêu cầu người gửi là căn cứ ghi Nợ người hưởng |
| RET-08 | Người hưởng đồng ý hoàn trả | Có chỉ thị hợp lệ, số tiền, tài khoản và bút toán hoàn liên kết giao dịch gốc |
| RET-09 | Ngân hàng ghi Có nhầm | Có bằng chứng lỗi và phê duyệt điều chỉnh/đảo; giữ lịch sử giao dịch gốc |
| RET-10 | Có quyết định hợp pháp | Thực hiện đúng phạm vi, đối tượng, số tiền và thời hạn của quyết định |
| RET-11 | Người hưởng đã sử dụng một phần | Chỉ thu hồi phần đủ điều kiện; phần còn lại tiếp tục theo dõi |
| RET-12 | Người hưởng từ chối/không phản hồi | Lưu kết quả; không ghi Nợ cưỡng chế nếu không có căn cứ |
| RET-13 | Tài khoản người hưởng bị phong tỏa | Xử lý theo phạm vi phong tỏa; không tự suy ra quyền thu hồi |
| RET-14 | Thu hồi một phần | Phân biệt số yêu cầu, số đã thu hồi và số còn chưa thu hồi |
| RET-15 | Tiền hoàn đã về ngân hàng gửi | Có sao kê/nostro hoặc bằng chứng thanh toán trước khi ghi Có lại người chuyển |
| RET-16 | Phí/tỷ giá phát sinh | Tách tiền gốc, phí và chênh lệch; áp dụng đúng điều khoản |
| RET-17 | Một yêu cầu thu hồi bị gửi lại | Trả trạng thái hồ sơ gốc; không gửi yêu cầu/bút toán trùng |
| RET-18 | Hai giao dịch hợp lệ độc lập | Giữ hai mã lệnh và bút toán riêng; không tự gộp theo số tiền/người hưởng |
| RET-19 | Chưa rõ người hưởng đã ghi Có hay chưa | Tra cứu journal và clearing; không hoàn tiền hoặc gửi lệnh mới khi chưa rõ |
| RET-20 | Ngân hàng nhận chấp thuận nhưng tiền chưa về | Giữ trạng thái đang chuyển hoàn; chưa ghi Có lại người chuyển |
| RET-21 | Đối soát cuối ngày | Giao dịch gốc, yêu cầu thu hồi, clearing, tiền hoàn, phí và số dư khách hàng khớp hoặc có ngoại lệ |
| RET-22 | Tải cao/khôi phục sau gián đoạn | P95/P99 truy vấn nội bộ đạt SLA; không ghi Nợ/Có/hoàn trùng; từng ngoại lệ có người phụ trách |
| RET-23 | Đóng hồ sơ | Có kết quả cuối, số tiền thực thu hồi, phần còn lại, căn cứ, bút toán và thông báo |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — yêu cầu trước khi người hưởng ghi Có**

- Lệnh 20.000.000 VND đã được ngân hàng nhận quyết toán nhưng tiền đang ở tài khoản chờ phân bổ; tài khoản người hưởng chưa ghi Có.
- Ngân hàng gửi yêu cầu thu hồi và ngân hàng nhận xác nhận trả toàn bộ.
- Kết quả đạt: ngân hàng nhận không ghi Có người hưởng; ghi giảm khoản chờ và chuyển trả 20.000.000 VND; ngân hàng gửi chỉ ghi Có lại người chuyển khi tiền hoàn đã được xác nhận.

**Tình huống 2 — yêu cầu sau khi người hưởng ghi Có**

- Tài khoản người hưởng đã được ghi Có 20.000.000 VND.
- Người chuyển yêu cầu thu hồi do nhập sai người nhận.
- Kết quả đạt: ngân hàng nhận tiếp nhận đề nghị, xác minh căn cứ và liên hệ người hưởng; không tự động ghi Nợ tài khoản chỉ vì người chuyển yêu cầu.

**Tình huống 3 — người hưởng đồng ý hoàn một phần**

- Người hưởng nhận 20.000.000 VND, đã sử dụng 8.000.000 VND và đồng ý hoàn 12.000.000 VND.
- Kết quả đạt: ghi Nợ người hưởng 12.000.000 VND theo chỉ thị hợp lệ; chuyển hoàn và ghi Có người chuyển khi tiền thực nhận; theo dõi 8.000.000 VND còn chưa thu hồi.

**Tình huống 4 — một lệnh bị gửi lại**

- Lệnh TRF-9001 đã ghi Nợ A và ghi Có B; kênh mất phản hồi nên khách hàng gửi lại cùng mã/khóa.
- Kết quả đạt: tra cứu và trả kết quả TX-9001; chỉ có một bộ bút toán; nếu yêu cầu thu hồi, kiểm tra đúng giao dịch gốc thay vì tạo một giao dịch thứ hai.

**Tình huống 5 — hai lệnh độc lập**

- Khách hàng có hai chỉ thị TRF-9001 và TRF-9002, mỗi lệnh 20.000.000 VND, cùng người hưởng nhưng có mã, xác thực và phê duyệt riêng.
- Kết quả đạt: hai lệnh được ghi sổ riêng nếu đủ điều kiện; không tự động thu hồi một lệnh chỉ vì hai khoản giống số tiền/người nhận.

**Tình huống 6 — ngân hàng nhận đồng ý nhưng tiền chưa về**

- Ngân hàng nhận phản hồi chấp thuận hoàn 12.000.000 VND nhưng sao kê thanh toán chưa có khoản tiền về.
- Kết quả đạt: hồ sơ ở trạng thái đang chuyển hoàn; chưa ghi Có tài khoản người chuyển; tiếp tục đối soát cho đến khi nhận tiền.

## 16. Checklist xử lý yêu cầu thu hồi

Khi tiếp nhận và xử lý yêu cầu, cần xác nhận:

1. Người yêu cầu có phải chủ tài khoản/người được ủy quyền hợp lệ không?
2. Mã giao dịch gốc, số tiền, loại tiền và tài khoản nguồn là gì?
3. Lệnh đang ở ngân hàng gửi, đang trên tuyến, đã đến ngân hàng nhận hay đã ghi Có người hưởng?
4. Tiền đã quyết toán vào ngân hàng nhận nhưng còn ở tài khoản chờ hay chưa?
5. Có journal ghi Có tài khoản người hưởng không?
6. Lý do thu hồi là chuyển nhầm, sai số tiền, gửi trùng, gian lận, lỗi ngân hàng hay tranh chấp?
7. Căn cứ nào cho phép dừng, trả, ghi Nợ người hưởng hoặc đảo giao dịch?
8. Yêu cầu thu hồi toàn bộ hay một phần?
9. Người hưởng đã sử dụng tiền hoặc có hạn chế/phong tỏa không?
10. Ngân hàng nhận đã phản hồi chấp thuận/từ chối chưa?
11. Tiền hoàn đã thực sự về ngân hàng gửi chưa?
12. Phí và tỷ giá có làm số tiền hoàn khác số tiền gốc không?
13. Có yêu cầu gửi lại cho cùng giao dịch hoặc hai giao dịch độc lập không?
14. Clearing, tài khoản nguồn, tài khoản người hưởng và journal có khớp không?
15. Phần chưa thu hồi có người phụ trách, thời hạn và trạng thái theo dõi không?

Một yêu cầu thu hồi chỉ được đóng khi ngân hàng xác định được **mốc ghi Có của người hưởng, căn cứ xử lý, số tiền thực tế đã quay về, tác động lên số dư hai bên và phần còn chưa thu hồi (nếu có)**. Trước khi người hưởng được ghi Có, ngân hàng có thể còn khả năng dừng hoặc trả khoản tiền theo quy tắc tuyến. Sau khi đã ghi Có, phải xử lý bằng sự đồng ý, căn cứ điều chỉnh hoặc thẩm quyền hợp pháp; yêu cầu thu hồi tự nó không phải lệnh ghi Nợ tài khoản người hưởng.
