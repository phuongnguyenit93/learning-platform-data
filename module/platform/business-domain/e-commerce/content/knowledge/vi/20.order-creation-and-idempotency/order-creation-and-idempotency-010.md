# Xử lý thanh toán đã khởi tạo nhưng kết quả tạo đơn còn chưa xác định

> **Trọng tâm bài học:** Khôi phục đúng kết quả lần xác nhận mua khi thanh toán đã khởi tạo nhưng đơn chưa rõ với khách, tách bằng chứng đơn, tiền và quyền giữ. **Nguyên tắc cốt lõi:** Không suy thất bại từ mất phản hồi và không suy đã chấp nhận đơn từ việc có phiên thanh toán; chỉ tiếp tục hoặc bù theo quyết định và tác động đã xác minh.

## Mục tiêu học tập

- Phân biệt phiên thanh toán, quyền thu, khoản thu và kết quả chấp nhận đơn bằng bằng chứng của từng đối tượng.
- Thiết kế ma trận phục hồi cho kết quả đã chấp nhận, đã dừng và còn chưa rõ mà không tạo lần mua hoặc tác động tiền mới ngoài ý định.
- Đối chiếu riêng đơn, quyền hàng, ưu đãi, thu và hoàn sau mất phản hồi, nhận thông báo lặp hoặc có hai khoản thu thật.
- Xác định hành động được phép khi quyền hàng cuối hết trước khi tiền được xác minh, không lấy lại quyền đã cấp hợp lệ cho người khác.
- Viết tiêu chí nghiệm thu và bản phản hồi tách kết quả đặt gốc khỏi tình hình tiền, giao và hậu mãi hiện tại.

## 1. Bắt đầu từ hai câu hỏi độc lập: đã có đơn chưa và tiền đang ở đâu?

Khách chọn một giỏ hàng, xác nhận mua rồi được chuyển sang bước thanh toán. Màn hình bị đóng trước khi hiện mã đơn. Khi mở lại, khách thấy ứng dụng ngân hàng có một thông tin giao dịch, còn trang bán hàng chỉ báo “đang kiểm tra”. Nếu hệ thống coi lần đặt trước là thất bại và mời khách thanh toán lại ngay, khách có thể bị thu tiền hai lần. Nếu chỉ dựa vào thông tin thanh toán để tạo một đơn mới, cửa hàng có thể nhận một cam kết giao hàng không còn tồn hoặc không còn quyền ưu đãi hợp lệ.

Đề bài cần giải quyết là **một quá trình đã có tác động bên ngoài, nhưng kết luận tạo đơn còn chưa rõ với một hoặc nhiều bên**. Công việc phân tích không phải chọn một nhãn chung cho toàn bộ quá trình. Cần xác định riêng:

- Lần xác nhận mua nào đang được hỏi đến, dựa trên bản dữ liệu nào khách đã đồng ý?
- Đơn chuẩn đã tồn tại và được chấp nhận hay mới có yêu cầu hoặc bản nháp?
- Thanh toán mới được khởi tạo, đang chờ khách, đang được cấp quyền thu, đã thu thành công hay đã kết thúc không thu?
- Quyền giữ hàng và quyền dùng ưu đãi đang còn hiệu lực, đã chuyển sang đơn hay đã được giải phóng?
- Hành động nào được phép tiếp tục; hành động nào phải chờ hoặc chuyển đối soát?

Một kết quả chưa đến được trình duyệt không chứng minh quyết định nghiệp vụ chưa xảy ra. Ngược lại, việc khách từng mở màn hình thanh toán cũng không chứng minh hệ thống đã thu tiền hoặc đã chấp nhận đơn.

Bài học dùng các mô hình và số liệu giả định để thiết kế quy tắc thương mại điện tử. Các tên trạng thái, thời hạn giữ và chính sách hủy trong ví dụ là lựa chọn của ca học tập, không phải bảo đảm của một cổng thanh toán hay quy định áp dụng chung.

## 2. Phân biệt những đối tượng thường bị gộp vào “giao dịch”

### 2.1. Danh tính của ý định mua không phải danh tính lần thanh toán

| Đối tượng | Câu hỏi nó trả lời | Điều không được suy ra chỉ từ đối tượng này |
| :--- | :--- | :--- |
| Lần xác nhận mua `PI` | Khách đã xác nhận mua gì, trong phạm vi cửa hàng và chủ thể nào? | Có đơn được chấp nhận hoặc tiền đã thu |
| Bản xác nhận `V` | Giá, số lượng, người nhận và quyền lợi nào đã được khách chấp thuận? | Bản giỏ hiện tại vẫn giống bản này |
| Yêu cầu tạo đơn `CR` | Hệ thống đang thực hiện quyết định nào cho lần xác nhận đó? | Mỗi lần truyền `CR` là một lần mua mới |
| Đơn chuẩn `O` | Cam kết thương mại nào đã được ghi nhận? | Mọi tác động hàng và tiền đã hoàn tất |
| Hồ sơ thanh toán `P` | Nghĩa vụ trả tiền của lần mua được tổ chức thế nào? | Mỗi lần khách quay lại đều cần hồ sơ mới |
| Lần thử thanh toán `A` | Một lần tương tác với phương thức hoặc bên xử lý có kết quả gì? | Thất bại của `A1` làm thất bại mọi lần thử khác |
| Khoản thu `C` | Bao nhiêu tiền thực tế đã được xác nhận thu, thuộc nguồn nào? | Khách được giao hàng dù lần mua chưa được chấp nhận |
| Quyền giữ hàng `H` | Phần số lượng nào đang được dành cho lần mua hoặc đơn nào? | Có hàng chỉ vì đã có tiền |
| Quyền ưu đãi `B` | Lượt mã, điểm hoặc ngân sách nào đang được giữ hoặc đã dùng? | Tên mã còn xuất hiện trên màn hình là quyền còn hiệu lực |
| Nghĩa vụ hoàn `R` | Cửa hàng còn phải trả lại bao nhiêu, vì căn cứ gì? | Khách đã nhận tiền hoặc một lần thử hoàn đã thành công |

Một lần xác nhận mua có thể có nhiều lần truyền để hỏi hoặc khôi phục kết quả. Hồ sơ thanh toán cũng có thể có nhiều lần thử theo chính sách. Phân tích phải giữ quan hệ giữa các đối tượng thay vì đặt một `status` rồi bắt tất cả cùng nhận giá trị `SUCCESS` hoặc `FAILED`.

**Khóa chống trùng không phải giấy phép truy cập.** Khi khách quay lại bằng mã theo dõi, hệ thống vẫn phải xác minh chủ thể và phạm vi được phép xem. Không được trả dữ liệu đơn của người khác chỉ vì người hỏi biết một mã yêu cầu.

### 2.2. “Đã khởi tạo” có thể chỉ là một bước rất sớm

| Bằng chứng đang có | Cách hiểu an toàn trong hợp đồng nghiệp vụ | Chưa được phép kết luận |
| :--- | :--- | :--- |
| Đã tạo hồ sơ thanh toán nội bộ | Có một hồ sơ theo dõi nghĩa vụ và lần thử | Bên ngoài đã nhận yêu cầu hoặc đã thu |
| Có phiên để khách tiếp tục | Khách có một bước tương tác còn có thể thực hiện theo điều kiện của phiên | Đơn đã được chấp nhận hoặc tiền đã thu |
| Khách bấm xác nhận trên màn hình bên ngoài | Có hành vi của khách cần đối chiếu | Thành công cuối cùng ở phía thu tiền |
| Có quyền thu được xác nhận | Có một quyền thu trong phạm vi và thời hạn đã định nghĩa | Tiền đã được thu thành công |
| Có kết quả thu thành công đã xác minh | Có khoản tiền thực tế theo định nghĩa nguồn đối chiếu | Cam kết giao được tự hình thành hoặc tồn tự được phục hồi |
| Có yêu cầu hủy thanh toán | Đang muốn ngăn một tác động tiếp tục | Tác động đã bị ngăn hoặc tiền chắc chắn chưa thu |
| Lần thử báo lỗi hoặc hết hạn hiển thị | Cần đọc nghĩa chính xác của kết quả và các lần thử liên quan | Toàn bộ nghĩa vụ thanh toán đã chấm dứt |

