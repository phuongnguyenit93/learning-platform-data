# Trích nợ tự động khi tài khoản có tiền vào trong ngày

Trích nợ tự động khi tài khoản có tiền vào trong ngày là cơ chế ngân hàng kiểm tra khoản phải trả của khách hàng sau khi tài khoản nhận được một khoản tiền đủ điều kiện sử dụng, rồi thu một phần hoặc toàn bộ nghĩa vụ đến hạn theo ủy quyền đã đăng ký. Mục tiêu là thu nợ đúng hạn, giảm thao tác thủ công và bảo đảm mỗi khoản tiền chỉ được sử dụng trong giới hạn số dư khả dụng và phạm vi ủy quyền.

Nghiệp vụ này phải phân biệt rõ **tiền đã ghi Có**, **tiền khả dụng để sử dụng**, **khoản nợ còn phải thu**, **số tiền được phép trích** và **số tiền thực tế được phân bổ vào gốc, lãi, phí**. Một khoản tiền vào chưa chắc đã có thể trích ngay: tiền có thể đang chờ thanh toán, bị phong tỏa, bị giữ chỗ hoặc thuộc tài khoản không được phép trích. Ngược lại, khi khoản tiền đã khả dụng và ủy quyền còn hiệu lực, ngân hàng có thể thực hiện thu theo chính sách đã công bố.

Bài này tập trung vào hồ sơ ủy quyền trích nợ, thời điểm kích hoạt sau khi tiền vào, cách xác định số dư khả dụng, chính sách thu toàn bộ/thu một phần, thứ tự phân bổ giữa nhiều nghĩa vụ, bút toán và biến động số dư, nhiều lần tiền vào trong ngày, retry, timeout, tải cao và đối soát cuối ngày. Thứ tự phân bổ và quyền trích cụ thể phải theo hợp đồng, ủy quyền, quy định áp dụng và chính sách sản phẩm; ví dụ trong bài chỉ là giả định học tập.

## 1. Trích nợ tự động khi có tiền vào là gì?

Khách hàng đã đăng ký ủy quyền cho ngân hàng trích tiền từ một tài khoản thanh toán để thu nợ khoản vay hoặc nghĩa vụ đã xác định. Khi có tiền vào đủ điều kiện trong ngày, ngân hàng kiểm tra:

- Ủy quyền còn hiệu lực và bao phủ đúng tài khoản, hợp đồng, loại nghĩa vụ hay không.
- Khoản tiền vào đã được ghi Có và trở thành số dư khả dụng chưa.
- Tài khoản có bị phong tỏa, giữ chỗ, hạn chế giao dịch hoặc có lệnh ưu tiên khác không.
- Khoản nợ nào đã đến hạn, còn bao nhiêu gốc/lãi/phí chưa thu.
- Chính sách cho phép thu toàn bộ hay thu một phần.
- Số tiền trích có nằm trong giới hạn ủy quyền và không vượt số dư khả dụng không.
- Lệnh trích đã được thực hiện trước đó cho cùng sự kiện tiền vào hay chưa.

Nếu đủ điều kiện, ngân hàng ghi Nợ tài khoản thanh toán và phân bổ số tiền thu được vào các khoản phải thu theo đúng thứ tự đã thỏa thuận. Nếu không đủ điều kiện, hệ thống ghi nhận lý do chưa thu và chờ sự kiện tiếp theo hoặc thực hiện lần quét theo lịch nếu sản phẩm quy định.

## 2. Các chủ thể và hồ sơ ủy quyền trích nợ

Hồ sơ tối thiểu cần xác định:

| Thành phần | Nội dung cần lưu |
|---|---|
| Chủ tài khoản bị trích | Tên, mã khách hàng, số tài khoản và tư cách ký ủy quyền. |
| Bên có nghĩa vụ | Người vay/khách hàng phải trả nợ theo hợp đồng. |
| Tài khoản trích nợ | Tài khoản thanh toán, đồng tiền, trạng thái hoạt động và giới hạn sử dụng. |
| Hợp đồng/khoản vay | Mã hợp đồng, mã khoản vay, các kỳ đến hạn và loại nghĩa vụ được thu. |
| Phạm vi ủy quyền | Gốc, lãi, phí, khoản quá hạn, một hợp đồng hay nhiều hợp đồng. |
| Cách kích hoạt | Khi có tiền vào, quét định kỳ, tại giờ cut-off hoặc kết hợp. |
| Cách xác định số tiền | Thu toàn bộ nghĩa vụ, thu theo số tiền cố định, tỷ lệ, phần trăm hoặc số dư khả dụng. |
| Chính sách thu một phần | Có/không; số tiền tối thiểu và cách phân bổ phần đã thu. |
| Thứ tự ưu tiên | Thứ tự giữa các hợp đồng, kỳ nợ, gốc, lãi và phí. |
| Giới hạn trích | Mức tối đa mỗi lần/ngày/kỳ và quy tắc khi số dư lớn hơn nghĩa vụ. |
| Hiệu lực | Ngày bắt đầu, ngày hết hiệu lực, trạng thái tạm dừng/thu hồi. |
| Thông báo | Kênh, thời điểm và nội dung thông báo trước/sau khi trích. |

Nếu tài khoản trích thuộc người khác với bên vay, ngân hàng phải có ủy quyền hợp lệ của chủ tài khoản và xác định rõ nghĩa vụ được thanh toán. Người đồng ý cho trích tài khoản không tự động trở thành người vay hoặc người bảo lãnh. Nếu ủy quyền chỉ bao phủ một hợp đồng, không được dùng tài khoản đó thu khoản vay khác chỉ vì cùng CIF hoặc cùng nhóm khách hàng.

## 3. Điều kiện kích hoạt sau khi tài khoản nhận tiền

Không phải mọi giao dịch ghi Có đều kích hoạt trích nợ. Cần phân loại trạng thái tiền vào:

| Loại tiền vào | Có thể dùng để trích? | Kiểm soát |
|---|---|---|
| Chuyển khoản nội bộ đã ghi Có và khả dụng | Có, nếu tài khoản và ủy quyền hợp lệ. | Kiểm tra trạng thái ghi sổ và các khoản giữ chỗ. |
| Chuyển khoản liên ngân hàng đã hoàn tất và khả dụng | Có, theo quy tắc ngày giá trị và trạng thái thanh toán. | Không dùng trạng thái chỉ mới gửi/đang xử lý. |
| Nộp tiền mặt đã xác nhận | Có, nếu giao dịch đã ghi Có khả dụng. | Kiểm tra giao dịch có bị treo/đảo hay không. |
| Séc/nhờ thu chưa thanh toán | Không, nếu tiền chưa được xác nhận khả dụng. | Chờ thanh toán cuối cùng theo quy tắc sản phẩm. |
| Khoản tiền đang phong tỏa hoặc giữ chỗ | Không được tính vào phần khả dụng. | Loại khỏi số tiền có thể trích. |
| Khoản ghi Có đang chờ xác minh/đối soát | Chưa trích cho đến khi có trạng thái đủ điều kiện. | Giữ trạng thái pending và kiểm tra lại. |
| Khoản tiền được ghi Có nhưng bị hạn chế mục đích | Chỉ trích nếu điều kiện pháp lý và ủy quyền cho phép. | Không tự động coi mọi số dư là tiền tự do sử dụng. |

Sự kiện kích hoạt nên gắn với thời điểm khoản tiền được ghi nhận là khả dụng, không chỉ thời điểm lệnh chuyển đến ngân hàng. Nếu tiền vào sau cut-off hoặc vào ngày nghỉ, cách xử lý phụ thuộc hợp đồng và quy tắc ngày giá trị; không tự động lùi hoặc đẩy ngày thu nợ.

## 4. Số dư sổ cái và số dư khả dụng

Ngân hàng phải dùng số dư khả dụng để xác định giới hạn trích, không dùng riêng số dư sổ cái (ledger balance). Công thức minh họa:

\[
\text{Số dư khả dụng}
= \text{Số dư sổ cái}
- \text{Khoản phong tỏa/giữ chỗ khác, chưa nằm trong số dư khả dụng}
- \text{Khoản Nợ đã giữ chỗ nhưng chưa hạch toán, chưa tính ở dòng trên}
- \text{Khoản ghi Có đã hạch toán nhưng chưa được phép sử dụng}
- \text{Khoản dự trữ bắt buộc (nếu có)}
\]

Công thức chi tiết tùy sản phẩm và cách ngân hàng quản lý hạn mức thấu chi. Các khoản giữ chỗ/phong tỏa và khoản Nợ đang chờ phải là các phần riêng, không trùng nhau. Chỉ trừ khoản chưa được phản ánh vào số dư khả dụng; nếu một khoản đã được phản ánh vào số dư sổ cái theo cách làm giảm số dư thì không trừ lần hai. Khoản tiền vào chưa hạch toán thường chưa nằm trong số dư sổ cái và không được cộng vào số dư khả dụng. Nếu tài khoản có thấu chi, phải xác định ủy quyền có cho phép dùng phần hạn mức thấu chi để trả nợ hay chỉ được trích từ tiền thực có. Không mặc định ngân hàng được tạo số dư âm chỉ vì khoản vay đã đến hạn.

Ví dụ:

| Thành phần số dư | Số tiền |
|---|---:|
| Số dư sổ cái | 8.000.000 VND |
| Khoản giữ chỗ cho giao dịch thẻ | 1.500.000 VND |
| Lệnh chuyển tiền đã giữ chỗ nhưng chưa hạch toán | 1.000.000 VND |
| Khoản ghi Có đã hạch toán nhưng đang bị giữ/chưa khả dụng | 2.000.000 VND |
| **Số dư khả dụng minh họa** | **3.500.000 VND** |

Nếu nghĩa vụ đến hạn là 5.000.000 VND và chính sách cho phép thu một phần, số tiền trích tối đa theo số dư khả dụng là 3.500.000 VND, trước khi áp dụng các giới hạn khác trong ủy quyền. Không trích 5.000.000 VND và làm tài khoản âm nếu không có quyền thấu chi được thỏa thuận.

## 5. Chính sách thu toàn bộ hoặc thu một phần

Hợp đồng/ủy quyền phải nêu rõ cách xử lý khi số dư khả dụng thấp hơn nghĩa vụ đến hạn:

| Chính sách | Hành vi | Kết quả |
|---|---|---|
| Thu toàn bộ (all-or-nothing) | Chỉ trích khi số dư khả dụng đủ toàn bộ nghĩa vụ và giới hạn trích cho phép. | Nếu thiếu, không ghi Nợ; giữ toàn bộ khoản phải thu chưa thanh toán. |
| Thu một phần (partial collection) | Trích tối đa số tiền khả dụng trong phạm vi được phép. | Dư nợ/nghĩa vụ giảm theo phần được phân bổ; phần còn lại tiếp tục phải thu. |
| Thu số tiền cố định | Trích một số tiền đã thỏa thuận mỗi lần hoặc mỗi kỳ. | Không vượt số dư khả dụng; phần thiếu xử lý theo điều khoản. |
| Thu theo tỷ lệ | Trích tỷ lệ của khoản tiền vào hoặc số dư khả dụng. | Cần giới hạn tối đa/tối thiểu và thứ tự phân bổ rõ ràng. |
| Quét tại cut-off | Tổng hợp tiền khả dụng tại một mốc trong ngày rồi thực hiện thu. | Cần xác định cách tính tiền vào trước/sau cut-off và xử lý nhiều sự kiện. |

Không tự suy ra cho phép thu một phần chỉ vì tài khoản có một phần tiền. Nếu ủy quyền yêu cầu thu toàn bộ, ngân hàng phải chờ đủ tiền hoặc thực hiện quy tắc khác đã thỏa thuận. Nếu cho phép thu một phần, phải ghi rõ phần đã thu và số còn thiếu, không đánh dấu khoản đến hạn là đã tất toán.

## 6. Xác định số tiền được trích

Với chính sách thu một phần, số tiền có thể trích được giới hạn bởi nhiều yếu tố:

\[
\text{Số tiền trích}
= \min(
\text{Nghĩa vụ còn phải thu},
\text{Số dư khả dụng},
\text{Giới hạn ủy quyền còn lại}
)
\]

Nếu ủy quyền có giới hạn tối đa mỗi lần/ngày, phải tính thêm phần giới hạn đã sử dụng trước đó. Nếu tài khoản có nhiều khoản nợ, nghĩa vụ còn phải thu phải được xác định theo thứ tự ưu tiên đã đăng ký. Không trích vượt nghĩa vụ chỉ vì số dư khả dụng lớn.

