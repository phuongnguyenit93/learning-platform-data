# Hủy hoặc điều chỉnh sự kiện mà vẫn giữ lịch sử kiểm tra

> Sửa một bản ghi sai không làm cho hàng hóa hay tiền thực tế quay ngược lại. Khi hủy hiệu lực hoặc điều chỉnh sự kiện logistics, phải giữ được điều đã được ghi ban đầu, căn cứ sửa, người quyết định và ảnh hưởng lên từng phần hàng; không dùng nút “hủy” để xóa dấu vết hoặc đóng luôn trách nhiệm còn mở.

## Mục tiêu học tập

- Phân biệt sửa khẳng định sai, sửa thuộc tính và một quyết định nghiệp vụ mới sau giao nhận.
- Xác định đúng sự kiện đích, phạm vi kiện và thẩm quyền cho từng phần hàng hoặc COD cần điều chỉnh.
- Thiết kế hồ sơ sửa có căn cứ, dấu vết trước/sau và trạng thái áp dụng nội bộ, đối tác.
- Tính lại kết quả hiện hành khi bản sửa, bản gốc và sự kiện giao thật đến khác thứ tự.
- Đối chiếu thực thu, tiền quỹ nhận và nghĩa vụ còn mở mà không tạo hoàn tiền hoặc chênh lệch giả.

## Bối cảnh và phạm vi

Một nhân viên có thể quét nhầm kiện, gắn nhầm bằng chứng giao hoặc nhập sai số tiền. Thiết bị mất mạng có thể gửi lại bản tin cũ sau khi sai sót đã được xử lý. Nếu hệ thống chỉ sửa đè trạng thái hiện tại, người vận hành không giải thích được vì sao khách từng nhận thông báo “đã giao”, ai đã thay đổi kết quả và số liệu nào đã được dùng khi đối soát.

Bài học xây dựng cách phân tích nghiệp vụ cho những tình huống đó. Mã hồ sơ, thời điểm, số tiền và quy tắc phê duyệt dưới đây là dữ liệu giả định của một doanh nghiệp học tập. Các trường mẫu là thiết kế nghiệp vụ minh họa, không phải schema EPCIS hoặc yêu cầu bắt buộc của mọi đơn vị vận chuyển.

## 1. Xác định điều đang cần hủy hoặc sửa

Trong vận hành, từ “hủy” có ít nhất bốn nghĩa khác nhau. Không phân biệt chúng sẽ khiến cùng một thao tác vừa bị hiểu là sửa dữ liệu, vừa bị hiểu là dừng dịch vụ.

| Tình huống | Bản chất | Cách biểu diễn phù hợp | Điều không được suy ra |
| --- | --- | --- | --- |
| Đã ghi giao thành công cho nhầm kiện | Một khẳng định trong dữ liệu không đúng | Hồ sơ tuyên bố bản ghi sai, gắn đích và căn cứ; xác nhận kết quả đúng nếu biết | Kiện đã quay về kho hoặc tiền đã được hoàn |
| Đã nhập sai địa điểm của một lần nhận thực tế | Sự việc có xảy ra nhưng một thuộc tính sai | Bản điều chỉnh liên kết bản gốc và giá trị đúng được kiểm chứng | Toàn bộ lần nhận chưa từng xảy ra |
| Chủ hàng yêu cầu ngừng giao một kiện đang đi | Yêu cầu nghiệp vụ mới có thật | Sự kiện tiếp nhận yêu cầu, quyết định chấp thuận và nhiệm vụ xử lý tiếp | Xóa các lần nhận và vận chuyển đã diễn ra |
| Người nhận trả lại hàng sau khi đã nhận hợp lệ | Một diễn biến vật lý mới | Mở luồng thu hồi hoặc hoàn theo dịch vụ, liên kết giao trước | Giao trước là dữ liệu sai cần xóa |

Ví dụ, “hủy yêu cầu hoàn” trước khi xuất chặng hoàn khác với “hủy hiệu lực bản ghi xuất hoàn” vì nhân viên đã xác nhận nhầm. Nếu kiện đã thực sự bàn giao lên xe hoàn, rút yêu cầu không được tự đặt kiện trở lại bưu cục phát. Cần xác nhận khả năng dừng, bên đang giữ hàng và phương án bàn giao tiếp.

Câu hỏi đầu tiên của người phân tích không phải “cần thêm trạng thái HỦY ở đâu?” mà là: **sự việc thực tế không xảy ra, dữ liệu mô tả sai một phần, hay đang có một quyết định mới sau sự việc cũ?**

## 2. Tách đối tượng, phạm vi và các chiều kết quả

Một sự kiện phải được nhận diện cùng đối tượng và phạm vi mà nó khẳng định. Sửa một bản ghi của kiện không tự đồng nghĩa sửa mọi cấp liên quan.

- **Đơn hàng** biểu diễn nhu cầu thương mại và phần hàng cần thực hiện.
- **Kiện hàng** là đơn vị vật lý được nhận giữ, bàn giao hoặc giao nhận.
- **Vận đơn** xác định phạm vi dịch vụ vận chuyển theo mô hình của doanh nghiệp.
- **Lần giao** là một lượt thực hiện; kết quả có thể khác nhau giữa các kiện trong cùng lượt.
- **Khoản thu và bảng kê COD** theo dõi tiền thực thu, tiền nộp và phần đã đối chiếu; không thay thế kết quả hàng.

Vận đơn có ba kiện A, B, C; một POD ghi nhận A và B. Khi xác minh chỉ phần liên quan B sai, hồ sơ sửa phải chỉ rõ hệ thống có hỗ trợ điều chỉnh theo chi tiết hay phải tách khẳng định gốc thành các hồ sơ thay thế. Không được vô hiệu toàn bộ POD rồi làm mất bằng chứng giao A, cũng không được sửa danh sách kiện trong bản gốc mà không giữ được nội dung trước sửa.

Tách ít nhất ba lớp:

| Lớp | Ví dụ | Hệ quả khi điều chỉnh |
| --- | --- | --- |
| Bằng chứng và bản ghi nguồn | Bản quét, ảnh POD, xác nhận tiếp nhận, bản tin đối tác | Giữ bản đã nhận và dấu vết kiểm chứng; ghi quan hệ sửa sai |
| Kết quả nghiệp vụ được chấp nhận | K-A đã giao, K-B còn tại người giao | Chỉ thay đổi khi hồ sơ sửa đáp ứng quy tắc và thẩm quyền |
| Kết quả dẫn xuất | Tracking khách hàng, trạng thái vận đơn, báo cáo đúng hạn | Tính lại hoặc phát hành hiệu chỉnh theo phạm vi bị ảnh hưởng |

“Giữ lịch sử” không có nghĩa mọi dòng dữ liệu cũ vẫn có hiệu lực. Nó có nghĩa người được phép kiểm tra vẫn thấy được **bản nào từng được dùng, bản nào hiện bị loại khỏi kết luận và vì sao**.

## 3. Hồ sơ sửa sai cần đủ căn cứ và đủ liên kết

Đối với mỗi yêu cầu sửa, phải xác định được bản ghi đích trước khi xét quyền. Một ảnh chụp màn hình ghi “kiện đang sai trạng thái” chưa đủ để sửa nếu cùng kiện có nhiều lần giao.

### 3.1. Bộ dữ liệu nghiệp vụ tối thiểu

| Nhóm thông tin | Nội dung cần ghi | Tác dụng kiểm tra |
| --- | --- | --- |
| Định danh yêu cầu | Mã sửa sai riêng, nguồn gửi, mã tham chiếu của nguồn | Nhận ra bản gửi lại của cùng yêu cầu |
| Bản ghi đích | Mã sự kiện gốc, bên cấp mã, loại đối tượng và phạm vi chi tiết | Không sửa nhầm sự kiện hoặc mã trùng giữa hai đối tác |
| Mô tả vấn đề | Sai điều gì; giá trị trước sửa; loại hủy hiệu lực, sửa thuộc tính hoặc thay kết quả | Tránh yêu cầu chung chung “sửa cho đúng” |
| Kết quả đề nghị | Nội dung được xác nhận là đúng, hoặc nêu rõ chưa biết | Không bịa trạng thái thay thế cho đủ biểu mẫu |
| Căn cứ | Kiểm kê, đối chiếu bàn giao, POD, xác nhận các bên, tài liệu liên quan | Phân biệt báo cáo sai với sai đã được kiểm chứng |
| Người và quyền | Người đề nghị, kiểm tra, duyệt, đơn vị, phạm vi được giao | Chặn tự duyệt vượt quyền, nhất là kết quả giao và COD |
| Thời điểm | Lúc sự việc xảy ra, lúc nhận dữ liệu, lúc đề nghị, lúc duyệt và áp dụng | Giải thích dữ liệu đến muộn và báo cáo theo mốc chốt |
| Ảnh hưởng | Kiện, lần giao, vận đơn, khoản thu, bảng kê, thông báo và đối tác liên quan | Không bỏ sót kết quả dẫn xuất cần xử lý |
| Theo dõi thi hành | Kết quả áp dụng từng hệ thống, xác nhận tiếp nhận, lỗi và việc còn mở | Không nhầm duyệt xong với mọi nơi đã cập nhật |

Không ép người xử lý nhập một “giá trị đúng” khi bằng chứng mới chỉ chứng minh giá trị cũ sai. Chẳng hạn, đủ căn cứ kết luận K-B chưa được khách nhận nhưng chưa rõ đang ở xe nào thì kết quả đúng là **chưa có bằng chứng giao hợp lệ; đang xác minh nhận giữ**, không phải tự đoán K-B đã về bưu cục.

### 3.2. Phân biệt mã hồ sơ sửa với mã sự kiện

Trong thiết kế minh họa của bài này, mỗi hồ sơ sửa có mã riêng và tham chiếu bản ghi đích. Bản ghi xác nhận sự việc đúng, nếu được bổ sung, cũng có mã riêng; mã bản gửi lại không được tạo thêm lần sửa có hiệu lực.

Khi kết nối theo một chuẩn cụ thể phải dùng đúng ngữ nghĩa chuẩn đó, không áp nguyên mô hình nội bộ. Ví dụ, EPCIS có cơ chế khai báo lỗi và tham chiếu sự kiện hiệu chỉnh; cấu trúc nhận diện của cơ chế này có quy định riêng. Người phân tích cần chốt ánh xạ với đối tác thay vì mặc định mọi bản tin sửa đều phải có cách cấp mã giống hệ thống nội bộ.

Điểm cần giữ ở tầng nghiệp vụ là khả năng truy từ **quyết định sửa → khẳng định bị sửa → bằng chứng → kết quả hiện hành**, bất kể định dạng trao đổi được chọn.

## 4. Quy trình từ đề nghị đến áp dụng, không sửa trực tiếp từ báo lỗi

Quy trình sau là chính sách giả định dành cho sai sót ảnh hưởng nhận giữ, giao hàng hoặc COD. Những lỗi hiển thị ít rủi ro có thể có đường duyệt đơn giản hơn, nhưng vẫn phải giữ phạm vi và lịch sử.

```mermaid
flowchart TD
    A["Tiếp nhận đề nghị sửa và mã nguồn"] --> B["Xác định bản ghi đích cùng phạm vi"]
    B --> C{"Đã xử lý cùng yêu cầu?"}
    C -->|Có| D["Trả kết quả cũ, không áp dụng thêm"]
    C -->|Chưa| E["Giữ bản gốc và thu thập bằng chứng"]
    E --> F["Đối chiếu hàng, POD, lần giao và COD"]
    F --> G{"Đủ căn cứ và đúng thẩm quyền?"}
    G -->|Chưa| H["Giữ chờ, giao người xác minh"]
    H --> F
    G -->|Có| I["Phê duyệt nội dung và phạm vi ảnh hưởng"]
    I --> J["Áp dụng quan hệ sửa sai có kiểm soát"]
    J --> K["Tính lại kết quả và mở việc liên quan"]
    K --> L["Gửi hiệu chỉnh, theo dõi xác nhận"]
    L --> M["Đối chiếu sau sửa và lưu hồ sơ"]
```

