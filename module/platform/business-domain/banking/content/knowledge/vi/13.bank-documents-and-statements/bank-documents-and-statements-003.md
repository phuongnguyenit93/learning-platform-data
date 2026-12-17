# Sao kê tài khoản và cách trình bày các khoản ghi nợ, ghi có

Sao kê tài khoản là bản ghi các biến động và số dư của một tài khoản trong một khoảng thời gian. Sao kê giúp khách hàng và ngân hàng xác định khoản tiền nào đã được ghi nhận, thời điểm giao dịch có hiệu lực, số tiền bị ghi Nợ hoặc được ghi Có, phí liên quan và số dư sau từng biến động.

Sao kê phải phản ánh đúng sổ phụ tài khoản và các bút toán đã hạch toán. Một lệnh được tiếp nhận, một khoản tiền đang giữ hoặc một giao dịch đang chờ quyết toán không mặc nhiên là một dòng ghi Nợ/Ghi Có đã hoàn tất. Nếu ngân hàng cung cấp thêm thông tin giao dịch đang chờ trên kênh số, phần đó phải được phân biệt với các dòng đã hạch toán trong sao kê chính thức.

Khi đọc sao kê, cần phân biệt góc nhìn của khách hàng với góc nhìn kế toán của ngân hàng. Với tài khoản tiền gửi thanh toán, số dư là khoản ngân hàng nợ khách hàng. Vì vậy, trên sao kê khách hàng, **ghi Nợ** thường làm giảm số dư tiền gửi của khách hàng, còn **ghi Có** làm tăng số dư. Trong sổ kế toán của ngân hàng, hai chiều ghi nhận khoản nợ phải trả này có chiều ngược lại: ghi Nợ tài khoản tiền gửi phải trả làm giảm nghĩa vụ của ngân hàng, ghi Có làm tăng nghĩa vụ.

Sao kê không chỉ là danh sách số tiền. Mỗi dòng cần đủ thông tin để truy ngược đến giao dịch, chứng từ, phí, trạng thái và bút toán; tổng biến động phải giải thích được số dư đầu kỳ và cuối kỳ.

## 1. Phân biệt ghi Nợ và ghi Có theo góc nhìn khách hàng

Với tài khoản thanh toán, quy ước trình bày thông dụng trên sao kê khách hàng:

| Loại biến động | Ý nghĩa với khách hàng | Ví dụ |
|---|---|---|
| Ghi Nợ (Debit) | Tiền trong tài khoản khách hàng giảm. | Chuyển tiền đi, rút tiền mặt, thanh toán thẻ đã hạch toán, thu phí, trả nợ. |
| Ghi Có (Credit) | Tiền trong tài khoản khách hàng tăng. | Nhận chuyển khoản, nộp tiền mặt, nhận lương, hoàn tiền, nhận lãi tiền gửi. |

Ví dụ tài khoản có số dư đầu kỳ 5.000.000 đồng. Khách hàng chuyển đi 1.000.000 đồng, nhận lương 3.000.000 đồng và bị thu phí 5.000 đồng. Trên sao kê khách hàng, chuyển tiền và phí là ghi Nợ; tiền lương là ghi Có. Số dư cuối kỳ:

`Số dư cuối kỳ = Số dư đầu kỳ + Tổng ghi Có - Tổng ghi Nợ`

`= 5.000.000 + 3.000.000 - 1.005.000 = 6.995.000 đồng`

Không được dùng cùng một nhãn Nợ/Có mà không xác định góc nhìn. Trong báo cáo kế toán nội bộ, dòng ghi Nợ trên tài khoản tiền gửi phải trả của ngân hàng có thể tương ứng với dòng ghi Nợ trên sao kê khách hàng, nhưng ý nghĩa kế toán là giảm khoản nợ ngân hàng phải trả khách hàng. Các tài khoản tài sản, doanh thu, chi phí và khoản phải trả khác có quy tắc Nợ/Có riêng.

## 2. Các trường thông tin trên một dòng sao kê

Một dòng sao kê cần có đủ dữ liệu để khách hàng nhận diện giao dịch và bộ phận vận hành tra cứu được. Tùy kênh và sản phẩm, các trường có thể gồm:

| Trường | Nội dung và quy tắc |
|---|---|
| Ngày giao dịch | Ngày lệnh được thực hiện hoặc ngày sự kiện kinh tế phát sinh theo quy tắc sản phẩm. |
| Ngày hạch toán | Ngày bút toán được ghi vào sổ phụ/sổ cái. Có thể khác ngày giao dịch. |
| Ngày giá trị | Ngày dùng để xác định hiệu lực tài chính hoặc tính lãi theo sản phẩm. |
| Mã tham chiếu giao dịch | Mã duy nhất hoặc mã tra cứu liên kết với giao dịch gốc và các lần xử lý liên quan. |
| Nội dung giao dịch | Diễn giải ngắn gọn, dễ hiểu về chuyển tiền, nộp/rút tiền, phí, lãi, trả nợ hoặc điều chỉnh. |
| Bên liên quan | Tên người chuyển/nhận, đơn vị thanh toán hoặc thông tin đã được phép hiển thị. |
| Tài khoản đối ứng | Số tài khoản hoặc thông tin đối ứng được che/mask theo chính sách bảo mật. |
| Kênh giao dịch | Quầy, ATM, Mobile Banking, Internet Banking, thẻ, hệ thống thanh toán hoặc kênh khác. |
| Ghi Nợ | Số tiền làm giảm số dư tài khoản theo góc nhìn khách hàng. |
| Ghi Có | Số tiền làm tăng số dư tài khoản theo góc nhìn khách hàng. |
| Phí và thuế | Phần phí, thuế trên phí hoặc khoản thu khác nếu cần trình bày riêng. |
| Số dư sau giao dịch | Số dư sổ cái sau khi dòng giao dịch được hạch toán. |
| Trạng thái/ghi chú | Chỉ dùng để làm rõ giao dịch đã hạch toán, điều chỉnh, hoàn trả hoặc có thông tin liên quan. Giao dịch chờ phải được tách rõ. |

