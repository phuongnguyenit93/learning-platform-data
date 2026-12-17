# Chuyển hồ sơ đến đơn vị đang giữ hàng hoặc giữ bằng chứng liên quan

> **Trọng tâm bài học:** Định tuyến từng câu hỏi tra soát tới đơn vị có thể kiểm kê hàng hoặc cung cấp bằng chứng đúng phạm vi, thay vì chuyển theo dòng trạng thái vận đơn mới nhất. **Nguyên tắc cốt lõi:** Tách trách nhiệm theo dõi hồ sơ khỏi trách nhiệm giữ hàng, giữ POD và đối soát COD; chỉ ghi nhận bàn giao xử lý khi có xác nhận nhận việc và đầu ra kiểm chứng được.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao để chốt đúng phạm vi một nhiệm vụ xác minh.
- Xác định đơn vị cần kiểm kê và đơn vị giữ bằng chứng từ nhật ký quét, bảng kê bàn giao và POD.
- Thiết kế gói chuyển có căn cứ, đầu mối, phiên bản, thời hạn nhận việc và tiêu chí nghiệm thu cụ thể.
- Xử lý quét trùng, dữ liệu sai thứ tự, mất kết nối và đề nghị định tuyến lại mà không làm mất trách nhiệm theo dõi.
- Đối chiếu COD theo phạm vi giao một phần và tách nhánh tiền khỏi nhánh tìm hàng trước khi tổng hợp hồ sơ.

Một hồ sơ tra soát không nên được chuyển tới đơn vị có tên ở dòng trạng thái mới nhất rồi coi như đã bàn giao xong. Đơn vị đó có thể chỉ vừa đồng bộ một lô quét cũ, đang giữ tiền nhưng không giữ hàng, hoặc có quyền xem trạng thái nhưng không có bản gốc bằng chứng giao hàng. Chuyển đúng hồ sơ là giao một yêu cầu có thể thực hiện được cho đúng đơn vị, kèm căn cứ, phạm vi, thời hạn và xác nhận tiếp nhận.

Bài học tập trung vào cách phân tích nghiệp vụ chuyển hồ sơ trong mạng lưới logistics: xác định đơn vị cần xử lý, tách việc tìm hàng khỏi việc cung cấp bằng chứng, kiểm soát bàn giao trách nhiệm xử lý và thiết kế tiêu chí nghiệm thu. Các tình huống dùng hàng hóa thông thường. Tên đơn vị, mã hồ sơ, thời hạn và chính sách trong bài đều là giả định để học tập, không phải quy định pháp lý hay cam kết của một hãng vận chuyển.

## 1. Chuyển hồ sơ để đạt kết quả gì?

Khi người gửi báo thiếu kiện hoặc người nhận phủ nhận đã nhận hàng, bộ phận tiếp nhận thường không trực tiếp kiểm kê tại kho, mở nhật ký của thiết bị giao hàng hay đối chiếu tiền tại quỹ. Họ cần phối hợp với những đơn vị thực sự có hàng, dữ liệu hoặc thẩm quyền xác minh.

Một lần chuyển thành công phải trả lời được năm câu hỏi:

1. Đang yêu cầu xác minh vật gì, sự kiện nào và phạm vi thời gian nào?
2. Đơn vị nào đang giữ hàng; đơn vị nào có bằng chứng về đoạn hành trình đang tranh chấp?
3. Ai là đầu mối chịu trách nhiệm giữ cho hồ sơ đi đến kết luận, kể cả khi nhiều đơn vị cùng tham gia?
4. Đơn vị nhận phải trả lại kết quả cụ thể gì và vào lúc nào?
5. Hệ thống dựa vào dấu hiệu nào để biết đơn vị nhận đã nhận việc, đã trả lời đủ hay cần bổ sung?

Phải tách ba kết quả khác nhau:

- **Định tuyến đúng:** tìm được đơn vị phù hợp để xác minh một câu hỏi.
- **Xác minh đủ:** nhận được bằng chứng có thể gắn với đúng đối tượng và sự kiện.
- **Kết luận khiếu nại:** áp dụng chính sách, hợp đồng và thẩm quyền giải quyết lên các sự kiện đã xác minh.

Bàn giao hồ sơ không đồng nghĩa thừa nhận trách nhiệm bồi thường. Một kho nhận việc kiểm kê không vì vậy trở thành bên có lỗi. Một bưu cục cung cấp POD cũng chưa đủ để kết luận mọi kiện trong đơn hàng đã giao xong.

## 2. Định danh đúng trước khi chọn nơi nhận

### 2.1. Không dùng một mã thay cho tất cả đối tượng

| Đối tượng | Ý nghĩa trong tra soát | Ví dụ câu hỏi cần định tuyến |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu thực hiện của khách; có thể tách thành nhiều kiện, nhiều vận đơn | Đơn này thiếu mặt hàng nào so với yêu cầu? |
| Kiện hàng | Đơn vị vật lý được đóng gói và nhận diện trong luồng kho, trung chuyển, giao nhận | Kiện K03 đang ở đâu, đã được kiểm đếm tại điểm nào? |
| Vận đơn | Chứng từ hoặc mã nghiệp vụ vận chuyển; quan hệ với đơn hàng, kiện hàng tùy mô hình | Những kiện nào thuộc phạm vi vận chuyển của vận đơn này? |
| Lần giao | Một lượt thực hiện giao có mã riêng, thời gian và kết quả riêng | POD này thuộc lần giao A01 hay A02? |
| Hồ sơ tra soát | Tập hợp vấn đề cần xác minh và các nhiệm vụ liên quan | Ai đang theo dõi vấn đề thiếu K03? |
| Nhiệm vụ xác minh | Một phần việc giao cho đơn vị cụ thể trong hồ sơ | Kho B kiểm kê K03; bưu cục C cung cấp bảng kê nhận hàng |

Không mặc định một vận đơn luôn bằng một kiện. Hệ thống cần lưu được quan hệ thực tế đang áp dụng. Nếu nghiệp vụ chỉ cho giao nguyên kiện, không được dùng một ảnh hàng đã giao để suy ra từng món bên trong đã được người nhận xác nhận. Nếu có giao từng phần trong kiện, phải có định danh dòng hàng, số lượng và chính sách cho phép tương ứng.

### 2.2. Khóa phạm vi câu hỏi, không khóa cứng kết luận

Ví dụ tiếp nhận: “Đơn O17 chưa nhận đủ ba kiện”. Sau khi tra cứu quan hệ, phạm vi ban đầu có thể là:

- O17 gồm K01, K02, K03, cùng thuộc vận đơn W17 trong ví dụ này.
- Lần giao A01 ghi nhận K01 và K02; K03 chưa có POD tương ứng.
- Vấn đề cần xác minh là vị trí K03 và vì sao thiếu kiện, không phải hủy kết quả giao của K01, K02.
- Nếu xuất hiện chênh lệch COD, tạo nhánh xác minh tiền liên quan; không tự quy đổi số tiền chênh thành số kiện thiếu.

Bộ phận tiếp nhận cần ghi cả phản ánh của khách và dữ liệu hệ thống đang mâu thuẫn. Không chỉnh phản ánh thành “giao thất bại” chỉ để khớp với một lựa chọn có sẵn trên màn hình.

## 3. Bốn vai trò dễ bị nhầm lẫn

| Vai trò | Trách nhiệm chính | Không tự động có nghĩa là |
|---|---|---|
| Đầu mối hồ sơ | Theo dõi tiến độ, tổng hợp các nhánh, yêu cầu bổ sung và thông tin lại theo thẩm quyền | Đang giữ hàng hoặc được quyền quyết định bồi thường |
| Đơn vị giữ hàng | Có quyền kiểm kê, bảo quản hoặc xác nhận tồn thực tế tại vị trí của mình | Là bên làm mất hoặc làm hỏng hàng |
| Đơn vị giữ bằng chứng | Quản lý nguồn dữ liệu, chứng từ, thiết bị hoặc bản ghi cần xác minh | Hiện còn giữ hàng |
| Cấp điều phối/escalation | Tháo gỡ tranh chấp nơi nhận, thiếu phản hồi, thiếu quyền truy cập | Được sửa lịch sử để làm hết mâu thuẫn |

