# Thực hành tính khả dụng với nhiều khoản giữ tiền và thấu chi

## 1. Mục tiêu nghiệp vụ khi tính số dư khả dụng

Số dư khả dụng cho biết khách hàng còn có thể sử dụng bao nhiêu tiền tại thời điểm ngân hàng kiểm tra một giao dịch. Con số này có thể khác số dư sổ cái vì tài khoản đang có khoản giữ chỗ, phong tỏa, tiền chưa được quyền sử dụng, lệnh ghi nợ đang chờ hoặc hạn mức thấu chi được cấp.

Khi có nhiều khoản giữ tiền cùng tồn tại, việc tính số dư khả dụng phải xét từng khoản theo đúng trạng thái và mục đích. Không thể chỉ lấy số dư sổ cái trừ một tổng giữ tiền do màn hình hiển thị nếu chưa biết tổng đó gồm những khoản nào, khoản nào đã được ghi sổ và khoản nào đã hết hiệu lực.

Nghiệp vụ cần trả lời bốn câu hỏi:

1. Số dư nào đã được ghi nhận vào sổ cái?
2. Khoản tiền nào đang bị giữ, phong tỏa hoặc chưa được phép sử dụng?
3. Khoản thấu chi nào còn hiệu lực và giao dịch đang xét có được sử dụng hạn mức đó không?
4. Nếu giao dịch đang xử lý thành công, thất bại hoặc chưa rõ kết quả thì số dư khả dụng phải thay đổi như thế nào?

Số dư khả dụng là căn cứ quan trọng khi chấp nhận giao dịch ghi nợ, nhưng không phải điều kiện duy nhất. Ngân hàng vẫn phải kiểm tra trạng thái tài khoản, quyền giao dịch, hạn mức, loại giao dịch được phép và các yêu cầu phê duyệt.

## 2. Phân biệt các loại số dư và khoản giữ tiền

### 2.1. Số dư sổ cái

Số dư sổ cái (ledger balance/book balance) là số tiền đã được ghi nhận trên tài khoản qua các bút toán đã hạch toán. Với tài khoản tiền gửi, số dư thường được hình thành từ:

~~~text
Số dư sổ cái cuối kỳ
= Số dư sổ cái đầu kỳ
  + tổng các khoản ghi có đã hạch toán
  - tổng các khoản ghi nợ đã hạch toán
~~~

Số dư sổ cái có thể bao gồm khoản tiền khách hàng chưa được sử dụng ngay, ví dụ tiền séc đã ghi có tạm thời nhưng còn trong thời gian chờ thu hoặc tiền đang bị phong tỏa. Ngược lại, một giao dịch mới được giữ chỗ nhưng chưa ghi sổ thường chưa làm thay đổi số dư sổ cái.

### 2.2. Số dư khả dụng

Số dư khả dụng (available balance) là số tiền được phép sử dụng tại thời điểm kiểm tra sau khi áp dụng các khoản giữ, hạn chế và hạn mức được phép. Nó thay đổi khi có giao dịch ghi sổ, tạo hoặc giải phóng giữ chỗ, thay đổi phong tỏa hoặc thay đổi hạn mức thấu chi.

Một tài khoản có số dư sổ cái dương vẫn có thể có số dư khả dụng thấp hoặc bằng không nếu toàn bộ tiền đang bị giữ hoặc phong tỏa. Một tài khoản có số dư sổ cái âm vẫn có thể còn khả năng giao dịch nếu có hạn mức thấu chi hợp lệ và giao dịch thuộc phạm vi được sử dụng hạn mức.

### 2.3. Các khoản làm giảm khả dụng

| Loại khoản tiền | Bản chất nghiệp vụ | Cách tính |
|---|---|---|
| Giữ chỗ thẻ (card authorization) | Dành trước tiền cho giao dịch thẻ đã được cấp phép nhưng chưa quyết toán | Trừ phần giữ chỗ còn hiệu lực chưa được chuyển thành ghi nợ |
| Giữ chỗ ATM | Dành trước tiền cho yêu cầu rút tiền hoặc giao dịch ATM chưa hoàn tất | Trừ số tiền đang giữ; giải phóng nếu giao dịch thất bại |
| Giữ chỗ chuyển tiền | Dành tiền cho lệnh chuyển đã qua bước kiểm tra và đang xử lý | Trừ số tiền giữ cho lệnh; khi ghi sổ thì chuyển giữ chỗ thành ghi nợ |
| Phong tỏa theo quyết định | Hạn chế sử dụng một phần hoặc toàn bộ tiền theo căn cứ hợp lệ | Trừ phần phong tỏa còn hiệu lực, nếu chưa được phản ánh trong số dư sổ cái |
| Cầm cố/ký quỹ | Dành tiền bảo đảm nghĩa vụ hoặc sản phẩm | Trừ số tiền bị ràng buộc theo hợp đồng |
| Số dư tối thiểu phải duy trì | Phần tiền khách hàng phải giữ theo điều kiện sản phẩm | Trừ mức tối thiểu chưa được phép sử dụng |
| Tiền ghi có chờ thu | Khoản tiền đã ghi nhận nhưng chưa được sử dụng do còn điều kiện thanh toán | Trừ phần chưa được giải phóng khỏi trạng thái chờ |
| Lệnh ghi nợ đang chờ chưa có giữ chỗ riêng | Nghĩa vụ ghi nợ đã được chấp nhận nhưng chưa ghi sổ và chưa được phản ánh ở khoản giữ khác | Trừ nếu chính sách yêu cầu dành tiền; không trừ lần nữa nếu đã có giữ chỗ |

Các loại khoản tiền trên có thể được quản lý bằng mã và trạng thái khác nhau. Một khoản phong tỏa theo quyết định không giống khoản giữ chỗ thẻ; khoản ghi có chờ thu không giống lệnh ghi nợ chờ. Khi tra soát, phải biết nguồn gốc, tài khoản, số tiền, ngày tạo, ngày hết hiệu lực, trạng thái và giao dịch liên quan.

### 2.4. Khoản ghi có đang chờ và khoản ghi nợ đang chờ

Không phải mọi giao dịch chờ đều tác động cùng chiều:

- Khoản ghi có đang chờ có thể chưa được tính vào số dư sổ cái; nếu chưa được ghi có thì không được cộng vào số dư khả dụng.
- Nếu ngân hàng đã ghi có tạm thời nhưng khoản tiền chưa được quyền sử dụng, phải trừ phần chưa được giải phóng khỏi số dư khả dụng.
- Khoản ghi nợ đang chờ có thể đã được giữ chỗ. Khi đó, không trừ thêm một lần như một khoản chờ riêng.
- Nếu lệnh ghi nợ đã được ghi sổ, số dư sổ cái đã giảm; khoản giữ chỗ tương ứng phải được tất toán hoặc loại khỏi phép tính khả dụng.

Điểm quan trọng là mỗi nghĩa vụ hoặc khoản tiền bị hạn chế chỉ được tính một lần. Việc cùng một giao dịch xuất hiện trên nhiều màn hình không có nghĩa phải trừ nhiều lần.

## 3. Mô hình tính số dư khả dụng

### 3.1. Công thức cơ bản khi không có thấu chi