Ví dụ nghĩa vụ còn phải thu 5.600.000 VND, số dư khả dụng 4.000.000 VND, giới hạn ủy quyền còn lại 3.500.000 VND. Số tiền trích tối đa là 3.500.000 VND, không phải 4.000.000 hoặc 5.600.000 VND.

## 7. Thứ tự phân bổ gốc, lãi và phí

Khi ngân hàng thu một khoản tiền, phải xác định phần tiền được phân bổ vào loại nghĩa vụ nào. Thứ tự có thể khác theo hợp đồng và quy định áp dụng; không có một thứ tự duy nhất phù hợp cho mọi sản phẩm.

Ví dụ thứ tự giả định trong bài:

1. Phí đến hạn hợp lệ.
2. Lãi quá hạn hoặc lãi đến hạn theo thứ tự ưu tiên của hợp đồng.
3. Gốc quá hạn.
4. Lãi trong hạn của kỳ hiện tại.
5. Gốc đến hạn của kỳ hiện tại.

Một số sản phẩm có thể yêu cầu ưu tiên gốc quá hạn trước phí hoặc phân bổ theo thứ tự khác. Hệ thống phải dùng đúng quy tắc được phê duyệt, không tự áp dụng thứ tự ví dụ này cho mọi khoản vay.

Khi một khoản trích được phân bổ nhiều thành phần, tổng phân bổ không được vượt số tiền thực thu. Mỗi thành phần phải liên kết với đúng mã khoản vay, kỳ trả nợ, loại phải thu và ngày giá trị.

## 8. Tình huống thực hành: tài khoản nhận tiền hai lần trong ngày

Công ty Minh Phát có khoản vay tại Ngân hàng A. Công ty đã đăng ký trích nợ tự động từ tài khoản thanh toán CORP-001, VND. Ủy quyền cho phép thu một phần khi có tiền vào trong ngày, theo thứ tự giả định: phí đến hạn, lãi đến hạn, rồi gốc đến hạn. Không cho phép dùng thấu chi.

Nghĩa vụ của kỳ đến hạn:

| Thành phần | Số tiền |
|---|---:|
| Phí hợp lệ còn phải thu | 100.000 VND |
| Lãi đến hạn | 500.000 VND |
| Gốc đến hạn | 5.000.000 VND |
| **Tổng nghĩa vụ** | **5.600.000 VND** |

Số dư khả dụng đầu ngày bằng 0 VND. Trong ngày, tài khoản nhận hai khoản tiền đã hoàn tất và khả dụng:

| Sự kiện tiền vào | Thời điểm | Số tiền |
|---|---|---:|
| CR-001 | 10:00 | 3.000.000 VND |
| CR-002 | 15:00 | 2.000.000 VND |
| **Tổng tiền vào** | | **5.000.000 VND** |

Giả định không có khoản giữ chỗ, lệnh Nợ khác hoặc khoản tiền bị hạn chế. Chính sách cho phép trích một phần ngay khi từng khoản tiền vào trở nên khả dụng.

### Lần trích sau sự kiện CR-001 lúc 10:00

Số dư khả dụng tăng từ 0 lên 3.000.000 VND. Ngân hàng trích 3.000.000 VND và phân bổ:

| Thành phần nghĩa vụ | Số tiền được phân bổ |
|---|---:|
| Phí đến hạn | 100.000 VND |
| Lãi đến hạn | 500.000 VND |
| Gốc đến hạn | 2.400.000 VND |
| **Tổng trích** | **3.000.000 VND** |

Sau lần trích:

| Chỉ tiêu | Số tiền còn lại |
|---|---:|
| Phí đến hạn | 0 VND |
| Lãi đến hạn | 0 VND |
| Gốc đến hạn | 2.600.000 VND |
| **Tổng nghĩa vụ còn phải thu** | **2.600.000 VND** |
| Số dư khả dụng tài khoản | 0 VND |

### Lần trích sau sự kiện CR-002 lúc 15:00

Tài khoản nhận thêm 2.000.000 VND và số tiền trở thành khả dụng. Ngân hàng kiểm tra nghĩa vụ còn phải thu 2.600.000 VND, rồi trích 2.000.000 VND vào gốc:

| Thành phần nghĩa vụ | Số tiền được phân bổ |
|---|---:|
| Phí đến hạn | 0 VND |
| Lãi đến hạn | 0 VND |
| Gốc đến hạn | 2.000.000 VND |
| **Tổng trích** | **2.000.000 VND** |

Sau lần trích thứ hai:

| Chỉ tiêu | Số tiền còn lại |
|---|---:|
| Phí đến hạn | 0 VND |
| Lãi đến hạn | 0 VND |
| Gốc đến hạn | 600.000 VND |
| **Tổng nghĩa vụ còn phải thu** | **600.000 VND** |
| Số dư khả dụng tài khoản | 0 VND |

Tổng tiền trích trong ngày là 5.000.000 VND, bằng tổng hai khoản tiền vào. Nghĩa vụ 600.000 VND còn lại chưa được thanh toán; khoản vay không được đánh dấu tất toán kỳ chỉ vì đã có hai lần trích thành công. Trạng thái quá hạn và cách tính lãi/phí tiếp theo phụ thuộc ngày đến hạn, thời gian ân hạn và điều khoản áp dụng.

## 9. So sánh nếu ủy quyền chỉ cho phép thu toàn bộ

Vẫn dùng nghĩa vụ 5.600.000 VND và hai khoản tiền vào 3.000.000 VND lúc 10:00, 2.000.000 VND lúc 15:00. Nếu ủy quyền quy định chỉ thu toàn bộ:

- Sau CR-001, số dư khả dụng 3.000.000 VND nhỏ hơn 5.600.000 VND; không trích.
- Sau CR-002, tổng số tiền khả dụng là 5.000.000 VND, vẫn nhỏ hơn 5.600.000 VND; không trích.
- Nghĩa vụ 5.600.000 VND tiếp tục phải thu.
- Nếu có khoản tiền vào thứ ba 1.000.000 VND và số dư khả dụng đạt 6.000.000 VND, ngân hàng có thể trích 5.600.000 VND nếu ủy quyền, giới hạn và các điều kiện khác vẫn hợp lệ; phần dư 400.000 VND thuộc khách hàng.

Hai chính sách tạo kết quả khác nhau dù cùng dòng tiền vào. Vì vậy, chính sách thu một phần/toàn bộ phải được ghi trong hồ sơ và thông báo cho khách hàng.