Tên hiển thị trên ứng dụng ngân hàng, ảnh chụp màn hình hoặc lời kể của khách là dữ liệu hỗ trợ tra cứu. Chúng không nên tự thay thế bằng chứng xác minh mà cửa hàng đã quy định để công nhận khoản thu, hủy quyền thu hoặc hoàn tiền. Nhân viên không được dùng việc khách gửi ảnh để lập thêm một khoản thu nội bộ.

## 3. Chọn mô hình chấp nhận trước khi thiết kế luồng phục hồi

### 3.1. Ba mô hình có thể dẫn tới ba cách xử lý đúng khác nhau

| Mô hình giả định | Quan hệ giữa chấp nhận và thanh toán | Ý nghĩa của việc tiền đến trước khi tìm được đơn |
| :--- | :--- | :--- |
| Chấp nhận trước, thu sau | Đơn được chấp nhận trên căn cứ hàng và điều kiện thương mại; thu là nghĩa vụ tiếp theo | Phải tìm đơn chuẩn hoặc điều tra thiếu liên kết, không mặc nhiên tạo đơn thứ hai |
| Chấp nhận sau khi có quyền thu | Chỉ chốt đơn khi các điều kiện gồm quyền thu đã đủ; thu thực tế có thể là bước sau | Phải phân biệt quyền thu với tiền đã thu và xác định quyết định chấp nhận đã chốt chưa |
| Chấp nhận sau khi thu | Khoản thu là một trong các tiền đề của quyết định chấp nhận | Có thể tồn tại tiền đã thu nhưng yêu cầu mua chưa được chấp nhận; cần quy tắc hoàn hoặc phục hồi có kiểm soát |

Không có một câu “đã thu thì tạo đơn” phù hợp với mọi mô hình. Dù chọn mô hình nào, hợp đồng phải trả lời trường hợp **một điều kiện khác không còn đạt sau khi bước tiền đã tiến xa hơn dự kiến**.

Ví dụ, khi chỉ còn một sản phẩm, tiền thành công không tự tạo thêm sản phẩm. Nếu quyền giữ của khách A đã hết và đã cấp hợp lệ cho B, yêu cầu của A không được chiếm lại quyền của B chỉ vì nhận thông tin thu tiền muộn.

### 3.2. Ca tham chiếu của bài học

Các phần tiếp theo dùng chính sách giả định sau:

1. Khi xác nhận mua, hệ thống chốt bản dữ liệu khách đồng ý, tạo danh tính lần mua và giữ quyền hàng, ưu đãi trong thời hạn công bố.
2. Sau khi xác minh đã thu đủ và các quyền còn hợp lệ, hệ thống mới chốt quyết định chấp nhận đơn.
3. Quyết định chấp nhận có một kết quả chuẩn cho lần mua: một đơn được chấp nhận, từ chối, hoặc còn đang xác minh. Mất phản hồi không tự đổi kết quả đó.
4. Kho chưa được bàn giao khi đơn chưa được chấp nhận theo cửa của mô hình này.
5. Nếu chưa chấp nhận và quá trình đã được kết luận không thể tiếp tục, tiền đã thu phải đi vào nghĩa vụ hoàn có theo dõi. Quyền thu chưa dùng phải được xử lý theo khả năng và kết quả xác minh tương ứng, không gọi mọi trường hợp là “hoàn tiền”.
6. Cửa chấp nhận và cửa kết luận dừng phải loại trừ lẫn nhau trên cùng phiên quyết định. Khi kết quả giữa các thành phần mâu thuẫn, hồ sơ vào ngoại lệ, không vừa giao hàng vừa bù trừ như một quá trình thất bại.

Các cửa hàng chọn mô hình khác phải sửa điều kiện này một cách minh bạch. Không được giữ phần hiển thị của mô hình chấp nhận trước rồi áp quy tắc bù của mô hình chấp nhận sau thu.

## 4. Lập bản đồ trạng thái theo các trục và mức độ chắc chắn

### 4.1. Trục tạo đơn

- **Đang tiếp nhận:** đã biết danh tính lần mua, chưa có kết luận chấp nhận hoặc từ chối.
- **Đang xác minh kết quả:** một phần bằng chứng bị thiếu hoặc xung đột, chưa đủ căn cứ trả kết luận cuối.
- **Đã chấp nhận:** có quyết định hiệu lực và đơn chuẩn liên kết.
- **Đã từ chối/dừng trước chấp nhận:** có quyết định cuối trong phạm vi đã định nghĩa, còn có thể có nghĩa vụ xử lý tiền.

“Đang xác minh” là một trạng thái có chủ sở hữu, bước tiếp theo và hạn xử lý, không phải nơi cất hồ sơ vô thời hạn. Cũng không được dùng nó để che một quyết định chấp nhận đã biết chắc chỉ vì một thông báo chưa gửi được.

### 4.2. Trục tiền

Cần phân biệt ít nhất: chưa có tác động ngoài; chờ khách; đang xử lý/chưa rõ; quyền thu đã được xác nhận; đã thu thành công; kết thúc không thu; hủy quyền thu đang chờ; hủy quyền thu đã xác nhận; nghĩa vụ hoàn được lập; hoàn đang xử lý; hoàn thành công; hoàn thất bại còn nghĩa vụ.

Không nhất thiết phải hiển thị tất cả tên kỹ thuật cho khách. Nhưng mô hình nghiệp vụ cần giữ chúng hoặc cách biểu diễn tương đương để không đánh đồng:

- Chưa thu với đã thu rồi hoàn.
- Yêu cầu ngừng với ngừng đã được xác nhận.
- Hoàn được duyệt với hoàn đã thành công.
- Thất bại của lần thử với kết luận của nghĩa vụ tiền.

### 4.3. Ma trận diễn giải một số tổ hợp

| Kết quả đơn | Bằng chứng tiền | Tình hình hàng và ưu đãi | Hướng xử lý theo ca tham chiếu |
| :--- | :--- | :--- | :--- |
| Chưa xác định | Mới có phiên thanh toán | Quyền còn hiệu lực | Khôi phục cùng lần mua, hỏi kết quả; không mở nghĩa vụ thu mới mặc định |
| Chưa xác định | Kết quả tiền chưa rõ | Quyền sắp hết | Theo dõi cả quyết định và quyền; áp chính sách hết hạn đã định, không giả định tiền thất bại |
| Đã chấp nhận | Đã thu đủ, đúng nguồn | Quyền đã gắn vào đơn | Trả đơn chuẩn và tình hình hiện tại; không thu hoặc giữ thêm |
| Chưa xác định | Đã thu thành công | Quyền còn, chưa có quyết định cuối | Đối chiếu để hoàn tất quyết định một lần nếu đủ mọi điều kiện; không tạo đơn mới ngoài lần mua |
| Đã dừng trước chấp nhận | Chưa thu, đã xác nhận không còn khả năng thu của tác động đang xét | Quyền đã giải phóng | Trả kết quả dừng rõ ràng; cho mua mới theo xác nhận mới |
| Đã dừng trước chấp nhận | Đã thu thành công | Quyền đã cấp hợp lệ cho người khác | Giữ quyết định dừng và lập/theo dõi nghĩa vụ hoàn; không giành lại hàng |
| Đã chấp nhận | Có thêm khoản thu thật ngoài nghĩa vụ | Hàng chỉ thuộc một đơn | Ngoại lệ tiền thừa; xử lý từng khoản có căn cứ, không sinh đơn thứ hai để ép khớp tiền |
| Dừng ở một nơi, chấp nhận ở nơi khác | Có thể đã thu | Bằng chứng xung đột | Chặn tác động nguy hiểm mới, xác định quyết định hiệu lực, có người chịu trách nhiệm đối soát |

Bảng không biến “chặn” thành đóng băng mọi hoạt động. Ví dụ, vẫn được nhận bằng chứng muộn, cho khách xem tình hình đã xác minh và thực hiện hoàn theo nghĩa vụ đã rõ. Chỉ các tác động cần điều kiện chưa xác minh mới phải chờ.

## 5. Liên kết và bằng chứng tối thiểu để phục hồi được kết quả

### 5.1. Đầu hồ sơ cần tìm được từ cả hai phía

Khách có thể cung cấp mã theo dõi mua, trong khi bộ phận tiền chỉ có mã hồ sơ thanh toán hoặc khoản thu. Thiết kế cần hỗ trợ tra ngược về cùng một lần mua trong đúng phạm vi cửa hàng, chủ thể, tiền tệ và môi trường.

