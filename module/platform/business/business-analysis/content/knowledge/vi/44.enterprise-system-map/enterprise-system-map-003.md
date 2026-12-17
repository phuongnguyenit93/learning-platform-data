# Chọn nguồn chuẩn cho khách hàng, đơn, tồn giữ chỗ, tiền thu và công nợ

Một màn hình có thể hiển thị đủ khách hàng, đơn hàng, tồn kho và số tiền đã thanh toán nhưng không có quyền quyết định tất cả những dữ kiện ấy. Trong phân tích nghiệp vụ, chọn **nguồn chuẩn** là xác định hệ thống nào có thẩm quyền ghi nhận một dữ kiện cụ thể, tại một thời điểm và trong một phạm vi rõ ràng.

Mục tiêu không phải tìm một hệ thống “đúng cho mọi thứ”. Mục tiêu là để hai nhóm cùng trả lời được: khi dữ liệu lệch nhau, phải tra đâu, bằng mã nào, và ai được sửa điều gì.

## 1. Sau bài này, bạn làm được gì?

- Chọn nguồn chuẩn theo từng loại dữ liệu thay vì theo tên màn hình.
- Phân biệt nghĩa vụ với khách, tiền thực thu và công nợ đã ghi sổ.
- Đọc tồn vật lý, tồn giữ chỗ và tồn khả dụng mà không cộng hoặc trừ hai lần.
- Ghi quy tắc xử lý khi bản sao cập nhật chậm, sự kiện gửi trùng hoặc khoản thu đến sau khi hết quyền giữ hàng.
- Viết một bảng nguồn chuẩn đủ rõ để nhóm nghiệp vụ, phát triển và kiểm thử dùng chung.

Đây là một phần của bản đồ hệ thống doanh nghiệp: năng lực nào do hệ thống nào chịu trách nhiệm, còn dữ liệu hiển thị ở nơi khác được lấy từ đâu.

## 2. Nguồn chuẩn không đồng nghĩa với nơi hiển thị đẹp nhất

**Nguồn chuẩn** của một dữ kiện là nơi được thống nhất có quyền xác lập hoặc thay đổi dữ kiện đó. Các hệ thống khác có thể lưu bản sao để tìm kiếm, phục vụ khách hoặc lập báo cáo.

Ví dụ, CRM có thể hiển thị “đã thu tiền” để nhân viên hỗ trợ khách. Tuy nhiên, dòng chữ ấy thường là bản sao của kết quả từ cổng thanh toán. Người bán không được sửa CRM thành “đã thu” rồi dùng trạng thái đó làm bằng chứng rằng tiền đã về.

Cần tách ba vai trò:

| Vai trò | Câu hỏi cần trả lời | Ví dụ trong bài |
|---|---|---|
| Chủ nghiệp vụ | Ai chịu trách nhiệm về ý nghĩa và quy tắc của dữ kiện? | Bộ phận bán hàng chịu trách nhiệm nghĩa vụ của đơn với khách |
| Hệ thống nguồn chuẩn | Hệ thống nào có quyền ghi nhận dữ kiện gốc trong phạm vi đã chốt? | Hệ thống bán hàng xác định nghĩa vụ của DH42 |
| Bản sao hoặc dữ liệu suy ra | Nơi nào chỉ nhận kết quả để hiển thị hoặc tính chỉ tiêu? | CRM hiển thị tình trạng thanh toán của đơn |

Một dữ kiện cũng có nhiều ngữ cảnh. CRM có thể quản lý hồ sơ liên hệ hiện tại của khách; tên và địa chỉ đã chốt trên chứng từ ERP lại là dữ kiện lịch sử. Sửa hồ sơ hiện tại không có nghĩa được sửa ngược chứng từ đã phát hành.

Vì vậy, đừng viết “CRM là nguồn chuẩn của mọi thông tin khách hàng”. Hãy viết “CRM quản lý hồ sơ khách KH8 hiện hành; dữ liệu khách đã ghi trên từng chứng từ thuộc hồ sơ chứng từ đó”.

