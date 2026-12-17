# Thời điểm trích tiền theo từng phương thức chuyển

Thời điểm khách hàng tạo lệnh chuyển tiền, thời điểm ngân hàng giữ chỗ, thời điểm ghi nợ tài khoản và thời điểm ngân hàng thụ hưởng ghi có là các mốc khác nhau. Một lệnh có thể đã làm giảm số dư khả dụng nhưng chưa làm thay đổi số dư sổ cái; cũng có thể đã ghi nợ tài khoản người chuyển trong khi tiền vẫn đang được xử lý giữa các ngân hàng. Vì vậy, khi phân tích “trích tiền lúc nào”, phải xác định rõ đang nói đến giữ chỗ, ghi nợ thực tế hay quyết toán.

Quy tắc cụ thể phụ thuộc phương thức chuyển, hệ thống thanh toán, giờ chốt, điều khoản sản phẩm và chính sách ngân hàng. Không có một thời điểm trích tiền duy nhất áp dụng cho mọi giao dịch. Ngân hàng phải công bố thời điểm ghi nợ và cách xử lý khi lệnh bị từ chối, bị hủy hoặc chưa rõ kết quả; đồng thời bảo đảm khách hàng không bị trừ tiền hai lần khi gửi lại cùng một yêu cầu.

## 1. Các mốc thời gian của một lệnh chuyển tiền

| Mốc | Ý nghĩa nghiệp vụ | Tác động thông thường đến tài khoản người chuyển |
|---|---|---|
| Tạo lệnh | Khách hàng nhập người nhận, số tiền, nội dung và xác nhận ý định chuyển. | Chưa thay đổi số dư nếu chưa có bước giữ chỗ hoặc ghi nợ. |
| Tiếp nhận | Ngân hàng nhận được yêu cầu và cấp mã tham chiếu. | Chưa nhất thiết thay đổi số dư; có thể bắt đầu kiểm tra điều kiện. |
| Kiểm tra hợp lệ | Kiểm tra tài khoản, số dư khả dụng, hạn mức, người lập/duyệt, người nhận và tuân thủ. | Có thể từ chối trước khi giữ chỗ hoặc ghi nợ. |
| Giữ chỗ (hold/reservation) | Dành riêng số tiền dự kiến chuyển và có thể cả phí để tránh khách hàng sử dụng cùng số tiền cho lệnh khác. | Số dư sổ cái thường chưa đổi; số dư khả dụng giảm. |
| Ghi nợ (debit posting) | Bút toán ghi nợ được ghi vào tài khoản người chuyển. | Số dư sổ cái giảm; khoản giữ tương ứng được tiêu thụ hoặc giải phóng để tránh trừ hai lần. |
| Gửi lệnh ra hệ thống thanh toán | Ngân hàng gửi thông điệp/lệnh sang hệ thống hoặc ngân hàng tiếp theo. | Không tự tạo thêm lần ghi nợ nếu đã ghi nợ ở bước trước. |
| Bù trừ/quyết toán | Nghĩa vụ giữa các ngân hàng được xác định và thanh toán theo cơ chế của hệ thống. | Có thể không làm thay đổi thêm tài khoản khách hàng nếu đã ghi nợ trước đó. |
| Ghi có người thụ hưởng | Ngân hàng nhận ghi có tài khoản người nhận. | Không nhất thiết trùng thời điểm ghi nợ tài khoản người chuyển. |
| Hoàn trả/đảo giao dịch | Lệnh bị trả lại hoặc giao dịch được đảo theo kết quả cuối. | Ghi có lại tài khoản người chuyển hoặc giải phóng khoản giữ tùy trạng thái trước đó. |

Ngày khách hàng lập lệnh không mặc nhiên là ngày hạch toán. Ngày hạch toán không mặc nhiên là ngày giá trị. Với lệnh lập sau giờ chốt hoặc vào ngày nghỉ, ngân hàng phải áp dụng lịch xử lý và quy tắc ngày giá trị của phương thức thanh toán tương ứng.

## 2. Phân biệt giữ chỗ và trích tiền thực tế

Giữ chỗ là biện pháp hạn chế sử dụng tiền; ghi nợ là bút toán làm giảm số dư sổ cái. Hai sự kiện có thể xảy ra ở các thời điểm khác nhau.

| Thuộc tính | Giữ chỗ | Ghi nợ thực tế |
|---|---|---|
| Số dư sổ cái | Thông thường không đổi. | Giảm theo số tiền ghi nợ. |
| Số dư khả dụng | Giảm theo số tiền giữ. | Giảm do số dư sổ cái giảm; khoản giữ liên quan phải được tiêu thụ/giải phóng tương ứng. |
| Bản chất | Bảo đảm tiền còn dành cho lệnh đang xử lý. | Ghi nhận tài khoản khách hàng đã bị trích tiền. |
| Khi lệnh thất bại trước ghi nợ | Giải phóng khoản giữ sau khi có kết quả đủ căn cứ. | Không cần hoàn bút toán nếu chưa ghi nợ. |
| Khi lệnh thất bại sau ghi nợ | Không chỉ giải phóng giữ chỗ; phải xử lý bút toán hoàn/đảo hoặc ghi có lại. | Cần bút toán có tham chiếu giao dịch gốc và ngày giá trị phù hợp. |

Ví dụ, tài khoản có số dư sổ cái 50.000.000 đồng. Khách hàng tạo lệnh chuyển 20.000.000 đồng, phí 5.000 đồng. Nếu ngân hàng giữ chỗ tổng cộng 20.005.000 đồng, số dư sổ cái vẫn là 50.000.000 đồng, còn số dư khả dụng giảm còn 29.995.000 đồng. Khi ghi nợ thành công, số dư sổ cái giảm còn 29.995.000 đồng và khoản giữ được tất toán. Không được vừa giảm số dư sổ cái 20.005.000 đồng vừa tiếp tục trừ khoản giữ 20.005.000 đồng khỏi số dư khả dụng.