Không phải mọi trường đều bắt buộc hiển thị trên mọi bản sao kê. Tuy nhiên, dữ liệu gốc phải đủ để truy vết, giải thích biến động và đối soát. Nếu tên người thụ hưởng hoặc tài khoản đối ứng bị che vì lý do bảo mật, mã tham chiếu vẫn cần giúp khách hàng tra cứu.

## 3. Số dư đầu kỳ, số dư cuối kỳ và phép đối chiếu

Sao kê kỳ phải nêu rõ tài khoản, loại tiền, khoảng thời gian, số dư đầu kỳ, tổng ghi Nợ, tổng ghi Có và số dư cuối kỳ. Với tài khoản thanh toán thông thường, quan hệ kiểm tra:

`Số dư cuối kỳ = Số dư đầu kỳ + Tổng ghi Có đã hạch toán - Tổng ghi Nợ đã hạch toán`

Nếu có điều chỉnh số dư, lãi, phí, giao dịch ngoại tệ hoặc số dư âm theo hạn mức, các dòng liên quan phải được thể hiện trong kỳ để phép đối chiếu vẫn giải thích được số dư cuối kỳ. Không cộng khoản đang giữ hoặc lệnh chưa hạch toán vào tổng ghi Nợ/Ghi Có của sao kê chính thức.

Ví dụ sao kê trong một ngày:

| Ngày hạch toán | Nội dung | Ghi Nợ | Ghi Có | Số dư sau giao dịch |
|---|---|---:|---:|---:|
| 01/09 | Số dư đầu kỳ |  |  | 10.000.000 |
| 02/09 | Nhận chuyển khoản lương |  | 8.000.000 | 18.000.000 |
| 02/09 | Chuyển khoản cho người thụ hưởng B | 5.000.000 |  | 13.000.000 |
| 02/09 | Phí chuyển khoản | 5.000 |  | 12.995.000 |
| 03/09 | Nộp tiền mặt |  | 2.000.000 | 14.995.000 |
| 04/09 | Rút tiền tại ATM | 1.000.000 |  | 13.995.000 |
|  | **Tổng biến động** | **6.005.000** | **10.000.000** | **13.995.000** |

Kiểm tra: 10.000.000 + 10.000.000 - 6.005.000 = 13.995.000 đồng. Nếu số dư sau một dòng không khớp, cần kiểm tra thứ tự hạch toán, giao dịch cùng ngày, phí, khoản điều chỉnh hoặc cách sắp xếp sao kê.

## 4. Ngày giao dịch, ngày hạch toán và ngày giá trị

Ba mốc ngày có thể khác nhau và có ý nghĩa khác nhau:

- **Ngày giao dịch:** ngày khách hàng thực hiện lệnh hoặc sự kiện phát sinh.
- **Ngày hạch toán:** ngày ngân hàng ghi nhận bút toán vào sổ phụ tài khoản.
- **Ngày giá trị:** ngày dùng để tính lãi hoặc xác định hiệu lực tài chính theo sản phẩm và quy định.

Ví dụ khách hàng nộp tiền mặt sau giờ cut-off vào ngày làm việc cuối tuần. Ngân hàng có thể ghi nhận ngày tiếp nhận là ngày khách hàng nộp, nhưng ngày hạch toán hoặc ngày giá trị phụ thuộc quy tắc quầy, sản phẩm và lịch làm việc. Sao kê phải thể hiện đúng từng mốc; không đổi ngày giao dịch thành ngày hạch toán chỉ để dữ liệu trông đồng nhất.

Với chuyển tiền liên ngân hàng, ngày gửi lệnh, ngày ngân hàng ghi Nợ, ngày quyết toán và ngày ngân hàng nhận ghi Có cho người thụ hưởng có thể khác nhau. Sao kê tài khoản nguồn phải phản ánh đúng thời điểm ghi Nợ; trạng thái quyết toán hoặc thông tin tra soát có thể được cung cấp thêm nếu giao dịch chưa hoàn tất ở phía nhận.

Với tiền gửi có kỳ hạn, ngày đến hạn hợp đồng, ngày xử lý đáo hạn và ngày giá trị cũng cần được phân biệt. Sao kê tài khoản thanh toán nhận gốc/lãi thể hiện ngày ghi Có; chứng từ tiền gửi thể hiện kỳ hạn, ngày đến hạn và lãi được tính theo hợp đồng.

## 5. Phân biệt giao dịch đã hạch toán với giao dịch đang chờ

Sao kê chính thức thường phản ánh các giao dịch đã hạch toán. Kênh số có thể hiển thị thêm giao dịch đang chờ để khách hàng biết khoản tiền đã được giữ hoặc lệnh đang xử lý. Hai nhóm dữ liệu cần được phân biệt:

| Trạng thái | Hiển thị trên sao kê | Tác động đến số dư |
|---|---|---|
| Đã tiếp nhận, chưa giữ tiền | Không phải dòng ghi Nợ/Ghi Có đã hạch toán. Có thể xuất hiện trong lịch sử yêu cầu. | Số dư sổ cái và khả dụng thường chưa đổi. |
| Đã giữ tiền | Có thể hiển thị trong mục giao dịch chờ hoặc khoản giữ riêng. | Số dư sổ cái chưa đổi; số dư khả dụng giảm. |
| Đã hạch toán | Xuất hiện trong sao kê kỳ tương ứng. | Số dư sổ cái thay đổi; khoản giữ liên quan được giải phóng/chuyển đổi. |
| Đã gửi thanh toán, chờ quyết toán | Nếu đã ghi Nợ, dòng ghi Nợ xuất hiện; trạng thái chờ có thể được ghi chú riêng. | Không ghi Nợ lần hai khi chờ phản hồi. |
| Bị từ chối trước hạch toán | Không có dòng ghi Nợ/Ghi Có thành công; có thể có lịch sử từ chối. | Khoản giữ được giải phóng nếu không còn nghĩa vụ. |
| Hoàn trả/đảo sau hạch toán | Dòng hoàn/đảo mới xuất hiện, liên kết với giao dịch gốc. | Số dư thay đổi theo bút toán hoàn/đảo mới; giao dịch gốc vẫn được giữ trong lịch sử. |

Không xóa dòng giao dịch đã hạch toán khi có hoàn trả. Sao kê cần cho thấy cả giao dịch gốc và dòng hoàn/đảo để khách hàng hiểu biến động. Nếu giao dịch đang chờ không được đưa vào sao kê chính thức, ngân hàng có thể cung cấp bảng kê khoản giữ hoặc lịch sử giao dịch chờ riêng.

## 6. Cách trình bày các giao dịch ghi Nợ

Các khoản ghi Nợ thường gặp trên tài khoản thanh toán:

| Loại giao dịch | Nội dung gợi ý trên sao kê | Thông tin nên truy vết |
|---|---|---|
| Chuyển tiền nội bộ | Chuyển khoản đến [tên người nhận/đã che]. | Mã giao dịch, tài khoản nhận, số tiền, thời điểm và kênh. |
| Chuyển tiền liên ngân hàng | Chuyển tiền đến [ngân hàng nhận]. | Mã tham chiếu, người thụ hưởng, ngân hàng nhận và trạng thái thanh toán. |
| Rút tiền ATM | Rút tiền tại ATM [mã/địa điểm]. | Mã thiết bị, thời gian, số tiền và phí nếu có. |
| Rút tiền tại quầy | Rút tiền mặt tại quầy. | Mã chứng từ, chi nhánh/quầy, người nhận và xác nhận giao tiền. |
| Thanh toán thẻ | Thanh toán tại [đơn vị chấp nhận thẻ]. | Mã giao dịch thẻ, đơn vị chấp nhận, ngày giao dịch và ngày hạch toán. |
| Thu phí | Phí [loại dịch vụ]. | Mã phí, cơ sở tính, kỳ phí, phí trước thuế, thuế nếu có và mã giao dịch gốc. |
| Trả nợ khoản vay | Thanh toán khoản vay [mã hợp đồng]. | Số tiền phân bổ vào gốc, lãi, phí và khoản quá hạn nếu có. |
| Tất toán tiền gửi | Tất toán khoản tiền gửi [mã tham chiếu]. | Gốc, lãi điều chỉnh, phí và số tiền ròng chuyển đi. |
| Điều chỉnh ghi Nợ | Điều chỉnh giao dịch [mã tham chiếu]. | Lý do, giao dịch gốc, số tiền điều chỉnh và người phê duyệt. |

Nếu một giao dịch có nhiều cấu phần như tiền chuyển và phí, ngân hàng có thể trình bày thành một dòng tổng ghi Nợ hoặc nhiều dòng chi tiết. Dù trình bày cách nào, khách hàng phải xác định được tổng số tiền bị trừ và từng cấu phần. Nếu phí thu từ tài khoản khác, sao kê của mỗi tài khoản cần thể hiện đúng phần ghi Nợ và liên kết bằng mã tham chiếu.

## 7. Cách trình bày các giao dịch ghi Có

Các khoản ghi Có thường gặp:

| Loại giao dịch | Nội dung gợi ý trên sao kê | Thông tin nên truy vết |
|---|---|---|
| Nhận chuyển khoản nội bộ | Nhận tiền từ [tên người chuyển/đã che]. | Mã giao dịch, tài khoản chuyển và nội dung thanh toán. |
| Nhận chuyển khoản liên ngân hàng | Nhận tiền từ [ngân hàng gửi]. | Mã tham chiếu, ngân hàng gửi, người chuyển và trạng thái quyết toán. |
| Nộp tiền mặt | Nộp tiền mặt tại quầy. | Mã phiếu nộp, số tiền thực nhận, bảng kê mệnh giá nếu cần. |
| Nhận lương | Nhận lương [đơn vị trả]. | Mã lô chi trả, đơn vị trả và kỳ lương nếu được cung cấp. |
| Hoàn tiền | Hoàn tiền giao dịch [mã gốc]. | Giao dịch gốc, lý do hoàn và số tiền hoàn. |
| Nhận lãi tiền gửi | Lãi tiền gửi [mã khoản tiền gửi]. | Gốc tính lãi, kỳ tính, lãi trước/sau khấu trừ và ngày giá trị. |
| Giải ngân khoản vay | Giải ngân khoản vay [mã hợp đồng]. | Số tiền giải ngân, tài khoản nhận, khoản phí khấu trừ nếu có và dư nợ được ghi nhận. |
| Điều chỉnh ghi Có | Điều chỉnh giao dịch [mã tham chiếu]. | Lý do, giao dịch gốc, số tiền điều chỉnh và phê duyệt. |

Với khoản ghi Có đang chờ xác nhận hoặc bị hạn chế sử dụng, không được trình bày như tiền khả dụng nếu khách hàng chưa được phép sử dụng. Có thể hiển thị số dư sổ cái và số dư khả dụng riêng, kèm khoản đang giữ hoặc khoản ghi Có chờ xử lý.