## 3. Bảng chọn nguồn chuẩn cho năm miền dữ liệu

Trong tình huống giả lập của bài, phạm vi các hệ thống được quy định như sau:

| Dữ kiện cần biết | Nguồn chuẩn | Mã hoặc bằng chứng cần tra | Bản sao không được tự quyết |
|---|---|---|---|
| Khách là ai, cơ hội nào dẫn tới đơn? | CRM | KH8, CH42 và liên kết giữa chúng | Bán hàng không tự tạo một khách khác chỉ vì chưa nhận được bản sao |
| Đã cam kết bán gì, bao nhiêu; nghĩa vụ còn lại với khách? | Bán hàng | DH42, dòng L1, số lượng, giá và trả hàng TR42 được chấp nhận | CRM không tự đóng nghĩa vụ chỉ bằng việc đóng cơ hội |
| Có bao nhiêu hàng đạt, đang giữ cho ai, còn khả dụng bao nhiêu? | Kho | GH42, PX42, NK42 và sổ biến động kho | Bán hàng không lấy tồn lưu đệm làm quyền giữ hàng mới |
| Đã thu hoặc hoàn bao nhiêu, kết quả cuối của giao dịch là gì? | Cổng thanh toán | GD42, HT42, mã sự kiện và trạng thái giao dịch | CRM hoặc ERP không tự xác nhận giao dịch cổng thành công |
| Đã ghi nhận chứng từ nào, phải thu còn bao nhiêu sau đối trừ? | ERP | HD42, PT42, DC42 và liên kết đối trừ | Cổng thanh toán không quyết định công nợ kế toán |

Bảng này là quyết định của tình huống, không phải quy luật áp dụng máy móc cho mọi doanh nghiệp. Trong hệ thống khác, dữ liệu chủ khách có thể do một hệ thống quản lý dữ liệu tập trung đảm nhiệm. BA phải xác minh phạm vi thực tế trước khi chốt.

### Vì sao đơn hàng không đủ để trả lời mọi câu hỏi?

- Đơn 900.000 đồng là bằng chứng về cam kết bán, không tự chứng minh đã thu 900.000 đồng.
- Cổng báo thu thành công là bằng chứng thu, không tự chứng minh kho vẫn còn hàng để giao.
- ERP chưa có chứng từ không có nghĩa khách chưa trả tiền.
- Kho đã xuất đủ không tự chứng minh khách đã nhận đủ; cần bằng chứng nhận hàng theo quy trình của đơn.
- CRM báo “hoàn tất” không tự cho biết đã hoàn tiền hay mới hoàn tất xử lý yêu cầu hỗ trợ.

Cụm từ “trạng thái đơn” nên được chia thành các chiều: nghĩa vụ bán, giữ hoặc giao hàng, thu hoặc hoàn tiền, và ghi sổ. Một nhãn tổng hợp không được làm mất các chiều này.

## 4. Chốt định nghĩa trước khi nối dữ liệu

### 4.1. Tồn vật lý, tồn giữ chỗ và tồn khả dụng

Trong bài, chỉ xét hàng đã kiểm đạt ở một kho, không có hàng cách ly hoặc giao dịch khác:

**Tồn khả dụng = tồn vật lý đạt − số lượng đang giữ còn hiệu lực.**

Giữ hai bộ không làm hai bộ biến mất khỏi kho. Đó là hạn chế quyền bán chúng cho đơn khác. Xuất hai bộ mới làm giảm tồn vật lý. Khi xuất hàng từ quyền giữ đã có, phải kết thúc quyền giữ tương ứng; không được vừa trừ xuất vừa để nguyên phần giữ.

Ở một doanh nghiệp thực, công thức khả dụng có thể còn trừ tồn an toàn hoặc các loại phân bổ khác. Không đưa những thành phần ấy vào phép tính của bài khi đề không có.

### 4.2. Nghĩa vụ khách, tiền thu ròng và công nợ

Trong phạm vi giả lập không có phí, thuế hoặc chiết khấu:

- **Giá trị nghĩa vụ bán còn lại:** giá trị hàng khách giữ lại sau các điều chỉnh được chấp nhận.
- **Tiền thu ròng:** tổng tiền thu thành công trừ tổng tiền hoàn thành công.
- **Phải thu còn lại:** số dư do ERP xác định từ chứng từ và các khoản đối trừ đã ghi nhận.

Ba đại lượng có thể cùng bằng một con số nhưng không phải một dữ kiện.

Ví dụ, ngay sau khi thu đủ nhưng trước khi ERP ghi sổ, cổng có bằng chứng thu còn ERP chưa có HD42 và PT42. Không được gọi trạng thái ấy là “khách còn nợ 900.000” chỉ vì chưa có phiếu thu ERP; cũng không được nói “ERP đã đối trừ xong” khi việc ghi sổ chưa diễn ra.

Khi trả một phần hàng của đơn đã thanh toán đủ, chứng từ giảm nghĩa vụ và khoản hoàn phải được liên kết. Trong khoảng chờ hoàn, có thể phát sinh khoản phải trả lại hoặc số dư có của khách theo thiết kế kế toán. Đừng ép mọi trạng thái trung gian thành “phải thu bằng 0” rồi mất dấu khoản phải hoàn.

### 4.3. Số tiền của lệnh khác với số dư

Số tiền trên yêu cầu thu hoặc hoàn phải là **số nguyên dương tính bằng đồng**. Kiểm tra này đứng trước xử lý lệnh. Nó không chứng minh giao dịch đã thành công.

Tiền thu ròng hoặc số dư công nợ có thể bằng 0. Một số dư 0 không phải một lệnh hoàn 0 đồng.

## 5. Nguồn chuẩn còn cần mã nối và thời điểm

Hai hệ thống chỉ có thể đối chiếu được nếu biết chúng đang nói về cùng đối tượng và cùng cấp chi tiết.

| Đối tượng | Mã của tình huống | Cấp chi tiết và ý nghĩa liên kết |
|---|---|---|
| Khách và cơ hội | KH8, CH42 | CH42 thuộc KH8; đây là nguồn hình thành đơn |
| Đơn và dòng hàng | DH42, L1 | L1 có 2 bộ X, mỗi bộ 450.000 đồng |
| Giữ và xuất kho | GH42, PX42 | Gắn về DH42/L1; giữ 2 rồi xuất 2 |
| Thu tiền và thông báo | GD42, E7 | GD42 là giao dịch thu; E7 là sự kiện của giao dịch, không phải một lần thu mới |
| Chứng từ ban đầu | HD42, PT42 | Phải thu và tiền thu được đối trừ cho cùng đơn |
| Trả hàng và nhập lại | TR42, NK42 | Trả 1 bộ của L1; NK42 chứng minh kho thực nhận và kiểm đạt |
| Điều chỉnh và hoàn tiền | DC42, HT42 | Giảm 450.000 đồng và hoàn 450.000 đồng cho phần trả |

Không dùng số tiền làm khóa nối: nhiều đơn có thể cùng giá trị. Không dùng tên khách làm khóa: tên có thể trùng hoặc đổi.

Với mỗi bản sao, BA cần yêu cầu tối thiểu:

- Mã đối tượng nguồn và mã đối tượng đích.
- Trạng thái nguồn có nghĩa gì, đặc biệt là “đang xử lý” so với “thành công”.
- Thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận được thông tin.
- Mã sự kiện để nhận diện bản gửi lại.
- Dấu vết lần đối soát gần nhất và trạng thái còn chờ.

**Mới nhận nhất không đồng nghĩa đúng nhất.** Thông báo đến muộn có thể mô tả một sự kiện cũ. Sự kiện thất lạc khiến bản sao thiếu dữ liệu, không làm giao dịch nguồn tự biến mất.

Với E7 gửi lại, việc xử lý phải không tạo thêm tác động nghiệp vụ. Tùy hợp đồng tích hợp, khóa chống trùng có thể bao gồm hệ thống phát và mã sự kiện; cấp giao dịch cũng cần ngăn ghi nhận trùng cùng GD42 khi các thông báo khác nhau cùng mô tả một kết quả thu. BA phải chốt ý nghĩa các khóa, không chỉ yêu cầu chung chung “chống trùng”.

