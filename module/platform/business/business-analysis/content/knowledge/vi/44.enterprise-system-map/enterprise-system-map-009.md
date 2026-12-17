# Đối soát hoàn một phần giữa cổng thanh toán, kho và sổ công nợ

## Mục tiêu của bài học

Một khoản hoàn chỉ “xong” khi ba câu chuyện khớp nhau: khách được giảm nghĩa vụ bao nhiêu, tiền đã thực sự hoàn bao nhiêu và hàng đã thực nhận lại bao nhiêu. Ba con số này có liên quan nhưng không thể dùng thay cho nhau.

Trong bản đồ hệ thống doanh nghiệp, BA cần xác định nguồn xác nhận cho từng dữ kiện, nối được các mã giao dịch và viết được điều kiện nghiệm thu. Sau bài này, bạn có thể:

- Lập bảng nối đơn hàng, dòng hàng, phiếu nhập trả, điều chỉnh công nợ và giao dịch hoàn.
- Đối chiếu đồng thời số lượng, nghĩa vụ với khách và dòng tiền.
- Phân biệt yêu cầu hoàn, tiền đang chờ hoàn và tiền đã hoàn thành công.
- Xử lý yêu cầu gửi trùng mà không hoàn tiền, nhập kho hoặc ghi sổ hai lần.
- Khoanh vùng chênh lệch và giao người xử lý có đủ quyền, thay vì sửa dữ liệu cho “bằng nhau”.

Phạm vi là đối soát một giao dịch bán và hoàn một phần. Không coi đây là hướng dẫn định khoản cho mọi chế độ kế toán, cũng không giả định trạng thái CRM là xác nhận tiền từ cổng thanh toán.

## 1. Ba sổ cần đối chiếu, ba câu hỏi khác nhau

| Góc nhìn | Câu hỏi phải trả lời | Nguồn xác nhận trong tình huống này |
|---|---|---|
| Nghiệp vụ bán hàng | Khách còn phải trả cho phần hàng được giữ lại bao nhiêu? | Bán hàng quản lý đơn, trả hàng và nghĩa vụ với khách; ERP lưu chứng từ tương ứng |
| Kho | Hàng đã xuất, thực nhận lại và đủ điều kiện nhập tồn bao nhiêu? | Kho, phiếu xuất và phiếu kiểm nhận |
| Thanh toán và công nợ | Đã thu, đã hoàn thực tế bao nhiêu; còn bên nào nợ bên nào? | Cổng xác nhận giao dịch tiền; ERP quản lý chứng từ, đối trừ và số dư |

CRM có thể hiển thị tiến độ để nhân viên hỗ trợ khách, nhưng không được biến nhãn “đã hoàn” thành bằng chứng hoàn tiền. Tương tự, một phiếu trả hàng được tạo chưa chứng minh hàng đã về kho; cổng trả mã tiếp nhận chưa chứng minh khách đã nhận được khoản hoàn.

**Đối soát** là so sánh dữ kiện có cùng ý nghĩa, cùng phạm vi và cùng mốc chốt. Không phải là ép mọi màn hình hiển thị cùng một trạng thái.

### Những mốc không được gộp làm một

Một chuỗi hoàn hàng có thể đi qua các mốc:

1. Khách đề nghị trả hàng hoặc giảm giá.
2. Kho xác nhận thực nhận và kết quả kiểm hàng nếu có trả hàng.
3. Người có thẩm quyền duyệt khoản giảm nghĩa vụ và khoản hoàn.
4. ERP ghi nhận chứng từ điều chỉnh.
5. Cổng nhận yêu cầu hoàn.
6. Cổng xác nhận hoàn thành công.
7. Kế toán đối chiếu chứng từ và đóng chênh lệch.

Thứ tự thực hiện các bước 3–5 phải được thỏa thuận trong quy trình cụ thể. Dù thứ tự nào, cần giữ riêng thời điểm và bằng chứng của từng bước. Bài này không coi tiếp nhận yêu cầu hoàn là hoàn thành.

## 2. Dữ liệu minh họa: một bộ hàng được trả lại

Ca chính dưới đây sử dụng đơn hàng DH42. Mọi thời điểm cùng ngày theo giờ Việt Nam. Cửa hàng bán hai bộ X, mỗi bộ 450.000 đồng; bỏ qua phí, thuế và chiết khấu.

