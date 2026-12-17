# Thực hành xử lý yêu cầu giao tiếp đến sau khi chuyến hoàn đã xuất phát

> **Trọng tâm bài học:** Phân tích yêu cầu tiếp tục giao khi kiện đã ở trên chuyến hoàn, tách quyết định của chủ hàng khỏi vị trí và trách nhiệm giữ hàng thực tế. **Nguyên tắc cốt lõi:** Chỉ chốt chuyển hướng tại điểm kiểm soát được phép khi đủ quyền, bằng chứng nhận giữ và điều kiện thời hạn; không sửa lịch sử bàn giao hoặc dùng trạng thái yêu cầu để suy ra đã giao, đã thu COD.

## Mục tiêu học tập

- Phân biệt thời điểm yêu cầu được gửi, được hệ thống tiếp nhận, được duyệt và được thực hiện tại một điểm kiểm soát hàng hóa.
- Đặc tả xử lý yêu cầu giao tiếp khi kiện đã ở trên chuyến hoàn đang chạy mà không sửa lịch sử chuyến hoặc làm mất trách nhiệm giữ hàng.
- Dùng nhật ký quét, bảng kê chuyến, bằng chứng giao hàng và đối soát COD để xác định trạng thái đúng.
- Viết tiêu chí nghiệm thu cho yêu cầu đến muộn, quét trùng, sự kiện đến sai thứ tự, mất kết nối và xung đột tác nghiệp.

Trong bài này, **giao tiếp** được hiểu là **tiếp tục giao hàng cho người nhận**, không phải hoạt động trao đổi thông tin. Tình huống đặt ra là một kiện đã rời điểm phát trên chuyến hoàn, sau đó chủ hàng mới yêu cầu giao lại. BA cần xác định điều gì còn có thể thay đổi, ai được quyết định và bằng chứng nào cho phép vận hành thực hiện quyết định đó.

Một yêu cầu hợp lệ chưa đồng nghĩa với một lần đổi hướng thành công. Cũng không thể sửa trạng thái trên màn hình để làm cho kiện hàng đang ở trên xe trở lại kho. Kết quả phân tích phải giữ được sự nhất quán giữa **ý định của chủ hàng, vị trí thực của kiện, trách nhiệm bàn giao và nghĩa vụ COD**.

## 1. Bối cảnh và giới hạn bài thực hành

Bài chỉ xét hàng hóa thông thường, không nguy hiểm và luồng vận hành đã được đơn vị vận chuyển cho phép. Không thiết kế việc chặn xe dọc đường, tự ý mở khoang hàng hoặc giao hàng ngoài điểm bàn giao được phê duyệt. Các mốc giờ, mức phí và quyền phê duyệt dưới đây là **giả định riêng của bài tập**, không phải quy định áp dụng cho mọi doanh nghiệp logistics.

## 2. Hồ sơ tình huống

### 2.1. Các đối tượng cần phân biệt

Ngày xử lý được ký hiệu là **D**, ngày kế tiếp là **D+1**. Chủ hàng CH-17 bán hàng gia dụng, tạo một đơn hàng có hai kiện:

| Đối tượng | Dữ liệu được cung cấp | Ý nghĩa đối với yêu cầu giao tiếp |
|---|---|---|
| Đơn hàng DH-701 | Tổng tiền hàng cần thu là 900.000 đồng | Là quan hệ mua bán, không phải một vật thể để quét hoặc xếp xe |
| Kiện K-701A | Tiền hàng phân bổ 400.000 đồng; vận đơn VD-701A | Đã giao thành công, không thuộc phạm vi đổi hướng |
| Kiện K-701B | Tiền hàng phân bổ 500.000 đồng; vận đơn VD-701B | Kiện duy nhất đang chuyển hoàn và được yêu cầu giao tiếp |
| Lần giao LG-A-01 | Giao K-701A lúc 10:00 ngày D | Có bằng chứng giao và dòng thu COD 400.000 đồng đã đối chiếu khớp |
| Lần giao LG-B-03 | Thử giao K-701B lúc 14:20 ngày D, không thành công | Không có bằng chứng giao thành công; không thu tiền |
| Hồ sơ hoàn HO-701B | Được duyệt lúc 15:10 | Liên kết với K-701B và VD-701B, không bao gồm K-701A |
| Chuyến hoàn CH-H-88 | Đi từ điểm phát DP-1 đến trung tâm TT-0 | Đã xuất phát với 30 kiện, trong đó có K-701B |
| Bảng kê hoàn BK-H-88 | Bản chốt lúc xuất phát | Ghi 30 kiện và đầu mối chịu trách nhiệm trên chặng DP-1 → TT-0 |

Trong tình huống này, quy ước là **mỗi kiện có một vận đơn riêng**. Không suy ra rằng mọi hệ thống đều có quan hệ một kiện – một vận đơn. Yêu cầu nghiệp vụ phải chỉ rõ mô hình đang dùng để tránh thao tác theo toàn bộ đơn hàng khi chỉ cần xử lý một kiện.

Hệ thống tạo hồ sơ chuyển hướng và chặng giao mới nhưng giữ VD-701B làm mã tra cứu gốc. Lần giao tiếp theo sẽ có mã lần giao mới; không mở lại LG-B-03 như thể chưa từng thất bại.

### 2.2. Quy tắc vận hành được cho trước

1. Khi chuyến hoàn đã xuất phát, DP-1 không được hủy thao tác xuất phát hay xóa kiện khỏi bản chốt BK-H-88.
2. TT-0 là điểm tiếp theo được phép tiếp nhận, kiểm đếm và xử lý chuyển hướng. Không có điểm can thiệp được phép nào giữa DP-1 và TT-0.
3. Chủ hàng CH-17 được quyền đề nghị giao tiếp qua tài khoản đã xác thực. Điều phối hoàn duyệt tính khả thi; TT-0 thực hiện giữ và chuyển hướng sau khi nhận hàng thực tế.
4. TT-0 nhận yêu cầu xử lý chuyển hướng trong ngày nếu đã nhận đủ thông tin, được duyệt và **xác nhận nhận giữ kiện không muộn hơn 18:10**. Đúng 18:10 vẫn trong hạn. Đặt giữ chỗ từ xa không được tính là đã nhận giữ kiện.
5. Với yêu cầu sau khi chuyến đã xuất phát, phải có xác nhận của chủ hàng về phí xử lý 25.000 đồng. Phí này do chủ hàng trả, hạch toán riêng, không cộng vào COD người nhận.
6. Chỉ tiếp tục giao đến địa chỉ và người nhận đã được xác thực trong hồ sơ hiện hành. Yêu cầu đổi địa chỉ là luồng xác minh khác, không nằm trong quyền duyệt của bài này.
7. Lời hẹn “sáng mai” của chủ hàng là mong muốn. Chỉ xác nhận lịch giao khi điểm phát có năng lực tiếp nhận và đã xác nhận khung giao.
8. Nếu quá hạn, không giữ được kiện hoặc không đủ phê duyệt, quy trình hoàn hiện hành tiếp tục. Yêu cầu được kết thúc với lý do rõ ràng; không để một lệnh giữ không thời hạn.

### 2.3. Nhật ký đã biết đến 17:06 ngày D