Nếu ngân hàng ghi nợ ngay khi chấp nhận lệnh, không cần giữ thêm cùng số tiền như một khoản hạn chế thứ hai. Nếu cần giữ chỗ trước, khi ghi nợ phải chuyển trạng thái khoản giữ sang đã tiêu thụ/đã tất toán trong cùng kết quả nghiệp vụ.

## 3. Thời điểm trích tiền theo từng phương thức chuyển

### 3.1. Chuyển khoản nội bộ cùng ngân hàng

Chuyển nội bộ là giao dịch giữa hai tài khoản được quản lý trong cùng ngân hàng. Do ngân hàng kiểm soát cả tài khoản nguồn và tài khoản đích, bút toán ghi nợ và ghi có thường được xử lý trong cùng một quy trình nghiệp vụ hoặc cùng thời điểm cam kết của ngân hàng.

Các cách triển khai phổ biến:

- **Ghi nợ và ghi có ngay khi lệnh được chấp nhận:** sau khi kiểm tra số dư, hạn mức và quyền, ngân hàng ghi nợ tài khoản nguồn và ghi có tài khoản đích. Hai bút toán phải cùng thuộc một giao dịch và không để một phía hoàn tất còn phía kia mất dấu.
- **Giữ chỗ khi chờ phê duyệt:** với tài khoản tổ chức có người lập/người duyệt, ngân hàng có thể giữ tiền sau khi lệnh được lập hoặc khi lệnh vào trạng thái chờ duyệt. Ghi nợ thực tế diễn ra sau khi đủ phê duyệt và lệnh được thực hiện.
- **Ghi nợ sau phê duyệt:** một số quy trình không giữ tiền khi lệnh mới được lập; đến thời điểm người duyệt xác nhận, ngân hàng kiểm tra lại số dư khả dụng rồi mới ghi nợ. Lệnh chờ không được coi là đã trích tiền.

Thời điểm ghi có tài khoản đích có thể cùng thời điểm ghi nợ hoặc theo thứ tự xử lý nội bộ. Nếu tài khoản đích bị hạn chế nhận tiền, ngân hàng phải xử lý trạng thái ngoại lệ theo chính sách; không để tài khoản nguồn bị ghi nợ vĩnh viễn mà không có khoản phải trả hoặc quy trình hoàn trả rõ ràng.

### 3.2. Chuyển liên ngân hàng nhanh/24-7

Với phương thức chuyển nhanh, lệnh thường được xử lý gần thời gian thực và có thể hoạt động ngoài giờ hành chính theo phạm vi dịch vụ. Tuy nhiên, “nhanh” không đồng nghĩa mọi ngân hàng đều ghi nợ ở cùng một bước. Ngân hàng có thể:

- Giữ chỗ tiền và phí khi tiếp nhận lệnh, sau đó ghi nợ khi hệ thống thanh toán chấp nhận/hoàn tất theo quy tắc.
- Ghi nợ ngay sau khi kiểm tra và chấp nhận lệnh gửi đi, rồi theo dõi trạng thái quyết toán và ghi có người nhận.
- Chỉ ghi nợ sau khi nhận được kết quả xác nhận thành công từ hệ thống/đối tác nếu mô hình dịch vụ và quy tắc thanh toán cho phép.

Điểm kiểm soát quan trọng là thời điểm ngân hàng cam kết thực hiện lệnh và thời điểm lệnh trở nên không thể hủy theo quy tắc của hệ thống thanh toán. Nếu đã ghi nợ, khách hàng phải được thấy trạng thái đang xử lý/đã gửi/đã hoàn tất tương ứng; không được hiểu “đã ghi nợ” là người nhận chắc chắn đã ghi có nếu chưa có xác nhận cuối.

Nếu hệ thống trả timeout sau khi lệnh đã được chấp nhận, ngân hàng phải tra cứu mã lệnh gốc trước khi gửi lại. Không được tạo một lệnh mới chỉ vì ứng dụng chưa nhận được phản hồi.

### 3.3. Chuyển liên ngân hàng qua bù trừ theo lô

Một số phương thức chuyển tiền xử lý theo phiên hoặc lô bù trừ. Lệnh có thể được tiếp nhận trong ngày nhưng chỉ gửi/được quyết toán tại một phiên xử lý sau đó. Thời điểm trích tiền có thể theo một trong các chính sách:

1. **Giữ chỗ ngay khi nhận lệnh:** số dư khả dụng giảm ngay; ghi nợ thực tế khi lệnh được đưa vào phiên hoặc khi có kết quả theo quy tắc.
2. **Ghi nợ ngay khi chấp nhận lệnh:** số dư sổ cái giảm ngay, dù ngân hàng thụ hưởng có thể chỉ nhận tiền sau phiên bù trừ.
3. **Ghi nợ tại thời điểm xử lý phiên:** ngân hàng kiểm tra lại số dư và hạn mức ở thời điểm chạy phiên rồi mới ghi nợ. Nếu không đủ tiền, lệnh bị từ chối hoặc chuyển trạng thái theo quy tắc đã công bố.

Không có quy tắc chung rằng chuyển theo lô luôn trừ tiền ngay hoặc luôn trừ vào cuối ngày. Ngân hàng phải quy định rõ lệnh chờ phiên có giữ chỗ không, khách hàng có thể hủy đến thời điểm nào, thời điểm kiểm tra lại số dư và điều kiện ghi nợ. Nếu không giữ chỗ, khách hàng có thể sử dụng số tiền trước phiên; vì vậy ngân hàng cần kiểm tra lại khả năng thanh toán ở thời điểm thực hiện.

### 3.4. Lệnh chuyển định kỳ và lệnh chuyển theo ngày tương lai

Với lệnh lập trước cho một ngày trong tương lai, ngày lập lệnh không phải ngày trích tiền trừ khi hợp đồng quy định giữ tiền ngay khi tạo lệnh.

