# Phân biệt số tồn nhìn thấy với số tồn được kiểm tra lúc nhận đơn

> **Trọng tâm bài học:** Phân biệt ảnh chụp khả dụng dùng để thông tin với quyền hàng và bằng chứng được dùng tại cửa chấp nhận đơn. **Nguyên tắc cốt lõi:** Một lần đọc đúng không giữ hàng; phải kiểm đúng phạm vi, bảo vệ nguồn tại nơi có thẩm quyền và tra quyết định gốc trước khi coi bản gửi lại là lần mua mới.

## Mục tiêu học tập

- Phân loại số nhìn thấy, kết quả kiểm tra, quyền giữ và cam kết nhận đơn theo mức bảo đảm thực tế.
- Tính khả dụng từ các nhóm không chồng lấn và giải thích chênh lệch do phạm vi hoặc thời điểm quan sát.
- Thiết kế cửa quyết định phân biệt người có quyền giữ với người đang xin nguồn mới, kể cả khi khả dụng hiển thị bằng 0.
- Đặc tả kết quả cho cạnh tranh hàng cuối, giỏ thiếu một phần, mất phản hồi và khoản thu đến muộn.
- Viết tiêu chí nghiệm thu đối chiếu riêng đơn, quyền hàng, ưu đãi và tiền thay vì chỉ kiểm nhãn trên giao diện.

## 1. Một con số trên màn hình trả lời câu hỏi nào?

Hai người cùng nhìn thấy “còn 1 sản phẩm” không có nghĩa mỗi người đang sở hữu một quyền mua. Con số hiển thị có thể đúng với nguồn và thời điểm đã lấy dữ liệu, nhưng một người khác đã giữ chiếc cuối trước khi yêu cầu đặt hàng của người đang xem được quyết định. Vấn đề phân tích không chỉ là dữ liệu cập nhật chậm bao nhiêu giây, mà là **con số đó có ý nghĩa gì và tại hành động nào quyền hàng mới được xác lập**.

Bài học xét hàng vật lý có giới hạn và các yêu cầu mua có thể diễn ra đồng thời. Các mã, số tiền, mốc và chính sách trong ví dụ đều là dữ kiện giả định để phân tích, không phải cách vận hành bắt buộc của mọi nền tảng. Với bán trước, nhận chờ, giao từ nhà cung cấp hoặc tồn được phép âm, phải bổ sung chính sách tương ứng; không dùng mô hình hàng sẵn rồi gọi mọi đơn vượt tồn là sai.

Cần phân biệt ít nhất năm thông tin:

| Thông tin | Câu hỏi được trả lời | Điều chưa được bảo đảm |
| :--- | :--- | :--- |
| Tồn nhìn thấy | Nguồn hiển thị đang cho biết khả năng bán của phạm vi nào tại một mốc dữ liệu? | Chưa có quyền riêng cho người đang xem |
| Kết quả kiểm tra giỏ | Giỏ và phương án mua có vẻ khả thi theo lần kiểm tra này không? | Người khác vẫn có thể chiếm nguồn trước cửa quyết định |
| Kết quả cấp quyền giữ | Một phần nguồn đã được bảo vệ cho lần xác nhận nào, bao nhiêu và tới khi nào? | Chưa nhất thiết là đơn đã được cửa hàng chấp nhận |
| Kết quả nhận đơn | Cửa hàng đã chấp nhận phiên bản mua nào theo điều kiện hàng, giá và tiền nào? | Chưa chứng minh hàng đã xuất hoặc tiền đã thu thành công |
| Trạng thái hiện tại | Cam kết đã nhận đang được thực hiện, hủy hay xử lý ngoại lệ ra sao? | Không thay thế kết quả gốc hoặc xóa lịch sử quyền hàng |

Một giao diện tốt có thể không công khai số tồn chính xác mà chỉ nói “còn hàng”. Ngược lại, giao diện có số chính xác đến từng chiếc vẫn không tạo ra quyền giữ nếu nghiệp vụ chưa cấp quyền đó. Vì vậy, BA phải mô tả **ý nghĩa cam kết**, không lấy độ chi tiết của nhãn làm mức bảo đảm.

Bài này tập trung vào khoảng cách giữa thông tin quan sát được và căn cứ quyết định nhận đơn. Không cần thiết kế lại toàn bộ quản trị kho; chỉ cần nắm đủ số lượng, nguồn, quyền giữ và điều kiện cam kết để đặt đúng câu hỏi và viết tiêu chí nghiệm thu.

## 2. Cùng một mã hàng vẫn có thể là những số tồn khác nhau

### 2.1. Chốt phạm vi trước khi so hai con số

Trước khi kết luận màn hình sai, phải kiểm tra hai số có cùng ý nghĩa hay không:

- Cùng mã biến thể và đơn vị bán: áo xanh cỡ M không dùng tồn của áo xanh mọi cỡ; một hộp không bằng một chiếc.
- Cùng kho hoặc bể nguồn thực: tên kho ảo khác nhau có thể cùng dùng một nguồn vật lý.
- Cùng chất lượng và điều kiện xuất: hàng cách ly không phải hàng có thể giao cho khách này.
- Cùng kênh, người bán và vùng phục vụ: tồn ở nơi không giao tới địa chỉ khách không tự trở thành nguồn cho đơn.
- Cùng phương án giao: đủ tổng ở hai kho chưa đủ cho yêu cầu bắt buộc giao nguyên dòng từ một kho.
- Cùng loại quyền: tồn đã trừ giữ chung khác tồn vật lý chưa trừ giữ.
- Cùng thời điểm, phiên dữ liệu và chính sách dự phòng: một số của cuối ngày không so trực tiếp với số sau đợt kiểm kê mới.

Ví dụ, trang danh mục hiển thị 7 chiếc toàn mạng. Checkout chỉ thấy 2 chiếc phù hợp địa chỉ nhận và thời hạn giao. Đây có thể là hai phép tổng hợp đúng cho hai câu hỏi khác nhau, không phải cứ 7 khác 2 là lỗi đồng bộ. Nếu trang danh mục đã nói rõ “7 chiếc có thể giao ngày mai tới địa chỉ của bạn” mà checkout không tìm được phương án phù hợp, đó lại là sai lệch lời hứa cần phân tích.

### 2.2. Một công thức minh họa có các nhóm không chồng lấn

Trong mô hình hàng sẵn dùng cho bài, với cùng mã–kho–đơn vị tại một thời điểm:

```text
P = số đang có vật lý tại kho
B = phần trong P không được bán do chất lượng hoặc trạng thái
H = quyền giữ đang có hiệu lực trên phần hàng đủ điều kiện
S = phần bảo vệ chính sách chưa nằm trong B hoặc H

A = max(0, P - B - H - S)
```

`A` là khả dụng cho các yêu cầu mới theo phạm vi và chính sách đó. Vẫn phải giữ số dư thô `P - B - H - S` và cờ sai lệch: đưa khả dụng hiển thị về 0 không được che tình trạng quyền đã cấp vượt nguồn, cũng không chứng minh mọi cam kết cũ vẫn được bảo đảm. Công thức chỉ đúng khi `B`, `H`, `S` đã được định nghĩa để không trừ cùng một chiếc hai lần. Nếu nguồn trả về đã là khả dụng sau giữ, không trừ `H` thêm lần nữa. Nếu mức bảo vệ được mô hình là ngưỡng trong một chính sách khác, phải dùng công thức của mô hình đó.

| Phạm vi | P | B | H | S | A cho yêu cầu mới |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Áo M tại kho A | 8 | 1 | 2 | 1 | 4 |
| Bình 500 ml tại kho A | 3 | 1 | 1 | 0 | 1 |

Một người đã giữ 1 bình không được nhìn `A = 0` rồi bị từ chối chỉ vì quyền của chính họ đã làm giảm khả dụng. Đối với người đó, câu hỏi là **quyền hiện có có còn hiệu lực và đủ cho phiên mua hay không**. Đối với người khác, câu hỏi là còn nguồn chưa bị bảo vệ cho ai hay không. Hai câu hỏi cần dữ kiện khác nhau.

### 2.3. Số hiển thị không phải một sổ giữ hàng riêng

