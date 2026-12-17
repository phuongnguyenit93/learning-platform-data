# Ngày nghỉ và thời điểm thực hiện theo thỏa thuận

Với lệnh chuyển tiền theo lịch hoặc theo lô, ngày khách hàng chọn chưa chắc là ngày ngân hàng thực hiện ghi Nợ, ngày hệ thống thanh toán xử lý hoặc ngày người hưởng nhận được tiền. Ngày đó có thể rơi vào cuối tuần, ngày nghỉ lễ, ngày ngân hàng không làm việc hoặc ngày hệ thống thanh toán của loại tiền không hoạt động. Nếu thỏa thuận không xác định cách xử lý, khách hàng có thể bị trừ tiền sớm/muộn, trả phí sai thời điểm hoặc phát sinh khoản thanh toán trùng.

Ngân hàng phải xác định rõ ngày dự kiến, lịch làm việc áp dụng, giờ chốt, múi giờ, quy tắc dịch chuyển ngày nghỉ và thời điểm kiểm tra số dư. Với lệnh theo lô, các quy tắc này cần áp dụng nhất quán cho từng dòng và cho toàn bộ lô theo chính sách đã công bố. Việc dịch ngày phải giữ được kỳ thanh toán gốc để không tạo hai lần thực hiện cho cùng một kỳ.

Bài này tập trung vào cách xử lý ngày nghỉ và thời điểm thực hiện theo thỏa thuận đối với lệnh chuyển tiền định kỳ, lệnh hẹn ngày và lệnh chuyển theo lô. Không có một quy tắc dịch ngày phù hợp cho mọi sản phẩm: ngân hàng phải thực hiện đúng điều khoản khách hàng đã chấp thuận, lịch ngân hàng và lịch hệ thống thanh toán liên quan. Các ngày và giờ trong ví dụ là giả định minh họa, không phải lịch nghỉ hoặc giờ chốt của một ngân hàng cụ thể.

## 1. Phân biệt các ngày trong lệnh chuyển theo lịch

### 1.1. Ngày đến hạn theo lịch (scheduled/due date)

Đây là ngày khách hàng chỉ định hoặc ngày được sinh ra từ quy tắc lặp, ví dụ ngày 15 hằng tháng, ngày cuối tháng hoặc ngày 25 mỗi quý. Ngày đến hạn thể hiện thời điểm khách hàng mong muốn giao dịch được thực hiện theo thỏa thuận.

Ngày đến hạn có thể là ngày lịch bất kỳ, kể cả thứ Bảy, Chủ nhật hoặc ngày lễ. Nếu rơi vào ngày không làm việc, ngân hàng áp dụng quy tắc dịch ngày đã thỏa thuận: chuyển sang ngày làm việc kế tiếp, ngày làm việc liền trước, ngày làm việc gần nhất theo quy tắc điều chỉnh hoặc bỏ qua kỳ. Không tự chọn cách dịch ngày theo sự thuận tiện của hệ thống.

### 1.2. Ngày làm việc của ngân hàng gửi

Ngày làm việc của ngân hàng gửi là ngày mà đơn vị/ngân hàng thực hiện nghiệp vụ tương ứng. Một chi nhánh có thể đóng cửa trong khi kênh số vẫn nhận lệnh; tuy nhiên, việc tiếp nhận lệnh không có nghĩa nghiệp vụ thanh toán được ghi sổ ngay.

Phải xác định lịch nào chi phối lệnh: lịch của pháp nhân ngân hàng, lịch chi nhánh, lịch vận hành của trung tâm thanh toán hay lịch riêng của sản phẩm. Ví dụ, khách hàng có thể tạo lệnh vào ngày nghỉ nhưng lệnh chỉ được đưa vào hàng đợi xử lý ở ngày làm việc tiếp theo.

### 1.3. Ngày làm việc của hệ thống thanh toán

Chuyển nội bộ, chuyển nhanh, chuyển qua hệ thống thanh toán liên ngân hàng, chuyển quốc tế và chuyển ngoại tệ có thể sử dụng các lịch vận hành khác nhau. Ngày ngân hàng mở cửa không bảo đảm hệ thống thanh toán của loại tiền hoặc tuyến thanh toán cũng hoạt động.

Đối với chuyển liên ngân hàng, cần xác định lịch của hệ thống thanh toán/clearing và lịch của ngân hàng thụ hưởng nếu điều đó ảnh hưởng ngày xử lý. Đối với chuyển quốc tế, có thể phải xét lịch của đồng tiền thanh toán, ngân hàng đại lý và quốc gia nhận. Không lấy lịch nghỉ tại nơi khách hàng mở tài khoản làm căn cứ duy nhất cho mọi tuyến.

### 1.4. Ngày thực hiện (execution date)

Ngày thực hiện là ngày ngân hàng xử lý lệnh theo điều kiện của sản phẩm: kiểm tra số dư, giữ tiền, phê duyệt cuối cùng, ghi Nợ và phát lệnh thanh toán. Ngày thực hiện có thể là ngày đến hạn hoặc ngày đã được dịch theo quy tắc ngày nghỉ.

Nếu ngày đến hạn rơi vào ngày nghỉ và thỏa thuận quy định “ngày làm việc kế tiếp”, ngày thực hiện là ngày làm việc kế tiếp theo lịch được chỉ định. Không thay đổi ngày đến hạn gốc trong hồ sơ; lưu cả ngày gốc và ngày thực hiện đã điều chỉnh.

### 1.5. Ngày giá trị (value date)

Ngày giá trị xác định mốc hiệu lực tài chính của bút toán theo quy tắc sản phẩm và tuyến thanh toán. Ngày giá trị có thể trùng hoặc khác ngày thực hiện, ngày ghi sổ, ngày quyết toán và ngày người hưởng được ghi Có.

Ví dụ, ngân hàng ghi Nợ tài khoản nguồn vào thứ Hai nhưng hệ thống thanh toán liên ngân hàng quyết toán vào thứ Ba. Ngày giá trị cho tài khoản nguồn và ngày giá trị ghi Có cho người hưởng phải theo quy tắc của tuyến và thỏa thuận. Không tự dùng ngày chạy batch làm ngày giá trị cho tất cả giao dịch.

### 1.6. Ngày ghi sổ và ngày người hưởng nhận tiền

Ngày ghi sổ là ngày bút toán xuất hiện trong sổ tài khoản/sổ kế toán. Ngày người hưởng nhận tiền là ngày ngân hàng nhận ghi Có tài khoản đích hoặc xác nhận thanh toán theo tuyến. Với chuyển nội bộ, hai phía thường được ghi nhận trong cùng luồng xử lý; với chuyển liên ngân hàng, có thể có độ trễ giữa ghi Nợ nguồn, quyết toán và ghi Có đích.

Không hiển thị ngày đến hạn như thể đó là ngày người hưởng chắc chắn nhận tiền nếu lệnh còn phụ thuộc ngày làm việc của ngân hàng nhận hoặc hệ thống thanh toán.

### 1.7. Bảng phân biệt

| Mốc | Trả lời câu hỏi nào? | Ví dụ |
|---|---|---|
| Ngày đến hạn | Khách hàng muốn kỳ thanh toán diễn ra ngày nào? | Ngày 15 hằng tháng |
| Ngày làm việc ngân hàng | Ngân hàng có xử lý nghiệp vụ trong ngày đó không? | Ngày làm việc kế tiếp sau kỳ nghỉ |
| Ngày làm việc hệ thống thanh toán | Tuyến/đồng tiền có thể xử lý thanh toán không? | Ngày hệ thống thanh toán USD hoạt động |
| Ngày thực hiện | Ngân hàng thực sự xử lý lệnh vào ngày nào? | Ngày 16 sau khi dịch từ ngày nghỉ |
| Ngày giá trị | Bút toán có hiệu lực tài chính từ ngày nào? | Ngày giá trị theo quy tắc sản phẩm |
| Ngày ghi sổ | Bút toán được ghi vào sổ vào ngày nào? | Batch ghi sổ cuối ngày |
| Ngày người hưởng nhận | Ngân hàng đích ghi Có/xác nhận tiền vào ngày nào? | Ngày làm việc sau quyết toán |

