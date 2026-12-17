# Thời điểm trừ tiền người gửi và ghi có người nhận

Chuyển tiền nội bộ là giao dịch chuyển giá trị giữa hai tài khoản trong cùng ngân hàng. Dù tiền không phải đi qua ngân hàng khác, nghiệp vụ vẫn phải xác định chính xác khi nào ngân hàng chấp nhận chỉ thị, khi nào tiền của người gửi bị giữ hoặc ghi Nợ, khi nào tài khoản người nhận được ghi Có và khi nào người nhận có thể sử dụng tiền.

Các mốc này có thể xảy ra gần như đồng thời trong một hệ thống sổ cái, hoặc cách nhau nếu giao dịch đi qua nhiều hệ thống xử lý. Không được dùng một trạng thái chung như “đã gửi” để đại diện cho tất cả. Khách hàng cần biết lệnh đã được tiếp nhận, tiền đã bị trừ hay mới bị giữ, người nhận đã được ghi Có hay chưa và khoản tiền có đang bị hạn chế sử dụng không.

Với chuyển tiền nội bộ, nguyên tắc nghiệp vụ là bảo đảm một chỉ thị hợp lệ chỉ làm giảm tiền người gửi tối đa một lần và tạo khoản ghi Có tương ứng cho người nhận hoặc khoản phải trả đang chờ xử lý có thể đối soát. Nếu giao dịch chưa hoàn tất, ngân hàng phải giữ trạng thái chờ rõ ràng và không để tiền biến mất khỏi cả tài khoản người gửi lẫn tài khoản người nhận.

## 1. Phân biệt các mốc thời gian của giao dịch

Một lệnh chuyển tiền nội bộ có thể đi qua các mốc sau:

| Mốc | Ý nghĩa | Tác động đến tiền |
|---|---|---|
| Khởi tạo | Khách hàng nhập tài khoản nhận, số tiền và nội dung | Chưa thay đổi số dư |
| Gửi yêu cầu | Khách hàng xác nhận gửi chỉ thị qua quầy hoặc kênh điện tử | Chưa mặc nhiên làm thay đổi số dư |
| Tiếp nhận | Ngân hàng nhận được chỉ thị và cấp mã tham chiếu | Chưa nhất thiết ghi Nợ hoặc giữ tiền |
| Xác thực và phê duyệt | Kiểm tra danh tính, quyền giao dịch, chữ ký và cấp duyệt | Chưa ghi sổ nếu chưa qua bước hạch toán |
| Kiểm tra điều kiện | Kiểm tra tài khoản nguồn/đích, số dư, hạn mức, trạng thái và giới hạn | Có thể từ chối trước khi giữ hoặc ghi Nợ |
| Giữ tiền | Dành trước một khoản tiền cho lệnh đã được chấp nhận theo quy trình | Số dư sổ cái chưa đổi; số dư khả dụng giảm |
| Ghi Nợ người gửi | Hạch toán giảm nghĩa vụ tiền gửi đối với người gửi | Số dư sổ cái người gửi giảm |
| Ghi Có người nhận | Hạch toán tăng nghĩa vụ tiền gửi đối với người nhận | Số dư sổ cái người nhận tăng |
| Tiền khả dụng | Khoản ghi Có đã được phép sử dụng sau khi xét hạn chế/giữ tiền | Số dư khả dụng người nhận tăng theo điều kiện |
| Hoàn tất | Đạt điều kiện kết thúc của dịch vụ và có kết quả ghi nhận | Có thể thông báo thành công |

Không phải sản phẩm nào cũng có bước giữ tiền riêng. Một số quy trình ghi Nợ trực tiếp khi lệnh được chấp nhận và ghi Có trong cùng lần hạch toán. Một số quy trình tạo khoản giữ trước rồi mới ghi Nợ. Dù cách triển khai khác nhau, chứng từ và trạng thái phải phản ánh đúng mốc thực tế.

### Thời điểm tiếp nhận không phải thời điểm ghi Nợ

Biên nhận tiếp nhận chỉ chứng minh ngân hàng đã nhận chỉ thị. Nếu khách hàng gửi lệnh lúc 10:00 nhưng lệnh còn chờ xác thực hoặc phê duyệt, số dư sổ cái có thể chưa thay đổi. Nếu ngân hàng đã tạo khoản giữ, số dư khả dụng giảm nhưng số dư sổ cái vẫn có thể giữ nguyên.

### Thời điểm ghi Nợ không phải lúc nào cũng là thời điểm người nhận sử dụng được tiền

Người gửi có thể đã bị ghi Nợ trong khi tài khoản người nhận chưa được ghi Có, ví dụ khi lệnh đang đi qua một bước xử lý nội bộ bất đồng bộ. Khi đó ngân hàng phải theo dõi khoản phải trả/tiền chuyển đang xử lý và thông báo đúng trạng thái. Nếu người nhận đã được ghi Có nhưng tài khoản đang bị phong tỏa hoặc có khoản giữ, số dư sổ cái tăng nhưng số dư khả dụng có thể chưa tăng tương ứng.

### Ngày giờ xử lý và ngày giá trị

Ngày giờ khởi tạo, tiếp nhận, ghi Nợ, ghi Có và ngày giá trị có thể khác nhau. Với chuyển tiền nội bộ được xử lý ngay trong ngày, ngày giá trị thường theo quy tắc sản phẩm và thời điểm ghi sổ. Nếu lệnh được gửi ngoài giờ, ngày nghỉ hoặc trong thời gian bảo trì, ngân hàng cần công bố thời điểm xử lý và ngày giá trị áp dụng.

