# Số dư âm được phép và số dư âm do sai lệch nghiệp vụ

Số dư tài khoản âm có thể là kết quả hợp lệ của một hạn mức thấu chi đã được ngân hàng phê duyệt, nhưng cũng có thể là dấu hiệu giao dịch bị ghi nhận sai, thiếu bút toán đối ứng hoặc xử lý không nhất quán. Hai trường hợp có cách xử lý rất khác nhau: thấu chi được phép là khoản tín dụng khách hàng đã được cấp và sử dụng theo điều kiện; số dư âm do sai lệch nghiệp vụ cần được xác minh, đối soát và điều chỉnh có căn cứ.

Không thể kết luận một tài khoản bị lỗi chỉ vì số dư sổ cái nhỏ hơn 0. Cũng không thể coi mọi số dư âm là thấu chi hợp lệ. Trước khi quyết định, ngân hàng phải kiểm tra hợp đồng/hạn mức, trạng thái tài khoản, từng giao dịch đã ghi sổ, khoản giữ, thời điểm hạch toán và kết quả thanh toán.

Nội dung này tập trung vào cách phân biệt số dư âm được phép với số dư âm phát sinh do sai lệch nghiệp vụ; làm rõ tác động đến số dư, hạn mức, bút toán, quyền phê duyệt và đối soát.

## 1. Phân biệt các khái niệm số dư

### Số dư sổ cái

Số dư sổ cái là số tiền đã được ghi nhận vào tài khoản theo các bút toán đã hạch toán. Với tài khoản tiền gửi, số dư thường được hiểu là số tiền ngân hàng đang có nghĩa vụ trả khách hàng. Khi tổng ghi nợ vượt tổng ghi có, số dư có thể âm nếu sản phẩm và cách hạch toán của ngân hàng cho phép thể hiện khoản thấu chi ngay trên tài khoản.

Số dư sổ cái chỉ thay đổi khi có bút toán được ghi sổ hoặc điều chỉnh hợp lệ. Một lệnh mới tạo, một khoản tiền đang được giữ hoặc một thông báo tiếp nhận thanh toán không tự động làm thay đổi số dư sổ cái.

### Số dư khả dụng

Số dư khả dụng là số tiền khách hàng có thể sử dụng tại thời điểm kiểm tra sau khi xét số dư đã ghi sổ, khoản giữ, phong tỏa, hạn mức và các giới hạn liên quan. Cách tính cụ thể phụ thuộc sản phẩm và quy định ngân hàng. Với tài khoản có hạn mức thấu chi được phép sử dụng, một cách biểu diễn khái quát là:

\[
\text{Khả dụng} =
\max(\text{Số dư sổ cái}, 0)
+ \text{Hạn mức thấu chi chưa sử dụng}
- \text{Khoản giữ}
- \text{Khoản phong tỏa}
- \text{Khoản đã dành chỗ khác}
\]

Cần dùng đúng định nghĩa số dư khả dụng của từng sản phẩm. Công thức trên là cách diễn giải khái quát cho mô hình tài khoản thể hiện dư nợ thấu chi bằng số dư âm: phần số dư dương được cộng với hạn mức chưa sử dụng. Hạn mức chưa sử dụng được xác định từ hạn mức được duyệt trừ phần thấu chi đã sử dụng và các khoản đã dành chỗ theo hợp đồng. Nếu ngân hàng theo dõi khoản vay thấu chi ở sổ phụ riêng, phải lấy dư nợ từ sổ phụ đó thay vì suy ra chỉ từ số dư tài khoản. Một số hệ thống thể hiện hạn mức trong trường riêng; không cộng hạn mức hai lần nếu số dư khả dụng đã bao gồm phần đó.

### Hạn mức thấu chi

Hạn mức thấu chi là mức tín dụng tối đa được ngân hàng chấp thuận để khách hàng chi vượt số tiền thực có trên tài khoản trong điều kiện hợp đồng. Hạn mức không phải số dư tiền gửi và cũng không phải số tiền đã giải ngân.

Ví dụ, tài khoản có số dư sổ cái 2 triệu đồng và hạn mức thấu chi 10 triệu đồng. Nếu không có khoản giữ hoặc giới hạn khác, khả năng chi tổng quát có thể lên tới 12 triệu đồng. Nếu khách hàng đã sử dụng thấu chi 4 triệu đồng sau khi chi hết tiền gửi, phần hạn mức chưa sử dụng còn 6 triệu đồng. Việc có hạn mức 10 triệu đồng không có nghĩa tài khoản đang có 10 triệu đồng tiền gửi.

### Dư nợ thấu chi và hạn mức còn lại

Khi khách hàng chi vượt số dư tiền gửi trong phạm vi được cấp, phần vượt là dư nợ thấu chi. Với mô hình tài khoản thể hiện trực tiếp số dư âm:

- Dư nợ thấu chi có thể được xác định từ phần số dư sổ cái âm, nếu sản phẩm hạch toán theo cách này.
- Hạn mức chưa sử dụng bằng hạn mức được duyệt trừ dư nợ thấu chi và các khoản cam kết/giữ hạn mức khác theo hợp đồng.
- Nếu số dư sổ cái còn dương, khách hàng chưa sử dụng phần thấu chi chỉ vì hạn mức đã được cấp.

Một số ngân hàng theo dõi dư nợ thấu chi ở tài khoản tín dụng riêng và liên kết với tài khoản thanh toán. Khi đó, không nên chỉ lấy phần số dư âm hiển thị để suy ra dư nợ; phải đối chiếu cả tài khoản liên kết và sổ phụ tín dụng.

### Khoản giữ và phong tỏa

