# Tiền đang chuyển và khoản ghi có có điều kiện

Trong nghiệp vụ ngân hàng, tiền đã được khách hàng yêu cầu chuyển, đã bị trừ ở ngân hàng gửi hoặc đã đến một khâu thanh toán chưa chắc đã trở thành số dư có thể sử dụng của người thụ hưởng. Có những khoản tiền đang nằm giữa các ngân hàng hoặc tài khoản thanh toán; cũng có những khoản đã được ghi có tạm thời nhưng còn phụ thuộc vào việc thu tiền, xác minh hoặc kết quả tra soát.

Hai khái niệm cần phân biệt là **tiền đang chuyển** (*funds in transit*) và **khoản ghi có có điều kiện** (*conditional/provisional credit*). Tiền đang chuyển mô tả trạng thái của dòng tiền trong quá trình thanh toán. Khoản ghi có có điều kiện mô tả quyền ghi nhận hoặc sử dụng một khoản tiền của khách hàng khi một điều kiện chưa hoàn tất. Một khoản tiền có thể đi qua cả hai trạng thái, nhưng không phải mọi khoản tiền đang chuyển đều được ghi có có điều kiện và không phải mọi khoản ghi có có điều kiện đều phát sinh từ chuyển tiền liên ngân hàng.

## 1. Phân biệt tiền đang chuyển và khoản ghi có có điều kiện

| Khái niệm | Bản chất nghiệp vụ | Tác động đến tài khoản khách hàng |
|---|---|---|
| **Tiền đang chuyển** | Khoản tiền đã được đưa vào quy trình chuyển/thu nhưng chưa hoàn tất quyết toán hoặc phân bổ đến đúng người thụ hưởng. Tiền có thể đang ở ngân hàng gửi, ngân hàng trung gian, hệ thống clearing, tài khoản nostro/vostro hoặc tài khoản chờ phân bổ. | Chưa tự động làm tăng số dư sổ cái hoặc số dư khả dụng của người thụ hưởng. Nếu ngân hàng nhận ghi nhận khoản phải thu hoặc khoản tiền chưa phân bổ, khoản đó được theo dõi ở tài khoản phù hợp cho đến khi đủ điều kiện ghi có. |
| **Khoản ghi có có điều kiện** | Khoản ghi có được ngân hàng ghi nhận tạm thời hoặc cho phép sử dụng có giới hạn trong khi còn chờ một điều kiện như thu tiền cuối cùng, xác minh, kết quả khiếu nại hoặc hoàn tất chứng từ. | Có thể đã làm tăng số dư sổ cái, có thể chỉ là ghi nhớ ngoài sổ cái, hoặc có thể đã ghi có nhưng chưa được tính vào số dư khả dụng. Cách xử lý phải theo sản phẩm và thỏa thuận. |
| **Khoản ghi có cuối cùng** | Khoản tiền đã đáp ứng điều kiện ghi nhận và không còn trạng thái chờ theo quy trình thanh toán liên quan. | Được ghi nhận vào số dư theo đồng tiền tài khoản; được tính vào số dư khả dụng theo quy tắc tài khoản và các hạn chế khác. |

Không được dùng từ “đã nhận tiền” cho cả ba trạng thái. Khi thông báo khách hàng, cần nói rõ ngân hàng đã nhận thông điệp thanh toán, đã nhận tiền quyết toán, đã ghi có vào sổ cái hay đã cho phép sử dụng tiền.

## 2. Các loại số dư liên quan

Để phân tích tiền đang chuyển và ghi có có điều kiện, cần tách số dư sổ cái, số dư khả dụng và các khoản chờ/giữ:

| Loại số dư/khoản mục | Ý nghĩa | Có được dùng để chi tiêu/chuyển đi? |
|---|---|---|
| **Số dư sổ cái** (*ledger/book balance*) | Tổng các bút toán đã ghi nhận trên tài khoản đến mốc hạch toán. Có thể bao gồm khoản ghi có tạm thời nếu chính sách ghi sổ cho phép. | Không phải lúc nào cũng bằng số tiền có thể sử dụng; còn phải xét khoản giữ, phong tỏa, giao dịch chờ và điều kiện sản phẩm. |
| **Số dư khả dụng** (*available balance*) | Số tiền khách hàng được phép sử dụng tại thời điểm tra cứu sau khi xét các khoản ghi nợ, ghi có đủ điều kiện, khoản giữ, phong tỏa và hạn mức được phép. | Là căn cứ chính để xét khả năng rút/chuyển/chi tiêu, cùng các kiểm soát giao dịch khác. |
| **Khoản tiền đang chuyển đến** | Khoản ngân hàng nhận biết sẽ đến hoặc đang được thanh toán nhưng chưa được phân bổ/ghi có cuối cùng. | Không được tính vào số dư khả dụng chỉ vì có thông báo chuyển tiền. |
| **Khoản tiền chờ phân bổ** (*unallocated/suspense receipt*) | Tiền đã vào ngân hàng nhưng chưa xác định được tài khoản thụ hưởng hoặc chưa đủ thông tin để hạch toán đúng. | Không được coi là tiền khả dụng của một khách hàng cụ thể cho đến khi xác minh và phân bổ. |
| **Khoản ghi có tạm thời** (*provisional credit*) | Khoản đã được ghi có theo chính sách nhưng có thể bị đảo nếu điều kiện không được đáp ứng. | Có thể bị loại khỏi số dư khả dụng, hoặc được sử dụng có giới hạn nếu sản phẩm cho phép. |
| **Khoản giữ/đóng băng** (*hold/block*) | Số tiền bị hạn chế sử dụng vì chờ quyết toán, bảo đảm nghĩa vụ hoặc theo quyết định có thẩm quyền. | Không được sử dụng trong phạm vi bị giữ/phong tỏa. |

Một cách biểu diễn khái quát của số dư khả dụng là:

\[
\text{Số dư khả dụng} = \text{Số dư sổ cái} + \text{Khoản ghi có được phép sử dụng} + \text{Hạn mức thấu chi được phép} - \text{Khoản giữ} - \text{Khoản phong tỏa} - \text{Khoản ghi nợ đang chờ}
\]

Đây là cách mô tả nghiệp vụ, không phải công thức bắt buộc cho mọi sản phẩm. Mỗi ngân hàng phải xác định rõ loại khoản nào được cộng/trừ, cách xử lý giao dịch chờ và thời điểm cập nhật. Không cộng toàn bộ tiền đang chuyển hoặc khoản ghi có tạm thời vào số dư khả dụng khi chưa có điều kiện.

## 3. Vòng đời của một khoản tiền đang chuyển

Một khoản chuyển tiền thường đi qua các mốc sau:

1. **Khởi tạo:** người gửi lập lệnh, ngân hàng kiểm tra thông tin, quyền giao dịch, số dư và hạn mức.
2. **Chấp nhận lệnh:** ngân hàng gửi chấp nhận xử lý; tùy quy trình, tiền có thể được giữ hoặc ghi nợ tài khoản nguồn.
3. **Gửi thanh toán:** lệnh được gửi sang hệ thống thanh toán hoặc ngân hàng nhận/trung gian. Đây chưa nhất thiết là xác nhận quyết toán.
4. **Đang chuyển/đang clearing:** khoản tiền được theo dõi ở tài khoản thanh toán, khoản phải thu/phải trả hoặc tài khoản trung gian tương ứng.
5. **Quyết toán:** nghĩa vụ giữa các bên được thanh toán theo kết quả của hệ thống thanh toán.
6. **Phân bổ và ghi có:** ngân hàng nhận xác định đúng tài khoản thụ hưởng, kiểm tra các điều kiện còn lại và ghi có theo chính sách.
7. **Hoàn tất/tra soát:** trạng thái cuối cùng được xác nhận; nếu thất bại hoặc sai lệch thì hoàn trả, đảo hoặc đưa vào xử lý ngoại lệ.

Không phải hệ thống thanh toán nào cũng có cùng tên trạng thái hoặc cùng mốc “quyết toán”. Hồ sơ nghiệp vụ phải định nghĩa trạng thái tương ứng với từng tuyến thanh toán, thời điểm ngân hàng coi tiền đã nhận và căn cứ để ghi có khách hàng.

### Phân biệt tiền chuyển đi và tiền chuyển đến