Không lấy ngày khách hàng lập lệnh để thay cho ngày hạch toán nếu giao dịch được ghi sổ vào ngày khác. Khi tính lãi tiền gửi, phí hoặc nghĩa vụ liên quan, phải sử dụng đúng ngày giá trị theo hợp đồng và quy định của ngân hàng.

## 2. Điều kiện trước khi trừ tiền người gửi

Ngân hàng chỉ được ghi Nợ khi lệnh đã đáp ứng các điều kiện áp dụng. Việc tài khoản có đủ số dư là điều kiện cần nhưng chưa đủ.

### Kiểm tra tài khoản nguồn

- Tài khoản tồn tại, đúng chủ tài khoản và đang ở trạng thái cho phép chuyển tiền.
- Tài khoản không bị đóng, khóa hoặc hạn chế theo cách ngăn giao dịch này.
- Số dư khả dụng đủ cho số tiền chuyển và phí, nếu phí được thu cùng giao dịch.
- Nếu dùng thấu chi, hạn mức còn hiệu lực, còn phần chưa sử dụng và sản phẩm cho phép giao dịch đó.
- Không có phong tỏa, khoản giữ hoặc nghĩa vụ khác làm giảm số tiền có thể sử dụng.
- Không có lệnh trước đó đang giữ cùng phần số dư khiến giao dịch mới vượt khả năng thanh toán.

### Kiểm tra người gửi và quyền phê duyệt

Người khởi tạo phải là chủ tài khoản hoặc người được cấp quyền phù hợp. Nếu tài khoản áp dụng cơ chế nhiều chữ ký, lệnh phải có đủ số người phê duyệt và đúng hạn mức của từng người. Người được ủy quyền chỉ được chuyển trong phạm vi tài khoản, số tiền, loại giao dịch và thời hạn được cho phép.

Hạn mức giao dịch theo kênh, hạn mức ngày, hạn mức người dùng và hạn mức sản phẩm phải được kiểm tra cùng lúc. Có đủ số dư nhưng vượt hạn mức chuyển tiền vẫn phải từ chối hoặc yêu cầu phê duyệt bổ sung theo chính sách.

### Kiểm tra tài khoản nhận

Kiểm tra số tài khoản nhận, tên người nhận theo mức xác minh mà ngân hàng áp dụng, loại tiền, trạng thái tài khoản và khả năng nhận tiền. Tài khoản đích có thể tồn tại nhưng đang đóng, bị hạn chế nhận tiền, bị phong tỏa hoặc không chấp nhận loại tiền chuyển đến.

Nếu thông tin người nhận không hợp lệ, ngân hàng nên từ chối trước khi ghi Nợ hoặc trước khi giữ tiền nếu có thể. Nếu phát hiện vấn đề sau khi đã ghi Nợ, phải xử lý theo trạng thái giao dịch và không để khoản tiền không có tài khoản chịu trách nhiệm.

## 3. Thời điểm ghi Nợ và ghi Có trong chuyển tiền nội bộ

### Trường hợp ghi Nợ và ghi Có trong cùng một lần hạch toán

Nếu tài khoản nguồn và tài khoản đích cùng được quản lý trên một sổ cái có thể xử lý trong một giao dịch hạch toán thống nhất, ngân hàng có thể ghi Nợ tài khoản người gửi và ghi Có tài khoản người nhận trong cùng một lần commit. Khi đó:

- Cả hai bút toán được ghi nhận thành công cùng nhau.
- Nếu một phía không thể ghi sổ, toàn bộ giao dịch không được coi là hoàn tất; không để chỉ có một bút toán thành công mà không có cơ chế xử lý khoản chờ.
- Người gửi thấy số dư giảm và người nhận thấy số dư tăng theo cùng kết quả hạch toán.
- Mã giao dịch và thời điểm ghi sổ liên kết hai phía.

Ví dụ người gửi chuyển 5.000.000 đồng từ tài khoản A sang tài khoản B cùng ngân hàng. Bút toán tổng quát:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 5.000.000 | |
| Tiền gửi phải trả khách hàng B | | 5.000.000 |

Đây là chuyển dịch nghĩa vụ tiền gửi giữa hai khách hàng. Tổng nghĩa vụ tiền gửi của ngân hàng không đổi nếu không có phí hoặc nghiệp vụ khác. Số dư A giảm 5.000.000 đồng; số dư B tăng 5.000.000 đồng.

### Trường hợp ghi Nợ trước, ghi Có sau

Một số quy trình có bước xử lý riêng giữa hệ thống tài khoản nguồn và hệ thống tài khoản đích. Nếu người gửi đã bị ghi Nợ nhưng người nhận chưa được ghi Có, ngân hàng phải ghi nhận khoản tiền đang chuyển hoặc khoản phải trả chờ phân bổ để giữ cân đối.

Ví dụ bút toán theo mô hình trung gian:

**Khi ghi Nợ người gửi:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 5.000.000 | |
| Tiền chuyển nội bộ chờ ghi Có/phải trả người nhận | | 5.000.000 |

**Khi ghi Có người nhận:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền chuyển nội bộ chờ ghi Có/phải trả người nhận | 5.000.000 | |
| Tiền gửi phải trả khách hàng B | | 5.000.000 |

Tài khoản trung gian là ví dụ về bản chất theo dõi khoản tiền đang chuyển; tên tài khoản và cách hạch toán cụ thể phải theo hệ thống tài khoản được ngân hàng phê duyệt. Khoản này phải có mã giao dịch, số tiền, loại tiền, thời điểm ghi Nợ và đơn vị chịu trách nhiệm xử lý.

