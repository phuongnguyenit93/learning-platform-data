# Ngăn thu hai lần khi người nhận thanh toán lại sau lỗi kết nối

> **Trọng tâm bài học:** Xác định quyền thu trên cùng nghĩa vụ COD khi phản hồi thanh toán bị mất, đến muộn hoặc được gửi lặp. **Nguyên tắc cốt lõi:** Chưa xác định kết quả không đồng nghĩa thất bại; phải xác minh khoản cũ trước khi mở thu khác, đồng thời ghi nhận trung thực mọi khoản tiền thực nhận và trách nhiệm bàn giao.

## Mục tiêu học tập

- Phân biệt nghĩa vụ COD, ý định thu và lần thử thanh toán với đơn hàng, kiện hàng, vận đơn và lần giao.
- Thiết kế quy tắc chặn thu lại hoặc đổi phương thức khi một khoản điện tử chưa rõ kết quả.
- Xác định tác động của quét trùng, thông báo lặp và cập nhật sai thứ tự lên trạng thái nghĩa vụ và sổ tiền.
- Tính số tiền được phân bổ, tiền thu vượt và tiền mặt phải bàn giao từ bằng chứng giao nhận và thanh toán.
- Viết tiêu chí nghiệm thu cho giao một phần, chuyển nhân viên và xác nhận thành công đến muộn mà không tạo khoản thu mới.

Một giao dịch thu hộ không trở thành thất bại chỉ vì điện thoại của nhân viên giao hàng hết chờ phản hồi. Tiền có thể đã được trừ, đơn vị thanh toán có thể đã xác nhận thành công, nhưng ứng dụng giao nhận chưa nhận được kết quả. Nếu ứng dụng cho phép bấm thu lại hoặc đổi sang thu tiền mặt ngay, người nhận có thể trả hai lần cho cùng nghĩa vụ COD.

Trong nghiệp vụ logistics, mục tiêu không chỉ là khóa một nút thanh toán. Cần giữ đúng số phải thu qua từng lần giao, bảo toàn bằng chứng tiền đã thu, ngăn các kênh khác cùng thu, và xử lý được kết quả đến muộn mà không làm sai bảng kê nộp tiền hay khoản phải trả cho bên gửi.

Bài này phân tích các quy tắc nghiệp vụ và tiêu chí nghiệm thu cho tình huống đó. Các mã, số tiền và sự kiện bên dưới là ví dụ giả định phục vụ học tập, không phải quy định của một nhà vận chuyển hay nhà cung cấp thanh toán cụ thể.

## 1. Xác định đúng khoản thu trước khi xét thao tác thu lại

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không phải một đối tượng

| Đối tượng | Ý nghĩa trong bài toán | Sai lầm dễ dẫn đến thu hai lần |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán của người mua với bên bán | Mặc định mỗi đơn chỉ có đúng một vận đơn hoặc một khoản thanh toán |
| Kiện hàng | Đơn vị vật lý được đóng gói và bàn giao | Quét hai kiện rồi tự sinh hai khoản COD giống nhau |
| Vận đơn | Hồ sơ vận chuyển, tham chiếu hàng hóa và điều kiện thu hộ | Coi mọi lần quét cùng vận đơn là một yêu cầu thu mới |
| Lần giao | Một lần nhân viên thực hiện giao tại một thời điểm, có kết quả và bằng chứng riêng | Đổi lần giao hoặc đổi nhân viên rồi cho thu lại khoản đang chờ xác minh |
| Nghĩa vụ COD | Khoản phải thu hợp lệ, có số tiền, phiên bản và phần hàng liên quan | Không nhận ra hai lần thử thanh toán đang cùng nhắm vào một khoản nợ |
| Lần thử thanh toán | Một lần gửi yêu cầu xử lý một khoản thanh toán | Cho rằng mỗi lần thử thành công đều được trừ tiếp vào cùng khoản phải thu |

Một vận đơn có thể gồm nhiều kiện và nhiều lần giao. Một đơn hàng cũng có thể được tách thành các vận đơn. Vì vậy, không được suy ra số khoản thu từ số kiện, số mã quét hoặc số lần giao.

Ví dụ: đơn `DH-410` được giao bằng vận đơn `VD-410`, gồm kiện `K-410-A` và `K-410-B`, có COD 900.000 đồng. Nếu thỏa thuận yêu cầu giao đủ cả hai kiện mới thu, quét từng kiện không tạo ra hai khoản thu 900.000 đồng. Nếu cho phép giao một phần, số COD cho phần giao phải có phân bổ được duyệt, không tự chia đôi theo số kiện.

### 1.2. Cần phân biệt ba loại “đã xong”

- **Hàng đã giao:** có kết quả giao và bằng chứng giao hàng phù hợp với quy trình.
- **Người nhận đã thanh toán:** có bằng chứng thu tiền đủ điều kiện được công nhận theo từng phương thức.
- **Nhân viên hoặc đối tác đã bàn giao tiền:** tiền đã được nộp, chuyển hoặc đối soát vào đúng đầu mối quản lý.

Ba mốc này không nhất thiết xảy ra cùng lúc. Nhân viên đã thu tiền mặt nhưng chưa nộp về kho không làm phát sinh quyền thu lại từ người nhận. Ngược lại, ảnh giao hàng không tự chứng minh đã nhận tiền. Việc cập nhật “giao thành công” không được tự tạo thêm một giao dịch COD nếu khoản thu đã được ghi nhận trước đó.

## 2. Hiểu lỗi kết nối dưới góc nhìn của dòng tiền

### 2.1. Cùng một màn hình lỗi có thể che giấu nhiều kết quả

Giả sử nhân viên gửi yêu cầu thanh toán 900.000 đồng. Ứng dụng hiển thị “Không nhận được phản hồi”. Có thể xảy ra một trong các tình huống:

| Điều thực sự xảy ra | Điều ứng dụng biết lúc đó | Cách xử lý nghiệp vụ |
|---|---|---|
| Yêu cầu chưa tới hệ thống xử lý | Chưa có kết quả đáng tin cậy | Tra cứu hoặc gửi lại đúng yêu cầu cũ theo cơ chế chống lặp đã thỏa thuận |
| Yêu cầu đã được tiếp nhận, đang xử lý | Không nhận được xác nhận cuối | Giữ trạng thái chưa xác định; không mở khoản thu khác |
| Tiền đã được xử lý thành công, phản hồi bị mất | Vẫn thấy đang chờ hoặc lỗi mạng | Thu hồi kết quả qua kênh xác minh; không yêu cầu khách trả tiếp |
| Yêu cầu đã thất bại dứt điểm, chưa phát sinh tiền thu | Chưa đồng bộ được kết quả thất bại | Chỉ mở lần thử mới sau khi có căn cứ kết thúc lần cũ |
| Kết quả tới nhưng cập nhật sổ COD bị gián đoạn | Kênh thanh toán báo thành công, sổ nội bộ chưa đổi | Bổ sung đúng một lần ghi sổ, không tạo thanh toán mới |

Thông điệp “hết thời gian chờ” chỉ nói về việc nhận phản hồi. Nó không đủ để kết luận dòng tiền thất bại. Thời hạn tự đóng màn hình, thời gian giữ phiên hoặc ca làm việc kết thúc cũng không phải căn cứ xóa một giao dịch chưa rõ kết quả.

### 2.2. Các nguồn bằng chứng trả lời những câu hỏi khác nhau

- Nhật ký quét mã xác định kiện nào, ai đang cầm hàng, quét tại khâu nào và lần giao nào. Quét lặp không phải bằng chứng khách trả thêm tiền.
- Bằng chứng giao hàng xác định phần hàng thực giao và người nhận theo quy trình được duyệt. Nó hỗ trợ xác định COD hợp lệ cho phần giao, không thay thế bằng chứng thanh toán.
- Mã giao dịch và kết quả có kiểm chứng từ kênh thanh toán xác định giao dịch nào đã được xử lý. Thông báo phải được liên kết đúng khoản thu, số tiền và đơn vị tiền tệ.
- Biên nhận tiền mặt, xác nhận người nhận và nhật ký thu tiền xác định ai đã nhận tiền mặt, nhận bao nhiêu, khi nào. Mất mạng không làm hành vi trao tiền vật lý biến mất.
- Bảng kê COD và bằng chứng nộp tiền xác định trách nhiệm bàn giao tiền giữa nhân viên, điểm giao nhận, đối tác và bộ phận đối soát.

