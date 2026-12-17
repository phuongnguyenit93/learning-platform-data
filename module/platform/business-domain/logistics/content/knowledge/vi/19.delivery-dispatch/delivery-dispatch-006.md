# Xử lý kiện thiếu khi nhân viên nhận danh sách đi giao

> **Trọng tâm bài học:** Xử lý chênh lệch theo từng mã kiện và phiên bản danh sách trước khi chốt bàn giao, đồng thời cho phần hàng đủ điều kiện tiếp tục xuất tuyến. **Nguyên tắc cốt lõi:** Chỉ chuyển trách nhiệm giữ hàng cho tập kiện có bằng chứng nhận hợp lệ; không dùng số lượt quét, kế hoạch phân công hoặc COD dự kiến để thay thế thực nhận.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi xác định phạm vi thiếu tại bàn giao.
- Tính được tập thiếu, tập ngoài danh sách và tập thực nhận từ danh sách hiệu lực cùng nhật ký quét có trùng lặp.
- Thiết kế quyết định giữ bộ hoặc xuất một phần có căn cứ phê duyệt, phạm vi chữ ký và COD tương ứng.
- Kiểm chứng chuyển trạng thái khi có danh sách cũ, sự kiện đến muộn hoặc bằng chứng nhận ngoại tuyến.
- Lập tiêu chí nghiệm thu nối được danh sách, bảng kê bàn giao, hồ sơ thiếu, POD và bảng kê COD mà không chuyển sai trách nhiệm.

## 1. Vấn đề cần giải quyết

Danh sách đi giao là kế hoạch giao việc, không phải bằng chứng rằng nhân viên giao hàng đã nhận đủ hàng. Khi danh sách có 12 kiện nhưng khu vực bàn giao chỉ có 11 kiện được xác thực, hệ thống phải biểu diễn được đồng thời hai sự thật: **kế hoạch đang thiếu một kiện** và **nhân viên chỉ nhận những kiện thực tế đã được bàn giao**.

Nếu chỉ cho phép chọn “nhận toàn bộ” hoặc “hủy toàn bộ”, vận hành dễ đi vào một trong hai sai lầm:

- Nhân viên xác nhận nhận đủ để kịp xuất tuyến, từ đó phát sinh trách nhiệm giữ hàng và nghĩa vụ COD không đúng thực tế.
- Cả tuyến bị giữ lại dù phần lớn kiện không bị ảnh hưởng và có thể đi giao hợp lệ.

Bài học tập trung vào khoảng thời gian từ lúc nhân viên mở danh sách nhận hàng đến lúc chốt bàn giao và xuất tuyến. Mục tiêu phân tích nghiệp vụ là thiết kế được cách phát hiện chênh lệch, khoanh vùng hàng bị ảnh hưởng, đối soát bằng chứng, điều chỉnh danh sách và tiếp tục giao hàng mà không làm sai dấu vết hàng hóa, trạng thái giao nhận hoặc số tiền thu hộ.

Các trạng thái, mã và ngưỡng thời gian dưới đây là **mô hình minh họa cho một đơn vị logistics**, không phải chuẩn trạng thái bắt buộc của mọi doanh nghiệp. BA phải xác nhận chính sách thực tế với điều phối, kho, giao nhận và bộ phận đối soát.

## 2. Đúng đối tượng trước khi xác định “thiếu”

### 2.1. Bốn đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong bài toán | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách hàng, có thể gồm nhiều mặt hàng và nhiều kiện | Thiếu một kiện rồi hủy hoặc đánh dấu giao thất bại toàn bộ đơn một cách tự động |
| Kiện hàng | Đơn vị vật lý có mã nhận diện riêng để kiểm đếm và bàn giao | Đếm số dòng quét hoặc số vận đơn thay cho số kiện duy nhất |
| Vận đơn | Hồ sơ vận chuyển liên kết người gửi, người nhận, dịch vụ và hàng được vận chuyển theo mô hình của doanh nghiệp | Mặc định một vận đơn luôn chỉ có một kiện |
| Lần giao | Một lần tổ chức thực hiện giao đến người nhận theo điều kiện mở lần giao đã thống nhất | Tạo lần giao thất bại chỉ vì không tìm thấy kiện tại điểm xuất tuyến |

Một vận đơn có thể gắn nhiều kiện nếu mô hình dịch vụ cho phép. Mã vận đơn chỉ đủ để xác nhận cả bộ kiện khi quy trình có cách chứng minh đầy đủ các kiện con. Nếu ba kiện cùng in một mã vận đơn, BA phải làm rõ cách nhận diện từng kiện, chẳng hạn số thứ tự kiện trong bộ và mã kiện con. Không thể quét cùng mã ba lần rồi kết luận đã nhận ba kiện khác nhau.

### 2.2. Danh sách đi giao và biên bản bàn giao có vai trò khác nhau

- **Danh sách đi giao dự kiến:** tập kiện được phân công cho nhân viên hoặc tuyến, có phiên bản và thời điểm hiệu lực.
- **Phiếu/bảng kê bàn giao thực tế:** tập kiện đã được hai bên xác nhận giao và nhận, kèm ngoại lệ nếu có.
- **Hồ sơ thiếu kiện:** hồ sơ xử lý chênh lệch giữa kế hoạch và bằng chứng thực tế; có người chịu trách nhiệm xử lý, không chỉ một dòng ghi chú.

Một chứng từ có thể chứa cả phần dự kiến và phần thực nhận, nhưng hai phần phải tách bạch. Chữ ký “nhận hàng” phải thể hiện đúng phạm vi người nhận đã kiểm tra, không ngầm xác nhận các kiện còn thiếu.

### 2.3. Định nghĩa vận hành của kiện thiếu tại bàn giao

Một kiện được ghi nhận **thiếu trước bàn giao** khi:

1. Kiện nằm trong danh sách dự kiến có hiệu lực đang được đối chiếu.
2. Không có đủ bằng chứng xác nhận kiện hiện diện và được bàn giao cho đúng nhân viên.
3. Chênh lệch đã được ghi nhận ở cấp mã kiện, không chỉ ở cấp tổng số lượng.

Đây là kết luận về **chênh lệch bàn giao tại thời điểm kiểm tra**, chưa phải kết luận kiện đã mất, ai làm mất hoặc ai phải bồi thường. Nhật ký cho thấy kiện từng được quét tại khu chia chọn chỉ chứng minh sự kiện đó, không chứng minh kiện vẫn đang nằm ở vị trí ấy.

## 3. Phân loại trước khi chọn cách xử lý

| Tình huống quan sát | Phân loại ban đầu | Việc cần xác minh | Không được làm ngay |
|---|---|---|---|
| Danh sách có kiện, không tìm thấy vật lý | Thiếu tại điểm bàn giao | Vị trí cuối có bằng chứng, luồng chia chọn, lần bàn giao trước | Gán trạng thái đã nhận cho nhân viên |
| Kiện có mặt nhưng thiết bị không đọc được mã | Lỗi xác thực/nhãn | Nhận diện bằng dữ liệu thay thế theo quyền được duyệt | Quét mã kiện khác để bù số lượng |
| Kiện có mặt, quét báo không thuộc danh sách | Hàng ngoài danh sách hoặc phân công sai | Kiện thuộc tuyến nào, phiên bản nào, có đang do người khác nhận không | Cho đi kèm tuyến mà không bổ sung bàn giao |
| Danh sách vẫn có kiện đã chuyển sang tuyến khác | Danh sách cũ hoặc xung đột phân công | Phiên bản đang hiệu lực và quyết định điều chuyển | Ghi mất hàng vì không thấy ở tuyến cũ |
| Một vận đơn nhiều kiện, chỉ có một phần bộ kiện | Thiếu thành phần của bộ | Số kiện dự kiến, chính sách giao đủ bộ/giao một phần | Đánh dấu cả vận đơn đủ hàng sau một lần quét |
| Có biên nhận bàn giao hợp lệ cho nhân viên trước đó, nay không tìm thấy | Chênh lệch sau khi đã nhận | Chuỗi giữ hàng và các bàn giao tiếp theo | Sửa ngược thành thiếu trước bàn giao để chuyển trách nhiệm |
| Dữ liệu nhận hàng nằm trên thiết bị chưa đồng bộ | Chưa đủ dữ liệu trung tâm | Chứng từ tạm, nhật ký thiết bị, thực tế hàng và người giữ | Kết luận chắc chắn chưa bàn giao chỉ vì máy chủ chưa có sự kiện |

Phân loại ban đầu có thể thay đổi sau đối soát. Mỗi lần đổi phải giữ lại lý do và bằng chứng cũ, thay vì xóa lịch sử để hồ sơ trông “khớp”.

## 4. Các nguyên tắc nghiệp vụ phải giữ

### 4.1. Phân công không đồng nghĩa với chuyển trách nhiệm giữ hàng

Việc thêm kiện vào tuyến tạo ra trách nhiệm chuẩn bị hoặc thực hiện công việc, nhưng không tự chứng minh nhân viên đã giữ kiện. Trách nhiệm giữ hàng thay đổi khi có sự kiện bàn giao hợp lệ theo quy trình doanh nghiệp.