Trong khoảng thời gian giữa hai bút toán, người gửi có thể đã bị trừ tiền còn người nhận chưa có tiền khả dụng. Trạng thái giao dịch phải là đang xử lý/chờ ghi Có, không thông báo hoàn tất. Nếu ghi Có thất bại, ngân hàng phải tiếp tục xử lý hoặc hoàn/đảo cho người gửi theo nguyên nhân và quy trình; không bỏ khoản trung gian tồn đọng.

### Trường hợp giữ tiền trước khi ghi Nợ

Nếu ngân hàng giữ tiền khi lệnh được chấp nhận:

- Số dư sổ cái người gửi chưa giảm.
- Số dư khả dụng người gửi giảm bằng số tiền giữ và các khoản liên quan.
- Khi lệnh được ghi Nợ, khoản giữ được chuyển thành ghi Nợ; không giảm khả dụng hai lần.
- Nếu lệnh bị từ chối trước ghi Nợ, giải phóng khoản giữ đúng một lần.

Ví dụ tài khoản A có số dư sổ cái 12.000.000 đồng, khách hàng tạo lệnh chuyển 4.000.000 đồng. Sau khi giữ tiền, số dư sổ cái vẫn là 12.000.000 đồng và số dư khả dụng còn 8.000.000 đồng. Khi ghi Nợ thành công, số dư sổ cái còn 8.000.000 đồng, khoản giữ được tất toán và số dư khả dụng vẫn là 8.000.000 đồng nếu không có giao dịch khác.

## 4. Thời điểm người nhận được ghi Có và sử dụng tiền

### Ghi Có tài khoản người nhận

Ngân hàng ghi Có khi tài khoản nhận đã được xác định đúng và điều kiện nhận tiền được đáp ứng. Với chuyển nội bộ ghi sổ cùng lúc, thời điểm ghi Có trùng với thời điểm ghi Nợ người gửi. Với quy trình có bước trung gian, ghi Có xảy ra sau khi khoản chuyển được phân bổ thành công vào tài khoản đích.

Chứng từ người nhận cần thể hiện mã giao dịch, số tiền, loại tiền, người chuyển theo phạm vi thông tin được phép hiển thị, thời điểm ghi Có và trạng thái. Không dùng thời điểm người gửi tạo lệnh làm thời điểm ghi Có nếu bút toán được thực hiện sau đó.

### Ghi Có không đồng nghĩa toàn bộ tiền khả dụng

Tài khoản người nhận có thể nhận được bút toán ghi Có nhưng khoản tiền bị giữ hoặc phong tỏa do:

- Tài khoản nhận đang có hạn chế giao dịch.
- Có quyết định phong tỏa hoặc nghĩa vụ pháp lý.
- Khoản tiền được nhận vào tài khoản có điều kiện sử dụng riêng.
- Giao dịch cần kiểm tra bổ sung theo chính sách hoặc quy định.

Trong các trường hợp đó, phải phân biệt số dư sổ cái tăng với số dư khả dụng. Không tự hoàn tiền cho người gửi chỉ vì người nhận chưa thể sử dụng tiền; cần căn cứ trạng thái pháp lý và quy tắc xử lý của ngân hàng.

### Tài khoản nhận không hợp lệ hoặc không thể ghi Có

Nếu tài khoản nhận đóng, không tồn tại, sai loại tiền hoặc không đủ điều kiện nhận, xử lý tùy thời điểm phát hiện:

| Thời điểm phát hiện | Hướng xử lý |
|---|---|
| Trước khi giữ/ghi Nợ | Từ chối lệnh; số dư người gửi không đổi |
| Sau khi giữ nhưng trước ghi Nợ | Từ chối và giải phóng khoản giữ; số dư sổ cái không đổi |
| Sau khi ghi Nợ, trước ghi Có | Giữ khoản tiền ở trạng thái chuyển nội bộ chờ xử lý; xác minh tài khoản nhận hoặc hoàn/đảo theo quy trình |
| Sau khi ghi Có | Xử lý theo quy định về phong tỏa, hoàn trả hoặc tra soát; không tự ghi Nợ tài khoản nhận nếu không có căn cứ |

Nếu đã ghi Có người nhận và người nhận đã sử dụng tiền, việc thu hồi không thể thực hiện bằng cách tùy tiện ghi Nợ lại tài khoản đó. Cần căn cứ thỏa thuận, quyền thu hồi, sự đồng ý hoặc quyết định hợp pháp và quy trình tra soát.

## 5. Tính phí và tác động đến số dư

Phí chuyển tiền nội bộ có thể được miễn, thu theo mức cố định, theo gói dịch vụ hoặc theo điều kiện khách hàng. Chứng từ cần tách số tiền chuyển và phí để người gửi biết tổng tiền bị trừ.

Ví dụ người gửi chuyển 5.000.000 đồng và chịu phí 2.000 đồng. Nếu thu phí cùng lúc, bút toán khái quát:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 5.002.000 | |
| Tiền gửi phải trả khách hàng B | | 5.000.000 |
| Thu nhập phí dịch vụ | | 2.000 |

Số dư người gửi giảm 5.002.000 đồng; số dư người nhận tăng 5.000.000 đồng. Nếu người nhận chịu phí, hoặc phí được thu riêng, bút toán và số tiền trừ phải phản ánh đúng lựa chọn/điều khoản đã xác nhận.