| Thời điểm | Dữ kiện |
|---|---|
| 08:55 | CRM ghi khách KH8, cơ hội CH42 được chấp nhận |
| 09:00 | Bán hàng tạo DH42, dòng L1, số lượng 2 từ CH42 |
| 09:01 | Kho có 3 bộ đạt; GH42 giữ 2 bộ cho DH42 |
| 09:05 | Cổng xác nhận GD42 thu 900.000 đồng, sự kiện E7 |
| 09:06 | E7 được gửi lại, không phải một lần thu mới |
| 10:00 | Kho xuất 2 bộ theo PX42 cho L1 |
| 11:00 | Khách xác nhận nhận đủ |
| 11:02 | ERP ghi HD42, PT42: phải thu 900.000 đồng và đối trừ đủ tiền đã thu |
| 15:00 | Bán hàng ghi TR42 trả một bộ; kho tiếp nhận NK42, kiểm đạt rồi nhập lại |
| 15:30 | ERP có DC42 giảm nghĩa vụ khách 450.000 đồng; cổng xác nhận HT42 hoàn đủ khoản này |

Có hai điều phải giữ riêng:

- TR42, NK42, DC42 và HT42 là các hồ sơ khác nhau, dù cùng phục vụ một lần trả hàng.
- Kho ghi một bộ hàng; cổng và công nợ ghi tiền. Không cộng số lượng hàng vào số tiền và không suy ra một lần nhập kho từ một thông báo hoàn tiền.

## 3. Bảng nối mã: đi từ tiền đến hàng và ngược lại

Nếu báo cáo chỉ có “DH42, đã hoàn”, kế toán không thể biết khoản hoàn thuộc dòng nào, đã được duyệt chưa, hàng đã nhận lại chưa hay cổng chỉ mới tiếp nhận.

Một bảng nối mã tối thiểu cho ca này:

| Đối tượng | Mã | Liên kết và ý nghĩa |
|---|---|---|
| Khách, cơ hội | KH8, CH42 | Bối cảnh CRM, nguồn tạo đơn |
| Đơn và dòng | DH42, L1 | Hai bộ X, giá 450.000 đồng mỗi bộ |
| Giữ, xuất kho | GH42, PX42 | Giữ rồi xuất 2 bộ cho L1 |
| Giao dịch thu | GD42 | Thu thành công 900.000 đồng cho DH42 |
| Thông báo thu | E7 | Thông báo của GD42; nhận lại không tạo giao dịch thu mới |
| Chứng từ ban đầu | HD42, PT42 | Phải thu và đối trừ tiền thu cho DH42 |
| Hồ sơ trả hàng | TR42 | Trả một bộ thuộc L1, giá trị giảm 450.000 đồng |
| Phiếu nhập trả | NK42 | Thực nhận và kiểm đạt một bộ thuộc TR42 |
| Chứng từ điều chỉnh | DC42 | Giảm nghĩa vụ 450.000 đồng, tham chiếu TR42 và chứng từ gốc |
| Giao dịch hoàn | HT42 | Hoàn 450.000 đồng từ khoản thu GD42, liên kết TR42 |

Một yêu cầu hoàn nội bộ còn cần mã nghiệp vụ riêng. Nếu đề bài chưa đặt mã cho yêu cầu đó, BA có thể bổ sung trường `refund_request_id`, nhưng không được coi HT42 vừa là mọi mã nội bộ vừa là mã cổng.

### Các trường nên có trong hồ sơ đối soát

- Đơn vị/cửa hàng, đơn hàng, dòng hàng và tiền tệ.
- Mã trả hàng, mã yêu cầu hoàn, mã giao dịch thu gốc, mã hoàn tại cổng.
- Số tiền đề nghị, đã duyệt, đang chờ, thành công; số lượng yêu cầu trả, thực nhận, đạt và không đạt.
- Người đề nghị, người duyệt, phạm vi ủy quyền và thời điểm duyệt.
- Mã chứng từ điều chỉnh, chứng từ chi/đối trừ theo thiết kế của ERP.
- Trạng thái tại nguồn, thời điểm nghiệp vụ xảy ra, thời điểm nhận thông báo và thời điểm kiểm tra gần nhất.
- Mã sự kiện, kết quả kiểm tra trùng, mã chênh lệch và người chịu trách nhiệm.

**Đơn vị đối soát không chỉ là mã đơn hàng.** Một đơn có thể có nhiều dòng, nhiều lần trả và nhiều lần hoàn. Bảng tổng theo đơn dùng để kiểm tra giới hạn; bảng chi tiết theo yêu cầu hoàn dùng để giải thích từng chênh lệch.

