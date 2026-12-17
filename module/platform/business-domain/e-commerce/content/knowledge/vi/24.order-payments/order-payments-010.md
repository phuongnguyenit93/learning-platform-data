# Xác định căn cứ xác nhận thành công thay cho chỉ dựa vào màn hình của khách

> **Trọng tâm bài học:** Xác định khi nào một khoản thu đủ căn cứ để ghi nhận, rồi mới quyết định đơn đã đủ tiền và có được thực hiện hay không. **Nguyên tắc cốt lõi:** Màn hình khách chỉ phản ánh kết quả đã xác minh; một khoản thu phải gắn đúng nghĩa vụ, chỉ được tính một lần và không tự tạo quyền giao hàng khi đơn đã hủy hoặc mất quyền giữ tồn.

## Mục tiêu học tập

- Phân biệt kết quả trên trình duyệt, giữ hạn mức, khoản thu hợp lệ, đơn đủ tiền và quyền giao hàng.
- Lập bộ kiểm tra nguồn, liên kết, số tiền, loại tiền và định danh để chấp nhận một khoản thu.
- Tính số còn thiếu, tiền dư và mức hoàn theo ảnh chụp giá, ưu đãi đã phân bổ của từng dòng đơn.
- Thiết kế quyết định nhất quán khi thông báo gửi lại, truy vấn đồng thời hoặc kết quả thu đến sau khi giải phóng sản phẩm cuối.
- Viết tiêu chí nghiệm thu bảo đảm trạng thái hiển thị, khoản thu, lệnh giao và nghĩa vụ hoàn không mâu thuẫn.

## 1. “Khách thấy thành công” chưa phải “đơn đã được thanh toán”

Trong thương mại điện tử, khách có thể nhìn thấy thông báo thành công rồi đóng trình duyệt trước khi cửa hàng nhận được kết quả thanh toán. Chiều ngược lại cũng xảy ra: tiền đã được thu nhưng trang quay về bị lỗi, khiến khách tưởng chưa trả và bấm thanh toán lần nữa. Nếu hệ thống lấy giao diện của khách làm căn cứ cuối cùng, cửa hàng có thể giao hàng chưa thu được tiền, thu trùng hoặc bỏ quên một khoản phải hoàn.

Phân tích nghiệp vụ cần trả lời được ba câu hỏi độc lập:

1. **Điều gì đã xảy ra với tiền?** Mới tạo yêu cầu, mới giữ hạn mức, đã thu, đã hoàn hay chưa xác định?
2. **Khoản tiền đó được ghi nhận cho đơn nào, nghĩa vụ nào?** Có đúng người nhận tiền, mã liên kết, loại tiền và số tiền không? Đã ghi nhận lần nào chưa?
3. **Đơn hàng được phép làm gì tiếp theo?** Tiếp tục chờ, xác nhận đủ tiền, xuất hàng, giữ hủy hay xử lý hoàn?

Màn hình là nơi **hiển thị một quyết định nghiệp vụ đã có căn cứ**, không phải nơi tự tạo ra sự thật về tiền. Ngay cả màn hình của nhân viên cũng không thay thế được bằng chứng thanh toán đã được đối chiếu.

| Cụm từ dễ gây hiểu lầm | Ý nghĩa cần tách rõ |
|---|---|
| Đặt hàng thành công | Cửa hàng đã tạo được một đơn có mã, giá và các dòng hàng xác định; chưa mặc nhiên thu tiền |
| Gửi yêu cầu thanh toán thành công | Nhà cung cấp đã nhận yêu cầu; kết quả thu tiền có thể còn chờ |
| Xác thực thành công | Khách vượt qua một bước xác thực; chưa đủ kết luận tiền đã được thu |
| Giữ hạn mức thành công | Có một khoản được phép thu trong điều kiện nhất định; chưa đồng nghĩa cửa hàng đã thu khoản đó |
| Thanh toán thành công | Một nghiệp vụ thu tiền đạt trạng thái mà chính sách tích hợp chấp nhận là đã thu, với dữ liệu khớp và không ghi nhận trùng |
| Đơn đã đủ tiền | Tổng khoản thu hợp lệ được phân bổ cho nghĩa vụ của đơn đã đạt số phải trả tương ứng |
| Có thể giao hàng | Đơn thỏa cả điều kiện tiền, tồn kho và các chặn nghiệp vụ liên quan; không chỉ riêng thanh toán |

Bài học tập trung vào việc xác định căn cứ xác nhận, chuyển trạng thái đơn và bảo vệ quyền lợi khách. Không đi vào cách lập trình giao thức thanh toán hay lặp lại phương pháp BA nền tảng.

## 2. Tình huống xuyên suốt: một đơn, hai lần thu và nhiều nơi hiển thị

Các mã, số tiền và thời điểm trong bài là dữ liệu giả định. Mọi khoản tiền đều tính bằng VND, không có phần lẻ; chính sách dưới đây dùng cho cửa hàng giả định, không đại diện cho mọi nhà cung cấp.

Đơn **DH-840** có ảnh chụp giá tại lúc đặt như sau:

| Dòng | Hàng hóa | Số lượng | Đơn giá | Thành tiền trước giảm | Giảm giá được phân bổ | Giá dòng phải trả |
|---|---|---:|---:|---:|---:|---:|
| L1 | Bình giữ nhiệt | 2 | 320.000 | 640.000 | 64.000 | 576.000 |
| L2 | Túi canvas | 1 | 260.000 | 260.000 | 26.000 | 234.000 |
| | **Tổng hàng** | **3** | | **900.000** | **90.000** | **810.000** |
| F1 | Phí vận chuyển | | | | | 30.000 |
| | **Tổng phải trả** | | | | | **840.000** |

Ưu đãi 90.000 đã được kiểm tra quyền sử dụng khi tạo đơn và phân bổ theo giá hàng trước giảm. Dòng L1 nhận 64.000, tương ứng 32.000 mỗi bình; một bình có giá sau giảm 288.000. Dòng L2 nhận 26.000. Không tính lại quyền dùng mã theo nội dung giỏ hàng hiện tại khi xử lý kết quả thanh toán của đơn này.

Chính sách bài toán:

- Đơn trả trước phải được ghi nhận đủ 840.000 trước khi đủ điều kiện tiền để giao. Cửa hàng cho phép cộng hai khoản thu hợp lệ vào cùng nghĩa vụ thanh toán, nhưng không giao chỉ vì đã nhận một phần.
- Dịch vụ thanh toán giả định có các kết quả `PENDING`, `AUTHORIZED`, `CAPTURED`, `FAILED`. Chỉ `CAPTURED` được dùng làm căn cứ “đã thu” trong tình huống này. Không áp dụng tên trạng thái đó sang một dịch vụ khác mà chưa xác định ý nghĩa.
- Giữ chỗ tồn kho có hạn. Khi đơn đã bị hủy và tồn đã được giải phóng, một thông báo thu tiền đến sau không được tự phục hồi đơn.
- Khách có thể đóng trang hoặc gửi lại yêu cầu. Một nghiệp vụ thu tiền chỉ được ghi nhận một lần, dù kết quả xuất hiện qua nhiều kênh.
- “Đủ tiền” không bỏ qua chặn tồn kho. Kho chỉ nhận lệnh xử lý khi trạng thái đơn còn cho phép và các dòng hàng còn được đáp ứng theo chính sách giữ chỗ.
- Với ca trả hàng minh họa, trả một bình hợp lệ được hoàn 288.000; không thu hồi ưu đãi của các món còn lại và không hoàn phí vận chuyển khi chỉ trả món này.

Một đơn đặt hàng, một phiên thanh toán và một giao dịch thu tiền không nhất thiết có quan hệ một-một. DH-840 có thể có nhiều lần thử thanh toán; mỗi lần thử có thể tạo thông báo chờ, thông báo cuối và thông báo gửi lại. Đối tượng phải cộng tiền là **nghiệp vụ thu tiền hợp lệ**, không phải số trang thành công hay số thông báo nhận được.

## 3. Xếp hạng căn cứ theo câu hỏi cần trả lời

Không có một màn hình duy nhất trả lời đúng mọi câu hỏi. Nguồn có thẩm quyền về kết quả thu tiền có thể là nhà cung cấp thanh toán; nguồn có thẩm quyền về số còn phải trả và quyền giao hàng lại là dữ liệu đơn cùng quyết định của cửa hàng.

### 3.1. Ma trận nguồn và giá trị bằng chứng

| Nguồn quan sát | Chứng minh được điều gì? | Không được tự suy ra | Cách dùng trong quyết định |
|---|---|---|---|
| Tham số `success` trên đường dẫn quay về | Trình duyệt nhận một giá trị hoặc đi qua một nhánh điều hướng | Cửa hàng đã nhận tiền đúng đơn | Chỉ kích hoạt việc đọc trạng thái phía cửa hàng; không cộng tiền |
| Ảnh chụp “thành công” do khách gửi | Khách có một chứng cứ hỗ trợ tra soát | Khoản tiền đã vào đúng tài khoản nhận, chưa bị dùng cho đơn khác | Tìm giao dịch tương ứng, không mở giao hàng tự động |
| Thông báo trừ tiền ở phía khách | Có dấu hiệu một biến động hoặc giữ tiền phía người trả | Khoản thu đủ điều kiện ghi nhận ở phía cửa hàng | Hỗ trợ tra soát, không thay xác nhận của phía nhận |
| Phản hồi máy chủ cho yêu cầu tạo thanh toán | Yêu cầu đã được nhận hoặc tạo được phiên theo ý nghĩa API đã thống nhất | Đã thu nếu phản hồi chỉ nói “accepted” hoặc “created” | Tạo lần thử và trạng thái chờ |
| Thông báo máy chủ từ nhà cung cấp, đã xác thực nguồn | Nhà cung cấp đã gửi một sự kiện cụ thể | Mọi trường trong sự kiện đều khớp đơn, sự kiện chưa ghi nhận, đơn còn được giao | Kiểm tra liên kết, tiền, trạng thái, tính duy nhất rồi quyết định |
| Kết quả truy vấn máy chủ tới nhà cung cấp | Trạng thái giao dịch tại thời điểm truy vấn theo giao ước dịch vụ | Mọi biến động sau đó đã được phản ánh; đơn chắc chắn còn hàng | Dùng để xác minh hoặc bù cho thông báo thiếu, qua cùng quy tắc ghi nhận |
| Dữ liệu đối soát hoặc khoản thực nhận được kiểm tra | Có thể xác nhận hoặc phát hiện chênh lệch của các giao dịch trong phạm vi dữ liệu đó | Đơn nào cũng tự khớp; tiền về gộp đồng nghĩa từng đơn khớp | Đối chiếu theo mã và khoản tiền, tạo xử lý ngoại lệ |
| Bản ghi đã tiếp nhận của cửa hàng | Cửa hàng đã ghi nhận chứng cứ và ra quyết định cho nghĩa vụ cụ thể | Bản ghi chắc chắn đúng nếu bước kiểm tra đầu vào sai | Là căn cứ hiển thị trạng thái và điều khiển đơn, có thể truy vết về nguồn |

