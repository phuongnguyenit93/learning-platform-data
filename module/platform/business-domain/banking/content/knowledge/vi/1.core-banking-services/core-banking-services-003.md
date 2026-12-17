# Quan hệ giữa khách hàng, sản phẩm, hợp đồng và tài khoản

Trong ngân hàng lõi, khách hàng, sản phẩm, hợp đồng và tài khoản là bốn đối tượng có liên hệ chặt chẽ nhưng giữ những vai trò khác nhau. Khách hàng là chủ thể tham gia quan hệ với ngân hàng; sản phẩm mô tả gói điều kiện ngân hàng cung cấp; hợp đồng ghi nhận cam kết cụ thể giữa các bên; tài khoản là nơi ngân hàng theo dõi nghĩa vụ và ghi nhận bút toán. Phân biệt đúng bốn đối tượng giúp xác định ai được sử dụng dịch vụ, điều kiện nào đang có hiệu lực, tài khoản nào chịu tác động và số dư hoặc hạn mức nào phải thay đổi sau mỗi giao dịch.

## 1. Bản chất của từng đối tượng

| Đối tượng | Bản chất nghiệp vụ | Định danh thường dùng | Câu hỏi cần trả lời |
|---|---|---|---|
| Khách hàng (Customer/Party) | Cá nhân hoặc tổ chức có quan hệ với ngân hàng, có hồ sơ định danh và các vai trò trong giao dịch. | Mã khách hàng/CIF, mã định danh pháp lý | Chủ thể là ai? Hồ sơ đã được xác minh chưa? Người nào đại diện hoặc được ủy quyền? |
| Sản phẩm (Product) | Bộ quy tắc và điều kiện chuẩn do ngân hàng thiết kế, như tài khoản thanh toán, tiền gửi có kỳ hạn, khoản vay. | Mã sản phẩm, phiên bản điều kiện | Ngân hàng cung cấp dịch vụ gì? Điều kiện, phí, lãi suất và tiêu chí đủ điều kiện là gì? |
| Hợp đồng (Contract/Agreement) | Thỏa thuận cụ thể đã được các bên chấp thuận, ghi nhận quyền, nghĩa vụ, thời hạn và điều kiện áp dụng. | Mã hợp đồng, số khế ước hoặc số thỏa thuận | Ai đã cam kết với ngân hàng? Điều khoản nào áp dụng cho quan hệ này và trong thời gian nào? |
| Tài khoản (Account) | Đối tượng nghiệp vụ dùng để theo dõi số dư, dư nợ, hạn mức và ghi nhận các bút toán phát sinh. | Số tài khoản, mã tài khoản nội bộ | Giao dịch được hạch toán vào đâu? Số dư sổ cái, số dư khả dụng hoặc dư nợ hiện tại là bao nhiêu? |

Không dùng các mã này thay thế cho nhau. Một khách hàng có thể có nhiều hợp đồng và nhiều tài khoản; số tài khoản không phải mã khách hàng. Một sản phẩm có thể được nhiều khách hàng đăng ký; mã sản phẩm không cho biết điều khoản riêng của một khách hàng. Hợp đồng cũng không phải tài khoản: hợp đồng quy định cam kết, còn tài khoản phản ánh việc thực hiện cam kết qua số dư và bút toán.

## 2. Mô hình quan hệ giữa bốn đối tượng

Quan hệ phổ biến có thể mô tả như sau:

```mermaid
flowchart LR
    C[Khách hàng] -->|đăng ký, sở hữu hoặc tham gia| K[Hợp đồng]
    P[Sản phẩm] -->|cung cấp bộ điều kiện| K
    K -->|quy định quyền và nghĩa vụ| A[Tài khoản]
    C -->|chủ sở hữu, đồng sở hữu hoặc người được ủy quyền| A
```

Các quan hệ cần được hiểu theo vai trò nghiệp vụ:

- **Khách hàng – sản phẩm:** một khách hàng có thể sử dụng nhiều sản phẩm; một sản phẩm có thể được nhiều khách hàng sử dụng. Hợp đồng là căn cứ ghi nhận việc một khách hàng cụ thể tham gia sản phẩm với điều kiện áp dụng cụ thể.
- **Sản phẩm – hợp đồng:** một sản phẩm thường làm cơ sở cho nhiều hợp đồng. Hợp đồng cần lưu mã và phiên bản điều kiện sản phẩm đã được chấp thuận để có thể xác định đúng quyền lợi, phí, lãi suất và quy tắc tại thời điểm ký.
- **Khách hàng – hợp đồng:** một hợp đồng có thể có một hoặc nhiều bên tham gia, tùy sản phẩm và chính sách, chẳng hạn người vay và bên đồng nghĩa vụ. Mỗi bên phải có vai trò rõ ràng; người đại diện ký thay không mặc nhiên trở thành chủ thể sở hữu quyền lợi.
- **Hợp đồng – tài khoản:** một hợp đồng có thể tạo một hoặc nhiều tài khoản theo thiết kế sản phẩm. Ví dụ, một quan hệ tín dụng có thể gắn với tài khoản giải ngân và tài khoản thu nợ; một khoản tiền gửi có kỳ hạn có thể gắn với tài khoản tiền gửi và tài khoản nhận tiền khi đáo hạn. Cách liên kết cụ thể phụ thuộc sản phẩm của ngân hàng.
- **Khách hàng – tài khoản:** một khách hàng có thể đứng tên nhiều tài khoản. Một tài khoản có thể có một hoặc nhiều chủ tài khoản, ví dụ tài khoản đồng sở hữu. Người được ủy quyền giao dịch có thể sử dụng tài khoản trong phạm vi cho phép nhưng không vì thế trở thành chủ sở hữu.