## 6. Thực hành: chọn nơi trả lời cho DH42

### Đề bài

Cửa hàng bán hai bộ X, giá 450.000 đồng mỗi bộ. Bỏ qua phí, thuế, chiết khấu. Mọi thời điểm cùng ngày theo giờ Việt Nam. Không có biến động khác ngoài dữ kiện dưới đây.

| Giờ | Dữ kiện |
|---|---|
| 08:55 | CRM ghi nhận cơ hội CH42 của KH8 được chấp nhận |
| 09:00 | Bán hàng tạo DH42, dòng L1, số lượng 2; hạn giữ đến 09:15 |
| 09:01 | Kho có 3 bộ đạt, tạo GH42 giữ 2 bộ cho DH42 |
| 09:05 | Cổng xác nhận GD42 thu 900.000 đồng qua sự kiện E7 |
| 09:06 | Cổng gửi lại E7 |
| 10:00 | Kho xuất 2 bộ theo PX42 cho L1 |
| 11:00 | Khách xác nhận đã nhận đủ |
| 11:02 | ERP ghi HD42: phải thu 900.000 đồng; PT42 đối trừ đủ số tiền đã thu |
| 15:00 | Bán hàng ghi TR42 trả 1 bộ; kho nhận NK42, kiểm đạt và nhập lại |
| 15:30 | ERP ghi DC42 giảm nghĩa vụ 450.000 đồng; cổng xác nhận HT42 hoàn đủ 450.000 đồng |

Mỗi yêu cầu hoàn phải có người duyệt khác người đề nghị. Kho xác nhận hàng thực nhận; kế toán đối soát độc lập. Người bán không được tự ghi giao dịch cổng.

Hãy hoàn thành bốn việc:

1. Với mỗi câu hỏi “khách nào, nghĩa vụ bao nhiêu, còn bán được bao nhiêu, thu ròng bao nhiêu, công nợ đã ghi sổ ra sao”, chỉ rõ nguồn và mã cần tra.
2. Lập bảng ở 09:06, 11:02 và 15:30. Phân biệt dữ kiện đã biết với dữ kiện chưa ghi nhận.
3. Giải thích vì sao hai lần nhận E7 không được tạo hai khoản thu.
4. Chọn cách xử lý nếu CRM báo đã hoàn nhưng HT42 tại cổng vẫn đang chờ, thay vì đã thành công như luồng chính.

Tự làm trước khi đọc phần tiếp theo.

## 7. Tự đối chiếu: cùng một đơn, nhiều nguồn có thẩm quyền

### 7.1. Bảng trạng thái theo nguồn

| Nguồn và dữ kiện | 09:06 | 11:02 | 15:30 |
|---|---|---|---|
| CRM: định danh và nguồn cơ hội | KH8, CH42 đã được chấp nhận | Vẫn dùng KH8/CH42 để nối mã | Vẫn dùng KH8/CH42; không tự suy ra CRM đã cập nhật hoàn tiền |
| Bán hàng: nghĩa vụ và thực hiện | DH42/L1: 2 bộ, 900.000 đồng; chưa xuất | Đã giao đủ 2 bộ và có xác nhận nhận; nghĩa vụ bán 900.000 đồng | TR42 chấp nhận trả 1 bộ; bán ròng 1 bộ, nghĩa vụ còn 450.000 đồng |
| Kho: vật lý / đang giữ / khả dụng | 3 / 2 / 1 bộ | 1 / 0 / 1 bộ sau PX42 | 2 / 0 / 2 bộ sau NK42 kiểm đạt |
| Cổng: thu / hoàn thành công / thu ròng | 900.000 / 0 / 900.000 đồng; một GD42 | 900.000 / 0 / 900.000 đồng | 900.000 / 450.000 / 450.000 đồng |
| ERP: chứng từ và công nợ | Chưa có HD42/PT42 theo dữ kiện; chưa thể gọi là đã ghi sổ và đối trừ | HD42 900.000, PT42 đối trừ 900.000; phải thu còn 0 | DC42 giảm 450.000, hoàn HT42 đã xác nhận và được đối soát với điều chỉnh; công nợ còn 0 theo luồng hoàn tất |

