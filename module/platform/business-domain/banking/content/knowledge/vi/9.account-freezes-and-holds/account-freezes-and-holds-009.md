# Phí và lãi phát sinh khi tài khoản bị hạn chế sử dụng

Tài khoản bị hạn chế sử dụng không có nghĩa mọi nghĩa vụ tài chính gắn với tài khoản đều tự dừng. Trong thời gian bị phong tỏa, giữ chỗ hoặc khóa một số loại giao dịch, phí quản lý có thể tiếp tục đến kỳ thu, lãi tiền gửi có thể tiếp tục phát sinh, lãi thấu chi hoặc khoản vay liên kết có thể tiếp tục tính, trong khi ngân hàng lại không được phép ghi Nợ hoặc thu tiền từ phần số dư bị hạn chế.

Vì vậy, cần tách ba câu hỏi nghiệp vụ:

1. **Khoản phí hoặc lãi có phát sinh theo hợp đồng và sản phẩm không?**
2. **Ngân hàng có được ghi nhận, ghi Nợ hoặc thu khoản đó từ tài khoản đang bị hạn chế không?**
3. **Nếu chưa thể thu hoặc trả, khoản tiền được theo dõi ở đâu và được xử lý thế nào khi hạn chế được gỡ?**

Một khoản phí có thể đã phát sinh nhưng chưa được thu. Lãi tiền gửi có thể đã được tính nhưng chưa được trả. Lãi thấu chi có thể tiếp tục tăng dù tài khoản bị khóa ghi Nợ. Việc phong tỏa số dư không tự động xóa nghĩa vụ, cũng không tự động cho phép ngân hàng lấy tiền bị phong tỏa để thu phí.

Bài này tập trung vào phí và lãi trong thời gian tài khoản bị hạn chế, cách xác định số dư và bút toán, quyền thu/chi, các trường hợp ngoại lệ và tiêu chí nghiệm thu. Mọi khoản thu phải có căn cứ từ hợp đồng, biểu phí, ủy quyền hoặc quy định áp dụng; phạm vi của quyết định phong tỏa và chính sách sản phẩm có thể làm thay đổi cách xử lý.

## 1. Phân biệt các hình thức hạn chế tài khoản

Không phải mọi trạng thái hạn chế đều có cùng tác động. Trước khi tính hoặc thu phí/lãi, ngân hàng cần xác định loại hạn chế, phạm vi số tiền và loại giao dịch bị chặn.

| Hình thức | Bản chất nghiệp vụ | Tác động điển hình đến số dư |
|---|---|---|
| Phong tỏa toàn bộ | Một căn cứ hợp lệ hạn chế việc sử dụng toàn bộ hoặc phần lớn số dư theo phạm vi được nêu. | Số dư sổ cái vẫn được theo dõi; số dư khả dụng có thể bằng không. Việc ghi Nợ/Ghi Có phải theo đúng phạm vi quyết định. |
| Phong tỏa một phần | Chỉ một khoản tiền xác định bị hạn chế. | Phần bị phong tỏa không khả dụng; phần còn lại có thể sử dụng nếu không có hạn chế khác. |
| Giữ chỗ giao dịch | Dành riêng tiền cho một giao dịch đã được tiếp nhận hoặc cấp phép nhưng chưa quyết toán. | Số dư khả dụng giảm; số dư sổ cái thường chưa đổi chỉ vì thao tác giữ chỗ. |
| Khóa ghi Nợ | Chặn rút tiền, chuyển tiền đi hoặc các khoản ghi Nợ mới. | Có thể vẫn nhận tiền Ghi Có, trả lãi hoặc xử lý bút toán được phép. |
| Khóa ghi Có | Chặn nhận tiền hoặc một số khoản Ghi Có theo căn cứ áp dụng. | Không mặc nhiên chặn mọi khoản Ghi Nợ; phải xét riêng quyền và quyết định. |
| Tạm ngừng một kênh | Chặn giao dịch qua thẻ, ngân hàng điện tử, API hoặc kênh cụ thể. | Tài khoản có thể vẫn hoạt động qua kênh khác nếu được phép. |
| Hạn chế do trạng thái hồ sơ | Tài khoản hoặc khách hàng cần cập nhật thông tin, xác minh hoặc rà soát. | Một số giao dịch bị chặn; phạm vi phụ thuộc chính sách và quy định. |

Một giao dịch giữ chỗ không giống phong tỏa theo quyết định. Giữ chỗ thường gắn với một lệnh cụ thể, có số tiền và thời hạn xử lý; phong tỏa có thể áp dụng cho một khoản tiền hoặc toàn bộ tài khoản theo căn cứ riêng. Khóa ghi Nợ cũng không nhất thiết ngăn ngân hàng ghi Có lãi hoặc nhận khoản hoàn trả.

### 1.1. Số dư sổ cái và số dư khả dụng trong thời gian hạn chế

Số dư sổ cái phản ánh các bút toán đã được ghi nhận. Số dư khả dụng phản ánh phần tiền có thể sử dụng sau khi trừ giữ chỗ, phong tỏa và nghĩa vụ đã cam kết chưa được phản ánh đầy đủ.

Công thức khái quát:

Số dư khả dụng = Số dư sổ cái - Tiền giữ chỗ - Tiền phong tỏa - Khoản ghi Nợ đã cam kết chưa nằm trong giữ chỗ/phong tỏa + Hạn mức thấu chi được phép.

Không trừ cùng một nghĩa vụ hai lần. Nếu một khoản chuyển tiền 5 triệu đồng đã được giữ chỗ, không tiếp tục trừ thêm 5 triệu đồng như một khoản ghi Nợ chờ nếu hai khoản này đại diện cho cùng một giao dịch.

### 1.2. Hạn chế có thể chỉ áp dụng với một phần tiền

Ví dụ tài khoản có 100 triệu đồng, trong đó 30 triệu đồng bị phong tỏa và 10 triệu đồng đang giữ chỗ cho một lệnh thanh toán. Nếu không có hạn chế khác, số dư khả dụng tối đa còn 60 triệu đồng. Việc thu một khoản phí hợp lệ 20.000 đồng cần kiểm tra:

- Phí có phát sinh và đến hạn theo hợp đồng không?
- Phạm vi phong tỏa có cấm ghi Nợ khoản phí này không?
- Khoản giữ chỗ có còn hiệu lực và có ưu tiên xử lý không?
- Phần 60 triệu đồng còn lại có đủ để thu phí không?
- Có ủy quyền hoặc quyền khấu trừ hợp lệ không?

Không được tự động lấy 20.000 đồng từ 30 triệu đồng bị phong tỏa chỉ vì tổng số dư sổ cái đủ tiền. Cũng không được mặc định phong tỏa 30 triệu đồng khiến toàn bộ tài khoản không thể thu bất kỳ khoản phí nào nếu quyết định chỉ hạn chế đúng phần đó và phần tiền còn lại vẫn được phép sử dụng.