Không nên áp đặt một quan hệ một-một cho mọi sản phẩm. Với mỗi loại sản phẩm, ngân hàng cần xác định rõ hợp đồng tạo tài khoản nào, tài khoản có thể liên kết với những hợp đồng nào, vai trò của từng khách hàng và điều kiện đóng hoặc chấm dứt liên kết. Một hợp đồng đang ở trạng thái chờ hoàn tất điều kiện có thể chưa được phép kích hoạt tài khoản; ngược lại, một tài khoản đã mở có thể còn phải duy trì liên kết với hợp đồng trong suốt thời gian nghĩa vụ chưa kết thúc.

## 3. Hồ sơ khách hàng và vai trò của các bên

Hồ sơ khách hàng tập hợp thông tin nhận diện và thông tin phục vụ việc thiết lập, duy trì quan hệ với ngân hàng. Hồ sơ cá nhân thường có thông tin giấy tờ định danh, ngày sinh, địa chỉ và thông tin liên hệ. Hồ sơ tổ chức có thông tin pháp lý, người đại diện, chủ sở hữu hưởng lợi và những người được ủy quyền theo quy định áp dụng.

Trong nghiệp vụ, cần phân biệt ít nhất các vai trò sau:

| Vai trò | Ý nghĩa | Ví dụ |
|---|---|---|
| Chủ thể khách hàng | Cá nhân hoặc tổ chức có quan hệ pháp lý với ngân hàng. | Công ty ký hợp đồng tiền gửi. |
| Chủ tài khoản | Bên có quyền và nghĩa vụ gắn với tài khoản theo hồ sơ mở tài khoản. | Công ty đứng tên tài khoản thanh toán. |
| Đồng chủ tài khoản | Một trong các bên cùng có quyền đối với tài khoản theo thỏa thuận. | Hai cá nhân cùng đứng tên tài khoản. |
| Người đại diện | Người hành động nhân danh khách hàng trong phạm vi đại diện hợp lệ. | Người đại diện theo pháp luật ký hợp đồng cho công ty. |
| Người được ủy quyền/người sử dụng | Người được thực hiện một số thao tác theo phạm vi, thời hạn và phương thức phê duyệt đã đăng ký. | Nhân viên được công ty ủy quyền lập lệnh chuyển tiền. |
| Bên bảo đảm hoặc bên đồng nghĩa vụ | Bên tham gia nghĩa vụ liên quan đến khoản cấp tín dụng nhưng không nhất thiết là chủ tài khoản nhận giải ngân. | Bên bảo lãnh cho khoản vay. |

Quyền của người đại diện hoặc người được ủy quyền phải gắn với phạm vi cụ thể: được xem thông tin hay được lập lệnh, được ký một mình hay cần đồng ký, được giao dịch đến hạn mức nào, trên kênh nào và đến ngày nào. Không suy ra quyền giao dịch chỉ từ việc một người có tên trong hồ sơ khách hàng.

Trạng thái hồ sơ khách hàng cũng cần tách khỏi trạng thái hợp đồng và tài khoản. Hồ sơ chưa hoàn tất xác minh, thông tin định danh hết hiệu lực hoặc khách hàng bị áp dụng biện pháp hạn chế có thể làm một số nghiệp vụ không được thực hiện. Phạm vi ảnh hưởng phải theo quy định pháp lý và chính sách ngân hàng: không tự động giả định mọi tài khoản của khách hàng đều bị khóa chỉ vì một trường hồ sơ thay đổi. Ngược lại, một tài khoản bị phong tỏa theo quyết định riêng không nhất thiết làm toàn bộ hồ sơ khách hàng mất hiệu lực.

Khi cập nhật hồ sơ, cần giữ lịch sử thay đổi và căn cứ xác minh. Sửa tên, địa chỉ hoặc giấy tờ không được làm thay đổi mã khách hàng, lịch sử bút toán hay chủ thể của hợp đồng đã ký. Nếu phát hiện hai hồ sơ trùng một khách hàng, việc hợp nhất hồ sơ phải có quy trình kiểm soát và lưu dấu vết; không được gộp số dư hoặc xóa lịch sử tài khoản như thể các tài khoản chưa từng tồn tại.