Một lần quét có thể chỉ là bước kiểm hàng dự kiến. BA cần định nghĩa rõ khi nào quét là bằng chứng kiểm tra, khi nào cần thêm xác nhận hai bên và khi nào bàn giao được chốt. Nếu thực tế doanh nghiệp dùng từng lần quét để chốt nhận, quy trình sửa sai phải dựa trên từng biên nhận đó, không áp dụng giả định “chưa chốt cả danh sách thì chưa nhận gì”.

### 4.2. Đếm kiện duy nhất, không đếm lượt quét

Với một phiên bản danh sách:

```text
E = tập mã kiện dự kiến có hiệu lực
V = tập mã kiện đã xác thực hiện diện trong phiên kiểm hàng
M = E \ V                  : tập thiếu so với dự kiến
U = V \ E                  : tập có mặt nhưng ngoài danh sách
R = tập kiện thực nhận được chốt bàn giao
```

Quét trùng không làm tăng kích thước của `V`. `R` chỉ gồm những kiện đủ điều kiện nhận, không nhất thiết bằng toàn bộ `V`: có kiện hiện diện nhưng phải giữ lại vì thiếu thành phần còn lại của bộ hàng.

Sau khi danh sách được điều chỉnh, phải đối chiếu lại với phiên bản mới. Không dùng kết quả “đủ” của phiên bản cũ để chốt phiên bản mới có nội dung khác.

### 4.3. Ngoại lệ bàn giao không tự tạo kết quả giao cho người nhận

Thiếu kiện tại điểm xuất tuyến không phải bằng chứng “người nhận vắng mặt”, “khách từ chối” hoặc “giao không thành công”. Không sinh bằng chứng giao hàng cho khách (POD) trong quy trình này. Ảnh khu vực bàn giao, chữ ký kho và nhân viên là bằng chứng bàn giao nội bộ, không thay thế POD.

Nếu hệ thống mở lần giao từ thời điểm lập tuyến, cần có cách biểu diễn “chưa thực hiện/hủy phân công trước khi thực hiện” theo chính sách đã định nghĩa. Không tính thành một lần giao thất bại cho khách chỉ để giải phóng công việc khỏi ứng dụng.

### 4.4. Không tự suy tiền phải thu từ số kiện còn lại

Ba kiện không có nghĩa mỗi kiện chiếm một phần ba COD. Một kiện có thể chứa phần lớn giá trị, phí có thể tính theo đơn hoặc vận đơn, và khách có thể chỉ chấp nhận đủ bộ. COD được phép thu phải dựa trên phương án giao đã được phê duyệt và cấu phần tiền có căn cứ.

### 4.5. Bảo toàn lịch sử và chỉ một bàn giao có hiệu lực cho cùng phạm vi

Không để một kiện cùng lúc được chốt nhận vào hai tuyến chưa có bàn giao chuyển tiếp hợp lệ. Điều chỉnh danh sách phải giữ được bản cũ, bản mới, người duyệt, lý do và chênh lệch giữa hai bản. Hủy một phân công không có nghĩa là hủy vận đơn hoặc xóa bằng chứng nhận hàng đã phát sinh.

## 5. Vai trò và quyền quyết định

| Vai trò | Trách nhiệm chính | Giới hạn cần thể hiện trong yêu cầu |
|---|---|---|
| Nhân viên giao hàng | Đối chiếu mã kiện, báo thiếu, xác nhận số kiện thực nhận | Không tự nhận thay kiện chưa có; không tự đổi COD hoặc lý do giao thất bại |
| Nhân viên kho/bàn giao | Kiểm tra hiện diện, tìm tại khu vực liên quan, xác nhận hàng giữ lại | Không sửa lịch sử bàn giao để hợp thức hóa chênh lệch |
| Điều phối | Xác định phạm vi ảnh hưởng, điều chỉnh tuyến và phiên bản danh sách, giao người xử lý hồ sơ | Không tự thay chính sách giao một phần của khách/dịch vụ |
| Quản lý ca/điểm khai thác | Duyệt ngoại lệ, xử lý vượt thời gian chờ, giải quyết xung đột chứng cứ | Quyết định phải có căn cứ; không coi quyền duyệt là bằng chứng hàng đã hiện diện |
| Chăm sóc khách hàng/đầu mối khách hàng | Xác nhận khả năng đổi cam kết hoặc giao một phần nếu cần theo hợp đồng | Chỉ liên hệ và cập nhật trong phạm vi được phân quyền |
| Đối soát COD | Kiểm soát số phải thu, thực thu và việc phân bổ khi giao nhiều phần | Không ghi nợ nhân viên cho kiện chưa giao, chưa phát sinh tiền phải nộp |

BA cần tách **người đang giữ hàng**, **người xử lý ngoại lệ**, **người được phân công giao** và **người chịu trách nhiệm tài chính đã được xác định**. Bốn vai trò này không mặc nhiên là cùng một người.

## 6. Luồng xử lý từ phát hiện đến xuất tuyến

```mermaid
flowchart TD
    A["Mở danh sách và phiên bản hiệu lực"] --> B["Xác thực từng mã kiện duy nhất"]
    B --> C{"Đủ kiện theo kế hoạch?"}
    C -->|Có| H["Đối chiếu phạm vi, COD và chốt bàn giao"]
    C -->|Không| D["Mở hồ sơ thiếu, giữ nguyên bằng chứng kiểm"]
    D --> E["Kho đối soát vật lý, nhật ký và bàn giao trước"]
    E --> F{"Đã tìm thấy và đủ điều kiện nhận?"}
    F -->|Có| B
    F -->|Chưa| G["Duyệt giữ bộ hoặc giao một phần có căn cứ"]
    G --> I["Lập bản điều chỉnh và xác nhận phần giữ lại"]
    I --> H
    H --> J["Xuất tuyến đúng tập thực nhận"]
    J --> K["Theo dõi ngoại lệ đến khi đủ bằng chứng kết thúc"]
```

Sơ đồ không đồng nhất việc cho tuyến đi với việc đóng hồ sơ thiếu. Nếu chưa đủ điều kiện bàn giao ngoại tuyến hoặc còn xung đột về người giữ, phần bị ảnh hưởng phải được giữ và chuyển quyết định trước bước chốt.

### Bước 1: Mở đúng danh sách có hiệu lực

Nhân viên và bên bàn giao phải thấy mã danh sách, phiên bản, nhân viên/tuyến, ngày vận hành, số kiện dự kiến và các nhóm nhiều kiện. Phiên kiểm hàng cần gắn với phiên bản cụ thể.

Nếu phát hiện bản trên thiết bị đã cũ, không âm thầm thay toàn bộ nội dung giữa lúc đang ký nhận. Hiển thị phần thay đổi và yêu cầu xác nhận lại phạm vi bị ảnh hưởng. Các kiện mới bổ sung phải được kiểm tra thực tế.

### Bước 2: Đối chiếu đến mã kiện và nhóm liên quan

Quét hoặc xác thực từng kiện. Hiển thị riêng:

- Số kiện dự kiến, số kiện duy nhất đã kiểm tra và số chưa thấy.
- Mã kiện chưa có bằng chứng hiện diện.
- Lượt quét trùng, kiện ngoài danh sách và mã không xác định được.
- Những vận đơn/đơn hàng có bộ kiện chưa đầy đủ.

Nếu chỉ hiện “11/12”, người vận hành vẫn chưa biết thiếu kiện nào, ảnh hưởng khách nào và có được giao 11 kiện còn lại hay không.

### Bước 3: Mở ngoại lệ, chưa chuyển trách nhiệm sai

Ghi nhận từng kiện thiếu, thời điểm phát hiện, phiên bản danh sách và người báo. Giữ dấu vết kiểm hàng ban đầu. Bản danh sách có chênh lệch không được chốt theo cách khiến người nhận xác nhận đủ các kiện chưa có.

Hệ thống có thể cho chốt riêng các kiện hợp lệ nếu nghiệp vụ cho phép bàn giao từng phần. Nếu doanh nghiệp chốt theo toàn bộ chứng từ, phải lập bản điều chỉnh trước khi ký. Cả hai mô hình đều phải ngăn chữ ký hoặc nút xác nhận bao phủ nhầm kiện thiếu.

### Bước 4: Đối soát nhanh bằng hàng thực tế và nhật ký

Bên kho kiểm tra khu chờ giao, tuyến lân cận, hàng bị giữ, khu nhãn lỗi và khu chia nhầm có liên quan. Điều phối đọc chuỗi sự kiện cần thiết:

1. Kiện đã đến điểm khai thác hay mới chỉ có kế hoạch đến?
2. Lần quét cuối thể hiện hoạt động gì, ai thực hiện và ở khu vực nào?
3. Có bàn giao đã chốt cho người khác hoặc tuyến khác không?
4. Có sự kiện chưa đồng bộ, quét lặp hoặc điều chỉnh danh sách không?
5. Vật lý hiện tại có khớp mã kiện và người giữ được ghi nhận không?

