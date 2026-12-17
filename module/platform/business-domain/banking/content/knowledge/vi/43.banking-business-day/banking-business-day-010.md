# Điều chỉnh ngày đã khóa theo quy trình được áp dụng

Sau khi ngân hàng chốt ngày nghiệp vụ hoặc đóng kỳ kế toán, vẫn có thể phát hiện giao dịch đến muộn, ngày hạch toán sai, ngày giá trị chưa đúng hoặc bút toán bị thiếu. Khi đó, việc điều chỉnh phải theo quy trình được phê duyệt và giữ nguyên dấu vết của sự kiện ban đầu. Không mở lại ngày đã khóa chỉ để sửa một màn hình; cũng không ghi lùi ngày hạch toán vào kỳ đã đóng nếu chưa có căn cứ và thẩm quyền.

Điểm quan trọng là phân biệt ngày nghiệp vụ đã khóa với kỳ kế toán đã đóng. Ngày nghiệp vụ có thể đã hoàn tất batch và chốt số dư cuối ngày, trong khi kỳ tháng/quý vẫn mở. Ngược lại, kỳ kế toán có thể đã đóng và báo cáo đã phát hành, dù một số tác vụ nghiệp vụ của ngày gần nhất vẫn đang được xử lý theo quy trình riêng. Cách xử lý phụ thuộc loại sai lệch, thời điểm phát hiện, bản chất giao dịch, ngày giá trị, tình trạng báo cáo và chính sách kế toán của ngân hàng.

Bài này tập trung vào căn cứ điều chỉnh ngày đã khóa, lựa chọn giữa mở lại ngày/kỳ và ghi bút toán điều chỉnh tại ngày hiện tại, tác động đến số dư/lãi/phí/DPD, thẩm quyền phê duyệt, đối soát và kiểm soát giao dịch chưa rõ kết quả. Các số liệu và bút toán là ví dụ học tập; tài khoản GL, điều kiện mở kỳ và cách trình bày điều chỉnh phải theo quy định kế toán, pháp lý và chính sách có hiệu lực tại ngân hàng.

## 1. Phân biệt ngày nghiệp vụ đã khóa và kỳ kế toán đã đóng

Hai trạng thái này liên quan nhưng không đồng nhất:

| Trạng thái | Ý nghĩa | Hệ quả chính |
|---|---|---|
| Ngày nghiệp vụ đã khóa (business date closed) | Ngân hàng đã hoàn tất hoặc chốt chu kỳ xử lý của một ngày | Không cho giao dịch mới ghi vào ngày đó theo luồng thông thường |
| Batch cuối ngày đã hoàn tất | Các lô giao dịch thuộc chu kỳ đã chạy và có kết quả | Chạy lại phải nhận diện dòng đã thành công, không post trùng |
| Ngày đã chốt số dư | Số dư cuối ngày đã được xác định cho báo cáo/vận hành | Thay đổi phải có dấu vết và cập nhật số dư theo ngày nếu được phép |
| Kỳ kế toán đã đóng (accounting period closed) | Kỳ tháng/quý/năm không còn nhận bút toán thông thường | Điều chỉnh phải theo quy trình mở lại kỳ hoặc xử lý sai sót kỳ trước |
| Báo cáo kỳ đã phát hành | Số liệu đã được công bố/gửi cho bên có quyền nhận | Phải đánh giá ảnh hưởng báo cáo và yêu cầu báo cáo điều chỉnh nếu có |

Ví dụ: ngày 30/06 đã khóa business date nhưng kỳ tháng 6 chưa đóng. Một điều chỉnh có thể được xử lý theo quyền ghi nhận của kỳ tháng 6 nếu quy trình cho phép. Nếu kỳ tháng 6 đã đóng và báo cáo đã phát hành, không thể mặc định ghi lùi journal về 30/06.

### Không đồng nhất “đã khóa” với “không thể điều chỉnh”

Ngày đã khóa có thể được mở lại theo cơ chế ngoại lệ, nhưng chỉ khi có lý do, thẩm quyền, phạm vi và kiểm soát phù hợp. Có trường hợp không mở lại ngày mà ghi bút toán điều chỉnh vào ngày hiện tại, đồng thời giữ ngày hiệu lực kinh tế hoặc value date theo chính sách. Hai cách không thể hoán đổi tùy tiện.

## 2. Các loại sai lệch có thể cần điều chỉnh ngày

Phải xác định đúng loại vấn đề trước khi chọn cách xử lý:

- **Giao dịch đến muộn:** sự kiện xảy ra trước ngày khóa nhưng dữ liệu/bằng chứng chỉ đến sau.
- **Ghi sổ muộn:** giao dịch đủ điều kiện nhưng journal được post trễ.
- **Sai posting date:** journal đã ghi vào ngày/kỳ không đúng.
- **Sai value date:** ngày hiệu lực tính lãi hoặc hiệu lực tài chính bị xác định sai.
- **Thiếu bút toán:** sổ phụ hoặc GL chưa ghi nhận một phần nghiệp vụ.
- **Bút toán trùng:** một yêu cầu bị gửi lại và tạo hai lần ghi sổ.
- **Sai số tiền hoặc tài khoản:** số tiền, đồng tiền, tài khoản nguồn/nhận hoặc thành phần gốc/lãi/phí không đúng.
- **Settlement đến muộn:** tiền quyết toán đến sau nhưng giao dịch khách hàng có thể đã ghi sổ trước.
- **Chứng từ điều chỉnh đến muộn:** bằng chứng mới làm thay đổi kết quả hoặc ngày hiệu lực.
- **Lỗi mapping hoặc batch:** giao dịch có dữ liệu nghiệp vụ đúng nhưng được chuyển vào sai tài khoản GL/ngày nghiệp vụ.

Không phải mọi vấn đề đều cần thay đổi posting date. Ví dụ, settlement đến ngày 01/07 cho lệnh đã ghi Nợ khách hàng và ghi Có clearing ngày 30/06 thường chỉ cần tất toán clearing/nostro ngày 01/07. Không ghi Nợ khách hàng lần hai hoặc mở lại ngày 30/06 chỉ vì settlement đến muộn.

## 3. Căn cứ bắt buộc trước khi điều chỉnh

Hồ sơ điều chỉnh phải chỉ ra sự kiện gốc, quy tắc áp dụng và tác động cần sửa. Tùy nghiệp vụ, bằng chứng có thể gồm:

| Nhóm căn cứ | Ví dụ | Cần xác minh |
|---|---|---|
| Chỉ thị khách hàng | Phiếu giao dịch, lệnh điện tử, xác thực, ủy quyền | Khách hàng có yêu cầu hợp lệ không, yêu cầu được nhận khi nào |
| Bằng chứng nhận tiền | Phiếu thu, xác nhận quỹ, sao kê nostro, thông điệp clearing | Tiền thực tế được nhận/chi ngày nào |
| Bằng chứng thanh toán | Mã lệnh, phản hồi đối tác, thông tin settlement | Lệnh đã gửi, đã quyết toán, bị trả lại hay chưa rõ |
| Hợp đồng/sản phẩm | Điều khoản ngày giá trị, ngày đến hạn, cut-off | Ngày hiệu lực tài chính nào được phép |
| Hồ sơ tín dụng/tiền gửi | Lịch trả nợ, lịch tính lãi, điều khoản phí | Tác động đến gốc, lãi, phí và DPD |
| Quy tắc kế toán | Lịch kỳ, chính sách điều chỉnh, tài khoản GL | Có được ghi lùi/mở lại kỳ không |
| Phê duyệt | Quyết định ngoại lệ, phê duyệt mở kỳ, phê duyệt điều chỉnh | Người duyệt có đúng thẩm quyền không |
| Nhật ký hệ thống | Transaction ID, journal ID, timestamp, trạng thái batch | Đã ghi nhận ở hệ thống nào và có bị ghi trùng không |

Không dùng email trao đổi hoặc yêu cầu miệng làm căn cứ duy nhất nếu quy trình đòi hỏi chứng từ chính thức. Không điều chỉnh ngày chỉ để khớp báo cáo mà chưa xác định nguyên nhân gốc.

## 4. Xác định loại ngày cần điều chỉnh

Trước khi thay đổi, phải chỉ rõ trường ngày nào đang sai:

| Trường ngày | Câu hỏi cần trả lời | Tác động chính |
|---|---|---|
| Initiated date/time | Khách hàng khởi tạo lúc nào? | Bằng chứng yêu cầu và SLA kênh |
| Received date/time | Ngân hàng nhận lệnh lúc nào? | Cut-off và phân loại ngày tiếp nhận |
| Business date | Giao dịch thuộc chu kỳ nghiệp vụ nào? | Batch và báo cáo ngày |
| Posting date | Journal được ghi sổ vào ngày nào? | Sổ kế toán và kỳ kế toán |
| Value date | Hiệu lực tài chính/tính lãi từ ngày nào? | Lãi tiền gửi, lãi vay, số dư theo ngày |
| Settlement date | Nghĩa vụ tiền được quyết toán ngày nào? | Clearing, nostro và đối tác |
| Due date | Khoản nợ đến hạn ngày nào? | DPD, phí/lãi quá hạn và phân loại nợ |

Nếu posting date đúng nhưng value date sai, không nhất thiết phải mở lại kỳ kế toán. Có thể cần điều chỉnh value date và tính lại lãi theo chính sách. Nếu posting date sai và kỳ đã đóng, cần xử lý theo quy trình sai sót kỳ trước. Nếu settlement date đến muộn nhưng clearing đang phản ánh đúng, không thay posting date của khách hàng.

## 5. Quyết định mở lại ngày hay ghi điều chỉnh tại ngày hiện tại

Hai phương án phổ biến:

### Phương án A: Mở lại ngày/kỳ đã khóa

Chỉ áp dụng khi chính sách cho phép và sai lệch cần được ghi nhận trực tiếp vào ngày/kỳ gốc. Cần xác định:

- Người/cấp có quyền mở lại.
- Phạm vi mở: một ngày, một nhóm giao dịch hay toàn kỳ.
- Thời gian mở và thời điểm tự khóa lại.
- Batch nào được phép chạy lại.
- Giao dịch nào được phép ghi bổ sung/điều chỉnh.
- Báo cáo nào phải tạo lại hoặc đánh dấu phiên bản mới.
- Cách ngăn giao dịch đã thành công bị post lần hai.

Mở lại ngày không đồng nghĩa chạy lại toàn bộ batch. Chỉ xử lý giao dịch được duyệt trong phạm vi mở và kiểm soát từng transaction ID/journal ID.

### Phương án B: Ghi điều chỉnh tại ngày hiện tại

Khi không mở lại kỳ đã đóng hoặc chính sách yêu cầu ghi nhận tại kỳ hiện tại, ngân hàng tạo bút toán điều chỉnh có tham chiếu giao dịch/sự kiện gốc. Có thể lưu ngày hiệu lực kinh tế hoặc value date riêng nếu quy tắc cho phép, nhưng posting date vẫn là ngày ghi sổ thực tế.

Phương án này phải đánh giá:

- Phân loại điều chỉnh kỳ trước hay nghiệp vụ kỳ hiện tại.
- Có cần trình bày lại báo cáo hoặc thuyết minh không.
- Có cần tính lại lãi/phí/DPD theo value date không.
- Có tác động đến số dư đầu kỳ hoặc vốn chủ sở hữu không.
- Có cần thông báo khách hàng/cơ quan quản lý/bên liên quan không.

### Không chọn phương án chỉ theo sự thuận tiện

Không mở lại ngày chỉ vì dễ sửa dữ liệu. Không ghi điều chỉnh kỳ hiện tại chỉ để tránh xin phê duyệt mở kỳ nếu chính sách yêu cầu sửa vào kỳ gốc. Quyết định phải dựa trên bản chất sai lệch, mức trọng yếu, trạng thái kỳ và quy định áp dụng.

## 6. Quy trình kiểm soát khi mở lại ngày đã khóa

Một quy trình tham khảo:

1. Tạo hồ sơ yêu cầu mở lại ngày, nêu business date/kỳ và phạm vi giao dịch.
2. Đính kèm bằng chứng gốc và giải thích nguyên nhân đến muộn/sai lệch.
3. Đánh giá ảnh hưởng đến sổ phụ, GL, số dư, lãi, phí, clearing, báo cáo và khách hàng.
4. Xác định batch/giao dịch liên quan và trạng thái đã post/chưa post.
5. Người có thẩm quyền phê duyệt mở lại theo ngưỡng và loại sai lệch.
6. Mở đúng phạm vi và thời gian; ghi nhật ký ai mở, ai thao tác.
7. Chỉ ghi bổ sung/điều chỉnh các giao dịch được phê duyệt.
8. Đối chiếu sổ phụ, GL, clearing và số dư theo ngày.
9. Tạo lại báo cáo/chốt lại ngày theo quy trình.
10. Đóng lại ngày/kỳ và lưu bằng chứng hoàn tất.