Trong ví dụ, bộ phận tra soát trung tâm là đầu mối hồ sơ. Kho B có thể cần tìm kiện trong vùng xuất hàng. Bưu cục C giữ bảng kê nhập tuyến. Quản lý giao nhận giữ bằng chứng của lần giao A01. Bộ phận đối soát COD giữ dữ liệu tiền thu, tiền nộp và phân bổ theo vận đơn. Những vai trò này có thể thuộc cùng tổ chức nhưng vẫn cần tách rõ trách nhiệm.

**Nguyên tắc liên tục trách nhiệm:** một hồ sơ luôn có một đầu mối đang hiệu lực. Khi mới gửi yêu cầu đổi đầu mối mà nơi nhận chưa chấp nhận, đầu mối cũ vẫn chịu trách nhiệm theo dõi. Các nhiệm vụ song song không làm hồ sơ mất chủ.

## 4. Xác định nơi giữ hàng bằng chuỗi bàn giao

### 4.1. Dòng trạng thái cuối không phải bằng chứng duy nhất

Để chọn nơi cần kiểm kê, phải đặt các nguồn cạnh nhau:

- Nhật ký quét: mã kiện, loại thao tác, địa điểm, người hoặc thiết bị thực hiện, thời điểm nghiệp vụ và thời điểm hệ thống nhận.
- Bảng kê bàn giao: mã chuyến hoặc lô, danh sách kiện, số lượng, bên giao, bên nhận, thời điểm xác nhận và chênh lệch.
- Quan hệ kiện với bao, lồng, pallet hoặc chuyến: phải đúng khoảng thời gian có hiệu lực.
- Kết quả kiểm đếm thực tế: vị trí, thời điểm, người kiểm, mã kiện quan sát được và ngoại lệ.
- Nhiệm vụ vận hành còn mở: đang dỡ hàng, cách ly hàng sai tuyến, chờ phân loại hoặc chờ hoàn.

Một quét “xuất kho” chứng minh đã có thao tác quét theo loại đó, chưa tự chứng minh bên nhận đã nhận đủ. Một quét trên bao chứa chỉ bao phủ các kiện con nếu có quan hệ đóng bao hợp lệ tại lúc quét và quy tắc suy diễn đã được phê duyệt. Không suy từ danh sách đóng bao được sửa sau đó mà bỏ qua lịch sử.

### 4.2. Phân biệt vị trí xác nhận và vị trí cần xác minh

Nên trình bày riêng:

- **Điểm có xác nhận bàn giao cuối cùng:** điểm cuối trong chuỗi có căn cứ phù hợp theo quy tắc nghiệp vụ.
- **Điểm nghi ngờ hiện tại:** điểm có dấu hiệu mới nhưng chưa đủ xác nhận.
- **Khoảng hở bàn giao:** đoạn có xuất nhưng thiếu nhận, thiếu kiện hoặc hai bên ghi khác nhau.

Khi chưa đủ dữ kiện, kết quả là “chưa xác định được nơi giữ hiện tại”, không phải chọn đại một đơn vị để lấp chỗ trống. Hệ thống vẫn có thể giao kiểm kê có mục tiêu cho hai đầu khoảng hở. Việc chọn nơi kiểm tra đầu tiên là quyết định điều phối, không phải kết luận rằng hàng chắc chắn nằm ở đó.

### 4.3. Ma trận định tuyến mẫu

| Dấu hiệu đã biết | Đơn vị nhận nhiệm vụ chính | Nhiệm vụ liên quan | Kết quả cần trả |
|---|---|---|---|
| Kiện có nhập kho hợp lệ, chưa thấy xuất hoặc bàn giao tiếp | Kho đang có lần nhập được xác nhận | Kiểm tra lệnh xuất nếu có dấu hiệu chuẩn bị xuất | Kiểm kê theo mã kiện và vị trí; xác nhận tồn hoặc chỉ ra lần bàn giao tiếp |
| Có xuất ở B nhưng C chưa xác nhận nhận kiện | B kiểm tra khâu xuất; C đồng thời kiểm tra khâu nhận | Đơn vị điều phối chuyến cung cấp bảng kê, ngoại lệ bàn giao | Hai đầu xác nhận cùng một kiện, chuyến và khoảng thời gian; nêu chênh lệch còn lại |
| Kiện được ghi giao nhưng người nhận phủ nhận | Đơn vị quản lý lần giao đó | Đơn vị quản lý kho POD cấp bằng chứng theo quyền | POD gắn đúng kiện, đúng lần giao; kết quả xác minh mâu thuẫn |
| Giao một phần, còn một kiện chưa rõ vị trí | Đơn vị tại khoảng hở của kiện chưa giao | Đơn vị giao cung cấp phạm vi POD cho phần đã giao | Vị trí hoặc bước tìm tiếp của kiện thiếu, không phủ định phần đã giao có căn cứ |
| Tiền thu đã có nhưng thiếu tiền nộp hoặc lệch phân bổ | Đối soát COD | Đơn vị thu, đơn vị nhận tiền cung cấp chứng từ | Chênh lệch theo từng bước thu, nộp, phân bổ và nguyên nhân đã xác minh |
| Quét đến muộn làm thay đổi chuỗi hiển thị | Đơn vị vận hành tại sự kiện bị nghi ngờ | Đơn vị quản lý nhật ký hỗ trợ trích xuất nguồn | Xác định thời điểm thực hiện, tính trùng và tác động đến nhận định nơi giữ hàng |
| Khách có ảnh hoặc chứng từ mà mạng lưới chưa có | Đầu mối hồ sơ xin bổ sung qua kênh được phép | Đơn vị nghiệp vụ đánh giá nội dung trong phạm vi cần thiết | Bản chứng cứ liên quan, nguồn cung cấp và nội dung cần đối chiếu |

Một đơn vị có thể nhận nhiều nhiệm vụ nhưng mỗi nhiệm vụ phải chỉ ra câu hỏi và đầu ra riêng. Không chuyển cả hồ sơ sang đội kỹ thuật chỉ vì có lỗi đồng bộ; việc kiểm kê và bảo quản hàng vẫn do đơn vị vận hành thực hiện.

## 5. Xác định nơi giữ bằng chứng theo câu hỏi cần trả lời

Không phải bằng chứng nào cũng nằm ở đơn vị có hàng. Hàng có thể đã về kho hoàn, trong khi tranh chấp liên quan tới một lần giao trước đó.

| Câu hỏi xác minh | Nguồn bằng chứng phù hợp | Đơn vị có thể giữ nguồn |
|---|---|---|
| Có bàn giao đúng kiện trong chuyến T17 không? | Bảng kê giao nhận, danh sách quét theo kiện, biên bản chênh lệch | Kho xuất, kho nhận, điều phối chuyến |
| K03 có nằm trong lần giao A01 không? | Danh sách kiện của lần giao, POD và ngoại lệ giao một phần | Đơn vị giao nhận, đơn vị quản lý POD |
| Quét này xảy ra trước hay sau lần bàn giao? | Nhật ký gốc, thời điểm nghiệp vụ, thời điểm đồng bộ, thông tin lô thiết bị | Đơn vị vận hành và đơn vị quản lý nguồn nhật ký |
| Đã thu bao nhiêu và đã nộp bao nhiêu? | Chứng từ thu, bảng kê nộp tiền, biên nhận quỹ, dữ liệu phân bổ | Đơn vị thu và đối soát COD |
| Hư hỏng được quan sát từ điểm nào? | Biên bản tình trạng hàng ở các lần bàn giao liên quan | Các bên bàn giao trong đoạn nghi vấn |

Một POD phải chỉ được dùng trong phạm vi nó thực sự xác nhận. POD của A01 gồm K01 và K02 không trả lời được việc K03 đã giao hay chưa. Chứng từ thu COD cũng không thay thế POD. Ngược lại, POD không chứng minh rằng tiền đã về tài khoản người gửi.

Nếu bằng chứng không còn trong thời hạn lưu trữ hoặc nguồn bị lỗi, đơn vị nhận phải trả lời rõ “không có/không truy xuất được”, thời điểm kiểm tra, phạm vi đã tìm và nguồn thay thế có thể dùng. Không được tạo lại một chứng từ rồi trình bày như bản gốc được lập tại thời điểm giao.

## 6. Gói chuyển hồ sơ tối thiểu

Một yêu cầu “nhờ kiểm tra giúp” không đủ để nhận việc hoặc đánh giá kết quả. Gói chuyển cần có những trường sau, có thể hiển thị khác nhau theo vai trò:

| Nhóm | Nội dung bắt buộc hoặc có điều kiện |
|---|---|
| Định danh | Mã hồ sơ, mã nhiệm vụ, loại vấn đề, mã đơn hàng/vận đơn/kiện/lần giao liên quan |
| Phạm vi | Kiện hoặc dòng hàng cần xác minh, đoạn hành trình, thời gian cần tìm; nêu rõ phần không thuộc yêu cầu |
| Căn cứ định tuyến | Sự kiện, bảng kê, xác nhận bàn giao hoặc bằng chứng làm cơ sở chọn đơn vị nhận |
| Nội dung yêu cầu | Câu hỏi cụ thể, hành động kiểm tra, đầu ra mong đợi và điều kiện được coi là đủ |
| Điều phối | Đầu mối hồ sơ, đơn vị nhận, người hoặc hàng đợi nhận, mức ưu tiên có căn cứ |
| Thời hạn | Hạn xác nhận nhận việc, hạn phản hồi, lịch làm việc áp dụng và quy tắc escalation |
| Bằng chứng | Mã chứng cứ, nguồn, thời điểm ghi nhận, đường dẫn truy cập được phân quyền, tình trạng đã kiểm tra |
| Vết xử lý | Phiên bản yêu cầu, các lần chuyển trước, kết quả đã có, mâu thuẫn chưa giải quyết |

Không đính kèm toàn bộ lịch sử mua hàng, toàn bộ tuyến giao hoặc bảng kê chứa các khách không liên quan. Khi cần một phần bảng kê dùng chung, tạo bản trích có liên hệ tới nguồn và che dữ liệu không cần thiết. Người có quyền kiểm tra bản gốc được cấp quyền phù hợp, không dùng ảnh chụp màn hình rộng để thay cho cơ chế truy cập.

### Mẫu nhiệm vụ rõ phạm vi

> **HS17/T01 gửi Kho B**  
> Kiện cần kiểm tra: K03 của W17, thuộc O17. B có quét xuất theo chuyến T17, nhưng chưa có xác nhận nhận K03 ở C. Đề nghị kiểm kê vùng chờ xuất, đối chiếu danh sách thực giao T17 và nêu kết quả riêng cho K03.  
> Đầu ra: tìm thấy kèm vị trí và người kiểm; hoặc không tìm thấy kèm phạm vi, thời điểm đã kiểm và bằng chứng bàn giao tiếp nếu có. Không yêu cầu kết luận bồi thường. K01, K02 không thuộc nhiệm vụ này.  
> Đầu mối theo dõi: Tra soát trung tâm. Hạn nhận và hạn phản hồi hiển thị theo đồng hồ làm việc của hồ sơ.

Nếu sau đó cần thêm ảnh của vùng kiểm kê hoặc kiểm tra một chuyến khác, ghi yêu cầu bổ sung có phiên bản. Không âm thầm đổi câu hỏi ban đầu rồi đánh giá đơn vị nhận là trả lời thiếu.

## 7. Quy trình bàn giao và cơ chế không đẩy vòng

### 7.1. Luồng xử lý đề xuất

1. **Chuẩn hóa phạm vi:** đối chiếu mã, quan hệ đối tượng và loại vấn đề; kiểm tra hồ sơ trùng để liên kết thay vì mở việc lặp.
2. **Lập ảnh chụp căn cứ:** ghi các sự kiện và chứng từ dùng tại lúc quyết định định tuyến. Dữ liệu mới về sau không được làm mất căn cứ quyết định cũ.
3. **Chọn nơi nhận:** xác định nhiệm vụ chính, nhiệm vụ bằng chứng song song và người chịu trách nhiệm hồ sơ.
4. **Gửi gói chuyển:** ghi nhận mã chuyển, phiên bản và thời điểm gửi; tạo thông báo cho hàng đợi nhận.
5. **Xác nhận nhận việc:** đơn vị nhận chấp nhận hoặc phản hồi sai tuyến có lý do và căn cứ. Thông báo đã phát thành công chưa phải xác nhận nhận việc.
6. **Thực hiện xác minh:** cập nhật tiến độ, trả bằng chứng và kết quả trong phạm vi được giao; báo thiếu dữ liệu sớm.
7. **Đánh giá phản hồi:** đầu mối hồ sơ đối chiếu đầu ra với yêu cầu; chấp nhận kết quả hoặc yêu cầu bổ sung có điểm thiếu cụ thể.
8. **Hợp nhất:** tổng hợp các nhánh, ghi rõ điều còn chưa biết, chuyển người có thẩm quyền kết luận hoặc thực hiện bước tìm tiếp.

### 7.2. Trạng thái nhiệm vụ không phải trạng thái hàng

Có thể dùng các trạng thái nhiệm vụ sau:

```mermaid
flowchart TD
    A["Nháp: chốt phạm vi và căn cứ"] --> B["Đã gửi: lưu mã chuyển và hạn gốc"]
    B --> C{"Đơn vị nhận phản hồi thế nào?"}
    C -->|Chấp nhận đúng phiên bản| D["Đã nhận: lưu người và thời điểm"]
    C -->|Sai tuyến có căn cứ| E["Đề nghị định tuyến lại"]
    E --> F["Đầu mối đánh giá hoặc chuyển cấp điều phối"]
    F -->|Phát hành phiên bản được duyệt| B
    D --> G["Đang xác minh"]
    G --> H["Đã phản hồi: kèm kết quả và bằng chứng"]
    H --> I{"Đủ đầu ra đã yêu cầu?"}
    I -->|Chưa đủ| J["Yêu cầu bổ sung: nêu điểm thiếu"]
    J --> G
    I -->|Đủ và đúng phạm vi| K["Đã nghiệm thu nhiệm vụ"]
    K --> L["Hợp nhất hồ sơ: kiểm tra các nhánh còn mở"]
```

Luồng định tuyến lại vẫn do đầu mối hiện tại theo dõi; phiên bản mới không tự đặt lại hạn gốc. Nhánh không phản hồi được xử lý bằng đồng hồ và escalation ở mục 10, không được coi là ngầm chấp nhận hoặc ngầm hoàn thành.

“Quá hạn” nên là dấu hiệu gắn với nhiệm vụ đang mở, không thay thế nội dung nhiệm vụ. “Chờ dữ liệu” phải có dữ liệu còn thiếu, người cần cung cấp và thời điểm kiểm tra tiếp. Việc có tạm dừng đồng hồ hay không phụ thuộc chính sách được cấu hình, không tự động dừng chỉ vì chọn trạng thái chờ.

Các bất biến nghiệp vụ cần bảo vệ:

- Nhiệm vụ được đánh dấu đã nhận chỉ khi có danh tính nhận, thời điểm và phiên bản yêu cầu được chấp nhận.
- Chuyển nhiệm vụ không làm đổi trạng thái vận chuyển hay vị trí tồn kho của kiện.
- Kết thúc một nhiệm vụ lấy POD không tự đóng hồ sơ có nhánh tìm kiện hoặc COD chưa xong.
- Kết luận “không tìm thấy sau kiểm kê” không tự biến thành “mất hàng đã được xác nhận”.
- Việc đổi đầu mối chỉ có hiệu lực khi bên nhận xác nhận; lịch sử đầu mối và thời hạn gốc vẫn được giữ.

### 7.3. Khi đơn vị nhận nói “không phải bên tôi”

Một phản hồi sai tuyến hợp lệ phải có lý do kiểm chứng được, chẳng hạn: “K03 không nằm trong danh sách nhận T17 phiên bản đã ký; đính kèm bản trích và mã nguồn”. Nếu biết nơi có dữ liệu phù hợp, đơn vị có thể đề xuất nơi nhận mới nhưng không được tự kết luận nơi đó đã nhận hàng.

Đầu mối hồ sơ đánh giá đề xuất và điều phối nhiệm vụ tiếp theo. Không cho phép hai đơn vị tự chuyển qua lại vô hạn. Trong chính sách giả định, khi cùng một nhiệm vụ bị đề nghị định tuyến lại lần thứ hai mà không có dữ kiện mới, chuyển cấp điều phối phân xử nơi nhận, giữ hồ sơ mở và giữ đầu mối hiện tại. Số vòng chuyển là dấu hiệu tắc quy trình, không phải bằng chứng về trách nhiệm với hàng.