| Nhóm dữ liệu | Nội dung cần đặc tả | Giá trị đối chiếu |
| :--- | :--- | :--- |
| Nhận diện lần mua | Mã lần xác nhận, chủ thể, cửa hàng/kênh, bản xác nhận, kết quả chuẩn | Phân biệt gửi lại với mua lần nữa |
| Nội dung đã đồng ý | Dòng, biến thể, số lượng, giá, phân bổ ưu đãi, phí, tiền tệ, tổng phải trả | Phát hiện cùng mã nhưng khác ý nghĩa và giải thích tiền |
| Quyết định | Phiên quyết định, kết quả, căn cứ và thời điểm hiệu lực, đơn chuẩn nếu có | Xác định đã chấp nhận hay đã dừng |
| Tiền | Hồ sơ, từng lần thử, nguồn, mã tham chiếu, số tiền, tiền tệ, kết quả đã xác minh | Phân biệt thông báo lặp với nhiều khoản tiền thật |
| Quyền | Mã giữ, số lượng theo dòng, lượt ưu đãi, chủ thể sở hữu, thời hạn, kết quả chuyển/gỡ | Không giữ hoặc giải phóng trùng |
| Bù trừ | Nghĩa vụ, căn cứ, phạm vi tiền/hàng/quyền, các lần thử, phần còn mở | Không coi bấm hoàn là hoàn xong |
| Theo dõi | Tình trạng tra cứu, lần kiểm tra gần nhất, người/nhóm xử lý, hạn bước tiếp theo | Hồ sơ chưa rõ có đường thoát |

Không đưa mã bí mật, thông tin đăng nhập hay đầy đủ dữ liệu thanh toán nhạy cảm vào hồ sơ hỗ trợ. Nhân viên cần tham chiếu và trạng thái đủ làm việc, không cần biết thông tin giúp chi trả thay khách.

### 5.2. Một bản phản hồi khôi phục phải có hai lớp

**Lớp kết quả đặt gốc** trả lời lần xác nhận đó đã đi tới đâu. Nếu có đơn được chấp nhận, mã đơn và bản xác nhận phải nhất quán. **Lớp tình hình hiện tại** trả lời đơn đã giao, đã hủy một phần hoặc đang hoàn bao nhiêu ở thời điểm tra cứu.

Ví dụ, lần đặt ban đầu chốt tổng 750.000 đồng. Một tuần sau, khách đã trả một áo và đã được hoàn 270.000 đồng. Khi tra cùng mã mua, không trả kết quả “lần đặt thất bại” chỉ vì khoản hoàn xuất hiện. Cũng không trả “cần trả 750.000 đồng” như một yêu cầu thu mới. Phải cho thấy đơn gốc được chấp nhận, đã thu 750.000, đã hoàn 270.000, thu ròng 480.000 cùng phạm vi từng số.

## 6. Thiết kế luồng khôi phục khi khách quay lại

### 6.1. Trình tự quyết định nghiệp vụ

```mermaid
flowchart TD
    A["Khách hỏi lại đúng danh tính lần mua"] --> B{"Có quyền truy cập và đúng bản xác nhận?"}
    B -- "Không" --> X["Từ chối hoặc báo xung đột; không lộ dữ liệu"]
    B -- "Có" --> C["Đọc quyết định chuẩn và đối chiếu tiền, hàng, ưu đãi"]
    C --> D{"Kết quả quyết định đã xác minh?"}
    D -- "Đã chấp nhận" --> E["Trả đơn chuẩn và tình hình hiện tại; không lặp tác động"]
    D -- "Đã dừng" --> F["Giữ kết quả dừng; kiểm tác động tiền và quyền còn mở"]
    F --> G{"Có khoản thu thành công cần trả?"}
    G -- "Có" --> H["Theo dõi cùng nghĩa vụ hoàn và đúng nguồn thu"]
    G -- "Chưa có hoặc chưa rõ" --> I["Xác minh hoặc kết thúc quyền thu theo bằng chứng"]
    D -- "Chưa rõ" --> J["Theo dõi kiểm tra, người phụ trách và hạn xử lý"]
    J --> K{"Đủ điều kiện tiếp tục cùng nghĩa vụ?"}
    K -- "Chưa đủ" --> L["Giữ kết quả chưa rõ; không ép thanh toán lại"]
    K -- "Đủ" --> M["Chốt một quyết định hiệu lực; bảo vệ tác động cũ đến muộn"]
```

Khôi phục một phiên còn dùng được là lựa chọn trải nghiệm, không phải nghĩa vụ phải mở lại đúng trang ngoài đã hết hạn. Nếu cần bước tương tác thay thế, BA phải nêu rõ bước đó thuộc cùng nghĩa vụ hay một lần mua mới, cách ngăn tác động cũ đến muộn gây thu chồng và thời điểm được cấp lần thử mới.

### 6.2. Quy tắc cho các nút và lời nhắn

| Tình hình đã xác minh | Nên cho khách làm gì? | Không nên làm gì? |
| :--- | :--- | :--- |
| Đơn đã chấp nhận | Xem đúng đơn, xem thanh toán và lịch sử hiện tại | Hiển thị lại nút đặt/thu như chưa từng mua |
| Chờ khách ở một bước tiền còn hợp lệ | Tiếp tục đúng bước đã liên kết, hoặc chọn kết thúc theo chính sách rõ | Tạo lần mua mới chỉ vì trang vừa tải lại |
| Kết quả thu chưa rõ | Xem mã theo dõi, kiểm tra lại, liên hệ hỗ trợ có sẵn hồ sơ | Báo “chưa trừ tiền” hoặc ép bấm thanh toán lại |
| Dừng và hoàn đang chờ | Xem số tiền, phương thức tham chiếu đã che, trạng thái và mốc hỗ trợ | Báo tiền đã về chỉ vì lệnh hoàn được nhận |
| Dừng và xác minh không có nghĩa vụ tiền còn mở | Bắt đầu một lần mua mới, xem lại giá và quyền hiện tại | Dùng lại kết quả cũ để hứa giữ giá/tồn vô hạn |

Lời nhắn mẫu khi chưa rõ: “Yêu cầu mua M-840 đang được kiểm tra với thanh toán đã liên kết. Chưa cần thanh toán lại. Bạn có thể đóng trang và dùng mã này để xem kết quả.” Đây là thông điệp về hành động an toàn, không khẳng định tiền đã hoặc chưa bị trừ.

Lời nhắn cần đi kèm đường dẫn/màn hình tra cứu thực sự dùng được, trạng thái cập nhật và cách được hỗ trợ nếu vượt thời hạn dự kiến. Không hứa thời gian tiền về nếu dữ liệu chỉ cho biết đã gửi yêu cầu hoàn.

## 7. Chốt dừng, tiếp tục và bù trừ mà không tạo hai kết quả trái nhau

### 7.1. Đừng dùng hết thời gian đợi của màn hình làm quyết định dừng

Có ít nhất bốn mốc có thể khác nhau:

- Thời gian trình duyệt sẵn sàng chờ một phản hồi.
- Thời hạn của bước khách tương tác với thanh toán.
- Thời hạn quyền giữ hàng hoặc giữ lượt ưu đãi.
- Hạn nghiệp vụ để quyết định tiếp tục, từ chối hoặc chuyển can thiệp.

Một mốc đến hạn không tự kết luận mọi tác động khác đã chấm dứt. Khi quyền hàng hết, đơn có thể chưa được chấp nhận nhưng tiền vẫn đang xử lý. Cần kết quả “dừng tạo đơn, còn theo dõi tiền” thay vì xóa hồ sơ.

### 7.2. Ba điều kiện cần kiểm trước khi thử thanh toán tiếp

1. **Nghĩa vụ còn cần tiền:** lần mua chưa bị kết luận dừng, hoặc đơn được chấp nhận còn thiếu tiền theo chính sách của mô hình.
2. **Tác động cũ có kết quả đủ chắc:** biết phần nào còn có thể thu, phần nào đã thu và phần nào không thể tiếp tục. “Không thấy” trong một màn hình không đủ.
3. **Có kiểm soát khi kết quả muộn đến:** nếu tác động trước vẫn có thể thành công, thiết kế phải có cách ngăn hoặc phát hiện tiền thừa và xử lý trách nhiệm. Không lấy một khóa mới làm bằng chứng rằng tiền cũ không còn đến.

Ngay cả khi hai lần thử là hợp lệ, tổng các khoản thu thực tế vẫn phải đối chiếu với nghĩa vụ. Một lần thử mới không được làm hồ sơ cũ biến mất.