Một mã được quét ở khu xuất không đủ chứng minh đã trao cho nhân viên. Một chữ ký tổng không chỉ rõ kiện cũng có thể không đủ để phân định chênh lệch. BA phải xác định mức bằng chứng doanh nghiệp chấp nhận và cách chuyển cấp khi bằng chứng mâu thuẫn.

### Bước 5: Chọn phương án theo phạm vi ảnh hưởng

- **Tìm thấy trước khi chốt:** xác thực đúng kiện, bổ sung vào kết quả kiểm, đối chiếu lại và chốt theo quy trình.
- **Có hàng nhưng nhãn không đọc được:** xác minh, sửa/đổi nhãn theo quyền; giữ liên kết với mã gốc và người xác nhận. Không tạo kiện mới chỉ để vượt lỗi đọc mã.
- **Chưa tìm thấy, các kiện khác độc lập:** loại/giữ phân công của kiện thiếu khỏi tập xuất tuyến; cho phần đủ điều kiện đi giao bằng chứng từ hợp lệ.
- **Thiếu một kiện trong bộ bắt buộc giao đủ:** giữ lại cả phần bộ đang có; điều chỉnh tuyến để nhân viên không mang đi các kiện chưa được phép giao.
- **Cho phép giao một phần:** chỉ xuất phần đủ khi có căn cứ cho phép, phạm vi hàng cụ thể, tiền phải thu được duyệt và cách xử lý phần còn lại.
- **Đã chứng minh bàn giao trước đó:** chuyển sang hồ sơ chênh lệch sau nhận, không sửa ngược dấu vết thành thiếu trước nhận.

Thời gian tìm kiếm ban đầu, người được duyệt cho xuất tuyến và ngưỡng chuyển cấp phải được cấu hình theo ca, điểm khai thác và cam kết dịch vụ. Mục đích của giới hạn chờ là có quyết định rõ ràng, không phải hết thời gian thì tự nhận đủ hoặc tự tuyên bố mất hàng.

### Bước 6: Chốt danh sách và bàn giao theo thực tế

Trước khi xuất tuyến, các bên cần đối chiếu:

- Tập kiện thực nhận có đúng với phương án đã duyệt không?
- Kiện bị giữ lại đang ở đâu, ai tiếp tục giữ và có xác nhận tương ứng chưa?
- Kiện thiếu đã được loại khỏi phạm vi chữ ký nhận hàng chưa?
- COD trên danh sách giao có đúng phạm vi được phép giao không?
- Nhân viên có nhận bản danh sách cuối và hiểu các thay đổi không?

Việc xác nhận giữ lại hai kiện có mặt tại kho khác với xác nhận đã tìm thấy một kiện còn thiếu. Không dùng một ô “đã xử lý” để gộp hai việc này.

### Bước 7: Theo dõi đến khi đóng hồ sơ thiếu

Xuất được phần tuyến còn lại không đồng nghĩa ngoại lệ đã hoàn tất. Hồ sơ thiếu cần người xử lý và hạn xem xét tiếp theo. Có thể đóng thiếu khi có kết quả đủ chứng cứ, chẳng hạn tìm thấy tại kho và xác nhận vị trí giữ mới hoặc xác định là danh sách cũ. Nếu chuyển chính thức sang quy trình điều tra thất lạc, phải ghi trạng thái chuyển điều tra, hồ sơ liên kết và người tiếp nhận; chưa kết luận chênh lệch đã được giải quyết.

Nếu chỉ chuyển cho bộ phận khác, phải phân biệt “đã chuyển xử lý” với “đã giải quyết”. Trạng thái hàng hóa và trách nhiệm giữ hàng vẫn cần phản ánh đúng mức độ đã xác minh.

## 7. Mô hình trạng thái: tách hàng hóa, công việc và ngoại lệ

Không nên ép tất cả diễn biến vào một trạng thái vận đơn. Có thể mô hình hóa các chiều riêng:

| Chiều thông tin | Ví dụ giá trị | Ý nghĩa |
|---|---|---|
| Phân công xuất tuyến | Dự kiến, đang đối chiếu, được phép nhận, đã chốt nhận, rút khỏi phân công | Kiện có nằm trong phạm vi công việc và chứng từ nào |
| Giữ hàng | Kho đang giữ, nhân viên đang giữ, chưa xác định sau đối soát | Bên giữ hàng theo bằng chứng và mức chắc chắn được ghi nhận |
| Ngoại lệ thiếu | Mới báo, đang xác minh, chờ quyết định, đã tìm thấy, chuyển điều tra, đã đóng | Tiến độ giải quyết chênh lệch |
| Thực hiện giao khách | Chưa thực hiện, đang thực hiện, kết quả giao theo quy trình | Không được suy ra chỉ từ việc thiếu tại bàn giao |
| COD | Chưa đủ điều kiện thu, được phép thu theo phạm vi, đã thu, đã đối soát | Nghĩa vụ tài chính không đồng nhất với tiến độ quét hàng |

“Kho đang giữ” không có nghĩa đã xác nhận được vị trí chính xác nếu kiện đang thiếu. Có thể ghi **bên giữ theo bàn giao hợp lệ gần nhất: kho; vị trí hiện tại: chưa xác định**. Cách diễn đạt này rõ hơn việc khẳng định kiện chắc chắn nằm trong kho.

### Một số chuyển trạng thái và điều kiện gác

| Sự kiện | Điều kiện cần | Kết quả được phép | Kết quả bị cấm |
|---|---|---|---|
| Báo thiếu lúc đối chiếu | Kiện thuộc bản danh sách đang kiểm; chưa có nhận hàng hợp lệ trong phạm vi đó | Mở ngoại lệ; giữ chưa chốt nhận kiện thiếu | Tự chuyển thành đang giao |
| Quét trùng cùng kiện | Đã có bằng chứng kiểm tra cùng phiên | Ghi lượt quét, cảnh báo; giữ nguyên số kiện duy nhất | Tăng số thực nhận |
| Rút kiện khỏi tuyến vì thiếu | Đúng quyền; có lý do; chưa làm mất dấu bàn giao đã chốt | Tạo bản điều chỉnh hoặc sự kiện rút phân công | Hủy vận đơn, xóa COD gốc |
| Chốt nhận một phần danh sách | Phạm vi tường minh; kiện đủ điều kiện; các bên xác nhận | Chuyển trách nhiệm cho đúng tập thực nhận | Chuyển trách nhiệm cho phần chưa nhận |
| Tìm thấy kiện tại kho sau xuất tuyến | Xác minh mã và vị trí; liên kết hồ sơ thiếu | Ghi tìm thấy, xác nhận người giữ; lập kế hoạch bàn giao mới | Tự thêm lại vào tuyến đã chốt hoặc tính đã giao khách |
| Nhận sự kiện đến muộn | Đối chiếu danh tính kiện, người thao tác, phiên bản và bằng chứng liên quan | Bổ sung lịch sử; chuyển người có quyền xem xét nếu mâu thuẫn | Ghi đè trạng thái hiện tại chỉ vì sự kiện vừa đến máy chủ |

## 8. Dữ liệu và chứng cứ tối thiểu

### 8.1. Hồ sơ ngoại lệ phải trả lời được câu hỏi vận hành

| Nhóm dữ liệu | Nội dung cần có | Câu hỏi trả lời |
|---|---|---|
| Định danh | Mã ngoại lệ, mã kiện, mã vận đơn, mã đơn liên quan | Chính xác hàng nào bị ảnh hưởng? |
| Kế hoạch | Danh sách, phiên bản, tuyến, nhân viên, số kiện trong bộ | Kế hoạch nào đang được đối chiếu? |
| Kết quả kiểm | Mã kiện dự kiến, đã xác thực, thiếu, ngoài danh sách, giữ lại | Chênh lệch ở đâu và phạm vi thực nhận là gì? |
| Thời điểm | Thời điểm sự kiện, thời điểm hệ thống nhận, múi giờ áp dụng | Sự kiện xảy ra khi nào và đến hệ thống khi nào? |
| Chủ thể | Người quét, người giao, người nhận, người duyệt | Ai thực hiện hoặc xác nhận điều gì? |
| Bằng chứng | Tham chiếu nhật ký quét, chứng từ bàn giao, biên bản kiểm, ảnh theo quy định | Căn cứ nào hỗ trợ kết luận? |
| Quyết định | Lý do, phương án, quyền phê duyệt, bản điều chỉnh | Vì sao cho đi hoặc giữ lại? |
| Theo dõi | Người xử lý tiếp, thời hạn, kết quả, hồ sơ liên quan | Việc gì còn mở sau khi tuyến rời kho? |

Bằng chứng nên được tham chiếu đến bản gốc có kiểm soát truy cập. Không cần sao chép số điện thoại, địa chỉ đầy đủ của người nhận vào mọi ghi chú thiếu kiện. Người kiểm kho chỉ cần thông tin cần thiết để nhận diện và xử lý đúng hàng.

