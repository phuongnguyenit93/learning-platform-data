# Thanh toán một phần ảnh hưởng đến tình trạng quá hạn

Thanh toán một phần xảy ra khi ngân hàng nhận được số tiền thấp hơn tổng nghĩa vụ khách hàng phải trả tại thời điểm đến hạn hoặc thấp hơn số tiền còn phải thu. Khoản tiền đã nhận làm giảm nghĩa vụ theo đúng thứ tự phân bổ, nhưng không phải lúc nào cũng đưa khoản vay trở lại trạng thái trong hạn. Nếu sau phân bổ vẫn còn một thành phần đến hạn chưa được thanh toán, khoản vay hoặc nghĩa vụ đó vẫn có thể ở trạng thái quá hạn.

Khi xử lý, ngân hàng phải tách ba con số: **tiền đã nhận**, **tiền đã phân bổ vào từng nghĩa vụ** và **số tiền còn quá hạn**. Tiền đã vào tài khoản thanh toán nhưng chưa xác định được khoản vay/kỳ trả nợ có thể đang treo chờ phân bổ; số tiền đó không tự động làm giảm nợ quá hạn cho đến khi được hạch toán đúng theo quy tắc ngày giá trị và phân bổ. Một khoản thanh toán bị gửi lại do timeout chỉ được ghi nhận một lần; hai khoản thanh toán riêng có chỉ thị độc lập phải được ghi nhận cả hai.

Tác động của thanh toán một phần phụ thuộc hợp đồng, thứ tự phân bổ, ngày giá trị, loại nghĩa vụ và quy tắc xác định số ngày quá hạn. Không có một thứ tự phân bổ hoặc ngưỡng phân loại áp dụng giống nhau cho mọi sản phẩm. Ngân hàng phải dùng điều khoản và chính sách có hiệu lực cho khoản vay cụ thể, lưu dấu vết từng phần tiền và tính lại tình trạng quá hạn sau mỗi sự kiện.

## 1. Nghĩa vụ đến hạn gồm những thành phần nào?

Một kỳ trả nợ có thể gồm gốc, lãi và các khoản phải thu khác. Các thành phần phải được quản lý riêng vì cách phân bổ tiền và tác động đến dư nợ khác nhau.

| Thành phần | Ý nghĩa | Tác động khi được thanh toán |
|---|---|---|
| Gốc đến hạn | Phần dư nợ gốc phải trả trong kỳ | Giảm dư nợ gốc; có thể giảm dư nợ quá hạn |
| Lãi trong hạn | Lãi phát sinh đến ngày đến hạn theo hợp đồng | Giảm lãi phải thu; không giảm gốc |
| Lãi quá hạn/chậm trả | Lãi phát sinh trên phần nghĩa vụ quá hạn theo điều khoản | Giảm khoản lãi quá hạn phải thu; không tự giảm gốc |
| Phí đến hạn | Phí quản lý, phí dịch vụ hoặc phí khác có căn cứ | Giảm khoản phí phải thu; không tự giảm gốc |
| Phạt/chi phí khác | Khoản phải thu chỉ khi có căn cứ hợp đồng và quy định áp dụng | Phân bổ theo thứ tự hợp lệ; không tự gộp vào gốc |
| Khoản phải thu khác | Nghĩa vụ khác đã được xác định và đến hạn | Giảm đúng tài khoản/nghĩa vụ tương ứng |

Một lịch trả nợ cần có mã khoản vay, mã khế ước, kỳ trả, ngày đến hạn, số gốc, lãi, phí, tổng nghĩa vụ, trạng thái từng thành phần và số đã thu. Nếu chỉ lưu tổng tiền phải trả mà không tách thành phần, ngân hàng khó giải thích vì sao khách hàng đã nộp tiền nhưng vẫn còn nợ quá hạn.

### Nghĩa vụ đến hạn và dư nợ tổng

Dư nợ gốc còn lại của khoản vay không đồng nghĩa số tiền đã quá hạn. Ví dụ khách hàng còn dư nợ gốc 500 triệu đồng nhưng kỳ này chỉ đến hạn 20 triệu đồng gốc và 4 triệu đồng lãi. Nếu chưa thanh toán, số tiền quá hạn ban đầu là 24 triệu đồng cùng các khoản khác đã đến hạn theo hợp đồng; 476 triệu đồng gốc chưa đến hạn không tự động trở thành quá hạn chỉ vì khách hàng bỏ lỡ một kỳ.

### Kỳ trả nợ và từng nghĩa vụ

Một khoản vay có thể có nhiều khế ước hoặc nhiều kỳ trả. Mỗi nghĩa vụ cần có ngày đến hạn và số tiền riêng. Khi thanh toán một phần, phải xác định tiền được phân bổ vào kỳ nào, thành phần nào và ngày giá trị nào. Không dùng tổng tiền khách hàng nộp để đánh dấu toàn bộ khoản vay đã trả đủ nếu còn một kỳ hoặc một thành phần chưa được tất toán.

## 2. Thanh toán một phần là gì?

Thanh toán một phần là khoản tiền được ngân hàng ghi nhận và phân bổ nhưng chưa đủ để thanh toán toàn bộ nghĩa vụ được chỉ định hoặc toàn bộ nghĩa vụ đến hạn theo thứ tự áp dụng.

Các tình huống thường gặp:

- Khách hàng chỉ có đủ một phần tiền trong tài khoản vào ngày trích nợ.
- Khách hàng chủ động chuyển một khoản nhỏ để trả nợ.
- Ngân hàng trích nợ tự động một phần theo điều khoản sản phẩm.
- Khách hàng thanh toán nhiều lần trong cùng ngày hoặc nhiều ngày khác nhau.
- Tiền chuyển đến nhưng chưa xác định được khoản vay/kỳ trả nợ nên đang chờ phân bổ.
- Khoản thanh toán bị hoàn trả hoặc đảo sau khi đã được phân bổ.

### Số tiền nhận không nhất thiết bằng số tiền phân bổ

Một khoản chuyển đến có thể bị trừ phí chuyển tiền, bị giữ lại do tra soát hoặc chưa có đủ thông tin tham chiếu. Cần phân biệt:

- **Số tiền nhận:** số tiền thực tế ngân hàng nhận được.
- **Số tiền được phân bổ:** phần tiền được ghi nhận để giảm các nghĩa vụ cụ thể.
- **Số tiền treo/chưa phân bổ:** phần đã nhận nhưng chưa thể gắn với nghĩa vụ hoặc đang chờ xử lý.
- **Số tiền còn quá hạn:** phần nghĩa vụ đã đến hạn nhưng chưa được thanh toán hợp lệ sau phân bổ.

Không giảm nợ quá hạn bằng toàn bộ số tiền nhận nếu chỉ một phần được phân bổ vào khoản vay.

## 3. Thứ tự phân bổ khoản thanh toán

Thứ tự phân bổ xác định khoản tiền được dùng để thanh toán thành phần nào trước. Thứ tự phải lấy từ hợp đồng, điều khoản sản phẩm, quy định áp dụng và chính sách được phê duyệt.

### Các cách phân bổ thường gặp

Tùy sản phẩm, ngân hàng có thể quy định:

- Phí/chi phí đến hạn trước, sau đó lãi, cuối cùng là gốc.
- Lãi và phí trước, gốc sau.
- Gốc đến hạn trước hoặc phân bổ theo từng kỳ trả nợ.
- Khoản quá hạn lâu nhất trước khoản đến hạn mới hơn.
- Phân bổ theo chỉ định hợp lệ của khách hàng nếu hợp đồng cho phép.
- Thứ tự ưu tiên đặc thù cho thẻ, khoản vay trả góp, khoản vay có tài sản bảo đảm hoặc khoản vay cơ cấu.