Ảnh chụp màn hình “đã chuyển” do người nhận cung cấp là thông tin để tra soát, không tự động là kết quả đối soát cuối cùng. Khi chưa xác minh xong, quy trình phải bảo vệ người nhận khỏi yêu cầu trả lại, đồng thời không tự ghi một khoản thu thành công thiếu căn cứ.

## 3. Những quy tắc phải giữ trong mọi kịch bản

### 3.1. Một khoản phải thu không được bị mở đồng thời ở nhiều nơi

Với một phần COD cụ thể, tại một thời điểm chỉ được có một ý định thu đang hoạt động. Ý định thu là việc thực hiện một khoản tiền xác định cho cùng nghĩa vụ kinh tế, dù yêu cầu đó được gửi lại nhiều lần do mạng chập chờn.

Quy tắc này phải có hiệu lực trên mọi nơi có thể thu: thiết bị nhân viên, ứng dụng của người nhận, quầy giao nhận hoặc đường dẫn thanh toán do hệ thống cấp. Khóa nút trên một điện thoại không ngăn được điện thoại thứ hai thu tiếp.

Nếu lần thử cũ đang ở trạng thái chưa xác định, không được giải phóng quyền thu chỉ vì:

- nhân viên đăng xuất rồi đăng nhập;
- vận đơn được bàn giao cho nhân viên khác;
- hệ thống tạo lần giao mới;
- đường dẫn thanh toán hết thời gian hiển thị;
- khách muốn đổi từ thanh toán điện tử sang tiền mặt;
- ứng dụng không nhận được phản hồi sau một số lần kiểm tra.

### 3.2. Gửi lại thao tác cũ không phải phát sinh khoản thu mới

Cần có một mã ổn định cho ý định thu, chẳng hạn `YT-410-01`. Khi gửi lại đúng thao tác do lỗi kết nối, hệ thống giữ mã đó và giữ nguyên nội dung tiền tệ đã được chấp thuận. Đây là tính chống xử lý lặp: cùng một yêu cầu nghiệp vụ được phát lại chỉ có một tác dụng thu tiền và ghi sổ.

Không tạo mã mới theo mỗi lần bấm, mỗi lần tải trang hay mỗi lần quét. Ngược lại, cũng không dùng mã cũ để thu một số tiền khác. Khi tham số thay đổi, hệ thống phải phát hiện xung đột thay vì xem đó là bản sao hợp lệ.

Nếu kênh thanh toán không hỗ trợ chống lặp hoặc đã hết thời hạn bảo đảm của khóa chống lặp, không mặc định rằng gửi lại sẽ an toàn. Chuyển sang tra cứu hoặc tra soát; chỉ mở yêu cầu mới khi chắc chắn lần trước không thể tiếp tục thu tiền theo quy tắc đã thống nhất với kênh đó.

### 3.3. Ghi nhận một giao dịch thật đúng một lần, nhưng không che giấu tiền thu thừa

Hai thông báo có cùng mã giao dịch của cùng một nhà cung cấp thường là hai lần báo về một giao dịch, không phải hai khoản tiền. Chúng được lưu vết tiếp nhận nhưng chỉ làm phát sinh một bút toán thu.

Hai mã giao dịch khác nhau cùng thành công có thể là hai khoản tiền thật. Không được bỏ khoản thứ hai chỉ vì hệ thống muốn bảo đảm “mỗi COD có một giao dịch”. Phải ghi nhận sự thật dòng tiền và tách phần thu vượt thành khoản chờ xử lý hoặc nghĩa vụ hoàn trả phù hợp.

Quy tắc kiểm soát cần tách rõ:

- Số tiền phân bổ để thanh toán một nghĩa vụ COD không vượt quá số phải thu hợp lệ của nghĩa vụ đó.
- Mọi khoản tiền thực nhận đều phải truy vết được, kể cả khoản trùng, sai tham chiếu hoặc vượt nghĩa vụ.
- Phần vượt không tự động được coi là doanh thu, tiền khách còn nợ hoặc khoản được trả cho bên gửi.
- Hoàn tiền là một nghiệp vụ riêng có phê duyệt và bằng chứng, không phải xóa giao dịch thu ban đầu.

### 3.4. Không được làm mới khoản nợ bằng một sự kiện cũ

Một sự kiện “bắt đầu thu” được đồng bộ muộn không được đổi khoản đã thanh toán thành “chưa thu”. Một sự kiện “thất bại” của lần thử cũ không được ghi đè thành công đã được xác minh của cùng giao dịch. Nếu hai nguồn đưa kết quả mâu thuẫn, cần đánh dấu đối soát, giữ lịch sử và chặn thu lại cho đến khi xác định đúng tình trạng.

Thứ tự nhận sự kiện không phải thứ tự phát sinh nghiệp vụ. Thời gian trên thiết bị cũng có thể lệch. Quyết định chuyển trạng thái phải dựa vào đối tượng, phiên bản nghĩa vụ, lần thử liên quan và bằng chứng đủ điều kiện, không chỉ chọn bản ghi có thời gian mới nhất.

## 4. Mô hình trạng thái và dữ liệu để vận hành kiểm soát được

### 4.1. Tách trạng thái nghĩa vụ COD khỏi trạng thái lần thử

Có thể mô tả trạng thái nghĩa vụ COD như sau:

| Trạng thái nghĩa vụ | Ý nghĩa | Có được khởi tạo lần thu khác không? |
|---|---|---|
| Chưa mở thu | Chưa đủ điều kiện hoặc chưa tới khâu thu | Không, trừ khi chuyển sang đủ điều kiện theo quy trình |
| Sẵn sàng thu | Số phải thu đã xác định, chưa có ý định thu đang hoạt động | Có, với quyền và điều kiện phù hợp |
| Đang thu | Đã có ý định thu được nhận xử lý | Không |
| Chờ xác minh | Chưa xác định kết quả hoặc có bằng chứng mâu thuẫn | Không |
| Đã thanh toán | Nghĩa vụ đã được đáp ứng đủ bằng khoản thu hợp lệ | Không |
| Thu một phần | Đã thanh toán một phần được phép; còn số dư hợp lệ | Chỉ với phần dư đã xác định, không có lần thử chưa rõ kết quả chồng lên phần đó |
| Đã điều chỉnh hoặc hủy | Nghĩa vụ thay đổi theo phê duyệt có lưu vết | Không tự động; phải xét phiên bản mới và mọi tiền đã nhận |

Một lần thử thanh toán có thể ở các trạng thái: khởi tạo, đang xử lý, chưa xác định, thành công đã xác minh, thất bại dứt điểm hoặc hủy có xác nhận. “Người dùng đóng ứng dụng” không tương đương “hủy có xác nhận”. Nếu yêu cầu hủy chưa được xác nhận hoặc vẫn có khả năng phát sinh thành công muộn, khoản thu tiếp tục bị giữ để xác minh.

Chỉ dùng “thất bại dứt điểm” khi kênh xử lý có căn cứ bảo đảm không còn thu được từ lần thử đó theo thỏa thuận nghiệp vụ. Một kết quả tra cứu “chưa tìm thấy” trong giai đoạn đồng bộ chưa hoàn tất có thể chưa đủ điều kiện này.

```mermaid
flowchart TD
    A["Đối chiếu phần hàng và nghĩa vụ COD"] --> B{"Đủ điều kiện giao và còn quyền thu?"}
    B -->|Không| C["Hiển thị trạng thái hiện tại; không mở thu"]
    B -->|Có| D["Nhận quyền thu; lưu ý định và lần thử"]
    D --> E["Gửi yêu cầu theo tham chiếu đã lưu"]
    E --> F{"Có kết quả đủ căn cứ?"}
    F -->|Chưa có hoặc mâu thuẫn| G["Chờ xác minh; chặn thu lại trên mọi kênh"]
    G --> H["Tra cứu giao dịch cũ hoặc chuyển đầu mối tra soát"]
    H --> F
    F -->|Thành công đã xác minh| I["Ghi nhận giao dịch nguồn đúng một lần"]
    I --> J["Phân bổ trong giới hạn nghĩa vụ; tách tiền vượt nếu có"]
    J --> K["Cập nhật xác nhận và bảng kê theo bên giữ tiền"]
    F -->|Thất bại dứt điểm| L["Đóng lần thử cũ và lưu căn cứ"]
    L --> A
```

