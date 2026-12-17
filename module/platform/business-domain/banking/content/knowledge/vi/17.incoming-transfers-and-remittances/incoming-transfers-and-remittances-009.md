# Thực hành lập hồ sơ cho khoản nhận đến chưa đủ điều kiện ghi có

Một khoản chuyển tiền đến có thể đã được ngân hàng nhận thông điệp thanh toán, thậm chí tiền đã về tài khoản Nostro, nhưng vẫn chưa đủ điều kiện ghi Có vào tài khoản khách hàng. Nguyên nhân thường gặp gồm thiếu thông tin người thụ hưởng, sai lệch tên/tài khoản, thiếu chứng từ mục đích, cần xác minh nguồn tiền hoặc có cảnh báo tuân thủ chưa được xử lý.

Trong trường hợp này, ngân hàng phải lập hồ sơ theo dõi khoản nhận đến, xác định rõ **đã nhận thông điệp hay đã nhận tiền quyết toán**, lý do chưa ghi Có, số tiền đang được theo dõi, người chịu trách nhiệm và điều kiện để giải quyết. Tiền đã về Nostro không tự động trở thành số dư của khách hàng. Ngân hàng chỉ ghi Có tài khoản thụ hưởng khi đã đáp ứng điều kiện nhận tiền và hoàn tất kiểm soát theo quy định.

Bài thực hành thuộc nghiệp vụ nhận tiền và kiều hối. Trọng tâm là hồ sơ khoản nhận chờ, biến động số dư và bút toán, cách yêu cầu bổ sung chứng từ, phân biệt thông điệp gửi lại với hai khoản nhận độc lập, xử lý kết quả chưa rõ và đối soát. Yêu cầu cụ thể về ngoại hối, AML/KYC, cấm vận, chứng từ và thời hạn phải tuân theo quy định pháp luật, hợp đồng và chính sách ngân hàng có hiệu lực.

## 1. Phân biệt các trạng thái của khoản nhận đến

Không nên dùng một trạng thái chung như “tiền đến” cho mọi sự kiện. Cần phân biệt tối thiểu:

| Trạng thái | Sự kiện đã xảy ra | Có được ghi Có tài khoản khách hàng? |
|---|---|---|
| Nhận thông điệp thanh toán | Ngân hàng nhận dữ liệu chỉ thị từ ngân hàng gửi hoặc hệ thống thanh toán | Chưa. Thông điệp chưa chứng minh tiền đã quyết toán. |
| Đang xác minh thông tin | Đang kiểm tra người gửi, người nhận, tài khoản, mục đích và chứng từ | Chưa, nếu còn điều kiện bắt buộc chưa hoàn tất. |
| Đã nhận tiền quyết toán | Sao kê Nostro/hệ thống quyết toán xác nhận tiền đã về ngân hàng | Chưa chắc. Tiền có thể được theo dõi ở tài khoản phải trả khoản nhận chờ. |
| Chờ bổ sung chứng từ | Thiếu hóa đơn, hợp đồng, giấy tờ hoặc giải trình cần thiết | Chưa, cho đến khi tài liệu được kiểm tra và chấp nhận. |
| Chờ xử lý tuân thủ | Có cảnh báo sàng lọc hoặc yêu cầu rà soát AML/KYC/cấm vận chưa kết luận | Chưa, cho đến khi cấp có thẩm quyền đưa ra kết luận. |
| Đủ điều kiện ghi Có | Các kiểm tra và phê duyệt cần thiết đã hoàn tất | Có thể ghi Có theo quy trình. |
| Đã ghi Có | Bút toán vào tài khoản thụ hưởng đã được ghi sổ | Có. Số dư sổ cái tăng; số dư khả dụng tùy khoản giữ/hạn chế. |
| Từ chối/hoàn trả | Ngân hàng quyết định không ghi Có và xử lý hoàn tiền theo căn cứ | Không ghi Có; theo dõi tiền cho đến khi hoàn trả được thực hiện. |
| Chưa rõ kết quả | Chưa xác định tiền đã quyết toán, đã ghi Có hay đã được trả về | Không tạo giao dịch mới hoặc ghi Có lần hai; phải tra soát. |

Thông điệp thanh toán và dòng tiền quyết toán là hai bằng chứng khác nhau. Nếu mới nhận thông điệp nhưng chưa thấy tiền về Nostro, không được ghi nhận như thể ngân hàng đã nhận tiền. Nếu tiền đã về Nostro nhưng chưa đủ điều kiện ghi Có, ngân hàng phải theo dõi nghĩa vụ với khoản nhận chờ theo chính sách kế toán.

## 2. Cấu trúc hồ sơ khoản nhận đến chưa đủ điều kiện ghi Có

Hồ sơ phải giúp người xử lý khác tiếp tục được công việc mà không cần suy đoán lý do tiền đang chờ. Mỗi khoản nhận cần có một mã hồ sơ nội bộ liên kết với mã tham chiếu thanh toán gốc.

### 2.1. Thông tin nhận diện khoản nhận

| Nhóm thông tin | Trường cần ghi nhận | Mục đích |
|---|---|---|
| Hồ sơ nội bộ | Mã hồ sơ, ngày giờ mở, đơn vị/quầy tiếp nhận, người phụ trách | Quản lý vòng đời và trách nhiệm xử lý. |
| Chỉ thị thanh toán | Mã tham chiếu ngân hàng gửi, UETR hoặc mã xuyên suốt nếu có, mã thông điệp, ngày giờ nhận | Tra cứu và ngăn xử lý trùng. |
| Ngân hàng gửi | Tên, BIC/mã định danh, quốc gia, tài khoản đại lý nếu được cung cấp | Xác định nguồn chỉ thị và đầu mối tra soát. |
| Ngân hàng trung gian | Tên, BIC/mã định danh, thứ tự chặng và tham chiếu riêng | Theo dõi đường đi và phí từng chặng. |
| Người chuyển | Tên pháp lý, địa chỉ/quốc gia và thông tin liên quan có trong chỉ thị | Đối chiếu người gửi với chứng từ và sàng lọc. |
| Người thụ hưởng | Tên, số tài khoản/IBAN, ngân hàng nhận, chi nhánh nếu cần | Xác định tài khoản dự kiến ghi Có. |
| Giá trị | Số tiền, đồng tiền, ngày giá trị, mã phí OUR/SHA/BEN và số tiền thực nhận | Xác định khoản tiền thực tế ngân hàng đang nắm giữ. |
| Nội dung | Mục đích chuyển tiền, mã hóa đơn/hợp đồng hoặc nội dung thanh toán | Đối chiếu mục đích và chứng từ. |
| Quyết toán | Tài khoản Nostro, mã tham chiếu sao kê, số tiền ghi Có Nostro, thời điểm nhận | Chứng minh tiền đã thực sự về ngân hàng. |

### 2.2. Lý do chưa ghi Có

Không ghi lý do chung chung như “đang kiểm tra”. Phải phân loại và mô tả sự kiện cụ thể:

- Thiếu chứng từ chứng minh mục đích hoặc nguồn tiền.
- Tên người thụ hưởng trên thông điệp không khớp tên chủ tài khoản.
- Số tài khoản/IBAN không đầy đủ hoặc không xác định được tài khoản nhận.
- Thông tin người chuyển thiếu hoặc mâu thuẫn.
- Cảnh báo sàng lọc cần bộ phận tuân thủ xem xét.
- Tài khoản thụ hưởng bị hạn chế ghi Có hoặc có quyết định áp dụng.
- Số tiền thực nhận khác số tiền chỉ thị do phí hoặc chênh lệch quyết toán chưa rõ.
- Ngân hàng nhận được thông điệp nhưng chưa xác nhận tiền quyết toán.
- Có dấu hiệu thông điệp hoặc khoản tiền trùng lặp.

Với mỗi lý do, hồ sơ phải ghi trạng thái, bằng chứng, người/bộ phận xử lý, tài liệu cần bổ sung, thời điểm yêu cầu và thời hạn theo SLA. Nếu có nhiều lý do, theo dõi từng lý do riêng; chỉ chuyển sang đủ điều kiện ghi Có khi tất cả điều kiện bắt buộc đã được giải quyết.

### 2.3. Tài liệu và bằng chứng

Hồ sơ có thể bao gồm:

- Bản ghi thông điệp thanh toán gốc và các thông điệp sửa đổi/gửi lại.
- Sao kê Nostro hoặc xác nhận quyết toán của hệ thống thanh toán.
- Hồ sơ khách hàng và tài khoản thụ hưởng có liên quan.
- Hóa đơn, hợp đồng, giấy báo học phí/viện phí hoặc chứng từ mục đích theo loại giao dịch.
- Giải trình nguồn tiền hoặc quan hệ giữa người chuyển và người thụ hưởng khi được yêu cầu.
- Kết quả sàng lọc và quyết định của bộ phận có thẩm quyền; lưu thông tin ở mức được phép truy cập.
- Yêu cầu bổ sung chứng từ, phản hồi của khách hàng và thời điểm nhận.
- Phê duyệt ghi Có, từ chối, hoàn trả hoặc chuyển cấp.
- Bút toán, chứng từ ghi Có/hoàn trả và lịch sử cập nhật trạng thái.

Không ghi nhận “đã nhận đủ hồ sơ” nếu tài liệu chỉ được tải lên nhưng chưa được kiểm tra. Cần phân biệt tài liệu đã nhận, tài liệu hợp lệ và kết luận nghiệp vụ đã được phê duyệt.

## 3. Tình huống thực hành

### 3.1. Dữ liệu khoản nhận đến

Ngày 15/12/2026, ngân hàng A tại Việt Nam nhận một khoản chuyển tiền quốc tế cho khách hàng doanh nghiệp. Dữ liệu tại thời điểm 10:00 như sau:

| Thuộc tính | Dữ liệu tình huống |
|---|---|
| Mã hồ sơ dự kiến | IN-20261215-041 |
| Mã tham chiếu thanh toán | REF-PA-7781 |
| Mã xuyên suốt | UETR-EXAMPLE-7781 |
| Thời điểm nhận thông điệp | 09:15, 15/12/2026 (giờ Việt Nam) |
| Ngân hàng gửi | East Harbor Bank, quốc gia gửi: Singapore |
| Ngân hàng trung gian | Union Clearing Bank |
| Người chuyển | Pacific Parts Ltd |
| Người thụ hưởng | Công ty An Phú Logistics |
| Tài khoản thụ hưởng | Tài khoản USD kết thúc bằng 4821 tại ngân hàng A |
| Số tiền chỉ thị | 8.000 USD |
| Đồng tiền | USD |
| Ngày giá trị trên chỉ thị | 15/12/2026 |
| Lựa chọn phí | OUR |
| Nội dung thanh toán | Thanh toán hóa đơn AP-2415 |
| Chứng từ hiện có | Thông điệp thanh toán; chưa có hóa đơn AP-2415 và hợp đồng liên quan |
| Tài khoản Nostro nhận tiền | Nostro USD của ngân hàng A tại ngân hàng đại lý |
| Thời điểm Nostro báo Có | 09:18, 15/12/2026 |
| Số tiền thực nhận trên Nostro | 8.000 USD; hồ sơ đại lý thể hiện phí được thu riêng, không khấu trừ tiền gốc |
| Tài khoản thụ hưởng | Đang hoạt động, được phép nhận USD; tên tài khoản khớp tên người thụ hưởng |
| Số dư sổ cái tài khoản trước giao dịch | 12.000 USD |
| Khoản giữ đang có | 2.000 USD |
| Số dư khả dụng trước giao dịch | 10.000 USD |
| Kết quả sàng lọc | Có cảnh báo tương đồng tên với một đối tượng khác; quốc gia và thông tin định danh chưa trùng khớp, đang chờ bộ phận tuân thủ kết luận |
| Trạng thái tại 10:00 | Đã nhận tiền quyết toán; chờ bổ sung chứng từ và chờ kết luận tuân thủ; chưa ghi Có tài khoản khách hàng |

Giả định của tình huống: ngân hàng đã xác nhận tiền thực sự về Nostro 8.000 USD; chưa có phí nào bị khấu trừ khỏi tiền gốc; tài khoản thụ hưởng không bị phong tỏa và được phép nhận tiền nếu các kiểm soát còn lại đạt. Cảnh báo sàng lọc là cảnh báo cần xem xét, chưa phải kết luận khách hàng hoặc giao dịch vi phạm.

### 3.2. Yêu cầu thực hành

Tại thời điểm 10:00 ngày 15/12/2026, hãy lập hồ sơ IN-20261215-041 và xác định:

1. Khoản tiền đã ở giai đoạn nhận thông điệp hay đã được quyết toán về ngân hàng?
2. Những điều kiện nào chưa hoàn tất khiến ngân hàng chưa được ghi Có?
3. Những chứng từ/thông tin nào cần yêu cầu khách hàng bổ sung và bộ phận nào phải kết luận?
4. Số tiền nào được theo dõi ở tài khoản nhận đến chờ xử lý và số dư nào của khách hàng chưa thay đổi?
5. Bút toán tại thời điểm Nostro nhận tiền và bút toán khi đủ điều kiện ghi Có là gì?
6. Nếu thông điệp REF-PA-7781 được gửi lại, làm thế nào để tránh tạo khoản nhận và ghi Có trùng?
7. Nếu có thêm một khoản 8.000 USD độc lập từ Pacific Parts Ltd cho cùng tài khoản, cần bằng chứng nào để xử lý thành giao dịch thứ hai?
8. Nếu khách hàng không bổ sung chứng từ hoặc cảnh báo tuân thủ không được giải tỏa, hồ sơ cần đi đến trạng thái nào và xử lý tiền ra sao?

## 4. Mẫu hồ sơ cần lập