## 2. Xác định lịch nghỉ áp dụng

### 2.1. Không chỉ có lịch nghỉ lễ quốc gia

Một giao dịch có thể chịu nhiều lịch:

- Lịch ngày nghỉ lễ và cuối tuần tại quốc gia nơi ngân hàng gửi hoạt động.
- Lịch làm việc của chi nhánh hoặc trung tâm xử lý nếu sản phẩm phụ thuộc đơn vị đó.
- Lịch của hệ thống thanh toán nội địa hoặc hệ thống chuyển tiền nhanh.
- Lịch của đồng tiền thanh toán và thị trường liên quan.
- Lịch của ngân hàng đại lý/trung gian.
- Lịch của ngân hàng thụ hưởng và quốc gia người nhận.
- Lịch riêng của sản phẩm hoặc hợp đồng, ví dụ ngày thu nợ tự động.

Không phải mọi lịch đều có vai trò giống nhau. Lịch ngân hàng gửi quyết định ngày ngân hàng có thể xử lý ghi Nợ; lịch hệ thống thanh toán quyết định ngày lệnh có thể được clearing/settlement; lịch ngân hàng thụ hưởng có thể ảnh hưởng thời điểm ghi Có. Cần cấu hình mối quan hệ giữa các lịch theo tuyến và sản phẩm.

### 2.2. Lịch ngân hàng gửi

Lịch ngân hàng gửi xác định ngày ngân hàng thực hiện kiểm tra và xử lý lệnh. Nếu ngày đến hạn là ngày nghỉ của ngân hàng gửi, hệ thống áp dụng quy tắc dịch ngày trong hợp đồng. Kênh số có thể tiếp nhận yêu cầu trong ngày nghỉ, nhưng phải hiển thị rằng lệnh sẽ được xử lý vào ngày nào.

Với sản phẩm có giao dịch tự động ngoài giờ, cần xác định lịch vận hành riêng thay vì dùng giờ mở cửa quầy. Ví dụ, lệnh chuyển nội bộ có thể được xử lý tự động cả ngày, trong khi lệnh chuyển qua một hệ thống thanh toán chỉ xử lý trong phiên hoạt động.

### 2.3. Lịch hệ thống thanh toán và đồng tiền

Đối với chuyển liên ngân hàng, ngân hàng phải kiểm tra lịch của tuyến thanh toán được sử dụng. Nếu ngày đến hạn là ngày nghỉ của hệ thống đó, lệnh có thể được giữ đến phiên tiếp theo dù ngân hàng gửi vẫn làm việc.

Đối với chuyển ngoại tệ, lịch của đồng tiền và ngân hàng đại lý có thể khác lịch tại quốc gia của khách hàng. Ví dụ, một ngày làm việc tại Việt Nam có thể là ngày nghỉ tại trung tâm thanh toán USD hoặc EUR; ngày ghi Nợ khách hàng và ngày ngân hàng đại lý xử lý có thể khác nhau theo thỏa thuận.

### 2.4. Lịch ngân hàng thụ hưởng

Ngân hàng thụ hưởng có thể không làm việc vào ngày mà ngân hàng gửi có thể gửi lệnh. Khi đó, hệ thống thanh toán có thể vẫn nhận/settle nhưng ngân hàng thụ hưởng ghi Có vào ngày làm việc tiếp theo; hoặc chính hệ thống thanh toán trì hoãn giao dịch. Cần phân biệt hai trường hợp bằng dữ liệu của tuyến.

Không hứa ngày người hưởng nhận tiền chỉ dựa trên lịch ngân hàng gửi. Nếu hợp đồng chỉ cam kết ngày ngân hàng gửi xử lý, giao diện phải diễn đạt đúng phạm vi cam kết.

### 2.5. Lịch phải có phiên bản và ngày hiệu lực

Lịch nghỉ có thể được cập nhật khi cơ quan có thẩm quyền công bố ngày nghỉ bổ sung, thay đổi ngày nghỉ bù hoặc hệ thống thanh toán thông báo đóng phiên. Ngân hàng phải lưu nguồn, phiên bản, ngày công bố và thời điểm hiệu lực của lịch.

Khi lịch thay đổi sau khi khách hàng đã tạo lệnh, phải xác định điều khoản cho phép xử lý ra sao và có cần thông báo khách hàng không. Không âm thầm đổi ngày thực hiện nếu thay đổi ảnh hưởng đáng kể đến ngày trích tiền, phí, tỷ giá hoặc nghĩa vụ thanh toán.

## 3. Quy tắc dịch ngày không làm việc

### 3.1. Ngày làm việc kế tiếp (Following Business Day)

Nếu ngày đến hạn không phải ngày làm việc theo lịch áp dụng, chuyển ngày thực hiện sang ngày làm việc kế tiếp. Ví dụ ngày 15 rơi vào Chủ nhật, ngày 16 là ngày làm việc thì thực hiện ngày 16.

Quy tắc này dễ hiểu nhưng có thể đẩy ngày thực hiện sang tháng sau nếu ngày đến hạn ở cuối tháng. Hợp đồng cần nêu rõ có chấp nhận dịch qua tháng hay có quy tắc điều chỉnh khác.

### 3.2. Ngày làm việc liền trước (Preceding Business Day)

Nếu ngày đến hạn không làm việc, thực hiện vào ngày làm việc liền trước. Ví dụ ngày 15 là ngày nghỉ, ngày 14 là ngày làm việc thì thực hiện ngày 14.

Quy tắc này có thể làm khoản thanh toán bị trích sớm hơn ngày khách hàng dự kiến. Cần công bố rõ vì nó ảnh hưởng số dư khả dụng và thời điểm khách hàng phải chuẩn bị tiền.

### 3.3. Ngày làm việc kế tiếp có điều chỉnh (Modified Following)

Chuyển sang ngày làm việc kế tiếp, trừ khi ngày đó rơi vào tháng dương lịch kế tiếp; nếu có, chuyển về ngày làm việc liền trước trong tháng của ngày đến hạn. Ví dụ ngày đến hạn là ngày cuối tháng, ngày làm việc kế tiếp rơi vào tháng sau thì thực hiện vào ngày làm việc liền trước trong tháng hiện tại.

Quy tắc này thường hữu ích khi muốn giữ kỳ thanh toán trong cùng tháng, nhưng chỉ được áp dụng khi thỏa thuận hoặc quy tắc sản phẩm quy định. Không tự suy diễn từ cách tính ngày của sản phẩm khác.

### 3.4. Bỏ qua kỳ (Skip)

Một số thỏa thuận có thể quy định nếu ngày đến hạn rơi vào ngày không làm việc thì bỏ qua kỳ đó và tiếp tục kỳ sau. Đây là lựa chọn có tác động lớn đến nghĩa vụ thanh toán; chỉ áp dụng khi khách hàng đã chấp thuận rõ. Bỏ qua kỳ không đồng nghĩa tự động cộng khoản tiền đó vào kỳ tiếp theo.

### 3.5. Giữ nguyên ngày lịch và xử lý vào phiên tiếp theo

Một số kênh cho phép khách hàng chọn ngày lịch, hệ thống tiếp nhận lệnh đúng ngày đó nhưng chỉ thực hiện ở phiên thanh toán tiếp theo. Khi đó phải phân biệt ngày yêu cầu với ngày thực hiện. Nếu điều khoản không cho phép ghi nhận ngày giá trị lùi, không được coi ngày lịch đã chọn là ngày thanh toán thực tế.

### 3.6. Bảng so sánh quy tắc

