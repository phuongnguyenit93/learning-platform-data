# Quyết toán khác số tiền đã cấp phép

Trong giao dịch thẻ, số tiền được cấp phép là căn cứ để ngân hàng phát hành chấp nhận giao dịch và thường dùng để giữ tiền hoặc hạn mức khả dụng. Số tiền đơn vị chấp nhận thẻ gửi trình bù trừ sau đó có thể thấp hơn, bằng hoặc cao hơn số tiền đã cấp phép. Chênh lệch có thể phát sinh hợp lệ do giao dịch chỉ hoàn tất sau khi cung cấp dịch vụ, tiền boa, tiền đặt cọc, điều chỉnh số lượng, tỷ giá hoặc quy tắc riêng của ngành hàng. Chênh lệch cũng có thể là dấu hiệu trình giao dịch sai, gửi trùng hoặc vượt phạm vi được phép.

Ngân hàng không được tự động coi mọi số tiền trình khác số tiền cấp phép là gian lận, cũng không được mặc nhiên chấp nhận mọi khoản vượt. Cần xác định loại giao dịch, số tiền được cấp phép, các lần cấp phép bổ sung, khoản giữ còn hiệu lực, dữ liệu trình bù trừ, đồng tiền và quy tắc mạng thẻ áp dụng. Kết quả cuối phải phản ánh đúng số tiền khách hàng thực sự có nghĩa vụ thanh toán, số tiền ngân hàng phải quyết toán với mạng thẻ và biến động của số dư/hạn mức.

## 1. Phân biệt cấp phép, trình bù trừ và quyết toán

Các bước của giao dịch thẻ có ý nghĩa khác nhau:

| Giai đoạn | Ý nghĩa | Tác động chính |
|---|---|---|
| Cấp phép (authorization) | Ngân hàng phát hành kiểm tra thẻ, rủi ro, số dư/hạn mức và chấp nhận hoặc từ chối số tiền yêu cầu. | Có thể tạo khoản giữ trên số dư khả dụng hoặc hạn mức; chưa nhất thiết ghi sổ giao dịch mua. |
| Hoàn tất giao dịch (completion/capture) | Đơn vị chấp nhận xác định số tiền cuối cùng sau khi giao hàng/cung cấp dịch vụ. | Chốt số tiền sẽ trình, có thể thấp hơn hoặc cao hơn khoản cấp phép theo quy tắc. |
| Trình bù trừ (presentment/clearing) | Ngân hàng thanh toán của đơn vị chấp nhận gửi dữ liệu giao dịch vào mạng thẻ để yêu cầu thanh toán. | Tạo dữ liệu đối chiếu giữa giao dịch được cấp phép và khoản tiền được yêu cầu thanh toán. |
| Quyết toán giữa các bên (settlement) | Nghĩa vụ tiền giữa ngân hàng phát hành, ngân hàng thanh toán và mạng thẻ được xác định/thanh toán theo cơ chế mạng. | Làm phát sinh dòng tiền và bút toán đối ứng giữa các tổ chức. |
| Ghi sổ cho chủ thẻ (posting) | Ngân hàng phát hành ghi nhận giao dịch cuối cùng vào tài khoản tiền gửi, dư nợ thẻ hoặc số dư trả trước. | Thay đổi số dư sổ, dư nợ và hạn mức khả dụng của khách hàng. |

Không dùng trạng thái “đã cấp phép” để khẳng định ngân hàng đã quyết toán. Không dùng trạng thái “đã trình bù trừ” để khẳng định tài khoản chủ thẻ đã bị ghi nợ. Cũng không dùng ngày quyết toán liên ngân hàng thay cho ngày ghi sổ của chủ thẻ nếu hai mốc khác nhau theo quy tắc sản phẩm.

## 2. Ba số tiền cần theo dõi

Một giao dịch có thể có ba giá trị khác nhau:

1. **Số tiền giao dịch tại đơn vị chấp nhận:** giá trị hàng hóa/dịch vụ bằng đồng tiền giao dịch.
2. **Số tiền trình bù trừ/quyết toán:** giá trị được mạng thẻ và các bên sử dụng để xác định nghĩa vụ giữa ngân hàng thanh toán và ngân hàng phát hành; có thể được quy đổi sang đồng tiền quyết toán.
3. **Số tiền ghi sổ cho chủ thẻ:** giá trị ghi nợ tài khoản, tăng dư nợ tín dụng hoặc giảm số dư trả trước, thường theo đồng tiền thanh toán của thẻ.

Nếu giao dịch khác đồng tiền, số tiền ghi sổ có thể khác số tiền cấp phép sau quy đổi. Phí chuyển đổi ngoại tệ hoặc phí do ngân hàng thu có thể làm số tiền ghi sổ tăng thêm theo hợp đồng. Phí liên ngân hàng, phí mạng thẻ hoặc phí interchange giữa các tổ chức không mặc nhiên là khoản được cộng trực tiếp vào nghĩa vụ của chủ thẻ.

Hồ sơ cần lưu riêng đồng tiền và số tiền ở từng lớp, tỷ giá, thời điểm áp dụng và khoản phí. Không so sánh hai con số khác đồng tiền như thể chúng cùng một đơn vị.

## 3. Vì sao số tiền cuối cùng có thể khác số tiền cấp phép?

Các nguyên nhân thường gặp:

| Nguyên nhân | Ví dụ nghiệp vụ | Cách xác định tính hợp lệ |
|---|---|---|
| Cấp phép trước khi biết số tiền cuối | Khách sạn giữ khoản dự kiến khi khách nhận phòng, chốt tiền khi trả phòng. | Đối chiếu loại dịch vụ, thời gian lưu trú, khoản phát sinh và quy tắc mạng thẻ. |
| Tiền boa | Nhà hàng cấp phép số tiền hóa đơn trước tiền boa, sau đó trình số tiền có tiền boa. | Kiểm tra ngành hàng, tỷ lệ/dung sai và quy tắc áp dụng; không tự đặt một mức chung cho mọi mạng thẻ. |
| Tiếp nhiên liệu | Trạm nhiên liệu cấp phép số tiền ước tính, sau đó trình theo lượng nhiên liệu thực tế. | Đối chiếu loại thiết bị/giao dịch và số tiền cuối theo quy tắc ngành hàng. |
| Thuê xe | Đơn vị cho thuê giữ tiền dự kiến, sau đó cộng thời gian thuê, nhiên liệu, hư hỏng hoặc khoản phát sinh hợp lệ. | Kiểm tra hợp đồng, chứng từ và các lần cấp phép bổ sung. |
| Giao hàng từng phần | Một đơn hàng được giao thành nhiều đợt; mỗi đợt có số tiền thực tế riêng. | Kiểm tra quy tắc nhiều lần capture và tổng số tiền được phép. |
| Số lượng thực tế thay đổi | Giá trị cân hàng, phí vận chuyển hoặc số lượng giao thực tế khác dự kiến. | Đối chiếu dữ liệu đơn hàng và chứng từ của đơn vị chấp nhận. |
| Tỷ giá thay đổi | Giao dịch ngoại tệ được cấp phép và ghi sổ ở các thời điểm quy đổi khác nhau. | Đối chiếu đồng tiền giao dịch, đồng tiền quyết toán, đồng tiền ghi sổ và tỷ giá theo quy tắc. |
| Thuế/phí được xác định sau | Thuế, phí dịch vụ hoặc khoản phụ thu được tính khi hoàn tất. | Xác định khoản nào thuộc giá giao dịch, khoản nào là phí riêng và có được phép trình bổ sung không. |
| Trình bù trừ muộn | Đơn vị chấp nhận gửi dữ liệu sau thời điểm cấp phép hoặc sau thời hạn thông thường. | Kiểm tra hiệu lực cấp phép, thời hạn trình và quy tắc xử lý presentment muộn. |
| Sai sót hoặc gửi trùng | Cùng một giao dịch bị trình hai lần hoặc trình số tiền không có căn cứ. | So sánh mã giao dịch, mã tham chiếu, dữ liệu bán hàng, các lần cấp phép và bút toán. |

Không phải mọi chênh lệch đều được giải thích bằng “tỷ giá” hoặc “phí”. Ngân hàng cần xác định đúng nguyên nhân và bên chịu trách nhiệm.

## 4. Số tiền trình thấp hơn số tiền cấp phép

Đây là tình huống phổ biến khi khoản cấp phép ban đầu chỉ là ước tính hoặc đơn vị chấp nhận hoàn tất giao dịch với giá trị thấp hơn.

Ví dụ: thẻ ghi nợ có số dư sổ 12.000.000 đồng. Đơn vị chấp nhận xin cấp phép 3.000.000 đồng; ngân hàng chấp nhận và giữ 3.000.000 đồng. Khi hoàn tất, đơn vị chấp nhận chỉ trình 2.700.000 đồng.

| Chỉ tiêu | Sau cấp phép | Sau ghi sổ 2.700.000 đồng |
|---|---:|---:|
| Số dư sổ | 12.000.000 | 9.300.000 |
| Khoản giữ của giao dịch | 3.000.000 | 0 |
| Số dư khả dụng | 9.000.000 | 9.300.000 |

Ngân hàng ghi nợ thực tế 2.700.000 đồng và giải phóng 300.000 đồng còn giữ. Không được ghi nợ đủ 3.000.000 đồng chỉ vì số tiền đó đã được cấp phép.

Với thẻ tín dụng, hạn mức khả dụng được giữ 3.000.000 đồng trong giai đoạn chờ. Khi ghi sổ 2.700.000 đồng, dư nợ tăng 2.700.000 đồng, khoản giữ còn lại 300.000 đồng được giải phóng và hạn mức khả dụng tăng lại tương ứng.

Với thẻ trả trước, số dư khả dụng giảm theo khoản giữ 3.000.000 đồng; khi ghi sổ 2.700.000 đồng, số dư trả trước giảm 2.700.000 đồng và phần 300.000 đồng được giải phóng.

## 5. Số tiền trình bằng số tiền cấp phép

Nếu số tiền, đồng tiền và dữ liệu giao dịch khớp, ngân hàng ghi sổ theo khoản được trình, giải phóng hoặc chuyển khoản giữ thành giao dịch đã ghi sổ. Đây là trường hợp đơn giản, nhưng vẫn cần đối chiếu mã giao dịch và tránh ghi sổ hai lần.

Ví dụ thẻ tín dụng có hạn mức 20.000.000 đồng, dư nợ đã ghi sổ 5.000.000 đồng. Giao dịch 2.000.000 đồng được cấp phép và trình đúng 2.000.000 đồng. Sau ghi sổ:
- Dư nợ tăng lên 7.000.000 đồng.
- Khoản cấp phép đang giữ cho giao dịch này được giải phóng/chuyển trạng thái.
- Hạn mức khả dụng là 13.000.000 đồng, giả định không có giao dịch hoặc phí khác.

Không được vừa giữ 2.000.000 đồng vừa trừ thêm 2.000.000 đồng vào hạn mức sau khi ghi sổ.

## 6. Số tiền trình cao hơn số tiền cấp phép

Số tiền cuối cao hơn khoản cấp phép có thể hợp lệ trong một số loại giao dịch và theo điều kiện mạng thẻ. Ví dụ nhà hàng bổ sung tiền boa, khách sạn cộng thêm ngày lưu trú hoặc đơn vị cho thuê xe cộng khoản phát sinh sau khi hoàn tất dịch vụ.

Ngân hàng phải xác định:
- Loại giao dịch và ngành hàng của đơn vị chấp nhận.
- Số tiền cấp phép ban đầu và thời điểm cấp phép.
- Có cấp phép bổ sung/incremental authorization hay không.
- Tổng số tiền đã được cấp phép qua tất cả lần cấp phép liên quan.
- Mức dung sai hoặc quy tắc hoàn tất áp dụng cho loại giao dịch đó.
- Số tiền trình cuối, đồng tiền và dữ liệu liên kết giao dịch.
- Khoản chênh lệch có được phép ghi sổ theo quy tắc mạng thẻ hay cần xử lý ngoại lệ.

