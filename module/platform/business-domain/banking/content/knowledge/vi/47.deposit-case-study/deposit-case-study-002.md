# Đối chiếu quyền giao dịch trước khi thực hiện nộp và rút tiền

Trước khi nhận tiền mặt hoặc chi tiền từ một tài khoản tiền gửi, ngân hàng phải xác định người đang yêu cầu giao dịch có vai trò gì, người đó có quyền thực hiện hành động cụ thể hay không, và tài khoản/sản phẩm có cho phép hành động đó tại thời điểm giao dịch hay không. Việc xác minh giấy tờ tùy thân chỉ chứng minh danh tính; nó không tự chứng minh người đó là chủ tài khoản hoặc có quyền rút tiền.

Điểm cần phân biệt rõ là **người nộp tiền vào tài khoản của người khác không mặc nhiên cần quyền vận hành tài khoản**, trong khi **người rút tiền phải là chủ tài khoản hoặc người có thẩm quyền hợp lệ cho đúng loại giao dịch**. Chính sách ngân hàng có thể yêu cầu nhận diện người nộp tiền, ghi nhận mục đích/nguồn tiền hoặc từ chối một số khoản nộp của bên thứ ba; các yêu cầu đó cần được kiểm tra riêng. Khi rút tiền, phải kiểm tra phạm vi ủy quyền, chữ ký, số người ký, giới hạn giá trị, trạng thái tài khoản, số dư khả dụng và điều kiện của sản phẩm tiền gửi.

Bài thực hành sử dụng một hồ sơ khách hàng cá nhân, một giao dịch nộp tiền từ bên thứ ba, một người được ủy quyền rút tiền và một tài khoản doanh nghiệp có quy tắc hai chữ ký. Các số tiền và giới hạn là dữ kiện minh họa; khi áp dụng phải thay bằng hồ sơ, hợp đồng, giấy ủy quyền và ma trận thẩm quyền thực tế của ngân hàng.

## 1. Câu hỏi phải trả lời trước khi giao dịch

Một giao dịch nộp/rút tiền chỉ được thực hiện khi bốn câu hỏi sau đã được giải đáp:

1. **Người đang giao dịch là ai?** Xác minh danh tính và tư cách của người đến quầy hoặc người gửi yêu cầu qua kênh được phép.
2. **Người đó đang hành động với tư cách nào?** Chủ tài khoản, người đại diện theo pháp luật, người giám hộ, người được ủy quyền, người nộp tiền hộ hay người nhận tiền.
3. **Vai trò đó có quyền đối với hành động cụ thể không?** Quyền nộp tiền, rút tiền, tất toán, rút trước hạn, thay đổi chỉ định đáo hạn và nhận thông tin tài khoản là các quyền khác nhau.
4. **Tài khoản và sản phẩm có cho phép giao dịch không?** Kiểm tra trạng thái tài khoản, số dư khả dụng, phong tỏa, hạn mức, điều khoản tiền gửi, ngày giá trị và chứng từ.

Không suy ra quyền rút tiền từ việc người đó biết số tài khoản, có sổ tiết kiệm, mang theo giấy tờ của chủ tài khoản hoặc đã từng nộp tiền vào tài khoản.

## 2. Phân biệt danh tính, tư cách và quyền giao dịch

| Khái niệm | Cần xác minh điều gì? | Ví dụ |
|---|---|---|
| Danh tính | Người xuất trình giấy tờ có đúng là người đó không, giấy tờ còn hợp lệ theo quy định không? | Đối chiếu ảnh, thông tin, giấy tờ gốc/định danh điện tử theo kênh được chấp nhận |
| Chủ tài khoản | Người đó có phải chủ sở hữu tài khoản/tiền gửi không? | Tên và định danh khớp hồ sơ mở tài khoản |
| Người đại diện | Người đó có quyền đại diện theo pháp luật hoặc theo quyết định có hiệu lực không? | Người đại diện doanh nghiệp, cha/mẹ hoặc người giám hộ trong trường hợp áp dụng |
| Người được ủy quyền | Có văn bản/ủy quyền điện tử hợp lệ và còn hiệu lực không? | Giấy ủy quyền rút tiền trong giới hạn và thời hạn xác định |
| Người nộp tiền | Người đó có thể giao tiền vào tài khoản theo chính sách không? | Người thân nộp tiền vào tài khoản tiết kiệm của khách hàng |
| Người nhận tiền | Người đó có quyền nhận khoản chi tiền theo chỉ thị không? | Người được ủy quyền nhận tiền mặt hoặc người nhận theo chứng từ hợp lệ |

### Danh tính đúng không đồng nghĩa có quyền

Nhân viên có thể xác minh đúng người đang đứng tại quầy nhưng vẫn phải từ chối rút tiền nếu người đó không phải chủ tài khoản và không có ủy quyền phù hợp. Ngược lại, người được ủy quyền có thể có quyền thực hiện giao dịch nhưng ngân hàng vẫn phải xác minh danh tính của họ trước khi chi tiền.

### Quyền phải khớp với loại hành động

Một văn bản có thể chỉ cho phép:

- Nộp tiền vào một tài khoản cụ thể.
- Rút tiền mặt từ tài khoản thanh toán.
- Nhận tiền theo một giao dịch đã được chủ tài khoản phê duyệt.
- Rút tiền trong một giới hạn mỗi lần hoặc mỗi ngày.
- Tất toán một khoản tiền gửi tại ngày đáo hạn.

Không mở rộng các quyền này sang hành động khác nếu văn bản và chính sách không cho phép. Quyền rút tiền từ tài khoản thanh toán không tự bao gồm quyền tất toán tiền gửi có kỳ hạn, rút trước hạn, thay đổi người thụ hưởng hoặc đóng tài khoản.

## 3. Kiểm tra quyền trước khi nhận tiền nộp

### Xác định loại khoản nộp

Nhân viên phải xác định khách hàng đang:

- Nộp tiền vào tài khoản thanh toán.
- Nộp tiền vào tài khoản tiết kiệm/tiền gửi có kỳ hạn.
- Nộp tiền vào tài khoản đồng sở hữu.
- Nộp tiền vào tài khoản doanh nghiệp.
- Nộp tiền để thanh toán khoản vay, thẻ hoặc nghĩa vụ khác.
- Nộp tiền theo chứng từ thu hộ hoặc giao dịch có mã tham chiếu.