## 8. Trình bày phí và thuế trên sao kê

Phí có thể được thu cùng giao dịch chính hoặc thành giao dịch riêng. Sao kê cần làm rõ phí do ai chịu, phí được tính cho dịch vụ nào và tổng ghi Nợ là bao nhiêu.

Ví dụ khách hàng chuyển 1.000.000 đồng, phí 5.000 đồng và thuế trên phí 500 đồng theo giả định mã dịch vụ áp dụng mức 10% trong ví dụ số học. Nếu khách hàng chịu phí, có thể trình bày:

| Nội dung | Ghi Nợ |
|---|---:|
| Chuyển tiền | 1.000.000 |
| Phí chuyển tiền | 5.000 |
| Thuế trên phí | 500 |
| **Tổng ghi Nợ** | **1.005.500** |

Mức thuế 10% chỉ là giả định minh họa; không phải kết luận về mức thuế cho mọi dịch vụ ngân hàng. Mã thuế phải được xác định theo bản chất dịch vụ và quy định có hiệu lực. Nếu phí đã bao gồm thuế hoặc thuộc diện không chịu thuế/có cách xử lý khác, sao kê và chứng từ phải thể hiện đúng trạng thái tương ứng.

Nếu ngân hàng gộp phí vào dòng giao dịch chính, nội dung cần thể hiện tổng ghi Nợ và có thể cung cấp bảng kê phí chi tiết. Không ghi toàn bộ tiền phí và thuế vào một dòng chuyển tiền làm khách hàng hiểu nhầm số tiền người thụ hưởng nhận.

## 9. Số dư sổ cái, số dư khả dụng và khoản giữ trên sao kê

Số dư sổ cái là số dư từ các bút toán đã hạch toán. Số dư khả dụng là số tiền khách hàng có thể sử dụng sau khi trừ khoản giữ, nghĩa vụ ghi Nợ chưa hạch toán và áp dụng hạn mức được phép. Hai số dư có thể khác nhau.

Ví dụ tài khoản có số dư sổ cái 10.000.000 đồng, đang có khoản giữ 2.000.000 đồng cho giao dịch thẻ và hạn mức thấu chi còn khả dụng 1.000.000 đồng. Nếu không có nghĩa vụ chờ khác, số dư khả dụng có thể là 9.000.000 đồng theo chính sách sản phẩm. Sao kê cần thể hiện số dư sổ cái theo bút toán; khoản giữ và hạn mức có thể được trình bày ở phần thông tin số dư riêng, không nhập nhầm thành giao dịch đã hạch toán.

Với tài khoản có hạn mức thấu chi, số dư tiền gửi có thể bằng 0 hoặc âm theo cách trình bày sản phẩm; hạn mức còn lại nên được thể hiện riêng. Không cộng hạn mức dự kiến hoặc đã hết hiệu lực vào số dư khả dụng.

Đối với tiền gửi có kỳ hạn, sao kê hoặc xác nhận khoản tiền gửi cần nêu số dư gốc, kỳ hạn, lãi suất, ngày bắt đầu, ngày đến hạn và trạng thái tái tục/tất toán. Không coi gốc tiền gửi có kỳ hạn là số dư khả dụng của tài khoản thanh toán trước khi khoản tiền gửi được tất toán và chuyển tiền hợp lệ.

## 10. Sao kê theo từng loại sản phẩm

### 10.1. Tài khoản thanh toán

Sao kê tài khoản thanh toán tập trung vào biến động ghi Nợ/Ghi Có, số dư sau giao dịch, phí và thông tin đối ứng. Cần thể hiện số dư đầu/cuối kỳ, tổng phát sinh và các mốc ngày có ý nghĩa. Nếu có khoản giữ, ngân hàng có thể cung cấp bảng kê riêng để khách hàng phân biệt số dư sổ cái và số dư khả dụng.

### 10.2. Thẻ ghi nợ và thẻ tín dụng

Với thẻ ghi nợ liên kết tài khoản thanh toán, giao dịch thẻ sau khi hạch toán thường làm giảm số dư tài khoản. Giai đoạn cấp phép có thể chỉ tạo khoản giữ. Khi quyết toán, số tiền thực tế có thể khác số tiền giữ do tỷ giá, tiền tip, phí hoặc điều chỉnh của đơn vị chấp nhận thẻ; sao kê cần thể hiện giao dịch đã hạch toán và khoản điều chỉnh liên quan.

Với thẻ tín dụng, sao kê thường thể hiện dư nợ đầu kỳ, giao dịch mua hàng, phí, lãi, thanh toán, hoàn tiền, dư nợ cuối kỳ, số tiền tối thiểu phải trả và ngày đến hạn thanh toán. Ghi Nợ trên sao kê thẻ thường làm tăng dư nợ phải trả của chủ thẻ; ghi Có thường làm giảm dư nợ. Đây là góc nhìn khác với sao kê tài khoản tiền gửi, vì vậy phải ghi rõ loại sản phẩm và quy ước trình bày.

### 10.3. Tiền gửi có kỳ hạn

Thông tin khoản tiền gửi cần thể hiện gốc, lãi suất, kỳ hạn, ngày gửi, ngày đáo hạn, phương thức trả lãi và chỉ thị tái tục. Khi đáo hạn, dòng ghi Có vào tài khoản thanh toán hoặc thông tin mở khoản mới phải truy vết được với khoản tiền gửi cũ. Nếu ngày đến hạn rơi vào ngày nghỉ, cần phân biệt ngày đến hạn hợp đồng, ngày xử lý và ngày giá trị.

