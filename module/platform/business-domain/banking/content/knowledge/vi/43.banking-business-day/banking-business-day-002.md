# Giờ tiếp nhận lệnh và thời điểm chuyển sang ngày xử lý mới

Ngân hàng vận hành theo ngày nghiệp vụ và lịch xử lý của từng sản phẩm, kênh và tuyến thanh toán. Một lệnh có thể được gửi đến ngân hàng trước giờ cut-off nhưng vẫn chưa đủ điều kiện để được chấp nhận; lệnh đã được chấp nhận có thể được ghi sổ hoặc thanh toán vào thời điểm khác; ngày giá trị có thể tiếp tục khác ngày ghi sổ. Nếu không phân biệt các mốc này, khách hàng có thể bị tính sai hạn mức ngày, phí, lãi tiền gửi, lãi vay hoặc bị ghi nhận một lệnh sang nhầm ngày.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Ngày nghiệp vụ**. Nội dung tập trung vào giờ tiếp nhận lệnh, giờ cut-off, lịch ngày kinh doanh, thời điểm chuyển sang ngày xử lý mới, batch cuối ngày, giao dịch chờ qua đêm và tác động đến số dư, hạn mức, lãi, phí và đối soát. Các mốc giờ trong ví dụ chỉ minh họa cách thiết kế chính sách; giờ thực tế phải căn cứ lịch công bố của ngân hàng, sản phẩm và tuyến thanh toán.

Ngân hàng cần phân biệt tối thiểu thời điểm nhận lệnh, thời điểm lệnh đầy đủ và hợp lệ, thời điểm chấp nhận, thời điểm ghi Nợ/ghi Có, thời điểm settlement và ngày giá trị. Một lệnh bị gửi lại do timeout vẫn là cùng lệnh gốc và không được tiêu thụ hạn mức hoặc ghi Nợ lần hai. Hai lệnh hợp lệ có chỉ thị riêng phải được tính riêng, kể cả khi cùng được nhận gần thời điểm cut-off hoặc cùng xử lý sau khi sang ngày mới.

## 1. Ngày nghiệp vụ là gì?

Ngày nghiệp vụ là ngày ngân hàng dùng để phân loại và xử lý các sự kiện nghiệp vụ theo lịch vận hành đã công bố. Ngày nghiệp vụ có thể trùng ngày lịch nhưng không nhất thiết đổi đúng lúc 00:00. Một số sản phẩm có cut-off riêng, một số lệnh được xử lý theo ngày kinh doanh tiếp theo, và một số giao dịch được ghi nhận ngay nhưng settlement theo lịch của hệ thống thanh toán.

Ví dụ ngân hàng quy định ngày nghiệp vụ D kết thúc lúc 17:00. Lệnh được chấp nhận trước cut-off có thể thuộc ngày D dù hệ thống hoàn tất một số bước xử lý sau 17:00. Lệnh được tiếp nhận sau cut-off có thể được xếp sang ngày nghiệp vụ kế tiếp D+1. Quy tắc cụ thể phải nói rõ mốc nào quyết định ngày nghiệp vụ: thời điểm nhận đủ lệnh, thời điểm chấp nhận, thời điểm ghi Nợ hay thời điểm khác.

### Ngày lịch, ngày kinh doanh và ngày giá trị

| Khái niệm | Ý nghĩa | Dùng để xác định |
|---|---|---|
| Ngày lịch | Ngày theo lịch dân sự | Ngày tháng hiển thị và dấu thời gian |
| Ngày kinh doanh/ngày nghiệp vụ | Ngày xử lý theo lịch ngân hàng và sản phẩm | Cut-off, batch, hạn mức ngày, xử lý lệnh |
| Ngày ghi sổ (posting date) | Ngày bút toán được ghi nhận trên sổ cái | Số dư sổ cái và báo cáo kế toán |
| Ngày giá trị (value date) | Ngày bắt đầu/kết thúc hiệu lực tài chính theo sản phẩm | Tính lãi, thời hạn tiền gửi/vay và nghĩa vụ thanh toán |
| Ngày settlement | Ngày nghĩa vụ thanh toán giữa các bên được quyết toán | Đối chiếu tiền thanh toán/clearing |
| Ngày tạo lệnh | Ngày khách hàng khởi tạo yêu cầu | Tra cứu lịch sử và xác định thời điểm gửi |

Một giao dịch có thể có ngày tạo lệnh D, ngày được chấp nhận D, ngày ghi sổ D+1 và ngày giá trị D. Điều này chỉ hợp lệ nếu quy tắc sản phẩm và quy trình kế toán cho phép; không được suy ra ngày giá trị từ ngày tạo lệnh.

## 2. Các mốc thời gian của một lệnh ngân hàng

Một lệnh có thể trải qua nhiều mốc. Cần lưu riêng từng mốc thay vì chỉ có một trường “transaction date”.

| Mốc | Ý nghĩa | Tác động nghiệp vụ |
|---|---|---|
| Created time | Khách hàng bắt đầu tạo lệnh | Ghi nhận lịch sử khởi tạo |
| Received time | Ngân hàng/kênh nhận được yêu cầu | Xác định lệnh đã đến kênh chưa |
| Complete time | Đã nhận đủ dữ liệu bắt buộc | Có thể bắt đầu kiểm tra điều kiện |
| Validated time | Đã kiểm tra dữ liệu, tài khoản và điều kiện cơ bản | Lệnh có thể chuyển sang xác thực/phê duyệt |
| Authorized time | Khách hàng/người ký đã xác thực và phê duyệt hợp lệ | Có căn cứ chấp nhận theo quyền |
| Accepted time | Ngân hàng chính thức nhận trách nhiệm xử lý lệnh theo quy tắc sản phẩm | Có thể giữ chỗ, tính hạn mức hoặc ghi nhận ngày nghiệp vụ |
| Hold time | Tiền/hạn mức được giữ chỗ | Giảm số dư khả dụng/hạn mức còn lại |
| Posting time | Bút toán được ghi vào sổ | Thay đổi số dư sổ cái |
| Sent time | Lệnh được gửi sang hệ thống thanh toán/ngân hàng nhận | Lệnh đã rời một bước kiểm soát của ngân hàng chuyển |
| Settlement time | Nghĩa vụ thanh toán được quyết toán | Đối chiếu clearing/settlement |
| Credit time | Tài khoản nhận được ghi Có | Người thụ hưởng có tiền theo trạng thái ghi nhận |
| Value date | Ngày hiệu lực tài chính được áp dụng | Tính lãi và ngày nghĩa vụ theo sản phẩm |
| Final status time | Trạng thái cuối được xác nhận | Đóng xử lý hoặc chuyển tra soát |

### Không đồng nhất received với accepted

Lệnh được nhận lúc 16:59 chưa chắc được chấp nhận lúc 16:59. Nếu thiếu chữ ký, sai thông tin người thụ hưởng, không đủ số dư hoặc chưa hoàn tất xác thực, lệnh vẫn chưa đáp ứng điều kiện chấp nhận. Ngược lại, một lệnh đã được chấp nhận trước cut-off có thể được xử lý theo lịch D dù phản hồi settlement đến sau đó, nếu chính sách của tuyến cho phép.

Chính sách phải định nghĩa “đã nhận trước cut-off” có nghĩa là:

- Đã đến cổng tiếp nhận của ngân hàng;
- Đã nhận đủ dữ liệu và chứng từ;
- Đã được xác thực và phê duyệt;
- Hay đã được ngân hàng chấp nhận xử lý.

Không dùng một cách hiểu cho mọi kênh và sản phẩm nếu quy trình thực tế khác nhau.

## 3. Giờ cut-off và ý nghĩa của cut-off

Cut-off là mốc thời gian cuối cùng để một loại lệnh đủ điều kiện được xử lý trong ngày nghiệp vụ hiện tại theo chính sách cụ thể. Cut-off có thể khác nhau theo:

- Kênh tiếp nhận: quầy, Mobile Banking, Internet Banking, API/Host-to-Host, ATM/POS.
- Loại giao dịch: chuyển nội bộ, liên ngân hàng, chuyển nhanh, chuyển thường, thanh toán hóa đơn, chuyển quốc tế.
- Đồng tiền và tuyến thanh toán.
- Ngày kinh doanh, ngày nghỉ và lịch ngân hàng đại lý.
- Loại khách hàng và thỏa thuận dịch vụ.
- Hình thức lệnh: lệnh đơn, file lô, lệnh định kỳ hoặc lệnh có phê duyệt nhiều cấp.

Cut-off không phải lúc nào cũng là thời điểm hệ thống ngừng nhận yêu cầu. Ngân hàng có thể tiếp tục nhận lệnh sau cut-off nhưng phân loại sang ngày nghiệp vụ tiếp theo; một số tuyến có thể đóng tiếp nhận hoàn toàn trong một khoảng thời gian.

### Cut-off phải có quy tắc biên

Chính sách cần xác định:

- Mốc giờ có tính bao gồm hay không. Ví dụ “đến 17:00:00” bao gồm thời điểm đúng 17:00:00 hay chỉ trước 17:00:00.
- Độ chính xác của dấu thời gian: giây, mili giây hay thời điểm máy chủ nhận.
- Mốc thời gian nào là căn cứ: nhận đủ lệnh, hoàn tất xác thực, phê duyệt cuối hay accepted time.
- Lệnh đến sát cut-off nhưng đang chờ kiểm tra được xếp ngày nào.
- Lệnh thiếu chứng từ và được bổ sung sau cut-off được tính theo lần nhận đầu hay lần hoàn tất đủ hồ sơ.
- File lô đến trước cut-off nhưng có dòng lỗi được xử lý toàn bộ hay từng dòng.
- Nếu hệ thống ngân hàng gián đoạn, có cơ chế gia hạn cut-off hay không và ai có quyền công bố.

## 4. Lịch ngày kinh doanh và ngày nghỉ

Lịch ngày kinh doanh không chỉ dựa vào thứ Bảy, Chủ nhật. Ngân hàng cần xem xét lịch nghỉ của ngân hàng, hệ thống thanh toán, đồng tiền, ngân hàng đại lý và quốc gia liên quan.

### Các loại lịch cần quản lý

| Lịch | Ví dụ | Ảnh hưởng |
|---|---|---|
| Lịch ngân hàng trong nước | Ngày làm việc, ngày nghỉ lễ tại Việt Nam | Quầy, batch và ngày xử lý |
| Lịch hệ thống thanh toán | Ngày hệ thống liên ngân hàng hoạt động | Ngày gửi/settlement lệnh liên ngân hàng |
| Lịch ngoại tệ | Ngày làm việc của đồng tiền liên quan | Ngày giá trị và chuyển đổi ngoại tệ |
| Lịch ngân hàng đại lý | Ngày nghỉ của ngân hàng trung gian/nhận | Thời gian chuyển tiền quốc tế |
| Lịch chi nhánh | Giờ hoạt động riêng của chi nhánh/quầy | Tiếp nhận tiền mặt và chứng từ |
| Lịch sản phẩm | Ngày chốt lãi, ngày đáo hạn, ngày trả nợ | Tính lãi và nghĩa vụ hợp đồng |

Nếu một lệnh chuyển USD được tạo vào ngày ngân hàng trong nước hoạt động nhưng ngân hàng đại lý tại thị trường liên quan nghỉ lễ, ngày settlement hoặc value date có thể lùi theo lịch áp dụng. Không tự động coi ngày làm việc của ngân hàng gửi là ngày làm việc của mọi bên.

### Ngày nghỉ và ngày đến hạn

Với tiền gửi, khoản vay và lịch trả nợ, hợp đồng có thể quy định ngày đến hạn rơi vào ngày nghỉ thì xử lý vào ngày làm việc trước hoặc sau. Cần xác định:

- Ngày đến hạn hợp đồng gốc.
- Ngày thanh toán thực tế.
- Ngày giá trị áp dụng.
- Lãi có tiếp tục phát sinh trong ngày nghỉ hay không.
- Phí chậm trả có áp dụng nếu khách hàng thanh toán vào ngày làm việc kế tiếp theo điều khoản hợp đồng không.

Không tự áp dụng quy tắc “ngày làm việc tiếp theo” cho mọi sản phẩm. Quy tắc phải căn cứ hợp đồng và chính sách sản phẩm.

## 5. Cut-off theo kênh tiếp nhận

Các kênh có cách tiếp nhận và kiểm soát khác nhau. Bảng dưới đây nêu các điểm cần xác định, không phải giờ cut-off chung của thị trường.

| Kênh | Điểm cần xác định | Trường hợp sau cut-off |
|---|---|---|
| Quầy giao dịch | Giờ đóng quầy, thời gian kiểm đếm/chứng từ, giờ nhận lệnh cuối | Có thể chuyển sang ngày kế tiếp hoặc từ chối tiếp nhận |
| Mobile Banking | Giờ nhận lệnh, giờ chấp nhận, trạng thái tuyến thanh toán | Có thể nhận yêu cầu nhưng xếp xử lý ngày kế tiếp |
| Internet Banking | Thời điểm người ký cuối hoàn tất phê duyệt | Lệnh chờ chữ ký cuối có thể sang ngày mới |
| API/Host-to-Host | Giờ nhận file, kiểm tra file, thời hạn phê duyệt lô | File đến sau cut-off được xếp lịch tiếp theo |
| ATM | Giờ giao dịch và thời điểm hệ thống ghi nhận | Có thể phụ thuộc hệ thống thẻ và ngày hạch toán |
| POS/QR | Thời điểm cấp phép và thời điểm clearing | Giao dịch có thể cấp phép D nhưng clearing D+1 |
| Contact Center | Thời điểm nhận yêu cầu và hoàn tất xác minh | Yêu cầu có thể chỉ là tiếp nhận hỗ trợ, chưa phải lệnh hợp lệ |
| Quầy doanh nghiệp | Giờ nhận file/chứng từ và ma trận ký | Lệnh chưa đủ chữ ký không được xem là accepted |

### Ví dụ cut-off minh họa

Giả sử cut-off chuyển khoản thường là 17:00 giờ Việt Nam:

- Lệnh đầy đủ và được chấp nhận lúc 16:55 ngày D: đủ điều kiện xử lý theo ngày D.
- Lệnh nhận lúc 16:59 nhưng thiếu chữ ký cuối, đến 17:03 mới được ký: nếu accepted time là mốc quyết định thì lệnh thuộc D+1.
- Lệnh mới được tạo lúc 17:05: được tiếp nhận và xếp ngày D+1 nếu kênh còn mở nhận lệnh.

Đây là ví dụ chính sách; không phải quy tắc mặc định cho mọi ngân hàng.

## 6. Cut-off theo loại giao dịch và tuyến thanh toán

Một ngân hàng có thể có nhiều cut-off trong cùng một ngày.

| Loại giao dịch | Mốc nghiệp vụ cần xác định | Tác động nếu qua cut-off |
|---|---|---|
| Chuyển khoản nội bộ | Mốc ghi Nợ/ghi Có trong cùng ngân hàng | Có thể vẫn xử lý gần thời gian thực nếu dịch vụ hoạt động |
| Chuyển liên ngân hàng nhanh | Giờ tiếp nhận và trạng thái hoạt động của tuyến nhanh | Có thể từ chối tạm thời hoặc chuyển tuyến/đợi lịch theo quy định |
| Chuyển liên ngân hàng thường | Giờ đóng phiên/đợt thanh toán | Xử lý trong phiên/ngày tiếp theo |
| Thanh toán hóa đơn | Cut-off của ngân hàng và đơn vị thu | Có thể ghi nhận ngày nhận lệnh khác ngày đơn vị thu nhận tiền |
| Chuyển quốc tế | Cut-off ngoại tệ, ngân hàng đại lý và lịch quốc gia | Value date/settlement có thể lùi |
| Nộp/rút tiền mặt | Giờ quầy, giờ kiểm đếm và ngày hạch toán | Có thể chuyển sang ngày kinh doanh tiếp theo |
| Giao dịch thẻ | Thời điểm cấp phép, clearing và settlement | Ngày giao dịch và ngày ghi sổ có thể khác |
| Lệnh định kỳ | Ngày chạy lệnh, ngày nghỉ và điều kiện tài khoản | Chạy vào ngày kế tiếp theo quy tắc lịch |

