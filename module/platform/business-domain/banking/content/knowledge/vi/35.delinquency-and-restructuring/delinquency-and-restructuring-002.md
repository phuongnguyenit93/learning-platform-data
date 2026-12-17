# Tách gốc quá hạn, lãi quá hạn và nghĩa vụ chưa đến hạn

Khi một kỳ trả nợ không được thanh toán đầy đủ đúng hạn, ngân hàng phải tách rõ phần nghĩa vụ đã đến hạn nhưng chưa trả khỏi phần nghĩa vụ vẫn còn thời hạn. Việc tách này quyết định số tiền quá hạn, cách tính lãi, số ngày chậm trả, trạng thái khoản vay, thứ tự phân bổ tiền thu và các biện pháp quản lý tiếp theo.

Không thể lấy toàn bộ dư nợ gốc của khoản vay làm gốc quá hạn chỉ vì một kỳ trả nợ bị thiếu. Cũng không thể cộng lãi chưa đến hạn, phí hoặc hạn mức chưa giải ngân vào gốc quá hạn. Mỗi cấu phần cần có số tiền, ngày đến hạn, ngày bắt đầu quá hạn, ngày giá trị, lãi suất áp dụng và trạng thái thanh toán riêng.

Một hồ sơ khoản vay cần phân biệt tối thiểu:

- Gốc quá hạn: phần gốc đã đến hạn nhưng chưa được thanh toán.
- Lãi đến hạn chưa trả: tiền lãi đã đến ngày thanh toán nhưng chưa được thanh toán.
- Lãi phát sinh trên gốc quá hạn: tiền lãi tính trên phần gốc quá hạn theo mức và thời gian áp dụng.
- Lãi chậm trả trên tiền lãi: khoản lãi phát sinh do tiền lãi đến hạn chưa được thanh toán, nếu hợp đồng và quy định cho phép.
- Gốc chưa đến hạn: phần gốc theo lịch vẫn còn thời hạn trả.
- Lãi phát sinh chưa đến hạn: lãi đã tích lũy trong kỳ nhưng ngày thu chưa tới.
- Phí và chi phí khác: khoản phải thu riêng, không tự động trở thành gốc hoặc lãi.

## 1. Phân biệt các cấu phần nghĩa vụ

| Cấu phần | Khi nào phát sinh | Cơ sở theo dõi | Có làm tăng gốc quá hạn không? |
|---|---|---|---|
| Gốc trong hạn/chưa đến hạn | Đã giải ngân nhưng ngày trả gốc chưa tới | Dư nợ gốc còn lại theo lịch | Không |
| Gốc quá hạn | Đến hạn trả gốc nhưng chưa trả đủ | Phần gốc còn thiếu của kỳ đã đến hạn | Có, đúng phần chưa trả |
| Lãi đến hạn chưa trả | Ngày thu lãi đã tới nhưng khách hàng chưa thanh toán | Số lãi phải thu đến hạn còn thiếu | Không |
| Lãi phát sinh trên gốc quá hạn | Có gốc quá hạn và thời gian tính lãi quá hạn | Gốc quá hạn theo ngày và mức lãi tương ứng | Không; đây là khoản lãi |
| Lãi chậm trả trên tiền lãi | Lãi đến hạn chưa trả và có căn cứ tính khoản chậm trả | Số tiền lãi chậm trả và thời gian tương ứng | Không; theo dõi riêng |
| Lãi phát sinh chưa đến hạn | Lãi trong kỳ đã tích lũy nhưng chưa đến ngày thanh toán | Dư nợ tính lãi và số ngày trong kỳ | Không |
| Phí đến hạn chưa trả | Phí đã đến ngày thu nhưng chưa thanh toán | Khoản phí theo hợp đồng/biểu phí | Không |
| Hạn mức chưa giải ngân | Được phê duyệt nhưng khách hàng chưa rút vốn | Phần cam kết hoặc hạn mức còn sử dụng | Không |

Gốc quá hạn là một phần của tổng dư nợ gốc, không phải một khoản gốc mới được cộng thêm. Khi phân loại, phải bảo đảm:

\[
\text{Tổng dư nợ gốc}
= \text{Gốc trong hạn}
+ \text{Gốc quá hạn}
\]

Lãi quá hạn và lãi chậm trả không được cộng vào phương trình dư nợ gốc, trừ trường hợp có nghiệp vụ vốn hóa hợp lệ và đã được ghi nhận thành gốc theo đúng căn cứ.

## 2. Xác định phần gốc quá hạn theo từng kỳ

Với khoản vay trả góp, mỗi kỳ có số gốc đến hạn riêng. Khi đến hạn, hệ thống phải xác định số gốc phải thu, số gốc đã nhận và phần còn thiếu.

\[
\text{Gốc quá hạn của kỳ}
= \max(0,\ \text{Gốc đến hạn} - \text{Gốc đã phân bổ})
\]

Nếu khách hàng trả một phần, chỉ phần gốc còn thiếu của kỳ trở thành quá hạn. Các kỳ gốc tương lai vẫn chưa đến hạn, trừ khi có căn cứ hợp đồng để ngân hàng thực hiện quyền thu hồi trước hạn/toàn bộ nghĩa vụ và đã hoàn tất các bước có hiệu lực.

Ví dụ lịch trả nợ có 100 triệu đồng gốc còn lại:

| Cấu phần | Số tiền | Ngày đến hạn |
|---|---:|---|
| Gốc kỳ 1 | 20.000.000 | 15/04 |
| Gốc kỳ 2 | 20.000.000 | 15/05 |
| Gốc kỳ 3 | 20.000.000 | 15/06 |
| Gốc kỳ 4 | 20.000.000 | 15/07 |
| Gốc kỳ 5 | 20.000.000 | 15/08 |
| **Tổng gốc** | **100.000.000** | |

