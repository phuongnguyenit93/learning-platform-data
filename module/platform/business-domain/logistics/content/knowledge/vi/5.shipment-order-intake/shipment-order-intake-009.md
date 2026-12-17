# Trả kết quả tiếp nhận khi một tệp có cả đơn hợp lệ và đơn lỗi

> Kết quả nhập tệp phải chỉ ra yêu cầu nào đã được chấp nhận, yêu cầu nào cần sửa và yêu cầu nào chưa biết chắc kết quả. Một tệp được tải lên thành công không xác nhận hàng đã được nhận giữ; một dòng hợp lệ cũng không đủ để tạo riêng một phần đơn nhiều kiện nếu phạm vi và COD của cả yêu cầu chưa khớp.

Bài học xem xét việc một chủ hàng gửi danh sách yêu cầu logistics bằng tệp. Mục tiêu của người phân tích là thiết kế được phản hồi mà khách có thể dùng để sửa đúng phần lỗi, bộ phận lấy hàng chỉ nhận đúng việc đã chốt, và bộ phận đối soát không cộng tiền từ các bản gửi lại. Các mã, trạng thái, số tiền, thời điểm và quy tắc dưới đây là dữ liệu của một dịch vụ giả định, không phải hợp đồng hoặc định dạng bắt buộc của một hãng vận chuyển.

## Mục tiêu học tập

- Phân biệt xác nhận nhận tệp, kiểm tra dữ liệu, chấp nhận dịch vụ và nhận giữ hàng để không báo sai kết quả vận hành.
- Xác định ranh giới chấp nhận ở cấp tệp, yêu cầu nhiều kiện và dòng nguồn khi có lỗi hỗn hợp.
- Lập báo cáo tổng và chi tiết cùng mốc, kiểm chứng được số dòng, số yêu cầu và tập COD kế hoạch mới.
- Thiết kế cách trả bản gửi lại, xung đột và kết quả chưa biết mà không tạo thêm vận đơn hoặc việc lấy hàng.
- Viết tiêu chí nghiệm thu cho phục hồi báo cáo, dữ liệu đồng bộ muộn và đối chiếu COD đúng phạm vi.

## 1. Xác định “tiếp nhận thành công” đang nói về tầng nào

Một tệp thường đi qua nhiều kết quả khác nhau. Cần đặt tên từng kết quả trước khi thiết kế thông báo xanh/đỏ trên màn hình.

| Tầng kết quả | Câu hỏi đã được trả lời | Điều chưa được suy ra |
| --- | --- | --- |
| Nhận tệp | Hệ thống đã lưu đúng nội dung khách gửi và cấp mã lượt nhập chưa? | Đọc được mọi dòng, dữ liệu đúng hoặc dịch vụ đã chấp nhận |
| Đọc cấu trúc | Đã nhận diện đúng phiên bản mẫu, cột, dòng dữ liệu và nhóm yêu cầu chưa? | Từng địa chỉ, kiện và khoản COD đáp ứng điều kiện |
| Kiểm tra nghiệp vụ | Một yêu cầu có đủ dữ liệu và nhất quán theo chính sách đã chọn không? | Đối tác chắc chắn đã cấp mã hoặc đã nhận hàng |
| Chấp nhận dịch vụ | Yêu cầu nào đã được chốt để thực hiện và có mã tham chiếu hợp lệ? | Nhân viên đã đến lấy, bên nhận đã kiểm đủ kiện |
| Bàn giao vật lý | Kiện nào đã được bên nhận xác nhận nhận giữ, có chứng từ nào? | Kiện đã giao người nhận cuối hoặc COD đã thu/nộp |

Nhãn “tải lên thành công” chỉ dùng cho tầng nhận tệp. Phản hồi ở tầng dịch vụ phải nêu rõ **phạm vi chấp nhận**. Khi tác vụ xử lý bất đồng bộ, phản hồi đầu tiên chỉ cần trả mã tra cứu và trạng thái chờ; không được ghi mọi đơn là thành công chỉ để kết thúc màn hình tải lên.

Trong bài, “đơn” ở đầu tệp là yêu cầu logistics của chủ hàng. Một đơn thương mại của cửa hàng có thể liên quan nhiều yêu cầu logistics. Khi trình bày kết quả, luôn phân biệt:

- **Đơn hàng:** nhu cầu thương mại và các dòng hàng cần được thực hiện.
- **Kiện hàng:** đơn vị vật lý được nhận, vận chuyển và bàn giao.
- **Vận đơn:** phạm vi dịch vụ và tham chiếu vận chuyển theo cấu hình mạng.
- **Lần giao:** một lần thực hiện nhiệm vụ giao với phạm vi kiện và kết quả riêng.

Một dòng nhập không mặc định tương ứng một vận đơn hay một lần giao. Phải có quy tắc ánh xạ của mẫu tệp để biết đang đếm loại đối tượng nào.

## 2. Giữ các lớp định danh để nối phản hồi với dữ liệu khách gửi

Tên tệp không đủ làm khóa. Khách có thể tải hai tệp cùng tên hoặc đổi tên cùng một nội dung. Số dòng cũng không đủ làm khóa nghiệp vụ vì có thể thay đổi khi khách sắp xếp lại bảng.

| Định danh | Vai trò trong phản hồi | Ví dụ |
| --- | --- | --- |
| Tài khoản/phạm vi chủ hàng | Phân biệt cùng mã khách tự đặt nhưng thuộc hai bên khác nhau | `KH-S` |
| Mã lượt nhập | Tra cứu tiến trình và toàn bộ kết quả của một lần xử lý | `IMP-901` |
| Mã dòng nguồn | Nối một kết quả với dòng dữ liệu gốc của lượt đó | `R01` |
| Vị trí trong tệp | Giúp người sửa tìm ô cụ thể, giữ cả tên trang nếu có | Trang `Orders`, hàng dữ liệu 1 |
| Mã yêu cầu của khách | Nối các dòng cùng một ý định dịch vụ | `YC-101` |
| Phiên bản yêu cầu | Phân biệt bản sửa đã được khách xác nhận với bản cũ | `v1` |
| Mã kiện nguồn | Xác định dòng đang mô tả kiện nào trong yêu cầu | `K-101-A` |
| Mã yêu cầu nội bộ/vận đơn | Liên kết đối tượng đã được tạo hoặc chấp nhận khi có căn cứ | `REQ-101`, `VD-101` |
| Mã kết quả và phiên bản báo cáo | Phân biệt báo cáo tạm với kết quả được bổ sung sau | `RESULT-901`, phiên bản 2 |

Giữ nguyên chuỗi mã nguồn, gồm số 0 đầu nếu mẫu cho phép. Không dùng số điện thoại, tên người nhận hoặc cùng địa chỉ làm bằng chứng duy nhất rằng hai yêu cầu là một. Hai đơn độc lập có thể giao đến cùng một người.

Nếu mẫu tệp có một hàng cho mỗi kiện, phản hồi cần cả `mã dòng` và `mã yêu cầu`. Nếu mẫu có một hàng cho mỗi đơn với danh sách kiện bên trong, lỗi phải chỉ được phần tử của danh sách đang sai. Khách không nên phải suy từ lỗi “COD không hợp lệ” xem đang sửa tiền của toàn yêu cầu hay của kiện thứ hai.

