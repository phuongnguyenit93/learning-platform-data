# Tài khoản nguồn không đủ ngoại tệ cho khoản thanh toán

Khi khách hàng yêu cầu thanh toán bằng ngoại tệ, ngân hàng phải xác định số dư khả dụng đúng đồng tiền cần thanh toán tại thời điểm thực hiện. Số dư quy đổi ước tính từ một tài khoản khác không tự động trở thành ngoại tệ có thể chi trả. Nếu tài khoản nguồn không đủ ngoại tệ, ngân hàng chỉ được tiếp tục khi có phương án nguồn tiền hợp lệ, tỷ giá và phí được khách hàng chấp thuận, hồ sơ thanh toán đáp ứng yêu cầu và hạn mức/quyền phê duyệt còn hiệu lực.

Cần phân biệt ba tình huống: khách hàng có đủ ngoại tệ trong tài khoản nhưng thiếu phí; khách hàng có ngoại tệ nhưng số dư khả dụng bị giảm bởi khoản giữ/phong tỏa; và khách hàng thực sự thiếu ngoại tệ gốc, cần mua hoặc chuyển đổi từ đồng tiền khác. Mỗi tình huống có cách tính, bút toán và thông báo khác nhau.

Ngân hàng không được tự ý ghi nợ vượt số dư, tự đổi đồng tiền hoặc dùng tài khoản khác của khách hàng khi chưa có chỉ thị và căn cứ hợp lệ. Cũng không được coi một lệnh chuyển tiền gửi lại do timeout là một lệnh mới để mua ngoại tệ và ghi nợ lần hai.

## 1. Xác định đồng tiền của nghĩa vụ thanh toán

Trước khi kiểm tra tiền, ngân hàng phải xác định đồng tiền khách hàng cam kết trả cho người thụ hưởng và đồng tiền mà tài khoản nguồn đang nắm giữ.

| Đồng tiền tài khoản nguồn | Đồng tiền thanh toán | Ý nghĩa nghiệp vụ |
|---|---|---|
| Trùng đồng tiền | Trùng đồng tiền | Kiểm tra số dư khả dụng và tổng nghĩa vụ ghi nợ bằng đồng tiền đó. |
| VND | Ngoại tệ | Cần giao dịch mua ngoại tệ/chuyển đổi theo tỷ giá và điều kiện được chấp thuận. |
| Ngoại tệ A | Ngoại tệ B | Cần giao dịch bán A, mua B hoặc cơ chế chuyển đổi được sản phẩm cho phép. |
| Nhiều tài khoản/đồng tiền | Một đồng tiền thanh toán | Chỉ được phân bổ từ nhiều nguồn nếu khách hàng đã chỉ thị rõ và sản phẩm hỗ trợ. |

Ví dụ khách hàng yêu cầu chuyển 5.000 USD từ tài khoản USD. Tài khoản có số dư sổ 5.200 USD nhưng có khoản giữ 500 USD. Số dư khả dụng chỉ còn 4.700 USD; tài khoản thiếu 300 USD dù số dư sổ lớn hơn số tiền chuyển.

Nếu tài khoản VND có giá trị quy đổi tương đương 10.000 USD, điều đó không có nghĩa lệnh chuyển từ tài khoản USD đã đủ tiền. Ngân hàng phải có giao dịch mua ngoại tệ hợp lệ và khách hàng phải chấp thuận việc sử dụng VND để mua USD.

## 2. Phân biệt số dư sổ, số dư khả dụng và khoản giữ theo từng đồng tiền

Số dư ngoại tệ phải được quản lý theo đúng đồng tiền. Không cộng trực tiếp USD, EUR, JPY hoặc VND thành một số dư khả dụng duy nhất.

Một cách tính tham khảo cho từng đồng tiền:

**Số dư khả dụng ngoại tệ = Số dư sổ ngoại tệ − Khoản phong tỏa − Khoản giữ chỗ − Giao dịch ghi nợ đang chờ tính vào khả năng sử dụng + Hạn mức ngoại tệ được phép sử dụng.**

Ngân hàng phải xác định khoản nào đã được phản ánh trong số dư khả dụng để tránh trừ hai lần. Hạn mức thấu chi hoặc hạn mức tín dụng bằng ngoại tệ chỉ được cộng nếu hợp đồng cho phép đúng đồng tiền, mục đích và loại thanh toán đó.

Ví dụ tài khoản USD:

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ | 12.000 USD |
| Khoản phong tỏa | 2.000 USD |
| Khoản giữ cho giao dịch thẻ/chuyển tiền khác | 1.500 USD |
| Hạn mức ngoại tệ được phép dùng | 0 USD |
| Số dư khả dụng | 8.500 USD |

Nếu lệnh chuyển cần 8.400 USD và phí thu riêng 150 USD từ cùng tài khoản USD, tổng nghĩa vụ là 8.550 USD. Tài khoản thiếu 50 USD. Không thể kết luận đủ tiền chỉ vì số dư khả dụng lớn hơn tiền chuyển gốc.

Nếu phí được thu bằng VND từ một tài khoản khác theo điều khoản, số ngoại tệ cần có có thể chỉ là 8.400 USD. Hồ sơ lệnh phải ghi rõ đồng tiền thu phí và tài khoản chịu phí.

## 3. Xác định tổng số tiền cần có

Trước khi chấp nhận lệnh, ngân hàng cần tính tổng nghĩa vụ trên từng tài khoản và từng đồng tiền:

- Tiền gốc chuyển cho người thụ hưởng.
- Phí chuyển tiền do người chuyển chịu.
- Thuế trên phí nếu có.
- Phí ngân hàng đại lý/ngân hàng trung gian nếu khách hàng chịu theo lựa chọn phí.
- Phí chuyển đổi ngoại tệ.
- Khoản dự phòng hoặc phí bổ sung được điều khoản cho phép.
- Số dư tối thiểu phải duy trì nếu sản phẩm quy định.

Phải phân biệt lựa chọn OUR, SHA, BEN hoặc phương thức phân bổ phí tương ứng theo tuyến. Không tự suy ra toàn bộ phí ngân hàng trung gian sẽ được trừ từ tài khoản ngoại tệ của khách hàng nếu điều khoản quy định cách thu khác.

