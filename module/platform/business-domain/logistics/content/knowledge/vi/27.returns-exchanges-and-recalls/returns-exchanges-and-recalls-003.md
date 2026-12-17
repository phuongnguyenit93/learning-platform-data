# Lấy hàng trả tại người mua và đối chiếu điều kiện nhận

> **Trọng tâm bài học:** Chuyển quyền thu gom đã được duyệt thành quyết định nhận hoặc chưa nhận theo từng dòng hàng, kiện hàng và lần lấy, có bằng chứng bàn giao đối chiếu được. **Nguyên tắc cốt lõi:** Chỉ tăng số lượng đã nhận khi có bàn giao thực tế trong phạm vi được phép; quét mã, kiểm tra tại kho và hoàn tiền là các mốc khác nhau, không được suy diễn thay cho nhau.

## Mục tiêu học tập

- Phân biệt đơn hàng gốc, dòng trả, kiện trả, vận đơn chiều trả và lần lấy để xác định đúng nơi ghi trạng thái.
- Lập bảng điều kiện nhận theo phạm vi được duyệt, mức kiểm tra và quyền xử lý ngoại lệ tại người mua.
- Tính số lượng còn quyền thu gom khi nhận một phần, giữ quyền cho lượt khác hoặc nhận sự kiện gửi lại.
- Thiết kế bằng chứng và quy tắc chuyển trách nhiệm khi mất kết nối hoặc sự kiện đến sai thứ tự.
- Viết tiêu chí nghiệm thu tách kết quả lấy trả khỏi COD gốc, phí lấy trả và giao dịch hoàn tiền.

## 1. Điểm kiểm soát của nghiệp vụ lấy hàng trả

Lấy hàng trả tại người mua là lần bàn giao mà hàng đi từ người mua sang mạng lưới logistics để trở về địa điểm được chỉ định. Một lần lấy hàng tốt phải trả lời được bốn câu hỏi:

- Có quyền thu gom những mặt hàng này tại địa chỉ này không?
- Hàng thực tế có đáp ứng các điều kiện được phép kiểm tra tại điểm lấy không?
- Chính xác đã nhận những gì, bao nhiêu kiện và ai đang giữ chúng?
- Phần nào còn phải xác minh tại kho, đối soát hoặc quyết định về tiền?

Bài học tập trung vào hàng tiêu dùng thông thường, không nguy hại, không có yếu tố sinh học, trong luồng đổi trả đã được chủ hàng cho phép. Các mã, mốc thời gian và số tiền bên dưới là dữ liệu minh họa cho thiết kế nghiệp vụ, không phải chính sách áp dụng cho mọi doanh nghiệp.

Cần tách ba quyết định có thể diễn ra ở ba nơi khác nhau:

| Quyết định | Nơi thường thực hiện | Điều được xác nhận |
|---|---|---|
| Cho phép tạo yêu cầu trả và tổ chức lấy | Chủ hàng hoặc bộ phận được ủy quyền | Mặt hàng, số lượng, khoảng hiệu lực, địa điểm và phạm vi thu gom |
| Đồng ý tiếp nhận vận chuyển tại người mua | Nhân viên lấy hàng, theo bộ điều kiện đã được duyệt | Hàng và kiện đáp ứng mức kiểm tra tại điểm lấy; có bàn giao thực tế |
| Chấp thuận kết quả trả hàng hoặc hoàn tiền | Đơn vị có thẩm quyền sau kiểm tra, đối soát | Chất lượng, quyền lợi và số tiền cuối cùng theo chính sách đã thống nhất |

Biên nhận lấy hàng không được viết như một cam kết hoàn tiền nếu nhân viên chỉ có quyền thu gom. Ngược lại, câu “chờ kiểm tra tại kho” không được dùng để che giấu việc chưa nhận hàng hoặc không ghi nhận thiếu hụt ngay tại điểm lấy.

## 2. Phân biệt đúng đối tượng trước khi thiết kế trạng thái

| Đối tượng | Ý nghĩa trong luồng lấy trả | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng gốc | Giao dịch mua, gồm các dòng hàng, số lượng và giá trị | Đánh dấu toàn bộ đơn đã trả chỉ vì một dòng được lấy |
| Yêu cầu trả hàng | Quyền xử lý trả đối với phạm vi đã được duyệt | Coi việc tạo yêu cầu là bằng chứng hàng đã rời người mua |
| Dòng hàng trả | SKU, biến thể, đơn vị tính, số lượng được phép trả | Dùng tổng số chiếc để bù giữa hai SKU khác nhau |
| Kiện hàng trả | Đơn vị vật lý được đóng gói, gắn mã để vận chuyển | Nhầm một lần quét với một kiện mới; nhầm một kiện với một sản phẩm |
| Vận đơn chiều trả | Hồ sơ điều phối hành trình chiều trả | Ghi đè vận đơn giao ban đầu hoặc coi việc in nhãn là đã nhận hàng |
| Lần lấy hàng | Một lượt nhân viên tới lấy, có lịch, diễn biến và kết quả riêng | Ghi “không gặp người mua” thành trạng thái cuối của toàn bộ yêu cầu |
| Biên bản bàn giao | Bằng chứng về nội dung, số lượng và thời điểm chuyển trách nhiệm giữ hàng | Dùng một chữ ký chung để suy ra mọi dòng đã được nhận đủ |

Trong mô hình minh họa, một yêu cầu trả có thể cần nhiều lần lấy; một lần lấy có thể nhận nhiều kiện; một kiện có thể chứa nhiều dòng hàng nếu chính sách cho phép. Mỗi kiện phải có bảng kê nội dung. Khi tách hoặc gộp kiện, phải giữ quan hệ giữa kiện cũ, kiện mới và các dòng hàng, thay vì làm mất dấu bằng cách thay nhãn đơn thuần.

Số lần giao của vận đơn gốc và số lần lấy của chiều trả là hai bộ đếm khác nhau. Giao hàng thành công không đồng nghĩa đã trả hàng; lấy trả thành công cũng không được xóa bằng chứng giao hàng trước đó.

## 3. Hồ sơ phải sẵn sàng trước khi điều phối

Nhân viên cần nhận được một “gói thông tin lấy hàng” đủ để ra quyết định tại hiện trường, kể cả khi kết nối gián đoạn. Không nên chỉ gửi mã đơn và số điện thoại.

| Nhóm dữ liệu | Nội dung cần có | Mục đích vận hành |
|---|---|---|
| Phạm vi được duyệt | Mã yêu cầu, dòng hàng, SKU, biến thể, đơn vị tính, số lượng tối đa và còn lại | Ngăn lấy nhầm hàng, vượt số lượng hoặc nhận lại phần đã thu gom |
| Điều kiện áp dụng | Phiên bản quy tắc, khoảng hiệu lực có múi giờ, kiểm tra bắt buộc, kiểm tra không được thực hiện | Tránh mỗi nhân viên hiểu điều kiện nhận theo một cách |
| Tổ chức lấy | Địa chỉ, khung hẹn, điểm liên hệ, nhân viên hoặc đơn vị được phân công | Đưa hàng vào đúng luồng, tránh hai tuyến cùng đến lấy |
| Người bàn giao | Cách xác minh người mua hoặc người được phép giao hộ | Không tự thêm yêu cầu chụp giấy tờ cá nhân nếu nghiệp vụ không cần |
| Đóng gói | Số kiện dự kiến, quy tắc nhãn, vật liệu bảo vệ và ai chịu trách nhiệm đóng gói | Không nhận một vật rời rồi thiếu mã truy vết |
| Tiền | Có hay không phí lấy trả, ai trả, hình thức thu; có được chi tiền tại điểm lấy không | Tách nhiệm vụ lấy hàng khỏi suy đoán về COD hoặc hoàn tiền |
| Ngoại lệ | Tình huống nào phải dừng, ai có quyền quyết định, thời hạn chờ và cách hẹn lại | Không đẩy quyết định vượt thẩm quyền cho người đi lấy |
| Hoạt động ngoại tuyến | Dữ liệu đã đồng bộ lúc nào, còn hiệu lực đến khi nào, điều kiện được nhận khi mất mạng | Không dùng dữ liệu cũ vô thời hạn |