Mỗi loại khoản nộp có yêu cầu xác định tài khoản đích, chủ tài khoản, sản phẩm, mục đích và chứng từ khác nhau.

### Nộp tiền vào tài khoản của chính mình

Người nộp phải được nhận diện theo yêu cầu của kênh và chính sách. Nhân viên xác nhận đúng tài khoản đích, đồng tiền, số tiền, tình trạng nhận tiền mặt và các điều kiện hạn chế. Nếu khoản nộp đồng thời yêu cầu mở tiền gửi có kỳ hạn, chọn kỳ hạn, lãi suất, người thụ hưởng hoặc chỉ định đáo hạn thì phải xác nhận riêng các điều khoản đó.

### Nộp tiền vào tài khoản của người khác

Người nộp tiền không mặc nhiên phải có quyền rút hoặc vận hành tài khoản của người nhận. Nếu chính sách sản phẩm cho phép nộp từ bên thứ ba, ngân hàng có thể nhận tiền sau khi:

- Xác minh tài khoản đích và tên người thụ hưởng theo quy trình.
- Nhận diện người nộp theo ngưỡng và quy định áp dụng.
- Ghi nhận quan hệ/người nộp, mục đích và nguồn tiền khi cần.
- Kiểm tra tài khoản có được phép nhận tiền Có hay đang bị hạn chế.
- Kiểm đếm và xác thực tiền mặt.
- Cấp chứng từ nộp tiền và cập nhật bút toán sau khi nhận tiền hợp lệ.

Việc nộp tiền không cấp cho người nộp quyền tra cứu số dư, lấy sao kê, rút tiền, đổi thông tin, tất toán hoặc chỉ định người thụ hưởng. Nhân viên không được tiết lộ thông tin tài khoản của người nhận vượt quá thông tin cần thiết để xác nhận giao dịch.

### Tài khoản không được nhận tiền

Nếu tài khoản đã đóng, bị hạn chế nhận Có, bị phong tỏa theo quyết định có hiệu lực hoặc không hỗ trợ loại khoản nộp, không tự ghi Có. Thực hiện quy trình từ chối/hoàn lại tiền đã nhận theo trạng thái thực tế và lưu chứng từ. Nếu tài khoản chỉ bị hạn chế ghi Nợ nhưng vẫn được phép nhận Có, phải áp dụng đúng phạm vi hạn chế.

### Nộp tiền vào tiền gửi có kỳ hạn

Không mặc định mọi khoản tiền gửi có kỳ hạn cho phép nộp thêm sau khi mở. Kiểm tra hợp đồng/sản phẩm: khoản tiền gửi có được bổ sung vốn không, bổ sung vào cùng hợp đồng hay phải mở khoản mới, ngày giá trị, kỳ hạn, lãi suất và điều kiện tất toán. Người nộp tiền bên thứ ba không được tự thay đổi điều khoản tiền gửi nếu không có quyền hợp lệ.

### Nộp tiền để trả nợ

Nếu khách hàng nộp tiền để thanh toán khoản vay, phải xác định mã khoản vay, người vay, kỳ đến hạn và cách phân bổ tiền vào phí, lãi, gốc hoặc khoản quá hạn theo hợp đồng/chính sách. Không chỉ ghi Có một tài khoản tiền gửi rồi coi khoản vay đã được trả. Nếu nộp thừa, xác định cách xử lý số dư thừa và người có quyền chỉ định.

## 4. Kiểm tra quyền trước khi chi tiền rút

### Xác định đúng chủ tài khoản và người yêu cầu

Đối chiếu người yêu cầu với hồ sơ chủ tài khoản, mẫu chữ ký, phương thức xác thực và thông tin định danh. Nếu người yêu cầu là đại diện/ủy quyền, kiểm tra tư cách và phạm vi quyền trước khi xử lý số dư.

### Kiểm tra văn bản ủy quyền

Tối thiểu phải xem xét:

- Bên ủy quyền và bên được ủy quyền có được định danh đúng không.
- Văn bản có đúng hình thức được ngân hàng chấp nhận không.
- Tài khoản/sản phẩm được nêu có khớp không.
- Phạm vi hành động có bao gồm rút tiền mặt không.
- Giới hạn theo mỗi giao dịch, ngày, kỳ hoặc tổng giá trị là bao nhiêu.
- Thời điểm bắt đầu, ngày hết hạn và điều kiện chấm dứt.
- Có bị thu hồi, thay thế, tạm dừng hoặc có tranh chấp không.
- Có yêu cầu chữ ký, xác nhận hoặc chứng thực bổ sung không.
- Người được ủy quyền có được nhận tiền trực tiếp hay chỉ được lập yêu cầu.

Nếu không xác minh được tình trạng hiệu lực hoặc có mâu thuẫn giữa các văn bản, tạm dừng chi tiền và chuyển cấp kiểm tra.

### Quyền đại diện doanh nghiệp

Với tài khoản doanh nghiệp, không chỉ kiểm tra người đến quầy có chức danh giám đốc/kế toán trưởng. Cần đối chiếu hồ sơ pháp lý, người đại diện, quyết định/ủy quyền, danh sách người ký, mẫu chữ ký, quy tắc kết hợp chữ ký, hạn mức và phân quyền theo hồ sơ ngân hàng đã chấp nhận.

### Tài khoản đồng sở hữu

Kiểm tra hình thức vận hành đã đăng ký: mỗi chủ tài khoản được giao dịch riêng, cần tất cả đồng chủ cùng ký, hoặc chỉ định một người đại diện. Không suy đoán quyền từ quan hệ gia đình hoặc việc một người đã từng giao dịch thay.

### Người chưa thành niên hoặc người cần đại diện

Nếu chủ tài khoản chưa thành niên hoặc thuộc trường hợp cần đại diện theo quy định, kiểm tra hồ sơ người đại diện, phạm vi quản lý tài sản và các giới hạn áp dụng. Không mặc định người thân đi cùng có quyền rút toàn bộ tiền.

## 5. Điều kiện tài khoản và số dư trước khi rút

Ngay cả khi quyền giao dịch hợp lệ, ngân hàng vẫn phải kiểm tra điều kiện tài khoản và số tiền có thể chi.

### Trạng thái tài khoản