| Quy tắc | Ngày đến hạn không làm việc | Rủi ro cần công bố |
|---|---|---|
| Following | Ngày làm việc kế tiếp | Có thể chuyển sang tháng sau |
| Preceding | Ngày làm việc liền trước | Tiền bị trích sớm hơn |
| Modified Following | Ngày kế tiếp, trừ khi sang tháng thì lùi về ngày làm việc trước | Cần xác định ranh giới tháng và lịch áp dụng |
| Skip | Bỏ kỳ không làm việc | Nghĩa vụ kỳ đó có thể không được thực hiện |
| Next processing session | Giữ ngày yêu cầu, xử lý ở phiên tiếp theo | Ngày thực hiện/ngày giá trị khác ngày yêu cầu |

Không dùng các tên quy tắc tiếng Anh như một lựa chọn mặc định nếu hợp đồng không định nghĩa. Cần diễn đạt bằng ngôn ngữ khách hàng hiểu được và nêu ví dụ cụ thể.

## 4. Giờ chốt và múi giờ

### 4.1. Giờ chốt của ngân hàng và của tuyến thanh toán

Giờ chốt (cut-off time) là thời điểm cuối mà ngân hàng nhận lệnh để xử lý trong ngày/phiên hiện tại theo quy tắc. Mỗi kênh, loại tiền và tuyến thanh toán có thể có giờ chốt riêng. Lệnh nhận sau giờ chốt có thể được coi là nhận vào ngày làm việc tiếp theo hoặc phiên tiếp theo.

Phải phân biệt:

- Giờ khách hàng phải tạo/xác nhận lệnh.
- Giờ ngân hàng tiếp nhận lệnh hợp lệ.
- Giờ hết hạn phê duyệt của maker-checker.
- Giờ ngân hàng gửi phát lệnh ra hệ thống thanh toán.
- Giờ chốt của clearing/settlement.
- Giờ ngân hàng nhận xử lý ghi Có.

Một lệnh tạo trước giờ chốt nhưng chưa đủ phê duyệt có thể không đủ điều kiện xử lý trong ngày. Nếu thỏa thuận quy định lệnh chỉ được xem là hợp lệ khi đã đủ phê duyệt, mốc tính cut-off là thời điểm đủ phê duyệt, không phải lúc người lập bắt đầu nhập.

### 4.2. Lệnh nhận sau giờ chốt

Ví dụ ngân hàng có giờ chốt nhận lệnh 16:00 theo giờ địa phương. Khách hàng tạo lệnh lúc 15:50 nhưng người duyệt xác nhận lúc 16:10. Nếu điều khoản yêu cầu lệnh phải đủ phê duyệt trước cut-off, lệnh được xếp vào ngày/phiên làm việc tiếp theo. Giao diện phải thông báo ngày dự kiến mới và không hiển thị trạng thái “đã xử lý trong ngày”.

Nếu ngân hàng cho phép lệnh sau cut-off được xếp hàng và vẫn ghi nhận ngày giá trị theo ngày cũ, phải có căn cứ sản phẩm và kiểm soát để không làm sai số dư hoặc nghĩa vụ thanh toán.

### 4.3. Múi giờ tham chiếu

Mỗi lệnh phải xác định múi giờ dùng cho ngày đến hạn và cut-off. Với tài khoản tại Việt Nam, có thể dùng múi giờ được quy định trong điều khoản sản phẩm; với chuyển quốc tế, tuyến thanh toán có thể dùng múi giờ của trung tâm xử lý hoặc ngân hàng đại lý.

Không lưu chỉ một chuỗi ngày/giờ không có múi giờ. Cần lưu thời điểm chuẩn có offset hoặc UTC và múi giờ nghiệp vụ để có thể tái dựng ngày địa phương lúc lệnh được tiếp nhận, phê duyệt và xử lý.

### 4.4. Giờ mùa hè (DST)

Một số quốc gia áp dụng giờ mùa hè, khiến chênh lệch múi giờ thay đổi theo mùa. Lệnh định kỳ quốc tế phải xác định giờ theo múi giờ địa phương đã thỏa thuận hay theo thời điểm UTC cố định. Hai cách có thể dẫn đến giờ thực hiện khác nhau khi DST bắt đầu/kết thúc.

Ví dụ khách hàng yêu cầu thanh toán lúc 09:00 theo giờ địa phương của ngân hàng nhận. Nếu lịch DST thay đổi, thời điểm UTC của 09:00 cũng thay đổi. Nếu khách hàng yêu cầu đúng một thời điểm UTC, giờ địa phương hiển thị sẽ thay đổi. Hợp đồng và giao diện phải nói rõ cách hiểu.

### 4.5. Giờ chốt thay đổi đột xuất

Ngân hàng hoặc hệ thống thanh toán có thể thông báo đóng phiên sớm do bảo trì, sự cố, ngày làm việc rút ngắn hoặc yêu cầu vận hành. Cần lưu thông báo, thời điểm áp dụng và danh sách lệnh bị ảnh hưởng. Không sửa giờ chốt cho các lệnh đã xử lý xong; các lệnh còn chờ phải được đánh giá theo điều khoản và thông báo phù hợp.

## 5. Lệnh định kỳ và ngày đến hạn rơi vào cuối tuần/ngày lễ

### 5.1. Quy tắc ngày lặp

Chỉ thị định kỳ có thể được định nghĩa theo:

- Ngày cố định trong tháng, ví dụ ngày 15.
- Ngày làm việc thứ N trong tháng, ví dụ ngày làm việc thứ ba.
- Ngày cuối tháng.
- Ngày làm việc cuối cùng của tháng.
- Ngày cụ thể theo tuần/quý/năm.
- Một chu kỳ tính từ ngày bắt đầu, ví dụ mỗi 30 ngày.

Các quy tắc này không tương đương. “Ngày 30 hằng tháng” không giống “ngày cuối tháng”; “ngày 31” không tồn tại trong mọi tháng; “ngày làm việc cuối tháng” phải xét lịch nghỉ.

### 5.2. Ngày 29, 30 hoặc 31 không tồn tại trong tháng

Nếu khách hàng chọn ngày 31 hằng tháng, hệ thống phải có quy tắc cho tháng không có ngày 31: chuyển về ngày cuối tháng, bỏ kỳ, hoặc chỉ thực hiện vào tháng có ngày 31. Tương tự với ngày 29 trong tháng Hai. Không tự mặc định ngày cuối tháng nếu khách hàng chưa chấp thuận.

Ví dụ, lệnh ngày 31 hằng tháng với quy tắc “ngày cuối tháng nếu không có ngày 31” sẽ thực hiện ngày 28/29 tháng Hai, ngày 30 ở tháng có 30 ngày và ngày 31 ở tháng có 31 ngày. Sau đó vẫn áp dụng quy tắc ngày nghỉ nếu ngày đó rơi vào cuối tuần/ngày lễ.

### 5.3. Ngày làm việc thứ N

Với lịch “ngày làm việc thứ ba”, hệ thống phải đếm theo đúng lịch áp dụng trong tháng. Ngày nghỉ lễ bổ sung có thể làm thay đổi ngày thực hiện. Cần lưu ngày đến hạn được tính ra từ lịch và phiên bản lịch sử dụng, để khách hàng có thể giải thích vì sao kỳ này rơi vào ngày khác kỳ trước.

### 5.4. Ngày cuối tháng và ngày làm việc cuối tháng

“Ngày cuối tháng” là ngày lịch cuối cùng; “ngày làm việc cuối tháng” là ngày làm việc gần nhất không sau ngày cuối tháng. Nếu khách hàng chọn ngày cuối tháng rồi dùng Following, ngày thực hiện có thể sang tháng sau. Nếu khách hàng chọn ngày làm việc cuối tháng, ngày đến hạn đã được tính lùi trước khi xét giờ chốt.

Hệ thống phải lưu cả quy tắc gốc và ngày cụ thể của từng kỳ. Không chỉ lưu ngày chạy thực tế rồi mất thông tin về ý định lặp.

### 5.5. Dịch ngày không làm phát sinh kỳ lặp trùng