Nếu ngày được mở lại chỉ để post một journal bổ sung, phải giới hạn quyền và phạm vi. Không để người dùng có thể sửa tùy ý mọi giao dịch của ngày cũ.

## 7. Trường hợp không mở lại kỳ kế toán

Khi kỳ đã đóng chính thức, phương án điều chỉnh phải theo chính sách kế toán và quy định có liên quan. Có thể cần ghi nhận ở kỳ hiện tại như điều chỉnh sai sót kỳ trước, mở lại kỳ theo thẩm quyền đặc biệt hoặc lập báo cáo điều chỉnh. Không tự chọn cách hạch toán nếu chưa xác định mức trọng yếu và quy định áp dụng.

Thông tin cần giữ:

- Ngày sự kiện gốc.
- Posting date của bút toán ban đầu (nếu có).
- Posting date của điều chỉnh.
- Value date và ngày ảnh hưởng lãi.
- Kỳ kế toán gốc và kỳ ghi điều chỉnh.
- Lý do không ghi vào kỳ gốc.
- Mã journal gốc và journal điều chỉnh.
- Người lập, người kiểm tra, người duyệt.
- Báo cáo/kỳ nào bị ảnh hưởng và cách trình bày.

Không sửa trực tiếp số dư đầu kỳ hoặc số dư cuối kỳ đã báo cáo mà không có journal/điều chỉnh hợp lệ.

## 8. Phân biệt back-value và backdate posting

Hai khái niệm không đồng nghĩa:

- **Back-value:** áp dụng ngày giá trị trong quá khứ theo căn cứ hợp lệ, thường ảnh hưởng đến lãi hoặc hiệu lực tài chính.
- **Backdate posting:** ghi journal với posting date lùi về ngày trước; tác động trực tiếp đến kỳ kế toán và báo cáo.

Có thể posting date là 03/07 nhưng value date là 30/06. Điều đó không có nghĩa journal đã được ghi vào sổ tháng 6. Ngược lại, nếu journal được backdate vào 30/06, phải có quyền và quy trình cho phép ghi lùi kỳ.

### Ví dụ

Khách hàng nộp tiền ngày 30/06, nhưng chứng từ hợp lệ đến ngân hàng ngày 02/07. Sau xác minh, sản phẩm cho phép value date 30/06, nhưng kỳ tháng 6 đã đóng. Ngân hàng có thể ghi journal ngày 02/07 và xử lý hiệu lực lãi từ 30/06 theo chính sách. Không tự đổi posting date thành 30/06 khi chưa được phép mở lại kỳ.

## 9. Ví dụ điều chỉnh giao dịch tiền gửi bị ghi muộn

Khách hàng nộp 100.000.000 VND vào tài khoản tiết kiệm ngày 30/06. Tiền được nhận và có chứng từ ngày 30/06, nhưng do lỗi batch, tài khoản khách hàng chỉ được ghi Có ngày 01/07. Kỳ tháng 6 đã đóng.

Dữ kiện:

- Số tiền: 100.000.000 VND.
- Ngày nhận tiền thực tế: 30/06.
- Posting date ban đầu: 01/07.
- Value date theo điều khoản sau khi xác minh: 30/06.
- Lãi suất giả định: 3%/năm, Actual/365.
- Số ngày bị ảnh hưởng: 1 ngày.

Lãi tăng thêm minh họa:

100.000.000 × 3% × 1 / 365 ≈ 8.219 VND.

Ngân hàng phải:

- Xác minh chứng từ nhận tiền và lỗi batch.
- Giữ posting date thực tế theo quy trình kỳ đã đóng, trừ khi được phép mở lại.
- Điều chỉnh value date/lãi theo căn cứ.
- Ghi nhận chi phí lãi/phải trả lãi bổ sung theo tài khoản và quy trình.
- Thông báo khách hàng nếu chính sách yêu cầu.
- Liên kết journal lãi điều chỉnh với giao dịch tiền gửi gốc.

Không ghi Có thêm 100 triệu vào tài khoản khách hàng nếu số tiền gốc đã được ghi nhận ngày 01/07; chỉ điều chỉnh phần hiệu lực/lãi còn thiếu theo kết quả xác minh.

## 10. Ví dụ giao dịch chuyển tiền đã ghi Nợ nhưng settlement đến sau

Ngày 30/06, ngân hàng đã ghi Nợ tài khoản khách hàng 50.000.000 VND và Có phải trả clearing. Settlement với ngân hàng khác chỉ hoàn tất ngày 01/07.

Nếu journal ngày 30/06 và clearing đang đúng:

- Không mở lại ngày 30/06 chỉ vì settlement đến ngày 01/07.
- Ngày 01/07 ghi Nợ clearing/Có nostro theo bằng chứng settlement.
- Không ghi Nợ tài khoản khách hàng lần hai.
- Đối chiếu mã lệnh, ngày settlement và sao kê nostro.

Nếu phản hồi đến ngày 01/07 cho biết lệnh bị trả lại và tiền đã hoàn về, phải tạo bút toán hoàn/đảo theo ngày và quy tắc thực tế, liên kết giao dịch gốc. Không xóa journal 30/06 hoặc tự thay posting date nếu không có căn cứ.

## 11. Ví dụ điều chỉnh khoản thu nợ sau khi ngày đã khóa

Khoản vay đến hạn ngày 30/06. Khách hàng đã nộp 20.000.000 VND tại quầy ngày 30/06, nhưng batch phân bổ thu nợ chỉ chạy ngày 01/07.

Giả sử hợp đồng và chứng từ xác nhận khoản tiền đủ điều kiện thu nợ với value date 30/06:

- Tiền nhận thực tế: 20.000.000 VND.
- Phân bổ theo hợp đồng: 18.000.000 VND gốc và 2.000.000 VND lãi.
- Posting date của batch: 01/07.
- Value date hợp lệ: 30/06.