## 4. Sản phẩm là bộ điều kiện; hợp đồng là cam kết cụ thể

Sản phẩm định nghĩa các điều kiện chuẩn mà ngân hàng có thể cung cấp. Tùy loại sản phẩm, bộ điều kiện có thể gồm:

- Đối tượng được tham gia, điều kiện mở và yêu cầu hồ sơ.
- Loại tiền, kỳ hạn, số tiền tối thiểu hoặc tối đa.
- Cách tính lãi, thời điểm trả lãi, phí và thuế liên quan.
- Cách nộp, rút, tất toán, gia hạn hoặc trả nợ.
- Hạn mức giao dịch, hạn mức tín dụng và điều kiện tài sản bảo đảm.
- Điều kiện duy trì, tạm ngừng hoặc chấm dứt sản phẩm.

Hợp đồng ghi nhận lựa chọn và thỏa thuận cụ thể của các bên trên cơ sở sản phẩm. Ví dụ, sản phẩm tiền gửi quy định các kỳ hạn và cách tính lãi được cung cấp; hợp đồng tiền gửi của một khách hàng xác định số tiền gửi, kỳ hạn đã chọn, lãi suất được áp dụng, ngày hiệu lực và cách xử lý khi đáo hạn. Với khoản vay, hợp đồng hoặc khế ước xác định số tiền được cấp, lịch trả nợ, lãi suất, phí, tài sản bảo đảm và các điều kiện giải ngân.

Vì vậy, khi tra cứu một giao dịch, không chỉ đọc cấu hình sản phẩm hiện tại. Cần xác định hợp đồng liên quan, phiên bản điều kiện được chấp thuận, các phụ lục sửa đổi và thời điểm hiệu lực. Nếu ngân hàng thay đổi biểu phí hoặc lãi suất của sản phẩm, thay đổi đó chỉ tác động đến hợp đồng hiện hữu theo điều khoản cho phép và quy tắc chuyển tiếp đã công bố; không được mặc định áp dụng hồi tố cho mọi hợp đồng đang hoạt động.

Trạng thái hợp đồng có ý nghĩa trực tiếp đến quyền giao dịch. Các trạng thái thường gặp gồm dự thảo, chờ phê duyệt, chờ ký, có hiệu lực, tạm ngừng, hết hạn, tất toán hoặc chấm dứt. Tên trạng thái có thể khác nhau giữa các ngân hàng, nhưng mỗi trạng thái phải xác định rõ nghiệp vụ nào được phép. Ví dụ, hợp đồng đã được tạo nhưng chưa đủ chữ ký hoặc chưa đáp ứng điều kiện giải ngân không được coi là hợp đồng có hiệu lực để giải ngân.

Khi sửa đổi hợp đồng, cần xác định nội dung thay đổi, người có thẩm quyền chấp thuận, ngày hiệu lực và ảnh hưởng đến tài khoản. Việc đổi địa chỉ liên hệ có thể chỉ cập nhật hồ sơ; việc đổi lãi suất, lịch trả nợ hoặc hạn mức có thể làm thay đổi nghĩa vụ và cần điều chỉnh dữ liệu tài khoản, lịch thu nợ hoặc giới hạn giao dịch từ đúng thời điểm hiệu lực. Lịch sử điều khoản cũ phải được bảo toàn để giải thích các bút toán đã phát sinh.

## 5. Tài khoản, số dư và hạn mức

Tài khoản là nơi ghi nhận các phát sinh tài chính theo quy tắc kế toán và quy tắc sản phẩm. Mỗi tài khoản cần xác định được chủ thể liên quan, loại tài khoản, loại tiền, trạng thái hoạt động, hợp đồng liên kết và quyền giao dịch. Tài khoản thanh toán, tài khoản tiền gửi có kỳ hạn và tài khoản cho vay có bản chất số dư khác nhau; không thể dùng một cách diễn giải số dư cho tất cả.

Đối với tài khoản tiền gửi hoặc thanh toán, cần phân biệt:

- **Số dư sổ cái (ledger/book balance):** số dư được hình thành từ các bút toán đã ghi sổ theo thứ tự hạch toán.
- **Khoản phong tỏa/giữ chỗ:** số tiền chưa được phép sử dụng do lệnh đang xử lý, bảo đảm nghĩa vụ, tranh chấp hoặc quyết định có thẩm quyền.
- **Số dư khả dụng (available balance):** số tiền khách hàng có thể sử dụng tại thời điểm kiểm tra sau khi tính các khoản giữ chỗ, giới hạn và thấu chi được phép.

Một cách diễn đạt khái quát cho tài khoản tiền gửi là:

```text
Số dư khả dụng
  = Số dư sổ cái
  - Các khoản phong tỏa/giữ chỗ còn hiệu lực
  + Phần thấu chi được phép còn có thể sử dụng
```

Đây là mô hình khái quát; cách tính thực tế còn phụ thuộc quy tắc sản phẩm, giao dịch đang chờ, ngày giá trị, phí và chính sách ngân hàng. Không cộng một hạn mức thấu chi vào số dư sổ cái nếu khoản đó chưa được hạch toán thành dư nợ.

Với tài khoản tín dụng hoặc tài khoản theo dõi khoản vay, cần phân biệt dư nợ gốc, lãi đã phát sinh, phí, khoản quá hạn và số tiền còn được phép giải ngân. Hạn mức tín dụng là giới hạn nghĩa vụ được ngân hàng phê duyệt theo hợp đồng; dư nợ đã sử dụng và các khoản cam kết chưa giải ngân có thể cùng ảnh hưởng đến phần hạn mức còn lại theo chính sách. Không coi hạn mức được phê duyệt là tiền mặt đang có trong tài khoản.

Hạn mức có thể xuất phát từ nhiều cấp: chính sách sản phẩm, điều khoản hợp đồng, hạn mức tài khoản, hạn mức theo kênh, hạn mức theo ngày và hạn mức được cấp riêng cho khách hàng. Quy tắc nghiệp vụ phải chỉ rõ các mức nào cùng áp dụng, mức nào có quyền ưu tiên và thời điểm hiệu lực. Khi có nhiều giới hạn đồng thời, giao dịch phải thỏa tất cả giới hạn bắt buộc; không tự chọn một hạn mức thuận lợi hơn để bỏ qua giới hạn còn lại.

## 6. Vòng đời từ hồ sơ đến tài khoản hoạt động

Một luồng mở và sử dụng sản phẩm thường có các bước nghiệp vụ sau:

1. **Thiết lập hoặc tra cứu hồ sơ khách hàng:** xác minh khách hàng, kiểm tra hồ sơ hiện hữu, xác định người đại diện, chủ sở hữu hưởng lợi và người được ủy quyền khi có yêu cầu.
2. **Chọn sản phẩm và kiểm tra điều kiện:** đối chiếu loại khách hàng, mục đích, loại tiền, số tiền, kỳ hạn, điều kiện rủi ro và các yêu cầu riêng của sản phẩm.
3. **Lập và chấp thuận hợp đồng:** ghi nhận các bên, phiên bản sản phẩm, điều khoản, hạn mức, lịch thanh toán, chữ ký/phê duyệt và ngày hiệu lực.
4. **Tạo hoặc liên kết tài khoản:** cấp số tài khoản, xác định loại tiền, chủ tài khoản, vai trò của từng bên, hợp đồng liên kết và các giới hạn áp dụng.
5. **Kích hoạt quyền giao dịch:** chỉ cho phép giao dịch khi hồ sơ, hợp đồng và tài khoản đáp ứng các điều kiện có hiệu lực. Nếu còn điều kiện tiên quyết, tài khoản có thể ở trạng thái chờ hoặc bị giới hạn theo quy định.
6. **Duy trì quan hệ:** cập nhật hồ sơ, xử lý sửa đổi hợp đồng, điều chỉnh hạn mức, phong tỏa/mở phong tỏa, gia hạn hoặc thay đổi người được ủy quyền với đầy đủ căn cứ và ngày hiệu lực.
7. **Tất toán và đóng:** xác định nghĩa vụ còn lại, xử lý lãi/phí, giải tỏa khoản giữ chỗ, ghi nhận bút toán cuối và đóng tài khoản theo điều kiện hợp đồng. Không đóng một tài khoản đang còn dư nợ, số dư chưa xử lý hoặc nghĩa vụ liên kết nếu chính sách chưa cho phép.

Việc chuyển trạng thái phải đồng bộ về mặt nghiệp vụ. Chẳng hạn, hợp đồng đã hết hiệu lực không được tiếp tục cấp quyền giao dịch mới dựa trên điều khoản cũ; tài khoản đóng không được nhận lệnh ghi nợ mới; hồ sơ khách hàng bị hạn chế phải được áp dụng đúng phạm vi nghiệp vụ bị hạn chế. Những bút toán đã ghi sổ trước thời điểm thay đổi trạng thái vẫn phải được giữ để đối chiếu.

## 7. Giao dịch tác động đến đối tượng nào?

Một giao dịch thường không làm thay đổi cả bốn đối tượng cùng lúc. Cần xác định đúng đối tượng được cập nhật và căn cứ cho cập nhật đó.

