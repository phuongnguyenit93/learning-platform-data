# Thanh toán cam kết bằng tiền khách hàng hoặc khoản cấp tín dụng

Trong tài trợ thương mại, ngân hàng có thể phát hành thư tín dụng (LC), xác nhận nghĩa vụ thanh toán hoặc phát hành bảo lãnh theo yêu cầu của khách hàng. Khi điều kiện thanh toán của cam kết được đáp ứng, ngân hàng phải thực hiện nghĩa vụ với người thụ hưởng theo nội dung cam kết. Nguồn tiền dùng để thanh toán có thể là tiền của khách hàng, tiền ký quỹ đã phong tỏa, hoặc khoản cấp tín dụng được phê duyệt để tài trợ phần còn thiếu hay toàn bộ khoản thanh toán.

Phải phân biệt **nghĩa vụ của ngân hàng với người thụ hưởng** và **nghĩa vụ hoàn trả của khách hàng với ngân hàng**. Tiền khách hàng hoặc khoản tín dụng là cách bố trí nguồn thanh toán và xác định khoản hoàn trả của khách hàng; chúng không tự thay đổi điều kiện mà ngân hàng đã cam kết với người thụ hưởng. Nếu ngân hàng có nghĩa vụ thanh toán theo LC hoặc bảo lãnh và hồ sơ yêu cầu hợp lệ, việc khách hàng chưa nộp đủ tiền không tự động làm mất nghĩa vụ đó. Ngân hàng xử lý nguồn thanh toán và quyền đòi hoàn trả theo hợp đồng, hạn mức và thỏa thuận tài trợ.

Bài này tập trung vào thanh toán cam kết bằng tiền khách hàng hoặc khoản cấp tín dụng: kiểm tra loại cam kết, điều kiện xuất trình/đòi tiền, thời điểm đến hạn, số tiền và đồng tiền phải trả, tiền ký quỹ, số dư tài khoản, hạn mức tín dụng, phê duyệt khoản tài trợ, bút toán, nghĩa vụ hoàn trả, phí/tỷ giá, thanh toán một phần, retry/timeout và đối soát. Các số liệu và bút toán dưới đây là giả định học tập; hợp đồng, nội dung cam kết, quy tắc áp dụng và chính sách sản phẩm quyết định xử lý thực tế.

## 1. Cam kết thanh toán trong tài trợ thương mại

Các cam kết và phương thức thanh toán thường gặp có bản chất khác nhau:

| Sản phẩm/nghiệp vụ | Nghĩa vụ ngân hàng | Điểm cần kiểm tra trước khi thanh toán |
|---|---|---|
| LC trả ngay (sight LC) | Phát hành ngân hàng cam kết thanh toán khi có xuất trình phù hợp theo LC. | Bộ chứng từ, số tiền còn khả dụng, ngày xuất trình, điều kiện thanh toán và ngân hàng thụ hưởng. |
| LC trả chậm (deferred payment) | Ngân hàng phát sinh cam kết trả vào ngày đáo hạn theo điều khoản LC sau khi xác định xuất trình phù hợp. | Ngày bắt đầu tính kỳ trả chậm, ngày đáo hạn, số tiền và các điều kiện chứng từ. |
| LC chấp nhận hối phiếu (acceptance) | Ngân hàng chấp nhận hối phiếu phù hợp và thanh toán khi đến hạn theo cam kết. | Hối phiếu, người ký phát, kỳ hạn, ngày đáo hạn và điều kiện chấp nhận. |
| Bảo lãnh thanh toán | Ngân hàng thanh toán cho bên thụ hưởng khi yêu cầu đòi tiền đáp ứng điều kiện của bảo lãnh. | Hiệu lực bảo lãnh, nội dung yêu cầu, số tiền còn lại, thời hạn và điều kiện đòi tiền. |
| Nhờ thu chứng từ D/P hoặc D/A | Ngân hàng xử lý chứng từ theo chỉ thị nhờ thu; thông thường không tự cam kết trả tiền thay người mua. | Chỉ thị nhờ thu, điều kiện giao chứng từ khi trả tiền/chấp nhận hối phiếu và trạng thái thu tiền. |

Không được coi nhờ thu D/P hoặc D/A là cam kết thanh toán của ngân hàng chỉ vì ngân hàng đang giữ chứng từ. Với LC, nghĩa vụ của ngân hàng phát hành gắn với điều kiện và nội dung LC. Với bảo lãnh, nghĩa vụ gắn với điều kiện đòi tiền ghi trong văn bản bảo lãnh. Mỗi loại cần có cách kiểm tra, ghi nhận và thu hồi riêng.

## 2. Hai lớp nghĩa vụ phải theo dõi

Khi ngân hàng thanh toán cho người thụ hưởng, cần theo dõi đồng thời hai quan hệ:

1. **Ngân hàng với người thụ hưởng:** ngân hàng phải trả theo cam kết nếu điều kiện thanh toán được đáp ứng.
2. **Khách hàng với ngân hàng:** khách hàng phải hoàn trả số tiền ngân hàng đã thanh toán và các khoản phí/lãi hợp lệ theo hợp đồng, hoặc khoản tín dụng đã được cấp.

Nếu khách hàng đã ký quỹ đủ 100%, ngân hàng có thể dùng tiền ký quỹ theo thỏa thuận làm nguồn thanh toán. Nếu chỉ ký quỹ một phần, phần còn lại có thể được trả bằng tiền khách hàng bổ sung hoặc khoản cấp tín dụng được phê duyệt. Nếu khách hàng không có đủ tiền và chưa được cấp tín dụng, ngân hàng vẫn phải xử lý nghĩa vụ với người thụ hưởng theo cam kết; phần thiếu trở thành khoản phải thu/vi phạm nghĩa vụ hoàn trả của khách hàng theo hợp đồng, không tự động biến thành khoản vay mới đã được phê duyệt.

## 3. Xác định nguồn thanh toán

Nguồn thanh toán có thể gồm:

- Tiền trong tài khoản thanh toán của khách hàng, đúng đồng tiền hoặc được chuyển đổi theo thỏa thuận.
- Tiền ký quỹ/tiền bảo đảm đã phong tỏa cho cam kết.
- Tiền khách hàng nộp bổ sung trước ngày thanh toán.
- Khoản tài trợ thương mại được phê duyệt, như khoản vay thanh toán LC hoặc khoản vay nhập khẩu.
- Kết hợp tiền khách hàng và khoản tín dụng.

Hồ sơ phải xác định rõ thứ tự và tỷ lệ sử dụng nguồn. Ví dụ hợp đồng quy định dùng 20% ký quỹ, khách hàng nộp thêm 10% và ngân hàng cấp tín dụng 70%. Không được tự ý đổi thành dùng toàn bộ hạn mức tín dụng hoặc tự động trích toàn bộ số dư tài khoản nếu thỏa thuận chưa cho phép.