Khi không có mã dòng do khách cấp, hệ thống có thể tạo mã trong phạm vi lượt nhập và lưu vị trí gốc. Mã đó chỉ phục vụ đối chiếu lượt nhập; không được dùng làm khóa tạo đơn khi khách gửi tệp đã đổi thứ tự.

## 3. Chọn ranh giới chấp nhận trước khi cho phép “thành công một phần”

Thành công một phần có thể ở cấp tệp, nhưng không nhất thiết được phép ở cấp một yêu cầu. Đây là quyết định vận hành phải được xác định trong hợp đồng tiếp nhận.

### 3.1. Chấp nhận độc lập giữa các yêu cầu

Giả sử tệp có mười yêu cầu không phụ thuộc nhau. Dịch vụ cho phép xử lý các yêu cầu hợp lệ dù một yêu cầu khác thiếu địa chỉ. Khi đó có thể chấp nhận chín yêu cầu, trả lỗi cho yêu cầu còn lại và giữ một báo cáo chung. Không cần buộc khách gửi lại cả mười.

Điều kiện để áp dụng gồm: nhận diện được từng yêu cầu, không có ràng buộc phải đi chung và phản hồi cho biết rõ phần đã tạo. Nếu tệp là một bảng kê bắt buộc trọn lô theo hợp đồng, phải dùng quy tắc khác; không tự suy rằng mọi tệp đều được tách.

### 3.2. Giữ toàn bộ phạm vi của yêu cầu nhiều kiện

Một yêu cầu có hai kiện và tổng COD 800.000 đồng. Nếu chỉ một kiện hợp lệ mà hệ thống tạo vận đơn và chuyển cả 800.000 đồng sang kiện đó, khách có thể bị thu sai. Nếu tự bỏ kiện lỗi rồi báo “nhập được một dòng”, bộ phận kho không biết phạm vi thực sự đã được chấp nhận.

Dịch vụ giả định trong bài quy định:

1. Mỗi yêu cầu được kiểm cùng toàn bộ tập kiện khai báo của nó.
2. Tổng phân bổ COD theo kiện phải bằng tổng COD đã được chủ hàng xác nhận.
3. Một lỗi làm phạm vi hoặc tiền của yêu cầu không nhất quán sẽ chặn chấp nhận **cả nhóm yêu cầu**, kể cả dòng riêng lẻ không sai định dạng.
4. Chỉ cho tách thành yêu cầu mới khi chủ hàng chấp thuận phạm vi mới, chính sách dịch vụ cho phép và có dấu vết liên hệ với bản cũ.

Như vậy, kết quả của từng dòng cần tách **kiểm tra tại dòng** khỏi **quyết định của nhóm**. Một dòng có thể “các trường riêng hợp lệ” nhưng “chưa chấp nhận vì tổng COD của nhóm sai”. Đó không phải mâu thuẫn.

### 3.3. Lỗi cấu trúc có thể chặn cả tệp

Không tìm thấy cột mã yêu cầu, không đọc được phiên bản mẫu hoặc không xác định nổi ranh giới dòng là lỗi khác với một đơn thiếu số liên hệ. Khi chưa xác định được phạm vi, không nên đoán rồi tạo một phần đối tượng.

Phản hồi cấp tệp cần nêu: tệp đã được lưu, không có yêu cầu nào được thực hiện do lỗi cấu trúc, vị trí hoặc lý do không đọc được và cách gửi lại. Không báo “0 đơn lỗi” khi thật ra chưa kiểm tra được đơn nào.

## 4. Chia kiểm tra thành các cổng có kết quả quan sát được

Người phân tích có thể dùng các cổng sau để xác định loại lỗi và người xử lý. Đây là luồng nghiệp vụ, không yêu cầu một công nghệ triển khai cụ thể.

| Cổng kiểm | Ví dụ cần kiểm | Phạm vi chặn khi không đạt |
| --- | --- | --- |
| Cấu trúc tệp | Phiên bản mẫu, tên cột, dòng có thể đọc, quy ước số/ngày | Toàn tệp nếu không thể nhận diện đúng dữ liệu |
| Dữ liệu dòng | Mã kiện, địa chỉ, số liên hệ, đơn vị khối lượng, COD là số đúng quy ước | Dòng bị lỗi, sau đó xét tác động lên nhóm |
| Tính nhất quán nhóm | Tập kiện khai báo đủ, mã kiện không trùng, phân bổ tiền khớp tổng | Cả yêu cầu nếu không thể chấp nhận độc lập |
| Điều kiện dịch vụ | Vùng lấy/giao, loại hàng, thời điểm, phương thức COD | Đúng yêu cầu/kiện theo chính sách đã chốt |
| Trùng và phiên bản | Đã có cùng ý định hay cùng khóa nhưng dữ liệu khác | Trả đối tượng cũ, hoặc chờ xử lý xung đột |
| Chấp nhận thực hiện | Đã có kết quả xác nhận của hệ thống/đối tác cần thiết | Chờ xác nhận nếu kết quả chưa biết chắc |
| Phát hành kết quả | Có thể đọc lại mã, phạm vi, quyết định và lỗi không | Không báo hoàn tất khi kết quả bị thiếu hoặc không đối chiếu được |

Chỉ kiểm những điều công đoạn có thể chứng minh. Ví dụ, một số liên hệ đúng cấu trúc không chứng minh người đó bắt máy; một địa chỉ có đủ trường không bảo đảm xe tải vào được cổng. Nếu hợp đồng yêu cầu xác minh tiếp cận trước khi nhận dịch vụ, phải có trạng thái chờ và đầu mối xử lý, thay vì biến mọi điều chưa xác minh thành “hợp lệ”.

Lỗi nên chỉ rõ mức độ: **chặn tiếp nhận**, **cảnh báo không chặn**, hoặc **chờ kết quả**. Một cảnh báo về hướng dẫn cổng phụ không được làm khách tưởng yêu cầu đã bị hủy. Ngược lại, một lỗi thiếu phần hàng không nên bị hạ thành cảnh báo chỉ để có tỷ lệ nhập thành công cao.

## 5. Thiết kế kết quả để khách biết việc tiếp theo

Một mã “FAIL” chung không giúp sửa đơn. Cần tách quyết định, nguyên nhân, phạm vi và hành động.

| Kết quả nghiệp vụ trong bài | Ý nghĩa | Khách/bộ phận vận hành nên làm |
| --- | --- | --- |
| `ACCEPTED_NEW` | Yêu cầu mới đã được chấp nhận trong phạm vi nêu rõ | Dùng mã đã trả để theo dõi; không tạo lại |
| `REPLAY_EXISTING` | Bản gửi lại trùng ý định và nội dung đã được chấp nhận | Dùng đối tượng cũ; không tính thêm một đơn mới |
| `REJECTED_VALIDATION` | Chưa chấp nhận dịch vụ do dữ liệu hoặc điều kiện không đạt | Sửa đúng yêu cầu/phiên bản theo phản hồi |
| `PENDING_CONFIRMATION` | Đã gửi xử lý nhưng chưa biết chắc kết quả chấp nhận | Theo dõi mã tra cứu; không tạo mới bằng mã khác |
| `CONFLICT` | Cùng ý định/phiên bản có nội dung khác hoặc bằng chứng mâu thuẫn | Đối chiếu bản gốc; chọn quy trình sửa được phép |