### 7.3. Bù theo tác động đã có bằng chứng

| Bằng chứng sau khi quyết định không chấp nhận đã có hiệu lực | Tác động cần giải quyết | Điều phải theo dõi tới cuối |
| :--- | :--- | :--- |
| Chưa gửi tác động tiền ra ngoài | Không có khoản tiền để hoàn | Xác nhận không có tác động treo khác thuộc lần mua |
| Đã tạo phiên nhưng chưa biết có thể tiếp tục thu không | Kết thúc/ngăn tiếp tục theo hợp đồng và kiểm tra kết quả | Không chỉ đóng trang rồi coi đã xong |
| Có quyền thu chưa dùng | Xử lý quyền đó theo khả năng và kết quả xác nhận | Phân biệt yêu cầu hủy với hủy thành công |
| Đã thu thành công | Lập nghĩa vụ hoàn đúng khoản thu, số tiền và tiền tệ | Hoàn chờ, hoàn thành công, thất bại còn nghĩa vụ |
| Kết quả tiền chưa rõ | Đối soát, nhận bằng chứng muộn, giữ trách nhiệm xử lý | Không hoàn một khoản tưởng tượng hoặc thu thêm để ép rõ |
| Đã giữ hàng/ưu đãi thuộc lần mua | Giải phóng đúng quyền còn hiệu lực, không chạm quyền người khác | Thông báo trùng không giải phóng thêm hoặc tăng tồn hai lần |

Bù trừ không có nghĩa quay ngược tất cả như chưa từng có gì xảy ra. Khoản thu và khoản hoàn đều phải còn trong lịch sử. Tương tự, giải phóng một quyền đã hết hoặc đã chuyển không được làm tăng lại lượng khả dụng hai lần.

## 8. Ví dụ hoàn chỉnh: tiền đã thu, phản hồi đặt hàng bị mất

### 8.1. Dữ kiện đã chốt

Lần xác nhận `PI-840` của khách K, bản `V7`, có các cấu phần:

| Dòng | Số lượng | Đơn giá | Tiền trước giảm | Giảm đã phân bổ | Tiền hàng thực trả |
| :--- | ---: | ---: | ---: | ---: | ---: |
| L1 — Áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 — Bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 |  | 800.000 | 80.000 | 720.000 |

Phí giao đã chốt là 30.000 đồng cho toàn đơn. Tổng phải trả là **750.000 đồng**. Mỗi áo thực trả 270.000; bình thực trả 180.000. Ca giả định không có khoản thuế hay phụ phí tách riêng, không hoàn phí giao khi trả một áo và không tính lại giảm giá phần hàng giữ.

Quyền `H-840` giữ đủ ba đơn vị theo dòng; `B-840` giữ một lượt mã hợp lệ. Hồ sơ `P-840` có lần thử `A1`, liên kết đúng `PI-840/V7`. Chính sách của ca là chấp nhận sau khi xác minh đã thu đủ, với các quyền vẫn hợp lệ như phần 3.

### 8.2. Chuỗi sự kiện của nhánh chính

| Mốc | Bằng chứng | Diễn giải nghiệp vụ | Tác động được phép |
| :--- | :--- | :--- | :--- |
| T0 | Khách xác nhận V7, H-840 và B-840 được cấp | Đang xử lý lần mua PI-840 | Một bộ quyền cho một lần xác nhận |
| T1 | A1 đã được khởi tạo | Chưa biết thu thành công | Không cho kho giao vì mới mở bước tiền |
| T2 | Khoản `C-840` thu thành công 750.000 được xác minh | Tiền đủ; phải kiểm các điều kiện chấp nhận còn lại | Đối chiếu tiền, hàng, ưu đãi, phiên quyết định |
| T3 | Quyết định `D-840` chấp nhận, đơn chuẩn `O-840` được chốt | Lần mua thành công về thương mại | Chuyển quyền sang đơn đúng một lần, cho tiến trình thực hiện tiếp |
| T4 | Phản hồi tới trình duyệt bị mất | Khách chưa biết; kết quả chuẩn không đổi | Giữ hồ sơ, cho tra cứu; không tạo PI hoặc O mới |
| T5 | Khách mở lại bằng PI-840/V7 | Cùng lần xác nhận | Trả O-840 và thông tin đã thu; không mở A2 mặc định |
| T6 | Nhận hai thông báo khác mã cùng mô tả C-840 | Hai lần giao tin cho một khoản thu thật | Tổng thu vẫn 750.000, không tạo thêm đơn hoặc hàng giữ |

Điểm quan trọng là T4 chỉ mô tả việc giao phản hồi. Nó không phải thời điểm “hủy” T3. Nếu hỗ trợ chỉ nhìn màn hình lỗi của khách rồi tạo đơn bù, cửa hàng sẽ có hai cam kết cho một lần mua.

### 8.3. Trả một phần sau khi đơn đã giao

Đơn O-840 được giao đúng ba đơn vị. Sau đó khách trả một áo L1, theo chính sách ca được hoàn 270.000 đồng. Tạo nghĩa vụ `R-840-1` 270.000 và lần thử hoàn liên kết C-840.

| Chỉ tiêu | Khi hoàn đang chờ | Khi hoàn thành công |
| :--- | ---: | ---: |
| Tổng thu thành công | 750.000 | 750.000 |
| Hoàn thành công | 0 | 270.000 |
| Hoàn đang xử lý | 270.000 | 0 |
| Thu ròng theo giao dịch đã thành công | 750.000 | 480.000 |
| Nghĩa vụ hoàn còn phải giải quyết | 270.000 | 0 |

Khi đang chờ, không báo thu ròng thực tế là 480.000 như tiền đã được trả xong. Có thể hiển thị thêm giá trị dự kiến sau hoàn, nhưng phải ghi rõ đó là dự kiến. Sau hoàn thành công:

```text
Hàng khách giữ = 1 áo × 270.000 + 1 bình × 180.000 = 450.000
Phí giao giữ lại = 30.000
Thu ròng = 750.000 − 270.000 = 480.000
Đối chiếu: 450.000 + 30.000 = 480.000
```

Nhận lại thông báo thành công của khoản hoàn không tạo thêm R mới và không cộng thêm 270.000. Sửa địa chỉ hồ sơ khách hoặc giá danh mục sau đó cũng không làm thay đổi phân bổ gốc của lần trả này.

### 8.4. Bản bàn giao kết quả khôi phục

Một đặc tả đầu ra nghiệp vụ có thể mô tả như sau; đây là mẫu trao đổi ý nghĩa, không phải hợp đồng API của nhà cung cấp:

```json
{
  "purchase_confirmation": "PI-840",
  "confirmed_snapshot": "V7",
  "original_creation_outcome": "ACCEPTED",
  "canonical_order": "O-840",
  "original_order_total_vnd": 750000,
  "successful_collection_vnd": 750000,
  "successful_refund_vnd": 270000,
  "pending_refund_vnd": 0,
  "net_successful_money_vnd": 480000,
  "current_view": "GIAO_DU_CO_TRA_MOT_AO",
  "allowed_next_action": "VIEW_ORDER_AND_REFUND_HISTORY",
  "new_payment_required": false
}
```

Bản phản hồi không chứa đầy đủ thông tin nguồn tiền. Quyền truy cập được kiểm tra trước khi hiển thị. Trạng thái hiện tại có thể thay đổi, còn việc PI-840 đã hình thành O-840 không bị viết lại thành thất bại do một lần trả hàng sau giao.

### 8.5. Vì sao chọn cách tổ chức này?

1. **Giữ một danh tính lần mua xuyên suốt:** khôi phục bằng PI-840 không cần đoán từ số tiền hoặc thời gian gần nhau; hai lần khách chủ động mua giống nhau vẫn có thể là hai lần mua hợp lệ.
2. **Tách khoản thu khỏi thông báo:** C-840 là bằng chứng tiền; số lần giao tin không phải số lần khách trả tiền. Điều này bảo vệ tổng thu khi thông báo khác mã cùng nói về một giao dịch.
3. **Tách quyết định đơn khỏi phản hồi trình duyệt:** O-840 vẫn là đơn chuẩn khi phản hồi mất; tránh nhận thêm cam kết và giữ thêm hàng.
4. **Giữ phân bổ về dòng:** một áo được hoàn 270.000, không phải 300.000 và cũng không lấy một phần ba tổng đã thu. Phí giao và bình có phạm vi riêng.
5. **Tách nghĩa vụ và kết quả hoàn:** giữ được trách nhiệm trong lúc bên ngoài đang xử lý hoặc thất bại, đồng thời không ghi tiền đã về quá sớm.

