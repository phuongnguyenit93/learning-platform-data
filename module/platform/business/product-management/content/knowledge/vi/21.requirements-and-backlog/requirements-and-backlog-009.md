# Liên kết yêu cầu với giả thuyết, thiết kế và kế hoạch đo lường

> **Trọng tâm bài học:** Giữ được đường truy vết từ vấn đề của người dùng qua giả thuyết, yêu cầu và phiên bản thiết kế đến dữ liệu dùng để ra quyết định. **Nguyên tắc cốt lõi:** Nghiệm thu triển khai xác minh sản phẩm làm đúng yêu cầu; kiểm chứng giả thuyết cần thêm phép đo đáng tin và điều kiện đánh giá đã chốt trước, kể cả khi kết quả khiến nhóm phải dừng phương án.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt giả thuyết sản phẩm, yêu cầu, phương án thiết kế và chỉ số đánh giá.
- Tạo một chuỗi liên kết đủ rõ để nhóm phát triển, thiết kế và phân tích cùng sử dụng.
- Viết yêu cầu có tiêu chí nghiệm thu, đồng thời xác định cách kiểm chứng tác động sau phát hành.
- Cập nhật chuỗi liên kết khi phạm vi hoặc thiết kế thay đổi, không biến bảng truy vết thành công việc ghi chép hình thức.

Một mục backlog có thể được viết rất rõ nhưng vẫn không đáng làm. Nhóm biết phải xây màn hình nào, kiểm thử nút nào, nhưng không biết vì sao thay đổi đó giúp người dùng, thiết kế đang kiểm chứng điều gì và sau khi phát hành sẽ dựa vào đâu để quyết định tiếp.

Trong quản lý sản phẩm, liên kết yêu cầu với giả thuyết, thiết kế và kế hoạch đo lường giúp giữ nguyên ý định sản phẩm từ lúc xác định vấn đề đến lúc đánh giá kết quả. Đây là khả năng truy vết: từ một yêu cầu có thể lần về vấn đề cần giải quyết; từ một kết quả có thể tìm lại giả thuyết, phiên bản trải nghiệm và các yêu cầu đã tạo ra nó.

## 1. Các câu hỏi phải được trả lời riêng

| Thành phần | Câu hỏi chính | Ví dụ ngắn |
|---|---|---|
| Vấn đề hoặc cơ hội | Người dùng đang gặp khó khăn gì và điều đó ảnh hưởng đến mục tiêu sản phẩm ra sao? | Người muốn đặt lịch chưa biết có khung giờ phù hợp hay không |
| Giả thuyết | Nếu thay đổi điều gì thì kết quả nào sẽ thay đổi, với ai và vì sao? | Cho xem lịch trước biểu mẫu sẽ giúp nhiều khách hoàn tất đặt lịch hơn |
| Yêu cầu | Hệ thống hoặc trải nghiệm bắt buộc phải đáp ứng điều gì? | Khách được xem các khung giờ còn nhận lịch trước khi nhập thông tin liên hệ |
| Thiết kế | Nhóm chọn cách nào để đáp ứng yêu cầu? | Một danh sách ngày và khung giờ nằm trước biểu mẫu liên hệ |
| Kế hoạch đo lường | Thu thập và phân tích dữ liệu nào để quyết định giữ, sửa hay bỏ thay đổi? | So sánh tỷ lệ có lịch xác nhận trong 24 giờ giữa hai nhóm thử nghiệm |

Một giả thuyết tốt có thể sai. Một yêu cầu tốt phải đủ rõ để kiểm tra việc thực hiện. Một thiết kế tốt phải giải thích được cách đáp ứng yêu cầu và xử lý tình huống ngoại lệ. Kế hoạch đo lường phải giúp nhóm nhận biết kết quả, kể cả khi kết quả không thuận lợi.

Ví dụ, “tăng tỷ lệ đặt lịch” là mục tiêu, chưa phải yêu cầu có thể nghiệm thu. “Thêm lịch dạng thẻ” là một lựa chọn giao diện, chưa giải thích được vấn đề cần giải quyết. “Ghi nhận số lần nhấn nút” là một hoạt động thu thập dữ liệu, chưa chứng minh người dùng đặt lịch thành công.

### 1.1. Chuỗi liên kết tối thiểu

```mermaid
flowchart TD
    G["Mục tiêu sản phẩm"] --> O["Vấn đề và bằng chứng hiện có"]
    O --> H["Giả thuyết và giả định cần kiểm chứng"]
    H --> R["Yêu cầu và tiêu chí nghiệm thu"]
    R --> D["Phiên bản thiết kế và trạng thái ngoại lệ"]
    D --> T["Sự kiện và định nghĩa chỉ số"]
    T --> Q{"Dữ liệu đủ đáng tin để đánh giá?"}
    Q -->|Chưa| T
    Q -->|Có| K["Quyết định và điều đã học"]
    D -->|Phát hiện giả định sai| H
    K -->|Điều chỉnh backlog| R
```

Trong thực tế, đây không phải quy trình một chiều. Khi dựng nguyên mẫu, nhóm có thể phát hiện giả định về lịch trống không đúng. Khi xác định sự kiện dữ liệu, nhóm có thể nhận ra “hoàn tất” đang được hiểu khác nhau giữa giao diện và hệ thống vận hành. Các phát hiện đó cần quay lại sửa giả thuyết hoặc yêu cầu trước khi triển khai sâu hơn.

### 1.2. Quan hệ không bắt buộc một đối một

Một giả thuyết thường cần nhiều yêu cầu cùng hoạt động. Một yêu cầu cũng có thể hỗ trợ nhiều giả thuyết hoặc nhiều mục tiêu chất lượng. Không cần tạo một giả thuyết tăng trưởng riêng cho mọi yêu cầu kỹ thuật.

Chẳng hạn, ngăn xác nhận trùng lịch là yêu cầu về tính đúng đắn của hệ thống. Nó có thể là điều kiện bắt buộc để thử nghiệm trải nghiệm đặt lịch, dù nhóm không chạy thử nghiệm “có chống trùng” với “không chống trùng”. Tương tự, yêu cầu bảo vệ dữ liệu, khả năng tiếp cận và tính toàn vẹn giao dịch không nên bị loại chỉ vì chưa gắn được với một mức tăng chuyển đổi.

## 2. Tình huống xuyên suốt: cho xem lịch trước biểu mẫu

Các mã, số liệu và phiên bản dưới đây là dữ liệu giả định phục vụ học tập, không phải kết quả nghiên cứu của một sản phẩm thực tế.

Một sản phẩm cho phép khách đặt lịch tư vấn với trung tâm đào tạo. Luồng hiện tại yêu cầu khách điền biểu mẫu liên hệ trước khi xem khung giờ. Nhóm sản phẩm muốn tăng số lượt đặt lịch được xác nhận mà không làm tăng lịch sai hoặc công việc xử lý lại cho trung tâm.

### 2.1. Tách quan sát khỏi kết luận

| Mã | Thông tin hiện có | Có thể kết luận gì? | Chưa thể kết luận gì? |
|---|---|---|---|
| E-01 | Trong giai đoạn tham chiếu, 1.000 trên 4.000 mã khách truy cập hợp lệ có lịch xác nhận trong 24 giờ | Tỷ lệ tham chiếu là 25% theo cách đếm đã chọn | Chưa biết lý do 75% còn lại không hoàn tất |
| E-02 | Trong 8 phiên quan sát, 6 người hỏi về khung giờ trước khi muốn nhập liên hệ | Sự không chắc chắn về thời gian là một vấn đề đáng kiểm tra | Không thể suy ra 75% toàn bộ khách đều gặp vấn đề này |
| E-03 | Đội vận hành cho biết lịch có thể thay đổi trong lúc khách điền biểu mẫu | Thiết kế cần xử lý tình huống khung giờ vừa hết chỗ | Chưa biết tần suất xung đột trong toàn bộ lưu lượng |

Vấn đề được mô tả ở mức hành vi:

> O-01: Khách chưa biết có lịch phù hợp nên có thể ngần ngại cung cấp thông tin để tiếp tục. Nhóm cần kiểm tra liệu cho xem lịch sớm hơn có làm tăng số lượt đặt lịch thực sự được xác nhận hay không.

Cách mô tả này giữ nguyên yếu tố chưa chắc chắn. Nhóm chưa tuyên bố rằng biểu mẫu hiện tại là nguyên nhân duy nhất làm khách rời đi. Biểu mẫu dài, chất lượng lưu lượng hoặc nội dung tư vấn chưa rõ cũng có thể là những cách giải thích khác.

### 2.2. Viết giả thuyết có cơ chế tác động

```text
H-01, phiên bản 1

Đối tượng:
Khách truy cập luồng đặt lịch trên thiết bị di động trong phạm vi thử nghiệm.

Thay đổi:
Cho xem và chọn khung giờ trước biểu mẫu liên hệ.

Kết quả kỳ vọng:
Tỷ lệ có ít nhất một lịch xác nhận trong 24 giờ sau khi được phân nhóm
cao hơn nhóm dùng luồng hiện tại ít nhất 5 điểm phần trăm.

Cơ chế dự kiến:
Khách biết trước có khung giờ phù hợp nên bớt ngần ngại hoàn tất biểu mẫu.

Điều kiện bảo vệ:
Không tạo lịch trùng do gửi lặp; mức xử lý lại của vận hành không tăng
quá ngưỡng đã thống nhất.
```

Từ 25% lên 30% là tăng **5 điểm phần trăm**, tương đương tăng tương đối 20%. Hai cách diễn đạt này không được dùng lẫn nhau.

Mức 5 điểm phần trăm là ngưỡng tác động có ý nghĩa đối với quyết định trong ví dụ, không phải chuẩn chung cho mọi sản phẩm. Nhóm còn phải xác định lượng mẫu, thời gian theo dõi và cách phân tích đủ phù hợp để đánh giá mức thay đổi đó.

### 2.3. Ghi rõ những giả định có thể làm giả thuyết thất bại

- Lịch được hiển thị phản ánh đủ chính xác khả năng nhận lịch của trung tâm.
- Khách hiểu múi giờ và ngày giờ đang xem.
- Việc phải xem lịch trước không tạo thêm trở ngại lớn cho người đã muốn nhập liên hệ ngay.
- Hai nhóm thử nghiệm nhận cùng một định nghĩa về lịch được xác nhận.
- Hệ thống có thể nối kết việc phân nhóm với xác nhận đặt lịch, kể cả khi khách quay lại trong cửa sổ 24 giờ.

Nếu giả định đầu tiên chưa đúng, thiết kế đẹp hơn khó tạo ra trải nghiệm đáng tin. Nhóm có thể phải xử lý nguồn dữ liệu lịch trước khi thực hiện thử nghiệm H-01.

## 3. Chuyển giả thuyết thành yêu cầu và thiết kế có thể truy vết

Không cần chép toàn bộ giả thuyết vào mọi ticket. Một liên kết tới bản giả thuyết có mã, phiên bản và người phụ trách thường hữu ích hơn nhiều bản sao dễ lệch nhau.

### 3.1. Bảng liên kết cho một lát cắt sản phẩm

| Mã yêu cầu | Yêu cầu hoặc ràng buộc | Căn cứ | Thiết kế liên quan | Kiểm tra thực hiện | Đánh giá sau phát hành |
|---|---|---|---|---|---|
| R-01 | Xem và chọn khung giờ trước biểu mẫu liên hệ | O-01, H-01 | D-01 v2: danh sách ngày, giờ, múi giờ và trạng thái hết lịch | AT-01: thứ tự luồng, dữ liệu hiển thị, lựa chọn được giữ lại | M-01 là kết quả chính; M-02 giúp chẩn đoán bước chọn giờ |
| R-02 | Kiểm tra lại tình trạng khung giờ khi gửi yêu cầu; hỗ trợ chọn lại khi hết chỗ | E-03, điều kiện đúng đắn của H-01 | D-02 v1: thông báo xung đột và đường quay lại chọn giờ | AT-02: hai khách cùng chọn một chỗ; gửi lặp; dữ liệu đang nhập | M-03 theo dõi xung đột; M-04 theo dõi lịch trùng do gửi lặp |
| R-03 | Ghi nhận phân nhóm và xác nhận đặt lịch theo định nghĩa chung | Nhu cầu kiểm chứng H-01 | Dữ liệu luồng và hợp đồng sự kiện T-01 v1 | AT-03: đối soát giao dịch với sự kiện, nối mã thử nghiệm | Kiểm tra chất lượng dữ liệu trước khi đọc M-01 |
| C-01 | Không đưa tên, số điện thoại hoặc nội dung tư vấn vào sự kiện phân tích | Giới hạn dữ liệu cần cho phép đo | T-01 v1: chỉ dùng mã nối kết cần thiết | Kiểm tra tải dữ liệu sự kiện và quyền truy cập | Rà soát định kỳ phạm vi dữ liệu thu thập |
| C-02 | Chọn lịch và hiểu thông báo lỗi được khi không dùng chuột | Yêu cầu chất lượng trải nghiệm | D-01 v2, D-02 v1: thứ tự tương tác và nhãn điều khiển | Kiểm tra thao tác bàn phím và công cụ hỗ trợ phù hợp | Phản hồi về trở ngại tiếp cận; không thay thế kiểm thử trước phát hành |

Các mã giúp truy vết, không tạo ra bằng chứng. Một hàng có đủ mã nhưng dẫn tới bản thiết kế đã lỗi thời vẫn không dùng được.

Ở đây R-03 là yêu cầu phục vụ khả năng học hỏi, không phải một tính năng tạo giá trị trực tiếp cho khách. Tuy vậy, thiếu R-03 thì nhóm có thể phát hành đúng luồng nhưng không biết H-01 có được ủng hộ hay không.

### 3.2. Viết một yêu cầu đủ rõ để phát triển và kiểm thử

**R-01: Xem và chọn khung giờ trước biểu mẫu**

- **Người dùng:** khách trong luồng đặt lịch tư vấn.
- **Nhu cầu:** biết có giờ phù hợp trước khi nhập thông tin liên hệ.
- **Kết quả cần đạt:** khách chọn được một khung giờ đang nhận lịch và hiểu rằng lịch chỉ được xác nhận sau bước gửi thành công.
- **Phạm vi:** một lịch tư vấn cho mỗi lần hoàn tất luồng; chưa bao gồm đặt lịch định kỳ hoặc đồng bộ lịch cá nhân.
- **Liên kết:** O-01, H-01 v1, D-01 v2, M-01, M-02, AT-01.

Tiêu chí nghiệm thu mẫu:

1. Khi khách bắt đầu luồng, danh sách ngày và khung giờ xuất hiện trước biểu mẫu liên hệ; múi giờ được thể hiện rõ.
2. Khi khách chọn một khung giờ còn nhận lịch và tiếp tục, biểu mẫu hiển thị lại ngày giờ đã chọn.
3. Khi khách quay về bước chọn giờ, lựa chọn cũ vẫn được giữ nếu còn phù hợp; hệ thống không khẳng định chỗ đã được giữ chỉ vì khách đã chọn.
4. Khi không còn khung giờ trong phạm vi đang xem, màn hình hiển thị trạng thái hết lịch và hướng dẫn bước tiếp theo đã được nhóm chốt, không hiển thị danh sách trống không giải thích.
5. Khi tải lịch thất bại, khách thấy thông báo và cách thử lại; không diễn giải lỗi tải thành “không còn lịch”.
6. Thứ tự tương tác, nhãn điều khiển và trạng thái lựa chọn đáp ứng kiểm tra khả năng tiếp cận đã thống nhất trong C-02.

Các tiêu chí trên kiểm tra sản phẩm đã hoạt động đúng yêu cầu hay chưa. Chúng không có tiêu chí “tỷ lệ đặt lịch tăng 5 điểm phần trăm”, vì một ticket hoàn thành không bảo đảm hành vi thị trường sẽ thay đổi.