- **Không giữ chỗ khi lập lịch:** ngân hàng lưu lịch và chỉ kiểm tra số dư, hạn mức, quyền phê duyệt vào ngày thực hiện. Ghi nợ khi lệnh đến hạn và được chấp nhận.
- **Giữ chỗ trước ngày thực hiện:** ngân hàng dành riêng tiền theo thời điểm đã thỏa thuận; số dư khả dụng giảm từ lúc giữ chỗ, nhưng số dư sổ cái chỉ giảm khi ghi nợ.
- **Thu định kỳ tự động:** mỗi kỳ là một lần thực hiện theo lịch. Ngân hàng kiểm tra trạng thái ủy quyền, số dư khả dụng, hạn mức, ngày nghỉ và điều kiện thu tại từng kỳ.

Nếu đến ngày thực hiện tài khoản không đủ số dư, ngân hàng phải áp dụng chính sách đã công bố: từ chối kỳ đó, thử lại trong khoảng thời gian cho phép, chuyển sang trạng thái chờ hoặc hủy lịch. Không tự tạo nhiều lệnh độc lập cho cùng một kỳ chỉ vì lần thu đầu chưa có phản hồi.

### 3.5. Chuyển tiền quốc tế

Chuyển quốc tế có thể đi qua một hoặc nhiều ngân hàng trung gian và tài khoản đại lý. Thời điểm trích tiền từ khách hàng thường tách biệt với thời điểm ngân hàng trung gian quyết toán và thời điểm ngân hàng thụ hưởng ghi có.

Ngân hàng gửi có thể giữ chỗ hoặc ghi nợ khi lệnh được chấp nhận sau kiểm tra hồ sơ, ngoại hối, tuân thủ, hạn mức và phí. Sau đó, lệnh được chuyển qua mạng thanh toán và các ngân hàng trung gian. Việc một ngân hàng trung gian đã nhận thông điệp không chứng minh người thụ hưởng đã được ghi có.

Nếu lệnh bị trả lại sau khi tài khoản khách hàng đã bị ghi nợ, ngân hàng chỉ ghi có lại khi có căn cứ về kết quả hoàn trả/thu hồi hoặc xác nhận thanh toán cuối. Số tiền hoàn có thể khác số tiền ban đầu do phí trung gian, phí ngân hàng nhận và tỷ giá. Các khoản chênh lệch phải được giải thích theo từng đồng tiền và chứng từ.

## 4. Bảng so sánh thời điểm trích tiền

| Phương thức | Thời điểm giữ chỗ có thể áp dụng | Thời điểm ghi nợ thường được thiết kế | Mốc xác nhận ở phía nhận |
|---|---|---|---|
| Nội bộ cùng ngân hàng | Khi lập lệnh chờ duyệt hoặc không cần giữ nếu xử lý tức thời. | Khi lệnh được chấp nhận/thực hiện; có thể sau phê duyệt. | Thường ghi có trong cùng quy trình nội bộ. |
| Liên ngân hàng nhanh | Khi tiếp nhận hoặc trước khi gửi lệnh. | Khi chấp nhận gửi đi, khi hệ thống xác nhận hoặc theo mô hình của ngân hàng. | Xác nhận từ hệ thống/ngân hàng nhận; cần phân biệt chấp nhận lệnh và ghi có cuối. |
| Bù trừ theo lô | Có thể giữ ngay khi nhận lệnh để bảo đảm tiền. | Khi chấp nhận lệnh, khi đưa vào phiên hoặc khi xử lý phiên tùy chính sách. | Sau phiên bù trừ/quyết toán và xử lý tại ngân hàng nhận. |
| Lệnh tương lai/định kỳ | Không giữ khi lập lịch hoặc giữ trước theo thỏa thuận. | Vào ngày thực hiện sau khi kiểm tra lại điều kiện; hoặc khi khoản giữ được chuyển thành ghi nợ. | Sau khi lệnh của kỳ đó được xử lý qua phương thức thanh toán tương ứng. |
| Quốc tế | Có thể giữ tiền và phí khi kiểm tra/đợi phê duyệt. | Khi lệnh được chấp nhận gửi đi hoặc theo chính sách ghi nợ của ngân hàng gửi. | Sau các chặng trung gian và khi ngân hàng thụ hưởng ghi có. |

Bảng trên mô tả các mô hình nghiệp vụ có thể gặp, không thay thế điều khoản của ngân hàng hoặc quy tắc hệ thống thanh toán cụ thể. Tài liệu sản phẩm phải chỉ ra mô hình đang áp dụng, không chỉ ghi chung “trừ tiền khi chuyển thành công”.

## 5. Kiểm tra số dư khả dụng và hạn mức tại thời điểm trích tiền

Trước khi giữ chỗ hoặc ghi nợ, ngân hàng cần xác định số dư khả dụng theo quy tắc tài khoản. Cách diễn đạt khái quát:

```text
Số dư khả dụng
  = Số dư sổ cái
  - Khoản giữ chỗ còn hiệu lực
  - Khoản phong tỏa/giới hạn ghi nợ
  + Hạn mức thấu chi còn được phép sử dụng
```

Phải tránh trừ trùng khoản giữ đã được chuyển thành bút toán ghi nợ. Nếu lệnh yêu cầu chuyển 10 triệu và phí 5.000 đồng, ngân hàng cần xác định có kiểm tra đủ 10.005.000 đồng hay thu phí riêng theo một thời điểm khác. Không được chỉ kiểm tra đủ tiền chuyển rồi để tài khoản âm do phí bắt buộc.

Ngoài số dư, cần kiểm tra:

- Hạn mức giao dịch theo ngày, theo lần, theo kênh, theo người dùng và theo khách hàng.
- Hạn mức chuyển nội bộ/liên ngân hàng/quốc tế và hạn mức theo loại tiền.
- Quyền lập lệnh, quyền duyệt và nguyên tắc hai người kiểm soát đối với tài khoản tổ chức.
- Trạng thái tài khoản nguồn, thẻ/kênh xác thực và các lệnh đang chờ.
- Khoản giữ hoặc phong tỏa khác có ưu tiên hoặc phạm vi ngăn ghi nợ.
- Hạn mức tín dụng/thấu chi còn lại nếu sản phẩm cho phép dùng nguồn tín dụng.

Hạn mức có thể được giữ chỗ khi lệnh được chấp nhận để tránh nhiều lệnh đồng thời cùng sử dụng một phần hạn mức. Khi lệnh bị từ chối/hủy, phần hạn mức giữ phải được giải phóng; khi giao dịch hoàn tất, hạn mức được tiêu thụ hoặc cập nhật theo quy tắc. Không giải phóng hạn mức chỉ vì ứng dụng timeout nếu lệnh gốc vẫn đang xử lý.

## 6. Ảnh hưởng của thời điểm trích tiền đến số dư và bút toán

Giả sử tài khoản có số dư sổ cái 80.000.000 đồng. Khách hàng chuyển 25.000.000 đồng, phí 5.000 đồng. Không có thấu chi hay hạn chế khác.

| Giai đoạn | Số dư sổ cái | Khoản giữ | Số dư khả dụng | Diễn giải |
|---|---:|---:|---:|---|
| Trước khi lập lệnh | 80.000.000 | 0 | 80.000.000 | Chưa có giao dịch. |
| Sau khi giữ 25.005.000 | 80.000.000 | 25.005.000 | 54.995.000 | Tiền chưa bị ghi nợ sổ cái nhưng không thể dùng cho lệnh khác. |
| Sau khi ghi nợ và tiêu thụ khoản giữ | 54.995.000 | 0 | 54.995.000 | Ghi nợ 25 triệu và phí 5 nghìn; khoản giữ không được trừ thêm. |
| Nếu lệnh thất bại trước khi ghi nợ | 80.000.000 | 0 | 80.000.000 | Chỉ giải phóng khoản giữ khi có kết quả thất bại/hủy hợp lệ. |
| Nếu lệnh thất bại sau khi ghi nợ | 54.995.000 trước hoàn | 0 | 54.995.000 trước hoàn | Cần bút toán hoàn/đảo theo kết quả; khi ghi có lại, số dư tăng tương ứng. |

Với chuyển nội bộ, ngân hàng thường ghi nợ tài khoản nguồn và ghi có tài khoản đích theo cùng giao dịch nội bộ. Với chuyển liên ngân hàng, ghi nợ khách hàng có thể đi trước quyết toán và ghi có phía nhận; ngân hàng theo dõi khoản phải thanh toán/đang chuyển trong các tài khoản kế toán phù hợp. Cấu trúc tài khoản đối ứng phụ thuộc hệ thống kế toán của ngân hàng, nhưng bút toán khách hàng phải liên kết với mã lệnh và trạng thái thanh toán.

Phí nên được thể hiện thành khoản riêng hoặc trường phí riêng để khách hàng hiểu tổng số tiền bị trích. Nếu phí được thu khi lệnh được gửi, còn tiền chuyển được ghi nợ sau, trạng thái và bút toán phải phân biệt hai sự kiện; không được thu phí hoàn tất khi điều kiện phát sinh phí chưa xảy ra.

## 7. Ngày hạch toán, ngày giá trị, giờ chốt và ngày nghỉ

Thời điểm trích tiền còn liên quan đến ngày nghiệp vụ:

- **Ngày lập lệnh:** ngày khách hàng tạo/xác nhận lệnh.
- **Ngày tiếp nhận:** ngày ngân hàng nhận yêu cầu hợp lệ.
- **Ngày hạch toán:** ngày bút toán ghi nợ xuất hiện trên sổ tài khoản.
- **Ngày giá trị:** ngày có hiệu lực cho tính lãi hoặc nghĩa vụ theo quy tắc sản phẩm.
- **Ngày thanh toán/quyết toán:** ngày nghĩa vụ giữa các ngân hàng được hoàn tất theo phương thức thanh toán.
- **Ngày ghi có người thụ hưởng:** ngày ngân hàng nhận ghi có tài khoản đích.

Một lệnh lập tối thứ Sáu sau giờ chốt có thể được tiếp nhận ngay nhưng chỉ xử lý vào phiên tiếp theo. Với chuyển nhanh 24/7, dịch vụ có thể tiếp nhận ngoài giờ nhưng vẫn có trường hợp ngân hàng nhận bảo trì, tài khoản đích không hợp lệ hoặc giao dịch bị kiểm tra bổ sung. Với chuyển theo lô, ngày thanh toán phụ thuộc phiên bù trừ. Với chuyển quốc tế, lịch làm việc của các ngân hàng trung gian và đồng tiền liên quan có thể làm thời điểm ghi có chậm hơn.

Ngân hàng phải nêu rõ khi nào tài khoản bị ghi nợ và ngày giá trị áp dụng. Nếu bút toán ghi nợ ngày hôm nay nhưng ngày giá trị là ngày khác, sao kê cần hiển thị đủ thông tin để giải thích lãi và số dư theo ngày. Không dùng ngày khách hàng bấm gửi làm ngày giá trị mặc định cho mọi phương thức.

## 8. Trạng thái lệnh và quyền hủy