## 10. Nhiều khoản vay cùng trích từ một tài khoản

Một tài khoản có thể được ủy quyền thanh toán nhiều khoản vay hoặc nhiều kỳ đến hạn. Ngân hàng phải xác định thứ tự ưu tiên và phạm vi của từng ủy quyền:

- Khoản đến hạn lâu nhất trước hay khoản có thứ tự ưu tiên theo hợp đồng.
- Khoản vay nào được thu trước nếu nhiều hợp đồng cùng đến hạn.
- Có giới hạn trích tổng mỗi ngày hay giới hạn riêng cho từng hợp đồng.
- Có khoản nào đang bị tranh chấp, tạm dừng hoặc được miễn/giảm không.
- Khi số dư không đủ, phân bổ theo từng hợp đồng hay thu một phần luân phiên.
- Có được dùng tiền vào để trả khoản vay của người khác không và có ủy quyền phù hợp không.

Ví dụ tài khoản có hai nghĩa vụ:

| Khoản vay | Nghĩa vụ còn phải thu | Thứ tự ưu tiên giả định |
|---|---:|---:|
| LN-001 | 2.000.000 VND | 1 |
| LN-002 | 3.000.000 VND | 2 |

Nếu số dư khả dụng là 4.000.000 VND và chính sách thu một phần theo thứ tự ưu tiên, ngân hàng có thể thu đủ 2.000.000 VND cho LN-001 rồi thu 2.000.000 VND cho LN-002. Phần LN-002 còn 1.000.000 VND. Nếu ủy quyền của LN-002 không cho phép thu một phần, ngân hàng phải áp dụng điều khoản riêng của khoản đó; không tự lấy phần tiền còn lại để thu trái ủy quyền.

Không gộp các nghĩa vụ thành một khoản chung nếu cần theo dõi riêng hợp đồng, lãi suất, ngày đến hạn hoặc trạng thái quá hạn.

## 11. Nhiều khoản tiền vào trong cùng ngày

Khi tài khoản nhận nhiều khoản tiền vào, mỗi khoản có thể tạo một sự kiện kích hoạt riêng. Ngân hàng cần quy định:

- Trích ngay sau mỗi khoản tiền vào khả dụng hay gom lại đến mốc quét định kỳ.
- Trích trên toàn bộ số dư khả dụng hay chỉ tối đa bằng số tiền mới vào.
- Nếu lần trích trước chưa hoàn tất, sự kiện tiếp theo được xếp hàng hay chờ đối soát.
- Nếu hai khoản tiền vào được ghi nhận gần như đồng thời, thứ tự xử lý dựa trên thời điểm nào.
- Khi nhiều khoản vay cùng đến hạn, thứ tự ưu tiên được áp dụng thế nào.
- Có một lần quét cuối ngày để thu phần nghĩa vụ còn lại không.

Hai mô hình phổ biến:

| Mô hình | Cách tính | Điểm cần quy định |
|---|---|---|
| Thu theo số tiền mới vào | Số tiền trích không vượt khoản tiền vừa vào, sau khi kiểm tra khả dụng. | Không dùng số dư cũ; phải xác định cách xử lý nhiều khoản tiền vào. |
| Quét số dư khả dụng | Sau sự kiện tiền vào, trích đến mức nghĩa vụ còn phải thu hoặc giới hạn ủy quyền từ tổng số dư khả dụng. | Có thể sử dụng cả tiền đã có trước sự kiện; phải thông báo rõ cho khách hàng. |

Trong tình huống thực hành ở trên, số dư đầu ngày bằng 0 nên hai mô hình cho kết quả giống nhau. Nếu tài khoản đã có sẵn 1.000.000 VND, hai mô hình có thể cho kết quả khác nhau; không được tự chọn cách thu khi ủy quyền chưa xác định.

## 12. Thứ tự ưu tiên giữa trích nợ và giao dịch khác

Một khoản tiền vào có thể đồng thời được dùng cho nhiều giao dịch: trích nợ tự động, lệnh chuyển tiền đã đặt, thanh toán thẻ, lệnh thu phí, phong tỏa hoặc giao dịch khác. Ngân hàng phải có quy tắc ưu tiên rõ:

- Khoản giữ chỗ/phong tỏa hợp lệ có được trừ trước khi tính số dư khả dụng không.
- Lệnh thanh toán đã được xác nhận trước có ưu tiên so với trích nợ tự động không.
- Trích nợ theo ủy quyền có thứ tự nào so với lệnh chuyển tiền do khách hàng chủ động tạo.
- Nếu số dư không đủ cho tất cả, giao dịch nào được thực hiện và giao dịch nào bị từ chối/chờ.
- Có mức số dư tối thiểu được bảo vệ theo sản phẩm hoặc quy định không.

Không được để cùng một số tiền được coi là khả dụng cho hai giao dịch cùng lúc. Nếu 2.000.000 VND đã được giữ chỗ cho lệnh chuyển tiền, số tiền đó phải bị loại khỏi số dư có thể dùng để trích nợ.

## 13. Bút toán khi tiền vào và khi trích nợ

Giả định tài khoản CORP-001 nhận 3.000.000 VND từ nguồn thanh toán và sau đó ngân hàng trích toàn bộ để thu phí, lãi và gốc.

### Khi tiền vào tài khoản

| Bút toán khái quát | Nợ | Có |
|---|---:|---:|
| Ngân hàng nhận tiền/clearing | Tiền mặt, tiền tại ngân hàng khác hoặc tài khoản thanh toán liên quan: 3.000.000 | — |
| Ghi Có tài khoản khách hàng | — | Tiền gửi khách hàng: 3.000.000 |

### Khi trích nợ tự động

Theo thứ tự giả định phí 100.000 VND, lãi 500.000 VND, gốc 2.400.000 VND:

| Bút toán khái quát | Nợ | Có |
|---|---:|---:|
| Ghi Nợ tài khoản thanh toán | Tiền gửi khách hàng: 3.000.000 | — |
| Thu phí phải thu | — | Phí phải thu: 100.000 |
| Thu lãi phải thu | — | Lãi phải thu: 500.000 |
| Thu gốc khoản vay | — | Cho vay khách hàng – gốc: 2.400.000 |
| **Tổng** | **3.000.000** | **3.000.000** |