Nếu lệnh bị từ chối trước khi phát sinh phí theo điều kiện sản phẩm, không được thu phí hoàn tất. Nếu có phí xử lý hợp lệ dù giao dịch không thành công, chứng từ cần nêu căn cứ, mức phí và sự kiện phát sinh. Không tự thu phí chỉ vì khách hàng đã nhấn gửi lệnh.

## 6. Trạng thái giao dịch và thông tin cần thông báo

Trạng thái giao dịch phải phản ánh được tiền đã đi đến đâu. Không dùng một trạng thái “thành công” cho cả việc tiếp nhận lệnh và ghi Có người nhận.

| Trạng thái | Ý nghĩa | Thông tin cần thể hiện |
|---|---|---|
| Mới tạo | Khách hàng đang lập lệnh | Chưa tiếp nhận, chưa thay đổi số dư |
| Đã tiếp nhận | Ngân hàng đã nhận chỉ thị | Mã giao dịch, thời điểm tiếp nhận; chưa khẳng định ghi Nợ |
| Chờ xác thực/phê duyệt | Thiếu bước xác nhận hoặc cấp duyệt | Lý do chờ và hành động cần thiết |
| Đã giữ tiền | Tiền được dành cho lệnh | Số tiền giữ; số dư khả dụng giảm, sổ cái có thể chưa đổi |
| Đã ghi Nợ, chờ ghi Có | Tiền người gửi đã bị trừ, người nhận chưa được ghi Có | Thời điểm ghi Nợ, số tiền, mã tham chiếu và trạng thái chờ |
| Đã ghi Có người nhận | Tài khoản đích đã tăng số dư sổ cái | Thời điểm ghi Có và số tiền được nhận |
| Thành công/hoàn tất | Đạt điều kiện hoàn tất của dịch vụ | Kết quả cuối, số tiền, phí và mã giao dịch |
| Bị từ chối/thất bại | Không thể thực hiện | Lý do và tình trạng khoản giữ/bút toán |
| Chờ tra soát/chưa rõ kết quả | Chưa xác định được kết quả cuối | Mã gốc, thời điểm cập nhật và hướng xử lý |
| Đã hoàn/đảo | Tiền đã được hoàn hoặc bút toán được đảo theo căn cứ | Tham chiếu giao dịch gốc và số tiền hoàn |

### Thông báo cho người gửi

Người gửi cần biết lệnh đã được tiếp nhận hay chưa, số tiền đã giữ hay đã ghi Nợ, phí bị thu, trạng thái ghi Có người nhận và mã tham chiếu để tra soát. Nếu tiền đã ghi Nợ nhưng người nhận chưa được ghi Có, phải thông báo đang xử lý thay vì để khách hàng tưởng giao dịch thất bại và gửi lại bằng mã mới.

### Thông báo cho người nhận

Người nhận chỉ nên nhận thông báo tiền vào khi bút toán ghi Có đã thành công theo quy tắc dịch vụ. Thông báo cần nêu số tiền, loại tiền, thời điểm ghi Có và thông tin người chuyển ở mức được phép. Nếu tiền đã ghi Có nhưng đang bị phong tỏa hoặc giữ, cần hiển thị trạng thái khả dụng phù hợp.

## 7. Quy trình chuyển tiền nội bộ từ tiếp nhận đến hoàn tất

### Bước 1: Tiếp nhận chỉ thị

Ghi nhận tài khoản nguồn, tài khoản đích, tên người nhận theo yêu cầu xác minh, số tiền, loại tiền, nội dung, lựa chọn phí và mã chỉ thị. Nếu người gửi tạo nhiều lệnh, mỗi chỉ thị riêng phải có mã nhận diện riêng.

### Bước 2: Xác thực và kiểm tra quyền

Xác minh người gửi, người đại diện/ủy quyền, phương thức xác thực, hạn mức kênh và yêu cầu phê duyệt kép. Nếu không đủ quyền hoặc vượt hạn mức, từ chối hoặc chuyển cấp theo chính sách.

### Bước 3: Kiểm tra tài khoản và số dư

Kiểm tra tài khoản nguồn và tài khoản đích, trạng thái, loại tiền, số dư khả dụng, khoản giữ, phong tỏa, hạn mức thấu chi và các lệnh đang chờ. Tính tổng tiền cần trừ gồm tiền chuyển và phí mà người gửi chịu.

### Bước 4: Chấp nhận và giữ tiền nếu áp dụng

Sau khi các điều kiện đạt, ngân hàng cấp trạng thái đã tiếp nhận/chờ xử lý. Nếu quy trình giữ tiền, ghi nhận khoản giữ gắn với mã lệnh. Không ghi nhận khoản giữ như bút toán Nợ đã hoàn tất.

### Bước 5: Ghi Nợ và ghi Có

Thực hiện hai bút toán trong cùng lần hạch toán nếu hệ thống và quy trình cho phép. Nếu có bước trung gian, ghi nhận khoản chuyển chờ và theo dõi đến khi ghi Có người nhận hoặc hoàn/đảo. Cập nhật số dư theo từng bút toán, không cập nhật một phía mà bỏ phía còn lại.

### Bước 6: Xác nhận kết quả

Chỉ thông báo thành công khi đáp ứng điều kiện hoàn tất của dịch vụ. Gửi thông tin giao dịch cho người gửi và người nhận theo phạm vi dữ liệu được phép. Nếu còn chờ ghi Có hoặc kết quả chưa rõ, giữ trạng thái chờ và mã tham chiếu gốc.

### Bước 7: Đối soát