Không mặc định một ví dụ về thứ tự phân bổ là quy tắc pháp lý chung. Nếu hợp đồng quy định ưu tiên gốc trước lãi, hệ thống phải thực hiện đúng điều khoản đó; nếu chính sách yêu cầu xử lý nghĩa vụ quá hạn lâu nhất trước, phải áp dụng trong phạm vi đã được phê duyệt.

### Hai chiều phân bổ

Thông thường cần xác định cả:

1. **Phân bổ giữa các khoản vay/kỳ:** khoản nào được thanh toán trước, ví dụ kỳ quá hạn cũ nhất trước kỳ mới hơn.
2. **Phân bổ trong một kỳ:** tiền được phân bổ giữa phí, lãi, gốc hoặc thành phần khác theo thứ tự nào.

Hai quy tắc này có thể kết hợp. Ví dụ chọn kỳ quá hạn cũ nhất trước, sau đó trong kỳ đó thu phí, lãi rồi gốc. Nếu chỉ quy định một chiều, có thể phát sinh tranh chấp khi khách hàng có nhiều kỳ cùng đến hạn.

### Tiền khách hàng chỉ định

Nếu khách hàng ghi rõ thanh toán cho một khoản vay hoặc kỳ cụ thể, ngân hàng phải kiểm tra hợp đồng có cho phép chỉ định như vậy không và có nghĩa vụ quá hạn cũ hơn cần được ưu tiên không. Không tự ý chuyển tiền sang nghĩa vụ khác nếu chưa có căn cứ. Nếu chỉ thị không hợp lệ hoặc không đủ thông tin, đưa vào trạng thái cần xác minh và thông báo cách xử lý.

### Nhiều khoản vay của cùng khách hàng

Khách hàng có thể có nhiều khoản vay tại cùng ngân hàng. Một khoản chuyển tiền không được tự động chia cho nhiều khoản nếu không có quy tắc hoặc chỉ thị hợp lệ. Phải lưu mã khoản vay, thứ tự phân bổ và số tiền vào từng khoản để tránh giảm nhầm dư nợ.

## 4. Ví dụ phân bổ một khoản thanh toán không đủ

Giả định kỳ trả nợ của khoản vay A đến hạn ngày 5/5 có:

| Thành phần | Số tiền đến hạn |
|---|---:|
| Gốc | 12.000.000 đồng |
| Lãi trong hạn | 2.000.000 đồng |
| Phí đến hạn hợp lệ | 200.000 đồng |
| **Tổng nghĩa vụ** | **14.200.000 đồng** |

Giả định điều khoản của sản phẩm quy định phân bổ phí trước, lãi sau, gốc cuối cùng. Ngày 8/5, ngân hàng nhận và phân bổ 7.000.000 đồng.

| Thành phần | Đến hạn | Được phân bổ | Còn chưa trả |
|---|---:|---:|---:|
| Phí | 200.000 | 200.000 | 0 |
| Lãi | 2.000.000 | 2.000.000 | 0 |
| Gốc | 12.000.000 | 4.800.000 | 7.200.000 |
| **Tổng** | **14.200.000** | **7.000.000** | **7.200.000** |

Sau thanh toán:

- Tiền đã nhận và phân bổ là 7.000.000 đồng.
- Phí và lãi đến hạn của kỳ đã được thanh toán đủ.
- Gốc đến hạn còn thiếu 7.200.000 đồng.
- Nghĩa vụ gốc còn thiếu vẫn mang ngày đến hạn 5/5.
- Khoản vay chưa được coi là đã thanh toán đủ kỳ nếu quy tắc yêu cầu trả đủ cả gốc đến hạn.

Nếu quy tắc xác định DPD theo ngày của nghĩa vụ đến hạn cũ nhất còn chưa thanh toán, DPD của phần gốc còn thiếu tiếp tục tính từ ngày đến hạn theo quy ước của hợp đồng/chính sách. Thanh toán 7 triệu đồng làm giảm số tiền quá hạn nhưng không tự đặt lại đồng hồ quá hạn về 0.

Ví dụ giả định không có lãi quá hạn hoặc khoản phải thu mới phát sinh trong thời gian này. Trên thực tế, số tiền cần thanh toán để tất toán phần quá hạn có thể tăng do lãi/chi phí hợp lệ theo điều khoản.

## 5. Số tiền quá hạn và số ngày quá hạn

Tình trạng quá hạn có ít nhất hai chiều cần theo dõi riêng:

- **Số tiền quá hạn:** tổng nghĩa vụ đã đến hạn nhưng chưa được thanh toán hợp lệ.
- **Số ngày quá hạn (Days Past Due – DPD):** số ngày tính từ ngày đến hạn của nghĩa vụ chưa thanh toán theo quy ước áp dụng.

Thanh toán một phần thường làm giảm số tiền quá hạn. DPD của phần nghĩa vụ còn thiếu có thể tiếp tục tăng vì ngày đến hạn gốc không thay đổi.

### Cách xác định DPD

Một cách diễn đạt tổng quát:

\[
\text{DPD}
= \text{Ngày đánh giá}
- \text{Ngày đến hạn của nghĩa vụ quá hạn cũ nhất còn thiếu}
\]

Công thức cần tuân theo quy ước đếm ngày của ngân hàng và sản phẩm. Có nơi xem ngày đến hạn là DPD 0 và bắt đầu DPD 1 vào ngày tiếp theo; việc xử lý ngày nghỉ, ngày lễ, ngày gia hạn và ngày giá trị phải theo hợp đồng/chính sách. Không tự áp dụng một cách đếm cho mọi sản phẩm.

### Thanh toán một phần có đặt lại DPD không?

Không tự động. Nếu sau phân bổ vẫn còn bất kỳ phần nghĩa vụ đến hạn nào chưa được thanh toán và quy tắc phân loại vẫn xem khoản đó là quá hạn, DPD tiếp tục gắn với ngày đến hạn của phần còn thiếu. Chỉ khi nghĩa vụ được thanh toán đủ hoặc có sự kiện thay đổi ngày đến hạn hợp lệ thì trạng thái và DPD mới được xác định lại theo quy tắc.

### Khi nào DPD của khoản vay có thể thay đổi?

- Nghĩa vụ quá hạn cũ nhất được thanh toán đủ.
- Một kỳ mới đến hạn và chưa được thanh toán, làm xuất hiện nghĩa vụ quá hạn mới.
- Khoản vay được cơ cấu/gia hạn hợp lệ, ngày đến hạn mới có hiệu lực.
- Một khoản thanh toán bị đảo/hoàn, làm nghĩa vụ trước đó trở lại chưa thanh toán.
- Phát hiện sai ngày giá trị hoặc sai phân bổ và có điều chỉnh hợp lệ.

### DPD khoản vay và DPD từng nghĩa vụ

Một khoản vay có thể có nhiều kỳ với ngày đến hạn khác nhau. DPD của từng kỳ có thể khác nhau; chỉ tiêu DPD của khoản vay/danh mục thường dựa trên quy tắc tổng hợp, chẳng hạn nghĩa vụ quá hạn cũ nhất còn tồn. Phải ghi rõ đang nói DPD cấp khoản vay, cấp khế ước, cấp kỳ hay cấp khách hàng.

## 6. Ví dụ DPD khi thanh toán nhiều lần

Giả định:

- Kỳ A đến hạn ngày 5/5, tổng gốc/lãi/phí còn phải trả 10.000.000 đồng.
- Theo quy ước minh họa, ngày 5/5 là DPD 0; ngày 6/5 là DPD 1.
- Không có gia hạn, miễn giảm hoặc điều chỉnh ngày đến hạn.