Tài khoản Có thực tế phải theo hệ thống tài khoản kế toán của ngân hàng. Nếu lãi/phí chưa được ghi nhận phải thu trước đó, tài khoản đối ứng có thể khác; không ghi nhận doanh thu hai lần. Việc thu gốc làm giảm dư nợ gốc; thu lãi/phí chỉ tất toán các khoản phải thu tương ứng.

## 14. Biến động số dư tài khoản và dư nợ khoản vay

Trong ví dụ CR-001:

| Chỉ tiêu | Trước tiền vào | Sau tiền vào | Sau trích nợ |
|---|---:|---:|---:|
| Số dư tài khoản thanh toán | 0 VND | 3.000.000 VND | 0 VND |
| Dư nợ gốc khoản vay | 5.000.000 VND | 5.000.000 VND | 2.600.000 VND |
| Lãi đến hạn | 500.000 VND | 500.000 VND | 0 VND |
| Phí đến hạn | 100.000 VND | 100.000 VND | 0 VND |
| Tổng nghĩa vụ đến hạn | 5.600.000 VND | 5.600.000 VND | 2.600.000 VND |

Tiền vào làm tăng số dư tài khoản; trích nợ làm giảm số dư tài khoản và giảm các khoản phải thu theo số tiền được phân bổ. Không ghi giảm dư nợ gốc bằng toàn bộ số tiền trích nếu một phần được dùng trả lãi/phí.

## 15. Trạng thái của khoản thu tự động

Mỗi lần trích cần có trạng thái nghiệp vụ riêng:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Đủ điều kiện | Mandate hợp lệ, có nghĩa vụ và tiền khả dụng. | Tính số tiền được trích. |
| Đang giữ chỗ | Số tiền dự kiến trích đã được dành cho giao dịch. | Hoàn tất ghi Nợ hoặc giải phóng giữ chỗ. |
| Thành công toàn bộ | Đã ghi Nợ và phân bổ đủ nghĩa vụ được chọn. | Cập nhật số dư, lịch và thông báo. |
| Thành công một phần | Đã ghi Nợ một phần theo ủy quyền. | Giữ số còn phải thu và chờ lần kích hoạt tiếp theo. |
| Không đủ tiền | Số dư khả dụng không đáp ứng chính sách. | Không ghi Nợ hoặc ghi nhận phần có thể thu nếu partial collection được phép. |
| Bị từ chối | Mandate hết hạn, tài khoản bị hạn chế hoặc điều kiện không đạt. | Ghi lý do và chờ xử lý theo quy định. |
| Đang xử lý/chưa rõ | Chưa biết bút toán hoặc thanh toán đã hoàn tất chưa. | Tra cứu mã giao dịch gốc; không gửi lệnh mới để thử. |
| Đã đảo/hoàn | Giao dịch thu bị đảo hoặc tiền được hoàn theo căn cứ hợp lệ. | Khôi phục nghĩa vụ tương ứng và tính lại trạng thái. |

Không đánh dấu khoản vay đã trả đủ khi giao dịch mới chỉ ở trạng thái đã gửi/đang xử lý. Chỉ cập nhật số tiền đã thu sau khi xác nhận bút toán và phân bổ thành công.

## 16. Phân biệt retry cùng lệnh với hai lần trích hợp lệ

Đây là điểm kiểm soát quan trọng khi tài khoản nhận nhiều khoản tiền vào trong ngày. Cùng một sự kiện tiền vào có thể được thông báo lại do timeout hoặc gửi lặp; ngân hàng không được trích lần hai cho cùng sự kiện và cùng nghĩa vụ chỉ vì nhận thêm thông báo. Tuy nhiên, hai khoản tiền vào độc lập có thể tạo hai lần trích hợp lệ nếu sau lần đầu nghĩa vụ vẫn còn và tài khoản tiếp tục có tiền khả dụng.

| Tiêu chí | Retry cùng sự kiện trích nợ | Hai lần trích độc lập hợp lệ |
|---|---|---|
| Mã sự kiện tiền vào | Cùng mã giao dịch tiền vào gốc. | Hai mã giao dịch tiền vào riêng. |
| Mã yêu cầu trích | Cùng mã lần trích gốc được gửi lại. | Mỗi lần trích có mã riêng, liên kết với sự kiện tiền vào tương ứng. |
| Nghĩa vụ được thu | Cùng một phần nghĩa vụ đã xử lý. | Có thể cùng một nghĩa vụ còn dư hoặc hai nghĩa vụ riêng. |
| Bút toán Nợ tài khoản | Tối đa một lần cho cùng giao dịch trích. | Mỗi lần được ghi Nợ một lần nếu đủ điều kiện. |
| Phân bổ khoản vay | Không phân bổ lần hai. | Phân bổ phần còn phải thu theo thứ tự. |
| Kết quả | Trả trạng thái và biên nhận gốc. | Hai giao dịch thu có mã và biên nhận riêng. |

Ví dụ trong ngày:

- CR-001 là khoản tiền vào 3.000.000 VND lúc 10:00; ngân hàng đã trích 3.000.000 VND và phân bổ thành công.
- Thông báo CR-001 bị gửi lại lúc 10:05 do timeout; đây là retry, không được trích thêm.
- CR-002 là khoản tiền vào độc lập 2.000.000 VND lúc 15:00; khoản vay còn phải thu 2.600.000 VND, nên trích 2.000.000 VND là lần thu độc lập hợp lệ.

Hai lần trích có thể cùng ghi Nợ tài khoản CORP-001 và cùng thu một kỳ vay, nhưng chỉ CR-002 là sự kiện tiền vào mới. Không kết luận giao dịch trùng chỉ vì cùng tài khoản, cùng khoản vay hoặc cùng ngày. Cũng không kết luận độc lập chỉ vì mã yêu cầu khác nhau nếu chúng cùng bắt nguồn từ một sự kiện tiền vào gốc.

### Hai lệnh trích độc lập cùng ghi Nợ một tài khoản

Giả sử tài khoản CORP-001 có 6.000.000 VND khả dụng và có hai ủy quyền hợp lệ:

| Lệnh trích | Nghĩa vụ | Số tiền được phép thu | Trạng thái |
|---|---|---:|---|
| AUT-001 | Kỳ đến hạn khoản vay LN-001 | 2.000.000 VND | Đủ điều kiện |
| AUT-002 | Kỳ đến hạn khoản vay LN-002 | 3.000.000 VND | Đủ điều kiện |