Khoản giữ là số tiền được dành cho một giao dịch đã được chấp nhận nhưng chưa nhất thiết đã ghi nợ. Phong tỏa là hạn chế sử dụng một khoản tiền theo hợp đồng, yêu cầu hợp pháp hoặc quyết định kiểm soát. Cả hai có thể làm giảm số dư khả dụng trong khi số dư sổ cái chưa thay đổi.

Ví dụ, số dư sổ cái là 5 triệu đồng, khoản giữ 7 triệu đồng và không có thấu chi. Số dư khả dụng có thể âm 2 triệu đồng, nhưng số dư sổ cái vẫn dương 5 triệu đồng. Đây không phải bằng chứng tài khoản đã vay 2 triệu đồng; đó là kết quả của khoản giữ vượt số dư thực có hoặc cách hiển thị khả dụng của sản phẩm. Cần kiểm tra lý do và tính hợp lệ của khoản giữ.

## 2. Ba tình huống cần phân biệt

Không nên gom mọi số dư âm vào một loại. Trong nghiệp vụ cần nhận diện ít nhất ba tình huống:

| Tình huống | Căn cứ | Cách hiểu |
|---|---|---|
| Số dư âm được phép theo thấu chi | Có hạn mức được duyệt, hợp đồng còn hiệu lực, giao dịch nằm trong phạm vi và không vượt giới hạn | Khoản tín dụng hợp lệ đã được khách hàng sử dụng |
| Số dư âm không có thỏa thuận hoặc vượt giới hạn | Không có hạn mức, hạn mức hết hiệu lực hoặc giao dịch vượt mức được phép | Khoản âm ngoài thỏa thuận/vi phạm giới hạn; cần kiểm soát và xác định nghĩa vụ, không mặc nhiên coi là lỗi hệ thống |
| Số dư âm do sai lệch nghiệp vụ | Bút toán sai, ghi nợ trùng, thiếu ghi có, sai tài khoản/loại tiền, đảo giao dịch không đúng hoặc lỗi xử lý | Số dư không phản ánh đúng giao dịch hợp lệ; cần tra soát và điều chỉnh có căn cứ |

Một khoản âm không có hạn mức có thể phát sinh từ một giao dịch thực sự hợp lệ theo nghĩa nghĩa vụ thanh toán đã phát sinh, nhưng không được phép theo điều kiện tài khoản. Ví dụ, phí hợp lệ được ghi nợ sau khi số dư về 0 có thể tạo khoản âm ngoài thỏa thuận. Ngân hàng phải phân loại là khoản âm chưa được cấp hạn mức và xử lý theo hợp đồng/quy định, không tự gọi đó là lỗi kỹ thuật hoặc tự xóa nợ.

Ngược lại, nếu cùng một lệnh chuyển tiền bị ghi nợ hai lần do gửi lại, phần ghi nợ thứ hai là sai lệch cần điều tra. Nếu khách hàng chủ động xác nhận hai lệnh riêng, mỗi lệnh có mã chỉ thị riêng và đều hợp lệ, hai lần ghi nợ có thể là đúng dù tài khoản đi vào trạng thái thấu chi trong hạn mức.

## 3. Điều kiện để số dư âm được phép

Thấu chi chỉ hợp lệ khi sản phẩm, khách hàng, tài khoản, thời hạn và giao dịch đáp ứng các điều kiện được ngân hàng phê duyệt. Hồ sơ thấu chi cần xác định rõ:

| Nhóm thông tin | Nội dung cần quản lý |
|---|---|
| Chủ thể vay | Khách hàng, người đồng nghĩa vụ/bảo đảm nếu có, người đại diện và thẩm quyền ký |
| Tài khoản liên kết | Số tài khoản thanh toán, loại tiền, chi nhánh/đơn vị quản lý và trạng thái |
| Hạn mức | Số tiền tối đa, loại tiền, cách tính phần đã sử dụng và phần còn lại |
| Thời hạn | Ngày bắt đầu, ngày hết hạn, điều kiện gia hạn hoặc tái xét |
| Lãi suất và phí | Lãi suất, cơ sở tính ngày, thời điểm tính/thu lãi, phí cấp và phí liên quan |
| Mục đích và phạm vi | Loại giao dịch được dùng hạn mức, kênh, người được phép khởi tạo và giới hạn |
| Điều kiện giải ngân | Điều kiện hồ sơ, tài sản bảo đảm, thu nhập hoặc các điều kiện khác nếu sản phẩm yêu cầu |
| Quyền phê duyệt | Cấp phê duyệt hạn mức, cấp duyệt ngoại lệ và thẩm quyền điều chỉnh |
| Thu hồi/giảm hạn mức | Điều kiện giảm, dừng sử dụng, tất toán hoặc thu hồi hạn mức |

### Kiểm tra trước khi cho phép giao dịch

Trước khi chấp nhận giao dịch có thể làm tài khoản âm, ngân hàng cần kiểm tra:

1. Tài khoản có được gắn hạn mức thấu chi hay không.
2. Hạn mức đã được phê duyệt và đang có hiệu lực tại thời điểm kiểm tra hay chưa.
3. Khách hàng và tài khoản còn đáp ứng điều kiện sử dụng không; có bị khóa, phong tỏa, hạn chế hoặc quá hạn nghĩa vụ không.
4. Số dư sổ cái, khoản giữ, khoản phong tỏa và các lệnh đang chờ.
5. Dư nợ thấu chi hiện tại và phần hạn mức còn có thể sử dụng.
6. Giao dịch có thuộc loại được phép sử dụng thấu chi, đúng loại tiền và đúng kênh không.
7. Người khởi tạo/phê duyệt có quyền và hạn mức phù hợp không.