Mỗi kỳ cần có định danh duy nhất, thường dựa trên chỉ thị định kỳ và kỳ danh nghĩa (ví dụ `schedule_id + period`). Nếu ngày 31 được dịch sang ngày 1 tháng sau, kỳ vẫn thuộc tháng danh nghĩa ban đầu. Không tạo một kỳ khác cùng tháng chỉ vì ngày thực hiện đã sang tháng mới.

Ví dụ kỳ danh nghĩa tháng 1 đến hạn ngày 31/01, theo Following được thực hiện ngày 01/02. Kỳ tháng 2 đến hạn ngày 28/02. Hai kỳ có thể được xử lý trong cùng tháng dương lịch nhưng vẫn là hai nghĩa vụ riêng, mỗi kỳ có mã thực hiện riêng. Không được gộp hoặc bỏ kỳ chỉ dựa trên ngày thực hiện.

## 6. Lệnh hẹn ngày và kiểm tra điều kiện vào ngày thực hiện

### 6.1. Tạo lệnh không đồng nghĩa đã chuyển tiền

Khi khách hàng tạo lệnh hẹn ngày, ngân hàng lưu chỉ thị và ngày đến hạn. Tùy sản phẩm, ngân hàng có thể giữ tiền ngay khi tạo hoặc chỉ kiểm tra/giữ vào ngày thực hiện. Điều khoản phải nêu rõ:

- Có giữ tiền ngay khi lập lệnh hay không.
- Nếu giữ trước, số tiền giữ có bao gồm phí không và giữ đến khi nào.
- Nếu không giữ trước, ngân hàng kiểm tra số dư vào mốc nào trong ngày thực hiện.
- Nếu số dư không đủ, lệnh bị từ chối, chờ hay được thử lại.
- Lệnh có thể bị hủy/sửa đến thời điểm nào.

Không mặc định mọi lệnh hẹn ngày đều khóa tiền ngay từ lúc tạo. Nếu chỉ kiểm tra vào ngày thực hiện, khách hàng có thể sử dụng số dư trước đó; ngân hàng phải thông báo rằng lệnh vẫn phụ thuộc số dư khả dụng tại ngày đến hạn.

### 6.2. Kiểm tra lại số dư và hạn mức

Trước khi thực hiện, ngân hàng kiểm tra lại tài khoản nguồn, số dư khả dụng, khoản giữ khác, phong tỏa, hạn mức giao dịch/ngày, hạn mức kênh và quyền phê duyệt. Kết quả kiểm tra lúc tạo lệnh không đủ để bảo đảm lệnh vẫn đủ tiền vào ngày tương lai.

Nếu tài khoản có 8.000.000 VND khả dụng khi lập lệnh chuyển 5.000.000 VND cho ngày 15, nhưng trước ngày 15 khách hàng đã chi tiêu làm khả dụng còn 3.000.000 VND, ngân hàng xử lý theo thỏa thuận thiếu tiền. Không tự tạo thấu chi hoặc ghi nợ vượt số dư nếu không có hạn mức hợp lệ.

### 6.3. Thời điểm đặt giữ

Nếu sản phẩm giữ tiền từ ngày tạo lệnh, số dư sổ cái thường không đổi nhưng số dư khả dụng giảm. Khi lệnh bị hủy/hết hạn, hold phải được giải phóng. Nếu sản phẩm chỉ giữ vào ngày thực hiện, phải bảo đảm nhiều lệnh cùng ngày không cùng sử dụng một phần số dư.

Ví dụ tài khoản có 20.000.000 VND. Khách hàng lập hai lệnh độc lập cho cùng ngày, mỗi lệnh 12.000.000 VND. Nếu giữ tiền ngay khi tạo, hệ thống chỉ có thể giữ tổng cộng tối đa số dư khả dụng/hạn mức cho phép; không chấp nhận cả hai dựa trên số dư ban đầu. Nếu không giữ trước, phải xử lý kiểm tra và phân bổ nhất quán tại ngày chạy.

### 6.4. Thiếu tiền vào ngày thực hiện

Hợp đồng có thể quy định:

- Từ chối kỳ đó ngay khi kiểm tra thấy thiếu tiền.
- Thử lại một số lần hoặc vào ngày làm việc kế tiếp.
- Chờ khách hàng nạp thêm trong một khoảng thời gian.
- Bỏ qua kỳ và tiếp tục chu kỳ kế tiếp.
- Cho phép thực hiện một phần nếu sản phẩm hỗ trợ và khách hàng đã chấp thuận.

Không tự chia nhỏ số tiền chuyển hoặc tự động ghi nợ một phần nếu thỏa thuận yêu cầu chuyển đủ số tiền. Nếu có retry, phải xác định số lần, thời điểm, giờ chốt, phí và điều kiện dừng. Mỗi lần thử là một lần kiểm tra trạng thái của cùng kỳ, không tạo một giao dịch chuyển độc lập mới nếu kỳ trước chưa có kết quả rõ ràng.

### 6.5. Tài khoản đích thay đổi trạng thái

Đến ngày thực hiện, tài khoản đích có thể đã đóng, bị hạn chế ghi Có, thay đổi loại tiền hoặc không còn đáp ứng điều kiện sản phẩm. Ngân hàng phải kiểm tra lại theo quy tắc. Không tiếp tục chuyển vào tài khoản không đủ điều kiện chỉ vì tài khoản hợp lệ khi khách hàng tạo lệnh.

## 7. Lệnh chuyển theo lô và lịch xử lý

### 7.1. Ngày hiệu lực của lô

Lô thanh toán có thể chứa nhiều dòng với cùng ngày hiệu lực hoặc mỗi dòng có ngày đến hạn riêng. Cần xác định ngày hiệu lực ở cấp file/lô và ở cấp giao dịch. Nếu file chỉ định ngày xử lý chung, mọi dòng phải tuân thủ ngày đó; nếu từng dòng có ngày riêng, hệ thống không được ghi đè ngày dòng bằng ngày của lô.

Ngày tải file, ngày ngân hàng chấp nhận file, ngày xử lý lô và ngày giá trị của từng dòng là các mốc khác nhau. Việc tải file thành công không có nghĩa mọi dòng đã được thực hiện.

### 7.2. Giờ nhận file và giờ chốt lô

Doanh nghiệp có thể gửi file trước ngày thanh toán. Thỏa thuận cần xác định giờ cuối nhận file, giờ cuối sửa/hủy, giờ ngân hàng xác nhận file và giờ bắt đầu xử lý. File đến sau cut-off có thể chuyển sang ngày/phiên tiếp theo nếu điều khoản quy định.

Nếu file được nhận đúng hạn nhưng có lỗi cấu trúc, thời điểm hợp lệ có thể là lúc file sửa được chấp nhận. Không giữ ngày xử lý cũ nếu việc sửa file khiến lô không còn đủ điều kiện theo cut-off, trừ khi chính sách cho phép.

### 7.3. Xử lý toàn lô hay từng dòng

Chính sách lô phải nêu rõ:

- **All-or-nothing:** một dòng lỗi có thể làm từ chối toàn lô trước khi ghi sổ.
- **Partial acceptance:** dòng hợp lệ được xử lý, dòng lỗi bị từ chối riêng.
- **Validate-then-release:** kiểm tra toàn bộ trước, sau đó mới xử lý các dòng đủ điều kiện.
- **Per-item execution:** mỗi dòng có trạng thái, số dư, hạn mức và kết quả riêng.

Không hiển thị “lô thành công” khi chỉ một phần dòng được thực hiện. Báo cáo phải có số lượng và giá trị thành công, thất bại, chờ xử lý, phí và tổng kiểm soát.

### 7.4. Ngày nghỉ áp dụng cho từng dòng

Nếu một lô có các dòng chuyển tới nhiều ngân hàng hoặc nhiều loại tiền, từng dòng có thể chịu lịch thanh toán khác nhau. Có thể cùng một ngày lô được xử lý nhưng ngày quyết toán/ngày người hưởng nhận khác nhau. Hệ thống cần lưu lịch áp dụng và ngày dự kiến cho từng dòng, không chỉ một ngày tổng của file.

