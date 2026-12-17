# Đọc ma trận trạng thái khi đơn đã trả tiền nhưng kho chưa xuất hàng

## Mục tiêu bài học

Trong bản đồ hệ thống doanh nghiệp, một đơn hàng không có một trạng thái duy nhất dùng được cho mọi bộ phận. “Đã thanh toán” trả lời câu hỏi về tiền; “đã giữ hàng” trả lời câu hỏi về quyền phân bổ tồn; “đã xuất kho” và “khách đã nhận” lại trả lời những câu hỏi khác. BA cần đọc các trạng thái này cùng nhau để phân biệt một bước chờ hợp lệ với một ngoại lệ cần xử lý.

Sau bài này, bạn có thể:

- Lập ma trận trạng thái cho một đơn đi qua CRM, bán hàng, kho, cổng thanh toán và ERP.
- Chỉ ra nguồn xác nhận cho từng sự thật, thay vì lấy một nhãn tổng hợp làm bằng chứng cho tất cả.
- Đối chiếu lượng hàng, tiền và nghĩa vụ với khách tại một thời điểm xác định.
- Xử lý tình huống tiền được xác nhận khi quyền giữ hàng đã hết mà không xuất âm, ghi thu trùng hoặc hoàn trùng.
- Diễn đạt tiêu chí nghiệm thu và trách nhiệm kiểm chứng cho những trạng thái chưa khớp.

## 1. Đã trả tiền không đồng nghĩa đã xuất hàng

Xét một cửa hàng bán hai bộ hàng X, mỗi bộ 450.000 đồng. Đơn DH42 trị giá 900.000 đồng, bỏ qua phí, thuế và chiết khấu.

Tại một thời điểm, các phát biểu sau có thể đồng thời đúng:

> Cổng đã xác nhận thu đủ 900.000 đồng. Kho vẫn đang giữ hai bộ cho đơn. Kho chưa xuất bộ nào. Khách chưa nhận hàng.

Đây chưa phải mâu thuẫn. Tiền, giữ hàng, xuất hàng và nhận hàng là những sự thật riêng, do những nguồn khác nhau xác nhận. Vấn đề chỉ xuất hiện khi trạng thái kết hợp vi phạm một quy tắc: chẳng hạn quyền giữ đã hết nhưng đơn vẫn được coi là sẵn sàng xuất, hoặc một sự kiện thu gửi lại làm tăng tiền đã thu lần thứ hai.

Một cách đọc hữu ích là tách trạng thái đơn thành các chiều:

| Chiều trạng thái | Câu hỏi cần trả lời | Ví dụ nhãn có nghĩa rõ |
|---|---|---|
| Cam kết bán hàng | Cửa hàng còn phải thực hiện điều gì với khách? | Chờ giao đủ hai bộ; đã giao đủ; đã chấp nhận trả một bộ |
| Thanh toán | Có bằng chứng tiền đã thu hoặc đã hoàn chưa? | Đã thu đủ; hoàn đang chờ; đã hoàn xác nhận |
| Phân bổ và thực hiện kho | Hàng đang được giữ, đã xuất hay đã nhập lại? | Giữ hai bộ còn hạn; đã xuất hai bộ; đã nhận lại một bộ đạt |
| Chứng từ và công nợ | Khoản phải thu, tiền thu và điều chỉnh đã được ghi nhận, đối trừ thế nào? | Chờ ghi nhận; đã đối trừ; còn khoản chờ xử lý |
| Quan hệ khách hàng | Cơ hội và thông tin khách đang ở giai đoạn nào? | Cơ hội được chấp nhận; ghi chú phục vụ khách |

Không gộp mọi chiều vào một cột “Hoàn tất”. Một đơn có thể hoàn tất giao hàng nhưng chưa đối soát xong; cũng có thể đã thu tiền nhưng không còn khả năng giao hàng.

## 2. Ai có quyền xác nhận sự thật nào?

Ma trận phải bắt đầu từ ranh giới trách nhiệm của hệ thống. Trong tình huống này:

| Hệ thống | Dữ kiện có thẩm quyền xác nhận trong bài | Không được suy ra chỉ từ hệ thống này |
|---|---|---|
| CRM | Khách KH8, cơ hội CH42 được chấp nhận | Tiền thực thu, số tồn khả dụng hoặc khách đã nhận hàng |
| Bán hàng | Đơn DH42, dòng L1, số lượng và nghĩa vụ với khách, yêu cầu trả TR42 | Một giao dịch cổng đã thành công nếu chưa có bằng chứng nguồn |
| Kho | Giữ GH42, xuất PX42, nhận và kiểm đạt NK42, tồn khả dụng | Giá trị tiền đã hoàn hoặc công nợ kế toán |
| Cổng thanh toán | Kết quả thu GD42, sự kiện E7, kết quả hoàn HT42 | Kho đã xuất hàng hoặc ERP đã ghi đủ chứng từ |
| ERP | Chứng từ HD42, PT42, DC42 và công nợ sau đối trừ | Tự thay thế sự kiện thực xuất, thực nhập hay kết quả giao dịch cổng |

“Nguồn có thẩm quyền” là nơi xác minh sự thật nghiệp vụ tương ứng. Nó không có nghĩa mọi hệ thống khác phải nhận và hiển thị sự thật đó ngay lập tức. Một bản sao cập nhật chậm cần được nhận diện là bản sao, không được dùng để sửa ngược nguồn chỉ nhằm làm các màn hình giống nhau.

### Nối mã trước khi so trạng thái

Đơn vị đối chiếu là cùng một giao dịch nghiệp vụ, không phải các dòng có vẻ giống nhau về số tiền.

| Mã | Vai trò trong chuỗi | Quan hệ cần giữ |
|---|---|---|
| KH8, CH42 | Khách và cơ hội | CH42 thuộc KH8, tạo ra DH42 |
| DH42, L1 | Đơn và dòng hàng | L1 gồm hai bộ X, tổng 900.000 đồng |
| GH42, PX42 | Giữ và xuất kho | Giữ, xuất đúng DH42/L1 |
| GD42, E7 | Giao dịch thu và sự kiện báo kết quả | E7 báo kết quả của GD42 gắn DH42 |
| HD42, PT42 | Chứng từ phải thu và thu tiền | Ghi nhận, đối trừ cho DH42 |
| TR42, NK42 | Trả hàng và nhận lại | Trả một bộ từ L1, kho nhận và kiểm đạt |
| DC42, HT42 | Điều chỉnh và hoàn tiền | Giảm nghĩa vụ 450.000 đồng, hoàn tương ứng việc trả hàng |

Mã giao dịch và mã sự kiện có mục đích khác nhau. Hai lần nhận cùng E7 không phải hai lần thu. Tương tự, việc gửi lại yêu cầu kiểm tra một khoản hoàn không chứng minh có thêm một khoản hoàn mới.

## 3. Một ô trạng thái tốt cần có gì?

Một ô chỉ ghi “Đã xong” thường không đủ để điều tra. Với các chiều quan trọng, nên đọc được tối thiểu:

1. **Đối tượng:** đơn, dòng hàng, giao dịch hoặc chứng từ nào?
2. **Giá trị và đơn vị:** hai bộ, 900.000 đồng hay một chứng từ?
3. **Trạng thái:** được xác nhận, đang chờ, bị từ chối hay chưa biết?
4. **Mốc thời gian:** sự việc xảy ra khi nào và hệ thống biết lúc nào?
5. **Bằng chứng:** mã nguồn hoặc bản ghi nào cho phép kiểm tra lại?

Ví dụ: “GD42 thu thành công 900.000 đồng; E7 nhận lúc 09:05, nhận lại lúc 09:06; hiệu lực thu một lần” hữu ích hơn “Thanh toán OK”.

### Không đánh đồng chưa có dữ liệu với kết quả thất bại

- **Chưa xác nhận thu:** chưa đủ bằng chứng để kết luận đã thu hoặc chưa thu.
- **Thu thất bại:** có kết quả nguồn xác nhận thất bại cho giao dịch cụ thể.
- **Hoàn đang chờ:** đã có quá trình hoàn nhưng chưa có kết quả cuối cùng chứng minh tiền đã hoàn thành công.
- **Chưa đối trừ ở ERP:** không có nghĩa tiền chưa vào cổng.

