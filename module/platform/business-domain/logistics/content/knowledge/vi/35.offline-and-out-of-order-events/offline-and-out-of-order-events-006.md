# Đồng bộ số tiền đã thu và bằng chứng sau khi có mạng trở lại

> **Trọng tâm bài học:** Đồng bộ khoản COD và bằng chứng theo đúng kiện, lần giao và khoản thu, kể cả khi dữ liệu tới chậm hoặc phải gửi lại. **Nguyên tắc cốt lõi:** Một khoản thực thu chỉ có một hiệu lực tiền; tiến độ tải bằng chứng, chốt giao và đối soát bàn giao phải được theo dõi riêng, không suy ra lẫn nhau.

## Mục tiêu học tập

- Phân biệt kết quả giao theo kiện, tiếp nhận khoản thực thu, hoàn thiện bằng chứng và đối soát bảng kê COD.
- Xác định các mã liên kết, phiên bản COD và hai mốc thời gian cần có để xử lý dữ liệu tới sai thứ tự.
- Thiết kế quy tắc tiếp nhận lại khoản thu và hồ sơ bằng chứng mà không cộng lặp tiền hoặc gán nhầm lần giao.
- Tính tiền mặt dự kiến bàn giao và chênh lệch kiểm đếm khi có giao một phần, thu không dùng tiền mặt hoặc khoản hoàn chưa thực hiện.
- Viết tiêu chí nghiệm thu cho mất phản hồi, thiếu bằng chứng, xung đột nội dung và khoản thu tới sau khi khóa bảng kê.

Trong giao nhận có thu hộ, thiết bị báo “đã có mạng” chưa có nghĩa là tiền thu, trạng thái kiện và bằng chứng giao hàng đã được hệ thống tiếp nhận đầy đủ. Một bản ghi có thể tới trước ảnh; phản hồi xác nhận có thể bị mất dù máy chủ đã ghi nhận tiền; thông báo giao không thành công của lần giao cũ có thể tới sau kết quả của lần giao mới.

Bài học này tập trung vào cách phân tích quy tắc đồng bộ để phản ánh đúng việc đã xảy ra ngoài hiện trường, không ghi tăng tiền vì gửi lại, không gán nhầm bằng chứng và không che mất khoản tiền cần đối soát. Các quy tắc minh họa áp dụng cho hàng hóa thông thường và sự cố kết nối thông thường. Mức tiền, thời hạn và điều kiện hoàn tất dưới đây là giả định của ví dụ, không phải chính sách chung cho mọi doanh nghiệp.

## 1. Đích nghiệp vụ: ba việc phải khớp nhưng không phải một việc

Khi nhân viên giao nhận trở lại vùng có mạng, cần trả lời riêng ba câu hỏi:

1. **Hàng đã ở đâu và ai chịu trách nhiệm?** Kiện nào đã giao, kiện nào còn trên xe, thuộc lần giao nào?
2. **Đã thực thu bao nhiêu?** Số tiền thu hộ phát sinh thực tế là bao nhiêu, bằng phương thức nào, đang do ai giữ hoặc được nguồn thanh toán nào xác nhận?
3. **Có đủ bằng chứng theo chính sách chưa?** Bằng chứng thuộc đúng kiện, đúng lần giao, đã tải lên đầy đủ và đã qua bước kiểm tra cần thiết chưa?

Một câu trả lời đúng không thay thế hai câu còn lại. Ảnh tải lên thành công không chứng minh số tiền mặt kiểm đếm đã khớp. Một khoản thu đã được tiếp nhận không tự chứng minh toàn bộ đơn đã giao. Bằng chứng còn chờ tải không làm biến mất nghĩa vụ kê khai khoản tiền đã thực thu.

Đặc biệt, cần phân biệt:

| Khái niệm | Ý nghĩa trong luồng đồng bộ | Không được suy ra |
|---|---|---|
| Ghi nhận thực thu | Ghi nhận một khoản thu phát sinh, có người chịu trách nhiệm và nguồn xác nhận | Tiền đã được nộp về quỹ hoặc người bán đã được thanh toán |
| Đã tải bằng chứng | Dữ liệu ảnh, chữ ký hoặc tệp liên quan đã tới nơi lưu trữ theo yêu cầu | Nội dung bằng chứng chắc chắn hợp lệ về nghiệp vụ |
| Đồng bộ xong | Các bản ghi trong phạm vi xác định đã có kết quả tiếp nhận rõ ràng | Tuyến giao đã cân tiền, đóng bảng kê hoặc hết ngoại lệ |
| Đối soát khớp | Sổ thu, phương thức thanh toán, bảng kê và tiền bàn giao khớp theo quy tắc | Mọi kiện trong đơn đều được giao thành công |

Nếu nghiệp vụ yêu cầu đủ bằng chứng mới được chốt kết quả giao, hệ thống vẫn phải lưu được sự kiện thực thu trong lúc hồ sơ giao chưa hoàn chỉnh. Trạng thái hiển thị nên là “đã ghi nhận thu, còn thiếu bằng chứng”, không phải “chưa thu”.

## 2. Chốt đúng đối tượng trước khi chốt trạng thái

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

- **Đơn hàng** thể hiện yêu cầu mua bán hoặc yêu cầu thực hiện của khách hàng. Một đơn có thể được tách thành nhiều kiện và có nhiều đợt hoàn tất.
- **Kiện hàng** là đơn vị vật lý được quét, bàn giao, vận chuyển và giao nhận. Mỗi kiện cần được theo dõi độc lập khi có giao một phần.
- **Vận đơn** là hồ sơ vận chuyển theo mô hình của doanh nghiệp. Có nơi một vận đơn gắn một kiện, có nơi bao phủ nhiều kiện. Phải khai báo rõ mô hình đang dùng, không mặc định hai mã này là một.
- **Lần giao** là một lần thực hiện giao nhận cụ thể. Cùng một kiện có thể trải qua nhiều lần giao; kết quả và bằng chứng của các lần đó không được nhập chung chỉ vì cùng mã vận đơn.

Bài này giả định một vận đơn có thể bao phủ nhiều kiện, mỗi lần giao có kết quả theo từng kiện. Đây là lựa chọn mô hình cho tình huống học tập; khi áp dụng thực tế phải xác nhận lại với vận hành.

Một bản ghi tiền và một bằng chứng cần truy được về đúng phạm vi nghiệp vụ. Tối thiểu phải biết chúng thuộc khoản thu nào, kiện hoặc nhóm kiện nào, vận đơn nào và lần giao nào. Không gắn ảnh mới nhận vào “lần giao mới nhất” bằng cách tra cứu tại thời điểm ảnh tới máy chủ. “Mới nhất” có thể đã thay đổi trong thời gian thiết bị mất mạng.

### 2.2. Không dùng một nhãn duy nhất cho mọi tiến độ

Nên phân biệt các chiều trạng thái sau:

| Chiều theo dõi | Ví dụ trạng thái | Ý nghĩa đối với vận hành |
|---|---|---|
| Kết quả kiện theo lần giao | Chưa có kết quả; khai báo đã giao; giao không thành công; đang xác minh | Xác định kết quả hiện trường và việc cần làm tiếp |
| Tiếp nhận khoản thu | Chờ gửi; đã tiếp nhận; cần xác minh; đã có điều chỉnh | Xác định khoản thu có trong sổ theo dõi và có vướng mắc gì |
| Hồ sơ bằng chứng | Chưa nhận; đang tải; đã nhận đủ; cần kiểm tra; hợp lệ hoặc không đạt | Xác định mức hoàn chỉnh của hồ sơ |
| Đồng bộ thiết bị | Còn bản ghi chờ; đang gửi; chờ xác nhận; đã nhận kết quả | Giúp nhân viên biết có cần giữ thiết bị hoặc tiếp tục xử lý |
| Đối soát tiền | Chưa bàn giao; chờ kiểm đếm; khớp; có chênh lệch | Xác định trách nhiệm tiền sau tuyến giao |