Dòng ERP tại 15:30 mô tả trạng thái đích của tình huống sau xử lý liên kết điều chỉnh và hoàn. Nếu thực tế ERP mới ghi DC42 nhưng chưa đối trừ khoản hoàn, phải hiển thị phần còn chờ, không suy ra đã tất toán chỉ từ thông báo của cổng.

Bảng cho thấy các số bằng nhau chưa đủ để chứng minh đồng bộ. Phải cùng kiểm tra loại dữ kiện, mã nối, trạng thái cuối và thời điểm.

### 7.2. Kiểm tra bằng những phép tính nhỏ

- Ban đầu: 2 × 450.000 = **900.000 đồng**.
- 09:06: 3 bộ vật lý − 2 bộ giữ = **1 bộ khả dụng**. E7 gửi lại không làm tăng tiền thành 1.800.000 đồng.
- 11:02: 3 − 2 xuất = **1 bộ vật lý**, quyền giữ đã kết thúc. ERP: 900.000 phải thu − 900.000 đối trừ = **0**.
- 15:30: 1 + 1 nhập đạt = **2 bộ vật lý**. Bán ròng 2 − 1 = **1 bộ**. Thu ròng 900.000 − 450.000 = **450.000 đồng**.

Phép đối chiếu cuối kỳ “nghĩa vụ còn lại bằng thu ròng” đúng ở trạng thái hoàn tất này. Không biến nó thành điều kiện bắt buộc tại mọi thời điểm, vì chứng từ, tiền và hàng có thể đang ở những bước khác nhau.

### 7.3. Nếu CRM báo đã hoàn nhưng cổng vẫn chờ

Đây là một biến thể, không phải cộng thêm một lần hoàn vào luồng chính:

1. Nhân viên hỗ trợ tra đúng HT42 ở cổng, không dùng riêng nhãn trên CRM để kết luận.
2. Nếu cổng còn chờ, ghi rõ “hoàn đang xử lý”; chưa đưa 450.000 đồng vào tổng hoàn thành công.
3. Kế toán giữ mục chờ đối soát, kiểm tra liên kết với DC42 và yêu cầu đã duyệt.
4. Không tạo lệnh hoàn thứ hai chỉ để “làm cho hai màn hình khớp”.
5. Sau khi có kết quả cuối, cập nhật bản sao và lưu bằng chứng xử lý.

Không xóa dấu vết ban đầu khi sửa bản sao. Sai lệch trạng thái là thông tin cần điều tra, không phải lý do sửa giao dịch gốc tùy ý.

## 8. Nhánh độc lập: thu đến sau khi hết quyền giữ

### Đề bài ngắn

Bắt đầu lại từ 09:01: kho có 3 bộ đạt và giữ 2 bộ cho DH42. Không nhận được E7 trước hạn. Lúc 09:15, kho giải phóng quyền giữ. Lúc 09:16, toàn bộ hàng khả dụng được bán cho người khác. Đến 09:18 mới nhận được kết quả GD42 thu 900.000 đồng. Không được bán âm và không chờ bổ sung hàng.

Nguồn nào quyết định “đã thu”? Nguồn nào quyết định “còn hàng”? Có được giao DH42 vì cổng đã thu thành công không?

### Tự đối chiếu

Hai kết luận đều đúng nhưng thuộc hai miền khác nhau:

- Cổng xác nhận đã thu 900.000 đồng theo GD42.
- Kho xác nhận quyền giữ GH42 đã hết và không còn hàng khả dụng để cấp cho DH42.

Khoản thu đến muộn không tự phục hồi GH42 và không tạo quyền lấy hàng của đơn khác. Bán hàng giữ bằng chứng đã thu, không xuất hàng cho DH42 và mở xử lý hoàn đủ theo chính sách của nhánh.