Sơ đồ mô tả quyền thu cho một nghĩa vụ hoặc phần dư đã xác định, không dùng chung để tự bù trừ giữa hai phần COD độc lập. Nhánh chờ xác minh không có đường tắt sang thu tiền mặt; khi mở lại sau thất bại dứt điểm vẫn phải kiểm tra điều kiện giao, phiên bản nghĩa vụ và quyền thu hiện tại.

### 4.2. Các trường nghiệp vụ tối thiểu

| Nhóm | Dữ liệu cần có | Tác dụng kiểm soát |
|---|---|---|
| Phải thu | Mã nghĩa vụ COD, vận đơn liên quan, phiên bản, tiền tệ, số phải thu đã duyệt | Xác định đang thanh toán khoản nào, theo thỏa thuận nào |
| Phân bổ hàng | Kiện hoặc phần hàng liên quan, số COD phân bổ, căn cứ duyệt giao một phần | Không thu lại tiền của phần hàng đã giao và thanh toán |
| Ý định thu | Mã ý định, số tiền, phương thức, phiên bản nghĩa vụ, trạng thái, phạm vi quyền thu | Chặn hai nơi cùng mở thu một phần tiền |
| Lần thử | Mã lần thử, mã chống lặp, tham chiếu ngoài, kết quả, thời điểm phát sinh và tiếp nhận | Phân biệt gửi lại với một lần thử mới thực sự |
| Giao nhận | Mã lần giao, kiện quét, nhân viên, bằng chứng giao, kết quả bàn giao | Liên kết dòng hàng với điều kiện phát sinh thu |
| Ghi nhận tiền | Mã giao dịch nguồn, số tiền, loại thu, số phân bổ, số chưa phân bổ, liên kết điều chỉnh | Không ghi sổ lặp và không bỏ sót tiền thu vượt |
| Đối soát | Trạng thái xác minh, người phụ trách, nguồn chứng cứ, kết luận, liên kết bảng kê | Giao trách nhiệm rõ ràng khi kết nối không giải quyết được sự cố |

Mã lần giao là thông tin truy vết, không nên là căn cứ duy nhất tạo tính duy nhất cho khoản thu. Nếu lần giao thứ hai tiếp nối khoản còn treo của lần thứ nhất, cả hai vẫn phải nhìn thấy cùng nghĩa vụ và trạng thái tiền.

Dữ liệu thanh toán lưu trong nghiệp vụ giao nhận chỉ nên gồm tham chiếu và thông tin cần thiết cho tra soát. Không đưa thông tin xác thực thanh toán nhạy cảm vào ảnh giao hàng, ghi chú vận đơn hoặc bảng kê COD.

### 4.3. Ví dụ bản ghi sự kiện

```text
Mã sự kiện: SK-410-009
Loại sự kiện: Xác nhận thanh toán
Mã nghĩa vụ COD: COD-410
Phiên bản nghĩa vụ: 1
Mã ý định thu: YT-410-01
Mã lần thử: LT-410-01
Kênh thanh toán: Kenh-A
Mã giao dịch nguồn: GD-A-681
Số tiền: 900000
Tiền tệ: VND
Kết quả nguồn: Thành công đã xác minh
Tham chiếu bằng chứng: BC-410-009
```

Nếu nhận lại sự kiện với mã khác nhưng cùng `Kenh-A/GD-A-681`, việc kiểm soát không được chỉ dựa vào mã sự kiện. Phải nhận ra cùng một giao dịch nguồn. Nếu cùng mã giao dịch nguồn nhưng số tiền hoặc nghĩa vụ khác nhau, đó là xung đột cần xác minh, không phải bản sao có thể bỏ qua vô điều kiện.

## 5. Luồng xử lý khi người nhận muốn thanh toán lại

### 5.1. Luồng bình thường và nhánh mất phản hồi

1. Nhân viên xác nhận đúng vận đơn, phần hàng đủ điều kiện giao và số COD phải thu đang có hiệu lực.
2. Hệ thống kiểm tra khoản đã thanh toán, khoản đang thu, khoản chờ xác minh và quyền thu của người thao tác. Việc nhận quyền thu phải được quyết định nhất quán tại đầu mối quản lý nghĩa vụ, không chỉ ở giao diện.
3. Nếu đủ điều kiện, hệ thống ghi nhận ý định thu và lần thử trước khi gửi yêu cầu ra kênh thanh toán. Mã tham chiếu phải được giữ để tra cứu khi phản hồi mất.
4. Nếu có kết quả thành công đủ điều kiện, hệ thống ghi nhận giao dịch một lần, phân bổ vào nghĩa vụ và phát hành xác nhận tương ứng. Cập nhật giao hàng vẫn tuân theo điều kiện và bằng chứng giao riêng.
5. Nếu không nhận được kết quả, chuyển sang “Chờ xác minh”. Màn hình nêu rõ chưa xác định kết quả, không hiển thị như một thất bại chắc chắn.
6. Khi người nhận muốn trả lại, nhân viên dùng chức năng kiểm tra giao dịch cũ hoặc gửi lại cùng yêu cầu trong phạm vi bảo đảm chống lặp. Không khởi tạo khoản thu khác và không tự đổi sang thu tiền mặt.
7. Nhận kết quả bằng tra cứu, thông báo đã xác thực hoặc đối soát được phép. Kết quả phải khớp tham chiếu, tiền tệ, số tiền và nghĩa vụ liên quan.
8. Nếu đã thành công, trả lại xác nhận cũ. Nếu đã thất bại dứt điểm, đóng lần thử cũ rồi mới cho phép lần thử mới với căn cứ liên kết rõ ràng. Nếu vẫn chưa rõ, tiếp tục giữ khoản thu và chuyển đầu mối xử lý theo thời hạn vận hành.

Thao tác kiểm tra và thao tác mở thu mới có thể xảy ra gần như đồng thời trên hai thiết bị. Tiêu chí nghiệp vụ phải yêu cầu chỉ một yêu cầu được nhận quyền thu; yêu cầu còn lại thấy trạng thái hiện tại. Không chấp nhận việc cả hai cùng thấy “chưa thanh toán” rồi cùng tạo giao dịch.

### 5.2. Lời nhắc phải giúp nhân viên hành động đúng

Một lời nhắc phù hợp:

> Chưa xác định được kết quả thanh toán 900.000 đồng cho VD-410. Không thu thêm hoặc đổi sang tiền mặt lúc này. Kiểm tra giao dịch YT-410-01 hoặc liên hệ đầu mối tra soát.

Không dùng thông báo “Thanh toán thất bại, hãy thanh toán lại” khi chỉ biết có lỗi kết nối. Không để nút “Thử lại” mơ hồ giữa hai chức năng: kiểm tra yêu cầu cũ và tạo giao dịch thu mới.

Khi người nhận không thể tiếp tục chờ, xử lý hàng theo chính sách đã được duyệt: giữ hàng, giao lại hoặc ngoại lệ được phê duyệt. Không tự hứa hoàn tiền ngay để đổi lấy việc trả thêm, và không kết luận “đã giao chưa thu” chỉ từ việc ứng dụng chưa cập nhật.

### 5.3. Mất kết nối hoàn toàn không cho phép bảo đảm vượt quá khả năng thực tế

Nếu nhiều kênh cùng có thể thu mà không liên lạc được với đầu mối kiểm soát, không thể chỉ dựa vào dữ liệu cũ trên một thiết bị để bảo đảm không thu hai lần.

Các phương án phải được lựa chọn và giới hạn rõ:

- **Không mở thanh toán điện tử mới khi không kiểm tra được trạng thái hiện tại:** giữ yêu cầu đang chờ và thực hiện tra soát sau khi có kết nối.
- **Cho phép ghi nhận tiền mặt ngoại tuyến trong phạm vi kiểm soát:** chỉ khi đã có quyền thu độc quyền được cấp và được thực thi trên các kênh khác trước khi mất mạng, không có lần thử điện tử chưa xác định, và số tiền đã được chốt. Nếu không chứng minh được các điều kiện này thì không áp dụng.
- **Ngoại lệ có người phê duyệt:** phải chỉ rõ rủi ro, căn cứ kiểm tra và trách nhiệm xử lý; phê duyệt nội bộ không thể tự làm giao dịch điện tử đang treo biến mất.