## 4. Ba phép đối chiếu cơ bản

### 4.1. Đối chiếu tồn kho theo số lượng

Với hàng đạt của ca DH42:

> Tồn đạt cuối = tồn đạt đầu − số thực xuất đạt + số thực nhập trả đạt.

> Tồn khả dụng = tồn đạt vật lý − số đang giữ còn hiệu lực.

Các phép tính:

- 09:06: có 3 bộ vật lý, giữ 2, khả dụng 1.
- 11:02: đã xuất 2 nên còn 1 bộ vật lý, không còn giữ, khả dụng 1.
- 15:30: đã nhập trả đạt 1 nên còn 2 bộ vật lý, không còn giữ, khả dụng 2.
- Số bán ròng: 2 xuất − 1 nhập trả đạt = 1 bộ trong ca này.

Không dùng công thức cuối để suy ra mọi hàng trả đều bán lại được. Trong thực tế, hàng cách ly hoặc không đạt phải theo dõi riêng. Nếu hàng chưa kiểm đạt, không được cộng vào tồn khả dụng. Ca này đã cho kết quả kiểm đạt nên được cộng một bộ.

### 4.2. Đối chiếu tiền theo kết quả thực tế

> Tiền thu ròng = tổng thu thành công − tổng hoàn thành công.

Ở 15:30:

> 900.000 − 450.000 = 450.000 đồng.

Chỉ lấy giao dịch thành công duy nhất. E7 xuất hiện hai lần vẫn chỉ xác nhận GD42 một lần.

Khoản “đang xử lý” được trình bày riêng. Không trừ khoản đó vào tiền thu ròng thực tế, nhưng cũng không được quên khoản đó khi tính còn được gửi thêm bao nhiêu tiền hoàn.

### 4.3. Đối chiếu nghĩa vụ và số dư với khách

Để không lẫn giảm doanh số với chuyển tiền, dùng ba đại lượng:

- **N**: nghĩa vụ ròng của khách = giá trị bán ghi nhận − giá trị giảm nghĩa vụ đã ghi nhận.
- **P**: tiền thu ròng thực tế = thu thành công − hoàn thành công.
- **B = N − P**: số dư cần giải thích với khách.

| Giá trị B | Cách đọc |
|---|---|
| B > 0 | Khách còn phải trả, nếu các nghĩa vụ đã đến điều kiện ghi nhận |
| B = 0 | Nghĩa vụ và tiền ròng đã cân ở phạm vi đang xét |
| B < 0 | Doanh nghiệp đang giữ nhiều tiền hơn nghĩa vụ ròng; cần theo dõi khoản phải trả hoặc số dư có của khách |

Đây là quy ước cho bảng đối soát, không bắt buộc một tên tài khoản kế toán. ERP có thể tách khoản phải trả khách hoặc quản lý số dư có trên công nợ.

Ở 11:02, N = 900.000, P = 900.000, B = 0.

Ở 15:30, N = 450.000, P = 450.000, B = 0.

Nếu DC42 đã ghi giảm 450.000 đồng nhưng HT42 chưa thành công thì N = 450.000, P = 900.000, B = −450.000. Đây là khoản còn phải hoàn/đối trừ cho khách, không phải lỗi phải xóa đi và cũng không phải khách nợ thêm 450.000 đồng.

### Bảng chốt của ca DH42

| Mốc | Kho: vật lý / đang giữ / khả dụng | Thu thành công lũy kế | Hoàn thành công lũy kế | N | B |
|---|---|---:|---:|---:|---:|
| 09:06 | 3 / 2 / 1 bộ | 900.000 | 0 | Nghĩa vụ theo đơn 900.000; ERP chưa ghi HD42 theo dữ kiện | Chưa dùng số dư ERP để kết luận |
| 11:02 | 1 / 0 / 1 bộ | 900.000 | 0 | 900.000 | 0 |
| 15:30 | 2 / 0 / 2 bộ | 900.000 | 450.000 | 450.000 | 0 |

Tại 09:06, cổng đã thu nhưng ERP chưa ghi chứng từ theo lịch đã cho. BA phải tách “đã có tiền ở cổng” và “đã phản ánh trên sổ”, không tự tạo thêm một phiếu thu để chữa khác biệt thời điểm.

## 5. Quy trình đối soát cho một yêu cầu hoàn

### Bước 1: Kiểm tra hồ sơ và khả năng truy vết