| Trạng thái | Ý nghĩa | Có thể hủy không? |
|---|---|---|
| Draft/Chưa gửi | Khách hàng chưa xác nhận lệnh cuối cùng. | Có thể sửa/xóa theo chức năng kênh. |
| Received/Đã tiếp nhận | Ngân hàng đã nhận lệnh và cấp mã. | Có thể hủy nếu chưa cam kết thực hiện và quy tắc cho phép. |
| Pending Approval/Chờ duyệt | Đang chờ người có quyền phê duyệt. | Thường có thể hủy theo quyền và quy trình; nếu đã giữ tiền thì phải giải phóng khi hủy hợp lệ. |
| Reserved/Đã giữ tiền | Tiền được dành riêng cho lệnh. | Có thể hủy trước mốc không thể hủy nếu phương thức cho phép; phải giải phóng giữ. |
| Debited/Đã ghi nợ | Bút toán ghi nợ đã được ghi sổ. | Không được coi như chưa chuyển; cần lệnh hủy/thu hồi/hoàn trả theo quy tắc. |
| Submitted/Sent/Đã gửi | Lệnh đã được chuyển sang hệ thống hoặc ngân hàng tiếp theo. | Tùy phương thức và trạng thái; có thể phải gửi yêu cầu recall, không bảo đảm thu hồi được. |
| Clearing/Settlement Pending | Đang bù trừ hoặc chờ quyết toán. | Theo quy tắc hệ thống; không tự giải phóng tiền nếu lệnh vẫn có khả năng hoàn tất. |
| Completed/Đã hoàn tất | Kết quả cuối đã được xác nhận theo định nghĩa dịch vụ. | Thông thường không hủy trực tiếp; xử lý hoàn tiền/thu hồi riêng. |
| Rejected/Returned | Bị từ chối hoặc trả lại. | Xử lý giải phóng giữ hoặc ghi có hoàn lại tùy việc đã ghi nợ hay chưa. |
| Unknown/Pending Investigation | Chưa có kết quả cuối đáng tin cậy. | Không gửi lệnh mới hoặc hoàn tiền chỉ dựa trên timeout; cần tra cứu và đối soát. |

Mốc không thể hủy phụ thuộc hệ thống thanh toán. Khách hàng có thể hủy lệnh khi ngân hàng chưa gửi ra ngoài; sau khi đã gửi, yêu cầu thu hồi có thể cần ngân hàng nhận đồng ý hoặc phụ thuộc tiền đã ghi có hay chưa. Giao diện phải mô tả đúng khả năng hủy thay vì luôn hiển thị nút “Hủy” cho mọi trạng thái.

## 9. Phê duyệt và thời điểm kiểm tra lại điều kiện

Đối với tài khoản tổ chức, một lệnh có thể do người A lập, người B kiểm soát và người C phê duyệt. Cần xác định số dư và hạn mức được kiểm tra tại thời điểm nào:

- Khi lập lệnh để cảnh báo sớm.
- Khi lệnh được đưa vào hàng chờ duyệt.
- Khi người có thẩm quyền phê duyệt.
- Ngay trước khi giữ chỗ hoặc ghi nợ.
- Ngay trước khi gửi ra hệ thống thanh toán nếu lệnh chưa được giữ tiền.

Nếu lệnh chờ duyệt lâu, số dư khả dụng có thể đã thay đổi bởi giao dịch khác. Vì vậy, việc kiểm tra khi lập lệnh không đủ để bảo đảm có tiền khi thực hiện. Nếu đã giữ chỗ, ngân hàng phải tính khoản giữ đó trong các giao dịch sau. Nếu không giữ chỗ, phải kiểm tra lại tại thời điểm thực hiện và từ chối nếu không còn đủ số dư/hạn mức.

Người lập lệnh không mặc nhiên được phê duyệt lệnh của chính mình nếu chính sách yêu cầu kiểm soát độc lập. Việc đổi người duyệt, sửa số tiền hoặc thay đổi người thụ hưởng sau phê duyệt có thể làm mất hiệu lực phê duyệt cũ và yêu cầu phê duyệt lại.

## 10. Phân biệt gửi lại một lệnh với hai lệnh hợp lệ

Khi khách hàng bấm gửi lại do ứng dụng timeout, ngân hàng phải nhận diện đó là cùng một ý định hay một lệnh mới. Không thể chỉ dựa vào số tiền, tài khoản hoặc người nhận.

| Tình huống | Căn cứ nhận diện | Tác động đúng |
|---|---|---|
| Gửi lại cùng lệnh | Cùng mã yêu cầu nghiệp vụ/idempotency key và cùng nội dung đã xác nhận. | Tra cứu và trả trạng thái lệnh gốc; không giữ tiền, ghi nợ, thu phí hoặc gửi thanh toán lần hai. |
| Hai lệnh hợp lệ độc lập | Hai mã lệnh riêng, hai ý định được khách hàng xác nhận riêng. | Đánh giá riêng số dư, hạn mức, quyền phê duyệt và phí; cả hai có thể cùng ghi nợ nếu đủ điều kiện. |
| Lệnh mới trong khi lệnh cũ chưa rõ kết quả | Mã mới nhưng có khả năng cùng ý định với lệnh đang chờ. | Cảnh báo/tra soát lệnh cũ và xác nhận ý định; không tự động coi lệnh cũ thất bại. |
| Gửi lại sau khi lệnh cũ đã bị từ chối cuối cùng | Có trạng thái từ chối cuối và yêu cầu mới được khách hàng xác nhận. | Có thể tạo lệnh mới theo mã mới; lệnh cũ giữ nguyên lịch sử từ chối. |

Ví dụ 1: khách hàng tạo lệnh `TRF-001` chuyển 8.000.000 đồng. Ngân hàng đã ghi nợ nhưng phản hồi về ứng dụng bị timeout. Khách hàng bấm gửi lại cùng yêu cầu `TRF-001`. Ngân hàng trả trạng thái lệnh gốc, không ghi nợ thêm 8.000.000 đồng.

Ví dụ 2: khách hàng chủ động tạo hai lệnh `TRF-101` và `TRF-102`, mỗi lệnh 8.000.000 đồng đến cùng người nhận, xác nhận riêng từng lệnh. Đây là hai giao dịch độc lập. Nếu số dư khả dụng và hạn mức đủ, cả hai được xử lý và tài khoản bị ghi nợ tổng 16.000.000 đồng cộng các khoản phí hợp lệ. Không được gộp chúng chỉ vì cùng số tiền và người nhận.

