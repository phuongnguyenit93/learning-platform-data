# Số tiền thu nhỏ hơn nghĩa vụ đến hạn

Khi khách hàng thanh toán ít hơn tổng nghĩa vụ đến hạn, ngân hàng phải xác định chính xác số tiền đã nhận, phần tiền được phân bổ cho từng nghĩa vụ và số tiền còn thiếu. Một khoản thu một phần có thể thanh toán hết lãi nhưng chưa đủ gốc, thanh toán phí và một phần lãi, hoặc được phân bổ vào kỳ quá hạn cũ trước khi trả kỳ hiện tại. Kết quả phụ thuộc hợp đồng tín dụng, quy định áp dụng và chính sách phân bổ đã được phê duyệt.

Ngân hàng cần phân biệt bốn số liệu: **nghĩa vụ đến hạn**, **tiền thực nhận**, **tiền đã phân bổ** và **nghĩa vụ còn thiếu**. Lệnh khách hàng vừa tạo hoặc khoản tiền đang chờ quyết toán chưa chắc đã là tiền đã thu. Nếu tiền đã vào ngân hàng nhưng chưa xác định được khoản vay/kỳ phải trả, khoản đó phải được theo dõi chờ phân bổ; không tự ý giảm dư nợ gốc hoặc đóng kỳ nợ.

Việc thu thiếu không có nghĩa toàn bộ khoản vay lập tức quá hạn hoặc toàn bộ dư nợ gốc phải chuyển quá hạn. Cần xác định thành phần nào đã đến hạn, thành phần nào được thanh toán, phần còn thiếu thuộc kỳ nào, ngày đến hạn nào và cách tính số ngày quá hạn theo chính sách. Nếu khoản thu được phân bổ vào gốc, dư nợ gốc giảm đúng phần gốc đã thu; nếu chỉ thu lãi/phí, dư nợ gốc không giảm.

## 1. Phân biệt nghĩa vụ đến hạn, tiền nhận và số còn thiếu

Một khoản thanh toán đến hạn có thể bao gồm nhiều thành phần. Ngân hàng phải tách từng thành phần để xác định phần nào đã trả và phần nào còn nợ.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Nghĩa vụ gốc đến hạn | Phần dư nợ gốc phải trả trong kỳ theo lịch hoặc quyết định điều chỉnh | 80.000.000 VND |
| Lãi trong hạn đến hạn | Lãi phát sinh đến kỳ và phải thanh toán theo hợp đồng | 15.000.000 VND |
| Lãi quá hạn/lãi chậm trả | Khoản lãi phát sinh do nghĩa vụ trả nợ không được thanh toán đúng hạn theo quy tắc | 1.000.000 VND |
| Phí đến hạn | Phí hợp lệ đã đến hạn theo hợp đồng/chính sách | 4.000.000 VND |
| Tổng nghĩa vụ đến hạn | Tổng các thành phần phải trả tại mốc đang xét | 100.000.000 VND nếu gồm 80 triệu gốc, 15 triệu lãi và 5 triệu phí |
| Tiền thực nhận | Số tiền ngân hàng đã nhận và có thể xác minh được từ nguồn thanh toán | 50.000.000 VND |
| Tiền đã phân bổ | Phần tiền nhận đã được gán vào các khoản gốc/lãi/phí cụ thể | 50.000.000 VND |
| Tiền chờ phân bổ (unapplied cash) | Tiền đã nhận nhưng chưa xác định hoặc chưa hoàn tất phân bổ | 10.000.000 VND |
| Nghĩa vụ còn thiếu | Phần nghĩa vụ đến hạn chưa được thanh toán sau phân bổ hợp lệ | 50.000.000 VND |

### 1.1. Công thức tổng nghĩa vụ đến hạn

Một cách biểu diễn minh họa:

\[
Due = P_{due} + I_{current} + I_{overdue} + F_{due} + O_{due}
\]

Trong đó:

- `P_due`: gốc đến hạn.
- `I_current`: lãi trong hạn đến hạn.
- `I_overdue`: lãi quá hạn/lãi chậm trả đã đến hạn theo quy tắc.
- `F_due`: phí hợp lệ đến hạn.
- `O_due`: nghĩa vụ khác được phép thu theo hợp đồng/chính sách.

Không đưa khoản chưa đến hạn vào tổng nghĩa vụ phải thu ngay. Không đưa khoản phí chưa phát sinh hoặc không có căn cứ vào số tiền phải thu. Các thành phần và cách tính phải theo sản phẩm cụ thể.

### 1.2. Công thức số tiền còn thiếu theo thành phần

Với từng thành phần `k`:

\[
Shortfall_k = \max(0, Due_k - Allocated_k)
\]

Tổng thiếu hụt:

\[
TotalShortfall = \sum_k Shortfall_k
\]

`Allocated_k` chỉ là số tiền đã được phân bổ hợp lệ vào thành phần đó. Tiền đang chờ phân bổ hoặc lệnh chuyển tiền chưa có kết quả cuối không được tự động tính là đã trả nghĩa vụ.

### 1.3. Số tiền nhận và số tiền phân bổ có thể khác nhau

Khách hàng chuyển 50.000.000 đồng, ngân hàng đã nhận tiền nhưng chưa xác định được khoản vay/kỳ. Khi đó tiền thực nhận là 50.000.000 đồng, tiền đã phân bổ có thể bằng 0 và tiền chờ phân bổ là 50.000.000 đồng. Chỉ sau khi xác minh mã khoản vay, khách hàng và chỉ thị thu nợ, ngân hàng mới phân bổ vào các thành phần. Không ghi giảm gốc trước khi có căn cứ.

### 1.4. Lệnh thanh toán chưa thành công không phải tiền đã thu

Khách hàng tạo lệnh chuyển tiền 50.000.000 đồng nhưng trạng thái vẫn `PENDING` hoặc `UNKNOWN`. Ngân hàng phải tra cứu giao dịch gốc và tài khoản nguồn/clearing. Không đánh dấu kỳ nợ paid hoặc giảm dư nợ chỉ dựa trên ảnh chụp màn hình “đã gửi lệnh”. Nếu tiền đã bị ghi Nợ nhưng khoản vay chưa cập nhật, cần đối soát và phân bổ từ khoản tiền đã nhận; không ghi Nợ khách hàng lần hai.

## 2. Hai lớp quyết định khi phân bổ khoản thu

Phân bổ khoản thu thường gồm hai quyết định riêng:

1. **Chọn nghĩa vụ/kỳ nào được thanh toán trước:** ví dụ khoản vay nào, kỳ quá hạn nào, kỳ đến hạn hiện tại hay khoản trả trước.
2. **Chọn thành phần nào trong nghĩa vụ được thanh toán trước:** ví dụ phí, lãi quá hạn, lãi trong hạn, gốc quá hạn, gốc trong hạn.

Chính sách có thể kết hợp cả hai lớp. Ví dụ ngân hàng chọn kỳ quá hạn lâu nhất trước, sau đó trong kỳ đó thu phí hợp lệ, lãi quá hạn, lãi trong hạn rồi gốc. Một sản phẩm khác có thể quy định thứ tự khác. Không suy ra thứ tự phân bổ chỉ từ tên sản phẩm hoặc cách một hệ thống khác đang vận hành.

### 2.1. Thứ tự giữa các kỳ

Các quy tắc thường gặp gồm:

- Kỳ quá hạn lâu nhất trước (oldest due first).
- Kỳ đến hạn sớm nhất trước.
- Phân bổ theo thứ tự kỳ do hợp đồng quy định.
- Phân bổ theo chỉ thị khách hàng nếu sản phẩm cho phép và chỉ thị hợp lệ.
- Phân bổ theo tỷ lệ (pro-rata) giữa các kỳ hoặc các khoản nghĩa vụ trong phạm vi được phép.
- Phân bổ vào khoản vay được chỉ định; không tự lấy tiền trả khoản vay khác nếu không có quyền/căn cứ.

### 2.2. Thứ tự giữa gốc, lãi và phí

Thứ tự có thể là phí hợp lệ, lãi quá hạn, lãi trong hạn, gốc quá hạn, gốc trong hạn; hoặc một trình tự khác theo hợp đồng/quy định. Cần làm rõ:

- Phí nào được phép thu và có đến hạn chưa.
- Lãi quá hạn được tính trên thành phần nào và từ ngày nào.
- Lãi trong hạn của kỳ hiện tại có được ưu tiên trước gốc hay không.
- Gốc quá hạn có được ưu tiên hơn lãi trong hạn của kỳ mới hay không.
- Tiền thu một phần có được phân bổ theo tỷ lệ hay phải thanh toán hết một thành phần trước.
- Khách hàng có quyền chỉ định trả gốc trước hạn hay không.

### 2.3. Không có một waterfall chung cho mọi ngân hàng

Thứ tự phân bổ phải được xác định từ hợp đồng, quy định và chính sách của sản phẩm. Ví dụ trong bài chỉ minh họa cách tính khi đã giả định thứ tự. Khi yêu cầu chưa rõ hoặc có xung đột giữa hợp đồng và cấu hình, phải chuyển kiểm soát/pháp chế/người có thẩm quyền xác định; không tự chọn thứ tự có lợi cho ngân hàng hoặc khách hàng.

### 2.4. Không thu phí hoặc lãi không có căn cứ

Khoản thu chỉ được phân bổ vào nghĩa vụ hợp lệ. Phí chưa phát sinh, phí đã miễn, khoản tranh chấp hoặc lãi tính sai không được tự động đưa vào waterfall. Nếu một khoản phải thu đang khiếu nại, cần lưu trạng thái và xử lý theo quy trình; không tự bỏ qua nếu vẫn có căn cứ phải thu, cũng không tiếp tục thu khi đã có quyết định tạm dừng/điều chỉnh hợp lệ.

## 3. Ví dụ cơ bản: thu 50 triệu trên nghĩa vụ 100 triệu

Giả sử đến ngày 10/06, khoản vay có các nghĩa vụ:

| Thành phần | Số tiền đến hạn |
|---|---:|
| Gốc đến hạn | 80.000.000 |
| Lãi trong hạn đến hạn | 15.000.000 |
| Phí hợp lệ đến hạn | 5.000.000 |
| **Tổng nghĩa vụ** | **100.000.000** |

Khách hàng thanh toán 50.000.000 đồng. Giả định hợp đồng quy định thứ tự phân bổ là phí, lãi trong hạn, rồi gốc.

| Thành phần | Đến hạn | Phân bổ từ khoản thu | Còn thiếu |
|---|---:|---:|---:|
| Phí | 5.000.000 | 5.000.000 | 0 |
| Lãi trong hạn | 15.000.000 | 15.000.000 | 0 |
| Gốc | 80.000.000 | 30.000.000 | 50.000.000 |
| **Tổng** | **100.000.000** | **50.000.000** | **50.000.000** |

Kết quả:

- Phí và lãi đến hạn được thanh toán đủ.
- Gốc đến hạn còn thiếu 50.000.000 đồng.
- Dư nợ gốc chỉ giảm 30.000.000 đồng, không giảm 50.000.000 đồng.
- Kỳ gốc có trạng thái partial/overdue theo ngày đến hạn và chính sách.
- Không còn thiếu phí/lãi của kỳ này, nhưng lãi tương lai tiếp tục tính trên dư nợ gốc thực tế còn lại.

Nếu dư nợ gốc trước khi thu là 500.000.000 đồng, sau khi 30.000.000 đồng được phân bổ vào gốc, dư nợ gốc còn 470.000.000 đồng. Không giảm gốc 50.000.000 đồng chỉ vì tổng khoản thu là 50.000.000 đồng.

### 3.1. Nếu thứ tự là lãi trước, phí sau, gốc cuối

Nếu hợp đồng quy định lãi trước, phí sau, gốc cuối và tổng lãi/phí vẫn là 20.000.000 đồng, kết quả vẫn có thể là thu hết lãi/phí và 30.000.000 đồng gốc. Tuy nhiên, khi có nhiều loại lãi hoặc phí với thứ tự khác nhau, kết quả từng thành phần có thể thay đổi. Hệ thống phải lưu đúng thứ tự đã áp dụng, không chỉ lưu tổng đã thu.

### 3.2. Nếu khoản thu nhỏ hơn cả lãi và phí

Giả sử phí đến hạn 5.000.000 đồng, lãi đến hạn 15.000.000 đồng, gốc đến hạn 80.000.000 đồng; khách hàng chỉ trả 10.000.000 đồng. Nếu thứ tự là phí trước, rồi lãi, khoản thu phân bổ 5.000.000 đồng vào phí và 5.000.000 đồng vào lãi. Lãi còn thiếu 10.000.000 đồng; gốc còn thiếu 80.000.000 đồng. Dư nợ gốc không giảm.

### 3.3. Nếu hợp đồng cho phép phân bổ theo tỷ lệ

Nếu chính sách được phê duyệt quy định phân bổ theo tỷ lệ trên các thành phần đến hạn, khoản thu 50.000.000 đồng trên nghĩa vụ 100.000.000 đồng có thể thanh toán 50% từng thành phần: 40.000.000 đồng gốc, 7.500.000 đồng lãi và 2.500.000 đồng phí. Khi đó dư nợ gốc giảm 40.000.000 đồng. Đây là kết quả khác với waterfall phí-lãi-gốc; chỉ áp dụng khi hợp đồng/chính sách cho phép.

## 4. Chọn kỳ nợ khi khách hàng còn nhiều kỳ quá hạn

Một khách hàng có thể còn thiếu tiền từ nhiều kỳ khác nhau. Ngân hàng cần xác định khoản thu được áp dụng vào kỳ nào trước khi phân bổ gốc/lãi/phí.

### 4.1. Ví dụ hai kỳ đến hạn

Khách hàng có:

| Kỳ | Ngày đến hạn | Gốc còn thiếu | Lãi còn thiếu | Tổng còn thiếu |
|---|---|---:|---:|---:|
| Kỳ 1 | 10/04 | 20.000.000 | 3.000.000 | 23.000.000 |
| Kỳ 2 | 10/05 | 30.000.000 | 4.000.000 | 34.000.000 |
| **Tổng** |  | **50.000.000** | **7.000.000** | **57.000.000** |

Ngày 10/06 khách hàng trả 30.000.000 đồng. Giả định chính sách ưu tiên kỳ quá hạn lâu nhất, và trong mỗi kỳ thu lãi trước rồi gốc:

- Kỳ 1: thu đủ lãi 3.000.000 đồng và gốc 20.000.000 đồng, tổng 23.000.000 đồng.
- Còn 7.000.000 đồng được phân bổ vào lãi kỳ 2.
- Kỳ 2: phân bổ 4.000.000 đồng vào lãi và 3.000.000 đồng còn lại vào gốc.
- Kỳ 2 còn thiếu gốc 27.000.000 đồng.

Sau thu, kỳ 1 paid; kỳ 2 partial với gốc còn thiếu 27.000.000 đồng. Tổng gốc đã giảm 23.000.000 đồng (20 triệu kỳ 1 và 3 triệu kỳ 2); lãi đã thu 7.000.000 đồng. Tổng khoản thu là 30.000.000 đồng.

### 4.2. Nếu chính sách ưu tiên kỳ hiện tại trước

Nếu chính sách cho phép ưu tiên kỳ hiện tại, khoản thu có thể được phân bổ khác và kỳ cũ vẫn còn quá hạn. Điều này có thể ảnh hưởng DPD, phí/lãi quá hạn và phân loại nợ. Không được tự chọn kỳ hiện tại để làm giảm số ngày quá hạn nếu hợp đồng/chính sách yêu cầu thu kỳ cũ trước.

### 4.3. Nhiều khoản vay của cùng khách hàng

Khách hàng có thể có nhiều khoản vay tại cùng ngân hàng. Khoản thu phải gắn với khoản vay được chỉ định hoặc được phân bổ theo quyền bù trừ/ủy quyền hợp lệ. Không tự lấy tiền trả khoản vay A để bù khoản vay B chỉ vì cùng CIF. Nếu hợp đồng có điều khoản thu nợ chéo, phải kiểm tra phạm vi, tài khoản, đồng chủ sở hữu và các ngoại lệ pháp lý.

## 5. Phân bổ khoản thu một phần theo loại sản phẩm

Cấu trúc khoản vay quyết định các thành phần đến hạn và cách xử lý khi thu thiếu.