Không chỉ kiểm tra số dư khả dụng hiển thị tại đầu phiên. Nếu có giao dịch đồng thời, hệ thống phải xét phần hạn mức đã được các lệnh khác sử dụng hoặc dành chỗ. Việc hai lệnh cùng đọc một hạn mức cũ có thể khiến tổng sử dụng vượt hạn mức dù từng lệnh riêng lẻ đều nhìn thấy còn đủ.

### Hạn mức có thời hạn và điều kiện

Hạn mức có thể hết hiệu lực, bị giảm, tạm dừng hoặc bị thu hồi. Khi đến ngày hết hạn, ngân hàng phải áp dụng đúng điều kiện gia hạn và xử lý dư nợ còn lại. Không tiếp tục chấp nhận giao dịch mới chỉ vì trường hạn mức vẫn còn số tiền nếu thời hạn đã kết thúc hoặc điều kiện sử dụng không còn đáp ứng.

Nếu hạn mức được gia hạn, lưu quyết định mới, người duyệt, thời điểm hiệu lực và các điều kiện thay đổi. Không ghi đè lịch sử phê duyệt cũ vì cần xác định hạn mức nào có hiệu lực tại thời điểm giao dịch phát sinh.

## 4. Cách số dư âm hợp lệ hình thành và được hoàn trả

### Ví dụ sử dụng thấu chi

Khách hàng có số dư sổ cái 3 triệu đồng và hạn mức thấu chi được duyệt 10 triệu đồng. Không có khoản giữ hoặc phong tỏa. Khách hàng thực hiện một giao dịch thanh toán 8 triệu đồng, thuộc phạm vi sử dụng thấu chi.

- 3 triệu đồng đầu tiên sử dụng tiền gửi hiện có.
- 5 triệu đồng còn lại sử dụng hạn mức thấu chi.
- Số dư sổ cái sau ghi nợ là âm 5 triệu đồng nếu sản phẩm thể hiện thấu chi trực tiếp trên tài khoản.
- Dư nợ thấu chi là 5 triệu đồng.
- Hạn mức thấu chi chưa sử dụng còn 5 triệu đồng.
- Không có khoản giữ khác nên phần khả dụng còn có thể sử dụng theo hạn mức là 5 triệu đồng.

Giao dịch được phép vì tổng mức sử dụng không vượt hạn mức 10 triệu đồng và các điều kiện khác đều đạt.

### Bút toán minh họa

Với mô hình kế toán tách phần tiền gửi và phần cho vay thấu chi, bút toán khái quát cho giao dịch thanh toán 8 triệu đồng ở ví dụ trên có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 3.000.000 | |
| Khoản phải thu cho vay/thấu chi khách hàng | 5.000.000 | |
| Tài khoản thanh toán/đối ứng chuyển tiền | | 8.000.000 |

Đây là cách minh họa bản chất kinh tế: ngân hàng giảm nghĩa vụ tiền gửi 3 triệu đồng, đồng thời phát sinh khoản phải thu thấu chi 5 triệu đồng và thực hiện thanh toán 8 triệu đồng. Tên tài khoản kế toán, cách thể hiện số dư âm trên tài khoản thanh toán và cấu trúc sổ phụ tín dụng phụ thuộc hệ thống tài khoản cùng chính sách kế toán của từng ngân hàng. Không dùng bảng minh họa này thay cho sơ đồ hạch toán đã được phê duyệt.

### Khách hàng nộp tiền để trả thấu chi

Giả sử dư nợ thấu chi đang là 5 triệu đồng. Khách hàng nộp 4 triệu đồng và hợp đồng quy định tiền vào được tự động dùng để giảm dư nợ thấu chi:

- Tiền nhận vào được ghi nhận theo giao dịch nộp tiền.
- Dư nợ thấu chi giảm từ 5 triệu đồng còn 1 triệu đồng.
- Phần hạn mức chưa sử dụng tăng từ 5 triệu đồng lên 9 triệu đồng nếu hạn mức 10 triệu đồng vẫn còn hiệu lực và không có khoản dành chỗ khác.
- Số dư hiển thị trên tài khoản được cải thiện tương ứng; theo mô hình tài khoản âm trực tiếp, số dư chuyển từ âm 5 triệu đồng lên âm 1 triệu đồng.

Nếu hợp đồng quy định tiền vào được ghi có vào tài khoản thanh toán trước rồi mới tự động thu nợ, phải kiểm tra trình tự và bút toán để không ghi có tiền gửi rồi lại thu nợ hai lần. Nếu không có cơ chế tự động thu nợ, tiền vào có thể làm số dư dương hoặc được phân bổ theo điều khoản sản phẩm; không tự giả định mọi khoản tiền vào đều tự động trả thấu chi.

### Tính lãi và phí

Lãi thấu chi thường căn cứ dư nợ thực tế, lãi suất, số ngày sử dụng và quy ước tính ngày theo hợp đồng. Công thức đơn giản để minh họa:

\[
\text{Lãi} =
\text{Dư nợ tính lãi}
\times \text{Lãi suất năm}
\times \frac{\text{Số ngày tính lãi}}{\text{Cơ sở ngày}}
\]

Cơ sở ngày, phương pháp tính dư nợ, cách xử lý ngày nghỉ, thời điểm thu lãi, lãi quá hạn và phí phải theo hợp đồng. Nếu lãi/phí được ghi nợ vào tài khoản đang thấu chi, khoản ghi nợ đó có thể làm dư nợ tăng hoặc vượt hạn mức. Hệ thống phải kiểm tra điều khoản cho phép và cách xử lý khi khoản thu làm vượt giới hạn; không mặc định mọi khoản phí đều được cộng vào thấu chi.