Đối chiếu chỉ thị, trạng thái, bút toán Nợ/Có, tài khoản trung gian nếu có, số dư hai bên, phí và thông báo. Các lệnh chưa rõ kết quả phải có người phụ trách và thời hạn xử lý.

## 8. Ngoại lệ thường gặp

### Tài khoản nguồn không đủ số dư khả dụng

Nếu số dư sổ cái đủ nhưng số dư khả dụng không đủ do khoản giữ hoặc phong tỏa, giao dịch phải bị từ chối hoặc yêu cầu khách hàng chọn số tiền thấp hơn theo quy tắc. Không ghi Nợ vượt số dư khả dụng trừ khi sản phẩm cho phép sử dụng thấu chi và phần hạn mức còn lại đủ.

### Tài khoản nguồn bị khóa sau khi tiếp nhận

Nếu tài khoản bị khóa trước khi ghi Nợ, kiểm tra quyết định khóa và thời điểm hiệu lực. Lệnh chưa được ghi Nợ có thể phải dừng. Nếu lệnh đã ghi Nợ trước khi khóa có hiệu lực, xử lý theo trạng thái giao dịch và căn cứ áp dụng; không tự đảo giao dịch chỉ vì tài khoản sau đó bị khóa.

### Tài khoản nhận bị khóa hoặc phong tỏa

Nếu phát hiện trước ghi Có, chuyển khoản sang trạng thái chờ xử lý hoặc hoàn/đảo theo quy tắc. Nếu đã ghi Có, số dư sổ cái người nhận có thể tăng nhưng số dư khả dụng bị hạn chế. Không tự động trả tiền cho người gửi khi không có căn cứ.

### Hai tài khoản cùng chủ sở hữu

Chuyển tiền giữa hai tài khoản của cùng một khách hàng vẫn là giao dịch giữa hai tài khoản riêng. Phải kiểm tra quyền trên cả tài khoản nguồn và tài khoản đích, điều kiện sản phẩm và hạn mức. Không bỏ qua xác thực chỉ vì tên chủ tài khoản giống nhau.

### Tài khoản nguồn và đích cùng số tài khoản

Nếu người gửi nhập chính tài khoản nguồn làm tài khoản đích, hệ thống phải áp dụng quy tắc sản phẩm: từ chối lệnh không có ý nghĩa hoặc xử lý như giao dịch không phát sinh biến động nếu được hỗ trợ. Không tạo bút toán Nợ/Có gây phí hoặc thay đổi số dư không hợp lý.

### Chuyển khác loại tiền

Nếu tài khoản nguồn và đích khác loại tiền, đây không còn là chuyển nội bộ cùng loại tiền đơn giản. Cần áp dụng nghiệp vụ quy đổi ngoại tệ, tỷ giá, phí, điều kiện pháp lý và bút toán ngoại tệ tương ứng. Chứng từ phải thể hiện số tiền nguồn, số tiền đích, tỷ giá và thời điểm áp dụng.

### Người gửi hủy lệnh

Quyền hủy phụ thuộc trạng thái và điều khoản dịch vụ. Lệnh chưa ghi Nợ có thể được hủy theo quy trình; khoản giữ phải được giải phóng. Lệnh đã ghi Nợ và ghi Có hoàn tất không thể chỉ xóa bằng thao tác hủy; cần nghiệp vụ hoàn trả hoặc chuyển tiền ngược với sự đồng ý/căn cứ phù hợp.

## 9. Phân biệt retry một lệnh với hai lệnh hợp lệ

Đây là kiểm soát quan trọng để tránh trừ tiền người gửi hai lần. Một thông điệp được gửi lại do timeout không thể tự biến thành một ý chí chuyển tiền mới.

### Một lệnh bị gửi lại

Người gửi có số dư khả dụng 20.000.000 đồng và lập một lệnh chuyển 5.000.000 đồng đến tài khoản B. Ngân hàng đã ghi Nợ và ghi Có người nhận, nhưng ứng dụng không nhận được phản hồi. Người gửi bấm gửi lại vì nghĩ lệnh chưa chạy.

Lần gửi lại phải giữ cùng mã chỉ thị hoặc khóa nhận diện nghiệp vụ của lệnh gốc. Ngân hàng tra cứu trạng thái cũ và trả kết quả; không ghi Nợ thêm 5.000.000 đồng và không ghi Có thêm cho B. Số dư người gửi còn 15.000.000 đồng, người nhận tăng 5.000.000 đồng đúng một lần.

### Hai lệnh hợp lệ cùng trừ tiền trên một tài khoản

Người gửi có số dư khả dụng 20.000.000 đồng và chủ động xác nhận hai lệnh độc lập, mỗi lệnh 5.000.000 đồng, có hai mã chỉ thị riêng. Nếu cả hai đều vượt qua xác thực, hạn mức và kiểm tra tài khoản, ngân hàng ghi Nợ tổng cộng 10.000.000 đồng và ghi Có tổng cộng 10.000.000 đồng cho các tài khoản nhận. Số dư người gửi còn 10.000.000 đồng. Đây là hai giao dịch hợp lệ.

| Dấu hiệu | Retry cùng một lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Ý chí người gửi | Một lần xác nhận, thông điệp gửi lại do timeout | Hai lần xác nhận độc lập |
| Mã chỉ thị | Cùng mã gốc | Hai mã khác nhau |
| Số lần ghi Nợ | Tối đa một lần | Mỗi lệnh một lần |
| Số lần ghi Có | Tối đa một lần cho người nhận của lệnh gốc | Mỗi lệnh một lần cho tài khoản nhận tương ứng |
| Đối soát | Tìm các lần gửi lặp và xác nhận một bộ bút toán | Đối chiếu hai chỉ thị và hai bộ bút toán riêng |