### 8.6. Nhánh ngoại lệ của chính hồ sơ khôi phục

Giả sử khách quay lại sau khi hồ sơ đã phát sinh hậu mãi như ở phần 8.3: quyết định D-840 và khoản thu C-840 đã được xác minh trước đó vẫn đọc được, nhưng nguồn tra cứu tình hình hoàn hiện tại tạm gián đoạn. Không được đổi kết quả đặt gốc thành “chưa tạo đơn” hoặc đề nghị khách trả lại 750.000. Phản hồi vẫn chỉ tới O-840 và số đã thu có bằng chứng; phần chưa kiểm tra được phải ghi rõ mốc xác minh gần nhất, không tự suy số hoàn hiện tại bằng 0. Nếu một thao tác tiền mới cần biết hạn mức hoàn đang dùng, thao tác đó phải chờ đối chiếu, còn khách vẫn được xem dữ liệu đã được phép và đã xác minh.

Tiêu chí bàn giao cho nhánh này là: **Cho trước** O-840 đã chấp nhận và nguồn đọc tình hình hoàn tạm gián đoạn, **khi** khách hỏi lại PI-840/V7, **thì** giữ kết quả chấp nhận cùng mã O-840, không mở lần thu mới và không báo “không có khoản hoàn” chỉ vì truy vấn hiện tại lỗi. Như vậy, thiếu một phần bằng chứng làm giới hạn một hành động cụ thể, không xóa sự thật đã biết của toàn hồ sơ.

## 9. Nhánh ngoại lệ: đã thu nhưng không thể chấp nhận đơn

### 9.1. Mất quyền sản phẩm cuối trước khi tiền được xác minh

Ca `PI-841` là một ca độc lập, không cộng với O-840. Khách A xác nhận một bình giá phải trả 180.000 đồng, miễn phí giao, tổng 180.000. Quyền giữ bình cuối có thời hạn theo chính sách. Đến mốc hết hạn, quá trình chưa có điều kiện chấp nhận, quyền được giải phóng một lần và khách B được cấp quyền hợp lệ sau đó.

Sau khi quyết định `STOPPED_BEFORE_ACCEPTANCE` của PI-841 đã có hiệu lực, nguồn tiền xác minh A đã được thu 180.000. Cách xử lý:

- Không tạo một đơn được chấp nhận để sử dụng quyền giữ của B.
- Không sửa lại quyết định dừng chỉ bằng thời điểm nhận thông báo tiền.
- Ghi nhận C-841 180.000 và nghĩa vụ hoàn R-841 180.000 liên kết đúng nguồn.
- Cho A xem lần mua không được chấp nhận, tiền đã thu và trạng thái hoàn thực tế.
- Chỉ khi hoàn thành công mới đối chiếu thu 180.000, hoàn 180.000, thu ròng 0.
- Nếu A muốn mua lại khi có hàng, đó là một xác nhận mới theo tồn, giá và ưu đãi hiện tại, không phải “gửi lại” PI-841 để chiếm hàng.

Nếu trước khi dừng đã có quyết định chấp nhận hiệu lực nhưng nơi giải phóng quyền chưa biết, đây là mâu thuẫn cần đối soát quyết định và quyền. Không được tự áp nhánh trên chỉ vì đang thấy hàng đã được cấp cho B. Phải xác định quyết định nào hợp lệ và bảo vệ các cam kết đã phát sinh, thay vì chọn dữ kiện thuận tiện nhất.

### 9.2. Mới có quyền thu, chưa có khoản thu

Ca PI-842 đã được xác minh chỉ có quyền thu 180.000, chưa có thu thành công và đã kết luận không thể chấp nhận. Không ghi “đã hoàn 180.000”. Cần theo dõi việc hủy/giải tỏa quyền theo khả năng đã thỏa thuận và bằng chứng xác nhận.

Nếu sau yêu cầu hủy lại xuất hiện khoản thu thực tế, phải xác định nó thuộc quyền nào, có phải cùng tác động đang đối soát không và chuyển sang nghĩa vụ hoàn nếu phù hợp. Không giữ nguyên kết luận “không có tiền” chỉ vì trước đó đã gửi yêu cầu hủy.

### 9.3. Có tiền thừa nhưng chỉ có một nghĩa vụ mua

PI-843 chấp nhận một đơn 750.000. Sau phục hồi, xác minh được **hai khoản thu thật khác nhau**, mỗi khoản 750.000. Đây không phải hai thông báo của C-840 mà là hai khoản tiền độc lập có bằng chứng.

Tổng thu thực tế là 1.500.000. Không được gộp hai khoản thành một chỉ vì cùng số tiền; cũng không tự tạo đơn thứ hai cho khớp. Cần xác định khoản nào đáp ứng nghĩa vụ và khoản thừa nào phải hoàn, có kiểm soát các khoản hoàn đang chờ hoặc đã hoàn. Nếu hoàn thừa thành công 750.000, thu ròng trở về 750.000, còn đơn vẫn chỉ một.

Phát hiện tiền thừa không có nghĩa mặc định hủy đơn hợp lệ. Trách nhiệm xử lý tiền thừa và quyết định giao của đơn có thể khác nhau, theo chính sách đã chốt và trạng thái thực tế.

## 10. Bất biến cần kiểm theo từng sổ, không chỉ theo số đơn

### 10.1. Bất biến danh tính và kết quả

- Trong phạm vi nhận diện đã định, một lần xác nhận không có hai đơn chuẩn cùng được chấp nhận cho cùng nghĩa vụ.
- Cùng danh tính và cùng dữ kiện trả về cùng kết quả đặt gốc đã chốt; tình hình hiện tại được gắn mốc tra cứu và không giả làm kết quả gốc.
- Cùng danh tính nhưng khác dữ kiện có kết quả xung đột hoặc quy trình riêng; không sửa ngầm đơn hoặc số tiền của lần đã chấp nhận.
- Kết quả chưa rõ không được tự chuyển thành thất bại chỉ vì một truy vấn không thấy bản ghi.

### 10.2. Bất biến tiền

```text
Tổng thu thực tế = tổng các khoản thu thành công khác nhau đã xác minh
Tổng hoàn thực tế = tổng các khoản hoàn thành công khác nhau đã xác minh
Thu ròng thực tế = tổng thu thực tế − tổng hoàn thực tế
```

Một thông báo không phải một khoản thu. Một lần thử không phải một nghĩa vụ mới. Quy tắc tiền tệ và đơn vị số phải nhất quán; không cộng hai loại tiền vào một tổng. Khi cần hoàn, phải kiểm đồng thời quyền hoàn hợp lệ còn lại và dư địa trên đúng khoản thu sau khi trừ số đã hoàn thành công cùng số đang được lệnh khác giữ để xử lý. Không được coi số đang chờ là dư địa trống.

Đơn có tổng 750.000 và tiền thu 750.000 chưa chứng minh không có sai lệch. Có thể khoản tiền đang liên kết nhầm sang lần mua khác cùng số tiền. Cần kiểm danh tính và nguồn, không chỉ kiểm phép cộng.

### 10.3. Bất biến hàng và quyền ưu đãi

- Gửi lại không tạo thêm giữ hàng nếu giữ gốc vẫn là quyền hợp lệ của lần mua đó.
- Giải phóng hoặc chuyển một quyền chỉ có một tác động hiệu lực; thông báo lặp không làm tăng tồn hai lần.
- Tiền muộn không phục hồi quyền đã hết hoặc đã cấp cho người khác nếu chưa có quyết định nghiệp vụ hợp lệ mới.
- Một lần chấp nhận chỉ tiêu dùng đúng lượt ưu đãi được phép; phục hồi phản hồi không dùng thêm mã, điểm hoặc ngân sách.
- Quyết định bù tiền không tự trả lại điểm hoặc lượt mã. Các quyền có chính sách và bằng chứng riêng, phải đặc tả rõ khi nào được gỡ, khôi phục hoặc giữ đã dùng.

Không gộp “đã bù xong” thành một cờ nếu tiền còn chờ trong khi hàng và mã đã được giải phóng. Bản tổng hợp nên chỉ rõ từng phần, phần còn mở và người xử lý.

