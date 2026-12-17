# Xử lý mất kết nối khi hệ thống đã tạo đơn nhưng khách chưa nhận kết quả

> **Trọng tâm bài học:** Khôi phục kết quả của đúng lần xác nhận mua khi phản hồi bị mất, đối chiếu riêng đơn, giữ tồn, ưu đãi và tiền. **Nguyên tắc cốt lõi:** Mất kết nối không chứng minh thất bại nghiệp vụ; tiếp tục cùng ý định và kiểm tra bằng chứng hiện tại, không tạo thêm cam kết hoặc tác động để thay cho kết quả chưa lấy được.

## Mục tiêu học tập

- Phân biệt lỗi truyền phản hồi với quyết định chấp nhận đơn và kết quả thanh toán bằng nguồn bằng chứng tương ứng.
- Thiết kế ma trận phục hồi cho cùng ý định, dữ kiện không khớp, đang xử lý và thiếu bằng chứng có thẩm quyền.
- Kiểm chứng từng sổ đơn–tồn–ưu đãi–tiền sau nhiều lần gửi lại, không chỉ đếm số đơn.
- Tính và trình bày tổng chấp nhận, khoản thu, hoàn từng phần và thu ròng mà không dùng giá hiện tại thay phân bổ gốc.
- Đặc tả hành động an toàn khi đơn đã hủy, tiền đến muộn hoặc cơ chế lưu khóa ngắn hạn hết hiệu lực.

## 1. Khoảng trống giữa “đã tạo đơn” và “khách biết đã tạo đơn”

Khách bấm xác nhận mua. Hệ thống chấp nhận yêu cầu, tạo đơn, ghi nhận phần hàng giữ chỗ và quyền dùng mã ưu đãi. Ngay trước khi kết quả quay về điện thoại, kết nối bị ngắt. Màn hình vẫn quay hoặc hiện “Không thể kết nối”. Khách không thấy mã đơn, nhưng trong hệ thống đã có một cam kết mua hợp lệ.

Nếu màn hình coi lỗi kết nối là thất bại đặt hàng rồi tạo một lần mua mới, khách có thể nhận hai đơn, bị giữ hàng hai lần hoặc có hai lần khởi tạo thanh toán. Nếu màn hình tự tuyên bố thành công mà chưa có bằng chứng, khách lại tin mình đã mua được sản phẩm cuối dù yêu cầu chưa được chấp nhận. Cả hai đều sai vì **kết quả truyền tin không đồng nhất với kết quả nghiệp vụ**.

Bài này tập trung vào khoảng trống sau khi kết quả tạo đơn có thể đã được chốt nhưng người gửi chưa biết. Mục đích không phải tìm một mã lỗi mạng để kết luận thay nghiệp vụ. Mục đích là xác định cách tiếp tục cùng một ý định mua, lấy lại bằng chứng đúng và không phát sinh thêm tác động.

Tình huống “hệ thống đã tạo đơn” cũng cần làm rõ. Một mã tạm được cấp khi tiếp nhận chưa chắc là đơn đã được chấp nhận. Trong bài, khi nói **đã tạo đơn thành công**, đó là đơn đã vượt ranh giới chấp nhận được quy định cho mô hình bán hàng đang xét, không chỉ là một dòng dữ liệu nháp.

Các nguyên tắc xuyên suốt:

- Giữ nguyên danh tính lần xác nhận mua khi chỉ đang lấy lại kết quả bị mất.
- Không dùng việc khách chưa nhìn thấy kết quả để tạo thêm đơn, giữ tồn, dùng mã hay thu tiền.
- Không dùng hết thời gian chờ của giao diện để tuyên bố hệ thống chưa tạo đơn.
- Trả kết quả về đúng đơn, đúng phiên bản dữ kiện và đúng người có quyền xem.
- Phân biệt kết quả tạo đơn ban đầu với trạng thái hiện tại của đơn và các giao dịch liên quan.

## 2. Tách bốn kết quả thường bị trộn lẫn

### 2.1. Một lần mua đi qua nhiều đối tượng

| Đối tượng | Câu hỏi nó trả lời | Ví dụ bằng chứng | Điều không được suy ra chỉ từ đối tượng này |
| :--- | :--- | :--- | :--- |
| Lần xác nhận mua | Khách đang xác nhận ý định nào, với dữ kiện nào? | `K-826`, bản xác nhận `Q7`, chủ thể và phạm vi cửa hàng | Đã giữ được hàng hoặc đã thu tiền |
| Kết quả tạo đơn | Ý định đó được chấp nhận hay từ chối? | Quyết định gắn `K-826 → O-826` | Khoản thanh toán đã thành công |
| Giao dịch thanh toán | Đã khởi tạo, ủy quyền, thu hoặc hoàn bao nhiêu? | `PAY-826`, khoản thu `CH-826` | Khách đã nhận được trang xác nhận |
| Lần gửi phản hồi/thông báo | Kết quả có được gửi tới kênh đó không? | Phản hồi bị mất; email đang gửi lại | Đơn chưa tồn tại hoặc phải tạo lại |

Một thông báo “gửi email thất bại” không phải “tạo đơn thất bại”. Một khoản thu thành công không tự chứng minh khách có quyền được giao hàng nếu đơn không vượt cửa chấp nhận đã thỏa thuận. Phải giữ mối liên kết giữa các đối tượng để giải thích được toàn bộ diễn tiến.

### 2.2. “Không biết” là nhận thức, không phải một trạng thái kinh doanh thay thế

Có ít nhất ba mức chưa biết:

1. **Khách chưa biết:** hệ thống đã chốt rõ `O-826`, chỉ phản hồi cuối không tới máy khách. Có thể lấy lại cùng kết quả.
2. **Điểm tiếp nhận chưa biết:** yêu cầu đã được chuyển đi nhưng điểm đó chưa có kết quả có thẩm quyền. Cần truy vấn hoặc chờ phục hồi, không tự đặt thêm.
3. **Nội bộ còn ngoại lệ:** có bằng chứng một số tác động đã xảy ra nhưng chưa xác định được quyết định toàn cục theo hợp đồng nghiệp vụ. Cần đối soát, không che bằng nhãn “thất bại, thử lại”.

Phân tích phải ghi rõ **ai chưa biết điều gì**. Trạng thái hiển thị `đang kiểm tra kết quả` có thể đúng cho khách dù trong hệ thống đơn đã được chấp nhận từ trước. Đó là trạng thái của việc tra kết quả, không phải lý do mở lại quyền mua.

## 3. Danh tính nào phải sống qua lần mất kết nối?

### 3.1. Khóa lần xác nhận mua không phải khóa của từng lần truyền

Giả sử khách xác nhận bản báo giá `Q7` bằng khóa `K-826`. Các lần truyền `SEND-1`, `SEND-2`, `SEND-3` có thể khác nhau vì mất sóng hoặc ứng dụng bị đóng, nhưng đều là cùng một ý định mua.

```text
Lần xác nhận mua K-826
  dữ kiện được ràng buộc: Q7, cửa hàng S1, chủ thể C8
  SEND-1: hệ thống chốt O-826; phản hồi không tới khách
  SEND-2: cùng K-826 và Q7; lấy lại kết quả O-826
  SEND-3: cùng K-826 và Q7; vẫn O-826, không tác động mới
```

Nếu mỗi lần truyền sinh một khóa xác nhận mới, hệ thống không còn đủ căn cứ phân biệt gửi lại với mua thêm. Ngược lại, nếu dùng mã giỏ hàng làm khóa vĩnh viễn, khách muốn mua thêm thật sẽ bị chặn sai. Danh tính lần xác nhận cần riêng với giỏ đang chỉnh sửa, phiên đăng nhập, mã đơn và mã giao dịch thanh toán.

### 3.2. Dữ kiện cần ràng buộc

Không nhất thiết mọi triển khai lưu nguyên cùng một dạng dữ liệu, nhưng bản đặc tả phải trả lời được các nhóm sau:

| Nhóm | Nội dung cần xác định | Vì sao quan trọng sau mất kết nối |
| :--- | :--- | :--- |
| Phạm vi | Cửa hàng/người bán, kênh hoặc phạm vi khóa đã công bố | Cùng chuỗi khóa ở nơi khác không trỏ nhầm đơn |
| Chủ thể | Người mua hoặc danh tính mua không đăng nhập được phép tiếp tục | Không để người đoán khóa xem đơn người khác |
| Ý định | Khóa lần xác nhận, thời điểm tiếp nhận và quan hệ các lần gửi | Gửi lại không bị hiểu là lần mua thứ hai |
| Bản xác nhận | Dòng/biến thể/số lượng, địa chỉ hoặc lựa chọn giao, tổng tiền, tiền tệ, ưu đãi và phiên bản liên quan | Kết quả trả lại thuộc đúng điều khách đã xác nhận |
| Quyết định | Được chấp nhận/từ chối/đang xử lý, nguồn quyết định và bằng chứng | Không suy từ việc một danh sách tìm kiếm chưa cập nhật |
| Liên kết tác động | Đơn, giữ tồn, dùng ưu đãi, khởi tạo thanh toán và lần thu thực tế | Kiểm tra một đơn có bị nhân đôi tác động con không |
| Kết quả và hiện tại | Kết quả tạo đơn gốc cùng trạng thái hiện tại có thời điểm | Đơn đã hủy sau đó không bị dựng lại như mới |

Chỉ lưu một cờ `đã xử lý` mà không lưu kết quả hoặc đường truy về kết quả có thẩm quyền sẽ tạo bế tắc: chặn tạo lại nhưng không thể trả lời khách đã mua gì. Chỉ giữ nội dung phản hồi trong bộ nhớ tạm cũng không đủ làm bằng chứng kinh doanh lâu dài nếu bộ nhớ đó hết hạn trước khi khách quay lại.

### 3.3. Khóa không thay quyền truy cập

`K-826` giúp nhận diện ý định, không phải giấy phép đọc toàn bộ đơn. Kênh tra cứu cần kiểm tra chủ thể và phạm vi. Với khách mua không đăng nhập, cơ chế tiếp tục phải được thiết kế để không chỉ dựa vào một mã có thể đoán hoặc xuất hiện trong ảnh chụp.

Màn hình không cần lộ số thẻ, toàn bộ địa chỉ hay các đơn khác để chứng minh đã tìm thấy kết quả. Trả đủ thông tin xác nhận mua và hành động tiếp theo theo quyền của người đang thao tác.

## 4. Ma trận quyết định khi khách quay lại

Khi gặp lỗi kết nối, ứng dụng trước hết phải tiếp tục **lần xác nhận đang có**, thay vì bắt đầu lại từ giỏ hiện hành. Việc lấy kết quả có thể qua thao tác kiểm tra chuyên biệt hoặc gửi lại yêu cầu theo cùng danh tính; chi tiết kênh không thay đổi hợp đồng nghiệp vụ.

| Bằng chứng có thẩm quyền | Dữ kiện lần quay lại | Kết quả đúng | Điều tuyệt đối không làm |
| :--- | :--- | :--- | :--- |
| Đã chấp nhận, liên kết tới `O-826` | Cùng khóa, cùng bản xác nhận | Trả lại `O-826` và hướng dẫn theo trạng thái hiện tại | Tạo `O-827`, giữ hàng hoặc trừ lượt mã lần nữa |
| Đã từ chối trước cửa chấp nhận | Cùng khóa, cùng dữ kiện | Trả cùng kết quả từ chối và lý do còn được phép hiển thị | Âm thầm đánh giá lại để biến lần bị từ chối thành mua mới |
| Đang xử lý, chưa có quyết định cuối | Cùng khóa, cùng dữ kiện | Cho biết đang xác định kết quả, giữ đường tiếp tục có giới hạn | Dùng một khóa khác để chạy cạnh tranh cùng ý định |
| Không thấy ở bản sao tra cứu, nguồn quyết định chưa kiểm chứng | Cùng khóa | Tiếp tục kiểm tra nguồn quyết định hoặc xử lý gửi lại có bảo vệ | Coi “không tìm thấy” trên bản sao là chắc chắn chưa tạo |
| Hệ thống có thẩm quyền chứng minh chưa tiếp nhận và cơ chế bảo vệ vẫn hiệu lực | Cùng khóa, cùng dữ kiện | Có thể tiếp tục xử lý cùng ý định qua cửa chấp nhận | Bỏ qua kiểm tra tồn/ưu đãi chỉ vì khách từng bấm mua |
| Đã có kết quả | Cùng khóa nhưng thay số lượng, địa chỉ hoặc bản xác nhận | Báo không khớp; giữ nguyên kết quả gốc | Dùng khóa cũ để sửa ngầm đơn hoặc tạo đơn mới |
| Có đơn được chấp nhận nhưng thiếu một tác động bắt buộc theo hợp đồng | Cùng khóa | Mở ngoại lệ phục hồi cho chính đơn đó, nêu đúng trạng thái | Giấu sai lệch bằng cách tạo đơn thay thế tự động |
| Đơn gốc đã bị hủy sau khi tạo | Cùng khóa, cùng dữ kiện | Trả liên kết tới đơn gốc và trạng thái đã hủy; xử lý nghĩa vụ còn lại riêng | Hồi sinh đơn hoặc giữ lại hàng bằng yêu cầu tạo ban đầu |

Kết quả từ chối cũng phải có ranh giới. Một lần gửi chưa qua xác thực có thể chưa trở thành ý định đã được ghi nhận theo hợp đồng. Không dùng chung chữ “từ chối” cho lỗi nhập liệu trước tiếp nhận, từ chối nghiệp vụ đã chốt và lỗi truyền tin chưa biết kết quả.

## 5. Luồng khôi phục từ phía khách đến quyết định nghiệp vụ

### 5.1. Trước khi gửi lần đầu

Ứng dụng cần có cách tiếp tục lần xác nhận nếu tab tải lại hoặc ứng dụng bị đóng. Phân tích không chỉ mô tả nút “Thử lại” mà phải hỏi:

- Danh tính lần xác nhận được tạo và giữ từ lúc nào?
- Dữ kiện khách đã xác nhận được giữ dưới dạng nào để không thay bằng giỏ mới?
- Sau đăng nhập lại hoặc khởi động lại, làm sao tìm đúng lần chưa nhận kết quả?
- Có được có nhiều ý định mua đang mở không? Nếu có, hiển thị và phân biệt thế nào?
- Khi nào một kết quả chưa rõ phải được đưa sang hỗ trợ có bằng chứng?

Nếu mất toàn bộ danh tính trước khi gửi, lần quay lại không thể an toàn chỉ bằng việc “nhìn giỏ giống nhau”. Hai lần mua cùng sản phẩm có thể là hai ý định hợp lệ; hai giỏ hơi khác có thể vẫn là lần gửi lại bị giao diện sửa ngoài ý muốn.

### 5.2. Khi kết nối lỗi sau khi gửi

```mermaid
flowchart TD
    A["Khách xác nhận Q7 với K-826"] --> B["Gửi yêu cầu và chờ phản hồi"]
    B --> C{"Đã nhận quyết định rõ?"}
    C -- Có --> D["Hiển thị đúng quyết định"]
    C -- "Mất kết nối hoặc hết thời gian chờ" --> E["Giữ K-826 và Q7; báo chưa lấy được kết quả"]
    E --> F["Xác minh quyền rồi tra hoặc gửi lại cùng ý định"]
    F --> G{"Dữ kiện có khớp lần xác nhận?"}
    G -- Không --> H["Báo không khớp; không sửa đơn gốc"]
    G -- Có --> I{"Nguồn quyết định cho biết gì?"}
    I -- "Đã chấp nhận" --> J["Mở đúng đơn gốc và trạng thái hiện tại"]
    I -- "Đã từ chối" --> K["Trả lý do gốc; không tự mua mới"]
    I -- "Chưa có kết luận" --> L["Chờ hoặc đối soát có người phụ trách"]
    J --> M["Tiếp tục hành động được phép; không thêm tác động"]
```

Đây là luồng quyết định, không yêu cầu người mua phải hiểu các bước kỹ thuật bên trong. Giao diện có thể tự khôi phục khi có sóng, nhưng không được tự sinh ý định mua mới để làm thao tác trông như đã thành công.