- **Tiền chuyển đi:** tài khoản khách hàng gửi có thể đã bị ghi nợ sau khi ngân hàng chấp nhận lệnh. Trong thời gian chưa quyết toán, ngân hàng theo dõi nghĩa vụ thanh toán đi. Nếu lệnh thất bại, tiền được hoàn hoặc khoản ghi nợ được đảo theo quy tắc.
- **Tiền chuyển đến:** ngân hàng nhận có thể nhận được thông báo trước khi tiền quyết toán. Chỉ thông báo không đủ để khẳng định tiền đã vào ngân hàng. Nếu tiền đã quyết toán nhưng chưa xác định đúng người thụ hưởng, ghi nhận ở khoản chờ phân bổ và tra soát.
- **Chuyển nội bộ cùng ngân hàng:** nếu cả tài khoản nguồn và tài khoản đích thuộc cùng hệ thống sổ cái và giao dịch đã được ghi nhận đầy đủ, đây thường là bút toán chuyển nội bộ; không nên tiếp tục treo như tiền đang chuyển liên ngân hàng. Nếu chỉ mới nhận yêu cầu hoặc đang chờ phê duyệt, vẫn phải thể hiện trạng thái chờ tương ứng.

## 4. Bút toán minh họa cho tiền đang chuyển

Bút toán cụ thể phụ thuộc mô hình thanh toán và chính sách kế toán, nhưng hồ sơ phải cho phép truy vết tiền gốc, khoản phải thu/phải trả và trạng thái quyết toán.

### Lệnh chuyển tiền đi đã ghi nợ khách hàng

Khách hàng yêu cầu chuyển 20.000.000 VND. Ngân hàng chấp nhận lệnh và ghi nợ tài khoản khách hàng, nhưng hệ thống thanh toán chưa quyết toán.

| Sự kiện | Nợ | Có |
|---|---|---|
| Ghi nợ khách hàng và ghi nhận nghĩa vụ thanh toán | Tiền gửi khách hàng | Phải trả thanh toán/chuyển tiền đi |
| Khi thanh toán được quyết toán | Phải trả thanh toán/chuyển tiền đi | Tiền gửi tại ngân hàng thanh toán/tiền thanh toán |

Sau bút toán đầu, số dư sổ cái của khách hàng giảm 20.000.000 VND. Khoản tiền đang chờ thanh toán nằm ở nghĩa vụ thanh toán của ngân hàng, không còn là số dư khả dụng của khách hàng. Nếu giao dịch thất bại và không còn nghĩa vụ thanh toán, ngân hàng thực hiện bút toán hoàn/đảo tham chiếu lệnh gốc theo đúng số tiền và đồng tiền.

### Tiền chuyển đến đã quyết toán nhưng chưa xác định người thụ hưởng

Ngân hàng nhận 20.000.000 VND từ hệ thống thanh toán nhưng thông tin tài khoản thụ hưởng bị thiếu hoặc không khớp.

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận tiền quyết toán chưa phân bổ | Tiền thanh toán/tiền gửi tại ngân hàng thanh toán | Khoản phải trả chờ phân bổ |
| Sau khi xác minh và phân bổ cho khách hàng | Khoản phải trả chờ phân bổ | Tiền gửi khách hàng |

Trước khi phân bổ, không khách hàng nào được coi là có số dư khả dụng 20.000.000 VND đó. Sau khi phân bổ, số dư sổ cái và số dư khả dụng được cập nhật theo trạng thái tài khoản và các hạn chế khác.

## 5. Khoản ghi có có điều kiện và các cách ghi nhận

Khoản ghi có có điều kiện có thể được xử lý theo một trong các cách sau, tùy sản phẩm và chính sách:

1. **Ghi nhớ ngoài sổ cái:** hiển thị khoản dự kiến nhận hoặc khoản chờ thu nhưng chưa ghi có vào sổ phụ khách hàng. Số dư sổ cái và khả dụng không thay đổi.
2. **Ghi có sổ cái nhưng chưa khả dụng:** khoản ghi có đã xuất hiện trên sổ phụ/số dư sổ cái, nhưng bị giữ khỏi số dư khả dụng cho đến khi hoàn tất điều kiện.
3. **Ghi có tạm thời và cho phép sử dụng:** khách hàng được sử dụng toàn bộ hoặc một phần khoản tiền trước khi có kết quả cuối cùng. Nếu điều kiện không đạt, ngân hàng có quyền đảo/thu hồi theo hợp đồng và quy định áp dụng.

