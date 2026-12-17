# Đối chiếu lời khai giữa người gửi, người nhận, nhân viên và đối tác

> **Trọng tâm bài học:** Tách lời khai của các bên thành mệnh đề gắn với đúng kiện, vận đơn, lần giao và khoản COD để đối chiếu với nhật ký quét, POD và bảng kê. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi bằng chứng thực sự chứng minh; sửa trạng thái hàng, xử lý tiền và đóng nhánh khiếu nại là các quyết định riêng, phải có căn cứ và đúng thẩm quyền.

## Mục tiêu học tập

- Phân loại phát biểu theo đơn hàng, kiện hàng, vận đơn, lần giao và giao dịch COD để phát hiện mâu thuẫn thực sự.
- Lập ma trận đối chiếu ghi rõ nguồn lời khai, bằng chứng, giới hạn kết luận và việc cần xác minh tiếp.
- Kiểm chứng dòng thời gian khi có quét trùng, bản tin sai thứ tự hoặc POD đồng bộ sau mất kết nối mà không tạo giao hàng hay thu tiền lặp.
- Tính riêng chênh lệch thu–nộp, khoản tiền còn tranh chấp và nghĩa vụ của kiện chưa giao.
- Viết quy tắc chuyển trạng thái, tiêu chí nghiệm thu và kết luận bàn giao ca có người phụ trách, điều kiện đóng từng nhánh và giới hạn chia sẻ chứng từ.

Một người gửi khẳng định đã bàn giao hai kiện. Người nhận nói chỉ nhận một kiện nhưng đã trả đủ tiền thu hộ. Nhân viên giao hàng báo “đã giao đủ”, còn đối tác trả trạng thái vận đơn là “thành công”. Bốn phát biểu này có thể cùng xuất hiện trong một hồ sơ nhưng không nói về cùng một đối tượng, cùng một thời điểm hoặc cùng một loại bằng chứng.

Trong nghiệp vụ logistics, đối chiếu lời khai không phải là chọn bên có vẻ đáng tin nhất. Công việc là tách từng phát biểu thành điều có thể kiểm chứng, gắn với đúng đơn hàng, kiện hàng, vận đơn, lần giao và giao dịch tiền, rồi xác định phần đã đủ căn cứ, phần bị bác bỏ và phần còn phải xác minh. Kết quả phải dùng được để quyết định vận hành: tìm kiện ở đâu, có giao tiếp hay không, sửa trạng thái nào, đối soát bao nhiêu tiền và ai chịu trách nhiệm xử lý bước tiếp theo.

Bài học chỉ xét hàng thông thường, không nguy hiểm và các yêu cầu tra soát, khiếu nại chính đáng. Tất cả mã, số tiền, mốc thời gian và chính sách trong ví dụ là giả định phục vụ học tập, không phải quy định bồi thường hay thời hạn pháp lý của một doanh nghiệp cụ thể.

## 1. Phân biệt đối tượng trước khi đối chiếu con người

Câu “đã giao” không đủ để kết luận nếu chưa biết giao cái gì và trong lần nào.

| Đối tượng | Ý nghĩa trong hồ sơ tra soát | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Thỏa thuận mua bán, dòng hàng, số lượng và giá trị khách đặt | Một đơn đã hoàn tất không có nghĩa mọi kiện đều có bằng chứng giao hợp lệ |
| Kiện hàng | Đơn vị vật lý có mã nhận diện riêng, được quét và bàn giao | Đã giao một kiện không có nghĩa đã giao các kiện còn lại |
| Vận đơn | Hồ sơ vận chuyển liên kết một hoặc nhiều kiện theo mô hình của dịch vụ | Một mã vận đơn không mặc nhiên tương đương một kiện |
| Lần giao | Một lần thực hiện giao tới người nhận, có kết quả và bằng chứng riêng | Lần giao thất bại trước đó không phủ định một lần giao thành công sau đó |
| Giao dịch COD | Nghĩa vụ thu, sự kiện thu, điều chỉnh và việc nộp/chuyển tiền thu hộ | Tiền phải thu không đồng nghĩa tiền đã thu; tiền đã thu không đồng nghĩa đã nộp |
| Hồ sơ khiếu nại | Tập vấn đề cần giải quyết, có thể chứa nhiều nhánh xử lý | Đóng một nhánh không có nghĩa toàn bộ hồ sơ đã được giải quyết |

Trước khi đọc sâu lời khai, cần lập quan hệ mã. Chẳng hạn: đơn `DH-731` có hai kiện `K-731-1`, `K-731-2`, cùng thuộc vận đơn `VD-731`; lần giao đầu là `LG-731-01`. Việc một vận đơn bao phủ hai kiện là chính sách giả định trong bài. Hệ thống khác có thể cấp một vận đơn cho mỗi kiện, vì vậy không áp dụng máy móc quan hệ này.

Sau khi tách kiện, người gửi có thể nhớ mã đơn; đối tác chỉ lưu mã vận đơn; người giao dùng mã tuyến; người nhận chỉ có ảnh nhãn kiện. Bảng ánh xạ phải giải quyết được các tên gọi đó trước khi ghép lời khai. Nếu nhãn thay trong lúc đóng lại kiện, phải có quan hệ mã cũ–mới và biên bản liên quan, không tự coi đó là hai kiện độc lập.

### Tách phát biểu thành các mệnh đề nhỏ

Ví dụ “Tôi giao đủ hàng, khách đã trả đủ tiền” cần được tách thành:

- Người giao có mang cả hai kiện lên tuyến không?
- Kiện nào đã được chuyển cho ai, trong lần giao nào?
- Bằng chứng giao hàng ghi nhận những mã kiện nào?
- Người nhận phải trả bao nhiêu trong lần giao đó?
- Thực tế ai thu, thu bao nhiêu, theo phương thức nào?
- Khoản tiền đã thu đã được nộp/chuyển cho bên nào?

Những câu hỏi này độc lập tương đối. Có thể xác nhận giao một kiện nhưng chưa xác nhận số tiền người nhận tố đã trả thêm. Không buộc hồ sơ phải có một kết luận chung kiểu “người nhận đúng” hoặc “nhân viên đúng”.

## 2. Lời khai là nguồn thông tin, không phải trạng thái nghiệp vụ

Lời khai có giá trị vì chứa ngữ cảnh mà máy quét không ghi nhận: người nhận thay, tình trạng bao bì, lý do không nhận tiếp, sự cố thiết bị hoặc thao tác nhầm. Tuy nhiên, hệ thống không được chuyển trạng thái kiện hoặc hoàn tiền chỉ vì xuất hiện một lời khai mới.

Mỗi phát biểu nên được lưu thành một bản ghi có thể truy nguyên:

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Nguồn | Vai trò người khai, định danh đã xác minh, kênh tiếp nhận và người ghi nhận |
| Phạm vi | Mã đơn, vận đơn, kiện, lần giao, số tiền hoặc chứng từ mà phát biểu nói đến |
| Nội dung | Lời khai gốc và bản tóm tắt đã chuẩn hóa; không thay lời gốc bằng diễn giải của người xử lý |
| Thời gian | Khi sự việc được cho là xảy ra và khi lời khai được tiếp nhận |
| Cơ sở biết | Người khai trực tiếp chứng kiến, trực tiếp thao tác hay nghe người khác kể lại |
| Tài liệu đi kèm | Ảnh nhãn, biên nhận, ảnh giao hàng, bảng kê, mã sự kiện quét hoặc trao đổi liên quan |
| Lịch sử | Phiên bản bổ sung, nội dung thay đổi, người bổ sung và lý do |

Người nhận sửa câu “đã trả một triệu” thành “đã trả sáu trăm nghìn” sau khi kiểm tra biên nhận là một diễn biến cần ghi nhận, không phải lý do để xóa lời khai ban đầu. Ngược lại, bản ghi tổng hợp của tổng đài không nên bị xem là lời xác nhận trực tiếp nếu nhân viên chỉ nghe người gửi thuật lại lời người nhận.

### Hỏi để làm rõ, không dẫn dắt

| Cách hỏi dễ làm lệch kết quả | Cách hỏi bám nghiệp vụ |
|---|---|
| “Anh đã giao đủ hai kiện rồi đúng không?” | “Trong lần `LG-731-01`, anh bàn giao những mã kiện nào? Bằng chứng nào gắn với từng kiện?” |
| “Khách nhầm số tiền phải không?” | “Khoản khách nói đã trả là bao nhiêu, cho ai, vào lần nào, bằng cách nào? Có biên nhận hoặc giao dịch liên quan không?” |
| “Đối tác đã báo thành công, vì sao khách còn khiếu nại?” | “Trạng thái đối tác áp dụng cho vận đơn hay từng kiện? Điều kiện để họ phát sinh trạng thái này là gì?” |
| “Kho làm mất kiện còn lại?” | “Lần bàn giao cuối cùng có căn cứ của kiện còn lại ở đâu? Đã kiểm đếm vị trí giữ hàng và các ngoại lệ chưa?” |