Trước khi phân tuyến, hệ thống phải kiểm tra số lượng còn có thể lấy và quyền phân công hiện tại. Nếu đã có một lượt khác giữ quyền thu gom cùng một dòng hàng, cần giải quyết xung đột trước khi điều phối, không chỉ trông chờ hai nhân viên gọi điện cho nhau.

Mã yêu cầu trả có thể được quét hoặc nhập để tìm hồ sơ, nhưng có mã không có nghĩa là mọi điều kiện đều hợp lệ. Khi hồ sơ thiếu phạm vi được duyệt, đã hết hiệu lực hoặc chưa được đồng bộ trong thời hạn cho phép, kết quả phù hợp là chờ xác minh hoặc hẹn lại theo quy tắc, không phải tự tạo một yêu cầu trả mới tại chỗ.

## 4. Chuyển “điều kiện nhận” thành bảng quyết định vận hành

Điều kiện phải đủ cụ thể để người mua, nhân viên và kho cùng hiểu kết quả. Cụm “hàng đúng quy định” chưa đủ để lập trình hoặc nghiệm thu.

### 4.1. Một bảng điều kiện minh họa

| Điều kiện | Bằng chứng tối thiểu | Kết quả khi không đáp ứng |
|---|---|---|
| Yêu cầu được duyệt và còn hiệu lực | Mã yêu cầu, phiên bản phê duyệt, thời điểm kiểm tra | Chưa nhận; xin xác minh hoặc hẹn lại |
| Người bàn giao được phép giao hàng | Xác nhận bằng cách đã thống nhất, ví dụ mã bàn giao của lượt lấy | Chưa nhận cho đến khi xác minh được |
| Đúng SKU và biến thể | Đối chiếu nhãn hoặc đặc điểm được phép kiểm tra với dòng được duyệt | Không tự đổi dòng; ghi sai khác và xin quyết định nếu cần |
| Không vượt số lượng còn được lấy | Số lượng theo dòng, trừ phần đã nhận và phần đang giữ quyền cho lượt khác | Không nhận phần vượt; xử lý phần hợp lệ nếu được phép lấy một phần |
| Có đủ thành phần bắt buộc | Danh sách thành phần cụ thể theo sản phẩm | Từ chối dòng đó hoặc chờ bổ sung, theo chính sách của dòng |
| Đóng gói đáp ứng vận chuyển | Quan sát vỏ kiện, độ kín, nhãn, cách bảo vệ theo quy tắc | Đóng gói bổ sung nếu được phép; nếu chưa đạt thì chưa nhận |
| Có thể lập bằng chứng bàn giao | Kênh ký, mã xác nhận hoặc phương án thay thế được phê duyệt | Không tự đánh dấu đã nhận khi thiếu bằng chứng bắt buộc |

Từ chối tại điểm lấy cần có mã lý do và phạm vi: từ chối một dòng, một kiện hay toàn bộ lượt. “Khách không hợp tác” là nhận xét quá rộng nếu thực tế chỉ là hộp sai màu hoặc chưa đóng gói.

### 4.2. Mức kiểm tra phải được khai báo rõ

Một điểm lấy hàng thường không có đủ điều kiện kiểm định như kho. Nên xác định một trong các cách tiếp nhận sau cho từng nhóm hàng và luồng nghiệp vụ:

- **Đối chiếu được nội dung:** được mở theo thỏa thuận, đối chiếu SKU, màu, số lượng và những thành phần có trong danh sách. Không tự bổ sung thao tác thử sản phẩm ngoài phạm vi.
- **Nhận kiện đã đóng kín:** đối chiếu mã, số kiện, tình trạng bên ngoài, số niêm phong nếu có. Nội dung chưa được kiểm tra phải được ghi rõ trên biên nhận.
- **Chờ quyết định ngoại lệ:** có sai khác chưa thể kết luận hoặc thiếu dữ liệu quan trọng. Chưa được biến “chờ duyệt” thành “đã nhận đủ”.

Nếu một kiện được nhận kín, hệ thống không được đánh dấu các thuộc tính bên trong là “đạt” chỉ vì người mua khai báo. Cần phân biệt “người mua khai”, “đã quan sát tại điểm lấy” và “đã kiểm tra tại kho”. Kho nhận một kiện nguyên niêm phong và kho xác nhận đủ sản phẩm là hai sự kiện khác nhau.

### 4.3. Những câu hỏi cần chốt với chủ hàng

- Cho phép nhận một phần yêu cầu hay bắt buộc nhận đủ bộ?
- Thiếu bao bì giao ban đầu có bị từ chối không, hay chỉ cần bao bì thay thế đạt yêu cầu vận chuyển?
- Ai được xác nhận thiếu phụ kiện, sai biến thể hoặc chấp thuận sai khác? Quyết định áp dụng cho lần lấy nào?
- Nếu hai dòng nằm chung một kiện nhưng một dòng không đạt, có được mở và đóng lại trước mặt người bàn giao không?
- Khi không thể tách phần không đạt, phải nhận kín chờ kiểm tra hay hẹn lại? Không được tự chọn thay doanh nghiệp.
- Nếu lấy cho mục đích đổi hàng, điều kiện nào cho phép bàn giao hàng mới? Việc lấy trả và giao mới có phụ thuộc nhau hay không?

Các câu trả lời phải đi vào quy tắc có phiên bản. Không giải quyết bằng lời nhắc chung “nhân viên linh động xử lý”.

## 5. Luồng lấy hàng tại người mua

### Bước 1: Mở đúng lần lấy

Nhân viên xác nhận tuyến, mã lần lấy và địa điểm theo thông tin đã được phép dùng. Quét mã để mở đúng hồ sơ, kiểm tra trạng thái hiện tại, hiệu lực và số lượng còn được nhận. Nếu đang ngoại tuyến, ứng dụng phải hiển thị rõ thời điểm dữ liệu gần nhất và điều kiện nhận ngoại tuyến.

Đến địa chỉ là một mốc của lần lấy, không phải bằng chứng đã nhận hàng. Không gặp được người bàn giao thì ghi kết quả lần lấy và đề nghị hẹn lại theo quy tắc; hàng vẫn ở phía người mua.

### Bước 2: Xác nhận người bàn giao và phạm vi

Đọc hoặc hiển thị những dòng được thu gom. Xác nhận việc nhận đủ hay nhận một phần. Người giao hộ phải được xác minh theo cách đã duyệt; không lấy thêm dữ liệu cá nhân chỉ vì ứng dụng có ô trống.

Nếu người mua muốn trả thêm mặt hàng ngoài phạm vi, ghi nhu cầu để bộ phận có thẩm quyền xử lý. Không đưa món đó vào kiện hợp lệ rồi dự kiến sửa hồ sơ sau.

### Bước 3: Đối chiếu và ghi kết quả từng dòng

Đếm theo đơn vị tính đã được duyệt. Một “bộ” không thể tự đổi thành số chiếc nếu chưa có quy tắc quy đổi. Ghi kết quả đạt, không đạt hoặc chưa kiểm tra được, kèm lý do và bằng chứng phù hợp.

Nếu được lấy một phần, chỉ chọn số lượng đủ điều kiện và còn trong quyền nhận. Nếu bắt buộc lấy trọn bộ, thiếu một thành phần có thể làm cả dòng chưa được nhận, nhưng không mặc nhiên làm mọi dòng khác trong yêu cầu bị hủy.

### Bước 4: Đóng gói, gắn nhãn và lập bảng kê

Đặt các dòng được nhận vào kiện theo quy tắc, gắn mã kiện chiều trả và liên kết bảng kê nội dung. Nhãn giao cũ không được là mã định tuyến chính của chiều trả. Nếu phải che hoặc thay nhãn để tránh phân loại nhầm, vẫn giữ quan hệ truy vết đến vận đơn gốc trong dữ liệu.

Đối chiếu số kiện thực tế, nhãn và số niêm phong nếu áp dụng. Quét nhãn là bước kiểm tra mã; chỉ khi hàng thực sự được bàn giao và có bằng chứng mới ghi mốc tiếp nhận giữ hàng.

### Bước 5: Xác nhận bàn giao