| Mốc thời gian | Sự kiện và bằng chứng |
|---|---|
| 14:20 | LG-B-03 thất bại, lý do người nhận chưa sẵn sàng nhận. Không phát sinh COD |
| 15:10 | HO-701B được duyệt chuyển hoàn theo luồng hiện hành |
| 16:57 | K-701B được xếp lên CH-H-88. Thiết bị quét tại DP-1 mất kết nối nên chưa gửi sự kiện này lên máy chủ |
| 17:00 | CH-H-88 xuất phát. Hệ thống đã có xác nhận xuất phát và BK-H-88 chốt 30 kiện, gồm K-701B |
| 17:06 | Cổng chủ hàng tiếp nhận YC-106: “Người nhận đã sẵn sàng, xin tiếp tục giao K-701B vào sáng mai, giữ nguyên địa chỉ” |

YC-106 được gửi từ tài khoản đúng quyền của CH-17. Chủ hàng ghi rằng họ đã thử gửi từ 16:54 nhưng không có biên nhận hệ thống ở thời điểm đó. Đến 17:06 họ **chưa xác nhận phí**. ETA của chuyến đến TT-0 là 17:50, chỉ là dự kiến, chưa phải bằng chứng đã nhận hàng.

Không có dữ liệu thực hành bên ngoài cần tra cứu. Người học sử dụng các dữ kiện trong bài và ghi rõ giả định nếu cần bổ sung.

## Bài thực hành

Hãy lập một phương án nghiệp vụ đủ để đội điều phối, kho, chăm sóc khách hàng và đội phát triển cùng thực hiện được. Chưa đọc phần tự đối chiếu khi đang làm bài.

Bốn bài dưới đây tăng dần từ quyết định tại một mốc đến mô hình hóa, xử lý chuỗi sự kiện và thiết kế ngoại lệ. Mỗi bài dùng trực tiếp hồ sơ ở mục 2, không cần lấy sản phẩm của bài trước làm đầu vào. Bài 1 và 2 chỉ xét dữ kiện đến 17:06; Bài 3 dùng gói sự kiện riêng bên dưới; Bài 4 xét từng nhánh độc lập, không cộng dồn vào Bài 3.

### Bài 1 — Quyết định tại 17:06

Viết một phiếu xử lý ngắn trả lời:

- YC-106 có thuộc quyền của người gửi không? Áp dụng cho đối tượng nào?
- Vì sao không được đổi ngay VD-701B thành “đang giao” hoặc hủy xuất phát CH-H-88?
- Ai đang chịu trách nhiệm giữ kiện? Điểm nào được phép xử lý tiếp?
- Cần xác nhận thêm điều gì trước khi duyệt? Có được hứa giao sáng D+1 ngay không?
- Nếu không đáp ứng hạn 18:10 thì điều gì xảy ra?

### Bài 2 — Mô hình trạng thái và bàn giao

Vẽ luồng cho ba đối tượng độc lập:

1. YC-106: tiếp nhận → kiểm tra → chờ xác nhận → được duyệt/chờ thực hiện → hoàn tất hoặc không thực hiện được.
2. K-701B: trên chặng hoàn → được TT-0 nhận → giữ chờ chuyển hướng → vào luồng giao tiếp.
3. CH-H-88: đã xuất phát → đến TT-0 → bàn giao, đối soát đủ chuyến.

Mỗi chuyển trạng thái cần có tác nhân, điều kiện và bằng chứng. Phải thể hiện được việc yêu cầu đã được duyệt nhưng kiện vẫn còn trên xe hoàn.

Đầu ra là một bảng chuyển trạng thái cho từng đối tượng và một sơ đồ quan hệ, bao gồm cả nhánh không thực hiện được. Các trạng thái sau 17:06 là trạng thái dự kiến được phép chuyển khi đủ điều kiện, không phải sự kiện đã xảy ra.

### Bài 3 — Xử lý dữ liệu bổ sung

Xử lý lần lượt gói sự kiện sau. Tại mỗi dòng, ghi trạng thái yêu cầu, vị trí/trách nhiệm của kiện, ảnh hưởng COD và thao tác cho phép.

| Thời điểm máy chủ nhận | Nội dung |
|---|---|
| 17:09 | Nhận sự kiện Q-DP-57: xếp K-701B lên xe hoàn, thời điểm phát sinh 16:57 |
| 17:11 | Nhận lại chính Q-DP-57 do thiết bị gửi lại |
| 17:12 | CH-17 xác nhận phí 25.000 đồng và đồng ý chỉ giao tiếp tại địa chỉ cũ |
| 17:18 | Điều phối hoàn duyệt phương án xử lý tại TT-0; TT-0 xác nhận nhận được chỉ dẫn, chưa nhận kiện |
| 18:04 | TT-0 nhận bàn giao đủ 30 kiện của BK-H-88; có quét Q-TT-04 cho K-701B và biên nhận chung đủ hai bên. TT-0 đặt K-701B tại ô giữ kiểm soát |
| 18:05 | Nhận lại chính Q-TT-04, cùng mã sự kiện |
| 18:08 | TT-0 xác nhận chuyển hướng K-701B; tạo liên kết hồ sơ hoàn → hồ sơ giao tiếp GT-701B |
| 18:15 | DP-1 xác nhận còn năng lực và chấp nhận lịch giao 09:00–12:00 ngày D+1 |
| 18:45 | Quét xếp K-701B lên chuyến giao tiếp CH-G-19 từ TT-0 về DP-1, có bảng kê mới |
| 19:00 | CH-G-19 xuất phát; sự kiện được máy chủ tiếp nhận bình thường |

Đầu ra là bảng xử lý đủ mười dòng trên và bảng đối soát tại 19:00: số kiện nhận/phân luồng, bên giữ K-701B, COD đã thu/còn phải thu và phí xử lý riêng.

### Bài 4 — Thiết kế kiểm thử ngoại lệ

Không cộng các nhánh sau vào kết quả của Bài 3. Mỗi nhánh bắt đầu lại từ tình huống tương ứng trước khi ngoại lệ xảy ra:

- **Nhánh 1:** Xe đến muộn; TT-0 chỉ xác nhận nhận giữ K-701B lúc 18:16.
- **Nhánh 2:** TT-0 mất mạng khi nhận chuyến, chưa xác minh được phiên bản mới nhất của YC-106 và chưa có xác nhận điện tử rằng mình đã nhận giữ trước hạn.
- **Nhánh 3:** Nhân viên thấy một trạng thái “đã giao” đến muộn từ thiết bị, thời điểm ghi nhận 14:21, nhưng không có bằng chứng giao và không có dòng COD. Sự kiện mâu thuẫn với lần giao thất bại đã lưu.
- **Nhánh 4:** Đến ngày D+1, nhân viên giao định thu 900.000 đồng theo tổng tiền đơn thay vì 500.000 đồng của K-701B.
- **Nhánh 5:** Một yêu cầu hủy YC-106 hợp lệ đến đồng thời với thao tác TT-0 xác nhận chuyển hướng.

Đầu ra của Bài 4 là tối thiểu tám tiêu chí nghiệm thu có kết quả quan sát được, phủ đủ năm nhánh; chỉ rõ đối tượng bị chặn, bằng chứng cần kiểm tra và luồng tiếp theo. Không dùng một kết luận chung “báo lỗi” cho mọi nhánh.

---

## 3. Sản phẩm mẫu: bộ hồ sơ chuyển hướng đầu-cuối