Không hứa rằng một lệnh “chuyển nhanh” sẽ được hoàn tất trong ngày nếu tuyến thanh toán đang gián đoạn hoặc có trạng thái rà soát. Cần phân biệt tốc độ xử lý dự kiến với kết quả settlement thực tế.

## 7. Múi giờ và dấu thời gian

Ngân hàng có thể phục vụ khách hàng, chi nhánh, ngân hàng đại lý và hệ thống thanh toán ở nhiều múi giờ. Mỗi mốc cần có thời điểm rõ ràng và múi giờ hoặc offset tương ứng.

### Quy tắc lưu và hiển thị

- Dấu thời gian sự kiện phải được lưu theo một chuẩn thống nhất và có thể quy đổi về giờ địa phương của lịch nghiệp vụ.
- Mỗi sản phẩm/kênh phải chỉ rõ múi giờ dùng để áp cut-off.
- Không dùng giờ thiết bị khách hàng làm căn cứ duy nhất nếu có thời điểm máy chủ tiếp nhận.
- Giao dịch quốc tế cần lưu thời gian theo ngân hàng gửi, ngân hàng nhận hoặc tuyến nếu các bên dùng múi giờ khác nhau.
- Báo cáo và sao kê phải thể hiện ngày nghiệp vụ/ngày giá trị phù hợp, tránh hiển thị một ngày gây hiểu nhầm.

### Ví dụ

Khách hàng tại Việt Nam gửi lệnh lúc 16:50 giờ Việt Nam. Tuyến thanh toán ngoại tệ áp cut-off theo giờ của trung tâm xử lý tại một quốc gia khác. Ngân hàng phải quy đổi thời điểm theo lịch tuyến đã cấu hình để xác định lệnh có vào phiên hiện tại hay không.

Không lấy 16:50 giờ Việt Nam so trực tiếp với cut-off 16:00 giờ của thị trường khác. Cần quy đổi cùng thời điểm và kiểm tra ngày nghỉ của đồng tiền/tuyến.

## 8. Quy tắc xác định ngày nghiệp vụ của lệnh

Ngân hàng phải xác định sự kiện nào là mốc quyết định ngày nghiệp vụ. Có thể có các cách sau:

| Cách xác định | Mốc quyết định | Phù hợp khi |
|---|---|---|
| Theo thời điểm nhận đủ lệnh | Lệnh đã có đủ trường/chứng từ bắt buộc | Sản phẩm quy định nhận đủ hồ sơ là mốc |
| Theo thời điểm chấp nhận | Ngân hàng xác nhận lệnh hợp lệ và nhận xử lý | Cần kiểm tra điều kiện và quyền trước khi ghi nhận ngày |
| Theo thời điểm ghi sổ | Bút toán thực sự được ghi vào sổ cái | Sản phẩm xác định ngày kế toán theo posting |
| Theo phiên thanh toán | Lệnh được đưa vào phiên/đợt settlement | Tuyến có các phiên thanh toán riêng |
| Theo ngày giá trị | Hiệu lực tài chính theo sản phẩm | Tính lãi/nghĩa vụ phụ thuộc value date |

Một giao dịch có thể dùng nhiều mốc cho các mục đích khác nhau. Ví dụ accepted time xác định hạn mức ngày; posting date xác định sổ cái; value date xác định lãi. Không ép mọi mục đích dùng một trường ngày.

### Lệnh chưa hoàn tất trước cut-off

Nếu khách hàng khởi tạo trước cut-off nhưng đến sau cut-off mới hoàn tất xác thực hoặc phê duyệt, cần áp dụng đúng quy tắc đã công bố. Nếu mốc là accepted time, lệnh chỉ được xếp ngày D+1 khi được chấp nhận sau cut-off. Nếu mốc là received time, ngân hàng phải nêu rõ lệnh nào được xem là nhận đủ và hợp lệ tại thời điểm đó.

## 9. Chuyển sang ngày xử lý mới và quy trình cuối ngày

Chuyển ngày nghiệp vụ là một chuỗi hoạt động, không chỉ là thay đổi ngày trên màn hình. Ngân hàng cần đóng các nghiệp vụ thuộc ngày cũ, xác định các giao dịch chưa hoàn tất và mở ngày mới theo lịch.

### Các bước nghiệp vụ cuối ngày

1. Xác định thời điểm cut-off cho từng sản phẩm/kênh/tuyến.
2. Tiếp nhận hoặc phân loại lệnh đến sát cut-off theo quy tắc.
3. Hoàn tất các kiểm tra và phê duyệt còn đủ thời gian xử lý.
4. Chuyển lệnh hợp lệ vào phiên thanh toán hoặc batch tương ứng.
5. Xác định lệnh chờ, timeout, return và giao dịch đang tra soát.
6. Đối chiếu số dư, hold, hạn mức và journal của các lệnh đã ghi nhận.
7. Chốt các số dư và báo cáo cần thiết cho ngày D.
8. Tính lãi/phí hoặc các khoản dồn tích theo lịch sản phẩm.
9. Chạy các batch cuối ngày và ghi nhận kết quả.
10. Xử lý ngoại lệ hoặc chuyển trạng thái chờ sang ngày D+1 theo quy tắc.
11. Chuyển ngày nghiệp vụ và khởi tạo hạn mức/chu kỳ mới.
12. Mở lại các kênh/phiên theo lịch ngày mới.

Không được đóng ngày khi còn giao dịch chưa rõ kết quả mà không có danh sách theo dõi, số tiền đang giữ và người chịu trách nhiệm. Giao dịch chưa hoàn tất có thể được mang sang ngày mới ở trạng thái pending, nhưng không được âm thầm biến thành giao dịch mới.

### Cut-off không nhất thiết đóng mọi kênh

Quầy có thể đóng tiếp nhận trong khi Mobile Banking vẫn nhận lệnh. Một số kênh có thể tiếp tục nhận yêu cầu nhưng hẹn ngày xử lý tiếp theo. Vì vậy, ngày nghiệp vụ phải gắn với từng sản phẩm và tuyến, không chỉ có một cờ “bank closed”.

## 10. Giao dịch đang chờ qua ngày mới

Các giao dịch có thể ở trạng thái chờ tại thời điểm đóng ngày:

- Đã nhận nhưng chưa đủ chứng từ.
- Chờ khách hàng xác thực.
- Chờ người duyệt cuối.
- Đã giữ chỗ nhưng chưa ghi Nợ.
- Đã ghi Nợ nhưng chưa gửi đi.
- Đã gửi đi nhưng chưa có phản hồi.
- Chờ settlement hoặc ghi Có tại ngân hàng nhận.
- Đang rà soát gian lận.
- Đang tra soát/recall/return.

Mỗi trạng thái cần xác định cách xử lý khi chuyển ngày:

| Trạng thái lúc đóng ngày | Xử lý sang ngày mới |
|---|---|
| Chưa đủ dữ liệu/chưa được chấp nhận | Giữ yêu cầu hoặc hết hạn theo chính sách; không tự tạo ngày giá trị |
| Chờ chữ ký/phê duyệt | Tiếp tục chờ nếu lệnh còn hiệu lực; kiểm tra lại quyền và thời hạn |
| Đã giữ chỗ, chưa ghi Nợ | Giữ hoặc giải phóng theo thời hạn hold và chính sách sản phẩm |
| Đã ghi Nợ, chưa gửi | Tiếp tục gửi hoặc hủy/đảo theo trạng thái và quyết định |
| Đã gửi, chưa rõ kết quả | Giữ mã lệnh, tra cứu trạng thái; không gửi lệnh mới |
| Chờ settlement | Theo dõi đến khi có kết quả; ngày settlement có thể là D+1 |
| Đang rà soát | Giữ hồ sơ, SLA, hold và người xử lý; không tự giải phóng khi qua ngày |
| Đã return một phần | Ghi nhận phần đã nhận; tiếp tục tra soát phần còn lại |

### Hold qua ngày