Thông báo xác thực đúng nguồn là điều kiện cần nhưng chưa đủ. Một thông báo thật của nhà cung cấp vẫn có thể thuộc môi trường thử nghiệm, tài khoản nhận khác, loại tiền khác, đơn khác hoặc là lần gửi lại của một sự kiện đã ghi nhận.

### 3.2. Không dùng sự im lặng làm bằng chứng thất bại

Không nhận được thông báo trong một khoảng thời gian chỉ chứng minh rằng cửa hàng **chưa biết kết quả**. Không được tự đổi thành “không thu tiền”. Tương tự, trình duyệt báo lỗi có thể chỉ là lỗi quay về, không phải lỗi thu tiền.

Khi thiếu kết quả, hệ thống cần một trạng thái chờ xác minh và cách xử lý tiếp: truy vấn, nhận thông báo muộn, đối soát hoặc chuyển tra soát. Nếu chưa có căn cứ thu thì chưa giao theo điều kiện trả trước; nếu chưa có căn cứ không thu thì không khẳng định với khách rằng họ có thể trả lại mà chắc chắn không bị thu trùng.

### 3.3. Khi hai nguồn có vẻ mâu thuẫn

Trước hết kiểm tra chúng có đang nói về **cùng một nghiệp vụ** và **cùng một thời điểm/trạng thái** không. “Giữ hạn mức” và “đã thu” không phải hai câu trả lời mâu thuẫn cho cùng một câu hỏi. Một thông báo cũ `PENDING` đến sau kết quả `CAPTURED` cũng không tự chứng minh giao dịch quay lại chờ.

Nếu vẫn có mâu thuẫn thực sự, không chọn kết quả có lợi nhất rồi cho xuất hàng. Cần giữ nguyên chứng cứ, chặn quyết định chưa đủ căn cứ, truy vấn nguồn có thẩm quyền theo giao ước tích hợp và mở ngoại lệ. Trường hợp đã thu rồi bị đảo thu phải đi theo nghiệp vụ điều chỉnh tương ứng, không xóa dấu vết khoản thu cũ để làm như nó chưa từng xảy ra.

## 4. Viết hợp đồng xác nhận thu tiền ở mức nghiệp vụ

Một quy tắc “nhận callback thì cập nhật thành công” quá thiếu để nghiệm thu. BA cần chỉ rõ điều kiện để một kết quả trở thành **khoản thu được chấp nhận**, sau đó mới xét khoản thu đó có làm đơn đủ tiền hay không.

### 4.1. Các kiểm tra bắt buộc

| Nhóm kiểm tra | Câu hỏi nghiệp vụ | Nếu chưa đạt |
|---|---|---|
| Nguồn | Kết quả đến từ kênh máy chủ được chấp nhận và đã vượt kiểm tra xác thực, toàn vẹn theo tích hợp chưa? | Không dùng làm căn cứ cộng tiền |
| Phạm vi | Đúng môi trường thật, tài khoản nhận tiền và đơn vị bán liên quan không? | Cách ly để xác minh, không ghi nhận vào đơn |
| Định danh | Mã giao dịch có liên kết tới lần thử và nghĩa vụ thanh toán đã tạo không? | Không ghép theo tên khách hoặc số tiền giống nhau |
| Kết quả | Trạng thái có mang nghĩa đã thu theo phương thức đang dùng không? | Giữ mức chờ/giữ hạn mức/thất bại tương ứng |
| Tiền | Đúng loại tiền và số tiền của nghiệp vụ được yêu cầu không? | Ghi nhận chênh lệch để xử lý; không coi khớp đủ tiền |
| Tính duy nhất | Nghiệp vụ thu này đã được tiếp nhận hoặc phân bổ trước đó chưa? | Trả lại kết quả đã có, không tăng tổng thu |
| Điều kiện đơn | Đơn còn hiệu lực? Khoản thu được phân bổ tối đa bao nhiêu vào nghĩa vụ này? | Có thể phải giữ ngoại lệ hoặc hoàn, không tự phục hồi đơn |
| Tác động kế tiếp | Việc cộng khoản thu và đánh giá đủ tiền có được lưu nhất quán không? | Không để có “đủ tiền” mà mất chứng cứ hoặc phát hai lệnh giao |

Không “sửa hộ” một thông báo sai số tiền bằng cách thay số tiền thực thu thành số còn thiếu. Chẳng hạn cửa hàng yêu cầu lần thu 540.000 nhưng nguồn gửi kết quả 54.000: phải biết thực sự thu bao nhiêu và nguồn nào xác nhận, không được làm tròn thành 540.000 chỉ để đơn qua trạng thái.

### 4.2. Phân biệt bốn loại mã

| Loại mã | Ví dụ giả định | Vai trò |
|---|---|---|
| Mã đơn | DH-840 | Đối tượng mua hàng, chứa các dòng giá và điều kiện thực hiện |
| Mã nghĩa vụ thanh toán | NV-840-01 | Phiên bản số tiền cần đáp ứng cho đơn; ở đây là 840.000 |
| Mã nghiệp vụ thu tiền | THU-A, THU-B | Phân biệt hai lần thu thật có thể được cộng vào nghĩa vụ |
| Mã sự kiện/lần giao thông báo | EVT-B-1, EVT-B-2 | Theo dõi việc nguồn thông báo một nghiệp vụ; không phải tự thân một khoản thu mới |

Một số tích hợp có thêm mã yêu cầu chống lặp, mã phiên hoặc mã lần thử. BA cần xác định phạm vi và quan hệ của các mã đó với đối tác. Không mặc định mỗi mã sự kiện mới là một khoản thu mới; cũng không dùng mỗi mã đơn làm khóa chống lặp duy nhất vì một đơn có thể có nhiều khoản thu hợp lệ.

Ví dụ THU-B trị giá 540.000 có thể được phát hiện qua truy vấn trước, rồi nhận sự kiện EVT-B-1 và bản gửi lại EVT-B-2. Kết quả nghiệp vụ cuối cùng vẫn là **một khoản thu 540.000**. Ngược lại, THU-C là khoản thu thật khác do khách thanh toán lần nữa thì không được loại bỏ chỉ vì cùng đơn. Phải ghi nhận thực tế thu thêm và xử lý phần dư theo chính sách.

### 4.3. Diễn đạt quyết định không phụ thuộc giao diện

```text
Khi có một kết quả thanh toán:
  Xác minh nguồn và đối tượng giao dịch.
  Xác định ý nghĩa trạng thái theo phương thức đã cấu hình.
  Nếu chưa xác nhận được đã thu: cập nhật tình trạng xác minh, không cộng tiền.
  Nếu đã thu và đã ghi nhận nghiệp vụ này: không cộng lại.
  Nếu đã thu mới: lưu chứng cứ và kết quả kiểm tra tiền/liên kết.
  Chỉ phân bổ phần được phép cho nghĩa vụ hợp lệ của đơn.
  Đánh giá số còn thiếu, tình trạng đơn và điều kiện giữ hàng.
  Phát sinh tối đa một quyết định chuyển trạng thái cho cùng hiệu lực nghiệp vụ.
```

Đây là quy tắc đầu ra cần đảm bảo, không phải một thuật toán giao dịch cơ sở dữ liệu. Cách hiện thực có thể khác nhau, nhưng không được có khoảng hở để hai tiến trình cùng thấy “chưa ghi nhận” rồi cộng một khoản hai lần.

## 5. Tách trạng thái tiền, trạng thái đơn và trạng thái giữ hàng

Gộp mọi việc vào một trường `success=true/false` sẽ làm mất các tình huống quan trọng: tiền đã thu cho đơn đã hủy, đơn đang chờ tiền nhưng vẫn giữ hàng, hoặc đơn đã hoàn một phần nhưng phần còn lại vẫn hợp lệ.

| Trục trạng thái | Ví dụ trạng thái nghiệp vụ | Ý nghĩa với việc giao hàng |
|---|---|---|
| Lần thử thanh toán | Đang xử lý, đã giữ hạn mức, đã thu, thất bại, chưa rõ | Chưa tự quyết định cả đơn |
| Mức đáp ứng tiền của nghĩa vụ | Chưa có tiền, có một phần, đủ tiền, có tiền dư | Đủ tiền chỉ thỏa điều kiện tiền |
| Đơn hàng | Chờ thanh toán, đã xác nhận, đang thực hiện, đã hủy | Đơn đã hủy không tự mở lại vì có tiền đến |
| Giữ chỗ tồn | Còn hiệu lực, đã chuyển sang phân bổ thực hiện, đã giải phóng | Hết giữ chỗ phải đánh giá lại quyền lấy hàng |
| Hoàn tiền | Chưa yêu cầu, đã yêu cầu, đang xử lý, đã hoàn, lỗi cần xử lý | Theo dõi nghĩa vụ trả lại tiền, không xóa lịch sử thu |