Không gộp hai lệnh riêng chỉ vì cùng tài khoản nhận, số tiền hoặc nội dung. Cũng không tạo giao dịch mới chỉ vì khách hàng bấm gửi lại cùng chỉ thị. Mã chỉ thị phải được giữ ổn định qua retry và kết quả cũ phải có thể tra cứu.

### Hai lệnh đồng thời và kiểm tra số dư

Giả sử tài khoản có 8.000.000 đồng khả dụng, khách hàng xác nhận hai lệnh riêng, mỗi lệnh 5.000.000 đồng. Nếu cả hai lệnh cùng đọc số dư 8.000.000 đồng trước khi có giao dịch nào dành chỗ, hệ thống có thể chấp nhận sai tổng 10.000.000 đồng.

Ngân hàng phải kiểm tra số dư và dành chỗ theo cách bảo đảm các lệnh đồng thời không sử dụng cùng một phần tiền. Với ví dụ này, chỉ một lệnh 5.000.000 đồng có thể được chấp nhận nếu không có thấu chi; lệnh còn lại phải bị từ chối hoặc chờ khi có đủ số dư. Nếu có thấu chi, phải tính cả hạn mức còn lại và các khoản đã giữ.

## 10. Giao dịch chưa rõ kết quả và xử lý hoàn/đảo

### Khi đã ghi Nợ nhưng chưa rõ ghi Có

Nếu người gửi đã bị ghi Nợ nhưng tài khoản người nhận chưa được xác nhận ghi Có, giao dịch phải ở trạng thái chờ xử lý/chờ tra soát. Ngân hàng cần tra cứu:

- Mã chỉ thị và mã giao dịch gốc.
- Tài khoản nguồn, tài khoản đích, số tiền và loại tiền.
- Thời điểm ghi Nợ, bút toán đối ứng và tài khoản chuyển chờ nếu có.
- Trạng thái ghi Có của tài khoản đích.
- Kết quả từ hệ thống xử lý tài khoản hoặc dịch vụ nội bộ liên quan.
- Phí đã thu và khoản giữ còn tồn tại.

Không ghi Nợ lại người gửi khi chưa biết kết quả của lệnh gốc. Không ghi Có người nhận lần hai chỉ để khớp thông báo. Nếu lệnh đã thành công, cập nhật trạng thái gốc; nếu thất bại, thực hiện hoàn/đảo theo quy trình; nếu chưa xác định, tiếp tục tra soát.

### Khi ghi Nợ thành công nhưng ghi Có thất bại

Nếu giao dịch được hạch toán qua tài khoản chuyển chờ, khoản tiền vẫn phải được theo dõi ở tài khoản này. Ngân hàng xác định nguyên nhân ghi Có thất bại: tài khoản đích không hợp lệ, tài khoản bị đóng, sai loại tiền, lỗi xử lý hoặc hạn chế pháp lý. Tùy nguyên nhân, có thể yêu cầu bổ sung thông tin, chuyển cấp kiểm soát hoặc hoàn trả cho người gửi.

Khi hoàn tiền:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền chuyển nội bộ chờ ghi Có/phải trả người nhận | 5.000.000 | |
| Tiền gửi phải trả khách hàng A | | 5.000.000 |

Bút toán này chỉ là minh họa cho mô hình đã ghi Nợ người gửi và ghi Có tài khoản chuyển chờ. Nếu giao dịch đã được ghi Có người nhận, việc thu hồi/hoàn trả phải đi theo quy trình khác và có căn cứ; không dùng bút toán hoàn trên để tự ý lấy tiền từ người nhận.

### Khi đã giữ tiền nhưng chưa ghi Nợ

Nếu lệnh thất bại trước ghi Nợ, giải phóng khoản giữ. Số dư sổ cái người gửi không đổi; số dư khả dụng tăng lại đúng số tiền giữ. Không tạo bút toán hoàn tiền nếu chưa có bút toán ghi Nợ.

### Khi người nhận đã được ghi Có nhưng không sử dụng được tiền

Nếu tài khoản người nhận bị hạn chế sau khi bút toán ghi Có, phải tách việc ghi Có khỏi khả năng sử dụng. Số dư sổ cái tăng nhưng số dư khả dụng có thể không tăng. Việc xử lý tiếp theo theo căn cứ phong tỏa/hạn chế; không tự động đảo ghi Có hoặc trả tiền về người gửi.

## 11. Đối soát cuối ngày

Đối soát chuyển tiền nội bộ phải bảo đảm mọi khoản ghi Nợ người gửi có một kết quả tương ứng: ghi Có người nhận hoặc khoản chuyển chờ có căn cứ và người chịu trách nhiệm. Không để tồn tại khoản ghi Nợ không rõ nơi đến.

### Các nguồn cần đối chiếu

1. Chỉ thị của khách hàng: mã yêu cầu, người khởi tạo, xác thực, tài khoản nguồn/đích và số tiền.
2. Trạng thái giao dịch: tiếp nhận, phê duyệt, giữ tiền, ghi Nợ, ghi Có, thất bại hoặc chờ tra soát.
3. Sổ cái/sổ phụ: bút toán Nợ tài khoản nguồn, Có tài khoản đích, phí và khoản chuyển chờ.
4. Số dư: số dư sổ cái, số dư khả dụng, khoản giữ và hạn mức sử dụng.
5. Thông báo: trạng thái đã gửi cho người gửi và người nhận có khớp với bút toán không.