Nếu hai lệnh độc lập cùng trừ một tài khoản, ngân hàng phải kiểm tra số dư sau khi tính các khoản giữ và các lệnh đã được chấp nhận trước đó. Ví dụ số dư khả dụng là 12.000.000 đồng, hai lệnh độc lập mỗi lệnh 8.000.000 đồng không thể cùng được ghi nợ nếu không có thấu chi/hạn mức phù hợp. Một lệnh bị gửi lại cùng mã chỉ được ghi nợ một lần.

## 11. Tải cao, độ trễ và bảo đảm số dư

Trong giờ cao điểm, nhiều lệnh có thể cùng được gửi từ một tài khoản. Nếu chỉ kiểm tra số dư tại thời điểm tiếp nhận mà không giữ chỗ hoặc kiểm tra lại trước ghi nợ, nhiều lệnh có thể cùng được chấp nhận vượt số dư.

Yêu cầu nghiệp vụ cần nêu rõ:

- Mục tiêu độ trễ p95/p99 cho tiếp nhận lệnh, kiểm tra điều kiện, giữ chỗ, ghi nợ và cập nhật trạng thái theo từng phương thức.
- Thời điểm số dư được kiểm tra có tính quyết định: lúc giữ chỗ, lúc ghi nợ hoặc lúc gửi lệnh.
- Cách xử lý hai lệnh độc lập đồng thời cùng sử dụng một phần số dư.
- Cách xử lý nhiều lần gửi lại cùng mã trong khi lệnh gốc đang chạy.
- Không ghi nợ hai lần khi trạng thái ở kênh chậm hơn sổ cái.
- Không giải phóng giữ chỗ hoặc hạn mức khi lệnh vẫn đang có khả năng hoàn tất.
- Thứ tự ưu tiên giữa lệnh chuyển, lệnh thu nợ tự động, phí và các khoản phong tỏa theo chính sách.
- Trạng thái hiển thị phải phân biệt đã tiếp nhận, đã giữ tiền, đã ghi nợ, đã gửi, đã quyết toán và đã ghi có người nhận.

Độ trễ thấp không được đánh đổi bằng sai số dư. Nếu ngân hàng không thể xác định ngay kết quả, phải trả trạng thái đang xử lý/chưa rõ kết quả cùng mã tra cứu; không tự tạo một giao dịch mới để cải thiện tỷ lệ phản hồi thành công.

## 12. Giao dịch chưa rõ kết quả và đối soát

Giao dịch chưa rõ kết quả xuất hiện khi ngân hàng gửi lệnh nhưng không nhận được phản hồi cuối, hoặc khi bút toán tài khoản khách hàng và trạng thái hệ thống thanh toán chưa đồng bộ. Đây không đồng nghĩa giao dịch thất bại.

Khi xử lý, cần tra cứu theo mã yêu cầu gốc, mã giao dịch nội bộ, tham chiếu hệ thống thanh toán và UETR/End-to-End ID nếu phương thức có sử dụng. Đối chiếu các nguồn:

1. Nhật ký tiếp nhận lệnh và nội dung khách hàng đã xác nhận.
2. Trạng thái phê duyệt, hạn mức và kết quả kiểm tra số dư.
3. Bản ghi giữ chỗ, số tiền còn giữ và thời điểm giữ/giải phóng.
4. Bút toán ghi nợ, phí và bút toán đảo/hoàn nếu có.
5. Thông điệp gửi đi, phản hồi của hệ thống thanh toán và ngân hàng tiếp theo.
6. Kết quả quyết toán, ghi có người thụ hưởng hoặc trả lại.
7. Ngày hạch toán, ngày giá trị và số dư sổ cái/khả dụng sau cùng.

| Kết quả tra cứu | Cách xử lý |
|---|---|
| Chưa có lệnh được tiếp nhận | Có thể tiếp nhận lại theo cùng mã tham chiếu để tránh tạo ý định thứ hai. |
| Đã tiếp nhận, chưa giữ/chưa ghi nợ | Trả trạng thái đang xử lý; tiếp tục theo lệnh gốc hoặc từ chối cuối theo quy tắc. |
| Đã giữ tiền, chưa ghi nợ | Không giữ thêm lần nữa; chỉ giải phóng khi lệnh bị hủy/từ chối cuối hoặc hết hiệu lực theo quy tắc. |
| Đã ghi nợ, chưa rõ quyết toán | Không ghi nợ lại; tra soát hệ thống/đối tác và theo dõi khoản đang chuyển. |
| Đã quyết toán, chưa có xác nhận ghi có | Tra soát ngân hàng nhận; không tự hoàn tiền khi chưa có căn cứ. |
| Đã ghi có người thụ hưởng | Trả kết quả hoàn tất; lần gửi lại cùng mã chỉ nhận lại kết quả này. |
| Bị từ chối trước ghi nợ | Giải phóng giữ nếu có; không tạo bút toán hoàn nếu chưa từng ghi nợ. |
| Bị trả lại sau ghi nợ | Ghi có hoàn/đảo theo số tiền thực nhận và quy tắc phí/tỷ giá; tham chiếu giao dịch gốc. |

Đối soát cuối ngày cần phát hiện ít nhất: có bút toán ghi nợ nhưng không có trạng thái lệnh; lệnh hoàn tất nhưng tài khoản chưa bị ghi nợ; khoản giữ còn tồn tại sau khi đã ghi nợ; khoản giữ đã giải phóng nhưng lệnh vẫn được quyết toán; một mã lệnh có nhiều bút toán ghi nợ; hai mã lệnh độc lập bị gộp nhầm; và giao dịch chưa rõ kết quả bị đánh dấu thất bại mà không có xác nhận.