### 5.3. Khi nào nên ngừng chờ tự động?

Cần quy định khoảng chờ, nhịp kiểm tra và đường hỗ trợ phù hợp, nhưng hết khoảng chờ của giao diện không làm mất nghĩa vụ hệ thống. Khi ngừng tự kiểm tra:

- Giữ dấu vết ý định chưa rõ.
- Cho khách một cách quay lại hoặc mã liên hệ phù hợp.
- Nêu rõ chưa thể xác nhận kết quả, thay vì tuyên bố “chưa đặt được”.
- Không chặn khách vô thời hạn mà không có người hoặc luồng chịu trách nhiệm xử lý.
- Không để thao tác “bỏ qua” trên màn hình tự hủy đơn hoặc tự hoàn tiền.

Một cam kết hiển thị phải dựa trên khả năng vận hành thật. Không hứa “chắc chắn tiền tự về sau vài phút” khi chưa biết có khoản thu hay chưa và chưa có chính sách tương ứng.

## 6. Bảo vệ riêng từng sổ tác động

### 6.1. Một mã đơn duy nhất chưa đủ

Giả sử hai lần gửi cùng `K-826` đều được gắn vào `O-826`, nhưng mỗi lần lại gọi luồng giữ tồn. Cơ sở dữ liệu vẫn chỉ có một đơn, trong khi khách đang chiếm bốn áo thay vì hai. Một kiểm thử chỉ đếm đơn sẽ bỏ lọt lỗi này.

| Tác động | Danh tính/phạm vi nghiệp vụ cần đối chiếu | Bất biến cần giữ khi lấy lại kết quả |
| :--- | :--- | :--- |
| Tạo đơn | Lần xác nhận mua trong phạm vi hợp lệ | Một ý định được chấp nhận không sinh thêm đơn vì truyền lại |
| Giữ tồn | Đơn, dòng, phần số lượng và quyền giữ hiệu lực | Tổng giữ cho ý định không tăng chỉ vì số lần gửi tăng |
| Dùng ưu đãi | Lần sử dụng quyền gắn đơn/chủ thể/chương trình | Không trừ lượt mã, điểm hay quyền nhận quà lần hai |
| Khởi tạo thanh toán | Nghĩa vụ thanh toán và lần khởi tạo được phép | Không tạo thêm một yêu cầu thu độc lập chỉ để hiện lại trang |
| Thu tiền | Giao dịch có thẩm quyền, phạm vi tài khoản và nguồn thu | Thông báo lặp không biến một khoản thu thành hai |
| Thông báo | Nội dung nghiệp vụ, người nhận và phiên bản cần gửi | Gửi lại thông báo không tạo thêm hàng hoặc tiền |

Không nên khẳng định tất cả dịch vụ cùng cam kết trong một giao dịch lưu trữ. Nếu nghiệp vụ đi qua nhiều hệ thống, phải đặc tả cách nhận biết tác động đã có, cách tiếp tục sau gián đoạn, trạng thái trung gian và trách nhiệm đối soát. Mỗi lần phục hồi vẫn phải bảo vệ danh tính tác động, không đơn thuần “chạy lại tất cả từ đầu”.

### 6.2. Giữ tồn và thời hạn giữ không được âm thầm gia hạn

Lấy lại kết quả không mặc nhiên cho khách thêm thời gian giữ hàng. Nếu chính sách giữ của đơn trả trước hết hạn sau một khoảng đã công bố, lần tra lại phải cho biết trạng thái thật:

- Còn giữ hợp lệ: tiếp tục thanh toán theo thời hạn đang có.
- Giữ đã hết, đơn đang chờ xử lý theo chính sách: hiển thị đúng, không khôi phục giữ bằng yêu cầu tạo cũ.
- Đơn đã hủy và hàng được cấp cho người khác: không tước hàng của người thắng mới.
- Tiền tới sau khi hết giữ: mở nhánh thu muộn gắn đơn gốc; không tạo đơn mới để hợp thức hóa tiền.

Nếu doanh nghiệp cho gia hạn, đó là một quyết định riêng có điều kiện và bằng chứng, không phải hiệu ứng phụ của “Thử lại”.

### 6.3. Mã ưu đãi và điểm cần giữ cùng nghĩa vụ ban đầu

Lần gửi lại đã được chấp nhận không xét lại giá hiện tại rồi thay tổng cũ, cũng không tự cấp thêm ưu đãi. Nếu đơn sau đó bị hủy, việc trả lại lượt mã, giải phóng điểm hoặc thu hồi quà đi qua chính sách hủy riêng. Không trả quyền chỉ vì màn hình chưa nhận được phản hồi.

Tương tự, nếu chương trình hết hạn sau khi đơn đã được chấp nhận, lấy lại kết quả vẫn giải thích ưu đãi đã chốt của đơn gốc. Nếu ý định chưa từng được chấp nhận, việc tiếp tục xử lý phải tuân theo quy định hiệu lực báo giá và quyền ưu đãi, không thể hứa được giá cũ chỉ vì trước đó mất mạng.

## 7. Hợp đồng kết quả cần trả khi khôi phục

### 7.1. Kết quả tạo đơn và trạng thái hiện tại

Một đầu ra hữu ích trả lời tối thiểu:

1. Đây là kết quả của lần xác nhận nào?
2. Đã chấp nhận hay chưa? Nếu đã chấp nhận, đơn gốc là gì?
3. Khách đã xác nhận và hệ thống đã chấp nhận số tiền, tiền tệ, dòng hàng nào?
4. Hiện tại khách cần làm gì: xem đơn, tiếp tục thanh toán, chờ xác minh hay liên hệ hỗ trợ?
5. Kết quả hiện tại được xác nhận đến thời điểm nào và có nghĩa vụ chưa rõ nào không?

Ví dụ cấu trúc minh họa, không phải hợp đồng bắt buộc của một nền tảng:

```json
{
  "purchase_confirmation": "K-826",
  "confirmed_snapshot": "Q7",
  "creation_result": "ACCEPTED",
  "order_reference": "O-826",
  "accepted_total": { "amount": 780000, "currency": "VND" },
  "current_order_state": "CONFIRMED",
  "payment_state": "AWAITING_PAYMENT",
  "next_action": "CONTINUE_EXISTING_PAYMENT"
}
```

`ACCEPTED` không có nghĩa `PAID`. Nếu thanh toán đã được khởi tạo, hành động tiếp theo nối vào luồng đang có theo quyền và trạng thái thật. Không phát hành một yêu cầu thu mới không liên kết chỉ vì đường quay lại cũ đã hết hiệu lực.

### 7.2. Trả cùng kết quả không đồng nghĩa đóng băng mọi trạng thái

Lần đầu hệ thống có thể tạo đơn ở trạng thái chờ thanh toán. Khi khách quay lại, khoản thu đã thành công. Hệ thống cần giữ kết quả gốc “đã tạo `O-826` theo `Q7`”, đồng thời hiển thị trạng thái tiền hiện tại đã được xác minh.

Ngược lại, một phản hồi thành công cũ lưu tạm không được làm màn hình nói “hãy thanh toán” trong khi khoản thu đã thành công. Bản thiết kế cần phân biệt phần bất biến của kết quả tạo đơn và phần trạng thái cần lấy mới từ nguồn phù hợp. Nếu trạng thái mới chưa sẵn có, ghi đúng giới hạn, không suy đoán để làm phản hồi có vẻ đầy đủ.

### 7.3. Không tìm thấy không luôn bằng chưa tồn tại

Danh sách đơn, kết quả tìm kiếm, thông báo email và màn hình ứng dụng có thể cập nhật khác thời điểm. Không có mã đơn trong danh sách vừa tải không đủ chứng minh quyết định tạo đơn chưa xảy ra. Cần xác định nguồn nào có thẩm quyền trả lời việc tiếp nhận và chấp nhận một ý định.

Tra cứu có thể trả `chưa đủ bằng chứng` khác với `đã xác minh không có ý định này`. Nếu cơ chế lưu khóa ngắn hạn hết hiệu lực nhưng lịch sử đơn vẫn còn, phải dùng quan hệ nghiệp vụ bền vững để phục hồi. Không biến việc hết bộ nhớ tạm thành quyền tạo trùng.

