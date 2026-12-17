# Ngày hiển thị giao dịch và ngày dùng để tính số dư

Trên chứng từ và sao kê ngân hàng, một giao dịch có thể có nhiều mốc ngày khác nhau. Ngày khách hàng khởi tạo lệnh, ngày ngân hàng tiếp nhận, ngày giao dịch được hạch toán, ngày giá trị dùng để tính lãi và ngày hiển thị trên ứng dụng không nhất thiết trùng nhau. Nếu không phân biệt các mốc này, khách hàng có thể hiểu sai số dư, ngân hàng có thể tính lãi sai kỳ hoặc đối soát nhầm giao dịch giữa hai ngày.

Khi phân tích một giao dịch, cần trả lời được: **giao dịch xảy ra hoặc được yêu cầu khi nào, bút toán được ghi sổ ngày nào, tiền có hiệu lực tài chính từ ngày nào, ngày nào được dùng để tính số dư/lãi và chứng từ đang hiển thị mốc nào**. Mỗi ngày phải gắn với một ý nghĩa nghiệp vụ rõ ràng; không dùng một trường transactionDate chung cho mọi mục đích.

## 1. Các loại ngày thường gặp trên chứng từ và sao kê

| Loại ngày | Ý nghĩa nghiệp vụ | Dùng để làm gì |
|---|---|---|
| Ngày khởi tạo lệnh | Ngày khách hàng hoặc đơn vị khởi tạo yêu cầu | Tra cứu yêu cầu, xác định thời điểm khách hàng ra chỉ thị |
| Ngày tiếp nhận | Ngày ngân hàng nhận được yêu cầu hợp lệ để xử lý | Theo dõi thời gian xử lý, cut-off và SLA |
| Ngày giao dịch | Ngày nghiệp vụ được thực hiện hoặc ngày giao dịch được ghi nhận theo quy tắc sản phẩm/kênh | Hiển thị lịch sử giao dịch và tra cứu chứng từ |
| Ngày hạch toán (posting date) | Ngày bút toán được ghi nhận vào sổ kế toán hoặc sổ phụ tài khoản | Xác định số dư ghi sổ theo ngày và kỳ kế toán |
| Ngày giá trị (value date) | Ngày khoản tiền có hiệu lực tài chính theo quy tắc sản phẩm, thường dùng trong tính lãi hoặc xác định thời điểm hưởng lãi | Tính lãi, xác định hiệu lực tiền gửi/ghi nợ/ghi có theo hợp đồng |
| Ngày hiệu lực | Ngày một điều kiện, mức lãi suất, hạn mức hoặc quyết định bắt đầu áp dụng | Xác định phiên bản điều khoản hoặc quyền có hiệu lực |
| Ngày hiển thị | Ngày được chọn để trình bày giao dịch trên ứng dụng, biên lai hoặc sao kê | Giúp khách hàng đọc lịch sử; phải có nhãn và quy tắc nhất quán |
| Ngày lập/in chứng từ | Ngày chứng từ được phát hành hoặc sao kê được tạo | Xác định thời điểm phát hành bản chứng từ |
| Ngày số dư (balance date) | Ngày mà số dư được chốt hoặc được yêu cầu truy vấn | Xác định số dư đầu ngày, cuối ngày hoặc tại thời điểm cụ thể |

Các thuật ngữ có thể khác nhau giữa ngân hàng và hệ thống. Tài liệu sản phẩm phải quy định trường nào được hiển thị và ý nghĩa của nó. Ngày lập sao kê không phải ngày giao dịch; ngày tiếp nhận lệnh không chứng minh giao dịch đã hoàn tất; ngày giá trị không tự thay thế ngày hạch toán.

## 2. Phân biệt ngày hạch toán và ngày giá trị

Ngày hạch toán cho biết bút toán được ghi nhận vào sổ kế toán. Ngày giá trị cho biết thời điểm hiệu lực tài chính được dùng theo điều khoản, ví dụ để tính lãi hoặc xác định ngày bắt đầu tính tiền gửi. Hai ngày có thể trùng nhau hoặc khác nhau.

| Tiêu chí | Ngày hạch toán | Ngày giá trị |
|---|---|---|
| Trả lời câu hỏi | Bút toán được ghi vào sổ ngày nào? | Khoản tiền được tính có hiệu lực tài chính từ ngày nào? |
| Tác động chính | Làm thay đổi số dư ghi sổ tại ngày hạch toán theo sổ phụ/kế toán | Có thể làm thay đổi cơ sở tính lãi hoặc số dư theo giá trị |
| Căn cứ | Kết quả xử lý và quy tắc ghi sổ của ngân hàng | Hợp đồng, quy tắc thanh toán, lịch giá trị và điều khoản sản phẩm |
| Có thể điều chỉnh? | Có, bằng bút toán điều chỉnh/đảo có tham chiếu | Có thể được xác định lại theo căn cứ, nhưng phải lưu lịch sử và tính lại các khoản liên quan |
| Không được hiểu nhầm | Không phải lúc nào cũng là ngày khách hàng khởi tạo lệnh | Không có nghĩa tiền đã được ghi sổ hoặc khả dụng trước ngày hạch toán |