Biên nhận cần cho người bàn giao thấy rõ:

- Mã yêu cầu, mã lần lấy, mã vận đơn chiều trả và danh sách kiện đã nhận.
- Các dòng, số lượng nhận; các dòng chưa nhận cùng lý do.
- Mức kiểm tra: đã đối chiếu được gì, còn gì chờ kho xác minh.
- Thời điểm bàn giao, người giao, người nhận và phương thức xác nhận.
- Khoản tiền thực tế có phát sinh, hoặc xác nhận không phát sinh thu/chi tại lượt lấy.
- Cách tra cứu tiếp theo; không mô tả hoàn tiền là đã hoàn tất khi mới nhận vận chuyển.

Thời điểm chuyển trách nhiệm giữ hàng trong ví dụ là lúc người bàn giao và nhân viên xác nhận giao nhận thực tế. Nếu dữ liệu gửi lên muộn, trách nhiệm vẫn tính từ mốc bàn giao đó, không chuyển sang thời điểm máy chủ nhận dữ liệu. Trường hợp bằng chứng có tranh chấp phải được giữ để xử lý ngoại lệ, không tự sửa lùi thời gian.

### Bước 6: Bàn giao vào mạng lưới chiều trả

Tại bưu cục hoặc kho nhận, quét theo bảng kê từ nhân viên. Đối chiếu số kiện, mã kiện, tình trạng và niêm phong nếu có. Chênh lệch phát hiện tại đây là một ngoại lệ bàn giao mới, không được sửa biên nhận người mua thành một con số khác để “khớp kho”.

Mỗi chặng phải giữ được bên giao, bên nhận, thời điểm và kết quả đối chiếu. Nhờ vậy, khi một kiện có sai khác, có thể xác định chặng cần xác minh thay vì chỉ biết trạng thái chung “đang hoàn”.

Sơ đồ dưới đây thể hiện các cổng quyết định nghiệp vụ. Nhánh chờ xác minh không tạo sự kiện nhận hàng; nhánh nhận hợp lệ phải đi qua bàn giao trước khi vào mạng lưới chiều trả.

```mermaid
flowchart TD
    A["Mở đúng hồ sơ và lần lấy"] --> B{"Quyền và dữ liệu còn hợp lệ?"}
    B -->|Không| C["Chờ xác minh hoặc hẹn lại; chưa nhận"]
    B -->|Có| D["Xác minh người giao và đối chiếu từng dòng"]
    D --> E{"Có phần đủ điều kiện được phép nhận?"}
    E -->|Không| F["Ghi lý do và kết quả không nhận của lượt"]
    E -->|Có| G["Chốt phần nhận; đóng gói và lập bảng kê kiện"]
    G --> H["Bàn giao thực tế và cấp biên nhận"]
    H --> I{"Đang có kết nối?"}
    I -->|Không| J["Lưu bằng chứng cục bộ theo quyền ngoại tuyến"]
    I -->|Có| K["Ghi nhận một lần theo mã sự kiện"]
    J -->|Đồng bộ lại| K
    K --> L["Đối chiếu bàn giao vào bưu cục hoặc kho"]
    L --> M["Kiểm tra nội dung và xử lý tiền theo luồng riêng"]
```

## 6. Thiết kế số lượng và trạng thái không làm mất nghĩa nghiệp vụ

### 6.1. Theo dõi theo dòng trước khi tổng hợp

Với mỗi dòng yêu cầu trả, nên giữ các số lượng riêng:

- Được duyệt thu gom.
- Đã tiếp nhận thực tế tại người mua.
- Còn quyền thu gom chưa sử dụng.
- Đang được phân công hoặc giữ quyền cho một lượt đang mở.
- Đã xác nhận kiểm tra tại kho và kết quả xử lý sau đó.

Trong ví dụ, khi chưa có điều chỉnh phê duyệt:

```text
Số lượng còn quyền thu gom = Số lượng được duyệt - Số lượng đã tiếp nhận
Số lượng có thể cấp cho lượt mới = Số lượng còn quyền thu gom - Số lượng đang giữ cho lượt khác
```

Các lượng phải tính trên cùng một dòng và cùng đơn vị. Tổng phần đã nhận và phần giữ quyền không được vượt phần được duyệt. Khi ghi nhận tiếp nhận của lượt đang giữ quyền, phần giữ tương ứng phải được chuyển thành đã nhận, không để cả hai cùng chiếm số lượng. Nếu sự kiện đến lặp, không cộng thêm lần nữa.

Hàng đã vào kho nhưng bị đánh giá không đủ điều kiện hoàn tiền không tự khôi phục quyền lấy thêm tại người mua. Muốn lấy thay thế hoặc lấy bổ sung phải có quyết định rõ ràng, nếu không hệ thống có thể thu gom hai lần cho cùng một quyền trả.

### 6.2. Giữ các lớp trạng thái độc lập

| Lớp | Ví dụ giá trị | Ý nghĩa |
|---|---|---|
| Yêu cầu trả | Được duyệt, đang lấy, lấy một phần, đã thu gom theo phạm vi, đóng có phần không lấy | Tiến độ tổng hợp của yêu cầu |
| Lần lấy | Đã hẹn, đang đến, đã tới, không thực hiện được, hoàn tất một phần, hoàn tất đủ | Kết quả của một lượt phục vụ |
| Dòng hàng | Chưa nhận, nhận một phần, nhận đủ, không nhận trong lượt này | Kết quả theo số lượng và phạm vi |
| Kiện | Chờ bàn giao, đã nhận từ người mua, đã bàn giao bưu cục, đã đến kho | Vị trí và trách nhiệm vật lý |
| Kiểm tra | Chưa kiểm tra nội dung, chờ kho kiểm tra, đạt, không đạt, tranh chấp | Kết luận kiểm tra theo thẩm quyền |
| Tiền | Chưa xác định, chờ duyệt, đã duyệt, đang chi, đã chi, có chênh lệch | Tiến trình tài chính, không suy ra từ quét mã |

Các tên trên là gợi ý mô hình, không phải bộ mã trạng thái bắt buộc. Điều quan trọng là không dùng một nhãn “thành công” cho cả lấy hàng, kiểm tra và hoàn tiền.

Một lượt hoàn tất một phần vẫn có thể có kiện đang vận chuyển. Một yêu cầu đã đóng vẫn có thể đang chờ hoàn tiền. Một kiện đã tới kho không được quay lại “chưa lấy” chỉ vì một thông báo cũ đến muộn.

### 6.3. Cổng điều kiện cho những chuyển trạng thái quan trọng

| Chuyển trạng thái | Điều kiện cần | Điều không được suy ra |
|---|---|---|
| Chưa nhận → đã nhận từ người mua | Đúng phạm vi, đủ điều kiện tiếp nhận, số lượng còn quyền, có bàn giao và bằng chứng | Quét mã hoặc in nhãn riêng lẻ chưa đủ |
| Lượt đang mở → hoàn tất một phần | Có phần đã nhận và phần chưa nhận được ghi rõ; đã hoàn thành xác nhận lượt | Không tự hủy phần còn lại của yêu cầu |
| Đã nhận → đã bàn giao bưu cục | Bên nhận xác nhận kiện theo bảng kê; chênh lệch được ghi riêng | Nhân viên kết thúc ca chưa chứng minh đã bàn giao |
| Đã đến kho → hoàn tất kiểm tra | Kết quả kiểm tra theo dòng, người có quyền xác nhận, bằng chứng liên quan | Đến cổng kho chưa phải đạt điều kiện trả |
| Chờ duyệt tiền → đã hoàn tiền | Quyết định và giao dịch tài chính được xác nhận theo luồng được phép | Lấy đủ hoặc kho quét nhận chưa phải đã chi tiền |

## 7. Nhật ký quét mã và bằng chứng khi dữ liệu không đến đúng cách

### 7.1. Một sự kiện cần đủ thông tin nào?

Không cần biến bài toán thành thiết kế công nghệ phức tạp, nhưng nhật ký phải đủ để tái dựng bàn giao:

```text
Mã sự kiện duy nhất
Loại sự kiện: đối chiếu / tiếp nhận / bàn giao / ngoại lệ
Mã yêu cầu + dòng trả + lần lấy + vận đơn chiều trả + kiện liên quan
SKU, biến thể, đơn vị và số lượng thực tế nếu sự kiện có nội dung hàng
Người thực hiện, đơn vị và điểm nghiệp vụ
Thời điểm xảy ra, thời điểm gửi/nhận, múi giờ
Phiên bản quyền thu gom và phiên bản điều kiện đã dùng
Kết quả kiểm tra + mã lý do
Tham chiếu bằng chứng và sự kiện được điều chỉnh, nếu có
```

Bằng chứng có thể gồm biên nhận điện tử, mã xác nhận, ảnh nhãn và ảnh hiện trạng đúng phạm vi. Chỉ lưu thông tin cần cho bàn giao và tranh chấp, giới hạn quyền xem theo vai trò. Không dùng ảnh có người hoặc thông tin riêng tư không liên quan để thay thế một bảng kê thiếu số lượng.

### 7.2. Quét trùng

Có hai trường hợp khác nhau:

1. **Cùng một sự kiện được gửi lại:** mạng chập chờn khiến ứng dụng gửi lại sự kiện đã ghi. Hệ thống xác nhận lại nhưng không tăng số lượng, số kiện hoặc tiền.
2. **Hai sự kiện khác nhau cùng trỏ một nhãn:** có thể là người dùng quét lại cùng kiện, hoặc hai kiện thật bị dán trùng mã. Không được tự gộp tất cả thành một kiện rồi bỏ qua khả năng sai nhãn.

Nếu hai kiện vật lý mang cùng mã, phải xử lý ngoại lệ và gán nhận diện hợp lệ theo quyền trước khi cho đi tiếp. Cần bảo toàn bằng chứng và quan hệ với nhãn cũ. Không in lại nhãn rồi bỏ mất lịch sử chênh lệch.

### 7.3. Cập nhật sai thứ tự

Ví dụ kho gửi sự kiện nhận kiện trước khi bản ghi lấy tại người mua được đồng bộ. Hệ thống phải giữ cả hai sự kiện, đánh dấu thiếu mốc nguồn để đối chiếu và không để dữ liệu cũ ghi đè vị trí mới nhất một cách máy móc.

Sau khi bổ sung được bằng chứng bàn giao, có thể hoàn chỉnh chuỗi truy vết. Nếu trình tự thời gian vô lý, ví dụ kho ghi đã nhận trước lúc thực tế lấy, phải xác minh giờ thiết bị hoặc bản ghi sai. Không tự sửa thời gian chỉ để tạo một chuỗi đẹp. Trường hợp sai phải có sự kiện điều chỉnh và người chịu trách nhiệm.

### 7.4. Mất kết nối

Quy tắc ngoại tuyến cần trả lời cụ thể:

- Hồ sơ cục bộ có còn trong hiệu lực được phép tiếp nhận không?
- Lượt lấy có quyền dành riêng cho số lượng đó không, và quyền này được bảo vệ đến khi nào?
- Nhân viên có đủ dữ liệu và khả năng lưu bằng chứng bàn giao cục bộ không?
- Người mua nhận biên nhận bằng cách nào khi chưa gửi thông báo được?
- Dữ liệu chưa đồng bộ bao lâu thì phải báo điều hành, chặn phân công trùng hoặc xử lý lượt đang treo?

Nếu thiếu một điều kiện bắt buộc, phải dừng ở mức chưa nhận hoặc chờ xác minh theo chính sách. Không thiết kế “luôn nhận rồi về sửa”. Khi đã nhận thực tế theo quyền ngoại tuyến hợp lệ, hệ thống ghi rõ chờ đồng bộ; không bắt người mua bàn giao lại để tạo sự kiện trực tuyến.

Quyền ngoại tuyến hết hạn nhưng chưa có báo cáo không được tự giải phóng để tuyến khác đến lấy ngay. Phải xác minh người đi lấy đã nhận hàng chưa, tránh phát sinh hai lượt cùng thu gom một dòng.

### 7.5. Hủy yêu cầu hoặc sửa quyền trong lúc đang lấy

Hủy lịch khi hàng chưa bàn giao và xử lý yêu cầu hủy sau khi hàng đã được nhận là hai việc khác nhau. Nếu nhận hàng lúc 08:42 theo quyền còn hiệu lực, có yêu cầu hủy lúc 09:15, đến 10:05 sự kiện nhận mới lên máy chủ, không được coi hàng chưa từng được nhận chỉ vì thời điểm nhận dữ liệu muộn hơn thời điểm hủy.

Cần đối chiếu thời điểm xảy ra và phiên bản quyền. Phần đã nhận phải tiếp tục được quản lý trách nhiệm; phần chưa nhận có thể dừng theo quyết định hủy. Nếu có tranh chấp về hiệu lực hoặc thời gian, giữ trạng thái ngoại lệ để người có quyền giải quyết. Việc từ chối một cập nhật nghiệp vụ không làm biến mất kiện đang do nhân viên giữ.

## 8. Tách lấy trả khỏi COD và hoàn tiền

COD là khoản thu hộ trong giao dịch được chỉ định. Không được sao chép số COD của vận đơn giao thành số phải thu trên vận đơn chiều trả.

Cần phân biệt:

| Khoản | Chứng từ hoặc dữ liệu đối chiếu | Quy tắc tại điểm lấy |
|---|---|---|
| COD của giao hàng gốc | Bằng chứng giao hàng, bảng kê thu hộ, trạng thái nộp tiền | Giữ lịch sử, không xóa do phát sinh trả hàng |
| Phí lấy trả nếu có | Quyền thu, bên chịu phí, mức phí và phương thức đã duyệt | Chỉ thu đúng khoản được phép, lập xác nhận riêng |
| Khoản dự kiến hoàn | Dòng hàng thực nhận, kiểm tra và quyết định quyền lợi | Không coi là tiền đã hoàn; không tự chi từ tiền COD đang giữ |
| Thu hộ khi giao hàng đổi nếu có | Hồ sơ giao hàng đổi và quyền thu tương ứng | Tách khỏi chiều trả, không tự bù trừ bằng lời nói |

Nếu màn hình nhân viên hiện số phải thu khác bảng kê, phải xác định khoản nào sai trước khi thu hoặc chốt đã thu. Chênh lệch có thể nằm ở cấu hình chiều trả, khoản phí chưa được duyệt hoặc dữ liệu thu hộ gốc chưa đối soát. Đổi trạng thái hàng không giải quyết được chênh lệch tiền.

Trường hợp không có khoản thu/chi ở điểm lấy phải được thể hiện rõ. Một ô tiền để trống có thể bị hiểu là thiếu dữ liệu, không nhất thiết là bằng không.

## 9. Ví dụ hoàn chỉnh: nhận một phần, thiếu mạng và giữ đúng trách nhiệm

### 9.1. Dữ kiện và chính sách riêng của ví dụ

Đơn `DH-580` đã giao đủ, gồm:

| SKU | Hàng đã mua | Số lượng | Đơn giá | Thành tiền |
|---|---|---:|---:|---:|
| NG-01 | Khay đựng đồ màu xám | 2 chiếc | 120.000 đồng | 240.000 đồng |
| HV-02 | Hộp lưu trữ vải màu đen | 1 chiếc | 180.000 đồng | 180.000 đồng |
| **Tổng** | | **3 chiếc** | | **420.000 đồng** |

Bằng chứng giao hàng xác nhận ba chiếc đã giao. Bảng kê COD gốc xác nhận đã thu và đã nộp đủ 420.000 đồng. Ví dụ không có giảm giá, phí giao, thuế hoặc khoản điều chỉnh riêng ảnh hưởng đến giá trị các dòng.

Yêu cầu `TR-580-01` được duyệt lấy một khay NG-01 và một hộp HV-02. Giá trị hàng được đề nghị trả là 300.000 đồng, nhưng đây chưa phải khoản được duyệt hoàn. Vận đơn chiều trả là `VT-580-01`, lần lấy đầu tiên `LT-01`.

Chính sách minh họa quy định:

- Được nhận một phần và kiểm tra mã, màu, số lượng tại điểm lấy.
- Không bắt buộc giữ hộp vận chuyển ban đầu; bao bì thay thế phải bảo vệ được hàng.
- Không nhận sai màu đã được duyệt nếu chưa có quyết định thay đổi phạm vi.
- Không thu phí lấy, không chi hoàn tiền tại điểm lấy; số phải thu/chi ở lượt này đều bằng 0.
- Kho kiểm tra tiếp trước khi bộ phận có quyền quyết định khoản hoàn.
- Quyền lấy đã được dành riêng cho `LT-01`; gói thông tin ngoại tuyến phiên bản 3 có hiệu lực đến 11:00 cùng ngày, theo giờ Việt Nam. Nhân viên có khả năng lưu bằng chứng và xuất biên nhận tại chỗ. Khi chưa rõ kết quả lượt, điều hành không tự cấp quyền trùng cho lượt khác.

### 9.2. Diễn biến

Lúc 08:35, nhân viên mở hồ sơ đã đồng bộ và gặp người bàn giao hợp lệ. Người mua đưa một khay màu xám đúng mã và một hộp vải màu nâu, khác màu được duyệt. Khay được bảo vệ bằng hộp thay thế đạt yêu cầu. Người mua đồng ý chỉ bàn giao phần hợp lệ.

Lúc 08:42, nhân viên nhận một khay vào kiện `KT-580-01`, gắn nhãn chiều trả, ghi bảng kê chỉ có NG-01 số lượng 1, xác nhận bàn giao và cấp biên nhận tại chỗ. Hộp màu nâu vẫn ở người mua, không đi vào kiện. Kết nối bị gián đoạn nên sự kiện tiếp nhận chưa đến máy chủ.

Lúc 09:15, người mua yêu cầu hủy phần chưa lấy của yêu cầu trả. Bộ phận được phép xử lý ghi nhận yêu cầu hủy phần HV-02, không hủy bằng chứng phần khay đã giao. Lúc 10:05, sự kiện nhận khay được đồng bộ. Ứng dụng gửi lại cùng sự kiện thêm một lần vì chưa nhận được phản hồi lần đầu.

### 9.3. Kết quả phải hiển thị tại thời điểm đồng bộ

| Đối tượng | Kết quả đúng | Kết quả sai cần ngăn |
|---|---|---|
| Dòng NG-01 | Được duyệt 1, đã nhận 1; không còn quyền lấy thêm theo phê duyệt này | Tăng thành 2 vì gửi lại sự kiện |
| Dòng HV-02 | Đã nhận 0; phần chưa lấy được hủy theo quyết định, có lịch sử sai màu tại `LT-01` | Đánh dấu đã nhận vì nằm cùng yêu cầu với khay |
| `LT-01` | Hoàn tất một phần: nhận khay, không nhận hộp sai màu | Chuyển thành không thực hiện được do đồng bộ muộn |
| `KT-580-01` | Nhân viên giữ từ 08:42; chờ bàn giao bưu cục hoặc đã bàn giao khi có bằng chứng mới | Tính thời điểm giữ từ 10:05 hoặc xóa kiện vì yêu cầu có phần hủy |
| Yêu cầu trả | Đã xử lý hết phạm vi thu gom sau khi xác nhận phần nhận và phần hủy; còn bước kiểm tra/tiền theo luồng riêng | Ghi toàn bộ 300.000 đồng đã được hoàn |
| Tiền | Giữ nguyên lịch sử COD 420.000 đồng; lượt lấy thu/chi 0; phần khay 120.000 đồng chờ kiểm tra và quyết định | Thu lại 420.000 đồng hoặc chi ngay 120.000 đồng tại chỗ |

Giá trị hàng thực nhận ở lượt này là `1 × 120.000 = 120.000 đồng`. Phần HV-02 chưa lấy có giá trị 180.000 đồng. Hai số này cộng thành 300.000 đồng phạm vi ban đầu, nhưng không phải một bảng kê tiền đã chi. Chỉ khi có kết quả và quyết định phù hợp mới xác định số tiền hoàn thực tế.

Nếu sau đó kho xác nhận kiện và khay phù hợp, bộ phận có thẩm quyền có thể duyệt hoàn 120.000 đồng trong giả định không có điều chỉnh của ví dụ. Trạng thái “đã hoàn tiền” vẫn phải đợi xác nhận giao dịch, không được phát sinh chỉ từ kết quả kiểm tra.

### 9.4. Sản phẩm nghiệp vụ: biên nhận và bộ tiêu chí nghiệm thu

Biên nhận sau đây là đầu ra hoàn chỉnh của lần lấy, không phải phiếu hoàn tiền. Mã sự kiện `EV-LT01-NHAN01` được bổ sung riêng để minh họa nhận diện lần tiếp nhận; hai lần gửi lúc đồng bộ phải giữ cùng mã này.

```text
BIÊN NHẬN LẤY HÀNG TRẢ
Đơn gốc: DH-580 | Yêu cầu trả: TR-580-01
Vận đơn chiều trả: VT-580-01 | Lần lấy: LT-01
Sự kiện tiếp nhận: EV-LT01-NHAN01
Thời điểm bàn giao: 08:42 cùng ngày, giờ Việt Nam
Kiện nhận: KT-580-01
Bảng kê: NG-01, khay màu xám, 1 chiếc
Đã đối chiếu tại điểm lấy: mã, màu, số lượng; bao bì thay thế đạt
Chưa nhận: HV-02, 1 chiếc; người mua đưa màu nâu, khác màu đen được duyệt
Nơi giữ phần chưa nhận: người mua
Người giao: đã xác minh theo phương thức được duyệt cho LT-01
Người nhận: nhân viên được phân công LT-01
Xác nhận: bằng chứng bàn giao tại 08:42 gắn với EV-LT01-NHAN01
Thu tại lượt: 0 đồng | Chi tại lượt: 0 đồng
Nội dung chờ tiếp theo: kho kiểm tra và đơn vị có thẩm quyền quyết định hoàn
Đồng bộ: đang chờ gửi; người mua đã được cấp biên nhận tại chỗ
Tra cứu: bằng mã TR-580-01 qua kênh phục vụ được chủ hàng công bố
```

Trong hồ sơ vận hành thật, vai trò người giao/người nhận ở mẫu phải liên kết tới định danh được phép dùng và bằng chứng xác nhận thực tế; không lấy câu “đã xác minh” thay cho chứng cứ. Yêu cầu hủy HV-02 lúc 09:15 là bản ghi phát sinh sau, không sửa nội dung biên nhận 08:42. Trạng thái gửi của biên nhận được cập nhật khi đồng bộ, còn nội dung hàng đã bàn giao được bảo toàn.

| Mã | Given — Điều kiện ban đầu | When — Sự kiện | Then — Kết quả nghiệm thu |
|---|---|---|---|
| AC-01 | `LT-01` giữ quyền lấy 1 NG-01, quyền ngoại tuyến còn hiệu lực; khay hợp lệ | Bàn giao lúc 08:42, đủ xác nhận và bảng kê | Ghi nhận đúng 1 NG-01 trong `KT-580-01`; chuyển 1 lượng giữ quyền thành đã nhận; nhân viên chịu trách nhiệm từ 08:42 |
| AC-02 | HV-02 được duyệt màu đen; hàng đưa ra màu nâu; được phép nhận một phần | Kết thúc đối chiếu tại người mua | Không đưa HV-02 vào kiện; lưu lý do sai màu; lượt hoàn tất một phần, không tự nâng quyền nhận |
| AC-03 | Phần khay đã bàn giao; HV-02 chưa nhận | Bộ phận có quyền xác nhận hủy phần HV-02 lúc 09:15 | Đóng phần chưa lấy theo quyết định; bảo toàn kiện, biên nhận và quyền trách nhiệm của phần đã nhận |
| AC-04 | Máy chủ chưa có sự kiện khay; sự kiện phát sinh hợp lệ lúc 08:42 | Nhận `EV-LT01-NHAN01` lúc 10:05 rồi nhận lại cùng mã | Một tác động nhận 1 khay; lưu thời điểm phát sinh và nhận dữ liệu riêng; không đổi thành nhận 2 khay hoặc tính trách nhiệm từ 10:05 |
| AC-05 | Bảng kê chiều trả có 1 kiện `KT-580-01` do nhân viên giữ | Bưu cục xác nhận nhận đúng kiện và hiện trạng | Tạo bàn giao mới từ nhân viên sang bưu cục; không sửa biên nhận của người mua; kho nhận tiếp phải có mốc riêng |
| AC-06 | Kho đã nhận kiện nhưng chưa kiểm tra nội dung | Có quét vào kho | Ghi vị trí và bên giữ mới; vẫn chờ kiểm tra, không tự đánh dấu đạt hoặc đã hoàn tiền |
| AC-07 | Kho xác nhận 1 NG-01 phù hợp; không có điều chỉnh giá trị như giả định | Bộ phận có quyền duyệt hoàn 120.000 đồng | Ghi khoản được duyệt riêng; chỉ chuyển đã hoàn tiền sau xác nhận giao dịch thành công, không chi từ COD nhân viên đang giữ |
| AC-08 | COD gốc đã thu/nộp 420.000 đồng; lượt lấy có quyền thu/chi bằng 0 | Màn hình chiều trả hiện nhầm phải thu 420.000 đồng | Chặn chốt thu theo khoản sai, mở ngoại lệ và đối chiếu; không đổi lịch sử COD gốc hay tự bù trừ khoản dự kiến hoàn |