Nếu thứ tự ưu tiên và phạm vi ủy quyền cho phép, ngân hàng có thể ghi Nợ tài khoản CORP-001 hai lần: 2.000.000 VND cho AUT-001 và 3.000.000 VND cho AUT-002. Tổng ghi Nợ 5.000.000 VND, số dư khả dụng còn 1.000.000 VND. Đây là hai lệnh hợp lệ vì chúng gắn với hai nghĩa vụ riêng, có ủy quyền và số tiền được phép thu riêng.

Nếu AUT-001 bị gửi lại do timeout, ngân hàng tra cứu đúng mã lệnh và nghĩa vụ LN-001; nếu lần trích 2.000.000 VND đã ghi Nợ thành công thì trả lại kết quả cũ, không ghi Nợ thêm. Nếu hệ thống nhận AUT-001 và một mã khác nhưng cùng tài khoản, cùng ủy quyền, cùng kỳ nợ, cùng sự kiện kích hoạt và cùng số tiền, phải xác minh khóa nghiệp vụ để phát hiện bản gửi lại có mã mới; không coi hai mã khác nhau là hai nghĩa vụ độc lập.

## 17. Một khoản tiền vào kích hoạt nhiều nghĩa vụ

Nếu tài khoản có ủy quyền thu cho nhiều hợp đồng, một khoản tiền vào có thể kích hoạt việc kiểm tra nhiều nghĩa vụ. Ngân hàng cần xác định liệu:

- Một giao dịch Nợ duy nhất được phân bổ cho nhiều khoản vay; hoặc
- Mỗi khoản vay tạo một giao dịch Nợ riêng theo thứ tự ưu tiên.

Hai cách có thể cho cùng tổng tiền nhưng khác sao kê và truy vết. Hợp đồng/ủy quyền phải xác định cách thể hiện và thứ tự phân bổ. Tổng tiền trích từ tài khoản không vượt số dư khả dụng, tổng giới hạn ủy quyền và tổng nghĩa vụ còn phải thu.

Ví dụ tài khoản có 4.000.000 VND khả dụng, hai khoản vay có nghĩa vụ 2.000.000 và 3.000.000 VND. Theo thứ tự ưu tiên LN-001 trước LN-002, ngân hàng thu 2.000.000 VND cho LN-001 và 2.000.000 VND cho LN-002 nếu cả hai ủy quyền đều cho phép thu một phần. Tổng trích 4.000.000 VND, phần LN-002 còn 1.000.000 VND.

## 18. Ủy quyền hết hạn, bị thu hồi hoặc tài khoản bị hạn chế

Trước mỗi lần trích, ngân hàng phải kiểm tra trạng thái ủy quyền và tài khoản:

- Ủy quyền còn hiệu lực tại thời điểm kích hoạt.
- Chủ tài khoản chưa thu hồi hoặc giới hạn lại ủy quyền.
- Tài khoản chưa đóng và không bị cấm trích theo quy định.
- Tài khoản không bị phong tỏa toàn bộ hoặc phong tỏa một phần ảnh hưởng số dư khả dụng.
- Không có lệnh pháp lý/thu giữ/ưu tiên khác làm thay đổi quyền sử dụng tiền.
- Nghĩa vụ vẫn còn hiệu lực và chưa được miễn, cơ cấu hoặc tất toán.

Nếu ủy quyền bị thu hồi sau khi lệnh trích đã được chấp nhận hợp lệ nhưng trước khi ghi Nợ, phải áp dụng quy tắc thời điểm tiếp nhận và hiệu lực thu hồi đã công bố. Không tự ý thực hiện lệnh mới sau khi ủy quyền đã hết hiệu lực. Nếu tài khoản bị phong tỏa, chỉ phần được phép sử dụng mới được tính vào số dư khả dụng; không vượt qua phong tỏa bằng cơ chế trích tự động.

## 19. Xử lý tiền vào bị trả về hoặc đảo

Nếu khoản tiền vào chưa hoàn tất thanh toán hoặc còn khả năng bị trả về, ngân hàng không nên coi đó là nguồn tiền khả dụng để trích nợ. Nếu khoản tiền đã được ghi Có khả dụng và trích nợ hợp lệ nhưng sau đó phát sinh yêu cầu đảo/hoàn, phải xử lý theo căn cứ pháp lý và quy tắc giao dịch:

- Xác định khoản tiền vào gốc có thực sự bị đảo hay chỉ có thông báo sai.
- Kiểm tra khoản trích nợ đã được ghi Nợ và phân bổ chưa.
- Nếu phải đảo khoản trích, ghi nhận bút toán đảo có liên kết giao dịch gốc và khôi phục nghĩa vụ đúng số tiền.
- Nếu khoản trích đã hoàn tất hợp lệ và không có căn cứ đảo, không tự động xóa khoản thu chỉ vì có yêu cầu hoàn tiền từ bên chuyển.
- Tính lại số dư tài khoản, dư nợ, lãi/phí và trạng thái quá hạn sau điều chỉnh.

Không ghi Nợ khách hàng lần hai để bù một khoản tiền vào bị đảo nếu chưa xác định quyền trích và số dư khả dụng. Nếu khoản thu bị đảo, nghĩa vụ chưa thanh toán phải trở lại trạng thái phải thu theo ngày hiệu lực và điều khoản.

## 20. Bút toán khi thu một phần nghĩa vụ

Với lần trích CR-001 trị giá 3.000.000 VND trong tình huống thực hành:

| Thành phần | Nợ tài khoản thanh toán | Có tài khoản phải thu |
|---|---:|---:|
| Phí | 100.000 VND | Phí phải thu: 100.000 VND |
| Lãi | 500.000 VND | Lãi phải thu: 500.000 VND |
| Gốc | 2.400.000 VND | Cho vay khách hàng – gốc: 2.400.000 VND |
| **Tổng** | **3.000.000 VND** | **3.000.000 VND** |

Lần trích CR-002 trị giá 2.000.000 VND:

| Thành phần | Nợ tài khoản thanh toán | Có tài khoản phải thu |
|---|---:|---:|
| Gốc | 2.000.000 VND | Cho vay khách hàng – gốc: 2.000.000 VND |
| **Tổng** | **2.000.000 VND** | **2.000.000 VND** |

Sau hai lần trích, gốc đến hạn còn 600.000 VND. Nếu phần gốc này chưa được thanh toán khi hết thời gian được phép thu, khoản còn thiếu được xử lý theo lịch, trạng thái quá hạn và điều khoản sản phẩm.

