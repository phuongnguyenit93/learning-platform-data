# Trạng thái tài khoản và quyền giao dịch tương ứng

Trạng thái tài khoản quyết định ngân hàng có thể tiếp nhận, ghi nhận hoặc từ chối những loại giao dịch nào trên tài khoản tại một thời điểm. Trạng thái này ảnh hưởng đến quyền nộp tiền, nhận chuyển khoản, rút tiền, chuyển tiền đi, thanh toán, thu phí, trả lãi và đóng tài khoản. Vì vậy, khi thay đổi trạng thái, ngân hàng phải xác định rõ căn cứ, phạm vi hạn chế, thời điểm có hiệu lực, người có thẩm quyền và cách xử lý các giao dịch đang chờ.

Một tài khoản có thể còn số dư nhưng khách hàng không được sử dụng một phần hoặc toàn bộ số dư đó. Ngược lại, tài khoản có thể đang hoạt động nhưng một kênh, thẻ hoặc loại giao dịch cụ thể bị khóa. Cần phân biệt trạng thái vòng đời của tài khoản với hạn chế giao dịch, trạng thái xác thực người dùng và trạng thái của từng lệnh thanh toán.

Bài học tập trung vào nghiệp vụ tài khoản ngân hàng. Tên trạng thái, thời hạn không hoạt động, quyền nhận tiền, quyền ghi Nợ/Có và điều kiện mở lại phụ thuộc sản phẩm, hợp đồng, quy định pháp luật và chính sách ngân hàng. Không có một bộ mã trạng thái duy nhất áp dụng cho mọi ngân hàng.

## 1. Phân biệt trạng thái tài khoản và quyền giao dịch

Trạng thái tài khoản mô tả tình trạng pháp lý/nghiệp vụ của quan hệ tài khoản. Quyền giao dịch mô tả những hành động được phép thực hiện trong tình trạng đó. Một trạng thái có thể đi kèm nhiều quyền khác nhau tùy nguyên nhân và phạm vi hạn chế.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Trạng thái tài khoản | Vị trí của tài khoản trong vòng đời nghiệp vụ | Chờ kích hoạt, hoạt động, không hoạt động, đóng |
| Hạn chế cấp tài khoản | Quy tắc giới hạn một hoặc nhiều loại giao dịch trên tài khoản | Chỉ nhận tiền vào, chặn ghi Nợ, phong tỏa cả chiều Nợ và Có |
| Trạng thái kênh/phương tiện | Khả năng sử dụng một kênh hoặc công cụ thanh toán | Thẻ bị khóa, Mobile Banking bị khóa, token bị thu hồi |
| Trạng thái giao dịch | Kết quả xử lý của một lệnh cụ thể | Chờ duyệt, đã chấp nhận, đang xử lý, đã hạch toán, từ chối, hoàn trả |
| Quyền của người sử dụng | Thẩm quyền của cá nhân thao tác thay mặt chủ tài khoản | Người lập lệnh, người duyệt, người ký đơn lẻ hoặc đồng ký |

Ví dụ, tài khoản doanh nghiệp vẫn ở trạng thái hoạt động nhưng thẻ của một nhân viên đã bị khóa. Khách hàng vẫn có thể chuyển tiền qua kênh khác nếu người lập và người duyệt có thẩm quyền. Ngược lại, khi tài khoản bị phong tỏa theo lệnh hợp lệ, việc mở khóa thẻ không làm cho giao dịch trên tài khoản được phép trở lại.

Không dùng một mã trạng thái chung để diễn đạt mọi hạn chế. Hồ sơ cần xác định tài khoản đang ở trạng thái nào, hạn chế nào đang có hiệu lực, hạn chế áp dụng cho ai/loại giao dịch nào và căn cứ gỡ bỏ là gì.

## 2. Các trạng thái thường gặp trong vòng đời tài khoản

### 2.1. Chờ mở hoặc chờ kích hoạt

Ngân hàng đã tiếp nhận yêu cầu mở tài khoản hoặc tạo hồ sơ tài khoản nhưng một hay nhiều điều kiện để sử dụng chưa hoàn tất, chẳng hạn xác minh danh tính, hoàn thành KYC, kiểm tra hồ sơ pháp nhân, phê duyệt nội bộ hoặc xác nhận điều khoản.

Trong trạng thái này, ngân hàng có thể cấp mã hồ sơ hoặc số tài khoản dự kiến, nhưng chưa nhất thiết cho phép khách hàng sử dụng. Quyền giao dịch phải được quy định rõ: có cho phép nộp tiền chờ, nhận tiền vào tài khoản tạm, hay chưa phát sinh tài khoản thanh toán có thể giao dịch. Nếu đã nhận tiền trước khi kích hoạt, cần xác định tiền nằm ở tài khoản chờ/treo nào, ai là chủ thể có quyền yêu cầu hoàn trả và điều kiện chuyển sang tài khoản chính.

Không được coi việc cấp số tài khoản hoặc gửi thông báo mở thành công là bằng chứng tài khoản đã được kích hoạt. Cần có trạng thái phê duyệt và ngày/giờ hiệu lực rõ ràng.

### 2.2. Hoạt động

Tài khoản đã đáp ứng điều kiện mở và được phép sử dụng theo hợp đồng. Khách hàng có thể thực hiện các giao dịch được sản phẩm hỗ trợ, trong giới hạn số dư khả dụng, hạn mức, thẩm quyền ký và quy tắc kiểm soát.