```mermaid
flowchart TD
    A["Khách quay về hoặc hệ thống nhận tín hiệu"] --> B["Đọc hoặc xác minh kết quả phía máy chủ"]
    B --> C{"Có căn cứ đã thu hợp lệ?"}
    C -->|Chưa có| D["Chờ xác minh, không mở giao trả trước"]
    C -->|Có| E{"Khoản thu đã ghi nhận?"}
    E -->|Rồi| F["Trả lại kết quả hiện có, không cộng tiền"]
    E -->|Chưa| G["Ghi nhận khoản thu và đối chiếu nghĩa vụ"]
    G --> H{"Đơn còn hợp lệ và đủ điều kiện tiền, hàng?"}
    H -->|Có| I["Xác nhận theo chính sách, mở bước thực hiện một lần"]
    H -->|Thiếu tiền| J["Chờ phần còn lại trong hạn cho phép"]
    H -->|Đơn đã hủy hoặc không thể thực hiện| K["Xử lý ngoại lệ và nghĩa vụ hoàn"]
```

Sơ đồ không cho phép đi thẳng từ “khách quay về” tới “xác nhận đơn”. Cũng không cho phép bỏ qua khoản thu chỉ vì đơn đã hủy: tiền đã thu vẫn là sự kiện tài chính phải được giải quyết.

Ở các phương thức khác, ngưỡng xác nhận sẽ khác. Chẳng hạn một chính sách trả khi nhận hàng có thể cho phép xác nhận đơn mà chưa thu; trạng thái đúng vẫn là “chưa thu, thanh toán khi nhận”, không phải “đã thanh toán”. Với chính sách chỉ giữ hạn mức rồi thu khi giao, phải đặt tên rõ “đã giữ hạn mức” và quy định điều kiện tiếp theo. Bài toán DH-840 đang dùng chính sách **thu đủ trước khi giao**, không lấy ngoại lệ của phương thức khác để lách điều kiện này.

`CAPTURED` ở đây cũng không cam kết tiền đã được quyết toán vào tài khoản ngân hàng hay không bao giờ phát sinh tranh chấp. Điều kiện mở thực hiện đơn, đối soát tiền về và xử lý đảo thu là các quyết định liên quan nhưng không đồng nhất.

## 6. Từ khoản thu hợp lệ đến kết luận đơn đủ tiền

### 6.1. Neo số phải trả vào phiên bản đơn

Số phải trả phải xuất phát từ những dòng đơn đã chốt: số lượng, giá, phần giảm được phân bổ, phí và các khoản điều chỉnh được chấp thuận. Không lấy tổng tiền hiện tại của giỏ hàng đã bị khách sửa để kiểm tra giao dịch cũ.

Với DH-840:

```text
Tổng hàng trước giảm                       = 900.000
Giảm giá đã phân bổ                        =  90.000
Hàng sau giảm                             = 810.000
Phí vận chuyển                            =  30.000
Nghĩa vụ NV-840-01                         = 840.000

THU-A được chấp nhận và phân bổ            = 300.000
THU-B được chấp nhận và phân bổ            = 540.000
Tổng phân bổ đáp ứng nghĩa vụ              = 840.000
Số còn thiếu                              =       0
```

Trong phạm vi nghĩa vụ này:

```text
Còn thiếu = max(0, Số phải trả của nghĩa vụ - Tổng khoản thu được phân bổ hợp lệ)
```

Mỗi khoản thu chỉ được tính theo một định danh nghiệp vụ, không tính lại theo số thông báo. Không cộng giữ hạn mức và khoản thu từ chính hạn mức đó thành hai khoản tiền.

Nếu cho phép sửa đơn trong lúc thanh toán, cần kiểm soát phiên bản: giao dịch đang trả cho nghĩa vụ nào, số tiền nào, và phiên cũ còn được chấp nhận không. Ví dụ khách tăng thêm hàng khiến tổng mới là 1.128.000 thì khoản thu 840.000 không tự trở thành thanh toán đủ cho tổng mới. Cần quyết định giữ nghĩa vụ cũ, tạo nghĩa vụ bổ sung hay hủy luồng cũ theo chính sách; không âm thầm đổi mục tiêu đối chiếu.

### 6.2. Phân biệt thiếu tiền, tiền dư và phí nhà cung cấp

| Thực tế được xác minh | Kết luận cho DH-840 | Xử lý cần có |
|---|---|---|
| Chỉ THU-A 300.000 | Còn thiếu 540.000 | Chờ phần còn lại trong hạn; chưa giao theo chính sách trả trước |
| THU-A 300.000 và THU-B 540.000 | Đáp ứng đủ 840.000 | Tiếp tục kiểm tra đơn và hàng trước khi mở thực hiện |
| THU-B xuất hiện qua ba lần gửi thông báo | Vẫn chỉ có 540.000 từ THU-B | Không cộng 1.620.000 |
| Một khoản thu thật mới 840.000 xuất hiện sau khi đã đủ tiền | Tổng thu thực tế có thể thành 1.680.000 | Phân biệt hai giao dịch thật, không coi là bản tin trùng; phần dư 840.000 cần xử lý |
| Khách trả 840.000, nhà cung cấp ghi phí 8.400, tiền về ròng 831.600 | Khách đã trả đủ nếu 840.000 là khoản thu hợp lệ | Theo dõi phí riêng; không đòi khách trả thêm 8.400 |
| Có 840.000 nhưng sai loại tiền hoặc sai tài khoản nhận | Chưa đủ căn cứ đáp ứng NV-840-01 | Cách ly và tra soát, không cộng vào nghĩa vụ này |

Phí nhà cung cấp là ví dụ minh họa cách tách tổng thu và tiền quyết toán ròng. Không dùng số tiền thực nhận sau phí làm giá khách còn nợ, trừ khi chính sách phí đã được công bố và đưa vào nghĩa vụ của khách từ trước.

### 6.3. Một phần tiền không đồng nghĩa một phần hàng được giao

THU-A 300.000 không cho phép tự suy ra “đã trả xong một bình 288.000, còn 12.000 dùng trả phí”. Trong bài toán, tiền được phân bổ cho nghĩa vụ của cả đơn, không được khách lựa chọn thanh toán từng dòng. Muốn giao từng phần theo dòng phải có quy tắc riêng: dòng nào, số lượng nào, ưu đãi và phí vận chuyển được phân bổ ra sao, tồn giữ cho phần còn lại thế nào.

Không nên lấy phép chia tiền cho đơn giá để tự suy ra số lượng đã thanh toán. Với giỏ hàng có ưu đãi phân bổ, phí chung hoặc điều kiện theo tổng giỏ, phép chia đó dễ tạo quyền lợi sai.

## 7. Thiết kế luồng quay về mà không trao quyền quyết định cho trình duyệt

Luồng quay về giúp khách biết kết quả, nhưng khách có thể quay về nhiều lần, dùng nhiều thiết bị hoặc không quay về lần nào. Cửa hàng vẫn phải ghi nhận được khoản thu và giải quyết được đơn.

Một luồng nghiệp vụ phù hợp:

1. Cửa hàng tạo đơn và nghĩa vụ thanh toán từ ảnh chụp giỏ hàng đã chấp nhận; giữ chỗ từng dòng theo chính sách.
2. Cửa hàng tạo lần thử thanh toán, liên kết yêu cầu thu với nghĩa vụ và số tiền dự định thu.
3. Khách thực hiện thanh toán. Việc quay lại website chỉ là một kênh để hỏi tình trạng.
4. Trang kết quả đọc trạng thái mà phía cửa hàng đã xác minh. Nếu chưa có, hiển thị chờ và kích hoạt kiểm tra theo cơ chế được thiết kế, không tự gắn thành công từ URL.
5. Thông báo máy chủ hoặc truy vấn cập nhật bằng chứng qua cùng quy tắc chống ghi nhận trùng.
6. Khách có thể mở lại chi tiết đơn để xem kết quả; thông báo khách hàng được tạo từ kết quả đã ghi nhận, không phát từ lần tải trang.

| Điều cửa hàng đã biết | Hiển thị phù hợp | Không nên hiển thị |
|---|---|---|
| Chỉ biết phiên thanh toán được tạo | “Đã tạo yêu cầu thanh toán. Đơn chưa được xác nhận đã thu tiền.” | “Thanh toán thành công” |
| Kết quả chưa rõ | “Đang xác minh thanh toán. Bạn có thể xem lại tại đơn DH-840.” | “Thất bại, hãy trả lại ngay” |
| Đã thu 300.000 trong nghĩa vụ 840.000 | “Đã ghi nhận 300.000; còn cần thanh toán 540.000 trong thời hạn của đơn.” | “Đơn đã thanh toán xong” |
| Đã thu đủ, đơn còn hợp lệ, đang chốt điều kiện thực hiện | “Đã nhận đủ tiền. Đang xác nhận khả năng thực hiện đơn.” | “Chắc chắn giao” nếu chưa đủ điều kiện hàng |
| Đủ tiền và đủ điều kiện xác nhận | “Đơn đã được xác nhận, đã thanh toán 840.000.” | Thêm một thông báo thành công cho mỗi bản tin gửi lại |
| Tiền đã thu nhưng đơn đã hủy | “Đã ghi nhận khoản tiền cho đơn đã hủy; đang xử lý hoàn theo hồ sơ của đơn.” | “Không có giao dịch” hoặc tự khôi phục đơn |
| Hoàn đã được yêu cầu nhưng chưa xác nhận | “Đã yêu cầu hoàn 288.000, đang chờ kết quả.” | “Bạn đã nhận lại 288.000” |