## 2. Hồ sơ và căn cứ xác định phí, lãi

Trước khi tính hoặc thu khoản phí/lãi, cần xác định đúng sản phẩm, điều khoản và trạng thái hạn chế.

| Hồ sơ | Nội dung cần kiểm tra | Vai trò |
|---|---|---|
| Hồ sơ khách hàng và tài khoản | Chủ tài khoản, loại tài khoản, đồng tiền, trạng thái và ngày mở. | Xác định chủ thể và sản phẩm chịu phí/lãi. |
| Hợp đồng/điều khoản sản phẩm | Phí quản lý, lãi suất, cách tính lãi, quyền khấu trừ, điều kiện miễn/giảm, thời điểm thu/trả. | Xác định nghĩa vụ tài chính có phát sinh hay không. |
| Biểu phí và phiên bản áp dụng | Loại phí, phạm vi, ngày hiệu lực, kỳ tính phí, điều kiện thu và hoàn. | Chọn đúng mức phí tại sự kiện nghiệp vụ. |
| Hồ sơ tiền gửi | Số tiền gốc, kỳ hạn, lãi suất, ngày giá trị, tái tục và điều kiện rút trước hạn. | Tính lãi Có trong thời gian bị hạn chế. |
| Hồ sơ thấu chi/khoản vay | Hạn mức, dư nợ, lãi suất, lịch trả nợ, tài khoản thu nợ và quyền khấu trừ. | Tính lãi Nợ và nghĩa vụ trả nợ. |
| Quyết định phong tỏa/hạn chế | Cơ quan hoặc chủ thể ban hành, căn cứ, số tiền, phạm vi, loại giao dịch và thời hạn. | Xác định khoản nào được giữ, ghi Nợ, Ghi Có hoặc trả. |
| Hồ sơ giữ chỗ | Mã lệnh, số tiền, thời điểm giữ, thời hạn, trạng thái và giao dịch gốc. | Phân biệt giữ chỗ với bút toán ghi Nợ. |
| Hồ sơ ủy quyền | Chỉ thị trích nợ, quyền khấu trừ, thời hạn và phạm vi. | Xác định ngân hàng có được thu khoản phải trả từ tài khoản không. |
| Hồ sơ bút toán | Tài khoản Nợ/Có, số tiền, đồng tiền, ngày hạch toán, ngày giá trị và mã tham chiếu. | Chứng minh khoản phí/lãi đã được ghi nhận hoặc thu/trả. |

Cần lưu riêng ngày phát sinh nghĩa vụ, ngày đến hạn, ngày ghi nhận kế toán và ngày thực thu/thực trả. Bốn mốc này có thể khác nhau.

## 3. Nguyên tắc tính phí và lãi khi tài khoản bị hạn chế

### 3.1. Hạn chế không tự động làm dừng phí/lãi

Nếu hợp đồng quy định phí quản lý tài khoản được thu hàng tháng và điều kiện thu vẫn được đáp ứng, khoản phí có thể tiếp tục phát sinh trong thời gian tài khoản bị khóa ghi Nợ. Tuy nhiên, việc khoản phí đã phát sinh không có nghĩa ngân hàng được phép trích tiền từ phần bị phong tỏa.

Tương tự, lãi tiền gửi có thể tiếp tục tính trên số dư chịu lãi theo hợp đồng. Lãi thấu chi hoặc lãi vay có thể tiếp tục phát sinh trên dư nợ thực tế. Hạn chế sử dụng tài khoản không mặc nhiên sửa đổi hợp đồng tiền gửi hoặc hợp đồng tín dụng.

### 3.2. Phải xét đúng điều kiện sản phẩm

Một số sản phẩm có điều khoản miễn phí khi tài khoản bị tạm ngừng theo yêu cầu ngân hàng; sản phẩm khác vẫn tính phí duy trì. Một số khoản tiền gửi có thể tiếp tục hưởng lãi trong thời gian phong tỏa; khoản tiền khác có thể có điều kiện lãi riêng. Vì vậy, ngân hàng phải kiểm tra đúng phiên bản sản phẩm và biểu phí gắn với hợp đồng.

Không được áp dụng một quy tắc chung cho tất cả tài khoản. Cũng không được tự miễn phí hoặc ngừng tính lãi chỉ vì tài khoản đang có trạng thái hạn chế.

### 3.3. Phát sinh nghĩa vụ khác với được phép thu tiền

Đây là nguyên tắc trọng tâm:

| Câu hỏi | Cách xác định |
|---|---|
| Phí/lãi có phát sinh không? | Theo hợp đồng, biểu phí, số dư chịu lãi, kỳ tính và sự kiện nghiệp vụ. |
| Đã đến hạn chưa? | Theo ngày đến hạn hoặc lịch thu/trả của sản phẩm. |
| Có được ghi Nợ tài khoản không? | Theo quyền khấu trừ, ủy quyền và phạm vi hạn chế. |
| Có được lấy tiền từ phần bị phong tỏa không? | Chỉ khi căn cứ phong tỏa và quy định áp dụng cho phép. |
| Nếu chưa thu được thì sao? | Theo dõi khoản phải thu hoặc trạng thái chờ thu theo chính sách; không giả lập đã thu. |
| Nếu lãi phải trả chưa được chuyển đi thì sao? | Ghi nhận nghĩa vụ phải trả và xử lý Ghi Có theo phạm vi được phép. |

Ngân hàng có thể phải tiếp tục tính một khoản lãi Nợ nhưng không thể trích tiền từ tài khoản đang bị cấm ghi Nợ. Khi đó dư nợ hoặc khoản phải thu tăng theo hợp đồng, và khách hàng vẫn có nghĩa vụ thanh toán theo điều kiện áp dụng.

## 4. Phí quản lý và phí dịch vụ định kỳ

### 4.1. Phí quản lý tài khoản

Phí quản lý có thể được tính theo tháng, quý, năm hoặc theo gói dịch vụ. Khi tài khoản bị hạn chế giữa kỳ, cần xác định:

- Phí được tính cho toàn kỳ hay theo thời gian sử dụng?
- Điều khoản có miễn phí khi ngân hàng khóa tài khoản hoặc khi khách hàng không thể sử dụng dịch vụ không?
- Ngày xác định điều kiện miễn/giảm là ngày đầu kỳ, cuối kỳ hay ngày chốt?
- Phí được ghi nhận vào ngày nào và thu vào ngày nào?
- Nếu không thu được do hạn chế ghi Nợ, có được chuyển thành khoản phải thu không?