Phải xác định tiền đã được ghi Có tài khoản chờ/clearing ngày 30/06 hay chưa. Nếu đã ghi nhận tiền chờ, ngày 01/07 có thể chuyển khoản chờ sang thu nợ bằng bút toán liên kết. Không ghi nhận tiền nhận lần hai. Sau khi phân bổ, phải tính lại dư nợ gốc, lãi phải thu, DPD và phí chậm trả theo value date được phê duyệt.

Nếu value date hợp lệ là 01/07, không tự xóa một ngày quá hạn chỉ vì khách hàng nộp tiền tại quầy ngày trước đó; phải theo điều khoản nhận tiền và thời điểm khoản tiền được coi là thanh toán.

## 12. Bút toán điều chỉnh và nguyên tắc không ghi đè

Điều chỉnh phải tạo dấu vết kế toán riêng. Không xóa hoặc sửa trực tiếp journal đã ghi sổ nếu chính sách yêu cầu giữ nguyên lịch sử.

### Điều chỉnh lãi tiền gửi

Nếu khách hàng được hưởng thêm 8.219 VND lãi do value date được điều chỉnh:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Chi phí lãi tiền gửi hoặc khoản phải trả lãi | Nợ | 8.219 VND |
| Tiền gửi khách hàng hoặc lãi phải trả khách hàng | Có | 8.219 VND |

Nếu lãi đã được trích trước, ghi giảm/tăng khoản phải trả tương ứng; không ghi nhận chi phí lần hai. Chiều tài khoản cụ thể theo trạng thái hạch toán và hệ thống tài khoản.

### Điều chỉnh khoản thu nợ

Nếu khoản tiền đã vào tài khoản chờ thu nợ ngày 30/06:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền nhận chờ phân bổ/clearing | Nợ | 20.000.000 VND |
| Cho vay khách hàng – dư nợ gốc | Có | 18.000.000 VND |
| Lãi phải thu | Có | 2.000.000 VND |

Bút toán chỉ minh họa trường hợp tiền đã được ghi nhận vào tài khoản chờ và phân bổ đủ theo hợp đồng. Nếu tiền chưa được ghi nhận, phải hạch toán theo nguồn tiền thực nhận, không dùng bút toán trên để tạo tiền.

### Điều chỉnh sai posting date

Nếu được phê duyệt mở lại kỳ và journal gốc phải được ghi vào ngày khác, quy trình có thể yêu cầu đảo journal sai và post journal đúng ngày. Nếu không mở lại, có thể ghi điều chỉnh ở ngày hiện tại. Không ghi cả journal đúng và journal điều chỉnh mà không đảo/loại trừ tác động của journal sai, vì sẽ làm tăng/giảm số dư hai lần.

## 13. Phân biệt bổ sung bút toán, đảo và hoàn tiền

| Loại xử lý | Khi dùng | Tác động |
|---|---|---|
| Bổ sung bút toán | Nghiệp vụ đúng nhưng thiếu một thành phần kế toán | Ghi phần còn thiếu, liên kết giao dịch gốc |
| Điều chỉnh | Số tiền/tài khoản/ngày hoặc thành phần đã ghi cần sửa | Ghi tăng/giảm phần sai với căn cứ |
| Đảo (reversal) | Journal gốc cần triệt tiêu toàn bộ hoặc một phần | Tạo journal ngược liên kết gốc |
| Hoàn tiền (refund/return) | Tiền thực tế được trả lại khách hàng hoặc đối tác | Tạo dòng tiền/bút toán mới theo sự kiện hoàn |
| Tái phân bổ | Tiền đã nhận nhưng phân bổ sai gốc/lãi/phí hoặc sai tài khoản chờ | Chuyển đúng thành phần, không tạo thêm tiền |

Không dùng bút toán đảo để xử lý mọi giao dịch đến muộn. Nếu giao dịch gốc đúng và chỉ thiếu xác nhận settlement, cập nhật clearing/trạng thái là đủ. Nếu khách hàng đã bị ghi Nợ đúng nhưng đối tác trả tiền ngày sau, ghi nhận hoàn tiền khi có bằng chứng; không xóa giao dịch gốc.

## 14. Tác động đến số dư theo ngày và số dư hiện tại

Điều chỉnh ngày có thể ảnh hưởng cả số dư lịch sử và số dư hiện tại. Cần tách:

- Số dư sổ cái tại ngày gốc.
- Số dư sổ cái hiện tại.
- Số dư khả dụng.
- Số dư theo ngày giá trị phục vụ tính lãi.
- Số dư GL theo kỳ.
- Số dư clearing/suspense.

Nếu điều chỉnh value date nhưng không thay posting date, số dư tiền gửi hiện tại có thể không đổi, trong khi lãi tích lũy thay đổi. Nếu bổ sung một giao dịch tiền gửi bị thiếu, số dư hiện tại và số dư lịch sử có thể cùng thay đổi theo quy tắc. Nếu chỉ điều chỉnh phân bổ gốc/lãi, tổng tiền gửi có thể không đổi nhưng dư nợ gốc và lãi phải thu thay đổi.

Không trình bày số dư lịch sử đã điều chỉnh như thể đó là dữ liệu ban đầu. Phải giữ được số dư trước điều chỉnh, số dư sau điều chỉnh, ngày hiệu lực và mã journal.

## 15. Tác động đến lãi, phí, DPD và hạn mức

Ngày đã khóa có thể ảnh hưởng nhiều chỉ tiêu:

| Chỉ tiêu | Trường hợp ảnh hưởng | Cần tính lại |
|---|---|---|
| Lãi tiền gửi | Value date được lùi/tiến hoặc tiền gửi ghi nhận muộn | Số dư đủ điều kiện, số ngày, lãi suất, cơ sở ngày |
| Lãi cho vay | Ngày thu nợ hoặc ngày giải ngân thay đổi | Dư nợ theo ngày, lãi dự thu/đã thu |
| DPD | Ngày đến hạn hoặc value date khoản thu thay đổi | Ngày quá hạn và trạng thái khoản vay |
| Phí chậm trả | Khoản thanh toán được xác nhận hiệu lực sớm/muộn | Số ngày và cơ sở tính phí |
| Phí giao dịch | Sự kiện phát sinh phí bị xác định sai ngày/trạng thái | Biểu phí, ngày hiệu lực, hoàn/thu bổ sung |
| Hạn mức | Giao dịch bị ghi trùng hoặc bị đảo/hoàn | Mức sử dụng và phần được giải phóng |
| Số dư khả dụng | Hold bị treo hoặc giải phóng muộn | Số tiền có thể sử dụng và hạn mức thấu chi |