## 11. Những điểm cạnh tranh, đến muộn và thao tác hỗ trợ phải có quyết định

| Tình huống | Nguy cơ nếu xử lý ngây thơ | Kết quả nghiệp vụ cần đặc tả |
| :--- | :--- | :--- |
| Hết hạn quyền giữ cùng lúc có đủ tiền | Vừa chấp nhận vừa giải phóng hàng | Một quyết định hiệu lực cho quyền và lần mua; bên thua đọc kết quả đã chốt |
| Khách mở hai tab hỏi cùng PI | Một tab tạo lại đơn hoặc thu thêm | Cả hai nhận cùng đơn chuẩn hoặc cùng trạng thái xác minh, không thêm tác động |
| Khoản thu đến sau quyết định dừng | Phục hồi đơn thiếu hàng hoặc bỏ quên tiền | Ghi tiền và nghĩa vụ hoàn, giữ quyết định dừng theo bằng chứng hiệu lực |
| Nhân viên bấm “tạo lại đơn” trong lúc tự động phục hồi | Hai người cùng sửa một hồ sơ chưa rõ | Thao tác có quyền và kiểm tra tình hình mới tại điểm chốt; không dùng nút hỗ trợ bỏ cửa chống trùng |
| Khách bấm hủy khi kết quả chấp nhận chưa đến màn hình | Coi đóng trang là rút giao dịch đã chấp nhận | Xác định yêu cầu dừng trước chấp nhận hay hủy đơn sau chấp nhận, áp quy tắc tương ứng |
| Tạm không truy cập được nguồn thanh toán | Báo chưa thu rồi cho trả lại | Giữ chưa rõ và trách nhiệm kiểm tra; không suy thất bại từ mất khả năng đọc |
| Kết quả thu mới đính chính bằng chứng trước | Dữ liệu mới bị bỏ vì “đã cuối” | Luồng đính chính có căn cứ, lịch sử và thẩm quyền; không chỉ xét thời điểm đến |
| Phiên giao diện đã hết nhưng hồ sơ tiền còn mở | Xóa liên kết, mất nơi nhận kết quả | Giữ tham chiếu nghiệp vụ đủ thời hạn xử lý và có đường tra cứu an toàn |

Thao tác hỗ trợ cần ghi được ai quyết định, dựa trên chứng cứ gì, tác động nào đã thực hiện và tác động nào đang chờ. Không cho nhân viên “đánh dấu đã hoàn” chỉ để đóng yêu cầu của khách. Nếu người có quyền chấp nhận một phương án thủ công khác, phương án đó cũng phải là một quyết định được đối chiếu với các giao dịch tự động có thể còn đến.

## 12. Tiêu chí nghiệm thu cho hành trình chưa rõ kết quả

Những tiêu chí sau giả định mô hình chấp nhận của phần 3. Khi triển khai cho mô hình khác phải sửa tiền đề, không bỏ điều kiện.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | PI có phiên thanh toán nhưng chưa có thu thành công | Khách mở màn hình theo dõi | Không báo đã thanh toán và không cho kho giao chỉ từ trạng thái phiên |
| AC02 | O-840 đã chấp nhận, C-840 thành công, phản hồi mất | Khách hỏi lại PI-840/V7 | Trả O-840, không tạo O mới, H mới, lượt mã mới hoặc lần thu mới |
| AC03 | Tình hình tiền chưa rõ, nguồn đối chiếu tạm gián đoạn | Hết thời gian chờ của trang | Hiển thị đang xác minh và hành động an toàn, không báo chắc tiền chưa trừ |
| AC04 | Cùng PI nhưng khách đổi số lượng hoặc bản giá | Gửi lại với dữ kiện mới | Có xung đột hoặc luồng xác nhận mới rõ ràng; không sửa nghĩa vụ cũ |
| AC05 | Quyền còn hợp lệ và thu đủ đã xác minh nhưng chưa chốt kết quả đơn | Tiến trình phục hồi tiếp tục | Chốt đúng một kết quả cho lần mua sau kiểm mọi điều kiện, không tạo lần mua khác |
| AC06 | PI đã dừng trước chấp nhận, quyền bình cuối thuộc B | Nhận xác minh A đã thu 180.000 | Không lấy quyền B, ghi C và nghĩa vụ hoàn A đúng nguồn |
| AC07 | Chỉ có quyền thu chưa dùng, chưa có khoản thu thật | Xử lý dừng | Theo dõi kết quả hủy quyền; không hiển thị đã hoàn tiền |
| AC08 | Có một khoản thu C và hai thông báo khác mã cùng nói về C | Áp dụng cả hai | Tổng thu chỉ tăng một lần, lịch sử giao tin vẫn có thể lưu đầy đủ |
| AC09 | Có hai khoản thu thật cùng giá trị cho một đơn | Đối chiếu | Ghi đủ tiền thật và xử lý tiền thừa, không gộp mất hoặc tự tạo đơn thứ hai |
| AC10 | Nghĩa vụ hoàn 180.000 có lần thử đang chờ | Khách hỏi hoặc nhân viên gửi lại | Không tạo thêm nghĩa vụ hay cộng hoàn thành công; trả đúng tình hình còn mở |
| AC11 | R-840-1 đã hoàn thành công 270.000 | Nhận thông báo thành công lặp | Tổng hoàn vẫn 270.000, thu ròng 480.000, không tăng lượng trả |
| AC12 | Quyền H đã được giải phóng một lần | Nhận yêu cầu giải phóng lặp | Tồn khả dụng không tăng lần hai và không đụng quyền mới cấp cho B |
| AC13 | Khách không có quyền với PI được hỏi | Tra mã theo dõi | Không lộ đơn, người nhận hoặc nguồn tiền; có kết quả truy cập phù hợp |
| AC14 | Khách yêu cầu dừng, nhưng có thể đơn đã được chấp nhận | Hệ thống quyết định thao tác | Xác minh cửa hiệu lực rồi áp dừng trước chấp nhận hoặc hủy đơn, không coi là cùng thao tác |
| AC15 | Hồ sơ chưa rõ vượt hạn xử lý công bố | Tới mốc kiểm tra | Chuyển người phụ trách, giữ bằng chứng và cập nhật tình hình; không tự xóa hoặc tự kết luận không tiền |
| AC16 | Có đính chính có thẩm quyền về giao dịch | Nhận sau kết luận trước đó | Mở luồng điều chỉnh có truy vết và kiểm tác động đang có, không ghi đè lịch sử hoặc áp lặp |

Ngoài kết quả hiển thị, bộ dữ kiện kiểm thử phải cho phép đọc được các sổ đơn, hàng, ưu đãi, thu và hoàn để chứng minh tác động không trùng. Chỉ đếm một đơn ở màn hình không đủ phát hiện hai lần giữ hoặc hai lần trừ lượt mã.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Coi có mã phiên thanh toán là đã thu | Kho giao khi khách chưa trả hoặc mới có quyền thu | Tách phiên, quyền thu và khoản thu thành công bằng bằng chứng rõ |
| Hết thời gian chờ là đánh dấu tạo đơn thất bại | Đơn được tạo lại trong khi đơn gốc đã tồn tại | Khôi phục theo danh tính lần mua và đọc quyết định chuẩn |
| Tìm đơn bằng cùng số tiền và gần thời điểm | Ghép nhầm hai lần mua hoặc hai khách | Liên kết PI, bản xác nhận, hồ sơ tiền và đơn trong đúng phạm vi |
| Mỗi lần khách tải lại đều tạo lần thử tiền mới | Tiền có thể đến chồng từ nhiều tác động còn mở | Xác minh nghĩa vụ và tác động cũ trước khi cấp bước mới |
| Đã thu thì tự lấy hàng của người giữ sau | Phá cam kết và bán vượt lượng | Giữ ranh giới quyền; áp nghĩa vụ hoàn hoặc phương án mới được chấp thuận |
| Đóng trang hoặc gửi yêu cầu hủy là coi tiền đã an toàn | Thu muộn bị bỏ quên, khách không được xử lý | Theo dõi kết quả xác nhận hủy và mọi khoản thu đến sau |
| Dùng một nhãn “đã hoàn” cho duyệt, gửi và thành công | Khách bị báo đã nhận tiền khi tiền còn chờ | Tách nghĩa vụ, lần thử và kết quả tiền thật |
| Hai thông báo khác mã là hai khoản thu | Tổng thu và tiền hoàn bị nhân đôi | Nhận diện khoản tiền thật trong phạm vi tài khoản/nguồn, không chỉ thông báo |
| Hai khoản thu thật cùng số tiền bị gộp là trùng | Che giấu tiền thừa | Giữ danh tính mỗi khoản và đối chiếu phần nghĩa vụ/tiền thừa |
| Bù tiền thì tự khôi phục mã, điểm và tồn toàn bộ | Trả quyền hai lần hoặc trả nhầm phần đã thuộc đơn | Bù từng quyền theo căn cứ, số lượng và kết quả riêng |
| Nút hỗ trợ bỏ mọi cửa chống trùng | Tự động và nhân viên cùng tạo đơn hoặc hoàn | Thao tác hỗ trợ dùng cùng ranh giới quyết định, quyền hạn và kiểm tra lại |
| Xóa hồ sơ chưa rõ khi phiên hết hạn | Tiền đến sau không còn nơi liên kết hoặc người chịu trách nhiệm | Giữ dấu vết nghiệp vụ cần thiết và luồng nhận/đối soát muộn an toàn |