Nếu lệnh đã ghi nợ nhưng kết quả chưa rõ, ngân hàng phải giữ trạng thái chờ tra soát. Nếu sau đó xác định lệnh thất bại và tiền đã được hoàn/thu hồi, ghi có lại theo bút toán có tham chiếu. Không ghi có lại chỉ vì hết thời gian chờ phản hồi.

## 13. Ngoại lệ thường gặp

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Tài khoản không đủ tiền khi lập lệnh | Số dư khả dụng, khoản giữ, phí và thấu chi. | Từ chối hoặc không cho xác nhận; không tạo ghi nợ vượt khả năng sử dụng. |
| Tài khoản đủ tiền khi lập nhưng không đủ khi đến phiên | Số dư mới nhất, giao dịch cạnh tranh và chính sách có/không giữ chỗ. | Kiểm tra lại tại thời điểm thực hiện; xử lý đúng chính sách phiên. |
| Lệnh chờ duyệt quá lâu | Hạn hiệu lực phê duyệt, giữ chỗ và thay đổi số dư. | Hủy/đặt lại theo quy tắc; không dùng phê duyệt hết hạn. |
| Người duyệt sửa số tiền hoặc người nhận | Phiên bản lệnh, quyền và nội dung đã được khách hàng xác nhận. | Yêu cầu phê duyệt lại; không giữ hiệu lực duyệt cũ cho nội dung mới. |
| Gửi nhanh timeout sau khi ghi nợ | Mã lệnh, bút toán và trạng thái hệ thống thanh toán. | Tra cứu lệnh cũ; không gửi lệnh mới hoặc ghi nợ lần hai. |
| Lệnh theo lô bị loại khỏi phiên | Mã lỗi, trạng thái giữ/ghi nợ và ngày phiên tiếp theo. | Giải phóng giữ hoặc hoàn tiền theo trạng thái; thông báo kỳ xử lý mới nếu được phép. |
| Lệnh tương lai đến ngày thực hiện nhưng tài khoản bị phong tỏa | Trạng thái tài khoản và phạm vi phong tỏa. | Không trích tiền trái hạn chế; cập nhật kỳ lệnh theo điều khoản. |
| Chuyển quốc tế bị giữ kiểm tra | Hồ sơ mục đích, tuân thủ, tỷ giá, phí và phê duyệt. | Giữ đúng trạng thái; không báo đã quyết toán trước khi có xác nhận. |
| Ngân hàng nhận từ chối sau khi ngân hàng gửi đã ghi nợ | Mã trả, số tiền hoàn, phí và tỷ giá. | Ghi có lại khi có căn cứ; giải thích chênh lệch. |
| Phí thu riêng nhưng lệnh bị từ chối | Thời điểm phát sinh phí theo biểu phí. | Hoàn/giữ phí theo điều khoản; không mặc định thu phí hoàn tất. |
| Nhiều lệnh độc lập cùng tài khoản | Mã lệnh, số dư khả dụng và thứ tự chấp nhận. | Mỗi lệnh được xét riêng; không vượt số dư/hạn mức. |
| Hai lần gửi cùng một lệnh | Mã tham chiếu và nội dung lệnh gốc. | Chỉ một lần giữ, ghi nợ, thu phí và gửi thanh toán. |
| Giải phóng giữ chỗ trong khi lệnh chưa rõ kết quả | Trạng thái thanh toán cuối và quy tắc hết hạn giữ. | Không giải phóng nếu lệnh vẫn có thể hoàn tất và tiền có thể bị ghi nợ. |

## 14. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Chuyển nội bộ sau phê duyệt

Doanh nghiệp lập lệnh chuyển 30.000.000 đồng từ tài khoản thanh toán công ty sang tài khoản khác cùng ngân hàng. Người lập gửi lệnh lúc 09:00; chính sách yêu cầu người quản lý phê duyệt. Ngân hàng giữ chỗ 30.000.000 đồng ngay khi lệnh vào trạng thái chờ duyệt. Người quản lý phê duyệt lúc 09:10.

Trước phê duyệt, số dư sổ cái chưa giảm nhưng số dư khả dụng đã giảm 30.000.000 đồng. Khi lệnh được thực hiện, ngân hàng ghi nợ tài khoản nguồn và ghi có tài khoản đích; khoản giữ được tất toán. Nếu người quản lý từ chối, ngân hàng giải phóng khoản giữ, không tạo bút toán ghi có giả vì chưa từng ghi nợ.

### Ví dụ B: Chuyển nhanh liên ngân hàng

Khách hàng chuyển 8.000.000 đồng và phí 5.000 đồng. Ngân hàng giữ chỗ tổng 8.005.000 đồng, sau đó ghi nợ khi lệnh được chấp nhận gửi đi. Ngân hàng nhận ghi có cho người thụ hưởng sau đó. Nếu ứng dụng timeout sau khi ngân hàng đã ghi nợ, lần gửi lại cùng mã phải trả trạng thái cũ; không ghi nợ thêm 8.005.000 đồng.

### Ví dụ C: Chuyển theo lô và thiếu số dư tại thời điểm chạy phiên

Khách hàng lập lệnh 40.000.000 đồng lúc 15:00, phiên bù trừ kế tiếp chạy theo lịch đã công bố. Nếu ngân hàng không giữ chỗ khi lập lệnh, khách hàng có thể phát sinh giao dịch khác trước phiên. Đến thời điểm xử lý, ngân hàng phải kiểm tra lại số dư khả dụng. Nếu chỉ còn 25.000.000 đồng và không có thấu chi, lệnh không đủ điều kiện ghi nợ 40.000.000 đồng; phải từ chối hoặc xử lý theo quy tắc phiên. Không được ghi nợ một phần 25.000.000 đồng trừ khi khách hàng đã chấp thuận phương thức thanh toán một phần.

### Ví dụ D: Hai lệnh hợp lệ và một lần gửi lại