Ví dụ:
- Tiền chuyển: 4.000 USD.
- Phí chuyển tiền thu riêng: 10 USD.
- Tổng cần có trong tài khoản USD: 4.010 USD.

Nếu tài khoản có 4.000 USD khả dụng, khách hàng vẫn thiếu 10 USD nếu phí thu cùng đồng tiền. Nếu phí 10 USD được thu từ tài khoản VND theo biểu phí và khách hàng đã chấp thuận, tài khoản USD chỉ cần đủ 4.000 USD.

Không tự giảm số tiền người nhận để bù phí nếu lệnh ban đầu yêu cầu người nhận nhận đủ. Nếu phí chưa xác định chính xác do ngân hàng trung gian, phải thông báo cách ước tính và cơ chế thu theo điều khoản.

## 4. Phân loại nguyên nhân thiếu ngoại tệ

| Nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Số dư ngoại tệ thực sự không đủ | Có 2.000 USD, cần chuyển 3.000 USD. | Yêu cầu bổ sung ngoại tệ, mua ngoại tệ hoặc chọn nguồn khác theo chỉ thị. |
| Có khoản phong tỏa | Có 5.000 USD nhưng 1.500 USD bị phong tỏa. | Dùng số dư khả dụng; không tự gỡ phong tỏa. |
| Có khoản giữ đang chờ | Giao dịch thẻ/chuyển tiền khác đã giữ USD. | Tính khoản giữ; không dùng lại cùng một phần tiền. |
| Thiếu phí cùng đồng tiền | Tiền chuyển đủ nhưng thiếu phí 10 USD. | Thu phí từ nguồn khác nếu được chấp thuận hoặc yêu cầu bổ sung. |
| Hạn mức ngoại tệ không đủ | Có hạn mức nhưng đã sử dụng gần hết. | Kiểm tra hạn mức còn lại và quyền dùng cho mục đích này. |
| Chưa hoàn tất mua ngoại tệ | Khách hàng có VND nhưng chưa xác nhận tỷ giá/mua USD. | Chưa coi USD là nguồn tiền sẵn có; hoàn tất giao dịch ngoại hối trước khi thanh toán. |
| Khác đồng tiền | Có EUR nhưng cần USD. | Kiểm tra khả năng bán EUR/mua USD, tỷ giá chéo và hồ sơ cho phép. |
| Tài khoản bị hạn chế | Tài khoản ngoại tệ bị chặn ghi nợ hoặc khách hàng bị hạn chế giao dịch. | Xử lý theo trạng thái và căn cứ; nộp thêm tiền không tự gỡ hạn chế. |
| Tiền vào chưa ghi có | Khách hàng dự kiến nhận USD nhưng khoản tiền đang chuyển. | Chỉ tính khi tiền được ghi có và khả dụng theo quy tắc. |
| Phí/tỷ giá thay đổi | Báo giá hết hiệu lực làm tổng VND cần trả tăng. | Báo lại số tiền và xin chấp thuận nếu điều kiện yêu cầu. |

Thông báo “không đủ ngoại tệ” phải nêu rõ thiếu đồng tiền nào, thiếu bao nhiêu, số dư khả dụng được tính tại thời điểm nào và có bao gồm phí hay chưa. Nếu nguyên nhân là phong tỏa hoặc hạn chế, không nên hướng dẫn khách hàng nộp thêm tiền như thể đó là nguyên nhân duy nhất.

## 5. Các phương án xử lý khi tài khoản nguồn thiếu ngoại tệ

Ngân hàng cần công bố phương án được sản phẩm hỗ trợ. Khách hàng phải chọn hoặc đã chấp thuận trước phương án tự động.

| Phương án | Cách xử lý | Điều kiện cần có |
|---|---|---|
| Bổ sung đúng ngoại tệ | Khách hàng nộp/chuyển thêm ngoại tệ vào tài khoản nguồn. | Tiền đã ghi có, khả dụng và đáp ứng yêu cầu nguồn tiền. |
| Mua ngoại tệ từ VND | Khách hàng bán VND cho ngân hàng để mua đồng tiền thanh toán. | Mục đích mua ngoại tệ hợp lệ, tỷ giá/phí được chấp thuận và đủ VND. |
| Chuyển đổi từ ngoại tệ khác | Bán ngoại tệ đang có để mua đồng tiền cần thanh toán. | Sản phẩm cho phép, tỷ giá chéo và phí được xác nhận. |
| Dùng tài khoản ngoại tệ khác | Trích tiền từ tài khoản khác của khách hàng. | Khách hàng chỉ định tài khoản, có quyền sử dụng và đủ tiền. |
| Kết hợp nhiều nguồn | Phân bổ một phần từ số dư ngoại tệ, phần còn lại từ giao dịch mua ngoại tệ hoặc nguồn khác. | Khách hàng chấp thuận rõ cách phân bổ và thứ tự ghi nợ. |
| Dùng hạn mức ngoại tệ/thấu chi | Sử dụng hạn mức đã cấp. | Hợp đồng, hạn mức còn lại và mục đích thanh toán cho phép. |
| Chờ bổ sung tiền | Giữ lệnh ở trạng thái chờ trong thời hạn. | Có thời hạn, cách giữ tiền, cách thử lại và thông báo rõ. |
| Từ chối/hủy lệnh | Không thực hiện khi không có nguồn hợp lệ. | Trả lý do; giải phóng khoản giữ nếu có; không phát sinh ghi nợ ngoài phí hợp lệ đã công bố. |

Không mặc định ngân hàng được lấy tiền từ mọi tài khoản cùng CIF. Cùng một khách hàng có thể có tài khoản cá nhân, doanh nghiệp, đồng sở hữu hoặc tài khoản có hạn chế khác nhau. Chỉ sử dụng nguồn tiền đã được chỉ định và được phép.

## 6. Mua ngoại tệ từ VND để bù phần thiếu

Nếu khách hàng có tài khoản VND và muốn mua ngoại tệ để thanh toán, ngân hàng phải tách bước mua ngoại tệ khỏi bước chuyển tiền hoặc thể hiện rõ đây là giao dịch kết hợp.

