# Hủy lệnh khi chưa ghi Có và xử lý sau khi đã ghi Có

Trong chuyển tiền nội bộ, khả năng hủy phụ thuộc vào trạng thái thực tế của lệnh và bút toán trên tài khoản nguồn, tài khoản thụ hưởng. Trước khi tài khoản thụ hưởng được ghi Có, ngân hàng có thể dừng lệnh theo điều kiện sản phẩm, giải phóng khoản giữ hoặc hoàn lại khoản đã ghi Nợ vào tài khoản nguồn. Sau khi tài khoản thụ hưởng đã được ghi Có, yêu cầu của người chuyển không tự động xóa giao dịch hoặc lấy lại tiền. Khi đó ngân hàng phải xử lý theo cơ chế thu hồi, đảo hoặc hoàn trả có căn cứ, thẩm quyền và dấu vết riêng.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Chuyển tiền nội bộ**. Nội dung tập trung vào thời điểm có thể hủy, trạng thái ghi Nợ/ghi Có, bút toán bù trừ, quyền yêu cầu và phê duyệt hủy, xử lý sau khi người thụ hưởng đã nhận tiền, ngoại lệ và đối soát. Các ví dụ dùng hai tài khoản tại cùng ngân hàng; cách hạch toán chi tiết phụ thuộc kiến trúc sổ cái và chính sách kế toán của từng ngân hàng.

## 1. Phân biệt hủy lệnh, dừng xử lý, đảo giao dịch và hoàn trả

Các thuật ngữ này không thể dùng thay thế cho nhau. Chúng mô tả các thời điểm và tác động nghiệp vụ khác nhau.

| Hành động | Thời điểm thường áp dụng | Ý nghĩa | Tác động số dư |
|---|---|---|---|
| Hủy lệnh | Lệnh chưa được thực hiện đến trạng thái không thể dừng theo quy tắc | Chấm dứt yêu cầu chuyển tiền trước khi tài khoản thụ hưởng được ghi Có | Không ghi Nợ nếu chưa ghi Nợ; nếu đã giữ tiền thì giải phóng; nếu đã ghi Nợ nguồn thì cần bút toán hoàn lại |
| Dừng/chặn xử lý | Lệnh đang được xử lý nhưng chưa hoàn tất | Ngăn lệnh đi tiếp để chờ kiểm tra hoặc quyết định | Có thể giữ nguyên khoản giữ/ghi Nợ trong thời gian tra soát; chưa được tự động coi là đã hủy |
| Đảo giao dịch | Giao dịch đã ghi sổ nhưng có căn cứ phải đảo, ví dụ lỗi hạch toán hoặc ghi nhận sai | Ghi nhận bút toán đối ứng liên kết với giao dịch gốc | Tạo biến động mới ở tài khoản nguồn/thụ hưởng theo quy tắc; không xóa lịch sử bút toán cũ |
| Thu hồi tiền | Tiền đã được ghi Có cho người thụ hưởng và ngân hàng tìm cách lấy lại theo căn cứ phù hợp | Yêu cầu hoàn lại tiền, có thể cần sự đồng ý của người nhận hoặc căn cứ pháp lý/quy định | Chỉ ghi Nợ tài khoản thụ hưởng khi có quyền và điều kiện; tiền thu hồi được ghi Có lại nguồn hoặc xử lý theo quy trình |
| Hoàn trả | Người thụ hưởng hoặc ngân hàng trả lại khoản tiền đã nhận theo quy tắc | Tạo giao dịch trả lại tiền, thường có tham chiếu giao dịch ban đầu | Ghi Nợ bên trả và ghi Có bên nhận theo giao dịch hoàn trả; có thể là giao dịch mới |

Một lệnh chuyển tiền có thể đã được khách hàng yêu cầu hủy nhưng vẫn đang ở trạng thái chờ xử lý. Trạng thái “đã tiếp nhận yêu cầu hủy” chỉ chứng minh ngân hàng đã nhận yêu cầu, không chứng minh lệnh chuyển đã bị hủy. Tương tự, trạng thái “đã gửi yêu cầu thu hồi” không chứng minh tiền đã được lấy lại.

**Mốc quyết định quan trọng là thời điểm tài khoản thụ hưởng được ghi Có**, không phải thời điểm người chuyển bấm nút, thời điểm ngân hàng gửi thông báo hay thời điểm người nhận nhìn thấy thông báo. Nếu bút toán ghi Có đã có hiệu lực trên sổ cái, giao dịch đã qua mốc ghi Có dù kênh gửi thông báo bị chậm.

## 2. Vòng đời lệnh chuyển tiền nội bộ

Tên trạng thái có thể khác nhau giữa các ngân hàng, nhưng cần phân biệt rõ trạng thái yêu cầu, trạng thái phê duyệt, trạng thái giữ tiền và trạng thái bút toán.

| Trạng thái nghiệp vụ | Ý nghĩa | Điều có thể làm với lệnh |
|---|---|---|
| Nháp | Người dùng đang nhập dữ liệu, chưa gửi | Sửa hoặc xóa theo quyền người lập |
| Đã tiếp nhận | Ngân hàng nhận được yêu cầu | Kiểm tra hợp lệ; chưa khẳng định đã giữ hoặc ghi Nợ |
| Chờ xác thực/phê duyệt | Cần hoàn tất xác thực hoặc cấp duyệt | Hủy theo quyền và điều kiện của sản phẩm |
| Đã phê duyệt | Lệnh đủ cấp duyệt để chuyển bước tiếp theo | Có thể còn chờ dành tiền hoặc thực hiện |
| Đã giữ tiền | Số tiền được dành khỏi số dư khả dụng | Có thể hủy nếu chưa qua mốc không thể dừng; phải giải phóng khoản giữ |
| Đã ghi Nợ nguồn | Tài khoản nguồn đã giảm trên sổ cái | Cần xác định khoản đối ứng đang ở tài khoản trung gian/đang chờ ghi Có; hủy phải có bút toán bù trừ nếu chưa ghi Có đích |
| Đang ghi Có thụ hưởng | Lệnh đã đến bước ghi Có hoặc đang chờ xác nhận kết quả | Không kết luận hủy thành công nếu chưa kiểm tra bút toán thụ hưởng |
| Đã ghi Có thụ hưởng | Tài khoản nhận đã tăng số dư sổ cái | Không còn là hủy trước ghi Có; xử lý thu hồi/đảo/hoàn trả |
| Hoàn tất | Các điều kiện cuối cùng của chuyển tiền nội bộ đã hoàn thành | Tra soát hoặc xử lý giao dịch sau ghi Có theo căn cứ |
| Đang hủy | Yêu cầu hủy đã được chấp nhận xử lý nhưng chưa hoàn tất | Theo dõi giải phóng giữ tiền/hoàn lại nguồn và xác nhận trạng thái cuối |
| Đã hủy | Lệnh đã chấm dứt; tác động tài chính được xử lý đầy đủ | Không tiếp tục ghi Có người thụ hưởng |
| Chờ thu hồi/đảo | Giao dịch đã ghi Có, đang xử lý thu hồi hoặc đảo | Theo dõi căn cứ, số tiền thu hồi và bút toán bù trừ |
| Đã thu hồi/đảo một phần | Chỉ một phần tiền đã được thu hồi hoặc đảo | Phần còn lại tiếp tục theo dõi, không coi toàn bộ giao dịch đã hoàn tất |
| Chưa rõ kết quả | Chưa xác định được lệnh đã ghi Có, đã hủy hay còn xử lý | Tra cứu mã lệnh, sổ cái và nhật ký trước khi gửi lại hoặc hủy lần nữa |