Trong cách phân công của bài:

- **Kế toán** xác minh GD42 và tình trạng thu tại cổng hoặc bảng kê, kiểm tra chưa có khoản hoàn tương ứng.
- **Bán hàng hoặc hỗ trợ khách** thông báo không thể giao vì quyền giữ đã hết và hàng không còn; nói rõ đang xử lý hoàn, không nói “đã hoàn” trước xác nhận cuối.
- **Người có thẩm quyền khác người đề nghị** duyệt yêu cầu hoàn.
- **Vai trò được phép thao tác cổng** thực hiện hoàn theo yêu cầu đã duyệt với mã riêng; người bán không tự ghi giao dịch.
- **Kế toán** theo dõi kết quả cuối và đối soát, sau đó cập nhật hồ sơ đơn qua luồng được phép.

Chưa có mã hoàn và xác nhận hoàn trong dữ kiện nhánh. Vì vậy, chưa được kết luận thu ròng bằng 0. Thu ròng chỉ về 0 sau khi khoản hoàn đủ 900.000 đồng được xác nhận thành công. Nhánh này độc lập với TR42/HT42 hoàn một phần ở luồng chính.

## 9. Cách BA lập thỏa thuận nguồn chuẩn

Một bảng ghi “CRM: khách, ERP: tiền” còn quá mơ hồ. Với từng dữ kiện, hãy đi theo trình tự:

### Bước 1: Đặt đúng câu hỏi nghiệp vụ

Thay “tiền của đơn ở đâu?” bằng:

- Khách phải trả bao nhiêu theo cam kết đang có hiệu lực?
- Cổng đã xác nhận thu bao nhiêu?
- Có bao nhiêu tiền đang yêu cầu hoàn và bao nhiêu đã hoàn thành công?
- ERP đã ghi nhận và đối trừ bao nhiêu?

Mỗi câu hỏi có thể dẫn đến một nguồn khác nhau.

### Bước 2: Chốt phạm vi và cấp chi tiết

Một kho hay toàn doanh nghiệp? Một dòng hàng hay cả đơn? Một giao dịch thu hay tổng của khách? Chứng từ đã ghi sổ hay yêu cầu nháp?

Tổng theo đơn không thay thế được bằng chứng theo giao dịch. Tổng tồn toàn doanh nghiệp không đủ để hứa giao từ một kho cụ thể.

### Bước 3: Chốt quyền ghi, đường cập nhật và quyền sửa

Ví dụ:

> Cổng thanh toán xác lập trạng thái cuối của GD42/HT42. Hệ thống bán hàng và CRM nhận bản sao để phục vụ khách. Khi bản sao khác nguồn, bộ phận vận hành kiểm tra theo mã giao dịch và cập nhật lại qua luồng tích hợp có lưu vết. Không cho người bán tự đánh dấu một giao dịch cổng thành công.

Người có quyền xem không mặc nhiên có quyền sửa. Người có quyền sửa bản sao không mặc nhiên có quyền tạo giao dịch nguồn.

### Bước 4: Định nghĩa xử lý độ trễ và sai lệch

Phải phân biệt ít nhất:

| Trường hợp | Cách hiểu | Hướng xử lý |
|---|---|---|
| Bản sao chưa nhận sự kiện | Chưa đủ bằng chứng tại nơi hiển thị | Tra nguồn, bổ sung bản sao theo luồng kiểm soát |
| Một sự kiện nhận hai lần | Một sự kiện nghiệp vụ được giao lại | Ghi nhận lần giao lại nhưng không tạo thêm tác động |
| Sự kiện đến không đúng thứ tự | Thứ tự nhận không phản ánh thứ tự nghiệp vụ | Xét vòng đời, thời điểm và kết quả tại nguồn; không lùi trạng thái cuối vì thông báo cũ |
| Thiếu sự kiện | Không thể chỉ trông chờ thông báo đẩy | Đối soát theo mã đối tượng với nguồn, phát hiện dòng thiếu |
| Hai nguồn nói về hai miền khác nhau | Có thể không có mâu thuẫn thực sự | Giữ cả hai sự thật, như “đã thu nhưng không còn hàng” |