Khi thu tiền mặt ngoại tuyến được phép, ghi biên nhận và mã thu ổn định tại thời điểm nhận tiền. Đồng bộ lại chính bản ghi đó, không tạo một khoản thu mới mỗi lần gửi. Ứng dụng khởi động lại không được làm mất bản ghi đã nhận tiền. Hết hạn quyền thu trên thiết bị không tự giải phóng quyền ở nơi khác nếu chưa biết có tiền mặt đã nhận mà chưa đồng bộ.

## 6. Các tình huống biên trong giao nhận và bàn giao tiền

### 6.1. Quét trùng và cập nhật sai thứ tự

Nhân viên quét `K-410-A` hai lần vì máy rung chậm. Nhật ký giữ được hai lần tiếp nhận hoặc nhận diện thao tác lặp theo thiết kế, nhưng không tăng số kiện giao thực tế, không cộng thêm COD và không khởi tạo thêm ý định thu.

Sau đó, bản ghi “bắt đầu thu” từ thiết bị đến sau thông báo thanh toán thành công. Hệ thống liên kết nó vào lịch sử cũ, không hạ trạng thái đã thanh toán. Nếu nhận được “thất bại” mâu thuẫn với thành công đã xác minh của cùng giao dịch, phải gắn cờ đối soát, không tự mở lại khoản phải thu.

### 6.2. Giao một phần và giao lại phần còn lại

Giả sử bên gửi cho phép giao một phần và duyệt phân bổ:

| Phần hàng | Số COD được duyệt |
|---|---:|
| Kiện A | 600.000 đồng |
| Kiện B | 300.000 đồng |
| Tổng | 900.000 đồng |

Lần giao thứ nhất chỉ giao kiện A, nghĩa vụ cho phần A là 600.000 đồng. Khoản này bị mất phản hồi thanh toán. Khi tạo lần giao thứ hai cho kiện B, không được đưa khoản A về chưa thu hoặc gộp lại thành yêu cầu thu 900.000 đồng.

Nếu các nghĩa vụ cho A và B được tách độc lập có căn cứ, hệ thống có thể xét phần B riêng theo chính sách. Nếu vẫn chỉ có một nghĩa vụ tổng và không xác định được phần tiền đang bị giữ, phải giải quyết phân bổ trước khi mở thu. Không lấy số tiền “dự kiến chưa thu” từ thiết bị cũ làm số dư chắc chắn.

Nếu chưa có chấp thuận giao một phần hoặc chưa có phân bổ COD hợp lệ, không tự suy ra rằng giao một nửa số kiện thì thu một nửa tiền.

### 6.3. Chuyển nhân viên hoặc chuyển điểm giao nhận

Khi giao lại vận đơn cho nhân viên khác, biên bản bàn giao phải mang theo tình trạng thu tiền:

- nghĩa vụ còn mở và số tiền hợp lệ;
- khoản đã thu theo từng phương thức;
- khoản chờ xác minh và mã tra soát;
- người hoặc bộ phận đang chịu trách nhiệm tiền mặt;
- bằng chứng và đầu mối cần xử lý tiếp.

Chuyển hàng không đồng nghĩa chuyển quyền sửa lịch sử tiền. Nhân viên nhận bàn giao phải nhìn thấy cảnh báo khoản đang treo, không chỉ nhìn thấy một vận đơn còn giao dở.

### 6.4. Thành công muộn sau khi đã thu thêm tiền

Đây là sự cố cần xử lý, không phải luồng “bình thường có thể thử lại”. Ví dụ khoản điện tử 900.000 đồng báo thành công muộn sau khi nhân viên đã thu thêm 900.000 đồng tiền mặt:

1. Ghi nhận cả khoản điện tử và tiền mặt theo đúng bằng chứng thực tế.
2. Chỉ phân bổ 900.000 đồng để tất toán nghĩa vụ COD một lần.
3. Tách 900.000 đồng thu vượt, chặn đưa phần vượt vào khoản trả cho bên gửi.
4. Xác định bên đang giữ tiền ở từng kênh. Nhân viên không được giữ bớt hoặc tự cấn trừ vào bảng kê vận đơn khác.
5. Mở hồ sơ xử lý thu trùng, chỉ rõ người phụ trách và hướng hoàn theo chính sách được duyệt. Xác minh người có quyền nhận hoàn và nguồn hoàn phù hợp.
6. Hoàn hoặc điều chỉnh có liên kết giao dịch gốc, được phê duyệt đúng quyền và có bằng chứng hoàn tất. Yêu cầu hoàn chưa hoàn tất không được hiển thị như đã hoàn tiền.

Nếu kênh điện tử chỉ mới ghi nhận giữ tiền hoặc ủy quyền mà chưa thực thu, phải xác định đúng bản chất theo kênh đó trước khi kết luận số tiền thực nhận. Không cộng trạng thái kỹ thuật chưa rõ nghĩa vào bảng tiền đã thu.

### 6.5. Số phải thu đổi trong lúc giao dịch còn chờ

Giảm COD, hủy phần hàng hoặc chuyển sang hoàn hàng không tự hủy một giao dịch đã gửi. Cần giữ phiên bản ban đầu, ghi nhận yêu cầu điều chỉnh và kiểm tra kết quả tiền của phiên bản cũ. Không sửa 900.000 đồng thành 600.000 đồng ngay trong yêu cầu cũ đang xử lý.

Nếu 900.000 đồng đã thu thành công nhưng nghĩa vụ hợp lệ sau điều chỉnh chỉ còn 600.000 đồng, phần chênh 300.000 đồng đi vào quy trình xử lý tiền thừa hoặc hoàn được duyệt. Không tạo bút toán thu âm để che mất giao dịch gốc và không mở lại quyền thu 600.000 đồng.

## 7. Đối soát và trách nhiệm sau sự cố kết nối

### 7.1. Bảng kê phải phân loại theo ai đang giữ tiền

Bảng kê COD không nên chỉ có một cột “đã thu”. Tối thiểu phải phân biệt tiền mặt nhân viên đang giữ, tiền thanh toán điện tử được kênh xác nhận, tiền đã nộp, tiền chưa phân bổ, tiền chờ xác minh và tiền hoàn đang xử lý.

Ví dụ khi kênh điện tử báo thành công muộn, không cộng khoản đó vào tiền mặt nhân viên phải nộp. Nếu thực tế nhân viên cũng đã nhận tiền mặt, khoản tiền mặt vẫn phải xuất hiện trong trách nhiệm bàn giao của nhân viên, dù đang chờ hoàn cho khách. Không tự trừ phần thu vượt khỏi số tiền nhân viên phải bàn giao nếu chưa có chứng từ hoàn hoặc bàn giao hợp lệ.

Một cách kiểm tra sổ tiền mặt trong một kỳ là:

```text
Tiền mặt cuối kỳ theo sổ
= Tiền mặt đầu kỳ
+ Tiền mặt thực nhận có chứng từ
- Tiền mặt đã nộp hoặc bàn giao có chứng từ
- Tiền mặt hoàn ra hợp lệ có chứng từ
```

Các điều chỉnh phải có dòng riêng và căn cứ phê duyệt, không đổi ngược số tiền trên biên nhận ban đầu. Công thức phải áp dụng trong cùng một phạm vi người giữ tiền, kỳ đối soát và đơn vị tiền tệ.

### 7.2. Phân công xử lý không được bỏ trống

| Bên tham gia | Trách nhiệm chính khi chưa rõ kết quả |
|---|---|
| Nhân viên giao nhận | Dừng yêu cầu trả tiếp, giữ tham chiếu, ghi nhận sự thật giao hàng và tiền mặt, thông báo đúng trạng thái |
| Điều phối hoặc quản lý điểm | Quyết định xử lý hàng trong phạm vi được duyệt; bảo đảm trạng thái tiền đi cùng lần bàn giao |
| Bộ phận thu hộ/đối soát | Xác minh giao dịch, phân bổ tiền, xử lý chênh lệch và theo dõi hoàn tiền |
| Hệ thống hoặc đầu mối kênh thanh toán | Cung cấp kết quả có tham chiếu và cơ chế xác minh phù hợp theo thỏa thuận |
| Người phê duyệt ngoại lệ | Chấp thuận điều chỉnh/hoàn đúng quyền, không xóa bằng chứng hoặc ép trạng thái thành công |