Nếu kỳ 1 đến hạn 15/04 nhưng khách hàng chưa trả, gốc quá hạn là 20 triệu đồng. Gốc 80 triệu của các kỳ 2–5 vẫn chưa đến hạn theo lịch. Không chuyển toàn bộ 100 triệu sang gốc quá hạn chỉ vì kỳ đầu bị bỏ lỡ.

Nếu khách hàng trả 8 triệu gốc của kỳ 1, phần gốc quá hạn còn 12 triệu. Nếu hợp đồng cho phép ngân hàng thu hồi toàn bộ khoản vay trước hạn và ngân hàng đã thực hiện quyền đó hợp lệ, phạm vi gốc đến hạn có thể thay đổi; phải lưu thông báo, căn cứ và ngày hiệu lực của việc thu hồi trước hạn.

## 3. Tách lãi đến hạn, lãi phát sinh và lãi quá hạn

Lãi có thể ở nhiều trạng thái khác nhau tại cùng một ngày:

| Trạng thái lãi | Ý nghĩa | Cách xử lý |
|---|---|---|
| Lãi phát sinh chưa đến hạn | Lãi tích lũy từ đầu kỳ đến ngày hiện tại, ngày thu chưa tới | Tiếp tục theo dõi lãi phải thu theo chính sách; chưa gắn trạng thái chậm trả |
| Lãi đến hạn | Khoản lãi theo lịch đã tới ngày thanh toán | Chờ thanh toán theo hợp đồng |
| Lãi đến hạn chưa trả | Khoản lãi đã đến hạn nhưng còn thiếu | Theo dõi riêng số tiền và số ngày chậm trả |
| Lãi trên gốc quá hạn | Lãi phát sinh trên phần gốc đã quá hạn | Tính theo mức lãi quá hạn áp dụng và số ngày tương ứng |
| Lãi chậm trả trên tiền lãi | Khoản phát sinh trên tiền lãi đến hạn chưa thanh toán, nếu được phép | Tách riêng cơ sở, mức và thời gian tính |

Không gọi toàn bộ lãi tích lũy trong tháng là lãi quá hạn. Lãi chỉ trở thành khoản đến hạn chưa trả khi ngày thanh toán theo hợp đồng đã tới và số tiền chưa được thanh toán. Lãi phát sinh trên gốc quá hạn là một cấu phần khác, được tính trên gốc quá hạn theo thời gian.

Lãi chậm trả trên tiền lãi cũng không đồng nghĩa với lãi trên gốc quá hạn. Nếu sản phẩm hoặc quy định không cho phép tính khoản này, không tự tạo khoản phải thu chỉ vì lãi đến hạn chưa được thanh toán.

## 4. Ví dụ tổng hợp tại ngày quá hạn

Giả sử khoản vay có các nghĩa vụ vào ngày 15/04:

| Cấu phần đến hạn ngày 15/04 | Số tiền |
|---|---:|
| Gốc kỳ 1 | 20.000.000 đồng |
| Lãi trong hạn kỳ này | 3.000.000 đồng |
| Phí đến hạn | 500.000 đồng |
| **Tổng nghĩa vụ đến hạn** | **23.500.000 đồng** |

Tổng dư nợ gốc trước ngày đến hạn là 100 triệu đồng. Trong đó 20 triệu gốc kỳ 1 đến hạn; 80 triệu gốc thuộc các kỳ tương lai chưa đến hạn. Khách hàng không thanh toán khoản nào vào ngày 15/04.

Tại thời điểm sau khi kỳ hạn đã qua theo quy tắc ngày đến hạn:

| Cấu phần | Số tiền/trạng thái |
|---|---|
| Gốc quá hạn | 20.000.000 đồng |
| Gốc chưa đến hạn | 80.000.000 đồng |
| Lãi đến hạn chưa trả | 3.000.000 đồng |
| Phí đến hạn chưa trả | 500.000 đồng |
| Tổng dư nợ gốc | 100.000.000 đồng |

Nếu lãi suất trong hạn là 12%/năm, lãi suất trên gốc quá hạn trong ví dụ là 18%/năm và cơ sở ngày là 365, giả sử có 10 ngày tính lãi từ 16/04 đến hết 25/04:

\[
\text{Lãi trên gốc quá hạn}
=20.000.000\times18\%\times\frac{10}{365}
\approx98.630\text{ đồng}
\]

Trong cùng khoảng 10 ngày, lãi phát sinh trên 80 triệu đồng gốc chưa đến hạn ở mức 12%/năm:

\[
\text{Lãi trong hạn phát sinh}
=80.000.000\times12\%\times\frac{10}{365}
\approx26.301\text{ đồng}
\]

Khoản 26.301 đồng là lãi phát sinh trong hạn trong ví dụ và chưa chắc đã đến ngày thu. Khoản 98.630 đồng là lãi phát sinh trên gốc quá hạn. Hai khoản không được gộp thành một khoản lãi quá hạn.

Mức lãi 18% chỉ là giả định minh họa. Mức thực tế, giới hạn áp dụng, cơ sở ngày và ngày bắt đầu tính phải theo hợp đồng và quy định hiện hành. Nếu có lãi chậm trả trên 3 triệu đồng lãi đến hạn chưa thanh toán, phải tính riêng theo căn cứ cho phép; ví dụ này chưa đưa khoản đó vào phép tính.

## 5. Xác định ngày bắt đầu quá hạn và số ngày chậm trả

Mỗi kỳ nghĩa vụ cần có ngày đến hạn, ngày bắt đầu quá hạn, ngày thanh toán và ngày giá trị thanh toán. Số ngày quá hạn phải được xác định theo quy tắc hợp đồng, sản phẩm và quy định áp dụng.

Các câu hỏi cần trả lời:

- Ngày đến hạn có rơi vào ngày nghỉ/lễ không?
- Hợp đồng có quy tắc chuyển ngày đến hạn sang ngày làm việc tiếp theo không?
- Khách hàng phải thanh toán trước cut-off nào?
- Ngày thanh toán hợp lệ là ngày khởi tạo lệnh, ngày ngân hàng nguồn ghi Nợ hay ngày ngân hàng cho vay nhận tiền?
- Ngày giá trị nào được dùng để xác định đã trả đúng hạn?
- Ngày bắt đầu tính quá hạn là ngày sau ngày đến hạn hay theo quy tắc cụ thể khác?
- Có thời gian ân hạn được ghi rõ trong hợp đồng không, và ân hạn áp dụng cho loại nghĩa vụ nào?