Trạng thái hoạt động không có nghĩa mọi giao dịch đều được chấp nhận. Lệnh vẫn có thể bị từ chối do thiếu số dư, vượt hạn mức, sai người thụ hưởng, sai chữ ký, vượt quyền của người dùng, vi phạm quy tắc phòng chống gian lận hoặc bị chặn ở cấp kênh.

### 2.3. Hoạt động có hạn chế

Tài khoản vẫn tồn tại và có thể tiếp tục thực hiện một số nghiệp vụ, nhưng một số quyền đã bị giới hạn. Ví dụ:

- Chỉ cho phép nhận tiền vào, không cho phép khách hàng tự chuyển tiền đi.
- Chặn rút tiền mặt nhưng cho phép thanh toán khoản vay hoặc chuyển tiền theo lệnh có thẩm quyền.
- Chặn giao dịch qua một kênh hoặc một loại phương tiện thanh toán.
- Giới hạn số tiền, số lần giao dịch hoặc nhóm người thụ hưởng.
- Tạm dừng một sản phẩm liên kết nhưng giữ tài khoản thanh toán hoạt động.

Hồ sơ hạn chế phải nêu loại giao dịch bị chặn, loại giao dịch được phép, phạm vi số tiền, ngày bắt đầu, ngày hết hạn (nếu có), lý do, người phê duyệt và điều kiện gỡ. Không ghi chung “restricted” mà không thể xác định giao dịch nào được phép.

### 2.4. Không hoạt động/ngủ đông

Tài khoản không có giao dịch chủ động đủ điều kiện trong khoảng thời gian được quy định. Tùy ngân hàng và quy định pháp luật, trạng thái này có thể được gọi là inactive, dormant hoặc tài khoản không hoạt động.

Không hoạt động không đồng nghĩa với số dư bằng không, tài khoản đã đóng hoặc bị phong tỏa. Tài khoản có thể còn tiền gửi, lãi phát sinh hoặc các nghĩa vụ phí theo hợp đồng. Một số ngân hàng yêu cầu xác minh lại khách hàng hoặc kích hoạt lại trước khi cho phép giao dịch ghi Nợ; một số khoản ghi Có tự động như lãi, hoàn tiền hoặc điều chỉnh vẫn có thể được phép.

Phải quy định giao dịch nào được tính là hoạt động. Giao dịch do ngân hàng tự động ghi lãi, thu phí, điều chỉnh kỹ thuật hoặc đảo bút toán có thể không được xem là hành vi chủ động của khách hàng để tính lại thời gian không hoạt động. Không tự suy ra thời hạn ngủ đông giống nhau cho tài khoản thanh toán, tiết kiệm, tài khoản doanh nghiệp và tài khoản chuyên biệt.

### 2.5. Tạm khóa hoặc tạm ngừng

Tài khoản hoặc một nhóm quyền giao dịch bị tạm dừng trong thời gian xác minh sự cố, nghi ngờ gian lận, mất thông tin xác thực, yêu cầu của khách hàng hoặc lý do nghiệp vụ khác. Phạm vi có thể chỉ là kênh giao dịch, thẻ, quyền ghi Nợ hoặc toàn bộ giao dịch.

Tạm khóa vì lý do bảo mật không nhất thiết đồng nghĩa phong tỏa pháp lý. Cần lưu người yêu cầu, căn cứ, thời hạn, phạm vi và điều kiện mở lại. Nếu khách hàng báo mất thông tin đăng nhập, ngân hàng có thể khóa kênh số và thẻ trong khi tài khoản tiền gửi vẫn tồn tại và tiếp tục nhận tiền theo quy tắc sản phẩm.

### 2.6. Phong tỏa hoặc đóng băng

Phong tỏa là biện pháp hạn chế theo căn cứ pháp luật, quyết định có thẩm quyền, nghĩa vụ bảo đảm hoặc quy định kiểm soát được phép áp dụng. Phạm vi có thể là một khoản tiền xác định, toàn bộ số dư hoặc một số quyền giao dịch.

Lệnh phong tỏa phải chỉ rõ chủ thể ban hành, căn cứ, tài khoản liên quan, số tiền/phạm vi, thời điểm hiệu lực, thời hạn và điều kiện giải tỏa. Nếu chỉ phong tỏa một khoản tiền, phần số dư còn lại có thể tiếp tục sử dụng khi pháp luật và lệnh cho phép. Nếu phong tỏa toàn bộ, không được xử lý giao dịch trái với phạm vi lệnh.

Phong tỏa không tự làm thay đổi chủ sở hữu số tiền hoặc xóa số dư sổ cái. Ngân hàng cần phân biệt số dư sổ cái, số dư bị phong tỏa và số dư khả dụng. Giải tỏa phải có căn cứ và phê duyệt tương ứng; hết thời hạn trên hệ thống không phải lúc nào cũng đủ nếu lệnh yêu cầu văn bản giải tỏa hoặc xác nhận của cơ quan có thẩm quyền.

### 2.7. Chờ đóng và đã đóng

Chờ đóng là giai đoạn ngân hàng đang hoàn tất yêu cầu đóng tài khoản, kiểm tra số dư, khoản giữ chỗ, lệnh định kỳ, thẻ liên kết, khoản phí, khoản vay hoặc giao dịch đến/đi chưa hoàn tất. Tài khoản chưa được coi là đóng hoàn toàn cho đến khi các điều kiện đóng được đáp ứng.

