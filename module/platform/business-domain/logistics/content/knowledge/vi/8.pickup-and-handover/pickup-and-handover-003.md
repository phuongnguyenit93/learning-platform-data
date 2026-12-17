# Gắn nhãn tại điểm lấy khi kiện chưa có mã hợp lệ

> Một nhãn in được chưa chứng minh đã gắn đúng kiện, còn quét được mã chưa chứng minh hãng đã nhận giữ hàng. Gắn nhãn tại điểm lấy phải giữ được quan hệ giữa vật thể trước mặt, phần hàng khách được phép bàn giao và hồ sơ vận chuyển; chỉ xác nhận nhận hàng sau khi kiểm đúng phạm vi cùng bằng chứng bàn giao.

## Mục tiêu học tập

- Phân biệt cấp định danh mới, in lại nhãn và thay đổi cấu trúc kiện để không tạo thêm hàng hoặc COD từ một thao tác in.
- Xác định điều kiện nhận diện, quyền thao tác và bằng chứng trước khi gắn nhãn tại điểm lấy.
- Thiết kế chuỗi cấp/in, gắn, đọc lại và nhận giữ với kết quả riêng cho từng kiện và phần chưa nhận.
- Xử lý gửi lại, bản in hỏng, nhãn trùng và sự kiện ngoại tuyến mà vẫn giữ danh tính cùng lịch sử đúng phạm vi.
- Đối chiếu số bản in, số kiện nhận, POD và khoản thu/nộp để phát hiện đếm kép hoặc chênh tiền không được che bằng sửa nhãn.

Bài học phân tích việc cấp, in lại, gắn và xác nhận nhãn trong một dịch vụ logistics giả định. Các mã, thời điểm, mức COD và quy tắc thao tác là dữ liệu học tập, không phải quy định chung của một hãng hoặc chuẩn bắt buộc cho mọi mạng. Nhãn ở đây phục vụ nhận diện hợp pháp và truy vết; không thay nội dung khai báo, giấy tờ, dấu cảnh báo hoặc bước kiểm nhận cần thiết.

## 1. Xác định “chưa có mã hợp lệ” đang có nghĩa gì

Nhân viên có thể gặp một thùng trắng, một nhãn bị ướt, một mã không được hệ thống nhận biết hoặc hai kiện cùng mang một mã. Bốn tình huống này cần những quyết định khác nhau. Nếu cứ in một mã mới cho mọi trường hợp, số hồ sơ tăng nhưng hàng thực tế không tăng; lịch sử nhận giữ, nghĩa vụ COD và kết quả giao có thể bị tách sai.

| Tình trạng quan sát | Câu hỏi cần làm rõ | Hướng xử lý nghiệp vụ trước khi nhận |
| --- | --- | --- |
| Kiện chưa có nhãn | Đã có hồ sơ kiện tương ứng chưa? Ai được phép cấp mã? | Xác minh phần hàng, tìm quan hệ đã có; chỉ cấp mới khi có căn cứ và quyền |
| Mã vạch không đọc được nhưng phần chữ còn rõ | Mã có thực sự thuộc kiện này và còn hiệu lực không? | Đối chiếu hồ sơ, cho in lại cùng định danh khi được duyệt |
| Đọc được mã nhưng không tìm ra hồ sơ | Mã thuộc mạng, đối tác hoặc loại đối tượng nào? | Giữ mã gốc để tra cứu đúng nguồn; không tự kết luận kiện chưa từng có mã |
| Mã thuộc một đơn/vận đơn khác | Dán nhầm, tái sử dụng vỏ thùng hay một chỉ dẫn hợp lệ khác? | Khoanh phạm vi mâu thuẫn, xác minh với người có quyền trước khi đổi nhãn |
| Hai kiện vật lý mang cùng mã | Đang có nhãn trùng hay hai bản ghi cùng mô tả một kiện? | Chặn kết luận nhận đủ cả hai bằng mã đó, xác định danh tính từng vật thể |
| Một kiện mang hai mã khác nhau | Hai mã có quan hệ được phép hay một nhãn đã hết hiệu lực? | Đọc quan hệ và phiên bản; không chọn tùy ý mã dễ quét hơn |
| Mã nhận diện được nhưng dịch vụ chưa chấp thuận | Thiếu điều kiện nào để được nhận vận chuyển? | Xử lý cổng dịch vụ riêng; định danh đúng không vượt qua cổng chưa đạt |

“Hợp lệ” cần được xét theo nhiều lớp:

1. **Đọc được:** thiết bị giải được dữ liệu, hoặc người có thể đối chiếu phần chữ theo quy trình.
2. **Đúng loại:** đây là mã kiện, không phải mã đơn, mã sản phẩm, mã túi hoặc mã chuyến.
3. **Có căn cứ cấp:** nguồn cấp và phạm vi duy nhất của mã đã xác định.
4. **Nối đúng hồ sơ:** mã dẫn đến đúng phần hàng, khách hàng và dịch vụ đang xử lý.
5. **Nối đúng vật thể:** nhãn đang gắn trên đúng kiện thực tế.
6. **Còn được sử dụng:** mã/nhãn có hiệu lực cho công đoạn và thời điểm hiện tại.

Mã vượt qua một lớp chưa mặc nhiên vượt qua lớp sau. Một mã đúng cấu trúc nhưng thuộc kiện khác vẫn là kết quả nhận diện sai trong lần lấy hiện tại.

## 2. Phân biệt đối tượng để không cấp nhầm mã

| Đối tượng | Vai trò trong lần lấy | Điều mã của đối tượng không tự chứng minh |
| --- | --- | --- |
| Đơn hàng | Yêu cầu thương mại hoặc nhu cầu được thực hiện | Số kiện vật lý đã bàn giao hoặc người đang giữ kiện |
| Kiện hàng | Đơn vị vật lý đang được nhận, gắn nhãn và theo dõi | Mọi hàng bên trong đã được kiểm hoặc đã giao người nhận |
| Vận đơn | Phạm vi dịch vụ vận chuyển và tham chiếu các kiện | Mỗi kiện đều đã được nhận giữ hoặc đều có cùng kết quả |
| Nhiệm vụ/lần lấy | Công việc đến một điểm lấy và ghi kết quả bàn giao | Một mã đã in đồng nghĩa một kiện đã được lấy |
| Lần giao | Lượt thực hiện giao cho người nhận trong phạm vi cụ thể | Một bản tin quét lại là một lượt giao mới |
| Lần in nhãn | Một lần tạo bản vật lý của nhãn | Một kiện mới hoặc một nghĩa vụ thu tiền mới |