Nếu cho khách thử lại khi kết quả cũ còn chưa rõ, cần đánh giá nguy cơ hai lần thu thật. Có thể phải xác minh lần cũ trước, hạn chế tạo lần thu mới hoặc cảnh báo rõ và có cơ chế xử lý thu dư. Chỉ dùng cùng khóa yêu cầu chống lặp ở phía cửa hàng chưa chắc đủ nếu thao tác mới đã tạo một nghiệp vụ khác ở phía nhà cung cấp; quan hệ này phải được xác định trong hợp đồng tích hợp.

Email, tin nhắn hoặc thông báo ứng dụng cũng phải theo một hiệu lực nghiệp vụ, không theo số lần callback hay số lần khách tải lại trang. Một khoản thu được xác nhận một lần không được tạo ba yêu cầu đóng gói.

## 8. Ví dụ hoàn chỉnh: xác nhận DH-840 khi kết quả đến nhiều lần

DH-840 còn trong hạn giữ chỗ, chưa bị hủy, cả hai dòng còn khả năng thực hiện. Các thời điểm dưới đây chỉ để mô tả trình tự của ca học tập.

| Thứ tự cửa hàng quan sát | Sự việc | Quyết định đúng | Tổng đã phân bổ | Còn thiếu |
|---:|---|---|---:|---:|
| 1 | Tạo NV-840-01 trị giá 840.000 | Chờ thanh toán, giữ hàng theo hạn | 0 | 840.000 |
| 2 | THU-A 300.000 được xác minh là `CAPTURED` | Ghi nhận một khoản thu; đơn có một phần tiền | 300.000 | 540.000 |
| 3 | Khách gửi yêu cầu THU-B 540.000, rồi trang quay về báo lỗi | Không kết luận thất bại; chờ kết quả THU-B | 300.000 | 540.000 |
| 4 | Thông báo hợp lệ của THU-B cho biết `CAPTURED` 540.000 | Ghi nhận THU-B, đủ tiền; kiểm tra đơn và hàng, xác nhận một lần | 840.000 | 0 |
| 5 | Khách mở lại trang, URL vẫn có `failed` từ lần quay về | Hiển thị kết quả hiện có của đơn, không hạ trạng thái | 840.000 | 0 |
| 6 | Nhà cung cấp gửi lại thông báo THU-B với một mã giao nhận khác | Nhận diện cùng nghiệp vụ thu, không cộng lại | 840.000 | 0 |
| 7 | Thông báo cũ THU-B `PENDING` đến muộn | Lưu dấu vết nhưng không làm khoản đã thu quay lại chờ | 840.000 | 0 |
| 8 | Tác vụ truy vấn cũng xác nhận THU-B đã thu | Bổ sung/đối chiếu bằng chứng cho cùng THU-B, không tạo khoản thứ ba | 840.000 | 0 |

Kết quả cần quan sát đồng thời:

- Có đúng hai nghiệp vụ thu được ghi nhận: THU-A 300.000, THU-B 540.000.
- Chỉ một hiệu lực xác nhận đủ tiền cho NV-840-01; không phát lại yêu cầu giao vì sự kiện trùng.
- Dòng L1 vẫn là hai bình với giá sau giảm 576.000, L2 là một túi 234.000, phí 30.000. Không tính lại giá từ giỏ hàng khi khách quay lại.
- Không có yêu cầu khách trả thêm chỉ vì URL báo lỗi.
- Có thể truy từ quyết định “đã xác nhận” về hai khoản thu và bằng chứng tương ứng, kể cả khi trang khách chưa từng tải lại.

Đối với THU-B, kết quả `PENDING` cũ không được ghi đè `CAPTURED` chỉ vì nó tới sau. Nhưng quy tắc này không có nghĩa bỏ qua mọi sự kiện mới mang ý nghĩa xấu. Một sự kiện đảo thu hoặc hoàn có định danh, nguồn và ý nghĩa hợp lệ phải đi theo nghiệp vụ riêng. “Không lùi trạng thái do tin cũ” khác với “không bao giờ xử lý biến động tiền sau khi đã thu”.

### 8.1. Sản phẩm bàn giao: hồ sơ quyết định đầu-cuối

Bảng sau là đầu ra nghiệp vụ cần đối chiếu sau diễn biến trên và nhánh trả một bình hợp lệ sau giao. Mỗi dòng là một kết quả phải quan sát được, không phải nhãn thành công do trang khách tự đặt.

| Thành phần hồ sơ DH-840 | Giá trị/kết quả nghiệm thu |
|---|---|
| Nghĩa vụ được đáp ứng | NV-840-01, VND, 840.000; ảnh chụp L1 576.000 + L2 234.000 + phí 30.000 |
| Bằng chứng thu chấp nhận | THU-A 300.000 và THU-B 540.000, đã qua kiểm tra nguồn, liên kết và tiền; các bản tin/truy vấn cùng THU-B liên kết vào cùng nghiệp vụ |
| Sau lần thu đầu | Đã thu 300.000, thiếu 540.000; chưa mở giao; giữ đúng số lượng L1 = 2 và L2 = 1 trong hạn |
| Sau lần thu thứ hai | Đã thu và phân bổ 840.000, thiếu 0, dư 0; đơn còn hiệu lực và hàng được bảo đảm |
| Quyết định thực hiện | Một hiệu lực xác nhận đơn; quyền giữ L1 = 2, L2 = 1 chuyển sang thực hiện, không tiếp tục bị tiến trình hết hạn giải phóng |
| Đối chiếu giao hàng | Một yêu cầu giao cho các dòng đã xác nhận; trong ca này giao đủ hai bình và một túi, không phát thêm yêu cầu vì khách tải lại trang |
| Nhánh trả hàng sau giao | Chấp thuận trả một bình L1; một hồ sơ hoàn 288.000; lúc mới yêu cầu chưa tính là đã hoàn |
| Khi nguồn xác nhận hoàn hoàn tất | Thu lịch sử 840.000, hoàn hoàn tất 288.000, thu ròng 552.000; một bình L1 và một túi L2 được giữ lại, phí 30.000 không hoàn; bản tin hoàn lặp không đổi tổng |

### 8.2. Vì sao chọn các quyết định này?

1. **Neo vào nghĩa vụ NV-840-01 và giá từng dòng:** giỏ mới hoặc giá niêm yết thay đổi không làm một khoản thu cũ bị coi thiếu. Cùng ảnh chụp giá đó giải thích được cả 840.000 lúc trả và 288.000 lúc trả một bình.
2. **Nhận diện ở cấp nghiệp vụ thu thay vì trang hoặc bản tin:** THU-B được tìm thấy bằng nhiều kênh vẫn chỉ đóng góp 540.000. Nhờ vậy tổng tiền và hiệu lực mở thực hiện đều không bị nhân đôi.
3. **Tách đủ tiền khỏi quyền thực hiện:** bằng chứng thu không thể giành lại tồn đã giải phóng. Nếu xác nhận đã thắng hợp lệ, tiến trình hết hạn cũng không được giải phóng tiếp cùng quyền giữ hàng.
4. **Ghi hoàn như một nghiệp vụ mới:** trả một bình không xóa thực tế đã thu đủ. Liên kết hồ sơ hoàn với một đơn vị của L1 ngăn vừa hoàn hai lần vừa tạo nợ giả cho phần đã trả.

**Nhánh ngoại lệ trước giao:** Nếu hủy đã được chốt trước khi áp dụng THU-B và tồn đã giải phóng, vẫn lưu THU-A + THU-B = 840.000 đã thu, giữ đơn hủy và tạo nghĩa vụ hoàn toàn bộ 840.000 theo chính sách của ca này. Không áp dụng đồng thời nhánh trả sau giao 288.000: hai nhánh là các kết cục thay thế, không phải hai khoản hoàn được cộng cho cùng diễn biến.

## 9. Khi tiền và tồn kho gặp nhau ở thời điểm hết hạn

Khó khăn nhất không nằm ở chữ “thành công” mà ở quyền lợi phát sinh khi nhiều quá trình cùng chạy. Giữ hàng có thể hết hạn trong lúc kết quả thanh toán đang đi tới cửa hàng.

Xét ca **độc lập** DH-CUOI, không cộng số tiền vào DH-840:

- Đơn có một sản phẩm cuối, tổng phải trả 420.000; thời hạn giữ chỗ kết thúc lúc 14:05:00.
- Chính sách giả định: khi hủy do hết hạn được chốt và tồn đã giải phóng, không tự phục hồi đơn. Khoản thu phát hiện sau đó được xử lý hoàn nếu không có phương án khác được khách chấp nhận.
- Nguồn thanh toán ghi nhận đã thu 420.000 lúc 14:04:59, nhưng cửa hàng chỉ nhận và xác minh kết quả lúc 14:05:20.
- Lúc 14:05:00, tiến trình hết hạn đã chốt hủy và giải phóng một sản phẩm. Lúc 14:05:02, sản phẩm được giữ hợp lệ cho một đơn khác.

Kết luận đúng không phải “thanh toán trước hạn nên tự lấy lại sản phẩm”. Có hai sự thật cần giữ đồng thời: **đã thu 420.000** và **DH-CUOI không còn quyền giữ sản phẩm** theo quyết định đã chốt. Cửa hàng cần ghi nhận tiền, giữ trạng thái hủy, tạo nghĩa vụ hoàn 420.000 theo chính sách và không chiếm phần hàng của đơn sau.