### 3.3. Tách tiêu chí nghiệm thu khỏi kết quả kỳ vọng

**Nghiệm thu triển khai:** chọn giờ hoạt động, xử lý hết lịch đúng, không xác nhận nhầm, sự kiện được ghi đúng.

**Kiểm chứng giả thuyết:** sau khi đủ dữ liệu hợp lệ, tỷ lệ xác nhận có tăng theo mức nhóm cần hay không và các chỉ số bảo vệ có ổn không.

Nhóm có thể nghiệm thu R-01 và R-02 thành công nhưng H-01 không được ủng hộ. Khi đó sản phẩm không nhất thiết có lỗi triển khai; cơ chế hành vi dự đoán có thể sai hoặc tác động quá nhỏ. Ngược lại, tỷ lệ chuyển đổi tăng không cho phép bỏ qua lỗi tạo lịch trùng.

### 3.4. Gắn yêu cầu với trạng thái thiết kế, không chỉ màn hình thuận lợi

Một đường dẫn tới trang thiết kế tổng không đủ để kiểm tra R-02. Cần biết chính xác vị trí và phiên bản của:

- Trạng thái đang tải lịch, có lịch, hết lịch và tải thất bại.
- Trạng thái đã chọn khung giờ và chưa chọn khung giờ.
- Trường hợp khung giờ hết chỗ trong lúc khách nhập biểu mẫu.
- Trạng thái gửi thành công, gửi thất bại và thử gửi lại.
- Cách giữ lại thông tin cần thiết khi khách phải chọn lại, theo giới hạn dữ liệu đã thống nhất.

Với R-02, xác nhận phải dựa trên kết quả từ hệ thống đặt lịch. Nhấn nút “Xác nhận” hoặc nhìn thấy hiệu ứng tải xong không đủ để được tính là có lịch thành công.

## 4. Thiết kế kế hoạch đo lường cùng lúc với yêu cầu

Kế hoạch đo lường cần được bàn trước khi triển khai, vì cách phân nhóm, nối dữ liệu và ghi nhận xác nhận ảnh hưởng trực tiếp đến yêu cầu hệ thống. Đợi đến lúc ra mắt mới hỏi “theo dõi chỉ số gì?” thường dẫn tới mất dữ liệu không thể thu lại.

### 4.1. Chốt đơn vị phân tích và điều kiện tham gia

Trong ví dụ này, đơn vị phân nhóm và phân tích là **mã khách truy cập ổn định trên cùng trình duyệt** (`visitor_id`), không khẳng định đó là một người duy nhất trên mọi thiết bị.

- Khách đủ điều kiện khi bắt đầu luồng đặt lịch trên thiết bị di động trong phạm vi thử nghiệm; quy tắc loại nhân viên và lưu lượng tự động được xác định trước.
- Hệ thống phân nhóm trước khi hiển thị trải nghiệm thử nghiệm và giữ nguyên nhóm cho cùng mã khách truy cập.
- Nhóm đối chứng dùng thứ tự hiện tại. Nhóm thử nghiệm xem lịch trước biểu mẫu. Các thay đổi không cần thiết khác được giữ như nhau.
- Một mã khách chỉ được tính một lần trong mẫu phân tích, kể cả khi mở luồng nhiều lần.
- Không loại khách vì sau phân nhóm họ gặp lỗi tải, không thấy lịch hoặc không tương tác. Những trường hợp đó là một phần của hiệu quả thực tế của phương án.
- Nếu mã khách bị mất khi đổi thiết bị hoặc xóa dữ liệu trình duyệt, nhóm ghi nhận đó là giới hạn của phép đo; không gọi số liệu này là số người được khử trùng lặp hoàn toàn.

Dùng người đã chọn giờ làm mẫu số chính sẽ loại chính những người bị thiết kế làm nản lòng trước bước chọn. Khi đó hai nhóm không còn được so sánh trên cùng cơ sở ban đầu.

Lịch tư vấn là nguồn cung hữu hạn: khách ở một nhóm có thể lấy mất chỗ mà khách nhóm kia muốn chọn. Nếu tác động chéo này đáng kể, phân nhóm theo mã khách chưa đủ để tách riêng tác động; cần cùng người phụ trách phân tích chọn thiết kế phù hợp, chẳng hạn tách nguồn cung tương đương hoặc phân nhóm theo cụm phù hợp và điều chỉnh cách phân tích. Không coi kiểm tra tỷ lệ phân nhóm là đã loại hết rủi ro cạnh tranh nguồn cung.

### 4.2. Định nghĩa chỉ số bằng tử số, mẫu số và thời gian

| Mã | Vai trò | Định nghĩa dùng trong ví dụ | Cách đọc |
|---|---|---|---|
| M-01 | Kết quả chính | Số `visitor_id` được phân nhóm có ít nhất một lịch được hệ thống xác nhận trong 24 giờ kể từ lần phân nhóm đầu, chia cho toàn bộ `visitor_id` hợp lệ được phân nhóm | Đo hoàn tất thực sự, mỗi mã khách tối đa một lần |
| M-02 | Chẩn đoán | Số `visitor_id` có sự kiện chọn giờ trong 24 giờ, chia cho toàn bộ `visitor_id` hợp lệ được phân nhóm | Cho biết có thay đổi ở bước chọn giờ; không thay thế M-01 |
| M-03 | Bảo vệ và chẩn đoán | Số lần gửi đặt lịch bị từ chối vì khung giờ hết chỗ, chia cho tổng lần gửi đặt lịch hợp lệ; khử trùng lặp theo mã lần gửi | Phát hiện vấn đề cập nhật lịch hoặc xử lý cạnh tranh |
| M-04 | Điều kiện dừng về tính đúng đắn | Số lần gửi tạo nhiều hơn một lịch xác nhận ngoài ý muốn, chia cho tổng lần gửi hợp lệ | Mục tiêu bằng 0; phát hiện một trường hợp đã cần điều tra và xử lý |
| M-05 | Bảo vệ vận hành | Số lịch cần nhân viên sửa ngày giờ do sai thông tin hoặc xung đột trong 48 giờ sau xác nhận, chia cho số lịch đã có đủ 48 giờ theo dõi | Mức tăng chấp nhận trong ví dụ không quá 2 điểm phần trăm so với đối chứng |

Với M-03 và M-04, thử gửi lại cùng một yêu cầu do mạng chập chờn không được tự động biến thành nhiều lần gửi độc lập. Nhóm cần thống nhất cách nhận diện một lần gửi và phân biệt nó với một lựa chọn mới có chủ ý của khách.

Để các chỉ số cùng bám vào phạm vi thử nghiệm, M-03 và M-04 chỉ lấy các lần gửi hợp lệ trong 24 giờ từ lúc phân nhóm đầu; M-05 lấy các lịch xác nhận trong chính cửa sổ đó rồi theo dõi thêm 48 giờ cho từng lịch. M-04 cần đối soát số mã lịch khác nhau theo mã lần gửi trong hệ thống đặt lịch, không chỉ đếm mã khách trong M-01 vì cách đếm một khách một lần có thể che lỗi tạo trùng.

M-05 chỉ phản ánh việc phải sửa lịch trong cửa sổ 48 giờ sau xác nhận, không đại diện cho toàn bộ chất lượng buổi tư vấn. Nếu mục tiêu sản phẩm còn bao gồm khách thực sự đến tư vấn, cần một chỉ số dài hạn riêng và thời gian quan sát tương ứng.

Mức ngưỡng cho M-03, thời lượng thử nghiệm và lượng mẫu phải được chốt trước khi chạy. Trong ví dụ, chưa có số liệu tham chiếu về xung đột để đặt một ngưỡng có căn cứ. Nhóm cần đo thử và thống nhất giới hạn này, thay vì bịa một con số rồi coi đó là chuẩn.

### 4.3. Hợp đồng sự kiện phải đủ để tái tạo phép đo