Trước tiên, số tiền yêu cầu phải là **số nguyên dương**, tính theo đồng trong bài này. Giá trị 0, âm, phần lẻ hoặc thiếu giá trị không đi tiếp như một yêu cầu hoàn hợp lệ. Dấu âm trên một bút toán điều chỉnh nội bộ là chuyện khác với trường “số tiền yêu cầu hoàn”.

Sau đó kiểm tra:

- Có giao dịch thu gốc đã xác nhận hay chưa?
- Yêu cầu thuộc đúng khách, đơn vị, đơn và dòng nào?
- Có căn cứ giảm nghĩa vụ, bằng chứng kho nếu là trả hàng và phê duyệt phù hợp không?
- Người duyệt có khác người đề nghị và còn quyền tại thời điểm duyệt không?

Hồ sơ thiếu chứng từ được trả về bổ sung trước khi chuyển chọn cấp duyệt; không gửi cổng rồi mới tìm căn cứ. Hạn mức và cấp duyệt phải theo chính sách áp dụng cho loại phiếu, không suy từ số tiền nhỏ rằng có thể tự duyệt.

### Bước 2: Kiểm tra trùng và giới hạn trước khi gửi tiền

Gắn một mã nghiệp vụ bền vững cho mỗi khoản hoàn. Khi nhận lại cùng mã với cùng nội dung, trả trạng thái hiện có thay vì tạo khoản hoàn mới.

Hai giới hạn phải cùng được kiểm tra:

1. Hoàn không vượt số tiền đã thu của giao dịch gốc sau khi trừ các khoản hoàn liên quan.
2. Hoàn không vượt giá trị giảm nghĩa vụ/giá trị được duyệt còn lại cho hồ sơ đang xét.

Với phạm vi bài này:

> Khả năng hoàn còn lại của khoản thu = thu thành công − hoàn thành công − khoản hoàn đang giữ chỗ.

“Đang giữ chỗ” là tiền của các yêu cầu đã được chấp nhận để gửi hoặc đang chờ kết quả cuối, không phải mọi bản nháp. Kiểm tra giới hạn và ghi giữ chỗ phải là một thao tác nhất quán; hai yêu cầu chạy đồng thời không được cùng dùng toàn bộ số dư cũ.

Ví dụ, đã thu 900.000, đã hoàn 300.000, đang chờ hoàn 200.000 thì khả năng hoàn còn lại là 400.000 đồng, không phải 600.000 đồng.

### Bước 3: Gửi một lần nghiệp vụ, theo dõi đến kết quả cuối

Cổng có thể hỗ trợ khóa chống xử lý lặp, thường gọi là `idempotency_key`. Khóa này giúp các lần gửi lại cùng thao tác không tạo thêm tác động, nhưng BA vẫn phải đặc tả việc nhận diện yêu cầu ở phía doanh nghiệp.

| Tình huống | Cách xử lý mong đợi |
|---|---|
| Cùng mã yêu cầu, cùng nội dung | Trả kết quả/trạng thái cũ; không giữ chỗ hoặc gửi tiền lần nữa |
| Cùng mã hoặc khóa nhưng khác số tiền/giao dịch gốc | Chặn xung đột, giữ dấu vết; không tự thay nội dung |
| Khác khóa kỹ thuật nhưng cùng khoản hoàn nghiệp vụ | Nhận diện liên kết nghiệp vụ, đưa kiểm tra; không coi là khoản hoàn mới chỉ vì khóa khác |
| Cùng số tiền nhưng khác khoản hoàn hợp lệ | Không tự loại là trùng; kiểm tra căn cứ, mã nghiệp vụ và giới hạn |

Khi bị hết thời gian chờ, chưa nhận phản hồi hoặc lỗi mạng sau khi gửi, trạng thái là **chưa rõ kết quả**, không mặc định “thất bại”. Giữ chỗ khoản tiền, tra cứu giao dịch cũ hoặc gửi lại theo cơ chế chống lặp được cổng hỗ trợ. Không sinh mã mới để thử hoàn tiếp.

### Bước 4: Đối chiếu cổng, kho và ERP

Với từng dòng yêu cầu:

1. Tra kết quả tại cổng bằng mã hoàn và giao dịch thu gốc.
2. Đối chiếu số tiền, tiền tệ, trạng thái cuối và thời điểm hiệu lực.
3. Kiểm tra phiếu kho đúng dòng, số thực nhận và kết quả kiểm đạt.
4. Tìm chứng từ điều chỉnh và ghi nhận hoàn tương ứng trong ERP.
5. Tính lại N, P, B và các giới hạn.
6. Đánh dấu đã khớp hoặc mở một chênh lệch có bằng chứng.