## 8. Quy tắc cho dữ liệu đến muộn, trùng hoặc mâu thuẫn

### 8.1. Quét trùng

Một thiết bị có thể gửi lại cùng sự kiện sau khi mất kết nối. Hệ thống nên dùng định danh sự kiện nguồn hoặc khóa chống lặp có căn cứ để nhận biết. Không loại bỏ chỉ vì hai quét có cùng mã kiện và cùng loại: đó có thể là hai thao tác thật ở hai lần kiểm kê.

- Lần gửi lại của cùng sự kiện không mở thêm nhiệm vụ kiểm kê.
- Việc tiếp nhận lại không đặt lại hạn phản hồi.
- Giữ dấu vết nguồn nhận lại để giải thích vì sao không có thêm tác động nghiệp vụ.
- Khi không chắc là trùng, đánh dấu cần xác minh thay vì xóa âm thầm.

### 8.2. Cập nhật sai thứ tự

Lưu riêng thời điểm thao tác và thời điểm tiếp nhận. Thứ tự hàng đợi xử lý không được coi mặc nhiên là thứ tự hàng di chuyển. Nếu đồng hồ thiết bị có dấu hiệu sai, chính thời điểm thao tác cũng cần được đối chiếu với bảng kê và nguồn khác.

Một quét cũ đến sau khi nhiệm vụ đã gửi phải dẫn đến đánh giá lại căn cứ. Không tự động chuyển hồ sơ trở lại nơi có quét vừa đến. Nếu bằng chứng mới thực sự làm thay đổi nơi cần kiểm tra, lập phiên bản quyết định mới, ghi lý do và thông báo cho các đơn vị đang giữ nhiệm vụ. Kết quả đã thu thập vẫn được bảo toàn.

### 8.3. Mất kết nối tại điểm giao

Không có POD trên máy chủ chưa đủ chứng minh chưa giao. Ngược lại, lời báo “máy chưa đồng bộ” chưa đủ chứng minh đã giao. Giao nhiệm vụ cho đơn vị quản lý lần giao để đối chiếu dữ liệu cục bộ theo quy trình được phép, bản kê tuyến và ngoại lệ. Nêu rõ trạng thái “chờ xác minh đồng bộ” thay vì chọn một kết luận vượt quá bằng chứng.

Nếu việc gửi hồ sơ bị lỗi mạng, giữ bản chuyển chờ gửi và mã yêu cầu ổn định. Khi gửi lại, hệ thống không tạo nhiệm vụ mới cho cùng mã chuyển. Cần xác định rõ hạn phản hồi bắt đầu từ thời điểm gửi được ghi nhận hay thời điểm nhận việc theo chính sách; thời hạn phục vụ khách ở cấp hồ sơ không được biến mất trong thời gian chờ gửi.

### 8.4. Lệch COD

Tách ít nhất bốn con số: số phải thu đã được phê duyệt cho phạm vi giao, số thực thu có chứng từ, số đơn vị thu đã nộp được bên nhận xác nhận và số đã phân bổ vào vận đơn. Bảng kê nộp của nhân viên chưa được quỹ xác nhận không tương đương tiền đã vào quỹ.

Khi chuyển nhiệm vụ COD, phải nêu đúng câu hỏi: thu thiếu, nộp thiếu, nhận chậm hay phân bổ sai. Không chuyển cho kho kiểm kê hàng chỉ vì kho là đơn vị cuối cùng hiển thị trên hành trình. Nếu khoản tiền chưa gắn được với kiện hay vận đơn nào, ghi là chưa phân bổ; không chia đều tùy ý để làm khớp tổng.

## 9. Sản phẩm mẫu: hồ sơ thiếu một kiện và có nhánh tiền cần xác minh

### 9.1. Dữ kiện ban đầu

Mạng lưới giả định gồm Kho B, Bưu cục C, Tra soát trung tâm và Đối soát COD. Mỗi kiện có mã riêng. Vận đơn W17 của đơn O17 gồm K01, K02, K03. Chính sách ví dụ cho phép giao một phần theo kiện, không cho mở kiện để giao riêng từng món. COD đã được phân bổ trong lệnh giao: K01 là 200.000 đồng, K02 là 300.000 đồng, K03 là 400.000 đồng. Khi giao một phần, chỉ thu phần COD tương ứng với các kiện được giao, trừ khi có thay đổi được phê duyệt và lưu vết. Chưa có thay đổi nào trong tình huống này.

Bảng dưới ghi thời điểm nghiệp vụ và thời điểm hệ thống tiếp nhận trong cùng ngày D:

| Sự kiện | Thời điểm nghiệp vụ | Tiếp nhận | Dữ kiện |
|---|---|---|---|
| E01 | 07:50 | 07:51 | B xác nhận nhập K01, K02, K03 |
| E02 | 08:20 | 08:21 | B quét xuất ba kiện theo chuyến T17; bảng kê phía giao có ba kiện |
| E03 | 09:00 | 09:02 | C xác nhận nhận K01, K02; biên bản nhận ghi thiếu K03 |
| E04 | 10:00 | 10:05 | Lần giao A01 có POD cho K01, K02; K03 không thuộc danh sách đã giao |
| E05 | 10:00 | 10:06 | Chứng từ thu A01 ghi thu 500.000 đồng |
| E06 | 09:10 | 10:30 | B đồng bộ quét kiểm kê K03 tại vùng chờ xuất, nguồn thiết bị B-07 |
| E06 gửi lại | 09:10 | 10:31 | Cùng mã sự kiện nguồn E06, không phải một lần kiểm kê mới |
| P01 | 10:20 | 10:25 | Phiếu nộp được quỹ xác nhận 450.000 đồng, tham chiếu A01 |

Lúc 10:40, khách phản ánh chỉ nhận hai trong ba kiện. Chưa có kiểm kê mới để khẳng định vị trí K03 ở thời điểm tiếp nhận khiếu nại. P01 không có khoản nộp khác hoặc khoản điều chỉnh được ghi nhận tại thời điểm này.

### 9.2. Phân tích nơi nhận

Không chuyển cả hồ sơ sang C với lý do “C là bưu cục giao cuối”. C có bằng chứng nhận thiếu K03. Cũng không coi E06 là bằng chứng rằng K03 chắc chắn vẫn ở B lúc 10:40; nó mô tả một quan sát lúc 09:10 và còn cần xác thực.

Tra soát trung tâm mở HS17 và giữ vai trò đầu mối. Các nhiệm vụ được tách như sau:

| Nhiệm vụ | Nơi nhận | Câu hỏi và đầu ra |
|---|---|---|
| T01: tìm K03 | Kho B | Kiểm kê vùng chờ xuất; xác thực E06; đối chiếu thực giao T17. Trả vị trí hiện tại hoặc phạm vi đã tìm và bằng chứng bàn giao tiếp |
| T02: xác minh khoảng hở B–C | Bưu cục C | Cung cấp xác nhận nhận T17 và biên bản thiếu K03; kiểm tra khu vực hàng chênh lệch để loại trừ nhận thiếu quét |
| T03: xác định phạm vi giao | Đơn vị quản lý A01 | Cung cấp POD và danh sách K01, K02; xác nhận không đưa K03 vào phạm vi POD này |
| T04: đối chiếu tiền | Đối soát COD | Đối chiếu thu 500.000 và nộp được xác nhận 450.000; xác định chênh 50.000, nguyên nhân và bước xử lý được phép |

Bằng chứng T03 có thể đã đủ từ nguồn được phân quyền. Khi đó liên kết bằng chứng và ghi đã kiểm tra thay vì yêu cầu đơn vị giao làm lại một lần xác minh giống hệt. T04 là nhánh tiền cần làm rõ, không phải cáo buộc nhân viên giữ tiền và cũng không chứng minh khách đã nhận K03.

Các phép đối chiếu tiền tại thời điểm này:

```text
COD phải thu cho phần đã giao = 200.000 + 300.000 = 500.000 đồng
Chênh giữa phải thu phần đã giao và thực thu = 500.000 - 500.000 = 0 đồng
Chênh giữa thực thu và nộp được xác nhận = 500.000 - 450.000 = 50.000 đồng
COD 400.000 đồng của K03 chưa giao không phải khoản khách đang thiếu theo A01.
```

### 9.3. Khi có phản hồi mới