Cần định nghĩa thời hạn kiểm tra tự động, thời hạn chuyển người xử lý và cách thông báo kết quả cho người nhận. Các thời hạn này là cam kết vận hành cần thống nhất với đơn vị thực hiện, không phải mốc tự động biến giao dịch chưa rõ thành thất bại.

### 7.3. Dấu hiệu để tìm lỗi quy trình

Các chỉ số hữu ích gồm số khoản đang chờ xác minh theo tuổi tồn, số lần bị chặn thu lại, số khoản thu trùng đã xác nhận, thời gian giải quyết và số tiền chờ hoàn. Cần phân biệt số thông báo trùng với số giao dịch thu trùng thật. Mười thông báo cùng một giao dịch không tương đương mười lần lấy tiền.

Khi điều tra, nối được chuỗi: vận đơn → phần hàng và lần giao → nghĩa vụ COD và phiên bản → ý định thu → giao dịch nguồn → ghi sổ → bảng kê/bàn giao → điều chỉnh hoặc hoàn. Đứt tham chiếu tại một mắt xích sẽ làm khó xác định trách nhiệm khi hàng đã đi qua nhiều người.

## 8. Tiêu chí nghiệm thu nghiệp vụ trọng yếu

Các tiêu chí sau kiểm tra kết quả quan sát được của vận hành, không ràng buộc một kiến trúc phần mềm cụ thể.

| Tình huống | Điều kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| Mất phản hồi sau khi kênh đã thu | Gửi thanh toán, làm mất phản hồi về ứng dụng, sau đó người nhận đề nghị trả lại | Nghĩa vụ vào chờ xác minh; không phát sinh khoản thu mới; tra cứu trả lại cùng giao dịch đã thành công |
| Bấm lại nhiều lần | Cùng yêu cầu, cùng số tiền, cùng mã chống lặp trong phạm vi bảo đảm | Một tác dụng thu và một lần phân bổ; mọi lần phản hồi quy về cùng ý định |
| Cùng mã nhưng khác tiền | Gửi lại mã ý định đang giữ 900.000 đồng với số tiền 600.000 đồng | Bị từ chối xung đột; không sửa yêu cầu cũ hoặc thu thêm |
| Hai nơi cùng mở thu | Hai thiết bị cùng thấy dữ liệu ban đầu là chưa thu và cùng gửi yêu cầu | Chỉ một nơi được nhận quyền; nơi còn lại nhận trạng thái đang xử lý hoặc kết quả đã có |
| Đổi phương thức lúc đang treo | Sau lỗi mạng, chọn thu tiền mặt | Không được mở thu tiền mặt chồng lên khoản điện tử chưa xác định |
| Lần trước thất bại dứt điểm | Có xác nhận đủ điều kiện rằng lần trước không còn khả năng thu | Đóng lần cũ có lưu vết; cho mở lần mới, liên kết căn cứ mở lại |
| Quét kiện hai lần | Quét lặp cùng kiện trong cùng lần giao | Không nhân đôi số tiền hoặc số nghĩa vụ; nhật ký vẫn truy vết được |
| Thông báo thành công lặp | Gửi lại nhiều sự kiện cho cùng mã giao dịch nguồn | Chỉ một khoản tiền được ghi sổ; không phát hành nhiều nghĩa vụ đã trả cho bên gửi |
| Sự kiện đến sai thứ tự | Thành công đã xác minh đến trước sự kiện đang xử lý | Giữ kết quả hợp lệ; sự kiện cũ không mở lại khoản nợ |
| Kết quả mâu thuẫn | Cùng giao dịch có thông tin thành công và thất bại không nhất quán | Gắn cờ tra soát; không tự yêu cầu người nhận trả tiếp |
| Đồng bộ tiền mặt ngoại tuyến | Bản ghi thu hợp lệ được gửi lại sau khởi động ứng dụng | Một biên nhận và một khoản thu; không mất bằng chứng tiền mặt đã nhận |
| Giao phần A, giao lại phần B | Có phân bổ COD được duyệt; A đã trả hoặc đang chờ xác minh | Không thu lại A; chỉ xét B độc lập khi mô hình phân bổ và quyền thu cho phép |
| Chuyển người giao | Vận đơn đang chờ xác minh được bàn giao | Người nhận bàn giao thấy khoản treo và mã tra soát; đổi người không mở khóa tiền |
| Hai khoản thu thật | Hai mã giao dịch hoặc hai phương thức đều có bằng chứng tiền đã nhận | Cả hai được truy vết; nghĩa vụ tất toán một lần; phần vượt có hồ sơ xử lý riêng |
| Đối soát tiền mặt và điện tử | Một khoản điện tử xác nhận muộn trong khi lập bảng kê | Không cộng vào tiền mặt phải nộp; khoản tiền mặt thực nhận khác vẫn được bàn giao đúng trách nhiệm |
| Điều chỉnh COD khi đang treo | Có yêu cầu giảm nghĩa vụ trong lúc lần thử cũ chưa rõ kết quả | Giữ phiên bản và dấu vết; giải quyết giao dịch cũ trước khi tính số tiền còn thu hoặc phải hoàn |

Ngoài kết quả trên màn hình, nghiệm thu cần kiểm tra bằng chứng trong nhật ký, giao dịch nguồn, sổ tiền và bảng kê liên quan. Chỉ thấy nút bị vô hiệu hóa chưa đủ chứng minh không thu hai lần. Ngược lại, không có giao dịch thứ hai nhưng sổ vẫn ghi hai lần cũng là lỗi phải ngăn.

## 9. Sản phẩm mẫu: hồ sơ xử lý thu trùng sau mất phản hồi

### 9.1. Bối cảnh và dữ kiện đầu vào

Đơn `DH-780` được vận chuyển bằng `VD-780`, gồm hai kiện A và B. Bên gửi đã duyệt giao một phần, với COD phân bổ 600.000 đồng cho A và 300.000 đồng cho B. Hai phần được quản lý thành hai nghĩa vụ thu độc lập, không được tự chuyển tiền phân bổ giữa chúng.

Trong lần giao `LG-01`:

1. Nhân viên giao kiện A, có bằng chứng giao hợp lệ và quét mã kiện A hai lần.
2. Nhân viên tạo ý định `YT-A-01` thu 600.000 đồng cho A qua kênh điện tử. Kênh xử lý thành công nhưng ứng dụng không nhận được phản hồi.
3. Trái quy trình, nhân viên thu thêm 600.000 đồng tiền mặt và có biên nhận `TM-A-01`.
4. Hệ thống nhận hai thông báo thành công cho cùng mã giao dịch điện tử `GD-A-901`.
5. Bản ghi “bắt đầu thu” của `YT-A-01` đến sau hai thông báo thành công.
6. Kiện B chưa giao và được chuyển cho nhân viên khác trong lần giao kế tiếp. Chưa có khoản thanh toán nào dành cho B.

Giả định đầu kỳ nhân viên không giữ tiền mặt, chưa nộp tiền và chưa có khoản hoàn nào được phê duyệt hoặc chi ra.

Hồ sơ cần trả lời các câu hỏi đối chiếu sau:

- Có bao nhiêu kiện đã giao, bao nhiêu khoản tiền thực nhận và tổng số tiền thực nhận là bao nhiêu?
- Bao nhiêu tiền được phân bổ tất toán nghĩa vụ A? Bao nhiêu là tiền thu vượt?
- Khoản 600.000 đồng nào xuất hiện trong tiền mặt phải bàn giao của nhân viên?
- Nhân viên giao B có được thu lại tiền của A không? Có được thu 900.000 đồng khi giao B không?
- Những sự kiện nào chỉ bổ sung lịch sử mà không làm tăng tiền thu hoặc mở lại quyền thu?
- Các kiểm soát nào lẽ ra phải ngăn được sự cố trước khi thu tiền mặt?

### 9.2. Sản phẩm đầu ra đã đối chiếu