Ví dụ:
- Khoản thanh toán: 4.000 USD.
- Phí chuyển tiền thu từ tài khoản USD: 10 USD.
- Tổng cần có: 4.010 USD.
- Số dư khả dụng tài khoản USD: 2.500 USD.
- Phần thiếu: 1.510 USD.
- Tỷ giá bán USD cho khách hàng đã được báo và chấp thuận: 25.100 VND/USD.
- Số VND cần dùng để mua 1.510 USD: 37.901.000 VND, chưa tính phí riêng nếu có.

Quy trình:
1. Xác định khách hàng và tài khoản VND được phép sử dụng.
2. Kiểm tra mục đích thanh toán, hồ sơ chứng minh và điều kiện mua ngoại tệ theo quy định áp dụng.
3. Báo số ngoại tệ cần mua, tỷ giá, phí, thời hạn hiệu lực và tổng VND phải trả.
4. Khách hàng xác nhận giao dịch mua ngoại tệ và phương án dùng ngoại tệ cho khoản thanh toán.
5. Kiểm tra lại số dư VND khả dụng, hạn mức và quyền phê duyệt.
6. Ghi nhận giao dịch mua ngoại tệ, tạo nguồn USD khả dụng hoặc khoản USD được phân bổ cho lệnh.
7. Kiểm tra tổng USD đã đủ cho tiền chuyển và phí.
8. Thực hiện chuyển tiền, ghi nợ USD và theo dõi kết quả thanh toán.
9. Đối soát riêng giao dịch mua ngoại tệ và giao dịch chuyển tiền, đồng thời liên kết chúng với cùng yêu cầu thanh toán.

Nếu khách hàng không chấp thuận tỷ giá hoặc báo giá hết hiệu lực, ngân hàng không được tự động ghi nợ số VND mới. Lệnh chuyển phải ở trạng thái chờ xác nhận hoặc bị hủy theo điều khoản.

## 7. Chuyển đổi từ ngoại tệ khác sang đồng tiền thanh toán

Nếu tài khoản nguồn có EUR nhưng nghĩa vụ thanh toán bằng USD, ngân hàng cần xác định khách hàng có chỉ thị bán EUR để mua USD hay không. Không quy đổi số dư EUR sang USD chỉ để hiển thị đủ tiền mà không có giao dịch ngoại hối.

Ví dụ tài khoản EUR có 3.000 EUR khả dụng, khách hàng cần 2.000 USD. Ngân hàng báo tỷ giá chéo EUR/USD và số EUR cần bán. Sau khi khách hàng xác nhận:
- Ghi nhận giao dịch bán EUR và mua USD.
- Kiểm tra phí, tỷ giá, quy tắc làm tròn và thời điểm giá trị.
- Ghi có USD vào tài khoản hoặc phân bổ trực tiếp cho khoản thanh toán theo sản phẩm.
- Chỉ thực hiện chuyển USD sau khi nguồn USD đã sẵn sàng.

Nếu tỷ giá thay đổi giữa thời điểm báo giá và thời điểm thực hiện, áp dụng thời hạn hiệu lực và cơ chế xác nhận lại. Không lấy tỷ giá niêm yết hiện tại để sửa hồi tố giao dịch đã được khách hàng chấp thuận và đã thực hiện.

## 8. Báo giá, tỷ giá, thời hạn hiệu lực và làm tròn

Một báo giá ngoại tệ cần có đủ thông tin để khách hàng biết số tiền thực tế bị trừ.

| Trường thông tin | Ý nghĩa |
|---|---|
| Đồng tiền khách hàng bán | Ví dụ VND hoặc EUR. |
| Đồng tiền khách hàng mua | Ví dụ USD. |
| Số tiền mua | Số ngoại tệ cần để bù thiếu. |
| Tỷ giá áp dụng | Giá mua/bán của ngân hàng theo chiều giao dịch. |
| Số tiền phải trả | Số tiền đồng tiền bán sau quy đổi và làm tròn. |
| Phí/thuế | Các khoản thu riêng, đồng tiền thu và bên chịu. |
| Thời điểm báo giá | Mốc xác định báo giá được tạo. |
| Thời hạn hiệu lực | Mốc cuối khách hàng có thể chấp thuận. |
| Ngày giá trị | Ngày hiệu lực mua bán/ghi nhận theo sản phẩm. |
| Quy tắc làm tròn | Số chữ số thập phân và cách làm tròn cho từng đồng tiền. |

Cần phân biệt tỷ giá mua và tỷ giá bán theo góc nhìn ngân hàng. Khi khách hàng dùng VND mua USD, ngân hàng bán USD cho khách hàng; không dùng nhầm chiều tỷ giá mua USD của ngân hàng.

Ví dụ khách hàng cần mua 1.510 USD ở tỷ giá 25.100 VND/USD. Số VND là 37.901.000. Nếu báo giá hết hiệu lực và tỷ giá mới là 25.150 VND/USD, số VND mới là 37.976.500. Chênh lệch 75.500 VND phải được khách hàng chấp thuận theo điều khoản trước khi thực hiện.

Không tự làm tròn số ngoại tệ vượt số tiền nghĩa vụ. Nếu đồng tiền có đơn vị nhỏ nhất hoặc quy tắc làm tròn riêng, phải áp dụng đúng chuẩn của đồng tiền và hệ thống thanh toán.

## 9. Hồ sơ mục đích thanh toán và điều kiện ngoại hối

Có đủ tiền không đồng nghĩa giao dịch được phép thực hiện. Với thanh toán ngoại tệ, ngân hàng cần xác định mục đích, chủ thể, loại giao dịch và hồ sơ theo quy định áp dụng.

Tùy giao dịch, hồ sơ có thể gồm:
- Hợp đồng mua bán hàng hóa/dịch vụ.
- Hóa đơn, chứng từ thanh toán.
- Hồ sơ nhập khẩu/xuất khẩu hoặc chứng từ vận chuyển nếu liên quan.
- Hợp đồng vay, lịch trả nợ hoặc chứng từ nghĩa vụ tài chính.
- Hồ sơ du học, chữa bệnh, trợ cấp hoặc mục đích cá nhân khác theo điều kiện được phép.
- Thông tin người thụ hưởng, ngân hàng nhận và quốc gia.
- Tài liệu chứng minh quan hệ giữa người trả và người nhận nếu cần.
- Tờ khai hoặc xác nhận khác theo quy trình ngân hàng và quy định hiện hành.