Các tên trên là nhãn của tình huống, không phải trạng thái giao hàng. `ACCEPTED_NEW` không được đổi kiện sang “đã lấy”. `REPLAY_EXISTING` cũng không khẳng định đối tượng cũ hiện còn chờ lấy; nếu đối tượng đó đã được giao, phản hồi phải giữ nguyên lịch sử và trả liên kết trạng thái hiện tại phù hợp quyền xem.

Một lỗi hữu ích có thể mô tả như sau:

| Trường phản hồi | Ví dụ |
| --- | --- |
| Mã lỗi ổn định | `COD_ALLOCATION_MISMATCH` |
| Phạm vi | Yêu cầu `YC-105`, hai dòng `R06`, `R07` |
| Vị trí | Tổng COD của yêu cầu và cột COD từng kiện |
| Nội dung | Tổng yêu cầu 600.000 đồng; tổng phân bổ 550.000 đồng; chênh 50.000 đồng |
| Hệ quả đã xác minh | Chưa chấp nhận cả yêu cầu; chưa phát hành vận đơn để lấy hàng |
| Cách xử lý | Chủ hàng xác nhận lại tổng hoặc phân bổ rồi gửi bản sửa có phiên bản mới |
| Khả năng gửi lại | Được gửi bản sửa sau khi xác nhận; không đổi mã để lách kiểm tra |

Không tự khuyên chia 50.000 đồng cho đều hai kiện nếu chưa có chính sách. Phản hồi nên giúp khách đưa ra quyết định đúng, không tự sửa tiền hoặc thay địa chỉ theo phỏng đoán.

### 5.1. Kết quả tệp và kết quả từng yêu cầu phải cùng mốc

Một báo cáo có thể là ảnh chụp tạm ở 09:10 và được cập nhật ở 09:30. Cần thể hiện thời điểm dữ liệu, phiên bản kết quả và số yêu cầu còn chờ. Không trộn số liệu tổng của bản mới với danh sách lỗi cũ.

Tác vụ kỹ thuật đã kiểm xong mọi dòng chưa chắc mọi yêu cầu đã có kết quả dịch vụ cuối. Trong bài, tệp còn một `PENDING_CONFIRMATION` thì được hiển thị là **đang chờ xác nhận**, kèm phần kết quả đã chắc chắn. Sau khi không còn mục chờ mới chốt kết quả cuối, dù vẫn có lỗi cần khách sửa.

Nếu một bên thiết kế cho phép đóng tác vụ nhập khi chuyển mục chưa biết sang hồ sơ tra soát riêng, phản hồi phải nói rõ điều đó và giữ đầu mối tra soát. Không được dùng nhãn “hoàn tất” để giấu kết quả chưa biết.

## 6. Luồng xử lý và phản hồi đề xuất

```mermaid
flowchart TD
    A["Lưu tệp và cấp mã lượt nhập"] --> B["Kiểm cấu trúc và nhận diện dòng nguồn"]
    B --> C{"Đọc được đúng phạm vi?"}
    C -->|Không| D["Trả lỗi cấp tệp, không thực hiện yêu cầu"]
    C -->|Có| E["Nhóm dòng theo yêu cầu và phiên bản"]
    E --> F["Kiểm dữ liệu, phạm vi kiện và COD"]
    F --> G["Đối chiếu trùng, sửa đổi và điều kiện dịch vụ"]
    G --> H{"Đủ điều kiện chấp nhận?"}
    H -->|Không| I["Lưu lỗi hoặc xung đột đúng nhóm"]
    H -->|Có| J["Thực hiện một lần trong phạm vi đã chốt"]
    J --> K{"Biết chắc kết quả?"}
    K -->|Chưa| L["Giữ mã tra cứu và giao người xác nhận"]
    K -->|Rồi| M["Lưu đối tượng mới hoặc kết quả cũ"]
    I --> N["Phát hành báo cáo cùng mốc và phiên bản"]
    L --> N
    M --> N
    L --> O["Đối chiếu phản hồi và cập nhật đúng yêu cầu"]
    O --> N
```

Người thao tác không phải chờ tất cả các yêu cầu chậm mới được thấy lỗi rõ ràng của mình. Báo cáo tạm có thể phát hành dần nhưng phải phân biệt dữ liệu đã chốt với dữ liệu còn chờ. Điều phối chỉ sử dụng tập yêu cầu đã đủ điều kiện thực hiện, không đọc toàn bộ bảng nguồn rồi tự chọn các dòng có màu xanh.

Trước khi phát hành nhãn hoặc phân công lấy hàng, hệ thống phải đọc lại được kết quả chấp nhận và phạm vi kiện. Nếu đã tạo đối tượng nhưng khâu ghi báo cáo thất bại, cần phục hồi liên kết vào đối tượng đó; không tạo một vận đơn khác chỉ vì khách chưa tải được tệp kết quả.

## 7. Ví dụ hoàn chỉnh: tám dòng, sáu yêu cầu và một kết quả chưa biết

### 7.1. Dữ kiện và chính sách của dịch vụ giả định

Chủ hàng `KH-S` gửi tệp theo mẫu một hàng cho một kiện, có mã yêu cầu và phiên bản trên từng hàng. `IMP-901` là lượt nhập, `F-901` là dấu tham chiếu nội dung đã lưu. Số hàng dưới đây là số **dòng dữ liệu**, không gồm hàng tiêu đề.

Quy tắc đã chốt: độc lập giữa các yêu cầu; mỗi yêu cầu nhiều kiện phải khớp toàn bộ tập kiện và tổng COD trước khi chấp nhận. Đơn vị tiền là VND nguyên đồng. Dịch vụ cho phép giao riêng từng kiện sau khi yêu cầu đã được chấp nhận và COD đã phân bổ đúng. Phí vận chuyển do người gửi trả riêng, không nằm trong các số COD của bảng.

| Dòng | Mã yêu cầu | Kiện | COD của kiện | Dữ kiện ảnh hưởng đến quyết định |
| --- | --- | --- | ---: | --- |
| R01 | YC-101 v1 | K-101-A | 300.000 | Địa chỉ/liên hệ và điều kiện đạt; yêu cầu khai hai kiện, tổng 800.000 |
| R02 | YC-101 v1 | K-101-B | 500.000 | Cùng yêu cầu YC-101; không có lỗi riêng |
| R03 | YC-102 v1 | K-102-A | 100.000 | Thiếu liên hệ bắt buộc; chưa có căn cứ điều phối lấy hàng |
| R04 | YC-103 v1 | K-103-A | 200.000 | Cùng ý định và nội dung đã chấp nhận từ lượt trước, gắn VD-103 |
| R05 | YC-104 v1 | K-104-A | 250.000 | Dữ liệu đạt, đã gửi đối tác nhưng mất phản hồi xác nhận |
| R06 | YC-105 v1 | K-105-A | 350.000 | Yêu cầu khai hai kiện, tổng COD 600.000 |
| R07 | YC-105 v1 | K-105-B | 200.000 | Hai kiện cộng 550.000, lệch tổng yêu cầu 50.000 |
| R08 | YC-106 v1 | K-106-A | 450.000 | Cùng khóa/phiên bản đã chấp nhận trước nhưng bản cũ khai 400.000 |

