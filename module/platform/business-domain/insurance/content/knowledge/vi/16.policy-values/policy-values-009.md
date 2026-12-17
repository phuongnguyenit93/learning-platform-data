# Chuyển quỹ và giá trị giao dịch theo quy tắc sản phẩm liên kết

> **Trọng tâm:** Chuyển quỹ là thay đổi cách nắm giữ các đơn vị quỹ trong một hợp đồng theo quyền và quy tắc đã thỏa thuận, không phải cam kết đổi một số tiền hiển thị hôm nay lấy đúng số tiền đó ở ngày xử lý. BA bảo hiểm phải nối được chỉ dẫn hợp lệ, phạm vi tài khoản, kỳ giá được phép dùng, các chân bán–mua và kết quả đối soát, đồng thời không biến một giao dịch đầu tư thành thay đổi tùy tiện hiệu lực hoặc hạn mức quyền lợi bảo hiểm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt chuyển các đơn vị đang nắm giữ với đổi tỷ lệ phân bổ cho phí sẽ đóng trong tương lai.
2. Xác định đúng người có quyền yêu cầu, tài khoản nguồn, quỹ đích và giới hạn của một chỉ dẫn chuyển quỹ.
3. Chuyển quy định về tiếp nhận, chấp thuận, lịch giá và làm tròn thành điều kiện xử lý có thể kiểm chứng.
4. Tính số đơn vị bán, giá trị ròng mua đích, số đơn vị mua và phần chờ xử lý trong một ví dụ đầy đủ.
5. Đặc tả yêu cầu trùng, lệnh cạnh tranh nguồn, thiếu giá, mất phản hồi và điều chỉnh sau giao dịch mà không sử dụng tài sản hai lần.
6. Giữ riêng sổ đơn vị quỹ, dòng tiền nội bộ, lịch sử hợp đồng và hạn mức dùng chung khi tiếp nhận hồ sơ quyền lợi.
7. Viết tiêu chí nghiệm thu và thông báo cho khách đủ để giải thích vì sao kết quả khác giá trị tham khảo ban đầu.

## 1. Phạm vi: một giao dịch hợp đồng, không phải lời khuyên chọn quỹ

Bài học thuộc nghiệp vụ bảo hiểm liên kết, tập trung vào **phân tích yêu cầu và kết quả chuyển quỹ**. Không đánh giá quỹ nào tốt hơn, không khuyến nghị thời điểm chuyển, không dự báo lợi nhuận và không hướng dẫn thực hiện một lệnh đầu tư thật. Các mã hợp đồng, quỹ, người, giá, lịch xử lý và phí trong tình huống đều là dữ liệu học tập giả lập.

Không dùng chữ “sản phẩm liên kết” để gộp mọi cơ chế. Bảo hiểm liên kết đơn vị có số đơn vị và giá đơn vị của các quỹ theo sản phẩm; sản phẩm theo cơ chế tài khoản khác không tự nhiên có cùng quyền chuyển quỹ. Trước khi thiết kế chức năng, phải xác nhận hợp đồng cụ thể có cho phép nghiệp vụ này và đang áp dụng bộ điều khoản nào. Một trang giới thiệu mới không tự thay thế điều khoản của hợp đồng đã phát hành nhiều năm trước.