Nếu 1.000 người mở trang có `A = 1`, việc hiển thị không làm `H` tăng 1.000. Chỉ hành động cấp quyền có hiệu lực mới tác động sổ giữ. Tương tự, xóa một dòng khỏi trình duyệt chưa chắc đã giải phóng quyền nếu quy trình còn cần một quyết định hợp lệ và kết quả xác nhận tại nguồn.

Phân tích phải chỉ ra nguồn quản lý quyền, không dùng bộ nhớ màn hình, bộ đếm giao diện hoặc bảng báo cáo để thay cho bằng chứng cấp/nhả. Điều này vẫn đúng khi dữ liệu hiển thị được cập nhật rất nhanh.

## 3. Tách thời điểm quan sát, kiểm tra và chốt quyền

### 3.1. Một lần lấy số mới vẫn để lại khoảng cạnh tranh

Giả sử tồn khả dụng tại nguồn là 1:

```text
Mốc a: An đọc được 1.
Mốc b: Bình cũng đọc được 1.
Mốc c: An được cấp quyền cho chiếc đó.
Mốc d: Bình gửi yêu cầu nhận đơn dựa trên số đã đọc.
```

Cả hai lần đọc ở a và b đều có thể chính xác. Lỗi chỉ xuất hiện nếu hệ thống coi lần đọc riêng rẽ là đủ để cấp cho cả hai. Thêm một nút “kiểm tra lại” ngay trước đặt hàng làm giảm xác suất gặp tình huống, nhưng không tự loại bỏ khoảng giữa **đọc điều kiện** và **quyết định tiêu thụ nguồn**.

Hợp đồng nghiệp vụ cần một cửa có thẩm quyền tại đó việc kiểm tra và bảo vệ lượng hàng cho quyết định được coi là một kết quả nhất quán. Không bắt BA chọn công nghệ khóa hay cơ sở dữ liệu; BA phải phát biểu được bất biến: **các quyền hợp lệ đồng thời không vượt nguồn được phép phân bổ**.

### 3.2. Những mốc cần ghi riêng

| Mốc | Ý nghĩa | Ví dụ sử dụng |
| :--- | :--- | :--- |
| Thời điểm dữ liệu nguồn có hiệu lực | Số tồn phản ánh tình hình đến đâu | Giải thích vì sao ảnh chụp không còn mới |
| Thời điểm lấy dữ liệu | Ứng dụng nhận ảnh chụp khi nào | Đo độ trễ giữa nguồn và màn hình |
| Thời điểm hiển thị | Người dùng thấy nhãn khi nào | Chẩn đoán màn hình mở lâu không cập nhật |
| Thời điểm yêu cầu tới cửa quyết định | Nguồn có thẩm quyền nhận yêu cầu lúc nào | Đối chiếu với chính sách phân xử |
| Thời điểm quyết định có hiệu lực | Quyền hàng hoặc kết quả nhận đơn được chốt khi nào | Xác định người có quyền, phiên bản và hạn |
| Thời điểm phản hồi được nhận | Khách hoặc dịch vụ gọi biết kết quả khi nào | Phục hồi khi phản hồi bị mất hoặc đến muộn |

Không dùng thời điểm bấm trên thiết bị khách làm thứ tự thắng mặc định. Thiết bị có thể sai giờ, mạng có thể chậm và dữ liệu có thể gửi lại. Nếu chính sách ưu tiên dựa trên thứ tự tiếp nhận, phải chỉ rõ tiếp nhận ở đâu và bằng chứng nào có thẩm quyền.

### 3.3. Phiên bản không phải giấy bảo đảm vô thời hạn

Một ảnh chụp có phiên bản giúp biết khách đã dựa trên dữ kiện nào. Nó không bắt nguồn bán phải cấp hàng nếu quyền cuối đã thuộc người khác. Ngược lại, nếu đã có quyền giữ hợp lệ bảo vệ đúng phần mua, một bản hiển thị cũ không nên làm mất quyền đó chỉ vì thời gian quan sát đã lâu.

Cần phân biệt:

- Phiên bản ảnh chụp để truy vết điều đã hiển thị.
- Phiên bản giỏ/bản xác nhận để biết khách đồng ý mua gì.
- Phiên bản quyền giữ để kiểm tra hạn, lượng và việc đã chuyển sang đơn hay chưa.
- Phiên bản chính sách để biết dự phòng, nguồn đủ điều kiện và cách phân xử nào áp dụng.

## 4. Chọn mô hình nhận đơn trước khi quy định “kiểm tra lúc đặt”

Câu “kiểm tra lại tồn lúc đặt hàng” còn thiếu vì các cửa hàng có thể chấp nhận ở những mốc khác nhau. Không nên dùng cùng một nhãn cho ba mô hình sau.

| Mô hình | Căn cứ hàng tại cửa nhận đơn | Điều cần nói rõ với khách |
| :--- | :--- | :--- |
| Giữ trước, nhận đơn sau | Quyền tạm còn hiệu lực, đúng dòng/số lượng, được chuyển thành quyền theo cam kết | Đang giữ tới khi nào; điều kiện giá và tiền còn phải đạt |
| Kiểm tra và cấp khi nhận đơn | Nguồn chưa có chủ được phân xử và bảo vệ cho đúng phiên mua ở cửa chấp nhận | Trước phản hồi nhận đơn, số hiển thị chỉ là thông tin |
| Nhận yêu cầu, xác nhận cung ứng sau | Chính sách cho phép ghi nhận yêu cầu chưa được bảo đảm hàng | Mã yêu cầu không đồng nghĩa đơn đã được nhận để giao |

Trong bài, khi dùng từ **đã nhận đơn**, ta giả định cửa hàng đã chấp nhận cam kết hàng sẵn hoặc quyền nguồn tương lai được công bố rõ. Một phiếu “đã tiếp nhận yêu cầu” không được tự đổi thành “đã xác nhận có hàng” chỉ vì có mã.

### 4.1. Mô hình giữ trước phải kiểm tra quyền, không giữ thêm

Khách đã giữ 2 áo và 1 bình ở checkout. Khi chấp nhận đơn, cần kiểm tra:

1. Quyền thuộc đúng lần xác nhận mua và đúng chủ thể được phép.
2. Các phần quyền còn hiệu lực tại cửa quyết định theo đồng hồ có thẩm quyền.
3. Lượng, nguồn và điều kiện đủ phù hợp với bản mua khách xác nhận.
4. Quyền chưa bị nhả, dùng, chuyển sang một cam kết khác hoặc thay thế.
5. Các điều kiện tiền và ưu đãi được yêu cầu ở cửa chấp nhận đã đạt.

Khi chuyển quyền tạm thành quyền theo đơn, không tăng tổng `H` thêm một lần cho cùng lượng. Số khả dụng cho người mới vẫn phản ánh chỉ một quyền bảo vệ.

### 4.2. Mô hình nhận yêu cầu trước không được che rủi ro thiếu hàng

Nếu doanh nghiệp cho phép ghi nhận yêu cầu rồi kiểm tra sau, BA phải tách kết quả:

- Đã tiếp nhận và đang xác minh nguồn.
- Đã chấp nhận toàn bộ hoặc một phương án khách đã đồng ý.
- Đề xuất thay đổi vì thiếu nguồn.
- Từ chối và xử lý các quyền/tiền đã phát sinh theo chính sách.

Không thể vừa hứa chắc “đặt thành công, đảm bảo hàng” vừa giải thích mọi thiếu hàng bằng câu nhỏ “chúng tôi sẽ kiểm tra lại sau”. Phạm vi cam kết cần nhất quán ở màn hình, thư xác nhận, API và thao tác vận hành.

## 5. Từ số nhìn thấy đến quyết định có thể kiểm chứng

Một luồng phân tích tham chiếu cho hàng sẵn:

```mermaid
flowchart TD
    A["Xem ảnh chụp tồn và lập giỏ"] --> B["Chốt bản xác nhận và phương án giao"]
    B --> C{"Cùng lần xác nhận đã có kết quả?"}
    C -- "Có" --> D["Trả quyết định gốc và hiện tại tách biệt"]
    C -- "Chưa" --> E{"Đã có quyền giữ đúng phạm vi?"}
    E -- "Có" --> F["Kiểm lượng, phiên bản và hạn quyền"]
    E -- "Không" --> G["Kiểm và cấp nguồn tại cửa có thẩm quyền"]
    F --> H{"Nguồn hoặc quyền được bảo vệ đủ?"}
    G --> H
    H -- "Chưa rõ" --> I["Theo dõi và đối chiếu theo danh tính cũ"]
    H -- "Không đủ" --> J["Từ chối hoặc đề xuất phương án mới"]
    H -- "Đủ" --> K["Đối chiếu giá, ưu đãi và điều kiện tiền"]
    K --> L{"Đạt cửa chấp nhận của bản mua?"}
    L -- "Có" --> M["Chuyển đúng quyền sang một đơn"]
    L -- "Không" --> N["Xử lý quyền tạm và nghĩa vụ tiền theo chính sách"]
    M --> O["Lưu bằng chứng và trả kết quả"]
    J --> O
    N --> O
```

### 5.1. Cần kiểm tra những gì ở nguồn có thẩm quyền?

Không chỉ kiểm `số lượng yêu cầu <= số hiển thị`. Ít nhất phải xét:

- Mã hàng, đơn vị và lượng của bản mua khách đã xác nhận.
- Tập nguồn đủ điều kiện và khả năng thực hiện phương án giao.
- Quyền hiện có của chính lần mua, nếu dùng mô hình giữ trước.
- Nguồn chưa được bảo vệ cho người khác, nếu cần cấp quyền mới.
- Dự phòng và hạn mức kênh theo phiên chính sách áp dụng.
- Hạn, phiên bản và trạng thái quyền tại lúc chốt.
- Ràng buộc nhóm như combo đủ cấu phần, quà tặng hoặc một bộ không được tách.
- Kết quả của cùng lần xác nhận đã tồn tại hay chưa để không cấp lại.

Thông tin nguồn không có hoặc kết quả cấp chưa rõ phải có nhánh riêng. Không diễn giải “không đọc được” thành “còn hàng” hay “chưa tạo quyền nên cứ thử bằng mã khác”.

### 5.2. Kiểm tra nhiều dòng không mặc nhiên là một quyết định toàn giỏ

Một giỏ có hai áo và một bình. Hệ thống giữ được áo nhưng không giữ được bình cuối. Tới đây, chưa có đủ điều kiện để nói giỏ đầy đủ đã được nhận.

Cần chọn chính sách rõ:

- **Mua đủ hoặc không mua:** không nhận cam kết thiếu bình; xử lý phần áo đã giữ theo đúng quyết định dừng.
- **Cho phép mua một phần:** tính lại phương án, giá, ưu đãi và phí nếu cần; khách xác nhận phương án mới trước khi nhận.
- **Cho nhận chờ phần thiếu:** chỉ áp dụng khi có chính sách và sự đồng ý phù hợp; giữ riêng quyền hàng sẵn và nghĩa vụ chờ.

Không tự bỏ bình khỏi đơn rồi thu cùng tổng cũ. Cũng không giữ áo vô hạn trong lúc người dùng chưa biết phải chọn lại.

### 5.3. Đã nhận đơn mà nguồn sau đó sai là ngoại lệ cam kết

Kiểm tra có thẩm quyền không làm kho thực tế không bao giờ thất thoát. Sau khi nhận, có thể phát hiện hàng hỏng, đếm sai hoặc mất hàng. Khi đó, đây là xử lý ngoại lệ của một cam kết đã tồn tại, không phải lý do âm thầm sửa kết quả nhận đơn thành “khách chưa đặt được”.

Phải giữ lịch sử nhận, phần thiếu, phương án thay thế, quyết định của khách và nghĩa vụ hoàn. Đo chất lượng dữ liệu nguồn và giải quyết thiếu hàng khác với phân xử hai yêu cầu cùng tranh nguồn hợp lệ.

## 6. Giữ nhất quán giữa giỏ, ưu đãi, tiền và bản gửi lại

### 6.1. Tồn mới có thể làm thay đổi phương án trước khi nhận

Giỏ ban đầu có thể đủ ngưỡng mã giảm giá, nhưng phần còn hàng không còn đủ. Khi đó, không chỉ sửa lượng tồn:

- Tính lại tổng theo phần được đề xuất mua.
- Nêu rõ mã nào mất quyền, quà nào không còn và phí giao có thay đổi không.
- Ghi phiên bản phương án mới và lấy sự xác nhận cần thiết.
- Chỉ nhận đúng phiên bản khách đã đồng ý, với quyền hàng tương ứng còn hiệu lực.

Sau khi đơn đã được nhận, không lấy lần đọc tồn mới để tự định giá lại hoặc phân bổ lại giảm giá gốc. Hủy/trả phải theo phiên bản cam kết và chính sách áp dụng cho đơn.

### 6.2. Số tiền thành công không chứng minh đã có hàng

Trả tiền và cấp quyền hàng có thể trả kết quả ở hai thời điểm khác nhau. Nếu tiền đến sau lúc giữ hết hạn và chiếc cuối đã thuộc người khác, không được tước quyền người đó để làm cho màn hình của người trả tiền trông thành công.

Tùy chính sách đã công bố, có thể:

1. Thử một phương án mới với quyền nguồn mới và sự đồng ý phù hợp.
2. Đề xuất nhận chờ hoặc thay sản phẩm, không coi là đã được chấp nhận sẵn.
3. Dừng lần mua, xử lý hủy quyền thu chưa dùng hoặc hoàn tiền đã thu.

“Đã mở trang thanh toán”, “đã được ủy quyền” và “đã thu thành công” cũng không phải một trạng thái. Nhánh hoàn chỉ có nghĩa khi thực sự có khoản thu cần hoàn.

### 6.3. Bản gửi lại phải tra quyết định cũ trước khi xét mua mới

Nếu lần xác nhận `K1` đã được nhận thành `O1`, phản hồi đầu mất, gửi lại `K1` với cùng dữ kiện phải trả lại quan hệ tới `O1`. Không được đọc tồn hiện tại bằng 0 rồi trả “hết hàng, đặt thất bại”, vì chính `O1` có thể đã giữ chiếc cuối.

Nếu `K1` đã bị từ chối cuối cùng do thiếu nguồn, cùng bản gửi lại không tự thành một lần mua mới khi nguồn về sau tăng. Nó trả kết quả gốc và có thể kèm thông tin hiện tại tách biệt. Muốn mua lại theo điều kiện mới phải nhận diện một lần xác nhận mới và qua kiểm tra hiện hành.

| Tình huống | Cách hiểu đúng | Tác động hàng không được tạo thêm |
| :--- | :--- | :--- |
| Cùng khóa, cùng bản mua, đã nhận | Phát lại kết quả nhận gốc | Không thêm quyền giữ hoặc đơn |
| Cùng khóa, cùng bản mua, đang xử lý | Trả kết quả theo dõi phù hợp | Không cấp lại vì khách sốt ruột |
| Cùng khóa, bản mua khác | Xung đột dữ kiện | Không thay lượng trong quyền gốc |
| Cùng khóa, đã từ chối cuối | Phát lại kết quả từ chối gốc | Không tự nhận khi thấy tồn mới |
| Lần mua mới được xác nhận | Ý định mới, kiểm tra điều kiện hiện tại | Chỉ cấp nếu còn nguồn hợp lệ |

Không suy từ số lần bấm để xác định số lần mua. Cùng một lần mua có nhiều bản truyền; hai lần mua có chủ ý vẫn có thể có giỏ giống nhau.

## 7. Đặc tả dữ liệu để giải thích chênh lệch

Không cần lưu mọi ảnh chụp của mọi người xem vô hạn. Cần xác định dữ liệu đủ cho mức bằng chứng, thời hạn và mục đích vận hành của doanh nghiệp. Với một lần xác nhận, hợp đồng có thể gồm:

| Nhóm | Dữ liệu cần làm rõ | Giá trị phân tích |
| :--- | :--- | :--- |
| Nội dung được xác nhận | Phiên giỏ, dòng, lượng, đơn vị, địa chỉ/phương án giao liên quan | Biết khách định mua gì, không đọc giỏ đã đổi |
| Quan sát liên quan | Phạm vi số hiển thị, mốc dữ liệu, nguồn, thông điệp bảo đảm | Giải thích điều người dùng nhìn thấy |
| Yêu cầu nghiệp vụ | Danh tính lần xác nhận, chủ thể, dữ kiện bất biến | Phân biệt phát lại với mua mới |
| Căn cứ quyết định | Nguồn/quyền hàng, trạng thái, phiên bản, lượng, hạn và chính sách | Chứng minh vì sao nhận hoặc từ chối |
| Kết quả | Đã nhận/đề xuất mới/từ chối/chưa rõ; mã đơn hoặc mã theo dõi | Phục hồi phản hồi mà không lặp tác động |
| Tác động liên quan | Quyền hàng, quyền ưu đãi, khoản thu, bù/nhả/hoàn | Kiểm tra không thiếu hoặc trùng ở từng sổ |
| Hiện tại | Tình trạng thực hiện và nghĩa vụ còn mở | Không nhầm quyết định gốc với trạng thái mới |

Ví dụ dưới đây chỉ minh họa một bản ghi nghiệp vụ, không phải schema triển khai bắt buộc:

```json
{
  "purchase_confirmation_id": "PC-2303-A",
  "confirmed_basket_version": "basket-v7",
  "availability_observation": {
    "scope": "warehouse-A/web/eligible-for-address",
    "snapshot_id": "VIEW-31",
    "role": "informational-not-a-hold"
  },
  "decision": {
    "decision_id": "DEC-2303-A",
    "outcome": "accepted",
    "basis": "valid-stock-rights-transferred-to-order",
    "policy_version": "ready-stock-v3",
    "order_id": "O-2303-A"
  },
  "stock_rights": [
    {"id": "H-A-SHIRT", "line": "L1", "quantity": 2, "unit": "piece"},
    {"id": "H-A-BOTTLE", "line": "L2", "quantity": 1, "unit": "piece"}
  ],
  "accepted_amount": 750000,
  "currency": "VND"
}
```

Không đưa số thẻ, bí mật hệ thống hoặc dữ liệu cá nhân thừa vào bằng chứng tồn. Mã nguồn và quyền xem cũng phải có phạm vi: một khách không được thử mã người khác để đọc đơn hoặc quyền giữ của họ.

Khi có nhiều nguồn, cần chỉ rõ dữ liệu nào là tổng hợp và dữ liệu nào là căn cứ cấp. Không dùng mã phiên bản ở dịch vụ hiển thị làm như nó là phiên bản của sổ giữ nếu hai bên không có quan hệ đã được đặc tả.

## 8. Ví dụ hoàn chỉnh: cùng thấy bình cuối, chỉ một quyền được chốt

### 8.1. Dữ kiện và chính sách

Cửa hàng bán hàng sẵn tại kho A, không nhận chờ. Giỏ chỉ được nhận khi đủ toàn bộ phần khách xác nhận. Giữ tạm ở checkout, sau đó chuyển quyền sang đơn khi đạt cửa chấp nhận. Các số trong bảng là cùng phạm vi, cùng đơn vị chiếc và các nhóm không chồng lấn.

| Mã hàng | P vật lý | B không được bán | H của người mua khác | S bảo vệ | A cho yêu cầu mới |
| :--- | ---: | ---: | ---: | ---: | ---: |
| SH-M, áo | 8 | 1 | 2 | 1 | 4 |
| BT-500, bình | 3 | 1 | 1 | 0 | 1 |

An và Bình mở trang khi ảnh chụp `VIEW-31` còn hiển thị bình khả dụng 1. Việc xem không cấp quyền cho ai. An xác nhận 2 áo và 1 bình; Bình xác nhận chỉ 1 bình.

Chính sách giá của ca An:

- Áo: 300.000 đồng/chiếc, bình: 200.000 đồng/chiếc.
- Tổng hàng trước giảm: 800.000 đồng.
- Giảm cấp đơn: 80.000 đồng, đã phân bổ 60.000 cho hai áo và 20.000 cho bình.
- Mỗi áo thực trả 270.000; bình thực trả 180.000.
- Phí giao 30.000, không nhân theo số kiện.
- Tổng An phải trả và được thu: 750.000 đồng.
- Sau này trả một áo đủ điều kiện: giữ phân bổ gốc, hoàn 270.000; không hoàn phí và không xét lại ngưỡng ưu đãi.

Bình được báo giá 200.000 tiền bình cộng 20.000 phí riêng cho giỏ của mình. Đây là ca khác, không dùng giá bình sau giảm của An.

### 8.2. Tại sao ảnh chụp vẫn là 1 nhưng Bình không được nhận?

| Mốc | Sự việc | Bằng chứng/kết quả | Điều không được suy ra |
| :--- | :--- | :--- | :--- |
| A | Hai người đọc VIEW-31 | Mỗi người thấy BT-500 còn 1 | Chưa có hai quyền mua |
| B | Nguồn cấp quyền cho An | H-A-BOTTLE có lượng 1; H-A-SHIRT có lượng 2 | Chưa phải bằng chứng đã thu tiền |
| C | Bình gửi xác nhận theo ảnh chụp cũ | Nguồn không còn lượng bình chưa có chủ; từ chối cấp | Không tự nhận vì màn hình vẫn là 1 |
| D | An đạt điều kiện tiền và chấp nhận | O-2303-A dùng chính các quyền đã có | Không cấp thêm một lần giữ |
| E | Phản hồi nhận đơn của An bị mất | Quyết định D vẫn tồn tại | Không coi đơn chưa hình thành |
| F | An gửi lại cùng lần xác nhận | Trả O-2303-A và quyết định gốc | Không kiểm A = 0 để từ chối An |

Sau B, khả dụng cho người mới:

```text
Áo: 8 - 1 - (2 của người khác + 2 của An) - 1 = 2
Bình: 3 - 1 - (1 của người khác + 1 của An) - 0 = 0
```

Tại D, chuyển quyền tạm của An sang quyền theo đơn không làm hai số khả dụng này giảm lần nữa. Hệ thống có thể cập nhật màn hình từ VIEW-31 sang ảnh chụp mới, nhưng việc cập nhật hiển thị không phải tác động tạo quyền.

### 8.3. Bản bàn giao quyết định tối thiểu

| Phạm vi | Kết quả phải lưu | Kiểm chứng |
| :--- | :--- | :--- |
| Lần xác nhận của An | Nhận O-2303-A theo basket-v7, tổng 750.000 | Gửi lại không sinh đơn khác |
| Áo của An | Một quyền cho lượng 2, chuyển đúng vào L1 | Không cộng lượng cha và phân bổ con |
| Bình của An | Một quyền cho lượng 1 trên nguồn A | Cộng với quyền người khác vẫn không vượt phần đủ bán |
| Lần xác nhận của Bình | Từ chối cuối do không còn nguồn phù hợp | Không có quyền giữ mới cho Bình |
| Màn hình của Bình | Nói rõ số đã xem không còn bảo đảm; giữ giỏ để chọn lại | Không nói đã nhận đơn có hàng |
| Phát lại của An | Kết quả nhận gốc, tình trạng thực hiện hiện tại nếu được phép | Không biến A = 0 thành thất bại gốc |

Lý do chọn các ranh giới này:

1. **Tách quan sát khỏi quyền:** VIEW-31 giải thích trải nghiệm nhưng không có quyền cấp nguồn cho cả hai.
2. **Tách quyền của người đang mua khỏi lượng cho người mới:** nếu không, An sẽ bị chính quyền của mình làm cho “hết hàng”.
3. **Giữ kết quả nhận bất biến theo lần xác nhận:** mất phản hồi chỉ là mất thông tin trên đường về, không cho phép thêm một cam kết khác.
4. **Đối chiếu từng sổ:** một đơn duy nhất vẫn có thể sai nếu giữ hai lần hoặc trừ hạn mức mã hai lần; phải kiểm lượng quyền và quyền lợi riêng.

### 8.4. Giao hai lần và trả một phần không viết lại cửa nhận

An được giao 2 áo ở kiện S1 và 1 bình ở kiện S2. Khi xuất, phần quyền tương ứng được tiêu thụ và vật lý giảm. Không vừa giảm vật lý vừa giữ nguyên toàn bộ quyền đã xuất trong công thức.