Ba cách này có tác động khác nhau đến số dư, lãi, hạn mức, phí và nghĩa vụ hoàn trả. Không dùng một nhãn “pending credit” chung mà không chỉ rõ khoản tiền có được ghi sổ, có được sử dụng và có thể bị đảo trong trường hợp nào.

### Ví dụ: séc/ủy nhiệm thu chờ thu tiền cuối cùng

Khách hàng nộp chứng từ trị giá 15.000.000 VND. Ngân hàng tiếp nhận chứng từ nhưng chưa nhận tiền cuối cùng từ ngân hàng thanh toán. Tùy sản phẩm, ngân hàng có thể chỉ ghi nhận khoản chờ thu, hoặc cấp một khoản ghi có tạm thời có điều kiện.

Nếu chỉ ghi nhớ ngoài sổ cái, số dư tài khoản khách hàng không tăng. Nếu ngân hàng cấp provisional credit 15.000.000 VND vào sổ cái nhưng giữ toàn bộ số tiền, số dư sổ cái tăng 15.000.000 VND trong khi số dư khả dụng không tăng. Nếu ngân hàng cho sử dụng trước 5.000.000 VND, phần còn lại 10.000.000 VND vẫn bị giữ; ngân hàng phải quản lý rõ phần được sử dụng và phần chưa được sử dụng.

Nếu chứng từ được thu thành công, khoản ghi có được xác nhận cuối cùng và khoản giữ được giải phóng theo chính sách. Nếu chứng từ bị từ chối, ngân hàng đảo khoản ghi có tạm thời hoặc ghi nhận khoản phải thu từ khách hàng nếu khách hàng đã sử dụng tiền và thỏa thuận cho phép. Không được âm thầm làm giảm số dư mà không có bút toán đảo, căn cứ và thông báo phù hợp.

### Ví dụ: ghi có tạm thời trong khiếu nại giao dịch thẻ

Khách hàng khiếu nại một giao dịch thẻ 2.000.000 VND. Theo quy tắc sản phẩm và giai đoạn xử lý, ngân hàng có thể cấp khoản ghi có tạm thời trong thời gian điều tra. Nếu khiếu nại được chấp nhận, khoản ghi có được xác nhận theo kết quả xử lý. Nếu khiếu nại bị từ chối, khoản ghi có tạm thời có thể bị đảo theo điều khoản đã thông báo.

Hồ sơ cần lưu giao dịch gốc, mã khiếu nại, số tiền tạm ghi có, ngày cấp, điều kiện sử dụng, kết quả điều tra, ngày xác nhận/đảo và mọi khoản phí liên quan. Nếu khách hàng đã tiêu khoản ghi có tạm thời trước khi bị đảo, số dư khả dụng có thể không đủ; việc xử lý số dư âm, khoản phải thu hoặc lịch trả phải theo hợp đồng và chính sách ngân hàng.

## 6. Tác động đến số dư, lãi và hạn mức

Khoản tiền đang chuyển và khoản ghi có có điều kiện ảnh hưởng khác nhau đến số dư và quyền sử dụng tiền:

- Tiền đang chuyển đến nhưng chưa được ghi có không làm tăng số dư sổ cái hoặc khả dụng của người thụ hưởng.
- Khoản ghi có tạm thời đã vào sổ cái có thể làm tăng số dư sổ cái, nhưng số dư khả dụng chỉ tăng nếu ngân hàng cho phép sử dụng.
- Khoản ghi có có điều kiện không mặc nhiên được tính để đáp ứng số dư tối thiểu, điều kiện miễn phí, số dư bình quân hoặc điều kiện cấp hạn mức. Phải theo chính sách sản phẩm.
- Nếu khoản ghi có tạm thời được phép sử dụng, số tiền sử dụng có thể bị thu hồi khi điều kiện không đạt; khách hàng có thể phát sinh số dư âm hoặc nghĩa vụ hoàn trả theo thỏa thuận.
- Tiền đang chuyển đi đã bị ghi nợ khách hàng làm giảm số dư theo bút toán đã ghi. Nếu chỉ giữ tiền mà chưa ghi nợ, số dư sổ cái có thể chưa đổi nhưng số dư khả dụng giảm.