Ví dụ, khách hàng gửi tiền trước giờ cut-off trong ngày 10, ngân hàng nhận và xác nhận đủ điều kiện trong ngày 10 nhưng xử lý batch ghi sổ vào ngày 11. Nếu điều khoản quy định ngày giá trị là ngày 10, lãi có thể bắt đầu tính từ ngày 10 dù bút toán được ghi sổ ngày 11. Trên sao kê theo ngày hạch toán, dòng ghi Có có thể nằm ở ngày 11; trên bảng tính lãi, khoản tiền được tính từ ngày 10. Ngân hàng cần giải thích hai cách nhìn này và bảo đảm không ghi nhận tiền khả dụng trước khi điều kiện nhận tiền được đáp ứng.

Ngược lại, nếu lệnh được tiếp nhận sau cut-off và có ngày giá trị ngày làm việc tiếp theo, không được dùng ngày khách hàng bấm gửi làm ngày bắt đầu tính lãi hoặc ngày hiệu lực của tiền nếu điều khoản không quy định như vậy.

## 3. Ngày hiển thị trên ứng dụng, biên lai và sao kê

Ngày hiển thị là cách ngân hàng trình bày giao dịch cho người dùng. Một màn hình có thể chọn ngày giao dịch, ngày hạch toán hoặc ngày giá trị làm ngày chính, nhưng phải đặt tên trường chính xác và cho phép tra cứu các mốc còn lại khi cần.

Các quy tắc trình bày nên được xác định:

- Giao dịch đang chờ phải được ghi rõ là đang xử lý/chưa hoàn tất; ngày khởi tạo không được làm khách hàng hiểu rằng tiền đã ghi sổ.
- Giao dịch đã hạch toán cần thể hiện ngày hạch toán và, nếu khác, ngày giá trị.
- Ngày lập chứng từ hoặc ngày tải sao kê phải tách khỏi ngày phát sinh giao dịch.
- Giao dịch có ngày giá trị lùi hoặc ngày hạch toán khác ngày hiển thị phải có thông tin giải thích hoặc trường chi tiết.
- Lịch sử giao dịch phải sắp xếp theo một quy tắc nhất quán, ví dụ ngày hạch toán và thứ tự ghi sổ; nếu sắp xếp theo ngày giao dịch thì phải thể hiện rõ.
- Khi khách hàng lọc theo khoảng ngày, giao diện phải cho biết bộ lọc áp dụng trên ngày giao dịch, ngày hạch toán hay ngày giá trị.

Ví dụ, ứng dụng hiển thị “Ngày giao dịch 10/06” cho lệnh chuyển tiền khách hàng tạo ngày 10/06, nhưng trạng thái vẫn là “Đang xử lý”. Không được hiển thị số tiền như một khoản đã ghi Nợ hoàn tất nếu ngân hàng mới chỉ tiếp nhận lệnh hoặc đang giữ chỗ. Khi giao dịch được ghi sổ ngày 11/06, chi tiết phải thể hiện ngày hạch toán 11/06 và ngày giá trị theo kết quả thanh toán.

Ngày hiển thị không phải dữ liệu gốc để tính số dư. Số dư phải được tính từ bút toán và quy tắc ngày hiệu lực tương ứng. Nếu thay đổi cách trình bày ngày trên ứng dụng, không được làm thay đổi ngày hạch toán, ngày giá trị hoặc kết quả tính lãi.

## 4. Ngày dùng để tính số dư ghi sổ

Số dư ghi sổ tại một thời điểm được xác định từ số dư đầu kỳ và các bút toán đã hạch toán đến thời điểm đó theo sổ kế toán. Với báo cáo theo ngày, cần xác định ngày số dư là ngày hạch toán và mốc chốt ngày nào được dùng.

\[
\text{Số dư ghi sổ cuối ngày }t
= \text{Số dư đầu ngày }t
+ \text{Ghi Có đã hạch toán trong ngày }t
- \text{Ghi Nợ đã hạch toán trong ngày }t
\]