### Trạng thái lệnh không thay thế trạng thái tài khoản

Tài khoản nguồn có thể đã bị giữ tiền trong khi số dư sổ cái chưa thay đổi. Tài khoản thụ hưởng có thể vẫn chưa được ghi Có. Khi đó số dư khả dụng của nguồn giảm, nhưng số dư sổ cái của cả hai tài khoản có thể chưa thay đổi.

Khi nguồn đã ghi Nợ và tiền đang nằm ở tài khoản trung gian/chờ ghi Có, số dư sổ cái nguồn đã giảm. Nếu hủy được trước khi ghi Có thụ hưởng, ngân hàng phải ghi nhận bút toán hoàn lại nguồn hoặc bút toán đối ứng phù hợp. Không chỉ đổi trạng thái lệnh sang “đã hủy” rồi bỏ khoản tiền đang nằm ở tài khoản trung gian.

## 3. Xác định thời điểm lệnh còn có thể hủy

Một yêu cầu hủy có thể được chấp nhận khi ngân hàng vẫn kiểm soát được việc thực hiện và chưa ghi Có tài khoản thụ hưởng. Tuy nhiên, điều kiện cụ thể phụ thuộc sản phẩm, kênh, loại tài khoản, thời điểm xử lý và thỏa thuận với khách hàng.

### Các tình huống trước khi ghi Có

| Tình huống | Trạng thái tiền | Khả năng hủy | Việc phải hoàn tất |
|---|---|---|---|
| Lệnh còn nháp | Chưa giữ, chưa ghi Nợ | Có, theo quyền người lập | Xóa/hủy nháp; không tạo bút toán |
| Lệnh đã gửi nhưng chưa giữ tiền | Chưa thay đổi số dư | Có nếu lệnh chưa qua bước thực hiện | Đánh dấu hủy, ngăn lệnh tiếp tục |
| Lệnh đã giữ tiền, chưa ghi Nợ | Số dư khả dụng nguồn giảm | Có nếu còn trong cửa sổ hủy | Hủy lệnh và giải phóng đúng khoản giữ |
| Nguồn đã ghi Nợ, đích chưa ghi Có | Số dư sổ cái nguồn giảm; tiền có thể đang ở tài khoản trung gian | Có thể hủy nếu ngân hàng xác nhận chưa ghi Có đích và có quyền dừng | Ghi bút toán bù trừ hoàn lại nguồn, xử lý phí và giải phóng phần giữ còn lại |
| Đích đang xử lý ghi Có, kết quả chưa rõ | Có thể đã ghi Có nhưng phản hồi chưa về | Chưa thể xác nhận hủy | Tra cứu sổ cái đích và trạng thái giao dịch trước khi quyết định |
| Đích đã ghi Có | Số dư sổ cái người nhận đã tăng | Không còn là hủy trước ghi Có | Chuyển sang quy trình thu hồi/đảo/hoàn trả |

### Điều kiện cần kiểm tra trước khi xác nhận hủy

1. Mã lệnh gốc, tài khoản nguồn, tài khoản thụ hưởng và số tiền.
2. Người yêu cầu hủy có quyền trên tài khoản nguồn và có quyền hủy lệnh đó không.
3. Lệnh đã qua các cấp phê duyệt nào; có yêu cầu maker-checker cho thao tác hủy không.
4. Trạng thái giữ tiền và bút toán ghi Nợ nguồn.
5. Trạng thái ghi Có tài khoản thụ hưởng trên sổ cái.
6. Lệnh có đang được xử lý trong một phiên/batch khác hay không.
7. Lệnh có bị khóa do kiểm soát gian lận, tuân thủ, tranh chấp hoặc phong tỏa không.
8. Phí đã phát sinh chưa và điều khoản có cho phép hoàn phí khi hủy không.
9. Nếu hủy một phần hoặc một lệnh có nhiều khoản phân bổ, phần nào đã thực hiện và phần nào còn có thể dừng.

Không dựa riêng vào màn hình kênh để xác định chưa ghi Có. Phải kiểm tra sổ cái tài khoản thụ hưởng hoặc nguồn dữ liệu ghi sổ có thẩm quyền. Nếu trạng thái chưa rõ, giữ lệnh trong trạng thái chờ tra soát; không xác nhận hủy thành công khi chưa biết kết quả ghi Có.

## 4. Hủy trước khi ghi Nợ nguồn

Nếu lệnh chưa làm giảm số dư sổ cái nguồn, việc hủy thường chỉ cần chấm dứt yêu cầu và giải phóng khoản giữ nếu có.

### Trường hợp chưa có khoản giữ

Khách hàng tạo lệnh chuyển 12.000.000 VND từ tài khoản A sang tài khoản B. Lệnh đang chờ phê duyệt và chưa giữ tiền:

- Số dư sổ cái A không thay đổi.
- Số dư khả dụng A không thay đổi do lệnh.
- Tài khoản B chưa được ghi Có.
- Khi lệnh được hủy hợp lệ, hệ thống đóng lệnh và không phát sinh bút toán tiền gốc.

Không tạo bút toán ghi Có hoàn lại cho nguồn vì chưa có bút toán ghi Nợ trước đó.

### Trường hợp đã giữ tiền

Giả sử tài khoản A có:

| Chỉ tiêu | Trước khi lập lệnh | Sau khi giữ 12.000.000 VND |
|---|---:|---:|
| Số dư sổ cái | 50.000.000 VND | 50.000.000 VND |
| Khoản giữ của lệnh | 0 VND | 12.000.000 VND |
| Số dư khả dụng | 50.000.000 VND | 38.000.000 VND |

Nếu khách hàng hủy đúng điều kiện và tài khoản B chưa được ghi Có:

| Chỉ tiêu | Sau khi hủy và giải phóng giữ |
|---|---:|
| Số dư sổ cái A | 50.000.000 VND |
| Khoản giữ của lệnh | 0 VND |
| Số dư khả dụng A | 50.000.000 VND |
| Số dư B | Không thay đổi |

