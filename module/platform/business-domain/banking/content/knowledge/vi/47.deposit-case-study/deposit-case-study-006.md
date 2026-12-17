# Lập bút toán rút trước hạn và khoản lãi cần điều chỉnh

Khi khách hàng tất toán hoặc rút một phần tiền gửi có kỳ hạn trước ngày đáo hạn, ngân hàng phải xác định số tiền gốc được trả, mức lãi khách hàng thực sự được hưởng theo điều khoản rút trước hạn, phần lãi đã trả hoặc đã trích trước cần điều chỉnh, và các bút toán làm thay đổi nghĩa vụ tiền gửi. Việc điều chỉnh phải dựa trên hợp đồng/sản phẩm đang áp dụng, ngày giá trị, phương pháp tính lãi và trạng thái thanh toán lãi. Không thể chỉ thay lãi suất trên hồ sơ tiền gửi rồi bỏ qua khoản lãi đã ghi có vào tài khoản thanh toán.

Một giao dịch rút trước hạn có ít nhất hai phần cần theo dõi riêng: giảm nghĩa vụ tiền gửi có kỳ hạn đối với phần gốc được rút và xác định nghĩa vụ lãi cuối cùng. Nếu lãi đã trả định kỳ cao hơn mức khách hàng được hưởng khi rút trước hạn, ngân hàng phải xác định phần chênh được phép thu hồi theo hợp đồng và quy định áp dụng. Nếu lãi mới chỉ được trích trước nhưng chưa trả, ngân hàng điều chỉnh khoản phải trả/lãi phải trả. Không ghi nợ tài khoản thanh toán hoặc tạo khoản phải thu khách hàng khi chưa có căn cứ hợp đồng, quyền thu và phê duyệt cần thiết.

## 1. Phân biệt đáo hạn, tất toán trước hạn và rút một phần

| Nghiệp vụ | Bản chất | Tác động chính |
|---|---|---|
| Tất toán đúng hạn | Khách hàng rút gốc khi đến ngày đáo hạn theo hợp đồng. | Trả gốc và lãi theo điều khoản đáo hạn; đóng hợp đồng nếu rút toàn bộ. |
| Tất toán toàn bộ trước hạn | Khách hàng yêu cầu rút toàn bộ gốc trước ngày đáo hạn. | Đóng hợp đồng; tính lại lãi theo quy tắc rút trước hạn; điều chỉnh lãi đã trả/đã trích. |
| Rút một phần trước hạn | Khách hàng rút một phần gốc, phần còn lại tiếp tục hoặc được tái lập theo sản phẩm. | Giảm gốc; xác định cách tính lãi cho phần rút và phần còn lại; có thể tạo hợp đồng mới. |
| Tất toán do sự kiện đặc biệt | Đóng trước hạn theo trường hợp được hợp đồng/chính sách cho phép. | Áp dụng điều khoản riêng và bằng chứng tương ứng; không mặc định dùng mức rút trước hạn thông thường. |

Không suy ra sản phẩm cho phép rút một phần chỉ vì hệ thống có thể nhập số tiền nhỏ hơn gốc. Phải kiểm tra điều khoản sản phẩm, số tiền tối thiểu còn lại, số lần rút, kỳ hạn còn lại và cách áp dụng lãi cho từng phần.

## 2. Hồ sơ tiền gửi cần kiểm tra trước khi lập bút toán

Trước khi tính lãi và hạch toán, cần xác định đúng hợp đồng tiền gửi và các sự kiện đã phát sinh.

| Nhóm thông tin | Dữ liệu cần xác minh |
|---|---|
| Hợp đồng | Deposit/Contract ID, sản phẩm, chi nhánh/kênh mở, trạng thái hợp đồng. |
| Chủ sở hữu | CIF, chủ tiền gửi, người đại diện/được ủy quyền và quyền yêu cầu tất toán. |
| Gốc | Số tiền gốc ban đầu, số dư gốc hiện tại, đồng tiền và các lần nộp/rút thêm nếu sản phẩm cho phép. |
| Kỳ hạn | Ngày mở, ngày bắt đầu tính lãi, ngày đáo hạn, kỳ hạn và lịch ngày nghỉ. |
| Lãi suất | Lãi suất trong hạn, lãi suất rút trước hạn, bậc lãi suất, điều kiện ưu đãi và lịch sử thay đổi. |
| Phương pháp tính | Actual/365, Actual/360, 30/360 hoặc quy tắc khác; cách tính ngày đầu/cuối và làm tròn. |
| Trả lãi | Trả cuối kỳ, trả đầu kỳ, trả định kỳ vào CASA hay nhập gốc/tái tục. |
| Lãi đã xử lý | Lãi đã trả, đã ghi có, đã trích trước, đã vốn hóa và khoản thuế/khấu trừ nếu có. |
| Tất toán | Ngày yêu cầu, ngày hiệu lực, lý do rút, số tiền rút, tài khoản nhận và chỉ thị khách hàng. |
| Quyền/hạn chế | Cầm cố, phong tỏa, đồng sở hữu, tranh chấp, lệnh tòa/cơ quan có thẩm quyền hoặc khoản vay bảo đảm. |

Phải đối chiếu số dư gốc trên hợp đồng với số dư nghĩa vụ tiền gửi trên sổ phụ/GL. Nếu hợp đồng đang cầm cố hoặc bị hạn chế, không thực hiện tất toán theo yêu cầu thông thường khi chưa giải quyết quyền của bên nhận bảo đảm hoặc căn cứ hạn chế.

## 3. Điều kiện chấp nhận yêu cầu rút trước hạn

Yêu cầu chỉ được thực hiện khi người yêu cầu có quyền, hợp đồng cho phép và các điều kiện sản phẩm được đáp ứng.

- Xác minh khách hàng/chủ sở hữu và người được ủy quyền.
- Kiểm tra Deposit ID, trạng thái hợp đồng và số dư gốc còn lại.
- Kiểm tra ngày yêu cầu so với ngày đáo hạn và điều khoản rút trước hạn.
- Kiểm tra có được rút toàn bộ hay một phần; có số tiền tối thiểu còn lại không.
- Kiểm tra tiền gửi có đang cầm cố, phong tỏa hoặc liên quan khoản vay/nghĩa vụ khác không.
- Xác nhận tài khoản nhận tiền và đồng tiền thanh toán.
- Xác định lãi đã trả/đã trích và cách xử lý phần chênh lệch.
- Kiểm tra phí, thuế/khấu trừ và phê duyệt theo ma trận áp dụng.

Nếu khách hàng chỉ yêu cầu rút gốc nhưng chưa xác nhận tài khoản nhận hoặc cách xử lý lãi đã trả, phải hoàn thiện xác nhận trước khi ghi sổ. Không tự đổi tài khoản nhận hoặc tự khấu trừ khoản phải thu ngoài điều khoản.

## 4. Xác định ngày tính lãi và ngày hiệu lực rút