Ví dụ, nếu quy tắc quy định ngày sau ngày đến hạn là ngày quá hạn thứ nhất, kỳ đến hạn 15/04 sẽ có DPD 1 vào 16/04. Nếu khách hàng thanh toán có ngày giá trị 20/04, số ngày quá hạn được tính đến ngày trước ngày giá trị thanh toán hoặc theo quy tắc áp dụng. Không dùng ngày khách hàng chụp ảnh lệnh chuyển tiền làm ngày kết thúc quá hạn.

Nếu ngày đến hạn được chuyển sang ngày làm việc tiếp theo theo hợp đồng, hệ thống phải dùng ngày đến hạn đã điều chỉnh hợp lệ. Không tự cộng thêm thời gian ân hạn không có trong hợp đồng.

## 6. Theo dõi quá hạn theo từng kỳ và theo khoản vay

Một khoản vay có thể có nhiều kỳ quá hạn ở các ngày khác nhau. Mỗi kỳ cần được quản lý riêng để xác định số gốc, lãi và phí còn thiếu.

| Kỳ | Ngày đến hạn | Gốc đến hạn | Gốc đã thu | Gốc quá hạn còn lại | Lãi đến hạn còn thiếu |
|---|---|---:|---:|---:|---:|
| 1 | 15/04 | 20.000.000 | 8.000.000 | 12.000.000 | 3.000.000 |
| 2 | 15/05 | 20.000.000 | 0 | 0 trước ngày đến hạn | 0 trước ngày đến hạn |
| 3 | 15/06 | 20.000.000 | 0 | 0 trước ngày đến hạn | 0 trước ngày đến hạn |

Sau ngày 15/05 nếu kỳ 2 cũng chưa được thanh toán, hệ thống phải ghi nhận kỳ 2 quá hạn từ ngày hiệu lực tương ứng. Kỳ 1 và kỳ 2 có thể có số ngày quá hạn khác nhau. Không gộp thành một dòng duy nhất mà làm mất ngày đến hạn gốc của từng kỳ.

Ở cấp khoản vay, ngân hàng có thể hiển thị tổng gốc quá hạn, tổng lãi đến hạn chưa trả, tổng lãi phát sinh trên gốc quá hạn và DPD cao nhất/DPD theo quy tắc phân loại. Chỉ tiêu cấp khoản vay không thay thế sổ chi tiết từng kỳ.

## 7. Phân bổ khoản thanh toán khi khoản vay đã quá hạn

Khi nhận tiền, ngân hàng phải phân bổ theo thứ tự trong hợp đồng và quy định áp dụng. Thứ tự có thể ưu tiên chi phí, lãi chậm trả, lãi quá hạn, lãi trong hạn, gốc quá hạn rồi gốc chưa đến hạn; đây chỉ là ví dụ, không phải thứ tự mặc định cho mọi sản phẩm.

Hồ sơ phân bổ cần ghi:

- Tổng tiền thực nhận.
- Số tiền phân bổ vào phí.
- Số tiền phân bổ vào lãi chậm trả trên tiền lãi (nếu có).
- Số tiền phân bổ vào lãi phát sinh trên gốc quá hạn.
- Số tiền phân bổ vào lãi đến hạn chưa trả.
- Số tiền phân bổ vào gốc quá hạn theo từng kỳ.
- Số tiền phân bổ vào gốc chưa đến hạn nếu khách hàng trả trước và hợp đồng cho phép.
- Phần tiền chưa phân bổ hoặc đang tra soát.

Không lấy toàn bộ tiền khách hàng chuyển trừ thẳng vào gốc quá hạn. Nếu tiền chỉ đủ trả lãi và phí, gốc quá hạn vẫn còn nguyên. Nếu tiền trả vượt phần quá hạn, phần còn lại chỉ được phân bổ vào gốc chưa đến hạn khi chỉ thị khách hàng và hợp đồng cho phép.

## 8. Ví dụ thanh toán một phần sau 10 ngày quá hạn

Tiếp tục ví dụ tại mục 4. Đến ngày 25/04, khách hàng chuyển 10.100.000 đồng. Giả sử hợp đồng quy định thứ tự phân bổ trong tình huống này là:

1. Phí đến hạn: 500.000 đồng.
2. Lãi đến hạn chưa trả: 3.000.000 đồng.
3. Lãi trên gốc quá hạn phát sinh trong 10 ngày: 98.630 đồng.
4. Phần còn lại phân bổ vào gốc quá hạn.

| Thành phần | Số tiền phân bổ |
|---|---:|
| Phí | 500.000 |
| Lãi đến hạn chưa trả | 3.000.000 |
| Lãi trên gốc quá hạn | 98.630 |
| Gốc quá hạn | 6.501.370 |
| **Tổng** | **10.100.000** |

Sau thanh toán:

| Cấu phần | Trước thanh toán | Sau thanh toán |
|---|---:|---:|
| Gốc quá hạn | 20.000.000 | 13.498.630 |
| Gốc chưa đến hạn | 80.000.000 | 80.000.000 |
| Lãi đến hạn chưa trả | 3.000.000 | 0 |
| Phí đến hạn chưa trả | 500.000 | 0 |
| Lãi trên gốc quá hạn phát sinh trong 10 ngày | 98.630 | 0 sau khi đã thu |
| Tổng dư nợ gốc | 100.000.000 | 93.498.630 |

Lãi phát sinh trên gốc quá hạn trong 10 ngày đã được thanh toán trong ví dụ. Từ ngày giá trị khoản thu, cơ sở tính lãi trên gốc quá hạn phải giảm từ 20 triệu xuống 13.498.630 đồng. Gốc 80 triệu đồng chưa đến hạn vẫn giữ nguyên. Nếu hợp đồng quy định phân bổ khác, kết quả phân bổ và số dư sau thanh toán sẽ khác.