Các trường không nêu lỗi được giả định đã qua kiểm tra tương ứng. `YC-103` là bản gửi lại đúng dữ liệu, còn `YC-106` là cùng phiên bản nhưng đổi dữ liệu, nên hai trường hợp không có cùng kết quả. `YC-104` có hồ sơ xử lý nội bộ, nhưng tại mốc đầu chưa có bằng chứng đủ để nói đối tác đã chấp nhận.

### 7.2. Nhật ký quyết định

| Mốc | Sự việc | Quyết định được phép |
| --- | --- | --- |
| 09:00 | Lưu đúng tệp và cấp IMP-901 | Báo nhận tệp, chưa công bố thành công nghiệp vụ |
| 09:03 | Đọc đủ tám dòng, nhóm thành sáu yêu cầu | Tính số dòng và số yêu cầu riêng |
| 09:05 | YC-101 đạt và đã được chấp nhận; liên kết VD-101, hai kiện | Trả ACCEPTED_NEW cho nhóm và cả hai dòng, không ghi đã lấy |
| 09:06 | YC-102 thiếu liên hệ; YC-105 lệch tổng phân bổ | Trả REJECTED_VALIDATION cho hai yêu cầu, ba dòng liên quan |
| 09:07 | Đối chiếu YC-103 và YC-106 với bản đã có | YC-103 trả VD-103, YC-106 trả CONFLICT; không tạo thêm |
| 09:08 | Đã gửi YC-104, mất phản hồi | PENDING_CONFIRMATION, giữ mã gửi và công việc xác nhận |
| 09:10 | Phát hành báo cáo tạm phiên bản 1 | Cho thấy phần chắc chắn và một yêu cầu còn chờ |
| 09:30 | Đối tác xác nhận chính YC-104 đã tạo ở 09:08, trả VD-104 | Gắn kết quả vào hồ sơ cũ, không tạo lại; phát hành phiên bản 2 |

Không sử dụng thời điểm tải báo cáo để thay thời điểm chấp nhận của từng yêu cầu. Kết quả 09:30 làm rõ việc đã xảy ra trong lần gửi 09:08; nó không phải một yêu cầu mới của chủ hàng.

### 7.3. Báo cáo tạm tại 09:10

| Phạm vi | ACCEPTED_NEW | REJECTED_VALIDATION | REPLAY_EXISTING | PENDING_CONFIRMATION | CONFLICT | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dòng dữ liệu | 2 | 3 | 1 | 1 | 1 | 8 |
| Yêu cầu độc lập | 1 | 2 | 1 | 1 | 1 | 6 |

Phân bố dòng là **2 + 3 + 1 + 1 + 1 = 8**. Phân bố yêu cầu là **1 + 2 + 1 + 1 + 1 = 6**. Dòng R06 không có lỗi định dạng nhưng vẫn thuộc nhóm YC-105 bị từ chối; nếu vừa tính R06 là thành công vừa tính YC-105 lỗi thì tổng sẽ không diễn đạt được điều đã thực hiện.

Tại mốc này chỉ có **một yêu cầu được chấp nhận mới**, tương ứng hai kiện của YC-101 và COD kế hoạch 800.000 đồng. YC-103 đã có từ trước nên không được tính là một yêu cầu mới, dù phản hồi có trả vận đơn. YC-104 còn chờ, không được cộng 250.000 vào tập COD của yêu cầu mới đã chắc chắn chấp nhận ở bản báo cáo này. Các tổng tiền là số kế hoạch theo tập yêu cầu đã nêu, **không phải tiền đã thu hoặc tiền phải nộp**.

Sản phẩm trả cho người dùng gồm bảng tổng và bảng chi tiết:

| Dòng | Kết quả nhóm | Mã được dùng để theo dõi | Lỗi/giải thích | Việc tiếp theo |
| --- | --- | --- | --- | --- |
| R01, R02 | ACCEPTED_NEW | YC-101, VD-101 | Hai kiện, tổng COD 800.000 | Chờ bàn giao; không gửi tạo mới |
| R03 | REJECTED_VALIDATION | YC-102, IMP-901/R03 | CONTACT_REQUIRED | Bổ sung liên hệ theo bản sửa |
| R04 | REPLAY_EXISTING | YC-103, VD-103 | Đã xử lý cùng ý định/nội dung | Theo dõi vận đơn cũ |
| R05 | PENDING_CONFIRMATION | YC-104, mã gửi PT-104 | Chưa xác định kết quả đối tác | Theo dõi và chờ người phụ trách xác nhận |
| R06, R07 | REJECTED_VALIDATION | YC-105, IMP-901/R06–R07 | COD_ALLOCATION_MISMATCH, lệch 50.000 | Chốt lại tổng hoặc phân bổ cả yêu cầu |
| R08 | CONFLICT | YC-106, bản trước và IMP-901/R08 | SAME_REVISION_DIFFERENT_DATA | Xác minh có phải thay đổi được phép không |

Mỗi dòng nguồn vẫn có một bản ghi kết quả riêng; bảng gộp hai dòng ở đây chỉ để đọc dễ hơn. Bản tải xuống phải cho truy được từng R01–R08, không trả một ô “R06–R07 lỗi” mà bỏ liên kết với từng hàng.

### 7.4. Báo cáo cuối sau xác nhận 09:30

YC-104 chuyển từ `PENDING_CONFIRMATION` sang `ACCEPTED_NEW`, gắn VD-104 và cùng hồ sơ xử lý. Phân bố cuối trở thành:

- Theo dòng: chấp nhận mới **3**, từ chối **3**, dùng kết quả cũ **1**, còn chờ **0**, xung đột **1**. Tổng vẫn **8**.
- Theo yêu cầu: chấp nhận mới **2**, từ chối **2**, dùng kết quả cũ **1**, còn chờ **0**, xung đột **1**. Tổng vẫn **6**.
- COD kế hoạch của **yêu cầu mới chấp nhận trong lượt**: 800.000 + 250.000 = **1.050.000 đồng**. Không cộng 200.000 của YC-103 vào chỉ tiêu “mới”; không cộng tiền của yêu cầu lỗi hoặc xung đột.

Tệp đã có kết quả xử lý cuối nhưng vẫn có phần cần khách sửa. Nhãn phù hợp là “đã xử lý, có lỗi/xung đột”, không phải “mọi đơn đã thành công”. Thời điểm báo cáo, phiên bản và chuyển đổi của R05 được giữ lại để giải thích vì sao hai bản tổng khác nhau.

### 7.5. Vì sao thiết kế này tránh sai vận hành