Ví dụ “kiện đã khai báo giao, khoản thu đã tiếp nhận, bằng chứng đang tải, tiền chưa bàn giao” là một trạng thái nghiệp vụ có nghĩa. Ép tất cả vào một nhãn “hoàn tất” sẽ làm mất thông tin cần cho điều phối và thu ngân.

## 3. Hợp đồng dữ liệu cần đủ để đối chiếu

Không cần đưa mọi chi tiết kỹ thuật vào yêu cầu nghiệp vụ, nhưng phải chốt dữ liệu nào giúp trả lời “đã nhận đúng việc gì”.

### 3.1. Dữ liệu khoản thu

| Nhóm | Dữ liệu cần xác định | Lý do |
|---|---|---|
| Định danh | Mã sự kiện; mã khoản thu ổn định | Phân biệt lần gửi với khoản thu thực tế; gửi lại không tạo thêm tiền |
| Phạm vi giao nhận | Mã đơn, vận đơn, kiện hoặc danh sách kiện, lần giao | Tránh thu hoặc đối chiếu nhầm lần giao và nhầm phần hàng |
| Số tiền | Số tiền phải thu theo phiên bản được giao; số thực thu; đơn vị tiền | Tách kế hoạch khỏi thực tế và nhận biết chênh lệch |
| Phương thức | Tiền mặt hoặc phương thức không dùng tiền mặt cụ thể | Xác định tiền ai đang giữ và nguồn xác nhận cần dùng |
| Trách nhiệm | Nhân viên, ca hoặc tuyến, thiết bị ghi nhận | Đưa khoản thu vào đúng danh sách trách nhiệm |
| Thời gian | Thời điểm phát sinh do thiết bị ghi; thời điểm máy chủ nhận | Phân biệt diễn biến hiện trường với thứ tự truyền dữ liệu |
| Liên kết | Mã hồ sơ bằng chứng; mã bảng kê khi đã được lập | Theo được từ một khoản thu tới chứng từ và lần bàn giao |
| Nguồn và phiên bản | Nguồn ghi nhận; phiên bản dữ liệu liên quan; tham chiếu điều chỉnh nếu có | Nhận ra thay đổi yêu cầu thu hoặc hồ sơ cần xử lý ngoại lệ |

Trong ví dụ dùng VND, biểu diễn số tiền bằng số nguyên đồng: `320000` là 320.000 đồng. Không dùng giá trị hiển thị đã làm tròn để cộng sổ. Không cộng các đơn vị tiền khác nhau vào cùng một tổng nếu chưa có quy tắc nghiệp vụ riêng.

**Mã sự kiện và mã khoản thu không cùng vai trò.** Mã sự kiện nhận diện một thông điệp nghiệp vụ bất biến. Mã khoản thu nhận diện một lần thu thực tế và được giữ nguyên suốt các lần gửi lại. Một khoản thu có thể có các sự kiện tiếp theo như bổ sung liên kết bằng chứng hoặc điều chỉnh đã được duyệt. Không đếm mỗi sự kiện là một khoản tiền mới.

### 3.2. Dữ liệu bằng chứng

Một hồ sơ bằng chứng cần có:

- Mã bằng chứng, loại bằng chứng và các mã liên kết nghiệp vụ được ghi từ lúc tạo.
- Danh sách tệp hoặc thành phần bắt buộc theo chính sách của loại giao nhận đó.
- Kết quả tải lên từng thành phần, kích thước hoặc dấu kiểm tra tính toàn vẹn nếu sử dụng.
- Thời điểm ghi nhận, người hoặc thiết bị tạo và trạng thái kiểm tra nghiệp vụ.
- Lý do cần bổ sung hoặc không đạt, người xử lý và lịch sử quyết định.

Dấu kiểm tra toàn vẹn giúp biết tệp truyền đủ và không bị thay đổi trong phạm vi cơ chế kiểm tra. Nó không tự chứng minh người nhận là đúng, số tiền là đúng hay ảnh phản ánh đúng việc bàn giao. Kiểm tra kỹ thuật và kiểm tra nghiệp vụ là hai bước khác nhau.

Chỉ thu và hiển thị dữ liệu cá nhân cần cho bằng chứng giao nhận theo chính sách. Nhân viên thu ngân cần xem số tiền và tham chiếu hồ sơ, không nhất thiết được xem mọi chi tiết cá nhân trong ảnh. Tệp bằng chứng không được công khai chỉ để thuận tiện đồng bộ.

### 3.3. Dữ liệu tiến độ đồng bộ

Thiết bị cần biết từng mục đang ở bước nào, thay vì chỉ có thanh tiến độ chung. Các kết quả nên phân biệt được:

- Chưa gửi hoặc chờ gửi lại do kết nối.
- Đã gửi nhưng chưa nhận xác nhận.
- Máy chủ đã tiếp nhận, kèm mã tiếp nhận để tra cứu.
- Đã tồn tại và nội dung khớp, không ghi thêm.
- Đã nhận nhưng cần xác minh nghiệp vụ.
- Không được chấp nhận, kèm lý do và hành động tiếp theo.

Một lần gọi truyền dữ liệu thành công không đủ để nói rằng mọi khoản thu trong đợt đã được ghi nhận. Kết quả cần chỉ rõ từng mã sự kiện hoặc khoản thu, nhất là khi một đợt có cả mục thành công và mục lỗi.

## 4. Luồng đồng bộ và các điểm phải bảo toàn

### 4.1. Khi còn mất mạng

Nhân viên ghi nhận kết quả giao, số thực thu và bằng chứng theo khả năng được cho phép khi ngoại tuyến. Thiết bị phải thể hiện rõ đây là dữ liệu đã lưu tại chỗ nhưng chưa được hệ thống trung tâm xác nhận.

Với nghiệp vụ thu tiền mặt, số thực thu là việc đã xảy ra tại hiện trường. Nếu thu lệch so với số phải thu được giao, hệ thống lưu cả hai giá trị và đưa vào luồng xác minh, không tự sửa số thực thu thành số kế hoạch để “làm khớp”. Việc có cho phép giao tiếp khi số tiền không khớp hay không là chính sách vận hành phải được chốt riêng; khả năng lưu sự việc không đồng nghĩa với cho phép bỏ qua quy tắc giao hàng.

Với thanh toán không dùng tiền mặt, cần phân biệt lời khai hoặc chứng từ trên thiết bị với kết quả xác nhận từ nguồn thanh toán được doanh nghiệp chấp nhận. Không tự chuyển sang “đã xác nhận thanh toán” chỉ vì ảnh chụp được lưu thành công. Trường hợp thiếu xác nhận cần có trạng thái chờ và hướng dẫn vận hành rõ ràng.

### 4.2. Khi có mạng trở lại

Luồng nhìn từ vận hành có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Dữ liệu hiện trường đã lưu trên thiết bị"] --> B["Gửi mã ổn định và đúng phạm vi giao nhận"]
    B --> C["Tiếp nhận riêng kết quả kiện, khoản thu và bằng chứng"]
    C --> D{"Định danh, nội dung và quyền ghi nhận hợp lệ?"}
    D -->|Chưa đủ hoặc mâu thuẫn| E["Chờ liên kết hoặc mở ngoại lệ có người xử lý"]
    D -->|Hợp lệ| F["Ghi nhận một hiệu lực khoản thu và trả kết quả từng mục"]
    F --> G{"Thiết bị đã nhận xác nhận?"}
    G -->|Chưa| H["Giữ hàng chờ và gửi lại cùng định danh, nội dung"]
    H --> C
    G -->|Rồi| I["Tải đủ tệp và kiểm tra bằng chứng đúng lần giao"]
    I --> J{"Hồ sơ đủ điều kiện chốt?"}
    J -->|Chưa| E
    J -->|Đủ| K["Chốt hồ sơ giao theo chính sách"]
    K --> L["Đối soát bảng kê và bàn giao tiền riêng"]