Giải phóng khoản giữ là thay đổi trạng thái số tiền dành trước, không phải ghi Có vào sổ cái nguồn. Nếu hệ thống vừa giải phóng khoản giữ vừa tạo thêm bút toán ghi Có 12 triệu trong khi chưa từng ghi Nợ nguồn, số dư sẽ tăng sai.

### Phí khi hủy trước ghi Nợ

Phí có thể chỉ thu khi chuyển tiền thành công, thu ngay khi tiếp nhận hoặc có phí dịch vụ riêng theo điều khoản. Cần xác định:

- Phí đã thực sự ghi Nợ hay mới chỉ được tính dự kiến.
- Phí có được thu khi lệnh bị hủy không.
- Nếu đã thu, có được hoàn lại toàn bộ/một phần không.
- Phí hoàn có cần phê duyệt riêng hay không.
- Bút toán hoàn phí có liên kết với mã lệnh và chứng từ gốc không.

Không giả định mọi giao dịch bị hủy đều được hoàn phí, cũng không giữ phí nếu biểu phí và điều khoản yêu cầu hoàn. Phí phải được xử lý riêng với tiền gốc chuyển.

## 5. Hủy sau khi nguồn đã ghi Nợ nhưng trước khi đích ghi Có

Đây là tình huống cần kiểm soát chặt vì số dư sổ cái nguồn đã giảm nhưng tài khoản thụ hưởng chưa nhận tiền. Tiền có thể đang được phản ánh ở tài khoản trung gian, tài khoản thanh toán nội bộ hoặc trạng thái chờ ghi Có tùy cách tổ chức sổ.

### Ví dụ bút toán khi ghi Nợ nguồn trước

Giả sử khách hàng chuyển 12.000.000 VND từ tài khoản A sang B. Hệ thống ghi Nợ A và chuyển nghĩa vụ sang tài khoản trung gian trước khi ghi Có B:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-01 | Tiền gửi khách hàng A | 12.000.000 |  |
| JRN-01 | Chuyển tiền nội bộ chờ ghi Có |  | 12.000.000 |

Sau bút toán:

- Số dư tiền gửi A giảm 12.000.000 VND.
- Khoản phải chuyển/clearing nội bộ tăng 12.000.000 VND.
- Số dư B chưa thay đổi.
- Giao dịch chưa hoàn tất vì nghĩa vụ ghi Có B chưa được thực hiện.

Nếu lệnh được hủy hợp lệ trước khi B ghi Có, ngân hàng có thể ghi bút toán bù trừ:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-02 | Chuyển tiền nội bộ chờ ghi Có | 12.000.000 |  |
| JRN-02 | Tiền gửi khách hàng A |  | 12.000.000 |

Kết quả:

- Số dư A được hoàn lại 12.000.000 VND.
- Tài khoản trung gian giảm đúng số tiền của lệnh đã hủy.
- B không phát sinh ghi Có.
- JRN-02 liên kết với JRN-01 và mã lệnh gốc.

Đây là bút toán minh họa cho mô hình ghi Nợ nguồn trước. Nếu ngân hàng dùng bút toán chuyển nội bộ đồng thời, tài khoản trung gian có thể không xuất hiện trong sổ chi tiết khách hàng; vẫn phải bảo đảm kết quả kinh tế tương đương và có dấu vết đối soát.

### Điều kiện trước khi hoàn lại nguồn

- Xác nhận B chưa được ghi Có, kể cả khi phản hồi trên kênh đang chậm.
- Xác nhận tiền chưa được chuyển sang một bước xử lý không thể dừng.
- Xác nhận khoản tiền đang chờ nằm đúng trong giao dịch gốc, không bị giao dịch khác sử dụng.
- Kiểm tra lệnh hủy được yêu cầu bởi người có quyền và đủ cấp duyệt.
- Kiểm tra số tiền đã ghi Nợ, phí đã thu và khoản giữ còn hiệu lực.
- Đảm bảo bút toán hoàn lại không tạo số dư vượt hoặc hoàn hai lần.

Nếu sổ cái B không thể truy vấn hoặc dữ liệu giữa các thành phần chưa đồng bộ, không ghi Có lại nguồn chỉ dựa trên timeout. Cần tra soát trạng thái giao dịch gốc và giữ trạng thái chưa rõ cho đến khi có bằng chứng.

## 6. Khi tài khoản thụ hưởng đã được ghi Có

Khi tài khoản B đã được ghi Có, tiền đã trở thành số dư của người thụ hưởng theo quan hệ tài khoản và quy tắc sản phẩm. Người chuyển không thể đơn phương hủy giao dịch để ngân hàng tự động ghi Nợ B. Ngân hàng phải xác định căn cứ để thu hồi, đảo hoặc hoàn trả.

### Vì sao không thể chỉ xóa lệnh

- Người thụ hưởng có thể đã sử dụng, rút hoặc chuyển tiếp tiền.
- Số dư khả dụng và số dư sổ cái của B đã thay đổi.
- Sao kê, báo cáo kế toán và chứng từ thanh toán đã ghi nhận giao dịch.
- Việc xóa bút toán cũ làm mất lịch sử và có thể gây mất cân đối sổ.
- Người chuyển có thể đã gửi một lệnh độc lập khác; không được nhầm giao dịch đã hoàn tất với lệnh gửi lại.

Sau khi ghi Có, yêu cầu của người chuyển thường được xem là yêu cầu tra soát/thu hồi. Ngân hàng tiếp nhận, kiểm tra căn cứ, liên hệ hoặc xử lý theo quy định, nhưng không cam kết thu hồi thành công chỉ vì đã nhận yêu cầu.

### Các căn cứ xử lý sau ghi Có

| Trường hợp | Hướng xử lý nghiệp vụ |
|---|---|
| Người chuyển nhập sai thông tin người thụ hưởng | Tiếp nhận yêu cầu thu hồi; kiểm tra giao dịch và liên hệ người nhận theo quy trình; thực hiện hoàn trả khi có căn cứ/đồng ý phù hợp |
| Người chuyển đổi ý sau khi giao dịch hoàn tất | Không tự động ghi Nợ tài khoản B; xử lý theo thỏa thuận và quy tắc thu hồi được áp dụng |
| Ngân hàng ghi Có nhầm do lỗi nghiệp vụ | Xác minh lỗi, phê duyệt điều chỉnh/đảo theo thẩm quyền và quy định; thông báo các bên theo quy trình |
| Giao dịch có dấu hiệu gian lận | Kích hoạt quy trình điều tra, kiểm soát rủi ro, phong tỏa khi có căn cứ và thẩm quyền |
| Có quyết định/yêu cầu hợp lệ của cơ quan có thẩm quyền | Thực hiện đúng phạm vi, số tiền, thời hạn và tài khoản được nêu |
| Người thụ hưởng đồng ý trả lại | Nhận chỉ thị hoàn trả hợp lệ và tạo giao dịch hoàn trả có tham chiếu lệnh gốc |
| Người thụ hưởng đã sử dụng hết tiền | Không tự tạo số dư âm; xử lý phần có thể thu hồi và phần còn lại theo căn cứ, thỏa thuận hoặc quy trình pháp lý |