Điều chỉnh ngày không tự động làm thay đổi mọi chỉ tiêu. Chỉ tính lại những chỉ tiêu có quan hệ với trường ngày được sửa và theo hợp đồng/chính sách. Ví dụ sửa value date tiền gửi có thể làm thay đổi lãi nhưng không thay đổi posting date của journal gốc.

## 16. Điều chỉnh giao dịch liên quan ngoại tệ

Với giao dịch ngoại tệ, điều chỉnh ngày có thể làm thay đổi tỷ giá áp dụng, ngày giá trị và chênh lệch FX. Cần xác định:

- Ngày giao dịch và ngày giá trị ban đầu.
- Tỷ giá đã chốt và nguồn tỷ giá.
- Ngày thị trường/đồng tiền hoạt động.
- Ngày settlement và tỷ giá thanh toán nếu khác.
- Đồng tiền ghi Nợ/Có.
- Chênh lệch tỷ giá đã ghi nhận.
- Quy tắc điều chỉnh và người có thẩm quyền.

Không tự áp dụng tỷ giá hiện tại cho một giao dịch lịch sử chỉ vì ngày hạch toán được sửa. Nếu hợp đồng quy định tỷ giá chốt tại ngày giao dịch, phải giữ tỷ giá đó trừ khi có căn cứ điều chỉnh. Nếu ngày giá trị thay đổi và hợp đồng yêu cầu tỷ giá khác, phải tính lại phần liên quan theo đúng điều khoản.

## 17. Điều chỉnh tài khoản clearing và suspense

Giao dịch đến muộn thường đi kèm số dư clearing/suspense. Trước khi điều chỉnh ngày, phải biết tiền đã thực nhận/thực chi chưa và khoản trung gian đang đại diện cho nghĩa vụ nào.

### Clearing

Nếu lệnh đã ghi Nợ khách hàng và Có phải trả clearing ngày 30/06, settlement đến ngày 01/07 thì:

- Giữ nguyên journal khách hàng ngày 30/06.
- Để clearing tồn tại cuối ngày 30/06 nếu chưa settlement.
- Ngày 01/07 ghi Nợ clearing/Có nostro khi có xác nhận.
- Đối chiếu clearing sau settlement về đúng số dư.

Không mở lại ngày 30/06 để ghi Nợ khách hàng lần nữa.

### Suspense

Nếu tiền nhận ngày 30/06 chưa xác định được người hưởng, có thể ghi Nợ nostro/Có suspense. Khi xác minh ngày 02/07, ghi Nợ suspense/Có tiền gửi khách hàng theo căn cứ. Value date của khách hàng phải được xác định riêng; không tự lùi posting date về ngày nhận tiền nếu kỳ đã đóng.

### Tuổi tồn

Mỗi khoản clearing/suspense phải có mã giao dịch, ngày phát sinh, số tiền, đồng tiền, lý do, người phụ trách, thời hạn và trạng thái. Điều chỉnh ngày không được dùng để xóa số dư treo mà chưa giải quyết nghĩa vụ gốc.

## 18. Retry và phân biệt hai giao dịch hợp lệ độc lập

Trong quy trình điều chỉnh ngày, việc chạy lại batch hoặc gửi lại lệnh có thể làm phát sinh ghi sổ trùng nếu không đối chiếu mã gốc. Cần phân biệt:

| Tình huống | Dấu hiệu | Kết quả đúng |
|---|---|---|
| Retry cùng yêu cầu | Cùng transaction ID/idempotency key và cùng nội dung | Trả trạng thái gốc; không tạo journal hoặc ngày hạch toán mới |
| Retry cùng file/batch | Cùng file ID/phiên bản hoặc mã dòng đã xử lý | Không post lại dòng thành công |
| Cùng mã nhưng đổi số tiền/ngày/tài khoản | Payload khác giao dịch gốc | Báo xung đột; không ghi đè |
| Hai giao dịch độc lập | Hai mã yêu cầu và hai chỉ thị riêng | Hạch toán riêng, kể cả cùng số tiền và value date |
| Một giao dịch gốc và một bút toán điều chỉnh | Mã journal khác nhưng có liên kết adjustment reference | Ghi nhận là điều chỉnh của giao dịch gốc, không phải giao dịch khách hàng thứ hai |
| Một giao dịch gốc và một giao dịch hoàn | Có bằng chứng tiền trả lại và mã hoàn riêng | Ghi nhận dòng hoàn/đảo liên kết gốc |

### Ví dụ retry khi mở lại ngày

Giao dịch TX-630 đã ghi Nợ khách hàng 10.000.000 VND ngày 30/06, journal J-630 tồn tại. Batch cuối ngày timeout và nhân viên yêu cầu chạy lại. Hệ thống phải nhận diện TX-630/J-630 đã post, không ghi Nợ lần hai. Nếu cần điều chỉnh ngày, tạo hồ sơ điều chỉnh riêng, không dùng retry batch để ghi lại giao dịch.

### Hai lệnh hợp lệ cùng số tiền

Khách hàng gửi TX-631 và TX-632, mỗi lệnh 10.000.000 VND, cùng tài khoản nhận nhưng thanh toán hai hóa đơn khác nhau. Cả hai có chỉ thị riêng. Khi điều chỉnh ngày của TX-631, không thay đổi ngày hoặc journal của TX-632. Không gộp hai lệnh thành một giao dịch chỉ vì cùng số tiền và cùng ngày.

## 19. Thẩm quyền và phân tách nhiệm vụ

Điều chỉnh ngày đã khóa có thể ảnh hưởng số dư, lãi, phí, DPD, báo cáo và nghĩa vụ với khách hàng. Quyền thực hiện phải được tách theo vai trò:

| Vai trò | Trách nhiệm |
|---|---|
| Đơn vị phát hiện | Ghi nhận sai lệch, mã giao dịch và bằng chứng |
| Người lập yêu cầu | Xác định loại ngày, số tiền và phạm vi điều chỉnh |
| Đơn vị nghiệp vụ | Xác nhận quy tắc sản phẩm, hợp đồng và tác động khách hàng |
| Kế toán/kiểm soát | Xác nhận tài khoản, kỳ, bút toán và ảnh hưởng báo cáo |
| Người phê duyệt | Duyệt mở lại ngày/kỳ hoặc bút toán điều chỉnh theo ngưỡng |
| Vận hành hệ thống | Thực hiện đúng phạm vi đã duyệt và lưu nhật ký |
| Đối soát độc lập | Xác nhận số dư, journal, clearing và báo cáo sau điều chỉnh |