Không yêu cầu các bên trao đổi trực tiếp thông tin cá nhân của nhau nếu không cần thiết. Người xử lý chỉ lấy phần chứng từ liên quan đến mã kiện và khoản tiền đang tra soát; các giao dịch khác trên sao kê có thể được che đi.

## 3. Đọc bằng chứng theo điều nó thực sự chứng minh

Không có nguyên tắc tuyệt đối rằng dữ liệu máy luôn đúng hơn con người, hoặc chữ ký luôn mạnh hơn mọi nguồn khác. Cần xem bằng chứng có liên quan, có xác định đúng đối tượng và có được tạo trong điều kiện đáng tin cậy hay không.

### 3.1. Nhật ký quét mã

Một sự kiện quét hữu ích cần có mã sự kiện, mã kiện, loại thao tác, địa điểm nghiệp vụ, người/thiết bị ghi nhận, thời gian xảy ra và thời gian máy chủ tiếp nhận. Cần biết sự kiện đến từ quét thật, nhập tay, đồng bộ ngoại tuyến hay chuyển đổi từ hệ thống đối tác.

- Quét nhập kho chứng minh đã ghi nhận mã tại một công đoạn, không tự chứng minh hàng bên trong đầy đủ.
- Quét lên tuyến cho biết một thao tác xuất tuyến đã được ghi nhận. Bảng kê bàn giao thực tế và ngoại lệ có thể cho thấy một kiện đã bị giữ lại sau khi lập danh sách dự kiến.
- Quét giao thành công phải được kiểm tra điều kiện của dịch vụ: đúng kiện, đúng lần giao, người nhận phù hợp và bằng chứng bắt buộc. Một thao tác chọn “giao tất cả” có thể sinh nhiều bản ghi nhưng không tự tạo ra bằng chứng vật lý cho mọi kiện.
- Vị trí và thời gian giúp đánh giá tính nhất quán. Chúng không thay thế việc xác định người nhận, số kiện và kết quả giao.

Nếu đồng hồ thiết bị lệch, không âm thầm sửa dấu thời gian gốc để làm dòng sự kiện đẹp hơn. Lưu thời gian gốc, căn cứ xác định độ lệch và thời gian quy đổi dùng trong điều tra. Nếu chưa xác định được thứ tự, phải ghi rõ khoảng chưa chắc chắn.

### 3.2. Bằng chứng giao hàng

Bằng chứng giao hàng, thường gọi là POD, có thể gồm xác nhận điện tử, chữ ký, ảnh, biên nhận và thông tin người nhận thực tế theo chính sách dịch vụ. Giá trị của nó phụ thuộc vào phạm vi được xác nhận:

- POD ghi rõ `K-731-1` và số tiền 600.000 đồng chỉ trực tiếp hỗ trợ việc giao kiện đó và khoản tiền được ghi trên chứng từ.
- Ảnh một hộp không chứng minh đã giao hai kiện, dù tổng đơn có hai kiện.
- Ảnh kiện trước cửa không tự chứng minh người nhận đã tiếp nhận hợp lệ nếu dịch vụ không cho phép hình thức giao đó.
- Chữ ký không đọc được hoặc tên người nhận khác phải được làm rõ theo quy tắc nhận thay; không mặc định là giả mạo hoặc mặc định hợp lệ.
- POD được nộp bổ sung cần giữ cả thời điểm tạo và thời điểm tải lên. Tải muộn không đồng nghĩa tạo muộn, nhưng phải kiểm tra tính liên kết với đúng lần giao.

Bằng chứng giao một kiện cũng chưa chứng minh không thiếu hàng bên trong kiện. Nếu phát sinh nhánh thiếu hàng bên trong, phải kiểm tra niêm phong, dữ liệu đóng gói, cân đo và biên bản mở kiện thích hợp. Không dùng kết luận “đã giao đủ số kiện” để đóng nhánh đó.

### 3.3. Bảng kê bàn giao và bảng kê COD

Với bảng kê hàng, phân biệt danh sách dự kiến với danh sách đã kiểm đếm và ký nhận thực tế. Dòng ghi tên kiện trên kế hoạch tuyến không bằng xác nhận nhân viên đã nhận kiện đó. Nếu có phần ngoại lệ, phải đọc cùng bản kê, không tách ra để kết luận giao thiếu.

Với COD, phải đọc đúng tên cột và thời điểm chốt số:

| Chỉ tiêu | Câu hỏi phải trả lời |
|---|---|
| COD toàn vận đơn | Tổng nghĩa vụ theo hồ sơ vận chuyển là bao nhiêu? |
| COD được phép thu trong lần giao | Giao một phần có được phép không, và lần này được thu bao nhiêu? |
| COD ghi nhận đã thu | Ai khai/ghi nhận đã thu, theo biên nhận hoặc giao dịch nào? |
| COD đã nộp | Người thu đã nộp cho đơn vị quản lý bao nhiêu, vào kỳ nào? |
| COD đã chuyển cho người gửi | Bên vận chuyển đã chuyển trả bao nhiêu, sau những điều chỉnh nào? |

Một bảng kê đối tác ghi “COD phải thu: 1.000.000” không xác nhận người nhận đã trả 1.000.000. Một chứng từ nộp 600.000 không chứng minh chắc chắn người thu chỉ nhận đúng 600.000; nó chỉ xác nhận khoản nộp, còn lời tố trả thêm phải được kiểm chứng riêng.

## 4. Quy trình đối chiếu từ tiếp nhận đến quyết định vận hành

```mermaid
flowchart TD
    A["Tiếp nhận lời khai độc lập"] --> B["Ánh xạ mã và tách vấn đề hàng, tiền"]
    B --> C["Giữ bản gốc quét mã, POD và bảng kê"]
    C --> D["Đối chiếu phạm vi, thời gian và nguồn sự kiện"]
    D --> E{"Đủ căn cứ cho từng mệnh đề?"}
    E -->|Chưa đủ| F["Ghi giới hạn và giao việc xác minh"]
    F --> C
    E -->|Đủ| G["Lập kết luận và đề xuất hành động riêng từng trục"]
    G --> H["Phê duyệt điều chỉnh theo thẩm quyền"]
    H --> I["Thực hiện, phản hồi và kiểm tra kết quả"]
    I --> J{"Đạt điều kiện đóng nhánh?"}
    J -->|Chưa đạt| F
    J -->|Đạt| K["Đóng nhánh đủ điều kiện, giữ nhánh khác mở"]
```

Nhánh thiếu chứng cứ quay lại xác minh, không quay lại hỏi dẫn dắt để lấy lời khai khớp kết luận dự kiến. Một nhánh đủ căn cứ vẫn có thể đi tiếp trong khi nhánh khác đang mở, miễn các hành động không xung đột, chẳng hạn không thu tiếp khi số được phép thu chưa được quyết định.

### Bước 1: Khoanh đúng phạm vi tranh chấp

Tách hồ sơ thành các vấn đề có kết quả mong đợi riêng, ví dụ:

1. Người nhận thiếu một kiện so với đơn.
2. Trạng thái toàn vận đơn đang báo thành công không phù hợp số kiện đã giao.
3. Người nhận cho rằng đã trả COD nhiều hơn khoản có biên nhận.

Gắn người phụ trách và nguồn cần xác minh cho từng vấn đề. Không mở yêu cầu tìm hàng trên toàn mạng lưới nếu đã xác định kiện nằm tại một kho và chỉ còn chờ xác nhận kiểm đếm tại đó.

### Bước 2: Bảo toàn chứng cứ và xác lập bản chụp nghiệp vụ

Ghi nhận trạng thái hiện tại của từng kiện, phiên bản bảng kê, bản gốc POD và các sự kiện đã nhận ở thời điểm tiếp nhận. Tiếp tục nhận sự kiện vận hành mới, nhưng không để trạng thái đang hiển thị che mất lịch sử cần điều tra.

Phân biệt hai việc:

- Đánh dấu trạng thái “đang tra soát” hoặc cảnh báo chất lượng dữ liệu.
- Dừng một hành động thực tế như thu COD, giao tiếp hoặc hoàn hàng.

Mở khiếu nại không tự động cho phép dừng mọi vận hành. Chỉ đặt chặn cụ thể khi chính sách và người có thẩm quyền cho phép, nêu rõ phạm vi kiện, lý do, người phê duyệt và điều kiện gỡ chặn. Với khoản tiền đang bị tố thu dư, cần có quyết định rõ về số được phép thu tiếp để tránh thu lặp.