### Yêu cầu thu hồi không đồng nghĩa với quyền ghi Nợ tài khoản nhận

Ngân hàng có thể nhận yêu cầu thu hồi từ người chuyển và gửi thông báo đến người thụ hưởng. Việc ghi Nợ tài khoản B cần có căn cứ phù hợp, ví dụ người nhận đồng ý, ngân hàng có quyền điều chỉnh do lỗi của mình theo quy định, hoặc có căn cứ pháp lý/điều khoản cho phép. Không lấy chữ ký của người chuyển làm căn cứ duy nhất để tự động trừ tiền người nhận.

Nếu B bị phong tỏa hoặc hạn chế, việc xử lý phải theo đúng phạm vi phong tỏa và quy định. Không suy ra rằng ngân hàng được quyền thu hồi toàn bộ số tiền chỉ vì tài khoản B đang bị hạn chế.

## 7. Đảo/thu hồi sau ghi Có và bút toán liên quan

Sau khi B đã được ghi Có, ngân hàng phải bảo toàn giao dịch gốc và tạo giao dịch/bút toán bù trừ riêng. Bản chất bút toán phụ thuộc lý do xử lý và quyền thực hiện.

### Ví dụ chuyển tiền đã hoàn tất

Khách hàng chuyển 12.000.000 VND từ A sang B:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-10 | Tiền gửi khách hàng A | 12.000.000 |  |
| JRN-10 | Tiền gửi khách hàng B |  | 12.000.000 |

Sau khi ghi sổ, A giảm 12 triệu và B tăng 12 triệu. Nếu ngân hàng xác định đây là lỗi ghi Có nhầm và có căn cứ hợp lệ để đảo toàn bộ, bút toán đảo có thể là:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-11 | Tiền gửi khách hàng B | 12.000.000 |  |
| JRN-11 | Tiền gửi khách hàng A |  | 12.000.000 |

JRN-11 không xóa JRN-10. Lịch sử cho thấy tiền đã chuyển sang B rồi được đảo theo căn cứ và thời điểm riêng. Nếu chỉ thu hồi một phần, bút toán chỉ ghi nhận phần được phép thu hồi và phần còn lại tiếp tục được theo dõi.

### Người thụ hưởng đồng ý hoàn trả

Nếu B đồng ý trả lại 12.000.000 VND, ngân hàng có thể tạo một giao dịch hoàn trả mới từ B về A theo quy trình. Giao dịch hoàn trả phải có:

- Chỉ thị hợp lệ của người có quyền trên B.
- Mã giao dịch hoàn trả riêng.
- Tham chiếu đến giao dịch chuyển ban đầu.
- Kiểm tra số dư khả dụng và hạn mức của B.
- Xác thực/phê duyệt theo quyền trên B.
- Bút toán ghi Nợ B và ghi Có A khi giao dịch hoàn tất.

Về số dư, kết quả có thể giống một bút toán đảo toàn bộ, nhưng bản chất pháp lý/nghiệp vụ khác nhau. Đảo do lỗi của ngân hàng là điều chỉnh giao dịch gốc theo căn cứ; hoàn trả do người nhận chủ động là giao dịch mới. Hồ sơ phải giữ được sự khác biệt này.

### Người thụ hưởng đã sử dụng một phần tiền

Giả sử B nhận 12.000.000 VND nhưng đã sử dụng 7.000.000 VND, số dư khả dụng còn 5.000.000 VND. Nếu chỉ có thể thu hồi 5.000.000 VND theo căn cứ hợp lệ:

| Chỉ tiêu | Số tiền |
|---|---:|
| Tiền chuyển ban đầu | 12.000.000 VND |
| Phần đã được sử dụng | 7.000.000 VND |
| Phần có thể thu hồi hiện tại | 5.000.000 VND |
| Phần chưa thu hồi | 7.000.000 VND |

Ngân hàng chỉ ghi nhận khoản thu hồi 5 triệu khi đủ quyền và điều kiện. Phần 7 triệu còn lại phải được theo dõi trong hồ sơ thu hồi/tra soát. Không tự động làm số dư B âm 7 triệu nếu không có căn cứ hợp đồng hoặc pháp lý cho phép.

### Phí và khoản lãi/phụ phí liên quan

Phí chuyển tiền đã thu, phí thu hồi và phí hoàn trả phải được xử lý riêng theo biểu phí và thỏa thuận. Nếu giao dịch gốc bị đảo do lỗi ngân hàng, chính sách có thể yêu cầu hoàn phí; nếu người chuyển nhập sai thông tin, phí có thể được giữ theo điều khoản. Không tự động đảo mọi loại phí cùng với tiền gốc khi chưa xác định căn cứ.

## 8. Quyền yêu cầu và phê duyệt hủy/thu hồi

Người có quyền lập lệnh không nhất thiết có quyền hủy ở mọi giai đoạn. Quyền hủy phải được xác định theo tài khoản nguồn, trạng thái lệnh, loại khách hàng, kênh, hạn mức và thẩm quyền.

### Quyền của khách hàng cá nhân

Chủ tài khoản hoặc người được ủy quyền hợp lệ có thể yêu cầu hủy lệnh trong phạm vi sản phẩm cho phép. Ngân hàng cần xác minh danh tính, quyền trên tài khoản, mã lệnh và trạng thái thực hiện. Người nhận tiền không thể yêu cầu hủy thay người chuyển, nhưng có thể chủ động yêu cầu hoàn trả nếu đã nhận nhầm tiền.

### Quyền của khách hàng tổ chức

Với tài khoản doanh nghiệp, cần xác định:

- Ai được yêu cầu hủy lệnh đã lập.
- Có cần người lập và người duyệt cùng xác nhận hủy hay không.
- Hủy trước phê duyệt có cần cấp duyệt không.
- Hủy sau phê duyệt nhưng trước ghi Nợ có cần cấp duyệt tương đương lệnh gốc không.
- Hủy sau ghi Nợ nguồn có cần kiểm soát viên hoặc cấp phê duyệt bổ sung không.
- Ai được đề nghị thu hồi sau ghi Có và ai được phê duyệt việc liên hệ/điều chỉnh.