## 21. Xử lý timeout và kết quả trích nợ chưa rõ

Timeout có thể xảy ra sau khi nhận sự kiện tiền vào, kiểm tra ủy quyền, giữ chỗ, ghi Nợ tài khoản, phân bổ khoản vay hoặc gửi thông báo. Timeout không đồng nghĩa thất bại.

Khi chưa rõ kết quả, ngân hàng phải tra cứu:

1. Mã giao dịch tiền vào gốc và trạng thái ghi Có.
2. Mã ủy quyền, tài khoản trích và phạm vi nghĩa vụ.
3. Mã lần trích và mã yêu cầu gốc.
4. Số dư khả dụng trước/sau giao dịch.
5. Bút toán ghi Nợ tài khoản thanh toán.
6. Các bút toán Có vào phí phải thu, lãi phải thu và dư nợ gốc.
7. Số nghĩa vụ còn phải thu và phần đã phân bổ.
8. Trạng thái giao dịch đảo/hoàn nếu có.

Kết quả:

- Nếu lần trích đã thành công, trả trạng thái và biên nhận gốc; không ghi Nợ lần hai.
- Nếu lần trích chưa ghi Nợ, kiểm tra giữ chỗ và số dư hiện tại trước khi tiếp tục.
- Nếu đã giữ chỗ nhưng chưa ghi Nợ, hoàn tất hoặc giải phóng đúng một lần theo trạng thái.
- Nếu đã ghi Nợ nhưng phân bổ khoản vay lỗi, hoàn tất phân bổ cho chính giao dịch gốc; không tạo khoản thu mới.
- Nếu ghi Nợ bị từ chối, giải phóng giữ chỗ và ghi nhận lý do; chỉ thử lại theo chính sách và định danh đã quy định.
- Nếu tiền vào gốc chưa rõ kết quả, không chạy trích mới dựa trên cùng sự kiện cho đến khi đối soát.

Không dùng mã yêu cầu mới để thử lại một giao dịch chưa rõ kết quả. Điều đó có thể tạo hai khoản Nợ trên cùng tài khoản cho một sự kiện tiền vào.

## 22. Tải cao, độ trễ và tính đúng của số dư

Vào ngày trả nợ hoặc ngày nhận lương, nhiều tài khoản có thể nhận tiền gần đồng thời và kích hoạt hàng loạt yêu cầu trích. Ngân hàng cần xác định SLA nghiệp vụ cho thời gian từ lúc tiền được ghi Có khả dụng đến khi khách hàng nhận trạng thái trích nợ.

Một mục tiêu tham khảo để đơn vị nghiệp vụ phê duyệt có thể là p95 không quá 5 giây và p99 không quá 30 giây đối với giao dịch nội bộ đủ điều kiện. Đây là ví dụ SLA, không phải chuẩn chung bắt buộc; giao dịch liên ngân hàng, ngày nghỉ hoặc xử lý theo batch có thể có mốc khác và phải được công bố.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Số tiền trích không vượt số dư khả dụng tại thời điểm thực hiện.
- Tiền đã giữ chỗ cho giao dịch khác không được dùng lại cho trích nợ.
- Mỗi sự kiện tiền vào chỉ kích hoạt tối đa một lần trích cho cùng mã yêu cầu và nghĩa vụ tương ứng.
- Nhiều sự kiện tiền vào độc lập được phép tạo nhiều lần trích nếu nghĩa vụ còn và tiền khả dụng.
- Tổng phân bổ không vượt số tiền đã ghi Nợ tài khoản.
- Không thu vượt số nghĩa vụ còn phải thu.
- Các khoản nợ cùng tài khoản tuân thủ thứ tự ưu tiên đã được phê duyệt.
- Khi hai sự kiện tiền vào đến gần như đồng thời, kết quả không được làm số dư âm trái ủy quyền hoặc trích vượt nghĩa vụ.
- Trạng thái pending/timeout phải được đối soát theo mã gốc trước khi gửi lại.
- Số dư tài khoản, dư nợ gốc, lãi/phí phải thu và sao kê phải nhất quán.
- Khách hàng được thông báo kịp thời số tiền đã trích, phần còn nợ và lý do không thu đủ.

## 23. Đối soát cuối ngày

Đối soát cần liên kết các lớp dữ liệu:

- Tài khoản và chủ tài khoản được ủy quyền.
- Hợp đồng/khoản vay và các kỳ đến hạn.
- Phiên bản, phạm vi và hiệu lực ủy quyền.
- Tất cả giao dịch tiền vào trong ngày và trạng thái khả dụng.
- Số dư sổ cái, khoản giữ chỗ, khoản chờ và số dư khả dụng.
- Các lần trích, mã sự kiện kích hoạt và mã giao dịch Nợ.
- Số tiền trích toàn bộ/một phần và lý do từ chối.
- Phân bổ vào phí, lãi, gốc của từng hợp đồng/kỳ.
- Số nghĩa vụ còn phải thu và trạng thái quá hạn.
- Giao dịch timeout, trả về, đảo và hoàn tiền.
- Thông báo khách hàng và biên nhận.

Với tình huống Minh Phát:

| Chỉ tiêu | Đầu ngày | Sau CR-001 | Sau CR-002 |
|---|---:|---:|---:|
| Tiền vào lũy kế | 0 VND | 3.000.000 VND | 5.000.000 VND |
| Tiền trích lũy kế | 0 VND | 3.000.000 VND | 5.000.000 VND |
| Phí còn phải thu | 100.000 VND | 0 VND | 0 VND |
| Lãi còn phải thu | 500.000 VND | 0 VND | 0 VND |
| Gốc đến hạn còn phải thu | 5.000.000 VND | 2.600.000 VND | 600.000 VND |
| Số dư khả dụng | 0 VND | 0 VND | 0 VND |

Tổng tiền vào 5.000.000 VND phải khớp tổng ghi Nợ trích nợ 5.000.000 VND trong ví dụ. Tổng phân bổ phải khớp số tiền ghi Nợ; số nghĩa vụ còn lại 600.000 VND phải tiếp tục xuất hiện trong hệ thống khoản vay và báo cáo thu nợ.

Nếu sổ tài khoản đã ghi Nợ nhưng sổ khoản vay chưa ghi nhận phân bổ, đây là khoản thu chưa phân bổ/đang treo cần xử lý; không ghi Nợ khách hàng lần hai. Nếu sổ khoản vay đã giảm nhưng tài khoản chưa ghi Nợ, phải kiểm tra bút toán và tính toàn vẹn trước khi xác nhận thu thành công.