### Bước 3: Thu thập lời khai độc lập và lập dòng thời gian

Thu bản tường trình theo cùng bộ câu hỏi cốt lõi, nhưng không gửi lời khai của một bên cho bên khác để yêu cầu “xác nhận theo”. Người xử lý so sánh sau khi đã có dữ liệu nguồn.

Dòng thời gian cần tách ít nhất:

- Thời điểm sự việc xảy ra theo nguồn.
- Thời điểm nguồn được hệ thống tiếp nhận.
- Đối tượng và lần giao liên quan.
- Tài liệu đỡ cho sự kiện, cùng vấn đề còn chưa xác thực.

Chỉ sắp xếp theo giờ hệ thống nhận có thể biến một sự kiện quét lên tuyến đến muộn thành bước xảy ra sau giao hàng. Chỉ sắp xếp theo giờ thiết bị cũng sai nếu thiết bị lệch đồng hồ.

### Bước 4: Lập ma trận mâu thuẫn

Mỗi dòng là một mệnh đề có thể kiểm tra, không phải một người cần xếp hạng uy tín.

| Mệnh đề cần kiểm chứng | Nguồn phát biểu | Bằng chứng liên quan | Nhận định tạm thời | Việc cần làm |
|---|---|---|---|---|
| Người gửi đã bàn giao hai kiện | Người gửi | Bảng kê nhận hàng có hai mã kiện và xác nhận bên nhận | Có căn cứ nếu bảng kê thực nhận hợp lệ | Kiểm tra sự kiện tiếp nhận và ngoại lệ cùng lượt |
| Người nhận đã nhận đủ hai kiện | Nhân viên, đối tác | POD từng kiện, bảng kê tuyến, kiểm đếm tồn | Chưa đủ chỉ vì vận đơn báo thành công | Xác định từng kiện đã tới đâu |
| Người nhận đã trả đủ COD toàn vận đơn | Người nhận | Biên nhận, giao dịch, lời khai người thu | Chưa kết luận nếu các nguồn lệch nhau | Đối chiếu theo lần giao và phương thức trả |

Bằng chứng từ nhiều nơi chưa chắc độc lập. Trạng thái trên ứng dụng người gửi và trạng thái trong bảng kê đối tác có thể cùng lấy từ một sự kiện gốc. Đếm chúng thành hai xác nhận độc lập sẽ làm tăng giả tạo mức độ chắc chắn.

### Bước 5: Kết luận từng mệnh đề, rồi mới chọn hành động

Dùng các mức diễn đạt cụ thể:

- **Đã xác nhận:** chứng cứ đủ và phù hợp điều kiện nghiệp vụ đã quy định.
- **Không được bằng chứng hiện có hỗ trợ:** phát biểu chưa có căn cứ; chưa đồng nghĩa người khai cố ý sai.
- **Bị bằng chứng xác thực phủ định:** phải chỉ rõ bằng chứng và phạm vi phủ định.
- **Chưa đủ căn cứ:** giữ vấn đề mở, nêu tài liệu còn thiếu và bước tiếp theo.

Nếu chưa kết luận được người nào chịu trách nhiệm tài chính, vẫn có thể sửa một trạng thái tổng hợp sai, xác định vị trí kiện hoặc thống nhất đầu mối cung cấp chứng cứ. Không trì hoãn mọi việc chỉ vì còn một phần đang tranh chấp.

### Bước 6: Phê duyệt điều chỉnh, phản hồi và đóng đúng nhánh

Người xử lý đề xuất điều chỉnh; người có quyền theo chính sách phê duyệt các thay đổi nhạy cảm như sửa kết quả giao đã xác nhận hoặc điều chỉnh COD. Lưu trạng thái trước, trạng thái sau, lý do, chứng cứ tham chiếu, người đề xuất và người duyệt.

Phản hồi nên nêu điều đã xác minh, điều chưa xác minh, hành động sẽ thực hiện và thời điểm cập nhật tiếp theo. Không tiết lộ tài liệu nội bộ hoặc dữ liệu của người khác vượt nhu cầu giải quyết. Khi chuyển đối tác xử lý, phải có mã tham chiếu, nội dung cần trả lời và đầu mối theo dõi; gửi yêu cầu không đồng nghĩa hồ sơ đã được giải quyết.

## 5. Sản phẩm mẫu: một kiện đã giao, một kiện còn ở kho

### 5.1. Dữ kiện và chính sách giả định

Đơn `DH-731`, vận đơn `VD-731`, có hàng gia dụng thông thường:

| Kiện | Giá trị phải thu hộ khi giao kiện | Quan hệ |
|---|---:|---|
| `K-731-1` | 600.000 đồng | Thuộc `VD-731` |
| `K-731-2` | 400.000 đồng | Thuộc `VD-731` |
| Tổng | 1.000.000 đồng | Phí vận chuyển đã thanh toán riêng, không thuộc COD |

Người gửi đã cho phép giao một phần; tiền thu từng kiện đã được xác định trước như bảng trên. Không thu toàn bộ COD của vận đơn khi mới giao một kiện. Các mốc dưới đây cùng ngày, múi giờ UTC+7; đã kiểm tra không có sai lệch đồng hồ ảnh hưởng thứ tự đang xét.

| Thời điểm xảy ra | Thời điểm hệ thống nhận | Dữ kiện nguồn |
|---|---|---|
| 11:20 | 11:21 | Bảng kê thực nhận `BN-31` xác nhận kho nhận hai mã kiện từ người gửi |
| 14:05 | 14:06 | Bảng kê xuất tuyến `XT-31` dự kiến hai kiện, nhưng phần thực giao nhận có chữ ký chỉ xác nhận `K-731-1`; có ghi chú giữ `K-731-2` tại kho |
| 14:08 | 14:08 | Quét `K-731-2` vào vị trí giữ chờ xử lý tại kho |
| 14:50 | 17:06 | Thiết bị nhân viên ghi quét `K-731-1` đang đi giao; bản ghi nằm chờ đồng bộ do mất kết nối |
| 15:12 | 17:05 | Lần `LG-731-01`: POD ghi `K-731-1`, người nhận xác nhận một kiện và khoản thu tiền mặt 600.000 đồng; hồ sơ gốc được lưu ngoại tuyến |
| 15:13 | 15:14 | Đối tác gửi trạng thái “giao thành công” cấp `VD-731`, không kèm danh sách kiện hoặc POD cho `K-731-2` |
| 16:10 | 16:12 | Nhân viên kho kiểm đếm lại, xác nhận `K-731-2` còn tại vị trí giữ, có bản ghi kiểm đếm liên kết mã kiện |
| 17:05 | 17:07 | Đối tác gửi lại đúng sự kiện POD của `K-731-1` với cùng mã sự kiện nguồn |
| 18:00 | 18:01 | Bảng kê nộp COD xác nhận nhân viên nộp 600.000 đồng cho lần giao `LG-731-01` |

Lời khai tiếp nhận:

- Người gửi: “Tôi giao đủ hai kiện cho đơn vị vận chuyển; hệ thống báo thành công nên tưởng khách đã nhận đủ.”
- Người nhận: “Tôi chỉ nhận một kiện nhưng nhớ đã trả 1.000.000 đồng tiền mặt.” Chưa cung cấp được chứng từ cho khoản này ngoài POD hiện có.
- Nhân viên giao: “Tôi đã giao đủ theo tuyến của tôi và thu 600.000 đồng.” Khi hỏi cụ thể, nhân viên xác nhận chỉ được bàn giao `K-731-1`.
- Đối tác: “Vận đơn thành công, COD là 1.000.000 đồng.” Tài liệu đối tác gửi có cột mang tên **COD phải thu theo vận đơn**, không phải tiền thực thu.

### 5.2. Đối chiếu từng điểm, không gộp thành tranh cãi đúng–sai