### Ví dụ tổng hợp số dư

Tài khoản VND có số dư sổ cái ban đầu 50.000.000 VND. Khách hàng có khoản giữ 5.000.000 VND, khoản ghi có tạm thời 10.000.000 VND đã ghi sổ nhưng chưa được sử dụng, và hạn mức thấu chi được phép là 0.

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái ban đầu | 50.000.000 VND |
| Khoản ghi có tạm thời đã ghi sổ | +10.000.000 VND |
| Số dư sổ cái sau ghi có | 60.000.000 VND |
| Khoản giữ | -5.000.000 VND |
| Phần ghi có tạm thời chưa được phép sử dụng | -10.000.000 VND |
| Số dư khả dụng | 45.000.000 VND |

Nếu điều kiện của khoản ghi có được đáp ứng và ngân hàng giải phóng 10.000.000 VND, số dư khả dụng tăng lên 55.000.000 VND (giả định khoản giữ 5.000.000 VND vẫn còn). Nếu khoản ghi có bị đảo trước khi khách hàng sử dụng, số dư sổ cái giảm về 50.000.000 VND; số dư khả dụng vẫn là 45.000.000 VND khi khoản giữ còn nguyên. Cách tính này giả định khoản ghi có tạm thời đã được đưa vào sổ cái và bị giữ toàn bộ khỏi khả dụng.

### Lãi và ngày giá trị

Phải phân biệt ngày hạch toán (*posting date*) với ngày giá trị (*value date*). Ngày hạch toán cho biết thời điểm bút toán được ghi nhận trên sổ; ngày giá trị xác định thời điểm khoản tiền được tính lãi hoặc được xem là có hiệu lực tài chính theo sản phẩm. Hai ngày có thể khác nhau.

Với khoản ghi có có điều kiện, hợp đồng phải quy định khoản tiền có được tính lãi từ ngày ghi sổ, ngày nhận tiền, ngày quyết toán hay ngày điều kiện hoàn tất. Nếu ghi có tạm thời bị đảo, cách điều chỉnh lãi đã trả/đã tính cũng phải được quy định. Không tự động dùng ngày nhận thông điệp thanh toán làm ngày giá trị khi tiền chưa được quyết toán.

## 7. Tác động đến hạn mức và phí

Hạn mức giao dịch thường căn cứ số dư khả dụng hoặc số dư đủ điều kiện theo chính sách. Vì vậy:

- Tiền đang chuyển đến chưa ghi có không được dùng để tăng hạn mức chi tiêu hoặc hạn mức chuyển tiền.
- Khoản ghi có đã ghi sổ nhưng bị giữ không được tính vào khả dụng nếu chính sách loại trừ.
- Khoản ghi có tạm thời được cho phép sử dụng có thể được tính vào khả dụng nhưng cần xác định rõ liệu có được dùng để đáp ứng điều kiện hạn mức, điều kiện miễn phí hoặc điều kiện tín dụng hay không.
- Khi đảo khoản ghi có tạm thời, ngân hàng phải cập nhật lại số dư khả dụng và mức sử dụng hạn mức; nếu khách hàng đã dùng tiền, cần xác định nghĩa vụ hoàn trả hoặc cách xử lý số dư âm.

Phí chuyển tiền, phí xử lý chứng từ, phí tra soát hoặc phí hoàn trả cần gắn với sự kiện phát sinh. Nếu tiền đang chuyển bị trả về, ngân hàng phải xác định phí nào được hoàn, phí nào được giữ theo biểu phí và thỏa thuận. Không thu phí hoàn trả hoặc tra soát khi sự kiện thu phí chưa phát sinh.

## 8. Ngoại lệ và cách xử lý