Đã đóng là trạng thái chấm dứt khả năng sử dụng tài khoản cho giao dịch thông thường. Ngân hàng không nhận lệnh mới để ghi Nợ hoặc ghi Có như một tài khoản đang hoạt động. Tuy nhiên, vẫn có thể phát sinh xử lý hậu đóng theo quy định, ví dụ nhận thông điệp hoàn trả, đảo giao dịch đã ghi nhận, xử lý khoản tiền đến muộn hoặc điều chỉnh kế toán. Các khoản này phải đi qua quy trình ngoại lệ và tài khoản trung gian phù hợp, không mở lại tài khoản một cách ngầm định.

### 2.8. Hồ sơ mở bị từ chối hoặc hủy

Đây là kết quả của yêu cầu mở tài khoản trước khi quan hệ tài khoản được kích hoạt. Nếu đã tạo hồ sơ hoặc số tài khoản dự kiến, phải xác định cách hủy, giải tỏa khoản tiền chờ và thông báo cho khách hàng. Không nhầm trạng thái hồ sơ mở bị từ chối với trạng thái tài khoản đã mở rồi bị đóng.

## 3. Ma trận quyền giao dịch theo trạng thái

Ma trận dưới đây là ví dụ nghiệp vụ cho tài khoản tiền gửi thanh toán. Quyền thực tế phải được cấu hình theo sản phẩm, hợp đồng, lệnh phong tỏa và quy định hiện hành.

| Trạng thái | Nhận tiền vào | Chuyển/rút tiền ra | Thanh toán tự động/thu phí | Điều kiện sử dụng |
|---|---|---|---|---|
| Chờ kích hoạt | Theo quy tắc tài khoản chờ; có thể chưa cho phép | Thông thường chưa cho phép | Chưa kích hoạt, trừ xử lý đã được quy định | Hoàn tất KYC, phê duyệt và điều kiện mở |
| Hoạt động | Cho phép nếu giao dịch hợp lệ | Cho phép trong số dư/hạn mức và thẩm quyền | Theo hợp đồng và cấu hình | Đáp ứng kiểm soát giao dịch |
| Hoạt động có hạn chế | Có thể cho phép hoặc chặn theo phạm vi | Có thể chặn một phần hoặc toàn bộ | Chỉ xử lý khoản được phép | Có căn cứ, phạm vi và thời hạn hạn chế |
| Không hoạt động | Có thể cho phép một số khoản ghi Có | Có thể yêu cầu tái xác minh/kích hoạt lại | Lãi/phí tự động theo điều khoản và luật | Xác minh khách hàng, thực hiện tái kích hoạt khi cần |
| Tạm khóa | Tùy phạm vi khóa | Tùy phạm vi khóa | Không mặc nhiên bị chặn; phải xét từng loại | Gỡ khóa theo đúng yêu cầu và thẩm quyền |
| Phong tỏa | Theo phạm vi lệnh | Theo phạm vi lệnh | Chỉ xử lý nếu lệnh/pháp luật cho phép | Có quyết định giải tỏa hoặc điều chỉnh phạm vi |
| Chờ đóng | Thường hạn chế giao dịch mới; có thể nhận khoản đến để xử lý | Chỉ cho phép khoản tất toán/đóng được duyệt | Hủy hoặc hoàn tất lệnh định kỳ theo quy tắc | Xử lý số dư và nghĩa vụ còn lại |
| Đã đóng | Không ghi có trực tiếp vào tài khoản đã đóng; xử lý khoản đến theo quy trình ngoại lệ | Không cho phép giao dịch thông thường | Không tiếp tục thu phí định kỳ, trừ khoản đã phát sinh hợp lệ | Chỉ xử lý hậu đóng có căn cứ |

Một ma trận chi tiết hơn nên tách riêng quyền nhận chuyển khoản, nộp tiền mặt, nhận lương, nhận lãi, rút tiền, chuyển tiền nội bộ, chuyển tiền liên ngân hàng, thanh toán hóa đơn, trích nợ tự động, thu phí, phong tỏa và giải tỏa. Không gộp tất cả thành hai quyền “debit/credit” nếu sản phẩm cần phân biệt các loại giao dịch.

## 4. Quyền giao dịch của khách hàng và người được ủy quyền

Trạng thái tài khoản chỉ là một điều kiện để xét lệnh. Mỗi giao dịch còn phải được kiểm tra theo quyền của người thực hiện và quy tắc ký của khách hàng.

Với tài khoản cá nhân, ngân hàng xác minh chủ tài khoản hoặc người được ủy quyền hợp lệ theo phạm vi. Với tài khoản tổ chức, quyền có thể được phân thành người lập lệnh, người duyệt, người ký, người xem thông tin và người quản trị người dùng. Một số khách hàng yêu cầu hai hoặc nhiều người ký đồng thời; người có quyền lập lệnh chưa chắc có quyền phê duyệt.

| Quyền | Ý nghĩa | Bằng chứng nghiệp vụ |
|---|---|---|
| Xem thông tin | Tra cứu số dư, sao kê và trạng thái giao dịch | Đăng ký người dùng/kênh và phạm vi truy cập |
| Lập lệnh | Tạo yêu cầu chuyển tiền, thanh toán hoặc rút tiền | Danh sách người được phép và giới hạn lập lệnh |
| Phê duyệt | Xác nhận giao dịch theo cấp hoặc hạn mức | Ma trận thẩm quyền, quy tắc đồng ký, nhật ký phê duyệt |
| Ký lệnh | Chữ ký hoặc xác thực có giá trị đại diện cho khách hàng | Mẫu chữ ký, chứng thư, ủy quyền và thời hạn |
| Quản trị người dùng | Tạo, sửa, khóa người dùng kênh số trong phạm vi được giao | Văn bản ủy quyền/quyết định và lịch sử thao tác |