Giả sử B trả lời lúc 11:20: tìm thấy K03 ở vùng chờ xuất, có mã vị trí, người kiểm và bản ghi kiểm kê mới. Đầu mối hồ sơ kiểm tra đúng mã kiện, thời điểm và quyền xác nhận trước khi nghiệm thu T01. Cần ghi sự kiện kiểm kê hiện tại, không sửa E02 thành “chưa từng xuất” để làm lịch sử trông nhất quán.

Nếu nghiệp vụ cần giao tiếp K03, việc tạo lệnh đưa hàng ra tuyến là một quyết định vận hành riêng theo thẩm quyền. Kết quả tra soát không tự phát sinh lệnh vận chuyển, không tự tạo POD và không tự thu lại COD của K01, K02.

T02 có thể kết thúc sau khi xác nhận phạm vi nhận thiếu và không còn nghi vấn nhận sót. T03 kết thúc khi POD đúng phạm vi được kiểm tra. T04 vẫn mở cho đến khi chênh tiền được xác minh. HS17 chưa được coi là giải quyết toàn bộ chỉ vì đã tìm thấy K03; có thể thông báo kết quả tìm hàng trước, nêu riêng việc còn đang xử lý theo phạm vi hồ sơ và chính sách.

### 9.4. Sản phẩm bàn giao hoàn chỉnh và lý do thiết kế

Với chính sách thời hạn ở mục 10 và giả định ngày D là ngày làm việc, gói phát hành lúc 10:40 được đặc tả như sau. Đây là sản phẩm phân tích cho bước **chuyển hồ sơ**, không phải quyết định bồi thường hay xác nhận đã giao tiếp K03.

| Thành phần đầu ra | Nội dung chốt cho HS17 phiên bản 1 |
|---|---|
| Phạm vi và đầu mối | O17/W17; thiếu K03, xác minh phạm vi A01 và chênh tiền 50.000 đồng. Tra soát trung tâm giữ đầu mối xuyên suốt |
| Căn cứ được liên kết | E01–E06, dấu nhận lại E06, POD A01 và P01; giữ cả thời điểm nghiệp vụ lẫn tiếp nhận; E06 được tính một sự kiện nguồn |
| Các mã chuyển | HS17/T01/V1 đến B; HS17/T02/V1 đến C; HS17/T03/V1 đến đơn vị quản lý A01; HS17/T04/V1 đến Đối soát COD. Mỗi mã được giữ ổn định khi gửi lại |
| Câu hỏi, phạm vi và đầu ra | Dùng đủ bốn hàng T01–T04 ở mục 9.2; K01, K02 không bị đưa vào yêu cầu tìm kiện thiếu; COD K03 không được đưa vào khoản thiếu của A01 |
| Bàn giao xử lý | Khi gửi thành công, từng nhiệm vụ là Đã gửi. Chỉ chuyển Đã nhận khi lưu đủ danh tính, đơn vị, thời điểm và phiên bản chấp nhận; thông báo đã phát không thay thế bước này |
| Hai hạn kiểm soát | Hạn nhận 12:40; hạn phản hồi 14:40 ngày D; từng nhiệm vụ có đồng hồ riêng nhưng cùng mốc gửi 10:40; không dời hạn vì E06 gửi lại |
| Phân quyền chứng cứ | Đơn vị nhận chỉ mở các nguồn cần cho nhiệm vụ; bảng kê dùng chung được trích phần liên quan, giữ tham chiếu nguồn và che dữ liệu khách khác |
| Nghiệm thu và hợp nhất | Từng nhiệm vụ phải trả đúng đầu ra mới được nghiệm thu. Kết quả B lúc 11:20 được đối chiếu mã kiện, vị trí, người kiểm và bản ghi mới; không sửa E02. Nhánh COD chưa rõ nguyên nhân vẫn mở |

Ba quyết định thiết kế quan trọng:

1. **Tách bốn nhiệm vụ nhưng giữ một đầu mối:** nơi có POD không nhất thiết có K03 hoặc chứng từ quỹ. Tách câu hỏi cho phép xác minh song song, còn một đầu mối ngăn hồ sơ bị bỏ giữa các hàng đợi.
2. **Giữ ảnh chụp căn cứ và phiên bản:** E06 đến muộn làm thay đổi nhận định cần kiểm kê B nhưng không xóa khoảng hở B–C. Nhờ lưu cả căn cứ cũ và mới, vận hành giải thích được vì sao đã chọn nơi nhận mà không sửa ngược lịch sử hàng.
3. **Nghiệm thu theo phạm vi, không theo số tệp:** một POD bao phủ K01, K02 chỉ đủ cho T03; một kiểm kê mới của K03 chỉ giải quyết câu hỏi tìm hàng. Điều kiện này ngăn đóng nhầm HS17 khi T04 chưa xong.

**Nhánh biên để nghiệm thu:** nếu B không tìm thấy K03 sau kiểm kê, T01 phải trả nơi đã kiểm, thời điểm, người kiểm và chứng từ bàn giao tiếp nếu có; đầu mối đánh giá bước tìm tiếp với T02. Không được tự đổi kết quả thành “mất hàng”, tự chuyển toàn bộ hồ sơ sang C hoặc đóng nhánh COD. Nếu B chỉ trả “đã kiểm tra” không có phạm vi và thời điểm, giữ nhiệm vụ ở bước cần bổ sung, chưa nghiệm thu.

## 10. Thời hạn, escalation và bảo quản bằng chứng

### 10.1. Đồng hồ phải có quy tắc cụ thể

Để minh họa, chính sách nội bộ giả định dùng giờ làm việc 08:00–18:00 từ thứ Hai đến thứ Bảy, không xét ngày nghỉ đặc biệt. Hạn nhận việc là hai giờ làm việc kể từ khi gửi thành công; hạn phản hồi là bốn giờ làm việc từ cùng mốc gửi. Việc nhận chậm không tự dời hạn phản hồi.

Với nhiệm vụ gửi thành công lúc 10:40 trong giờ làm việc của ngày D, hạn nhận là 12:40 và hạn phản hồi là 14:40 cùng ngày. Gửi lại do lỗi thông báo, quét trùng hoặc đổi người trực không đặt lại hai hạn này. Một thay đổi phạm vi thực sự có thể được người có thẩm quyền duyệt hạn mới, nhưng phải giữ hạn cũ, lý do và ảnh hưởng tới hạn chung của hồ sơ.

Khi chưa nhận việc đến hạn, báo quản lý đơn vị nhận và cấp điều phối. Khi quá hạn phản hồi, đầu mối nhắc việc kèm phần còn thiếu và ghi bước tháo gỡ. Escalation không phải tự đóng nhiệm vụ, cũng không là lý do chuyển sang một đơn vị khác không liên quan chỉ để làm hết màu cảnh báo.

### 10.2. Giữ chứng cứ trước khi nó không còn truy xuất được

Một số nguồn có thời hạn lưu ngắn. Khi xác định nguồn cần cho tranh chấp hợp lệ, đơn vị có thẩm quyền phải bảo toàn phần liên quan theo chính sách được duyệt. Yêu cầu bảo toàn cần nêu mã kiện hoặc sự kiện, khoảng thời gian, nguồn và người được truy cập. Không yêu cầu xuất toàn bộ dữ liệu của tuyến trong nhiều ngày nếu chỉ cần đối chiếu một lần bàn giao.

Bản trích nên có mã nguồn, người trích, thời điểm trích, phạm vi và dấu kiểm tra tính toàn vẹn nếu hệ thống hỗ trợ. Giữ bản gốc và lịch sử đính chính; bản che thông tin hoặc bản ghi chú phải được nhận diện rõ là bản dẫn xuất. Dấu kiểm tra tệp chỉ giúp phát hiện thay đổi nội dung, không tự chứng minh sự kiện trong ảnh là đúng.

Đơn vị nhận phải báo sớm nếu không có quyền mở liên kết. Lỗi quyền truy cập là vấn đề cần xử lý, không được ghi thành “không có bằng chứng”. Các dữ liệu về người nhận, địa chỉ, chữ ký và hình ảnh chỉ được chia sẻ cho người cần dùng để xác minh đúng nhiệm vụ.

## 11. Biểu diễn quy tắc đủ để hệ thống và vận hành hiểu giống nhau

### 11.1. Dữ liệu quan trọng của một lần chuyển