| Vấn đề | Kết quả đối chiếu | Giới hạn của kết luận |
|---|---|---|
| Người gửi bàn giao thiếu kiện? | Bảng kê thực nhận hai mã kiện hỗ trợ việc đã nhận đủ hai kiện vào mạng lưới | Chưa đánh giá nội dung bên trong mỗi kiện |
| Người nhận đã nhận đủ hai kiện? | Không. POD chỉ cho `K-731-1`; kiểm đếm xác nhận `K-731-2` còn tại kho | Cần giữ liên kết kiểm đếm đúng mã, đúng thời điểm; không chỉ dùng lời nói của kho |
| Nhân viên “giao đủ” nghĩa là gì? | Đã giao hết số kiện thực nhận trên tuyến, không phải giao đủ số kiện toàn vận đơn | Phát biểu ban đầu thiếu phạm vi; bổ sung lời khai, không đổi thành xác nhận hai kiện |
| Đối tác báo “thành công” có đủ căn cứ? | Không đủ cho toàn vận đơn; thiếu điều kiện xác nhận `K-731-2` | Phải kiểm tra ánh xạ trạng thái và dữ liệu nguồn của đối tác |
| Đã phát sinh hai lần giao thành công cho `K-731-1`? | Không. Hai lần tiếp nhận tham chiếu cùng một mã sự kiện gốc | Giữ lịch sử nhận lặp nhưng chỉ tạo một hiệu lực nghiệp vụ |
| Số COD được phép thu ở `LG-731-01`? | 600.000 đồng theo phân bổ và quyền giao một phần | 1.000.000 đồng là tổng COD, không phải số được phép thu trong lần này |
| Người nhận thực trả bao nhiêu? | Có POD và bản ghi thu 600.000 đồng; đã nộp 600.000 đồng | Lời khai trả thêm 400.000 đồng chưa được xác minh, không được khẳng định đã bác bỏ |

Phần đủ căn cứ để hành động ngay: ghi nhận `K-731-1` đã giao, `K-731-2` chưa giao và đang giữ tại kho; vận đơn ở mức giao một phần theo chính sách ví dụ. Yêu cầu điều chỉnh trạng thái cấp vận đơn phải dẫn đến chứng cứ từng kiện, không xóa bản tin gốc mà đối tác đã gửi.

Phần còn mở: cáo buộc thu thêm 400.000 đồng. Cần xác minh khoản tiền mặt bằng biên nhận bổ sung nếu có, dữ liệu thu trên thiết bị, lời giải trình của người thu và tài liệu phù hợp khác. Việc không có chứng từ ngay không tự động làm mất quyền yêu cầu tra soát của người nhận; cũng không đủ để tự động kết luận nhân viên giữ tiền.

### 5.3. Đối soát tiền mà không nhập nhằng các tầng

Tại thời điểm có dữ liệu trên:

- Tổng COD theo vận đơn: 1.000.000 đồng.
- COD được phép thu cho kiện đã giao: 600.000 đồng.
- COD ghi nhận đã thu có chứng từ hiện tại: 600.000 đồng.
- COD nhân viên đã nộp: 600.000 đồng.
- Chênh lệch giữa khoản ghi nhận đã thu và khoản đã nộp: 0 đồng.
- Chênh lệch giữa lời khai người nhận và khoản thu có chứng từ: 400.000 đồng, còn tranh chấp.
- COD dự kiến của kiện chưa giao: 400.000 đồng, chưa phải khoản thiếu nộp.

Không cộng hai dòng 400.000 đồng cuối thành 800.000 đồng tổn thất. Một dòng là phần nghĩa vụ gắn kiện chưa giao; dòng kia là khoản thu thêm được khai báo nhưng chưa xác minh. Chúng mô tả hai khía cạnh cần đối chiếu, không phải hai khoản mất tiền độc lập đã được xác nhận.

Trước khi giao `K-731-2`, người có thẩm quyền phải quyết định rõ việc xử lý khoản đang tranh chấp và thông báo số được phép thu của lần giao tiếp. Nếu sau đó xác minh được người nhận thực đã trả đủ 1.000.000 đồng ở lần đầu, cần điều chỉnh sổ thu và nghĩa vụ còn lại có phê duyệt, không thu thêm 400.000 đồng chỉ vì lịch thu ban đầu vẫn còn. Nếu kết quả xác minh chỉ ghi nhận khoản đã trả 600.000 đồng và có quyết định tiếp tục thu phần còn lại theo chính sách, lần giao sau thu 400.000 đồng bằng giao dịch riêng. Không sửa POD lần đầu thành bằng chứng giao cả hai kiện để làm số tiền khớp.

### 5.4. Bộ quyết định bàn giao đầu-cuối

Sản phẩm đầu ra dưới đây là hồ sơ đề xuất tại mốc 18:01, sau khi đã nhận các chứng cứ trong bảng thời gian. Nó đi từ tiếp nhận vấn đề đến phân công, điều chỉnh và điều kiện kết thúc; không bịa kết quả cho nhánh COD còn thiếu chứng cứ.

| Đối tượng/nhánh | Kết luận có căn cứ | Hành động và đầu mối | Điều kiện kiểm tra hoàn tất |
|---|---|---|---|
| Bàn giao đầu vào | Hai kiện đã được kho thực nhận theo `BN-31` | Người xử lý liên kết hai mã kiện với bảng kê gốc, không quy thiếu kiện cho người gửi | Tra được hai dòng thực nhận và ngoại lệ cùng lượt; chưa kết luận nội dung trong kiện |
| `K-731-1`, `LG-731-01` | Đã giao một kiện, POD ghi thu 600.000 đồng | Người xử lý dùng POD hợp lệ để xác nhận đúng một lần; giữ hai lượt tiếp nhận sự kiện | Không có lần giao hay giao dịch thu thứ hai do bản tin gửi lại; sự kiện đi giao đến muộn chỉ bổ sung lịch sử |
| `K-731-2` | Chưa giao, hiện ở vị trí giữ tại kho | Kho tiếp nhận việc bảo quản, xác nhận khả năng xuất cho lượt giao kế tiếp | Có mã vị trí và bản ghi kiểm đếm; chỉ đóng nhánh xác định vị trí, không ghi đã giao kiện 2 |
| Trạng thái `VD-731` | Bản tin thành công toàn vận đơn không khớp chứng cứ từng kiện | Người có quyền duyệt điều chỉnh về giao một phần; đầu mối đối tác làm rõ ánh xạ trạng thái | Lưu trước–sau, chứng cứ và người duyệt; bản tin gốc còn truy xuất được, tuyến không giao lại kiện 1 |
| COD | Ghi nhận thu/nộp 600.000 đồng; chênh thu–nộp bằng 0; lời khai trả thêm 400.000 đồng chưa xác minh | Đầu mối COD giữ nhánh tiền mở, xin chứng từ liên quan hoặc giải trình qua kênh được phép | Không ghi tổn thất 800.000 đồng, không tự hoàn tiền hay buộc nhân viên bù khi chưa có kết luận và phê duyệt |
| Giao tiếp kiện 2 và hồ sơ chung | Chưa có căn cứ kết thúc toàn hồ sơ | Điều phối chỉ phát hành số được phép thu lần sau sau quyết định của người có quyền; chăm sóc khách hàng cập nhật phần đã biết và phần còn mở | Số được phép thu khớp quyết định mới nhất; chỉ đóng toàn hồ sơ khi các nhánh đạt điều kiện và phản hồi hoàn tất |

Ví dụ tiêu chí nghiệm thu cho sản phẩm này: **Given** `VD-731` cho phép giao một phần và chỉ `K-731-1` có POD hợp lệ, **When** bản tin thành công cấp vận đơn được xử lý, **Then** không tạo POD cho `K-731-2`, tạo ngoại lệ đối chiếu và chỉ công bố kết quả tổng hợp phù hợp chứng cứ sau phê duyệt. Ngoại lệ tiền mặt thiếu chứng từ không bị biến thành “khách sai”; nó giữ nguyên nhánh xác minh và làm phát sinh yêu cầu quyết định số thu trước lượt giao kế tiếp.

### 5.5. Ba lựa chọn thiết kế và lý do

1. **Dùng một dòng cho một mệnh đề/đối tượng, không một dòng cho một người đúng hoặc sai.** Người gửi có thể nói đúng về bàn giao đầu vào nhưng suy luận sai về kết quả giao; cấu trúc này giữ được cả hai phần mà không gán lỗi cho toàn bộ lời khai.
2. **Giữ nguồn gốc sự kiện và hai loại thời gian.** POD gửi lại không tạo thêm một lần giao; quét đi giao đến muộn không đẩy kiện đã giao trở lại tuyến. Lịch sử nhận bản tin vẫn còn để giải thích sự khác nhau giữa thông tin nhân viên có tại hiện trường và thông tin trung tâm có khi tiếp nhận phản ánh.
3. **Tách xác nhận giao, ghi nhận tiền và điều kiện đóng hồ sơ.** COD đã nộp đủ khoản đang ghi nhận không bác bỏ lời khai trả thêm; kiện tìm được ở kho không có nghĩa đã hoàn thành nghĩa vụ giao. Vì vậy mỗi nhánh có người nhận việc và điều kiện hoàn tất riêng, còn hành động giao tiếp phải dùng quyết định COD hiện hành.

## 6. Quy tắc chuyển trạng thái rút ra từ đối chiếu