Ngày khách hàng gửi yêu cầu, ngày ngân hàng phê duyệt, ngày hạch toán và ngày giá trị có thể khác nhau. Tiền gửi phải được tính lãi đến ngày hiệu lực theo điều khoản sản phẩm và lịch ngân hàng.

| Mốc ngày | Ý nghĩa |
|---|---|
| Ngày mở/ngày bắt đầu tính lãi | Mốc bắt đầu kỳ tính lãi theo hợp đồng. |
| Ngày khách hàng yêu cầu | Ngày/giờ khách hàng gửi chỉ thị rút. |
| Ngày chấp thuận | Ngày yêu cầu được xác minh/phê duyệt. |
| Ngày hiệu lực rút/value date | Ngày gốc được giảm và lãi được chốt theo điều khoản. |
| Ngày hạch toán | Ngày các bút toán tất toán/điều chỉnh được ghi sổ. |
| Ngày thanh toán | Ngày tiền thực được ghi có vào tài khoản nhận. |

Ví dụ, khách hàng yêu cầu lúc 23:50 sau cut-off nhưng ngân hàng xử lý vào ngày nghiệp vụ kế tiếp. Ngày tính lãi đến hết ngày yêu cầu hay đến ngày xử lý phải theo điều khoản sản phẩm, không tự chọn ngày có lợi cho một bên. Nếu ngày hiệu lực khác ngày hạch toán, phải lưu cả hai và giải thích ảnh hưởng lãi.

## 5. Xác định mức lãi được hưởng khi rút trước hạn

Mức lãi rút trước hạn được xác định theo hợp đồng và biểu lãi suất có hiệu lực cho sản phẩm, loại khách hàng, đồng tiền và thời điểm mở tiền gửi. Không tự giả định mọi khoản tiền gửi đều được hưởng cùng một mức lãi suất không kỳ hạn.

Các trường hợp thường gặp:

| Cơ chế sản phẩm | Cách xác định |
|---|---|
| Áp dụng lãi suất rút trước hạn cố định | Dùng mức đã thỏa thuận trong hợp đồng cho phần rút trước hạn. |
| Áp dụng lãi suất không kỳ hạn tại thời điểm rút | Dùng đúng biểu lãi suất và điều kiện có hiệu lực theo hợp đồng. |
| Rút một phần, phần còn lại giữ kỳ hạn | Phần rút có thể chịu mức rút trước hạn; phần còn lại tiếp tục hưởng lãi theo điều khoản nếu sản phẩm cho phép. |
| Rút một phần, phần còn lại tái lập kỳ hạn | Phần còn lại được tạo thành hợp đồng/khoản tiền gửi mới theo chỉ thị và lãi suất được chấp thuận. |
| Trường hợp đặc biệt | Dùng điều khoản riêng, bằng chứng và phê duyệt tương ứng. |

Nếu lãi suất áp dụng thay đổi theo ngày rút hoặc bậc số dư, cần lưu phiên bản biểu lãi suất và dữ liệu đầu vào để tái lập phép tính. Không dùng biểu lãi suất hiện tại để tính lại một hợp đồng cũ nếu hợp đồng quy định mức khác.

## 6. Công thức tính lãi và quy tắc làm tròn

Với phương pháp lãi đơn theo số ngày thực tế, công thức minh họa:

\[
Interest = Principal \times AnnualRate \times \frac{EligibleDays}{DayCountBasis}
\]

Trong đó:

- `Principal` là số dư gốc đủ điều kiện tính lãi trong từng khoảng thời gian.
- `AnnualRate` là lãi suất áp dụng cho khoảng thời gian đó.
- `EligibleDays` là số ngày được tính theo quy tắc ngày đầu/ngày cuối của hợp đồng.
- `DayCountBasis` là 365, 360 hoặc mẫu số khác theo sản phẩm.

Nếu gốc hoặc lãi suất thay đổi trong kỳ, phải chia thành các khoảng tính riêng. Với lãi nhập gốc, lãi kép, bậc thang hoặc phương pháp 30/360, dùng công thức và lịch tính theo điều khoản thực tế.

Quy tắc làm tròn phải xác định ở cấp sản phẩm: làm tròn từng ngày, từng kỳ hay chỉ làm tròn tổng cuối cùng; làm tròn đến đồng hay đơn vị tiền nhỏ nhất; xử lý số lẻ khi chia kỳ. Không làm tròn từng bước theo cách khiến tổng lãi khác kết quả hợp đồng.

## 7. Ví dụ dữ kiện: tiền gửi trả lãi định kỳ, rút toàn bộ trước hạn

Tình huống minh họa dùng giả định rõ ràng để lập bút toán. Các con số không phải biểu lãi suất chung cho mọi ngân hàng.

| Thuộc tính | Dữ kiện giả định |
|---|---:|
| Deposit ID | TD-2026-061-0088 |
| Gốc ban đầu và gốc hiện tại | 200.000.000 VND |
| Ngày bắt đầu tính lãi | 01/06/2026 |
| Ngày đáo hạn | 01/06/2027 |
| Lãi suất trong hạn | 6,00%/năm |
| Lãi suất rút trước hạn theo hợp đồng | 0,20%/năm |
| Phương pháp ngày | Actual/365, giả định 197 ngày đủ điều kiện từ ngày bắt đầu đến ngày hiệu lực rút |
| Cách trả lãi | Trả định kỳ vào CASA; đã trả 6 kỳ theo lịch sản phẩm, tổng cộng 6.000.000 VND |
| Lãi đã trích trước theo lãi suất trong hạn | Tổng lãi theo accrual 6.476.712 VND, trong đó 6.000.000 đã trả và 476.712 còn phải trả |
| Ngày rút toàn bộ | 15/12/2026 |
| Phí tất toán | Giả định không có |
| Thuế/khấu trừ | Giả định không phát sinh trong ví dụ; thực tế theo quy định/sản phẩm áp dụng |

Khách hàng yêu cầu tất toán toàn bộ TD-2026-061-0088 vào ngày 15/12/2026. Hợp đồng quy định nếu rút trước hạn thì toàn bộ thời gian được tính lại theo lãi suất 0,20%/năm. Lãi đã trả định kỳ được tính vào số lãi đã nhận; phần vượt quyền hưởng được thu hồi nếu điều khoản và căn cứ pháp lý cho phép.

## 8. Tính lãi cuối cùng trong ví dụ

Lãi theo lãi suất rút trước hạn:

\[
200.000.000 \times 0,20\% \times \frac{197}{365}
= 215.890,41 \approx 215.890\ VND
\]

Lãi đã trích theo lãi suất trong hạn:

\[
200.000.000 \times 6,00\% \times \frac{197}{365}
= 6.476.712,33 \approx 6.476.712\ VND
\]

Phân tích khoản lãi:

| Khoản mục | Số tiền |
|---|---:|
| Lãi cuối cùng khách hàng được hưởng theo rút trước hạn | 215.890 VND |
| Lãi đã trả vào CASA | 6.000.000 VND |
| Phần lãi đã trả vượt quyền hưởng | 5.784.110 VND |
| Lãi đã trích nhưng chưa trả theo lãi suất trong hạn | 476.712 VND |
| Tổng phần giảm chi phí lãi so với accrual ban đầu | 6.260.822 VND |