Nếu lệnh gốc yêu cầu hai cấp phê duyệt, chính sách có thể yêu cầu thao tác hủy ở trạng thái sau duyệt phải được người có thẩm quyền tương ứng chấp thuận. Không mặc định người lập có thể hủy một lệnh đã được người khác phê duyệt.

### Phân tách nhiệm vụ

| Vai trò | Trách nhiệm có thể được giao | Kiểm soát cần có |
|---|---|---|
| Người yêu cầu hủy | Gửi yêu cầu hủy/thu hồi và lý do | Xác thực đúng người và quyền |
| Giao dịch viên/nhân viên vận hành | Tiếp nhận, kiểm tra trạng thái và lập hồ sơ | Không tự xác nhận đã hủy khi chưa có kết quả sổ cái |
| Người phê duyệt | Chấp thuận hủy/đảo/thu hồi theo ngưỡng | Độc lập với người lập khi chính sách yêu cầu |
| Bộ phận thanh toán nội bộ | Dừng xử lý, đối chiếu clearing và ghi bút toán | Chỉ xử lý đúng mã lệnh và trạng thái |
| Bộ phận tra soát | Theo dõi yêu cầu sau ghi Có, liên hệ bên nhận và đối soát | Không tự ghi Nợ tài khoản thụ hưởng ngoài thẩm quyền |
| Kiểm soát viên | Kiểm tra chứng từ, số dư và bút toán | Xác nhận đủ căn cứ trước khi đóng hồ sơ |

### Thay đổi nội dung khi hủy

Không cho phép sửa lệnh gốc thành một lệnh khác rồi coi đó là hủy. Nếu khách hàng muốn chuyển sang người thụ hưởng hoặc số tiền khác:

1. Xử lý trạng thái lệnh gốc theo quy tắc hủy.
2. Xác nhận tiền nguồn đã được giải phóng/hoàn lại.
3. Tạo lệnh mới với mã nghiệp vụ mới và nội dung mới.
4. Kiểm tra lại số dư, hạn mức, phí và quyền phê duyệt.

Nếu lệnh gốc đã ghi Có, lệnh mới không được coi là thay thế lệnh cũ. Phải xử lý thu hồi/hoàn trả lệnh gốc theo căn cứ, sau đó mới thực hiện lệnh mới nếu khách hàng vẫn có nhu cầu.

## 9. Gửi lại cùng lệnh và hai lệnh hợp lệ độc lập

Một trong các nguyên nhân gây ghi Nợ trùng là người chuyển không nhận được phản hồi và gửi lại. Ngân hàng phải phân biệt hai request của cùng một lệnh với hai chỉ thị chuyển tiền độc lập.

### Một lệnh được gửi lại

Khách hàng tạo lệnh ORD-2001 chuyển 12.000.000 VND từ A sang B. Ngân hàng đã ghi Có B nhưng phản hồi về kênh bị mất. Khách hàng gửi lại cùng mã lệnh và khóa chống gửi trùng:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | ORD-2001 | ORD-2001 |
| Khóa chống gửi trùng | IDEM-2001 | IDEM-2001 |
| Mã request | REQ-01 | REQ-02 |
| Mã giao dịch lõi | TX-2001 | Trả lại TX-2001 |
| Mã bút toán | JRN-2001 | Không tạo bộ mới |
| Tác động A | Ghi Nợ 12.000.000 VND một lần | 0 VND bổ sung |
| Tác động B | Ghi Có 12.000.000 VND một lần | 0 VND bổ sung |

Lần gửi lại phải trả về kết quả của lệnh gốc. Không tạo thêm lệnh hủy, lệnh chuyển mới, bút toán ghi Nợ hoặc ghi Có mới. Nếu khách hàng gửi yêu cầu hủy cho lệnh đã ghi Có, yêu cầu đó phải được xử lý như tra soát/thu hồi, không được coi là lệnh gốc chưa thực hiện.

### Hai lệnh độc lập

Nếu khách hàng chủ động tạo ORD-2001 và ORD-2002 như hai chỉ thị riêng, có xác thực và phê duyệt độc lập theo quyền, ngân hàng xử lý từng lệnh. Cùng số tiền và cùng người thụ hưởng không làm hai lệnh trở thành một.

| Thuộc tính | Lệnh thứ nhất | Lệnh thứ hai |
|---|---|---|
| Mã lệnh | ORD-2001 | ORD-2002 |
| Khóa chống gửi trùng | IDEM-2001 | IDEM-2002 |
| Mã giao dịch | TX-2001 | TX-2002 |
| Mã bút toán | JRN-2001 | JRN-2002 |
| Chỉ thị | Yêu cầu chuyển tiền thứ nhất | Yêu cầu chuyển tiền thứ hai |
| Tác động số dư | Ghi Nợ A, ghi Có B | Ghi Nợ A, ghi Có B lần thứ hai |

Nếu cả hai lệnh được ghi sổ hợp lệ, A giảm tổng cộng 24.000.000 VND và B tăng tổng cộng 24.000.000 VND, chưa tính phí. Không tự động gộp theo tài khoản, số tiền, người thụ hưởng hoặc thời gian gần nhau.

## 10. Hủy một phần hoặc lệnh có nhiều khoản phân bổ

Một số giao dịch nội bộ có thể gồm nhiều khoản phân bổ hoặc lệnh theo lô. Cần xác định lệnh được hủy toàn bộ hay từng phần.

| Tình trạng các khoản | Hướng xử lý |
|---|---|
| Tất cả khoản chưa ghi Nợ/ghi Có | Có thể hủy toàn bộ nếu đủ quyền và điều kiện |
| Một phần đã ghi Nợ nguồn, chưa ghi Có đích | Tách phần đã ghi Nợ để bù trừ; phần chưa xử lý có thể hủy |
| Một phần đã ghi Có đích, phần còn lại chưa thực hiện | Không thể đánh dấu toàn bộ lệnh là hủy trước ghi Có; phần đã ghi Có phải xử lý riêng |
| Có khoản bị từ chối, khoản khác thành công | Đối chiếu từng khoản; không đảo các khoản thành công chỉ vì một khoản lỗi |
| Có khoản đang chưa rõ kết quả | Giữ riêng trạng thái chưa rõ; không gửi lại hoặc hoàn tiền khi chưa xác định |

Ví dụ lệnh lô có ba khoản 5.000.000 VND, 7.000.000 VND và 8.000.000 VND. Khoản thứ nhất đã ghi Có, khoản thứ hai đang ở clearing, khoản thứ ba chưa xử lý. Khi khách hàng yêu cầu hủy lệnh lô:

- Khoản 5 triệu đã ghi Có: chuyển sang quy trình thu hồi/hoàn trả nếu có căn cứ.
- Khoản 7 triệu đã ghi Nợ nguồn nhưng chưa ghi Có: dừng và bù trừ hoàn lại nguồn nếu xác nhận còn có thể hủy.
- Khoản 8 triệu chưa xử lý: hủy trước thực hiện và không ghi bút toán.

Không ghi trạng thái “đã hủy toàn bộ” khi còn khoản đã ghi Có hoặc khoản chưa rõ kết quả. Kết quả cuối phải tổng hợp theo từng khoản phân bổ và số tiền thực tế.

## 11. Ngoại lệ và cách xử lý

| Ngoại lệ | Dấu hiệu | Cách xử lý nghiệp vụ |
|---|---|---|
| Yêu cầu hủy đến sau khi B đã ghi Có | Có journal ghi Có trên tài khoản B | Chuyển sang tra soát/thu hồi; không ghi trạng thái hủy trước ghi Có |
| Yêu cầu hủy khi lệnh đã giữ tiền | Số dư khả dụng A đã giảm | Hủy hợp lệ và giải phóng đúng khoản giữ |
| A đã ghi Nợ, B chưa ghi Có | Tiền đang ở tài khoản trung gian | Dừng xử lý, xác nhận B chưa ghi Có và ghi bút toán bù trừ hoàn lại A |
| Timeout khi đang ghi Có | Không có phản hồi cuối | Tra cứu sổ cái B và mã lệnh gốc; giữ trạng thái chưa rõ |
| Hai yêu cầu hủy cùng lúc | Nhiều request cùng lệnh | Chỉ một quyết định hủy và một bộ bút toán; request sau trả lại kết quả đã có |
| Gửi lại lệnh trong lúc hủy | Một request hủy và một request chuyển lại cùng lệnh | Tra cứu trạng thái gốc; không tạo giao dịch mới hoặc làm sống lại lệnh đã hủy |
| Người yêu cầu hủy không có quyền | Sai chủ thể hoặc vai trò | Từ chối yêu cầu và lưu lý do; không đổi trạng thái lệnh |
| Thiếu cấp phê duyệt hủy | Ma trận yêu cầu nhiều cấp | Giữ trạng thái chờ duyệt; không thực hiện bù trừ trước khi đủ quyền |
| B bị phong tỏa/hạn chế | Tài khoản nhận không được sử dụng một phần/toàn bộ | Xử lý theo căn cứ phong tỏa; không tự suy ra quyền ghi Nợ thu hồi |
| B đã sử dụng một phần tiền | Số dư khả dụng thấp hơn số chuyển | Thu hồi phần có căn cứ; theo dõi phần còn lại; không tạo số dư âm trái quy định |
| Lệnh bị hủy nhưng phí còn treo | Phí đã thu hoặc đang giữ | Đối chiếu biểu phí và trạng thái; hoàn/giữ phí theo điều khoản |
| Hủy xong nhưng khoản giữ chưa giải phóng | Lệnh đóng nhưng số dư khả dụng vẫn thấp | Tra soát mã hold và giải phóng; không đóng hồ sơ khi số dư chưa đúng |
| B đã ghi Có nhưng A chưa nhận thông báo | Trạng thái kênh chưa cập nhật | Căn cứ sổ cái; cập nhật kết quả cho lệnh gốc, không ghi Có lần hai |
| Đảo giao dịch không có liên kết gốc | Journal bù trừ không có parent reference | Dừng đóng hồ sơ, bổ sung liên kết và căn cứ phê duyệt |
| Chênh lệch giữa tài khoản trung gian và giao dịch | Clearing còn số dư sau khi hủy/ghi Có | Đối soát từng mã giao dịch, không bù trừ gộp không rõ nguồn |

## 12. Đối soát hủy lệnh và xử lý sau ghi Có

Đối soát phải chứng minh được tiền đang ở đâu, đã tác động đến tài khoản nào và có bút toán nào hoàn lại/thu hồi. Chỉ kiểm tra trạng thái lệnh là chưa đủ.

### Dữ liệu cần đối chiếu

1. Hồ sơ lệnh gốc: mã lệnh, người lập, người duyệt, tài khoản nguồn, tài khoản thụ hưởng, số tiền, loại tiền và phí.
2. Quyền và thẩm quyền: người yêu cầu hủy/thu hồi, quyền tại thời điểm yêu cầu và các cấp phê duyệt.
3. Trạng thái giữ tiền: mã hold, số tiền, thời điểm tạo, giải phóng hoặc chuyển thành ghi Nợ.
4. Sổ cái nguồn: bút toán ghi Nợ ban đầu và bút toán hoàn lại nếu có.
5. Sổ cái thụ hưởng: có/không có bút toán ghi Có, thời điểm và số tiền.
6. Tài khoản trung gian/clearing: số tiền đang chờ ghi Có hoặc chờ hoàn lại.
7. Hồ sơ hủy/thu hồi: lý do, căn cứ, thời điểm, người xử lý và kết quả.
8. Bút toán đảo/hoàn trả: mã giao dịch mới, mã bút toán, liên kết giao dịch gốc.
9. Sao kê và thông báo: số tiền hiển thị cho cả người chuyển và người nhận.
10. Phí: số đã thu, số được hoàn, số còn phải thu và căn cứ.

### Các câu hỏi đối soát

- Lệnh đã ghi Có tài khoản thụ hưởng tại thời điểm yêu cầu hủy chưa?
- Nếu chưa ghi Có, nguồn đã ghi Nợ chưa; tiền đang nằm ở đâu?
- Nếu đã giữ tiền, khoản giữ đã được giải phóng đúng một lần chưa?
- Nếu đã ghi Nợ nguồn, có bút toán bù trừ hoàn lại nguồn không?
- Nếu đã ghi Có thụ hưởng, căn cứ thu hồi/đảo/hoàn trả là gì?
- Người có quyền đã yêu cầu và phê duyệt đúng cấp chưa?
- Số tiền thu hồi có bằng số tiền gốc hay chỉ một phần?
- Phí được xử lý đúng theo biểu phí và nguyên nhân hủy không?
- Có request gửi lại hoặc yêu cầu hủy trùng cho cùng lệnh không?
- Tài khoản trung gian có còn số dư chưa được giải thích không?
- Sao kê hai tài khoản có khớp với bút toán thực tế không?

### Đối soát trạng thái chưa rõ

Nếu không xác định được B đã ghi Có hay chưa:

1. Giữ nguyên mã lệnh và khóa chống gửi trùng.
2. Tra cứu giao dịch lõi theo mã lệnh, mã giao dịch và tài khoản thụ hưởng.
3. Kiểm tra journal ghi Có trên B, journal ghi Nợ trên A và tài khoản trung gian.
4. Kiểm tra nhật ký xử lý nội bộ và thời điểm phản hồi.
5. Nếu B đã ghi Có, không thực hiện hủy trước ghi Có; chuyển yêu cầu sang quy trình sau ghi Có.
6. Nếu B chưa ghi Có và có bằng chứng lệnh chưa hoàn tất, dừng xử lý và bù trừ theo quyền.
7. Nếu vẫn chưa kết luận được, đưa vào danh sách ngoại lệ có người chịu trách nhiệm, thời hạn và hành động tiếp theo.