Một lệnh chỉ được thực hiện khi tài khoản cho phép loại giao dịch đó, người thao tác có quyền, đủ số dư/hạn mức, đáp ứng xác thực và không vi phạm hạn chế khác. Trạng thái hoạt động không thể thay thế bước kiểm tra thẩm quyền. Ngược lại, người có thẩm quyền hợp lệ cũng không thể vượt qua lệnh phong tỏa hoặc hạn chế đang có hiệu lực.

Khi người đại diện, người được ủy quyền hoặc người ký thay đổi, ngân hàng cập nhật quyền theo hồ sơ hợp lệ. Việc khóa một người dùng không đồng nghĩa khóa tài khoản; việc đổi trạng thái tài khoản cũng không tự động xóa hoặc cấp lại quyền của mọi người dùng.

## 5. Tác động của trạng thái đến số dư và bút toán

### 5.1. Trạng thái thay đổi không tự tạo bút toán

Việc chuyển tài khoản từ hoạt động sang không hoạt động, tạm khóa hoặc phong tỏa tự nó không làm tăng hoặc giảm số dư sổ cái. Đây là thay đổi trạng thái/quyền sử dụng. Bút toán chỉ phát sinh khi có giao dịch tài chính thực tế hoặc khoản điều chỉnh được phép hạch toán.

Ví dụ, tài khoản có số dư sổ cái 100.000.000 VND. Ngân hàng nhận lệnh phong tỏa 30.000.000 VND hợp lệ. Nếu không có giao dịch tài chính khác, số dư sổ cái vẫn là 100.000.000 VND; số tiền bị hạn chế là 30.000.000 VND và số dư còn khả dụng tối đa là 70.000.000 VND theo các điều kiện khác của tài khoản.

### 5.2. Phân biệt số dư sổ cái, số dư khả dụng và số tiền bị hạn chế

Số dư sổ cái phản ánh các bút toán đã ghi nhận. Số dư khả dụng phản ánh số tiền khách hàng có thể sử dụng sau khi xét các khoản giữ chỗ, phong tỏa, hạn chế và hạn mức được phép.

\[
\text{Số dư khả dụng}
= \text{Số dư sổ cái}
- \text{Tiền bị giữ chỗ/phong tỏa}
- \text{Khoản ghi Nợ đang chờ chưa được phản ánh vào giữ chỗ}
+ \text{Hạn mức thấu chi còn được phép sử dụng}
\]

Công thức thực tế tùy sản phẩm. Không trừ một khoản hai lần nếu khoản đó đã được phản ánh trong số tiền giữ chỗ hoặc bút toán. Khoản ghi Có đang chờ thường không được tính vào số dư khả dụng cho đến khi đáp ứng điều kiện xác nhận, trừ khi sản phẩm có quy tắc khác.

Khi chỉ hạn chế một phần số dư, ngân hàng cần lưu số tiền và loại hạn chế riêng. Khi giải tỏa một phần, số dư khả dụng chỉ tăng đúng phần được giải tỏa. Không được giải tỏa toàn bộ chỉ vì một trong nhiều lệnh phong tỏa đã hết hiệu lực.

### 5.3. Ví dụ bút toán chuyển tiền đi

Với tài khoản tiền gửi khách hàng, tiền gửi là nghĩa vụ phải trả của ngân hàng. Khi một lệnh chuyển tiền đi hợp lệ được ghi sổ, bút toán tổng quát có thể là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 20.000.000 | |
| Phải trả thanh toán/clearing | | 20.000.000 |

Nếu tài khoản bị hạn chế ghi Nợ trước khi ngân hàng chấp nhận lệnh, giao dịch phải bị từ chối hoặc chờ theo quy tắc; không được ghi Nợ tiền gửi. Nếu lệnh đã được chấp nhận và ghi Nợ trước thời điểm hạn chế có hiệu lực, việc tiếp tục xử lý phụ thuộc quy tắc thời điểm hiệu lực và căn cứ pháp lý. Cần giữ được dấu thời gian và trạng thái để không đảo lệnh hợp lệ một cách tùy tiện.

### 5.4. Ví dụ bút toán nhận tiền

Khi tài khoản được phép nhận khoản chuyển đến và ngân hàng đã xác nhận tiền:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền thanh toán/nostro hoặc tài khoản phải thu phù hợp | 20.000.000 | |
| Tiền gửi khách hàng | | 20.000.000 |

Nếu tài khoản chỉ bị chặn ghi Nợ, khoản ghi Có có thể vẫn được phép. Nếu lệnh phong tỏa chặn cả ghi Có hoặc yêu cầu xử lý khoản đến theo cách khác, ngân hàng phải áp dụng đúng phạm vi lệnh, có thể đưa tiền vào tài khoản chờ/treo theo quy trình. Không tự động ghi có rồi cho khách hàng sử dụng khi quyền nhận tiền đang bị hạn chế.

### 5.5. Lãi, phí và nghĩa vụ tự động

Tài khoản không hoạt động hoặc bị hạn chế có thể vẫn phát sinh lãi, phí, thuế hoặc khoản điều chỉnh theo hợp đồng và pháp luật. Cần quy định riêng khoản nào tiếp tục tính, khoản nào được phép hạch toán, khoản nào chỉ ghi nhận phải thu và khoản nào phải tạm dừng. Không giả định rằng trạng thái dormant tự động miễn phí hoặc phong tỏa tự động ngăn mọi bút toán nội bộ.