Không có một tỷ lệ vượt chung áp dụng cho mọi giao dịch thẻ. Dung sai, khả năng trình vượt, thời hạn và cách xử lý phụ thuộc mạng thẻ, loại giao dịch, ngành hàng, quốc gia, sản phẩm và hợp đồng tham gia.

### 6.1. Có cấp phép bổ sung

Ví dụ đơn vị cho thuê xe xin cấp phép ban đầu 5.000.000 đồng. Trong thời gian thuê, khách hàng gia hạn và ngân hàng chấp nhận cấp phép bổ sung 1.000.000 đồng liên quan cùng giao dịch. Tổng giá trị được cấp phép là 6.000.000 đồng. Khi đơn vị chấp nhận trình 5.800.000 đồng, ngân hàng đối chiếu tổng cấp phép 6.000.000 đồng và ghi sổ 5.800.000 đồng; giải phóng phần giữ còn lại 200.000 đồng.

Không cộng hai lần khoản cấp phép bổ sung nếu thông điệp bổ sung chỉ thay thế hoặc điều chỉnh một khoản giữ cũ theo quy tắc của mạng thẻ. Hồ sơ cần thể hiện quan hệ giữa cấp phép ban đầu, các lần bổ sung và số tiền cuối.

### 6.2. Không có cấp phép bổ sung

Nếu chỉ có cấp phép 5.000.000 đồng nhưng đơn vị chấp nhận trình 5.800.000 đồng, ngân hàng không được tự giả định 800.000 đồng đã được khách hàng cấp phép. Cần kiểm tra loại giao dịch có cho phép trình vượt theo dung sai/điều kiện riêng hay không.

Nếu quy tắc cho phép và dữ liệu đáp ứng điều kiện, ngân hàng xử lý theo quy tắc mạng thẻ và theo dõi phần vượt. Nếu không có căn cứ, đưa vào ngoại lệ, xem xét quyền từ chối/điều chỉnh/tranh chấp theo thời hạn mạng thẻ. Không tự động ghi nợ tài khoản vượt số dư hoặc vượt hạn mức trái hợp đồng.

### 6.3. Tác động đến số dư và hạn mức

Ví dụ tài khoản ghi nợ có số dư sổ 10.000.000 đồng. Giao dịch được cấp phép 2.000.000 đồng và giữ tiền. Số tiền trình cuối là 2.400.000 đồng.

Nếu giao dịch được phép trình 2.400.000 đồng theo quy tắc áp dụng và khách hàng có đủ số dư/hạn mức theo điều kiện, số dư sổ sau ghi sổ là 7.600.000 đồng. Khoản giữ 2.000.000 đồng phải được chuyển trạng thái/giải phóng đúng cách; không giữ thêm 2.000.000 đồng sau khi đã ghi nợ 2.400.000 đồng.

Nếu giao dịch không được phép trình vượt, phần chênh 400.000 đồng phải được xử lý theo quy trình ngoại lệ. Ngân hàng không được tự động ghi nợ phần vượt chỉ vì tài khoản có đủ tiền.

## 7. Nhiều lần trình bù trừ từ một lần cấp phép

Một số loại giao dịch cho phép một khoản cấp phép được hoàn tất qua nhiều lần trình, chẳng hạn giao hàng từng phần hoặc dịch vụ thực hiện theo nhiều giai đoạn. Chỉ áp dụng khi loại giao dịch và quy tắc mạng thẻ cho phép.

Ví dụ một đơn hàng 6.000.000 đồng được cấp phép. Đơn vị chấp nhận giao hàng thành hai đợt:
- Presentment lần 1: 2.000.000 đồng.
- Presentment lần 2: 4.000.000 đồng.

Tổng hai lần trình là 6.000.000 đồng. Ngân hàng cần:
- Liên kết hai lần trình với cùng giao dịch gốc/cấp phép.
- Ghi sổ mỗi lần đúng một lần.
- Theo dõi tổng đã trình và phần còn lại được phép trình.
- Không giải phóng toàn bộ khoản giữ sau lần trình đầu nếu còn phần chưa hoàn tất theo quy tắc.
- Giải phóng phần chưa sử dụng khi hoàn tất hoặc hết hiệu lực.
- Từ chối/tra soát lần trình vượt tổng số tiền được phép nếu không có căn cứ bổ sung.

Nếu một lần cấp phép 6.000.000 đồng bị trình hai lần, mỗi lần 6.000.000 đồng, tổng 12.000.000 đồng, không thể coi đây là hai lần giao hàng hợp lệ chỉ vì cùng một mã cấp phép. Cần kiểm tra quy tắc multiple capture, mã lần trình, chứng từ giao hàng và tổng giới hạn. Hai lần mua độc lập phải có hai chỉ thị/cấp phép riêng hoặc bằng chứng theo quy tắc cho phép.

## 8. Tiền boa và khoản điều chỉnh sau dịch vụ

Với nhà hàng, tiền boa có thể được nhập sau khi khách hàng ký hóa đơn. Số tiền cấp phép ban đầu có thể chưa gồm tiền boa; số tiền trình cuối có thể cao hơn.

Ngân hàng cần xác định:
- Giao dịch thuộc ngành hàng nào.
- Số tiền trên hóa đơn trước tiền boa.
- Số tiền tiền boa và tổng số tiền trình.
- Quy tắc mạng thẻ về dung sai và dữ liệu cần gửi.
- Có cần cấp phép bổ sung hay không.
- Cách xử lý khi số tiền trình vượt điều kiện cho phép.

Ví dụ hóa đơn nhà hàng là 800.000 đồng, ngân hàng cấp phép 800.000 đồng. Khách hàng ghi tiền boa 120.000 đồng, tổng đơn vị chấp nhận trình 920.000 đồng. Chỉ chấp nhận phần chênh theo quy tắc áp dụng cho ngành hàng và loại giao dịch; không lấy một tỷ lệ tự đặt để áp dụng cho mọi nhà hàng hoặc mạng thẻ.

Nếu đơn vị chấp nhận trình 1.100.000 đồng nhưng chứng từ chỉ thể hiện hóa đơn 800.000 đồng và tiền boa 120.000 đồng, phần 180.000 đồng còn lại cần được xác minh. Ngân hàng phải lưu lý do chấp nhận/từ chối và hướng dẫn tranh chấp phù hợp.