Danh mục hồ sơ không giống nhau cho mọi mục đích. Ngân hàng phải áp dụng quy định có hiệu lực tại thời điểm giao dịch, loại khách hàng, nơi cư trú và tuyến thanh toán. Không tự suy ra mục đích hợp lệ chỉ từ nội dung chuyển tiền.

Nếu hồ sơ thiếu hoặc không phù hợp, lệnh phải chờ bổ sung hoặc bị từ chối theo quy trình. Không mua ngoại tệ trước rồi mặc nhiên coi khoản mua đó hợp pháp cho mọi mục đích.

## 10. Hạn mức, quyền phê duyệt và nguồn tiền của khách hàng

Ngoại tệ có thể chịu nhiều giới hạn đồng thời:
- Hạn mức giao dịch theo khách hàng/tài khoản/ngày.
- Hạn mức mua ngoại tệ theo sản phẩm và mục đích.
- Hạn mức chuyển tiền theo kênh và tuyến.
- Hạn mức phê duyệt của người lập/người duyệt.
- Hạn mức thấu chi hoặc tín dụng ngoại tệ nếu có.
- Giới hạn của ngân hàng trung gian hoặc hệ thống thanh toán.

Nếu khách hàng doanh nghiệp có quy tắc hai cấp phê duyệt, cả giao dịch mua ngoại tệ và khoản thanh toán phải được phê duyệt đúng phạm vi. Một chữ ký chấp thuận mua USD không nhất thiết đồng nghĩa người ký đã phê duyệt nội dung chuyển tiền, người nhận và phí nếu hai nghiệp vụ có quyền khác nhau.

Nếu thay đổi số tiền mua ngoại tệ, tỷ giá, tài khoản nguồn, đồng tiền hoặc người thụ hưởng sau phê duyệt, ngân hàng cần xác định có phải phê duyệt lại. Không dùng phê duyệt cũ để ghi nợ số VND hoặc số ngoại tệ khác với nội dung đã được xác nhận.

## 11. Dùng nhiều tài khoản nguồn hoặc kết hợp nguồn tiền

Một số sản phẩm cho phép khách hàng chỉ định nhiều nguồn, ví dụ dùng 2.000 USD sẵn có và mua thêm 2.000 USD từ VND. Việc kết hợp phải được thể hiện rõ trong chỉ thị.

| Nguồn | Số tiền đóng góp | Điều kiện |
|---|---:|---|
| Tài khoản USD | 2.000 USD | Số dư khả dụng đủ và được chỉ định. |
| Mua USD từ VND | 2.000 USD | Có báo giá, chấp thuận, đủ VND và hồ sơ ngoại hối. |
| Tổng nguồn USD | 4.000 USD | Phải đủ trước khi gửi khoản thanh toán 4.000 USD. |

Nếu một nguồn thất bại, ngân hàng phải xác định lệnh có tiếp tục bằng nguồn còn lại hay không. Không tự tăng phần mua ngoại tệ để bù thiếu nếu khách hàng chỉ chấp thuận số lượng cố định. Nếu khách hàng cho phép mua đủ phần thiếu theo tỷ giá tại ngày xử lý, điều khoản phải nêu rõ cách tính và giới hạn tối đa.

Với tài khoản đồng sở hữu, tài khoản doanh nghiệp hoặc tài khoản có ủy quyền, kiểm tra quyền sử dụng từng nguồn. Không chuyển tiền giữa các tài khoản chỉ vì chúng có cùng CIF.

## 12. Thanh toán một phần và số tiền còn thiếu

Không mặc định ngân hàng được gửi một phần ngoại tệ khi nguồn không đủ. Việc thanh toán một phần chỉ được thực hiện khi:
- Người thụ hưởng chấp nhận thanh toán nhiều lần hoặc nghĩa vụ được phép chia.
- Khách hàng đã chỉ thị rõ số tiền từng phần.
- Phí, tỷ giá và ngày giá trị của từng phần được xác định.
- Mỗi phần có mã tham chiếu và trạng thái riêng.
- Phần còn thiếu có lịch hoặc chỉ thị xử lý rõ ràng.

Ví dụ khách hàng cần chuyển 10.000 USD nhưng chỉ có 6.000 USD khả dụng. Nếu người nhận yêu cầu nhận đủ một lần, ngân hàng phải từ chối/chờ bổ sung hoặc mua thêm ngoại tệ theo chỉ thị. Không tự chuyển 6.000 USD rồi tạo khoản nợ 4.000 USD.

Nếu hợp đồng cho phép trả hai đợt 6.000 USD và 4.000 USD, phải ghi nhận hai khoản thanh toán có quan hệ với cùng nghĩa vụ thương mại nhưng mã giao dịch riêng. Phí có thể phát sinh theo từng lần; phải thông báo trước.

## 13. Khi khách hàng không đủ VND để mua ngoại tệ

Nếu khách hàng chọn mua ngoại tệ từ VND nhưng tài khoản VND không đủ, ngân hàng phải tính lại tổng tiền cần có bằng VND, gồm:
- Giá trị ngoại tệ cần mua theo tỷ giá bán.
- Phí giao dịch ngoại hối nếu có.
- Phí chuyển tiền thu bằng VND.
- Thuế trên phí nếu có.
- Số dư tối thiểu phải duy trì.

Nếu thiếu VND, áp dụng chính sách từ chối, chờ bổ sung hoặc sử dụng hạn mức VND đã cấp nếu hợp đồng cho phép. Không tự sử dụng thấu chi VND để mua ngoại tệ nếu sản phẩm/hạn mức không cho phép mục đích đó.

Nếu tỷ giá thay đổi trong thời gian chờ, cần báo lại tổng VND. Không giữ nguyên số VND đã báo nhưng mua thiếu ngoại tệ mà không thông báo khách hàng.

## 14. Lệnh định kỳ và lệnh theo lô bằng ngoại tệ