Khi một sự kiện đến muộn, cần tách thời điểm phát sinh giao dịch ở nguồn và thời điểm hệ thống bán hàng nhận kết quả. Nếu dữ liệu chỉ cho biết giờ nhận, ghi đúng giờ nhận; không tự suy ra giờ tiền thực sự được thu.

## 4. Dữ kiện để lập ma trận DH42

Mọi thời điểm dưới đây cùng ngày theo giờ Việt Nam. Kho đầu ngày có ba bộ X đạt chất lượng. Hệ thống bán hàng xác định nghĩa vụ với khách; CRM quản lý khách và cơ hội; kho quản lý tồn khả dụng; cổng xác nhận thu, hoàn; ERP quản lý chứng từ và công nợ.

| Giờ | Sự kiện trong luồng chính |
|---|---|
| 08:55 | CRM chấp nhận cơ hội CH42 của KH8. |
| 09:00 | Tạo DH42 từ CH42; L1 có hai bộ X; hạn giữ đến 09:15. |
| 09:01 | Kho tạo GH42, giữ hai bộ cho DH42. |
| 09:05 | Cổng GD42 thu đủ 900.000 đồng, thông báo bằng E7. |
| 09:06 | E7 được gửi lại, không có giao dịch thu mới. |
| 10:00 | Kho xuất hai bộ bằng PX42 cho L1. |
| 11:00 | Khách xác nhận nhận đủ hai bộ. |
| 11:02 | ERP tạo HD42 ghi nhận 900.000 đồng phải thu, PT42 đối trừ số đã thu. |
| 15:00 | Bán hàng có TR42 trả một bộ; kho nhận NK42, kiểm đạt rồi nhập lại. |
| 15:30 | ERP có DC42 giảm nghĩa vụ 450.000 đồng; cổng HT42 hoàn đủ 450.000 đồng. |

Trong luồng chính, kết quả thu đã được xác nhận trước hạn giữ và kho xuất theo PX42. Không dùng thời hạn 09:15 để tự kết luận GH42 đã bị giải phóng trong luồng này. Cơ chế chuyển từ giữ tạm sang phân bổ cho đơn đã thanh toán cần được đặc tả trong thiết kế thật; dữ kiện bài đã xác nhận kết quả xuất. Việc giải phóng quyền giữ tại 09:15 chỉ xảy ra trong nhánh độc lập ở phần sau.

## 5. Ma trận trạng thái tại ba thời điểm

Ma trận sau mô tả trạng thái nghiệp vụ từ bằng chứng đã cho, không khẳng định tên nhãn màn hình của từng phần mềm. Tại mỗi mốc, xét sau khi các sự kiện đúng mốc đó đã được ghi nhận như đề bài mô tả.

| Chiều / hệ thống | 09:06 | 11:02 | 15:30 |
|---|---|---|---|
| CRM | CH42 đã được chấp nhận, liên kết DH42 | Không có dữ kiện thay đổi CH42 | Không có dữ kiện thay đổi CH42; không suy ra nhãn hoàn tiền của CRM |
| Nghĩa vụ ở bán hàng | DH42 đã thu đủ; còn phải giao hai bộ L1 | Đã giao đủ hai bộ, khách xác nhận nhận lúc 11:00 | TR42 trả một bộ đã xử lý; còn một bộ bán ròng, nghĩa vụ tiền còn 450.000 đồng |
| Kho vật lý đạt | 3 bộ | 1 bộ | 2 bộ sau NK42 kiểm đạt và nhập lại |
| Hàng đang giữ | 2 bộ theo GH42 | 0 bộ; hai bộ đã xuất theo PX42 | 0 bộ |
| Tồn khả dụng | 1 bộ | 1 bộ | 2 bộ |
| Cổng thanh toán | GD42 thu 900.000 đồng một lần; E7 gửi lại không tăng số thu | Thu lũy kế 900.000 đồng; chưa có hoàn trong dữ kiện | Thu 900.000 đồng, HT42 hoàn 450.000 đồng, tiền thu ròng 450.000 đồng |
| ERP | Chưa có HD42/PT42 theo dòng thời gian; không suy ra đã đối trừ | HD42 phải thu 900.000 đồng, PT42 đối trừ đủ; phải thu còn 0 | DC42 giảm nghĩa vụ 450.000 đồng và khoản hoàn được đối chiếu; công nợ bằng 0 |
| Kết luận | Đã thu, chưa xuất; đây là trạng thái trung gian hợp lệ | Hàng đã giao và phải thu đã được tất toán | Hàng, tiền và điều chỉnh khớp với việc bán ròng một bộ |