Kiểm tra tài khoản đang hoạt động, tạm khóa, phong tỏa toàn bộ/một phần, hạn chế ghi Nợ, đóng hoặc có yêu cầu kiểm soát đặc biệt. Phải đọc phạm vi và hiệu lực của lệnh hạn chế; không áp dụng phong tỏa toàn bộ nếu quyết định chỉ giới hạn một khoản tiền hoặc một loại giao dịch.

### Số dư kế toán và số dư khả dụng

Số dư kế toán không đồng nghĩa số tiền có thể rút. Cần trừ khoản phong tỏa, hold, giao dịch đang chờ và các nghĩa vụ phải giữ theo chính sách; cộng hạn mức thấu chi chỉ khi tài khoản được cấp và giao dịch được phép sử dụng.

\[
\text{Số dư khả dụng}
= \text{Số dư kế toán}
- \text{Phong tỏa}
- \text{Hold hợp lệ}
+ \text{Hạn mức thấu chi được phép}
\]

Ví dụ: số dư kế toán 250 triệu đồng, phong tỏa 20 triệu đồng và hold 10 triệu đồng thì số dư khả dụng là 220 triệu đồng nếu không có thấu chi. Yêu cầu rút 230 triệu đồng không đủ điều kiện dù số dư kế toán lớn hơn 230 triệu.

### Hạn mức rút tiền

Kiểm tra hạn mức theo giao dịch, ngày, kênh, loại tài khoản, khách hàng và quyền người được ủy quyền. Hạn mức của tài khoản, hạn mức của kênh và hạn mức trong giấy ủy quyền có thể cùng áp dụng; giao dịch phải thỏa tất cả điều kiện liên quan.

### Tiền gửi có kỳ hạn

Kiểm tra:

- Chủ sở hữu khoản tiền gửi và người có quyền yêu cầu tất toán.
- Ngày mở, ngày đáo hạn, kỳ hạn và ngày giá trị.
- Có được rút một phần hay phải tất toán toàn bộ.
- Có được rút trước hạn không và lãi suất áp dụng khi rút trước hạn.
- Khoản tiền gửi có bị cầm cố, phong tỏa hoặc dùng bảo đảm khoản vay không.
- Sổ/chứng chỉ tiền gửi và yêu cầu xuất trình/xác thực.
- Chỉ định nhận gốc/lãi khi đáo hạn.
- Phí, thuế và cách tính lãi theo điều khoản.

Không tất toán hoặc giải phóng tài sản bảo đảm chỉ dựa trên yêu cầu của người không có quyền.

## 6. Kiểm tra chữ ký và quy tắc kết hợp người ký

### Chữ ký mẫu

Đối chiếu chữ ký trên chứng từ với mẫu đang có hiệu lực và quy tắc xác thực. Nếu chữ ký khác biệt, thiếu chữ ký hoặc hồ sơ chưa cập nhật, không tự bỏ qua vì nhân viên quen khách hàng.

### Quy tắc một người ký

Nếu hồ sơ quy định một người có quyền ký độc lập trong giới hạn nhất định, kiểm tra đúng người, đúng hạn mức và đúng loại giao dịch.

### Quy tắc hai người ký

Nếu hồ sơ yêu cầu hai trong ba người ký, phải có đủ hai chữ ký hợp lệ trên cùng chỉ thị/phiên bản chứng từ. Một chữ ký của người đại diện không thay thế chữ ký thứ hai nếu mandate yêu cầu kết hợp.

### Quy tắc theo giá trị

Ví dụ hồ sơ doanh nghiệp quy định:

| Giá trị giao dịch | Quy tắc ký |
|---|---|
| Đến 50 triệu đồng | Một người trong danh sách A/B/C ký độc lập |
| Trên 50 triệu đến 500 triệu đồng | Hai người bất kỳ trong A/B/C cùng ký |
| Trên 500 triệu đồng | Hai người ký và phê duyệt bổ sung theo ma trận doanh nghiệp |

Đây là ví dụ; phải dùng đúng mandate của khách hàng. Không chia nhỏ một khoản rút để né quy tắc hai chữ ký hoặc ngưỡng phê duyệt.

## 7. Case study: tài khoản tiền gửi của bà Hạnh

### Hồ sơ và chính sách giả định

Bà Hạnh là chủ tài khoản tiền gửi thanh toán tại ngân hàng. Hồ sơ tài khoản có các dữ kiện:

| Thuộc tính | Dữ kiện |
|---|---|
| Chủ tài khoản | Bà Nguyễn Thu Hạnh |
| Tài khoản | TK thanh toán VND |
| Số dư đầu ngày | 250.000.000 đồng |
| Phong tỏa/hold ban đầu | 0 đồng |
| Số dư khả dụng đầu ngày | 250.000.000 đồng |
| Người được ủy quyền | Ông Trần Văn Nam |
| Hiệu lực ủy quyền | Từ 01/01/2026 đến hết 31/12/2027 |
| Phạm vi | Rút tiền mặt từ tài khoản thanh toán được chỉ định |
| Giới hạn mỗi lần | Tối đa 100.000.000 đồng |
| Giới hạn tổng mỗi ngày | Tối đa 150.000.000 đồng |
| Quyền không bao gồm | Tất toán tiền gửi có kỳ hạn, đóng tài khoản, đổi thông tin, đổi người thụ hưởng, thay đổi ủy quyền |
| Chính sách nộp tiền bên thứ ba | Cho phép nộp tiền vào tài khoản đang hoạt động; nhận diện và ghi nhận người nộp theo quy định áp dụng |

Các yêu cầu dưới đây là ba giao dịch độc lập trong cùng ngày. Nhân viên phải xử lý theo đúng trạng thái sau mỗi giao dịch.

### Giao dịch 1: ông Nam rút 90 triệu đồng

Lúc 09:00, ông Nam xuất trình giấy tờ tùy thân và yêu cầu rút 90.000.000 đồng từ tài khoản của bà Hạnh.

**Kiểm tra quyền:**

- Danh tính ông Nam khớp giấy tờ và hồ sơ ủy quyền.
- Giấy ủy quyền còn hiệu lực trong ngày giao dịch.
- Tài khoản được nêu trong giấy ủy quyền khớp tài khoản yêu cầu rút.
- Phạm vi có quyền rút tiền mặt từ tài khoản thanh toán.
- Số tiền 90 triệu thấp hơn giới hạn 100 triệu mỗi lần.
- Chưa có giao dịch rút nào trong ngày; tổng sau giao dịch là 90 triệu, thấp hơn giới hạn 150 triệu/ngày.
- Tài khoản hoạt động, không có phong tỏa hoặc hold và đủ số dư khả dụng.