### 8.2. Đọc nhật ký theo ngữ nghĩa nghiệp vụ

Một chuỗi sự kiện minh họa:

| Thời điểm sự kiện | Sự kiện | Điều có thể kết luận |
|---|---|---|
| 07:42 | Kho quét `K731-03` vào khu chờ xuất B-02 | Có bằng chứng kiện đã qua khu chờ xuất lúc đó |
| 07:50 | Danh sách v1 đưa `K731-03` vào tuyến T-07 | Có phân công dự kiến, chưa chứng minh nhân viên nhận |
| 07:56 | Nhân viên quét các kiện khác, chưa có `K731-03` | Phiên kiểm chưa chứng minh đủ hàng |
| 07:58 | Hai bên ghi nhận thiếu `K731-03` | Có ngoại lệ bàn giao, chưa thể khẳng định thất lạc |
| 08:12 | Kho xác thực tìm thấy `K731-03` tại khu chia nhầm | Có bằng chứng vị trí mới; cần liên kết và xử lý ngoại lệ |

Không dùng phép sắp xếp thời gian đơn thuần để suy trạng thái. Một sự kiện quét kho xảy ra sớm nhưng gửi lên muộn không đưa kiện từ “nhân viên đã nhận hợp lệ” trở lại “kho đang giữ”. Ngược lại, một sự kiện nhận hàng gửi muộn có thể cho thấy dữ liệu đang mâu thuẫn và cần đối soát, không tự bị bỏ qua vì “đã rút khỏi tuyến”.

## 9. Lỗi thường gặp và cách sửa

### 9.1. Quét trùng làm đủ số lượng giả

Danh sách có 12 kiện, chỉ hiện diện 11 kiện. Nếu một kiện bị quét hai lần, ứng dụng không được hiển thị “đã đủ 12 kiện” theo số dòng quét. Cần giữ cả lượt quét để kiểm tra nhưng kết quả kiểm đếm vẫn là 11 mã kiện duy nhất.

**Hệ quả của cách làm sai:** Nhân viên có thể ký nhận cả kiện chưa nhận và ngoại lệ thiếu bị che khuất. **Cách sửa cụ thể:** Đối chiếu tập mã duy nhất với danh sách hiệu lực; hiển thị riêng 12 lượt quét, 11 kiện hiện diện và mã còn thiếu, không chỉ một bộ đếm tổng.

Quét trùng khác với lần quét ở công đoạn mới. Một kiện đã quét tại kho rồi được quét xác nhận bàn giao là hai hoạt động hợp lệ, nhưng vẫn chỉ là một kiện vật lý trong lần bàn giao đó.

### 9.2. Mất kết nối khi đang nhận hàng

**Biểu hiện sai:** Cho ký nhận toàn bộ bản lưu cục bộ rồi coi như máy chủ đã xác nhận. **Hệ quả:** Hàng có thể đã bị điều chuyển ở trung tâm trong lúc thiết bị mất mạng, dẫn đến hai người cùng được ghi nhận giữ một kiện.

BA cần thống nhất cơ chế dự phòng thay vì coi không có mạng là được phép bỏ kiểm soát:

- Thiết bị hiển thị rõ danh sách lưu cục bộ và phiên bản đang sử dụng.
- Bằng chứng chưa đồng bộ phải phân biệt với chứng từ đã chốt tại trung tâm.
- Nếu cho bàn giao ngoại tuyến, cần chứng từ dự phòng chỉ rõ từng kiện thực nhận, từng kiện thiếu, người giao/nhận, thời điểm và người cho phép theo chính sách.
- Nếu không đủ điều kiện chứng minh phạm vi nhận hoặc không kiểm soát được phân công xung đột, giữ phần bị ảnh hưởng và chuyển quyết định, không ký nhận toàn bộ để vượt lỗi.
- Khi có mạng lại, đối chiếu chứng từ tạm với các điều chỉnh đã phát sinh. Không tạo thêm một lần nhận chỉ vì thiết bị gửi lại cùng thao tác.

Trong thời gian ngoại tuyến, trung tâm có thể chưa biết đầy đủ ai đang giữ hàng. Vận hành phải có cách thông báo và hạn chế điều chuyển trùng phù hợp, không hứa rằng màn hình trung tâm luôn phản ánh tức thời.

### 9.3. Sự kiện đến sai thứ tự

**Biểu hiện sai:** Sự kiện nào đến máy chủ cuối cùng thì được ghi đè trạng thái hiện tại. **Hệ quả:** Quét kho cũ có thể đảo ngược bàn giao hợp lệ hoặc sự kiện nhận muộn bị bỏ sót, làm sai người giữ. **Cách sửa:** Kiểm tra loại sự kiện, phiên kiểm, bản danh sách và chứng từ gốc trước khi quyết định ảnh hưởng trạng thái.

Ví dụ, bản rút phân công v2 đã được duyệt, sau đó thiết bị gửi lên một sự kiện nhận hàng khai báo thời điểm trước v2. Cần kiểm tra sự kiện đó là quét kiểm hàng hay chốt nhận, thuộc bản nào, có chứng từ hỗ trợ không và hiện ai đang giữ hàng. Không được tự động dùng thời điểm trên thiết bị để chuyển trách nhiệm; đồng hồ thiết bị có thể sai hoặc sự kiện có thể bị gắn nhầm phiên.

Kết quả xem xét có thể là bổ sung bằng chứng còn thiếu, đính chính quyết định điều chỉnh hoặc bác sự kiện không hợp lệ với lý do. Mọi lựa chọn phải giữ được lịch sử; không sửa timestamp để làm chuỗi sự kiện trông thuận chiều.

### 9.4. Tìm thấy sau khi tuyến đã rời điểm khai thác

**Biểu hiện sai:** Sửa tăng số thực nhận trên bảng kê chuyến cũ khi kho báo tìm thấy kiện. **Hệ quả:** Nhân viên bị gán giữ hàng chưa hề nhận và dấu vết chuyến đã chốt không còn đáng tin. **Cách sửa:** Giữ nguyên bảng kê cũ, xác nhận vị trí mới và tạo phân công/bàn giao tiếp theo nếu được duyệt.

Tìm thấy kiện không đồng nghĩa nhân viên đang đi giao đã có kiện đó. Kho xác nhận vị trí và người giữ, điều phối quyết định kế hoạch mới: chuyến sau, tuyến khác hoặc bàn giao bổ sung được cho phép. Nếu chuyển cho nhân viên trên tuyến, phải có bàn giao mới với địa điểm, người giao/nhận và phạm vi rõ ràng.

Bản danh sách đã chốt của chuyến trước không tự được sửa tăng số thực nhận. Cam kết giao và thông tin cho khách chỉ được cập nhật theo phương án mới đã xác nhận.

### 9.5. Phát hiện kiện ngoài danh sách

**Biểu hiện sai:** Thấy thiếu một kiện và dư một kiện nên cho rằng tổng số đã khớp. **Hệ quả:** Tuyến mang nhầm hàng trong khi khách của kiện thiếu vẫn không được phục vụ; đối soát mã kiện và COD đều có thể sai.

Kiện dư không được dùng để bù cho kiện thiếu. Cần tách thành ngoại lệ khác, giữ ở nơi quy định và kiểm tra phân công. Nếu được chuyển tuyến, quyết định điều chuyển và bàn giao phải hoàn tất trước khi tính vào tập thực nhận của tuyến mới.

### 9.6. Chia đều COD theo số kiện hoặc ghi nợ ngay lúc nhận tuyến

**Biểu hiện sai:** Vận đơn ba kiện có COD 1.200.000 đồng nên mặc định hai kiện được thu 800.000 đồng, hoặc ghi toàn bộ 1.200.000 đồng thành tiền nhân viên phải nộp. **Hệ quả:** Phân bổ tiền sai giá trị hàng và phát sinh công nợ thu hộ khi chưa có giao dịch thu. **Cách sửa:** Chỉ mở quyền thu khi giao một phần được duyệt và có cơ sở phân bổ; với giá trị 400.000 và 350.000 đồng thì phần được thu là 750.000 đồng. Bảng kê tách số được phép thu, thực thu có chứng từ và thực nộp; khoản lệch phải có hồ sơ đối soát, không sửa số kiện để cân tiền.

## 10. Giao một phần và kiểm soát COD

Thiếu một kiện tạo ra hai quyết định khác nhau:

1. Có được bàn giao phần hàng còn lại cho nhân viên không?
2. Có được giao phần đó cho người nhận và thu tiền không?

Cho phép nhân viên mang hàng không mặc nhiên có nghĩa được giao một phần cho khách. Nếu mục đích chỉ là chuyển nội bộ, hệ thống phải biểu diễn đúng công việc, không hiển thị cho khách là đang giao đầy đủ vận đơn.

Trước khi duyệt giao một phần cần có:

- Căn cứ dịch vụ/khách hàng cho phép và người có quyền xác nhận.
- Danh mục hàng hoặc giá trị gắn với phần được giao, không chỉ số kiện.
- COD phải thu cho phần hiện tại, phần còn lại và cách xử lý phí, chiết khấu, hoàn tiền nếu có.
- Quy tắc ghi nhận POD cho phần đã giao và cách thể hiện phần chưa giao.
- Kế hoạch giao phần còn lại; điều kiện tổng hợp trạng thái đơn/vận đơn.

Một bất biến tài chính cần bảo vệ:

```text
Tổng COD còn phải thu đã được duyệt
= COD của các phần đang được phép thu nhưng chưa thu
  + COD của phần còn lại chưa đến điều kiện thu
```

Số đã thu được theo dõi riêng và chỉ giảm nghĩa vụ còn phải thu khi có giao dịch thu hợp lệ. Nếu có điều chỉnh thương mại, phải có chứng từ điều chỉnh tương ứng. Không giảm COD vì kiện đang thiếu và không biến COD dự kiến thành khoản nhân viên phải nộp khi chưa phát sinh thu tiền.

Nếu nhân viên đã thu sai số tiền trong một lần giao một phần về sau, mở chênh lệch đối soát liên kết với phạm vi giao và chứng từ thu. Không sửa kết quả kiểm hàng ban đầu, không nhập khoản thu giả cho kiện thiếu và không thu lại của khách chỉ để cân bảng kê.

## 11. Sản phẩm mẫu: xử lý đầu-cuối 12 kiện dự kiến, 11 kiện hiện diện

### 11.1. Dữ kiện

Đây là tình huống học tập giả định, dùng riêng trong bài:

- Tuyến `T-07`, nhân viên `NV-08`, danh sách `DS-07` phiên bản v1 có 12 kiện.
- Chín kiện thuộc các đơn độc lập khác, đã xác thực và đủ điều kiện đi giao.
- Đơn `DH-731`, vận đơn `VD-731` gồm ba kiện dưới đây.
- Dịch vụ của `VD-731` yêu cầu giao đủ bộ. Chưa có phê duyệt giao một phần.
- Phí vận chuyển đã thanh toán trước. COD chỉ gồm giá trị hàng, tổng 1.200.000 đồng.
- Trong tình huống này, quét tại khu bàn giao là bước kiểm, chưa chuyển trách nhiệm giữ hàng; trách nhiệm chuyển khi hai bên chốt bảng kê thực nhận.

| Kiện | Giá trị hàng phục vụ đối soát | Kết quả kiểm lúc 07:56 |
|---|---:|---|
| `K731-01` | 400.000 đồng | Có mặt, quét đúng |
| `K731-02` | 350.000 đồng | Có mặt, quét đúng; có thêm một lượt quét trùng |
| `K731-03` | 450.000 đồng | Chưa tìm thấy |

Nhật ký cuối đã biết của `K731-03` là quét kho tại B-02 lúc 07:42. Chưa có bảng kê bàn giao hợp lệ cho nhân viên hoặc tuyến khác. Tổng lượt quét trong phiên có thể là 12 do quét trùng, nhưng chỉ có 11 mã kiện duy nhất.

### 11.2. Yêu cầu người học giải quyết

1. Có thể cho `NV-08` ký nhận 12 kiện không? Vì sao?
2. Những kiện nào được xuất tuyến theo chính sách hiện tại?
3. Hai kiện có mặt của `VD-731` phải được ghi nhận thế nào?
4. COD nào của `DH-731` được đưa vào phạm vi thu của chuyến này?
5. Nếu tìm thấy `K731-03` lúc 08:12 sau khi tuyến đã đi, có được sửa v1 thành đủ 12 không?
6. Nếu thiết bị gửi lại lượt quét `K731-02`, số thực nhận có thay đổi không?

### 11.3. Phương án tự đối chiếu

**Không ký nhận 12 kiện.** Hồ sơ ban đầu cần thể hiện 12 dự kiến, 11 hiện diện duy nhất và một kiện thiếu. Lượt quét trùng không bù được mã `K731-03`.

Do bắt buộc giao đủ bộ, `K731-01` và `K731-02` được giữ lại tại kho, chưa bàn giao cho `NV-08`. Kho xác nhận vị trí giữ hai kiện này. `K731-03` có ngoại lệ thiếu trước bàn giao; bên giữ theo bằng chứng bàn giao gần nhất vẫn là kho, nhưng vị trí hiện tại chưa xác định tại thời điểm báo thiếu.

Điều phối duyệt bản v2 chỉ gồm chín kiện độc lập đủ điều kiện. Hai bên đối chiếu và chốt thực nhận chín kiện. Bản v1 và kết quả kiểm 11 kiện vẫn được lưu, cùng quyết định rút ba kiện của `VD-731` khỏi phân công chuyến này.

Kiểm tra số lượng sau quyết định:

```text
12 kiện dự kiến ban đầu
= 9 kiện chốt nhận xuất tuyến
  + 2 kiện hiện diện nhưng giữ lại tại kho
  + 1 kiện đang thiếu trước bàn giao
```

Với `DH-731`, COD được phép thu trên chuyến này là **0 đồng**. Tổng nghĩa vụ COD của đơn vẫn là **1.200.000 đồng**, chưa phát sinh thu hay nghĩa vụ nộp tiền của `NV-08` từ đơn đó. Không suy ra tổng COD cả tuyến vì chưa có dữ liệu tiền của chín kiện còn lại.

Nếu lúc 08:12 kho tìm thấy `K731-03`, phải xác thực kiện, ghi vị trí và người giữ, cập nhật hồ sơ thiếu, rồi lập phương án giao đủ bộ tiếp theo. Không sửa lịch sử để nói `NV-08` đã nhận 12 kiện ở chuyến trước.

Việc gửi lại cùng lượt quét `K731-02` chỉ bổ sung/đối chiếu nhật ký tương ứng, không tăng số kiện duy nhất, không tăng số thực nhận và không tạo thêm nghĩa vụ COD.

### 11.4. Nhánh thay thế, không cộng dồn với phương án trên

Giả sử có phê duyệt hợp lệ cho giao một phần **trước khi chốt bàn giao**, và giá trị từng kiện trong bảng được chấp nhận làm cơ sở COD. Phí đã trả trước nên không có phí cần phân bổ thêm:

- Hai kiện `K731-01`, `K731-02` có thể được đưa vào phạm vi giao đã duyệt.
- COD được phép thu cho hai kiện là `400.000 + 350.000 = 750.000 đồng`.
- Phần còn lại tương ứng `K731-03` là `450.000 đồng`, chưa được ghi là đã thu.
- Phạm vi xuất tuyến có thể là 11 kiện, thay vì chín kiện của phương án giao đủ bộ.
- POD sau này phải xác nhận đúng phần giao thành công; chưa hoàn tất cả `VD-731` chỉ vì hai kiện đã đến khách.

Đây là một nhánh giả định riêng. Không được vừa áp dụng kết quả giữ bộ của phương án chính vừa tính COD 750.000 đồng của phương án giao một phần.

### 11.5. Bộ kết quả bàn giao hoàn chỉnh của phương án chính

Bảng sau là nội dung đầu ra cần có khi đã thực hiện quyết định giữ đủ bộ ở mục 11.3; không phải phê duyệt thêm một nhánh giao một phần.

| Hồ sơ/nhóm hàng | Kết quả chốt | Bằng chứng và việc tiếp theo |
|---|---|---|
| `DS-07` v1 | Giữ 12 kiện dự kiến, 11 mã hiện diện; có lượt quét trùng `K731-02` | Lưu nhật ký phiên kiểm gốc; không cho chữ ký nhận bao phủ 12 kiện |
| `DS-07` v2 và bảng kê thực nhận | Chín kiện độc lập được đối chiếu lại và chốt cho `NV-08` trên `T-07`; rút cả ba kiện `VD-731` | Lưu quyết định điều phối, tập mã thực nhận và xác nhận hai bên; v1 không bị xóa |
| `K731-01`, `K731-02` | Có mặt, giữ tại kho; chưa chuyển giữ hàng cho `NV-08` | Kho xác nhận nơi lưu giữ trong biên bản giữ hàng; không ghi hai kiện này là thiếu |
| `K731-03` trước khi tìm thấy | Thiếu trước bàn giao; bên giữ theo chứng từ gần nhất là kho, vị trí hiện tại chưa rõ | Hồ sơ thiếu giao bên kho xác minh, điều phối theo dõi; hạn xem xét phải theo quy định ca, không tự tuyên bố mất |
| Phạm vi COD của `DH-731` | Chuyến hiện tại được thu 0 đồng; 1.200.000 đồng còn phải thu theo nghĩa vụ hợp lệ; chưa thực thu/nộp | Bảng kê COD không gán khoản phải nộp của đơn này cho `NV-08`; không suy tổng COD chín kiện độc lập |
| `K731-03` được xác thực lúc 08:12 | Chuyển ngoại lệ sang tìm thấy; kho ghi vị trí và người giữ mới | Liên kết chứng cứ tìm thấy và lập kế hoạch giao đủ bộ tiếp theo; chỉ đóng thiếu sau khi hồ sơ đủ chứng cứ, không sửa thực nhận chuyến cũ |
| Kết quả giao khách và POD | Chưa có kết quả giao của `VD-731` trong chuyến này | Không sinh POD hoặc lý do khách vắng từ việc thiếu tại kho; POD chỉ phát sinh theo giao thực tế sau đó |