Trong mô hình tài khoản thông thường, các khoản giữ và hạn chế chưa phản ánh trong số dư sổ cái được trừ khỏi số dư đó:

~~~text
Số dư khả dụng
= Số dư sổ cái
  - tổng khoản giữ chỗ ghi nợ còn hiệu lực
  - tổng khoản phong tỏa/hạn chế chưa phản ánh trong sổ cái
  - số dư tối thiểu phải duy trì
  - khoản ghi có đã ghi sổ nhưng chưa được phép sử dụng
  + khoản ghi có khác được phép sử dụng nhưng chưa nằm trong số dư sổ cái (nếu chính sách có)
~~~

Trong thực tế, ngân hàng phải chuẩn hóa cách biểu diễn các khoản giữ. Nếu khoản phong tỏa đã được trừ khỏi số dư sổ cái theo mô hình kế toán, không trừ thêm lần nữa. Nếu khoản giữ chỗ chuyển tiền đã được tổng hợp trong một trường “pending debit”, không cộng lại chính khoản giữ chỗ đó trong nhóm giữ tiền.

### 3.2. Công thức khi có hạn mức thấu chi

Hạn mức thấu chi là quyền được sử dụng một khoản tín dụng ngắn hạn gắn với tài khoản theo hợp đồng. Hạn mức được phê duyệt không đồng nghĩa khách hàng luôn được sử dụng toàn bộ hạn mức. Cần xét hiệu lực, số đã sử dụng, phần bị khóa, điều kiện sản phẩm và loại giao dịch được phép.

Có hai cách hệ thống ngân hàng thường biểu diễn số dư và khoản thấu chi. Khi tính phải chọn đúng một cách, không trộn lẫn:

**Cách A — số dư sổ cái đã phản ánh phần thấu chi đã sử dụng.** Ví dụ, tài khoản có số dư sổ cái âm 6 triệu đồng vì đã sử dụng 6 triệu đồng thấu chi. Khi đó:

~~~text
Số dư khả dụng
= Số dư sổ cái
  - các khoản giữ/hạn chế chưa phản ánh trong sổ cái
  + hạn mức thấu chi còn hiệu lực được phép sử dụng
~~~

Trong cách này, nếu hạn mức thấu chi được phê duyệt là 20 triệu đồng, cộng toàn bộ hạn mức 20 triệu vào số dư sổ cái âm 6 triệu. Không cộng thêm “hạn mức còn lại 14 triệu” vì 6 triệu đã được phản ánh trong số dư âm; làm vậy sẽ tính phần sử dụng thấu chi hai lần.

**Cách B — số dư tiền gửi chưa phản ánh phần thấu chi đã sử dụng.** Nếu hệ thống lưu số dư tiền gửi riêng và theo dõi dư nợ thấu chi ở trường riêng:

~~~text
Hạn mức thấu chi còn được phép sử dụng
= Hạn mức được phê duyệt
  - dư nợ thấu chi đã sử dụng
  - phần hạn mức bị khóa hoặc không đủ điều kiện sử dụng

Số dư khả dụng
= số dư tiền gửi
  - các khoản giữ/hạn chế chưa phản ánh trong số dư tiền gửi
  + hạn mức thấu chi còn được phép sử dụng
~~~

Không được lấy số dư âm đã bao gồm khoản thấu chi đã sử dụng rồi lại trừ dư nợ thấu chi lần nữa. Cũng không được cộng toàn bộ hạn mức nếu số dư tiền gửi riêng đã cộng hoặc bù trừ phần thấu chi theo cách khác.

### 3.3. Hạn mức thấu chi có điều kiện

Trước khi cộng hạn mức vào số dư khả dụng, phải kiểm tra:

- Hạn mức đã được phê duyệt và hợp đồng đã có hiệu lực chưa?
- Hạn mức còn trong thời hạn sử dụng không?
- Có điều kiện giải ngân hoặc điều kiện duy trì nào chưa đáp ứng không?
- Hạn mức có bị giảm, tạm khóa, thu hồi hoặc phong tỏa không?
- Dư nợ thấu chi đã sử dụng là bao nhiêu?
- Có phần lãi, phí hoặc nghĩa vụ đến hạn làm giảm phần được sử dụng không?
- Giao dịch đang xét có thuộc loại được phép sử dụng thấu chi không?
- Hạn mức được cấp riêng cho tài khoản hay dùng chung với sản phẩm/tài khoản khác?

Một tài khoản có hạn mức thấu chi 50 triệu đồng nhưng chỉ được dùng cho thanh toán trong nước có thể không được sử dụng hạn mức đó cho rút tiền mặt, chuyển tiền quốc tế hoặc một giao dịch bị loại trừ trong hợp đồng. Khi đó, số dư khả dụng cần được tính theo đúng loại giao dịch, không chỉ hiển thị một con số chung.

### 3.4. Bút toán và biến động số dư khi giữ tiền

Khoản giữ chỗ thường là một ghi nhận nghiệp vụ hoặc bút toán ngoại bảng/memo để dành tiền, không phải một khoản ghi nợ tiền gửi đã hạch toán. Vì vậy, lúc tạo giữ chỗ, số dư sổ cái thường không đổi nhưng số dư khả dụng giảm. Cách hạch toán cụ thể tùy mô hình ngân hàng; điều bắt buộc là không ghi nhận một khoản ghi nợ tiền gửi hai lần.

Ví dụ tài khoản có số dư sổ cái 30.000.000 đồng. Ngân hàng giữ 8.000.000 đồng cho một giao dịch thẻ:

~~~text
Khi tạo giữ chỗ:
Số dư sổ cái:       30.000.000 đồng (không đổi)
Số tiền đang giữ:    8.000.000 đồng
Số dư khả dụng:     22.000.000 đồng
~~~

Nếu giao dịch được quyết toán đủ 8.000.000 đồng, bút toán tài chính minh họa:

~~~text
Nợ  Tiền gửi khách hàng                    8.000.000
Có  Tài khoản thanh toán/clearing phải trả           8.000.000
~~~

Sau khi ghi sổ, số dư sổ cái còn 22.000.000 đồng và khoản giữ 8.000.000 đồng được tất toán. Số dư khả dụng vẫn là 22.000.000 đồng nếu không có khoản giữ khác. Nếu giao dịch thất bại và không có bút toán, ngân hàng chỉ giải phóng khoản giữ; số dư sổ cái vẫn 30.000.000 đồng và số dư khả dụng trở lại 30.000.000 đồng.

Với phong tỏa hoặc cầm cố, việc hạn chế thường được theo dõi bằng hồ sơ quyết định và khoản giữ riêng. Khi tạo hoặc giải tỏa hạn chế, số dư sổ cái thường không đổi; số dư khả dụng thay đổi theo số tiền bị hạn chế. Nếu sản phẩm có bút toán kế toán riêng, phải dùng đúng tài khoản và chứng từ của sản phẩm.

Với thấu chi, khi ngân hàng thanh toán một giao dịch vượt quá tiền gửi thực có, phần vượt hạn mức có thể được ghi nhận thành dư nợ thấu chi. Bút toán khái quát có thể là:

~~~text
Nợ  Khoản phải thu thấu chi/cho vay khách hàng
Có  Tài khoản thanh toán/clearing phải trả
~~~

Khi khách hàng nộp tiền, khoản thu được phân bổ theo thứ tự quy định để thu hồi dư nợ thấu chi và ghi có phần còn lại vào tiền gửi. Tài khoản kế toán cụ thể phụ thuộc mô hình hạch toán; khi tính khả dụng phải biết dư nợ đã được phản ánh trong số dư tài khoản hay đang theo dõi riêng để không trừ hoặc cộng hai lần.

## 4. Quy tắc tổng hợp nhiều khoản giữ tiền

### 4.1. Lập danh sách từng khoản giữ

Trước khi tính, lập bảng các khoản đang tác động đến khả dụng:

| Trường thông tin | Nội dung cần có |
|---|---|
| Mã khoản giữ | Mã duy nhất để tra cứu và chống xử lý lặp |
| Loại khoản | Thẻ, ATM, chuyển tiền, phong tỏa, cầm cố, ghi có chờ hoặc loại khác |
| Số tiền ban đầu | Số tiền được yêu cầu giữ |
| Số tiền đã sử dụng | Phần đã chuyển thành ghi nợ hoặc đã được quyết toán |
| Số tiền đã giải phóng | Phần không còn bị giữ |
| Số tiền còn hiệu lực | Phần thực tế còn phải trừ khỏi khả dụng |
| Tài khoản và chủ thể | Tài khoản bị giữ và bên có quyền/yêu cầu |
| Thời điểm tạo/hết hạn | Thời điểm bắt đầu và điều kiện hết hiệu lực |
| Trạng thái | Đang giữ, đã điều chỉnh, đã quyết toán, đã giải phóng, hết hạn hoặc đang tra soát |
| Giao dịch liên quan | Mã lệnh, mã thẻ, mã quyết định hoặc chứng từ nguồn |

Số tiền còn hiệu lực thường được xác định từ số tiền ban đầu trừ phần đã quyết toán và phần đã giải phóng, nhưng phải theo quy tắc từng loại khoản. Nếu một khoản giữ được cập nhật tăng hoặc giảm, dùng số tiền còn hiệu lực mới nhất thay vì cộng cả bản cũ và bản mới.

### 4.2. Phân biệt khoản giữ chỗ và khoản phong tỏa

Khoản giữ chỗ thường gắn với một giao dịch cụ thể và sẽ được chuyển thành bút toán hoặc giải phóng khi giao dịch kết thúc. Khoản phong tỏa thường gắn với căn cứ pháp lý, hợp đồng bảo đảm hoặc quyết định hạn chế.

| Tiêu chí | Giữ chỗ giao dịch | Phong tỏa/hạn chế |
|---|---|---|
| Lý do | Dành tiền cho một giao dịch đang xử lý | Hạn chế sử dụng tiền theo căn cứ riêng |
| Tham chiếu | Mã giao dịch hoặc yêu cầu thanh toán | Mã quyết định, hợp đồng hoặc chứng từ |
| Kết thúc | Ghi nợ, hủy, hết hạn hoặc giải phóng | Có quyết định giải tỏa, hết hiệu lực theo quy tắc hoặc xử lý nghĩa vụ |
| Ảnh hưởng sổ cái | Thường không đổi khi mới giữ chỗ | Có thể không đổi; tùy mô hình hạch toán và căn cứ |
| Ảnh hưởng khả dụng | Giảm phần có thể sử dụng | Giảm phần có thể sử dụng trong phạm vi bị hạn chế |
| Được dùng cho giao dịch khác? | Không, vì đã dành cho giao dịch gốc | Không, trong phạm vi bị hạn chế |

Không dùng một khoản giữ chỗ để thay thế quyết định phong tỏa. Nếu có cả hai, phải quản lý hai căn cứ riêng và kiểm tra xem chúng có đang áp dụng lên cùng một phần tiền hay không.

### 4.3. Tránh tính trùng khoản giữ

Các tình huống dễ tính trùng:

- Một giao dịch thẻ có khoản authorization hold và một dòng pending transaction cùng số tiền. Nếu pending transaction chỉ là biểu diễn của chính authorization hold, chỉ trừ một lần.
- Một lệnh chuyển tiền đã giữ chỗ và được đưa vào danh sách giao dịch chờ. Không trừ cả hold và pending debit nếu hai bản ghi cùng đại diện một nghĩa vụ.
- Một khoản phong tỏa đã được trừ khỏi số dư khả dụng do hệ thống tài khoản quản lý, nhưng báo cáo tổng hợp lại tiếp tục trừ từ một bảng riêng.
- Một khoản giữ 10 triệu được cập nhật thành 12 triệu. Không cộng 10 triệu cũ với 12 triệu mới; dùng số giữ hiệu lực là 12 triệu.
- Một khoản giữ 10 triệu đã được ghi nợ 6 triệu. Chỉ còn 4 triệu giữ chỗ; không tiếp tục trừ đủ 10 triệu.

Mỗi khoản phải có khóa tham chiếu và trạng thái để hệ thống biết bản ghi nào thay thế, cập nhật hoặc kết thúc bản ghi nào. Khi không xác định được hai khoản có trùng nhau hay không, cần tra cứu nguồn nghiệp vụ trước khi cộng cả hai.

## 5. Bài thực hành 1: nhiều khoản giữ trên tài khoản không có thấu chi

### 5.1. Dữ kiện

Tài khoản thanh toán của chị Mai có số dư sổ cái 100.000.000 đồng. Tài khoản không có hạn mức thấu chi. Tại thời điểm kiểm tra, có các khoản sau:

| Khoản | Loại | Số tiền còn giữ |
|---|---|---:|
| H1 | Giữ chỗ giao dịch thẻ tại cửa hàng | 8.000.000 đồng |
| H2 | Giữ chỗ rút tiền ATM chưa hoàn tất | 5.000.000 đồng |
| H3 | Giữ chỗ lệnh chuyển tiền đang xử lý | 12.000.000 đồng |
| H4 | Giữ tiền ghi có chờ thu | 6.000.000 đồng |
| H5 | Phong tỏa theo quyết định hợp lệ | 10.000.000 đồng |
| H6 | Số dư tối thiểu phải duy trì | 2.000.000 đồng |

Giả định các khoản trên đều còn hiệu lực, chưa được phản ánh trong số dư sổ cái và không khoản nào trùng với khoản khác.

### 5.2. Cách tính

Tổng các khoản làm giảm khả dụng:

~~~text
H1 + H2 + H3 + H4 + H5 + H6
= 8.000.000
  + 5.000.000
  + 12.000.000
  + 6.000.000
  + 10.000.000
  + 2.000.000
= 43.000.000 đồng
~~~

Số dư khả dụng:

~~~text
100.000.000 - 43.000.000
= 57.000.000 đồng
~~~

**Kết quả:** Số dư sổ cái là 100.000.000 đồng; số dư khả dụng là 57.000.000 đồng.

### 5.3. Kiểm tra một giao dịch mới