Không cần xây một hệ thống kỹ thuật phức tạp mới mô tả được nghiệp vụ. Tuy nhiên, thiếu các trường sau sẽ khó giải thích ai đã nhận gì:

- Mã hồ sơ, mã nhiệm vụ, mã chuyển và phiên bản yêu cầu.
- Mã đối tượng và quan hệ đối tượng dùng ở thời điểm lập yêu cầu.
- Đơn vị gửi, đơn vị nhận, đầu mối hồ sơ và người xác nhận nhận việc.
- Mã sự kiện hoặc chứng từ làm căn cứ, kèm thời điểm nghiệp vụ và tiếp nhận nếu liên quan.
- Thời điểm gửi, nhận, phản hồi, nghiệm thu; hạn gốc và hạn điều chỉnh được duyệt.
- Kết quả có cấu trúc: tìm thấy, không tìm thấy trong phạm vi đã kiểm, cung cấp đủ bằng chứng, không có nguồn, sai tuyến có căn cứ hoặc cần bổ sung.
- Lý do định tuyến lại, nguồn chứng minh và nhiệm vụ kế tiếp được liên kết.

“Không tìm thấy” cần đi kèm nơi đã kiểm và thời điểm; “đã gửi POD” cần đi kèm mã POD, phạm vi kiện/lần giao và khả năng truy cập. Một tệp đính kèm không được kiểm tra phạm vi chưa đủ là kết quả đã nghiệm thu.

### 11.2. Bộ tiêu chí nghiệm thu mẫu

| Tình huống kiểm thử | Kết quả được chấp nhận |
|---|---|
| Chuyển thành công nhưng người trực chưa bấm nhận | Nhiệm vụ vẫn là đã gửi; đầu mối cũ giữ trách nhiệm; đồng hồ nhận việc tiếp tục chạy |
| Bên nhận chấp nhận đúng phiên bản | Lưu người nhận, đơn vị, thời điểm và phiên bản; hiển thị đã nhận mà không đổi trạng thái kiện |
| Hai thiết bị cùng nhận một nhiệm vụ | Chỉ một lần nhận đầu tiên có hiệu lực theo cơ chế nghiệp vụ; các thao tác sau thấy trạng thái hiện tại, không tạo nhiệm vụ mới |
| E06 được gửi lại với cùng mã nguồn | Chỉ một tác động xác minh; không thêm nhiệm vụ, không đặt lại thời hạn; vẫn truy được dấu nhận lại |
| Một quét nhập cũ được đồng bộ sau POD | Không tự suy ra hàng quay về kho; hiển thị thời điểm nghiệp vụ và yêu cầu xem lại căn cứ nếu có mâu thuẫn |
| POD A01 chỉ bao phủ K01, K02 | Không cho nghiệm thu câu hỏi “K03 đã giao”; giữ nhánh K03 chưa xác minh |
| Mất mạng khiến POD chưa lên nguồn chung | Không tự kết luận giao hoặc chưa giao; tạo yêu cầu xác minh nguồn phù hợp và lưu trạng thái chờ có người phụ trách |
| Thu 500.000, nộp được xác nhận 450.000 | Tách chênh 50.000 vào nhánh đối soát; không đòi người nhận trả thêm và không lấy 400.000 của K03 bù vào |
| Đơn vị nhận từ chối chỉ ghi “không thuộc bên tôi” | Yêu cầu bổ sung căn cứ; hồ sơ không mất chủ và không bị coi là đã xác minh xong |
| T01 tìm thấy hàng, T04 còn mở | T01 có thể được nghiệm thu; hệ thống vẫn thể hiện hồ sơ còn nhánh tiền chưa hoàn tất |
| Liên kết chứng cứ bị từ chối truy cập | Ghi lỗi quyền, gửi yêu cầu cấp quyền đúng phạm vi; không đánh dấu nguồn không tồn tại |
| Có căn cứ mới đổi nơi cần kiểm tra | Lưu phiên bản quyết định mới, liên kết nhiệm vụ cũ và mới, báo các bên; không xóa lịch sử |

Các tiêu chí này phải được kiểm bằng dữ liệu ở cấp kiện, lần giao, bảng kê và chứng từ tiền. Chỉ xem trang tổng trạng thái vận đơn có thể bỏ sót sai phạm vi hoặc sai quan hệ đối tượng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chọn nơi nhận theo dòng trạng thái đến máy chủ cuối cùng | Nhầm thứ tự tiếp nhận dữ liệu với hành trình hàng; quét cũ vừa đồng bộ có thể đẩy hồ sơ sai nơi | So thời điểm nghiệp vụ, tiếp nhận, bảng kê hai đầu và quan hệ kiện. Sai: E06 đến sau nên chuyển toàn bộ hồ sơ về B → Đúng: giao B xác thực quan sát K03, giữ các nhánh C, POD và COD đúng phạm vi |
| Coi thông báo gửi thành công là bên nhận đã nhận việc | Không lưu danh tính và phiên bản chấp nhận; đầu mối cũ ngừng theo dõi trong khi bên mới chưa nhận | Giữ trạng thái Đã gửi cho đến khi có xác nhận hợp lệ; lưu người nhận, thời điểm, phiên bản và tiếp tục chạy hạn nhận việc |
| Dùng POD của hai kiện để đóng khiếu nại ba kiện | Chỉ kiểm tra có tệp, không đối chiếu danh sách kiện và lần giao; bỏ sót kiện chưa giao | Sai: có POD A01 nên K03 đã giao → Đúng: nghiệm thu T03 cho K01, K02, giữ T01/T02 về K03 và không thay trạng thái K03 |
| Gửi lại cùng mã sự kiện hoặc mã chuyển làm mở việc mới, dời hạn | Thiếu quy tắc chống lặp; kho bị kiểm kê nhiều lần và hồ sơ nhìn như chưa quá hạn | Đối chiếu mã nguồn/mã chuyển ổn định, lưu dấu nhận lại nhưng giữ một tác động nghiệp vụ và hạn gốc; thao tác kiểm kê thật khác phải có sự kiện riêng |
| Nghiệm thu câu “không tìm thấy” mà không có nơi và lúc kiểm | Câu trả lời không thể kiểm chứng; dễ suy từ kiểm tra một góc kho thành mất hàng toàn mạng | Yêu cầu mã kiện, vùng đã kiểm, thời điểm, người kiểm, chứng từ bàn giao tiếp nếu có; thiếu thành phần thì yêu cầu bổ sung, không xác nhận mất hàng |
| Ghi “không có bằng chứng” khi liên kết bị chặn hoặc gửi cả bảng kê để gỡ nhanh | Nhầm lỗi quyền với nguồn không tồn tại; cách chia sẻ rộng lại lộ dữ liệu không liên quan | Ghi lỗi truy cập riêng, nhờ đơn vị quản lý cấp quyền tối thiểu hoặc bản trích có tham chiếu nguồn; kiểm tra người nhận mở được đúng phần cần dùng |
| Gộp lệch COD vào số tiền khách còn phải trả hoặc dùng COD kiện chưa giao để bù | Không tách phải thu, thực thu, nộp xác nhận và phân bổ; có thể thu lại tiền hoặc cáo buộc sai người | Với A01: phải thu 500.000, đã thu 500.000 nên khách không thiếu; chênh nộp 50.000 chuyển Đối soát COD, giữ riêng 400.000 của K03 chưa giao |

## Bài thực hành

Các bài độc lập, trừ Bài 4 sử dụng rõ HS17 của sản phẩm mẫu. Không cộng dữ kiện giữa các bài.

### Bài 1. Chọn đúng đơn vị và phạm vi

**Đầu vào:** Đơn O41, vận đơn W41 gồm hai kiện K41 và K42. Kho H xác nhận nhập cả hai lúc 08:00; bảng kê bàn giao lúc 09:00 chỉ có K41 và được điểm D xác nhận nhận đúng kiện đó. Đội giao G quản lý POD A41 cho K41 lúc 10:00. K42 chưa có sự kiện xuất hoặc POD. Khách báo thiếu K42; Tra soát trung tâm là đầu mối, cần kiểm kê K42 và lấy bằng chứng phạm vi A41. Các nguồn chỉ được xem qua quyền nghiệp vụ phù hợp.