Có thể nhận nhiều thông báo khác nhau cho một giao dịch hoàn. Vì vậy, chống trùng mã sự kiện chưa đủ: tác động ghi sổ còn phải duy nhất theo giao dịch hoàn nghiệp vụ/cổng tương ứng.

Với xác nhận nhập trả gửi lặp, kho cũng chỉ được ghi một lần tác động của NK42. Đối với thông báo đến sai thứ tự hoặc bị thiếu, giữ riêng thời điểm xảy ra và thời điểm nhận, tra nguồn xác nhận; không cộng thêm tiền hay hàng để “bù” thông báo chưa tới.

### Bước 5: Đóng hồ sơ theo điều kiện rõ ràng

Hồ sơ hoàn hàng của DH42 chỉ đóng khi:

- Kho đã xác nhận NK42 đúng một bộ đạt, gắn TR42/L1.
- DC42 phản ánh đúng giảm nghĩa vụ 450.000 đồng.
- HT42 được cổng xác nhận thành công 450.000 đồng, gắn GD42.
- ERP phản ánh kết quả hoàn và số dư với khách bằng 0.
- Không còn giữ chỗ treo cho khoản hoàn đã kết thúc.
- Có đủ phê duyệt và lịch sử xử lý; các chênh lệch của hồ sơ đã được giải quyết.

B = 0 là điều kiện cần trong ca đã hoàn tất, không phải điều kiện đủ. Hai hệ thống cùng thiếu một khoản có thể vẫn cho phép cộng tổng “đẹp”; phải kiểm tra cả sự đầy đủ và tính duy nhất của từng giao dịch.

## 6. Ca độc lập: hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng

**Không cộng ca này vào TR42/HT42.** Đây là một đơn hàng độc lập trị giá 900.000 đồng, đã thu đủ. Có hai khoản hoàn nghiệp vụ: 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng.

Để thực hành đối soát tài chính, giả định bổ sung rằng hai khoản giảm nghĩa vụ đã được duyệt và ERP đã có chứng từ giảm tương ứng. Gọi chúng là R1 và R2. Bản gửi lại R2 vẫn mang cùng định danh nghiệp vụ. Đề không cung cấp hàng trả hoặc phiếu nhập kho, vì vậy không suy ra số lượng nhập lại.

| Dữ kiện | R1 | R2 | Bản gửi lại R2 |
|---|---:|---:|---|
| Số tiền yêu cầu | 300.000 | 200.000 | 200.000 |
| Là khoản hoàn nghiệp vụ mới? | Có | Có | Không |
| Tạo thêm giữ chỗ? | Có, khi nhận hợp lệ | Có, khi nhận hợp lệ | Không |
| Tạo thêm giao dịch hoàn? | Một | Một | Không |
| Ghi giảm nghĩa vụ thêm? | Theo căn cứ R1 | Theo căn cứ R2 | Không |

### Khi R1 thành công, R2 đang chờ

- Hoàn thành công: 300.000 đồng.
- Tiền thu ròng thực tế P: 900.000 − 300.000 = 600.000 đồng.
- Hoàn đang giữ chỗ: 200.000 đồng.
- Khả năng hoàn còn lại của khoản thu: 900.000 − 300.000 − 200.000 = 400.000 đồng.
- Nghĩa vụ N theo giả định đã ghi giảm cả hai khoản: 900.000 − 300.000 − 200.000 = 400.000 đồng.
- B = 400.000 − 600.000 = −200.000 đồng: còn 200.000 đồng cần hoàn cho khách.

Bản gửi trùng không đổi bất kỳ tổng tiền nào ở trên.

### Khi cả R1 và R2 đều thành công

- Tổng hoàn duy nhất: 300.000 + 200.000 = 500.000 đồng.
- P = 900.000 − 500.000 = 400.000 đồng.
- N = 400.000 đồng; B = 0.
- Giữ chỗ còn lại cho hai yêu cầu: 0 đồng.
- Không có khoản hoàn thứ ba trị giá 200.000 đồng.