| Sự kiện nghiệp vụ | Hồ sơ khách hàng | Sản phẩm/hợp đồng | Tài khoản và bút toán |
|---|---|---|---|
| Cập nhật giấy tờ định danh | Cập nhật hồ sơ và lịch sử xác minh. | Chỉ cập nhật thông tin liên quan nếu điều khoản hoặc quy định yêu cầu. | Không tự tạo bút toán hoặc thay đổi số dư. |
| Mở tài khoản thanh toán | Xác định chủ tài khoản và người có quyền giao dịch. | Chọn sản phẩm; hợp đồng/điều khoản mở tài khoản được chấp thuận. | Tạo tài khoản, cấu hình trạng thái, loại tiền và giới hạn ban đầu. |
| Nộp tiền | Xác định khách hàng/người nộp theo yêu cầu nghiệp vụ. | Kiểm tra điều kiện nhận tiền của sản phẩm và tài khoản. | Ghi có tài khoản theo bút toán hợp lệ; số dư thay đổi sau khi ghi sổ. |
| Rút hoặc chuyển tiền | Kiểm tra người lập lệnh và quyền đại diện/ủy quyền. | Kiểm tra điều khoản, giới hạn và điều kiện giao dịch. | Kiểm tra số dư khả dụng; ghi nợ hoặc giữ chỗ theo luồng; cập nhật số dư khi bút toán được ghi sổ. |
| Trả lãi hoặc thu phí | Có thể dùng thông tin khách hàng để xác định đối tượng nhận/chịu phí. | Áp dụng điều khoản và biểu phí có hiệu lực. | Ghi bút toán trả lãi/thu phí vào tài khoản liên quan. |
| Giải ngân khoản vay | Kiểm tra bên vay và người có thẩm quyền nhận/duyệt. | Kiểm tra hợp đồng tín dụng, điều kiện giải ngân và hạn mức còn lại. | Ghi nhận dư nợ và bút toán giải ngân theo tài khoản được chỉ định. |
| Trả nợ | Xác định bên trả và nghĩa vụ cần thanh toán. | Áp dụng lịch trả nợ, thứ tự thu gốc/lãi/phí và quy tắc quá hạn. | Ghi giảm nghĩa vụ theo bút toán; cập nhật dư nợ và hạn mức còn lại theo quy tắc. |

Ví dụ, thay đổi số điện thoại liên hệ không làm tăng hoặc giảm số dư. Ngược lại, một lệnh chuyển tiền hợp lệ làm phát sinh bút toán trên tài khoản nguồn và tài khoản nhận hoặc tài khoản thanh toán trung gian theo luồng chuyển tiền. Việc thay đổi hạn mức theo hợp đồng có thể làm thay đổi khả năng giao dịch nhưng không tự tạo bút toán tiền.

## 8. Phân biệt gửi lại một lệnh chuyển tiền với hai lệnh hợp lệ

Đây là điểm nghiệp vụ quan trọng khi khách hàng không nhận được phản hồi hoặc khi nhiều lệnh được gửi gần nhau. Chỉ dựa vào số tiền, tài khoản nguồn, tài khoản nhận và thời điểm gửi là không đủ để kết luận hai yêu cầu là trùng nhau. Khách hàng có thể chủ động chuyển cùng một số tiền cho cùng người nhận nhiều lần.

| Tình huống | Dấu hiệu nhận diện | Cách xử lý đúng |
|---|---|---|
| Gửi lại cùng một lệnh | Cùng mã yêu cầu nghiệp vụ của bên gửi/kênh, cùng nội dung lệnh và cùng ý định giao dịch; lần gửi lại xảy ra vì chưa nhận được kết quả. | Tra cứu lệnh đã tiếp nhận và trả lại trạng thái/kết quả hiện có. Không tạo thêm giao dịch và không ghi nợ lần thứ hai. |
| Hai lệnh hợp lệ riêng biệt | Hai mã yêu cầu hoặc mã lệnh khác nhau, mỗi lệnh được khách hàng xác nhận riêng và đều đáp ứng điều kiện giao dịch. | Đánh giá từng lệnh. Nếu cả hai đủ số dư khả dụng, hạn mức và quyền phê duyệt thì cả hai được phép ghi nợ, kể cả khi số tiền và người nhận giống nhau. |

Ví dụ minh họa: tài khoản có số dư khả dụng 10 triệu đồng. Khách hàng tạo hai lệnh riêng biệt, mỗi lệnh 4 triệu đồng, với hai mã lệnh khác nhau. Nếu cả hai lệnh đều hợp lệ và không có giới hạn khác ngăn cản, ngân hàng ghi nợ tổng cộng 8 triệu đồng; số dư khả dụng còn 2 triệu đồng. Nếu khách hàng chỉ tạo một lệnh 4 triệu đồng nhưng gửi lại cùng yêu cầu ba lần do mất kết nối, ngân hàng chỉ được ghi nợ 4 triệu đồng một lần.