### 10.4. Khoản vay

Sao kê khoản vay cần thể hiện dư nợ gốc đầu kỳ/cuối kỳ, lãi phát sinh, phí, khoản đến hạn, khoản đã thanh toán, khoản quá hạn và cách phân bổ tiền trả nợ. Một khoản thanh toán 1.020.000 đồng có thể được phân bổ 900.000 đồng vào gốc, 100.000 đồng vào lãi và 20.000 đồng vào phí; dư nợ gốc chỉ giảm 900.000 đồng. Không diễn giải tổng tiền trả là toàn bộ tiền gốc đã giảm.

## 11. Điều chỉnh, hoàn trả và đảo giao dịch trên sao kê

Khi phát hiện giao dịch sai hoặc cần hoàn tiền sau khi đã hạch toán, ngân hàng phải tạo giao dịch điều chỉnh/hoàn/đảo có liên kết với giao dịch gốc. Sao kê cần giữ lịch sử ban đầu và thể hiện dòng điều chỉnh mới.

| Tình huống | Cách thể hiện |
|---|---|
| Hoàn toàn bộ giao dịch ghi Nợ | Dòng ghi Có hoàn tiền, có mã tham chiếu giao dịch gốc. |
| Hoàn một phần | Dòng ghi Có số tiền hoàn thực tế; phần không hoàn vẫn giữ nguyên. |
| Đảo bút toán do ghi sai | Dòng đảo đối ứng và dòng hạch toán đúng, có tham chiếu và lý do theo quy trình. |
| Thu phí sai | Dòng hoàn phí/điều chỉnh phí; thuế và hóa đơn được xử lý theo quy định. |
| Giao dịch thẻ điều chỉnh sau quyết toán | Dòng điều chỉnh/hoàn tiền liên kết với giao dịch thẻ ban đầu. |

Không sửa trực tiếp số tiền của dòng lịch sử đã phát hành trên sao kê. Nếu sao kê được phát hành lại do lỗi trình bày hoặc lỗi dữ liệu, cần có phiên bản, ngày phát hành lại và lý do; các bút toán đã hạch toán vẫn phải được giữ nguyên.

## 12. Phân biệt gửi lại cùng lệnh với hai giao dịch hợp lệ

Khi khách hàng không nhận được phản hồi, họ có thể gửi lại lệnh. Sao kê và lịch sử giao dịch phải phản ánh một nghĩa vụ tài chính duy nhất cho cùng yêu cầu, đồng thời vẫn giữ được hai giao dịch độc lập nếu khách hàng chủ động thực hiện hai lần.

### 12.1. Cùng lệnh được gửi lại

Nếu cùng mã yêu cầu/khóa nhận diện và cùng nội dung được gửi lại do timeout, ngân hàng trả về cùng mã giao dịch và trạng thái. Sao kê chỉ có một dòng ghi Nợ/Ghi Có đã hạch toán cho nghĩa vụ đó và chỉ thu phí một lần cho cùng dịch vụ. Không tạo dòng sao kê trùng chỉ vì kênh gửi lại thông điệp.

Nếu giao dịch đã hạch toán nhưng phản hồi bị mất, sao kê vẫn phản ánh bút toán đã ghi. Lần gửi lại phải tra cứu giao dịch cũ; không ghi Nợ hoặc ghi Có lần hai. Nếu kết quả thanh toán liên ngân hàng chưa rõ, trạng thái tra cứu có thể ghi “đang xử lý/chờ xác nhận” ngoài dòng hạch toán, không tự đánh dấu thất bại.

### 12.2. Hai giao dịch hợp lệ

Hai lệnh có mã chỉ thị khác nhau là hai giao dịch độc lập, kể cả khi cùng tài khoản nguồn, cùng người thụ hưởng và cùng số tiền. Nếu cả hai được khách hàng xác nhận và đáp ứng điều kiện, sao kê có hai dòng riêng, mỗi dòng có mã tham chiếu và số dư sau giao dịch tương ứng.

Ví dụ tài khoản có số dư 5.000.000 đồng. Khách hàng chủ động chuyển 1.000.000 đồng hai lần bằng hai mã lệnh khác nhau. Sao kê có hai dòng ghi Nợ 1.000.000 đồng; số dư lần lượt còn 4.000.000 và 3.000.000 đồng. Nếu lệnh đầu tiên được gửi lại ba lần với cùng khóa, chỉ có một dòng ghi Nợ 1.000.000 đồng cho lệnh đó.

Không dùng riêng tài khoản, số tiền và người thụ hưởng để kết luận hai dòng là trùng. Việc nhận diện dựa trên mã yêu cầu, mã giao dịch và bằng chứng chỉ thị độc lập.

## 13. Chu kỳ lập, phát hành và tra cứu sao kê

Ngân hàng cần xác định chu kỳ sao kê theo sản phẩm: theo ngày, tháng, kỳ thanh toán thẻ, kỳ vay hoặc theo yêu cầu. Mỗi bản sao kê phải xác định rõ:

- Tài khoản/sản phẩm và chủ thể được quyền nhận sao kê.
- Khoảng thời gian bao gồm ngày bắt đầu và ngày kết thúc.
- Múi giờ và quy tắc chốt ngày nếu giao dịch phát sinh gần thời điểm cut-off.
- Ngày lập/phát hành sao kê và số phiên bản nếu phát hành lại.
- Số dư đầu kỳ, cuối kỳ, tổng ghi Nợ và tổng ghi Có.
- Trạng thái giao dịch nào được đưa vào sao kê chính thức và giao dịch nào được liệt kê riêng là đang chờ.
- Cách khách hàng yêu cầu sao kê giấy, sao kê điện tử hoặc tra cứu lịch sử.