| Mốc | Áo P | Áo B | Áo H | Áo S | Áo A | Bình P | Bình B | Bình H | Bình A |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Trước An | 8 | 1 | 2 | 1 | 4 | 3 | 1 | 1 | 1 |
| Sau giữ An | 8 | 1 | 4 | 1 | 2 | 3 | 1 | 2 | 0 |
| Sau xuất đủ cho An | 6 | 1 | 2 | 1 | 2 | 2 | 1 | 1 | 0 |
| Nhận trả 1 áo, chờ kiểm tra | 7 | 2 | 2 | 1 | 2 | 2 | 1 | 1 | 0 |
| Áo trả đạt, được bán lại | 7 | 1 | 2 | 1 | 3 | 2 | 1 | 1 | 0 |

Phần bình không có cột S vì S bằng 0 suốt ca. Các quyền của người khác và mức bảo vệ giữ nguyên để tập trung vào biến động của An.

Sổ tiền của An:

```text
Thu thành công:                  750.000
Hoàn thành công một áo:          270.000
Thu ròng:                       480.000
Hàng khách giữ: áo 270.000 + bình 180.000 = 450.000
Hàng giữ + phí không hoàn:       450.000 + 30.000 = 480.000
```

Tiền hoàn không tự làm khả dụng tăng. Trong luồng trả của ca này, khả dụng chỉ tăng khi có bằng chứng nhận trả và kết quả cho phép bán lại. Nếu áo trả hỏng, mốc cuối giữ `B = 2`, khả dụng áo vẫn là 2, dù chính sách vẫn cho hoàn 270.000. Lịch sử cửa nhận và phân bổ giá của đơn không bị sửa.

### 8.5. Nhánh ngoại lệ: Bình bị thu tiền sau kết quả từ chối

Giả sử một kết quả thu 220.000 của Bình đến muộn từ luồng thanh toán đã khởi tạo. Chính sách của ca không cho nhận chờ và không còn nguồn phù hợp:

- Không lấy bình của An hoặc người khác.
- Giữ nguyên kết quả từ chối của lần xác nhận Bình.
- Ghi một nghĩa vụ hoàn 220.000 liên kết khoản thu thực tế.
- Khi lệnh hoàn đang chờ, không tạo thêm một nghĩa vụ chỉ vì thông báo thu đến lần nữa.
- Khi hoàn thành công, thu ròng của ca Bình bằng 0; không nhập con số này vào đối chiếu tiền của An.

Nếu về sau có bình mới hoặc An hủy một phần, cùng bản gửi lại của Bình vẫn không tự được nhận. Giao diện có thể mời xác nhận mua mới theo nguồn, giá và điều kiện hiện tại. Lời mời không phải đơn mới đã được tạo.

## 9. Các trường hợp biên làm lộ cách hiểu sai về “tồn mới nhất”

### 9.1. Đọc nguồn mới nhưng sai tập đủ điều kiện

Đọc trực tiếp kho B thấy 5 nhưng kho B không phục vụ địa chỉ hoặc không giao kịp hạn đã hứa. Đó là số mới nhưng không phù hợp quyết định. Cần kiểm phương án, không chỉ độ mới.

### 9.2. Hai kho ảo dùng một bể hàng

Kênh web và sàn mỗi bên thấy 1 từ cùng bể. Không cộng thành 2. Hợp đồng phải chỉ rõ nguồn chia sẻ, phần riêng của kênh và nơi phân xử quyền cuối. Hai nhãn khác nhau không tạo hai chiếc vật lý.

### 9.3. Có quyền tạm nhưng một phần đã hết hạn

Giỏ có quyền áo còn hiệu lực, quyền bình hết. Không nhận toàn giỏ dựa trên thời hạn xa nhất hoặc nhãn “đang giữ”. Có thể cấp lại bình nếu còn nguồn; nếu không, áp dụng chính sách mua đủ/mua một phần đã chọn.

### 9.4. Thông báo hết hạn cũ đến sau khi quyền đã chuyển sang đơn

Tác vụ cũ phải kiểm đúng quyền/phiên bản/trạng thái. Không nhả phần đã chuyển chỉ vì đồng hồ ban đầu đã qua hạn. Ngược lại, một quyền thực sự hết hạn không được phục hồi chỉ vì người dùng vẫn thấy bộ đếm chưa hết trên thiết bị.

### 9.5. Combo dùng chung cấu phần

Màn hình combo còn 1 và màn hình bán lẻ cấu phần còn 1 có thể cùng dựa trên một nguồn. Kiểm tra lúc nhận phải bảo vệ các cấu phần thực, không cấp cho hai khách rồi nói hai mã sản phẩm khác nhau.

### 9.6. Nguồn tạm không trả lời

Nếu yêu cầu cấp có thể đã thành công nhưng phản hồi bị mất, trạng thái là chưa rõ, không phải chắc chắn không có quyền. Cần tra theo danh tính nghiệp vụ hoặc đưa vào đối chiếu; không đổi khóa để cấp thêm. Màn hình phải phân biệt đang xác minh với hết hàng chắc chắn.

### 9.7. Cho phép vượt tồn theo chính sách

Nếu cửa hàng nhận chờ có hạn mức, người mua có thể được nhận khi khả dụng vật lý bằng 0. Điều này chỉ đúng khi quyền nhận chờ, mốc giao, tiền và sự đồng ý đã được xác định. Không lấy con số “còn 5 lượt đặt trước” để trình bày như 5 món sẵn trong kho.

### 9.8. Kiểm kê làm mất nguồn sau khi đã nhận

Không được âm thầm xóa quyền khách để ép báo cáo thành đúng. Đóng bớt khả năng nhận mới, xác định cam kết thiếu bảo đảm, phân xử theo chính sách và liên hệ phương án khi được phép. Lịch sử nhận và nghĩa vụ tiền vẫn phải truy được.

## 10. Giao diện và vận hành cần nói đúng mức chắc chắn

### 10.1. Thông điệp theo từng kết quả

| Kết quả thực tế | Thông điệp có thể dùng | Thông điệp cần tránh |
| :--- | :--- | :--- |
| Chỉ có ảnh chụp khả dụng | “Còn hàng theo lần cập nhật này; được kiểm tra khi xác nhận” | “Chiếc này chắc chắn dành cho bạn” |
| Đã giữ tạm hợp lệ | “Đã giữ 1 bình tới hạn được hiển thị” | “Đã giao thành công” |
| Không cấp được lượng đủ | “Bình vừa hết cho phương án này; chưa nhận phần mua đó” | “Đặt thành công” rồi âm thầm bỏ dòng |
| Phản hồi cấp chưa rõ | “Đang xác minh kết quả; không cần tạo lần mua khác” | “Thất bại, bấm liên tục để thử lại” |
| Đơn đã nhận, phản hồi bị mất | Khôi phục đúng mã đơn và bản chấp nhận | Từ chối vì khả dụng hiện tại bằng 0 |
| Có phương án mua khác | Nêu lượng, giá, ưu đãi, phí và yêu cầu xác nhận mới | Tự chấp nhận phương án khác thay khách |

Câu chữ phải được điều chỉnh theo chính sách thực của doanh nghiệp. Không cần đặt mọi chi tiết kỹ thuật lên màn hình; điều quan trọng là khách biết mình đã có quyền gì, chưa được hứa gì và bước tiếp theo có tạo một lần mua mới hay không.

### 10.2. Không để màn hình làm thay việc kiểm soát quyền

Ẩn nút mua khi thấy 0 giúp trải nghiệm nhưng không thay kiểm tra ở cửa nhận. Giữ nút sáng khi thấy 1 không cho phép bỏ kiểm tra. Khi hai tab cùng gửi, quyền cuối vẫn phải được phân xử tại nơi có thẩm quyền, không dựa vào việc trình duyệt nào khóa nút sớm hơn.

Vận hành cần xem được lý do chênh lệch ở mức vừa đủ: ảnh chụp nào, phạm vi nào, nguồn nào được kiểm, quyền nào đã có và quyết định nào thắng. Không yêu cầu nhân viên đọc toàn bộ nhật ký kỹ thuật để trả lời một câu hỏi đơn giản, nhưng màn hình tóm tắt phải liên kết tới bằng chứng thay vì chỉ nói “do hệ thống”.

### 10.3. Đo đúng vấn đề

Có thể tách các chỉ số để không sửa sai chỗ:

- Tỷ lệ yêu cầu bị thiếu nguồn dù trước đó đã thấy còn hàng, theo tuổi ảnh chụp và phạm vi.
- Tỷ lệ quyền cấp chưa rõ hoặc kết quả phục hồi chậm.
- Số đơn đã nhận nhưng phát hiện thiếu nguồn thực tế sau đó.
- Số trường hợp phát lại bị trả sai kết quả vì dùng tồn hiện tại.
- Số trường hợp quyền giữ hoặc quyền mã bị tạo trùng dù số đơn không tăng.

Tỷ lệ ảnh chụp cũ cao có thể đòi hỏi cải thiện hiển thị. Quyền hợp lệ vượt nguồn lại là lỗi bảo toàn ở cửa quyết định. Hai vấn đề không thể gộp bằng một chỉ tiêu “đồng bộ nhanh”.

## 11. Tiêu chí nghiệm thu theo quyết định, không theo tốc độ màn hình

Các tiêu chí sau là mẫu để chuyển thành ca kiểm thử có dữ kiện cụ thể:

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | Hai khách cùng thấy A = 1 của cùng bể nguồn | Cả hai xin lượng 1 | Tổng quyền cấp mới hợp lệ không vượt 1; mỗi khách có kết quả truy được |
| AC02 | Quyền cuối đã cấp cho An, màn hình Bình chưa đổi | Bình xác nhận | Bình không được nhận giỏ hàng sẵn dựa riêng vào số hiển thị |
| AC03 | An có quyền lượng 1 còn hiệu lực, A cho người mới = 0 | An qua cửa nhận | Kiểm quyền An; không từ chối chỉ vì chính quyền đó đã làm A bằng 0 |
| AC04 | Quyền tạm được chuyển thành quyền theo đơn | Ghi nhận kết quả chuyển | Lượng bảo vệ không bị cộng thêm lần nữa |
| AC05 | Một giỏ chỉ giữ đủ một phần, chính sách mua đủ | Chốt kết quả | Không nhận giỏ đầy đủ; phần đã giữ được xử lý đúng nhánh dừng |
| AC06 | Chính sách cho mua một phần, phần mới mất quyền mã | Đề xuất giỏ rút gọn | Giá/ưu đãi/phí được tính lại và xác nhận trước khi nhận |
| AC07 | Đơn đã nhận, phản hồi đầu mất, nguồn hiện tại = 0 | Cùng lần xác nhận gửi lại | Trả mã đơn và kết quả nhận gốc, không tạo hoặc giữ thêm |
| AC08 | Lần xác nhận đã từ chối cuối vì thiếu nguồn | Cùng dữ kiện gửi lại sau khi nhập hàng | Không tự biến thành một lần mua mới |
| AC09 | Cùng khóa nhận diện nhưng lượng hoặc phương án thay đổi | Yêu cầu tới | Trả xung đột hoặc luồng riêng đã đặc tả, không sửa quyền gốc ngầm |
| AC10 | Phản hồi cấp quyền bị mất | Khách tra lại | Xác minh theo danh tính cũ; không suy không có quyền từ việc thiếu phản hồi |
| AC11 | Giữ hết hạn, hàng đã được cấp cho người khác | Nhận thu tiền muộn | Không lấy quyền người khác; xử lý phương án mới hoặc nghĩa vụ tiền đúng chính sách |
| AC12 | Hai kho ảo dùng chung một nguồn cuối | Hai kênh cùng xin | Không cộng số hiển thị hai nơi để cấp hai lần |
| AC13 | Một nguồn có hàng nhưng không đủ điều kiện địa chỉ/giao | Kiểm cửa nhận | Không tính nguồn đó như phương án hợp lệ |
| AC14 | Đơn đã được nhận, sau đó kiểm kê phát hiện thiếu | Xử lý ngoại lệ | Giữ lịch sử nhận và nghĩa vụ, không đổi âm thầm thành chưa đặt được |
| AC15 | Khách trả hàng và được hoàn tiền | Hàng chưa kiểm tra bán lại | Không tự tăng khả dụng theo số tiền đã hoàn |
| AC16 | Người không có quyền biết mã xác nhận của khách khác | Yêu cầu xem kết quả | Không lộ đơn, chi tiết quyền hoặc dữ liệu cá nhân ngoài phạm vi được phép |

Mỗi ca phải kiểm **kết quả nghiệp vụ và các sổ tác động**: đơn, lượng giữ, nguồn, quyền ưu đãi, tiền. Chỉ đếm số đơn bằng 1 chưa đủ chứng minh xử lý đúng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc nguyên nhân | Cách điều chỉnh cụ thể |
| :--- | :--- | :--- |
| Coi “còn 1” là đã giữ cho mọi người đang xem | Một quan sát bị diễn giải thành nhiều quyền | Gắn nhãn thông tin với phạm vi/mốc; định nghĩa riêng hành động cấp quyền |
| Đọc lại thật nhanh rồi nhận mà không bảo vệ nguồn | Người khác có thể nhận giữa lần đọc và quyết định | Đặt bất biến phân xử/cấp quyền tại cửa có thẩm quyền |
| Luôn dùng số mới nhất bất kể đã có quyết định | Phát lại của đơn đã nhận bị từ chối vì hàng đã giữ | Tra lần xác nhận và quyết định gốc trước khi xử lý như yêu cầu mới |
| Trừ giữ riêng lần nữa khỏi nguồn đã là khả dụng | Tồn bán bị thấp giả, khách bị từ chối sai | Ghi rõ nguồn trả gộp hay ròng và các nhóm trừ không chồng lấn |
| Dùng A cho người mới để đánh giá người có quyền | Khách giữ chiếc cuối lại bị báo hết | Kiểm lượng/quyền/phiên/hạn của chính khách ở cửa nhận |
| Có mã đơn là coi hàng đã bảo đảm | Phiếu tiếp nhận chưa xác minh bị trình bày thành cam kết | Tách tiếp nhận, đang xác minh, chấp nhận và từ chối |
| Thu tiền thành công thì buộc lấy hàng của người khác | Xâm phạm quyền nguồn đã được cấp hợp lệ | Tách kết quả tiền, kiểm phương án mới hoặc hoàn theo chính sách |
| Thiếu một dòng thì tự bỏ dòng nhưng giữ tổng/ưu đãi | Khách không xác nhận nội dung thực sự được nhận | Tạo phương án mới, tính lại quyền và lấy xác nhận cần thiết |
| Cộng tồn toàn mạng mà bỏ khả năng chia/giao | Tổng đủ nhưng không có phương án khả thi | Lọc nguồn, xét ràng buộc nhóm và phương án trước khi kết luận |
| Cùng lần từ chối gửi lại được tự nhận khi tồn về | Bản truyền cũ tạo cam kết mới ngoài ý định | Giữ kết quả gốc; mua lại dùng lần xác nhận mới rõ ràng |
| Hoàn tiền hoặc nhận trả là lập tức tăng khả dụng | Tiền bị nhầm thành hàng đạt chất lượng | Tách quyết định hoàn, nhận vật lý và cho phép bán lại |
| Chỉ nghiệm thu màn hình cập nhật, không xem quyền | Nhãn đúng trong khi nguồn bị cấp trùng hoặc nhả sai | Đối chiếu riêng từng sổ và ca cạnh tranh có bằng chứng |

## Bài thực hành

### Bài 1. Hai ảnh chụp đều đúng lúc lấy

Một mã C tại kho X có vật lý 9, không được bán 2, giữ đang hiệu lực 3 và mức bảo vệ 1. Các nhóm không chồng lấn. Mai và Nam cùng thấy ảnh chụp trước khi có thay đổi. Mai được cấp quyền mới lượng 2 trước; Nam sau đó xin lượng 2. Cửa hàng chỉ nhận đủ lượng, không nhận chờ.

Yêu cầu:

1. Tính khả dụng ở ảnh chụp và sau khi cấp cho Mai.
2. Kết quả nào phù hợp với yêu cầu của Nam? Có thể khẳng định ảnh chụp ban đầu là sai không?
3. Nếu Mai qua cửa nhận khi khả dụng cho người mới bằng 1, có được kết luận Mai thiếu hàng không?
4. Nêu hai bằng chứng tối thiểu để giải thích kết quả.

<details>
<summary>Tự đối chiếu bài 1</summary>

