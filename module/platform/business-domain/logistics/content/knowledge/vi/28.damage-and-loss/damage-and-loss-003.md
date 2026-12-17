# Phân biệt kiện chưa tìm thấy với kiện đã kết luận thất lạc

> **Trọng tâm bài học:** Phân biệt sự cố chưa xác định được vị trí kiện với quyết định đã kết luận thất lạc, dựa trên chứng cứ bàn giao và thẩm quyền phê duyệt. **Nguyên tắc cốt lõi:** Thiếu bản quét hoặc hết thời hạn chỉ là đầu vào xác minh; chỉ chuyển trạng thái khi đủ điều kiện, giữ được lịch sử và không làm sai phạm vi hàng hóa hay tiền COD.

## Mục tiêu học tập

- Phân biệt trạng thái kiện, hồ sơ sự cố, vận đơn tổng hợp và kết quả từng lần giao khi chỉ một phần đơn gặp sự cố.
- Đánh giá giá trị chứng minh của nhật ký quét mã, bảng kê bàn giao, bằng chứng giao hàng và bảng kê COD trước khi đề nghị kết luận.
- Thiết kế điều kiện chuyển từ truy tìm sang đề nghị, phê duyệt thất lạc và tìm lại sau kết luận, kèm vai trò và dấu vết kiểm tra.
- Kiểm chứng tác động của quét trùng, dữ liệu sai thứ tự và mất kết nối lên vị trí hiện tại, đồng hồ xử lý và số tiền thu.
- Viết quy tắc và tiêu chí nghiệm thu cho giao một phần, chứng cứ mới trước lúc duyệt và lệch COD mà không gộp các sự việc khác bản chất.

Trong vận hành logistics, “không nhìn thấy kiện trên hệ thống” không đồng nghĩa với “kiện đã mất”. Một kiện có thể đang nằm sai ô, đi nhầm chuyến, chưa được quét khi nhận hoặc đã được giao nhưng bằng chứng chưa đồng bộ. Ngược lại, kéo dài trạng thái “đang tìm” vô thời hạn khiến khách hàng không biết chờ đến bao giờ và doanh nghiệp không chốt được cách xử lý.

Bài học này tập trung vào cách mô tả hai trạng thái, xác định chứng cứ chuyển trạng thái và viết quy tắc nghiệp vụ đủ rõ để kho, trung chuyển, giao nhận và bộ phận xử lý sự cố cùng áp dụng. Phạm vi là hàng hóa thông thường, xử lý trong các luồng được phân quyền. Những thời hạn, mã trạng thái và số tiền trong ví dụ là quy ước học tập, không phải thời hạn pháp luật hoặc chính sách chung của ngành.

## 1. Chốt đúng đối tượng trước khi gọi là “thất lạc”

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không phải một đối tượng

| Đối tượng | Ý nghĩa trong bài | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách, có thể gồm nhiều mặt hàng và nhiều kiện | Một kiện chưa tìm thấy không có nghĩa toàn bộ đơn đã mất |
| Kiện hàng | Đơn vị vật lý có mã nhận diện, được xếp kho, chất xe và bàn giao | Một mã quét vắng mặt chưa đủ chứng minh đơn vị vật lý đã thất lạc |
| Vận đơn | Hồ sơ vận chuyển liên kết lộ trình, các bên và những kiện thuộc phạm vi vận chuyển | Trạng thái tổng hợp của vận đơn không thay thế trạng thái từng kiện |
| Lần giao | Một lần thực hiện việc giao cho người nhận, có kết quả và bằng chứng riêng | Một lần giao thất bại không phải kết luận thất lạc; lần giao lại cũng không tạo thêm một kiện |

Ví dụ, đơn `DH-218` được đóng thành ba kiện `K-218-A`, `K-218-B`, `K-218-C`, cùng thuộc vận đơn `VD-218`. Nếu A đã giao, B đang truy tìm và C đang ở kho giao, vận đơn phải thể hiện kết quả hỗn hợp. Không được ghi “đã thất lạc đơn DH-218” chỉ vì B không xuất hiện tại vị trí dự kiến.

Các quan hệ một đơn có bao nhiêu vận đơn, một vận đơn chứa bao nhiêu kiện hoặc có được tách vận đơn hay không phải được xác nhận theo dịch vụ đang phân tích. Ví dụ trên chỉ dùng quan hệ đã nêu, không đặt quy tắc chung cho mọi hệ thống.

### 1.2. Phân biệt sự kiện vật lý, dữ liệu quan sát và quyết định nghiệp vụ

Cần giữ riêng ba lớp thông tin:

- **Thực tế vật lý:** kiện đang ở đâu, ai đang giữ, có còn nguyên vẹn hay không. Hệ thống có thể chưa biết đầy đủ.
- **Dữ liệu quan sát:** bản ghi quét mã, vị trí xếp hàng, danh sách chất xe, xác nhận nhận hàng, ảnh, bằng chứng giao hàng và nhật ký đồng bộ.
- **Quyết định nghiệp vụ:** mở hồ sơ truy tìm, xác nhận tìm lại, kết luận thất lạc, mở xử lý bồi hoàn hoặc điều chỉnh một kết luận trước đó.

Không có bản quét là thiếu một quan sát. “Đã kết luận thất lạc” là một quyết định có thẩm quyền dựa trên hồ sơ. Nó không có nghĩa doanh nghiệp biết chắc mọi khả năng vật lý đều đã bị loại bỏ; kiện vẫn có thể được tìm lại sau đó. Vì vậy, mô hình dữ liệu cần lưu cả kết luận tại thời điểm quyết định và các phát hiện mới.

## 2. Hai trạng thái khác nhau ở mức độ kết luận, không chỉ ở số giờ đã trôi qua

### 2.1. Kiện chưa tìm thấy

**Kiện chưa tìm thấy** là kiện đã phát sinh dấu hiệu sai lệch vị trí hoặc thiếu hụt và chưa xác định được vị trí thực tế bằng chứng cứ đủ tin cậy, trong khi hồ sơ truy tìm chưa có kết luận thất lạc được phê duyệt.

Ví dụ dấu hiệu mở kiểm tra:

- Có xác nhận gửi đi nhưng nơi nhận không tìm được kiện khi đối soát bàn giao.
- Kiểm kê thực tế không thấy kiện tại ô được ghi nhận.
- Một bao có số kiện thực nhận ít hơn bảng kê và đã xác định được mã kiện thiếu.
- Đơn vị giao không xuất trình được kiện sau khi nhận bàn giao theo từng mã.

Cần phân biệt với **chậm cập nhật hành trình**. Một tuyến chưa đến hạn nhận hoặc một điểm đang mất kết nối có thể chỉ tạo cảnh báo cần xác minh. Cảnh báo đó không nhất thiết mở ngay hồ sơ “chưa tìm thấy”. Quy tắc mở hồ sơ phải nêu rõ dấu hiệu nào cần xác minh trước và dấu hiệu nào đủ để mở ngay.

Ở trạng thái này:

- Có người phụ trách và các tác vụ tìm kiếm đang chờ hoặc đang thực hiện.
- Có mốc rà soát tiếp theo, không để hồ sơ treo không người chịu trách nhiệm.
- Chưa được thông báo như thể việc thất lạc đã có kết luận cuối cùng.
- Không tự hủy các kiện khác hoặc xóa số tiền đã thu hợp lệ.

### 2.2. Kiện đã kết luận thất lạc