Hai điểm đặc biệt dễ đọc sai:

**Tại 09:06, hai bộ đang giữ vẫn nằm trong kho vật lý.** Giữ hàng chỉ làm giảm phần được phép bán cho đơn khác, chưa phải xuất. Vì thế không tính tồn vật lý bằng một bộ tại mốc này.

**Tại 15:30, công nợ bằng 0 không có nghĩa cửa hàng không giữ tiền.** Cửa hàng còn thu ròng 450.000 đồng cho một bộ bán ròng. Công nợ là phần còn phải thanh toán sau ghi nhận, đối trừ và hoàn, không phải tổng tiền đã thu trong lịch sử.

### Kiểm tra bằng các phép tính độc lập

Trong bài này không có tồn hỏng, cách ly hoặc quyền giữ cho đơn khác ở các mốc của luồng chính:

```text
Tồn khả dụng = Tồn vật lý đạt - Số lượng đang giữ

09:06: 3 - 2 = 1 bộ
11:02: 1 - 0 = 1 bộ
15:30: 2 - 0 = 2 bộ

Tồn cuối = Tồn đầu - Xuất + Nhập lại đạt
15:30: 3 - 2 + 1 = 2 bộ

Số bộ bán ròng = Số bộ đã giao - Số bộ đã trả được chấp nhận
15:30: 2 - 1 = 1 bộ

Tiền thu ròng = Thu thành công - Hoàn thành công
15:30: 900.000 - 450.000 = 450.000 đồng

Nghĩa vụ tiền sau điều chỉnh = 900.000 - 450.000 = 450.000 đồng
```

Tại 11:02, số phải thu sau đối trừ là 900.000 − 900.000 = 0. Tại 15:30, nghĩa vụ sau điều chỉnh và tiền thu ròng cùng bằng 450.000 đồng, phù hợp công nợ bằng 0 trong dữ kiện bài. Đây là phép kiểm tra nghiệp vụ, không phải hướng dẫn hạch toán tài khoản hoặc kết luận về thời điểm ghi nhận doanh thu.

Tại 09:06, chưa có HD42/PT42 không làm mất sự thật đã thu tiền. Ngược lại, không được tự điền “ERP đã đối trừ” chỉ để các cột trông nhất quán. Cần ghi rõ khoản thu đã có ở cổng và phần ghi nhận ERP còn chờ theo tiến trình.

## 6. Đọc chênh lệch: chờ hợp lệ, cập nhật chậm hay vi phạm?

Hãy kiểm tra cả bằng chứng, hạn xử lý và quy tắc, không chỉ so tên trạng thái.

| Tổ hợp quan sát | Cách đọc | Việc BA cần làm rõ |
|---|---|---|
| Đã thu đủ, giữ hàng còn hiệu lực, chưa xuất | Có thể là chờ thực hiện bình thường | Ai chịu trách nhiệm xuất, mốc cần kiểm tra tiếp và điều kiện chuyển trạng thái? |
| Cổng đã thu nhưng bán hàng chưa ghi nhận | Có thể là sự kiện chưa được nhận hoặc xử lý | Nối đúng GD42, kiểm tra giờ nhận và lịch sử xử lý; chưa tạo lần thu mới |
| Kho đã xuất nhưng bán hàng vẫn chờ xuất | Có thể là bản sao cập nhật chậm | Kiểm tra PX42 theo L1 trước khi yêu cầu kho xuất lại |
| CRM báo đã hoàn, cổng HT42 còn chờ | Chưa đủ bằng chứng hoàn thành công | Tra trạng thái HT42 ở cổng, giữ dòng chờ đối soát; không phát sinh lệnh thứ hai |
| Thu đã xác nhận, giữ đã hết, không còn hàng khả dụng | Không thể tiếp tục luồng giao hàng thông thường theo chính sách bài | Xử lý ngoại lệ không giao được và hoàn tiền có kiểm soát |
| Cùng E7 được tính thành hai khoản thu | Vi phạm tính duy nhất của hiệu lực tài chính | Phân biệt số lần nhận với số lần áp dụng; truy vết và xử lý sai lệch |