Sản phẩm dưới đây dùng nguyên hồ sơ CH-17/K-701B và gói sự kiện đã cho, từ tiếp nhận YC-106 đến khi CH-G-19 xuất phát lúc 19:00. Điểm kết thúc của ca là **đang vận chuyển giao tiếp**, không phải giao thành công. Mở phần gợi ý sau khi tự nộp kết quả; các mục 3–9 hợp thành phiếu quyết định, mô hình trạng thái, sổ sự kiện, bảng đối soát và bộ tiêu chí nghiệm thu hoàn chỉnh.

<details>
<summary>Đáp án gợi ý Bài 1–4 và sản phẩm mẫu đầy đủ</summary>

1. **Bài 1:** Tiếp nhận YC-106 trong phạm vi K-701B, chờ xác nhận phí và thẩm định, không đổi hướng ngay. CH-H-88 vẫn giữ trách nhiệm trên chặng hoàn; TT-0 là điểm xử lý được phép. Chưa hứa sáng D+1 vì chưa có kiện trong tay và chưa có xác nhận năng lực điểm phát. Phiếu tại mục 3.1 giải thích từng điều kiện còn thiếu.
2. **Bài 2:** Tách ba vòng đời yêu cầu, kiện và chuyến như mục 4; một phê duyệt chỉ đưa yêu cầu vào trạng thái chờ thực hiện. Kiện chỉ chuyển trách nhiệm sau bàn giao hợp lệ, còn chuyến cũ vẫn phải đối soát đủ 30 kiện. Cách tách này ngăn việc một trạng thái trên màn hình làm mất chứng từ vận chuyển thực tế.
3. **Bài 3:** Xử lý đủ mười dòng theo mục 5; hai lần gửi lại không thêm kiện hay phí, sự kiện 16:57 bổ sung lịch sử mà không lùi trạng thái. Tại 19:00 nhận đủ 30, phân luồng 29 hoàn và 1 giao tiếp; K-701B đang trên CH-G-19 theo bàn giao mới. COD 400.000 đồng đã thu, 500.000 đồng chưa thu, phí 25.000 đồng tách riêng vì phạm vi thu gắn với từng kiện và từng nghĩa vụ.
4. **Bài 4:** Nhánh 1 từ chối theo cửa sổ hiện tại; nhánh 2 không chốt khi thiếu quyền/bằng chứng; nhánh 3 cách ly sự kiện mâu thuẫn; nhánh 4 ngăn ghi khớp khoản thu 900.000 đồng; nhánh 5 chỉ cho một kết quả chốt có hiệu lực. Mục 7 nêu cách xử lý từng nhánh và mục 9 cung cấp 16 tiêu chí, gồm các ca biên cần thiết. Mỗi trường hợp phải giữ được vị trí và bên giữ kiện vì chưa giải quyết được yêu cầu không có nghĩa hàng hóa hết người chịu trách nhiệm.

### 3.1. Không nhầm tính hợp lệ với khả năng thực hiện

Tại 17:06, nên ghi YC-106 là **đã tiếp nhận, chờ xác nhận phí và kiểm tra thực hiện tại TT-0**. Tài khoản chủ hàng hợp lệ và đối tượng yêu cầu đã rõ, nhưng chưa đủ điều kiện duyệt cuối cùng. K-701B vẫn đang trên chặng hoàn DP-1 → TT-0; bên vận chuyển trên CH-H-88 tiếp tục chịu trách nhiệm theo bàn giao lúc xuất phát.

Không dùng lời khai “đã gửi lúc 16:54” để biến YC-106 thành yêu cầu trước xuất phát. Cần lưu cả thời điểm chủ hàng khai báo và thời điểm tiếp nhận 17:06, nhưng áp dụng nhánh xử lý **sau xuất phát**. Ngược lại, thời điểm phát sinh của một sự kiện vật lý được xác thực vẫn có giá trị khi dựng lại hành trình, dù sự kiện gửi lên muộn. Hai loại thời gian phục vụ hai quyết định khác nhau.

Một phiếu xử lý tham khảo:

| Trường | Nội dung |
|---|---|
| Phạm vi | K-701B / VD-701B / HO-701B; không tác động K-701A |
| Trạng thái thực tế | Đang trên CH-H-88 theo BK-H-88 đã chốt |
| Hướng xử lý | Đề nghị TT-0 chuẩn bị nhận giữ và chuyển hướng có điều kiện |
| Điều kiện còn thiếu | Xác nhận phí của CH-17, duyệt điều phối, tiếp nhận chỉ dẫn tại TT-0, nhận giữ thực tế trước hoặc đúng 18:10 |
| Chủ thể theo dõi | Điều phối hoàn sở hữu YC-106 đến khi có kết quả thực hiện hoặc từ chối có lý do |
| Cam kết hiện tại | Chỉ xác nhận đã nhận yêu cầu; chưa cam kết giao sáng D+1 |
| Nếu không đạt điều kiện | Kết thúc yêu cầu với lý do cụ thể, giải phóng chỉ dẫn giữ chưa thực hiện và tiếp tục hoàn theo phương án hợp lệ |

Mẫu thông tin hiển thị cho chăm sóc khách hàng: “Yêu cầu giao tiếp đã được tiếp nhận. Kiện đang trên chuyến hoàn; phương án được xem xét tại TT-0 khi bàn giao. Chưa xác nhận lịch giao lại.” Đây là nội dung nghiệp vụ cần hệ thống hỗ trợ, không phải yêu cầu tự động gửi thông báo khi chưa có kênh và quyền gửi phù hợp.

### 3.2. Các mốc không thể gộp thành một trạng thái

| Mốc | Đã biết điều gì? | Chưa được suy ra điều gì? |
|---|---|---|
| Tiếp nhận yêu cầu | Có ý định mới của chủ hàng | Kiện đã được giữ, chuyến đã bị hủy |
| Duyệt phương án | Đủ quyền và thông tin để thực hiện khi đạt điều kiện | Kho đã có kiện trong tay |
| TT-0 nhận chỉ dẫn | Điểm xử lý biết cần làm gì | Kiện chắc chắn tới đúng ETA |
| TT-0 nhận và giữ kiện | Đã chuyển trách nhiệm vật lý, có vị trí kiểm soát | Đã hoàn tất giao cho người nhận |
| Hoàn tất chuyển hướng | Đã đưa kiện ra khỏi bước hoàn còn lại và vào hồ sơ giao tiếp | Đã thu tiền COD hoặc lịch giao đã được xác nhận |
| Giao thành công sau đó | Có bằng chứng giao hợp lệ của lần giao mới | COD đã khớp nếu chưa kiểm tra bảng kê và tiền thực thu |

Có thể tách “hoàn tất chuyển hướng” khỏi “hoàn tất YC-106” nếu doanh nghiệp định nghĩa yêu cầu phải theo dõi đến hết lần giao mới. Với bài này, **YC-106 hoàn tất khi chuyển hướng được thực hiện lúc 18:08**; GT-701B tiếp tục theo dõi vận chuyển và giao. Định nghĩa này cần xuất hiện rõ trong đặc tả để “yêu cầu hoàn tất” không bị hiểu là “đã giao hàng”.

### 3.3. Ba lựa chọn thiết kế cần bảo vệ