**Yêu cầu đầu ra:** Lập bảng hai nhiệm vụ, mỗi nhiệm vụ có nơi nhận, đối tượng, căn cứ, câu hỏi và kết quả đủ nghiệm thu. Nêu ai giữ đầu mối và một kết luận không được suy ra từ POD A41.

### Bài 2. Quét cũ đến muộn và gửi lại

**Đầu vào:** Ngày D là ngày làm việc theo lịch mục 10. Điểm N có xác nhận nhận K52 lúc 09:00. Tra soát gửi thành công HS52/T01/V1 đến N lúc 10:00 để kiểm kê K52; N nhận việc đúng phiên bản lúc 10:10. Lúc 10:30, máy chủ nhận S52: quét K52 tại M có thời điểm nghiệp vụ 07:50 cùng ngày. Lúc 10:31 nhận lại đúng mã nguồn S52, cùng nội dung. Chưa có dữ kiện nào khác phủ định xác nhận nhận tại N.

**Yêu cầu đầu ra:** Viết quyết định giữ/đổi nơi nhận và lý do; quy định tác động của bản nhận lại; tính hạn nhận việc, hạn phản hồi; nêu căn cứ phải có nếu sau đó muốn định tuyến lại. Không tự thêm một lần hàng quay về M.

### Bài 3. Tách nhánh COD khi giao một phần

**Đầu vào:** W63 gồm K631, K632, K633 với COD phân bổ đã duyệt lần lượt là 200.000, 350.000, 450.000 đồng. Chính sách chỉ thu phần đã giao và chưa có điều chỉnh. Lần giao A63 có POD cho K631, K632; chứng từ thu ghi 550.000 đồng. Quỹ xác nhận đã nhận 500.000 đồng, không có khoản nộp khác ở thời điểm kiểm tra. Chưa có dữ liệu số tiền đã phân bổ vào W63. K633 chưa giao, vị trí của kiện này đang được nhiệm vụ khác xác minh.

**Yêu cầu đầu ra:** Ghi bốn số liệu COD cần tách, đánh dấu số chưa biết; tính hai chênh lệch có thể tính được; lập một nhiệm vụ đối soát với nơi nhận, chứng từ cần đối chiếu và đầu ra mong đợi. Nêu vì sao không yêu cầu khách trả thêm 50.000 đồng và không gộp nhiệm vụ tìm K633 vào nhiệm vụ tiền.

### Bài 4. Điều phối ba cập nhật đồng thời

**Đầu vào:** Dùng HS17 ở trên, trước phản hồi giả định lúc 11:20 của B. Ngay sau khi gửi các nhiệm vụ, có ba cập nhật:

1. C nhận thêm một bản sao POD A01 do hệ thống gửi lại, vẫn chỉ có K01 và K02.
2. B đề nghị chuyển T01 sang C vì “trạng thái vận đơn đang ở C”, chưa gửi kết quả kiểm kê vùng chờ xuất.
3. Đối soát COD chưa mở được chứng từ P01 vì thiếu quyền xem bản trích.

**Yêu cầu đầu ra:** Viết phản hồi điều phối ngắn cho từng cập nhật. Với mỗi phản hồi, chỉ ra có đổi nơi nhận hay không, còn thiếu đầu ra nào, ai tiếp tục giữ trách nhiệm và điều gì không được tự kết luận. Bổ sung một tiêu chí Given–When–Then cho lỗi quyền truy cập. Không tự thêm dữ kiện về việc khách đã nhận K03 hoặc về nguyên nhân chênh tiền.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.**

| Nhiệm vụ | Nơi nhận và đối tượng | Căn cứ, yêu cầu và điều kiện nghiệm thu |
|---|---|---|
| Kiểm kê K42 | Kho H, phạm vi K42 của W41/O41 | Có nhập H nhưng chưa có bằng chứng xuất. Yêu cầu kiểm kê vùng lưu/chờ xuất phù hợp; trả mã kiện, nơi và lúc kiểm, người kiểm, kết quả tìm thấy hoặc phạm vi không tìm thấy kèm bằng chứng bàn giao tiếp nếu có |
| Xác nhận phạm vi A41 | Đội G quản lý POD, phạm vi K41 và lần giao A41 | Cần bản trích POD có quyền xem và danh sách kiện của A41; nghiệm thu khi xác minh đúng lần giao, đúng K41 và không diễn giải POD này là bằng chứng giao K42 |

Tra soát trung tâm vẫn là đầu mối. Không được suy K42 đã giao chỉ vì W41 có POD; định danh ở cấp vận đơn không thay thế phạm vi kiện. Cũng chưa đủ căn cứ khẳng định K42 vẫn ở H tại thời điểm hiện tại, nên phải kiểm kê thay vì ghi sẵn kết quả.

**Bài 2.** Giữ N nhận T01 vì quét tại M lúc 07:50 có thể xảy ra trước xác nhận nhận N lúc 09:00; nó không chứng minh hàng quay về M. Lưu riêng hai thời điểm và kiểm tra nguồn S52 nếu phát hiện mâu thuẫn, không chuyển nhiệm vụ chỉ vì dữ liệu mới đến máy chủ. Bản 10:31 là nhận lại cùng sự kiện, không thêm nhiệm vụ, không thêm lần kiểm kê và không dời hạn. Hạn nhận là **12:00**, hạn phản hồi **14:00** ngày D; N nhận 10:10 là đúng hạn nhưng không làm hạn phản hồi thành 14:10. Muốn đổi nơi nhận phải có căn cứ mới đủ liên quan, chẳng hạn bàn giao tiếp có xác nhận hoặc kiểm kê mới đã xác thực, cùng quyết định điều phối có phiên bản, lý do và thông báo cho N; đầu mối tiếp tục theo dõi trong thời gian đổi.

**Bài 3.** Bốn số liệu là: phải thu phần đã giao **550.000**, thực thu **550.000**, nộp được quỹ xác nhận **500.000** đồng, số phân bổ vào W63 **chưa biết**. Chênh phải thu–thực thu = **0**; chênh thực thu–nộp xác nhận = **50.000 đồng**. Chưa tính được chênh nộp–phân bổ, không thay số chưa biết bằng 0. Chuyển Đối soát COD đối chiếu lệnh phân bổ theo kiện, chứng từ thu A63, bảng kê nộp và xác nhận quỹ; yêu cầu xác định chênh theo từng bước, dữ liệu phân bổ còn thiếu, nguyên nhân có bằng chứng và bước xử lý đúng thẩm quyền. Người thu/quỹ cung cấp chứng từ liên quan, không mặc nhiên bị quy lỗi. Khách đã trả đủ phần giao nên không thu thêm; 450.000 của K633 chưa giao không phải khoản thiếu của A63. Tìm vị trí K633 cần chuỗi bàn giao và kiểm kê, là câu hỏi khác với đối soát tiền dù cùng W63.

**Bài 4.**

1. **Bản sao POD:** nhận diện bản gửi lại của cùng chứng cứ; không tạo nhiệm vụ mới hoặc đổi nơi nhận T01/T03. Kiểm tra phạm vi POD, liên kết vào T03 nếu cần; còn thiếu kết quả tìm K03 ở T01. Đơn vị quản lý A01 chịu trách nhiệm đầu ra T03, đầu mối vẫn là Tra soát trung tâm. Không dùng bản sao để đánh dấu toàn bộ W17 đã giao.
2. **B đề nghị chuyển T01:** chưa đổi nơi nhận chỉ dựa vào trạng thái tổng. Yêu cầu B trả phạm vi kiểm kê và xác thực E06; C tiếp tục T02 để kiểm tra đầu nhận. Tra soát trung tâm vẫn là đầu mối, B còn trách nhiệm T01 cho tới khi có điều phối hợp lệ. Chưa kết luận hàng ở B hay C, càng chưa kết luận bên nào gây mất.
3. **Thiếu quyền P01:** không đổi nơi nhận T04; ghi vấn đề quyền truy cập, nhờ đơn vị quản lý chứng từ cấp bản trích đúng quyền hoặc quyền xem giới hạn theo chính sách. Còn thiếu khả năng kiểm chứng P01 và kết quả đối chiếu; Đối soát COD tiếp tục nhận T04, đầu mối theo dõi gỡ vướng. Không ghi “không có chứng từ nộp tiền”, không tự tạm dừng đồng hồ.