Một dấu hiệu cần rà lại yêu cầu là người tham gia liên tục nói “thành công” nhưng không nói **đối tượng nào thành công, theo nguồn nào và tác động gì được phép xảy ra tiếp**.

## Bài thực hành

### Bài 1. Đã mở màn hình trả tiền nhưng chưa biết có thu

**Dữ kiện:** Lần mua M-A có tổng 420.000 đồng và một phiên thanh toán. Trình duyệt đóng sau khi khách bấm xác nhận ở trang ngoài. Cửa hàng chỉ có thông tin “đã khởi tạo”; nguồn đối chiếu tiền tạm không truy cập được. Quyền giữ hàng còn hiệu lực. Chưa có quyết định chấp nhận đơn.

**Yêu cầu đầu ra:** Lập bảng những gì đã biết/chưa biết; viết lời nhắn cho khách và liệt kê ba hành động chưa được phép làm. Nêu bằng chứng cần có để tiến tới quyết định chấp nhận theo mô hình của bài.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Biết lần mua, bản xác nhận, tổng phải trả và quyền giữ còn hiệu lực; biết có một bước tiền được khởi tạo. Chưa biết thu đã thành công, còn đang chờ hay kết thúc không thu; chưa có đơn được chấp nhận.

Có thể nói: “Yêu cầu M-A đang được kiểm tra với thanh toán đã liên kết. Chưa cần thanh toán lại. Bạn có thể dùng mã này để xem kết quả.” Không nói chắc chưa trừ tiền. Ba hành động chưa đủ căn cứ là cho kho giao, mở nghĩa vụ thu mới mặc định và hoàn 420.000 như một khoản đã thu. Cần xác minh khoản thu đủ/đúng nguồn, kiểm quyền hàng–ưu đãi và điều kiện phiên quyết định trước khi chấp nhận. Nếu quá hạn quyền, phải theo luồng hết hạn và tiền muộn chứ không giả định mọi thứ thất bại.

</details>

### Bài 2. Bình cuối thuộc người khác khi tiền đến

**Dữ kiện:** M-B là ca độc lập, gồm một bình thực trả 225.000 đồng, miễn phí giao. Đã có quyết định dừng trước chấp nhận, quyền giữ được giải phóng đúng một lần và cấp hợp lệ cho người mua khác. Sau đó xác minh khoản thu C-B 225.000 thành công. Nghĩa vụ hoàn R-B được tạo; lần thử hoàn đang chờ. Nhân viên nhận thêm bản tin về C-B và khách hỏi tiền đã về chưa.

**Yêu cầu đầu ra:** Nêu số đơn được chấp nhận cho M-B, tác động đối với quyền người mua khác, bảng thu/hoàn/thu ròng khi chờ và sau hoàn thành công. Viết hai tiêu chí nghiệm thu về bản tin thu lặp và yêu cầu hoàn gửi lại.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

M-B không có đơn được chấp nhận trong dữ kiện đã cho; có thể có bản nháp hoặc hồ sơ kỹ thuật nhưng chúng không phải cam kết giao. Không lấy quyền của người mua khác. Lập và theo dõi nghĩa vụ hoàn 225.000 liên kết C-B.

| Chỉ tiêu | Đang chờ | Hoàn thành công |
| :--- | ---: | ---: |
| Thu thành công | 225.000 | 225.000 |
| Hoàn thành công | 0 | 225.000 |
| Hoàn đang xử lý | 225.000 | 0 |
| Thu ròng thực tế | 225.000 | 0 |
| Nghĩa vụ hoàn còn mở | 225.000 | 0 |

Tiêu chí một: cho trước C-B đã ghi nhận, khi nhận bản tin khác mã cùng C-B, thì tổng thu vẫn 225.000 và không tạo đơn hay giữ hàng mới. Tiêu chí hai: cho trước R-B đang có lần thử chờ, khi nhận lại cùng yêu cầu hoàn, thì trả tình hình R-B, không thêm nghĩa vụ hoặc cộng số hoàn thành công. Khách chỉ được báo “đang xử lý hoàn”, không phải “tiền đã về”.

</details>

### Bài 3. Một lần thu lặp thông báo và một lần thu thật thứ hai

**Dữ kiện:** Đơn O-C phải trả 640.000 đồng, đã được chấp nhận đúng một lần. C-C1 và C-C2 là hai khoản thu thật khác nhau, mỗi khoản 640.000; cả hai đã xác minh thành công và đều trỏ về cùng nghĩa vụ. C-C1 có hai bản tin khác mã, C-C2 có một bản tin. Chưa có hoàn. Theo chính sách ca, tiền thừa cần trả về nguồn đã thu, không tạo thêm đơn.

**Yêu cầu đầu ra:** Tính tổng thu, tiền đáp ứng nghĩa vụ và tiền thừa. Nêu vì sao không thể đếm số bản tin hoặc chỉ lấy một khoản theo số tiền. Lập kết quả sau khi hoàn tiền thừa thành công.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Tổng thu là 1.280.000 đồng từ hai khoản thật, không phải 1.920.000 từ ba bản tin và cũng không phải 640.000 sau khi gộp cùng giá trị. Nghĩa vụ mua 640.000; tiền thừa 640.000 cần được liên kết tới một căn cứ và nguồn hoàn cụ thể sau đối chiếu. Không tùy tiện đánh dấu một khoản là “trùng” rồi xóa nó khỏi sổ tiền.

Sau hoàn thừa thành công 640.000: thu thành công 1.280.000, hoàn thành công 640.000, thu ròng 640.000, còn một đơn chuẩn. Nếu hoàn đang chờ thì thu ròng thực tế vẫn 1.280.000 và còn nghĩa vụ hoàn 640.000. Kiểm các quyền hàng và ưu đãi riêng để bảo đảm lần thu thứ hai không gây thêm giữ hoặc dùng mã.

</details>

### Bài 4. Bàn giao một hồ sơ phục hồi có hậu mãi

**Dữ kiện:** M-D chốt hai áo, mỗi áo trước giảm 250.000; tổng giảm 50.000 được phân bổ đều hai áo; phí giao 20.000, không hoàn trong ca. Tổng phải trả đã được thu đủ qua C-D. Quyết định chấp nhận tạo O-D đã có hiệu lực nhưng phản hồi mất. Khách hỏi lại cùng M-D với cùng dữ kiện. Sau giao đủ, khách trả một áo được duyệt theo giá thực trả; lần thử hoàn đầu thất bại đã được xác minh cuối cùng, chưa có tiền hoàn thành công. Có nhân viên đề xuất tạo đơn mới và hoàn toàn bộ C-D để “làm sạch”.

**Yêu cầu đầu ra:** Tính các số tiền; lập ít nhất năm dòng bảng kết quả theo dõi từ khôi phục đến xử lý hoàn; chỉ ra hành động sai của đề xuất; viết ba tiêu chí Given–When–Then cho khôi phục, hoàn thất bại và thông báo muộn.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Tiền trước giảm 500.000; tiền hàng thực trả 450.000; mỗi áo 225.000; tổng phải trả và thu đủ là 470.000. Hoàn một áo 225.000; sau hoàn thành công, thu ròng 245.000 bằng áo giữ 225.000 cộng phí 20.000.