AC-01 đến AC-04 kết thúc phần lấy tại người mua. AC-05 đến AC-07 chỉ định các mốc bàn giao, kiểm tra và tài chính để hoàn chỉnh chuỗi đầu-cuối khi thực tế phát sinh; chúng không khẳng định những mốc đó đã xảy ra lúc 10:05. Nếu bưu cục không xác nhận được kiện hoặc giờ kho mâu thuẫn, giữ mốc đã có và mở ngoại lệ theo chặng, không ép chuỗi sang hoàn tất.

### 9.5. Ba lựa chọn thiết kế và lý do

1. **Chốt theo dòng và bảng kê kiện, không theo tổng giá trị đơn.** Nhờ vậy 1 khay đã nhận không làm hộp sai màu thành đã nhận; 120.000 đồng chỉ là giá trị hàng thực nhận, không phải bằng chứng chi tiền.
2. **Tách thời điểm xảy ra khỏi thời điểm máy chủ nhận, gắn mã sự kiện ổn định.** Bàn giao ngoại tuyến vẫn truy được người giữ từ 08:42, còn việc gửi lại lúc 10:05 không nhân đôi hàng hoặc làm mất lịch sử hủy phần chưa nhận.
3. **Tách bằng chứng giữ hàng, kiểm tra nội dung và xác nhận tiền.** Kho quét đến không đồng nghĩa hàng đạt điều kiện hoàn; bằng chứng giao hàng và bảng kê COD gốc vẫn là nguồn đối chiếu khoản 420.000 đồng, không tạo khoản thu mới.

## 10. Kiểm tra khả năng nghiệm thu bằng các ca vận hành

Các ca sau kiểm tra quy tắc chuyên biệt của điểm lấy trả, không thay thế việc thống nhất chính sách thực tế với chủ hàng.

| Ca kiểm tra | Dữ kiện đầu vào | Kết quả cần quan sát |
|---|---|---|
| Nhận đủ hợp lệ | Đúng quyền, đúng hàng, đủ bằng chứng và bàn giao | Ghi đúng dòng, kiện, thời điểm giữ hàng; không tự hoàn tiền |
| Nhận một phần | Một dòng đạt, một dòng sai màu; chính sách cho phép tách | Chỉ nhận phần đạt; lý do phần chưa nhận có trên biên nhận |
| Không được tách bộ | Dòng là một bộ, thiếu thành phần bắt buộc | Không nhận riêng một phần của bộ nếu chưa được phép |
| Vượt quyền nhận | Được lấy 1, người mua đưa 2 chiếc cùng SKU | Không tiếp nhận chiếc thứ hai theo quyền cũ; không sửa số duyệt tại hiện trường |
| Quét khi chưa bàn giao | Nhân viên chỉ quét nhãn để tra cứu | Không tăng đã nhận; trách nhiệm chưa chuyển |
| Gửi lại sự kiện | Cùng mã sự kiện tiếp nhận gửi hai lần | Một tác động nghiệp vụ, một kiện, một lượng nhận; có thể xác nhận lại an toàn |
| Trùng nhãn vật lý | Hai kiện khác nhau mang cùng mã | Tạo ngoại lệ nhận diện, không âm thầm gộp hoặc đếm hai kiện dưới một mã |
| Nhận kín | Chỉ được kiểm tra vỏ kiện | Nội dung ghi chưa kiểm tra; không hiển thị SKU bên trong đã đối chiếu đạt |
| Ngoại tuyến hợp lệ | Quyền còn hiệu lực, dữ liệu đủ, lưu được bằng chứng | Ghi bàn giao cục bộ, cấp biên nhận theo phương án được duyệt, đồng bộ không cộng trùng |
| Ngoại tuyến hết hiệu lực | Gói thông tin quá hạn hoặc không xác minh được quyền | Không tự nhận mới; chuyển xác minh/hẹn lại và không cấp trùng quyền chưa được giải quyết |
| Sự kiện đến sai thứ tự | Kho ghi nhận trước khi sự kiện lấy được đồng bộ | Giữ bằng chứng, cảnh báo mốc thiếu; dữ liệu muộn không làm lùi vị trí kiện |
| Hủy sau bàn giao | Hàng nhận trước thời điểm yêu cầu hủy | Không xóa hàng đang giữ; xử lý hủy trong phạm vi còn lại hoặc ngoại lệ có thẩm quyền |
| Lệch khoản phải thu | Vận đơn chiều trả hiện COD gốc dù quyền thu là 0 | Không thu sai; ghi ngoại lệ tiền, đối chiếu bảng kê và quyền thu trước khi chốt |
| Kho nhận thiếu kiện | Biên nhận lấy có 2 kiện, bưu cục xác nhận 1 | Giữ nguyên biên nhận lấy; mở chênh lệch bàn giao và xác định bên đang chịu trách nhiệm |

Đối với mọi ca, cần kiểm tra cả màn hình nhân viên, biên nhận người mua, bảng kê bàn giao và dữ liệu tổng hợp. Một ca không đạt nếu giao diện hiện “thành công” nhưng kho không biết trong kiện có gì hoặc người mua không thấy phần đã bị từ chối.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Quét nhãn xong đánh dấu đã nhận | Nhầm tra cứu với bàn giao; hệ thống báo hàng ở nhân viên dù vẫn ở người mua | Chỉ cho chuyển đã nhận khi có quyền hợp lệ, số lượng, bảng kê và bằng chứng bàn giao; quét đơn lẻ chỉ ghi sự kiện tra cứu |
| Nhận một dòng rồi cho cả yêu cầu thành đã nhận đủ | Tổng hợp ở cấp đơn, bỏ qua kết quả theo dòng; kho chờ một món chưa từng được lấy | Ghi từng dòng và lượng nhận/chưa nhận; ví dụ nhận NG-01 không làm HV-02 thành đã nhận; tổng hợp lượt là hoàn tất một phần |
| Đồng bộ lại làm tăng số khay từ 1 thành 2 | Không giữ mã sự kiện khi gửi lại hoặc không kiểm tra tác động đã ghi; vượt quyền thu gom | Dùng lại mã tiếp nhận gốc và xác nhận lại không cộng; hai kiện thật trùng nhãn phải mở ngoại lệ riêng, không coi là gửi lại |
| Dùng bản ghi đến sau để làm lùi kiện từ kho về người mua | Nhầm thứ tự nhận dữ liệu với hành trình thực; làm sai trách nhiệm và vị trí | Giữ cả thời điểm phát sinh lẫn đồng bộ, kiểm tra quan hệ bàn giao; bổ sung mốc thiếu mà không ghi đè trạng thái kho bằng mốc lấy cũ |
| Quyền ngoại tuyến hết hạn là cấp ngay một lượt khác | Chưa biết lượt đầu đã nhận hàng hay chưa; có thể thu gom hai lần cho cùng quyền | Treo cấp lại phần đang giữ cho đến khi xác minh, đối chiếu bằng chứng và kết quả lượt; chỉ giải phóng quyền bằng quyết định có căn cứ |
| Sao COD giao thành khoản thu chiều trả hoặc coi lấy đủ là đã hoàn tiền | Gộp trạng thái hàng với tài chính; phát sinh thu hai lần hoặc ghi chi chưa xảy ra | Đối chiếu riêng quyền thu/chi lượt lấy, bằng chứng giao và bảng kê COD; thu/chi 0 phải ghi 0, hoàn tiền cần quyết định và xác nhận giao dịch |