Đây là công thức cho một tài khoản và một đồng tiền. Nếu giao dịch có ngày giá trị khác ngày hạch toán, số dư ghi sổ theo sổ kế toán vẫn phải phản ánh ngày bút toán được ghi nhận; báo cáo số dư theo giá trị hoặc bảng tính lãi có thể có cách trình bày riêng.

Một số điểm cần chốt:

- Số dư đầu ngày lấy từ số dư cuối ngày trước đã chốt, không lấy từ số dư khả dụng hiện tại.
- Bút toán hạch toán sau giờ chốt ngày thuộc ngày kế toán nào phải theo quy tắc cut-off và batch của ngân hàng.
- Bút toán đảo phải tham chiếu giao dịch gốc và được tính vào ngày hạch toán của bút toán đảo; nếu có ngày giá trị điều chỉnh thì lưu riêng.
- Giao dịch đang chờ hoặc khoản giữ chỗ chưa hạch toán không được đưa vào tổng ghi Nợ/Ghi Có của số dư ghi sổ.
- Số dư cuối ngày của sao kê phải khớp số dư đầu ngày cộng các bút toán đã hạch toán trong kỳ.

## 5. Ngày dùng để tính lãi và số dư theo giá trị

Đối với tiền gửi có lãi, ngân hàng phải xác định ngày giá trị và quy tắc số dư tính lãi theo từng sản phẩm. Ngày giá trị có thể khác ngày hạch toán, nhưng việc dùng ngày giá trị phải có căn cứ từ điều khoản và lịch thanh toán.

Ví dụ:

| Sự kiện | Ngày hạch toán | Ngày giá trị | Tác động đến tính lãi |
|---|---|---|---|
| Nộp tiền mặt được nhận và ghi sổ cùng ngày | 10/06 | 10/06 | Gốc tính lãi có thể tăng từ 10/06 theo quy tắc sản phẩm |
| Chuyển tiền đến được ghi sổ ngày làm việc sau, ngày giá trị theo kết quả thanh toán là ngày trước đó | 11/06 | 10/06 | Có thể tính lãi từ 10/06 nếu điều khoản và kết quả thanh toán cho phép |
| Lệnh chuyển tiền đi được ghi Nợ ngày 11/06 nhưng có ngày giá trị 10/06 | 11/06 | 10/06 | Có thể ảnh hưởng số dư tính lãi từ 10/06; phải có căn cứ và cách xử lý phần lãi chênh lệch |
| Giao dịch bị đảo ngày 12/06 | 12/06 | Theo ngày giá trị điều chỉnh được duyệt | Tính lại lãi cho các ngày bị ảnh hưởng theo quy tắc sản phẩm |

Không được tự áp dụng ngày giá trị lùi để tăng hoặc giảm lãi khi chưa có căn cứ. Nếu ngân hàng sửa ngày giá trị sau khi đã tính lãi, phải xác định các kỳ đã chốt, số lãi chênh lệch và bút toán điều chỉnh. Không sửa trực tiếp số dư gốc hoặc ghi đè lịch sử giao dịch.

Với tài khoản thanh toán tính lãi theo số dư cuối ngày, cần làm rõ số dư cuối ngày được xác định theo ngày hạch toán hay ngày giá trị. Nếu sản phẩm dùng ngày giá trị, phải có báo cáo số dư theo giá trị riêng để giải thích chênh lệch với số dư ghi sổ.

## 6. Ví dụ xuyên suốt: lệnh chuyển tiền có ngày hiển thị khác ngày ghi sổ

Giả sử cuối ngày 02/08, tài khoản thanh toán có số dư ghi sổ 20.000.000 đồng và không có khoản giữ chỗ nào. Ngày 03/08, khách hàng tạo lệnh chuyển tiền 5.000.000 đồng trước cut-off. Ngân hàng tiếp nhận lệnh, kiểm tra quyền và số dư, dành giữ chỗ 5.000.000 đồng. Hệ thống thanh toán xác nhận ngày giá trị 03/08, nhưng batch ghi sổ của ngân hàng hoàn tất ngày 04/08.

| Mốc | Ngày | Trạng thái | Số dư ghi sổ | Số dư có thể sử dụng |
|---|---|---|---:|---:|
| Cuối ngày trước lệnh | 02/08 | Đã hạch toán các giao dịch trước đó | 20.000.000 | 20.000.000 |
| Khách hàng tạo lệnh | 03/08 | Đã tiếp nhận, đang xử lý | 20.000.000 | 15.000.000 sau khi giữ chỗ |
| Có xác nhận thanh toán/ngày giá trị | 03/08 | Kết quả thanh toán xác định; chờ batch ghi sổ | 20.000.000 theo sổ hạch toán | 15.000.000 nếu khoản giữ chỗ 5 triệu vẫn còn hiệu lực |
| Batch ghi Nợ | 04/08 | Đã hạch toán | 15.000.000 | 15.000.000 nếu khoản giữ chỗ được giải phóng và không còn hạn chế |