### 4.1. Tiếp nhận không đồng nghĩa đã chấp thuận

Ngay khi có phản ánh đáng tin cậy, vận hành có thể gắn cờ tranh chấp và dừng một hành động rủi ro theo chính sách. Ví dụ, tạm không kết luận hoàn tất đối soát cho khoản đang bị khiếu nại. Cờ này là trạng thái xử lý hồ sơ, chưa phải tuyên bố chắc chắn sự kiện giao sai.

Nếu từ chối sửa, phải giữ lý do từ chối và căn cứ. Không xóa phản ánh chỉ vì kết quả hiện tại không đổi. Nếu chưa đủ dữ liệu, ghi điều cần bổ sung, người chịu trách nhiệm và thời điểm theo dõi, thay vì để yêu cầu ở nhãn “đang xử lý” vô thời hạn.

### 4.2. Duyệt đúng lớp nghĩa vụ

Người quản lý bưu cục có thể được quyền duyệt sửa kết quả giao của nhân viên thuộc đơn vị, nhưng không vì thế được sửa số tiền quỹ thực nhận. Một hồ sơ có thể có hai phần với hai quyết định: phần giao hàng đã được chấp thuận sửa, phần COD còn chờ bộ phận tiền kiểm chứng.

Không dùng quyền tạo dữ liệu để suy ra quyền duyệt sửa. Người có thể ghi lần quét thường ngày chưa chắc được vô hiệu bằng chứng bàn giao đã được bên nhận chấp nhận.

### 4.3. Kiểm lại trạng thái trước khi áp dụng

Từ lúc đề nghị đến lúc duyệt, kiện có thể đã được giao thật trong một lần mới. Vì vậy, không lưu sẵn lệnh “đặt K-B về ĐANG GIAO” rồi thực hiện nguyên lệnh sau nhiều giờ.

Tại thời điểm áp dụng phải đọc lại căn cứ hiện hành:

1. Bản ghi đích còn là khẳng định cần xử lý không?
2. Đã có yêu cầu sửa khác cùng phạm vi, kết quả mới hoặc chứng từ mới chưa?
3. Quyết định được duyệt còn đúng với phần việc đang mở không?
4. Kết quả sau sửa được tính từ những căn cứ hợp lệ nào?
5. Có hành động tiếp theo nào đã xảy ra ngoài hệ thống mà không thể tự đảo ngược?

Nếu hai quyết định xung đột, giữ cả hai hồ sơ và chuyển xác minh; không chọn quyết định đến máy chủ sau cùng chỉ vì dễ triển khai.

## 5. Tính lại kết quả nhưng không đảo ngược hàng và tiền bằng dữ liệu

Sau khi hủy hiệu lực một khẳng định sai, kết quả hiện tại phải được hình thành lại từ các căn cứ còn hợp lệ. Không đơn giản lấy “trạng thái trước bản ghi bị hủy” làm kết quả mới.

Ví dụ, sự kiện E-10 từng ghi sai K-B giao thành công. Sau đó E-20 ghi đúng K-B được khách nhận trong lần giao khác. Khi E-10 bị loại, E-20 vẫn là căn cứ hợp lệ; K-B vẫn đã giao, không quay lại đang vận chuyển.

### 5.1. Xem xét chuỗi phụ thuộc

Một sự kiện sai có thể đã tạo nhiều tác động:

| Tác động từng phát sinh | Cách xử lý cần xác định | Không làm tự động nếu chưa có căn cứ |
| --- | --- | --- |
| Đóng chi tiết lần giao | Tính lại chi tiết đó, giữ lịch sử quyết định | Đóng/mở toàn bộ lần giao của mọi kiện |
| Tổng hợp vận đơn đã giao đủ | Tổng hợp lại đúng tập kiện và phiên bản phạm vi | Đánh dấu mọi kiện chưa giao |
| Gửi thông báo cho khách | Lập thông báo hiệu chỉnh theo quyền và kênh của quy trình | Xóa dấu gửi cũ hoặc nhắn lại nhiều lần |
| Ghi dòng COD không có giao dịch thật | Chuyển hồ sơ cho người có quyền sửa tiền, liên kết bằng chứng | Trừ khỏi tiền quỹ chỉ vì trạng thái giao bị sửa |
| Bàn giao kiện tiếp theo đã xảy ra | Rà soát bằng chứng của bàn giao mới và bên đang giữ | Xóa nhận giữ thực tế để khớp một chuỗi đẹp |
| Báo cáo đã chốt hoặc gửi đối tác | Phát hành phiên bản hiệu chỉnh, lưu bản đã chốt | Âm thầm thay số của bản báo cáo cũ |

Trong bài học, “không xóa bản gốc” áp dụng cho lịch sử nghiệp vụ phục vụ kiểm tra. Quyền xem, thời hạn lưu, xử lý thông tin cá nhân và việc loại bỏ dữ liệu khi hết thời hạn phải theo chính sách riêng. Giữ dấu vết không có nghĩa công khai ảnh POD hoặc cho mọi nhân viên xem dữ liệu người nhận.

### 5.2. Sửa nhận định về tiền khác với hoàn tiền

Nếu TC-01 chỉ là bản ghi sai rằng đã thu 300.000 đồng, đã xác minh không hề thu, việc vô hiệu khẳng định TC-01 không tạo giao dịch hoàn 300.000 đồng. Nếu đã thu thật rồi cần trả lại cho khách, đó là giao dịch hoàn tiền mới, cần căn cứ, quyền và xác nhận riêng.

Nếu nhân viên đã nộp tiền thật, sửa kết quả giao không được tự giảm số tiền quỹ đã xác nhận nhận. Tài chính phải giải thích tiền đó thuộc khoản nào, cần phân bổ lại hay hoàn trả theo quy trình. Hai phía số liệu phải nối được, không được ép cân bằng bằng cách sửa cả kết quả hàng lẫn tiền cho cùng một con số.

## 6. Quét trùng, dữ liệu sai thứ tự và mất kết nối

Mỗi nguồn có thể gửi cùng dữ kiện nhiều lần. Cần phân biệt các tình huống sau để quyết định đúng.