- Chỉ một kiện A đã giao. Quét hai lần không biến thành hai kiện.
- Có hai khoản tiền thực nhận: 600.000 đồng điện tử và 600.000 đồng tiền mặt, tổng 1.200.000 đồng. Hai thông báo cùng `GD-A-901` chỉ đại diện một giao dịch điện tử.
- Nghĩa vụ A được tất toán 600.000 đồng đúng một lần. Phần thu vượt là 600.000 đồng và phải có hồ sơ xử lý. Sổ phải thể hiện rõ khoản nào được phân bổ, khoản nào chưa phân bổ/chờ hoàn theo chính sách; không tự biến tiền vượt của A thành thanh toán cho B.
- Nhân viên đang giữ 600.000 đồng tiền mặt theo `TM-A-01`. Khoản này phải được bàn giao hoặc hoàn theo quy trình có chứng từ. Khoản điện tử không cộng vào tiền mặt nhân viên phải nộp.
- Nhân viên giao B không được thu lại A và không được thu 900.000 đồng. Chỉ có thể mở thu 300.000 đồng cho B khi đủ điều kiện giao và các kiểm tra nghĩa vụ B đều đạt.
- Lần quét A trùng, thông báo thành công lặp và bản ghi bắt đầu thu đến muộn không làm tăng tiền, không tạo nợ mới và không hạ trạng thái đã thanh toán của A.
- Kiểm soát cần có gồm giữ một ý định đang hoạt động cho A, trạng thái chờ xác minh khi hết chờ phản hồi, chặn đổi sang tiền mặt, tra cứu giao dịch cũ và hướng dẫn rõ ràng tại điểm giao. Dữ liệu trạng thái phải được dùng chung giữa các nơi có quyền thu, không chỉ hiện trên một thiết bị.

**Bộ quy tắc và tiêu chí nghiệm thu của hồ sơ `VD-780`:**

| Mã | Điều kiện ban đầu (Given) | Sự kiện kiểm tra (When) | Đầu ra nghiệm thu (Then) |
|---|---|---|---|
| NT-01 | A có nghĩa vụ 600.000 đồng, `YT-A-01` đã gửi nhưng chưa rõ kết quả | Hết thời gian chờ hoặc đề nghị chuyển sang tiền mặt | Giữ A chờ xác minh, không cấp quyền thu khác; lưu người tiếp nhận và tham chiếu tra soát |
| NT-02 | Có hai thông báo đã xác thực cho cùng `GD-A-901`, cùng số tiền và nghĩa vụ | Xử lý cả hai thông báo | Chỉ ghi một khoản điện tử 600.000 đồng; lần nhận lặp được lưu vết, không tăng tiền |
| NT-03 | A có hai khoản thực nhận, điện tử 600.000 đồng và biên nhận `TM-A-01` 600.000 đồng | Đối chiếu nghĩa vụ A và bảng kê | Tất toán A đúng 600.000 đồng; tách thu vượt 600.000 đồng và hồ sơ xử lý; nhân viên vẫn có trách nhiệm bàn giao 600.000 đồng tiền mặt |
| NT-04 | A đã thanh toán bằng kết quả có kiểm chứng | Bản ghi bắt đầu thu hoặc quét A trùng đến muộn | Bổ sung lịch sử đúng lần giao, không hạ trạng thái A và không tạo nợ mới |
| NT-05 | B chưa giao, chưa thanh toán; A và B là hai nghĩa vụ độc lập | Bàn giao B sang nhân viên kế tiếp | Biên bản ghi B còn 300.000 đồng nhưng chưa đủ điều kiện mở thu; ghi A đã tất toán và hồ sơ thu vượt để cảnh báo, không yêu cầu thu lại A |
| NT-06 | Chưa có quyết định hoàn hay chứng từ chi tiền | Kết ca và lập bảng kê của nhân viên giao A | Ghi tiền mặt đang giữ 600.000 đồng, tiền điện tử ở cột riêng, thu vượt chờ xử lý; không tự khấu trừ tiền mặt hoặc đánh dấu đã hoàn |

Hồ sơ hoàn chỉnh gồm liên kết `DH-780` → `VD-780` → kiện A/`LG-01` → nghĩa vụ A → `YT-A-01` → `GD-A-901` và `TM-A-01` → dòng bảng kê → hồ sơ thu vượt. Bộ phận thu hộ/đối soát nhận trách nhiệm xác minh và đề xuất xử lý tiền vượt; người có thẩm quyền phê duyệt hoàn; người đang giữ tiền chỉ chi hoặc bàn giao theo chứng từ hợp lệ. Kết thúc tình huống hiện tại là A được tất toán, tiền vượt vẫn đang chờ xử lý, B chưa giao; không giả định khoản hoàn đã thực hiện.

### 9.3. Lý do thiết kế và nhánh ngoại lệ

1. **Tách nghĩa vụ A và B theo phân bổ đã duyệt:** B còn 300.000 đồng không có nghĩa là được lấy tiền vượt của A sang trả B. Thiết kế này giữ đúng thỏa thuận giao một phần và giúp lần giao sau không thu lại phần A.
2. **Nhận diện tiền bằng giao dịch nguồn, không bằng số thông báo:** Hai thông báo `GD-A-901` là một khoản điện tử; biên nhận `TM-A-01` là một khoản tiền mặt khác có thật. Cách phân biệt này vừa ngăn ghi trùng vừa tránh che mất thu thừa.
3. **Tách phân bổ nghĩa vụ khỏi trách nhiệm giữ tiền:** A chỉ cần 600.000 đồng để tất toán nhưng nhân viên vẫn phải bàn giao toàn bộ tiền mặt đang giữ. Khoản thu vượt không trở thành quyền giữ tiền hay tự cấn trừ của nhân viên.
4. **Không dùng thứ tự đồng bộ để mở lại khoản nợ:** Bản ghi bắt đầu thu đến sau chỉ bổ sung lịch sử vì kết quả thành công đã được xác minh. Nếu cho bản ghi đến cuối ghi đè trạng thái, lần giao tiếp theo có thể đòi người nhận trả lại A.

**Nhánh ngoại lệ cần khóa lại:** Nếu một thông báo khác vẫn mang `GD-A-901` nhưng ghi số tiền 650.000 đồng thay vì 600.000 đồng, không xem đó là một khoản thu mới và cũng không bỏ qua như bản sao vô hại. Giữ cả hai bằng chứng, gắn cờ xung đột, chuyển đối soát xác minh với nguồn có thẩm quyền và không mở lại quyền thu A. Số thực nhận chỉ thay đổi khi có căn cứ xác minh, không sửa bảng kê theo thông báo mâu thuẫn chưa được kết luận.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả trong vận hành | Cách sửa cụ thể |
|---|---|---|
| Hết thời gian chờ là chuyển ngay sang “thất bại” và cho thu lại | Nhầm mất phản hồi với kết quả tiền; người nhận có thể trả hai lần | Chuyển sang “Chờ xác minh”, tra cứu ý định cũ; chỉ mở lần mới sau bằng chứng thất bại dứt điểm |
| Mỗi lần bấm lại hoặc quét kiện là sinh mã ý định mới | Dùng thao tác giao diện làm định danh khoản thu, tạo nhiều yêu cầu cho cùng nghĩa vụ | Giữ mã ý định và nội dung tiền tệ của thao tác cũ; quét trùng chỉ tác động nhật ký, không sinh COD |
| Chỉ khóa nút thu trên điện thoại đang giao | Không kiểm soát quyền thu ở các kênh khác; quầy hoặc thiết bị khác vẫn có thể thu | Kiểm tra và cấp quyền tại đầu mối quản lý nghĩa vụ; nghiệm thu hai thiết bị gửi đồng thời chỉ một nơi được cấp quyền |
| Hai thông báo thành công là ghi hai khoản tiền | Đếm số sự kiện thay vì nhận diện giao dịch nguồn, làm phình tiền thu và tiền trả bên gửi | Đối chiếu cặp kênh/mã giao dịch cùng nghĩa vụ, tiền tệ và số tiền; nhận lặp hợp lệ không phát sinh thêm bút toán |
| Bỏ khoản tiền mặt thứ hai vì “COD đã thanh toán” | Chỉ giữ trạng thái đẹp mà bỏ sự thật tiền nhân viên nhận, làm mất trách nhiệm bàn giao | Ghi cả tiền thực nhận, phân bổ tối đa số phải thu; tách thu vượt và hồ sơ hoàn có phê duyệt |
| Bản ghi bắt đầu thu đến cuối ghi đè thành công | Dùng thời điểm tiếp nhận làm thứ tự nghiệp vụ, mở lại nợ đã trả | Áp quy tắc chuyển trạng thái theo nghĩa vụ, phiên bản và bằng chứng; sự kiện cũ vào lịch sử, mâu thuẫn vào tra soát |
| Chuyển nhân viên rồi cho thu toàn bộ COD ban đầu | Biên bản chỉ theo hàng mà không theo tiền; lần giao mới đòi lại phần đã trả hoặc đang treo | Bàn giao số dư theo phần hàng, khoản chờ xác minh, mã tham chiếu và bên giữ tiền; không tính lại từ số kiện còn giao |