### 5.6. Khác biệt giữa tài khoản tiền gửi, tiết kiệm và khoản vay

Ma trận quyền của tài khoản tiền gửi thanh toán không thể áp dụng nguyên trạng cho mọi sản phẩm:

- **Tài khoản tiết kiệm có kỳ hạn:** khách hàng có quyền rút trước hạn, tất toán hoặc tái tục theo điều khoản sản phẩm. Trạng thái đến hạn, tái tục, cầm cố hoặc phong tỏa có thể quyết định có được rút tiền và cách tính lãi. Một khoản tiết kiệm đang cầm cố không được giải tỏa chỉ vì tài khoản thanh toán liên kết vẫn hoạt động.
- **Tài khoản tiền gửi không kỳ hạn:** thường hỗ trợ nhiều giao dịch ghi Nợ/Có hơn, nhưng vẫn chịu hạn mức, hạn chế và điều kiện xác minh tương ứng.
- **Tài khoản khoản vay/hạn mức tín dụng:** trạng thái có thể gồm chờ giải ngân, đang hoạt động, tạm dừng giải ngân, quá hạn, tất toán hoặc đóng. Việc dừng giải ngân mới không đồng nghĩa ngân hàng ngừng ghi nhận khoản trả nợ. Khách hàng có thể vẫn phải thanh toán gốc, lãi và phí theo hợp đồng.

Với khoản vay, cần phân biệt dư nợ phải thu của ngân hàng với số dư tiền gửi của khách hàng. Giải ngân làm phát sinh dư nợ và dòng tiền chi ra; thu nợ làm giảm khoản phải thu theo thứ tự phân bổ gốc, lãi, phí đã thỏa thuận. Trạng thái quá hạn có thể làm dừng giải ngân tiếp hoặc kích hoạt biện pháp thu hồi nợ, nhưng không tự xóa nghĩa vụ trả nợ. Các bút toán phải theo sơ đồ tài khoản của sản phẩm tín dụng.

## 6. Chuyển trạng thái và thẩm quyền phê duyệt

Mỗi lần thay đổi trạng thái phải có sự kiện nghiệp vụ, căn cứ và thẩm quyền rõ ràng. Một số chuyển đổi thường gặp:

| Chuyển trạng thái | Căn cứ thường gặp | Kiểm soát cần có |
|---|---|---|
| Chờ kích hoạt → Hoạt động | Hoàn tất KYC, hồ sơ và phê duyệt | Xác nhận đủ điều kiện, người duyệt và thời điểm kích hoạt |
| Hoạt động → Hạn chế | Yêu cầu khách hàng, vi phạm điều kiện, rủi ro hoặc lệnh có thẩm quyền | Xác định phạm vi, căn cứ, thời hạn và quyền được giữ lại |
| Hoạt động → Không hoạt động | Không có giao dịch đủ điều kiện trong thời hạn áp dụng | Tính đúng thời gian, loại trừ giao dịch không được tính, thông báo nếu cần |
| Không hoạt động → Hoạt động | Khách hàng xác minh và yêu cầu tái kích hoạt | Xác minh danh tính, cập nhật KYC và thẩm quyền |
| Bất kỳ trạng thái phù hợp → Phong tỏa | Lệnh pháp lý/quyết định có thẩm quyền | Kiểm tra tính xác thực, tài khoản, phạm vi, số tiền và thời điểm |
| Phong tỏa → Hạn chế/Hoạt động | Có căn cứ giải tỏa hoặc điều chỉnh lệnh | Kiểm tra văn bản giải tỏa, phê duyệt và phần còn bị hạn chế |
| Hoạt động/Hạn chế → Chờ đóng | Yêu cầu khách hàng hoặc quyết định chấm dứt | Kiểm tra nghĩa vụ, giao dịch chờ, số dư và tài sản bảo đảm |
| Chờ đóng → Đã đóng | Hoàn tất tất toán, xử lý số dư và liên kết | Xác nhận không còn nghĩa vụ/tồn đọng cần xử lý trên tài khoản |

Không phải mọi trạng thái đều có thể chuyển trực tiếp sang mọi trạng thái khác. Ví dụ, tài khoản đang có lệnh phong tỏa không thể tự chuyển sang đã đóng nếu việc đóng làm mất khả năng thực hiện lệnh hoặc nghĩa vụ liên quan. Trường hợp ngoại lệ cần được cấp có thẩm quyền phê duyệt và ghi rõ cách xử lý.

Hồ sơ thay đổi trạng thái nên bao gồm:

- Mã tài khoản, khách hàng và sản phẩm.
- Trạng thái trước, trạng thái sau và các hạn chế được thêm/bỏ.
- Lý do, căn cứ pháp lý/hợp đồng hoặc yêu cầu của khách hàng.
- Số tiền bị hạn chế, loại giao dịch bị chặn và phạm vi áp dụng.
- Thời điểm yêu cầu, thời điểm phê duyệt và thời điểm có hiệu lực.
- Người lập, người kiểm tra, người phê duyệt và đơn vị thực hiện.
- Giao dịch đang chờ, khoản giữ chỗ, lệnh định kỳ và số dư liên quan.
- Bằng chứng thông báo cho khách hàng nếu có yêu cầu.

Với thay đổi rủi ro cao như phong tỏa, giải tỏa, mở lại tài khoản sau nghi ngờ gian lận hoặc thay đổi quyền ký của doanh nghiệp, cần áp dụng đúng cấp phê duyệt và cơ chế kiểm soát kép theo chính sách.