**Kiện đã kết luận thất lạc** là kiện có hồ sơ sự cố đã hoàn thành các bước xác minh bắt buộc, có đề nghị kết luận, được vai trò có thẩm quyền phê duyệt và ghi nhận rõ phạm vi kết luận.

Bộ điều kiện kết luận thường gồm:

1. Xác định đúng mã kiện, vận đơn và phạm vi hàng hóa bị ảnh hưởng.
2. Xác minh các lần bàn giao liên quan và điểm cuối cùng có chứng cứ giữ kiện đủ tin cậy.
3. Hoàn tất danh sách tìm kiếm bắt buộc theo chính sách áp dụng hoặc có ngoại lệ được phê duyệt rõ ràng.
4. Xử lý các dữ liệu có thể đến muộn, mâu thuẫn hoặc chưa đồng bộ; không để một bằng chứng quyết định còn treo mà không có cách xử lý.
5. Đáp ứng điều kiện thời hạn nếu loại sự cố đó có thời hạn tối thiểu.
6. Có người đề nghị, người quyết định, thời điểm, lý do, phiên bản chính sách và bộ chứng cứ đi kèm.

Việc hết thời hạn truy tìm có thể làm hồ sơ **đủ điều kiện trình kết luận**, không tự biến hồ sơ thành “đã kết luận thất lạc”. Nếu doanh nghiệp cho phép kết luận theo ngoại lệ trước thời hạn hoặc khi một điểm chưa phản hồi, ngoại lệ đó cần điều kiện, cấp duyệt và lý do riêng. Không dùng một nút “xác nhận” không lưu căn cứ.

### 2.3. Bảng so sánh dùng khi chốt yêu cầu

| Khía cạnh | Chưa tìm thấy | Đã kết luận thất lạc |
|---|---|---|
| Bản chất | Sự cố đang xác minh vị trí | Kết luận nghiệp vụ đã được phê duyệt |
| Tình trạng chứng cứ | Có thể còn thiếu hoặc đang mâu thuẫn | Đã xử lý theo bộ điều kiện kết luận hoặc ngoại lệ hợp lệ |
| Thời hạn | Có hạn cho tác vụ và mốc rà soát | Lưu thời điểm kết luận; có luồng phát hiện lại |
| Người chịu trách nhiệm xử lý | Chủ hồ sơ điều phối truy tìm | Người phê duyệt kết luận và đơn vị xử lý tiếp theo |
| Thông tin cho khách hàng | Đang xác minh/truy tìm, nêu mốc cập nhật | Đã kết luận theo hồ sơ, nêu bước xử lý tiếp theo đã được xác nhận |
| Tác động tài chính | Cần khoanh vùng số tiền, chưa mặc định phát sinh khoản chi | Có thể kích hoạt hồ sơ xem xét tài chính theo chính sách; không đồng nghĩa đã chi tiền |
| Nếu tìm thấy kiện | Kết thúc truy tìm sau xác minh | Mở xử lý tìm lại sau kết luận; không xóa kết luận cũ |

## 3. Chứng cứ nào cho biết điều gì?

### 3.1. Đọc chứng cứ theo câu hỏi nghiệp vụ

| Nguồn | Có thể giúp xác định | Không tự chứng minh |
|---|---|---|
| Quét mã xuất kho | Mã kiện đã được ghi nhận trong thao tác xuất | Kiện đã lên đúng xe hoặc bên nhận đã thực nhận, nếu luồng quét không gắn với xác nhận đó |
| Quét mã nhận kho | Có thao tác nhận mã tại một điểm | Vị trí hiện tại nếu sau đó đã có di chuyển; việc nhận vật lý nếu thao tác chỉ quét trước danh sách |
| Bảng kê/chứng từ bàn giao | Phạm vi giao nhận và bên xác nhận | Từng kiện đã được thực nhận nếu chứng từ chỉ xác nhận tổng số hoặc bao ngoài |
| Kiểm đếm và biên bản chênh lệch | Sai lệch giữa số lượng thực tế và chứng từ tại thời điểm kiểm | Chính xác mã kiện thiếu nếu mới biết thiếu một kiện trên tổng số |
| Nhật ký thiết bị và đồng bộ | Thiết bị có dữ liệu chưa gửi, bản ghi lỗi, thời điểm gửi lại | Kiện đang còn tại vị trí quét cũ |
| Bằng chứng giao hàng | Kết quả giao, người nhận, thời điểm và phạm vi kiện nếu thu thập đủ | Mọi kiện của đơn đã giao, nếu bằng chứng chỉ đề cập một phần |
| Bảng kê COD | Khoản phải thu, đã thu, đã nộp và chênh lệch theo phạm vi được đối soát | Kiện còn hay mất chỉ từ việc tiền chưa được nộp |

Một ảnh kiện nằm trên kệ cần gắn mã kiện, thời điểm và điểm tác nghiệp có thể xác minh. Ảnh cũ hoặc ảnh không nhận diện được mã chỉ là đầu mối. Chứng cứ cần được xem trong ngữ cảnh quy trình tạo ra nó, không xếp “có quét” thành sự thật tuyệt đối.

### 3.2. Xác nhận bàn giao theo từng kiện hay theo bao/chuyến

Giả sử điểm gửi ghi 20 kiện, điểm nhận ký nhận một bao còn niêm phong nhưng chưa mở kiểm. Không thể tự gán cho cả 20 kiện một sự kiện “đã kiểm đủ từng kiện”. Khi mở bao chỉ thấy 19 kiện, cần phân biệt:

- Bên nhận đã nhận **bao** vào thời điểm nào.
- Việc kiểm đếm **từng kiện** diễn ra khi nào và có chứng cứ gì.
- Kiện thứ 20 có được xác nhận thực sự nằm trong bao tại đầu gửi hay chỉ có trong bảng kê.
- Chênh lệch là thiếu số lượng hay đã xác định được chính xác mã kiện thiếu.

Nếu mới biết thiếu một kiện nhưng chưa biết mã nào, mở hồ sơ chênh lệch của bàn giao và danh sách ứng viên cần đối soát. Chưa kết luận một mã bất kỳ bị thất lạc để làm cho tổng số khớp nhau.

### 3.3. “Điểm giữ kiện cuối cùng” không tự động là “bên gây mất”

Cần lưu tách:

- Điểm cuối có chứng cứ xác nhận giữ kiện.
- Đơn vị được giao chủ trì truy tìm.
- Bên gửi và bên nhận đang có chênh lệch bàn giao.
- Kết quả xem xét trách nhiệm, nếu đã có quyết định riêng.

Việc kho A chủ trì vì là điểm quét gần nhất không đồng nghĩa kho A đã thừa nhận lỗi hay phải thanh toán. Gộp bốn thông tin này vào một trường “đơn vị làm mất” dễ làm sai báo cáo và gây tranh chấp vận hành.

## 4. Thiết kế luồng trạng thái có điểm kiểm soát

Không nhất thiết phải có một trạng thái duy nhất bao trùm mọi thứ. Nên tách ít nhất trạng thái hồ sơ sự cố khỏi trạng thái hành trình của kiện và trạng thái đối soát tiền.

Ví dụ, một kiện có thể đồng thời mang:

- Hành trình cuối đã xác nhận: `Đã xuất kho trung chuyển`.
- Hồ sơ sự cố: `Đang truy tìm`.
- Tài chính: `Chưa phát sinh thu COD cho kiện này`.

Không đổi hành trình thành “đã giao” chỉ vì bảng kê có tiền. Cũng không đổi thành “đã mất” chỉ vì tiền chưa được nộp.