## Bài thực hành

Các bài dưới đây độc lập; không chuyển khoản tiền, số dư hoặc giả định giữa các bài. Tất cả số tiền dùng VND và đều là dữ kiện giả định.

### Bài 1. Xác định đúng một nghĩa vụ thu

Đơn `DH-920` đi bằng `VD-920`, có hai kiện `K-920-A`, `K-920-B`, tổng COD 480.000 đồng. Chính sách đã duyệt yêu cầu giao đủ mới thu, không cho giao một phần. Trong `LG-920-01`, A được quét hai lần, B được quét một lần; cả hai kiện đã đủ điều kiện giao. Chưa có tiền được nhận và chưa có lần thử nào.

Yêu cầu: lập bản tóm tắt gồm số kiện thực tế, số nghĩa vụ COD trong mô hình đã nêu, số phải thu, điều kiện cấp quyền thu và cách xử lý nhật ký quét trùng. Nêu rõ số tiền không được nhân theo số lần quét.

### Bài 2. Khôi phục kết quả sau mất phản hồi

`VD-921` có một nghĩa vụ 350.000 đồng, đủ điều kiện giao. Ý định `YT-921-01` đã gửi yêu cầu điện tử. Ứng dụng hết thời gian chờ; người nhận muốn đổi sang tiền mặt. Sau đó nguồn thanh toán có kiểm chứng gửi thành công cho `GD-921-01` đúng 350.000 đồng, gửi lặp cùng kết quả một lần nữa, rồi thiết bị mới đồng bộ bản ghi bắt đầu thu của ý định cũ. Không có tiền mặt thực nhận.

Yêu cầu: ghi trạng thái nghĩa vụ ở từng mốc, quyết định cho đề nghị thu tiền mặt, số khoản tiền được ghi nhận và số tiền phân bổ cuối cùng. Viết một thông báo ngắn cho nhân viên ở thời điểm hết chờ phản hồi, không khẳng định thất bại khi chưa có căn cứ.

### Bài 3. Đối soát tiền thu vượt và tiền mặt

`VD-922` chỉ có một nghĩa vụ 320.000 đồng. Điện tử `GD-922-01` đã thành công có kiểm chứng nhưng phản hồi đến muộn; trước đó nhân viên thu thêm tiền mặt 320.000 đồng theo biên nhận `TM-922-01`. Hai khoản đều thực nhận và không có khoản thu nào khác trong kỳ. Cùng phạm vi sổ tiền mặt của nhân viên: đầu kỳ 80.000 đồng, đã nộp 100.000 đồng có chứng từ, chưa chi hoàn hoặc điều chỉnh nào. Chưa có quyết định được phép chuyển tiền vượt sang nghĩa vụ khác.

Yêu cầu: tính tổng tiền thực nhận của vận đơn, số phân bổ COD, số thu vượt và tiền mặt cuối kỳ phải bàn giao theo sổ. Chỉ rõ khoản nào không vào tiền mặt nhân viên, và hai việc phải làm trước khi có thể coi khoản vượt là đã hoàn.

### Bài 4. Thiết kế kiểm soát khi giao một phần và đổi người giao

`DH-923`/`VD-923` gồm A và B, được duyệt giao một phần với hai nghĩa vụ độc lập: A 500.000 đồng, B 200.000 đồng. A đã giao hợp lệ trong `LG-923-01`; ý định điện tử `YT-A-923-01` cho A đang chờ xác minh, chưa có khoản tiền thực nhận được xác nhận. B còn tại kho, chưa đủ điều kiện mở thu. Nhân viên mới nhận hồ sơ tiếp tục xử lý A. Nhật ký có lần quét A lặp; sau bàn giao, kênh cung cấp xác nhận đủ điều kiện rằng lần thử cũ thất bại dứt điểm và không còn khả năng thu. Sau khi đóng lần cũ, hai thiết bị cùng đề nghị mở lần thử mới cho A.

Yêu cầu: viết ít nhất năm tiêu chí Given–When–Then bao phủ quét trùng, trạng thái A lúc bàn giao, căn cứ mở lại A, tranh quyền thu giữa hai thiết bị và B chưa giao. Lập một dòng dữ liệu bàn giao có nghĩa vụ, phần hàng, trạng thái tiền, tham chiếu tra soát và người phụ trách; phân biệt rõ dòng tại lúc bàn giao với cập nhật sau khi có xác nhận thất bại.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Bài 1

Có hai kiện thực tế và một nghĩa vụ COD 480.000 đồng theo dữ kiện giao đủ mới thu. Ba lần quét không tạo ba kiện hay ba nghĩa vụ. Trước khi mở thu phải xác nhận đủ hai kiện, số phải thu/phiên bản hiện hành, đúng người có quyền, không có khoản đã thanh toán hoặc ý định đang hoạt động. Lần quét A thứ hai được nhận diện là lặp và lưu vết, không tăng COD. Chỉ khi các kiểm tra đều đạt mới tạo một ý định cho 480.000 đồng vì khoản thu gắn với nghĩa vụ, không gắn với số lượt quét.

### Bài 2

- Sau khi gửi: “Đang thu”; khi hết chờ: “Chờ xác minh”, chặn thu tiền mặt vì lần điện tử vẫn có thể thành công.
- Nhận thành công có kiểm chứng cho đúng nghĩa vụ/số tiền: ghi một khoản điện tử 350.000 đồng, phân bổ đủ 350.000 đồng, chuyển “Đã thanh toán”.
- Thông báo lặp và bản ghi bắt đầu thu đến muộn chỉ bổ sung lịch sử; cuối cùng vẫn một khoản điện tử, không tiền mặt, không số dư phải thu.
- Thông báo phù hợp: “Chưa xác định kết quả thanh toán 350.000 đồng của VD-921. Không thu thêm tiền mặt. Kiểm tra giao dịch YT-921-01 hoặc chuyển đầu mối tra soát.” Thông báo dẫn đến kiểm tra khoản cũ thay vì tạo một khoản mới.

### Bài 3

Tổng tiền vận đơn thực nhận là 320.000 + 320.000 = 640.000 đồng. Chỉ phân bổ 320.000 đồng để tất toán; thu vượt 320.000 đồng được theo dõi riêng, không tự bù cho vận đơn khác. Tiền mặt cuối kỳ = 80.000 + 320.000 − 100.000 = 300.000 đồng. Khoản điện tử 320.000 đồng không thuộc tiền mặt nhân viên đang giữ. Chưa có khoản hoàn thực chi nên không được trừ 320.000 đồng khỏi số tiền mặt theo sổ.

Trước khi coi tiền vượt là đã hoàn, phải có quyết định đúng thẩm quyền xác định người nhận, số tiền, nguồn hoàn và liên kết giao dịch gốc; sau đó phải có bằng chứng thực hiện hoàn thành công, cập nhật đúng hồ sơ và bảng kê. Chỉ tạo yêu cầu hoàn chưa đủ vì chưa chứng minh tiền đã rời bên giữ và đến đúng người nhận theo quy trình.

### Bài 4

| Tiêu chí | Given | When | Then |
|---|---|---|---|
| 1 | A đã được xác nhận giao một lần | Nhận lần quét A lặp | Không tăng phần hàng, không tạo nghĩa vụ hoặc tiền thu mới; lưu dấu vết quét |
| 2 | `YT-A-923-01` chưa rõ kết quả | Nhân viên mới nhận hồ sơ | Giữ A chờ xác minh 500.000 đồng, chặn thu lại và chuyển trách nhiệm tra soát rõ người |
| 3 | Có xác nhận đủ điều kiện rằng lần cũ không còn thu được | Kiểm tra và đóng lần cũ | Lưu căn cứ, xét lại điều kiện nghĩa vụ A và cho phép xin quyền mở lần mới; không chỉ dựa vào hết thời gian chờ |
| 4 | Lần cũ đã đóng, A vẫn còn phải thu 500.000 đồng | Hai thiết bị cùng xin quyền thu | Chỉ một thiết bị được nhận quyền; thiết bị kia thấy trạng thái hiện tại, không mở ý định song song |
| 5 | B còn ở kho, chưa đủ điều kiện thu | Xin thu 200.000 đồng cho B hoặc gộp A+B thành 700.000 đồng | Không mở thu B, không gộp tiền; B phải đạt điều kiện giao độc lập trước |