| Nguồn | Căn cứ sử dụng | Tác động nghiệp vụ |
|---|---|---|
| Tiền tài khoản | Ủy quyền trích nợ/thỏa thuận thanh toán còn hiệu lực, số dư khả dụng đủ. | Giảm tiền gửi khách hàng khi ghi Nợ; giảm khoản phải thu/cam kết đã thanh toán. |
| Tiền ký quỹ | Hợp đồng ký quỹ và điều kiện giải tỏa/sử dụng cho cam kết. | Giảm tiền ký quỹ bị phong tỏa hoặc khoản tiền gửi bảo đảm; không coi là doanh thu ngân hàng. |
| Tiền nộp bổ sung | Tiền đã nhận, ghi Có và khả dụng. | Tăng tiền gửi/tiền nhận trước, sau đó dùng thanh toán theo thỏa thuận. |
| Khoản tín dụng | Hạn mức được phê duyệt, điều kiện giải ngân hoàn tất và khách hàng có nghĩa vụ vay/hoàn trả. | Tăng dư nợ cho vay/tài trợ; làm giảm hạn mức khả dụng; phát sinh lịch trả/lãi/phí. |
| Nguồn kết hợp | Hợp đồng quy định từng phần và thứ tự. | Mỗi phần phải có nguồn, bút toán, mã tham chiếu và nghĩa vụ hoàn trả riêng. |

Không dùng hạn mức tín dụng chỉ vì hạn mức còn khả dụng. Phải có sản phẩm tài trợ, mục đích sử dụng, điều kiện rút vốn và thẩm quyền phê duyệt phù hợp.

## 4. Kiểm tra hồ sơ cam kết trước khi thanh toán

Đối với LC, hồ sơ cần kiểm tra tối thiểu:

- Mã LC, ngân hàng phát hành, ngân hàng thông báo/xác nhận và người thụ hưởng.
- Đồng tiền, số tiền ban đầu, số tiền đã sử dụng và số dư LC còn lại.
- Ngày phát hành, ngày hết hạn, nơi và thời hạn xuất trình.
- Điều kiện giao hàng, ngày giao hàng cuối cùng và các điều khoản liên quan.
- Loại thanh toán: trả ngay, trả chậm, chấp nhận hoặc thương lượng theo LC.
- Bộ chứng từ được yêu cầu và kết quả kiểm tra phù hợp/sai biệt.
- Các lần xuất trình trước, khoản đã thanh toán và khoản còn phải trả.
- Điều khoản thanh toán một phần, giao hàng từng phần và số lần xuất trình.
- Phí ngân hàng, phí xác nhận, phí sửa đổi và bên chịu phí.
- Thỏa thuận ký quỹ, nguồn tiền và hợp đồng tài trợ.

Đối với bảo lãnh thanh toán, cần kiểm tra văn bản bảo lãnh, bên thụ hưởng, số tiền tối đa, ngày hiệu lực/hết hiệu lực, điều kiện và hình thức yêu cầu đòi tiền, số tiền đã thanh toán trước đó và số dư nghĩa vụ còn lại.

Không lấy thông tin trên một yêu cầu thanh toán riêng lẻ làm thay thế toàn bộ cam kết gốc. Mọi lần thanh toán phải được cộng dồn với các lần trước để bảo đảm tổng thanh toán không vượt số tiền cam kết còn hiệu lực.

## 5. Kiểm tra xuất trình và thời điểm phát sinh nghĩa vụ thanh toán

Với LC, ngân hàng phải xác định bộ chứng từ có phù hợp với các điều khoản LC và quy tắc áp dụng hay không. Kết quả kiểm tra chứng từ là căn cứ xác định nghĩa vụ trả ngay, chấp nhận hoặc cam kết trả chậm. Không thanh toán chỉ vì người thụ hưởng gửi hóa đơn hoặc yêu cầu chuyển tiền nếu LC yêu cầu bộ chứng từ khác.

Các tình huống chính:

| Kết quả xuất trình | Xử lý nghiệp vụ |
|---|---|
| Chứng từ phù hợp | Ghi nhận nghĩa vụ thanh toán theo loại LC và ngày đến hạn. |
| Có sai biệt chứng từ | Xác định sai biệt, thông báo theo quy tắc áp dụng và xin chỉ thị/waiver khi phù hợp; không tự coi là phù hợp. |
| Người yêu cầu chấp nhận sai biệt | Ghi nhận chỉ thị chấp nhận; ngân hàng vẫn phải quyết định xử lý theo quy tắc và thẩm quyền của mình. |
| Xuất trình quá hạn | Kiểm tra thời hạn xuất trình và nội dung LC; xử lý theo quy tắc áp dụng, không mặc định phải thanh toán. |
| Số tiền xuất trình vượt số dư LC | Chỉ xử lý phần được cam kết hoặc xin sửa đổi hợp lệ; không tự tăng cam kết. |
| Xuất trình từng phần | Xử lý nếu LC cho phép giao hàng/xuất trình từng phần; cập nhật số dư còn lại sau mỗi lần. |

Với bảo lãnh, kiểm tra yêu cầu đòi tiền có đáp ứng chính xác điều kiện trong văn bản bảo lãnh, còn trong thời hạn và chưa vượt số tiền còn lại không. Không tự thêm điều kiện chứng từ ngoài văn bản bảo lãnh, cũng không bỏ qua điều kiện được quy định.

## 6. LC trả ngay và LC trả chậm

### LC trả ngay

Khi xuất trình phù hợp và các điều kiện của LC được đáp ứng, ngân hàng xử lý thanh toán theo thời hạn của cam kết. Nguồn tiền khách hàng có thể được thu trước hoặc đồng thời theo thỏa thuận; nếu dùng khoản tín dụng, khoản vay phải được phê duyệt và giải ngân theo đúng điều kiện.

### LC trả chậm

Với LC trả chậm, ngân hàng xác định ngày đến hạn theo điều khoản, ví dụ một số ngày sau ngày vận đơn, ngày xuất trình hoặc ngày chấp nhận. Ngày xác định nghĩa vụ trả chậm và ngày thanh toán thực tế có thể khác nhau. Khi đến hạn, ngân hàng thanh toán cho người thụ hưởng và thu hồi từ khách hàng theo thỏa thuận tài trợ.

Không mặc định ngày khách hàng nhận chứng từ là ngày bắt đầu tính kỳ trả chậm. Phải dùng đúng mốc được ghi trong LC và hồ sơ xuất trình. Nếu khoản tài trợ cho khách hàng có kỳ hạn riêng, ngày đến hạn của khoản vay phải được lập theo hợp đồng tín dụng; không tự động bằng ngày thanh toán LC nếu điều khoản khác.

## 7. Kiểm tra tiền khách hàng và tiền ký quỹ

Trước khi sử dụng tiền khách hàng, cần kiểm tra:

- Tài khoản đúng chủ thể và đúng đồng tiền.
- Số dư khả dụng sau khi loại trừ khoản phong tỏa/giữ chỗ và giao dịch đang chờ.
- Quyền trích nợ và mục đích sử dụng tiền.
- Tiền ký quỹ đang bảo đảm cho đúng LC/bảo lãnh và có thể được sử dụng theo điều khoản.
- Có lệnh ưu tiên, phong tỏa pháp lý hoặc hạn chế sử dụng nào không.
- Số tiền ký quỹ đã được sử dụng ở lần thanh toán trước chưa.
- Phần ký quỹ còn lại sau thanh toán có được giữ để bảo đảm phần cam kết chưa sử dụng không.