Hồ sơ khoản nhận chờ nên có cấu trúc đủ ngắn để vận hành sử dụng nhưng phải truy nguyên được từ thông điệp đến tiền thực nhận và quyết định cuối cùng.

### 4.1. Phiếu tóm tắt hồ sơ

| Trường | Giá trị cần ghi |
|---|---|
| Mã hồ sơ | IN-20261215-041 |
| Mã tham chiếu/UETR | REF-PA-7781 / UETR-EXAMPLE-7781 |
| Người chuyển | Pacific Parts Ltd |
| Ngân hàng gửi/trung gian | East Harbor Bank / Union Clearing Bank |
| Người thụ hưởng | Công ty An Phú Logistics |
| Tài khoản nhận | USD kết thúc 4821 |
| Số tiền chỉ thị/thực nhận | 8.000 USD / 8.000 USD |
| Bằng chứng quyết toán | Nostro USD báo Có 8.000 USD lúc 09:18 ngày 15/12/2026 |
| Mục đích khai báo | Thanh toán hóa đơn AP-2415 |
| Lý do chưa ghi Có | Thiếu hóa đơn/hợp đồng; cảnh báo tương đồng tên đang chờ kết luận tuân thủ |
| Số tiền theo dõi chờ | 8.000 USD |
| Trạng thái | Đã nhận tiền – chờ chứng từ – chờ tuân thủ – chưa ghi Có |
| Người/bộ phận phụ trách | Bộ phận khoản nhận chờ; bộ phận tuân thủ xử lý cảnh báo |
| Điều kiện giải quyết | Nhận và kiểm tra chứng từ; kết luận sàng lọc; phê duyệt ghi Có hoặc quyết định từ chối/hoàn trả |
| Thời hạn | Theo SLA khoản nhận quốc tế và thời hạn bổ sung được ngân hàng thông báo |

### 4.2. Bảng theo dõi điều kiện chưa hoàn tất

| Mã điều kiện | Nội dung | Bằng chứng hiện có | Còn thiếu | Đơn vị xử lý | Trạng thái |
|---|---|---|---|---|---|
| DOC-01 | Chứng minh mục đích thanh toán hóa đơn AP-2415 | Nội dung chỉ thị ghi AP-2415 | Hóa đơn AP-2415 và hợp đồng/đơn đặt hàng liên quan nếu cần | Quan hệ khách hàng/vận hành nhận tiền | Chờ khách hàng bổ sung |
| CMP-01 | Xử lý cảnh báo tương đồng tên | Kết quả sàng lọc có cảnh báo; thông tin quốc gia/định danh chưa trùng khớp | Kết luận của bộ phận tuân thủ dựa trên dữ liệu định danh phù hợp | Bộ phận tuân thủ | Đang rà soát |
| SET-01 | Xác nhận tiền đã về ngân hàng | Sao kê Nostro báo Có 8.000 USD lúc 09:18 | Không còn thiếu theo dữ liệu tình huống; lưu tham chiếu sao kê | Vận hành thanh toán | Đã xác nhận |
| BEN-01 | Xác minh người thụ hưởng và tài khoản | Tên, tài khoản USD và trạng thái tài khoản khớp | Không còn thiếu theo dữ liệu tình huống | Vận hành tài khoản | Đã xác nhận |

Không đóng DOC-01 chỉ vì khách hàng hứa sẽ gửi hóa đơn. Không đóng CMP-01 chỉ vì cảnh báo có vẻ không trùng; phải có kết luận của bộ phận được giao thẩm quyền. SET-01 và BEN-01 đã hoàn tất không làm mất các điều kiện DOC-01 và CMP-01 còn mở.

### 4.3. Nhật ký xử lý

Mỗi lần thay đổi trạng thái cần lưu:

| Trường nhật ký | Nội dung |
|---|---|
| Thời điểm | Ngày giờ và múi giờ của sự kiện |
| Người thực hiện | Nhân viên hoặc bộ phận cập nhật |
| Trạng thái trước/sau | Ví dụ: Chờ chứng từ → Đã nhận chứng từ |
| Nội dung thay đổi | Tài liệu nhận, kết quả kiểm tra, số tiền, tài khoản hoặc quyết định |
| Bằng chứng | Mã tài liệu, tham chiếu sao kê, kết quả sàng lọc, phê duyệt |
| Lý do | Vì sao thay đổi trạng thái hoặc quyết định |
| Hành động tiếp theo | Người/bộ phận phụ trách và thời hạn |

Không ghi đè lịch sử. Nếu một tài liệu bị thay thế hoặc kết luận bị sửa, phải lưu phiên bản trước, phiên bản sau và người phê duyệt thay đổi.

## 5. Tác động đến số dư và bút toán

### 5.1. Khi mới nhận thông điệp nhưng chưa nhận tiền quyết toán

Nếu ngân hàng chỉ nhận thông điệp thanh toán nhưng chưa có bằng chứng tiền đã về Nostro hoặc hệ thống quyết toán, chưa phát sinh tài sản tiền gửi tại ngân hàng đại lý. Khi đó:

- Chưa ghi Có tài khoản khách hàng.
- Chưa ghi nhận số tiền như tiền đã nhận quyết toán.
- Theo dõi yêu cầu ở trạng thái chờ thông điệp/quyết toán theo hệ thống vận hành.
- Tra soát ngân hàng gửi hoặc hệ thống thanh toán nếu quá thời hạn dự kiến.

Không ghi Nợ Nostro hoặc ghi Có tài khoản phải trả khoản nhận chờ chỉ dựa trên thông điệp chưa được quyết toán.

### 5.2. Khi tiền đã về Nostro nhưng chưa đủ điều kiện ghi Có

Trong tình huống, sao kê Nostro xác nhận ngân hàng A nhận 8.000 USD. Ngân hàng có tài sản tiền gửi tại ngân hàng đại lý tăng 8.000 USD, đồng thời có nghĩa vụ xử lý khoản tiền nhận đến chưa phân bổ/ chưa đủ điều kiện ghi Có cho khách hàng.

Bút toán khái quát theo góc nhìn ngân hàng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi tại ngân hàng đại lý (Nostro USD) | Phải trả khoản nhận đến chờ xử lý (USD) | 8.000 USD |

Tài khoản “phải trả khoản nhận đến chờ xử lý” là tài khoản kế toán minh họa; tên và cách phân loại thực tế phải theo hệ thống tài khoản, chính sách kế toán và quy định của ngân hàng. Không dùng tài khoản treo để che giấu giao dịch không rõ chủ sở hữu; mỗi số dư phải liên kết với hồ sơ, người chuyển, người thụ hưởng dự kiến và thời hạn xử lý.

### 5.3. Số dư khách hàng tại thời điểm chờ

Tài khoản USD của Công ty An Phú trước giao dịch có:

| Chỉ tiêu | Trước khi nhận khoản chuyển | Tại 10:00 khi khoản nhận đang chờ |
|---|---:|---:|
| Số dư sổ cái | 12.000 USD | 12.000 USD |
| Khoản giữ | 2.000 USD | 2.000 USD |
| Số dư khả dụng | 10.000 USD | 10.000 USD |
| Khoản nhận đến chờ ghi Có | 0 USD | 8.000 USD (theo dõi riêng, chưa thuộc số dư tài khoản) |