Khả dụng đầu là `9 - 2 - 3 - 1 = 3`. Sau khi cấp lượng 2 cho Mai, giữ tổng là 5, khả dụng cho người mới là 1. Nam xin 2 nên không được nhận đủ theo chính sách của đề. Có thể đề xuất mua 1 bằng một phương án mới nếu doanh nghiệp cho phép, nhưng không tự nhận phương án đó thay Nam.

Ảnh chụp ban đầu không nhất thiết sai: nó đúng cho mốc trước khi Mai được cấp. Với Mai, cần kiểm quyền lượng 2 còn hiệu lực và gắn đúng phiên mua; không so lượng 2 của Mai với A = 1 dành cho yêu cầu mới. Bằng chứng có thể là mốc/phạm vi ảnh chụp và bản cấp quyền của Mai, cộng quyết định từ chối đủ lượng của Nam để hoàn chỉnh truy vết.

</details>

### Bài 2. Phản hồi nhận bị mất, kho không còn khả dụng

Lan xác nhận giỏ v4 gồm 1 máy và nhận đơn O-44. Nguồn đã chuyển đúng quyền giữ của Lan vào đơn. Phản hồi trên đường về mất. Lan mở lại thấy còn hàng bằng 0 rồi bấm gửi lại cùng khóa xác nhận và cùng v4. Hệ thống đang có thêm một yêu cầu khác cùng khóa nhưng giỏ v5 đổi thành 2 máy.

Yêu cầu:

1. Quy định kết quả cho bản gửi lại v4 và cho v5.
2. Chỉ ra dữ liệu nào không nên lấy làm căn cứ phủ nhận O-44.
3. Đề xuất ba kiểm tra để chứng minh không tạo tác động trùng.
4. Có cần cố định mọi trạng thái hiển thị giống hệt lúc nhận lần đầu không?

<details>
<summary>Tự đối chiếu bài 2</summary>

Bản gửi lại v4 trỏ lại O-44 và quyết định nhận gốc. Bản v5 là xung đột nội dung của cùng danh tính; không tự thêm một máy, sửa O-44 hoặc cấp thêm quyền. Tồn khả dụng hiện tại bằng 0 không phủ nhận O-44 vì quyền của chính O-44 có thể là nguyên nhân giảm nguồn.

Ba kiểm tra tối thiểu: vẫn một quan hệ lần xác nhận–đơn O-44; tổng quyền bảo vệ cho lượng đã chấp nhận vẫn là 1; không khởi tạo thêm khoản thu hoặc trừ quyền ưu đãi nếu chúng đã được áp dụng cho cùng lần mua. Nếu có chia quyền cha/con, phải đối chiếu không cộng trùng cùng lượng.

Không cần đóng băng mọi trạng thái hiện tại. Có thể cho Lan xem đơn đang chuẩn bị hoặc đã giao theo dữ kiện mới, nhưng phải phân biệt trạng thái hiện tại với kết quả nhận gốc và giữ quyền truy cập đúng phạm vi.

</details>

### Bài 3. Giỏ thiếu một món và không còn đủ ngưỡng mã

Khách dự định mua 2 áo giá 300.000/chiếc và 1 bình giá 200.000. Mã giảm 80.000 chỉ áp dụng khi tiền hàng trước giảm đạt 800.000. Phí giao 30.000. Lần kiểm tra ở nguồn chỉ giữ được 2 áo, bình hết; doanh nghiệp cho đề xuất mua một phần nhưng cần khách đồng ý. Chưa thu tiền.

Yêu cầu:

1. Tính tổng dự kiến ban đầu và tổng của phương án chỉ có áo theo dữ kiện đề.
2. Viết kết quả trả về trước khi có sự đồng ý của khách.
3. Nêu điều phải kiểm tra lại khi khách đồng ý phương án mới.
4. Nếu khách không đồng ý, vì sao không thể chỉ xóa dòng bình trên màn hình rồi kết thúc?

<details>
<summary>Tự đối chiếu bài 3</summary>

Tổng dự kiến ban đầu là `800.000 - 80.000 + 30.000 = 750.000`. Phương án hai áo có tiền hàng 600.000, dưới ngưỡng nên không dùng mã; tổng là `600.000 + 30.000 = 630.000`.

Trước sự đồng ý, kết quả phải là phương án mua mới cần xác nhận: 2 áo, không bình, không giảm 80.000, phí 30.000, tổng 630.000; không nói giỏ đầy đủ đã được nhận. Cần nêu tình trạng/hạn của phần áo đang giữ theo chính sách, không giữ im lặng vô hạn.

Khi khách đồng ý, kiểm đúng phiên phương án, quyền áo còn hiệu lực hoặc cấp lại theo quy tắc, giá/điều kiện liên quan còn hợp lệ và danh tính lần xác nhận phù hợp. Không dùng sự đồng ý với giỏ cũ thay cho phương án mới. Nếu khách từ chối, phải xử lý quyền đã giữ theo quyết định dừng và lưu kết quả; sửa hiển thị không tự giải phóng lượng ở nguồn.

</details>

### Bài 4. Hai kênh dùng một bình và một khoản thu đến muộn

Web và sàn cùng hiển thị còn 1 bình, nhưng thực tế dùng chung một bể nguồn chỉ có 1 bình đủ điều kiện. Khách W trên web được cấp quyền và được nhận đơn trước. Khách M trên sàn không được cấp quyền, lần xác nhận đã bị từ chối cuối. Sau đó nhận được khoản thu thành công 240.000 của M; chính sách không nhận chờ, hiện không có nguồn thay. M gửi lại hai lần cùng nội dung. Một thông báo thu mới có mã thông báo khác nhưng cùng giao dịch gốc cũng tới. Cuối ngày nhập thêm 2 bình.

Yêu cầu:

1. Lập kết quả theo bốn phạm vi: nguồn, lần xác nhận M, tiền M và hiển thị cuối ngày.
2. Viết bốn tiêu chí Given–When–Then cho chống cấp trùng, hoàn, phát lại và nhập hàng mới.
3. Nêu dữ liệu phải tách để hai thông báo thu không trở thành hai khoản thu nghiệp vụ.
4. Việc cuối ngày còn hàng có cho phép tự tạo đơn cho M không?

<details>
<summary>Tự đối chiếu bài 4</summary>

| Phạm vi | Kết quả đúng |
| :--- | :--- |
| Nguồn chung | Một quyền hợp lệ của W; M không có quyền bình trong lần bị từ chối |
| Lần xác nhận M | Giữ kết quả từ chối cuối; gửi lại không tạo cam kết mới |
| Tiền M | Một khoản thu 240.000 và một nghĩa vụ hoàn tương ứng; thông báo trùng không nhân tiền hoặc nghĩa vụ |
| Hiển thị cuối ngày | Có thể cho biết nguồn mới và mời xác nhận mua mới; không trình bày M đã có đơn |

Bốn tiêu chí mẫu:

- **Given** hai kênh cùng nhìn thấy 1 của cùng bể, **When** W đã được cấp quyền, **Then** M không được cấp chồng trên bình đó, dù ảnh chụp của sàn chưa đổi.
- **Given** M đã từ chối và khoản thu 240.000 được xác minh, **When** xử lý tiền, **Then** tạo một nghĩa vụ hoàn đúng khoản thu; khi hoàn đang chờ, gửi lại không sinh thêm lệnh độc lập để dùng lại cùng quyền.
- **Given** lần xác nhận M đã có kết quả cuối, **When** hai bản gửi lại cùng dữ kiện tới, **Then** trả kết quả gốc và tình trạng nghĩa vụ được phép xem, không tạo đơn hoặc giữ tồn mới.
- **Given** nhập thêm 2 bình cuối ngày, **When** M dùng lại lần xác nhận cũ, **Then** kết quả cũ không tự đổi; một lần mua mới chỉ được nhận sau xác nhận mới và kiểm tra nguồn hiện hành.

Cần tách định danh thông báo, giao dịch thu gốc, phạm vi tài khoản/đơn vị xử lý và tác động nghiệp vụ. Mã thông báo khác không chứng minh có khoản thu mới. Đồng thời không gộp hai giao dịch thu thật khác nhau chỉ vì trùng số tiền. Cuối ngày còn hàng không tạo sự đồng ý mua mới thay M và không hủy nghĩa vụ hoàn của lần mua đã dừng.

</details>

## Câu hỏi tự kiểm tra