Phép kiểm tra:

\[
6.000.000 - 5.784.110 = 215.890\ VND
\]

Sau điều chỉnh, khách hàng giữ lại ròng 215.890 VND tiền lãi cho toàn bộ thời gian. Khoản 476.712 VND chưa trả được xóa khỏi lãi phải trả; khoản 5.784.110 VND đã trả vượt phải được thu hồi hoặc ghi nhận theo phương án xử lý được phép. Không được cộng cả 215.890 VND vào CASA lần nữa vì quyền hưởng đã được đáp ứng qua phần lãi đã trả ròng sau thu hồi.

## 9. Phân biệt lãi đã trả, lãi phải trả và lãi đã trích trước

Đây là điểm quyết định bút toán điều chỉnh. Phải xác định trạng thái của từng khoản lãi trước khi tính số tiền cần ghi thêm/ghi giảm.

| Trạng thái lãi | Ý nghĩa | Cách xử lý khi rút trước hạn |
|---|---|---|
| Lãi đã trả | Đã ghi có vào tài khoản thanh toán hoặc đã chi cho khách hàng. | So với quyền hưởng cuối cùng; thu hồi phần vượt nếu có căn cứ, hoặc xử lý theo điều khoản. |
| Lãi đã ghi có nhưng chưa sử dụng | Tiền đã nằm trong CASA của khách hàng. | Vẫn là lãi đã trả; không tự coi là lãi chưa trả chỉ vì chưa rút tiền mặt. |
| Lãi phải trả | Đã xác định nghĩa vụ nhưng chưa thanh toán. | Điều chỉnh giảm/tăng khoản phải trả theo lãi cuối cùng. |
| Lãi trích trước (accrued) | Chi phí lãi được ghi nhận theo thời gian nhưng chưa đến kỳ trả. | Đảo phần accrual vượt quyền hưởng và ghi nhận lại lãi cuối cùng. |
| Lãi nhập gốc | Lãi đã được vốn hóa vào gốc theo điều khoản. | Xác định phần vốn hóa có được tính lại hay phải tách gốc/lãi theo hợp đồng. |
| Lãi đã khấu trừ thuế/thuế đã nộp | Khoản thuế đã xử lý theo nghĩa vụ áp dụng. | Điều chỉnh theo quy định thuế; không tự coi khoản thuế đã nộp là tiền có thể thu hồi từ khách hàng. |

Không được ghi một bút toán đảo lãi tổng mà không biết phần nào đã trả, phần nào còn phải trả và phần nào đã nhập gốc. Làm như vậy có thể khiến CASA bị ghi nợ sai hoặc nghĩa vụ tiền gửi bị giảm hai lần.

## 10. Bút toán gốc trước khi điều chỉnh

Giả định ngân hàng đã trích nhận chi phí lãi 6.476.712 VND cho 197 ngày theo lãi suất trong hạn; đã trả 6.000.000 VND vào CASA và còn 476.712 VND lãi phải trả.

### 10.1. Ghi nhận accrual lãi trong hạn

```text
Nợ: Chi phí lãi tiền gửi                         6.476.712
  Có: Lãi tiền gửi phải trả                      6.476.712
```

### 10.2. Trả 6 kỳ lãi theo lịch sản phẩm vào CASA

```text
Nợ: Lãi tiền gửi phải trả                        6.000.000
  Có: Tiền gửi thanh toán khách hàng (CASA)       6.000.000
```

Sau hai bút toán, số dư lãi phải trả còn 476.712 VND. Số dư gốc tiền gửi có kỳ hạn vẫn là 200.000.000 VND.

## 11. Bút toán điều chỉnh khi rút trước hạn trong ví dụ

Khi hợp đồng được xác nhận rút trước hạn với lãi suất 0,20%/năm, tổng chi phí lãi cuối cùng chỉ còn 215.890 VND.

### 11.1. Đảo phần lãi đã trích nhưng chưa trả

```text
Nợ: Lãi tiền gửi phải trả                          476.712
  Có: Chi phí lãi tiền gửi                         476.712
```

Sau bút toán này, khoản lãi phải trả theo lãi suất trong hạn được xóa. Chi phí lãi đã ghi nhận còn 6.000.000 VND, tương ứng phần đã trả.

### 11.2. Thu hồi phần lãi đã trả vượt quyền hưởng

Phần vượt là 6.000.000 - 215.890 = 5.784.110 VND. Nếu hợp đồng cho phép thu hồi và có căn cứ ghi nợ CASA:

```text
Nợ: Tiền gửi thanh toán khách hàng (CASA)         5.784.110
  Có: Chi phí lãi tiền gửi                        5.784.110
```

Sau điều chỉnh, chi phí lãi ròng còn 215.890 VND. Nếu CASA không đủ tiền, không tự ghi âm tài khoản hoặc tạo khoản phải thu ngoài quyền thu; xử lý theo điều khoản, thỏa thuận, chính sách và phê duyệt. Có thể theo dõi khoản phải thu chỉ khi ngân hàng có căn cứ hợp lệ để ghi nhận.

### 11.3. Trả lại gốc tiền gửi vào CASA

```text
Nợ: Tiền gửi có kỳ hạn khách hàng                 200.000.000
  Có: Tiền gửi thanh toán khách hàng (CASA)       200.000.000
```

Bút toán giảm nghĩa vụ tiền gửi có kỳ hạn và tăng nghĩa vụ tiền gửi thanh toán. Không ghi nhận thêm 200 triệu là thu nhập hoặc dòng tiền mới của ngân hàng; đây là chuyển đổi nghĩa vụ tiền gửi giữa hai loại tài khoản của khách hàng.

Trong ví dụ này, sau khi thu hồi lãi vượt và chuyển gốc, CASA tăng ròng 200.000.000 - 5.784.110 = 194.215.890 VND tại thời điểm tất toán. Khách hàng đã nhận 6.000.000 VND lãi trước đó; sau thu hồi, tổng lợi ích lãi ròng là 215.890 VND.

## 12. Trường hợp lãi chưa trả, chỉ mới trích trước

Nếu sản phẩm trả lãi cuối kỳ và chưa có khoản lãi nào được ghi có cho khách hàng, không có khoản phải thu lãi đã trả vượt. Cần đảo accrual cũ và ghi nhận accrual cuối cùng.

Giả sử cùng dữ kiện 200 triệu, 197 ngày, 6% trong hạn và 0,20% rút trước hạn:

### 12.1. Đảo accrual theo lãi suất trong hạn

```text
Nợ: Lãi tiền gửi phải trả                        6.476.712
  Có: Chi phí lãi tiền gửi                       6.476.712
```

### 12.2. Ghi nhận lãi cuối cùng theo rút trước hạn

```text
Nợ: Chi phí lãi tiền gửi                           215.890
  Có: Lãi tiền gửi phải trả                        215.890
```

### 12.3. Thanh toán gốc và lãi