| Lựa chọn | Vì sao chọn | Kiểm soát đi kèm |
|---|---|---|
| Giữ vận đơn gốc, tạo GT-701B và lần giao mới | Chủ hàng vẫn tra cứu được lịch sử, nhưng lần giao thất bại không bị biến thành chưa xảy ra | Liên kết HO-701B → YC-106 → GT-701B; lần giao mới không dùng lại LG-B-03 |
| Chốt chuyển hướng sau nhận giữ, không chốt ở lúc duyệt | Điều phối có quyền duyệt nhưng TT-0 mới có thể xác nhận đúng vật thể trong phạm vi quản lý | Đối chiếu quét, biên nhận hai bên, ô giữ và phiên bản chỉ dẫn trước giao dịch chốt |
| Giữ số phải thu theo kiện, phí chủ hàng thành nghĩa vụ riêng | Đơn giao một phần đã có 400.000 đồng được thu; chuyển hướng không tạo lại khoản đó | K-701B chỉ còn 500.000 đồng phải thu, quét trùng không sinh thêm phí, lệch tiền mở ngoại lệ |

Các nhánh nhận muộn, mất mạng và hủy cạnh tranh ở mục 7 là phần biên của cùng thiết kế: quyền duyệt không thay thế điều kiện thực hiện và không được dùng hiệu chỉnh dữ liệu để giả lập một bàn giao chưa xảy ra.

## 4. Mô hình chuyển trạng thái đề xuất

### 4.1. Yêu cầu giao tiếp

| Từ → đến | Điều kiện chuyển | Tác nhân/bằng chứng | Khi không đạt |
|---|---|---|---|
| Mới → Đã tiếp nhận | Đúng tài khoản, đúng kiện, có mã yêu cầu | Cổng chủ hàng, biên nhận YC-106 lúc 17:06 | Từ chối hoặc chuyển xác minh, không tác động kiện |
| Đã tiếp nhận → Chờ xác nhận phí | Chuyến đã xuất phát, chính sách yêu cầu phí | Điều phối xác định nhánh sau xuất phát | Không hứa chuyển hướng |
| Chờ xác nhận phí → Đang thẩm định | Có xác nhận CH-17 và dữ liệu địa chỉ không đổi | Xác nhận lúc 17:12 | Giữ nguyên luồng hoàn |
| Đang thẩm định → Được duyệt, chờ TT-0 thực hiện | Có phê duyệt, TT-0 nhận chỉ dẫn, còn cửa sổ xử lý | Quyết định lúc 17:18 và bản chỉ dẫn có phiên bản | Nêu rõ lý do không khả thi |
| Chờ thực hiện → Hoàn tất chuyển hướng | Đúng kiện đã nhận giữ trong hạn, đủ bằng chứng bàn giao, không có xung đột chưa giải quyết | Quét nhận, vị trí giữ, xác nhận chuyển hướng và GT-701B | Không tự động đặt hoàn tất chỉ vì đến ETA |
| Trạng thái chưa hoàn tất → Không thực hiện được/Hủy hợp lệ | Hết hạn hoặc có quyết định dừng hợp lệ trước điểm không thể hủy | Mã lý do, người quyết định, thông tin tới các bên liên quan | Không xóa lịch sử, không tự thu hồi thao tác vật lý đã xảy ra |

### 4.2. Kiện và chuyến

```mermaid
flowchart TD
    A["K-701B trên chặng hoàn DP-1 → TT-0"] --> B["TT-0 nhận bàn giao đúng kiện"]
    B --> C{"Đủ duyệt, nhận giữ trong hạn và không xung đột?"}
    C -->|Có| D["Giữ kiểm soát và xác nhận chuyển hướng"]
    C -->|Không| E["Ngoại lệ có chủ sở hữu hoặc tiếp tục hoàn hợp lệ"]
    D --> F["GT-701B hoạt động; HO-701B dừng tại TT-0"]
    F --> G["Xếp CH-G-19 theo bảng kê mới"]
    G --> H["CH-G-19 xuất phát TT-0 → DP-1"]
    H --> I["DP-1 nhận và tạo lần giao mới: chưa xảy ra trong nhật ký"]
    J["CH-H-88 xuất phát với 30 kiện"] --> K["CH-H-88 đến TT-0"]
    K --> L["Bàn giao và đối soát đủ 30 kiện"]
    L -.->|Có K-701B và biên nhận hợp lệ| B
```

Sơ đồ thể hiện luồng được phép, không phải mọi bước đều đã xảy ra: tại 19:00 mới đạt nút CH-G-19 xuất phát. Quyết định “không” không cho phép bỏ kiện khỏi sổ kho; phải có vị trí, bên giữ và quyết định luồng kế tiếp.

| Đối tượng và chuyển trạng thái | Tác nhân và điều kiện | Bằng chứng để chốt |
|---|---|---|
| K-701B: trên chặng hoàn → TT-0 nhận | Bên vận chuyển và kho TT-0 kiểm đếm đúng kiện, thực hiện bàn giao theo quy định | Q-TT-04 cùng biên nhận đủ hai bên; trách nhiệm chuyển theo biên nhận |
| K-701B: đã nhận → giữ kiểm soát | Kho TT-0 có chỉ dẫn hợp lệ và đặt đúng kiện vào ô giữ | Vị trí ô giữ, thời điểm nhận giữ, mã kiện và phiên bản chỉ dẫn; xét hạn trên chứng cứ được phép |
| K-701B: giữ → vào GT-701B | TT-0 xác nhận đủ điều kiện, không có hủy/xung đột chưa giải quyết | Giao dịch chốt chuyển hướng, liên kết hồ sơ và người thực hiện; HO-701B dừng hoàn tại TT-0 |
| CH-H-88: đã xuất phát → đến TT-0 | Bên vận chuyển báo đến điểm nhận được phép; không dùng ETA thay việc đến thực tế | Xác nhận đến chuyến gắn điểm TT-0; chưa tự coi là đã bàn giao hết hàng |
| CH-H-88: đến → bàn giao/đối soát đủ chặng | Hai bên đối chiếu đủ 30 kiện với BK-H-88, giải quyết sai lệch nếu có | Biên nhận chuyến và kết quả kiểm đếm khớp 30; không giảm còn 29 vì quyết định chuyển hướng sau đó |

Chỉ đóng nghiệp vụ bàn giao chặng DP-1 → TT-0 sau khi các điều kiện đối soát chuyến được đáp ứng. Việc một kiện được chuyển hướng sau bàn giao không đổi con số lịch sử 30 kiện lúc xuất phát. Nếu phần mềm có trạng thái “chuyến hoàn hoàn tất”, BA phải làm rõ nó chỉ nói chặng tới TT-0 hay cả hành trình trả về chủ hàng; không dùng một nhãn mơ hồ cho cả hai.

Đối với HO-701B, ghi kết quả **dừng hoàn tại TT-0 do chuyển sang giao tiếp**, liên kết đến YC-106 và GT-701B. Không ghi “đã hoàn cho chủ hàng”, vì chưa có bàn giao như vậy. Cũng không xóa HO-701B, vì chặng hoàn thực tế đã phát sinh.

## 5. Kết quả xử lý gói sự kiện chính