Tiền ký quỹ là tài sản/tiền của khách hàng bị hạn chế sử dụng theo thỏa thuận. Việc ngân hàng giữ ký quỹ không có nghĩa ngân hàng đã thanh toán cho người thụ hưởng. Chỉ khi tiền được dùng để thanh toán và bút toán được ghi nhận, phần nghĩa vụ cam kết mới giảm tương ứng.

Nếu LC còn số dư cam kết hoặc còn nghĩa vụ khác, không tự động giải tỏa toàn bộ ký quỹ sau một lần thanh toán. Số ký quỹ được giải tỏa phải theo tỷ lệ và điều kiện bảo đảm còn lại.

## 8. Kiểm tra hạn mức tín dụng và phê duyệt khoản tài trợ

Nếu khách hàng dùng khoản cấp tín dụng để thanh toán, phải xác minh:

- Hạn mức tài trợ thương mại còn khả dụng.
- Sản phẩm và mục đích cấp tín dụng cho phép thanh toán LC/bảo lãnh này.
- Thời hạn khoản tài trợ phù hợp với nghĩa vụ hoàn trả.
- Khách hàng đáp ứng điều kiện giải ngân và không có sự kiện dừng giải ngân.
- Tài sản bảo đảm, tỷ lệ ký quỹ và các điều kiện tiên quyết đã hoàn tất.
- Lãi suất, phí, đồng tiền và phương pháp tính lãi được xác định.
- Cấp phê duyệt có thẩm quyền đã chấp thuận số tiền, kỳ hạn và nguồn thanh toán.
- Việc sử dụng hạn mức đã được giữ chỗ/ghi nhận đúng để tránh hai cam kết cùng dùng một phần hạn mức.

Hạn mức cam kết LC và hạn mức cho vay tài trợ có thể là hai giới hạn khác nhau. Khi phát hành LC, ngân hàng có thể ghi nhận rủi ro cam kết ngoại bảng. Khi thanh toán bằng khoản vay, phần nghĩa vụ được tài trợ trở thành dư nợ có tài trợ. Phải xác định cách giảm/giải phóng hạn mức cam kết và tăng sử dụng hạn mức cho vay theo chính sách; không cộng hai loại hạn mức như cùng một dư nợ.

Nếu khoản tín dụng chưa được phê duyệt, ngân hàng không được ghi nhận một khoản vay mới chỉ để bù phần thiếu. Cần xử lý theo thỏa thuận hiện hành, quyền đòi hoàn trả và quy trình phê duyệt ngoại lệ.

## 9. Xác định tỷ lệ tiền khách hàng và khoản tín dụng

Giả định LC có số tiền phải thanh toán 100.000 USD. Hợp đồng quy định khách hàng ký quỹ 20%, phần còn lại được tài trợ theo hạn mức đã phê duyệt:

| Nguồn | Tỷ lệ | Số tiền |
|---|---:|---:|
| Tiền ký quỹ khách hàng | 20% | 20.000 USD |
| Khoản tín dụng tài trợ | 80% | 80.000 USD |
| **Tổng thanh toán người thụ hưởng** | **100%** | **100.000 USD** |

Ngân hàng cần xác định tiền ký quỹ có đúng đồng tiền USD hay cần mua ngoại tệ; tỷ giá nào được áp dụng; ai chịu phí chuyển tiền; ngày giá trị; và khoản tín dụng 80.000 USD được giải ngân vào thời điểm nào. Tổng nguồn thanh toán phải khớp số tiền cam kết được chấp nhận thanh toán.

Nếu khách hàng chỉ có 15.000 USD ký quỹ thay vì 20.000 USD, phần thiếu 5.000 USD không tự động chuyển sang khoản tín dụng. Cần xác minh hạn mức còn lại, điều khoản cho phép thay đổi tỷ lệ ký quỹ và phê duyệt bổ sung. Nếu không có chấp thuận, không tự sửa cơ cấu nguồn.

## 10. Ví dụ thực hành: thanh toán LC bằng tiền khách hàng và khoản tín dụng

Ngân hàng A phát hành LC nhập khẩu cho Công ty Minh Phát:

| Thuộc tính | Dữ kiện giả định |
|---|---|
| Mã LC | LC-IMP-2027-001 |
| Người yêu cầu | Công ty Minh Phát |
| Người thụ hưởng | Nhà cung cấp nước ngoài |
| Số tiền LC | 100.000 USD |
| Loại LC | Trả ngay |
| Kết quả xuất trình | Bộ chứng từ phù hợp |
| Số tiền được chấp nhận thanh toán | 100.000 USD |
| Tiền ký quỹ | 20.000 USD |
| Tỷ lệ ký quỹ | 20% |
| Hạn mức tài trợ được phê duyệt | 80.000 USD |
| Nguồn thanh toán | 20.000 USD ký quỹ + 80.000 USD khoản vay tài trợ |
| Tỷ giá quy đổi minh họa | 25.000 VND/USD |

Số tiền quy đổi:

\[
100.000 \times 25.000 = 2.500.000.000\text{ VND}
\]

Phần tiền ký quỹ quy đổi:

\[
20.000 \times 25.000 = 500.000.000\text{ VND}
\]

Phần khoản vay tài trợ quy đổi:

\[
80.000 \times 25.000 = 2.000.000.000\text{ VND}
\]

Tỷ giá 25.000 VND/USD chỉ là giả định để tính minh họa. Tỷ giá thực tế phải theo thỏa thuận, thời điểm giao dịch, quy tắc định giá và biểu phí của ngân hàng.

### Kết quả nghiệp vụ mong đợi

- Ngân hàng xác nhận xuất trình phù hợp và số tiền được thanh toán là 100.000 USD.
- Sử dụng 20.000 USD tiền ký quỹ theo đúng thỏa thuận.
- Giải ngân khoản tài trợ 80.000 USD theo phê duyệt.
- Chuyển đủ 100.000 USD cho người thụ hưởng theo cam kết.
- Ghi nhận dư nợ tài trợ tương đương 80.000 USD theo ngày giá trị và tỷ giá hạch toán áp dụng.
- Giảm số dư cam kết LC tương ứng số tiền đã thanh toán; cập nhật phần cam kết còn lại nếu có.
- Lập lịch hoàn trả khoản vay tài trợ, lãi và phí theo hợp đồng.
- Thông báo cho khách hàng số tiền đã thanh toán, nguồn tiền sử dụng, dư nợ tài trợ và ngày đến hạn.

## 11. Phương án thanh toán hoàn toàn bằng tiền khách hàng

Nếu khách hàng có đủ 100.000 USD tiền khả dụng hoặc được phép mua đủ ngoại tệ, ngân hàng có thể thu toàn bộ từ khách hàng:

| Thành phần | Số tiền |
|---|---:|
| Tiền khách hàng dùng thanh toán | 100.000 USD |
| Khoản vay tài trợ | 0 USD |
| Dư nợ tài trợ mới | 0 USD |
| Số tiền trả người thụ hưởng | 100.000 USD |

Khi đó, không tạo dư nợ vay tài trợ cho giao dịch. Nếu tiền ký quỹ 20.000 USD đang bị phong tỏa, phần ký quỹ được sử dụng theo hợp đồng và 80.000 USD còn lại được thu từ tài khoản khách hàng. Sau thanh toán, chỉ giải tỏa phần ký quỹ còn dư nếu không còn cam kết hoặc nghĩa vụ khác cần bảo đảm.

## 12. Phương án tài trợ toàn bộ bằng khoản tín dụng

Nếu hợp đồng và phê duyệt cho phép tài trợ toàn bộ, ngân hàng có thể cấp khoản vay 100.000 USD để thanh toán LC. Khi đó:

- Khoản vay phải có hạn mức, mục đích và điều kiện giải ngân riêng.
- Phần ký quỹ có thể được giải tỏa hoặc giữ lại theo thỏa thuận, không tự động dùng đồng thời với khoản vay toàn phần.
- Dư nợ tài trợ tăng 100.000 USD.
- Khách hàng phải hoàn trả khoản vay theo lịch, lãi suất và phí đã phê duyệt.
- Hạn mức tài trợ giảm tương ứng số tiền đã sử dụng.

Không được vừa ghi nhận khoản vay 100.000 USD vừa dùng 20.000 USD ký quỹ để thanh toán cùng một phần nghĩa vụ. Nếu tiền ký quỹ vẫn được giữ để bảo đảm khoản vay, phải phân biệt rõ tiền bảo đảm và nguồn thanh toán thực tế.

## 13. Khi khách hàng thiếu tiền hoặc khoản tín dụng chưa sẵn sàng

Nếu chứng từ LC phù hợp và nghĩa vụ thanh toán đã phát sinh nhưng khách hàng chưa nộp đủ tiền:

- Kiểm tra lại số tiền ký quỹ và tiền khả dụng.
- Kiểm tra khoản tín dụng đã được phê duyệt và đủ điều kiện giải ngân chưa.
- Không tự nâng hạn mức hoặc chuyển phần thiếu sang khoản vay chưa được duyệt.
- Thực hiện nghĩa vụ với người thụ hưởng theo cam kết và quy tắc áp dụng.
- Ghi nhận khoản phải thu/thiếu hụt từ khách hàng theo hợp đồng, phân loại và trình xử lý theo thẩm quyền.
- Thông báo cho khách hàng số tiền cần hoàn trả, lãi/phí và ngày đến hạn.
- Theo dõi khoản phải thu, tài sản bảo đảm và biện pháp thu hồi.

Việc khách hàng chưa hoàn trả không tự động cho phép ngân hàng trì hoãn hoặc từ chối nghĩa vụ đã cam kết với người thụ hưởng. Quyền truy đòi khách hàng là quan hệ riêng, dựa trên đơn yêu cầu phát hành LC/bảo lãnh, hợp đồng hoàn trả và thỏa thuận cấp tín dụng.

## 14. Phân biệt khoản tài trợ thương mại với khoản phải thu do khách hàng không hoàn trả

Hai trạng thái này không được gộp:

| Trạng thái | Bản chất | Ghi nhận/kiểm soát |
|---|---|---|
| Khoản vay tài trợ đã phê duyệt và giải ngân | Ngân hàng cấp tín dụng theo hợp đồng, có số tiền, kỳ hạn, lãi suất và lịch trả. | Ghi nhận dư nợ cho vay; sử dụng hạn mức; tính lãi và thu nợ theo hợp đồng. |
| Khoản phải thu khách hàng do ngân hàng đã thanh toán thay | Ngân hàng đã thực hiện nghĩa vụ cam kết nhưng khách hàng chưa hoàn trả theo thỏa thuận. | Ghi nhận và phân loại theo hợp đồng, quy định kế toán/tín dụng và thẩm quyền; không tự gắn nhãn là khoản vay mới. |
| Khoản tiền khách hàng đã nộp trước | Tiền được nhận để thanh toán nghĩa vụ tương lai. | Theo dõi tiền nhận trước/tiền gửi; chỉ sử dụng khi đến điều kiện thanh toán. |
| Tiền ký quỹ | Tiền bị hạn chế sử dụng để bảo đảm cam kết. | Theo dõi trạng thái phong tỏa, số đã sử dụng và số còn phải bảo đảm. |

Nếu ngân hàng có sản phẩm chuyển khoản phải thu thành khoản vay tài trợ, phải thực hiện phê duyệt, ký kết, ngày hiệu lực và bút toán chuyển đổi riêng. Không tự chuyển loại khoản phải thu chỉ để tạo lịch trả góp.

## 15. Tỷ giá, ngày giá trị và chênh lệch quy đổi

Thanh toán thương mại thường có đồng tiền LC khác đồng tiền tài khoản hoặc khoản vay của khách hàng. Hồ sơ phải xác định:

- Đồng tiền cam kết và đồng tiền thanh toán cho người thụ hưởng.
- Đồng tiền tiền ký quỹ và đồng tiền khoản tín dụng.
- Tỷ giá áp dụng cho việc mua/bán ngoại tệ.
- Thời điểm chốt tỷ giá và ngày giá trị.
- Ai chịu phí ngân hàng trung gian, phí chuyển tiền và chênh lệch tỷ giá.
- Cách xử lý nếu số tiền thực tế ngân hàng đại lý ghi Nợ khác số tiền dự kiến.
- Quy tắc làm tròn và hạch toán chênh lệch tỷ giá.

Nếu khoản vay bằng VND nhưng LC thanh toán USD, số dư khoản vay VND phải được xác định theo tỷ giá và thời điểm hạch toán được quy định. Không ghi dư nợ USD và VND đồng thời như hai khoản vay độc lập nếu chỉ có một khoản tài trợ quy đổi. Chênh lệch tỷ giá phát sinh khi thanh toán/hoàn trả được ghi nhận theo chính sách kế toán và hợp đồng.

## 16. Phí, lãi và lịch hoàn trả khoản tín dụng

Khoản tín dụng tài trợ LC có thể phát sinh:

- Lãi từ ngày giải ngân hoặc ngày giá trị theo hợp đồng.
- Phí mở LC, sửa đổi, thanh toán, chấp nhận hoặc tài trợ.
- Phí ngân hàng đại lý và phí chuyển tiền.
- Phí cam kết trên phần hạn mức chưa sử dụng nếu có.
- Phí trả nợ trước hạn hoặc phí khác theo hợp đồng.

Phải tách phí liên quan đến cam kết LC với phí/lãi của khoản vay tài trợ. Một khoản phí đã thu khi mở LC không được tự động thu lại khi thanh toán nếu không có căn cứ. Lãi vay tài trợ được tính trên dư nợ thực tế theo ngày giá trị, lãi suất và quy ước ngày đã thỏa thuận; không tính trên phần ký quỹ đã dùng thanh toán.