Nếu cổng thực sự có ba giao dịch hoàn thành công là 300.000, 200.000 và 200.000 đồng, phải phản ánh đúng tiền thực tế: đã hoàn 700.000, P còn 200.000 đồng. Với N vẫn là 400.000 đồng, B = 200.000 đồng là chênh lệch cần xử lý. Không xóa giao dịch thật hoặc tự giảm nghĩa vụ thêm để làm B bằng 0. Kế toán xác minh, ghi nhận ngoại lệ và xin hướng xử lý theo thẩm quyền; đây chưa phải khoản được phép tự động thu lại từ khách.

### Vì sao chưa kết luận được tồn kho?

Hoàn tiền có thể do trả hàng, giảm giá sau bán hoặc bồi hoàn dịch vụ. Chỉ số tiền 300.000 và 200.000 đồng không cho biết đã nhận lại mấy bộ. Nếu thực tế có trả hàng, phải bổ sung phiếu thực nhận, dòng hàng và kết quả kiểm. Nếu chỉ giảm giá, không có tác động nhập kho. Đây là một khoảng dữ liệu cần làm rõ, không phải lý do để tự tạo phiếu kho.

## 7. Quản lý chênh lệch thay vì “chỉnh cho khớp”

| Chênh lệch phát hiện | Giữ nguyên bằng chứng gì? | Người xử lý chính và việc tiếp theo |
|---|---|---|
| CRM báo đã hoàn, cổng còn chờ | Trạng thái HT42 tại cổng, thời điểm tra, mã yêu cầu | Hỗ trợ tra đúng HT42; kế toán giữ dòng chờ, không gửi lệnh thứ hai |
| Cổng thành công, ERP thiếu ghi nhận | Mã hoàn, số tiền, chứng từ điều chỉnh và lịch sử nhận sự kiện | Kế toán kiểm tra liên kết, xử lý ghi nhận thiếu theo quy trình được duyệt |
| ERP đã ghi hoàn, cổng chưa rõ kết quả | Chứng từ và dấu vết gửi; không xóa giao dịch nguồn | Kế toán phối hợp thanh toán xác minh, điều chỉnh sổ có kiểm soát nếu cần |
| Kho đã nhập một bộ, chưa có căn cứ giảm nghĩa vụ | NK42, kết quả kiểm và hồ sơ trả hàng | Bán hàng/quản lý bổ sung quyết định xử lý; kế toán chưa tự suy số tiền hoàn |
| Số hoàn vượt số được duyệt | Các giao dịch thật, phê duyệt, lịch sử gửi | Khóa gửi thêm cho hồ sơ, quản lý và kế toán điều tra khoản vượt |
| Cùng sự kiện hoặc cùng giao dịch được ghi hai lần | Mã sự kiện, mã giao dịch và chứng từ phát sinh | Nhóm tích hợp kiểm tra chống lặp; kế toán sửa bằng chứng từ có dấu vết, không sửa giao dịch tại cổng |
| Thông báo thiếu hoặc đến sai thứ tự | Thời điểm nghiệp vụ và thời điểm nhận từng bản | Tra nguồn, cập nhật theo quy tắc trạng thái đã thỏa thuận; không cho bản “đang chờ” cũ đảo ngược “thành công” đã xác minh |

Một dòng ngoại lệ nên có: mã chênh lệch, mã liên kết, số tiền/số lượng, trạng thái từng nguồn, thời điểm chốt, bằng chứng, người phụ trách, hạn xử lý và kết quả xác minh. Chênh lệch do chờ đồng bộ vẫn cần theo dõi; quá thời gian cam kết phải chuyển xử lý, không để trạng thái “đang chờ” vô hạn.

Các chỉ số hữu ích:

- **Thời gian chờ hoàn:** từ lúc hồ sơ đủ điều kiện được chấp nhận đến xác nhận hoàn cuối; hồ sơ chưa xong được ghi tuổi chờ riêng, không loại khỏi quan sát.
- **Thời gian chờ đối soát:** từ khi có đủ dữ kiện nguồn đến khi kế toán đóng dòng.
- **Tỷ lệ dòng hoàn không khớp:** số khoản hoàn nghiệp vụ còn chênh lệch chia số khoản hoàn nghiệp vụ thuộc kỳ chốt; nêu rõ mốc chốt và phạm vi.
- **Số tác động lặp:** số tiền hoàn/phiếu kho/chứng từ bị tạo thêm do gửi trùng. Bản tin trùng đã bị chặn không phải một khoản hoàn mới.

Không báo cáo trung bình thời gian hoàn chỉ trên các hồ sơ nhanh đã xong mà bỏ qua hồ sơ đang mắc kẹt.