Chưa có thời hạn cam kết xuất hàng trong luồng chính nên không tự kết luận “trễ SLA” tại 09:06. Nếu cần đo thời gian chờ, phải thống nhất điểm bắt đầu và kết thúc. Với dữ kiện đã cho, khoảng từ xác nhận thu lúc 09:05 đến xuất lúc 10:00 là 55 phút. Đây là một khoảng chờ quan sát được, không tự nó chứng minh hiệu suất tốt hay xấu.

## 7. Nhánh độc lập: kết quả thu đến sau khi hàng đã bán hết

Nhánh này bắt đầu lại từ 09:01, không nối tiếp việc xuất và trả hàng của luồng chính:

- Kho đang giữ hai bộ cho DH42.
- Không có E7 trước hạn giữ.
- 09:15: kho giải phóng quyền giữ.
- 09:16: kho bán hết hàng cho người khác.
- 09:18: hệ thống mới nhận kết quả thu 900.000 đồng.
- Chính sách không cho bán âm và không chờ bổ sung hàng.

Không gán PX42, NK42 hoặc HT42 của luồng chính vào nhánh này. Dữ kiện chỉ xác định giờ nhận kết quả; chưa cho giờ phát sinh giao dịch thực tế ở cổng.

### Ma trận để quyết định tại 09:18

| Chiều | Điều biết được | Điều không được làm |
|---|---|---|
| Tiền | Có kết quả thu 900.000 đồng cần xác minh đúng GD42/DH42 ở cổng | Đổi thành “chưa thu” vì đơn không còn hàng |
| Quyền giữ | Quyền giữ đã được giải phóng lúc 09:15 | Khôi phục GH42 bằng cách ghi đè lịch sử |
| Khả năng giao | Sau 09:16 không còn hàng khả dụng; chính sách không cho chờ hàng | Xuất âm, lấy hàng đã phân bổ cho đơn khác hoặc hứa giao sau |
| Bán hàng | Cần chuyển sang xử lý ngoại lệ không thể giao | Đánh dấu đã giao chỉ vì đã có tiền |
| Hoàn tiền | Cần đề nghị hoàn đủ, mã riêng, phê duyệt và theo dõi đến kết quả cuối | Tuyên bố tiền ròng bằng 0 trước xác nhận hoàn thành công |
| ERP | Cần theo dõi khoản thu và khoản hoàn để đối soát | Tự kết luận công nợ đã tất toán khi chưa có chứng từ và bằng chứng phù hợp |

### Phân công xử lý

1. **Kế toán hoặc người vận hành thanh toán được phân quyền** xác minh giao dịch tại cổng: mã GD42, liên kết DH42, số tiền, tiền tệ và kết quả nguồn. Kế toán thực hiện đối soát độc lập, không chỉ dựa vào ảnh chụp màn hình bán hàng.
2. **Kho** xác nhận quyền giữ đã hết và hiện không còn hàng khả dụng. Kho không có quyền sửa giá trị hoàn hay tạo giao dịch cổng.
3. **Bán hàng hoặc hỗ trợ khách** ghi nhận đơn không thể thực hiện theo chính sách, lập đề nghị hoàn đủ 900.000 đồng với mã riêng cho nhánh này.
4. **Người duyệt hợp lệ, khác người đề nghị** phê duyệt trong phạm vi ủy quyền còn hạn. Không tự suy ra ai được duyệt từ số tiền khi bài chưa cung cấp ma trận ủy quyền hoàn của cửa hàng.
5. **Vai trò thực hiện thanh toán được cấp quyền** gửi yêu cầu hoàn đã duyệt. Bán hàng không được tự ghi giao dịch cổng. Nếu phản hồi chưa rõ, tra yêu cầu hiện có trước khi cân nhắc thao tác mới.
6. **Kế toán** theo dõi khoản thu, khoản hoàn và chứng từ liên quan tới khi khớp; chỉ đóng ngoại lệ khi có đủ bằng chứng cuối cùng.