| Tình trạng tại lúc áp dụng kết quả | Quyết định tiền | Quyết định đơn/hàng |
|---|---|---|
| Đơn còn hợp lệ, giữ chỗ còn hiệu lực, kết quả đáp ứng điều kiện thanh toán | Ghi nhận thu | Có thể chốt xác nhận theo chính sách |
| Đơn đã hủy, tồn đã giải phóng | Vẫn ghi nhận thu thật | Không tự khôi phục; xử lý hoàn/ngoại lệ |
| Chưa rõ tiến trình hủy hay xác nhận đã thắng | Lưu kết quả và phân xử nhất quán | Không để cả hai cùng tạo tác động cuối mâu thuẫn |
| Đơn đã xác nhận trước khi tiến trình hết hạn kiểm tra | Không tạo thêm khoản thu | Tiến trình hết hạn không được giải phóng phần hàng đã chuyển sang thực hiện |

BA cần chốt **điểm phân xử** giữa xác nhận thanh toán và hủy do hết hạn, không chỉ viết “kiểm tra tồn”. Kết quả được chấp nhận phải nhất quán: hoặc đơn được xác nhận và quyền giữ hàng chuyển tiếp hợp lệ, hoặc đơn bị hủy và tiền đến sau được xử lý; không được vừa giao hàng vừa hoàn toàn bộ chỉ vì hai tiến trình chạy song song.

Nếu doanh nghiệp muốn bảo đảm cho mọi khoản thu xảy ra trước hạn tại nhà cung cấp, phải thiết kế chính sách giữ chỗ và khoảng đệm xác minh tương ứng, thay vì hứa như vậy trên màn hình nhưng giải phóng tồn ngay. Sự khác nhau giữa thời điểm nhà cung cấp thu và thời điểm cửa hàng biết phải được đưa vào quyết định sản phẩm, không để phát sinh như một bất ngờ sau triển khai.

## 10. Đối soát, sai lệch và hoàn tiền mà không viết lại lịch sử

### 10.1. Bù cho thông báo thiếu

Thông báo máy chủ không phải con đường duy nhất để cửa hàng biết kết quả. Với một lần thử chưa rõ, kết quả truy vấn hoặc dữ liệu đối soát có thể giúp xác định khoản đã thu. Khi dùng nguồn khác, vẫn đi qua cùng quy tắc liên kết và chống ghi nhận trùng.

Ví dụ THU-B đã được ghi nhận từ truy vấn. Hôm sau dữ liệu đối soát chứa THU-B 540.000 thì đó là bằng chứng đối chiếu cho cùng khoản thu, không phải lý do cộng thêm 540.000. Ngược lại, nguồn đối soát có một khoản thu thật khác THU-C mà cửa hàng chưa biết thì phải tạo ngoại lệ để xác định liên kết và nghĩa vụ xử lý, không gán thành bản tin trùng theo mã đơn.

| Sai lệch | Cần kiểm tra | Hành động tránh gây thiệt hại |
|---|---|---|
| Nguồn cho biết đã thu, cửa hàng chưa có khoản thu | Mã thu, tài khoản nhận, tiền, đơn/lần thử, dấu vết tiếp nhận | Bổ sung qua quy tắc ghi nhận; kiểm tra đơn còn thực hiện được không |
| Cửa hàng ghi đã thu, nguồn hiện chưa xác nhận được | Có đang truy vấn đúng nghiệp vụ, đúng môi trường và đúng ý nghĩa trạng thái không? | Không tự xóa khoản thu; mở tra soát và chặn bước chưa đủ căn cứ |
| Có tiền nhưng không ghép được đơn | Mã liên kết bị thiếu/sai, giao dịch ngoài luồng, khoản đã dùng cho đơn khác | Giữ khoản chờ phân bổ, không ghép đại theo số tiền |
| Đã đủ tiền nhưng có khoản thu thật bổ sung | Hai mã nghiệp vụ khác nhau hay cùng khoản bị phát hiện hai lần? | Nếu thật sự thu dư, tạo xử lý trả lại phần dư, không tăng giá đơn |
| Số tiền quyết toán thấp hơn khoản khách đã trả | Phí, điều chỉnh, thời kỳ quyết toán và dữ liệu chi tiết | Tách chênh lệch vận hành khỏi công nợ của khách |
| Khách gửi ảnh chuyển khoản nhưng chưa có bằng chứng phía nhận | Đúng tài khoản nhận, nội dung và giao dịch vào tương ứng chưa? | Tra soát, không đổi thành đã thu chỉ theo ảnh |

Không đặt một thời gian chờ chung rồi coi mọi trường hợp quá hạn là thất bại tài chính. Thời hạn giữ hàng, thời hạn chờ kết quả và lịch xử lý tra soát có thể khác nhau. Mỗi mốc cần hậu quả riêng: hủy quyền giữ chỗ không đồng nghĩa khẳng định không có tiền đã thu.

### 10.2. Trả một phần đơn sau khi đã thu đủ

Quay lại DH-840 đã thu 840.000, giao theo đơn hợp lệ. Khách trả một trong hai bình của L1 và đủ điều kiện hoàn theo chính sách đã nêu:

```text
Khoản thu lịch sử                          = 840.000
Giá một bình sau giảm                      = 288.000
Hoàn được chấp thuận cho một bình          = 288.000
Tổng thực thu ròng sau khi hoàn thành      = 552.000

Hàng giữ lại: một bình                     = 288.000
Hàng giữ lại: một túi                      = 234.000
Phí vận chuyển không hoàn                  =  30.000
Tổng giá trị còn lại                       = 552.000
```

Khi hồ sơ hoàn mới ở trạng thái “đã yêu cầu”, chưa được ghi rằng 288.000 đã hoàn thành. Khi xác nhận hoàn thành tới, ghi nhận một nghiệp vụ hoàn 288.000, liên kết với khoản thu gốc theo khả năng và giới hạn của phương thức; bản tin hoàn gửi lại cũng không được trừ hai lần.

Không chuyển đơn trở về “chưa thanh toán” vì lấy 552.000 so với nghĩa vụ ban đầu 840.000. Lịch sử đúng là đã thu đủ 840.000, có điều chỉnh hợp lệ do trả hàng và đã hoàn 288.000. Quyền hoàn và số lượng đã trả phải neo vào dòng L1, không dùng tổng tiền ròng để tự suy ra một món khác đã trả.

Trong tình huống này chưa hoàn khoản nào trước đó và không có khoản đang hoàn khác. Với ca thật, mức còn được hoàn phải trừ cả phần đã hoàn và phần đã cam kết/đang xử lý theo quy tắc ngăn hoàn trùng. Không cho hai nhân viên cùng tạo hai yêu cầu hoàn 288.000 cho cùng một bình rồi hy vọng đối soát phát hiện sau.

## 11. Tiêu chí nghiệm thu bằng hành vi quan sát được

Các tiêu chí dưới đây áp dụng chính sách trả trước của bài. Mỗi ca kiểm tra không chỉ nhìn giao diện mà còn kiểm tra khoản thu được ghi nhận, trạng thái đơn, số lượng giữ chỗ và tác động thực hiện/hoàn.

### AC-01. URL báo thành công nhưng chưa có bằng chứng thu

**Cho trước** DH-840 chưa ghi nhận khoản thu nào và trình duyệt quay về với nhãn thành công. **Khi** khách mở kết quả. **Thì** tổng đã thu vẫn là 0, đơn chưa được đánh dấu đủ tiền, không có lệnh giao; màn hình hiển thị chờ xác minh hoặc trạng thái hiện có, không dùng tham số URL để xác nhận thu.

### AC-02. Trang khách lỗi nhưng nguồn xác nhận thu đủ

**Cho trước** đơn còn hợp lệ và các dòng còn đủ điều kiện giữ hàng. **Khi** khoản thu hợp lệ 840.000 được xác minh, dù khách đã đóng trang hoặc thấy lỗi quay về. **Thì** cửa hàng ghi nhận một khoản thu 840.000, chốt điều kiện tiền và xác nhận đơn theo quy tắc hàng; khách xem lại thấy kết quả đúng mà không phải thanh toán thêm.

### AC-03. Bản tin gửi lại không nhân đôi tiền hoặc giao hàng

**Cho trước** THU-B 540.000 đã được ghi nhận cho DH-840 sau THU-A 300.000. **Khi** nhận lại kết quả THU-B qua callback hoặc truy vấn, kể cả mã giao nhận khác nhau. **Thì** tổng phân bổ vẫn là 840.000, chỉ có hai nghiệp vụ thu thật, không phát thêm hiệu lực xác nhận hay yêu cầu đóng gói.

### AC-04. Hai nguồn cùng phát hiện một khoản thu

**Cho trước** callback và tác vụ truy vấn có thể cùng xử lý THU-B. **Khi** cả hai cùng đưa kết quả hợp lệ vào hệ thống. **Thì** kết quả cuối chỉ ghi nhận THU-B một lần; không có thời điểm đầu ra nghiệp vụ cho phép cộng 540.000 hai lần hoặc tạo hai quyết định thực hiện đơn.

### AC-05. Chỉ giữ hạn mức hoặc chỉ nhận yêu cầu

**Cho trước** lần thử có phản hồi `AUTHORIZED`, hoặc chỉ phản hồi yêu cầu đã được nhận. **Khi** trạng thái được áp dụng. **Thì** không tính thành khoản đã thu theo chính sách DH-840, không hiển thị đã thanh toán đủ và không mở giao theo điều kiện trả trước.

### AC-06. Có tiền một phần

**Cho trước** chỉ THU-A 300.000 được xác minh và đơn còn trong hạn. **Khi** đánh giá nghĩa vụ. **Thì** số còn thiếu là 540.000; không tự giao một bình, không áp lại ưu đãi theo số đã trả, không đánh dấu cả đơn thành công. Trạng thái giữ chỗ tiếp tục theo hạn đã công bố, không được kéo dài vô hạn ngầm định.

### AC-07. Sai liên kết, sai loại tiền hoặc sai số tiền dự kiến