## 5. Số dư âm không được phép và dấu hiệu sai lệch nghiệp vụ

### Âm ngoài hạn mức

Số dư có thể âm dù không có thấu chi được duyệt hoặc đã vượt giới hạn. Các nguyên nhân có thể là phí/lãi hợp lệ được ghi sau khi số dư về 0, giao dịch điều chỉnh, nghĩa vụ thanh toán phát sinh theo hợp đồng hoặc một giao dịch được xử lý trong tình huống ngoại lệ. Đây là khoản âm cần quản lý riêng, không mặc nhiên là lỗi hệ thống.

Ngân hàng cần xác định:

- Giao dịch gây âm có thật và được khách hàng/điều khoản cho phép không.
- Thời điểm giao dịch và chính sách/hợp đồng áp dụng.
- Có hạn mức hoặc dung sai được phê duyệt không.
- Phần âm vượt giới hạn bao nhiêu và từ thời điểm nào.
- Có cần chặn giao dịch tiếp theo, thu hồi nợ, thông báo hoặc chuyển cấp kiểm soát không.

Không cấp bổ sung hạn mức hồi tố chỉ để hợp thức hóa giao dịch đã vượt giới hạn nếu không có phê duyệt hợp lệ.

### Sai lệch do ghi nợ trùng

Một lệnh chuyển tiền bị gửi lại do timeout có thể tạo hai bản ghi nếu ngân hàng không nhận diện cùng chỉ thị. Khi đó, tài khoản bị ghi nợ hai lần dù khách hàng chỉ xác nhận một lệnh. Cần đối chiếu mã chỉ thị, mã giao dịch, thời điểm, số tiền, người thụ hưởng và phản hồi từ hệ thống thanh toán.

Hai lệnh có cùng số tiền và cùng người thụ hưởng chưa chắc là trùng. Nếu khách hàng xác nhận hai chỉ thị độc lập với hai mã riêng và cả hai đều hợp lệ, hai lần ghi nợ là đúng. Không tự động hoàn một giao dịch chỉ vì các thuộc tính bề ngoài giống nhau.

### Thiếu bút toán ghi có hoặc ghi có sai tài khoản

Tiền chuyển đến đã được xác nhận nhưng không được ghi có vào tài khoản đúng có thể làm số dư thấp hơn thực tế. Ngược lại, ghi có nhầm tài khoản làm một tài khoản khác có số dư cao bất thường. Cần kiểm tra thông điệp thanh toán, tài khoản thụ hưởng, mã tham chiếu, tài khoản treo/chờ và bút toán đối ứng.

Không tự ghi có vào tài khoản đang âm chỉ dựa trên số tiền hoặc tên người gửi. Phải xác minh khoản tiền thực sự thuộc khách hàng và chưa được ghi nhận ở nơi khác để tránh ghi có trùng.

### Đảo giao dịch hoặc hoàn tiền sai

Giao dịch thất bại có thể đã được hoàn tiền, nhưng bút toán hoàn bị thiếu hoặc bị ghi trùng. Một khoản ghi nợ có thể đã được đảo trong sổ cái nhưng trạng thái giao dịch vẫn báo thành công, hoặc ngược lại. Cần kiểm tra liên kết giữa bút toán gốc, bút toán đảo/hoàn, mã thanh toán và trạng thái cuối.

Không xóa bút toán gốc. Điều chỉnh phải tạo dấu vết riêng, tham chiếu giao dịch gốc và thể hiện lý do, người thực hiện, người phê duyệt.

### Sai thời điểm hoặc sai loại tiền

Ngày giá trị, múi giờ, thứ tự xử lý cuối ngày hoặc tỷ giá có thể khiến số dư tạm thời khác với kỳ vọng. Giao dịch ngoại tệ có thể có số tiền quy đổi, phí và tỷ giá khác với số tiền hiển thị ban đầu. Cần đối chiếu loại tiền gốc, loại tiền tài khoản, tỷ giá, ngày giá trị, phí và bút toán quy đổi.

Không kết luận sai lệch chỉ từ một ảnh chụp số dư ở thời điểm giữa quá trình xử lý. Tuy nhiên, khác biệt phải có nguyên nhân, quy tắc và thời điểm hoàn tất rõ ràng; không được để chênh lệch kéo dài không có người xử lý.

### Ghi nợ vượt số dư do xử lý đồng thời

Hai giao dịch độc lập cùng kiểm tra số dư trước khi một trong hai ghi sổ có thể cùng được chấp nhận dựa trên một số dư cũ. Nếu không dành chỗ hoặc cập nhật hạn mức nhất quán, tổng ghi nợ có thể vượt số dư và hạn mức. Đây là sai lệch kiểm soát số dư hoặc sử dụng hạn mức, không phải bằng chứng khách hàng đã chủ động yêu cầu thấu chi.

Ví dụ, tài khoản có 5 triệu đồng, không có thấu chi. Hai lệnh riêng, mỗi lệnh 4 triệu đồng, cùng được xử lý đồng thời. Nếu cả hai đều đọc số dư 5 triệu và được chấp nhận, tổng ghi nợ 8 triệu đồng sẽ tạo số dư âm 3 triệu đồng. Nếu khách hàng không có hạn mức và không có căn cứ cho phép, cần điều tra việc kiểm tra số dư và xử lý giao dịch; không tự coi khoản âm là thấu chi hợp lệ.

## 6. Quy trình phân loại và xử lý số dư âm