## 9. Khách sạn, thuê xe và giao dịch đặt cọc

Khách sạn và đơn vị cho thuê xe thường cấp phép trước một khoản ước tính để bảo đảm thanh toán. Số tiền cuối có thể thay đổi theo thời gian sử dụng, dịch vụ phát sinh, tiền cọc hoặc điều kiện hợp đồng.

Cần phân biệt:
- Khoản cấp phép ban đầu để giữ hạn mức.
- Cấp phép bổ sung khi khách kéo dài thời gian hoặc phát sinh chi phí.
- Số tiền cuối cùng được trình khi trả phòng/trả xe.
- Khoản giữ được giải phóng nhưng chưa có presentment.
- Khoản đặt cọc thực tế được hoàn lại theo một giao dịch riêng nếu sản phẩm/đơn vị chấp nhận xử lý như vậy.

Ví dụ khách sạn giữ 8.000.000 đồng khi nhận phòng. Khi trả phòng, hóa đơn cuối là 7.200.000 đồng. Ngân hàng ghi sổ 7.200.000 đồng và giải phóng 800.000 đồng còn lại. Nếu hóa đơn cuối là 8.600.000 đồng, cần kiểm tra có cấp phép bổ sung hoặc quy tắc trình vượt hợp lệ không; không mặc định khách sạn được ghi nợ thêm 600.000 đồng.

Khoản giữ hết hiệu lực không đồng nghĩa tiền đã được hoàn từ đơn vị chấp nhận. Nếu giao dịch vẫn có thể được trình muộn theo quy tắc, ngân hàng cần áp dụng chính sách rủi ro và xử lý presentment khi đến, không coi việc giải phóng giữ là hủy giao dịch cuối cùng.

## 10. Tiếp nhiên liệu và giao dịch có số tiền ước tính

Một số thiết bị tự phục vụ cấp phép trước một mức dự kiến vì chưa biết số lượng hàng hóa/dịch vụ cuối cùng. Sau khi giao dịch hoàn tất, đơn vị chấp nhận trình số tiền thực tế.

Ví dụ trạm nhiên liệu xin cấp phép 1.500.000 đồng. Khách hàng thực tế đổ 1.050.000 đồng. Ngân hàng ghi sổ 1.050.000 đồng và giải phóng 450.000 đồng còn lại. Nếu hệ thống hiển thị khoản cấp phép như khoản chi cuối cùng, khách hàng có thể hiểu nhầm bị thu 1.500.000 đồng.

Thông báo cần phân biệt giao dịch đang giữ tiền với giao dịch đã ghi sổ. Khi khoản giữ được giải phóng, số dư khả dụng tăng lại; không phát sinh một giao dịch hoàn tiền nếu chưa có giao dịch mua được ghi sổ.

Nếu số tiền thực tế cao hơn mức cấp phép, áp dụng quy tắc ngành hàng và mạng thẻ; kiểm tra cấp phép bổ sung hoặc dung sai hợp lệ. Không tự động chấp nhận mọi khoản vượt.

## 11. Giao dịch ngoại tệ và chênh lệch tỷ giá

Số tiền cấp phép và số tiền ghi sổ có thể khác nhau do quy đổi ngoại tệ. Cần phân biệt ba trường hợp:

1. **Đơn vị chấp nhận tính tiền bằng ngoại tệ:** số tiền giao dịch là ngoại tệ; mạng thẻ có thể quy đổi sang đồng tiền quyết toán, sau đó ngân hàng phát hành quy đổi sang đồng tiền tài khoản thẻ.
2. **Khách hàng chọn chuyển đổi tiền tại đơn vị chấp nhận (DCC):** đơn vị chấp nhận/đối tác chuyển đổi báo số tiền bằng đồng tiền thẻ; khách hàng phải thấy và chấp thuận tỷ giá/phí theo quy tắc áp dụng.
3. **Ngân hàng phát hành quy đổi:** giao dịch được ghi nhận bằng đồng tiền khác đồng tiền thanh toán của thẻ; ngân hàng áp dụng tỷ giá và phí theo hợp đồng.

Ví dụ giao dịch 100 EUR được cấp phép với số tiền 2.700.000 đồng quy đổi dự kiến. Khi trình bù trừ, tỷ giá áp dụng theo quy tắc làm số tiền ghi sổ thành 2.735.000 đồng. Chênh lệch 35.000 đồng không tự động là giao dịch bị trình vượt 35.000 đồng trong cùng một đồng tiền; phải kiểm tra đồng tiền giao dịch, tỷ giá cấp phép, tỷ giá quyết toán, tỷ giá ghi sổ và phí.

Nếu khách hàng đã chọn DCC và xác nhận số tiền VND, ngân hàng cần đối chiếu đúng số tiền và tỷ giá DCC được gửi. Không tự áp dụng thêm một lần quy đổi hoặc thu phí chuyển đổi trái điều khoản.

Phí chuyển đổi ngoại tệ của ngân hàng phải được thể hiện riêng với chênh lệch do tỷ giá. Phí mạng thẻ hoặc phí ngân hàng trung gian không mặc nhiên là khoản được thu từ chủ thẻ.

## 12. Giao dịch trình muộn hoặc khoản cấp phép đã hết hiệu lực

Đơn vị chấp nhận có thể gửi dữ liệu bù trừ sau khi khoản cấp phép đã hết hiệu lực hoặc sau thời gian thông thường. Ngân hàng cần xác định:
- Thời điểm cấp phép và thời hạn hiệu lực.
- Loại giao dịch có cho phép trình muộn không.
- Ngày giao dịch, ngày trình và ngày quyết toán.
- Lý do chậm trình.
- Quy tắc mạng thẻ về trách nhiệm của ngân hàng phát hành/đơn vị chấp nhận.
- Trạng thái tài khoản/thẻ tại ngày trình.
- Khả năng ghi sổ và quyền tranh chấp của chủ thẻ.