| Sản phẩm/cấu trúc | Tình huống thu thiếu | Điểm cần xác định |
|---|---|---|
| Vay trả góp gốc/lãi định kỳ | Tiền nhận thấp hơn tổng gốc và lãi kỳ này | Thứ tự gốc/lãi, kỳ cũ hay kỳ mới, số còn thiếu từng thành phần |
| Vay trả lãi định kỳ, gốc cuối kỳ | Khách hàng chỉ trả một phần lãi định kỳ | Lãi còn thiếu, DPD lãi, dư nợ gốc vẫn giữ nguyên |
| Vay trả gốc định kỳ, lãi cuối kỳ | Khách hàng trả thiếu gốc nhưng lãi chưa đến hạn | Gốc còn thiếu/quá hạn; lãi vẫn phát sinh nhưng chưa đến hạn |
| Thấu chi | Tiền vào tài khoản thấp hơn dư nợ và lãi phải thu | Quyền thu tự động, thứ tự lãi/gốc/phí, dư nợ âm còn lại |
| Thẻ tín dụng | Khách hàng trả ít hơn số dư sao kê hoặc số tiền tối thiểu | Khoản thanh toán tối thiểu, số dư sao kê, lãi/phí và quy tắc phân bổ theo nhóm giao dịch |
| Vay có nhiều tranche | Tiền thu không đủ trả nghĩa vụ của các tranche | Phân bổ theo hợp đồng, thứ tự kỳ hoặc tranche; tránh thu trùng |
| Khoản vay đồng tiền ngoại tệ | Số tiền thu bằng đồng tiền khác hoặc không đủ số tiền quy đổi | Tỷ giá, ngày giá trị, phí chuyển đổi và số thiếu bằng đồng tiền nghĩa vụ |
| Khoản vay cơ cấu | Lịch mới có kỳ trả khác nhau | Dùng lịch có hiệu lực, không áp dụng lịch cũ cho kỳ đã được cơ cấu hợp lệ |

### 5.1. Vay trả góp

Khi khách hàng trả thiếu một kỳ, ngân hàng cần xác định phần gốc và lãi đã được thanh toán theo waterfall. Nếu chỉ thu đủ lãi nhưng thiếu gốc, kỳ lãi có thể paid trong khi kỳ gốc partial/overdue. Nếu khoản thu chỉ đủ một phần lãi, gốc có thể chưa được phân bổ. Trạng thái khoản vay tổng thể cần phản ánh khoản còn thiếu nghiêm trọng nhất theo chính sách, nhưng không được xóa trạng thái riêng của từng thành phần.

### 5.2. Vay trả lãi định kỳ, gốc cuối kỳ

Nếu khách hàng trả thiếu lãi tháng nhưng gốc chưa đến hạn, phần lãi còn thiếu được theo dõi riêng. Dư nợ gốc không giảm và không tự chuyển toàn bộ gốc thành quá hạn chỉ vì thiếu lãi, trừ khi có sự kiện vi phạm/thu hồi trước hạn hợp lệ.

### 5.3. Thấu chi

Khi tài khoản thấu chi nhận tiền vào nhưng số tiền thấp hơn tổng dư nợ gốc, lãi và phí, ngân hàng phân bổ theo điều khoản thu nợ tự động. Nếu tiền vào 20.000.000 đồng trong khi nghĩa vụ là 30.000.000 đồng, chỉ phần được phân bổ mới làm giảm gốc/lãi/phí. Hạn mức khả dụng của facility quay vòng chỉ được khôi phục theo phần gốc đã trả và theo điều kiện hạn mức còn hiệu lực; không khôi phục quyền sử dụng nếu hạn mức đã hết hạn hoặc bị chấm dứt.

### 5.4. Thẻ tín dụng

Thẻ có thể có số dư sao kê, khoản thanh toán tối thiểu, giao dịch trả góp, giao dịch rút tiền mặt, phí và lãi theo nhóm giao dịch. Khách hàng trả thấp hơn tổng số dư sao kê nhưng bằng hoặc cao hơn khoản tối thiểu có thể đáp ứng điều kiện tối thiểu theo sản phẩm, nhưng vẫn còn dư nợ chịu lãi theo quy tắc. Nếu trả thấp hơn khoản tối thiểu, xử lý quá hạn theo hợp đồng/chính sách. Không áp dụng waterfall khoản vay trả góp cho thẻ nếu sản phẩm có quy tắc riêng.

### 5.5. Khoản vay nhiều tranche

Một khoản vay có thể gồm nhiều lần giải ngân, mỗi tranche có ngày giải ngân, lãi suất hoặc lịch trả riêng. Khoản thu thiếu cần được phân bổ theo lịch/hợp đồng. Nếu khoản thu được phân bổ vào tranche A, không tự giảm dư nợ tranche B. Báo cáo phải giữ mã tranche và kỳ gốc/lãi tương ứng.

## 6. Xác định ngày thanh toán và ngày giá trị

Ngày khách hàng tạo lệnh, ngày ngân hàng nhận tiền, ngày quyết toán, ngày ghi sổ và ngày giá trị có thể khác nhau. Khi thu một phần, các mốc này quyết định nghĩa vụ nào được xem là đã thanh toán đúng hạn và dư nợ nào được dùng tính lãi sau đó.

### 6.1. Tiền được nhận trước ngày đến hạn

Nếu khách hàng nộp tiền trước ngày đến hạn, ngân hàng xử lý theo chỉ thị và quy tắc sản phẩm. Tiền có thể được giữ chờ đến ngày đến hạn, trả trước gốc nếu được phép hoặc thanh toán nghĩa vụ đã đến hạn khác. Không tự phân bổ khoản trả trước vào gốc tương lai nếu hợp đồng yêu cầu chỉ thu vào ngày đến hạn.

### 6.2. Tiền nhận sau ngày đến hạn

Nếu tiền được nhận sau ngày đến hạn, phần nghĩa vụ chưa trả có thể đã quá hạn trong khoảng thời gian đó. DPD và lãi quá hạn được xác định theo quy tắc ngày và ngày giá trị. Việc khách hàng tạo lệnh trước ngày đến hạn nhưng tiền đến sau không tự động chứng minh đã trả đúng hạn; phải kiểm tra quy tắc kênh thanh toán và điều khoản.

### 6.3. Ngày nghỉ và giờ cắt

Nếu ngày đến hạn rơi vào ngày nghỉ, áp dụng business-day convention trong hợp đồng. Nếu lệnh được gửi sau giờ cắt, ngày giá trị có thể sang ngày làm việc tiếp theo. Phải dùng đúng mốc hiệu lực để xác định phần lãi, số ngày quá hạn và số tiền còn thiếu.

### 6.4. Thanh toán từ ngân hàng khác

Chuyển khoản liên ngân hàng có thể được gửi đi nhưng chưa quyết toán. Nếu ngân hàng cho vay chưa nhận được tiền, khoản nợ vẫn chưa được thanh toán trừ khi quy tắc thanh toán/điều khoản quy định khác. Khi nhận được tiền, liên kết mã tham chiếu giao dịch với khoản vay và phân bổ một lần.

## 7. Tác động đến dư nợ gốc, lãi và số dư tài khoản

Khoản thu nhỏ hơn nghĩa vụ đến hạn có thể làm thay đổi từng số dư khác nhau. Phải theo dõi số dư tài khoản nguồn, số tiền nhận, khoản chờ, dư nợ gốc, lãi phải thu và phí phải thu.

### 7.1. Chỉ thu lãi, không thu được gốc

Nếu waterfall phân bổ toàn bộ 15.000.000 đồng vào lãi và không còn tiền cho gốc, lãi phải thu giảm 15.000.000 đồng nhưng dư nợ gốc không đổi. Lịch gốc vẫn còn khoản đến hạn chưa thanh toán.

### 7.2. Thu một phần gốc

Nếu sau khi thanh toán phí và lãi còn 30.000.000 đồng được phân bổ vào gốc, dư nợ gốc giảm 30.000.000 đồng kể từ ngày giá trị theo quy tắc. Phần gốc đến hạn chưa được trả vẫn là nghĩa vụ còn thiếu; phần gốc chưa đến hạn tiếp tục nằm trong dư nợ và được tính lãi theo hợp đồng.

### 7.3. Lãi sau ngày trả một phần gốc