Ngưỡng bao lâu thì chuyển một mục chờ sang cần điều tra phải được thống nhất với đội vận hành. Nếu chưa có dữ kiện về thời hạn, ghi “cần chốt”, không tự hứa một số phút với khách.

### Bước 5: Chốt bằng chứng nghiệm thu

Một số tiêu chí có thể kiểm tra ngay trên tình huống:

- Nhận E7 lúc 09:05 rồi lại lúc 09:06 vẫn chỉ ghi nhận tổng thu thành công 900.000 đồng cho GD42.
- Màn hình tồn ở 09:06 phân biệt 3 bộ vật lý, 2 bộ giữ và 1 bộ khả dụng.
- Chưa có HD42/PT42 thì không hiển thị “ERP đã đối trừ”.
- HT42 chưa thành công thì CRM không được coi đó là bằng chứng hoàn thành công; hồ sơ phải chỉ được nguồn và mã kiểm tra.
- Người đề nghị không duyệt chính yêu cầu hoàn; kho chỉ xác nhận thực nhận, kế toán đối soát độc lập.
- Khi GD42 đến sau khi GH42 hết hiệu lực và kho đã hết hàng, không tái tạo quyền giữ hoặc xuất âm.
- Mỗi sai lệch có người xử lý, mã nguồn và bằng chứng đóng; không đóng chỉ vì các nhãn đã giống nhau.

## 10. Mẫu đầu ra tối thiểu

BA có thể bắt đầu với một dòng như sau rồi áp dụng cho các miền còn lại:

| Thuộc tính | Nội dung mẫu |
|---|---|
| Câu hỏi nghiệp vụ | GD42 đã thu thành công bao nhiêu? |
| Định nghĩa dữ kiện | Số tiền thu được xác nhận thành công tại cổng, đơn vị đồng |
| Nguồn chuẩn | Cổng thanh toán |
| Khóa nối | Mã cổng + GD42; liên kết về DH42 |
| Bằng chứng sự kiện | E7 và trạng thái giao dịch được kiểm tra |
| Nơi nhận bản sao | Bán hàng, CRM; ERP nhận dữ liệu phục vụ ghi sổ và đối soát |
| Quy tắc lặp | E7 gửi lại không tạo khoản thu hay phiếu thu bổ sung |
| Trạng thái chưa chắc chắn | Chờ xác minh tại nguồn; không mặc định thành công hoặc thất bại |
| Vai trò xử lý lệch | Vận hành kiểm tra tích hợp; kế toán xác minh và đối soát tiền |
| Cách đóng lệch | Nguồn và bản sao khớp theo mã, số tiền, trạng thái; lưu dấu vết kiểm tra |

### Câu hỏi tự kiểm tra cuối bài

1. Bảng nguồn chuẩn có nói rõ **dữ kiện nào**, hay chỉ liệt kê tên hệ thống?
2. Có dùng trạng thái đơn để thay cho trạng thái thu tiền hoặc công nợ không?
3. Có nhầm “chưa nhận được” với “chưa xảy ra” không?
4. Có phân biệt quyền giữ còn hiệu lực với hàng vật lý không?
5. Có dùng cùng mã sự kiện hai lần như hai giao dịch không?
6. Có giữ được tình trạng chờ xử lý thay vì ép các màn hình khớp ngay không?
7. Người sửa bản sao, người duyệt hoàn và người đối soát có đúng phạm vi trách nhiệm không?

**Điểm cần nhớ:** nguồn chuẩn được chọn theo ý nghĩa của dữ kiện và quyền quyết định, không theo nơi nhận tin gần nhất. CRM trả lời về khách và cơ hội; bán hàng về nghĩa vụ; kho về hàng và quyền giữ; cổng về thu, hoàn; ERP về chứng từ và công nợ. Bản đồ tốt giữ được các ranh giới ấy ngay cả khi hệ thống cập nhật lệch thời điểm.