Khoản giữ đã được giải phóng không có nghĩa đơn vị chấp nhận mất mọi quyền trình giao dịch. Nếu presentment muộn vẫn hợp lệ theo quy tắc, ngân hàng có thể phải xử lý theo nghĩa vụ mạng thẻ; cần quản lý rủi ro và thông báo khách hàng. Nếu trình muộn không hợp lệ, xử lý theo quyền từ chối/tranh chấp và thời hạn quy định.

Không ghi nợ hai lần khi khoản cấp phép ban đầu đã được ghi sổ hoặc đã có một presentment hợp lệ. Cần liên kết mã cấp phép và mã presentment để phát hiện trình lặp.

## 13. Giao dịch không có cấp phép hoặc không khớp cấp phép

Một số giao dịch ngoại lệ có thể được trình mà không có cấp phép trực tuyến tương ứng, tùy loại giao dịch, quy tắc mạng thẻ và thỏa thuận. Không thể mặc định mọi presentment không tìm thấy authorization đều vô hiệu.

Ngân hàng cần phân loại:
- Giao dịch được miễn cấp phép theo quy tắc.
- Giao dịch offline được chấp nhận trong phạm vi giới hạn.
- Giao dịch có mã cấp phép nhưng dữ liệu không khớp.
- Giao dịch cấp phép thất bại nhưng vẫn bị trình.
- Giao dịch bị trình trùng.
- Giao dịch trình sau khi thẻ bị khóa/hết hạn nhưng phát sinh trước thời điểm đó.
- Giao dịch phát sinh sau khi thẻ bị khóa và không có căn cứ ngoại lệ.

Mỗi loại có cách xử lý khác nhau. Phải xác minh mã giao dịch, dữ liệu mạng thẻ, thời điểm và bằng chứng giao dịch. Không tự ghi có lại khách hàng chỉ vì không tìm thấy mã cấp phép trong hệ thống nội bộ; có thể dữ liệu đến chậm hoặc thuộc luồng ngoại lệ hợp lệ.

## 14. Xử lý khi số tiền trình vượt giới hạn hoặc không có căn cứ

Khi số tiền trình vượt số tiền cấp phép và không thuộc điều kiện cho phép, ngân hàng cần đưa vào ngoại lệ theo quy trình mạng thẻ.

Các hành động có thể gồm:
- Đối chiếu dữ liệu cấp phép ban đầu và các lần cấp phép bổ sung.
- Kiểm tra mã giao dịch, mã đơn vị chấp nhận, mã ngành hàng và đồng tiền.
- Yêu cầu ngân hàng thanh toán cung cấp chứng từ hoặc giải trình.
- Từ chối/điều chỉnh phần không hợp lệ trong thời hạn mạng thẻ cho phép.
- Ghi nhận giao dịch tranh chấp và thông báo khách hàng theo chính sách.
- Theo dõi nghĩa vụ thanh toán với mạng thẻ riêng với kết luận trách nhiệm của chủ thẻ.
- Không tự ý ghi nợ vượt số dư/hạn mức nếu hợp đồng và quy tắc không cho phép.

Nếu giao dịch đã được quyết toán giữa các tổ chức, việc xử lý có thể cần điều chỉnh/chargeback sau đó thay vì đơn giản từ chối presentment. Ngân hàng phải tách trạng thái quyết toán liên ngân hàng với trạng thái khiếu nại và số tiền chủ thẻ phải chịu.

## 15. Bút toán và biến động số dư theo loại thẻ

### 15.1. Thẻ ghi nợ

Khi cấp phép 3.000.000 đồng, ngân hàng có thể giữ tiền; số dư sổ chưa đổi, số dư khả dụng giảm 3.000.000 đồng.

Nếu số tiền cuối được trình là 2.700.000 đồng, bút toán minh họa:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tiền gửi khách hàng | Tiền gửi khách hàng: 2.700.000 | |
| Ghi nhận nghĩa vụ thanh toán thẻ | | Phải trả/đối ứng mạng thẻ: 2.700.000 |

Khoản giữ 3.000.000 đồng được chuyển thành giao dịch đã ghi sổ và giải phóng 300.000 đồng còn lại. Không vừa giữ 3.000.000 đồng vừa ghi nợ thêm 2.700.000 đồng sau khi giao dịch đã ghi sổ.

### 15.2. Thẻ tín dụng

Khi cấp phép 3.000.000 đồng, hạn mức khả dụng giảm 3.000.000 đồng nhưng dư nợ đã ghi sổ chưa tăng. Khi trình 2.700.000 đồng:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nhận dư nợ thẻ | Phải thu chủ thẻ: 2.700.000 | |
| Ghi nhận nghĩa vụ thanh toán thẻ | | Phải trả/đối ứng mạng thẻ: 2.700.000 |

Dư nợ tăng 2.700.000 đồng; phần giữ 300.000 đồng được giải phóng. Nếu trình 3.200.000 đồng, phải kiểm tra cấp phép bổ sung/dung sai và hạn mức; không tự động ghi tăng dư nợ 3.200.000 đồng nếu không có căn cứ hợp lệ.

### 15.3. Thẻ trả trước

Khi cấp phép 3.000.000 đồng, số dư khả dụng trả trước giảm tương ứng. Nếu số tiền cuối là 2.700.000 đồng:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Giảm nghĩa vụ số dư trả trước | Nghĩa vụ số dư trả trước: 2.700.000 | |
| Ghi nhận nghĩa vụ thanh toán thẻ | | Phải trả/đối ứng mạng thẻ: 2.700.000 |

Số dư trả trước giảm 2.700.000 đồng; 300.000 đồng còn lại được giải phóng. Không tạo dư nợ tín dụng cho phần thiếu nếu sản phẩm không có cơ chế tín dụng riêng.

### 15.4. Phí và thuế

Nếu ngân hàng thu phí chuyển đổi ngoại tệ hoặc phí giao dịch, phải ghi nhận riêng theo biểu phí và sơ đồ kế toán. Nếu có thuế trên phí, ghi nhận riêng khoản thuế phải nộp. Không cộng phí vào số tiền mua hàng nếu phí được thu bằng bút toán riêng; không thu cùng một khoản phí hai lần do retry hoặc do giao dịch được trình nhiều lần theo một giao dịch gốc.