**Quyết định:** Chấp nhận nếu chữ ký/xác thực và các kiểm soát tiền mặt khác đều đạt.

**Biến động:**

| Chỉ tiêu | Trước giao dịch | Sau giao dịch |
|---|---:|---:|
| Số dư kế toán | 250.000.000 | 160.000.000 |
| Hold/phong tỏa | 0 | 0 |
| Số dư khả dụng | 250.000.000 | 160.000.000 |
| Tổng rút trong ngày theo ủy quyền | 0 | 90.000.000 |

Bút toán minh họa khi chi tiền mặt:

| Tài khoản mô tả | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 90.000.000 | |
| Tiền mặt tại quỹ | | 90.000.000 |

Lưu mã giao dịch, người thực hiện, giấy ủy quyền đã kiểm tra, kết quả xác thực và chứng từ chi tiền.

### Giao dịch 2: ông Khoa nộp 80 triệu đồng vào tài khoản bà Hạnh

Lúc 11:00, ông Phạm Minh Khoa đến quầy, xuất trình giấy tờ và yêu cầu nộp 80.000.000 đồng tiền mặt vào tài khoản bà Hạnh. Ông Khoa không có giấy ủy quyền của bà Hạnh.

**Kiểm tra vai trò:**

- Ông Khoa là người nộp tiền, không yêu cầu rút hoặc thay đổi tài khoản.
- Chính sách giả định cho phép nhận khoản nộp từ bên thứ ba vào tài khoản đang hoạt động.
- Tài khoản bà Hạnh đang hoạt động và được phép nhận Có.
- Nhân viên xác minh số tài khoản/tên người nhận theo quy trình, nhận diện người nộp và ghi nhận mục đích/nguồn tiền nếu yêu cầu.
- Tiền mặt được kiểm đếm và xác thực trước khi ghi Có.

**Quyết định:** Chấp nhận theo chính sách nộp tiền bên thứ ba. Không yêu cầu giấy ủy quyền rút tiền chỉ vì ông Khoa không phải chủ tài khoản.

**Giới hạn quyền:** Sau khi nộp tiền, ông Khoa không có quyền xem số dư, rút tiền, lấy sao kê, tất toán hoặc thay đổi chỉ định tiền gửi của bà Hạnh.

**Biến động:**

| Chỉ tiêu | Trước giao dịch | Sau giao dịch |
|---|---:|---:|
| Số dư kế toán | 160.000.000 | 240.000.000 |
| Hold/phong tỏa | 0 | 0 |
| Số dư khả dụng | 160.000.000 | 240.000.000 |
| Người nộp được ghi nhận | — | Ông Phạm Minh Khoa |

Bút toán minh họa:

| Tài khoản mô tả | Nợ | Có |
|---|---:|---:|
| Tiền mặt tại quỹ | 80.000.000 | |
| Tiền gửi khách hàng | | 80.000.000 |

### Giao dịch 3: ông Nam yêu cầu rút thêm 80 triệu đồng

Lúc 14:00, ông Nam tiếp tục yêu cầu rút 80.000.000 đồng từ cùng tài khoản.

**Kiểm tra số tiền và thẩm quyền:**

- 80 triệu thấp hơn giới hạn mỗi lần 100 triệu.
- Tổng rút trong ngày sẽ là 90 triệu + 80 triệu = 170 triệu.
- Giới hạn tổng mỗi ngày trong giấy ủy quyền là 150 triệu.
- Số dư khả dụng hiện tại là 240 triệu, đủ tiền về mặt số dư.

**Quyết định:** Từ chối giao dịch theo giấy ủy quyền vì vượt giới hạn tổng trong ngày 20 triệu đồng. Số dư đủ không khắc phục được việc thiếu thẩm quyền. Không chia yêu cầu 80 triệu thành nhiều phiếu rút để né giới hạn ngày.

Nếu bà Hạnh trực tiếp đến ngân hàng hoặc cấp một ủy quyền mới hợp lệ với giới hạn khác, ngân hàng phải xác minh lại văn bản và đánh giá giao dịch theo hồ sơ mới. Không tự nâng giới hạn của ông Nam tại quầy.

**Biến động:** Không ghi Nợ, không chi tiền và không tạo bút toán rút tiền. Số dư kế toán và số dư khả dụng vẫn là 240.000.000 đồng.

## 8. Case study: tài khoản doanh nghiệp yêu cầu hai chữ ký

### Hồ sơ vận hành

Công ty Bình Minh có tài khoản thanh toán VND. Hồ sơ mandate đã đăng ký tại ngân hàng quy định:

- Người ký được đăng ký: bà An, ông Bình và ông Cường.
- Giao dịch đến 50 triệu đồng: một người trong danh sách được ký độc lập.
- Giao dịch trên 50 triệu đến 500 triệu đồng: cần hai người bất kỳ trong danh sách cùng ký.
- Rút tiền mặt 80 triệu đồng phải có hai chữ ký hợp lệ.
- Người lập phiếu và người kiểm soát nội bộ của doanh nghiệp không tự động là người có quyền ký tại ngân hàng nếu không nằm trong hồ sơ được chấp nhận.

### Yêu cầu tại quầy

Ông Bình, chức danh Giám đốc tài chính, đến rút 80.000.000 đồng. Ông có tên trong danh sách người ký nhưng chỉ xuất trình một chữ ký.

### Kiểm tra

1. Danh tính ông Bình hợp lệ.
2. Ông Bình là người ký được đăng ký.
3. Giá trị 80 triệu thuộc dải cần hai người ký.
4. Chứng từ hiện chỉ có một chữ ký.
5. Không có phê duyệt/ủy quyền bổ sung đáp ứng điều kiện hai chữ ký.

**Quyết định:** Chưa đủ điều kiện thực hiện. Nếu quy trình cho phép bổ sung chữ ký, giữ hồ sơ ở trạng thái chờ; nếu khách hàng không bổ sung hoặc yêu cầu kết thúc, từ chối theo lý do thiếu chữ ký theo mandate. Không ghi Nợ tài khoản và không chi tiền.