Với lệnh định kỳ, số dư ngoại tệ tại ngày tạo lịch không bảo đảm đủ tại ngày đến hạn. Ngân hàng cần xác định:
- Ngày kiểm tra số dư và giờ cut-off của đồng tiền/tuyến.
- Có giữ ngoại tệ trước ngày thực hiện hay không.
- Nếu thiếu, chờ bổ sung hay thử lại bao nhiêu lần.
- Có tự mua ngoại tệ theo tỷ giá ngày thực hiện hay phải xin xác nhận lại.
- Hồ sơ mục đích thanh toán còn hiệu lực không.
- Hạn mức và quyền phê duyệt có cần kiểm tra lại không.

Với lệnh theo lô, cần quy định xử lý toàn lô hoặc từng dòng. Nếu một tài khoản nguồn thiếu USD, các dòng dùng tài khoản đó có thể thất bại; các dòng từ tài khoản khác chỉ được xử lý độc lập nếu cơ chế lô cho phép. Không báo cả lô thành công khi chỉ một số dòng đủ tiền.

Nếu cùng một file được gửi lại do timeout, phải tra cứu mã file/lệnh gốc và trạng thái từng dòng. Không mua ngoại tệ hoặc ghi nợ lại cho các dòng đã thực hiện.

## 15. Bút toán khi mua ngoại tệ và thực hiện thanh toán

Bút toán cụ thể phụ thuộc sơ đồ tài khoản và cách ngân hàng thiết kế sản phẩm. Các ví dụ sau minh họa bản chất, không thay thế quy định kế toán nội bộ.

### 15.1. Mua USD từ VND và ghi có tài khoản USD

Giả sử khách hàng mua 1.510 USD với tỷ giá 25.100 VND/USD, tổng VND là 37.901.000. Ngân hàng ghi nợ tài khoản VND và ghi có tài khoản USD của khách hàng:

| Bút toán minh họa | Nợ | Có |
|---|---:|---:|
| Bán USD cho khách hàng | Tiền gửi khách hàng VND: 37.901.000 VND | |
| Ghi có ngoại tệ mua được | | Tiền gửi khách hàng USD: 1.510 USD |

Trong hệ thống kế toán đa tiền tệ, các vế được quy đổi theo đồng tiền hạch toán của ngân hàng và có thể phát sinh tài khoản vị thế ngoại tệ/lãi lỗ kinh doanh ngoại hối. Không cộng số VND và USD như cùng một đơn vị trên một bút toán cân đối đơn giản.

### 15.2. Ghi nợ USD để chuyển tiền

Sau khi tài khoản USD có đủ 4.010 USD, ngân hàng chuyển 4.000 USD và thu phí 10 USD:

| Bút toán minh họa | Nợ | Có |
|---|---:|---:|
| Ghi nợ tiền gửi khách hàng USD | Tiền gửi khách hàng USD: 4.000 USD | |
| Ghi nhận nghĩa vụ thanh toán | | Phải trả/đối ứng thanh toán USD: 4.000 USD |
| Thu phí chuyển tiền | Tiền gửi khách hàng USD: 10 USD | |
| Ghi nhận doanh thu phí | | Doanh thu phí: 10 USD |

Nếu có thuế trên phí, ghi nhận riêng khoản thuế phải nộp. Tài khoản đối ứng thực tế có thể là nostro, tài khoản thanh toán liên ngân hàng hoặc tài khoản trung gian theo tuyến.

### 15.3. Lệnh bị từ chối trước khi chuyển

Nếu lệnh chưa ghi nợ USD và chưa gửi ra tuyến, không tạo bút toán chuyển tiền. Nếu đã giữ tiền, giải phóng đúng khoản giữ. Nếu giao dịch mua ngoại tệ đã hoàn tất trước đó, số USD mua được vẫn phải được xử lý theo chỉ thị và điều khoản: để lại trong tài khoản USD, bán lại theo một giao dịch mới có chấp thuận, hoặc xử lý theo sản phẩm. Không tự động đảo giao dịch ngoại hối theo tỷ giá cũ nếu tỷ giá đã thay đổi.

### 15.4. Lệnh đã ghi nợ nhưng chưa rõ kết quả

Giữ bút toán ghi nợ và khoản đối ứng theo trạng thái thanh toán. Không ghi có lại khách hàng chỉ vì timeout. Tra cứu mã thanh toán, tài khoản nostro và phản hồi ngân hàng nhận trước khi kết luận thất bại hoặc hoàn tiền.

### 15.5. Hoàn tiền sau khi giao dịch ngoại tệ đã thực hiện

Nếu khoản thanh toán USD bị trả lại và ngân hàng nhận lại USD, ghi nhận tiền hoàn thực tế và ghi có vào tài khoản USD hoặc nguồn hoàn theo điều khoản. Nếu khách hàng đã bị ghi nợ VND để mua USD, không tự động hoàn VND theo tỷ giá cũ. Việc bán lại USD sang VND là giao dịch ngoại hối mới, có tỷ giá tại thời điểm thực hiện và cần căn cứ/chấp thuận phù hợp.

## 16. Phí, thuế và chênh lệch tỷ giá

Phải tách các thành phần:
- Tiền gốc ngoại tệ chuyển cho người nhận.
- Phí mua/bán ngoại tệ.
- Phí chuyển tiền.
- Phí ngân hàng đại lý.
- Thuế trên phí.
- Chênh lệch tỷ giá do thời điểm giao dịch.
- Khoản thiếu/hoàn do trả lại một phần.

Nếu khách hàng mua 1.510 USD rồi thanh toán không thành công, phí mua ngoại tệ và phí chuyển tiền có thể có cách xử lý khác nhau. Không hoàn phí chuyển tiền nếu biểu phí quy định phí phát sinh khi tiếp nhận/xử lý; nhưng cũng không thu lại phí do cùng một lệnh được retry. Mọi khoản thu phải có căn cứ, thời điểm phát sinh và đồng tiền thu.

Nếu hoàn USD về tài khoản USD, số USD thực nhận là cơ sở ghi có. Nếu khách hàng yêu cầu quy đổi lại sang VND, phải báo tỷ giá mới và xác nhận trước khi thực hiện. Chênh lệch tỷ giá không được ghi nhầm thành phí.

## 17. Trạng thái lệnh khi thiếu ngoại tệ