## 16. Hủy cấp phép, đảo, hoàn tiền và điều chỉnh

Các thông điệp này có tác động khác nhau:

| Nghiệp vụ | Trước ghi sổ | Sau ghi sổ |
|---|---|---|
| Reversal/hủy cấp phép | Giải phóng toàn bộ hoặc một phần khoản giữ/hạn mức. | Nếu đã ghi sổ, cần xác định thông điệp có phải điều chỉnh hợp lệ hay phải xử lý qua refund/chargeback. |
| Refund/hoàn tiền | Không thay thế khoản giữ nếu giao dịch mua chưa ghi sổ. | Ghi có lại tài khoản ghi nợ, giảm dư nợ thẻ tín dụng hoặc tăng số dư trả trước theo số tiền hoàn. |
| Điều chỉnh số tiền | Cập nhật khoản giữ/cấp phép theo quy tắc và dữ liệu mới. | Ghi nhận chênh lệch bằng bút toán điều chỉnh liên kết giao dịch gốc. |
| Chargeback/tranh chấp | Có thể phát sinh khiếu nại trước hoặc sau ghi sổ theo quy tắc. | Theo dõi khoản tranh chấp, khoản ghi có tạm thời nếu chính sách cho phép và kết quả cuối. |

Nếu số tiền trình thấp hơn cấp phép, giải phóng phần chưa sử dụng. Nếu đơn vị chấp nhận gửi reversal cho toàn bộ khoản giữ nhưng sau đó vẫn trình một khoản hợp lệ, ngân hàng phải kiểm tra quan hệ giữa thông điệp và presentment; không tự động từ chối chỉ vì khoản giữ đã được giải phóng.

Nếu giao dịch đã ghi sổ 2.700.000 đồng và đơn vị chấp nhận hoàn 500.000 đồng, ghi có 500.000 đồng theo luồng refund. Không ghi có 3.000.000 đồng là số tiền cấp phép ban đầu.

## 17. Phân biệt một giao dịch bị trình lại với hai giao dịch hợp lệ giống nhau

Đây là điểm quan trọng khi cùng người bán, cùng số tiền và cùng thẻ xuất hiện nhiều bản ghi.

| Tiêu chí | Presentment/retry trùng | Hai giao dịch độc lập |
|---|---|---|
| Ý định chủ thẻ | Một lần mua hoặc một nghĩa vụ thanh toán. | Hai lần mua riêng, chủ thẻ xác nhận riêng. |
| Mã giao dịch gốc | Cùng mã cấp phép/chỉ thị hoặc quan hệ retry được xác định. | Hai mã giao dịch và bằng chứng cấp phép/xác nhận riêng. |
| Số tiền | Có thể giống nhau. | Có thể giống nhau hoàn toàn. |
| Ghi sổ | Chỉ một lần cho cùng nghĩa vụ; bản trùng được tra soát. | Mỗi giao dịch ghi sổ một lần nếu hợp lệ. |
| Khoản giữ | Không tạo khoản giữ mới cho retry. | Mỗi giao dịch có khoản giữ riêng nếu được cấp phép. |
| Đối soát | Liên kết mọi thông điệp với giao dịch gốc. | Đối chiếu riêng từng giao dịch. |

Ví dụ chủ thẻ mua hàng 1.200.000 đồng. Đơn vị chấp nhận gửi presentment, sau đó gửi lại cùng dữ liệu do không nhận phản hồi. Nếu hai bản ghi có cùng mã giao dịch gốc và cùng nghĩa vụ, ngân hàng không được ghi nợ 2.400.000 đồng. Phải nhận diện bản trình lặp, xử lý theo quy tắc mạng thẻ và giữ một giao dịch có hiệu lực.

Nếu chủ thẻ mua hai lần riêng biệt, mỗi lần 1.200.000 đồng, có hai lần cấp phép/xác nhận và hai mã giao dịch riêng, ngân hàng có thể ghi sổ tổng 2.400.000 đồng nếu số dư/hạn mức đủ. Không tự loại giao dịch thứ hai chỉ vì cùng cửa hàng và số tiền.

Nếu một lần cấp phép được capture nhiều lần theo quy tắc giao hàng từng phần, các presentment là nhiều phần của cùng một giao dịch, không phải hai lần mua độc lập. Tổng đã trình phải được so với tổng số tiền được cấp phép và giới hạn áp dụng.

## 18. Quyền phê duyệt và trách nhiệm khi điều chỉnh số tiền

Đơn vị chấp nhận quyết định số tiền bán hàng cuối cùng và gửi dữ liệu theo hợp đồng chấp nhận thẻ. Ngân hàng phát hành quyết định cấp phép dựa trên thông tin nhận được và quản lý nghĩa vụ chủ thẻ theo quy tắc mạng thẻ/hợp đồng. Không bên nào được tự sửa dữ liệu giao dịch gốc mà không có thông điệp hoặc căn cứ hợp lệ.

Các điểm kiểm soát:
- Người bán/đơn vị chấp nhận phải có chứng từ cho số tiền cuối.
- Nếu cần cấp phép bổ sung, phải gửi yêu cầu theo đúng loại giao dịch.
- Ngân hàng phát hành phải lưu kết quả từng lần cấp phép.
- Số tiền trình phải liên kết với giao dịch/cấp phép phù hợp.
- Điều chỉnh số tiền sau khi khách hàng xác nhận phải theo quy tắc mạng thẻ và quyền của chủ thẻ.
- Khi có khiếu nại, phải xác định bên chịu trách nhiệm và thời hạn phản hồi.
- Nhân viên ngân hàng không tự thay đổi số tiền trình hoặc ghi nợ chủ thẻ chỉ để khớp sổ.

Đối với thẻ doanh nghiệp hoặc thẻ phụ, hạn mức nội bộ có thể thấp hơn hạn mức mạng thẻ. Giao dịch tăng số tiền sau cấp phép cần được đánh giá theo hạn mức sản phẩm và quy tắc ủy quyền. Nếu chủ thẻ phụ không có quyền cho khoản phát sinh, cần xử lý theo hợp đồng và quy tắc tranh chấp.