Nếu khoản vay tài trợ được giải ngân đúng ngày ngân hàng thanh toán LC, ngày giá trị của khoản vay phải liên kết với ngày ngân hàng cung cấp tiền/thanh toán theo hợp đồng. Nếu ngân hàng thanh toán trước rồi khoản vay mới được phê duyệt sau, phải xử lý đúng bản chất khoản phải thu và thủ tục chuyển đổi, không hồi tố ngày giải ngân nếu không có căn cứ.

## 17. Bút toán khi thanh toán bằng tiền khách hàng

Giả định ngân hàng thanh toán 100.000 USD, khách hàng sử dụng toàn bộ tiền của mình:

| Sự kiện | Nợ | Có |
|---|---|---|
| Ghi nhận thanh toán từ tài khoản khách hàng | Tiền gửi khách hàng/tiền ký quỹ được sử dụng: 100.000 USD | — |
| Chuyển tiền cho người thụ hưởng | — | Tiền tại ngân hàng đại lý/Nostro: 100.000 USD |

Nếu tiền ký quỹ được theo dõi bằng tài khoản tiền gửi bị hạn chế, bút toán ghi Nợ phải phản ánh đúng tài khoản ký quỹ hoặc khoản tiền gửi khách hàng bị phong tỏa. Nếu tiền ký quỹ chỉ là tài sản bảo đảm nhưng chưa được dùng, không ghi giảm nó khi chỉ mới phát hành LC.

Khi thanh toán hoàn tất, ngân hàng cập nhật số dư cam kết LC đã sử dụng và số dư còn lại. Việc giảm cam kết ngoại bảng hoặc giải phóng ký quỹ thực hiện theo chính sách kế toán và điều khoản cam kết.

## 18. Bút toán khi thanh toán bằng khoản tín dụng

Giả định ngân hàng thanh toán 100.000 USD cho người thụ hưởng và tài trợ toàn bộ bằng khoản vay:

| Sự kiện | Nợ | Có |
|---|---|---|
| Ghi nhận khoản vay tài trợ | Cho vay khách hàng – tài trợ thương mại: 100.000 USD | — |
| Thanh toán người thụ hưởng | — | Tiền tại ngân hàng đại lý/Nostro: 100.000 USD |

Nếu mô hình kế toán ghi nhận một khoản phải trả LC trước khi thanh toán, bút toán có thể được thực hiện qua tài khoản phải trả cam kết/LC payable rồi tất toán khi chuyển tiền. Bảng trên chỉ minh họa tác động kinh tế cuối cùng: ngân hàng giảm tiền tại ngân hàng đại lý và tăng khoản cho vay khách hàng. Tài khoản cụ thể phải theo hệ thống tài khoản kế toán được phê duyệt.

Sau khi giải ngân:

- Dư nợ tài trợ tăng 100.000 USD hoặc giá trị quy đổi.
- Hạn mức tín dụng khả dụng giảm tương ứng.
- Khoản cam kết LC đã được thanh toán được giảm/đóng theo quy trình.
- Lãi và lịch trả nợ được tạo theo hợp đồng tài trợ.
- Nghĩa vụ khách hàng hoàn trả được theo dõi độc lập với trạng thái LC.

## 19. Bút toán khi dùng kết hợp ký quỹ và khoản tín dụng

Với ví dụ 20.000 USD ký quỹ và 80.000 USD tài trợ:

| Nguồn | Nợ | Có |
|---|---|---|
| Sử dụng tiền ký quỹ | Tiền gửi/ký quỹ khách hàng bị phong tỏa: 20.000 USD | — |
| Giải ngân tài trợ | Cho vay khách hàng – tài trợ thương mại: 80.000 USD | — |
| Thanh toán | — | Tiền tại ngân hàng đại lý/Nostro: 100.000 USD |
| **Tổng** | **100.000 USD** | **100.000 USD** |

Sau giao dịch:

| Chỉ tiêu | Giá trị |
|---|---:|
| Tiền ký quỹ đã sử dụng | 20.000 USD |
| Tiền ký quỹ còn lại cho cam kết này | 0 USD nếu toàn bộ cam kết đã được thanh toán và không có nghĩa vụ khác |
| Dư nợ tài trợ mới | 80.000 USD |
| Tiền chuyển người thụ hưởng | 100.000 USD |
| Số tiền chưa giải thích/treo | 0 USD nếu các bút toán đã khớp |

Nếu tiền ký quỹ lớn hơn phần được sử dụng hoặc còn bảo đảm cho nghĩa vụ khác, chỉ giải phóng phần đủ điều kiện. Không tự động trả lại toàn bộ tiền ký quỹ khi LC đã thanh toán nếu còn nghĩa vụ bảo đảm khác.

## 20. Ghi nhận cam kết trước và sau thanh toán

Trước khi thanh toán, LC hoặc bảo lãnh có thể được theo dõi như cam kết ngoại bảng theo chính sách kế toán. Khi ngân hàng thanh toán:

- Giảm hoặc tất toán phần cam kết ngoại bảng tương ứng.
- Ghi nhận dòng tiền thanh toán qua tài khoản Nostro/đối tác.
- Ghi nhận khoản vay tài trợ hoặc khoản phải thu khách hàng tùy nguồn thanh toán.
- Cập nhật số dư cam kết còn lại nếu thanh toán một phần.
- Cập nhật ký quỹ và tài sản bảo đảm.

Không ghi nhận toàn bộ số tiền LC thành dư nợ cho vay ngay khi phát hành LC nếu chưa có nghiệp vụ cấp tín dụng được ghi nhận theo chính sách. Cam kết ngoại bảng, khoản vay đã giải ngân và khoản phải thu do khách hàng chưa hoàn trả là các trạng thái khác nhau.

## 21. Thanh toán một phần và nhiều lần xuất trình

LC có thể cho phép giao hàng từng phần hoặc xuất trình nhiều lần. Mỗi lần thanh toán phải:

- Có mã lần xuất trình riêng.
- Liên kết với cùng LC gốc.
- Kiểm tra số tiền lần này và số dư cam kết còn lại.
- Kiểm tra chứng từ và điều kiện của lần xuất trình.
- Xác định nguồn thanh toán cho lần này.
- Cập nhật ký quỹ đã sử dụng, dư nợ tài trợ và số dư LC.

Ví dụ LC 100.000 USD cho phép xuất trình từng phần:

| Lần | Số tiền được chấp nhận | Cam kết còn lại |
|---|---:|---:|
| DRAW-001 | 30.000 USD | 70.000 USD |
| DRAW-002 | 25.000 USD | 45.000 USD |
| DRAW-003 | 45.000 USD | 0 USD |

Nếu DRAW-001 bị gửi lại do timeout, ngân hàng không được thanh toán thêm 30.000 USD. DRAW-002 là lần xuất trình độc lập nếu có bộ chứng từ, mã lần xuất trình và nghĩa vụ riêng, dù cùng LC và cùng người thụ hưởng.

## 22. Sai biệt chứng từ, waiver và quyết định thanh toán