| Mốc | Đơn | Tiền và nghĩa vụ | Hành động đúng |
| :--- | :--- | :--- | :--- |
| Phản hồi mất | O-D đã chấp nhận | C-D đã thu 470.000 | Giữ kết quả chuẩn, không tạo lại |
| Khách hỏi M-D | Trả O-D | Xác nhận đã thu đúng nghĩa vụ | Cho xem đơn, không mở thu mới |
| Trả một áo được duyệt | Lịch sử giao giữ nguyên | Có nghĩa vụ hoàn 225.000 | Liên kết áo, phân bổ và C-D |
| Lần thử hoàn thất bại cuối đã rõ | Không xóa đơn | Hoàn thành công 0, nghĩa vụ 225.000 còn mở | Xử lý tiếp cùng nghĩa vụ theo chính sách và kiểm không có tác động khác còn chờ |
| Hoàn thay thế thành công | Vẫn O-D | Hoàn thành công 225.000, thu ròng 245.000 | Đóng nghĩa vụ khi đủ bằng chứng, giữ lịch sử lần thất bại |

Đề xuất tạo đơn mới sai vì quyết định gốc đã chấp nhận. Hoàn toàn bộ 470.000 sai phạm vi quyền lợi: khách chỉ trả một áo, vẫn giữ một áo và phí không hoàn theo ca. “Làm sạch” không phải căn cứ xóa lịch sử hoặc tạo tác động tiền mới.

- **Given** O-D đã chấp nhận và phản hồi mất, **When** hỏi lại cùng M-D/cùng dữ kiện, **Then** trả O-D cùng số đã thu 470.000, không thêm đơn, quyền giữ hoặc lần thu.
- **Given** lần hoàn thất bại cuối được xác minh và không có tác động khác đang dùng quyền đó, **When** xử lý thay thế, **Then** lần thử mới gắn cùng nghĩa vụ 225.000, không tạo thêm quyền hoàn; tiền chỉ tính thành công khi có bằng chứng.
- **Given** lần thay thế đã hoàn 225.000 thành công, **When** nhận bản tin cũ hoặc bản tin thành công lặp về các tác động đã biết, **Then** không cộng thêm hoàn hoặc làm lùi kết luận đã xác minh; nếu là đính chính thật mâu thuẫn thì chuyển đối soát có căn cứ thay vì ghi đè.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có mã phiên thanh toán chưa đủ để công nhận khoản thu hoặc cho kho bàn giao?
2. “Khách chưa thấy mã đơn” khác “chưa có quyết định chấp nhận” ở điểm nào?
3. Vì sao phải giữ đồng thời kết quả đặt gốc và tình hình hiện tại khi trả kết quả khôi phục?
4. Cùng số tiền, hai thông báo khác mã và hai khoản thu khác mã có nhất thiết được tổng hợp giống nhau không?
5. Vì sao gửi yêu cầu hủy quyền thu chưa đủ để khẳng định không còn tiền có thể đến muộn?
6. Khi một nguồn đối chiếu tạm không truy cập được, vì sao không nên khóa mọi hoạt động hoặc mặc định thử thanh toán mới?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã phiên chỉ chứng minh đã có bước tương tác được tổ chức. Cần bằng chứng tiền theo nguồn đã quy định và quyết định chấp nhận theo mô hình của cửa hàng; nếu chỉ nhìn phiên, kho có thể giao trước khi tiền và quyền đủ điều kiện.
2. Điều đầu mô tả việc giao thông tin tới khách; điều sau mô tả kết quả nghiệp vụ. Đơn đã chấp nhận có thể tồn tại dù phản hồi bị mất, nên phải tra đúng danh tính lần mua trước khi quyết định tiếp tục hay dừng.
3. Kết quả gốc chứng minh một lần mua đã tạo đơn nào và tổng cam kết nào; tình hình hiện tại cho biết giao, hủy hoặc hoàn sau đó. Gộp hai lớp dễ biến trả hàng thành tạo đơn thất bại hoặc hiển thị tổng gốc như yêu cầu thu thêm.
4. Không. Hai thông báo có thể cùng nói về một khoản thu nên chỉ ghi tiền một lần; hai khoản thu thật đã xác minh đều phải được ghi nhận, dù cùng giá trị. Cần đối chiếu danh tính giao dịch và nghĩa vụ, không đếm thông báo hoặc khử theo số tiền.
5. Yêu cầu là ý định ngăn tác động; kết quả đã xác nhận mới cho biết tác động có bị ngăn không. Phải giữ hồ sơ nhận bằng chứng muộn và xử lý khoản thu nếu xuất hiện, thay vì xóa liên kết sau khi bấm hủy.
6. Thiếu bằng chứng chỉ chặn các quyết định phụ thuộc bằng chứng đó. Vẫn có thể hiển thị sự thật đã xác minh hoặc nhận thêm thông tin; thử thu mới khi tác động cũ chưa rõ có thể tạo tiền thừa, còn khóa tất cả làm mất khả năng giải quyết nghĩa vụ đã rõ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lần xác nhận mua liên kết được bản dữ liệu khách đồng ý, hồ sơ tiền, quyền hàng, ưu đãi và quyết định chuẩn trong đúng phạm vi.
- [ ] Phân biệt rõ có phiên, có quyền thu, có khoản thu thành công và có đơn được chấp nhận; không suy diễn chéo các đối tượng.
- [ ] Mô hình chấp nhận khai báo đủ điều kiện tiền–hàng–ưu đãi và cửa loại trừ giữa tiếp tục với dừng cho cùng phiên quyết định.
- [ ] Mất phản hồi sau chấp nhận trả đúng đơn chuẩn, không thêm đơn, giữ hàng, lượt mã hoặc lần thu mặc định.
- [ ] Cùng danh tính nhưng đổi bản xác nhận có kết quả xung đột hoặc luồng riêng; không sửa ngầm nghĩa vụ cũ.
- [ ] Bản tin khác mã về cùng khoản thu chỉ cộng tiền một lần, còn hai khoản thu thật đều xuất hiện để đối chiếu tiền thừa.
- [ ] Tiền đến sau dừng trước chấp nhận không lấy lại quyền bình cuối đã cấp hợp lệ cho người khác; theo dõi nghĩa vụ hoàn đúng nguồn.
- [ ] Chỉ có quyền thu chưa dùng thì theo dõi kết quả xử lý quyền, không ghi một khoản hoàn tưởng tượng.
- [ ] Hồ sơ chưa rõ có người phụ trách, mốc cập nhật, hạn xử lý và hành động an toàn; lỗi tra cứu không tự thành thất bại nghiệp vụ.
- [ ] Thu ròng chỉ trừ hoàn thành công; tiền hoàn đang chờ vẫn giữ hạn mức và không cho gửi lại tạo nghĩa vụ hoặc tác động chồng.
- [ ] Trả một áo của O-840 dùng phân bổ gốc 270.000, đối chiếu thu ròng 480.000 sau hoàn; không tính lại giá hoặc hoàn phí ngoài chính sách ca.
- [ ] Kiểm quyền trước khi trả kết quả; bản hiển thị chỉ có tham chiếu nguồn tiền đã che và không chứa thông tin bí mật không cần thiết.

## Kết luận

Điểm kết thúc của việc phân tích không phải một màn hình “đã xử lý”. Người đọc phải chứng minh được: lần mua nào đã thành công hoặc đã dừng; tiền thật nằm ở những khoản nào; phần quyền nào còn hiệu lực; nghĩa vụ nào còn mở; và gửi lại hoặc nhận kết quả muộn không tạo thêm hàng, tiền hay cam kết trái nhau.

## Tài liệu tham khảo

1. [Stripe — How Payment Intents and Setup Intents work](https://docs.stripe.com/payments/paymentintents/lifecycle): Tra các giai đoạn của tác động tiền để phân biệt khởi tạo, yêu cầu hành động, xử lý và kết quả; không dùng vòng đời tiền thay cho cửa chấp nhận đơn của nhà bán.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cơ chế nhận diện yêu cầu gửi lại và so sánh tham số; khi áp dụng phải xác định đúng phiên bản API, không lấy thời hạn kỹ thuật của nhà cung cấp làm toàn bộ chính sách lưu bằng chứng nghiệp vụ.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra sự khác nhau giữa hủy tác động chưa hoàn tất, hoàn khoản đã thu và các kết quả hoàn; dùng để đối chiếu nghĩa vụ còn mở, không suy chính sách trả hàng hoặc thời điểm tiền về của ca từ tên thao tác.