## 19. Tải cao, độ trễ và tính đúng của số dư/hạn mức

Các thời điểm mua sắm cao điểm có thể tạo nhiều cấp phép, cấp phép bổ sung và presentment cùng lúc. Ngân hàng cần bảo đảm số dư/hạn mức được tính theo tổng các khoản giữ và giao dịch đã ghi sổ, không dựa trên từng yêu cầu riêng lẻ.

Các chỉ tiêu cần theo dõi:
- Thời gian nhận và xác thực yêu cầu cấp phép.
- Thời gian kiểm tra số dư/hạn mức và trả kết quả.
- Thời gian cập nhật khoản giữ sau cấp phép.
- Thời gian nhận và đối chiếu presentment.
- Thời gian chuyển khoản giữ thành ghi sổ và giải phóng phần chênh.
- Thời gian xử lý reversal, refund và điều chỉnh.
- Tỷ lệ xử lý trong ngưỡng theo p95/p99.
- Số giao dịch cấp phép không có presentment, presentment muộn, presentment vượt và bản ghi trùng.

Ngưỡng cụ thể phải theo cam kết dịch vụ của ngân hàng và mạng thẻ. Ví dụ minh họa: 95% yêu cầu cấp phép được phản hồi trong 2 giây; 99% presentment được đối chiếu và cập nhật trạng thái trong 30 giây sau khi nhận dữ liệu hợp lệ; các khoản giữ hết hạn được rà soát theo chu kỳ vận hành đã công bố. Đây không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, phải bảo đảm:
- Một giao dịch không tạo nhiều khoản giữ hoặc nhiều bút toán do retry.
- Hai giao dịch độc lập được kiểm tra trên cùng số dư/hạn mức còn lại.
- Nhiều presentment của một giao dịch được cộng dồn đúng giới hạn.
- Số tiền trình thấp hơn cấp phép giải phóng đúng phần chưa dùng.
- Số tiền trình cao hơn cấp phép được kiểm tra theo quy tắc, không tự động chấp nhận.
- Giao dịch ngoại tệ lưu đủ tỷ giá và đồng tiền ở từng giai đoạn.
- Số dư sổ, số dư khả dụng, dư nợ và hạn mức khả dụng nhất quán.
- Timeout không dẫn tới ghi sổ lần hai hoặc giải phóng khoản giữ sai thời điểm.

## 20. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Một giao dịch có thể đã được cấp phép nhưng đơn vị chấp nhận chưa gửi presentment; hoặc presentment đã đến nhưng phản hồi xử lý bị mất. Ngân hàng phải giữ trạng thái chưa rõ cho đến khi tra cứu được.

Quy trình xử lý:
1. Lưu mã cấp phép, mã giao dịch, mã đơn vị chấp nhận, số tiền/đồng tiền, thời điểm và thẻ liên quan.
2. Tra cứu khoản giữ, số dư/hạn mức và trạng thái cấp phép gốc.
3. Khi nhận lại cùng thông điệp, tra cứu giao dịch gốc; không tạo khoản giữ hoặc ghi sổ mới.
4. Đối chiếu dữ liệu presentment với số tiền cấp phép, các lần cấp phép bổ sung và các lần capture trước.
5. Xác định chênh lệch thuộc loại hợp lệ, điều chỉnh được phép, bản ghi trùng hay ngoại lệ.
6. Nếu giao dịch đã ghi sổ, bảo đảm khoản giữ được giải phóng/chuyển trạng thái đúng.
7. Nếu không có presentment và khoản giữ hết hiệu lực, giải phóng theo quy tắc; nếu presentment đến muộn, đánh giá theo quy tắc mạng thẻ.
8. Nếu số tiền trình vượt điều kiện, chuyển tra soát/tranh chấp; không tự ghi nợ phần vượt không có căn cứ.
9. Nếu có refund/reversal, liên kết với giao dịch gốc và xác định số tiền thực tế được điều chỉnh.
10. Đối soát số dư, hạn mức, bút toán và nghĩa vụ thanh toán giữa các bên.

Đối soát cuối ngày phải so khớp theo từng mã giao dịch, không chỉ theo tổng tiền:
- Yêu cầu cấp phép và phản hồi.
- Các lần cấp phép bổ sung.
- Khoản giữ và thời điểm giải phóng.
- Presentment từng phần/tổng cộng.
- Số tiền quyết toán, đồng tiền và tỷ giá.
- Bút toán ghi sổ cho chủ thẻ.
- Reversal, refund, chargeback và điều chỉnh.
- Khoản phí và thuế.
- Trạng thái cuối cùng và ngoại lệ chưa giải quyết.

## 21. Hồ sơ và dấu vết kiểm toán

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Thẻ/chủ thể | Mã thẻ đã che theo chính sách, chủ thẻ, tài khoản/hợp đồng tín dụng/số dư trả trước liên kết. |
| Cấp phép | Mã cấp phép, số tiền, đồng tiền, thời điểm, kết quả, mã phản hồi và khoản giữ. |
| Cấp phép bổ sung | Mã liên kết, số tiền bổ sung, thời điểm, lý do và tổng số tiền được phép. |
| Đơn vị chấp nhận | Tên/mã, ngành hàng, quốc gia, kênh và chứng từ giao dịch. |
| Presentment | Mã giao dịch, số tiền trình, đồng tiền, ngày giao dịch, ngày trình và số lần capture. |
| Quyết toán | Số tiền/đồng tiền quyết toán, tỷ giá, ngày quyết toán và tham chiếu mạng thẻ. |
| Ghi sổ | Số tiền chủ thẻ bị ghi nợ/tăng dư nợ/giảm số dư trả trước, ngày ghi sổ và mã bút toán. |
| Phí | Phí ngân hàng, thuế, phí chuyển đổi và bên chịu phí theo hợp đồng. |
| Điều chỉnh | Reversal, refund, chargeback, điều chỉnh tăng/giảm và mã giao dịch gốc. |
| Đối soát | Chênh lệch giữa cấp phép, trình, quyết toán, ghi sổ và người xử lý ngoại lệ. |