Nếu giao dịch có ngày giao dịch trong kỳ nhưng ngày hạch toán ở kỳ sau, cần xác định quy tắc đưa vào sao kê. Không đưa cùng một bút toán vào hai kỳ như hai khoản phát sinh. Có thể cung cấp ngày giao dịch và ngày hạch toán riêng để khách hàng hiểu thời điểm phát sinh và thời điểm ghi sổ.

Sao kê phát hành lại phải phân biệt với sao kê bổ sung. Bản phát hành lại sửa lỗi trình bày/dữ liệu phải có dấu hiệu nhận biết phiên bản và không tạo thêm bút toán. Sao kê bổ sung có thể cung cấp giao dịch phát sinh sau thời điểm chốt theo phạm vi thời gian riêng; không được làm khách hàng hiểu nhầm là một bản sao kê cũ chưa từng tồn tại.

## 14. Bảo mật và quyền cung cấp sao kê

Sao kê chứa thông tin tài chính cá nhân hoặc tổ chức. Ngân hàng chỉ cung cấp cho chủ tài khoản, người đại diện hoặc người được ủy quyền hợp lệ trong phạm vi quyền và thời hạn. Trước khi phát hành, cần xác thực người yêu cầu và kiểm tra tài khoản/sản phẩm thuộc phạm vi được phép.

Khi cung cấp cho bên thứ ba theo yêu cầu của khách hàng, ngân hàng phải kiểm tra căn cứ chấp thuận, phạm vi dữ liệu, thời hạn và phương thức chuyển giao. Không tiết lộ số tài khoản đầy đủ, thông tin đối ứng, địa chỉ hoặc dữ liệu nhạy cảm vượt phạm vi cần thiết. Tài liệu gửi qua kênh điện tử cần bảo đảm người nhận đúng và có thể kiểm tra tính toàn vẹn theo cơ chế của ngân hàng.

Việc che/mask dữ liệu không được làm mất khả năng tra cứu giao dịch. Mã tham chiếu, ngày, số tiền, nội dung và chiều ghi Nợ/Ghi Có vẫn phải đủ để khách hàng đối chiếu. Ngân hàng cần lưu dấu vết ai yêu cầu, ai phê duyệt, thời điểm phát hành, tài khoản nào được cung cấp và kênh gửi.

## 15. Đối soát sao kê với sổ phụ, sổ cái và dữ liệu thanh toán

Sao kê phải khớp với sổ phụ tài khoản. Sổ phụ phải đối chiếu được với sổ cái và các tài khoản trung gian liên quan. Với giao dịch thanh toán, dữ liệu thông điệp gửi/nhận và quyết toán cần giải thích được trạng thái.

| Nhóm đối chiếu | Nội dung cần khớp |
|---|---|
| Sao kê và sổ phụ | Mã giao dịch, ngày hạch toán, số tiền ghi Nợ/Ghi Có, phí, thuế và số dư sau giao dịch. |
| Sổ phụ và sổ cái | Tổng số dư theo tài khoản khách hàng và tài khoản tổng hợp; bút toán Nợ/Có cân đối. |
| Sao kê và biểu phí | Mã phí, bên chịu phí, mức phí, miễn giảm, thuế và phiên bản biểu phí có hiệu lực. |
| Sao kê và chứng từ quầy | Phiếu nộp/rút, số tiền thực nhận/thực giao, bảng kê mệnh giá và xác nhận khách hàng. |
| Sao kê và hệ thống thẻ | Mã giao dịch thẻ, số tiền cấp phép, số tiền quyết toán, khoản giữ và điều chỉnh. |
| Sao kê và hệ thống thanh toán | Mã tham chiếu, thông điệp gửi/nhận, trạng thái quyết toán và khoản trả lại. |
| Sao kê và khoản vay/tiền gửi | Phân bổ gốc, lãi, phí; ngày đến hạn, ngày giá trị và số dư sản phẩm. |
| Sao kê và thông báo khách hàng | Nội dung, số tiền, trạng thái và thời điểm thông báo nhất quán với sổ đã hạch toán. |

Các ngoại lệ thường gặp:

- Sao kê có dòng nhưng sổ phụ không có: kiểm tra lỗi kết xuất, dữ liệu sao kê cũ hoặc bản ghi chưa hạch toán bị đưa nhầm vào.
- Sổ phụ có dòng nhưng sao kê thiếu: kiểm tra điều kiện lọc kỳ, ngày hạch toán, phân trang hoặc lỗi sinh sao kê.
- Tổng ghi Nợ/Ghi Có không khớp số dư cuối kỳ: kiểm tra thứ tự giao dịch, dòng điều chỉnh, giao dịch cùng ngày và số dư đầu kỳ.
- Phí bị gộp nhưng không giải thích được tổng ghi Nợ: bổ sung chi tiết phí/thuế và mã tham chiếu.
- Giao dịch chờ hiển thị như đã hạch toán: tách trạng thái và sửa cách trình bày; không thay đổi bút toán nếu sổ đã đúng.
- Hoàn tiền không liên kết giao dịch gốc: bổ sung tham chiếu và xác minh số tiền hoàn.
- Hai dòng sao kê có cùng nội dung: kiểm tra mã yêu cầu để phân biệt retry với hai giao dịch độc lập.
- Giao dịch đã ghi Nợ nhưng quyết toán chưa rõ: giữ trạng thái tra cứu, không ghi Nợ lại hoặc tự thêm dòng hoàn tiền.