### 4.1. Luồng hồ sơ sự cố minh họa

```mermaid
flowchart TD
    A["Phát hiện sai lệch"] --> B["Xác minh ban đầu"]
    B -->|"Không có thiếu kiện"| C["Đóng cảnh báo, lưu lý do"]
    B -->|"Đủ dấu hiệu mở hồ sơ"| D["Đang truy tìm"]
    D -->|"Xác minh đúng kiện và vị trí hiện tại"| E["Tìm thấy trước kết luận"]
    D -->|"Còn dữ liệu trễ hoặc mâu thuẫn"| F["Xử lý chứng cứ còn mở"]
    F --> D
    D -->|"Đủ hạn và hoàn tất điều kiện bắt buộc"| G["Đề nghị kết luận"]
    G --> H["Kiểm lại quyền và chứng cứ mới lúc duyệt"]
    H -->|"Thiếu căn cứ hoặc có phát hiện mới"| I["Trả lại và bổ sung hồ sơ"]
    I --> D
    H -->|"Đủ căn cứ và phê duyệt hợp lệ"| J["Đã kết luận thất lạc"]
    J -->|"Có đầu mối phát hiện lại"| K["Xác minh tìm lại sau kết luận"]
    K -->|"Đã xác minh đúng kiện"| L["Đối soát quyết định cũ và phương án tiếp theo"]
```

“Chờ xử lý chứng cứ mâu thuẫn” có thể là trạng thái hoặc nhãn tác vụ, tùy hệ thống. Điều quan trọng là nó chặn kết luận thông thường khi còn mâu thuẫn trọng yếu và có chủ xử lý, thay vì trở thành một nơi giữ hồ sơ vô thời hạn.

### 4.2. Bảng chuyển trạng thái tối thiểu

| Chuyển đổi | Điều kiện kiểm tra | Người/vai trò | Kết quả cần lưu |
|---|---|---|---|
| Cảnh báo → Đang truy tìm | Có kiện cụ thể và dấu hiệu đủ mở hồ sơ theo chính sách | Điều phối sự cố | Lý do mở, phạm vi, thời điểm phát hiện, tác vụ, chủ hồ sơ |
| Đang truy tìm → Tìm thấy | Xác minh đúng mã và có bằng chứng hiện tại; kiểm tình trạng kiện | Đơn vị phát hiện, chủ hồ sơ xác nhận | Nơi tìm thấy, người giữ, tình trạng, hướng xử lý tiếp |
| Đang truy tìm → Đề nghị kết luận | Đạt bộ điều kiện và không còn điểm chặn chưa được xử lý | Người lập đề nghị | Danh mục kiểm tra, bằng chứng, chính sách áp dụng |
| Đề nghị → Đã kết luận thất lạc | Đúng thẩm quyền, đúng phạm vi, điều kiện vẫn còn đúng tại lúc duyệt | Người được phân quyền duyệt | Quyết định, căn cứ, người duyệt, thời điểm |
| Đề nghị → Trả lại | Thiếu chứng cứ, sai phạm vi hoặc có phát hiện mới | Người xét duyệt | Lý do trả, tác vụ cần bổ sung, hạn cập nhật |
| Đã kết luận thất lạc → Tìm lại sau kết luận | Có phát hiện thực tế được xác minh | Chủ hồ sơ và các vai trò liên quan | Liên kết quyết định cũ, phát hiện mới, việc cần đối soát lại |

Khi trình duyệt và khi phê duyệt là hai thời điểm khác nhau, phải kiểm lại chứng cứ mới. Nếu kiện vừa được xác nhận ở kho khác, một đề nghị cũ đang mở trên màn hình không được phép kết luận thất lạc mà bỏ qua phát hiện đó.

### 4.3. Đồng hồ xử lý cần được định nghĩa rõ

Một yêu cầu “sau 36 giờ thì xử lý thất lạc” còn thiếu nhiều thông tin:

- Tính từ lúc dự kiến đến, phát hiện thiếu, mở hồ sơ hay xác nhận truy tìm?
- Là giờ liên tục hay giờ làm việc? Múi giờ nào?
- Có được tạm dừng khi chờ xác minh hay không? Ai có quyền và giới hạn thế nào?
- Tới hạn thì nhắc việc, leo thang hay cho phép trình kết luận?
- Quy định có khác theo dịch vụ, tuyến, giai đoạn lưu kho hay giao nhận không?

Không cho phép đổi mốc bắt đầu bằng cách đóng rồi mở lại cùng sự cố để báo cáo đẹp hơn. Nếu phát hiện hai hồ sơ trùng, hợp nhất liên kết xử lý nhưng vẫn giữ dấu vết phát hiện và hạn gốc theo quy tắc đã chốt.

## 5. Nhật ký quét mã: xử lý đúng dữ liệu trễ, trùng và sai thứ tự

### 5.1. Bộ thông tin cần giữ cho mỗi quan sát

Đối với một sự kiện quét hoặc bàn giao, tối thiểu cần xác định:

| Nhóm thông tin | Ví dụ |
|---|---|
| Đối tượng | Mã kiện, vận đơn liên quan, mã bao/chuyến nếu có |
| Nhận diện sự kiện | Mã sự kiện, nguồn phát sinh, mã tác vụ/bàn giao |
| Nội dung tác nghiệp | Xuất, nhận, kiểm kê, chất xe, giao, trả; không chỉ một nhãn “đã quét” |
| Thời gian | Thời điểm tác nghiệp được ghi nhận và thời điểm máy chủ nhận dữ liệu |
| Nguồn chứng cứ | Điểm tác nghiệp, thiết bị, người thực hiện theo quyền được cấp |
| Phạm vi xác nhận | Từng kiện, cả bao hay tổng số chuyến |
| Kiểm tra và hiệu chỉnh | Kết quả xác minh, bản ghi bị thay thế/đính chính, lý do và người duyệt |

Thời gian trên thiết bị có thể sai. Dữ liệu tác nghiệp đến muộn cần được kiểm tra với nhật ký đồng bộ, phiên làm việc và chứng cứ liên quan, không chỉ sắp xếp theo một dấu thời gian do thiết bị cung cấp.

### 5.2. Các tình huống dễ biến “chưa tìm thấy” thành kết luận sai

| Tình huống | Quy tắc phù hợp |
|---|---|
| Thiết bị nhận kho mất mạng | Kiểm dữ liệu chờ đồng bộ và xác nhận thực nhận; không kết luận chỉ vì máy chủ chưa có quét nhận |
| Cùng sự kiện được gửi lại nhiều lần | Nhận diện trùng để chỉ tạo một hiệu lực nghiệp vụ; giữ dấu vết gửi lại nếu cần điều tra |
| Hai lần quét khác nhau cùng mã kiện | Không xóa một lần chỉ vì cùng mã; có thể là tái kiểm hoặc dấu hiệu dùng nhầm mã |
| Quét xuất đến máy chủ sau quét nhận | Dựng lại chuỗi sự kiện đã xác minh; không kéo trạng thái hiện tại lùi về kho xuất theo thứ tự nhận dữ liệu |
| Có quét nhận tại hai kho không phù hợp lộ trình | Mở tác vụ xác minh mâu thuẫn, không tự chọn bản ghi đến sau làm đúng |
| Nhân viên quét nhầm hoặc nhập nhầm mã | Dùng đính chính có lý do và quyền hạn; không xóa lịch sử gốc để che sai lệch |
| Quét phát hiện kiện sau kết luận | Tạo luồng tìm lại sau kết luận, kiểm tính xác thực rồi phối hợp xử lý tiếp; không âm thầm xóa kết luận |