## 8. Ví dụ hoàn chỉnh: phản hồi mất sau khi O-826 đã được chấp nhận

### 8.1. Dữ kiện và chính sách ca

Các mã và số tiền dưới đây là dữ liệu học tập. Cửa hàng bán trực tiếp, tiền tệ VND, số tiền đã bao gồm phần thuế được giả định trong giá. Đơn này dùng một mã giảm cấp đơn; không có điểm, thẻ quà tặng hay ưu đãi vận chuyển. Chính sách hoàn giữ nguyên phân bổ gốc, không xét lại điều kiện mã theo phần khách giữ và không hoàn phí giao trong ca.

| Dòng | Hàng | Số lượng | Đơn giá | Trước giảm | Phần giảm đã chốt | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | Áo A | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Bình B | 1 | 240.000 | 240.000 | 30.000 | 210.000 |
| Tổng hàng | | 3 | | 840.000 | 90.000 | 750.000 |

Phí giao toàn đơn là 30.000 đồng. Tổng khách xác nhận và hệ thống chấp nhận: `750.000 + 30.000 = 780.000 đồng`. Mỗi áo có phần giảm 30.000 và giá trị thực trả 270.000 đồng. Đây là kết quả phân bổ được cho sẵn của ca, không yêu cầu người học suy ra một quy tắc chia giảm chung từ tỷ lệ trên.

Khách C8 xác nhận bản `Q7`, khóa `K-826`. Cửa chấp nhận của cửa hàng yêu cầu kiểm tra bản xác nhận còn hợp lệ, đủ lượng bán, giữ được 2 áo và 1 bình, ghi nhận một lượt mã. Đơn được chấp nhận trước khi thu tiền và có hạn thanh toán/giữ hàng theo chính sách cửa hàng. Luồng thanh toán chỉ được khởi tạo một lần hiệu lực cho nghĩa vụ ban đầu, trừ khi có quyết định thay thế rõ ràng.

### 8.2. Nhật ký nghiệp vụ

| Mốc | Điều xảy ra | Bằng chứng hệ thống | Điều khách đang biết |
| :--- | :--- | :--- | :--- |
| T0 | C8 xác nhận Q7 | K-826 gắn C8, Q7 và tổng 780.000 | Đã bấm xác nhận |
| T1 | Hệ thống chấp nhận | K-826 liên kết O-826; giữ H-826-L1 = 2, H-826-L2 = 1; một sử dụng mã U-826 | Đang chờ phản hồi |
| T2 | Khởi tạo luồng trả tiền | PAY-826 gắn O-826, chưa có khoản thu thành công | Chưa thấy trang trả tiền |
| T3 | Phản hồi bị mất | Quyết định ở T1 vẫn có hiệu lực | Thấy lỗi kết nối, chưa biết mã đơn |
| T4 | Ứng dụng gửi lại cùng ý định | K-826, Q7 và chủ thể khớp kết quả đã có | Chờ kiểm tra kết quả |
| T5 | Hệ thống trả kết quả gốc và trạng thái hiện tại | O-826, tổng 780.000, chờ thanh toán, PAY-826 còn tiếp tục được | Biết đã có đơn, tiếp tục đúng luồng |
| T6 | Khách hoàn thành trả tiền | CH-826 thành công 780.000 gắn PAY-826 và O-826 | Chờ xác nhận tiền |
| T7 | Thông báo thu tới hai lần | Cả hai cùng chỉ một CH-826 | Chỉ một nghĩa vụ thanh toán đã được đáp ứng |

Tại T4, hệ thống **không** chạy lại tính giá theo danh mục đang mở bán. Nó xác nhận lần gửi lại có khớp ý định gốc rồi lấy kết quả của `O-826`. Nếu giá áo hôm nay đổi thành 320.000, điều đó không sửa tổng 780.000 đã được chấp nhận.

### 8.3. Bảng đối chiếu sau khôi phục

| Chỉ tiêu | Sau T1 | Sau T5 | Sau T7 | Kết luận |
| :--- | ---: | ---: | ---: | :--- |
| Số đơn của K-826 | 1 | 1 | 1 | Gửi lại không thêm đơn |
| Tổng áo đang được giữ trước xuất | 2 | 2 | 2 | Không tăng thành 4 vì truyền lại |
| Tổng bình đang được giữ trước xuất | 1 | 1 | 1 | Không tăng thành 2 |
| Lượt dùng mã của ý định | 1 | 1 | 1 | Không trừ lượt thứ hai |
| Luồng thanh toán hiệu lực ban đầu | 1 | 1 | 1 | Không khởi tạo thu độc lập |
| Số đã thu thành công | 0 | 0 | 780.000 | Hai thông báo không phải hai khoản thu |

Bảng giữ tồn giả định đơn chưa xuất hàng ở cả ba mốc. Sau xuất, lượng giữ có thể giảm theo luồng kho; không dùng bảng này để đòi trạng thái giữ phải tồn tại mãi. Điều cần chứng minh là việc lấy lại kết quả không tăng tác động nghiệp vụ.

### 8.4. Trả một phần sau khi đã giao

Sau khi giao đủ, khách trả một áo L1 được chấp thuận. Quyền hoàn là 270.000 đồng từ phân bổ gốc, không phải 300.000 giá trước giảm và không phải 320.000 giá mới. Phí giao 30.000 được giữ lại theo giả định ca.

```text
Thu thành công:             780.000
Hoàn một áo:               270.000
Thu ròng sau hoàn:          510.000

Hàng khách còn giữ:
  Một áo thực trả:          270.000
  Một bình thực trả:        210.000
  Phí giao không hoàn:       30.000
Tổng phần còn lại:          510.000
```

Khách mở lại ứng dụng cũ và gửi `K-826/Q7` sau lần hoàn này vẫn phải được dẫn tới `O-826`. Kết quả tạo gốc còn nguyên, trạng thái hậu mãi và tiền hiện tại cho biết một áo đã trả và đã hoàn 270.000. Không tạo đơn mới cho giỏ Q7 và không tự giữ lại ba đơn vị ban đầu.

### 8.5. Nếu khách sửa giỏ trước khi biết kết quả

Giả sử sau T3, khách tăng L1 thành 3 áo trên giỏ đang dùng. Dữ kiện mới là `Q8`, không còn khớp `Q7`.

- Gửi `K-826` kèm `Q8` phải cho kết quả không khớp, không được sửa `O-826` thành ba áo.
- Khách vẫn cần nhìn thấy đường quay lại `O-826/Q7` để hiểu lần đầu đã có hiệu lực.
- Nếu muốn thay đổi đơn cũ, chuyển sang luồng sửa/hủy hợp lệ dựa trên trạng thái hiện tại, kiểm tra chênh tiền và lượng.
- Nếu thật sự muốn mua thêm, tạo ý định mới sau một lần xác nhận mới rõ ràng, áp dụng giá/tồn/ưu đãi hiện hành. Đó không phải một lần thử lại của `K-826`.

Hệ thống không được tự kết luận giỏ mới là ý định mua thêm vì có khác một trường. Khác dữ kiện dưới cùng khóa trước hết là mâu thuẫn cần trình bày, không phải giấy phép mua mới.

### 8.6. Sản phẩm bàn giao và lý do thiết kế

Bảng sau là bản bàn giao quyết định cho chính ca O-826. Mỗi dòng gắn kết quả hiển thị với bằng chứng và giới hạn tác động; không dùng một cờ `thành công` để đại diện cả hàng và tiền. Dòng Q8 và dòng hủy là các nhánh thay thế, không cộng diễn biến hoặc tiền của chúng vào chuỗi chính đã giao và trả một áo.