```text
Nợ: Tiền gửi có kỳ hạn khách hàng               200.000.000
Nợ: Lãi tiền gửi phải trả                           215.890
  Có: Tiền gửi thanh toán khách hàng (CASA)     200.215.890
```

Sau thanh toán, hợp đồng tiền gửi có kỳ hạn được tất toán; lãi phải trả bằng 0. Không được vừa đảo accrual cũ, vừa giữ nguyên lãi phải trả cũ, vừa ghi thêm lãi mới vì sẽ trả trùng.

## 13. Trường hợp lãi đã nhập gốc hoặc tái tục tự động

Nếu lãi đã được nhập gốc hoặc hợp đồng đã tái tục, phải xác định giao dịch nào đã hoàn tất và khoản tiền nào đang thuộc hợp đồng hiện tại.

| Trạng thái | Cách xử lý |
|---|---|
| Lãi nhập gốc theo kỳ | Tách phần gốc ban đầu và lãi vốn hóa; áp dụng điều khoản rút trước hạn cho tổng số dư hoặc từng cấu phần theo sản phẩm. |
| Tái tục cả gốc và lãi | Xác định hợp đồng/kỳ mới, ngày hiệu lực tái tục và quyền rút trong kỳ mới. |
| Tái tục gốc, trả lãi ra CASA | Gốc tiếp tục kỳ mới; lãi đã trả được xem là khoản đã thanh toán và điều chỉnh theo điều khoản. |
| Lãi đã ghi có nhưng chưa rút khỏi CASA | Vẫn là lãi đã trả; không coi là accrual chưa thanh toán. |
| Tái tục tự động nhưng khách hàng yêu cầu dừng | Xác định yêu cầu có đến trước/sau thời điểm tái tục và quy tắc hủy kỳ mới. |

Không sửa hợp đồng cũ thành như thể chưa tái tục nếu hệ thống đã tạo hợp đồng mới và ghi bút toán. Nếu cần hủy tái tục, phải xử lý hợp đồng mới theo trạng thái, ngày giá trị và bút toán riêng.

## 14. Rút một phần trước hạn

Rút một phần phức tạp hơn tất toán toàn bộ vì phải xác định phần gốc còn lại có tiếp tục hưởng lãi suất ban đầu hay không.

Các mô hình sản phẩm có thể gồm:

- Phần rút chịu lãi suất rút trước hạn; phần còn lại tiếp tục kỳ hạn/lãi suất ban đầu.
- Toàn bộ khoản tiền gửi bị áp dụng lãi suất rút trước hạn sau khi rút một phần.
- Phần còn lại được đóng hợp đồng cũ và mở hợp đồng mới với kỳ hạn/lãi suất khác.
- Chỉ cho phép rút một phần vào một số thời điểm hoặc khi phần còn lại đạt số dư tối thiểu.

Hệ thống và hồ sơ phải thể hiện số gốc trước rút, số gốc rút, số gốc còn lại, lãi tương ứng từng phần, hợp đồng tiếp tục/mới và phí nếu có. Không lấy toàn bộ lãi đã tích lũy rồi áp một mức cho toàn bộ gốc nếu điều khoản yêu cầu phân chia phần rút và phần còn lại.

### 14.1. Ví dụ rút một phần theo cơ chế phần còn lại tiếp tục

Giả định khoản tiền gửi 200 triệu; khách hàng rút 80 triệu trước hạn. Sản phẩm cho phép phần 80 triệu chịu lãi suất rút trước hạn 0,20%/năm; phần 120 triệu tiếp tục hưởng lãi suất/kỳ hạn ban đầu. Số ngày đủ điều kiện là 197 ngày, Actual/365.

| Phần | Gốc | Lãi suất áp dụng | Cách xử lý |
|---|---:|---:|---|
| Rút trước hạn | 80.000.000 | 0,20%/năm | Tính lãi đến ngày rút và thanh toán phần được hưởng. |
| Còn lại | 120.000.000 | 6,00%/năm theo giả định | Tiếp tục hợp đồng/kỳ hạn nếu sản phẩm cho phép. |

Lãi trên phần rút:

\[
80.000.000 \times 0,20\% \times \frac{197}{365}
= 86.356\ VND\ (làm\ tròn)
\]

Số gốc còn lại 120 triệu tiếp tục được theo dõi riêng. Không tất toán toàn bộ hợp đồng nếu khách hàng chỉ rút một phần và sản phẩm cho phép duy trì phần còn lại.

## 15. Bút toán khi rút một phần

Giả sử rút 80 triệu từ tiền gửi có kỳ hạn 200 triệu, phần còn lại 120 triệu tiếp tục. Bút toán gốc minh họa:

```text
Nợ: Tiền gửi có kỳ hạn khách hàng                  80.000.000
  Có: Tiền gửi thanh toán khách hàng (CASA)        80.000.000
```

Nếu lãi cuối cùng cho phần rút là 86.356 VND và chưa được trả:

```text
Nợ: Chi phí lãi tiền gửi                               86.356
  Có: Tiền gửi thanh toán khách hàng (CASA)             86.356
```

Nếu trước đó đã trích lãi theo lãi suất trong hạn cho toàn bộ gốc, cần tính lại phần lãi liên quan theo mô hình sản phẩm. Phần accrual của 80 triệu được điều chỉnh theo lãi rút trước hạn; phần accrual của 120 triệu tiếp tục được giữ nếu điều khoản cho phép tiếp tục hưởng lãi suất ban đầu. Không đảo toàn bộ lãi của hợp đồng nếu chỉ có một phần gốc bị rút.

## 16. Phân biệt khoản lãi phải điều chỉnh với khoản gốc phải hoàn

Rút trước hạn làm thay đổi cả nghĩa vụ gốc và nghĩa vụ lãi, nhưng hai phần phải được tính và hạch toán riêng.

| Khoản mục | Nguồn xác định | Cách xử lý |
|---|---|---|
| Gốc tiền gửi | Số dư hợp đồng và sổ phụ | Giảm đúng phần gốc rút/tất toán. |
| Lãi cuối cùng | Lãi suất rút trước hạn, số dư gốc, số ngày, phương pháp tính | Ghi nhận nghĩa vụ lãi theo kết quả cuối. |
| Lãi đã trả vượt | Lãi đã ghi có/chi trả trừ lãi cuối cùng được hưởng | Thu hồi nếu có căn cứ hoặc xử lý theo điều khoản; không nhầm với giảm gốc. |
| Lãi trích chưa trả vượt | Accrual cũ trừ accrual cuối cùng | Đảo phần phải trả thừa. |
| Phí tất toán | Biểu phí/hợp đồng | Hạch toán riêng, nêu rõ bên chịu và thời điểm thu. |
| Thuế/khấu trừ | Quy định áp dụng và hồ sơ khách hàng | Hạch toán theo nghĩa vụ; không gộp vào lãi ròng thiếu giải thích. |

Không khấu trừ lãi đã trả vượt vào gốc nếu hợp đồng không quy định hoặc không có căn cứ. Không giảm nghĩa vụ gốc để bù một khoản lãi cần thu hồi.