Khoản 8.000 USD đã về Nostro nhưng chưa đủ điều kiện ghi Có không được cộng vào số dư sổ cái hoặc số dư khả dụng của khách hàng. Có thể hiển thị riêng trạng thái “tiền đến đang chờ xử lý” nếu kênh thông tin được phép và diễn giải rõ khách hàng chưa được sử dụng khoản tiền.

### 5.4. Khi hồ sơ đủ điều kiện và ghi Có

Giả sử khách hàng nộp hóa đơn AP-2415, hợp đồng phù hợp được kiểm tra đạt và bộ phận tuân thủ kết luận cảnh báo không phải trường hợp trùng khớp cần giữ. Người có thẩm quyền phê duyệt ghi Có 8.000 USD.

Bút toán:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả khoản nhận đến chờ xử lý (USD) | Nghĩa vụ tiền gửi phải trả khách hàng (USD) | 8.000 USD |

Sau khi ghi Có:

| Chỉ tiêu | Trước ghi Có | Sau ghi Có |
|---|---:|---:|
| Số dư sổ cái khách hàng | 12.000 USD | 20.000 USD |
| Khoản giữ | 2.000 USD | 2.000 USD |
| Số dư khả dụng | 10.000 USD | 18.000 USD |
| Khoản nhận đến chờ xử lý | 8.000 USD | 0 USD |

Khoản giữ 2.000 USD vẫn tồn tại và tiếp tục làm giảm số dư khả dụng. Ghi Có khoản nhận không tự giải tỏa khoản giữ cũ.

### 5.5. Nếu từ chối và hoàn trả

Nếu sau khi xem xét, ngân hàng không thể chấp nhận khoản nhận và có quyết định hoàn trả hợp lệ, tiền được trả lại qua tuyến thích hợp. Khi ngân hàng thực sự ghi Nợ Nostro để hoàn trả 8.000 USD, bút toán khái quát:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả khoản nhận đến chờ xử lý (USD) | Tiền gửi tại ngân hàng đại lý (Nostro USD) | 8.000 USD |

Nếu phí hoàn trả hoặc phí ngân hàng trung gian bị khấu trừ, phải ghi nhận số tiền thực tế và cấu phần phí riêng theo người chịu phí. Không tất toán hồ sơ khi mới gửi yêu cầu hoàn; chỉ đóng khi có bằng chứng tiền đã được trả đi/được ngân hàng gửi nhận theo quy trình và nghĩa vụ khoản nhận chờ đã được xử lý.

## 6. Kiểm tra chứng từ và điều kiện ghi Có

### 6.1. Chứng từ mục đích thanh toán

Với nội dung “thanh toán hóa đơn AP-2415”, ngân hàng cần xác định tài liệu nào là cần thiết theo loại giao dịch và quy định áp dụng. Có thể cần:

- Hóa đơn AP-2415 thể hiện bên bán, bên mua, số tiền, đồng tiền và nội dung hàng hóa/dịch vụ.
- Hợp đồng, đơn đặt hàng hoặc tài liệu chứng minh quan hệ thương mại nếu hóa đơn chưa đủ thông tin.
- Giải trình nếu số tiền, tên người chuyển hoặc nội dung thanh toán khác với chứng từ.
- Tài liệu bổ sung theo yêu cầu của bộ phận nghiệp vụ/tuân thủ.

Đối chiếu các trường quan trọng: người chuyển, người thụ hưởng, số tiền, đồng tiền, mã hóa đơn, ngày chứng từ và mục đích. Nếu hóa đơn ghi số tiền khác 8.000 USD, cần xác định chênh lệch là thanh toán một phần, thanh toán nhiều hóa đơn hay sai thông tin; không tự sửa nội dung chuyển tiền.

### 6.2. Cảnh báo sàng lọc

Cảnh báo tương đồng tên là tín hiệu cần đánh giá, không phải kết luận tự động. Hồ sơ phải lưu:

- Dữ liệu tên được sàng lọc và trường thông tin tạo ra cảnh báo.
- Thông tin định danh, quốc gia, địa chỉ hoặc mã số doanh nghiệp có thể dùng để phân biệt.
- Kết quả so sánh giữa đối tượng bị cảnh báo và bên liên quan trong giao dịch.
- Người/bộ phận có thẩm quyền đánh giá và kết luận.
- Lý do giải tỏa hoặc tiếp tục giữ giao dịch.

Nhân viên vận hành không tự gỡ cảnh báo chỉ vì tên không giống hoàn toàn, cũng không tự kết luận khách hàng bị cấm chỉ vì có tên tương tự. Trong thời gian chờ kết luận, giữ trạng thái theo quy trình và giới hạn việc tiết lộ thông tin nội bộ theo quy định.

### 6.3. Điều kiện tổng hợp để ghi Có

Trước khi phê duyệt ghi Có, phải xác nhận:

1. Có bằng chứng tiền đã được quyết toán về ngân hàng hoặc đã được nhận theo cơ chế thanh toán áp dụng.
2. Người thụ hưởng và tài khoản nhận được xác định chính xác.
3. Tài khoản được phép nhận ghi Có và không có hạn chế ngăn giao dịch.
4. Mục đích, nguồn tiền và chứng từ bắt buộc đã được kiểm tra đạt.
5. Cảnh báo tuân thủ đã có kết luận theo thẩm quyền.
6. Số tiền thực nhận, đồng tiền, phí và ngày giá trị đã được đối chiếu.
7. Chưa có khoản ghi Có nào được hạch toán cho cùng nghĩa vụ thanh toán.
8. Người phê duyệt và bằng chứng quyết định được lưu trong hồ sơ.

Nếu một điều kiện bắt buộc chưa đạt, khoản nhận tiếp tục ở trạng thái chờ hoặc được chuyển sang quyết định từ chối/hoàn trả. Không ghi Có trước rồi yêu cầu bổ sung chứng từ sau nếu quy định và chính sách không cho phép.

## 7. Trạng thái và thời hạn xử lý hồ sơ

Một mô hình trạng thái có thể dùng:

| Trạng thái hồ sơ | Điều kiện vào trạng thái | Hành động tiếp theo |
|---|---|---|
| Mới tiếp nhận | Nhận thông điệp hoặc thông tin khoản tiền đến | Kiểm tra mã tham chiếu và xác định có tiền quyết toán chưa. |
| Chờ quyết toán | Chưa có bằng chứng tiền về ngân hàng | Tra soát ngân hàng gửi/đại lý; không ghi nhận tiền đã nhận. |
| Đã nhận tiền – chờ xác minh | Nostro/hệ thống quyết toán đã xác nhận tiền | Đối chiếu người thụ hưởng, tài khoản, mục đích và tuân thủ. |
| Chờ khách hàng bổ sung | Thiếu chứng từ hoặc giải trình từ khách hàng | Gửi yêu cầu rõ tài liệu, thời hạn và kênh tiếp nhận. |
| Chờ tuân thủ | Cảnh báo hoặc vấn đề thuộc thẩm quyền tuân thủ chưa kết luận | Chuyển bộ phận có thẩm quyền, theo dõi thời hạn. |
| Chờ nhiều điều kiện | Có hơn một điều kiện bắt buộc đang mở | Theo dõi riêng từng điều kiện; không ghi Có khi còn điều kiện chưa đạt. |
| Đủ điều kiện ghi Có | Tất cả điều kiện đã đạt và được phê duyệt | Tạo bút toán ghi Có tài khoản thụ hưởng. |
| Đã ghi Có | Bút toán ghi Có đã hoàn tất | Gửi thông báo theo quy định và đóng hồ sơ. |
| Chờ hoàn trả | Có quyết định từ chối/hoàn trả nhưng tiền chưa rời ngân hàng | Thực hiện hoàn trả và đối soát phí/số tiền. |
| Đã hoàn trả | Có bằng chứng tiền đã được hoàn theo tuyến | Tất toán tài khoản chờ và đóng hồ sơ. |
| Tra soát chưa rõ | Thiếu xác nhận về thông điệp, quyết toán hoặc trạng thái cuối | Giữ nguyên tiền, không ghi Có/hoàn lặp; truy vấn theo mã gốc. |

Mỗi trạng thái cần có thời điểm vào, thời điểm ra, người/bộ phận chịu trách nhiệm và SLA. Khi vượt SLA, hồ sơ phải được cảnh báo và chuyển cấp; không tự chuyển sang “đủ điều kiện ghi Có” chỉ vì đã quá thời gian chờ.

## 8. Thông báo và yêu cầu bổ sung với khách hàng

Thông báo cần nêu rõ ngân hàng đã nhận khoản tiền đến hay mới nhận thông điệp, khoản tiền đã được quyết toán hay chưa, lý do chưa ghi Có trong phạm vi được phép công bố, tài liệu cần bổ sung, kênh gửi, thời hạn và cách tra cứu mã hồ sơ.

Ví dụ nội dung yêu cầu bổ sung cho tình huống:

> Ngân hàng đã nhận khoản chuyển tiền quốc tế 8.000 USD với tham chiếu REF-PA-7781, dự kiến ghi Có vào tài khoản USD kết thúc 4821. Để hoàn tất kiểm tra mục đích thanh toán, đề nghị Công ty An Phú Logistics cung cấp hóa đơn AP-2415 và tài liệu liên quan theo yêu cầu của ngân hàng. Khoản tiền hiện đang được theo dõi chờ xử lý và chưa được ghi Có vào tài khoản. Ngân hàng sẽ tiếp tục xử lý sau khi nhận, kiểm tra chứng từ và hoàn tất các bước rà soát cần thiết.

Thông báo trên không tiết lộ chi tiết cảnh báo sàng lọc hoặc thông tin nội bộ nếu chính sách/pháp luật không cho phép. Không cam kết một ngày ghi Có chắc chắn khi kết quả tuân thủ hoặc ngân hàng trung gian còn chưa rõ.

## 9. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Chỉ nhận thông điệp, chưa có tiền về Nostro | Tra cứu sao kê đại lý/hệ thống quyết toán | Chờ quyết toán; không ghi nhận tiền đã nhận hoặc ghi Có khách hàng. |
| Tiền đã về Nostro nhưng thiếu hóa đơn | Mở hồ sơ khoản nhận chờ, yêu cầu tài liệu | Theo dõi nghĩa vụ khoản nhận chờ; chưa ghi Có. |
| Hóa đơn có số tiền khác chỉ thị | Đối chiếu hợp đồng, thanh toán một phần/nhiều hóa đơn và giải trình | Chỉ tiếp tục khi chênh lệch được làm rõ và có phê duyệt. |
| Tên người thụ hưởng không khớp tài khoản | Xác minh chủ tài khoản và chỉ thị sửa đổi hợp lệ | Không tự đổi tài khoản; chờ xác minh hoặc hoàn trả. |
| Sai/thiếu IBAN hoặc số tài khoản | Tra cứu ngân hàng nhận và yêu cầu ngân hàng gửi làm rõ | Không ghi Có vào tài khoản suy đoán. |
| Cảnh báo tương đồng tên | So sánh dữ liệu định danh và chuyển cấp tuân thủ | Chỉ giải tỏa khi có kết luận đúng thẩm quyền. |
| Tài khoản nhận bị hạn chế ghi Có | Kiểm tra căn cứ và phạm vi hạn chế | Không ghi Có trái quyết định; xử lý theo quy trình khoản nhận chờ. |
| Số tiền Nostro thấp hơn chỉ thị | Đối chiếu phí OUR/SHA/BEN và sao kê từng chặng | Ghi nhận số thực nhận; làm rõ phần thiếu và người chịu phí. |
| Số tiền Nostro cao hơn chỉ thị | Kiểm tra có nhiều lệnh gộp, khoản thừa hoặc ghi nhầm | Không tự ghi Có phần chênh; lập hồ sơ riêng và xác minh. |
| Tiền nhận hai lần nhưng chỉ có một chỉ thị | Đối chiếu sao kê Nostro và tham chiếu gốc | Xác định khoản trùng/tiền thừa; không ghi Có hai lần. |
| Một thông điệp được gửi lại nhiều lần | So sánh UETR, mã ngân hàng gửi, số tiền, người chuyển/nhận và trạng thái quyết toán | Một nghĩa vụ chỉ có một hồ sơ khoản nhận và tối đa một lần ghi Có. |
| Hai khoản chuyển độc lập cùng số tiền và cùng người gửi | Đối chiếu mã tham chiếu, UETR, thời điểm và hai khoản tiền thực nhận | Mở hai hồ sơ nếu chứng minh được hai nghĩa vụ độc lập. |
| Ngân hàng trung gian chưa xác nhận đã chuyển tiếp | Tra soát chặng đang giữ tiền | Giữ trạng thái chờ; không báo người nhận đã có tiền. |
| Khách hàng không bổ sung chứng từ đúng hạn | Kiểm tra thời hạn, điều khoản và quy trình | Chuyển cấp quyết định tiếp tục chờ, từ chối hoặc hoàn trả; không tự giữ vô thời hạn. |
| Quyết định từ chối nhưng tiền chưa hoàn | Theo dõi lệnh hoàn, tài khoản Nostro và ngân hàng gửi | Hồ sơ vẫn ở chờ hoàn trả; chưa tất toán nghĩa vụ. |
| Tiền hoàn về bị khấu trừ phí | Đối chiếu số thực nhận và quy tắc người chịu phí | Ghi nhận phí riêng, giải thích chênh lệch và xử lý số hoàn theo căn cứ. |
| Hệ thống mất phản hồi sau ghi Có | Tra cứu bút toán và mã hồ sơ gốc | Trả trạng thái đã ghi Có; không ghi Có lần hai. |