Ví dụ, phí quản lý tháng là 30.000 đồng, kỳ tính phí từ ngày 01 đến ngày cuối tháng. Tài khoản bị khóa ghi Nợ từ ngày 10 đến ngày 20. Nếu biểu phí quy định phí tháng thu cố định và không có điều khoản miễn trong trường hợp này, phí có thể vẫn phát sinh đủ 30.000 đồng. Nếu điều khoản quy định miễn phí khi tài khoản bị ngân hàng khóa liên tục trên một ngưỡng ngày, phải áp dụng điều kiện đó. Không tự tính phí theo tỷ lệ 10/30 hoặc 20/30 nếu biểu phí không cho phép.

### 4.2. Phí gói dịch vụ và dịch vụ liên kết

Tài khoản có thể đi kèm thẻ, SMS, ngân hàng điện tử, chuyển tiền định kỳ hoặc dịch vụ thu hộ. Khi một kênh bị khóa, các dịch vụ khác có thể vẫn hoạt động và phí vẫn phát sinh. Ví dụ, khóa thẻ do mất thẻ không đồng nghĩa đóng gói tài khoản; phí quản lý gói vẫn có thể tiếp tục theo hợp đồng.

Ngược lại, nếu ngân hàng ngừng toàn bộ dịch vụ thuộc gói theo quyết định, cần xác định thời điểm ngừng cung cấp và chính sách hoàn/miễn phí. Hồ sơ phải lưu dịch vụ nào bị ngừng, dịch vụ nào còn hoạt động và thời điểm hiệu lực.

### 4.3. Phí giao dịch bị từ chối

Phí giao dịch chỉ được thu khi có căn cứ về sự kiện tính phí trong biểu phí. Nếu lệnh chuyển tiền bị từ chối trước khi ngân hàng cung cấp dịch vụ tính phí, không tự động thu phí chuyển tiền thành công. Nếu biểu phí có khoản phí xử lý lệnh hoặc phí tra soát riêng và điều kiện thu đã xảy ra, khoản đó có thể phát sinh dù giao dịch gốc bị từ chối.

Phải phân biệt phí chuyển tiền, phí xử lý, phí tra soát, phí hoàn trả và phí do ngân hàng trung gian thu. Không gom tất cả thành một khoản “phí giao dịch” không có căn cứ.

## 5. Lãi tiền gửi khi tài khoản hoặc khoản tiền bị phong tỏa

### 5.1. Tiền gửi thanh toán

Nếu tài khoản thanh toán được hưởng lãi trên số dư, ngân hàng cần xác định số dư chịu lãi theo hợp đồng. Một khoản giữ chỗ thường làm giảm số dư khả dụng nhưng chưa chắc làm giảm số dư sổ cái; vì vậy, tác động đến lãi phụ thuộc sản phẩm tính lãi trên số dư sổ cái, số dư cuối ngày hay số dư khả dụng.

Nếu tài khoản bị phong tỏa một phần, cần xác định hợp đồng có loại phần tiền phong tỏa khỏi số dư chịu lãi không. Không tự mặc định tiền phong tỏa luôn được hưởng lãi hoặc luôn bị loại khỏi phép tính. Phải căn cứ điều khoản tiền gửi và bản chất của khoản hạn chế.

### 5.2. Tiền gửi có kỳ hạn bị phong tỏa

Nếu khoản tiền gửi có kỳ hạn được dùng làm tài sản bảo đảm hoặc bị phong tỏa theo căn cứ hợp lệ, việc hạn chế rút tiền không tự động làm chấm dứt kỳ hạn hay lãi suất đã thỏa thuận. Ngân hàng tiếp tục tính lãi theo hợp đồng nếu không có điều khoản hoặc căn cứ khác.

Khi đáo hạn trong thời gian phong tỏa, cần phân biệt:

- Tiền gốc và lãi có được tự động tái tục không?
- Có được chuyển gốc/lãi sang tài khoản thanh toán đang bị hạn chế không?
- Quyết định phong tỏa có áp dụng cả tiền gốc và lãi phát sinh không?
- Có được trả lãi nhưng giữ lại gốc, hay cả hai đều phải giữ?
- Nếu lãi được nhập gốc, khoản tăng thêm có thuộc phạm vi phong tỏa không?

Không được giải tỏa khoản tiền gửi chỉ vì đã đến ngày đáo hạn nếu căn cứ phong tỏa vẫn còn hiệu lực. Ngược lại, không được giữ phần tiền ngoài phạm vi quyết định nếu không có căn cứ.

### 5.3. Lãi đã phát sinh nhưng chưa được trả

Lãi có thể được tính hàng ngày nhưng chỉ ghi Có vào ngày định kỳ. Nếu tài khoản bị khóa ghi Nợ hoặc phong tỏa, ngân hàng cần tiếp tục ghi nhận lãi phải trả theo hợp đồng. Việc lãi được ghi Có vào tài khoản hay chuyển sang khoản phải trả chờ xử lý phụ thuộc quyền Ghi Có và phạm vi hạn chế.

Ví dụ, tiền gửi có lãi 500.000 đồng đến kỳ trả trong thời gian tài khoản bị hạn chế. Ngân hàng phải xác định lãi đã phát sinh, ghi nhận khoản phải trả 500.000 đồng và xử lý việc ghi Có theo phạm vi quyết định. Nếu được phép Ghi Có vào tài khoản bị phong tỏa, số tiền có thể tăng số dư nhưng vẫn bị hạn chế sử dụng. Không chuyển sang tài khoản khác của khách hàng nếu không có chỉ thị hoặc căn cứ hợp lệ.

## 6. Lãi thấu chi và lãi khoản vay liên kết

### 6.1. Lãi thấu chi

Nếu tài khoản có số dư âm theo hạn mức thấu chi, lãi Nợ thường được tính trên dư nợ thực tế theo hợp đồng. Khóa ghi Nợ không làm dư nợ biến mất. Nếu ngân hàng không cho phép phát sinh thêm thấu chi trong thời gian hạn chế, cần chặn giao dịch mới làm tăng dư nợ, nhưng lãi trên dư nợ hiện hữu vẫn có thể tiếp tục tính.

Cần phân biệt:

- Dư nợ gốc đã phát sinh trước khi hạn chế.
- Lãi đã phát sinh nhưng chưa thu.
- Phí liên quan đến hạn mức hoặc thấu chi.
- Giao dịch mới bị từ chối do tài khoản bị khóa.
- Khoản thu nợ tự động đã được ủy quyền trước đó.

Không được tính lãi trên khoản giao dịch mới bị từ chối vì giao dịch đó không tạo dư nợ. Nếu một khoản ghi Nợ đã được chấp nhận trước khi khóa và làm tăng dư nợ, cần xử lý theo trạng thái thực tế.

### 6.2. Khoản vay thu nợ qua tài khoản bị hạn chế

Một tài khoản thanh toán có thể là tài khoản trích nợ trả góp. Nếu tài khoản bị phong tỏa hoặc khóa ghi Nợ, lệnh thu nợ tự động có thể không thực hiện được. Ngân hàng phải xác định:

- Quyết định hạn chế có cho phép thu nợ theo hợp đồng không?
- Ủy quyền trích nợ còn hiệu lực không?
- Khoản thu nợ đến hạn có thể lấy từ phần số dư không bị phong tỏa không?
- Nếu không thu được, khoản nợ chuyển sang trạng thái quá hạn vào ngày nào?
- Khách hàng có phương thức thanh toán thay thế không?

Việc tài khoản bị hạn chế không tự động gia hạn kỳ trả nợ hoặc miễn lãi. Tuy nhiên, ngân hàng phải tuân thủ phạm vi pháp lý của quyết định phong tỏa và điều khoản hợp đồng, không tự ý trích từ phần tiền bị cấm sử dụng.

### 6.3. Phí và lãi khi ngân hàng không thể thu nợ

Nếu đến hạn nhưng không thể trích tiền do tài khoản bị hạn chế, ngân hàng ghi nhận kết quả thu nợ thất bại theo lý do thực tế. Lãi tiếp tục được tính theo hợp đồng; phí chậm trả hoặc lãi quá hạn chỉ áp dụng khi điều kiện hợp đồng và quy định có liên quan được đáp ứng.

Không được tự động áp phí phạt chỉ vì giao dịch thu nợ thất bại nếu nguyên nhân và điều khoản không cho phép. Hồ sơ phải phân biệt khách hàng không có đủ tiền, tài khoản bị hạn chế theo quyết định, ủy quyền đã hết hạn hoặc lỗi xử lý của ngân hàng.

## 7. Phí giao dịch và phí tra soát trong thời gian hạn chế

### 7.1. Lệnh mới bị chặn

Nếu khách hàng cố tạo lệnh chuyển tiền khi tài khoản đang khóa ghi Nợ, ngân hàng phải từ chối trước khi tạo giao dịch kinh tế. Phí chuyển tiền thành công không được thu nếu giao dịch chưa được thực hiện và biểu phí không có khoản phí từ chối riêng.

Nếu ngân hàng cung cấp dịch vụ kiểm tra hoặc tra soát có thu phí theo biểu phí, cần xác định khách hàng đã yêu cầu dịch vụ đó chưa và điều kiện thu đã xảy ra chưa.

### 7.2. Lệnh đã được chấp nhận trước khi hạn chế

Lệnh đã được chấp nhận hợp lệ trước thời điểm hạn chế có thể tiếp tục xử lý. Phí của lệnh được xác định theo sự kiện khóa phí đã công bố cho kênh. Nếu lệnh đã bị giữ chỗ hoặc ghi Nợ, ngân hàng cần tra cứu trạng thái và quyết toán theo giao dịch gốc.

Không được lấy thời điểm hạn chế được kích hoạt sau đó để tự động thay đổi phí của lệnh đã được chấp nhận hợp lệ. Cũng không được coi mọi lệnh đã lập là đã được chấp nhận: cần phân biệt đã nhập, đã duyệt, đã tiếp nhận và đã gửi ra mạng.

### 7.3. Phí trả lại hoặc hoàn tiền

Nếu giao dịch bị ngân hàng nhận từ chối và trả lại, phí ban đầu được hoàn hay không phụ thuộc biểu phí và điều khoản tuyến thanh toán. Phí trả lại của ngân hàng trung gian có thể được khấu trừ nếu có căn cứ. Phải thể hiện số tiền chuyển, phí ban đầu, phí hoàn/trả lại và số tiền thực nhận.

Nếu tài khoản đang bị phong tỏa, khoản hoàn tiền có thể được Ghi Có vào tài khoản nhưng vẫn bị hạn chế sử dụng. Không được chuyển khoản hoàn sang tài khoản khác chỉ để tránh phạm vi phong tỏa.

## 8. Thu phí từ tài khoản bị hạn chế: điều kiện và giới hạn

Đây là điểm cần kiểm soát chặt. Ngân hàng có thể có quyền thu phí theo hợp đồng nhưng quyền đó vẫn phải được đối chiếu với quyết định phong tỏa, ủy quyền và quy định áp dụng.

### 8.1. Ma trận quyền thu

| Trạng thái tài khoản | Phí đã phát sinh | Có thể ghi Nợ/thu? | Cách xử lý |
|---|---|---|---|
| Hoạt động bình thường | Đến hạn, đủ căn cứ | Có thể, nếu hợp đồng/ủy quyền cho phép và đủ số dư. | Thu và hạch toán theo quy trình. |
| Khóa một kênh nhưng kênh khác còn hoạt động | Phí quản lý hợp lệ | Có thể từ nguồn được phép; không dùng kênh bị khóa để thực hiện giao dịch mới. | Kiểm tra phạm vi khóa và quyền khấu trừ. |
| Khóa ghi Nợ toàn bộ | Phí đến hạn | Chưa chắc được phép thu. | Ghi nhận nghĩa vụ nếu chính sách cho phép; chờ gỡ hạn chế hoặc phương thức thanh toán hợp lệ. |
| Phong tỏa một phần | Phí đến hạn | Có thể thu từ phần không bị phong tỏa nếu quyết định và hợp đồng cho phép. | Kiểm tra số dư khả dụng ngoài phần bị phong tỏa. |
| Phong tỏa toàn bộ | Phí đến hạn | Không tự động thu từ phần bị phong tỏa. | Theo dõi khoản phải thu/chờ xử lý; chỉ thu khi có căn cứ cho phép. |
| Giữ chỗ giao dịch | Phí của chính giao dịch | Theo quy tắc phí và trạng thái lệnh. | Không thu phí lần hai do retry; chỉ thu khi sự kiện tính phí đã xảy ra. |
| Tài khoản âm/thấu chi | Phí đến hạn | Chỉ thu nếu hợp đồng cho phép và hạn mức còn hiệu lực. | Không tạo thấu chi vượt hạn mức hoặc trái điều khoản. |

### 8.2. Quyền khấu trừ theo hợp đồng

Nếu hợp đồng cho phép ngân hàng khấu trừ phí từ tài khoản, cần xác định quyền đó có áp dụng với tài khoản đang bị phong tỏa hay không. Quyền khấu trừ theo hợp đồng không mặc nhiên vượt qua quyết định của cơ quan có thẩm quyền. Phải kiểm tra phạm vi, thứ tự ưu tiên và quy định liên quan trước khi ghi Nợ.

Nếu ngân hàng được phép thu phí từ phần số dư không bị phong tỏa, bút toán phải trỏ đến phần tiền đó và không làm giảm khoản bị phong tỏa. Nếu không được phép thu, cần ghi nhận khoản phải thu hoặc trạng thái chờ thu theo chính sách kế toán.

### 8.3. Không được tự tạo số dư âm để thu phí