| Sự kiện | Khi nào ghi nhận? | Nguồn đáng tin cậy | Dùng để làm gì? |
|---|---|---|---|
| `experiment_assigned` | Lần đầu mã khách hợp lệ được phân nhóm | Hệ thống phân nhóm | Xác định mẫu số, nhóm và mốc bắt đầu 24 giờ |
| `schedule_rendered` | Danh sách lịch hoặc trạng thái hết lịch đã hiển thị | Giao diện | Chẩn đoán mức tiếp cận trải nghiệm và lỗi tải |
| `slot_selected` | Khách chọn một khung giờ | Giao diện | Tính M-02, phân tích bước chọn |
| `booking_confirmed` | Hệ thống đặt lịch lưu thành công và trả trạng thái xác nhận | Hệ thống đặt lịch | Tính tử số M-01, đối soát lịch |
| `booking_conflict` | Một lần gửi bị từ chối do khung giờ không còn nhận lịch | Hệ thống đặt lịch | Tính M-03, kiểm tra R-02 |
| `booking_corrected_by_staff` | Nhân viên lưu một lần sửa thuộc nhóm lý do đã định nghĩa | Hệ thống vận hành | Tính M-05 theo từng lịch |

Hợp đồng sự kiện T-01 cần quy định tối thiểu:

- Mã sự kiện để khử trùng lặp; thời điểm phát sinh; phiên bản cấu trúc dữ liệu.
- Mã thử nghiệm, phiên bản thử nghiệm, nhóm được phân và mã khách dùng để nối dữ liệu.
- Mã lần gửi hoặc mã lịch ở những sự kiện cần đối soát, chỉ trong phạm vi quyền truy cập cần thiết.
- Danh mục lý do sửa lịch, từ chối hoặc lỗi; không để mọi lỗi nằm trong một nhãn “khác”.
- Cách xử lý sự kiện đến muộn, gửi lại và thiếu mã nối kết.
- Người sở hữu định nghĩa và quy trình thay đổi cấu trúc sự kiện.

Không đưa thông tin liên hệ hoặc nội dung tư vấn vào sự kiện chỉ vì chúng có sẵn trong biểu mẫu. Mã thay thế vẫn có thể liên kết với hồ sơ trong hệ thống khác, nên cũng cần giới hạn quyền truy cập và thời gian lưu phù hợp. Phép đo chỉ nên lấy dữ liệu cần để trả lời câu hỏi đã nêu.

### 4.4. Kiểm tra dữ liệu trước khi diễn giải kết quả

Trước khi mở rộng lưu lượng, nhóm cần xác minh:

1. Một mã khách không bị đổi nhóm ngoài quy tắc đã thống nhất.
2. Xác nhận đặt lịch thử có thể nối đúng về lần phân nhóm và nằm đúng cửa sổ thời gian.
3. Tải lại trang xác nhận không làm tăng số lịch thành công.
4. Lỗi tải giao diện không làm biến mất khách khỏi mẫu số phân nhóm.
5. Số lịch trong hệ thống đặt lịch có thể đối soát với sự kiện phân tích; các phần chênh lệch được giải thích.
6. Dữ liệu thử, nhân viên và lưu lượng không hợp lệ được xử lý bằng cùng quy tắc ở hai nhóm.
7. Tỷ lệ phân nhóm và mức thiếu dữ liệu không có lệch bất thường cần điều tra.

Nếu sự kiện xác nhận của một nhóm bị thiếu nhiều hơn nhóm kia, chênh lệch chuyển đổi có thể chỉ là lỗi đo. Khi chưa giải thích được sự chênh lệch này, không nên ra quyết định về H-01.

## 5. Từ kế hoạch đo đến quyết định sản phẩm

Có một dashboard không đồng nghĩa với có kế hoạch ra quyết định. Trước khi chạy, cần ghi lại nhóm sẽ làm gì trong các trường hợp kết quả khác nhau.

### 5.1. Một phiếu quyết định ngắn

```text
Giả thuyết: H-01 v1
Phương án: D-01 v2 + D-02 v1
Phạm vi giao hàng: R-01, R-02, R-03, C-01, C-02
Chỉ số chính: M-01
Tác động tối thiểu cần quan tâm: +5 điểm phần trăm so với đối chứng
Chỉ số bảo vệ: M-03, M-04, M-05
Điều kiện đọc kết quả: dữ liệu đạt kiểm tra chất lượng; đủ mẫu và thời gian
Cửa sổ chuyển đổi: 24 giờ từ lúc phân nhóm
Cửa sổ vận hành: 48 giờ từ lúc xác nhận
Người quyết định: PM cùng các bên chịu trách nhiệm về vận hành và chất lượng
```

Phiếu này cần bổ sung kế hoạch phân tích trước khi thử nghiệm thực sự: cách tính lượng mẫu, thời lượng tuyển mẫu, tiêu chí về độ bất định, cách xử lý nhiều lần xem kết quả và điều kiện dừng sớm. Các con số minh họa trong bài không thay thế công việc đó.

Không kết thúc đọc M-01 ngay lúc ngừng nhận khách mới. Khách được phân nhóm cuối cùng vẫn cần đủ 24 giờ để chuyển đổi. Lịch được xác nhận gần cuối cửa sổ đó còn cần đủ 48 giờ tiếp theo để đánh giá M-05. Thời điểm chốt dữ liệu phải tính cả thời gian trưởng thành của kết quả và độ trễ thu thập.

### 5.2. Các nhánh quyết định

| Kết quả quan sát | Hướng xử lý |
|---|---|
| Tác động đạt mức cần quan tâm, độ bất định đáp ứng kế hoạch, chỉ số bảo vệ ổn | Cân nhắc mở rộng có kiểm soát và tiếp tục theo dõi vận hành |
| Chỉ số chính tăng nhưng lịch trùng xuất hiện hoặc mức xử lý lại vượt giới hạn | Không coi là thành công; xử lý vấn đề hoặc dừng phương án theo mức nghiêm trọng |
| Chỉ số chính chưa rõ, lượng mẫu còn thiếu | Ghi nhận chưa kết luận; tiếp tục theo kế hoạch hoặc quyết định dừng vì chi phí, không gọi là “không có tác động” |
| Chọn giờ tăng nhưng xác nhận không tăng | Điều tra đoạn từ chọn giờ đến xác nhận; không dùng M-02 để tuyên bố H-01 thành công |
| Số liệu không đáng tin vì sai sự kiện hoặc sai phân nhóm | Sửa phép đo; đánh giá khả năng phải chạy lại trước khi kết luận về thiết kế |
| Kết quả không ủng hộ giả thuyết với độ chính xác đủ cho quyết định | Giữ hoặc quay lại phương án cũ; cập nhật giả định và chọn hướng kiểm chứng tiếp theo |

Nếu chỉ so sánh trước và sau phát hành, mùa tuyển sinh, chiến dịch quảng cáo hoặc thay đổi nguồn khách đều có thể làm tỷ lệ chuyển đổi thay đổi. Một thử nghiệm phân nhóm ngẫu nhiên được triển khai đúng giúp giảm các cách giải thích cạnh tranh đó. Khi không thể thử nghiệm như vậy, nhóm cần chọn phương pháp phù hợp khác và trình bày rõ giới hạn suy luận, không diễn đạt tương quan thành quan hệ nhân quả.

### 5.3. Phân biệt “phát hành”, “học được” và “tạo giá trị”

- **Phát hành:** thay đổi đã đến được phạm vi khách dự kiến.
- **Học được:** nhóm có dữ liệu đủ đáng tin để cập nhật niềm tin về H-01 hoặc xác định một giả định quan trọng còn thiếu.
- **Tạo giá trị:** kết quả có ý nghĩa cho khách và sản phẩm, đồng thời không gây đánh đổi vượt mức chấp nhận.

Trạng thái hoàn thành backlog nên phản ánh giao hàng. Kết luận giả thuyết và quyết định sản phẩm nên được lưu ở bản ghi riêng có liên kết ngược. Nếu gộp cả ba thành một nhãn “Done”, nhóm sẽ khó nhận ra tính năng đã ra mắt nhưng chưa ai đánh giá tác động.