| Vấn đề | Dấu hiệu nghiệp vụ | Quy tắc trong mô hình học tập |
| --- | --- | --- |
| Gửi lại bản tin cũ | Cùng nguồn, cùng mã sự kiện, cùng nội dung | Giữ dấu nhận lại; không tạo thêm kết quả, khoản thu hay hồ sơ sửa |
| Cùng mã nhưng nội dung khác | Nguồn cố sửa nội dung dưới mã cũ, hoặc lỗi đồng bộ | Lưu xung đột để kiểm tra, không âm thầm thay bản cũ |
| Sự kiện mới hợp lệ đến muộn | Có sự việc, phạm vi và bằng chứng khác; thời điểm phát sinh trước thời điểm nhận | Xét quan hệ nghiệp vụ, không áp quy tắc “đến sau thắng” |
| Bản sửa đến trước bản gốc ở đối tác | Đối tác chưa nhận được sự kiện đích | Giữ chờ liên kết hoặc xử lý theo hợp đồng trao đổi; không sửa một hồ sơ đoán từ mã kiện |
| Bản gốc đã bị hủy hiệu lực được gửi lại | Đã có quyết định sửa được chấp nhận cho đúng đích | Không làm bản gốc có hiệu lực trở lại chỉ vì nhận lại |
| Cùng yêu cầu sửa được gửi nhiều lần | Cùng mã hồ sơ sửa và kết quả đã tồn tại | Trả lại kết quả đã xử lý; không trừ tiền hoặc gửi thông báo lần nữa |

Với thiết bị mất mạng, cần biết lúc sự việc được nhân viên ghi nhận, lúc gửi, lúc hệ thống nhận và lúc được chấp nhận vào kết luận. Đồng hồ thiết bị lệch không tự được coi là nguồn thời gian đúng; phải có chính sách kiểm chứng khi thời điểm quyết định quyền sửa, hạn giao hoặc hiệu lực phân công.

Người phân tích cũng cần mô tả trạng thái trung gian. Một hồ sơ đã được trung tâm duyệt nhưng đối tác chưa xác nhận cập nhật phải hiện **đã áp dụng nội bộ, chờ xác nhận đối tác**, không được báo “đã sửa hoàn toàn”. Nếu đối tác không có API hiệu chỉnh, quy trình có thể cần kênh xử lý đã được thỏa thuận; hạn chế tích hợp không cho phép bỏ qua sai lệch.

## 7. Ví dụ hoàn chỉnh: sửa giao nhầm mà không tạo giao trùng hoặc xóa COD thật

### 7.1. Đầu vào và quy tắc được chấp thuận

Đơn DH-408 có vận đơn VD-408 với ba kiện độc lập. Chủ hàng cho phép giao theo kiện và thu COD theo phân bổ sau, không tính phí vận chuyển vào COD:

| Kiện | COD được phân bổ | Bằng chứng cần có khi giao |
| --- | ---: | --- |
| K-A | 400.000 đồng | POD gắn K-A, lần giao và người nhận hợp lệ |
| K-B | 300.000 đồng | POD gắn K-B, lần giao và người nhận hợp lệ |
| K-C | 200.000 đồng | POD gắn K-C, lần giao và người nhận hợp lệ |
| Tổng | 900.000 đồng | Không suy giao đủ từ một POD của một kiện |

Nhân viên G-01 nhận đủ ba kiện cho lần giao LG-01. Sửa kết quả giao cần người kiểm tra vận hành duyệt. Sửa khẳng định COD cần người kiểm tra tiền duyệt riêng. Bản ghi nguồn và quyết định không bị ghi đè; kết quả hiện tại chỉ sử dụng khẳng định còn hợp lệ.

Phần tiền nộp được xác nhận sau khi đã giao A và B. K-C bị khách từ chối và được chủ hàng duyệt hoàn; chưa thu COD của K-C. Các thời điểm dưới đây dùng cùng múi giờ UTC+07:00 và ngày giả định D, trừ khi ghi D+1.

### 7.2. Nhật ký và quyết định sửa

| Thời điểm | Hồ sơ và sự việc | Cách xử lý đúng |
| --- | --- | --- |
| D 09:00 | G-01 xác nhận nhận đủ A, B, C; có bảng kê BG-01 | G-01 là bên nhận giữ được xác nhận của ba kiện |
| D 10:00 | E-A ghi A giao hợp lệ trong LG-01; TC-A xác nhận thực thu 400.000 | A đã giao; thực thu 400.000 |
| D 10:05 | E-B-SAI ghi B giao thành công; gắn POD không khớp và TC-B-SAI khẳng định thu 300.000 | Hệ thống cũ đã đưa hai khẳng định sai vào kết quả; cần sửa có căn cứ, không che giấu việc này |
| D 10:10 | E-C ghi C bị từ chối, không thu tiền; kiện còn tại G-01 | C chưa giao; giữ nguyên kết quả của lần thực hiện này |
| D 11:05 | Sau mất mạng, máy chủ nhận lại E-B-SAI cùng nội dung | Không ghi thêm một lần giao hoặc khoản thu |
| D 11:30 | Kiểm tra xác nhận B vẫn nguyên kiện tại G-01, chưa bàn giao khách; POD không phải bằng chứng của B; không có tiền thu B | Lập COR-G và COR-T cùng tham chiếu E-B-SAI/TC-B-SAI đúng phạm vi; giữ riêng việc duyệt hàng và tiền |
| D 11:50 | COR-G được duyệt và áp dụng | Loại khẳng định giao B sai khỏi kết luận; B chưa có kết quả giao hợp lệ, nhận giữ tại G-01 đã được xác minh |
| D 12:10 | COR-T được bộ phận tiền duyệt và áp dụng, xác nhận không có giao dịch tiền B tại 10:05 | TC-B-SAI không còn được tính là thực thu; không tạo một khoản hoàn 300.000 |
| D 12:30 | Chủ hàng duyệt hoàn K-C | Có lệnh hoàn, chưa có kết quả nhận hoàn |
| D 14:00 | Bên hoàn nhận C theo BG-H-01 | C đã chuyển nhận giữ sang luồng hoàn, không còn tại G-01 |
| D 15:00 | LG-02 giao B hợp lệ, E-B-THAT và POD-B-02 đầy đủ; TC-B-THAT xác nhận thực thu 300.000 | B đã giao theo LG-02; thực thu cộng A và B là 700.000 |
| D 16:00 | Đối tác nhận COR-G sau khi đã nhận E-B-THAT | Vô hiệu E-B-SAI nhưng vẫn giữ kết quả giao từ E-B-THAT; không đặt B về đang giao |
| D 17:00 | Quỹ xác nhận G-01 nộp 690.000 trên BK-01, không có phí được khấu trừ | Mở chênh lệch thiếu nộp 10.000; không sửa thực thu khách xuống 690.000 |
| D+1 09:00 | Chủ hàng nhận C hoàn, chứng từ NH-H-01 đúng phạm vi | C hoàn tất nhận hoàn; không tự đóng chênh lệch COD của BK-01 |