Không tạo một lệnh chuyển mới để “thử xem tiền đã đến chưa”. Không ghi Có lại A hoặc B để cân bằng tạm thời khi chưa có căn cứ. Mọi bút toán điều chỉnh phải liên kết với lệnh gốc và có phê duyệt.

## 13. Tải cao, độ trễ và tính đúng của số dư

Trong thời điểm cao điểm, yêu cầu hủy có thể đến đồng thời với yêu cầu ghi Có thụ hưởng, yêu cầu gửi lại hoặc lệnh độc lập khác trên cùng tài khoản. Kết quả phải bảo đảm một lệnh chỉ có một trạng thái cuối hợp lệ và không tạo hai hiệu ứng tài chính.

### Cuộc đua giữa hủy và ghi Có

Giả sử lệnh TX-2001 đã được ghi Nợ A và đang chờ ghi Có B. Cùng lúc:

- Người chuyển gửi yêu cầu hủy.
- Tiến trình xử lý đang chuẩn bị ghi Có B.
- Kênh nhận được timeout và khách hàng gửi lại lệnh.

Ngân hàng phải xác định thứ tự nghiệp vụ có hiệu lực. Nếu yêu cầu hủy được chấp nhận và lệnh bị khóa trước khi ghi Có, tiến trình ghi Có phải không được tiếp tục; khoản tiền được hoàn lại nguồn theo bút toán. Nếu bút toán ghi Có B đã commit trước khi hủy được chấp nhận, lệnh đã qua mốc ghi Có và yêu cầu phải chuyển sang thu hồi/đảo. Không được để cả nhánh ghi Có và nhánh hoàn lại nguồn cùng hoàn tất cho một lệnh.

### Tính đúng số dư

- Tổng tiền giữ và ghi Nợ trên A không vượt số dư khả dụng và hạn mức được phép.
- B chỉ tăng số dư khi bút toán ghi Có có hiệu lực.
- Nếu A đã ghi Nợ và B chưa ghi Có, số tiền phải được phản ánh trong tài khoản trung gian hoặc trạng thái chờ có thể đối soát.
- Hủy trước ghi Có chỉ giải phóng hold hoặc hoàn lại đúng số đã ghi Nợ; không hoàn hai lần.
- Thu hồi sau ghi Có chỉ ghi Nợ B khi có căn cứ và điều kiện; không làm số dư âm trái thỏa thuận/quy định.
- Gửi lại cùng lệnh không tạo thêm hiệu ứng tài chính.
- Hai lệnh độc lập có đủ quyền và phê duyệt được xử lý riêng, cùng cạnh tranh số dư theo quy tắc.

### Độ trễ cần đo

Cần đo riêng:

1. Thời gian từ khi tiếp nhận yêu cầu hủy đến khi xác định trạng thái ghi Có.
2. Thời gian khóa lệnh để ngăn tiến trình ghi Có tiếp tục.
3. Thời gian giải phóng hold hoặc ghi bút toán hoàn lại nguồn.
4. Thời gian cập nhật số dư khả dụng sau hủy.
5. Thời gian ghi nhận kết quả thu hồi/đảo sau ghi Có.
6. Thời gian tra soát giao dịch chưa rõ và đối soát tài khoản trung gian.

SLA cần quy định theo kênh, trạng thái và tải đỉnh, sử dụng các phân vị P95/P99. Ví dụ minh họa, tra cứu trạng thái nội bộ và xác nhận yêu cầu hủy có thể đặt mục tiêu P95 không quá 1 giây, P99 không quá 3 giây; hoàn tất bút toán hoàn lại có SLA riêng. Các ngưỡng chính thức do ngân hàng xác định theo năng lực và cam kết sản phẩm, không phải chuẩn chung.

Tốc độ phản hồi không được đánh đổi tính đúng. Nếu chưa xác định được kết quả ghi Có, trả trạng thái “đang tra soát/chưa rõ kết quả” có thể phù hợp hơn việc xác nhận hủy sai.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| IT-01 | Lệnh còn nháp | Người có quyền hủy/xóa nháp; không tạo bút toán |
| IT-02 | Lệnh đã tiếp nhận nhưng chưa giữ tiền/ghi Nợ | Hủy theo quyền; ngăn lệnh đi tiếp; số dư không đổi |
| IT-03 | Lệnh đã giữ tiền, chưa ghi Nợ | Hủy và giải phóng đúng khoản giữ; số dư sổ cái không thay đổi |
| IT-04 | Lệnh đã ghi Nợ nguồn, đích chưa ghi Có | Có thể hủy khi xác nhận chưa ghi Có và đủ quyền; ghi bút toán hoàn lại nguồn, clearing về 0 |
| IT-05 | Lệnh đã ghi Có thụ hưởng | Không cho xử lý như hủy trước ghi Có; chuyển sang tra soát/thu hồi/đảo/hoàn trả |
| IT-06 | Kênh timeout khi đang ghi Có | Tra cứu sổ cái đích trước khi kết luận; không hoàn nguồn khi chưa xác định |
| IT-07 | Hủy lệnh đã giữ tiền | Hold được giải phóng đúng một lần; số dư khả dụng phục hồi đúng |
| IT-08 | Hủy lệnh đã ghi Nợ nguồn | Bút toán hoàn lại liên kết với journal gốc; không xóa bút toán ban đầu |
| IT-09 | Phí đã thu trước khi hủy | Hoàn/giữ phí đúng biểu phí và điều khoản; có bút toán riêng |
| IT-10 | Yêu cầu hủy do người không có quyền gửi | Từ chối; lệnh và số dư không thay đổi; lưu lý do |
| IT-11 | Lệnh tổ chức cần nhiều cấp duyệt | Chỉ hủy khi đủ người/đúng vai trò theo ma trận |
| IT-12 | B đã ghi Có, người chuyển yêu cầu lấy lại tiền | Tạo hồ sơ thu hồi; không tự động ghi Nợ B chỉ dựa trên yêu cầu người chuyển |
| IT-13 | Người nhận đồng ý hoàn trả | Có chỉ thị hợp lệ, giao dịch hoàn trả riêng, kiểm tra số dư/hạn mức và bút toán tham chiếu lệnh gốc |
| IT-14 | Ngân hàng ghi Có nhầm | Có căn cứ, phê duyệt và bút toán đảo/điều chỉnh; giữ nguyên lịch sử gốc |
| IT-15 | B đã sử dụng một phần tiền | Chỉ thu hồi phần có căn cứ và đủ điều kiện; phần còn lại được theo dõi; không tạo số dư âm trái quy định |
| IT-16 | Lệnh có nhiều khoản phân bổ | Xử lý theo từng khoản; không đánh dấu toàn bộ đã hủy khi có khoản đã ghi Có/chưa rõ |
| IT-17 | Một lệnh bị gửi lại cùng mã/khóa | Trả kết quả gốc; không ghi Nợ/Có, thu phí hoặc hoàn tiền lần hai |
| IT-18 | Hai lệnh độc lập cùng tài khoản/số tiền/người thụ hưởng | Xử lý riêng nếu có hai chỉ thị và hai mã lệnh; mỗi lệnh có bút toán riêng |
| IT-19 | Hai yêu cầu hủy đồng thời cho cùng lệnh | Chỉ một quyết định hủy và một bộ bút toán; yêu cầu còn lại nhận kết quả đã có |
| IT-20 | Hủy và ghi Có xảy ra đồng thời | Chỉ một nhánh có hiệu lực; không vừa ghi Có B vừa hoàn lại A cho cùng lệnh |
| IT-21 | Lệnh chưa rõ kết quả khi đổi ca | Có mã lệnh, trạng thái, số tiền, người phụ trách và thời hạn tra soát |
| IT-22 | Đối soát sau hủy/thu hồi | A, B, hold, clearing, journal, phí và sao kê khớp hoặc có ngoại lệ được quản lý |
| IT-23 | Tải cao | P95/P99 đáp ứng SLA; không ghi Nợ trùng, ghi Có trùng hoặc hoàn tiền trùng |
| IT-24 | Hoàn tất hồ sơ hủy/thu hồi | Có căn cứ, người yêu cầu, người duyệt, thời điểm, bút toán và thông báo phù hợp |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — hủy trước khi giữ tiền**