## 9. Lãi trên gốc quá hạn và lãi chậm trả trên tiền lãi

Hai loại này cần có mã cấu phần, cơ sở và cách tính riêng:

| Nội dung | Lãi trên gốc quá hạn | Lãi chậm trả trên tiền lãi |
|---|---|---|
| Cơ sở | Gốc đã đến hạn nhưng chưa trả | Tiền lãi đến hạn nhưng chưa trả |
| Ngày bắt đầu | Theo ngày bắt đầu quá hạn của phần gốc | Theo ngày chậm trả của khoản lãi |
| Mức áp dụng | Theo điều khoản và giới hạn quy định cho gốc quá hạn | Theo điều khoản và giới hạn quy định cho tiền lãi chậm trả |
| Tác động đến gốc | Không tự làm tăng gốc | Không tự làm tăng gốc |
| Theo dõi | Tách theo từng phần gốc quá hạn và thời gian | Tách theo từng khoản lãi đến hạn chưa trả |

Không tính lãi trên lãi nếu không có căn cứ hợp đồng và quy định. Không dùng lãi suất trên gốc quá hạn áp dụng cho tiền lãi chưa trả. Nếu khoản lãi chậm trả được miễn/giảm, phải có quyết định và bút toán điều chỉnh riêng.

## 10. Nghĩa vụ chưa đến hạn

Nghĩa vụ chưa đến hạn vẫn là nghĩa vụ của khách hàng theo hợp đồng, nhưng chưa phải khoản quá hạn. Cần tách:

- Gốc chưa đến hạn theo lịch trả nợ.
- Lãi trong hạn đã phát sinh nhưng chưa đến ngày thanh toán.
- Phí có lịch thu trong tương lai.
- Cam kết chưa giải ngân hoặc hạn mức chưa sử dụng.
- Nghĩa vụ có điều kiện chưa phát sinh thành khoản phải trả.

Ví dụ khoản vay còn 80 triệu đồng gốc ở các kỳ tương lai. Nếu chỉ kỳ đầu 20 triệu quá hạn, 80 triệu vẫn nằm trong dư nợ gốc chưa đến hạn. Lãi trong hạn vẫn có thể tiếp tục phát sinh trên phần gốc đó theo hợp đồng. Không đưa 80 triệu vào số gốc quá hạn hoặc áp dụng lãi suất quá hạn chỉ vì khoản vay có một kỳ bị trễ.

Nếu khách hàng vi phạm điều kiện làm phát sinh quyền thu hồi trước hạn, ngân hàng phải xác định điều khoản, thông báo, ngày hiệu lực và phạm vi nghĩa vụ được yêu cầu thanh toán. Chỉ sau khi quyền đó được thực hiện hợp lệ, phần gốc tương ứng mới được phân loại theo ngày đến hạn mới.

## 11. Trường hợp trả nợ theo hạn mức quay vòng

Với khoản vay quay vòng, số dư gốc có thể tăng/giảm theo từng lần rút và trả. Phải xác định kỳ hạn của từng lần rút hoặc kỳ hạn của dư nợ theo hợp đồng.

Một khoản rút 5 tỷ có thể đến hạn vào ngày 30/06 trong khi khoản rút 3 tỷ có ngày đáo hạn 31/07. Nếu khoản 5 tỷ chưa được thanh toán, không tự chuyển toàn bộ 8 tỷ sang quá hạn. Phần 3 tỷ chỉ trở thành quá hạn khi đến ngày đến hạn của nó hoặc khi có căn cứ thu hồi trước hạn hợp lệ.

Sổ theo dõi cần có mã lần rút, ngày giải ngân, ngày đáo hạn, gốc đã thu, gốc quá hạn và gốc chưa đến hạn cho từng lần rút. Hạn mức còn khả dụng là chỉ tiêu riêng, không thay thế dư nợ và trạng thái quá hạn.

## 12. Nhiều khoản vay và bảo đảm chung

Một khách hàng có thể có nhiều khoản vay, mỗi khoản có lịch trả nợ và ngày đến hạn khác nhau. Một khoản trả tiền phải được phân bổ đúng mã khoản vay theo chỉ thị và hợp đồng.

Không tự chuyển khoản thanh toán của khoản vay A sang khoản vay B chỉ vì khoản B đang quá hạn hơn, trừ khi hợp đồng và quyền thu cho phép. Nếu tài sản bảo đảm dùng chung cho nhiều khoản vay, việc một khoản vay quá hạn không tự làm cho mọi khoản vay khác thành quá hạn; nhưng có thể kích hoạt điều khoản chéo nếu hợp đồng quy định và điều kiện đã phát sinh.

Hồ sơ cấp khách hàng có thể hiển thị tổng dư nợ và mức quá hạn cao nhất, nhưng chi tiết nghĩa vụ phải lưu theo từng khoản vay, kỳ, loại tiền và cấu phần.

## 13. Phân loại nợ và số ngày quá hạn

Ngân hàng có thể theo dõi số ngày quá hạn (DPD), nhóm nợ nội bộ và nhóm nợ phục vụ báo cáo theo quy định. Các khái niệm này có liên quan nhưng không nên coi là một chỉ tiêu duy nhất.

| Chỉ tiêu | Mục đích | Cách sử dụng |
|---|---|---|
| DPD theo kỳ | Đếm số ngày chậm trả của từng nghĩa vụ | Theo dõi từng khoản gốc/lãi đến hạn |
| DPD khoản vay | Chỉ tiêu tổng hợp theo quy tắc ngân hàng | Có thể lấy kỳ quá hạn lâu nhất hoặc cách tính được phê duyệt |
| Nhóm nợ nội bộ | Phân tầng quản lý, nhắc nợ và thu hồi | Theo chính sách nội bộ |
| Nhóm nợ báo cáo | Phân loại phục vụ báo cáo/giám sát | Theo quy định pháp luật và phương pháp áp dụng |
| Trạng thái thu hồi trước hạn | Ghi nhận quyền yêu cầu toàn bộ nghĩa vụ đến hạn trước lịch | Chỉ áp dụng khi điều kiện và thủ tục có hiệu lực |