1. **Đếm hai cấp:** khách nhìn được số dòng cần sửa, điều phối nhìn được số yêu cầu; không coi tám dòng là tám lần lấy.
2. **Chặn theo nhóm:** YC-105 chưa khớp tiền nên không có một kiện được tự tách để đi trước, tránh thu sai COD và thiếu phạm vi.
3. **Giữ kết quả chưa biết:** YC-104 được xác nhận trên lần gửi cũ, tránh cấp hai vận đơn khi mất mạng.
4. **Tách bản gửi lại và sửa đổi:** YC-103 không làm tăng sản lượng; YC-106 không được sửa tiền của đối tượng cũ bằng cách tải lại tệp.
5. **Tách kế hoạch khỏi thực tế:** mã vận đơn và tổng COD nhập không tự tạo nhận giữ, POD hoặc khoản thu.

Nhánh biên: nếu 09:30 đối tác báo YC-104 đã được chấp nhận nhưng danh sách kiện/COD khác bản gửi, không tự gắn kết quả rồi báo thành công. Giữ hồ sơ xung đột, khóa phát hành phần chưa chắc chắn theo thẩm quyền, đối chiếu bản gửi và phản hồi. Báo cáo phải thể hiện căn cứ chưa khớp thay vì chỉ kiểm “có mã vận đơn”. Nhánh này thay thế kết quả 09:30 của ví dụ, không cộng thêm một yêu cầu vào tổng sáu.

## 8. Sửa và gửi lại mà không làm tăng hàng hoặc tiền

Một tệp kết quả nên phân loại cách xử lý, không chỉ có nút “nhập lại toàn bộ”.

| Tình huống | Quy tắc gửi lại trong dịch vụ giả định | Điều phải bảo vệ |
| --- | --- | --- |
| Gửi lại cùng tệp do không nhận được phản hồi | Tra cùng ý định và kết quả đã lưu; cho thấy kết quả mới nhất có căn cứ | Không tạo lại YC-101 hoặc YC-104 |
| Sửa YC-102 bị từ chối | Gửi bản sửa có tham chiếu YC-102 và phiên bản mới được chấp nhận | Lưu lỗi bản cũ; chỉ chốt một phạm vi mới hợp lệ |
| Sửa tổng/phân bổ YC-105 | Gửi đủ tập kiện của yêu cầu để kiểm lại tính nhất quán | Không chỉ gửi R07 rồi tự mất R06 |
| Cùng YC-106 v1 nhưng đổi COD | Không coi là bản gửi lại đúng dữ liệu | Không ghi đè COD của bản đã chấp nhận |
| YC-104 còn chờ kết quả | Dùng mã tra cứu/lần gửi đã có để xác nhận | Không đổi khóa thành YC-104-B để tạo lại |

Khóa nghiệp vụ phải nằm trong phạm vi đúng chủ hàng. Trong bài, cùng mã yêu cầu và phiên bản, cùng nội dung được xem là bản gửi lại; cùng phiên bản nhưng nội dung khác là xung đột. Bản sửa phải đi qua lối sửa có kiểm soát, không phải tự tăng phiên bản để cấp thêm một nghĩa vụ vận chuyển song song.

Nếu yêu cầu đã được điều phối hoặc đã có bàn giao vật lý, thay đổi địa chỉ, kiện hay COD cần kiểm phạm vi tác động và người có quyền duyệt. Không còn được sửa như một dòng chưa nhận dịch vụ. Khi hệ thống gặp tác vụ dở dang giữa tạo đối tượng và ghi kết quả, việc phục hồi cần nối đủ mã đã tạo; không dùng lý do “báo cáo thất bại” để hủy hàng đang do người khác nhận giữ.

Một lỗi mạng chỉ cho biết chưa nhận được phản hồi. Chỉ sau khi xác minh có căn cứ mới kết luận thực hiện thất bại. Hồ sơ còn chờ cần người phụ trách, hạn kiểm tra/chuyển cấp theo chính sách và mã tra soát; không để khách tự gửi đi gửi lại không giới hạn.

## 9. Nối kết quả nhập với quét mã, POD và COD ở các bước sau

Giả sử YC-101 được chấp nhận hai kiện. Khi lấy hàng, nhân viên chỉ nhận thực tế K-101-A; K-101-B chưa được giao. Kết quả nhập vẫn là “đã chấp nhận yêu cầu hai kiện”, còn kết quả lấy là “thực nhận một trong hai”. Không sửa báo cáo nhập thành một kiện để làm khớp kiểm đếm; phải mở phần chưa bàn giao và giữ bản khai ban đầu.

Khi A được giao và thu 300.000 đồng theo phân bổ đã chốt, chỉ A có kết quả giao của lần tương ứng và khoản thực thu đó. B chưa giao không tạo thêm 500.000 tiền thực thu. Nếu thiết bị gửi lại cùng POD/khoản thu hai lần, lịch sử nhận bản tin có thể tăng nhưng số kết quả và khoản thu hợp lệ không tăng. Sự kiện “đang lấy” đến muộn cũng không kéo A từ đã giao về trạng thái cũ.

Nếu bảng kê nộp chỉ ghi nhận 290.000 trong khi khoản thu A được xác nhận 300.000, chênh cần đối chiếu là **10.000 đồng**, không phải 510.000 đồng. Khoản 500.000 của B chưa thu là nhu cầu còn mở, không phải thiếu nộp. Đây là lý do phải giữ ranh giới số tiền nhập kế hoạch, số tiền thực thu và số tiền quỹ nhận.

Báo cáo nhập cần cho truy từ YC-101 đến hai kiện và vận đơn, sau đó đến lần giao, POD và bảng kê liên quan theo quyền xem. Không đưa toàn bộ ảnh POD, số liên hệ hoặc thông tin nhạy cảm vào mọi tệp lỗi. Tệp kết quả trả cho đúng tài khoản/phạm vi được cấp quyền; thông báo lỗi chỉ lộ dữ liệu cần để người có quyền sửa.

Ngoài ra, dữ liệu khách nhập phải được hiển thị như dữ liệu, không được khiến ô báo cáo thực thi công thức hoặc hành động ngoài ý muốn khi mở bằng phần mềm bảng tính. Đây là yêu cầu bảo vệ người tải kết quả, không thay cho kiểm tra nghiệp vụ của đơn.

## 10. Bộ tiêu chí nghiệm thu cho phản hồi hỗn hợp

| Tình huống kiểm | Kết quả quan sát được cần có |
| --- | --- |
| Tệp đọc được tám dòng thuộc sáu yêu cầu | Tổng theo dòng và theo yêu cầu đều được trả, có thể đối chiếu từng phần |
| Thiếu cột định danh bắt buộc khiến không nhóm được | Báo lỗi cấp tệp, không đoán phạm vi và không thực hiện một phần |
| Hai yêu cầu độc lập, một yêu cầu sai | Chỉ chặn đúng yêu cầu lỗi nếu hợp đồng cho xử lý độc lập |
| Một nhóm nhiều kiện lệch tổng COD | Cả nhóm chưa chấp nhận; dòng không lỗi riêng được ghi là bị chặn bởi lỗi nhóm |
| Gửi lại yêu cầu đã chấp nhận cùng nội dung | Trả mã cũ, không tăng số đối tượng, lượt lấy hoặc COD kế hoạch mới |
| Cùng phiên bản nhưng dữ liệu khác | Có kết quả xung đột và đường xử lý, không ghi đè bản đã chấp nhận |
| Mất phản hồi sau khi gửi đối tác | Báo còn chờ, giữ mã tra cứu và không cho tạo thêm bằng phỏng đoán |
| Kết quả cuối đến sau báo cáo tạm | Cập nhật cùng đối tượng và phiên bản kết quả, bảo toàn tổng dòng/yêu cầu |
| Báo cáo lỗi có nhiều vấn đề trên một dòng | Một kết quả dòng với danh sách lỗi; không đếm dòng nhiều lần theo số lỗi |
| Chỉ thực nhận một trong hai kiện đã chấp nhận | Báo cáo nhập không bị sửa hồi tố; kết quả nhận giữ theo đúng kiện |
| POD/khoản thu được gửi trùng hoặc sai thứ tự | Không tăng số giao/khoản thu và không làm lùi kết quả đã xác minh |
| Khách tải bảng kết quả | Thấy đúng phạm vi được phép, thông tin đủ sửa và liên kết bản nguồn/phiên bản |