Người hỗ trợ thông báo cho khách rằng đã xác nhận khoản thu, đơn không thể giao vì quyền giữ hết trước khi nhận kết quả, và cửa hàng đang xử lý hoàn đủ. Phải phân biệt “đã gửi yêu cầu hoàn” với “hoàn thành công”. Chỉ nêu thời hạn tiền về khi có căn cứ từ chính sách hoặc cổng; đề bài chưa cung cấp thời hạn đó.

Trong nhánh này, sau khi xác minh thu thành công và trước khi hoàn thành công, tiền thu ròng vẫn là 900.000 đồng. Chỉ sau xác nhận hoàn đủ mới kết luận:

```text
Tiền thu ròng = 900.000 - 900.000 = 0 đồng
```

## 8. Biến cách đọc ma trận thành yêu cầu có thể nghiệm thu

BA không chỉ viết “đồng bộ trạng thái”. Cần mô tả điều kiện, nguồn kiểm tra, kết quả mong đợi và hành động bị cấm.

| Tình huống kiểm thử | Kết quả cần nghiệm thu | Bằng chứng kiểm tra |
|---|---|---|
| Nhận E7 lần đầu rồi nhận lại cùng E7 | Ghi được hai lần nhận nếu cần truy vết, nhưng chỉ một hiệu lực thu 900.000 đồng | Nhật ký nhận/xử lý, GD42 và các liên kết khoản thu |
| Đơn đã thu, kho chỉ giữ chưa xuất | Hiển thị riêng trạng thái tiền và trạng thái thực hiện; không đánh dấu đã giao | GH42, chưa có PX42 tại 09:06, bằng chứng GD42 |
| Khách đã nhận đủ, ERP đối trừ lúc 11:02 | Hai bộ đã giao, phải thu còn 0; không đếm GH42 như lượng giữ còn tồn tại | PX42, xác nhận 11:00, HD42, PT42 |
| Trả một bộ đạt và hoàn 450.000 đồng lúc 15:30 | Tồn đạt 2, bán ròng 1, thu ròng 450.000 đồng, công nợ 0 | TR42, NK42, DC42, HT42 |
| Kết quả thu được nhận lúc 09:18 trong nhánh độc lập | Không xuất hàng; mở ngoại lệ, đề nghị hoàn đủ với mã riêng | Lịch sử hết giữ, bằng chứng không còn hàng, xác minh giao dịch và hồ sơ duyệt |
| CRM hiển thị đã hoàn nhưng cổng còn chờ | Không kết luận hoàn xong, không tạo hoàn thứ hai chỉ để khớp nhãn | Tra cứu yêu cầu hoàn hiện có và dòng chờ đối soát |
| Người đề nghị tự duyệt hoàn | Từ chối và lưu dấu kiểm soát | Người tạo, người duyệt, phạm vi và thời hạn ủy quyền |

Khi đặc tả màn hình hoặc báo cáo, nên có trạng thái theo từng chiều, thời điểm cập nhật và lối truy vết mã nguồn. Không bắt người dùng đoán một nhãn “Đang xử lý” đang nói về chờ kho, chờ cổng hay chờ kế toán.

### Nhật ký quyết định tối thiểu

Một dòng xử lý ngoại lệ nên chứa:

- Mã đơn, dòng hàng, mã giao dịch và mã sự kiện liên quan.
- Trạng thái quan sát ở từng nguồn, giờ quan sát, giờ nhận và giờ phát sinh nếu biết.
- Quy tắc được áp dụng, quyết định và người chịu trách nhiệm.
- Người đề nghị, người duyệt và bằng chứng quyền còn hiệu lực cho yêu cầu hoàn.
- Hành động đã làm, mã yêu cầu tương ứng và việc còn chờ xác nhận.