Việc kiểm tra B tại 11:30 trong tình huống đã đủ căn cứ xác nhận chưa bàn giao khách. Nếu ngoài thực tế mới chỉ thấy một phản ánh của nhân viên thì chưa được kết luận tương tự; phải giữ hồ sơ chờ xác minh. Quy tắc của ví dụ cũng không tự quy trách nhiệm bồi thường cho G-01 chỉ vì từng giữ kiện.

### 7.3. Sản phẩm đầu ra sau khi nhận hoàn và chốt bảng kê

| Phạm vi | Kết quả hợp lệ hiện tại | Hồ sơ không còn dùng để kết luận | Việc còn mở |
| --- | --- | --- | --- |
| K-A | Đã giao, POD-A, thực thu 400.000 | Không có sửa sai trong tình huống | Khoản thu được nối vào bảng kê nộp |
| K-B | Đã giao trong LG-02, thực thu 300.000 | E-B-SAI và TC-B-SAI, có COR-G/COR-T giải thích | Không có lần giao hay khoản thu thứ hai do bản gửi lại |
| K-C | Đã nhận hoàn, thực thu 0 | Không hủy sự kiện từ chối hay bàn giao hoàn đúng | Xử lý thương mại tiếp theo nếu thỏa thuận yêu cầu |
| VD-408 | Kết quả hỗn hợp: A/B giao, C hoàn; không phải giao đủ ba kiện | Bản tổng hợp trước sửa phải được nhận diện là phiên bản cũ | Không che hồ sơ COD trong nhãn đã kết thúc luồng hàng |
| BK-01 | Thực thu cần nộp 700.000, quỹ nhận 690.000 | Khẳng định thu sai 300.000 không được cộng lại | Chênh lệch cần xử lý 10.000 |

COD kế hoạch 200.000 của C chưa từng được thu. Nó không phải khoản nhân viên đã thu rồi làm thiếu. Tổng “thiếu 210.000” do lấy 900.000 trừ 690.000 là sai cơ sở đối chiếu; phải tách phần chưa thu do không giao C khỏi chênh lệch nộp tiền 10.000.

### 7.4. Vì sao cần thiết kế như vậy?

1. **Sửa theo khẳng định đích:** COR-G trỏ E-B-SAI, không trỏ chung “trạng thái B”. Nhờ vậy, khi bản sửa đến muộn, E-B-THAT vẫn được chấp nhận.
2. **Tách hai quyền phê duyệt:** sửa giao không tự làm biến mất khoản tiền đang được báo là đã thu; phần tiền được kiểm tra và quyết định riêng.
3. **Giữ phạm vi từng kiện:** A không mất kết quả giao khi sửa B; C không quay về người giao sau khi đã được bên hoàn nhận.
4. **Phân biệt sự việc với nhận định:** TC-B-SAI là khẳng định tiền sai, còn BK-01 là tiền quỹ đã nhận thật. Không cân bằng hai bên bằng sửa đè.
5. **Đối tác có xác nhận riêng:** hồ sơ có mốc áp dụng nội bộ và mốc đối tác tiếp nhận. Khoảng lệch giữa hai bên là việc cần theo dõi, không phải lý do giả định dữ liệu đã thống nhất.

Nếu COR-G bị gửi lại tại 16:05, kết quả không đổi và không phát hành thêm một thông báo hiệu chỉnh cho cùng mã xử lý. Nếu sau đó có phản ánh POD-B-02 cũng sai, phải mở một hồ sơ mới trỏ đúng E-B-THAT và kiểm chứng; không kéo dài COR-G sang bản ghi khác.

## 8. Quy tắc nghiệm thu cho chức năng sửa sai

Bộ tiêu chí dưới đây chuyển thiết kế thành điều kiện quan sát được. Các mã hồ sơ dùng theo ví dụ, nhưng có thể thay bằng dữ kiện kiểm thử tương đương.

| Mã | Điều kiện và thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| NT-01 | Gửi đề nghị thiếu mã sự kiện đích nhưng có mã vận đơn nhiều kiện | Không tự chọn một sự kiện; trả phần cần xác định hoặc đưa vào chờ xác minh |
| NT-02 | Người không có quyền đề nghị hủy hiệu lực giao B | Không áp dụng; lưu người yêu cầu và lý do từ chối |
| NT-03 | Duyệt COR-G chỉ cho E-B-SAI | Bản gốc vẫn đọc được theo quyền, quan hệ sửa hiển thị rõ; kết quả A không đổi |
| NT-04 | Sau COR-G, gửi lại E-B-SAI cùng nội dung | Không khôi phục hiệu lực, không cộng lượt giao hoặc TC-B-SAI |
| NT-05 | Nhận cùng mã E-B-SAI nhưng nội dung khác | Tạo dấu xung đột cần xử lý; không thay thế âm thầm nội dung đã nhận |
| NT-06 | Nhận COR-G sau E-B-THAT | B vẫn đã giao từ LG-02; lịch sử thể hiện bản giao cũ sai |
| NT-07 | Chỉ duyệt phần giao, chưa duyệt phần tiền | Hồ sơ tiền còn chờ và được thấy độc lập; không tuyên bố mọi ảnh hưởng đã hoàn tất |
| NT-08 | Chấp thuận COR-T do chưa hề có tiền thu tại sự kiện sai | Loại khoản khẳng định sai khỏi tổng phù hợp; không tạo hoàn tiền giả |
| NT-09 | Đã có khoản quỹ thực nhận 690.000 | Không tự đổi số quỹ; đối chiếu 700.000 với 690.000 và mở thiếu nộp 10.000 |
| NT-10 | Đối tác chưa xác nhận bản sửa | Hiển thị rõ chờ xác nhận, mã liên quan và người theo dõi; không đánh dấu đồng bộ xong |
| NT-11 | Truy báo cáo đã chốt trước 11:50 và báo cáo hiệu chỉnh sau 12:10 | Nhận ra phiên bản, mốc dữ liệu và lý do chênh lệch; không giả vờ bản trước chưa từng tồn tại |
| NT-12 | Hai người duyệt hai đề nghị mâu thuẫn cùng phạm vi | Chặn ghi đè hoặc chuyển xác minh theo quy tắc; lưu cả hai quyết định và kết quả xử lý |