Cần xác định thời điểm chốt dữ liệu cho mỗi phép kiểm. “Đã trả báo cáo” nên kiểm bằng việc có thể đọc lại đúng phiên bản và đối chiếu đủ dòng, không chỉ bằng việc đã phát thông báo. Nếu tiến trình bị ngắt, sau khôi phục phải chỉ ra mục nào chưa được thực hiện và mục nào chỉ chưa phát hành kết quả.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Báo thành công khi chỉ lưu được tệp | Khách tưởng đã được nhận dịch vụ và không xử lý lỗi | Tách xác nhận nhận tệp, kiểm tra, chấp nhận và nhận giữ |
| Dùng số dòng làm số đơn | Sản lượng sai, điều phối thừa và tính COD lặp ở đơn nhiều kiện | Trả thống kê từng cấp cùng quan hệ dòng–yêu cầu–kiện |
| Mỗi lỗi sinh một dòng kết quả mới | Một dòng có ba lỗi bị đếm thành ba dòng lỗi | Giữ một bản ghi kết quả nguồn, bên trong có danh sách lỗi |
| Cho kiện hợp lệ trong nhóm sai COD đi trước | Phạm vi yêu cầu bị cắt và phân bổ tiền không còn căn cứ | Chặn nhóm hoặc xin chủ hàng chấp thuận cấu hình tách mới |
| Xem hết thời gian chờ là đối tác chưa tạo | Gửi lại bằng khóa mới tạo hai vận đơn | Giữ trạng thái chưa biết, xác minh bằng mã lần gửi |
| Cho tải lại để sửa trực tiếp đơn đã nhận giữ | Địa chỉ/COD/lệnh lấy cũ và mới cùng chạy | Dùng quy trình sửa theo mốc thực hiện, giữ quyền và lịch sử |
| Gộp COD kế hoạch vào tiền thiếu nộp | Nhân viên bị ghi thiếu cả tiền của hàng chưa giao | Tách kế hoạch, thực thu, thực nộp và phần chưa thu |
| Bản tổng mới nhưng tệp lỗi vẫn là bản cũ | Khách sửa nhầm mục đã được chấp nhận hoặc gửi lại hàng | Gắn mọi phần báo cáo với cùng mốc và phiên bản kết quả |

## Bài thực hành

### Bài 1. Đối chiếu số dòng và số yêu cầu

Một tệp có sáu dòng dữ liệu. R1/R2 thuộc yêu cầu A có hai kiện và đều được chấp nhận mới. R3 thuộc B bị từ chối vì thiếu địa chỉ. R4 thuộc C là bản gửi lại đúng dữ liệu đã chấp nhận. R5/R6 thuộc D có hai kiện, một kiện thiếu loại hàng nên quy tắc của dịch vụ chặn toàn bộ D. Không có mục chờ hoặc xung đột.

Hãy lập hai bảng tổng theo dòng và yêu cầu, rồi giải thích kết quả của R5 nếu riêng các trường trên dòng đó hợp lệ. Nêu số yêu cầu mới và số kiện của các yêu cầu mới đã được chấp nhận; không cộng đối tượng cũ của C.

### Bài 2. Mất phản hồi rồi gửi lại toàn tệp

Lượt nhập `IMP-72` có ba yêu cầu: A đã chấp nhận và cấp VD-A; B đã bị từ chối trước thực hiện vì tổng COD sai; C đã gửi đối tác rồi mất phản hồi. Khách không nhận được báo cáo và gửi lại nguyên tệp với cùng các mã yêu cầu/phiên bản. Sau đó đối tác xác nhận C đã có VD-C từ lần gửi đầu.

Hãy lập kết quả trả ở lần gửi lại cho A, B, C và xác định điều kiện trước khi mở lệnh lấy cho C. Đề xuất hai tiêu chí nghiệm thu chứng minh không tạo đối tượng mới chỉ vì khách gửi lại.

### Bài 3. Từ kết quả nhập đến đối soát tiền

Yêu cầu E được chấp nhận với hai kiện: E1 phân bổ COD 420.000, E2 phân bổ 180.000. Dịch vụ cho phép giao theo kiện. Chỉ E1 được nhận lấy và giao với POD hợp lệ, thu 420.000; E2 chưa bàn giao. Thiết bị gửi lại cùng kết quả E1 hai lần sau mất mạng. Quỹ xác nhận nhận nộp 410.000. Một bản tin “đang lấy E1” đến sau POD nhưng phát sinh trước lúc giao.

Hãy trả lời: báo cáo nhập cần giữ phạm vi nào, kết quả nhận giữ/giao cần thể hiện thế nào, thực thu hợp lệ và chênh thiếu nộp bằng bao nhiêu? Nêu bốn quy tắc nghiệm thu để ngăn sửa báo cáo nhập hoặc trạng thái giao sai.

### Bài 4. Phục hồi báo cáo cùng phiên bản mà không tăng nghĩa vụ

Dịch vụ giả định tiếp nhận độc lập từng yêu cầu nhưng phải chấp nhận trọn tập kiện trong mỗi yêu cầu. Tệp IMP-84 có bảy dòng, năm yêu cầu, tiền là VND nguyên đồng:

| Dòng | Yêu cầu/kiện | COD khai theo kiện | Kết quả có căn cứ tại 10:05 |
| --- | --- | ---: | --- |
| T01 | H v2 / H1 | 240.000 | H đã được chấp nhận mới lúc 10:00, VD-H |
| T02 | H v2 / H2 | 360.000 | Cùng H; tổng yêu cầu 600.000, dữ liệu khớp |
| T03 | I v1 / I1 | 150.000 | Bị từ chối trước thực hiện: thiếu liên hệ và ngoài vùng |
| T04 | J v1 / J1 | 250.000 | Cùng ý định/nội dung đã chấp nhận ở lượt cũ, VD-J |
| T05 | K v1 / K1 | 100.000 | Đã gửi đối tác lúc 10:02 theo PT-K, mất phản hồi |
| T06 | K v1 / K2 | 200.000 | Cùng K; tổng yêu cầu 300.000, dữ liệu khớp |
| T07 | L v1 / L1 | 90.000 | Cùng khóa/phiên bản đã chấp nhận trước với 80.000, nay đổi tiền |