Nếu tài khoản không có thấu chi hoặc hạn mức đã hết, ngân hàng không được tự ghi Nợ phí khiến tài khoản chuyển sang số dư âm chỉ để đóng khoản phải thu. Cần dùng phương thức thu khác được thỏa thuận, yêu cầu khách hàng nộp tiền hoặc xử lý khoản phải thu theo quy định.

### 8.4. Miễn/giảm phí và phê duyệt

Nếu ngân hàng quyết định miễn/giảm phí do tài khoản bị hạn chế bởi lỗi của ngân hàng hoặc theo chính sách khách hàng, cần lưu căn cứ, số tiền miễn, thời kỳ áp dụng và người phê duyệt. Không xóa lịch sử phí đã phát sinh; cần có bút toán giảm/hoàn phí tương ứng.

## 9. Bút toán minh họa trong thời gian hạn chế

Tên tài khoản kế toán cụ thể phụ thuộc hệ thống tài khoản của ngân hàng. Các ví dụ dưới đây chỉ minh họa quan hệ Nợ/Có và phải được điều chỉnh theo chính sách kế toán.

### 9.1. Phí quản lý phát sinh nhưng chưa thể thu

Giả sử phí quản lý 30.000 đồng đến hạn. Tài khoản bị khóa ghi Nợ toàn bộ và quyết định không cho phép thu từ số dư đang bị phong tỏa. Nếu chính sách kế toán yêu cầu ghi nhận khoản phải thu khi phí đủ điều kiện:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Phải thu phí dịch vụ khách hàng | 30.000 |  |
| Thu nhập phí dịch vụ |  | 30.000 |

Không ghi Nợ nghĩa vụ tiền gửi khách hàng tại thời điểm này vì chưa được phép thu. Khi hạn chế được gỡ và khách hàng còn nghĩa vụ phải trả, nếu được phép thu:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng | 30.000 |  |
| Phải thu phí dịch vụ khách hàng |  | 30.000 |

Nếu chính sách kế toán chỉ cho phép ghi nhận doanh thu khi thu hoặc khi đáp ứng điều kiện khác, thời điểm ghi nhận phải theo chính sách đó. Không tự áp dụng bút toán phải thu trong mọi trường hợp.

### 9.2. Lãi tiền gửi phát sinh trong thời gian phong tỏa

Giả sử lãi tiền gửi 500.000 đồng đã phát sinh theo hợp đồng nhưng chưa đến ngày trả. Bút toán minh họa ghi nhận chi phí lãi và khoản phải trả:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Chi phí lãi tiền gửi | 500.000 |  |
| Khoản phải trả lãi tiền gửi |  | 500.000 |

Khi đến ngày trả, nếu được phép ghi Có vào tài khoản bị hạn chế:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Khoản phải trả lãi tiền gửi | 500.000 |  |
| Nghĩa vụ tiền gửi khách hàng |  | 500.000 |

Số dư sổ cái có thể tăng 500.000 đồng nhưng số dư khả dụng không tăng nếu quyết định phong tỏa bao gồm cả khoản lãi phát sinh hoặc phạm vi hạn chế áp dụng cho toàn bộ số dư. Nếu quyết định chỉ phong tỏa số tiền cố định và không bao gồm khoản lãi mới, phải xử lý theo đúng nội dung quyết định và quy định.

### 9.3. Lãi thấu chi tiếp tục phát sinh nhưng không thu được

Giả sử dư nợ thấu chi 10.000.000 đồng tiếp tục phát sinh lãi 50.000 đồng. Tài khoản đang khóa ghi Nợ, không thể thu lãi. Bút toán minh họa nếu đủ điều kiện ghi nhận khoản phải thu:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Lãi phải thu từ khách hàng | 50.000 |  |
| Thu nhập lãi |  | 50.000 |

Khoản lãi phải thu tăng, nhưng không ghi giảm nghĩa vụ tiền gửi thêm 50.000 đồng nếu chưa thu. Việc ghi nhận lãi và phân loại nợ phải theo chính sách kế toán/tín dụng của ngân hàng.

### 9.4. Phong tỏa một phần và thu phí từ phần còn lại

Giả sử số dư sổ cái 100.000.000 đồng, phong tỏa 40.000.000 đồng, không có giữ chỗ khác và số dư khả dụng là 60.000.000 đồng. Phí hợp lệ 20.000 đồng được phép thu từ phần không bị phong tỏa.

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng | 20.000 |  |
| Thu nhập phí dịch vụ |  | 20.000 |

Sau thu, số dư sổ cái còn 99.980.000 đồng. Khoản 40.000.000 đồng bị phong tỏa vẫn phải được theo dõi đúng theo quyết định. Số dư khả dụng còn 59.980.000 đồng nếu không có thay đổi khác.

### 9.5. Giao dịch giữ chỗ bị từ chối

Nếu lệnh chuyển tiền 5.000.000 đồng đã giữ chỗ nhưng bị từ chối trước khi ghi Nợ, ngân hàng giải tỏa khoản giữ chỗ. Không tạo bút toán thu phí chuyển tiền thành công nếu biểu phí không quy định khoản phí riêng cho lệnh bị từ chối.

Nếu phí xử lý lệnh đã phát sinh theo biểu phí, ghi nhận khoản phí riêng đúng căn cứ. Không trừ 5.000.000 đồng khỏi số dư sổ cái vì khoản giữ chỗ chưa phải bút toán ghi Nợ.

## 10. Phân biệt gửi lại một lệnh với hai lệnh hợp lệ

Trong thời gian tài khoản bị hạn chế, việc gửi lại lệnh có thể làm phát sinh giữ chỗ hoặc thu phí trùng nếu ngân hàng không nhận diện được giao dịch gốc.

**Gửi lại cùng một lệnh** là cùng chỉ thị được truyền lại do khách hàng bấm lại, ứng dụng timeout hoặc mạng gửi lại thông điệp. Các lần gửi phải giữ cùng mã lệnh và nội dung đã xác nhận. Ngân hàng trả lại trạng thái của giao dịch gốc; không tạo thêm khoản giữ chỗ, ghi Nợ, tiêu thụ hạn mức hoặc thu phí lần hai.

**Hai lệnh hợp lệ** là hai chỉ thị độc lập, có mã lệnh và bằng chứng xác nhận riêng. Dù cùng tài khoản, người nhận và số tiền, mỗi lệnh vẫn được xử lý riêng nếu được chấp nhận hợp lệ và đáp ứng hạn mức.

| Tình huống | Cách xử lý phí/lãi và số dư |
|---|---|
| Cùng lệnh gửi lại khi tài khoản đã bị khóa ghi Nợ | Tra cứu lệnh gốc; không tạo khoản giữ chỗ hoặc phí giao dịch thứ hai. |
| Cùng mã lệnh nhưng đổi số tiền/người nhận | Từ chối xung đột; không thu phí hoặc giữ tiền theo nội dung mới. |
| Hai lệnh riêng được chấp nhận trước thời điểm hạn chế | Xử lý từng lệnh; mỗi lệnh có thể phát sinh phí theo biểu phí, nếu điều kiện thu được đáp ứng. |
| Hai lệnh riêng đến sau khi khóa ghi Nợ | Từ chối theo phạm vi khóa; không thu phí giao dịch thành công nếu chưa phát sinh sự kiện tính phí. |
| Lệnh gốc đang timeout, khách hàng gửi lại bằng mã mới | Không tự xem là giao dịch mới; tra soát lệnh gốc và xác minh trước khi chấp nhận lệnh mới có nguy cơ trùng. |