| Ngày | Sự kiện | Số tiền quá hạn cuối ngày | DPD của phần còn thiếu |
|---|---|---:|---:|
| 5/5 | Đến hạn, chưa thanh toán | 10.000.000 | 0 |
| 6/5 | Chưa thanh toán | 10.000.000 | 1 |
| 8/5 | Nhận và phân bổ 4.000.000 | 6.000.000 | 3 |
| 12/5 | Nhận và phân bổ thêm 2.000.000 | 4.000.000 | 7 |
| 15/5 | Nhận và phân bổ 4.000.000 còn lại | 0 | Được xác định lại theo trạng thái sau khi tất toán nghĩa vụ |

Ở ví dụ này, các khoản thanh toán đều được phân bổ vào cùng nghĩa vụ đến hạn ngày 5/5. Số tiền quá hạn giảm từ 10 triệu xuống 6 triệu, rồi 4 triệu và cuối cùng bằng 0. DPD của phần còn thiếu không bị đặt lại ở ngày 8/5 hoặc 12/5; nó tiếp tục tính từ ngày đến hạn ban đầu cho đến khi nghĩa vụ được thanh toán đủ. Việc tính lãi/phí trong thời gian quá hạn được xử lý riêng theo điều khoản.

Nếu quy tắc phân bổ cho phép thanh toán 4 triệu đầu tiên tất toán toàn bộ một thành phần nhưng còn thành phần khác chưa trả, vẫn phải kiểm tra tổng nghĩa vụ đến hạn còn lại trước khi đánh dấu kỳ đã được chữa quá hạn.

## 7. Khi có nhiều kỳ cùng đến hạn hoặc đã quá hạn

Khi khách hàng có nhiều kỳ chưa trả, khoản thanh toán một phần có thể được phân bổ theo kỳ cũ nhất trước, theo chỉ định hợp lệ hoặc theo thứ tự khác đã quy định.

### Ví dụ phân bổ kỳ cũ nhất trước

Giả định:

- Kỳ 1 đến hạn 5/5, còn phải trả 5.000.000 đồng.
- Kỳ 2 đến hạn 20/5, phải trả 8.000.000 đồng.
- Ngày 25/5, khách hàng thanh toán 6.000.000 đồng.
- Điều khoản quy định thanh toán kỳ quá hạn cũ nhất trước; trong từng kỳ, không có khoản phí/lãi bổ sung ngoài số đã nêu.

Phân bổ:

| Nghĩa vụ | Còn trước thanh toán | Được phân bổ | Còn sau thanh toán |
|---|---:|---:|---:|
| Kỳ 1, đến hạn 5/5 | 5.000.000 | 5.000.000 | 0 |
| Kỳ 2, đến hạn 20/5 | 8.000.000 | 1.000.000 | 7.000.000 |
| **Tổng** | **13.000.000** | **6.000.000** | **7.000.000** |

Kỳ 1 được thanh toán đủ. Kỳ 2 vẫn còn 7 triệu đồng chưa thanh toán và đã đến hạn 20/5. DPD cấp khoản vay theo quy tắc lấy nghĩa vụ quá hạn cũ nhất còn tồn sẽ được tính từ ngày 20/5 sau khi kỳ 1 đã được tất toán. Nếu ngân hàng chỉ xem xét số tiền quá hạn mà không cập nhật thứ tự kỳ, có thể hiển thị sai DPD hoặc trạng thái.

### Phân bổ theo kỳ do khách hàng chỉ định

Nếu khách hàng yêu cầu trả riêng kỳ 2 trong khi kỳ 1 vẫn quá hạn, ngân hàng chỉ làm theo khi hợp đồng/chính sách cho phép. Nếu quy tắc bắt buộc thu kỳ cũ nhất trước, phải thông báo rằng tiền sẽ được phân bổ vào kỳ 1 hoặc yêu cầu khách hàng xử lý nghĩa vụ cũ trước. Không tự ý bỏ qua quy tắc ưu tiên.

### Kỳ hiện tại và kỳ quá hạn

Nếu tiền được phân bổ vào kỳ hiện tại trong khi kỳ cũ vẫn chưa trả, kỳ cũ tiếp tục quá hạn. Số dư tiền đã nhận không có nghĩa toàn khoản vay trở lại trong hạn. Phải báo cáo riêng số quá hạn theo từng kỳ và tổng số tiền chưa đến hạn.

## 8. Phân bổ tiền theo thành phần gốc, lãi và phí

Một khoản thanh toán có thể làm giảm các thành phần theo thứ tự khác nhau. Điều này ảnh hưởng đến số dư gốc, lãi phải thu, phí phải thu và tình trạng quá hạn.

### Phí trước, lãi sau, gốc cuối

Nếu hợp đồng quy định thứ tự này, khoản tiền 7 triệu trong ví dụ trên sẽ tất toán phí 200.000, lãi 2 triệu và giảm gốc 4,8 triệu. Dư nợ gốc giảm 4,8 triệu; lãi và phí phải thu giảm tương ứng.

### Gốc trước, lãi sau

Nếu hợp đồng quy định gốc trước, cùng khoản tiền 7 triệu có thể làm giảm gốc 7 triệu, trong khi lãi 2 triệu và phí 200.000 vẫn còn phải thu. Số tiền quá hạn sau phân bổ có thể vẫn là 7,2 triệu nhưng cấu phần khác nhau. Điều này ảnh hưởng đến dư nợ gốc, lãi tính tiếp theo và cách phân loại nợ.

### Phân bổ vào lãi quá hạn

Nếu có lãi quá hạn hoặc lãi chậm trả, cần xác định thứ tự giữa lãi trong hạn, lãi quá hạn, phí và gốc. Không tự gộp lãi quá hạn vào gốc hoặc tính lãi trên khoản lãi chưa được vốn hóa hợp lệ.

### Phân bổ vào gốc chưa đến hạn

Nếu khách hàng nộp nhiều hơn nghĩa vụ đến hạn, phần còn lại có thể được xem là trả trước gốc, tiền trả trước cho kỳ tiếp theo hoặc tiền chưa phân bổ tùy hợp đồng/chỉ thị. Không mặc định phần dư tự động làm giảm gốc chưa đến hạn nếu chưa có căn cứ.

## 9. Thanh toán nhận được nhưng chưa phân bổ

Tiền có thể đã vào tài khoản ngân hàng nhưng chưa được gắn với khoản vay do thiếu mã hợp đồng, sai nội dung chuyển tiền, thông tin người nộp không khớp hoặc nhiều khoản vay cùng có thể nhận tiền.

### Trạng thái tiền chờ phân bổ

Tiền chưa phân bổ cần có mã tham chiếu, số tiền, ngày nhận, ngày giá trị, tài khoản nguồn, thông tin người chuyển, nội dung chuyển tiền và lý do chờ. Ngân hàng theo dõi trên tài khoản chờ/suspense theo chính sách kế toán.

Không tự động giảm số tiền quá hạn trên khoản vay khi chưa xác định được nghĩa vụ được thanh toán. Tuy nhiên, khi tra soát xác nhận tiền đã nhận đúng ngày giá trị và thuộc khoản vay, cần áp dụng ngày hiệu lực phân bổ theo hợp đồng/chính sách; không cố tình để tiền treo làm tăng DPD nếu căn cứ cho thấy khách hàng đã thanh toán đúng hạn.

### Xử lý tiền treo

- Tra cứu mã khoản vay/khế ước và lịch trả nợ.
- Đối chiếu tên người vay, người chuyển và tài khoản nguồn.
- Xác minh nội dung thanh toán hoặc yêu cầu khách hàng bổ sung thông tin.
- Kiểm tra có khoản thanh toán trùng hoặc khoản đã ghi nhận trước đó không.
- Phê duyệt phân bổ nếu quy tắc yêu cầu kiểm soát độc lập.
- Ghi nhận ngày giá trị đúng căn cứ và tạo bút toán chuyển khỏi tài khoản chờ.
- Cập nhật lại số tiền quá hạn, DPD và thông báo khách hàng nếu trạng thái thay đổi.

### Tiền nhận thừa