## 7. Xử lý giao dịch đang chờ khi trạng thái thay đổi

Trạng thái tài khoản có thể thay đổi trong khi giao dịch đang được xử lý. Ngân hàng phải xác định giao dịch được chấp nhận trước hay sau thời điểm hiệu lực của thay đổi và quy tắc nào quyết định kết quả.

Các tình huống cần phân biệt:

1. **Lệnh chưa được chấp nhận:** nếu tài khoản đã bị chặn loại giao dịch tương ứng, lệnh phải bị từ chối hoặc chuyển chờ theo quy tắc; không ghi Nợ.
2. **Lệnh đã chấp nhận nhưng chưa ghi sổ:** kiểm tra thời điểm chấp nhận, khoản giữ chỗ và điều khoản xử lý khi trạng thái thay đổi. Không tự động tạo lệnh mới hoặc giải tỏa khoản giữ chỗ khi chưa có kết quả.
3. **Lệnh đã ghi Nợ, chưa quyết toán:** cần kiểm tra trạng thái thanh toán, tài khoản đối ứng và khả năng tiếp tục/hoàn trả. Không đảo bút toán chỉ vì tài khoản vừa chuyển sang trạng thái hạn chế nếu giao dịch đã có hiệu lực trước đó.
4. **Khoản ghi Có đang đến:** xác định lệnh có được phép nhận vào tài khoản hay phải đưa vào xử lý chờ/hoàn trả theo phạm vi hạn chế.
5. **Lệnh định kỳ hoặc trích nợ tự động:** kiểm tra thời điểm chạy, sự đồng ý của khách hàng, trạng thái tài khoản và điều kiện hủy. Một lệnh định kỳ bị dừng không đồng nghĩa các khoản đã ghi sổ trước đó được đảo.

Mọi kết quả phải liên kết với mã giao dịch gốc. Nếu không rõ giao dịch đã hoàn tất ở hệ thống thanh toán hay chưa, giữ trạng thái chờ xác minh và đối chiếu với sổ cái, khoản giữ chỗ, thông điệp thanh toán và ngân hàng đối tác trước khi ghi Nợ lại, ghi Có hoặc hoàn trả.

## 8. Mở lại, tái kích hoạt và đóng tài khoản

### 8.1. Tái kích hoạt tài khoản không hoạt động

Ngân hàng xác minh khách hàng, người đại diện và quyền yêu cầu; rà soát KYC còn hiệu lực, thông tin liên hệ, giấy tờ và hạn chế đang tồn tại. Nếu tài khoản có nhiều người đồng sở hữu hoặc là tài khoản tổ chức, yêu cầu phải đáp ứng đúng quy tắc chữ ký/ủy quyền. Sau khi được phê duyệt, cập nhật trạng thái và ngày kích hoạt; chỉ cho phép giao dịch sau thời điểm hiệu lực.

Việc tái kích hoạt không tự xóa lệnh phong tỏa, khoản giữ chỗ, khoản phải thu hoặc hạn chế độc lập khác. Cần kiểm tra từng hạn chế trước khi mở đầy đủ quyền.

### 8.2. Gỡ khóa hoặc giải tỏa

Phải xác định đúng loại khóa. Khóa thẻ, khóa người dùng, khóa kênh số, chặn ghi Nợ và phong tỏa pháp lý có căn cứ gỡ khác nhau. Yêu cầu của khách hàng có thể đủ để mở khóa thẻ bị báo mất nhưng không thể thay thế văn bản giải tỏa do cơ quan có thẩm quyền ban hành.

Khi giải tỏa một phần, hồ sơ phải ghi rõ phần tiền/quyền được khôi phục và phần còn lại tiếp tục bị hạn chế. Người thực hiện cần xác nhận số dư khả dụng sau cập nhật và thông báo kết quả theo quy định.

### 8.3. Đóng tài khoản

Trước khi đóng, ngân hàng cần kiểm tra:

- Số dư còn lại và chỉ thị chuyển/chi trả số dư.
- Khoản giữ chỗ, lệnh chuyển tiền đi, khoản ghi Có đến và giao dịch đang tra soát.
- Lệnh trích nợ tự động, thanh toán định kỳ, thẻ và dịch vụ liên kết.
- Phí, lãi, thuế và nghĩa vụ còn phải thu/trả.
- Khoản vay, tài sản bảo đảm, phong tỏa hoặc nghĩa vụ pháp lý liên quan.
- Người yêu cầu đóng có đúng thẩm quyền và có đáp ứng quy tắc đồng ký không.

Nếu còn khoản tiền chưa rõ kết quả, tài khoản nên ở trạng thái chờ đóng hoặc xử lý theo quy trình riêng cho đến khi giao dịch được xác minh. Không đóng hoàn toàn rồi mất khả năng truy vết khoản hoàn trả hoặc điều chỉnh về sau.

Khi đóng, bút toán chi trả số dư phải đúng người thụ hưởng và đúng chỉ thị. Nếu tài khoản còn 50.000.000 VND và khách hàng yêu cầu chuyển sang tài khoản khác, ngân hàng ghi Nợ tài khoản cũ và ghi Có tài khoản nhận/đối ứng theo tuyến thanh toán; phí đóng hoặc phí chuyển (nếu có) phải được tính riêng. Việc chuyển trạng thái sang đã đóng không thay thế bút toán tất toán.