### Bước 1: Xác nhận loại số dư đang âm

Kiểm tra số dư sổ cái, số dư khả dụng, khoản giữ, phong tỏa, hạn mức thấu chi, dư nợ và thời điểm cập nhật. Nếu chỉ số dư khả dụng âm trong khi số dư sổ cái dương, kiểm tra khoản giữ và giới hạn trước khi kết luận có dư nợ.

### Bước 2: Kiểm tra hồ sơ hạn mức

Tra cứu hợp đồng, quyết định phê duyệt, ngày hiệu lực, ngày hết hạn, số tiền, loại tiền, điều kiện sử dụng, dư nợ hiện tại, phần hạn mức còn lại và các quyết định thay đổi. Xác định chính sách nào có hiệu lực tại thời điểm giao dịch gây âm.

### Bước 3: Truy vết giao dịch tạo ra số âm

Lập danh sách bút toán làm số dư chuyển từ dương sang âm hoặc làm số âm tăng thêm. Với từng giao dịch, đối chiếu mã chỉ thị, mã giao dịch, số tiền, loại tiền, tài khoản, thời điểm tiếp nhận, thời điểm ghi sổ, người khởi tạo, người phê duyệt, trạng thái thanh toán và bút toán đối ứng.

Kiểm tra các khoản ghi có đến, giao dịch hoàn/đảo, phí/lãi, lệnh định kỳ, khoản giữ và giao dịch cuối ngày có liên quan.

### Bước 4: Phân loại nguyên nhân

| Kết quả kiểm tra | Phân loại | Hướng xử lý |
|---|---|---|
| Có hạn mức còn hiệu lực, giao dịch đúng phạm vi và trong giới hạn | Thấu chi được phép | Ghi nhận dư nợ, lãi/phí và theo dõi hạn mức |
| Không có hạn mức hoặc vượt hạn mức nhưng giao dịch có căn cứ hợp lệ | Âm ngoài thỏa thuận/ngoại lệ | Chuyển kiểm soát, quản lý khoản phải thu và áp dụng hạn chế theo chính sách |
| Cùng một chỉ thị bị ghi nợ nhiều lần | Sai lệch ghi nợ trùng | Tra soát, xác định giao dịch đúng và hoàn/đảo phần sai có căn cứ |
| Có khoản tiền đến nhưng thiếu ghi có hoặc ghi có sai tài khoản | Sai lệch ghi có | Xác minh nguồn tiền, tài khoản treo và thực hiện ghi có/điều chỉnh được duyệt |
| Sai số tiền, loại tiền, tỷ giá hoặc ngày giá trị | Sai lệch dữ liệu/hạch toán | Đối chiếu chứng từ và sửa theo quy trình điều chỉnh |
| Số dư âm chỉ do khoản giữ/phong tỏa | Chênh lệch giữa sổ cái và khả dụng | Xác minh tính hợp lệ, thời hạn và điều kiện giải phóng khoản giữ |
| Chưa đủ bằng chứng | Chưa xác định | Giữ trạng thái tra soát, không tự ghi có/ghi nợ để cân số dư |

### Bước 5: Quyết định giao dịch tiếp theo

Nếu là thấu chi được phép, cho phép giao dịch tiếp tục trong phần hạn mức còn lại và các điều kiện khác. Nếu âm ngoài thỏa thuận, có thể chặn giao dịch làm tăng thêm dư nợ, yêu cầu nộp tiền, chuyển cấp hoặc xử lý theo quy định. Nếu là sai lệch nghiệp vụ, áp dụng biện pháp ngăn phát sinh thêm sai lệch và bảo toàn bằng chứng.

Không tự khóa toàn bộ tài khoản nếu chỉ cần chặn một chức năng; cũng không cho phép giao dịch mới khi chưa xác định được số dư thực tế và khả năng thanh toán. Phạm vi hạn chế cần có lý do, người phê duyệt, thời điểm bắt đầu và điều kiện gỡ bỏ.

### Bước 6: Điều chỉnh và xác nhận

Chỉ thực hiện bút toán điều chỉnh khi đã xác định nguyên nhân, số tiền, tài khoản đúng và căn cứ. Bút toán hoàn/đảo phải tham chiếu giao dịch gốc; bút toán ghi có bổ sung phải có bằng chứng nguồn tiền; bút toán điều chỉnh nội bộ không được làm sai số dư khách hàng.

Sau điều chỉnh, đọc lại số dư sổ cái, số dư khả dụng, dư nợ thấu chi, hạn mức còn lại và trạng thái giao dịch. Lưu người lập, người duyệt, thời điểm và kết quả đối soát.

## 7. Quyền phê duyệt và hạn mức liên quan

### Phê duyệt cấp hạn mức

Hạn mức thấu chi là một quyết định tín dụng. Cấp phê duyệt phụ thuộc chính sách tín dụng, phân khúc khách hàng, số tiền, tài sản bảo đảm, mức rủi ro và thẩm quyền được phân công. Hồ sơ cần lưu đề xuất, kết quả thẩm định, quyết định, điều kiện giải ngân/sử dụng và thời hạn.

Nhân viên vận hành tài khoản không được tự tạo hoặc tăng hạn mức chỉ vì tài khoản đang âm. Mọi thay đổi hạn mức, gia hạn hoặc ngoại lệ vượt giới hạn phải có người đúng thẩm quyền phê duyệt và có thời điểm hiệu lực rõ ràng.

### Phê duyệt giao dịch sử dụng thấu chi