Để kiểm tra có ý nghĩa, phải quan sát cả màn hình tracking, chi tiết lần giao, danh sách bên nhận giữ, số liệu COD và trạng thái xác nhận của đối tác. Chỉ thấy một ô trạng thái đổi đúng chưa chứng minh chức năng đã xử lý đủ ảnh hưởng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Xóa bản quét sai rồi nhập lại | Không giải thích được thông báo cũ, người sửa hoặc số liệu đã dùng | Giữ bản nguồn theo quyền, thêm hồ sơ sửa và liên kết kết quả thay thế |
| Coi “hủy” là quay về trạng thái trước đó | Kiện có bàn giao hoặc giao mới vẫn bị lùi; sai bên giữ hàng | Tính kết quả từ căn cứ còn hợp lệ và xác minh việc đã xảy ra sau bản bị sửa |
| Sửa toàn vận đơn khi chỉ một kiện sai | Mất kết quả đúng của các kiện khác | Chốt phạm vi theo kiện/chi tiết; tổng hợp lại sau khi sửa đích |
| Duyệt giao sai rồi tự xóa tiền thu | Mất dấu dòng tiền thật hoặc tạo chênh lệch không người chịu xử lý | Tách quyết định hàng và tiền, kiểm giao dịch thật và quyền duyệt |
| Cho bản tin đến cuối cùng thắng | Sửa muộn làm mất kết quả giao mới hoặc khôi phục bản đã bị vô hiệu | Xét đích, quan hệ sửa, thời điểm và hiệu lực, không chỉ giờ nhận |
| Cho phép sửa lý do sau duyệt mà không lưu phiên bản | Quyết định không còn căn cứ như lúc được chấp thuận | Bổ sung hồ sơ hoặc phiên bản điều chỉnh có người và thời điểm, giữ nội dung đã duyệt |
| Báo đã sửa xong ngay sau lưu nội bộ | Đối tác, báo cáo hoặc khách vẫn đang dùng kết quả cũ | Theo dõi thi hành từng đích và xác nhận đối chiếu, giữ việc chưa xong |
| Hiện mọi ảnh POD trong nhật ký chung | Lộ dữ liệu người nhận cho người không cần xem | Phân quyền nội dung chứng cứ, hiển thị tham chiếu và kết quả kiểm phù hợp vai trò |

## Bài thực hành

Các bài sau độc lập với ví dụ VD-408; không cộng số liệu giữa các bài.

### Bài 1. Chọn đúng loại nghiệp vụ

Vận đơn VD-T1 có kiện K-1. Kiện đã thực sự được khách nhận lúc 09:00, POD hợp lệ và khách đã trả 150.000 đồng. Lúc 14:00 khách được chủ hàng chấp thuận trả hàng vì chọn nhầm sản phẩm; chưa có người lấy lại hàng.

Hãy ghi rõ: có nên hủy hiệu lực sự kiện giao 09:00 không, cần mở hồ sơ gì, ai đang giữ kiện và có thể ghi đã hoàn 150.000 đồng ngay hay không. Đầu ra là bảng bốn dòng gồm kết luận, căn cứ và việc cần làm tiếp.

### Bài 2. Bản sửa đến muộn sau một kết quả đúng

Kiện K-2 có E-01 ghi giao thành công sai lúc 10:00. Sau xác minh, yêu cầu C-01 được duyệt chỉ nhằm vô hiệu E-01. E-02 ghi giao thực tế hợp lệ trong LG-02 lúc 15:00. Đối tác nhận E-02 lúc 15:05 nhưng đến 16:00 mới nhận C-01, rồi 16:03 nhận lại E-01 không đổi nội dung.

Hãy lập bảng trạng thái hiện tại và căn cứ tại 15:05, 16:00, 16:03. Chỉ ra hồ sơ nào cần giữ, bản nào không còn dùng để kết luận và vì sao không được thực hiện lệnh “về đang giao”.

### Bài 3. Tách sửa sai tiền khỏi chênh lệch nộp tiền

Vận đơn VD-T3 có K-X COD 250.000 và K-Y COD 450.000 đồng. X đã giao, thực thu 250.000; Y chưa giao nhưng bị nhập sai đã thu 450.000. Bộ phận có quyền xác minh không có khoản thu Y và duyệt vô hiệu khẳng định này. Quỹ thực nhận 240.000 từ nhân viên, không có phí hay khấu trừ được phép.

Hãy lập bảng gồm COD kế hoạch, thực thu hợp lệ, tiền quỹ nhận, chênh lệch nộp cần xử lý và phần COD chưa từng được thu. Nêu có tạo hoàn tiền 450.000 đồng hay không và hai chứng từ nào phải được giữ để kiểm tra.

### Bài 4. Sửa một phần POD và đối chiếu ảnh hưởng nhiều đích