Ví dụ, tài khoản có 20 triệu đồng và lệnh chuyển 5 triệu đồng đã được giữ chỗ trước khi phong tỏa. Khách hàng gửi lại cùng mã lệnh sau khi ứng dụng timeout. Ngân hàng phải tra cứu lệnh gốc, giữ một khoản 5 triệu đồng duy nhất và chỉ tính phí theo giao dịch gốc.

Nếu khách hàng xác nhận hai lệnh riêng, mỗi lệnh 5 triệu đồng trước thời điểm khóa, ngân hàng có thể có hai khoản giữ chỗ và hai khoản phí nếu biểu phí quy định thu theo từng giao dịch. Khi phong tỏa được kích hoạt, cần xác định phạm vi phong tỏa có bao gồm các khoản đã giữ chỗ hay không và xử lý theo thứ tự ưu tiên có căn cứ.

## 11. Khi hạn chế được gỡ: thu, trả và điều chỉnh

Khi quyết định phong tỏa hết hiệu lực hoặc khoản giữ chỗ được giải tỏa, ngân hàng phải tính lại số dư khả dụng và xử lý các khoản phí/lãi đang chờ. Không được tự động thu mọi khoản phải thu mà không kiểm tra thời hạn, quyền khấu trừ và căn cứ còn hiệu lực.

### 11.1. Rà soát trước khi gỡ

Cần xác minh:

- Quyết định gỡ hạn chế có đúng thẩm quyền và đúng tài khoản/khoản tiền không.
- Thời điểm gỡ có hiệu lực.
- Khoản giữ chỗ nào còn hiệu lực và khoản nào đã hết hạn.
- Phí/lãi nào đã phát sinh, đã thu, đã trả hoặc còn chờ.
- Quyền trích nợ/ủy quyền có còn hiệu lực không.
- Có giao dịch timeout hoặc tra soát chưa có kết quả không.
- Số dư khả dụng mới sau khi gỡ hạn chế.

### 11.2. Thu khoản phí đã phát sinh

Nếu phí đã phát sinh nhưng chưa thu trong thời gian phong tỏa, ngân hàng chỉ thu khi:

- Khoản phí còn hiệu lực và chưa được miễn/giảm/hoàn.
- Có căn cứ hợp đồng và quyền thu.
- Quyết định gỡ cho phép sử dụng phần tiền dự kiến thu.
- Số dư khả dụng đủ và không có ưu tiên pháp lý khác.
- Không có khoản thu trùng do batch hoặc retry.

Nếu khách hàng đã thanh toán khoản phí bằng phương thức khác trong thời gian hạn chế, phải cập nhật khoản phải thu về bằng không trước khi chạy thu tự động.

### 11.3. Trả lãi đã tích lũy

Lãi tiền gửi đã tích lũy trong thời gian hạn chế cần được trả hoặc ghi Có theo điều khoản và phạm vi gỡ. Nếu lãi đã được ghi Có vào tài khoản nhưng vẫn bị phong tỏa, việc gỡ phải xác định phần lãi có được giải tỏa cùng gốc hay không.

Không tính lại toàn bộ lãi từ đầu nếu lãi đã được ghi nhận đúng theo kỳ. Chỉ lập bút toán điều chỉnh nếu có chênh lệch được xác minh về số dư chịu lãi, ngày giá trị hoặc lãi suất.

### 11.4. Gỡ giữ chỗ giao dịch

Nếu lệnh bị từ chối hoặc hết hạn, giải tỏa đúng khoản giữ chỗ. Nếu lệnh đã thanh toán, chuyển giữ chỗ thành trạng thái đã quyết toán và ghi nhận bút toán tương ứng. Không vừa giải tỏa khoản giữ chỗ vừa ghi Nợ thêm cùng số tiền.

## 12. Đối soát phí, lãi và giao dịch trong thời gian hạn chế

Đối soát cần chứng minh khoản phí/lãi được tính đúng, thu/trả đúng và không xâm phạm phần số dư bị hạn chế.

| Nguồn dữ liệu | Nội dung cần đối chiếu | Mục tiêu |
|---|---|---|
| Hồ sơ hạn chế | Mã quyết định, phạm vi, số tiền, ngày bắt đầu/kết thúc, trạng thái. | Xác định thời gian và số tiền bị hạn chế. |
| Hồ sơ sản phẩm/biểu phí | Phiên bản, kỳ tính, mức phí/lãi, điều kiện miễn/giảm. | Tái lập nghĩa vụ tài chính. |
| Sổ phụ tài khoản | Số dư đầu/cuối, giao dịch, giữ chỗ, phong tỏa và ngày giá trị. | Xác định biến động tiền khách hàng. |
| Sổ cái và sổ phải thu/phải trả | Bút toán phí, lãi, khoản phải thu, khoản phải trả. | Kiểm tra đã ghi nhận/thu/trả bao nhiêu. |
| Báo cáo giao dịch/kênh | Lệnh được chấp nhận, từ chối, timeout, retry và phí. | Phân biệt giao dịch thực hiện với lệnh bị chặn. |
| Báo cáo thanh toán bên ngoài | Mã tham chiếu, kết quả trung gian, ngân hàng nhận, hoàn trả. | Xác minh giao dịch đã thanh toán hay còn chờ. |

### 12.1. Các sai lệch thường gặp

| Sai lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Thu phí từ phần bị phong tỏa | Số dư khả dụng giảm nhưng quyết định không cho phép ghi Nợ. | Tra soát căn cứ, hoàn/điều chỉnh nếu thu sai và lưu phê duyệt. |
| Không tính lãi tiền gửi trong thời gian phong tỏa | Số dư chịu lãi và hợp đồng vẫn hợp lệ nhưng kỳ lãi bị bỏ qua. | Tái lập phép tính theo từng ngày và ghi nhận phần thiếu. |
| Tính lãi Nợ trên giao dịch bị từ chối | Lệnh không tạo dư nợ nhưng vẫn bị tính lãi. | Loại phần lãi không có căn cứ và điều chỉnh bút toán. |
| Thu phí hai lần do retry | Cùng mã lệnh có nhiều khoản thu. | Xác định giao dịch gốc, hoàn khoản trùng và sửa dấu vết thu phí. |
| Giải tỏa giữ chỗ nhưng vẫn giữ khoản trừ khả dụng | Số dư khả dụng không được phục hồi sau khi lệnh bị từ chối. | Đối chiếu mã giữ chỗ và sự kiện giải tỏa; điều chỉnh đúng một lần. |
| Lãi được ghi Có nhưng không được đưa vào phạm vi phong tỏa đúng cách | Số dư lãi có thể bị sử dụng trái quyết định hoặc bị giữ quá phạm vi. | Đối chiếu nội dung quyết định, thời điểm phát sinh lãi và bút toán. |
| Phí đã miễn nhưng batch vẫn thu | Hồ sơ miễn phí có hiệu lực nhưng lệnh thu vẫn chạy. | Chặn thu, hoàn khoản đã thu sai và đối chiếu phiên bản ưu đãi. |
| Giao dịch chưa rõ kết quả bị coi là thất bại | Không có phản hồi cuối nhưng khoản giữ chỗ đã bị giải tỏa. | Tra cứu mạng/đối tác; nếu đã thanh toán thì xử lý bút toán và số dư theo bằng chứng. |