Nếu khách hàng chuyển nhiều hơn tổng nghĩa vụ đến hạn, phần thừa được xử lý theo hợp đồng: trả trước gốc, giữ làm tiền trả kỳ sau hoặc hoàn lại. Cần có chỉ thị/căn cứ, không tự sử dụng phần thừa cho nghĩa vụ khác nếu không được phép.

## 10. Ngày nhận tiền, ngày giá trị và thời điểm ghi nhận

Một khoản thanh toán có thể có thời điểm khách hàng khởi tạo, thời điểm ngân hàng nhận tiền, thời điểm ghi sổ và ngày giá trị. Các mốc này ảnh hưởng đến việc xác định đã thanh toán đúng hạn hay chưa.

### Ngày khách hàng khởi tạo

Ngày khách hàng tạo lệnh ở ngân hàng chuyển không nhất thiết là ngày ngân hàng cho vay nhận tiền. Nếu thanh toán liên ngân hàng, phải căn cứ quy tắc thanh toán và thỏa thuận để xác định ngày được ghi nhận.

### Ngày ngân hàng nhận tiền

Là thời điểm tiền được nhận vào tài khoản thanh toán/clearing hoặc tài khoản nhận theo quy trình. Nếu chưa xác định được khoản vay, tiền có thể nằm ở trạng thái chờ phân bổ.

### Ngày giá trị

Ngày giá trị quyết định thời điểm khoản tiền được ghi nhận cho mục đích tính lãi và xác định nghĩa vụ theo điều khoản. Không tự lấy ngày khách hàng gửi lệnh làm ngày giá trị nếu tiền chưa được chuyển hoặc hợp đồng không quy định như vậy.

### Cut-off và ngày nghỉ

Lệnh được gửi sau giờ cut-off có thể được xử lý vào ngày làm việc tiếp theo. Cần nêu rõ kênh, thời gian nhận, ngày giá trị và cách xử lý ngày nghỉ trong hợp đồng/chính sách. Nếu ngân hàng nhận tiền đúng ngày đến hạn nhưng xử lý phân bổ sau do lỗi nội bộ, phải đánh giá ngày giá trị để tránh đánh dấu quá hạn sai.

### Thanh toán từng phần trong ngày

Nếu khách hàng nộp nhiều khoản trong cùng ngày, hệ thống phải xác định thứ tự theo thời gian/ngày giá trị và quy tắc phân bổ. Không để kết quả DPD khác nhau tùy kênh xử lý hoặc thứ tự batch nếu các khoản có cùng căn cứ.

## 11. Tác động đến trạng thái khoản vay

Trạng thái khoản vay cần phản ánh số tiền còn thiếu và tuổi quá hạn sau phân bổ. Một số trạng thái minh họa:

| Trạng thái | Điều kiện nghiệp vụ minh họa | Tác động của thanh toán một phần |
|---|---|---|
| Trong hạn | Không có nghĩa vụ đến hạn chưa thanh toán | Không phát sinh quá hạn |
| Đến hạn hôm nay | Có nghĩa vụ đến hạn trong ngày, chưa quá thời gian xử lý | Giảm số tiền phải thu; trạng thái cuối ngày theo quy tắc |
| Quá hạn một phần | Một hoặc nhiều thành phần đến hạn còn thiếu | Giảm số tiền quá hạn nhưng vẫn còn trạng thái quá hạn |
| Quá hạn toàn bộ kỳ | Toàn bộ nghĩa vụ kỳ chưa được trả | Chuyển sang quá hạn một phần nếu có thanh toán nhưng chưa đủ |
| Quá hạn nhiều kỳ | Có từ hai kỳ trở lên còn nghĩa vụ chưa trả | Phân bổ có thể tất toán kỳ cũ nhất và giảm kỳ tiếp theo |
| Đã khắc phục quá hạn | Tất cả nghĩa vụ quá hạn được thanh toán/điều chỉnh hợp lệ | DPD và trạng thái được tính lại theo quy tắc |
| Chờ tra soát | Tiền nhận chưa xác định được nghĩa vụ hoặc kết quả chưa rõ | Không tự đánh dấu đã trả; giữ thông tin pending và thời hạn xử lý |
| Đang cơ cấu | Có quyết định cơ cấu có hiệu lực | Dùng lịch và trạng thái theo quyết định mới |

### Số tiền quá hạn thay đổi, trạng thái có thể không đổi

Ví dụ khoản vay đang quá hạn 20 triệu đồng. Khách hàng trả 5 triệu, số tiền quá hạn còn 15 triệu nhưng vẫn thuộc trạng thái quá hạn. Nếu quy tắc phân loại chỉ đổi trạng thái khi toàn bộ nghĩa vụ quá hạn được xử lý, trạng thái không đổi dù số tiền đã giảm 25%.

### Tất toán một kỳ không có nghĩa khoản vay hết nợ

Khi kỳ quá hạn cũ nhất được thanh toán đủ, khoản vay có thể chuyển về trong hạn nếu không còn kỳ nào đến hạn chưa trả. Dư nợ gốc các kỳ tương lai vẫn còn. Không đánh dấu khoản vay tất toán chỉ vì đã hết nợ quá hạn.

### Ngưỡng phân loại và quy định áp dụng

Phân loại nợ, nhóm nợ, dự phòng và báo cáo quản trị có thể dựa trên DPD, khả năng trả nợ, lịch sử cơ cấu, số tiền quá hạn và quy định pháp luật. Ngưỡng ngày và cách phân loại phải lấy từ quy định có hiệu lực và chính sách ngân hàng. Không suy ra nhóm nợ chỉ từ ví dụ DPD trong bài.

## 12. Tác động đến lãi, phí và dư nợ gốc

Thanh toán một phần làm thay đổi các khoản phải thu theo thứ tự phân bổ. Phải tính lãi tiếp theo trên đúng dư nợ gốc và trạng thái quá hạn.

### Nếu tiền được phân bổ vào gốc

Dư nợ gốc giảm theo số tiền được phân bổ vào gốc từ ngày giá trị hợp lệ. Lãi các ngày tiếp theo được tính trên dư nợ mới. Nếu chỉ giảm gốc quá hạn, gốc chưa đến hạn vẫn tồn tại.

### Nếu tiền được phân bổ vào lãi

Lãi phải thu giảm, nhưng dư nợ gốc không đổi. Nếu còn gốc đến hạn chưa trả, khoản vay vẫn có thể quá hạn. Không dùng số tiền trả lãi để giảm số dư gốc.

### Nếu tiền được phân bổ vào phí

Phí phải thu giảm, nhưng gốc và lãi không đổi. Nếu hợp đồng quy định phí được thu trước, khoản tiền có thể chưa chạm đến gốc dù khách hàng đã nộp một số tiền đáng kể.

### Lãi quá hạn và lãi chậm trả

Khi còn nghĩa vụ quá hạn, lãi phát sinh trên phần gốc quá hạn hoặc khoản lãi chậm trả được xử lý theo hợp đồng và quy định. Cần tách rõ cơ sở tính, thời điểm bắt đầu và số tiền còn thiếu. Không cộng lãi quá hạn vào gốc nếu không có cơ chế vốn hóa hợp lệ.

### Miễn giảm hoặc điều chỉnh

Nếu ngân hàng miễn/giảm lãi hoặc phí, phải có quyết định, số tiền, kỳ áp dụng, người duyệt và bút toán điều chỉnh. Sau khi miễn giảm, tính lại nghĩa vụ đến hạn và trạng thái quá hạn theo ngày hiệu lực. Không sửa số tiền gốc hoặc ngày đến hạn để che một quyết định miễn giảm.

## 13. Bút toán khi nhận và phân bổ thanh toán một phần

Bút toán thực tế phụ thuộc hệ thống tài khoản, kênh thu và chính sách kế toán. Các ví dụ dưới đây minh họa nguyên tắc tách tiền nhận, tiền treo và các khoản phải thu.