Trạng thái vật lý của kiện, trạng thái tổng hợp của vận đơn, trạng thái khiếu nại và trạng thái tiền cần được quản lý riêng. Một kết luận ở trục này không tự động tạo kết luận ở trục khác.

### 6.1. Kiện và vận đơn

Trong mô hình giả định của bài:

- Kiện chỉ được xác nhận giao thành công khi có kết quả của đúng lần giao, đúng mã kiện và bằng chứng đáp ứng chính sách.
- Vận đơn được đánh dấu giao một phần khi có ít nhất một kiện đã giao và ít nhất một kiện còn chưa giao; toàn vận đơn chỉ giao đủ khi mọi kiện thuộc phạm vi giao đều thỏa điều kiện.
- Với kiện hoàn hoặc hủy hợp lệ, quy tắc kết thúc vận đơn phải có kết quả riêng. Không đổi nhãn “giao đủ” để bao gồm cả phần không giao.
- Sự kiện tra soát không tự chuyển kiện thành mất. Trường hợp `K-731-2` đã kiểm đếm ở kho là tồn chờ xử lý, không phải mất hàng.
- Sửa kết quả giao đã công bố là nghiệp vụ điều chỉnh có dấu vết, không xóa lịch sử để tạo cảm giác hệ thống chưa từng sai.

### 6.2. Quét trùng

Khi đối tác gửi lại cùng mã sự kiện trong cùng phạm vi định danh nguồn, hệ thống chỉ tạo một hiệu lực giao hàng và một hiệu lực thu tiền. Vẫn có thể lưu các lần tiếp nhận phục vụ điều tra lỗi truyền.

Hai sự kiện khác mã nhưng cùng kiện, gần thời gian chưa chắc là trùng. Có thể là quét tại hai chốt, một lần thử giao mới, hoặc thao tác sửa có chủ đích. Khi nguồn không có mã ổn định, quy tắc phát hiện trùng phải xét loại nghiệp vụ, mã kiện, lần giao và nguồn; những trường hợp mơ hồ đi vào hàng chờ xác minh. Không xóa dựa trên tiêu chí “cùng kiện trong một phút” một cách máy móc.

### 6.3. Cập nhật sai thứ tự

Bản ghi quét đang đi giao lúc 14:50 của `K-731-1` đến sau POD lúc 15:12. Hệ thống ghi thêm sự kiện vào lịch sử nhưng không hạ trạng thái hiện tại từ đã giao về đang giao. Cần xét thời điểm nghiệp vụ, chuỗi lần giao và quan hệ nguyên nhân, không dùng quy tắc “bản tin đến cuối luôn thắng”.

Tương tự, một sự kiện cũ đến muộn không tự đảo quyết định điều chỉnh đã được phê duyệt. Nếu dữ liệu mới thực sự làm thay đổi kết luận, hồ sơ phải được xem xét lại có căn cứ, thay vì âm thầm ghi đè.

### 6.4. Mất kết nối

Thiết bị cần giữ liên kết giữa bằng chứng ngoại tuyến, mã kiện, lần giao và sự kiện đồng bộ. Trước khi đồng bộ, trạng thái trung tâm có thể là chờ xác nhận, không được khẳng định “chưa giao” chỉ vì chưa nhận được POD.

Sau khi đồng bộ, kiểm tra thời gian tạo bằng chứng, người thao tác và tính đầy đủ rồi áp dụng đúng một lần. Nếu cùng lúc đối tác đã báo giao toàn vận đơn, tín hiệu đó được giữ để đối chiếu; nó không thay thế điều kiện xác nhận từng kiện. Công nghệ đồng bộ chỉ có ích khi không làm nhân viên thu hai lần, không làm kiện bị điều phối giao lại nhầm và không che mất một kiện còn tại kho.

### 6.5. Tiền thu hộ

Dòng điều chỉnh COD phải liên kết khoản gốc, lý do, hồ sơ phê duyệt và đối tượng chịu ảnh hưởng. Không chỉnh số “đã thu” bằng số “phải thu” để xóa chênh lệch. Nếu có hoàn tiền hay chuyển bù, ghi nhận thành giao dịch riêng theo quyền được cấp, tránh sửa mất giao dịch gốc.

Bảng kê đối tác có tổng tiền khớp vẫn chưa đủ: một vận đơn có thể thu thừa trong khi vận đơn khác thu thiếu. Đối chiếu đến đúng vận đơn, lần giao và giao dịch trước khi tổng hợp theo nhân viên hoặc đối tác.

## 7. Xác định trách nhiệm mà không kết tội từ dấu vết cuối

Để điều phối xử lý, cần xác định ít nhất ba loại trách nhiệm:

| Loại trách nhiệm | Ví dụ trong tình huống | Điểm cần tránh |
|---|---|---|
| Giữ hàng thực tế | Kho đang giữ `K-731-2` phải bảo quản và xác nhận khả năng đưa vào lượt giao tiếp | Không mặc định kho gây ra mọi chậm trễ chỉ vì đang giữ kiện |
| Xử lý dữ liệu | Đầu mối tích hợp và đối tác làm rõ vì sao bản tin cấp vận đơn báo giao đủ | Không buộc nhân viên giao nhận tự sửa bảng kê đối tác ngoài quyền |
| Giải quyết tiền và khiếu nại | Đầu mối COD xác minh khoản 400.000 đồng bị tố thu thêm; người có quyền quyết định điều chỉnh | Không coi số tiền chưa có chứng từ là gian lận đã được xác nhận |

Trách nhiệm bồi thường cuối cùng, nếu có, phải dựa vào thỏa thuận áp dụng, chuỗi bàn giao, chứng cứ và quyết định có thẩm quyền. “Người quét cuối cùng” là đầu mối tra cứu quan trọng, không phải kết luận mặc định về lỗi hay trách nhiệm tài chính.

Trong hồ sơ chuyển tiếp, mỗi việc cần có: đối tượng bị ảnh hưởng, điều đã biết, điều cần xác minh, tài liệu tham chiếu, người tiếp nhận, hạn phản hồi theo chính sách đang áp dụng và điều kiện chuyển cấp. Nếu quá hạn mà chưa có chứng cứ, chuyển cấp xử lý chứ không tự biến “chưa phản hồi” thành “thừa nhận có lỗi”.

## 8. Tiêu chí nghiệm thu cho luồng đối chiếu

Các tiêu chí dưới đây dành cho nghiệp vụ ví dụ, không phải bộ quy tắc chung của mọi hãng vận chuyển.

| Tình huống kiểm tra | Dữ kiện đầu vào | Kết quả cần nghiệm thu |
|---|---|---|
| Giao một phần hợp lệ | Hai kiện, cho phép giao một phần, POD chỉ xác nhận `K-731-1` | Chỉ kiện 1 đã giao; kiện 2 giữ trạng thái có căn cứ; vận đơn giao một phần; không tự tạo POD kiện 2 |
| Bản tin thành công quá rộng | Đối tác báo thành công cấp vận đơn nhưng thiếu chứng cứ từng kiện | Không tự xác nhận kiện 2; tạo ngoại lệ đối chiếu và lưu bản tin gốc cùng phạm vi nguồn |
| Quét trùng do gửi lại | Cùng mã sự kiện nguồn của POD xuất hiện hai lần | Một hiệu lực giao, một hiệu lực COD 600.000 đồng; có thể truy vết hai lần nhận |
| Cập nhật sai thứ tự | Sự kiện đang đi giao xảy ra trước nhưng tới sau POD | Lịch sử có đủ sự kiện; trạng thái hiện tại không bị hạ sai; giữ cả hai loại thời gian |
| Mất kết nối | POD lưu ngoại tuyến, máy chủ chưa nhận tại thời điểm mở khiếu nại | Hiển thị thiếu/chờ chứng cứ trung tâm, không kết luận chưa giao một cách tuyệt đối; sau đồng bộ áp dụng đúng một lần |
| Bảng kê COD dùng sai ý nghĩa | Cột phải thu toàn vận đơn là 1.000.000 đồng, biên nhận lần đầu 600.000 đồng | Không tạo chênh lệch thiếu nộp 400.000 đồng; chỉ ghi khoản chưa giao và khoản tố thu thêm thành hai vấn đề riêng |
| Có bằng chứng mới về khoản trả thêm | Chứng từ bổ sung được xác minh làm thay đổi số thực thu | Mở lại/tiếp tục nhánh COD, quyết định điều chỉnh có phê duyệt; số được phép thu lần sau được cập nhật trước khi thực hiện |
| Đính chính lời khai | Nhân viên làm rõ “giao đủ theo tuyến” chỉ là một kiện | Lưu lời gốc và phần bổ sung; không tạo xác nhận giả cho kiện còn lại |
| Bằng chứng không đúng đối tượng | Ảnh/POD thuộc vận đơn khác hoặc không xác định được kiện | Không dùng làm căn cứ xác nhận kiện đang xét; nêu rõ lý do không đủ liên quan |
| Giải quyết một phần hồ sơ | Đã tìm được kiện 2 nhưng khoản tố thu thêm chưa rõ | Có thể hoàn thành nhánh tìm hàng; toàn hồ sơ vẫn còn nhánh COD mở và người theo dõi |