Chị Mai yêu cầu chuyển 50.000.000 đồng. Nếu giao dịch được phép theo sản phẩm và các kiểm tra quyền/hạn mức đạt, tài khoản có đủ số dư khả dụng để thực hiện. Sau khi ngân hàng tạo giữ chỗ 50.000.000 đồng:

~~~text
Số dư sổ cái:       100.000.000 đồng (chưa đổi)
Các khoản giữ cũ:    43.000.000 đồng
Giữ mới:             50.000.000 đồng
Số dư khả dụng:       7.000.000 đồng
~~~

Nếu lệnh được ghi sổ thành công, số dư sổ cái giảm còn 50.000.000 đồng và khoản giữ mới 50.000.000 đồng được tất toán. Số dư khả dụng vẫn là 7.000.000 đồng, giả sử các khoản giữ cũ không thay đổi.

Nếu lệnh thất bại và chưa có bút toán, khoản giữ mới được giải phóng. Số dư sổ cái vẫn 100.000.000 đồng; số dư khả dụng trở lại 57.000.000 đồng.

## 6. Bài thực hành 2: nhiều khoản giữ được thay đổi trong ngày

Tiếp tục dùng tài khoản ở bài thực hành 1. Sau đó có các sự kiện:

1. Giao dịch thẻ H1 được quyết toán đủ 8.000.000 đồng.
2. Giao dịch ATM H2 thất bại, ngân hàng xác nhận không phát tiền.
3. Lệnh chuyển H3 vẫn đang chờ kết quả.
4. Một phần phong tỏa H5 được giải tỏa 4.000.000 đồng theo quyết định mới.
5. Khoản giữ tiền ghi có chờ thu H4 vẫn chưa được giải phóng.

### 6.1. Xử lý từng sự kiện

**H1 — thẻ được quyết toán:** Ghi nợ tài khoản 8.000.000 đồng và loại bỏ khoản giữ H1. Không trừ cả 8 triệu khỏi số dư sổ cái lẫn tiếp tục trừ khoản giữ H1.

**H2 — ATM thất bại:** Không có bút toán rút tiền. Giải phóng 5.000.000 đồng giữ chỗ sau khi có xác nhận kết quả. Không ghi có 5 triệu vì số dư sổ cái chưa từng bị ghi nợ.

**H3 — chuyển tiền chưa rõ:** Giữ nguyên khoản 12.000.000 đồng trong tính khả dụng cho đến khi xác định được kết quả. Timeout không đủ căn cứ để giải phóng.

**H5 — giải tỏa một phần:** Khoản phong tỏa còn 6.000.000 đồng. Số dư khả dụng tăng 4.000.000 đồng khi thay đổi có hiệu lực.

### 6.2. Tính lại số dư

Số dư sổ cái mới sau khi giao dịch thẻ được ghi sổ:

~~~text
100.000.000 - 8.000.000
= 92.000.000 đồng
~~~

Các khoản còn làm giảm khả dụng:

| Khoản | Số tiền còn hiệu lực |
|---|---:|
| H2 | 0 đồng (đã giải phóng) |
| H3 | 12.000.000 đồng |
| H4 | 6.000.000 đồng |
| H5 | 6.000.000 đồng |
| H6 | 2.000.000 đồng |
| Tổng | 26.000.000 đồng |

Số dư khả dụng mới:

~~~text
92.000.000 - 26.000.000
= 66.000.000 đồng
~~~

So với 57.000.000 đồng ban đầu, số dư khả dụng tăng 9.000.000 đồng: tăng 5 triệu do giải phóng H2 và tăng 4 triệu do giải tỏa một phần H5. Giao dịch thẻ H1 đã giảm số dư sổ cái 8 triệu nhưng không làm khả dụng giảm thêm vì khoản giữ H1 cũng được loại bỏ. Điều này minh họa vì sao phải chuyển giữ chỗ thành bút toán thay vì trừ hai lần.

### 6.3. Khi lệnh H3 có kết quả

Nếu H3 thành công và ghi nợ 12.000.000 đồng:

- Số dư sổ cái giảm từ 92.000.000 xuống 80.000.000 đồng.
- Khoản giữ H3 được tất toán, không còn nằm trong danh sách giữ.
- Các khoản còn lại H4, H5 và H6 tổng cộng 14.000.000 đồng.
- Số dư khả dụng vẫn là 66.000.000 đồng.

Nếu H3 thất bại và không có bút toán:

- Số dư sổ cái vẫn 92.000.000 đồng.
- Khoản giữ H3 được giải phóng 12.000.000 đồng.
- Các khoản còn lại H4, H5 và H6 tổng cộng 14.000.000 đồng.
- Số dư khả dụng tăng lên 78.000.000 đồng.

Không được giải phóng H3 khi chỉ có timeout; chỉ giải phóng khi có kết quả xác nhận lệnh không còn được xử lý và không có bút toán tương ứng.

## 7. Bài thực hành 3: tính khả dụng khi có thấu chi

### 7.1. Dữ kiện theo mô hình số dư đã bao gồm thấu chi

Tài khoản của anh Quân có số dư sổ cái âm 6.000.000 đồng. Hạn mức thấu chi được phê duyệt là 20.000.000 đồng, còn hiệu lực và không bị khóa. Có các khoản giữ chưa phản ánh trong số dư sổ cái:

| Khoản | Số tiền |
|---|---:|
| Giữ chỗ thẻ | 3.000.000 đồng |
| Phong tỏa một phần | 2.000.000 đồng |
| Tổng khoản giữ/hạn chế | 5.000.000 đồng |

Giả định số dư âm 6.000.000 đồng đã phản ánh phần thấu chi được sử dụng; hạn mức 20.000.000 đồng là hạn mức tổng, không phải hạn mức còn lại.

### 7.2. Tính số dư khả dụng

~~~text
Số dư khả dụng
= -6.000.000 - 3.000.000 - 2.000.000 + 20.000.000
= 9.000.000 đồng
~~~

**Kết quả:** Tài khoản còn 9.000.000 đồng khả dụng cho giao dịch được phép sử dụng thấu chi.

Không được tính:

~~~text
-6.000.000 + 14.000.000 - 3.000.000 - 2.000.000
= 3.000.000 đồng
~~~

Phép tính sai này lấy hạn mức còn lại 14 triệu rồi cộng vào số dư âm đã phản ánh 6 triệu đã sử dụng. Nó đã tính phần sử dụng thấu chi hai lần. Nếu hệ thống biểu diễn số dư tiền gửi riêng, không bao gồm khoản đã sử dụng, phải dùng công thức ở Cách B tại mục 3.2.

### 7.3. Giao dịch mới sử dụng thấu chi

Anh Quân yêu cầu chuyển 7.000.000 đồng. Nếu giao dịch thuộc phạm vi sử dụng thấu chi và đạt các điều kiện khác, số dư khả dụng còn 2.000.000 đồng sau khi giữ chỗ hoặc ghi nợ.

Nếu lệnh 10.000.000 đồng, số dư khả dụng 9.000.000 đồng không đủ. Ngân hàng phải từ chối hoặc xử lý theo sản phẩm nếu có cơ chế phê duyệt vượt hạn mức; không được tự tăng hạn mức để đáp ứng lệnh.