### Nhận tiền và phân bổ ngay

Giả định khách hàng trả 7.000.000 đồng từ tài khoản tiền gửi tại cùng ngân hàng; theo thứ tự phân bổ phí 200.000, lãi 2.000.000 và gốc 4.800.000:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 7.000.000 | |
| Phải thu phí | | 200.000 |
| Lãi phải thu cho vay | | 2.000.000 |
| Cho vay khách hàng – dư nợ gốc | | 4.800.000 |

Sổ phụ khoản vay phải thể hiện phí và lãi đã thu, gốc giảm 4,8 triệu và gốc đến hạn còn thiếu 7,2 triệu theo ví dụ.

### Tiền nhận nhưng chưa xác định được khoản vay

Nếu nhận 7.000.000 đồng qua kênh chuyển tiền nhưng thiếu mã khoản vay:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền thanh toán/clearing | 7.000.000 | |
| Tiền nhận chưa phân bổ (suspense) | | 7.000.000 |

Khi xác minh đúng khoản vay và phân bổ:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền nhận chưa phân bổ (suspense) | 7.000.000 | |
| Phải thu phí | | 200.000 |
| Lãi phải thu cho vay | | 2.000.000 |
| Cho vay khách hàng – dư nợ gốc | | 4.800.000 |

Tài khoản suspense về 0 cho khoản đã phân bổ. Ngày giá trị áp dụng cho việc xác định quá hạn phải theo căn cứ hợp đồng/chính sách và dữ liệu thanh toán, không mặc định lấy ngày phân bổ thủ công.

### Thanh toán một phần chỉ vào lãi

Nếu khách hàng trả 1.000.000 đồng và thứ tự phân bổ cho phép trả lãi trước, bút toán ghi giảm lãi phải thu 1 triệu; dư nợ gốc không đổi. Số tiền quá hạn giảm theo phần lãi đã được thanh toán, nhưng nếu gốc đến hạn còn thiếu thì trạng thái quá hạn có thể tiếp tục.

### Phân loại nợ quá hạn

Một số ngân hàng dùng tài khoản/sổ phụ riêng để theo dõi gốc trong hạn và gốc quá hạn. Khi nghĩa vụ chuyển quá hạn, việc chuyển nhóm theo dõi phải được thực hiện theo chính sách kế toán. Khi thanh toán một phần, giảm đúng phần gốc quá hạn đã thu; không giảm gốc trong hạn nếu khoản tiền không được phân bổ vào đó.

## 14. Thanh toán qua nhiều kênh

Khách hàng có thể thanh toán tại quầy, qua Internet Banking, mobile banking, trích nợ tự động, chuyển khoản liên ngân hàng hoặc bên thu hộ. Mỗi kênh có thể cung cấp mã giao dịch và thời điểm khác nhau, nhưng nghĩa vụ khoản vay phải được cập nhật thống nhất.

### Thanh toán tại quầy

Kiểm tra người nộp, khoản vay, kỳ trả và số tiền. Nếu người nộp khác khách hàng vay, ghi nhận đúng thông tin người nộp và mã khoản vay. Biên lai phải thể hiện số tiền nhận, số tiền phân bổ hoặc trạng thái chờ phân bổ.

### Chuyển khoản từ ngân hàng khác

Dựa trên mã tham chiếu, nội dung chuyển, tài khoản nhận và thông tin thanh toán để ghép khoản. Nếu thông tin không đủ, tiền treo chờ xác minh. Không dùng tên người chuyển gần giống để tự gán vào một khoản vay mà không có căn cứ.

### Trích nợ tự động

Nếu tài khoản thanh toán không đủ tổng nghĩa vụ, chính sách có thể cho phép trích một phần hoặc từ chối toàn bộ. Phải xác định trước cơ chế:

- Thu phần tiền hiện có và để lại phần thiếu.
- Chỉ trích khi đủ toàn bộ nghĩa vụ.
- Thử lại vào thời điểm khác theo lịch.
- Thu theo thứ tự ưu tiên giữa nhiều khoản vay.

Không để các lần chạy tự động tạo nhiều khoản trích cho cùng một chỉ thị.

### Bên thu hộ

Phải đối chiếu danh sách giao dịch bên thu hộ, tiền thực chuyển về, phí, mã khách hàng và ngày giá trị. Nếu bên thu hộ báo đã nhận nhưng tiền chưa được quyết toán cho ngân hàng, cách ghi nhận thanh toán phải theo hợp đồng thu hộ và quy tắc áp dụng; không đánh dấu tất toán dựa trên file đối tác không có căn cứ đối chiếu.

## 15. Phân biệt retry một khoản thanh toán với hai khoản thanh toán hợp lệ

Đây là kiểm soát quan trọng khi khách hàng trả nợ qua nhiều kênh hoặc gửi lại sau khi không nhận được phản hồi. Cùng tài khoản nguồn, cùng khoản vay và cùng số tiền chưa đủ để kết luận hai giao dịch là trùng.

### Một khoản thanh toán bị gửi lại

Khách hàng phải trả 7.000.000 đồng cho khoản vay A. Lệnh thanh toán gốc đã ghi Nợ tài khoản và phân bổ vào phí/lãi/gốc, nhưng ứng dụng timeout. Khách hàng mở lại ứng dụng và gửi lại cùng yêu cầu với mã thông điệp mới.

Ngân hàng phải tra cứu mã giao dịch gốc, tài khoản nguồn, khoản vay, kỳ trả, số tiền, ngày giá trị và bút toán. Nếu giao dịch gốc đã thành công, lần gửi lại chỉ trả về trạng thái cũ; không ghi Nợ thêm 7 triệu và không giảm nghĩa vụ lần hai.

### Hai khoản thanh toán độc lập

Khách hàng chủ động thanh toán 4.000.000 đồng buổi sáng và 3.000.000 đồng buổi chiều bằng hai chỉ thị riêng, mỗi chỉ thị có xác nhận và mã giao dịch riêng. Cả hai khoản đều được nhận hợp lệ. Tổng tiền đã thanh toán là 7 triệu đồng và được phân bổ theo quy tắc; hai giao dịch phải được lưu riêng.

Nếu khoản 4 triệu được phân bổ trước vào nghĩa vụ cũ nhất, khoản 3 triệu sau tiếp tục phân bổ vào số còn lại. Tổng số tiền quá hạn giảm theo tổng 7 triệu nếu cả hai đều có ngày giá trị và trạng thái thành công. Không gộp hai giao dịch thành một chỉ thị nếu cần tra soát từng khoản.

### Bảng phân biệt

| Dấu hiệu | Retry cùng khoản thanh toán | Hai khoản thanh toán hợp lệ |
|---|---|---|
| Ý chí | Một lần thanh toán, gửi lại do chưa rõ kết quả | Hai lần chủ động thanh toán riêng |
| Mã nghiệp vụ gốc | Một mã gốc, nhiều mã thông điệp có thể liên kết | Hai mã nghiệp vụ riêng |
| Tài khoản nguồn | Có thể giống nhau | Có thể giống nhau |
| Số tiền | Có thể giống nhau | Có thể bằng hoặc khác nhau |
| Ghi Nợ tài khoản | Một lần | Hai lần |
| Giảm nghĩa vụ | Một lần theo số tiền gốc | Cộng dồn theo hai khoản thực nhận |
| DPD | Không được đặt lại do retry | Chỉ thay đổi khi phân bổ làm tất toán nghĩa vụ quá hạn |
| Đối soát | Một khoản thu, nhiều dấu vết gửi | Hai khoản thu và hai tham chiếu |

### Tiền đã nhận nhưng kết quả phân bổ chưa rõ