## 9. Yêu cầu khi tải cao và đối soát trạng thái

Khi số lượng yêu cầu khóa, mở, phong tỏa, giải tỏa hoặc đóng tài khoản tăng nhanh, sai lệch trạng thái có thể làm giao dịch bị từ chối nhầm hoặc được thực hiện trái quyền. Yêu cầu nghiệp vụ cần quy định:

- **Độ trễ:** đo thời gian từ khi tiếp nhận yêu cầu đến khi phê duyệt, cập nhật trạng thái trên các kênh và phản hồi cho khách hàng. Theo dõi SLA theo từng loại thay đổi, p95/p99, tỷ lệ timeout và số yêu cầu đang chờ; mức cụ thể do ngân hàng phê duyệt theo sản phẩm và nghĩa vụ pháp lý.
- **Thời điểm hiệu lực nhất quán:** xác định rõ trạng thái có hiệu lực khi nào; các kênh phải áp dụng cùng thời điểm. Nếu lệnh chuyển tiền và lệnh phong tỏa đến gần như đồng thời, phải có quy tắc thứ tự xử lý và bằng chứng thời gian để xác định lệnh nào được chấp nhận.
- **Số dư chính xác:** việc thêm hoặc gỡ hạn chế chỉ thay đổi số dư khả dụng trong phạm vi được phép; không tự tạo bút toán tiền tệ và không giữ chỗ/giải tỏa hai lần do xử lý lặp.
- **Retry an toàn:** gửi lại cùng yêu cầu khóa/mở/giải tỏa phải trả về kết quả của sự kiện gốc; không tạo thêm hạn chế hoặc giải tỏa vượt phạm vi. Hai yêu cầu hợp lệ độc lập phải có mã, căn cứ và phê duyệt riêng.
- **Kết quả chưa rõ:** timeout không đồng nghĩa trạng thái đã thay đổi hoặc chưa thay đổi. Truy vấn theo mã yêu cầu gốc, kiểm tra nhật ký phê duyệt, trạng thái core banking, quyền trên kênh và khoản giữ chỗ trước khi gửi lại thao tác.
- **Đối soát:** đối chiếu danh sách yêu cầu đã duyệt với trạng thái thực tế trên core banking/kênh, các khoản giữ chỗ/phong tỏa và số dư khả dụng. Các trường hợp thiếu, trùng hoặc sai phạm vi phải có chủ sở hữu và thời hạn xử lý.

Đối với tải cao, không chỉ đo tốc độ phản hồi của màn hình. Cần đo thời gian từ lúc có quyết định đến khi toàn bộ giao dịch mới bị kiểm soát đúng, đồng thời bảo đảm giao dịch đã được chấp nhận trước thời điểm hiệu lực được xử lý theo quy tắc chuyển tiếp. Không được hy sinh tính đúng của số dư hoặc quyền giao dịch để đạt mục tiêu thời gian.

## 10. Ví dụ xử lý trạng thái và quyền giao dịch

### Tình huống A: Chỉ hạn chế một phần số dư

Tài khoản Công ty A có số dư sổ cái 120.000.000 VND. Ngân hàng nhận được yêu cầu hợp lệ phong tỏa một phần số dư 40.000.000 VND trong khi xác minh tranh chấp. Quyết định cho phép tiếp tục nhận khoản thanh toán đến và sử dụng phần tiền không bị phong tỏa.

- Số dư sổ cái ban đầu vẫn là 120.000.000 VND.
- Khoản bị hạn chế là 40.000.000 VND.
- Số dư khả dụng tối đa trước các khoản giữ chỗ khác là 80.000.000 VND.
- Khoản ghi Có 10.000.000 VND được phép nhận theo phạm vi quyết định; sau khi hạch toán, số dư sổ cái là 130.000.000 VND và số dư khả dụng được tính lại theo khoản hạn chế 40.000.000 VND.
- Lệnh chuyển 90.000.000 VND đi bị từ chối vì vượt số dư khả dụng.

Không ghi Nợ 40.000.000 VND vào sổ cái chỉ vì có lệnh phong tỏa một phần số dư. Đây là khoản hạn chế quyền sử dụng, không phải khoản chi tiền.

### Tình huống B: Khóa kênh số nhưng tài khoản còn hoạt động

Khách hàng cá nhân báo mất điện thoại. Ngân hàng khóa Mobile Banking và phương thức xác thực trên thiết bị cũ. Tài khoản thanh toán vẫn được phép nhận lương và nhận tiền chuyển khoản. Khách hàng có thể giao dịch tại quầy sau khi xác minh danh tính theo quy định. Việc mở lại Mobile Banking cần xác thực lại thiết bị và thông tin bảo mật; không cần mở lại tài khoản tiền gửi vì tài khoản chưa bị khóa.

### Tình huống C: Phong tỏa toàn bộ và khoản đến

Ngân hàng nhận được lệnh phong tỏa toàn bộ tài khoản có hiệu lực từ 10:00. Một khoản chuyển đến được hệ thống thanh toán gửi lúc 09:58 nhưng ngân hàng nhận thông điệp lúc 10:02. Không thể chỉ dựa vào thời điểm thông điệp đến để quyết định ghi Có. Cần kiểm tra quy định áp dụng, thời điểm quyền sở hữu/tiếp nhận tiền được xác lập, phạm vi lệnh và quy tắc xử lý khoản đến. Nếu phải đưa vào tài khoản chờ hoặc hoàn trả, hồ sơ cần liên kết với giao dịch gốc và lệnh phong tỏa.