Một vận đơn có ba kiện cần nhận diện từng kiện theo quy tắc của dịch vụ. In cùng một mã vận đơn lên cả ba thùng rồi chỉ đếm ba lượt quét sẽ không phân biệt được “ba kiện khác nhau” với “một kiện quét ba lần”. Nếu mạng dùng mã vận đơn kèm số thứ tự kiện làm khóa nhận diện, phải xác định chính xác bộ khóa đó, không bỏ số thứ tự khi nhập bằng tay hoặc trao đổi với đối tác.

Cũng cần phân biệt **định danh kiện** với **phiên bản nhãn**. Cùng một kiện có thể in lại nhãn do bản cũ hỏng. Lần in tăng, danh tính vật lý không đổi. Khi thực sự mở và đóng lại thành hai kiện khác nhau, đó là quy trình thay cấu trúc hàng với đầu vào/đầu ra, không chỉ là “in thêm nhãn”.

Với chuỗi dùng GS1, SSCC là khóa nhận diện đơn vị logistics. Quy tắc cấp và cách thể hiện phải theo chuẩn và phạm vi tổ chức đã được phép sử dụng; không tự ghép một chuỗi số rồi gọi là SSCC. Một nhãn nội bộ hợp lệ cũng không mặc nhiên là nhãn GS1 hoặc mã được mọi đối tác chấp nhận. Có thể tra vai trò SSCC và nhãn logistics trong [tài liệu chính thức GS1](https://support.gs1.org/support/solutions/articles/43000734484-what-is-the-only-compulsory-data-on-the-logistic-label-).

## 3. Điều kiện để được gắn nhãn tại điểm lấy

Trước khi in, người phân tích cần xác định **cổng nhận diện** và **cổng nhận vận chuyển**. Cổng thứ nhất trả lời “đang nói đến kiện nào”; cổng thứ hai trả lời “có được nhận kiện này cho dịch vụ này không”. Hệ thống phải lưu rõ kết quả từng cổng, thay vì một nút “in và nhận” thực hiện mọi việc dù còn mâu thuẫn.

Các điều kiện của một thao tác gắn nhãn trong dịch vụ giả định:

- Người thao tác được giao đúng điểm lấy và được cấp/in loại mã tương ứng.
- Người bàn giao có quyền xác nhận phần hàng của khách đang xét; đứng cạnh kiện hoặc đọc đúng mã đơn chưa đủ.
- Có căn cứ gắn vật thể với dòng hàng hoặc dòng kiện dự kiến: bản kê, vị trí kiểm, đặc điểm đối chiếu và xác nhận của người bàn giao theo mức kiểm cho phép.
- Hồ sơ chưa cho thấy kiện đã được người khác nhận, đã giao, đã hoàn hoặc đang bị một thao tác khác giữ quyền xử lý.
- Chính sách nhận hàng, tuyến và dữ liệu cần thiết đã được kiểm theo cổng đang áp dụng. Thiếu nhãn không phải lý do bỏ qua kiểm chứng từ hoặc bao bì.
- Định danh được cấp mới hoặc được chọn để in lại có nguồn, hiệu lực và quy tắc chống sử dụng trùng.
- Có cách ghi bằng chứng in/gắn/đối chiếu và kết quả nhận giữ ngay cả khi tạm mất kết nối, trong phạm vi dịch vụ cho phép.

Nếu chưa đủ căn cứ để phân biệt hai thùng giống nhau, không được cấp mã theo thứ tự “thùng bên trái là dòng 1” mà không ghi nhận quan hệ được người có quyền xác nhận. Một dấu vị trí tạm tại bàn kiểm chỉ giúp đối chiếu trong phiên kiểm đó; nó không tự trở thành định danh được dùng xuyên mạng.

Với hàng không rõ hoặc có dấu hiệu không an toàn, chuyển người chuyên trách theo quy trình. Bài này không hướng dẫn mở, thử hoặc đổi nhãn để đưa hàng vượt qua kiểm soát. Cũng không được dùng nhãn mới để che dấu bắt buộc, sửa khai báo hoặc làm mất chứng cứ trên bao bì.

## 4. Luồng gắn nhãn với các cửa xác nhận tách biệt

```mermaid
flowchart TD
    A["Xác định người giao, điểm lấy và yêu cầu"] --> B["Đối chiếu từng kiện với phần hàng được bàn giao"]
    B --> C{"Có mâu thuẫn danh tính?"}
    C -->|Có| D["Giữ phạm vi chưa rõ và mở việc xác minh"]
    D --> B
    C -->|Không| E["Tìm mã hiện hữu và quan hệ nguồn cấp"]
    E --> F{"Cần cấp mới hay in lại?"}
    F --> G["Duyệt thao tác và giữ chỗ định danh phù hợp"]
    G --> H["In nhãn có phiên bản và người thực hiện"]
    H --> I["Gắn từng nhãn vào đúng một kiện"]
    I --> J["Đọc lại trên kiện và đối chiếu với hồ sơ"]
    J --> K{"Đạt và đủ điều kiện nhận?"}
    K -->|Chưa| D
    K -->|Đủ| L["Hai bên xác nhận phạm vi nhận giữ"]
    L --> M["Lưu nhật ký, đối chiếu đồng bộ và bàn giao tiếp"]
```

### 4.1. Tìm trước khi cấp

Tra cứu bằng những tham chiếu đã được xác minh, không chỉ một ô mã vạch. Nếu tìm thấy đúng định danh của kiện nhưng bản in hỏng, in lại cùng mã theo quyền. Nếu mã đối tác còn hợp lệ, kiểm quan hệ với mã nội bộ và yêu cầu tuyến kế tiếp trước khi quyết định có cần nhãn bổ sung hay không.

Chỉ cấp mới khi quy trình thực sự cần tạo định danh cho kiện chưa có, đã xác định vật thể và nguồn cấp. Ghi lại vì sao không dùng mã cũ. Việc không có phản hồi tìm kiếm do mất mạng là “chưa biết kết quả”, không phải bằng chứng chắc chắn “chưa có hồ sơ”.

### 4.2. Giữ chỗ và in không phải nhận hàng

Khi định danh được dành cho một kiện, không cho một yêu cầu khác lấy cùng định danh trong cùng phạm vi. Cần có mã thao tác cấp/in để phân biệt yêu cầu gửi lại với lần in bổ sung. Tạo hồ sơ giữ chỗ nhưng chưa in thành công có thể phục hồi thao tác; không cần tạo một kiện mới để vượt qua màn hình lỗi.

Kết quả in nên cho biết:

| Nhóm dữ liệu | Ví dụ cần lưu | Giá trị đối với tra soát |
| --- | --- | --- |
| Danh tính | Mã kiện, nguồn cấp, tham chiếu dòng gốc | Xác định nhãn đại diện phần hàng nào |
| Thao tác | Mã yêu cầu cấp/in, số lần in, lý do | Không nhầm gửi lại với yêu cầu mới |
| Phiên bản | Bản nhãn, dữ liệu được chốt, mã cũ nếu có | Biết bản nào được phép sử dụng |
| Chủ thể | Người thao tác, thiết bị, người duyệt khi cần | Truy người đã thực hiện và căn cứ quyền |
| Bằng chứng | Kết quả máy in, gắn lên kiện, đọc lại | Tách “đã in” khỏi “đã gắn đúng” |
| Thời gian | Thời điểm thao tác, tiếp nhận và chấp nhận dữ liệu | Giải thích kết quả tải lên muộn |

Nội dung nhãn phải đủ cho công đoạn được dùng, nhưng không nên in thêm dữ liệu cá nhân chỉ vì hệ thống có sẵn. Người nhận bản kê, ảnh hoặc nhãn cũng chỉ được xem thông tin phục vụ phần việc của họ. Bản kê chi tiết và nhãn ngoài không nhất thiết có cùng phạm vi hiển thị.

### 4.3. Một kiện một lượt gắn, rồi đọc lại ngay trên vật thể

Nghiệp vụ cần ngăn việc in một chồng nhãn rồi đoán thứ tự thùng khi dán. Cách kiểm phải nối được bản nhãn đã in với kiện đang được xử lý và dòng gốc đã đối chiếu. Có thể dùng vùng kiểm riêng, xác nhận hai người hoặc kiểm soát tương đương tùy dịch vụ; không suy một cách duy nhất là bắt buộc cho mọi doanh nghiệp.

Đọc lại phải thực hiện trên nhãn đã gắn, không chỉ quét tờ nhãn còn nằm cạnh máy in. Kết quả màn hình cần hiện đủ thông tin phân biệt như tham chiếu khách, phần kiện và tuyến; che bớt thông tin nhạy cảm không cần thiết. Kiểm bằng mắt cũng cần đối chiếu phần chữ để phát hiện nhãn in sai dữ liệu dù mã vẫn đọc được.

Một bản in không dùng phải được thu hồi và xử lý theo quy trình kiểm soát nhãn, ghi rõ không gắn vào hàng. Không để nhãn dư trở thành một mã vận hành trên kiện khác. Với nhãn cũ, bảo tồn dấu vết cần thiết của mã và bằng chứng rồi xử lý phần nhận diện vận hành hết hiệu lực theo hướng dẫn được phép; không làm mất nhãn cảnh báo hoặc thông tin bắt buộc khác.

### 4.4. Xác nhận nhận giữ ở đúng phạm vi

Sau khi gắn và đối chiếu đạt, hai bên xác nhận số kiện **thực sự chấp nhận bàn giao** cùng tình trạng và phần còn lại. Bản kê phải chỉ rõ kiện nào nhận, kiện nào chưa nhận, lý do và ai đang giữ. Không đánh dấu toàn vận đơn đã lấy chỉ vì đã in đủ nhãn dự kiến.

Một nhân viên đã cầm kiện để kiểm hoặc dán nhãn có thể chưa hoàn tất chấp thuận vận chuyển. Doanh nghiệp phải quy định rõ nhận giữ tạm, người chịu trách nhiệm bảo quản và điều kiện trả lại; không dùng trạng thái “chưa nhận” trên hệ thống để phủ nhận hàng đang nằm trong tay mình.

## 5. Mất kết nối, gửi lại và dữ liệu đến sai thứ tự

Gắn nhãn ngoại tuyến cần có chính sách được duyệt. Nếu mạng không cho cấp mã khi không tra cứu được, nhân viên giữ tình huống chờ và báo điều phối, không tự viết một mã tiện nhớ rồi cho hàng đi. Nếu được phép, nguồn mã ngoại tuyến phải được phân bổ, theo dõi và đối chiếu để tránh hai thiết bị dùng cùng một mã cho hai kiện.

| Sự việc | Kết quả cần bảo toàn | Điều không được tự làm |
| --- | --- | --- |
| Nhấn in nhưng ứng dụng không nhận được phản hồi | Tình trạng thao tác chưa rõ, liên kết mã yêu cầu vẫn còn | Cấp mã kiện mới ngay chỉ vì chưa thấy màn hình thành công |
| Gửi lại cùng yêu cầu cấp mã | Trả về kết quả của chính yêu cầu đó hoặc tiếp tục xác minh | Tạo thêm kiện và COD cho bản gửi lại |
| In lại do giấy hỏng | Một định danh kiện, nhiều lần in có lý do | Gắn các bản sao lên các kiện khác nhau |
| Quét nhãn vừa dán hai lần | Hai bản ghi đọc có thể có, nhưng một kết quả nhận giữ cho một phạm vi | Cộng thêm một kiện vào bản kê thực nhận |
| Báo “đã in” đến sau xác nhận bàn giao | Bổ sung lịch sử thao tác hợp lệ | Kéo trạng thái nhận giữ lùi về “chờ in” |
| Máy chủ thấy mã đã được một thiết bị khác sử dụng | Hồ sơ xung đột có phạm vi, người xử lý và hàng bị ảnh hưởng | Chọn ngẫu nhiên một bản ghi rồi coi bản còn lại là hàng không tồn tại |
| Đề nghị hủy đến sau một lần nhận thực tế đang tải lên | Giữ dấu thời gian và căn cứ của cả hai việc | Xóa nhãn/kiện để làm như chưa từng cầm hàng |

Trong nhật ký phải phân biệt **lúc thao tác xảy ra** với **lúc hệ thống nhận** và **lúc kết quả được chấp nhận**. Nguồn sự kiện có thể sai giờ hoặc gửi nội dung mâu thuẫn; kiểm thời điểm không chỉ là sắp xếp tăng dần rồi lấy dòng cuối. Khi chưa xác định được, giữ kết luận đã có căn cứ và mở xác minh đúng phần hàng.

Nếu một mã bị dùng cho hai kiện, cần đối chiếu cả hai vật thể và chuỗi liên quan: bản kê, ảnh được phép, vị trí kiểm, người gắn, lần in, số giấy đã phát và lịch sử quét. Việc sửa phải nối được từ mã đang dùng về căn cứ cũ và chỉ tác động đúng phạm vi. Không sửa nhãn của một kiện đã giao từ xa để giải quyết lỗi của kiện còn ở điểm lấy.

## 6. Ví dụ hoàn chỉnh: bốn kiện dự kiến, ba kiện được nhận

### 6.1. Dữ kiện và chính sách của dịch vụ giả định

Cửa hàng `CH-73` gửi đơn `DH-730`, vận đơn dự kiến `VD-730`, lấy tại cổng `CG-2` trong ngày D. Người bàn giao `NG-73` có quyền xác nhận bốn phần hàng bên dưới. Nhân viên lấy `NV-L` được cấp/in mã nội bộ của mạng, không tự tạo mã đối tác hoặc SSCC. Hàng là sách và đồ dùng thông thường không nguy hiểm.

| Dòng kiện dự kiến | Nội dung theo bản kê được xác nhận | Tình trạng mã lúc kiểm | COD phân bổ |
| --- | --- | --- | ---: |
| Dòng A | Bộ sách A, đóng riêng một thùng | Hồ sơ `P-7301` đã có; mã vạch mờ, phần chữ còn rõ | 200.000 đồng |
| Dòng B | Bộ sách B, đóng riêng một thùng | Chưa cấp mã kiện; chỉ có tham chiếu dòng B | 300.000 đồng |
| Dòng C | Đồ dùng C, đóng riêng một thùng | Hồ sơ `P-7303` đã có nhưng đang dán nhầm bản sao `P-7301` | 400.000 đồng |
| Dòng D | Bộ sách D, đóng riêng một thùng | Chưa cấp mã; chưa xác minh được vật thể tương ứng | 100.000 đồng |
| **Tổng** | **Bốn kiện dự kiến** | | **1.000.000 đồng** |

Quy tắc đã chốt cho tình huống:

- Cho phép nhận và giao theo từng kiện với COD phân bổ đã được khách chấp thuận; không mở kiện để giao lẻ sản phẩm.
- Nhãn nội bộ giữ một danh tính cho mỗi kiện; in lại không tạo danh tính mới.
- Cấp mã ngoại tuyến chỉ dùng nguồn mã đã được mạng phân bổ cho thiết bị; mỗi yêu cầu có mã thao tác cố định khi gửi lại.
- Gắn nhãn đúng chưa phải nhận giữ. Bản kê nhận chỉ chốt các kiện đủ điều kiện và thực tế đã bàn giao.
- Dòng D không được tự gán cho một thùng bất kỳ; nếu khách rút trước nhận giữ thì lưu kết quả rút, không tạo khoản tiền đã thu.
- Giao cuối và đối soát COD được theo dõi riêng; phí vận chuyển do cửa hàng thanh toán theo quy trình khác, không trừ vào các khoản trong ví dụ.

Tại bàn kiểm, các vị trí tạm `VT-A`, `VT-B`, `VT-C` được dùng trong phiên kiểm để nối vật thể với dòng hàng. Đây không phải mã kiện xuyên mạng. Người bàn giao và nhân viên đối chiếu bản kê cùng đặc điểm đã được phép kiểm. Không có một xác nhận chung chung “ba thùng ở trước cửa đều đúng”.

### 6.2. Nhật ký thao tác và bằng chứng

| Mốc ngày D | Sự việc và căn cứ | Kết quả được phép ghi |
| --- | --- | --- |
| 08:00 | `NV-L` xác nhận người bàn giao, điểm lấy và bản kê bốn dòng | Bắt đầu kiểm; chưa có kết quả nhận đủ bốn kiện |
| 08:05 | Phát hiện dòng A và thùng ở vị trí C cùng mang chữ `P-7301` | Khoanh hai vật thể đang mâu thuẫn mã; không đếm hai kiện nhận theo cùng mã |
| 08:10 | `NG-73` xác nhận vị trí A đúng dòng A; vị trí C đúng dòng C. Bản kê, hồ sơ đóng gói và quan hệ nguồn được kiểm; người có quyền duyệt sửa nhãn cho C | Đủ căn cứ giữ danh tính A=`P-7301`, C=`P-7303`; lịch sử nhãn sai của C được lưu |
| 08:14 | In lại `P-7301` cho A và `P-7303` cho C; từng nhãn được gắn/đọc lại trên đúng kiện | Hai nhãn đạt kiểm đối chiếu; chưa suy ra đã nhận hàng |
| 08:18 | Đối chiếu được dòng B; mạng tạm mất kết nối. Yêu cầu cấp `CAP-B-01` dùng nguồn mã ngoại tuyến được phép, dành `P-7302` cho B | Một mã dành cho đúng một kiện B; kết quả chờ đối chiếu đồng bộ |
| 08:20 | Bản in đầu của B bị nhòe và chưa dán; bản này được thu hồi theo quy trình. In lại cùng `P-7302`, gắn và đọc lại đạt | Hai lần in cho một kiện B; không có kiện thứ hai mang bản in dư |
| 08:25 | Hai bên xác nhận nhận giữ A/B/C theo `BG-73-01`, từng tình trạng được ghi. D vẫn chưa có vật thể xác minh; cửa hàng xác nhận rút dòng D trước nhận | Thực nhận ba kiện; D rút trước nhận. Không ghi đã nhận D |
| 08:26 | Nhân viên đọc lại `P-7302` để kiểm trên máy, tạo thêm một bản quét | Lưu kiểm tra nhưng số kiện nhận vẫn là ba |
| 09:00 | Máy chủ nhận lại `CAP-B-01` hai lần và hồ sơ `BG-73-01` | Một lần cấp `P-7302`, một kết quả nhận B; đối chiếu nguồn mã không có xung đột |
| 09:03 | Bản ghi “in thành công P-7302 lúc 08:20” đến sau hồ sơ nhận giữ | Bổ sung lịch sử in; không hạ B về chờ dán nhãn |
| 09:20 | Kho nhận tiếp xác nhận đủ A/B/C, đọc nhãn và đối chiếu `BG-73-01` | Chuyển nhận giữ đúng ba kiện; không nhận thêm dòng D theo bản kê dự kiến cũ |

Có **bốn lần in nhãn** trong nhánh chính: A một lần, B hai lần và C một lần. Chỉ **ba kiện** được gắn nhãn đạt và nhận giữ; một bản in B không dùng đã được thu hồi. Số bản in, số bản tin, số lượt đọc và số kiện thực nhận là bốn đại lượng khác nhau.

Nếu nguồn mã B xung đột khi đồng bộ, đây là nhánh ngoại lệ khác: mở việc xác minh, xác định vị trí B và quyền đưa hàng đi tiếp, không tuyên bố đối chiếu mã PASS như nhánh chính. Không cộng nhánh đó vào số kiện hoặc dòng tiền của bảng chính.

### 6.3. Sản phẩm đầu ra sau lấy hàng

| Đối tượng | Danh tính dùng xuyên mạng | Bằng chứng gắn nhãn | Kết quả nhận giữ | COD được tiếp tục theo dõi |
| --- | --- | --- | --- | ---: |
| A | `P-7301` | In lại hợp lệ; đọc trên kiện; quan hệ dòng A | Nhận trong `BG-73-01` | 200.000 đồng |
| B | `P-7302` | `CAP-B-01`; lần in đạt sau thu hồi bản hỏng; đọc trên kiện | Nhận trong `BG-73-01`, đồng bộ đối chiếu không trùng | 300.000 đồng |
| C | `P-7303` | Quyết định sửa nhãn sai; bảo tồn mã cũ đã quan sát; đọc lại đúng | Nhận trong `BG-73-01` | 400.000 đồng |
| D | Chưa cấp mã kiện | Không đủ căn cứ; không in để “đủ bốn nhãn” | Rút trước nhận theo xác nhận của khách | Không phát sinh khoản thực thu |

Đối chiếu phạm vi: **4 kiện dự kiến = 3 kiện thực nhận + 1 dòng rút trước nhận**. Cấu hình dịch vụ ban đầu 1.000.000 đồng được lưu trong lịch sử; phần tiếp tục vận chuyển còn COD kế hoạch **900.000 đồng**. Khoản 100.000 đồng của D chưa từng thu và không phải thiếu nộp.

Bộ quy tắc có thể nghiệm thu từ sản phẩm này:

| Mã | Điều kiện đầu vào | Kết quả được chấp nhận | Kết quả phải bị chặn |
| --- | --- | --- | --- |
| NL-01 | A và C cùng mang `P-7301`, chưa xác minh | Mở mâu thuẫn phạm vi hai vật thể | Nhận cả hai như hai kiện mang cùng danh tính |
| NL-02 | Đủ căn cứ A=`P-7301`, nhãn A bị mờ | In lại cùng mã, lưu lần in mới | Cấp thêm mã và để hai hồ sơ kiện cùng hoạt động |
| NL-03 | C xác minh là `P-7303`, nhãn cũ sai | Lưu quyết định, đổi nhãn vận hành và kiểm đúng kiện | Xóa sự việc nhầm nhãn hoặc sửa lịch sử của A |
| NL-04 | `CAP-B-01` gửi lại không đổi nội dung | Một kết quả cấp mã cho B | Mỗi lần gửi sinh thêm mã/kiện/COD |
| NL-05 | B quét hai lần trong cùng kiểm nhận | Một B trong tập nhận giữ, có các bản ghi kiểm | Cộng số kiện thực nhận thành bốn |
| NL-06 | D chưa xác minh và khách rút trước nhận | Ghi rút đúng dòng, không có nhận giữ | Cho một thùng khác mượn nhãn D để hoàn tất chỉ tiêu |
| NL-07 | Hồ sơ nhận giữ đến trước bản ghi in do tải muộn | Kiểm quan hệ và bổ sung lịch sử | Kéo lùi nhận giữ về chờ in chỉ theo thứ tự tiếp nhận |

Có bốn điểm thiết kế cần giải thích:

1. **Tách dòng gốc khỏi nhãn vật lý:** giúp phát hiện nhãn C dán nhầm mà không coi đó là một kiện mới hoặc sửa sang đơn khác theo phỏng đoán.
2. **Tách yêu cầu cấp khỏi lần in:** bản hỏng của B làm tăng số lần in nhưng không tăng số kiện hoặc COD.
3. **Tách đối chiếu nhãn khỏi nhận giữ:** nhãn đạt là điều kiện, bản kê thực giao mới xác nhận trách nhiệm giữ hàng theo chính sách của ví dụ.
4. **Lưu thời gian và phạm vi:** bản in đến muộn không hạ trạng thái; dòng D rút không xóa nghĩa vụ đã phát sinh của A/B/C.

### 6.4. Theo tiếp đến POD và COD

Ở ngày D+1, lần giao `LG-73-01` có phạm vi A/B/C. Người nhận chấp nhận A và B, trả **500.000 đồng**; C chưa giao được vì người nhận hẹn lại. POD ghi rõ A/B, không xác nhận cả vận đơn. Ngày D+2, `LG-73-02` chỉ giao C, có POD của C và thu **400.000 đồng**.

Thiết bị gửi lại kết quả A/B do mất phản hồi; tổng thực thu vẫn **900.000 đồng**, không cộng thêm 500.000. Một bản quét “đang giao C” cũ đến sau POD C chỉ được kiểm để bổ sung lịch sử, không đổi C thành chưa giao. Bảng kê nộp của hai đợt chỉ được quỹ xác nhận **890.000 đồng**, nên mở chênh lệch **10.000 đồng** theo đúng người/đợt phải nộp.

| Phạm vi | Kết quả cuối nhánh chính | Tiền liên quan |
| --- | --- | ---: |
| A và B | Giao qua `LG-73-01`, có POD đúng hai kiện | Thực thu 500.000 đồng |
| C | Giao qua `LG-73-02`, giữ lịch sử lần trước chưa giao | Thực thu 400.000 đồng |
| A/B/C | Ba kiện đã giao, nhãn nối được về `BG-73-01` | Tổng thực thu 900.000 đồng |
| Quỹ/đối soát | Nhận nộp đã xác nhận; còn hồ sơ tiền riêng | 890.000 đồng nhận nộp; 10.000 đồng chênh |
| D | Rút trước nhận, không có POD hoặc lần giao thực hiện | 0 đồng thực thu; không phải thất thoát 100.000 đồng |

Nếu C cần hoàn trong một biến thể khác, chỉ chuyển luồng khi có quyết định và bằng chứng tương ứng, giữ `P-7303` cùng quan hệ nhãn. Không in lại mã để biến C thành hàng mới rồi thu COD lần nữa. Biến thể hoàn không được cộng vào tổng 900.000 đồng của nhánh giao thành công nêu trên.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Máy không quét được là cấp mã mới | Một kiện có hai hồ sơ, hai hành trình và nguy cơ thu trùng | Tìm và xác minh định danh hiện hữu; in lại đúng mã nếu chỉ hỏng bản in |
| Lấy mã đơn/vận đơn làm mã duy nhất cho nhiều thùng | Không phân biệt nhận thiếu với quét lặp | Chốt đơn vị kiện và bộ khóa được dịch vụ sử dụng, giữ đủ thành phần khi quét/nhập |
| In đủ nhãn dự kiến rồi báo lấy đủ | Dòng chưa bàn giao bị coi là hãng đang giữ | Nghiệm thu bằng tập kiện thực nhận trên bản kê riêng, có phần chưa nhận và lý do |
| In nhiều nhãn rồi dán theo trí nhớ | Nhãn đọc được nhưng trỏ sang hàng hoặc COD của kiện khác | Gắn trong phạm vi được kiểm soát, đọc lại ngay trên vật thể và đối chiếu dòng gốc |
| Hai kiện cùng mã nhưng bỏ qua vì số thùng đủ | Một kiện có thể biến mất khỏi tracking hoặc nhận nhầm bằng chứng giao | Giữ kết luận chưa rõ cho phạm vi xung đột, xác minh từng vật thể và lưu quyết định sửa |
| Mất phản hồi in là nhấn cấp mới liên tục | Mã và nhãn dư bị phát tán, không biết bản nào đang hoạt động | Giữ mã thao tác, truy trạng thái, phân biệt gửi lại với in bổ sung; thu hồi bản không dùng |
| Bản ghi in nhận sau thì ghi đè trạng thái đã nhận | Hàng đang trên xe bị hiển thị chờ dán nhãn | Kiểm thời điểm sự việc, quan hệ thao tác và bằng chứng; không dùng thứ tự tới làm quy tắc duy nhất |
| Đổi nhãn làm mất mã cũ hoặc che thông tin bắt buộc | Mất dấu nguyên nhân lỗi và có thể sai điều kiện nhận | Bảo tồn quan hệ mã/lịch sử, chỉ xử lý nhãn vận hành theo quyền và giữ nguyên dấu bắt buộc |

## Bài thực hành

Các bài dưới đây độc lập, không cộng số kiện hoặc tiền với ví dụ chính.

### Bài 1 — Nhãn mờ nhưng danh tính đã có

Điểm lấy có hai kiện A/B của vận đơn `VD-81`. Hồ sơ đã xác nhận A=`P-81A`, B=`P-81B`; mỗi kiện có bản kê và người giao đủ quyền. Nhãn A bị ướt nhưng phần chữ còn đọc được, B bình thường. A có COD 150.000 đồng, B có COD 250.000 đồng. Nhân viên đề nghị cấp A thành `P-81C` để in cho nhanh.

Yêu cầu: lập quyết định cấp hay in lại; nêu ba dữ kiện cần đọc lại trước nhận giữ; chỉ ra cách tổng hợp hai kiện và 400.000 đồng mà không tạo thêm nghĩa vụ.


### Bài 2 — Ba thùng, một mã bị trùng

Khách khai ba kiện A/B/C. A và C đều mang `P-82A`; B mang `P-82B`. Bản kê có dòng C nhưng chưa đủ căn cứ nối dòng đó với thùng C. Khách yêu cầu tài xế cứ lấy đủ ba rồi sửa sau tại kho. Dịch vụ cho phép nhận tách phần đã xác minh, nhưng không cho nhận vào luồng thường với danh tính đang xung đột.

Yêu cầu: lập bảng phần nào có thể nhận sau kiểm, phần nào cần chờ; chỉ ra bằng chứng còn thiếu, người cần quyết định và điều phải ghi nếu hãng giữ tạm một thùng để kiểm. Nêu điều kiện để mã C mới hoặc mã hiện hữu của C được dùng hợp lệ.


### Bài 3 — In ngoại tuyến và POD gửi lại

Dịch vụ cho phép nguồn mã ngoại tuyến. Thao tác `CAP-83-01` dành mã `P-83A` cho một kiện COD 600.000 đồng. Nhãn đầu in nhòe chưa dán và đã thu hồi; nhãn thứ hai đạt. Hai bên nhận giữ kiện lúc 09:00. Máy chủ nhận hồ sơ bàn giao lúc 10:00, nhận `CAP-83-01` hai lần lúc 10:05 và bản ghi in lúc 10:10. Khi giao cuối, cùng POD và khoản thu 600.000 được gửi hai lần. Quỹ xác nhận nhận nộp 590.000 đồng.

Yêu cầu: lập bảng số kiện, số lần in, kết quả nhận giữ, tổng thực thu và chênh nộp; diễn đạt ba điều kiện nghiệm thu cho gửi lại/sai thứ tự. Nêu nhánh xử lý riêng nếu `P-83A` bị phát hiện đã được thiết bị khác dùng cho một kiện khác.


### Bài 4 — Phản hồi in chưa rõ và nhãn thuộc kiện đã giao

Đây là tình huống độc lập. Bản kê BG-84-V1 gồm X/Y, COD được duyệt X=180.000 đồng và Y=220.000 đồng, cho phép nhận tách. Danh tính X=P-84X đã được xác minh; nhãn X rách nên thao tác IN-84X-01 yêu cầu in lại cùng mã. Lúc 08:00, ứng dụng mất phản hồi; máy đã in một nhãn X rõ nét, chưa gắn, bản này đang do nhân viên kiểm soát. Không có thay đổi cấu trúc hàng. Quy trình cho phép tiếp tục khi đã kiểm được kết quả in và hồ sơ hợp lệ, nhưng phải giữ mã thao tác khi gửi lại.

Thùng Y đang dán P-OLD. Hồ sơ đã xác minh cho thấy P-OLD thuộc một kiện khác đã giao ngày trước; chưa có bằng chứng nối thùng Y với dòng Y, nên chưa được phép cấp mã mới hoặc nhận Y vào luồng thường. Người bàn giao có quyền cho X/Y nhưng không có quyền sửa kiện đã giao. Lúc 08:10, hai bên nhận giữ **chỉ X** sau khi gắn và đọc lại đạt; Y vẫn ở người gửi. Lúc 08:20, máy chủ nhận lại hai bản gửi IN-84X-01 và bản quét X xảy ra 08:05. Lúc 08:25, khách rút dòng Y trước nhận. Sau đó X có POD hợp lệ, thực thu 180.000 đồng và quỹ xác nhận nộp 180.000 đồng.

Yêu cầu đầu ra:

1. Lập bảng quyết định X/Y tại 08:10 và 08:25: danh tính, kết quả nhãn/nhận giữ, bên giữ và phần còn mở.
2. Chốt số kiện dự kiến, số kiện nhận, số lần in đã biết, số lần cấp định danh mới và COD cuối nhánh; không sửa lịch sử kiện P-OLD.
3. Viết ba tiêu chí nghiệm thu cho gửi lại thao tác in, quét đến muộn và rút Y. Nếu khách lại muốn gửi chính thùng Y, nêu dữ kiện phải xác minh trước khi chấp thuận ý định gửi mới.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — In lại, không cấp mới:** Giữ A=P-81A; chỉ nhãn hỏng và danh tính không đổi nên không có căn cứ tạo P-81C hoạt động song song. Trước nhận giữ, kiểm: (a) quan hệ P-81A với dòng A trong VD-81 và hiệu lực hồ sơ; (b) nhãn đã gắn trên đúng vật thể A, đọc lại mã và chữ khớp; (c) phạm vi/tình trạng được người có quyền xác nhận trong bản kê thực giao. B=P-81B được kiểm độc lập. Nếu cả hai thực tế được chấp nhận, có hai kiện, COD kế hoạch 150.000+250.000=400.000 đồng, chưa có thực thu chỉ vì đã in nhãn. Gửi lại cùng yêu cầu in A không tạo mã kiện hay khoản phải thu thứ ba.

2. **Bài 2 — Tách phần chắc chắn khỏi phần mâu thuẫn:**

   | Phạm vi | Kết quả tại thời điểm kiểm | Bằng chứng/việc cần làm |
   | --- | --- | --- |
   | B | Có thể nhận riêng nếu đủ cổng dịch vụ và hai bên chấp nhận | Đọc nhãn trên B, đối chiếu P-82B, ghi B trên bản kê nhận tách |
   | A/C | Chờ xác minh, không chốt cả hai vào luồng thường | Đối chiếu từng vật thể với dòng kê khai, hồ sơ đóng/gắn nhãn, nguồn mã và người có quyền |
   | Thùng được giữ để kiểm, nếu có | Ghi giữ tạm theo chính sách, không đồng nhất với chấp thuận vận chuyển | Nêu phạm vi, tình trạng, bên bảo quản, người quyết định và cách kết thúc giữ tạm |

   Không mặc định A đúng chỉ vì có mã đọc được khi A/C đang tranh cùng danh tính. Người bàn giao đủ quyền phải cung cấp căn cứ nối C; người mạng trao quyền phải duyệt việc cấp hoặc dùng lại mã. Nếu C vốn có mã hợp lệ thì phục hồi quan hệ/in lại; chỉ cấp mới khi xác định đúng C, không có định danh cần bảo toàn và nguồn cấp được phép. Đủ số thùng không thay bằng chứng danh tính; không dán mã mới chỉ để đẩy xung đột sang kho sau.

3. **Bài 3 — Các phép đếm độc lập:**

   | Đại lượng | Nhánh không xung đột | Căn cứ |
   | --- | ---: | --- |
   | Kiện | 1 | Cùng vật thể P-83A, không thay cấu trúc |
   | Lần cấp định danh hợp lệ | 1 | Hai bản gửi CAP-83-01 là cùng thao tác |
   | Lần in | 2 | Một bản hỏng thu hồi, một bản đạt |
   | Kết quả nhận giữ | 1 tại 09:00 | Cùng hồ sơ, máy chủ nhận 10:00 không đổi mốc sự việc |
   | Thực thu | 600.000 đồng | POD/khoản thu gửi lại không tạo giao dịch mới |
   | Quỹ nhận nộp | 590.000 đồng | Theo xác nhận quỹ, không suy từ POD |
   | Chênh nộp | 10.000 đồng | 600.000−590.000, giao đúng bên xử lý |

   Ba tiêu chí nghiệm thu: (a) gửi CAP-83-01 cùng nội dung hai lần chỉ có một định danh/quan hệ kiện; (b) bản ghi in 10:10 nối đúng thao tác cũ, không hạ nhận giữ 09:00 hay tạo kiện thứ hai; (c) POD và khoản thu lặp giữ tổng 600.000, quỹ 590.000 cùng một chênh 10.000, không nhân tiền. Nếu mã thuộc kiện khác, mở hồ sơ cả hai phạm vi, xác định bên giữ/vị trí đã được xác nhận, kiểm soát đi tiếp theo thẩm quyền và đối chiếu nguồn cấp/nhãn/bằng chứng. Không áp kết quả nhánh bình thường như thể mã đã đạt, không gộp hai vật thể hoặc sửa tiền để làm hết cảnh báo.

4. **Bài 4 — Mất phản hồi không tự tạo lần in mới:**

   | Mốc | X | Y | Việc còn mở |
   | --- | --- | --- | --- |
   | 08:10 | P-84X đã gắn/đọc đạt, hãng nhận giữ đúng phạm vi | Danh tính chưa rõ; chưa nhận vào luồng thường, người gửi giữ | Thao tác X chờ đồng bộ; Y chờ căn cứ, không sử dụng hồ sơ kiện đã giao |
   | 08:25 | Nhận giữ X không đổi; gửi lại/quét cũ bổ sung lịch sử | Rút đúng dòng Y trước nhận, không tạo thực thu hoặc nhận giữ | Lưu vết nhãn sai, kết thúc phần rút theo căn cứ; không sửa P-OLD |

   Có hai kiện dự kiến, một X nhận và một dòng Y rút. Số lần in tại điểm lấy được biết là **một lần in lại X**; hai bản gửi không phải hai lần in thêm. Trong phạm vi này không cấp định danh mới; nhãn P-OLD có sẵn không được tính thành lần in của nhân viên. Cấu hình COD ban đầu 400.000 giữ trong lịch sử; phần tiếp tục là X 180.000, thực thu/thực nộp đều 180.000, chênh 0. Phần Y 220.000 chưa thu không phải thiếu nộp.

   Ba tiêu chí: (a) gửi lại IN-84X-01 cùng nội dung không tự cấp mã hay ra lệnh in bổ sung; kết quả máy in đã được xác minh phải được lưu; (b) quét 08:05 đến 08:20 không hạ nhận giữ hoặc tăng số kiện; (c) rút Y không hủy X/POD X hay đổi lịch sử P-OLD. Nếu khách muốn gửi lại Y, xác minh vật thể/dòng hàng, tình trạng mã, quyền bàn giao, cấu hình dịch vụ và quan hệ với yêu cầu đã rút trước khi chấp thuận ý định mới. Chỉ cấp/gắn nhãn cần thiết sau các cổng hợp lệ; thùng trở lại không tự khôi phục nghĩa vụ cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lần in lại hợp lệ không làm tăng số kiện hay COD kế hoạch?
2. Mã đọc được và tìm thấy hồ sơ có đủ xác nhận nhãn đã gắn đúng vật thể không? Còn phải chứng minh gì?
3. “Chưa tìm thấy hồ sơ” khác “không nhận được phản hồi tra cứu” thế nào khi quyết định cấp mã?
4. Vì sao bản ghi in đến sau nhận giữ không được dùng riêng lẻ để đưa kiện về chờ in?
5. Vận đơn có ba kiện nhưng chỉ hai kiện đủ điều kiện nhãn/bàn giao. Có được xác nhận đã lấy cả vận đơn để tránh treo việc không?
6. Khi mã dùng cho hai kiện, vì sao sửa nhãn không tự cho phép sửa tiền hoặc POD đã có căn cứ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Lần in là thao tác trên danh tính đã có.** Khi không thay cấu trúc và phạm vi dịch vụ, bản mới chỉ thay nhãn hỏng hoặc đáp ứng yêu cầu hợp lệ, không tạo hàng hay tiền thu thêm. Lý do in và thu hồi bản dư phải có dấu vết để kiểm chứng.
2. **Chưa đủ.** Tra đúng mã chỉ nối dữ liệu với hồ sơ; phải đối chiếu vật thể/dòng gốc và đọc nhãn đã gắn trên kiện. Sau đó vẫn cần cổng dịch vụ và bản kê thực giao để chốt nhận giữ.
3. **Mất phản hồi là kết quả chưa biết.** Hồ sơ hoặc kết quả cấp có thể đã tồn tại. Truy lại cùng thao tác/nguồn được phép, không dùng lỗi mạng làm bằng chứng tạo mới; cấp ngoại tuyến chỉ trong chính sách và nguồn mã đã duyệt.
4. **Thứ tự tiếp nhận không phải thứ tự sự việc.** Khi nguồn, thao tác và bằng chứng khớp, bản muộn bổ sung lịch sử in trước nhận giữ. Nếu mâu thuẫn thì xác minh, không tự ghi lùi theo thứ tự bản tin.
5. **Không.** Ghi tập hai kiện nhận và phần thứ ba chưa nhận cùng lý do/người xử lý. Chỉ tổng hợp lấy đủ khi toàn phạm vi bắt buộc có bằng chứng; nhãn hoặc chỉ tiêu vận đơn không thay hàng thật.
6. **Mỗi kết luận có phạm vi và căn cứ riêng.** Sửa danh tính phải xét ảnh hưởng và đúng quyền; nó không đảo sự việc vật lý hay tiền phát sinh. POD/khoản thu cần hồ sơ hiệu chỉnh của chính nó, giữ cả nguồn và quyết định.

</details>

## Checklist nghiệm thu

- [ ] Kết quả cấp/in nối được đúng vật thể, dòng gốc, khách và phạm vi dịch vụ đã xác minh.
- [ ] Mã kiện tách khỏi mã đơn/vận đơn/lần lấy/lần giao/thao tác in; lượt đọc không bị đếm thành kiện.
- [ ] Người cấp/in, bàn giao và duyệt sửa có quyền đúng phạm vi, hiệu lực tại mốc xét.
- [ ] Đã kiểm định danh hiện hữu trước cấp mới; in lại không tạo hồ sơ kiện hoặc COD song song.
- [ ] Nhãn đã gắn được đọc lại trên đúng kiện, đối chiếu mã và chữ; bản hỏng/dư được thu hồi có dấu vết.
- [ ] Xung đột hai vật thể/cùng mã hoặc một vật thể/hai mã có hồ sơ, người xử lý và kiểm soát đi tiếp.
- [ ] Nguồn mã ngoại tuyến, mã thao tác và gửi lại đã đối chiếu, không tăng kiện/lần cấp/kết quả nhận giữ.
- [ ] Bản kê tách phần nhận, chưa nhận/rút/giữ tạm và bên đang giữ; không suy nhận đủ từ nhãn dự kiến.
- [ ] POD và thu/nộp nối đúng kiện; đổi nhãn/bản tin lặp không nhân tiền hoặc che chênh lệch.
- [ ] Sửa nhãn bảo toàn mã cũ/bằng chứng, không che thông tin bắt buộc, sửa khai báo hay vượt kiểm soát.

## 7. Ghi nhớ khi nghiệm thu yêu cầu gắn nhãn

Người phân tích cần nối được một chuỗi chứng minh: **vật thể được xác minh → định danh được cấp hoặc tìm lại có căn cứ → bản nhãn được gắn và đọc lại đúng → phạm vi nhận giữ được hai bên xác nhận → hành trình, POD và COD tiếp tục gắn đúng kiện**. Mỗi mũi tên có điều kiện, chủ thể và bằng chứng; thiếu một bước không được lấp bằng việc tăng số lượt quét.

Một nhãn làm tốt vai trò của nó khi giúp giữ danh tính xuyên các công đoạn mà không che mất phần chưa biết. Nhãn mới không tự tạo ra hàng mới, nhãn được đọc không tự hoàn thành bàn giao và nhãn được sửa không viết lại tiền hay kết quả giao đã có bằng chứng.

## Tài liệu tham khảo

- [GS1 Logistic Label Guideline](https://ref.gs1.org/guidelines/logistic-label/): tra cứu cấu trúc nhãn logistics, phần dữ liệu đọc bằng mắt và máy, cùng ví dụ nhãn cho đơn vị chưa có nhãn. Quy trình kiểm, quyền cấp và mã nội bộ của bài là chính sách giả định riêng.
- [GS1 GO: What is the only compulsory data on the logistic label?](https://support.gs1.org/support/solutions/articles/43000734484-what-is-the-only-compulsory-data-on-the-logistic-label-): đối chiếu vai trò SSCC trên nhãn logistics GS1 và việc nối đơn vị vật lý với thông điệp nghiệp vụ; không suy mọi mã kiện nội bộ đều là SSCC.
- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tham khảo mô hình chia sẻ thông tin sự kiện giữa các tổ chức, gồm căn cứ về đối tượng và thời gian khi phân tích nhật ký gắn nhãn, nhận giữ và dữ liệu tải lên muộn. Bài không triển khai giao thức hoặc đồng nhất các trạng thái giả định với một schema chuẩn.