| Trạng thái | Ý nghĩa | Thông tin cần hiển thị |
|---|---|---|
| Đã tiếp nhận | Ngân hàng nhận yêu cầu. | Chưa khẳng định đủ tiền hoặc đã mua ngoại tệ. |
| Thiếu ngoại tệ | Số dư khả dụng đồng tiền thanh toán không đủ. | Số tiền cần, số tiền có, số thiếu và đồng tiền. |
| Chờ bổ sung ngoại tệ | Khách hàng được phép nộp thêm trong thời hạn. | Hạn cuối, số tiền thiếu và điều kiện thử lại. |
| Chờ báo giá/chấp thuận | Cần mua/chuyển đổi ngoại tệ. | Số tiền mua, tỷ giá, phí và thời hạn hiệu lực. |
| Chờ phê duyệt | Thiếu chữ ký hoặc quyền duyệt. | Người cần duyệt và nội dung cần xác nhận. |
| Đã mua ngoại tệ | Giao dịch ngoại hối đã hoàn tất. | Số tiền mua, tỷ giá, số VND bị trừ và mã giao dịch FX. |
| Đủ nguồn ngoại tệ | Tổng nguồn ngoại tệ đã khả dụng/được phân bổ đủ. | Số tiền đã giữ và tổng nghĩa vụ còn lại. |
| Đã chấp nhận thanh toán | Lệnh đủ điều kiện và được nhận xử lý. | Mã lệnh, đồng tiền, số tiền, phí và ngày xử lý. |
| Đang gửi/đang xử lý | Đã gửi ra tuyến thanh toán. | Mã tham chiếu và thời điểm gửi. |
| Đã quyết toán/đã ghi có | Có bằng chứng theo từng chặng. | Ngày quyết toán/ghi có và số tiền thực tế. |
| Bị từ chối/hết hạn | Không đủ nguồn hoặc điều kiện không đáp ứng. | Lý do, khoản giữ được giải phóng và cách xử lý tiền FX đã mua. |
| Chưa rõ kết quả | Đã gửi nhưng chưa nhận phản hồi cuối. | Mã giao dịch gốc, trạng thái tra soát và không yêu cầu tạo lệnh mới. |

Không gộp “đã mua ngoại tệ”, “đủ nguồn”, “đã gửi thanh toán” và “đã ghi có người nhận” thành một trạng thái thành công. Đây là các sự kiện riêng và có thể xảy ra ở các thời điểm khác nhau.

## 18. Phân biệt gửi lại cùng lệnh với hai khoản thanh toán độc lập

Một lệnh chuyển ngoại tệ có thể được gửi lại do timeout hoặc mất phản hồi. Nếu đó là cùng chỉ thị, ngân hàng phải tra cứu lệnh gốc, không mua ngoại tệ và ghi nợ thêm lần nữa.

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã chỉ thị | Cùng mã lệnh/khóa chống lặp. | Mỗi lệnh có mã riêng. |
| Ý định | Một khoản thanh toán, gửi lại để lấy trạng thái/tiếp tục. | Hai khoản thanh toán được khách hàng xác nhận riêng. |
| Giao dịch mua ngoại tệ | Dùng kết quả mua ngoại tệ đã liên kết với lệnh gốc. | Mỗi lệnh có thể cần giao dịch FX riêng theo số tiền và tỷ giá được chấp thuận. |
| Ghi nợ ngoại tệ | Chỉ một lần cho lệnh gốc. | Mỗi lệnh ghi nợ một lần nếu đủ nguồn và được chấp nhận. |
| Phí | Không thu trùng do retry. | Có thể thu phí riêng từng lệnh theo biểu phí. |
| Đối soát | Các lần gửi lại liên kết với cùng mã gốc và giao dịch FX. | Đối soát riêng từng lệnh, từng giao dịch FX và bút toán. |

Ví dụ khách hàng yêu cầu chuyển 4.000 USD, lệnh FX đã mua đủ phần thiếu và thanh toán đã gửi đi. Kênh bị timeout rồi gửi lại cùng mã. Ngân hàng phải trả trạng thái lệnh gốc; không mua thêm USD, không ghi nợ 4.000 USD lần hai và không thu phí chuyển tiền lần hai.

Nếu khách hàng chủ động xác nhận hai lệnh riêng, mỗi lệnh 4.000 USD, mỗi lệnh có mã và phê duyệt riêng, ngân hàng có thể thực hiện cả hai nếu tổng nguồn USD, phí, hạn mức và hồ sơ đáp ứng. Không coi hai lệnh là trùng chỉ vì cùng người nhận và số tiền.

Nếu mã lệnh giống nhau nhưng số tiền, đồng tiền hoặc người thụ hưởng thay đổi, phải báo xung đột nội dung; không ghi đè lệnh gốc. Khách hàng cần tạo lệnh mới và xác nhận/phê duyệt lại.

## 19. Xử lý giao dịch chưa rõ kết quả và đối soát

Timeout sau khi mua ngoại tệ hoặc gửi thanh toán không chứng minh giao dịch thất bại. Ngân hàng phải xác định riêng trạng thái giao dịch FX và trạng thái chuyển tiền.

Quy trình:
1. Giữ mã lệnh thanh toán, mã giao dịch FX, số tiền/đồng tiền, tài khoản nguồn và thời điểm.
2. Kiểm tra giao dịch mua ngoại tệ đã ghi nợ VND và ghi có USD chưa.
3. Kiểm tra USD đã được giữ, ghi nợ hoặc phân bổ cho thanh toán chưa.
4. Tra cứu mã tham chiếu tuyến thanh toán và phản hồi ngân hàng trung gian/thụ hưởng.
5. Nếu lệnh đã được gửi hoặc ghi nợ, không tạo lệnh mới và không mua lại ngoại tệ cho cùng chỉ thị.
6. Nếu thanh toán chưa gửi và giao dịch FX đã hoàn tất, xử lý số USD mua được theo trạng thái tài khoản và điều khoản; không tự đảo tỷ giá.
7. Nếu thanh toán bị từ chối, giải phóng khoản giữ hoặc ghi nhận hoàn theo kết quả thực tế.
8. Nếu tiền hoàn về bằng ngoại tệ, ghi có theo số thực nhận; nếu cần quy đổi, lập giao dịch FX riêng.
9. Nếu chưa xác định được, đưa vào tra soát có người phụ trách và thời hạn cập nhật.
10. Đối soát riêng giao dịch FX, chuyển tiền, phí, số dư và tài khoản nostro.