Nếu ngân hàng đã ghi Nợ tài khoản khách hàng nhưng chưa cập nhật khoản vay, cần đối chiếu sổ tiền gửi, tài khoản clearing, suspense và sổ khoản vay. Không gửi lệnh thu mới chỉ để làm cập nhật lại khoản vay. Nếu khoản vay đã được giảm nghĩa vụ nhưng kênh chưa nhận phản hồi, trả trạng thái giao dịch gốc.

## 16. Giao dịch hoàn trả, đảo và chargeback

Một khoản thanh toán đã được phân bổ có thể bị hoàn trả, trả lại hoặc đảo do giao dịch không hợp lệ, sai tài khoản, tranh chấp hoặc lỗi thanh toán.

### Hoàn trước khi phân bổ

Nếu tiền đang ở suspense và bị ngân hàng chuyển trả, không giảm nghĩa vụ khoản vay. Ghi nhận hoàn trả theo tài khoản chờ và liên kết giao dịch nhận ban đầu.

### Đảo sau khi đã phân bổ

Nếu giao dịch thanh toán đã làm giảm gốc/lãi/phí rồi bị đảo, ngân hàng phải khôi phục đúng các thành phần đã giảm theo số tiền đảo. Số tiền quá hạn có thể tăng trở lại; ngày đến hạn gốc không tự thay đổi. Cách xác định DPD sau đảo phải theo chính sách và căn cứ ngày giá trị của giao dịch gốc/đảo, không đặt lại ngày quá hạn chỉ vì có một bút toán mới.

### Hoàn một phần

Nếu chỉ một phần khoản thanh toán bị hoàn, chỉ khôi phục phần nghĩa vụ tương ứng. Phải truy vết phần tiền đã phân bổ ban đầu để biết khoản hoàn liên quan đến gốc, lãi hay phí; không phân bổ lại toàn bộ khoản thu.

### Bút toán đảo minh họa

Nếu khoản thanh toán 7 triệu đã giảm phí 0,2 triệu, lãi 2 triệu và gốc 4,8 triệu, sau đó toàn bộ bị đảo:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Phải thu phí | 200.000 | |
| Lãi phải thu cho vay | 2.000.000 | |
| Cho vay khách hàng – dư nợ gốc | 4.800.000 | |
| Tiền gửi khách hàng/clearing phải hoàn | | 7.000.000 |

Bút toán thực tế phụ thuộc kênh và thời điểm đảo. Mục tiêu là khôi phục đúng nghĩa vụ đã giảm và giữ liên kết đến giao dịch gốc.

## 17. Cơ cấu nợ và thanh toán một phần

Cơ cấu nợ có thể thay đổi kỳ hạn, ngày đến hạn hoặc phương thức trả. Tác động đến quá hạn chỉ phát sinh từ ngày hiệu lực của quyết định cơ cấu và theo điều khoản/quy định áp dụng.

### Trước khi cơ cấu có hiệu lực

Đề nghị cơ cấu đang chờ xem xét không tự dừng DPD hoặc làm thay đổi ngày đến hạn. Khách hàng thanh toán một phần trong thời gian chờ vẫn được phân bổ theo điều khoản hiện hành, trừ khi có quyết định tạm thời hợp lệ.

### Sau khi cơ cấu có hiệu lực

Ngân hàng phải tạo lịch trả nợ mới, xác định gốc/lãi được cơ cấu, khoản nào tiếp tục quá hạn, khoản nào có ngày đến hạn mới và cách theo dõi. Không xóa lịch sử quá hạn trước cơ cấu. Việc phân loại nợ và DPD sau cơ cấu tuân theo quy định và chính sách hiện hành.

### Thanh toán một phần theo lịch mới

Nếu khách hàng trả một phần của kỳ theo lịch cơ cấu, áp dụng thứ tự phân bổ mới đã thỏa thuận. Phần còn thiếu có thể làm phát sinh quá hạn theo lịch mới. Không tiếp tục dùng lịch cũ sau ngày hiệu lực cơ cấu nếu quyết định đã thay thế lịch đó.

### Miễn/giảm một phần nghĩa vụ

Nếu cơ cấu kèm miễn/giảm lãi hoặc phí, phải ghi rõ phần được miễn, phần khách hàng còn phải trả, kỳ áp dụng và ngày hiệu lực. Số tiền quá hạn được tính lại sau bút toán điều chỉnh hợp lệ. Không coi việc đề xuất miễn giảm là đã được chấp thuận.

## 18. Thông báo khách hàng và hoạt động thu hồi nợ

Thông báo sau khi nhận thanh toán một phần cần giải thích tiền đã nhận được phân bổ thế nào và nghĩa vụ nào còn thiếu.

Thông tin nên có:

- Mã khoản vay/khế ước và kỳ trả.
- Tổng nghĩa vụ đến hạn trước thanh toán.
- Số tiền đã nhận và ngày giá trị.
- Số tiền phân bổ vào gốc, lãi, phí và khoản khác.
- Số tiền còn quá hạn sau phân bổ.
- Ngày đến hạn gốc của phần còn thiếu.
- DPD theo quy ước áp dụng, nếu được cung cấp.
- Lãi/phí tiếp tục phát sinh theo điều khoản.
- Số tiền cần thanh toán để khắc phục quá hạn.
- Kênh liên hệ/tra soát nếu khách hàng không đồng ý với phân bổ.

### Nhắc nợ và thu hồi

Khi khoản vay vẫn quá hạn sau thanh toán một phần, hoạt động nhắc nợ tiếp tục theo số tiền còn thiếu và trạng thái hiện tại. Không gửi thông báo yêu cầu toàn bộ số tiền trước thanh toán nếu số tiền đó đã được phân bổ hợp lệ. Cũng không dừng nhắc nợ hoàn toàn chỉ vì khách hàng đã thanh toán một phần.

### Tranh chấp về phân bổ

Nếu khách hàng cho rằng đã chỉ định trả gốc nhưng ngân hàng phân bổ vào phí/lãi, cần kiểm tra chỉ thị, hợp đồng và quy tắc ưu tiên. Trả lời phải nêu số tiền nhận, thứ tự phân bổ, điều khoản áp dụng và kết quả tính lại số dư quá hạn. Không sửa phân bổ nếu không có căn cứ.

## 19. Kiểm soát khi nhiều khoản thanh toán đến đồng thời

Khi khách hàng thanh toán qua quầy, kênh số, trích nợ tự động và chuyển khoản cùng lúc, ngân hàng phải tránh ghi nhận trùng hoặc phân bổ vượt nghĩa vụ.

### Ví dụ hai khoản thanh toán đồng thời

Khách hàng còn 10 triệu đồng nghĩa vụ quá hạn. Hai kênh gửi hai chỉ thị độc lập, lần lượt 7 triệu và 5 triệu đồng. Nếu cả hai được nhận hợp lệ, tổng tiền 12 triệu. Ngân hàng phải phân bổ tối đa 10 triệu vào nghĩa vụ đang đến hạn; 2 triệu còn lại được xử lý theo chỉ thị/hợp đồng, ví dụ trả trước gốc hoặc để chờ phân bổ. Không được ghi giảm nghĩa vụ quá hạn 12 triệu nếu nghĩa vụ chỉ còn 10 triệu.

Nếu hai thông điệp thực chất là retry của cùng một chỉ thị 7 triệu, chỉ một khoản được ghi nhận. Không được cộng thành 14 triệu hoặc phân bổ hai lần.

### Yêu cầu kiểm soát

- Mỗi chỉ thị thanh toán có mã nghiệp vụ gốc duy nhất.
- Mọi lần gửi lại phải liên kết với chỉ thị gốc.
- Hai chỉ thị độc lập có mã riêng và xác nhận riêng.
- Cập nhật số tiền nhận, suspense, phân bổ và nghĩa vụ còn thiếu nhất quán.
- Không phân bổ vượt số tiền nhận hoặc vượt nghĩa vụ được chỉ định.
- Không để hai kênh cùng giảm một khoản phải thu hai lần.
- Cập nhật DPD sau khi các sự kiện phân bổ được ghi nhận theo đúng ngày giá trị.
- Giao dịch hoàn/đảo phải tham chiếu bút toán gốc.
- Trạng thái chưa rõ kết quả phải được giữ để tra soát, không tự coi là thất bại.