| Điểm phục hồi | Bằng chứng cần đối chiếu | Kết quả và hành động trả về | Tác động bị cấm |
| :--- | :--- | :--- | :--- |
| T4, cùng C8/K-826/Q7 | Quyết định T1, O-826, H-826-L1/L2 và U-826 | Một O-826, tổng gốc 780.000; PAY-826 còn hợp lệ thì tiếp tục luồng đó | Thêm đơn, thêm giữ tồn, dùng thêm lượt mã hoặc gia hạn giữ ngầm |
| T7, thu đã xác minh | Một CH-826 thành công 780.000, không tính số bản tin | Giữ kết quả tạo gốc, hiện đã thu 780.000; không còn lời mời trả khoản gốc | Thu lần hai vì phản hồi T5 từng ghi chờ thanh toán |
| Sau trả một áo, hoàn thành công | Quyền hoàn 270.000 theo L1 và giao dịch hoàn thành công tương ứng | Vẫn O-826/Q7; thu 780.000, đã hoàn 270.000, thu ròng 510.000 | Tạo lại Q7, phục hồi giữ ba đơn vị hoặc hoàn thêm khi chỉ tra kết quả |
| K-826 gửi kèm Q8 | Chủ thể có quyền nhưng bản xác nhận không khớp Q7 | Báo không khớp, cho đường xem O-826; sửa hoặc mua thêm phải là quyết định riêng | Tăng L1 lên ba áo trên đơn cũ hoặc âm thầm phát sinh đơn mới |
| Giữ đã hết và O-826 đã hủy hợp lệ | Quyết định hủy, các quyền đã giải phóng và trạng thái tiền mới nhất | Trả O-826 đã hủy; nếu có thu muộn thì theo hồ sơ xử lý khoản đó | Hồi sinh đơn, lấy lại hàng của người khác hoặc khẳng định đã hoàn khi còn chờ |

Bốn lựa chọn thiết kế cần bảo vệ khi triển khai:

1. **Giữ K-826 cùng Q7 qua lần lỗi:** khóa diễn đạt lần xác nhận, còn bản xác nhận chứng minh nội dung khách đã chấp thuận. Chỉ giữ một trong hai sẽ không nhận ra việc Q8 được gửi dưới khóa cũ.
2. **Chọn nguồn quyết định trước danh sách hiển thị:** danh sách chậm không có quyền phủ định T1. Quan hệ bền vững K-826 → O-826 giúp phục hồi mà không đoán từ giỏ giống nhau hoặc ảnh lỗi mạng.
3. **Đối chiếu tác động con riêng:** một mã O-826 vẫn có thể đi kèm hai lượt dùng mã hoặc hai lần giữ hàng nếu chỉ bảo vệ bước tạo đơn. Vì vậy bảng nghiệm thu phải kiểm tra cả H-826, U-826, PAY-826 và CH-826 theo danh tính nghiệp vụ.
4. **Tách kết quả tạo gốc khỏi trạng thái hiện tại:** tổng 780.000 giải thích cam kết Q7; số thu/hoàn mới nhất quyết định hành động hiện tại. Cách tách này vừa giữ lịch sử giá, vừa tránh lời mời thanh toán cũ hoặc tái giữ hàng sau hủy.

Nhánh ngoại lệ không được “làm xanh” bằng cách tạo lại: nếu O-826 được ghi chấp nhận nhưng giữ bắt buộc bị thiếu, đưa đúng đơn vào đối soát với người chịu trách nhiệm và bằng chứng tác động đã có. Chỉ phục hồi phần thiếu còn được phép hoặc xử lý hủy/bù theo chính sách; không chạy lại toàn bộ hay xóa hồ sơ cũ. Người học có thể kiểm chứng bản bàn giao bằng AC01–AC16, đặc biệt AC08 về nguồn quyết định, AC14 về thu ròng và AC15 về tác động thiếu.

## 9. Những nhánh biên làm lộ thiết kế chưa đủ

### 9.1. Tranh sản phẩm cuối và tiền đến muộn

Đây là ca độc lập, không cộng tiền hoặc lượng vào O-826. Kho còn một tai nghe, hai khách A và B cùng gửi ý định mua. Chính sách chấp nhận cần giữ được hàng. A thắng quyền giữ, B nhận từ chối hoặc kết quả chưa rõ phải kiểm tra. Sau đó B có bằng chứng một khoản thu 600.000 đến muộn do luồng tiền đã khởi chạy trước quyết định cuối.

Việc trả kết quả tạo đơn cho B không được chiếm lại hàng của A. B cần thấy đúng kết quả và nhánh xử lý tiền theo chính sách: xác minh khoản thu, xác lập nghĩa vụ hoàn khi không thể đáp ứng, theo dõi tới kết quả. Không nói “đã đặt thành công” chỉ để khớp với có tiền, cũng không nói “không có đơn nên không có tiền phải xử lý”. Mọi lần kiểm tra lại ý định B đều không thêm giữ tồn hay thêm khoản thu.

### 9.2. Ứng dụng bị gỡ hoặc mất dữ liệu tạm

Nếu khách không còn khóa trên máy, cần đường phục hồi theo danh tính và bằng chứng được phép. Có thể dùng danh sách các ý định/đơn gần đây hoặc luồng hỗ trợ xác minh, nhưng không suy chắc chắn chỉ bằng số tiền và danh sách hàng giống nhau. Hai lần mua thật có thể trùng cả hai.

Người hỗ trợ cần xem nguồn quyết định, mã ý định, đơn và tiền liên quan. Không được yêu cầu khách gửi dữ liệu thẻ đầy đủ để chứng minh khoản thu. Khi chưa đủ chứng cứ, giữ trạng thái chưa kết luận và công việc xác minh có chủ sở hữu.

### 9.3. Kết quả tạo đã chốt nhưng một dịch vụ con bị gián đoạn

Cần phân biệt hai trường hợp:

- Luồng chấp nhận theo thiết kế cho phép một bước con thực hiện sau đó, ví dụ gửi email: đơn vẫn thành công, bước đó được tiếp tục riêng.
- Một điều kiện bắt buộc của cửa chấp nhận thực tế chưa đạt, ví dụ không có giữ tồn hợp lệ dù đơn bị ghi đã xác nhận: đó là ngoại lệ nghiệp vụ cần phục hồi/đền bù theo chính sách, không phải trạng thái thành công bình thường.

Không tạo đơn khác để “thử lần nữa”. Luồng phục hồi phải biết thao tác nào đã có hiệu lực, tác động nào thiếu và cách xử lý cho đúng chính đơn, số lượng và tiền. Nếu phải hủy, đó là quyết định có bằng chứng; không xóa đơn để làm như chưa từng xảy ra.

### 9.4. Khách mở hai tab và cùng bấm tiếp tục

Hai tab có thể đang tiếp tục `K-826/Q7`. Chặn nút trên một tab không bảo vệ tab còn lại. Cơ chế quyết định cần nhận diện cùng ý định khi các lần gửi đến gần nhau:

- Không có hai quyết định chấp nhận độc lập cho cùng ý định.
- Khi một lần đang xử lý, lần còn lại không được tự tạo “bản dự phòng”.
- Khi kết quả đã có, cả hai cùng trỏ một đơn.
- Nếu một tab đã sửa giỏ, nó không được dùng lại khóa cũ để áp dữ kiện mới.

Kiểm thử phải đối chiếu cả đơn, giữ tồn, ưu đãi và tiền sau khi hai luồng hoàn tất, không chỉ kiểm tra một thông báo “đơn đã tồn tại”.

### 9.5. Hết hạn cơ chế chống lặp của nhà cung cấp

Một dịch vụ ngoài có thể chỉ giữ thông tin chống lặp trong thời gian nhất định. Đó không tự động là thời hạn sau đó nhà bán được phép tạo lại cùng cam kết mua. Bản đặc tả cần xác định tuổi đời ý định, bằng chứng đơn bền vững và cách xử lý lần quay lại rất muộn.

Nếu không còn đủ bằng chứng để xử lý tự động, chuyển xác minh là đúng hơn chạy một yêu cầu thu hoặc tạo đơn mới một cách mù quáng. Không áp một con số thời hạn của bên cung cấp thành quy tắc phổ quát cho toàn bộ đơn, mã ưu đãi và thanh toán.

## 10. Nội dung giao diện và quy trình hỗ trợ

### 10.1. Thông điệp theo điều đã biết