## 10. Phân biệt thông điệp gửi lại với hai khoản nhận độc lập

Đối với tiền đến, việc ngân hàng nhận cùng một thông điệp nhiều lần có thể tạo cảm giác như có nhiều khoản tiền. Phải phân biệt bản tin được truyền lại với hai nghĩa vụ thanh toán thật sự. Không thể chỉ dựa vào tên người gửi, số tiền hoặc người thụ hưởng để kết luận là trùng, vì hai khoản chuyển hợp lệ có thể có cùng các thông tin này.

### 10.1. Thông điệp gửi lại của cùng khoản chuyển

Giả sử REF-PA-7781/UETR-EXAMPLE-7781 được ngân hàng A nhận lúc 09:15. Do ngân hàng gửi không nhận được phản hồi kỹ thuật, họ truyền lại cùng chỉ thị lúc 09:20. Các trường chính vẫn là Pacific Parts Ltd, Công ty An Phú Logistics, 8.000 USD và cùng nghĩa vụ hóa đơn AP-2415.

Kết quả đúng:

- Liên kết bản tin mới với hồ sơ IN-20261215-041 theo mã tham chiếu và dữ liệu đối chiếu.
- Ghi nhận đây là bản truyền lại, lưu thời điểm và mã thông điệp mới nếu có.
- Không tạo thêm nghĩa vụ phải trả 8.000 USD nếu không có khoản quyết toán thứ hai.
- Không tạo hồ sơ ghi Có thứ hai cho cùng nghĩa vụ.
- Không ghi Có tài khoản khách hàng hai lần.

Nếu mã tham chiếu khác nhưng dữ liệu người gửi, người nhận, số tiền, đồng tiền, ngày giá trị và nội dung trùng khớp, cần đưa vào kiểm tra trùng; không tự động gộp nếu chưa đủ bằng chứng. Nếu UETR giống nhưng thông tin số tiền hoặc người nhận khác, phải xem là xung đột dữ liệu và chuyển xử lý, không tự ghi đè bản gốc.

### 10.2. Hai khoản chuyển độc lập

Giả sử Pacific Parts Ltd gửi hai khoản riêng, mỗi khoản 8.000 USD cho Công ty An Phú Logistics, một khoản thanh toán hóa đơn AP-2415 và một khoản thanh toán hóa đơn AP-2416. Mỗi khoản có chỉ thị, mã tham chiếu/UETR riêng và hai khoản tiền thực tế được ghi Có trên Nostro.

Kết quả đúng:

- Mở hai hồ sơ khoản nhận riêng, mỗi hồ sơ liên kết một chỉ thị và một khoản quyết toán.
- Kiểm tra chứng từ mục đích của từng khoản riêng.
- Nếu cả hai đủ điều kiện, ghi Có tổng cộng 16.000 USD nhưng bằng hai bút toán có tham chiếu riêng hoặc hai bộ dòng được liên kết riêng.
- Nếu một khoản đủ điều kiện còn khoản kia thiếu chứng từ, chỉ ghi Có khoản đã đủ điều kiện; khoản còn lại tiếp tục chờ.

Không gộp hai khoản độc lập thành một hồ sơ duy nhất khiến mất khả năng đối chiếu hóa đơn và từng khoản tiền. Ngược lại, không tạo hai hồ sơ nghĩa vụ chỉ vì một thông điệp gốc được truyền lại.

### 10.3. So sánh và dấu hiệu đối chiếu

| Dấu hiệu | Thông điệp gửi lại cùng khoản | Hai khoản nhận độc lập |
|---|---|---|
| Mã tham chiếu/UETR | Thường giữ nguyên mã gốc; có thể có mã bản tin truyền lại | Có mã giao dịch riêng cho từng nghĩa vụ |
| Chỉ thị thanh toán | Một chỉ thị gốc | Hai chỉ thị riêng |
| Bằng chứng Nostro | Một khoản quyết toán cho cùng nghĩa vụ | Hai khoản quyết toán riêng hoặc hai cấu phần được xác minh độc lập |
| Chứng từ mục đích | Cùng một nghĩa vụ/hóa đơn | Có thể là hai hóa đơn hoặc hai nghĩa vụ riêng |
| Hồ sơ nội bộ | Một hồ sơ, lưu lịch sử bản tin gửi lại | Hai hồ sơ liên kết từng khoản nhận |
| Ghi Có khách hàng | Tối đa một lần cho cùng nghĩa vụ | Một lần cho mỗi khoản độc lập đủ điều kiện |

Nếu ngân hàng thấy hai khoản Có Nostro nhưng chỉ một chỉ thị, không tự ghi Có cả hai. Cần xác định khoản thứ hai là khoản thanh toán độc lập chưa có thông điệp, khoản gửi trùng hay khoản tiền chuyển nhầm; giữ phần chưa xác định ở trạng thái chờ và tra soát ngân hàng gửi.

## 11. Tải cao, độ trễ và tính đúng của số dư

Khi nhiều khoản nhận đến cùng lúc, ngân hàng phải theo dõi riêng thông điệp, tiền quyết toán, hồ sơ chứng từ và trạng thái ghi Có. Tải cao có thể làm tăng thời gian sàng lọc hoặc xử lý chứng từ; không được ghi Có sớm chỉ để rút ngắn thời gian chờ, cũng không được tạo hồ sơ/bút toán lặp khi thông điệp được gửi lại.

### 11.1. Độ trễ theo từng giai đoạn

- Xác định SLA cho nhận thông điệp, đối chiếu Nostro, mở hồ sơ, yêu cầu chứng từ, xử lý tuân thủ, phê duyệt và ghi Có.
- Theo dõi P95/P99 riêng cho khoản nhận tự động đủ điều kiện và khoản nhận cần kiểm tra thủ công.
- Đo thời gian từ lúc tiền về Nostro đến lúc ghi Có hoặc quyết định hoàn trả; không chỉ đo thời gian nhận thông điệp.
- Theo dõi tuổi hồ sơ chờ chứng từ, chờ tuân thủ, chờ xác nhận quyết toán và chờ hoàn trả.
- Cảnh báo hồ sơ gần/quá SLA, có người phụ trách và cấp xử lý tiếp theo.
- Không bỏ qua kiểm tra tuân thủ, đối chiếu người nhận hoặc chứng từ vì hàng đợi tăng cao.

Ngưỡng thời gian cụ thể phải theo SLA và loại giao dịch. Khoản nhận nội địa, kiều hối, chuyển tiền thương mại và giao dịch có cảnh báo tuân thủ không nhất thiết có cùng thời hạn.

### 11.2. Tính đúng số dư và bút toán

Trong xử lý đồng thời, cần bảo đảm:

- Chỉ thông điệp chưa có tiền quyết toán không làm tăng số dư Nostro hoặc số dư khách hàng.
- Tiền đã về Nostro nhưng chưa đủ điều kiện ghi Có được theo dõi đúng tài khoản chờ theo chính sách.
- Một nghĩa vụ thanh toán chỉ tạo một khoản phải trả chờ và tối đa một lần ghi Có khách hàng.
- Hai khoản nhận độc lập được đối chiếu bằng hai chỉ thị và hai khoản tiền thực nhận; mỗi khoản được ghi Có một lần nếu đủ điều kiện.
- Số dư khách hàng chỉ tăng khi bút toán ghi Có hoàn tất.
- Khoản giữ/phong tỏa hiện hữu tiếp tục được tính khi xác định số dư khả dụng sau ghi Có.
- Khi hoàn trả, tài khoản chờ chỉ được tất toán theo số tiền thực tế đã hoàn và phí được phân loại riêng.
- Mọi bút toán có tham chiếu đến hồ sơ, thông điệp và bằng chứng quyết toán.

### 11.3. Giao dịch chưa rõ kết quả

Nếu thông điệp đã đến nhưng chưa xác định tiền có về Nostro hay không, tra soát ngân hàng gửi/đại lý và giữ trạng thái chờ quyết toán. Nếu tiền đã về Nostro nhưng chưa rõ có thông điệp tương ứng, lập hồ sơ khoản tiền chưa phân bổ và xác minh nguồn; không tự gán cho một tài khoản dựa trên tên gần giống.

Nếu ngân hàng đã gửi lệnh ghi Có nhưng phản hồi hệ thống bị mất, tra cứu mã hồ sơ, bút toán và số dư khách hàng. Nếu bút toán đã thành công, trả trạng thái gốc; nếu chưa, tiếp tục xử lý theo cùng hồ sơ. Không gửi lại bằng mã mới trước khi xác định kết quả.

### 11.4. Đối soát cuối ngày

Đối soát cần so sánh tối thiểu:

1. Danh sách thông điệp nhận đến và mã tham chiếu/UETR.
2. Sao kê Nostro và các khoản quyết toán thực tế.
3. Hồ sơ khoản nhận chờ, số tiền, đồng tiền và lý do chưa ghi Có.
4. Bút toán tài khoản phải trả khoản nhận chờ.
5. Bút toán ghi Có tài khoản khách hàng hoặc bút toán hoàn trả.
6. Trạng thái tài khoản, khoản giữ/phong tỏa và số dư sổ cái/khả dụng.
7. Phí, chênh lệch tỷ giá và các khoản bị khấu trừ tại ngân hàng trung gian.

Các sai lệch thường gặp: có tiền về Nostro nhưng không có hồ sơ; có thông điệp nhưng không có tiền quyết toán; một khoản nhận tạo hai hồ sơ; đã ghi Có khách hàng nhưng khoản phải trả chờ chưa được tất toán; hoàn trả đã gửi nhưng tiền chưa rời Nostro; hoặc số dư khả dụng cộng cả khoản nhận chưa ghi Có.

Mỗi sai lệch phải có mã hồ sơ, mã tham chiếu, ngân hàng liên quan, số tiền, đồng tiền, thời điểm, trạng thái, người phụ trách và thời hạn xử lý. Không tạo bút toán điều chỉnh để ép số liệu khớp trước khi xác minh tiền thực tế và nghĩa vụ thanh toán.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dùng để kiểm tra việc lập hồ sơ cho khoản nhận đến chưa đủ điều kiện ghi Có. Tên tài khoản kế toán, thời hạn bổ sung, phí và điều kiện từ chối/hoàn trả phải theo quy định và chính sách ngân hàng thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| IN-01 | Chỉ nhận thông điệp, chưa có xác nhận quyết toán | Tạo hồ sơ chờ quyết toán; không ghi nhận tiền đã nhận hoặc ghi Có khách hàng. |
| IN-02 | Nostro báo Có 8.000 USD nhưng thiếu hóa đơn | Ghi nhận tiền vào tài khoản phải trả khoản nhận chờ theo chính sách; tài khoản khách hàng chưa đổi. |
| IN-03 | Khoản nhận có cảnh báo tương đồng tên chưa kết luận | Chuyển tuân thủ; không tự giải tỏa hoặc kết luận vi phạm. |
| IN-04 | Tài khoản thụ hưởng hoạt động và tên khớp nhưng thiếu chứng từ mục đích | Vẫn giữ chờ nếu chứng từ là điều kiện bắt buộc. |
| IN-05 | Tài khoản thụ hưởng bị hạn chế ghi Có | Không ghi Có trái phạm vi hạn chế; chuyển xử lý theo căn cứ. |
| IN-06 | Số tiền Nostro bằng số tiền chỉ thị 8.000 USD, phí thu riêng | Theo dõi đủ 8.000 USD chờ; không trừ phí giả định khỏi tiền gốc. |
| IN-07 | Số tiền Nostro thấp hơn chỉ thị | Ghi nhận số thực nhận; xác minh phí/chênh lệch trước khi quyết định ghi Có. |
| IN-08 | Số tiền Nostro cao hơn chỉ thị | Không ghi Có phần chênh khi chưa xác định; lập khoản chờ/tra soát riêng. |
| IN-09 | Hồ sơ DOC-01 và CMP-01 cùng mở | Chỉ chuyển đủ điều kiện ghi Có khi cả hai điều kiện bắt buộc đã đóng đạt. |
| IN-10 | Khách hàng gửi hóa đơn nhưng tài liệu chưa được kiểm tra | Trạng thái vẫn là chờ kiểm tra chứng từ; chưa coi là đủ điều kiện. |
| IN-11 | Hóa đơn và hợp đồng được kiểm tra đạt, tuân thủ đã giải tỏa | Có thể phê duyệt ghi Có theo thẩm quyền; lưu bằng chứng và thời điểm. |
| IN-12 | Ghi Có 8.000 USD sau khi hồ sơ đạt | Nợ khoản nhận chờ 8.000 USD, Có nghĩa vụ tiền gửi khách hàng 8.000 USD; khoản chờ về 0. |
| IN-13 | Tài khoản khách hàng trước giao dịch có 12.000 USD, giữ 2.000 USD | Trong lúc chờ: sổ cái 12.000, khả dụng 10.000; không cộng 8.000 USD chờ. |
| IN-14 | Sau khi ghi Có 8.000 USD, khoản giữ 2.000 USD vẫn tồn tại | Sổ cái 20.000 USD, khả dụng 18.000 USD. |
| IN-15 | Có quyết định từ chối và hoàn trả 8.000 USD | Chỉ tất toán khoản chờ khi có bằng chứng hoàn; bút toán Nợ khoản chờ/Có Nostro theo số thực trả. |
| IN-16 | Phí hoàn trả bị khấu trừ | Tách số tiền thực hoàn và phí; xác định người chịu phí theo căn cứ. |
| IN-17 | Cùng thông điệp REF-PA-7781 được gửi lại | Liên kết vào hồ sơ gốc; không tạo khoản phải trả hoặc ghi Có lần hai. |
| IN-18 | Hai khoản chuyển độc lập 8.000 USD cho hai hóa đơn khác nhau | Mở hai hồ sơ, đối chiếu hai khoản quyết toán và chứng từ riêng; có thể ghi Có riêng khi đủ điều kiện. |
| IN-19 | Hai khoản Có Nostro nhưng chỉ có một chỉ thị | Giữ phần chưa xác định, tra soát; không tự ghi Có khoản thứ hai. |
| IN-20 | Một thông điệp có UETR giống nhưng số tiền/người nhận khác | Phát hiện xung đột; không ghi đè hoặc tự động xử lý như retry hợp lệ. |
| IN-21 | Tiền về Nostro nhưng không tìm thấy thông điệp | Mở hồ sơ khoản tiền chưa phân bổ, xác minh ngân hàng gửi và người thụ hưởng. |
| IN-22 | Hệ thống mất phản hồi sau bút toán ghi Có | Tra cứu mã hồ sơ và bút toán; nếu đã ghi Có thì trả trạng thái gốc, không ghi Có lại. |
| IN-23 | Tải cao với nhiều khoản nhận đến | Theo dõi P95/P99 theo từng giai đoạn; không bỏ sót hồ sơ, ghi Có trùng hoặc sai số dư. |
| IN-24 | Hồ sơ vượt SLA chờ chứng từ/tuân thủ | Cảnh báo và chuyển cấp; không tự chuyển sang đủ điều kiện ghi Có. |
| IN-25 | Đối soát cuối ngày có tiền về Nostro nhưng không có bút toán khoản chờ | Tạo sai lệch có người phụ trách và thời hạn; xác minh trước khi hạch toán điều chỉnh. |
| IN-26 | Khoản nhận đã ghi Có nhưng vẫn còn số dư khoản phải trả chờ | Phát hiện sai lệch; đối chiếu mã hồ sơ và tất toán bằng bút toán có căn cứ. |
| IN-27 | Khoản nhận bị hoàn nhưng khách hàng vẫn được cộng số dư | Xác định bút toán ghi Có/hoàn và điều chỉnh theo căn cứ; không xóa lịch sử. |
| IN-28 | Nhiều khoản nhận cùng khách hàng, cùng số tiền và cùng ngày | Phân biệt theo chỉ thị, UETR, khoản quyết toán và mục đích; không gộp hoặc tách chỉ dựa trên số tiền. |