Một cơ chế chống trùng dựa trên mã sự kiện giúp tránh đếm hai lần khi gửi lại. Nhưng nó không giải quyết được mọi lỗi nghiệp vụ. Hai sự kiện khác mã vẫn có thể là cùng một thao tác bị nhập lại; ngược lại, hai lần quét cùng mã kiện có thể đều hợp lệ. BA cần xác nhận quy tắc đối soát theo loại thao tác và mã bàn giao, không yêu cầu “xóa mọi quét trùng mã kiện”.

## 6. Sản phẩm mẫu: ba kiện, một đơn, ba kết quả khác nhau

### 6.1. Dữ kiện và chính sách giả định

Đơn `DH-218`, vận đơn `VD-218` có ba kiện A, B, C như phần đầu bài. Trong ví dụ này, khách đã cho phép giao từng phần và tiền COD đã được phân bổ rõ trên yêu cầu giao:

| Kiện | COD được phép thu khi giao thành công kiện đó |
|---|---:|
| K-218-A | 300.000 đồng |
| K-218-B | 400.000 đồng |
| K-218-C | 200.000 đồng |
| Tổng | 900.000 đồng |

Không mặc định chia đều COD theo số kiện. Nếu đơn chỉ có một số COD tổng và chưa có quy tắc giao từng phần, cần làm rõ trước khi cho phép thu một phần hoặc tính “COD của kiện mất”.

Chính sách học tập của tuyến này quy định (mọi mốc giờ của ví dụ và các bài thực hành tính trong cùng múi giờ UTC+07:00):

- Khi điểm nhận xác nhận thiếu một mã kiện trong bàn giao, mở truy tìm ngay, tính thời gian từ thời điểm xác nhận thiếu đó.
- Sau tối thiểu 36 giờ liên tục, hồ sơ chỉ đủ điều kiện trình kết luận nếu đã kiểm các điểm bắt buộc, xử lý dữ liệu chờ đồng bộ và không còn chứng cứ trọng yếu chưa được làm rõ.
- Kết luận cần người có thẩm quyền duyệt. Hệ thống không tự duyệt khi đến hạn.
- Trong ví dụ không có tạm dừng đồng hồ và không áp dụng ngoại lệ kết luận sớm.

### 6.2. Diễn biến

| Thời điểm | Dữ kiện | Ý nghĩa đối với trạng thái |
|---|---|---|
| Ngày 1, 08:00 | Kho trung chuyển có thao tác xuất A, B, C trên chuyến T-17 | Đầu mối cần đối soát, chưa tự chứng minh điểm sau đã nhận đủ |
| Ngày 1, 12:00 | Kho giao xác nhận thực nhận A; xác nhận thiếu B và C sau đối soát mã. Thiết bị nhận có thông báo lỗi đồng bộ một phần | Mở hồ sơ cho B và C, đồng thời kiểm tra dữ liệu chưa gửi |
| Ngày 1, 14:00 | Nhật ký đồng bộ cho thấy C có bản ghi nhận lúc 11:40; nhân viên tìm thấy C tại ô chờ phân loại, kiểm đúng mã và tình trạng | C được xác minh tìm thấy. B vẫn đang truy tìm |
| Ngày 1, 15:00 | A được giao trong lần giao LG-A-01; bằng chứng nêu đúng kiện A và thu 300.000 đồng | Chỉ A được ghi nhận đã giao, không đóng sự cố của B |
| Ngày 1, 15:05 | Thiết bị gửi lại đúng mã sự kiện giao A hai lần | Một hiệu lực giao và một khoản thu 300.000 đồng, không phải ba lần thu |
| Ngày 2, 10:00 | Các điểm được yêu cầu đã trả kết quả tìm B; chưa thấy B | B vẫn đang truy tìm vì chưa đủ 36 giờ, không áp dụng ngoại lệ |
| Ngày 3, 00:00 | Đủ 36 giờ từ mốc xác nhận thiếu; các bước bắt buộc với B đều hoàn tất | B đủ điều kiện trình, chưa tự trở thành đã kết luận thất lạc |
| Ngày 3, 08:30 | Người có thẩm quyền kiểm lại chứng cứ mới, duyệt kết luận cho B | B được ghi nhận đã kết luận thất lạc |
| Ngày 3, 09:00 | Có khoản COD 300.000 đồng của A được đối soát, không có khoản thu của B hoặc C | Tình trạng thu tiền không thay đổi kết luận vật lý của B và không chứng minh C đã giao |

Tại ngày 3, 09:00:

- **A:** đã giao, đã thu COD 300.000 đồng, ghi nhận đối soát theo chứng từ.
- **B:** đã kết luận thất lạc; COD phân bổ cho B là 400.000 đồng nhưng chưa thu, không được ghi như tiền nhân viên đã thu bị thiếu.
- **C:** đã tìm thấy, đang chờ thực hiện bước giao tiếp theo; COD 200.000 đồng chưa thu.
- **Vận đơn:** giao một phần, có một kiện đã kết luận thất lạc và một kiện chưa giao. Không gộp thành “toàn bộ đã giao” hay “toàn bộ thất lạc”.

Đối chiếu số tiền: 900.000 = 300.000 đã thu + 400.000 chưa thu của B + 200.000 chưa thu của C. Đây là phân loại nghĩa vụ thu theo giả định của ví dụ, không phải phép tính bồi hoàn. Giá trị hàng, phí, quyền yêu cầu bồi hoàn và khoản được duyệt phải được xác định trong hồ sơ riêng theo điều khoản áp dụng.

### 6.3. Nếu B được phát hiện sau đó

Giả sử ngày 4, kho khác quét thấy B. Một bản quét đơn lẻ tạo đầu mối để xác minh, chưa đủ cho phép tự đóng mọi hồ sơ. Cần:

1. Xác minh đúng kiện B, nơi đang giữ và tình trạng hàng.
2. Ghi nhận “tìm lại sau kết luận”, liên kết với quyết định thất lạc cũ.
3. Kiểm tra đã thông báo gì, đã có yêu cầu hoàn hàng, đã gửi hàng thay thế hay đã có khoản tài chính nào được duyệt/thực hiện.
4. Xác nhận hướng tiếp tục giao hoặc hoàn theo quyền và chỉ dẫn hợp lệ; không tự giao nếu phương án xử lý đã thay đổi.
5. Điều chỉnh các hồ sơ liên quan bằng giao dịch/biên bản có dấu vết, không xóa lịch sử để giả như chưa từng kết luận.

Tìm lại không có nghĩa tự động thu hồi một khoản đã chi hoặc tự thu COD lại. Hệ thống phải chặn xử lý trùng nếu khách đã nhận hàng thay thế hoặc nghĩa vụ thanh toán đã được điều chỉnh.

### 6.4. Bộ đầu ra hoàn chỉnh để bàn giao thiết kế

Với B, hồ sơ mẫu dùng mã sự cố nội bộ `HS-218-B`, liên kết `K-218-B / VD-218 / DH-218`. Các nhãn sau là quy ước của ví dụ, không phải mã chuẩn ngành. Nhật ký nguồn, tác vụ xác minh và quyết định phải tra được từ hồ sơ, không chỉ lưu một ô trạng thái cuối.