Một giao dịch có thể cần phê duyệt riêng dù tài khoản có hạn mức thấu chi. Ví dụ, giao dịch vượt ngưỡng, giao dịch tại kênh đặc biệt hoặc giao dịch do người đại diện khởi tạo có thể cần thêm chữ ký hoặc kiểm soát. Hạn mức tín dụng không thay thế quyền giao dịch của người dùng.

Phải kiểm tra đồng thời:

- Hạn mức thấu chi của tài khoản còn hiệu lực và đủ phần chưa sử dụng.
- Người khởi tạo có quyền thực hiện loại giao dịch đó.
- Người phê duyệt đáp ứng quy tắc ký/duyệt và hạn mức giao dịch.
- Giao dịch nằm trong phạm vi sản phẩm, mục đích và kênh được chấp nhận.
- Không có hạn chế hoặc sự kiện làm dừng quyền sử dụng.

### Giảm, tạm dừng hoặc thu hồi hạn mức

Khi ngân hàng giảm hoặc thu hồi hạn mức, cần xác định ngày hiệu lực, dư nợ đang sử dụng, lệnh đã được tiếp nhận và giao dịch định kỳ. Hạn mức còn lại có thể giảm về 0 trong khi dư nợ hiện hữu vẫn còn nghĩa vụ thanh toán. Không xóa dư nợ chỉ vì hạn mức mới bằng 0.

Nếu hạn mức giảm thấp hơn dư nợ hiện tại, phần vượt phải được quản lý như khoản vượt giới hạn theo quyết định và hợp đồng. Không tự động ghi nợ thêm hoặc thu hồi ngay toàn bộ dư nợ nếu chưa có căn cứ và lịch xử lý.

## 8. Phân biệt retry với hai lệnh hợp lệ

Đây là điểm kiểm soát quan trọng khi điều tra số dư âm do ghi nợ trùng.

### Một lệnh bị gửi lại

Khách hàng có số dư khả dụng 6 triệu đồng và gửi một lệnh chuyển 4 triệu đồng. Ngân hàng đã ghi nợ nhưng ứng dụng không nhận được phản hồi. Khách hàng gửi lại cùng lệnh vì tưởng lần trước chưa thành công.

Lần gửi lại phải mang cùng mã chỉ thị hoặc khóa nhận diện nghiệp vụ. Hệ thống tra cứu lệnh gốc và trả trạng thái hiện tại; không tạo thêm giao dịch và không ghi nợ lần hai. Nếu cả hai lần gửi bị coi là lệnh mới, số dư có thể giảm thêm 4 triệu đồng và thậm chí chuyển âm dù khách hàng chỉ xác nhận một lần.

### Hai lệnh riêng biệt được khách hàng xác nhận

Khách hàng có số dư 6 triệu đồng và hạn mức thấu chi được duyệt 5 triệu đồng. Khách hàng chủ động xác nhận hai lệnh độc lập, mỗi lệnh 5 triệu đồng, có hai mã chỉ thị khác nhau. Nếu cả hai đều đủ điều kiện và được phép sử dụng thấu chi, tổng ghi nợ 10 triệu đồng làm số dư sổ cái còn âm 4 triệu đồng. Dư nợ thấu chi 4 triệu đồng nằm trong hạn mức 5 triệu đồng; phần hạn mức chưa sử dụng còn 1 triệu đồng.

Hai lệnh này là hợp lệ vì có hai chỉ thị độc lập và tổng sử dụng không vượt hạn mức. Không được hoàn một lệnh chỉ vì hai giao dịch có cùng tài khoản, số tiền hoặc người thụ hưởng.

| Dấu hiệu | Retry cùng một lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Ý chí khách hàng | Một lần xác nhận, thông điệp gửi lại do timeout/mất phản hồi | Hai lần xác nhận độc lập |
| Mã chỉ thị | Cùng mã của lệnh gốc | Hai mã riêng |
| Số lần ghi nợ | Tối đa một lần | Mỗi chỉ thị một lần |
| Tác động đến hạn mức | Chỉ sử dụng hạn mức một lần | Sử dụng hạn mức theo tổng hai lệnh |
| Xử lý đối soát | Xác định bản ghi lặp, hoàn phần ghi nợ sai nếu đã hạch toán | Xác nhận cả hai lệnh và bút toán tương ứng |

Nếu lệnh chưa rõ kết quả, không tạo mã mới để thử lại. Tra cứu sổ cái, khoản giữ và hệ thống thanh toán bằng mã gốc. Nếu hai mã khác nhau nhưng khách hàng chỉ xác nhận một lần, cần điều tra mối liên hệ giữa các chỉ thị thay vì mặc định đó là hai lệnh hợp lệ.

## 9. Giao dịch chưa rõ kết quả và đối soát cuối ngày

### Giao dịch chưa rõ kết quả

Khi lệnh đã được tiếp nhận nhưng chưa rõ đã ghi nợ hoặc thanh toán hay chưa, trạng thái phải là đang xử lý/chờ đối soát. Đối chiếu:

- Mã chỉ thị, mã giao dịch và mã tham chiếu của hệ thống thanh toán.
- Tài khoản nguồn, tài khoản thụ hưởng, số tiền và loại tiền.
- Thời điểm tạo, tiếp nhận, giữ tiền, ghi nợ và gửi thông điệp.
- Bút toán Nợ/Có đã phát sinh và khoản giữ còn tồn tại.
- Kết quả từ ngân hàng nhận/đơn vị thanh toán.
- Hạn mức thấu chi còn lại tại thời điểm giao dịch và trạng thái phê duyệt.