Nếu lệnh 50 triệu được giữ chỗ ngày D nhưng chưa ghi Nợ khi đóng ngày, ngân hàng phải quy định:

- Hold có còn hiệu lực trong ngày D+1 không?
- Hạn mức ngày D+1 có bị giữ tiếp hay chỉ hạn mức ngày D đã dùng?
- Lệnh có phải xác thực/phê duyệt lại không?
- Khi hold hết hạn, ai được giải phóng và thông báo ra sao?
- Nếu lệnh được ghi Nợ D+1, posting date và value date là ngày nào?

Không reset hold chỉ vì hạn mức ngày đã reset. Số dư khả dụng phải tiếp tục phản ánh khoản tiền đang bị giữ nếu lệnh vẫn có hiệu lực.

## 11. Ảnh hưởng đến số dư và hạn mức qua ngày

Ngày chuyển mới thường làm mới bucket hạn mức ngày, nhưng không có nghĩa các hold hoặc nghĩa vụ tài chính cũ biến mất.

### Ví dụ

Tài khoản có số dư sổ cái 200 triệu. Ngày D đã sử dụng hạn mức 80 triệu và đang giữ chỗ 30 triệu cho lệnh chờ. Khi sang ngày D+1:

- Số dư sổ cái vẫn là 200 triệu nếu chưa ghi Nợ.
- Số dư khả dụng còn 170 triệu nếu hold 30 triệu vẫn hiệu lực.
- Hạn mức ngày D+1 có thể được cấp lại theo chính sách.
- Hold 30 triệu vẫn được theo dõi gắn với lệnh gốc; không được tính là lệnh mới.

Nếu lệnh ghi Nợ 30 triệu trong ngày D+1, số dư sổ cái giảm còn 170 triệu. Hạn mức D+1 được tiêu thụ theo quy tắc đã công bố; không ghi nhận lệnh đó hai lần chỉ vì hold đã bắt đầu từ ngày D.

### Công thức số dư khả dụng

\[
\text{Số dư khả dụng}
=\text{Số dư sổ cái}
-\text{Hold còn hiệu lực}
-\text{Phong tỏa hợp lệ}
\]

Hạn mức còn lại được tính riêng:

\[
\text{Hạn mức còn lại}
=\text{Hạn mức hiệu lực trong chu kỳ}
-\text{Đã sử dụng}
-\text{Đang giữ chỗ thuộc chu kỳ}
\]

Nếu hold được mang qua ngày mới, cần quy định bucket hạn mức nào tiếp tục giữ và bucket nào được reset. Không tự động chuyển phần đã sử dụng của ngày D sang D+1 nếu sản phẩm định nghĩa hạn mức theo ngày lịch; cũng không xóa hold của giao dịch chưa rõ kết quả.

## 12. Ảnh hưởng đến lãi tiền gửi và ngày đáo hạn

Đối với tiền gửi, ngày nhận tiền, ngày bắt đầu tính lãi, ngày giá trị và ngày đáo hạn phải tuân theo điều khoản sản phẩm.

### Các mốc cần phân biệt

- Ngày khách hàng yêu cầu mở tiền gửi.
- Ngày ngân hàng nhận đủ tiền và hồ sơ.
- Ngày tiền thực sự được ghi Nợ/ghi Có hoặc chuyển từ tài khoản nguồn.
- Ngày bắt đầu tính lãi theo hợp đồng.
- Ngày đáo hạn và quy tắc xử lý khi rơi vào ngày nghỉ.
- Ngày tái tục hoặc ngày tất toán thực tế.

### Ví dụ tiền gửi có kỳ hạn

Khách hàng yêu cầu mở khoản tiền gửi 100 triệu lúc 16:58 ngày D. Cut-off nhận tiền gửi của sản phẩm là 17:00. Lệnh chuyển tiền từ tài khoản thanh toán được chấp nhận và tiền được ghi nhận đủ điều kiện trong ngày D:

- Nếu điều khoản quy định ngày bắt đầu tính lãi là ngày ngân hàng nhận đủ tiền, ngày bắt đầu có thể là D.
- Nếu tiền chỉ đến sau cut-off hoặc chưa đủ điều kiện ghi nhận, ngày bắt đầu có thể là D+1 theo hợp đồng.
- Ngày tạo yêu cầu 16:58 tự nó không chứng minh tiền gửi đã bắt đầu sinh lãi.

Không hồi tố ngày bắt đầu tính lãi nếu chưa có căn cứ sản phẩm và trạng thái tiền.

### Đáo hạn rơi vào ngày nghỉ

Giả sử khoản tiền gửi đáo hạn ngày Chủ nhật. Hợp đồng có thể quy định:

- Tự động tái tục theo ngày đáo hạn gốc;
- Tất toán/chi trả vào ngày làm việc kế tiếp;
- Tính lãi thêm đến ngày thanh toán thực tế;
- Hoặc quy tắc khác được công bố.

Phải xác định rõ tiền gốc và lãi được ghi Có ngày nào, kỳ mới bắt đầu từ ngày nào và có phát sinh lãi trong thời gian chờ hay không.

## 13. Ảnh hưởng đến khoản vay, ngày đến hạn và lãi quá hạn

Với khoản vay, ngày đến hạn trả nợ, ngày ngân hàng nhận tiền và ngày ghi nhận thu nợ có thể khác nhau.

### Các mốc cần theo dõi

- Ngày đến hạn theo lịch trả nợ.
- Cut-off thu nợ tự động hoặc thu nợ tại quầy.
- Thời điểm tài khoản nguồn có đủ tiền.
- Thời điểm lệnh thu nợ được chấp nhận.
- Thời điểm ghi nhận gốc/lãi/phí đã thu.
- Ngày giá trị của khoản thu.
- Thời điểm bắt đầu tính lãi quá hạn hoặc phí chậm trả theo hợp đồng.

### Ví dụ

Khoản vay đến hạn trả 20 triệu vào ngày D. Khách hàng nộp tiền lúc 16:55, nhưng cut-off thu nợ tự động là 16:30:

- Nếu ngân hàng vẫn nhận tiền và hợp đồng xác định ngày thanh toán theo ngày tiền được ghi Có vào tài khoản thu nợ, cần ghi nhận theo mốc đó.
- Nếu tiền chỉ được chuyển sang tài khoản thu nợ D+1, nghĩa vụ có thể được xem là thanh toán D+1 theo điều khoản áp dụng.
- Không kết luận khách hàng trả đúng hạn chỉ dựa vào thời điểm khởi tạo lệnh.

Quy tắc tính lãi quá hạn, ngày ân hạn và xử lý ngày nghỉ phải theo hợp đồng và quy định áp dụng. Không tự cộng phí chậm trả chỉ vì batch thu nợ chạy sau giờ cut-off nếu khách hàng đã đáp ứng điều kiện thanh toán theo hợp đồng.

### Phân bổ tiền thu nợ

Nếu khoản tiền đến ngày D+1, hệ thống cần xác định thứ tự phân bổ gốc, lãi trong hạn, lãi quá hạn và phí theo hợp đồng/chính sách. Mỗi phần phải có ngày giá trị và bút toán phù hợp; không ghi nhận toàn bộ tiền vào gốc khi còn nghĩa vụ lãi/phí đến hạn.

## 14. Lãi, phí và các dịch vụ định kỳ tại thời điểm chuyển ngày

Một số khoản được tính theo ngày, một số khoản được tính theo giao dịch hoặc theo kỳ.

| Nghiệp vụ | Mốc thời gian quan trọng | Rủi ro nếu sai ngày |
|---|---|---|
| Lãi tiền gửi | Ngày giá trị, ngày bắt đầu/kết thúc kỳ | Thiếu/thừa ngày tính lãi |
| Lãi vay | Ngày dư nợ có hiệu lực và ngày thu nợ | Tính sai số ngày hoặc lãi quá hạn |
| Phí chuyển tiền | Ngày chấp nhận/ghi nhận giao dịch theo biểu phí | Thu sai mức phí hoặc sai ngày |
| Phí duy trì tài khoản | Ngày chốt phí theo kỳ | Thu trùng hoặc bỏ sót |
| Lệnh định kỳ | Ngày chạy lệnh, ngày nghỉ và cut-off | Chạy sớm/muộn hoặc trùng lệnh |
| Thanh toán hóa đơn | Cut-off ngân hàng và đơn vị thu | Ghi nhận sai ngày thanh toán |
| Thu nợ tự động | Ngày đến hạn và giờ chạy batch | Ghi nhận sai trạng thái trả nợ |
| Thẻ | Ngày giao dịch, clearing và posting | Sao kê/chu kỳ thẻ sai |