Người lập không tự phê duyệt yêu cầu của mình nếu chính sách yêu cầu maker-checker. Người vận hành không tự chọn ngày hiệu lực hoặc tài khoản GL ngoài nội dung đã được duyệt.

### Các yếu tố xác định cấp duyệt

- Mức trọng yếu số tiền.
- Số ngày lùi/tiến.
- Kỳ kế toán đang mở hay đã đóng.
- Báo cáo đã phát hành hay chưa.
- Tác động đến khách hàng và lãi/phí.
- Có ảnh hưởng đến DPD/phân loại nợ không.
- Có liên quan giao dịch ngoại tệ hoặc thanh toán xuyên biên giới không.
- Có cần mở lại business date/batch không.

## 20. Thông tin hồ sơ điều chỉnh phải lưu

Một hồ sơ đủ để kiểm tra lại cần có:

- Mã hồ sơ điều chỉnh.
- Transaction ID, journal ID và mã batch gốc.
- Tài khoản khách hàng và tài khoản GL liên quan.
- Số tiền, đồng tiền và thành phần gốc/lãi/phí.
- Ngày khởi tạo, ngày tiếp nhận, business date, posting date, value date và settlement date.
- Ngày/kỳ đã khóa hoặc đã đóng.
- Giá trị ngày cũ và ngày đề xuất.
- Nguyên nhân, chứng từ và quy tắc áp dụng.
- Tác động đến số dư, lãi, phí, DPD, hạn mức và báo cáo.
- Phương án: mở lại ngày/kỳ hay ghi điều chỉnh hiện tại.
- Người lập, người kiểm tra, người phê duyệt và thời điểm.
- Journal điều chỉnh/đảo và mã tham chiếu.
- Kết quả đối soát sau điều chỉnh.

Không chỉ lưu một trường “adjusted=true”. Cần giữ dữ liệu trước/sau và lịch sử trạng thái để kiểm toán có thể tái dựng quyết định.

## 21. Đối soát sau điều chỉnh

Sau khi thực hiện, phải xác nhận điều chỉnh đã tác động đúng các hệ thống liên quan:

### Sổ phụ khách hàng

- Giao dịch gốc còn được truy vết.
- Dòng điều chỉnh/hoàn có mã và diễn giải rõ.
- Số dư trước/sau đúng.
- Ngày giá trị và lãi theo ngày đúng.
- Không có giao dịch retry bị ghi trùng.

### Sổ cái và tài khoản kiểm soát

- Journal điều chỉnh cân bằng.
- Tài khoản GL đúng bản chất.
- Số dư tài khoản kiểm soát khớp tổng sổ phụ.
- Kỳ hạch toán đúng theo phương án đã duyệt.
- Bút toán gốc không bị mất dấu.

### Clearing và suspense

- Clearing khớp lệnh chưa settlement hoặc đã settlement.
- Suspense có căn cứ, chủ xử lý và thời hạn.
- Không đảo clearing khi tiền chưa thực sự về/đi.
- Không chuyển suspense sang tài khoản khách hàng khi chưa xác minh người nhận.

### Lãi, phí, DPD và báo cáo

- Lãi tính lại theo value date và cơ sở ngày.
- Phí/thuế điều chỉnh đúng biểu phí và thời điểm.
- DPD và trạng thái khoản vay cập nhật đúng.
- Báo cáo ngày/kỳ có phiên bản và ghi chú điều chỉnh.
- Báo cáo đã phát hành được đánh giá tác động và xử lý theo quy trình.

## 22. Giao dịch chưa rõ kết quả khi ngày đã khóa

Một giao dịch có thể bị timeout đúng lúc khóa ngày: hệ thống chưa biết lệnh đã ghi sổ hoặc settlement hay chưa. Không được coi timeout là thất bại và gửi lệnh mới.

Hồ sơ tra soát cần có:

- Transaction ID/idempotency key.
- Journal ID nếu đã có.
- Batch ID và dòng giao dịch.
- Timestamp nguồn, múi giờ và business date.
- Posting/value/settlement date đang ghi nhận.
- Số dư sổ phụ và GL.
- Hold, clearing, suspense liên quan.
- Phản hồi từ đối tác/nostro.
- Chủ xử lý, thời hạn và trạng thái cuối.

Nếu journal đã tồn tại, không post lại. Nếu chưa rõ tiền đã đi hay chưa, tra soát đối tác và tài khoản thanh toán. Chỉ sau khi có kết quả mới xác định có cần bút toán bổ sung, đảo/hoàn hoặc điều chỉnh ngày.

## 23. Tải cao, độ trễ và kiểm soát điều chỉnh hàng loạt

Cuối tháng/quý/năm, có thể phát sinh nhiều yêu cầu điều chỉnh ngày đã khóa cùng lúc. Rủi ro gồm mở lại nhầm kỳ, post trùng batch, sửa sai ngày giá trị, lệch sổ phụ-GL và bỏ sót tác động lãi/phí.

Yêu cầu nghiệp vụ:

- Mỗi yêu cầu điều chỉnh có mã riêng và liên kết transaction/journal gốc.
- Mỗi yêu cầu xác định rõ loại ngày được sửa; không dùng một trường ngày chung.
- Quyền mở lại ngày/kỳ có phạm vi, thời hạn và người duyệt.
- Chỉ giao dịch nằm trong danh sách được duyệt mới được xử lý khi mở lại.
- Batch chạy lại phải bỏ qua dòng đã post và phân loại rõ dòng pending/từ chối.
- Điều chỉnh kỳ hiện tại phải phân biệt với giao dịch mới phát sinh kỳ hiện tại.
- Bút toán gốc và bút toán điều chỉnh phải có liên kết hai chiều.
- Số dư khách hàng, GL, clearing và suspense phải đối chiếu sau mỗi đợt.
- Lãi/phí/DPD được tính lại theo đúng value date và hợp đồng.
- Báo cáo đã phát hành phải có phiên bản hoặc thông tin điều chỉnh theo quy định.
- Timeout trong quá trình điều chỉnh không được tạo journal lần hai khi retry.
- Mọi ngoại lệ phải có chủ xử lý và thời hạn.