Nếu xác nhận thành công, cập nhật lệnh gốc và giữ bút toán đúng. Nếu xác nhận thất bại, giải phóng khoản giữ hoặc hoàn/đảo theo trạng thái thực tế. Nếu chưa xác định, giữ vụ việc trong hàng đợi tra soát và không ghi nợ lại hoặc tự ghi có để làm số dư về 0.

### Đối soát cuối ngày

Đối soát phải kiểm tra số dư âm theo từng tài khoản, không chỉ tổng số dư toàn hệ thống. Các nhóm cần rà soát:

- Tài khoản âm có hạn mức: dư nợ có nằm trong hạn mức và hạn mức có hiệu lực tại thời điểm giao dịch không.
- Tài khoản âm không có hạn mức: giao dịch nào tạo ra số âm, có căn cứ hợp lệ hay không và ai chịu trách nhiệm xử lý.
- Tài khoản có số dư âm tăng đột ngột: có ghi nợ trùng, thiếu ghi có, sai loại tiền hoặc sai ngày giá trị không.
- Khoản giữ/phong tỏa: có làm số dư khả dụng âm trong khi sổ cái vẫn dương không; khoản giữ có còn hiệu lực không.
- Giao dịch timeout: có lệnh đã ghi nợ nhưng thiếu kết quả hoặc đã thanh toán nhưng thiếu bút toán không.
- Bút toán hoàn/đảo: có khớp số tiền, tài khoản và giao dịch gốc không.
- Hạn mức: có giao dịch được chấp nhận sau khi hạn mức hết hạn, bị giảm hoặc bị thu hồi không.
- Giao dịch đồng thời: có tổng ghi nợ vượt số dư và hạn mức do kiểm tra không nhất quán không.

Mỗi sai lệch cần có mã vụ việc, CIF, tài khoản, loại tiền, số dư trước/sau, mã giao dịch, số tiền, nguyên nhân, mức ảnh hưởng, người xử lý, cấp phê duyệt và kết quả. Điều chỉnh phải truy được về từng bút toán; không sửa trực tiếp số dư tổng.

### Khi tải giao dịch tăng cao

Ngân hàng cần xác định mục tiêu độ trễ theo kênh và loại giao dịch, theo dõi p95/p99, tỷ lệ timeout, số lệnh chờ, số tài khoản chuyển âm, số trường hợp vượt hạn mức và thời gian xử lý sai lệch. Không áp dụng một ngưỡng chung cho mọi giao dịch nếu đặc tính thanh toán khác nhau.

Trong mọi mức tải, phải bảo đảm:

- Kiểm tra số dư và hạn mức dựa trên dữ liệu nhất quán tại thời điểm chấp nhận lệnh.
- Các giao dịch đồng thời phải dành chỗ hoặc cập nhật sử dụng hạn mức sao cho tổng cam kết không vượt số dư cộng phần thấu chi còn lại.
- Một chỉ thị retry chỉ được ghi nợ một lần; hai chỉ thị độc lập được xử lý riêng.
- Khoản giữ phải được tạo, chuyển thành ghi nợ hoặc giải phóng đúng một lần.
- Hạn mức hết hạn/thu hồi phải được áp dụng đồng nhất trên các kênh theo đúng thời điểm hiệu lực.
- Nếu quá thời gian chờ mà chưa có kết quả, giữ trạng thái chưa rõ và tra cứu mã gốc trước khi gửi lại hoặc hoàn tiền.
- Không giảm kiểm tra hạn mức hoặc phê duyệt chỉ để đạt mục tiêu tốc độ.
- Đối soát cuối ngày phải phát hiện được âm do thấu chi hợp lệ, âm ngoài thỏa thuận và âm do sai lệch.