Nếu giao dịch là loại không được dùng thấu chi theo hợp đồng, ngân hàng phải kiểm tra số dư tiền gửi khả dụng riêng. Một số tiền khả dụng nhờ hạn mức không đồng nghĩa mọi giao dịch đều được phép sử dụng nó.

## 8. Bài thực hành 4: số dư tiền gửi riêng và dư nợ thấu chi riêng

Một ngân hàng quản lý tiền gửi và dư nợ thấu chi ở hai trường riêng. Tài khoản có:

- Số dư tiền gửi: 15.000.000 đồng.
- Hạn mức thấu chi: 30.000.000 đồng.
- Dư nợ thấu chi đã sử dụng: 8.000.000 đồng.
- Khoản giữ chỗ chưa hạch toán: 10.000.000 đồng.
- Khoản phong tỏa: 2.000.000 đồng.
- Phần hạn mức bị khóa: 3.000.000 đồng.

Hạn mức thấu chi còn được phép sử dụng:

~~~text
30.000.000 - 8.000.000 - 3.000.000
= 19.000.000 đồng
~~~

Số dư khả dụng:

~~~text
15.000.000 - 10.000.000 - 2.000.000 + 19.000.000
= 22.000.000 đồng
~~~

Kết quả 22.000.000 đồng chỉ đúng với mô hình số dư tiền gửi chưa phản ánh dư nợ thấu chi. Nếu hệ thống đã thể hiện số dư sổ cái ròng là 7.000.000 đồng sau khi bù trừ khoản thấu chi 8.000.000 đồng với tiền gửi 15.000.000 đồng, không được tiếp tục trừ dư nợ 8.000.000 đồng; phải chuyển sang công thức tương ứng với cách A và xác định hạn mức còn hiệu lực theo cách biểu diễn đó.

Ví dụ này cho thấy trước khi tính phải biết số dư đang được cung cấp là số dư tiền gửi gộp, số dư ròng hay số dư đã bao gồm thấu chi. Nếu không xác định được, không thể đưa ra con số khả dụng đáng tin cậy.

## 9. Các quy tắc đặc biệt với nhiều khoản giữ

### 9.1. Giữ chỗ tăng hoặc giảm

Một giao dịch thẻ có thể được giữ 2.000.000 đồng lúc cấp phép và sau đó tăng lên 2.500.000 đồng do điều chỉnh giá trị. Ngân hàng phải thay thế số giữ hiệu lực thành 2.500.000 đồng hoặc chỉ giữ phần tăng thêm 500.000 đồng tùy cách lưu, nhưng tổng số tiền làm giảm khả dụng phải là 2.500.000 đồng.

Không cộng cả khoản 2.000.000 đồng ban đầu và 2.500.000 đồng cập nhật thành 4.500.000 đồng. Nếu giao dịch chỉ quyết toán 2.300.000 đồng, phần giữ dư 200.000 đồng phải được giải phóng theo quy tắc sản phẩm.

### 9.2. Giữ chỗ được quyết toán một phần

Ví dụ khoản giữ 10.000.000 đồng, giao dịch quyết toán trước 6.000.000 đồng:

- Ghi nợ sổ cái 6.000.000 đồng.
- Giữ chỗ còn lại 4.000.000 đồng.
- Tổng tác động đến khả dụng là 10.000.000 đồng, không phải 16.000.000 đồng.

Khi 4.000.000 đồng còn lại được giải phóng, số dư khả dụng tăng 4.000.000 đồng. Nếu phần còn lại được quyết toán thêm, ghi nợ phần đó và tất toán giữ chỗ tương ứng.

### 9.3. Nhiều khoản giữ trùng phạm vi tiền

Nếu cùng một khoản tiền vừa bị giữ cho một lệnh chuyển vừa bị gắn vào một bản ghi chờ khác, ngân hàng cần xác định đó là hai nghĩa vụ độc lập hay hai biểu diễn của cùng nghĩa vụ. Nếu cùng một nghĩa vụ, chỉ tính một lần. Nếu là hai nghĩa vụ riêng, phải tính cả hai nhưng tổng giữ không được vượt số dư và hạn mức hợp lệ.

Nếu một quyết định phong tỏa bao trùm toàn bộ tài khoản, không tiếp tục cộng riêng từng khoản giữ nằm bên trong phạm vi phong tỏa nếu quyết định đã khiến các khoản đó không thể sử dụng và quy tắc số dư đã tính phần phong tỏa tổng. Tuy nhiên, vẫn phải giữ các mã giao dịch riêng để đối soát và xử lý khi phong tỏa được gỡ.

### 9.4. Hết hạn khoản giữ

Khoản giữ chỗ có thể có thời hạn. Hết thời hạn không phải lúc nào cũng đủ để giải phóng tự động:

- Nếu sản phẩm quy định hết hạn là giải phóng và không còn giao dịch đang xử lý, có thể giải phóng theo quy tắc.
- Nếu giao dịch đã được quyết toán hoặc còn trạng thái chưa rõ, phải đối chiếu trước khi giải phóng.
- Nếu khoản giữ xuất phát từ quyết định phong tỏa, chỉ hết hạn khi căn cứ và điều kiện giải tỏa cho phép.
- Nếu khoản giữ thẻ hết hạn nhưng ngân hàng vẫn nhận được bản ghi quyết toán hợp lệ, cần xử lý theo quy tắc mạng thẻ và quy trình tra soát; không kết luận giao dịch vô hiệu chỉ vì khoản giữ ban đầu đã hết hạn.

Mọi lần hết hạn hoặc giải phóng phải lưu thời điểm, lý do và kết quả. Không xóa bản ghi giữ để làm mất dấu vết.

## 10. Tính khả dụng khi có nhiều giao dịch đồng thời

Số dư khả dụng phải được tính nhất quán khi nhiều lệnh ghi nợ cùng đến một tài khoản. Nếu các lệnh cùng đọc một giá trị trước khi khoản giữ mới được tạo, ngân hàng có thể chấp nhận vượt số dư.

### 10.1. Ví dụ hai lệnh độc lập

Tài khoản có số dư khả dụng 20.000.000 đồng. Hai lệnh độc lập:

- Lệnh A chuyển 15.000.000 đồng, mã tham chiếu A.
- Lệnh B chuyển 15.000.000 đồng, mã tham chiếu B.

Hai lệnh đều được khách hàng xác nhận riêng và không phải retry. Tổng yêu cầu là 30.000.000 đồng, vượt số dư khả dụng 10.000.000 đồng.

Ngân hàng phải bảo đảm việc kiểm tra số dư và giữ chỗ được thực hiện như một quyết định nguyên tử trên cùng tài khoản:

1. Lệnh A được kiểm tra và giữ 15.000.000 đồng.
2. Số dư khả dụng còn 5.000.000 đồng.
3. Lệnh B được kiểm tra trên số dư mới 5.000.000 đồng và bị từ chối do không đủ tiền, trừ khi có thấu chi hợp lệ.

Không được để cả A và B cùng thấy 20.000.000 đồng khả dụng rồi cùng giữ 15.000.000 đồng.

### 10.2. Phân biệt retry với hai lệnh hợp lệ