### Ví dụ một batch điều chỉnh

Ngân hàng nhận 100 yêu cầu điều chỉnh sau khi ngày 30/06 đã khóa:

- 40 yêu cầu điều chỉnh value date nhưng posting date đúng.
- 20 yêu cầu bổ sung bút toán bị thiếu.
- 15 yêu cầu sửa sai tài khoản GL.
- 10 yêu cầu liên quan settlement đến muộn.
- 10 yêu cầu là retry của giao dịch đã post.
- 5 yêu cầu chưa đủ chứng từ.

Kết quả xử lý phải phân loại đúng từng nhóm. 10 yêu cầu retry không tạo journal mới; 5 yêu cầu thiếu chứng từ giữ trạng thái chờ; 10 settlement muộn chỉ xử lý clearing/nostro nếu journal khách hàng đã đúng; các nhóm còn lại cần phương án và phê duyệt phù hợp. Không mở lại toàn bộ ngày cho cả 100 yêu cầu chỉ vì chúng cùng phát hiện sau 30/06.

### Độ trễ và SLA

Theo dõi riêng:

1. Thời gian phát hiện đến khi tạo hồ sơ điều chỉnh.
2. Thời gian xác minh chứng từ và loại ngày sai.
3. Thời gian phê duyệt mở lại ngày/kỳ hoặc bút toán hiện tại.
4. Thời gian thực hiện và đối chiếu sổ phụ-GL.
5. Thời gian tính lại lãi/phí/DPD.
6. Thời gian hoàn tất clearing/suspense.
7. Thời gian cập nhật báo cáo và thông báo khách hàng.
8. Tỷ lệ retry bị post trùng và tuổi tồn giao dịch chưa rõ.

SLA nên quy định p95/p99 theo loại điều chỉnh, tỷ lệ yêu cầu thiếu chứng từ, thời gian kỳ bị mở lại, số journal điều chỉnh chưa đối soát, số dư clearing/suspense quá hạn và số sai lệch lãi/phí sau điều chỉnh. Không đánh giá đạt chỉ bằng thời gian hoàn tất yêu cầu nếu số dư và báo cáo vẫn sai.