## 13. Tự đối chiếu tình huống IN-20261215-041

Với dữ liệu tại 10:00 ngày 15/12/2026:

1. Ngân hàng đã nhận thông điệp lúc 09:15 và đã nhận tiền quyết toán 8.000 USD vào Nostro lúc 09:18.
2. Tài khoản thụ hưởng khớp tên, đang hoạt động và được phép nhận USD.
3. Hồ sơ chưa đủ điều kiện ghi Có vì thiếu hóa đơn AP-2415/tài liệu mục đích và cảnh báo tương đồng tên chưa có kết luận tuân thủ.
4. Mở hồ sơ IN-20261215-041, trạng thái “đã nhận tiền – chờ chứng từ – chờ tuân thủ – chưa ghi Có”.
5. Ghi nhận Nợ Nostro USD 8.000 và Có phải trả khoản nhận đến chờ xử lý 8.000 USD theo chính sách kế toán.
6. Số dư khách hàng vẫn là 12.000 USD; khoản giữ 2.000 USD; khả dụng 10.000 USD. Khoản nhận chờ 8.000 USD theo dõi ngoài số dư tài khoản khách hàng.
7. Khi chứng từ được kiểm tra đạt và tuân thủ giải tỏa, ghi Nợ khoản nhận chờ 8.000 USD, Có nghĩa vụ tiền gửi khách hàng 8.000 USD. Số dư sổ cái thành 20.000 USD, khả dụng 18.000 USD.
8. Nếu bị từ chối và hoàn trả, theo dõi tiền cho đến khi thực sự hoàn qua Nostro; không ghi Có khách hàng rồi mới tìm cách thu hồi nếu chưa có căn cứ.
9. Nếu cùng thông điệp được gửi lại, liên kết vào hồ sơ gốc; nếu có một khoản 8.000 USD độc lập khác, phải có chỉ thị và bằng chứng quyết toán riêng trước khi mở hồ sơ thứ hai.

Nếu kết quả khác, kiểm tra lại mốc nhận tiền, bằng chứng Nostro, trạng thái chứng từ, kết luận tuân thủ và thời điểm bút toán. Không đưa khoản nhận chờ vào số dư khả dụng chỉ vì tiền đã về tài khoản Nostro của ngân hàng.

## 14. Checklist đóng hồ sơ

Trước khi đóng hồ sơ khoản nhận đến, người xử lý cần xác nhận:

- [ ] Đã xác định rõ nhận thông điệp hay đã nhận tiền quyết toán.
- [ ] Đã lưu mã tham chiếu gốc, UETR/mã xuyên suốt và tham chiếu sao kê Nostro.
- [ ] Đã xác minh người chuyển, ngân hàng gửi, ngân hàng trung gian và người thụ hưởng.
- [ ] Đã đối chiếu số tiền chỉ thị với số tiền thực nhận và phí từng chặng.
- [ ] Đã xác định đầy đủ lý do chưa ghi Có và điều kiện cần hoàn tất.
- [ ] Đã nhận, kiểm tra và lưu chứng từ mục đích/nguồn tiền theo yêu cầu.
- [ ] Đã có kết luận tuân thủ từ đúng cấp có thẩm quyền nếu phát sinh cảnh báo.
- [ ] Đã xác nhận tài khoản thụ hưởng được phép nhận ghi Có.
- [ ] Đã kiểm tra không có hồ sơ hoặc bút toán ghi Có trùng cho cùng nghĩa vụ.
- [ ] Đã xác định quyết định cuối cùng: ghi Có, tiếp tục chờ, từ chối hay hoàn trả.
- [ ] Đã ghi bút toán đúng tài khoản chờ, Nostro và nghĩa vụ tiền gửi khách hàng.
- [ ] Đã đối chiếu số dư sổ cái, số dư khả dụng và khoản giữ/phong tỏa sau xử lý.
- [ ] Đã lưu người phê duyệt, thời điểm, bằng chứng và nhật ký trạng thái.
- [ ] Nếu hoàn trả, đã có bằng chứng tiền thực tế rời ngân hàng/được ngân hàng gửi nhận theo quy trình.
- [ ] Đã đóng mọi sai lệch hoặc giao việc còn tồn với người phụ trách và hạn xử lý rõ ràng.

Hồ sơ chỉ được đóng khi khoản nhận có kết quả cuối cùng được chứng minh bằng thông điệp, tiền quyết toán, chứng từ, quyết định và bút toán nhất quán. Nếu chưa rõ tiền đang ở ngân hàng nào hoặc chưa xác định được một khoản ghi Có có phải là giao dịch độc lập hay bản gửi lại, tiếp tục giữ trạng thái tra soát; không ghi Có trùng, không hoàn tiền suy đoán và không đưa khoản chưa đủ điều kiện vào số dư khách hàng.