Không tự đặt các ngưỡng ngày hoặc nhóm nợ chung cho mọi sản phẩm. Khi hệ thống tính DPD, phải xác định quy tắc ngày nghỉ, ngày giá trị thanh toán, cơ cấu nợ, khoản thanh toán một phần và cách tổng hợp ở cấp khoản vay/khách hàng.

## 14. Cơ cấu nợ và tác động đến các cấu phần quá hạn

Cơ cấu nợ có thể điều chỉnh kỳ hạn trả nợ, thời hạn trả nợ hoặc lịch thanh toán theo thẩm quyền và điều kiện áp dụng. Cơ cấu không mặc nhiên xóa khoản gốc quá hạn, lãi đến hạn chưa trả hoặc lịch sử chậm trả.

Trước khi cơ cấu, cần chốt:

- Gốc trong hạn và gốc quá hạn theo từng kỳ.
- Lãi trong hạn phát sinh chưa đến hạn.
- Lãi đến hạn chưa trả.
- Lãi trên gốc quá hạn.
- Lãi chậm trả trên tiền lãi nếu có.
- Phí đến hạn chưa trả.
- Khoản thanh toán đang chờ xác minh.
- Khoản gốc/lãi dự kiến được cơ cấu, miễn giảm hoặc vốn hóa.

Quyết định cơ cấu phải chỉ rõ phần nghĩa vụ nào được thay đổi, ngày hiệu lực, lịch mới, lãi suất, cách phân bổ khoản thanh toán đã nhận và cách xử lý phần quá hạn trước cơ cấu. Nếu chỉ lùi ngày trả gốc tương lai, không tự động xóa số gốc đã quá hạn trước ngày hiệu lực.

## 15. Phân biệt gia hạn, điều chỉnh kỳ hạn và vốn hóa

| Nghiệp vụ | Tác động | Điều không được suy diễn |
|---|---|---|
| Điều chỉnh kỳ hạn trả nợ | Thay đổi một hoặc một số kỳ trả trong thời hạn còn lại theo quyết định | Không mặc nhiên xóa lịch sử chậm trả |
| Gia hạn thời hạn trả nợ | Kéo dài thời hạn trả nợ cuối cùng | Không tự làm giảm gốc hoặc miễn lãi |
| Cơ cấu nhiều kỳ | Xây dựng lại lịch cho phần nghĩa vụ được phê duyệt | Không tự thay đổi phần nghĩa vụ ngoài phạm vi quyết định |
| Miễn/giảm lãi | Điều chỉnh khoản lãi theo thẩm quyền | Không làm giảm gốc nếu không có khoản trả gốc |
| Vốn hóa lãi | Chuyển phần lãi đủ điều kiện thành gốc theo căn cứ hợp lệ | Không tự vốn hóa phí hoặc mọi khoản lãi quá hạn |
| Xóa nợ/xử lý rủi ro | Xử lý khoản phải thu theo thẩm quyền và quy định | Không đồng nghĩa khách hàng được miễn nghĩa vụ nếu không có căn cứ pháp lý tương ứng |

Khi cơ cấu, nếu 10 triệu đồng lãi được vốn hóa hợp lệ, dư nợ gốc có thể tăng 10 triệu từ ngày hiệu lực vốn hóa. Nếu chỉ thay đổi ngày đến hạn mà không vốn hóa, dư nợ gốc giữ nguyên.

## 16. Cập nhật trạng thái sau khi cơ cấu có hiệu lực

Hệ thống cần duy trì lịch sử trước và sau cơ cấu:

| Dữ liệu | Trước cơ cấu | Sau cơ cấu |
|---|---|---|
| Mã lịch trả nợ | Lịch ban đầu | Mã lịch mới liên kết lịch cũ |
| Gốc trong hạn/quá hạn | Theo các kỳ cũ | Phân loại lại theo quyết định và ngày hiệu lực |
| Lãi đến hạn chưa trả | Theo kỳ cũ | Xử lý theo quyết định; có thể tiếp tục phải thu hoặc được điều chỉnh |
| Lãi trên gốc quá hạn | Tính đến mốc hiệu lực theo quy tắc | Tính tiếp hoặc điều chỉnh theo điều kiện mới |
| Lãi phát sinh chưa đến hạn | Theo kỳ cũ | Phân bổ sang kỳ mới theo thỏa thuận |
| Phí | Theo hợp đồng cũ | Chỉ thay đổi nếu quyết định/hợp đồng mới quy định |
| DPD/lịch sử chậm trả | Giữ dấu vết trước cơ cấu | Cập nhật theo quy định; không xóa lịch sử gốc |
| Dư nợ gốc | Số gốc thực tế | Giữ nguyên, trừ khoản trả/vốn hóa/điều chỉnh hợp lệ |

Nếu quyết định cơ cấu có hiệu lực ngày 01/06, không tự áp dụng lịch mới cho các ngày trước đó. Nếu khoản thanh toán nhận ngày 31/05 nhưng ghi sổ ngày 01/06, phải xác định ngày giá trị và cách phân bổ trước khi chốt số dư mở đầu lịch mới.

## 17. Bút toán phân loại và thu nợ

Sơ đồ tài khoản cụ thể phụ thuộc hệ thống kế toán và chính sách của ngân hàng. Các ví dụ sau chỉ minh họa quan hệ giữa các cấu phần.

### 17.1. Chuyển phần gốc đến hạn chưa trả sang theo dõi quá hạn