Ngoài kết quả trên màn hình, cần nghiệm thu ảnh hưởng vận hành: danh sách tuyến có đúng kiện cần giao, số tiền hiển thị cho nhân viên có đúng quyết định hiện hành, bảng kê COD có không nhân đôi giao dịch, và lịch sử điều chỉnh có giải thích được cho bộ phận chăm sóc khách hàng hay không.

## 9. Ghi kết luận đủ dùng cho ca trực tiếp theo

Một kết luận tốt giúp người tiếp nhận tiếp tục xử lý mà không phải đọc lại toàn bộ tranh luận. Có thể dùng cấu trúc sau cho tình huống đang xét:

> **Phạm vi:** `VD-731`, hai kiện, lần giao `LG-731-01`; hai nhánh là giao thiếu kiện và tranh chấp COD.
>
> **Đã xác minh:** Người gửi đã bàn giao hai kiện theo `BN-31`. `K-731-1` được giao trong lần `LG-731-01`, POD ghi một kiện và khoản thu 600.000 đồng. `K-731-2` còn tại kho theo kiểm đếm 16:10. Bản tin giao thành công toàn vận đơn chưa có căn cứ cho kiện 2. Sự kiện POD gửi lại là bản trùng, không phải lần giao mới.
>
> **COD:** Khoản được phép thu lần đầu là 600.000 đồng; có bản ghi thu và nộp đúng khoản này. Lời khai đã trả 1.000.000 đồng còn thiếu căn cứ độc lập cho phần 400.000 đồng. Chưa kết luận thu dư hoặc thiếu nộp.
>
> **Xử lý:** Đề nghị điều chỉnh vận đơn về giao một phần theo thẩm quyền, giữ nguyên lịch sử. Kho chuẩn bị phương án đưa kiện 2 vào lượt giao tiếp. Đầu mối COD tiếp tục xác minh khoản tiền tranh chấp; số được phép thu tiếp phải được xác nhận trước khi giao.
>
> **Chưa đóng:** Nhánh COD còn mở. Chỉ đóng từng nhánh khi kết quả đã được ghi nhận, hành động tương ứng hoàn thành và phản hồi được thực hiện theo chính sách của tình huống.

Không ghi “đã giao đủ, khách phản ánh nhầm” vì câu đó trái bằng chứng về kiện 2 và bỏ qua tranh chấp tiền. Cũng không ghi “nhân viên thu dư 400.000 đồng” khi hồ sơ hiện tại chưa chứng minh khoản đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chọn lời khai của đối tác vì màn hình ghi “thành công” | Nhầm trạng thái tổng hợp với bằng chứng từng kiện; có thể bỏ quên kiện còn ở kho | Sai: “Vận đơn thành công nên khách nhận đủ” → Đúng: đối chiếu từng mã kiện với POD và kiểm đếm, ghi ngoại lệ cho phần thiếu căn cứ |
| Dùng bốn màn hình trạng thái như bốn nguồn xác nhận độc lập | Các màn hình có thể cùng sao chép một bản tin gốc; mức chắc chắn bị thổi phồng | Ghi nguồn và mã sự kiện gốc của từng chứng cứ; gom các bản sao cùng nguồn vào một nhóm, bổ sung nguồn thực nhận/POD độc lập khi cần |
| Ghi đè trạng thái theo bản tin đến cuối | Không phân biệt thời gian xảy ra với thời gian tiếp nhận; kiện đã giao có thể bị đưa trở lại tuyến | Giữ hai mốc thời gian và lần giao; bản quét đi giao cũ đến muộn chỉ bổ sung lịch sử nếu không phải điều chỉnh hợp lệ |
| Mỗi lần đồng bộ POD lại cộng tiền đã thu | Nhầm lượt nhận bản tin với nghiệp vụ mới; bảng kê thu tăng giả và nhân viên bị đòi nộp lặp | Kiểm tra nguồn, mã sự kiện và loại nghiệp vụ; cùng POD gửi lại chỉ có một hiệu lực giao và một hiệu lực ghi nhận khoản thu của nó |
| Lấy COD toàn vận đơn trừ tiền đã nộp rồi gọi là thiếu nộp | Gộp nghĩa vụ chưa đến lượt thu, khoản có chứng từ và khoản bị tố trả thêm; dễ thu lại tiền khách đã trả hoặc buộc nhân viên bù sai | Lập riêng các tầng tiền theo lần giao; thiếu nộp chỉ xét khoản ghi nhận đã thu và khoản nộp liên quan, còn khoản bị tố trả thêm giữ nhánh xác minh |
| Xóa lời khai cũ hoặc gửi nguyên hồ sơ cho tất cả các bên | Mất lịch sử đính chính, lộ dữ liệu không liên quan và có thể làm lời khai sau bị dẫn dắt | Giữ lời gốc và bản bổ sung có người/thời điểm ghi; xin xác minh bằng câu hỏi trung tính, chỉ chia sẻ trích đoạn cần thiết qua kênh được phép |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, đều là hàng gia dụng thông thường; không cộng tiền hay tái sử dụng mã giữa các ca. Dữ liệu chứng từ được giả định là thu thập hợp lệ, đúng quyền; không cần tìm thông tin cá nhân ngoài đề. Mọi thời gian trong mỗi ca cùng ngày, cùng múi giờ UTC+7, đã kiểm tra đồng hồ phù hợp thứ tự nêu trong đề.

### Bài 1. Chuẩn hóa phạm vi lời khai

**Đầu vào:** `DH-801` gồm `K-801-A` và `K-801-B`, cùng `VD-801`; người gửi cho phép giao một phần. COD của A là 300.000 đồng, B là 200.000 đồng. Bảng kê thực nhận kho có cả hai kiện; bảng kê thực nhận tuyến chỉ có A. POD hợp lệ của `LG-801-01` xác nhận A và thu 300.000 đồng. Chưa có dữ liệu vị trí hiện tại của B. Người gửi nói “tôi giao đủ hai kiện”; nhân viên nói “tôi giao hết kiện đã nhận trên tuyến”; người nhận nói “tôi chỉ nhận một kiện”. Đối tác báo “vận đơn đã giao thành công” nhưng không có POD cho B.

**Đầu ra:** Lập ma trận bốn dòng ứng với bốn lời khai, mỗi dòng ghi đối tượng/phạm vi, chứng cứ và kết luận có giới hạn. Đề xuất trạng thái từng kiện, trạng thái tổng hợp vận đơn và đúng một việc xác minh tiếp theo; không tự kết luận B đã mất.

### Bài 2. Lời khai khi POD chưa đồng bộ

**Đầu vào:** `VD-802` chỉ có `K-802`, lần giao `LG-802-01`, COD 250.000 đồng. Nguồn `P-802` gửi các bản ghi dưới đây; POD có đủ bằng chứng hợp lệ về việc giao đúng người và khoản thu. Không có điều chỉnh/hủy sự kiện. Lúc 10:00 người gửi gọi nói “ứng dụng chưa báo giao, chắc khách chưa nhận”; chưa có lời xác nhận trực tiếp từ người nhận. Bảng kê nộp xác nhận khoản 250.000 đồng lúc 12:20.

| Mã sự kiện nguồn | Xảy ra | Trung tâm nhận | Nội dung |
|---|---|---|---|
| `E-802-A` | 09:10 | 12:12 | Đang đi giao, lưu ngoại tuyến |
| `E-802-B` | 09:40 | 12:10 | POD và ghi nhận thu 250.000 đồng, lưu ngoại tuyến |
| `E-802-B` | 09:40 | 12:11 | Gửi lại nguyên sự kiện POD của cùng nguồn |

**Đầu ra:** Viết nhận định mà trung tâm được phép đưa ra lúc 10:00 và lúc 12:20. Xếp thứ tự nghiệp vụ, tính số lượt tiếp nhận trong bảng, số sự kiện có hiệu lực, số lần giao thành công và tổng tiền ghi nhận đã thu/đã nộp; nêu quy tắc không hạ trạng thái và cách lưu lời khai ban đầu.

### Bài 3. Tách hai chênh lệch tiền