Lịch sử này giúp người sau biết “chưa hoàn xong” là vì đang chờ phản hồi hay vì chưa được duyệt, tránh gửi lại giao dịch theo cảm tính.

## 9. Thực hành: đọc trước khi đề xuất sửa

### Đề bài

Dùng dữ kiện DH42 ở phần 4, không bổ sung giao dịch ngoài đề:

1. Tự lập ma trận tại 09:06, 11:02 và 15:30. Mỗi mốc phải có tồn vật lý đạt, số đang giữ, tồn khả dụng, tiền thu ròng và bằng chứng công nợ.
2. Giải thích vì sao “đã trả tiền nhưng chưa xuất” tại 09:06 chưa phải lỗi. Nêu một bằng chứng còn thiếu nếu ai đó muốn kết luận ERP đã đối trừ ở mốc này.
3. Một báo cáo tính hai lần nhận E7 thành 1.800.000 đồng đã thu. Chỉ ra sai ở cách đếm, không sửa bằng cách tạo khoản hoàn bù trong bài.
4. Dùng riêng nhánh ở phần 7: ghi quyết định tại 09:18, người xác minh giao dịch, người thông báo cho khách và điều kiện đóng ngoại lệ. Không mang sự kiện trả một bộ của luồng chính sang nhánh này.
5. Nếu CRM ghi “đã hoàn” nhưng HT42 còn chờ ở cổng, ghi điều gì đã biết, điều gì chưa biết và một hành động phải tránh?

Sản phẩm nộp gồm ma trận trạng thái, bảng nối mã ngắn và nhật ký quyết định cho nhánh đến muộn. Tách phần nhận xét của bạn khỏi dữ kiện nguồn.

### Tự đối chiếu

- **09:06:** tồn vật lý 3, đang giữ 2, khả dụng 1; thu ròng 900.000 đồng một lần. Còn nghĩa vụ giao hai bộ. Chưa có bằng chứng HD42/PT42 tại mốc này.
- **11:02:** tồn vật lý 1, giữ 0, khả dụng 1; đã giao đủ; thu ròng 900.000 đồng. HD42/PT42 chứng minh phải thu sau đối trừ bằng 0.
- **15:30:** tồn đạt 2, giữ 0, khả dụng 2; bán ròng một bộ. DC42 giảm nghĩa vụ 450.000 đồng; HT42 xác nhận hoàn 450.000 đồng; thu ròng 450.000 đồng, công nợ 0.
- **E7 gửi lại:** số lần nhận là hai, hiệu lực thu chỉ một. Cần đối chiếu mã sự kiện và giao dịch, không cộng tiền theo số thông báo.
- **Nhánh 09:18:** giữ nguyên bằng chứng thu, không xuất âm, không chờ hàng. Xác minh ở cổng, đề nghị hoàn đủ với mã riêng, có người duyệt khác người đề nghị, thông báo đúng tình trạng và theo dõi đến kết quả cuối. Chưa xác nhận hoàn thì chưa kết luận tiền ròng 0.
- **CRM và cổng chưa khớp:** nhãn CRM không đủ chứng minh hoàn xong. Người hỗ trợ tra HT42 tại cổng; kế toán giữ dòng chờ đối soát; không phát sinh lệnh hoàn thứ hai chỉ vì đang chờ.

## Kết luận

Đọc ma trận trạng thái là đọc một tập sự thật có nguồn, thời điểm và ranh giới trách nhiệm, không phải tìm một nhãn giống nhau trên năm màn hình. Với DH42, “đã thu nhưng chưa xuất” là hợp lệ khi hàng còn được phân bổ và luồng thực hiện vẫn khả thi; cùng sự thật đã thu lại đòi hỏi xử lý ngoại lệ khi quyền giữ đã hết và hàng không còn. Quyết định tốt phải giữ đúng bằng chứng về tiền, hàng và nghĩa vụ, đồng thời không tạo giao dịch mới chỉ để làm các trạng thái trông khớp nhau.