| Thành phần đầu ra | Giá trị hoặc quy tắc đã chốt trong ví dụ |
|---|---|
| Phạm vi | Chỉ K-218-B; không bao gồm A, C hoặc toàn bộ DH-218 |
| Mở truy tìm | Ngày 1, 12:00, do kho giao xác nhận thiếu đúng mã sau đối soát |
| Chủ xử lý và bộ kiểm bắt buộc | Điều phối sự cố quản lý hồ sơ; kiểm điểm xuất, chuyến T-17, điểm nhận, dữ liệu thiết bị chờ đồng bộ và chứng cứ giao hàng liên quan. Trước lúc trình, từng tác vụ phải có kết quả và nguồn đối chiếu; còn thiếu thì giữ truy tìm |
| Điều kiện thời gian | Từ ngày 1, 12:00 đến ngày 3, 00:00 đủ 36 giờ liên tục; không tạm dừng, không kết luận sớm |
| Cổng đề nghị | Đã hoàn tất bộ kiểm, đã xử lý dữ liệu chờ đồng bộ và không còn mâu thuẫn trọng yếu; trạng thái mới là đề nghị, chưa phải đã kết luận |
| Quyết định | Vai trò được phân quyền duyệt kiểm lại dữ liệu mới và chấp thuận ngày 3, 08:30; lưu người thao tác thực tế, lý do, phiên bản chính sách học tập và danh mục chứng cứ dùng tại thời điểm duyệt |
| Kết quả vận hành | B đã kết luận thất lạc; A vẫn đã giao, C vẫn tìm thấy và chờ bước giao tiếp; VD-218 có kết quả từng phần |
| Kết quả tiền | B chưa thu 400.000 đồng; không tạo thiếu tiền đã thu, không tự chi bồi hoàn. COD 300.000 đồng của A chỉ có một hiệu lực và được đối soát riêng |
| Đầu ra cho luồng tiếp theo | Chuyển hồ sơ xem xét phương án xử lý theo quyền; nếu B xuất hiện lại thì mở nhánh tìm lại, liên kết quyết định cũ và rà soát các xử lý đã thực hiện trước khi cho giao hoặc hoàn |

**Các lựa chọn thiết kế và lý do:**

1. **Chốt theo mã kiện rồi mới tổng hợp lên vận đơn.** Vì A đã giao và C còn ở kho, một trạng thái chung kiểu “đơn mất” sẽ làm sai cả cam kết giao tiếp và số liệu vận hành.
2. **Tách mốc đủ điều kiện khỏi mốc quyết định.** Khoảng ngày 3, 00:00 đến 08:30 cho thấy hết hạn chưa phải đã duyệt; lưu hai mốc giúp kiểm chứng chậm xử lý và tránh duyệt dựa vào dữ liệu cũ.
3. **Tách nghĩa vụ COD khỏi kết luận hàng hóa.** B chưa được giao nên 400.000 đồng là chưa thu theo phân bổ, không phải thiếu tiền nhân viên đang giữ; phải dùng bảng kê thu/nộp để xác nhận loại chênh lệch thực tế.
4. **Giữ đường quay lại có kiểm soát.** Nhánh ngày 4 tìm thấy B không xóa quyết định cũ vì phương án giao thay thế, hoàn hàng hoặc xử lý tài chính có thể đã phát sinh.

Hai tiêu chí nghiệm thu đầu-cuối của bộ mẫu:

- **Given** hồ sơ B đã đủ 36 giờ nhưng còn tác vụ thiết bị chưa xác minh, **When** điều phối trình kết luận, **Then** hệ thống nêu tác vụ đang chặn và không ghi B là đã kết luận thất lạc.
- **Given** hồ sơ B đủ điều kiện và không có chứng cứ mới tại lúc duyệt, **When** vai trò hợp lệ phê duyệt lúc ngày 3, 08:30, **Then** chỉ B chuyển sang đã kết luận, quyết định gắn đủ căn cứ, A/C không bị đổi và không sinh thêm khoản thu hay khoản chi tự động.

## 7. Từ định nghĩa đến quy tắc và tiêu chí nghiệm thu

### 7.1. Quy tắc nghiệp vụ cần thể hiện rõ

**QT-01. Định danh phạm vi sự cố.** Hồ sơ truy tìm theo mã kiện phải liên kết đúng vận đơn và đơn hàng liên quan. Khi chưa xác định mã thiếu, dùng hồ sơ chênh lệch bàn giao thay vì gán thất lạc tùy ý cho một kiện.

**QT-02. Không kết luận từ im lặng dữ liệu.** Quá hạn không có quét chỉ kích hoạt cảnh báo hoặc luồng xác minh theo chính sách. Phải xử lý khả năng chưa đồng bộ và kiểm các bằng chứng khác trước khi trình kết luận.

**QT-03. Có cổng duyệt.** Kết luận thông thường chỉ được duyệt khi đủ thời hạn, đủ bước bắt buộc, đúng thẩm quyền và không có mâu thuẫn trọng yếu còn mở. Nếu có ngoại lệ được phép, phải ghi rõ ngoại lệ thay vì giả mạo checklist hoàn tất.

**QT-04. Kiểm lại ở thời điểm quyết định.** Một đề nghị đã đủ điều kiện có thể không còn hợp lệ khi xuất hiện chứng cứ mới. Yêu cầu duyệt phải bị chặn hoặc yêu cầu rà soát lại theo chính sách, không bỏ qua dữ liệu mới.

**QT-05. Hiệu lực một lần.** Gửi lại cùng sự kiện không làm tăng số lượng kiện nhận, số lần giao thành công hoặc số tiền thu. Việc gửi lại thông báo cũng không tạo thêm hồ sơ yêu cầu xử lý trùng.

**QT-06. Tách kết luận vật lý và tài chính.** Mất kiện, thiếu COD đã thu, chưa thu COD và chưa nộp tiền là các sự việc khác nhau. Kết luận một việc không tự động kết luận việc còn lại.

**QT-07. Không phá lịch sử.** Mọi đính chính kết luận phải liên kết quyết định trước, lưu người thực hiện, lý do, thời điểm và tác động đến các hồ sơ tiếp theo.

### 7.2. Các tiêu chí nghiệm thu có thể kiểm tra bằng dữ liệu

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| NT-01 | Kiện không có quét nhận nhưng điểm nhận đang có dữ liệu chờ đồng bộ; người dùng đề nghị kết luận | Không cho kết luận thông thường khi việc kiểm dữ liệu bắt buộc chưa hoàn tất; nêu cụ thể mục đang chặn |
| NT-02 | Hồ sơ đạt 36 giờ nhưng chưa có người phê duyệt trong chính sách ví dụ | Hồ sơ vẫn chưa là “đã kết luận thất lạc”; có thể tạo tác vụ trình/nhắc quá hạn theo cấu hình |
| NT-03 | Đủ chứng cứ và checklist, nhưng người duyệt không có quyền | Từ chối chuyển trạng thái, không phát sinh yêu cầu xử lý tài chính như thể đã duyệt |
| NT-04 | Gửi lại cùng mã sự kiện giao A ba lần tổng cộng | A có một kết quả giao hữu hiệu và COD đã thu là 300.000 đồng, không phải 900.000 đồng |
| NT-05 | Bản quét xuất có thời điểm tác nghiệp sớm hơn quét nhận nhưng đến máy chủ muộn hơn | Giữ nhật ký đầy đủ; không tự kéo vị trí hiện tại lùi về điểm xuất chỉ do thứ tự nhận dữ liệu |
| NT-06 | B bị kết luận thất lạc, A đã giao và C còn tại kho | Không đổi A hoặc C thành thất lạc; vận đơn thể hiện kết quả từng phần |
| NT-07 | B có COD phân bổ 400.000 đồng nhưng không có giao thành công/thu tiền | Không tạo chênh lệch “thiếu tiền đã thu 400.000 đồng”; giữ riêng phần chưa thu và xử lý nghĩa vụ thu theo quyết định phù hợp |
| NT-08 | Một chứng cứ tìm thấy được xác minh xuất hiện sau khi trình nhưng trước khi duyệt | Không duyệt dựa trên bộ dữ liệu cũ; yêu cầu đánh giá lại phạm vi và kết quả hồ sơ |
| NT-09 | Có quét nhận B sau kết luận nhưng chưa xác minh đúng kiện | Mở đầu mối xác minh; không xóa kết luận cũ và không tự cho giao tiếp |
| NT-10 | Người dùng mở lại cùng sự cố bằng hồ sơ khác để tính lại hạn | Phát hiện/liên kết hồ sơ trùng theo quy tắc, không làm mất mốc phát hiện và lịch sử xử lý gốc |