Mọi sai lệch cần có mã giao dịch, số tiền, kỳ sao kê, nguyên nhân, bộ phận phụ trách và thời hạn xử lý. Nếu sao kê đã gửi khách hàng và cần phát hành lại, phải lưu phiên bản cũ, phiên bản mới và lý do thay đổi; không xóa dấu vết đã cung cấp.

## 16. Yêu cầu khi tải giao dịch và sinh sao kê ở quy mô lớn

Khi số lượng giao dịch tăng, sao kê có thể chứa nhiều dòng cùng thời điểm, giao dịch chờ phản hồi hoặc giao dịch được hạch toán muộn. Các yêu cầu nghiệp vụ cần bảo đảm khách hàng nhận được thông tin đúng và có thể đối chiếu.

**Độ trễ tra cứu:** có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho tra cứu số dư và một trang lịch sử giao dịch ở tải thiết kế. Việc sinh sao kê nhiều trang hoặc kỳ dài cần SLA riêng theo số dòng, định dạng và kênh phát hành. Ngưỡng chính thức phải được thống nhất theo năng lực và cam kết dịch vụ.

**Tính đúng số dư:** tổng ghi Nợ/Ghi Có trong sao kê phải khớp sổ phụ và số dư cuối kỳ. Không được bỏ sót hoặc nhân đôi dòng khi phân trang, xuất tệp hoặc sinh lại sao kê. Các giao dịch đồng thời phải có thứ tự hạch toán nhất quán để số dư sau từng dòng và số dư cuối kỳ không mâu thuẫn.

**Tính đúng trạng thái:** giao dịch đang giữ hoặc chờ quyết toán không được hiển thị như giao dịch đã hạch toán. Khi giao dịch được hạch toán muộn, phải xuất hiện đúng kỳ theo ngày hạch toán và quy tắc sản phẩm; không ghi lại trong kỳ cũ như một giao dịch mới.

**Gửi lại yêu cầu:** nếu khách hàng hoặc kênh yêu cầu sinh lại sao kê do timeout, ngân hàng trả cùng bản sao kê/phiên bản tương ứng hoặc xác định rõ bản phát hành mới. Không tạo thêm bút toán hoặc giao dịch tài chính. Nếu cùng yêu cầu tải nhưng hai lệnh giao dịch độc lập được thực hiện, mỗi lệnh vẫn có dòng riêng.

**Giao dịch chưa rõ kết quả:** khi timeout sau khi ghi Nợ hoặc gửi thanh toán, sao kê phản ánh đúng bút toán đã hạch toán; trạng thái thanh toán chưa rõ được hiển thị riêng. Không tự thêm dòng hoàn tiền khi chưa có bằng chứng. Sau khi hệ thống phục hồi, đối chiếu sổ phụ, sổ cái, hệ thống thanh toán và bản sao kê đã phát hành để xử lý thiếu/lặp.

## 17. Ví dụ tổng hợp: đọc sao kê có giao dịch chính và phí

Khách hàng A có số dư đầu ngày 10.000.000 đồng. A chuyển 2.000.000 đồng cho B; phí chuyển tiền là 5.000 đồng, giả sử không xét thuế. A nhận thêm 1.500.000 đồng từ C và rút tiền mặt 1.000.000 đồng.

| Ngày hạch toán | Nội dung | Ghi Nợ | Ghi Có | Số dư sau giao dịch |
|---|---|---:|---:|---:|
| 01/10 | Số dư đầu kỳ |  |  | 10.000.000 |
| 01/10 | Chuyển tiền cho B | 2.000.000 |  | 8.000.000 |
| 01/10 | Phí chuyển tiền | 5.000 |  | 7.995.000 |
| 01/10 | Nhận tiền từ C |  | 1.500.000 | 9.495.000 |
| 01/10 | Rút tiền mặt tại quầy | 1.000.000 |  | 8.495.000 |

Tổng ghi Nợ là 3.005.000 đồng; tổng ghi Có là 1.500.000 đồng; số dư cuối kỳ là 8.495.000 đồng. Khách hàng chuyển 2.000.000 đồng cho B, nhưng tổng số tiền tài khoản A giảm do lệnh và phí là 2.005.000 đồng.