Tốc độ xử lý chỉ đạt yêu cầu khi đi cùng tính đúng của số dư, dư nợ, hạn mức và kết quả thanh toán. Một hệ thống trả kết quả nhanh nhưng cho phép hai lệnh cùng sử dụng một phần hạn mức đã hết không đáp ứng yêu cầu nghiệp vụ.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra cách ngân hàng xác định và xử lý số dư âm. Hạn mức, lãi suất, phí, thời hạn và cấp phê duyệt phải lấy từ hợp đồng/chính sách đã được phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BAL-01 | Tài khoản không có hạn mức, không có giao dịch hoặc khoản giữ | Số dư sổ cái và khả dụng phản ánh đúng số tiền đã ghi sổ |
| BAL-02 | Tài khoản có hạn mức thấu chi còn hiệu lực và giao dịch nằm trong phạm vi | Cho phép sử dụng trong giới hạn; ghi nhận đúng dư nợ và hạn mức còn lại |
| BAL-03 | Hạn mức 10 triệu đồng, dư nợ 5 triệu đồng | Phần hạn mức chưa sử dụng là 5 triệu đồng nếu không có khoản cam kết khác |
| BAL-04 | Giao dịch làm tài khoản âm vượt hạn mức còn lại | Từ chối hoặc chuyển ngoại lệ theo chính sách; không tự tăng hạn mức |
| BAL-05 | Hạn mức đã hết hiệu lực | Không cho sử dụng hạn mức cho giao dịch mới; dư nợ hiện hữu vẫn được theo dõi |
| BAL-06 | Hạn mức bị giảm thấp hơn dư nợ hiện tại | Ghi nhận phần vượt giới hạn và xử lý theo quyết định; không tự xóa dư nợ |
| BAL-07 | Số dư sổ cái dương nhưng số dư khả dụng âm do khoản giữ | Hiển thị đúng hai loại số dư; không tự ghi nhận dư nợ thấu chi |
| BAL-08 | Có khoản phong tỏa hợp lệ | Giảm khả dụng theo đúng số tiền và phạm vi phong tỏa; số dư sổ cái không tự đổi |
| BAL-09 | Thanh toán 8 triệu đồng từ số dư 3 triệu, hạn mức 10 triệu | Nếu đủ điều kiện, ghi nhận 5 triệu dư nợ thấu chi; số dư âm phản ánh đúng |
| BAL-10 | Khách hàng trả 4 triệu đồng trên dư nợ thấu chi 5 triệu | Dư nợ giảm còn 1 triệu và hạn mức còn lại tăng tương ứng nếu điều kiện còn hiệu lực |
| BAL-11 | Thu lãi/phí làm tăng số dư âm | Chỉ thu theo hợp đồng; kiểm tra quy tắc vượt hạn mức và lưu bút toán |
| BAL-12 | Không có hạn mức nhưng phát sinh khoản âm do phí hợp lệ | Phân loại âm ngoài thỏa thuận; không tự coi là lỗi hệ thống hoặc tự xóa khoản phải thu |
| BAL-13 | Một chỉ thị chuyển tiền được gửi lại cùng mã | Chỉ ghi nợ tối đa một lần; trả trạng thái lệnh gốc |
| BAL-14 | Hai chỉ thị riêng có hai mã, được khách hàng xác nhận độc lập | Xử lý riêng; tổng ghi nợ và dư nợ thấu chi phản ánh cả hai nếu đủ điều kiện |
| BAL-15 | Phát hiện hai bút toán ghi nợ cho cùng một chỉ thị | Tạo vụ việc, xác minh giao dịch đúng và hoàn/đảo phần sai có tham chiếu |
| BAL-16 | Có khoản tiền đến nhưng chưa ghi có | Tra soát tài khoản treo và thông điệp; không tự ghi có khi chưa xác minh người thụ hưởng |
| BAL-17 | Giao dịch đã ghi nợ nhưng kết quả thanh toán chưa rõ | Giữ trạng thái chờ đối soát; không ghi nợ lần hai hoặc tự hoàn tiền |
| BAL-18 | Giao dịch hoàn/đảo sau khi thất bại | Bút toán hoàn khớp giao dịch gốc; số dư và dư nợ được cập nhật đúng một lần |
| BAL-19 | Hai giao dịch đồng thời sử dụng hạn mức | Tổng số tiền được chấp nhận không vượt phần hạn mức còn lại và số dư được phép |
| BAL-20 | Hạn mức bị thu hồi trong lúc có lệnh chờ | Phân loại lệnh theo thời điểm hiệu lực và trạng thái; không tự hủy bút toán đã ghi sổ |
| BAL-21 | Đối soát phát hiện số dư âm do sai ngày giá trị hoặc loại tiền | Truy được nguyên nhân và điều chỉnh theo phê duyệt, giữ lịch sử |
| BAL-22 | Cuối ngày có nhiều tài khoản âm | Phân loại riêng thấu chi hợp lệ, âm ngoài thỏa thuận và âm do sai lệch; mỗi vụ việc có người xử lý |
| BAL-23 | Tải cao gây timeout | Giữ mã chỉ thị, trạng thái chưa rõ và khả năng tra soát; không ghi nợ trùng |
| BAL-24 | Điều chỉnh sai lệch đã được phê duyệt | Lưu người lập/duyệt, lý do, mã tham chiếu và số dư trước/sau; không sửa trực tiếp số dư tổng |

Một ca nghiệm thu phải kiểm tra đồng thời số dư sổ cái, số dư khả dụng, khoản giữ/phong tỏa, hạn mức được duyệt, dư nợ thấu chi, hạn mức còn lại, bút toán và trạng thái giao dịch. Chỉ nhìn con số âm trên màn hình không đủ để kết luận đó là thấu chi hợp lệ hay sai lệch nghiệp vụ.

## 11. Những lỗi nghiệp vụ cần tránh

- Coi mọi số dư sổ cái âm là lỗi hệ thống.
- Coi mọi số dư âm là thấu chi được phép mà không kiểm tra hợp đồng, thời hạn và hạn mức còn lại.
- Nhầm số dư khả dụng âm do khoản giữ với dư nợ thấu chi.
- Cộng hạn mức thấu chi hai lần khi hệ thống đã tính hạn mức trong số dư khả dụng.
- Chấp nhận giao dịch dựa trên hạn mức cũ khi hạn mức đã hết hiệu lực hoặc bị thu hồi.
- Tự cấp thêm hạn mức để hợp thức hóa khoản âm phát sinh.
- Tự xóa khoản âm không có hạn mức dù giao dịch gốc có thể là nghĩa vụ hợp lệ.
- Ghi có hoặc hoàn tiền khi giao dịch chưa rõ kết quả.
- Coi hai lệnh cùng số tiền và người thụ hưởng là giao dịch trùng mà không kiểm tra ý chí khách hàng và mã chỉ thị.
- Ghi nợ hai lần cho một lệnh retry hoặc giải phóng một khoản giữ nhiều lần.
- Điều chỉnh số dư tổng mà không tạo bút toán có tham chiếu và phê duyệt.
- Chỉ kiểm tra số dư cuối ngày mà không đối chiếu từng mã giao dịch và hạn mức tại thời điểm phát sinh.

Số dư âm được phép phải có căn cứ tín dụng, giới hạn và lịch sử sử dụng rõ ràng. Số dư âm do sai lệch nghiệp vụ phải được truy ngược đến giao dịch và bút toán gây ra. Nếu chưa đủ bằng chứng, giữ trạng thái cần tra soát; không tự gắn nhãn thấu chi hợp lệ, không tự xóa nợ và không điều chỉnh số dư để làm báo cáo cân bằng.