## 17. Xử lý phí, thuế và các khoản khấu trừ

Phí tất toán trước hạn, thuế/khấu trừ và các nghĩa vụ khác phải được xác định theo sản phẩm và quy định có hiệu lực. Ví dụ trong bài giả định không có phí và thuế để tập trung vào lãi; thực tế phải kiểm tra riêng.

| Khoản mục | Kiểm tra |
|---|---|
| Phí tất toán trước hạn | Sản phẩm có thu không, mức phí, thời điểm áp dụng và bên chịu phí. |
| Phí chuyển tiền | Tài khoản nhận, kênh thanh toán, biểu phí và thỏa thuận. |
| Thuế/khấu trừ lãi | Đối tượng khách hàng, loại sản phẩm, đồng tiền và quy định thuế hiện hành. |
| Khoản nợ được phép khấu trừ | Hợp đồng, ủy quyền, lệnh hợp lệ và thứ tự ưu tiên. |
| Phạt/chi phí khác | Căn cứ hợp đồng và phê duyệt; không tự tạo khoản phí mới. |

Phải hiển thị bảng tính tiền ròng: gốc được trả + lãi được hưởng - khoản thu hồi hợp lệ - phí/thuế hợp lệ = số tiền thanh toán. Từng cấu phần có tài khoản kế toán và mã tham chiếu riêng.

## 18. Tác động đến số dư khách hàng và sổ cái

Khi tất toán, nghĩa vụ tiền gửi có kỳ hạn giảm; tài khoản nhận tăng theo số tiền thực trả. Chi phí lãi cuối cùng được điều chỉnh riêng.

| Sự kiện | Tiền gửi có kỳ hạn | CASA | Chi phí lãi/GL |
|---|---:|---:|---|
| Trước tất toán | Gốc 200 triệu | Đã nhận 6 triệu lãi định kỳ | Đã ghi nhận accrual 6.476.712 |
| Đảo accrual chưa trả | Không đổi | Không đổi | Giảm 476.712 chi phí lãi; giảm lãi phải trả tương ứng |
| Thu hồi lãi đã trả vượt | Không đổi | Giảm 5.784.110 | Giảm chi phí lãi tương ứng nếu được phép ghi nhận |
| Trả gốc | Giảm 200 triệu | Tăng 200 triệu | Không phải thu nhập/chi phí |
| Kết quả cuối | Hợp đồng đóng, gốc bằng 0 | Tăng ròng 194.215.890 tại thời điểm tất toán | Chi phí lãi ròng 215.890 |

Số dư khả dụng CASA chỉ tăng/giảm theo bút toán thực tế và các khoản giữ/phong tỏa khác. Nếu CASA có khoản giữ, số tiền được ghi có không đồng nghĩa toàn bộ khả dụng ngay. Nếu khoản thu hồi lãi vượt chưa được phép thực hiện, phải thể hiện nghĩa vụ chờ xử lý và không tự tạo số dư âm.

## 19. Điều kiện phê duyệt và phân tách vai trò

Rút trước hạn có thể ảnh hưởng lợi ích tài chính của khách hàng và chi phí lãi của ngân hàng. Phê duyệt phải theo sản phẩm, số tiền, ngoại lệ và quyền tài khoản.

| Vai trò | Trách nhiệm |
|---|---|
| Người yêu cầu/chủ tiền gửi | Xác nhận tất toán/rút một phần, ngày hiệu lực và tài khoản nhận. |
| Maker/nhân viên lập | Nhập yêu cầu, dữ liệu tính lãi và tài khoản nhận. |
| Checker | Kiểm tra hợp đồng, số dư gốc, ngày, lãi suất và phép tính. |
| Approver | Duyệt ngoại lệ, số tiền, khoản thu hồi lãi đã trả hoặc khoản khấu trừ theo thẩm quyền. |
| Operations | Thực hiện bút toán sau khi đủ điều kiện/phê duyệt. |
| Accounting/GL control | Kiểm tra tài khoản hạch toán, accrual, reversal và đối chiếu. |

Người lập không tự phê duyệt nếu chính sách yêu cầu maker-checker. Thay đổi số tiền rút, ngày hiệu lực, lãi suất áp dụng hoặc tài khoản nhận sau khi duyệt phải được đánh giá lại và duyệt lại khi ảnh hưởng trọng yếu.

## 20. Trạng thái xử lý tất toán trước hạn

| Trạng thái | Ý nghĩa | Tác động |
|---|---|---|
| Draft | Yêu cầu mới, chưa gửi duyệt. | Chưa đổi gốc/lãi; có thể sửa theo quyền. |
| Pending verification | Chờ xác minh chủ thể/hợp đồng. | Chưa hạch toán tất toán. |
| Pending approval | Chờ duyệt lãi, phí hoặc ngoại lệ. | Không ghi sổ trước khi đủ duyệt. |
| Approved | Đủ phê duyệt. | Sẵn sàng kiểm tra lại điều kiện thực hiện. |
| Calculated | Đã chốt gốc/lãi/phí/thuế theo phiên bản dữ liệu. | Lưu snapshot phép tính và phiên bản biểu lãi suất. |
| Posting pending | Đang chờ ghi bút toán. | Không tạo giao dịch tất toán thứ hai. |
| Posted | Bút toán gốc/lãi/điều chỉnh đã ghi sổ. | Cập nhật số dư và trạng thái hợp đồng. |
| Paid | Tiền đã ghi có tài khoản nhận theo kết quả thanh toán. | Hoàn tất nghĩa vụ thanh toán theo quy tắc. |
| Rejected/cancelled | Yêu cầu bị từ chối/hủy trước ghi sổ. | Không giảm gốc; giải phóng khoản giữ nếu có. |
| Unknown | Timeout hoặc chưa xác định bút toán/thanh toán đã hoàn tất chưa. | Tra cứu mã gốc trước khi gửi lại hoặc mở yêu cầu mới. |

Không chuyển trạng thái `Paid` chỉ vì bút toán đã được tạo nếu tài khoản nhận chưa được ghi có theo định nghĩa sản phẩm. Không chuyển `Cancelled` nếu bút toán đã ghi; khi đó cần quy trình đảo/hoàn phù hợp.

## 21. Phân biệt retry một yêu cầu tất toán với hai yêu cầu độc lập

Khách hàng có thể bấm xác nhận lại vì ứng dụng không nhận được phản hồi. Ngân hàng phải nhận diện cùng một ý định rút tiền để tránh tất toán hai lần.

| Tiêu chí | Retry cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Ý định | Một lần tất toán/rút tiền được gửi lại. | Hai chỉ thị riêng, ví dụ rút một phần rồi sau đó yêu cầu rút phần còn lại. |
| Request ID/idempotency key | Cùng mã gốc và cùng nội dung. | Hai mã gốc riêng, có xác nhận riêng. |
| Deposit ID | Cùng hợp đồng gốc. | Có thể cùng hợp đồng nhưng phần gốc/ngày và ý định khác nhau. |
| Gốc được giảm | Chỉ một lần cho cùng ý định. | Mỗi yêu cầu giảm phần gốc riêng nếu hợp đồng còn số dư và cho phép. |
| Lãi điều chỉnh | Chỉ tính/ghi nhận một lần cho yêu cầu gốc. | Tính theo số dư và thời gian còn lại sau yêu cầu trước. |
| Bút toán | Một bộ bút toán tất toán/điều chỉnh. | Mỗi yêu cầu có bộ bút toán và tham chiếu riêng. |