Giả sử dư nợ gốc trước thu là 500.000.000 đồng. Khoản thu được phân bổ 30.000.000 đồng vào gốc ngày giá trị 10/06. Dư nợ gốc dùng tính lãi từ ngày hiệu lực sau đó là 470.000.000 đồng. Lãi của thời gian trước ngày 10/06 vẫn tính trên dư nợ cũ; không hồi tố giảm lãi cho thời gian khách hàng đã sử dụng vốn.

### 7.4. Lãi chưa trả không tự động nhập gốc

Nếu khách hàng không đủ tiền trả lãi, khoản lãi còn thiếu tiếp tục được theo dõi là lãi phải thu/quá hạn theo quy tắc. Chỉ chuyển lãi vào gốc khi có cơ sở hợp đồng, pháp lý, quyết định cơ cấu và bút toán hợp lệ. Không cộng lãi chưa thu vào gốc để làm thay đổi lịch trả gốc nếu chưa được phép.

### 7.5. Hạn mức quay vòng

Nếu khoản vay là hạn mức quay vòng, phần gốc đã trả có thể khôi phục hạn mức khả dụng sau khi khoản thu được phân bổ và đáp ứng điều kiện. Phần tiền chỉ dùng trả lãi/phí không làm giảm dư nợ gốc và không khôi phục hạn mức theo nguyên tắc quay vòng gốc. Nếu facility hết hạn hoặc bị dừng, việc trả gốc không tự tạo quyền rút mới.

## 8. Trạng thái khoản thu và trạng thái nghĩa vụ

Trạng thái khoản thanh toán và trạng thái kỳ nợ phải được quản lý riêng. Một khoản thu có thể thành công ở tài khoản nguồn nhưng chưa phân bổ vào khoản vay; một kỳ nợ có thể partial dù khoản thanh toán đã settled.

| Đối tượng | Trạng thái | Ý nghĩa |
|---|---|---|
| Lệnh thanh toán | Initiated | Khách hàng vừa tạo yêu cầu, chưa xác nhận nhận tiền |
| Lệnh thanh toán | Pending | Đang xử lý/đang chờ quyết toán |
| Lệnh thanh toán | Unknown | Chưa rõ kết quả cuối; cần tra cứu mã gốc |
| Lệnh thanh toán | Settled/Received | Tiền đã được ngân hàng nhận theo xác nhận hợp lệ |
| Lệnh thanh toán | Rejected/Failed | Bị từ chối cuối cùng; không được coi là tiền đã thu |
| Lệnh thanh toán | Reversed/Refunded | Giao dịch đã bị đảo/hoàn theo tham chiếu giao dịch gốc |
| Phân bổ | Unapplied | Tiền đã nhận nhưng chưa gán vào nghĩa vụ |
| Phân bổ | Partially allocated | Một phần tiền đã được phân bổ, phần còn lại chờ xử lý |
| Phân bổ | Fully allocated | Toàn bộ tiền nhận đã được phân bổ hợp lệ |
| Kỳ nợ | Due | Đến hạn, chưa ghi nhận thanh toán đủ |
| Kỳ nợ | Partially paid | Đã phân bổ một phần, còn thiếu |
| Kỳ nợ | Paid | Đã phân bổ đủ nghĩa vụ kỳ |
| Kỳ nợ | Overdue | Đã quá hạn và còn nghĩa vụ chưa thanh toán |
| Kỳ nợ | Rescheduled | Được điều chỉnh theo quyết định cơ cấu có hiệu lực |

Không dùng trạng thái `Settled` của lệnh thanh toán để tự động đặt mọi kỳ nợ thành `Paid`. Phải kiểm tra dòng phân bổ và số tiền còn thiếu từng thành phần.

## 9. DPD, quá hạn và phân loại khoản vay khi trả thiếu

Khi khách hàng thanh toán một phần, phần nghĩa vụ còn thiếu có thể tiếp tục quá hạn. DPD thường dựa trên ngày đến hạn của khoản chưa trả và ngày báo cáo, nhưng cách tính chính xác, xử lý ngày nghỉ và phạm vi nghĩa vụ được tính phải theo chính sách/quy định áp dụng.

### 9.1. DPD không tự về 0 khi có khoản thu nhỏ

Ví dụ kỳ nợ đến hạn ngày 10/06 với tổng nghĩa vụ 100.000.000 đồng. Khách hàng trả 50.000.000 đồng ngày 15/06; theo waterfall, 50.000.000 đồng được phân bổ nhưng còn thiếu 50.000.000 đồng. Phần còn thiếu vẫn gắn với kỳ đến hạn 10/06. DPD không tự về 0 chỉ vì khách hàng đã thanh toán một phần.

### 9.2. Phần nào quá hạn?

Nếu khoản thu đã thanh toán đủ lãi/phí nhưng còn thiếu gốc, phần gốc còn thiếu có thể quá hạn. Nếu khoản thu chỉ thanh toán một phần lãi, phần lãi còn thiếu có thể quá hạn trong khi gốc chưa đến hạn. Nếu hợp đồng quy định một sự kiện vi phạm làm toàn bộ khoản vay đến hạn trước hạn, chỉ chuyển toàn bộ nghĩa vụ sau khi điều kiện đó được xác định và kích hoạt hợp lệ.

### 9.3. Nhiều kỳ quá hạn

Nếu có nhiều kỳ chưa trả đủ, mỗi kỳ cần giữ ngày đến hạn và số tiền còn thiếu. Báo cáo có thể hiển thị DPD của khoản quá hạn lâu nhất theo quy tắc phân loại, đồng thời vẫn phải giữ chi tiết DPD theo kỳ/thành phần để giải thích. Không thay toàn bộ ngày đến hạn của các kỳ cũ bằng ngày của khoản thu mới.

### 9.4. Phân bổ vào kỳ cũ ảnh hưởng kỳ hiện tại

Nếu chính sách ưu tiên kỳ cũ, một khoản thu có thể tất toán kỳ cũ nhưng để kỳ hiện tại chưa được thanh toán. Cần cập nhật đúng từng kỳ; không kết luận khách hàng đã trả kỳ hiện tại chỉ vì tổng tiền thu trong tháng bằng hoặc lớn hơn số tiền kỳ hiện tại.

### 9.5. Phân biệt trả thiếu với miễn/giảm nợ

Trả thiếu là khách hàng chưa thanh toán hết nghĩa vụ đến hạn. Miễn/giảm lãi, giảm phí, xóa nợ hoặc cơ cấu là quyết định nghiệp vụ riêng, phải có thẩm quyền và căn cứ. Không tự xóa phần thiếu để đưa kỳ nợ về paid. Nếu khoản thiếu được miễn/giảm hợp lệ, phải lưu quyết định và bút toán điều chỉnh tương ứng.

## 10. Tính lãi và phí khi khoản thu không đủ

Khi thu thiếu, lãi tiếp tục phát sinh trên dư nợ gốc thực tế và các khoản lãi quá hạn/chậm trả được tính theo hợp đồng/quy định. Cần phân biệt lãi trong hạn trên dư nợ gốc, lãi quá hạn trên phần gốc quá hạn, lãi chậm trả trên lãi chưa thanh toán (nếu được phép) và phí hợp lệ.

### 10.1. Không tính lãi trên phần gốc đã trả từ ngày giá trị

Nếu 30.000.000 đồng được phân bổ vào gốc ngày 10/06, dư nợ tính lãi giảm từ ngày giá trị theo hợp đồng. Nếu tiền mới được nhận nhưng còn chờ phân bổ, cách ghi nhận lãi đến khi xác định ngày giá trị phải theo quy tắc sản phẩm; không tự chọn ngày khách hàng tạo lệnh.

### 10.2. Phần gốc quá hạn

Nếu một phần gốc đến hạn nhưng chưa được thanh toán, xác định số gốc quá hạn sau phân bổ. Lãi quá hạn được tính trên số tiền và khoảng thời gian theo quy định/hợp đồng. Không tính lãi quá hạn trên toàn bộ dư nợ nếu chỉ một phần gốc đến hạn và phần còn lại chưa đến hạn, trừ trường hợp có căn cứ đến hạn trước hạn.

### 10.3. Lãi trên lãi chưa thanh toán