Trong ví dụ này, ngày khách hàng khởi tạo và ngày giao dịch hiển thị có thể là 03/08; ngày hạch toán là 04/08; ngày giá trị là 03/08. Số dư ghi sổ cuối ngày 03/08 vẫn là 20 triệu nếu bút toán chưa hạch toán, trong khi số dư có thể sử dụng đã giảm 5 triệu do giữ chỗ. Nếu sản phẩm tính lãi theo ngày giá trị và căn cứ thanh toán hợp lệ, số dư tính lãi có thể phản ánh khoản ghi Nợ từ 03/08 theo quy tắc đã công bố.

Khi sao kê hiển thị giao dịch, ngân hàng có thể trình bày dòng giao dịch ở ngày hạch toán 04/08 và cung cấp ngày giá trị 03/08 trong chi tiết. Nếu sao kê sắp xếp theo ngày giao dịch 03/08, vẫn phải cho biết bút toán thực tế ghi sổ ngày 04/08. Không được đưa dòng ghi Nợ vào số dư cuối ngày theo sổ kế toán của 03/08 khi bút toán chưa được hạch toán.

### Trường hợp tiền chuyển đến

Giả sử cùng ngày 03/08, khách hàng nhận thông báo một khoản chuyển đến 3.000.000 đồng. Ngân hàng gửi mới chỉ thông báo đã khởi tạo, chưa có xác nhận thanh toán cuối. Khoản tiền không được cộng vào số dư ghi sổ hoặc số dư có thể sử dụng chỉ dựa trên thông báo. Nếu khoản tiền được quyết toán và ghi Có ngày 04/08 với ngày giá trị 04/08, số dư ghi sổ tăng 3 triệu vào ngày 04/08 và lãi bắt đầu theo ngày giá trị 04/08. Nếu kết quả thanh toán xác định ngày giá trị khác, áp dụng theo bằng chứng và điều khoản tương ứng.

## 7. Cut-off, ngày nghỉ và thời điểm xử lý

Cut-off là mốc thời gian ngân hàng dùng để xác định lệnh thuộc chu kỳ xử lý nào. Cut-off có thể khác theo kênh, loại giao dịch, đồng tiền và hệ thống thanh toán. Lệnh sau cut-off có thể được tiếp nhận ngay nhưng xử lý hoặc có ngày giá trị vào ngày làm việc tiếp theo.

| Tình huống | Cách xác định ngày cần thể hiện |
|---|---|
| Lệnh trong giờ cut-off và được xử lý cùng ngày | Ngày tiếp nhận, ngày giao dịch, ngày hạch toán và ngày giá trị có thể cùng ngày nếu quy trình hoàn tất |
| Lệnh sau cut-off | Ngày khởi tạo vẫn là ngày khách hàng gửi; ngày tiếp nhận/xử lý và ngày giá trị theo chu kỳ kế tiếp |
| Ngày nghỉ hoặc ngày lễ | Ngày yêu cầu được giữ nguyên; ngày xử lý, ngày hạch toán và ngày giá trị theo lịch làm việc và điều khoản sản phẩm |
| Giao dịch ngoại tệ | Phải xác định cut-off và lịch ngày làm việc theo đồng tiền/thị trường liên quan; không chỉ dùng lịch ngày làm việc VND |
| Hệ thống gián đoạn qua thời điểm chốt ngày | Lưu thời điểm tiếp nhận thực tế và trạng thái; xác định ngày hạch toán/giá trị sau khi tra soát, không gán ngày dựa trên thời điểm gửi lại |

Thời điểm phải có múi giờ và quy tắc quy đổi thống nhất. Với giao dịch được khởi tạo qua kênh ở múi giờ khác, ngân hàng cần xác định thời gian chuẩn được dùng để áp dụng cut-off và lưu cả thời điểm gốc cùng múi giờ. Không được dùng giờ trên thiết bị khách hàng làm căn cứ duy nhất cho ngày hạch toán.

Nếu một lệnh được tiếp nhận trước cut-off nhưng chỉ hoàn tất sau cut-off do lỗi nội bộ, ngân hàng cần áp dụng quy tắc xử lý lỗi và cam kết dịch vụ; không tự đẩy ngày giá trị bất lợi cho khách hàng nếu điều khoản hoặc quy định yêu cầu bảo toàn ngày nhận lệnh hợp lệ. Mọi điều chỉnh phải có bằng chứng và phê duyệt.