Ngoài việc kiểm trạng thái cuối, cần đối chiếu nhật ký chuyển trạng thái, chứng cứ được dùng lúc duyệt, phạm vi từng kiện và số tiền trong bảng kê COD. Một màn hình hiển thị đúng nhưng đã tạo hai khoản thu hoặc đã gửi yêu cầu xử lý trùng vẫn là lỗi nghiệp vụ.

## 8. Theo dõi vận hành mà không làm sai nghĩa số liệu

Nên có các chỉ số tách riêng:

- Số kiện đang truy tìm, phân nhóm theo tuổi hồ sơ và điểm bàn giao cần xác minh.
- Số hồ sơ quá hạn cập nhật hoặc thiếu phản hồi bắt buộc.
- Số kiện đã kết luận thất lạc trong kỳ, tính theo thời điểm quyết định đã định nghĩa.
- Tỷ lệ tìm lại trước kết luận và số kiện tìm lại sau kết luận.
- Số kết luận phải điều chỉnh vì đồng bộ trễ, quét sai hoặc thiếu chứng cứ.
- Các khoản COD chưa thu, đã thu chưa nộp hoặc lệch đối soát, báo cáo riêng với chỉ số thất lạc.

Cần công bố đơn vị đếm: kiện, hồ sơ hay vận đơn. Một hồ sơ có thể liên quan nhiều kiện; một kiện có thể có nhiều tác vụ tìm kiếm. Không đếm số tác vụ để báo thành số kiện thất lạc. Khi tính tỷ lệ phải nêu mẫu số, kỳ lấy dữ liệu và cách xử lý kiện tìm lại, tránh vừa xóa số mất kỳ trước vừa cộng một lần tìm lại kỳ này mà không có quy ước.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hết 36 giờ thì tự chuyển sang đã kết luận thất lạc | Dùng đồng hồ thay cho bằng chứng và quyền duyệt; có thể kết luận khi kiện đang chờ đồng bộ tại kho | Sai: “đủ hạn → mất”. Đúng: “đủ hạn + đủ bộ kiểm → cho trình”; kiểm lại quyền, chứng cứ mới rồi mới ghi quyết định |
| Một kiện B thiếu nên đổi cả VD-218 thành toàn bộ thất lạc | Gộp đơn, vận đơn và kiện; A đã giao có thể bị yêu cầu xử lý lại, C không còn được giao tiếp đúng luồng | Lưu trạng thái từng kiện, tổng hợp kết quả hỗn hợp; màn hình phải chỉ rõ A đã giao, B có sự cố, C còn tại kho |
| Dùng bản quét xuất đến máy chủ sau cùng làm vị trí hiện tại | Nhầm thời điểm nhận dữ liệu với thời điểm tác nghiệp; dữ liệu trễ kéo hành trình lùi và tạo truy tìm sai điểm | Giữ cả hai thời điểm, kiểm chuỗi bàn giao đã xác minh; bản xuất cũ đến muộn không phủ nhận bản nhận hợp lệ mới hơn |
| Xóa mọi lần quét cùng mã kiện như nhau | Nhầm gửi lại cùng sự kiện với hai thao tác khác nhau; mất dấu tái kiểm hoặc che khuất xung đột hai kho | Cùng mã sự kiện gửi lại chỉ có một hiệu lực; hai sự kiện khác mã vẫn được lưu và đối soát theo loại thao tác, tác vụ và chứng cứ |
| COD chưa thu của B bị đưa vào báo cáo tiền nhân viên thu thiếu | Nhầm nghĩa vụ thu với tiền đã thu và phải nộp; quy trách nhiệm tài chính sai người, sai số tiền | Tách chưa thu, đã thu, đã nộp và lệch đối soát. Với B là 400.000 đồng chưa thu; chỉ tính thiếu nộp khi có căn cứ đã thu |
| Tìm thấy sau kết luận thì xóa kết luận cũ và cho giao ngay | Không rà soát hàng thay thế, hoàn hàng hoặc khoản đã chi; dễ giao/thu COD trùng và mất dấu phê duyệt | Mở tìm lại sau kết luận, xác minh đúng kiện, liên kết quyết định cũ và chờ phương án xử lý hợp lệ trước khi tiếp tục giao |
| Gán “bên gây mất” theo điểm quét cuối hoặc ký nhận bao | Đánh đồng đầu mối tìm kiếm với kết luận trách nhiệm, hoặc nhận bao với kiểm đủ từng kiện | Lưu riêng điểm giữ cuối, chủ truy tìm, chênh lệch bàn giao và quyết định trách nhiệm; khi mới thiếu số lượng thì chưa gán mất cho một mã tùy ý |

## Bài thực hành

Mỗi bài là một ca độc lập. Chỉ dùng chính sách 36 giờ của mục 6 ở những bài nêu rõ áp dụng chính sách đó; không cộng tiền hoặc nối thời gian giữa các bài.

1. **Bài 1. Chốt phạm vi từ bảng kê và bằng chứng giao hàng.**

   Đơn `DH-610`, vận đơn `VD-610` có `K-610-A` và `K-610-B`. Khách cho giao từng phần; COD phân bổ A là 250.000 đồng, B là 350.000 đồng. Điểm nhận đã kiểm đúng mã và xác nhận thiếu B; A được giao trong lần `LG-610-A-01`, bằng chứng chỉ ghi A và thu 250.000 đồng. Sự kiện giao A có mã `EV-A-610` bị gửi lại hai lần. B chưa có giao hàng, chưa có thu tiền và chưa có quyết định thất lạc; hồ sơ B đang truy tìm theo quy tắc mở ngay khi xác nhận thiếu.

   **Yêu cầu đầu ra:** Lập bảng hai dòng theo từng kiện, gồm trạng thái hàng, kết quả giao và tiền đã thu/chưa thu; mô tả kết quả tổng hợp của vận đơn. Nêu số lần giao hữu hiệu, tổng COD đã thu và quy tắc chống trùng phải áp dụng.