## 6. Duy trì liên kết khi backlog và thiết kế thay đổi

Truy vết có ích khi giúp nhóm trả lời nhanh một câu hỏi hoặc tránh một sai lầm. Không cần xây một hệ thống tài liệu phức tạp cho mọi thay đổi nhỏ.

### 6.1. Bộ thông tin tối thiểu nên có

Mỗi hạng mục đáng kể cần tìm được:

- Vấn đề và bằng chứng làm căn cứ, kèm giới hạn của bằng chứng.
- Giả thuyết hoặc lý do bắt buộc phải làm, chẳng hạn tính đúng đắn hay vận hành.
- Yêu cầu, tiêu chí nghiệm thu và phần không nằm trong phạm vi.
- Bản thiết kế được chọn với phiên bản hoặc mốc duyệt rõ ràng.
- Định nghĩa chỉ số, sự kiện cần có và người theo dõi.
- Kết quả, quyết định và lý do sau khi triển khai.

Có thể lưu các phần này trong công cụ backlog, tài liệu và nơi lưu thiết kế đang dùng. Điều quan trọng là có nguồn chính cho mỗi phần và liên kết hai chiều khi cần, thay vì sao chép nội dung dài ở nhiều nơi.

### 6.2. Phân công trách nhiệm

| Vai trò | Trách nhiệm chính trong chuỗi liên kết |
|---|---|
| Quản lý sản phẩm | Giữ rõ vấn đề, giả thuyết, kết quả cần đạt, phạm vi và quyết định |
| Thiết kế | Thể hiện cơ chế trải nghiệm, trạng thái ngoại lệ và phiên bản được chọn |
| Phát triển | Xác nhận tính khả thi, hành vi hệ thống, nguồn xác nhận và phụ thuộc triển khai |
| Phân tích dữ liệu | Làm rõ đơn vị đếm, định nghĩa chỉ số, chất lượng dữ liệu và phương pháp đánh giá |
| Kiểm thử | Xác minh tiêu chí nghiệm thu, đường lỗi và tính đúng đắn của dữ liệu quan trọng |
| Vận hành hoặc hỗ trợ | Xác nhận tác động thực tế, lý do sửa lịch và cách tiếp nhận vấn đề |

Một nhóm nhỏ có thể để một người kiêm nhiều vai trò. Các câu hỏi vẫn cần được trả lời; chỉ tên chức danh có thể khác.

### 6.3. Phân tích ảnh hưởng của một thay đổi

Giả sử nhóm quyết định bỏ bước chọn giờ và chỉ cho xem khoảng thời gian “sáng, chiều, tối”. Đây không chỉ là sửa giao diện D-01.

Cần kiểm tra lại:

1. **Giả thuyết:** khách không còn biết một khung giờ cụ thể, vậy cơ chế giảm bất định của H-01 còn giữ nguyên không?
2. **Yêu cầu:** R-01 phải đổi kết quả cần đạt; R-02 có thể chuyển từ xử lý hết chỗ sang xử lý yêu cầu chờ xác nhận.
3. **Tiêu chí nghiệm thu:** “có lịch xác nhận” không còn đồng nghĩa với gửi nguyện vọng về khoảng thời gian.
4. **Đo lường:** nếu hệ thống chỉ tạo một yêu cầu chờ xử lý, không được tiếp tục phát `booking_confirmed` ở bước đó.
5. **Vận hành:** ai sẽ ghép giờ cụ thể, cần bao lâu và có làm tăng công việc thủ công không?
6. **So sánh kết quả:** cần một phiên bản thử nghiệm mới hoặc quy tắc phân tích rõ ràng, không gộp âm thầm với dữ liệu của trải nghiệm cũ.

Những liên kết này giúp PM nhìn thấy phạm vi tác động trước khi phê duyệt thay đổi, thay vì phát hiện sau khi dashboard không còn giải thích được.

### 6.4. Giữ nhịp cập nhật vừa đủ

- Khi làm rõ backlog: xác nhận căn cứ, liên kết và câu hỏi còn mở.
- Khi duyệt thiết kế: kiểm tra trạng thái thiếu, ngoại lệ và hành vi cần đo.
- Trước phát hành: kiểm tra phụ thuộc dữ liệu, điều kiện thử nghiệm và trách nhiệm theo dõi.
- Sau thời điểm chốt dữ liệu: ghi kết quả, mức chắc chắn, quyết định và việc tiếp theo.
- Khi hủy một yêu cầu: cập nhật các phần phụ thuộc, giữ lại lý do để tránh mở lại cùng một tranh luận mà không có bằng chứng mới.

## 7. Sản phẩm mẫu: hồ sơ truy vết từ vấn đề đến quyết định

Đây là một **lần diễn tập độc lập với dữ liệu giả định**, nối toàn bộ đầu ra ở mục 2–6 thành hồ sơ có thể bàn giao. Không coi dữ liệu này là kết quả thật của H-01 hoặc gộp nó với dữ liệu bài thực hành.

**Đầu vào:** E-01 cho tỷ lệ tham chiếu 25%; E-02 gợi ý sự bất định về lịch; E-03 báo rủi ro hết chỗ. Trong diễn tập, giữ H-01 v1, D-01 v2 và D-02 v1; AT-01, AT-02, AT-03 cùng kiểm tra C-01, C-02 đều đạt. Giả định đã đối soát dữ liệu, mỗi mã khách chỉ có một lịch và mọi cửa sổ 24 giờ, 48 giờ đã trưởng thành. Riêng cho diễn tập, nhóm đặt giới hạn M-03 không quá 4% mỗi nhóm; đây không phải ngưỡng được suy ra từ bằng chứng ở mục 2 hay khuyến nghị áp dụng thật.

### 7.1. Đầu ra hoàn chỉnh: bản ghi quyết định DEC-01

| Trường hồ sơ | Giá trị đã điền |
|---|---|
| Vấn đề và giả thuyết | O-01 từ E-01, E-02; H-01 v1: xem lịch trước giúp tăng xác nhận ít nhất 5 điểm phần trăm |
| Phạm vi và thiết kế | R-01 → D-01 v2 → AT-01; R-02 → D-02 v1 → AT-02; R-03 → T-01 v1 → AT-03; C-01, C-02 giữ nguyên |
| Định nghĩa đo | M-01: mã khách có lịch xác nhận trong 24 giờ / mã khách phân nhóm; M-03 khử gửi lặp; M-04 theo lần gửi; M-05 theo lịch đủ 48 giờ |
| Kết quả chính | Đối chứng 250/1.000 = 25%; thử nghiệm 320/1.000 = 32%; chênh +7 điểm phần trăm, tương đối +28% |
| Kiểm tra bảo vệ | M-03: 6/300 = 2% và 12/400 = 3%, dưới giới hạn diễn tập; M-04: 0/300 và 0/400; M-05: 10/250 = 4% và 24/320 = 7,5%, tăng 3,5 điểm phần trăm, vượt mức +2 cho phép |
| Quyết định | Không mở rộng D-01 v2 + D-02 v1: quy tắc bảo vệ vận hành bị vi phạm; không tuyên bố H-01 thành công chỉ vì M-01 tăng |
| Việc tiếp theo và chủ sở hữu | Vận hành phân loại 24 lịch phải sửa; thiết kế và phát triển đối chiếu các ca đó với R-02, D-02, AT-02; phân tích kiểm tra lý do sửa và định nghĩa M-05; PM đưa vấn đề có bằng chứng trở lại backlog |
| Điều kiện đánh giá lại | Sửa nguyên nhân được xác minh; cập nhật các phiên bản bị ảnh hưởng và kế hoạch thử mới trước khi thu mẫu; không gộp âm thầm dữ liệu hai phiên bản |

Quyết định không mở rộng ở đây dựa trên điều kiện bảo vệ đã vi phạm. Bảng không cung cấp lượng mẫu mục tiêu hoặc khoảng bất định để kết luận về tác động nhân quả của H-01; chênh +7 điểm phần trăm vẫn chỉ là mô tả số liệu của diễn tập. Nếu các chỉ số bảo vệ đều đạt, hồ sơ vẫn phải qua điều kiện phân tích ở mục 5 trước khi cho phép mở rộng.