## 8. Ngày giao dịch, ngày hạch toán và ngày giá trị trên sao kê

Sao kê cần cho khách hàng biết ngày nào đang được dùng để trình bày giao dịch và số dư chạy. Tùy sản phẩm, sao kê có thể có các cột:

| Cột sao kê | Nội dung |
|---|---|
| Ngày giao dịch | Ngày giao dịch được ghi nhận theo quy tắc sản phẩm/kênh |
| Ngày hạch toán | Ngày bút toán được ghi vào sổ tài khoản |
| Ngày giá trị | Ngày dùng để xác định hiệu lực tài chính hoặc tính lãi |
| Nội dung | Mô tả nghiệp vụ, bên chuyển/nhận và thông tin được phép hiển thị |
| Mã tham chiếu | Mã giao dịch hoặc chứng từ để tra soát |
| Ghi Nợ | Số tiền làm giảm số dư ghi sổ |
| Ghi Có | Số tiền làm tăng số dư ghi sổ |
| Số dư sau giao dịch | Số dư theo thứ tự hạch toán được xác định cho sao kê |

Nếu sao kê chỉ có một cột ngày, phần chú giải phải nêu rõ cột đó là ngày hạch toán hay ngày giao dịch. Với giao dịch có ngày giá trị khác, cần cung cấp ngày giá trị ở chi tiết giao dịch hoặc chứng từ bổ sung khi khách hàng cần đối chiếu lãi.

Số dư chạy trên sao kê phải dùng một quy tắc nhất quán. Nếu sao kê sắp xếp theo ngày hạch toán, số dư sau mỗi dòng được tính từ số dư trước đó cộng/trừ bút toán theo thứ tự hạch toán. Không trộn dòng theo ngày giao dịch với dòng theo ngày hạch toán rồi tạo số dư chạy không thể tái lập.

Nếu khách hàng yêu cầu sao kê theo ngày giá trị để kiểm tra tiền lãi, đó là một góc nhìn riêng. Sao kê này phải nêu rõ là số dư theo giá trị, giải thích các bút toán được ghi sổ sau nhưng có ngày giá trị trước, và không thay thế sổ phụ kế toán nếu hai báo cáo có mục đích khác nhau.

## 9. Bút toán đến muộn, ghi lùi ngày và điều chỉnh ngày giá trị

Giao dịch đến muộn có thể do đối tác thanh toán gửi kết quả trễ, batch xử lý sau cut-off, ngày nghỉ, lỗi kết nối hoặc tra soát. Khi nhận được giao dịch, ngân hàng cần xác định ngày hạch toán theo quy tắc ghi sổ và ngày giá trị theo căn cứ thanh toán/hợp đồng.

Ví dụ, khoản chuyển đến có ngày giá trị 30/06 nhưng ngân hàng nhận thông tin xác nhận và hạch toán ngày 01/07. Nếu căn cứ thanh toán cho phép ngày giá trị 30/06, ngân hàng ghi bút toán ngày 01/07 với ngày giá trị 30/06, sau đó đánh giá ảnh hưởng đến lãi và báo cáo theo giá trị. Không ghi đè sổ cái tháng 6 hoặc sửa số dư cuối tháng đã chốt nếu quy trình kế toán không cho phép.

Các nguyên tắc:

- Bút toán đến muộn phải có mã giao dịch gốc, thời điểm nhận, ngày hạch toán và ngày giá trị.
- Ghi lùi ngày không đồng nghĩa sửa thời điểm bút toán đã ghi sổ.
- Nếu kỳ kế toán đã khóa, điều chỉnh phải theo quy trình kỳ đã khóa và chính sách kế toán.
- Tính lại lãi nếu ngày giá trị thay đổi và điều khoản yêu cầu; ghi nhận chênh lệch bằng bút toán riêng.
- Thông báo cho khách hàng khi ngày hiển thị hoặc số tiền lãi thay đổi đáng kể theo chính sách.
- Giữ nguyên lịch sử trước/sau điều chỉnh, người phê duyệt và căn cứ.

Không dùng thao tác sửa ngày để che giấu giao dịch xử lý trễ, để làm đẹp báo cáo hoặc để tạo số dư lịch sử không có căn cứ.

## 10. Giao dịch đang chờ và số dư trên chứng từ

Giao dịch đang chờ, khoản giữ chỗ và bút toán đã hạch toán cần được trình bày riêng:

| Trạng thái | Ngày thường cần hiển thị | Số dư ghi sổ | Số dư có thể sử dụng |
|---|---|---|---|
| Lệnh mới tiếp nhận | Ngày khởi tạo/tiếp nhận | Không đổi nếu chưa hạch toán | Chỉ giảm nếu đã tạo giữ chỗ hợp lệ |
| Đang giữ chỗ | Ngày tạo giữ chỗ và mã tham chiếu | Không đổi | Giảm theo khoản giữ chỗ |
| Đã hạch toán | Ngày hạch toán và ngày giá trị nếu khác | Thay đổi theo bút toán | Tính lại sau khi xử lý giữ chỗ |
| Bị từ chối trước hạch toán | Ngày xử lý từ chối | Không đổi | Tăng lại khi giữ chỗ được giải phóng |
| Đã ghi Nợ nhưng chưa có xác nhận cuối | Ngày hạch toán, ngày giá trị và trạng thái tra soát | Đã giảm theo bút toán đã ghi | Tính theo bút toán và các hạn chế còn hiệu lực; không ghi Nợ lần nữa |
| Đảo/hoàn trả | Ngày hạch toán của bút toán đảo/hoàn trả, ngày giá trị nếu được xác định | Thay đổi theo bút toán đảo/hoàn trả | Tính lại sau khi hoàn tất bút toán và giải phóng khoản giữ tương ứng |

Nếu sao kê hiển thị giao dịch đang chờ, cần đặt phần đó ở khu vực riêng hoặc gắn trạng thái rõ ràng. Không cộng giao dịch chờ vào tổng ghi Nợ/Ghi Có đã hạch toán của kỳ. Nếu khách hàng xem số dư khả dụng, có thể trình bày khoản giữ chỗ như một thành phần giải thích số tiền bị hạn chế.

## 11. Phân biệt gửi lại cùng lệnh và hai lệnh hợp lệ

Khi khách hàng gửi lại một lệnh do timeout, ngày hiển thị của lần gửi lại có thể mới hơn ngày khởi tạo lệnh gốc. Điều này không tạo ra một giao dịch mới. Ngân hàng phải dùng mã lệnh gốc để trả trạng thái và giữ nguyên ngày giao dịch, ngày hạch toán, ngày giá trị của giao dịch đã xử lý.

| Trường hợp | Dấu hiệu | Cách xử lý ngày và số dư |
|---|---|---|
| Gửi lại cùng lệnh | Cùng mã lệnh và nội dung; lần gửi lại chỉ để lấy kết quả | Trả dữ liệu giao dịch gốc; không tạo ngày hạch toán mới, không ghi Nợ/Ghi Có lần hai |
| Hai lệnh hợp lệ | Hai mã lệnh khác nhau, khách hàng xác nhận riêng từng lệnh | Mỗi lệnh có ngày giao dịch, ngày hạch toán, ngày giá trị và bút toán riêng theo kết quả xử lý |
| Cùng mã nhưng đổi nội dung | Mã gốc nhưng số tiền, tài khoản hoặc người thụ hưởng thay đổi | Đưa vào ngoại lệ xung đột; không thay ngày hoặc nội dung giao dịch gốc |
| Giao dịch chưa rõ kết quả | Đã gửi lệnh nhưng chưa biết đã hạch toán/thanh toán chưa | Tra cứu theo mã gốc và đối chiếu sổ cái; không tạo lệnh mới để thử lại |

Ví dụ, khách hàng tạo lệnh STMT-301 chuyển 4 triệu đồng ngày 05/07. Ứng dụng timeout và khách hàng gửi lại cùng mã STMT-301 ngày 06/07. Nếu lệnh gốc đã được hạch toán ngày 05/07 hoặc ngày 06/07 theo kết quả thực tế, lần gửi lại phải trả ngày và trạng thái gốc; không ghi thêm 4 triệu đồng vào ngày 06/07. Sau đó khách hàng tạo lệnh STMT-302 chuyển thêm 4 triệu đồng. Đây là lệnh độc lập; nếu đủ số dư, quyền và phê duyệt, ngân hàng ghi Nợ riêng theo ngày hạch toán và ngày giá trị của lệnh mới.

Hai lệnh độc lập có thể cùng số tiền, cùng tài khoản nguồn, cùng tài khoản nhận và cùng ngày. Không được coi chúng là retry chỉ vì dữ liệu giống nhau; phải căn cứ mã chỉ thị, bằng chứng xác nhận và ý chí giao dịch riêng.

## 12. Đối chiếu chứng từ, sao kê và số dư cuối ngày

Sao kê phải có thể tái lập từ các bút toán đã hạch toán. Với một tài khoản và một đồng tiền:

\[
\text{Số dư cuối kỳ}
= \text{Số dư đầu kỳ}
+ \sum \text{Ghi Có đã hạch toán}
- \sum \text{Ghi Nợ đã hạch toán}
\]