Không mặc định tính lãi chậm trả trên mọi khoản lãi chưa trả. Cần kiểm tra điều khoản, loại sản phẩm và quy định pháp luật. Nếu được phép, xác định cơ sở tính, thời gian, mức lãi và giới hạn áp dụng; nếu không, theo dõi lãi chưa trả riêng mà không tự nhập gốc.

### 10.4. Phí trả thiếu và phí phạt

Phí chỉ được ghi nhận khi có điều khoản/căn cứ. Không tạo phí mới chỉ vì khoản thanh toán nhỏ hơn nghĩa vụ nếu sản phẩm không quy định. Phân biệt phí thu nợ, phí trả chậm, phí quản lý và lãi quá hạn; tránh thu trùng cùng một hậu quả vi phạm dưới nhiều tên gọi không có căn cứ.

## 11. Bút toán khi thu một phần

Bút toán phải phản ánh số tiền thực nhận và phần được phân bổ vào từng khoản phải thu. Cấu trúc tài khoản thực tế tùy chuẩn mực và chính sách ngân hàng; các ví dụ dưới đây minh họa nguyên tắc cân đối.

### 11.1. Thu một phần vào phí, lãi và gốc

Theo ví dụ ở mục 3, ngân hàng nhận 50.000.000 đồng và phân bổ 5.000.000 đồng phí, 15.000.000 đồng lãi, 30.000.000 đồng gốc. Bút toán minh họa:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán/tiền thu/clearing | 50.000.000 |  |
| Phải thu phí |  | 5.000.000 |
| Lãi phải thu cho vay |  | 15.000.000 |
| Cho vay khách hàng - dư nợ gốc |  | 30.000.000 |
| **Tổng** | **50.000.000** | **50.000.000** |

Sau bút toán, dư nợ gốc giảm 30.000.000 đồng; lãi phải thu giảm 15.000.000 đồng; phí phải thu giảm 5.000.000 đồng. Kỳ nợ vẫn còn thiếu 50.000.000 đồng gốc.

### 11.2. Tiền nhận nhưng chưa phân bổ

Nếu ngân hàng nhận 50.000.000 đồng nhưng chưa xác định được khoản vay hoặc thứ tự phân bổ, bút toán minh họa:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi/tiền thu/clearing | 50.000.000 |  |
| Tiền thu chờ phân bổ (unapplied collection) |  | 50.000.000 |
| **Tổng** | **50.000.000** | **50.000.000** |

Khi xác định phân bổ, giảm khoản chờ và ghi giảm các khoản phải thu tương ứng. Không vừa ghi Có tiền thu chờ vừa ghi Có dư nợ/lãi lần thứ hai cho cùng một khoản tiền.

### 11.3. Thu chỉ lãi, không giảm gốc

Nếu 10.000.000 đồng được phân bổ toàn bộ vào lãi phải thu:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán/tiền thu | 10.000.000 |  |
| Lãi phải thu cho vay |  | 10.000.000 |
| **Tổng** | **10.000.000** | **10.000.000** |

Dư nợ gốc không đổi. Nếu lãi đến hạn còn thiếu, kỳ lãi vẫn partial/overdue theo quy tắc.

### 11.4. Thu gốc một phần

Nếu 20.000.000 đồng được phân bổ toàn bộ vào gốc:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán/tiền thu | 20.000.000 |  |
| Cho vay khách hàng - dư nợ gốc |  | 20.000.000 |
| **Tổng** | **20.000.000** | **20.000.000** |

Dư nợ gốc giảm 20.000.000 đồng. Phần gốc đến hạn còn thiếu vẫn được theo dõi riêng.

### 11.5. Đảo/hoàn khoản thu đã phân bổ

Nếu khoản thu bị hoàn hoặc giao dịch bị đảo sau khi đã phân bổ, ngân hàng phải tham chiếu payment ID gốc và đảo đúng các thành phần đã phân bổ. Nếu ban đầu thu 5 triệu phí, 15 triệu lãi, 30 triệu gốc rồi toàn bộ khoản thu bị hoàn, các khoản phải thu tương ứng được khôi phục theo bút toán đảo hợp lệ; dư nợ gốc tăng lại 30 triệu. Không tạo một khoản thu mới âm không có liên kết hoặc xóa giao dịch gốc.

## 12. Retry, idempotency và hai khoản thanh toán độc lập

Một khoản thu một phần có thể được khách hàng gửi lại do timeout. Ngân hàng phải phân biệt một lệnh thanh toán bị gửi lại với hai lệnh hợp lệ riêng biệt, kể cả khi hai lệnh có cùng số tiền, cùng tài khoản nguồn và cùng khoản vay.

| Tình huống | Dấu hiệu | Xử lý đúng |
|---|---|---|
| Retry cùng payment | Cùng payment ID/khóa idempotency, cùng nội dung và chỉ thị | Tra cứu lệnh gốc, trả trạng thái cũ; không ghi Nợ/phân bổ lần hai |
| Hai khoản thanh toán độc lập | Hai payment ID và hai chỉ thị riêng của khách hàng | Xử lý riêng; mỗi khoản có một lần ghi Nợ và phân bổ theo quy tắc |
| Cùng payment ID nhưng đổi số tiền | Khóa cũ, payload khác | Từ chối xung đột hoặc yêu cầu tạo lệnh mới; không ghi đè lệnh gốc |
| Tiền đã ghi Nợ nhưng chưa phân bổ | Có debit/settlement, loan ledger chưa cập nhật | Đối soát và phân bổ từ khoản thu đã nhận; không ghi Nợ tài khoản lần hai |
| Một payment trả nhiều kỳ | Một payment ID, nhiều dòng allocation | Một lần ghi Nợ, nhiều dòng phân bổ liên kết cùng giao dịch |
| Hai payment cùng lúc | Hai mã lệnh riêng, tổng tiền có thể vượt số dư | Kiểm tra số dư khả dụng lũy kế; chấp nhận/từ chối từng lệnh theo chính sách |

### 12.1. Ví dụ retry cùng lệnh 50 triệu

Khách hàng có nghĩa vụ đến hạn 100.000.000 đồng. Khách hàng gửi lệnh `PAY-7001` trả 50.000.000 đồng. Ngân hàng đã ghi Nợ tài khoản nguồn và phân bổ 50.000.000 đồng theo waterfall, nhưng ứng dụng không nhận được phản hồi nên khách hàng gửi lại cùng `PAY-7001`.

Ngân hàng phải trả trạng thái của lệnh gốc. Tổng tiền đã thu vẫn là 50.000.000 đồng; phần nghĩa vụ còn thiếu vẫn là 50.000.000 đồng. Không được ghi Nợ thêm 50.000.000 đồng và làm giảm nghĩa vụ còn thiếu về 0 do retry.

### 12.2. Ví dụ hai khoản thu độc lập, mỗi khoản 50 triệu

Khách hàng có nghĩa vụ đến hạn 100.000.000 đồng và gửi hai chỉ thị riêng `PAY-7001` và `PAY-7002`, mỗi khoản 50.000.000 đồng. Cả hai được khách hàng xác nhận, có mã giao dịch riêng và tài khoản nguồn đủ tiền. Ngân hàng xử lý từng khoản theo thứ tự nhận/ưu tiên đã quy định. Tổng tiền thu là 100.000.000 đồng; nghĩa vụ có thể được thanh toán đủ nếu waterfall phân bổ đúng và không có khoản khác đến hạn.

Không gộp hai khoản thu này thành một retry chỉ vì số tiền, tài khoản nguồn và khoản vay giống nhau. Cũng không xem một lệnh `PAY-7001` gửi lại là khoản thu độc lập thứ hai.

### 12.3. Hai lệnh độc lập cùng lúc nhưng số dư không đủ

Nếu hai lệnh độc lập mỗi lệnh 50.000.000 đồng cùng được gửi từ tài khoản chỉ có số dư khả dụng 70.000.000 đồng, ngân hàng không được để cả hai cùng kiểm tra số dư cũ 70.000.000 đồng rồi cùng ghi Nợ tổng 100.000.000 đồng. Phải kiểm tra/giữ chỗ lũy kế; chấp nhận theo quy tắc ưu tiên hoặc từ chối lệnh vượt. Hai lệnh vẫn là hai ý định riêng dù chỉ một lệnh có thể được thực hiện.

### 12.4. Giao dịch `UNKNOWN`