| Tình huống | Xử lý nghiệp vụ |
|---|---|
| Có thông báo chuyển tiền nhưng chưa nhận tiền quyết toán | Hiển thị trạng thái đang chuyển/chờ nhận; không ghi có khả dụng chỉ từ thông báo. |
| Đã nhận tiền nhưng thiếu thông tin người thụ hưởng | Ghi nhận khoản chờ phân bổ; xác minh mã tài khoản, tên, đồng tiền và thông tin người gửi trước khi ghi có. |
| Tiền vào sai tài khoản hoặc sai đồng tiền | Đưa vào tra soát; không tự phân bổ sang tài khoản khác chỉ dựa trên tên gần giống. |
| Thanh toán liên ngân hàng bị từ chối | Xác định bên đang giữ tiền và trạng thái ghi nợ nguồn; hoàn/đảo theo kết quả thực tế và tham chiếu gốc. |
| Chứng từ thu tiền bị trả lại | Đảo provisional credit hoặc xử lý khoản phải thu theo điều kiện sản phẩm; cập nhật số dư và thông báo khách hàng. |
| Khoản ghi có tạm thời bị đảo sau khi khách hàng đã sử dụng | Ghi nhận nghĩa vụ phát sinh theo hợp đồng, cập nhật số dư khả dụng và xử lý số dư âm/thu hồi theo chính sách; không xóa lịch sử ghi có ban đầu. |
| Khoản tiền bị phong tỏa hoặc rà soát tuân thủ | Giữ tiền theo phạm vi quyết định; không tự giải phóng chỉ vì đã nhận thông điệp quyết toán. |
| Chênh lệch số tiền giữa thông điệp và tiền quyết toán | Ghi nhận sai lệch, đối chiếu phí/khấu trừ và tra soát; không tự điều chỉnh số dư khách hàng khi chưa có căn cứ. |
| Tiền chuyển đến bị hoàn sau khi đã ghi có | Xác định ghi có là tạm thời hay cuối cùng, căn cứ hoàn trả và trách nhiệm các bên; thực hiện bút toán đảo/đòi hoàn theo quy định. |
| Hệ thống nhận thông điệp trùng | Dùng mã tham chiếu giao dịch gốc để nhận diện cùng một khoản tiền; không ghi có hai lần. |

## 9. Phân biệt gửi lại một lệnh với hai khoản tiền hợp lệ

Đối với chuyển tiền, cần phân biệt **một giao dịch bị gửi lại** với **hai giao dịch độc lập**:

- **Gửi lại cùng một lệnh:** thông điệp được gửi lại do timeout hoặc chưa nhận được xác nhận. Nếu cùng mã tham chiếu duy nhất của giao dịch gốc, ngân hàng phải tra cứu và trả trạng thái đã có; không ghi có, ghi nợ hoặc ghi nhận phí lần thứ hai cho cùng sự kiện.
- **Hai lệnh độc lập:** có hai mã tham chiếu giao dịch riêng, mỗi lệnh được người gửi chủ động tạo và được hệ thống thanh toán chấp nhận riêng. Dù cùng người gửi, người thụ hưởng, số tiền và thời điểm gần nhau, đây vẫn có thể là hai khoản tiền hợp lệ và phải được ghi nhận riêng khi quyết toán.

Không chỉ dựa vào số tiền, tài khoản nguồn, tài khoản đích hoặc thời gian để kết luận trùng. Cần đối chiếu mã tham chiếu, ngân hàng gửi, ngày giá trị, đồng tiền, thông tin quyết toán và lịch sử xử lý. Nếu thông điệp trùng nhưng khác một số trường mô tả, phải tra soát thay vì tự tạo khoản ghi có mới.

Nếu hai khoản tiền độc lập cùng đến một tài khoản, cả hai có thể làm tăng số dư hai lần sau khi từng khoản đủ điều kiện ghi có. Nếu chỉ là một khoản tiền được gửi lại, số dư chỉ tăng một lần. Quy tắc này phải áp dụng cả với tài khoản chờ phân bổ, khoản ghi có tạm thời và khoản tiền đang chờ quyết toán.

## 10. Tải cao, độ trễ và tính đúng của số dư