Không coi hai yêu cầu là độc lập chỉ vì message ID khác nhau. Cũng không gộp hai chỉ thị riêng thành retry chỉ vì cùng Deposit ID. Phải đối chiếu Request ID, nội dung khách hàng xác nhận, số tiền rút, thời điểm, trạng thái hợp đồng và bút toán đã ghi.

## 22. Ví dụ phân biệt retry và hai lần rút hợp lệ

Tiền gửi TD-2026-061-0088 có gốc 200 triệu.

- Khách hàng gửi yêu cầu `WD-001` tất toán toàn bộ 200 triệu. Ngân hàng đã ghi bút toán nhưng ứng dụng timeout; khách hàng gửi lại cùng `WD-001`. Ngân hàng trả trạng thái giao dịch gốc; không tất toán thêm 200 triệu, không tính lãi thêm và không tạo bút toán thứ hai.
- Sau khi một yêu cầu rút một phần `WD-002` đã hoàn tất, hợp đồng còn gốc 120 triệu. Khách hàng sau đó tạo `WD-003` để rút 50 triệu còn lại theo chỉ thị mới. Đây là yêu cầu độc lập; kiểm tra số dư gốc còn lại, điều kiện sản phẩm, ngày rút và lãi tương ứng.

Nếu `WD-001` là tất toán toàn bộ đã hoàn tất, yêu cầu mới trên cùng hợp đồng phải bị từ chối do hợp đồng đã đóng, trừ khi đó là yêu cầu tra soát/điều chỉnh chứ không phải rút gốc lần hai.

## 23. Xử lý timeout và kết quả chưa rõ

Timeout sau khi khách hàng xác nhận rút trước hạn không chứng minh yêu cầu thất bại. Ngân hàng có thể đã ghi giảm gốc hoặc đã ghi có CASA nhưng phản hồi chưa về kênh.

Quy trình:

1. Tra cứu Request ID/idempotency key và Deposit ID.
2. Kiểm tra trạng thái hợp đồng và số dư gốc hiện tại.
3. Kiểm tra mã bút toán giảm gốc, điều chỉnh lãi và Journal ID.
4. Kiểm tra CASA nhận tiền, số tiền ghi có/ghi nợ thu hồi lãi và trạng thái thanh toán.
5. Nếu đã xử lý, trả trạng thái gốc cho kênh gửi lại.
6. Nếu chắc chắn chưa có bút toán/tiền đi và yêu cầu vẫn còn hiệu lực, mới cho phép gửi lại theo cùng mã gốc.
7. Nếu chưa rõ, giữ trạng thái `Unknown`, chuyển tra soát và không tạo yêu cầu tất toán mới bằng mã khác.

Không mở lại hợp đồng đã tất toán chỉ vì ứng dụng không nhận được phản hồi. Không giải phóng hold hoặc hoàn lại gốc khi chưa xác định bút toán đã ghi hay chưa.

## 24. Điều chỉnh khi tài khoản nhận không đủ tiền để thu hồi lãi

Nếu lãi đã trả định kỳ cao hơn quyền hưởng cuối cùng, việc thu hồi phụ thuộc hợp đồng và căn cứ pháp lý. Phải tách số tiền được phép thu với số tiền chưa thể thu.

| Tình huống | Xử lý |
|---|---|
| CASA đủ số dư khả dụng và có quyền ghi nợ | Thu hồi phần vượt theo đúng điều khoản, thông báo và phê duyệt. |
| CASA có số dư nhưng đang bị giữ/phong tỏa | Không coi số dư sổ cái là khả dụng; xử lý theo quyền và thứ tự ưu tiên. |
| CASA không đủ tiền | Không tự ghi âm; theo dõi khoản phải thu chỉ khi có căn cứ hợp lệ, hoặc xử lý theo chính sách khác. |
| Khách hàng không đồng ý khoản thu hồi | Chuyển quy trình khiếu nại/tranh chấp; giữ bằng chứng cách tính và điều khoản. |
| Khoản lãi chưa trả lớn hơn phần được hưởng | Giảm lãi phải trả/accrual; không tạo khoản phải thu khách hàng. |

Không bù khoản lãi phải thu vào gốc tiền gửi nếu không có quyền khấu trừ. Nếu ngân hàng quyết định miễn/giảm khoản thu hồi, cần ghi nhận quyết định và bút toán chi phí/điều chỉnh theo thẩm quyền, không thay đổi lịch sử số lãi đã trả.

## 25. Tài khoản bị cầm cố, phong tỏa hoặc có nhiều chủ thể

Trước tất toán phải xác định quyền đối với khoản tiền gửi. Tiền gửi có thể là tài sản bảo đảm, thuộc đồng sở hữu hoặc bị hạn chế theo căn cứ hợp lệ.

| Trường hợp | Điều kiện cần xử lý |
|---|---|
| Tiền gửi cầm cố khoản vay | Xác định dư nợ, quyền của bên nhận bảo đảm và thủ tục giải chấp/thu nợ. |
| Phong tỏa một phần/toàn bộ | Kiểm tra phạm vi, thời điểm và cơ quan/người có thẩm quyền. |
| Đồng sở hữu | Kiểm tra quy tắc chữ ký/chấp thuận của các chủ sở hữu. |
| Người đại diện/ủy quyền | Xác minh phạm vi và hiệu lực ủy quyền đối với tất toán trước hạn. |
| Người gửi tiền đã mất/năng lực hành vi thay đổi | Thực hiện theo hồ sơ thừa kế/đại diện và quy định áp dụng. |
| Tranh chấp | Tạm dừng xử lý phần bị tranh chấp cho đến khi có căn cứ giải quyết. |

Không trả toàn bộ gốc/lãi cho một người chỉ vì họ khởi tạo yêu cầu nếu hồ sơ quyền sở hữu yêu cầu đồng ý hoặc phê duyệt khác.

## 26. Điều chỉnh lãi khi có nhiều kỳ hoặc nhiều mức lãi suất

Một hợp đồng có thể thay đổi lãi suất, gốc hoặc trạng thái trong kỳ. Phải chia kỳ tính lãi theo từng khoảng có cùng số dư và mức lãi.

| Sự kiện | Cách chia kỳ |
|---|---|
| Thay đổi lãi suất theo thỏa thuận | Tính từng khoảng theo mức có hiệu lực và ngày áp dụng. |
| Nộp thêm gốc được phép | Tách khoảng trước/sau ngày tăng gốc. |
| Rút một phần trước hạn | Tách phần gốc rút và phần gốc còn lại theo cơ chế sản phẩm. |
| Tái tục | Kết thúc kỳ cũ, tạo kỳ/hợp đồng mới với ngày và lãi suất mới. |
| Thay đổi phương thức trả lãi | Xác định khoản đã trả, khoản phải trả và thời điểm chuyển đổi. |