### 11.6. Ba quyết định thiết kế và lý do

1. **Giữ riêng bản dự kiến, bản thực nhận và hồ sơ thiếu:** Cùng một thời điểm có thể có 12 dự kiến nhưng chỉ chín thực nhận; lưu ba phạm vi tránh chữ ký nhận lan sang kiện thiếu hoặc kiện giữ lại.
2. **Áp chính sách đủ bộ trước khi chọn tập xuất tuyến:** Hai kiện hiện diện vẫn bị giữ vì không đủ điều kiện giao, nên phép trừ “12 trừ một bằng 11 thực nhận” không đúng. Quy tắc này bảo vệ cam kết với người nhận, không chỉ khớp số đếm kho.
3. **Tách sự kiện giữ hàng khỏi tiền và kết quả giao:** Tìm thấy tại kho chỉ giải quyết vị trí; không chứng minh nhân viên nhận, khách đã nhận hay tiền đã thu. Việc tách chiều trạng thái cho phép nhận sự kiện muộn mà không tạo POD hoặc công nợ giả.

## 12. Tiêu chí nghiệm thu tập trung vào ngoại lệ

| Mã | Cho trước | Khi | Kết quả cần quan sát |
|---|---|---|---|
| AC-01 | Danh sách 12 kiện, chỉ 11 mã hiện diện | Nhân viên yêu cầu chốt đủ 12 | Không cho xác nhận đủ; chỉ rõ mã thiếu; chưa chuyển trách nhiệm kiện thiếu |
| AC-02 | Đã quét một kiện trong phiên | Quét lại hoặc gửi lại cùng thao tác | Không tăng số kiện duy nhất, số thực nhận hay tiền; vẫn truy được lượt quét |
| AC-03 | Một vận đơn có ba kiện con | Chỉ một kiện được xác thực | Không coi vận đơn đã đủ ba kiện; hiển thị phần bộ còn thiếu |
| AC-04 | Có chín kiện độc lập và bộ ba kiện thiếu một, chính sách giao đủ bộ | Điều phối duyệt giữ bộ và cho phần độc lập đi | Danh sách cuối có chín kiện; hai kiện có mặt có xác nhận giữ kho; một hồ sơ thiếu còn mở |
| AC-05 | Chưa có phê duyệt giao một phần hoặc chưa xác định COD phần giao | Yêu cầu đưa hai kiện của bộ lên tuyến để giao khách | Không mở quyền giao/thu tùy ý; chỉ rõ điều kiện còn thiếu để người có quyền quyết định |
| AC-06 | Giao một phần đã duyệt: 750.000 đồng hiện tại, 450.000 đồng còn lại | Chốt phần hàng được phép nhận | Chứng từ ghi đúng phạm vi; tổng còn phải thu trước phát sinh thu vẫn 1.200.000 đồng |
| AC-07 | Ngoại lệ đang mở, tuyến đã xuất phát với chín kiện | Kho tìm thấy kiện thiếu | Ghi tìm thấy và người giữ; không tự tăng thực nhận chuyến đã chốt; cần phân công/bàn giao tiếp theo |
| AC-08 | Có bản v2 đã điều chỉnh | Nhân viên dùng bản v1 cũ để xác nhận | Không chốt âm thầm theo v1; hiển thị/xử lý chênh lệch và yêu cầu đối chiếu phạm vi hiệu lực |
| AC-09 | Thiết bị ngoại tuyến có chứng từ nhận tạm theo quy trình | Có mạng lại và gửi lại dữ liệu nhiều lần | Đối chiếu được chứng từ tạm; chỉ có một kết quả nhận hiệu lực cho cùng phạm vi; mâu thuẫn được chuyển xử lý |
| AC-10 | Sau quyết định rút phân công có sự kiện khai báo nhận hàng đến muộn | Hệ thống tiếp nhận sự kiện | Không ghi đè chỉ theo thời điểm đến; kiểm tra ngữ nghĩa và bằng chứng; giữ lịch sử quyết định |
| AC-11 | Kiện đã có bàn giao nhận hợp lệ trước đó | Người dùng báo không tìm thấy lúc kiểm tra tiếp | Không tự ghi thành thiếu trước bàn giao; mở đúng chênh lệch sau nhận và liên kết bàn giao cũ |
| AC-12 | Có kiện ngoài danh sách | Nhân viên quét để bù số lượng thiếu | Không bù trừ; tách ngoại lệ và yêu cầu điều chuyển hợp lệ nếu muốn nhận |
| AC-13 | Thiếu tại điểm xuất, chưa thực hiện giao khách | Người dùng chọn lý do khách vắng để đóng việc | Không dùng lý do đó; không tạo POD hoặc tính thất bại cho khách từ ngoại lệ kho |
| AC-14 | COD chưa phát sinh thu cho kiện thiếu | Chốt bảng kê giao và bảng kê thu hộ | Không ghi khoản phải nộp của nhân viên từ tiền dự kiến; vẫn giữ nghĩa vụ COD hợp lệ của đơn |

Mỗi ca kiểm thử cần đối chiếu cả màn hình nhân viên, danh sách của điều phối, bảng kê bàn giao, hồ sơ thiếu và bảng kê COD. Kiểm thử chỉ nhìn trạng thái vận đơn có thể bỏ sót việc đã loại kiện khỏi tuyến nhưng vẫn tính tiền phải nộp cho nhân viên.

## 13. Câu hỏi BA phải chốt với vận hành

### Về nhận diện và nguồn kế hoạch

- Mã quét đại diện cho vận đơn hay từng kiện? Một bộ nhiều kiện được xác thực bằng cách nào?
- Danh sách được lập từ dữ liệu hàng đã đến hay gồm cả hàng dự kiến đến?
- Ai được đổi tuyến, thời điểm nào khóa bản danh sách và nhân viên biết có bản mới bằng cách nào?

### Về bàn giao và trách nhiệm

- Quét là kiểm tra hay đã chốt nhận? Có bàn giao từng kiện, từng nhóm hoặc từng chứng từ không?
- Có thể chốt phần hợp lệ khi một phần còn thiếu không? Chữ ký hiển thị phạm vi nào?
- Khi hồ sơ mâu thuẫn, ai quyết định người giữ theo bằng chứng và ai tiếp tục tìm hàng?
- Hàng hiện diện nhưng giữ lại được đặt ở đâu, ai xác nhận và ai ngăn xuất nhầm?

### Về dịch vụ và tiền

- Khách/dịch vụ nào bắt buộc đủ bộ, khách nào cho phép giao một phần và căn cứ được lưu ở đâu?
- COD được gắn với hàng, kiện hay vận đơn? Phí và ưu đãi được phân bổ thế nào?
- Ngoại lệ ảnh hưởng cam kết giao ra sao, ai được duyệt đổi cam kết và thông báo cho khách?
- Đơn vị tính “lần giao” là gì để không tính thiếu ở kho thành một lần giao thất bại?

### Về dự phòng và đóng hồ sơ

- Ngoại tuyến được phép đến bước nào? Chứng từ tạm có đủ phân định phạm vi nhận không?
- Bao lâu phải có quyết định cho tuyến đi hoặc giữ lại? Ai nhận cảnh báo quá hạn?
- “Tìm thấy”, “đã chuyển điều tra” và “đã đóng” khác nhau thế nào?
- Bằng chứng nào cho phép đóng thiếu kiện mà không cần sửa lại dữ liệu quá khứ?

## 14. Chỉ số theo dõi và dấu hiệu thiết kế sai

Nên quan sát theo điểm khai thác, ca và công đoạn, với định nghĩa mẫu số rõ ràng:

- **Tỷ lệ thiếu tại bàn giao:** số kiện được xác nhận thiếu trong kỳ trên số kiện dự kiến được kiểm bàn giao trong kỳ, có loại trừ bản phân công đã bị thay thế theo quy tắc đã thống nhất.
- **Thời gian ra quyết định:** từ lúc báo thiếu đến khi có phương án bàn giao/xuất tuyến được duyệt. Khác với thời gian tìm được kiện.
- **Thời gian giải quyết hồ sơ:** từ lúc mở đến khi đủ điều kiện đóng; theo dõi riêng hồ sơ chuyển điều tra chưa có kết quả cuối.
- **Số kiện bị giữ dây chuyền:** kiện có mặt nhưng phải giữ do thiếu thành phần của cùng bộ hàng.
- **Số sai lệch sau đồng bộ:** hồ sơ phải xem xét lại do dữ liệu ngoại tuyến, sai phiên bản hoặc sự kiện đến muộn.
- **Chênh lệch COD do phạm vi giao:** các trường hợp tiền trên bảng kê không khớp phần hàng được phép giao/đã giao, tách biệt với các nguyên nhân tiền khác.