### 7.2. Vì sao gói bàn giao được thiết kế như vậy?

1. **Lưu mã và phiên bản thay cho sao chép:** người đọc lần được DEC-01 về đúng R-02, D-02 v1 và AT-02; sửa thiết kế sau này không làm mất dấu phương án tạo ra dữ liệu cũ.
2. **Giữ riêng giao hàng và tác động:** AT-02 đạt chỉ xác nhận các ca nghiệm thu đã định nghĩa. M-05 xấu vẫn có thể cho thấy tình huống vận hành chưa được bao phủ, nên cần điều tra chứ không sửa nhãn nghiệm thu để che kết quả.
3. **Định nghĩa cả mẫu số lẫn thời gian:** M-01 đếm mã khách, M-05 đếm lịch đủ theo dõi. Không dùng số lần bấm hoặc lịch chưa đủ 48 giờ để làm tỷ lệ đẹp hơn.
4. **Cho chỉ số bảo vệ quyền chặn mở rộng:** tránh đổi công việc xử lý thủ công lấy một tỷ lệ chuyển đổi cao hơn rồi gọi đó là giá trị ròng.

**Nhánh ngoại lệ cụ thể:** hai khách cùng chọn chỗ cuối. Với khách bị từ chối, hệ thống không phát `booking_confirmed`, phản hồi đúng trạng thái D-02 v1 và cho chọn lại, giữ thông tin theo giới hạn dữ liệu đã thống nhất. Gửi lại cùng mã lần gửi không tạo lịch mới; một lựa chọn mới có chủ ý phải được phân biệt. R-02 liên kết AT-02 để kiểm tra nhánh này; M-03 ghi nhận xung đột, còn M-04 phát hiện lỗi tạo trùng. Nếu đối soát cho thấy chính dữ liệu xác nhận bị thiếu, bổ sung trạng thái “chưa đủ dữ liệu để kết luận tác động” vào DEC-01 và vẫn giữ quyết định không mở rộng. Khôi phục hoặc đo lại theo cùng quy tắc cho hai nhóm, không tùy ý loại các ca bất lợi.

## Lỗi thường gặp và cách sửa

| Lỗi / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gắn chỉ số sau khi đã thấy kết quả: chọn biểu đồ đang tăng để tuyên bố thành công | Bỏ mục tiêu ban đầu; kết quả phụ thuận lợi dễ bị nhầm là bằng chứng kiểm chứng | Chốt M-01, M-03–M-05 và quy tắc đọc trước khi chạy; đánh dấu phát hiện mới là khám phá cần kiểm chứng tiếp |
| Dùng “tăng doanh thu” làm căn cứ cho mọi ticket | Không giải thích được vì sao cần R-01, khó đánh giá ưu tiên hoặc ảnh hưởng khi bỏ nó | Viết chuỗi O-01 → giảm bất định về giờ → hoàn tất đặt lịch → kết quả dài hạn; liên kết R-01 với H-01 và M-01 |
| Coi người dùng thích nguyên mẫu là H-01 đã đúng | Kiểm thử nguyên mẫu kiểm tra sự hiểu và thao tác, chưa đo tỷ lệ xác nhận ngoài thực tế | Ghi riêng kết quả khả dụng; nghiệm thu triển khai rồi kiểm chứng H-01 bằng dữ liệu hành vi với mẫu số và cửa sổ đã định nghĩa |
| Vừa đổi thứ tự luồng, rút biểu mẫu, sửa nội dung và thêm ưu đãi nhưng chỉ nhận công cho việc đổi thứ tự | Không tách được thành phần gây tác động | Muốn học riêng thì giữ các yếu tố khác như nhau; nếu cố ý thử cả gói, viết giả thuyết và ghi phiên bản cho cả gói |
| Để R-03 thành việc “có thời gian thì làm” vì không có khác biệt giao diện | Phát hành xong nhưng thiếu dữ liệu không thể thu lại, không đạt mục tiêu học hỏi | Đặt khả năng đo là phụ thuộc của thử nghiệm; yêu cầu AT-03 đối soát phân nhóm, giao dịch và sự kiện trước khi mở lưu lượng |
| Buộc C-01, C-02 hoặc chống trùng phải chứng minh tăng trưởng mới được giữ | Bịa căn cứ chuyển đổi hoặc loại bỏ ràng buộc chất lượng cần thiết | Ghi đúng căn cứ bảo vệ dữ liệu, khả năng tiếp cận và tính đúng đắn; kiểm thử chúng như điều kiện bắt buộc, không thử phương án cố ý vi phạm |

## Bài thực hành

Bốn bài dưới đây là bốn bộ dữ kiện độc lập, theo mức cơ bản → ngoại lệ → phân tích → tổng hợp. Các con số đều giả định; không dùng dữ liệu bài này để điền chỗ thiếu của bài khác.

### Bài 1. Hoàn thiện một hàng truy vết cơ bản

**Đầu vào:** sản phẩm mua vé nhận thấy khách không biết có phải trả phí đổi vé trước khi nhập thông tin. H-V1: “Hiển thị điều kiện đổi vé trước biểu mẫu giúp giảm bỏ dở vì khách bớt bất định về chi phí”. R-V1 yêu cầu xem được phí và điều kiện áp dụng trước khi tiếp tục. D-V1 v2 là thẻ tóm tắt điều kiện và liên kết xem chi tiết; phí lấy từ bảng giá đã được duyệt. Nhóm muốn đo tỷ lệ mã khách có vé được hệ thống xác nhận trong 30 phút từ lần phân nhóm đầu tiên.

**Đầu ra:** một hàng gồm giả thuyết, yêu cầu, thiết kế có phiên bản, hai tiêu chí nghiệm thu và chỉ số có tử số/mẫu số/cửa sổ. Giải thích một câu vì sao không dùng “số lượt mở điều kiện” thay kết quả chính. Không cần tự đặt mức tăng kỳ vọng khi chưa có căn cứ.

### Bài 2. Bổ sung nhánh hết chỗ và gửi lặp

**Đầu vào:** hai khách A và B cùng nhìn thấy một chỗ cuối của lớp học thử; A được hệ thống xác nhận trước. B đã nhập thông tin và gửi yêu cầu mã `submit-B1`; do mạng chập chờn, trình duyệt gửi lại đúng mã này. D-L1 v1 hiện chỉ có trạng thái gửi thành công. Chính sách của ca này cho phép giữ dữ liệu biểu mẫu trong phiên để B chọn giờ khác, nhưng cấm đưa thông tin liên hệ vào sự kiện phân tích.

**Đầu ra:** ba tiêu chí Given–When–Then cho B bị hết chỗ, gửi lặp và chọn một giờ mới; nêu thay đổi cần có ở thiết kế, liên kết kiểm thử, sự kiện dùng để tính xung đột và điều kiện không được tính là xác nhận thành công.

### Bài 3. Phát hiện phép đo lệch khỏi ý định sản phẩm

Nhóm triển khai một phương án của H-01 và có số liệu giả định sau khi tất cả mã khách đã đủ cửa sổ chuyển đổi 24 giờ:

| Số liệu | Đối chứng | Thử nghiệm |
|---|---:|---:|
| Mã khách hợp lệ được phân nhóm | 2.000 | 2.000 |
| Mã khách đã chọn giờ | 1.000 | 1.400 |
| Mã khách có ít nhất một lịch được hệ thống xác nhận | 500 | 600 |

Một thành viên đề nghị dùng tỷ lệ “xác nhận trên số khách đã chọn giờ” làm chỉ số chính vì đó là nhóm quan tâm thật sự. Đồng thời, thiết kế mới chỉ có liên kết tới màn hình chọn giờ, chưa có trạng thái khung giờ hết chỗ. Nhóm chưa gửi báo cáo chất lượng dữ liệu hoặc chỉ số bảo vệ.

Hãy trả lời:

1. M-01 của mỗi nhóm là bao nhiêu? Chênh lệch tuyệt đối và tương đối là bao nhiêu?
2. Tỷ lệ được thành viên kia đề nghị cho kết quả nào? Vì sao không được âm thầm thay M-01 bằng tỷ lệ đó?
3. Cần bổ sung liên kết hoặc kiểm tra nào trước khi gọi thử nghiệm là thành công?
4. Nếu sau đó phát hiện xác nhận của nhóm đối chứng bị thiếu sự kiện, nhóm nên làm gì với kết luận hiện tại?

**Đầu ra:** trả lời đủ bốn câu, ghi rõ đơn vị chênh lệch và phân biệt kết quả quan sát với kết luận triển khai.

### Bài 4. Thiết kế gói truy vết khi thay đổi ý nghĩa “hoàn tất”

**Đầu vào:** ứng dụng giao hàng đang kiểm chứng H-G1: “Cho chọn ngày nhận trước thanh toán giúp tăng tỷ lệ có đơn được hệ thống xác nhận trong 24 giờ từ phân nhóm”. R-G1 yêu cầu ngày nhận cụ thể; D-G1 v1 cho chọn ngày, D-G2 v1 thông báo ngày vừa hết chỗ. M-G1 dùng đơn xác nhận từ máy chủ. Giữa thời gian thử, nhóm đề xuất D-G1 v2 chỉ nhận nguyện vọng “đầu tuần/cuối tuần”, sau đó nhân viên gọi hẹn ngày. Sự kiện `order_confirmed` vẫn đang phát ngay lúc gửi nguyện vọng; chưa có thống nhất về thời hạn nhân viên xử lý. Chính sách yêu cầu báo rõ đây là yêu cầu chờ xác nhận, không phải đơn được xác nhận.

**Đầu ra:** lập bảng ít nhất năm hàng phân tích ảnh hưởng tới H-G1, R-G1, thiết kế/tiêu chí nghiệm thu, sự kiện/chỉ số và vận hành. Viết quyết định có đưa v2 vào cùng thử nghiệm hay không, cách tách phiên bản và điều kiện mở lại thu dữ liệu. Nêu ít nhất một chỉ số bảo vệ phù hợp, nhưng không tự đặt ngưỡng bằng số khi thiếu dữ kiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Giả thuyết | Yêu cầu | Thiết kế | Hai tiêu chí nghiệm thu | Chỉ số |
|---|---|---|---|---|
| H-V1: giảm bất định về phí giúp giảm bỏ dở | R-V1: xem phí và điều kiện trước biểu mẫu | D-V1 v2: thẻ tóm tắt và liên kết chi tiết | AT-V1: trước biểu mẫu, phí và điều kiện hiển thị khớp bảng giá duyệt; AT-V2: mở rồi đóng chi tiết vẫn quay lại đúng bước, chưa tạo vé | M-V1: số mã khách phân nhóm có ít nhất một vé được hệ thống xác nhận trong 30 phút / toàn bộ mã khách hợp lệ được phân nhóm, mỗi mã đếm một lần |

Mở điều kiện là hành vi trung gian, có thể tăng vì nội dung khó hiểu mà vé xác nhận không tăng; vì vậy chỉ dùng để chẩn đoán. H-V1 còn cần mức tác động và kế hoạch phân tích trước khi chạy thật.

### Bài 2

1. **Given** A đã được xác nhận chỗ cuối và B đang gửi `submit-B1`; **When** máy chủ kiểm tra chỗ; **Then** từ chối xác nhận cho B, hiện trạng thái hết chỗ, cho chọn giờ khác và giữ dữ liệu trong phiên theo chính sách. Lý do: dữ liệu lịch lúc xem không bảo đảm chỗ còn lúc gửi.
2. **Given** kết quả hết chỗ của `submit-B1` đã được lưu; **When** cùng mã bị gửi lại; **Then** trả kết quả nhất quán, không tạo lịch, không đếm thêm một lần gửi độc lập cho chỉ số xung đột. Khử trùng lặp bảo vệ cả tính đúng đắn lẫn mẫu số.
3. **Given** B đã chọn một giờ mới; **When** gửi với mã lần gửi mới và máy chủ xác nhận chỗ; **Then** tạo đúng một lịch, hiển thị trạng thái xác nhận và phát sự kiện xác nhận từ nguồn máy chủ. Lựa chọn mới có chủ ý khác việc thử lại một yêu cầu cũ.

Cần D-L1 v2 có hết chỗ, thử lại và chọn lại; liên kết ba ca AT-L1–AT-L3 với yêu cầu xử lý cạnh tranh. Sự kiện xung đột mang mã lần gửi đã khử trùng lặp để tính số lần bị hết chỗ / tổng lần gửi hợp lệ. Nút bấm, thông báo gửi xong hay yêu cầu bị từ chối đều không phải xác nhận; sự kiện không chứa dữ liệu liên hệ.

### Bài 3

**Câu 1:** Đối chứng đạt 500/2.000 = 25%; thử nghiệm đạt 600/2.000 = 30%. Chênh lệch là +5 điểm phần trăm, tương đương +20% so với đối chứng. Đây mới là mô tả số liệu quan sát, chưa đủ để tự kết luận đã đạt mọi điều kiện ra quyết định.

**Câu 2:** Nếu lấy người đã chọn giờ làm mẫu số, đối chứng là 500/1.000 = 50%; thử nghiệm xấp xỉ 600/1.400 = 42,9%. Tỷ lệ này có thể giúp chẩn đoán đoạn từ chọn giờ đến xác nhận, nhưng việc chọn giờ đã chịu tác động của phương án. Thay mẫu số sau khi nhìn kết quả làm đổi câu hỏi và có thể khiến nhóm diễn giải sai hiệu quả tổng thể. Một phương án thu hút thêm người chọn giờ có thể làm tỷ lệ ở đoạn sau giảm dù số người hoàn tất trên toàn bộ mẫu tăng.

**Câu 3:** Cần liên kết R-02 với thiết kế và kiểm thử tình huống hết chỗ; kiểm tra R-03 và chất lượng dữ liệu; đọc M-03, M-04, M-05 khi đủ thời gian; kiểm tra lượng mẫu, độ bất định và quy tắc phân tích đã chốt trước. Cũng cần xác nhận thiết kế thực tế đúng phiên bản được đưa vào thử nghiệm. Không có một trong các phần này không tự động làm giả thuyết sai, nhưng có thể khiến nhóm chưa đủ cơ sở để tuyên bố thành công hoặc mở rộng.

**Câu 4:** Tạm ngừng kết luận về tác động. Đối soát với dữ liệu đặt lịch, xác định phạm vi thiếu và xem có thể khôi phục dữ liệu theo cùng quy tắc ở hai nhóm hay không. Nếu không thể tạo lại phép đo đáng tin, ghi nhận lần thử chưa kết luận được và chuẩn bị đo lại. Không loại tùy tiện những ngày hoặc khách làm kết quả trở nên kém thuận lợi.

### Bài 4

| Phần bị ảnh hưởng | Điều chỉnh cần có và lý do |
|---|---|
| H-G1 | Tách giả thuyết mới cho cơ chế gửi nguyện vọng rồi chờ gọi; không coi nguyện vọng là chọn ngày nhận cụ thể |
| R-G1 | Viết yêu cầu mới hoặc phiên bản mới về yêu cầu chờ xác nhận, nguồn xác nhận và thông tin cần cho nhân viên; nếu còn giữ mục tiêu ban đầu, đơn xác nhận phải có ngày cụ thể |
| D-G1, D-G2 và nghiệm thu | Ghi v2 riêng, thêm trạng thái chờ, hết khả năng nhận và được xác nhận; kiểm tra khách không bị thông báo nhầm là đã có đơn |
| Sự kiện và M-G1 | Phát sự kiện mới cho gửi nguyện vọng; chỉ phát `order_confirmed` khi có xác nhận đúng nghĩa. Giữ M-G1 theo định nghĩa cũ nếu tiếp tục so sánh; cần đổi định nghĩa thì đổi mã/phiên bản, không gộp dữ liệu khác nghĩa |
| Vận hành và bảo vệ | Chốt ai gọi, thời hạn xử lý, cách ghi lý do và giới hạn tải. Có thể theo dõi tỷ lệ nguyện vọng chưa được xử lý trong thời hạn đã thỏa thuận; chưa chốt thời hạn thì chưa đủ điều kiện dùng chỉ số này |
| Phân tích và quyết định | Không đưa v2 vào cùng phiên bản thử đang chạy; xác định dữ liệu v2 đã phát nhầm và kiểm tra có khôi phục được không; thiếu dấu phiên bản đáng tin thì chưa kết luận tác động |