| Điều đã xác minh | Thông điệp phù hợp | Thao tác phù hợp |
| :--- | :--- | :--- |
| Chỉ biết lỗi kết nối, chưa biết kết quả | “Chưa lấy được kết quả đặt hàng. Hệ thống đang kiểm tra lần xác nhận của bạn.” | Kiểm tra tiếp, quay lại lần đang xử lý |
| Đã xác minh đơn gốc tồn tại, chưa thu tiền | “Đơn O-826 đã được chấp nhận, còn chờ thanh toán 780.000 đồng.” | Mở đơn và luồng thanh toán hiện có theo chính sách |
| Đã thu tiền có bằng chứng | “Đơn O-826 đã ghi nhận thanh toán 780.000 đồng.” | Xem đơn, không mời thanh toán lại |
| Từ chối đã chốt, không có khoản thu | “Lần xác nhận này không được chấp nhận vì không còn đủ lượng hàng yêu cầu” | Sửa giỏ và xác nhận một ý định mới nếu khách muốn |
| Không có hàng nhưng có tiền cần xử lý | Nêu riêng việc không thể đáp ứng và tình trạng xử lý khoản thu đã xác minh | Theo dõi đúng hồ sơ tiền, không hứa đã hoàn khi còn chờ |
| Cùng khóa nhưng dữ kiện thay đổi | “Dữ kiện đang gửi không khớp lần xác nhận trước. Hãy xem kết quả lần đó trước khi chọn bước tiếp theo.” | Mở kết quả gốc hoặc luồng sửa/mua mới rõ ràng |

Các câu này là mẫu trong giả định bài học, không phải lời cam kết mặc định cho mọi cửa hàng. Tên “tiếp nhận” và “xác nhận” phải khớp từ vựng đã chốt của sản phẩm, tránh dùng một từ cho cả nhận yêu cầu và chấp nhận đơn.

### 10.2. Người hỗ trợ cần một bộ bằng chứng, không chỉ ảnh lỗi

Bộ hồ sơ xử lý nên nối được: chủ thể được xác minh → lần xác nhận → bản dữ kiện → quyết định tạo → đơn gốc → giữ tồn/ưu đãi → thanh toán và các lần hoàn → phản hồi đã gửi. Có thể ghi thêm thời điểm khách gặp lỗi và thiết bị để khoanh vùng, nhưng ảnh lỗi không thay được bằng chứng quyết định.

Người hỗ trợ không nên có nút “tạo lại” gây tác động mới mà không phân biệt đang phục hồi hay đang nhận một giao dịch mua mới. Nếu được phép mua hộ một ý định mới, phải có xác nhận phù hợp của khách, kiểm tra hiện hành và dấu vết người thực hiện. Không đổi tác giả để biến hành động nhân viên thành lần khách đã xác nhận trước đó.

### 10.3. Cảnh báo vận hành cần phục vụ giải quyết

Một trường hợp đang kiểm tra quá lâu cần xuất hiện trong danh sách công việc với người phụ trách, mức độ ảnh hưởng và bước xác minh. Không biến cảnh báo thành lý do chạy lại tự động toàn bộ nghiệp vụ. Chỉ số nên phân biệt số lần mất phản hồi, số ý định chưa kết luận, số tác động trùng thật và thời gian khôi phục, thay vì gộp tất cả thành “đặt hàng lỗi”.

## 11. Tiêu chí nghiệm thu theo kết quả kiểm chứng được

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | K-826/Q7 đã chấp nhận thành O-826; phản hồi mất | Cùng chủ thể gửi lại K-826/Q7 | Trả O-826, không tạo thêm đơn |
| AC02 | O-826 có giữ 2 áo và 1 bình | Có ba lần gửi lại hợp lệ | Tổng giữ cho lần mua không tăng vì số lần gửi |
| AC03 | U-826 đã dùng một lượt mã | Khôi phục kết quả | Không ghi thêm lượt dùng hoặc giải phóng quyền vì lỗi mạng |
| AC04 | PAY-826 đã được khởi tạo và còn hợp lệ | Khách mở lại kết quả | Tiếp tục đúng luồng hiện có, không tạo yêu cầu thu độc lập |
| AC05 | CH-826 đã thu 780.000 | Thông báo cùng giao dịch tới lặp | Tổng đã thu vẫn 780.000 |
| AC06 | K-826 ràng buộc Q7 | Gửi K-826 kèm Q8 có ba áo | Báo không khớp; O-826 và tác động gốc không đổi |
| AC07 | Giá danh mục đã thay sau T1 | Lấy lại kết quả O-826 | Tổng chấp nhận vẫn 780.000 và truy được phân bổ cũ |
| AC08 | Danh sách đơn chưa hiện O-826 nhưng nguồn quyết định đã có | Khách kiểm tra kết quả | Không kết luận chưa tạo từ danh sách chậm cập nhật |
| AC09 | Chưa có quyết định cuối có thẩm quyền | Giao diện hết thời gian chờ | Hiện chưa xác định; giữ đường phục hồi, không báo thất bại chắc chắn |
| AC10 | Hai tab cùng K-826/Q7 | Hai lần tiếp tục xử lý cạnh tranh | Một kết quả tạo, một tập tác động hợp lệ, không bản dự phòng |
| AC11 | Người khác có chuỗi K-826 nhưng không có quyền | Tra kết quả | Không lộ đơn, dữ liệu khách hoặc hành động thanh toán |
| AC12 | O-826 đã hủy hợp lệ sau khi tạo | Yêu cầu tạo ban đầu được gửi lại | Trỏ về đơn đã hủy, không giữ lại hàng hoặc hồi sinh cam kết |
| AC13 | Giữ hàng hết và tiền tới muộn | Nhận bằng chứng thu | Xử lý ngoại lệ trên đơn gốc theo chính sách, không tước hàng của người mua khác |
| AC14 | Hoàn một áo O-826 thành công 270.000 | Khách khôi phục lần tạo cũ | Hiện đúng đơn và trạng thái tiền hiện tại; thu ròng 510.000, không hoàn hoặc tạo thêm |
| AC15 | Một tác động bắt buộc thiếu dù đơn bị ghi chấp nhận | Phục hồi sau gián đoạn | Ghi ngoại lệ có chủ sở hữu; không chạy lại toàn bộ bằng ý định mới |
| AC16 | Bằng chứng lưu tạm về khóa đã hết nhưng lịch sử đơn còn | Khách quay lại muộn | Dùng quan hệ bền vững hoặc xác minh; không mặc nhiên cho tạo trùng |

Các ca có thể cần tách thêm theo mô hình trả trước, COD hoặc bán nhiều người bán. Không áp kết luận “chờ thanh toán” của O-826 cho COD mà không đổi hợp đồng. Với COD, ranh giới chấp nhận có thể không cần khoản thu trước, nhưng lấy lại kết quả vẫn không tạo thêm đơn hoặc tăng quyền giữ hàng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa trong yêu cầu nghiệp vụ |
| :--- | :--- | :--- |
| Hiện “đặt thất bại” ngay khi hết thời gian chờ | Khách tạo lại dù đơn gốc đã tồn tại | Dùng trạng thái chưa biết, tra quyết định theo ý định cũ |
| Sinh khóa mới mỗi lần bấm thử lại | Cơ chế chống lặp không còn nhận ra cùng lần mua | Giữ khóa lần xác nhận qua các lần truyền |
| Chỉ chặn nút ở trình duyệt | Hai tab hoặc ứng dụng tải lại vẫn gửi cạnh tranh | Bảo vệ ở cửa quyết định và từng tác động nghiệp vụ |
| Chỉ kiểm tra số đơn bằng một | Một đơn vẫn có hai giữ tồn, hai lượt mã hoặc hai khoản thu | Đối chiếu riêng các sổ đơn–tồn–ưu đãi–tiền |
| Dùng giỏ mới để khôi phục lần cũ | Thay số lượng, giá hoặc địa chỉ chưa được khách xác nhận cho đơn gốc | Giữ bản xác nhận bất biến; dữ kiện khác phải báo không khớp |
| Coi không có email là chưa tạo đơn | Gửi lại hoặc nhân đơn vì lỗi kênh thông báo | Tách trạng thái gửi khỏi quyết định tạo |
| Coi danh sách đơn chưa cập nhật là chưa tồn tại | Đọc bản sao chậm rồi tạo trùng | Chỉ rõ nguồn quyết định có thẩm quyền |
| Hiện lại phản hồi chờ trả tiền đã cũ | Khách thanh toán lần nữa dù tiền đã tới | Tách kết quả tạo gốc với trạng thái tiền hiện tại |
| Tự gia hạn giữ hàng mỗi lần kiểm tra | Một khách chiếm tồn quá thời hạn, người khác bị từ chối sai | Gia hạn là quyết định riêng, không phải hiệu ứng lấy kết quả |
| Xóa đơn lỗi để cho khách đặt lại | Mất dấu tiền, quyền ưu đãi và lịch sử giữ hàng | Giữ hồ sơ, phục hồi hoặc hủy theo bằng chứng |
| Khóa trở thành mật khẩu xem đơn | Người biết khóa truy cập thông tin ngoài quyền | Kiểm tra chủ thể/phạm vi và giới hạn dữ liệu trả về |
| Hết hạn lưu khóa đồng nghĩa cho phép tạo lại | Lần quay lại muộn nhân đôi cam kết cũ | Thiết kế quan hệ ý định–đơn bền vững và nhánh xác minh |