Không tính lại toàn bộ lịch sử bằng lãi suất hiện tại nếu lãi suất đã thay đổi trong kỳ. Hồ sơ tính lãi phải giữ bảng khoảng thời gian, số dư, lãi suất, số ngày, mẫu số và số lãi từng khoảng.

## 27. Bảng tính và bằng chứng giải thích khoản lãi điều chỉnh

Hồ sơ tất toán cần có bảng tính để khách hàng, kiểm soát viên và kế toán có thể kiểm tra lại.

| Trường | Nội dung |
|---|---|
| Deposit ID | Hợp đồng tiền gửi được tất toán/rút một phần. |
| Principal before/after | Gốc trước rút, gốc rút và gốc còn lại. |
| Date range | Ngày bắt đầu, ngày hiệu lực rút và số ngày được tính. |
| Day-count basis | Actual/365, Actual/360 hoặc phương pháp hợp đồng. |
| Rate history | Lãi suất trong hạn, lãi suất rút trước hạn và khoảng hiệu lực. |
| Interest accrued | Tổng lãi đã trích theo từng khoảng. |
| Interest paid | Các khoản lãi đã ghi có/đã chi theo ngày và mã giao dịch. |
| Final eligible interest | Lãi cuối cùng theo điều khoản rút trước hạn. |
| Excess paid/reversal | Phần đã trả vượt và phần accrual chưa trả cần đảo. |
| Fees/tax | Phí/thuế/khấu trừ theo quy định. |
| Net payout | Gốc + lãi được hưởng - khoản khấu trừ hợp lệ. |
| Approvals | Người lập/kiểm tra/duyệt và thời điểm. |

Không chỉ lưu kết quả cuối 215.890 VND mà bỏ phép tính, vì không thể kiểm tra vì sao phải thu hồi 5.784.110 VND hoặc đảo 476.712 VND.

## 28. Đối soát sau tất toán

Sau khi ghi sổ, phải đối chiếu hợp đồng, sổ phụ tiền gửi, CASA và GL.

Đối chiếu tối thiểu:

1. Deposit ID và trạng thái hợp đồng đã đóng/đã giảm gốc đúng chưa?
2. Gốc đầu kỳ trừ gốc rút bằng gốc còn lại; với tất toán toàn bộ, gốc còn lại bằng 0.
3. Lãi cuối cùng khớp lãi suất, số ngày, day-count basis và quy tắc làm tròn.
4. Lãi đã trả, lãi phải trả và lãi accrual được phân biệt đúng.
5. Phần lãi trả vượt được thu hồi đúng số tiền và có căn cứ; phần chưa trả được đảo đúng.
6. Bút toán giảm nghĩa vụ tiền gửi có kỳ hạn khớp bút toán tăng CASA/tiền thanh toán.
7. Phí, thuế/khấu trừ và tài khoản doanh thu/thuế được đối chiếu riêng.
8. Số dư CASA trước/sau, số dư khả dụng và các khoản giữ được kiểm tra.
9. GL chi phí lãi, lãi phải trả, tiền gửi có kỳ hạn và tiền gửi thanh toán khớp sổ phụ.
10. Các yêu cầu retry, bút toán trùng hoặc giao dịch chưa rõ kết quả được xử lý theo mã gốc.

Sai lệch cần phát hiện:

- Gốc tiền gửi đã giảm nhưng CASA chưa được ghi có.
- CASA được ghi có hai lần do retry.
- Lãi định kỳ đã trả bị tính thêm lần nữa vào khoản thanh toán cuối.
- Lãi accrual chưa trả không được đảo sau khi tính lại.
- Thu hồi lãi đã trả vượt không có căn cứ hoặc vượt số tiền thực tế đã trả.
- Số dư CASA bị ghi âm không đúng quyền.
- Rút một phần nhưng hợp đồng bị đóng toàn bộ hoặc phần còn lại mất sai lãi suất.
- Lãi nhập gốc bị tính hai lần hoặc bị bỏ sót.
- Ngày giá trị sai làm sai lãi và báo cáo.
- Phí/thuế bị gộp vào gốc/lãi không giải thích được.

## 29. Tải cao, độ trễ và tính đúng của số dư

Trong ngày cao điểm, nhiều khách hàng có thể yêu cầu tất toán, hoặc một khách hàng gửi lại yêu cầu vì chưa nhận được phản hồi. Nhiều yêu cầu có thể cùng tham chiếu một hợp đồng; ngân hàng phải tránh tất toán hai lần hoặc tính lãi trên hai snapshot khác nhau.

Yêu cầu nghiệp vụ:

- Mỗi yêu cầu tất toán có Request ID/idempotency key; retry cùng mã trả trạng thái gốc.
- Cùng một Deposit ID không được có hai lệnh tất toán toàn bộ cùng được thực hiện.
- Hai yêu cầu rút một phần độc lập phải được kiểm tra trên số dư gốc còn lại sau yêu cầu trước.
- Lãi được tính trên snapshot hợp đồng có phiên bản và ngày hiệu lực rõ ràng.
- Thay đổi lãi suất, ngày rút hoặc số gốc sau phê duyệt phải làm tính lại và duyệt lại nếu trọng yếu.
- Bút toán gốc, lãi, thu hồi và đảo accrual phải được ghi nhận đúng một lần.
- Nếu timeout sau khi giảm gốc/ghi CASA, tra cứu mã gốc và Journal ID trước khi gửi lại.
- Mục tiêu p95/p99 cần quy định cho truy vấn hợp đồng, tính lãi, phê duyệt, ghi sổ và cập nhật trạng thái tất toán.
- Khi trạng thái chưa rõ, không mở yêu cầu mới hoặc giải phóng khoản giữ dựa trên timeout.
- Đối soát cuối ngày phải khớp gốc trước/sau, lãi được hưởng, lãi đã trả/đã trích, khoản thu hồi và bút toán GL.

Ví dụ: hai yêu cầu rút 80 triệu cùng đến một hợp đồng gốc 100 triệu. Nếu cả hai đọc số dư gốc 100 triệu và cùng được chấp nhận, tổng rút 160 triệu sẽ vượt gốc. Yêu cầu đầu tiên được cam kết làm giảm gốc còn 20 triệu; yêu cầu thứ hai phải kiểm tra lại số dư và bị từ chối/điều chỉnh theo xác nhận mới. Nếu hai message thực chất là retry cùng Request ID, chỉ một yêu cầu được xử lý.