| Mốc | Kết quả đúng, vị trí và trách nhiệm | YC-106 và COD của K-701B | Tác động bị cấm |
|---|---|---|---|
| 17:09 | Gắn Q-DP-57 vào lịch sử xếp xe lúc 16:57; hiện vẫn trên chặng hoàn do bên vận chuyển CH-H-88 giữ | Chờ xác nhận phí; chưa thu, phải thu 500.000 đồng | Lùi trạng thái về “đã xếp, chưa xuất phát” vì gói tin mới đến |
| 17:11 | Nhận diện Q-DP-57 đã xử lý; lưu dấu gửi lại nếu cần, vị trí/trách nhiệm không đổi | Chờ xác nhận phí; COD không đổi | Cộng thêm kiện, thêm phí hoặc tạo thêm một lượt chuyển hoàn |
| 17:12 | Lưu xác nhận phí của đúng CH-17; kiện vẫn trên CH-H-88, bên vận chuyển giữ | Đang thẩm định; COD không đổi, phí theo dõi riêng | Cộng 25.000 đồng vào COD người nhận |
| 17:18 | TT-0 đã nhận chỉ dẫn; kiện vẫn trên xe, bên vận chuyển CH-H-88 giữ | Được duyệt, chờ thực hiện; COD chưa thu | Ghi TT-0 đã nhận kiện hoặc cam kết sáng D+1 ngay |
| 18:04 | TT-0 nhận 30 kiện; trách nhiệm K-701B chuyển sang TT-0 theo biên nhận. Ghi ô giữ và đối chiếu đúng kiện | Chờ chốt chuyển hướng; COD chưa thu | Chỉ dựa vào quét đơn lẻ khi chưa có đủ bằng chứng bàn giao theo quy định bài |
| 18:05 | Q-TT-04 trùng không làm đổi số nhận 30 và số giữ 1; K-701B vẫn ở ô giữ do TT-0 quản lý | Chờ chốt chuyển hướng; COD không đổi | Đếm thành 31 kiện nhận hoặc 2 kiện cần giao tiếp |
| 18:08 | Chuyển hướng được xác nhận trong hạn; HO-701B dừng tại TT-0, GT-701B hoạt động; TT-0 vẫn giữ vật lý | Hoàn tất chuyển hướng; COD chưa thu | Đổi lịch sử thành K-701B chưa từng lên chuyến hoàn |
| 18:15 | Xác nhận lịch 09:00–12:00 D+1 theo năng lực DP-1; kiện vẫn do TT-0 giữ | Hoàn tất; COD chưa thu, không sinh dòng thu từ lịch hẹn | Gán thời điểm xác nhận lịch ngược về 17:06 |
| 18:45 | Ghi xếp CH-G-19 theo bảng kê mới, chờ xuất phát; cập nhật bên giữ theo chứng từ bàn giao mới, không suy chỉ từ quét xếp | Hoàn tất; COD chưa thu | Ghi đã rời TT-0 khi mới chỉ xếp xe |
| 19:00 | Kiện đang trên chặng giao tiếp TT-0 → DP-1; bên vận chuyển CH-G-19 chịu trách nhiệm theo bàn giao chuyến mới | Hoàn tất; COD chưa thu, vẫn phải thu 500.000 đồng | Đánh dấu đã giao người nhận hoặc đã thu 500.000 đồng |

Ở 19:00, bài tập chưa có bằng chứng DP-1 đã nhận hàng, chưa có lần giao mới thành công và chưa có tiền COD mới. Những kết quả đó phải được để mở, không tự điền chỉ vì đã lập lịch.

## 6. Đối soát số kiện, chứng từ và COD

### 6.1. Bảo toàn dấu vết bàn giao

| Điểm kiểm soát | Số lượng và bằng chứng phải khớp |
|---|---|
| DP-1 xuất CH-H-88 | BK-H-88 chốt 30 kiện, có K-701B |
| TT-0 nhận CH-H-88 | Nhận đủ 30 kiện theo biên nhận; Q-TT-04 trùng không tạo kiện thứ 31 |
| Phân luồng tại TT-0 | 29 kiện tiếp tục thuộc luồng hoàn; 1 kiện K-701B vào khu giữ/chuyển hướng. Tổng phân luồng vẫn là 30 |
| Đưa K-701B sang CH-G-19 | Có giao dịch xuất khỏi ô giữ và dòng trên bảng kê chuyến giao tiếp mới; không sửa bảng kê xuất phát cũ |

“29 kiện tiếp tục thuộc luồng hoàn” chỉ là kết quả phân luồng tại TT-0, **không phải bằng chứng 29 kiện đã xuất phát trên chuyến kế tiếp**. Cần sự kiện xuất phát riêng nếu muốn kết luận như vậy.

Mỗi bàn giao phải trả lời được: ai giao, ai nhận, kiện nào, ở đâu, khi nào, tình trạng bên ngoài ra sao, chứng từ nào đối chiếu. Nếu phát hiện thiếu kiện hoặc sai mã, mở ngoại lệ bàn giao trước khi cho phép khẳng định chuyển hướng thành công.

### 6.2. Tách tiền hàng khỏi phí xử lý

| Khoản | Số tiền | Kết luận tại 19:00 ngày D |
|---|---:|---|
| COD của K-701A | 400.000 đồng | Đã thu, có bằng chứng giao và bảng kê khớp; giữ nguyên |
| COD của K-701B | 500.000 đồng | Chưa thu; là số phải thu cho lần giao mới nếu không có thay đổi hợp lệ khác |
| Tổng COD của đơn | 900.000 đồng | 400.000 đã thu + 500.000 còn phải thu; không phải số thu lại ở K-701B |
| Phí xử lý giao tiếp | 25.000 đồng | Chủ hàng đã chấp thuận; theo dõi riêng với COD |

Bài chưa cung cấp quy tắc ghi nhận phí vào công nợ tại lúc duyệt, lúc chuyển hướng hay lúc giao thành công. BA phải yêu cầu làm rõ mốc hạch toán đó trước khi đặc tả tự động ghi công nợ. Có thể kết luận chắc chắn rằng **không được thu thêm 25.000 đồng từ người nhận** và không được tạo nhiều dòng phí chỉ vì quét trùng.

Nếu thực thu ở lần giao sau khác 500.000 đồng, phải mở ngoại lệ COD, đối chiếu khoản được phép thu, chứng từ thu và tiền bàn giao. Không đổi số phải thu về bằng số thực thu để làm mất chênh lệch. Bằng chứng giao thành công và đối soát thu hộ là hai kiểm soát liên quan nhưng không thay thế nhau.

## 7. Xử lý các nhánh ngoại lệ

### 7.1. TT-0 nhận lúc 18:16

Không đạt điều kiện nhận giữ trước hoặc đúng 18:10. YC-106 chuyển thành “không thực hiện được trong cửa sổ hiện tại”, ghi lý do nhận hàng sau hạn. Chặng hoàn đã chạy vẫn tồn tại; kiện tiếp tục luồng hoàn hợp lệ. Không lùi giờ nhận về ETA 17:50 hoặc giờ phê duyệt 17:18 để đủ hạn.

Nếu doanh nghiệp muốn cho phép ngoại lệ sau hạn, phải có một luồng phê duyệt riêng, quyền rõ ràng và đánh giá năng lực thực tế. Không tự coi sự chấp thuận phí của chủ hàng là quyền bỏ qua giới hạn của TT-0. Không tự kết luận được thu phí khi yêu cầu không thực hiện được, vì quy tắc hạch toán phí còn cần xác nhận.