Vận đơn VD-T4 có K-A COD 200.000 và K-B COD 300.000 đồng, được phép giao từng kiện. E-P lúc 09:00 ghi A và B đã giao trong LG-01, kèm hai khẳng định tiền riêng TC-A và TC-B. Kiểm tra lúc 10:00 xác nhận A thực sự đã giao và thu 200.000; B vẫn tại nhân viên, chưa giao, chưa thu. Trong mô hình bài tập, hệ thống hỗ trợ hủy hiệu lực ở cấp chi tiết kiện của E-P, giữ bản nguồn nguyên vẹn.

Lúc 10:30, vận hành duyệt C-G chỉ cho chi tiết B của E-P; phần tiền C-T trỏ TC-B còn chờ người có quyền tiền duyệt. Lúc 11:00, B được giao thật ở LG-02 qua E-B2 và TC-B2, thực thu 300.000. C-G đến đối tác lúc 11:10 và được gửi lại không đổi lúc 11:12. Lúc 11:30, bộ phận tiền duyệt C-T vì xác nhận không có khoản thu B tại 09:00. Quỹ sau đó nhận 480.000 đồng, không có khoản khấu trừ. Đến mốc chốt 12:00, nội bộ đã áp dụng đủ C-G/C-T nhưng chưa nhận xác nhận áp dụng từ đối tác.

Lập bảng ảnh hưởng gồm A, B, TC-B cũ, tổng tiền cần nộp/quỹ nhận và xác nhận đối tác tại 12:00. Nêu liên kết phải giữ để tránh xóa POD đúng của A hoặc giao thật E-B2; viết ba tiêu chí nghiệm thu cho phạm vi sửa, bản gửi lại và hồ sơ chưa đồng bộ xong.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1 — phân biệt sự việc đúng với yêu cầu mới:**

   | Nội dung | Kết luận và căn cứ | Việc cần làm tiếp |
   | --- | --- | --- |
   | Giao 09:00 | Giữ hiệu lực vì hàng đã thực sự được nhận và POD hợp lệ | Liên kết POD với yêu cầu trả mới, không đổi thành giao sai |
   | Hồ sơ trả | Mở yêu cầu thu hồi/hoàn theo chấp thuận của chủ hàng | Lập kế hoạch lấy lại và xác nhận nhận giữ khi thực hiện |
   | Bên đang giữ | Người nhận, vì chưa có người lấy lại hàng | Theo dõi bàn giao tiếp theo bằng bằng chứng mới |
   | Khoản 150.000 | Đã thực thu; chưa có căn cứ ghi đã hoàn tiền | Chuyển sang quy trình quyết định và thực hiện hoàn tiền riêng |

   Chấp thuận cho trả hàng không phải bằng chứng đã nhận lại hàng hoặc đã trả tiền. Giữ các nghĩa vụ này riêng giúp truy được cả lần giao đúng lẫn việc trả phát sinh sau đó.

2. **Bài 2 — kết quả vẫn dựa vào E-02:**

   | Mốc đối tác biết dữ liệu | Kết quả hiện hành | Căn cứ và việc cần giữ |
   | --- | --- | --- |
   | 15:05 | K-2 đã giao từ LG-02 | E-02 là kết quả hợp lệ; E-01 còn nằm trong dữ liệu đối tác cần được hiệu chỉnh |
   | 16:00 | K-2 vẫn đã giao | C-01 loại E-01, không loại E-02; lưu bản gốc và quan hệ sửa |
   | 16:03 | Không thay đổi | Bản gửi lại E-01 không khôi phục khẳng định đã bị loại |

   Giữ E-01, E-02, C-01 cùng dấu tiếp nhận, quyết định và hiệu lực theo quyền. Lệnh “về đang giao” sai vì nhắm vào một nhãn hiện tại, không nhắm khẳng định E-01; nó sẽ xóa tác dụng của một lần giao thật khác.

3. **Bài 3 — đối chiếu đúng cơ sở:**

   | Đại lượng | Số tiền | Giải thích |
   | --- | ---: | --- |
   | COD kế hoạch | 700.000 | X 250.000 cộng Y 450.000 |
   | Thực thu hợp lệ | 250.000 | Chỉ X đã được giao và có tiền thu thật |
   | Quỹ xác nhận nhận | 240.000 | Giữ số thực nhận của quỹ, không sửa cho cân |
   | Thiếu nộp cần xử lý | 10.000 | 250.000 trừ 240.000, không có khấu trừ |
   | COD chưa từng thu | 450.000 | Y chưa giao, không tính khoản này là tiền đã thu bị thiếu |

   Không tạo hoàn tiền 450.000 vì chưa có tiền thu Y. Hai nhóm chứng từ phải giữ là hồ sơ khẳng định thu sai kèm quyết định điều chỉnh, và bảng kê quỹ thực nhận; chúng cần liên kết tới bằng chứng giao/thu của X. Khoản sửa nhận định không được thay cho chứng từ dòng tiền.

4. **Bài 4 — giữ đúng phần và đúng mốc:**

   | Phạm vi | Kết quả tại 12:00 | Liên kết hoặc việc còn mở |
   | --- | --- | --- |
   | A | Đã giao trong LG-01, thực thu 200.000 | Chi tiết A của E-P và TC-A vẫn hợp lệ |
   | B | Đã giao thật trong LG-02, thực thu 300.000 | E-B2/TC-B2 còn nguyên; C-G chỉ loại chi tiết B sai của E-P |
   | TC-B tại 09:00 | Không được cộng vào thực thu sau C-T | Giữ TC-B và quyết định C-T; không tạo hoàn tiền 300.000 |
   | Tiền cần nộp/quỹ | Cần nộp 500.000; quỹ nhận 480.000; thiếu nộp 20.000 | Liên kết TC-A, TC-B2 và bảng kê; mở xử lý chênh lệch |
   | Đối tác | Đã gửi hiệu chỉnh nhưng chưa được xác nhận áp dụng | Người theo dõi giữ việc chờ; chưa báo sửa xong mọi đích |

   C-G phải giữ đích E-P, chi tiết B và phạm vi duyệt; C-T phải trỏ TC-B, không trỏ TC-B2. Thời điểm đến muộn 11:10 không biến E-B2 thành dữ liệu cần hủy. Ba tiêu chí nghiệm thu:

   - Khi áp dụng C-G, kết quả A từ E-P và B từ E-B2 không đổi; chỉ chi tiết B sai bị loại.
   - Khi gửi lại cùng C-G lúc 11:12, không tạo lần sửa, khoản tiền hoặc thông báo hiệu chỉnh có hiệu lực thứ hai.
   - Khi chưa có xác nhận đối tác, hồ sơ vẫn hiện chờ đúng đích và người phụ trách; không gộp trạng thái đó với việc hàng, tiền đã được sửa nội bộ.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào phải mở một diễn biến nghiệp vụ mới thay vì hủy hiệu lực bản ghi cũ?