Khi lưu lượng chuyển tiền lớn, ngân hàng cần đặt mục tiêu độ trễ riêng cho nhận thông điệp, xác nhận quyết toán, phân bổ người thụ hưởng, ghi có và cập nhật số dư khả dụng. Theo dõi p95/p99 theo từng chặng giúp xác định chậm ở ngân hàng gửi, clearing, khâu phân bổ hay sổ tài khoản. Thời gian phản hồi của kênh khách hàng phải tách khỏi thời gian hoàn tất quyết toán liên ngân hàng.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Một khoản thanh toán chỉ tạo một lần ghi có cho cùng mã tham chiếu; thông điệp gửi lại không làm tăng số dư lần thứ hai.
- Hai khoản thanh toán độc lập có mã tham chiếu khác nhau được ghi nhận riêng nếu từng khoản đã quyết toán và đủ điều kiện.
- Số dư sổ cái và số dư khả dụng được cập nhật theo đúng trạng thái; không để tiền đang chuyển hoặc khoản ghi có bị giữ tự động trở thành tiền sử dụng được.
- Việc giữ tiền, ghi có tạm thời và đảo khoản ghi có phải có tham chiếu liên kết và không làm mất lịch sử biến động số dư.
- Nhiều khoản ghi có hoặc ghi nợ đồng thời trên cùng tài khoản phải được phản ánh theo thứ tự hạch toán nhất quán; không làm mất hoặc nhân đôi biến động.
- Nếu kết quả quyết toán chưa rõ, giữ trạng thái chờ xác minh và không tự tạo giao dịch thay thế với mã mới.
- Khi khoản ghi có tạm thời được sử dụng, việc đảo phải tính đến số tiền khách hàng đã sử dụng, số dư còn lại và nghĩa vụ hoàn trả theo hợp đồng.

### Đối soát giao dịch chưa rõ kết quả

Ví dụ, ngân hàng nhận thông điệp báo có 8.000.000 VND nhưng chưa nhận xác nhận quyết toán. Sau đó hệ thống bị timeout. Ngân hàng không được hiển thị “đã ghi có khả dụng” chỉ từ thông điệp ban đầu. Cần tra cứu trạng thái bằng mã tham chiếu tại hệ thống thanh toán, tài khoản nostro/clearing và sổ phụ.

Nếu đã quyết toán, ghi nhận hoặc phân bổ tiền theo đúng tài khoản thụ hưởng. Nếu chưa quyết toán, tiếp tục theo dõi tiền đang chuyển. Nếu tiền đã về nhưng chưa xác định người nhận, giữ ở khoản chờ phân bổ. Nếu bên gửi xác nhận giao dịch thất bại và tiền được hoàn về, cập nhật trạng thái và xử lý các bút toán liên quan. Không tạo khoản ghi có mới chỉ để thử lại thông điệp.

Đối soát cần so sánh tối thiểu mã tham chiếu, số tiền, đồng tiền, tài khoản nguồn/đích, ngày giá trị, trạng thái clearing, số tiền thực nhận, phí/khấu trừ, bút toán sổ cái và số dư khả dụng. Chênh lệch phải được phân loại và gắn người xử lý, thời hạn, bằng chứng và kết quả cuối cùng.

## 11. Đối soát cuối ngày và kiểm soát tồn đọng

Cuối ngày, ngân hàng cần lập danh sách các khoản tiền đang chuyển, khoản chờ phân bổ và khoản ghi có có điều kiện còn tồn tại. Mỗi khoản phải có:

- Mã tham chiếu gốc, ngân hàng gửi/nhận và hệ thống thanh toán liên quan.
- Số tiền, đồng tiền, ngày giao dịch và ngày giá trị.
- Trạng thái hiện tại và mốc xử lý gần nhất.
- Tài khoản nguồn/đích hoặc trạng thái chưa xác định người thụ hưởng.
- Số tiền đã ghi nợ, đã quyết toán, đã ghi có, đang giữ hoặc đã hoàn.
- Điều kiện còn chờ, thời hạn chờ và đơn vị chịu trách nhiệm.
- Bút toán liên quan và chênh lệch đang treo ở tài khoản clearing/suspense nào.

Các đối chiếu quan trọng:

1. Tổng tiền đi đã ghi nợ khách hàng phải khớp với tiền đã quyết toán, tiền còn phải trả, tiền bị từ chối/hoàn và các khoản chênh lệch có giải trình.
2. Tổng tiền đến đã quyết toán phải khớp với tiền đã ghi có khách hàng, tiền chờ phân bổ, tiền bị phong tỏa hoặc tiền hoàn trả.
3. Khoản ghi có tạm thời phải có điều kiện, ngày cấp, số tiền còn bị giữ/được sử dụng và trạng thái xác nhận hoặc đảo.
4. Không có khoản ghi có trùng do thông điệp gửi lại; hai giao dịch độc lập phải có hai tham chiếu và hai bộ chứng từ tương ứng.
5. Số dư sổ cái, số dư khả dụng, khoản giữ và khoản chờ phải khớp với bút toán và quy tắc sản phẩm tại mốc chốt.

Khoản tồn đọng quá thời hạn phải được chuyển tra soát theo tuyến thanh toán. Không tự xóa khoản chờ, tự ghi có hoặc tự đảo chỉ để làm khớp số liệu cuối ngày.

## 12. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Có thông báo chuyển tiền đến nhưng chưa có xác nhận quyết toán | Hiển thị đang chuyển/chờ nhận; không tăng số dư khả dụng của người thụ hưởng. |
| Tiền đã quyết toán nhưng chưa xác định tài khoản nhận | Ghi nhận khoản chờ phân bổ; không tự ghi có cho khách hàng có tên gần giống. |
| Tiền chuyển đi đã ghi nợ khách hàng nhưng clearing chưa quyết toán | Số dư sổ cái khách hàng giảm theo bút toán; nghĩa vụ thanh toán được theo dõi riêng. |
| Giao dịch chuyển đi bị từ chối và tiền được hoàn | Bút toán hoàn/đảo tham chiếu lệnh gốc; số dư được khôi phục đúng đồng tiền và số tiền theo kết quả thực tế. |
| Khoản ghi có tạm thời đã vào sổ cái nhưng chưa được sử dụng | Số dư sổ cái tăng; số dư khả dụng không tăng phần bị giữ. |
| Khoản ghi có có điều kiện được cho phép sử dụng một phần | Chỉ phần được phép mới tính vào khả dụng; phần còn lại tiếp tục bị giữ. |
| Chứng từ thu tiền được chấp nhận cuối cùng | Khoản ghi có được xác nhận và giải phóng khoản giữ theo điều kiện sản phẩm. |
| Chứng từ thu tiền bị từ chối sau provisional credit | Thực hiện bút toán đảo/thu hồi có tham chiếu; xử lý số tiền khách hàng đã sử dụng theo hợp đồng. |
| Ghi có tạm thời trong khiếu nại thẻ | Theo dõi mã khiếu nại, số tiền tạm ghi có, điều kiện và kết quả; chỉ xác nhận hoặc đảo theo kết quả xử lý. |
| Cùng một thông điệp thanh toán được gửi lại | Không ghi có hai lần; trả trạng thái của giao dịch gốc theo mã tham chiếu. |
| Hai khoản chuyển độc lập có cùng số tiền và người thụ hưởng | Nếu mỗi khoản có mã riêng và đã quyết toán, ghi nhận cả hai khoản. |
| Khoản ghi có tạm thời bị đảo sau khi khách hàng đã sử dụng | Số dư được cập nhật đúng; nghĩa vụ hoàn trả/số dư âm được xử lý theo hợp đồng và có thông báo. |
| Timeout khi chưa rõ trạng thái quyết toán | Giữ trạng thái chờ xác minh; tra cứu clearing, nostro và sổ phụ theo mã gốc; không tạo khoản ghi có thay thế. |
| Đối soát cuối ngày | Tiền đi, tiền đến, tiền chờ phân bổ, khoản ghi có tạm thời, khoản giữ và bút toán khớp hoặc có chênh lệch được phân công xử lý. |

Một khoản tiền được quản lý đúng khi ngân hàng xác định được tiền đang ở chặng nào, đã quyết toán hay chưa, đã được ghi sổ hay chỉ ghi nhớ, khách hàng có được sử dụng không, điều kiện nào còn chờ và bút toán nào phản ánh trạng thái đó. Khi phát sinh timeout, hoàn trả hoặc tranh chấp, ngân hàng phải truy được toàn bộ lịch sử theo mã tham chiếu mà không ghi có trùng hoặc làm sai số dư khách hàng.