Tại 10:12, đối tác xác nhận chính lần gửi PT-K đã tạo VD-K lúc 10:02, đúng hai kiện và COD 300.000. Báo cáo v2 được lưu. Không có lỗi hay thay đổi khác. Tại 10:13, màn hình lấy bảng tổng v2 nhưng liên kết tải xuống vẫn trả chi tiết v1; khách đồng thời gửi lại nguyên tệp với cùng ý định, phiên bản và dữ liệu. Việc tạo của H/K đã hoàn tất, chỉ khâu trả báo cáo có lỗi đồng bộ phiên bản.

Yêu cầu đầu ra:

1. Lập hai bảng tổng theo dòng và theo yêu cầu tại 10:05/v1 và 10:12/v2. Mỗi dòng chỉ được đếm một lần dù có hai lỗi.
2. Lập bảng chi tiết v2 đủ T01–T07, gồm kết quả, mã theo dõi và việc tiếp theo; xác định số yêu cầu, số kiện và COD kế hoạch mới được chấp nhận trong lượt. Không tính J là mới.
3. Chỉ ra cách xử lý lỗi màn hình/tải xuống và lần gửi lại; nêu ba tiêu chí nghiệm thu để không phát sinh thêm hàng, COD hoặc việc lấy.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** theo dòng là chấp nhận mới 2, từ chối 3, dùng kết quả cũ 1, tổng 6. Theo yêu cầu là mới 1, từ chối 2, cũ 1, tổng 4. R5 không sai riêng nhưng bị chặn theo nhóm D. Chỉ A là một yêu cầu mới với hai kiện, không phải ba yêu cầu mới vì có ba dòng “không có lỗi định dạng”.

| Bảng theo dòng | ACCEPTED_NEW | REJECTED_VALIDATION | REPLAY_EXISTING | Tổng |
| --- | ---: | ---: | ---: | ---: |
| Sáu dòng nguồn | 2 | 3 | 1 | 6 |

| Bảng theo yêu cầu | ACCEPTED_NEW | REJECTED_VALIDATION | REPLAY_EXISTING | Tổng |
| --- | ---: | ---: | ---: | ---: |
| A, B, C, D | 1 | 2 | 1 | 4 |

2. **Bài 2:** A trả đối tượng đã có; B trả lỗi đã biết hoặc kết quả kiểm lại cùng dữ liệu theo hợp đồng, không coi là bản sửa; C giữ mã tra cứu đến khi xác nhận và gắn VD-C vào hồ sơ cũ. Kiểm phạm vi kiện/COD phản hồi trước khi phát hành việc. Gửi lặp không tăng số vận đơn của A/C; báo cáo phục hồi có đủ ba yêu cầu và liên kết lần đầu/lần gửi lại.

| Yêu cầu | Khi gửi lại nguyên tệp | Sau xác nhận có căn cứ | Cổng trước khi phát hành việc |
| --- | --- | --- | --- |
| A | Trả VD-A đã có, không tạo mới | Giữ cùng đối tượng và lịch sử | Không mở thêm việc lấy từ lần gửi lại |
| B | Trả lỗi tổng COD, chưa chấp nhận | Chưa có bản sửa nên không tự đổi sang đạt | Khách chốt dữ liệu và đi qua quy trình sửa/kiểm lại |
| C | Còn chờ, giữ mã lần gửi đầu | Liên kết VD-C với lần gửi cũ sau khi phạm vi khớp | Kiểm xác nhận đúng kiện/COD và điều kiện dịch vụ rồi phát hành việc một lần |

3. **Bài 3:** giữ yêu cầu đã chấp nhận hai kiện, tổng COD kế hoạch 600.000; thực nhận/giao chỉ E1, E2 còn chưa bàn giao. Thực thu 420.000, quỹ nhận 410.000, chênh 10.000. Bản gửi lại không tạo khoản thu thứ hai; bản tin đến muộn không kéo lùi E1; báo cáo nhập không bị giảm còn một kiện; 180.000 chưa thu của E2 không được cộng vào tiền thiếu nộp.

4. **Bài 4 — Cùng một tập nguồn, hai mốc kết quả:** báo cáo đúng như sau. H có hai dòng nhưng một yêu cầu; K cũng vậy. Hai lỗi của I nằm trong một kết quả dòng và một yêu cầu bị từ chối, không được cộng thành hai.

| Mốc và cấp đếm | ACCEPTED_NEW | REJECTED_VALIDATION | REPLAY_EXISTING | PENDING_CONFIRMATION | CONFLICT | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10:05/v1 — dòng | 2 | 1 | 1 | 2 | 1 | 7 |
| 10:05/v1 — yêu cầu | 1 | 1 | 1 | 1 | 1 | 5 |
| 10:12/v2 — dòng | 4 | 1 | 1 | 0 | 1 | 7 |
| 10:12/v2 — yêu cầu | 2 | 1 | 1 | 0 | 1 | 5 |

| Dòng v2 | Kết quả | Mã theo dõi | Việc tiếp theo |
| --- | --- | --- | --- |
| T01 | ACCEPTED_NEW | H v2, H1, VD-H | Theo dõi H1 trong phạm vi đã chốt; không tạo lại |
| T02 | ACCEPTED_NEW | H v2, H2, VD-H | Theo dõi H2 cùng yêu cầu; không mở yêu cầu thứ hai |
| T03 | REJECTED_VALIDATION | I v1, IMP-84/T03 | Trả cả CONTACT_REQUIRED và OUT_OF_ZONE; sửa/xác minh dịch vụ trước bản sửa |
| T04 | REPLAY_EXISTING | J v1, J1, VD-J | Dùng đối tượng cũ; không cộng vào sản lượng mới |
| T05 | ACCEPTED_NEW | K v1, K1, VD-K, PT-K | Theo dõi K1 từ lần gửi 10:02 đã được xác nhận |
| T06 | ACCEPTED_NEW | K v1, K2, VD-K, PT-K | Theo dõi K2, giữ cùng phạm vi hai kiện |
| T07 | CONFLICT | L v1, bản cũ và IMP-84/T07 | Đối chiếu thay đổi 80.000 thành 90.000 theo quy trình sửa; không ghi đè |

Ở v1 có một yêu cầu mới H, hai kiện và COD kế hoạch 600.000. Ở v2 có hai yêu cầu mới H/K, bốn kiện, COD kế hoạch **600.000 + 300.000 = 900.000**; không phải 1.150.000 nếu cộng nhầm J, cũng chưa phải tiền thực thu. K được xác nhận muộn nhưng thuộc lần gửi cũ, không phải một yêu cầu mới phát sinh lúc 10:12.

Phải phát hành lại hoặc sửa liên kết để màn hình và chi tiết cùng RESULT/phiên bản/mốc v2; v1 vẫn giữ như ảnh chụp lịch sử, không âm thầm sửa nội dung dưới cùng một định danh v1. Trong lúc chưa cung cấp bộ báo cáo nhất quán, nói rõ báo cáo đang phục hồi và giữ mã tra cứu; không phát hành một tệp ghép tổng v2 với chi tiết v1. Lần gửi lại nguyên nội dung trả liên kết H/J/K đã có và lỗi/xung đột đúng phạm vi, không tạo một lượt lấy hoặc COD mới.