Nếu hai lệnh riêng biệt cùng yêu cầu 6 triệu đồng trên tài khoản có 10 triệu đồng khả dụng, ngân hàng phải kiểm tra và giữ/ghi nợ theo thứ tự xử lý được quy định. Khi lệnh thứ nhất đã chiếm dụng 6 triệu đồng, lệnh thứ hai không đủ số dư khả dụng và phải bị từ chối hoặc xử lý theo thỏa thuận thấu chi còn hiệu lực. Không được để cả hai lệnh cùng kiểm tra một số dư cũ 10 triệu đồng rồi cùng ghi nợ 6 triệu đồng, làm số dư khả dụng âm trái với hạn mức đã cấp.

Các quy tắc cần được xác định rõ:

- Mỗi ý định chuyển tiền có mã tham chiếu nghiệp vụ ổn định. Gửi lại cùng ý định phải giữ nguyên mã tham chiếu để ngân hàng nhận biết đó là lần gửi lại.
- Hai ý định độc lập phải có mã lệnh riêng, kể cả khi cùng tài khoản nguồn, tài khoản nhận, số tiền và nội dung.
- Không tự động coi hai lệnh là trùng chỉ vì các trường số tiền, người nhận hoặc thời điểm gần nhau giống nhau.
- Việc kiểm tra số dư khả dụng, giữ chỗ và ghi nợ phải bảo đảm các lệnh cạnh tranh trên cùng tài khoản không cùng sử dụng một phần số dư.
- Nếu lệnh đã được ghi nợ nhưng phản hồi bị mất, lần gửi lại phải trả về kết quả của lệnh cũ. Nếu lệnh chưa được tiếp nhận, ngân hàng có thể tiếp nhận theo mã tham chiếu đó mà không tạo hai giao dịch.

## 9. Tải cao, độ trễ và giao dịch chưa rõ kết quả

Trong thời điểm tải cao, việc phản hồi chậm không đồng nghĩa giao dịch thất bại. Một yêu cầu có thể đã được tiếp nhận, đã giữ chỗ, đã ghi sổ hoặc đã chuyển sang hệ thống thanh toán bên ngoài nhưng kết quả chưa kịp trả về kênh khách hàng. Vì vậy, trạng thái nghiệp vụ phải phân biệt rõ **đã tiếp nhận**, **đang xử lý**, **đã ghi sổ/thành công**, **bị từ chối**, **đã đảo/reverse** và **chưa xác định kết quả**. Tên trạng thái cụ thể do ngân hàng quy định, nhưng không được gộp trạng thái chưa xác định vào trạng thái thất bại.

Yêu cầu về độ trễ cần được xác định theo kênh và loại giao dịch. Ngân hàng nên công bố ngưỡng phản hồi cho việc tiếp nhận lệnh và ngưỡng hoàn tất cho từng luồng thanh toán, kèm cách đo ở các phân vị như p95/p99 trong điều kiện tải đã thỏa thuận. Phản hồi tiếp nhận chỉ xác nhận ngân hàng đã nhận trách nhiệm xử lý yêu cầu; nó không nhất thiết xác nhận tiền đã được ghi có cho người nhận. Nếu giao dịch liên ngân hàng cần thời gian chờ xác nhận thanh toán, kênh phải hiển thị trạng thái phù hợp và cho phép tra cứu bằng mã tham chiếu.

Trong tải cao, tính đúng của số dư quan trọng hơn việc hiển thị một số dư tức thời nhưng sai. Các nguyên tắc nghiệp vụ gồm:

- Mọi lệnh ghi nợ trên cùng tài khoản phải được kiểm tra trên số dư khả dụng đã tính đến các lệnh giữ chỗ và bút toán trước đó.
- Một lệnh chỉ được ghi nợ một lần. Việc gửi lại cùng mã tham chiếu không được tạo thêm bút toán.
- Hai lệnh độc lập được xử lý theo thứ tự hoặc cơ chế phân xử đã quy định; không được cùng tiêu thụ một phần số dư.
- Nếu số dư hiển thị được cập nhật chậm hơn sổ cái, phải thể hiện thời điểm dữ liệu hoặc trạng thái đang chờ; không trình bày số dư cũ như số dư khả dụng đã xác nhận.
- Khi có sai lệch giữa trạng thái lệnh, bút toán tài khoản và xác nhận từ hệ thống thanh toán, phải giữ trạng thái chờ đối soát cho đến khi xác định được kết quả.

Với giao dịch chưa rõ kết quả, quy trình xử lý cần truy vấn bằng mã lệnh/mã tham chiếu trên nguồn dữ liệu có thẩm quyền, kiểm tra lịch sử tiếp nhận, bút toán ghi nợ/ghi có, trạng thái tại hệ thống thanh toán và kết quả đối tác. Nếu đã ghi sổ, trả kết quả đã ghi nhận và không ghi nợ lại. Nếu chưa có bút toán và chưa có xác nhận đã thực hiện, tiếp tục xử lý hoặc từ chối theo quy tắc của luồng. Nếu trạng thái bên ngoài chưa rõ, giữ giao dịch ở trạng thái chờ đối soát; không tạo một lệnh mới với mã khác chỉ để thử lại.