Giả sử 20 triệu đồng gốc đến hạn nhưng chưa thanh toán. Nếu ngân hàng sử dụng tài khoản chi tiết riêng cho gốc trong hạn và gốc quá hạn, bút toán phân loại có thể minh họa:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng - gốc quá hạn | 20.000.000 | |
| Cho vay khách hàng - gốc trong hạn | | 20.000.000 |

Đây là bút toán phân loại lại, không phải giải ngân mới và không làm thay đổi tổng dư nợ gốc. Nếu hệ thống theo dõi phân loại ở sổ phụ thay vì bút toán tổng hợp, tác động tương đương phải được thể hiện trên sổ chi tiết.

### 17.2. Ghi nhận lãi trên gốc quá hạn

Giả sử lãi trên gốc quá hạn được tính là 98.630 đồng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Lãi phải thu trên gốc quá hạn hoặc tài khoản theo dõi tương ứng | 98.630 | |
| Thu nhập lãi hoặc tài khoản chờ ghi nhận theo chính sách | | 98.630 |

Việc ghi nhận thu nhập lãi có thể khác nhau theo nhóm nợ, trạng thái khoản vay và chuẩn mực/chính sách kế toán. Không ghi nhận thu nhập lãi chắc chắn nếu chính sách yêu cầu theo dõi ngoại bảng hoặc treo lãi dự thu.

### 17.3. Nhận 10,1 triệu đồng và phân bổ

Theo ví dụ tại mục 8:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng/tiền thanh toán nhận về | 10.100.000 | |
| Phí phải thu/thu nhập phí | | 500.000 |
| Lãi phải thu đến hạn | | 3.000.000 |
| Lãi phải thu trên gốc quá hạn | | 98.630 |
| Cho vay khách hàng - gốc quá hạn | | 6.501.370 |

Sau hạch toán, gốc quá hạn giảm còn 13.498.630 đồng; gốc chưa đến hạn giữ 80 triệu đồng. Bút toán chỉ phản ánh số tiền thực nhận và phân bổ theo hợp đồng.

## 18. Giao dịch thanh toán chưa rõ kết quả

Nếu ngân hàng nguồn đã ghi Nợ nhưng ngân hàng cho vay chưa nhận tiền, khoản nghĩa vụ chưa được giảm chỉ vì khách hàng gửi ảnh chuyển tiền. Cần giữ trạng thái chưa rõ kết quả và tra soát theo mã giao dịch gốc.

Các trạng thái cần phân biệt:

- Lệnh mới được tạo, chưa gửi đi.
- Ngân hàng nguồn đã ghi Nợ.
- Tiền đang ở tài khoản clearing/chờ nhận.
- Ngân hàng cho vay đã nhận tiền nhưng chưa xác định khoản vay.
- Đã xác định khoản vay nhưng chưa phân bổ gốc/lãi/phí.
- Đã phân bổ một phần.
- Đã ghi nhận đầy đủ và xác định ngày giá trị.
- Bị từ chối, hủy hoặc reversal.

Hồ sơ tra soát phải có mã lệnh, mã tham chiếu nguồn, tài khoản nguồn/nhận, số tiền, đồng tiền, ngày tạo, ngày ghi sổ, ngày giá trị dự kiến, trạng thái clearing, bút toán liên quan, người xử lý và hạn xử lý.

Không tạo lệnh thu nợ mới để thay thế một lệnh chưa rõ kết quả. Nếu cùng một lệnh được gửi lại, hệ thống phải trả trạng thái lệnh gốc. Nếu khách hàng chủ động tạo lệnh thứ hai với mã riêng, phải đánh giá đó là giao dịch độc lập và chỉ ghi nhận khi tiền thực nhận.

## 19. Retry cùng lệnh và hai khoản thanh toán độc lập

| Trường hợp | Dấu hiệu | Cách cập nhật nghĩa vụ |
|---|---|---|
| Retry cùng lệnh trả nợ | Cùng mã chống gửi trùng, cùng khoản vay và nội dung | Chỉ một lần ghi nhận tiền và phân bổ vào gốc/lãi/phí |
| Hai lệnh thanh toán riêng | Hai mã lệnh, hai chỉ thị hợp lệ | Ghi nhận từng khoản nếu tiền thực nhận; có thể giảm cả gốc quá hạn và nghĩa vụ khác theo phân bổ |
| Cùng tài khoản, cùng số tiền, khác mã | Có thể là hai khoản thanh toán hợp lệ | Không gộp chỉ vì số tiền/tài khoản giống nhau |
| Cùng mã nhưng thay đổi số tiền hoặc khoản vay | Nội dung không khớp lệnh gốc | Báo xung đột, không thay đổi lệnh cũ |
| Ngân hàng nguồn đã ghi Nợ, khoản vay chưa ghi Có | Kết quả chưa rõ | Tra soát lệnh gốc; không giảm nghĩa vụ lần hai hoặc tạo lệnh thay thế |

Ví dụ khách hàng đang có 20 triệu đồng gốc quá hạn. Khách hàng gửi lệnh PAY-801 trả 5 triệu, ứng dụng timeout và gửi lại PAY-801. Ngân hàng chỉ ghi nhận một khoản 5 triệu. Sau đó khách hàng chủ động tạo PAY-802 trả thêm 5 triệu. Nếu cả hai khoản đều được nhận và phân bổ vào gốc quá hạn, gốc quá hạn còn 10 triệu đồng. Nếu chỉ có PAY-801 được nhận, gốc quá hạn còn 15 triệu đồng.

Không dùng số tiền, tài khoản nguồn và ngày chuyển làm khóa chống trùng duy nhất. Hai lệnh độc lập có thể cùng số tiền, cùng tài khoản và gần nhau về thời điểm. Ngược lại, cùng mã lệnh được gửi lại nhiều lần chỉ tạo một lần thu.

## 20. Ảnh hưởng của khoản trả đến trạng thái quá hạn

Khi nhận khoản thanh toán, hệ thống phải tính lại từng cấu phần:

- Gốc quá hạn còn lại theo từng kỳ.
- Gốc chưa đến hạn.
- Lãi đến hạn chưa trả.
- Lãi trên gốc quá hạn phát sinh chưa thu.
- Lãi chậm trả trên tiền lãi nếu có.
- Phí đến hạn chưa trả.
- DPD của từng cấu phần và DPD tổng hợp theo quy tắc.
- Trạng thái khoản vay và điều kiện cảnh báo/thu hồi.

Thanh toán hết một khoản lãi không đồng nghĩa khoản vay đã hết quá hạn nếu gốc quá hạn vẫn còn. Thanh toán hết gốc quá hạn cũng không tự xóa lãi đến hạn chưa trả hoặc phí còn thiếu. Trạng thái “đã hết quá hạn” chỉ được xác định khi các cấu phần cần thiết đã được thanh toán hoặc xử lý theo quyết định hợp lệ.

Nếu khách hàng trả hết kỳ cũ nhưng kỳ mới vừa đến hạn mà chưa trả, khoản vay vẫn có thể còn nghĩa vụ quá hạn mới. Phải tính theo từng kỳ và ngày giá trị, không chỉ dựa vào tổng tiền đã nộp.

## 21. Tải cao, xử lý đồng thời và độ chính xác nghĩa vụ

Vào ngày đến hạn, nhiều khách hàng có thể thanh toán cùng lúc; một khách hàng cũng có thể gửi nhiều lệnh cho cùng khoản vay. Ngân hàng phải bảo đảm số gốc quá hạn, lãi và nghĩa vụ chưa đến hạn được cập nhật trên trạng thái mới nhất.

Các yêu cầu nghiệp vụ:

- Đo p95/p99 từ khi nhận tiền đến khi phân bổ xong và cập nhật số dư từng cấu phần.
- Có SLA riêng cho xác nhận tiền, phân bổ khoản thu, cập nhật DPD và thông báo hết quá hạn.
- Retry cùng mã lệnh chỉ được ghi nhận một lần, kể cả khi các lần gửi đến đồng thời.
- Hai khoản thanh toán độc lập phải được ghi nhận riêng nếu cả hai đều hợp lệ và tiền thực nhận.
- Không để hai tiến trình cùng phân bổ một khoản tiền vào cùng nghĩa vụ hoặc cùng giảm một phần gốc hai lần.
- Tính DPD theo ngày giá trị và quy tắc ngày nghỉ/cut-off đã công bố.
- Khi cơ cấu có hiệu lực, chuyển sang lịch mới từ đúng ngày hiệu lực; giữ lịch sử và trạng thái trước cơ cấu.
- Giao dịch chưa rõ kết quả phải giữ mã tham chiếu và hàng đợi tra soát; không tự chuyển sang đã trả hoặc tự phát lệnh thu mới.
- Các cấu phần gốc, lãi, phí và khoản chờ phải đối soát được với sổ phụ và sổ cái.

Tốc độ xử lý không được làm cho phần gốc chưa đến hạn bị chuyển quá hạn sai, hoặc làm cho khoản đã thanh toán có ngày giá trị hợp lệ tiếp tục bị tính quá hạn. Cũng không được xóa quá hạn khi chỉ một cấu phần đã được thanh toán.

## 22. Đối soát cuối ngày

Đối soát phải kết nối lịch trả nợ, sổ dư nợ, các khoản phải thu và dòng tiền thanh toán.

Các nội dung tối thiểu:

1. Dư nợ gốc đầu ngày/cuối ngày theo khoản vay và tranche.
2. Gốc đến hạn trong ngày theo từng kỳ.
3. Gốc đã phân bổ và gốc quá hạn còn lại.
4. Gốc chưa đến hạn.
5. Lãi phát sinh trong kỳ và lãi đến hạn chưa trả.
6. Lãi trên gốc quá hạn và lãi chậm trả trên tiền lãi nếu có.
7. Phí đến hạn, phí đã thu và phí còn thiếu.
8. Ngày đến hạn, ngày giá trị thanh toán và DPD.
9. Các khoản thanh toán một phần, phân bổ sai, reversal và điều chỉnh.
10. Các lệnh retry và các khoản thanh toán độc lập.
11. Quyết định cơ cấu, lịch cũ/lịch mới và ngày hiệu lực.
12. Các giao dịch chưa rõ kết quả, người xử lý và hạn tra soát.

Mỗi chênh lệch phải truy được đến mã khoản vay, kỳ trả nợ, mã giao dịch, cấu phần nghĩa vụ, ngày giá trị và bút toán. Không dùng một khoản điều chỉnh tổng để làm mất dấu phần gốc/lãi đang quá hạn.