Chỉ mở lại sau khi thống nhất cơ chế, nguồn xác nhận và vận hành; có mã phiên bản mới, hợp đồng sự kiện cùng kiểm tra đối soát đạt, và kế hoạch phân tích được chốt trước. Việc tách phiên bản bảo toàn ý nghĩa phép đo, không phải cách loại kết quả bất lợi.

</details>

## Câu hỏi tự kiểm tra

1. Quan hệ giữa giả thuyết và yêu cầu có bắt buộc một đối một không? Vì sao?
2. Vì sao đạt toàn bộ tiêu chí nghiệm thu vẫn chưa chứng minh giả thuyết sản phẩm đúng?
3. Khi tỷ lệ hoàn tất tăng từ 20% lên 24%, chênh lệch điểm phần trăm và tăng tương đối khác nhau thế nào?
4. Điều gì xảy ra với phép đo tác động tổng thể nếu loại người gặp lỗi tải sau khi được phân nhóm?
5. Vì sao liên kết tới tên màn hình mà không có phiên bản và trạng thái ngoại lệ chưa đủ để truy vết?
6. Nếu đã ngừng phân nhóm khách mới, khi nào mới có thể chốt cả chỉ số chuyển đổi 24 giờ và chỉ số vận hành 48 giờ sau xác nhận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Một giả thuyết có thể cần nhiều yêu cầu; một yêu cầu có thể phục vụ nhiều giả thuyết hoặc có căn cứ chất lượng riêng. Ép một đối một dễ làm nhóm bịa giả thuyết tăng trưởng cho bảo mật hoặc chống trùng.
2. **Hai loại kiểm tra có đối tượng khác nhau.** Nghiệm thu kiểm tra hành vi đã đặc tả; giả thuyết dự đoán thay đổi ngoài thực tế. Sản phẩm có thể làm đúng thiết kế nhưng cơ chế dự đoán sai hoặc tác động quá nhỏ.
3. **+4 điểm phần trăm và +20% tương đối.** Lấy 24% − 20% cho chênh lệch tuyệt đối; lấy 4% / 20% cho tăng tương đối. Ghi sai đơn vị làm mức tác động trông lớn hoặc nhỏ hơn thực tế.
4. **Mẫu số có thể bị chọn lọc bởi chính phương án.** Lỗi tải là một phần của trải nghiệm sau phân nhóm; loại nhóm này có thể che tác hại và làm hai nhóm mất cơ sở so sánh ban đầu. Vẫn giữ họ trong phân tích chính, dùng dữ liệu lỗi để chẩn đoán.
5. **Không xác định được trải nghiệm đã được xây và kiểm tra.** Phiên bản mới có thể thay đổi cơ chế, còn trạng thái hết chỗ có thể chưa được thiết kế. Cần mã phiên bản và điểm liên kết cụ thể để phân tích ảnh hưởng của thay đổi.
6. **Phải chờ các kết quả trưởng thành và dữ liệu đến đủ.** Nếu mốc phân nhóm cuối là t0, khách cuối có thể xác nhận gần t0 + 24 giờ, rồi cần thêm 48 giờ theo dõi vận hành. Vì vậy có thể phải tới t0 + 72 giờ, cộng độ trễ thu thập theo quy tắc đã chốt; dừng tuyển mẫu không đồng nghĩa có thể đọc ngay mọi chỉ số.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu quan trọng truy ngược được tới vấn đề/bằng chứng, giả thuyết hoặc căn cứ chất lượng cụ thể.
- [ ] Giả thuyết ghi đối tượng, thay đổi, cơ chế dự kiến và kết quả có thể bị dữ liệu bác bỏ.
- [ ] Bảng truy vết có mã yêu cầu, phiên bản thiết kế, tiêu chí nghiệm thu và chỉ số liên quan, không chỉ liên kết tới thư mục chung.
- [ ] Tiêu chí nghiệm thu mô tả hành vi kiểm tra được và không lấy mức tăng chuyển đổi làm điều kiện hoàn thành ticket.
- [ ] Thiết kế bao phủ tải lỗi, hết lịch, xung đột khi gửi, gửi lại và đường chọn lại mà không xác nhận nhầm.
- [ ] Mỗi chỉ số có tử số, mẫu số, đơn vị đếm, khử trùng lặp và cửa sổ thời gian; không đổi mẫu số sau khi xem kết quả.
- [ ] Phân nhóm ổn định và quy tắc đủ điều kiện được chốt trước; lỗi sau phân nhóm không âm thầm bị loại khỏi phân tích chính.
- [ ] Sự kiện xác nhận từ nguồn đáng tin được đối soát với giao dịch; thử gửi lặp không làm tăng số lịch thành công.
- [ ] Sự kiện chỉ chứa dữ liệu cần thiết, không kèm thông tin liên hệ/nội dung tư vấn; quyền truy cập và thời gian lưu được rà soát.
- [ ] Chỉ số bảo vệ có ngưỡng hoặc điều kiện dừng được phê duyệt trước; ngưỡng còn thiếu được ghi là chặn mở thử nghiệm, không bỏ qua.
- [ ] Lượng mẫu, thời lượng, độ bất định, quy tắc xem kết quả và mốc chốt đã tính đủ các cửa sổ chuyển đổi/vận hành cùng độ trễ dữ liệu.
- [ ] Kết quả và quyết định ghi đúng phiên bản, người phụ trách cùng việc tiếp theo; thay đổi ý nghĩa “xác nhận” được đánh giá lại, không gộp dữ liệu khác nghĩa.

## Kết luận

Một chuỗi liên kết tốt giúp bất kỳ thành viên nào trả lời được ba câu hỏi: “Vì sao cần yêu cầu này?”, “Thiết kế nào thực hiện nó?” và “Dựa vào đâu biết thay đổi có ích?”.

Hãy bắt đầu bằng một lát cắt nhỏ: một vấn đề, một giả thuyết, vài yêu cầu cốt lõi và một kế hoạch đo có định nghĩa rõ. Giữ liên kết đủ sống để phục vụ quyết định, tách nghiệm thu triển khai khỏi kiểm chứng tác động, rồi dùng kết quả để điều chỉnh backlog và hướng phát triển sản phẩm.

## Tài liệu tham khảo

1. [IIBA — The Business Analysis Standard, 4.4 Understanding Requirements and Designs](https://www.iiba.org/knowledgehub/the-business-analysis-standard/4-implementing-business-analysis/4-4-understanding-requirements-and-designs/)
   Tra mục 4.4.3 về truy vết yêu cầu, thiết kế về nhu cầu gốc và tới thành phần giải pháp; dùng để rà tính đầy đủ của liên kết và phân tích ảnh hưởng khi thay đổi.
2. [GOV.UK Service Manual — How to set performance metrics for your service](https://www.gov.uk/service-manual/measuring-success/how-to-set-performance-metrics-for-your-service)
   Tra cách nối mục đích dịch vụ, lợi ích, giả thuyết, phép đo và nguồn dữ liệu; dùng khi xây kế hoạch đo cùng lúc với yêu cầu.
3. [Microsoft Research — Patterns of Trustworthy Experimentation: Pre-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/)
   Tra cách phát biểu giả thuyết, lựa chọn chỉ số thành công/bảo vệ/chất lượng dữ liệu và đơn vị phân nhóm; dùng để rà điều kiện kiểm chứng trước khi chạy.