## Bài thực hành

### Bài 1 — Một lỗi mạng, bao nhiêu lần mua?

Khách xác nhận `K-A/Q2` gồm hai quyển sách, tổng 420.000 đồng. Hệ thống chốt `O-A`, giữ hai quyển và dùng một lượt mã. Phản hồi bị mất. Khách bấm lại hai lần với cùng khóa và dữ kiện; khoản tiền chưa được thu.

Yêu cầu:

1. Xác định số ý định mua, số lần truyền, số đơn và lượng giữ hợp lệ.
2. Viết kết quả nên trả khi hệ thống đã tìm thấy O-A.
3. Nêu ít nhất ba điều không được thực hiện lại chỉ để lấy kết quả.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Có một ý định mua, ba lần truyền, một đơn O-A và tổng giữ hai quyển cho lần mua đó. Hệ thống trả kết quả tạo O-A với tổng được chấp nhận 420.000 và trạng thái tiền hiện tại chưa thu; hành động tiếp theo phụ thuộc luồng thanh toán đang có.

Không tạo đơn thứ hai, không giữ thêm hai quyển, không dùng lượt mã lần hai và không khởi tạo một khoản thu độc lập không liên kết. Việc truyền lại chỉ khôi phục kết quả của cùng ý định; số lần truyền không phải số nghĩa vụ mua.

</details>

### Bài 2 — Cùng khóa nhưng giỏ đã đổi

Khách xác nhận `K-B/Q5` mua một ghế, tổng 980.000 đồng, hệ thống chấp nhận `O-B` rồi mất phản hồi. Trước khi biết kết quả, khách sửa giỏ thành hai ghế, bản `Q6`, và gửi lại cùng K-B. Giá và tồn cho lần mua mới chưa được kiểm tra.

Yêu cầu:

1. Có được cập nhật O-B thành hai ghế không? Vì sao?
2. Xác định đầu ra của K-B/Q6 và cách giúp khách hiểu kết quả gốc.
3. Nếu khách thật sự muốn thêm một ghế, mô tả hai đường nghiệp vụ có thể có mà không tự giả định đường nào đã được phép.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Không cập nhật O-B ngầm vì K-B đã ràng buộc Q5 và một quyết định được chấp nhận. K-B/Q6 là không khớp; phải giữ O-B, giá và lượng gốc, cho khách đường xem đơn cũ theo quyền.

Khách có thể yêu cầu sửa O-B nếu sản phẩm hỗ trợ và trạng thái còn cho phép, khi đó kiểm tra lượng bổ sung, giá, ưu đãi, chênh tiền và sự đồng ý cần thiết. Hoặc khách có thể xác nhận một ý định mua mới cho phần muốn mua thêm với khóa mới và kiểm tra hiện hành. Không tự chọn một trong hai chỉ từ việc giỏ đã đổi, vì khách có thể đang cố sửa lần mua đầu chứ không muốn hai đơn.

</details>

### Bài 3 — Đã thu tiền nhưng màn hình mời trả tiếp

Một đơn có hai hộp trà: mỗi hộp giá trước giảm 200.000 đồng, mỗi hộp được phân bổ giảm 20.000. Phí giao 25.000 đồng. Hệ thống đã tạo đơn, khởi tạo một luồng thanh toán và thu thành công đủ tiền. Phản hồi tạo đơn ban đầu bị mất; phản hồi lưu tạm còn ghi `chờ thanh toán`. Sau giao, khách trả một hộp đủ điều kiện hoàn, phí giao không hoàn và không xét lại ưu đãi phần giữ.

Yêu cầu:

1. Tính tổng thu gốc và tiền hoàn một hộp.
2. Khôi phục kết quả tạo đơn cần hiển thị phần nào bất biến, phần nào lấy theo bằng chứng hiện tại?
3. Sau hoàn thành công, thu ròng phải đối chiếu với những cấu phần nào?
4. Thông báo thu và hoàn lặp phải làm thay đổi các số tiền ra sao?

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Tiền hàng thực trả là `2 × (200.000 − 20.000) = 360.000`. Tổng thu gốc `360.000 + 25.000 = 385.000 đồng`. Một hộp được hoàn 180.000 theo phân bổ gốc. Thu ròng sau hoàn `385.000 − 180.000 = 205.000`, bằng hộp khách giữ 180.000 cộng phí giao 25.000.

Kết quả tạo gốc giữ mã ý định, mã đơn, bản xác nhận và tổng 385.000 đã được chấp nhận. Trạng thái thanh toán/hậu mãi hiện tại phải phản ánh khoản thu và khoản hoàn đã xác minh; không tiếp tục mời trả tiền từ phản hồi cũ. Thông báo lặp cùng giao dịch không tăng số đã thu hoặc đã hoàn. Nếu khoản hoàn còn chờ, chưa được trừ vào tổng hoàn thành công; phải hiện riêng số đang xử lý.

</details>

### Bài 4 — Phục hồi khi danh sách chậm và tab cũ quay lại

Một ý định `K-D/Q9` mua ba món tổng 690.000 đồng được hệ thống chấp nhận thành O-D. Danh sách đơn chưa hiện O-D, phản hồi trực tiếp mất. Luồng tiền có `PAY-D` đang xử lý, chưa có kết quả cuối. Khách mở hai tab: tab 1 tiếp tục K-D/Q9; tab 2 tạo K-E cho giỏ giống hệt và định gửi vì tưởng lần đầu thất bại. Sau đó O-D được hủy theo yêu cầu hợp lệ của khách; một thông báo thu 690.000 từ PAY-D tới muộn. Giả định cửa hàng không thể đáp ứng sau hủy và phải xử lý hoàn khoản đã thu theo quy trình có theo dõi.

Yêu cầu:

1. Nêu nguồn bằng chứng cần dùng trước khi kết luận K-D thất bại.
2. Đề xuất phản hồi và hành động của tab 1; tab 2 cần làm rõ điều gì trước khi tạo một lần mua khác?
3. Sau hủy, việc gửi lại K-D/Q9 có được hồi sinh đơn không?
4. Viết ba tiêu chí nghiệm thu bao phủ đơn/tồn, luồng tiền chưa rõ và thu muộn sau hủy.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Cần nguồn quyết định của K-D và quan hệ K-D → O-D, không dùng danh sách chậm hoặc email làm bằng chứng phủ định. Tab 1 được dẫn tới O-D, hiển thị PAY-D đang xử lý, không tạo thêm luồng tiền. Tab 2 cần phân biệt khôi phục lần đầu với ý định mua thêm thật; giỏ giống không đủ để tự gộp, nhưng cũng không được tạo ý định thay thế âm thầm trong lúc chưa rõ kết quả gốc. Sau khi biết O-D, khách có thể quyết định mua thêm hay xử lý đơn cũ bằng hành động rõ ràng.