1. Hai khách cùng đọc đúng số khả dụng 1 có chứng minh hệ thống đã bán vượt tồn chưa? Bằng chứng nào mới quyết định?
2. Vì sao một nguồn tồn cập nhật tức thời vẫn có thể không phù hợp để chấp nhận đơn cho một địa chỉ cụ thể?
3. Khả dụng cho yêu cầu mới bằng 0 khác việc khách đang có quyền giữ không còn hàng ở điểm nào?
4. Vì sao gửi lại lần xác nhận đã được nhận phải tra quyết định gốc trước khi kiểm như một lần mua mới?
5. Kho ghi nhận nhận trả một món và tài chính đã hoàn tiền có đủ căn cứ tăng khả dụng bán không?
6. Nếu đơn đã được chấp nhận rồi kiểm kê mới phát hiện thiếu, vì sao không sửa kết quả gốc thành từ chối để làm số liệu khớp?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Chưa. Hai lần đọc là hai quan sát có thể cùng đúng trước khi cấp quyền. Cần đối chiếu quyền hợp lệ tại nguồn và cam kết cùng phạm vi; nếu nguồn chỉ cho phép một mà cấp chồng cho hai thì mới vi phạm bất biến.
2. Độ mới chỉ nói thời điểm dữ liệu, không nói tính phù hợp. Kho có thể không phục vụ địa chỉ, không đạt chất lượng hoặc không đáp ứng cách chia và hạn giao của bản mua, nên cần lọc tập nguồn và kiểm phương án.
3. Số 0 dành cho người xin phần chưa có chủ. Khách có quyền còn hiệu lực có thể đã làm số đó giảm về 0; cửa nhận phải kiểm chính quyền, lượng, phiên và hạn của họ, không giữ thêm hoặc từ chối chỉ bằng số tổng.
4. Chính đơn cũ có thể đã tiêu thụ nguồn cuối; kiểm như lần mới sẽ trả sai thất bại hoặc tạo thêm tác động. Phát lại giữ quan hệ tới đơn gốc, còn trạng thái thực hiện mới được trình bày riêng để không đóng băng lịch sử vận hành.
5. Chưa đủ. Nhận trả xác nhận hàng đã về, hoàn tiền giải quyết quyền tiền; bán lại còn cần kết quả chất lượng và cho phép xuất. Hàng hỏng vẫn ở phần không được bán dù tiền đã hoàn đủ.
6. Chấp nhận đã tạo cam kết cần được giải quyết. Sửa gốc sẽ che nghĩa vụ giao hoặc hoàn và mất căn cứ khiếu nại; phải giữ lịch sử, ghi phần thiếu bảo đảm và quyết định phương án thay thế hoặc hủy theo chính sách.

</details>

## Checklist nghiệm thu

- [ ] Mỗi số tồn hiển thị nêu rõ mã/đơn vị, tập nguồn, kênh, điều kiện giao và mốc dữ liệu đủ để so sánh.
- [ ] Phân biệt được ảnh chụp thông tin, lần kiểm tra giỏ, quyền giữ và kết quả chấp nhận, không dùng một nhãn cho cả bốn.
- [ ] Công thức chỉ trừ các nhóm không chồng lấn; nguồn trả khả dụng ròng không bị trừ giữ lần nữa.
- [ ] Hai khách xin sản phẩm cuối chỉ được cấp tổng quyền hợp lệ trong giới hạn nguồn, kể cả hai ảnh chụp đều báo còn hàng.
- [ ] Khách đang có quyền hợp lệ được kiểm đúng lượng, phiên và hạn của quyền, không bị từ chối chỉ vì khả dụng cho người mới bằng 0.
- [ ] Chuyển quyền tạm sang đơn không tăng thêm lượng bảo vệ hoặc trừ thêm một lượt ưu đãi cho cùng lần mua.
- [ ] Giỏ chỉ đủ một phần có kết quả đúng chính sách; phương án mới tính lại tiền/ưu đãi và được khách xác nhận trước khi nhận.
- [ ] Phản hồi mất được khôi phục theo danh tính cũ; cùng dữ kiện không tạo đơn, giữ nguồn hoặc khởi tạo tiền lần hai.
- [ ] Cùng khóa nhưng dữ kiện khác được xử lý xung đột rõ; lần từ chối cuối không tự thành mua mới khi nguồn tăng.
- [ ] Kho ảo hoặc kênh dùng chung một nguồn không được cộng thành nhiều nguồn độc lập để cấp chồng.
- [ ] Tiền muộn, hoàn đang chờ, nhận trả và kiểm tra chất lượng có sổ riêng; không lấy sự kiện tiền để tự tăng hoặc tước quyền hàng.
- [ ] Ngoại lệ thiếu sau chấp nhận giữ nguyên lịch sử cam kết; bằng chứng và thông tin phục hồi chỉ được xem trong đúng quyền truy cập.

## 12. Bản bàn giao để đội sản phẩm và kiểm thử dùng chung

Một đặc tả có thể ngắn nhưng phải trả lời được những câu sau:

| Câu hỏi | Nội dung cần chốt |
| :--- | :--- |
| Con số trên màn hình là gì? | Phạm vi, đơn vị, thời điểm, nguồn, đã trừ những nhóm nào và mức bảo đảm |
| Cửa nhận nằm ở đâu? | Khi nào tiếp nhận, khi nào cấp quyền, khi nào nhận cam kết và ai có thẩm quyền |
| Đang mua theo bản nào? | Phiên dòng, lượng, phương án giao, tổng tiền và sự đồng ý của khách |
| Người mua đã có quyền chưa? | Mã quyền, lượng, nguồn, phiên bản, hạn và trạng thái; cách chuyển sang đơn |
| Hai người cùng tới thì sao? | Chính sách phân xử và bất biến tổng quyền không vượt nguồn đủ điều kiện |
| Chỉ đủ một phần thì sao? | Mua đủ/mua một phần/nhận chờ, xử lý quyền tạm, tính lại ưu đãi và xác nhận |
| Phản hồi mất thì sao? | Tra theo danh tính cũ, kết quả chưa rõ, phát lại gốc và kiểm từng sổ tác động |
| Tiền và nguồn lệch tiến độ thì sao? | Quyền thu/thu thật, phương án mới, nghĩa vụ hoàn và chống hoàn trùng |
| Sau khi nhận mới phát hiện thiếu thì sao? | Ngoại lệ cam kết có lịch sử, người quyết định và phương án giải quyết |
| Bằng chứng nào chứng minh đạt? | Ca cạnh tranh, phát lại, hết hạn, nguồn chung, lượng từng dòng và tiền đối chiếu |

Ba câu cần tránh để không che mất yêu cầu là “luôn lấy tồn mới nhất”, “thấy còn hàng thì nhận” và “có tiền thì chắc chắn có đơn”. Mỗi câu bỏ qua một ranh giới giữa quan sát, quyền và cam kết.

Kết luận thực hành: **số tồn nhìn thấy giúp khách quyết định có muốn mua; kết quả kiểm tra và bảo vệ nguồn có thẩm quyền giúp cửa hàng quyết định có thể nhận đúng phiên mua hay không**. Một lần xem không giữ hàng, một lần đọc mới không tự loại bỏ cạnh tranh, và một bản gửi lại không phải một lần mua mới. Khi các ranh giới này rõ, việc màn hình và cửa nhận có hai con số khác nhau có thể được giải thích bằng bằng chứng, thay vì biến thành lời hứa mơ hồ hoặc tác động hàng–tiền bị lặp.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra phân biệt on hand, available, committed, unavailable và incoming để đối chiếu nghĩa số tồn; không coi tên trạng thái của một nền tảng là công thức bắt buộc cho mọi mô hình.
2. [commercetools — Inventory API](https://docs.commercetools.com/api/projects/inventory): Tra tồn theo SKU/kênh cung ứng và các liên kết về inventory checks and consistency để làm rõ nguồn, phạm vi và thời điểm dữ liệu thay đổi; đối chiếu hợp đồng đọc với cửa quyết định của hệ thống đang phân tích.
3. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra định danh chống lặp, dữ kiện yêu cầu và kết quả khi gửi lại sau mất kết nối; dùng làm ví dụ hợp đồng tích hợp, không lấy thời hạn lưu khóa của cổng tiền thay cho chính sách lịch sử của đơn và quyền hàng.