Phí được tính theo ngày hay theo giao dịch phải được quy định trong sản phẩm. Không thu lại phí chỉ vì giao dịch được xử lý lại sau khi chuyển ngày nếu đó là cùng một lệnh gốc.

## 15. Lệnh định kỳ và lệnh thanh toán theo lịch

Lệnh định kỳ cần có quy tắc khi ngày chạy rơi vào ngày nghỉ hoặc sau cut-off.

Các lựa chọn thường gặp:

- Chạy vào ngày lịch đã định, kể cả ngày nghỉ nếu kênh hỗ trợ.
- Chạy vào ngày kinh doanh trước ngày định.
- Chạy vào ngày kinh doanh tiếp theo.
- Chạy theo lịch riêng của đơn vị thu hoặc hợp đồng.

Phải nêu rõ:

- Ngày dự kiến và ngày thực tế chạy.
- Thời điểm kiểm tra số dư/hạn mức.
- Nếu thiếu tiền thì thử lại khi nào và tối đa bao nhiêu lần theo chính sách.
- Nếu khách hàng sửa/hủy lệnh sát cut-off thì có hiệu lực từ lần chạy nào.
- Lệnh đã chạy nhưng timeout có được tạo lại không.
- Hai kỳ thanh toán khác nhau có phải hai lệnh độc lập không.

### Ví dụ

Lệnh định kỳ thanh toán 5 triệu mỗi ngày 30. Ngày 30 rơi vào Chủ nhật và chính sách chọn ngày làm việc kế tiếp. Ngân hàng chạy lệnh vào thứ Hai, ngày nghiệp vụ kế tiếp. Lệnh phải mang tham chiếu kỳ thanh toán của ngày 30 để đối chiếu, nhưng ngày ghi sổ và ngày giá trị theo quy tắc sản phẩm.

## 16. File thanh toán hàng loạt của doanh nghiệp

Với file payroll hoặc thanh toán nhà cung cấp, cần phân biệt giờ nhận file với giờ file được xác thực, duyệt và chấp nhận.

### Các mốc của file lô

- File được tải lên/nhận bởi ngân hàng.
- Kiểm tra cấu trúc, chữ ký số và quyền người gửi.
- Kiểm tra từng dòng: tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền.
- Kiểm tra tổng lô, hạn mức và số dư.
- Maker/Checker hoàn tất phê duyệt.
- Ngân hàng chấp nhận toàn file hoặc từng dòng theo quy tắc.
- Các dòng được chuyển vào xử lý, ghi Nợ và settlement.

### Chính sách file đến sát cut-off

Ngân hàng cần xác định file được xử lý:

- Toàn bộ hoặc không xử lý nếu có một dòng lỗi;
- Theo từng dòng hợp lệ;
- Theo từng nhóm đồng tiền/tuyến;
- Hay chia thành nhiều lô theo giới hạn.

Nếu file nhận trước cut-off nhưng người duyệt cuối ký sau cut-off, phải xác định ngày nghiệp vụ theo mốc được công bố. Không lấy timestamp tải file làm ngày chấp nhận cho toàn bộ dòng nếu file chưa đủ chữ ký.

### Ví dụ

Doanh nghiệp gửi file payroll 100 dòng lúc 16:50 ngày D. File được kiểm tra cấu trúc xong lúc 16:55, nhưng Checker cuối hoàn tất phê duyệt lúc 17:04. Nếu cut-off áp dụng cho accepted time sau phê duyệt, các dòng được xếp ngày D+1. File vẫn giữ một mã lô gốc và từng dòng có mã giao dịch riêng.

## 17. Giao dịch thẻ và sự khác nhau giữa ngày giao dịch, ngày clearing, ngày ghi sổ

Giao dịch thẻ có thể được cấp phép ngay tại thời điểm mua hàng nhưng dữ liệu clearing đến ngân hàng phát hành sau đó.

| Mốc | Ý nghĩa |
|---|---|
| Transaction date/time | Thời điểm khách hàng thanh toán tại POS/ATM |
| Authorization time | Thời điểm ngân hàng phát hành chấp thuận hoặc từ chối cấp phép |
| Clearing date | Ngày dữ liệu bù trừ được gửi/nhận |
| Posting date | Ngày giao dịch được ghi vào tài khoản/thẻ |
| Value date | Ngày hiệu lực tài chính theo quy tắc thẻ/tài khoản |
| Statement date | Ngày đưa giao dịch vào kỳ sao kê |

Một giao dịch mua hàng lúc 23:58 có thể được cấp phép ngày D nhưng clearing/posting vào D+1. Không tạo giao dịch mới khi clearing chỉ là bước hoàn tất của authorization gốc. Cần đối chiếu mã tham chiếu, số tiền, merchant và trạng thái để tránh ghi nhận trùng.

## 18. Chuyển tiền ngoại tệ và quốc tế qua ngày

Chuyển tiền quốc tế phụ thuộc nhiều lịch: lịch ngân hàng gửi, đồng tiền, ngân hàng đại lý, ngân hàng nhận và hệ thống thanh toán tương ứng.

### Các mốc phải xác định

- Cut-off nhận lệnh ngoại tệ của ngân hàng gửi.
- Thời điểm tỷ giá được chốt hoặc hết hiệu lực.
- Ngày giá trị dự kiến.
- Ngày làm việc của đồng tiền.
- Lịch ngân hàng trung gian/đại lý.
- Giờ cut-off của tuyến thanh toán.
- Phí ngân hàng gửi, trung gian và ngân hàng nhận.
- Thời điểm ghi Nợ và thời điểm người thụ hưởng nhận tiền.

### Ví dụ

Khách hàng gửi lệnh 10.000 USD lúc 16:40 giờ Việt Nam. Ngân hàng nhận đủ hồ sơ và chấp nhận trước cut-off của ngân hàng gửi, nhưng ngân hàng đại lý nghỉ lễ vào ngày kế tiếp:

- Lệnh có thể được ghi nhận đã chấp nhận ngày D.
- Ngày gửi/settlement có thể chuyển sang ngày làm việc kế tiếp của tuyến.
- Ngày giá trị phải theo điều kiện của lệnh và tuyến.
- Phí trung gian hoặc chênh lệch tỷ giá cần được đối chiếu riêng.

Không kết luận lệnh bị lỗi chỉ vì người thụ hưởng chưa thấy tiền ngay trong ngày chấp nhận.

## 19. Retry một lệnh qua cut-off và hai lệnh độc lập

Đây là điểm kiểm soát quan trọng khi khách hàng không nhận được phản hồi gần thời điểm chuyển ngày.

### Một lệnh bị gửi lại

Khách hàng tạo PAY-001 chuyển 30 triệu lúc 16:58 ngày D. Ngân hàng đã chấp nhận và giữ chỗ; sau đó ghi Nợ hoặc gửi lệnh, nhưng kênh bị timeout. Ứng dụng gửi lại cùng PAY-001 lúc 17:03 ngày D:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | PAY-001 | PAY-001 |
| Khóa chống gửi trùng | IDEM-PAY-001 | IDEM-PAY-001 |
| Request ID | REQ-01 | REQ-02 |
| Thời điểm nhận | 16:58 ngày D | 17:03 ngày D |
| Tài khoản nguồn/đích | ACC-01/ACC-02 | ACC-01/ACC-02 |
| Số tiền | 30.000.000 VND | 30.000.000 VND |
| Ngày nghiệp vụ gốc | D | Giữ nguyên D của lệnh gốc |
| Hold/ghi Nợ/hạn mức | Một lần | 0 bổ sung |