Ba tiêu chí nghiệm thu: (a) gửi lại IMP-84 không tăng số vận đơn H/J/K hoặc số việc lấy đã có, vì chỉ khâu trả báo cáo lỗi; (b) khi tải v2, truy được đúng bảy dòng, tổng bảy dòng/năm yêu cầu và vết K chuyển kết quả từ v1, không thiếu T06 hoặc đếm T03 hai lần; (c) lần phục hồi không sửa COD của L hay phát sinh khoản thực thu, và tập kế hoạch mới vẫn là H/K với 900.000. Khi chưa có bằng chứng bàn giao, không kiện nào tự lên đã lấy/giao chỉ nhờ báo cáo đã phục hồi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác nhận nhận tệp không được dùng làm bằng chứng đã chấp nhận dịch vụ hoặc nhận giữ hàng?
2. Khi một dòng đúng định dạng nhưng tổng COD của yêu cầu nhiều kiện sai, kết quả dòng và quyết định nhóm nên thể hiện thế nào?
3. Một yêu cầu có ba lỗi nghiệp vụ thì được tính thành bao nhiêu yêu cầu lỗi? Cần giữ những gì để khách sửa đủ?
4. Vì sao phản hồi có mã vận đơn cũ chưa đủ để tăng chỉ tiêu yêu cầu mới của lượt nhập?
5. Mất phản hồi của đối tác khác với bị từ chối có căn cứ ở điểm nào, và điều phối phải tránh hành động gì?
6. Khi một kiện chưa bàn giao nhưng đã có COD kế hoạch, khoản đó có thể được gọi là tiền thiếu nộp không? Giải thích ranh giới cần đối chiếu.

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Nhận tệp chỉ xác nhận dữ liệu đã lưu.** Chấp nhận dịch vụ cần quyết định với phạm vi hợp lệ; nhận giữ cần bằng chứng bàn giao của đúng kiện. Các tầng có điều kiện và chủ thể khác nhau nên không suy kết quả tầng sau từ tầng trước.
2. **Giữ hai lớp kết quả, không mâu thuẫn hóa chúng:** kiểm riêng của dòng có thể đạt nhưng quyết định nhóm vẫn chưa chấp nhận vì COD chưa nhất quán. Ghi lỗi nhóm và liên kết từng dòng bị chặn; không tự tạo riêng kiện đạt khi chưa có cấu hình tách được chấp thuận.
3. **Một yêu cầu lỗi, không phải ba.** Kết quả nguồn có một định danh, danh sách ba lỗi với phạm vi/vị trí và hành động cần làm. Chỉ tiêu số lỗi có thể là ba nếu được đặt tên riêng, nhưng không được làm tăng số yêu cầu hoặc số dòng bị lỗi.
4. **Mã cũ xác nhận quan hệ với đối tượng đã có, không xác nhận đã tạo mới trong lượt này.** Cần nhận diện ý định, phiên bản và nguồn để trả REPLAY_EXISTING đúng phạm vi; lịch sử giao hiện tại của vận đơn cũng không bị reset về chờ lấy.
5. **Mất phản hồi để lại kết quả chưa biết, còn từ chối có căn cứ xác nhận yêu cầu chưa được chấp nhận trong phạm vi nêu rõ.** Với kết quả chưa biết, giữ mã lần gửi và công việc xác minh, không tạo bằng khóa khác hoặc phát hành việc lấy chỉ dựa vào suy đoán đã thất bại/thành công.
6. **Không.** COD kế hoạch là số dự kiến thu nếu điều kiện giao được đáp ứng; thiếu nộp chỉ được đối chiếu giữa khoản đã thực thu được xác nhận và tiền thực bàn giao/quỹ nhận theo cùng phạm vi. Chưa thu không tự thành tiền người giao đang giữ.

</details>

## Checklist nghiệm thu

- [ ] Nhãn nhận tệp, kiểm tra, chấp nhận dịch vụ và nhận giữ có điều kiện đạt riêng, không tự kéo trạng thái tầng sau.
- [ ] Mỗi dòng nguồn liên kết được lượt nhập, yêu cầu, phiên bản và kiện; vị trí trong tệp không thay khóa nghiệp vụ.
- [ ] Tổng theo dòng và theo yêu cầu cùng đối chiếu được với tập nguồn, không đếm một dòng nhiều lần theo số lỗi.
- [ ] Ranh giới chấp nhận trọn yêu cầu nhiều kiện được nêu rõ; lỗi phạm vi/COD không bị bỏ qua vì một dòng riêng đạt.
- [ ] Bản gửi lại đúng ý định trả đối tượng cũ; cùng phiên bản khác nội dung có đường xử lý xung đột, không ghi đè.
- [ ] Mục chưa biết kết quả giữ mã tra cứu, người xử lý và hạn/chuyển cấp theo chính sách; không tự kết luận từ thời gian chờ.
- [ ] Bảng tổng, chi tiết và bản tải xuống có cùng định danh kết quả, phiên bản và mốc chốt; bản cũ vẫn truy được.
- [ ] Phục hồi khâu phát hành báo cáo không tạo thêm vận đơn, lịch lấy, nghĩa vụ COD hoặc reset hàng đã được nhận giữ.
- [ ] COD kế hoạch mới, tiền thực thu và tiền thực nộp được đối chiếu trên tập riêng; kiện chưa giao không tạo thiếu nộp giả.
- [ ] Tệp kết quả chỉ cho đúng tài khoản xem dữ liệu cần sửa; dữ liệu nguồn không trở thành công thức/hành động khi mở báo cáo.

## Ghi nhớ khi chốt thiết kế

Phản hồi tốt giúp ba người làm đúng việc: chủ hàng sửa đúng phần chưa được chấp nhận, điều phối chỉ thực hiện phạm vi đã chốt, và đối soát truy được hàng/tiền theo bằng chứng. Hãy kiểm đếm ở đúng cấp, giữ trạng thái chưa biết khi mất phản hồi và lưu quan hệ giữa bản nguồn, bản sửa, đối tượng đã có cùng phiên bản báo cáo. Một tệp hỗn hợp không nên buộc cả mạng logistics phải tự đoán màu xanh hoặc màu đỏ đang có nghĩa gì.

## Tài liệu tham khảo

- [FedEx Ship API Documentation](https://developer.fedex.com/api/en-vn/catalog/ship/docs.html): tra phần kiểm tra trước tạo và xử lý bất đồng bộ để phân biệt lỗi kiểm tra với kết quả tạo vận chuyển. Các trạng thái và ngưỡng của tình huống trong bài là mô hình riêng, không phải schema FedEx.
- [Stripe API: Idempotent requests](https://docs.stripe.com/api/idempotent_requests): tham khảo nguyên tắc nhận diện lần gửi lại và phát hiện cùng khóa nhưng khác tham số; không sao chép thời hạn lưu khóa hay quy tắc thanh toán sang hợp đồng logistics.
- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra khái niệm dữ liệu sự kiện theo dõi để tách lịch sử quét/bằng chứng khỏi quyết định tiếp nhận tệp. Chuẩn không thay thế quy tắc phân bổ COD của từng doanh nghiệp.