### 7.2. Mất kết nối tại TT-0

Tách hai vấn đề: tiếp nhận hàng thực tế và quyền chuyển hướng. Kho vẫn phải thực hiện bàn giao an toàn theo quy trình dự phòng đã được phê duyệt, lưu chứng từ và vị trí kiện. Nhưng ở dữ kiện nhánh này, chưa xác minh được phiên bản yêu cầu, chưa có chứng cứ đủ điều kiện nhận giữ trong hạn, nên **không tự thực hiện chuyển hướng**.

Có thể tạm giữ tại khu kiểm soát nếu quy trình dự phòng cho phép, nhưng trạng thái phải là ngoại lệ chờ xác minh, không phải giao tiếp hoàn tất. Điều phối cần chốt phương án trước khi có bàn giao tiếp theo và không để kiện biến mất khỏi cả hai luồng. Nếu không có quyền giữ ngoại lệ hoặc không kịp xác nhận điều kiện, tiếp tục phương án hoàn hiện hành.

Sau khi có mạng, đồng bộ sự kiện gốc cùng thời điểm phát sinh và chứng từ, kiểm tra xung đột rồi mới xác định kết quả. Không đặt giờ máy chủ nhận bằng giờ tác nghiệp, cũng không mặc định mọi ghi chép ngoại tuyến đều đáng tin. Nếu quy trình cho phép dùng bằng chứng ngoại tuyến để xét hạn, cần quy định rõ loại bằng chứng, quyền xác nhận và cách chống sửa giờ; bài này chưa cấp ngoại lệ đó.

### 7.3. Sự kiện “đã giao” mâu thuẫn đến muộn

Không chọn trạng thái theo nguyên tắc “gói tin tới sau thắng”. Kiểm tra kiện, mã lần giao, tác nhân, thời điểm, tính hợp lệ của chuyển trạng thái và bằng chứng đi kèm. Trạng thái “đã giao” lúc 14:21 không có bằng chứng giao, lại mâu thuẫn với hồ sơ thất bại và chuỗi xuất hoàn, phải đưa vào hàng chờ xác minh.

Trong thời gian chưa giải quyết mâu thuẫn, không tự đánh dấu đã thu COD hay cho rằng đơn đã hoàn thành. Nếu mâu thuẫn có thể làm thay đổi quyền chuyển hướng, chặn bước xác nhận chuyển hướng cuối cùng cho đến khi điều phối xử lý. Khi hiệu chỉnh, giữ cả sự kiện gốc, lý do không chấp nhận và người phê duyệt hiệu chỉnh.

### 7.4. Nhân viên định thu lại toàn bộ 900.000 đồng

Chặn xác nhận khoản thu không khớp số phải thu của VD-701B. Hiển thị 500.000 đồng, dẫn chiếu khoản 400.000 đồng đã thu của K-701A và không yêu cầu người nhận nộp lại tiền đã đối soát. Nếu đã thực thu sai, mở xử lý chênh lệch và hoàn trả theo quy trình có thẩm quyền; không dùng thao tác đổi trạng thái giao để che tiền thu sai.

### 7.5. Hủy yêu cầu đồng thời với chuyển hướng

Phải có điểm chốt nghiệp vụ và kiểm tra phiên bản trước khi xác nhận thao tác. Trong bài, điểm chốt là giao dịch xác nhận chuyển hướng lúc 18:08, không phải lúc tiếp nhận YC-106.

- Nếu hủy hợp lệ được ghi nhận trước khi giao dịch chuyển hướng chốt, không được chốt theo phiên bản yêu cầu cũ. Kiện được giải phóng về luồng hoàn sau khi kiểm tra vị trí và chứng từ.
- Nếu chuyển hướng đã chốt trước, không được trả YC-106 về “chưa xử lý”. Ghi rằng hủy trực tiếp không còn áp dụng và chuyển yêu cầu mới sang đánh giá tác động trên GT-701B.
- Nếu chưa xác định thứ tự do đồng bộ chậm, giữ ở ngoại lệ có chủ sở hữu, không cho hai đội đồng thời xuất cùng kiện vào hai luồng.

BA cần đặc tả hành vi cạnh tranh quan sát được, không chỉ ghi chung “hệ thống xử lý đồng thời”.

## 8. Dữ liệu tối thiểu để truy vết và ngăn xử lý lặp

Không cần thiết kế hạ tầng chi tiết. Cần nêu dữ liệu nào ảnh hưởng trực tiếp đến quyết định kho và giao nhận:

| Nhóm dữ liệu | Nội dung cần có | Mục đích |
|---|---|---|
| Liên kết đối tượng | Đơn, kiện, vận đơn gốc, hồ sơ hoàn, yêu cầu, hồ sơ giao tiếp, chuyến, lần giao | Không mở lại kiện đã giao hoặc lẫn hai lần giao |
| Quyền và phạm vi | Chủ thể yêu cầu, tài khoản xác thực, phạm vi kiện, địa chỉ được phép, người duyệt | Chỉ thi hành yêu cầu có thẩm quyền |
| Thời gian | Thời điểm yêu cầu khai báo, máy chủ tiếp nhận, sự kiện phát sinh, duyệt, thực hiện | Phân loại đến muộn, xét hạn, dựng lịch sử vật lý |
| Bàn giao | Bên giao/nhận, địa điểm, ô giữ, bảng kê, biên nhận, tình trạng kiện | Xác định ai chịu trách nhiệm từng chặng |
| Chống lặp | Mã sự kiện nguồn, nguồn phát, mã thao tác nghiệp vụ, phiên bản yêu cầu | Một sự kiện gửi lại không tạo tác động lần hai |
| COD/phí | Khoản phải thu theo kiện, dòng thực thu, bảng kê thu hộ, khoản đã đối soát, xác nhận phí riêng | Không thu lại phần đã giao hoặc trộn phí vào COD |
| Kết quả ngoại lệ | Lý do, bằng chứng, người xử lý, quyết định, bước tiếp theo | Có thể bàn giao xử lý mà không suy đoán |

Mã sự kiện giúp nhận ra lần truyền lại giống hệt nhau. Nhưng hai mã sự kiện khác nhau vẫn có thể mô tả cùng một lần quét vật lý. Vì vậy, còn phải kiểm tra ràng buộc nghiệp vụ: một kiện không được nhận hai lần vào cùng bàn giao, không được ở hai chuyến đang vận chuyển đồng thời, và một xác nhận chuyển hướng không sinh hai hồ sơ giao tiếp đang hiệu lực.

Nếu hai sự kiện cùng mã nhưng khác nội dung, đó không phải bản gửi lại vô hại. Ghi nhận xung đột để kiểm tra, không âm thầm ghi đè dữ liệu đã dùng để bàn giao hoặc tính tiền.

## 9. Tiêu chí nghiệm thu tham khảo

Các tiêu chí dưới đây là chuẩn tự đối chiếu cho bài thực hành, không thay thế việc chốt chính sách với đơn vị vận hành.