**Cho trước** có một thông báo thật nhưng thuộc tài khoản nhận khác, giao dịch không liên kết với nghĩa vụ, sai loại tiền hoặc số tiền không khớp yêu cầu thu. **Khi** cửa hàng xử lý. **Thì** không tự ghi “khớp đủ tiền” cho DH-840; có trạng thái/ngoại lệ truy vết được để xác minh thực tế. Không sửa số tiền nguồn nhằm làm khớp tổng đơn.

### AC-08. Sự kiện cũ đến sau kết quả đã thu

**Cho trước** THU-B đã xác nhận `CAPTURED`. **Khi** nhận sự kiện `PENDING` cũ của cùng nghiệp vụ. **Thì** không hạ khoản thu về chờ và không đòi khách trả lại. Dấu vết cho thấy sự kiện không làm đổi hiệu lực; một nghiệp vụ đảo thu hợp lệ, nếu có, phải được xử lý riêng chứ không bị quy tắc này loại bỏ.

### AC-09. Thu tiền và hủy do hết hạn cùng cạnh tranh

**Cho trước** DH-CUOI có một sản phẩm cuối và tiến trình hủy đang cạnh tranh với xử lý thanh toán. **Khi** hai luồng hoàn tất. **Thì** không thể đồng thời tồn tại quyết định giao theo DH-CUOI và một quyết định giải phóng cùng quyền giữ hàng cho đơn khác. Nếu hủy đã chốt và hàng đã giải phóng, khoản thu tới sau được ghi nhận và xử lý hoàn/ngoại lệ, không tự hồi sinh đơn.

### AC-10. Khách thanh toán thật lần thứ hai

**Cho trước** DH-840 đã được đáp ứng đủ 840.000. **Khi** một mã nghiệp vụ thu thật khác thêm 840.000 được xác minh cho lần thử khác của cùng đơn. **Thì** không gọi nó là bản tin trùng để bỏ qua tiền thực; xác định 840.000 thu dư, không giao gấp đôi và tạo hồ sơ xử lý phần dư theo chính sách.

### AC-11. Hoàn một phần và thông báo hoàn trùng

**Cho trước** DH-840 đã thu đủ và chấp thuận trả một bình L1 với mức hoàn 288.000. **Khi** một nghiệp vụ hoàn 288.000 được xác nhận rồi kết quả được gửi lại. **Thì** tổng hoàn thành vẫn là 288.000, thu ròng 552.000; số lượng trả của L1 là một, không tăng thành hai; lịch sử thu đủ không bị xóa.

### AC-12. Giá và ưu đãi thay đổi sau khi đặt

**Cho trước** DH-840 có nghĩa vụ 840.000 đã chốt, sau đó giá niêm yết hoặc ưu đãi của giỏ mới thay đổi. **Khi** kết quả thu cho NV-840-01 được xử lý. **Thì** đối chiếu với 840.000 của phiên bản đơn đó, không lấy giá giỏ mới; thay đổi đơn hợp lệ phải có điều chỉnh nghĩa vụ rõ ràng, không cập nhật âm thầm.

### AC-13. Khoản thu được tìm thấy qua đối soát sau hủy

**Cho trước** đơn đã hủy và trước đó cửa hàng chưa có kết quả thu. **Khi** dữ liệu đối soát xác nhận một khoản đã thu đúng đơn. **Thì** hệ thống ghi nhận khoản thu một lần và chuyển xử lý nghĩa vụ hoàn; không đổi thành giao chỉ vì nay biết có tiền, không bỏ qua vì đơn đã đóng.

### AC-14. Tiền về ròng sau phí

**Cho trước** khoản thu hợp lệ của khách là 840.000 và phí nhà cung cấp là 8.400 theo dữ liệu đối soát của ca này. **Khi** nhận số quyết toán ròng 831.600. **Thì** không tạo khoản khách còn thiếu 8.400; phí được theo dõi riêng, còn tình trạng đáp ứng tiền của đơn vẫn căn cứ khoản thu hợp lệ 840.000.

## 12. Gói thông tin BA cần bàn giao cho nhóm thực hiện và vận hành

Không cần chép toàn bộ dữ liệu kỹ thuật của nhà cung cấp vào màn hình đơn hàng. Cần đủ thông tin để cùng một sự việc không bị hai nhóm hiểu thành hai kết quả khác nhau.

### 12.1. Bảng quyết định tối thiểu

| Căn cứ đã xác minh | Đơn/giữ hàng | Kết luận về tiền | Quyết định kế tiếp |
|---|---|---|---|
| Chưa có kết quả cuối | Còn hợp lệ | Chưa rõ, chưa được tính đủ | Chờ/xác minh; giữ hàng theo chính sách, chưa giao trả trước |
| Đã giữ hạn mức, chưa thu | Còn hợp lệ | Không phải đã thu trong chính sách này | Theo dõi bước thu; không đổi tên thành đã thanh toán |
| Khoản thu hợp lệ, tổng còn thiếu | Còn hợp lệ | Có một phần tiền | Thông báo còn thiếu, tiếp tục trong hạn được phép |
| Khoản thu hợp lệ, đủ tiền | Còn hợp lệ, hàng được bảo đảm | Đủ điều kiện tiền | Xác nhận đơn và mở thực hiện một lần |
| Khoản thu hợp lệ, đủ tiền | Đã hủy/không còn quyền giữ hàng | Tiền đã thu, đơn không được thực hiện | Xử lý hoàn hoặc phương án khác có chấp thuận phù hợp |
| Cùng khoản thu đã ghi nhận | Bất kỳ | Không có tiền mới | Trả kết quả hiện có, không tạo tác động lặp |
| Khoản thu thật mới vượt nghĩa vụ | Bất kỳ | Có tiền dư cần giải quyết | Không tăng giá hay số lượng giao; tạo xử lý phần dư |
| Sai liên kết hoặc bằng chứng chưa đạt | Bất kỳ | Chưa đủ căn cứ phân bổ cho đơn | Cách ly, xác minh, không mở giao theo kết quả đó |

### 12.2. Dữ liệu giúp truy ngược một quyết định

| Nhóm thông tin | Nội dung cần thống nhất | Vì sao cần |
|---|---|---|
| Nghĩa vụ đơn | Mã đơn, mã nghĩa vụ/phiên bản, từng dòng, tiền giảm phân bổ, phí, số phải trả | Biết khoản tiền đang đáp ứng giá trị và quyền lợi nào |
| Liên kết thu | Mã lần thử, mã yêu cầu, mã nghiệp vụ thu phía nguồn, tài khoản nhận, môi trường | Phân biệt gửi lại với trả thêm thật, tránh ghép nhầm |
| Chứng cứ kết quả | Kênh nhận, trạng thái gốc và nghĩa đã ánh xạ, số tiền/loại tiền, kết quả kiểm tra nguồn | Chứng minh lý do được hoặc không được công nhận |
| Thời điểm | Thời điểm nghiệp vụ ở nguồn, thời điểm tiếp nhận, thời điểm áp dụng quyết định | Giải thích thông báo muộn và cạnh tranh với hết hạn |
| Tác động nghiệp vụ | Số tiền được phân bổ, còn thiếu/dư, trạng thái đơn trước-sau, hiệu lực giữ hàng | Kiểm tra đúng cả tiền lẫn hàng |
| Ngoại lệ/hoàn | Lý do, khoản thu liên quan, số tiền được chấp thuận/đang hoàn/đã hoàn, dòng trả | Không mất nghĩa vụ khi đóng đơn, không hoàn trùng |

Thông tin hiển thị cho hỗ trợ khách hàng nên đủ để trả lời “đã thu chưa, còn thiếu không, đơn có thực hiện không, khoản hoàn tới đâu”, nhưng không phơi bày thông tin thanh toán nhạy cảm hay nguyên văn dữ liệu xác thực. Không cần thu thập thêm ảnh tài khoản hoặc chi tiết thanh toán của khách nếu có thể tra theo mã và chứng cứ sẵn có.

### 12.3. Quyết định vận hành thủ công cũng phải có căn cứ

Nhân viên không nên có nút “đánh dấu đã trả” chỉ cần nhìn ảnh của khách. Nếu cho phép ghi nhận thu thủ công, phải xác định loại chứng cứ phía nhận được chấp nhận, quyền phê duyệt, cách ghi số tiền/mã tham chiếu, việc ngăn một khoản dùng cho nhiều đơn và dấu vết quyết định. Người xử lý cần biết khi nào phải tra soát thay vì mở giao.

Các câu hỏi cần chốt trước nghiệm thu:

- Trạng thái nào của từng phương thức được coi là đã thu? Trạng thái nào chỉ là chờ hoặc giữ hạn mức?
- Khi URL, callback, truy vấn và đối soát khác nhau, nguồn nào trả lời câu hỏi nào, ai xử lý mâu thuẫn thực sự?
- Một khoản thu duy nhất được nhận diện thế nào khi được tìm thấy qua nhiều kênh?
- Đơn được phép nhận nhiều khoản thu không? Nếu chỉ một khoản được yêu cầu mà thực tế có hai khoản, ai giải quyết phần dư?
- Hết hạn giữ hàng có chấm dứt quyền thực hiện đơn không? Kết quả đến muộn được xử lý ra sao, khách được thông báo điều gì?
- Phần tiền và phần hàng có thể tách theo dòng không? Nếu không, giao diện có ngăn suy diễn thanh toán một phần thành giao một phần không?
- Chỉ số “thanh toán thành công” đang đếm nghiệp vụ thu, đơn đủ tiền hay lần tải trang? Ba số đó không thể dùng thay nhau.

## Lỗi thường gặp và cách sửa