Các giao dịch đang chờ, khoản giữ chỗ và phong tỏa không được cộng/trừ vào công thức số dư ghi sổ, nhưng có thể được trình bày riêng để giải thích số dư có thể sử dụng.

Đối chiếu tối thiểu:

1. Số dư đầu kỳ sao kê với số dư cuối kỳ trước đã xác nhận.
2. Từng dòng ghi Nợ/Ghi Có với bút toán và mã giao dịch gốc.
3. Ngày giao dịch, ngày hạch toán, ngày giá trị và quy tắc sắp xếp dòng.
4. Số dư chạy sau từng dòng với phép cộng/trừ theo thứ tự hạch toán.
5. Tổng ghi Nợ, tổng ghi Có và số dư cuối kỳ với sổ phụ và sổ cái.
6. Giao dịch đang chờ, khoản giữ chỗ, phong tỏa và các khoản chưa có kết quả cuối.
7. Các bút toán đến muộn, bút toán đảo, hoàn trả và điều chỉnh ngày giá trị.
8. Múi giờ, cut-off, ngày nghỉ và phiên bản quy tắc ngày áp dụng.

Nếu sao kê và số dư trên ứng dụng khác nhau, trước tiên xác định hai nơi đang dùng mốc thời gian nào: số dư ghi sổ tại thời điểm chốt sao kê, số dư ghi sổ hiện tại hay số dư có thể sử dụng hiện tại. Không kết luận sai lệch chỉ từ việc hai màn hình hiển thị các ngày khác nhau. Tuy nhiên, sau khi cùng phạm vi, cùng thời điểm và cùng loại số dư, kết quả phải khớp hoặc có danh sách ngoại lệ được giải thích.

## 13. Tải cao, độ trễ và tính đúng của ngày/số dư

Trong giờ cao điểm hoặc thời điểm chạy batch cuối ngày, lệnh có thể được tiếp nhận trước nhưng hạch toán sau. Ngân hàng cần theo dõi độ trễ từ tiếp nhận đến xác nhận thanh toán, từ xác nhận đến ghi sổ và từ ghi sổ đến cập nhật sao kê/số dư; theo dõi p95 và p99 theo kênh, loại giao dịch và đồng tiền.

Các yêu cầu nghiệp vụ:

- Một giao dịch chỉ có một bộ ngày giao dịch, ngày hạch toán và ngày giá trị có hiệu lực cho cùng phiên bản kết quả; điều chỉnh phải tạo lịch sử mới.
- Số dư ghi sổ chỉ thay đổi theo bút toán đã hạch toán; số dư khả dụng phản ánh thêm giữ chỗ và hạn chế theo thời điểm kiểm tra.
- Giao dịch gửi lại cùng mã không tạo bút toán hoặc ngày hạch toán mới.
- Hai lệnh độc lập được kiểm tra số dư và hạn mức theo thứ tự xử lý; không cùng sử dụng một phần tiền vượt khả năng chi trả.
- Batch qua cut-off phải áp dụng lịch ngày và múi giờ đã công bố; không tự thay ngày giá trị do hệ thống chậm nếu không có căn cứ.
- Khi chưa rõ kết quả, giữ trạng thái chờ tra soát và đối chiếu mã giao dịch gốc; không ghi Có/Ghi Nợ thủ công hoặc đổi ngày để làm khớp số dư.
- Sao kê phát hành phải dùng một mốc chốt nhất quán; nếu phát hành lại sau điều chỉnh, phải thể hiện phiên bản hoặc ngày lập mới và lưu dấu vết.