Nếu lệnh trả nợ đã gửi sang clearing nhưng chưa có phản hồi cuối, giữ trạng thái `UNKNOWN` và tra cứu bằng mã gốc. Không gửi một payment ID mới để “thử lại” khi chưa biết tiền đã đi hay chưa. Nếu tiền đã đến, hoàn tất phân bổ; nếu lệnh bị từ chối cuối cùng và tiền chưa bị ghi Nợ/đã được hoàn, giải phóng khoản giữ theo quy tắc. Nếu có ghi Nợ nhưng phân bổ chưa hoàn tất, tiếp tục đối soát cùng giao dịch gốc.

## 13. Nhiều đồng tiền và quy đổi khoản thu

Khoản vay có thể được định danh bằng VND nhưng khách hàng thanh toán từ tài khoản ngoại tệ hoặc qua kênh quy đổi. Cần xác định đồng tiền nghĩa vụ, đồng tiền nhận, tỷ giá, phí chuyển đổi, ngày giá trị và số tiền quy đổi thực tế.

Ví dụ nghĩa vụ đến hạn là 1.000 USD, khách hàng trả bằng VND. Ngân hàng phải dùng tỷ giá áp dụng theo hợp đồng/kênh tại ngày giá trị. Nếu số tiền quy đổi chỉ tương đương 700 USD, phần còn thiếu là 300 USD (cộng các khoản phí/lãi nếu có). Không coi khoản VND đã nhận bằng 1.000 USD chỉ vì khách hàng nhập số tiền theo tỷ giá tham khảo.

Nếu có phí chuyển đổi bị khấu trừ trước khi tiền vào tài khoản thu nợ, phải phân biệt số tiền khách hàng gửi, số tiền ngân hàng nhận và số tiền thực tế được phân bổ. Lưu cả số tiền/đồng tiền gốc và số tiền/đồng tiền hạch toán.

## 14. Trả thiếu sau khi cơ cấu hoặc thay đổi lịch

Khi khoản vay được cơ cấu, lịch mới chỉ có hiệu lực từ ngày được phê duyệt/ghi trong quyết định. Các khoản đến hạn trước ngày hiệu lực được xử lý theo lịch cũ hoặc theo điều khoản chuyển tiếp. Không tự áp dụng lịch mới hồi tố để xóa phần quá hạn trước đó.

### 14.1. Chỉ cơ cấu gốc, không cơ cấu lãi

Nếu quyết định dời gốc nhưng lãi vẫn trả hằng tháng, khoản thu thiếu được phân bổ vào lãi đến hạn theo lịch còn hiệu lực và gốc theo lịch mới. Không dời lãi chỉ vì gốc đã được cơ cấu.

### 14.2. Cơ cấu cả gốc và lãi

Nếu cả hai lịch được điều chỉnh, cần lưu lịch cũ, lịch mới, ngày hiệu lực, khoản đã quá hạn được xử lý thế nào và lãi trong thời gian cơ cấu. Phần đã được miễn/giảm hoặc vốn hóa phải có quyết định riêng. Số tiền còn thiếu được tính theo lịch mới sau ngày hiệu lực.

### 14.3. Khoản thu đến trong khi đang chờ phê duyệt cơ cấu

Yêu cầu cơ cấu đang chờ không làm thay đổi ngày đến hạn. Khoản tiền nhận trong thời gian đó được phân bổ theo lịch đang có hiệu lực, trừ khi có chỉ thị/tạm dừng hợp lệ. Không đặt kỳ nợ sang trạng thái deferred chỉ vì khách hàng đã nộp đơn xin cơ cấu.

## 15. Quyền thu nợ và ngoại lệ

Ngân hàng chỉ phân bổ tiền vào nghĩa vụ mà mình có quyền thu. Quyền trích nợ tự động, bù trừ giữa tài khoản, thu nợ chéo hoặc thu từ tài khoản đồng sở hữu phải được xác định theo hợp đồng và quy định áp dụng.

### 15.1. Thu từ tài khoản chỉ định

Nếu khách hàng đã ủy quyền trích nợ từ tài khoản thanh toán cụ thể, ngân hàng kiểm tra số dư khả dụng, khoản giữ, hạn chế tài khoản và thời điểm thu. Nếu số dư không đủ, chỉ trích phần có thể thực hiện theo thỏa thuận; phần còn thiếu tiếp tục theo dõi.

### 15.2. Thu từ tài khoản khác

Không mặc định ngân hàng có quyền lấy tiền từ mọi tài khoản cùng CIF. Cần kiểm tra chủ tài khoản, đồng chủ tài khoản, quyền bù trừ, phạm vi ủy quyền và các khoản tiền được bảo vệ/hạn chế. Nếu không có căn cứ, không tự chuyển tiền để bù nghĩa vụ.

### 15.3. Tiền bị phong tỏa hoặc có chỉ định

Tiền bị phong tỏa, tiền thuộc diện thi hành án, tiền có nguồn gốc đặc thù hoặc khoản tiền có chỉ định sử dụng có thể không được dùng để thu nợ. Kiểm tra tình trạng pháp lý và quyền sử dụng trước khi phân bổ. Số dư bị giữ không phải tiền đã thu.

### 15.4. Khách hàng khiếu nại phân bổ

Khi khách hàng cho rằng khoản thu đã bị phân bổ sai, ngân hàng phải tra cứu payment ID, hợp đồng, waterfall, ngày giá trị và từng dòng phân bổ. Nếu phát hiện sai, điều chỉnh bằng bút toán có tham chiếu, tính lại dư nợ/lãi/DPD và thông báo kết quả. Không sửa trực tiếp số dư mà không lưu giao dịch gốc và lý do.

### 15.5. Miễn/giảm một phần nghĩa vụ

Miễn/giảm lãi, phí hoặc gốc phải có quyết định đúng thẩm quyền, phạm vi, ngày hiệu lực và điều kiện. Sau khi quyết định có hiệu lực, cập nhật nghĩa vụ phải thu và lịch liên quan bằng bút toán/điều chỉnh phù hợp. Không dùng phân bổ khoản thu để che giấu khoản được miễn/giảm.

## 16. Đối soát và xử lý sai lệch

Đối soát phải chứng minh tiền đã nhận được phân bổ đúng vào khoản vay, kỳ và thành phần; số còn thiếu khớp lịch; dư nợ gốc/lãi khớp sổ khoản vay và sổ cái.

| Nguồn | Trường cần đối chiếu |
|---|---|
| Hợp đồng/kế hoạch trả nợ | Nghĩa vụ đến hạn, ngày đến hạn, thứ tự phân bổ, quyền thu và điều kiện trả trước |
| Lịch gốc | Kỳ, gốc đến hạn, đã trả, còn thiếu, ngày giá trị và trạng thái |
| Lịch lãi | Lãi phát sinh, đến hạn, đã trả, còn thiếu, mức lãi và số ngày |
| Bảng phí | Loại phí, căn cứ, ngày phát sinh, ngày đến hạn, miễn/giảm và số đã thu |
| Tài khoản nguồn | Số tiền ghi Nợ, ngày giờ, số dư trước/sau, mã giao dịch và trạng thái |
| Clearing/ngân hàng nhận | Mã tham chiếu, số tiền, đồng tiền, ngày quyết toán và kết quả cuối |
| Sổ thu nợ/phân bổ | Payment ID, allocation ID, kỳ, thành phần, số tiền và người/quy tắc phân bổ |
| Sổ khoản vay | Dư nợ gốc, lãi phải thu, phí phải thu, khoản quá hạn và điều chỉnh |
| Sổ cái | Bút toán Nợ/Có, tài khoản chờ, hoàn tiền và bút toán đảo |
| Nhật ký | Retry, idempotency key, `UNKNOWN`, từ chối, thay đổi waterfall và người xử lý |

### 16.1. Đối chiếu số tiền nhận và phân bổ

\[
Received = Allocated_{principal} + Allocated_{interest} + Allocated_{fees} + Unapplied
\]

Nếu có hoàn tiền/đảo giao dịch, phải phản ánh riêng theo dấu và tham chiếu giao dịch gốc. Tổng phân bổ không được vượt số tiền đã nhận hợp lệ sau các khoản hoàn/điều chỉnh.

### 16.2. Đối chiếu dư nợ gốc