| Sai lầm | Dấu hiệu trong đặc tả hoặc kiểm thử | Nguyên nhân/hệ quả | Cách sửa đúng trọng tâm |
|---|---|---|---|
| Lấy URL làm bằng chứng thu | `success=1` làm đơn thành đã thanh toán | Nhầm điều hướng với kết quả tiền; có thể giao khi chưa thu | Trang chỉ đọc kết quả phía cửa hàng; xác minh từ kênh có thẩm quyền |
| Lấy ảnh khách gửi làm quyền giao | Nhân viên bấm xác nhận chỉ vì có ảnh | Ảnh không chứng minh đúng khoản nhận và có thể đã dùng cho đơn khác | Tra soát khoản nhận tương ứng, quy định chứng cứ và quyền ghi nhận thủ công |
| Gọi nhận yêu cầu là thu thành công | Phản hồi tạo phiên mở luôn lệnh kho | Nhầm yêu cầu được nhận hoặc giữ hạn mức với khoản đã thu | Ánh xạ đúng trạng thái tạo/chờ/giữ hạn mức/đã thu |
| Dùng tổng tiền mà không kiểm tra liên kết | Khoản tiền giống số phải trả được ghép vào đơn đang chờ | Hai đơn có thể cùng giá; tiền bị phân bổ sai khách hoặc sai nghĩa vụ | Xác minh mã nghiệp vụ, nghĩa vụ và tài khoản nhận |
| Chống trùng theo mã sự kiện duy nhất | Sự kiện mới về cùng THU-B lại tăng tiền | Một khoản có thể xuất hiện bằng nhiều sự kiện/kênh; tổng thu bị tăng giả | Chống ghi nhận lặp ở cấp nghiệp vụ thu, không chỉ cấp giao bản tin |
| Chống trùng theo mỗi mã đơn | Khoản thu thật thứ hai bị bỏ qua | Một đơn được phép nhận nhiều khoản; mất dấu tiền đã thu và nghĩa vụ hoàn dư | Phân biệt nhiều khoản thu và tiền dư của một đơn |
| Cho tin tới sau luôn thắng | `PENDING` cũ hạ một khoản đã thu | Thứ tự nhận không phải thứ tự nghiệp vụ; có thể đòi khách trả lại | Dùng ý nghĩa, quan hệ và trật tự nghiệp vụ; giữ riêng biến động đảo thu |
| Hết chờ nghĩa là không có tiền | Đơn hủy làm mất việc tìm khoản thu muộn | Hết hạn hàng bị dùng làm kết luận tài chính, bỏ sót tiền phải hoàn | Tách hết hạn quyền giữ hàng khỏi kết luận tài chính |
| Có tiền là có quyền lấy hàng | Callback phục hồi đơn đã hủy, chiếm sản phẩm của đơn khác | Bỏ qua điểm phân xử xác nhận-hủy; hứa bán sản phẩm cuối cho hai khách | Phân xử xác nhận-hủy nhất quán, có luồng tiền đến muộn |
| Đã trả một phần thì tự giao món rẻ nhất | 300.000 được diễn giải thành một bình và một phần phí | Tự chia tiền làm sai chính sách ưu đãi, phí và quyền giao theo dòng | Chỉ giao phần được chính sách theo dòng cho phép, không tự chia tiền |
| Hoàn tiền bằng cách xóa khoản thu | Sau trả hàng, đơn bị coi chưa từng trả đủ | Mất lịch sử tài chính và có thể tạo công nợ giả cho khách | Giữ lịch sử thu và ghi nghiệp vụ hoàn/điều chỉnh liên kết dòng |
| Cộng phí nhà cung cấp vào nợ khách sau thu | Tiền về ròng 831.600 làm khách nợ 8.400 | Nhầm chi phí cửa hàng với nghĩa vụ đã chốt của khách | Tách nghĩa vụ khách, phí và tiền quyết toán |
| Bản tin trùng tạo tác động vận hành trùng | Tiền không tăng nhưng kho nhận hai yêu cầu giao | Chỉ chống lặp số tiền, bỏ qua lệnh kho và thông báo phát sinh | Nghiệm thu cả tính duy nhất của tác động xác nhận và thực hiện |
| Đánh giá lại giá trên giỏ hiện tại | Callback dùng giá hoặc mã giảm mới | Giỏ đã thay đổi làm sai mức đủ tiền và căn cứ hoàn theo dòng | Neo vào ảnh chụp và phiên bản nghĩa vụ của đơn đã chấp nhận |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập, không cộng dồn số tiền hoặc tồn giữa các bài. Hãy viết quyết định trước khi mở phần gợi ý. Không chỉ trả lời “thành công/thất bại”; phải nêu căn cứ, số tiền được công nhận, trạng thái đơn/hàng và việc cần làm tiếp.

### Bài 1. Ba màn hình nói ba điều khác nhau

Đơn BT-1 có một dòng hàng, hai sản phẩm giá 225.000 mỗi sản phẩm, không ưu đãi, phí vận chuyển 20.000; tổng 470.000. Đơn còn hạn và giữ đủ hai sản phẩm. Trình duyệt quay về có nhãn thành công. Phía máy chủ mới có một lần thử với trạng thái `AUTHORIZED` 470.000; theo chính sách bài này chỉ `CAPTURED` mới là đã thu. Một nhân viên đề nghị giao vì khách cũng gửi ảnh trừ tiền.

Yêu cầu:

1. Xác định điều gì đã biết chắc, điều gì chưa có căn cứ.
2. Đề xuất câu hiển thị cho khách và quyết định giao hàng.
3. Nêu một kết quả mới đủ để thay đổi quyết định tiền, và các điều kiện còn phải kiểm tra trước khi giao.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Tổng nghĩa vụ là 2 × 225.000 + 20.000 = 470.000. Có bằng chứng giữ hạn mức theo trạng thái đã cho, chưa có khoản thu được công nhận. Tổng đã thu dùng đáp ứng nghĩa vụ vẫn là 0; không cộng ảnh khách gửi thành một khoản thu khác.

Có thể hiển thị “Thanh toán đang được xác nhận; đơn chưa được xác nhận đã thu tiền”. Chưa giao theo chính sách trả trước. Vẫn quản lý hai sản phẩm theo hạn giữ chỗ, không tự kéo dài vô hạn.

Một kết quả `CAPTURED` hợp lệ cho đúng nghiệp vụ, đúng tài khoản nhận, loại tiền và 470.000 có thể làm thỏa điều kiện tiền. Trước khi mở thực hiện còn phải kiểm tra chưa ghi nhận trùng, đơn vẫn còn hiệu lực và quyền giữ hàng hợp lệ. Không chỉ đổi cách viết của trạng thái `AUTHORIZED` thành “thành công”.

</details>

### Bài 2. Một khoản được thấy nhiều lần và một khoản thu thêm thật

Đơn BT-2 có nghĩa vụ 600.000, còn hiệu lực và đủ hàng. Chính sách cho cộng nhiều khoản thu hợp lệ. Trình tự quan sát:

1. Truy vấn xác nhận THU-X đã thu 200.000, cửa hàng đã ghi nhận.
2. Callback hợp lệ báo cùng THU-X 200.000 với mã sự kiện mới.
3. Callback xác nhận THU-Y 400.000, đúng liên kết và đã thu.
4. Bản tin `PENDING` cũ của THU-Y đến sau.
5. Một lần thử mới tạo THU-Z khác hẳn, được xác nhận đã thu thật 600.000 cho cùng đơn.

Yêu cầu: lập tổng tiền sau từng bước, chỉ rõ thời điểm đủ tiền, thời điểm xuất hiện tiền dư và số hiệu lực giao tối đa. Đừng loại THU-Z chỉ vì nó có cùng mã đơn.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Sau bước 1: thu hợp lệ 200.000, còn thiếu 400.000. Bước 2 không đổi vì cùng THU-X. Sau bước 3: tổng thu 600.000, đủ tiền; có thể xác nhận nếu điều kiện đơn/hàng còn đúng. Bước 4 không làm mất khoản THU-Y đã thu.

Sau bước 5, tổng thu thật là 1.200.000 từ ba nghiệp vụ: X 200.000, Y 400.000, Z 600.000. Nghĩa vụ vẫn chỉ 600.000, vì vậy có 600.000 dư cần xử lý trả lại theo chính sách. Không gọi Z là bản tin trùng; không tăng giá trị đơn và không giao thêm hàng. Hiệu lực mở thực hiện cho cùng đơn là một, không phải số khoản thu hay số sự kiện.

</details>

### Bài 3. Sản phẩm cuối đã được đơn khác giữ

Đơn BT-3 đặt một sản phẩm giá 780.000, không giảm giá, không phí. Đơn bị chốt hủy do hết hạn và một đơn khác đã giữ hợp lệ sản phẩm cuối. Sau đó cửa hàng xác minh kết quả cho thấy BT-3 đã bị thu 780.000 ngay trước hạn. Chính sách của ca này không cho tự phục hồi đơn đã hủy và sẽ hoàn toàn bộ nếu không có phương án khác được khách chấp nhận.

Yêu cầu:

1. Có được coi tiền chưa thu vì đơn đã hủy không?
2. Có được lấy lại sản phẩm của đơn sau chỉ theo thời điểm thu ở nguồn không?
3. Nêu trạng thái tiền, trạng thái đơn, nghĩa vụ tiếp theo và hai tiêu chí nghiệm thu tránh kết quả mâu thuẫn.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Phải ghi nhận 780.000 đã thu nếu bằng chứng và liên kết đạt yêu cầu. Không lấy trạng thái hủy để phủ nhận sự kiện tiền. Đơn vẫn hủy, không tự phục hồi và không chiếm quyền giữ hàng của đơn khác theo chính sách đã cho. Tạo nghĩa vụ hoàn 780.000; chỉ khi có kết quả hoàn hợp lệ mới ghi đã hoàn, trong lúc chờ phải hiển thị đúng tình trạng.