```

Không bắt buộc tệp ảnh lớn phải tải xong trước khi tiếp nhận bản ghi tiền nhỏ. Trong nhiều luồng, việc tiếp nhận khoản thực thu trước giúp điều phối và thu ngân nhìn thấy trách nhiệm tiền sớm hơn. Tuy nhiên, nếu doanh nghiệp yêu cầu đủ bằng chứng mới được chốt giao, trạng thái chốt vẫn phải chờ điều kiện đó.

Máy chủ có thể nhận được bản ghi con trước hồ sơ liên quan. Trường hợp này cần được lưu vào trạng thái chờ liên kết hoặc khu vực tiếp nhận ngoại lệ có thể theo dõi, chưa áp dụng hiệu lực không thể kiểm chứng. Không được bỏ bản ghi trong im lặng, cũng không tự gắn sang kiện hoặc lần giao khác cho đủ dữ liệu.

### 4.3. Khi mất phản hồi xác nhận

Trường hợp rất thường gặp là máy chủ đã ghi nhận khoản thu nhưng thiết bị không nhận được phản hồi. Thiết bị gửi lại cùng mã khoản thu và cùng nội dung. Kết quả mong muốn:

- Hệ thống trả về kết quả của khoản đã có hoặc kết quả tương đương có thể tra cứu.
- Khoản thu chỉ tạo một hiệu lực tài chính.
- Thiết bị chuyển mục đó ra khỏi trạng thái “chưa biết kết quả” sau khi nhận được xác nhận hợp lệ.

Đây là yêu cầu **xử lý lặp an toàn**: dữ liệu có thể được gửi nhiều lần vì mạng không ổn định nhưng một việc thu tiền không được tính nhiều lần. Mục tiêu không phải bảo đảm “mỗi bản tin chỉ truyền một lần”.

Nếu cùng mã khoản thu nhưng nội dung tiền, đơn vị tiền hoặc phạm vi liên kết khác nhau, đó không còn là lần gửi lại tương đương. Phải giữ lịch sử và tạo xung đột cần xác minh; không lấy bản đến sau ghi đè bản đã ghi nhận.

Nếu hai mã khoản thu khác nhau có dấu hiệu trùng nghiệp vụ, không được chỉ dựa vào cùng số tiền và gần thời điểm để tự xóa một khoản. Có thể là hai khoản thu thật. Hệ thống cần phát hiện khả nghi, giữ dấu vết và cho người có trách nhiệm phân loại trước khi quyết định hiệu lực hoặc điều chỉnh.

### 4.4. Khi bằng chứng tới chậm hoặc không tới đủ

Bản kê mô tả ảnh đã tới chưa có nghĩa là ảnh đã tới. Hồ sơ chỉ được đánh dấu “đã nhận đủ” khi đủ các thành phần bắt buộc, gắn đúng đối tượng và qua kiểm tra tiếp nhận tương ứng.

Khi một tệp lỗi, chỉ cần gửi lại phần còn thiếu hoặc lỗi theo thiết kế, không tạo lại khoản thu. Nếu hết thời hạn hoàn thiện bằng chứng do doanh nghiệp quy định, tạo việc cho vận hành xác minh và hướng dẫn nhân viên bổ sung hợp lệ. Không tự tạo bằng chứng thay thế, không tự biến hồ sơ thiếu thành hồ sơ đạt.

Bản ghi tiền, tệp ảnh và dữ liệu chờ xác nhận chỉ được dọn khỏi thiết bị theo quy tắc lưu giữ sau khi đã xác nhận tiếp nhận và bảo toàn dữ liệu cần thiết. Không xóa ngay khi màn hình báo có mạng hoặc ngay sau khi bấm gửi. Việc giữ lại cũng cần giới hạn thời gian và quyền truy cập, không lưu dữ liệu nhạy cảm vô thời hạn.

## 5. Quy tắc xử lý sai thứ tự và thay đổi thông tin

### 5.1. Không lấy thứ tự nhận làm thứ tự nghiệp vụ

Cần giữ cả thời điểm phát sinh được ghi tại thiết bị và thời điểm tiếp nhận tại máy chủ. Đồng hồ thiết bị có thể lệch; thời gian thiết bị là dữ kiện hỗ trợ chứ không phải cơ sở duy nhất để phân xử. Lần giao, liên kết sự kiện, lịch sử phân công và các điều kiện chuyển trạng thái mới cho biết sự kiện có hiệu lực ở đâu.

Ví dụ: lần giao L01 giao không thành công, sau đó lần L02 giao thành công theo quy trình. Khi bản ghi L01 tới muộn, hệ thống bổ sung lịch sử L01, không tự đổi kết quả hiện hành của L02 về “không thành công”. Nếu hai bản ghi mâu thuẫn trong cùng một lần giao, phải đưa về xử lý ngoại lệ theo quy tắc đã thống nhất; không chỉ chọn bản có thời gian nhận lớn hơn.

### 5.2. Không lấy số tiền hiện tại ghi đè số tiền đã thực thu

Số tiền phải thu có thể thay đổi khi đơn được điều chỉnh hoặc một phần hàng không giao. Thiết bị ngoại tuyến có thể còn phiên bản cũ. Khi đồng bộ cần đối chiếu:

- Phiên bản và số tiền phải thu mà nhân viên được giao tại thời điểm tác nghiệp.
- Phiên bản có hiệu lực theo chính sách thay đổi của doanh nghiệp.
- Số tiền thực tế nhân viên đã khai báo thu.
- Quyền quyết định và phương án xử lý chênh lệch.

Không sửa lịch sử thành “đã thu đúng số mới” khi ngoài hiện trường đã thu số khác. Nếu cần điều chỉnh sổ hoặc hoàn tiền, phải có nghiệp vụ điều chỉnh liên kết với khoản gốc, lý do và thẩm quyền phù hợp. Hoàn tiền dự kiến và hoàn tiền đã thực hiện là hai trạng thái khác nhau.

### 5.3. Giao một phần cần phân bổ COD có căn cứ

Nếu được phép giao một phần, phải biết trước phần hàng nào được giao và số phải thu tương ứng do nguồn có thẩm quyền xác định. Không tự chia tổng COD đều cho số kiện và không mặc định chia theo khối lượng. Chiết khấu, phí giao, hàng tặng hoặc quy tắc đổi trả có thể làm các cách chia đó sai.

Một khoản thu cho nhiều kiện cần có phân bổ hoặc liên kết phạm vi đủ để đối chiếu. Tổng phần được phân bổ phải khớp với tổng khoản thu trong cùng đơn vị tiền; không tạo thêm tổng tiền khi cộng cả bản ghi cấp kiện lẫn bản ghi tổng vận đơn.

Nếu không có quy tắc phân bổ hoặc quyền giao một phần chưa rõ, hồ sơ phải được đưa vào luồng xử lý phù hợp thay vì tự suy diễn số tiền cần thu. Kết quả toàn đơn chỉ được tổng hợp từ các kiện và quy tắc hoàn tất đơn đã xác định.

## 6. Sản phẩm mẫu: giao một kiện, tiền tới trước ảnh

### 6.1. Dữ kiện độc lập của ví dụ

Ca giao sáng có các dữ kiện sau; mọi thời điểm cùng một ngày và cùng múi giờ vận hành:

| Đối tượng | Dữ kiện |
|---|---|
| Đơn hàng | DH-041, tổng COD theo yêu cầu hiện hành là 500.000 đồng |
| Vận đơn | VD-880, bao phủ hai kiện K01 và K02 |
| Phân bổ được duyệt | K01: 320.000 đồng; K02: 180.000 đồng; không có phí thu thêm |
| Chính sách | Cho phép giao một phần; hồ sơ giao chỉ được chốt khi đủ bằng chứng bắt buộc |
| Phân công | Nhân viên NV-17 nhận cả hai kiện, thực hiện lần giao LG-01 |
| Tiền đầu ca liên quan | 0 đồng; trong ví dụ chưa có khoản thu, nộp hay hoàn tiền mặt nào khác |
| Kết quả hiện trường | K01 giao thành công, thu tiền mặt 320.000 đồng; K02 chưa giao được, không thu tiền |
| Bằng chứng | BC-071 cho K01 thuộc LG-01, gồm một ảnh và một xác nhận nhận hàng bắt buộc |

Phần tiền 180.000 đồng của K02 là số còn phải thu khi giao phần hàng đó theo quy trình sau này. Nó chưa phải tiền NV-17 đã giữ. Nếu có lần giao sau cho K02, lần đó phải có mã riêng, không dùng lại LG-01 để nhập kết quả mới.

### 6.2. Nhật ký hiện trường và thứ tự tiếp nhận

| Thời điểm | Sự việc | Ý nghĩa |
|---|---|---|
| 10:00 | Thiết bị mất kết nối; danh sách phân công và phiên bản COD đã có trên máy | Nhân viên tiếp tục tác nghiệp theo phạm vi ngoại tuyến được cho phép |
| 10:05:10 | Ghi nhận K01 đã giao trong LG-01 | Sự kiện kết quả kiện mang mã SK-101 |
| 10:05:12 | Ghi nhận khoản thu TH-071, tiền mặt 320.000 đồng cho K01 | Sự kiện khoản thu mang mã SK-102; chưa có xác nhận trung tâm |
| 10:05:15 | Lưu đủ thành phần BC-071 trên thiết bị | Tệp còn ở hàng chờ tải lên |
| 10:07 | Ghi nhận K02 giao không thành công trong LG-01, số thực thu 0 đồng | Không tạo khoản thu tiền mặt 180.000 đồng |
| 10:31:10 | Có mạng; máy chủ nhận SK-101 trước | Hồ sơ K01 còn thiếu khoản thu và bằng chứng tại thời điểm này |
| 10:31:13 | Máy chủ tiếp nhận TH-071 và ghi nhận một khoản thực thu 320.000 đồng; phản hồi về thiết bị bị mất | Sổ trung tâm đã có khoản thu nhưng thiết bị còn chờ xác nhận |
| 10:32 | Máy chủ nhận kết quả K02 và mô tả hồ sơ BC-071; tệp ảnh chưa tải đủ | K02 vẫn chưa giao; BC-071 chưa được coi là đủ |
| 10:33 | Thiết bị gửi lại SK-102, vẫn tham chiếu TH-071 với nội dung cũ | Máy chủ trả kết quả khoản đã có, không cộng thêm 320.000 đồng |
| 10:36 | Tải đủ thành phần BC-071 và kiểm tra liên kết đạt | Có thể chuyển sang kiểm tra hoặc chốt hồ sơ theo quy trình |

Giả định ngay sau 10:36, bước kiểm tra nghiệp vụ xác nhận BC-071 đạt và không có ngoại lệ khác. Khi đó:

- K01 được chốt giao thành công với khoản thu 320.000 đồng và bằng chứng BC-071.
- K02 còn chưa giao; toàn đơn ở trạng thái giao một phần theo mô hình ví dụ.
- Tổng thực thu tiền mặt của NV-17 trong phạm vi ví dụ là **320.000 đồng**, không phải 640.000 đồng và cũng không phải 500.000 đồng.
- Số tiền mặt dự kiến phải bàn giao là **320.000 đồng** khi chưa có khoản nộp hoặc hoàn tiền mặt hợp lệ nào khác.
- Còn 180.000 đồng COD gắn với phần hàng chưa giao, không được đưa vào số tiền mặt NV-17 đang giữ.
- Việc đồng bộ xong chưa đóng bảng kê thu hộ. NV-17 còn phải bàn giao tiền và hàng chưa giao theo quy trình.

### 6.3. Kiểm tra bảng kê và chênh lệch

Với tiền mặt trong phạm vi một người, ca và đơn vị tiền xác định:

```text
Tiền mặt dự kiến còn phải bàn giao
= Số dư tiền mặt đầu ca được xác nhận
+ Các khoản thu tiền mặt có hiệu lực trong ca
- Các khoản đã bàn giao được xác nhận
- Các khoản hoàn hoặc chi tiền mặt đã thực hiện và được ghi nhận hợp lệ
```

Không trừ khoản hoàn mới được đề nghị nhưng chưa thực hiện. Không cộng khoản chuyển khoản vào tiền mặt. Nếu doanh nghiệp có khoản chi được phép khác, phải xác định rõ loại khoản và chứng từ, không tự mở rộng công thức bằng một mục “điều chỉnh khác” không có kiểm soát.

Trong ví dụ: `0 + 320.000 - 0 - 0 = 320.000 đồng`.

Nếu thu ngân kiểm đếm chỉ nhận 300.000 đồng, chênh lệch được xác định là:

```text
Chênh lệch = Tiền kiểm đếm thực nhận - Tiền dự kiến bàn giao
           = 300.000 - 320.000
           = -20.000 đồng