Nếu phản hồi chuyển tiền bị timeout và A gửi lại cùng lệnh, sao kê chỉ có một dòng chuyển tiền và một dòng phí cho cùng giao dịch đã hạch toán. Nếu A chủ động tạo một lệnh chuyển thứ hai với mã mới, sao kê có thêm dòng ghi Nợ riêng và ngân hàng phải kiểm tra lại số dư khả dụng trước khi thực hiện.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| STMT-003-01 | Phát hành sao kê tài khoản thanh toán trong một kỳ. | Có tài khoản, loại tiền, kỳ sao kê, số dư đầu/cuối kỳ, tổng ghi Nợ/Ghi Có và ngày phát hành. |
| STMT-003-02 | Hiển thị giao dịch chuyển tiền đi và nhận tiền. | Ghi Nợ làm giảm số dư khách hàng; ghi Có làm tăng số dư; nội dung và mã tham chiếu truy vết được. |
| STMT-003-03 | Giao dịch có ngày giao dịch khác ngày hạch toán. | Thể hiện đúng hai mốc ngày; không ghi đè ngày giao dịch bằng ngày hạch toán. |
| STMT-003-04 | Sản phẩm có ngày giá trị khác ngày hạch toán. | Ngày giá trị được lưu/trình bày theo quy tắc sản phẩm; tính lãi và số dư không bị hiểu sai. |
| STMT-003-05 | Có khoản giữ hoặc giao dịch chờ chưa hạch toán. | Không đưa vào tổng ghi Nợ/Ghi Có đã hạch toán; nếu hiển thị, phải phân biệt rõ với sao kê chính thức. |
| STMT-003-06 | Giao dịch có phí và thuế thu cùng. | Tổng ghi Nợ đúng; khách hàng truy vết được tiền chính, phí, thuế và bên chịu phí. |
| STMT-003-07 | Có giao dịch hoàn tiền/đảo sau hạch toán. | Dòng điều chỉnh mới liên kết giao dịch gốc; lịch sử ban đầu không bị xóa hoặc sửa trực tiếp. |
| STMT-003-08 | Tài khoản có hạn mức thấu chi và khoản giữ. | Số dư sổ cái, số dư khả dụng, khoản giữ và hạn mức được trình bày riêng, không cộng trùng. |
| STMT-003-09 | Sao kê thẻ tín dụng hoặc khoản vay. | Phân biệt dư nợ, thanh toán, gốc, lãi, phí và số tiền tối thiểu; không dùng quy ước tiền gửi một cách máy móc. |
| STMT-003-10 | Sao kê tiền gửi có kỳ hạn. | Thể hiện gốc, lãi suất, kỳ hạn, ngày đáo hạn, chỉ thị tái tục/tất toán và các bút toán liên quan. |
| STMT-003-11 | Khách hàng gửi lại cùng lệnh sau timeout. | Chỉ một giao dịch đã hạch toán xuất hiện trên sao kê; không tạo dòng ghi Nợ/Ghi Có hoặc phí trùng. |
| STMT-003-12 | Khách hàng thực hiện hai lệnh riêng cùng số tiền/người thụ hưởng. | Hai lệnh có mã riêng được thể hiện thành hai dòng nếu cả hai đã hạch toán; số dư sau mỗi dòng đúng. |
| STMT-003-13 | Tổng ghi Nợ/Ghi Có không khớp số dư cuối kỳ. | Hệ thống phát hiện sai lệch và cho phép truy vết giao dịch/điều chỉnh; không phát hành sao kê sai. |
| STMT-003-14 | Người không có quyền yêu cầu sao kê. | Từ chối cung cấp hoặc yêu cầu bổ sung căn cứ; lưu dấu vết truy cập và quyết định. |
| STMT-003-15 | Sao kê được phát hành lại do lỗi dữ liệu/trình bày. | Có phiên bản và lý do phát hành lại; không tạo bút toán mới hoặc xóa lịch sử bản đã phát hành. |
| STMT-003-16 | Sinh sao kê nhiều trang hoặc xuất tệp ở tải thiết kế. | Không thiếu/trùng dòng khi phân trang; số dư đầu/cuối và tổng phát sinh khớp sổ phụ; đạt SLA đã thống nhất. |
| STMT-003-17 | Giao dịch đã ghi Nợ nhưng kết quả thanh toán chưa rõ. | Dòng ghi Nợ phản ánh đúng bút toán đã hạch toán; trạng thái chờ được trình bày riêng; không tự thêm dòng hoàn tiền. |
| STMT-003-18 | Đối soát sao kê với sổ phụ, sổ cái và hệ thống thanh toán. | Mã giao dịch, số tiền, ngày, phí, trạng thái và số dư khớp; ngoại lệ có người phụ trách và thời hạn. |

Khi nghiệm thu, cần kiểm tra cả nội dung từng dòng và phép tính số dư toàn kỳ. Sao kê đúng không chỉ là tệp được tạo thành công; mọi dòng phải truy vết được đến bút toán và mọi tổng số phải khớp sổ phụ. Các giao dịch chờ, hoàn trả, phí và giao dịch chưa rõ kết quả phải được trình bày đúng trạng thái.

## 19. Thuật ngữ nghiệp vụ

- **Sao kê tài khoản:** bản tổng hợp biến động và số dư của tài khoản trong một khoảng thời gian.
- **Sổ phụ:** sổ chi tiết ghi nhận các giao dịch và số dư của từng tài khoản khách hàng.
- **Sổ cái:** sổ kế toán tổng hợp các tài khoản kế toán của ngân hàng.
- **Ghi Nợ (Debit):** trên sao kê tiền gửi khách hàng, khoản làm giảm số dư tài khoản.
- **Ghi Có (Credit):** trên sao kê tiền gửi khách hàng, khoản làm tăng số dư tài khoản.
- **Ngày giao dịch:** ngày khách hàng thực hiện lệnh hoặc sự kiện phát sinh.
- **Ngày hạch toán:** ngày bút toán được ghi vào sổ.
- **Ngày giá trị:** ngày hiệu lực tài chính dùng cho tính lãi hoặc xác định hiệu lực theo sản phẩm.
- **Số dư sổ cái:** số dư hình thành từ các bút toán đã hạch toán.
- **Số dư khả dụng:** số tiền khách hàng có thể sử dụng sau khi xét khoản giữ, nghĩa vụ chờ và hạn mức được phép.
- **Khoản giữ (hold):** số tiền dành riêng cho nghĩa vụ đang chờ, thường làm giảm số dư khả dụng nhưng chưa làm giảm số dư sổ cái.
- **Đảo/hoàn giao dịch:** bút toán hoặc giao dịch mới liên kết với giao dịch gốc để hoàn lại hoặc điều chỉnh giá trị.

Quy ước hiển thị, chu kỳ sao kê, trường dữ liệu bắt buộc và thời hạn lưu trữ phải theo sản phẩm, hợp đồng, quy định và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là trình bày đúng góc nhìn khách hàng, phân biệt giao dịch đã hạch toán với giao dịch đang chờ, tách rõ phí và số tiền chính, bảo toàn lịch sử điều chỉnh và bảo đảm mọi dòng sao kê truy vết được đến sổ phụ, sổ cái và kết quả thanh toán.