Hai tiêu chí có thể là: (1) bản tin thu muộn, dù gửi lại nhiều lần, chỉ tạo một khoản thu và không tạo lệnh giao cho BT-3; (2) yêu cầu hoàn và kết quả hoàn được chống lặp, tổng hoàn không vượt 780.000 và không làm thay đổi tồn đã giữ cho đơn khác. Nếu có đề nghị sản phẩm thay thế, đó là phương án cần khách chấp nhận, không phải quyết định tự động của callback.

</details>

### Bài 4. Hoàn một dòng không biến khoản thu cũ thành thất bại

Đơn BT-4 gồm hai áo giá 250.000 mỗi áo và một túi giá 200.000. Giảm giá 70.000 được phân bổ 50.000 cho dòng áo, 20.000 cho túi; phí vận chuyển 25.000. Đã thu đủ bằng một khoản hợp lệ. Khách trả một áo, được hoàn đúng giá sau giảm của áo đó; không thu hồi ưu đãi, phí không hoàn. Hồ sơ hoàn mới được gửi, sau đó nhận hai lần cùng kết quả hoàn thành cho một nghiệp vụ hoàn.

Yêu cầu: tính tổng phải trả ban đầu, mức hoàn, thu ròng cuối cùng; phân biệt lúc gửi yêu cầu và lúc xác nhận hoàn; nêu vì sao không đổi đơn thành chưa thanh toán. Viết thêm ba tiêu chí nghiệm thu về hoàn theo dòng, trạng thái hoàn và bản tin hoàn gửi lại, mỗi tiêu chí có dữ kiện, sự kiện và kết quả kiểm chứng được.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Hàng trước giảm là 700.000; sau giảm 630.000; cộng phí 25.000, tổng đã thu là 655.000. Mỗi áo sau giảm là (500.000 − 50.000) / 2 = 225.000. Hoàn một áo là 225.000. Thu ròng cuối cùng là 655.000 − 225.000 = 430.000, khớp một áo giữ lại 225.000 + túi sau giảm 180.000 + phí 25.000.

Khi mới gửi yêu cầu, trạng thái là đang yêu cầu/xử lý hoàn 225.000, chưa ghi hoàn thành. Hai bản kết quả cho cùng nghiệp vụ chỉ ghi một khoản hoàn 225.000, không phải 450.000. Lịch sử vẫn là đã thu đủ 655.000 rồi hoàn hợp lệ một phần; phần giá trị giữ lại 430.000 đã được đáp ứng. Không dùng việc thu ròng thấp hơn tổng gốc để tạo nợ giả 225.000 cho khách.

Ba tiêu chí mẫu: (1) Cho trước một áo đủ điều kiện trả và ưu đãi 50.000 phân bổ cho hai áo, khi duyệt hoàn một áo thì số tiền được duyệt là 225.000, số lượng trả là một, không lấy giá gốc 250.000. (2) Cho trước hồ sơ vừa gửi, khi chưa có kết quả hoàn hoàn tất thì tổng đã hoàn vẫn bằng 0 và hiển thị đang xử lý 225.000, vì yêu cầu chưa chứng minh tiền đã hoàn. (3) Cho trước hồ sơ đã hoàn 225.000, khi cùng kết quả được gửi lại thì tổng hoàn vẫn 225.000, thu ròng 430.000 và không tạo thêm số lượng trả hay công nợ, vì không có nghiệp vụ hoàn mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thông báo máy chủ đã xác thực đúng nguồn vẫn chưa đủ để gọi cả đơn là đã thanh toán?
2. Khác nhau thế nào giữa chống ghi nhận trùng theo mã sự kiện, mã nghiệp vụ thu và mã đơn?
3. Khi `PENDING` cũ đến sau kết quả đã thu, vì sao không hạ trạng thái? Điều đó có cho phép bỏ qua một nghiệp vụ đảo thu mới không?
4. Vì sao phải lưu cả thời điểm thu ở nguồn, thời điểm nhận kết quả và thời điểm áp dụng quyết định?
5. Đơn đã thu đủ rồi hoàn hợp lệ một phần có trở thành chưa thanh toán chỉ vì thu ròng nhỏ hơn tổng gốc không?
6. Vì sao một HTTP `2xx` khi nhận webhook không tự chứng minh khách đã trả đủ hoặc đơn có thể giao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Xác thực nguồn chỉ xác định thông báo có xuất xứ/toàn vẹn phù hợp. Còn phải kiểm tra môi trường, tài khoản nhận, liên kết, trạng thái có nghĩa đã thu, tiền và tính duy nhất; sau đó cộng các khoản được phân bổ mới biết đủ nghĩa vụ hay chưa. Quyền giao còn phụ thuộc đơn và hàng.
2. Mã sự kiện giúp nhận ra bản giao lại của cùng sự kiện; mã nghiệp vụ thu giúp hợp nhất việc phát hiện cùng khoản tiền qua nhiều sự kiện/kênh. Mã đơn liên kết các khoản nhưng không thay khóa khoản thu, vì dùng riêng mã đơn có thể bỏ mất một khoản trả thêm thật hoặc tiền dư.
3. Tin nhận sau có thể mô tả một tình trạng trước đó, nên không được làm mất hiệu lực thu đã xác minh. Đảo thu là biến động mới có ý nghĩa riêng: phải xác minh và xử lý theo nghiệp vụ điều chỉnh, không bị bỏ qua bằng quy tắc chống tin cũ.
4. Ba mốc giải thích được tiền đã thu trước hạn nhưng chỉ được biết sau khi hủy đã chốt. Phân biệt chúng giúp kiểm tra điểm phân xử và chính sách quyền giữ tồn, thay vì tự dùng thời điểm nguồn để giành lại sản phẩm của đơn khác.
5. Không. Lịch sử là đã thu đủ, rồi có trả hàng/điều chỉnh và hoàn hợp lệ. Phải đối chiếu quyền lợi còn lại cùng hồ sơ hoàn theo dòng; lấy thu ròng so với tổng gốc mà bỏ điều chỉnh sẽ tạo nợ giả.
6. HTTP `2xx` trong ngữ cảnh webhook nói về việc đầu nhận thông báo đã phản hồi thành công, không phải kết quả tài chính của nội dung thông báo. Thông báo có thể chỉ là đang xử lý, giữ hạn mức hoặc hoàn; vẫn cần bộ kiểm tra nghiệp vụ trước khi xác nhận tiền và quyền giao.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ trạng thái nguồn nào là đã thu cho từng phương thức; phân biệt tạo yêu cầu, xác thực và giữ hạn mức.
- [ ] Kiểm thử URL thành công, ảnh khách gửi hoặc HTTP nhận webhook thành công không tự tăng tiền hay mở giao.
- [ ] Kiểm tra đúng nguồn, môi trường, tài khoản nhận, liên kết nghĩa vụ, loại tiền và số tiền trước khi phân bổ.
- [ ] Đối chiếu tổng phải trả với ảnh chụp từng dòng, ưu đãi và phí của đúng phiên bản đơn, không dùng giỏ hiện tại.
- [ ] Chứng minh cùng một khoản xuất hiện qua callback, truy vấn và đối soát chỉ được ghi nhận một lần, kể cả xử lý đồng thời.
- [ ] Phân biệt bản tin gửi lại với khoản thu thật bổ sung; kiểm tra riêng số còn thiếu và tiền dư.
- [ ] Thử thông báo `PENDING` cũ sau kết quả đã thu và một biến động đảo thu hợp lệ; mỗi loại có hiệu lực đúng nghĩa.
- [ ] Thử thanh toán cạnh tranh hết hạn sản phẩm cuối; không vừa xác nhận giao vừa giải phóng cùng quyền giữ hàng cho đơn khác.
- [ ] Khoản thu sau hủy vẫn có dấu vết và nghĩa vụ xử lý hoàn, nhưng không tự phục hồi đơn hoặc chiếm tồn của đơn sau.
- [ ] Kiểm tra một hiệu lực xác nhận không phát lặp lệnh giao hay thông báo chỉ vì khách tải lại hoặc nguồn gửi lại.
- [ ] Hoàn một phần dùng số lượng trả và giá sau ưu đãi của đúng dòng; tách đã yêu cầu, đang xử lý và hoàn hoàn tất, ngăn hoàn trùng.
- [ ] Đối soát phí không tạo nợ khách ngoài nghĩa vụ đã chốt; mỗi kết luận tiền/đơn truy ngược được về chứng cứ và quyết định.

## Ghi nhớ

Điểm chốt của mọi bài: xác nhận thành công phải truy được về **căn cứ thu tiền hợp lệ, nghĩa vụ đúng phiên bản, quyết định đơn nhất quán và quyền lợi theo từng dòng**. Khi màn hình và dữ liệu đã xác minh khác nhau, sửa cách hiển thị theo sự thật nghiệp vụ; không sửa sự thật nghiệp vụ cho vừa màn hình.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của Stripe, dùng đối chiếu cách một nhà cung cấp cụ thể diễn đạt bằng chứng và vòng đời tiền. Tên `CAPTURED` cùng các chính sách DH-840 trong bài là mô hình giả định; không sao chép trực tiếp thành ánh xạ trạng thái Stripe hoặc quy tắc chung cho mọi phương thức.

1. [Stripe Docs — Payment status updates](https://docs.stripe.com/payments/payment-intents/verifying-status): Tra cứu việc kiểm chứng trạng thái và lý do xử lý thực hiện đơn phía máy chủ thay vì phụ thuộc khách có ở lại trang hay không.
2. [Stripe Docs — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu xác thực nguồn thông báo, gửi lại, sự kiện trùng, không bảo đảm thứ tự nhận và phân biệt kết quả giao thông báo với kết quả nghiệp vụ.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn toàn bộ/một phần, nhiều lần hoàn có giới hạn tổng và các tình trạng hoàn chưa hoàn tất hoặc thất bại để tránh coi yêu cầu hoàn là kết quả cuối.