## 8. Phân tách trách nhiệm trong hồ sơ hoàn

| Vai trò | Được làm | Không được làm | Bằng chứng cần lưu |
|---|---|---|---|
| Bán hàng | Tạo đề nghị trả/hoàn trong cửa hàng phụ trách, gắn L1 | Duyệt đề nghị của mình; tự ghi giao dịch tại cổng | Người tạo, dòng đơn, lý do và chứng từ |
| Kho | Xác nhận thực nhận NK42 trong kho được giao | Sửa giá hoàn; tự tạo HT42 | Phiếu kiểm, số lượng đạt/không đạt và người nhận |
| Quản lý | Duyệt trong phạm vi ủy quyền còn hiệu lực, khác người đề nghị | Duyệt khi hết quyền hoặc tự duyệt | Phiên bản ủy quyền và thời điểm duyệt |
| Kế toán | Đối soát độc lập, ghi/xử lý chứng từ theo quyền trong đơn vị | Sửa giao dịch nguồn tại cổng; xuất dữ liệu đơn vị khác | Mã chứng từ, bộ lọc, lịch sử đối soát/xuất |
| Tích hợp thanh toán | Gửi lệnh đã được duyệt, nhận kết quả và chống lặp theo quyền dịch vụ | Tự quyết định quyền lợi khách hoặc thay số tiền đã duyệt | Mã yêu cầu, khóa chống lặp, phản hồi và lịch sử gửi |

Quyền không chỉ là tên chức danh. BA cần đặc tả theo **hành động + phạm vi dữ liệu + điều kiện**. Ví dụ: quản lý chỉ duyệt khoản hoàn của cửa hàng trong phạm vi được giao, khi ủy quyền còn hạn và mã người duyệt khác mã người đề nghị. Kế toán đối soát độc lập không được xem việc người khác duyệt là lý do bỏ kiểm tra tiền thật.

## 9. Bài thực hành

### Phần A: Đối soát DH42

Dùng dữ liệu tại mục 2, tự lập:

1. Bảng nối GD42 → HT42 → TR42 → L1 → NK42 → DC42.
2. Bảng chốt tại 09:06, 11:02 và 15:30, có tiền thực tế, nghĩa vụ, số dư và ba loại tồn.
3. Một dòng ngoại lệ trong trường hợp lúc kiểm tra CRM báo hoàn xong nhưng HT42 tại cổng vẫn chờ.
4. Điều kiện đóng hồ sơ và ma trận người đề nghị/người duyệt/người nhận hàng/người đối soát.

Không tự thêm lần thu từ bản E7 được gửi lại.

### Phần B: Hai khoản hoàn, một bản gửi trùng

Dùng riêng ca ở mục 6. R1 thành công 300.000 đồng; R2 trị giá 200.000 đồng đang chờ, sau đó thành công. Bản gửi trùng của R2 đến trong lúc R2 đang chờ.

Hãy tính tiền thực tế, giữ chỗ, khả năng hoàn còn lại và B ở cả hai thời điểm. Nêu tác động lên kho nào có thể kết luận, tác động nào chưa đủ dữ kiện. Viết một tiêu chí nghiệm thu cho bản gửi trùng.

### Phần C: Nhánh độc lập có tiền đến muộn

Lặp lại DH42 từ 09:01, không dùng các sự kiện thu/giao/trả sau đó của ca chính:

- Không có E7 trước hạn giữ hàng.
- 09:15 kho giải phóng giữ; 09:16 bán hết hàng cho người khác.
- 09:18 mới nhận kết quả thu 900.000 đồng.
- Không được bán âm và không chờ bổ sung hàng.

Hãy xác định có được xuất hàng không, ai xác minh tiền, hồ sơ hoàn cần liên kết gì và khi nào mới kết luận tiền ròng bằng 0.

## 10. Tự đối chiếu

### Kết quả Phần A

Bảng số tại mục 4 là mốc kiểm tra. 15:30 còn 2 bộ đạt, một bộ bán ròng, tiền thu ròng 450.000 đồng và B = 0. Có một khoản thu GD42 dù nhận E7 hai lần.

Với ngoại lệ CRM/cổng, người hỗ trợ tra HT42 tại cổng; kế toán giữ dòng đang chờ. Trạng thái CRM được sửa theo kết quả xác minh, không dùng để phát lệnh hoàn lần nữa. Chỉ đóng hồ sơ khi cả hàng, tiền, chứng từ và kiểm soát quyền đều đủ.