\[
ClosingPrincipal = OpeningPrincipal + Disbursements - PrincipalAllocated + PrincipalAdjustments
\]

`PrincipalAllocated` chỉ gồm phần thu đã phân bổ vào gốc. Không trừ tổng số tiền nhận nếu một phần được phân bổ vào lãi/phí hoặc còn chờ phân bổ.

### 16.3. Đối chiếu nghĩa vụ còn thiếu

Với mỗi kỳ và thành phần, đối chiếu số đến hạn, số đã phân bổ, số miễn/giảm hợp lệ và số còn thiếu. Nếu kỳ được cơ cấu, dùng lịch có hiệu lực tại ngày báo cáo và vẫn giữ liên kết với kỳ gốc. Không đóng kỳ chỉ vì tổng tiền nhận bằng tổng nghĩa vụ nếu phân bổ bị gắn sai kỳ.

### 16.4. Đối soát cuối ngày

Cuối ngày, lập danh sách khoản thu một phần, kỳ nợ còn thiếu, khoản tiền chưa phân bổ, giao dịch `UNKNOWN`, payment bị retry, bút toán đảo/hoàn, sai lệch giữa tài khoản nguồn và sổ khoản vay. Mỗi ngoại lệ cần có mã khách hàng, mã khoản vay, payment ID, kỳ, thành phần, số tiền nhận, số đã phân bổ, số còn thiếu, ngày đến hạn, DPD, trạng thái và người phụ trách.

## 17. Tải cao, độ trễ và tính đúng số dư

Trong thời điểm nhiều khoản vay đến hạn, ngân hàng có thể nhận đồng thời nhiều khoản thanh toán một phần từ cùng khách hàng hoặc nhiều khách hàng. Nhiều kênh có thể gửi lại lệnh khi timeout; cùng một tài khoản có thể có hai lệnh độc lập; cùng một khoản vay có thể được thanh toán từ nhiều nguồn. Ngân hàng phải giữ đúng số dư tài khoản, dư nợ, số tiền đã phân bổ và số còn thiếu trong khi đáp ứng thời gian xử lý.

### 17.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian nhận lệnh và xác minh tài khoản nguồn.
- Thời gian ghi nhận tiền vào/clearing và xác nhận trạng thái settled.
- Thời gian tra cứu khoản vay, kỳ gốc/lãi và waterfall có hiệu lực.
- Thời gian phân bổ khoản thu vào từng thành phần.
- Thời gian cập nhật dư nợ gốc, lãi phải thu, phí và trạng thái kỳ.
- Thời gian cập nhật số tiền còn thiếu, DPD và thông báo khách hàng.
- Thời gian xử lý retry và truy vấn trạng thái `UNKNOWN`.
- Thời gian đối soát khoản thu chưa phân bổ, hoàn tiền và bút toán đảo.

Chỉ tiêu p95/p99 cần xác định theo kênh, khối lượng ngày đến hạn, số lượng dòng phân bổ và loại sản phẩm. Phản hồi “đã nhận lệnh” khác “đã nhận tiền”; “đã nhận tiền” khác “đã phân bổ”; “đã phân bổ một phần” khác “đã thanh toán đủ nghĩa vụ”.

### 17.2. Tính đúng khi nhiều khoản thu đồng thời

- Một payment ID chỉ được ghi nhận tiền một lần.
- Một payment có thể có nhiều allocation lines, nhưng tổng phân bổ không vượt số tiền nhận.
- Hai payment ID độc lập được xử lý riêng, không gộp theo số tiền giống nhau.
- Hai lệnh cùng tài khoản nguồn phải kiểm tra số dư khả dụng lũy kế, không cùng sử dụng số dư cũ.
- Các khoản thu đồng thời cùng một khoản vay phải cập nhật dư nợ và số còn thiếu theo thứ tự xác định.
- Không phân bổ cùng một khoản tiền vào hai kỳ hoặc hai khoản vay.
- Tiền `UNKNOWN` không được tính đã thu hoặc gửi lại bằng mã mới trước khi tra cứu lệnh gốc.
- Tiền chờ phân bổ không làm giảm dư nợ cho đến khi được gán hợp lệ.
- Bút toán đảo/hoàn phải tham chiếu và khôi phục đúng các thành phần đã phân bổ.
- Lãi tính trên dư nợ thực tế sau khi khoản gốc được phân bổ và có ngày giá trị hợp lệ.
- Cập nhật DPD dựa trên phần nghĩa vụ còn thiếu, không tự reset khi có khoản thu nhỏ.

### 17.3. Đối soát giao dịch chưa rõ kết quả