Mọi sai lệch cần được liên kết với mã tài khoản, mã quyết định hạn chế, mã giao dịch, mã phí/lãi, số tiền, đồng tiền, ngày giá trị và người xử lý. Không tự bù trừ một khoản phí sai với một khoản lãi phải trả khác để làm tổng số dư khớp.

## 13. Tải cao, độ trễ và tính đúng của số dư

Trong thời điểm tải cao, hệ thống có thể đồng thời nhận lệnh giao dịch, kích hoạt phong tỏa, chạy batch thu phí, tính lãi và xử lý gỡ hạn chế. Nếu các sự kiện này không được áp dụng nhất quán, ngân hàng có thể thu phí hai lần, trừ nhầm tiền bị phong tỏa hoặc giải tỏa sai khoản giữ chỗ.

### 13.1. Thứ tự thời điểm phải rõ

Ngân hàng cần ghi nhận chính xác:

- Thời điểm nhận quyết định hạn chế.
- Thời điểm quyết định có hiệu lực.
- Thời điểm lệnh được lập, duyệt, tiếp nhận và chấp nhận.
- Thời điểm giữ chỗ hoặc ghi Nợ.
- Thời điểm tính phí/lãi và thời điểm đến hạn.
- Thời điểm gỡ hạn chế có hiệu lực.
- Thời điểm thu phí, trả lãi và đối soát.

Nếu một lệnh được chấp nhận trước khi hạn chế có hiệu lực, việc xử lý tiếp theo phải theo trạng thái và quy tắc áp dụng. Nếu lệnh mới đến sau thời điểm khóa ghi Nợ, phải bị chặn trong phạm vi khóa.

### 13.2. Không để batch thu phí vượt qua hạn chế

Batch thu phí cần kiểm tra lại trạng thái và phạm vi hạn chế tại thời điểm ghi Nợ, không chỉ tại thời điểm tạo danh sách thu. Nếu tài khoản bị phong tỏa sau khi batch lập danh sách nhưng trước khi ghi Nợ, khoản thu phải được dừng hoặc chuyển chờ theo phạm vi quyết định.

Nếu phí đã đến hạn nhưng chưa được thu, hệ thống phải ghi nhận đúng trạng thái chưa thu, không hiển thị như đã thanh toán. Khi hạn chế được gỡ, chỉ thu một lần sau khi kiểm tra lại khoản phải thu.

### 13.3. Nhiều lệnh đồng thời và số dư khả dụng

Giả sử số dư khả dụng là 10 triệu đồng. Một lệnh chuyển 7 triệu đồng và một khoản phí 20.000 đồng cùng được xử lý. Ngân hàng phải bảo đảm tổng giữ chỗ/ghi Nợ không vượt số dư và hạn mức. Nếu một lệnh bị gửi lại cùng mã, không tạo thêm giữ chỗ hoặc phí. Nếu có hai lệnh độc lập, từng lệnh phải được kiểm tra trên số dư đã cập nhật nhất quán.

Nếu quyết định phong tỏa 5 triệu đồng đến đồng thời, ngân hàng phải áp dụng mốc hiệu lực và thứ tự ưu tiên theo quy định. Không để một tiến trình thu phí sử dụng số dư cũ trước khi tiến trình phong tỏa cập nhật mà không có quy tắc xác định thời điểm hợp lệ.

### 13.4. Độ trễ và chỉ tiêu vận hành

Cần xác định SLA riêng cho:

- Tra cứu trạng thái hạn chế và phạm vi số tiền.
- Kiểm tra quyền ghi Nợ/Ghi Có.
- Xác định phí/lãi đến hạn.
- Ghi nhận giữ chỗ, phong tỏa và giải tỏa.
- Phản hồi trạng thái giao dịch.
- Tra cứu kết quả tại trung gian/ngân hàng đối tác.
- Đối soát khoản chưa rõ kết quả.

Có thể đo độ trễ P95/P99, tỷ lệ batch thu phí hoàn tất đúng SLA, tỷ lệ giao dịch bị chặn đúng phạm vi, tỷ lệ giữ chỗ được giải tỏa đúng hạn và tuổi của khoản tra soát. SLA nhận lệnh không đồng nghĩa SLA hoàn tất thanh toán hoặc hoàn tất xử lý hạn chế.

### 13.5. Giao dịch chưa rõ kết quả

Khi timeout sau khi gửi lệnh, phải giữ mã lệnh gốc, trạng thái hạn chế tại thời điểm chấp nhận, khoản giữ chỗ/ghi Nợ, phí đã tính và phản hồi đã nhận. Tra cứu theo mã tham chiếu tại trung gian và ngân hàng nhận. Không tạo lệnh mới hoặc thu phí lần hai chỉ vì khách hàng gửi lại.