| Mã | Cho trước và khi | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | CH-H-88 đã xuất phát lúc 17:00; nhận YC-106 lúc 17:06 | Yêu cầu đi vào nhánh sau xuất phát; K-701B vẫn ở chặng hoàn, không xóa dòng khỏi BK-H-88 |
| NT-02 | Tài khoản yêu cầu đúng quyền nhưng chưa chấp thuận phí | Không duyệt thực hiện cuối cùng; hiển thị điều kiện đang thiếu và đơn vị theo dõi |
| NT-03 | Chủ hàng khai đã gửi 16:54 nhưng hệ thống chỉ có biên nhận 17:06 | Lưu hai thông tin có nhãn khác nhau; không dùng lời khai để áp dụng nhánh trước xuất phát |
| NT-04 | Đã có xuất phát 17:00; nhận Q-DP-57 xảy ra 16:57 | Bổ sung lịch sử xếp xe; không lùi trạng thái hiện tại của kiện |
| NT-05 | Gửi lại Q-DP-57 hoặc Q-TT-04 cùng nội dung | Không tăng số kiện, không tạo hồ sơ giao tiếp hoặc phí thứ hai |
| NT-06 | Duyệt lúc 17:18, TT-0 mới chỉ nhận chỉ dẫn | YC-106 là chờ thực hiện; vị trí/trách nhiệm kiện chưa chuyển về TT-0 |
| NT-07 | TT-0 nhận đủ chứng từ, đúng kiện và nhận giữ lúc 18:04 | Cho phép xác nhận chuyển hướng; có liên kết HO-701B → YC-106 → GT-701B và vị trí kiểm soát |
| NT-08 | Tất cả điều kiện khác đã đạt, nhận giữ đúng 18:10 | Được xét trong hạn; cùng dữ kiện nhưng nhận giữ 18:10:01 thì không đạt cửa sổ của bài |
| NT-09 | TT-0 chỉ nhận giữ lúc 18:16 | Không ghi thành công theo phê duyệt cũ; có lý do sau hạn và luồng xử lý tiếp theo |
| NT-10 | Mất mạng, không kiểm tra được phiên bản và điều kiện hạn | Không chốt chuyển hướng theo dữ liệu cũ; kiện vẫn có vị trí, người chịu trách nhiệm và hồ sơ ngoại lệ |
| NT-11 | K-701A đã giao và thu 400.000 đồng; phát lại K-701B | K-701A không đổi; khoản phải thu của K-701B vẫn là 500.000 đồng; lần giao mới có mã riêng |
| NT-12 | Nhập thực thu 900.000 đồng cho K-701B | Không tự ghi khớp COD; báo chênh lệch với khoản phải thu và yêu cầu xử lý đúng quyền |
| NT-13 | Có xác nhận phí 25.000 đồng, quét nhận bị gửi lặp | Phí không nhập vào COD người nhận; không phát sinh nhiều nghĩa vụ phí từ bản gửi lặp |
| NT-14 | Hủy yêu cầu và chuyển hướng cạnh tranh | Chỉ một kết quả chốt có hiệu lực; bên thua nhận kết quả xung đột rõ ràng, không tạo hai luồng xuất kiện |
| NT-15 | Chỉ có trạng thái “đã giao” mâu thuẫn, thiếu bằng chứng | Không tự hoàn tất giao hoặc thu hộ; có ngoại lệ xác minh và ngăn quyết định dựa trên trạng thái chưa đáng tin |
| NT-16 | Đến 19:00 CH-G-19 mới xuất phát | Có trạng thái đang vận chuyển giao tiếp; không có bằng chứng giao hoặc tiền thu mới bị tự sinh |

Để kiểm thử NT-08, phải thống nhất múi giờ nghiệp vụ và độ chính xác thời gian được hệ thống lưu. Nếu hệ thống chỉ lưu phút, BA không được dùng ca 18:10:01 như thể có dữ liệu giây; cần sửa đặc tả dữ liệu hoặc chọn ca biên phù hợp. Đây là một yêu cầu cần chốt trước khi triển khai, không phải lý do làm mờ điều kiện đúng hạn.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đổi cả DH-701 về “đang giao” khi chỉ có yêu cầu cho K-701B | Đồng nhất đơn, kiện và lần giao; K-701A đã giao có thể bị phát lại hoặc thu tiền lần hai | Sai: mở lại cả đơn → Đúng: khóa phạm vi YC-106 ở K-701B/VD-701B, tạo lần giao mới, giữ K-701A và LG-A-01 nguyên trạng |
| Xóa K-701B khỏi BK-H-88 ngay khi duyệt | Nhầm ý định chuyển hướng với hàng đã được giữ; bảng kê không còn chứng minh 30 kiện đã giao cho bên vận chuyển | Giữ bản chốt xuất phát, chỉ tạo bản ghi phân luồng sau khi TT-0 nhận đúng kiện và bàn giao có hiệu lực |
| Dùng ETA 17:50 hoặc lời khai gửi 16:54 để chứng minh đủ hạn | Dùng thời gian dự kiến/khai báo thay bằng chứng tiếp nhận; một ca nhận sau 18:10 bị báo thành công sai | Lưu từng loại thời gian riêng; xét nhánh theo biên nhận YC-106 và xét nhận giữ theo chứng cứ được phép, không lùi giờ |
| Gói quét tới sau luôn ghi đè trạng thái hiện tại | Chỉ nhìn thời điểm truyền tin; quét 16:57 đến muộn làm kiện “chưa xuất phát”, hoặc trạng thái giao thiếu chứng cứ làm mất COD phải thu | Dựng lịch sử bằng sự kiện hợp lệ; chống lặp theo mã và kiểm tra nghiệp vụ, đưa xung đột vào xác minh thay vì ghi đè |
| Thu 900.000 đồng, hoặc 525.000 đồng, ở lần giao mới của K-701B | Lấy tổng đơn hoặc cộng phí chủ hàng vào COD; người nhận bị thu lại tiền hoặc thu sai nghĩa vụ | Hiển thị khoản phải thu 500.000 đồng gắn VD-701B; tách phí 25.000 đồng, đối soát khoản 400.000 đồng đã thu; lệch thực thu phải mở ngoại lệ |
| TT-0 mất mạng vẫn chốt theo chỉ dẫn cũ, hoặc để lệnh giữ tồn tại vô hạn | Không kiểm tra phiên bản và không có người sở hữu ngoại lệ; yêu cầu đã hủy vẫn được thực hiện, hoặc kiện nằm ngoài kế hoạch | Chỉ bàn giao/tạm giữ theo quy trình dự phòng được duyệt; ghi vị trí, bên giữ và hạn xử lý. Kiểm tra phiên bản và bằng chứng hạn trước chốt, quá điều kiện thì kết thúc yêu cầu có lý do |

## Câu hỏi tự kiểm tra