Khi bà An cùng ký đúng chứng từ và cả hai chữ ký được xác thực, ngân hàng kiểm tra lại trạng thái tài khoản, số dư, hạn mức và các điều kiện khác trước khi chi. Chỉ một người ký bổ sung trên một giấy rời không gắn với đúng chỉ thị/phiên bản chứng từ không đủ căn cứ.

## 9. Case study: rút trước hạn tiền gửi có kỳ hạn

### Dữ kiện

Bà Hạnh có khoản tiền gửi có kỳ hạn 500.000.000 đồng, mở ngày 30/06/2026, kỳ hạn 12 tháng, ngày đáo hạn 30/06/2027. Hợp đồng quy định:

- Rút trước hạn thực hiện theo điều khoản sản phẩm và lãi suất không kỳ hạn áp dụng.
- Không cho phép rút một phần; khách hàng phải tất toán toàn bộ khoản tiền gửi.
- Khoản tiền gửi đang được dùng làm tài sản bảo đảm cho khoản vay, có trạng thái phong tỏa.
- Giấy ủy quyền cho ông Nam chỉ áp dụng với tài khoản thanh toán, không bao gồm tiền gửi có kỳ hạn, rút trước hạn hoặc giải chấp tài sản bảo đảm.

### Yêu cầu

Ông Nam xuất trình giấy ủy quyền nêu trên và yêu cầu rút 200 triệu đồng từ khoản tiền gửi có kỳ hạn.

### Quyết định

Không thực hiện vì có ba điều kiện chưa đáp ứng:

1. Giấy ủy quyền không bao gồm quyền thao tác khoản tiền gửi có kỳ hạn.
2. Sản phẩm không cho phép rút một phần; yêu cầu 200 triệu không phù hợp điều khoản.
3. Khoản tiền gửi đang bị phong tỏa làm tài sản bảo đảm; chưa có căn cứ giải chấp.

Không tự giải phóng phong tỏa, không tính lại lãi và không ghi giảm khoản tiền gửi. Hướng xử lý là yêu cầu chủ tài khoản thực hiện theo quy trình, kiểm tra điều kiện tất toán toàn bộ và có chấp thuận giải chấp từ đơn vị có thẩm quyền nếu khoản tiền gửi đang bảo đảm nghĩa vụ.

### Nếu chủ tài khoản trực tiếp yêu cầu

Việc bà Hạnh trực tiếp đến ngân hàng giải quyết được vấn đề quyền đại diện nhưng không tự làm mất các điều kiện sản phẩm và phong tỏa. Ngân hàng vẫn phải kiểm tra hợp đồng, quyền xử lý tài sản bảo đảm, số tiền tất toán, lãi được hưởng, khoản khấu trừ và thứ tự giải chấp.

## 10. Cách quyết định theo từng kết quả

| Kết quả rà soát | Nộp tiền | Rút tiền |
|---|---|---|
| Danh tính và điều kiện hợp lệ | Tiếp tục nhận/ghi Có | Tiếp tục kiểm tra quyền và số dư |
| Người nộp là bên thứ ba, chính sách cho phép | Có thể nhận và ghi nhận người nộp | Không có quyền rút chỉ vì đã nộp |
| Người yêu cầu rút không phải chủ và không có ủy quyền | Không áp dụng nếu chỉ nộp tiền | Từ chối/đề nghị chủ tài khoản hoặc đại diện hợp lệ |
| Ủy quyền hết hạn hoặc bị thu hồi | Không ảnh hưởng nếu chỉ nộp theo chính sách | Không chi tiền |
| Ủy quyền đúng nhưng vượt hạn mức | Không áp dụng cho khoản nộp thông thường | Từ chối phần vượt hoặc yêu cầu ủy quyền mới |
| Thiếu chữ ký đồng sở hữu/doanh nghiệp | Nhận tiền nếu chính sách cho phép và không có hạn chế | Chờ bổ sung chữ ký hoặc từ chối |
| Tài khoản bị hạn chế nhận Có | Không ghi Có; xử lý hoàn/ngoại lệ | Kiểm tra phạm vi hạn chế ghi Nợ |
| Tài khoản bị phong tỏa ghi Nợ | Có thể nhận Có nếu quyết định cho phép | Không chi phần bị phong tỏa |
| Số dư khả dụng không đủ | Không ảnh hưởng nếu khoản nộp hợp lệ | Không chi vượt số dư/hạn mức |
| Tiền gửi có kỳ hạn không cho rút một phần | Khoản nộp thêm chỉ khi sản phẩm cho phép | Không xử lý rút một phần; áp dụng điều khoản tất toán |
| Giao dịch có dấu hiệu giả mạo/chiếm quyền | Tạm giữ/tra soát theo chính sách | Tạm dừng, bảo vệ tài khoản và chuyển cấp |

## 11. Hồ sơ và bằng chứng phải lưu

### Với khoản nộp tiền

- Mã giao dịch nộp tiền và tài khoản đích.
- Danh tính người nộp và tư cách (chủ tài khoản/bên thứ ba/đại diện).
- Số tiền, đồng tiền, thời điểm và loại tiền mặt.
- Mục đích/nguồn tiền khi chính sách yêu cầu.
- Kết quả kiểm đếm, xác thực tiền và chứng từ nhận tiền.
- Kết quả kiểm tra tài khoản có được phép nhận Có.
- Bút toán ghi Có, mã journal và biên nhận.

### Với khoản rút tiền

- Mã giao dịch, tài khoản và số tiền yêu cầu.
- Danh tính người yêu cầu và vai trò.
- Hồ sơ chủ tài khoản/đại diện/ủy quyền đã kiểm tra.
- Phạm vi quyền, giới hạn, ngày hiệu lực và kết quả kiểm tra thu hồi.
- Chữ ký/mẫu chữ ký và quy tắc kết hợp người ký.
- Trạng thái tài khoản, phong tỏa, hold và số dư khả dụng.
- Điều khoản tiền gửi có kỳ hạn, nếu liên quan.
- Kết quả phê duyệt, người kiểm soát và người chi tiền.
- Chứng từ chi tiền, mã bút toán và xác nhận khách hàng.

### Với giao dịch bị từ chối hoặc chờ bổ sung

Lưu mã yêu cầu, lý do, dữ kiện thiếu, người xử lý, thời điểm, tài liệu cần bổ sung và thông báo đã gửi. Không ghi nhận giao dịch tài chính nếu chưa thực hiện. Nếu đã nhận tiền mặt nhưng không thể ghi Có, phải theo dõi tiền đang giữ và cách hoàn trả theo quy trình.