## Bài thực hành

Bốn bài độc lập, tăng dần từ đối chiếu số lượng đến thiết kế bộ quy tắc. Không cộng gộp quyền thu gom, tiền hoặc sự kiện giữa các bài.

1. **Đối chiếu một lần lấy.** Yêu cầu `TR-A` duyệt 2 hộp đựng đồ mã H-X màu xám và 1 giỏ vải mã G-D màu đen; được nhận một phần. Chưa có lượng nhận hoặc giữ cho lượt khác. Người mua đưa 3 H-X xám và 1 G-D nâu; tất cả có bao bì đạt. **Đầu ra:** bảng theo dòng gồm được duyệt, có thể nhận tối đa, chưa nhận và lý do; nêu điều kiện còn cần để ghi bàn giao và kết quả lượt nếu người mua đồng ý giao phần hợp lệ. Không suy từ số hàng đưa ra thành quyền nhận mới.

2. **Gửi lại khi mất mạng.** `TR-B` duyệt 2 khay K-01, dành riêng cả 2 cho `LT-B`. Quyền ngoại tuyến còn hiệu lực đến 11:00. Nhân viên nhận đủ 2 khay vào một kiện `KT-B` lúc 09:10, xác nhận và cấp biên nhận đầy đủ; máy chủ nhận `EV-B-01` lúc 10:00 rồi nhận lại cùng mã lúc 10:02. **Đầu ra:** lượng đã nhận, còn quyền, đang giữ sau xử lý; số kiện; hai mốc thời gian phải lưu; một tiêu chí Given–When–Then chống cộng trùng và một điều không được suy ra về hoàn tiền.

3. **Mốc bàn giao đến sai thứ tự và lệch khoản thu.** `TR-C` cho nhận 1 bình đựng đồ thường, quyền thu/chi ở điểm lấy đều 0. Biên nhận ghi nhân viên nhận kiện `KT-C` lúc 08:40; bằng chứng kho ghi nhận cùng kiện lúc 10:15 và đến máy chủ lúc 10:16. Bản ghi lấy tại người mua mới đồng bộ lúc 11:00. Vận đơn giao gốc có bằng chứng giao và bảng kê COD đã thu/nộp đủ 250.000 đồng, nhưng màn hình chiều trả hiện phải thu 250.000 đồng. **Đầu ra:** chuỗi mốc cần bảo toàn, vị trí/trách nhiệm sau đối chiếu lúc 11:00, cách xử lý tiền; viết 2 tiêu chí nghiệm thu riêng cho dữ liệu muộn và khoản thu sai. Giả định kho có bằng chứng bàn giao hợp lệ, không có tranh chấp về giờ.

4. **Thiết kế chính sách lấy trọn bộ và xung đột quyền.** `TR-D` duyệt 1 bộ khay B-01 gồm 1 khay và 1 nắp, không được tách bộ. `LT-D1` đang giữ quyền duy nhất, gói ngoại tuyến hết hiệu lực 12:00. Lúc 11:50 người mua chỉ đưa khay, chưa có nắp, chưa bàn giao; nhân viên đang mất mạng. Lúc 12:10 điều hành chưa nhận báo cáo và muốn phân `LT-D2`. **Đầu ra:** bảng quyết định cho thiếu nắp, xuất trình đủ bộ sau 12:00 và yêu cầu cấp lượt mới khi chưa rõ kết quả D1; liệt kê bằng chứng để đóng D1/giải phóng quyền; viết ít nhất 3 tiêu chí nghiệm thu bảo vệ số lượng và trách nhiệm. Không tự sửa thời hạn hoặc tự cấp lại quyền tại hiện trường.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** H-X được duyệt 2, tối đa nhận 2; chiếc thứ ba không có quyền nhận. G-D được duyệt 1 nhưng nhận 0 vì sai màu; cả 1 G-D được duyệt vẫn chưa nhận. Sau khi nhận hợp lệ: H-X đã nhận 2, còn quyền 0; G-D đã nhận 0, còn quyền 1 nếu chưa bị hủy hoặc điều chỉnh. Cần xác minh người giao, quyền và hiệu lực, lập bảng kê kiện và bằng chứng bàn giao cho đúng 2 H-X. Lượt hoàn tất một phần vì còn dòng G-D chưa lấy; không thể gọi chiếc H-X dư là phần còn phải thu gom theo phê duyệt này.

   | Dòng | Được duyệt | Tối đa có thể nhận từ hàng đưa ra | Chưa nhận trong phạm vi duyệt | Lý do / phần ngoài quyền |
   |---|---:|---:|---:|---|
   | H-X xám | 2 chiếc | 2 chiếc | 0 chiếc nếu đã bàn giao hợp lệ | 1 chiếc dư ở người mua, ngoài quyền thu gom |
   | G-D đen | 1 chiếc | 0 chiếc | 1 chiếc | Chỉ có giỏ màu nâu, không đúng biến thể được duyệt |

2. **Bài 2:** Đã nhận 2, còn quyền 0, đang giữ quyền 0; phần giữ 2 đã chuyển sang đã nhận, không tồn tại song song. Có đúng 1 kiện `KT-B`. Lưu thời điểm bàn giao 09:10 và thời điểm máy chủ nhận 10:00; lần gửi lại 10:02 giữ dấu vết tiếp nhận dữ liệu nhưng không tạo bàn giao mới. **Given** EV-B-01 đã tạo tác động nhận 2 K-01, **When** máy chủ nhận lại cùng mã, **Then** vẫn nhận 2, 1 kiện và không tăng lượng giữ hay tiền. Nhận đủ không chứng minh đã kiểm tra đạt hoặc đã hoàn tiền vì hai quyết định đó có luồng và thẩm quyền riêng.

3. **Bài 3:** Giữ mốc lấy 08:40, kho nhận 10:15, máy chủ nhận mốc kho 10:16 và nhận mốc lấy 11:00 cùng bằng chứng liên kết KT-C; nếu có chặng trung gian chưa được ghi thì đánh dấu thiếu chứ không bịa chặng. Lúc 11:00 kiện vẫn ở kho, trách nhiệm nhân viên bắt đầu 08:40 và đã chuyển theo bàn giao kho hợp lệ 10:15; mốc lấy đến muộn chỉ bổ sung lịch sử. **Given** kho đang giữ kiện có chứng cứ, **When** đồng bộ mốc lấy cũ, **Then** không lùi vị trí về nhân viên hay người mua. Khoản phải thu chiều trả đúng là 0; mở ngoại lệ khoản 250.000 đồng, đối chiếu quyền thu với vận đơn gốc, bằng chứng giao và bảng kê COD; không thu lại hoặc xóa khoản COD đã nộp. **Given** quyền thu lượt bằng 0, **When** màn hình hiện 250.000 đồng, **Then** không cho chốt thu theo khoản đó cho đến khi dữ liệu được xử lý đúng thẩm quyền.