2. **Bài 2. Đủ thời gian nhưng còn dữ liệu chưa đồng bộ.**

   Dùng đúng chính sách học tập ở mục 6. Một kiện `K-509` được xác nhận thiếu lúc ngày 5, 09:00. Đến ngày 6, 22:00, các điểm đã trả lời tìm kiếm nhưng còn một thiết bị nhận kho đang chờ kiểm tra bản ghi chưa đồng bộ. Người điều phối muốn kết luận ngay vì “đã hơn một ngày và không ai tìm thấy”. Ngày 7, 08:00 thiết bị đồng bộ một bản quét ghi thời điểm tác nghiệp ngày 5, 08:40. Lúc ngày 7, 08:20 kho xác minh được kiện đang nằm ở ô hàng chờ phân loại. Chưa có phê duyệt thất lạc, chưa phát sinh giao thành công hay khoản thu COD.

   **Yêu cầu đầu ra:** Trả lời bốn ý: (a) đã đủ 36 giờ lúc đề nghị chưa; (b) có được kết luận khi còn tác vụ thiết bị không; (c) bản quét muộn tự nó có đủ để đóng truy tìm không; (d) sau xác minh thực tế cần ghi những gì, có sửa thời điểm máy chủ nhận thành ngày 5 hay tạo khoản thu COD không?

3. **Bài 3. Chứng cứ mới xuất hiện trong lúc chờ duyệt.**

   Ca độc lập áp dụng chính sách 36 giờ ở mục 6. `K-771` xác nhận thiếu ngày 10, 06:00; hồ sơ hoàn tất các bước bắt buộc và được trình lúc ngày 11, 18:05. Ngày 11, 18:07, kho khác xác minh thực tế đúng kiện, còn nguyên, đang ở ô `O-9`; đây không chỉ là bản quét đơn lẻ. Ngày 11, 18:10, người có quyền bấm duyệt trên màn hình mở từ 18:05. Sau đó máy chủ nhận bản quét xuất cũ có thời điểm tác nghiệp ngày 10, 05:00. Chưa có giao thay thế hay xử lý tài chính.

   **Yêu cầu đầu ra:** Tính mốc đủ hạn; quyết định có cho phê duyệt hay không; mô tả trạng thái và dấu vết sau phát hiện. Viết hai tiêu chí Given–When–Then: một cho màn hình duyệt cũ, một cho bản quét xuất đến muộn.

4. **Bài 4. Thiết kế bộ quy tắc tổng hợp hàng và tiền khi giao một phần.**

   Đơn `DH-920`, vận đơn `VD-920` có ba kiện, được giao từng phần: A có COD 200.000 đồng, B có 500.000 đồng, C có 300.000 đồng. A đã giao, bằng chứng thu 200.000 đồng và bảng kê xác nhận nhân viên mới nộp 180.000 đồng khi đã tới hạn nộp. B đã được kết luận thất lạc hợp lệ ngày 20; chưa giao và chưa thu COD. C ở kho, chưa giao và chưa thu. Ngày 21 có một bản quét nghi là B tại kho khác, chưa xác minh mã vật lý; không có phê duyệt xử lý tài chính hay hàng thay thế nào. Không có khoản thu/nộp nào khác trong ca này.

   **Yêu cầu đầu ra:** Lập bảng phân loại từng kiện và đối chiếu tổng COD 1.000.000 đồng thành đã thu/chưa thu; xác định chênh lệch đã thu nhưng chưa nộp, không tính bồi hoàn. Viết ít nhất bốn quy tắc hoặc tiêu chí nghiệm thu bao phủ tổng hợp vận đơn, lệch tiền A, bản quét nghi là B và điều kiện tiếp tục giao B nếu được xác minh tìm lại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1.** Bảng đúng có A: đã giao trong LG-610-A-01, đã thu 250.000 đồng, chưa thu 0 đồng theo phân bổ; B: đang truy tìm, chưa giao, đã thu 0 đồng, chưa thu 350.000 đồng. VD-610 là giao một phần và có B đang truy tìm, không phải toàn bộ thất lạc. Có một kết quả giao hữu hiệu và tổng thu 250.000 đồng. Cả ba lượt gửi EV-A-610 là cùng sự kiện nên chỉ có một hiệu lực; không nhân số lần giao hoặc tiền thu theo lượt đồng bộ. Không suy ra đã nộp tiền chỉ từ bằng chứng thu.
2. **Bài 2.** (a) Từ ngày 5, 09:00 đến ngày 6, 22:00 là **37 giờ**, đã đạt điều kiện thời gian nhưng chưa đủ điều kiện chứng cứ. (b) Không kết luận thông thường vì bước kiểm dữ liệu chưa đồng bộ còn mở; bài không cho ngoại lệ bỏ qua bước này. (c) Bản quét là đầu mối, có thể sai mã, sai thời gian hoặc phản ánh vị trí cũ; phải xác minh đúng kiện và nơi đang giữ, ở đây đã hoàn tất lúc ngày 7, 08:20. (d) Ghi tìm thấy trước kết luận, tình trạng kiện, điểm giữ hiện tại và kế hoạch giao/điều chuyển phù hợp. Giữ thời điểm tác nghiệp ngày 5, 08:40 và thời điểm máy chủ nhận ngày 7, 08:00 thành hai trường riêng; không sửa lịch sử nhận dữ liệu cho như không bị trễ. Không tạo khoản thu COD chỉ vì đã tìm thấy kiện.
3. **Bài 3.** Mốc đủ 36 giờ là ngày 11, **18:00**, nên lúc trình 18:05 đã đủ thời gian. Tuy vậy, không cho duyệt kết luận thất lạc lúc 18:10 vì chứng cứ xác minh 18:07 đã làm đề nghị cũ không còn đúng. Lưu đề nghị đã trả/rút theo quyền, lý do có phát hiện mới, liên kết chứng cứ và kết quả tìm thấy trước kết luận; giữ điểm hiện tại O-9 và xác định bước chuyển tiếp. Không tạo lịch sử “đã kết luận rồi tìm lại” vì chưa có quyết định hợp lệ. Tiêu chí 1: **Given** đề nghị cũ đang mở và kiện đã được xác minh tìm thấy, **When** người có quyền bấm duyệt, **Then** chặn kết luận dựa trên bộ dữ liệu cũ, nêu phát hiện mới và yêu cầu rà soát lại. Tiêu chí 2: **Given** vị trí O-9 đã được xác minh ngày 11, **When** nhận bản quét xuất có thời điểm tác nghiệp ngày 10, 05:00, **Then** lưu cả thời điểm tác nghiệp/nhận và không kéo vị trí hiện tại lùi theo thứ tự dữ liệu đến.
4. **Bài 4.** A đã giao/thu 200.000 đồng/nộp 180.000 đồng, thiếu nộp theo đối soát **20.000 đồng**; đây là chênh lệch tiền cần xử lý riêng, không tự kết luận mất kiện hay quy kết gian lận. B đã kết luận thất lạc, chưa thu 500.000 đồng, có đầu mối tìm lại chưa xác minh. C ở kho, chưa thu 300.000 đồng. Tổng **1.000.000 = 200.000 đã thu + 800.000 chưa thu**; phần 200.000 đã thu được tách tiếp thành 180.000 đã nộp và 20.000 chưa nộp theo dữ kiện. Không cộng 20.000 vào 800.000 để gọi chung “COD chưa thu”. Bốn tiêu chí: (i) Khi tổng hợp VD-920, phải hiện giao một phần với B có kết luận và C chưa giao, không đổi A/C theo B. (ii) Khi đối soát thu/nộp của A, tạo chênh lệch 20.000 đồng gắn chứng từ, chủ xử lý và hạn rà soát; không sửa trạng thái giao A để làm khớp tiền. (iii) Khi nhận bản quét nghi là B, mở tác vụ xác minh, giữ kết luận cũ, không tự tạo kết quả tìm thấy hay khoản thu. (iv) Nếu xác minh đúng B, ghi tìm lại sau kết luận liên kết quyết định ngày 20, rà soát thông báo và phương án xử lý hiện hành, chỉ cho giao/hoàn theo chỉ dẫn hợp lệ và quy tắc COD đã được xác nhận; việc tìm lại không tự là giao thành công hay thu tiền. Không tính bồi hoàn từ COD vì không có dữ kiện giá trị và quyết định bồi hoàn.