### Các sai lệch cần phát hiện

- Người gửi bị ghi Nợ nhưng không có ghi Có người nhận hoặc khoản chuyển chờ tương ứng.
- Người nhận được ghi Có nhưng không có lệnh hợp lệ hoặc không có bút toán Nợ/đối ứng.
- Cùng một mã chỉ thị có nhiều lần ghi Nợ hoặc ghi Có.
- Hai mã chỉ thị riêng bị gộp thành một giao dịch.
- Khoản giữ chưa được giải phóng sau khi lệnh thất bại.
- Khoản chuyển chờ tồn tại quá thời hạn xử lý mà không có người phụ trách.
- Lệnh đã ghi Có nhưng thông báo người nhận vẫn báo chưa nhận tiền.
- Lệnh thất bại nhưng ứng dụng hiển thị thành công hoặc ngược lại.
- Phí bị thu hai lần hoặc thu sai bên chịu phí.
- Giao dịch đồng thời làm tổng ghi Nợ vượt số dư khả dụng và hạn mức được phép.

Mỗi sai lệch phải có mã vụ việc, mã chỉ thị, mã giao dịch, tài khoản, số tiền, loại tiền, thời điểm, bút toán liên quan, nguyên nhân, người xử lý và thời hạn. Không điều chỉnh số dư tổng để cân bằng; mọi hoàn/đảo phải tham chiếu giao dịch gốc và có phê duyệt phù hợp.

## 12. Khi tải giao dịch tăng cao

Trong giờ cao điểm, chuyển tiền nội bộ cần đáp ứng cả mục tiêu độ trễ và tính đúng của số dư. Ngân hàng nên đặt ngưỡng thời gian theo từng kênh và từng loại giao dịch, theo dõi p95/p99, tỷ lệ timeout, số lệnh chờ ghi Có, số khoản chuyển chờ, tỷ lệ hoàn/đảo và thời gian xử lý tra soát. Ngưỡng cụ thể phải dựa trên cam kết dịch vụ của ngân hàng, không tự áp một con số chung.

Các yêu cầu nghiệp vụ cần giữ trong mọi mức tải:

- Một chỉ thị chỉ được ghi Nợ tối đa một lần và ghi Có tối đa một lần cho tài khoản nhận tương ứng.
- Hai chỉ thị độc lập được khách hàng xác nhận phải được xử lý riêng, không gộp vì cùng số tiền/tài khoản.
- Kiểm tra số dư khả dụng, khoản giữ và hạn mức phải nhất quán khi nhiều lệnh cùng đến.
- Nếu ghi Nợ và ghi Có thực hiện cùng lần hạch toán, hai phía phải cùng thành công hoặc giao dịch không được coi là hoàn tất.
- Nếu ghi Nợ trước và ghi Có sau, khoản chuyển chờ phải cân đối, có mã tham chiếu và người chịu trách nhiệm.
- Không gửi trạng thái thành công trước khi điều kiện ghi Có/hoàn tất của dịch vụ đạt.
- Khi timeout, tra cứu mã lệnh gốc trước khi retry; không yêu cầu khách hàng tạo lệnh mới để thử lại.
- Khoản giữ phải được chuyển thành ghi Nợ hoặc giải phóng đúng một lần.
- Đối soát cuối ngày phải tìm được mọi giao dịch chưa rõ kết quả và khoản chuyển chờ tồn đọng.