### Độ trễ và tính đúng của số dư

Đặt mục tiêu độ trễ cho nhận tiền, ghép khoản vay, phân bổ, cập nhật dư nợ quá hạn và tính lại DPD. Theo dõi p95/p99, số tiền treo chưa phân bổ, số lần phân bổ trùng, giao dịch chưa rõ kết quả, sai lệch số dư phải thu và thời gian xử lý tra soát.

Tốc độ phản hồi không được đánh đổi bằng việc giảm nợ quá hạn sai hoặc đặt lại DPD không có căn cứ. Nếu chưa xác định được kết quả giao dịch hoặc khoản vay đích, giữ trạng thái chờ và xử lý theo quy trình đã phê duyệt.

## 20. Đối soát cuối ngày

Đối soát phải nối được tiền thực nhận, khoản chờ phân bổ, các nghĩa vụ đến hạn, bút toán giảm gốc/lãi/phí và trạng thái quá hạn.

### Nguồn dữ liệu

1. Lịch trả nợ theo hợp đồng/khế ước.
2. Sổ dư nợ gốc và các khoản lãi/phí phải thu.
3. Sao kê tài khoản tiền gửi hoặc tài khoản nhận tiền.
4. Dữ liệu clearing/chuyển khoản và xác nhận ngân hàng nhận.
5. Sổ suspense/tiền nhận chưa phân bổ.
6. Chỉ thị thanh toán, mã gốc và mã thông điệp retry.
7. Bút toán phân bổ và bút toán đảo/hoàn.
8. Ngày nhận tiền, ngày giá trị và thời điểm ghi sổ.
9. Trạng thái quá hạn, DPD và lịch sử cơ cấu.
10. Thông báo đã gửi cho khách hàng.

### Đối chiếu tiền nhận và phân bổ

\[
\text{Tiền nhận}
= \text{Tiền đã phân bổ}
+ \text{Tiền còn treo}
+ \text{Tiền đã hoàn/trả}
\]

Phương trình được áp dụng trên cùng phạm vi thời gian và sau khi xử lý các khoản đang chuyển tiếp. Không cộng một khoản đã hoàn vào tiền còn treo.

### Đối chiếu nghĩa vụ

\[
\text{Nghĩa vụ còn phải thu}
= \text{Nghĩa vụ đầu kỳ}
+ \text{Nghĩa vụ phát sinh}
- \text{Tiền đã phân bổ}
- \text{Miễn/giảm hợp lệ}
\pm \text{Điều chỉnh hợp lệ}
\]

Tính riêng cho gốc, lãi, phí và các thành phần khác. Không dùng tổng tiền nhận thay cho tổng tiền đã phân bổ.

### Đối chiếu số tiền quá hạn

\[
\text{Quá hạn cuối}
= \sum \text{Thành phần đã đến hạn còn chưa thanh toán}
\]

DPD được tính từ ngày đến hạn của nghĩa vụ quá hạn cũ nhất còn tồn theo quy ước áp dụng. Nếu khoản cũ nhất được tất toán, xác định lại nghĩa vụ quá hạn cũ nhất kế tiếp. Nếu thanh toán bị đảo, khôi phục nghĩa vụ liên quan và tính lại trạng thái theo căn cứ ngày giá trị.

### Sai lệch cần phát hiện

- Tiền đã nhận nhưng chưa phân bổ quá thời hạn xử lý.
- Phân bổ vào sai khoản vay hoặc sai kỳ.
- Thu gốc nhưng giảm lãi phải thu, hoặc ngược lại.
- Tổng phân bổ lớn hơn tiền thực nhận.
- Một retry làm ghi Nợ tài khoản hoặc giảm nghĩa vụ hai lần.
- Hai khoản thanh toán riêng bị gộp thành một.
- Khoản thanh toán bị đảo nhưng nghĩa vụ không được khôi phục.
- DPD bị đặt lại dù còn thành phần quá hạn.
- DPD không được tính lại sau khi nghĩa vụ quá hạn cũ nhất được tất toán.
- Tiền nhận đúng hạn nhưng ngày giá trị bị ghi sai.
- Tiền thừa bị tự động dùng cho nghĩa vụ khác không có căn cứ.
- Lịch cơ cấu mới không khớp trạng thái quá hạn sau ngày hiệu lực.

Mỗi sai lệch phải có mã giao dịch, mã khoản vay/kỳ, số tiền, ngày giá trị, trạng thái trước/sau, nguyên nhân, người xử lý và hạn hoàn tất.