- Lệnh chuyển 12.000.000 VND từ A sang B đang chờ phê duyệt, chưa giữ tiền và chưa ghi Nợ.
- Người có quyền yêu cầu hủy.
- Kết quả đạt: lệnh chuyển sang đã hủy; không phát sinh bút toán; số dư A và B không đổi.

**Tình huống 2 — hủy sau khi giữ tiền**

- A có số dư sổ cái 50.000.000 VND; ngân hàng giữ 12.000.000 VND cho lệnh sang B.
- B chưa ghi Có; yêu cầu hủy hợp lệ được chấp thuận.
- Kết quả đạt: khoản giữ về 0; số dư sổ cái A vẫn 50.000.000 VND; số dư khả dụng A phục hồi về 50.000.000 VND; B không đổi.

**Tình huống 3 — A đã ghi Nợ, B chưa ghi Có**

- A đã bị ghi Nợ 12.000.000 VND và clearing nội bộ đang có Có 12.000.000 VND.
- Yêu cầu hủy được phê duyệt sau khi xác nhận B chưa ghi Có.
- Kết quả đạt: ghi Nợ clearing 12.000.000 VND, ghi Có A 12.000.000 VND; B không đổi; clearing của lệnh về 0.

**Tình huống 4 — B đã ghi Có**

- A đã chuyển 12.000.000 VND và B đã được ghi Có.
- Người chuyển yêu cầu hủy vì nhập sai người thụ hưởng.
- Kết quả đạt: hệ thống tiếp nhận hồ sơ thu hồi/tra soát; không tự động ghi Nợ B; kết quả phụ thuộc căn cứ, sự đồng ý hoặc thẩm quyền phù hợp.

**Tình huống 5 — B đã sử dụng một phần**

- B nhận 12.000.000 VND nhưng đã sử dụng 7.000.000 VND; số dư khả dụng còn 5.000.000 VND.
- Có căn cứ thu hồi phần còn khả dụng.
- Kết quả đạt: chỉ thu hồi 5.000.000 VND khi đủ quyền; theo dõi 7.000.000 VND còn lại; không tự tạo số dư âm.

**Tình huống 6 — hủy và ghi Có cạnh tranh**

- Lệnh đã ghi Nợ A; yêu cầu hủy và tiến trình ghi Có B đến gần như đồng thời.
- Kết quả đạt: nếu hủy được chốt trước ghi Có, B không tăng và A được hoàn theo bút toán; nếu ghi Có được chốt trước, chuyển sang xử lý sau ghi Có. Không có cả hai kết quả cho cùng lệnh.

## 15. Checklist xử lý hủy và thu hồi chuyển tiền nội bộ

Khi nhận yêu cầu, cần xác nhận:

1. Mã lệnh gốc, tài khoản nguồn, tài khoản thụ hưởng, số tiền và loại tiền là gì?
2. Lệnh đang ở trạng thái nháp, chờ duyệt, đã giữ tiền, đã ghi Nợ nguồn hay đã ghi Có đích?
3. Số dư sổ cái và số dư khả dụng của A/B thay đổi ra sao?
4. Khoản giữ có được tạo, chuyển thành ghi Nợ hoặc giải phóng chưa?
5. Có bút toán clearing/chờ ghi Có còn số dư không?
6. Người yêu cầu có quyền hủy/thu hồi và đủ cấp phê duyệt không?
7. B đã được ghi Có chưa; có bằng chứng sổ cái không?
8. Nếu đã ghi Có, căn cứ thu hồi/đảo/hoàn trả là gì?
9. Người nhận có đồng ý hoàn trả hoặc có căn cứ pháp lý/quy định cho phép điều chỉnh không?
10. B còn bao nhiêu số dư khả dụng; có khoản nào đã được sử dụng không?
11. Phí đã thu có cần hoàn/giữ theo điều khoản không?
12. Có request gửi lại hoặc yêu cầu hủy trùng cho cùng mã lệnh không?
13. Bút toán hoàn/đảo có liên kết với giao dịch gốc và không làm phát sinh hiệu ứng hai lần không?
14. Tài khoản nguồn, thụ hưởng, clearing, sao kê và thông báo có khớp không?
15. Hồ sơ chưa rõ kết quả có người phụ trách, thời hạn và bước xử lý tiếp theo không?

Một yêu cầu chỉ được đóng khi ngân hàng chứng minh được **lệnh đã dừng ở đúng mốc, tiền đã được giải phóng hoặc thu hồi theo căn cứ phù hợp, bút toán nguồn/đích/clearing khớp và khách hàng được thông báo đúng trạng thái**. Trước khi ghi Có, có thể xử lý hủy theo vòng đời lệnh; sau khi ghi Có, phải bảo toàn giao dịch gốc và xử lý bằng quy trình thu hồi, đảo hoặc hoàn trả có thẩm quyền.