Gửi lại K-D/Q9 sau hủy vẫn trỏ O-D đã hủy, không giữ lại ba món. Thu muộn 690.000 là bằng chứng tiền thật phải xử lý trên quan hệ cũ; nghĩa vụ hoàn và giao dịch hoàn cần theo dõi riêng, không báo đã hoàn trước kết quả.

Ba tiêu chí mẫu:

- Cho trước K-D đã được chấp nhận, khi hai lần truyền lại K-D/Q9 cạnh tranh, thì chỉ một O-D và một tập giữ tồn/ưu đãi hợp lệ; việc danh sách chưa cập nhật không làm tăng số đơn.
- Cho trước PAY-D chưa rõ kết quả, khi khách lấy lại kết quả tạo, thì không khởi tạo một yêu cầu thu độc lập mới, màn hình thể hiện đang xác minh tiền thay vì mời trả lần nữa.
- Cho trước O-D đã hủy và thu muộn 690.000 được xác minh, khi nhận thông báo lặp, thì không hồi sinh hoặc giữ lại hàng; chỉ một khoản thu 690.000 và một nghĩa vụ hoàn tương ứng theo chính sách, kết quả hoàn cập nhật từ bằng chứng thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã tạm lúc tiếp nhận chưa đủ để nói đơn đã được chấp nhận?
2. Lỗi hết thời gian chờ cho biết điều gì về phản hồi, và chưa cho biết điều gì về hàng hoặc tiền?
3. Vì sao cùng một mã đơn vẫn có thể che giấu tác động trùng sau phục hồi?
4. Có thể vừa giữ nguyên kết quả tạo gốc vừa hiển thị trạng thái tiền khác lần đầu không? Vì sao?
5. Khi bộ nhớ tạm của nhà cung cấp không còn nhận ra khóa, vì sao không tự coi lần quay lại là ý định mới?
6. Khách mất khóa trên máy nhưng còn ảnh chụp tổng tiền có đủ để nhân viên tạo lại hoặc mở toàn bộ đơn không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã tạm chỉ chứng minh một đối tượng tiếp nhận theo hợp đồng đã có. Chấp nhận còn cần quyết định vượt cửa kiểm tra hàng, ưu đãi và các điều kiện của mô hình bán; phải truy nguồn quyết định thay vì suy từ việc đã cấp mã.
2. Chỉ biết phía chờ chưa nhận được phản hồi đúng hạn. Quyết định tạo, giữ hàng hoặc khoản thu có thể đã có hiệu lực; vì vậy cần trạng thái chưa lấy được kết quả và đường xác minh, không tuyên bố thất bại hay chạy tác động mới.
3. Bước tạo có thể nhận diện cùng ý định nhưng các bước con lại giữ tồn, dùng mã hoặc khởi tạo thu mỗi lần truyền. Một đơn là điều kiện cần chứ chưa đủ; từng sổ phải đối chiếu danh tính và lượng/tiền hiệu lực của chính tác động.
4. Có. Mã đơn, bản xác nhận và tổng chấp nhận thuộc sự kiện gốc; thu hoặc hoàn là diễn biến sau đó. Trình bày hai lớp cùng thời điểm xác minh giúp giữ lịch sử đúng và chọn hành động hiện tại an toàn, thay vì phát lại lời mời thanh toán đã lỗi thời.
5. Hết hạn lưu khóa của dịch vụ không xóa cam kết mua đã có. Cần quan hệ ý định–đơn bền vững hoặc nhánh xác minh; chỉ một lần xác nhận mua mới rõ ràng mới là căn cứ xét giao dịch mới, theo giá, tồn và ưu đãi hiện hành.
6. Không. Hai lần mua có thể cùng tiền và cùng giỏ; ảnh cũng không xác lập quyền xem đơn. Cần xác minh chủ thể, phạm vi và quan hệ ý định/đơn/tiền bằng dữ liệu được phép; chưa đủ thì mở công việc đối soát, không yêu cầu thông tin thẻ đầy đủ hoặc tự tạo thay.

</details>

## Checklist nghiệm thu

- [ ] Chốt rõ sự kiện chấp nhận đơn, phân biệt mã tiếp nhận với quyết định mua có hiệu lực.
- [ ] Giữ được danh tính lần xác nhận và bản dữ kiện gốc qua tải lại tab hoặc khởi động lại ứng dụng.
- [ ] Cùng khóa và dữ kiện trả đúng đơn gốc; khác dữ kiện báo không khớp và không sửa ngầm cam kết.
- [ ] Không dùng danh sách đơn, email hoặc ảnh lỗi làm nguồn duy nhất để phủ định quyết định tạo.
- [ ] Kiểm thử nhiều lần gửi cạnh tranh: chỉ một đơn, lượng giữ không tăng và không dùng thêm lượt ưu đãi.
- [ ] Kiểm tra tiếp tục đúng luồng tiền hiện có; kết quả tiền chưa rõ không khởi tạo thu độc lập.
- [ ] Thông báo lặp cùng CH-826 không tăng số đã thu quá 780.000 đồng trong ca chính.
- [ ] Lấy lại kết quả không tự gia hạn giữ, hồi sinh đơn đã hủy hoặc tước hàng đã cấp cho người khác.
- [ ] Sau hoàn một áo, đối chiếu 780.000 − 270.000 = 510.000 từ phân bổ gốc và bằng chứng hoàn thành công.
- [ ] Tách kết quả tạo bất biến khỏi trạng thái hiện tại; không hiển thị lời mời trả tiền đã lỗi thời.
- [ ] Có đường đối soát gắn đúng đơn và người phụ trách khi thiếu tác động bắt buộc, mất khóa hoặc hết thời hạn lưu tạm.
- [ ] Tra kết quả kiểm tra cả chủ thể và phạm vi, chỉ lộ trường cần thiết; biết khóa không đồng nghĩa có quyền xem đơn.

## 12. Bản bàn giao ngắn cho luồng mất phản hồi

Một bản phân tích đủ dùng không chỉ ghi “thêm idempotency”. Nó cần chốt:

- Sự kiện nào tạo danh tính lần xác nhận và bản dữ kiện nào được ràng buộc.
- Cửa nào có quyền quyết định đơn được chấp nhận, với điều kiện hàng/ưu đãi/tiền cụ thể.
- Cách khôi phục cùng ý định khi tab, ứng dụng hoặc kết nối mất trước khi khách nhận kết quả.
- Ma trận cho đã chấp nhận, đã từ chối, đang xử lý, không khớp và thiếu bằng chứng.
- Quan hệ bền vững nối ý định, đơn, giữ tồn, dùng ưu đãi, luồng tiền và thông báo.
- Phần kết quả tạo bất biến và phần trạng thái hiện tại cần được xác minh mới.
- Cách xử lý tiền tới muộn, đơn đã hủy và một tác động bắt buộc chưa hoàn tất.
- Thông điệp cùng hành động tiếp theo theo từng mức biết; quyền xem và trường dữ liệu được lộ.
- Bộ tiêu chí kiểm tra từng sổ tác động, không chỉ đếm đơn.

Dấu hiệu khôi phục đúng là khách đi từ “chưa biết mình đã mua được chưa” đến một kết quả có bằng chứng mà không phải chịu thêm một cam kết mua hoặc một lần thu ngoài ý định. Lỗi kết nối có thể lặp, nhưng nó không được tự nhân hàng, tiền hay quyền lợi.

## Tài liệu tham khảo

1. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cách nhận diện yêu cầu gửi lại, dữ kiện không khớp và giới hạn lưu khóa theo phiên bản API; không lấy thời hạn của nhà cung cấp làm tuổi đời cam kết mua của cửa hàng.
2. [Stripe — The Payment Intents API](https://docs.stripe.com/payments/payment-intents): Tra việc tiếp tục luồng tiền sau gián đoạn và theo dõi kết quả hiện tại; dùng để đối chiếu quan hệ lần mua–luồng thanh toán, không đồng nhất tạo đơn với thu thành công.
3. [Amazon Builders’ Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): Tra danh tính ý định do phía gọi cung cấp, phản hồi tương đương và tác động khi thử lại; tham khảo để phân biệt phục hồi cùng lần mua với hai lần mua có dữ kiện giống nhau.