**Một lệnh được gửi lại:** khách hàng gửi lệnh A 15.000.000 đồng với mã A. Ngân hàng đã giữ tiền hoặc ghi sổ nhưng phản hồi bị mất. Kênh gửi lại cùng mã A và cùng nội dung. Đây là cùng một lệnh; ngân hàng trả kết quả cũ và không tạo khoản giữ hoặc bút toán mới.

**Hai lệnh hợp lệ:** khách hàng chủ động tạo lệnh A 8.000.000 đồng và lệnh B 7.000.000 đồng, mỗi lệnh có mã riêng. Đây là hai nghĩa vụ thanh toán độc lập. Nếu tổng 15.000.000 đồng nằm trong số dư khả dụng và cả hai đạt các điều kiện khác, ngân hàng xử lý cả hai.

Chống xử lý lặp và kiểm soát cạnh tranh số dư giải quyết hai vấn đề khác nhau:

- Cùng mã lệnh và cùng nội dung không được tạo nhiều hiệu ứng tài chính.
- Mã lệnh khác nhau vẫn phải cạnh tranh trên số dư và hạn mức mới nhất.

Không gộp hai lệnh độc lập chỉ vì cùng số tiền hoặc cùng người thụ hưởng. Không xử lý lại cùng một lệnh chỉ vì kênh gửi lại thông điệp.

## 11. Xử lý giao dịch chưa rõ kết quả và khoản giữ

### 11.1. Timeout không có nghĩa là thất bại

Một lệnh chuyển tiền có thể đã được ghi sổ hoặc đã chuyển sang hệ thống thanh toán nhưng phản hồi bị mất. Khi đó, trạng thái giao dịch chưa rõ kết quả. Nếu ngân hàng giải phóng khoản giữ ngay sau timeout, khách hàng có thể sử dụng lại số tiền trong khi lệnh đầu tiên vẫn hoàn tất sau đó.

Vì vậy, khi chưa rõ kết quả:

- Giữ nguyên mã tham chiếu của lệnh gốc.
- Tra cứu trạng thái tại kênh nhận lệnh, hệ thống ghi sổ và hệ thống thanh toán liên quan.
- Đối chiếu bút toán ghi nợ, ghi có, số tiền, tài khoản và người thụ hưởng.
- Giữ khoản giữ chỗ trong khi chưa có căn cứ giải phóng.
- Không tạo lệnh thay thế với mã mới chỉ để thử lại.
- Chỉ giải phóng khi xác nhận lệnh thất bại, không còn xử lý dở dang và không có bút toán cần giữ lại.

### 11.2. Trạng thái và cách tác động lên khả dụng

| Kết quả giao dịch | Số dư sổ cái | Khoản giữ | Số dư khả dụng |
|---|---|---|---|
| Đã tiếp nhận, đang chờ | Chưa đổi | Giữ theo số tiền được dành | Giảm theo khoản giữ |
| Đã ghi sổ thành công | Giảm theo bút toán | Chuyển thành đã quyết toán, không trừ lại | Thường không đổi so với ngay trước khi ghi sổ nếu giữ đúng số tiền |
| Thất bại, chưa ghi sổ | Không đổi | Giải phóng khi xác nhận thất bại | Tăng lại theo số tiền giải phóng |
| Chưa rõ kết quả | Chưa thể kết luận | Tiếp tục giữ theo quy tắc | Chưa tăng lại cho đến khi có căn cứ |
| Hủy hợp lệ trước ghi sổ | Không đổi | Giải phóng đúng một lần | Tăng lại theo số tiền giải phóng |
| Hoàn trả sau khi đã ghi sổ | Tăng theo bút toán hoàn trả | Không dùng giữ cũ thay cho bút toán hoàn | Tăng theo số tiền hoàn được ghi sổ |

### 11.3. Đối soát khoản giữ cuối ngày

Đối soát cần so khớp:

- Mã khoản giữ và mã lệnh gốc.
- Tài khoản, số tiền và loại giao dịch.
- Số tiền ban đầu, phần đã quyết toán, phần đã giải phóng và số còn giữ.
- Thời điểm tạo, cập nhật, hết hạn và giải phóng.
- Trạng thái ghi sổ và trạng thái thanh toán.
- Bút toán ghi nợ/ghi có liên quan.
- Số dư sổ cái và số dư khả dụng sau xử lý.
- Mã quyết định đối với khoản phong tỏa.

Các trường hợp cần đưa vào danh sách ngoại lệ:

- Lệnh đã ghi sổ nhưng khoản giữ vẫn còn nguyên.
- Lệnh thất bại nhưng khoản giữ chưa được giải phóng.
- Khoản giữ đã giải phóng nhưng lệnh sau đó lại được xác nhận thành công.
- Một mã lệnh có nhiều khoản giữ hoặc nhiều bút toán ghi nợ.
- Khoản giữ tăng/giảm nhưng tổng số còn giữ không khớp.
- Phong tỏa hết hiệu lực nhưng số dư khả dụng chưa được cập nhật.
- Số dư khả dụng âm ngoài phạm vi thấu chi.

Không điều chỉnh số dư trực tiếp để ép khớp. Phải xác định giao dịch nguồn, trạng thái giữ, bút toán và căn cứ trước khi tạo điều chỉnh hoặc giải phóng.

## 12. Độ trễ và tính đúng của số dư trong tải cao

Tính số dư khả dụng là một quyết định nghiệp vụ có ảnh hưởng trực tiếp đến việc ngân hàng có chấp nhận ghi nợ hay không. Trong tải cao, yêu cầu phản hồi nhanh phải đi cùng độ chính xác của khoản giữ và hạn mức.

### 12.1. Các chỉ số cần đo

Ngân hàng nên theo dõi riêng:

- Độ trễ đọc số dư sổ cái.
- Độ trễ tổng hợp các khoản giữ, phong tỏa và khoản ghi có chờ.
- Độ trễ kiểm tra hạn mức thấu chi và điều kiện sản phẩm.
- Độ trễ kiểm tra và tạo giữ chỗ.
- Độ trễ chuyển giữ chỗ thành bút toán.
- Độ trễ truy vấn trạng thái giao dịch chưa rõ.
- Tỷ lệ timeout, tỷ lệ giữ chỗ mồ côi và thời gian đối soát ngoại lệ.

Nên theo dõi p50, p95, p99 theo kênh, loại giao dịch, thời điểm và quy mô tải. Ví dụ minh họa, ngân hàng có thể đặt mục tiêu p95 tra cứu số dư khả dụng dưới 500 ms và p95 kiểm tra/giữ chỗ dưới 1 giây. Đây là giá trị tham khảo để minh họa cách đặt SLA, không phải chuẩn chung cho mọi ngân hàng.

Phải phân biệt thời gian trả số dư để hiển thị với thời gian hoàn tất quyết định ghi nợ. Một màn hình đọc số dư nhanh không bảo đảm lệnh chuyển tiền có thể được chấp nhận nếu chưa thực hiện kiểm tra và giữ chỗ trên số dư mới nhất.

### 12.2. Các yêu cầu về tính đúng

Trong mọi tải, ngân hàng phải bảo đảm:

- Mỗi khoản giữ được tính đúng một lần.
- Giữ chỗ chỉ được chuyển thành ghi nợ hoặc giải phóng một lần.
- Giao dịch đã ghi sổ không tiếp tục bị trừ như khoản pending.
- Hai lệnh độc lập không cùng sử dụng một số dư cũ.
- Hạn mức thấu chi được tính theo đúng cách biểu diễn dư nợ.
- Không dùng hạn mức hết hiệu lực hoặc bị khóa.
- Khoản phong tỏa không bị bù trừ bằng thấu chi trái điều kiện.
- Số dư khả dụng không vượt số tiền thực sự có thể sử dụng.
- Mọi thay đổi khả dụng có thể truy ngược đến giao dịch, khoản giữ hoặc quyết định tương ứng.

Nếu hệ thống cung cấp số dư khả dụng theo thời điểm, cần lưu thời điểm dữ liệu và trạng thái các khoản giữ được dùng để tính. Khi giao dịch ghi nợ được chốt, phải kiểm tra lại điều kiện trọng yếu để không dùng số dư hiển thị đã cũ.

## 13. Bài tập tự luyện và đáp án

Các số liệu sau là ví dụ học tập độc lập, đơn vị đồng Việt Nam. Giả định khoản giữ và hạn chế đều chưa được phản ánh trong số dư sổ cái; khoản thấu chi được sử dụng theo đúng mô hình nêu trong từng câu.

### Bài 1 — Nhiều khoản giữ, không có thấu chi

Tài khoản có số dư sổ cái 75.000.000 đồng. Các khoản còn hiệu lực:

- Giữ chỗ thẻ: 4.000.000 đồng.
- Giữ chỗ chuyển tiền: 12.000.000 đồng.
- Giữ chỗ ATM: 3.000.000 đồng.
- Phong tỏa: 8.000.000 đồng.
- Số dư tối thiểu: 2.000.000 đồng.

**Yêu cầu:** Tính số dư khả dụng.

**Đáp án:**

~~~text
Tổng khoản giữ/hạn chế
= 4.000.000 + 12.000.000 + 3.000.000 + 8.000.000 + 2.000.000
= 29.000.000

Số dư khả dụng
= 75.000.000 - 29.000.000
= 46.000.000 đồng
~~~

### Bài 2 — Một khoản giữ được quyết toán một phần

Tài khoản có số dư sổ cái 40.000.000 đồng. Một giao dịch thẻ đang giữ 10.000.000 đồng và đã quyết toán 6.000.000 đồng. Ngoài ra có phong tỏa 5.000.000 đồng và giữ chỗ ATM 2.000.000 đồng.

**Yêu cầu:** Tính số dư khả dụng trước và sau khi giải phóng phần giữ chỗ thẻ còn lại.

**Đáp án:**

~~~text
Giữ chỗ thẻ còn lại = 10.000.000 - 6.000.000 = 4.000.000

Số dư sổ cái sau quyết toán = 40.000.000 - 6.000.000
= 34.000.000

Số dư khả dụng trước giải phóng
= 34.000.000 - 4.000.000 - 5.000.000 - 2.000.000
= 23.000.000 đồng

Sau khi giải phóng 4.000.000 còn giữ:
= 34.000.000 - 5.000.000 - 2.000.000
= 27.000.000 đồng
~~~

### Bài 3 — Có thấu chi và số dư sổ cái âm

Số dư sổ cái là -12.000.000 đồng, hạn mức thấu chi tổng 40.000.000 đồng. Có giữ chỗ 5.000.000 đồng và phong tỏa 3.000.000 đồng. Giả định số dư âm đã bao gồm phần thấu chi đã sử dụng.

**Yêu cầu:** Tính số dư khả dụng.

**Đáp án:**

~~~text
-12.000.000 - 5.000.000 - 3.000.000 + 40.000.000
= 20.000.000 đồng
~~~

Không trừ thêm 12.000.000 đồng dư nợ thấu chi đã sử dụng vì khoản này đã phản ánh trong số dư âm.

### Bài 4 — Hai lệnh đồng thời

Số dư khả dụng là 18.000.000 đồng. Hai lệnh độc lập, mỗi lệnh 12.000.000 đồng, có mã tham chiếu riêng và cùng đến gần như đồng thời.

**Yêu cầu:** Xác định kết quả đúng.

**Đáp án:** Một lệnh có thể được chấp nhận và giữ 12.000.000 đồng; số dư khả dụng còn 6.000.000 đồng. Lệnh còn lại phải bị từ chối do không đủ tiền nếu không có thấu chi hợp lệ. Không được chấp nhận cả hai trên cùng số dư cũ.

### Bài 5 — Retry sau timeout

Lệnh chuyển 9.000.000 đồng đã được giữ chỗ và ghi sổ thành công, nhưng ứng dụng không nhận được phản hồi. Ứng dụng gửi lại cùng mã tham chiếu và cùng nội dung.

**Yêu cầu:** Số dư có giảm thêm không?

**Đáp án:** Không. Ngân hàng tra cứu trạng thái của mã lệnh gốc và trả kết quả ban đầu. Không tạo giữ chỗ hoặc bút toán thứ hai.

### Bài 6 — Phân biệt mô hình thấu chi

Hệ thống X hiển thị số dư sổ cái ròng 5.000.000 đồng sau khi đã phản ánh 5.000.000 đồng thấu chi sử dụng, hạn mức thấu chi tổng 25.000.000 đồng. Hệ thống Y hiển thị số dư tiền gửi riêng 10.000.000 đồng, hạn mức 25.000.000 đồng và dư nợ thấu chi 5.000.000 đồng. Cả hai có giữ chỗ 2.000.000 đồng và không có hạn chế khác. Hai cách biểu diễn mô tả cùng một vị thế kinh tế: tiền gửi 10.000.000 đồng, đã sử dụng 5.000.000 đồng thấu chi.

**Yêu cầu:** Tính số dư khả dụng của từng hệ thống.

**Đáp án:**

~~~text
Hệ thống X (số dư đã bao gồm phần thấu chi sử dụng):
= 5.000.000 - 2.000.000 + 25.000.000
= 28.000.000 đồng

Hệ thống Y (số dư tiền gửi chưa bao gồm dư nợ thấu chi):
Hạn mức còn lại = 25.000.000 - 5.000.000 = 20.000.000
Số dư khả dụng = 10.000.000 - 2.000.000 + 20.000.000
= 28.000.000 đồng
~~~

Hai cách biểu diễn khác nhau nhưng cùng mô tả một vị thế kinh tế nên kết quả khả dụng phải bằng nhau. Nếu kết quả không khớp, cần kiểm tra xem số dư đầu vào đã bao gồm dư nợ thấu chi hay chưa, khoản giữ nào đang bị tính trùng và phần hạn mức nào bị khóa.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau tập trung vào kết quả tính khả dụng và biến động khoản giữ. Giá trị, điều kiện thấu chi và thời hạn giữ cụ thể phải lấy từ hợp đồng và chính sách sản phẩm đã được phê duyệt.

### 14.1. Tính số dư và tổng hợp khoản giữ