**Ví dụ nguồn thực tế có giới hạn:** SUN–Sống Sáng tách thay đổi tỷ lệ đầu tư cho phí nộp sau chấp thuận khỏi chuyển đơn vị đang có; việc thay đổi thuộc thời gian hợp đồng có hiệu lực. Bộ điều khoản còn quy định giá giao dịch, phí và khả năng hoãn trong trường hợp nhất định. Các điều kiện đó minh họa những câu hỏi phải đặc tả, không phải một bộ tham số dùng cho toàn thị trường. [Sun Life, Điều 16, 17.4 và 17.7](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-sun-song-sang.pdf#page=16).

Một giao dịch chuyển quỹ thường không phải chi tiền cho khách. Giá trị bán nguồn được dùng cho chân mua đích sau xử lý phí và các điều kiện liên quan. Nếu khách đồng thời muốn rút tiền, đóng thêm hoặc chấm dứt hợp đồng, đó là những yêu cầu có căn cứ, dữ liệu và mốc xử lý riêng; không nhét tất cả vào một trường “chuyển tiền”. Quy tắc định giá khi chấm dứt toàn bộ không được sao chép sang mọi lần chuyển giữa quỹ.

## 2. Tách các khái niệm trước khi nhận yêu cầu

### 2.1. Tám đối tượng thường bị gọi chung là “quỹ của khách”

| Đối tượng | Nghĩa trong bài | Không được nhầm với |
|---|---|---|
| Quỹ liên kết đơn vị | Quỹ được sản phẩm cho phép lựa chọn | Một tài khoản tiền gửi đứng tên khách |
| Tài khoản hợp đồng | Phạm vi theo dõi tài sản trong hợp đồng | Toàn bộ tài sản cá nhân của bên mua |
| Ngăn tài khoản | Ví dụ tài khoản cơ bản hoặc đóng thêm nếu sản phẩm tách | Một quỹ đầu tư riêng |
| Đơn vị quỹ | Số lượng mà hợp đồng đang nắm giữ tại một quỹ | Đồng Việt Nam hoặc một phần trăm tỷ trọng |
| Giá đơn vị quỹ | Giá của một đơn vị tại đúng kỳ định giá | Giá trị tài sản ròng của cả quỹ |
| Giá trị nắm giữ | Số đơn vị nhân giá phù hợp của quỹ tương ứng | Số tiền chắc chắn nhận được khi yêu cầu |
| Tỷ lệ phân bổ phí | Chỉ dẫn cho phần phí được phân bổ ở giao dịch đóng phí | Lệnh bán toàn bộ tài sản đang nắm giữ |
| Quyền lợi bảo vệ | Cam kết chi trả theo sự kiện và điều kiện hợp đồng | Số dư tài khoản đầu tư hoặc số đơn vị quỹ |

**NAV** là giá trị tài sản ròng của cả quỹ; **giá đơn vị** là đại lượng tính cho một đơn vị, không phải NAV của cả quỹ. Khi hệ thống đối tác đặt tên trường `nav`, BA phải làm rõ trường đó chứa giá trị nào và đơn vị đo gì trước khi dùng trong công thức. Việc một nhà cung cấp dùng từ rút gọn không làm hai đại lượng trở thành một.

Ví dụ giả lập, hợp đồng có 2.000 đơn vị A, giá đơn vị A là 15.000 đồng. Giá trị phần A là 30.000.000 đồng. Nếu toàn quỹ A có NAV là 900 tỷ đồng, không nhân 2.000 với 900 tỷ. Cũng không cộng “2.000 đơn vị A + 300 đơn vị B” thành một số đơn vị chung rồi nhân với giá A.

### 2.2. Chuyển tài sản cũ khác thay đổi chỉ dẫn mới

Khách nói “từ nay cho tôi sang quỹ B” có ít nhất hai cách hiểu:

- Chỉ đổi tỷ lệ cho phí đóng tiếp theo; đơn vị đang giữ tại A vẫn ở A.
- Bán một phần hoặc toàn bộ đơn vị A đang có để mua B; tỷ lệ cho phí tiếp theo có thể vẫn giữ nguyên.

Có thể khách muốn cả hai. Khi đó phải có hai phạm vi chấp thuận, hai kết quả theo dõi và chỉ rõ quan hệ giữa chúng. Không lấy thành công của yêu cầu đổi tỷ lệ làm bằng chứng chuyển tài sản cũ đã hoàn tất. Ngược lại, chuyển tài sản cũ thành công không đủ để thay cách phân bổ lần phí tháng sau.

| Lời nói ban đầu | Câu hỏi xác nhận | Đầu ra phải lưu |
|---|---|---|
| “Chuyển hết sang B” | Hết quỹ A, hết một ngăn hay hết toàn hợp đồng? | Phạm vi nguồn và định nghĩa “hết” |
| “Chuyển 30%” | Phần trăm của số đơn vị nào, ở mốc nào? | Mẫu số và quy tắc khi có giữ chỗ |
| “Chuyển 20 triệu” | Tổng giảm nguồn hay số ròng mua đích? | Cách tính phí và giới hạn trừ nguồn |
| “Chuyển bằng giá đang thấy” | Đây là giá tham khảo hay điều kiện giới hạn được sản phẩm chấp nhận? | Cảnh báo giá và quyết định nếu vượt giới hạn |
| “Đổi tỷ lệ 60/40” | Áp cho tài sản cũ, phí mới hay hai việc? | Hai chỉ dẫn riêng nếu cần |

### 2.3. Phạm vi tài khoản là một điều kiện nghiệp vụ

**Một đối chiếu phiên bản:** Điều 22 của bộ Manulife Điểm Tựa Đầu Tư phiên bản 2 và phần quy trình kèm theo mô tả chuyển trong cùng tài khoản, có kiểm soát ngăn cơ bản/đóng thêm, chỉ dẫn đích và kỳ giá. Khi đặc tả cần đọc cả điều khoản lẫn quy trình: các cách diễn đạt “nhận” và “chấp thuận” phải được làm rõ trong quy tắc áp dụng, không tự chọn mốc có lợi. Đây là ví dụ hợp đồng cũ, không phải xác nhận mọi sản phẩm Manulife hiện nay có cùng điều kiện. [Manulife, Điều 22 và quy trình chuyển đổi quỹ](https://www.manulife.com.vn/content/dam/insurance/vn/documents/diem-tua-dau-tu/dieu-khoan-san-pham-DTDT.pdf#page=13).

Từ góc nhìn BA, cùng mang mã quỹ A nhưng đơn vị A trong ngăn cơ bản và đơn vị A trong ngăn đóng thêm có thể chịu quy tắc khác nhau. Khóa nghiệp vụ của nguồn phải chứa hợp đồng, ngăn, quỹ và trạng thái đơn vị, không chỉ chứa mã quỹ. Không cho một chân mua làm đổi ngăn nếu thỏa thuận chỉ cho đổi quỹ trong ngăn.

## 3. Đúng người yêu cầu, đúng quyền và đúng phạm vi thông tin

Luật phân biệt bên mua, người được bảo hiểm và người thụ hưởng; không nên thay các vai trò này bằng một trường “khách hàng”. Quyền thao tác trong bài phải được kiểm chứng theo hợp đồng và thẩm quyền đại diện, không suy từ việc người đó có tên trong hồ sơ. [Luật Kinh doanh bảo hiểm, Điều 4, bản hợp nhất 31/VBHN-VPQH năm 2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=5).

| Vai trò | Cần kiểm chứng | Không tự suy ra |
|---|---|---|
| Bên mua bảo hiểm | Đúng chủ thể đang giữ quyền tại mốc nhận yêu cầu | Người trả khoản phí gần nhất là bên mua |
| Người được bảo hiểm | Phạm vi thông tin và các điều kiện liên quan theo hợp đồng | Đương nhiên có quyền định đoạt tài khoản |
| Người thụ hưởng | Chỉ định và quyền nhận đúng loại quyền lợi | Đương nhiên được chuyển quỹ trước sự kiện |
| Người đại diện | Căn cứ, thời hạn và phạm vi đại diện còn hiệu lực | Có thể đổi mọi chỉ dẫn hoặc chỉ định tiền ra |
| Đại lý/nhân viên hỗ trợ | Quyền tiếp nhận và giải thích thủ tục | Tự chọn quỹ, tỷ lệ hoặc kỳ giá thay khách |
| Bộ phận vận hành | Quyền xác minh, phê duyệt và xử lý ngoại lệ | Sửa chỉ dẫn của khách để làm giao dịch chạy được |

Hồ sơ tiếp nhận cần lưu bằng chứng người yêu cầu đã xác nhận **nội dung cụ thể**, không chỉ có chữ ký chung. Một chữ ký gắn với “A sang B 100%” không phải chấp thuận “A sang B/C 60/40”. Thay đổi tỷ lệ sau xác thực phải quay lại điểm chấp thuận tương ứng, trừ khi chính quy trình được phép quy định một cơ chế điều chỉnh khác có bằng chứng.

Nếu bên mua đang được chuyển giao cho người khác, không dựa đơn thuần vào tên hiện tại trên màn hình. Cần kiểm tra lịch sử quyền có hiệu lực, trạng thái yêu cầu chuyển giao và các giới hạn hợp lệ. Một yêu cầu chuyển quỹ ký trước nhưng tiếp nhận sau mốc thay chủ thể là tình huống phải được đánh giá, không phải ngoại lệ được bỏ qua vì “cùng số hợp đồng”.

Thông báo kết quả chỉ gửi cho đối tượng được phép nhận. Người được bảo hiểm trong hợp đồng gia đình không mặc nhiên cần xem toàn bộ cơ cấu tài khoản, giấy tờ đại diện hoặc số liệu của bên mua. Bản làm việc nội bộ và bản thông báo khách nên khác nhau về dữ liệu chi tiết, nhưng không khác nhau về ý nghĩa trạng thái.

## 4. Ma trận quy tắc cần khóa trước khi tính

Không thiết kế theo một bảng phí rời khỏi bối cảnh. Mỗi quyết định cần truy về bộ quy tắc đã áp dụng cho chính hợp đồng, phạm vi thay đổi và thời điểm thực hiện. Các phiên bản giá, lịch, phí và danh mục quỹ có thể thay đổi độc lập; cần chỉ rõ quan hệ hiệu lực thay vì ghi chung “theo hiện hành”.

| Nhóm quy tắc | Câu hỏi BA phải chốt | Bằng chứng/kết quả |
|---|---|---|
| Phạm vi sản phẩm | Có chức năng chuyển quỹ không? Hợp đồng ở trạng thái nào được yêu cầu? | Điều khoản và tuyến kiểm tra |
| Chủ thể | Ai có quyền ký, xác nhận và hủy yêu cầu? | Vai trò/ủy quyền có phạm vi |
| Nguồn | Ngăn nào, quỹ nào, đơn vị xác nhận bao nhiêu? | Bản chụp số dư và lịch sử |
| Đích | Quỹ có đang mở nhận giao dịch không? | Danh mục và thời gian áp dụng |
| Hình thức yêu cầu | Theo tiền gộp, tiền ròng, đơn vị hay tỷ lệ? | Một loại chỉ dẫn rõ ràng |
| Giới hạn | Mức tối thiểu, số dư tối thiểu, tổng tỷ lệ, số chân? | Các phép kiểm có lý do từ chối |
| Giá | Kỳ sau sự kiện nào, lịch nào, giờ chốt nào? | Mã kỳ và lý do chọn |
| Phí | Tính theo yêu cầu, quỹ nguồn hay lần xử lý? Ai chịu? | Dòng phí riêng, không trừ kép |
| Làm tròn | Bao nhiêu chữ số đơn vị, tiền, giá? Phần lẻ đi đâu? | Quy tắc và chênh lệch theo dòng |
| Thứ tự | Chuyển quỹ, khấu trừ tháng và rút tiền cùng nguồn xử lý ra sao? | Ưu tiên/giữ chỗ/tái kiểm tra |
| Ngoại lệ | Hoãn giá, thay quỹ, yêu cầu hủy và giá bị sửa xử lý thế nào? | Trạng thái, người quyết định, thông báo |
| Hoàn tất | Cần đủ bằng chứng nào để đóng yêu cầu? | Đối chiếu đơn vị, tiền và xác nhận |

Một quy tắc “miễn phí sáu lần” chưa đủ để viết phép kiểm. Phải biết năm hợp đồng hay năm dương lịch, một yêu cầu nhiều quỹ nguồn tính mấy lần, yêu cầu bị từ chối có tiêu hao lượt không và điều chỉnh do lỗi doanh nghiệp có được tính vào lượt khách không. Các câu trả lời phải lấy từ sản phẩm, không lấy từ thói quen của hệ thống cũ.

Nếu điều khoản có thay đổi, cần xác định thay đổi được áp dụng tới hợp đồng nào và từ mốc nào. Không lấy ngày phần mềm được nâng cấp làm ngày tất cả hợp đồng đổi quyền. Một giao dịch chạy lại sau lỗi cũng không tự nhận phiên bản phí mới chỉ vì ngày chạy lại đã sang tháng khác; phải đánh giá bản chất sửa sai và mốc hợp lệ.

## 5. Giá trị tham khảo, mốc xử lý và giá thật của giao dịch

### 5.1. Bảy mốc cần giữ riêng

| Mốc | Ý nghĩa | Ví dụ lỗi nếu gộp |
|---|---|---|
| Khách lập chỉ dẫn | Ý định được hình thành | Dùng giá ngày ký dù điều kiện chưa đủ |
| Doanh nghiệp nhận yêu cầu | Bằng chứng tiếp nhận | Email vào hộp thư bị coi là hồ sơ hợp lệ |
| Đủ hồ sơ | Đủ bằng chứng để quyết định | Bổ sung làm mất ngày nhận gốc |
| Chấp thuận | Đã qua điều kiện được phép thực hiện | Bị hiểu là bán và mua đã xong |
| Chốt kỳ/định giá | Xác định kỳ, giá và trạng thái giá áp dụng | Lấy ngày cập nhật màn hình làm kỳ giá |
| Ghi giao dịch có hiệu lực | Đơn vị và giá trị được ghi theo căn cứ | Chân bán đã ghi bị hiển thị như chưa xử lý |
| Đối soát và thông báo | Có đủ bằng chứng, khách nhận kết quả | Tin nhắn gửi được bị coi là bằng chứng mua quỹ |

Mốc “ngày nhận yêu cầu” còn có thể cần giờ, múi giờ, ngày làm việc và kênh hợp lệ. Ví dụ một hệ thống ghi 08:00 UTC, hệ thống khác đọc thành 08:00 giờ Việt Nam sẽ chuyển yêu cầu sang kỳ khác dù ngày trên giấy giống nhau. BA cần mô tả mốc chuẩn cùng bằng chứng, không chỉ định dạng ngày.

### 5.2. Giá cuối cùng nhìn thấy không phải giá được hứa

Màn hình tham khảo có thể dùng giá được công bố gần nhất. Giá giao dịch phải được chọn theo đúng quy tắc, ở một kỳ có trạng thái được phép dùng. Thông báo nên nói rõ ngày giá và tính chất tham khảo; không dùng một con số lớn ở đầu màn hình rồi để ghi chú “có thể thay đổi” mơ hồ ở cuối như thể mọi chênh lệch đều được chấp nhận.

Đặc tả cần trả lời khi một chỉ dẫn theo tiền gặp giá thay đổi: có đủ số đơn vị nguồn không, có vi phạm giới hạn trừ nguồn đã được khách xác nhận không, có xuống dưới mức còn lại tối thiểu không và có cần xin lại chấp thuận không. Nếu sản phẩm không có lệnh giới hạn giá, không tự sáng tạo khả năng đó; giới hạn nghiệp vụ được dùng trong ca của bài là điều kiện giả lập được nêu rõ.

Đối với yêu cầu theo đơn vị, giá biến động sẽ làm số tiền mua đích thay đổi. Đối với yêu cầu theo tiền, số đơn vị cần bán thay đổi. Đối với yêu cầu theo tỷ lệ, phải biết tỷ lệ trên số đơn vị đã xác nhận, số dư khả dụng hay giá trị theo một mốc cụ thể. Không có phép tính đúng khi chưa chốt mẫu số.

### 5.3. Hoãn kỳ không phải cho phép tự chọn lại giá

Khi quỹ chưa có giá hợp lệ hoặc bị tạm ngưng giao dịch, cần trạng thái chờ có nguyên nhân và người chịu trách nhiệm. Không dùng giá quỹ khác, giá trung bình tự tính hoặc giá trên trang tin để làm giao dịch có vẻ hoàn tất. Cũng không tự đẩy mọi lệnh sang kỳ sau mà không kiểm tra điều kiện tiếp tục, hiệu lực yêu cầu và nghĩa vụ thông báo.

Nếu một giá đã công bố được điều chỉnh, phải xác định những giao dịch chịu tác động và lập phương án sửa theo quy tắc có thẩm quyền. “Giá lịch sử không sửa” và “đè giá cũ bằng giá mới” đều có thể làm sai: cần giữ phiên bản từng giá, kết quả đã ghi và liên kết điều chỉnh để tái hiện điều từng được biết.

## 6. Công thức chuyển: tính được nhưng phải đúng nghĩa

### 6.1. Một nguồn, một hay nhiều đích

Đặt các ký hiệu cho **một mô hình giả lập** có phí nằm trong tổng giảm nguồn:

```text
G  = tổng giá trị bị giảm ở quỹ nguồn theo yêu cầu
F  = phí chuyển quỹ phải chịu trong G
N  = giá trị ròng dành để mua các quỹ đích = G - F
Ps = giá đơn vị quỹ nguồn của kỳ áp dụng
Qs = số đơn vị nguồn cần bán = G / Ps
wi = tỷ lệ đến quỹ i, tổng wi = 100%
Vi = giá trị ròng dành cho đích i = N × wi
Pi = giá đơn vị quỹ đích i của kỳ hợp lệ
Qi = số đơn vị mua ở đích i = Vi / Pi
```

Đây không phải cách mọi sản phẩm tính phí. Có mô hình phí nằm ngoài số ròng khách yêu cầu chuyển; khi đó tổng giảm nguồn phải gồm thêm phí theo quy tắc. Cần phân biệt `G` với `N` ngay từ tên trường. Một trường `amount=24.000.000` không cho biết đang ghi số nào.

Nếu chân bán và chân mua hợp lệ ở hai kỳ khác nhau, công thức từng chân vẫn cần đúng kỳ của nó. Không vì muốn bảng cân đẹp mà lấy cùng một giá cho tất cả. Ca chính phía dưới quy định các chân dùng cùng một bộ giá của kỳ đã chốt để người học tập trung kiểm soát nghiệp vụ; đó là giả định của ca, không phải kết luận chung cho mọi sản phẩm.

### 6.2. Ba phép đối chiếu không thay thế nhau

1. **Đơn vị nguồn:** số đầu kỳ, trừ đơn vị bán và các giảm hợp lệ khác, cộng điều chỉnh hợp lệ, bằng số cuối kỳ.
2. **Đơn vị đích:** số đầu kỳ cộng đơn vị mua, trừ giảm hợp lệ, bằng số cuối kỳ cho từng ngăn/quỹ.
3. **Giá trị chuyển:** giá trị bán nguồn bằng phí riêng cộng giá trị mua đích đã xác nhận cộng phần nội bộ còn chờ, sau khi xử lý chênh lệch làm tròn đúng quy tắc.

Tổng giá trị hợp đồng có thể thay đổi giữa hai ngày vì giá thị trường. Vì vậy muốn kiểm tra riêng phí và chuyển quỹ, phải định giá trước và sau ở cùng một bộ giá phù hợp. Không so tổng của ngày cũ với tổng của ngày mới rồi gán toàn bộ chênh lệch cho phí hoặc lỗi.

Không cộng giữ chỗ thành tài sản mới. Nếu còn 1.000 đơn vị A và 200 đang giữ cho yêu cầu X, khách vẫn sở hữu 1.000 đơn vị, không phải 1.200. Nếu 200 đã bán và tiền ròng đang chờ mua B, không được đồng thời ghi 200 như còn đầu tư ở A và cộng số tiền chờ đó như tài sản thứ hai.

### 6.3. Làm tròn là một phần của cam kết

Ví dụ độc lập, 10.000.000 đồng chia cho giá đơn vị 13.000 đồng cho kết quả dài 769,230769... đơn vị. Nếu đơn vị được ghi bốn chữ số thập phân, cần quy tắc làm tròn và cách xử lý vài đồng chênh lệch. Không tùy ý làm tròn tiền trước ở màn hình rồi làm tròn đơn vị lần nữa ở hệ thống đối tác.

| Thành phần | Cần mô tả | Ví dụ lựa chọn phải được xác nhận |
|---|---|---|
| Giá đơn vị | Đơn vị tiền và độ chính xác của giá được phê duyệt | Không dùng giá hiển thị đã rút gọn |
| Đơn vị bán | Độ chính xác, cách làm tròn, giới hạn vượt số dư | Không tự bán nhiều hơn khách cho phép |
| Tiền mua từng đích | Thứ tự chia tỷ lệ và làm tròn tiền | Phần dư đi vào đích nào hoặc chờ ra sao |
| Đơn vị mua | Độ chính xác của số đơn vị được ghi | Không coi số màn hình bằng số sổ |
| Chênh lệch | Ngưỡng, nơi ghi và người chịu trách nhiệm | Không xóa để ép bảng cân |

Ca chính chọn số chia hết, nên không phát sinh chênh lệch làm tròn. Điều đó không cho phép bỏ kiểm thử làm tròn ở sản phẩm thật. Một nghiệm thu tốt phải có cả trường hợp chia hết để kiểm tra logic cơ bản và trường hợp không chia hết để kiểm tra chính sách phần lẻ.

## 7. Vòng đời hai chân: chấp thuận chưa phải hoàn tất

Một yêu cầu có thể đủ điều kiện nhưng chưa được xếp kỳ. Đã xếp kỳ chưa có giá hợp lệ. Đã bán nguồn chưa chắc các chân mua đích đều có kết quả xác nhận. BA cần mô tả trạng thái theo **bằng chứng nghiệp vụ**, không theo việc một lời gọi kỹ thuật đã trả về mã thành công.

```mermaid
flowchart TD
    A["Nhận chỉ dẫn của đúng chủ thể"] --> B["Xác định sản phẩm, ngăn và phạm vi nguồn"]
    B --> C{"Hồ sơ và tỷ lệ hợp lệ?"}
    C -- "Chưa" --> D["Bổ sung có mục tiêu hoặc trả kết quả có căn cứ"]
    C -- "Có" --> E["Kiểm tra nguồn khả dụng và yêu cầu cạnh tranh"]
    E --> F{"Đủ nguồn, đúng giới hạn?"}
    F -- "Không" --> G["Chờ hoặc yêu cầu xác nhận lại phương án"]
    F -- "Có" --> H["Chấp thuận và giữ quyền dùng nguồn"]
    H --> I["Chọn kỳ theo quy tắc và lịch áp dụng"]
    I --> J{"Giá hợp lệ và điều kiện còn đúng?"}
    J -- "Chưa" --> K["Chờ định giá hoặc xử lý ngoại lệ có người phụ trách"]
    J -- "Có" --> L["Ghi bán nguồn, phí và giá trị ròng"]
    L --> M["Thực hiện chân mua còn thiếu đã được phép"]
    M --> N{"Đủ kết quả bán, mua và đối chiếu?"}
    N -- "Chưa" --> O["Tra soát từng chân, bảo toàn phần đang chờ"]
    O -- "Đã tìm được kết quả" --> N
    O -- "Thất bại cuối, được phép tiếp tục phần thiếu" --> M
    N -- "Có" --> P["Chốt kết quả, giải phóng giữ chỗ còn lại"]
    P --> Q["Thông báo và bàn giao tác động liên quan"]
```

Sơ đồ này là mô hình nghiệp vụ giả lập. Không yêu cầu hệ thống phải gọi các bước tuần tự đúng như tên nút, nhưng kết quả không được bỏ qua các điểm kiểm soát. Khi tra soát tìm được kết quả đã thực hiện, ghép bằng chứng và kiểm tra lại, không gửi thực hiện chân đó lần nữa. Chỉ sau khi xác nhận thất bại cuối cùng và điều kiện tiếp tục hợp lệ mới xử lý chân còn thiếu; không bán lại nguồn, tính lại phí hay lặp chân mua đã hoàn tất. Nếu một hệ thống xử lý cả bán và mua trong một lần, vẫn cần bằng chứng đủ để đối chiếu từng chân và phát hiện ghi thiếu.

| Trạng thái đề xuất | Có thể khẳng định | Chưa thể khẳng định |
|---|---|---|
| Đã nhận | Có yêu cầu và mốc tiếp nhận | Đủ hồ sơ hoặc đã chấp thuận |
| Chờ bổ sung | Biết chính xác nội dung thiếu | Sẽ dùng giá của ngày nhận đầu |
| Đã chấp thuận/chờ kỳ | Có quyền thực hiện trong phạm vi đã duyệt | Đã bán hoặc đã mua |
| Chờ giá hợp lệ | Kỳ hoặc giá chưa đủ điều kiện chốt | Giá tham khảo sẽ được bảo đảm |
| Đang thực hiện | Có ít nhất một bước thực tế đang xử lý | Các chân còn lại chắc chắn thành công |
| Cần tra soát | Có kết quả chưa rõ hoặc chênh lệch | Được làm lại từ đầu |
| Hoàn tất | Đủ bằng chứng và đối chiếu của toàn yêu cầu | Mọi quyền lợi bảo hiểm liên quan đã được chi |
| Từ chối/hủy hợp lệ | Có căn cứ và chưa còn nghĩa vụ thực hiện không được ghi nhận | Có thể xóa lịch sử hoặc đảo giao dịch đã chốt tùy ý |

## 8. Dữ liệu, giữ chỗ và giao dịch cạnh tranh

### 8.1. Bộ thông tin tối thiểu

Không bắt người học xây cơ sở dữ liệu hay hàng đợi kỹ thuật. Bảng sau là các thông tin BA cần bảo đảm có thể truy vết, dù được triển khai ở một hay nhiều hệ thống.

| Nhóm thông tin | Nội dung phải tái lập được |
|---|---|
| Danh tính yêu cầu | Mã yêu cầu gốc, lần bổ sung, kênh, bên yêu cầu, bằng chứng chấp thuận |
| Căn cứ | Hợp đồng, phiên bản điều khoản, quy trình, lịch và phí liên quan |
| Chỉ dẫn | Ngăn nguồn, quỹ nguồn, loại chỉ dẫn, lượng/tiền/tỷ lệ, đích và giới hạn |
| Số dư | Đơn vị đã xác nhận, giữ chỗ, giảm đang xử lý, phần khả dụng |
| Thời gian | Nhận, đủ hồ sơ, chấp thuận, kỳ giá, ghi hiệu lực, đối soát |
| Giá | Mã quỹ, kỳ, phiên bản giá, trạng thái phê duyệt, tiền tệ |
| Chân giao dịch | Mã bán, phí, từng mua đích, số đơn vị và giá trị tương ứng |
| Phần chưa xong | Tiền nội bộ chờ, yêu cầu tra soát, người xử lý và mốc xem lại |
| Điều chỉnh | Giao dịch bị sửa, lý do, thẩm quyền, kết quả thay thế và thông báo |
| Liên hệ bảo hiểm | Kiểm tra hiệu lực, yêu cầu quyền lợi hoặc chấm dứt có giao cắt thực sự |

### 8.2. Giữ chỗ phải đúng đại lượng

Với chỉ dẫn bán 1.000 đơn vị, có thể kiểm soát quyền sử dụng chính số đơn vị đó. Với chỉ dẫn giảm nguồn một số tiền, cần cách giữ nguồn và tái kiểm tra khi giá thay đổi. Không coi “giữ 20 triệu theo giá cũ” là bằng chứng đã giữ đủ số đơn vị cần bán ở giá mới.

Trong ca chính, khách cho phép giảm nguồn tối đa 24 triệu, đồng thời không bán quá 2.100 đơn vị A. Hệ thống giữ quyền dùng 2.100 đơn vị và tái kiểm tra ở kỳ giá. Đây là giới hạn giả lập có xác nhận của khách, không phải chức năng mặc định mọi sản phẩm có. Nếu thực tế sản phẩm không chấp nhận dạng giới hạn này, phải đặc tả cách xác nhận khác thay vì lặng lẽ mô phỏng nó.

Khi một yêu cầu rút khác đòi dùng cùng phần nguồn, phải kiểm tra nguồn khả dụng ở thời điểm chốt. Hai người xử lý đều mở cùng số dư đầu không làm tài sản nhân đôi. Phương án ưu tiên, chờ hoặc từ chối phải có căn cứ và được giải thích, không xử lý theo việc ai bấm nhanh hơn nếu quy tắc sản phẩm đặt thứ tự khác.

### 8.3. Trùng yêu cầu khác hai yêu cầu giống nhau

- Cùng mã, cùng nội dung, cùng lần gửi lại: trả lại tiến trình/kết quả đang có; không tạo lượt bán thứ hai.
- Cùng mã nhưng đổi tỷ lệ: xung đột nội dung; cần xác minh, không tự coi là gửi lại vô hại.
- Hai mã khác nhau nhưng cùng chỉ dẫn: có thể là nhấn lại hoặc hai ý định độc lập; cần bằng chứng và kiểm soát nguồn, không chỉ so văn bản.
- Một lần bổ sung giấy tờ: nối yêu cầu gốc, giữ lịch sử và đánh giá lại mốc liên quan; không tự phát sinh thêm lệnh.
- Hai thông báo cho cùng chân mua: đối chiếu mã chân và bằng chứng kết quả, không cộng thêm đơn vị mỗi lần nhận thông báo.

Khi thông báo mua thành công đến trước thông báo bán do đường truyền, không được suy ra không có bán hoặc tự tạo bán bù. Trạng thái hiển thị có thể chờ đối soát; nghĩa vụ là tra lại chuỗi giao dịch có liên kết. Thứ tự nhận tin không phải thứ tự sự kiện nghiệp vụ.

## 9. Ví dụ hoàn chỉnh: một nguồn, hai đích và ba phép đối chiếu

### 9.1. Dữ kiện và quy tắc giả lập

**Toàn bộ ca `CQ-910` độc lập với các sản phẩm được dẫn nguồn.** Các mốc giờ đều theo Việt Nam. Bà An là bên mua hợp đồng `HD-910`, ông Bình là người được bảo hiểm; chị Chi là người thụ hưởng tử vong. Bà An có quyền hợp lệ yêu cầu chuyển quỹ và đã xác nhận nội dung; chị Chi không phải người ra chỉ dẫn này.

| Thành phần | Dữ kiện khóa của ca |
|---|---|
| Sản phẩm/phiên bản | `LK-GD26/R2`, hợp đồng còn hiệu lực, cho chuyển trong cùng ngăn |
| Ngăn nguồn | Cơ bản; không dùng đơn vị ở ngăn đóng thêm |
| Nắm giữ đã xác nhận | A: 8.000 đơn vị; B: 2.000; C: 0 |
| Giá tham khảo công bố kỳ 03/12/2026 | A: 12.000; B: 20.000 đồng/đơn vị |
| Yêu cầu | Tổng giảm ở A 24.000.000, đã bao gồm phí |
| Giới hạn đã xác nhận | Không bán quá 2.100 đơn vị A; nếu vượt phải dừng xác nhận lại |
| Đích | 60% giá trị ròng mua B, 40% mua C trong cùng ngăn cơ bản |
| Phí | 60.000 đồng cho toàn yêu cầu; trừ trong 24 triệu; không có phí chuyển khác |
| Lịch kỳ và ngày giá | Hai kỳ định giá kế tiếp đang xét là 08/12 và 10/12/2026; kỳ được chọn là 10/12 theo mốc chấp thuận và giờ chốt của ca |
| Bộ giá hợp lệ 10/12 | A: 12.500; B: 21.000; C: 14.000 đồng/đơn vị |
| Quy tắc số dư | Mức yêu cầu tối thiểu 2 triệu; nguồn còn tối thiểu 2 triệu; đơn vị tối đa 4 số lẻ |
| Giá của các chân | Cùng bộ giá kỳ 10/12; ca không có tạm ngưng, thuế hoặc làm tròn phát sinh |
| Giao dịch khác | Không có rút, đóng thêm hay khấu trừ khác vào đúng phạm vi đối chiếu của ca |

Khi hiển thị tham khảo ở kỳ 03/12, giá trị A là 96 triệu, B là 40 triệu, tổng 136 triệu. Con số 136 triệu mô tả một ảnh chụp cũ; nó không phải số tiền bị giảm hay số tiền được bảo đảm ở ngày chuyển. Bà An không yêu cầu thay tỷ lệ phân bổ cho phí đóng sau này, nên chỉ dẫn phí tương lai không đổi.

### 9.2. Dòng thời gian và chọn kỳ

| Mốc | Sự kiện | Kết luận được phép |
|---|---|---|
| 07/12 lúc 14:20 | Nhận yêu cầu, còn thiếu xác nhận tỷ lệ B/C | Đã nhận; chưa đủ điều kiện chấp thuận |
| 08/12 lúc 09:00 | Nhận bổ sung tỷ lệ 60/40 có xác thực | Nối `CQ-910`, không tạo yêu cầu mới |
| 08/12 lúc 10:15 | Chấp thuận, giữ 2.100 đơn vị A | Được xếp kỳ theo quy tắc của ca |
| Sau chấp thuận | Lịch ca nhận cho một kỳ nếu chấp thuận trước 15:00 ngày làm việc liền trước kỳ đó | Không kịp kỳ 08/12; chọn kỳ 10/12 |
| 10/12, khi đủ bộ giá hợp lệ | Tái kiểm tra nguồn và giới hạn | Được tính số đơn vị thực bán |
| 10/12, sau thực hiện | Đối chiếu bán và hai mua | Chỉ hoàn tất khi đủ cả ba kết quả và phí |

Quy tắc giờ chốt trong bảng là **giả lập riêng**. Không dùng nó thay điều khoản “kỳ sau ngày nhận” hay “kỳ sau ngày chấp thuận” của một hợp đồng thật. Nếu hồ sơ bổ sung chỉ là bản sao thay cho một bằng chứng vốn đã đủ từ ngày 07/12, phải đánh giá lại chính điều kiện “đủ hồ sơ”, không máy móc đẩy kỳ theo thời điểm nhân viên đánh dấu trên màn hình.

### 9.3. Tính các chân giao dịch

```text
Tổng giảm nguồn A, gồm phí                 G = 24.000.000
Phí duy nhất của yêu cầu                   F =     60.000
Giá trị ròng để mua đích                    N = 23.940.000

Đơn vị A bán = 24.000.000 / 12.500            = 1.920
So với giữ chỗ 2.100: còn giải phóng              180
Đơn vị A sau bán = 8.000 - 1.920               = 6.080

Mua B: 23.940.000 × 60%                       = 14.364.000
Đơn vị B mua = 14.364.000 / 21.000             = 684
Đơn vị B cuối = 2.000 + 684                   = 2.684

Mua C: 23.940.000 × 40%                       = 9.576.000
Đơn vị C mua = 9.576.000 / 14.000              = 684
Đơn vị C cuối                                = 684
```

Số đơn vị thực bán 1.920 không vượt giới hạn 2.100. Phần A còn 6.080 × 12.500 = 76.000.000 đồng, cao hơn mức còn tối thiểu của ca. Hai giá trị mua cộng 23.940.000, tỷ lệ đủ 100%; không còn tiền mua đích chưa phân bổ và không phát sinh phần lẻ.

Số đơn vị B mua và C mua cùng bằng 684 chỉ là kết quả của bộ dữ kiện. Không suy ra tỷ lệ 60/40 nghĩa là số đơn vị ở hai đích phải 60/40: đơn vị của hai quỹ có giá khác nhau. Tỷ lệ ở đây áp lên **tiền ròng mua đích**, không áp lên tổng đơn vị sau giao dịch.

### 9.4. Bảng bảo toàn tại cùng kỳ giá

| Ngăn/quỹ | Đơn vị trước | Giá 10/12 | Giá trị trước | Đơn vị sau | Giá trị sau |
|---|---:|---:|---:|---:|---:|
| Cơ bản/A | 8.000 | 12.500 | 100.000.000 | 6.080 | 76.000.000 |
| Cơ bản/B | 2.000 | 21.000 | 42.000.000 | 2.684 | 56.364.000 |
| Cơ bản/C | 0 | 14.000 | 0 | 684 | 9.576.000 |
| Tổng nắm giữ | | | **142.000.000** | | **141.940.000** |

Đối chiếu chuyển quỹ: 24.000.000 = 60.000 + 14.364.000 + 9.576.000. Đối chiếu tổng ở cùng bộ giá: 142.000.000 - 60.000 = 141.940.000. Chênh 6 triệu giữa ảnh cũ 136 triệu và ảnh trước chuyển 142 triệu đến từ thay đổi giá trong các giả định của ca, không phải tiền thưởng do chuyển quỹ.

Sau giao dịch, không trừ thêm 60.000 khỏi 141.940.000 vì phí đã nằm trong giảm nguồn A. Không coi 24 triệu là dòng tiền mới từ khách đóng vào, cũng không coi 23,94 triệu là khoản đã chuyển ra tài khoản ngân hàng của bà An. Đây là chu chuyển nội bộ phục vụ mua đích.

### 9.5. Chân C mất phản hồi sau khi đã bán nguồn

Xét một bước vận hành của cùng ca: bán nguồn đã xác nhận, phí đã ghi, mua B có xác nhận; phản hồi mua C bị mất. Cần phân biệt **chưa biết kết quả** với **đã thất bại**. Trong thời gian chưa có bằng chứng cuối, số tiền 9.576.000 phải có nơi theo dõi và không cấp cho yêu cầu khác.

| Thời điểm đối chiếu cùng bộ giá | A | B | C đã xác nhận | Nội bộ chờ/đang tra soát | Tổng tài sản và giá trị đang theo dõi |
|---|---:|---:|---:|---:|---:|
| Sau bán, trước mua | 76.000.000 | 42.000.000 | 0 | 23.940.000 | 141.940.000 |
| Mua B xác nhận, C chưa rõ | 76.000.000 | 56.364.000 | 0 | 9.576.000 | 141.940.000 |
| Đủ xác nhận C | 76.000.000 | 56.364.000 | 9.576.000 | 0 | 141.940.000 |

Hàng giữa là cách theo dõi thận trọng khi chưa đủ bằng chứng, không khẳng định C chắc chắn chưa mua. Phải tra đúng mã chân C để xác nhận điều đã xảy ra. Khi kết quả C thành công được tìm lại, chuyển từ phần chờ sang đơn vị đã xác nhận; không vừa giữ tiền chờ vừa cộng thêm 684 đơn vị C.

Nếu thực sự cần mua C lại sau thất bại cuối cùng, chỉ tiếp tục phần nghĩa vụ còn thiếu trong phạm vi được phép và phải xác định quy tắc giá áp dụng. Không tự giả sử lệnh mua ngày hôm sau được hưởng lại giá 10/12. Trong ca thành công, kết quả tra soát xác nhận chân C đã thực hiện tại kỳ 10/12, nên bảng cuối dùng bộ giá đó.

### 9.6. Ba quyết định thiết kế và lý do

1. **Giữ cả loại chỉ dẫn tiền gộp và giới hạn đơn vị.** Nếu chỉ giữ 24 triệu mà không giữ nghĩa phí hay giới hạn trừ nguồn, giá giảm có thể làm số đơn vị bị bán vượt điều khách đã xác nhận. Kiểm tra lại ở kỳ giá bảo vệ đúng phạm vi, không hứa giá cố định.
2. **Theo dõi từng chân bằng chứng thay vì chỉ một trạng thái thành công.** Bán, phí, mua B và mua C tạo ra các nghĩa vụ khác nhau. Khi mất phản hồi C, xử lý phần chưa rõ thay vì bán lại nguồn, vừa bảo toàn tài sản vừa trả lời được khách đang chờ gì.
3. **Đối chiếu giá trị ở cùng kỳ và giữ riêng quyền lợi bảo vệ.** So ảnh khác ngày sẽ trộn biến động thị trường với phí; lấy chuyển quỹ làm lý do mở lại hạn mức sức khỏe sẽ tạo quyền lợi không có căn cứ. Hai phép kiểm phục vụ hai sổ khác nhau.

### 9.7. Ba ngoại lệ độc lập để kiểm thử

Các nhánh sau **thay thế** giả định tương ứng của ca, không cộng dồn vào kết quả thành công.

| Nhánh | Dữ kiện thay đổi | Kết luận cần đạt |
|---|---|---|
| Giá A giảm mạnh | Giá A của kỳ hợp lệ chỉ 10.000; muốn giảm đủ 24 triệu phải bán 2.400 đơn vị | Vượt giới hạn 2.100; không tự bán thêm hoặc giảm số chuyển. Dừng và xác nhận lại theo quy tắc; chưa ghi bán |
| Yêu cầu rút cạnh tranh | Trước khi giữ cho `CQ-910`, một lệnh rút hợp lệ đã giữ 6.200/8.000 đơn vị A | Chỉ còn 1.800 khả dụng, không đủ giữ 2.100; không cho cả hai dùng cùng phần nguồn; xử lý ưu tiên/chờ có căn cứ |
| Giá C chưa hợp lệ | Có giá A, B nhưng giá C chưa được phép sử dụng; ca yêu cầu đủ bộ giá trước bán | Giữ trạng thái chờ giá và đánh giá thời hạn giữ nguồn; không bán A chỉ để đạt chỉ tiêu, không lấy giá C cũ chèn vào |

Nếu sự kiện bảo hiểm hoặc yêu cầu chấm dứt xuất hiện trước điểm thực hiện, đó là một giao cắt khác phải được kiểm tra theo hợp đồng. Không tuyên bố mọi sự kiện đều chặn chuyển, nhưng cũng không bỏ qua sự kiện có thể làm thay đổi quyền thực hiện hoặc nguồn được phép sử dụng.

## 10. Liên hệ quyền lợi: chuyển quỹ không tạo một hợp đồng mới

### 10.1. Kiểm tra giao cắt thực tế, không khóa tất cả

Một quyền lợi tử vong có công thức gắn giá trị tài khoản có thể cần quy tắc định giá theo sự kiện, tình trạng hợp đồng và giao dịch đang xử lý. Một quyền lợi sức khỏe trả theo chi phí với hạn mức độc lập có thể không dùng tài sản quỹ làm nguồn quyết định. Vì vậy cần phân tích từng quyền lợi, không đưa ra hai mặc định cực đoan: “có chuyển quỹ thì ngừng mọi bồi thường” hoặc “chuyển quỹ không bao giờ ảnh hưởng quyền lợi”.

Bản ghi bàn giao nên nêu rõ điều đã kiểm tra: sự kiện nào, quyền lợi nào, có giao nhau về nguồn hoặc điều kiện không, ai kết luận và phần nào được tiếp tục. Nếu không giao cắt, xử lý quyền lợi vẫn phải qua kiểm tra phiên bản, điều kiện, khấu trừ và hạn mức thông thường; không đi thẳng tới chi chỉ vì đã kết luận không liên quan chuyển quỹ.

### 10.2. Ví dụ quỹ sức khỏe độc lập trong hợp đồng HD-910

Phần sau là dữ liệu giả lập bổ sung của cùng hợp đồng, **không phải quy tắc của quỹ A/B/C**. Quyền lợi sức khỏe `HEALTH/P1` có hạn mức năm 120 triệu đến trước 01/10/2026; phụ lục `H-R2` nâng trần lên 150 triệu từ 01/10/2026, giữ nguyên năm và số đã sử dụng. Hạn mức không khởi tạo lại khi chuyển quỹ.

Năm quyền lợi của ca có mức khấu trừ 5 triệu dùng một lần theo lũy kế năm. Một hồ sơ trước đã có chi phí hợp lệ 20 triệu và được chi 15 triệu, nên khấu trừ năm đã sử dụng đủ. Sự kiện nội trú C1 xảy ra 06/12/2026, thuộc phiên bản `H-R2`; chi phí hợp lệ ban đầu 60 triệu đã được chi đủ 60 triệu. Tổng hạn mức đã dùng trước lần bổ sung là 15 + 60 = 75 triệu.

| Bước | Xử lý chi phí/quyền lợi | Hạn mức đã dùng | Giữ chỗ chưa chi | Còn khả dụng |
|---|---|---:|---:|---:|
| Trước bổ sung C1 | Các khoản đã chi 15 + 60 | 75 triệu | 0 | 75 triệu |
| Nhận bổ sung C1 hợp lệ | Thêm 15 triệu chi phí của đúng sự kiện, không có khấu trừ mới | 75 triệu | 15 triệu | 60 triệu |
| Xét C2 cùng năm | C2 có 80 triệu hợp lệ, chỉ còn 60 triệu khả dụng | 75 triệu | 75 triệu | 0 |
| Đối soát chi cả hai | Bổ sung C1 chi 15, C2 chi 60 | 150 triệu | 0 | 0 |

Bổ sung C1 là đánh giá lũy kế chi phí của cùng hồ sơ, trừ phần đã giải quyết để ra **phần tăng thêm 15 triệu**, không phải chi lại 75 triệu. Một bản bổ sung gửi lại không có chứng từ mới không tạo thêm 15 triệu nữa. Nếu C1 và C2 được xử lý đồng thời, giữ chỗ và tái kiểm tra khi duyệt phải ngăn tổng cam kết vượt phần còn lại.

Đổi từ A sang B/C chỉ thay cơ cấu đơn vị đầu tư trong ngăn đã nêu. Nó không làm sự kiện 06/12 dùng một phiên bản quyền lợi sau ngày sự kiện, không thu lại khấu trừ năm lần nữa và không mở một hạn mức 150 triệu mới. Số tiền thực nhận sau đối trừ nợ, nếu có một quyền đối trừ hợp lệ, cũng không tự đổi mức sử dụng hạn mức quyền lợi gộp; phải theo đúng quy tắc của quyền lợi.

### 10.3. Tách mốc sự kiện khỏi mốc định giá

Khi giải quyết quyền lợi, trước hết chọn điều khoản có hiệu lực tại ngày hoặc mốc sự kiện mà quyền lợi định nghĩa. Sau đó mới áp mốc định giá riêng nếu công thức quyền lợi có liên quan tài khoản. Không lấy giá tài khoản hôm nay để tự thay thế phiên bản bảo vệ lúc xảy ra sự kiện.

Ngược lại, “dùng phiên bản tại ngày sự kiện” không có nghĩa mọi thành phần giá luôn lấy ngày đó. Hợp đồng có thể quy định một ngày định giá khác cho một nghiệp vụ; cần lưu hai căn cứ: căn cứ chọn phạm vi/quyền lợi và căn cứ chọn giá. Đây là lý do bộ dữ liệu phải chứa cả mã phiên bản quyền lợi lẫn mã kỳ giá, không gộp thành một trường ngày tính.

## 11. Ngoại lệ, sửa sai và điều kiện đóng yêu cầu

| Vấn đề | Phải làm rõ trước khi quyết định | Kết quả đúng về nghiệp vụ |
|---|---|---|
| Khách xin hủy trước bán | Mốc nhận hủy, trạng thái khóa kỳ và điều kiện hủy | Hủy được thì giải phóng nguồn có dấu vết; không chỉ xóa yêu cầu |
| Khách xin hủy sau bán | Chân nào đã hoàn tất, quyền đảo/chuyển ngược có tồn tại không | Không hứa trả lại chính đơn vị cũ; nếu giao dịch mới cần chỉ dẫn và giá mới theo quy tắc |
| Nguồn thiếu vì khấu trừ tháng | Thứ tự và giữ nguồn đã được quy định ra sao | Tái kiểm tra, chờ hoặc xác nhận lại; không lấy nguồn đóng thêm nếu bị cấm |
| Quỹ đích đóng nhận | Có quy tắc thay thế, thông báo và chấp thuận nào? | Không tự chọn quỹ gần giống; theo phương án hợp lệ |
| Một chân thiếu xác nhận | Trạng thái thực tại nơi ghi sổ, mã giao dịch, tiền đang chờ | Tra soát phần thiếu, không làm lại toàn yêu cầu |
| Ghi nhầm giá hoặc đơn vị | Giá được phép dùng, phép tính, số đã chốt và đối tượng bị ảnh hưởng | Điều chỉnh liên kết, phê duyệt và giải thích; không sửa thầm |
| Thông báo đến trễ | Thời điểm nghiệp vụ và thời điểm nhận tin | Ghép đúng chân cũ, không coi là giao dịch mới |
| Hợp đồng có sự kiện kết thúc | Thời điểm phát sinh, bằng chứng, điều khoản áp dụng | Kiểm tra quyền tiếp tục và phối hợp bộ phận quyền lợi |
| Thay đổi người nắm quyền | Ngày có hiệu lực chuyển giao và nội dung ủy quyền | Không dựa tên hiện tại để hợp thức hóa mọi chỉ dẫn cũ |
| Đã đóng kỳ báo cáo | Giao dịch gốc, căn cứ điều chỉnh và kỳ ghi nhận hợp lệ | Giữ lịch sử, bàn giao chênh lệch; không mở lại mọi sổ tùy tiện |

Điều chỉnh sau giao dịch phải phân biệt **sửa lỗi thực hiện** với **khách đổi ý đầu tư**. Hai việc đều có thể làm đơn vị thay đổi nhưng khác căn cứ, thẩm quyền và cách dùng giá. BA không nên đặt một chức năng “rollback” như lời giải chung: giá đã thay đổi, một quỹ đã đóng hoặc một quyền lợi đã phát sinh khiến khôi phục cơ học số đơn vị cũ không còn đúng.

Điều kiện đóng `CQ-910` gồm: bán nguồn 1.920 đã xác nhận; phí 60.000 có căn cứ và chỉ ghi một lần; B mua 684, C mua 684; không còn phần chờ không có chủ; 180 đơn vị giữ dư được giải phóng; đối chiếu tiền và đơn vị khớp; thông báo nêu đúng giá áp dụng. Nếu còn tra soát ngoài phạm vi đã xử lý, phải có một hồ sơ bàn giao rõ và không dùng nhãn “xong hết” che phần còn tồn.

## 12. Đầu ra bàn giao và thông báo dễ hiểu

### 12.1. Bản ghi kết quả giả lập

```text
Yêu cầu: CQ-910; hợp đồng: HD-910; ngăn: CƠ BẢN
Chỉ dẫn: giảm tổng ở A 24.000.000 đồng, gồm phí
Giới hạn: không quá 2.100 đơn vị A
Kỳ giá: 10/12/2026; bộ giá đã xác nhận: PRICE-1012-R1
Bán A: 1.920 đơn vị × 12.500 = 24.000.000 đồng
Phí: 60.000 đồng; mã phí CQ-910-F1
Mua B: 14.364.000 / 21.000 = 684 đơn vị
Mua C: 9.576.000 / 14.000 = 684 đơn vị
Đơn vị cuối: A 6.080; B 2.684; C 684
Giữ chỗ dư: 180 đơn vị A đã giải phóng
Tiền mua đích chưa đối soát: 0
Đổi tỷ lệ cho phí tương lai: KHÔNG có trong yêu cầu
Kiểm tra quyền lợi sức khỏe: sổ hạn mức độc lập, không đặt lại
Kết quả: hoàn tất sau khi đủ xác nhận bán/mua và đối chiếu
```

Bản ghi này là ví dụ thông tin cần có, không phải bắt mọi màn hình chứa mọi dòng. Một nhân viên hỗ trợ ít nhất phải truy được đường dẫn nghiệp vụ từ mã yêu cầu tới căn cứ kỳ giá, lượng bán, phí, các mua và tình trạng còn chờ. Không để phải tìm qua nhiều ảnh chụp mà vẫn không biết số nào là cuối cùng.

### 12.2. Hai thông báo không được dùng thay nhau

**Khi đang tra soát C:** “Yêu cầu CQ-910 đã có xác nhận bán 1.920 đơn vị A và mua 684 đơn vị B. Kết quả chân mua C đang được đối chiếu; giá trị tương ứng 9.576.000 đồng được theo dõi trong giao dịch, chưa được xem là yêu cầu hoàn tất. Mã tra soát TS-CQ910-C; bộ phận vận hành sẽ cập nhật tiến trình theo mốc đã hẹn.” Không nói “thất bại, vui lòng chuyển lại toàn bộ” khi chưa biết kết quả.

**Khi đã hoàn tất:** “Yêu cầu CQ-910 đã hoàn tất với bộ giá kỳ 10/12/2026: bán 1.920 đơn vị A, phí 60.000 đồng; mua 684 đơn vị B và 684 đơn vị C. Đây là chuyển các đơn vị đang có trong ngăn cơ bản, không thay tỷ lệ phân bổ phí tương lai. Kết quả dùng giá của kỳ áp dụng, khác giá tham khảo đã công bố trước đó.” Các thông tin người nhận được xem vẫn phải theo quyền của họ.

Không tự bịa thời hạn cam kết cho thông báo ngoài ca. Mốc cập nhật, thời hạn xử lý và tuyến khiếu nại của triển khai thật phải có căn cứ. Một thông báo tốt nêu điều đã xảy ra, điều chưa rõ và việc đang làm để giải quyết, thay vì chỉ ghi “đang xử lý” lặp qua nhiều ngày.

## 13. Tiêu chí nghiệm thu minh họa

Các AC sau dùng quy tắc giả lập của bài; sản phẩm thật phải thay tham số và căn cứ tương ứng.

**AC1 — Phân biệt hai loại thay đổi**
- Given: khách chỉ xác nhận đổi tỷ lệ cho phí đóng sau này.
- When: yêu cầu được hoàn tất.
- Then: không có lệnh bán tài sản hiện hữu, không đổi số đơn vị cũ; lưu kết quả của chỉ dẫn phí riêng.

**AC2 — Không vượt phạm vi ngăn**
- Given: `CQ-910` chỉ được phép chuyển trong ngăn cơ bản.
- When: một chân mua được cấu hình sang ngăn đóng thêm.
- Then: chặn phương án đó trước thực hiện, nêu sai phạm vi; không hợp thức hóa bằng cùng mã quỹ.

**AC3 — Đúng quyền yêu cầu**
- Given: chị Chi là người thụ hưởng, chưa có thẩm quyền đại diện cho bà An.
- When: chị Chi gửi yêu cầu chuyển quỹ của HD-910.
- Then: không chấp thuận từ vai trò thụ hưởng; yêu cầu bằng chứng đúng quyền theo quy trình.

**AC4 — Chọn kỳ bằng bằng chứng**
- Given: mốc chấp thuận 08/12 lúc 10:15 và lịch/giờ chốt của ca.
- When: xếp kỳ cho `CQ-910`.
- Then: chọn 10/12, lưu lý do và phiên bản lịch; không chọn giá tham khảo 03/12 hoặc dùng ngày nhập màn hình thay mốc chấp thuận.

**AC5 — Kiểm tra giới hạn ở giá thực hiện**
- Given: giá nguồn là 10.000 trong nhánh độc lập, giới hạn 2.100 đơn vị.
- When: cần 2.400 đơn vị để giảm 24 triệu.
- Then: chưa ghi bán, không tự vượt hay tự đổi số tiền; chuyển xác nhận lại theo quy tắc.

**AC6 — Tính đúng tiền gộp và ròng**
- Given: G 24 triệu, phí 60.000 nằm trong G.
- When: tính và ghi hai đích 60/40.
- Then: N 23,94 triệu; mua B 14,364 triệu và C 9,576 triệu; không thu thêm phí lần hai từ số dư cuối.

**AC7 — Hai thao tác không dùng cùng nguồn**
- Given: 6.200 đơn vị A đã được giữ hợp lệ cho yêu cầu khác.
- When: `CQ-910` cần giữ 2.100 trên tổng 8.000.
- Then: không xác nhận cả hai cùng đủ nguồn; thực hiện quy tắc ưu tiên/chờ và kiểm tra lại tại điểm chốt.

**AC8 — Gửi lại không bán thêm**
- Given: cùng mã `CQ-910`, cùng nội dung đã được nhận và chấp thuận.
- When: kênh gửi lại ba lần sau mất phản hồi.
- Then: trả tiến trình/kết quả cùng yêu cầu; không có ba lệnh bán hoặc ba khoản phí mới.

**AC9 — Mất phản hồi không phải thất bại cuối**
- Given: bán và B xác nhận, C chưa rõ.
- When: nhân viên mở lại yêu cầu.
- Then: theo dõi 9,576 triệu đang tra soát, truy đúng chân C. Nếu tìm được xác nhận thành công thì ghép vào kết quả, không mua lại; chỉ tiếp tục C khi có bằng chứng thất bại cuối và điều kiện được phép. Không bán lại A, mua lại B, tính lại phí hoặc cấp phần chờ cho yêu cầu rút khác.

**AC10 — Giá chưa hợp lệ thì chưa chốt theo ca**
- Given: C chưa có giá hợp lệ, ca yêu cầu đủ bộ giá trước bán.
- When: vận hành chuẩn bị thực hiện.
- Then: giữ chờ có nguyên nhân, không dùng giá C cũ hoặc tự tính; quản lý thời hạn giữ nguồn và thông báo.

**AC11 — Chứng minh bảo toàn cùng bộ giá**
- Given: giá kỳ 10/12 và số đơn vị của ca thành công.
- When: đối soát trước/sau.
- Then: 142 triệu trước bằng 141,94 triệu sau cộng phí 60.000; không gán chênh so với 136 triệu của kỳ cũ thành phí.

**AC12 — Bổ sung quyền lợi theo lũy kế**
- Given: C1 đã chi 60 triệu, bổ sung hợp lệ tăng chi phí thêm 15 triệu; khấu trừ năm đã dùng đủ.
- When: đánh giá bổ sung theo H-R2 tại sự kiện.
- Then: xét phần tăng thêm 15 triệu trong hạn mức còn lại; không chi lại 75 triệu hay thu lại khấu trừ chỉ vì đã chuyển quỹ.

**AC13 — Nhiều hồ sơ dùng chung trần**
- Given: hạn mức đã dùng 75 triệu, trần 150; bổ sung C1 giữ 15; C2 đề nghị 80.
- When: quyết định hai phần còn mở.
- Then: C2 không vượt 60 triệu khả dụng và tổng đã dùng/giữ không vượt 150; bản bổ sung gửi trùng không tạo giữ chỗ mới.

**AC14 — Hoàn tất có đầy đủ bằng chứng**
- Given: đủ bán 1.920, phí 60.000, mua B 684 và C 684, đối chiếu khớp.
- When: đóng yêu cầu.
- Then: giải phóng 180 đơn vị giữ dư, phần tiền chờ bằng 0, thông báo đúng kỳ giá; lịch sử yêu cầu và các lần tra soát vẫn truy được.

## 14. Lỗi thường gặp và cách sửa

| Lỗi phân tích hoặc xử lý | Hậu quả cụ thể | Cách sửa/kiểm tra |
|---|---|---|
| Đồng nhất đổi tỷ lệ phí với chuyển tài sản cũ | Khách tưởng đã rời A nhưng đơn vị vẫn ở A, hoặc bị bán ngoài ý muốn | Hai loại yêu cầu, hai chỉ dẫn xác nhận và kiểm thử không phát sinh lệnh chéo |
| Gộp mọi ngăn theo mã quỹ | Tài sản cơ bản bị chuyển sang đóng thêm trái phạm vi | Khóa nguồn/đích có ngăn, đối chiếu điều kiện từng tài khoản |
| Cho người thụ hưởng tự chuyển vì có tên | Thực hiện ý chí không có thẩm quyền | Kiểm tra vai trò và đại diện, không dùng tên trong hồ sơ thay căn cứ |
| Dùng giá tham khảo như giá cam kết | Kết quả khác bị giải thích bằng một ghi chú chung không đủ căn cứ | Lưu ngày giá tham khảo, kỳ áp dụng và điều kiện xử lý vượt giới hạn |
| Gộp ngày nhận, đủ hồ sơ và chấp thuận | Sai kỳ giá, không tái hiện được tranh chấp | Giữ các mốc với bằng chứng và giờ/múi giờ, quy tắc lựa chọn rõ |
| Nhân số đơn vị với NAV cả quỹ | Giá trị tài khoản sai nhiều bậc | Khai triển thuật ngữ, xác nhận đơn vị đo, kiểm thử bằng số mẫu |
| Tỷ lệ 60/40 áp lên tổng đơn vị thay vì tiền ròng | Số tiền đến các quỹ sai ý chí | Lưu mẫu số tỷ lệ và kiểm tra từng giá đích; không cộng đơn vị khác quỹ |
| Trừ phí trong nguồn rồi trừ tiếp ở cuối | Khách chịu phí hai lần, sổ tiền và đơn vị lệch | Một dòng phí có liên kết, công thức G = F + tổng mua + phần chờ |
| Gửi lại cả yêu cầu khi C mất phản hồi | A bị bán hai lần hoặc phí bị tính lại | Tra từng chân bằng mã gốc, chỉ tiếp tục nghĩa vụ chưa hoàn thành có căn cứ |
| Cộng cả tiền chờ lẫn đơn vị đã mua | Thổi phồng tài sản hợp đồng | Khi xác nhận mua, chuyển phân loại phần chờ; đối chiếu không đếm kép |
| So tổng hai ngày rồi kết luận toàn bộ chênh là phí | Nhầm biến động thị trường với lỗi nghiệp vụ | So trước/sau bằng cùng kỳ phù hợp, tách biến động giá và chi phí |
| Tự chuyển sang quỹ “gần giống” khi đích đóng | Vượt quyền lựa chọn của bên mua | Dừng hoặc theo phương án thay thế đã có căn cứ và chấp thuận |
| Đặt lại khấu trừ/hạn mức vì có phiên bản tài khoản mới | Chi trùng hoặc từ chối sai quyền lợi cũ | Chọn phiên bản bảo vệ tại sự kiện, giữ sử dụng năm và liên kết hồ sơ bổ sung |
| Xóa giao dịch gốc để sửa số cuối | Không còn bằng chứng về phí, kỳ giá và quyền đã phát sinh | Điều chỉnh có liên kết, lý do và thẩm quyền; phân biệt sửa lỗi với giao dịch mới |

## 15. Bài thực hành

Mỗi bài dưới đây là **ca độc lập**, không cộng số dư, phí hoặc hạn mức của bài này sang bài khác. Các quy tắc đều giả lập, được cho đủ để tự tính. Hãy ghi cả số học và hành động nghiệp vụ, không chỉ đưa ra một con số cuối.

### Bài 1 — Số tiền gộp, phí nằm trong nguồn

Hợp đồng có 1.000 đơn vị A trong ngăn cơ bản. Khách hợp lệ yêu cầu tổng giảm nguồn 10.100.000 đồng, đã gồm phí 100.000. Kỳ hợp lệ có giá A 12.500, B 20.000 đồng; chuyển toàn bộ ròng sang B. Không có giữ chỗ khác, làm tròn hay biến động khác; nguồn phải còn ít nhất 1 triệu. Tính số đơn vị bán, mua, số A còn lại và xác định có đạt mức còn tối thiểu không.

<details>
<summary>Đáp án và cách đối chiếu bài 1</summary>

Giá trị ròng mua B = 10.100.000 - 100.000 = 10.000.000 đồng. Bán A = 10.100.000 / 12.500 = 808 đơn vị; còn 192 đơn vị, trị giá cùng kỳ 2.400.000 đồng nên đạt mức còn tối thiểu 1 triệu. Mua B = 10.000.000 / 20.000 = 500 đơn vị. Đối chiếu 10.100.000 = 100.000 + 10.000.000. Không trừ thêm 100.000 từ 192 đơn vị A hay từ 500 đơn vị B. Chỉ chốt khi các điều kiện khác và bằng chứng chân giao dịch đều đủ.

</details>

### Bài 2 — Tỷ lệ trên tổng nắm giữ nhưng nguồn đã bị giữ

Khách yêu cầu chuyển 90% **số đơn vị A đã xác nhận tại mốc chấp thuận**. Tại mốc đó có 3.000 đơn vị; một yêu cầu rút hợp lệ đã giữ 500 đơn vị. Quy tắc không cho sử dụng chồng phần giữ chỗ và không cho tự thực hiện một phần yêu cầu. Hai mã là hai yêu cầu độc lập; chưa có quy tắc ưu tiên cho phép hủy lệnh rút. Xác định số muốn chuyển, số khả dụng và quyết định trước thực hiện.

<details>
<summary>Đáp án và cách đối chiếu bài 2</summary>

Mẫu số đã xác nhận là 3.000, nên yêu cầu chuyển 2.700 đơn vị. Khả dụng là 3.000 - 500 = 2.500, thiếu 200. Không được lấy 90% của 2.500 thành 2.250 rồi coi đã làm đúng, không ghi âm nguồn hoặc tự hủy lệnh rút. Chờ/đánh giá theo tuyến hợp lệ và xin khách xác nhận lại phương án nếu cần. Giữ lịch sử cả hai yêu cầu; chưa có đủ điều kiện để cam kết chuyển 2.700. Nếu sau này lệnh rút được giải phóng, vẫn tái kiểm tra các điều kiện còn lại trước chốt.

</details>

### Bài 3 — Hai đích, ba giá khác nhau

Ngăn cơ bản ban đầu có A 1.000, X 400, Y 100 đơn vị. Chỉ dẫn hợp lệ giảm nguồn A 12 triệu, phí bằng 0, phân bổ ròng X 25% và Y 75%. Cả ba chân dùng cùng kỳ với giá A 16.000, X 15.000, Y 20.000 đồng. Không có giao dịch khác hoặc chênh làm tròn. Tính số đơn vị từng chân, số dư cuối và đối chiếu tổng trước/sau ở cùng kỳ.

<details>
<summary>Đáp án và cách đối chiếu bài 3</summary>

Bán A 12.000.000 / 16.000 = 750, A còn 250. Tiền mua X = 3 triệu, được 200 đơn vị, X cuối 600. Tiền mua Y = 9 triệu, được 450 đơn vị, Y cuối 550. Tổng trước = 16 triệu + 6 triệu + 2 triệu = 24 triệu. Tổng sau = 250 × 16.000 + 600 × 15.000 + 550 × 20.000 = 4 + 9 + 11 = 24 triệu. Tỷ lệ 25/75 áp lên tiền mua, không có nghĩa 200/450 đơn vị bằng đúng 25/75. Không có dòng tiền đóng mới hoặc rút ra trong ca này.

</details>

### Bài 4 — Bán thành công, một chân mua chưa rõ

Yêu cầu Q4 tổng giảm nguồn 8 triệu, phí trong nguồn 50.000; ròng mua B 4.770.000 và C 3.180.000. Bán đã xác nhận; mua B đã xác nhận; phản hồi C mất. Nhân viên nhận thêm hai thông báo giống nhau cho B và một bản khách gửi lại Q4 đúng nội dung cũ. Chưa có kết luận C thất bại cuối. Hãy nêu giá trị phải theo dõi, thao tác không được làm và điều kiện kết thúc.

<details>
<summary>Đáp án và cách đối chiếu bài 4</summary>

8.000.000 = 50.000 + 4.770.000 + 3.180.000. Theo dõi 3.180.000 ở chân C chưa rõ, không cấp cho việc khác và không khẳng định tiền đó chắc chắn chưa mua. Hai thông báo B không cộng thêm đơn vị B; bản gửi lại Q4 không tạo bán hoặc phí mới. Tra đúng mã chân C, nếu đã thành công thì ghép bằng chứng và chuyển phần chờ sang kết quả xác nhận; nếu thất bại cuối thì xử lý phần nghĩa vụ còn lại theo quy tắc, không làm lại toàn bộ. Đóng khi bán, phí và cả hai mua có bằng chứng, tiền/đơn vị cân, giữ chỗ dư giải phóng và thông báo đúng trạng thái.

</details>

### Bài 5 — Chuyển quỹ không làm mới trần sức khỏe

Sản phẩm giả lập có quyền lợi sức khỏe với trần năm 100 triệu. Khấu trừ năm 2 triệu đã sử dụng đủ từ trước. Các khoản đã chi sử dụng trần gồm hồ sơ cũ 30 triệu và C-A 40 triệu. C-A bổ sung hợp lệ thêm 10 triệu, được giữ chỗ trước; C-B độc lập có 35 triệu chi phí hợp lệ, cùng dùng trần đó. Một giao dịch chuyển quỹ vừa hoàn tất nhưng không sửa quyền lợi sức khỏe. Tính phần bổ sung và phần C-B tối đa còn có thể chi; giải thích cách xử lý bản bổ sung gửi trùng.

<details>
<summary>Đáp án và cách đối chiếu bài 5</summary>

Đã dùng 30 + 40 = 70 triệu, còn 30. Bổ sung C-A thêm 10 triệu, không chi lại 50 triệu và không áp lại khấu trừ 2 triệu; sau giữ chỗ chỉ còn 20 triệu cho C-B. C-B có 35 triệu hợp lệ nhưng trong dữ kiện đã cho chỉ có thể được cam kết tối đa 20 triệu từ trần năm; tổng cuối 70 + 10 + 20 = 100 triệu. Bản bổ sung trùng nối C-A, không giữ thêm 10 triệu hoặc mở hồ sơ hưởng trần mới. Chuyển quỹ không thay phiên bản tại sự kiện và không khởi tạo lại hạn mức. Các điều kiện chi khác vẫn phải được kiểm tra, không biến con số tối đa này thành lệnh chi tự động.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao một yêu cầu đổi tỷ lệ phân bổ phí 60/40 không đủ để bán tài sản hiện hữu theo 60/40?
2. Khi khách yêu cầu “20 triệu”, cần làm rõ ít nhất những nghĩa nào của số tiền đó trước khi tính?
3. Vì sao phải giữ riêng mốc nhận, đủ hồ sơ và chấp thuận, kể cả khi diễn ra cùng một ngày?
4. Một chỉ dẫn theo tiền và một chỉ dẫn theo đơn vị phản ứng khác nhau thế nào khi giá nguồn giảm?
5. Vì sao tổng tài khoản trước/sau ở hai ngày khác nhau không chứng minh riêng mức phí của chuyển quỹ?
6. Chân mua mất phản hồi cần điều gì trước khi gửi thực hiện lại, và vì sao không bán lại toàn nguồn?
7. Những bằng chứng nào cho phép gọi là hoàn tất mà không che tiền nội bộ còn chờ?
8. Một hồ sơ quyền lợi bổ sung sau chuyển quỹ cần chọn phiên bản, khấu trừ và hạn mức ra sao?

<details>
<summary>Gợi ý đối chiếu tám câu tự kiểm tra</summary>

1. Tỷ lệ phí là chỉ dẫn cho giao dịch phí tương lai; bán đơn vị hiện hữu là nghiệp vụ khác, cần phạm vi và chấp thuận riêng. Cần ghi kết quả riêng nếu khách chọn cả hai.
2. Tiền gộp giảm nguồn hay tiền ròng mua đích; phí nằm trong hay ngoài; ngăn/quỹ nguồn; giới hạn số đơn vị và điều kiện chấp nhận giá; có phải một hay nhiều yêu cầu không.
3. Mỗi mốc chứng minh một sự kiện khác và có thể quyết định kỳ giá khác. Một giấy bổ sung không được xóa lịch sử nhận; ngày nhân viên nhập không tự thay mốc có bằng chứng.
4. Theo tiền, số đơn vị cần bán có thể tăng và vượt nguồn/giới hạn. Theo đơn vị, lượng bán giữ theo chỉ dẫn nhưng tiền ròng mua đích giảm, trừ khi điều kiện khác yêu cầu dừng.
5. Chênh gồm biến động giá và giao dịch khác. Muốn đối chiếu riêng phải chọn cùng bộ giá phù hợp, rồi tách đơn vị, phí, mua đích và phần chưa xong.
6. Cần tra đúng mã chân và kết quả thực cuối; không đồng nhất chưa biết với thất bại. Bán lại nguồn có thể tạo một giao dịch ngoài ý chí và dùng tài sản hai lần.
7. Đủ xác nhận từng chân, phí một lần, tiền/đơn vị cân, xử lý phần lẻ và giữ chỗ dư, không còn phần chờ không có chủ, thông báo đúng kỳ giá và lưu lịch sử.
8. Dùng phiên bản quyền lợi có hiệu lực tại mốc sự kiện; tính lũy kế cùng hồ sơ trừ phần đã giải quyết, giữ khấu trừ và sử dụng trần năm liên tục; kiểm soát bản trùng và hồ sơ khác cạnh tranh trần. Nếu công thức có giá tài khoản, thêm căn cứ kỳ giá riêng của quyền lợi.

</details>

## 17. Checklist nghiệm thu

- [ ] Xác định đúng sản phẩm, phiên bản điều khoản và quyền chuyển quỹ của hợp đồng.
- [ ] Phân biệt chuyển tài sản hiện hữu với đổi tỷ lệ phân bổ cho phí tương lai.
- [ ] Kiểm tra người yêu cầu, đại diện và phạm vi nội dung đã được xác nhận.
- [ ] Nguồn/đích chứa đủ hợp đồng, ngăn và quỹ, không chỉ mã quỹ.
- [ ] Ghi rõ chỉ dẫn theo tiền gộp, tiền ròng, đơn vị hay tỷ lệ và mẫu số tương ứng.
- [ ] Các quỹ đích còn đủ điều kiện nhận giao dịch và tỷ lệ đích đúng phạm vi.
- [ ] Giữ riêng thời điểm nhận, đủ hồ sơ, chấp thuận, kỳ giá và đối soát.
- [ ] Có căn cứ lịch, giờ chốt, múi giờ và quy tắc ngày làm việc được áp dụng.
- [ ] Giá tham khảo được phân biệt với giá kỳ thực hiện có trạng thái hợp lệ.
- [ ] Kiểm tra lại nguồn khả dụng, giữ chỗ và giới hạn ở điểm chốt.
- [ ] Phí có căn cứ, cách đếm lượt và vị trí khấu trừ rõ, không trừ hai lần.
- [ ] Công thức số đơn vị bán/mua dùng đúng loại giá và đơn vị đo.
- [ ] Quy tắc làm tròn, phần lẻ và nơi ghi chênh lệch đã được mô tả.
- [ ] Từng chân bán, mua và dòng phí liên kết với cùng yêu cầu, có bằng chứng cuối.
- [ ] Tiền nội bộ chờ không bị cộng cùng đơn vị đã mua hoặc cấp cho yêu cầu khác.
- [ ] Gửi lại, bổ sung, thông báo trùng và mất phản hồi không tạo giao dịch trùng.
- [ ] Hoãn giá, đích đóng, hủy và sửa sai có người xử lý cùng căn cứ quyết định.
- [ ] Quyền lợi tại ngày sự kiện, khấu trừ và hạn mức dùng chung được giữ riêng, liên tục.
- [ ] Thông báo phản ánh đúng đã xảy ra/chưa rõ và không hứa giá hay thời hạn thiếu căn cứ.
- [ ] Đóng yêu cầu chỉ sau đối chiếu đầy đủ, giải phóng nguồn dư và bàn giao phần còn liên quan.

## 18. Kết luận

Điểm khó của chuyển quỹ không nằm ở phép chia tiền cho giá đơn vị, mà ở việc biết **được chia số tiền nào, theo giá nào, của phiên bản nào và sau điều kiện nào**. Một bài toán số học cân nhưng dùng sai người yêu cầu, sai ngăn hoặc sai kỳ vẫn là kết quả nghiệp vụ sai. Một thông báo “thành công” cũng chưa đủ nếu không chứng minh được tiền ròng đã đi đâu và đơn vị nào đã được ghi.

BA bảo hiểm cần bảo vệ hai tính liên tục: tài sản không được nhân đôi qua bán–mua và quyền lợi bảo hiểm không được làm mới vô cớ qua thay đổi tài khoản. Khi giữ được hai đường đó cùng căn cứ hợp đồng, có thể giải thích rõ cả ca thành công, ca bị dừng và ca đang tra soát mà không cần che vấn đề dưới một trạng thái chung.

## 19. Tài liệu tham khảo

1. [Sun Life Việt Nam — Quy tắc và Điều khoản SUN–Sống Sáng, bảo hiểm liên kết đơn vị phí định kỳ](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-sun-song-sang.pdf). Đối chiếu Điều 16, 17.4, 17.7 và 7.5; đọc phạm vi, phiên bản, không áp tham số sang ca giả lập.
2. [Manulife Việt Nam — Điều khoản Điểm Tựa Đầu Tư, liên kết đơn vị đóng phí định kỳ phiên bản 2 và quy trình kèm theo](https://www.manulife.com.vn/content/dam/insurance/vn/documents/diem-tua-dau-tu/dieu-khoan-san-pham-DTDT.pdf). Đối chiếu Điều 22 và phần chuyển đổi quỹ; minh họa hợp đồng cũ, cần làm rõ mốc xử lý trong bộ tài liệu áp dụng.
3. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Điều 4 giúp phân biệt chủ thể; không dùng để suy một bộ phí hay lịch chuyển quỹ chung.