1. Vì sao một đơn đã giao một phần không thể được đại diện đầy đủ bằng một trạng thái của một vận đơn?
2. YC-106 đã hoàn tất nhưng K-701B chưa được giao: có mâu thuẫn không? Bằng chứng nào còn thiếu để kết luận giao thành công?
3. Tại sao thời điểm sự kiện vật lý phát sinh và thời điểm máy chủ nhận đều cần được giữ, thay vì chọn một trong hai?
4. Hai bản tin có cùng mã sự kiện nhưng khác số kiện hoặc khác thời gian có được bỏ qua như bản gửi lặp vô hại không?
5. Xác nhận trả phí của chủ hàng đã đủ để BA kết luận hệ thống phải ghi tăng công nợ ngay lúc duyệt chưa?
6. Hệ thống chỉ lưu đến phút thì có thể nghiệm thu chính xác cặp ca 18:10:00 và 18:10:01 không? Cần chốt thêm gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không đại diện đủ:** Đơn chứa hai kiện có kết quả khác nhau; trong mô hình bài này mỗi kiện có vận đơn riêng và nhiều lần giao. Gộp trạng thái theo đơn sẽ che việc K-701A đã giao/đã thu trong khi K-701B còn vận chuyển/chưa thu, làm sai điều kiện tác nghiệp.
2. **Không mâu thuẫn:** YC-106 chỉ theo dõi đến khi chuyển hướng được thực hiện. Muốn kết luận giao thành công phải có lần giao mới và bằng chứng giao hợp lệ; đối soát COD vẫn cần thêm chứng từ thu và tiền bàn giao, không suy từ trạng thái yêu cầu.
3. **Phục vụ hai kiểm soát khác nhau:** Thời điểm phát sinh giúp dựng hành trình thực tế; thời điểm tiếp nhận cho biết hệ thống biết sự kiện/yêu cầu khi nào và hỗ trợ đánh giá truyền chậm. Giữ cả hai cho phép bổ sung quét cũ mà không làm lùi trạng thái hoặc giả mạo thời điểm nhận yêu cầu.
4. **Không:** Cùng mã nhưng khác nội dung là xung đột dữ liệu, không phải bản sao đã chứng minh. Phải giữ dấu vết và xác minh nguồn/nội dung có thẩm quyền, vì bản ghi đã được dùng để bàn giao hoặc tính tiền không được âm thầm thay thế.
5. **Chưa đủ:** Xác nhận phí là điều kiện cho phép xử lý, không tự xác định mốc ghi nợ. Bài chưa chốt ghi nợ khi duyệt, chuyển hướng hay giao thành công; cần làm rõ cả trường hợp không thực hiện được, đồng thời luôn tách khoản phí khỏi COD người nhận.
6. **Không:** Hai thời điểm khác nhau ở phần dữ liệu mà hệ thống không lưu nên không thể phân biệt kết quả đáng tin cậy. Cần chốt múi giờ, độ chính xác và nguồn thời gian có thẩm quyền; nâng độ chính xác nếu yêu cầu phân định theo giây, hoặc thiết kế lại ca kiểm thử theo chính sách thời gian đã được thống nhất, không tự nới hạn.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi yêu cầu ghi đúng K-701B/VD-701B; chạy thử không làm đổi kết quả giao và COD của K-701A.
- [ ] Trạng thái yêu cầu, kiện, chuyến và lần giao được tách; duyệt YC-106 không tự đưa kiện về TT-0 hoặc đánh dấu đã giao.
- [ ] Có biên nhận hệ thống cho thời điểm tiếp nhận; thời điểm khai báo, phát sinh và máy chủ nhận có nhãn riêng, không ghi đè nhau.
- [ ] Chỉ TT-0 được nhận giữ/chuyển hướng trong ca này; thử yêu cầu can thiệp ngoài điểm được phép phải bị từ chối hoặc chuyển đúng luồng xác minh.
- [ ] Ca đúng 18:10 và ca quá hạn có kết quả theo chính sách đã chốt; múi giờ, độ chính xác và bằng chứng xét hạn được xác định trước kiểm thử.
- [ ] Gửi lại Q-DP-57 và Q-TT-04 không tăng số nhận 30, số phân luồng 1 hoặc nghĩa vụ phí; cùng mã khác nội dung tạo ngoại lệ.
- [ ] BK-H-88 giữ bản chốt 30 kiện; biên nhận TT-0 khớp 30; tổng phân luồng 29 + 1 và bảng kê CH-G-19 có liên kết truy vết riêng.
- [ ] Khi mất mạng, kiện vẫn có vị trí và bên giữ theo quy trình dự phòng; thiếu phiên bản/quyền/bằng chứng thì không chốt chuyển hướng.
- [ ] Hủy và chuyển hướng cạnh tranh chỉ tạo một kết quả chốt; người xử lý thấy lý do xung đột và luồng tiếp theo, không có hai chuyến đang giữ cùng kiện.
- [ ] Màn hình thu hộ chỉ yêu cầu 500.000 đồng cho K-701B; phí 25.000 đồng tách khỏi COD, thực thu khác số phải thu được giữ nguyên để đối soát ngoại lệ.
- [ ] Chỉ xác nhận lịch 09:00–12:00 D+1 sau phản hồi năng lực DP-1; tại 19:00 không tự sinh bằng chứng giao hoặc dòng tiền mới.
- [ ] Mỗi ngoại lệ có chủ sở hữu, lý do, bằng chứng và điểm kết thúc/điều kiện giải phóng giữ; không còn lệnh giữ không thời hạn.

## 10. Kết luận rút ra từ bài thực hành

Phương án đúng không phải là “hủy hoàn và bật lại giao”. Đó là một chuỗi quyết định có kiểm soát: **tiếp nhận ý định mới → xác minh quyền và điều kiện → chỉ dẫn điểm được phép xử lý → nhận giữ vật lý → chuyển hướng có dấu vết → xác nhận năng lực giao tiếp**.

Kết quả bài chính tại 19:00 ngày D là K-701B đã chuyển sang luồng giao tiếp và đang trên CH-G-19. K-701A vẫn đã giao thành công; 400.000 đồng COD đã thu không bị thu lại; 500.000 đồng của K-701B chưa được thu; lịch giao D+1 đã được DP-1 xác nhận nhưng chưa thực hiện. BK-H-88 vẫn chứng minh chặng hoàn đã vận chuyển 30 kiện đến TT-0.

Khi rà lại phương án của mình, hãy hỏi: **Nếu chỉ nhìn lịch sử quét, chứng từ bàn giao và bảng kê COD, một người khác có giải thích được kiện đang ở đâu, ai chịu trách nhiệm và vì sao còn phải thu đúng số tiền đó không?** Nếu chưa, đặc tả vẫn còn một khoảng trống vận hành.

## Tài liệu tham khảo

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis). Tra cứu chuẩn sự kiện truy vết, thời điểm sự kiện/ghi nhận, điểm đọc, vị trí nghiệp vụ và từ vựng bước nghiệp vụ để mô tả quét nhận, xếp chuyến, bàn giao và chuyển hướng nhất quán.
2. [GS1 — Global Traceability Standard](https://www.gs1.org/standards/traceability). Tra cứu nguyên tắc liên kết đối tượng, sự kiện theo dõi quan trọng và dữ liệu truy vết cần thiết để kiểm tra trách nhiệm hàng hóa qua các điểm bàn giao.
3. [UPS — Delivery Intercept, tra cứu trong mục Support](https://www.ups.com/). Đối chiếu khái niệm yêu cầu can thiệp lộ trình như hoàn về người gửi hoặc đổi lịch và phân biệt gửi yêu cầu với thực hiện thành công; không suy ra quyền can thiệp giữa đường hay cam kết khả thi cho ca này.

Các nguồn là tài liệu tham chiếu mô hình/nghiệp vụ. Mốc 18:10, phí 25.000 đồng, quyền TT-0 và cách kết thúc YC-106 là giả định riêng được cho trong bài; khi đặc tả thực tế phải chốt với đơn vị vận hành, không gán các giả định đó cho GS1 hoặc UPS.