Khi có sai biệt:

1. Ghi nhận từng sai biệt so với điều khoản LC.
2. Xác định thời hạn thông báo và quyền từ chối theo quy tắc áp dụng.
3. Gửi thông báo cho các bên liên quan theo đúng quy trình.
4. Nếu xin ý kiến người yêu cầu, ghi nhận rõ họ có chấp nhận sai biệt hay không.
5. Cấp có thẩm quyền của ngân hàng quyết định tiếp tục xử lý theo quy tắc và nội dung cam kết.
6. Chỉ lập lịch thanh toán và phân bổ nguồn tiền khi quyết định cuối cùng cho phép thanh toán.

Việc khách hàng chấp nhận sai biệt không tự động sửa đổi LC và không buộc ngân hàng thanh toán trong mọi trường hợp. Nếu LC đã được sửa đổi hợp lệ, phải kiểm tra phiên bản điều khoản có hiệu lực tại ngày xuất trình. Không áp dụng một điều khoản cũ đã được sửa đổi hoặc hết hiệu lực.

## 23. Khi người thụ hưởng đòi tiền theo bảo lãnh

Nếu cam kết là bảo lãnh thanh toán, ngân hàng phải kiểm tra yêu cầu đòi tiền theo chính nội dung bảo lãnh:

- Yêu cầu có được gửi bởi đúng bên thụ hưởng hoặc người được ủy quyền không.
- Yêu cầu có trong thời hạn và đúng địa điểm/kênh nhận không.
- Nội dung tuyên bố và chứng từ có đáp ứng điều kiện bảo lãnh không.
- Số tiền yêu cầu có vượt số dư bảo lãnh còn lại không.
- Có lần thanh toán trước đó hoặc giảm giá trị bảo lãnh không.
- Nguồn tiền khách hàng/ký quỹ/khoản tín dụng được xử lý theo thỏa thuận nào.

Nếu yêu cầu đòi tiền hợp lệ, ngân hàng thanh toán theo cam kết và thực hiện quyền truy đòi khách hàng theo hợp đồng hoàn trả. Nếu khách hàng không có tiền, khoản tín dụng chỉ được dùng khi đã có căn cứ phê duyệt; nếu chưa có, ghi nhận và xử lý khoản phải thu/thiếu hụt theo quy trình. Không lấy việc khách hàng không đồng ý làm lý do tự động bỏ qua nghĩa vụ bảo lãnh nếu yêu cầu đã đáp ứng điều kiện của cam kết.

## 24. Phân biệt retry thanh toán với hai khoản thanh toán độc lập

Một giao dịch thanh toán có thể timeout sau khi ngân hàng gửi lệnh ra ngân hàng đại lý. Cần phân biệt:

| Tiêu chí | Retry cùng lệnh thanh toán | Hai khoản thanh toán độc lập |
|---|---|---|
| Mã lệnh thanh toán | Cùng mã tham chiếu gốc hoặc định danh duy nhất. | Hai mã lệnh riêng. |
| Nghĩa vụ nguồn | Cùng lần xuất trình/đòi tiền. | Hai lần xuất trình/đòi tiền riêng hoặc hai nghĩa vụ đã được chấp nhận độc lập. |
| Chứng từ | Cùng bộ chứng từ/claim. | Bộ chứng từ hoặc claim riêng. |
| Số tiền | Một khoản đã được gửi; retry chỉ truy vấn/gửi lại theo cơ chế được phép. | Mỗi khoản có số tiền được chấp nhận riêng. |
| Ghi Nợ Nostro | Tối đa một lần cho cùng lệnh gốc. | Mỗi lệnh thanh toán độc lập ghi nhận một lần. |
| Dư nợ/nguồn tín dụng | Không tạo drawdown lần hai cho cùng phần đã tài trợ. | Mỗi phần tài trợ được ghi nhận theo phê duyệt và mã drawdown riêng. |
| Cam kết còn lại | Giảm theo khoản đã thanh toán thực tế một lần. | Giảm theo tổng các khoản độc lập đã thanh toán. |

Ví dụ, LC-IMP-2027-001 có lần xuất trình DRAW-001 trị giá 30.000 USD. Ngân hàng đã chuyển tiền nhưng phản hồi bị timeout. Khi nhận lại yêu cầu, phải tra cứu mã lệnh, trạng thái Nostro và xác nhận ngân hàng thụ hưởng; không gửi thêm 30.000 USD chỉ vì chưa nhận được phản hồi.

Nếu khách hàng có lần xuất trình DRAW-002 trị giá 25.000 USD với bộ chứng từ độc lập và LC còn đủ số dư, đây là nghĩa vụ thanh toán riêng sau khi kiểm tra phù hợp. Hai khoản có thể cùng trả cho một người thụ hưởng và cùng LC, nhưng phải có mã xuất trình, mã thanh toán, nguồn tiền và bút toán riêng.

### Hai lệnh thanh toán độc lập cùng ghi Nợ một tài khoản khách hàng

Giả sử Công ty Minh Phát có 50.000 USD khả dụng trong tài khoản USD-001 và có hai nghĩa vụ thanh toán độc lập đã được chấp nhận:

| Lệnh | Cam kết/lần xuất trình | Số tiền | Nguồn thanh toán |
|---|---|---:|---|
| PAY-001 | LC-01 / DRAW-01 | 20.000 USD | Tài khoản USD-001 |
| PAY-002 | LC-02 / DRAW-01 | 15.000 USD | Tài khoản USD-001 |

Hai lệnh có cam kết gốc và lần xuất trình riêng, chứng từ riêng, người thụ hưởng và ngày giá trị được xác nhận theo hồ sơ. Ngân hàng có thể ghi Nợ tài khoản USD-001 hai lần: 20.000 USD cho PAY-001 và 15.000 USD cho PAY-002. Tổng ghi Nợ là 35.000 USD; số dư khả dụng còn 15.000 USD. Đây là hai khoản thanh toán hợp lệ dù cùng trừ một tài khoản và có thể cùng trả cho một nhà cung cấp.

Nếu phản hồi của PAY-001 bị timeout sau khi Nostro đã bị ghi Nợ, yêu cầu gửi lại PAY-001 chỉ được tra cứu/trả kết quả giao dịch gốc; không ghi Nợ thêm 20.000 USD. PAY-002 vẫn là lệnh độc lập vì có LC, lần xuất trình và nghĩa vụ riêng. Nếu hai mã lệnh khác nhau nhưng cùng tham chiếu một lần xuất trình và cùng nghĩa vụ, phải kiểm tra khóa nghiệp vụ và trạng thái thanh toán trước khi ghi Nợ.

## 25. Xử lý timeout và giao dịch chưa rõ kết quả

Khi chưa biết ngân hàng đại lý đã thanh toán hay chưa:

1. Tra cứu mã LC/bảo lãnh và mã lần xuất trình/claim.
2. Tra cứu mã lệnh thanh toán gốc, số tiền, đồng tiền, người thụ hưởng và ngày giá trị.
3. Kiểm tra trạng thái lệnh trên hệ thống thanh toán và sao kê Nostro.
4. Kiểm tra thông báo từ ngân hàng đại lý/ngân hàng thụ hưởng.
5. Kiểm tra khoản ký quỹ đã được sử dụng và khoản vay đã được ghi nhận chưa.
6. Kiểm tra cam kết ngoại bảng đã giảm hoặc chuyển trạng thái chưa.
7. Nếu thanh toán thành công, hoàn tất ghi nhận nguồn và phân bổ cho đúng giao dịch gốc.
8. Nếu thanh toán thất bại rõ ràng, xử lý giải phóng/hoàn lại giữ chỗ và thử lại theo quy tắc với cùng định danh phù hợp.
9. Nếu chưa rõ, giữ trạng thái pending, không tạo lệnh thanh toán hoặc drawdown mới cho cùng nghĩa vụ.

Nếu tiền đã bị ghi Nợ Nostro nhưng khoản vay tài trợ chưa được ghi nhận, phải hoàn tất ghi nhận nguồn tài trợ hoặc khoản phải thu cho chính giao dịch đã thanh toán; không chuyển tiền lần hai. Nếu khoản vay đã được ghi nhận nhưng lệnh thanh toán chưa thành công, phải xử lý khoản tiền tài trợ đang chờ theo trạng thái, không tự tạo khoản vay khác.

## 26. Thu hồi khoản tiền khách hàng phải hoàn trả

Sau khi ngân hàng thanh toán, khách hàng phải hoàn trả theo hợp đồng:

- Nếu dùng tiền khách hàng: ghi nhận số tiền đã thu và tất toán phần nghĩa vụ tương ứng.
- Nếu dùng khoản vay tài trợ: theo dõi dư nợ, lãi, phí và lịch trả nợ.
- Nếu ngân hàng thanh toán thay nhưng chưa có khoản vay được phê duyệt: theo dõi khoản phải thu và xử lý theo thỏa thuận hoàn trả/quy trình tín dụng.
- Nếu dùng kết hợp: phần ký quỹ được sử dụng không trở thành dư nợ; chỉ phần khoản vay mới phát sinh dư nợ.

Khoản thu hồi phải phân biệt gốc, lãi, phí, chênh lệch tỷ giá và chi phí ngân hàng đại lý. Không ghi giảm dư nợ vay bằng toàn bộ số tiền khách hàng nộp nếu một phần được dùng trả lãi/phí. Không thu hai lần phần ký quỹ đã được sử dụng để thanh toán.

## 27. Tải cao, độ trễ và tính đúng của cam kết

Vào các ngày cao điểm nhập khẩu, nhiều LC có thể đồng thời đến hạn hoặc có nhiều lần xuất trình. Ngân hàng cần theo dõi mục tiêu độ trễ riêng cho:

- Tra cứu số dư cam kết và số tiền đã sử dụng.
- Kiểm tra hạn mức ký quỹ và hạn mức tín dụng.
- Phê duyệt khoản tài trợ.
- Xác nhận tỷ giá và nguồn ngoại tệ.
- Ghi nhận giải ngân và lệnh thanh toán.
- Cập nhật cam kết ngoại bảng, dư nợ và lịch hoàn trả.
- Tra cứu trạng thái thanh toán, Nostro và thông báo khách hàng.

Kiểm tra chứng từ và xử lý sai biệt có thể cần chuyên viên nghiệp vụ; SLA cho thời gian kiểm tra thủ công phải tách khỏi SLA xử lý bút toán tự động. Với xử lý tự động, đơn vị nghiệp vụ có thể đặt ngưỡng p95/p99 theo từng công đoạn và giờ cut-off; không dùng một ngưỡng chung cho cả kiểm tra chứng từ, phê duyệt tín dụng và thanh toán quốc tế.

Các yêu cầu về tính đúng:

- Không thanh toán vượt số dư cam kết còn lại.
- Không dùng ký quỹ đã giải phóng hoặc đã sử dụng lần trước.
- Không giải ngân vượt hạn mức được phê duyệt.
- Không sử dụng hạn mức tín dụng chỉ vì còn hạn mức khả dụng khi chưa đủ điều kiện.
- Mỗi lần xuất trình/claim độc lập có mã và kết quả kiểm tra riêng.
- Retry cùng lệnh không tạo thanh toán hoặc khoản vay lần hai.
- Hai lần xuất trình độc lập được xử lý riêng nếu điều khoản cam kết cho phép.
- Số tiền Nostro, nguồn khách hàng, nguồn tín dụng, dư nợ và cam kết còn lại phải khớp.
- Chênh lệch tỷ giá, phí và khoản chưa rõ phải có tài khoản/trạng thái xử lý và người chịu trách nhiệm.
- Trạng thái pending không được hiển thị là đã thanh toán hoặc đã tất toán khách hàng.

## 28. Đối soát cuối ngày

Đối soát cần liên kết:

- Cam kết gốc, sửa đổi và số dư cam kết còn lại.
- Hồ sơ xuất trình/claim, kết quả kiểm tra và quyết định chấp nhận/từ chối.
- Số tiền, đồng tiền, ngày giá trị và ngày đến hạn.
- Tiền ký quỹ đầu ngày, số đã sử dụng và số còn bị phong tỏa.
- Tiền khách hàng nộp, số dư khả dụng và bút toán ghi Nợ.
- Hạn mức tài trợ được phê duyệt, số đã giải ngân và phần còn khả dụng.
- Mã khoản vay/drawdown, dư nợ, lãi, phí và lịch hoàn trả.
- Lệnh thanh toán, mã tham chiếu, ngân hàng đại lý và sao kê Nostro.
- Tỷ giá, số tiền quy đổi, phí ngân hàng trung gian và chênh lệch.
- Cam kết ngoại bảng đã giảm/chuyển trạng thái.
- Các giao dịch timeout, pending, trả về, đảo hoặc hoàn tiền.
- Thông báo/biên nhận gửi khách hàng và người thụ hưởng.

Với ví dụ LC 100.000 USD:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số tiền cam kết được chấp nhận thanh toán | 100.000 USD |
| Tiền ký quỹ đã sử dụng | 20.000 USD |
| Khoản tín dụng đã giải ngân | 80.000 USD |
| Tiền chuyển người thụ hưởng | 100.000 USD |
| Dư nợ tài trợ mới | 80.000 USD |
| Chênh lệch nguồn so với tiền thanh toán | 0 USD |

Nếu ngân hàng đại lý ghi Nợ 100.000 USD nhưng sổ tài trợ chỉ có 70.000 USD, phải tìm 10.000 USD thiếu giữa nguồn ký quỹ/khoản vay và số tiền thanh toán trước khi đóng đối soát. Nếu sổ tài trợ ghi 80.000 USD nhưng lệnh thanh toán chỉ được xác nhận 70.000 USD, phần 10.000 USD phải được xác định là tiền đang chờ, khoản phải thu hoặc khoản vay chưa sử dụng theo đúng trạng thái; không được coi là đã chuyển cho người thụ hưởng.