Đối soát cuối ngày phải khớp:
- Chỉ thị mua ngoại tệ và báo giá khách hàng chấp thuận.
- Số tiền VND ghi nợ và số ngoại tệ ghi có.
- Giao dịch chuyển tiền gắn với nguồn ngoại tệ đó.
- Số tiền, đồng tiền và phí đã ghi nợ khách hàng.
- Thông điệp gửi, phản hồi tuyến và trạng thái quyết toán.
- Tiền hoàn thực tế, tỷ giá hoàn nếu có và bút toán ghi có.
- Khoản giữ còn tồn tại và trạng thái giải phóng.
- Các lệnh retry và các lệnh độc lập có mã riêng.

Không chỉ đối chiếu tổng số VND mua ngoại tệ hoặc tổng USD chuyển đi. Tổng có thể cân bằng trong khi một lệnh mua ngoại tệ bị ghi nhận hai lần hoặc một lệnh thanh toán bị gửi trùng.

## 20. Tải cao, độ trễ và tính đúng số dư ngoại tệ

Các thời điểm cuối tháng, ngày thanh toán học phí/nhập khẩu hoặc trước cut-off của tuyến ngoại tệ có thể phát sinh nhiều yêu cầu cùng lúc. Ngân hàng phải kiểm tra số dư theo từng đồng tiền và phân bổ nguồn nhất quán.

Các chỉ tiêu cần theo dõi:
- Thời gian lấy báo giá và thời gian báo giá có hiệu lực.
- Thời gian kiểm tra số dư ngoại tệ/VND và hạn mức.
- Thời gian giữ tiền hoặc phân bổ nguồn ngoại tệ.
- Thời gian ghi nhận giao dịch mua ngoại tệ.
- Thời gian gửi lệnh thanh toán sau khi đủ nguồn.
- Thời gian cập nhật trạng thái từ ngân hàng trung gian/ngân hàng nhận.
- Tỷ lệ xử lý trong ngưỡng theo p95/p99.
- Số lệnh thiếu ngoại tệ, hết hạn báo giá, retry, chưa rõ kết quả và chênh lệch đối soát.

Ngưỡng cụ thể phải theo cam kết dịch vụ của ngân hàng và tuyến. Ví dụ minh họa: 95% yêu cầu báo giá trả trong 2 giây; 99% kiểm tra số dư/hạn mức hoàn tất trong 2 giây sau khi có đủ dữ liệu; 99% lệnh đủ nguồn được gửi vào tuyến trong cửa sổ đã cam kết. Đây không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, phải bảo đảm:
- Hai lệnh đồng thời không cùng sử dụng một phần số dư ngoại tệ.
- Số tiền đã giữ cho lệnh được trừ khỏi khả năng sử dụng của lệnh sau.
- Retry cùng mã không tạo thêm giao dịch mua ngoại tệ, khoản giữ hoặc ghi nợ.
- Hai lệnh độc lập có thể cùng được thực hiện nếu tổng nguồn và hạn mức đủ.
- Tỷ giá và phí của từng giao dịch được lưu riêng, không lấy nhầm báo giá của lệnh khác.
- Không ghi nợ VND trước khi khách hàng chấp thuận báo giá nếu sản phẩm yêu cầu chấp thuận.
- Không dùng số dư quy đổi ước tính thay cho ngoại tệ thực có/đã mua hợp lệ.
- Không tự động giải phóng khoản giữ khi kết quả thanh toán còn chưa rõ.
- Số dư VND, số dư ngoại tệ, khoản giữ, hạn mức và bút toán luôn khớp.

## 21. Hồ sơ và dấu vết kiểm toán

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Chỉ thị thanh toán | Mã lệnh, người yêu cầu, tài khoản nguồn, người nhận, số tiền, đồng tiền và mục đích. |
| Tài khoản nguồn | Số dư sổ/khả dụng theo từng đồng tiền, phong tỏa, khoản giữ và hạn mức. |
| Giao dịch ngoại hối | Mã giao dịch FX, đồng tiền mua/bán, số tiền, tỷ giá, phí, ngày giá trị và thời hạn báo giá. |
| Chấp thuận | Thời điểm khách hàng chấp thuận, nội dung báo giá, kênh xác thực và người phê duyệt. |
| Hồ sơ ngoại hối | Mục đích, hợp đồng, hóa đơn/chứng từ và kết quả kiểm tra theo quy định. |
| Phí | Phí chuyển tiền, phí FX, thuế, phí đại lý, đồng tiền thu và bên chịu phí. |
| Giữ tiền | Mã khoản giữ, số tiền/đồng tiền, thời điểm bắt đầu, thời hạn và lý do giải phóng. |
| Bút toán | Ghi nợ VND, ghi có ngoại tệ, ghi nợ ngoại tệ, đối ứng thanh toán, phí và hoàn tiền. |
| Tuyến thanh toán | Mã tham chiếu, ngân hàng trung gian, ngày gửi, ngày quyết toán và trạng thái. |
| Retry/ngoại lệ | Mã lần gửi, quan hệ với lệnh gốc, timeout, tra soát, kết quả muộn và người xử lý. |
| Đối soát | Số tiền theo từng đồng tiền, chênh lệch, tuổi ngoại lệ và bằng chứng đóng. |

Hồ sơ phải chứng minh khách hàng đã chấp thuận mua ngoại tệ với tỷ giá nào, tiền được trích từ tài khoản nào, ngoại tệ được dùng cho lệnh nào và mỗi khoản ghi nợ/ghi có chỉ xảy ra đúng một lần.