4. **Bài 4:** Bảng quyết định tối thiểu như sau:

   | Tình huống | Quyết định |
   |---|---|
   | Chỉ có khay lúc 11:50, thiếu nắp bắt buộc | Chưa nhận bộ hoặc khay riêng; ghi lý do thiếu thành phần và hàng còn ở người mua |
   | Đủ bộ được đưa ra sau 12:00, không có quyền mới | Không tiếp nhận theo gói hết hạn; xin xác minh/gia hạn theo thẩm quyền hoặc hẹn lại |
   | 12:10 chưa biết kết quả D1 nhưng muốn cấp D2 | Chưa cấp trùng quyền; xác minh D1 trước, không coi hết hiệu lực là bằng chứng chưa lấy |

   Hồ sơ đóng D1 phải có kết quả lượt, kiểm tra có/không có bàn giao, lượng thực nhận, kiện và biên nhận nếu đã nhận, lý do chưa nhận, người xác nhận và quyết định giải phóng phần chưa sử dụng. Theo dữ kiện thực tế đã biết chỉ thiếu nắp và chưa bàn giao, đã nhận vẫn là 0; nhưng điều hành chưa nhận báo cáo không được dùng sự im lặng để tự khẳng định điều đó. Ba tiêu chí: (a) **Given** B-01 là bộ không tách, **When** chỉ có khay, **Then** đã nhận 0 bộ và không tạo kiện đã nhận; (b) **Given** quyền hết hạn, **When** đưa đủ bộ mà chưa có quyền mới, **Then** chặn nhận mới và ghi chờ xác minh; (c) **Given** D1 còn giữ quyền chưa giải quyết, **When** yêu cầu phân D2, **Then** chưa cấp cùng quyền cho D2; chỉ cấp sau xác minh và quyết định giải phóng/điều chỉnh có lịch sử. Nếu phát hiện D1 thực tế đã nhận, phải giữ trách nhiệm với hàng đó thay vì giải phóng như chưa nhận.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện của `DH-580` ở mục 9. Các câu hỏi dưới đây là những biến thể độc lập, không cộng dồn vào nhau:

1. Nếu chỉ có thao tác quét nhãn lúc 08:42 nhưng chưa bàn giao, có được tăng lượng NG-01 đã nhận không? Bằng chứng nào còn thiếu?
2. Nếu người mua đưa hai khay xám và không đưa hộp vải, nhân viên được nhận tối đa bao nhiêu khay theo quyền hiện tại? Đơn gốc từng mua hai khay có làm thay đổi giới hạn không?
3. Nếu kho quét nhận `KT-580-01` trước khi sự kiện 08:42 được đồng bộ, cần giữ và bổ sung những mốc nào? Có được tự thay giờ bàn giao tại người mua không?
4. Nếu màn hình yêu cầu thu 420.000 đồng khi lấy trả, trong khi quyền thu lượt này bằng 0, nhân viên cần làm gì? Nguồn nào giúp phân biệt COD gốc và tiền của chiều trả?
5. Nếu kho nhận kiện nguyên vỏ nhưng chưa mở kiểm tra, có đủ điều kiện đánh dấu đã hoàn 120.000 đồng không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Chưa được tăng. Quét để tra cứu không chứng minh hàng đã chuyển tay; thiếu xác nhận bàn giao thực tế, phạm vi và bằng chứng bắt buộc.
2. Tối đa một khay. Quyền thu gom một khay không tự tăng theo số lượng đã mua. Khay còn lại cần phê duyệt riêng hoặc điều chỉnh phạm vi trước khi nhận.
3. Giữ sự kiện kho và sự kiện lấy với thời điểm xảy ra, thời điểm nhận dữ liệu và bằng chứng của từng mốc. Đánh dấu chuỗi thiếu nguồn, bổ sung khi đồng bộ; thời gian mâu thuẫn phải được xác minh chứ không tự sửa.
4. Không thu theo con số sai. Ghi ngoại lệ và đối chiếu quyền thu của lượt lấy với vận đơn, bằng chứng giao hàng và bảng kê COD gốc. Lịch sử thu 420.000 đồng không tạo quyền thu lại ở chiều trả.
5. Chưa đủ. Đó mới là xác nhận nhận kiện. Còn kiểm tra nội dung, quyết định hoàn và xác nhận giao dịch chi tiền theo luồng được phép.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ thử liên kết được đơn gốc, yêu cầu, dòng trả, vận đơn chiều trả, kiện và lần lấy; không dùng chung bộ đếm lần giao gốc với lần lấy.
- [ ] Mỗi quyết định nhận tham chiếu phiên bản quyền, điều kiện, thời hạn và người có thẩm quyền; hàng ngoài phạm vi không được tự đưa vào kiện hợp lệ.
- [ ] Ca nhận một phần thể hiện đúng lượng từng dòng, phần chưa nhận và lý do trên cả màn hình lẫn biên nhận; không đóng mất phần còn lại khi chưa có quyết định.
- [ ] Bảng kê từng kiện khớp hàng được nhận, đơn vị tính và nhãn; nhận kín phải hiện rõ nội dung chưa kiểm tra.
- [ ] Quét tra cứu chưa bàn giao không làm tăng lượng nhận, không chuyển trách nhiệm; bằng chứng bàn giao chỉ lưu dữ liệu cần thiết và có giới hạn quyền xem.
- [ ] Gửi lại cùng mã sự kiện chỉ tạo một tác động; hai kiện thật trùng nhãn mở ngoại lệ nhận diện thay vì gộp âm thầm.
- [ ] Dữ liệu lấy đến sau mốc kho không làm lùi vị trí; có đủ thời điểm xảy ra, thời điểm nhận dữ liệu và cách xử lý mốc thiếu hoặc giờ mâu thuẫn.
- [ ] Ca ngoại tuyến kiểm tra quyền còn hiệu lực, giữ quyền và lưu/cấp bằng chứng; quyền hết hạn chưa rõ kết quả không được tự cấp trùng cho lượt khác.
- [ ] Ca hủy sau bàn giao giữ nguyên lượng đã nhận, biên nhận và người giữ; chỉ xử lý phần chưa nhận trong phạm vi được duyệt.
- [ ] Tiền chiều trả đối chiếu quyền thu/chi riêng với bằng chứng giao và bảng kê COD gốc; ca quyền thu 0 nhưng màn hình hiện COD phải chặn chốt sai và mở ngoại lệ.
- [ ] Bưu cục hoặc kho nhận thiếu kiện tạo chênh lệch tại chặng mới; không sửa biên nhận người mua để khớp số kho.
- [ ] Kho nhận, kiểm tra đạt, duyệt hoàn và xác nhận giao dịch là các mốc riêng; không có ca quét nhận tự sinh trạng thái đã hoàn tiền.

## Kết luận

Thiết kế lấy hàng trả cần nối được quyền thu gom với vật thực nhận và từng lần bàn giao. Đơn hàng, dòng trả, kiện, vận đơn và lần lấy phải có vai trò riêng; quét mã không thay thế bằng chứng chuyển hàng. Khi nhận một phần, mất mạng, gửi trùng, dữ liệu đến sai thứ tự hoặc lệch tiền, hệ thống vẫn phải chỉ ra được hàng nào đã nhận, ai đang giữ, phần nào chưa xử lý và quyết định nào còn đang chờ. Đó là cơ sở để kho tiếp nhận đúng và bộ phận tài chính xử lý đúng, thay vì một trạng thái “trả thành công” không có đủ chứng cứ.

## Tài liệu tham khảo

1. [GS1 — EPCIS and Core Business Vocabulary](https://www.gs1.org/standards/epcis) — Tra cứu mô hình sự kiện truy vết hàng hóa, thời điểm, địa điểm và ngữ cảnh nghiệp vụ để xác định nội dung cần giữ trong nhật ký nhận/bàn giao; không dùng chuẩn này thay cho quyền nhận hoặc chính sách hoàn tiền.
2. [GS1 — Global Traceability Standard](https://www.gs1.org/) — Tra cứu theo tên tiêu chuẩn tại cổng Standards về thiết kế chuỗi truy vết và dữ liệu cần gắn với các sự kiện theo dõi; dùng để rà soát liên kết qua từng bên giữ kiện chiều trả.
3. [GS1 — General Specifications](https://www.gs1.org/) — Tra cứu theo tên tài liệu các quy tắc nhận diện đơn vị logistics và mã SSCC khi doanh nghiệp áp dụng GS1; dùng để đối chiếu thiết kế nhãn kiện và quan hệ định danh, không mặc định mã kiện nội bộ là SSCC.

Các tài liệu GS1 hỗ trợ truy vết và nhận diện. Điều kiện nhận tại người mua, quyền ngoại tuyến, lấy một phần và quyền thu/chi vẫn phải được chủ hàng phê duyệt thành chính sách có phiên bản; dữ kiện của ví dụ không phải điều khoản bắt buộc do GS1 quy định.