### 7.5. Tổng kiểm soát và đối soát lô

Trước khi xử lý, đối chiếu tổng số dòng, tổng số tiền, loại tiền, số dư nguồn và hạn mức. Sau khi xử lý, đối chiếu từng dòng với bút toán và trạng thái, đồng thời đối chiếu tổng lô. Nếu một dòng retry, không được tính thêm vào tổng giá trị thực hiện. Nếu file được tải lại cùng mã lô, phải nhận diện cùng lô; nếu doanh nghiệp gửi một lô mới với mã khác, xử lý như chỉ thị mới sau khi kiểm tra trùng lặp theo chính sách.

## 8. Phí, tỷ giá và thời điểm áp dụng

### 8.1. Phí chuyển tiền

Phí có thể được thu khi tạo lệnh, khi ngân hàng chấp nhận, khi thực hiện hoặc khi thanh toán thành công tùy sản phẩm. Nếu ngày thực hiện bị dịch, cần xác định phí được chốt ở thời điểm nào và có thay đổi theo biểu phí mới không. Không thu phí lần hai khi retry cùng kỳ/lệnh.

Nếu lệnh bị bỏ qua, từ chối hoặc hủy trước khi thực hiện, xử lý phí theo điều khoản. Phí tra cứu, phí xử lý file và phí chuyển tiền là các khoản khác nhau; cần tách bạch.

### 8.2. Tỷ giá với lệnh ngoại tệ

Đối với lệnh định kỳ ngoại tệ, tỷ giá có thể được xác định tại thời điểm tạo chỉ thị, tại mỗi ngày thực hiện hoặc theo cơ chế báo giá định kỳ. Nếu tỷ giá được chốt trước, phải xác định thời hạn hiệu lực và xử lý khi ngày thực hiện bị dịch qua kỳ nghỉ. Nếu tỷ giá lấy tại ngày thực hiện, khách hàng cần được thông báo cách tính và có thể cần xác nhận lại nếu vượt ngưỡng thay đổi.

Không dùng tỷ giá của ngày đến hạn khi ngày đó hệ thống không giao dịch nếu hợp đồng quy định lấy tỷ giá tại ngày thực hiện. Cũng không tự áp dụng tỷ giá mới nếu thỏa thuận đã khóa tỷ giá có hiệu lực.

### 8.3. Phí ngân hàng trung gian

Với chuyển quốc tế theo lô, phí ngân hàng đại lý có thể được trừ sau khi lệnh rời ngân hàng gửi. Nếu ngày thực hiện bị dịch, phí có thể theo biểu phí tại ngày xử lý hoặc theo thỏa thuận. Cần ghi nhận phí thực tế theo từng dòng hoặc phân bổ theo quy tắc, không dàn đều tùy tiện.

### 8.4. Ví dụ về ngày nghỉ và tỷ giá

Doanh nghiệp tạo lệnh chuyển 2.000 USD vào ngày 30, với ngày đến hạn 31 là ngày nghỉ của hệ thống thanh toán USD. Hợp đồng quy định Following và tỷ giá được chốt tại ngày thực hiện. Nếu ngày làm việc tiếp theo là ngày 1 tháng sau, ngân hàng dùng tỷ giá được phép áp dụng tại ngày 1 theo thỏa thuận và thông báo số tiền VND cần trích trước khi thực hiện nếu điều khoản yêu cầu xác nhận.

Nếu hợp đồng đã khóa tỷ giá từ ngày tạo lệnh và báo giá còn hiệu lực qua ngày thực hiện, không tự thay tỷ giá. Nếu báo giá hết hạn, áp dụng quy tắc hết hạn đã chấp thuận; không âm thầm trừ số tiền VND theo tỷ giá mới.

## 9. Hủy, sửa và thay đổi lịch sau khi tạo lệnh

### 9.1. Hủy trước thời điểm khóa lệnh

Khách hàng có thể hủy chỉ thị định kỳ hoặc lệnh hẹn ngày trước cut-off/hạn khóa đã thỏa thuận. Ngân hàng cần xác định thời điểm nhận yêu cầu hủy, trạng thái lệnh và hold đang tồn tại. Nếu lệnh đã vào giai đoạn ghi sổ hoặc đã gửi ra hệ thống thanh toán, yêu cầu hủy có thể không còn hiệu lực tức thời và phải chuyển sang recall/tra soát.

Hủy chỉ thị định kỳ dừng các kỳ tương lai; không tự động hủy các kỳ đã được gửi/ghi sổ. Mỗi kỳ cần có trạng thái riêng để không ảnh hưởng nhầm các kỳ đã hoàn tất.

### 9.2. Sửa ngày đến hạn hoặc quy tắc ngày nghỉ

Thay đổi ngày trong tháng, tần suất, quy tắc Following/Preceding hoặc múi giờ có thể làm thay đổi nghĩa vụ và thời điểm trích tiền. Cần lưu giá trị cũ/mới, ngày có hiệu lực và xác thực/phê duyệt lại theo sản phẩm. Không áp dụng thay đổi hồi tố cho kỳ đã xử lý.

Nếu thay đổi được thực hiện sau cut-off của kỳ hiện tại, phải xác định có hiệu lực từ kỳ kế tiếp hay có thể tác động kỳ hiện tại. Giao diện cần thông báo kỳ đầu tiên chịu thay đổi.

### 9.3. Lịch nghỉ thay đổi sau khi lập lệnh

Nếu ngày nghỉ được công bố bổ sung sau khi khách hàng tạo lệnh, ngân hàng áp dụng điều khoản về thay đổi lịch và thông báo nếu ngày thực hiện thay đổi. Lưu lịch cũ, lịch mới, nguồn thông báo và các lệnh bị ảnh hưởng. Không sửa ngày đã thực hiện hoặc bút toán đã ghi sổ.

### 9.4. Ngân hàng đóng cửa đột xuất hoặc hệ thống thanh toán gián đoạn

Đóng cửa đột xuất do sự cố, thiên tai, yêu cầu cơ quan có thẩm quyền hoặc gián đoạn hệ thống không phải lúc nào cũng được xử lý như ngày nghỉ đã biết trước. Ngân hàng phải xác định trạng thái lệnh: chưa nhận, đã nhận nhưng chưa giữ, đã giữ, đã ghi Nợ, đã gửi hoặc đã quyết toán.

Chỉ những lệnh chưa được thực hiện mới có thể dịch sang phiên sau theo quy tắc. Lệnh đã ghi Nợ/gửi ra ngoài phải được tra soát theo mã gốc; không tạo bản sao vào ngày kế tiếp. Khách hàng cần được thông báo về ngày dự kiến mới và tác động đến số dư/phí nếu có.

## 10. Thiếu tiền, retry và xử lý một kỳ bị bỏ lỡ

### 10.1. Thiếu tiền tại ngày đến hạn

Ngân hàng kiểm tra số dư khả dụng tại mốc thực hiện theo thỏa thuận. Nếu không đủ số tiền chuyển cộng phí, xử lý theo chính sách thiếu tiền. Không lấy số dư sổ cái làm căn cứ duy nhất nếu có hold, phong tỏa hoặc số dư tối thiểu.

Nếu khách hàng nạp tiền sau khi lệnh đã bị từ chối, ngân hàng không tự động coi lệnh cũ được thực hiện trừ khi sản phẩm quy định retry. Khách hàng có thể cần lập lệnh mới hoặc xác nhận thực hiện lại.

### 10.2. Quy tắc retry

Nếu thỏa thuận cho phép thử lại, cần quy định:

- Số lần retry tối đa.
- Khoảng cách giữa các lần thử.
- Retry vào ngày lịch hay ngày làm việc kế tiếp.
- Có kiểm tra lại cut-off, lịch nghỉ, số dư và hạn mức không.
- Có giữ tiền giữa các lần thử không.
- Phí áp dụng một lần cho kỳ hay cho mỗi lần thực hiện.
- Khi nào kỳ chuyển sang failed/expired và khách hàng được thông báo.