## 22. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Đủ ngoại tệ và đủ phí | Số dư khả dụng đủ tiền chuyển và phí cùng đồng tiền. | Chấp nhận lệnh; ghi nợ đúng tiền gốc/phí; lưu mã giao dịch. |
| Số dư sổ đủ nhưng khả dụng thiếu | Có khoản giữ/phong tỏa làm thiếu ngoại tệ. | Từ chối/chờ theo số dư khả dụng; không lấy số dư sổ làm căn cứ duy nhất. |
| Thiếu đúng phần phí | Tiền chuyển đủ nhưng thiếu phí thu cùng đồng tiền. | Báo thiếu phí; chỉ dùng tài khoản khác nếu khách hàng đã chấp thuận và được phép. |
| Có VND, thiếu USD | Khách hàng muốn mua USD từ VND. | Báo tỷ giá, phí, tổng VND; xác minh mục đích; chỉ mua khi đủ tiền và có chấp thuận. |
| Báo giá hết hiệu lực | Tỷ giá thay đổi trước khi khách hàng chấp thuận/thực hiện. | Báo giá mới và xin chấp thuận theo điều khoản; không tự ghi nợ số VND mới. |
| Có EUR, cần USD | Khách hàng yêu cầu chuyển đổi EUR sang USD. | Xác định tỷ giá chéo, phí và giao dịch FX riêng; chỉ thanh toán khi USD khả dụng. |
| Mua ngoại tệ từ nhiều nguồn | Dùng USD sẵn có và mua thêm từ VND. | Phân bổ đúng số tiền từng nguồn; tổng ngoại tệ đủ; lưu chấp thuận từng bước. |
| Dùng tài khoản khác | Khách hàng yêu cầu trích từ tài khoản ngoại tệ khác. | Kiểm tra quyền chủ tài khoản, số dư và chỉ thị; không tự lấy tiền theo CIF. |
| Tài khoản bị phong tỏa | Số dư ngoại tệ bị hạn chế ghi nợ. | Chặn theo phạm vi; không coi nộp thêm tiền là tự gỡ phong tỏa. |
| Chờ tiền ngoại tệ đến | Khoản chuyển vào đang chờ, chưa ghi có khả dụng. | Không tính là nguồn; chỉ xử lý khi tiền đã khả dụng. |
| Hạn mức ngoại tệ không đủ | Hạn mức mua/chuyển còn lại thấp hơn yêu cầu. | Từ chối/chờ phê duyệt theo quy định; không tự tăng hạn mức. |
| Hồ sơ mục đích thiếu | Khách hàng chưa cung cấp chứng từ cần thiết. | Chờ bổ sung hoặc từ chối; không mua ngoại tệ/thanh toán trái điều kiện. |
| Doanh nghiệp cần hai cấp duyệt | Lệnh mua FX và chuyển tiền cần người duyệt theo ma trận. | Đủ phê duyệt cho từng nghiệp vụ/phạm vi; lưu riêng người lập/người duyệt. |
| Thiếu ngoại tệ và không có phương án | Không đủ nguồn, khách hàng không mua hoặc bổ sung. | Từ chối/hết hạn; không ghi nợ hoặc tạo khoản vay ngoài hợp đồng. |
| Thanh toán một phần không được phép | Có 6.000 USD nhưng cần 10.000 USD, người nhận yêu cầu đủ một lần. | Không tự gửi 6.000 USD; chờ bổ sung hoặc từ chối. |
| Thanh toán một phần được phép | Hợp đồng cho phép trả hai đợt và khách hàng chỉ thị. | Ghi nhận từng phần, phí và mã giao dịch riêng; theo dõi phần còn lại. |
| Mua ngoại tệ thành công, chuyển tiền thất bại | Đã ghi nợ VND và có USD nhưng tuyến từ chối trước khi chuyển. | Xử lý USD theo điều khoản; không tự đảo FX theo tỷ giá cũ; giải phóng khoản giữ đúng. |
| Retry cùng lệnh sau timeout | Cùng mã thanh toán được gửi lại sau khi mua FX. | Tra cứu lệnh gốc; không mua FX, giữ tiền, ghi nợ hoặc thu phí lần hai. |
| Hai lệnh độc lập cùng người nhận | Hai mã lệnh, hai xác nhận riêng, cùng số tiền ngoại tệ. | Xử lý riêng nếu tổng nguồn/hạn mức đủ; mỗi lệnh có giao dịch FX và bút toán liên kết riêng khi cần. |
| Cùng mã nhưng khác số tiền/đồng tiền | Retry thay đổi payload. | Báo xung đột; không ghi đè chỉ thị gốc. |
| Hai lệnh cạnh tranh cùng nguồn | Tổng hai lệnh vượt số dư USD khả dụng. | Áp dụng thứ tự/giữ tiền; không chấp nhận vượt nguồn hoặc hạn mức. |
| Phí thu bằng VND | Tiền chuyển bằng USD, phí theo biểu phí thu từ VND. | Kiểm tra đủ riêng từng đồng tiền; không trừ nhầm phí vào số USD người nhận. |
| Phí thu bằng USD | Tiền chuyển và phí cùng lấy từ USD. | Tổng số USD cần có gồm tiền chuyển và phí. |
| Tiền hoàn về bằng USD | Lệnh bị trả lại và ngân hàng nhận USD thực tế. | Ghi có theo số USD thực nhận; không tự quy đổi sang VND theo tỷ giá cũ. |
| Hoàn một phần/khấu trừ phí | Tiền hoàn ít hơn số gốc. | Ghi nhận số thực nhận, tách phí/chênh lệch và theo dõi phần thiếu. |
| Timeout sau khi ghi nợ ngoại tệ | Đã ghi nợ USD nhưng chưa có phản hồi tuyến. | Tra cứu mã gốc và nostro; không ghi nợ lần hai hoặc mua lại ngoại tệ. |
| Tải cao nhiều lệnh cùng lúc | Nhiều lệnh cùng mua và sử dụng USD từ một tài khoản. | Số dư/hạn mức chính xác, không dùng trùng tiền; p95/p99 trong ngưỡng đã thống nhất. |
| Đối soát cuối ngày | Có mua FX, chuyển tiền, retry, hoàn tiền và lệnh chưa rõ. | Khớp từng mã FX và mã thanh toán với VND/USD, phí, bút toán, trạng thái tuyến và số dư; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng tính đúng số dư khả dụng theo từng đồng tiền, xác định đủ tổng tiền chuyển và phí, chỉ mua ngoại tệ khi có căn cứ và chấp thuận, kiểm tra lại hạn mức/quyền/hồ sơ, ghi nhận đúng bút toán FX và thanh toán, không xử lý retry thành giao dịch mới và đối soát được từng khoản đến trạng thái cuối cùng.