1. **Số dư cơ bản:** Với số dư sổ cái 100.000.000 đồng và các khoản giữ/hạn chế tổng cộng 43.000.000 đồng, hệ thống trả số dư khả dụng 57.000.000 đồng khi không có thấu chi.
2. **Nhiều loại giữ:** Hệ thống phân biệt giữ chỗ thẻ, ATM, chuyển tiền, phong tỏa, cầm cố, số dư tối thiểu và tiền ghi có chờ.
3. **Không tính trùng:** Một giao dịch có cả bản ghi giữ chỗ và bản ghi pending đại diện cùng nghĩa vụ chỉ bị trừ một lần.
4. **Giữ được cập nhật:** Khi khoản giữ 2.000.000 đồng được cập nhật thành 2.500.000 đồng, tổng giữ hiệu lực là 2.500.000 đồng, không phải 4.500.000 đồng.
5. **Quyết toán một phần:** Khi giữ 10.000.000 đồng và ghi nợ 6.000.000 đồng, khoản giữ còn lại là 4.000.000 đồng.
6. **Giải phóng:** Khi khoản giữ được giải phóng hợp lệ, số dư khả dụng tăng đúng phần còn giữ; số dư sổ cái không tự tăng nếu không có bút toán tiền.
7. **Phong tỏa:** Khi giải tỏa một phần phong tỏa, số dư khả dụng tăng đúng phần được giải tỏa và phần còn lại vẫn bị hạn chế.
8. **Ghi có chờ thu:** Khoản ghi có chưa đủ điều kiện sử dụng không được cộng vào số dư khả dụng.
9. **Số dư tối thiểu:** Phần số dư tối thiểu theo hợp đồng không được sử dụng cho giao dịch không được phép.

### 14.2. Thấu chi

10. **Điều kiện hiệu lực:** Hạn mức chỉ được cộng khi đã phê duyệt, còn hiệu lực và giao dịch thuộc phạm vi được sử dụng.
11. **Mô hình số dư ròng:** Khi số dư sổ cái đã bao gồm dư nợ thấu chi, hệ thống cộng hạn mức tổng theo đúng mô hình và không trừ dư nợ lần thứ hai.
12. **Mô hình số dư riêng:** Khi dư nợ thấu chi được quản lý riêng, hệ thống tính hạn mức còn lại bằng hạn mức phê duyệt trừ phần đã sử dụng và phần bị khóa.
13. **Không dùng hạn mức bị khóa:** Phần thấu chi bị tạm khóa hoặc hết hiệu lực không được cộng vào số dư khả dụng.
14. **Phạm vi giao dịch:** Giao dịch không được phép sử dụng thấu chi bị kiểm tra theo số dư tiền gửi khả dụng riêng hoặc quy tắc sản phẩm.
15. **Không vượt hạn mức:** Giao dịch khiến tổng dư nợ vượt hạn mức được phép phải bị từ chối hoặc chuyển quy trình phê duyệt ngoại lệ nếu sản phẩm có quy định.

### 14.3. Giao dịch và trạng thái giữ

16. **Giữ chỗ mới:** Khi lệnh được chấp nhận và giữ tiền, số dư sổ cái chưa đổi nhưng số dư khả dụng giảm đúng số tiền giữ.
17. **Ghi sổ thành công:** Khi lệnh thành công, số dư sổ cái giảm và khoản giữ tương ứng được tất toán; không trừ hai lần.
18. **Thất bại:** Khi xác nhận lệnh thất bại và chưa ghi sổ, khoản giữ được giải phóng đúng một lần.
19. **Chưa rõ kết quả:** Khi timeout, khoản giữ tiếp tục được quản lý theo trạng thái chưa rõ; hệ thống không tự giải phóng chỉ vì mất phản hồi.
20. **Retry cùng mã:** Khi cùng mã lệnh và cùng nội dung được gửi lại, hệ thống trả trạng thái ban đầu, không tạo giữ chỗ hoặc ghi nợ mới.
21. **Hai lệnh độc lập:** Hai mã lệnh riêng được đánh giá riêng và cạnh tranh trên số dư khả dụng mới nhất.
22. **Giữ trùng:** Khi hai bản ghi giữ cùng tham chiếu một giao dịch, hệ thống không cộng cả hai vào tổng giữ.
23. **Hết hạn:** Khoản giữ chỉ được giải phóng tự động khi đáp ứng điều kiện hết hạn của loại khoản và không còn giao dịch đang xử lý.

### 14.4. Tải cao và đối soát

24. **Kiểm tra đồng thời:** Với số dư khả dụng 20.000.000 đồng và hai lệnh độc lập 15.000.000 đồng, hệ thống không chấp nhận cả hai nếu không có thấu chi hợp lệ.
25. **Độ trễ:** Báo cáo vận hành có p50, p95, p99 và tỷ lệ timeout cho đọc số dư, tổng hợp giữ, kiểm tra thấu chi, giữ chỗ và ghi sổ.
26. **Tính đúng số dư:** Tổng ghi nợ, giữ chỗ và phong tỏa không vượt khả năng sử dụng được phép; không phát sinh số dư khả dụng dương giả do dữ liệu cũ.
27. **Đối soát:** Giao dịch đã ghi sổ nhưng giữ chỗ còn tồn, lệnh thất bại chưa giải phóng, giữ chỗ sai số tiền hoặc số dư lệch xuất hiện trong danh sách ngoại lệ.
28. **Dấu vết:** Mỗi thay đổi khoản giữ có mã tham chiếu, thời điểm, lý do, số tiền trước/sau và trạng thái cuối.
29. **Đối chiếu sổ cái:** Số dư cuối kỳ bằng số dư đầu kỳ cộng ghi có trừ ghi nợ đã hạch toán; các khoản giữ được đối chiếu riêng với danh sách giữ hiệu lực.
30. **Khôi phục trạng thái:** Sau khi đối soát giao dịch chưa rõ, số dư sổ cái, số dư khả dụng và khoản giữ được cập nhật nhất quán, không tạo bút toán lặp.

## 15. Nguyên tắc vận hành

Muốn tính đúng số dư khả dụng, trước hết phải biết số dư sổ cái đang biểu diễn theo mô hình nào, từng khoản giữ đại diện cho nghĩa vụ gì, khoản nào đã được ghi sổ và hạn mức thấu chi được theo dõi ra sao. Tổng hợp đúng là cộng các khoản độc lập còn hiệu lực và loại bỏ các bản ghi trùng hoặc đã kết thúc.

Một khoản giữ khi được ghi sổ phải chuyển thành bút toán mà không tiếp tục làm giảm khả dụng lần thứ hai. Một khoản giữ được giải phóng phải làm khả dụng tăng đúng phần còn lại, không tự ghi có thêm tiền. Hạn mức thấu chi chỉ được cộng theo đúng mô hình số dư và điều kiện sản phẩm.

Trong tải cao, các lệnh độc lập phải cạnh tranh trên số dư mới nhất; cùng một lệnh gửi lại phải trả kết quả cũ. Khi giao dịch chưa rõ, giữ nguyên tham chiếu và đối soát trước khi giải phóng hoặc tạo lệnh thay thế. Độ trễ thấp chỉ có ý nghĩa khi số dư khả dụng vẫn chính xác, giải thích được và đối chiếu được với bút toán cùng các khoản giữ còn hiệu lực.