## 29. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Chứng từ LC có sai biệt | Ghi nhận sai biệt, xử lý thông báo/waiver và quyết định theo quy tắc, thẩm quyền; chưa tự coi là phù hợp. |
| Xuất trình vượt số dư LC | Không vượt cam kết; yêu cầu sửa đổi hợp lệ hoặc xử lý phần được cam kết. |
| LC hết hạn hoặc xuất trình quá hạn | Kiểm tra điều khoản và quy tắc; không tự động thanh toán. |
| Khách hàng thiếu tiền ký quỹ | Kiểm tra điều khoản thay đổi tỷ lệ và phê duyệt; không tự động dùng tín dụng. |
| Hạn mức tín dụng còn nhưng chưa đủ điều kiện giải ngân | Không giải ngân; xử lý nguồn thiếu theo hợp đồng và thẩm quyền. |
| Khoản tài trợ chưa được phê duyệt | Không ghi nhận khoản vay mới; theo dõi nghĩa vụ hoàn trả theo căn cứ hiện hành. |
| Tiền ký quỹ bảo đảm nhiều cam kết | Chỉ sử dụng phần được phép và cập nhật số còn bị phong tỏa cho cam kết khác. |
| Nhiều lần xuất trình một LC | Theo dõi từng lần; tổng thanh toán không vượt cam kết còn lại. |
| Retry cùng lệnh thanh toán | Tra cứu mã gốc và Nostro; không ghi Nợ/giải ngân lần hai. |
| Hai lần xuất trình độc lập | Kiểm tra bộ chứng từ và số dư cam kết riêng; ghi nhận hai nghĩa vụ riêng. |
| Thanh toán ngoại tệ khác đồng tiền khoản vay | Dùng tỷ giá và ngày giá trị đã thỏa thuận; ghi nhận chênh lệch theo chính sách. |
| Ngân hàng đại lý khấu trừ phí | Đối chiếu số tiền ròng, phí và điều khoản bên chịu phí; không tự giảm nghĩa vụ khách hàng sai căn cứ. |
| Đã thanh toán nhưng chưa ghi nhận khoản vay | Hoàn tất ghi nhận nguồn cho giao dịch gốc; không chuyển tiền lại. |
| Đã giải ngân nhưng thanh toán chưa rõ | Giữ trạng thái nguồn đang chờ; tra cứu lệnh gốc trước khi tạo lệnh mới. |
| Bảo lãnh bị đòi tiền | Kiểm tra đúng điều kiện yêu cầu, số dư và hiệu lực; thanh toán và truy đòi theo hợp đồng. |
| Khách hàng không hoàn trả đúng hạn | Theo dõi dư nợ/khoản phải thu, lãi/phí và xử lý thu hồi theo hợp đồng. |

## 30. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| LC 100.000 USD có xuất trình phù hợp | Ghi nhận nghĩa vụ thanh toán đúng số tiền, đồng tiền và ngày đến hạn. |
| Khách hàng có 20.000 USD ký quỹ, khoản tín dụng 80.000 USD đã duyệt | Sử dụng đúng hai nguồn; chuyển 100.000 USD; ghi dư nợ tài trợ 80.000 USD. |
| Khách hàng có đủ 100.000 USD tiền của mình | Thanh toán từ tiền khách hàng; không tạo dư nợ tài trợ mới. |
| Khoản tín dụng chưa phê duyệt dù hạn mức danh nghĩa còn | Không tự tạo khoản vay; xử lý nguồn thiếu theo hợp đồng và thẩm quyền. |
| Tiền ký quỹ đang bảo đảm cam kết khác | Không sử dụng phần ký quỹ bị ràng buộc cho cam kết này nếu không có căn cứ. |
| LC trả chậm | Xác định ngày đáo hạn từ đúng mốc trong LC; thanh toán và thu hồi theo lịch tương ứng. |
| Chứng từ có sai biệt | Không tự động coi là phù hợp; lưu sai biệt, waiver và quyết định cuối cùng. |
| Xuất trình một phần 30.000 USD trên LC 100.000 USD | Giảm cam kết còn lại còn 70.000 USD sau khi thanh toán được xác nhận. |
| DRAW-001 bị gửi lại sau timeout | Tra cứu lệnh gốc/Nostro; không thanh toán thêm 30.000 USD. |
| DRAW-002 là lần xuất trình độc lập 25.000 USD | Xử lý riêng nếu đủ điều kiện và LC còn số dư; không coi là retry DRAW-001. |
| PAY-001 20.000 USD và PAY-002 15.000 USD là hai nghĩa vụ riêng cùng trích USD-001 có 50.000 USD khả dụng | Ghi Nợ hai lần đúng mã; tổng 35.000 USD; số dư còn 15.000 USD. |
| PAY-001 bị gửi lại sau timeout | Tra cứu PAY-001 và không ghi Nợ thêm 20.000 USD; PAY-002 vẫn được xử lý theo nghĩa vụ riêng. |
| Thanh toán bằng khoản vay 80.000 USD | Dư nợ tài trợ tăng đúng 80.000 USD; hạn mức khả dụng giảm tương ứng. |
| Thanh toán bằng nguồn kết hợp | Tổng nguồn ký quỹ, tiền khách hàng và tín dụng khớp số tiền thực trả; không trùng nguồn. |
| Ngân hàng đại lý ghi Nợ khác số tiền dự kiến | Đối chiếu phí, tỷ giá và số tiền ròng; xử lý chênh lệch theo thỏa thuận. |
| Bảo lãnh có yêu cầu đòi tiền hợp lệ | Thanh toán theo điều kiện bảo lãnh; ghi nhận quyền truy đòi khách hàng. |
| Timeout sau khi Nostro đã bị ghi Nợ | Hoàn tất ghi nhận và phân bổ cho giao dịch gốc; không chuyển tiền lần hai. |
| Khoản tài trợ đã giải ngân nhưng lệnh thanh toán chưa rõ | Giữ trạng thái pending và đối soát lệnh gốc; không tạo khoản vay/lệnh mới. |
| Đối soát cuối ngày | Cam kết, tiền khách hàng, ký quỹ, dư nợ tài trợ, lệnh thanh toán, Nostro, phí và tỷ giá khớp hoặc có sai lệch truy nguyên được. |

Thanh toán cam kết bằng tiền khách hàng hoặc khoản cấp tín dụng được xem là đúng khi ngân hàng xác định đúng nghĩa vụ với người thụ hưởng, kiểm tra điều kiện thanh toán, sử dụng nguồn tiền theo đúng ủy quyền và phê duyệt, ghi nhận riêng phần tiền khách hàng/ký quỹ và phần tín dụng, đồng thời cập nhật cam kết, dư nợ và nghĩa vụ hoàn trả chính xác. Việc khách hàng thiếu tiền không tự động xóa nghĩa vụ của ngân hàng theo cam kết; khoản tín dụng chỉ được sử dụng khi đã được phê duyệt và đủ điều kiện. Retry cùng lệnh không tạo khoản thanh toán hoặc khoản vay lần hai; các lần xuất trình độc lập phải được ghi nhận riêng và tổng thanh toán không vượt số dư cam kết.