**Đầu vào:** `VD-803` có `K-803-A` COD 360.000 đồng và `K-803-B` COD 240.000 đồng, cho phép giao một phần. Chỉ A đã giao trong `LG-803-01`, POD và sổ thu hiện ghi 360.000 đồng; bảng kê nộp đã chốt của đúng khoản này chỉ ghi 300.000 đồng, không còn khoản nộp chờ ghép theo dữ liệu đề. B còn tại kho, chưa giao. Người nhận khai đã trả 600.000 đồng tiền mặt; chưa có chứng từ xác minh phần vượt POD. Người có quyền chưa quyết định số thu cho lượt giao B.

**Đầu ra:** Tính chênh lệch ghi nhận thu–nộp, phần lời khai vượt khoản thu có chứng từ và nghĩa vụ dự kiến của kiện chưa giao. Nêu rõ khoản nào đủ căn cứ ghi nhận chênh lệch sổ, khoản nào chưa kết luận; đề xuất xử lý trước giao tiếp. Viết hai nhánh quyết định số thu tiếp nếu xác minh được đã trả 600.000 đồng hoặc chỉ xác nhận 360.000 đồng. Không tự ra quyết định bồi thường hay quy gian lận.

### Bài 4. Thiết kế gói bàn giao xử lý

**Đầu vào:** `DH-804`, `VD-804` gồm `K-804-1` COD 450.000 đồng và `K-804-2` COD 150.000 đồng; được phép giao một phần. Bảng kê `BN-804` thực nhận cả hai kiện; bảng kê tuyến `XT-804` thực bàn giao duy nhất kiện 1. Quét đang đi giao kiện 1 xảy ra 13:40, trung tâm nhận 16:02. POD `E-804-P` của đối tác `P-804`, lần `LG-804-01`, tạo ngoại tuyến 14:00, nhận 16:00, hợp lệ cho kiện 1 và thu 450.000 đồng; 16:01 cùng nguồn gửi lại đúng POD đó. Kiểm đếm `KK-804` lúc 15:00 xác nhận kiện 2 ở kho. Đối tác báo thành công cấp vận đơn lúc 14:05 và chỉ gửi lại ảnh màn hình cùng trạng thái, không có chứng cứ giao mới. Nhân viên nói “giao đủ” rồi làm rõ chỉ nhận kiện 1; người nhận xác nhận nhận một kiện, trả 450.000 đồng. Bảng kê nộp đã chốt ghi 450.000 đồng. Chưa có quyết định điều phối lượt giao kế tiếp. Hồ sơ gốc có tên, số điện thoại người nhận và các dòng của đơn khác không liên quan.

**Đầu ra:** Lập gói bàn giao tại 16:05 với ít nhất bốn dòng: giao kiện 1, vị trí kiện 2, trạng thái vận đơn và COD; mỗi dòng có kết luận, chứng cứ, người nhận việc và điều kiện kết thúc. Viết bốn tiêu chí Given–When–Then phủ giao một phần, nhận trùng POD, bản tin cũ đến muộn và dữ liệu chưa đồng bộ. Chỉ rõ phần được đóng và phần còn mở, ba loại dữ liệu cần che/giới hạn khi đề xuất trao đổi với đối tác. Chỉ soạn đề xuất xác minh, không gửi hồ sơ ra ngoài.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Lời khai | Phạm vi và chứng cứ | Kết luận có giới hạn |
|---|---|---|
| Người gửi giao đủ hai kiện | Bàn giao đầu vào; bảng kê kho có A và B | Đã có căn cứ nhận hai kiện vào kho, không chứng minh người nhận đã nhận cả hai |
| Nhân viên giao hết kiện trên tuyến | Phạm vi thực nhận tuyến là A; POD của `LG-801-01` cho A | Phù hợp chứng cứ giao một kiện; không được diễn giải thành đã giao B |
| Người nhận chỉ nhận một kiện | Kết quả nhận hàng; POD xác nhận A | Được chứng cứ hiện có hỗ trợ, không mâu thuẫn với hai phát biểu đã giới hạn phạm vi trên |
| Đối tác báo vận đơn thành công | Cấp toàn vận đơn; thiếu POD cho B | Chưa đủ căn cứ cho kết quả toàn vận đơn; cần giữ bản tin để làm rõ ánh xạ |

A đã giao; B chưa đủ căn cứ xác nhận đã giao, vị trí hiện tại cần xác minh, không tự gán “mất”. Vận đơn giao một phần theo chính sách đề; nếu đang công bố thành công thì đề xuất điều chỉnh đúng thẩm quyền. Việc tiếp theo là giao kho xác minh vị trí B từ lần thực nhận cuối, vì bảng kê tuyến không xác nhận B đã rời kho. Không yêu cầu giao lại A.

### Bài 2

Lúc 10:00 chỉ có thể nói trung tâm chưa nhận xác nhận giao; lời người gửi là suy luận từ ứng dụng, không phải chứng cứ chưa giao. Giữ lời khai này cùng thời điểm tiếp nhận và phạm vi nguồn, không xóa khi POD tới.

Thứ tự nghiệp vụ đã kiểm chứng là đi giao 09:10 → giao và thu 09:40 → nộp 12:20. Bảng có **3 lượt tiếp nhận**, **2 sự kiện nguồn có hiệu lực**, **1 lần giao thành công**. COD ghi nhận đã thu 250.000 đồng và đã nộp 250.000 đồng, chênh lệch 0 đồng. Hai lượt nhận `E-802-B` của `P-802` là cùng một nghiệp vụ, không phải hai lần thu.

Lúc 12:20 đã có POD hợp lệ nên xác nhận kiện đã giao và ghi nhận thu/nộp như trên. `E-802-A` tới sau không hạ trạng thái về đang đi giao vì nó xảy ra trước POD, không phải quyết định đảo kết quả. Lịch sử vẫn lưu cả lượt tiếp nhận lặp và hai mốc thời gian để giải thích khoảng trễ cho người xử lý.

### Bài 3

- Chênh lệch sổ ghi nhận đã thu–đã nộp: 360.000 − 300.000 = **60.000 đồng**. Theo phạm vi dữ liệu đã chốt, đây là khoản thiếu nộp cần xác minh nguyên nhân và xử lý theo thẩm quyền, chưa phải chứng cứ nhân viên cố ý chiếm giữ.
- Phần lời khai vượt chứng từ: 600.000 − 360.000 = **240.000 đồng**, còn tranh chấp; chưa tự cộng vào sổ đã thu hoặc yêu cầu hoàn ngay.
- COD dự kiến của B: **240.000 đồng**, chưa phải thiếu nộp. Không cộng ba dòng thành tổn thất vì hai dòng 240.000 đồng có thể cùng liên quan một khoản thanh toán được khai, còn sổ thu hiện chưa được điều chỉnh.

Giao đầu mối COD xác minh riêng khoản nộp thiếu 60.000 đồng và lời khai trả thêm; điều phối chưa phát hành yêu cầu thu tiếp khi chưa có quyết định số được phép thu. Nếu xác minh thực đã trả 600.000 đồng cho cùng nghĩa vụ COD, người có quyền phê duyệt điều chỉnh số đã thu lên 600.000 đồng và số còn được phép thu về 0; không thu lại khi giao B. Với khoản nộp vẫn là 300.000 đồng và không có giao dịch khác được xác minh, chênh thu–nộp sau điều chỉnh là 300.000 đồng, không cộng thêm 60.000 đồng lần nữa. Nếu chỉ xác nhận đã trả 360.000 đồng và có quyết định tiếp tục thu B, lần giao mới thu 240.000 đồng bằng giao dịch riêng. Việc giao hàng và việc xử lý chênh lệch nộp vẫn theo dõi riêng.

### Bài 4

| Nhánh | Kết luận và chứng cứ | Người nhận việc/điều kiện kết thúc |
|---|---|---|
| Kiện 1 | Đã giao theo POD `E-804-P`, phù hợp lời người nhận và thực nhận `XT-804` | Người xử lý xác nhận một lần giao; nhánh xác minh giao kiện 1 có thể đóng sau khi ghi kết quả và phản hồi theo chính sách |
| Kiện 2 | Chưa giao, ở kho theo `KK-804` | Kho xác nhận bảo quản và khả năng xuất; nhánh tìm vị trí đủ căn cứ, nhưng công việc giao kiện 2 chưa hoàn tất |
| Vận đơn | Có một kiện đã giao, một kiện chưa giao; ảnh màn hình không bổ sung POD | Người có quyền duyệt điều chỉnh về giao một phần, đầu mối đối tác làm rõ ánh xạ; chỉ đóng việc sửa dữ liệu sau khi kết quả được kiểm tra, giữ bản tin gốc |
| COD | Ghi nhận thu/nộp 450.000 đồng, chênh 0; 150.000 đồng gắn kiện 2 chưa giao | Đầu mối COD xác nhận số được phép thu lần sau theo chính sách và quyết định; điều phối chỉ đưa kiện 2 vào lượt mới với số thu đã được xác nhận |