Lần gửi lại phải trả trạng thái PAY-001. Không tạo lệnh mới D+1, không ghi Nợ lần hai, không giữ chỗ lần hai và không tiêu thụ hạn mức ngày mới lần nữa. Nếu giao dịch gốc còn đang xử lý, trạng thái đó tiếp tục được theo dõi.

### Hai lệnh độc lập hợp lệ

Khách hàng tạo:

- PAY-101: chuyển 20 triệu lúc 16:58 ngày D.
- PAY-102: chuyển 15 triệu lúc 17:03 ngày D.

Hai lệnh có chỉ thị và mã nghiệp vụ riêng. Nếu cut-off là 17:00 và accepted time là mốc quyết định:

- PAY-101 có thể thuộc ngày D nếu đã được chấp nhận trước cut-off.
- PAY-102 thuộc ngày D+1 nếu được chấp nhận sau cut-off.
- Mỗi lệnh tiêu thụ hạn mức của chu kỳ tương ứng theo chính sách.
- Cả hai đều phải kiểm tra số dư khả dụng chung của tài khoản.

Không coi PAY-102 là retry chỉ vì cùng tài khoản nguồn và cùng ngày lịch.

### Hai lệnh độc lập đồng thời trước cut-off

Tài khoản có số dư khả dụng 30 triệu. Hai lệnh độc lập 20 triệu và 15 triệu được gửi sát cut-off:

- Nếu lệnh 20 triệu giữ chỗ trước, chỉ còn 10 triệu; lệnh 15 triệu không được giữ chỗ.
- Nếu lệnh 15 triệu giữ chỗ trước, chỉ còn 15 triệu; lệnh 20 triệu không được giữ chỗ.
- Không chấp nhận cả hai dựa trên cùng số dư ban đầu 30 triệu.
- Cut-off không làm thay đổi yêu cầu cộng dồn số dư và hạn mức.

### Dấu hiệu nhận diện

- Mã lệnh nghiệp vụ và khóa chống gửi trùng.
- Mã request và mã tham chiếu ngân hàng/tuyến thanh toán.
- Tài khoản nguồn, tài khoản nhận, số tiền và đồng tiền.
- Chỉ thị khách hàng hoặc chứng từ doanh nghiệp.
- Thời điểm nhận, chấp nhận, giữ chỗ, ghi Nợ, gửi đi và settlement.
- Ngày nghiệp vụ gốc và lịch sử retry.

Request ID khác nhau không chứng minh đó là hai lệnh độc lập. Hai lệnh cùng số tiền cũng không chứng minh là retry. Phải xác định một chỉ thị bị gửi lại hay hai chỉ thị độc lập được khách hàng tạo và xác nhận.

## 20. Giao dịch bị từ chối, hủy, timeout và return qua ngày

| Trạng thái | Cách xử lý qua ngày mới |
|---|---|
| Từ chối trước ghi Nợ | Giải phóng hold và hạn mức đúng chu kỳ; lưu ngày quyết định |
| Hủy hợp lệ trước khi gửi | Giải phóng phần giữ chỗ chưa sử dụng |
| Đã ghi Nợ, chưa gửi | Theo dõi lệnh gốc; hủy/đảo theo quyền và quy tắc |
| Timeout chưa rõ | Tra cứu journal, tuyến, settlement và tài khoản nhận; không tạo lệnh mới |
| Đã gửi, chờ settlement | Giữ tham chiếu và ngày nghiệp vụ gốc; settlement có thể ở D+1 |
| Return ở D+1 | Ghi nhận tiền hoàn theo ngày thực nhận/ngày giá trị; tham chiếu giao dịch gốc |
| Return một phần | Chỉ cập nhật số tiền thực trả; phần còn lại tiếp tục tra soát |
| Đang rà soát | Giữ hồ sơ, hold, SLA và quyền xử lý qua ngày |

### Ví dụ return ngày kế tiếp

Lệnh 30 triệu được ghi Nợ ngày D và gửi đi. Ngân hàng nhận trả lại 10 triệu vào ngày D+1:

- Không ghi Có 30 triệu nếu chỉ nhận 10 triệu.
- Ghi nhận 10 triệu thực nhận theo ngày và tham chiếu return.
- Phần 20 triệu còn lại vẫn được tra soát.
- Hạn mức được khôi phục theo quy tắc return và bucket liên quan.
- Không mở một giao dịch thanh toán mới để xử lý phần tiền chưa rõ.

## 21. Quyền phê duyệt và thay đổi cut-off

Cut-off ảnh hưởng trực tiếp đến quyền sử dụng tiền, hạn mức, ngày giá trị và nghĩa vụ hợp đồng. Thay đổi cut-off hoặc ngoại lệ xử lý lệnh sát giờ phải có thẩm quyền và dấu vết.

### Quyền thường gặp

| Vai trò | Quyền |
|---|---|
| Vận hành thanh toán | Theo dõi phiên, tiếp nhận và xử lý lệnh theo lịch đã duyệt |
| Quản lý sản phẩm | Đề xuất cut-off và quy tắc ngày giá trị |
| Treasury/ALM | Phối hợp thanh khoản và thời điểm chốt dòng tiền |
| Quản lý vận hành | Phê duyệt xử lý ngoại lệ trong phạm vi được giao |
| Quản lý rủi ro/tuân thủ | Xem xét tác động rủi ro, quy định và hạn chế |
| Cấp có thẩm quyền | Phê duyệt thay đổi chính sách hoặc gia hạn cut-off theo quy định |

### Hồ sơ thay đổi hoặc gia hạn cut-off

- Sản phẩm, kênh, tuyến và nhóm khách hàng áp dụng.
- Cut-off cũ và mới.
- Ngày bắt đầu/kết thúc hiệu lực.
- Lý do thay đổi hoặc sự cố phát sinh.
- Ảnh hưởng đến ngày nghiệp vụ, ngày giá trị, phí và lãi.
- Hạn mức và điều kiện chấp nhận lệnh.
- Kênh thông báo khách hàng.
- Người đề xuất, người kiểm soát, người phê duyệt.
- Cách xử lý lệnh đã nhận/chờ trước khi thay đổi.

Không gia hạn cut-off chỉ bằng trao đổi miệng nếu việc đó làm thay đổi quyền lợi hoặc nghĩa vụ tài chính. Trường hợp khẩn cấp phải có phê duyệt và ghi nhận ngoại lệ theo quy trình.

## 22. Ngoại lệ cuối ngày và sự cố vận hành

Các ngoại lệ thường gặp:

- Kênh tiếp nhận chậm hoặc không phản hồi gần cut-off.
- Hệ thống thanh toán đóng sớm hoặc gián đoạn.
- File doanh nghiệp nhận trước cut-off nhưng xác thực/chữ ký hoàn tất sau đó.
- Batch cuối ngày chạy chậm.
- Giao dịch đã ghi Nợ nhưng phản hồi ngân hàng nhận đến sau.
- Sai lịch ngày nghỉ hoặc lịch đồng tiền.
- Thay đổi tỷ giá/cut-off trong thời gian lệnh đang chờ.
- Chi nhánh và kênh số hiển thị ngày khác nhau.
- Giao dịch bị rà soát gian lận ngay trước khi đóng ngày.

### Nguyên tắc xử lý

- Ghi nhận mốc thời gian thực tế và lịch áp dụng tại thời điểm lệnh được nhận.
- Không thay đổi ngày nghiệp vụ gốc một cách âm thầm.
- Không ghi lùi ngày nếu không có căn cứ và quyền điều chỉnh.
- Giữ nguyên mã lệnh, tham chiếu và trạng thái tài chính.
- Phân biệt lệnh đã chấp nhận với yêu cầu mới chưa được chấp nhận.
- Thông báo khách hàng về ngày xử lý dự kiến và trạng thái tiền.
- Có người chịu trách nhiệm cho từng giao dịch chuyển ngày.
- Đối soát các khoản hold, ghi Nợ, settlement và return sau khi dịch vụ phục hồi.

Nếu ngân hàng phải gia hạn cut-off do sự cố, cần xác định rõ lệnh nào được hưởng gia hạn, mốc nhận nào được áp dụng và các tuyến nào đã xác nhận tiếp tục hoạt động. Không mở rộng gia hạn cho tuyến đã đóng hoặc không có khả năng thanh toán.