### Tình huống D: Đóng tài khoản có giao dịch chưa rõ kết quả

Khách hàng yêu cầu đóng tài khoản sau khi chuyển 15.000.000 VND nhưng ứng dụng báo timeout. Sao kê chưa hiển thị kết quả cuối cùng. Ngân hàng giữ yêu cầu ở trạng thái chờ đóng, truy vấn mã giao dịch gốc, kiểm tra sổ cái và đối chiếu với hệ thống thanh toán. Nếu giao dịch đã hoàn tất, cập nhật số dư còn lại rồi thực hiện chi trả/đóng. Nếu giao dịch bị từ chối và khoản giữ chỗ được giải tỏa, xác nhận số dư trước khi chi trả. Không tạo thêm lệnh chuyển mới để thử lại và không đóng tài khoản khi khoản 15.000.000 VND chưa được xác định.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Quy trình và chức năng quản lý trạng thái tài khoản được nghiệm thu khi đáp ứng các điều kiện sau:

1. **Phân biệt đúng trạng thái:** chờ kích hoạt, hoạt động, hạn chế, không hoạt động, tạm khóa, phong tỏa, chờ đóng và đã đóng có ý nghĩa, điều kiện vào/ra và quyền giao dịch rõ ràng.
2. **Tách biệt trạng thái với hạn chế:** có thể xác định riêng trạng thái tài khoản, hạn chế ghi Nợ/Có, hạn chế theo loại giao dịch, trạng thái kênh/thẻ và trạng thái từng lệnh.
3. **Ma trận quyền đầy đủ:** mỗi trạng thái xác định được quyền nhận tiền, rút/chuyển tiền, thanh toán tự động, thu phí, ghi lãi, xử lý hoàn trả và giao dịch hậu đóng.
4. **Kiểm soát đúng người thao tác:** người lập, người duyệt, người ký và người quản trị có đúng phạm vi; quy tắc đồng ký/hạn mức được thực hiện trước khi chấp nhận giao dịch.
5. **Có căn cứ thay đổi:** mỗi lần đổi trạng thái/hạn chế lưu lý do, tài liệu, người yêu cầu, người phê duyệt, thời điểm hiệu lực, phạm vi và thời hạn.
6. **Số dư không bị thay đổi sai:** đổi trạng thái tự nó không tạo bút toán Nợ/Có; số dư sổ cái, số dư khả dụng, khoản giữ chỗ và tiền phong tỏa được tính đúng.
7. **Phong tỏa/giải tỏa đúng phạm vi:** hạn chế một phần không chặn toàn bộ nếu quyết định không yêu cầu; giải tỏa một phần không xóa các hạn chế độc lập còn hiệu lực.
8. **Xử lý giao dịch đang chờ:** giao dịch trước/sau thời điểm hiệu lực được xử lý theo quy tắc thứ tự; khoản ghi Nợ, ghi Có, giữ chỗ, hoàn trả và giao dịch đến muộn có trạng thái và bằng chứng.
9. **Tái kích hoạt và đóng đúng điều kiện:** KYC, thẩm quyền, số dư, phí/lãi, lệnh định kỳ, khoản vay, phong tỏa và giao dịch chưa rõ được xử lý trước khi mở đầy đủ quyền hoặc đóng hoàn toàn.
10. **Retry không tạo tác động lặp:** gửi lại cùng mã yêu cầu không tạo thêm lệnh khóa/mở, khoản giữ chỗ, bút toán hoặc thay đổi quyền; hai yêu cầu độc lập có định danh và phê duyệt riêng.
11. **Đối soát được trạng thái:** có thể đối chiếu quyết định đã duyệt với trạng thái core banking, kênh, thẻ, khoản phong tỏa/giữ chỗ và số dư; mọi chênh lệch có người xử lý và thời hạn.
12. **Đáp ứng SLA khi tải cao:** đo được độ trễ tiếp nhận, phê duyệt, cập nhật và đồng bộ trạng thái theo phân vị đã thống nhất; không có giao dịch vượt quyền, ghi nợ trùng hoặc sai số dư dưới tải kiểm thử.
13. **Có lịch sử kiểm toán:** lưu được trạng thái trước/sau, thời điểm, người thao tác, lý do, tài liệu, phê duyệt, giao dịch liên quan và lịch sử gỡ hạn chế; có thể tái dựng quyết định tại thời điểm phát sinh.

## 12. Kết luận quản lý vòng đời tài khoản

Để xác định một giao dịch có được phép hay không, ngân hàng phải kết hợp trạng thái tài khoản, hạn chế cụ thể, quyền của người thao tác, số dư khả dụng, hạn mức và thời điểm hiệu lực của quyết định. Tài khoản hoạt động vẫn có thể bị từ chối một giao dịch; tài khoản không hoạt động vẫn có thể còn số dư; phong tỏa không tự làm giảm số dư sổ cái; và đã đóng không có nghĩa mọi khoản đến muộn đều được bỏ qua.

Mọi thay đổi trạng thái phải có căn cứ, phê duyệt và dấu vết. Khi có giao dịch đang chờ hoặc kết quả timeout, cần truy vấn theo mã gốc và đối soát bút toán, khoản giữ chỗ, trạng thái thanh toán trước khi ghi Nợ, ghi Có, hoàn trả hoặc mở lại quyền. Cách quản lý này bảo đảm quyền giao dịch được áp dụng đúng, số dư không sai lệch và ngân hàng giải trình được từng quyết định trong suốt vòng đời tài khoản.