Các dấu hiệu cần xem lại yêu cầu gồm: luôn chốt nhận đủ rồi mới cho báo thiếu; chỉ lưu tổng số mà không có mã kiện; chỉ có một trạng thái “đã xử lý”; nhân viên dùng lý do giao thất bại để bỏ kiện khỏi ứng dụng; COD được chia đều theo số kiện; hoặc tìm thấy tại kho nhưng hệ thống tự hiện nhân viên đã nhận từ trước.

## Bài thực hành

Các bài dưới đây là những tình huống giả định độc lập. Tiền của bài này không được cộng vào bài khác; mọi lượt quét nêu trong đề chỉ là kiểm hiện diện, trừ khi đề chỉ rõ đã có chứng từ chốt nhận.

1. **Đối chiếu mã kiện cơ bản.** Danh sách `DS-A` v1 gồm `A11`, `A12`, `A13`, `A14`. Nhật ký phiên kiểm lần lượt có `A11`, `A12`, `A12`, `X20`, `A14`; cả năm lượt quét đều đọc đúng mã. Bốn kiện dự kiến độc lập, không có hạn chế giao đủ bộ; `X20` chưa được điều chuyển vào danh sách. Hãy lập các tập `E`, `V`, `M`, `U`, nêu số kiện hợp lệ tối đa có thể chốt sau khi đủ xác nhận và cách xử lý `X20`.
2. **Tách hai chính sách giao.** `VD-82` có `B1`, `B2`, `B3`, giá trị lần lượt 200.000, 300.000, 500.000 đồng; tổng COD 1.000.000 đồng, phí đã trả trước. Chỉ `B1`, `B2` có mặt, chưa kiện nào được bàn giao hay thu tiền. Lập bảng kết quả riêng cho hai nhánh: (a) bắt buộc giao đủ bộ; (b) đã duyệt giao một phần trước bàn giao, chấp nhận giá trị từng kiện làm cơ sở COD. Mỗi nhánh phải nêu tập được nhận, tập giữ lại, tập thiếu, COD được phép thu hiện tại và nghĩa vụ COD còn lại trước khi thực thu.
3. **Chứng từ ngoại tuyến và sự kiện đến muộn.** `DS-U` v1 gồm `U1`, `U2`; kho là bên giữ theo bàn giao gần nhất trước phiên kiểm. Mất mạng từ 07:30; chính sách cho phép chốt nhận ngoại tuyến bằng bảng kê tạm hai bên ký theo từng mã. Bảng kê hợp lệ lúc 07:35 chỉ ghi `U1` đã trao cho nhân viên; `U2` mới có lượt quét kiểm lúc 07:34, chưa được trao. Trung tâm chưa biết chứng từ tạm nên lập v2 rút cả hai kiện lúc 07:36. Lúc 07:40 thiết bị gửi hai bản sao của cùng bảng kê nhận `U1`; lúc 07:41 mới gửi lượt quét kiểm `U2`. Hãy nêu số kết quả nhận có hiệu lực theo chứng từ, bên giữ của từng kiện và cách xử lý mâu thuẫn v2 mà không xóa lịch sử.
4. **Đối soát tiền sau giao một phần.** `VD-C` gồm `C1` trị giá 120.000, `C2` 180.000 và `C3` 200.000 đồng; phí trả trước, COD tổng 500.000 đồng. `C3` thiếu trước xuất tuyến; đã duyệt giao `C1`, `C2` với COD 300.000 đồng và phần `C3` còn 200.000 đồng. Sau giao, POD hợp lệ chỉ xác nhận `C1`, `C2`; chứng từ thu hợp lệ ghi khách thực trả 280.000 đồng, bảng kê nộp ghi đã nhận từ nhân viên 260.000 đồng. Không có chứng từ điều chỉnh thương mại hay giao dịch khác. Hãy tính hai chênh lệch riêng, tổng COD còn phải thu từ khách theo các chứng từ đã có và nêu ít nhất ba việc cần đối soát; không tự kết luận ai phải bồi thường.
5. **Thiết kế bộ nghiệm thu tổng hợp.** `DS-S` v1 gồm bốn kiện độc lập `S1`, `S2`, `S3`, `S4` và bộ `G1`, `G2` thuộc `VD-G` bắt buộc giao đủ. Có mặt bốn kiện độc lập và `G1`; `S2` bị quét hai lần nên nhật ký có sáu lượt. `VD-G` có COD 600.000 đồng, chưa được phép giao một phần; chưa có dữ liệu COD của bốn kiện độc lập. Điều phối duyệt v2 rút cả `G1`, `G2`, hai bên chốt phần hợp lệ và tuyến rời kho. Sau đó kho xác thực tìm thấy `G2`. Hãy lập bảng ba phạm vi ngay khi xuất tuyến (thực nhận, hiện diện giữ lại, thiếu) và bốn tiêu chí Cho trước–Khi–Thì cho: quét trùng, dùng v1 để chốt sau khi có v2, tìm thấy muộn và chọn lý do khách vắng để đóng ngoại lệ. Nêu số COD được phép thu của `VD-G`, người tiếp tục xử lý và bằng chứng cần có để kết thúc thiếu.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** `E = {A11, A12, A13, A14}`; `V = {A11, A12, X20, A14}`; `M = {A13}`; `U = {X20}`. Có năm lượt quét nhưng bốn mã hiện diện duy nhất, chỉ ba mã `A11`, `A12`, `A14` thuộc kế hoạch và đủ điều kiện để tiến tới chốt. Tập thực nhận chỉ được xác lập khi hoàn thành xác nhận bàn giao, không tự bằng tập đã quét. `X20` phải tách ngoại lệ ngoài danh sách, giữ theo quy định và kiểm tra phân công; không bù cho `A13`.
2. **Bài 2:** Kết quả trước thực thu như sau:

   | Nhánh | Được nhận để giao | Có mặt giữ lại | Thiếu | Được phép thu chuyến này | COD còn phải thu toàn vận đơn |
   |---|---|---|---|---:|---:|
   | (a) Đủ bộ | Không kiện nào | `B1`, `B2` | `B3` | 0 đồng | 1.000.000 đồng, chưa đủ điều kiện thu |
   | (b) Một phần đã duyệt | `B1`, `B2` sau chốt nhận | Không có trong hai kiện đã xét | `B3` | 500.000 đồng | 1.000.000 đồng, gồm 500.000 được phép thu và 500.000 phần còn lại |

   Chưa thu tiền nên không nhánh nào làm giảm nghĩa vụ tổng. Nhánh (b) dùng 200.000 + 300.000 đồng theo căn cứ đã duyệt, không chia đều tổng COD; hai nhánh là lựa chọn thay thế, không cộng kết quả.
3. **Bài 3:** Chỉ **một** kết quả nhận `U1` theo cùng chứng từ tạm hợp lệ; bản gửi lại không tạo lần nhận thứ hai. Theo dữ kiện đã xác thực, `U1` do nhân viên giữ từ bàn giao 07:35; `U2` chưa chuyển giữ hàng, vẫn thuộc bên giữ trước bàn giao là kho. Quét kiểm `U2` không thay thế chứng từ nhận. Liên kết bảng kê tạm và cả hai bản v1/v2 để điều phối đính chính phạm vi rút phân công bằng quyết định có dấu vết; không xóa v2, không sửa giờ sự kiện và không dùng v2 làm bằng chứng nhân viên đã trả lại `U1`. Nếu vận hành muốn chuyển `U1` về kho, cần bàn giao trả thực tế mới. Trong lúc đối soát, chặn điều chuyển xung đột trong phạm vi liên quan, không âm thầm chốt thêm kiện theo bản cũ.
4. **Bài 4:** Chênh lệch thu so với phạm vi đã duyệt là `300.000 − 280.000 = 20.000 đồng`. Chênh lệch giữa thực thu có chứng từ và thực nộp là `280.000 − 260.000 = 20.000 đồng`. Tổng COD còn phải thu từ khách theo dữ liệu hiện có là `500.000 − 280.000 = 220.000 đồng`, gồm 200.000 của `C3` chưa đến điều kiện thu và 20.000 lệch thu của phần đã giao. Nộp 260.000 đồng không phải số khách đã trả, vì vậy không dùng nó để tính khách còn nợ 240.000 đồng. Cần kiểm tra chứng từ và phạm vi POD, xác minh lý do thực thu thiếu 20.000 đồng, đối chiếu khoản thực nộp thiếu 20.000 đồng với thời điểm chốt và kênh nộp, rồi giao người xử lý từng khoản theo quy trình. Không tự thu lại của khách, sửa POD thành giao toàn bộ hay ghi nợ bồi thường cho nhân viên; phải xác minh nguyên nhân và căn cứ điều chỉnh trước.
5. **Bài 5:** Bảng ba phạm vi tại lúc xuất tuyến:

   | Phạm vi | Tập mã kiện | Số kiện |
   |---|---|---:|
   | Đã chốt thực nhận | `S1`, `S2`, `S3`, `S4` | 4 |
   | Hiện diện nhưng giữ kho | `G1` | 1 |
   | Thiếu trước bàn giao | `G2` | 1 |

   Tổng sáu dự kiến bằng bốn nhận + một giữ + một thiếu; sáu lượt quét trước đó chỉ chứng minh năm mã hiện diện. COD của `VD-G` được thu trên chuyến này là 0 đồng; nghĩa vụ 600.000 đồng chưa mất đi. Không tính được tổng COD cả tuyến vì thiếu dữ liệu bốn kiện độc lập.

   | Ca | Cho trước | Khi | Thì |
   |---|---|---|---|
   | Quét trùng | `S2` đã có trong phiên kiểm | Quét lại `S2` | Lưu dấu lượt quét nhưng không tăng mã duy nhất hoặc số thực nhận |
   | Bản cũ | v2 đã rút `G1`, `G2` | Yêu cầu chốt sáu kiện theo v1 | Không chốt theo bản cũ; hiển thị phạm vi thay đổi, yêu cầu đối chiếu bản hiệu lực |
   | Tìm thấy muộn | Tuyến đã chốt bốn kiện | Kho xác thực tìm thấy `G2` | Ghi người giữ/vị trí và liên kết hồ sơ thiếu; giữ nguyên bốn thực nhận, lập kế hoạch giao bộ mới |
   | Lý do sai | `G2` thiếu trước bàn giao, chưa đi giao khách | Chọn khách vắng để đóng việc | Không ghi thất bại giao khách, không tạo POD; giữ đúng ngoại lệ bàn giao |

   Kho chịu việc xác minh và xác nhận vị trí giữ; điều phối theo dõi quyết định giao tiếp và hạn xử lý. Hồ sơ thiếu chỉ kết thúc khi có bằng chứng nhận diện đúng `G2`, xác nhận vị trí/người giữ và kết quả được duyệt theo quy định; kế hoạch giao đủ bộ còn phải theo dõi riêng, không coi tìm thấy là đã giao khách.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã vận đơn được quét ba lần chưa đủ chứng minh đã nhận ba kiện con?