## 23. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| DQ-01 | Khoản vay có 100 triệu gốc, chỉ 20 triệu đến hạn và chưa trả | Gốc quá hạn là 20 triệu; 80 triệu còn lại vẫn chưa đến hạn. |
| DQ-02 | Khách hàng trả một phần 8 triệu trên 20 triệu gốc đến hạn | Gốc quá hạn còn 12 triệu; không chuyển toàn bộ dư nợ sang quá hạn. |
| DQ-03 | Lãi 3 triệu đến hạn nhưng chưa trả, gốc đã trả đủ | Gốc không quá hạn; lãi đến hạn chưa trả được theo dõi riêng. |
| DQ-04 | Lãi phát sinh trong kỳ nhưng ngày thu chưa tới | Ghi nhận lãi phát sinh/chưa đến hạn; không phân loại thành lãi quá hạn. |
| DQ-05 | Gốc 20 triệu quá hạn, gốc 80 triệu chưa đến hạn | Tính lãi trên gốc quá hạn và lãi trong hạn trên phần chưa đến hạn theo mức tương ứng; không áp dụng lãi quá hạn cho toàn bộ 100 triệu. |
| DQ-06 | Có lãi đến hạn chưa trả và gốc quá hạn | Theo dõi riêng lãi đến hạn chưa trả và lãi phát sinh trên gốc quá hạn. |
| DQ-07 | Hợp đồng cho phép tính lãi chậm trả trên tiền lãi | Tính trên khoản lãi đến hạn chưa trả theo mức, thời gian và giới hạn được phép; không dùng cơ sở gốc quá hạn. |
| DQ-08 | Không có căn cứ tính lãi chậm trả trên tiền lãi | Không tự tạo khoản lãi chậm trả trên lãi. |
| DQ-09 | Ngày đến hạn rơi vào ngày nghỉ và hợp đồng quy định chuyển ngày | Dùng ngày đến hạn đã điều chỉnh hợp lệ để xác định quá hạn/DPD. |
| DQ-10 | Khách hàng gửi lệnh trước cut-off nhưng tiền nhận sau cut-off | Xác định ngày giá trị theo quy tắc kênh/hợp đồng; không mặc định ngày khởi tạo là ngày thanh toán. |
| DQ-11 | Một kỳ đã quá hạn, kỳ tiếp theo chưa đến hạn | Giữ riêng ngày đến hạn và số tiền của từng kỳ; không gộp gốc tương lai vào gốc quá hạn. |
| DQ-12 | Hai kỳ khác ngày đến hạn cùng chưa trả | Tính gốc quá hạn và DPD riêng cho từng kỳ; tổng hợp cấp khoản vay theo quy tắc. |
| DQ-13 | Khoản vay trả theo hạn mức quay vòng có hai lần rút khác ngày đáo hạn | Chỉ phần lần rút đã đến hạn bị quá hạn; lần rút còn thời hạn vẫn được theo dõi riêng. |
| DQ-14 | Một phần gốc quá hạn được trả nhưng lãi đến hạn chưa trả | Cập nhật riêng từng cấu phần; không đánh dấu hết quá hạn nếu điều kiện hết quá hạn chưa đạt. |
| DQ-15 | Khách hàng trả tiền chỉ đủ phí và lãi | Phí/lãi giảm theo phân bổ; gốc quá hạn không giảm nếu không có phần gốc được thu. |
| DQ-16 | Khách hàng trả tiền vượt nghĩa vụ quá hạn | Phần vượt chỉ phân bổ vào gốc chưa đến hạn khi hợp đồng/chỉ thị cho phép; cập nhật lịch và dư nợ đúng. |
| DQ-17 | Một lệnh thanh toán cùng mã được gửi lại do timeout | Chỉ một lần thu và phân bổ; DPD/số dư không bị giảm hai lần. |
| DQ-18 | Hai lệnh thanh toán độc lập cùng số tiền và cùng tài khoản nguồn | Ghi nhận riêng nếu có hai mã/chỉ thị hợp lệ và tiền thực nhận; không gộp chỉ theo số tiền. |
| DQ-19 | Cùng mã lệnh nhưng đổi khoản vay hoặc số tiền | Báo xung đột, không thay đổi nội dung lệnh gốc. |
| DQ-20 | Ngân hàng nguồn đã ghi Nợ nhưng khoản vay chưa nhận tiền | Giữ trạng thái chưa rõ, tra soát mã lệnh; không giảm gốc hoặc DPD theo giả định. |
| DQ-21 | Tiền đã nhận nhưng chưa xác định được khoản vay | Theo dõi khoản tiền chưa phân bổ; không tự chọn khoản vay để xóa quá hạn. |
| DQ-22 | Một khoản thanh toán bị phân bổ nhầm sang kỳ khác | Đảo phân bổ sai, phân bổ đúng kỳ và tính lại trạng thái quá hạn/DPD liên quan. |
| DQ-23 | Ngân hàng thực hiện quyền thu hồi trước hạn hợp lệ | Xác định phạm vi nghĩa vụ bị gọi đến hạn, ngày hiệu lực và thông báo; không tự động gọi toàn bộ khi chưa đủ điều kiện. |
| DQ-24 | Cơ cấu chỉ lùi ngày trả của phần gốc tương lai | Gốc quá hạn trước cơ cấu không tự mất; phần chưa đến hạn áp dụng lịch mới từ ngày hiệu lực. |
| DQ-25 | Cơ cấu có vốn hóa lãi được phê duyệt | Chỉ phần lãi đủ điều kiện tăng gốc; phí và lãi không được vốn hóa vẫn theo dõi riêng. |
| DQ-26 | Miễn/giảm lãi quá hạn được phê duyệt | Giảm đúng cấu phần lãi và phạm vi ngày; gốc quá hạn không đổi nếu không có khoản trả gốc. |
| DQ-27 | Cơ cấu có hiệu lực sau ngày chốt thanh toán | Xác định khoản tiền theo ngày giá trị trước/sau cơ cấu; không áp dụng lịch mới hồi tố nếu quyết định không cho phép. |
| DQ-28 | Khoản vay được trả hết gốc quá hạn nhưng còn lãi/phí đến hạn | Không đánh dấu tất toán nghĩa vụ nếu còn khoản phải trả; trạng thái quá hạn theo cấu phần còn thiếu. |
| DQ-29 | Nhiều khoản thu đồng thời vào ngày đến hạn | Cập nhật trên số dư mới nhất; không phân bổ trùng, không bỏ sót hai khoản thanh toán độc lập. |
| DQ-30 | Đối soát cuối ngày có giao dịch chưa rõ kết quả | Có mã tham chiếu, cấu phần nghĩa vụ, số tiền, ngày giá trị, trạng thái, người xử lý và hạn xử lý; không đóng ngoại lệ khi thiếu bằng chứng. |

Tách gốc quá hạn, lãi quá hạn và nghĩa vụ chưa đến hạn đạt yêu cầu khi mỗi cấu phần có số tiền, kỳ hạn, ngày giá trị, mức lãi và trạng thái riêng; chỉ phần gốc đến hạn chưa trả được ghi nhận là gốc quá hạn; lãi và phí không bị cộng nhầm vào gốc; các kỳ tương lai không bị chuyển quá hạn sai; và mọi khoản thu, retry, cơ cấu hoặc điều chỉnh đều cập nhật đúng nghĩa vụ và có thể đối soát đến từng giao dịch.