Retry của cùng kỳ phải giữ cùng định danh kỳ và liên kết các lần thử. Không tạo nhiều lệnh độc lập khiến tài khoản bị trừ nhiều lần khi phản hồi trước chưa rõ.

### 10.3. Một kỳ bị bỏ lỡ không tự động cộng dồn

Nếu kỳ tháng này thất bại, không tự cộng số tiền đó vào kỳ tháng sau trừ khi khách hàng đã chọn cơ chế cộng dồn. Nếu có cộng dồn, phải xác định số tiền kỳ cũ, số tiền kỳ mới, phí, hạn mức và tổng số tiền cần trích. Khách hàng phải biết kỳ nào được thanh toán và kỳ nào còn thiếu.

### 10.4. Giao dịch đã gửi nhưng phản hồi chưa rõ

Nếu lệnh đã được gửi nhưng ngân hàng chưa nhận được phản hồi, không coi đó là thiếu tiền hoặc thất bại. Tra cứu theo mã giao dịch và đối soát bút toán trước khi retry. Nếu giao dịch đã hoàn tất, chỉ cập nhật trạng thái; nếu chưa được gửi, có thể tiếp tục theo quy trình; nếu trạng thái chưa rõ, đưa vào hàng đợi tra soát.

## 11. Tác động đến số dư, hold và bút toán

### 11.1. Tạo lịch chưa làm thay đổi số dư

Khi khách hàng chỉ tạo lịch chuyển tiền trong tương lai và sản phẩm không yêu cầu giữ trước, số dư sổ cái và số dư khả dụng chưa thay đổi. Ngân hàng lưu chỉ thị, ngày đến hạn, quy tắc ngày nghỉ và điều kiện thực hiện.

Nếu sản phẩm giữ tiền ngay khi tạo lịch, số dư sổ cái vẫn có thể không đổi nhưng số dư khả dụng giảm theo số tiền giữ. Cần hiển thị số tiền đang bị giữ và thời hạn giải phóng.

### 11.2. Khi đặt hold

Ví dụ tài khoản A có 50.000.000 VND khả dụng. Lệnh chuyển định kỳ 8.000.000 VND được đặt hold từ ngày tạo:

| Chỉ tiêu | Trước hold | Sau hold |
|---|---:|---:|
| Số dư sổ cái | 50.000.000 VND | 50.000.000 VND |
| Hold cho kỳ chuyển | 0 VND | 8.000.000 VND |
| Số dư khả dụng | 50.000.000 VND | 42.000.000 VND |

Khi ngày thực hiện đến và lệnh ghi Nợ, hold phải được giải phóng/chuyển hóa; không trừ khả dụng thêm lần nữa. Nếu kỳ bị hủy, hold được giải phóng theo điều kiện đã thỏa thuận.

### 11.3. Bút toán khi thực hiện chuyển

Với chuyển khoản nội bộ cùng loại tiền, bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 8.000.000 VND | |
| Tiền gửi phải trả khách hàng B | | 8.000.000 VND |

Với chuyển liên ngân hàng, chân Có có thể là tài khoản clearing/thanh toán phải trả, sau đó đối chiếu với hệ thống thanh toán/Nostro. Ngày ghi Nợ và ngày ghi Có người hưởng có thể khác nhau. Ngày thực hiện theo lịch không được nhầm với ngày quyết toán cuối cùng.

### 11.4. Khi lệnh thất bại trước ghi sổ

Nếu lệnh không đủ tiền hoặc bị từ chối trước ghi sổ, không ghi Nợ nguồn và không ghi Có đích. Nếu đã giữ tiền, giải phóng đúng khoản hold của kỳ đó. Phí chỉ được thu nếu điều khoản cho phép thu trong trường hợp thất bại.

### 11.5. Khi lệnh bị hoàn sau khi đã ghi Nợ

Nếu lệnh đã ghi Nợ và gửi ra ngoài rồi bị trả, ngân hàng chờ xác nhận giá trị hoàn về. Khi nhận được tiền, ghi nhận return và hoàn khách hàng theo số tiền thực nhận, phí và tỷ giá áp dụng. Không hoàn trước chỉ vì ngày xử lý rơi vào ngày nghỉ hoặc lệnh đang pending.

## 12. Đối soát lệnh theo lịch và lô

### 12.1. Dữ liệu cần đối chiếu

Mỗi kỳ chuyển theo lịch cần lưu:

- Mã chỉ thị gốc và mã kỳ thực hiện.
- Ngày đến hạn danh nghĩa, ngày nghỉ, lịch áp dụng và phiên bản lịch.
- Quy tắc dịch ngày, múi giờ, giờ chốt và ngày thực hiện.
- Ngày giá trị, ngày ghi sổ và ngày quyết toán/ghi Có đích.
- Số tiền, loại tiền, phí, tỷ giá và người chịu phí.
- Số dư khả dụng, hold, hạn mức và kết quả phê duyệt.
- Số lần thử, mã retry, trạng thái và lý do thất bại.
- Bút toán Nợ/Có, clearing/Nostro và thông báo khách hàng.

Với lô, bổ sung mã file/lô, tổng số dòng, tổng số tiền, ngày hiệu lực từng dòng, trạng thái chấp nhận/từ chối và tổng kiểm soát.

### 12.2. Đối soát ngày thực hiện

Trong ngày chạy, so sánh danh sách kỳ đến hạn với danh sách lệnh thực sự được đưa vào xử lý. Phát hiện kỳ bị bỏ sót, chạy sớm, chạy muộn, chạy hai lần hoặc áp dụng sai lịch. Mỗi kỳ phải có kết quả cuối hoặc trạng thái pending có người phụ trách.

### 12.3. Đối soát cuối ngày

Đối chiếu tổng lệnh đã thực hiện với bút toán ghi Nợ nguồn, ghi Có đích/clearing, phí và dữ liệu thanh toán. Các lệnh bị từ chối phải không có bút toán cuối cùng hoặc phải có bút toán đảo hợp lệ. Các lệnh chờ ngày làm việc tiếp theo phải giữ đúng kỳ danh nghĩa và ngày thực hiện đã dịch.

Với lô xử lý một phần, đối chiếu từng dòng trước khi đối chiếu tổng. Tổng số tiền file gốc không được coi là tổng đã thanh toán nếu có dòng bị từ chối hoặc chờ xử lý.

### 12.4. Đối soát lịch và kết quả thực tế

Cuối kỳ, kiểm tra các trường hợp ngày nghỉ đã làm thay đổi ngày thực hiện. So sánh lịch phiên bản đã áp dụng với lịch được công bố tại thời điểm đó; xác định mọi sai lệch do cập nhật lịch muộn, múi giờ hoặc cut-off. Không sửa báo cáo lịch sử để làm biến mất sự khác biệt; lập điều chỉnh và lưu lý do.

## 13. Yêu cầu khi tải cao và chạy batch

### 13.1. Độ trễ theo từng mốc

Đo riêng:

- Thời gian tiếp nhận lệnh/file và xác nhận cấu trúc.
- Thời gian xác định ngày đến hạn theo lịch và múi giờ.
- Thời gian kiểm tra tài khoản, số dư, hạn mức và quyền phê duyệt.
- Thời gian đặt hold và cập nhật số dư khả dụng.
- Thời gian xử lý từng dòng, ghi sổ và gửi lệnh thanh toán.
- Thời gian nhận phản hồi, cập nhật trạng thái và đối soát.
- Thời gian xử lý ngoại lệ thiếu tiền, lỗi lịch, timeout và return.

Theo dõi thông lượng đỉnh, p95/p99, tỷ lệ dòng lỗi, thời gian hoàn tất lô, số kỳ pending và tuổi khoản chưa rõ kết quả. Chỉ tiêu phải theo kích thước lô, kênh, tuyến và loại tiền đã cam kết; không đặt một thời gian chung cho mọi batch.