## 12. Tác động đến số dư và bút toán

### Nộp tiền mặt vào tài khoản thanh toán

Khi tiền mặt được nhận hợp lệ và ghi Có tài khoản:

| Tài khoản mô tả | Nợ | Có |
|---|---:|---:|
| Tiền mặt tại quỹ | Số tiền nhận | |
| Tiền gửi khách hàng | | Số tiền nhận |

Nếu tiền chưa được xác thực/kiểm đếm xong hoặc tài khoản chưa đủ điều kiện ghi Có, không đánh dấu hoàn tất. Trạng thái tiền đang giữ phải được quản lý riêng theo quy trình.

### Rút tiền mặt

Khi đã xác minh quyền, số dư và thực chi:

| Tài khoản mô tả | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | Số tiền chi | |
| Tiền mặt tại quỹ | | Số tiền chi |

Nếu giao dịch bị từ chối trước khi chi, không tạo bút toán rút tiền. Nếu đã ghi Nợ nhưng quầy/ATM không thực chi hoặc chỉ chi một phần, phải đối chiếu tiền thực tế, journal và xử lý hoàn/đảo phần không chi theo quy trình.

### Phong tỏa và hold

Phong tỏa/hold thường làm giảm số dư khả dụng nhưng không nhất thiết làm thay đổi số dư kế toán. Khi rút tiền thành công, khoản hold liên quan được tất toán theo quy tắc; không vừa trừ hold vừa ghi Nợ toàn bộ số tiền trong phép tính khả dụng.

### Tiền gửi có kỳ hạn

Khi tất toán trước hạn, số tiền thanh toán có thể gồm gốc và lãi được tính lại theo điều khoản, trừ thuế/phí hoặc nghĩa vụ hợp lệ. Nếu tiền gửi bị cầm cố, số tiền giải ngân cho khách hàng có thể bị giới hạn sau khi xử lý nghĩa vụ bảo đảm. Không dùng một công thức lãi chung thay cho điều khoản sản phẩm.

## 13. Các tình huống ngoại lệ

### Giấy ủy quyền không rõ phạm vi

Nếu giấy chỉ ghi “giải quyết công việc tại ngân hàng” mà không xác định rõ quyền rút tiền/tất toán, không tự diễn giải thành quyền rút toàn bộ. Yêu cầu văn bản phù hợp hoặc chuyển bộ phận pháp chế/kiểm soát theo quy trình.

### Giấy ủy quyền đã bị thu hồi

Nếu ngân hàng đã nhận và xác minh thông báo thu hồi hợp lệ, không tiếp tục chấp nhận giao dịch của người được ủy quyền, kể cả khi người đó xuất trình bản giấy cũ còn ngày hiệu lực. Kiểm tra thời điểm ngân hàng nhận thông báo và quy tắc hiệu lực.

### Chủ tài khoản mất năng lực hoặc qua đời

Khi nhận thông tin có căn cứ về sự kiện pháp lý ảnh hưởng quyền định đoạt, tạm dừng giao dịch liên quan theo quy trình và chuyển đơn vị phụ trách. Không tự quyết định người thân nào được rút tiền hoặc tự chuyển quyền sở hữu.

### Chữ ký khác mẫu

Tạm dừng giao dịch, xác minh lại theo kênh và quy trình được chấp nhận. Không yêu cầu nhân viên “xác nhận quen khách” để bỏ qua sai lệch chữ ký.

### Nộp tiền sai tài khoản

Nếu tiền đã được ghi Có nhầm, không tự sửa bằng cách chuyển tiền sang tài khoản khác chỉ theo yêu cầu miệng. Cần chứng từ, quyền phê duyệt và bút toán điều chỉnh/thu hồi có tham chiếu giao dịch gốc. Nếu phát hiện trước khi ghi Có, dừng xử lý và xác nhận lại tài khoản đích.

### Nộp tiền giả hoặc thiếu tiền

Thực hiện quy trình kiểm đếm/xác thực, lập biên bản và xử lý theo chính sách. Không ghi Có số tiền chưa được nhận hợp lệ. Nếu có tranh chấp về số tiền, lưu bằng chứng kiểm đếm và người chứng kiến.

### Giao dịch rút tiền bị timeout hoặc chưa rõ đã chi

Không tạo lệnh rút mới ngay. Tra cứu mã giao dịch gốc, trạng thái ghi Nợ, chứng từ quầy hoặc journal ATM, tiền thực tế đã giao và phản hồi hệ thống. Nếu đã chi, trả trạng thái gốc; nếu không chi và thất bại chắc chắn, hoàn/giải phóng theo quy trình.

### Người được ủy quyền yêu cầu chia nhỏ giao dịch

Nếu một yêu cầu rút vượt hạn mức hoặc cần hai chữ ký, không chia thành nhiều phiếu để né giới hạn. Nếu khách hàng thực sự có nhiều nhu cầu độc lập, từng chỉ thị vẫn phải tuân thủ giới hạn tổng/ngày và quy tắc chống chia nhỏ theo chính sách.

## 14. Tải cao và kiểm soát giao dịch đồng thời

Trong dịp trả lương, Tết hoặc cuối kỳ, nhiều người có thể cùng nộp/rút từ một tài khoản hoặc cùng sử dụng một quyền ủy quyền. Việc kiểm tra quyền phải được thực hiện trên trạng thái cập nhật và áp dụng nhất quán giữa quầy, kênh số và ATM.

### Hạn mức ủy quyền dùng chung

Nếu giấy ủy quyền quy định tối đa 150 triệu đồng/ngày, hai chi nhánh hoặc hai kênh không được cùng đọc mức đã sử dụng 90 triệu rồi mỗi nơi chấp nhận thêm 80 triệu. Tổng 170 triệu sẽ vượt quyền. Trước khi chấp nhận, phải tính cả giao dịch đã hoàn tất và khoản đã được giữ/đang chờ theo chính sách.

### Hai yêu cầu rút độc lập

Hai lệnh rút riêng của chủ tài khoản hoặc người đại diện hợp lệ cần hai mã chỉ thị và được kiểm tra riêng. Nếu cả hai cùng đủ quyền và số dư, có thể thực hiện cả hai; nếu tổng vượt hạn mức/ngày hoặc số dư, áp dụng quy tắc thứ tự và từ chối/chờ phù hợp.