Tốc độ phản hồi không được đánh đổi bằng việc ghi Nợ trước mà không theo dõi được khoản phải trả, ghi Có trùng hoặc cho phép hai lệnh đồng thời dùng cùng một phần số dư. Nếu hệ thống đang chậm, cần thông báo trạng thái đang xử lý và cho phép tra cứu bằng mã giao dịch gốc.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra thời điểm trừ tiền, thời điểm ghi Có, trạng thái khả dụng và khả năng đối soát. Thời hạn xử lý, hạn mức, ngưỡng phê duyệt và thời điểm hiệu lực phải theo chính sách sản phẩm của ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| IT-01 | Khách hàng mới nhập lệnh, chưa gửi | Không thay đổi số dư sổ cái hoặc khả dụng |
| IT-02 | Lệnh đã tiếp nhận nhưng còn chờ xác thực/phê duyệt | Có mã giao dịch và trạng thái chờ; chưa ghi Nợ nếu chưa qua điều kiện |
| IT-03 | Lệnh được giữ tiền nhưng chưa ghi Nợ | Số dư sổ cái không đổi; số dư khả dụng giảm đúng khoản giữ |
| IT-04 | Lệnh bị từ chối sau khi đã giữ tiền | Giải phóng khoản giữ đúng một lần; số dư sổ cái không đổi |
| IT-05 | Chuyển nội bộ ghi Nợ/Có trong cùng lần hạch toán | Hai bút toán thành công cùng nhau; nếu một phía không ghi được thì không báo hoàn tất |
| IT-06 | Chuyển 5 triệu từ A sang B cùng ngân hàng | A giảm 5 triệu, B tăng 5 triệu và tổng nghĩa vụ tiền gửi không đổi nếu không có phí |
| IT-07 | Ghi Nợ trước, ghi Có sau | Khoản chuyển chờ/phải trả được ghi nhận cân đối; trạng thái là đang xử lý |
| IT-08 | Ghi Có người nhận thành công | Số dư sổ cái người nhận tăng đúng số tiền; có mã và thời điểm ghi Có |
| IT-09 | Tài khoản nhận bị phong tỏa nhưng đã ghi Có hợp lệ | Số dư sổ cái tăng; số dư khả dụng phản ánh hạn chế; không tự hoàn tiền |
| IT-10 | Tài khoản nhận không hợp lệ được phát hiện trước ghi Nợ | Từ chối lệnh; số dư người gửi không đổi |
| IT-11 | Tài khoản nhận không hợp lệ được phát hiện sau ghi Nợ | Theo dõi khoản chuyển chờ và xử lý/hoàn theo quy trình; không để tiền mất dấu |
| IT-12 | Người gửi không đủ số dư khả dụng và không có thấu chi | Từ chối hoặc yêu cầu số tiền thấp hơn; không ghi Nợ vượt khả năng |
| IT-13 | Người gửi có thấu chi còn hiệu lực | Chỉ chấp nhận trong hạn mức còn lại và phạm vi sản phẩm |
| IT-14 | Lệnh vượt hạn mức giao dịch hoặc thiếu cấp phê duyệt | Chờ phê duyệt bổ sung hoặc từ chối; không ghi Nợ trước điều kiện |
| IT-15 | Phí 2.000 đồng do người gửi chịu trên lệnh 5 triệu | Người gửi giảm 5.002.000; người nhận tăng 5.000.000; phí ghi nhận riêng |
| IT-16 | Một lệnh chuyển tiền gửi lại cùng mã sau timeout | Trả trạng thái lệnh gốc; chỉ một lần ghi Nợ và một lần ghi Có |
| IT-17 | Hai lệnh riêng cùng tài khoản nhận và cùng số tiền | Hai mã độc lập; ghi Nợ/Có hai lần nếu cả hai đủ điều kiện |
| IT-18 | Hai lệnh đồng thời có tổng vượt số dư khả dụng | Không chấp nhận cả hai dựa trên cùng số dư cũ; tổng cam kết không vượt số tiền được phép |
| IT-19 | Đã ghi Nợ nhưng chưa ghi Có người nhận | Hiển thị đang xử lý; theo dõi khoản chuyển chờ; không báo thành công |
| IT-20 | Ghi Có thất bại sau khi đã ghi Nợ | Xử lý nguyên nhân và hoàn/đảo theo quy trình, tham chiếu lệnh gốc |
| IT-21 | Giao dịch đã ghi Có nhưng người nhận bị hạn chế sử dụng | Tách trạng thái ghi Có và khả dụng; không tự đảo |
| IT-22 | Người gửi hủy lệnh trước ghi Nợ | Hủy theo quyền; giải phóng khoản giữ nếu có |
| IT-23 | Người gửi yêu cầu hủy sau khi đã ghi Có hoàn tất | Không xóa giao dịch; xử lý hoàn trả bằng giao dịch riêng có căn cứ |
| IT-24 | Giao dịch chưa rõ kết quả cuối ngày | Có mã tra soát, người phụ trách, số tiền và thời hạn xử lý |
| IT-25 | Tải cao gây timeout | Giữ mã lệnh; retry không tạo bút toán mới; số dư hai bên được đối soát |
| IT-26 | Đối soát cuối ngày | Mỗi ghi Nợ có ghi Có tương ứng hoặc khoản chuyển chờ cân đối; không có ghi Nợ/Có trùng |

Một ca nghiệm thu cần kiểm tra mã chỉ thị, người khởi tạo/phê duyệt, tài khoản nguồn và đích, số dư sổ cái, số dư khả dụng, khoản giữ, hạn mức, phí, thời điểm ghi Nợ, thời điểm ghi Có, trạng thái cuối và bút toán đối ứng. Nếu có bước trung gian, phải kiểm tra số dư tài khoản chuyển chờ và thời hạn tồn đọng.

## 14. Những lỗi nghiệp vụ cần tránh

- Coi thời điểm tiếp nhận lệnh là thời điểm đã ghi Nợ.
- Coi việc ghi Nợ người gửi là bằng chứng người nhận đã được ghi Có.
- Coi ghi Có là luôn có thể sử dụng ngay dù tài khoản nhận đang bị phong tỏa.
- Giảm số dư khả dụng hai lần khi chuyển khoản giữ thành bút toán ghi Nợ.
- Ghi Nợ người gửi nhưng không ghi Có người nhận hoặc không theo dõi khoản chuyển chờ.
- Báo thành công khi mới gửi thông điệp hoặc chưa có bằng chứng ghi Có.
- Hoàn tiền khi giao dịch chưa rõ kết quả hoặc khi người nhận đã được ghi Có hợp lệ.
- Ghi Nợ hai lần cho một chỉ thị bị gửi lại do timeout.
- Gộp hai chỉ thị riêng thành một giao dịch chỉ vì cùng số tiền và người nhận.
- Cho hai lệnh đồng thời cùng sử dụng một phần số dư khả dụng.
- Thu phí sai bên chịu phí hoặc thu phí hai lần.
- Dùng ngày khởi tạo thay cho ngày ghi sổ/ngày giá trị.
- Để khoản chuyển chờ không có người xử lý hoặc không được đối soát cuối ngày.
- Chỉ kiểm tra số dư tài khoản khách hàng mà không kiểm tra bút toán và khoản trung gian.

Chuyển tiền nội bộ đạt yêu cầu khi ngân hàng xác định rõ thời điểm tiếp nhận, giữ tiền, ghi Nợ và ghi Có; bảo đảm số dư người gửi và người nhận phản ánh đúng từng bút toán; thông báo trạng thái đúng thực tế; đồng thời truy vết được mọi khoản chờ hoặc giao dịch chưa rõ kết quả bằng mã chỉ thị gốc.