Khi phát hiện bút toán sai hoặc ghi nhận trùng, việc điều chỉnh phải tạo dấu vết kế toán có thể kiểm tra, thường thông qua bút toán đảo và bút toán đúng theo quy trình được phê duyệt. Không xóa bút toán gốc để làm cho số dư trông đúng. Với khoản tiền chưa xác định được chủ thể hoặc kết quả thanh toán, ngân hàng xử lý theo quy trình tài khoản chờ/suspense và quy định kế toán nội bộ áp dụng.

Đối soát cuối ngày cần phát hiện tối thiểu các trường hợp: lệnh đã tiếp nhận nhưng không có bút toán tương ứng; có bút toán nhưng thiếu trạng thái hoàn tất; một mã lệnh có nhiều lần ghi nợ; số tiền hoặc loại tiền giữa lệnh và bút toán không khớp; giao dịch phía ngân hàng đã ghi nợ nhưng phía đối tác chưa xác nhận; và giao dịch đã được xác nhận thanh toán nhưng tài khoản nhận chưa được ghi có. Kết quả đối soát phải chỉ ra giao dịch cần tiếp tục xử lý, giao dịch cần điều chỉnh và giao dịch đã khớp, đồng thời lưu căn cứ xử lý.

## 10. Ngoại lệ thường gặp và cách áp dụng quy tắc

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Hồ sơ khách hàng chưa đủ hoặc hết hiệu lực | Kiểm tra yêu cầu định danh và phạm vi hạn chế đang áp dụng. | Không kích hoạt sản phẩm hoặc giao dịch bị hạn chế; không tự ý sửa hồ sơ để vượt kiểm soát. |
| Người lập lệnh không có quyền | Kiểm tra vai trò, phạm vi ủy quyền, thời hạn và yêu cầu đồng ký. | Từ chối lệnh hoặc yêu cầu phê duyệt bổ sung; không ghi nợ tài khoản. |
| Hợp đồng chưa có hiệu lực | Kiểm tra chữ ký, phê duyệt, điều kiện tiên quyết và ngày hiệu lực. | Không cho phép giao dịch dựa trên quyền chưa phát sinh. |
| Hợp đồng hết hạn hoặc bị tạm ngừng | Kiểm tra nghĩa vụ còn lại và nghiệp vụ được phép trong giai đoạn này. | Chặn giao dịch mới theo điều khoản; vẫn cho phép xử lý nghĩa vụ tồn tại nếu hợp đồng/quy định yêu cầu. |
| Tài khoản bị phong tỏa hoặc đóng | Kiểm tra phạm vi phong tỏa, ngày hiệu lực và loại giao dịch bị chặn. | Không cho phép ghi nợ trái hạn chế; việc ghi có hoặc thu hồi tiền tuân theo quyết định và quy tắc riêng. |
| Số dư khả dụng không đủ | Tính lại số dư sau giữ chỗ, giao dịch đang xử lý và thấu chi hợp lệ. | Từ chối hoặc xử lý theo hạn mức được phê duyệt; không làm âm số dư vượt quyền. |
| Vượt hạn mức giao dịch | Kiểm tra hạn mức hợp đồng, tài khoản, kênh và hạn mức ngày. | Yêu cầu phê duyệt bổ sung hoặc từ chối theo quy tắc; lưu rõ giới hạn gây từ chối. |
| Tài khoản và hợp đồng khác loại tiền | Kiểm tra điều khoản chuyển đổi, tỷ giá và phí áp dụng. | Chỉ thực hiện khi có quy tắc quy đổi hợp lệ và ghi nhận đủ thông tin quy đổi. |
| Hợp đồng được sửa đổi trong khi giao dịch đang xử lý | So sánh thời điểm hiệu lực sửa đổi với thời điểm tiếp nhận/ghi sổ và quy tắc chuyển tiếp. | Áp dụng đúng phiên bản điều khoản; không thay đổi hồi tố giao dịch đã hoàn tất nếu không có căn cứ. |
| Gửi lại lệnh sau khi hết thời gian chờ | Tra cứu mã tham chiếu và trạng thái bút toán trước khi quyết định. | Trả trạng thái cũ hoặc tiếp tục xử lý cùng lệnh; không tạo ghi nợ trùng. |