## 24. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Tiền vào đang chờ thanh toán | Không coi là số dư khả dụng; chờ trạng thái cuối cùng. |
| Tài khoản có khoản giữ chỗ | Loại khoản giữ chỗ khỏi số dư được trích. |
| Số dư đủ một phần nhưng mandate chỉ cho thu toàn bộ | Không trích; chờ đủ tiền hoặc xử lý theo điều khoản. |
| Mandate cho thu một phần | Trích trong giới hạn khả dụng và phân bổ theo thứ tự được phê duyệt. |
| Nhiều khoản vay cùng đến hạn | Áp dụng thứ tự ưu tiên và phạm vi ủy quyền của từng khoản. |
| Tài khoản bị phong tỏa | Không trích phần bị hạn chế; kiểm tra phạm vi phong tỏa và quyền được phép sử dụng. |
| Ủy quyền hết hạn/đã thu hồi | Không tạo lệnh trích mới; xử lý giao dịch đã được tiếp nhận theo quy tắc thời điểm hiệu lực. |
| Tài khoản không đủ tiền | Ghi nhận không đủ tiền hoặc thu một phần nếu được phép; giữ phần còn phải thu. |
| Hai khoản tiền vào độc lập trong ngày | Có thể tạo hai lần trích hợp lệ nếu còn nghĩa vụ và đủ tiền. |
| Thông báo cùng một khoản tiền vào bị gửi lại | Tra cứu mã tiền vào gốc; không trích lần hai. |
| Ghi Nợ thành công nhưng phân bổ lỗi | Hoàn tất phân bổ cho giao dịch gốc; không thu lại. |
| Tiền vào bị đảo sau khi đã trích | Xác minh căn cứ; đảo/điều chỉnh liên kết giao dịch gốc và khôi phục nghĩa vụ đúng số tiền nếu phải đảo. |
| Số dư khả dụng thay đổi do giao dịch khác | Tính lại khả dụng tại thời điểm ghi Nợ; không dùng số dư cũ đã lỗi thời. |
| Hai lệnh trích cạnh tranh cùng số dư | Thực hiện theo thứ tự ưu tiên; tổng Nợ không vượt số dư khả dụng và nghĩa vụ được phép. |
| Khoản vay được miễn/giảm một phần lãi/phí | Cập nhật nghĩa vụ còn phải thu trước khi tính số tiền trích. |
| Khoản vay được cơ cấu hoặc tạm dừng thu | Kiểm tra hiệu lực quyết định; không tiếp tục thu theo lịch cũ nếu lịch đã được thay thế. |

## 25. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Tài khoản nhận tiền đã ghi Có khả dụng và mandate hợp lệ | Tạo yêu cầu trích theo chính sách đã đăng ký. |
| Tiền vào chưa hoàn tất thanh toán | Không dùng làm nguồn trích; chờ trạng thái khả dụng. |
| Số dư sổ cái 8 triệu (đã gồm khoản ghi Có bị giữ 2 triệu), giữ chỗ thẻ 1,5 triệu và lệnh Nợ đã giữ chỗ 1 triệu | Số dư khả dụng minh họa là 3,5 triệu VND. |
| Nghĩa vụ 5,6 triệu, khả dụng 3 triệu, mandate cho thu một phần | Trích tối đa 3 triệu và phân bổ đúng thứ tự; còn 2,6 triệu phải thu. |
| Cùng dữ kiện nhưng mandate chỉ cho thu toàn bộ | Không trích khi khả dụng thấp hơn 5,6 triệu. |
| CR-001 vào 3 triệu, CR-002 vào 2 triệu, partial collection | Hai lần trích lần lượt 3 triệu và 2 triệu; nghĩa vụ còn 600.000 VND. |
| Thông báo CR-001 bị gửi lại | Trả trạng thái giao dịch gốc; không tạo thêm bút toán Nợ. |
| CR-002 là sự kiện tiền vào độc lập | Được phép tạo lần trích thứ hai nếu còn nghĩa vụ, mandate và số dư khả dụng hợp lệ. |
| Phân bổ 3 triệu gồm phí 100.000, lãi 500.000, gốc 2,4 triệu | Tổng Có các khoản phải thu bằng 3 triệu; dư nợ gốc giảm 2,4 triệu. |
| Có hai khoản vay cùng trích một tài khoản | Áp dụng đúng thứ tự ưu tiên; không vượt giới hạn ủy quyền của từng khoản. |
| Ủy quyền đã thu hồi trước thời điểm nhận yêu cầu mới | Không tạo lệnh trích mới. |
| Tài khoản bị phong tỏa một phần | Chỉ tính phần khả dụng hợp lệ; không trích phần bị hạn chế. |
| Timeout sau khi ghi Nợ tài khoản | Tra cứu mã gốc và hoàn tất phân bổ; không ghi Nợ lần hai. |
| Giao dịch trích bị đảo hợp lệ | Khôi phục khoản phải thu và tính lại trạng thái theo ngày hiệu lực; lưu liên kết với giao dịch gốc. |
| Hai yêu cầu trích đồng thời | Tổng tiền ghi Nợ không vượt số dư khả dụng; nghĩa vụ không bị thu vượt. |
| Đối soát cuối ngày | Tổng tiền vào, số dư khả dụng, tổng tiền trích, phân bổ gốc/lãi/phí, dư nợ còn lại và sao kê khớp hoặc có sai lệch truy nguyên được. |

Trích nợ tự động khi tài khoản có tiền vào trong ngày được xem là đúng khi ngân hàng chỉ sử dụng số dư khả dụng, kiểm tra ủy quyền và nghĩa vụ còn phải thu tại thời điểm thực hiện, tuân thủ chính sách thu toàn bộ/thu một phần và thứ tự phân bổ, đồng thời bảo đảm tổng tiền ghi Nợ không vượt số tiền được phép. Mỗi sự kiện tiền vào chỉ được xử lý một lần cho cùng yêu cầu trích; các khoản tiền vào độc lập có thể tạo các lần thu riêng khi nghĩa vụ còn. Bút toán tài khoản, phân bổ khoản vay, trạng thái lịch trả và đối soát cuối ngày phải khớp; giao dịch timeout phải được tra cứu theo mã gốc trước khi thực hiện lại.