Hồ sơ phải cho phép giải thích vì sao số tiền ghi sổ khác số tiền cấp phép, ai đã gửi số tiền cuối, quy tắc nào cho phép hoặc không cho phép chênh lệch, và khoản giữ/hạn mức đã được giải phóng hay chuyển thành bút toán lúc nào.

## 22. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Số tiền trình bằng cấp phép | Giao dịch được cấp phép và trình cùng số tiền/đồng tiền. | Ghi sổ một lần; chuyển khoản giữ thành giao dịch đã ghi sổ; không trừ hai lần. |
| Số tiền trình thấp hơn cấp phép | Cấp phép 3.000.000 đồng, trình 2.700.000 đồng. | Ghi nợ 2.700.000 đồng; giải phóng 300.000 đồng; số dư/hạn mức chính xác. |
| Số tiền trình cao hơn có cấp phép bổ sung | Cấp phép ban đầu 5.000.000, bổ sung 1.000.000, trình 5.800.000. | Đối chiếu tổng 6.000.000; ghi sổ theo quy tắc; giải phóng 200.000 còn lại. |
| Số tiền trình cao hơn không có bổ sung | Cấp phép 5.000.000, trình 5.800.000. | Kiểm tra dung sai/loại giao dịch; chỉ xử lý phần vượt khi có căn cứ; không tự ghi nợ trái quy tắc. |
| Tiền boa | Hóa đơn 800.000, tiền boa 120.000, trình 920.000. | Áp dụng đúng quy tắc ngành hàng; lưu chứng từ và số tiền cuối. |
| Khách sạn/thuê xe | Giữ 8.000.000, hóa đơn cuối 7.200.000. | Ghi sổ 7.200.000 và giải phóng 800.000; không giữ tiền thừa. |
| Tiếp nhiên liệu | Cấp phép 1.500.000, thực tế 1.050.000. | Ghi sổ số thực tế; giải phóng 450.000; thông báo đúng trạng thái. |
| Giao hàng từng phần | Một cấp phép 6.000.000, hai presentment 2.000.000 và 4.000.000 theo quy tắc. | Liên kết cùng giao dịch gốc; tổng ghi sổ 6.000.000; không coi presentment thứ hai là bản trùng. |
| Presentment trùng | Cùng giao dịch gốc được trình hai lần toàn bộ số tiền. | Chỉ ghi sổ một nghĩa vụ; bản trình trùng được đưa vào ngoại lệ. |
| Hai giao dịch độc lập giống nhau | Hai mã giao dịch và hai lần cấp phép riêng, cùng số tiền/người bán. | Có thể ghi sổ cả hai nếu hợp lệ và đủ số dư/hạn mức; hai bộ bút toán riêng. |
| Giao dịch ngoại tệ | Số tiền cấp phép quy đổi khác số tiền ghi sổ do tỷ giá. | Đối chiếu đồng tiền, tỷ giá và thời điểm; tách phí chuyển đổi. |
| DCC | Khách hàng chọn số tiền bằng đồng tiền thẻ và chấp thuận tỷ giá DCC. | Ghi đúng số tiền/tỷ giá đã chấp thuận; không quy đổi thêm trái điều khoản. |
| Phí ngân hàng | Có phí giao dịch/chuyển đổi theo hợp đồng. | Ghi nhận phí riêng; không nhầm phí mạng thẻ với phí chủ thẻ. |
| Presentment muộn | Khoản giữ đã hết hiệu lực nhưng giao dịch được trình sau đó. | Xử lý theo thời hạn/quy tắc mạng thẻ; không tự kết luận giao dịch vô hiệu. |
| Giao dịch không có cấp phép trực tuyến | Giao dịch thuộc loại được miễn/offline theo quy tắc hoặc là ngoại lệ. | Phân loại đúng; yêu cầu bằng chứng; không tự động chấp nhận hoặc từ chối mọi trường hợp. |
| Giao dịch đã reversal rồi vẫn presentment | Có thông điệp reversal và presentment đến sau. | Kiểm tra quan hệ thông điệp và hiệu lực; xử lý đúng khoản giữ/ghi sổ, không bỏ qua dữ liệu. |
| Refund sau ghi sổ | Giao dịch 2.700.000 được hoàn 500.000. | Ghi có 500.000; không hoàn theo số cấp phép ban đầu. |
| Thẻ ghi nợ | Giao dịch được cấp phép giữ tiền rồi trình số tiền khác. | Số dư sổ giảm đúng số trình; số dư khả dụng giải phóng phần giữ thừa. |
| Thẻ tín dụng | Giao dịch được giữ hạn mức rồi trình số tiền khác. | Dư nợ tăng đúng số trình; hạn mức khả dụng cập nhật một lần. |
| Thẻ trả trước | Giao dịch được giữ số dư rồi trình thấp hơn. | Số dư trả trước giảm số thực trình; phần giữ còn lại được giải phóng. |
| Vượt hạn mức sau điều chỉnh | Số tiền cuối làm dư nợ/hạn mức vượt điều kiện. | Kiểm tra quy tắc mạng thẻ và hợp đồng; không tự tăng hạn mức. |
| Timeout khi cấp phép | Kênh không nhận phản hồi sau yêu cầu. | Tra cứu mã gốc/khoản giữ; retry không tạo khoản giữ thứ hai. |
| Timeout khi presentment | Không nhận phản hồi xử lý bù trừ. | Tra cứu giao dịch gốc; không ghi sổ lặp. |
| Tải cao nhiều giao dịch | Nhiều cấp phép, bổ sung và presentment cùng lúc. | Số dư/hạn mức chính xác; p95/p99 theo ngưỡng; không ghi nhận trùng. |
| Đối soát cuối ngày | Có giao dịch thấp hơn, cao hơn, nhiều capture, ngoại tệ, refund và bản trình trùng. | Khớp từng mã với cấp phép, presentment, quyết toán, bút toán và phí; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng phân biệt đúng cấp phép với trình bù trừ, quyết toán và ghi sổ; giải thích được mọi chênh lệch bằng loại giao dịch, chứng từ và quy tắc áp dụng; cập nhật chính xác số dư/hạn mức; không ghi sổ trùng; và đối soát được từng giao dịch đến trạng thái cuối cùng.