## 30. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Kiểm tra | Kết quả cần bảo đảm |
|---|---|---|
| Rút trước hạn nhưng không có lãi suất trong hợp đồng | Phiên bản sản phẩm và điều khoản có hiệu lực. | Dừng tính tự động; xin xác nhận chính sách/điều khoản áp dụng. |
| Lãi đã trả cao hơn lãi cuối cùng | Lịch sử trả lãi, quyền thu hồi và số dư CASA. | Thu hồi chỉ khi có căn cứ; không tự ghi âm CASA. |
| Lãi accrual chưa trả | Sổ lãi phải trả và chi phí lãi. | Đảo phần accrual vượt; ghi nhận lãi cuối cùng. |
| Lãi đã nhập gốc | Lịch sử vốn hóa và hợp đồng. | Tách gốc/lãi theo điều khoản; không tính hai lần. |
| Rút một phần | Quy tắc phần rút/phần còn lại và số dư tối thiểu. | Chỉ giảm đúng phần được phép; duy trì/tạo hợp đồng theo sản phẩm. |
| CASA không đủ để thu hồi lãi | Available balance, hold và quyền ghi nợ. | Không tạo số dư âm trái phép; xử lý khoản phải thu khi có căn cứ. |
| Tiền gửi cầm cố/phong tỏa | Hợp đồng bảo đảm và lệnh hạn chế. | Không tất toán trái quyền bên nhận bảo đảm/căn cứ pháp lý. |
| Yêu cầu sau cut-off | Timestamp, ngày nghiệp vụ và value date. | Tính lãi đến đúng ngày hiệu lực; lưu ngày hạch toán riêng. |
| Tái tục tự động | Thời điểm tái tục và chỉ thị dừng. | Xử lý đúng hợp đồng cũ/mới; không sửa lịch sử. |
| Sai đồng tiền/tài khoản nhận | Xác nhận khách hàng và chỉ thị gốc. | Dừng trước ghi sổ hoặc xử lý điều chỉnh có tham chiếu sau đó. |
| Retry cùng yêu cầu | Request ID, Deposit ID và Journal ID. | Một lần giảm gốc/điều chỉnh lãi; trả trạng thái gốc. |
| Hai lần rút độc lập | Hai chỉ thị riêng và gốc còn lại. | Mỗi lần xử lý theo số dư sau yêu cầu trước. |

## 31. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận việc rút trước hạn tính đúng lãi, lập đúng bút toán và bảo toàn số dư/hồ sơ tiền gửi.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Nhận yêu cầu tất toán/rút một phần. | Xác định đúng Deposit ID, chủ sở hữu, người yêu cầu và trạng thái hợp đồng. |
| AC-02 | Kiểm tra quyền và hạn chế. | Chỉ xử lý khi quyền, đồng sở hữu, cầm cố/phong tỏa và ủy quyền được xác minh. |
| AC-03 | Xác định rút toàn bộ hay một phần. | Áp dụng đúng điều khoản và số dư tối thiểu/phần còn lại. |
| AC-04 | Xác định ngày hiệu lực rút. | Lưu ngày yêu cầu, ngày phê duyệt, ngày hạch toán và ngày giá trị riêng. |
| AC-05 | Chọn lãi suất rút trước hạn. | Dùng đúng điều khoản/phiên bản biểu lãi suất có hiệu lực. |
| AC-06 | Tính lãi theo day-count. | Đúng số dư gốc, số ngày, mẫu số, cách tính ngày đầu/cuối và làm tròn. |
| AC-07 | Gốc/lãi thay đổi trong kỳ. | Chia khoảng tính và áp dụng đúng mức cho từng phần/thời gian. |
| AC-08 | Lãi đã trả định kỳ. | Đối chiếu tổng đã trả với lãi cuối cùng; xác định phần vượt riêng. |
| AC-09 | Lãi accrual chưa trả. | Đảo phần accrual vượt và giữ đúng lãi cuối cùng phải trả. |
| AC-10 | Lãi đã nhập gốc/tái tục. | Xử lý theo lịch sử vốn hóa/hợp đồng; không tính hoặc trả hai lần. |
| AC-11 | Thu hồi lãi đã trả vượt. | Chỉ ghi nợ khi có căn cứ/quyền và phê duyệt; không tạo âm CASA trái phép. |
| AC-12 | Lãi chưa trả thấp hơn quyền hưởng. | Ghi nhận phần lãi bổ sung đúng một lần. |
| AC-13 | Tất toán toàn bộ gốc. | Giảm nghĩa vụ tiền gửi có kỳ hạn đúng số dư và đóng hợp đồng sau khi đủ điều kiện. |
| AC-14 | Rút một phần. | Giảm đúng gốc rút; phần còn lại tiếp tục/tái lập theo sản phẩm. |
| AC-15 | Bút toán gốc. | Nợ tiền gửi có kỳ hạn, Có tài khoản nhận đúng số tiền và đồng tiền. |
| AC-16 | Bút toán lãi. | Chi phí lãi, lãi phải trả, accrual và CASA khớp kết quả tính. |
| AC-17 | Phí/thuế/khấu trừ. | Tách từng cấu phần, dùng đúng biểu phí/quy định và tài khoản kế toán. |
| AC-18 | Số dư khả dụng CASA. | Cập nhật theo bút toán và hold; không ghi âm ngoài quyền. |
| AC-19 | Phê duyệt. | Maker-checker và cấp duyệt đúng ma trận; nội dung thay đổi trọng yếu được duyệt lại. |
| AC-20 | Lưu bảng tính lãi. | Có số dư, khoảng ngày, rate, day-count, lãi đã trả/đã trích và số điều chỉnh. |
| AC-21 | Retry cùng yêu cầu. | Cùng idempotency key chỉ giảm gốc và ghi bút toán một lần. |
| AC-22 | Hai yêu cầu rút độc lập. | Hai mã/chỉ thị riêng; yêu cầu sau kiểm tra gốc còn lại sau yêu cầu trước. |
| AC-23 | Timeout/chưa rõ kết quả. | Tra cứu Deposit ID, Request ID, Journal ID và CASA trước khi gửi lại. |
| AC-24 | Tải cao/nhiều yêu cầu cùng hợp đồng. | Không tất toán/rút vượt gốc; độ trễ p95/p99 đạt mục tiêu và trạng thái nhất quán. |
| AC-25 | Đối soát sau tất toán. | Hợp đồng, gốc, lãi, CASA, sổ phụ, GL, phí/thuế và trạng thái thanh toán khớp. |

Yêu cầu rút trước hạn chỉ được hoàn tất khi số gốc được giảm đúng phần, lãi cuối cùng được tính theo đúng điều khoản và ngày hiệu lực, lãi đã trả/đã trích được điều chỉnh riêng, và các bút toán giải thích được biến động tiền gửi có kỳ hạn, CASA và GL. Phần lãi đã trả vượt chỉ được thu hồi khi có căn cứ; phần accrual chưa trả được đảo theo số phải trả cuối cùng. Retry cùng mã không được tất toán hoặc ghi bút toán lần hai; hai chỉ thị độc lập phải được xử lý theo số dư gốc còn lại sau yêu cầu trước. Khi kết quả chưa rõ, phải tra cứu hợp đồng, mã yêu cầu, bút toán và tài khoản nhận trước khi gửi lại hoặc đóng hợp đồng.