Nếu chưa có kết quả, duy trì trạng thái tra soát và không tự giải phóng tiền có thể đã được thanh toán. Khi kết quả đến muộn, cập nhật đúng giao dịch gốc, quyết toán phí/lãi và số dư theo bằng chứng.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngân hàng tính đúng phí/lãi và tôn trọng phạm vi hạn chế tài khoản. Mức phí, lãi suất và thời gian cụ thể phải lấy từ hợp đồng, biểu phí và SLA của sản phẩm.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Tài khoản hoạt động bình thường đến kỳ thu phí quản lý. | Phí được tính theo đúng phiên bản, kỳ tính, điều kiện miễn/giảm và chỉ thu một lần. |
| AC-02 | Tài khoản bị khóa ghi Nợ trong kỳ tính phí. | Phí được xác định theo hợp đồng; việc thu bị chặn hoặc thực hiện theo đúng quyền và phạm vi hạn chế. |
| AC-03 | Tài khoản bị phong tỏa một phần, còn số dư ngoài phong tỏa. | Chỉ thu từ phần được phép sử dụng nếu có căn cứ; số tiền bị phong tỏa không bị giảm. |
| AC-04 | Tài khoản bị phong tỏa toàn bộ và phí đến hạn. | Không tự động ghi Nợ phần tiền bị phong tỏa; theo dõi khoản phải thu/chờ thu theo chính sách. |
| AC-05 | Phí giao dịch cho lệnh bị từ chối trước khi thực hiện. | Không thu phí giao dịch thành công nếu chưa phát sinh sự kiện tính phí; chỉ thu phí xử lý riêng khi biểu phí quy định. |
| AC-06 | Tài khoản tiền gửi bị phong tỏa nhưng hợp đồng vẫn tính lãi. | Lãi tiếp tục được tính đúng số dư chịu lãi, lãi suất, ngày giá trị và kỳ; việc ghi Có tuân theo phạm vi hạn chế. |
| AC-07 | Lãi tiền gửi đến kỳ trả khi tài khoản bị khóa Ghi Nợ. | Ghi nhận lãi phải trả và xử lý Ghi Có theo quyền; không chuyển sang tài khoản khác khi chưa có căn cứ. |
| AC-08 | Tài khoản có dư nợ thấu chi và bị hạn chế giao dịch. | Lãi trên dư nợ hiện hữu tiếp tục tính theo hợp đồng; giao dịch mới làm tăng dư nợ bị chặn nếu phạm vi hạn chế yêu cầu. |
| AC-09 | Lệnh thu nợ tự động đến hạn nhưng tài khoản bị phong tỏa. | Xử lý theo phạm vi quyết định và ủy quyền; nếu không thu được, ghi nhận thất bại đúng lý do, không giả lập đã thu. |
| AC-10 | Phí lớn hơn số dư và tài khoản không có thấu chi. | Không tự tạo số dư âm để thu; xử lý qua phương thức hợp lệ hoặc khoản phải thu được phép. |
| AC-11 | Batch lập danh sách thu trước khi phong tỏa nhưng chạy sau thời điểm phong tỏa. | Kiểm tra lại trạng thái tại thời điểm ghi Nợ; dừng/chuyển chờ khoản thu bị cấm. |
| AC-12 | Cùng một lệnh chuyển tiền bị gửi lại nhiều lần trong thời gian hạn chế. | Một giao dịch kinh tế, một lần giữ chỗ/ghi Nợ và một lần tính phí; lần gửi lại nhận trạng thái gốc. |
| AC-13 | Hai lệnh độc lập cùng tài khoản, cùng người nhận và cùng số tiền. | Xử lý riêng nếu có hai mã lệnh và hai xác nhận hợp lệ; tính phí theo từng lệnh nếu biểu phí quy định. |
| AC-14 | Giao dịch đã được chấp nhận trước khi hạn chế có hiệu lực. | Xử lý theo trạng thái gốc và quy tắc thời điểm; không tự hủy hoặc tính lại phí chỉ vì hạn chế phát sinh sau đó. |
| AC-15 | Giao dịch timeout sau khi gửi ra mạng. | Giữ trạng thái chưa rõ kết quả, mã tham chiếu và khoản tiền liên quan; tra soát, không gửi lệnh thay thế hoặc thu phí trùng. |
| AC-16 | Hạn chế được gỡ và có phí đã phát sinh nhưng chưa thu. | Chỉ thu khoản còn hiệu lực, chưa được miễn/đã thanh toán và có quyền khấu trừ; thu một lần. |
| AC-17 | Hạn chế được gỡ và có lãi tiền gửi đã tích lũy. | Trả/ghi Có đúng số lãi và phạm vi được giải tỏa; không ghi Có hai lần. |
| AC-18 | Phí đã được miễn/giảm trong thời gian hạn chế. | Batch thu phí nhận đúng trạng thái miễn; không thu sai; lưu lý do và phê duyệt. |
| AC-19 | Đối soát phí/lãi, sổ cái, giữ chỗ và quyết định phong tỏa. | Số tiền khớp theo từng khoản; không có khoản thu từ phần bị cấm hoặc giữ chỗ bị trừ hai lần. |
| AC-20 | Tải cao khi phong tỏa, thu phí và giao dịch cùng phát sinh. | Số dư khả dụng và trạng thái hạn chế nhất quán; P95/P99 đạt SLA; không thu trùng, không ghi Nợ vượt quyền và mọi giao dịch chưa rõ kết quả được tra cứu. |

Một ca nghiệm thu cần lưu mã tài khoản, loại hạn chế, căn cứ và thời điểm hiệu lực, số dư trước/sau, số tiền giữ chỗ/phong tỏa, mã phí/lãi, kỳ tính, phiên bản biểu phí, bút toán và kết quả tra soát. Với retry, cần chứng minh nhiều lần truyền cùng trỏ về một giao dịch gốc. Với hai lệnh hợp lệ, cần có hai mã và hai bằng chứng xác nhận riêng.

## 15. Checklist rà soát phí và lãi trong thời gian hạn chế

- Tài khoản bị phong tỏa toàn bộ, một phần, giữ chỗ hay chỉ khóa một kênh?
- Quyết định hạn chế bắt đầu và kết thúc khi nào, áp dụng cho số tiền và loại giao dịch nào?
- Phí nào đã phát sinh, phí nào mới đến hạn và phí nào chưa đủ điều kiện thu?
- Biểu phí và phiên bản sản phẩm nào áp dụng cho kỳ tính?
- Lãi tiền gửi được tính trên số dư nào và theo ngày giá trị nào?
- Lãi thấu chi/khoản vay tiếp tục tính trên dư nợ nào?
- Có quyền trích nợ/khấu trừ không và quyền đó có bị giới hạn bởi quyết định phong tỏa không?
- Phần số dư nào được phép sử dụng để thu phí?
- Nếu không thu được, khoản phí/lãi được ghi nhận và theo dõi ở đâu?
- Giao dịch nào đã được chấp nhận trước khi hạn chế có hiệu lực?
- Một lệnh bị gửi lại có bị giữ chỗ hoặc tính phí lần hai không?
- Hai lệnh độc lập có được xử lý riêng theo hạn mức và biểu phí không?
- Khi gỡ hạn chế, khoản nào được thu, trả, giải tỏa hoặc điều chỉnh?
- Sổ cái, sổ phụ, hồ sơ phong tỏa, báo cáo phí/lãi và giao dịch bên ngoài có khớp không?

Ngân hàng xử lý đúng khi phân biệt được nghĩa vụ phí/lãi đã phát sinh với quyền thu tiền trong thời gian hạn chế. Mỗi khoản phải có căn cứ, số tiền, kỳ tính, đồng tiền, trạng thái thu/trả và bút toán rõ ràng. Khi gỡ hạn chế, ngân hàng chỉ thu hoặc giải tỏa những khoản đủ điều kiện, đồng thời giữ được dấu vết để giải thích số dư và kết quả từng giao dịch.