2. Vì sao biết khẳng định “đã giao” là sai chưa đủ để kết luận kiện hiện ở kho nào?
3. Hồ sơ sửa và bản tin gửi lại cần được phân biệt bằng những căn cứ nào?
4. Tại sao quyền sửa kết quả giao không tự bao gồm quyền sửa tiền quỹ thực nhận?
5. Nếu bản sửa đến đối tác trước bản gốc, có thể dùng mã vận đơn để chọn đại một sự kiện đích không?
6. Một báo cáo trước sửa và báo cáo hiệu chỉnh có thể cùng cần giữ lại không, và phải chỉ rõ gì để không gây hiểu nhầm?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Khi sự việc cũ đúng nhưng có hành động hoặc quyết định mới.** Ví dụ, khách đã nhận hợp lệ rồi được phép trả hàng thì mở luồng thu hồi/hoàn; không tuyên bố lần giao trước chưa xảy ra.
2. **Vì kết quả giao và nhận giữ là hai kết luận cần bằng chứng riêng.** Bản POD sai không cho biết kiện ở xe, điểm phát hay bên thứ ba; khi thiếu căn cứ phải ghi chờ xác minh nhận giữ, không đoán địa điểm thay thế.
3. **Theo nguồn, định danh, đích và nội dung.** Cùng nguồn/cùng mã/cùng nội dung thường là gửi lại của cùng hồ sơ; cùng mã nhưng nội dung khác là xung đột cần kiểm tra. Mã kiện giống nhau chưa chứng minh hai bản là một sự kiện.
4. **Vì đó là các lớp nghĩa vụ và quyền duyệt khác nhau.** Tiền quỹ đã nhận thật vẫn phải được giữ và đối chiếu dù bản ghi giao bị loại; nếu cần phân bổ hoặc hoàn trả tiền phải có căn cứ và quyết định đúng quyền.
5. **Không.** Vận đơn có thể có nhiều kiện và nhiều lần giao; phải giữ chờ liên kết theo hợp đồng trao đổi hoặc xác minh chính xác đích. Chọn đại có thể loại một bàn giao đúng không liên quan.
6. **Có.** Giữ phiên bản, mốc dữ liệu, trạng thái hiệu lực và quan hệ tới quyết định sửa để giải thích số đã từng dùng và số hiện được chấp nhận. Không âm thầm viết lại bản báo cáo đã chốt.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu chỉ ra nguồn cấp mã, sự kiện đích và phạm vi kiện/chi tiết cần sửa.
- [ ] Đã phân biệt khẳng định sai với một yêu cầu dừng, thu hồi hoặc hoàn phát sinh mới.
- [ ] Bản nguồn, nội dung trước sửa và căn cứ kiểm chứng vẫn truy được theo quyền.
- [ ] Quyền đề nghị, kiểm tra và duyệt được xác định riêng cho kết quả hàng và COD.
- [ ] Khi chưa biết giá trị đúng, hồ sơ giữ chờ xác minh và có người xử lý, không tự gán vị trí.
- [ ] Tính lại kết quả không loại bỏ sự kiện đúng xảy ra sau khẳng định bị sửa.
- [ ] Bản gốc bị vô hiệu gửi lại và yêu cầu sửa gửi lại đều không tạo hiệu lực hoặc khoản thu mới.
- [ ] Thực thu, tiền quỹ nhận, hoàn tiền và chênh lệch được đối chiếu theo chứng từ riêng.
- [ ] Đã kiểm tracking, lần giao, vận đơn, COD và xác nhận từng đối tác sau sửa.
- [ ] Báo cáo hiệu chỉnh giữ phiên bản, mốc dữ liệu, lý do thay đổi và các việc còn mở.

## 9. Ghi nhớ khi chốt một hồ sơ điều chỉnh

Một hồ sơ chỉ nên được coi là xử lý xong trong phạm vi đã giao khi giải thích được: sai ở khẳng định nào; bằng chứng gì xác nhận; ai có quyền duyệt; kết quả nào thay đổi; hệ thống nào đã áp dụng; và phần hàng, tiền hay xác nhận đối tác nào vẫn còn mở.

Nguyên tắc thực hành là **không xóa sự việc đúng để sửa một nhận định sai, không tạo sự việc giả để cân số liệu và không mở rộng quyền sửa từ một đối tượng sang toàn bộ đơn hàng**. Lịch sử có giá trị khi giúp người kiểm tra tái dựng được quyết định, còn kết quả hiện tại phải bám vào những căn cứ thực sự còn hợp lệ.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard: ErrorDeclaration](https://ref.gs1.org/standards/epcis/2.0.1/): tra mục ErrorDeclaration để phân biệt khai báo lỗi dữ liệu với một sự kiện nghiệp vụ mới. Cơ chế chuẩn có quy tắc riêng về bản gốc, thời điểm khai báo và sự kiện hiệu chỉnh; hồ sơ COR trong bài là mô hình nội bộ minh họa.
- [GS1 — EPCIS and CBV Implementation Guideline 2.0](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/): tham khảo ví dụ mô hình hóa sửa sai bằng khai báo lỗi và sự kiện hiệu chỉnh khi thống nhất trao đổi giữa các bên.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra các thuộc tính sự kiện, thời điểm và errorDeclaration khi đối chiếu ý nghĩa dữ liệu tích hợp; không dùng chuẩn này để suy ra quyền phê duyệt hoặc quy tắc COD của doanh nghiệp.