</details>

## Câu hỏi tự kiểm tra

1. “Kiện chưa tìm thấy” khác “kiện đã kết luận thất lạc” ở điều kiện nào ngoài số giờ đã trôi qua?
2. Tại sao ký nhận một bao còn niêm phong không tự chứng minh đã kiểm đủ từng mã kiện trong bao?
3. Hai bản ghi cùng mã kiện nhưng khác mã sự kiện có luôn là bản gửi lại cần loại bỏ không? Cần kiểm thêm gì?
4. Vì sao điểm giữ kiện cuối cùng, đơn vị chủ trì truy tìm và bên chịu trách nhiệm không nên dùng chung một trường?
5. Điều gì xảy ra với lịch sử nếu kiện được xác minh tìm lại sau khi đã có kết luận? Có được tự động giao tiếp và thu COD không?
6. Khi COD chưa nộp đủ nhưng có bằng chứng giao đúng kiện, vì sao không được đổi kiện thành thất lạc để phản ánh chênh lệch tiền?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. “Chưa tìm thấy” là sự cố đang xác minh vị trí; “đã kết luận thất lạc” cần hồ sơ đủ điều kiện hoặc ngoại lệ hợp lệ và quyết định đúng thẩm quyền. Vì thế hết hạn chỉ có thể cho phép trình, không thay thế phê duyệt.
2. Phạm vi xác nhận đang là bao và tình trạng niêm phong, chưa phải từng kiện bên trong. Phải đối chiếu bước đóng bao, danh sách mã và kết quả mở kiểm; nếu chưa biết mã thiếu thì mở chênh lệch bàn giao, không chọn một mã bất kỳ để ghi mất.
3. Không. Có thể là hai lần kiểm hợp lệ, nhập lại cùng thao tác hoặc quét sai ở hai điểm. Cần kiểm loại thao tác, mã tác vụ/bàn giao, thời gian, nơi quét và chứng cứ vật lý; chống gửi lại theo mã sự kiện không thay thế xác minh nghiệp vụ.
4. Ba trường trả lời ba câu hỏi khác nhau: đã biết kiện ở đâu, ai điều phối tìm và ai chịu trách nhiệm theo kết luận riêng. Gộp chúng làm người đọc báo cáo hiểu nhầm rằng phân công tìm kiếm đã là quy trách nhiệm.
5. Giữ quyết định cũ và thêm phát hiện đã xác minh theo luồng tìm lại sau kết luận. Phải rà soát giao thay thế, hoàn hàng, thông báo và các xử lý tài chính liên quan trước khi chọn hướng tiếp theo; nếu tự giao/thu có thể làm trùng hàng hoặc nghĩa vụ thanh toán.
6. Chênh lệch đang nằm giữa tiền đã thu và đã nộp, không phải bằng chứng mất vật lý. Giữ giao thành công theo chứng cứ, tạo tác vụ đối soát tiền và xác minh trách nhiệm riêng để không phá lịch sử hàng hóa hay đếm sai số kiện thất lạc.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được đơn hàng, kiện, vận đơn và lần giao; quyết định thất lạc chỉ gắn đúng phạm vi mã kiện đã xác định.
- [ ] Quy tắc mở cảnh báo và mở truy tìm nêu rõ dấu hiệu nào cần xác minh trước, dấu hiệu nào cho mở ngay.
- [ ] Mỗi hồ sơ truy tìm có chủ xử lý, tác vụ, nguồn chứng cứ và mốc cập nhật tiếp theo có thể kiểm tra.
- [ ] Thời điểm bắt đầu, loại giờ, múi giờ và quy tắc tạm dừng đồng hồ đã được chốt; hết hạn không tự thành kết luận.
- [ ] Cổng đề nghị/duyệt kiểm đủ bộ tìm kiếm, dữ liệu chưa đồng bộ, mâu thuẫn còn mở và quyền của người thao tác.
- [ ] Chứng cứ mới sau trình nhưng trước duyệt được kiểm lại; màn hình cũ không bỏ qua kết quả tìm thấy đã xác minh.
- [ ] Bản gửi lại cùng sự kiện chỉ tạo một hiệu lực giao/thu; hai sự kiện khác mã vẫn được lưu để xác minh khi cần.
- [ ] Quét sai thứ tự hoặc thiết bị mất mạng không tự kéo vị trí lùi; hai thời điểm tác nghiệp và máy chủ nhận được giữ riêng.
- [ ] Giao một phần có bằng chứng theo từng kiện và quy tắc COD hợp lệ; không tự chia đều tiền hoặc đổi toàn vận đơn thành mất.
- [ ] Đối soát tách chưa thu, đã thu, đã nộp và chênh lệch; số COD chưa thu không tự dùng làm khoản thiếu nộp hoặc bồi hoàn.
- [ ] Tìm lại sau kết luận liên kết quyết định cũ, không xóa lịch sử và chỉ cho giao/hoàn khi phương án tiếp theo đã được xác nhận.
- [ ] Báo cáo nêu đơn vị đếm, thời điểm ghi nhận kết luận, mẫu số tỷ lệ và cách phản ánh tìm lại; không đếm tác vụ thành số kiện.

## Ghi nhớ

**“Chưa tìm thấy” mô tả sự cố đang cần xác minh; “đã kết luận thất lạc” mô tả một quyết định có căn cứ và thẩm quyền.** Mô hình tốt giúp đẩy nhanh truy tìm, bảo toàn dấu vết bàn giao và xử lý đúng phần hàng, phần tiền bị ảnh hưởng, thay vì biến một khoảng trống dữ liệu thành kết luận mất hàng.

## Tài liệu tham khảo

1. [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent). Tra cứu ngữ nghĩa thời điểm ghi nhận sự kiện và vị trí nghiệp vụ để phân biệt một quan sát với vị trí hiện tại; không dùng chuẩn dữ liệu để tự suy ra thẩm quyền kết luận thất lạc.
2. [FedEx — My package status has remained the same for some time](https://www.fedex.com/en-vn/customer-support/faq/receiving/tracking-questions/no-update-to-my-package.html). Tham khảo ví dụ chính thức về việc hành trình có thể không đổi trạng thái trong lúc đang vận chuyển, hỗ trợ phân biệt khoảng trống cập nhật với kết luận mất kiện.
3. [UPU — Convention Manual, bản tháng 3/2025](https://www.upu.int/UPU/media/upu/files/aboutUpu/acts/06-manualsInThreeVolumes/actInThreeVolumesConventionManual202503En.pdf). Tra cứu các mục về inquiries, liability và possible recovery khi bưu gửi được tìm thấy sau xử lý bồi thường, làm rõ nhu cầu giữ lịch sử và luồng phát hiện lại.

Các nguồn trên cung cấp ngữ nghĩa sự kiện hoặc ví dụ quy trình trong phạm vi dịch vụ của từng tổ chức. Bộ quy tắc 36 giờ, phân quyền và phân bổ COD của bài là giả định học tập; không được coi là thời hạn, trách nhiệm hay chính sách bồi hoàn chung cho mọi doanh nghiệp logistics.