**Tiêu chí nghiệm thu:** **Given** T04 cần P01 nhưng người nhận bị từ chối quyền truy cập, **When** người nhận báo lỗi, **Then** lưu loại lỗi và nguồn bị ảnh hưởng, giữ nhiệm vụ chưa đủ căn cứ, tạo yêu cầu quyền/bản trích đúng phạm vi cho đơn vị quản lý nguồn, giữ đầu mối và hạn gốc nếu chưa có điều chỉnh được duyệt. Không được đổi kết quả nguồn thành “không tồn tại”. Tiêu chí này tách thiếu quyền khỏi thiếu bằng chứng, tránh nghiệm thu hoặc đóng nhầm nhánh tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đơn vị đang giữ hàng có thể khác đơn vị giữ bằng chứng cần cho tra soát?
2. “Định tuyến đúng”, “xác minh đủ” và “kết luận khiếu nại” khác nhau ở điểm nào?
3. Một nhiệm vụ đã nghiệm thu có đủ để đóng toàn bộ hồ sơ nhiều nhánh không? Vì sao?
4. Tại sao không được chống quét trùng chỉ bằng cặp mã kiện và loại thao tác?
5. Khi thiết bị giao mất kết nối và máy chủ chưa có POD, có thể kết luận kiện chưa giao không? Cần xác minh điều gì?
6. Đơn vị nhận nói sai tuyến lần thứ hai mà không có dữ kiện mới thì ai xử lý tiếp? Điều gì phải được giữ nguyên?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Hàng di chuyển qua kho, tuyến giao và kho hoàn, còn POD, bảng kê hoặc chứng từ tiền được quản lý theo nguồn nghiệp vụ riêng. Vì vậy phải chọn nơi nhận theo câu hỏi và quyền truy xuất, không yêu cầu kho hiện giữ hàng tự cung cấp chứng cứ của một lần giao mà họ không quản lý.
2. Định tuyến đúng là chọn nơi có khả năng thực hiện yêu cầu; xác minh đủ là có kết quả và chứng cứ đúng đối tượng, sự kiện, phạm vi; kết luận khiếu nại là áp dụng chính sách và thẩm quyền lên các sự kiện đã xác minh. Nhận việc hay cung cấp chứng cứ không tự thừa nhận lỗi hoặc nghĩa vụ bồi thường.
3. Không. Nghiệm thu chỉ xác nhận đầu ra của nhiệm vụ đó; hồ sơ còn nhánh tìm hàng, POD hoặc COD chưa đạt thì vẫn còn việc phải xử lý. Đầu mối kiểm tra toàn bộ nhánh và điều kiện đóng theo chính sách, tránh lấy việc tìm thấy hàng thay cho giải quyết chênh tiền.
4. Cùng kiện có thể được kiểm kê thật nhiều lần với cùng loại thao tác. Cần định danh sự kiện nguồn hoặc khóa chống lặp có căn cứ; cùng mã nguồn gửi lại chỉ có một tác động, còn sự kiện thực khác phải được bảo toàn để không mất lịch sử hàng.
5. Không. Thiếu POD trên máy chủ chỉ chứng minh nguồn chung chưa có bằng chứng tại thời điểm xem, chưa chứng minh kết quả giao. Đơn vị quản lý lần giao phải đối chiếu dữ liệu cục bộ qua quy trình được phép, bản kê tuyến và ngoại lệ; giữ trạng thái chờ xác minh có người phụ trách, không tự xác nhận đã giao theo lời báo mất mạng.
6. Theo chính sách giả định của bài, chuyển cấp điều phối phân xử nơi nhận thay vì cho hai đơn vị đẩy vòng. Giữ hồ sơ mở, đầu mối đang hiệu lực, hạn gốc và lịch sử các lần đề nghị; chỉ đổi trách nhiệm theo quy tắc chấp nhận/điều phối hợp lệ. Số lần từ chối không xác định ai đang giữ hàng hoặc ai có lỗi.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhiệm vụ chỉ rõ mã hồ sơ và các mã đơn hàng, vận đơn, kiện, lần giao thực sự liên quan; không dùng chúng thay thế lẫn nhau.
- [ ] Căn cứ chọn nơi nhận có mã sự kiện/chứng từ và phạm vi; phân biệt điểm có xác nhận cuối với điểm chỉ đang nghi ngờ.
- [ ] Đã tách nơi giữ hàng, nơi giữ POD, nơi đối soát COD và đầu mối theo dõi; hồ sơ luôn có đúng một đầu mối đang hiệu lực.
- [ ] Gói chuyển có câu hỏi, hành động cần làm, đầu ra đủ nghiệm thu, mã chuyển và phiên bản để gửi lại không tạo việc lặp.
- [ ] Có hạn nhận, hạn phản hồi, lịch làm việc và mốc bắt đầu; thử gửi lại, đổi người trực không làm mất hạn gốc.
- [ ] Chỉ ghi Đã nhận khi đủ người, đơn vị, thời điểm và phiên bản chấp nhận; thử thông báo gửi thành công nhưng chưa nhận việc.
- [ ] Đã kiểm thử quét trùng, quét cũ đến muộn và mất kết nối; không tự suy chuyển kho, đổi nơi nhận hoặc kết luận giao khi bằng chứng chưa đủ.
- [ ] Với giao một phần, POD được đối chiếu tới đúng kiện/lần giao; nhiệm vụ của kiện chưa giao không bị đóng theo POD của phần đã giao.
- [ ] Đối soát tách phải thu, thực thu, nộp xác nhận và phân bổ; số chưa biết không bị ghi thành 0, COD kiện chưa giao không bị dùng bù chênh.
- [ ] Kết quả “không tìm thấy” nêu vùng, thời điểm, người kiểm; đề nghị sai tuyến có căn cứ; kiểm thử chuyển cấp khi bị đẩy vòng.
- [ ] Người nhận mở được chứng cứ đúng quyền; bản trích giữ tham chiếu nguồn, che dữ liệu ngoài nhiệm vụ; lỗi quyền không biến thành “không có nguồn”.
- [ ] Nghiệm thu từng nhánh không sửa lịch sử vận chuyển; đóng hồ sơ chỉ sau khi kiểm đủ các nhánh và điều kiện xử lý còn lại theo thẩm quyền.

## Kết luận

Chuyển hồ sơ đúng là nối đúng câu hỏi với đúng nơi có khả năng trả lời, không phải chuyển trách nhiệm ra khỏi màn hình của mình. Cần xác định riêng nơi giữ hàng, nơi giữ bằng chứng và đầu mối hồ sơ; định tuyến bằng chuỗi bàn giao có căn cứ; giữ nguyên phạm vi kiện, vận đơn và lần giao; quản lý các nhánh tìm hàng, POD và COD độc lập nhưng liên kết. Bàn giao chỉ đáng tin khi có xác nhận nhận việc, đầu ra kiểm chứng được và lịch sử đủ để giải thích vì sao đã chọn nơi nhận đó.

## Tài liệu tham khảo

1. [GS1 — EPCIS and CBV Implementation Guideline, Release 2.0](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/)
   Tra cứu cách mô tả sự kiện quan sát hàng hóa, thời điểm, địa điểm, bước nghiệp vụ và các bên giao nhận để đối chiếu căn cứ định tuyến; không suy việc hàng còn ở đó chỉ từ một sự kiện cũ.
2. [UPU — Parcel Post: Internet-based Inquiry System (IBIS)](https://www.upu.int/en/Postal-Solutions/Programmes-Services/Quality-of-service/Parcel-Post)
   Tra cứu bối cảnh phối hợp tra soát bưu kiện giữa các đơn vị khai thác qua IBIS; dùng làm nguồn tham khảo nghiệp vụ tra soát, không áp dụng mặc định thủ tục bưu chính quốc tế cho mọi mạng logistics.
3. [ISO 10002:2018 — Guidelines for complaints handling in organizations](https://www.iso.org/standard/10002)
   Tra cứu phạm vi hướng dẫn thiết kế, vận hành và cải tiến quá trình xử lý khiếu nại trong tổ chức; trang giới thiệu công khai không thay thế toàn văn tiêu chuẩn hay chính sách giải quyết cụ thể của doanh nghiệp.

Các mã, ngưỡng chuyển cấp và thời hạn 2/4 giờ trong bài là thiết kế giả định phục vụ học tập, không phải yêu cầu được gán cho các nguồn trên.