```

Dấu âm biểu thị thiếu 20.000 đồng theo quy ước của ví dụ. Hệ thống phải giữ nguyên thực thu đã ghi nhận là 320.000 đồng, ghi nhận bàn giao thực tế và mở ngoại lệ chênh lệch. Không sửa khoản TH-071 xuống 300.000 đồng chỉ để đóng bảng kê. Ảnh giao hàng đầy đủ không giải quyết được chênh lệch kiểm đếm này.

Nếu máy chủ nhận TH-071 sau khi một bảng kê liên quan đã khóa, khoản tới muộn cần vào danh sách đối soát bổ sung hoặc phiên bản điều chỉnh có dấu vết theo chính sách. Không âm thầm thay tổng của chứng từ đã chốt.

### 6.4. Bộ đầu ra hoàn chỉnh và quyết định thiết kế

Sản phẩm BA cho tình huống là bộ quy tắc tiếp nhận, dòng đối soát bảng kê và tiêu chí nghiệm thu ở mục 8, không chỉ là thông báo “gửi thành công”. Với các dữ kiện ở trên, bảng quyết định áp dụng như sau:

| Quy tắc | Điều kiện quan sát được | Quyết định đối với tiền | Quyết định đối với hồ sơ giao và việc tiếp theo |
|---|---|---|---|
| QĐ01 | TH-071 lần đầu hợp lệ; bằng chứng chưa đủ | Tiếp nhận 320.000 đồng đúng NV-17, K01, LG-01 | K01 khai báo đã giao, hồ sơ chờ bằng chứng; K02 giữ kết quả chưa giao |
| QĐ02 | SK-102 tới lại, TH-071 và nội dung bất biến khớp | Trả kết quả đã tiếp nhận, tổng vẫn 320.000 đồng | Thiết bị xóa trạng thái chưa biết kết quả của mục này sau xác nhận; không tạo khoản mới |
| QĐ03 | BC-071 tải đủ, đúng K01/LG-01 và kiểm tra nghiệp vụ đạt | Không phát sinh thêm tiền | Chốt hồ sơ K01; toàn đơn vẫn giao một phần vì K02 chưa giao |
| QĐ04 | Cùng TH-071 nhưng một nội dung bất biến khác | Không tự áp dụng số mới, không cộng thêm như khoản độc lập | Giữ khoản gốc và yêu cầu xác minh có người phụ trách; kết quả xác minh hoặc điều chỉnh phải liên kết khoản gốc |
| QĐ05 | Thu ngân kiểm đếm 300.000 đồng, chưa có nộp hoặc hoàn trước đó | Giữ thực thu 320.000 đồng; ghi thực nhận 300.000 đồng, thiếu 20.000 đồng | Mở ngoại lệ bàn giao cho COD và giám sát; không coi đủ bằng chứng là đã cân tiền |

Dòng kết quả cuối của ca kiểm đếm thiếu, sau khi BC-071 đạt:

| Phạm vi | Khoản thu duy nhất | Phân bổ | Hồ sơ giao | Dự kiến bàn giao | Thực nhận | Chênh lệch | Trạng thái đối soát |
|---|---|---|---|---:|---:|---:|---|
| NV-17, LG-01, VD-880, VND | TH-071: 320.000 | K01: 320.000; K02: 0 thực thu | K01 đã chốt; K02 chưa giao; đơn giao một phần | 320.000 | 300.000 | -20.000 | Có chênh lệch, chưa đóng ngoại lệ |

Bốn lựa chọn thiết kế cần giải thích cho vận hành:

1. **Giữ mã khoản thu ổn định, không lấy số lần gửi làm số lần thu.** Nhờ đó phản hồi bị mất ở 10:31:13 không làm NV-17 phải kê khai 640.000 đồng khi thiết bị gửi lại lúc 10:33. Mã sự kiện vẫn giúp tra cứu từng thông điệp, nhưng chỉ TH-071 tạo hiệu lực khoản thu gốc.
2. **Tách bằng chứng và tiền thành hai tiến độ.** Thu ngân thấy trách nhiệm 320.000 đồng ngay khi TH-071 được tiếp nhận, còn điều phối chưa chốt hồ sơ K01 trước khi BC-071 đủ và đạt. Tải lại ảnh không chạm vào tổng thực thu.
3. **Giữ liên kết theo kiện và lần giao ngay từ lúc ghi nhận.** BC-071 không được tự chuyển sang K02 hay lần giao mới; 180.000 đồng còn phải thu của K02 không bị nhầm thành tiền mặt NV-17 đang giữ.
4. **Tách sai lệch bàn giao khỏi sai lệch ghi nhận.** Thiếu 20.000 đồng là ngoại lệ kiểm đếm; chỉ có hồ sơ điều chỉnh được duyệt và có căn cứ mới thay đổi hiệu lực sổ theo quy trình, không sửa lịch sử hiện trường để cân số.

Nhánh biên bổ sung: nếu tới hạn hoàn thiện mà BC-071 vẫn thiếu xác nhận nhận hàng, giữ khoản thu 320.000 đồng trong trách nhiệm NV-17, chưa chốt hồ sơ K01 và giao giám sát xác minh theo hạn của doanh nghiệp. Nếu khoản thu tới sau khi bảng kê khóa, dùng đối soát bổ sung có tham chiếu như mục 6.3, không sửa âm thầm bảng kê gốc.

## 7. Ngoại lệ phải có kết quả xử lý rõ ràng

| Tình huống | Cách phản ánh cần có | Việc không được làm |
|---|---|---|
| Cùng khoản thu gửi lại, nội dung khớp | Trả kết quả đã có; tiền chỉ có một hiệu lực | Ghi thêm tiền theo số lần truyền |
| Cùng mã khoản thu nhưng số tiền khác | Ghi nhận xung đột; giữ bản đã có và thông tin mới để xác minh | Ghi đè theo bản tới sau |
| Ảnh tới trước bản ghi lần giao | Giữ tham chiếu chờ liên kết, theo dõi thời hạn và người xử lý | Gắn vào lần giao mới nhất theo vận đơn |
| Bản ghi tiền tới trước ảnh | Hiển thị khoản thu đã tiếp nhận, hồ sơ còn thiếu bằng chứng | Coi là chưa thu hoặc coi hồ sơ đã đủ |
| Mất xác nhận sau khi máy chủ đã nhận tiền | Cho gửi lại cùng định danh và tra cứu kết quả cũ | Buộc nhân viên tạo khoản thu mới |
| Tệp tải thiếu hoặc không đọc được | Đánh dấu thành phần lỗi, yêu cầu gửi lại đúng phần | Đánh dấu đủ chỉ dựa vào tên tệp |
| Thiếu phân bổ COD khi giao một phần | Chuyển xử lý theo quyền hạn và chính sách giao một phần | Chia tổng COD theo số kiện để tự điền |
| Sự kiện lần giao cũ tới sau lần giao mới | Bổ sung đúng lịch sử, xét hiệu lực theo lần giao | Làm lùi kết quả mới chỉ vì nhận muộn |
| Đã chuyển ca hoặc đổi người giữ kiện | Giữ người ghi nhận ban đầu; đối chiếu bàn giao và trách nhiệm | Tự gán khoản tiền cho người đang được phân công hiện tại |
| Tiền không dùng tiền mặt chưa được nguồn có thẩm quyền xác nhận | Phân biệt khai báo đã thanh toán với xác nhận thanh toán | Dùng ảnh tải lên thay xác nhận thanh toán |
| Thiết bị hỏng trước khi tải đủ dữ liệu | Lập hồ sơ thiếu dữ liệu, dùng chứng từ hợp lệ còn có và phân công xác minh | Tự giả định chưa thu, hoặc tự tái tạo bằng chứng |

Mỗi ngoại lệ nên có đối tượng bị ảnh hưởng, thời điểm phát hiện, mức ảnh hưởng tới giao hàng và tiền, người hoặc nhóm chịu trách nhiệm, hạn xử lý theo chính sách và tiêu chí đóng. Không để tất cả lỗi nằm dưới thông báo “đồng bộ thất bại, thử lại” mà không biết khoản nào đã vào sổ.

Trách nhiệm thường cần tách như sau:

- **Nhân viên giao nhận:** giữ dữ liệu chờ xác nhận, kiểm tra danh sách còn thiếu, kê khai đúng tiền thực thu và bổ sung hồ sơ trong phạm vi được phép.
- **Điều phối hoặc giám sát giao nhận:** xác minh lần giao, việc giao một phần, kiện chưa giao và các hồ sơ kết quả mâu thuẫn.
- **Thu ngân hoặc bộ phận COD:** đối soát khoản thu, bảng kê, tiền thực nhận và hồ sơ điều chỉnh; không tự sửa kết quả hiện trường để cân sổ.
- **Bộ phận vận hành hệ thống:** phân biệt sự cố truyền dữ liệu với lỗi nghiệp vụ, hỗ trợ khôi phục tiếp nhận mà không tạo thêm hiệu lực tiền.

Các quyền cụ thể do doanh nghiệp quyết định. Một thao tác sửa tiền hoặc chấp nhận hồ sơ thiếu phải có lý do, thẩm quyền và lịch sử; quyền gửi lại dữ liệu không đồng nghĩa với quyền sửa số tiền đã tiếp nhận.

## 8. Tiêu chí nghiệm thu nhìn từ nghiệp vụ

Các tiêu chí dưới đây dùng cùng mô hình và chính sách của tình huống, trừ khi một tiêu chí nêu khác. Khi đưa vào dự án, thay thời hạn và vai trò giả định bằng quyết định đã được doanh nghiệp phê duyệt.

| Mã | Cho trước và khi thực hiện | Kết quả phải quan sát được |
|---|---|---|
| NT01 | TH-071 đã được máy chủ tiếp nhận; thiết bị mất phản hồi rồi gửi lại cùng định danh và nội dung | Tổng thực thu vẫn là 320.000 đồng; thiết bị nhận được kết quả tiếp nhận; tra được các lần truyền và cùng một khoản thu |
| NT02 | K01 đã có kết quả giao, TH-071 đã nhận nhưng BC-071 chưa tải đủ | Màn hình thể hiện tiền đã ghi nhận và bằng chứng còn thiếu; chưa chốt hồ sơ giao theo chính sách ví dụ |
| NT03 | Các thành phần BC-071 tải đủ, đúng liên kết và kiểm tra nghiệp vụ đạt | Hồ sơ K01 đủ điều kiện chốt; không tạo thêm khoản thu trong bước hoàn thiện bằng chứng |
| NT04 | Một thành phần BC-071 tải lỗi, phần khác đã nhận | Chỉ phần thiếu hoặc lỗi còn chờ; người dùng thấy chính xác thành phần cần xử lý; trạng thái “đủ bằng chứng” chưa xuất hiện |
| NT05 | Cùng TH-071 được gửi tới với số tiền khác 320.000 đồng | Hệ thống báo xung đột có thể tra cứu; không ghi đè khoản gốc và không cộng khoản mới vào tổng như một khoản thu độc lập |
| NT06 | K01 được giao, K02 chưa giao trong LG-01 với phân bổ được duyệt như ví dụ | Đơn hiển thị giao một phần; thực thu 320.000 đồng; K02 còn nghĩa vụ giao và thu 180.000 đồng nhưng không làm tăng tiền mặt đang giữ |
| NT07 | Có kết quả không thành công của L01 tới muộn sau khi L02 đã giao thành công hợp lệ | Lịch sử L01 được bổ sung; kết quả L02 không bị lùi do thứ tự tiếp nhận; tiền và bằng chứng vẫn gắn đúng lần giao |
| NT08 | Thiết bị gửi số thực thu theo phiên bản COD cũ, khác số phải thu cần áp dụng | Lưu được giá trị thực tế và phiên bản nguồn; tạo ngoại lệ theo quy tắc; không tự sửa lịch sử thành đã thu đúng số mới |
| NT09 | Mạng ngắt giữa đợt có nhiều khoản, chỉ một phần có xác nhận | Thiết bị phân biệt từng mục đã xác nhận và chưa biết kết quả; khi kết nối lại không mất khoản và không tính lặp khoản đã tiếp nhận |
| NT10 | Ca chỉ có khoản tiền mặt TH-071, chưa nộp hoặc hoàn tiền; thu ngân kiểm đếm 300.000 đồng | Dự kiến bàn giao 320.000 đồng, thiếu 20.000 đồng; hồ sơ chênh lệch được mở; TH-071 không bị sửa xuống 300.000 đồng |
| NT11 | Một bằng chứng mang mã lần giao không tồn tại hoặc không khớp kiện | Chờ liên kết hoặc xử lý ngoại lệ có thông báo; không tự gắn sang một hồ sơ gần giống |
| NT12 | Khoản thu hợp lệ tới muộn sau khi bảng kê liên quan đã khóa | Có quy trình đối soát bổ sung hoặc điều chỉnh có tham chiếu; tổng chứng từ đã khóa không bị đổi âm thầm |

Nên nghiệm thu cả màn hình của người giao, danh sách hồ sơ thiếu bằng chứng, sổ theo dõi COD và bảng kê bàn giao. Chỉ xem thông báo “đồng bộ thành công” trên điện thoại không đủ chứng minh các quy tắc trên đã được thực hiện.

Nhật ký phục vụ nghiệm thu cần nối được mã sự kiện, mã khoản thu, mã lần giao và mã bằng chứng; có kết quả tiếp nhận và lý do ngoại lệ. Không yêu cầu đưa toàn bộ ảnh hoặc dữ liệu cá nhân vào nhật ký chung để đạt khả năng truy vết.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Mỗi lần bấm gửi lại đều thêm một dòng tiền có hiệu lực | Nhầm lần truyền với lần thu; bảng kê và trách nhiệm tiền bị nhân lên | Sai: ba lần gửi 180.000 thành 540.000. Đúng: tra cùng mã khoản thu và nội dung bất biến, trả kết quả cũ, giữ tổng 180.000; nội dung khác phải vào xung đột |
| Hồ sơ ảnh có tên tệp là được đánh dấu đủ và chốt giao | Nhầm mô tả hồ sơ với tệp đã nhận, hoặc bỏ qua kiểm tra nghiệp vụ; chứng từ không dùng được khi cần xác minh | Kiểm tra từng thành phần bắt buộc, liên kết kiện/lần giao và kết quả kiểm tra; thiếu một thành phần thì hiển thị chính xác phần còn thiếu, không chốt theo chính sách ví dụ |
| Ảnh tới muộn được gắn vào lần giao đang mới nhất; kết quả cũ tới muộn làm lùi kết quả mới | Dùng thứ tự tiếp nhận thay quan hệ nghiệp vụ; sai bằng chứng và sai trách nhiệm bàn giao | Khóa phạm vi bằng mã kiện/lần giao ghi từ nguồn; bổ sung đúng lịch sử lần cũ; không khớp thì chờ liên kết hoặc chuyển giám sát xác minh |
| Tổng COD đơn hoặc khoản chuyển khoản được cộng vào tiền mặt nhân viên phải nộp | Bỏ qua phần chưa giao và phương thức thanh toán; thu ngân yêu cầu nộp cả tiền không ở trong tay nhân viên | Dùng các khoản thực thu tiền mặt có hiệu lực trong đúng ca; tách phần chưa thu, khoản thanh toán không dùng tiền mặt và khoản hoàn chưa thực hiện |
| Sửa thực thu xuống bằng số kiểm đếm để đóng bảng kê | Gộp việc thu từ người nhận với bàn giao về quỹ; làm mất dấu vết thiếu tiền | Giữ thực thu gốc, ghi tiền thực nhận riêng, tính chênh lệch theo quy ước và mở hồ sơ có người xử lý; điều chỉnh chỉ qua nghiệp vụ có căn cứ và thẩm quyền |
| Xóa hàng chờ ngay khi có mạng hoặc khi nhấn gửi | Nhầm gửi đi với đã được tiếp nhận; mất dữ liệu hoặc không biết mục nào đã vào sổ | Chỉ đổi trạng thái từng mục sau xác nhận tra được; giữ mục chưa biết kết quả để gửi lại an toàn, dọn dữ liệu theo chính sách lưu giữ sau tiếp nhận |
| Khoản tới muộn tự sửa tổng bảng kê đã khóa | Không phân biệt sổ tiếp nhận với chứng từ đã chốt; bản đã bàn giao không còn đối chiếu được | Đưa vào bảng đối soát bổ sung hoặc phiên bản điều chỉnh được duyệt, tham chiếu khoản gốc và bảng kê gốc; giữ nguyên lịch sử chứng từ |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, dùng VND và dữ kiện giả định riêng; không cộng tiền giữa các bài. Trong phạm vi dữ kiện từng bài, chỉ rõ khoản nào đã thực thu và trách nhiệm còn mở; chỉ kết luận tình trạng bằng chứng khi đề bài cung cấp đủ thông tin.

### Bài 1. Phân loại tiền trước khi tính bảng kê

**Đầu vào:** Ca của NV-21 có số dư tiền mặt đầu ca được xác nhận 50.000 đồng; TH-201 thu tiền mặt 150.000 đồng; TH-202 thu tiền mặt 230.000 đồng. Một khoản 90.000 đồng được nguồn thanh toán không dùng tiền mặt xác nhận. NV-21 đã bàn giao tiền mặt 100.000 đồng có xác nhận. Đề nghị hoàn 20.000 đồng chưa được thực hiện; không có dòng tiền nào khác.

**Yêu cầu đầu ra:** Lập bảng phân loại sáu dòng đầu vào theo tác động tăng, giảm hoặc không đổi tiền mặt; tính tiền mặt dự kiến còn phải bàn giao và giải thích cách xử lý đề nghị hoàn.

### Bài 2. Mất phản hồi và bằng chứng tải dở

**Đầu vào:** NV-22 giao kiện K21 của VD-902 trong LG-21; số phải thu và thực thu tiền mặt đều là 180.000 đồng. Máy chủ đã tiếp nhận TH-211 rồi thiết bị mất phản hồi. Thiết bị gửi lại hai lần, giữ nguyên mã khoản thu và mọi nội dung bất biến. BC-211 cần hai thành phần nhưng mới nhận được một; chính sách yêu cầu đủ và đạt bằng chứng mới chốt giao. Sau đó một thông điệp tham chiếu cùng TH-211 lại khai số thực thu 200.000 đồng. Ca không có số dư đầu, khoản thu khác, bàn giao hoặc hoàn.

**Yêu cầu đầu ra:** Nêu kết quả tiếp nhận hai lần gửi lại, tổng thực thu có hiệu lực, trạng thái hồ sơ giao, cách xử lý thông điệp khác số tiền và hai điều kiện để mục chờ trên thiết bị được kết thúc đúng.

### Bài 3. Sự kiện cũ và khoản tiền tới sau bảng kê khóa

**Đầu vào:** Kiện K31 của VD-903 có LG-31 không thành công vào ngày D, không thu tiền. Ngày D+1, LG-32 đã giao thành công hợp lệ, thu tiền mặt TH-321 là 210.000 đồng và có BC-321 đúng LG-32 đã đạt. Kết quả giao LG-32 đã được trung tâm xác nhận. Ca NV-23 đã khóa BK-32 với các khoản tiền mặt khác là 490.000 đồng trước khi TH-321 được tiếp nhận. Sau đó kết quả không thành công của LG-31 mới tới. Không có điều chỉnh được duyệt nào khác.

**Yêu cầu đầu ra:** Lập bốn quyết định cho kết quả hiện hành của kiện, liên kết bằng chứng, bảng kê gốc và khoản tới muộn. Nêu tổng thực thu của phạm vi ca sau khi tiếp nhận đủ, nhóm xử lý và hai tiêu chí đóng ngoại lệ khoản tới muộn. Không tự giả định BK-32 đã được nộp tiền hay đã cân quỹ.

### Bài 4. Thiết kế bộ quy tắc cho giao một phần có thiếu tiền

**Đầu vào:** DH-404 có VD-904 gồm K41, K42, K43; phân bổ COD được duyệt lần lượt 120.000, 200.000, 80.000 đồng, không phí thêm. Cho phép giao một phần. NV-24 thực hiện LG-41, giao được K41 và K43, K42 không giao được; khoản TH-411 thực thu tiền mặt 200.000 đồng bao phủ K41 và K43. BC-411 cho K41 đã đủ và đạt, BC-413 cho K43 mới có một trong hai thành phần bắt buộc. Chỉ chốt hồ sơ kiện khi bằng chứng đủ và đạt. Không có số dư đầu, khoản thu khác, bàn giao hoặc hoàn trước đó. Thu ngân kiểm đếm nhận 190.000 đồng.

**Yêu cầu đầu ra:** Lập bảng trạng thái từng kiện và phân bổ thực thu; tính tiền dự kiến bàn giao, chênh lệch theo quy ước thực nhận trừ dự kiến và COD chưa thu. Viết ba tiêu chí Cho trước–Khi–Thì cho tiếp nhận TH-411, hoàn thiện BC-413 và kiểm đếm thiếu; chỉ rõ ai xử lý hai việc còn mở mà không sửa lịch sử thực thu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Sáu dòng phân loại gồm:

| Dòng đầu vào | Tác động tiền mặt trong ca | Lý do |
|---|---:|---|
| Số dư đầu ca | +50.000 | Tiền mặt đầu kỳ đã được xác nhận |
| TH-201 | +150.000 | Khoản thực thu tiền mặt |
| TH-202 | +230.000 | Khoản thực thu tiền mặt |
| Thanh toán không dùng tiền mặt | 0 | Không tăng tiền mặt người giao đang giữ |
| Bàn giao được xác nhận | -100.000 | Tiền đã chuyển khỏi trách nhiệm giữ tiền theo biên nhận |
| Đề nghị hoàn chưa thực hiện | 0 | Chưa có dòng tiền chi thực tế hợp lệ |

Tiền mặt dự kiến còn phải bàn giao = 50.000 + 150.000 + 230.000 - 100.000 = **330.000 đồng**. Giữ đề nghị hoàn ở trạng thái chờ; chỉ khi hoàn đã thực hiện và được ghi nhận hợp lệ mới trừ theo đúng ca và trách nhiệm liên quan.

**Bài 2.** Hai lần gửi lại đều trả kết quả khoản đã có, không tạo thêm hiệu lực tiền; tổng thực thu vẫn **180.000 đồng**. Khoản thu đã tiếp nhận, bằng chứng còn thiếu một thành phần và hồ sơ giao chưa được chốt. Thông điệp 200.000 đồng phải thành xung đột tham chiếu TH-211; giữ khoản gốc 180.000 đồng, không cộng thêm 200.000 đồng và không ghi đè. Hai điều kiện kết thúc đúng mục khoản thu là: nhận được kết quả tiếp nhận tra được về TH-211; kết quả đó khớp phạm vi và nội dung bất biến đã gửi. Hàng chờ bằng chứng là mục riêng, chỉ hoàn thành khi đủ xác nhận tiếp nhận các thành phần; việc dọn tệp theo chính sách lưu giữ, không chỉ vì khoản tiền hết chờ.

**Bài 3.** Giữ kết quả hiện hành là LG-32 giao thành công; bổ sung lịch sử LG-31 không thành công, không đảo kết quả chỉ vì nhận muộn. BC-321 giữ liên kết K31/LG-32. BK-32 gốc vẫn **490.000 đồng**, còn TH-321 **210.000 đồng** đi qua đối soát bổ sung hoặc phiên bản điều chỉnh có dấu vết theo chính sách. Tổng thực thu đã biết của ca là **700.000 đồng**, đây không phải quyền âm thầm sửa bảng kê gốc hay kết luận ca đã cân quỹ. Bộ phận COD xử lý khoản bổ sung; giám sát xác minh phạm vi lần giao khi cần. Hai tiêu chí đóng: (1) TH-321 có đúng một hiệu lực và liên kết tra được tới hồ sơ bổ sung/điều chỉnh cùng BK-32; (2) người có thẩm quyền đã xác nhận cách đưa khoản vào đối soát và mọi chênh lệch phát sinh có kết quả xử lý theo quy trình. Chưa có dữ kiện bàn giao thực tế nên không được tự đánh dấu tiền đã nộp hoặc quỹ khớp.

**Bài 4.** Bảng kết quả:

| Kiện | Kết quả và hồ sơ | Phân bổ TH-411 thực thu | COD chưa thu |
|---|---|---:|---:|
| K41 | Đã giao, đủ điều kiện chốt theo BC-411 đạt | 120.000 | 0 |
| K42 | Không giao được, còn phải xử lý hàng/lần giao sau | 0 | 200.000 |
| K43 | Khai báo đã giao, hồ sơ chờ đủ BC-413 | 80.000 | 0 |

Tổng phân bổ = 120.000 + 80.000 = **200.000 đồng**, chỉ là chi tiết của một TH-411, không cộng thêm một lần vào tổng. Toàn đơn giao một phần; COD chưa thu **200.000 đồng** thuộc K42. Tiền dự kiến bàn giao **200.000 đồng**; thực nhận **190.000 đồng**; chênh lệch **-10.000 đồng**, tức thiếu 10.000 đồng. Không coi 80.000 đồng của K43 là chưa thu chỉ vì bằng chứng đang thiếu.

- **Cho trước** TH-411 hợp lệ bao phủ K41/K43 theo phân bổ được duyệt, **khi** tiếp nhận lần đầu hoặc tiếp nhận lại nội dung khớp, **thì** tổng có hiệu lực là 200.000 đồng, phân bổ 120.000/80.000 và COD K42 không tăng tiền mặt.
- **Cho trước** khoản thu đã tiếp nhận, BC-413 còn thiếu một thành phần, **khi** thành phần còn lại nhận đủ, đúng K43/LG-41 và kiểm tra nghiệp vụ đạt, **thì** hồ sơ K43 được chốt nhưng tổng thực thu không đổi; K42 vẫn chưa giao.
- **Cho trước** dự kiến bàn giao 200.000 đồng và không có dòng tiền khác, **khi** thu ngân xác nhận kiểm đếm 190.000 đồng, **thì** ghi thực nhận riêng, báo thiếu 10.000 đồng và mở ngoại lệ; TH-411 vẫn 200.000 đồng.

Giám sát giao nhận phối hợp NV-24 hoàn thiện BC-413 bằng dữ liệu hợp lệ; thu ngân/COD và người có trách nhiệm giữ tiền xử lý thiếu 10.000 đồng theo thẩm quyền. Hai việc có tiêu chí đóng riêng, không dùng việc hoàn thiện ảnh để xóa chênh lệch tiền.

</details>

## Câu hỏi tự kiểm tra

### Tự xử lý trước khi đối chiếu

Dùng lại ca của NV-17, giả định không có nghiệp vụ tiền mặt nào khác:

1. Lúc 10:34, TH-071 đã được tiếp nhận và xác nhận lại cho thiết bị, nhưng ảnh BC-071 chưa tải đủ. Cần hiển thị thế nào để không nhầm tiền với tiến độ hồ sơ?
2. Sau khi hồ sơ K01 đạt, quản lý thấy tổng COD của đơn là 500.000 đồng. Có được đưa 500.000 đồng vào số tiền mặt NV-17 phải nộp không? Vì sao?
3. Thiết bị gửi lại một thông điệp khác nhưng vẫn tham chiếu TH-071, nội dung khoản thu không đổi. Điều kiện nào cần kiểm tra trước khi quyết định không tạo thêm hiệu lực tiền?
4. Thu ngân nhận 300.000 đồng sau khi hồ sơ đã đầy đủ. Cần ghi nhận số nào là thực thu, số nào là thực bàn giao và số nào là chênh lệch?
5. Nếu bổ sung một lần giao mới cho K02 vào ngày sau, BC-071 có được tự chuyển sang lần giao đó để làm đủ bằng chứng không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Hiển thị khoản tiền mặt 320.000 đồng đã được hệ thống tiếp nhận; hồ sơ bằng chứng còn thiếu và hồ sơ giao chưa được chốt theo chính sách ví dụ. Không hiển thị “chưa thu”.
2. Không. 180.000 đồng còn lại thuộc kiện chưa giao và chưa thực thu. Tiền mặt dự kiến bàn giao của ca vẫn là 320.000 đồng khi chưa có khoản nộp hoặc hoàn hợp lệ khác.
3. Kiểm tra cùng mã khoản thu, cùng phạm vi kiện và lần giao, số tiền, đơn vị tiền và các nội dung nghiệp vụ bất biến liên quan. Không chỉ kiểm tra mã thông điệp. Bất đồng nội dung phải thành xung đột, không phải lần gửi lại thành công thông thường.
4. Thực thu đã ghi nhận là 320.000 đồng; thực bàn giao được kiểm đếm là 300.000 đồng; chênh lệch theo quy ước “thực nhận trừ dự kiến” là -20.000 đồng. Hồ sơ chênh lệch phải được xử lý riêng.
5. Không. BC-071 thuộc K01 trong LG-01. Lần giao mới của K02 phải có hồ sơ và bằng chứng đúng phạm vi, không lấy bằng chứng kiện khác để hoàn thiện.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận mô hình đơn, vận đơn, kiện và lần giao; mọi khoản thu và bằng chứng đều truy được đúng phạm vi, không gắn theo “lần mới nhất”.
- [ ] Kiểm tra số tiền phải thu kèm phiên bản, thực thu, đơn vị tiền, phương thức và người chịu trách nhiệm được lưu tách biệt.
- [ ] Gửi lại khoản đã nhận với nội dung khớp sau mất phản hồi không làm tăng tổng tiền; thiết bị nhận được xác nhận tra cứu đúng khoản.
- [ ] Cùng mã khoản thu nhưng khác nội dung bất biến được đưa vào xung đột; không ghi đè và không tạo thêm tiền tự động.
- [ ] Nhận tiền trước ảnh vẫn hiển thị tiền đã tiếp nhận, bằng chứng thiếu; tải đủ ảnh không tự phát sinh khoản thu khác.
- [ ] Hồ sơ chỉ đủ điều kiện chốt khi đủ từng thành phần bắt buộc, đúng kiện/lần giao và đạt kiểm tra nghiệp vụ theo chính sách.
- [ ] Sự kiện lần giao cũ tới muộn được ghi đúng lịch sử, không tự đảo kết quả lần giao mới; thiếu liên kết có người xử lý.
- [ ] Giao một phần có phân bổ COD được duyệt; tổng phân bổ khớp khoản thu và phần chưa giao không bị cộng vào tiền mặt đang giữ.
- [ ] Bảng kê tiền mặt loại khoản thanh toán không dùng tiền mặt và khoản hoàn chưa thực hiện; bàn giao được xác nhận mới làm giảm tiền dự kiến còn giữ.
- [ ] Kiểm đếm lệch tạo hồ sơ chênh lệch riêng, giữ nguyên thực thu; khoản tới sau khi khóa bảng kê có đối soát bổ sung tra được.
- [ ] Đợt đồng bộ thành công một phần có kết quả theo từng mục; dữ liệu chưa xác nhận không bị dọn mất và việc lưu giữ có giới hạn theo chính sách.
- [ ] Quyền xem bằng chứng và nhật ký chỉ đủ cho công việc; ngoại lệ có người phụ trách, thời hạn và tiêu chí đóng, không đưa ảnh cá nhân vào nhật ký chung.

## Tổng kết

**Điểm chốt:** Đồng bộ tốt không phải làm mọi màn hình cùng hiện màu xanh. Đó là bảo toàn từng việc giao nhận và từng khoản thực thu, biết rõ bằng chứng còn thiếu ở đâu, xử lý được gửi lại và sai thứ tự, đồng thời giữ nguyên dấu vết để bàn giao và đối soát tiền đúng trách nhiệm.

## Tài liệu tham khảo

- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu chuẩn chia sẻ sự kiện truy xuất nguồn gốc, đối tượng, thời gian sự kiện và ngữ cảnh nghiệp vụ để thiết kế liên kết kiện, bàn giao và lịch sử. Đây là khung tham chiếu sự kiện, không phải quy tắc kế toán COD hay chính sách chốt giao của doanh nghiệp.
- [RFC Editor — RFC 9110, HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra cứu mục 9.2.2 về tính lặp an toàn và phạm vi gửi lại yêu cầu; dùng để trao đổi với đội kỹ thuật về mất phản hồi. Tính chất của phương thức HTTP không tự bảo đảm một khoản thu chỉ được tính một lần; quy tắc mã khoản thu và hiệu lực nghiệp vụ vẫn cần được đặc tả riêng.
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): Tra cứu hàng chờ ghi, đồng bộ lại khi có mạng và xử lý xung đột để xác định trạng thái thiết bị cần hiển thị cho người giao. Chỉ dùng phần có tác động đến bảo toàn dữ liệu và thao tác vận hành, không lấy tài liệu kỹ thuật thay quy trình phê duyệt tiền và bằng chứng.