## 23. Tải cao, độ trễ và tính đúng khi chuyển ngày

Gần cut-off, nhiều khách hàng có thể gửi lệnh cùng lúc; file doanh nghiệp có thể chứa hàng nghìn dòng; các batch cuối ngày và yêu cầu tra cứu cũng tăng. Ngân hàng cần bảo đảm thứ tự chấp nhận, số dư, hạn mức và trạng thái giao dịch chính xác.

### Độ trễ cần đo

- Thời gian từ nhận lệnh đến ghi nhận received time.
- Thời gian kiểm tra đầy đủ dữ liệu và xác thực.
- Thời gian xác định ngày nghiệp vụ và cut-off áp dụng.
- Thời gian accepted/rejected và phản hồi kênh.
- Thời gian giữ chỗ tiền và hạn mức.
- Thời gian ghi Nợ/ghi Có và cập nhật số dư khả dụng.
- Thời gian gửi lệnh, nhận settlement và cập nhật trạng thái.
- Thời gian xử lý batch cuối ngày và chuyển sang ngày mới.
- Thời gian tra cứu giao dịch timeout và đối soát qua ngày.

Ví dụ SLA nội bộ minh họa: với lệnh nội bộ đủ điều kiện, P95 từ khi nhận đủ dữ liệu đến accepted/rejected không quá 2 giây, P99 không quá 5 giây; cập nhật hold/số dư khả dụng P95 không quá 500 ms. Batch file doanh nghiệp cần SLA riêng theo số dòng và cut-off. Đây là ngưỡng ví dụ để thiết kế nghiệm thu, không phải chuẩn chung; phải đo riêng độ trễ tuyến thanh toán bên ngoài.

### Tính đúng của số dư và hạn mức

- Mỗi lệnh chỉ được giữ chỗ và ghi Nợ một lần.
- Một lệnh retry qua ngày phải trả trạng thái của lệnh gốc.
- Hai lệnh độc lập phải được kiểm tra cộng dồn số dư và hạn mức.
- Lệnh được chấp nhận trước cut-off giữ ngày nghiệp vụ theo quy tắc đã công bố.
- Lệnh được chấp nhận sau cut-off được xếp đúng ngày tiếp theo.
- Hold còn hiệu lực phải tiếp tục trừ khỏi số dư khả dụng qua ngày.
- Hạn mức ngày reset theo đúng chu kỳ; không làm mất hold chưa xử lý.
- Không ghi Có giả định khi settlement/return chưa được xác nhận.
- Batch và journal phải có tổng kiểm soát, số dòng và tổng tiền.

### Xử lý giao dịch chưa rõ kết quả

1. Tra cứu mã lệnh gốc và lịch sử retry.
2. Xác định ngày nghiệp vụ gốc, accepted time và cut-off đã áp dụng.
3. Kiểm tra hold và số dư tài khoản nguồn.
4. Kiểm tra journal ghi Nợ/ghi Có và ngày ghi sổ.
5. Tra cứu mã tham chiếu trên tuyến thanh toán.
6. Kiểm tra settlement, phản hồi ngân hàng nhận và return.
7. Nếu lệnh đã thực hiện, trả trạng thái gốc; không gửi lệnh mới.
8. Nếu chưa có hiệu ứng tài chính, tiếp tục hoặc hủy lệnh gốc theo trạng thái và thẩm quyền.
9. Nếu tiền đã rời ngân hàng nhưng chưa rõ kết quả, mở tra soát và giữ hồ sơ qua ngày.
10. Đối soát ngày D và D+1 theo cùng mã giao dịch, không tạo hiệu ứng tài chính trùng.

## 24. Đối soát cuối ngày và đầu ngày mới

Đối soát phải kết nối lịch nghiệp vụ, lệnh, hold, số dư, journal và trạng thái thanh toán.

### Dữ liệu cần đối chiếu

1. Ngày lịch, ngày nghiệp vụ và múi giờ áp dụng.
2. Cut-off theo kênh, sản phẩm và tuyến.
3. Received time, accepted time, posting date, settlement date và value date.
4. Mã lệnh, mã request, khóa chống gửi trùng và mã tham chiếu.
5. Tài khoản nguồn/đích, khách hàng và người thụ hưởng.
6. Số tiền, đồng tiền, phí và tỷ giá.
7. Hold đầu ngày, hold mới, hold giải phóng và hold chuyển qua ngày.
8. Hạn mức đầu ngày, đã sử dụng, đang giữ và còn lại.
9. Journal ghi Nợ/ghi Có, bút toán đảo và return.
10. Trạng thái gửi đi, clearing, settlement và ghi Có bên nhận.
11. Giao dịch chờ phê duyệt, rà soát, timeout hoặc tra soát.
12. File batch: số dòng, dòng thành công/thất bại và tổng tiền.
13. Lãi tiền gửi, lãi vay, phí và các khoản dồn tích theo ngày.
14. Lệnh định kỳ và khoản thu nợ tự động.
15. Danh sách giao dịch chuyển sang D+1 và người chịu trách nhiệm.

### Câu hỏi đối soát

- Lệnh nào được nhận đủ và chấp nhận trước cut-off?
- Lệnh nào chỉ mới được tạo hoặc nhận nhưng chưa được chấp nhận?
- Ngày nghiệp vụ có khớp mốc được quy định cho sản phẩm không?
- Posting date và value date có đúng hợp đồng không?
- Hold còn hiệu lực có được mang qua ngày không?
- Hạn mức D+1 có được reset mà không xóa hold cũ không?
- Có lệnh retry bị ghi Nợ/giữ chỗ/thu phí hai lần không?
- Hai lệnh độc lập có được tính riêng và cộng dồn đúng không?
- Settlement D+1 có khớp lệnh accepted D không?
- Return có tham chiếu lệnh gốc và đúng số tiền thực nhận không?
- Lãi, phí và ngày đến hạn có tính đúng ngày không?
- Tổng file batch có khớp số dòng và tổng tiền không?
- Mọi giao dịch chờ đều có trạng thái, số tiền và người xử lý không?

### Cầu nối số dư

\[
\text{Số dư cuối ngày}
=\text{Số dư đầu ngày}
+\text{Tổng ghi Có}
-\text{Tổng ghi Nợ}
\]

\[
\text{Số dư khả dụng}
=\text{Số dư sổ cái}
-\text{Hold còn hiệu lực}
-\text{Phong tỏa hợp lệ}
\]

Các giao dịch chưa ghi sổ không được đưa vào tổng ghi Nợ/Có chỉ vì đã được tạo lệnh. Hold được theo dõi riêng. Settlement và posting có thể khác ngày nhưng phải liên kết bằng mã giao dịch và tham chiếu.