## 24. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra lựa chọn phương án và tác động sau điều chỉnh. Ngưỡng trọng yếu, cấp duyệt, khả năng mở kỳ và cách hạch toán phải theo chính sách có hiệu lực của ngân hàng.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| DA-01 | Business date 30/06 đã khóa nhưng kỳ tháng 6 còn mở | Phân biệt trạng thái ngày và kỳ; chọn cách xử lý theo quyền |
| DA-02 | Kỳ tháng 6 đã đóng và báo cáo đã phát hành | Không tự ghi lùi; đánh giá quy trình điều chỉnh kỳ trước/mở lại kỳ |
| DA-03 | Settlement ngày 01/07 cho lệnh đã ghi Nợ và Có clearing ngày 30/06 | Chỉ tất toán clearing/nostro ngày 01/07; không mở lại để ghi Nợ khách hàng |
| DA-04 | Chứng từ gốc xác nhận giao dịch nhận tiền ngày 30/06 nhưng batch post ngày 01/07 | Xác định posting date/value date và phương án điều chỉnh dựa trên chứng từ |
| DA-05 | Sai value date nhưng posting date đúng | Điều chỉnh value date/lãi theo quy tắc; không tự đổi posting date |
| DA-06 | Sai posting date vào kỳ đã đóng | Chuyển quy trình mở kỳ hoặc điều chỉnh kỳ hiện tại theo thẩm quyền |
| DA-07 | Yêu cầu sửa ngày không có chứng từ | Từ chối hoặc yêu cầu bổ sung; không điều chỉnh theo yêu cầu miệng |
| DA-08 | Giao dịch đến muộn thuộc ngày đã khóa | Có mã gốc, timestamp, business date và căn cứ ngày được đề xuất |
| DA-09 | Đề xuất mở lại một ngày để bổ sung một journal | Giới hạn phạm vi/người dùng/giao dịch và thời gian mở |
| DA-10 | Mở lại ngày theo phê duyệt | Lưu người duyệt, lý do, phạm vi, thời gian mở và thời điểm đóng lại |
| DA-11 | Mở ngày đã khóa nhưng batch có 990 dòng đã post | Không post lại các dòng thành công |
| DA-12 | Một dòng batch chưa post và nằm trong phạm vi mở lại | Chỉ ghi nhận dòng đó khi đủ căn cứ/phê duyệt |
| DA-13 | Một dòng batch pending chưa rõ settlement | Tra soát theo mã gốc; không gửi lại gây ghi trùng |
| DA-14 | Chọn ghi điều chỉnh tại ngày hiện tại | Giữ posting date hiện tại và tham chiếu sự kiện/kỳ gốc |
| DA-15 | Back-value hợp lệ nhưng không được backdate posting | Value date thay đổi theo căn cứ; posting date không bị lùi |
| DA-16 | Backdate posting vào kỳ đóng nhưng chưa có phê duyệt | Chặn thao tác |
| DA-17 | Kỳ đã đóng cần điều chỉnh sai sót kỳ trước | Áp dụng đúng phương án kế toán và đánh giá báo cáo liên quan |
| DA-18 | Giao dịch tiền gửi 100 triệu có value date sớm hơn một ngày | Tính lại lãi theo Actual/365 và lưu journal điều chỉnh |
| DA-19 | Lãi tăng thêm 100m×3%×1/365 | Kết quả xấp xỉ 8.219 VND trước làm tròn theo sản phẩm |
| DA-20 | Tiền gửi gốc đã được ghi Có ngày 01/07, chỉ value date cần sửa | Không ghi Có thêm 100 triệu; chỉ điều chỉnh hiệu lực/lãi |
| DA-21 | Khoản thu nợ 20 triệu gồm 18 triệu gốc và 2 triệu lãi đã vào tài khoản chờ | Phân bổ từ tài khoản chờ; không ghi nhận tiền nhận lần hai |
| DA-22 | Value date khoản thu nợ được xác nhận 30/06 | Tính lại gốc/lãi/DPD/phí theo hợp đồng và lưu căn cứ |
| DA-23 | Value date khoản thu nợ là 01/07 | Không xóa ngày quá hạn nếu hợp đồng quy định |
| DA-24 | Giao dịch đã ghi Nợ khách hàng 50 triệu, settlement ngày sau | Không ghi Nợ khách hàng lần hai |
| DA-25 | Giao dịch gốc sai và cần đảo | Tạo journal đảo liên kết gốc, không xóa journal ban đầu |
| DA-26 | Chỉ sai phí 100 nghìn | Điều chỉnh phần phí; không đảo toàn bộ tiền chuyển |
| DA-27 | Giao dịch đã đúng, chỉ thiếu xác nhận settlement | Cập nhật clearing/trạng thái; không tạo bút toán khách hàng mới |
| DA-28 | Điều chỉnh làm thay đổi số dư lịch sử | Lưu số dư trước/sau, ngày hiệu lực và mã điều chỉnh |
| DA-29 | Điều chỉnh ngày ảnh hưởng lãi tiền gửi | Tính lại lãi theo value date và cơ sở ngày |
| DA-30 | Điều chỉnh ngày ảnh hưởng lãi vay/DPD | Tính lại dư nợ, lãi, phí và DPD theo hợp đồng |
| DA-31 | Giao dịch ngoại tệ cần điều chỉnh value date | Dùng tỷ giá/nguồn và lịch thị trường theo điều khoản |
| DA-32 | Kỳ đã đóng nhưng báo cáo đã phát hành | Đánh giá yêu cầu báo cáo điều chỉnh/phiên bản theo quy định |
| DA-33 | Hồ sơ điều chỉnh được tạo | Có transaction ID, journal ID, ngày cũ/mới, lý do và chứng từ |
| DA-34 | Người lập yêu cầu cũng là người phê duyệt trong quy trình maker-checker | Không cho tự phê duyệt |
| DA-35 | Người vận hành đề xuất ngày khác với nội dung đã duyệt | Chặn hoặc yêu cầu duyệt lại; không tự thay ngày |
| DA-36 | Retry cùng mã điều chỉnh sau timeout | Trả trạng thái gốc; không tạo journal điều chỉnh thứ hai |
| DA-37 | Cùng mã điều chỉnh nhưng đổi số tiền/ngày | Báo xung đột; không ghi đè yêu cầu đã lưu |
| DA-38 | Hai giao dịch độc lập cùng số tiền/ngày | Điều chỉnh từng mã riêng; không gộp |
| DA-39 | Retry file batch chứa giao dịch đã post | Bỏ qua dòng đã thành công; giữ kết quả gốc |
| DA-40 | Điều chỉnh giao dịch có clearing | Clearing/nostro khớp trạng thái thực tế và journal liên quan |
| DA-41 | Điều chỉnh giao dịch có suspense | Không giải tỏa suspense khi chưa xác minh người hưởng/bản chất |
| DA-42 | Đối chiếu sổ phụ sau điều chỉnh | Số dư và dòng điều chỉnh khớp mã gốc, ngày và số tiền |
| DA-43 | Đối chiếu GL sau điều chỉnh | Journal cân bằng, đúng tài khoản và đúng kỳ theo phương án |
| DA-44 | Đối chiếu số dư tài khoản kiểm soát với sổ phụ | Khớp cùng sản phẩm, đồng tiền, pháp nhân và thời điểm |
| DA-45 | Báo cáo ngày/kỳ có giao dịch điều chỉnh | Có phiên bản, phân loại và tham chiếu điều chỉnh |
| DA-46 | Điều chỉnh được duyệt nhưng chưa thực hiện | Không hiển thị như đã hoàn tất hoặc đã thay đổi số dư |
| DA-47 | Giao dịch chưa rõ kết quả khi ngày đã khóa | Có hồ sơ tra soát, chủ xử lý, thời hạn và mã gốc |
| DA-48 | Batch điều chỉnh có 100 yêu cầu gồm 10 retry và 5 thiếu chứng từ | 10 retry không tạo journal mới; 5 thiếu chứng từ chờ xử lý |
| DA-49 | Tải cao có nhiều yêu cầu mở lại/điều chỉnh | Không mở rộng phạm vi quyền; p95/p99 và sai lệch được theo dõi |
| DA-50 | Đối soát cuối ngày sau điều chỉnh | Sổ phụ, GL, clearing, suspense, lãi/phí và báo cáo khớp hoặc có ngoại lệ được quản lý |

### Những lỗi nghiệp vụ cần tránh

- Coi ngày nghiệp vụ đã khóa và kỳ kế toán đã đóng là cùng một trạng thái.
- Mở lại toàn bộ ngày chỉ vì một giao dịch đến muộn.
- Ghi lùi posting date vào kỳ đã đóng mà không có thẩm quyền.
- Nhầm back-value với backdate posting.
- Sửa ngày nhưng không tính lại lãi, phí, DPD và số dư theo ngày.
- Ghi Có tiền gửi lần hai khi chỉ cần điều chỉnh value date.
- Ghi Nợ khách hàng lần hai khi settlement đến sau.
- Chạy lại batch làm journal đã post bị ghi trùng.
- Xóa journal gốc thay vì tạo bút toán đảo/điều chỉnh.
- Dùng suspense để che sai lệch mà không có chủ xử lý/thời hạn.
- Giải phóng clearing khi chưa có bằng chứng settlement.
- Gộp hai giao dịch độc lập vì cùng số tiền hoặc ngày giá trị.
- Coi timeout là thất bại và tạo giao dịch thay thế.
- Để người lập tự phê duyệt điều chỉnh trái nguyên tắc phân tách nhiệm vụ.
- Chốt báo cáo điều chỉnh mà không đánh giá báo cáo kỳ đã phát hành.

Điều chỉnh ngày đã khóa chỉ hoàn tất khi ngân hàng chứng minh được căn cứ của ngày gốc và ngày mới, chọn đúng phương án mở lại hay ghi điều chỉnh kỳ hiện tại, được phê duyệt đúng thẩm quyền, ghi bút toán không trùng và đối chiếu lại sổ phụ, GL, clearing, suspense, số dư, lãi/phí/DPD cùng báo cáo. Giao dịch gốc phải còn truy vết; retry cùng yêu cầu không tạo tác động tài chính lần hai, còn hai giao dịch hợp lệ độc lập phải được xử lý riêng.