### Retry cùng một yêu cầu

Nếu khách hàng hoặc người được ủy quyền gửi lại yêu cầu do timeout, tra cứu mã giao dịch gốc và idempotency key. Không tạo thêm hold, không ghi Nợ lần hai và không chi tiền lần hai. Message ID mới không biến retry thành yêu cầu độc lập.

### Giao dịch unknown

Nếu hệ thống đã ghi Nợ nhưng quầy chưa nhận được phản hồi hoặc chưa xác định đã chi tiền mặt hay chưa, giữ trạng thái unknown. Đối chiếu mã giao dịch, journal quầy/ATM, số tiền thực chi và trạng thái tài khoản. Không giải phóng hold hoặc ghi Có lại chỉ vì hết thời gian chờ.

### Mục tiêu thời gian

Theo dõi riêng độ trễ p95/p99 cho xác minh quyền, kiểm tra hạn mức, ghi sổ và trả kết quả. Tải cao không được làm nhân viên bỏ bước kiểm tra giấy ủy quyền, chữ ký kép hoặc số dư khả dụng. Giao dịch chờ phải có người phụ trách và thời hạn xử lý.

## 15. Câu hỏi tự kiểm tra từ tình huống

1. Ông Khoa không có giấy ủy quyền nhưng muốn nộp 80 triệu vào tài khoản bà Hạnh. Có thể nhận tiền không? Cần kiểm tra điều kiện nào?
2. Sau khi nộp tiền, ông Khoa có được yêu cầu nhân viên cho biết số dư hoặc rút một phần tiền không? Vì sao?
3. Ông Nam đã rút 90 triệu trong ngày và được ủy quyền tối đa 150 triệu/ngày. Ông yêu cầu rút thêm 80 triệu. Số dư tài khoản đủ thì có được chi không?
4. Công ty Bình Minh yêu cầu rút 80 triệu nhưng chỉ có một người ký. Vì sao chức danh Giám đốc tài chính không đủ để thay thế chữ ký thứ hai?
5. Ông Nam được ủy quyền rút từ tài khoản thanh toán nhưng yêu cầu rút 200 triệu từ tiền gửi có kỳ hạn đang cầm cố. Những điều kiện nào chưa đáp ứng?
6. Nếu giao dịch rút tiền timeout sau khi đã ghi Nợ, nhân viên cần tra cứu những dữ liệu nào trước khi gửi lại?
7. Nếu cùng một giấy ủy quyền được sử dụng tại hai chi nhánh gần như đồng thời, ngân hàng phải kiểm soát hạn mức ngày ra sao?

### Gợi ý đối chiếu câu trả lời

1. Có thể nhận nếu chính sách cho phép nộp bên thứ ba, tài khoản được phép nhận Có, người nộp được nhận diện theo yêu cầu và tiền mặt được kiểm đếm/xác thực. Không cần suy diễn ông Khoa phải có quyền rút tiền.
2. Không. Vai trò người nộp chỉ gắn với việc giao tiền và nhận biên nhận; không tạo quyền xem thông tin hoặc vận hành tài khoản của bà Hạnh.
3. Không. Tổng rút 170 triệu vượt giới hạn ngày 150 triệu dù số dư khả dụng là 240 triệu và khoản rút riêng 80 triệu không vượt giới hạn mỗi lần.
4. Vì mandate đã đăng ký quy định hai chữ ký cho giao dịch trên 50 triệu. Chức danh nội bộ không thay thế quy tắc ký mà công ty đã đăng ký tại ngân hàng.
5. Phạm vi ủy quyền không bao gồm tiền gửi có kỳ hạn/rút trước hạn; sản phẩm không cho rút một phần; khoản tiền gửi đang bị phong tỏa làm tài sản bảo đảm và chưa có giải chấp.
6. Tra cứu mã giao dịch gốc, trạng thái ghi Nợ, chứng từ chi tiền, journal quầy/ATM, số tiền thực chi, trạng thái hold và phản hồi hệ thống. Không gửi lại thành giao dịch mới khi kết quả gốc chưa rõ.
7. Hạn mức phải được kiểm tra trên trạng thái dùng chung giữa các chi nhánh/kênh. Giao dịch đã hoàn tất và khoản đang chờ/được giữ theo chính sách phải được tính vào mức đã sử dụng để không cùng tiêu thụ một hạn mức cũ.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| DP-01 | Chủ tài khoản trực tiếp nộp tiền | Xác minh danh tính, tài khoản đích và điều kiện nhận tiền |
| DP-02 | Bên thứ ba nộp tiền vào tài khoản người khác | Xử lý theo chính sách; ghi nhận người nộp khi cần |
| DP-03 | Người nộp tiền không có giấy ủy quyền | Không tự động từ chối nếu chỉ nộp và chính sách cho phép |
| DP-04 | Người nộp tiền yêu cầu tra cứu số dư | Không tiết lộ thông tin nếu không có quyền |
| DP-05 | Người nộp tiền yêu cầu rút lại tiền đã ghi Có | Xác minh quyền và xử lý theo quy trình; không hoàn theo yêu cầu miệng |
| DP-06 | Tài khoản đích bị hạn chế nhận Có | Không ghi Có trái phạm vi hạn chế |
| DP-07 | Tài khoản đích đóng hoặc sai định danh | Dừng ghi Có và xử lý tiền theo quy trình |
| DP-08 | Nộp tiền vào tiền gửi có kỳ hạn | Kiểm tra sản phẩm có cho phép nộp thêm và điều kiện hợp đồng |
| DP-09 | Nộp tiền trả khoản vay | Phân bổ vào phí/lãi/gốc theo hợp đồng và chính sách |
| DP-10 | Tiền mặt chưa kiểm đếm/xác thực | Không ghi nhận hoàn tất trước khi đủ căn cứ |
| DP-11 | Người yêu cầu rút là chủ tài khoản | Xác minh danh tính, chữ ký/xác thực và điều kiện tài khoản |
| DP-12 | Người yêu cầu rút là người được ủy quyền | Kiểm tra văn bản, hiệu lực, phạm vi và giới hạn |
| DP-13 | Giấy ủy quyền hết hạn | Không thực hiện rút tiền |
| DP-14 | Giấy ủy quyền đã bị thu hồi hợp lệ | Không tiếp tục chấp nhận quyền cũ |
| DP-15 | Giấy ủy quyền chỉ cho phép rút tài khoản thanh toán | Không dùng để tất toán tiền gửi có kỳ hạn |
| DP-16 | Số tiền vượt giới hạn mỗi lần | Từ chối phần vượt hoặc yêu cầu ủy quyền mới hợp lệ |
| DP-17 | Tổng rút trong ngày vượt giới hạn | Từ chối/chờ theo chính sách; tính cả giao dịch đã sử dụng |
| DP-18 | Hai chi nhánh xử lý cùng quyền ủy quyền | Hạn mức ngày được kiểm soát dùng chung |
| DP-19 | Tài khoản doanh nghiệp yêu cầu hai chữ ký | Chỉ thực hiện khi đủ chữ ký hợp lệ theo mandate |
| DP-20 | Chữ ký không thuộc danh sách đăng ký | Dừng giao dịch và xác minh |
| DP-21 | Tài khoản đồng sở hữu cần đồng thuận | Có đủ chữ ký/ủy quyền theo hình thức vận hành |
| DP-22 | Người đại diện pháp luật thay đổi | Kiểm tra hồ sơ cập nhật có hiệu lực trước giao dịch |
| DP-23 | Người chưa thành niên/người cần đại diện | Kiểm tra tư cách đại diện và giới hạn áp dụng |
| DP-24 | Tài khoản bị hạn chế ghi Nợ | Không chi tiền trái quyết định |
| DP-25 | Tài khoản bị phong tỏa một phần | Chỉ loại trừ phần bị phong tỏa theo phạm vi |
| DP-26 | Số dư kế toán lớn hơn số dư khả dụng | Chỉ xét chi theo số dư khả dụng và hạn mức hợp lệ |
| DP-27 | Tiền gửi có kỳ hạn không cho rút một phần | Không thực hiện rút một phần |
| DP-28 | Tiền gửi bị cầm cố | Không giải tỏa/rút nếu chưa có căn cứ giải chấp |
| DP-29 | Rút trước hạn | Tính lãi/phí theo điều khoản và ngày giá trị |
| DP-30 | Người được ủy quyền yêu cầu chia nhỏ để né hạn mức | Không cho phép né giới hạn hoặc quy tắc ký |
| DP-31 | Rút tiền được chấp nhận | Ghi Nợ tài khoản và Có tiền mặt đúng số tiền thực chi |
| DP-32 | Rút tiền bị từ chối trước khi chi | Không tạo bút toán ghi Nợ/chi tiền |
| DP-33 | Nộp tiền được chấp nhận | Ghi Nợ tiền mặt và Có tiền gửi đúng số tiền nhận |
| DP-34 | Nộp tiền bị từ chối trước khi ghi Có | Không tạo bút toán ghi Có |
| DP-35 | Giao dịch đã ghi Nợ nhưng không thực chi | Đối chiếu chứng từ/journal và xử lý hoàn/đảo đúng phần |
| DP-36 | Giao dịch retry sau timeout | Tra cứu mã gốc; không ghi Nợ hoặc chi tiền lần hai |
| DP-37 | Hai chỉ thị rút độc lập | Có hai mã chỉ thị và kiểm tra quyền/số dư riêng |
| DP-38 | Giao dịch rút unknown | Giữ trạng thái và tra soát trước khi thực hiện lại |
| DP-39 | Hồ sơ bị mâu thuẫn hoặc không xác minh được | Tạm dừng và chuyển cấp; không tự suy đoán quyền |
| DP-40 | Đóng giao dịch | Lưu bằng chứng danh tính, quyền, trạng thái tiền, bút toán và người thực hiện |