Tốc độ cập nhật sao kê không được làm sai số dư. Nếu ứng dụng hiển thị giao dịch theo ngày khởi tạo trước khi có kết quả cuối, phải gắn trạng thái đang xử lý và tách khỏi số dư ghi sổ. Khi batch hoàn tất, cập nhật ngày hạch toán và số dư theo kết quả thật.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| DS-01 | Lệnh được khởi tạo, tiếp nhận và hạch toán cùng ngày | Ngày giao dịch, ngày hạch toán và ngày giá trị được hiển thị theo định nghĩa; số dư thay đổi đúng một lần. |
| DS-02 | Lệnh được khởi tạo trước cut-off nhưng batch ghi sổ ngày kế tiếp | Giữ nguyên ngày khởi tạo/giao dịch theo quy tắc; ngày hạch toán là ngày ghi sổ thực tế; ngày giá trị theo kết quả thanh toán và điều khoản. |
| DS-03 | Lệnh được khởi tạo sau cut-off | Ngày khởi tạo vẫn là ngày khách hàng gửi; ngày xử lý và ngày giá trị theo lịch chu kỳ kế tiếp; không tính lãi sai ngày. |
| DS-04 | Giao dịch có ngày giá trị trước ngày hạch toán | Số dư ghi sổ thay đổi theo ngày hạch toán; tính lãi theo ngày giá trị nếu hợp đồng và bằng chứng cho phép. |
| DS-05 | Khoản tiền đến mới có thông báo khởi tạo, chưa có xác nhận cuối | Không ghi Có hoặc cộng số dư khả dụng chỉ từ thông báo; hiển thị trạng thái chờ. |
| DS-06 | Khoản tiền đến được quyết toán và ghi Có ngày sau | Số dư ghi sổ tăng vào ngày hạch toán; ngày giá trị được lưu riêng và áp dụng đúng cho tính lãi. |
| DS-07 | Ứng dụng hiển thị ngày khởi tạo của lệnh đang xử lý | Có nhãn trạng thái chờ; không thể hiện đó là ngày ghi sổ hoặc giao dịch đã hoàn tất. |
| DS-08 | Sao kê chỉ có một cột ngày | Chú giải nêu rõ đó là ngày hạch toán hay ngày giao dịch; số dư chạy tuân theo cùng quy tắc. |
| DS-09 | Khách hàng lọc sao kê theo khoảng ngày | Hệ thống xác định rõ bộ lọc áp dụng theo ngày nào; không trộn ngày giao dịch và ngày hạch toán. |
| DS-10 | Giao dịch bị đảo sau ngày hạch toán ban đầu | Giữ bút toán gốc; tạo bút toán đảo với ngày hạch toán và ngày giá trị theo căn cứ; tính lại lãi nếu cần. |
| DS-11 | Bút toán đến muộn có ngày giá trị thuộc kỳ trước đã khóa | Không ghi đè lịch sử kỳ đã khóa; xử lý theo quy trình điều chỉnh và lưu tham chiếu. |
| DS-12 | Giao dịch phát sinh vào ngày nghỉ/ngày lễ | Ngày khởi tạo, ngày xử lý, ngày hạch toán và ngày giá trị tuân theo lịch sản phẩm và lịch thanh toán. |
| DS-13 | Giao dịch ngoại tệ qua cut-off | Áp dụng múi giờ, cut-off và lịch ngày làm việc theo đồng tiền liên quan; lưu thời điểm chuẩn. |
| DS-14 | Cùng một mã lệnh chuyển tiền được gửi lại ngày hôm sau | Trả dữ liệu và ngày của lệnh gốc; không tạo bút toán hoặc ngày giao dịch mới. |
| DS-15 | Hai lệnh chuyển tiền độc lập cùng số tiền và cùng tài khoản nguồn | Mỗi lệnh có mã và bộ ngày riêng; nếu đủ điều kiện thì mỗi lệnh ghi Nợ đúng một lần. |
| DS-16 | Cùng mã lệnh nhưng thay đổi số tiền hoặc người thụ hưởng | Từ chối hoặc đưa vào ngoại lệ xung đột; không ghi đè dữ liệu/ngày của lệnh gốc. |
| DS-17 | Giao dịch đang giữ chỗ nhưng chưa hạch toán | Số dư ghi sổ không đổi; số dư có thể sử dụng giảm theo giữ chỗ; sao kê không cộng vào ghi Nợ đã hạch toán. |
| DS-18 | Giao dịch ghi Nợ đã hạch toán nhưng phản hồi thanh toán chưa rõ | Giữ trạng thái tra soát, hiển thị ngày hạch toán đã có; không ghi Nợ hoặc gửi lệnh mới lần hai. |
| DS-19 | Số dư chạy trên sao kê không bằng số dư đầu kỳ cộng/trừ giao dịch | Lập ngoại lệ theo mã bút toán, ngày hạch toán và số tiền; không sửa số dư thủ công. |
| DS-20 | Đối soát phát hiện ngày hiển thị, ngày hạch toán và ngày giá trị không khớp căn cứ | Xác minh từng mốc, lập điều chỉnh có phê duyệt và tham chiếu; phát hành lại chứng từ nếu cần và lưu phiên bản. |

Quản lý ngày trên chứng từ và sao kê đạt yêu cầu khi mỗi mốc ngày có định nghĩa và căn cứ rõ ràng, số dư ghi sổ được tính theo bút toán đã hạch toán, số dư tính lãi dùng đúng ngày giá trị theo sản phẩm, giao dịch đang chờ không bị trình bày như đã hoàn tất, và mọi sai lệch hoặc giao dịch chưa rõ kết quả được đối soát theo mã gốc đến khi có kết luận.