Dòng bàn giao ban đầu: `VD-923 | A/LG-923-01 | COD-A-923: 500.000 VND | Chờ xác minh | YT-A-923-01 | đầu mối đối soát và nhân viên mới được phân công | B còn kho, COD-B-923: 200.000 VND chưa mở thu`. Đây là mẫu mã nghĩa vụ đặt cho bài tập, không phải bằng chứng đã nhận tiền. Sau kết luận thất bại phải bổ sung tham chiếu xác nhận và ghi đóng lần cũ; sau cấp quyền mới bổ sung mã ý định/thiết bị được cấp. Giữ lịch sử dòng bàn giao ban đầu để truy được ai tiếp nhận việc đang treo, không ghi ngược rằng lúc bàn giao đã thất bại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số kiện, số vận đơn và số lần giao không tự xác định số nghĩa vụ COD?
2. Thông báo “chưa tìm thấy giao dịch” và ảnh người nhận chụp “đã chuyển tiền” có đủ để tự mở lại quyền thu hoặc tự tất toán không? Cần xác định thêm điều gì?
3. Khác biệt nghiệp vụ giữa hai thông báo cùng mã giao dịch nguồn và hai khoản thực nhận có mã hoặc phương thức khác nhau là gì?
4. Vì sao chuyển hàng cho nhân viên mới không làm mất trách nhiệm bàn giao tiền mặt của nhân viên cũ?
5. Điều gì có thể xảy ra nếu tự mở khóa khoản chờ xác minh khi kết ca hoặc đường dẫn thanh toán hết hạn hiển thị?
6. Khi COD thay đổi từ 900.000 xuống 600.000 đồng trong lúc giao dịch cũ chưa rõ kết quả, vì sao không được đổi số tiền ngay trong ý định cũ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nghĩa vụ xuất phát từ điều kiện và phân bổ thu hộ được duyệt. Một vận đơn có thể nhiều kiện, nhiều lần giao; một đơn có thể nhiều vận đơn. Đếm các đối tượng đó thay cho nghĩa vụ sẽ dễ nhân đôi COD hoặc thu lại phần đã trả.
2. Không đủ nếu chưa xác định giá trị chứng minh của từng nguồn và tính cuối cùng của kết quả. “Chưa tìm thấy” có thể do đồng bộ chậm; ảnh người nhận là đầu mối tra soát. Cần xác minh đúng tham chiếu, nghĩa vụ, số tiền, tiền tệ và kết quả theo kênh có thẩm quyền; trong lúc chưa rõ vẫn chặn yêu cầu trả tiếp, không tự ghi thành công.
3. Thông báo lặp khớp cùng giao dịch nguồn chỉ dẫn đến một khoản ghi sổ. Hai khoản tiền thật đều phải được ghi nhận và truy vết; nghĩa vụ chỉ được tất toán trong giới hạn phải thu, phần vượt cần xử lý riêng. Khác mã không tự chứng minh hai khoản thực nhận, vẫn phải có bằng chứng tiền tương ứng.
4. Bàn giao hàng và bàn giao tiền là hai sự kiện khác nhau. Nếu nhân viên cũ vẫn giữ tiền mặt mà chưa nộp, chưa bàn giao tiền hoặc hoàn hợp lệ có chứng từ, trách nhiệm tiền vẫn ở người đó. Nhân viên mới phải biết trạng thái tiền để không thu lại, không được coi chuyển hàng là đã chuyển tiền.
5. Lần cũ có thể còn được kênh xử lý thành công trong khi nơi khác đã nhận quyền thu mới, dẫn tới hai khoản thực nhận. Mốc vận hành hoặc hết hạn màn hình không thay thế xác nhận kết thúc giao dịch; cần giữ khoản treo và giao đầu mối xác minh.
6. Đổi tiền trong ý định cũ làm mất dấu nội dung đã gửi và không ngăn kênh cũ thu 900.000 đồng. Phải giữ phiên bản, xác minh lần cũ, ghi điều chỉnh có căn cứ; nếu đã thực thu 900.000 đồng khi nghĩa vụ hợp lệ còn 600.000 đồng thì tách 300.000 đồng tiền vượt để xử lý, không mở thu mới 600.000 đồng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi khoản thu truy được nghĩa vụ, phiên bản, vận đơn, phần hàng và lần giao liên quan; không suy ra nghĩa vụ từ số lượt quét.
- [ ] Thử mất phản hồi sau khi kênh đã thu: trạng thái chuyển chờ xác minh và cả kênh tiền mặt lẫn điện tử khác đều bị chặn thu chồng.
- [ ] Gửi lại yêu cầu cũ với cùng nội dung trong phạm vi bảo đảm chống lặp chỉ tạo một tác dụng thu; đổi số tiền cùng mã bị nhận diện xung đột.
- [ ] Thử hai thiết bị xin quyền thu đồng thời: chỉ một nơi được nhận quyền cho cùng phần tiền.
- [ ] Gửi lại thông báo cùng giao dịch nguồn không tăng số tiền ghi sổ; thông báo mâu thuẫn được giữ bằng chứng và chuyển tra soát.
- [ ] Gửi sự kiện bắt đầu thu hoặc kết quả cũ đến sau thành công: không hạ trạng thái hợp lệ và không mở lại khoản nợ.
- [ ] Giao một phần có phê duyệt và phân bổ cụ thể; lần giao sau chỉ xét phần chưa được thanh toán đủ điều kiện, không thu lại phần đang treo.
- [ ] Bàn giao sang nhân viên khác kèm khoản đã thu, khoản chờ xác minh, mã tra soát và người đang chịu trách nhiệm tiền mặt.
- [ ] Tiền mặt ngoại tuyến chỉ được nhận trong phạm vi quyền độc quyền đã kiểm soát; đồng bộ lặp không sinh khoản mới và khởi động lại không mất biên nhận.
- [ ] Hai khoản thực nhận được ghi đầy đủ; phân bổ không vượt nghĩa vụ, phần vượt có hồ sơ và không tự trở thành khoản trả bên gửi.
- [ ] Bảng kê tách tiền mặt, tiền điện tử, tiền chưa phân bổ và trạng thái hoàn; số tiền mặt theo sổ khớp chứng từ nhận, nộp và hoàn thực tế.
- [ ] Điều chỉnh COD, đóng lần thử cũ và hoàn tiền đều có căn cứ, đúng thẩm quyền, giữ liên kết gốc; yêu cầu hoàn chưa xong không được hiển thị đã hoàn.

## Ghi nhớ

Điểm cốt lõi của phân tích là bảo vệ sự nhất quán giữa dòng hàng, nghĩa vụ phải thu và dòng tiền thật. Lỗi kết nối được giải quyết bằng xác minh và xử lý lặp an toàn, không bằng cách yêu cầu người nhận trả thêm rồi hy vọng đối soát sẽ sửa sau.

## Tài liệu tham khảo

- [Stripe API: Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu cách nhận diện yêu cầu gửi lại, giữ tham số và giới hạn bảo đảm chống lặp; dùng để đặt câu hỏi nghiệp vụ với kênh thanh toán, không mặc định mọi kênh COD có cùng chính sách.
- [Stripe: Webhooks](https://docs.stripe.com/webhooks). Tra cứu khả năng sự kiện được gửi lặp hoặc đến không theo thứ tự và yêu cầu kiểm chứng thông báo; đối chiếu tiêu chí không ghi sổ lặp, không dùng thứ tự nhận làm thứ tự nghiệp vụ.
- [Adyen: API idempotency](https://docs.adyen.com/development-resources/api-idempotency/). Tra cứu cơ chế thử lại sau lỗi kết nối và phạm vi chống lặp của một nhà cung cấp; giúp làm rõ điều kiện khi nào được gửi lại khoản cũ thay vì tự mở khoản thu mới.
- [GS1: EPCIS](https://www.gs1.org/standards/epcis). Tra cứu chuẩn sự kiện truy vết hàng hóa và bối cảnh nghiệp vụ để liên kết lần quét, phần hàng và bàn giao. Sự kiện hàng hóa hỗ trợ truy vết, không thay thế bằng chứng thanh toán hay quy định phân bổ COD.