Một ca nghiệm thu cần có hồ sơ tài khoản, người yêu cầu, vai trò, văn bản ủy quyền/mandate, số tiền, hạn mức đã sử dụng, số dư khả dụng, trạng thái phong tỏa, điều khoản sản phẩm, chứng từ nhận/chi tiền và bút toán. Với retry, chứng minh một yêu cầu gốc chỉ tạo một lần ghi sổ và một lần giao/nhận tiền. Với hai yêu cầu độc lập, chứng minh có hai chỉ thị riêng và biến động tiền tương ứng.

## 17. Những lỗi cần tránh

- Đồng nhất người nộp tiền với người có quyền vận hành tài khoản.
- Yêu cầu giấy ủy quyền rút tiền cho mọi khoản nộp bên thứ ba dù chính sách cho phép nhận.
- Cho người nộp tiền biết số dư hoặc thông tin riêng của chủ tài khoản.
- Coi giấy tờ tùy thân hợp lệ là bằng chứng đủ quyền rút.
- Chấp nhận giấy ủy quyền hết hạn, bị thu hồi hoặc không rõ phạm vi.
- Mở rộng quyền rút tài khoản thanh toán thành quyền tất toán tiền gửi có kỳ hạn.
- Bỏ qua giới hạn mỗi lần hoặc tổng hạn mức ngày của người được ủy quyền.
- Chia nhỏ giao dịch để né giới hạn hoặc quy tắc hai chữ ký.
- Chỉ dựa vào chức danh doanh nghiệp mà không kiểm tra mandate.
- Bỏ qua phong tỏa, hold và số dư khả dụng.
- Tất toán tiền gửi đang cầm cố khi chưa có giải chấp.
- Ghi Có tiền gửi trước khi nhận và xác thực tiền mặt hợp lệ.
- Ghi Nợ rút tiền khi chưa thực chi hoặc thực chi thiếu.
- Retry làm ghi Nợ hoặc chi tiền lần hai.
- Gộp hai yêu cầu hợp lệ chỉ vì cùng số tiền/tài khoản.
- Không lưu người nộp, người rút, người phê duyệt và bằng chứng.

Quyền nộp tiền và quyền rút tiền phải được đánh giá theo hai luồng nghiệp vụ riêng. Nộp tiền bên thứ ba có thể được chấp nhận theo chính sách mà không cấp quyền vận hành tài khoản; rút tiền chỉ được thực hiện khi chủ tài khoản hoặc người đại diện/được ủy quyền đáp ứng đúng phạm vi, hiệu lực, chữ ký và hạn mức. Sau khi quyền hợp lệ, ngân hàng vẫn phải kiểm tra trạng thái tài khoản, số dư khả dụng, phong tỏa và điều khoản tiền gửi trước khi ghi sổ hoặc chi tiền.