## 25. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| BD-002-01 | Phân biệt ngày lịch/ngày nghiệp vụ | Xác định đúng lịch vận hành của ngân hàng và sản phẩm |
| BD-002-02 | Phân biệt posting date/value date/settlement date | Lưu và áp dụng đúng mục đích từng mốc |
| BD-002-03 | Received time | Ghi nhận đúng thời điểm ngân hàng nhận yêu cầu |
| BD-002-04 | Accepted time | Chỉ ghi nhận accepted khi lệnh đáp ứng điều kiện sản phẩm |
| BD-002-05 | Cut-off | Có cut-off theo kênh, sản phẩm, tuyến và đồng tiền |
| BD-002-06 | Biên cut-off | Quy định rõ thời điểm bao gồm/không bao gồm và độ chính xác |
| BD-002-07 | Lệnh thiếu dữ liệu | Không coi lệnh chưa đủ điều kiện là accepted chỉ vì đã đến kênh |
| BD-002-08 | Lệnh chờ chữ ký | Xếp ngày theo mốc phê duyệt/accepted được công bố |
| BD-002-09 | Lịch ngày nghỉ | Xử lý theo lịch ngân hàng, hệ thống thanh toán và đồng tiền |
| BD-002-10 | Múi giờ | Quy đổi thời gian theo múi giờ của lịch nghiệp vụ/tuyến |
| BD-002-11 | Chuyển ngày | Chốt ngày D và mở D+1 theo trình tự nghiệp vụ |
| BD-002-12 | Hold qua ngày | Giữ/giải phóng đúng hạn; không tự mất hold khi reset ngày |
| BD-002-13 | Hạn mức ngày | Reset đúng chu kỳ và không tiêu thụ thêm do retry |
| BD-002-14 | Lệnh accepted trước cut-off | Giữ ngày nghiệp vụ theo quy tắc đã công bố |
| BD-002-15 | Lệnh accepted sau cut-off | Xếp đúng ngày xử lý tiếp theo |
| BD-002-16 | Chuyển liên ngân hàng | Phân biệt ngày nhận lệnh và ngày settlement |
| BD-002-17 | Chuyển quốc tế | Áp dụng lịch đồng tiền/ngân hàng đại lý và value date |
| BD-002-18 | Giao dịch thẻ | Phân biệt transaction, authorization, clearing và posting |
| BD-002-19 | Tiền gửi | Ngày bắt đầu tính lãi theo điều khoản và trạng thái nhận tiền |
| BD-002-20 | Đáo hạn ngày nghỉ | Áp dụng quy tắc hợp đồng cho ngày trả gốc/lãi |
| BD-002-21 | Khoản vay đến hạn | Tính ngày thanh toán và lãi quá hạn theo hợp đồng |
| BD-002-22 | Lệnh định kỳ | Xử lý ngày nghỉ, cut-off và kỳ thanh toán không trùng lệnh |
| BD-002-23 | File doanh nghiệp | Kiểm tra nhận file, chữ ký cuối, từng dòng và tổng lô |
| BD-002-24 | Retry qua ngày | Trả trạng thái lệnh gốc, không ghi Nợ/hold/phí/hạn mức lần hai |
| BD-002-25 | Hai lệnh độc lập | Tạo hai hiệu ứng tài chính và cộng dồn số dư/hạn mức đúng |
| BD-002-26 | Timeout chưa rõ | Tra cứu journal, tuyến và settlement trước khi gửi lại |
| BD-002-27 | Return D+1 | Ghi nhận theo tiền thực nhận, ngày và tham chiếu gốc |
| BD-002-28 | Tải cao gần cut-off | Không vượt số dư/hạn mức; thứ tự chấp nhận rõ ràng |
| BD-002-29 | Batch cuối ngày | Tổng dòng, tổng tiền, journal và ngoại lệ được đối soát |
| BD-002-30 | Đóng/mở ngày | Mọi giao dịch chờ có trạng thái, hold, người xử lý và ngày tiếp theo |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — lệnh được chấp nhận trước cut-off**

- Cut-off chuyển khoản thường là 17:00.
- Lệnh đủ dữ liệu, đủ chữ ký và được accepted lúc 16:55 ngày D.
- Kết quả đạt: lệnh được phân loại ngày D theo chính sách; posting/settlement có thể diễn ra sau nếu quy tắc tuyến cho phép.

**Tình huống 2 — nhận trước nhưng phê duyệt sau cut-off**

- Lệnh đến lúc 16:59, thiếu chữ ký cuối; người ký hoàn tất lúc 17:03.
- Kết quả đạt: nếu accepted time là mốc quyết định, lệnh được xếp D+1; hệ thống lưu đủ received time và authorized time.

**Tình huống 3 — retry cùng lệnh qua ngày**

- PAY-001 được chấp nhận và giữ chỗ ngày D; ứng dụng timeout, gửi lại cùng mã lúc 17:03.
- Kết quả đạt: trả trạng thái lệnh gốc, giữ ngày nghiệp vụ D; không ghi Nợ/giữ chỗ/tiêu thụ hạn mức lần hai.

**Tình huống 4 — hai lệnh độc lập ở hai phía cut-off**

- PAY-101 20 triệu accepted lúc 16:58; PAY-102 15 triệu accepted lúc 17:03.
- Kết quả đạt: PAY-101 thuộc D, PAY-102 thuộc D+1 nếu cut-off là 17:00 và accepted time là mốc; cả hai vẫn cộng dồn trên số dư tài khoản.

**Tình huống 5 — hold chuyển qua ngày**

- Tài khoản có số dư sổ cái 200 triệu, hold 30 triệu chưa ghi Nợ.
- Sang D+1, hạn mức ngày reset theo chính sách.
- Kết quả đạt: số dư khả dụng vẫn 170 triệu nếu hold còn hiệu lực; lệnh gốc không trở thành lệnh mới.

**Tình huống 6 — tiền gửi gần cut-off**

- Khách hàng yêu cầu mở tiền gửi 100 triệu lúc 16:58, cut-off sản phẩm 17:00; tiền chỉ được ghi nhận đủ điều kiện vào D+1.
- Kết quả đạt: ngày bắt đầu tính lãi theo điều khoản và ngày nhận đủ tiền, không tự hồi tố về D.

**Tình huống 7 — hai lệnh đồng thời và thiếu số dư**

- Tài khoản có 30 triệu khả dụng; hai lệnh độc lập 20 triệu và 15 triệu đến sát cut-off.
- Kết quả đạt: chỉ lệnh giữ chỗ trước được chấp nhận; tổng giữ chỗ không vượt 30 triệu; lệnh còn lại được xử lý theo trạng thái và cut-off.

## 26. Checklist rà soát giờ tiếp nhận và chuyển ngày

Trước khi cấu hình hoặc xử lý một lệnh gần cut-off, xác nhận:

1. Ngày lịch và ngày nghiệp vụ hiện tại là ngày nào?
2. Sản phẩm, kênh và tuyến áp dụng cut-off nào?
3. Cut-off dùng múi giờ nào?
4. Thời điểm biên có bao gồm đúng giờ cut-off không?
5. Mốc quyết định là received, complete, authorized hay accepted time?
6. Lệnh đã đủ dữ liệu và chứng từ chưa?
7. Người lập/người duyệt đã hoàn tất quyền và chữ ký chưa?
8. Lệnh có được ngân hàng chấp nhận xử lý chưa?
9. Ngày posting, settlement và value date được xác định thế nào?
10. Ngày nghỉ của ngân hàng, đồng tiền và ngân hàng đại lý có ảnh hưởng không?
11. Lệnh sau cut-off được nhận sang ngày mới hay bị từ chối?
12. Lệnh chờ chữ ký có còn hiệu lực qua ngày không?
13. Hold có tiếp tục làm giảm số dư khả dụng không?
14. Hạn mức ngày mới reset theo lịch nào?
15. Hold cũ có bị tính trùng vào hạn mức ngày mới không?
16. Lệnh định kỳ có quy tắc ngày nghỉ và thử lại nào?
17. File doanh nghiệp được chấp nhận theo toàn lô hay từng dòng?
18. Giao dịch thẻ có khác ngày authorization, clearing và posting không?
19. Tiền gửi/khoản vay áp dụng ngày bắt đầu lãi và ngày đến hạn nào?
20. Lệnh đã bị retry hay khách hàng tạo một lệnh độc lập mới?
21. Nếu timeout, đã tra cứu journal, tuyến và settlement chưa?
22. Nếu return D+1, số tiền thực nhận và ngày giá trị là gì?
23. Batch cuối ngày đã đối chiếu số dòng và tổng tiền chưa?
24. Giao dịch chờ đã có hold, trạng thái và người xử lý chưa?
25. Đối soát ngày D và D+1 đã khớp số dư, hạn mức, journal và settlement chưa?

Giờ tiếp nhận và thời điểm chuyển ngày được vận hành đúng khi ngân hàng xác định rõ **lệnh đã được nhận ở đâu, khi nào được chấp nhận, cut-off nào áp dụng, ngày nào quyết định hạn mức, ngày nào ghi sổ và ngày nào có hiệu lực tài chính**. Retry qua ngày tiếp tục dùng lệnh gốc; hai lệnh độc lập được kiểm tra và ghi nhận riêng. Khi tải cao hoặc timeout, hold, số dư và trạng thái settlement phải được đối chiếu xuyên ngày, không tạo thêm hiệu ứng tài chính do xử lý lặp.