Với tài khoản đồng sở hữu, quy tắc ký lệnh cần theo đúng thỏa thuận: một chủ tài khoản được tự giao dịch hay phải có hai chữ ký; người được ủy quyền có quyền độc lập hay chỉ được lập lệnh chờ duyệt. Với tài khoản của tổ chức, việc một nhân viên có quyền lập lệnh không có nghĩa người đó có quyền phê duyệt. Các quyền này phải được kiểm tra tại thời điểm giao dịch và theo đúng phiên bản ủy quyền còn hiệu lực.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây có thể dùng để kiểm tra một quy trình mở sản phẩm, quản lý hợp đồng và giao dịch trên tài khoản. Giá trị hạn mức, thời gian phản hồi và quy tắc phê duyệt cụ thể phải lấy từ chính sách đã được ngân hàng phê duyệt cho sản phẩm/kênh tương ứng.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Một khách hàng đăng ký sản phẩm đủ điều kiện và hoàn tất hồ sơ, hợp đồng. | Hệ thống liên kết đúng mã khách hàng, mã sản phẩm, phiên bản điều kiện, mã hợp đồng và tài khoản được tạo. |
| AC-02 | Một khách hàng có nhiều sản phẩm và nhiều tài khoản. | Tra cứu từng hợp đồng/tài khoản vẫn xác định được sản phẩm và chủ thể tương ứng; không gộp nhầm số dư giữa các tài khoản. |
| AC-03 | Một hợp đồng có nhiều bên tham gia hoặc một tài khoản có đồng chủ tài khoản. | Vai trò từng bên được lưu riêng; quyền giao dịch và yêu cầu chữ ký được áp dụng đúng thỏa thuận. |
| AC-04 | Người đại diện hoặc người được ủy quyền lập giao dịch. | Chỉ người có quyền còn hiệu lực, đúng phạm vi và hạn mức mới được thực hiện hoặc phê duyệt giao dịch. |
| AC-05 | Sản phẩm được cập nhật biểu phí/điều kiện. | Hợp đồng hiện hữu tiếp tục áp dụng điều khoản đã thỏa thuận, trừ khi có căn cứ và ngày hiệu lực cho phép thay đổi. |
| AC-06 | Hợp đồng chưa hiệu lực, hết hạn hoặc bị tạm ngừng. | Giao dịch bị chặn hoặc giới hạn đúng theo trạng thái và điều khoản; nghĩa vụ đã phát sinh vẫn được theo dõi. |
| AC-07 | Một lệnh chuyển tiền được gửi lại nhiều lần với cùng mã tham chiếu. | Chỉ có một giao dịch nghiệp vụ và tối đa một lần ghi nợ; các lần gửi lại nhận cùng trạng thái/kết quả. |
| AC-08 | Hai lệnh chuyển tiền độc lập có mã riêng, cùng số tiền và cùng người nhận. | Mỗi lệnh được đánh giá độc lập; cả hai được ghi nợ nếu từng lệnh đáp ứng số dư, hạn mức và phê duyệt. |
| AC-09 | Hai lệnh độc lập cạnh tranh số dư trên cùng tài khoản. | Tổng số tiền được giữ chỗ/ghi nợ không vượt số dư khả dụng cộng phần thấu chi hợp lệ; lệnh không đủ điều kiện bị từ chối hoặc chờ theo quy tắc. |
| AC-10 | Kênh khách hàng hết thời gian chờ trong khi kết quả ghi sổ chưa được trả về. | Lệnh được tra cứu bằng mã tham chiếu; trạng thái chưa rõ được giữ để đối soát; không phát sinh lệnh mới hoặc bút toán ghi nợ trùng. |
| AC-11 | Giao dịch chạy trong tải cao theo ngưỡng đã thống nhất. | Độ trễ tiếp nhận và hoàn tất đáp ứng mục tiêu p95/p99 của kênh; số dư khả dụng và thứ tự ghi sổ vẫn chính xác. |
| AC-12 | Đối soát cuối ngày phát hiện thiếu, trùng hoặc lệch bút toán. | Giao dịch được đưa vào danh sách sai lệch có mã tham chiếu, số tiền, tài khoản, nguyên nhân/trạng thái và dấu vết xử lý; không xóa lịch sử bút toán gốc. |
| AC-13 | Tài khoản hoặc khách hàng bị hạn chế trong khi có lệnh mới. | Quyết định cho phép/từ chối dựa trên phạm vi và thời điểm hiệu lực của hạn chế; quyết định được lưu để kiểm tra. |
| AC-14 | Tất toán hợp đồng và đóng tài khoản. | Nghĩa vụ, lãi, phí, khoản giữ chỗ và số dư được xử lý đầy đủ; chỉ đóng khi mọi điều kiện đóng đã thỏa mãn. |

Khi nghiệm thu, cần đối chiếu đồng thời hồ sơ khách hàng, điều khoản hợp đồng, trạng thái tài khoản, lịch sử lệnh và sổ bút toán. Một màn hình hiển thị trạng thái “thành công” chưa đủ chứng minh nghiệp vụ hoàn tất nếu không tìm được bút toán tương ứng; tương tự, một thông báo lỗi từ kênh không chứng minh lệnh chưa được ngân hàng tiếp nhận. Kết quả cuối cùng phải nhất quán giữa quyền của các bên, điều kiện hợp đồng, trạng thái giao dịch và biến động số dư.