## 21. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra thanh toán một phần và tác động đến tình trạng quá hạn. Thứ tự phân bổ, ngày giá trị, cách đếm DPD, ngưỡng phân loại và quy tắc cơ cấu phải lấy từ hợp đồng và chính sách có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| PP-01 | Kỳ trả có gốc, lãi và phí | Lưu từng thành phần, ngày đến hạn và số tiền riêng |
| PP-02 | Khách hàng trả đủ toàn bộ nghĩa vụ đến hạn | Tất cả thành phần được thanh toán; xác định lại trạng thái quá hạn |
| PP-03 | Khách hàng trả ít hơn tổng nghĩa vụ | Chỉ giảm nghĩa vụ theo số tiền đã phân bổ; phần còn lại tiếp tục theo dõi |
| PP-04 | Thứ tự phí, lãi, gốc được quy định | Phân bổ đúng thứ tự và đúng số tiền |
| PP-05 | Thứ tự gốc, lãi khác với ví dụ mặc định | Áp dụng hợp đồng thực tế, không áp dụng cứng một waterfall |
| PP-06 | Có nhiều kỳ quá hạn | Chọn kỳ theo thứ tự ưu tiên được quy định |
| PP-07 | Có chỉ định thanh toán kỳ cụ thể | Chỉ thực hiện nếu điều khoản/chính sách cho phép |
| PP-08 | Kỳ cũ nhất được thanh toán đủ | Xác định lại kỳ quá hạn cũ nhất kế tiếp |
| PP-09 | Thanh toán một phần vào kỳ cũ nhất | Giảm số tiền quá hạn nhưng giữ ngày đến hạn của phần còn thiếu |
| PP-10 | Thanh toán vào kỳ mới hơn trong khi kỳ cũ còn thiếu | Kỳ cũ vẫn quá hạn nếu quy tắc không cho phép chuyển phân bổ |
| PP-11 | Số dư quá hạn còn dương sau thanh toán | Không tự chuyển khoản vay về trong hạn |
| PP-12 | Tất cả nghĩa vụ quá hạn được thanh toán đủ | Cập nhật trạng thái và DPD theo quy tắc, không xóa lịch sử |
| PP-13 | DPD được tính ở ngày đến hạn | Áp dụng đúng quy ước DPD 0/1 của sản phẩm |
| PP-14 | Thanh toán một phần sau ngày đến hạn | DPD của phần nghĩa vụ còn thiếu không tự đặt lại |
| PP-15 | Có nhiều kỳ với ngày đến hạn khác nhau | DPD cấp kỳ và cấp khoản vay được tổng hợp đúng quy tắc |
| PP-16 | Tiền nhận chưa xác định được khoản vay | Đưa vào suspense; không giảm nghĩa vụ sai khoản |
| PP-17 | Tiền treo được xác minh và phân bổ | Chuyển khỏi suspense, giảm đúng nghĩa vụ và áp dụng ngày giá trị có căn cứ |
| PP-18 | Khách hàng thanh toán thừa | Xử lý phần thừa theo chỉ thị/hợp đồng; không tự chuyển sang nghĩa vụ khác |
| PP-19 | Thanh toán sau cut-off | Áp dụng đúng ngày giá trị và lịch xử lý của kênh |
| PP-20 | Thanh toán vào ngày nghỉ | Áp dụng đúng quy tắc ngày làm việc và ngày giá trị |
| PP-21 | Tiền được phân bổ vào gốc | Giảm dư nợ gốc đúng số tiền và ngày giá trị |
| PP-22 | Tiền được phân bổ vào lãi | Giảm lãi phải thu; không giảm gốc |
| PP-23 | Tiền được phân bổ vào phí | Giảm phí phải thu; không giảm gốc/lãi sai cách |
| PP-24 | Có lãi quá hạn/chậm trả | Phân bổ theo đúng thứ tự và không vốn hóa trái quy định |
| PP-25 | Có miễn/giảm lãi hoặc phí | Có quyết định và bút toán; tính lại nghĩa vụ theo ngày hiệu lực |
| PP-26 | Thanh toán từ tài khoản cùng ngân hàng | Ghi Nợ tiền gửi và Có đúng các khoản phải thu |
| PP-27 | Nhận chuyển khoản liên ngân hàng | Đối chiếu clearing, ngày nhận, ngày giá trị và tham chiếu |
| PP-28 | Trích nợ tự động không đủ tiền | Xử lý thu một phần/từ chối/thử lại theo quy tắc sản phẩm |
| PP-29 | Bên thu hộ báo đã nhận tiền | Chỉ cập nhật theo căn cứ quyết toán và thỏa thuận thu hộ |
| PP-30 | Một lệnh thanh toán bị gửi lại sau timeout | Tra cứu mã gốc; chỉ ghi nhận và phân bổ một lần |
| PP-31 | Hai khoản thanh toán độc lập cùng khoản vay | Ghi nhận cả hai theo hai mã riêng và phân bổ cộng dồn |
| PP-32 | Retry có mã thông điệp mới nhưng cùng chỉ thị gốc | Liên kết cùng giao dịch, không tạo khoản thu thứ hai |
| PP-33 | Hai khoản có cùng số tiền/tài khoản nguồn nhưng chỉ thị riêng | Không gộp nếu cả hai đều hợp lệ |
| PP-34 | Thanh toán chưa rõ kết quả | Giữ trạng thái pending/unknown và tra soát trước khi gửi lệnh mới |
| PP-35 | Tiền bị hoàn trước khi phân bổ | Không giảm nghĩa vụ; ghi nhận hoàn liên kết giao dịch gốc |
| PP-36 | Khoản thanh toán đã phân bổ bị đảo | Khôi phục đúng gốc/lãi/phí và tính lại quá hạn |
| PP-37 | Chỉ hoàn một phần thanh toán | Chỉ khôi phục phần nghĩa vụ tương ứng |
| PP-38 | Khách hàng đề nghị cơ cấu nhưng chưa được duyệt | Tiếp tục dùng lịch hiện hành; không tự dừng DPD |
| PP-39 | Quyết định cơ cấu có hiệu lực | Tạo lịch mới, lưu lịch cũ và cập nhật trạng thái theo ngày hiệu lực |
| PP-40 | Thanh toán một phần theo lịch cơ cấu | Phân bổ theo lịch/thứ tự mới; phần thiếu được theo dõi đúng |
| PP-41 | Nhiều kênh gửi thanh toán đồng thời | Không ghi giảm cùng một nghĩa vụ hai lần |
| PP-42 | Tổng tiền thanh toán vượt nghĩa vụ còn lại | Chỉ phân bổ đến số nghĩa vụ hợp lệ; phần thừa xử lý riêng |
| PP-43 | Đối soát tiền nhận cuối ngày | Tiền nhận khớp tiền phân bổ, tiền treo và tiền hoàn |
| PP-44 | Đối soát từng thành phần nghĩa vụ | Gốc/lãi/phí còn phải thu khớp số đầu, phát sinh, thu và điều chỉnh |
| PP-45 | Đối soát DPD | DPD theo nghĩa vụ quá hạn cũ nhất còn thiếu |
| PP-46 | Tiền nhận đúng hạn nhưng phân bổ chậm do nội bộ | Xác định ngày giá trị đúng căn cứ và sửa trạng thái nếu bị ghi sai |
| PP-47 | Khoản treo tồn quá thời hạn | Có mã tra soát, nguyên nhân, người phụ trách và hạn xử lý |
| PP-48 | Thanh toán một phần làm số tiền quá hạn giảm | Thông báo số nhận, phân bổ và số còn thiếu chính xác |
| PP-49 | Tải cao làm cập nhật chậm | Không trả trạng thái đã thanh toán khi chưa có xác nhận; không phân bổ trùng |
| PP-50 | Hồ sơ một khoản thanh toán | Truy vết được chỉ thị, tài khoản, ngày giá trị, phân bổ, bút toán và trạng thái trước/sau |

Một ca nghiệm thu cần có lịch trả nợ, thành phần nghĩa vụ, hợp đồng về thứ tự phân bổ, chỉ thị thanh toán, bằng chứng nhận tiền, ngày giá trị, bút toán, số tiền còn quá hạn và DPD trước/sau. Với retry, chứng minh một chỉ thị chỉ làm giảm nghĩa vụ một lần. Với hai khoản thanh toán độc lập, chứng minh hai chỉ thị riêng và hai lần phân bổ có tổng bằng số tiền thực nhận.

## 22. Những lỗi nghiệp vụ cần tránh

- Coi bất kỳ khoản tiền vào nào cũng là thanh toán khoản vay.
- Dùng số tiền nhận thay cho số tiền đã phân bổ.
- Chỉ lưu tổng nghĩa vụ mà không tách gốc, lãi và phí.
- Dùng một thứ tự phân bổ cho mọi sản phẩm dù hợp đồng khác nhau.
- Không xác định thứ tự giữa các kỳ quá hạn.
- Cho rằng thanh toán một phần tự động đưa khoản vay về trong hạn.
- Đặt lại DPD dù vẫn còn một thành phần quá hạn.
- Giữ DPD cũ sau khi nghĩa vụ quá hạn cũ nhất đã được tất toán mà không tính lại.
- Phân bổ tiền vào kỳ mới hơn khi kỳ cũ phải được ưu tiên.
- Dùng ngày khách hàng khởi tạo lệnh làm ngày giá trị khi chưa có căn cứ.
- Để tiền nhận đúng hạn treo do lỗi nội bộ rồi đánh dấu khách hàng quá hạn sai.
- Giảm gốc khi tiền thực tế được phân bổ vào lãi/phí.
- Gộp lãi quá hạn vào gốc khi chưa có quyền vốn hóa.
- Tự dùng tiền thừa cho khoản vay khác.
- Ghi nhận retry là một khoản thanh toán thứ hai.
- Gộp hai khoản thanh toán riêng vì cùng số tiền hoặc cùng tài khoản.
- Không khôi phục nghĩa vụ sau khi khoản thu bị đảo.
- Coi đề nghị cơ cấu là quyết định cơ cấu đã có hiệu lực.
- Không đối chiếu tiền nhận, suspense, phân bổ và hoàn trả cuối ngày.
- Dừng nhắc nợ chỉ vì khách hàng đã nộp một phần.

Thanh toán một phần chỉ làm giảm những thành phần nghĩa vụ mà khoản tiền được phân bổ hợp lệ. Số tiền quá hạn có thể giảm trong khi DPD vẫn tiếp tục tính từ ngày đến hạn của phần còn thiếu. Ngân hàng phải xác định đúng thứ tự phân bổ, ngày giá trị, trạng thái từng kỳ và tác động của hoàn/đảo; một chỉ thị gửi lại chỉ được ghi nhận một lần, còn các khoản thanh toán độc lập phải được ghi nhận riêng và cộng dồn chính xác.