### 13.2. Tính đúng khi nhiều kỳ đến hạn cùng lúc

Nhiều lệnh định kỳ có thể cùng đến hạn sau kỳ nghỉ dài. Khi đó, một tài khoản nguồn có thể bị yêu cầu thực hiện nhiều kỳ/lệnh trong cùng phiên. Ngân hàng phải tính tổng số tiền, phí và hạn mức; kiểm tra/giữ nhất quán để không sử dụng cùng số dư nhiều lần.

Nếu khách hàng có ba lệnh độc lập 4.000.000 VND và khả dụng 10.000.000 VND, không được chấp nhận cả ba dựa trên số dư ban đầu. Quy tắc thứ tự xử lý phải được công bố; tổng hold/ghi Nợ không vượt khả dụng cộng hạn mức hợp lệ.

### 13.3. Chống chạy trùng một kỳ

Một kỳ danh nghĩa chỉ được thực hiện tối đa một lần thành công. Retry cùng mã/kỳ không được tạo thêm hold, ghi Nợ, ghi Có hoặc phí. Hai kỳ khác nhau của cùng chỉ thị là hai giao dịch độc lập, kể cả khi do dịch ngày nghỉ mà rơi vào cùng một ngày thực hiện.

Với file lô, tải lại cùng file/mã lô không được tạo lại các dòng đã hoàn tất. Nếu doanh nghiệp gửi file mới có mã khác nhưng chứa dòng giống nhau, cần đối chiếu mã chỉ thị/dòng và quy tắc chống trùng; không tự động xóa dòng hợp lệ chỉ vì số tiền và người nhận giống nhau.

### 13.4. Trạng thái chưa rõ sau timeout

Nếu batch timeout sau khi gửi, tra cứu mã lô và mã dòng trong sổ giao dịch trước khi gửi lại. Dòng đã ghi sổ chỉ cập nhật phản hồi; dòng chưa xử lý tiếp tục theo trạng thái; dòng chưa rõ được đưa vào hàng đợi đối soát. Không chạy lại toàn bộ file như một lô mới khi chưa xác định các dòng đã thực hiện.

### 13.5. Lịch nghỉ thay đổi và khối lượng dồn

Sau kỳ nghỉ dài, nhiều lệnh có thể dồn vào phiên đầu tiên. Hệ thống cần phân bổ tải nhưng vẫn giữ thứ tự ưu tiên theo sản phẩm, cut-off và quy tắc khách hàng đã chấp thuận. Không trì hoãn tùy tiện lệnh ưu tiên cao hoặc chạy lệnh sau ngày đã cam kết mà không cập nhật trạng thái.

## 14. Hồ sơ và dấu vết kiểm toán

Mỗi chỉ thị và mỗi kỳ thực hiện phải có dữ liệu đủ để giải thích ngày đến hạn, ngày thực hiện và tác động số dư. Tối thiểu lưu:

| Nhóm | Dữ liệu cần lưu |
|---|---|
| Chỉ thị | Mã chỉ thị, loại lệnh, ngày bắt đầu/kết thúc, tần suất, ngày trong tháng/tuần và khách hàng xác nhận |
| Ngày đến hạn | Kỳ danh nghĩa, ngày đến hạn, quy tắc ngày nghỉ, lịch áp dụng và phiên bản lịch |
| Thời gian | Múi giờ, giờ chốt, thời điểm tạo, phê duyệt, tiếp nhận và thực hiện |
| Tuyến | Ngân hàng gửi/nhận, hệ thống thanh toán, loại tiền và lịch đối tác |
| Tài chính | Số tiền, phí, tỷ giá, số dư khả dụng, hold, hạn mức và ngày giá trị |
| Thực hiện | Mã kỳ, mã giao dịch, số lần thử, trạng thái, bút toán và phản hồi |
| Batch | Mã file/lô, tổng dòng, tổng tiền, từng dòng, lỗi, chấp nhận một phần và tổng kiểm soát |
| Thay đổi | Lịch nghỉ mới, thay đổi giờ chốt, sửa ngày, hủy, phê duyệt và thông báo khách hàng |
| Đối soát | Kết quả Nợ/Có, clearing/settlement, return, khoản pending và người xử lý |