1. **Given** được giao một phần và chỉ kiện 1 có POD, **When** nhận thành công cấp vận đơn, **Then** không xác nhận kiện 2 đã giao, tạo ngoại lệ và tổng hợp theo chứng cứ từng kiện. Vì bản tin cấp vận đơn không mở rộng phạm vi POD.
2. **Given** đã áp dụng `P-804`/`E-804-P`, **When** bản gửi lại tới 16:01, **Then** vẫn một lần giao và 450.000 đồng ghi nhận thu, giữ dấu vết nhận lặp. Vì bản gửi lại không phải nghiệp vụ thu mới.
3. **Given** kiện 1 đã có POD hợp lệ, **When** quét 13:40 tới 16:02, **Then** thêm lịch sử nhưng không hạ trạng thái hay điều phối giao lại. Vì thời điểm nghiệp vụ của quét đi giao có trước kết quả giao.
4. **Given** ở khoảng sau 14:00 nhưng trước 16:00 trung tâm chưa có POD từng kiện, **When** xử lý lời khai “giao đủ” và bản tin đối tác, **Then** ghi đang chờ/thiếu chứng cứ từng kiện, không khẳng định kiện 1 chưa giao hay kiện 2 đã giao; khi đồng bộ thì kiểm tra liên kết và áp dụng một lần. Vì thiếu dữ liệu trung tâm không đồng nghĩa sự việc chưa xảy ra.

Không đóng toàn hồ sơ tại 16:05: còn việc điều chỉnh được kiểm tra và giao kiện 2; lời làm rõ “giao đủ” phải đi cùng lời gốc. Khi đề xuất gửi trích đoạn cho đối tác, che hoặc chỉ cấp theo nhu cầu xác minh ba loại dữ liệu có trong đề: **tên người nhận**, **số điện thoại người nhận**, **các dòng đơn và chứng từ không liên quan**. Giữ mã kiện, mã sự kiện, thời gian và khoản COD liên quan để đối tác trả lời được; việc chia sẻ thực tế phải đúng quyền và kênh được phép.

</details>

## Câu hỏi tự kiểm tra

Trên tình huống `VD-731` của sản phẩm mẫu, hãy tự trả lời trước khi mở đáp án:

1. Bốn lời khai ban đầu khác nhau ở phạm vi nào? Câu nào chỉ là suy luận từ màn hình trạng thái?
2. Nếu chỉ nhìn giờ hệ thống nhận, lỗi chuyển trạng thái nào có thể xảy ra với `K-731-1`?
3. Có được ghi nhận thiếu nộp COD 400.000 đồng từ bảng kê hiện tại không? Giải thích bằng các tầng tiền.
4. Tại sao phải mở riêng nhánh thiếu kiện và nhánh tố thu thêm, dù chúng cùng thuộc một vận đơn?
5. Trước khi đưa `K-731-2` đi giao, cần quyết định gì để không có nguy cơ thu tiền hai lần?
6. Nếu đối tác chỉ gửi thêm một ảnh chụp màn hình “thành công”, chưa có mã kiện hay POD mới, kết luận nào thay đổi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Người gửi nói về bàn giao đầu vào và suy luận việc nhận đủ từ màn hình; người nhận nói về số kiện thực nhận và tiền thực trả; nhân viên nói về phạm vi tuyến; đối tác nói ở cấp vận đơn và chỉ tiêu tiền phải thu. Chúng không phải bốn xác nhận cùng một sự kiện.
2. Bản ghi đang đi giao đến muộn có thể ghi đè POD, làm kiện đã giao quay lại danh sách đang giao. Cần giữ thứ tự nghiệp vụ có kiểm chứng và không áp dụng máy móc thứ tự nhận bản tin.
3. Không. Có 600.000 đồng được phép thu lần đầu, được ghi nhận thu và đã nộp. Phần 400.000 đồng gắn kiện chưa giao chưa đến nghĩa vụ thu; khoản người nhận tố trả thêm phải xác minh riêng.
4. Có thể tìm được kiện và tổ chức giao tiếp trong khi số tiền thực trả vẫn chưa rõ. Gộp hai nhánh sẽ khiến đóng sớm tranh chấp tiền hoặc trì hoãn không cần thiết việc giao kiện còn lại.
5. Cần quyết định có thẩm quyền về khoản tiền tranh chấp và số được phép thu trong lần giao tiếp, cập nhật cho hệ thống điều phối, nhân viên và đầu mối COD. Không chỉ nhắc miệng người giao tự cân nhắc.
6. Chưa có kết luận vật lý hay tiền nào thay đổi. Ảnh có thể giúp xác định đối tác đang hiển thị gì, nhưng không bổ sung chứng cứ giao `K-731-2` hay chứng minh khoản thực thu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phát biểu đã gắn với mã đơn/vận đơn, kiện, lần giao hoặc khoản tiền; không còn câu “giao đủ” thiếu phạm vi trong kết luận chuẩn hóa.
- [ ] Lời khai gốc và phần đính chính được lưu riêng với người ghi nhận, thời điểm và cơ sở biết trực tiếp/gián tiếp.
- [ ] Mỗi kết luận dẫn được tới bằng chứng đúng đối tượng; các màn hình sao chép cùng nguồn không bị đếm thành xác nhận độc lập.
- [ ] Dòng thời gian giữ thời điểm xảy ra, thời điểm tiếp nhận và căn cứ xử lý lệch đồng hồ nếu có; sự kiện cũ đến muộn không hạ sai trạng thái.
- [ ] Thử gửi lại cùng POD đã cho đúng một hiệu lực giao và một hiệu lực ghi nhận thu, trong khi lịch sử nhận lặp vẫn truy xuất được.
- [ ] Ca ngoại tuyến hiển thị giới hạn dữ liệu trung tâm trước đồng bộ, sau đồng bộ kiểm tra đúng kiện/lần giao và không điều phối giao lại hoặc thu lại sai.
- [ ] Vận đơn giao một phần không bị biến thành giao đủ; kiện chưa có POD không được tạo bằng chứng thay bằng trạng thái của đối tác.
- [ ] Các cột COD phải thu, được phép thu lần này, ghi nhận đã thu và đã nộp tách riêng; chênh lệch tính trên cùng phạm vi, không cộng trùng khoản tranh chấp.
- [ ] Điều chỉnh trạng thái/tiền có chứng cứ, lý do, trước–sau và người duyệt; số được phép thu tiếp khớp quyết định mới nhất trước khi xuất lượt giao.
- [ ] Mỗi nhánh còn mở có người nhận việc và điều kiện cập nhật/chuyển cấp; đóng tìm vị trí không đồng nghĩa hoàn thành giao hàng hay giải quyết tranh chấp tiền.
- [ ] Tài liệu chia sẻ chỉ chứa phần liên quan qua kênh được phép; dữ liệu nhận dạng, giao dịch và đơn khác đã được che hoặc giới hạn theo nhu cầu hợp lệ.

## Ghi nhớ

Điểm cốt lõi của đối chiếu lời khai là giữ đúng đơn vị chứng minh: từng kiện, từng lần bàn giao, từng lần giao và từng khoản tiền. Nhờ đó, hồ sơ có thể vừa bảo vệ quyền phản ánh chính đáng của khách hàng, vừa không quy lỗi thiếu căn cứ cho nhân viên hoặc đối tác, đồng thời tạo ra quyết định vận hành có thể thực hiện và kiểm tra lại.

## Tài liệu tham khảo

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis) — Tra mô hình sự kiện truy xuất, đối tượng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ để thiết kế nguồn chứng cứ quét mã/bàn giao; chuẩn sự kiện không tự quyết định bên nào đúng trong tranh chấp.
2. [ISO — ISO 10002:2018, Quality management — Customer satisfaction — Guidelines for complaints handling in organizations](https://www.iso.org/) — Tra theo mã tiêu chuẩn tại trang chính thức để tham khảo tổ chức tiếp nhận, theo dõi và xử lý phản ánh; không dùng thay điều khoản dịch vụ hay quy định pháp luật áp dụng.
3. [FedEx — Customer Support, Claims](https://www.fedex.com/) — Chọn thị trường rồi tìm mục hỗ trợ khiếu nại để đối chiếu hướng dẫn chứng từ và theo dõi hồ sơ của hãng; điều kiện theo dịch vụ/thị trường không phải chính sách giả định của ca học.