2. Chữ ký “nhận hàng” cần gắn với phạm vi nào để không chuyển nhầm trách nhiệm khi danh sách đang thiếu?
3. Một kiện không còn trong phân công có đồng nghĩa vận đơn bị hủy hoặc COD gốc được xóa không? Vì sao?
4. Khi nào bằng chứng bàn giao nội bộ có thể thay thế POD cho người nhận?
5. Vì sao cần lưu cả thời điểm sự kiện và thời điểm hệ thống nhận, thay vì chỉ giữ thời điểm mới nhất?
6. Thời gian ra quyết định xuất tuyến khác thời gian giải quyết hồ sơ thiếu ở điểm nào, và vì sao cần theo dõi cả hai?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Mã vận đơn có thể đại diện cho cả bộ hàng, còn ba lượt quét có thể là quét lặp cùng một kiện. Phải nhận diện và đối chiếu đủ từng kiện con bằng mã riêng hoặc cơ chế phân biệt được duyệt thì mới có căn cứ kết luận đủ bộ.
2. **Câu 2:** Gắn với tập mã thực nhận tường minh, mã bảng kê và phiên bản có hiệu lực cùng người giao/nhận. Phải loại kiện thiếu và kiện có mặt nhưng giữ lại khỏi phạm vi chữ ký nhận, vì danh sách dự kiến không chứng minh đã trao hàng.
3. **Câu 3:** Không. Rút phân công chỉ đổi phạm vi công việc chuyến đó; vận đơn và nghĩa vụ thương mại còn tồn tại nếu không có quyết định hủy/điều chỉnh riêng có căn cứ. Xóa COD khi rút tuyến sẽ làm mất nghĩa vụ thu hợp lệ của phần giao sau.
4. **Câu 4:** Không thể dùng chứng từ bàn giao kho–nhân viên để thay POD cho khách. Bằng chứng bàn giao nội bộ xác nhận việc kho giao cho nhân viên; POD xác nhận kết quả giao cho người nhận đúng phạm vi. Hai sự kiện có chủ thể và mục đích khác nhau, nên cùng có ảnh/chữ ký không làm chúng thay thế được cho nhau và thiếu tại kho không thể tự tạo POD.
5. **Câu 5:** Hai thời điểm cho phép nhận ra sự kiện cũ được gửi lên muộn do mất mạng. Chúng hỗ trợ đối soát nhưng không tự quyết định ai giữ hàng; vẫn phải đọc ngữ nghĩa sự kiện và chứng từ để tránh đảo ngược bàn giao hợp lệ.
6. **Câu 6:** Thời gian ra quyết định kết thúc khi phương án cho đi/giữ lại được duyệt; thời gian giải quyết kéo dài đến khi hồ sơ đủ điều kiện đóng. Theo dõi riêng giúp tuyến không chờ vô hạn nhưng việc tìm hàng cũng không bị bỏ quên sau xuất tuyến; chuyển điều tra chưa có kết quả cuối vẫn phải được theo dõi.

</details>

## Checklist nghiệm thu

- [ ] Danh sách dự kiến, phiên bản hiệu lực và bảng kê thực nhận truy được đến từng mã kiện, không chỉ có số tổng.
- [ ] Kiểm thử quét trùng giữ nguyên số kiện duy nhất, số thực nhận và tiền; vẫn truy được các lượt quét gốc.
- [ ] Mã ngoài danh sách được tách ngoại lệ, không bù số lượng hoặc tự điều chuyển sang tuyến đang kiểm.
- [ ] Thiếu thành phần bộ bắt buộc giao đủ làm giữ đúng phần bộ hiện diện; phần độc lập vẫn được xét riêng.
- [ ] Phê duyệt giao một phần chỉ rõ phạm vi hàng, COD phần hiện tại/phần còn lại và cách ghi POD, không chia tiền theo số kiện.
- [ ] Chữ ký chỉ bao phủ tập đã thực nhận; kiện thiếu và kiện giữ kho có trạng thái, người xử lý/người giữ đúng căn cứ.
- [ ] Dùng bản danh sách cũ sau điều chỉnh không chốt âm thầm; thay đổi được hiển thị và có đối chiếu phạm vi hiệu lực.
- [ ] Nhận ngoại tuyến và gửi lại chứng từ tạo một kết quả hiệu lực cho cùng phạm vi; xung đột với trung tâm có người xử lý, giữ được lịch sử.
- [ ] Sự kiện đến muộn được kiểm tra theo loại hoạt động và bằng chứng; tìm thấy tại kho không tăng thực nhận chuyến đã chốt.
- [ ] Thiếu tại kho không sinh POD, không gán khách vắng và không tăng số lần giao thất bại cho khách.
- [ ] Bảng kê COD tách được phép thu, thực thu, thực nộp và chênh lệch; không gán tiền phải nộp từ kiện chưa được giao/thu.
- [ ] Hồ sơ thiếu có người nhận xử lý, hạn xem xét, căn cứ kết thúc và liên kết điều tra nếu cần; tuyến xuất phát không tự đóng thiếu.

## 15. Kết luận

Một quy trình xử lý kiện thiếu tốt không chỉ tìm lại hàng. Nó giữ được ranh giới giữa **dự kiến giao việc**, **hiện diện đã kiểm**, **bàn giao thực nhận**, **giao cho khách** và **tiền thực sự phải thu/nộp**.

Khi phân tích, hãy bám vào từng mã kiện, từng phiên bản danh sách và từng lần chuyển trách nhiệm có bằng chứng. Cho phần công việc hợp lệ tiếp tục khi được phép, nhưng không dùng việc xuất tuyến để đóng giả ngoại lệ, làm sai số lần giao hoặc chuyển COD dự kiến thành trách nhiệm tài chính của nhân viên.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ nhận diện đơn vị logistics và thiết kế dữ liệu truy vết. Tra cứu theo đúng tên tài liệu trên cổng chính thức; chúng không quy định thay chính sách đủ bộ, quyền duyệt hoặc phân bổ COD của doanh nghiệp trong các ví dụ.

1. [GS1 — GS1 Logistic Label Guideline](https://www.gs1.org/): Tra cứu nhãn logistics, SSCC và quan hệ giữa đơn vị logistics với mã nhận diện để tránh lấy lượt quét vận đơn thay cho kiểm từng kiện. Một kiện của doanh nghiệp không mặc nhiên đã có SSCC; phải đối chiếu mô hình nhãn đang dùng.
2. [GS1 — Global Traceability Standard](https://www.gs1.org/): Tra cứu các sự kiện theo dõi trọng yếu và dữ liệu cần lưu qua các lần nhận, chuyển giao, xuất hàng; dùng để rà khả năng truy ngược chênh lệch đến chứng cứ và chủ thể liên quan.
3. [GS1 — EPCIS Standard và Core Business Vocabulary](https://ref.gs1.org/): Tra cứu ngữ nghĩa sự kiện, đối tượng, thời gian, địa điểm và bước nghiệp vụ; dùng để phân biệt quét kiểm với bàn giao, sự kiện xảy ra với dữ liệu nhận muộn và hiệu chỉnh có dấu vết.