Nếu tài khoản khách hàng đã ghi Nợ nhưng sổ khoản vay chưa cập nhật, tra cứu payment ID, clearing và tài khoản thu. Nếu tiền đã nhận, hoàn tất phân bổ từ giao dịch gốc. Nếu tiền chưa đến, giữ `UNKNOWN` và liên hệ kênh thanh toán theo mã tham chiếu. Nếu giao dịch bị từ chối cuối cùng hoặc đã hoàn tiền, đảo khoản giữ và cập nhật nghĩa vụ còn thiếu. Không tạo payment mới để thử lại khi kết quả giao dịch gốc chưa rõ.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Nghĩa vụ đến hạn gồm 80 triệu gốc, 15 triệu lãi, 5 triệu phí | Tổng nghĩa vụ là 100 triệu; lưu riêng từng thành phần |
| AC-02 | Khách hàng trả 50 triệu, thứ tự phí-lãi-gốc | Phân bổ 5 triệu phí, 15 triệu lãi, 30 triệu gốc; còn thiếu 50 triệu gốc |
| AC-03 | Dư nợ gốc trước thu là 500 triệu, phân bổ 30 triệu vào gốc | Dư nợ gốc còn 470 triệu; không giảm theo toàn bộ 50 triệu tiền thu |
| AC-04 | Khách hàng trả 10 triệu, phí đến hạn 5 triệu và lãi 15 triệu được ưu tiên sau phí | Phân bổ 5 triệu phí, 5 triệu lãi; lãi còn thiếu 10 triệu; gốc không đổi |
| AC-05 | Cùng nghĩa vụ AC-01 nhưng chính sách cho phép pro-rata | Phân bổ 50% từng thành phần: 40 triệu gốc, 7,5 triệu lãi, 2,5 triệu phí |
| AC-06 | Khoản thu đã nhận nhưng chưa xác định được khoản vay | Ghi nhận tiền chờ phân bổ; không giảm dư nợ gốc/lãi |
| AC-07 | Lệnh thanh toán đang `PENDING` | Không coi là tiền đã thu và không đánh dấu kỳ paid |
| AC-08 | Lệnh thanh toán `UNKNOWN` | Tra cứu cùng mã gốc; không tạo payment ID mới để thử lại |
| AC-09 | Hai kỳ quá hạn 23 triệu và 34 triệu, khách hàng trả 30 triệu, ưu tiên kỳ cũ và lãi trước gốc | Kỳ cũ được trả 23 triệu; 7 triệu còn lại trả lãi kỳ mới 4 triệu và 3 triệu gốc; kỳ mới còn thiếu 27 triệu gốc |
| AC-10 | Chính sách ưu tiên kỳ hiện tại thay vì kỳ cũ | Phân bổ đúng theo chính sách; kỳ cũ vẫn giữ số thiếu/DPD nếu chưa được thanh toán |
| AC-11 | Khách hàng có hai khoản vay cùng CIF nhưng chỉ định trả khoản A | Chỉ phân bổ vào khoản A trừ khi có quyền thu chéo hợp lệ |
| AC-12 | Khoản vay trả lãi tháng, gốc quý; tiền thu chỉ đủ lãi | Kỳ lãi paid nếu đủ; gốc đến hạn vẫn còn thiếu và dư nợ gốc không giảm |
| AC-13 | Khoản vay bullet, gốc chưa đến hạn, khách hàng trả thiếu lãi | Theo dõi lãi còn thiếu; không tự chuyển toàn bộ gốc thành quá hạn nếu chưa có căn cứ |
| AC-14 | Thấu chi nhận tiền vào thấp hơn dư nợ và lãi | Phân bổ theo quyền thu và waterfall; dư nợ giảm đúng phần gốc được phân bổ |
| AC-15 | Hạn mức thấu chi đã hết hạn, khách hàng trả một phần gốc | Giảm dư nợ; không khôi phục quyền sử dụng facility đã hết hạn |
| AC-16 | Thẻ tín dụng trả bằng khoản tối thiểu nhưng thấp hơn dư nợ sao kê | Áp dụng trạng thái/chi phí theo điều kiện sản phẩm; phần dư nợ còn lại tiếp tục được theo dõi và tính lãi theo quy tắc |
| AC-17 | Khoản vay nhiều tranche, khoản thu được gán vào tranche A | Chỉ giảm nghĩa vụ tranche A; không giảm tranche B nếu không có quy tắc phân bổ |
| AC-18 | Khoản thu bằng VND cho nghĩa vụ USD | Quy đổi theo tỷ giá/ngày giá trị quy định; lưu số tiền gốc, số tiền quy đổi và số còn thiếu USD |
| AC-19 | Tiền nhận sau ngày đến hạn | Tính trạng thái/DPD theo ngày giá trị và quy tắc kênh; không tự coi đã trả đúng hạn từ thời điểm tạo lệnh |
| AC-20 | Ngày đến hạn rơi vào ngày nghỉ | Áp dụng business-day convention; tính ngày quá hạn theo lịch đã điều chỉnh |
| AC-21 | Khách hàng trả một phần vào gốc ngày giá trị 10/06 | Giảm dư nợ tính lãi từ ngày giá trị theo hợp đồng; không hồi tố giảm lãi trước ngày đó |
| AC-22 | Lãi chưa trả và chưa có quyết định vốn hóa | Theo dõi lãi phải thu/quá hạn riêng; không tự cộng vào dư nợ gốc |
| AC-23 | Kỳ đến hạn 100 triệu, trả 50 triệu ngày 15/06 cho kỳ đến hạn 10/06 | Còn thiếu 50 triệu gắn với kỳ cũ; DPD không tự về 0 chỉ vì có khoản thu một phần |
| AC-24 | Kỳ lãi đã trả đủ nhưng kỳ gốc còn thiếu | Kỳ lãi paid; kỳ gốc partial/overdue theo ngày đến hạn; không gắn một trạng thái paid chung |
| AC-25 | Kỳ gốc đã trả đủ nhưng lãi còn thiếu | Kỳ gốc paid; kỳ lãi tiếp tục due/overdue theo quy tắc |
| AC-26 | Hai payment ID độc lập, mỗi lệnh 50 triệu cùng trả một khoản vay | Ghi nhận hai khoản thu riêng; tổng 100 triệu nếu cả hai settled và phân bổ hợp lệ |
| AC-27 | Cùng payment ID 50 triệu được gửi lại sau timeout | Trả trạng thái giao dịch gốc; chỉ một lần ghi Nợ và một lần phân bổ 50 triệu |
| AC-28 | Cùng payment ID nhưng payload đổi số tiền | Từ chối xung đột/đề nghị lệnh mới; không ghi đè hoặc phân bổ lần hai |
| AC-29 | Một payment 100 triệu thanh toán nhiều kỳ/thành phần | Một lần ghi Nợ, nhiều allocation lines; tổng phân bổ không vượt tiền nhận |
| AC-30 | Hai payment độc lập cùng lúc, tài khoản có 70 triệu, mỗi lệnh 50 triệu | Kiểm tra/giữ chỗ lũy kế; không ghi Nợ tổng 100 triệu vượt số dư |
| AC-31 | Tiền đã ghi Nợ tài khoản nhưng sổ khoản vay chưa cập nhật | Đối soát payment gốc và hoàn tất phân bổ; không ghi Nợ khách hàng lần hai |
| AC-32 | Khoản thu đã phân bổ bị hoàn toàn bộ | Đảo đúng phí/lãi/gốc theo payment gốc; khôi phục nghĩa vụ và dư nợ tương ứng |
| AC-33 | Phí trong waterfall chưa có căn cứ hoặc đã được miễn | Không thu/phân bổ khoản phí đó; cập nhật quyết định miễn/giảm theo thẩm quyền |
| AC-34 | Khách hàng yêu cầu cơ cấu nhưng chưa được phê duyệt | Tiếp tục áp dụng lịch đang hiệu lực; không tự dời ngày đến hạn |
| AC-35 | Quyết định cơ cấu chỉ thay lịch gốc, giữ lịch lãi | Chỉ cập nhật lịch gốc; lịch lãi giữ nguyên nếu quyết định không thay đổi |
| AC-36 | Khoản thu một phần sau cơ cấu | Phân bổ theo lịch và waterfall có hiệu lực tại ngày thanh toán; giữ lịch cũ để truy vết |
| AC-37 | Khách hàng khiếu nại phân bổ | Tra cứu payment ID, waterfall, ngày giá trị và allocation lines; điều chỉnh có tham chiếu nếu sai |
| AC-38 | Tiền tài khoản nguồn bị phong tỏa hoặc có chỉ định | Kiểm tra quyền sử dụng/bù trừ trước khi thu; số dư bị giữ không phải tiền đã thu |
| AC-39 | Đối soát phát hiện tổng allocation vượt tiền nhận | Mở ngoại lệ, kiểm tra retry/duplicate và điều chỉnh bằng tham chiếu; không sửa số dư trực tiếp |
| AC-40 | Đối soát phát hiện tiền đã nhận nhưng vẫn nằm unapplied | Kiểm tra mã khoản vay/chỉ thị; phân bổ hoặc hoàn trả theo quy trình và tuổi ngoại lệ |
| AC-41 | Tải cao có nhiều khoản thu đồng thời cùng một khoản vay | Cập nhật dư nợ, kỳ và số còn thiếu nhất quán; không phân bổ trùng; p95/p99 theo mục tiêu |
| AC-42 | Cuối ngày còn payment `UNKNOWN` | Báo mã gốc, số tiền, tài khoản, clearing, tuổi ngoại lệ và người phụ trách; không retry bằng mã mới |
| AC-43 | Đóng kỳ đối soát khoản thu một phần | Số tiền nhận = tổng phân bổ + tiền chờ; dư nợ và nghĩa vụ còn thiếu khớp sổ khoản vay/sổ cái |

### Checklist dữ liệu cần có để xử lý khoản thu nhỏ hơn nghĩa vụ

- Mã khách hàng/CIF, mã khoản vay/facility, tranche và đồng tiền nghĩa vụ.
- Hợp đồng, lịch trả nợ có hiệu lực, ngày đến hạn và các quyết định cơ cấu/miễn giảm.
- Số gốc đến hạn, lãi trong hạn, lãi quá hạn, phí và nghĩa vụ khác có căn cứ.
- Waterfall phân bổ giữa kỳ, giữa khoản vay và giữa thành phần gốc/lãi/phí.
- Payment ID, idempotency key, mã tham chiếu clearing, tài khoản nguồn và người chỉ thị.
- Số tiền khách hàng gửi, số tiền ngân hàng nhận, đồng tiền, tỷ giá, ngày giờ và ngày giá trị.
- Trạng thái payment: initiated, pending, unknown, settled, rejected, reversed/refunded.
- Chi tiết allocation ID, số tiền phân bổ cho từng kỳ/thành phần và số tiền chờ phân bổ.
- Dư nợ gốc trước/sau, lãi phải thu, phí phải thu, số còn thiếu và trạng thái từng kỳ.
- DPD, ngày đến hạn gốc/lãi và quy tắc ngày nghỉ/cutoff.
- Bút toán Nợ/Có, tài khoản thu, tài khoản chờ, bút toán đảo/hoàn và tham chiếu giao dịch gốc.
- Quyền trích nợ/bù trừ, tài khoản được chỉ định và các hạn chế/phong tỏa.
- Người/đơn vị phê duyệt waterfall, ngoại lệ, miễn giảm và điều chỉnh.
- Nhật ký retry, đối soát `UNKNOWN`, thông báo khách hàng và người xử lý.

Khi các dữ liệu này được liên kết đầy đủ, ngân hàng có thể giải thích khoản thu đã thanh toán phần nào, còn thiếu phần nào, dư nợ gốc thay đổi bao nhiêu và DPD được xác định từ kỳ nào. Một lần gửi lại cùng payment ID chỉ có một tác động tài chính; hai khoản thanh toán độc lập được ghi nhận riêng, kể cả khi cùng số tiền và cùng trả cho một khoản vay.