Không ghi đè ngày đến hạn danh nghĩa bằng ngày thực hiện sau dịch. Không xóa kỳ bị bỏ qua hoặc bị từ chối. Mọi lần sửa lịch, đổi múi giờ, thay đổi cut-off hoặc điều chỉnh ngày giá trị phải có lịch sử trước/sau và người phê duyệt.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngày nghỉ, giờ chốt và quy tắc thực hiện được áp dụng nhất quán. Lịch, múi giờ, cut-off, quy tắc Following/Preceding/Modified Following, phí và retry phải được cấu hình theo hợp đồng/sản phẩm cụ thể.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-SBT-DATE-01 | Tạo lệnh định kỳ ngày 15 hằng tháng | Lưu ngày đến hạn danh nghĩa riêng cho từng kỳ |
| BANK-SBT-DATE-02 | Ngày đến hạn là ngày làm việc theo lịch ngân hàng gửi | Xử lý theo giờ chốt và điều kiện sản phẩm |
| BANK-SBT-DATE-03 | Ngày đến hạn rơi vào ngày nghỉ, quy tắc Following | Dịch sang ngày làm việc kế tiếp theo đúng lịch áp dụng |
| BANK-SBT-DATE-04 | Ngày đến hạn rơi vào ngày nghỉ, quy tắc Preceding | Dịch về ngày làm việc liền trước; thông báo khả năng trích sớm |
| BANK-SBT-DATE-05 | Following làm ngày thực hiện sang tháng kế tiếp, quy tắc Modified Following | Chuyển về ngày làm việc liền trước trong tháng đến hạn |
| BANK-SBT-DATE-06 | Quy tắc Skip áp dụng cho ngày nghỉ | Bỏ đúng kỳ theo thỏa thuận; không tự cộng vào kỳ kế tiếp |
| BANK-SBT-DATE-07 | Ngày đến hạn không làm việc nhưng hợp đồng quy định phiên xử lý tiếp theo | Giữ ngày yêu cầu và lưu ngày thực hiện/giá trị thực tế riêng |
| BANK-SBT-DATE-08 | Ngày ngân hàng gửi làm việc nhưng hệ thống thanh toán nghỉ | Không giả định có thể settlement trong ngày; dịch theo lịch tuyến |
| BANK-SBT-DATE-09 | Ngày ngân hàng nhận nghỉ nhưng ngân hàng gửi và clearing hoạt động | Hiển thị đúng ngày xử lý của ngân hàng gửi và ngày dự kiến ghi Có; không hứa nhận ngay |
| BANK-SBT-DATE-10 | Lệnh tạo trước cut-off nhưng đủ phê duyệt sau cut-off | Xếp vào phiên/ngày kế tiếp nếu điều khoản lấy mốc đủ phê duyệt |
| BANK-SBT-DATE-11 | Lệnh tạo sau cut-off | Áp dụng ngày/phiên kế tiếp và thông báo ngày dự kiến mới |
| BANK-SBT-DATE-12 | Lệnh quốc tế dùng múi giờ của tuyến được thỏa thuận | Tính cut-off và ngày đến hạn theo đúng múi giờ; lưu offset/múi giờ |
| BANK-SBT-DATE-13 | Tuyến quốc tế đi qua thời điểm DST thay đổi | Giữ đúng quy tắc giờ địa phương hoặc UTC đã thỏa thuận |
| BANK-SBT-DATE-14 | Lịch nghỉ được cập nhật sau khi lập lệnh | Áp dụng theo điều khoản; lưu phiên bản lịch và thông báo nếu ngày thực hiện thay đổi |
| BANK-SBT-DATE-15 | Ngày 31 hằng tháng, tháng không có ngày 31 | Xử lý theo quy tắc đã chọn (ngày cuối tháng/skip/khác); không tự suy đoán |
| BANK-SBT-DATE-16 | Ngày 29 hằng tháng trong tháng Hai | Áp dụng đúng quy tắc ngày không tồn tại và năm nhuận |
| BANK-SBT-DATE-17 | Lệnh chọn ngày cuối tháng | Xác định ngày lịch cuối tháng, sau đó áp dụng quy tắc ngày nghỉ |
| BANK-SBT-DATE-18 | Lệnh chọn ngày làm việc cuối tháng | Tính ngày làm việc cuối cùng theo lịch và phiên bản lịch áp dụng |
| BANK-SBT-DATE-19 | Ngày 31/01 được Following sang 01/02 | Kỳ vẫn thuộc tháng danh nghĩa 01; không tạo kỳ tháng 01 trùng |
| BANK-SBT-DATE-20 | Kỳ tháng 02 đến hạn 28/02 sau khi kỳ tháng 01 đã dịch sang 01/02 | Hai kỳ có mã riêng và được xử lý theo quy tắc; không gộp/bỏ kỳ |
| BANK-SBT-DATE-21 | Lệnh hẹn ngày không giữ tiền khi tạo | Số dư không đổi đến thời điểm kiểm tra/giữ theo thỏa thuận |
| BANK-SBT-DATE-22 | Lệnh hẹn ngày giữ tiền ngay khi tạo | Ledger không đổi; khả dụng giảm đúng số tiền hold và được giải phóng đúng hạn nếu hủy |
| BANK-SBT-DATE-23 | Số dư khả dụng thiếu vào ngày thực hiện | Xử lý fail/retry/skip theo thỏa thuận; không tự tạo thấu chi hoặc ghi nợ một phần |
| BANK-SBT-DATE-24 | Retry của cùng kỳ sau timeout | Tra cứu mã kỳ gốc; không tạo hold, ghi Nợ, ghi Có hoặc phí lần hai |
| BANK-SBT-DATE-25 | Hai kỳ khác nhau do dịch ngày rơi vào cùng ngày thực hiện | Mỗi kỳ có định danh riêng; tổng tiền được kiểm tra với số dư/hạn mức |
| BANK-SBT-DATE-26 | File lô nhận trước cut-off và hợp lệ | Ghi nhận ngày nhận file, ngày hiệu lực và tổng kiểm soát |
| BANK-SBT-DATE-27 | File lô nhận sau cut-off | Xếp ngày/phiên tiếp theo theo điều khoản; không giả nhận đúng hạn |
| BANK-SBT-DATE-28 | Lô có chính sách partial acceptance và một dòng lỗi | Dòng hợp lệ xử lý; dòng lỗi có trạng thái/lý do riêng; báo cáo tổng chính xác |
| BANK-SBT-DATE-29 | Lô có chính sách all-or-nothing và một dòng lỗi trước ghi sổ | Từ chối toàn lô theo quy tắc; không ghi sổ một phần |
| BANK-SBT-DATE-30 | Cùng file/mã lô được tải lại sau timeout | Tra cứu trạng thái gốc; không thực hiện lại các dòng đã hoàn tất |
| BANK-SBT-DATE-31 | Hai file mã khác nhau có dòng cùng người nhận/số tiền | Kiểm tra mã chỉ thị/dòng và xác thực; không tự loại lệnh độc lập hợp lệ |
| BANK-SBT-DATE-32 | Tỷ giá lệnh ngoại tệ được chốt tại ngày thực hiện | Dùng tỷ giá đúng ngày thực hiện đã dịch và yêu cầu xác nhận nếu điều khoản quy định |
| BANK-SBT-DATE-33 | Báo giá ngoại tệ cố định hết hạn trước ngày thực hiện | Xử lý theo điều khoản hết hạn; không âm thầm dùng tỷ giá mới |
| BANK-SBT-DATE-34 | Ngân hàng đóng cửa đột xuất khi lệnh đã ghi Nợ/gửi đi | Tra cứu giao dịch gốc; không tạo lệnh mới vào phiên sau |
| BANK-SBT-DATE-35 | Đối soát cuối ngày lệnh theo lịch | Khớp kỳ danh nghĩa, ngày thực hiện, hold, Nợ/Có, phí và trạng thái thanh toán |
| BANK-SBT-DATE-36 | Tải batch đạt đỉnh đã thống nhất sau kỳ nghỉ dài | Đạt p95/p99 theo từng chặng; không bỏ sót, chạy trùng hoặc vượt số dư |
| BANK-SBT-DATE-37 | Tra cứu lịch sử một kỳ đã dịch ngày nghỉ | Tái dựng được ngày gốc, lịch/phiên bản, quy tắc, ngày thực hiện và ngày giá trị |
| BANK-SBT-DATE-38 | Khách hàng sửa quy tắc ngày nghỉ sau cut-off kỳ hiện tại | Thay đổi có hiệu lực đúng kỳ đã thông báo; không sửa hồi tố kỳ đã xử lý |

### Ví dụ kiểm tra tổng hợp

Doanh nghiệp A lập chỉ thị chuyển 8.000.000 VND vào tài khoản B vào ngày 31 hằng tháng. Hợp đồng quy định nếu tháng không có ngày 31 thì dùng ngày cuối tháng; nếu ngày đến hạn là ngày nghỉ thì áp dụng Following. Ngân hàng giữ tiền vào ngày thực hiện, không giữ từ lúc tạo chỉ thị. Ngân hàng gửi có giờ chốt 16:00; lệnh phải được phê duyệt đầy đủ trước giờ chốt. Kỳ tháng 1 có ngày 31 rơi vào ngày nghỉ; ngày làm việc kế tiếp là 01/02. Kỳ tháng 2 có ngày đến hạn 28/02 và là ngày làm việc. Giả định tài khoản A đủ tiền cho cả hai kỳ và tài khoản B được phép nhận.

Kết quả cần quan sát:

1. Kỳ tháng 1 giữ ngày đến hạn danh nghĩa 31/01, được dịch sang ngày thực hiện 01/02 theo Following; mã kỳ vẫn thuộc tháng 1.
2. Kỳ tháng 2 có ngày đến hạn 28/02, giữ mã kỳ riêng; không bị coi là trùng kỳ tháng 1 chỉ vì kỳ tháng 1 đã thực hiện trong tháng 2.
3. Trước giờ chốt 16:00 ngày 01/02, nếu lệnh tháng 1 đã đủ phê duyệt và các điều kiện khác đạt, ngân hàng kiểm tra số dư khả dụng rồi giữ 8.000.000 VND và thực hiện. Nếu phê duyệt hoàn tất sau 16:00, xử lý sang phiên/ngày tiếp theo theo điều khoản.
4. Việc tạo chỉ thị ban đầu không làm giảm số dư khả dụng vì sản phẩm không giữ tiền trước ngày thực hiện.
5. Nếu lệnh tháng 1 đã ghi Nợ nhưng phản hồi bị timeout, tra cứu cùng mã kỳ; không ghi Nợ lại. Kỳ tháng 2 vẫn là một chỉ thị độc lập.
6. Nếu kỳ tháng 1 thất bại do thiếu tiền, không tự cộng 8.000.000 VND vào kỳ tháng 2 trừ khi hợp đồng có cơ chế cộng dồn được khách hàng chấp thuận.
7. Đối soát thể hiện hai kỳ danh nghĩa, hai mã thực hiện, lịch nghỉ và ngày thực hiện đã áp dụng, kết quả phê duyệt, hold, bút toán và trạng thái riêng.

Khi nghiệm thu, cần kiểm tra điều khoản lịch, phiên bản lịch nghỉ, múi giờ, cut-off, ngày đến hạn danh nghĩa, ngày thực hiện, số dư khả dụng, thời điểm hold, bút toán, retry và báo cáo từng kỳ. Chỉ xác nhận lệnh chạy đúng ngày thực tế mà không truy được ngày danh nghĩa và quy tắc dịch ngày là chưa đủ.