### Kết quả Phần B

| Thời điểm | Hoàn thành công | Giữ chỗ | P | N | B | Khả năng hoàn còn lại của khoản thu |
|---|---:|---:|---:|---:|---:|---:|
| R1 xong, R2 chờ | 300.000 | 200.000 | 600.000 | 400.000 | −200.000 | 400.000 |
| R1 và R2 xong | 500.000 | 0 | 400.000 | 400.000 | 0 | 400.000 |

Khả năng hoàn còn lại của khoản thu là giới hạn tiền của giao dịch gốc, **không phải quyền tự hoàn thêm 400.000 đồng**. Một khoản mới còn cần căn cứ giảm nghĩa vụ và phê duyệt riêng.

Chưa thể kết luận số lượng nhập trả vì không có dữ kiện kho. Tiêu chí nghiệm thu mẫu:

> Với R2 đã được tiếp nhận và đang chờ, khi nhận lại R2 có cùng giao dịch gốc, số tiền 200.000 đồng và nội dung, hệ thống trả mã/trạng thái hiện có; không tạo thêm giao dịch hoàn, giữ chỗ, chứng từ điều chỉnh hoặc phiếu nhập kho. Sau khi có kết quả cuối, tổng hoàn của R1 và R2 vẫn là 500.000 đồng.

### Kết quả Phần C

Không xuất hàng: quyền giữ đã hết và hàng đã bán cho người khác. Giữ nguyên bằng chứng thu 900.000 đồng, không giả lập một giao dịch “chưa từng thu”.

Kế toán hoặc bộ phận thanh toán được phân quyền xác minh GD42 tại cổng, độc lập với người bán. Bán hàng ghi nhận không thể thực hiện đơn, đề nghị hoàn đủ với mã yêu cầu riêng liên kết DH42/GD42 và phê duyệt bởi người khác người đề nghị. ERP phản ánh hủy nghĩa vụ/điều chỉnh và khoản còn phải hoàn theo trạng thái thật.

Bộ phận chăm sóc khách hàng hoặc bán hàng thông báo đơn không thể thực hiện do hết hàng và khoản hoàn đang được xử lý. Không nói “đã hoàn” trước khi có xác nhận cuối. Tiếp tục theo dõi đến khi cổng xác nhận hoàn đủ 900.000 đồng rồi mới kết luận tiền ròng bằng 0; chứng từ và số dư ERP cũng phải được đối soát. Nhánh này không có xuất/nhập trả của DH42 và không có khoản hoàn 450.000 đồng của ca chính.

## 11. Checklist nghiệm thu cho BA

- [ ] Số tiền yêu cầu là số nguyên dương; hồ sơ thiếu chứng từ không đi thẳng tới gửi hoàn.
- [ ] Mỗi khoản hoàn nối được với giao dịch thu, căn cứ giảm nghĩa vụ và dòng hàng nếu có.
- [ ] Yêu cầu trùng không tạo thêm tác động; hai khoản hợp lệ cùng số tiền không bị loại chỉ vì bằng tiền.
- [ ] Khoản đang chờ giữ hạn mức; kiểm tra và giữ chỗ không bị vượt khi xử lý đồng thời.
- [ ] Hết thời gian chờ không tự chuyển thành thất bại và không sinh lệnh mới thiếu kiểm soát.
- [ ] Tiền thành công, tiền đang chờ và giá trị đã duyệt được trình bày riêng.
- [ ] Nhập kho theo thực nhận và kiểm đạt, không theo sự kiện hoàn tiền.
- [ ] Sổ công nợ thể hiện đúng chiều: khách còn nợ hay doanh nghiệp còn phải hoàn.
- [ ] Có mốc chốt, bằng chứng nguồn, người xử lý và hạn xử lý cho từng chênh lệch.
- [ ] Người đề nghị khác người duyệt; kho xác nhận thực nhận; kế toán đối soát độc lập.
- [ ] Kiểm tra tính đầy đủ và tính duy nhất ở cấp giao dịch, không chỉ tổng tiền.
- [ ] Đóng hồ sơ dựa trên kết quả đã xác minh, không dựa vào một nhãn trạng thái ở CRM.

**Điểm cần nhớ:** giảm nghĩa vụ, nhận lại hàng và hoàn tiền là ba tác động riêng. Bản đồ liên kết đúng và kiểm soát chống lặp giúp BA chứng minh mỗi tác động xảy ra đúng một lần, đúng đối tượng và có đủ bằng chứng.