Tài khoản có số dư khả dụng 30.000.000 đồng. Khách hàng tạo lệnh A chuyển 10.000.000 đồng, lệnh B chuyển 8.000.000 đồng đến cùng người nhận bằng hai mã riêng và xác nhận riêng. Cả hai là giao dịch độc lập; nếu đủ hạn mức, ngân hàng có thể giữ/ghi nợ tổng 18.000.000 đồng cộng phí. Ứng dụng sau đó gửi lại lệnh A cùng mã do timeout. Lần gửi lại không tạo thêm giao dịch; số tiền còn khả dụng không giảm thêm 10.000.000 đồng.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận thời điểm trích tiền theo phương thức chuyển. Giờ chốt, thời gian xử lý, thời điểm ghi nợ và ngày giá trị cụ thể phải lấy từ điều khoản sản phẩm và quy tắc của hệ thống thanh toán đang áp dụng.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Khách hàng tạo lệnh nhưng chưa xác nhận. | Không giữ tiền hoặc ghi nợ nếu chính sách chưa quy định bước giữ trước xác nhận. |
| AC-02 | Lệnh chuyển nội bộ được chấp nhận ngay. | Ghi nợ nguồn và ghi có đích theo cùng giao dịch; không có trạng thái một phía mất dấu. |
| AC-03 | Lệnh nội bộ chờ phê duyệt và có giữ chỗ. | Số dư sổ cái chưa giảm; số dư khả dụng giảm đúng số tiền/ phí giữ. |
| AC-04 | Lệnh nội bộ bị từ chối trước ghi nợ. | Giải phóng khoản giữ; không tạo bút toán hoàn nếu chưa ghi nợ. |
| AC-05 | Chuyển nhanh ghi nợ trước khi có xác nhận ghi có người nhận. | Thể hiện đúng đã ghi nợ/đang xử lý; không báo người nhận đã nhận tiền khi chưa có xác nhận. |
| AC-06 | Chuyển nhanh timeout sau khi đã ghi nợ. | Gửi lại cùng mã trả trạng thái cũ; không ghi nợ hoặc gửi thanh toán lần hai. |
| AC-07 | Chuyển theo lô có giữ chỗ ngay khi nhận lệnh. | Số dư khả dụng giảm từ thời điểm giữ; ghi nợ chỉ xảy ra một lần theo mốc đã công bố. |
| AC-08 | Chuyển theo lô không giữ chỗ, số dư giảm trước phiên. | Kiểm tra lại số dư/hạn mức tại thời điểm xử lý; từ chối nếu không đủ theo quy tắc. |
| AC-09 | Lệnh theo ngày tương lai được lập trước nhiều ngày. | Chỉ trích tiền khi đến ngày thực hiện nếu không có thỏa thuận giữ chỗ trước. |
| AC-10 | Lệnh định kỳ đến kỳ nhưng tài khoản không đủ số dư. | Áp dụng đúng chính sách từ chối/thử lại/chờ; không ghi nợ vượt số dư hoặc tạo nhiều lệnh trùng. |
| AC-11 | Chuyển quốc tế đã ghi nợ nhưng đang qua ngân hàng trung gian. | Theo dõi trạng thái từng chặng; không đồng nhất ghi nợ khách hàng với ghi có người nhận. |
| AC-12 | Lệnh quốc tế bị trả sau khi ghi nợ. | Ghi có hoàn/đảo khi có căn cứ; số tiền hoàn, phí và tỷ giá được giải thích. |
| AC-13 | Lệnh có phí thu cùng thời điểm trích tiền. | Kiểm tra đủ tổng tiền chuyển và phí/thuế; không để số dư âm trái hạn mức. |
| AC-14 | Lệnh có phí thu riêng ở thời điểm khác. | Bút toán phí và bút toán tiền chuyển được phân biệt, đúng điều kiện phát sinh. |
| AC-15 | Hai lệnh độc lập cùng tài khoản được gửi đồng thời. | Kiểm tra số dư khả dụng và hạn mức theo thứ tự; tổng ghi nợ không vượt khả năng sử dụng. |
| AC-16 | Một lệnh bị gửi lại cùng mã tham chiếu. | Chỉ một lần giữ chỗ, ghi nợ, thu phí và gửi lệnh ra hệ thống thanh toán. |
| AC-17 | Hai lệnh độc lập cùng số tiền và người nhận. | Được xử lý riêng nếu khách hàng xác nhận riêng; không gộp thành retry. |
| AC-18 | Giao dịch chưa rõ kết quả tại thời điểm chốt ngày. | Tra cứu mã lệnh gốc và đối soát; không tự ghi nợ lại, hoàn tiền hoặc giải phóng giữ khi chưa đủ căn cứ. |
| AC-19 | Tải cao với nhiều lệnh từ cùng một tài khoản. | Độ trễ p95/p99 đạt mục tiêu; số dư, khoản giữ và hạn mức nhất quán, không ghi nợ vượt hoặc trùng. |
| AC-20 | Đối soát cuối ngày giữa lệnh, bút toán và trạng thái thanh toán. | Phát hiện được ghi nợ thiếu/trùng, giữ chưa giải phóng, hoàn tiền thiếu, lệnh chưa rõ kết quả và sai ngày giá trị; mỗi sai lệch có mã xử lý. |

Một lệnh chuyển tiền chỉ được coi là trích tiền đúng khi ngân hàng xác định rõ phương thức chuyển, mốc giữ chỗ, mốc ghi nợ, ngày hạch toán/ngày giá trị, phí, hạn mức và trạng thái thanh toán. Nếu lệnh bị gửi lại cùng mã, mọi tác động tài chính phải được trả về từ giao dịch gốc; nếu khách hàng tạo hai lệnh độc lập, mỗi lệnh được kiểm tra và ghi nhận riêng. Khi kết quả chưa rõ, ngân hàng phải tra cứu và đối soát trước khi ghi nợ lại, hoàn tiền hoặc giải phóng khoản giữ.
